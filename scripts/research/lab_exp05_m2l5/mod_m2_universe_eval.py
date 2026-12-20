"""M2 clean-universe evaluation (H43-09, Placebo 500x, Slot Governance Gate 6)."""

from __future__ import annotations

from collections import defaultdict
import math
import random

if __package__:
    from . import CAPITAL_4TIERS_E8, DYN_CLEAN_14, E8, H1_CUTOFF_PULSE, HIVOL_12, L5_CLEAN_13, PRE_V5_CUTOFF_PULSE, STANDARD_12, THIN_5, UNIVERSE_18
    from .loader_exp05_m2 import ArmData, VaultData
    from .mod_exp05_fsm import SymbolFsmTimeline, count_n_eff, eval_static_exp05, is_entry_blocked
else:
    from lab_exp05_m2l5 import CAPITAL_4TIERS_E8, DYN_CLEAN_14, E8, H1_CUTOFF_PULSE, HIVOL_12, L5_CLEAN_13, PRE_V5_CUTOFF_PULSE, STANDARD_12, THIN_5, UNIVERSE_18
    from loader_exp05_m2 import ArmData, VaultData
    from mod_exp05_fsm import SymbolFsmTimeline, count_n_eff, eval_static_exp05, is_entry_blocked


def _arm_mtm_e8(arm: ArmData) -> int:
    return sum(arm.mtm_e8.values()) if isinstance(arm.mtm_e8, dict) else int(arm.mtm_e8)


def _in_pulse(entry_p: int, pr: tuple[int | None, int | None] | None) -> bool:
    if pr is None:
        return True
    lo, hi = pr
    return (lo is None or entry_p >= lo) and (hi is None or entry_p <= hi)


def _win_hours(vault: VaultData, pr: tuple[int | None, int | None] | None) -> float:
    if pr is None:
        return vault.hours
    lo, hi = pr
    tot_p = max(1, vault.max_pulse - vault.min_pulse + 1)
    s_lo = vault.min_pulse if lo is None else max(vault.min_pulse, lo)
    s_hi = vault.max_pulse if hi is None else min(vault.max_pulse, hi)
    return vault.hours * max(0, s_hi - s_lo + 1) / tot_p


def _eff_l5(rec_l5: int, sym: str, l5_med: dict[str, int] | None) -> int:
    return rec_l5 if rec_l5 >= 0 else (l5_med.get(sym, -1) if l5_med else -1)


