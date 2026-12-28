"""Empirical VolCap 120 bps & AntiStub Audit + Counterfactual Filter for Lab V4.4."""

from __future__ import annotations

import bisect
from collections import defaultdict
import json
import math
from pathlib import Path
from typing import Any

from lab_v44_vault15_simple.mod_stream_ledger import read_jsonl_safe

from . import (
    ARM_FAMILY, ARM_VAULT_DIR, FAMILIES, FAMILY_REF_V2, REAL_TIERS,
    REF_ARMS, TARGET_ARMS, THIN_SYMBOLS, V2_ARMS, VOLCAP_SIGMA_60S_MAX_BPS, usd_e8,
)

_REAL_TIERS_SET: frozenset[str] = frozenset(REAL_TIERS)
_FAMILY_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (("M3", ("M3",)), ("M5", ("M5",)), ("M4", ("M4",)), ("ALL", FAMILIES))
_SLICES: tuple[tuple[str, frozenset[str]], ...] = (("Full", frozenset()), ("Ex-STRK", frozenset({"STRKUSDT"})), ("Ex-THIN", THIN_SYMBOLS))
_BAR_WINDOW_NS = 90_000_000_000
_METHODOLOGICAL_BOUNDS: dict[str, Any] = {
    "epistemic_tag": "[COUNTERFACTUAL_VOLCAP_FILTER]",
    "scope": "Static first-order entry suppression of Ref closed trades with non-finite or > 120 bps sigma_60s_bps.",
    "not_live_l2_fifo": True,
    "static_first_order_entry_suppression_only": True,
    "omits_secondary_freed_slot_entries": True,
    "omits_queue_priority_changes": True,
    "omits_unobserved_slot_saturated_spikes": (
        "Cannot observe trades Ref never entered during slot-saturated spikes "
        "(e.g. PENDLEUSDT pulse 2039 where M4FortressV3 logged VolCap vetoes while M4Ref had no fill)."
    ),
    "open_eof_crosscheck_limitation": "Open EOF positions lack entry-tick sigma_60s_bps and are cross-checked via market_1m.",
    "promotion_guard": "Diagnostic counterfactual only; requires live A/B paper validation before promotion.",
}


def _r(val: float, digits: int = 4) -> float:
    return round(val, digits) if math.isfinite(val) else 0.0


def _ffloat(val: Any, default: float = 0.0) -> float:
    if val is None or isinstance(val, bool):
        return default
    try:
        out = float(val)
    except (TypeError, ValueError):
        return default
    return out if math.isfinite(out) else default


def _is_volcap_blocked(raw_sig: Any) -> tuple[bool, float]:
    """Exact match to Rust src/application/ablation_policy_ops.rs:222."""
    if raw_sig is None or isinstance(raw_sig, bool):
        return False, 0.0
    try:
        sig = float(raw_sig)
    except (TypeError, ValueError):
        return True, 0.0
    return (True, 0.0) if not math.isfinite(sig) else (sig > VOLCAP_SIGMA_60S_MAX_BPS, sig)


def _load_market_1m_sigma(vdir: Path) -> tuple[dict[str, Any], dict[str, tuple[list[int], list[float], list[int]]]]:
    """Read market_1m.jsonl directly to extract >120 bps bars and per-symbol lookup."""
    rows, _, _ = read_jsonl_safe(vdir / "market_1m.jsonl")
    ts_m: dict[str, list[int]] = defaultdict(list)
    sg_m: dict[str, list[float]] = defaultdict(list)
    ps_m: dict[str, list[int]] = defaultdict(list)
    hi_bars: list[dict[str, Any]] = []
    sym_cnt: dict[str, int] = defaultdict(int)
    sym_max: dict[str, float] = {}
    for row in rows:
        ps, ts = int(row.get("pulse_seq") or 0), int(row.get("ts_ns") or 0)
        for s in row.get("symbols", ()):
            sym = str(s.get("symbol") or "")
            if not sym:
                continue
            blk, sig = _is_volcap_blocked(s.get("sigma_60s_bps"))
            ts_m[sym].append(ts)
            sg_m[sym].append(sig)
            ps_m[sym].append(ps)
            if blk:
                hi_bars.append({"pulse_seq": ps, "ts_ns": ts, "symbol": sym, "sigma_60s_bps": _r(sig, 4)})
                sym_cnt[sym] += 1
                sym_max[sym] = max(sym_max.get(sym, 0.0), sig)
    lookup = {sym: (ts_m[sym], sg_m[sym], ps_m[sym]) for sym in ts_m}
    by_sym = {s: {"count": sym_cnt[s], "max_sigma_60s_bps": _r(sym_max[s], 4)} for s in sorted(sym_cnt)}
    hi_bars.sort(key=lambda b: (b["pulse_seq"], b["symbol"]))
    return {"count": len(hi_bars), "by_symbol": by_sym, "bars": hi_bars}, lookup


