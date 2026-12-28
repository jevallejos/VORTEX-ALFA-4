"""Exact E0/E1/E2 (H43-09 L5) Friction Engine & Clean-Universe i128 E8 Simulator (112h)."""

from __future__ import annotations

from collections import defaultdict
import bisect, math
from pathlib import Path
from typing import Any

from lab_v44_vault15_simple.mod_sim_vault15 import FAM_GROUPS, _build_symbol_hourly, _max_dd_pct, _pct, _r
from lab_v44_vault15_simple.mod_stream_ledger import read_jsonl_safe
from lab_v44_vault_tier_opt1.mod_sim_opt1_hwm import (
    SCALES, _build_base_state_filtered, _open_upnl_taker, _pack_metrics, _red_upnl_stats, _tps_metrics, apply_opt1_hwm_step,
)
from lab_v44_vault_tier_opt1.mod_stats_opt1 import _check_parity_vs_baseline
from . import (
    ARM_FAMILY, ARM_VAULT_DIR, CLEAN_UNIVERSES, DEEP_VAULT_RULES, E8, FAMILIES, H43_09_L5_E2_FORMULA,
    MAKER_TAKER_FEE_SPLIT_BPS, REAL_TIERS, REF_ARMS, RULE_SPECS, SIM_REF_BASES, SIM_V2_BASES, TARGET_ARMS,
    TIER_W0_E8, V2_ARMS, eval_h43_09_l5_e2, resolve_opt1_divisor, usd_e8, variant_key,
)

REF_BASE_SPECS = (("REF_ACTUAL", (("REF_ACTUAL", "ACTUAL"), (variant_key("REF_ACTUAL", "R2D1_5BP"), "R2D1_5BP"))),
                  *tuple((m, tuple((variant_key(m, r), r) for r in DEEP_VAULT_RULES)) for m in SIM_REF_BASES))
V2_BASE_SPECS = (("V2_ACTUAL", (("V2_ACTUAL", "ACTUAL"), (variant_key("V2_ACTUAL", "R2D1_5BP"), "R2D1_5BP"))),
                 *tuple((m, tuple((variant_key(m, r), r) for r in DEEP_VAULT_RULES)) for m in SIM_V2_BASES))
REF_VARIANTS, V2_VARIANTS = tuple(v for _, vs in REF_BASE_SPECS for v, _ in vs), tuple(v for _, vs in V2_BASE_SPECS for v, _ in vs)
TAKER_CATS, _REAL_TIERS_SET, _SIMPLE_RULES = ("CycleFlushV2", "L2A", "L2B", "AntiStubTaker"), frozenset(REAL_TIERS), frozenset(DEEP_VAULT_RULES)


def _load_l5_and_funding(
    vault_dir: Path, ref_fund_map: dict[tuple[str, str, int], list[tuple[int, int]]],
) -> tuple[dict[str, tuple[list[int], list[int], list[int]]], dict[tuple[str, str, int], list[tuple[int, int]]]]:
    """Read L5 bid/ask depth from market_1m.jsonl and supplement V2 funding_settlement events."""
    vdir, (rows, _, cm0) = Path(vault_dir), read_jsonl_safe(Path(vault_dir) / "market_1m.jsonl")
    if cm0 != 0: raise ValueError(f"market_1m.jsonl corrupt_mid={cm0} != 0")
    ts_m, bid_m, ask_m = defaultdict(list), defaultdict(list), defaultdict(list)
    for row in rows:
        ts = int(row.get("ts_ns") or 0)
        for s in row.get("symbols", ()):
            if sym := str(s.get("symbol") or ""):
                ts_m[sym].append(ts); bid_m[sym].append(int(s.get("min_bid_l5_e8") or 0)); ask_m[sym].append(int(s.get("min_ask_l5_e8") or 0))
    fund_map: dict[tuple[str, str, int], list[tuple[int, int]]] = {k: list(v) for k, v in ref_fund_map.items()}
    for arm in V2_ARMS:
        if not (ev_path := vdir / ARM_VAULT_DIR[arm] / "events.jsonl").is_file(): continue
        events, _, cm = read_jsonl_safe(ev_path)
        if cm != 0: raise ValueError(f"{arm} events.jsonl corrupt_mid={cm} != 0")
        raw: dict[tuple[str, str, int], list[tuple[int, int]]] = defaultdict(list)
        for ev in events:
            if ev.get("event_type") == "funding_settlement" and str(ev.get("tier") or "") in _REAL_TIERS_SET:
                raw[(arm, str(ev["tier"]), int(ev.get("trade_id") or 0))].append((int(ev.get("ts_ns") or 0), int(ev.get("funding_cost_e8") or 0)))
        for k, v in raw.items(): fund_map[k] = sorted(v)
    return {s: (ts_m[s], bid_m[s], ask_m[s]) for s in ts_m}, fund_map


def _nearest_l5_e8(l5_idx: dict[str, tuple[list[int], list[int], list[int]]], sym: str, side: str, ts_ns: int) -> int:
    if not (entry := l5_idx.get(sym)) or not entry[0]: return 0
    ts_l, bid_l, ask_l = entry
    i = bisect.bisect_left(ts_l, ts_ns)
    b = 0 if i <= 0 else (len(ts_l) - 1 if i >= len(ts_l) else (i - 1 if (ts_ns - ts_l[i - 1]) <= (ts_l[i] - ts_ns) else i))
    return bid_l[b] if side == "Long" else ask_l[b]


