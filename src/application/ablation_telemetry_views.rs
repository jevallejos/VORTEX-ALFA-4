use std::collections::BTreeMap;

use serde::{Deserialize, Serialize};

use crate::application::{
    ablation_fifo::{FifoDualClockEngine, OrderIntent, WireAction},
    ablation_forensics::ForensicTracker,
    ablation_ledger::PortfolioLedger,
    ablation_policy::{BboMap, SpecMap},
    ablation_telemetry::OpenPosition,
};
use crate::domain::arms::{ArmPolicy, TpPlacementMode};
use crate::domain::error::DomainError;
use crate::domain::signals::{ablation_signals::SignalEngine, ablation_types::*};
use crate::domain::types::{Side, BPS_PER_UNIT};

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct OpenPositionView {
    pub arm: ArmId,
    pub tier: CapitalTier,
    pub symbol: String,
    pub side: Side,
    pub qty_e8: i64,
    pub entry_px_e8: i64,
    pub mark_px_e8: i64,
    pub tp_px_e8: Option<i128>,
    pub sl_px_e8: Option<i128>,
    pub liq_px_e8: i64,
    pub upnl_e8: i128,
    pub hold_secs: f64,
    pub entry_ts_ns: i64,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub close_cost_taker_e8: Option<i128>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub reserve_covered: Option<bool>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub reserve_shortfall_e8: Option<i128>,
    #[serde(default)]
    pub trade_id: u64,
    #[serde(default)]
    pub open_fund_e8: i128,
    #[serde(default)]
    pub open_fee_e8: i128,
    #[serde(default)]
    pub fill_ratio_bps: u32,
    #[serde(default)]
    pub mae_bps: f64,
}

#[must_use]
pub fn calc_liq_px_e8(side: Side, entry_px_e8: i64) -> i64 {
    if entry_px_e8 <= 0 {
        return 1;
    }
    let m = 1.0 + side.sign_f64() * (LIQUIDATION_ADVERSE_BPS / BPS_PER_UNIT);
    let raw = (entry_px_e8 as f64) * m;
    if !raw.is_finite() {
        return 1;
    }
    raw.round().clamp(1.0, i64::MAX as f64) as i64
}

fn bps_px_e8(p: &OpenPosition, bps: f64, sp: Option<&InstrumentSpecE8>, up: bool) -> i128 {
    if p.entry_px_e8 <= 0 || !bps.is_finite() {
        return i128::from(p.entry_px_e8.max(1));
    }
    let raw_f = ((p.entry_px_e8 as f64) * (1.0 + p.side.sign_f64() * bps / BPS_PER_UNIT)).round();
    if !raw_f.is_finite() {
        return i128::from(p.entry_px_e8.max(1));
    }
    let raw = raw_f.clamp(1.0, i64::MAX as f64) as i64;
    i128::from(sp.map_or(raw, |s| s.quantize_price(raw, up)).max(1))
}

fn is_tp(i: OrderIntent) -> bool {
    matches!(i, OrderIntent::Exit { reason: r, .. } if r == ExitReason::TakeProfitSv)
}

fn tp_px_e8(
    p: &OpenPosition,
    f: &FifoDualClockEngine,
    tp_bps_opt: Option<f64>,
    sp: Option<&InstrumentSpecE8>,
) -> Option<i128> {
    let tp_bps = tp_bps_opt?;
    let r_px = f
        .resting_orders()
        .find(|o| o.symbol == p.symbol && is_tp(o.intent));
    let i_px = f.in_flight().iter().find_map(|c| match &c.action {
        WireAction::Place(r) if r.symbol == p.symbol && is_tp(r.intent) => Some(r.price_e8),
        _ => None,
    });
    let px = r_px.map(|o| o.price_e8).or(i_px).map(i128::from);
    px.or_else(|| Some(bps_px_e8(p, tp_bps, sp, p.side == Side::Long)))
}

