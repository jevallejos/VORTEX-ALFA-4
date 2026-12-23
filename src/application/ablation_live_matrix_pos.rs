use serde::Serialize;

use crate::application::{
    ablation_live_matrix::fin, ablation_manual_reserve::manual_reserve_usd_f64,
    ablation_metrics::extract_tier_vault_fields, ablation_policy::*,
};
use crate::domain::{cycle_flush::*, error::*, signals::ablation_types::*, types::*};

const E8: f64 = SCALE_E8 as f64;

#[derive(Clone, Debug, Serialize)]
pub(crate) struct LiveMatrixOpenPosition {
    pub symbol: String,
    pub side: Side,
    pub upnl_e8: i128,
    pub upnl_usd: f64,
    pub upnl_pct_cap: f64,
    pub age_secs: f64,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub close_cost_taker_e8: Option<i128>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub reserve_covered: Option<bool>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub reserve_shortfall_e8: Option<i128>,
}

#[derive(Serialize)]
pub(crate) struct LiveMatrixPortfolio {
    pub arm: ArmId,
    pub tier: CapitalTier,
    pub w0_e8: i128,
    pub w_op_e8: i128,
    pub op_wallet_e8: i128,
    pub vault_locked_e8: i128,
    pub manual_reserve_e8: i128,
    pub upnl_e8: i128,
    pub e_total_mtm_e8: i128,
    pub realized_net_e8: i128,
    pub max_abs_drift_e8: i128,
    pub w0_usd: f64,
    pub w_op_usd: f64,
    pub op_wallet_usd: f64,
    pub vault_locked_usd: f64,
    pub manual_reserve_usd: f64,
    pub manual_win_mod5: u8,
    pub upnl_usd: f64,
    pub e_total_mtm_usd: f64,
    pub realized_net_usd: f64,
    pub e_mtm_pct_w0: f64,
    pub upnl_pct_cap: f64,
    pub trades_closed: u64,
    pub win_rate_pct: f64,
    pub active_slots: usize,
    pub active_longs: usize,
    pub active_shorts: usize,
    pub zombies_open: usize,
    pub liquidations: u64,
    pub vol_cap_vetoes: u64,
    pub storm_shield_vetoes: u64,
    pub dir_drift_vetoes: u64,
    pub target_bps: u32,
    pub cycles_completed: u64,
    pub cycle_start_w_op_e8: i128,
    pub cycle_start_w_op_usd: f64,
    pub cycle_realized_net_e8: i128,
    pub cycle_realized_net_usd: f64,
    pub cycle_mtm_pct: f64,
    pub cycle_trades_closed: u64,
    pub cycle_win_rate_pct: f64,
    pub cycle_liquidations: u64,
    pub cycle_a24_vetoes: u64,
    pub cycle_dd_vetoes: u64,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub cycle_flush: Option<CycleFlushTelemetry>,
    pub open_positions: Vec<LiveMatrixOpenPosition>,
}

pub(crate) fn fill_open_positions_into(
    arm: &ArmRuntime,
    books: &BboMap,
    ts_ns: i64,
    out: &mut Vec<LiveMatrixOpenPosition>,
) -> Result<(), DomainError> {
    out.clear();
    let l = &arm.ledger;
    let w_den = [l.initial_wallet_e8, l.w_op_e8()][usize::from(l.w_op_e8() > 0)].max(1) as f64;
    let (manual, avail) = (l.arm.is_manual(), l.manual_reserve_e8().max(0));
    for p in l.positions.values() {
        let (_, upnl_e8) = l.position_mtm_e8(p, books)?;
        let loss = upnl_e8.saturating_neg().max(0);
        out.push(LiveMatrixOpenPosition {
            symbol: p.symbol.clone(),
            side: p.side,
            upnl_e8,
            upnl_usd: fin(upnl_e8 as f64 / E8),
            upnl_pct_cap: fin((upnl_e8 as f64 / w_den) * 100.0),
            age_secs: fin((ts_ns.saturating_sub(p.entry_ts_ns).max(0) as f64) * 1e-9),
            close_cost_taker_e8: manual.then_some(loss),
            reserve_covered: manual.then_some(loss <= avail),
            reserve_shortfall_e8: manual.then_some(loss.saturating_sub(avail).max(0)),
        });
    }
    out.sort_by(|a, b| (a.upnl_e8, &a.symbol).cmp(&(b.upnl_e8, &b.symbol)));
    Ok(())
}