def _classify_taker_trade(tr: dict[str, Any]) -> tuple[str, bool, int] | None:
    er, ex_not = str(tr.get("exit_reason") or ""), (int(tr.get("exit_px_e8") or 0) * int(tr.get("qty_e8") or tr.get("filled_qty_e8") or 0)) // E8 or int(tr.get("filled_notional_e8") or 0)
    if er == "CycleFlushV2": return "CycleFlushV2", True, ex_not
    if er == "PruneEmergency": return (pc, True, ex_not) if (pc := str(tr.get("prune_class") or "").upper()) in ("L2A", "L2B") else None
    if er == "PruneAntiStub" and (int(tr.get("fee_out_e8") or 0) * 10_000.0 / max(ex_not, 1) > MAKER_TAKER_FEE_SPLIT_BPS): return "AntiStubTaker", False, ex_not
    return None


def _extract_taker_events(ctx: dict[str, Any], l5_idx: dict[str, tuple[list[int], list[int], list[int]]]) -> tuple[dict[tuple[str, str], list[dict[str, Any]]], dict[str, Any]]:
    """Detect all Taker closes across the 24 portfolios and score exact H43-09 L5 E2 slippage."""
    by_port, all_evs = {}, []
    for arm in TARGET_ARMS:
        for tier in REAL_TIERS:
            pf, evs = (ctx.get("portfolios") or {}).get((arm, tier)), []
            for tr in (pf["trades"] if pf else ()):
                if (cls := _classify_taker_trade(tr)) is None: continue
                cat, is_vc, ex_not = cls
                sym, side, cts = str(tr["symbol"]), str(tr.get("side") or "Long"), int(tr["close_ts_ns"])
                fee_out, bv01, opp = max(0, int(tr.get("fee_out_e8") or 0)), _nearest_l5_e8(l5_idx, sym, side, cts), int(tr.get("exit_opp_l5_e8") or 0)
                min_l5 = min(pos) if (pos := [v for v in (bv01, opp) if v > 0]) else 0
                ratio, extra_bps, slip_e8, gt20, gt100 = eval_h43_09_l5_e2(ex_not, min_l5)
                ev = {"arm": arm, "tier": tier, "family": ARM_FAMILY[arm], "trade_id": int(tr["trade_id"]), "symbol": sym, "side": side, "category": cat,
                      "is_vault_cycle_l2": is_vc, "close_ts_ns": cts, "exit_notional_e8": ex_not, "fee_out_e8": fee_out, "bv01_l5_e8": bv01, "opp_l5_e8": opp,
                      "min_l5_e8": min_l5, "ratio": _r(ratio, 6), "extra_bps": _r(extra_bps, 4), "slip_e8": slip_e8, "gt20": gt20, "gt100": gt100}
                evs.append(ev); all_evs.append(ev)
            evs.sort(key=lambda e: (e["close_ts_ns"], e["trade_id"])); by_port[(arm, tier)] = evs
    def _sum_cat(rows: list[dict[str, Any]], is_vc_flag: bool | None) -> dict[str, Any]:
        ex_n, fee, slp = sum(r["exit_notional_e8"] for r in rows), sum(r["fee_out_e8"] for r in rows), sum(r["slip_e8"] for r in rows)
        by_fam = {f: {"count": len(fr), "gt20_cnt": sum(int(r["gt20"]) for r in fr), "gt100_cnt": sum(int(r["gt100"]) for r in fr),
                      "taker_fee_usd": usd_e8(sum(r["fee_out_e8"] for r in fr)), "e2_slip_usd": usd_e8(sum(r["slip_e8"] for r in fr))}
                  for f in FAMILIES for fr in ([r for r in rows if r["family"] == f],)}
        out = {"count": len(rows), "gt20_cnt": sum(int(r["gt20"]) for r in rows), "gt100_cnt": sum(int(r["gt100"]) for r in rows),
               "max_ratio": _r(max((r["ratio"] for r in rows), default=0.0), 4), "max_extra_bps": _r(max((r["extra_bps"] for r in rows), default=0.0), 4),
               "exit_notional_e8": ex_n, "exit_notional_usd": usd_e8(ex_n), "taker_fee_e8": fee, "taker_fee_usd": usd_e8(fee),
               "e2_slip_e8": slp, "e2_slip_usd": usd_e8(slp), "e0_to_e2_total_e8": fee + slp, "e0_to_e2_total_usd": usd_e8(fee + slp), "by_family": by_fam}
        if is_vc_flag is not None: out["is_vault_cycle_l2"] = is_vc_flag
        return out
    return by_port, {**{c: _sum_cat([e for e in all_evs if e["category"] == c], c != "AntiStubTaker") for c in TAKER_CATS}, "TOTAL": _sum_cat(all_evs, None)}


