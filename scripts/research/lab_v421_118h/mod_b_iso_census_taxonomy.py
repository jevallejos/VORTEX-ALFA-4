"""Mod B: IsolatedLiquidation census, n_eff Union-Find, and K=0 descriptive taxonomy."""
from __future__ import annotations

from bisect import bisect_left, bisect_right
from datetime import datetime, timezone
import math

from . import (ARMS_11, CYCLE_V1_ARMS, CYCLE_V2_ARMS, DEDUP_EX_V2_ARMS, F3_ARMS,
               M3_ARMS, REF_ARMS, TIERS_4, TRACK_A_SPLIT_PULSE, TRACK_B_SPLIT_PULSE)

EDEN_SYMBOL, NEFF_GAP_NS, CASCADE_GAP_NS = "EDENUSDT", 1_800_000_000_000, 14_400_000_000_000
AFTERSHOCK_6H_NS, AFTERSHOCK_12H_NS = 21_600_000_000_000, 43_200_000_000_000
REF_PRUNE_ARMS = frozenset(("M1_Ref", "M4_Ref"))
F3_SET, DEDUP_SET, ALL11_SET = frozenset(F3_ARMS), frozenset(DEDUP_EX_V2_ARMS), frozenset(ARMS_11)
COHORT_ARMS = {
    "All-11": ALL11_SET, "dedup_ex_v2": DEDUP_SET, "F3": F3_SET, "CycleV1": frozenset(CYCLE_V1_ARMS),
    "CycleV2": frozenset(CYCLE_V2_ARMS), "M3": frozenset(M3_ARMS), "Ref": frozenset(REF_ARMS),
    "M1_FortressV3": frozenset(("M1_FortressV3",)), "M4_FortressV3": frozenset(("M4_FortressV3",)),
}
ARCHETYPES = ("FLASH_CRASH", "INTRADAY_TREND", "OVERNIGHT_GRIND", "VETERAN_ZOMBIE")
P1_MED_FIELDS = ("sec_to_mae_200_bp", "sec_to_mae_500_bp", "sec_to_mae_945_bp", "sec_to_mae_1500_bp",
                 "mfe_bps", "upnl_at_30m_bps", "best_recovery_after_500bp_bps")
SESSIONS = ("ASIA", "EUROPE", "NY", "LATE")
P5_FEATURES = ("fill_ratio", "partial_fills", "tick_bps", "spread_byb", "score_3f", "u_bin_bps")

def _fin(val: object) -> float | None:
    if val is None or isinstance(val, bool): return None
    try: f = float(val); return f if math.isfinite(f) else None
    except (TypeError, ValueError): return None

def _median(vals: list[float]) -> float | None:
    if not vals: return None
    s = sorted(vals); m = len(s) // 2
    return s[m] if len(s) % 2 == 1 else 0.5 * (s[m - 1] + s[m])

def compute_auroc_ties(pos_vals: list[float], neg_vals: list[float]) -> float | None:
    """Exact tie-aware Mann-Whitney U AUROC; returns None if empty or non-finite."""
    pos = [v for v in (_fin(x) for x in pos_vals) if v is not None]
    neg = [v for v in (_fin(x) for x in neg_vals) if v is not None]
    np_, nn = len(pos), len(neg)
    if np_ < 1 or nn < 1: return None
    comb = sorted([(v, 1) for v in pos] + [(v, 0) for v in neg], key=lambda item: item[0])
    if comb[0][0] == comb[-1][0]: return 0.5
    n, rsum, i = len(comb), 0.0, 0
    while i < n:
        j, vi = i + 1, comb[i][0]
        while j < n and comb[j][0] == vi: j += 1
        rsum += sum(lbl for _, lbl in comb[i:j]) * 0.5 * (i + 1 + j); i = j
    auc = (rsum - 0.5 * np_ * (np_ + 1)) / (np_ * nn)
    return max(0.0, min(1.0, auc)) if math.isfinite(auc) else None

