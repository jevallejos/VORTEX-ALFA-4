use std::collections::{BTreeMap, BTreeSet};

use crate::application::ablation_cycle_flush::submit_taker_close;
use crate::application::ablation_fifo::{FifoDualClockEngine, OrderIntent, WireAction};
use crate::application::ablation_forensics::SpecRegistry;
use crate::application::ablation_hooks::{
    compute_funded_tp_px, funding_tp_shift_e8, lim_exit_px, opp, put_order, ForensicTracker,
};
use crate::application::ablation_ledger::{OpenPosition, PortfolioLedger};
use crate::application::ablation_pruning_state::{
    calc_pos_risk, mk_ev, pos_total_fill_ratio, PruneEvent, PruneRule, PruningTracker,
};
use crate::domain::arms::ArmPolicy;
use crate::domain::error::DomainError;
use crate::domain::signals::ablation_types::{ExitReason, InstrumentSpecE8};
use crate::domain::types::Side;

pub(crate) type BboMap = BTreeMap<String, (i64, i64)>;
pub(crate) type SpecMap = BTreeMap<String, InstrumentSpecE8>;
pub(crate) type Fifo = FifoDualClockEngine;
pub(crate) type Bbo = Option<(i64, i64)>;
pub(crate) type SpecOpt<'a> = Option<&'a InstrumentSpecE8>;
pub(crate) type PruneVals = (i128, f64, f64, f64, f64, i128);
pub(crate) type EmgCand = (f64, String, Side, i64, PruneVals);
pub(crate) type PruneRt<'a> = (
    &'a mut Fifo,
    &'a mut BTreeMap<String, (u64, f64)>,
    &'a mut BTreeSet<String>,
    &'a mut ForensicTracker,
    &'a mut PruningTracker,
);

pub(crate) struct PruneCtx<'a> {
    pub policy: &'static dyn ArmPolicy,
    pub ledger: &'a PortfolioLedger,
    pub fifo: &'a mut Fifo,
    pub green_tp: &'a mut BTreeMap<String, (u64, f64)>,
    pub taker_sent: &'a mut BTreeSet<String>,
    pub forensics: &'a mut ForensicTracker,
    pub pruning: &'a mut PruningTracker,
    pub spec_reg: &'a SpecRegistry,
    pub cycle_flushing_syms: &'a BTreeSet<String>,
}

pub(crate) fn current_tp_px(
    p: &OpenPosition,
    fifo: &Fifo,
    green_tp: &BTreeMap<String, (u64, f64)>,
    bbo: Bbo,
    sp: SpecOpt<'_>,
) -> Option<i64> {
    let is_tp = |i: OrderIntent| {
        matches!(
            i,
            OrderIntent::Exit {
                reason: ExitReason::TakeProfitSv,
                ..
            }
        )
    };
    if let Some(o) = fifo
        .resting_orders()
        .find(|o| o.symbol == p.symbol && is_tp(o.intent))
    {
        return Some(o.price_e8);
    }
    if let Some(px) = fifo.in_flight().iter().find_map(|c| match &c.action {
        WireAction::Place(r) if r.symbol == p.symbol && is_tp(r.intent) => Some(r.price_e8),
        _ => None,
    }) {
        return Some(px);
    }
    green_tp.get(&p.symbol).map(|&(_, tp_bps)| {
        let sh = funding_tp_shift_e8(p.funding_cost_e8, p.qty_e8);
        compute_funded_tp_px(p.side, p.entry_px_e8, tp_bps, sh, bbo, sp)
    })
}

pub(crate) fn cancel_evict(fifo: &mut Fifo, sym: &str, ts: (i64, i64)) {
    fifo.cancel_all_for_symbol(sym, false, ts.0, ts.1);
    fifo.cancel_all_for_symbol(sym, true, ts.0, ts.1);
}

pub(crate) fn eval_pos_metrics(
    ledger: &PortfolioLedger,
    p: &OpenPosition,
    books: &BboMap,
    ts_ns: i64,
    eff_clip: i128,
    sf_e8: i128,
) -> Result<(i64, i64, PruneVals), DomainError> {
    let (mark_px, upnl_e8) = ledger.position_mtm_e8(p, books)?;
    let cost_e8 = (-upnl_e8).max(0);
    let age_ns = ts_ns.saturating_sub(p.entry_ts_ns).max(0);
    let fr = pos_total_fill_ratio(p, eff_clip);
    let (_, mae_bps, dist_liq) = calc_pos_risk(p, mark_px);
    let vals = (
        cost_e8,
        fr,
        (age_ns as f64) * 1e-9,
        mae_bps,
        dist_liq,
        sf_e8,
    );
    Ok((mark_px, age_ns, vals))
}

pub(crate) fn send_stub_maker(
    fifo: &mut Fifo,
    p: &OpenPosition,
    mpx: i64,
    mkt: (Bbo, SpecOpt<'_>),
    ts: (i64, i64),
) {
    let px = lim_exit_px(p.side, mpx, None, mkt.0, mkt.1);
    put_order(
        fifo,
        &p.symbol,
        (opp(p.side), px, p.qty_e8),
        Some((ExitReason::PruneAntiStub, 2)),
        ts,
    );
}

pub(crate) fn trigger_emergency_close(
    ctx: &mut PruneCtx<'_>,
    ts: (i64, i64),
    cand: EmgCand,
    action: &'static str,
    arm_symbol_cooldown: bool,
    events: &mut Vec<PruneEvent>,
) {
    let (_, sym, side, qty_e8, vals) = cand;
    let st = ctx.pruning.positions.entry(sym.clone()).or_default();
    st.emergency_sent = true;
    st.stub_evict_start_ns = None;
    ctx.pruning.last_emergency_prune_ns = Some(ts.0);
    if arm_symbol_cooldown {
        if let Some(si) = ctx.spec_reg.index_of(&sym) {
            ctx.pruning.arm_emergency_cooldown(si, ts.0);
        }
    }
    cancel_evict(ctx.fifo, &sym, ts);
    let ord = (opp(side), qty_e8, ExitReason::PruneEmergency);
    submit_taker_close(ctx.fifo, ctx.taker_sent, &sym, ord, ts);
    let tid = ctx.forensics.open_trade_id(&sym);
    events.push(mk_ev(
        (ts.0, tid),
        sym,
        side,
        PruneRule::Emergency,
        action,
        vals,
    ));
}
