"""Streaming E8 vault loader for VORTEX-ALFA-4.2.1 96.0h K=0 audit."""

from __future__ import annotations

from bisect import bisect_right
from datetime import datetime, timezone
import json
import math
from pathlib import Path
from typing import Iterator

from scripts.research.lab_v421_96h import ARMS_ORDER, E8, TIERS_ORDER, TIER_W0_E8

_NORM_ARM: dict[str, str] = {a.replace("_", ""): a for a in ARMS_ORDER} | {a: a for a in ARMS_ORDER}
_T_INT = ("target_notional_e8", "effective_clip_e8", "entry_px_e8", "exit_px_e8",
          "qty_e8", "partial_fills_count", "open_slots_before", "open_slots_same_side_at_entry")
_T_FLT = ("fill_ratio", "mfe_bps", "min_dist_liq_pct", "score_3f", "sigma_60s_bps")
_T_OPT = ("sec_to_mae_200_bp", "sec_to_mae_500_bp", "sec_to_mae_945_bp", "sec_to_mae_1500_bp",
          "best_recovery_after_500bp_bps", "first_be_touch_ts_ns")
_CF_MAP = (
    ("cycle_idx", "cycle_num", int), ("variant", "variant", str), ("l_red_e8", "actual_red_cost_e8", int),
    ("g_c_e8", "g_cycle_e8", int), ("cycle_op_gain_e8", "cycle_op_gain_e8", int), ("ratio_r", "ratio_pct", float),
    ("theta_pct", "theta_pct", float), ("vault_locked_delta_e8", "vault_transfer_e8", int),
    ("vault_locked_after_e8", "vault_locked_after_e8", int), ("op_wallet_after_e8", "op_wallet_after_e8", int),
    ("debt_paid_e8", "debt_paid_e8", int), ("liq_debt_e8", "liq_debt_e8", int), ("capital_retained_e8", "capital_retained_e8", int),
    ("net_post_e8", "net_post_e8", int), ("reds_closed", "reds_closed", int), ("babies_spared", "babies_spared", int),
    ("taker_fills", "taker_fills", int), ("cycle_elapsed_secs", "cycle_elapsed_secs", float))


def _iter_jsonl(path: Path, corrupt_box: list[int]) -> Iterator[dict]:
    """Stream non-empty JSONL records, counting corrupt lines."""
    with path.open("rb") as f:
        for line in f:
            if line.strip():
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    corrupt_box[0] += 1


def _pulse_at(ts_ns: int, p_ts: list[int], p_seq: list[int]) -> int:
    if not p_ts:
        return 0
    i = bisect_right(p_ts, ts_ns) - 1
    if i < 0:
        return p_seq[0]
    return p_seq[i + 1] if (i + 1 < len(p_ts) and p_ts[i + 1] - ts_ns < ts_ns - p_ts[i]) else p_seq[i]


def _scan_disk(vdir: Path) -> tuple[int, dict[str, int], int]:
    by_kind = {k: 0 for k in ("market_1m", "latest_state", "events", "trades", "regime_1m", "open_snap_15m")}
    total = fcount = 0
    for p in vdir.rglob("*"):
        if p.is_file():
            sz = p.stat().st_size
            total, fcount = total + sz, fcount + 1
            if p.stem in by_kind:
                by_kind[p.stem] += sz
    return total, by_kind, fcount


