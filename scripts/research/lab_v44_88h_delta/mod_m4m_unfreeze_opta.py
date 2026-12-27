"""Agente 2 — M4Manual T2000 Cycles 27-28 Unfreeze, L5/CF Stress, Option A+ vs CycleV2 & R1/R4/R5."""

from __future__ import annotations

import bisect
import json
from pathlib import Path
import sys
from typing import Any

_RESEARCH_DIR = str(Path(__file__).resolve().parents[1])
if _RESEARCH_DIR not in sys.path:
    sys.path.insert(0, _RESEARCH_DIR)

from lab_v44_master42h import ARM_ORDER, CYCLE_V2_ARMS, MANUAL_ARMS, REF_ARMS, TIER_CLIP_USD, TIERS, VIP0_MAKER_BPS, VIP0_TAKER_BPS  # noqa: E402
from lab_v44_master42h.loader_42h import ns_to_iso, round_clean as rc, safe_float, safe_int  # noqa: E402
from . import E8, H43_09_FORMULA, eval_h43_09_e2_stress, usd_e8  # noqa: E402

LIQ_STOP_BPS, TP_REF_BPS = -1945.0, 12.0


def _e8d(**kw: int) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in kw.items():
        iv = safe_int(v); out[f"{k}_e8"], out[f"{k}_usd"] = iv, usd_e8(iv)
    return out


def _e8g(d: dict[str, Any], *keys: str) -> dict[str, Any]: return _e8d(**{k: safe_int(d.get(f"{k}_e8")) for k in keys})
def _reg_at(ser: list[tuple[Any, ...]], pseq: int) -> tuple[Any, ...] | None: return next((r for r in reversed(ser) if r[0] <= pseq), ser[0] if ser else None)
def _arm_reg(reg: dict[tuple[str, str], list[tuple[Any, ...]]], arm: str, pseq: int | None, idx: int, tier: str | None = None) -> int:
    return sum(safe_int(row[idx]) for t in ((tier,) if tier else TIERS) for ser in (reg.get((arm, t)) or [],) for row in (_reg_at(ser, pseq) if pseq is not None else (ser[-1] if ser else None),) if row)


def _load_ls63(m63: dict[str, Any]) -> dict[str, Any]:
    rel = str(m63.get("snapshot_relpath") or "data_local/audit_v431_63h/vault_v4_168h")
    for p in (Path(__file__).resolve().parents[3] / rel / "latest_state.json", Path(rel) / "latest_state.json"):
        if p.is_file():
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
                return d if isinstance(d, dict) else {}
            except (OSError, json.JSONDecodeError, ValueError):
                return {}
    return {}


def _build_cycles_27_28(ds: dict[str, Any], ts63: int, p63: int) -> tuple[dict[str, Any], list[tuple[int, dict[str, Any]]]]:
    all_cfl = [c for c in (ds["events_by_type"].get("cycle_flush") or ()) if c.get("arm") == "M4Manual" and c.get("tier") == "Tier2000"]
    new_cfl = sorted((c for c in all_cfl if safe_int(c.get("ts_ns")) > ts63), key=lambda c: (safe_int(c.get("cycle_num")), safe_int(c.get("ts_ns"))))
    ser = ds["regime_series"].get(("M4Manual", "Tier2000")) or []
    r63, r88 = _reg_at(ser, p63), (ser[-1] if ser else None)
    vl63, vl88, f15_63, f15_88 = (safe_int(r63[4]) if r63 else 0), (safe_int(r88[4]) if r88 else 0), (safe_int(r63[5]) if r63 else 0), (safe_int(r88[5]) if r88 else 0)
    m4m_tr = [t for t in (ds.get("trades") or ()) if t.get("arm") == "M4Manual" and t.get("tier") == "Tier2000"]
    cycles_out, matched = [], []
    for c in new_cfl:
        cnum, cts = safe_int(c.get("cycle_num")), safe_int(c.get("ts_ns"))
        fg, arc, tf = safe_int(c.get("flush_gross_e8")), safe_int(c.get("actual_red_cost_e8")), safe_int(c.get("taker_fee_paid_at_flush_e8"))
        legs = sorted((t for t in m4m_tr if safe_int(t.get("close_ts_ns")) == cts), key=lambda t: (str(t.get("symbol") or ""), safe_int(t.get("trade_id"))))
        leg_rows = []
        for t in legs:
            matched.append((cnum, t))
            ff, ct = safe_int(t.get("first_fill_ts_ns")), safe_int(t.get("close_ts_ns"))
            leg_rows.append({"trade_id": safe_int(t.get("trade_id")), "symbol": str(t.get("symbol") or ""), "side": str(t.get("side") or ""), "exit_reason": str(t.get("exit_reason") or ""),
                             "first_fill_ts_ns": ff, "first_fill_iso": ns_to_iso(ff), "close_ts_ns": ct, "close_iso": ns_to_iso(ct), "hold_h": rc(max(0, ct - ff) / 3.6e12, 4),
                             **_e8g(t, "filled_notional", "gross", "fee_in", "fee_out", "funding", "net"), "mae_bps": rc(safe_float(t.get("mae_bps")), 4), "tp_target_bps": rc(safe_float(t.get("tp_target_bps")), 4)})
        cycles_out.append({"cycle_num": cnum, "ts_ns": cts, "ts_iso": ns_to_iso(cts), "cycle_elapsed_h": rc(safe_float(c.get("cycle_elapsed_secs")) / 3600.0, 4),
                           "open_count_at_flush": safe_int(c.get("open_count_at_flush")), "reds_closed": safe_int(c.get("reds_closed")),
                           "green_count_at_flush": safe_int(c.get("green_count_at_flush")), "babies_spared": safe_int(c.get("babies_spared")),
                           **_e8g(c, "flush_gross", "actual_red_cost", "taker_fee_paid_at_flush", "vault_locked_after", "cycle_op_gain", "net_post", "cycle_min_realizable_gain", "cycle_peak_realizable_gain"),
                           **_e8d(net_swept_to_vault=safe_int(c.get("vault_transfer_e8"))), "rc01_identity_exact": arc == (-fg + tf), "rc01_diff_e8": arc - (-fg + tf), "legs": leg_rows})
    return {"cycles_63h": len(all_cfl) - len(new_cfl), "cycles_88h": len(all_cfl), "new_cycles_count": len(new_cfl),
            **_e8d(vl_before=vl63, vl_after=vl88, vl_delta=vl88 - vl63, f15_63h=f15_63, f15_88h=f15_88, f15_delta=f15_88 - f15_63),
            "all_rc01_identities_exact": bool(cycles_out) and all(x["rc01_identity_exact"] for x in cycles_out), "cycles": cycles_out}, matched


