"""Pure-Stdlib HAC (Lag-6/12/Andrews) & Circular Block Bootstrap Inference Engine."""

from __future__ import annotations

import bisect
import itertools
import math
import random
from typing import Any

from lab_v44_vault15_simple.mod_stats_benchmarks import (
    _accum_sym, _loso_metrics, hourly_returns_from_curve,
)
from . import (
    BOOTSTRAP_BLOCK_H, BOOTSTRAP_DRAWS, BOOTSTRAP_SEED, CLEAN_UNIVERSES,
    E8, FAMILIES, FAMILY_REF_V2, K_BUDGET_SPENT, LARGE_TIERS,
    LIQ_BUFFER_DEN, LIQ_BUFFER_NUM, M_CUM_LIVE, REAL_TIERS,
    REGIME_SPLIT_PULSE, SMALL_TIERS, T_CRIT_V4, TIER_W0_E8, usd_e8,
)

GROUPS: tuple[tuple[str, str, str, tuple[str, ...], tuple[str, ...]], ...] = (
    ("ALL", "ALL", "All", FAMILIES, REAL_TIERS), ("M3", "M3", "All", ("M3",), REAL_TIERS),
    ("M5", "M5", "All", ("M5",), REAL_TIERS), ("M4", "M4", "All", ("M4",), REAL_TIERS),
    ("Small", "ALL", "Small", FAMILIES, SMALL_TIERS), ("Large", "ALL", "Large", FAMILIES, LARGE_TIERS),
)
STRATEGY_DUEL_SPECS: tuple[tuple[str, int, str, str, int, str, str], ...] = (
    ("V2_NOCYCLE_vs_REF_PURE", 1, "V2_NOCYCLE__OPT1_STATIC_HWM_OPW", "V2_NOCYCLE", 0, "REF_PURE__OPT1_STATIC_HWM_OPW", "REF_PURE"),
    ("REF_PURE_vs_REF_ACTUAL", 0, "REF_PURE__OPT1_STATIC_HWM_OPW", "REF_PURE", 0, "REF_ACTUAL", "REF_ACTUAL"),
    ("V2_NOCYCLE_vs_V2_ACTUAL", 1, "V2_NOCYCLE__OPT1_STATIC_HWM_OPW", "V2_NOCYCLE", 1, "V2_ACTUAL", "V2_ACTUAL"),
    ("HYB_NOL2_vs_REF_PURE", 0, "HYB_BASE_VOLCAP_NOL2__OPT1_STATIC_HWM_OPW", "HYB_BASE_VOLCAP_NOL2", 0, "REF_PURE__OPT1_STATIC_HWM_OPW", "REF_PURE"),
)
BASE_TRACKS: tuple[tuple[str, int], ...] = (("REF_PURE", 0), ("V2_NOCYCLE", 1))
OPT1_METRICS: tuple[tuple[str, str], ...] = (("VL", "vl_curves_e8"), ("OpW", "opw_curves_e8"), ("E_MTM_Proxy", "proxy_mtm_curves_e8"))
HWM_METRICS: tuple[str, ...] = ("VL", "VL_surv_liq", "min_EffEq_pct")
SCALE_DOM_SPECS: tuple[tuple[str, tuple[str, ...], int, float], ...] = (("Small_1_7", SMALL_TIERS, 7, 6.0 / 7.0), ("Large_1_4", LARGE_TIERS, 4, 3.0 / 4.0))
FAM_DOM_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (("ALL", FAMILIES), ("M3", ("M3",)), ("M5", ("M5",)), ("M4", ("M4",)))


def _r(val: float, digits: int = 4) -> float: return round(val, digits) if math.isfinite(val) else 0.0
def _sign_f(val: float, eps: float = 1e-12) -> int: return 1 if val > eps else (-1 if val < -eps else 0)
def _finite_floats(xs: list[float]) -> list[float]:
    return [float(x) for x in xs if isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(float(x))]