def _lookup_bar_sigma(bar_lookup: dict[str, tuple[list[int], list[float], list[int]]], sym: str, ts_ns: int) -> tuple[float, int | None]:
    entry = bar_lookup.get(sym)
    if not entry or ts_ns <= 0:
        return 0.0, None
    ts_l, sg_l, ps_l = entry
    idx = bisect.bisect_left(ts_l, ts_ns)
    if idx < len(ts_l) and (ts_l[idx] - ts_ns) <= _BAR_WINDOW_NS:
        return sg_l[idx], ps_l[idx]
    if idx > 0 and (ts_ns - ts_l[idx - 1]) <= _BAR_WINDOW_NS:
        return sg_l[idx - 1], ps_l[idx - 1]
    return 0.0, None


def _trade_bar_sigma(bar_lookup: dict[str, tuple[list[int], list[float], list[int]]], sym: str, tr: dict[str, Any]) -> tuple[float, int | None]:
    sig_ts, fill_ts = int(tr.get("signal_ts_ns") or 0), int(tr.get("first_fill_ts_ns") or 0)
    s1, p1 = _lookup_bar_sigma(bar_lookup, sym, sig_ts)
    if fill_ts > 0 and fill_ts != sig_ts:
        s2, p2 = _lookup_bar_sigma(bar_lookup, sym, fill_ts)
        if s2 > s1 or (p1 is None and p2 is not None):
            return s2, p2
    return s1, p1


def _scan_arm_events(
    vdir: Path,
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, int], dict[tuple[str, str, int], list[tuple[int, int]]]]:
    """Collect shield_veto_signal (V2) and funding_settlement (Ref) events from events.jsonl."""
    vc_evts: dict[str, list[dict[str, Any]]] = {a: [] for a in TARGET_ARMS}
    ss_cnts: dict[str, int] = {a: 0 for a in TARGET_ARMS}
    fund_raw: dict[tuple[str, str, int], list[tuple[int, int]]] = defaultdict(list)
    for arm in TARGET_ARMS:
        events, _, _ = read_jsonl_safe(vdir / ARM_VAULT_DIR[arm] / "events.jsonl")
        is_v2, is_ref = arm in V2_ARMS, arm in REF_ARMS
        for ev in events:
            et, tier = ev.get("event_type"), str(ev.get("tier") or "")
            if tier not in _REAL_TIERS_SET:
                continue
            if et == "shield_veto_signal" and is_v2:
                lay = str(ev.get("layer") or "")
                if lay == "vol_cap":
                    vc_evts[arm].append({
                        "ts_ns": int(ev.get("ts_ns") or 0), "tier": tier, "symbol": str(ev.get("symbol") or ""),
                        "side": str(ev.get("side") or ""), "sigma_60s_bps": _r(_ffloat(ev.get("sigma_60s_bps")), 4),
                        "spread_bps": _r(_ffloat(ev.get("spread_bps")), 4), "mid_e8": int(ev.get("mid_e8") or 0),
                    })
                elif lay == "storm_shield":
                    ss_cnts[arm] += 1
            elif et == "funding_settlement" and is_ref:
                tid = int(ev.get("trade_id") or 0)
                fund_raw[(arm, tier, tid)].append((int(ev.get("ts_ns") or 0), int(ev.get("funding_cost_e8") or 0)))
    for arm in TARGET_ARMS:
        vc_evts[arm].sort(key=lambda e: (e["ts_ns"], e["tier"], e["symbol"]))
    return vc_evts, ss_cnts, {k: sorted(v) for k, v in fund_raw.items()}


