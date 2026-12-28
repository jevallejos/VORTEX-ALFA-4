"""Bi-Regime Decomposition, 29-Liq Anatomy & 90h->112h Reversal/VolCap392 Forensics."""

from __future__ import annotations

import bisect
from collections import defaultdict
import math
from pathlib import Path
from typing import Any

from lab_v44_vault15_simple.mod_stream_ledger import read_jsonl_safe

from . import (
    ARM_FAMILY, ARM_VAULT_DIR, E8, FAMILIES, FAMILY_REF_V2, LARGE_TIERS, REAL_TIERS,
    REF_ARMS, REGIME_SPLIT_PULSE, SMALL_TIERS, TARGET_ARMS, TIER_W0_E8, V2_ARMS,
    leg_fee_e8, notional_e8, usd_e8,
)

_HOUR_NS = 3_600_000_000_000
_BI_REF_VARS = ("REF_ACTUAL", "REF_PURE__FLAT_V15_HWM_OPW", "REF_PURE__OPT1_STATIC_HWM_OPW",
                "REF_PURE__OPT1_STATIC_HWM_MTM", "REF_PURE__OPT1_DYNAMIC_HWM_OPW")
_BI_V2_VARS = ("V2_ACTUAL", "V2_NOCYCLE__FLAT_V15_HWM_OPW", "V2_NOCYCLE__OPT1_STATIC_HWM_OPW",
               "V2_NOCYCLE__OPT1_STATIC_HWM_MTM", "V2_NOCYCLE__OPT1_DYNAMIC_HWM_OPW")
_BI_GROUPS = (("ALL|All", FAMILIES, REAL_TIERS), ("M3|All", ("M3",), REAL_TIERS), ("M5|All", ("M5",), REAL_TIERS),
              ("M4|All", ("M4",), REAL_TIERS), ("ALL|Small", FAMILIES, SMALL_TIERS), ("ALL|Large", FAMILIES, LARGE_TIERS))
_LIQ_RULES = ("OPT1_STATIC_HWM_OPW", "OPT1_STATIC_HWM_MTM", "FLAT_V15_HWM_OPW")
_FAM_SCOPES = (("ALL", FAMILIES), ("M3", ("M3",)), ("M5", ("M5",)), ("M4", ("M4",)))
_Z_SNAP = {"opw_usd": 0.0, "vl_usd": 0.0, "upnl_usd": 0.0, "opw_pct_w0": 0.0, "eff_eq_pct": 0.0}

def _r(val: float, digits: int = 4) -> float: return round(val, digits) if math.isfinite(val) else 0.0
def _pct(num: int, den: int, digits: int = 4) -> float: return _r(100.0 * num / den, digits) if den > 0 else 0.0
def _arm_family(arm: str, dname: str = "") -> str:
    return ARM_FAMILY[arm] if arm in ARM_FAMILY else next((f for f in FAMILIES if arm.startswith(f) or dname.startswith(f)), "OTHER")


def _ab_pack(a_e8: int, b_e8: int, tot_e8: int) -> tuple[dict[str, Any], int]:
    diff = (a_e8 + b_e8) - tot_e8
    return {"reg_a_e8": a_e8, "reg_b_e8": b_e8, "total_e8": tot_e8, "reg_a_usd": usd_e8(a_e8),
            "reg_b_usd": usd_e8(b_e8), "total_usd": usd_e8(tot_e8), "diff_e8": diff}, abs(diff)
def _sum_ab(curves: dict[Any, list[int]], keys: list[Any], sidx: int) -> tuple[dict[str, Any], int]:
    return _ab_pack(sum(curves[k][sidx] for k in keys), sum(curves[k][-1] - curves[k][sidx] for k in keys), sum(curves[k][-1] for k in keys))
def _snap_at(opw_c: list[int], vl_c: list[int], up_c: list[int], idx: int, w0: int) -> dict[str, float]:
    opw, vl, up = int(opw_c[idx]), int(vl_c[idx]), int(up_c[idx])
    return {"opw_usd": usd_e8(opw), "vl_usd": usd_e8(vl), "upnl_usd": usd_e8(up), "opw_pct_w0": _pct(opw, w0), "eff_eq_pct": _pct(opw + up, w0)}


def _resolve_split(pulse_seqs: list[int], pulse_ts_ns: list[int], split_pulse: int) -> dict[str, Any]:
    n_p = len(pulse_ts_ns)
    if n_p == 0:
        return {"split_idx": 0, "split_pulse_seq": 0, "split_ts_ns": 0, "n_pulses": 0, "regime_a_pulses": 0,
                "regime_b_pulses": 0, "regime_a_hours": 0.0, "regime_b_hours": 0.0, "total_hours": 0.0}
    sidx = max(0, min(n_p - 1, (bisect.bisect_right(pulse_seqs, split_pulse) - 1) if pulse_seqs else (n_p - 1)))
    sts, t0, t1 = int(pulse_ts_ns[sidx]), int(pulse_ts_ns[0]), int(pulse_ts_ns[-1])
    return {"split_idx": sidx, "split_pulse_seq": int(pulse_seqs[sidx]) if pulse_seqs else split_pulse, "split_ts_ns": sts,
            "n_pulses": n_p, "regime_a_pulses": sidx + 1, "regime_b_pulses": max(0, n_p - sidx - 1),
            "regime_a_hours": _r((sts - t0) / _HOUR_NS, 4), "regime_b_hours": _r((t1 - sts) / _HOUR_NS, 4), "total_hours": _r((t1 - t0) / _HOUR_NS, 4)}