def _quantile_sorted(sv: list[float], q: float) -> float:
    m = len(sv)
    if m <= 1:
        return sv[0] if m == 1 else 0.0
    pos = max(0.0, min(float(m - 1), q * (m - 1)))
    lo = int(math.floor(pos))
    return sv[lo] + (pos - lo) * (sv[min(m - 1, lo + 1)] - sv[lo])


def _resolve_split_hour(pulse_seqs: list[int], n_hours: int, regime_split_pulse: int) -> int:
    if n_hours <= 1:
        return n_hours
    if not pulse_seqs:
        return max(1, min(n_hours - 1, int(round(int(regime_split_pulse) / 60.0))))
    pidx = bisect.bisect_left(pulse_seqs, int(regime_split_pulse))
    h = 1 if pidx <= 0 else (n_hours - 1 if pidx >= len(pulse_seqs) else (
        int(round(pidx / 60.0)) if len(pulse_seqs) >= n_hours * 60 else int(round(pidx * n_hours / len(pulse_seqs)))))
    return max(1, min(n_hours - 1, h))


def _summarize_boot_vec(obs: float, vec: list[float], digits: int = 4, probs: bool = False, valid: bool = False) -> dict[str, Any]:
    m = len(vec)
    if m == 0:
        res: dict[str, Any] = {"observed": _r(obs, digits), "boot_mean": 0.0, "boot_se": 0.0, "ci95_lo": 0.0, "ci95_hi": 0.0}
        if probs:
            res.update({"p_gt_zero": 0.0, "p_lt_zero": 0.0, "ci95_excludes_zero": False})
        return {**res, "n_valid_draws": 0} if valid else res
    bmean, sv = sum(vec) / m, sorted(vec)
    bse = math.sqrt(sum((v - bmean) ** 2 for v in vec) / (m - 1)) if m > 1 else 0.0
    p2_5, p97_5 = _quantile_sorted(sv, 0.025), _quantile_sorted(sv, 0.975)
    res = {"observed": _r(obs, digits), "boot_mean": _r(bmean, digits), "boot_se": _r(bse, digits), "ci95_lo": _r(p2_5, digits), "ci95_hi": _r(p97_5, digits)}
    if probs:
        res.update({"p_gt_zero": _r(sum(1 for v in sv if v > 0.0) / m, 6), "p_lt_zero": _r(sum(1 for v in sv if v < 0.0) / m, 6), "ci95_excludes_zero": bool(p2_5 > 0.0 or p97_5 < 0.0)})
    return {**res, "n_valid_draws": m} if valid else res


def newey_west_hac(xs: list[float], lag: int | None = None, auto_andrews: bool = False) -> dict[str, Any]:
    """Exact Bartlett-kernel Newey-West HAC estimator with fixed or Andrews (1991) lag."""
    vals = _finite_floats(xs)
    n = len(vals)
    if n == 0:
        return {"n": 0, "lag": 0, "rho1_hat": 0.0, "mean": 0.0, "sum": 0.0, "se_hac": 0.0, "t_stat": 0.0, "p_two_sided": 1.0, "passes_t_crit": False}
    total, mu = sum(vals), sum(vals) / n
    resid = [x - mu for x in vals]
    denom = sum(resid[t - 1] * resid[t - 1] for t in range(1, n)) if n >= 2 else 0.0
    rho1 = max(-0.97, min(0.97, sum(resid[t] * resid[t - 1] for t in range(1, n)) / denom)) if denom > 1e-18 else 0.0
    if auto_andrews or lag is None:
        alpha1 = (4.0 * rho1 * rho1) / (((1.0 - rho1) ** 2) * ((1.0 + rho1) ** 2))
        eff_lag = min(n - 1, max(0, int(math.floor(1.1447 * ((alpha1 * n) ** (1.0 / 3.0))))))
    else:
        eff_lag = max(0, min(int(lag), n - 1))
    lrv = sum(v * v for v in resid) / n
    for k in range(1, eff_lag + 1):
        lrv += 2.0 * (1.0 - k / (eff_lag + 1.0)) * (sum(resid[t] * resid[t - k] for t in range(k, n)) / n)
    se_hac = math.sqrt(max(lrv, 0.0)) / math.sqrt(n)
    t_stat = (mu / se_hac) if se_hac > 1e-15 else 0.0
    return {
        "n": n, "lag": eff_lag, "rho1_hat": _r(rho1, 6), "mean": _r(mu, 6), "sum": _r(total, 4),
        "se_hac": _r(se_hac, 6), "t_stat": _r(t_stat, 4), "p_two_sided": _r(math.erfc(abs(t_stat) / math.sqrt(2.0)), 6),
        "passes_t_crit": bool(abs(t_stat) >= T_CRIT_V4),
    }


