"""Track B (V4.3) M1/M2 causal entry counterfactuals: cooldown & side slot caps."""

from __future__ import annotations

from collections import defaultdict
import heapq
from typing import Any

from . import BPS_DENOM, COHORT_F3, NS_PER_HOUR
from .loader_deep import SnapshotData, TradeRec

_BE_48H_NS = 48 * NS_PER_HOUR


def _trade_neu_delta_e8(t: TradeRec) -> int:
    """Return neutral MTM counterfactual delta for vetoing trade t."""
    return -t.upnl_e8 if t.is_open else -t.realized_net_e8


def _make_veto_effect(t: TradeRec) -> dict[str, Any]:
    """Build exact Agent-3 counterfactual effect record for a vetoed entry."""
    if t.is_open:
        d_real = 0
        d_upnl = -t.upnl_e8
        neu = -t.upnl_e8
        pes = -max(t.upnl_e8, (t.notional_e8 * 8) // BPS_DENOM)
        opt = -min(t.upnl_e8, -(t.notional_e8 * 1950) // BPS_DENOM - t.entry_fee_e8)
        saved_liq = 0
        fa_loss = max(0, -neu)
    else:
        d_real = -t.realized_net_e8
        d_upnl = 0
        pes = neu = opt = -t.realized_net_e8
        saved_liq = -t.realized_net_e8 if t.is_liq else 0
        fa_loss = 0 if t.is_liq else max(0, -d_real)
    is_be_ge48 = bool(t.is_be_decay and (t.close_ts_ns - t.entry_ts_ns) >= _BE_48H_NS)
    return {
        "uid": t.uid,
        "arm": t.arm,
        "tier": t.tier,
        "symbol": t.symbol,
        "side": t.side,
        "decision_pulse": t.entry_pulse,
        "decision_ts_ns": t.entry_ts_ns,
        "action": "VETO",
        "delta_realized_e8": d_real,
        "delta_upnl_e8": d_upnl,
        "delta_mtm_pes_e8": pes,
        "delta_mtm_neu_e8": neu,
        "delta_mtm_opt_e8": opt,
        "cut_net_e8": 0,
        "is_liq_avoided": bool(t.is_liq),
        "is_tp_sac": bool(t.is_tp),
        "is_be_decay_ge48h": is_be_ge48,
        "neff_cluster_id": t.neff_cluster_id,
        "is_open": bool(t.is_open),
        "is_proxy_1m": False,
        "saved_liq_e8": saved_liq,
        "fa_loss_e8": fa_loss,
    }


def _simulate_m1_cooldown(all_trades: list[TradeRec], cd_hours: int) -> list[TradeRec]:
    """Causal same-(symbol, side) cooldown per (arm, tier, symbol, side).

    A vetoed trade never opens and therefore never emits a future LIQ_CLOSE.
    """
    cd_ns = cd_hours * NS_PER_HOUR
    by_key: dict[tuple[str, str, str, str], list[TradeRec]] = defaultdict(list)
    for t in all_trades:
        by_key[(t.arm, t.tier, t.symbol, t.side)].append(t)

    vetoed: list[TradeRec] = []
    for grp in by_key.values():
        grp.sort(key=lambda t: (t.entry_ts_ns, t.close_ts_ns, t.symbol, t.side, t.uid))
        pending_liq_closes: list[int] = []
        cooldown_until = -1
        for t in grp:
            while pending_liq_closes and pending_liq_closes[0] <= t.entry_ts_ns:
                liq_ts = heapq.heappop(pending_liq_closes)
                cooldown_until = max(cooldown_until, liq_ts + cd_ns)
            if cooldown_until >= 0 and t.entry_ts_ns <= cooldown_until:
                vetoed.append(t)
            elif t.is_liq:
                heapq.heappush(pending_liq_closes, t.close_ts_ns)
    return vetoed


def _simulate_m2_side_cap(all_trades: list[TradeRec], cap: int, eof_ts_ns: int) -> list[TradeRec]:
    """Causal concurrent open-position cap per (arm, tier, side) via min-heap."""
    by_key: dict[tuple[str, str, str], list[TradeRec]] = defaultdict(list)
    for t in all_trades:
        by_key[(t.arm, t.tier, t.side)].append(t)

    vetoed: list[TradeRec] = []
    for grp in by_key.values():
        grp.sort(key=lambda t: (t.entry_ts_ns, t.close_ts_ns, t.symbol, t.side, t.uid))
        active_closes: list[int] = []
        for t in grp:
            while active_closes and active_closes[0] <= t.entry_ts_ns:
                heapq.heappop(active_closes)
            if len(active_closes) >= cap:
                vetoed.append(t)
            else:
                close_ts = (max(eof_ts_ns, t.entry_ts_ns) + 1) if t.is_open else t.close_ts_ns
                heapq.heappush(active_closes, close_ts)
    return vetoed


def _package_candidate(
    cand_id: str,
    family: str,
    rule_spec: dict[str, Any],
    vetoed: list[TradeRec],
    target_arms: set[str],
    placebo_pool: dict[tuple[str, str, str, str], list[int]],
) -> dict[str, Any]:
    """Package counterfactual effects and placebo metadata into Agent-3 contract."""
    vetoed_sorted = sorted(
        vetoed,
        key=lambda t: (t.entry_ts_ns, t.arm, t.tier, t.symbol, t.side, t.uid),
    )
    effects = [_make_veto_effect(t) for t in vetoed_sorted]
    obs_k: dict[tuple[str, str, str, str], int] = defaultdict(int)
    obs_e8 = 0
    for t, eff in zip(vetoed_sorted, effects):
        if t.arm in target_arms:
            obs_k[(t.arm, t.tier, t.symbol, t.side)] += 1
            obs_e8 += eff["delta_mtm_neu_e8"]
    return {
        "cand_id": cand_id,
        "family": family,
        "rule_spec": rule_spec,
        "supports_v41": True,
        "effects_by_friction": {"Base": effects, "Stress_25": effects, "Stress_50": effects},
        "placebo_pool_by_stratum": placebo_pool,
        "placebo_obs_k_by_stratum": dict(obs_k),
        "placebo_obs_e8": obs_e8,
        "no_cd_ablation": None,
        "false_alarm_asymmetry": None,
        "extra_diagnostics": {},
    }


def evaluate_m1_m2(snapshot: SnapshotData) -> dict[str, dict[str, Any]]:
    """Evaluate M1_CD_4H, M1_CD_6H, M2_CAP_SIDE_4, and M2_CAP_SIDE_3 on SnapshotData."""
    all_trades = [*snapshot.trades, *snapshot.open_positions]
    f3_set = set(COHORT_F3)
    has_f3 = any(t.arm in f3_set for t in all_trades)
    target_arms = f3_set if has_f3 else {t.arm for t in all_trades}

    placebo_pool: dict[tuple[str, str, str, str], list[int]] = defaultdict(list)
    for t in all_trades:
        if t.arm in target_arms:
            placebo_pool[(t.arm, t.tier, t.symbol, t.side)].append(_trade_neu_delta_e8(t))
    pool_dict = dict(placebo_pool)

    specs = (
        ("M1_CD_4H", "M1_Cooldown", {"kind": "liq_cooldown", "hours": 4, "scope": "arm_tier_sym_side"}, _simulate_m1_cooldown(all_trades, 4)),
        ("M1_CD_6H", "M1_Cooldown", {"kind": "liq_cooldown", "hours": 6, "scope": "arm_tier_sym_side"}, _simulate_m1_cooldown(all_trades, 6)),
        ("M2_CAP_SIDE_4", "M2_SideCap", {"kind": "side_open_cap", "max_slots": 4, "scope": "arm_tier_side"}, _simulate_m2_side_cap(all_trades, 4, snapshot.eof_ts_ns)),
        ("M2_CAP_SIDE_3", "M2_SideCap", {"kind": "side_open_cap", "max_slots": 3, "scope": "arm_tier_side"}, _simulate_m2_side_cap(all_trades, 3, snapshot.eof_ts_ns)),
    )
    return {
        cid: _package_candidate(cid, fam, rspec, vetoed, target_arms, pool_dict)
        for cid, fam, rspec, vetoed in specs
    }
