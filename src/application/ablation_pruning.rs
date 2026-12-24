use std::collections::BTreeSet;

pub use crate::application::ablation_pruning_state::{
    compute_max_stub_cost_e8, PositionPruneState, PruneEvent, PruneRule, PruningTracker,
    BREAKEVEN_MIN_AGE_NS, BREAKEVEN_MIN_MAE_BPS, BREAKEVEN_TP_BPS, EMERGENCY_COOLDOWN_NS,
    EMERGENCY_MAX_DIST_LIQ_PCT, EMERGENCY_MIN_AGE_NS, EMERGENCY_MIN_MAE_BPS,
    EMERGENCY_SYMBOL_COOLDOWN_NS, HYPER_WOP_CAP_DENOM, STUB_FILL_RATIO_MAX,
    STUB_MAKER_EVICT_TIMEOUT_NS, STUB_MIN_AGE_NS,
};
use crate::application::{
    ablation_cycle_flush::submit_taker_close,
    ablation_forensics::SpecRegistry,
    ablation_hooks::{compute_funded_tp_px, funding_tp_shift_e8, opp, put_order},
    ablation_ledger::PortfolioLedger,
    ablation_pruning_ops::*,
    ablation_pruning_state::mk_ev,
};
use crate::domain::{
    arms::ArmPolicy, error::DomainError, signals::ablation_types::ExitReason, types::Side,
};

