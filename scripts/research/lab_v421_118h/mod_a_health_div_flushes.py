"""Module A: Health, 11-Arm Scoreboard, Scale Matrix, EDEN/Side, F3-vs-V1, CycleFlush."""
from __future__ import annotations

from typing import Any

from lab_v421_118h import ARMS_11, CYCLE_FORTRESS_ARMS, CYCLE_V1_ARMS, CYCLE_V2_ARMS, F3_ARMS, M3_ARMS, REF_ARMS, TIERS_4, TRACK_B_SPLIT_PULSE

_COHORTS = (("All-11", ARMS_11), ("F3", F3_ARMS), ("CycleV1", CYCLE_V1_ARMS), ("CycleV2", CYCLE_V2_ARMS), ("Ref", REF_ARMS), ("M3", M3_ARMS))
_SCALE_COHORTS = (*_COHORTS[1:4], ("Ref", REF_ARMS), ("M1Ref_M4Ref", ("M1_Ref", "M4_Ref")))
_SCALES = (("Small", ("Tier100", "Tier200")), ("Large", ("Tier1000", "Tier2000")))
_SIX_H_NS = 21_600 * 1_000_000_000


def _sdiv(num: float, den: float) -> float:
    return (num / den) if den else 0.0


def _sum_ports(snap: dict[str, Any], arms: tuple[str, ...], tiers: tuple[str, ...]) -> dict[str, int]:
    ps = snap["portfolios"]
    keys = ("w0_e8", "equity_e8", "wallet_e8", "realized_e8", "upnl_e8", "vault_locked_e8", "liq_debt_accum_e8", "liq_debt_paid_e8", "liq_debt_outstanding_e8")
    out = {k: 0 for k in keys}
    for a in arms:
        for t in tiers:
            if (p := ps.get((a, t))) is not None:
                for k in keys:
                    out[k] += int(p[k])
    return out


def _build_health(s118: dict[str, Any], s98: dict[str, Any]) -> dict[str, Any]:
    ig, dk, dk98 = s118["integrity"], s118["disk"], s98["disk"]
    h118, h98 = float(s118["duration_h"]), float(s98["duration_h"])
    m118, m98 = float(dk["total_mib"]), float(dk98["total_mib"])
    lin_168 = _sdiv(m118 * 168.0, h118)
    rate = _sdiv(m118 - m98, h118 - h98) if h118 > h98 else _sdiv(m118, h118)
    return {
        "run_id": s118["run_id"], "pulse": s118["pulse"], "duration_h": h118, "start_ts_ns": s118["start_ts_ns"],
        "last_ts_ns": s118["last_ts_ns"], "pulse_98": s98["pulse"], "duration_h_98": h98, "integrity": dict(ig),
        "market_1m_series_cov_pct": dict(ig["market_series_cov_pct"]),
        "feeder_status": {"healthy_pulses": ig["feeder_healthy_pulses"], "reconnections": ig["feeder_reconnections"], "gaps_gt_90s": ig["feeder_gaps_gt_90s"]},
        "disk": {"current_total_bytes": dk["total_bytes"], "current_total_mib": m118, "by_kind_bytes": dict(dk["by_kind_bytes"]),
                 "by_kind_mib": {k: v / 1_048_576.0 for k, v in dk["by_kind_bytes"].items()}, "disk_98_mib": m98,
                 "projected_168h_linear_mib": lin_168, "marginal_rate_mib_per_h": rate,
                 "projected_168h_marginal_mib": (m98 + rate * (168.0 - h98)) if h118 > h98 else lin_168,
                 "projected_168h_marginal_rate_scaled_mib": rate * 168.0},
    }


def _arm_counts(snap: dict[str, Any]) -> tuple[dict[str, int], dict[str, int], dict[str, int]]:
    tc, lc, fc = {a: 0 for a in ARMS_11}, {a: 0 for a in ARMS_11}, {a: 0 for a in ARMS_11}
    for t in snap["trades"]:
        if (a := t["arm"]) in tc:
            tc[a] += 1
            if t["exit_reason"] == "IsolatedLiquidation":
                lc[a] += 1
    for f in snap["flushes"]:
        if (a := f["arm"]) in fc:
            fc[a] += 1
    return tc, lc, fc