def _build_base_state_clean(
    pf: dict[str, Any], pts: list[int], rn_act: list[int], upnl_act: list[int], raw_legs: list[dict[str, Any]],
    volcap_ftids: frozenset[int], excl_syms: frozenset[str],
    fund_ev_map: dict[tuple[str, str, int], list[tuple[int, int]]], bar_idx: dict[str, tuple[list[int], list[int]]],
) -> dict[str, Any]:
    """Exact clean-universe base state excluding both closed trades and open_positions in excl_syms."""
    sym_tids = frozenset(int(t["trade_id"]) for t in pf["trades"] if str(t.get("symbol") or "") in excl_syms) if excl_syms else frozenset()
    excl_ops = [op for op in (pf.get("open_positions") or ()) if str(op.get("symbol") or "") in excl_syms] if excl_syms else []
    base = _build_base_state_filtered(pf, pts, rn_act, upnl_act, raw_legs, volcap_ftids | sym_tids, fund_ev_map, bar_idx)
    base["volcap_tids"], base["sym_excl_hit"] = volcap_ftids & base["filtered_tids"], bool(sym_tids or excl_ops)
    if not excl_ops: return base
    w0, n, arm, tier, op_diff_rn, op_upnl, op_deltas = int(pf["w0_e8"]), len(pts), str(pf["arm"]), str(pf["tier"]), [0] * len(pts), [0] * len(pts), []
    for op in excl_ops:
        ets, ofee, ofund = int(op.get("entry_ts_ns") or 0), int(op.get("open_fee_e8") or 0), int(op.get("open_fund_e8") or 0)
        if n > 0: op_diff_rn[min(bisect.bisect_left(pts, ets), n - 1)] += ofee
        op_deltas.append((ets, ofee))
        if ofund != 0:
            fevs = [(int(ft), int(fc)) for ft, fc in (fund_ev_map.get((arm, tier, int(op.get("trade_id") or 0))) or ())]
            for ft, fc in (fevs if (fevs and sum(fc for _, fc in fevs) == ofund) else [(ets, ofund)]):
                if n > 0: op_diff_rn[min(bisect.bisect_left(pts, ft), n - 1)] += fc
                op_deltas.append((ft, fc))
        epx, qty, sym, side = int(op.get("entry_px_e8") or 0), int(op.get("qty_e8") or 0), str(op["symbol"]), str(op.get("side") or "Long")
        for p in range(bisect.bisect_left(pts, ets), max(0, n - 1)): op_upnl[p] -= _open_upnl_taker(bar_idx, sym, side, epx, qty, pts[p])
        if n > 0: op_upnl[n - 1] -= int(op.get("upnl_e8") or 0)
    rn_s, up_s, em_n, em_s, acc = base["realized_sim"], base["upnl_sim"], base["e_mtm_net"], base["e_mtm_sim"], 0
    for p in range(n):
        acc += op_diff_rn[p]; rn_s[p] += acc; up_s[p] += op_upnl[p]; em_n[p], em_s[p] = rn_s[p] + up_s[p], w0 + rn_s[p] + up_s[p]
    op_deltas.sort(key=lambda x: x[0]); od_ts, od_pref, od_acc = [x[0] for x in op_deltas], [], 0
    for _, dv in op_deltas: od_acc += dv; od_pref.append(od_acc)
    leg_ci, skip_tids = {int(lg["trade_id"]): lg.get("cf_close_pseq_idx") for lg in base["rev_legs"]}, base["rev_tids"] | base["filtered_tids"]
    for ev in base["stream"]:
        ci = leg_ci.get(ev["tid"]) if ev["is_cf"] == 1 else None
        if ci is not None and 0 <= int(ci) < n: ev["rn_sim"] = rn_s[int(ci)]
        else: ev["rn_sim"] += od_pref[k - 1] if (k := bisect.bisect_right(od_ts, ev["ts_ns"])) > 0 else 0
    ot = [int(op.get("entry_ts_ns") or 0) for op in (pf.get("open_positions") or ()) if str(op.get("symbol") or "") not in excl_syms]
    ot.extend(min(int(t.get("first_fill_ts_ns") or 0), int(t["close_ts_ns"])) for t in pf["trades"] if int(t["trade_id"]) not in skip_tids)
    for lg in base["rev_legs"]:
        fts = int((base["orig_by_tid"].get(int(lg["trade_id"])) or {}).get("first_fill_ts_ns") or 0)
        ot.append(min(fts, int(lg["cf_close_ts_ns"])) if (lg.get("outcome") != "OPEN_AT_EOF" and lg.get("cf_close_ts_ns") is not None) else fts)
    base["open_times"] = sorted(ot)
    return base


def _e2_fields(em_net: int, e0_e1: int, vc_slp: int, as_slp: int, vr_fric: int) -> dict[str, Any]:
    e1_e2, e0, e1, e2 = vc_slp + as_slp, em_net + e0_e1, em_net, em_net - (vc_slp + as_slp)
    if not (mono := (e0 >= e1 >= e2)): raise AssertionError(f"Non-monotonic E0/E1/E2: E0={e0}, E1={e1}, E2={e2}")
    return {"e0_mtm_net_e8": e0, "e0_mtm_net_usd": usd_e8(e0), "e1_mtm_net_e8": e1, "e1_mtm_net_usd": usd_e8(e1),
            "e2_mtm_net_e8": e2, "e2_mtm_net_usd": usd_e8(e2), "e0_e1_taker_fee_e8": e0_e1, "e0_e1_taker_fee_usd": usd_e8(e0_e1),
            "e1_e2_slip_e8": e1_e2, "e1_e2_slip_usd": usd_e8(e1_e2), "vault_cycle_l2_e2_slip_e8": vc_slp,
            "vault_cycle_l2_e2_slip_usd": usd_e8(vc_slp), "antistub_e2_slip_e8": as_slp, "antistub_e2_slip_usd": usd_e8(as_slp),
            "vault_rule_e2_friction_e8": vr_fric, "vault_rule_e2_friction_usd": usd_e8(vr_fric), "monotonic_e0_ge_e1_ge_e2": mono}


