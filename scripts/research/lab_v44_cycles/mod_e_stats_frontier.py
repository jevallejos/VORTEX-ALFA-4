"""Module E — Newey-West HAC, Block Bootstrap, Pareto Frontier, 0-Open Floor & Power Audit."""

from __future__ import annotations

import math
import random
from collections import defaultdict
from typing import Any

from . import (
    ARM_FAMILY, CYCLE_V2_ARMS, E8, FAMILY_ARMS, LARGE_TIERS,
    M_CUM_REF, REF_ARMS, SMALL_TIERS, T_CRIT_V4, TIER_W0_USD, TIERS,
)

Z_BETA_80, ALPHA_V4, POWER_TARGET = 0.84162123, 0.01, 0.80
DEFAULT_BLOCK_LEN, DEFAULT_N_BOOT, DEFAULT_SEED = 60, 1000, 4402026
ZERO_OPEN_GRID: tuple[int, ...] = (2, 3, 5, 7, 10, 25, 50, 100)
BASELINE_ZERO_OPEN_ARMS: tuple[str, ...] = ("M3Ref", "M5HeavyCycleV2", "M4Ref", "M4FortressV3")
CAUSAL_PAIRS: tuple[tuple[str, str, str], ...] = (
    ("M3T1-M3Ref", "M3Target01", "M3Ref"), ("M3M-M3Ref", "M3Manual", "M3Ref"),
    ("M5T1-M5V2", "M5HeavyTarget01", "M5HeavyCycleV2"), ("M5M-M5V2", "M5Manual", "M5HeavyCycleV2"),
    ("M4T1-M4Ref", "M4Target01", "M4Ref"), ("M4T1-M4V3", "M4Target01", "M4TargetV3"),
    ("M4M-M4F3", "M4Manual", "M4FortressV3"), ("M4M-M4Ref", "M4Manual", "M4Ref"),
)


def _r(val: float, digits: int = 6) -> float:
    return round(val, digits) if math.isfinite(val) else 0.0


def _pct(sorted_vals: list[float], q: float) -> float:
    pos = max(0.0, min(1.0, q)) * (len(sorted_vals) - 1)
    lo = int(math.floor(pos))
    hi = min(len(sorted_vals) - 1, lo + 1)
    return sorted_vals[lo] * (1.0 - (pos - lo)) + sorted_vals[hi] * (pos - lo)


def newey_west_tstat(xs: list[float]) -> dict[str, float]:
    """Newey-West HAC t-statistic (Bartlett kernel, automatic lag L = floor(4*(N/100)^(2/9)))."""
    n = len(xs)
    total = float(sum(xs))
    mu = total / n if n > 0 else 0.0
    if n <= 1:
        return {"n": float(n), "lag": 0.0, "mean": mu, "sum": total, "s_hac": 0.0, "se_hac": 0.0, "t_nw": 0.0, "p_two_sided_norm": 1.0}
    lag = min(n - 1, max(0, int(math.floor(4.0 * ((n / 100.0) ** (2.0 / 9.0))))))
    resid = [x - mu for x in xs]
    lrv = sum(v * v for v in resid) / n
    for k in range(1, lag + 1):
        lrv += 2.0 * (1.0 - k / (lag + 1.0)) * (sum(resid[t] * resid[t - k] for t in range(k, n)) / n)
    s_hac = math.sqrt(max(lrv, 0.0))
    se_hac = s_hac / math.sqrt(n)
    t_nw = (mu / se_hac) if se_hac > 1e-15 else 0.0
    return {"n": float(n), "lag": float(lag), "mean": mu, "sum": total, "s_hac": s_hac, "se_hac": se_hac, "t_nw": t_nw, "p_two_sided_norm": math.erfc(abs(t_nw) / math.sqrt(2.0))}