pub(crate) fn evaluate_surgical_pruning(
    ctx: &mut PruneCtx<'_>,
    ts: (i64, i64),
    books: &BboMap,
    specs: &SpecMap,
) -> Result<Vec<PruneEvent>, DomainError> {
    if !ctx.policy.uses_surgical_pruning_v13() || ctx.ledger.positions.is_empty() {
        return Ok(Vec::new());
    }
    let mut events = Vec::new();
    let sf_e8 = ctx.ledger.treasury.map_or(0, |t| t.sinking_fund_e8);
    let eff_clip = ctx.ledger.effective_clip_e8();
    let avg_win = if ctx.ledger.wins > 0 {
        ctx.ledger.sum_wins_e8 / i128::from(ctx.ledger.wins)
    } else {
        eff_clip.saturating_mul(8) / 10_000
    };
    let max_stub_cost = compute_max_stub_cost_e8(
        avg_win,
        ctx.ledger.w_op_e8(),
        ctx.policy.stub_hyper_cap_wop_scaled(),
    );

    // Level 2A: unconditional survival evacuation (ignores SF, realized_net, and global cooldown).
    if ctx.policy.uses_emergency_pruning_2a_2b() {
        let mut level2a_cands: Vec<EmgCand> = Vec::new();
        for (sym, p) in &ctx.ledger.positions {
            if ctx.taker_sent.contains(sym.as_str()) || ctx.pruning.is_emergency_sent(sym) {
                continue;
            }
            let (_, _, vals) = eval_pos_metrics(ctx.ledger, p, books, ts.0, eff_clip, sf_e8)?;
            if vals.4 <= EMERGENCY_MAX_DIST_LIQ_PCT {
                level2a_cands.push((vals.4, sym.clone(), p.side, p.qty_e8, vals));
            }
        }
        level2a_cands.sort_by(|a, b| a.0.total_cmp(&b.0).then_with(|| a.1.cmp(&b.1)));
        for cand in level2a_cands {
            trigger_emergency_close(ctx, ts, cand, "emergency_taker_close", true, &mut events);
        }
    }

    // Level 0 (Anti-Stub, total entry qty vs effective clip) and Level 1 (Breakeven-Decay >= 8h).
    for (sym, p) in &ctx.ledger.positions {
        if ctx.taker_sent.contains(sym.as_str())
            || ctx.pruning.is_emergency_sent(sym)
            || ctx.cycle_flushing_syms.contains(sym.as_str())
        {
            continue;
        }
        let (bbo, sp) = (books.get(sym.as_str()).copied(), specs.get(sym.as_str()));
        let (mark_px, age_ns, vals) =
            eval_pos_metrics(ctx.ledger, p, books, ts.0, eff_clip, sf_e8)?;
        let (cost_e8, fr, mae_bps) = (vals.0, vals.1, vals.3);
        let st_val = ctx
            .pruning
            .positions
            .get(sym.as_str())
            .copied()
            .unwrap_or_default();
        if let Some(start_ns) = st_val.stub_evict_start_ns {
            if fr >= STUB_FILL_RATIO_MAX {
                if let Some(st) = ctx.pruning.positions.get_mut(sym.as_str()) {
                    st.stub_evict_start_ns = None;
                }
                ctx.fifo.cancel_all_for_symbol(sym, false, ts.0, ts.1);
            } else {
                if ts.0.saturating_sub(start_ns) >= STUB_MAKER_EVICT_TIMEOUT_NS
                    && !ctx.taker_sent.contains(sym.as_str())
                {
                    cancel_evict(ctx.fifo, sym, ts);
                    submit_taker_close(
                        ctx.fifo,
                        ctx.taker_sent,
                        sym,
                        (opp(p.side), p.qty_e8, ExitReason::PruneAntiStub),
                        ts,
                    );
                    events.push(mk_ev(
                        (ts.0, ctx.forensics.open_trade_id(sym)),
                        sym.clone(),
                        p.side,
                        PruneRule::AntiStub,
                        "taker_fallback_close",
                        vals,
                    ));
                } else if !ctx.fifo.has_exit_activity(sym) && !ctx.taker_sent.contains(sym.as_str())
                {
                    send_stub_maker(ctx.fifo, p, mark_px, (bbo, sp), ts);
                }
                continue;
            }
        }
        if p.partial_exit.closed_qty_e8 == 0
            && fr < STUB_FILL_RATIO_MAX
            && age_ns > STUB_MIN_AGE_NS
            && cost_e8 <= max_stub_cost
        {
            ctx.pruning
                .positions
                .entry(sym.clone())
                .or_default()
                .stub_evict_start_ns = Some(ts.0);
            cancel_evict(ctx.fifo, sym, ts);
            send_stub_maker(ctx.fifo, p, mark_px, (bbo, sp), ts);
            events.push(mk_ev(
                (ts.0, ctx.forensics.open_trade_id(sym)),
                sym.clone(),
                p.side,
                PruneRule::AntiStub,
                "maker_bbo_evict",
                vals,
            ));
            continue;
        }
        if !st_val.breakeven_decay_active
            && age_ns > BREAKEVEN_MIN_AGE_NS
            && mae_bps > BREAKEVEN_MIN_MAE_BPS
        {
            let sh = funding_tp_shift_e8(p.funding_cost_e8, p.qty_e8);
            let tgt = compute_funded_tp_px(p.side, p.entry_px_e8, BREAKEVEN_TP_BPS, sh, bbo, sp);
            let cur = current_tp_px(p, ctx.fifo, ctx.green_tp, bbo, sp);
            let improves = cur.is_none_or(|c| {
                (p.side == Side::Long && tgt < c) || (p.side == Side::Short && tgt > c)
            });
            if improves {
                ctx.fifo.cancel_all_for_symbol(sym, false, ts.0, ts.1);
                let oid = put_order(
                    ctx.fifo,
                    sym,
                    (opp(p.side), tgt, p.qty_e8),
                    Some((ExitReason::TakeProfitSv, 0)),
                    ts,
                );
                ctx.green_tp.insert(sym.clone(), (oid, BREAKEVEN_TP_BPS));
                ctx.forensics.on_tp_placed(sym, ts.0);
                ctx.pruning
                    .positions
                    .entry(sym.clone())
                    .or_default()
                    .breakeven_decay_active = true;
                let (rl, ac) = (PruneRule::BreakevenDecay, "requote_breakeven_tp");
                let tid = ctx.forensics.open_trade_id(sym);
                events.push(mk_ev((ts.0, tid), sym.clone(), p.side, rl, ac, vals));
            }
        }
    }

    // Level 2B: chronic hygiene (age >= 24h && MAE >= 600 bps) keeping SF, net > 0, 1-to-1, and 15m cooldown.
    let cool = ctx.pruning.last_emergency_prune_ns;
    let cool_ok = cool.is_none_or(|t| ts.0.saturating_sub(t) >= EMERGENCY_COOLDOWN_NS);
    if ctx.policy.uses_emergency_pruning_2a_2b() && cool_ok && ctx.ledger.treasury.is_some() {
        let net_e8 = ctx.ledger.realized_net_e8()?;
        let mut best: Option<EmgCand> = None;
        for (sym, p) in &ctx.ledger.positions {
            if ctx.taker_sent.contains(sym.as_str()) || ctx.pruning.is_evicting(sym) {
                continue;
            }
            let (_, age_ns, vals) = eval_pos_metrics(ctx.ledger, p, books, ts.0, eff_clip, sf_e8)?;
            let (cost_e8, mae_bps, dist_liq) = (vals.0, vals.3, vals.4);
            if mae_bps >= EMERGENCY_MIN_MAE_BPS
                && age_ns >= EMERGENCY_MIN_AGE_NS
                && cost_e8 <= sf_e8
                && net_e8.saturating_sub(cost_e8) > 0
                && best.as_ref().is_none_or(|b| dist_liq < b.0)
            {
                best = Some((dist_liq, sym.clone(), p.side, p.qty_e8, vals));
            }
        }
        if let Some(cand) = best {
            trigger_emergency_close(ctx, ts, cand, "chronic_taker_close", false, &mut events);
        }
    }
    Ok(events)
}

pub(crate) fn run_arm_pruning(
    policy: &'static dyn ArmPolicy,
    ledger: &PortfolioLedger,
    rt: PruneRt<'_>,
    sr: (&SpecRegistry, &BTreeSet<String>),
    env: ((i64, i64), &BboMap, &SpecMap),
) -> Result<Vec<PruneEvent>, DomainError> {
    let mut ctx = PruneCtx {
        policy,
        ledger,
        fifo: rt.0,
        green_tp: rt.1,
        taker_sent: rt.2,
        forensics: rt.3,
        pruning: rt.4,
        spec_reg: sr.0,
        cycle_flushing_syms: sr.1,
    };
    evaluate_surgical_pruning(&mut ctx, env.0, env.1, env.2)
}