def _build_bi_regime_decomposition(
    split: dict[str, Any], uptime_h: float, mtm_cs: dict[Any, list[int]], opw_cs: dict[Any, list[int]],
    vl_cs: dict[Any, list[int]], upnl_cs: dict[Any, list[int]], skip_ev: dict[Any, list[tuple[int, int, str]]],
    by_port: dict[str, dict[str, Any]], liq_ts_map: dict[tuple[str, str, str], int | None],
) -> dict[str, Any]:
    sidx, sts, n_p = int(split["split_idx"]), int(split["split_ts_ns"]), int(split["n_pulses"])
    b_start, by_group, max_diff = (sidx + 1 if (sidx + 1) < n_p else sidx), {}, 0
    for grp_key, fam_list, tiers in _BI_GROUPS:
        g_out: dict[str, Any] = {}
        tracks = ((tuple(a for a in REF_ARMS if ARM_FAMILY[a] in fam_list), _BI_REF_VARS),
                  (tuple(a for a in V2_ARMS if ARM_FAMILY[a] in fam_list), _BI_V2_VARS))
        for arms, vlist in tracks:
            for var in vlist:
                keys = [(a, t, var) for a in arms for t in tiers if (a, t, var) in mtm_cs and mtm_cs[(a, t, var)]]
                if not keys or n_p == 0: continue
                bmode = str(((by_port.get(f"{keys[0][0]}|{keys[0][1]}") or {}).get(var) or {}).get("base_mode") or var.split("__")[0])
                mtm_p, dm = _sum_ab(mtm_cs, keys, sidx)
                vl_p, dv = _sum_ab(vl_cs, keys, sidx)
                lkeys = [k for k in keys if liq_ts_map.get((k[0], k[1], bmode)) is not None]
                vls_p, dls = _sum_ab(vl_cs, lkeys, sidx)
                sa_c = sb_c = st_c = sa_e = sb_e = st_e = 0
                for k in keys:
                    for ts_ev, sk_e8, _ in (skip_ev.get(k) or ()):
                        v_e8 = int(sk_e8); st_c, st_e = st_c + 1, st_e + v_e8
                        if int(ts_ev) <= sts: sa_c, sa_e = sa_c + 1, sa_e + v_e8
                        else: sb_c, sb_e = sb_c + 1, sb_e + v_e8
                sk_p, dsk = _ab_pack(sa_e, sb_e, st_e); sk_dc = (sa_c + sb_c) - st_c
                sk_p.update({"reg_a_cnt": sa_c, "reg_b_cnt": sb_c, "total_cnt": st_c, "diff_cnt": sk_dc})
                max_diff = max(max_diff, dm, dv, dls, dsk, abs(sk_dc))
                g_out[var] = {"base_mode": bmode, "portfolios_cnt": len(keys), "liq_portfolios_cnt": len(lkeys),
                              "w0_usd": usd_e8(sum(TIER_W0_E8[t] for _, t, _ in keys), 2), "dE_MTM": mtm_p, "dVL": vl_p, "dVL_surv_liq": vls_p, "skips": sk_p,
                              "min_opw_pct_reg_a": min(_pct(min(opw_cs[k][:sidx + 1]), TIER_W0_E8[k[1]]) for k in keys),
                              "min_opw_pct_reg_b": min(_pct(min(opw_cs[k][b_start:]), TIER_W0_E8[k[1]]) for k in keys),
                              "min_eff_eq_pct_reg_a": min(_pct(min(opw_cs[k][i] + upnl_cs[k][i] for i in range(0, sidx + 1)), TIER_W0_E8[k[1]]) for k in keys),
                              "min_eff_eq_pct_reg_b": min(_pct(min(opw_cs[k][i] + upnl_cs[k][i] for i in range(b_start, n_p)), TIER_W0_E8[k[1]]) for k in keys)}
        by_group[grp_key] = g_out
    return {"epistemic_tag": "[EXACT_REACCOUNTING_E8]", **split, "uptime_h": _r(uptime_h, 4),
            "variants": {"ref": list(_BI_REF_VARS), "v2": list(_BI_V2_VARS)},
            "by_group": by_group, "identity_max_abs_diff_e8": max_diff, "identity_exact": max_diff == 0}