def _cluster_liqs(liqs: list[dict], prefix: str = "NEFF") -> list[dict]:
    """Deterministic Union-Find clustering on IsolatedLiquidation trades."""
    by_key: dict[tuple[str, str], list[dict]] = {}
    for t in liqs: by_key.setdefault((str(t["symbol"]), str(t["side"])), []).append(t)
    raw: list[dict] = []
    for sym, side in sorted(by_key):
        grp = sorted(by_key[(sym, side)], key=lambda t: (
            int(t["entry_ts_ns"]), int(t["close_ts_ns"]), str(t["arm"]), str(t["tier"]), str(t["pos_id"])))
        m, parent = len(grp), list(range(len(grp)))
        def find(x: int) -> int:
            while parent[x] != x: parent[x] = parent[parent[x]]; x = parent[x]
            return x
        def union(a: int, b: int) -> None:
            ra, rb = find(a), find(b)
            if ra != rb: parent[max(ra, rb)] = min(ra, rb)
        bounds = sorted((min(int(t["entry_ts_ns"]), int(t["close_ts_ns"])),
                         max(int(t["entry_ts_ns"]), int(t["close_ts_ns"])), i) for i, t in enumerate(grp))
        closes = sorted((int(t["close_ts_ns"]), i) for i, t in enumerate(grp))
        for ap, (_, hi_a, ia) in enumerate(bounds):
            for bp in range(ap + 1, m):
                if bounds[bp][0] > hi_a: break
                union(ia, bounds[bp][2])
        for ap, (ca, ia) in enumerate(closes):
            for bp in range(ap + 1, m):
                if closes[bp][0] - ca > NEFF_GAP_NS: break
                union(ia, closes[bp][1])
        comps: dict[int, list[dict]] = {}
        for i, t in enumerate(grp): comps.setdefault(find(i), []).append(t)
        for ms in comps.values():
            t0, t1 = min(int(t["entry_ts_ns"]) for t in ms), max(int(t["close_ts_ns"]) for t in ms)
            holds = [(_fin(t.get("hold_s")) / 3600.0 if _fin(t.get("hold_s")) is not None
                      else (int(t["close_ts_ns"]) - int(t["entry_ts_ns"])) / 3_600_000_000_000.0) for t in ms]
            f3_m = [t for t in ms if t["arm"] in F3_SET]
            raw.append({
                "entry_ts_ns": t0, "close_ts_ns": t1, "symbol": sym, "side": side,
                "liq_utc": datetime.fromtimestamp(t1 // 1_000_000_000, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "close_pulse": max(int(t["close_pulse"]) for t in ms), "hold_h": _median(holds) or 0.0,
                "portfolios_count": len({(t["arm"], t["tier"]) for t in ms}), "arms_count": len({t["arm"] for t in ms}),
                "trades_count": len(ms), "f3_count": len(f3_m), "loss_e8": sum(-int(t["net_pnl_e8"]) for t in ms),
                "f3_loss_e8": sum(-int(t["net_pnl_e8"]) for t in f3_m),
                "all11_loss_e8": sum(-int(t["net_pnl_e8"]) for t in ms if t["arm"] in ALL11_SET),
                "dedup_loss_e8": sum(-int(t["net_pnl_e8"]) for t in ms if t["arm"] in DEDUP_SET),
                "is_post_98h": any(int(t["close_pulse"]) > TRACK_B_SPLIT_PULSE for t in ms)})
    raw.sort(key=lambda c: (c["close_ts_ns"], c["symbol"], c["side"], c["entry_ts_ns"]))
    for idx, c in enumerate(raw, 1): c["cluster_id"] = f"{prefix}_{idx:04d}"
    return raw

def _slice_stats(trades: list[dict], neff_ov: int | None = None) -> dict:
    liqs = [t for t in trades if t.get("exit_reason") == "IsolatedLiquidation"]
    n_tr, n_lq = len(trades), len(liqs)
    return {"trades": n_tr, "liqs": n_lq, "liq_rate_pct": (100.0 * n_lq / n_tr) if n_tr > 0 else 0.0,
            "liq_net_e8": sum(int(t["net_pnl_e8"]) for t in liqs), "liq_loss_e8": sum(-int(t["net_pnl_e8"]) for t in liqs),
            "fees_e8": sum(int(t["fee_e8"]) for t in liqs), "funding_e8": sum(int(t["funding_e8"]) for t in liqs),
            "n_eff": len(_cluster_liqs(liqs)) if neff_ov is None else neff_ov}

def _build_window_census(trades: list[dict], neff_ov: dict[str, int] | None = None) -> dict:
    cohorts = {cn: _slice_stats([t for t in trades if t.get("arm") in arms],
                                neff_ov.get(cn) if neff_ov else None) for cn, arms in COHORT_ARMS.items()}
    all11_tr, ref = [t for t in trades if t.get("arm") in ALL11_SET], cohorts["All-11"]
    parts, drifts = {}, []
    specs = (("by_tier", TIERS_4, lambda t: t["tier"]), ("by_symbol", None, lambda t: t["symbol"]),
             ("by_side", ("Long", "Short"), lambda t: t["side"]),
             ("by_pulse_tranche", ("<=4320", "4321..5890", ">5890"),
              lambda t: "<=4320" if int(t["close_pulse"]) <= TRACK_A_SPLIT_PULSE
              else ("4321..5890" if int(t["close_pulse"]) <= TRACK_B_SPLIT_PULSE else ">5890")))
    for pname, keys, kfn in specs:
        bk: dict[str, list[dict]] = ({k: [] for k in keys} if keys is not None else {})
        for t in all11_tr: bk.setdefault(str(kfn(t)), []).append(t)
        parts[pname] = {k: _slice_stats(bk[k]) for k in (keys if keys is not None else sorted(bk))}
        drifts.append(max(abs(sum(v[f] for v in parts[pname].values()) - ref[f])
                          for f in ("liq_net_e8", "liq_loss_e8", "fees_e8", "funding_e8", "trades", "liqs")))
    syms_liq = sorted(s for s, st in parts["by_symbol"].items() if st["liqs"] > 0)
    sym_tot = {f: sum(parts["by_symbol"][s][f] for s in syms_liq)
               for f in ("liqs", "liq_net_e8", "liq_loss_e8", "fees_e8", "funding_e8")}
    drifts.append(max(abs(sym_tot[f] - ref[f]) for f in sym_tot))
    return {"cohorts": cohorts, **parts, "symbols_with_liqs": syms_liq, "by_symbol_liq_totals": sym_tot, "drift_e8": max(drifts)}

def _p1_archetypes(liqs: list[dict]) -> dict:
    groups: dict[str, list[dict]] = {a: [] for a in ARCHETYPES}
    for t in liqs:
        hs = _fin(t.get("hold_s"))
        hh = hs / 3600.0 if hs is not None else (int(t["close_ts_ns"]) - int(t["entry_ts_ns"])) / 3_600_000_000_000.0
        groups["FLASH_CRASH" if hh <= 2.0 else "INTRADAY_TREND" if hh <= 12.0
               else "OVERNIGHT_GRIND" if hh <= 36.0 else "VETERAN_ZOMBIE"].append(t)
    res = {}
    for arch in ARCHETYPES:
        rows = groups[arch]
        recs = [v for v in (_fin(t.get("best_recovery_after_500bp_bps")) for t in rows) if v is not None]  # relative to entry (upnl_bps)
        row = {"count": len(rows), "n_eff": len(_cluster_liqs(rows)), "loss_e8": sum(-int(t["net_pnl_e8"]) for t in rows),
               "eden_count": sum(1 for t in rows if t["symbol"] == EDEN_SYMBOL),
               "ex_eden_count": sum(1 for t in rows if t["symbol"] != EDEN_SYMBOL),
               "rec_gt_0_cnt": sum(1 for v in recs if v > 0.0), "rec_ge_100bp_cnt": sum(1 for v in recs if v >= -400.0),
               "bounce_ge_100bp_cnt": sum(1 for v in recs if v >= -400.0), "bounce_ge_250bp_cnt": sum(1 for v in recs if v >= -250.0)}
        for f in P1_MED_FIELDS: row[f"p50_{f}"] = _median([v for v in (_fin(t.get(f)) for t in rows) if v is not None])
        res[arch] = row
    tot_loss = sum(-int(t["net_pnl_e8"]) for t in liqs)
    return {"archetypes": res, "total_liqs": len(liqs), "total_loss_e8": tot_loss,
            "count_drift": abs(sum(v["count"] for v in res.values()) - len(liqs)),
            "drift_e8": abs(sum(v["loss_e8"] for v in res.values()) - tot_loss)}

def _p2_axis(trades: list[dict], field: str) -> dict:
    tot_tr, tot_lq = {s: 0 for s in SESSIONS}, {s: 0 for s in SESSIONS}
    for t in trades:
        h = ((int(t[field]) // 1_000_000_000) % 86400) // 3600
        s = "ASIA" if h <= 7 else ("EUROPE" if h <= 12 else ("NY" if h <= 20 else "LATE"))
        tot_tr[s] += 1; tot_lq[s] += int(t.get("exit_reason") == "IsolatedLiquidation")
    n_all, l_all = sum(tot_tr.values()), sum(tot_lq.values())
    nl_all, sout, gchi = n_all - l_all, {}, 0.0
    for s in SESSIONS:
        ns, ls = tot_tr[s], tot_lq[s]; nls, c, d = ns - ls, l_all - ls, nl_all - (ns - ls)
        denom = (ls + nls) * (c + d) * (ls + c) * (nls + d)
        if ns > 0 and l_all > 0 and nl_all > 0:
            el, enl = ns * l_all / n_all, ns * nl_all / n_all
            gchi += ((ls - el) ** 2 / el) + ((nls - enl) ** 2 / enl)
        sout[s] = {"total_trades": ns, "liqs": ls, "liq_rate_pct": (100.0 * ls / ns) if ns > 0 else 0.0,
                   "odds_ratio": (ls * d) / (nls * c) if (nls > 0 and c > 0) else None,
                   "chi2": (n_all * (ls * d - nls * c) ** 2) / denom if denom > 0 else 0.0}
    return {"sessions": sout, "global_chi2": gchi, "total_trades": n_all, "total_liqs": l_all}

def _mid_at(sd: dict | None, t_s: int) -> int | None:
    if not sd: return None
    ts_l, mid_l = sd.get("ts_s", []), sd.get("mid_e8", [])
    idx = bisect_right(ts_l, t_s) - 1
    px = int(mid_l[idx]) if 0 <= idx < len(mid_l) else 0
    return px if px > 0 else None

def _p3_cluster_metrics(c: dict, mkt: dict, btc_sym: str | None) -> dict:
    def rbps(s_: str | None, a: int, b: int) -> float | None:
        sd = mkt.get(s_) if s_ else None
        p0, p1 = _mid_at(sd, a), _mid_at(sd, b)
        return 10000.0 * (p1 - p0) / p0 if (p0 is not None and p1 is not None) else None
    t0_s, t1_s = int(c["entry_ts_ns"]) // 1_000_000_000, int(c["close_ts_ns"]) // 1_000_000_000
    sym, side, b_hold = str(c["symbol"]), str(c["side"]), rbps(btc_sym, t0_s, t1_s)
    rets = [rb for ms in sorted(mkt) if (rb := rbps(ms, t0_s, t1_s)) is not None]
    adv_b = sum(1 for r in rets if (side == "Long" and r < 0.0) or (side == "Short" and r > 0.0))
    breadth = (100.0 * adv_b / len(rets)) if rets else 0.0
    corr = beta = None
    if btc_sym and sym in mkt:
        w1 = max(t0_s, t1_s); w0 = t0_s if (w1 - t0_s) >= 900 else (w1 - 900)
        b_ts, b_mid, s_sd, xs, ys = mkt[btc_sym].get("ts_s", []), mkt[btc_sym].get("mid_e8", []), mkt[sym], [], []
        for k in range(max(1, bisect_left(b_ts, w0) + 1), min(bisect_right(b_ts, w1), len(b_mid))):
            tp, tc = b_ts[k - 1], b_ts[k]
            if 0 < tc - tp <= 180 and b_mid[k - 1] > 0 and b_mid[k] > 0:
                sp, sc = _mid_at(s_sd, tp), _mid_at(s_sd, tc)
                if sp is not None and sc is not None: xs.append((b_mid[k] - b_mid[k - 1]) / b_mid[k - 1]); ys.append((sc - sp) / sp)
        if len(xs) >= 2:
            mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
            cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
            vx, vy = sum((x - mx) ** 2 for x in xs), sum((y - my) ** 2 for y in ys)
            if vx > 1e-18: beta = cov / vx; corr = max(-1.0, min(1.0, cov / math.sqrt(vx * vy))) if vy > 1e-18 else None
    b_adv = (-b_hold if side == "Long" else b_hold) if b_hold is not None else 0.0
    is_beta = (breadth >= 65.0 and b_adv >= 50.0) or (breadth >= 70.0 and (corr or 0.0) >= 0.40)
    return {"cluster_id": c["cluster_id"], "symbol": sym, "side": side, "loss_e8": c["loss_e8"], "trades_count": c["trades_count"],
            "class": "BETA_WAVE_SYNCHRONIZED" if is_beta else "IDIOSYNCRATIC_SOLO_SQUEEZE",
            "btc_ret_1h_pre_entry_bps": rbps(btc_sym, t0_s - 3600, t0_s), "btc_ret_1h_pre_liq_bps": rbps(btc_sym, t1_s - 3600, t1_s),
            "btc_ret_4h_pre_liq_bps": rbps(btc_sym, t1_s - 14400, t1_s), "btc_ret_hold_bps": b_hold,
            "btc_adverse_hold_bps": b_adv if b_hold is not None else None, "sym_ret_hold_bps": rbps(sym, t0_s, t1_s),
            "breadth_adverse_pct": breadth, "inst_corr_btc": corr, "inst_beta_btc": beta}

def _p4_aftershocks_cascades(clusters: list[dict]) -> dict:
    by_ss, by_side = {}, {"Long": [], "Short": []}
    for c in clusters: by_ss.setdefault((c["symbol"], c["side"]), []).append(c); by_side.setdefault(c["side"], []).append(c)
    c6 = l6 = c12 = l12 = 0
    for grp in by_ss.values():
        sg = sorted(grp, key=lambda c: (c["close_ts_ns"], c["cluster_id"]))
        for i in range(1, len(sg)):
            dt = sg[i]["close_ts_ns"] - sg[i - 1]["close_ts_ns"]
            if dt <= AFTERSHOCK_12H_NS:
                c12 += 1; l12 += sg[i]["loss_e8"]
                if dt <= AFTERSHOCK_6H_NS: c6 += 1; l6 += sg[i]["loss_e8"]
    waves: list[list[dict]] = []
    for side in ("Long", "Short"):
        cur: list[dict] = []
        for c in sorted(by_side.get(side, []), key=lambda x: (x["close_ts_ns"], x["symbol"], x["cluster_id"])):
            if cur and c["close_ts_ns"] - cur[-1]["close_ts_ns"] > CASCADE_GAP_NS:
                if len({x["symbol"] for x in cur}) >= 2: waves.append(cur)
                cur = []
            cur.append(c)
        if cur and len({x["symbol"] for x in cur}) >= 2: waves.append(cur)
    wrows = [{"wave_id": f"WAVE_{w[0]['side']}_{i}", "side": w[0]["side"], "start_utc": w[0]["liq_utc"],
              "end_utc": w[-1]["liq_utc"], "symbols": sorted({x["symbol"] for x in w}), "events_count": len(w),
              "loss_e8": sum(x["loss_e8"] for x in w), "cluster_ids": [x["cluster_id"] for x in w]} for i, w in enumerate(waves, 1)]
    return {"aftershocks": {"le_6h_count": c6, "le_6h_loss_e8": l6, "le_12h_count": c12, "le_12h_loss_e8": l12},
            "cascades": {"cascade_waves_count": len(wrows), "cascade_events_count": sum(w["events_count"] for w in wrows),
                         "cascade_loss_e8": sum(w["loss_e8"] for w in wrows), "waves": wrows}}

def _p5_window(trades: list[dict], feat: str) -> dict:
    liq_s, tp_s, has_any = {}, {}, False
    for t in trades:
        er = t.get("exit_reason")
        fv = _fin(t.get(feat)) if er in ("IsolatedLiquidation", "TakeProfitSv") else None
        if fv is not None: has_any = True; (liq_s if er == "IsolatedLiquidation" else tp_s).setdefault(str(t["symbol"]), []).append(fv)
    matched = sorted(set(liq_s) & set(tp_s))
    if not matched:
        return {"status": "INSUFFICIENT_DATA" if has_any else "ABSENT", "matched_symbols": 0,
                "n_liq": sum(len(v) for v in liq_s.values()), "n_tp": sum(len(v) for v in tp_s.values()),
                "weighted_med_diff": None, "auroc": None, "pooled_auroc": None, "is_constant": False}
    wd = wa = 0.0; nlm = ntm = 0; al, at, is_const = [], [], True
    for sym in matched:
        lv, tv = liq_s[sym], tp_s[sym]; nl = len(lv); nlm += nl; ntm += len(tv)
        wd += nl * ((_median(lv) or 0.0) - (_median(tv) or 0.0)); wa += nl * (compute_auroc_ties(lv, tv) or 0.5)
        is_const = is_const and (min(lv + tv) == max(lv + tv)); al.extend(lv); at.extend(tv)
    return {"status": "CONSTANT" if is_const else "OK", "matched_symbols": len(matched), "n_liq": nlm, "n_tp": ntm,
            "weighted_med_diff": wd / nlm, "auroc": wa / nlm, "pooled_auroc": compute_auroc_ties(al, at), "is_constant": is_const}

def _p5_exec(trades: list[dict], half_pulse: int) -> dict:
    h1, h2 = [t for t in trades if int(t["close_pulse"]) <= half_pulse], [t for t in trades if int(t["close_pulse"]) > half_pulse]
    out = {}
    for feat in P5_FEATURES:
        s1, s2 = _p5_window(h1, feat), _p5_window(h2, feat)
        if s1["status"] == "ABSENT" and s2["status"] == "ABSENT": stab = "ABSENT"
        elif s1["matched_symbols"] == 0 or s2["matched_symbols"] == 0: stab = "INSUFFICIENT_DATA"
        elif s1["is_constant"] and s2["is_constant"]: stab = "CONSTANT"
        else:
            d1 = (s1["auroc"] - 0.5) if abs(s1["auroc"] - 0.5) >= 1e-12 else s1["weighted_med_diff"]
            d2 = (s2["auroc"] - 0.5) if abs(s2["auroc"] - 0.5) >= 1e-12 else s2["weighted_med_diff"]
            stab = ("STABLE_POS" if d1 > 0 and d2 > 0 else ("STABLE_NEG" if d1 < 0 and d2 < 0 else (
                "SIGN_FLIP" if (d1 * d2) < 0 else "INSUFFICIENT_DATA")))
        out[feat] = {"H1": s1, "H2": s2, "stability": stab}
    return out

def _p6_ref_prune(clusters: list[dict], ref_prunes: list[dict], liqs_all11: list[dict], cohort: str) -> dict:
    mids, ev_rows = set(), []
    for c in clusters:
        w0, w1, ec, en = int(c["entry_ts_ns"]) - 300_000_000_000, int(c["close_ts_ns"]) + 1_800_000_000_000, 0, 0
        for idx, r in enumerate(ref_prunes):
            if r["symbol"] == c["symbol"] and r["side"] == c["side"]:
                r0, r1 = min(int(r["entry_ts_ns"]), int(r["close_ts_ns"])), max(int(r["entry_ts_ns"]), int(r["close_ts_ns"]))
                if r0 <= w1 and r1 >= w0: mids.add(idx); ec += 1; en += int(r["net_pnl_e8"])
        ev_rows.append({"cluster_id": c["cluster_id"], "symbol": c["symbol"], "side": c["side"],
                        "liq_utc": c["liq_utc"], "cohort_loss_e8": c["loss_e8"], "ref_prune_cnt": ec, "ref_prune_net_e8": en})
    mp, up = [ref_prunes[i] for i in sorted(mids)], [r for i, r in enumerate(ref_prunes) if i not in mids]
    mn, un, tn = sum(int(r["net_pnl_e8"]) for r in mp), sum(int(r["net_pnl_e8"]) for r in up), sum(int(r["net_pnl_e8"]) for r in ref_prunes)
    lcomp = {"All-11": sum(-int(t["net_pnl_e8"]) for t in liqs_all11),
             "dedup_ex_v2": sum(-int(t["net_pnl_e8"]) for t in liqs_all11 if t["arm"] in DEDUP_SET),
             "F3": sum(-int(t["net_pnl_e8"]) for t in liqs_all11 if t["arm"] in F3_SET)}
    return {"ref_prune_cnt": len(mp), "ref_prune_net_e8": mn, "non_neff_prune_cnt": len(up), "non_neff_prune_net_e8": un,
            "total_ref_prune_cnt": len(ref_prunes), "total_ref_prune_net_e8": tn, "cycle_f3_liq_loss_e8": lcomp,
            "cohort_liq_loss_e8": lcomp[cohort], "event_mappings": ev_rows, "drift_e8": abs((mn + un) - tn)}

def compute_mod_b(snap_118: dict, snap_98: dict) -> dict:
    """Compute Mod B census, Union-Find n_eff clusters, and K=0 descriptive patterns."""
    tr_118, tr_98 = list(snap_118.get("trades") or []), list(snap_98.get("trades") or []) if isinstance(snap_98, dict) else []
    mkt = snap_118.get("market_1m") or {}
    p_max = int(snap_118.get("pulse") or snap_118.get("max_pulse") or max((int(t.get("close_pulse") or 0) for t in tr_118), default=0))
    liqs_all = [t for t in tr_118 if t.get("exit_reason") == "IsolatedLiquidation" and t.get("arm") in ALL11_SET]
    cl_all, cl_dedup = _cluster_liqs(liqs_all, "NEFF"), _cluster_liqs([t for t in liqs_all if t["arm"] in DEDUP_SET], "DEDUP")
    cl_f3 = _cluster_liqs([t for t in liqs_all if t["arm"] in F3_SET], "F3")
    post_cl = [c for c in cl_all if c["is_post_98h"]]
    full_c = _build_window_census(tr_118, {"All-11": len(cl_all), "dedup_ex_v2": len(cl_dedup), "F3": len(cl_f3)})
    delta_c, vs_98 = _build_window_census([t for t in tr_118 if int(t["close_pulse"]) > TRACK_B_SPLIT_PULSE]), (_build_window_census(tr_98) if tr_98 else None)
    ta, td, tf = full_c["cohorts"]["All-11"]["liq_loss_e8"], full_c["cohorts"]["dedup_ex_v2"]["liq_loss_e8"], full_c["cohorts"]["F3"]["liq_loss_e8"]
    drifts = [full_c["drift_e8"], delta_c["drift_e8"], vs_98["drift_e8"] if vs_98 else 0,
              abs(sum(c["all11_loss_e8"] for c in cl_all) - ta), abs(sum(c["dedup_loss_e8"] for c in cl_all) - td),
              abs(sum(c["f3_loss_e8"] for c in cl_all) - tf), abs(sum(c["dedup_loss_e8"] for c in cl_dedup) - td), abs(sum(c["f3_loss_e8"] for c in cl_f3) - tf)]
    btc_sym = "BTCUSDT" if "BTCUSDT" in mkt else next((s for s in sorted(mkt) if s.startswith("BTC")), None)
    ref_prunes = [t for t in tr_118 if t.get("arm") in REF_PRUNE_ARMS and t.get("exit_reason") == "PruneEmergency"]
    pats = {k: {"dedup_ex_v2": {}, "F3": {}} for k in ("p1_death_archetypes", "p2_utc_seasonality", "p3_market_synchrony",
                                                        "p4_aftershocks_and_cascades", "p5_exec_asymmetry_h1_h2", "p6_ref_prune_mapping")}
    for cname, arms, clist in (("dedup_ex_v2", DEDUP_SET, cl_dedup), ("F3", F3_SET, cl_f3)):
        ctrades, cliqs = [t for t in tr_118 if t.get("arm") in arms], [t for t in liqs_all if t["arm"] in arms]
        p3_map = {e["cluster_id"]: e for e in (_p3_cluster_metrics(c, mkt, btc_sym) for c in clist)}
        for seg, pred in (("global", lambda _: True), ("EDEN", lambda s: s == EDEN_SYMBOL), ("Ex-EDEN", lambda s: s != EDEN_SYMBOL)):
            strades, sliqs = [t for t in ctrades if pred(t["symbol"])], [t for t in cliqs if pred(t["symbol"])]
            scl, sall = [c for c in clist if pred(c["symbol"])], [t for t in liqs_all if pred(t["symbol"])]
            evs = [p3_map[c["cluster_id"]] for c in scl]
            bev, iev = [e for e in evs if e["class"] == "BETA_WAVE_SYNCHRONIZED"], [e for e in evs if e["class"] == "IDIOSYNCRATIC_SOLO_SQUEEZE"]
            tot_l, bl, il = sum(c["loss_e8"] for c in scl), sum(e["loss_e8"] for e in bev), sum(e["loss_e8"] for e in iev)
            p1, p6 = _p1_archetypes(sliqs), _p6_ref_prune(scl, [t for t in ref_prunes if pred(t["symbol"])], sall, cname)
            p2 = {"entry_utc_h": _p2_axis(strades, "entry_ts_ns"), "close_utc_h": _p2_axis(strades, "close_ts_ns")}
            p3 = {"total_n_eff": len(scl), "total_loss_e8": tot_l, "events": evs, "drift_e8": abs((bl + il) - tot_l),
                  "BETA_WAVE_SYNCHRONIZED": {"n_eff": len(bev), "loss_e8": bl, "trades_count": sum(e["trades_count"] for e in bev)},
                  "IDIOSYNCRATIC_SOLO_SQUEEZE": {"n_eff": len(iev), "loss_e8": il, "trades_count": sum(e["trades_count"] for e in iev)}}
            for pk, pv in (("p1_death_archetypes", p1), ("p2_utc_seasonality", p2), ("p3_market_synchrony", p3),
                           ("p4_aftershocks_and_cascades", _p4_aftershocks_cascades(scl)),
                           ("p5_exec_asymmetry_h1_h2", _p5_exec(strades, p_max // 2)), ("p6_ref_prune_mapping", p6)):
                pats[pk][cname][seg] = pv
            for ax in p2.values():
                drifts.extend([abs(sum(v["total_trades"] for v in ax["sessions"].values()) - len(strades)),
                               abs(sum(v["liqs"] for v in ax["sessions"].values()) - len(sliqs))])
            drifts.extend([p1["drift_e8"], p1["count_drift"], p3["drift_e8"], p6["drift_e8"]])
    max_drift = max(drifts, default=0)
    assert max_drift == 0, f"Mod B E8 drift violation: {max_drift}"
    return {"max_abs_drift_e8": max_drift, "census": {"full_118h": full_c, "delta_98_118": delta_c, "vs_snap_98": vs_98},
            "neff_clustering": {"all_clusters_118h": cl_all, "post_98h_clusters": post_cl, "dedup_clusters_118h": cl_dedup,
                                "f3_clusters_118h": cl_f3, "counts": {"All-11": len(cl_all), "dedup_ex_v2": len(cl_dedup),
                                                                      "F3": len(cl_f3), "post_98h": len(post_cl)}}, "patterns": pats}
