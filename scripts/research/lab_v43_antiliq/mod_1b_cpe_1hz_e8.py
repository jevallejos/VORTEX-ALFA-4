"""Lab 1B: Delta 65.1h->72.0h census and strictly causal CPE-1Hz E8 simulator."""

from __future__ import annotations

import bisect
import json
from pathlib import Path
from typing import Any

if __package__: from . import common_antiliq as ca
else: import common_antiliq as ca

RULE_IDS: tuple[str, ...] = ("NO_PE", "BLIND_PE_945", "CPE_L1_COLLAPSE", "CPE_COMBO_L1_FLOW", "CPE_DEAD_BOUNCE_945")
FRICTION_TIERS: tuple[tuple[str, int], ...] = (("taker_0", 55), ("taker_5", 105), ("taker_10", 155))
DEAD_BOUNCE_MAX_BPS: float = 120.0
DEAD_BOUNCE_GRID_BPS: tuple[float, ...] = (80.0, 120.0, 160.0, 200.0)
METRICS_K0: tuple[str, ...] = ("adverse_l1_collapse_ratio", "adverse_delta_mid_60s_bps", "adverse_ofi_60s", "adverse_ofi_30s", "adverse_ofi_15s", "max_bounce_before_945_bps")
_FROZEN_PARAMS: dict[str, dict[str, float]] = {
    "NO_PE": {}, "BLIND_PE_945": {"near_liq_mae_bps": ca.NEAR_LIQ_10PCT_MAE_BPS},
    "CPE_L1_COLLAPSE": {"adverse_l1_collapse_ratio_max": 0.05},
    "CPE_COMBO_L1_FLOW": {"adverse_l1_collapse_ratio_max": 0.05, "adverse_ofi_60s_min": 0.25, "adverse_delta_mid_60s_bps_min": 100.0},
    "CPE_DEAD_BOUNCE_945": {"max_bounce_before_945_bps_max": DEAD_BOUNCE_MAX_BPS, "bounce_cross_bps": -500.0, "adverse_l1_collapse_ratio_max": 0.15, "adverse_ofi_30s_min": 0.20, "adverse_ofi_15s_min": 0.20},
}


def compute_causal_bounce_before_945(
    side: str, entry_px_e8: int, entry_ts_ns: int, trigger_ts_ns: int,
    samples: list[dict[str, Any]], sym_mids_e8: list[int] | None = None,
    ts_list: list[int] | None = None, trigger_mark_e8: int = 0,
) -> tuple[float, bool]:
    """Compute strictly causal max bounce (bps) after crossing -500 bps prior to trigger."""
    if side not in ("Long", "Short"): raise ValueError(f"Invalid side: {side!r}")
    if int(entry_px_e8) <= 0: return (0.0, False)
    ep, trig_ns, ent_ns = int(entry_px_e8), int(trigger_ts_ns), int(entry_ts_ns)
    cutoff_sec, entry_sec = trig_ns // ca.NS_PER_SEC, (ent_ns // ca.NS_PER_SEC if ent_ns > 0 else 0)
    valid = sorted((s for s in samples if int(s["sec_epoch"]) <= cutoff_sec and (ent_ns <= 0 or int(s["sec_epoch"]) >= entry_sec)), key=lambda s: int(s["sec_epoch"]))
    prices: list[int] = []
    if sym_mids_e8 is not None and ts_list:
        upper_ts = min(int(valid[0]["sec_epoch"]) * ca.NS_PER_SEC if valid else trig_ns, trig_ns)
        lo, hi = bisect.bisect_left(ts_list, ent_ns), min(ca.strict_prev_idx(upper_ts, ts_list) + 1, len(sym_mids_e8))
        prices.extend(int(sym_mids_e8[i]) for i in range(lo, max(lo, hi)) if int(sym_mids_e8[i]) > 0)
    prices.extend(px for s in valid for px in [int(s.get("mid_e8") or s.get("mark_e8") or 0)] if px > 0)
    if not prices and int(trigger_mark_e8) > 0: prices.append(int(trigger_mark_e8))
    crossed_500, worst_ret, max_bounce = False, 0.0, 0.0
    for px in prices:
        ret_bps = ((px - ep) if side == "Long" else (ep - px)) / float(ep) * 10000.0
        if not crossed_500:
            if ret_bps <= -500.0: crossed_500, worst_ret = True, ret_bps
        else:
            if ret_bps < worst_ret: worst_ret = ret_bps
            bounce = ret_bps - worst_ret
            if bounce > max_bounce: max_bounce = bounce
    return (round(max_bounce, 4), crossed_500)