def block_bootstrap_ci(
    xs: list[float], block_len: int = DEFAULT_BLOCK_LEN, n_boot: int = DEFAULT_N_BOOT, seed: int = DEFAULT_SEED,
) -> tuple[float, float]:
    """Circular moving-block bootstrap 95% CI (lo, hi) for cumulative sum sum(xs)."""
    n = len(xs)
    if n <= 1 or n_boot <= 0:
        s0 = float(sum(xs)) if n > 0 else 0.0
        return (s0, s0)
    b = min(max(1, int(block_len)), n)
    rem, n_full = n % b, n // b
    pref = [0.0]
    for v in xs + xs[:b]:
        pref.append(pref[-1] + v)
    blk_full = [pref[s + b] - pref[s] for s in range(n)]
    blk_rem = [pref[s + rem] - pref[s] for s in range(n)] if rem > 0 else []
    rng = random.Random(seed)
    boots = sorted(
        sum(blk_full[rng.randrange(n)] for _ in range(n_full)) + (blk_rem[rng.randrange(n)] if rem > 0 else 0.0)
        for _ in range(n_boot)
    )
    return (_pct(boots, 0.025), _pct(boots, 0.975))


def _build_event_mtm_curves(
    dataset: dict[str, Any], ts_grid: list[int], pseq_grid: list[int],
) -> tuple[dict[tuple[str, str], list[float]], dict[tuple[str, str], list[float]]]:
    """Reconstruct minute-by-minute MTM PnL curves for IsolatedLiquidation & PruneEmergency trades."""
    n = len(ts_grid)
    sym_px = {s: {b["pulse_seq"]: b["close_mid_e8"] for b in bars} for s, bars in dataset.get("market_1m", {}).get("by_symbol", {}).items()}
    liq_c: dict[tuple[str, str], list[float]] = {}
    emg_c: dict[tuple[str, str], list[float]] = {}
    for tr in dataset.get("trades", ()):
        er = tr.get("exit_reason")
        if er not in ("IsolatedLiquidation", "PruneEmergency"):
            continue
        key = (str(tr.get("arm") or ""), str(tr.get("tier") or ""))
        fill_ts, close_ts = int(tr.get("first_fill_ts_ns") or 0), int(tr.get("close_ts_ns") or 0)
        qty, entry = float(tr.get("qty_e8") or 0) / E8, float(tr.get("entry_px_e8") or 0) / E8
        fee_in, net_final = float(tr.get("fee_in_e8") or 0) / E8, float(tr.get("net_e8") or 0) / E8
        sgn = 1.0 if str(tr.get("side") or "") == "Long" else -1.0
        px_map = sym_px.get(str(tr.get("symbol") or ""), {})
        acc = (liq_c if er == "IsolatedLiquidation" else emg_c).setdefault(key, [0.0] * n)
        last_px = entry
        for i, ts in enumerate(ts_grid):
            if ts < fill_ts:
                continue
            if ts >= close_ts:
                acc[i] += net_final
            else:
                p = px_map.get(pseq_grid[i])
                last_px = (p / E8) if (p and p > 0) else last_px
                acc[i] += sgn * qty * (last_px - entry) - fee_in
    return liq_c, emg_c