def _clamp_l5_e8(val_e8: int, notional_e8: int, eff_l5: int) -> int:
    if 0 <= eff_l5 < notional_e8 and notional_e8 > 0:
        return (-1 if val_e8 < 0 else 1) * ((abs(val_e8) * eff_l5) // notional_e8)
    return val_e8


def _z_and_p(obs: int, nulls: list[int]) -> tuple[float, float]:
    n = len(nulls)
    if n == 0:
        return 1.0, 0.0
    p = (1 + sum(1 for v in nulls if v >= obs)) / (1 + n)
    mean = sum(nulls) / n
    sd = math.sqrt(sum(((v - mean) / E8) ** 2 for v in nulls) / n) * E8
    return p, ((obs - mean) / sd if sd > 0.0 else 0.0)


def _add_seg(seg: dict[str, int], sym: str, tg: str, val: int) -> None:
    if tg in ("Small", "Large"):
        seg[tg] += val
    seg["eden" if sym == "EDENUSDT" else "ex_eden"] += val
    seg["strk" if sym == "STRKUSDT" else "ex_strk"] += val


def _metrics_from_recs(
    trades: list, opens: list, hours: float, l5_med: dict[str, int] | None
) -> dict:
    n_tr = len(trades)
    wins = liqs = rnet_e8 = rnet_ex1s_e8 = rnet_l5_e8 = rnet_h43_e8 = 0
    f_gt_l5 = hold_lt_1s = q_valid = q_gt = l5_cov = bv05_cov = 0
    raw_seg = {k: 0 for k in ("Small", "Large", "eden", "ex_eden", "strk", "ex_strk")}
    h43_seg = dict(raw_seg)
    liq_list = []
    for t in trades:
        wins += int(t.is_win)
        if t.is_liq:
            liqs += 1
            liq_list.append(t)
        l5_cov += int(t.l5_e8 >= 0)
        bv05_cov += int(t.queue_wait_ms >= 0)
        eff_l5 = _eff_l5(t.l5_e8, t.symbol, l5_med)
        f_gt_l5 += int(0 <= eff_l5 < t.notional_e8)
        sub1s = 0 <= t.hold_ms < 1000
        hold_lt_1s += int(sub1s)
        if t.queue_wait_ms >= 0 and t.hold_ms >= 0:
            q_valid += 1
            q_gt += int(t.queue_wait_ms > t.hold_ms)
        pnl = t.net_pnl_e8
        clamped = _clamp_l5_e8(pnl, t.notional_e8, eff_l5)
        h43_v = 0 if sub1s else clamped
        rnet_e8 += pnl
        rnet_ex1s_e8 += 0 if sub1s else pnl
        rnet_l5_e8 += clamped
        rnet_h43_e8 += h43_v
        _add_seg(raw_seg, t.symbol, t.tier_group, pnl)
        _add_seg(h43_seg, t.symbol, t.tier_group, h43_v)

    upnl_e8 = upnl_l5_e8 = 0
    for o in opens:
        u = o.upnl_e8
        u_c = _clamp_l5_e8(u, o.notional_e8, _eff_l5(o.l5_e8, o.symbol, l5_med))
        upnl_e8 += u
        upnl_l5_e8 += u_c
        _add_seg(raw_seg, o.symbol, o.tier_group, u)
        _add_seg(h43_seg, o.symbol, o.tier_group, u_c)

    mtm_raw, mtm_h43 = rnet_e8 + upnl_e8, rnet_h43_e8 + upnl_l5_e8
    return {
        "trades": n_tr, "open_count": len(opens), "tph": (n_tr / hours if hours > 0 else 0.0),
        "wins": wins, "wr_pct": (100.0 * wins / n_tr if n_tr else 0.0), "liqs": liqs, "neff": count_n_eff(liq_list),
        "rnet_e8": rnet_e8, "upnl_e8": upnl_e8, "mtm_raw_e8": mtm_raw, "mtm_pct_3300": 100.0 * mtm_raw / CAPITAL_4TIERS_E8,
        "f_gt_l5_pct": (100.0 * f_gt_l5 / n_tr if n_tr else 0.0), "hold_lt_1s_pct": (100.0 * hold_lt_1s / n_tr if n_tr else 0.0),
        "queue_gt_hold_pct": (100.0 * q_gt / q_valid if q_valid else 0.0), "l5_coverage_pct": (100.0 * l5_cov / n_tr if n_tr else 0.0),
        "bv05_coverage_pct": (100.0 * bv05_cov / n_tr if n_tr else 0.0), "mtm_ex_sub1s_e8": rnet_ex1s_e8 + upnl_e8,
        "mtm_l5_100_e8": rnet_l5_e8 + upnl_l5_e8, "mtm_h43_09_real_e8": mtm_h43, "h43_09_pct_3300": 100.0 * mtm_h43 / CAPITAL_4TIERS_E8,
        "rnet_h43_09_e8": rnet_h43_e8, "upnl_h43_09_e8": upnl_l5_e8,
        "small_mtm_e8": raw_seg["Small"], "large_mtm_e8": raw_seg["Large"], "eden_mtm_e8": raw_seg["eden"],
        "ex_eden_mtm_e8": raw_seg["ex_eden"], "strk_mtm_e8": raw_seg["strk"], "ex_strk_mtm_e8": raw_seg["ex_strk"],
        "small_h43_09_e8": h43_seg["Small"], "large_h43_09_e8": h43_seg["Large"], "eden_h43_09_e8": h43_seg["eden"],
        "ex_eden_h43_09_e8": h43_seg["ex_eden"], "strk_h43_09_e8": h43_seg["strk"], "ex_strk_h43_09_e8": h43_seg["ex_strk"],
    }


def compute_h43_09_metrics(
    arm: ArmData, universe: frozenset[str], hours: float,
    market_l5_median: dict[str, int] | None = None,
    pulse_range: tuple[int | None, int | None] | None = None,
) -> dict:
    """Compute exact integer E8 raw and H43-09 liquidity-clamped metrics."""
    trades = [t for t in arm.trades if t.symbol in universe and _in_pulse(t.entry_p, pulse_range)]
    opens = [o for o in arm.open_positions if o.symbol in universe and _in_pulse(o.entry_p, pulse_range)]
    return _metrics_from_recs(trades, opens, hours, market_l5_median)


def _compute_cf_h43_09_metrics(
    arm: ArmData, fsm_map: dict[str, SymbolFsmTimeline], universe: frozenset[str],
    hours: float, market_l5_median: dict[str, int] | None,
    pulse_range: tuple[int | None, int | None] | None = None,
) -> dict:
    trades = [t for t in arm.trades if t.symbol in universe and _in_pulse(t.entry_p, pulse_range) and not is_entry_blocked(fsm_map.get(t.symbol), t.entry_ts_ns, t.side)[0]]
    opens = [o for o in arm.open_positions if o.symbol in universe and _in_pulse(o.entry_p, pulse_range) and not is_entry_blocked(fsm_map.get(o.symbol), o.entry_ts_ns, o.side)[0]]
    return _metrics_from_recs(trades, opens, hours, market_l5_median)


def _compute_v5_l5_medians(v5: VaultData) -> tuple[dict[str, int], dict[str, dict]]:
    med_e8, table = {}, {}
    for sym in sorted(UNIVERSE_18 | set(v5.market)):
        ms = v5.market.get(sym)
        vals = sorted(v for v in ms.l5_e8 if v >= 0) if ms is not None else []
        if not vals:
            vals = sorted(t.l5_e8 for a in v5.arms.values() for t in a.trades if t.symbol == sym and t.l5_e8 >= 0)
        n = len(vals)
        med = -1 if n == 0 else (vals[n // 2] if n % 2 else (vals[n // 2 - 1] + vals[n // 2]) // 2)
        med_e8[sym] = med
        table[sym] = {
            "med_min_l5_byb_e8": med, "med_min_l5_byb_usd": (med / E8 if med >= 0 else None),
            "passes_5000_gate": med >= 5000 * E8, "sample_count": n,
            "in_l5_clean_13": sym in L5_CLEAN_13, "in_dyn_clean_14": sym in DYN_CLEAN_14, "in_thin_5": sym in THIN_5,
        }
    return med_e8, table


def _placebo_m2(
    arm: ArmData, fsm_map: dict[str, SymbolFsmTimeline], target_univ: frozenset[str],
    l5_med: dict[str, int], with_exp05: bool, seed: int = 42, n_placebo: int = 500,
) -> dict:
    syms_18, k_sub, rng = sorted(UNIVERSE_18), len(target_univ), random.Random(seed)
    base_r: dict[str, int] = defaultdict(int)
    base_h: dict[str, int] = defaultdict(int)
    cf_r: dict[str, int] = defaultdict(int)
    cf_h: dict[str, int] = defaultdict(int)
    pool: dict[tuple[str, str, str, str], list[tuple[int, int]]] = defaultdict(list)
    k_blk: dict[tuple[str, str, str, str], int] = defaultdict(int)
    for rec in (*arm.trades, *arm.open_positions):
        if rec.symbol not in UNIVERSE_18:
            continue
        is_tr = hasattr(rec, "net_pnl_e8")
        raw_v = rec.net_pnl_e8 if is_tr else rec.upnl_e8
        h43_v = 0 if (is_tr and 0 <= rec.hold_ms < 1000) else _clamp_l5_e8(raw_v, rec.notional_e8, _eff_l5(rec.l5_e8, rec.symbol, l5_med))
        base_r[rec.symbol] += raw_v
        base_h[rec.symbol] += h43_v
        blk = is_entry_blocked(fsm_map.get(rec.symbol), rec.entry_ts_ns, rec.side)[0]
        if not blk:
            cf_r[rec.symbol] += raw_v
            cf_h[rec.symbol] += h43_v
        key = (rec.symbol, "T" if is_tr else "O", rec.tier, rec.side)
        pool[key].append((raw_v, h43_v))
        k_blk[key] += int(blk)

    strata: dict[str, list[tuple[list[tuple[int, int]], int]]] = defaultdict(list)
    for key in sorted(k_blk):
        if k_blk[key] > 0:
            strata[key[0]].append((pool[key], k_blk[key]))
    obs_raw = sum((cf_r if with_exp05 else base_r)[s] for s in target_univ)
    obs_h43 = sum((cf_h if with_exp05 else base_h)[s] for s in target_univ)
    null_raw, null_h43 = [], []
    for _ in range(n_placebo):
        sub = rng.sample(syms_18, k_sub)
        tot_r, tot_h = sum(base_r[s] for s in sub), sum(base_h[s] for s in sub)
        if with_exp05:
            for s in sub:
                for p_list, kv in strata[s]:
                    for i in rng.sample(range(len(p_list)), kv):
                        tot_r -= p_list[i][0]
                        tot_h -= p_list[i][1]
        null_raw.append(tot_r)
        null_h43.append(tot_h)
    p_raw, z_raw = _z_and_p(obs_raw, null_raw)
    p_h43, z_h43 = _z_and_p(obs_h43, null_h43)
    return {"mode": ("subset_plus_stratified_veto" if with_exp05 else "subset_only"), "subset_size": k_sub, "n_placebo": n_placebo, "seed": seed, "obs_raw_mtm_e8": obs_raw, "p_placebo_raw": p_raw, "z_placebo_raw": z_raw, "obs_h43_09_mtm_e8": obs_h43, "p_placebo_h43_09": p_h43, "z_placebo_h43_09": z_h43}


def _sweep_arm_slots(vault: VaultData, arm: ArmData, universe: frozenset[str]) -> dict:
    m_s = [ms.ts_ns[0] for ms in vault.market.values() if ms.ts_ns]
    m_e = [ms.ts_ns[-1] for ms in vault.market.values() if ms.ts_ns]
    t_all = [t for t in arm.trades if t.symbol in universe]
    o_all = [o for o in arm.open_positions if o.symbol in universe]
    t_start = min(m_s) if m_s else min([t.entry_ts_ns for t in t_all] + [o.entry_ts_ns for o in o_all], default=0)
    t_end = max([t.exit_ts_ns for t in t_all] + [o.entry_ts_ns for o in o_all] + m_e, default=t_start) + 1
    span = max(1, t_end - t_start)
    tiers = list(arm.tiers) + sorted({t.tier for t in t_all} | {o.tier for o in o_all} - set(arm.tiers))
    by_tier: dict[str, dict] = {}
    for tier in tiers:
        events: dict[int, list[int]] = {}
        ivs = [(t.entry_ts_ns, t.exit_ts_ns, t.side) for t in t_all if t.tier == tier]
        ivs.extend((o.entry_ts_ns, t_end, o.side) for o in o_all if o.tier == tier)
        for s_ns, e_ns, side in ivs:
            if e_ns <= s_ns:
                continue
            dl, ds = (1, 0) if side == "LONG" else (0, 1)
            es, ee = events.setdefault(s_ns, [0, 0, 0]), events.setdefault(e_ns, [0, 0, 0])
            es[0] += 1; es[1] += dl; es[2] += ds
            ee[0] -= 1; ee[1] -= dl; ee[2] -= ds
        c_t = c_l = c_s = m_t = m_l = m_s_max = n5 = n8 = n10 = n5l = n5s = 0
        prev = t_start
        for ts in sorted(events):
            dt = min(ts, t_end) - max(prev, t_start)
            if dt > 0:
                n5, n8, n10 = n5 + (dt if c_t >= 5 else 0), n8 + (dt if c_t >= 8 else 0), n10 + (dt if c_t >= 10 else 0)
                n5l, n5s = n5l + (dt if c_l >= 5 else 0), n5s + (dt if c_s >= 5 else 0)
            dtot, dl, ds = events[ts]
            c_t += dtot; c_l += dl; c_s += ds
            m_t, m_l, m_s_max = max(m_t, c_t), max(m_l, c_l), max(m_s_max, c_s)
            prev = ts
        by_tier[tier] = {"max_concurrent_open": m_t, "max_concurrent_L": m_l, "max_concurrent_S": m_s_max, "pct_ge_5_slots": 100.0 * n5 / span, "pct_ge_8_slots": 100.0 * n8 / span, "pct_ge_10_slots": 100.0 * n10 / span, "pct_ge_5_L": 100.0 * n5l / span, "pct_ge_5_S": 100.0 * n5s / span}
    nt = max(1, len(by_tier))
    return {
        "max_concurrent_open": max((d["max_concurrent_open"] for d in by_tier.values()), default=0),
        "max_concurrent_L": max((d["max_concurrent_L"] for d in by_tier.values()), default=0),
        "max_concurrent_S": max((d["max_concurrent_S"] for d in by_tier.values()), default=0),
        "mean_pct_ge_5_slots": sum(d["pct_ge_5_slots"] for d in by_tier.values()) / nt, "mean_pct_ge_8_slots": sum(d["pct_ge_8_slots"] for d in by_tier.values()) / nt,
        "mean_pct_ge_10_slots": sum(d["pct_ge_10_slots"] for d in by_tier.values()) / nt, "mean_pct_ge_5_L": sum(d["pct_ge_5_L"] for d in by_tier.values()) / nt,
        "mean_pct_ge_5_S": sum(d["pct_ge_5_S"] for d in by_tier.values()) / nt, "max_pct_ge_5_slots": max((d["pct_ge_5_slots"] for d in by_tier.values()), default=0.0),
        "max_pct_ge_10_slots": max((d["pct_ge_10_slots"] for d in by_tier.values()), default=0.0), "by_tier": by_tier,
    }


def _summarize_slot_vetoes(arm: ArmData) -> dict:
    sv = arm.slot_vetoes if isinstance(arm.slot_vetoes, dict) else {}
    return {"total": sum(sv.values()), "l5_clean_13": sum(v for k, v in sv.items() if k in L5_CLEAN_13), "dyn_clean_14": sum(v for k, v in sv.items() if k in DYN_CLEAN_14), "thin_5": sum(v for k, v in sv.items() if k in THIN_5), "other": sum(v for k, v in sv.items() if k not in UNIVERSE_18), "by_symbol": {k: sv[k] for k in sorted(sv)}}


def run_block3_m2_eval(
    v421: VaultData, fsm_421: dict[str, SymbolFsmTimeline],
    v5: VaultData, fsm_v5: dict[str, SymbolFsmTimeline],
    v41: VaultData, fsm_41: dict[str, SymbolFsmTimeline],
) -> dict:
    """Evaluate M2 L5_CLEAN_13 / DYN_CLEAN_14 across V4.2.1, V5 H43-09, V4.1, and Gate 6."""
    l5_med, l5_table = _compute_v5_l5_medians(v5)
    m4_421, m3_421, m4_41 = v421.arms["M4_FortressV3"], v421.arms["M3_CycleV1"], v41.arms["M4_CycleV1"]
    prs = {"pre_v5": (None, PRE_V5_CUTOFF_PULSE), "overlap_v5": (PRE_V5_CUTOFF_PULSE + 1, None), "total": None, "h1": (None, H1_CUTOFF_PULSE), "h2": (H1_CUTOFF_PULSE + 1, None)}
    windows = {
        wk: {
            "M4_FortressV3": compute_h43_09_metrics(m4_421, UNIVERSE_18, _win_hours(v421, pr), l5_med, pr),
            "M3_CycleV1": compute_h43_09_metrics(m3_421, STANDARD_12, _win_hours(v421, pr), l5_med, pr),
            "M2_L5_CLEAN_13_BASE": compute_h43_09_metrics(m4_421, L5_CLEAN_13, _win_hours(v421, pr), l5_med, pr),
            "M2_L5_CLEAN_13_PLUS_EXP05": _compute_cf_h43_09_metrics(m4_421, fsm_421, L5_CLEAN_13, _win_hours(v421, pr), l5_med, pr),
            "M2_DYN_CLEAN_14_PLUS_EXP05": _compute_cf_h43_09_metrics(m4_421, fsm_421, DYN_CLEAN_14, _win_hours(v421, pr), l5_med, pr),
        }
        for wk, pr in prs.items()
    }
    windows["v41"] = {
        "M4_FortressV3": compute_h43_09_metrics(m4_41, UNIVERSE_18, v41.hours, l5_med),
        "M2_L5_CLEAN_13_BASE": compute_h43_09_metrics(m4_41, L5_CLEAN_13, v41.hours, l5_med),
        "M2_L5_CLEAN_13_PLUS_EXP05": _compute_cf_h43_09_metrics(m4_41, fsm_41, L5_CLEAN_13, v41.hours, l5_med),
        "M2_DYN_CLEAN_14_PLUS_EXP05": _compute_cf_h43_09_metrics(m4_41, fsm_41, DYN_CLEAN_14, v41.hours, l5_med),
    }
    exp05_within = {
        un: {**{wk: eval_static_exp05(m4_421, fsm_421, uv, pr, 42, 500 if wk == "total" else 0) for wk, pr in prs.items()},
             "v41": eval_static_exp05(m4_41, fsm_41, uv, None, 42, 500)}
        for un, uv in (("L5_CLEAN_13", L5_CLEAN_13), ("DYN_CLEAN_14", DYN_CLEAN_14))
    }
    sym_attr = {}
    for sym in sorted(UNIVERSE_18):
        m = compute_h43_09_metrics(m4_421, frozenset({sym}), v421.hours, l5_med)
        sym_attr[sym] = {"mtm_e8": m["mtm_raw_e8"], "rnet_e8": m["rnet_e8"], "upnl_e8": m["upnl_e8"], "mtm_h43_09_e8": m["mtm_h43_09_real_e8"], "trades": m["trades"], "liqs": m["liqs"], "neff": m["neff"], "in_thin_5": sym in THIN_5}
    l5_sum, thin_sum, m4_tot_e8 = sum(sym_attr[s]["mtm_e8"] for s in L5_CLEAN_13), sum(sym_attr[s]["mtm_e8"] for s in THIN_5), _arm_mtm_e8(m4_421)
    attr_drift = max(abs(m4_tot_e8 - (l5_sum + thin_sum)), abs(windows["total"]["M4_FortressV3"]["mtm_raw_e8"] - m4_tot_e8))
    placebo = {
        "M2_L5_CLEAN_13_BASE": _placebo_m2(m4_421, fsm_421, L5_CLEAN_13, l5_med, False, 42, 500),
        "M2_L5_CLEAN_13_PLUS_EXP05": {**_placebo_m2(m4_421, fsm_421, L5_CLEAN_13, l5_med, True, 42, 500), "inc_p_placebo": exp05_within["L5_CLEAN_13"]["total"]["p_placebo"], "inc_z_placebo": exp05_within["L5_CLEAN_13"]["total"]["z_placebo"]},
        "M2_DYN_CLEAN_14_PLUS_EXP05": {**_placebo_m2(m4_421, fsm_421, DYN_CLEAN_14, l5_med, True, 42, 500), "inc_p_placebo": exp05_within["DYN_CLEAN_14"]["total"]["p_placebo"], "inc_z_placebo": exp05_within["DYN_CLEAN_14"]["total"]["z_placebo"]},
    }
    v5_c, v5_e = v5.arms["EXP_00_CTRL"], v5.arms["EXP_05_DIR_DRIFT"]
    cohort_specs = (("M4_CTRL", v5_c, UNIVERSE_18), ("M2_L5_CLEAN_13_CTRL", v5_c, L5_CLEAN_13), ("M2_DYN_CLEAN_14_CTRL", v5_c, DYN_CLEAN_14), ("STANDARD_12_CTRL", v5_c, STANDARD_12), ("THIN_5_CTRL", v5_c, THIN_5), ("HIVOL_12_CTRL", v5_c, HIVOL_12), ("M4_EXP05", v5_e, UNIVERSE_18), ("M2_L5_CLEAN_13_EXP05_LIVE", v5_e, L5_CLEAN_13), ("M2_DYN_CLEAN_14_EXP05_LIVE", v5_e, DYN_CLEAN_14), ("STANDARD_12_EXP05_LIVE", v5_e, STANDARD_12), ("THIN_5_EXP05_LIVE", v5_e, THIN_5), ("HIVOL_12_EXP05_LIVE", v5_e, HIVOL_12))
    cohorts = {ck: compute_h43_09_metrics(ca, cu, v5.hours, l5_med) for ck, ca, cu in cohort_specs}
    v5_drift = max(abs(cohorts["M4_CTRL"]["mtm_raw_e8"] - _arm_mtm_e8(v5_c)), abs(cohorts["M4_EXP05"]["mtm_raw_e8"] - _arm_mtm_e8(v5_e)), abs(cohorts["M4_CTRL"]["mtm_h43_09_real_e8"] - (cohorts["M2_L5_CLEAN_13_CTRL"]["mtm_h43_09_real_e8"] + cohorts["THIN_5_CTRL"]["mtm_h43_09_real_e8"])), abs(cohorts["M4_EXP05"]["mtm_h43_09_real_e8"] - (cohorts["M2_L5_CLEAN_13_EXP05_LIVE"]["mtm_h43_09_real_e8"] + cohorts["THIN_5_EXP05_LIVE"]["mtm_h43_09_real_e8"])))
    add_keys = ("mtm_raw_e8", "mtm_h43_09_real_e8", "rnet_e8", "rnet_h43_09_e8", "upnl_e8", "trades", "liqs")
    cf_drift = max(*(abs(windows["pre_v5"][c][k] + windows["overlap_v5"][c][k] - windows["total"][c][k]) for c in windows["total"] for k in add_keys), *(abs(windows["h1"][c][k] + windows["h2"][c][k] - windows["total"][c][k]) for c in windows["total"] for k in add_keys))
    sweep = {sk: _sweep_arm_slots(sv_v, sv_a, sv_u) for sk, sv_v, sv_a, sv_u in (("V421_M4_UNIVERSE_18", v421, m4_421, UNIVERSE_18), ("V421_M4_L5_CLEAN_13", v421, m4_421, L5_CLEAN_13), ("V421_M4_DYN_CLEAN_14", v421, m4_421, DYN_CLEAN_14), ("V421_M3_STANDARD_12", v421, m3_421, STANDARD_12), ("V5_EXP05_UNIVERSE_18", v5, v5_e, UNIVERSE_18), ("V5_EXP05_L5_CLEAN_13", v5, v5_e, L5_CLEAN_13))}
    vetoes = {"V421_M4": _summarize_slot_vetoes(m4_421), "V421_M3": _summarize_slot_vetoes(m3_421), "V5_CTRL": _summarize_slot_vetoes(v5_c), "V5_EXP05": _summarize_slot_vetoes(v5_e)}
    return {
        "max_abs_drift_e8": max(attr_drift, v5_drift, cf_drift), "market_l5_median_e8": l5_med, "l5_gate6_table": l5_table,
        "scar_lock_gate6_note": "L5_CLEAN_13 is the empirical realization of physical Gate 6 ex-ante med_min_l5_byb >= $5,000 (not a hardcoded Rust symbol whitelist).",
        "block3_1_v421_v41": {"windows": windows, "exp05_within_universe": exp05_within, "m4_symbol_attribution": {"by_symbol": sym_attr, "l5_clean_13_mtm_e8": l5_sum, "thin_5_mtm_e8": thin_sum, "m4_total_mtm_e8": m4_tot_e8, "drift_e8": attr_drift}, "placebo_500x": placebo},
        "block3_2_v5_h43_09": {"cohorts": cohorts, "conservation_drift_e8": v5_drift},
        "block3_3_slot_governance": {"sweep_line": sweep, "slot_vetoes": vetoes},
    }