def _build_scoreboard(s118: dict[str, Any], s98: dict[str, Any]) -> dict[str, Any]:
    t98, l98, f98 = _arm_counts(s98)
    t118, l118, f118 = _arm_counts(s118)
    by_arm: dict[str, dict[str, Any]] = {}
    for arm in ARMS_11:
        p98, p118 = _sum_ports(s98, (arm,), TIERS_4), _sum_ports(s118, (arm,), TIERS_4)
        w0, eq98, eq118 = p118["w0_e8"], p98["equity_e8"], p118["equity_e8"]
        deq = eq118 - w0
        by_arm[arm] = {
            "w0_e8": w0, "eq_98_e8": eq98, "eq_118_e8": eq118, "deq_118_e8": deq, "deq_pct": _sdiv(deq * 100.0, w0),
            "delta_98_118_e8": eq118 - eq98, "realized_e8": p118["realized_e8"], "upnl_e8": p118["upnl_e8"],
            "vault_locked_e8": p118["vault_locked_e8"], "trades_98": t98[arm], "trades_118": t118[arm],
            "liqs_98": l98[arm], "liqs_118": l118[arm], "liqs_delta": l118[arm] - l98[arm],
            "flushes_98": f98[arm], "flushes_118": f118[arm], "flushes_delta": f118[arm] - f98[arm]}
    int_keys = tuple(k for k in next(iter(by_arm.values())) if k != "deq_pct")
    all11 = {k: sum(by_arm[a][k] for a in ARMS_11) for k in int_keys}
    all11["deq_pct"] = _sdiv(all11["deq_118_e8"] * 100.0, all11["w0_e8"])
    return {"by_arm": by_arm, "all_11": all11}


def _ref_win_block(snap: dict[str, Any]) -> dict[str, Any]:
    def cmp_group(pairs: list[tuple[str, str, tuple[str, ...]]]) -> dict[str, Any]:
        details, wins = [], 0
        for arm, label, tiers in pairs:
            ref = arm.split("_")[0] + "_Ref"
            ae, re = _sum_ports(snap, (arm,), tiers)["equity_e8"], _sum_ports(snap, (ref,), tiers)["equity_e8"]
            won = re > ae
            wins += int(won)
            details.append({"arm": arm, "ref_arm": ref, "scope": label, "arm_eq_e8": ae, "ref_eq_e8": re, "ref_minus_arm_e8": re - ae, "ref_won": won})
        return {"wins": wins, "total": len(pairs), "details": details}
    return {
        "large8": cmp_group([(a, "Large", ("Tier1000", "Tier2000")) for a in CYCLE_FORTRESS_ARMS]),
        "small8": cmp_group([(a, "Small", ("Tier100", "Tier200")) for a in CYCLE_FORTRESS_ARMS]),
        "tier16_large": cmp_group([(a, t, (t,)) for a in CYCLE_FORTRESS_ARMS for t in ("Tier1000", "Tier2000")]),
        "tier16_small": cmp_group([(a, t, (t,)) for a in CYCLE_FORTRESS_ARMS for t in ("Tier100", "Tier200")]),
    }