def _build_tid1124_autopsy(ds: dict[str, Any], m63: dict[str, Any], ls63: dict[str, Any], p63: int) -> dict[str, Any]:
    t1124 = ds["trades_by_key"].get(("M4Manual", "Tier2000", 1124)) or {}
    t2005 = ds["trades_by_key"].get(("M4Manual", "Tier2000", 2005)) or {}
    op2040 = ds["open_pos_by_key"].get(("M4Manual", "Tier2000", 2040)) or {}
    snaps = sorted((s for s in (ds.get("open_snaps") or ()) if s[0] == "M4Manual" and s[1] == "Tier2000" and s[2] == 1124), key=lambda s: s[7])
    s63, sworst, slast = next((s for s in reversed(snaps) if s[7] <= p63), snaps[0] if snaps else None), (min(snaps, key=lambda s: s[6]) if snaps else None), (snaps[-1] if snaps else None)
    op63 = next((o for o in (ls63.get("open_positions") or ()) if o.get("arm") == "M4Manual" and o.get("tier") == "Tier2000" and safe_int(o.get("trade_id")) == 1124), None)
    if op63:
        u63, fee63, fnd63, h63, src63 = safe_int(op63.get("upnl_e8")), safe_int(op63.get("open_fee_e8")), safe_int(op63.get("open_fund_e8")), safe_float(op63.get("hold_secs")) / 3600.0, "ls63"
    else:
        surv = ((((m63.get("mod_c_universe_strk_l2a") or {}).get("blackbox_and_strk_whiplash_autopsy") or {}).get("live_open_survivors_ls01") or {}).get("positions") or ())
        mop = next((p for p in surv if p.get("arm") == "M4Manual" and p.get("tier") == "Tier2000" and safe_int(p.get("trade_id")) == 1124), None)
        u63 = int(round(safe_float(mop.get("upnl_usd")) * E8)) if mop else (safe_int(s63[6]) if s63 else 0)
        fee63, fnd63 = (safe_int(s63[10]), safe_int(s63[9])) if s63 else (0, 0)
        h63, src63 = ((safe_float(mop.get("hold_secs")) / 3600.0, "m63") if mop else ((safe_float(s63[5]) / 3600.0 if s63 else 0.0), "open_snap_15m"))
    net63, ff1, ct1, net1 = u63 - fee63 - fnd63, safe_int(t1124.get("first_fill_ts_ns")), safe_int(t1124.get("close_ts_ns")), safe_int(t1124.get("net_e8"))
    ff2, ct2, et3 = safe_int(t2005.get("first_fill_ts_ns")), safe_int(t2005.get("close_ts_ns")), safe_int(op2040.get("entry_ts_ns"))
    up3, fi3, fnd3 = safe_int(op2040.get("upnl_e8")), safe_int(op2040.get("open_fee_e8")), safe_int(op2040.get("open_fund_e8"))
    _sd = lambda s: ({"pulse_seq": safe_int(s[7]), "age_h": rc(safe_float(s[5]) / 3600.0, 4), **_e8d(upnl=safe_int(s[6]), open_fee=safe_int(s[10]), open_fund=safe_int(s[9]))} if s else None)
    return {
        "trade_id": 1124, "symbol": "STRKUSDT", "side": "Long", "entry_ts_ns": ff1, "entry_iso": ns_to_iso(ff1),
        "entry_px_e8": safe_int(t1124.get("entry_px_e8")), "exit_px_e8": safe_int(t1124.get("exit_px_e8")), **_e8g(t1124, "filled_notional"),
        "state_63h_exact": {"source": src63, "hold_h": rc(h63, 4), **_e8d(upnl=u63, open_fee=fee63, open_fund=fnd63, net_mtm=net63)},
        "open_snap_15m_history": {"snapshots_count": len(snaps), "near_63h_le_p63": _sd(s63), "worst_upnl": _sd(sworst), "last_pre_flush": _sd(slast)},
        "fate": "CLOSED_IN_CYCLE_27_FLUSH" if t1124 else "NOT_FOUND", "exit_reason": str(t1124.get("exit_reason") or ""),
        "close_ts_ns": ct1, "close_iso": ns_to_iso(ct1), "hold_h_at_close": rc(max(0, ct1 - ff1) / 3.6e12, 4), "mae_bps": rc(safe_float(t1124.get("mae_bps")), 4),
        **_e8g(t1124, "gross", "fee_in", "fee_out", "funding", "net"),
        **_e8d(recovery_from_63h_upnl=net1 - u63, recovery_from_63h_net=net1 - net63, recovery_from_snap15m_63h=(net1 - safe_int(s63[6])) if s63 else 0),
        "tid_2005_cycle_28": {"trade_id": 2005, "symbol": str(t2005.get("symbol") or "STRKUSDT"), "side": str(t2005.get("side") or "Long"), "fate": "CLOSED_IN_CYCLE_28_FLUSH" if t2005 else "NOT_FOUND",
                              "entry_ts_ns": ff2, "entry_iso": ns_to_iso(ff2), "close_ts_ns": ct2, "close_iso": ns_to_iso(ct2), "hold_h": rc(max(0, ct2 - ff2) / 3.6e12, 4),
                              "mae_bps": rc(safe_float(t2005.get("mae_bps")), 4), **_e8g(t2005, "gross", "fee_in", "fee_out", "funding", "net")},
        "tid_2040_open_88h": {"trade_id": 2040, "symbol": str(op2040.get("symbol") or "STRKUSDT"), "side": str(op2040.get("side") or "Long"), "fate": "OPEN_AT_88H_EOF" if op2040 else "NOT_FOUND",
                              "entry_ts_ns": et3, "entry_iso": ns_to_iso(et3), "entry_px_e8": safe_int(op2040.get("entry_px_e8")), "mark_px_e8": safe_int(op2040.get("mark_px_e8")),
                              "hold_h": rc(safe_float(op2040.get("hold_secs")) / 3600.0, 4), "mae_bps": rc(safe_float(op2040.get("mae_bps")), 4), **_e8d(upnl=up3, open_fee=fi3, open_fund=fnd3, net_mtm=up3 - fi3 - fnd3)},
    }


