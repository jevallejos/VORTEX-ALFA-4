"""Module B: 89h Short-Wave Resolution, 0-96h Liquidation Census, n_eff & Aftershocks."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone

from scripts.research.lab_v421_96h import ARMS_ORDER, COHORT_ARMS, PREREG_OOS_SPLIT_PULSE, TIERS_ORDER, count_non_finite

_NS_HOUR, _NEFF_GAP_NS = 3_600_000_000_000.0, 1_800_000_000_000
_FATE_COLS = (
    ("TakeProfitSv_Normal", "tp_normal"), ("TakeProfitSv_BreakevenDecay", "tp_bedec"),
    ("IsolatedLiquidation", "isolated_liq"), ("PruneEmergency", "prune_emergency"),
    ("CycleFlush", "cycle_flush"), ("OtherClosed", "other_closed"), ("StillOpen", "still_open"),
)
_FATE_TO_COL, _WAVE_COHORTS = dict(_FATE_COLS), ("All-11", "F3", "M3", "CycleV1", "CycleV2", "Ref")


def _pct(num: int, den: int) -> float:
    return (100.0 * num / den) if den > 0 else 0.0

def _quantile(vals: list[float], q: float) -> float:
    if not vals:
        return 0.0
    pos = q * (len(vals) - 1)
    lo = int(pos)
    return vals[lo] + (pos - lo) * (vals[min(lo + 1, len(vals) - 1)] - vals[lo])

def _utc_str(ts_ns: int) -> str:
    return datetime.fromtimestamp(ts_ns / 1e9, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

def _classify_closed_fate(trade: dict) -> str:
    reason = trade["close_reason"]
    if reason == "TakeProfitSv":
        return "TakeProfitSv_BreakevenDecay" if trade["breakeven_decay"] else "TakeProfitSv_Normal"
    if reason in ("IsolatedLiquidation", "PruneEmergency"):
        return reason
    return "CycleFlush" if reason in ("CycleFlushV1", "CycleFlushV2") else "OtherClosed"

def _iter_open_positions(snap: dict) -> list[dict]:
    return [op for a in ARMS_ORDER for t in TIERS_ORDER for op in snap["portfolios"].get((a, t), {}).get("open_positions", ())]

def _index_rows(rows: list[dict]) -> tuple[dict[tuple, list[int]], dict[tuple, list[int]], dict[str, list[int]]]:
    k6, k5, pk = defaultdict(list), defaultdict(list), defaultdict(list)
    for i, r in enumerate(rows):
        base = (r["arm"], r["tier"], r["symbol"], r["side"], r["entry_ts"])
        k6[(*base, r["entry_px_e8"])].append(i); k5[base].append(i); pk[r.get("pos_key", "")].append(i)
    return k6, k5, pk


def _match_wave_positions(wave: list[dict], open96: list[dict], post_trades: list[dict]) -> tuple[list[tuple[dict, str, dict]], int, int]:
    o_k6, o_k5, o_pk = _index_rows(open96)
    t_k6, t_k5, _ = _index_rows(post_trades)
    used_o, used_t, matched, unmatched, dupes = set(), set(), [], 0, 0
    for op89 in wave:
        k5 = (op89["arm"], op89["tier"], op89["symbol"], op89["side"], op89["entry_ts"])
        k6 = (*k5, op89["entry_px_e8"])
        oh = [i for i in o_k6.get(k6, ()) if i not in used_o]
        th = [i for i in t_k6.get(k6, ()) if i not in used_t]
        if not oh and not th:
            oh, th = [i for i in o_k5.get(k5, ()) if i not in used_o], [i for i in t_k5.get(k5, ()) if i not in used_t]
        if not oh and not th:
            oh = [i for i in o_pk.get(op89.get("pos_key", ""), ()) if i not in used_o]
        tot = len(oh) + len(th)
        if tot == 0:
            unmatched += 1
        elif tot > 1:
            dupes += 1
        elif oh:
            used_o.add(oh[0]); matched.append((op89, "open", open96[oh[0]]))
        else:
            used_t.add(th[0]); matched.append((op89, "closed", post_trades[th[0]]))
    return matched, unmatched, dupes


def track_open_wave_resolution(snap96: dict, snap89: dict, threshold_dliq_pct: float = 12.0) -> dict:
    """Match all snap89 open positions below threshold_dliq_pct 1-to-1 into snap96."""
    end89, end96 = int(snap89["meta"]["end_ts"]), int(snap96["meta"]["end_ts"])
    wave = [op for op in _iter_open_positions(snap89) if op["dliq_pct"] < threshold_dliq_pct]
    post_trades = [t for t in snap96["trades"] if t["close_ts"] > end89]
    matched, unmatched, dupes = _match_wave_positions(wave, _iter_open_positions(snap96), post_trades)

    f3_arms, m3_arms = set(COHORT_ARMS["F3"]), set(COHORT_ARMS["M3"])
    cohort_sets = {c: set(COHORT_ARMS[c]) for c in _WAVE_COHORTS}
    fates_summary = {f: {"count": 0, "f3_count": 0, "m3_count": 0, "realized_net_96h_e8": 0, "upnl_96h_e8": 0} for f, _ in _FATE_COLS}
    sym_acc: dict[str, dict] = {}
    by_cohort = {c: {"total_89h": 0, "upnl_89h_e8": 0, **{col: 0 for _, col in _FATE_COLS},
                     "realized_net_96h_e8": 0, "still_open_upnl_96h_e8": 0} for c in _WAVE_COHORTS}
    still_open_details, closed_details, m3_link_rows = [], [], []
    real_sum_e8 = upnl96_sum_e8 = 0

    for op89, kind, rec96 in matched:
        arm, sym, is_open = op89["arm"], op89["symbol"], (kind == "open")
        fate = "StillOpen" if is_open else _classify_closed_fate(rec96)
        col = _FATE_TO_COL[fate]
        r_e8, u_e8 = (0, int(rec96["upnl_e8"])) if is_open else (int(rec96["net_e8"]), 0)
        real_sum_e8, upnl96_sum_e8 = real_sum_e8 + r_e8, upnl96_sum_e8 + u_e8

        fs = fates_summary[fate]
        fs["count"] += 1; fs["f3_count"] += int(arm in f3_arms); fs["m3_count"] += int(arm in m3_arms)
        fs["realized_net_96h_e8"] += r_e8; fs["upnl_96h_e8"] += u_e8

        sb = sym_acc.setdefault(sym, {"total_89h": 0, **{c: 0 for _, c in _FATE_COLS}, "realized_net_96h_e8": 0,
                                      "still_open_upnl_96h_e8": 0, "still_open_min_dliq_96h_pct": None})
        sb["total_89h"] += 1; sb[col] += 1; sb["realized_net_96h_e8"] += r_e8; sb["still_open_upnl_96h_e8"] += u_e8
        if is_open:
            d96 = float(rec96["dliq_pct"])
            sb["still_open_min_dliq_96h_pct"] = d96 if sb["still_open_min_dliq_96h_pct"] is None else min(sb["still_open_min_dliq_96h_pct"], d96)

        for cname, aset in cohort_sets.items():
            if arm in aset:
                cd = by_cohort[cname]
                cd["total_89h"] += 1; cd["upnl_89h_e8"] += int(op89["upnl_e8"]); cd[col] += 1
                cd["realized_net_96h_e8"] += r_e8; cd["still_open_upnl_96h_e8"] += u_e8

        if is_open:
            still_open_details.append({"arm": arm, "tier": op89["tier"], "symbol": sym, "side": op89["side"], "pos_key": op89["pos_key"],
                                       "entry_ts": op89["entry_ts"], "entry_pulse": op89["entry_pulse"], "dliq_89h_pct": float(op89["dliq_pct"]),
                                       "dliq_96h_pct": float(rec96["dliq_pct"]), "delta_dliq_pct": float(rec96["dliq_pct"]) - float(op89["dliq_pct"]),
                                       "upnl_89h_e8": int(op89["upnl_e8"]), "upnl_96h_e8": u_e8, "delta_upnl_e8": u_e8 - int(op89["upnl_e8"]),
                                       "notional_96h_e8": int(rec96["notional_e8"])})
        else:
            closed_details.append({"arm": arm, "tier": op89["tier"], "symbol": sym, "side": op89["side"], "fate": fate,
                                   "close_reason": rec96["close_reason"], "prune_rule": rec96["prune_rule"], "dliq_89h_pct": float(op89["dliq_pct"]),
                                   "upnl_89h_e8": int(op89["upnl_e8"]), "realized_net_96h_e8": r_e8, "close_ts": rec96["close_ts"], "close_utc": _utc_str(rec96["close_ts"])})
        if arm in m3_arms and sym == "LINKUSDT" and op89["side"] == "Short":
            m3_link_rows.append({"arm": arm, "tier": op89["tier"], "fate": fate, "dliq_89h_pct": float(op89["dliq_pct"]),
                                 "dliq_96h_pct": float(rec96["dliq_pct"]) if is_open else None, "upnl_89h_e8": int(op89["upnl_e8"]),
                                 "upnl_96h_e8": u_e8, "realized_net_96h_e8": r_e8,
                                 "hold_96h_hours": ((end96 - op89["entry_ts"]) / _NS_HOUR) if is_open else (rec96["hold_secs"] / 3600.0)})

    sum_fates = sum(v["count"] for v in fates_summary.values())
    drift_e8 = max(abs(real_sum_e8 - sum(v["realized_net_96h_e8"] for v in fates_summary.values())),
                   abs(upnl96_sum_e8 - sum(v["upnl_96h_e8"] for v in fates_summary.values())),
                   abs(real_sum_e8 - sum(v["realized_net_96h_e8"] for v in sym_acc.values())),
                   abs(upnl96_sum_e8 - sum(v["still_open_upnl_96h_e8"] for v in sym_acc.values())))
    assert unmatched == 0 and dupes == 0 and sum_fates == len(wave) and drift_e8 == 0
    still_open_details.sort(key=lambda x: (x["dliq_96h_pct"], x["arm"], x["tier"], x["symbol"]))
    closed_details.sort(key=lambda x: (x["close_ts"], x["arm"], x["tier"], x["symbol"]))
    m3_liqs_96h = sum(1 for t in snap96["trades"] if t["arm"] in m3_arms and t["close_reason"] == "IsolatedLiquidation")
    m3_open_dliqs = [r["dliq_96h_pct"] for r in m3_link_rows if r["dliq_96h_pct"] is not None]
    return {
        "threshold_dliq_pct": threshold_dliq_pct, "total_89h": len(wave),
        "long_89h": sum(1 for o in wave if o["side"] == "Long"), "short_89h": sum(1 for o in wave if o["side"] == "Short"),
        "upnl_89h_e8": sum(int(o["upnl_e8"]) for o in wave), "sum_fates": sum_fates,
        "conservation_pass": (unmatched == 0 and dupes == 0 and sum_fates == len(wave) and drift_e8 == 0),
        "unmatched_count": unmatched, "duplicate_count": dupes, "drift_e8": drift_e8,
        "fates_summary": fates_summary, "by_symbol": dict(sorted(sym_acc.items())), "by_cohort": by_cohort,
        "still_open_details": still_open_details, "closed_details": closed_details,
        "m3_linkusdt_verdict": {"count_89h": len(m3_link_rows), "still_open_count": sum(1 for r in m3_link_rows if r["fate"] == "StillOpen"),
                                "closed_count": sum(1 for r in m3_link_rows if r["fate"] != "StillOpen"),
                                "min_dliq_89h_pct": min((r["dliq_89h_pct"] for r in m3_link_rows), default=None),
                                "min_dliq_96h_pct": min(m3_open_dliqs, default=None), "upnl_89h_e8": sum(r["upnl_89h_e8"] for r in m3_link_rows),
                                "upnl_96h_e8": sum(r["upnl_96h_e8"] for r in m3_link_rows), "positions": m3_link_rows,
                                "m3_historical_liqs_96h": m3_liqs_96h, "m3_maintained_zero_liqs": m3_liqs_96h == 0},
    }


def cluster_neff_events(trades: list[dict], cutoff_ts_ns: int | None = None) -> dict:
    """Cluster IsolatedLiquidation trades into independent n_eff episodes via Union-Find."""
    liqs = [t for t in trades if t["close_reason"] == "IsolatedLiquidation"]
    n, parent = len(liqs), list(range(len(liqs)))

    def _find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x

    for i in range(n):
        a = liqs[i]
        for j in range(i + 1, n):
            b = liqs[j]
            if a["symbol"] == b["symbol"] and a["side"] == b["side"]:
                if abs(a["close_ts"] - b["close_ts"]) <= _NEFF_GAP_NS or max(a["entry_ts"], b["entry_ts"]) <= min(a["close_ts"], b["close_ts"]):
                    ri, rj = _find(i), _find(j)
                    if ri != rj:
                        parent[rj] = ri

    comps: dict[int, list[dict]] = defaultdict(list)
    for i, tr in enumerate(liqs):
        comps[_find(i)].append(tr)
    f3_arms = set(COHORT_ARMS["F3"])
    arm_rank, tier_rank = {a: i for i, a in enumerate(ARMS_ORDER)}, {t: i for i, t in enumerate(TIERS_ORDER)}
    events: list[dict] = []
    for grp in comps.values():
        grp_s = sorted(grp, key=lambda x: (x["close_ts"], x["entry_ts"], x["trade_id"]))
        first_c, f3_grp = min(x["close_ts"] for x in grp), [x for x in grp if x["arm"] in f3_arms]
        all11_net, f3_net = sum(int(x["net_e8"]) for x in grp), sum(int(x["net_e8"]) for x in f3_grp)
        post_cnt = sum(1 for x in grp if cutoff_ts_ns is not None and x["close_ts"] > cutoff_ts_ns)
        events.append({
            "symbol": grp[0]["symbol"], "side": grp[0]["side"], "first_close_ts": first_c,
            "last_close_ts": max(x["close_ts"] for x in grp), "first_entry_ts": min(x["entry_ts"] for x in grp),
            "last_entry_ts": max(x["entry_ts"] for x in grp), "first_close_pulse": min(int(x["close_pulse"]) for x in grp),
            "last_close_pulse": max(int(x["close_pulse"]) for x in grp), "first_close_utc": _utc_str(first_c),
            "hold_hours_first": float(grp_s[0]["hold_secs"]) / 3600.0 if grp_s else 0.0,
            "is_new_post_89h": (post_cnt == len(grp)) if cutoff_ts_ns is not None else False,
            "has_post_89h_trades": post_cnt > 0, "post_89h_trades_count": post_cnt, "all11_trades": len(grp),
            "all11_net_e8": all11_net, "all11_loss_e8": -all11_net,
            "all11_fees_e8": sum(int(x["fees_e8"]) for x in grp), "all11_funding_e8": sum(int(x["funding_e8"]) for x in grp),
            "f3_trades": len(f3_grp), "f3_net_e8": f3_net, "f3_loss_e8": -f3_net,
            "ports_count": len({(x["arm"], x["tier"]) for x in grp}),
            "tiers": sorted({x["tier"] for x in grp}, key=lambda t: tier_rank.get(t, 99)),
            "arms": sorted({x["arm"] for x in grp}, key=lambda a: arm_rank.get(a, 99)),
        })
    events.sort(key=lambda e: (e["first_close_ts"], e["symbol"], e["side"]))
    for idx, ev in enumerate(events, 1):
        ev["event_id"] = idx
    a_coh, a_ev = sum(int(t["net_e8"]) for t in liqs), sum(e["all11_net_e8"] for e in events)
    f_coh, f_ev = sum(int(t["net_e8"]) for t in liqs if t["arm"] in f3_arms), sum(e["f3_net_e8"] for e in events)
    drift = max(abs(a_coh - a_ev), abs(f_coh - f_ev))
    assert drift == 0
    return {"total_liq_trades": n, "f3_liq_trades": sum(1 for t in liqs if t["arm"] in f3_arms), "total_neff": len(events),
            "f3_neff": sum(1 for e in events if e["f3_trades"] > 0),
            "new_neff_after_89h_count": sum(1 for e in events if e["is_new_post_89h"]),
            "appended_neff_after_89h_count": sum(1 for e in events if e["has_post_89h_trades"] and not e["is_new_post_89h"]),
            "events": events, "new_events_post_89h": [e for e in events if e["is_new_post_89h"]],
            "conservation": {"all11_cohort_net_e8": a_coh, "all11_events_net_e8": a_ev, "f3_cohort_net_e8": f_coh,
                             "f3_events_net_e8": f_ev, "drift_e8": drift, "exact_e8_conservation_pass": drift == 0}}


def detect_aftershocks_6h(events: list[dict], cutoff_ts_ns: int | None = None) -> dict:
    """Detect same-(symbol, side) n_eff aftershocks with entry_gap_hours <= 6.0."""
    by_ss: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for ev in sorted(events, key=lambda e: (e["first_close_ts"], e["event_id"])):
        by_ss[(ev["symbol"], ev["side"])].append(ev)
    aftershocks: list[dict] = []
    for (sym, side), grp in sorted(by_ss.items()):
        for i in range(1, len(grp)):
            prev, curr = grp[i - 1], grp[i]
            eg_h, cg_h = (curr["first_entry_ts"] - prev["last_close_ts"]) / _NS_HOUR, (curr["first_close_ts"] - prev["last_close_ts"]) / _NS_HOUR
            if eg_h <= 6.0:
                post_flag = curr["has_post_89h_trades"] or (cutoff_ts_ns is not None and curr["first_close_ts"] > cutoff_ts_ns)
                aftershocks.append({
                    "event_id": curr["event_id"], "prev_event_id": prev["event_id"], "symbol": sym, "side": side,
                    "first_close_utc": curr["first_close_utc"], "prev_last_close_ts": prev["last_close_ts"],
                    "first_entry_ts": curr["first_entry_ts"], "first_close_ts": curr["first_close_ts"], "entry_gap_hours": eg_h,
                    "close_gap_hours": cg_h, "is_close_gap_6h": cg_h <= 6.0, "all11_trades": curr["all11_trades"],
                    "all11_loss_e8": curr["all11_loss_e8"], "f3_trades": curr["f3_trades"], "f3_loss_e8": curr["f3_loss_e8"],
                    "is_new_post_89h": curr["is_new_post_89h"], "has_post_89h_trades": bool(post_flag),
                })
    aftershocks.sort(key=lambda a: a["first_close_ts"])
    a_tot, f_tot = sum(e["all11_loss_e8"] for e in events), sum(e["f3_loss_e8"] for e in events)
    a_aft, f_aft = sum(a["all11_loss_e8"] for a in aftershocks), sum(a["f3_loss_e8"] for a in aftershocks)
    return {"threshold_hours": 6.0, "aftershock_count": len(aftershocks), "close_gap_6h_count": sum(1 for a in aftershocks if a["is_close_gap_6h"]),
            "any_new_aftershock_post_89h": any(a["has_post_89h_trades"] for a in aftershocks), "aftershocks": aftershocks,
            "all11_aftershock_loss_e8": a_aft, "all11_total_loss_e8": a_tot, "all11_aftershock_loss_pct": _pct(a_aft, a_tot),
            "f3_aftershock_loss_e8": f_aft, "f3_total_loss_e8": f_tot, "f3_aftershock_loss_pct": _pct(f_aft, f_tot)}


def extract_open_extreme_tail(snap: dict, threshold_dliq_pct: float = 12.0) -> dict:
    """Summarize open positions with dliq_pct < threshold_dliq_pct and top-5 risk clusters."""
    f3_arms, m3_arms = set(COHORT_ARMS["F3"]), set(COHORT_ARMS["M3"])
    ext = [op for op in _iter_open_positions(snap) if op["dliq_pct"] < threshold_dliq_pct]
    by_ss: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for op in ext:
        by_ss[(op["symbol"], op["side"])].append(op)
    clusters = sorted((
        {"symbol": sym, "side": side, "count": len(lst), "f3_count": sum(1 for o in lst if o["arm"] in f3_arms),
         "m3_count": sum(1 for o in lst if o["arm"] in m3_arms), "min_dliq_pct": min(float(o["dliq_pct"]) for o in lst),
         "upnl_e8": sum(int(o["upnl_e8"]) for o in lst)} for (sym, side), lst in by_ss.items()
    ), key=lambda r: (r["min_dliq_pct"], r["symbol"], r["side"]))
    return {"threshold_dliq_pct": threshold_dliq_pct, "total": len(ext), "long": sum(1 for o in ext if o["side"] == "Long"),
            "short": sum(1 for o in ext if o["side"] == "Short"), "upnl_e8": sum(int(o["upnl_e8"]) for o in ext),
            "f3_count": sum(1 for o in ext if o["arm"] in f3_arms), "f3_upnl_e8": sum(int(o["upnl_e8"]) for o in ext if o["arm"] in f3_arms),
            "m3_count": sum(1 for o in ext if o["arm"] in m3_arms), "m3_upnl_e8": sum(int(o["upnl_e8"]) for o in ext if o["arm"] in m3_arms),
            "top5": clusters[:5], "by_symbol_side": clusters}


def _census_bucket(trades: list[dict], neff_count: int | None = None) -> dict:
    liqs = [t for t in trades if t["close_reason"] == "IsolatedLiquidation"]
    liq_net = sum(int(t["net_e8"]) for t in liqs)
    out = {"trades": len(trades), "liqs": len(liqs), "liq_pct": _pct(len(liqs), len(trades)), "liq_net_e8": liq_net,
           "liq_loss_e8": -liq_net, "liq_fees_e8": sum(int(t["fees_e8"]) for t in liqs),
           "liq_funding_e8": sum(int(t["funding_e8"]) for t in liqs), "all_trades_net_e8": sum(int(t["net_e8"]) for t in trades)}
    if neff_count is not None:
        out["neff_count"] = neff_count
    return out


def _fill_stats(liqs: list[dict]) -> dict:
    fr = sorted(float(t["fill_ratio"]) for t in liqs)
    ge90, lt50 = sum(1 for x in fr if x >= 0.90), sum(1 for x in fr if x < 0.50)
    return {"n": len(fr), "ge_90_cnt": ge90, "ge_90_pct": _pct(ge90, len(fr)), "lt_50_cnt": lt50,
            "lt_50_pct": _pct(lt50, len(fr)), "p10": _quantile(fr, 0.10), "p50": _quantile(fr, 0.50), "p90": _quantile(fr, 0.90)}


def _pulse_slice(sub: list[dict], f3_arms: set[str]) -> dict:
    f3_l = [t for t in sub if t["arm"] in f3_arms and t["close_reason"] == "IsolatedLiquidation"]
    return {**_census_bucket(sub), "f3_liqs": len(f3_l), "f3_liq_net_e8": sum(int(t["net_e8"]) for t in f3_l)}


def _add_delta(b96: dict, b89: dict) -> dict:
    keys = ("trades", "liqs", "liq_net_e8", "liq_loss_e8", "liq_fees_e8", "liq_funding_e8", "all_trades_net_e8")
    d = {k: b96[k] - b89[k] for k in keys}
    if "neff_count" in b96:
        d["neff_count"] = b96["neff_count"] - int(b89.get("neff_count", 0))
    return {**b96, "delta_vs_89h": d}

def compute_mod_b(snap96: dict, snap89: dict) -> dict:
    """Compute full Module B report (89h wave resolution, 0-96h census, n_eff, aftershocks, 96h tail)."""
    end89, trades96, trades89, f3_arms = int(snap89["meta"]["end_ts"]), snap96["trades"], snap89["trades"], set(COHORT_ARMS["F3"])
    wave_res = track_open_wave_resolution(snap96, snap89)
    neff_96, neff_89 = cluster_neff_events(trades96, cutoff_ts_ns=end89), cluster_neff_events(trades89)
    aftershocks = detect_aftershocks_6h(neff_96["events"], cutoff_ts_ns=end89)
    tail89, tail96 = extract_open_extreme_tail(snap89), extract_open_extreme_tail(snap96)
    tail96["delta_count_vs_89h"], tail96["delta_upnl_vs_89h_e8"] = tail96["total"] - tail89["total"], tail96["upnl_e8"] - tail89["upnl_e8"]
    cohorts = {c: _add_delta(
        _census_bucket([t for t in trades96 if t["arm"] in set(arms)], sum(1 for e in neff_96["events"] if any(a in set(arms) for a in e["arms"]))),
        _census_bucket([t for t in trades89 if t["arm"] in set(arms)], sum(1 for e in neff_89["events"] if any(a in set(arms) for a in e["arms"]))),
    ) for c, arms in COHORT_ARMS.items()}
    by_tier = {tr: _add_delta(_census_bucket([t for t in trades96 if t["tier"] == tr]), _census_bucket([t for t in trades89 if t["tier"] == tr])) for tr in TIERS_ORDER}
    syms = sorted({t["symbol"] for t in trades96 if t["close_reason"] == "IsolatedLiquidation"})
    by_symbol = {s: _add_delta(_census_bucket([t for t in trades96 if t["symbol"] == s]), _census_bucket([t for t in trades89 if t["symbol"] == s])) for s in syms}
    by_side = {sd: _add_delta(_census_bucket([t for t in trades96 if t["side"] == sd]), _census_bucket([t for t in trades89 if t["side"] == sd])) for sd in ("Long", "Short")}
    all_liqs = [t for t in trades96 if t["close_reason"] == "IsolatedLiquidation"]
    pulse_split = {"split_pulse": PREREG_OOS_SPLIT_PULSE,
                   "le_split": _pulse_slice([t for t in trades96 if t["close_pulse"] <= PREREG_OOS_SPLIT_PULSE], f3_arms),
                   "gt_split": _pulse_slice([t for t in trades96 if t["close_pulse"] > PREREG_OOS_SPLIT_PULSE], f3_arms)}
    a_tot, f_tot = cohorts["All-11"]["liq_net_e8"], cohorts["F3"]["liq_net_e8"]
    drift = max(wave_res["drift_e8"], neff_96["conservation"]["drift_e8"], neff_89["conservation"]["drift_e8"],
                abs(a_tot - sum(v["liq_net_e8"] for v in by_tier.values())), abs(a_tot - sum(v["liq_net_e8"] for v in by_symbol.values())),
                abs(a_tot - sum(v["liq_net_e8"] for v in by_side.values())),
                abs(a_tot - (pulse_split["le_split"]["liq_net_e8"] + pulse_split["gt_split"]["liq_net_e8"])),
                abs(f_tot - (pulse_split["le_split"]["f3_liq_net_e8"] + pulse_split["gt_split"]["f3_liq_net_e8"])))
    assert drift == 0
    out = {
        "open_wave_89h_resolution": wave_res, "aftershocks_6h": aftershocks, "open_extreme_tail_96h": tail96,
        "conservation_drift_e8": drift, "exact_e8_conservation_pass": drift == 0,
        "census_0_to_96h": {"cohorts": cohorts, "by_tier": by_tier, "by_symbol": by_symbol, "by_side": by_side,
                            "fill_ratio": {"All-11": _fill_stats(all_liqs), "F3": _fill_stats([t for t in all_liqs if t["arm"] in f3_arms])},
                            "descriptive_pulse_split": pulse_split},
        "neff_clustering": {
            **{k: neff_96[k] for k in ("new_neff_after_89h_count", "appended_neff_after_89h_count", "events", "new_events_post_89h")},
            "total_neff_96h": neff_96["total_neff"], "total_neff_89h": neff_89["total_neff"],
            "f3_neff_96h": neff_96["f3_neff"], "f3_neff_89h": neff_89["f3_neff"],
            "conservation": {"96h": neff_96["conservation"], "89h": neff_89["conservation"]},
        },
    }
    assert count_non_finite(out) == 0
    return out