def _agg_filter_bucket(rows: list[dict[str, Any]], extra_cnt: int, open_eof_cnt: int) -> dict[str, Any]:
    orig_e8 = sum(int(r["orig_net_e8"]) for r in rows)
    d_nol2_e8 = sum(int(r["delta_nol2_e8"]) for r in rows)
    d_l2a_e8 = sum(int(r["delta_l2a_e8"]) for r in rows)
    return {
        "blocked_trades_cnt": len(rows), "blocked_wins_cnt": sum(1 for r in rows if int(r["orig_net_e8"]) > 0),
        "blocked_losses_cnt": sum(1 for r in rows if int(r["orig_net_e8"]) <= 0),
        "blocked_l2a_cnt": sum(1 for r in rows if r["in_ref_l2a"]), "blocked_l2b_cnt": sum(1 for r in rows if r["in_ref_l2b"]),
        "blocked_strk_cnt": sum(1 for r in rows if r["is_strk"]), "blocked_thin_cnt": sum(1 for r in rows if r["is_thin"]),
        "blocked_open_eof_cnt": open_eof_cnt,
        "blocked_orig_net_e8": orig_e8, "blocked_orig_net_usd": usd_e8(orig_e8),
        "delta_mtm_volcap_nol2_e8": d_nol2_e8, "delta_mtm_volcap_nol2_usd": usd_e8(d_nol2_e8),
        "delta_mtm_volcap_l2a_e8": d_l2a_e8, "delta_mtm_volcap_l2a_usd": usd_e8(d_l2a_e8),
        "bar_crosscheck_extra_trades_cnt": extra_cnt,
    }


def _build_antistub_empirical(ctx: dict[str, Any]) -> dict[str, Any]:
    """Empirical PruneAntiStub (Hyper1200 in V2 vs Base 15% avg_win in Ref) breakdown."""
    portfolios = ctx.get("portfolios") or {}
    by_fs: dict[str, dict[str, dict[str, Any]]] = {}
    for fam_lbl, fam_list in _FAMILY_GROUPS:
        by_fs[fam_lbl] = {}
        for slc_lbl, excl in _SLICES:
            rc = rn = vc = vn = 0
            for fam in fam_list:
                ref_arm, v2_arm = FAMILY_REF_V2[fam]
                for tier in REAL_TIERS:
                    for tr in (portfolios.get((ref_arm, tier)) or {}).get("trades") or ():
                        if tr.get("exit_reason") == "PruneAntiStub" and str(tr.get("symbol") or "") not in excl:
                            rc, rn = rc + 1, rn + int(tr.get("net_e8") or 0)
                    for tr in (portfolios.get((v2_arm, tier)) or {}).get("trades") or ():
                        if tr.get("exit_reason") == "PruneAntiStub" and str(tr.get("symbol") or "") not in excl:
                            vc, vn = vc + 1, vn + int(tr.get("net_e8") or 0)
            de8 = vn - rn
            by_fs[fam_lbl][slc_lbl] = {
                "ref_antistub_cnt": rc, "ref_antistub_net_e8": rn, "ref_antistub_net_usd": usd_e8(rn),
                "v2_antistub_cnt": vc, "v2_antistub_net_e8": vn, "v2_antistub_net_usd": usd_e8(vn),
                "delta_cnt": vc - rc, "delta_v2_minus_ref_e8": de8, "delta_v2_minus_ref_usd": usd_e8(de8),
            }
    return {"epistemic_tag": "[EMPIRICAL_REAL_90H]", "by_family_slice": by_fs}