def _build_l5_stress_and_cf(ds: dict[str, Any], matched: list[tuple[int, dict[str, Any]]]) -> dict[str, Any]:
    by_sym: dict[str, list[dict[str, Any]]] = (ds.get("market_1m") or {}).get("by_symbol") or {}
    ts_sym, rows = {s: [b["ts_ns"] for b in bs] for s, bs in by_sym.items()}, []
    for cnum, tr in matched:
        sym, side, cts = str(tr.get("symbol") or ""), str(tr.get("side") or ""), safe_int(tr.get("close_ts_ns"))
        is_l, bars, tsl = side == "Long", by_sym.get(sym) or [], ts_sym.get(sym) or []
        b_at = bars[min(bisect.bisect_left(tsl, cts), len(bars) - 1)] if bars else None
        bv01, opp = (safe_int(b_at["min_bid_l5_e8" if is_l else "min_ask_l5_e8"]) if b_at else 0), safe_int(tr.get("exit_opp_l5_e8"))
        min_l5 = min((v for v in (bv01, opp) if v > 0), default=0)
        not_e8 = safe_int(tr.get("filled_notional_e8")) or safe_int(tr.get("effective_clip_e8")) or int(round(TIER_CLIP_USD["Tier2000"] * E8))
        ratio, xbps, slip, gt20, gt100 = eval_h43_09_e2_stress(not_e8, min_l5)
        e1 = safe_int(tr.get("net_e8"))
        e0, e2 = e1 + max(0, safe_int(tr.get("fee_out_e8"))), e1 - slip
        entry, exit_px = float(max(safe_int(tr.get("entry_px_e8")), 1)), float(max(safe_int(tr.get("exit_px_e8")), 1))
        tp_own = v if (v := safe_float(tr.get("tp_target_bps"), TP_REF_BPS)) > 0.0 else TP_REF_BPS
        last_cl, outc = ((exit_px / entry - 1.0) if is_l else (1.0 - exit_px / entry)) * 1e4, "OPEN_EOF_MTM"
        for b in bars[bisect.bisect_right(tsl, cts) if bars else 0:]:
            hsp = 0.5 * max(0.0, safe_float(b.get("spread_bps")))
            best, worst, last_cl = (((b["high_mid_e8"] / entry - 1.0) * 1e4 - hsp, (b["low_mid_e8"] / entry - 1.0) * 1e4 - hsp, (b["close_mid_e8"] / entry - 1.0) * 1e4 - hsp) if is_l else ((1.0 - b["low_mid_e8"] / entry) * 1e4 - hsp, (1.0 - b["high_mid_e8"] / entry) * 1e4 - hsp, (1.0 - b["close_mid_e8"] / entry) * 1e4 - hsp))
            if worst <= LIQ_STOP_BPS:
                outc = "LIQUIDATED"; break
            if best >= tp_own:
                outc = "HIT_TP"; break
        bps_net = (tp_own - VIP0_MAKER_BPS) if outc == "HIT_TP" else ((LIQ_STOP_BPS if outc == "LIQUIDATED" else last_cl) - VIP0_TAKER_BPS)
        cf_e8 = int(round(not_e8 * bps_net / 10_000.0)) - safe_int(tr.get("fee_in_e8")) - safe_int(tr.get("funding_e8"))
        rows.append({"cycle_num": cnum, "trade_id": safe_int(tr.get("trade_id")), "symbol": sym, "side": side, "clip_to_l5_ratio": rc(ratio, 4), "extra_slip_bps": rc(xbps, 4),
                     "breach_gt_20pct": gt20, "breach_gt_100pct": gt100, "e0_ge_e1_ge_e2": e0 >= e1 >= e2, "cf_outcome": outc,
                     **_e8d(notional=not_e8, bv01_exit_l5=bv01, exit_opp_l5=opp, min_exit_l5=min_l5, slip=slip, e0=e0, e1=e1, e2=e2, cf_net=cf_e8, saved_vs_cf_e1=e1 - cf_e8, saved_vs_cf_e2=e2 - cf_e8)})
    def _agg(sub: list[dict[str, Any]]) -> dict[str, Any]:
        e0, e1, e2, sl, cf = (sum(r[k] for r in sub) for k in ("e0_e8", "e1_e8", "e2_e8", "slip_e8", "cf_net_e8"))
        return {"legs_count": len(sub), "e0_ge_e1_ge_e2": e0 >= e1 >= e2 and all(r["e0_ge_e1_ge_e2"] for r in sub),
                "breaches_gt_20pct": sum(int(r["breach_gt_20pct"]) for r in sub), "breaches_gt_100pct": sum(int(r["breach_gt_100pct"]) for r in sub),
                "max_clip_to_l5_ratio": rc(max((r["clip_to_l5_ratio"] for r in sub), default=0.0), 4),
                "cf_outcomes": {k: sum(int(r["cf_outcome"] == k) for r in sub) for k in ("LIQUIDATED", "HIT_TP", "OPEN_EOF_MTM")},
                **_e8d(e0=e0, e1=e1, e2=e2, slip=sl, cf_net=cf, saved_vs_cf_e1=e1 - cf, saved_vs_cf_e2=e2 - cf)}
    return {"formula": H43_09_FORMULA, "cyc27": _agg([r for r in rows if r["cycle_num"] == 27]), "cyc28": _agg([r for r in rows if r["cycle_num"] == 28]), "combined": _agg(rows), "legs": rows}


