"""Forensic JSONL extractor & market_1m counterfactual engine for VORTEX-ALFA-4.4."""

from __future__ import annotations

import bisect
from collections import defaultdict
import json
import math
from pathlib import Path
from typing import Any

from . import (
    ARM_FAMILY, ARM_VAULT_DIR, BE_MIN_AGE_NS, BE_MIN_MAE_BPS, BE_TP_BPS, E8,
    LEVERAGE_X, LIQ_ADVERSE_BPS, MANUAL_ARMS, REF_ARMS, TARGET_ARMS,
    TIER_W0_E8, TIERS, V2_ARMS, leg_fee_e8, notional_e8, usd_e8,
)

_HOUR_NS = 3_600_000_000_000
_DEFAULT_SETTLE_HOURS: set[int] = {0, 8, 16}
_EXCL_MANUAL_REASONS: frozenset[str] = frozenset({"CycleTargetFlush", "ManualCycleFlush"})


def _ffloat(val: Any, default: float = 0.0) -> float:
    try:
        out = float(val)
    except (TypeError, ValueError):
        return default
    return out if math.isfinite(out) else default


def read_jsonl_safe(path: Path) -> tuple[list[dict[str, Any]], int, int]:
    """Stream UTF-8 JSONL; tolerate truncated last line, count mid-file corruption."""
    records: list[dict[str, Any]] = []
    truncated_tail = corrupt_mid = 0
    pending_bad = False
    with path.open("r", encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()
            if not line:
                continue
            if pending_bad:
                corrupt_mid += 1
                pending_bad = False
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                pending_bad = True
                continue
            if isinstance(obj, dict):
                records.append(obj)
            else:
                pending_bad = True
    return records, truncated_tail + int(pending_bad), corrupt_mid


def funding_tp_shift_e8(accrued_funding_cost_e8: int, qty_e8: int) -> int:
    """Exact Rust match (ablation_hooks.rs:30-35) for funding-indexed TP shift."""
    return 0 if (accrued_funding_cost_e8 <= 0 or qty_e8 <= 0) else (accrued_funding_cost_e8 * E8 + qty_e8 - 1) // qty_e8


def compute_manual_v15_parity(vault_dir: Path, latest_state: dict[str, Any]) -> dict[str, Any]:
    """Verify exact 1:1 parity against Rust apply_manual_reserve_win across 12 Manual tiers."""
    vdir = Path(vault_dir)
    snaps = {(s["arm"], s["tier"]): s for s in latest_state.get("snapshots", [])}
    by_port: dict[str, dict[str, Any]] = {}
    max_abs_diff = trunc_tot = corrupt_tot = 0
    all_exact = True
    for arm in MANUAL_ARMS:
        adir = vdir / ARM_VAULT_DIR[arm]
        trades, tt_t, cm_t = read_jsonl_safe(adir / "trades.jsonl")
        events, tt_e, cm_e = read_jsonl_safe(adir / "events.jsonl")
        trunc_tot, corrupt_tot = trunc_tot + tt_t + tt_e, corrupt_tot + cm_t + cm_e
        reimb: dict[str, int] = defaultdict(int)
        for ev in events:
            if ev.get("event_type") == "manual_command_ack":
                reimb[str(ev.get("tier") or "")] += int(ev.get("reserve_reimbursed_e8") or 0)
        by_tier: dict[str, list[tuple[int, int, dict[str, Any]]]] = defaultdict(list)
        for idx, tr in enumerate(trades):
            by_tier[str(tr.get("tier") or "")].append((int(tr.get("close_ts_ns") or 0), idx, tr))
        for tier in TIERS:
            wc = dep_tot = dep_cnt = 0
            for _, _, tr in sorted(by_tier.get(tier, ()), key=lambda x: (x[0], x[1])):
                net = int(tr["net_e8"])
                if net > 0 and str(tr.get("exit_reason") or "") not in _EXCL_MANUAL_REASONS:
                    wc += 1
                    if wc % 5 == 0:
                        dep_tot, dep_cnt = dep_tot + net, dep_cnt + 1
            rb = reimb.get(tier, 0)
            sim_r, sim_m5 = dep_tot - rb, wc % 5
            sn = snaps.get((arm, tier), {})
            rr, rm5 = int(sn.get("manual_reserve_e8") or 0), int(sn.get("manual_win_mod5") or 0)
            diff = sim_r - rr
            max_abs_diff = max(max_abs_diff, abs(diff))
            all_exact = all_exact and (diff == 0) and (sim_m5 == rm5)
            by_port[f"{arm}|{tier}"] = {
                "arm": arm, "tier": tier, "rust_reserve_e8": rr, "sim_reserve_e8": sim_r,
                "diff_e8": diff, "rust_win_mod5": rm5, "sim_win_mod5": sim_m5,
                "reimbursed_e8": rb, "deposits_cnt": dep_cnt,
            }
    return {
        "all_12_exact_zero_diff": all_exact and len(by_port) == len(MANUAL_ARMS) * len(TIERS),
        "max_abs_diff_e8": max_abs_diff, "truncated_tail": trunc_tot,
        "corrupt_mid": corrupt_tot, "by_portfolio": by_port,
    }


def simulate_reverted_leg_forward(
    trade: dict[str, Any], category: str, bars: list[dict[str, Any]],
    orig_close_pseq_idx: int, settle_hours_utc: set[int],
) -> dict[str, Any]:
    """Simulate exact [COUNTERFACTUAL_E8] forward path in market_1m for a reverted leg."""
    arm, tier = str(trade.get("arm") or ""), str(trade.get("tier") or "")
    epx, qty = int(trade["entry_px_e8"]), int(trade["qty_e8"])
    sign = 1 if trade["side"] == "Long" else -1
    entry_ts_ns = int(trade.get("first_fill_ts_ns") or trade.get("order_sent_ts_ns") or 0)
    orig_close_ts_ns = int(trade["close_ts_ns"])
    orig_gross, orig_fee_in, orig_fee_out = int(trade["gross_e8"]), int(trade["fee_in_e8"]), int(trade["fee_out_e8"])
    orig_fund, orig_net, orig_close_cf_e8 = int(trade["funding_e8"]), int(trade["net_e8"]), orig_gross - orig_fee_out
    margin_e8 = notional_e8(epx, qty) // LEVERAGE_X
    orig_tp_bps, orig_mae_bps = max(1.0, _ffloat(trade.get("tp_target_bps"), 10.0)), max(0.0, _ffloat(trade.get("mae_bps"), 0.0))
    max_mae_bps, cum_fund, incr_fund = orig_mae_bps, orig_fund, 0
    incr_fund_events: list[tuple[int, int, int]] = []
    upnl_by_idx: dict[int, int] = {}
    liq_px = int(round(epx * (1.0 + sign * LIQ_ADVERSE_BPS / 10_000.0)))
    prev_h = orig_close_ts_ns // _HOUR_NS
    outcome, cf_close_ts_ns, cf_close_pseq_idx = "OPEN_AT_EOF", None, None
    cf_exit_px_e8, cf_gross, cf_fee_out, cf_close_cf_e8, cf_net, cf_eof_upnl_e8 = epx, 0, 0, 0, 0, 0
    start_idx = max(0, min(orig_close_pseq_idx, len(bars) - 1)) if bars else 0

    for i in range(start_idx, len(bars)):
        bar = bars[i]
        bts = int(bar["ts_ns"])
        if i > start_idx or bts > orig_close_ts_ns:
            h_slot = bts // _HOUR_NS
            if h_slot > prev_h:
                for hs in range(prev_h + 1, h_slot + 1):
                    if (hs % 24) in settle_hours_utc:
                        mpx = int(bar.get("close_mark_e8") or bar.get("close_mid_e8") or epx)
                        cost = int(round(sign * notional_e8(mpx, qty) * (int(bar.get("funding_rate_e8") or 0) / E8)))
                        cum_fund, incr_fund = cum_fund + cost, incr_fund + cost
                        incr_fund_events.append((i, bts, cost))
                prev_h = h_slot
            adv_px = int(bar["low_mid_e8"]) if sign > 0 else int(bar["high_mid_e8"])
            fav_px = int(bar["high_mid_e8"]) if sign > 0 else int(bar["low_mid_e8"])
            if adv_px > 0 and epx > 0:
                max_mae_bps = max(max_mae_bps, -sign * (adv_px - epx) / epx * 10_000.0)
            if (sign > 0 and 0 < adv_px <= liq_px) or (sign < 0 and adv_px >= liq_px):
                outcome, cf_exit_px_e8 = "HIT_LIQ", liq_px
                cf_fee_out = min(leg_fee_e8(notional_e8(liq_px, qty), True), margin_e8)
                cf_gross, cf_close_cf_e8 = cf_fee_out - margin_e8, -margin_e8
                cf_net, cf_close_ts_ns, cf_close_pseq_idx = cf_gross - orig_fee_in - cf_fee_out - cum_fund, bts, i
                break
            be_act = (bts - entry_ts_ns > BE_MIN_AGE_NS) and (max_mae_bps > BE_MIN_MAE_BPS)
            eff_tp = min(orig_tp_bps, BE_TP_BPS) if be_act else orig_tp_bps
            sh = funding_tp_shift_e8(cum_fund, qty)
            raw_tp = int(round(epx * (1.0 + sign * eff_tp / 10_000.0)))
            tp_px = (raw_tp + sh) if sign > 0 else max(1, raw_tp - sh)
            if (sign > 0 and fav_px >= tp_px) or (sign < 0 and 0 < fav_px <= tp_px):
                outcome = "HIT_BE" if (be_act and eff_tp <= BE_TP_BPS + 1e-9) else "HIT_TP"
                cf_exit_px_e8, cf_gross = tp_px, (sign * (tp_px - epx) * qty) // E8
                cf_fee_out = leg_fee_e8(notional_e8(tp_px, qty), False)
                cf_close_cf_e8, cf_close_ts_ns, cf_close_pseq_idx = cf_gross - cf_fee_out, bts, i
                cf_net = cf_gross - orig_fee_in - cf_fee_out - cum_fund
                break
        mid = int(bar.get("close_mid_e8") or epx)
        upnl_by_idx[i] = ((sign * (mid - epx) * qty) // E8) - leg_fee_e8(notional_e8(mid, qty), True)

    if outcome == "OPEN_AT_EOF":
        eof_mid = int(bars[-1].get("close_mid_e8") or epx) if bars else epx
        cf_exit_px_e8, cf_eof_upnl_e8 = eof_mid, (upnl_by_idx.get(len(bars) - 1, 0) if bars else 0)
        cf_gross, cf_fee_out = (sign * (eof_mid - epx) * qty) // E8, leg_fee_e8(notional_e8(eof_mid, qty), True)
        cf_close_cf_e8, cf_net = 0, cf_eof_upnl_e8 - orig_fee_in - cum_fund

    return {
        "category": category, "arm": arm, "tier": tier, "family": ARM_FAMILY.get(arm, ""),
        "trade_id": int(trade.get("trade_id") or 0), "symbol": str(trade.get("symbol") or ""),
        "side": str(trade.get("side") or ""), "entry_ts_ns": entry_ts_ns,
        "orig_close_ts_ns": orig_close_ts_ns, "orig_close_pseq_idx": start_idx,
        "qty_e8": qty, "entry_px_e8": epx, "orig_exit_px_e8": int(trade.get("exit_px_e8") or 0),
        "tp_target_bps": round(orig_tp_bps, 4), "orig_mae_bps": round(orig_mae_bps, 4),
        "orig_gross_e8": orig_gross, "orig_fee_in_e8": orig_fee_in, "orig_fee_out_e8": orig_fee_out,
        "orig_funding_e8": orig_fund, "orig_net_e8": orig_net, "orig_close_cf_e8": orig_close_cf_e8,
        "outcome": outcome, "cf_close_ts_ns": cf_close_ts_ns, "cf_close_pseq_idx": cf_close_pseq_idx,
        "cf_exit_px_e8": cf_exit_px_e8, "cf_gross_e8": cf_gross, "cf_fee_out_e8": cf_fee_out,
        "cf_incr_funding_e8": incr_fund, "cf_total_funding_e8": cum_fund,
        "cf_close_cf_e8": cf_close_cf_e8, "cf_net_e8": cf_net, "cf_eof_upnl_e8": cf_eof_upnl_e8,
        "delta_vs_actual_e8": cf_net - orig_net, "incr_fund_events": incr_fund_events, "_upnl_by_idx": upnl_by_idx,
    }


def _summarize_autopsy(legs: list[dict[str, Any]]) -> dict[str, Any]:
    def _grp(key: str) -> dict[str, dict[str, Any]]:
        bkt: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for lg in legs:
            bkt[str(lg[key])].append(lg)
        out: dict[str, dict[str, Any]] = {}
        for k, rs in sorted(bkt.items()):
            on_k, cn_k, dl_k = sum(r["orig_net_e8"] for r in rs), sum(r["cf_net_e8"] for r in rs), sum(r["delta_vs_actual_e8"] for r in rs)
            out[k] = {"count": len(rs), "orig_net_e8": on_k, "orig_net_usd": usd_e8(on_k), "cf_net_e8": cn_k, "cf_net_usd": usd_e8(cn_k), "delta_vs_actual_e8": dl_k, "delta_vs_actual_usd": usd_e8(dl_k)}
        return out

    on, cn, dl = sum(x["orig_net_e8"] for x in legs), sum(x["cf_net_e8"] for x in legs), sum(x["delta_vs_actual_e8"] for x in legs)
    fee, fnd = sum(x["orig_fee_out_e8"] for x in legs), sum(x["cf_incr_funding_e8"] for x in legs)
    clean_legs = [
        {**{k: v for k, v in lg.items() if k not in ("_upnl_by_idx", "incr_fund_events")},
         "orig_net_usd": usd_e8(lg["orig_net_e8"]), "cf_net_usd": usd_e8(lg["cf_net_e8"]),
         "delta_vs_actual_usd": usd_e8(lg["delta_vs_actual_e8"]),
         "orig_taker_fee_usd": usd_e8(lg["orig_fee_out_e8"]), "incr_funding_usd": usd_e8(lg["cf_incr_funding_e8"])}
        for lg in legs
    ]
    return {
        "epistemic_tag": "[COUNTERFACTUAL_E8]",
        "summary": {
            "count": len(legs), "hit_tp": sum(1 for x in legs if x["outcome"] == "HIT_TP"),
            "hit_be": sum(1 for x in legs if x["outcome"] == "HIT_BE"),
            "hit_liq": sum(1 for x in legs if x["outcome"] == "HIT_LIQ"),
            "open_eof": sum(1 for x in legs if x["outcome"] == "OPEN_AT_EOF"),
            "orig_net_e8": on, "orig_net_usd": usd_e8(on), "cf_net_e8": cn, "cf_net_usd": usd_e8(cn),
            "delta_vs_actual_e8": dl, "delta_vs_actual_usd": usd_e8(dl),
            "orig_taker_fee_e8": fee, "orig_taker_fee_usd": usd_e8(fee),
            "incr_funding_e8": fnd, "incr_funding_usd": usd_e8(fnd),
            "by_arm": _grp("arm"), "by_symbol": _grp("symbol"),
        },
        "legs": clean_legs,
    }


def load_vault_forensics(vault_dir: Path) -> dict[str, Any]:
    """Load vault snapshot, assert zero drift/corruption, run manual parity & leg counterfactuals."""
    vdir = Path(vault_dir)
    latest_state = json.loads((vdir / "latest_state.json").read_text(encoding="utf-8"))
    m_rows, m_tt, m_cm = read_jsonl_safe(vdir / "market_1m.jsonl")
    pulse_seqs, pulse_ts_ns = [int(r["pulse_seq"]) for r in m_rows], [int(r["ts_ns"]) for r in m_rows]
    bars_by_sym: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row, ps, ts in zip(m_rows, pulse_seqs, pulse_ts_ns):
        for s in row.get("symbols", ()):
            bars_by_sym[str(s["symbol"])].append({
                "pulse_seq": ps, "ts_ns": ts, "open_mid_e8": int(s["open_mid_e8"]),
                "high_mid_e8": int(s["high_mid_e8"]), "low_mid_e8": int(s["low_mid_e8"]),
                "close_mid_e8": int(s["close_mid_e8"]), "close_mark_e8": int(s["close_mark_e8"]),
                "funding_rate_e8": int(s["funding_rate_e8"]),
            })
    n_p, pseq_to_idx = len(pulse_seqs), {ps: idx for idx, ps in enumerate(pulse_seqs)}
    file_audit: dict[str, dict[str, int]] = {"market_1m.jsonl": {"records": n_p, "truncated_tail": m_tt, "corrupt_mid": m_cm}}
    manual_parity = compute_manual_v15_parity(vdir, latest_state)
    trunc_tot, corrupt_tot = m_tt + int(manual_parity["truncated_tail"]), m_cm + int(manual_parity["corrupt_mid"])
    max_drift = abs(int(latest_state.get("global_max_abs_drift_e8") or 0))
    snaps = {(s["arm"], s["tier"]): s for s in latest_state.get("snapshots", [])}
    open_by_at: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for op in latest_state.get("open_positions", []):
        open_by_at[(str(op["arm"]), str(op["tier"]))].append(op)

    settle_hours: dict[str, set[int]] = defaultdict(set)
    portfolios: dict[tuple[str, str], dict[str, Any]] = {}
    zero_cycle_v2: list[str] = []
    for arm in TARGET_ARMS:
        dname = ARM_VAULT_DIR[arm]
        adir = vdir / dname
        events, tt_e, cm_e = read_jsonl_safe(adir / "events.jsonl")
        trades, tt_t, cm_t = read_jsonl_safe(adir / "trades.jsonl")
        regimes, tt_r, cm_r = read_jsonl_safe(adir / "regime_1m.jsonl")
        for fn, recs, tt, cm in (("events.jsonl", events, tt_e, cm_e), ("trades.jsonl", trades, tt_t, cm_t), ("regime_1m.jsonl", regimes, tt_r, cm_r)):
            file_audit[f"{dname}/{fn}"] = {"records": len(recs), "truncated_tail": tt, "corrupt_mid": cm}
            trunc_tot, corrupt_tot = trunc_tot + tt, corrupt_tot + cm
        prune_map: dict[tuple[str, int], str] = {}
        for ev in events:
            et = ev.get("event_type")
            if et == "funding_settlement":
                settle_hours[str(ev["symbol"])].add((int(ev["ts_ns"]) // _HOUR_NS) % 24)
            elif et == "prune_action" and ev.get("action") in ("emergency_taker_close", "chronic_taker_close"):
                prune_map[(str(ev["tier"]), int(ev["trade_id"]))] = str(ev["action"])
        tr_by_t: dict[str, list[tuple[int, int, dict[str, Any]]]] = defaultdict(list)
        for idx, tr in enumerate(trades):
            max_drift, tier = max(max_drift, abs(int(tr.get("drift_e8") or 0))), str(tr["tier"])
            if arm in REF_ARMS and tr.get("exit_reason") == "PruneEmergency":
                act = prune_map.get((tier, int(tr["trade_id"])))
                if act is None:
                    raise ValueError(f"Unmatched PruneEmergency trade: {arm}|{tier}#{tr['trade_id']}")
                tr["prune_class"] = "L2A" if act == "emergency_taker_close" else "L2B"
            tr_by_t[tier].append((int(tr.get("close_ts_ns") or 0), idx, tr))
        pulses_t: dict[str, list[tuple[int, int, int, int, int] | None]] = {t: [None] * n_p for t in TIERS}
        for row in regimes:
            pidx = pseq_to_idx.get(int(row["pulse_seq"]))
            if pidx is None:
                continue
            ps, ts = pulse_seqs[pidx], pulse_ts_ns[pidx]
            for td in row.get("tiers", ()):
                t = str(td["tier"])
                max_drift = max(max_drift, abs(int(td.get("max_abs_drift_e8") or 0)))
                if t in pulses_t:
                    pulses_t[t][pidx] = (ps, ts, int(td["wallet_e8"]), int(td["vault_locked_e8"]), int(td["upnl_e8"]))
        for tier in TIERS:
            w0, filled = TIER_W0_E8[tier], []
            for i in range(n_p):
                cur = pulses_t[tier][i]
                filled.append(cur if cur is not None else ((pulse_seqs[i], pulse_ts_ns[i], filled[-1][2], filled[-1][3], filled[-1][4]) if i > 0 else (pulse_seqs[0], pulse_ts_ns[0], w0, 0, 0)))
            snap = snaps.get((arm, tier), {})
            max_drift = max(max_drift, abs(int(snap.get("max_abs_drift_e8") or 0)))
            ordered_trs = [x[2] for x in sorted(tr_by_t.get(tier, ()), key=lambda x: (x[0], x[1]))]
            is_zc = (arm in V2_ARMS) and not any(t.get("exit_reason") == "CycleFlushV2" for t in ordered_trs)
            if is_zc:
                zero_cycle_v2.append(f"{arm}|{tier}")
            portfolios[(arm, tier)] = {
                "arm": arm, "tier": tier, "family": ARM_FAMILY[arm], "w0_e8": w0, "zero_cycle_v2": is_zc,
                "latest_snapshot": snap, "open_positions": open_by_at.get((arm, tier), []),
                "trades": ordered_trs, "regime_pulses": filled,
            }

    if corrupt_tot != 0 or max_drift != 0:
        raise ValueError(f"Vault integrity failure: corrupt_mid={corrupt_tot}, max_abs_drift_e8={max_drift}")

    reverted_legs: dict[str, list[dict[str, Any]]] = {"cycle_v2": [], "ref_l2b": [], "ref_l2a": []}
    for (arm, _tier), pdata in portfolios.items():
        for tr in pdata["trades"]:
            er = tr.get("exit_reason")
            cat = "cycle_v2" if (arm in V2_ARMS and er == "CycleFlushV2") else (("ref_l2a" if tr.get("prune_class") == "L2A" else "ref_l2b") if (arm in REF_ARMS and er == "PruneEmergency") else None)
            if cat is None:
                continue
            sym = str(tr["symbol"])
            idx0 = min(bisect.bisect_left(pulse_ts_ns, int(tr["close_ts_ns"])), n_p - 1) if n_p else 0
            reverted_legs[cat].append(simulate_reverted_leg_forward(tr, cat, bars_by_sym.get(sym, []), idx0, settle_hours.get(sym) or _DEFAULT_SETTLE_HOURS))

    first_ts, last_ts = (pulse_ts_ns[0] if n_p else 0), (pulse_ts_ns[-1] if n_p else int(latest_state.get("ts_ns") or 0))
    wall_h = round((last_ts - first_ts) / _HOUR_NS, 4) if n_p >= 2 and last_ts > first_ts else 0.0
    up_secs = _ffloat(latest_state.get("uptime_secs"), 0.0)
    meta = {
        "vault_dir": str(vdir), "run_id": str(latest_state.get("run_id") or ""),
        "engine_version": str(latest_state.get("engine_version") or ""),
        "pulse_seq": int(latest_state.get("pulse_seq") or (pulse_seqs[-1] if n_p else 0)),
        "first_ts_ns": first_ts, "last_ts_ns": last_ts,
        "uptime_h": round(up_secs / 3600.0, 4) if up_secs > 0.0 else wall_h, "wall_uptime_h": wall_h,
        "pulses_count": n_p, "global_max_abs_drift_e8": max_drift,
        "truncated_tail_lines": trunc_tot, "corrupt_mid_lines": corrupt_tot, "file_audit": file_audit,
        "funding_settle_hours_by_sym": {s: sorted(h) for s, h in sorted(settle_hours.items())},
    }
    return {
        "meta": meta, "pulse_seqs": pulse_seqs, "pulse_ts_ns": pulse_ts_ns,
        "market_bars_by_sym": dict(bars_by_sym), "manual_v15_parity_1to1": manual_parity,
        "zero_cycle_v2_portfolios": zero_cycle_v2, "portfolios": portfolios, "reverted_legs": reverted_legs,
        "counterfactual_autopsy": {k: _summarize_autopsy(reverted_legs[k]) for k in ("cycle_v2", "ref_l2b", "ref_l2a")},
    }
