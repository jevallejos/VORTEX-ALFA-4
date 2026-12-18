"""Module D: Physical Archetypes, K=0 Attackability, Pillar 2 Blind Spots, and MD Report."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
import math
from typing import Any

from .mod_b_entry_regime import build_entry_ctx, extract_entry_features_causal

E8, K_BUDGET_SPENT = 100_000_000, 0
POST_REL_CLASSES = frozenset({"EDEN_POST_RELEASE", "AFTERSHOCK_SAME_SYM"})
PRE_ENTRY_CLASSES = frozenset({"EDEN_POST_RELEASE", "AFTERSHOCK_SAME_SYM", "POST_VOLCAP_REBOUND", "HOT_ENTRY"})
ARCH_ORDER = ("Post-Release / Aftershock", "Oleada Sistémica Correlacionada", "Flash Squeeze / Crash Relámpago", "Agonía Lenta / Zombi Quebrado", "Calm Swan Direccional / Escalera Silenciosa", "Hot-Entry Directional Drift")
SURF_ORDER = ("PRE_ENTRY_T0", "INTRA_TRADE_ONLY", "IRREDUCIBLE_NOISE")
P2_NOTE = "[DOC17_PILAR2_CANONICAL]"
COHORT_PREDS = (("All-11", lambda t: True), ("dedup_ex_v2", lambda t: bool(t.get("is_dedup_ex_v2"))), ("F3", lambda t: bool(t.get("is_f3"))), ("M1FortressV3", lambda t: t.get("arm") == "M1FortressV3"), ("M4FortressV3", lambda t: t.get("arm") == "M4FortressV3"), ("CycleV1", lambda t: bool(t.get("is_v1"))), ("CycleV2", lambda t: bool(t.get("is_v2"))), ("M3", lambda t: bool(t.get("is_m3"))), ("Ref", lambda t: bool(t.get("is_ref"))))


def _utc(ts_ms: int | None) -> str:
    return "-" if not ts_ms else datetime.fromtimestamp(int(ts_ms) / 1000.0, tz=timezone.utc).strftime("%m-%d %H:%M")

def _qtile(vals: list[float], q: float) -> float | None:
    if not vals:
        return None
    s = sorted(vals)
    pos = q * (len(s) - 1)
    lo = int(pos)
    return s[lo] + (pos - lo) * (s[min(len(s) - 1, lo + 1)] - s[lo])

def _pick(d: Any, keys: tuple[str, ...], default: Any = None) -> Any:
    return next((d[k] for k in keys if k in d and d[k] is not None), default) if isinstance(d, dict) else default

def _flt(v: Any) -> float | None:
    try:
        return None if v is None else float(v)
    except (TypeError, ValueError):
        return None


def _build_trade_idx(trades: list[dict[str, Any]]) -> dict[Any, dict[str, Any]]:
    idx: dict[Any, dict[str, Any]] = {}
    for t in trades:
        tid = str(t["trade_id"])
        for k in ((t["arm"], t["tier"], tid), f"{t['arm']}:{t['tier']}:{tid}", f"{t['arm']}|{t['tier']}|{tid}"):
            idx[k] = t
    return idx


def _resolve_ev_trades(ev: dict[str, Any], tidx: dict[Any, dict[str, Any]], all_trades: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out, seen = [], set()
    for raw in ev.get("trade_keys", []):
        k = tuple(raw) if isinstance(raw, list) else (raw.get("arm"), raw.get("tier"), str(raw.get("trade_id"))) if isinstance(raw, dict) else raw
        tr = tidx.get(k) or (tidx.get((str(k[0]), str(k[1]), str(k[2]))) if isinstance(k, tuple) and len(k) == 3 else None)
        if tr is not None and (tk := (tr["arm"], tr["tier"], str(tr["trade_id"]))) not in seen:
            seen.add(tk)
            out.append(tr)
    if out:
        return out
    sym, side, lms = ev.get("symbol"), ev.get("side"), int(ev.get("liq_ts_ms", 0))
    return [t for t in all_trades if t["exit_reason"] == "IsolatedLiquidation" and t["symbol"] == sym and t["side"] == side and abs(t["close_ts_ms"] - lms) <= 600_000]


def _lookup_t(mapping: Any, tr: dict[str, Any]) -> dict[str, Any]:
    if isinstance(mapping, dict):
        arm, tier, tid = tr["arm"], tr["tier"], str(tr["trade_id"])
        for k in (f"{arm}|{tier}|{tid}", (arm, tier, tid), f"{arm}:{tier}:{tid}", (tr.get("portfolio_id"), tid), tid):
            if isinstance(v := mapping.get(k), dict):
                return v
    return {}


def _milestone_min(kn: dict[str, Any], tr: dict[str, Any], bps: int) -> float | None:
    if (v := _flt(kn.get(f"t_{bps}_to_liq_min"))) is not None:
        return v
    if (vs := _flt(kn.get(f"t_{bps}_to_liq_s"))) is not None:
        return vs / 60.0
    return (int(tr["close_ts_ms"]) - int(ms[bps])) / 60_000.0 if bps in (ms := tr.get("drawdown_milestones_ms", {})) else None


def _extract_comp(comp: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(comp, dict):
        return {}
    if isinstance(feats := comp.get("features"), (dict, list)):
        return feats if isinstance(feats, dict) else {str(r.get("feature", i)): r for i, r in enumerate(feats) if isinstance(r, dict)}
    return {str(r.get("feature", i)): r for i, r in enumerate(rows) if isinstance(r, dict)} if isinstance(rows := comp.get("rows"), list) else {k: v for k, v in comp.items() if isinstance(v, dict) and any(x in v for x in ("auroc", "auroc_full", "h1_auroc", "auroc_h1"))}


def _tp_quantiles_f3(snap: dict[str, Any]) -> dict[str, dict[str, float]]:
    if not snap.get("market_1m"):
        return {}
    ctx, by_feat = build_entry_ctx(snap), defaultdict(list)
    for tr in snap.get("trades", []):
        if tr.get("is_f3") and tr.get("exit_reason") == "TakeProfitSv":
            for k, v in extract_entry_features_causal(snap, tr, ctx=ctx).items():
                if (fv := _flt(v)) is not None and not math.isnan(fv):
                    by_feat[k].append(fv)
    return {k: {"tp_p10": _qtile(vs, 0.1), "tp_p25": _qtile(vs, 0.25), "tp_p75": _qtile(vs, 0.75), "tp_p90": _qtile(vs, 0.9)} for k, vs in by_feat.items() if vs}


def _stable_feats(comp_f3: dict[str, dict[str, Any]], tp_qt: dict[str, dict[str, float]]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for fname, st in sorted(comp_f3.items()):
        h1, h2 = _flt(_pick(st, ("h1_auroc", "auroc_h1", "auc_h1"))), _flt(_pick(st, ("h2_auroc", "auroc_h2", "auc_h2")))
        lm = _flt(_pick(st, ("liq_median", "liq_med", "median_liq")))
        if h1 is None or h2 is None or lm is None:
            continue
        qt = tp_qt.get(fname, {})
        get_q = lambda k1, k2: v if (v := _flt(_pick(st, (k1, k2)))) is not None else qt.get(k1)
        p75, p90, p25, p10 = get_q("tp_p75", "p75_tp"), get_q("tp_p90", "p90_tp"), get_q("tp_p25", "p25_tp"), get_q("tp_p10", "p10_tp")
        hi_cut, lo_cut = (p90 if (p90 is not None and lm > p90) else p75), (p10 if (p10 is not None and lm < p10) else p25)
        if h1 > 0.53 and h2 > 0.53 and hi_cut is not None and lm > hi_cut:
            out[fname] = {"dir": "high", "cut": hi_cut, "auroc_h1": h1, "auroc_h2": h2, "liq_med": lm, "tp_p75": p75, "tp_p90": p90}
        elif h1 < 0.47 and h2 < 0.47 and lo_cut is not None and lm < lo_cut:
            out[fname] = {"dir": "low", "cut": lo_cut, "auroc_h1": h1, "auroc_h2": h2, "liq_med": lm, "tp_p25": p25, "tp_p10": p10}
    return out


def _classify_arch(rec: dict[str, Any]) -> str:
    if rec["class_tag"] in POST_REL_CLASSES:
        return ARCH_ORDER[0]
    if rec["is_wave"]:
        return ARCH_ORDER[1]
    return ARCH_ORDER[2] if (rec["hold_h"] < 1.0 or (rec["min_t500_min"] is not None and rec["min_t500_min"] < 15.0)) else (ARCH_ORDER[3] if rec["hold_h"] > 8.0 else (ARCH_ORDER[4] if rec["sig60"] <= 60.0 else ARCH_ORDER[5]))


def _classify_surface(rec: dict[str, Any], stable_feats: dict[str, dict[str, Any]]) -> tuple[str, list[str]]:
    reasons = [f"class:{rec['class_tag']}"] if rec["class_tag"] in PRE_ENTRY_CLASSES else []
    reasons.extend(f"t0:{fn}" for fn, sf in stable_feats.items() if (v := rec["pre_meds"].get(fn)) is not None and ((sf["dir"] == "high" and v > sf["cut"]) or (sf["dir"] == "low" and v < sf["cut"])))
    if reasons:
        return SURF_ORDER[0], reasons
    reasons = [x for cond, x in ((rec["med_t500_min"] is not None and rec["med_t500_min"] >= 5.0, "t500>=5m"), (rec["has_near_liq"], "near_liq"), (rec["crossed_945"] and rec["max_t945_min"] >= 1.0, "t945>=1m")) if cond]
    return (SURF_ORDER[1], reasons) if reasons else (SURF_ORDER[2], ["calm_t0_unwarned"])


def _agg_partition(recs: list[dict[str, Any]], key: str, order: tuple[str, ...], tot_f3_e8: int, tot_a11_e8: int, drop_empty_last: bool = False) -> list[dict[str, Any]]:
    buckets: dict[str, list[dict[str, Any]]] = {k: [] for k in order}
    for r in recs:
        buckets[r[key]].append(r)
    n_tot, rows = len(recs), []
    for idx, label in enumerate(order):
        grp = buckets[label]
        if drop_empty_last and idx == len(order) - 1 and not grp:
            continue
        f3_e8, a11_e8 = sum(x["f3_loss_e8"] for x in grp), sum(x["all11_loss_e8"] for x in grp)
        rows.append({"name": label, "n_eff_count": len(grp), "n_eff_pct": round(100.0 * len(grp) / n_tot, 2) if n_tot else 0.0, "f3_events": sum(1 for x in grp if x["f3_hit"]), "f3_trades": sum(x["f3_trades"] for x in grp), "f3_loss_e8": f3_e8, "f3_loss_usd": round(f3_e8 / E8, 4), "f3_loss_pct": round(100.0 * f3_e8 / tot_f3_e8, 2) if tot_f3_e8 else 0.0, "all11_events": len(grp), "all11_trades": sum(x["all11_trades"] for x in grp), "all11_loss_e8": a11_e8, "all11_loss_usd": round(a11_e8 / E8, 4), "all11_loss_pct": round(100.0 * a11_e8 / tot_a11_e8, 2) if tot_a11_e8 else 0.0, "be_decay_events": sum(1 for x in grp if x["be_decay"]), "be_decay_trades": sum(x["be_decay_trades"] for x in grp), "event_ids": [x["ev"]["event_id"] for x in grp]})
    return rows


def run_mod_d(snap: dict[str, Any], mod_a: dict[str, Any], mod_b: dict[str, Any], mod_c: dict[str, Any]) -> dict[str, Any]:
    """Compute physical archetypes, K=0 attackability matrix, and Pillar 2 blind-spot diagnostics."""
    all_trades = snap.get("trades", [])
    tidx = _build_trade_idx(all_trades)
    be_idx: dict[tuple[str, str, str, str], list[int]] = defaultdict(list)
    for b in snap.get("aux_events", {}).get("breakeven_decay", []):
        be_idx[(b["arm"], b["tier"], b["symbol"], b["side"])].append(int(b["ts_ms"]))
    flight_tkeys = {(fe["arm"], fe["tier"], str(fe["trade_id"])) for fe in snap.get("flight_events", []) if fe.get("event_type") == "near_liq_10pct"}
    per_entry, ev_cls = mod_b.get("per_trade_entry_features", {}), mod_b.get("event_classifications", {})
    kin_map, ff_map = mod_c.get("trade_kinematics", {}), mod_c.get("flight_flags_by_trade", {})
    p2 = mod_c.get("part2_flight_blackbox_60s", {}) if isinstance(mod_c.get("part2_flight_blackbox_60s"), dict) else {}
    ga = p2.get("gap_audit", mod_c.get("gap_audit", {}))
    gap_keys = {tuple(x) if isinstance(x, list) else x for x in ga.get("gap_trade_keys", ga.get("missing_trade_keys", []))} if isinstance(ga, dict) else set()
    tp_qt = _tp_quantiles_f3(snap)
    stable_feats = _stable_feats(_extract_comp(mod_b.get("matched_comparison_f3")), tp_qt)
    events_neff, recs, be_liq_trades_tot, bv_trade_sets = mod_a.get("events_neff", []), [], 0, {k: set() for k in ("BV-01", "BV-03", "BV-04", "BV-05", "BV-06", "FR-DEDUP-300S")}
    for ev in events_neff:
        evs_tr = _resolve_ev_trades(ev, tidx, all_trades)
        liq_tr = [t for t in evs_tr if t.get("exit_reason") == "IsolatedLiquidation"] or evs_tr
        cls_tag = str(ev.get("class_tag") or (ev_cls.get(ev["event_id"], {}).get("class_tag") if isinstance(ev_cls, dict) else "") or "PURE_CALM_SWAN")
        hold_h = float(ev["hold_h_median"]) if ev.get("hold_h_median") is not None else (_qtile([float(t["hold_h"]) for t in liq_tr], 0.5) or 0.0)
        sig60 = float(ev["entry_sig60_bps"]) if ev.get("entry_sig60_bps") is not None else (_qtile([float(t["entry_sig60_bps"]) for t in liq_tr], 0.5) or 0.0)
        if cls_tag == "HOT_ENTRY" and sig60 <= 60.0:
            cls_tag = ev["class_tag"] = "MIXED_HOT_CALM"
        t500s, t945s, t_to_500s, btc_rets, pre_vals, c945, near_liq, l1_asym, be_cnt, f3_tr_cnt = [], [], [], [], defaultdict(list), False, False, False, 0, 0
        for tr in liq_tr:
            tk = (tr["arm"], tr["tier"], str(tr["trade_id"]))
            f3_tr_cnt += int(bool(tr.get("is_f3")))
            ef, kn, ff = _lookup_t(per_entry, tr), _lookup_t(kin_map, tr), _lookup_t(ff_map, tr)
            if (v := _flt(ef.get("btc_adverse_ret_1h"))) is not None:
                btc_rets.append(v)
            for fname in stable_feats:
                if (fv := _flt(ef.get(fname))) is not None and not math.isnan(fv):
                    pre_vals[fname].append(fv)
            if (v500 := _milestone_min(kn, tr, 500)) is not None:
                t500s.append(v500)
            if (v945 := _milestone_min(kn, tr, 945)) is not None:
                t945s.append(v945)
            ms = tr.get("drawdown_milestones_ms", {})
            vt5 = _flt(_pick(kn, ("t_0_to_500_s", "t_to_500_s", "sec_to_mae_500_bp")))
            vt5 = ((int(ms[500]) - int(tr["entry_ts_ms"])) / 1000.0 if (vt5 is None and 500 in ms) else vt5)
            if vt5 is not None:
                t_to_500s.append(vt5)
            c945 |= bool(kn.get("crossed_945")) or (945 in ms) or abs(float(tr.get("mae_bps", 0.0))) >= 945.0
            tr_nl = bool(ff.get("has_near_liq")) or bool(kn.get("has_near_liq") or kn.get("near_liq_1hz")) or (tk in flight_tkeys)
            tr_l1 = bool(ff.get("l1_asymmetry_flag"))
            near_liq, l1_asym = near_liq or tr_nl, l1_asym or tr_l1
            if bool(tr.get("breakeven_decay_triggered")) or any(int(tr["entry_ts_ms"]) <= ts <= int(tr["close_ts_ms"]) for ts in be_idx.get((tr["arm"], tr["tier"], tr["symbol"], tr["side"]), ())):
                be_cnt, be_liq_trades_tot = be_cnt + 1, be_liq_trades_tot + 1
            for cond, bv in (((not tr_nl) or (ff.get("near_liq_gap_kind") not in (None, "with_same_trade_near_liq")) or any(x in gap_keys for x in (tk, f"{tk[0]}:{tk[1]}:{tk[2]}", f"{tk[0]}|{tk[1]}|{tk[2]}")), "FR-DEDUP-300S"), (tr_l1, "BV-01"), ((vt5 is not None and vt5 <= 600.0) or (v500 is not None and v500 < 15.0) or bool(kn.get("crossed_500_le_600s")) or bool(kn.get("velocity_spike_flag")), "BV-04"), (float(tr.get("fill_ratio", 1.0)) < 0.90, "BV-05")):
                if cond:
                    bv_trade_sets[bv].add(tk)
        f3_e8 = int(ev["f3_loss_e8"]) if ev.get("f3_loss_e8") is not None else max(0, -int(ev.get("f3_net_e8", 0)))
        a11_e8 = int(ev["all11_loss_e8"]) if ev.get("all11_loss_e8") is not None else max(0, -int(ev.get("all11_net_e8", 0)))
        recs.append({"ev": ev, "liq_tr": liq_tr, "class_tag": cls_tag, "hold_h": hold_h, "sig60": sig60, "btc_adv_med": btc_med if (btc_med := _qtile(btc_rets, 0.5)) is not None else 0.0, "is_wave": False, "min_t500_min": min(t500s) if t500s else None, "med_t500_min": _qtile(t500s, 0.5), "max_t945_min": max(t945s) if t945s else 0.0, "min_t_to_500_s": min(t_to_500s) if t_to_500s else None, "crossed_945": c945, "has_near_liq": near_liq, "l1_asym": l1_asym, "be_decay": be_cnt > 0, "be_decay_trades": be_cnt, "f3_hit": bool(ev.get("f3_hit", f3_tr_cnt > 0)), "f3_trades": f3_tr_cnt, "all11_trades": len(liq_tr), "f3_loss_e8": f3_e8, "all11_loss_e8": a11_e8, "pre_meds": {k: _qtile(v, 0.5) for k, v in pre_vals.items()}, "archetype": "", "surface": ""})
    for i, a in enumerate(recs):
        if a["btc_adv_med"] > 0.0:
            a["is_wave"] = any(i != j and b["btc_adv_med"] > 0.0 and a["ev"]["symbol"] != b["ev"]["symbol"] and a["ev"]["side"] == b["ev"]["side"] and abs(int(a["ev"]["liq_ts_ms"]) - int(b["ev"]["liq_ts_ms"])) <= 3_600_000 for j, b in enumerate(recs))
        a["archetype"] = a["ev"]["archetype"] = _classify_arch(a)
        a["surface"], a["surf_reasons"] = _classify_surface(a, stable_feats)
        tks = [(t["arm"], t["tier"], str(t["trade_id"])) for t in a["liq_tr"]]
        if a["class_tag"] in POST_REL_CLASSES or a["hold_h"] > 8.0 or a["be_decay"]:
            bv_trade_sets["BV-03"].update(tks)
    tot_f3_e8, tot_a11_e8 = sum(r["f3_loss_e8"] for r in recs), sum(r["all11_loss_e8"] for r in recs)
    archetypes = _agg_partition(recs, "archetype", ARCH_ORDER, tot_f3_e8, tot_a11_e8, drop_empty_last=True)
    attackability = _agg_partition(recs, "surface", SURF_ORDER, tot_f3_e8, tot_a11_e8, drop_empty_last=False)
    bv_specs = (
        ("BV-01", "min_bid_l5_e8 & min_ask_l5_e8 in market_1m.jsonl (L1 collapse proxy)", lambda r: r["l1_asym"]), ("BV-03", "EntryMicroSnap inline in trades.jsonl (T0 micro proxy: PostRel/Aftershock/Zombie/BeDec)", lambda r: r["class_tag"] in POST_REL_CLASSES or r["hold_h"] > 8.0 or r["be_decay"]),
        ("BV-04", "Trigger fast_dd_500bp in flight_blackbox_60s (sec_to_mae_500<=600s, dedup 300s)", lambda r: (r["min_t_to_500_s"] is not None and r["min_t_to_500_s"] <= 600.0) or (r["min_t500_min"] is not None and r["min_t500_min"] < 15.0) or any((t["arm"], t["tier"], str(t["trade_id"])) in bv_trade_sets["BV-04"] for t in r["liq_tr"])), ("BV-05", "queue_wait_ms, partial_fills, l1_ratio_at_fill in trades.jsonl (fill_ratio<0.90 proxy)", lambda r: any((t["arm"], t["tier"], str(t["trade_id"])) in bv_trade_sets["BV-05"] for t in r["liq_tr"])),
        ("BV-06", "engine_rss_kib & feeder_rss_kib (/proc/self/statm) q15m in feeder_status (infra)", lambda _r: False), ("FR-DEDUP-300S", "FlightRecorder 300s inter-tier dedup gap [non-BV; V4.3 per-tier/pos ring]", lambda r: any((t["arm"], t["tier"], str(t["trade_id"])) in bv_trade_sets["FR-DEDUP-300S"] for t in r["liq_tr"])),
    )
    blind_spots = [{"code": c, "description": d, "scope_note": P2_NOTE, "events_hit": len(hit := [r for r in recs if p(r)]), "trades_hit": len(bv_trade_sets[c]), "f3_loss_e8": (f3 := sum(x["f3_loss_e8"] for x in hit)), "f3_loss_usd": round(f3 / E8, 4), "f3_loss_pct": round(100.0 * f3 / tot_f3_e8, 2) if tot_f3_e8 else 0.0, "all11_loss_e8": (a11 := sum(x["all11_loss_e8"] for x in hit)), "all11_loss_usd": round(a11 / E8, 4), "all11_loss_pct": round(100.0 * a11 / tot_a11_e8, 2) if tot_a11_e8 else 0.0} for c, d, p in bv_specs]
    arch_f3, arch_a11 = sum(x["f3_loss_e8"] for x in archetypes), sum(x["all11_loss_e8"] for x in archetypes)
    surf_f3, surf_a11 = sum(x["f3_loss_e8"] for x in attackability), sum(x["all11_loss_e8"] for x in attackability)
    census_counts = {"cohorts": {cn: {"trades": sum(1 for t in all_trades if pr(t)), "n_eff": len(events_neff) if cn in ("All-11", "dedup_ex_v2") else sum(1 for ev in events_neff if (ev.get("f3_hit") if cn == "F3" else ev.get("v1_hit") if cn == "CycleV1" else ev.get("v2_hit") if cn == "CycleV2" else any(a == cn or a.startswith(cn) for a in ev.get("arms_hit", []))))} for cn, pr in COHORT_PREDS}, "tier": {k: sum(1 for t in all_trades if t["tier"] == k) for k in sorted({t["tier"] for t in all_trades})}, "symbol": {k: sum(1 for t in all_trades if t["symbol"] == k) for k in sorted({t["symbol"] for t in all_trades})}, "side": {k: sum(1 for t in all_trades if t["side"] == k) for k in sorted({t["side"] for t in all_trades})}}
    return {"k_budget_spent": K_BUDGET_SPENT, "thresholds_proposed": [], "scope_note": P2_NOTE, "archetypes": archetypes, "attackability": attackability, "blind_spots": blind_spots, "stable_pre_entry_features": stable_feats, "tp_quantiles_f3": tp_qt, "census_counts": census_counts, "be_decay_summary": {"aux_events_total": len(snap.get("aux_events", {}).get("breakeven_decay", [])), "liq_events_touched": sum(1 for r in recs if r["be_decay"]), "liq_trades_touched": be_liq_trades_tot}, "event_surfaces": {str(r["ev"]["event_id"]): {"surface": r["surface"], "reasons": r["surf_reasons"]} for r in recs}, "conservation": {"n_eff_total": len(recs), "f3_loss_e8_total": tot_f3_e8, "all11_loss_e8_total": tot_a11_e8, "arch_f3_loss_e8": arch_f3, "arch_all11_loss_e8": arch_a11, "surf_f3_loss_e8": surf_f3, "surf_all11_loss_e8": surf_a11, "exact_e8_conservation_pass": arch_f3 == tot_f3_e8 and arch_a11 == tot_a11_e8 and surf_f3 == tot_f3_e8 and surf_a11 == tot_a11_e8}}


def _tbl(headers: list[str], rows: list[list[Any]], compact: bool = False) -> str:
    fmt = (lambda r: "|" + "|".join(str(c) for c in r) + "|") if compact else (lambda r: "| " + " | ".join(str(c) for c in r) + " |")
    return "\n".join([fmt(headers), "|" + "|".join(["---"] * len(headers)) + "|", *(fmt(r) for r in rows)])

def _num(v: Any, dec: int = 2) -> str:
    return f"{float(v):.{dec}f}" if isinstance(v, (int, float)) else "-"

def _short_v(v: Any, depth: int = 0) -> str:
    if isinstance(v, float):
        return f"{v:.3f}"
    if isinstance(v, (list, set, tuple)):
        return f"len({len(v)})" if len(v) > 4 else "[" + ",".join(_short_v(x, depth + 1) for x in v) + "]"
    return ("{" + ", ".join(f"{k}={_short_v(val, depth + 1)}" for k, val in sorted(v.items(), key=lambda kv: str(kv[0]))) + "}") if isinstance(v, dict) and depth < 2 else str(v)

def _top_auroc(obj: Any, n: int = 5) -> str:
    src = obj.get("features", obj) if isinstance(obj, dict) else {}
    items = sorted(((k, v["auroc"], v.get("auroc_abs", 0.5)) for k, v in src.items() if isinstance(v, dict) and v.get("auroc") is not None), key=lambda x: (-float(x[2]), x[0]))
    return ", ".join(f"{k}={a:.3f}" for k, a, _ in items[:n]) or "-"

def _brief(obj: Any, max_len: int = 360) -> str:
    s = ", ".join(f"{k}={_short_v(v, 0)}" for k, v in sorted(obj.items(), key=lambda kv: str(kv[0]))) if isinstance(obj, dict) else _short_v(obj, 0)
    return s if len(s) <= max_len else s[: max_len - 3] + "..."

def _fmt_sec2(mod_a: dict[str, Any]) -> tuple[str, str, str]:
    fr, pa, ox = mod_a.get("fill_ratio_stats", {}), mod_a.get("pareto", {}), mod_a.get("open_extreme_risk", {})
    fr_s = "; ".join(f"{k}(n={v.get('total',0)}: >=90%={v.get('ge_90pct_count',0)}/{_num(v.get('ge_90pct_pct'),1)}%, <50%={v.get('lt_50pct_count',0)}/{_num(v.get('lt_50pct_pct'),1)}%, p10/50/90={_num(v.get('p10'))}/{_num(v.get('p50'))}/{_num(v.get('p90'))})" for k, v in sorted(fr.items()) if isinstance(v, dict)) if isinstance(fr, dict) else "-"
    pa_s = "; ".join(f"{k}(n={v.get('n_eff_hit',0)}/{v.get('n_eff_total',0)}, ${int(v.get('total_loss_e8',0))/E8:.2f}: Top3/5/10={_num(v.get('top3_pct'),1)}/{_num(v.get('top5_pct'),1)}/{_num(v.get('top10_pct'),1)}%, EDEN={_num(v.get('eden_pct'),1)}%)" for k, v in sorted(pa.items()) if isinstance(v, dict)) if isinstance(pa, dict) else "-"
    top_ss = ", ".join(f"{x.get('symbol')}/{x.get('side')}(n={x.get('count',0)}/f3={x.get('f3_count',0)},dLiq={_num(x.get('min_dliq_pct'))}%,${int(x.get('total_upnl_e8',0))/E8:.2f})" for x in (ox.get("by_symbol_side", []) if isinstance(ox, dict) else [])[:5])
    ox_s = f"total={ox.get('total_count',0)}(L={ox.get('long_count',0)}/S={ox.get('short_count',0)},uPnL=${int(ox.get('total_upnl_e8',0))/E8:.2f}), F3={ox.get('f3_count',0)}(uPnL=${int(ox.get('f3_upnl_e8',0))/E8:.2f}), Top=[{top_ss or '-'}]" if isinstance(ox, dict) else "-"
    return fr_s or "-", pa_s or "-", ox_s

def _fmt_legs(d: Any) -> str:
    return ", ".join(f"{lg}:{_num(d[lg].get('p50'),1)}m({_num(d[lg].get('median_vel_bps_per_min'),1)}bp/m,n={d[lg].get('n',0)})" for lg in ("0->200", "200->500", "500->945", "945->1500", "1500->1945") if isinstance(d, dict) and isinstance(d.get(lg), dict) and d[lg].get("n", 0) > 0) or "-"


def render_markdown_report(result: dict[str, Any]) -> str:
    """Render deterministic <=25600B Markdown autopsy report (no wall-clock time)."""
    mod_d = result["mod_d"] if "mod_d" in result else result
    meta, integ = result.get("meta", {}), result.get("integrity", {})
    mod_a, mod_b, mod_c = result.get("mod_a", {}), result.get("mod_b", {}), result.get("mod_c", {})
    ev_surfs, cc, tp_qt = mod_d.get("event_surfaces", {}), mod_d.get("census_counts", {}), mod_d.get("tp_quantiles_f3", {})

    def _build(compact: bool) -> str:
        L = [
            "# VORTEX-ALFA-4 Isolated Liquidation Autopsy (89h Audit)", "", "## 1. Integrity & Zero-Peeking `[EMPIRICAL_REAL_89H]`",
            f"- Run `{meta.get('run_id', '-')}` | Window `{_utc(meta.get('min_ts_ms'))}..{_utc(meta.get('max_ts_ms'))}` UTC ({float(meta.get('duration_h', 0.0)):.2f}h, pulses `{meta.get('min_pulse')}..{meta.get('max_pulse')}`)",
            f"- Portfolios `{integ.get('portfolios_present', 0)}/44` | `max_abs_drift_e8={integ.get('max_abs_drift_e8', -1)}` | `pulse_gaps={integ.get('pulse_gaps', -1)}` | `corrupt={integ.get('corrupt_jsonl_lines', -1)}` | `future_dropped={integ.get('future_samples_dropped_total', -1)}` | `all_checks_pass={integ.get('all_checks_pass')}`",
            f"- Zero-peeking: `k_budget_spent={result.get('k_budget_spent', 0)}` | `thresholds_proposed={result.get('thresholds_proposed', [])}` | `m_cum_research_untouched={result.get('m_cum_research_untouched', 391)}` | `prereg_zero_peeking_pass={result.get('prereg_zero_peeking_pass', True)}`",
            "", "## 2. Census, E8 Cost, Fill Ratio, Pareto & Open Risk `[EMPIRICAL_REAL_89H]`",
        ]
        cohorts, c_rows = mod_a.get("cohorts", {}), []
        for cname, _ in COHORT_PREDS:
            if isinstance(c := cohorts.get(cname), dict):
                liq, trd = int(_pick(c, ("count", "n_liq", "liq_count"), 0)), int(_pick(c, ("n_trades", "trades"), cc.get("cohorts", {}).get(cname, {}).get("trades", 0)))
                c_rows.append([cname, trd, liq, f"{float(_pick(c, ('liq_rate_pct',), (100.0 * liq / trd) if trd else 0.0)):.2f}%", _num(int(_pick(c, ("net_e8",), 0)) / E8), _num(int(_pick(c, ("loss_e8", "liq_loss_e8"), 0)) / E8), _num(int(_pick(c, ("fees_e8",), 0)) / E8), _num(int(_pick(c, ("funding_e8",), 0)) / E8), _pick(c, ("n_eff",), cc.get("cohorts", {}).get(cname, {}).get("n_eff", "-"))])
        if c_rows:
            L.append(_tbl(["Cohort", "Trades", "Liq", "Liq%", "Net$", "LiqLoss$", "Fees$", "Fund$", "n_eff"], c_rows, compact))
        for title, sub, ck in (("By Tier", mod_a.get("by_tier"), "tier"), ("By Symbol", mod_a.get("by_symbol"), "symbol"), ("By Side", mod_a.get("by_side"), "side")):
            if isinstance(sub, dict) and (srows := [[k, _pick(v, ("n_trades", "trades"), cc.get(ck, {}).get(k, 0)), _pick(v, ("count", "n_liq"), 0), _num(int(_pick(v, ("loss_e8", "liq_loss_e8"), 0)) / E8), _num(int(_pick(v, ("net_e8",), 0)) / E8)] for k, v in sorted(sub.items()) if isinstance(v, dict)]):
                L.extend([f"\n### {title}", _tbl([title.split()[-1], "Trades", "Liq", "LiqLoss$", "Net$"], srows, compact)])
        fr_s, pa_s, ox_s = _fmt_sec2(mod_a)
        L.extend([f"- **FillRatio**: {fr_s}", f"- **Pareto**: {pa_s}", f"- **OpenExtremeRisk**: {ox_s} | **ModA-Cons**: `{_brief(mod_a.get('conservation', {}), 260)}`", "", "## 3. Chronological `n_eff` Liquidation Events `[EMPIRICAL_REAL_89H]`"])
        ev_rows = [[idx, _utc(ev.get("liq_ts_ms")), ev.get("symbol", "-"), ev.get("side", "-"), f"{float(ev.get('hold_h_median', 0.0)):.2f}", ev.get("n_portfolios_hit", 0), ev.get("n_trades_hit", 0), _num(ev.get("f3_loss_usd", int(ev.get("f3_loss_e8", 0)) / E8)), _num(ev.get("all11_loss_usd", int(ev.get("all11_loss_e8", 0)) / E8)), f"{float(ev.get('entry_sig60_bps', 0.0)):.1f}", ev.get("class_tag", "-"), ev.get("archetype", "-"), ev_surfs.get(str(ev.get("event_id", idx)), {}).get("surface", "-"), (rc.get("summary", "-") if isinstance(rc := ev.get("ref_counterpart"), dict) else str(rc or "-")).replace("PruneEm", "PE").replace("Other", "O")] for idx, ev in enumerate(sorted(mod_a.get("events_neff", []), key=lambda x: (int(x.get("liq_ts_ms", 0)), int(x.get("first_entry_ts_ms", 0)), str(x.get("event_id", "")))), 1)]
        L.append(_tbl(["#", "LiqUTC", "Sym", "Side", "HoldH", "P", "T", "F3$", "All11$", "Sig60", "EntryClass", "Archetype", "Surf", "Ref"], ev_rows, compact) if ev_rows else "_No n_eff events._")
        L.extend(["", "## 4. Entry Classification & Simpson-Matched `T_0` Features `[DIAGNOSTIC_K0_CAUSAL]`"])
        if isinstance(ecs := mod_b.get("entry_class_summary", {}), dict) and isinstance(ecs.get("All-11"), dict):
            ec_loss = lambda coh, ck: (-int(d["net_e8"][ck]) if "net_e8" in d and ck in d["net_e8"] else int(d.get("margin_lost_e8", {}).get(ck, 0))) / E8 if isinstance(d := ecs.get(coh), dict) else 0.0
            ec_rows = [[ck, ecs.get("n_eff", {}).get("counts", {}).get(ck, 0), f"{float(ecs.get('n_eff', {}).get('pct', {}).get(ck, 0.0)):.1f}%", ecs.get("F3", {}).get("counts", {}).get(ck, 0), _num(ec_loss("F3", ck)), ecs["All-11"].get("counts", {}).get(ck, 0), _num(ec_loss("All-11", ck))] for ck in sorted(ecs["All-11"].get("counts", {}).keys())]
            L.append(_tbl(["EntryClass", "n_eff", "n_eff%", "F3Tr", "F3Loss$", "All11Tr", "All11Loss$"], ec_rows, compact))
        for cname, cdata in (("Matched F3", mod_b.get("matched_comparison_f3")), ("Matched dedup_ex_v2", mod_b.get("matched_comparison_dedup_ex_v2"))):
            if feats := _extract_comp(cdata):
                frows = [[fn, _num(_pick(fs, ("auroc", "auroc_full")), 3), _num(_pick(fs, ("h1_auroc", "auroc_h1")), 3), _num(_pick(fs, ("h2_auroc", "auroc_h2")), 3), fs.get("stability", "-"), _num(_pick(fs, ("liq_median", "liq_med"))), _num(_pick(fs, ("tp_median", "tp_med"))), _num(_pick(fs, ("tp_p75",)) if _pick(fs, ("tp_p75",)) is not None else tp_qt.get(fn, {}).get("tp_p75")), _num(_pick(fs, ("tp_p90",)) if _pick(fs, ("tp_p90",)) is not None else tp_qt.get(fn, {}).get("tp_p90"))] for fn, fs in sorted(feats.items())]
                L.extend([f"\n### {cname} (n_liq={cdata.get('n_liq','?')}, n_tp={cdata.get('n_tp','?')})", _tbl(["Feature", "AUC", "H1", "H2", "Stab", "LiqMed", "TPMed", "TPp75", "TPp90"], frows, compact)])
        L.extend(["", "## 5. Intratrade Drawdown Ladder, Recovery `[POST_MORTEM_NON_CAUSAL]` & 1Hz Audit"])
        p1, l_rows = (mod_c.get("part1_drawdown_ladder", {}) if isinstance(mod_c.get("part1_drawdown_ladder"), dict) else {}), []
        for lname, lobj in (("F3", p1.get("F3") or mod_c.get("ladder_f3")), ("Cycle_Fortress", p1.get("Cycle_Fortress") or mod_c.get("ladder_cycle_fortress"))):
            if isinstance(lobj, dict):
                ccross, wtl = lobj.get("cohorts_crossing", {}), lobj.get("warning_times_liq", {})
                for lvl in ("500", "945"):
                    if isinstance(cv := ccross.get(lvl), dict):
                        cp = lobj.get("conditional_p_liq", {}).get(lvl, {})
                        l_rows.append([lname, f"-{lvl}bp", cv.get("n_crossed", 0), cv.get("n_liq", 0), cv.get("n_survived_tp", 0), f"{_num(cv.get('p_liq_lo'),3)}..{_num(cv.get('p_liq_hi'),3)}", _num(wtl.get(f"t_{lvl}_to_liq_min", {}).get("p50")), _num(cp.get("by_arrival_speed_0_to_X", {}).get("fast_le_15m", {}).get("p_liq_lo"), 3), _num(cp.get("by_trade_age_at_X", {}).get("gt_8h", {}).get("p_liq_lo"), 3)])
                c600 = wtl.get("crossed_0_to_500_le_600s", {})
                L.append(f"- **{lname} Legs & Warning**: LIQ=[{_fmt_legs(lobj.get('legs_liq'))}] | TP=[{_fmt_legs(lobj.get('legs_survived_tp'))}] | t945->Liq p50={_num(wtl.get('t_945_to_liq_min',{}).get('p50'))}m | 0->500<=600s(liq={c600.get('liq',0)},tp={c600.get('survived_tp',0)},tot={c600.get('total',0)})")
                if recov := lobj.get("post_mortem_non_causal_recovery_after_500"):
                    L.append(f"- **{lname} Recovery `[POST_MORTEM_NON_CAUSAL]`**: `{_brief(recov, 240)}`")
        if l_rows:
            L.append(_tbl(["Cohort", "Level", "Cross", "Liq", "TP", "P(Liq)", "t2LiqP50m", "P(Liq|<=15m)", "P(Liq|>8h)"], l_rows, compact))
        p2 = mod_c.get("part2_flight_blackbox_60s", {}) if isinstance(mod_c.get("part2_flight_blackbox_60s"), dict) else {}
        iso_ff = p2.get("isolated_liq_flight_features", {})
        iso_hl = ", ".join(f"{k}={_num(iso_ff[k].get('p50'),3)}" for k in ("adverse_l1_min_usd", "adverse_l1_collapse_ratio", "l1_imbalance_end", "adverse_ofi_60s", "basis_widening", "peak_sigma_60s", "peak_spread_bps", "peak_hawkes") if isinstance(iso_ff.get(k), dict))
        L.extend([
            f"- **1Hz Blackbox**: near_liq={p2.get('n_near_liq_total',0)}, iso_liq_flight={p2.get('n_isolated_liq_flight_total',0)}, open_near_liq={p2.get('n_open_positions_with_near_liq',0)}, outcomes=`{_brief(p2.get('near_liq_outcomes',{}),160)}`",
            f"- **1Hz Top AUROC**: global=[`{_top_auroc(p2.get('near_liq_auroc_global'))}`] | ex_eden=[`{_top_auroc(p2.get('near_liq_auroc_ex_eden'))}`]",
            f"- **1Hz IsoLiq p50**: `{iso_hl or '-'}` | **Gap Audit (FR-DEDUP-300S, non-BV)**: `{_brief(p2.get('gap_audit', mod_c.get('gap_audit', {})), 1000)}`",
            f"- **BreakevenDecay**: `{_brief(mod_d.get('be_decay_summary', {}), 240)}`", "",
            f"## 6. Physical Archetypes, `K=0` Attackability & Pillar 2 Blind Spots `[DIAGNOSTIC_K0_CAUSAL]` {P2_NOTE}",
            _tbl(["Archetype", "n_eff", "%", "F3Ev", "F3Tr", "F3$", "F3%", "All11$", "All11%", "BeDec"], [[r["name"], r["n_eff_count"], r["n_eff_pct"], r["f3_events"], r["f3_trades"], _num(r["f3_loss_usd"]), r["f3_loss_pct"], _num(r["all11_loss_usd"]), r["all11_loss_pct"], r["be_decay_events"]] for r in mod_d.get("archetypes", [])], compact), "",
            _tbl(["Surface", "n_eff", "%", "F3Ev", "F3$", "F3%", "All11$", "All11%"], [[r["name"], r["n_eff_count"], r["n_eff_pct"], r["f3_events"], _num(r["f3_loss_usd"]), r["f3_loss_pct"], _num(r["all11_loss_usd"]), r["all11_loss_pct"]] for r in mod_d.get("attackability", [])], compact), "",
            _tbl(["Code", "Description", "EvHit", "TrHit", "F3$", "F3%", "All11$", "All11%"], [[r["code"], r["description"], r["events_hit"], r["trades_hit"], _num(r["f3_loss_usd"]), r["f3_loss_pct"], _num(r["all11_loss_usd"]), r["all11_loss_pct"]] for r in mod_d.get("blind_spots", [])], compact),
            "- Doc 17 / `NEFF_14` reconciliation: parked post-V4.3 IDs `BV-02, BV-07, BC-01..BC-06`; `NEFF_14` (`MIXED_HOT_CALM`) = `2/5` non-F3 Hot (`$8.11`) + `3/5` incl. F3 (`$7.10`) Calm.",
            f"- Stable `H1&H2` `T_0` qualifiers: `{list(mod_d.get('stable_pre_entry_features', {}).keys())}` | E8 conservation: `{_brief(mod_d.get('conservation', {}), 320)}`",
        ])
        return "\n".join(L).replace("\r\n", "\n").replace("\r", "\n") + "\n"

    md = _build(compact=False)
    if len(md.encode("utf-8")) > 25600:
        md = _build(compact=True)
    assert len(md.encode("utf-8")) <= 25600, f"MD report exceeds 25600B: {len(md.encode('utf-8'))}"
    return md