def _build_deconfounding(ds: dict[str, Any], m88: dict[str, Any], p88: dict[str, Any], ls63: dict[str, Any], ts63: int, p63: int) -> dict[str, Any]:
    reg = ds["regime_series"]
    sn88 = {(str(s.get("arm") or ""), str(s.get("tier") or "")): s for s in ((ds.get("latest_state") or {}).get("snapshots") or ())}
    sn63 = {(str(s.get("arm") or ""), str(s.get("tier") or "")): s for s in (ls63.get("snapshots") or ())}
    def _diff(a: str, b: str) -> dict[str, Any]:
        d63_2, d88_2 = _arm_reg(reg, a, p63, 2, "Tier2000") - _arm_reg(reg, b, p63, 2, "Tier2000"), _arm_reg(reg, a, None, 2, "Tier2000") - _arm_reg(reg, b, None, 2, "Tier2000")
        d63_4, d88_4 = _arm_reg(reg, a, p63, 2) - _arm_reg(reg, b, p63, 2), _arm_reg(reg, a, None, 2) - _arm_reg(reg, b, None, 2)
        return _e8d(t2000_63h=d63_2, t2000_88h=d88_2, t2000_delta=d88_2 - d63_2, four_tier_63h=d63_4, four_tier_88h=d88_4, four_tier_delta=d88_4 - d63_4)
    raw_ref, raw_f3 = _diff("M4Manual", "M4Ref"), _diff("M4Manual", "M4FortressV3")
    liq_arms = {
        arm: {"liq_cnt_t2000": 0, "liq_cnt_4t": 0, "r2": 0, "r4": 0,
              **_e8d(liq_debt_t2000=safe_int(((sn88.get((arm, "Tier2000")) or {}).get("cycle_flush") or {}).get("liq_debt_e8")),
                     liq_debt_4t=sum(safe_int(((sn88.get((arm, t)) or {}).get("cycle_flush") or {}).get("liq_debt_e8")) for t in TIERS))}
        for arm in ("M4Manual", "M4Ref", "M4FortressV3", "M4TargetV3", "M4TargetV4")
    }
    pa_action_by_key = {(str(p.get("arm") or ""), str(p.get("tier") or ""), safe_int(p.get("trade_id"))): str(p.get("action") or "") for p in (ds["events_by_type"].get("prune_action") or ()) if str(p.get("rule") or "") == "Emergency"}
    l2a, l2b, pe_m4ref = {a: [0] * 8 for a in ("M4Manual", "M4Ref")}, [0] * 8, 0
    for tr in ds.get("trades") or ():
        arm, tier, er, net, cts = str(tr.get("arm") or ""), str(tr.get("tier") or ""), str(tr.get("exit_reason") or ""), safe_int(tr.get("net_e8")), safe_int(tr.get("close_ts_ns"))
        if er == "IsolatedLiquidation" and arm in liq_arms:
            liq_arms[arm]["liq_cnt_4t"] += 1; liq_arms[arm]["r4"] += net
            if tier == "Tier2000": liq_arms[arm]["liq_cnt_t2000"] += 1; liq_arms[arm]["r2"] += net
        elif er == "PruneEmergency" and arm in l2a:
            pe_m4ref += int(arm == "M4Ref")
            act = pa_action_by_key.get((arm, tier, safe_int(tr.get("trade_id"))), "")
            tgt = l2a[arm] if act == "emergency_taker_close" else (l2b if (arm == "M4Ref" and act == "chronic_taker_close") else None)
            if tgt is not None:
                tgt[0] += 1; tgt[1] += net
                if tier == "Tier2000": tgt[2] += 1; tgt[3] += net
                if cts > ts63:
                    tgt[4] += 1; tgt[5] += net
                    if tier == "Tier2000": tgt[6] += 1; tgt[7] += net
    for d in liq_arms.values():
        d.update(_e8d(realized_liq_t2000=d.pop("r2"), realized_liq_4t=d.pop("r4")))
    m4r, f3_2, f3_4 = l2a["M4Ref"], liq_arms["M4FortressV3"]["realized_liq_t2000_e8"], liq_arms["M4FortressV3"]["realized_liq_4t_e8"]
    vtiers = {
        t: {"dir_drift_63h": dd63, "dir_drift_88h": dd88, "dir_drift_delta": dd88 - dd63, "vol_cap_63h": vc63, "vol_cap_88h": vc88, "vol_cap_delta": vc88 - vc63}
        for t in TIERS for vb88, vb63 in (((sn88.get(("M4Manual", t)) or {}).get("veto_breakdown") or {}, (sn63.get(("M4Manual", t)) or {}).get("veto_breakdown") or {}),)
        for dd63, dd88, vc63, vc88 in ((safe_int(vb63.get("dir_drift")), safe_int(vb88.get("dir_drift")), safe_int(vb63.get("vol_cap")), safe_int(vb88.get("vol_cap"))),)
    }
    p88_dd = safe_int(((((p88.get("mod_p3_freeze_dirdrift_delta") or {}).get("exp05_dirdrift_and_a24_audit") or {}).get("snapshot_veto_totals") or {}).get("dir_drift_by_arm") or {}).get("M4Manual"))
    sb = ((p88.get("mod_p3_freeze_dirdrift_delta") or {}).get("stepper_clean_window_updated") or {}).get("scoreboard_by_family") or {}
    def _ctrl(fam: str, man: str, ref: str) -> dict[str, Any]:
        bt = (sb.get(fam) or {}).get("by_tier") or {}
        e2_2 = rc(safe_float(((bt.get(man) or {}).get("Tier2000") or {}).get("delta_t0_eof_e2_usd")) - safe_float(((bt.get(ref) or {}).get("Tier2000") or {}).get("delta_t0_eof_e2_usd")), 4)
        e2_4 = rc(safe_float((sb.get(fam) or {}).get("manual_minus_ref_e2_usd")), 4)
        return _e8d(full_t2000=_arm_reg(reg, man, None, 2, "Tier2000") - _arm_reg(reg, ref, None, 2, "Tier2000"),
                    full_4t=_arm_reg(reg, man, None, 2) - _arm_reg(reg, ref, None, 2), t0_eof_e2_t2000=int(round(e2_2 * E8)), t0_eof_e2_4t=int(round(e2_4 * E8)))
    pm88 = {str(p.get("pair_id") or ""): p for p in ((m88.get("mod_f_synthesis_stats") or {}).get("global_inference_pairs") or ())}
    def _exs(pid: str) -> dict[str, Any]:
        p = pm88.get(pid) or {}
        return {"pair_id": pid, "t_nw_lag6": rc(safe_float(p.get("t_nw_lag6")), 4),
                **_e8d(delta_e_mtm=int(round(safe_float(p.get("delta_e_mtm_usd")) * E8)), ex_strk_delta=int(round(safe_float(p.get("ex_strk_delta_usd")) * E8)), strk_contrib_delta=int(round(safe_float(p.get("strk_contrib_delta_usd")) * E8)))}
    m3c, m5c, ex_f3, ex_ref = _ctrl("M3", "M3Manual", "M3Ref"), _ctrl("M5", "M5Manual", "M5HeavyRef"), _exs("M4M-M4F3"), _exs("M4M-M4Ref")
    return {
        "raw_differentials": {"m4manual_minus_m4ref": raw_ref, "m4manual_minus_m4f3": raw_f3},
        "a_wave1_liq_and_liq_debt": {"by_arm": liq_arms, **_e8d(m4m_minus_m4f3_ex_liq_t2000=raw_f3["t2000_88h_e8"] + f3_2, m4m_minus_m4f3_ex_liq_4t=raw_f3["four_tier_88h_e8"] + f3_4)},
        "b_l2a_absence_vs_m4ref": {
            "m4manual_l2a_count_4t": l2a["M4Manual"][0], **_e8d(m4manual_l2a_net_4t=l2a["M4Manual"][1]),
            "m4ref_l2a_total": {"count_t2000": m4r[2], "count_4t": m4r[0], **_e8d(net_t2000=m4r[3], net_4t=m4r[1])},
            "m4ref_l2a_wave3_63h_to_88h": {"count_t2000": m4r[6], "count_4t": m4r[4], **_e8d(net_t2000=m4r[7], net_4t=m4r[5])},
            "m4ref_l2b_chronic_separate": {"count_t2000": l2b[2], "count_4t": l2b[0], "wave3_count_t2000": l2b[6], "wave3_count_4t": l2b[4], **_e8d(net_t2000=l2b[3], net_4t=l2b[1], wave3_net_t2000=l2b[7], wave3_net_4t=l2b[5])},
            "m4ref_prune_emergency_total_4t": pe_m4ref, "m4ref_l2a_plus_l2b_reconciles_1to1": (m4r[0] + l2b[0]) == pe_m4ref,
            **_e8d(m4m_minus_m4ref_ex_l2a_t2000=raw_ref["t2000_88h_e8"] + m4r[3], m4m_minus_m4ref_ex_l2a_4t=raw_ref["four_tier_88h_e8"] + m4r[1]),
        },
        "c_exp05_dirdrift_and_volcap_vetoes": {
            "source_63h": "ls63" if sn63 else "unavailable_in_m63", "p88_dir_drift_88h_check": p88_dd,
            "m4manual_4t": {k: sum(vtiers[t][k] for t in TIERS) for k in ("dir_drift_63h", "dir_drift_88h", "dir_drift_delta", "vol_cap_63h", "vol_cap_88h", "vol_cap_delta")},
            "m4manual_t2000": vtiers["Tier2000"], "m4manual_by_tier": vtiers,
        },
        "d_zero_liq_stepper_controls_and_ex_strk": {
            "m3manual_minus_m3ref": m3c, "m5manual_minus_m5heavyref": m5c, "ex_strk_m4m_minus_m4f3": ex_f3, "ex_strk_m4m_minus_m4ref": ex_ref,
            "anti_mirage_verdict": "MIRAGE_CONFOUNDED_BY_STRK_LIQ_L2A_AND_DIRDRIFT" if (ex_f3["ex_strk_delta_usd"] < 0 and ex_ref["ex_strk_delta_usd"] < 0 and m3c["t0_eof_e2_4t_usd"] < 0 and m5c["t0_eof_e2_4t_usd"] < 0) else "REQUIRES_REVIEW",
        },
    }