def circular_block_bootstrap(
    xs: list[float], block_len: int = BOOTSTRAP_BLOCK_H, n_draws: int = BOOTSTRAP_DRAWS,
    seed: int = BOOTSTRAP_SEED, stat: str = "sum",
) -> dict[str, Any]:
    """Deterministic Circular Moving-Block Bootstrap with O(1) prefix-sum block lookup."""
    if stat not in ("sum", "mean"):
        raise ValueError(f"Unsupported bootstrap stat: {stat}")
    vals = _finite_floats(xs)
    n, nd, b_req, dig = len(vals), max(0, int(n_draws)), max(1, int(block_len)), (4 if stat == "sum" else 6)
    if n == 0 or nd == 0:
        return {**_summarize_boot_vec(0.0, [], digits=dig, probs=True), "block_len": b_req, "n_draws": nd, "seed": int(seed), "stat": stat}
    b = min(b_req, n)
    pref = list(itertools.accumulate(vals + vals[:b], initial=0.0))
    n_full, rem, inv_n, is_sum = *divmod(n, b), 1.0 / n, (stat == "sum")
    obs = sum(vals) if is_sum else sum(vals) * inv_n
    rr = random.Random(int(seed)).randrange
    boots: list[float] = []
    for _ in range(nd):
        tot = 0.0
        for _ in range(n_full):
            s = rr(n); tot += pref[s + b] - pref[s]
        if rem > 0:
            s = rr(n); tot += pref[s + rem] - pref[s]
        boots.append(tot if is_sum else tot * inv_n)
    return {**_summarize_boot_vec(obs, boots, digits=dig, probs=True), "block_len": b, "n_draws": nd, "seed": int(seed), "stat": stat}