def _run_deep_variant(
    pf: dict[str, Any], base: dict[str, Any], base_mode: str, variant: str, rule: str, pts: list[int],
    vl_act: list[int], opw_ref: list[int], act_rn_tid: dict[int, int] | None, act_rn_crv: list[int] | None,
    fees: tuple[int, int, int, int], liq_ts: int | None, up_h: float, e2_stats: tuple[int, int, int], excl_syms: frozenset[str],
) -> tuple[dict[str, Any], list[int], list[int], list[int], list[tuple[int, int, str]], int, float]:
    w0, n, tier = int(pf["w0_e8"]), len(pts), str(pf["tier"])
    rn_sim, up_sim, e_mtm_sim, e_mtm_net, stream, open_times = base["realized_sim"], base["upnl_sim"], base["e_mtm_sim"], base["e_mtm_net"], base["stream"], base["open_times"]
    vl_cum = wsd = wc = win_sum = win_dsum = dep_cnt = proxy_rn_dlt = tr_tr = pl_tr = sk_oc = sk_oe = cl_c = sk_mc = sk_me = dw0 = dmtm = 0
    deposits, proxy_ev_dlts, skip_evts, ratios, divs = [], [], [], [], set()
    if rule == "ACTUAL":
        vl_sim, wc, win_sum = list(vl_act), sum(1 for e in stream if e["net_e8"] > 0), sum(e["net_e8"] for e in stream if e["net_e8"] > 0)
        act_p = [p for p in range(n) if vl_act[p] > (vl_act[p - 1] if p > 0 else 0)]
        dep_cnt, ratios, opw_sim, proxy_curve = len(act_p), [1.0] * len(stream), [w0 + rn_sim[p] - vl_sim[p] for p in range(n)], list(e_mtm_net)
        dw0, dmtm = sum(1 for p in act_p if opw_sim[p] < w0), sum(1 for p in act_p if (opw_sim[p] + vl_sim[p] + up_sim[p]) < w0)
    else:
        is_opt, w_base = rule in RULE_SPECS, w0
        if is_opt: prev_td = resolve_opt1_divisor(tier, w0, RULE_SPECS[rule][0]); divs.add(prev_td)
        for i, ev in enumerate(stream):
            ts, net, p_pre = ev["ts_ns"], ev["net_e8"], bisect.bisect_left(pts, ev["ts_ns"]) - 1
            rn_ref = (act_rn_tid[ev["tid"]] if (ev["is_cf"] == 0 and ev["tid"] in act_rn_tid) else (act_rn_crv[max(0, min(n - 1, bisect.bisect_right(pts, ts) - 1))] if n > 0 else 0)) if (act_rn_tid is not None and act_rn_crv is not None) else ev["rn_act"]
            ratio = max(0, w0 + ev["rn_sim"] - net - vl_cum) / max(1, w0 + rn_ref - net - (vl_act[p_pre] if p_pre >= 0 else 0))
            ev_dlt = int(round(net * ratio)) - net
            ratios.append(ratio); proxy_rn_dlt += ev_dlt; proxy_ev_dlts.append((ts, ev_dlt))
            opw_pre, up_live = w0 + ev["rn_sim"] - vl_cum, (up_sim[max(0, min(n - 1, bisect.bisect_right(pts, ts) - 1))] if n > 0 else 0)
            if is_opt:
                st = apply_opt1_hwm_step(opw_pre, vl_cum, up_live, w0, net, wsd, tier, rule)
                if (d := st["divisor"]) != prev_td: tr_tr, prev_td = tr_tr + 1, d
                divs.add(d); wsd = st["wins_since_deposit"]
                if net > 0: wc, win_sum, win_dsum = wc + 1, win_sum + net, win_dsum + d
                if (dep := st["deposit_e8"]) > 0: vl_cum, dep_cnt = vl_cum + dep, dep_cnt + 1; deposits.append((ts, dep))
                if st["skipped_opw_e8"] > 0: skip_evts.append((ts, st["skipped_opw_e8"], "opw"))
                if st["skipped_mtm_e8"] > 0: skip_evts.append((ts, st["skipped_mtm_e8"], "mtm"))
                sk_oc, sk_oe, cl_c = sk_oc + st["skipped_opw_cnt"], sk_oe + st["skipped_opw_e8"], cl_c + st["clamped_opw_cnt"]
                sk_mc, sk_me, dw0, dmtm = sk_mc + st["skipped_mtm_cnt"], sk_me + st["skipped_mtm_e8"], dw0 + st["decap_below_w0"], dmtm + st["decap_below_mtm_w0"]
            else:
                if net > 0: wc, win_sum = wc + 1, win_sum + net
                if bisect.bisect_right(open_times, ts) - (i + 1) == 0 and opw_pre >= w_base + (w_base * 5) // 10_000 and opw_pre > w0:
                    if (sw := min((opw_pre - w_base) // 2, opw_pre - w0)) > 0:
                        e_mtm_post = opw_pre + vl_cum + up_live
                        vl_cum, dep_cnt, w_base = vl_cum + sw, dep_cnt + 1, max(w0, opw_pre - sw)
                        deposits.append((ts, sw)); dw0 += int((opw_pre - sw) < w0); dmtm += int(e_mtm_post < w0)
        vl_sim, d_idx, n_dep, acc_vl = [0] * n, 0, len(deposits), 0
        for p in range(n):
            while d_idx < n_dep and deposits[d_idx][0] <= pts[p]: acc_vl, d_idx = acc_vl + deposits[d_idx][1], d_idx + 1
            vl_sim[p] = acc_vl
        opw_sim = [w0 + rn_sim[p] - vl_sim[p] for p in range(n)]
        if is_opt:
            div_mode, prev_pd = RULE_SPECS[rule][0], resolve_opt1_divisor(tier, w0, RULE_SPECS[rule][0])
            for opw_p in opw_sim:
                if (pd := resolve_opt1_divisor(tier, opw_p, div_mode)) != prev_pd: pl_tr, prev_pd = pl_tr + 1, pd
                divs.add(pd)
        proxy_curve, p_idx, n_pe, acc_pd = [0] * n, 0, len(proxy_ev_dlts), 0
        for p in range(n):
            while p_idx < n_pe and (proxy_ev_dlts[p_idx][0] <= pts[p] or p == n - 1): acc_pd, p_idx = acc_pd + proxy_ev_dlts[p_idx][1], p_idx + 1
            proxy_curve[p] = e_mtm_net[p] + acc_pd + int(round(up_sim[p] * (max(0.0, opw_sim[p]) / max(1, opw_ref[p])))) - up_sim[p]
    max_drift = 0
    for p in range(n):
        if (dp := (opw_sim[p] + vl_sim[p] + up_sim[p] - w0) - (rn_sim[p] + up_sim[p])) != 0: raise AssertionError(f"Drift {dp} at {pf['arm']}|{tier}|{variant} p={p}")
        max_drift = max(max_drift, abs(dp))
    eof_opw, eof_vl, eof_up, eof_rn, eof_net = opw_sim[-1], vl_sim[-1], up_sim[-1], rn_sim[-1], e_mtm_net[-1]
    min_opw, min_eff, (avg_red_e8, avg_red_pct, red_cnt) = min(opw_sim), min(opw_sim[p] + up_sim[p] for p in range(n)), _red_upnl_stats(opw_sim, up_sim, w0)
    d_eff = ((win_dsum / wc) if wc > 0 else float(resolve_opt1_divisor(tier, w0, RULE_SPECS[rule][0]))) if rule in RULE_SPECS else 0.0
    ret_frac = ((d_eff - 1.0) / d_eff) if rule in RULE_SPECS else (max(0.05, min(1.0, 1.0 - (eof_vl / win_sum))) if win_sum > 0 else 1.0)
    tps_reb, tps_rec, (v2_f, l2b_f, l2a_f, oth_f), (e0_e1, vc_slp, as_slp) = *_tps_metrics(w0, win_sum, wc, ret_frac), fees, e2_stats
    vl_pre = (vl_sim[max(0, bisect.bisect_right(pts, liq_ts) - 1)] if rule == "ACTUAL" else sum(d for ts, d in deposits if ts <= liq_ts)) if liq_ts is not None else 0
    tkr_f = v2_f if variant == "V2_ACTUAL" else ((l2b_f + l2a_f + oth_f) if variant == "REF_ACTUAL" else 0)
    p_dlt = 0 if rule == "ACTUAL" else (proxy_rn_dlt + int(round(eof_up * (max(0.0, eof_opw) / max(1, opw_ref[-1])))) - eof_up)
    tag = ("[EMPIRICAL_REAL_112H]" if (variant in ("REF_ACTUAL", "V2_ACTUAL") and not excl_syms) else
           ("[COUNTERFACTUAL_VOLCAP_FILTER]" if base["volcap_tids"] else ("[COUNTERFACTUAL_E8]" if (base["rev_legs"] or excl_syms) else "[EXACT_REACCOUNTING_E8]")))
    extra = {"arm": pf["arm"], "tier": tier, "family": pf["family"], "base_mode": base_mode, "rule": rule, "zero_cycle_v2": bool(pf.get("zero_cycle_v2")),
             "reverted_legs_cnt": len(base["rev_legs"]), "volcap_filtered_cnt": len(base["volcap_tids"]), **_e2_fields(eof_net, e0_e1, vc_slp, as_slp, 0 if rule in _SIMPLE_RULES else vc_slp)}
    rec = _pack_metrics(tag, w0, eof_opw, eof_vl, eof_up, eof_rn, eof_net, max_drift, dw0, dmtm, sk_oc, sk_oe, sk_mc, sk_me, cl_c, min_opw, _pct(min_opw, w0),
                        min_eff, _pct(min_eff, w0), avg_red_e8, avg_red_pct, red_cnt, sum(1 for x in opw_sim if x < w0), _max_dd_pct(e_mtm_sim, w0),
                        _max_dd_pct(opw_sim, w0), wc, dep_cnt, win_sum, tps_reb, tps_rec, vl_pre, (eof_vl if liq_ts is not None else 0), tkr_f, p_dlt,
                        (_r(sum(ratios) / len(ratios), 6) if ratios else 1.0), (_r(min(ratios), 6) if ratios else 1.0), (_r(max(ratios), 6) if ratios else 1.0),
                        tr_tr, pl_tr, sorted(divs), up_h, extra)
    if len(proxy_curve) != n or proxy_curve[-1] != rec["proxy_e_mtm_net_e8"]: raise AssertionError(f"Proxy curve EOF mismatch at {pf['arm']}|{tier}|{variant}")
    return rec, opw_sim, vl_sim, proxy_curve, skip_evts, max_drift, ret_frac


def _aggregate_deep_group(
    recs: list[dict[str, Any]], mtm_cs: list[list[int]], opw_cs: list[list[int]], upnl_cs: list[list[int]], ret_fs: list[float], up_h: float,
) -> dict[str, Any]:
    s, w0, n_p = (lambda k: sum(r[k] for r in recs)), sum(r["w0_e8"] for r in recs), min((len(c) for c in mtm_cs), default=0)
    agg_mtm, agg_opw, agg_up = [w0 + sum(c[p] for c in mtm_cs) for p in range(n_p)], [sum(c[p] for c in opw_cs) for p in range(n_p)], [sum(c[p] for c in upnl_cs) for p in range(n_p)]
    agg_eff, (avg_red_e8, avg_red_pct, red_cnt), w_sum, w_cnt = [agg_opw[p] + agg_up[p] for p in range(n_p)], _red_upnl_stats(agg_opw, agg_up, w0), s("win_sum_e8"), s("win_total_cnt")
    w_ret = (sum(r["win_sum_e8"] * rf for r, rf in zip(recs, ret_fs)) / w_sum if w_sum > 0 else (sum(r["win_total_cnt"] * rf for r, rf in zip(recs, ret_fs)) / w_cnt if w_cnt > 0 else 1.0))
    tps_reb, tps_rec, tags = *_tps_metrics(w0, w_sum, w_cnt, w_ret), {r["epistemic_tag"] for r in recs}
    tag = ("[EMPIRICAL_REAL_112H]" if tags == {"[EMPIRICAL_REAL_112H]"} else ("[COUNTERFACTUAL_VOLCAP_FILTER]" if "[COUNTERFACTUAL_VOLCAP_FILTER]" in tags else ("[COUNTERFACTUAL_E8]" if "[COUNTERFACTUAL_E8]" in tags else "[EXACT_REACCOUNTING_E8]")))
    extra = {"portfolios_cnt": len(recs), **_e2_fields(s("e_mtm_net_e8"), s("e0_e1_taker_fee_e8"), s("vault_cycle_l2_e2_slip_e8"), s("antistub_e2_slip_e8"), s("vault_rule_e2_friction_e8"))}
    return _pack_metrics(tag, w0, s("op_wallet_e8"), s("vault_locked_e8"), s("open_upnl_e8"), s("realized_net_e8"), s("e_mtm_net_e8"), max(r["drift_e8"] for r in recs),
                         s("decap_deposits_below_w0"), s("decap_deposits_below_mtm_w0"), s("skipped_below_opw_cnt"), s("skipped_below_opw_e8"), s("skipped_below_mtm_cnt"),
                         s("skipped_below_mtm_e8"), s("clamped_partial_cnt"), (min(agg_opw) if agg_opw else w0), _r(min(r["min_opw_pct_w0"] for r in recs), 4),
                         (min(agg_eff) if agg_eff else w0), _r(min(r["min_effective_equity_pct_w0"] for r in recs), 4), avg_red_e8, avg_red_pct, red_cnt,
                         s("below_w0_pulses"), _max_dd_pct(agg_mtm, w0), _max_dd_pct(agg_opw, w0), w_cnt, s("win_deposits_cnt"), w_sum, tps_reb, tps_rec,
                         s("vl_locked_before_liq_e8"), s("vl_surviving_after_liq_e8"), s("taker_flush_fees_e8"), s("proxy_delta_e_mtm_e8"),
                         _r(s("mean_clip_ratio") / len(recs), 6), _r(min(r["min_clip_ratio"] for r in recs), 6), _r(max(r["max_clip_ratio"] for r in recs), 6),
                         s("band_transitions_trade_cnt"), s("band_transitions_pulse_cnt"), sorted({d for r in recs for d in r["divisors_used"]}), up_h, extra)


def run_e2_and_clean_universes(
    ctx: dict[str, Any], volcap_audit: dict[str, Any], vault_dir: Path, baseline_v15_json: Path | None = None,
) -> dict[str, Any]:
    """Run exact E0/E1/E2 (H43-09 L5) friction engine & clean-universe i128 E8 simulations."""
    pulse_seqs, pulse_ts_ns = [int(s) for s in (ctx.get("pulse_seqs") or ())], [int(t) for t in (ctx.get("pulse_ts_ns") or ())]
    n_p, n_hours = len(pulse_ts_ns), (max(1, len(pulse_ts_ns) // 60) if pulse_ts_ns else 0)
    ck_idxs = [min((h + 1) * 60, n_p - 1) if h < n_hours - 1 else (n_p - 1) for h in range(n_hours)]
    ck_ts, up_raw = [pulse_ts_ns[i] for i in ck_idxs], (ctx.get("meta") or {}).get("uptime_h")
    up_h = (float(up_raw) if isinstance(up_raw, (int, float)) and not isinstance(up_raw, bool) and math.isfinite(up_raw) and up_raw > 0
            else (((pulse_ts_ns[-1] - pulse_ts_ns[0]) / 3_600_000_000_000.0) if n_p >= 2 and pulse_ts_ns[-1] > pulse_ts_ns[0] else float(max(n_hours, 1))))
    bar_idx = {s: ([int(b["ts_ns"]) for b in bs], [int(b["close_mid_e8"]) for b in bs]) for s, bs in (ctx.get("market_bars_by_sym") or {}).items() if bs}
    rev_raw, rev_map = ctx.get("reverted_legs") or {}, {b: {} for b in ("cycle_v2", "ref_l2b", "ref_l2a")}
    for bkt in rev_map:
        for lg in rev_raw.get(bkt) or (): rev_map[bkt].setdefault((str(lg["arm"]), str(lg["tier"])), []).append(lg)
    vc_mem = (volcap_audit or {}).get("_in_memory") or {}
    ftids_by_port, (l5_idx, fund_ev_map) = vc_mem.get("filtered_trade_ids_by_port") or {}, _load_l5_and_funding(vault_dir, vc_mem.get("funding_events_by_port_tid") or {})
    taker_by_port, by_cat = _extract_taker_events(ctx, l5_idx)

    univ_pub, univ_mem, full_ret, all_mono_global, simple_fric_zero, variants_checked = {}, {}, {}, True, True, 0
    for u_name, excl_syms in CLEAN_UNIVERSES:
        by_port, mtm_cs, opw_cs, vl_cs, upnl_cs, proxy_cs, skip_map, sym_h, win_h, liq_map, ret_map, u_drift = {}, {}, {}, {}, {}, {}, {}, {}, {}, {}, {}, 0
        for arm in TARGET_ARMS:
            spec = REF_BASE_SPECS if arm in REF_ARMS else V2_BASE_SPECS
            for tier in REAL_TIERS:
                if not (pf := (ctx.get("portfolios") or {}).get((arm, tier))): continue
                pkey, trs, ops = f"{arm}|{tier}", pf["trades"], pf.get("open_positions") or ()
                if excl_syms and "Full" in univ_mem and not any(str(t.get("symbol") or "") in excl_syms for t in trs) and not any(str(o.get("symbol") or "") in excl_syms for o in ops):
                    fm, by_port[pkey] = univ_mem["Full"], {v: dict(r) for v, r in univ_pub["Full"]["by_portfolio_24"][pkey].items()}
                    for bmode, vlist in spec:
                        sym_h[(arm, tier, bmode)], win_h[(arm, tier, bmode)], liq_map[(arm, tier, bmode)] = fm["symbol_hourly_e8"][(arm, tier, bmode)], fm["win_hourly_e8"][(arm, tier, bmode)], fm["liq_ts_by_port_bmode"][(arm, tier, bmode)]
                        for var, _ in vlist:
                            k = (arm, tier, var); variants_checked += 1
                            mtm_cs[k], opw_cs[k], vl_cs[k], upnl_cs[k], proxy_cs[k], skip_map[k], ret_map[k] = fm["mtm_curves_e8"][k], fm["opw_curves_e8"][k], fm["vl_curves_e8"][k], fm["upnl_curves_e8"][k], fm["proxy_mtm_curves_e8"][k], fm["skip_events"][k], full_ret[k]
                    continue
                w0, pulses, sn = int(pf.get("w0_e8") or TIER_W0_E8[tier]), pf.get("regime_pulses") or [], pf.get("latest_snapshot") or {}
                opw_act, vl_act = ([int(p[2]) for p in pulses] if pulses else [int(sn.get("wallet_e8") or w0)]), ([int(p[3]) for p in pulses] if pulses else [int(sn.get("vault_locked_e8") or 0)])
                upnl_act, pts_eff = ([int(p[4]) for p in pulses] if pulses else [int(sn.get("unrealized_pnl_e8") or 0)]), ([int(p[1]) for p in pulses] if pulses else [int(sn.get("ts_ns") or 0)])
                rn_act, trs_u = [opw_act[i] + vl_act[i] - w0 for i in range(len(pts_eff))], ([t for t in trs if str(t.get("symbol") or "") not in excl_syms] if excl_syms else trs)
                pr_trs = [t for t in trs_u if str(t.get("exit_reason") or "") == "PruneEmergency"]
                l2b_f, l2a_f = sum(int(t.get("fee_out_e8") or 0) for t in pr_trs if str(t.get("prune_class") or "").upper().startswith("L2B")), sum(int(t.get("fee_out_e8") or 0) for t in pr_trs if str(t.get("prune_class") or "").upper().startswith("L2A"))
                fees = (sum(int(t.get("fee_out_e8") or 0) for t in trs_u if str(t.get("exit_reason") or "") == "CycleFlushV2"), l2b_f, l2a_f, sum(int(t.get("fee_out_e8") or 0) for t in pr_trs) - l2b_f - l2a_f)
                p_ck_idxs = ck_idxs if len(pts_eff) == n_p else [min((h + 1) * 60, len(pts_eff) - 1) if h < n_hours - 1 else (len(pts_eff) - 1) for h in range(n_hours)]
                p_ck_ts, by_port[pkey], seen = (ck_ts if len(pts_eff) == n_p else [pts_eff[i] for i in p_ck_idxs]), {}, set()
                l2b_l, l2a_l, cyc_l = rev_map["ref_l2b"].get((arm, tier), ()), rev_map["ref_l2a"].get((arm, tier), ()), rev_map["cycle_v2"].get((arm, tier), ())
                pure_l, p_ftids = [lg for lg in (*l2b_l, *l2a_l) if not (int(lg["trade_id"]) in seen or seen.add(int(lg["trade_id"])))], frozenset(int(x) for x in (ftids_by_port.get((arm, tier)) or ()))
                mode_cfg = {"REF_ACTUAL": ([], frozenset()), "V2_ACTUAL": ([], frozenset()), "REF_NOVAULT": (list(l2b_l), frozenset()), "REF_PURE": (pure_l, frozenset()),
                            "V2_NOCYCLE": (list(cyc_l), frozenset()), "HYB_BASE_VOLCAP_NOL2": (pure_l, p_ftids), "HYB_BASE_VOLCAP_L2A": (list(l2b_l), p_ftids)}
                p_takers, opw_ref, act_rn_tid, act_rn_crv = taker_by_port.get((arm, tier), ()), opw_act, None, None
                for bmode, vlist in spec:
                    base = _build_base_state_clean(pf, pts_eff, rn_act, upnl_act, *mode_cfg[bmode], excl_syms, fund_ev_map, bar_idx)
                    if bmode in ("REF_ACTUAL", "V2_ACTUAL") and base["sym_excl_hit"]:
                        opw_ref, act_rn_tid, act_rn_crv = [w0 + base["realized_sim"][p] - vl_act[p] for p in range(len(pts_eff))], {e["tid"]: e["rn_sim"] for e in base["stream"] if e["is_cf"] == 0}, base["realized_sim"]
                    eff_legs, eff_ftids = base["rev_legs"], base["filtered_tids"]
                    liq_b = max((int(t["close_ts_ns"]) for t in trs if str(t.get("exit_reason") or "") == "IsolatedLiquidation" and int(t["trade_id"]) not in eff_ftids), default=None)
                    liq_ts = max(([liq_b] if liq_b is not None else []) + [int(g["cf_close_ts_ns"]) for g in eff_legs if g.get("outcome") == "HIT_LIQ" and g.get("cf_close_ts_ns") is not None], default=None)
                    sh_raw = _build_symbol_hourly(pf, eff_legs, base["rev_tids"] | eff_ftids, base["orig_by_tid"], p_ck_idxs, p_ck_ts, bar_idx)
                    liq_map[(arm, tier, bmode)], sym_h[(arm, tier, bmode)] = liq_ts, ({s: v for s, v in sh_raw.items() if s not in excl_syms} if excl_syms else sh_raw)
                    hw_sum, hw_cnt = [0] * n_hours, [0] * n_hours
                    for ev in (base["stream"] if n_hours > 0 else ()):
                        if ev["net_e8"] > 0: hb = min(bisect.bisect_left(p_ck_ts, ev["ts_ns"]), n_hours - 1); hw_sum[hb], hw_cnt[hb] = hw_sum[hb] + ev["net_e8"], hw_cnt[hb] + 1
                    win_h[(arm, tier, bmode)] = (hw_sum, hw_cnt)
                    act_tk = [e for e in p_takers if e["symbol"] not in excl_syms and e["trade_id"] not in base["rev_tids"] and e["trade_id"] not in eff_ftids]
                    e2_st = (sum(e["fee_out_e8"] for e in act_tk), sum(e["slip_e8"] for e in act_tk if e["is_vault_cycle_l2"]), sum(e["slip_e8"] for e in act_tk if not e["is_vault_cycle_l2"]))
                    for var, rule in vlist:
                        rec, opw_s, vl_s, prx_s, sk_ev, md, rf = _run_deep_variant(pf, base, bmode, var, rule, pts_eff, vl_act, opw_ref, act_rn_tid, act_rn_crv, fees, liq_ts, up_h, e2_st, excl_syms)
                        k = (arm, tier, var); u_drift, by_port[pkey][var], ret_map[k] = max(u_drift, md), rec, rf
                        mtm_cs[k], opw_cs[k], vl_cs[k], upnl_cs[k], proxy_cs[k], skip_map[k] = base["e_mtm_net"], opw_s, vl_s, base["upnl_sim"], prx_s, sk_ev
                        variants_checked += 1; all_mono_global = all_mono_global and bool(rec["monotonic_e0_ge_e1_ge_e2"])
                        if rule in _SIMPLE_RULES: simple_fric_zero = simple_fric_zero and (int(rec["vault_rule_e2_friction_e8"]) == 0)
        if not excl_syms: full_ret = dict(ret_map)
        by_fs = {fam_lbl: {sc_lbl: {var: _aggregate_deep_group([by_port[f"{a}|{t}"][var] for a, t in pairs], [mtm_cs[(a, t, var)] for a, t in pairs], [opw_cs[(a, t, var)] for a, t in pairs], [upnl_cs[(a, t, var)] for a, t in pairs], [ret_map[(a, t, var)] for a, t in pairs], up_h)
                                    for arms, vset in ((tuple(a for a in REF_ARMS if ARM_FAMILY[a] in fam_list), REF_VARIANTS), (tuple(a for a in V2_ARMS if ARM_FAMILY[a] in fam_list), V2_VARIANTS))
                                    for var in vset if (pairs := [(a, t) for a in arms for t in sc_tiers if var in by_port.get(f"{a}|{t}", {})])}
                           for sc_lbl, sc_tiers in SCALES} for fam_lbl, fam_list in FAM_GROUPS}
        all_recs = [r for pv in by_port.values() for r in pv.values()]
        opt_recs = [r for r in all_recs if r["rule"] in RULE_SPECS]
        u_mono = all(r["monotonic_e0_ge_e1_ge_e2"] for r in all_recs) and all(c["monotonic_e0_ge_e1_ge_e2"] for f in by_fs.values() for s in f.values() for c in s.values())
        inv = {"all_drift_zero": u_drift == 0, "all_e0_ge_e1_ge_e2": u_mono,
               "hwm_opw_decap_deposits_below_w0_total": sum(r["decap_deposits_below_w0"] for r in opt_recs if RULE_SPECS[r["rule"]][1] == "HWM_OPW"),
               "hwm_mtm_decap_deposits_below_w0_total": sum(r["decap_deposits_below_w0"] for r in opt_recs if RULE_SPECS[r["rule"]][1] == "HWM_MTM"),
               "hwm_mtm_decap_deposits_below_mtm_w0_total": sum(r["decap_deposits_below_mtm_w0"] for r in opt_recs if RULE_SPECS[r["rule"]][1] == "HWM_MTM"),
               "hwm_opw_deposits_while_mtm_below_w0_total": sum(r["decap_deposits_below_mtm_w0"] for r in opt_recs if RULE_SPECS[r["rule"]][1] == "HWM_OPW"),
               "r2d1_decap_deposits_below_w0_total": sum(r["decap_deposits_below_w0"] for r in all_recs if r["rule"] == "R2D1_5BP")}
        univ_pub[u_name] = {"epistemic_tag": "[EMPIRICAL_REAL_112H]" if not excl_syms else "[COUNTERFACTUAL_E8]", "excluded_symbols": sorted(excl_syms), "global_max_abs_drift_e8": u_drift, "all_e0_ge_e1_ge_e2": u_mono, "invariants_summary": inv, "by_family_scale": by_fs, "by_portfolio_24": by_port}
        univ_mem[u_name] = {"mtm_curves_e8": mtm_cs, "opw_curves_e8": opw_cs, "vl_curves_e8": vl_cs, "upnl_curves_e8": upnl_cs, "proxy_mtm_curves_e8": proxy_cs, "skip_events": skip_map, "symbol_hourly_e8": sym_h, "win_hourly_e8": win_h, "liq_ts_by_port_bmode": liq_map, "by_portfolio": by_port}
    return {"h43_09_formula": H43_09_L5_E2_FORMULA, "parity_60_vs_v15_112h": _check_parity_vs_baseline(univ_pub["Full"]["by_portfolio_24"], baseline_v15_json),
            "e2_friction_summary": {"by_category": by_cat, "all_e0_ge_e1_ge_e2": all_mono_global, "simple_vault_e2_friction_zero": simple_fric_zero, "variants_checked_cnt": variants_checked},
            "universes": univ_pub, "_in_memory": {"n_hours": n_hours, "uptime_h": _r(up_h, 4), "pulse_seqs": pulse_seqs, "pulse_ts_ns": pulse_ts_ns, "taker_events_by_port": taker_by_port, "universes": univ_mem}}