def _build_option_a_plus_vs_v2(ds: dict[str, Any], p88: dict[str, Any], ts63: int, p63: int) -> dict[str, Any]:
    sweeps = sorted((ds["events_by_type"].get("vault_sweep") or ()), key=lambda e: safe_int(e.get("ts_ns")))
    pre_sw, new_sw = [s for s in sweeps if safe_int(s.get("ts_ns")) <= ts63], [s for s in sweeps if safe_int(s.get("ts_ns")) > ts63]
    pre_e8, new_e8 = sum(safe_int(s.get("amount_e8")) for s in pre_sw), sum(safe_int(s.get("amount_e8")) for s in new_sw)
    new_rows = [{"arm": str(s.get("arm") or ""), "tier": str(s.get("tier") or ""), "ts_ns": safe_int(s.get("ts_ns")), "ts_iso": ns_to_iso(safe_int(s.get("ts_ns"))), "phase_after": str(s.get("phase_after") or ""), **_e8g(s, "amount", "vault_locked_after"), **_e8d(taker_fee=0)} for s in new_sw]
    reg, cfl = ds["regime_series"], ds["events_by_type"].get("cycle_flush") or ()
    def _grp(arms: tuple[str, ...]) -> dict[str, Any]:
        by_arm, de_t, dvl_t, vl88_t, nf_t, tf_t = {}, 0, 0, 0, 0, 0
        for a in arms:
            de, vl63, vl88 = _arm_reg(reg, a, None, 2) - _arm_reg(reg, a, p63, 2), _arm_reg(reg, a, p63, 4), _arm_reg(reg, a, None, 4)
            nf, tf = sum(1 for c in cfl if c.get("arm") == a and safe_int(c.get("ts_ns")) > ts63), sum(1 for c in cfl if c.get("arm") == a)
            by_arm[a] = {**_e8d(delta_e_mtm=de, delta_vl=vl88 - vl63, vl_88h=vl88), "new_flushes_63h_to_88h": nf, "total_flushes_88h": tf}
            de_t += de; dvl_t += vl88 - vl63; vl88_t += vl88; nf_t += nf; tf_t += tf
        return {"by_arm": by_arm, **_e8d(total_delta_e_mtm=de_t, total_delta_vl=dvl_t, total_vl_88h=vl88_t), "total_new_flushes_63h_to_88h": nf_t, "total_flushes_88h": tf_t}
    ref_g, v2_g = _grp(tuple(a for a in ARM_ORDER if a in REF_ARMS)), _grp(tuple(a for a in ARM_ORDER if a in CYCLE_V2_ARMS))
    cfa = (p88.get("mod_p3_freeze_dirdrift_delta") or {}).get("cycle_freeze_autopsy") or {}
    return {
        "new_sweeps_63h_to_88h": new_rows, "new_sweeps_count": len(new_rows), "pre_63h_sweeps_count": len(pre_sw), "cumulative_sweeps_count": len(sweeps),
        **_e8d(new_vl=new_e8, new_sweeps_taker_fee=0, pre_63h_vl=pre_e8, cumulative_vl=pre_e8 + new_e8,
               delta_vl_opta_minus_v2=ref_g["total_delta_vl_e8"] - v2_g["total_delta_vl_e8"], delta_emtm_opta_minus_v2=ref_g["total_delta_e_mtm_e8"] - v2_g["total_delta_e_mtm_e8"]),
        "option_a_plus_ref_arms": ref_g, "cyclev2_arms": v2_g,
        "cyclev2_freeze_diagnostics": {"new_flushes_63h_to_88h": v2_g["total_new_flushes_63h_to_88h"], "theta_cap_pct": 35.0, "by_arm_tier": cfa.get("cycle_v2_arms") or {}, "closest_approaches_top5": cfa.get("closest_v2_approaches_top5") or []},
    }