def eval_series_inference(
    xs: list[float], split_hour: int, sym_delta_e8: dict[str, int] | None = None,
    seed: int = BOOTSTRAP_SEED, stat: str = "sum", e2_delta_usd: float | None = None,
) -> dict[str, Any]:
    """Run NW-6, NW-12, NW-Andrews, Circular Block Bootstrap, H1/H2, Regime A/B & LOSO."""
    vals = _finite_floats(xs)
    n = len(vals)
    nw6, nw12, nwa = newey_west_hac(vals, lag=6), newey_west_hac(vals, lag=12), newey_west_hac(vals, auto_andrews=True)
    boot = circular_block_bootstrap(vals, BOOTSTRAP_BLOCK_H, BOOTSTRAP_DRAWS, seed=seed, stat=stat)
    agg = sum if stat == "sum" else (lambda seg: (sum(seg) / len(seg)) if seg else 0.0)
    mid, sp = n // 2, max(0, min(n, int(split_hour)))
    h1_v, h2_v, ra_v, rb_v = agg(vals[:mid]), agg(vals[mid:]), agg(vals[:sp]), agg(vals[sp:])
    loso: dict[str, Any] | None = None
    if sym_delta_e8 is not None:
        raw = _loso_metrics(int(round(sum(vals) * E8)), sym_delta_e8)
        same_s = bool(raw["loso_all_same_sign"])
        loso = {
            "loso_worst_symbol": raw["loso_most_adverse_symbol"], "loso_worst_delta_usd": raw["loso_most_adverse_delta_usd"],
            "loso_max_influence_symbol": raw["loso_max_influence_symbol"], "loso_max_influence_usd": raw["loso_max_influence_usd"],
            "loso_all_same_sign": same_s, "loso_flips_sign": not same_s,
        }
    dig, obs = (4 if stat == "sum" else 6), boot["observed"]
    out: dict[str, Any] = {
        "epistemic_tag": "[INFERENCE]", "n_hours": n, "stat": stat, "delta_usd": _r(obs, 4), "observed": _r(obs, dig),
        "t_nw6": nw6["t_stat"], "p_nw6": nw6["p_two_sided"], "t_nw12": nw12["t_stat"], "p_nw12": nw12["p_two_sided"],
        "t_andrews": nwa["t_stat"], "lag_andrews": nwa["lag"], "rho1_hat": nwa["rho1_hat"], "p_andrews": nwa["p_two_sided"],
        "passes_t_crit_nw6": nw6["passes_t_crit"], "passes_t_crit_nw12": nw12["passes_t_crit"], "passes_t_crit_andrews": nwa["passes_t_crit"],
        "passes_t_crit_any": bool(nw6["passes_t_crit"] or nw12["passes_t_crit"] or nwa["passes_t_crit"]), "boot": boot,
        "h1_val": _r(h1_v, dig), "h2_val": _r(h2_v, dig), "h1_usd": _r(h1_v, 4), "h2_usd": _r(h2_v, 4),
        "h1_h2_same_sign": _sign_f(h1_v) == _sign_f(h2_v),
        "reg_a_val": _r(ra_v, dig), "reg_b_val": _r(rb_v, dig), "reg_a_usd": _r(ra_v, 4), "reg_b_usd": _r(rb_v, 4),
        "reg_ab_same_sign": _sign_f(ra_v) == _sign_f(rb_v), "loso": loso,
    }
    if e2_delta_usd is not None:
        out["delta_e2_usd"] = _r(float(e2_delta_usd), 4)
    return out


def _bootstrap_tps_buffer(
    ws_h: list[int], wc_h: list[int], w0_e8: int, ret_opt1: float, ret_flat: float,
    block_len: int = BOOTSTRAP_BLOCK_H, n_draws: int = BOOTSTRAP_DRAWS, seed: int = BOOTSTRAP_SEED,
) -> dict[str, Any]:
    n, buf = min(len(ws_h), len(wc_h)), w0_e8 * LIQ_BUFFER_NUM / LIQ_BUFFER_DEN
    obs_ws, obs_wc = sum(ws_h[:n]), sum(wc_h[:n])
    if n == 0 or buf <= 0.0 or obs_wc <= 0 or obs_ws <= 0:
        z = _summarize_boot_vec(0.0, [], valid=True)
        return {"opt1": {**z, "tps_buf": 0.0}, "flat": {**z, "tps_buf": 0.0}, "delta_tps_opt1_minus_flat": _summarize_boot_vec(0.0, [], probs=True, valid=True)}
    avg_obs, b = obs_ws / obs_wc, max(1, min(int(block_len), n))
    obs_o, obs_f = buf / (avg_obs * ret_opt1), buf / (avg_obs * ret_flat)
    p_ws = list(itertools.accumulate([float(x) for x in ws_h[:n] + ws_h[:b]], initial=0.0))
    p_wc = list(itertools.accumulate([float(x) for x in wc_h[:n] + wc_h[:b]], initial=0.0))
    n_full, rem, rr = *divmod(n, b), random.Random(int(seed)).randrange
    bo, bf, bd = [], [], []
    for _ in range(max(0, int(n_draws))):
        tws = twc = 0.0
        for _ in range(n_full):
            s = rr(n); tws += p_ws[s + b] - p_ws[s]; twc += p_wc[s + b] - p_wc[s]
        if rem > 0:
            s = rr(n); tws += p_ws[s + rem] - p_ws[s]; twc += p_wc[s + rem] - p_wc[s]
        if twc > 0.0 and tws > 0.0:
            aw = tws / twc; vo, vf = buf / (aw * ret_opt1), buf / (aw * ret_flat)
            bo.append(vo); bf.append(vf); bd.append(vo - vf)
    so, sf = _summarize_boot_vec(obs_o, bo, valid=True), _summarize_boot_vec(obs_f, bf, valid=True)
    return {"opt1": {**so, "tps_buf": so["observed"]}, "flat": {**sf, "tps_buf": sf["observed"]},
            "delta_tps_opt1_minus_flat": _summarize_boot_vec(obs_o - obs_f, bd, probs=True, valid=True)}


