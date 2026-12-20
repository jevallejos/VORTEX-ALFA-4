"""Exact i128 E8 surgical MTM ceiling-cut cycle engine for LAB-FUT-01."""
from __future__ import annotations

from bisect import bisect_left, bisect_right
from dataclasses import dataclass

from . import ALL_POLICIES, BANDS_BPS, BPS_DENOM, L5_REGIMES, SCALE, THIN_5
from .loader_fut01 import PortfolioData, PositionRec, PulseRec

_ = BANDS_BPS
_FALLBACK_MED: tuple[int, int, int] = (10_000 * SCALE, 10_000 * SCALE, 5 * SCALE)


@dataclass(slots=True)
class CutPosDetail:
    """Exact E8 attribution record for a single surgically cut position."""

    pos_id: str
    symbol: str
    side: str
    cut_pulse: int
    cut_ts_s: int
    age_s: int
    exit_reason_orig: str
    is_eof_censored: bool
    is_thin5: bool
    notional_e8: int
    l5_exit_e8: int
    cut_net_e8: int
    ctrl_neu_e8: int
    delta_pes_e8: int
    delta_neu_e8: int
    delta_opt_e8: int
    friction_e8: int
    slot_bonus_e8: int
    amputated_tp: bool
    amputated_be_decay: bool
    avoided_liq: bool


@dataclass(slots=True)
class SimResult:
    """Exact E8 portfolio simulation result for one policy/band/regime run."""

    corpus_id: str
    arm: str
    tier: str
    is_small: bool
    policy: str
    band_bps: int
    regime: str
    cooldown: str
    w_0_e8: int
    final_w_cycle_e8: int
    end_op_wallet_e8: int
    end_vault_locked_e8: int
    end_mtm_e8: int
    end_realized_net_e8: int
    n_cuts: int
    n_pos_cut: int
    n_liqs: int
    max_dd_bps: int
    max_abs_drift_e8: int
    cold_start_coma: bool
    sweep_friction_e8: int
    delta_pes_e8: int
    delta_neu_e8: int
    delta_opt_e8: int
    slot_bonus_e8: int
    amputated_tp_cnt: int
    ctrl_tp_cnt: int
    amputated_be_decay_cnt: int
    cut_details: list[CutPosDetail]
    equity_curve_e8: list[int]
    eligible_red_by_pulse: dict[int, list[CutPosDetail]]