def build_hybrid_volcap_audit(ctx: dict[str, Any], vault_dir: Path) -> dict[str, Any]:
    """Audit VolCap 120 bps across M3/M5/M4, build counterfactual filter & AntiStub stats."""
    vdir = Path(vault_dir)
    latest_state = json.loads((vdir / "latest_state.json").read_text(encoding="utf-8"))
    snaps = {(str(s["arm"]), str(s["tier"])): s for s in latest_state.get("snapshots", ())}
    portfolios = ctx.get("portfolios") or {}
    vc_evts, ss_cnts, fund_by_pt = _scan_arm_events(vdir)
    hi_bars, bar_lookup = _load_market_1m_sigma(vdir)

    by_arm: dict[str, dict[str, Any]] = {}
    for arm in TARGET_ARMS:
        vc_tot = ss_tot = dd_tot = tr_tot = over_tot = 0
        max_sig_arm, by_tier = 0.0, {}
        for tier in REAL_TIERS:
            vb = (snaps.get((arm, tier)) or {}).get("veto_breakdown") or {}
            vc, ss, dd = int(vb.get("vol_cap") or 0), int(vb.get("storm_shield") or 0), int(vb.get("dir_drift") or 0)
            trs = (portfolios.get((arm, tier)) or {}).get("trades") or ()
            t_over, t_max = 0, 0.0
            for tr in trs:
                blk, sig = _is_volcap_blocked(tr.get("sigma_60s_bps"))
                t_over, t_max = t_over + int(blk), max(t_max, sig)
            vc_tot, ss_tot, dd_tot = vc_tot + vc, ss_tot + ss, dd_tot + dd
            tr_tot, over_tot, max_sig_arm = tr_tot + len(trs), over_tot + t_over, max(max_sig_arm, t_max)
            by_tier[tier] = {
                "vol_cap": vc, "storm_shield": ss, "dir_drift": dd, "trades_cnt": len(trs),
                "trades_over_120_cnt": t_over, "max_trade_sigma_60s_bps": _r(t_max, 4),
            }
        by_arm[arm] = {
            "arm": arm, "family": ARM_FAMILY[arm], "is_v2": arm in V2_ARMS, "vol_cap_vetoes": vc_tot,
            "storm_shield_vetoes": ss_tot, "dir_drift_vetoes": dd_tot, "shield_veto_events_volcap_cnt": len(vc_evts[arm]),
            "shield_veto_events_storm_shield_cnt": ss_cnts[arm], "shield_veto_events_volcap": vc_evts[arm],
            "trades_cnt": tr_tot, "trades_over_120_cnt": over_tot, "max_trade_sigma_60s_bps": _r(max_sig_arm, 4),
            "rust_volcap_enforced": (over_tot == 0) if arm in V2_ARMS else None, "by_tier": by_tier,
        }

    rev = ctx.get("reverted_legs") or {}
    rev_l2a = {(str(lg["arm"]), str(lg["tier"]), int(lg["trade_id"])): lg for lg in rev.get("ref_l2a", ())}
    rev_l2b = {(str(lg["arm"]), str(lg["tier"]), int(lg["trade_id"])): lg for lg in rev.get("ref_l2b", ())}
    blocked_all, by_portfolio = [], {}
    fam_rows: dict[str, list[dict[str, Any]]] = {f: [] for f in FAMILIES}
    fam_extra, fam_open_eof = {f: 0 for f in FAMILIES}, {f: 0 for f in FAMILIES}
    filtered_tids_by_port: dict[tuple[str, str], frozenset[int]] = {}

    for arm in REF_ARMS:
        fam = ARM_FAMILY[arm]
        for tier in REAL_TIERS:
            pf = portfolios.get((arm, tier)) or {}
            p_rows, p_tids, p_extra, p_open = [], set(), 0, 0
            for tr in pf.get("trades") or ():
                sym = str(tr.get("symbol") or "")
                blk, sig = _is_volcap_blocked(tr.get("sigma_60s_bps"))
                bar_sig, bar_pseq = _trade_bar_sigma(bar_lookup, sym, tr)
                if not blk:
                    p_extra += int(bar_sig > VOLCAP_SIGMA_60S_MAX_BPS)
                    continue
                tid, orig_net = int(tr.get("trade_id") or 0), int(tr.get("net_e8") or 0)
                p_tids.add(tid)
                lg_a, lg_b = rev_l2a.get((arm, tier, tid)), rev_l2b.get((arm, tier, tid))
                in_a, in_b = lg_a is not None, lg_b is not None
                d_nol2 = -int(lg_b["cf_net_e8"]) if in_b else (-int(lg_a["cf_net_e8"]) if in_a else -orig_net)
                d_l2a = -int(lg_b["cf_net_e8"]) if in_b else -orig_net
                rec = {
                    "arm": arm, "tier": tier, "family": fam, "trade_id": tid, "symbol": sym,
                    "side": str(tr.get("side") or ""), "exit_reason": str(tr.get("exit_reason") or ""),
                    "signal_ts_ns": int(tr.get("signal_ts_ns") or 0), "first_fill_ts_ns": int(tr.get("first_fill_ts_ns") or 0),
                    "close_ts_ns": int(tr.get("close_ts_ns") or 0), "sigma_60s_bps": _r(sig, 4),
                    "bar_sigma_60s_bps": _r(bar_sig, 4), "bar_pulse_seq": bar_pseq, "is_strk": sym == "STRKUSDT",
                    "is_thin": sym in THIN_SYMBOLS, "in_ref_l2a": in_a, "in_ref_l2b": in_b,
                    "funding_events_cnt": len(fund_by_pt.get((arm, tier, tid), ())),
                    "orig_net_e8": orig_net, "orig_net_usd": usd_e8(orig_net), "delta_nol2_e8": d_nol2,
                    "delta_nol2_usd": usd_e8(d_nol2), "delta_l2a_e8": d_l2a, "delta_l2a_usd": usd_e8(d_l2a),
                }
                p_rows.append(rec)
                fam_rows[fam].append(rec)
                blocked_all.append(rec)
            for op in pf.get("open_positions") or ():
                op_sig, _ = _lookup_bar_sigma(bar_lookup, str(op.get("symbol") or ""), int(op.get("entry_ts_ns") or 0))
                p_open += int(op_sig > VOLCAP_SIGMA_60S_MAX_BPS)
            filtered_tids_by_port[(arm, tier)] = frozenset(p_tids)
            fam_extra[fam], fam_open_eof[fam] = fam_extra[fam] + p_extra, fam_open_eof[fam] + p_open
            by_portfolio[f"{arm}|{tier}"] = {"arm": arm, "tier": tier, "family": fam, **_agg_filter_bucket(p_rows, p_extra, p_open)}

    blocked_all.sort(key=lambda r: (r["close_ts_ns"], r["arm"], r["tier"], r["trade_id"]))
    by_family = {f: {"family": f, **_agg_filter_bucket(fam_rows[f], fam_extra[f], fam_open_eof[f])} for f in FAMILIES}
    summary = _agg_filter_bucket(blocked_all, sum(fam_extra.values()), sum(fam_open_eof.values()))
    empirical_v2 = {
        "by_arm": by_arm,
        "m3_volcap_vetoes": by_arm["M3CycleV2"]["vol_cap_vetoes"],
        "m5_volcap_vetoes": by_arm["M5HeavyCycleV2"]["vol_cap_vetoes"],
        "m4_volcap_vetoes": by_arm["M4FortressV3"]["vol_cap_vetoes"],
        "m3_hyb_coincides_with_ref": by_family["M3"]["blocked_trades_cnt"] == 0 and by_family["M3"]["blocked_open_eof_cnt"] == 0,
        "m5_hyb_coincides_with_ref": by_family["M5"]["blocked_trades_cnt"] == 0 and by_family["M5"]["blocked_open_eof_cnt"] == 0,
    }
    return {
        "epistemic_tag": "[COUNTERFACTUAL_VOLCAP_FILTER]", "volcap_threshold_bps": VOLCAP_SIGMA_60S_MAX_BPS,
        "methodological_bounds": dict(_METHODOLOGICAL_BOUNDS), "empirical_v2_volcap_audit": empirical_v2,
        "market_1m_high_sigma_bars": hi_bars,
        "ref_volcap_filter": {"summary": summary, "by_family": by_family, "by_portfolio": by_portfolio, "blocked_trades": blocked_all},
        "antistub_hyper1200_vs_base_empirical": _build_antistub_empirical(ctx),
        "_in_memory": {"filtered_trade_ids_by_port": filtered_tids_by_port, "funding_events_by_port_tid": fund_by_pt},
    }