def _hourly_min_eff_pct(opw_c: list[int], upnl_c: list[int], w0_e8: int, n_hours: int) -> list[float]:
    n_p = min(len(opw_c), len(upnl_c))
    if n_p <= 0 or n_hours <= 0 or w0_e8 <= 0:
        return [100.0] * max(0, n_hours)
    scale, fixed60 = 100.0 / w0_e8, (n_p >= n_hours * 60)
    return [min(int(opw_c[p]) + int(upnl_c[p]) for p in range(
        (h * 60) if fixed60 else min(n_p - 1, (h * n_p) // n_hours),
        ((h + 1) * 60 if h < n_hours - 1 else n_p) if fixed60 else min(n_p, max(min(n_p - 1, (h * n_p) // n_hours) + 1, ((h + 1) * n_p) // n_hours)),
    )) * scale for h in range(n_hours)]


def _eval_e2_delta_usd(
    u_pub: dict[str, Any], by_port: dict[str, dict[str, Any]], fam_key: str, scale_key: str,
    pairs_a: list[tuple[str, str]], var_a: str, pairs_b: list[tuple[str, str]], var_b: str,
) -> float:
    by_fs = u_pub.get("by_family_scale") or {}
    ra, rb = ((by_fs.get(fam_key) or {}).get(scale_key) or {}).get(var_a), ((by_fs.get(fam_key) or {}).get(scale_key) or {}).get(var_b)
    if isinstance(ra, dict) and isinstance(rb, dict) and "e2_mtm_net_usd" in ra and "e2_mtm_net_usd" in rb:
        return float(ra["e2_mtm_net_usd"]) - float(rb["e2_mtm_net_usd"])
    def _rec_e2(a: str, t: str, v: str) -> float:
        r = (by_port.get(f"{a}|{t}") or {}).get(v) or {}
        return float(r["e2_mtm_net_usd"]) if "e2_mtm_net_usd" in r else (int(r.get("e2_mtm_net_e8") or 0) / E8)
    return sum(_rec_e2(a, t, var_a) for a, t in pairs_a) - sum(_rec_e2(a, t, var_b) for a, t in pairs_b)


def run_bootstrap_inference(
    ctx: dict[str, Any], e2_out: dict[str, Any], regime_split_pulse: int = REGIME_SPLIT_PULSE,
) -> dict[str, Any]:
    """Run HAC (Lag-6/12/Andrews) & Circular Block Bootstrap across all universes and groups."""
    in_mem, pub_unis = e2_out.get("_in_memory") or {}, e2_out.get("universes") or {}
    in_mem_unis = in_mem.get("universes") or {}
    n_hours = int(in_mem.get("n_hours") or 0)
    if n_hours <= 0:
        n_hours = next((max(1, len(next(iter(cs.values()))) // 60) for u_d in in_mem_unis.values() if (cs := u_d.get("mtm_curves_e8"))), 0)
    split_hour = _resolve_split_hour([int(x) for x in (in_mem.get("pulse_seqs") or ctx.get("pulse_seqs") or ())], n_hours, regime_split_pulse)
    u_names = tuple(u for u, _ in CLEAN_UNIVERSES)
    strategy_duels: dict[str, Any] = {d[0]: {u: {} for u in u_names} for d in STRATEGY_DUEL_SPECS}
    opt1_inf: dict[str, Any] = {b: {m: {u: {} for u in u_names} for m, _ in OPT1_METRICS} for b, _ in BASE_TRACKS}
    hwm_inf: dict[str, Any] = {b: {m: {u: {} for u in u_names} for m in HWM_METRICS} for b, _ in BASE_TRACKS}
    scale_dom: dict[str, Any] = {b: {u: {} for u in u_names} for b, _ in BASE_TRACKS}
    tot_cells, any_p6, any_p12, any_pa, max_t6, max_t6_lbl, max_t12, max_ta = 0, False, False, False, 0.0, "", 0.0, 0.0

    for u, excl in CLEAN_UNIVERSES:
        u_mem, u_pub = in_mem_unis.get(u) or {}, pub_unis.get(u) or {}
        by_port = u_mem.get("by_portfolio") or u_pub.get("by_portfolio") or {}
        sym_h_map, win_h_map, liq_map = u_mem.get("symbol_hourly_e8") or {}, u_mem.get("win_hourly_e8") or {}, u_mem.get("liq_ts_by_port_bmode") or {}
        opw_cs, upnl_cs = u_mem.get("opw_curves_e8") or {}, u_mem.get("upnl_curves_e8") or {}
        h_cache: dict[tuple[str, str, str, str], list[int]] = {}
        eff_cache: dict[tuple[str, str, str], list[float]] = {}

        def _hret(ckey: str, arm: str, tier: str, var: str) -> list[int]:
            k = (ckey, arm, tier, var)
            if k not in h_cache:
                c = (u_mem.get(ckey) or {}).get((arm, tier, var))
                h_cache[k] = hourly_returns_from_curve(c, n_hours) if c else [0] * n_hours
            return h_cache[k]

        def _diff_usd(ckey: str, pa: list[tuple[str, str]], va: str, pb: list[tuple[str, str]], vb: str) -> list[float]:
            acc = [0] * n_hours
            for (aa, ta), (ab, tb) in zip(pa, pb):
                ha, hb = _hret(ckey, aa, ta, va), _hret(ckey, ab, tb, vb)
                for h in range(n_hours):
                    acc[h] += ha[h] - hb[h]
            return [v / E8 for v in acc]

        for dkey, ta, va, ba_def, tb, vb, bb_def in STRATEGY_DUEL_SPECS:
            for glbl, fkey, skey, fams, tiers in GROUPS:
                pa, pb = [(FAMILY_REF_V2[f][ta], t) for f in fams for t in tiers], [(FAMILY_REF_V2[f][tb], t) for f in fams for t in tiers]
                sa_h, sb_h = {}, {}
                for (aa, ta_t), (ab, tb_t) in zip(pa, pb):
                    ba = str(((by_port.get(f"{aa}|{ta_t}") or {}).get(va) or {}).get("base_mode") or ba_def)
                    bb = str(((by_port.get(f"{ab}|{tb_t}") or {}).get(vb) or {}).get("base_mode") or bb_def)
                    _accum_sym(sa_h, sym_h_map.get((aa, ta_t, ba)) or sym_h_map.get((aa, ta_t, va), {}), n_hours)
                    _accum_sym(sb_h, sym_h_map.get((ab, tb_t, bb)) or sym_h_map.get((ab, tb_t, vb), {}), n_hours)
                sym_tot = {s: sum(sa_h.get(s, ())) - sum(sb_h.get(s, ())) for s in (set(sa_h) | set(sb_h)) if s not in excl}
                cell = eval_series_inference(_diff_usd("mtm_curves_e8", pa, va, pb, vb), split_hour, sym_tot, BOOTSTRAP_SEED, "sum",
                                             _eval_e2_delta_usd(u_pub, by_port, fkey, skey, pa, va, pb, vb))
                strategy_duels[dkey][u][glbl] = cell; tot_cells += 1
                any_p6, any_p12, any_pa = any_p6 or cell["passes_t_crit_nw6"], any_p12 or cell["passes_t_crit_nw12"], any_pa or cell["passes_t_crit_andrews"]
                at6, at12, ata = abs(float(cell["t_nw6"])), abs(float(cell["t_nw12"])), abs(float(cell["t_andrews"]))
                if at6 > max_t6 or not max_t6_lbl:
                    max_t6, max_t6_lbl = at6, f"{dkey}|{u}|{glbl}"
                max_t12, max_ta = max(max_t12, at12), max(max_ta, ata)

        for bmode, trk in BASE_TRACKS:
            v_opt, v_flt, v_mtm = f"{bmode}__OPT1_STATIC_HWM_OPW", f"{bmode}__FLAT_V15_HWM_OPW", f"{bmode}__OPT1_STATIC_HWM_MTM"
            for glbl, _, _, fams, tiers in GROUPS:
                ps = [(FAMILY_REF_V2[f][trk], t) for f in fams for t in tiers]
                for mlbl, ckey in OPT1_METRICS:
                    opt1_inf[bmode][mlbl][u][glbl] = eval_series_inference(_diff_usd(ckey, ps, v_opt, ps, v_flt), split_hour, None, BOOTSTRAP_SEED, "sum")
                hwm_inf[bmode]["VL"][u][glbl] = eval_series_inference(_diff_usd("vl_curves_e8", ps, v_mtm, ps, v_opt), split_hour, None, BOOTSTRAP_SEED, "sum")
                liq_ps = [(a, t) for a, t in ps if (liq_map.get((a, t, bmode)) if (a, t, bmode) in liq_map else liq_map.get(f"{a}|{t}|{bmode}")) is not None]
                surv_c = eval_series_inference(_diff_usd("vl_curves_e8", liq_ps, v_mtm, liq_ps, v_opt), split_hour, None, BOOTSTRAP_SEED, "sum")
                surv_c["liq_portfolios_cnt"] = len(liq_ps); hwm_inf[bmode]["VL_surv_liq"][u][glbl] = surv_c
                ma_vecs, mb_vecs = [], []
                for a, t in ps:
                    w0 = int(((by_port.get(f"{a}|{t}") or {}).get(v_opt) or {}).get("w0_e8") or TIER_W0_E8[t])
                    for vv, tgt in ((v_mtm, ma_vecs), (v_opt, mb_vecs)):
                        if (a, t, vv) in opw_cs and (a, t, vv) in upnl_cs:
                            if (a, t, vv) not in eff_cache:
                                eff_cache[(a, t, vv)] = _hourly_min_eff_pct(opw_cs[(a, t, vv)], upnl_cs[(a, t, vv)], w0, n_hours)
                            tgt.append(eff_cache[(a, t, vv)])
                if ma_vecs and mb_vecs and n_hours > 0:
                    ga, gb = [min(v[h] for v in ma_vecs) for h in range(n_hours)], [min(v[h] for v in mb_vecs) for h in range(n_hours)]
                    diff_pp, g_a, g_b = [ga[h] - gb[h] for h in range(n_hours)], min(ga), min(gb)
                else:
                    diff_pp, g_a, g_b = [0.0] * n_hours, 100.0, 100.0
                eff_c = eval_series_inference(diff_pp, split_hour, None, BOOTSTRAP_SEED, "mean")
                eff_c.update({"delta_global_min_eff_pp": _r(g_a - g_b, 4), "mtm_global_min_eff_pct": _r(g_a, 4), "opw_global_min_eff_pct": _r(g_b, 4)})
                hwm_inf[bmode]["min_EffEq_pct"][u][glbl] = eff_c; tot_cells += 6
            for fam_lbl, fams in FAM_DOM_GROUPS:
                scale_dom[bmode][u][fam_lbl] = {}
                for sc_lbl, tiers, div_o, ret_o in SCALE_DOM_SPECS:
                    ps = [(FAMILY_REF_V2[f][trk], t) for f in fams for t in tiers]
                    w0_e8 = sum(int(((by_port.get(f"{a}|{t}") or {}).get(v_opt) or {}).get("w0_e8") or TIER_W0_E8[t]) for a, t in ps)
                    vo_h, vf_h, ws_h, wc_h = [0] * n_hours, [0] * n_hours, [0] * n_hours, [0] * n_hours
                    for a, t in ps:
                        ho, hf = _hret("vl_curves_e8", a, t, v_opt), _hret("vl_curves_e8", a, t, v_flt)
                        for h in range(n_hours):
                            vo_h[h] += ho[h]; vf_h[h] += hf[h]
                        if (wh := win_h_map.get((a, t, bmode))) and len(wh) == 2:
                            for h in range(min(n_hours, len(wh[0]), len(wh[1]))):
                                ws_h[h] += int(wh[0][h]); wc_h[h] += int(wh[1][h])
                    s_o, s_f = [v * 24.0 / E8 for v in vo_h], [v * 24.0 / E8 for v in vf_h]
                    b_o, b_f, b_d = (circular_block_bootstrap(s, BOOTSTRAP_BLOCK_H, BOOTSTRAP_DRAWS, BOOTSTRAP_SEED, "mean") for s in (s_o, s_f, [a - b for a, b in zip(s_o, s_f)]))
                    bps_f = (10_000.0 * E8 / w0_e8) if w0_e8 > 0 else 0.0
                    scale_dom[bmode][u][fam_lbl][sc_lbl] = {
                        "divisor_opt1": div_o, "divisor_flat": 5, "ret_frac_opt1": _r(ret_o, 6), "ret_frac_flat": 0.8, "w0_usd": usd_e8(w0_e8, 2),
                        "vl_per_day_opt1_usd": _r(b_o["observed"], 4), "vl_per_day_flat_usd": _r(b_f["observed"], 4), "delta_vl_per_day_usd": _r(b_d["observed"], 4),
                        "vl_per_day_opt1_bps_w0": _r(b_o["observed"] * bps_f, 4), "vl_per_day_flat_bps_w0": _r(b_f["observed"] * bps_f, 4), "delta_vl_per_day_bps_w0": _r(b_d["observed"] * bps_f, 4),
                        "vl_per_day_opt1_boot": b_o, "vl_per_day_flat_boot": b_f, "delta_vl_per_day_boot": b_d,
                        "vl_per_day_opt1_bps_w0_ci95": [_r(b_o["ci95_lo"] * bps_f, 4), _r(b_o["ci95_hi"] * bps_f, 4)],
                        "vl_per_day_flat_bps_w0_ci95": [_r(b_f["ci95_lo"] * bps_f, 4), _r(b_f["ci95_hi"] * bps_f, 4)],
                        "delta_vl_per_day_bps_w0_ci95": [_r(b_d["ci95_lo"] * bps_f, 4), _r(b_d["ci95_hi"] * bps_f, 4)],
                        "tps_to_1_liq_buffer": _bootstrap_tps_buffer(ws_h, wc_h, w0_e8, ret_o, 0.8),
                    }
    return {
        "meta": {"epistemic_tag": "[INFERENCE]", "n_hours": n_hours, "split_hour": split_hour, "bootstrap_draws": BOOTSTRAP_DRAWS,
                 "bootstrap_block_h": BOOTSTRAP_BLOCK_H, "bootstrap_seed": BOOTSTRAP_SEED, "t_crit": T_CRIT_V4, "m_cum_live": M_CUM_LIVE, "k_budget_spent": K_BUDGET_SPENT},
        "strategy_duels": strategy_duels, "opt1_vs_flat_inference": opt1_inf, "hwm_mtm_vs_opw_inference": hwm_inf, "scale_dominance_small_vs_large": scale_dom,
        "global_significance_summary": {
            "cells_evaluated": tot_cells, "any_strategy_duel_passes_t_crit_nw6": any_p6, "any_strategy_duel_passes_t_crit_nw12": any_p12,
            "any_strategy_duel_passes_t_crit_andrews": any_pa, "max_abs_t_nw6": _r(max_t6, 4), "max_abs_t_nw6_label": max_t6_lbl,
            "max_abs_t_nw12": _r(max_t12, 4), "max_abs_t_andrews": _r(max_ta, 4),
        },
    }