pub fn build_open_positions(
    l: &PortfolioLedger,
    f: &FifoDualClockEngine,
    gtp: &BTreeMap<String, (u64, f64)>,
    forensics: &ForensicTracker,
    policy: &dyn ArmPolicy,
    env: (&BboMap, &SpecMap, &SignalEngine, i64),
) -> Result<Vec<OpenPositionView>, DomainError> {
    let (books, specs, sig_eng, now_ns) = env;
    let mut out = Vec::with_capacity(l.positions.len());
    let unified = policy.tp_placement_mode() == Some(TpPlacementMode::UnifiedReplace);
    for p in l.positions.values() {
        let (mark_px_e8, upnl_e8) = l.position_mtm_e8(p, books)?;
        let sp = specs.get(&p.symbol);
        let st = sig_eng.symbol_state(&p.symbol);
        let sigma = st.map_or(15.0, |s| s.sigma_60s_bps());
        let existing_tp = unified.then(|| gtp.get(&p.symbol).map(|x| x.1)).flatten();
        let tp_bps_opt = policy.resolve_tp_bps(sigma, existing_tp);
        let sl_px_e8 = policy
            .telemetry_sl_bps(&p.sprt, sigma)
            .map(|r| bps_px_e8(p, r, sp, p.side != Side::Long));
        let (cc_e8, r_cov, r_short) = if l.arm.is_manual() {
            let avail = l.manual_reserve_e8().max(0);
            let loss = (-upnl_e8).max(0);
            (
                Some(loss),
                Some(loss <= avail),
                Some(loss.saturating_sub(avail).max(0)),
            )
        } else {
            (None, None, None)
        };
        let total_qty = p.qty_e8.saturating_add(p.partial_exit.closed_qty_e8.max(0));
        let filled_notional_e8 = InstrumentSpecE8::notional_e8(p.entry_px_e8, total_qty);
        let target_notional_e8 = forensics.target_notional_e8(&p.symbol);
        let fill_ratio_bps = if target_notional_e8 > 0 {
            (filled_notional_e8.saturating_mul(10_000) / target_notional_e8).clamp(0, 10_000) as u32
        } else {
            0
        };
        let raw_ret_unfiltered = if p.entry_px_e8 > 0 {
            p.side.sign_f64()
                * ((mark_px_e8 as f64 - p.entry_px_e8 as f64) / (p.entry_px_e8 as f64))
                * BPS_PER_UNIT
        } else {
            0.0
        };
        let raw_ret = if raw_ret_unfiltered.is_finite() {
            raw_ret_unfiltered
        } else {
            0.0
        };
        let worst = if p.sprt.mae_bps.is_finite() {
            p.sprt.mae_bps.min(raw_ret)
        } else {
            raw_ret
        };
        let mae_bps = if worst.is_finite() {
            (-worst).max(0.0)
        } else {
            0.0
        };
        out.push(OpenPositionView {
            arm: l.arm,
            tier: l.tier,
            symbol: p.symbol.clone(),
            side: p.side,
            qty_e8: p.qty_e8,
            entry_px_e8: p.entry_px_e8,
            mark_px_e8,
            tp_px_e8: tp_px_e8(p, f, tp_bps_opt, sp),
            sl_px_e8,
            liq_px_e8: calc_liq_px_e8(p.side, p.entry_px_e8),
            upnl_e8,
            hold_secs: (now_ns.saturating_sub(p.entry_ts_ns).max(0) as f64) * 1e-9,
            entry_ts_ns: p.entry_ts_ns,
            close_cost_taker_e8: cc_e8,
            reserve_covered: r_cov,
            reserve_shortfall_e8: r_short,
            trade_id: forensics.open_trade_id(&p.symbol),
            open_fund_e8: p.funding_cost_e8,
            open_fee_e8: p.entry_fees_e8,
            fill_ratio_bps,
            mae_bps,
        });
    }
    Ok(out)
}