def _build_v4_v3_sec33_dossier(ds: dict[str, Any], m63: dict[str, Any], m88: dict[str, Any], p63: int) -> dict[str, Any]:
    reg = ds["regime_series"]
    sn88 = {(str(s.get("arm") or ""), str(s.get("tier") or "")): s for s in ((ds.get("latest_state") or {}).get("snapshots") or ())}
    v4_t = {
        t: {**_e8d(v3_e_mtm_88h=e3, v4_e_mtm_88h=e4, diff_v4_minus_v3=e4 - e3, v3_vl_88h=_arm_reg(reg, "M4TargetV3", None, 4, t), v4_vl_88h=_arm_reg(reg, "M4TargetV4", None, 4, t)),
            "v3_cycles_88h": safe_int((sn88.get(("M4TargetV3", t)) or {}).get("cycles_completed")), "v4_cycles_88h": safe_int((sn88.get(("M4TargetV4", t)) or {}).get("cycles_completed"))}
        for t in TIERS for e3, e4 in ((_arm_reg(reg, "M4TargetV3", None, 2, t), _arm_reg(reg, "M4TargetV4", None, 2, t)),)
    }
    d4t, lg_id, sm_z = sum(v4_t[t]["diff_v4_minus_v3_e8"] for t in TIERS), v4_t["Tier1000"]["diff_v4_minus_v3_e8"] == 0 and v4_t["Tier2000"]["diff_v4_minus_v3_e8"] == 0, v4_t["Tier100"]["v4_cycles_88h"] == 0 and v4_t["Tier200"]["v4_cycles_88h"] == 0
    pm63, pm88 = ({str(p.get("pair_id") or ""): p for p in ((m.get("mod_f_synthesis_stats") or {}).get("global_inference_pairs") or ())} for m in (m63, m88))
    def _pev(a: str, b: str, pid: str | None) -> dict[str, Any]:
        d63, d88 = _arm_reg(reg, a, p63, 2) - _arm_reg(reg, b, p63, 2), _arm_reg(reg, a, None, 2) - _arm_reg(reg, b, None, 2)
        t63, t88 = _arm_reg(reg, a, p63, 2, "Tier2000") - _arm_reg(reg, b, p63, 2, "Tier2000"), _arm_reg(reg, a, None, 2, "Tier2000") - _arm_reg(reg, b, None, 2, "Tier2000")
        p0, p1 = (pm63.get(pid) or {}) if pid else {}, (pm88.get(pid) or {}) if pid else {}
        return {"arm_a": a, "arm_b": b, **_e8d(diff_4t_63h=d63, diff_4t_88h=d88, delta_4t_63h_to_88h=d88 - d63, diff_t2000_63h=t63, diff_t2000_88h=t88),
                "t_nw_lag6_63h": rc(safe_float(p0.get("t_nw_lag6")), 4) if p0 else None, "t_nw_lag6_88h": rc(safe_float(p1.get("t_nw_lag6")), 4) if p1 else None,
                "ex_strk_63h_usd": rc(safe_float(p0.get("ex_strk_delta_usd")), 4) if p0 else None, "ex_strk_88h_usd": rc(safe_float(p1.get("ex_strk_delta_usd")), 4) if p1 else None}
    v3_63, v3_88 = (((m.get("mod_b_cycles_v2_v3_stepper") or {}).get("target_v3_enigma") or {}).get("grand_total_all_v3") or {} for m in (m63, m88))
    return {
        "v4_vs_v3_longitudinal": {"by_tier": v4_t, **_e8d(four_tier_diff_v4_minus_v3=d4t), "large_tiers_exact_identity": lg_id, "small_tiers_v4_zero_cycles": sm_z, "verdict": "IDENTICAL_IN_LARGE_TIERS_ZERO_CYCLES_IN_SMALL_TIERS_AT_88H" if (lg_id and sm_z) else "DIVERGENCE_DETECTED"},
        "sec33_v3_dossier": {
            "m3targetv3_minus_m3ref": _pev("M3TargetV3", "M3Ref", "M3V3-M3Ref"), "m5heavytargetv3_minus_m5heavyref": _pev("M5HeavyTargetV3", "M5HeavyRef", "M5V3-M5Ref"),
            "target_v3_rebound_grand_total": {
                "legs_total": safe_int(v3_88.get("legs_total")), "legs_touched_tp_63h": safe_int(v3_63.get("legs_touched_tp_own_cnt")), "legs_touched_tp_88h": safe_int(v3_88.get("legs_touched_tp_own_cnt")),
                "rebound_pct_63h": rc(safe_float(v3_63.get("tp_own_rebound_pct")), 2), "rebound_pct_88h": rc(safe_float(v3_88.get("tp_own_rebound_pct")), 2),
                **_e8d(rebound_missed_63h=int(round(safe_float(v3_63.get("counterfactual_rebound_missed_usd")) * E8)), rebound_missed_88h=int(round(safe_float(v3_88.get("counterfactual_rebound_missed_usd")) * E8)),
                       total_delta_63h=int(round(safe_float(v3_63.get("total_delta_usd")) * E8)), total_delta_88h=int(round(safe_float(v3_88.get("total_delta_usd")) * E8))),
            },
        },
        "sec33_t1_dossier": {"m3target01_minus_m3ref": _pev("M3Target01", "M3Ref", "M3T1-M3Ref"), "m5heavytarget01_minus_m5heavyref": _pev("M5HeavyTarget01", "M5HeavyRef", None), "m4target01_minus_m4ref": _pev("M4Target01", "M4Ref", "M4T1-M4Ref")},
    }