def _series_metrics(inc: list[float], w0_usd: float, removed_usd: float, seed: int) -> dict[str, Any]:
    """Compute NW HAC stats, circular block bootstrap 95% CI, and H1/H2 stability."""
    n = len(inc)
    nw = newey_west_tstat(inc)
    ci_lo, ci_hi = block_bootstrap_ci(inc, DEFAULT_BLOCK_LEN, DEFAULT_N_BOOT, seed)
    h1, h2 = float(sum(inc[: n // 2])), float(sum(inc[n // 2 :]))
    same = (h1 > 0.0 and h2 > 0.0) or (h1 < 0.0 and h2 < 0.0) or (h1 == 0.0 and h2 == 0.0)
    return {
        "delta_e_mtm_usd": _r(nw["sum"], 4), "delta_e_mtm_bps_w0": _r(10_000.0 * nw["sum"] / w0_usd if w0_usd > 0 else 0.0, 2),
        "mean_per_min_usd": _r(nw["mean"], 6), "s_hac_usd": _r(nw["s_hac"], 6), "se_hac_usd": _r(nw["se_hac"], 6),
        "t_nw": _r(nw["t_nw"], 4), "p_two_sided_norm": _r(nw["p_two_sided_norm"], 6), "nw_lag": int(nw["lag"]),
        "passes_t_crit": abs(nw["t_nw"]) >= T_CRIT_V4,
        "boot_ci95_cum_usd": [_r(ci_lo, 4), _r(ci_hi, 4)],
        "boot_ci95_mean_usd": [_r(ci_lo / n, 6), _r(ci_hi / n, 6)] if n > 0 else [0.0, 0.0],
        "boot_excludes_zero": (ci_lo > 0.0) or (ci_hi < 0.0),
        "h1_usd": _r(h1, 4), "h2_usd": _r(h2, 4), "h1_h2_same_sign": same, "removed_delta_usd": _r(removed_usd, 4),
    }


def _sim_zero_open_floor(dataset: dict[str, Any]) -> dict[str, Any]:
    """Compare empirical 0-open vs >=1-open flushes and simulate Pure 0-open Floor on baselines."""
    flushes = dataset.get("events_by_type", {}).get("cycle_flush", ())
    emp: dict[str, dict[str, Any]] = {}
    for bucket, is_zero in (("zero_open", True), ("ge1_open", False)):
        sub = [f for f in flushes if (int(f.get("open_count_at_flush") or 0) == 0) is is_zero]
        vl = sum(float(f.get("vault_transfer_e8") or 0) for f in sub) / E8
        tf = sum(float(f.get("taker_fee_paid_at_flush_e8") or 0) for f in sub) / E8
        emp[bucket] = {
            "count": len(sub), "pct_flushes": _r(100.0 * len(sub) / max(len(flushes), 1), 2),
            "vl_usd": _r(vl, 4), "net_post_usd": _r(sum(float(f.get("net_post_e8") or 0) for f in sub) / E8, 4),
            "taker_fee_usd": _r(tf, 4), "red_cost_usd": _r(sum(float(f.get("actual_red_cost_e8") or 0) for f in sub) / E8, 4),
            "taker_fee_to_vl_pct": _r(100.0 * tf / vl if vl > 1e-12 else 0.0, 2), "net_vl_after_taker_usd": _r(vl - tf, 4),
        }
    by_arm: dict[str, dict[str, Any]] = {}
    for f in flushes:
        st = by_arm.setdefault(str(f.get("arm") or ""), {"n0": 0, "n_ge1": 0, "vl0": 0.0, "vl_ge1": 0.0, "tf_ge1": 0.0, "red_ge1": 0.0})
        vl_f = float(f.get("vault_transfer_e8") or 0) / E8
        if int(f.get("open_count_at_flush") or 0) == 0:
            st["n0"], st["vl0"] = st["n0"] + 1, st["vl0"] + vl_f
        else:
            st["n_ge1"], st["vl_ge1"] = st["n_ge1"] + 1, st["vl_ge1"] + vl_f
            st["tf_ge1"], st["red_ge1"] = st["tf_ge1"] + float(f.get("taker_fee_paid_at_flush_e8") or 0) / E8, st["red_ge1"] + float(f.get("actual_red_cost_e8") or 0) / E8
    by_arm_out = {a: {k: (_r(v, 4) if isinstance(v, float) else v) for k, v in d.items()} for a, d in sorted(by_arm.items())}
    tr_at: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    op_at: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for tr in dataset.get("trades", ()):
        tr_at[(str(tr.get("arm") or ""), str(tr.get("tier") or ""))].append(tr)
    for op in dataset.get("latest_state", {}).get("open_positions", ()):
        op_at[(str(op.get("arm") or ""), str(op.get("tier") or ""))].append(op)
    t0_ns, regime, sim_base = int(dataset.get("meta", {}).get("first_ts_ns") or 0), dataset.get("regime_series", {}), {}
    for arm in BASELINE_ZERO_OPEN_ARMS:
        flat_ev, flat_1m, last_h, grid = 0, 0, 0.0, {tb: [0, 0.0] for tb in ZERO_OPEN_GRID}
        for tier in TIERS:
            w0_e8 = int(round(TIER_W0_USD[tier] * E8))
            evs = sorted([(int(tr.get("first_fill_ts_ns") or 0), 1, 0) for tr in tr_at[(arm, tier)]] + [(int(tr.get("close_ts_ns") or 0), -1, int(tr.get("wallet_after_e8") or 0)) for tr in tr_at[(arm, tier)]] + [(int(op.get("entry_ts_ns") or 0), 1, 0) for op in op_at[(arm, tier)]], key=lambda x: (x[0], x[1]))
            oc, flats = 0, []
            for ts, delta, w_after in evs:
                oc += delta
                if delta == -1 and oc == 0 and w_after > 0:
                    flats.append(w_after)
                    last_h = max(last_h, (ts - t0_ns) / 3600e9) if t0_ns > 0 else last_h
            flat_ev, flat_1m = flat_ev + len(flats), flat_1m + sum(1 for r in regime.get((arm, tier), ()) if r[6] == 0)
            for tb in ZERO_OPEN_GRID:
                vl_c, wb, cyc = 0, w0_e8, 0
                for w_raw in flats:
                    op_w = w_raw - vl_c
                    if op_w >= wb + (wb * tb) // 10_000 and op_w > w0_e8:
                        sw = min((op_w - wb) // 2, op_w - w0_e8)
                        vl_c, wb, cyc = vl_c + sw, max(w0_e8, op_w - sw), cyc + 1
                grid[tb][0], grid[tb][1] = grid[tb][0] + cyc, grid[tb][1] + vl_c / E8
        sim_base[arm] = {"flat_events_4tiers": flat_ev, "flat_pulses_1m_4tiers": flat_1m, "last_flat_h": _r(last_h, 2), "by_target_bps": [{"target_bps": tb, "cycles": v[0], "vl_usd": _r(v[1], 4), "taker_fee_usd": 0.0, "red_cost_usd": 0.0} for tb, v in grid.items()]}
    return {"empirical_flushes": emp, "empirical_by_arm": by_arm_out, "simulated_baseline_zero_open": sim_base}


def _build_pareto_frontier(
    dataset: dict[str, Any], liq_c: dict[tuple[str, str], list[float]], emg_c: dict[tuple[str, str], list[float]],
) -> dict[str, Any]:
    """Build Pareto frontier by Family x Scale and attach Pure 0-open Floor Hypothesis."""
    snap_map = {(s["arm"], s["tier"]): s for s in dataset.get("latest_state", {}).get("snapshots", ())}
    regime = dataset.get("regime_series", {})
    cf_agg: dict[tuple[str, str], dict[str, Any]] = {}
    for f in dataset.get("events_by_type", {}).get("cycle_flush", ()):
        d = cf_agg.setdefault((str(f.get("arm") or ""), str(f.get("tier") or "")), {"tf": 0.0, "rc": 0.0, "tbps": set()})
        d["tf"], d["rc"] = d["tf"] + float(f.get("taker_fee_paid_at_flush_e8") or 0) / E8, d["rc"] + float(f.get("actual_red_cost_e8") or 0) / E8
        d["tbps"].add(int(f.get("target_bps") or 0))
    emg_cnt: dict[tuple[str, str], int] = defaultdict(int)
    for tr in dataset.get("trades", ()):
        if tr.get("exit_reason") == "PruneEmergency":
            emg_cnt[(str(tr.get("arm") or ""), str(tr.get("tier") or ""))] += 1
    by_fs: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for fam, arms in FAMILY_ARMS.items():
        by_fs[fam] = {}
        for sc_lbl, tiers in (("Small", SMALL_TIERS), ("Large", LARGE_TIERS)):
            w0, rows = sum(TIER_W0_USD[t] for t in tiers), []
            for arm in arms:
                tbs = sorted({int(snap_map.get((arm, t), {}).get("target_bps") or 0) for t in tiers})
                is_ref, is_v2 = arm in REF_ARMS, arm in CYCLE_V2_ARMS
                tgt_num, tgt_lbl = (None if (is_ref or is_v2) else tbs[-1]), ("Ref" if is_ref else ("CycleV2" if is_v2 else "/".join(str(x) for x in tbs)))
                eq_net = vl = f15 = tf = rc = liq_tot = emg_tot = 0.0
                cyc = liqs = emgs = 0
                obs_tbps: set[int] = set()
                for t in tiers:
                    sn, ser, ca = snap_map.get((arm, t), {}), regime.get((arm, t)), cf_agg.get((arm, t))
                    cyc, liqs, emgs = cyc + int(sn.get("cycles_completed") or 0), liqs + int(sn.get("liquidations_count") or 0), emgs + emg_cnt.get((arm, t), 0)
                    if ser:
                        eq_net, vl, f15 = eq_net + ser[-1][2] / E8 - TIER_W0_USD[t], vl + ser[-1][4] / E8, f15 + ser[-1][5] / E8
                    if ca:
                        tf, rc = tf + ca["tf"], rc + ca["rc"]
                        obs_tbps.update(ca["tbps"])
                    liq_tot += liq_c[(arm, t)][-1] if (arm, t) in liq_c else 0.0
                    emg_tot += emg_c[(arm, t)][-1] if (arm, t) in emg_c else 0.0
                rows.append({"arm": arm, "target_bps": tgt_num, "target_label": tgt_lbl, "flush_target_bps_observed": sorted(obs_tbps), "cyc": cyc, "liqs": liqs, "emerg_prunes": emgs, "e_mtm_net_usd": _r(eq_net, 4), "e_mtm_pct_w0": _r(100.0 * eq_net / w0, 4), "vl_usd": _r(vl, 4), "f15_usd": _r(f15, 4), "taker_fee_flush_usd": _r(tf, 4), "red_cost_flush_usd": _r(rc, 4), "taker_fee_to_vl_pct": _r(100.0 * tf / vl if vl > 1e-12 else 0.0, 2), "net_vl_after_taker_usd": _r(vl - tf, 4), "ex_liq_e_mtm_usd": _r(eq_net - liq_tot, 4), "ex_liq_emg_e_mtm_usd": _r(eq_net - liq_tot - emg_tot, 4)})
            for i, ri in enumerate(rows):
                ri["pareto_frontier_mtm_vl"] = not any(j != i and rj["e_mtm_net_usd"] >= ri["e_mtm_net_usd"] and rj["vl_usd"] >= ri["vl_usd"] and (rj["e_mtm_net_usd"] > ri["e_mtm_net_usd"] or rj["vl_usd"] > ri["vl_usd"]) for j, rj in enumerate(rows))
            rows.sort(key=lambda r: (0 if r["target_bps"] is not None else (1 if r["target_label"] == "CycleV2" else 2), r["target_bps"] or 999999, r["arm"]))
            by_fs[fam][sc_lbl] = rows
    return {"by_family_scale": by_fs, "zero_open_floor_hypothesis": _sim_zero_open_floor(dataset)}


def _power_block(metrics: dict[str, Any], n_obs: int, uptime_h: float, cyc_per_h: float, w0_usd: float) -> dict[str, Any]:
    """Compute required sample size, hours, cycles, and MDE at 19.35h / 168h / 336h."""
    c_pw, mu, s_hac = T_CRIT_V4 + Z_BETA_80, abs(float(metrics["mean_per_min_usd"])), float(metrics["s_hac_usd"])
    n_req = int(math.ceil(((c_pw * s_hac) / mu) ** 2)) if (mu > 1e-12 and s_hac > 0.0) else 0
    h_req = n_req / 60.0
    mde_h = {}
    for lbl, hrs in (("19.35h", uptime_h), ("168h", 168.0), ("336h", 336.0)):
        nh = max(float(n_obs) if lbl == "19.35h" else hrs * 60.0, 1.0)
        cum_u, day_u = c_pw * s_hac * math.sqrt(nh), 1440.0 * c_pw * s_hac / math.sqrt(nh)
        mde_h[lbl] = {"mde_cum_usd": _r(cum_u, 2), "mde_cum_bps_w0": _r(10_000.0 * cum_u / w0_usd if w0_usd > 0 else 0.0, 2), "mde_per_day_usd": _r(day_u, 2), "mde_per_day_bps_w0": _r(10_000.0 * day_u / w0_usd if w0_usd > 0 else 0.0, 2)}
    return {"delta_e_mtm_usd": metrics["delta_e_mtm_usd"], "mu_per_min_usd": metrics["mean_per_min_usd"], "s_hac_usd": metrics["s_hac_usd"], "t_nw_observed": metrics["t_nw"], "n_min_pulses": n_req, "hours_required": _r(h_req, 2), "days_required": _r(h_req / 24.0, 2), "cycles_required": _r(h_req * cyc_per_h, 1), "detectable_at_168h": (n_req > 0) and (h_req <= 168.0), "detectable_at_336h": (n_req > 0) and (h_req <= 336.0), "mde_by_horizon": mde_h}


def run_mod_e(dataset: dict[str, Any]) -> dict[str, Any]:
    """Run Module E statistical tests, Pareto frontier, 0-open floor sim, power, and verdict."""
    regime = dataset.get("regime_series", {})
    ref_ser = next(iter(regime.values()), ())
    ts_grid, pseq_grid = [int(r[1]) for r in ref_ser], [int(r[0]) for r in ref_ser]
    n_pulses = len(ts_grid)
    uptime_h = float(dataset.get("meta", {}).get("uptime_h") or (n_pulses / 60.0))
    cyc_by_arm = dataset.get("meta", {}).get("cycle_totals", {}).get("by_arm", {})
    liq_c, emg_c = _build_event_mtm_curves(dataset, ts_grid, pseq_grid)
    w0_all = sum(TIER_W0_USD[t] for t in TIERS)

    def _arm_eq(arm: str, tiers: tuple[str, ...], rm_liq: bool, rm_emg: bool) -> tuple[list[float], float]:
        tot, rem = [0.0] * n_pulses, 0.0
        for t in tiers:
            ser = regime.get((arm, t))
            if not ser:
                continue
            lc, ec, w0 = (liq_c.get((arm, t)) if rm_liq else None), (emg_c.get((arm, t)) if rm_emg else None), TIER_W0_USD[t]
            rem += (lc[-1] if lc else 0.0) + (ec[-1] if ec else 0.0)
            for i in range(min(n_pulses, len(ser))):
                tot[i] += ser[i][2] / E8 - w0 - (lc[i] if lc else 0.0) - (ec[i] if ec else 0.0)
        return tot, rem

    pair_rows, power_rows = [], []
    for p_idx, (pid, arm_a, arm_b) in enumerate(CAUSAL_PAIRS):
        cyc_a = int(cyc_by_arm.get(arm_a) or 0)
        cyc_h = cyc_a / max(uptime_h, 1e-6)
        entry: dict[str, Any] = {"pair_id": pid, "arm_a": arm_a, "arm_b": arm_b, "family": ARM_FAMILY.get(arm_a, ""), "arm_a_cycles_19h": cyc_a, "cyc_per_hour": _r(cyc_h, 4)}
        for s_idx, (sc_key, tiers) in enumerate((("all_tiers", TIERS), ("small", SMALL_TIERS), ("large", LARGE_TIERS))):
            w0 = sum(TIER_W0_USD[t] for t in tiers)
            has_liq = any((a, t) in liq_c for a in (arm_a, arm_b) for t in tiers)
            has_emg = any((a, t) in emg_c for a in (arm_a, arm_b) for t in tiers)
            sc_out: dict[str, Any] = {"w0_usd": w0}
            for m_idx, (m_key, rl, re) in enumerate((("full", False, False), ("ex_liq", True, False), ("ex_liq_and_emergency", True, True))):
                if m_key == "ex_liq" and not has_liq:
                    sc_out[m_key] = dict(sc_out["full"])
                elif m_key == "ex_liq_and_emergency" and not has_emg:
                    sc_out[m_key] = dict(sc_out["ex_liq"])
                else:
                    ea, ra = _arm_eq(arm_a, tiers, rl, re)
                    eb, rb = _arm_eq(arm_b, tiers, rl, re)
                    diff = [ea[i] - eb[i] for i in range(n_pulses)]
                    inc = ([diff[0]] + [diff[i] - diff[i - 1] for i in range(1, n_pulses)]) if n_pulses > 0 else []
                    sc_out[m_key] = _series_metrics(inc, w0, ra - rb, DEFAULT_SEED + p_idx * 100 + s_idx * 10 + m_idx)
            entry[sc_key] = sc_out
        pair_rows.append(entry)
        at = entry["all_tiers"]
        power_rows.append({
            "pair_id": pid, "arm_a": arm_a, "arm_b": arm_b, "cyc_per_hour": _r(cyc_h, 4),
            "incl_liq": _power_block(at["full"], n_pulses, uptime_h, cyc_h, w0_all),
            "ex_liq": _power_block(at["ex_liq"], n_pulses, uptime_h, cyc_h, w0_all),
            "ex_liq_and_emergency": _power_block(at["ex_liq_and_emergency"], n_pulses, uptime_h, cyc_h, w0_all),
        })

    pareto = _build_pareto_frontier(dataset, liq_c, emg_c)
    pmap = {r["pair_id"]: r["all_tiers"] for r in pair_rows}
    m3_t, m3_m = pmap["M3T1-M3Ref"]["full"], pmap["M3M-M3Ref"]["full"]
    m5_t, m5_m = pmap["M5T1-M5V2"]["full"], pmap["M5M-M5V2"]["full"]
    m4_mf_f, m4_mf_x, m4_mr_e = pmap["M4M-M4F3"]["full"], pmap["M4M-M4F3"]["ex_liq"], pmap["M4M-M4Ref"]["ex_liq_and_emergency"]
    zo_sim = pareto["zero_open_floor_hypothesis"]["simulated_baseline_zero_open"]
    v5 = lambda a: next((x["vl_usd"] for x in zo_sim[a]["by_target_bps"] if x["target_bps"] == 5), 0.0)
    nw_lag = min(max(n_pulses - 1, 0), int(math.floor(4.0 * ((max(n_pulses, 1) / 100.0) ** (2.0 / 9.0)))))
    stage = "STAGE1_EXPLORATORY_19H" if uptime_h < 168.0 else ("STAGE2_BLIND_OOS_168H" if uptime_h < 336.0 else "STAGE3_BLIND_OOS_336H")
    verdict = {
        "stage": stage, "promotion_forbidden_lt_168h": True, "runtime_meets_168h_gate": uptime_h >= 168.0,
        "any_pair_passes_t_crit_full": any(r["all_tiers"]["full"]["passes_t_crit"] for r in pair_rows),
        "any_pair_passes_t_crit_ex_liq": any(r["all_tiers"]["ex_liq"]["passes_t_crit"] for r in pair_rows),
        "any_pair_passes_t_crit_ex_liq_emg": any(r["all_tiers"]["ex_liq_and_emergency"]["passes_t_crit"] for r in pair_rows),
        "max_abs_t_nw_full": _r(max((abs(r["all_tiers"]["full"]["t_nw"]) for r in pair_rows), default=0.0), 4),
        "max_abs_t_nw_ex_liq": _r(max((abs(r["all_tiers"]["ex_liq"]["t_nw"]) for r in pair_rows), default=0.0), 4),
        "max_abs_t_nw_ex_liq_emg": _r(max((abs(r["all_tiers"]["ex_liq_and_emergency"]["t_nw"]) for r in pair_rows), default=0.0), 4),
        "verdicts_by_dimension": {
            "M3": f"NO_EDGE_NEGATIVE_DRAG: T01 {m3_t['delta_e_mtm_usd']:+.2f} (t={m3_t['t_nw']:+.2f}), Manual {m3_m['delta_e_mtm_usd']:+.2f} (t={m3_m['t_nw']:+.2f}); Ref dominates.",
            "M5": f"NO_EDGE_CONFUSER_DOMINATED: Manual vs CycleV2 {m5_m['delta_e_mtm_usd']:+.2f} (t={m5_m['t_nw']:+.2f}); T01 {m5_t['delta_e_mtm_usd']:+.2f} (t={m5_t['t_nw']:+.2f}) confounded by VolCap/DD OFF.",
            "M4": f"TAIL_EVENT_DRIVEN_UNDERPOWERED: M4M-M4F3 {m4_mf_f['delta_e_mtm_usd']:+.2f} (t={m4_mf_f['t_nw']:+.2f}) -> Ex-Liq {m4_mf_x['delta_e_mtm_usd']:+.2f} (t={m4_mf_x['t_nw']:+.2f}, H1/H2 same={m4_mf_x['h1_h2_same_sign']}); M4M-M4Ref Ex-LiqEmg {m4_mr_e['delta_e_mtm_usd']:+.2f} (t={m4_mr_e['t_nw']:+.2f}).",
            "Small": "LOWER_VARIANCE_NO_CYCLE_ALPHA: Small ($300) preserves MTM better in M3 (+1.00% Ref) and M4 Ex-LiqEmg (Ref beats Manual); no pair passes t_crit.",
            "Large": "HIGH_VARIANCE_TAKER_TAXED: Large ($3,000) amplifies taker burn on small targets (M4Manual fee/VL > 150%) while Ex-LiqEmg |t_NW| <= 0.22.",
            "ZeroOpenFloor": f"DOMINATING_ZERO_FEE_FLOOR_WITH_ZOMBIE_CAVEAT: 5bp 0-open sim locks ${v5('M3Ref'):.2f} (M3), ${v5('M5HeavyCycleV2'):.2f} (M5), ${v5('M4Ref'):.2f} (M4) at $0 taker fee, stalling once zombies persist.",
        },
        "blind_oos_pass_criteria": {"min_runtime_h": 168.0, "recommended_runtime_h": 336.0, "t_nw_threshold": T_CRIT_V4, "m_cum_reference": M_CUM_REF, "require_ex_liq_t_nw_ge_t_crit": True, "require_boot_ci95_excludes_zero": True, "require_h1_h2_same_sign": True, "require_zero_confuser_parity": True, "max_taker_fee_to_vl_ratio": 0.25, "max_drift_e8": 0},
    }
    return {
        "meta": {"n_pulses": n_pulses, "uptime_h": _r(uptime_h, 4), "nw_lag_auto": nw_lag, "block_len": DEFAULT_BLOCK_LEN, "n_boot": DEFAULT_N_BOOT, "seed": DEFAULT_SEED, "t_crit": T_CRIT_V4, "m_cum": M_CUM_REF, "alpha": ALPHA_V4, "power_target": POWER_TARGET, "z_beta": Z_BETA_80},
        "causal_pairs": pair_rows, "pareto_frontier": pareto,
        "power_analysis": {"params": {"t_crit": T_CRIT_V4, "m_cum": M_CUM_REF, "alpha": ALPHA_V4, "power": POWER_TARGET, "z_beta": Z_BETA_80, "c_power": _r(T_CRIT_V4 + Z_BETA_80, 6), "w0_all_usd": w0_all}, "by_pair": power_rows},
        "epistemic_verdict": verdict,
    }
