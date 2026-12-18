"""Lab 1D: Strict DEV Evaluator, Admissible Combos, Blind OOS & Pre-Registration V2."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .common_antiliq import (
    CLOSED_VARIANT_CATALOG, DEFAULT_OOS_SPLIT_PULSE, E8, EPISTEMIC_TAGS, F3_ARMS, INIT_CAP_E8,
    M_CUM_LIVE, M_CUM_RESEARCH, M_CUM_RESEARCH_NEW_V2, M_CUM_RESEARCH_PREV, PE_BREAKEVEN_PCT,
    PRIMARY_FRICTION, assert_no_nan_inf, assert_scar_lock_clean, assign_segment,
    canonical_json_bytes, check_e8_drift, cluster_independent_events, eval_loso_entry_veto,
    holm_bonferroni_t_crit, load_arm_trades, load_latest_state, load_minute_timeline,
    pulse_for_ts, replay_entry_veto_e8, resolve_vault_dir, sha256_bytes, trade_key,
)

FRICTIONS: tuple[str, ...] = ("taker_0", "taker_5", "taker_10")
MONDAY_COMMAND = (
    "python -B scripts/research/lab_v43_antiliq_runner.py "
    "--snapshot-dir data_local/audit_v421_168h_eof/vault_v4_168h "
    "--v41-dir data_local/audit_v41_eof_final --oos-split-pulse 4320 "
    "--json-out data_local/audit_v421_168h_eof/lab_v43_antiliq_v2_168h_blind_oos.json "
    "--md-out DOCS/LAB_V43_ANTILIQ_V2_168H_BLIND_OOS_REPORT.md"
)

def _open_sort_key(p: dict[str, Any]) -> tuple[int, str, str, str, str, int]:
    return (int(p["entry_ts_ns"]), str(p["arm"]), str(p["tier"]), str(p["symbol"]), str(p["side"]), int(p["entry_px_e8"]))

def _norm_key(raw: Any) -> tuple[str, str, int]:
    if isinstance(raw, str) and len(raw.split("|")) == 3: a, t, tid = raw.split("|"); return (a, t, int(tid))
    return (str(raw[0]), str(raw[1]), int(raw[2]))

def _usd_to_e8(val: float | int) -> int: return int(round(float(val) * E8))

def _variant_map(res: dict[str, Any], expected: tuple[str, ...]) -> dict[str, dict[str, Any]]:
    src = next((res[k] for k in ("variants", "rules", "results", "candidates") if k in res), res)
    out: dict[str, dict[str, Any]] = {}
    if isinstance(src, list):
        for item in src:
            if isinstance(item, dict):
                cid = str(item.get("candidate_id") or item.get("variant_id") or item.get("rule_id") or item.get("id") or "")
                if cid: out[cid] = item
    elif isinstance(src, dict): out = {cid: src[cid] for cid in expected if isinstance(src.get(cid), dict)}
    return {cid: out.get(cid, {}) for cid in expected}

def _extract_params(v: dict[str, Any], cid: str, family: str) -> dict[str, Any]:
    for k in ("frozen_params", "params", "config", "rule_params"):
        if isinstance(v.get(k), dict): return {**v[k], "rule_id": cid, "family": family}
    return {"rule_id": cid, "family": family}

def _v41_usd(obj: Any, field_usd: str, field_e8: str) -> float | None:
    if not isinstance(obj, dict): return None
    tgt = obj.get("Global", obj) if "Global" in obj else obj
    if not isinstance(tgt, dict): return None
    if tgt.get(field_usd) is not None: return round(float(tgt[field_usd]), 4)
    return round(int(tgt[field_e8]) / E8, 4) if tgt.get(field_e8) is not None else None

def _extract_v41(v: dict[str, Any]) -> tuple[float | None, float | None, float | None, str]:
    vg = v.get("v41_global") or v.get("v41") or v.get("v41_loso")
    ve = v.get("v41_ex_eden") or (vg.get("Ex-EDEN") if isinstance(vg, dict) else None)
    g_mtm = round(float(v["v41_global_mtm_usd"]), 4) if v.get("v41_global_mtm_usd") is not None else _v41_usd(vg, "mtm_delta_usd", "mtm_delta_e8")
    e_mtm = round(float(v["v41_ex_eden_mtm_usd"]), 4) if v.get("v41_ex_eden_mtm_usd") is not None else _v41_usd(ve, "mtm_delta_usd", "mtm_delta_e8")
    g_real = round(float(v["v41_global_realized_usd"]), 4) if v.get("v41_global_realized_usd") is not None else _v41_usd(vg, "realized_delta_usd", "realized_delta_e8")
    return g_mtm, e_mtm, g_real, str(v.get("v41_status") or ("EVALUATED" if g_mtm is not None else "NO_V41"))

def _h1_h2_dict(mid_pulse: int, h1_m: int, h2_m: int, h1_p: int, h2_p: int, h1_r: int, h2_r: int) -> dict[str, Any]:
    verdict = ("BOTH_NON_NEG" if h2_m >= 0 else "H1_POS_H2_NEG") if h1_m >= 0 else ("H1_NEG_H2_POS" if h2_m >= 0 else "BOTH_NEG")
    return {"mid_pulse": int(mid_pulse), "h1_mtm_usd": round(h1_m / E8, 4), "h2_mtm_usd": round(h2_m / E8, 4), "h1_mtm_pes_usd": round(h1_p / E8, 4), "h2_mtm_pes_usd": round(h2_p / E8, 4), "h1_realized_usd": round(h1_r / E8, 4), "h2_realized_usd": round(h2_r / E8, 4), "stability_verdict": verdict}

def _loso_summary(loso: dict[str, Any], g_mtm: float, g_real: float, ee_ov: tuple[int, int] | None = None) -> tuple[int, int, float, float, float, float, float, str]:
    ex_e, ex_r = loso.get("Ex-EDEN") or {}, loso.get("Ex-RIVER") or {}
    ee_real, ee_mtm = round(float(ex_e.get("realized_delta_usd", g_real)), 4), round(float(ex_e.get("mtm_delta_usd", g_mtm)), 4)
    ee_pes, er_mtm = round(float(ex_e.get("mtm_delta_pes_usd", ee_mtm)), 4), round(float(ex_r.get("mtm_delta_usd", g_mtm)), 4)
    folds = [(k, round(float(val["mtm_delta_usd"]), 4)) for k, val in loso.items() if k != "Global" and isinstance(val, dict)]
    worst_fold, loso_min = min(folds, key=lambda kv: (kv[1], kv[0])) if folds else ("Global", round(g_mtm, 4))
    ee_l, ee_n = ee_ov if ee_ov is not None else (int(ex_e.get("liqs_avoided", 0)), int(ex_e.get("n_eff_avoided", 0)))
    return ee_l, ee_n, ee_real, ee_mtm, ee_pes, er_mtm, loso_min, worst_fold

def _build_row(cid: str, family: str, liqs_av: int, neff_av: int, tp_cnt: int, tp_pct: float, real_u: float, mtm_u: float, pes_u: float, loso_s: tuple[int, int, float, float, float, float, float, str], v41_t: tuple[float | None, float | None, float | None, str], sens: dict[str, float], hh: dict[str, Any], drift: int, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    ee_l, ee_n, ee_r, ee_m, ee_p, er_m, loso_min, worst = loso_s; v_gm, v_em, v_gr, v_st = v41_t
    row: dict[str, Any] = {
        "candidate_id": cid, "family": family, "f3_liqs_avoided": liqs_av, "f3_n_eff_avoided": neff_av, "f3_ex_eden_liqs_avoided": ee_l, "f3_ex_eden_n_eff_avoided": ee_n,
        "f3_tp_sac_cnt": tp_cnt, "f3_tp_sac_pct": tp_pct, "passes_tp_sac_4pct": bool(tp_pct <= 4.0), "f3_realized_delta_usd": real_u, "f3_mtm_delta_usd": mtm_u, "f3_mtm_delta_pes_usd": pes_u,
        "f3_ex_eden_realized_usd": ee_r, "f3_ex_eden_mtm_usd": ee_m, "f3_ex_eden_mtm_pes_usd": ee_p, "f3_ex_river_mtm_usd": er_m, "loso_min_mtm_usd": loso_min, "loso_worst_fold": worst,
        "v41_global_mtm_usd": v_gm, "v41_ex_eden_mtm_usd": v_em, "v41_global_realized_usd": v_gr, "v41_status": v_st, "taker_sensitivity": sens, "h1_h2_stability": hh, "max_abs_drift_e8": drift,
    }
    if extra: row.update(extra)
    return row

def _build_seg_ctx(seg_trades: list[dict[str, Any]], seg_open_orig: list[int], f3_open: list[dict[str, Any]], full_omap: dict[tuple[int, str, str, str, str, int], int], trade_pulse: dict[tuple[str, str, int], int], open_pulse: list[int], mid_pulse: int) -> dict[str, Any]:
    seg_open = [f3_open[i] for i in seg_open_orig]; seg_omap = {orig_i: k for k, orig_i in enumerate(seg_open_orig)}
    h1_orig = [i for i in seg_open_orig if open_pulse[i] <= mid_pulse]; h2_orig = [i for i in seg_open_orig if open_pulse[i] > mid_pulse]
    f3_liqs = [t for t in seg_trades if t.get("exit_reason") == "IsolatedLiquidation"]; ee_liqs = [t for t in f3_liqs if str(t["symbol"]) != "EDENUSDT"]; tp_keys = {trade_key(t) for t in seg_trades if t.get("exit_reason") == "TakeProfitSv"}
    return {"f3_trades": seg_trades, "f3_open": seg_open, "f3_trade_map": {trade_key(t): t for t in seg_trades}, "open_omap": seg_omap, "full_open_key_map": full_omap, "trade_pulse": trade_pulse, "open_pulse": [open_pulse[i] for i in seg_open_orig], "mid_pulse": mid_pulse, "h1_trades": [t for t in seg_trades if trade_pulse[trade_key(t)] <= mid_pulse], "h2_trades": [t for t in seg_trades if trade_pulse[trade_key(t)] > mid_pulse], "h1_open": [f3_open[i] for i in h1_orig], "h2_open": [f3_open[i] for i in h2_orig], "h1_lmap": {seg_omap[o]: k for k, o in enumerate(h1_orig)}, "h2_lmap": {seg_omap[o]: k for k, o in enumerate(h2_orig)}, "f3_liqs": f3_liqs, "f3_liq_keys": {trade_key(t) for t in f3_liqs}, "n_eff_base": len(cluster_independent_events(f3_liqs)), "ex_eden_liqs": ee_liqs, "ex_eden_liq_keys": {trade_key(t) for t in ee_liqs}, "ex_eden_n_eff_base": len(cluster_independent_events(ee_liqs)), "f3_tp_keys": tp_keys, "tp_base": len(tp_keys), "loso_syms": ["EDENUSDT", "RIVERUSDT"] + sorted({str(t["symbol"]) for t in f3_liqs if str(t["symbol"]) not in ("EDENUSDT", "RIVERUSDT")})}

def _eval_entry_veto_row(cid: str, family: str, orig_blk_keys: set[tuple[str, str, int]], orig_blk_open: set[int], ctx: dict[str, Any], params: dict[str, Any], v41_t: tuple[float | None, float | None, float | None, str]) -> tuple[dict[str, Any], dict[str, Any]]:
    blk_keys = {k for k in orig_blk_keys if k in ctx["f3_trade_map"]}; blk_open = {ctx["open_omap"][i] for i in orig_blk_open if i in ctx["open_omap"]}
    loso = eval_loso_entry_veto(ctx["f3_trades"], blk_keys, ctx["f3_open"], blk_open); g = loso["Global"]
    h1 = replay_entry_veto_e8(ctx["h1_trades"], blk_keys, ctx["h1_open"], {ctx["h1_lmap"][i] for i in blk_open if i in ctx["h1_lmap"]})
    h2 = replay_entry_veto_e8(ctx["h2_trades"], blk_keys, ctx["h2_open"], {ctx["h2_lmap"][i] for i in blk_open if i in ctx["h2_lmap"]})
    mtm_u, real_u, pes_u = float(g["mtm_delta_usd"]), float(g["realized_delta_usd"]), float(g["mtm_delta_pes_usd"])
    hh = _h1_h2_dict(ctx["mid_pulse"], int(h1["mtm_delta_e8"]), int(h2["mtm_delta_e8"]), int(h1["mtm_delta_pes_e8"]), int(h2["mtm_delta_pes_e8"]), int(h1["realized_delta_e8"]), int(h2["realized_delta_e8"]))
    drift = max(int(g["max_abs_drift_e8"]), int(h1["max_abs_drift_e8"]), int(h2["max_abs_drift_e8"]))
    row = _build_row(cid, family, int(g["liqs_avoided"]), int(g["n_eff_avoided"]), int(g["tp_sacrificed_cnt"]), float(g["tp_sac_pct"]), real_u, mtm_u, pes_u, _loso_summary(loso, mtm_u, real_u), v41_t, {f: mtm_u for f in FRICTIONS}, hh, drift)
    return row, {"blk_keys": blk_keys, "blk_open": blk_open, "h1": h1, "loso": loso, "params": params, "trades_blocked": int(g["trades_blocked"]), "blocked_open": int(g["blocked_open_cnt"])}

def _extract_delta_by_friction(rec: dict[str, Any], is_open: bool, upnl_e8: int = 0) -> tuple[dict[str, int], dict[str, int], dict[str, int]]:
    mtm: dict[str, int] = {}; pes: dict[str, int] = {}; real: dict[str, int] = {}
    if isinstance(rec.get("deltas_e8"), dict):
        dmap, emap = rec["deltas_e8"], rec.get("early_net_e8") or {}
        for f in FRICTIONS:
            df = dmap.get(f) or {}; m_neu = int(df.get("neu", 0)); mtm[f] = m_neu
            pes[f] = int(df.get("pes", m_neu)) if is_open else m_neu
            real[f] = (int(emap[f]) if f in emap else m_neu + upnl_e8) if is_open else m_neu
        return mtm, pes, real
    bf = rec.get("delta_e8_by_friction") or rec.get("by_friction") or {}
    for f in FRICTIONS:
        val = bf.get(f)
        if isinstance(val, dict): m = int(val.get("mtm_delta_e8", val.get("delta_e8", 0))); p = int(val.get("mtm_delta_pes_e8", m)); r = int(val["realized_delta_e8"]) if "realized_delta_e8" in val else (m + upnl_e8 if is_open else m)
        elif val is not None: m = int(val); p = m; r = m + upnl_e8 if is_open else m
        else: m = int(rec.get("mtm_delta_e8", rec.get("delta_e8", _usd_to_e8(rec.get("delta_usd", 0.0))))); p = int(rec.get("mtm_delta_pes_e8", m)); r = int(rec["realized_delta_e8"]) if "realized_delta_e8" in rec else (m + upnl_e8 if is_open else m)
        mtm[f], pes[f], real[f] = m, p, r
    return mtm, pes, real

def _extract_1b_records(v: dict[str, Any], f3_sc: dict[str, Any], ctx: dict[str, Any]) -> tuple[dict[tuple[str, str, int], dict[str, Any]], dict[int, dict[str, Any]], bool]:
    neut = f3_sc.get("NEUTRAL_MARK_AT_EOF") or (f3_sc.get("eof_scenarios") or {}).get("NEUTRAL_MARK_AT_EOF") or {}; raw_tr: Any = None; raw_op: Any = None
    for h in (neut, f3_sc, v):
        if isinstance(h, dict):
            raw_tr = next((h[k] for k in ("triggered_f3_trade_deltas_e8", "trade_events", "triggered_trades", "trade_deltas") if h.get(k) is not None), raw_tr)
            raw_op = next((h[k] for k in ("triggered_f3_open_deltas_e8", "open_events", "triggered_open", "open_deltas") if h.get(k) is not None), raw_op)
    has_rec = (raw_tr is not None) or (raw_op is not None)
    tr_items = [{**(val if isinstance(val, dict) else {"delta_e8": int(val)}), "trade_key": _norm_key(k)} for k, val in raw_tr.items()] if isinstance(raw_tr, dict) else list(raw_tr or ())
    op_items = [{**(val if isinstance(val, dict) else {"delta_e8": int(val)}), "open_idx": int(k)} for k, val in raw_op.items()] if isinstance(raw_op, dict) else list(raw_op or ())
    tr_out: dict[tuple[str, str, int], dict[str, Any]] = {}; op_out: dict[int, dict[str, Any]] = {}
    for rec in tr_items:
        tk = _norm_key(rec["trade_key"]) if "trade_key" in rec else (str(rec["arm"]), str(rec["tier"]), int(rec["trade_id"])); bt = ctx["f3_trade_map"].get(tk)
        if bt is not None:
            mtm, pes, real = _extract_delta_by_friction(rec, is_open=False)
            tr_out[tk] = {"mtm_e8": mtm, "mtm_pes_e8": pes, "realized_e8": real, "symbol": str(bt["symbol"]), "pulse": ctx["trade_pulse"][tk], "avoids_liq": bool(rec.get("liq_avoided", bt.get("exit_reason") == "IsolatedLiquidation")), "sacrifices_tp": bool(rec.get("tp_sacrificed", bt.get("exit_reason") == "TakeProfitSv"))}
    for rec in op_items:
        idx = rec.get("open_idx", rec.get("open_index", rec.get("idx")))
        if idx is None and "entry_ts_ns" in rec: idx = ctx["full_open_key_map"].get(_open_sort_key(rec))
        if idx is not None and int(idx) in ctx["open_omap"]:
            li = ctx["open_omap"][int(idx)]; pos = ctx["f3_open"][li]; mtm, pes, real = _extract_delta_by_friction(rec, is_open=True, upnl_e8=int(pos["upnl_e8"]))
            op_out[li] = {"mtm_e8": mtm, "mtm_pes_e8": pes, "realized_e8": real, "symbol": str(pos["symbol"]), "pulse": ctx["open_pulse"][li]}
    return tr_out, op_out, has_rec

def _extract_1b_scope(scope: dict[str, Any], tp_base: int) -> dict[str, Any]:
    if not scope: return {"liqs_avoided": 0, "n_eff_avoided": 0, "tp_sac_pct": 0.0, "realized_delta_usd": 0.0, "mtm_delta_usd": 0.0, "mtm_delta_pes_usd": 0.0, "taker_sensitivity": {f: 0.0 for f in FRICTIONS}, "max_abs_drift_e8": 0}
    if isinstance(scope.get("friction"), dict):
        fmap = scope["friction"]; sens = {f: round(float((fmap.get(f) or {}).get("delta_neu_usd", scope.get("delta_neu_usd", 0.0))), 4) for f in FRICTIONS}; tp_cnt = int(scope.get("tp", 0))
        return {"triggered": int(scope.get("triggered", 0)), "liq": int(scope.get("liq", 0)), "tp": tp_cnt, "open": int(scope.get("open", 0)), "liqs_avoided": int(scope.get("liq", 0)), "n_eff_avoided": int(scope.get("triggered_n_eff", 0)), "tp_sac_pct": round(100.0 * tp_cnt / tp_base, 4) if tp_base > 0 else 0.0, "p_liq_resolved_pct": float(scope.get("p_liq_resolved_pct", 0.0)), "p_liq_bounds_pct": list(scope.get("p_liq_bounds_pct", [0.0, 0.0])), "beats_breakeven_47_86": bool(scope.get("beats_breakeven_47_86", False)), "delta_opt_usd": float(scope.get("delta_opt_usd", 0.0)), "delta_pes_usd": float(scope.get("delta_pes_usd", 0.0)), "mtm_delta_pes_usd": float(scope.get("delta_pes_usd", sens[PRIMARY_FRICTION])), "realized_delta_usd": sens[PRIMARY_FRICTION], "mtm_delta_usd": sens[PRIMARY_FRICTION], "taker_sensitivity": sens, "max_abs_drift_e8": int(scope.get("max_abs_drift_e8", 0))}
    tsens = scope.get("taker_sensitivity") if isinstance(scope.get("taker_sensitivity"), dict) else {}
    sens = {f: round(float(tsens.get(f, scope.get("mtm_delta_usd", scope.get("delta_neu_usd", 0.0)))), 4) for f in FRICTIONS}
    return {**scope, "liqs_avoided": int(scope.get("liqs_avoided", scope.get("liq", 0))), "n_eff_avoided": int(scope.get("n_eff_avoided", scope.get("triggered_n_eff", 0))), "tp_sac_pct": float(scope.get("tp_sac_pct", 0.0)), "realized_delta_usd": float(scope.get("realized_delta_usd", sens[PRIMARY_FRICTION])), "mtm_delta_usd": sens[PRIMARY_FRICTION], "mtm_delta_pes_usd": float(scope.get("mtm_delta_pes_usd", scope.get("delta_pes_usd", sens[PRIMARY_FRICTION]))), "taker_sensitivity": sens, "max_abs_drift_e8": int(scope.get("max_abs_drift_e8", 0))}

def _sum_e8(tr_rec: dict[Any, dict[str, Any]], op_rec: dict[Any, dict[str, Any]], kind: str, fric: str, pred: Any = None) -> int:
    return sum(r[kind][fric] for r in tr_rec.values() if pred is None or pred(r)) + sum(r[kind][fric] for r in op_rec.values() if pred is None or pred(r))

def _verify_1b_drift(f3_trades: list[dict[str, Any]], f3_open: list[dict[str, Any]], blk_veto: set[tuple[str, str, int]], tr_1b: dict[tuple[str, str, int], dict[str, Any]], op_1b: dict[int, dict[str, Any]]) -> int:
    bw: dict[tuple[str, str], int] = {}; br: dict[tuple[str, str], int] = {}; cw: dict[tuple[str, str], int] = {}; cr: dict[tuple[str, str], int] = {}; md = 0
    for t in f3_trades:
        at = (str(t["arm"]), str(t["tier"])); ic = INIT_CAP_E8.get(at[1], 100 * E8)
        if at not in bw: bw[at] = cw[at] = ic; br[at] = cr[at] = 0
        net = int(t["net_e8"]); bw[at] += net; br[at] += net; tk = trade_key(t)
        if tk not in blk_veto: cf = net + (tr_1b[tk]["realized_e8"][PRIMARY_FRICTION] if tk in tr_1b else 0); cw[at] += cf; cr[at] += cf
        md = max(md, abs(check_e8_drift(ic, bw[at], 0, br[at])), abs(check_e8_drift(ic, cw[at], 0, cr[at])))
    for idx, rec in op_1b.items():
        pos = f3_open[idx]; at = (str(pos["arm"]), str(pos["tier"])); ic = INIT_CAP_E8.get(at[1], 100 * E8)
        if at not in cw: cw[at] = ic; cr[at] = 0
        d = rec["realized_e8"][PRIMARY_FRICTION]; cw[at] += d; cr[at] += d; md = max(md, abs(check_e8_drift(ic, cw[at], 0, cr[at])))
    return md

def _cpe_loso(tr_rec: dict[Any, dict[str, Any]], op_rec: dict[Any, dict[str, Any]], ctx: dict[str, Any], base_loso: dict[str, Any] | None = None) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for sym in ctx["loso_syms"]:
        fk = "Ex-EDEN" if sym == "EDENUSDT" else f"Ex-{sym.replace('USDT', '')}"; bf = (base_loso or {}).get(fk) or (base_loso or {}).get("Global") or {}
        m_e8 = int(bf.get("mtm_delta_e8", 0)) + _sum_e8(tr_rec, op_rec, "mtm_e8", PRIMARY_FRICTION, lambda r, s=sym: r["symbol"] != s)
        p_e8 = int(bf.get("mtm_delta_pes_e8", 0)) + _sum_e8(tr_rec, op_rec, "mtm_pes_e8", PRIMARY_FRICTION, lambda r, s=sym: r["symbol"] != s)
        r_e8 = int(bf.get("realized_delta_e8", 0)) + _sum_e8(tr_rec, op_rec, "realized_e8", PRIMARY_FRICTION, lambda r, s=sym: r["symbol"] != s)
        out[fk] = {"mtm_delta_usd": round(m_e8 / E8, 4), "mtm_delta_pes_usd": round(p_e8 / E8, 4), "realized_delta_usd": round(r_e8 / E8, 4)}
    return out

def _liq_tp_stats(blk_k: set[tuple[str, str, int]], res_tr: dict[tuple[str, str, int], dict[str, Any]], ctx: dict[str, Any]) -> tuple[int, int, int, int, int, float]:
    av_liqs = {trade_key(t) for t in ctx["f3_liqs"] if trade_key(t) in blk_k} | {k for k, r in res_tr.items() if r["avoids_liq"] and k in ctx["f3_liq_keys"]}
    neff_av = ctx["n_eff_base"] - len(cluster_independent_events([t for t in ctx["f3_liqs"] if trade_key(t) not in av_liqs]))
    ee_liqs = {k for k in av_liqs if k in ctx["ex_eden_liq_keys"]}
    ee_neff_av = ctx["ex_eden_n_eff_base"] - len(cluster_independent_events([t for t in ctx["ex_eden_liqs"] if trade_key(t) not in ee_liqs]))
    tp_sac = len({k for k in ctx["f3_tp_keys"] if k in blk_k} | {k for k, r in res_tr.items() if r["sacrifices_tp"] and k in ctx["f3_tp_keys"]})
    return len(av_liqs), neff_av, len(ee_liqs), ee_neff_av, tp_sac, (round(100.0 * tp_sac / ctx["tp_base"], 4) if ctx["tp_base"] > 0 else 0.0)

def _h1_h2_cpe(res_tr: dict[Any, dict[str, Any]], res_op: dict[Any, dict[str, Any]], ctx: dict[str, Any], tot_m: int, tot_p: int, tot_r: int, hv: dict[str, Any] | None = None) -> dict[str, Any]:
    h1_m = int((hv or {}).get("mtm_delta_e8", 0)) + _sum_e8(res_tr, res_op, "mtm_e8", PRIMARY_FRICTION, lambda r: r["pulse"] <= ctx["mid_pulse"])
    h1_p = int((hv or {}).get("mtm_delta_pes_e8", 0)) + _sum_e8(res_tr, res_op, "mtm_pes_e8", PRIMARY_FRICTION, lambda r: r["pulse"] <= ctx["mid_pulse"])
    h1_r = int((hv or {}).get("realized_delta_e8", 0)) + _sum_e8(res_tr, res_op, "realized_e8", PRIMARY_FRICTION, lambda r: r["pulse"] <= ctx["mid_pulse"])
    return _h1_h2_dict(ctx["mid_pulse"], h1_m, tot_m - h1_m, h1_p, tot_p - h1_p, h1_r, tot_r - h1_r)

def _eval_1b_row(cid: str, v: dict[str, Any], ctx: dict[str, Any], allow_fallback: bool = True) -> tuple[dict[str, Any], dict[str, Any]]:
    f3_sc = v.get("f3_native") or (v.get("scopes") or {}).get("f3_native") or v; base_s = _extract_1b_scope(f3_sc, ctx["tp_base"]); tr_rec, op_rec, has_rec = _extract_1b_records(v, f3_sc, ctx)
    if has_rec or not allow_fallback:
        sens_e8 = {f: _sum_e8(tr_rec, op_rec, "mtm_e8", f) for f in FRICTIONS}; pes_5, real_5 = _sum_e8(tr_rec, op_rec, "mtm_pes_e8", PRIMARY_FRICTION), _sum_e8(tr_rec, op_rec, "realized_e8", PRIMARY_FRICTION)
        sens = {f: round(sens_e8[f] / E8, 4) for f in FRICTIONS}; mtm_u, real_u, pes_u = sens[PRIMARY_FRICTION], round(real_5 / E8, 4), round(pes_5 / E8, 4)
        liqs_av, neff_av, ee_l, ee_n, tp_cnt, tp_pct = _liq_tp_stats(set(), tr_rec, ctx); hh = _h1_h2_cpe(tr_rec, op_rec, ctx, sens_e8[PRIMARY_FRICTION], pes_5, real_5)
        lstats = _loso_summary(_cpe_loso(tr_rec, op_rec, ctx), mtm_u, real_u, (ee_l, ee_n)); drift = _verify_1b_drift(ctx["f3_trades"], ctx["f3_open"], set(), tr_rec, op_rec)
        trig, op_cnt, res_cnt = len(tr_rec) + len(op_rec), len(op_rec), len(tr_rec); p_liq_res = round(100.0 * liqs_av / res_cnt, 4) if res_cnt > 0 else 0.0
        p_liq_bnds = [round(100.0 * liqs_av / trig, 4), round(100.0 * (liqs_av + op_cnt) / trig, 4)] if trig > 0 else [0.0, 0.0]; beats_be = bool(p_liq_res > PE_BREAKEVEN_PCT)
    else:
        sens, mtm_u, real_u, pes_u = base_s["taker_sensitivity"], base_s["mtm_delta_usd"], base_s["realized_delta_usd"], base_s["mtm_delta_pes_usd"]
        liqs_av, neff_av, tp_cnt, tp_pct, drift = base_s["liqs_avoided"], base_s["n_eff_avoided"], int(base_s.get("tp", 0)), base_s["tp_sac_pct"], base_s["max_abs_drift_e8"]
        lstats = (0, 0, real_u, mtm_u, pes_u, mtm_u, mtm_u, "Global"); trig, op_cnt = int(base_s.get("triggered", 0)), int(base_s.get("open", 0))
        hh = _h1_h2_dict(ctx["mid_pulse"], _usd_to_e8(mtm_u), 0, _usd_to_e8(pes_u), 0, _usd_to_e8(real_u), 0)
        p_liq_res, p_liq_bnds, beats_be = float(base_s.get("p_liq_resolved_pct", 0.0)), list(base_s.get("p_liq_bounds_pct", [0.0, 0.0])), bool(base_s.get("beats_breakeven_47_86", False))
    extra: dict[str, Any] = {"p_liq_resolved_pct": p_liq_res, "p_liq_bounds_pct": p_liq_bnds, "beats_breakeven_47_86": beats_be, "triggered": trig, "liq": liqs_av, "tp": tp_cnt, "open": op_cnt}
    if allow_fallback:
        extra.update({"f3_native": base_s, "f3_tier_expanded": _extract_1b_scope(v.get("f3_tier_expanded") or (v.get("scopes") or {}).get("f3_tier_expanded") or {}, ctx["tp_base"]), "dedup_ex_v2_native": _extract_1b_scope(v.get("dedup_ex_v2_native") or (v.get("scopes") or {}).get("dedup_ex_v2_native") or {}, ctx["tp_base"])})
    return _build_row(cid, "1B", liqs_av, neff_av, tp_cnt, tp_pct, real_u, mtm_u, pes_u, lstats, _extract_v41(v), sens, hh, drift, extra), {"tr_rec": tr_rec, "op_rec": op_rec, "has_rec": has_rec, "params": _extract_params(v, cid, "1B")}

def _pick_eligible_top(rows: list[dict[str, Any]]) -> dict[str, Any] | None:
    elig = [r for r in rows if r["passes_tp_sac_4pct"] and float(r["f3_mtm_delta_usd"]) > 0.0]
    return max(elig, key=lambda r: (float(r["f3_mtm_delta_usd"]), int(r["f3_liqs_avoided"]), -float(r["f3_tp_sac_pct"]))) if elig else None

def _build_combo_veto_plus_1b(cid: str, fam: str, r_veto: dict[str, Any], m_veto: dict[str, Any], r_1b: dict[str, Any], m_1b: dict[str, Any], ctx: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    blk_k, blk_o = m_veto["blk_keys"], m_veto["blk_open"]; res_tr = {k: val for k, val in m_1b["tr_rec"].items() if k not in blk_k}; res_op = {i: val for i, val in m_1b["op_rec"].items() if i not in blk_o}
    gv = m_veto["loso"]["Global"]; vr_e8, vm_e8, vp_e8 = int(gv["realized_delta_e8"]), int(gv["mtm_delta_e8"]), int(gv["mtm_delta_pes_e8"])
    if m_1b["has_rec"]:
        res_m = {f: _sum_e8(res_tr, res_op, "mtm_e8", f) for f in FRICTIONS}; res_p5, res_r5 = _sum_e8(res_tr, res_op, "mtm_pes_e8", PRIMARY_FRICTION), _sum_e8(res_tr, res_op, "realized_e8", PRIMARY_FRICTION)
        drift = _verify_1b_drift(ctx["f3_trades"], ctx["f3_open"], blk_k, res_tr, res_op)
    else:
        res_m = {f: _usd_to_e8(r_1b["taker_sensitivity"][f]) for f in FRICTIONS}; res_p5, res_r5, drift = _usd_to_e8(r_1b["f3_mtm_delta_pes_usd"]), _usd_to_e8(r_1b["f3_realized_delta_usd"]), int(r_1b["max_abs_drift_e8"])
    tot_m = {f: vm_e8 + res_m[f] for f in FRICTIONS}; tot_p5, tot_r5 = vp_e8 + res_p5, vr_e8 + res_r5
    liqs_av, neff_av, ee_l, ee_n, tp_sac, tp_pct = _liq_tp_stats(blk_k, res_tr, ctx); hh = _h1_h2_cpe(res_tr, res_op, ctx, tot_m[PRIMARY_FRICTION], tot_p5, tot_r5, m_veto["h1"])
    tot_m_u, tot_r_u, tot_p_u = round(tot_m[PRIMARY_FRICTION] / E8, 4), round(tot_r5 / E8, 4), round(tot_p5 / E8, 4)
    lstats = _loso_summary(_cpe_loso(res_tr, res_op, ctx, m_veto["loso"]), tot_m_u, tot_r_u, (ee_l, ee_n))
    row = _build_row(cid, fam, liqs_av, neff_av, tp_sac, tp_pct, tot_r_u, tot_m_u, tot_p_u, lstats, (None, None, None, "COMBO_MIXED_V41"), {f: round(tot_m[f] / E8, 4) for f in FRICTIONS}, hh, max(drift, int(r_veto["max_abs_drift_e8"])))
    params = {"operator": f"DEDUP_{fam}_VETO_PLUS_CPE", "components": [r_veto["candidate_id"], r_1b["candidate_id"]], "component_params": {r_veto["candidate_id"]: m_veto["params"], r_1b["candidate_id"]: m_1b["params"]}, "eof_assumption": "NEUTRAL_MARK_AT_EOF", "primary_friction": PRIMARY_FRICTION}
    return row, {"params": params, "residual_1b_mtm_usd": round(res_m[PRIMARY_FRICTION] / E8, 4), "comp_a_mtm": float(r_veto["f3_mtm_delta_usd"]), "comp_b_mtm": float(r_1b["f3_mtm_delta_usd"]), "dedup_skipped_trades": len(set(m_1b["tr_rec"]) & blk_k), "dedup_skipped_open": len(set(m_1b["op_rec"]) & blk_o)}

def _select_preregistered(rows: list[dict[str, Any]], meta: dict[str, dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Select <=6 distinct, SCAR-LOCK-clean, drift=0, TP_Sac<=4%, MTM>0 candidates (zero exceptions)."""
    reasons_map: dict[str, list[str]] = {}; elig: list[dict[str, Any]] = []
    for r in rows:
        cid = r["candidate_id"]; m = meta[cid]; rs: list[str] = []
        if not assert_scar_lock_clean([cid]): rs.append("SCAR_LOCK_VIOLATION")
        if int(r["max_abs_drift_e8"]) != 0: rs.append("NON_ZERO_E8_DRIFT")
        if float(r["f3_tp_sac_pct"]) > 4.0: rs.append("TP_SAC_GT_4PCT")
        if float(r["f3_mtm_delta_usd"]) <= 0.0: rs.append("MTM_DELTA_LE_0")
        if r["family"] in ("1A+1B", "1B+1C"):
            if float(m.get("residual_1b_mtm_usd", 0.0)) <= 0.0: rs.append("COMBO_RESIDUAL_1B_LE_0")
            if float(r["f3_mtm_delta_usd"]) <= max(float(m.get("comp_a_mtm", 0.0)), float(m.get("comp_b_mtm", 0.0))): rs.append("COMBO_NOT_SUPERIOR_TO_COMPONENTS")
        if rs: reasons_map[cid] = rs
        else: elig.append(r)
    rkey = lambda r: (-float(r["f3_mtm_delta_usd"]), -int(r["f3_liqs_avoided"]), float(r["f3_tp_sac_pct"]), r["candidate_id"])
    bf = {fam: sorted([r for r in elig if r["family"] == fam], key=rkey) for fam in ("1A", "1B", "1C", "1A+1B", "1B+1C")}
    order = bf["1A"][:1] + bf["1B"][:2] + bf["1C"][:1] + bf["1A+1B"] + bf["1B+1C"] + bf["1A"][1:] + bf["1C"][1:] + bf["1B"][2:]
    picked: list[dict[str, Any]] = []; seen_ids: set[str] = set(); seen_sigs: set[tuple[Any, ...]] = set()
    for r in order:
        cid = r["candidate_id"]; m = meta[cid]
        if cid in seen_ids: continue
        if len(picked) >= 6: reasons_map[cid] = ["CAP_6_EXCEEDED"]; continue
        if "blk_keys" in m:
            sig: tuple[Any, ...] = ("veto", frozenset(m["blk_keys"]), frozenset(m["blk_open"]))
            if sig in seen_sigs: reasons_map[cid] = ["DUPLICATE_VETO_SIGNATURE"]; continue
            seen_sigs.add(sig)
        seen_ids.add(cid); picked.append(r)
    prereg = [{"rank": idx, "candidate_id": r["candidate_id"], "family": r["family"], "frozen_params": meta[r["candidate_id"]]["params"], "param_sha256": sha256_bytes(canonical_json_bytes(meta[r["candidate_id"]]["params"])), "dev_f3_mtm_delta_usd": r["f3_mtm_delta_usd"], "dev_f3_mtm_delta_pes_usd": r["f3_mtm_delta_pes_usd"], "dev_f3_realized_delta_usd": r["f3_realized_delta_usd"], "dev_f3_liqs_avoided": r["f3_liqs_avoided"], "dev_f3_n_eff_avoided": r["f3_n_eff_avoided"], "dev_f3_tp_sac_pct": r["f3_tp_sac_pct"], "dev_passes_tp_sac_4pct": bool(r["passes_tp_sac_4pct"]), "dev_f3_ex_eden_mtm_usd": r["f3_ex_eden_mtm_usd"], "dev_f3_ex_river_mtm_usd": r["f3_ex_river_mtm_usd"], "dev_loso_min_mtm_usd": r["loso_min_mtm_usd"], "dev_v41_global_mtm_usd": r["v41_global_mtm_usd"], "dev_stability_verdict": r["h1_h2_stability"]["stability_verdict"], "max_abs_drift_e8": r["max_abs_drift_e8"]} for idx, r in enumerate(picked, 1)]
    excluded = [{"candidate_id": r["candidate_id"], "family": r["family"], "f3_tp_sac_pct": r["f3_tp_sac_pct"], "f3_mtm_delta_usd": r["f3_mtm_delta_usd"], "reasons": reasons_map[r["candidate_id"]]} for r in rows if r["candidate_id"] not in seen_ids]
    return prereg, excluded