def _build_scale_matrix(s118: dict[str, Any], s98: dict[str, Any]) -> dict[str, Any]:
    cohorts: dict[str, dict[str, Any]] = {}
    for cname, arms in _SCALE_COHORTS:
        cohorts[cname] = {}
        for sname, tiers in _SCALES:
            p98, p118 = _sum_ports(s98, arms, tiers), _sum_ports(s118, arms, tiers)
            w0, e98, e118 = p118["w0_e8"], p98["equity_e8"], p118["equity_e8"]
            cohorts[cname][sname] = {
                "w0_e8": w0, "eq_98_e8": e98, "eq_118_e8": e118, "deq_98_e8": e98 - w0, "deq_118_e8": e118 - w0,
                "deq_98_pct": _sdiv((e98 - w0) * 100.0, w0), "deq_118_pct": _sdiv((e118 - w0) * 100.0, w0), "delta_98_118_e8": e118 - e98,
            }
    f3_vs_ref: dict[str, Any] = {}
    for label, tiers in [*((t, (t,)) for t in TIERS_4), *_SCALES, ("All", TIERS_4)]:
        f98, r98 = _sum_ports(s98, F3_ARMS, tiers)["equity_e8"], _sum_ports(s98, ("M1_Ref", "M4_Ref"), tiers)["equity_e8"]
        f118, r118 = _sum_ports(s118, F3_ARMS, tiers)["equity_e8"], _sum_ports(s118, ("M1_Ref", "M4_Ref"), tiers)["equity_e8"]
        m1_d = _sum_ports(s118, ("M1_FortressV3",), tiers)["equity_e8"] - _sum_ports(s118, ("M1_Ref",), tiers)["equity_e8"]
        m4_d = _sum_ports(s118, ("M4_FortressV3",), tiers)["equity_e8"] - _sum_ports(s118, ("M4_Ref",), tiers)["equity_e8"]
        f3_vs_ref[label] = {
            "f3_eq_98_e8": f98, "ref_eq_98_e8": r98, "diff_98_e8": f98 - r98,
            "f3_eq_118_e8": f118, "ref_eq_118_e8": r118, "diff_118_e8": f118 - r118,
            "delta_diff_98_118_e8": (f118 - r118) - (f98 - r98), "m1_diff_118_e8": m1_d, "m4_diff_118_e8": m4_d,
        }
    return {"cohorts": cohorts, "ref_wins_98h": _ref_win_block(s98), "ref_wins_118h": _ref_win_block(s118), "f3_vs_m1ref_m4ref_by_tier": f3_vs_ref}


def _agg_split(snap: dict[str, Any], arms: tuple[str, ...], pred: Any, keys: tuple[str, str]) -> dict[str, dict[str, int]]:
    arm_set = set(arms)
    res = {k: {"closed_cnt": 0, "liqs_cnt": 0, "closed_net_e8": 0, "open_cnt": 0, "open_drag_e8": 0, "open_upnl_e8": 0, "total_mtm_e8": 0} for k in keys}
    for t in snap["trades"]:
        if t["arm"] in arm_set:
            b = res[keys[0] if pred(t) else keys[1]]
            b["closed_cnt"] += 1
            b["liqs_cnt"] += int(t["exit_reason"] == "IsolatedLiquidation")
            b["closed_net_e8"] += int(t["net_pnl_e8"])
    for a in arms:
        for tier in TIERS_4:
            if (p := snap["portfolios"].get((a, tier))) is None:
                continue
            for op in p["open_positions"]:
                b = res[keys[0] if pred(op) else keys[1]]
                b["open_cnt"] += 1
                b["open_drag_e8"] += int(op["open_realized_drag_e8"])
                b["open_upnl_e8"] += int(op["upnl_e8"])
    for b in res.values():
        b["total_mtm_e8"] = b["closed_net_e8"] + b["open_drag_e8"] + b["open_upnl_e8"]
    return res


def _build_eden_and_side(s118: dict[str, Any], s98: dict[str, Any]) -> tuple[dict[str, Any], int]:
    splits_cfg = (("eden", lambda r: r["symbol"].startswith("EDEN"), ("EDEN", "Ex-EDEN")), ("side", lambda r: r["side"] == "Long", ("Long", "Short")))
    out: dict[str, Any] = {"full_118h": {}, "marginal_98_118": {}}
    max_drift = 0
    for sname, pred, bkeys in splits_cfg:
        out["full_118h"][sname], out["marginal_98_118"][sname] = {}, {}
        for cname, arms in _COHORTS:
            p118, p98 = _sum_ports(s118, arms, TIERS_4), _sum_ports(s98, arms, TIERS_4)
            exp_full = p118["equity_e8"] - p118["w0_e8"]
            exp_marg = p118["equity_e8"] - p98["equity_e8"]
            a118, a98 = _agg_split(s118, arms, pred, bkeys), _agg_split(s98, arms, pred, bkeys)
            d_full = abs(sum(v["total_mtm_e8"] for v in a118.values()) - exp_full)
            marg = {}
            for bk in bkeys:
                v1, v0 = a118[bk], a98[bk]
                marg[bk] = {
                    "mtm_delta_e8": v1["total_mtm_e8"] - v0["total_mtm_e8"],
                    "closed_delta_net_e8": v1["closed_net_e8"] - v0["closed_net_e8"],
                    "closed_delta_cnt": v1["closed_cnt"] - v0["closed_cnt"],
                    "liqs_delta_cnt": v1["liqs_cnt"] - v0["liqs_cnt"],
                    "open_mtm_delta_e8": (v1["open_drag_e8"] + v1["open_upnl_e8"]) - (v0["open_drag_e8"] + v0["open_upnl_e8"]),
                }
            d_marg = abs(sum(v["mtm_delta_e8"] for v in marg.values()) - exp_marg)
            max_drift = max(max_drift, d_full, d_marg)
            out["full_118h"][sname][cname] = {**a118, "expected_mtm_e8": exp_full, "drift_e8": d_full}
            out["marginal_98_118"][sname][cname] = {**marg, "expected_delta_e8": exp_marg, "drift_e8": d_marg}
    return out, max_drift


