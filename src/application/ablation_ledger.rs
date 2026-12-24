use std::collections::BTreeMap;

use serde::{Deserialize, Serialize};

use crate::application::ablation_hooks::{bbo_px, gross_e8, ret_bps};
use crate::application::ablation_ledger_ops::BookMap;
use crate::application::ablation_manual_reserve::ManualReserveState;
pub use crate::application::ablation_telemetry::OpenPosition;
use crate::application::ablation_telemetry::{build_ledger_close, LedgerClose};
use crate::domain::cycle_flush::CycleLedgerMeta;
use crate::domain::error::DomainError;
use crate::domain::fees::{leg_fee_e8, FeeSchedule};
use crate::domain::signals::ablation_types::*;
use crate::domain::treasury::TreasuryState;
use crate::domain::types::{NotionalE8, PriceE8, QtyE8, Side};

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct PortfolioLedger {
    pub arm: ArmId,
    pub tier: CapitalTier,
    #[serde(skip, default = "FeeSchedule::bybit_vip0")]
    pub fee_schedule: FeeSchedule,
    pub initial_wallet_e8: i128,
    pub wallet_e8: i128,
    pub cumulative_gross_pnl_e8: i128,
    pub cumulative_fees_e8: i128,
    pub cumulative_funding_e8: i128,
    pub max_abs_drift_e8: i128,
    #[serde(default)]
    pub treasury: Option<TreasuryState>,
    #[serde(default)]
    pub cycle_meta: CycleLedgerMeta,
    #[serde(default)]
    pub manual_reserve: ManualReserveState,
    pub positions: BTreeMap<String, OpenPosition>,
    pub trades_closed: u64,
    pub wins: u64,
    pub losses: u64,
    pub sum_wins_e8: i128,
    pub sum_losses_e8: i128,
    pub liquidations_count: u64,
    pub queue_aborts_count: u64,
    pub tranche_collapse_count: u64,
    pub skipped_min_notional_count: u64,
    #[serde(default)]
    pub stale_entry_cancels_count: u64,
    #[serde(default)]
    pub post_only_rejects_count: u64,
    pub veto_breakdown: VetoCounts,
}

pub(crate) type Res<T> = Result<T, DomainError>;
type Rec = LedgerClose;
pub(crate) fn ov(ctx: &'static str) -> DomainError {
    DomainError::ArithmeticOverflow(ctx)
}
pub(crate) fn c_add(a: i128, b: i128, ctx: &'static str) -> Res<i128> {
    a.checked_add(b).ok_or_else(|| ov(ctx))
}
pub(crate) fn c_sub(a: i128, b: i128, ctx: &'static str) -> Res<i128> {
    a.checked_sub(b).ok_or_else(|| ov(ctx))
}