def _build_liquidations_29_anatomy(
    ctx: dict[str, Any], vault_dir: Path, pulse_seqs: list[int], pulse_ts_ns: list[int], split_ts_ns: int,
    opw_cs: dict[Any, list[int]], vl_cs: dict[Any, list[int]], upnl_cs: dict[Any, list[int]],
) -> dict[str, Any]:
    vdir = Path(vault_dir)
    by_fam, by_reg = {f: 0 for f in FAMILIES}, {"Regime_A": 0, "Regime_B": 0}
    by_ss: dict[str, int] = defaultdict(int); by_arm: dict[str, int] = defaultdict(int); by_tier: dict[str, int] = defaultdict(int)
    live_rows: list[dict[str, Any]] = []
    for adir in sorted(p for p in vdir.iterdir() if p.is_dir()):
        if not (tp := adir / "trades.jsonl").is_file(): continue
        for tr in read_jsonl_safe(tp)[0]:
            if str(tr.get("exit_reason") or "") != "IsolatedLiquidation": continue
            arm, tier, sym, side = str(tr.get("arm") or adir.name), str(tr.get("tier") or ""), str(tr.get("symbol") or ""), str(tr.get("side") or "")
            cts, net = int(tr.get("close_ts_ns") or 0), int(tr.get("net_e8") or 0)
            reg, fam = ("Regime_A" if cts <= split_ts_ns else "Regime_B"), _arm_family(arm, adir.name)
            by_fam[fam], by_reg[reg], by_ss[f"{sym}|{side}"] = by_fam.get(fam, 0) + 1, by_reg[reg] + 1, by_ss[f"{sym}|{side}"] + 1
            by_arm[arm], by_tier[tier] = by_arm[arm] + 1, by_tier[tier] + 1
            live_rows.append({"arm": arm, "tier": tier, "trade_id": int(tr.get("trade_id") or 0), "symbol": sym, "side": side,
                              "regime": reg, "close_ts_ns": cts, "net_e8": net, "net_usd": usd_e8(net),
                              "wallet_after_usd": usd_e8(int(tr.get("wallet_after_e8") or 0)), "vault_locked_usd": usd_e8(int(tr.get("vault_locked_e8") or 0))})
    live_rows.sort(key=lambda r: (r["close_ts_ns"], r["arm"], r["tier"], r["trade_id"]))
    reconciliation = {"epistemic_tag": "[EMPIRICAL_REAL_112H]", "total_liqs": len(live_rows), "by_family": by_fam, "by_regime": by_reg,
                      "by_symbol_side": dict(sorted(by_ss.items())), "by_arm": dict(sorted(by_arm.items())),
                      "by_tier": dict(sorted(by_tier.items())), "all_live_liqs": live_rows}

    ports, sim_events = ctx.get("portfolios") or {}, []
    for tier in REAL_TIERS:
        for tr in (ports.get(("M4FortressV3", tier)) or {}).get("trades") or ():
            if str(tr.get("exit_reason") or "") == "IsolatedLiquidation":
                sim_events.append(("M4FortressV3", "V2_NOCYCLE", "EMPIRICAL", tier, int(tr["trade_id"]), str(tr["symbol"]), str(tr["side"]), int(tr["close_ts_ns"]), int(tr["net_e8"])))
    for lg in (ctx.get("reverted_legs") or {}).get("ref_l2a") or ():
        if str(lg.get("arm") or "") == "M4Ref" and lg.get("outcome") == "HIT_LIQ" and lg.get("cf_close_ts_ns") is not None:
            sim_events.append(("M4Ref", "REF_PURE", "COUNTERFACTUAL_HIT_LIQ", str(lg["tier"]), int(lg["trade_id"]), str(lg["symbol"]), str(lg["side"]), int(lg["cf_close_ts_ns"]), int(lg["cf_net_e8"])))
    sim_events.sort(key=lambda x: (x[0], x[3], x[7], x[4]))
    n_p, detailed, by_p_ev = len(pulse_ts_ns), [], defaultdict(list)
    for arm, bmode, src, tier, tid, sym, side, lts, net_e8 in sim_events:
        p_liq = min(n_p - 1, bisect.bisect_left(pulse_ts_ns, lts)) if n_p else 0
        p_pre, w0 = max(0, p_liq - 1), TIER_W0_E8[tier]
        rules_out = {rl: ({"pre": _snap_at(opw_cs[k], vl_cs[k], upnl_cs[k], p_pre, w0), "post": _snap_at(opw_cs[k], vl_cs[k], upnl_cs[k], p_liq, w0)}
                          if ((k := (arm, tier, f"{bmode}__{rl}")) in opw_cs and opw_cs[k]) else {"pre": dict(_Z_SNAP), "post": dict(_Z_SNAP)}) for rl in _LIQ_RULES}
        ro, rm, rf = rules_out["OPT1_STATIC_HWM_OPW"], rules_out["OPT1_STATIC_HWM_MTM"], rules_out["FLAT_V15_HWM_OPW"]
        rec = {"arm": arm, "tier": tier, "base_mode": bmode, "source": src, "trade_id": tid, "symbol": sym, "side": side,
               "regime": "Regime_A" if lts <= split_ts_ns else "Regime_B", "liq_ts_ns": lts, "net_usd": usd_e8(net_e8),
               "p_pre_idx": p_pre, "p_liq_idx": p_liq, "p_liq_seq": int(pulse_seqs[p_liq]) if pulse_seqs else p_liq, "rules": rules_out,
               "opt1_opw_minus_mtm_pre_opw_usd": _r(ro["pre"]["opw_usd"] - rm["pre"]["opw_usd"], 4),
               "opt1_opw_minus_mtm_pre_eff_pp": _r(ro["pre"]["eff_eq_pct"] - rm["pre"]["eff_eq_pct"], 4),
               "opt1_opw_minus_mtm_post_vl_usd": _r(ro["post"]["vl_usd"] - rm["post"]["vl_usd"], 4),
               "opt1_opw_minus_flat_pre_opw_usd": _r(ro["pre"]["opw_usd"] - rf["pre"]["opw_usd"], 4),
               "opt1_opw_minus_flat_post_vl_usd": _r(ro["post"]["vl_usd"] - rf["post"]["vl_usd"], 4)}
        detailed.append(rec); by_p_ev[f"{arm}|{tier}"].append(rec)

    per_port: dict[str, dict[str, Any]] = {}
    for arm, bmode in (("M4FortressV3", "V2_NOCYCLE"), ("M4Ref", "REF_PURE")):
        for tier in REAL_TIERS:
            pkey, evs = f"{arm}|{tier}", by_p_ev.get(f"{arm}|{tier}", [])
            evl = lambda rl: usd_e8(vl_cs[(arm, tier, f"{bmode}__{rl}")][-1]) if (arm, tier, f"{bmode}__{rl}") in vl_cs else 0.0
            eo, em, ef = evl("OPT1_STATIC_HWM_OPW"), evl("OPT1_STATIC_HWM_MTM"), evl("FLAT_V15_HWM_OPW")
            w_opw = min((e["opt1_opw_minus_mtm_pre_opw_usd"] for e in evs), default=0.0)
            per_port[pkey] = {
                "arm": arm, "tier": tier, "base_mode": bmode, "liqs_cnt": len(evs), "weakened_opw_vs_mtm": w_opw < 0.0,
                "worst_opt1_opw_minus_mtm_pre_opw_usd": w_opw, "worst_opt1_opw_minus_mtm_pre_eff_pp": min((e["opt1_opw_minus_mtm_pre_eff_pp"] for e in evs), default=0.0),
                "worst_opt1_opw_minus_flat_pre_opw_usd": min((e["opt1_opw_minus_flat_pre_opw_usd"] for e in evs), default=0.0),
                "max_post_opt1_opw_minus_mtm_vl_usd": max((e["opt1_opw_minus_mtm_post_vl_usd"] for e in evs), default=0.0),
                "max_post_opt1_opw_minus_flat_vl_usd": max((e["opt1_opw_minus_flat_post_vl_usd"] for e in evs), default=0.0),
                "eof_opt1_opw_vl_surv_liq_usd": eo, "eof_opt1_mtm_vl_surv_liq_usd": em, "eof_flat_vl_surv_liq_usd": ef,
                "eof_opt1_opw_minus_mtm_vl_surv_usd": _r(eo - em, 4), "eof_opt1_opw_minus_flat_vl_surv_usd": _r(eo - ef, 4)}
    return {"reconciliation": reconciliation, "m4_simulated_pre_post_comparison": {
        "epistemic_tag": "[COUNTERFACTUAL_E8]", "events_cnt": len(detailed),
        "m4_fortress_empirical_cnt": sum(1 for e in detailed if e["arm"] == "M4FortressV3"),
        "m4_ref_counterfactual_cnt": sum(1 for e in detailed if e["arm"] == "M4Ref"), "events": detailed, "per_portfolio_summary": per_port}}