def _window_ofi(ws: list[dict[str, Any]], side: str) -> float:
    sb, ss = sum(int(s["buy_vol_1s_e8"]) for s in ws), sum(int(s["sell_vol_1s_e8"]) for s in ws)
    return (((ss - sb) if side == "Long" else (sb - ss)) / float(sb + ss)) if (sb + ss) > 0 else 0.0


def _window_dmid_bps(ws: list[dict[str, Any]], side: str) -> float:
    if not ws: return 0.0
    m0 = int(ws[0].get("mid_e8") or ws[0].get("mark_e8") or 0)
    m1 = int(ws[-1].get("mid_e8") or ws[-1].get("mark_e8") or 0)
    return (((m0 - m1) if side == "Long" else (m1 - m0)) / float(m0) * 10000.0) if m0 > 0 else 0.0


def extract_bb_features(
    samples: list[dict[str, Any]], side: str, ts_ns: int, entry_px_e8: int = 0,
    entry_ts_ns: int = 0, sym_mids_e8: list[int] | None = None,
    ts_list: list[int] | None = None, trigger_mark_e8: int = 0,
) -> dict[str, Any]:
    """Extract strictly causal 1 Hz microstructure and pre-945 bounce features."""
    if side not in ("Long", "Short"): raise ValueError(f"Invalid side: {side!r}")
    cutoff_sec = int(ts_ns) // ca.NS_PER_SEC
    valid = sorted((s for s in samples if int(s["sec_epoch"]) <= cutoff_sec), key=lambda s: int(s["sec_epoch"]))
    w30 = [s for s in valid if int(s["sec_epoch"]) > cutoff_sec - 30]
    w15 = [s for s in valid if int(s["sec_epoch"]) > cutoff_sec - 15]
    l1_key = "bid_l1_e8" if side == "Long" else "ask_l1_e8"
    l1_peak = max((int(s[l1_key]) for s in valid), default=0)
    l1_now = int(valid[-1][l1_key]) if valid else 0
    bounce_bps, crossed_500 = compute_causal_bounce_before_945(side, entry_px_e8, entry_ts_ns, ts_ns, valid, sym_mids_e8, ts_list, trigger_mark_e8)
    return {
        "future_samples_dropped": len(samples) - len(valid), "n_valid_samples": len(valid),
        "adverse_l1_collapse_ratio": (float(l1_now) / float(l1_peak)) if l1_peak > 0 else 1.0,
        "adverse_delta_mid_60s_bps": _window_dmid_bps(valid, side), "adverse_ofi_60s": _window_ofi(valid, side),
        "adverse_ofi_30s": _window_ofi(w30, side), "adverse_ofi_15s": _window_ofi(w15, side),
        "adverse_delta_mid_30s_bps": _window_dmid_bps(w30, side),
        "max_bounce_before_945_bps": bounce_bps, "crossed_500_causally": crossed_500,
    }


def eval_cpe_rule(rule_id: str, feat: dict[str, Any], dead_bounce_max_bps: float = DEAD_BOUNCE_MAX_BPS) -> bool:
    """Evaluate a CPE rule strictly from causal feature dict."""
    if rule_id not in RULE_IDS: raise ValueError(f"Unknown or forbidden rule_id: {rule_id!r}")
    if rule_id == "NO_PE": return False
    if rule_id == "BLIND_PE_945": return True
    l1 = float(feat["adverse_l1_collapse_ratio"])
    if rule_id == "CPE_L1_COLLAPSE": return l1 <= 0.05
    if rule_id == "CPE_COMBO_L1_FLOW": return l1 <= 0.05 and (float(feat["adverse_ofi_60s"]) >= 0.25 or float(feat["adverse_delta_mid_60s_bps"]) >= 100.0)
    return float(feat.get("max_bounce_before_945_bps", 0.0)) <= float(dead_bounce_max_bps) and (
        l1 <= 0.15 or (float(feat.get("adverse_ofi_30s", 0.0)) >= 0.20 and float(feat.get("adverse_ofi_15s", 0.0)) >= 0.20)
    )


