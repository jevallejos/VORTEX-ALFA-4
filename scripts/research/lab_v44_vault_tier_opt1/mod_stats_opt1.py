"""Statistical Analysis, Parity Audit, Option 1 & HWM_MTM Duels for Lab V4.4."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from lab_v44_vault15_simple.mod_stats_benchmarks import (
    NW_LAG_DEFAULT, _accum_sym, _loso_metrics, _resolve_uptime_h,
    hourly_returns_from_curve, newey_west_tstat_lag,
)
from . import (
    E8, FAMILIES, FAMILY_REF_V2, K_BUDGET_SPENT, LARGE_TIERS, M_CUM_LIVE,
    OFFICIAL_CUT_CLT, OFFICIAL_CUT_HOURS, PROD_HOST_NO_TOUCH, REAL_TIERS,
    REF_ARMS, SIM_REF_BASES, SIM_V2_BASES, SMALL_TIERS, STAGE_LABEL_DEFAULT,
    T_CRIT_V4, TARGET_ARMS, THIN_SYMBOLS, TIER_W0_E8, V2_ARMS, usd_e8,
)

FAMILY_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (("M3", ("M3",)), ("M5", ("M5",)), ("M4", ("M4",)), ("ALL", FAMILIES))
SCALES: tuple[tuple[str, tuple[str, ...]], ...] = (("All", REAL_TIERS), ("Small", SMALL_TIERS), ("Large", LARGE_TIERS))
SLICES: tuple[tuple[str, frozenset[str]], ...] = (("Full", frozenset()), ("Ex-STRK", frozenset({"STRKUSDT"})), ("Ex-THIN", THIN_SYMBOLS))
PARITY_PAIRS: tuple[tuple[str, str, str, tuple[str, ...]], ...] = (
    ("REF_ACTUAL", "REF_ACTUAL", "REF_ACTUAL", REF_ARMS),
    ("REF_NOVAULT_FLAT_vs_V15_HWM", "REF_NOVAULT__FLAT_V15_HWM_OPW", "REF_NOVAULT_V15_HWM", REF_ARMS),
    ("REF_PURE_FLAT_vs_V15_HWM", "REF_PURE__FLAT_V15_HWM_OPW", "REF_PURE_V15_HWM", REF_ARMS),
    ("V2_ACTUAL", "V2_ACTUAL", "V2_ACTUAL", V2_ARMS),
    ("V2_NOCYCLE_FLAT_vs_V15_HWM", "V2_NOCYCLE__FLAT_V15_HWM_OPW", "V2_NOCYCLE_V15_HWM", V2_ARMS),
)
PARITY_FIELDS: tuple[tuple[str, str], ...] = (
    ("e_mtm_net_e8", "e_mtm_net_e8"), ("op_wallet_e8", "op_wallet_e8"),
    ("vault_locked_e8", "vault_locked_e8"), ("open_upnl_e8", "open_upnl_e8"),
    ("realized_net_e8", "realized_net_e8"), ("min_opw_e8", "min_opw_e8"),
    ("skipped_below_opw_e8", "skipped_e8"), ("proxy_delta_e_mtm_e8", "proxy_delta_e_mtm_e8"),
)
OPT1_VS_FLAT_SPECS: tuple[tuple[str, str, str], ...] = (
    ("REF_PURE__OPT1_STATIC_vs_FLAT", "REF_PURE__OPT1_STATIC_HWM_OPW", "REF_PURE__FLAT_V15_HWM_OPW"),
    ("REF_PURE__OPT1_DYNAMIC_vs_FLAT", "REF_PURE__OPT1_DYNAMIC_HWM_OPW", "REF_PURE__FLAT_V15_HWM_OPW"),
    ("V2_NOCYCLE__OPT1_STATIC_vs_FLAT", "V2_NOCYCLE__OPT1_STATIC_HWM_OPW", "V2_NOCYCLE__FLAT_V15_HWM_OPW"),
    ("V2_NOCYCLE__OPT1_DYNAMIC_vs_FLAT", "V2_NOCYCLE__OPT1_DYNAMIC_HWM_OPW", "V2_NOCYCLE__FLAT_V15_HWM_OPW"),
    ("HYB_NOL2__OPT1_STATIC_vs_FLAT", "HYB_BASE_VOLCAP_NOL2__OPT1_STATIC_HWM_OPW", "HYB_BASE_VOLCAP_NOL2__FLAT_V15_HWM_OPW"),
    ("HYB_L2A__OPT1_STATIC_vs_FLAT", "HYB_BASE_VOLCAP_L2A__OPT1_STATIC_HWM_OPW", "HYB_BASE_VOLCAP_L2A__FLAT_V15_HWM_OPW"),
)
HWM_MTM_VS_OPW_SPECS: tuple[tuple[str, str, str], ...] = (
    ("REF_PURE__OPT1_STATIC_MTM_vs_OPW", "REF_PURE__OPT1_STATIC_HWM_MTM", "REF_PURE__OPT1_STATIC_HWM_OPW"),
    ("REF_NOVAULT__OPT1_STATIC_MTM_vs_OPW", "REF_NOVAULT__OPT1_STATIC_HWM_MTM", "REF_NOVAULT__OPT1_STATIC_HWM_OPW"),
    ("V2_NOCYCLE__OPT1_STATIC_MTM_vs_OPW", "V2_NOCYCLE__OPT1_STATIC_HWM_MTM", "V2_NOCYCLE__OPT1_STATIC_HWM_OPW"),
    ("HYB_NOL2__OPT1_STATIC_MTM_vs_OPW", "HYB_BASE_VOLCAP_NOL2__OPT1_STATIC_HWM_MTM", "HYB_BASE_VOLCAP_NOL2__OPT1_STATIC_HWM_OPW"),
    ("HYB_L2A__OPT1_STATIC_MTM_vs_OPW", "HYB_BASE_VOLCAP_L2A__OPT1_STATIC_HWM_MTM", "HYB_BASE_VOLCAP_L2A__OPT1_STATIC_HWM_OPW"),
    ("REF_PURE__OPT1_DYNAMIC_MTM_vs_OPW", "REF_PURE__OPT1_DYNAMIC_HWM_MTM", "REF_PURE__OPT1_DYNAMIC_HWM_OPW"),
    ("V2_NOCYCLE__OPT1_DYNAMIC_MTM_vs_OPW", "V2_NOCYCLE__OPT1_DYNAMIC_HWM_MTM", "V2_NOCYCLE__OPT1_DYNAMIC_HWM_OPW"),
)
HYBRID_VOLCAP_DUEL_SPECS: tuple[tuple[str, int, str, int, str], ...] = (
    ("HYB_NOL2_vs_REF_PURE", 0, "HYB_BASE_VOLCAP_NOL2__OPT1_STATIC_HWM_OPW", 0, "REF_PURE__OPT1_STATIC_HWM_OPW"),
    ("V2_NOCYCLE_vs_HYB_NOL2", 1, "V2_NOCYCLE__OPT1_STATIC_HWM_OPW", 0, "HYB_BASE_VOLCAP_NOL2__OPT1_STATIC_HWM_OPW"),
    ("V2_NOCYCLE_vs_REF_PURE", 1, "V2_NOCYCLE__OPT1_STATIC_HWM_OPW", 0, "REF_PURE__OPT1_STATIC_HWM_OPW"),
    ("HYB_L2A_vs_REF_NOVAULT", 0, "HYB_BASE_VOLCAP_L2A__OPT1_STATIC_HWM_OPW", 0, "REF_NOVAULT__OPT1_STATIC_HWM_OPW"),
    ("V2_NOCYCLE_vs_HYB_L2A", 1, "V2_NOCYCLE__OPT1_STATIC_HWM_OPW", 0, "HYB_BASE_VOLCAP_L2A__OPT1_STATIC_HWM_OPW"),
    ("HYB_NOL2_vs_REF_ACTUAL", 0, "HYB_BASE_VOLCAP_NOL2__OPT1_STATIC_HWM_OPW", 0, "REF_ACTUAL"),
    ("HYB_L2A_vs_REF_ACTUAL", 0, "HYB_BASE_VOLCAP_L2A__OPT1_STATIC_HWM_OPW", 0, "REF_ACTUAL"),
    ("REF_PURE_vs_REF_ACTUAL", 0, "REF_PURE__OPT1_STATIC_HWM_OPW", 0, "REF_ACTUAL"),
    ("V2_NOCYCLE_vs_V2_ACTUAL", 1, "V2_NOCYCLE__OPT1_STATIC_HWM_OPW", 1, "V2_ACTUAL"),
)
ALL_SIM_BASES: tuple[str, ...] = (*SIM_REF_BASES, *SIM_V2_BASES)
LOCK_MODES: tuple[str, ...] = ("HWM_OPW", "HWM_MTM")


def _r(val: float, digits: int = 4) -> float:
    return round(val, digits) if math.isfinite(val) else 0.0


def _sign_int(val: int) -> int:
    return 1 if val > 0 else (-1 if val < 0 else 0)


def _check_parity_vs_baseline(by_port: dict[str, dict[str, Any]], baseline_json_path: Path | None) -> dict[str, Any]:
    bpath = Path(baseline_json_path) if baseline_json_path is not None else None
    if bpath is None or not bpath.is_file():
        return {"baseline_path": bpath.as_posix() if bpath is not None else "", "baseline_found": False,
                "portfolios_checked": 0, "pairs_checked": 0, "max_abs_diff_e8": 0, "all_exact_zero_diff": False, "by_pair": {}}
    base_bp = (json.loads(bpath.read_text(encoding="utf-8")).get("simulations_e8") or {}).get("by_portfolio") or {}
    checked_ports: set[str] = set()
    pairs_checked, global_max, by_pair = 0, 0, {}
    expected_pairs = sum(len(arms) * len(REAL_TIERS) for _, _, _, arms in PARITY_PAIRS)
    for lbl, new_var, old_var, arms in PARITY_PAIRS:
        pair_max, pair_exact = 0, True
        for arm in arms:
            for tier in REAL_TIERS:
                pkey = f"{arm}|{tier}"
                rn, ro = (by_port.get(pkey) or {}).get(new_var), (base_bp.get(pkey) or {}).get(old_var)
                if not isinstance(rn, dict) or not isinstance(ro, dict):
                    pair_exact = False
                    continue
                checked_ports.add(pkey); pairs_checked += 1
                for nf, of in PARITY_FIELDS:
                    if nf not in rn or of not in ro:
                        pair_exact = False
                    else:
                        pair_max = max(pair_max, abs(int(rn[nf]) - int(ro[of])))
        by_pair[lbl] = {"max_abs_diff_e8": pair_max, "exact": pair_exact and pair_max == 0}
        global_max = max(global_max, pair_max)
    all_ok = (global_max == 0 and len(checked_ports) == len(TARGET_ARMS) * len(REAL_TIERS)
              and pairs_checked == expected_pairs and all(v["exact"] for v in by_pair.values()))
    return {"baseline_path": bpath.as_posix(), "baseline_found": True, "portfolios_checked": len(checked_ports),
            "pairs_checked": pairs_checked, "max_abs_diff_e8": global_max, "all_exact_zero_diff": all_ok, "by_pair": by_pair}


def _build_opt1_vs_flat_duels(by_fs: dict[str, dict[str, dict[str, Any]]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for duel_key, treat_var, ctrl_var in OPT1_VS_FLAT_SPECS:
        grid: dict[str, dict[str, Any]] = {}
        for fam_lbl, _ in FAMILY_GROUPS:
            grid[fam_lbl] = {}
            for sc_lbl, _ in SCALES:
                tr = (by_fs.get(fam_lbl) or {}).get(sc_lbl, {}).get(treat_var) or {}
                ct = (by_fs.get(fam_lbl) or {}).get(sc_lbl, {}).get(ctrl_var) or {}
                d_mtm = int(tr.get("e_mtm_net_e8") or 0) - int(ct.get("e_mtm_net_e8") or 0)
                t_prx, c_prx = int(tr.get("proxy_e_mtm_net_e8") or 0), int(ct.get("proxy_e_mtm_net_e8") or 0)
                t_vl, c_vl = int(tr.get("vault_locked_e8") or 0), int(ct.get("vault_locked_e8") or 0)
                t_tps, c_tps = float(tr.get("tps_to_rebuild_1_liq_buffer") or 0.0), float(ct.get("tps_to_rebuild_1_liq_buffer") or 0.0)
                grid[fam_lbl][sc_lbl] = {
                    "w0_usd": usd_e8(int(tr.get("w0_e8") or 0), 2), "delta_e_mtm_e8": d_mtm, "delta_e_mtm_usd": usd_e8(d_mtm),
                    "delta_proxy_e_mtm_usd": usd_e8(t_prx - c_prx), "delta_vl_usd": usd_e8(t_vl - c_vl),
                    "delta_vl_pct_w0": _r(float(tr.get("vl_pct_w0") or 0.0) - float(ct.get("vl_pct_w0") or 0.0), 4),
                    "delta_vl_surv_liq_usd": usd_e8(int(tr.get("vl_surviving_after_liq_e8") or 0) - int(ct.get("vl_surviving_after_liq_e8") or 0)),
                    "delta_opw_usd": usd_e8(int(tr.get("op_wallet_e8") or 0) - int(ct.get("op_wallet_e8") or 0)),
                    "delta_min_opw_pct": _r(float(tr.get("min_opw_pct_w0") or 0.0) - float(ct.get("min_opw_pct_w0") or 0.0), 4),
                    "delta_min_eff_eq_pct": _r(float(tr.get("min_effective_equity_pct_w0") or 0.0) - float(ct.get("min_effective_equity_pct_w0") or 0.0), 4),
                    "delta_avg_opw_red_usd": usd_e8(int(tr.get("avg_opw_during_red_upnl_e8") or 0) - int(ct.get("avg_opw_during_red_upnl_e8") or 0)),
                    "delta_tps_buffer": _r(t_tps - c_tps, 4), "treat_vl_usd": usd_e8(t_vl), "ctrl_vl_usd": usd_e8(c_vl),
                    "treat_proxy_e_mtm_usd": usd_e8(t_prx), "ctrl_proxy_e_mtm_usd": usd_e8(c_prx),
                    "treat_tps_buffer": _r(t_tps, 4), "ctrl_tps_buffer": _r(c_tps, 4), "conservation_exact_zero": d_mtm == 0,
                }
        out[duel_key] = {"treatment": treat_var, "control": ctrl_var, "by_family_scale": grid}
    return out


def _build_hwm_mtm_vs_opw_duels(by_fs: dict[str, dict[str, dict[str, Any]]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for duel_key, mtm_var, opw_var in HWM_MTM_VS_OPW_SPECS:
        grid: dict[str, dict[str, Any]] = {}
        for fam_lbl, _ in FAMILY_GROUPS:
            grid[fam_lbl] = {}
            for sc_lbl, _ in SCALES:
                tm = (by_fs.get(fam_lbl) or {}).get(sc_lbl, {}).get(mtm_var) or {}
                co = (by_fs.get(fam_lbl) or {}).get(sc_lbl, {}).get(opw_var) or {}
                d_mtm = int(tm.get("e_mtm_net_e8") or 0) - int(co.get("e_mtm_net_e8") or 0)
                m_surv, o_surv = int(tm.get("vl_surviving_after_liq_e8") or 0), int(co.get("vl_surviving_after_liq_e8") or 0)
                grid[fam_lbl][sc_lbl] = {
                    "w0_usd": usd_e8(int(tm.get("w0_e8") or 0), 2), "delta_e_mtm_e8": d_mtm, "delta_e_mtm_usd": usd_e8(d_mtm),
                    "delta_proxy_e_mtm_usd": usd_e8(int(tm.get("proxy_e_mtm_net_e8") or 0) - int(co.get("proxy_e_mtm_net_e8") or 0)),
                    "delta_vl_usd": usd_e8(int(tm.get("vault_locked_e8") or 0) - int(co.get("vault_locked_e8") or 0)),
                    "delta_vl_surv_liq_usd": usd_e8(m_surv - o_surv),
                    "delta_opw_usd": usd_e8(int(tm.get("op_wallet_e8") or 0) - int(co.get("op_wallet_e8") or 0)),
                    "delta_min_opw_pct": _r(float(tm.get("min_opw_pct_w0") or 0.0) - float(co.get("min_opw_pct_w0") or 0.0), 4),
                    "delta_min_eff_eq_pct": _r(float(tm.get("min_effective_equity_pct_w0") or 0.0) - float(co.get("min_effective_equity_pct_w0") or 0.0), 4),
                    "delta_avg_opw_red_usd": usd_e8(int(tm.get("avg_opw_during_red_upnl_e8") or 0) - int(co.get("avg_opw_during_red_upnl_e8") or 0)),
                    "mtm_skipped_mtm_cnt": int(tm.get("skipped_below_mtm_cnt") or 0),
                    "mtm_skipped_mtm_usd": usd_e8(int(tm.get("skipped_below_mtm_e8") or 0)),
                    "mtm_decap_below_mtm_w0": int(tm.get("decap_deposits_below_mtm_w0") or 0),
                    "opw_deposits_below_mtm_w0": int(co.get("decap_deposits_below_mtm_w0") or 0),
                    "mtm_vl_surv_liq_usd": usd_e8(m_surv), "opw_vl_surv_liq_usd": usd_e8(o_surv),
                    "conservation_exact_zero": d_mtm == 0,
                }
        out[duel_key] = {"treatment": mtm_var, "control": opw_var, "by_family_scale": grid}
    return out


def _build_static_vs_dynamic_audit(by_port: dict[str, dict[str, Any]]) -> dict[str, Any]:
    crossings: list[dict[str, Any]] = []
    summary_by_bl: dict[str, dict[str, Any]] = {}
    for bmode in ALL_SIM_BASES:
        arms = REF_ARMS if bmode in SIM_REF_BASES else V2_ARMS
        for lock in LOCK_MODES:
            s_var, d_var = f"{bmode}__OPT1_STATIC_{lock}", f"{bmode}__OPT1_DYNAMIC_{lock}"
            c_cnt = tr_tot = pl_tot = d_vl_sum = d_opw_sum = d_prx_sum = 0
            for arm in arms:
                for tier in REAL_TIERS:
                    pkey = f"{arm}|{tier}"
                    pdict = by_port.get(pkey) or {}
                    stat, dyn = pdict.get(s_var), pdict.get(d_var)
                    if not stat or not dyn:
                        continue
                    tr_c, pl_c = int(dyn.get("band_transitions_trade_cnt") or 0), int(dyn.get("band_transitions_pulse_cnt") or 0)
                    s_vl, d_vl = int(stat.get("vault_locked_e8") or 0), int(dyn.get("vault_locked_e8") or 0)
                    d_vl_e8 = d_vl - s_vl
                    tr_tot, pl_tot, d_vl_sum = tr_tot + tr_c, pl_tot + pl_c, d_vl_sum + d_vl_e8
                    d_opw_sum += int(dyn.get("op_wallet_e8") or 0) - int(stat.get("op_wallet_e8") or 0)
                    d_prx_sum += int(dyn.get("proxy_e_mtm_net_e8") or 0) - int(stat.get("proxy_e_mtm_net_e8") or 0)
                    if pl_c > 0 or tr_c > 0 or d_vl_e8 != 0:
                        c_cnt += 1
                        crossings.append({
                            "portfolio": pkey, "base_mode": bmode, "lock": lock, "static_vl_usd": usd_e8(s_vl),
                            "dynamic_vl_usd": usd_e8(d_vl), "delta_vl_e8": d_vl_e8, "delta_vl_usd": usd_e8(d_vl_e8),
                            "band_transitions_trade_cnt": tr_c, "band_transitions_pulse_cnt": pl_c,
                            "divisors_used": list(dyn.get("divisors_used") or []),
                        })
            summary_by_bl[f"{bmode}__{lock}"] = {
                "crossing_portfolios_cnt": c_cnt, "total_trade_transitions": tr_tot, "total_pulse_transitions": pl_tot,
                "delta_vl_all_usd": usd_e8(d_vl_sum), "delta_opw_all_usd": usd_e8(d_opw_sum), "delta_proxy_all_usd": usd_e8(d_prx_sum),
            }
    crossings.sort(key=lambda r: (r["base_mode"], r["lock"], r["portfolio"]))
    return {"portfolios_with_band_crossings": crossings, "summary_by_base_lock": summary_by_bl}


def _eval_duel_grid(
    by_port: dict[str, dict[str, Any]], hourly_cache: dict[tuple[str, str, str], list[int]],
    sym_hourly: dict[tuple[str, str, str], dict[str, list[int]]], n_hours: int,
    track_a: int, var_a: str, track_b: int, var_b: str,
) -> dict[str, Any]:
    grid, mid = {}, n_hours // 2
    for fam_lbl, fam_list in FAMILY_GROUPS:
        grid[fam_lbl] = {}
        arm_pairs = [(FAMILY_REF_V2[f][track_a], FAMILY_REF_V2[f][track_b]) for f in fam_list]
        for sc_lbl, tiers in SCALES:
            w0_e8 = vl_a = vl_b = opw_a = opw_b = tf_a = tf_b = 0
            a_full, b_full = [0] * n_hours, [0] * n_hours
            sym_a_h: dict[str, list[int]] = {}
            sym_b_h: dict[str, list[int]] = {}
            for arm_a, arm_b in arm_pairs:
                for tier in tiers:
                    ra = (by_port.get(f"{arm_a}|{tier}") or {}).get(var_a) or {}
                    rb = (by_port.get(f"{arm_b}|{tier}") or {}).get(var_b) or {}
                    w0_e8 += int(ra.get("w0_e8") or TIER_W0_E8[tier])
                    vl_a, vl_b = vl_a + int(ra.get("vault_locked_e8") or 0), vl_b + int(rb.get("vault_locked_e8") or 0)
                    opw_a, opw_b = opw_a + int(ra.get("op_wallet_e8") or 0), opw_b + int(rb.get("op_wallet_e8") or 0)
                    tf_a, tf_b = tf_a + int(ra.get("taker_flush_fees_e8") or 0), tf_b + int(rb.get("taker_flush_fees_e8") or 0)
                    ha = hourly_cache.get((arm_a, tier, var_a)) or [0] * n_hours
                    hb = hourly_cache.get((arm_b, tier, var_b)) or [0] * n_hours
                    for h in range(n_hours):
                        a_full[h] += ha[h]
                        b_full[h] += hb[h]
                    ba, bb = str(ra.get("base_mode") or var_a), str(rb.get("base_mode") or var_b)
                    _accum_sym(sym_a_h, sym_hourly.get((arm_a, tier, ba)) or sym_hourly.get((arm_a, tier, var_a), {}), n_hours)
                    _accum_sym(sym_b_h, sym_hourly.get((arm_b, tier, bb)) or sym_hourly.get((arm_b, tier, var_b), {}), n_hours)
            sym_tot = {s: sum(sym_a_h.get(s, ())) - sum(sym_b_h.get(s, ())) for s in (set(sym_a_h) | set(sym_b_h))}
            sc_out: dict[str, Any] = {}
            for slc_lbl, excl in SLICES:
                diff_h = [a_full[h] - b_full[h] for h in range(n_hours)]
                for s in excl:
                    va, vb = sym_a_h.get(s), sym_b_h.get(s)
                    if va or vb:
                        for h in range(n_hours):
                            diff_h[h] -= (va[h] if va else 0) - (vb[h] if vb else 0)
                delta_e8 = sum(diff_h)
                nw = newey_west_tstat_lag([v / E8 for v in diff_h], lag=NW_LAG_DEFAULT)
                h1_e8, h2_e8 = sum(diff_h[:mid]), sum(diff_h[mid:])
                cell = {
                    "w0_usd": usd_e8(w0_e8, 2), "delta_e_mtm_e8": delta_e8, "delta_e_mtm_usd": usd_e8(delta_e8),
                    "delta_e_mtm_bps_w0": _r(10_000.0 * delta_e8 / w0_e8, 2) if w0_e8 > 0 else 0.0,
                    "delta_vl_e8": vl_a - vl_b, "delta_vl_usd": usd_e8(vl_a - vl_b),
                    "delta_opw_e8": opw_a - opw_b, "delta_opw_usd": usd_e8(opw_a - opw_b),
                    "taker_fee_saved_usd": usd_e8(tf_b - tf_a), "t_nw6": nw["t_nw6"], "p_two_sided": nw["p_two_sided"],
                    "passes_t_crit": abs(nw["t_nw6"]) >= T_CRIT_V4, "h1_usd": usd_e8(h1_e8), "h2_usd": usd_e8(h2_e8),
                    "h1_h2_same_sign": _sign_int(h1_e8) == _sign_int(h2_e8), "epistemic_tag": "[INFERENCE]",
                }
                cell.update(_loso_metrics(delta_e8, {s: v for s, v in sym_tot.items() if s not in excl}))
                sc_out[slc_lbl] = cell
            grid[fam_lbl][sc_lbl] = sc_out
    return {"treatment": var_a, "control": var_b, "by_family_scale_slice": grid}


def _build_epistemic_verdict(
    ctx: dict[str, Any], volcap_audit: dict[str, Any], sim_out: dict[str, Any], uptime_h: float,
    parity: dict[str, Any], opt1_duels: dict[str, Any], hwm_duels: dict[str, Any],
    sd_audit: dict[str, Any], hyb_duels: dict[str, Any],
) -> dict[str, Any]:
    max_t, max_lbl, any_pass = 0.0, "", False
    for dname, entry in hyb_duels.items():
        for fam, scs in entry["by_family_scale_slice"].items():
            for sc, slcs in scs.items():
                for slc, cell in slcs.items():
                    at = abs(float(cell["t_nw6"]))
                    if at > max_t or not max_lbl:
                        max_t, max_lbl = at, f"{dname}|{fam}|{sc}|{slc}"
                    any_pass = any_pass or bool(cell["passes_t_crit"])
    all_cons = (int(sim_out.get("global_max_abs_drift_e8", 1)) == 0
                and all(c["conservation_exact_zero"] for d in (*opt1_duels.values(), *hwm_duels.values())
                        for s in d["by_family_scale"].values() for c in s.values()))
    inv = sim_out.get("invariants_summary") or {}
    all_inv = (all_cons and bool(inv.get("all_drift_zero"))
               and int(inv.get("hwm_opw_decap_deposits_below_w0_total", 1)) == 0
               and int(inv.get("hwm_mtm_decap_deposits_below_w0_total", 1)) == 0
               and int(inv.get("hwm_mtm_decap_deposits_below_mtm_w0_total", 1)) == 0)
    meets_432 = uptime_h >= OFFICIAL_CUT_HOURS
    stage = str((ctx.get("meta") or {}).get("stage_label") or ("STAGE2_BLIND_OOS_432H" if meets_432 else STAGE_LABEL_DEFAULT))
    rp_sm = opt1_duels["REF_PURE__OPT1_STATIC_vs_FLAT"]["by_family_scale"]["ALL"]["Small"]
    rp_lg = opt1_duels["REF_PURE__OPT1_STATIC_vs_FLAT"]["by_family_scale"]["ALL"]["Large"]
    v2_al = opt1_duels["V2_NOCYCLE__OPT1_STATIC_vs_FLAT"]["by_family_scale"]["ALL"]["All"]
    mtm_rp = hwm_duels["REF_PURE__OPT1_STATIC_MTM_vs_OPW"]["by_family_scale"]["ALL"]["All"]
    mtm_v2 = hwm_duels["V2_NOCYCLE__OPT1_STATIC_MTM_vs_OPW"]["by_family_scale"]["ALL"]["All"]
    hyb_ref = hyb_duels["HYB_NOL2_vs_REF_PURE"]["by_family_scale_slice"]["ALL"]["All"]["Full"]
    v2_hyb = hyb_duels["V2_NOCYCLE_vs_HYB_NOL2"]["by_family_scale_slice"]["ALL"]["All"]["Full"]
    v2_ref = hyb_duels["V2_NOCYCLE_vs_REF_PURE"]["by_family_scale_slice"]["ALL"]["All"]["Full"]
    emp_vc = (volcap_audit or {}).get("empirical_v2_volcap_audit") or {}
    flt_sm = ((volcap_audit or {}).get("ref_volcap_filter") or {}).get("summary") or {}
    gate_tag = f"OOS_{OFFICIAL_CUT_HOURS:.0f}H_GATE_REACHED" if meets_432 else f"EXPLORATORY_NO_PROMOTION_UNTIL_{OFFICIAL_CUT_HOURS:.0f}H"
    verdicts = {
        "conservation_law": f"EXACT_ZERO_DRIFT={all_cons}; global_drift={int(sim_out.get('global_max_abs_drift_e8', 0))} E8; parity_baseline={parity['all_exact_zero_diff']} (max_diff={parity['max_abs_diff_e8']} E8).",
        "opt1_vs_flat": f"RefPure OPT1_STATIC vs FLAT: Small dVL={rp_sm['delta_vl_usd']:+.2f} dOpW={rp_sm['delta_opw_usd']:+.2f} dTPS={rp_sm['delta_tps_buffer']:+.2f}; Large dVL={rp_lg['delta_vl_usd']:+.2f} dProxy={rp_lg['delta_proxy_e_mtm_usd']:+.2f}; V2NoCycle All dVL={v2_al['delta_vl_usd']:+.2f} (dMTM=0 exact).",
        "hwm_mtm_vs_hwm_opw": f"RefPure MTM vs OpW: dVL={mtm_rp['delta_vl_usd']:+.2f}, mtm_skips={mtm_rp['mtm_skipped_mtm_cnt']} (${mtm_rp['mtm_skipped_mtm_usd']:.2f}), opw_below_mtm={mtm_rp['opw_deposits_below_mtm_w0']}, mtm_decap={mtm_rp['mtm_decap_below_mtm_w0']}; V2NoCycle: mtm_skips={mtm_v2['mtm_skipped_mtm_cnt']}, opw_below_mtm={mtm_v2['opw_deposits_below_mtm_w0']}.",
        "static_vs_dynamic": f"Band crossings across all bases/locks={len(sd_audit['portfolios_with_band_crossings'])}; RefPure HWM_OPW dVL={sd_audit['summary_by_base_lock']['REF_PURE__HWM_OPW']['delta_vl_all_usd']:+.2f}; V2NoCycle HWM_OPW dVL={sd_audit['summary_by_base_lock']['V2_NOCYCLE__HWM_OPW']['delta_vl_all_usd']:+.2f}.",
        "hyb_base_volcap_vs_v2_ref": f"Empirical VolCap vetoes M3={emp_vc.get('m3_volcap_vetoes', 0)}/M5={emp_vc.get('m5_volcap_vetoes', 0)}/M4={emp_vc.get('m4_volcap_vetoes', 0)}, Ref blocked={flt_sm.get('blocked_trades_cnt', 0)}; HYB_NOL2-REF_PURE={hyb_ref['delta_e_mtm_usd']:+.2f} (t={hyb_ref['t_nw6']:+.2f}); V2-HYB={v2_hyb['delta_e_mtm_usd']:+.2f} (t={v2_hyb['t_nw6']:+.2f}); V2-REF={v2_ref['delta_e_mtm_usd']:+.2f} (t={v2_ref['t_nw6']:+.2f}).",
        "pre_432h_recommendation": f"{gate_tag} ({OFFICIAL_CUT_CLT}, host={PROD_HOST_NO_TOUCH}, k={K_BUDGET_SPENT}, M_cum={M_CUM_LIVE}, t_crit={T_CRIT_V4}, uptime={uptime_h:.2f}h): keep OPT1_STATIC + HWM_MTM & HYB_VOLCAP candidates in blind OOS watchlist until >=432h.",
    }
    return {
        "stage_label": stage, "k_budget_spent": K_BUDGET_SPENT, "m_cum_live": M_CUM_LIVE, "t_crit": T_CRIT_V4,
        "promotion_forbidden_lt_432h": not meets_432, "runtime_meets_432h_gate": meets_432,
        "any_diff_passes_t_crit": any_pass, "max_abs_t_nw6": _r(max_t, 4), "max_abs_t_nw6_label": max_lbl,
        "all_conservation_exact_zero": all_cons, "all_invariants_pass": all_inv,
        "parity_d7676cf_exact_zero": bool(parity["all_exact_zero_diff"]), "verdicts": verdicts,
    }


def run_opt1_stats(
    ctx: dict[str, Any], volcap_audit: dict[str, Any], sim_out: dict[str, Any],
    baseline_json_path: Path | None = None,
) -> dict[str, Any]:
    """Run parity audit, Option 1 vs Flat duels, HWM_MTM vs HWM_OpW, Static/Dynamic & HybVolCap stats."""
    in_mem = sim_out.get("_in_memory") or {}
    n_hours = int(in_mem.get("n_hours") or 90)
    uptime_h = _resolve_uptime_h(ctx, sim_out, n_hours)
    by_port, by_fs = sim_out.get("by_portfolio") or {}, sim_out.get("by_family_scale") or {}
    hourly_cache = {k: hourly_returns_from_curve(v, n_hours) for k, v in (in_mem.get("mtm_curves_e8") or {}).items()}
    sym_hourly = in_mem.get("symbol_hourly_e8") or {}
    parity = _check_parity_vs_baseline(by_port, baseline_json_path)
    opt1_duels = _build_opt1_vs_flat_duels(by_fs)
    hwm_duels = _build_hwm_mtm_vs_opw_duels(by_fs)
    sd_audit = _build_static_vs_dynamic_audit(by_port)
    hyb_duels = {n: _eval_duel_grid(by_port, hourly_cache, sym_hourly, n_hours, ta, va, tb, vb) for n, ta, va, tb, vb in HYBRID_VOLCAP_DUEL_SPECS}
    verdict = _build_epistemic_verdict(ctx, volcap_audit, sim_out, uptime_h, parity, opt1_duels, hwm_duels, sd_audit, hyb_duels)
    return {
        "meta": {"n_hours": n_hours, "uptime_h": _r(uptime_h, 4), "nw_lag": NW_LAG_DEFAULT, "t_crit": T_CRIT_V4,
                 "m_cum_live": M_CUM_LIVE, "k_budget_spent": K_BUDGET_SPENT, "official_cut_clt": OFFICIAL_CUT_CLT,
                 "official_cut_hours": OFFICIAL_CUT_HOURS, "prod_host_no_touch": PROD_HOST_NO_TOUCH, "thin_symbols": sorted(THIN_SYMBOLS)},
        "parity_vs_vault15_simple": parity, "opt1_vs_flat_duels": opt1_duels,
        "hwm_mtm_vs_hwm_opw_duels": hwm_duels, "static_vs_dynamic_audit": sd_audit,
        "hybrid_volcap_duels": hyb_duels, "epistemic_verdict": verdict,
    }