def _open_mtm_taker(bar_idx: dict[str, tuple[list[int], list[int]]], sym: str, side: str, epx: int, qty: int, ts_ns: int, fee_in: int) -> int:
    if epx <= 0 or qty <= 0 or not (pair := bar_idx.get(sym)): return -fee_in
    k = bisect.bisect_right(pair[0], ts_ns) - 1
    px = pair[1][k] if k >= 0 else pair[1][0]
    return -fee_in if px <= 0 else ((((1 if side == "Long" else -1) * (px - epx) * qty) // E8) - leg_fee_e8(notional_e8(px, qty), True) - fee_in)


def _sym_contrib_ab(
    ctx: dict[str, Any], arms: tuple[str, ...], rev_list: list[dict[str, Any]],
    bar_idx: dict[str, tuple[list[int], list[int]]], sidx: int, sts: int,
) -> tuple[dict[str, int], dict[str, int]]:
    rmap: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for lg in rev_list: rmap[(str(lg["arm"]), str(lg["tier"]))].append(lg)
    sa, st = defaultdict(int), defaultdict(int)
    for arm in arms:
        for tier in REAL_TIERS:
            pf, rlegs = (ctx.get("portfolios") or {}).get((arm, tier)) or {}, rmap[(arm, tier)]
            rtids, ob = {int(lg["trade_id"]) for lg in rlegs}, {int(tr["trade_id"]): tr for tr in (pf.get("trades") or ())}
            for tr in pf.get("trades") or ():
                if int(tr["trade_id"]) in rtids: continue
                sym, side, net, cts, fts = str(tr["symbol"]), str(tr.get("side") or "Long"), int(tr["net_e8"]), int(tr["close_ts_ns"]), int(tr.get("first_fill_ts_ns") or 0)
                st[sym] += net
                if cts <= sts: sa[sym] += net
                elif fts <= sts: sa[sym] += _open_mtm_taker(bar_idx, sym, side, int(tr.get("entry_px_e8") or 0), int(tr.get("qty_e8") or 0), sts, int(tr.get("fee_in_e8") or 0))
            for op in pf.get("open_positions") or ():
                sym, side = str(op["symbol"]), str(op.get("side") or "Long")
                st[sym] += int(op.get("upnl_e8") or 0) - int(op.get("open_fee_e8") or 0) - int(op.get("open_fund_e8") or 0)
                if int(op.get("entry_ts_ns") or 0) <= sts:
                    sa[sym] += _open_mtm_taker(bar_idx, sym, side, int(op.get("entry_px_e8") or 0), int(op.get("qty_e8") or 0), sts, int(op.get("open_fee_e8") or 0))
            for lg in rlegs:
                sym, side, otr = str(lg["symbol"]), str(lg.get("side") or "Long"), ob.get(int(lg["trade_id"])) or {}
                fts, octs, cbase = int(otr.get("first_fill_ts_ns") or 0), int(lg["orig_close_ts_ns"]), int(lg["orig_net_e8"]) - int(lg["orig_close_cf_e8"])
                is_cl = lg.get("outcome") != "OPEN_AT_EOF" and lg.get("cf_close_ts_ns") is not None
                st[sym] += int(lg["cf_net_e8"])
                if is_cl and int(lg["cf_close_ts_ns"]) <= sts: sa[sym] += int(lg["cf_net_e8"])
                elif octs <= sts: sa[sym] += cbase - sum(int(fc) for fi, _, fc in (lg.get("incr_fund_events") or ()) if int(fi) <= sidx) + int((lg.get("_upnl_by_idx") or {}).get(sidx, 0))
                elif fts <= sts: sa[sym] += _open_mtm_taker(bar_idx, sym, side, int(lg["entry_px_e8"]), int(lg["qty_e8"]), sts, int(lg["orig_fee_in_e8"]))
    return dict(sa), dict(st)


def _leg_delta_at(lg: dict[str, Any], p_idx: int) -> int:
    if p_idx < int(lg.get("orig_close_pseq_idx") or 0): return 0
    ci = lg.get("cf_close_pseq_idx")
    if lg.get("outcome") != "OPEN_AT_EOF" and ci is not None and p_idx >= int(ci): return int(lg["delta_vs_actual_e8"])
    return -int(lg["orig_close_cf_e8"]) - sum(int(fc) for fi, _, fc in (lg.get("incr_fund_events") or ()) if int(fi) <= p_idx) + int((lg.get("_upnl_by_idx") or {}).get(p_idx, 0))


def _build_reversal_and_volcap392(
    ctx: dict[str, Any], volcap_audit: dict[str, Any], vault_dir: Path, split: dict[str, Any],
    mtm_cs: dict[Any, list[int]], by_fs: dict[str, Any],
) -> dict[str, Any]:
    sidx, spseq, sts = int(split["split_idx"]), int(split["split_pulse_seq"]), int(split["split_ts_ns"])
    ports, rev = ctx.get("portfolios") or {}, ctx.get("reverted_legs") or {}
    v2_var, rp_var, hy_var = "V2_NOCYCLE__OPT1_STATIC_HWM_OPW", "REF_PURE__OPT1_STATIC_HWM_OPW", "HYB_BASE_VOLCAP_NOL2__OPT1_STATIC_HWM_OPW"
    cv = lambda a, t, v, i: int(mtm_cs[(a, t, v)][i]) if (a, t, v) in mtm_cs and mtm_cs[(a, t, v)] else 0

    decomp_by_fam, max_attr_diff = {}, 0
    for fam_lbl, fam_list in _FAM_SCOPES:
        r_a, v_a = tuple(FAMILY_REF_V2[f][0] for f in fam_list), tuple(FAMILY_REF_V2[f][1] for f in fam_list)
        tot_a = sum(cv(a, t, v2_var, sidx) for a in v_a for t in REAL_TIERS) - sum(cv(a, t, rp_var, sidx) for a in r_a for t in REAL_TIERS)
        tot_t = sum(cv(a, t, v2_var, -1) for a in v_a for t in REAL_TIERS) - sum(cv(a, t, rp_var, -1) for a in r_a for t in REAL_TIERS)
        vc_a = sum(cv(a, t, hy_var, sidx) - cv(a, t, rp_var, sidx) for a in r_a for t in REAL_TIERS)
        vc_t = sum(cv(a, t, hy_var, -1) - cv(a, t, rp_var, -1) for a in r_a for t in REAL_TIERS)
        as_sum = lambda arms, is_a: sum(int(tr["net_e8"]) for a in arms for t in REAL_TIERS for tr in (ports.get((a, t)) or {}).get("trades") or ()
                                        if tr.get("exit_reason") == "PruneAntiStub" and ((int(tr["close_ts_ns"]) <= sts) if is_a else (int(tr["close_ts_ns"]) > sts)))
        as_a, as_b = as_sum(v_a, True) - as_sum(r_a, True), as_sum(v_a, False) - as_sum(r_a, False)
        as_t, tot_b, vc_b = as_a + as_b, tot_t - tot_a, vc_t - vc_a
        sp_a, sp_b, sp_t = tot_a - vc_a - as_a, tot_b - vc_b - as_b, tot_t - vc_t - as_t
        id_a, id_b, id_t = tot_a - (vc_a + as_a + sp_a), tot_b - (vc_b + as_b + sp_b), tot_t - (vc_t + as_t + sp_t)
        max_attr_diff = max(max_attr_diff, abs(id_a), abs(id_b), abs(id_t), abs((sp_a + sp_b) - sp_t))
        decomp_by_fam[fam_lbl] = {"total_v2_minus_ref_pure": _ab_pack(tot_a, tot_b, tot_t)[0], "volcap120_direct": _ab_pack(vc_a, vc_b, vc_t)[0],
                                  "antistub_hyper1200_direct": _ab_pack(as_a, as_b, as_t)[0], "slot_phase_residual": _ab_pack(sp_a, sp_b, sp_t)[0],
                                  "identity_diff_reg_a_e8": id_a, "identity_diff_reg_b_e8": id_b, "identity_diff_total_e8": id_t,
                                  "identity_exact": id_a == 0 and id_b == 0 and id_t == 0}
    bar_idx = {s: ([int(b["ts_ns"]) for b in bs], [int(b["close_mid_e8"]) for b in bs]) for s, bs in (ctx.get("market_bars_by_sym") or {}).items() if bs}
    v2_sa, v2_st = _sym_contrib_ab(ctx, V2_ARMS, list(rev.get("cycle_v2") or ()), bar_idx, sidx, sts)
    rp_sa, rp_st = _sym_contrib_ab(ctx, REF_ARMS, list(rev.get("ref_l2b") or ()) + list(rev.get("ref_l2a") or ()), bar_idx, sidx, sts)
    sym_rows = [{"symbol": s, "reg_a_e8": (da := v2_sa.get(s, 0) - rp_sa.get(s, 0)), "reg_b_e8": (dt := v2_st.get(s, 0) - rp_st.get(s, 0)) - da,
                 "total_e8": dt, "reg_a_usd": usd_e8(da), "reg_b_usd": usd_e8(dt - da), "total_usd": usd_e8(dt)}
                for s in sorted(set(v2_st) | set(rp_st) | set(v2_sa) | set(rp_sa))]
    v2_vs_rp = {"epistemic_tag": "[COUNTERFACTUAL_VOLCAP_FILTER]", "by_family": decomp_by_fam, "identity_max_abs_diff_e8": max_attr_diff,
                "identity_exact": max_attr_diff == 0, "per_symbol": {
                    "symbol_sum_total_usd": usd_e8(sum(r["total_e8"] for r in sym_rows)), "curve_total_usd": decomp_by_fam["ALL"]["total_v2_minus_ref_pure"]["total_usd"],
                    "symbol_sum_reg_a_usd": usd_e8(sum(r["reg_a_e8"] for r in sym_rows)), "symbol_sum_reg_b_usd": usd_e8(sum(r["reg_b_e8"] for r in sym_rows)),
                    "top5_positive_total": sorted(sym_rows, key=lambda r: r["total_e8"], reverse=True)[:5], "top5_negative_total": sorted(sym_rows, key=lambda r: r["total_e8"])[:5],
                    "top5_positive_regime_b": sorted(sym_rows, key=lambda r: r["reg_b_e8"], reverse=True)[:5], "top5_negative_regime_b": sorted(sym_rows, key=lambda r: r["reg_b_e8"])[:5]}}

    l2b_legs, l2a_legs = list(rev.get("ref_l2b") or ()), list(rev.get("ref_l2a") or ())
    def _cat_dissect(legs: list[dict[str, Any]]) -> dict[str, Any]:
        da, dt = sum(_leg_delta_at(g, sidx) for g in legs), sum(int(g["delta_vs_actual_e8"]) for g in legs)
        sp = {"Regime_A": [g for g in legs if int(g["orig_close_ts_ns"]) <= sts], "Regime_B": [g for g in legs if int(g["orig_close_ts_ns"]) > sts]}
        return {"count": len(legs), "curve_delta": _ab_pack(da, dt - da, dt)[0], "by_orig_close_regime": {
            rk: {"count": len(rs), "orig_net_usd": usd_e8(sum(int(x["orig_net_e8"]) for x in rs)), "cf_net_usd": usd_e8(sum(int(x["cf_net_e8"]) for x in rs)),
                 "delta_vs_actual_usd": usd_e8(sum(int(x["delta_vs_actual_e8"]) for x in rs)),
                 "hit_liq_cnt": sum(1 for x in rs if x["outcome"] == "HIT_LIQ"), "open_eof_cnt": sum(1 for x in rs if x["outcome"] == "OPEN_AT_EOF")}
            for rk, rs in sp.items()}}
    def _fmt_leg(g: dict[str, Any]) -> dict[str, Any]:
        da, dt, cts = _leg_delta_at(g, sidx), int(g["delta_vs_actual_e8"]), g.get("cf_close_ts_ns")
        return {"category": str(g["category"]), "arm": str(g["arm"]), "tier": str(g["tier"]), "trade_id": int(g["trade_id"]),
                "symbol": str(g["symbol"]), "side": str(g["side"]), "outcome": str(g["outcome"]),
                "orig_close_regime": "Regime_A" if int(g["orig_close_ts_ns"]) <= sts else "Regime_B",
                "cf_close_regime": "OPEN_AT_EOF" if cts is None else ("Regime_A" if int(cts) <= sts else "Regime_B"),
                "orig_net_usd": usd_e8(int(g["orig_net_e8"])), "cf_net_usd": usd_e8(int(g["cf_net_e8"])),
                "delta_reg_a_usd": usd_e8(da), "delta_reg_b_usd": usd_e8(dt - da), "delta_vs_actual_usd": usd_e8(dt), "delta_vs_actual_e8": dt}
    l2b_d, l2a_d = _cat_dissect(l2b_legs), _cat_dissect(l2a_legs)
    rp_ra_a = sum(cv(a, t, rp_var, sidx) - cv(a, t, "REF_ACTUAL", sidx) for a in REF_ARMS for t in REAL_TIERS)
    rp_ra_t = sum(cv(a, t, rp_var, -1) - cv(a, t, "REF_ACTUAL", -1) for a in REF_ARMS for t in REAL_TIERS)
    e2_adj = {}
    for fam_lbl, fam_list in _FAM_SCOPES:
        r_a = tuple(FAMILY_REF_V2[f][0] for f in fam_list)
        c_rp, c_ra = ((by_fs.get(fam_lbl) or {}).get("All") or {}).get(rp_var) or {}, ((by_fs.get(fam_lbl) or {}).get("All") or {}).get("REF_ACTUAL") or {}
        e1_rp = int(c_rp["e_mtm_net_e8"]) if "e_mtm_net_e8" in c_rp else int(c_rp.get("e1_mtm_net_e8", sum(cv(a, t, rp_var, -1) for a in r_a for t in REAL_TIERS)))
        e1_ra = int(c_ra["e_mtm_net_e8"]) if "e_mtm_net_e8" in c_ra else int(c_ra.get("e1_mtm_net_e8", sum(cv(a, t, "REF_ACTUAL", -1) for a in r_a for t in REAL_TIERS)))
        sl_rp, sl_ra = int(c_rp.get("e1_e2_slip_e8") or 0), int(c_ra.get("e1_e2_slip_e8") or 0)
        e2_rp, e2_ra = int(c_rp.get("e2_mtm_net_e8", e1_rp - sl_rp)), int(c_ra.get("e2_mtm_net_e8", e1_ra - sl_ra))
        e2_adj[fam_lbl] = {"ref_pure_minus_actual_e1_usd": usd_e8(e1_rp - e1_ra), "ref_pure_minus_actual_e2_usd": usd_e8(e2_rp - e2_ra),
                           "e2_l5_adjustment_usd": usd_e8((e2_rp - e2_ra) - (e1_rp - e1_ra)), "ref_actual_e2_slip_usd": usd_e8(sl_ra), "ref_pure_e2_slip_usd": usd_e8(sl_rp)}
    rp_vs_ra = {"epistemic_tag": "[COUNTERFACTUAL_E8]", "curve_ref_pure_minus_actual": _ab_pack(rp_ra_a, rp_ra_t - rp_ra_a, rp_ra_t)[0],
                "l2b_43": l2b_d, "l2a_21": l2a_d, "curve_identity_diff_reg_a_e8": (l2b_d["curve_delta"]["reg_a_e8"] + l2a_d["curve_delta"]["reg_a_e8"]) - rp_ra_a,
                "curve_identity_diff_total_e8": (l2b_d["curve_delta"]["total_e8"] + l2a_d["curve_delta"]["total_e8"]) - rp_ra_t,
                "top_legs_by_abs_delta": [_fmt_leg(g) for g in sorted(l2b_legs + l2a_legs, key=lambda x: abs(int(x["delta_vs_actual_e8"])), reverse=True)[:8]],
                "top6_l2b_legs": [_fmt_leg(g) for g in sorted(l2b_legs, key=lambda x: abs(int(x["delta_vs_actual_e8"])), reverse=True)[:6]],
                "top6_l2a_legs": [_fmt_leg(g) for g in sorted(l2a_legs, key=lambda x: abs(int(x["delta_vs_actual_e8"])), reverse=True)[:6]], "e2_l5_adjustment": e2_adj}
    vdir, vc_jump = Path(vault_dir), {}
    for arm in TARGET_ARMS:
        rows = read_jsonl_safe(vdir / ARM_VAULT_DIR[arm] / "regime_1m.jsonl")[0]
        at_s = next((r for r in rows if int(r.get("pulse_seq") or 0) == spseq), None) or next((r for r in reversed(rows) if int(r.get("pulse_seq") or 0) <= spseq), None)
        sm = {str(t["tier"]): int(t.get("vol_cap_vetoes") or 0) for t in ((at_s or {}).get("tiers") or ())}
        em = {str(t["tier"]): int(t.get("vol_cap_vetoes") or 0) for t in ((rows[-1] if rows else {}).get("tiers") or ())}
        by_t = {t: {"reg_a_vetoes": sm.get(t, 0), "eof_vetoes": em.get(t, 0), "reg_b_jump": em.get(t, 0) - sm.get(t, 0)} for t in REAL_TIERS}
        vc_jump[arm] = {"reg_a_total": sum(v["reg_a_vetoes"] for v in by_t.values()), "eof_total": sum(v["eof_vetoes"] for v in by_t.values()),
                        "reg_b_jump_total": sum(v["reg_b_jump"] for v in by_t.values()), "by_tier": by_t}
    sv_by_arm = {arm: {"total": len(evts), "reg_a": sum(1 for e in evts if int(e["ts_ns"]) <= sts), "reg_b": sum(1 for e in evts if int(e["ts_ns"]) > sts)}
                 for arm, ad in ((volcap_audit.get("empirical_v2_volcap_audit") or {}).get("by_arm") or {}).items() if (evts := ad.get("shield_veto_events_volcap") or ())}
    hi_bars = (volcap_audit.get("market_1m_high_sigma_bars") or {}).get("bars") or ()
    bars_a, bars_b = [b for b in hi_bars if int(b["ts_ns"]) <= sts], [b for b in hi_bars if int(b["ts_ns"]) > sts]
    cnt_sym = lambda bs: dict(sorted({s: sum(1 for b in bs if str(b["symbol"]) == s) for s in {str(b["symbol"]) for b in bs}}.items()))
    blk_all = list(((volcap_audit.get("ref_volcap_filter") or {}).get("blocked_trades")) or ())
    ets = lambda r: int(r.get("signal_ts_ns") or 0) or int(r.get("first_fill_ts_ns") or 0) or int(r.get("close_ts_ns") or 0)
    blk_sum = lambda rs: {"count": len(rs), "wins_cnt": sum(1 for r in rs if int(r["orig_net_e8"]) > 0), "losses_cnt": sum(1 for r in rs if int(r["orig_net_e8"]) <= 0),
                          "l2a_cnt": sum(1 for r in rs if r.get("in_ref_l2a")), "l2b_cnt": sum(1 for r in rs if r.get("in_ref_l2b")),
                          "strk_cnt": sum(1 for r in rs if r.get("symbol") == "STRKUSDT"), "eden_cnt": sum(1 for r in rs if r.get("symbol") == "EDENUSDT"),
                          "orig_net_usd": usd_e8(sum(int(r["orig_net_e8"]) for r in rs)), "delta_nol2_usd": usd_e8(sum(int(r["delta_nol2_e8"]) for r in rs))}
    vc_block = {"epistemic_tag": "[COUNTERFACTUAL_VOLCAP_FILTER]", "vol_cap_vetoes_regime_1m": vc_jump, "shield_veto_volcap_events": sv_by_arm,
                "market_1m_gt120bps_bars": {"total": len(hi_bars), "reg_a": len(bars_a), "reg_b": len(bars_b), "reg_a_by_symbol": cnt_sym(bars_a), "reg_b_by_symbol": cnt_sym(bars_b)},
                "ref_blocked_trades_audit": {"total": blk_sum(blk_all), "regime_a_by_entry": blk_sum([r for r in blk_all if ets(r) <= sts]), "regime_b_by_entry": blk_sum([r for r in blk_all if ets(r) > sts]),
                                             "by_close_regime_cnt": {"Regime_A": sum(1 for r in blk_all if int(r["close_ts_ns"]) <= sts), "Regime_B": sum(1 for r in blk_all if int(r["close_ts_ns"]) > sts)},
                                             "blocked_trades": [{"arm": r["arm"], "tier": r["tier"], "trade_id": int(r["trade_id"]), "symbol": r["symbol"], "side": r["side"],
                                                                 "entry_regime": "Regime_A" if ets(r) <= sts else "Regime_B", "close_regime": "Regime_A" if int(r["close_ts_ns"]) <= sts else "Regime_B",
                                                                 "sigma_60s_bps": r["sigma_60s_bps"], "exit_reason": r["exit_reason"], "orig_net_usd": r["orig_net_usd"],
                                                                 "delta_nol2_usd": r["delta_nol2_usd"], "in_ref_l2a": bool(r.get("in_ref_l2a")), "in_ref_l2b": bool(r.get("in_ref_l2b"))} for r in blk_all]}}
    return {"v2_nocycle_vs_ref_pure_attribution": v2_vs_rp, "ref_pure_vs_ref_actual_attribution": rp_vs_ra, "volcap_120_jump_and_cf_filter": vc_block}


def run_stress_regime_anatomy(ctx: dict[str, Any], volcap_audit: dict[str, Any], e2_out: dict[str, Any],
                              vault_dir: Path, regime_split_pulse: int = REGIME_SPLIT_PULSE) -> dict[str, Any]:
    """Run bi-regime decomposition, 29-liq minute-by-minute anatomy, and 90h->112h reversal/VolCap392 audit."""
    in_mem = e2_out.get("_in_memory") or {}
    u_mem, u_pub = (in_mem.get("universes") or {}).get("Full") or {}, (e2_out.get("universes") or {}).get("Full") or {}
    pulse_seqs = [int(x) for x in (in_mem.get("pulse_seqs") or ctx.get("pulse_seqs") or ())]
    pulse_ts_ns = [int(x) for x in (in_mem.get("pulse_ts_ns") or ctx.get("pulse_ts_ns") or ())]
    split = _resolve_split(pulse_seqs, pulse_ts_ns, regime_split_pulse)
    uptime_h = float(in_mem.get("uptime_h") or (ctx.get("meta") or {}).get("uptime_h") or split["total_hours"])
    mtm_cs, opw_cs, vl_cs, upnl_cs = u_mem.get("mtm_curves_e8") or {}, u_mem.get("opw_curves_e8") or {}, u_mem.get("vl_curves_e8") or {}, u_mem.get("upnl_curves_e8") or {}
    return {
        "epistemic_tag": "[EXACT_REACCOUNTING_E8]", "regime_split_pulse": split["split_pulse_seq"], "split_ts_ns": split["split_ts_ns"],
        "bi_regime_decomposition": _build_bi_regime_decomposition(split, uptime_h, mtm_cs, opw_cs, vl_cs, upnl_cs, u_mem.get("skip_events") or {},
                                                                  u_mem.get("by_portfolio") or u_pub.get("by_portfolio") or {}, u_mem.get("liq_ts_by_port_bmode") or {}),
        "liquidations_29_anatomy": _build_liquidations_29_anatomy(ctx, vault_dir, pulse_seqs, pulse_ts_ns, int(split["split_ts_ns"]), opw_cs, vl_cs, upnl_cs),
        "reversal_90h_to_112h_and_volcap392": _build_reversal_and_volcap392(ctx, volcap_audit, vault_dir, split, mtm_cs, u_pub.get("by_family_scale") or {}),
    }