def _count_slots(t0: int, arm: str, tier: str, sym: str, side: str, closed_pt: dict[tuple[str, str], list[dict[str, Any]]], open_pt: dict[tuple[str, str], list[dict[str, Any]]]) -> tuple[int, int, int]:
    tot, same_sym, same_side = 0, 0, 0
    for r in closed_pt.get((arm, tier), []):
        if r["entry_ts_ns"] <= t0 < r["close_ts_ns"]:
            tot += 1; same_sym += int(r["symbol"] == sym); same_side += int(r["side"] == side)
    for op in open_pt.get((arm, tier), []):
        if op["entry_ts_ns"] <= t0:
            tot += 1; same_sym += int(op["symbol"] == sym); same_side += int(op["side"] == side)
    return tot, same_sym, same_side


def _analyze_excl_liq(liq: dict[str, Any], own: str, ctr: str, closed_pt: dict[tuple[str, str], list[dict[str, Any]]], open_pt: dict[tuple[str, str], list[dict[str, Any]]],
                      flushes_pt: dict[tuple[str, str], list[dict[str, Any]]], vetoes_arm: dict[str, list[tuple[int, int, str, str, str, str]]]) -> dict[str, Any]:
    t0, tier, sym, side = liq["entry_ts_ns"], liq["tier"], liq["symbol"], liq["side"]
    own_slots = _count_slots(t0, own, tier, sym, side, closed_pt, open_pt)
    ctr_slots = _count_slots(t0, ctr, tier, sym, side, closed_pt, open_pt)
    prior_own = [f for f in flushes_pt.get((own, tier), []) if f["ts_ns"] <= t0]
    prior_ctr = [f for f in flushes_pt.get((ctr, tier), []) if f["ts_ns"] <= t0]
    v_ctr = [{"veto_kind": v[5], "dt_s": (v[0] - t0) / 1e9, "pulse": v[1]} for v in vetoes_arm.get(ctr, []) if v[3] == sym and v[4] == side and abs(v[0] - t0) <= 120_000_000_000]
    v_own = [{"veto_kind": v[5], "dt_s": (v[0] - t0) / 1e9, "pulse": v[1]} for v in vetoes_arm.get(own, []) if v[3] == sym and v[4] == side and abs(v[0] - t0) <= 120_000_000_000]
    cands = [(abs(r["entry_ts_ns"] - t0), False, r) for r in closed_pt.get((ctr, tier), []) if r["symbol"] == sym and r["side"] == side and abs(r["entry_ts_ns"] - t0) <= 180_000_000_000]
    cands += [(abs(op["entry_ts_ns"] - t0), True, op) for op in open_pt.get((ctr, tier), []) if op["symbol"] == sym and op["side"] == side and abs(op["entry_ts_ns"] - t0) <= 180_000_000_000]
    cp_info = None
    if cands:
        _, is_op, c = min(cands, key=lambda x: x[0])
        cp_info = {"pos_id": c["pos_id"], "is_open": is_op, "exit_reason": "OPEN" if is_op else c["exit_reason"], "entry_ts_ns": c["entry_ts_ns"],
                   "entry_px_e8": c["entry_px_e8"], "notional_e8": c["notional_e8"], "fill_ratio": 1.0 if is_op else c["fill_ratio"],
                   "net_pnl_e8": c["upnl_e8"] if is_op else c["net_pnl_e8"], "mae_bps": c["mae_bps"]}
    cause = ("divergent_exit_or_fill_or_sizing" if cp_info else (f"counterpart_shield_veto:{v_ctr[0]['veto_kind']}" if v_ctr else
             ("counterpart_slot_or_position_occupied" if (ctr_slots[1] > 0 or ctr_slots[0] > own_slots[0]) else
              ("post_flush_capital_or_entry_divergence" if (prior_own or prior_ctr) else "entry_gating_or_wallet_divergence"))))
    return {
        "arm": own, "tier": tier, "symbol": sym, "side": side, "pos_id": liq["pos_id"],
        "entry_pulse": liq["entry_pulse"], "close_pulse": liq["close_pulse"], "entry_ts_ns": t0, "close_ts_ns": liq["close_ts_ns"],
        "entry_px_e8": liq["entry_px_e8"], "exit_px_e8": liq["exit_px_e8"], "notional_e8": liq["notional_e8"], "fill_ratio": liq["fill_ratio"],
        "net_pnl_e8": liq["net_pnl_e8"], "mae_bps": liq["mae_bps"], "own_open_slots_at_entry": own_slots[0], "counter_open_slots_at_entry": ctr_slots[0],
        "counter_same_sym_open": ctr_slots[1] > 0, "prior_flush_own_pulse": prior_own[-1]["pulse"] if prior_own else None,
        "prior_flush_counter_pulse": prior_ctr[-1]["pulse"] if prior_ctr else None, "shield_vetoes_counter": v_ctr, "shield_vetoes_own": v_own,
        "counterpart": cp_info, "mechanical_cause": cause,
    }


