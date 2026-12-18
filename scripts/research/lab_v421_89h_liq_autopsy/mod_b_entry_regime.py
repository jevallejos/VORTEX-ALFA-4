"""Module B: Causal entry regime features, physical classification, and Simpson-matched controls."""

from __future__ import annotations

import math
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from datetime import datetime, timezone
from typing import Any, Callable

FEATURE_NAMES: tuple[str, ...] = (
    "entry_sig60", "med_2h", "med_4h", "ratio_sig60_med4h", "adverse_ret_15m", "adverse_ret_1h", "adverse_ret_4h", "adverse_ret_6h",
    "er_30m", "er_2h", "max_abs_basis_1m_bps", "funding_rate_e8", "adverse_l1_usd", "log_l1_ratio_sym_vs_med4h", "adverse_ofi_1m",
    "hawkes_rho", "hawkes_z_w240", "spread_max_1m_bps", "open_slots_same_side_at_entry", "btc_adverse_ret_1h", "btc_adverse_ret_4h", "universe_breadth_adverse_1h",
)
UTC_BUCKETS: tuple[str, ...] = ("Asia 00-08", "Europa 08-14", "NY 14-21", "Post-NY 21-00")
ENTRY_CLASSES: tuple[str, ...] = ("EDEN_POST_RELEASE", "EDEN_PRE_RELEASE", "AFTERSHOCK_SAME_SYM", "POST_VOLCAP_REBOUND", "HOT_ENTRY", "PURE_CALM_SWAN")
CLASS_RANK: dict[str, int] = {tag: i for i, tag in enumerate(ENTRY_CLASSES)}
TP_EXITS: frozenset[str] = frozenset({"TakeProfitSv", "TakeProfit"})
AFTERSHOCK_WINDOW_MS, VOLCAP_WINDOW_PULSES, VOLCAP_SIG60_BPS, HOT_ENTRY_SIG60_BPS = 21_600_000, 60, 120.0, 60.0


def _trade_key(t: dict[str, Any]) -> str:
    return f"{t['arm']}|{t['tier']}|{t['trade_id']}"


def _median(vals: list[float]) -> float | None:
    if not vals:
        return None
    s = sorted(vals)
    m = len(s) >> 1
    return float(s[m]) if (len(s) & 1) else 0.5 * (s[m - 1] + s[m])