def _load_market_1m(path: Path, lightweight: bool, corrupt_box: list[int], open_syms: dict[str, list[dict]]) -> tuple[dict, dict, list[int], list[int]]:
    pts, syms, l1_map, l1_eq_min = [], set(), {}, True
    rows = echo_zero = c_mid = c_mark = c_idx = c_basis = c_fund = c_l1 = c_hawk = 0
    for rec in _iter_jsonl(path, corrupt_box):
        pseq, ts_ns = int(rec["pulse_seq"]), int(rec["ts_ns"])
        pts.append((ts_ns, pseq))
        for s in rec["symbols"]:
            rows += 1
            sym = str(s["symbol"])
            syms.add(sym)
            mid, mrk, idx = s.get("mid_e8"), s.get("close_mark_e8"), s.get("close_index_e8")
            c_mid, echo_zero = (c_mid + 1, echo_zero) if (mid is not None and int(mid) > 0) else (c_mid, echo_zero + 1)
            c_mark, c_idx = c_mark + int(mrk is not None and int(mrk) > 0), c_idx + int(idx is not None and int(idx) > 0)
            bas, hwk = s.get("max_abs_basis_1m_bps"), s.get("max_hawkes_rho_1m")
            c_basis += int(bas is not None and math.isfinite(float(bas)))
            c_fund += int(s.get("funding_rate_e8") is not None)
            c_hawk += int(hwk is not None and math.isfinite(float(hwk)))
            ml1 = s.get("min_l1_depth_e8")
            if ml1 is not None and int(ml1) > 0:
                c_l1 += 1
                l1_eq_min = l1_eq_min and (int(ml1) == min(int(s.get("min_bid_l1_e8", 0) or 0), int(s.get("min_ask_l1_e8", 0) or 0)))
            if not lightweight:
                l1_map[(pseq, sym)] = int(ml1 or 0)
            hi, lo = int(s.get("high_mid_e8") or 0), int(s.get("low_mid_e8") or 0)
            if sym in open_syms and hi > 0 and lo > 0:
                for op in open_syms[sym]:
                    if ts_ns >= op["entry_ts"] and op["entry_px_e8"] > 0:
                        ent = op["entry_px_e8"]
                        op["mae_bps"] = max(op["mae_bps"], ((ent - lo) if op["side"] == "Long" else (hi - ent)) * 10000.0 / ent)
    pts.sort()
    p_ts, p_seq = [x[0] for x in pts], [x[1] for x in pts]
    ps = sorted(p_seq)
    gaps = sum(ps[i] - ps[i - 1] - 1 for i in range(1, len(ps)) if ps[i] != ps[i - 1] + 1)
    pct = lambda c: (100.0 * c / rows) if rows else 0.0
    min_ts, max_ts = (p_ts[0], p_ts[-1]) if p_ts else (0, 0)
    utc = lambda t: datetime.fromtimestamp(t / 1e9, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    meta = {"min_pulse": ps[0] if ps else 0, "max_pulse": ps[-1] if ps else 0, "pulses_count": len(pts),
            "start_ts": min_ts, "end_ts": max_ts, "start_utc": utc(min_ts), "end_utc": utc(max_ts),
            "duration_hours": len(pts) / 60.0, "duration_wall_hours": ((max_ts - min_ts) / 3_600_000_000_000.0) if p_ts else 0.0}
    cov = {"mid_e8_cov_pct": pct(c_mid), "mark_cov_pct": pct(c_mark), "index_cov_pct": pct(c_idx), "basis_cov_pct": pct(c_basis),
           "funding_cov_pct": pct(c_fund), "l1_cov_pct": pct(c_l1), "hawkes_cov_pct": pct(c_hawk), "echo_zero": echo_zero,
           "symbols_count": len(syms), "rows_count": rows, "pulse_gaps": gaps,
           "market_1m_l1_fields": {"key": "min_l1_depth_e8", "unit": "usd_e8", "scale_e8": E8,
                                   "equals_min_bid_ask": l1_eq_min, "bid_key": "min_bid_l1_e8", "ask_key": "min_ask_l1_e8"}}
    if not lightweight:
        cov["min_l1_by_pulse_sym"] = l1_map
    return meta, cov, p_ts, p_seq


def _parse_scalar(raw: str) -> object:
    vc = raw.rstrip("s")
    try:
        return int(vc)
    except ValueError:
        try:
            v = float(vc)
            return v if math.isfinite(v) else 0.0
        except ValueError:
            return raw


def _parse_feeder(raw_events: list[tuple[int, str, str]]) -> dict:
    h_ts = [ts for ts, st, _ in raw_events if st == "HEALTH"]
    h_dts = [(h_ts[i] - h_ts[i - 1]) / 1e9 for i in range(1, len(h_ts))]
    gaps, streams, reconn_cnt = [d for d in h_dts if d > 90.0], {}, 0
    for _, st, det in raw_events:
        if st == "RECONNECT":
            reconn_cnt += 1
            s = det.split()[0] if det else "unknown"
            streams[s] = streams.get(s, 0) + 1
    last_health = next(({t.split("=", 1)[0]: _parse_scalar(t.split("=", 1)[1]) for t in det.split() if "=" in t}
                        for _, st, det in reversed(raw_events) if st == "HEALTH"), {})
    return {"health_count": len(h_ts), "reconnect_count": reconn_cnt, "reconnect_by_stream": streams,
            "gaps_gt_90s": len(gaps), "total_gap_seconds": sum(gaps),
            "min_health_dt_seconds": min(h_dts) if h_dts else 0.0, "max_health_dt_seconds": max(h_dts) if h_dts else 0.0,
            "last_health_detail": last_health}


def _alloc_open_realized(ops: list[dict], target_e8: int, snap_pos: list[dict], open_fund_by_sym: dict[str, int], shrunk_tids: set[int]) -> None:
    if not ops:
        return
    snap_sig: dict[tuple[str, str, int], list[dict]] = {}
    for sp in snap_pos:
        snap_sig.setdefault((sp["symbol"], sp["side"], int(sp["entry_px_e8"])), []).append(sp)
    base, weights, sym_idx = [], [], {}
    for idx, op in enumerate(ops):
        sym_idx.setdefault(op["symbol"], []).append(idx)
        matches = snap_sig.get((op["symbol"], op["side"], op["entry_px_e8"]))
        if matches:
            sp = matches.pop(0)
            fee_i, fund_i, w_i = int(sp["open_fee_e8"]), int(sp["open_fund_e8"]), max(1, op["notional_e8"] * (4 if int(sp["trade_id"]) in shrunk_tids else 1))
        else:
            fee_i, fund_i, w_i = op["notional_e8"] * 2 // 10_000, 0, max(1, op["notional_e8"])
        op["open_fee_e8"], op["open_fund_e8"] = fee_i, fund_i
        base.append(-fee_i - fund_i)
        weights.append(w_i)
    for sym, idxs in sym_idx.items():
        if len(idxs) == 1 and sym in open_fund_by_sym:
            i0 = idxs[0]
            ops[i0]["open_fund_e8"] = open_fund_by_sym[sym]
            base[i0] = -ops[i0]["open_fee_e8"] - open_fund_by_sym[sym]
    rem, w_tot = target_e8 - sum(base), sum(weights)
    if rem != 0 and w_tot > 0:
        sign, abs_rem = (1 if rem > 0 else -1), abs(rem)
        parts = [(abs_rem * w) // w_tot for w in weights]
        for i in sorted(range(len(ops)), key=lambda i: (-(abs_rem * weights[i] % w_tot), i))[: abs_rem - sum(parts)]:
            parts[i] += 1
        base = [b + sign * p for b, p in zip(base, parts)]
    for op, val in zip(ops, base):
        op["open_realized_alloc_e8"] = val


def _parse_open_positions(raw_ops: list[dict]) -> tuple[dict[tuple[str, str], list[dict]], dict[str, list[dict]]]:
    out, by_sym = {}, {}
    for op in raw_ops:
        arm, tier, side, sym = _NORM_ARM[op["arm"]], op["tier"], op["side"], op["symbol"]
        mrk, ent, liq, qty, ets = int(op["mark_px_e8"]), int(op["entry_px_e8"]), int(op["liq_px_e8"]), int(op["qty_e8"]), int(op["entry_ts_ns"])
        diff_liq = (mrk - liq) if side == "Long" else (liq - mrk)
        inst_adv = max(0.0, -(((mrk - ent) if side == "Long" else (ent - mrk)) * 10000.0 / ent)) if ent > 0 else 0.0
        rec = {
            "pos_key": f"{arm}|{tier}|{sym}|{side}|{ets}", "arm": arm, "tier": tier, "symbol": sym, "side": side,
            "entry_ts": ets, "entry_pulse": 0, "entry_px_e8": ent, "mark_px_e8": mrk, "liq_px_e8": liq,
            "notional_e8": qty * ent // E8, "mark_notional_e8": qty * mrk // E8, "upnl_e8": int(op["upnl_e8"]),
            "dliq_pct": (diff_liq * 100.0 / ent) if ent > 0 else 0.0,
            "dliq_mark_pct": (diff_liq * 100.0 / mrk) if mrk > 0 else 0.0, "mae_bps": inst_adv, "inst_mae_bps": inst_adv,
            "raw_open_fields": {"qty_e8": qty, "tp_px_e8": int(op["tp_px_e8"]), "sl_px_e8": op.get("sl_px_e8"), "hold_secs": float(op["hold_secs"]), "entry_ts_ns": ets},
        }
        out.setdefault((arm, tier), []).append(rec)
        by_sym.setdefault(sym, []).append(rec)
    return out, by_sym


def _norm_trade(t: dict, p_ts: list[int], p_seq: list[int]) -> tuple[dict, int]:
    t_arm, tier = _NORM_ARM[t["arm"]], t["tier"]
    net_e8, gross_e8, fin, fout, fund = int(t["net_e8"]), int(t["gross_e8"]), int(t["fee_in_e8"]), int(t["fee_out_e8"]), int(t["funding_e8"])
    fees_e8 = fin + fout
    drift = max(abs(net_e8 - (gross_e8 - fees_e8 - fund)), abs(int(t.get("drift_e8", 0))))
    ets, cts, not_e8, mae, tid = int(t["first_fill_ts_ns"]), int(t["close_ts_ns"]), int(t["filled_notional_e8"]), float(t["mae_bps"]), int(t["trade_id"])
    return ({
        "arm": t_arm, "tier": tier, "symbol": t["symbol"], "side": t["side"], "entry_ts": ets, "close_ts": cts,
        "entry_pulse": _pulse_at(ets, p_ts, p_seq), "close_pulse": _pulse_at(cts, p_ts, p_seq), "hold_secs": int(t["hold_ns"]) / 1e9,
        "close_reason": t["exit_reason"], "prune_rule": t.get("prune_rule", "None"), "breakeven_decay": t.get("prune_rule") == "BreakevenDecay",
        "net_e8": net_e8, "gross_e8": gross_e8, "fees_e8": fees_e8, "fee_in_e8": fin, "fee_out_e8": fout, "funding_e8": fund,
        "notional_e8": not_e8, "mae_bps": mae, "max_adverse_bps": mae, "pos_key": f"{t_arm}|{tier}|{tid}", "trade_id": tid,
        "clip_usd": not_e8 / float(E8), "is_stub_fill": bool(t["is_stub_fill"]),
        **{k: int(t[k]) for k in _T_INT}, **{k: float(t[k]) for k in _T_FLT}, **{k: t.get(k) for k in _T_OPT},
    }, drift)


def load_vault(vault_dir: Path | str, lightweight: bool = False) -> dict:
    """Stream-load a VORTEX-ALFA-4 vault_v4_168h directory with exact i128 E8 checks."""
    vdir, corrupt_box = Path(vault_dir), [0]
    disk_bytes_total, disk_by_kind, file_count = _scan_disk(vdir)
    with (vdir / "latest_state.json").open("rb") as f:
        ls = json.loads(f.read())
    max_drift, ls_snaps = int(ls.get("global_max_abs_drift_e8", 0)), {(_NORM_ARM[s["arm"]], s["tier"]): s for s in ls["snapshots"]}
    open_by_at, open_by_sym = _parse_open_positions(ls["open_positions"])
    meta, mcov, p_ts, p_seq = _load_market_1m(vdir / "market_1m.jsonl", lightweight, corrupt_box, open_by_sym)
    meta["run_id"] = str(ls["run_id"])
    for ops in open_by_at.values():
        for op in ops:
            op["entry_pulse"] = _pulse_at(op["entry_ts"], p_ts, p_seq)

    trades, t_net, t_cnt, liqs_at, prune_tr = [], {}, {}, {}, {}
    t_fund_ats, fs_at, fs_ats, prune_ev, cf_cnt, reg_last, snap_last, shrunk_tids = {}, {}, {}, {}, {}, {}, {}, {}
    m3_hourly: dict[str, list[tuple[int, int, int]]] = {"M3_Ref": [], "M3_CycleV1": [], "M3_CycleV2": []}
    m3_hourly_tier = {a: {t: [] for t in TIERS_ORDER} for a in m3_hourly}
    cycle_flushes, be_decays, near_liq, iso_liq, feeder_raw, ev_counts, future_dropped = [], [], [], [], [], {}, 0

    for arm in ARMS_ORDER:
        adir = vdir / arm
        for raw_t in _iter_jsonl(adir / "trades.jsonl", corrupt_box):
            tr, td_drift = _norm_trade(raw_t, p_ts, p_seq)
            max_drift = max(max_drift, td_drift)
            k, ks = (tr["arm"], tr["tier"]), (tr["arm"], tr["tier"], tr["symbol"])
            t_net[k], t_cnt[k], t_fund_ats[ks] = t_net.get(k, 0) + tr["net_e8"], t_cnt.get(k, 0) + 1, t_fund_ats.get(ks, 0) + tr["funding_e8"]
            liqs_at[k] = liqs_at.get(k, 0) + int(tr["close_reason"] == "IsolatedLiquidation")
            prune_tr[k] = prune_tr.get(k, 0) + int(tr["close_reason"].startswith("Prune"))
            trades.append(tr)

        for r in _iter_jsonl(adir / "regime_1m.jsonl", corrupt_box):
            r_arm, pseq, rts, eq_sum = _NORM_ARM[r["arm"]], int(r["pulse_seq"]), int(r["ts_ns"]), 0
            for td in r["tiers"]:
                tier, eq_e8 = td["tier"], int(td["equity_mtm_e8"])
                eq_sum += eq_e8
                max_drift = max(max_drift, int(td.get("max_abs_drift_e8", 0)), abs(eq_e8 - (int(td["wallet_e8"]) + int(td["vault_locked_e8"]) + int(td["upnl_e8"]))))
                reg_last[(r_arm, tier)] = td
                if not lightweight and r_arm in m3_hourly and pseq % 60 == 0:
                    m3_hourly_tier[r_arm][tier].append((pseq, rts, eq_e8))
            if not lightweight and r_arm in m3_hourly and pseq % 60 == 0:
                m3_hourly[r_arm].append((pseq, rts, eq_sum))

        prev_q, last_osr = {}, None
        for osr in _iter_jsonl(adir / "open_snap_15m.jsonl", corrupt_box):
            last_osr = osr
            for p in osr["positions"]:
                pk, q = (p["tier"], int(p["trade_id"])), int(p["qty_e8"])
                if pk in prev_q and q < prev_q[pk]:
                    shrunk_tids.setdefault((arm, p["tier"]), set()).add(int(p["trade_id"]))
                prev_q[pk] = q
        if last_osr is not None:
            for p in last_osr["positions"]:
                snap_last.setdefault((arm, p["tier"]), []).append(p)

        for ev in _iter_jsonl(adir / "events.jsonl", corrupt_box):
            et, e_arm, ts_ns = ev["event_type"], _NORM_ARM[ev["arm"]], int(ev["ts_ns"])
            ev_counts[et] = ev_counts.get(et, 0) + 1
            if et == "feeder_status" and arm == "M1_Ref":
                feeder_raw.append((ts_ns, ev["status"], str(ev.get("detail", ""))))
            elif et == "funding_settlement":
                fc = int(ev["funding_cost_e8"])
                fs_at[(e_arm, ev["tier"])] = fs_at.get((e_arm, ev["tier"]), 0) + fc
                fs_ats[(e_arm, ev["tier"], ev["symbol"])] = fs_ats.get((e_arm, ev["tier"], ev["symbol"]), 0) + fc
            elif et == "prune_action":
                prune_ev[(e_arm, ev["tier"])] = prune_ev.get((e_arm, ev["tier"]), 0) + 1
                if ev.get("rule") == "BreakevenDecay":
                    be_decays.append({**{k: ev[k] for k in ("tier", "symbol", "side", "action", "rule")}, "arm": e_arm,
                                      "ts": ts_ns, "pulse": _pulse_at(ts_ns, p_ts, p_seq), "cost_e8": int(ev["cost_e8"]),
                                      **{k: float(ev[k]) for k in ("mae_bps", "dist_liq_pct", "age_secs", "fill_ratio")}})
            elif et == "cycle_flush":
                max_drift = max(max_drift, abs(int(ev.get("drift_e8", 0))))
                cf_cnt[(e_arm, ev["tier"])] = cf_cnt.get((e_arm, ev["tier"]), 0) + 1
                cycle_flushes.append({"arm": e_arm, "tier": ev["tier"], "ts": ts_ns, "pulse": _pulse_at(ts_ns, p_ts, p_seq),
                                      "drift_e8": int(ev.get("drift_e8", 0)), **{dst: fn(ev[src]) for dst, src, fn in _CF_MAP}})
            elif et == "flight_blackbox_60s":
                trig_s = ts_ns // 1_000_000_000
                smps = [s for s in ev["samples"] if int(s["sec_epoch"]) <= trig_s]
                future_dropped += len(ev["samples"]) - len(smps)
                (near_liq if ev["trigger"] == "near_liq_10pct" else iso_liq).append({
                    **{k: ev[k] for k in ("tier", "symbol", "side", "trigger")}, "arm": e_arm, "ts": ts_ns,
                    "pulse": _pulse_at(ts_ns, p_ts, p_seq), "entry_px_e8": int(ev["entry_px_e8"]), "mark_px_e8": int(ev["mark_px_e8"]),
                    "dist_liq_pct": float(ev["dist_liq_pct"]), "mae_bps": float(ev["mae_bps"]), "samples": smps})

    portfolios, portfolios_ok = {}, 0
    for arm in ARMS_ORDER:
        for tier in TIERS_ORDER:
            k = (arm, tier)
            s, rl = ls_snaps.get(k), reg_last.get(k)
            if s is None or rl is None:
                continue
            w0, real_e8, upnl_e8 = TIER_W0_E8[tier], int(s["realized_net_e8"]), int(s["unrealized_pnl_e8"])
            eq_e8, wal_e8, vlock_e8 = int(s["equity_mtm_e8"]), int(s["wallet_e8"]), int(rl["vault_locked_e8"])
            ops, closed_net = open_by_at.get(k, []), t_net.get(k, 0)
            open_accrued = real_e8 - closed_net
            d_at = max(
                int(s.get("max_abs_drift_e8", 0)), abs(eq_e8 - (w0 + real_e8 + upnl_e8)), abs(eq_e8 - (wal_e8 + vlock_e8 + upnl_e8)),
                abs((wal_e8 + vlock_e8) - (w0 + real_e8)), abs(upnl_e8 - sum(o["upnl_e8"] for o in ops)),
                abs(int(s["funding_e8"]) - fs_at.get(k, 0)), abs(int(s["trades_closed"]) - t_cnt.get(k, 0)),
                abs(int(s["liquidations_count"]) - liqs_at.get(k, 0)), abs(open_accrued) if not ops else 0)
            max_drift, portfolios_ok = max(max_drift, d_at), portfolios_ok + int(d_at == 0)
            ofund = {sym: fs_ats[(arm, tier, sym)] - t_fund_ats.get((arm, tier, sym), 0) for (a2, t2, sym) in fs_ats if a2 == arm and t2 == tier}
            _alloc_open_realized(ops, open_accrued, snap_last.get(k, []), ofund, shrunk_tids.get(k, set()))
            cf_s = s.get("cycle_flush") or {}
            debt_rem, debt_paid = int(cf_s.get("liq_debt_e8", 0)), int(cf_s.get("debt_paid_e8", 0))
            portfolios[k] = {
                "w0_e8": w0, "realized_e8": real_e8, "upnl_e8": upnl_e8, "equity_mtm_e8": eq_e8, "delta_equity_mtm_e8": eq_e8 - w0,
                "vault_locked_e8": vlock_e8, "wallet_e8": wal_e8, "vault_pending_e8": int(rl.get("vault_pending_e8", 0)),
                "sinking_fund_e8": int(rl.get("sinking_fund_e8", 0)), "fees_e8": int(s["fees_e8"]), "funding_e8": int(s["funding_e8"]),
                "liq_debt_e8": debt_rem, "liq_debt_paid_e8": debt_paid, "liq_debt_accum_e8": debt_rem + debt_paid,
                "cycle_flushes": cf_cnt.get(k, 0), "cycle_index": int(cf_s.get("cycles_completed", 0)),
                "l_red_e8": int(cf_s.get("red_close_cost_e8", 0)), "g_c_e8": int(cf_s.get("cycle_op_gain_e8", 0)),
                "trades_count": t_cnt.get(k, 0), "liqs_count": liqs_at.get(k, 0), "prune_count": prune_ev.get(k, 0),
                "prune_trades_count": prune_tr.get(k, 0), "closed_trades_net_e8": closed_net,
                "open_accrued_realized_e8": open_accrued, "open_positions": ops}

    meta.update({"disk_bytes_total": disk_bytes_total, "disk_by_kind": disk_by_kind, "file_count": file_count})
    all_ok = (portfolios_ok == 44 and max_drift == 0 and mcov["pulse_gaps"] == 0 and corrupt_box[0] == 0
              and mcov["mid_e8_cov_pct"] == 100.0 and mcov["echo_zero"] == 0 and future_dropped == 0)
    integrity = {"portfolios_ok": portfolios_ok, "max_abs_drift_e8": max_drift, "pulse_gaps": mcov["pulse_gaps"],
                 "corrupt_jsonl_lines": corrupt_box[0], "mid_e8_cov_pct": mcov["mid_e8_cov_pct"],
                 "echo_zero": mcov["echo_zero"], "future_samples_dropped_total": future_dropped, "all_checks_pass": all_ok}
    return {
        "meta": meta, "integrity": integrity, "market_coverage": mcov, "feeder_status": _parse_feeder(feeder_raw),
        "portfolios": portfolios, "trades": trades,
        "events": {"cycle_flushes": cycle_flushes, "breakeven_decays": be_decays, "drawdown_ladders": [],
                   "flight_blackbox": {"near_liq_10pct": near_liq, "isolated_liquidation": iso_liq, "future_samples_dropped": future_dropped},
                   "event_counts_by_type": ev_counts},
        "m3_hourly_equity": m3_hourly if not lightweight else {}, "m3_hourly_equity_by_tier": m3_hourly_tier if not lightweight else {}}