def _get_duel_cell(duels: dict[str, Any], duel_key: str, fam: str, slc: str) -> tuple[dict[str, Any], bool]:
    cell = (((duels.get(duel_key) or {}).get("by_family_scale_slice") or {}).get(fam) or {}).get("All", {}).get(slc)
    return (cell, True) if (isinstance(cell, dict) and "delta_e_mtm_e8" in cell) else ({}, False)


def build_v2_vs_ref_decomposition(volcap_audit: dict[str, Any], stats_out: dict[str, Any]) -> dict[str, Any]:
    """Decompose V2_NoCycle - Ref_Pure into VolCap 120 direct vs Hyper1200/A2.4/slot-phase residual."""
    duels = stats_out.get("hybrid_volcap_duels") or {}
    as_fs = (volcap_audit.get("antistub_hyper1200_vs_base_empirical") or {}).get("by_family_slice") or {}
    by_arm = (volcap_audit.get("empirical_v2_volcap_audit") or {}).get("by_arm") or {}
    by_fs: dict[str, dict[str, dict[str, Any]]] = {}
    all_exact = True
    for fam_lbl, fam_list in _FAMILY_GROUPS:
        a24_v = sum(int((by_arm.get(FAMILY_REF_V2[f][1]) or {}).get("storm_shield_vetoes") or 0) for f in fam_list)
        vc_v = sum(int((by_arm.get(FAMILY_REF_V2[f][1]) or {}).get("vol_cap_vetoes") or 0) for f in fam_list)
        by_fs[fam_lbl] = {}
        for slc_lbl, _ in _SLICES:
            c_tot, ok_t = _get_duel_cell(duels, "V2_NOCYCLE_vs_REF_PURE", fam_lbl, slc_lbl)
            c_vc, ok_v = _get_duel_cell(duels, "HYB_NOL2_vs_REF_PURE", fam_lbl, slc_lbl)
            c_res, ok_r = _get_duel_cell(duels, "V2_NOCYCLE_vs_HYB_NOL2", fam_lbl, slc_lbl)
            tot_e8, vc_e8, res_e8 = int(c_tot.get("delta_e_mtm_e8") or 0), int(c_vc.get("delta_e_mtm_e8") or 0), int(c_res.get("delta_e_mtm_e8") or 0)
            diff_e8 = tot_e8 - (vc_e8 + res_e8)
            cell_ok = ok_t and ok_v and ok_r and (diff_e8 == 0)
            all_exact = all_exact and cell_ok
            as_e8 = int(((as_fs.get(fam_lbl) or {}).get(slc_lbl) or {}).get("delta_v2_minus_ref_e8") or 0)
            sp_e8 = res_e8 - as_e8
            by_fs[fam_lbl][slc_lbl] = {
                "total_v2_minus_ref_pure_e8": tot_e8, "total_v2_minus_ref_pure_usd": usd_e8(tot_e8),
                "total_t_nw6": _r(_ffloat(c_tot.get("t_nw6")), 4), "volcap120_direct_e8": vc_e8,
                "volcap120_direct_usd": usd_e8(vc_e8), "volcap120_t_nw6": _r(_ffloat(c_vc.get("t_nw6")), 4),
                "residual_hyper1200_a24_path_e8": res_e8, "residual_hyper1200_a24_path_usd": usd_e8(res_e8),
                "residual_t_nw6": _r(_ffloat(c_res.get("t_nw6")), 4), "antistub_hyper1200_direct_e8": as_e8,
                "antistub_hyper1200_direct_usd": usd_e8(as_e8), "a24_storm_shield_vetoes": a24_v,
                "volcap120_empirical_vetoes": vc_v, "slot_phase_path_residual_e8": sp_e8,
                "slot_phase_path_residual_usd": usd_e8(sp_e8), "identity_diff_e8": diff_e8, "identity_exact": cell_ok,
            }
    return {"epistemic_tag": "[COUNTERFACTUAL_VOLCAP_FILTER]", "by_family_slice": by_fs, "accounting_identity_exact": all_exact}