def _build_falsified_r1_r4_r5(ds: dict[str, Any], m63: dict[str, Any], m88: dict[str, Any], r1_88: dict[str, Any], p63: int) -> dict[str, Any]:
    dm63, dm88 = (m63.get("mod_f_synthesis_stats") or {}).get("v44_decision_matrix") or {}, (m88.get("mod_f_synthesis_stats") or {}).get("v44_decision_matrix") or {}
    r1_sc63, r1_sc88 = (m63.get("frozen_r1_summary") or {}).get("sample_counts") or {}, (r1_88.get("meta") or {}).get("sample_counts") or {}
    unc88 = (r1_88.get("mod_d") or {}).get("unconditional_inference") or {}
    r1020, tpp8, cond88 = unc88.get("run_10_20") or {}, unc88.get("tp_p8") or {}, ((r1_88.get("mod_d") or {}).get("conditional_rules_inference") or {}).get("run_10_20") or {}
    c_pass = sum(1 for v in cond88.values() if isinstance(v, dict) and (v.get("passes_stage1_prereg") or v.get("passed")))
    r1_v63, r1_v88 = str(((m63.get("frozen_r1_summary") or {}).get("verdict") or {}).get("code") or ""), str(((r1_88.get("mod_d") or {}).get("verdict") or {}).get("code") or "")
    def _r4(m: dict[str, Any], dm: dict[str, Any]) -> dict[str, Any]:
        d = m.get("mod_d_pa01_queue_aborts") or {}
        ov, mx = (d.get("pa01_overview_and_stratification") or {}).get("overall") or {}, d.get("false_aborts_vs_adverse_selection_matrix") or {}
        mxo, cr = mx.get("overall") or {}, mx.get("candidate_relaxations") or {}
        rp = sum(1 for v in cr.values() if isinstance(v, dict) and v.get("verdict") == "RELAX_CANDIDATE_STAGE2")
        return {"n": safe_int(ov.get("n")), "would_fill_n": safe_int(ov.get("would_fill_cnt")), "wf_mo15_bps": rc(safe_float(ov.get("wf_mo_15s_mean_bps")), 4), "e1_bps": rc(safe_float(mxo.get("ev_e1_bps")), 4),
                "relax_pass": rp, "relax_total": len(cr), "relax_pass_str": f"{rp}/{len(cr)}", "verdict": str(mxo.get("verdict") or ""), "decision_status": str((dm.get("R4_PA01_QUEUE_ABORTS") or {}).get("status") or "")}
    reg = ds["regime_series"]
    f15_63, f15_88 = sum(_arm_reg(reg, a, p63, 5) for a in MANUAL_ARMS), sum(_arm_reg(reg, a, None, 5) for a in MANUAL_ARMS)
    def _r5(m: dict[str, Any], dm: dict[str, Any], f15_e8: int) -> dict[str, Any]:
        e = m.get("mod_e_zombies_bz02_r5") or {}
        bz = e.get("bz02_breakeven_decay_counterfactual") or {}
        emp, grd = bz.get("empirical_closed_ge8h") or {}, bz.get("counterfactual_grid") or {}
        sub = [v for v in grd.values() if isinstance(v, dict) and safe_float(v.get("tau_bps"), 4.0) < 4.0]
        rules = ((e.get("r5_fondo15_one_to_one_simulation") or {}).get("manual_arms_real") or {}).get("rules") or {}
        gp = sum(1 for v in rules.values() if isinstance(v, dict) and v.get("gate_pass"))
        return {"closed_ge_8h": safe_int(emp.get("n_closed_ge8h")), "open_ge_8h": safe_int(emp.get("n_open_ge8h")), "rescued": max((safe_int(v.get("open_zombies_rescued_cnt")) for v in sub), default=0),
                "false_cut_pct": rc(min((safe_float(v.get("false_cut_rate_pct")) for v in sub), default=0.0), 2), **_e8d(f15_live=f15_e8),
                "r5_gates_passed": gp, "r5_gates_total": len(rules), "r5_gates_str": f"{gp}/{len(rules)}", "verdict": str((dm.get("R5_ZOMBIES_BZ02_F15") or {}).get("status") or "")}
    r4_63, r4_88, r5_63, r5_88, r1_st88 = _r4(m63, dm63), _r4(m88, dm88), _r5(m63, dm63, f15_63), _r5(m88, dm88, f15_88), str((dm88.get("R1_WIN_CEILINGS") or {}).get("status") or "")
    any_rev = not (r1_st88 == "SCAR_LOCK_FALSIFIED" and c_pass == 0 and r4_88["decision_status"] == "SCAR_LOCK_FALSIFIED" and r4_88["relax_pass"] == 0 and r5_88["verdict"] == "SCAR_LOCK_FALSIFIED" and r5_88["r5_gates_passed"] == 0)
    return {
        "r1_win_ceilings": {
            "h63": {"raw_bg01": safe_int(r1_sc63.get("raw_bg01_16arms")), "dedup_n": safe_int(r1_sc63.get("dedup_physical_exact")), "verdict": r1_v63, "decision_status": str((dm63.get("R1_WIN_CEILINGS") or {}).get("status") or "")},
            "h88": {"raw_bg01": safe_int(r1_sc88.get("raw_bg01_16arms")), "dedup_n": safe_int(r1_sc88.get("dedup_physical_exact")), "run_10_20_e1_bps": rc(safe_float((r1020.get("nw_e1") or {}).get("mean")), 4),
                    "run_10_20_t_nw": rc(safe_float(r1020.get("t_nw")), 4), "tp_p8_e1_bps": rc(safe_float((tpp8.get("nw_e1") or {}).get("mean")), 4), "tp_p8_t_nw": rc(safe_float(tpp8.get("t_nw")), 4),
                    "cond_pass": c_pass, "cond_total": len(cond88), "cond_pass_str": f"{c_pass}/{len(cond88)}", "verdict": r1_v88, "decision_status": r1_st88},
            "delta_63h_to_88h": {"raw_bg01_delta": safe_int(r1_sc88.get("raw_bg01_16arms")) - safe_int(r1_sc63.get("raw_bg01_16arms")), "dedup_n_delta": safe_int(r1_sc88.get("dedup_physical_exact")) - safe_int(r1_sc63.get("dedup_physical_exact")), "verdict_unchanged": r1_v63 == r1_v88},
        },
        "r4_pa01_queue_aborts": {"h63": r4_63, "h88": r4_88, "delta_63h_to_88h": {"n_delta": r4_88["n"] - r4_63["n"], "wf_mo15_delta_bps": rc(r4_88["wf_mo15_bps"] - r4_63["wf_mo15_bps"], 4), "e1_delta_bps": rc(r4_88["e1_bps"] - r4_63["e1_bps"], 4), "verdict_unchanged": r4_63["verdict"] == r4_88["verdict"]}},
        "r5_zombies_bz02_f15": {"h63": r5_63, "h88": r5_88, "delta_63h_to_88h": {"closed_ge_8h_delta": r5_88["closed_ge_8h"] - r5_63["closed_ge_8h"], "rescued_delta": r5_88["rescued"] - r5_63["rescued"], **_e8d(f15_live_delta=f15_88 - f15_63), "verdict_unchanged": r5_63["verdict"] == r5_88["verdict"]}},
        "any_reversal_sign": any_rev, "overall_verdict": "ALL_THREE_REMAIN_SCAR_LOCK_FALSIFIED" if not any_rev else "REVERSAL_DETECTED_REAUDIT",
    }