def _build_f3_v1_div(s118: dict[str, Any], s98: dict[str, Any]) -> dict[str, Any]:
    closed_pt: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for t in s118["trades"]:
        closed_pt.setdefault((t["arm"], t["tier"]), []).append(t)
    open_pt = {k: p["open_positions"] for k, p in s118["portfolios"].items()}
    flushes_pt: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for f in s118["flushes"]:
        flushes_pt.setdefault((f["arm"], f["tier"]), []).append(f)
    vetoes_arm: dict[str, list[tuple[int, int, str, str, str, str]]] = {}
    for v in s118["shield_vetoes_post"]:
        vetoes_arm.setdefault(v[2], []).append(v)
    pairs = (("M1", "M1_FortressV3", "M1_CycleV1"), ("M4", "M4_FortressV3", "M4_CycleV1"))
    by_pair_tier, f3_excl, v1_excl, shared = {}, [], [], []
    for fam, f3a, v1a in pairs:
        by_pair_tier[fam] = {}
        for tier in TIERS_4:
            f3_c = [t for t in closed_pt.get((f3a, tier), []) if t["close_pulse"] > TRACK_B_SPLIT_PULSE]
            v1_c = [t for t in closed_pt.get((v1a, tier), []) if t["close_pulse"] > TRACK_B_SPLIT_PULSE]
            f3_l, v1_l = [t for t in f3_c if t["exit_reason"] == "IsolatedLiquidation"], [t for t in v1_c if t["exit_reason"] == "IsolatedLiquidation"]
            f3_o, v1_o = open_pt.get((f3a, tier), []), open_pt.get((v1a, tier), [])
            f3_o_post = [o for o in f3_o if o["entry_pulse"] > TRACK_B_SPLIT_PULSE]
            v1_o_post = [o for o in v1_o if o["entry_pulse"] > TRACK_B_SPLIT_PULSE]
            p3_118, p1_118 = _sum_ports(s118, (f3a,), (tier,)), _sum_ports(s118, (v1a,), (tier,))
            p3_98, p1_98 = _sum_ports(s98, (f3a,), (tier,)), _sum_ports(s98, (v1a,), (tier,))
            f3_om, v1_om = sum(o["open_realized_drag_e8"] + o["upnl_e8"] for o in f3_o), sum(o["open_realized_drag_e8"] + o["upnl_e8"] for o in v1_o)
            by_pair_tier[fam][tier] = {
                "f3_closed_cnt": len(f3_c), "f3_closed_net_e8": sum(t["net_pnl_e8"] for t in f3_c), "f3_liqs_cnt": len(f3_l), "f3_liqs_net_e8": sum(t["net_pnl_e8"] for t in f3_l),
                "v1_closed_cnt": len(v1_c), "v1_closed_net_e8": sum(t["net_pnl_e8"] for t in v1_c), "v1_liqs_cnt": len(v1_l), "v1_liqs_net_e8": sum(t["net_pnl_e8"] for t in v1_l),
                "closed_diff_e8": sum(t["net_pnl_e8"] for t in f3_c) - sum(t["net_pnl_e8"] for t in v1_c),
                "f3_open_cnt": len(f3_o), "v1_open_cnt": len(v1_o), "f3_open_post_5890_cnt": len(f3_o_post), "v1_open_post_5890_cnt": len(v1_o_post),
                "f3_open_mtm_e8": f3_om, "v1_open_mtm_e8": v1_om, "open_mtm_diff_e8": f3_om - v1_om,
                "marginal_98_118_diff_e8": (p3_118["equity_e8"] - p3_98["equity_e8"]) - (p1_118["equity_e8"] - p1_98["equity_e8"]),
                "total_0_118_diff_e8": p3_118["equity_e8"] - p1_118["equity_e8"]}
            used_v1: set[int] = set()
            for fl in f3_l:
                matches = [(abs(fl["entry_ts_ns"] - vl["entry_ts_ns"]), j, vl) for j, vl in enumerate(v1_l)
                           if j not in used_v1 and vl["symbol"] == fl["symbol"] and vl["side"] == fl["side"] and abs(fl["entry_ts_ns"] - vl["entry_ts_ns"]) <= 120_000_000_000]
                if matches:
                    _, j, vl = min(matches, key=lambda x: x[0])
                    used_v1.add(j)
                    shared.append({"family": fam, "tier": tier, "symbol": fl["symbol"], "side": fl["side"], "f3_pos_id": fl["pos_id"], "v1_pos_id": vl["pos_id"],
                                   "f3_net_e8": fl["net_pnl_e8"], "v1_net_e8": vl["net_pnl_e8"], "diff_e8": fl["net_pnl_e8"] - vl["net_pnl_e8"], "f3_fill": fl["fill_ratio"], "v1_fill": vl["fill_ratio"]})
                else:
                    f3_excl.append(_analyze_excl_liq(fl, f3a, v1a, closed_pt, open_pt, flushes_pt, vetoes_arm))
            for j, vl in enumerate(v1_l):
                if j not in used_v1:
                    v1_excl.append(_analyze_excl_liq(vl, v1a, f3a, closed_pt, open_pt, flushes_pt, vetoes_arm))
        by_pair_tier[fam]["family_total"] = {k: sum(by_pair_tier[fam][t][k] for t in TIERS_4) for k in next(iter(by_pair_tier[fam].values()))}
    return {"split_pulse": TRACK_B_SPLIT_PULSE, "by_pair_tier": by_pair_tier, "m4_tier1000_highlight": by_pair_tier["M4"]["Tier1000"],
            "f3_exclusive_liqs": f3_excl, "v1_exclusive_liqs": v1_excl, "shared_liqs": shared}