def _utc_bucket(ts_ms: int) -> str:
    hr = (ts_ms // 3_600_000) % 24 if ts_ms >= 0 else datetime.fromtimestamp(ts_ms / 1000.0, tz=timezone.utc).hour
    return "Asia 00-08" if hr < 8 else "Europa 08-14" if hr < 14 else "NY 14-21" if hr < 21 else "Post-NY 21-00"


def _prev_idx(m: dict[str, Any] | None, entry_pulse: int) -> int:
    if not m:
        return -1
    p_to_idx = m.get("pulse_to_idx")
    return (int(p_to_idx[entry_pulse]) - 1) if (p_to_idx is not None and entry_pulse in p_to_idx) else (bisect_left(m["pulses"], entry_pulse) - 1)


def _adverse_ret(closes: list[int], idx_prev: int, win: int, sign: float) -> float | None:
    return (((closes[idx_prev] / closes[idx_prev - win]) - 1.0) * 10_000.0 * sign) if (idx_prev >= win and closes[idx_prev - win] > 0) else None


def _hawkes_z_slice(hr: list[float], idx_prev: int) -> float | None:
    if idx_prev < 0:
        return None
    win = hr[max(0, idx_prev - 239) : idx_prev + 1]
    if len(win) < 2:
        return 0.0
    mu = sum(win) / len(win)
    var = sum((v - mu) * (v - mu) for v in win) / len(win)
    return (hr[idx_prev] - mu) / math.sqrt(var) if var > 1e-24 else 0.0


def _build_hawkes_stats(hr: list[float]) -> tuple[list[float], list[float]]:
    n, sx, sx2 = len(hr), 0.0, 0.0
    mus, stds = [0.0] * n, [0.0] * n
    for i, v in enumerate(hr):
        sx, sx2 = sx + v, sx2 + v * v
        if i >= 240:
            old = hr[i - 240]
            sx, sx2 = sx - old, sx2 - old * old
        if (i & 255) == 0 and i >= 240:
            win = hr[i - 239 : i + 1]
            mu = sum(win) / 240.0
            sx, sx2, var = mu * 240.0, sum(x * x for x in win), sum((x - mu) * (x - mu) for x in win) / 240.0
        else:
            cnt = 240 if i >= 239 else (i + 1)
            mu, var = sx / cnt, max(0.0, (sx2 / cnt) - (sx / cnt) ** 2)
        mus[i], stds[i] = mu, (math.sqrt(var) if (i >= 1 and var > 1e-24) else 0.0)
    return mus, stds


def build_entry_ctx(snap: dict[str, Any]) -> dict[str, Any]:
    """Precompute strictly causal per-symbol series and open-slot indices for fast batch extraction."""
    mkt, path_prefix, hawkes_stats = snap["market_1m"], {}, {}
    for sym, m in mkt.items():
        closes = m["close_e8"]
        pref, acc = [0] * len(closes), 0
        for i in range(1, len(closes)):
            acc += abs(closes[i] - closes[i - 1])
            pref[i] = acc
        path_prefix[sym], hawkes_stats[sym] = pref, _build_hawkes_stats(m["hawkes_rho"])
    shared_pulses, adv_long, adv_short, valid_cnt = None, [], [], []
    if mkt and all(m["pulses"] is (ref := next(iter(mkt.values()))["pulses"]) or m["pulses"] == ref for m in mkt.values()):
        shared_pulses, nb = ref, len(ref)
        adv_long, adv_short, valid_cnt = [0] * nb, [0] * nb, [0] * nb
        for m in mkt.values():
            closes = m["close_e8"]
            for i in range(60, nb):
                if (c0 := closes[i - 60]) > 0:
                    valid_cnt[i] += 1
                    adv_long[i] += closes[i] < c0
                    adv_short[i] += closes[i] > c0
    ent_k, cls_k, opn_k = defaultdict(list), defaultdict(list), defaultdict(list)
    for t in snap["trades"]:
        if t["entry_ts_ms"] < t["close_ts_ms"]:
            k = (t["arm"], t["tier"], t["side"])
            ent_k[k].append(int(t["entry_ts_ms"]))
            cls_k[k].append(int(t["close_ts_ms"]))
    for op in snap.get("open_positions", []):
        opn_k[(op["arm"], op["tier"], op["side"])].append(int(op["entry_ts_ms"]))
    for d in (ent_k, cls_k, opn_k):
        for v in d.values():
            v.sort()
    raw_m4 = snap.get("regime_1m", {}).get("med4h_by_sym", {})
    return {"path_prefix": path_prefix, "hawkes_stats": hawkes_stats, "med4h_pre": {s: raw_m4[s] for s, m in mkt.items() if s in raw_m4 and len(raw_m4[s]) == len(m["sig60_bps"])}, "med_cache": {}, "shared_pulses": shared_pulses, "adv_long": adv_long, "adv_short": adv_short, "valid_cnt": valid_cnt, "ent_k": ent_k, "cls_k": cls_k, "opn_k": opn_k}


def _cached_med(ctx: dict[str, Any] | None, sym: str, tag: str, arr: list[float], idx_prev: int, win: int) -> float | None:
    if idx_prev < 0:
        return None
    if ctx is None:
        return _median(arr[max(0, idx_prev - win + 1) : idx_prev + 1])
    key = (sym, tag, idx_prev)
    if (val := ctx["med_cache"].get(key)) is None:
        val = ctx["med_cache"][key] = _median(arr[max(0, idx_prev - win + 1) : idx_prev + 1])
    return val


def extract_entry_features_causal(snap: dict[str, Any], trade: dict[str, Any], ctx: dict[str, Any] | None = None) -> dict[str, Any]:
    """Extract 22 strictly causal pre-entry features (bars <= entry_pulse - 1) and utc_bucket."""
    mkt, sym, side = snap["market_1m"], trade["symbol"], trade["side"]
    ep, et, arm, tier = int(trade["entry_pulse"]), int(trade["entry_ts_ms"]), trade["arm"], trade["tier"]
    is_long = side == "Long"
    sign, m = (-1.0 if is_long else 1.0), mkt.get(sym)
    idx_prev = _prev_idx(m, ep)
    if ctx is not None:
        k = (arm, tier, side)
        open_slots = (bisect_left(ctx["ent_k"].get(k, ()), et) - bisect_right(ctx["cls_k"].get(k, ()), et)) + bisect_left(ctx["opn_k"].get(k, ()), et)
    else:
        open_slots = sum(1 for t in snap["trades"] if t["arm"] == arm and t["tier"] == tier and t["side"] == side and t["entry_ts_ms"] < et < t["close_ts_ms"]) + sum(1 for op in snap.get("open_positions", []) if op["arm"] == arm and op["tier"] == tier and op["side"] == side and op["entry_ts_ms"] < et)
    out: dict[str, Any] = {fn: None for fn in FEATURE_NAMES}
    out["open_slots_same_side_at_entry"], out["utc_bucket"] = int(open_slots), _utc_bucket(et)
    if m is not None and idx_prev >= 0:
        sig60, closes = m["sig60_bps"], m["close_e8"]
        es60 = float(sig60[idx_prev])
        med_2h = _cached_med(ctx, sym, "s120", sig60, idx_prev, 120)
        med_4h = float(ctx["med4h_pre"][sym][idx_prev]) if (ctx is not None and sym in ctx["med4h_pre"]) else _cached_med(ctx, sym, "s240", sig60, idx_prev, 240)
        out["entry_sig60"], out["med_2h"], out["med_4h"] = es60, med_2h, med_4h
        out["ratio_sig60_med4h"] = (es60 / med_4h) if (med_4h is not None and med_4h > 0.0) else None
        out["adverse_ret_15m"] = _adverse_ret(closes, idx_prev, 15, sign)
        out["adverse_ret_1h"] = _adverse_ret(closes, idx_prev, 60, sign)
        out["adverse_ret_4h"] = _adverse_ret(closes, idx_prev, 240, sign)
        out["adverse_ret_6h"] = _adverse_ret(closes, idx_prev, 360, sign)
        if idx_prev >= 30:
            p30 = (ctx["path_prefix"][sym][idx_prev] - ctx["path_prefix"][sym][idx_prev - 30]) if ctx is not None else sum(abs(closes[j] - closes[j - 1]) for j in range(idx_prev - 29, idx_prev + 1))
            out["er_30m"] = (abs(closes[idx_prev] - closes[idx_prev - 30]) / p30) if p30 > 0 else 0.0
        if idx_prev >= 120:
            p120 = (ctx["path_prefix"][sym][idx_prev] - ctx["path_prefix"][sym][idx_prev - 120]) if ctx is not None else sum(abs(closes[j] - closes[j - 1]) for j in range(idx_prev - 119, idx_prev + 1))
            out["er_2h"] = (abs(closes[idx_prev] - closes[idx_prev - 120]) / p120) if p120 > 0 else 0.0
        out["max_abs_basis_1m_bps"], out["funding_rate_e8"] = float(m["max_abs_basis_1m_bps"][idx_prev]), int(m["funding_rate_e8"][idx_prev])
        l1_col = m["min_bid_l1_usd"] if is_long else m["min_ask_l1_usd"]
        adv_l1, med_l1 = float(l1_col[idx_prev]), _cached_med(ctx, sym, "bid240" if is_long else "ask240", l1_col, idx_prev, 240)
        out["adverse_l1_usd"] = adv_l1
        out["log_l1_ratio_sym_vs_med4h"] = math.log(adv_l1 / med_l1) if (adv_l1 > 0.0 and med_l1 is not None and med_l1 > 0.0) else None
        buy, sell = float(m["buy_vol_usd"][idx_prev]), float(m["sell_vol_usd"][idx_prev])
        out["adverse_ofi_1m"] = (((buy - sell) / (buy + sell)) * sign) if (buy + sell) > 0.0 else 0.0
        hr_arr = m["hawkes_rho"]
        hr_val = float(hr_arr[idx_prev])
        out["hawkes_rho"], out["spread_max_1m_bps"] = hr_val, float(m["spread_max_1m_bps"][idx_prev])
        if ctx is not None:
            mus, stds = ctx["hawkes_stats"][sym]
            out["hawkes_z_w240"] = ((hr_val - mus[idx_prev]) / stds[idx_prev]) if stds[idx_prev] > 0.0 else 0.0
        else:
            out["hawkes_z_w240"] = _hawkes_z_slice(hr_arr, idx_prev)
    elif trade.get("entry_sig60_bps") is not None:
        out["entry_sig60"] = float(trade["entry_sig60_bps"])
    if (btc_m := mkt.get("BTCUSDT")) is not None and (btc_prev := _prev_idx(btc_m, ep)) >= 0:
        out["btc_adverse_ret_1h"] = _adverse_ret(btc_m["close_e8"], btc_prev, 60, sign)
        out["btc_adverse_ret_4h"] = _adverse_ret(btc_m["close_e8"], btc_prev, 240, sign)
    if ctx is not None and ctx["shared_pulses"] is not None:
        if idx_prev >= 60 and ctx["valid_cnt"][idx_prev] > 0:
            out["universe_breadth_adverse_1h"] = 100.0 * (ctx["adv_long"][idx_prev] if is_long else ctx["adv_short"][idx_prev]) / ctx["valid_cnt"][idx_prev]
    else:
        adv_c = val_c = 0
        for sm in mkt.values():
            sp = _prev_idx(sm, ep)
            if sp >= 60 and sm["close_e8"][sp - 60] > 0:
                val_c += 1
                c0, c1 = sm["close_e8"][sp - 60], sm["close_e8"][sp]
                adv_c += 1 if ((is_long and c1 < c0) or (not is_long and c1 > c0)) else 0
        if val_c > 0:
            out["universe_breadth_adverse_1h"] = 100.0 * adv_c / val_c
    return out


def _mw_from_groups(l_grp: dict[Any, list[float]], t_grp: dict[Any, list[float]], need_med: bool = False) -> dict[str, Any]:
    conc = ties = pairs = matched_strata = n_liq = n_tp = 0
    l_all, t_all, w_diff = [], [], 0.0
    for sk, lv in l_grp.items():
        if not (tv := t_grp.get(sk)):
            continue
        matched_strata, m, n = matched_strata + 1, len(lv), len(tv)
        n_liq, n_tp = n_liq + m, n_tp + n
        tv_s = sorted(tv)
        for x in lv:
            lt = bisect_left(tv_s, x)
            conc, ties, pairs = conc + lt, ties + (bisect_right(tv_s, x) - lt), pairs + n
        if need_med:
            l_all.extend(lv)
            t_all.extend(tv)
            w_diff += m * ((_median(lv) or 0.0) - (float(tv_s[n >> 1]) if (n & 1) else 0.5 * (tv_s[(n >> 1) - 1] + tv_s[n >> 1])))
    res: dict[str, Any] = {"auroc": ((conc + 0.5 * ties) / pairs) if pairs > 0 else None, "matched_strata": matched_strata, "matched_pairs": pairs, "n_liq": n_liq, "n_tp": n_tp}
    if need_med:
        l_med, t_med = _median(l_all), _median(t_all)
        res.update({"liq_median": l_med, "tp_median": t_med, "raw_median_diff": (l_med - t_med) if (l_med is not None and t_med is not None) else None, "matched_median_diff": (w_diff / n_liq) if n_liq > 0 else None})
    return res


def compute_matched_auroc(liq_rows: list[dict[str, Any]], tp_rows: list[dict[str, Any]], feat: str, strata_fn: Callable[[dict[str, Any]], Any], mid_pulse: int = 2681, include_raw: bool = True) -> dict[str, Any]:
    """Compute within-stratum pooled Mann-Whitney AUROC and H1/H2 temporal stability."""
    l_grp, t_grp, l_h1, t_h1, l_h2, t_h2, l_raw, t_raw = defaultdict(list), defaultdict(list), defaultdict(list), defaultdict(list), defaultdict(list), defaultdict(list), [], []
    for r in liq_rows:
        if (v := r.get(feat)) is not None:
            fv, sk, ep = float(v), strata_fn(r), r.get("entry_pulse")
            l_raw.append(fv)
            l_grp[sk].append(fv)
            if ep is not None:
                (l_h1 if int(ep) <= mid_pulse else l_h2)[sk].append(fv)
    for r in tp_rows:
        if (v := r.get(feat)) is not None:
            fv, sk = float(v), strata_fn(r)
            if include_raw:
                t_raw.append(fv)
            if sk in l_grp:
                t_grp[sk].append(fv)
                if (ep := r.get("entry_pulse")) is not None:
                    (t_h1 if int(ep) <= mid_pulse else t_h2)[sk].append(fv)
    overall = _mw_from_groups(l_grp, t_grp, need_med=True)
    raw_auc = _mw_from_groups({0: l_raw}, {0: t_raw})["auroc"] if (include_raw and l_raw and t_raw) else None
    h1, h2 = _mw_from_groups(l_h1, t_h1), _mw_from_groups(l_h2, t_h2)
    a1, a2 = h1["auroc"], h2["auroc"]
    stab = ("INSUFFICIENT_HALF" if (a1 is None or a2 is None) else "STABLE_POS" if (a1 >= 0.53 and a2 >= 0.53) else "STABLE_NEG" if (a1 <= 0.47 and a2 <= 0.47) else "SIGN_FLIP" if ((a1 >= 0.53 and a2 <= 0.47) or (a1 <= 0.47 and a2 >= 0.53)) else "NOISE")
    return {"feature": feat, **overall, "raw_auroc": raw_auc, "h1_auroc": a1, "h1_pairs": h1["matched_pairs"], "h1_strata": h1["matched_strata"], "h2_auroc": a2, "h2_pairs": h2["matched_pairs"], "h2_strata": h2["matched_strata"], "stability": stab}


def _classify_liqs(snap: dict[str, Any], liq_trades: list[dict[str, Any]], liq_feats: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    reg, mkt = snap["regime_1m"], snap["market_1m"]
    a24_rel, a24_iv, vc_pulses = reg.get("a24_release_pulses", {}), reg.get("a24_intervals", {}), reg.get("vol_cap_pulses", {})
    sym_rel: dict[str, list[int]] = defaultdict(list)
    for (_a, s), rs in a24_rel.items():
        sym_rel[s].extend(rs)
    syms_a24, closes_sym, cls_map = set(sym_rel) | {s for (_a, s), iv in a24_iv.items() if iv}, defaultdict(list), {}
    for t in liq_trades:
        closes_sym[t["symbol"]].append((int(t["close_ts_ms"]), _trade_key(t)))
    for t in liq_trades:
        k, arm, sym, ep, et = _trade_key(t), t["arm"], t["symbol"], int(t["entry_pulse"]), int(t["entry_ts_ms"])
        f = liq_feats[k]
        sig60 = f["entry_sig60"] if f["entry_sig60"] is not None else float(t["entry_sig60_bps"])
        a24_any, a24_arm = any(r <= ep for r in sym_rel.get(sym, ())), any(r <= ep for r in a24_rel.get((arm, sym), ()))
        a24_post = a24_arm if t["is_f3"] else a24_any
        after = any(ok != k and 0 < (et - cms) <= AFTERSHOCK_WINDOW_MS for cms, ok in closes_sym[sym])
        vc = any(ep - VOLCAP_WINDOW_PULSES <= p <= ep - 1 for p in vc_pulses.get((arm, sym), ()))
        if not vc and sym in mkt:
            lo, hi = bisect_left(mkt[sym]["pulses"], ep - VOLCAP_WINDOW_PULSES), bisect_left(mkt[sym]["pulses"], ep)
            vc = any(mkt[sym]["sig60_bps"][i] >= VOLCAP_SIG60_BPS for i in range(lo, hi))
        tag = ("EDEN_POST_RELEASE" if a24_post else "EDEN_PRE_RELEASE") if sym in syms_a24 else ("AFTERSHOCK_SAME_SYM" if after else "POST_VOLCAP_REBOUND" if vc else "HOT_ENTRY" if sig60 > HOT_ENTRY_SIG60_BPS else "PURE_CALM_SWAN")
        cls_map[k] = {"class_tag": tag, "a24_post_release": a24_post, "a24_post_release_any_sym": a24_any, "aftershock_6h": after, "post_volcap_60m": vc, "entry_sig60_bps": float(sig60)}
    return cls_map


def _event_member_keys(ev: dict[str, Any]) -> list[str]:
    for field in ("trade_keys", "member_keys", "members", "trades"):
        if raw := ev.get(field):
            out = [it if isinstance(it, str) else _trade_key(it) if isinstance(it, dict) and "arm" in it and "tier" in it and "trade_id" in it else f"{it[0]}|{it[1]}|{it[2]}" for it in raw if isinstance(it, (str, dict, tuple, list)) and (not isinstance(it, (tuple, list)) or len(it) == 3)]
            if out:
                return out
    rep = ev.get("rep_trade_key") or ev.get("representative_key")
    return [str(rep)] if rep else []


def _summarize_group(items: list[dict[str, Any]], tags: list[str]) -> dict[str, Any]:
    counts, net_e8, margin_e8 = {c: 0 for c in ENTRY_CLASSES}, {c: 0 for c in ENTRY_CLASSES}, {c: 0 for c in ENTRY_CLASSES}
    for it, tag in zip(items, tags):
        counts[tag] = counts.get(tag, 0) + 1
        net_e8[tag] = net_e8.get(tag, 0) + int(it.get("net_e8", it.get("rep_net_e8", 0)))
        margin_e8[tag] = margin_e8.get(tag, 0) + int(it.get("margin_lost_e8", 0))
    tot = len(items)
    return {"total": tot, "counts": counts, "pct": {c: (100.0 * counts[c] / tot if tot else 0.0) for c in ENTRY_CLASSES}, "net_e8": net_e8, "margin_lost_e8": margin_e8}


def _scope_cmp(liq_rows: list[dict[str, Any]], tp_rows: list[dict[str, Any]], mid_pulse: int) -> dict[str, Any]:
    strata_fn = lambda r: (r["arm"], r["symbol"], r["side"])
    lc, tc, tl, tt, ub_stats = Counter(r["utc_bucket"] for r in liq_rows), Counter(r["utc_bucket"] for r in tp_rows), len(liq_rows), len(tp_rows), {}
    l_base = [{"_s": (r["arm"], r["symbol"], r["side"]), "entry_pulse": r["entry_pulse"], "_ub": 0.0, "_b": r["utc_bucket"]} for r in liq_rows]
    l_sks = {d["_s"] for d in l_base}
    t_base = [{"_s": sk, "entry_pulse": r["entry_pulse"], "_ub": 0.0, "_b": r["utc_bucket"]} for r in tp_rows if (sk := (r["arm"], r["symbol"], r["side"])) in l_sks]
    for b in UTC_BUCKETS:
        for d in l_base + t_base:
            d["_ub"] = 1.0 if d["_b"] == b else 0.0
        mw = compute_matched_auroc(l_base, t_base, "_ub", lambda r: r["_s"], mid_pulse=mid_pulse, include_raw=False)
        ln, tn = lc[b], tc[b]
        ub_stats[b] = {"liq_n": ln, "tp_n": tn, "total_n": ln + tn, "liq_share_pct": (100.0 * ln / tl if tl else 0.0), "tp_share_pct": (100.0 * tn / tt if tt else 0.0), "liq_rate_pct": (100.0 * ln / (ln + tn) if (ln + tn) else 0.0), "matched_auroc": mw["auroc"], "stability": mw["stability"]}
    return {"n_liq": tl, "n_tp": tt, "features": [compute_matched_auroc(liq_rows, tp_rows, fn, strata_fn, mid_pulse=mid_pulse) for fn in FEATURE_NAMES], "utc_bucket_stats": ub_stats}


def run_mod_b(snap: dict[str, Any], events_neff: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Run Module B: causal entry features, physical regime classification, and Simpson-matched AUROCs."""
    ctx, mid_pulse = build_entry_ctx(snap), int(snap["meta"]["mid_pulse"])
    liq_trades = [t for t in snap["trades"] if t["exit_reason"] == "IsolatedLiquidation"]
    liq_feats, liq_rows, tp_rows = {}, [], []
    for t in snap["trades"]:
        is_liq, is_tp = t["exit_reason"] == "IsolatedLiquidation", t["exit_reason"] in TP_EXITS
        if not (is_liq or (is_tp and t["is_dedup_ex_v2"])):
            continue
        f = extract_entry_features_causal(snap, t, ctx=ctx)
        row = {"arm": t["arm"], "symbol": t["symbol"], "side": t["side"], "entry_pulse": t["entry_pulse"], "is_f3": t["is_f3"], "is_dedup_ex_v2": t["is_dedup_ex_v2"], **f}
        if is_liq:
            liq_feats[_trade_key(t)], _ = f, liq_rows.append(row)
        else:
            tp_rows.append(row)
    trade_cls = _classify_liqs(snap, liq_trades, liq_feats)
    ev_list, event_cls, ev_tags = events_neff or [], {}, []
    for idx, ev in enumerate(ev_list):
        eid = str(ev.get("event_id", ev.get("id", idx)))
        tags = [trade_cls[mk]["class_tag"] for mk in _event_member_keys(ev) if mk in trade_cls]
        etag = min(tags, key=lambda c: CLASS_RANK[c]) if tags else "PURE_CALM_SWAN"
        event_cls[eid] = etag
        ev_tags.append(etag)
    summary = {
        "All-11": _summarize_group(liq_trades, [trade_cls[_trade_key(t)]["class_tag"] for t in liq_trades]),
        "F3": _summarize_group([t for t in liq_trades if t["is_f3"]], [trade_cls[_trade_key(t)]["class_tag"] for t in liq_trades if t["is_f3"]]),
        "dedup_ex_v2": _summarize_group([t for t in liq_trades if t["is_dedup_ex_v2"]], [trade_cls[_trade_key(t)]["class_tag"] for t in liq_trades if t["is_dedup_ex_v2"]]),
        "n_eff": _summarize_group(ev_list, ev_tags),
    }
    return {"trade_classifications": trade_cls, "event_classifications": event_cls, "entry_class_summary": summary, "matched_comparison_f3": _scope_cmp([r for r in liq_rows if r["is_f3"]], [r for r in tp_rows if r["is_f3"]], mid_pulse), "matched_comparison_dedup_ex_v2": _scope_cmp([r for r in liq_rows if r["is_dedup_ex_v2"]], tp_rows, mid_pulse), "per_trade_entry_features": liq_feats}