def run_mod_m4m_unfreeze_opta(ds: dict[str, Any], m63: dict[str, Any], m88: dict[str, Any], p88: dict[str, Any], r1_88: dict[str, Any]) -> dict[str, Any]:
    """Execute Agente 2 forensic delta: M4Manual T2000 unfreeze, Option A+ vs CycleV2, V4/V3/T1 & R1/R4/R5."""
    ts63, p63, ls63 = safe_int((m63.get("meta") or {}).get("ts_ns")), safe_int((m63.get("meta") or {}).get("pulse_seq")), _load_ls63(m63)
    cyc_block, matched = _build_cycles_27_28(ds, ts63, p63)
    return {
        "m4manual_t2000_cycles_27_28": cyc_block, "old_strk_long_tid1124_autopsy": _build_tid1124_autopsy(ds, m63, ls63, p63),
        "flush_l5_stress_e0_e1_e2_and_cf": _build_l5_stress_and_cf(ds, matched), "deconfounding_m4manual_t2000": _build_deconfounding(ds, m88, p88, ls63, ts63, p63),
        "option_a_plus_vs_cyclev2_delta": _build_option_a_plus_vs_v2(ds, p88, ts63, p63), "v4_vs_v3_and_sec33_dossier": _build_v4_v3_sec33_dossier(ds, m63, m88, p63),
        "falsified_lines_r1_r4_r5_check": _build_falsified_r1_r4_r5(ds, m63, m88, r1_88, p63),
    }