def _eval_base_on_ctx(res_1a: dict[str, Any], res_1b: dict[str, Any], res_1c: dict[str, Any], ctx: dict[str, Any], allow_1b_fb: bool = True) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], dict[str, dict[str, Any]]]:
    rows_1a: list[dict[str, Any]] = []; rows_1b: list[dict[str, Any]] = []; rows_1c: list[dict[str, Any]] = []; meta: dict[str, dict[str, Any]] = {}
    for fam, res, dst in (("1A", res_1a, rows_1a), ("1C", res_1c, rows_1c)):
        for cid, v in _variant_map(res, CLOSED_VARIANT_CATALOG[fam]).items():
            bk = {_norm_key(k) for k in (v.get("blocked_f3_trade_keys") or v.get("blocked_trade_keys") or ())}
            bo = {int(i) for i in (v.get("blocked_f3_open_indices") or v.get("blocked_open_indices") or ()) if 0 <= int(i) < len(ctx["full_open_key_map"])}
            row, m = _eval_entry_veto_row(cid, fam, bk, bo, ctx, _extract_params(v, cid, fam), _extract_v41(v)); dst.append(row); meta[cid] = m
    for cid, v in _variant_map(res_1b, CLOSED_VARIANT_CATALOG["1B"]).items():
        row, m = _eval_1b_row(cid, v, ctx, allow_fallback=allow_1b_fb); rows_1b.append(row); meta[cid] = m
    return rows_1a, rows_1b, rows_1c, meta