pub(crate) fn build_port_with_pos(
    arm: &ArmRuntime,
    s: &ArmMetricsSnapshot,
    books: &BboMap,
    ts_ns: i64,
    mut open_pos: Vec<LiveMatrixOpenPosition>,
) -> Result<LiveMatrixPortfolio, DomainError> {
    fill_open_positions_into(arm, books, ts_ns, &mut open_pos)?;
    let (op, upnl, w0) = (s.wallet_e8, s.unrealized_pnl_e8, s.tier.initial_wallet_e8());
    let (tr, l) = (arm.ledger.treasury_snapshot(), &arm.ledger);
    let (vl, ..) = extract_tier_vault_fields(s.tier, tr.as_ref(), s.cycle_flush.as_ref());
    let (mr, mw5) = (l.manual_reserve_e8(), l.manual_win_mod5());
    let eq = [op, upnl, vl, mr]
        .into_iter()
        .fold(0i128, i128::saturating_add);
    let w_op = [w0, l.w_op_e8()][usize::from(l.w_op_e8() > 0)];
    let (active_slots, active_longs, active_shorts) = l.slot_counts();
    let raw_tb = arm.policy.target_cycle_bps_for_tier(s.tier).unwrap_or(0);
    let tb_a = u32::try_from(raw_tb.max(0)).unwrap_or(u32::MAX);
    let target_bps = [tb_a, arm.manual_auto_target_bps][usize::from(arm.policy.is_manual_arm())];
    Ok(LiveMatrixPortfolio {
        arm: s.arm,
        tier: s.tier,
        w0_e8: w0,
        w_op_e8: w_op,
        op_wallet_e8: op,
        vault_locked_e8: vl,
        manual_reserve_e8: mr,
        upnl_e8: upnl,
        e_total_mtm_e8: eq,
        realized_net_e8: s.realized_net_e8,
        max_abs_drift_e8: s.max_abs_drift_e8,
        w0_usd: fin(w0 as f64 / E8),
        w_op_usd: fin(w_op as f64 / E8),
        op_wallet_usd: fin(op as f64 / E8),
        vault_locked_usd: fin(vl as f64 / E8),
        manual_reserve_usd: manual_reserve_usd_f64(mr),
        manual_win_mod5: mw5,
        upnl_usd: fin(upnl as f64 / E8),
        e_total_mtm_usd: fin(eq as f64 / E8),
        realized_net_usd: fin(s.realized_net_e8 as f64 / E8),
        e_mtm_pct_w0: fin((eq.saturating_sub(w0) as f64 / w0.max(1) as f64) * 100.0),
        upnl_pct_cap: fin((upnl as f64 / w_op.max(1) as f64) * 100.0),
        trades_closed: s.trades_closed,
        win_rate_pct: fin(s.win_rate * 100.0),
        active_slots,
        active_longs,
        active_shorts,
        zombies_open: s.zombies_open,
        liquidations: s.liquidations_count,
        vol_cap_vetoes: s.veto_breakdown.vol_cap,
        storm_shield_vetoes: s.veto_breakdown.storm_shield,
        dir_drift_vetoes: s.veto_breakdown.dir_drift,
        target_bps,
        cycles_completed: s.cycles_completed,
        cycle_start_w_op_e8: s.cycle_start_w_op_e8,
        cycle_start_w_op_usd: fin(s.cycle_start_w_op_usd),
        cycle_realized_net_e8: s.cycle_realized_net_e8,
        cycle_realized_net_usd: fin(s.cycle_realized_net_usd),
        cycle_mtm_pct: fin(s.cycle_mtm_pct),
        cycle_trades_closed: s.cycle_trades_closed,
        cycle_win_rate_pct: fin(s.cycle_win_rate_pct),
        cycle_liquidations: s.cycle_liquidations,
        cycle_a24_vetoes: s.cycle_a24_vetoes,
        cycle_dd_vetoes: s.cycle_dd_vetoes,
        cycle_flush: s.cycle_flush.clone(),
        open_positions: open_pos,
    })
}