def _stream_blackboxes(vault_dir: Path, arms: tuple[str, ...]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    bbs: list[dict[str, Any]] = []; near_arm: dict[str, int] = {}; iso_arm: dict[str, int] = {}; bad = 0
    for arm in arms:
        ep = vault_dir / ca.ARM_DIR_BY_NAME.get(arm, arm) / "events.jsonl"
        if not ep.exists(): continue
        with ep.open("r", encoding="utf-8") as fh:
            for ln in fh:
                if not ln.strip(): continue
                try: obj = json.loads(ln)
                except json.JSONDecodeError: bad += 1; continue
                if obj.get("event_type") == "flight_blackbox_60s":
                    if obj.get("trigger") == "near_liq_10pct": near_arm[arm] = near_arm.get(arm, 0) + 1; bbs.append(obj)
                    elif obj.get("trigger") == "isolated_liquidation": iso_arm[arm] = iso_arm.get(arm, 0) + 1
    bbs.sort(key=lambda b: (int(b["ts_ns"]), str(b["arm"]), str(b["tier"]), str(b["symbol"]), str(b["side"])))
    return bbs, {"near_liq_10pct_total": sum(near_arm.values()), "isolated_liq_total": sum(iso_arm.values()), "near_by_arm": near_arm, "iso_by_arm": iso_arm, "malformed_eof_lines_skipped": bad}


def _build_record(bb: dict[str, Any], trade: dict[str, Any] | None, op: dict[str, Any] | None, open_idx: int | None, is_nat: bool, tl: dict[str, Any]) -> dict[str, Any]:
    ts, exit_px = int(bb["ts_ns"]), int(bb["mark_px_e8"])
    pulse, sym_mids, ts_list = ca.pulse_for_ts(ts, tl["ts_ns"], tl["pulses"]), tl["mid_e8"].get(str(bb["symbol"])), tl["ts_ns"]
    if trade is not None:
        if int(trade["drift_e8"]) != 0: raise ValueError(f"Non-zero trade drift_e8: {trade['drift_e8']}")
        ep, q, fin, side, bnet = int(trade["entry_px_e8"]), int(trade["qty_e8"]), int(trade["fee_in_e8"]), str(trade["side"]), int(trade["net_e8"])
        ets = int(trade.get("first_fill_ts_ns") or trade.get("entry_ts_ns") or 0)
        feat = extract_bb_features(bb["samples"], str(bb["side"]), ts, ep, ets, sym_mids, ts_list, exit_px)
        early = {fn: ca.compute_early_close_e8(side, q, ep, exit_px, fin, 0, bx)["net_e8"] for fn, bx in FRICTION_TIERS}
        return {"kind": "CLOSED", "is_native": is_nat, "arm": str(trade["arm"]), "tier": str(trade["tier"]), "trade_id": int(trade["trade_id"]), "open_idx": None, "uid": f"C|{trade['arm']}|{trade['tier']}|{trade['trade_id']}", "symbol": str(trade["symbol"]), "side": side, "ts_ns": ts, "pulse": pulse, "exit_reason": str(trade["exit_reason"]), "feat": feat, "base_net_e8": bnet, "early_net_e8": early, "deltas_e8": {fn: {"opt": early[fn] - bnet, "neu": early[fn] - bnet, "pes": early[fn] - bnet} for fn, _ in FRICTION_TIERS}}
    assert op is not None
    ep, q, side, ets = int(op["entry_px_e8"]), int(op["qty_e8"]), str(op["side"]), int(op.get("entry_ts_ns") or 0)
    feat = extract_bb_features(bb["samples"], str(bb["side"]), ts, ep, ets, sym_mids, ts_list, exit_px)
    cens = ca.open_position_censor_e8(op)
    early = {fn: ca.compute_early_close_e8(side, q, ep, exit_px, cens["fee_in_e8"], 0, bx)["net_e8"] for fn, bx in FRICTION_TIERS}
    deltas = {}
    for fn, _ in FRICTION_TIERS:
        do, dn, dp = early[fn] - cens["scen_opt"], early[fn] - cens["scen_neu"], early[fn] - cens["scen_pes"]
        if not (do >= dn >= dp): raise ValueError("Monotonic delta invariant violated")
        deltas[fn] = {"opt": do, "neu": dn, "pes": dp}
    return {"kind": "CENSORED_OPEN", "is_native": is_nat, "arm": str(op["arm"]), "tier": str(op["tier"]), "trade_id": int(open_idx if open_idx is not None else -1), "open_idx": open_idx, "uid": f"O|{id(op)}", "symbol": str(op["symbol"]), "side": side, "ts_ns": ts, "pulse": pulse, "exit_reason": "CENSORED_OPEN", "feat": feat, "cens": cens, "early_net_e8": early, "deltas_e8": deltas}


def _compute_delta_65h_to_72h(tl: dict[str, Any], all_trades: list[dict[str, Any]], open_pos: list[dict[str, Any]], split_pulse: int = 3909, target_pulse: int = 4320) -> dict[str, Any]:
    pulses, ts_ns = tl["pulses"], tl["ts_ns"]
    ts_eof = int(ts_ns[-1]) if ts_ns else 0
    ts_4320 = int(ts_ns[pulses.index(target_pulse)]) if target_pulse in pulses else ts_eof
    ts_3909 = int(ts_ns[pulses.index(split_pulse)]) if split_pulse in pulses else ts_eof
    ts_2243 = int(ts_ns[pulses.index(2243)]) if 2243 in pulses else 0
    liqs = [t for t in all_trades if t.get("exit_reason") == "IsolatedLiquidation"]
    cohorts: dict[str, tuple[str, ...] | None] = {"All-11": None, "dedup_ex_v2": ca.DEDUP_EX_V2_CF_ARMS, "F3": ca.F3_ARMS, "M1FortressV3": ("M1FortressV3",), "M4FortressV3": ("M4FortressV3",)}
    def _sub(arms: tuple[str, ...] | None, max_ts: int | None = None) -> list[dict[str, Any]]:
        return [t for t in liqs if (arms is None or t["arm"] in arms) and (max_ts is None or int(t["close_ts_ns"]) <= max_ts)]
    liqs_by_cohort = {cn: {"le_3909": len(s0), "delta_3910_4320": len(s1) - len(s0), "le_4320": len(s1), "full_eof": len(sf), "gt_4320": len(sf) - len(s1)} for cn, ar in cohorts.items() for s0, s1, sf in [(_sub(ar, ts_3909), _sub(ar, ts_4320), _sub(ar, None))]}
    def _classify(sub: list[dict[str, Any]]) -> dict[str, int]:
        pre = post = calm = 0
        for t in sub:
            if t["symbol"] == "EDENUSDT":
                sp = int(t["signal_pulse"]) if t.get("signal_pulse") is not None else ca.pulse_for_ts(int(t["signal_ts_ns"]), ts_ns, pulses)
                if sp <= 2243: pre += 1
                else: post += 1
            else: calm += 1
        return {"EDEN_PRE_RELEASE": pre, "EDEN_POST_RELEASE": post, "NON_EDEN_CALM_SWAN": calm, "total": len(sub)}
    cls_arms = ("All-11", "dedup_ex_v2", "F3")
    liq_cls = {"le_4320": {c: _classify(_sub(cohorts[c], ts_4320)) for c in cls_arms}, "full_eof": {c: _classify(_sub(cohorts[c], None)) for c in cls_arms}}
    def _neff(sub: list[dict[str, Any]], ex_eden: bool = False) -> int:
        return len(ca.cluster_independent_events([t for t in sub if not ex_eden or t["symbol"] != "EDENUSDT"]))
    n_eff = {cn: {
        "global": {"le_3909": _neff(s0), "delta_3910_4320": _neff(s1) - _neff(s0), "le_4320": _neff(s1), "full_eof": _neff(sf)},
        "ex_eden": {"le_3909": _neff(s0, True), "delta_3910_4320": _neff(s1, True) - _neff(s0, True), "le_4320": _neff(s1, True), "full_eof": _neff(sf, True)},
    } for cn in cls_arms for s0, s1, sf in [(_sub(cohorts[cn], ts_3909), _sub(cohorts[cn], ts_4320), _sub(cohorts[cn], None))]}
    total_open = f3_open = sum_upnl_e8 = 0; by_ss: dict[str, int] = {}; min_dliq: float | None = None
    for p in open_pos:
        mk, lq, side = int(p.get("mark_px_e8", 0)), int(p.get("liq_px_e8", 0)), str(p.get("side", ""))
        if mk <= 0 or lq <= 0 or side not in ("Long", "Short"): continue
        dliq = ((lq - mk) / float(mk) * 100.0) if side == "Short" else ((mk - lq) / float(mk) * 100.0)
        if dliq < 12.0:
            total_open += 1; f3_open += int(p["arm"] in ca.F3_ARMS)
            k_ss = f"{p['symbol']}_{side}"; by_ss[k_ss] = by_ss.get(k_ss, 0) + 1
            sum_upnl_e8 += int(p.get("upnl_e8", 0)); min_dliq = dliq if min_dliq is None else min(min_dliq, dliq)
    return {
        "split_pulse": split_pulse, "target_pulse": target_pulse, "pulse_eof": int(tl["p_max"]),
        "ts_3909": ts_3909, "ts_3909_utc": ca.ns_to_iso_utc(ts_3909) if ts_3909 > 0 else "",
        "ts_4320": ts_4320, "ts_4320_utc": ca.ns_to_iso_utc(ts_4320) if ts_4320 > 0 else "",
        "ts_eof": ts_eof, "ts_eof_utc": ca.ns_to_iso_utc(ts_eof) if ts_eof > 0 else "",
        "ts_2243": ts_2243, "ts_2243_utc": ca.ns_to_iso_utc(ts_2243) if ts_2243 > 0 else "",
        "liqs_by_cohort": liqs_by_cohort, "liq_classification": liq_cls, "n_eff": n_eff,
        "eof_open_dliq_lt12": {"total_open": total_open, "f3_open": f3_open, "by_symbol_side": by_ss, "sum_upnl_usd": ca.e8_to_usd(sum_upnl_e8), "min_dliq_pct": round(min_dliq, 4) if min_dliq is not None else None},
    }


def _eval_dataset(records: list[dict[str, Any]], rule_id: str, dead_bounce_max_bps: float = DEAD_BOUNCE_MAX_BPS) -> dict[str, Any]:
    trig = [r for r in records if eval_cpe_rule(rule_id, r["feat"], dead_bounce_max_bps)]
    liq = sum(1 for r in trig if r["kind"] == "CLOSED" and r["exit_reason"] == "IsolatedLiquidation")
    tp = sum(1 for r in trig if r["kind"] == "CLOSED" and r["exit_reason"] == "TakeProfitSv")
    other = sum(1 for r in trig if r["kind"] == "CLOSED" and r["exit_reason"] not in ("IsolatedLiquidation", "TakeProfitSv"))
    opn = sum(1 for r in trig if r["kind"] == "CENSORED_OPEN"); res, tot = liq + tp + other, liq + tp + other + opn
    trig_uids = {r["uid"] for r in trig}; friction: dict[str, Any] = {}; max_drift = 0
    for fn, _ in FRICTION_TIERS:
        do = dn = dp = dr = 0; wb: dict[tuple[str, str], int] = {}; rb: dict[tuple[str, str], int] = {}; wc: dict[tuple[str, str], int] = {}; rc: dict[tuple[str, str], int] = {}; wbr: dict[tuple[str, str], int] = {}; rbr: dict[tuple[str, str], int] = {}; wcr: dict[tuple[str, str], int] = {}; rcr: dict[tuple[str, str], int] = {}
        for r in records:
            at = (r["arm"], r["tier"]); icap = ca.INIT_CAP_E8.get(at[1], 100 * ca.E8)
            for d in (wb, wc, wbr, wcr): d.setdefault(at, icap)
            for d in (rb, rc, rbr, rcr): d.setdefault(at, 0)
            bn = r["base_net_e8"] if r["kind"] == "CLOSED" else r["cens"]["scen_neu"]; bn_r = r["base_net_e8"] if r["kind"] == "CLOSED" else 0
            is_t = r["uid"] in trig_uids; cn, cn_r = (r["early_net_e8"][fn], r["early_net_e8"][fn]) if is_t else (bn, bn_r)
            wb[at] += bn; rb[at] += bn; wc[at] += cn; rc[at] += cn; wbr[at] += bn_r; rbr[at] += bn_r; wcr[at] += cn_r; rcr[at] += cn_r
            max_drift = max(max_drift, abs(ca.check_e8_drift(icap, wb[at], 0, rb[at])), abs(ca.check_e8_drift(icap, wc[at], 0, rc[at])), abs(ca.check_e8_drift(icap, wbr[at], 0, rbr[at])), abs(ca.check_e8_drift(icap, wcr[at], 0, rcr[at])))
            if is_t: do += r["deltas_e8"][fn]["opt"]; dn += r["deltas_e8"][fn]["neu"]; dp += r["deltas_e8"][fn]["pes"]; dr += cn_r - bn_r
        friction[fn] = {"delta_opt_e8": do, "delta_neu_e8": dn, "delta_pes_e8": dp, "delta_realized_e8": dr, "delta_opt_usd": ca.e8_to_usd(do), "delta_neu_usd": ca.e8_to_usd(dn), "delta_pes_usd": ca.e8_to_usd(dp), "delta_realized_usd": ca.e8_to_usd(dr)}
    p5 = friction[ca.PRIMARY_FRICTION]
    return {
        "n_candidates": len(records), "triggered": tot, "liq": liq, "tp": tp, "other": other, "open": opn, "resolved": res, "liqs_avoided": liq,
        "p_liq_resolved_pct": round(100.0 * liq / res, 4) if res > 0 else 0.0,
        "p_liq_bounds_pct": [round(100.0 * liq / tot, 2), round(100.0 * (liq + opn) / tot, 2)] if tot > 0 else [0.0, 0.0],
        "beats_breakeven_47_86": bool(res > 0 and (100.0 * liq / res) > ca.PE_BREAKEVEN_PCT),
        "triggered_n_eff": len(ca.cluster_independent_events(trig, ts_key="ts_ns")),
        "delta_opt_e8": p5["delta_opt_e8"], "delta_neu_e8": p5["delta_neu_e8"], "delta_pes_e8": p5["delta_pes_e8"], "delta_realized_e8": p5["delta_realized_e8"],
        "delta_opt_usd": p5["delta_opt_usd"], "delta_neu_usd": p5["delta_neu_usd"], "delta_pes_usd": p5["delta_pes_usd"], "delta_realized_usd": p5["delta_realized_usd"],
        "friction": friction, "max_abs_drift_e8": max_drift,
    }


def _compute_deciles(records: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = {}; n = len(records)
    for m in METRICS_K0:
        sr = sorted(records, key=lambda r: float(r["feat"][m]))
        out[m] = [{
            "decile": d + 1, "n": len(ch), "min": round(min(float(r["feat"][m]) for r in ch), 4) if ch else 0.0,
            "max": round(max(float(r["feat"][m]) for r in ch), 4) if ch else 0.0, "mean": round(sum(float(r["feat"][m]) for r in ch) / len(ch), 4) if ch else 0.0,
            "liq": ev["liq"], "tp": ev["tp"], "other": ev["other"], "open": ev["open"],
            "p_liq_resolved_pct": ev["p_liq_resolved_pct"], "p_liq_bounds_pct": ev["p_liq_bounds_pct"],
            "beats_breakeven_47_86": ev["beats_breakeven_47_86"], "delta_neu_usd": ev["delta_neu_usd"], "delta_realized_usd": ev["delta_realized_usd"],
        } for d in range(10) for ch in [sr[(n * d) // 10:(n * (d + 1)) // 10]] for ev in [_eval_dataset(ch, "BLIND_PE_945")]]
    return out


def run_lab_1b(vault_main: Path, repo_root: Path | None = None, oos_split_pulse: int | None = ca.DEFAULT_OOS_SPLIT_PULSE, timeline_main: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run Lab 1B delta analysis and strictly causal CPE-1Hz E8 counterfactual simulation."""
    ca.assert_scar_lock_clean(ca.CLOSED_VARIANT_CATALOG["1B"], raise_on_fail=True); ca.assert_scar_lock_clean(RULE_IDS, raise_on_fail=True)
    vdir = ca.resolve_vault_dir(vault_main); tl = timeline_main if timeline_main is not None else ca.load_minute_timeline(vdir)
    ls, all_arms = ca.load_latest_state(vdir), tuple(ca.ARM_DIR_BY_NAME.keys())
    all_trades, open_pos = ca.load_arm_trades(vdir, all_arms), list(ls["open_positions"])
    f3_open = sorted([p for p in open_pos if p["arm"] in ca.F3_ARMS], key=lambda p: (int(p["entry_ts_ns"]), str(p["arm"]), str(p["tier"]), str(p["symbol"]), str(p["side"]), int(p["entry_px_e8"])))
    f3_idx_map = {id(p): i for i, p in enumerate(f3_open)}; all_bbs, bb_stats = _stream_blackboxes(vdir, all_arms)
    cf_bbs, cf_trades, cf_open = [b for b in all_bbs if b["arm"] in ca.CF_M1M4_ARMS], [t for t in all_trades if t["arm"] in ca.CF_M1M4_ARMS], [p for p in open_pos if p["arm"] in ca.CF_M1M4_ARMS]
    nat_map: dict[tuple[Any, ...], dict[str, Any]] = {}; unmatched = 0
    for bb in cf_bbs:
        ts, ep, k4 = int(bb["ts_ns"]), int(bb["entry_px_e8"]), (bb["arm"], bb["tier"], bb["symbol"], bb["side"])
        tm = [t for t in cf_trades if (t["arm"], t["tier"], t["symbol"], t["side"]) == k4 and int(t.get("first_fill_ts_ns") or t.get("entry_ts_ns") or 0) <= ts <= int(t["close_ts_ns"]) and abs(int(t["entry_px_e8"]) - ep) / max(1, ep) <= 0.002]
        if tm:
            pk = ("C", ca.trade_key(tm[0]))
            if pk not in nat_map: nat_map[pk] = _build_record(bb, tm[0], None, None, True, tl)
            continue
        om = [p for p in cf_open if (p["arm"], p["tier"], p["symbol"], p["side"]) == k4 and int(p["entry_ts_ns"]) <= ts and abs(int(p["entry_px_e8"]) - ep) / max(1, ep) <= 0.002]
        if om:
            pk = ("O", id(om[0]))
            if pk not in nat_map: nat_map[pk] = _build_record(bb, None, om[0], f3_idx_map.get(id(om[0])), True, tl)
            continue
        unmatched += 1
    f3_trades = [t for t in cf_trades if t["arm"] in ca.F3_ARMS and float(t.get("mae_bps", 0.0)) >= ca.NEAR_LIQ_10PCT_MAE_BPS]
    exp_best: dict[tuple[Any, ...], tuple[bool, float, dict[str, Any], dict[str, Any] | None, dict[str, Any] | None, int | None]] = {}
    for bb in [b for b in cf_bbs if b["arm"] in ca.F3_ARMS]:
        ts, ep, k3 = int(bb["ts_ns"]), int(bb["entry_px_e8"]), (bb["arm"], bb["symbol"], bb["side"])
        for t in f3_trades:
            if (t["arm"], t["symbol"], t["side"]) == k3 and int(t.get("first_fill_ts_ns") or t.get("entry_ts_ns") or 0) <= ts <= int(t["close_ts_ns"]):
                rel = abs(int(t["entry_px_e8"]) - ep) / max(1, ep); is_nat, pk = (t["tier"] == bb["tier"] and rel <= 0.002), ("C", ca.trade_key(t))
                if pk not in exp_best or (is_nat and not exp_best[pk][0]) or (is_nat == exp_best[pk][0] and rel < exp_best[pk][1]): exp_best[pk] = (is_nat, rel, bb, t, None, None)
        for oi, op in enumerate(f3_open):
            if (op["arm"], op["symbol"], op["side"]) == k3 and int(op["entry_ts_ns"]) <= ts:
                rel = abs(int(op["entry_px_e8"]) - ep) / max(1, ep); is_nat, pk = (op["tier"] == bb["tier"] and rel <= 0.002), ("O", oi)
                if pk not in exp_best or (is_nat and not exp_best[pk][0]) or (is_nat == exp_best[pk][0] and rel < exp_best[pk][1]): exp_best[pk] = (is_nat, rel, bb, None, op, oi)
    f3_exp = [_build_record(v[2], v[3], v[4], v[5], v[0], tl) for v in sorted(exp_best.values(), key=lambda x: int(x[2]["ts_ns"]))]
    all_nat = sorted(nat_map.values(), key=lambda r: (r["ts_ns"], r["arm"], r["tier"], r["symbol"]))
    ds_map = {
        "f3_native": [r for r in all_nat if r["arm"] in ca.F3_ARMS], "f3_tier_expanded": f3_exp,
        "dedup_ex_v2_native": [r for r in all_nat if r["arm"] in ca.DEDUP_EX_V2_CF_ARMS], "all_cf_native": all_nat,
        "f3_ex_eden_native": [r for r in all_nat if r["arm"] in ca.F3_ARMS and r["symbol"] != "EDENUSDT"],
        "f3_tier_expanded_ex_eden": [r for r in f3_exp if r["symbol"] != "EDENUSDT"],
        "dedup_ex_v2_ex_eden_native": [r for r in all_nat if r["arm"] in ca.DEDUP_EX_V2_CF_ARMS and r["symbol"] != "EDENUSDT"],
    }
    rules_out: dict[str, Any] = {}; max_drift = 0
    for rid in RULE_IDS:
        ro: dict[str, Any] = {"frozen_params": dict(_FROZEN_PARAMS[rid]), **{dn: _eval_dataset(recs, rid) for dn, recs in ds_map.items()}}
        max_drift = max(max_drift, *(ro[dn]["max_abs_drift_e8"] for dn in ds_map))
        ro["f3_segments"] = {"FULL": ro["f3_tier_expanded"], **{seg: _eval_dataset([r for r in f3_exp if ca.assign_segment(r["pulse"], oos_split_pulse) == seg], rid) for seg in ("TRAIN_DEV", "BLIND_OOS")}}
        ro["f3_segments_native"] = {"FULL": ro["f3_native"], **{seg: _eval_dataset([r for r in ds_map["f3_native"] if ca.assign_segment(r["pulse"], oos_split_pulse) == seg], rid) for seg in ("TRAIN_DEV", "BLIND_OOS")}}
        td, od = {}, {}
        for r in f3_exp:
            if not eval_cpe_rule(rid, r["feat"]): continue
            common = {k: r[k] for k in ("arm", "tier", "symbol", "side", "ts_ns", "pulse", "early_net_e8", "deltas_e8")}
            if r["kind"] == "CLOSED": td[f"{r['arm']}|{r['tier']}|{r['trade_id']}"] = {**common, "trade_id": r["trade_id"], "exit_reason": r["exit_reason"], "base_net_e8": r["base_net_e8"]}
            else: od[str(r["open_idx"])] = {**common, "open_idx": r["open_idx"], "cens": r["cens"]}
        ro["triggered_f3_trade_deltas_e8"], ro["triggered_f3_open_deltas_e8"] = td, od
        rules_out[rid] = ro
    sens = {str(int(thr)): {"threshold_bps": float(thr), **{dn: _eval_dataset(ds_map[dn], "CPE_DEAD_BOUNCE_945", thr) for dn in ("f3_native", "f3_tier_expanded", "dedup_ex_v2_native")}} for thr in DEAD_BOUNCE_GRID_BPS}
    delta_72 = _compute_delta_65h_to_72h(tl, all_trades, open_pos)
    near_le_3909 = sum(1 for b in all_bbs if int(b["ts_ns"]) <= delta_72["ts_3909"])
    out = {
        "epistemic_tags": list(ca.EPISTEMIC_TAGS[:3]), "delta_65h_to_72h": delta_72,
        "rust_v43_parity_note": "1B simulation operates on inter-tier deduplicated flight_blackbox_60s events, whereas Rust V4.3 will read each position's per-position 60s ring buffer directly (no tier-blind dedup); f3_tier_expanded projects cross-tier parity.",
        "blackbox_census": {**bb_stats, "near_le_3909": near_le_3909, "near_gt_3909": len(all_bbs) - near_le_3909, "cf_near_liq_total": len(cf_bbs), "unmatched_cf_near_liq": unmatched, "future_samples_dropped_total": sum(r["feat"]["future_samples_dropped"] for r in all_nat + f3_exp), "f3_native_total": len(ds_map["f3_native"]), "f3_tier_expanded_total": len(f3_exp)},
        "rules": rules_out, "dead_bounce_sensitivity_k0": sens,
        "deciles_k0": {"dedup_ex_v2_native": _compute_deciles(ds_map["dedup_ex_v2_native"]), "all_cf_native": _compute_deciles(ds_map["all_cf_native"])},
        "max_abs_drift_e8": max_drift,
    }
    ca.assert_no_nan_inf(out)
    return out


if __name__ == "__main__":
    res = run_lab_1b(Path("data_local/audit_v421_72h/vault_v4_168h"))
    print(json.dumps({"max_abs_drift_e8": res["max_abs_drift_e8"], "census": res["blackbox_census"]}, indent=2))