def run_lab_1d(res_1a: dict[str, Any], res_1b: dict[str, Any], res_1c: dict[str, Any], vault_main: Path | str, oos_split_pulse: int | None = DEFAULT_OOS_SPLIT_PULSE, timeline_main: dict[str, Any] | None = None, timeline_65h: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run strict DEV evaluation, admissible combos, blind OOS eval, and <=6 V2 pre-registration."""
    for fam in ("1A", "1B", "1C"):
        if len(CLOSED_VARIANT_CATALOG[fam]) > 4: raise ValueError(f"Closed catalog size > 4 for {fam}")
    vdir = resolve_vault_dir(vault_main); tl = timeline_main if timeline_main is not None else (timeline_65h if timeline_65h is not None else load_minute_timeline(vdir))
    f3_trades = load_arm_trades(vdir, F3_ARMS); f3_open = sorted([p for p in load_latest_state(vdir).get("open_positions", []) if str(p.get("arm")) in F3_ARMS], key=_open_sort_key)
    p_max = int(tl["p_max"]); frozen_split = int(oos_split_pulse) if oos_split_pulse is not None else p_max; mid_pulse = min(p_max, frozen_split) // 2; ts_l, ps_l = tl["ts_ns"], tl["pulses"]
    trade_pulse = {trade_key(t): pulse_for_ts(int(t["signal_ts_ns"]), ts_l, ps_l) for t in f3_trades}; open_pulse = [pulse_for_ts(int(p["entry_ts_ns"]), ts_l, ps_l) for p in f3_open]; full_omap = {_open_sort_key(p): i for i, p in enumerate(f3_open)}
    dev_ctx = _build_seg_ctx([t for t in f3_trades if trade_pulse[trade_key(t)] <= frozen_split], [i for i in range(len(f3_open)) if open_pulse[i] <= frozen_split], f3_open, full_omap, trade_pulse, open_pulse, mid_pulse)
    rows_1a, rows_1b, rows_1c, meta = _eval_base_on_ctx(res_1a, res_1b, res_1c, dev_ctx, allow_1b_fb=True)
    has_oos = p_max > frozen_split; oos_ctx: dict[str, Any] | None = None; oos_meta: dict[str, dict[str, Any]] = {}; oos_by_id: dict[str, dict[str, Any]] = {}
    if has_oos:
        oos_ctx = _build_seg_ctx([t for t in f3_trades if trade_pulse[trade_key(t)] > frozen_split], [i for i in range(len(f3_open)) if open_pulse[i] > frozen_split], f3_open, full_omap, trade_pulse, open_pulse, frozen_split + max(1, (p_max - frozen_split) // 2))
        o1a, o1b, o1c, oos_meta = _eval_base_on_ctx(res_1a, res_1b, res_1c, oos_ctx, allow_1b_fb=False); oos_by_id = {r["candidate_id"]: r for r in (o1a + o1b + o1c)}
        for r in rows_1a + rows_1b + rows_1c: r["blind_oos"] = oos_by_id[r["candidate_id"]]
    combo_rows: list[dict[str, Any]] = []; combos_status: dict[str, Any] = {}; orthogonal_pairs: dict[str, Any] = {}
    for cid, fam, r_left, r_right in (("COMBO_1A_PLUS_1B", "1A+1B", rows_1a, rows_1b), ("COMBO_1B_PLUS_1C", "1B+1C", rows_1c, rows_1b)):
        top_v, top_b = _pick_eligible_top(r_left), _pick_eligible_top(r_right)
        if top_v is not None and top_b is not None:
            crow, cmeta = _build_combo_veto_plus_1b(cid, fam, top_v, meta[top_v["candidate_id"]], top_b, meta[top_b["candidate_id"]], dev_ctx)
            if has_oos and oos_ctx is not None: crow["blind_oos"], _ = _build_combo_veto_plus_1b(cid, fam, oos_by_id[top_v["candidate_id"]], oos_meta[top_v["candidate_id"]], oos_by_id[top_b["candidate_id"]], oos_meta[top_b["candidate_id"]], oos_ctx)
            combo_rows.append(crow); meta[cid] = cmeta; combos_status[cid] = {"status": "EVALUATED", "reason": "ELIGIBLE_COMPONENTS_PASSED_TP_SAC_4PCT_AND_MTM_GT_0", "components": [top_v["candidate_id"], top_b["candidate_id"]]}
            orthogonal_pairs[cid] = {"top_veto": top_v["candidate_id"], "top_1b": top_b["candidate_id"], "residual_1b_mtm_usd": cmeta["residual_1b_mtm_usd"], "dedup_skipped_trades": cmeta["dedup_skipped_trades"], "dedup_skipped_open": cmeta["dedup_skipped_open"], "row": crow}
        else:
            combos_status[cid] = {"status": "SKIPPED", "reason": "COMPONENT_FAILED_TP_SAC_4PCT_OR_MTM_LE_0", "eligible_veto": [r["candidate_id"] for r in r_left if r["passes_tp_sac_4pct"] and float(r["f3_mtm_delta_usd"]) > 0.0], "eligible_1b": [r["candidate_id"] for r in r_right if r["passes_tp_sac_4pct"] and float(r["f3_mtm_delta_usd"]) > 0.0]}
    matrix = rows_1a + rows_1b + rows_1c + combo_rows; scar_clean = assert_scar_lock_clean([r["candidate_id"] for r in matrix], raise_on_fail=True)
    prereg, excluded = _select_preregistered(matrix, meta); k_pre = len(prereg); dev_base = replay_entry_veto_e8(dev_ctx["f3_trades"], set(), dev_ctx["f3_open"], set())
    max_drift = max([int(r["max_abs_drift_e8"]) for r in matrix] + [int(r["blind_oos"]["max_abs_drift_e8"]) for r in matrix if "blind_oos" in r], default=0)
    seg_counts = {s: sum(1 for p in trade_pulse.values() if assign_segment(p, frozen_split) == s) for s in ("TRAIN_DEV", "BLIND_OOS")}
    open_seg = {s: sum(1 for p in open_pulse if assign_segment(p, frozen_split) == s) for s in ("TRAIN_DEV", "BLIND_OOS")}
    out = {
        "lab": "1D", "epistemic_tags": list(EPISTEMIC_TAGS), "max_abs_drift_e8": max_drift, "comparative_matrix": matrix, "preregistered_candidates": prereg, "excluded_from_prereg": excluded, "k_prereg_v2": k_pre, "combos_status": combos_status, "orthogonal_pairs": orthogonal_pairs, "monday_command": MONDAY_COMMAND, "scar_lock_clean": scar_clean,
        "budget_metadata": {"oos_split_pulse_frozen": frozen_split, "blind_oos_window": f"{frozen_split + 1}..{p_max if p_max > frozen_split else 10080}", "m_cum_live": M_CUM_LIVE, "m_cum_research_prev": M_CUM_RESEARCH_PREV, "m_cum_research_new_v2": M_CUM_RESEARCH_NEW_V2, "m_cum_research_dev": M_CUM_RESEARCH, "k_prereg_v2": k_pre, "m_cum_research_blind": M_CUM_RESEARCH + k_pre, "t_crit_alpha01_prev": holm_bonferroni_t_crit(M_CUM_RESEARCH_PREV, 0.01), "t_crit_alpha05_prev": holm_bonferroni_t_crit(M_CUM_RESEARCH_PREV, 0.05), "t_crit_alpha01_dev": holm_bonferroni_t_crit(M_CUM_RESEARCH, 0.01), "t_crit_alpha05_dev": holm_bonferroni_t_crit(M_CUM_RESEARCH, 0.05), "t_crit_alpha01_blind": holm_bonferroni_t_crit(M_CUM_RESEARCH + k_pre, 0.01), "t_crit_alpha05_blind": holm_bonferroni_t_crit(M_CUM_RESEARCH + k_pre, 0.05), "monday_command": MONDAY_COMMAND},
        "guardrails": {"scar_lock_clean": scar_clean, "closed_catalog_sizes": {f: len(CLOSED_VARIANT_CATALOG[f]) for f in ("1A", "1B", "1C")}, "max_abs_drift_e8": max_drift, "k_prereg_le_6": k_pre <= 6, "nan_inf_clean": True},
        "baseline_f3": {"trades_base": dev_base["trades_base"], "liqs_base": dev_base["liqs_base"], "n_eff_base": dev_base["n_eff_base"], "tp_base": dev_base["tp_base"], "open_count": len(dev_ctx["f3_open"]), "full_trades_total": len(f3_trades), "full_open_count": len(f3_open), "p_min": int(tl["p_min"]), "p_max": p_max, "oos_split_pulse": frozen_split, "mid_pulse": mid_pulse, "segment_counts": seg_counts, "open_segment_counts": open_seg},
    }
    assert_no_nan_inf(out); return out