def calc_convex_l5_friction_e8(
    symbol: str, side: str, notional_e8: int, l5_exit_e8: int, spread_bps_e8: int, regime: str,
) -> tuple[int, int, int]:
    """Return (friction_cost_e8, total_bps_e8, rho_e8) in exact E8 integer math."""
    _ = side
    rho_e8 = (notional_e8 * SCALE) // max(l5_exit_e8, 1)
    min_rho_e8, excess_rho_e8 = min(rho_e8, SCALE), max(rho_e8 - SCALE, 0)
    base_bps_e8 = 550_000_000 + (max(spread_bps_e8, 0) // 2) + (25 * min_rho_e8) // 10 + 15 * excess_rho_e8
    if regime == "L5_Base":
        addon_bps_e8 = 0
    elif regime == "L5_Stress_25":
        addon_bps_e8 = 2_500_000_000 if symbol in THIN_5 else 1_000_000_000
    elif regime == "L5_Hard_50":
        addon_bps_e8 = 5_000_000_000
    else:
        raise ValueError(f"Unknown L5 regime: {regime}")
    total_bps_e8 = base_bps_e8 + addon_bps_e8
    cost_e8 = (notional_e8 * total_bps_e8 + 500_000_000_000) // 1_000_000_000_000
    return (cost_e8, total_bps_e8, rho_e8)


def pos_mark_upnl_e8(pos: PositionRec, mark_e8: int) -> int:
    """Return exact E8 mark unrealized PnL for LONG or SHORT position."""
    diff = (mark_e8 - pos.entry_price_e8) if pos.side == "LONG" else (pos.entry_price_e8 - mark_e8)
    return (diff * pos.qty_e8) // SCALE


def lookup_market(pf: PortfolioData, pulse: int, symbol: str, fallback_price_e8: int) -> tuple[int, int, int, int]:
    """Causal lookup of (mark_e8, bid_l5_e8, ask_l5_e8, spread_bps_e8) at pulse."""
    med = pf.l5_medians.get(symbol) or pf.l5_medians.get("__GLOBAL__", _FALLBACK_MED)
    row = pf.market_by_pulse.get(pulse, {}).get(symbol)
    if row is None:
        return (fallback_price_e8, med[0], med[1], med[2])
    m, b, a, s = row
    return (m if m > 0 else fallback_price_e8, b if b > 0 else med[0], a if a > 0 else med[1], s if s > 0 else med[2])


def _compute_max_dd_bps(w_0_e8: int, equity_curve_e8: list[int]) -> int:
    """Compute peak-to-trough drawdown in integer bps along equity_curve_e8."""
    if not equity_curve_e8:
        return 0
    peak_e8, max_dd = max(w_0_e8, equity_curve_e8[0]), 0
    for eq in equity_curve_e8:
        if eq > peak_e8:
            peak_e8 = eq
        elif peak_e8 > 0:
            max_dd = max(max_dd, ((peak_e8 - eq) * BPS_DENOM) // max(peak_e8, 1))
    return max_dd


def _build_cut_detail(
    pf: PortfolioData, pos: PositionRec, pulse_rec: PulseRec, upnl_e8: int,
    friction_e8: int, notional_i: int, l5_exit_i: int, win_ctx: tuple[int, int, int, list[int], int],
) -> CutPosDetail:
    """Build exact CutPosDetail counterfactual & Manski bounds for one cut."""
    win_max_p, win_max_ts_s, last_corp_p, veto_pulses, mean_closed_e8 = win_ctx
    fee_adj = 0 if pf.entry_fee_booked_at_open else pos.entry_fee_e8
    cut_net_e8 = upnl_e8 - fee_adj - friction_e8
    is_eof = pos.close_ts_s == -1 or pos.close_ts_s > win_max_ts_s
    if not is_eof:
        ctrl_neu_e8 = pos.real_net_pnl_e8 + (pos.entry_fee_e8 if pf.entry_fee_booked_at_open else 0)
    elif win_max_p == last_corp_p:
        ctrl_neu_e8 = pos.eof_upnl_e8
    else:
        ctrl_neu_e8 = pos_mark_upnl_e8(pos, lookup_market(pf, win_max_p, pos.symbol, pos.entry_price_e8)[0])
    delta_neu_e8 = cut_net_e8 - ctrl_neu_e8
    if is_eof:
        tp_rec = max(ctrl_neu_e8, (pos.notional_e8 * pf.median_tp_roi_bps) // BPS_DENOM)
        liq_loss = min(ctrl_neu_e8, -abs(pos.margin_e8) if pos.margin_e8 > 0 else -(pos.notional_e8 // 10))
        delta_pes_e8, delta_opt_e8 = cut_net_e8 - tp_rec, cut_net_e8 - liq_loss
    else:
        delta_pes_e8 = delta_opt_e8 = delta_neu_e8
    end_p = win_max_p if (is_eof or pos.close_pulse == -1) else min(pos.close_pulse, win_max_p)
    end_ts = win_max_ts_s if is_eof else pos.close_ts_s
    dur_s = max(0, end_ts - pulse_rec.ts_s)
    vetos = (bisect_right(veto_pulses, end_p) - bisect_left(veto_pulses, pulse_rec.pulse)) if end_p >= pulse_rec.pulse else 0
    cap_trades = min(vetos, max(1, dur_s // max(pf.median_trade_dur_s, 60))) if (vetos > 0 and dur_s >= 60) else 0
    r_low = pos.exit_reason.lower()
    return CutPosDetail(
        pos.pos_id, pos.symbol, pos.side, pulse_rec.pulse, pulse_rec.ts_s, pulse_rec.ts_s - pos.open_ts_s,
        pos.exit_reason, is_eof, pos.symbol in THIN_5, notional_i, l5_exit_i, cut_net_e8, ctrl_neu_e8,
        delta_pes_e8, delta_neu_e8, delta_opt_e8, friction_e8, max(0, (mean_closed_e8 // 2) * cap_trades),
        (not is_eof) and ("takeprofit" in r_low), (not is_eof) and ("breakeven" in r_low or "be_decay" in r_low),
        (not is_eof) and ("liquidation" in r_low),
    )


def _select_snap(
    pf: PortfolioData, pulse_int: int, open_sim: dict[str, PositionRec], last_mark: dict[str, int],
) -> list[tuple[PositionRec, int, int, int, int]]:
    """Evaluate (pos, spread_bps_e8, upnl_e8, notional_e8, l5_exit_e8) for open positions."""
    snap: list[tuple[PositionRec, int, int, int, int]] = []
    for p in open_sim.values():
        mk, bl5, al5, spr = lookup_market(pf, pulse_int, p.symbol, last_mark.get(p.symbol, p.entry_price_e8))
        not_i = (abs(p.qty_e8) * mk) // SCALE if (p.qty_e8 > 0 and mk > 0) else p.notional_e8
        snap.append((p, spr, pos_mark_upnl_e8(p, mk), not_i, bl5 if p.side == "LONG" else al5))
    return snap


def _build_placebo(
    pf: PortfolioData, t: PulseRec, snap: list[tuple[PositionRec, int, int, int, int]],
    min_age_s: int, win_ctx: tuple[int, int, int, list[int], int],
) -> list[CutPosDetail]:
    """Build L5_Base counterfactual CutPosDetails for mature red positions at pulse t."""
    return [
        _build_cut_detail(pf, p, t, upnl, calc_convex_l5_friction_e8(p.symbol, p.side, not_i, l5_i, spr, "L5_Base")[0], not_i, l5_i, win_ctx)
        for p, spr, upnl, not_i, l5_i in snap if upnl < 0 and (t.ts_s - p.open_ts_s) >= min_age_s
    ]


def simulate_portfolio(
    pf: PortfolioData, policy: str, band_bps: int, regime: str = "L5_Base", cooldown: str = "KEEP_30M",
    ex_sub1s: bool = False, pulse_window: tuple[int | None, int | None] | None = None,
    excluded_symbols: frozenset[str] | None = None, collect_placebo: bool = False,
) -> SimResult:
    """Run exact causal pulse-by-pulse i128 E8 simulation on pf."""
    if policy not in ALL_POLICIES or regime not in L5_REGIMES or cooldown not in ("KEEP_30M", "CD_4H"):
        raise ValueError(f"Invalid sim config: policy={policy} regime={regime} cooldown={cooldown}")
    if pulse_window is None:
        active_indices = list(range(len(pf.pulses)))
    else:
        min_p, max_p = pulse_window
        active_indices = [i for i, pr in enumerate(pf.pulses) if (min_p is None or pr.pulse >= min_p) and (max_p is None or pr.pulse <= max_p)]
    if not active_indices:
        return SimResult(
            pf.corpus_id, pf.arm, pf.tier, pf.is_small, policy, band_bps, regime, cooldown,
            pf.w_0_e8, pf.w_0_e8, pf.w_0_e8, 0, pf.w_0_e8, 0, 0, 0, 0, 0, 0, False, 0, 0, 0, 0, 0, 0, 0, 0, [], [], {},
        )
    idx0, idx_last = active_indices[0], active_indices[-1]
    win_max_p, win_max_ts_s = pf.pulses[idx_last].pulse, pf.pulses[idx_last].ts_s
    last_corp_p, veto_pulses = pf.pulses[-1].pulse, sorted(pf.slot_veto_pulses)
    if idx0 > 0:
        prior = pf.pulses[idx0 - 1]
        prev_ts_s, op_wallet_e8, vault_locked_e8 = prior.ts_s, prior.op_wallet_e8, prior.vault_locked_e8
        base_realized_e8 = op_wallet_e8 + vault_locked_e8
        w_cycle_0_e8 = max(pf.w_0_e8, base_realized_e8)
        prev_obs_op, prev_obs_vault = op_wallet_e8, vault_locked_e8
    else:
        prev_ts_s, op_wallet_e8, vault_locked_e8 = -(1 << 60), pf.w_0_e8, 0
        base_realized_e8 = w_cycle_0_e8 = pf.w_0_e8
        prev_obs_op, prev_obs_vault = pf.w_0_e8, 0
    prev_obs_realized, gc_e8, liq_debt_e8 = base_realized_e8, 0, 0
    static_excl = frozenset(p.pos_id for p in pf.positions if (excluded_symbols and p.symbol in excluded_symbols) or (ex_sub1s and p.is_sub1s))
    opens_sorted = sorted(pf.positions, key=lambda x: (x.open_ts_s, x.open_pulse, x.pos_id))
    closes_sorted = sorted((x for x in pf.positions if x.close_ts_s != -1), key=lambda x: (x.close_ts_s, x.close_pulse, x.pos_id))
    open_ptr = close_ptr = closed_pnl_sum = closed_pnl_cnt = 0
    open_sim: dict[str, PositionRec] = {}
    removed_ids: set[str] = set()
    baseline_open_removed: set[str] = set()
    cd_until: dict[tuple[str, str], int] = {}
    last_mark: dict[str, int] = {}
    for i in range(idx0):
        for sym, row in pf.market_by_pulse.get(pf.pulses[i].pulse, {}).items():
            if row[0] > 0:
                last_mark[sym] = row[0]
    while open_ptr < len(opens_sorted) and opens_sorted[open_ptr].open_ts_s <= prev_ts_s:
        p = opens_sorted[open_ptr]; open_ptr += 1
        if p.close_ts_s == -1 or p.close_ts_s > prev_ts_s:
            if p.pos_id in static_excl:
                removed_ids.add(p.pos_id); baseline_open_removed.add(p.pos_id)
            else:
                open_sim[p.pos_id] = p
    while close_ptr < len(closes_sorted) and closes_sorted[close_ptr].close_ts_s <= prev_ts_s:
        p = closes_sorted[close_ptr]; close_ptr += 1
        if p.pos_id not in static_excl:
            closed_pnl_sum += p.real_net_pnl_e8; closed_pnl_cnt += 1
    n_cuts = n_pos_cut = n_liqs = ctrl_tp_cnt = sweep_friction_e8 = max_abs_drift_e8 = 0
    saw_ceiling = saw_blocked_cut = False
    cut_details: list[CutPosDetail] = []
    equity_curve_e8: list[int] = []
    eligible_red_by_pulse: dict[int, list[CutPosDetail]] = {}
    is_red_pol = policy in ("POL_B1_RED_60M", "POL_B2_RED_30M")
    min_age_s = 3600 if policy == "POL_B1_RED_60M" else (1800 if policy == "POL_B2_RED_30M" else 0)
    for idx in active_indices:
        t = pf.pulses[idx]
        for sym, row in pf.market_by_pulse.get(t.pulse, {}).items():
            if row[0] > 0:
                last_mark[sym] = row[0]
        removed_cf_e8 = 0
        while open_ptr < len(opens_sorted) and opens_sorted[open_ptr].open_ts_s <= t.ts_s:
            p = opens_sorted[open_ptr]; open_ptr += 1
            excl = p.pos_id in static_excl
            is_cd = (not excl) and cooldown == "CD_4H" and t.ts_s < cd_until.get((p.symbol, p.side), -1)
            if excl or is_cd:
                removed_ids.add(p.pos_id); baseline_open_removed.add(p.pos_id)
                if pf.entry_fee_booked_at_open:
                    removed_cf_e8 -= p.entry_fee_e8
            else:
                open_sim[p.pos_id] = p
        while close_ptr < len(closes_sorted) and closes_sorted[close_ptr].close_ts_s <= t.ts_s:
            p = closes_sorted[close_ptr]; close_ptr += 1
            open_sim.pop(p.pos_id, None); baseline_open_removed.discard(p.pos_id)
            if p.pos_id in removed_ids:
                removed_cf_e8 += p.real_net_pnl_e8 + (p.entry_fee_e8 if pf.entry_fee_booked_at_open else 0)
            elif "liquidation" in p.exit_reason.lower() and p.real_net_pnl_e8 < 0:
                liq_debt_e8 += -p.real_net_pnl_e8; n_liqs += 1
            if p.pos_id not in static_excl:
                closed_pnl_sum += p.real_net_pnl_e8; closed_pnl_cnt += 1
                if "takeprofit" in p.exit_reason.lower():
                    ctrl_tp_cnt += 1
        obs_realized_t = t.op_wallet_e8 + t.vault_locked_e8
        step_realized_e8 = (obs_realized_t - prev_obs_realized) - removed_cf_e8
        gc_e8 += step_realized_e8
        if not removed_ids and n_cuts == 0:
            op_wallet_e8 += t.op_wallet_e8 - prev_obs_op; vault_locked_e8 += t.vault_locked_e8 - prev_obs_vault
        else:
            op_wallet_e8 += step_realized_e8
        prev_obs_realized, prev_obs_op, prev_obs_vault = obs_realized_t, t.op_wallet_e8, t.vault_locked_e8
        need_placebo = collect_placebo and is_red_pol and bool(open_sim)
        snap = _select_snap(pf, t.pulse, open_sim, last_mark) if (open_sim and (baseline_open_removed or need_placebo)) else None
        sim_open_upnl_e8 = 0 if not open_sim else (sum(x[2] for x in snap) if baseline_open_removed else t.open_upnl_e8)  # type: ignore[arg-type]
        e_total_mtm_e8 = op_wallet_e8 + vault_locked_e8 + sim_open_upnl_e8
        win_ctx = (win_max_p, win_max_ts_s, last_corp_p, veto_pulses, (closed_pnl_sum // closed_pnl_cnt) if closed_pnl_cnt > 0 else 0)
        if need_placebo and snap and (plac := _build_placebo(pf, t, snap, min_age_s, win_ctx)):
            eligible_red_by_pulse[t.pulse] = plac
        triggered = e_total_mtm_e8 >= ((w_cycle_0_e8 * (BPS_DENOM + band_bps)) // BPS_DENOM)
        saw_ceiling = saw_ceiling or triggered
        if policy != "CTRL_HOLD" and triggered and open_sim:
            if snap is None:
                snap = _select_snap(pf, t.pulse, open_sim, last_mark)
            s_cut = snap if policy == "POL_A_FULL" else [it for it in snap if it[2] < 0 and (t.ts_s - it[0].open_ts_s) >= min_age_s]
            if s_cut:
                cands = [(p, up, n_i, l5_i, calc_convex_l5_friction_e8(p.symbol, p.side, n_i, l5_i, spr, regime)[0]) for p, spr, up, n_i, l5_i in s_cut]
                cut_gross_e8, c_sweep_e8 = sum(c[1] for c in cands), sum(c[4] for c in cands)
                fee_adj_e8 = sum(0 if pf.entry_fee_booked_at_open else c[0].entry_fee_e8 for c in cands)
                net_cycle_cf = gc_e8 + cut_gross_e8 - fee_adj_e8 - c_sweep_e8
                if is_red_pol and net_cycle_cf <= 0:
                    saw_blocked_cut = True
                else:
                    op_wallet_e8 += cut_gross_e8 - fee_adj_e8 - c_sweep_e8
                    sweep_friction_e8 += c_sweep_e8
                    surplus_e8 = max(0, net_cycle_cf)
                    if liq_debt_e8 > 0 and surplus_e8 > 0:
                        liq_debt_e8 -= min(liq_debt_e8, surplus_e8)
                    if op_wallet_e8 > pf.w_0_e8 and liq_debt_e8 == 0:
                        excess_e8 = op_wallet_e8 - pf.w_0_e8; op_wallet_e8 -= excess_e8; vault_locked_e8 += excess_e8
                    w_cycle_0_e8 = max(w_cycle_0_e8, op_wallet_e8 + vault_locked_e8)
                    gc_e8, n_cuts, n_pos_cut, cd_exp = 0, n_cuts + 1, n_pos_cut + len(cands), t.ts_s + 14400
                    for p, up, n_i, l5_i, c_i in cands:
                        removed_ids.add(p.pos_id); baseline_open_removed.add(p.pos_id); open_sim.pop(p.pos_id, None)
                        cd_until[(p.symbol, p.side)] = max(cd_until.get((p.symbol, p.side), -1), cd_exp)
                        cut_details.append(_build_cut_detail(pf, p, t, up, c_i, n_i, l5_i, win_ctx))
                    sim_open_upnl_e8 = 0 if not open_sim else sum(x[2] for x in snap if x[0].pos_id in open_sim)
                    e_total_mtm_e8 = op_wallet_e8 + vault_locked_e8 + sim_open_upnl_e8
        max_abs_drift_e8 = max(max_abs_drift_e8, abs(e_total_mtm_e8 - (op_wallet_e8 + vault_locked_e8 + sim_open_upnl_e8)))
        equity_curve_e8.append(e_total_mtm_e8)
    end_mtm_e8 = equity_curve_e8[-1]
    return SimResult(
        pf.corpus_id, pf.arm, pf.tier, pf.is_small, policy, band_bps, regime, cooldown,
        pf.w_0_e8, w_cycle_0_e8, op_wallet_e8, vault_locked_e8, end_mtm_e8,
        (op_wallet_e8 + vault_locked_e8) - base_realized_e8, n_cuts, n_pos_cut, n_liqs,
        _compute_max_dd_bps(pf.w_0_e8, equity_curve_e8), max_abs_drift_e8,
        is_red_pol and (n_cuts == 0) and (saw_ceiling or saw_blocked_cut or end_mtm_e8 < pf.w_0_e8),
        sweep_friction_e8, sum(d.delta_pes_e8 for d in cut_details), sum(d.delta_neu_e8 for d in cut_details),
        sum(d.delta_opt_e8 for d in cut_details), sum(d.slot_bonus_e8 for d in cut_details),
        sum(1 for d in cut_details if d.amputated_tp), ctrl_tp_cnt,
        sum(1 for d in cut_details if d.amputated_be_decay), cut_details, equity_curve_e8, eligible_red_by_pulse,
    )