impl PortfolioLedger {
    pub fn new(arm: ArmId, tier: CapitalTier) -> Self {
        let w = tier.initial_wallet_e8();
        Self {
            arm,
            tier,
            fee_schedule: FeeSchedule::bybit_vip0(),
            initial_wallet_e8: w,
            wallet_e8: w,
            cumulative_gross_pnl_e8: 0,
            cumulative_fees_e8: 0,
            cumulative_funding_e8: 0,
            max_abs_drift_e8: 0,
            treasury: None,
            cycle_meta: CycleLedgerMeta::for_w0(w),
            manual_reserve: ManualReserveState::default(),
            positions: BTreeMap::new(),
            trades_closed: 0,
            wins: 0,
            losses: 0,
            sum_wins_e8: 0,
            sum_losses_e8: 0,
            liquidations_count: 0,
            queue_aborts_count: 0,
            tranche_collapse_count: 0,
            skipped_min_notional_count: 0,
            stale_entry_cancels_count: 0,
            post_only_rejects_count: 0,
            veto_breakdown: VetoCounts::default(),
        }
    }
    pub(crate) fn calc_fee(&self, px_e8: i64, qty_e8: i64, is_taker: bool) -> Res<i128> {
        let not = NotionalE8::new(InstrumentSpecE8::notional_e8(px_e8, qty_e8))?;
        leg_fee_e8(not, self.fee_schedule.leg_bps(is_taker))
    }
    fn apply_exit_accounting(&mut self, gross: i128, fee: i128, ef: i128, fn_: i128) -> Res<i128> {
        self.wallet_e8 = c_sub(c_add(self.wallet_e8, gross, "close_wg")?, fee, "close_wf")?;
        self.cumulative_gross_pnl_e8 = c_add(self.cumulative_gross_pnl_e8, gross, "close_cg")?;
        self.cumulative_fees_e8 = c_add(self.cumulative_fees_e8, fee, "close_cf")?;
        self.tr_pnl(c_sub(gross, fee, "tr_ex")?);
        self.update_max_drift()?;
        c_sub(c_sub(c_sub(gross, ef, "n1")?, fee, "n2")?, fn_, "n3")
    }
    fn close_position(
        &mut self,
        p: &OpenPosition,
        leg: (i64, i128, i128),
        end: (f64, i64, ExitReason),
    ) -> Res<Rec> {
        let ((xpx, gross, fee), (mae, ts, rsn)) = (leg, end);
        let net = self.apply_exit_accounting(gross, fee, p.entry_fees_e8, p.funding_cost_e8)?;
        let total_net = c_add(p.accumulated_realized_net_e8, net, "pos_total_net")?;
        self.trades_closed = self.trades_closed.saturating_add(1);
        let (cnt, sum, lbl) = if total_net > 0 {
            (&mut self.wins, &mut self.sum_wins_e8, "sum_wins")
        } else {
            (&mut self.losses, &mut self.sum_losses_e8, "sum_losses")
        };
        *cnt = cnt.saturating_add(1);
        *sum = c_add(*sum, total_net, lbl)?;
        let meta = (self.arm, self.tier, self.wallet_e8, self.drift_e8()?);
        build_ledger_close(meta, p, (xpx, gross, fee, net), (mae, ts, rsn))
    }
    pub fn apply_entry_fill(
        &mut self,
        s: &str,
        d: Side,
        p: i64,
        q: i64,
        k: bool,
        t: i64,
    ) -> Res<()> {
        let (px, q) = (PriceE8::new(p)?.raw(), QtyE8::new(q)?.raw());
        let fee = self.calc_fee(px, q, k)?;
        let margin = InstrumentSpecE8::notional_e8(px, q) / LEVERAGE_X;
        self.wallet_e8 = c_sub(self.wallet_e8, fee, "entry_w")?;
        self.cumulative_fees_e8 = c_add(self.cumulative_fees_e8, fee, "entry_cf")?;
        self.tr_pnl(-fee);
        if let Some(p) = self.positions.get_mut(s) {
            if p.side != d {
                return Err(DomainError::InvalidStatParam("entry_side_mismatch"));
            }
            let nq = p.qty_e8.checked_add(q).ok_or_else(|| ov("qty"))?;
            let (epx, pq, q128) = (
                i128::from(p.entry_px_e8),
                i128::from(p.qty_e8),
                i128::from(q),
            );
            let sum = c_add(epx * pq, i128::from(px) * q128, "avg_px")?;
            p.entry_px_e8 = (sum / i128::from(nq)).clamp(1, i128::from(i64::MAX)) as i64;
            p.qty_e8 = nq;
            p.margin_e8 = c_add(p.margin_e8, margin, "pos_margin")?;
            p.entry_fees_e8 = c_add(p.entry_fees_e8, fee, "pos_entry_fees")?;
        } else {
            let (_, ol, os) = self.slot_counts();
            let mut pos = OpenPosition::new(s, d, px, q, margin, fee, t);
            pos.traj
                .set_same_side([os, ol][usize::from(d == Side::Long)]);
            self.positions.insert(s.to_owned(), pos);
        }
        self.update_max_drift()
    }
    pub fn apply_exit_fill(
        &mut self,
        s: &str,
        xpx: i64,
        cq: i64,
        tk: bool,
        ts: i64,
        rsn: ExitReason,
    ) -> Res<Option<Rec>> {
        let xpx = PriceE8::new(xpx)?.raw();
        let Some((side, entry_px_e8, qty_e8, mae_bps, margin_e8, entry_fees_e8, funding_cost_e8)) =
            (cq > 0)
                .then(|| {
                    self.positions.get(s).map(|p| {
                        (
                            p.side,
                            p.entry_px_e8,
                            p.qty_e8,
                            p.sprt.mae_bps,
                            p.margin_e8,
                            p.entry_fees_e8,
                            p.funding_cost_e8,
                        )
                    })
                })
                .flatten()
        else {
            return Ok(None);
        };
        let actual = cq.min(qty_e8);
        let gross = gross_e8(side, entry_px_e8, xpx, actual)?;
        let fee = self.calc_fee(xpx, actual, tk)?;
        let xret = ret_bps(side, entry_px_e8, xpx);
        let worst = [mae_bps, mae_bps.min(xret)][usize::from(xret.is_finite())];
        if actual == qty_e8 {
            let Some(p) = self.positions.remove(s) else {
                return Ok(None);
            };
            return self
                .close_position(&p, (xpx, gross, fee), (worst, ts, rsn))
                .map(Some);
        }
        let sc = |v: i128| (v * i128::from(actual)) / i128::from(qty_e8);
        let (rm, ref_e, rfn) = (sc(margin_e8), sc(entry_fees_e8), sc(funding_cost_e8));
        let fill_net = self.apply_exit_accounting(gross, fee, ref_e, rfn)?;
        if let Some(pos) = self.positions.get_mut(s) {
            pos.qty_e8 -= actual;
            pos.margin_e8 -= rm;
            pos.entry_fees_e8 -= ref_e;
            pos.funding_cost_e8 -= rfn;
            pos.accumulated_realized_net_e8 =
                c_add(pos.accumulated_realized_net_e8, fill_net, "pos_acc_net")?;
            let arr = [gross, ref_e, fee, rfn];
            pos.partial_exit.record_partial(xpx, actual, arr)?;
            pos.sprt.mae_bps = worst;
        }
        Ok(None)
    }
    pub fn apply_funding_settlement(&mut self, s: &str, rate: f64, mark_px: i64) -> Res<()> {
        if !rate.is_finite() {
            return Err(DomainError::NonFiniteValue("funding_rate"));
        }
        let mark_px = PriceE8::new(mark_px)?.raw();
        let Some(p) = self.positions.get_mut(s) else {
            return Ok(());
        };
        let raw =
            p.side.sign_f64() * (InstrumentSpecE8::notional_e8(mark_px, p.qty_e8) as f64) * rate;
        if !raw.is_finite() {
            return Err(DomainError::NonFiniteValue("funding_cost_e8"));
        }
        let cost = raw.round() as i128;
        self.wallet_e8 = c_sub(self.wallet_e8, cost, "fund_w")?;
        self.cumulative_funding_e8 = c_add(self.cumulative_funding_e8, cost, "fund_cum")?;
        p.funding_cost_e8 = c_add(p.funding_cost_e8, cost, "fund_pos")?;
        self.tr_pnl(-cost);
        self.update_max_drift()
    }
    pub fn check_isolated_liquidation(&mut self, s: &str, mpx: i64, ts: i64) -> Res<Option<Rec>> {
        let rb = match self.positions.get(s) {
            Some(p) if mpx > 0 && p.entry_px_e8 > 0 => ret_bps(p.side, p.entry_px_e8, mpx),
            _ => return Ok(None),
        };
        if !rb.is_finite() || rb > LIQUIDATION_ADVERSE_BPS {
            return Ok(None);
        }
        let Some(p) = self.positions.remove(s) else {
            return Ok(None);
        };
        let fee = self.calc_fee(mpx, p.qty_e8, true)?.min(p.margin_e8);
        let gross = c_sub(fee, p.margin_e8, "liq_gross")?;
        self.liquidations_count = self.liquidations_count.saturating_add(1);
        let end = (p.sprt.mae_bps.min(rb), ts, ExitReason::IsolatedLiquidation);
        let res = self.close_position(&p, (mpx, gross, fee), end)?;
        if self.treasury.is_none() {
            let cap = self.wallet_e8.saturating_sub(self.initial_wallet_e8).max(0);
            self.cycle_meta.compound_e8 = self.cycle_meta.compound_e8.min(cap);
        }
        Ok(Some(res))
    }
    pub fn close_all_eof_mtm(&mut self, books: &BookMap, ts: i64) -> Res<Vec<Rec>> {
        let syms: Vec<String> = self.positions.keys().cloned().collect();
        let mut recs = Vec::with_capacity(syms.len());
        for sym in syms {
            if let Some(p) = self.positions.get(&sym) {
                let (px, q, eof) = (bbo_px(books, p), p.qty_e8, ExitReason::EndOfStreamMtm);
                if let Some(r) = self.apply_exit_fill(&sym, px, q, true, ts, eof)? {
                    recs.push(r);
                }
            }
        }
        Ok(recs)
    }
}