def _build_flush_autopsy(s118: dict[str, Any]) -> tuple[dict[str, Any], int]:
    closed_pt: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for t in s118["trades"]:
        closed_pt.setdefault((t["arm"], t["tier"]), []).append(t)
    flushes_out, max_drift = [], 0
    for f in s118["flushes"]:
        arm, tier, ts_ns = f["arm"], f["tier"], f["ts_ns"]
        comp_drift = (f["g_c_e8"] - f["l_red_e8"]) - (f["vlock_delta_e8"] + f["debt_paid_e8"] + f["wallet_reinvest_e8"])
        max_drift = max(max_drift, abs(f["drift_e8"]), abs(comp_drift))
        p = s118["portfolios"].get((arm, tier), {})
        d_acc, d_paid, d_out = p.get("liq_debt_accum_e8", 0), p.get("liq_debt_paid_e8", 0), p.get("liq_debt_outstanding_e8", 0)
        d_drift = (d_acc - d_paid) - d_out
        max_drift = max(max_drift, abs(d_drift))
        tr_pt = closed_pt.get((arm, tier), [])
        pre_6h = [{"pos_id": t["pos_id"], "symbol": t["symbol"], "side": t["side"], "exit_reason": t["exit_reason"], "net_pnl_e8": t["net_pnl_e8"], "dt_before_s": (ts_ns - t["close_ts_ns"]) / 1e9}
                  for t in tr_pt if (ts_ns - _SIX_H_NS) <= t["close_ts_ns"] < ts_ns]
        post_6h = [{"pos_id": t["pos_id"], "symbol": t["symbol"], "side": t["side"], "net_pnl_e8": t["net_pnl_e8"], "dt_after_s": (t["close_ts_ns"] - ts_ns) / 1e9}
                   for t in tr_pt if t["exit_reason"] == "IsolatedLiquidation" and ts_ns < t["close_ts_ns"] <= (ts_ns + _SIX_H_NS)]
        trig = ("prior_isolated_liq" if any(x["exit_reason"] == "IsolatedLiquidation" for x in pre_6h) else
                ("prior_take_profit_or_prune" if pre_6h else ("flush_closed_reds" if f["closed_count"] > 0 else "mtm_recovery_or_gc_growth")))
        flushes_out.append({
            **f, "is_post_5890": f["pulse"] > TRACK_B_SPLIT_PULSE, "computed_flush_drift_e8": comp_drift,
            "portfolio_liq_debt": {"accum_e8": d_acc, "paid_e8": d_paid, "outstanding_e8": d_out, "debt_drift_e8": d_drift},
            "unlock_trigger": trig, "pre_6h_closes": pre_6h,
            "post_6h_liq_count": len(post_6h), "post_6h_liq_loss_e8": sum(x["net_pnl_e8"] for x in post_6h), "post_6h_liqs": post_6h})
    debt_rows, tot_acc, tot_paid, tot_out = [], 0, 0, 0
    for arm in ARMS_11:
        for tier in TIERS_4:
            p = s118["portfolios"].get((arm, tier), {})
            da, dp, do = p.get("liq_debt_accum_e8", 0), p.get("liq_debt_paid_e8", 0), p.get("liq_debt_outstanding_e8", 0)
            max_drift = max(max_drift, abs((da - dp) - do))
            tot_acc += da; tot_paid += dp; tot_out += do
            if da or dp or do: debt_rows.append({"arm": arm, "tier": tier, "accum_e8": da, "paid_e8": dp, "outstanding_e8": do})
    return {"total_flushes": len(flushes_out), "flushes": flushes_out, "flushes_p_gt_5890": [f for f in flushes_out if f["is_post_5890"]],
            "liq_debt_summary": {"accum_e8": tot_acc, "paid_e8": tot_paid, "outstanding_e8": tot_out, "nonzero_portfolios": debt_rows}}, max_drift


def compute_mod_a(snap_118: dict[str, Any], snap_98: dict[str, Any]) -> dict[str, Any]:
    """Compute Module A sections deterministically using exact E8 integer math."""
    eden_side, ed_drift = _build_eden_and_side(snap_118, snap_98)
    flushes, fl_drift = _build_flush_autopsy(snap_118)
    return {
        "max_abs_drift_e8": max(int(snap_118["integrity"]["max_abs_drift_e8"]), int(snap_98["integrity"]["max_abs_drift_e8"]), ed_drift, fl_drift),
        "health": _build_health(snap_118, snap_98), "scoreboard_11arms": _build_scoreboard(snap_118, snap_98),
        "scale_matrix": _build_scale_matrix(snap_118, snap_98), "eden_and_side_splits": eden_side,
        "f3_vs_v1_divergence_p_gt_5890": _build_f3_v1_div(snap_118, snap_98), "cycle_flush_autopsy": flushes,
    }
