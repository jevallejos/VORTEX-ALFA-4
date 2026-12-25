"""Streaming forensic V4.3.1/4.3.1b vault loader with truncated-tail tolerance."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Iterator

from . import ARM_DIR_TO_ID, ARM_FAMILY, V43J_BASELINE_168H_MIB, V43J_BASELINE_MIB_PER_H

KEEP_EVENT_TYPES: frozenset[str] = frozenset({
    "cycle_flush", "flight_blackbox_60s", "liquidation", "prune_action",
    "funding_settlement", "manual_command_ack", "shield_veto_signal",
    "post_tp_first_hit_60s", "post_abort_15s",
})
KNOWN_CATS: tuple[str, ...] = (
    "regime_1m.jsonl", "events.jsonl", "market_1m.jsonl",
    "trades.jsonl", "open_snap_15m.jsonl", "latest_state.json",
)


def safe_int(val: Any, default: int = 0) -> int:
    """Convert value to int safely without raising."""
    if val is None or isinstance(val, bool):
        return default
    try:
        return int(val)
    except (TypeError, ValueError):
        return default


def safe_float(val: Any, default: float = 0.0) -> float:
    """Convert value to finite float or default."""
    if val is None or isinstance(val, bool):
        return default
    try:
        out = float(val)
    except (TypeError, ValueError):
        return default
    return out if math.isfinite(out) else default


def opt_float(val: Any) -> float | None:
    """Convert value to finite float or None."""
    if val is None or isinstance(val, bool):
        return None
    try:
        out = float(val)
    except (TypeError, ValueError):
        return None
    return out if math.isfinite(out) else None


def stream_jsonl_forensic(path: Path, stats: dict[str, int]) -> Iterator[tuple[dict[str, Any], int]]:
    """Yield (parsed_dict, raw_line_bytes) while tracking truncated tail vs corrupt mid lines."""
    stats["rows"] = stats["trunc_tail"] = stats["mid_bad"] = 0
    if not path.is_file():
        return
    bad_idxs: list[int] = []
    n_lines = 0
    with path.open("rb") as fh:
        for raw in fh:
            stripped = raw.strip()
            if not stripped:
                continue
            n_lines += 1
            try:
                obj = json.loads(stripped)
            except (json.JSONDecodeError, UnicodeDecodeError):
                bad_idxs.append(n_lines)
                continue
            if isinstance(obj, dict):
                stats["rows"] += 1
                yield obj, len(raw)
            else:
                bad_idxs.append(n_lines)
    trunc = sum(1 for i in bad_idxs if i == n_lines)
    stats["trunc_tail"] = trunc
    stats["mid_bad"] = len(bad_idxs) - trunc


def _load_market_1m(path: Path) -> tuple[dict[str, Any], dict[str, int]]:
    """Stream market_1m.jsonl into compact per-symbol time-ordered bar arrays."""
    st: dict[str, int] = {}
    pulses: list[dict[str, Any]] = []
    by_sym: dict[str, list[dict[str, Any]]] = {}
    oi_cov: dict[str, list[int]] = {}
    l5_pos = total_sym_rows = first_ts = last_ts = 0
    for rec, _ in stream_jsonl_forensic(path, st):
        ts_ns = safe_int(rec.get("ts_ns"))
        if first_ts == 0 and ts_ns > 0:
            first_ts = ts_ns
        if ts_ns > last_ts:
            last_ts = ts_ns
        pseq = safe_int(rec.get("pulse_seq"))
        min_idx = ts_ns // 60_000_000_000 if ts_ns > 0 else 0
        pulses.append({"pulse_seq": pseq, "ts_ns": ts_ns, "min_idx": min_idx, "btc_u_bps": safe_float(rec.get("btc_u_bps"))})
        for s in rec.get("symbols") or ():
            sym = str(s.get("symbol") or "")
            if not sym:
                continue
            total_sym_rows += 1
            bl5, al5 = safe_int(s.get("min_bid_l5_e8")), safe_int(s.get("min_ask_l5_e8"))
            if bl5 > 0 and al5 > 0:
                l5_pos += 1
            oi_raw = s.get("close_oi_e8")
            oi_val = safe_int(oi_raw) if oi_raw is not None else None
            c = oi_cov.setdefault(sym, [0, 0])
            c[0] += 1
            if oi_val is not None and oi_val > 0:
                c[1] += 1
            by_sym.setdefault(sym, []).append({
                "pulse_seq": pseq, "ts_ns": ts_ns, "min_idx": min_idx,
                "open_mid_e8": safe_int(s.get("open_mid_e8")),
                "high_mid_e8": safe_int(s.get("high_mid_e8")),
                "low_mid_e8": safe_int(s.get("low_mid_e8")),
                "close_mid_e8": safe_int(s.get("close_mid_e8")),
                "spread_bps": safe_float(s.get("spread_bps")),
                "spread_max_1m_bps": safe_float(s.get("spread_max_1m_bps")),
                "sigma_60s_bps": safe_float(s.get("sigma_60s_bps")),
                "min_bid_l5_e8": bl5, "min_ask_l5_e8": al5, "close_oi_e8": oi_val,
            })
    for bars in by_sym.values():
        bars.sort(key=lambda b: b["ts_ns"])
    pulses.sort(key=lambda p: p["ts_ns"])
    oi_summary = {
        sym: {"rows": v[0], "oi_pos": v[1], "cov_pct": round(100.0 * v[1] / max(v[0], 1), 4)}
        for sym, v in sorted(oi_cov.items())
    }
    return {
        "pulses": pulses,
        "by_symbol": by_sym,
        "stats": {
            "pulses_count": len(pulses), "symbols_count": len(by_sym),
            "total_sym_rows": total_sym_rows, "l5_pos_rows": l5_pos,
            "l5_cov_pct": round(100.0 * l5_pos / max(total_sym_rows, 1), 4),
            "oi_by_symbol": oi_summary, "first_ts_ns": first_ts, "last_ts_ns": last_ts,
        },
    }, st


def _build_disk_audit(vault_dir: Path, cat_rows: dict[str, int], uptime_h: float) -> dict[str, Any]:
    """Compute exact disk footprint by file category and 168h/336h projections vs V4.3-J."""
    cat_bytes: dict[str, int] = {}
    cat_files: dict[str, int] = {}
    for p in sorted(vault_dir.rglob("*")):
        if not p.is_file():
            continue
        cat = p.name if p.name in KNOWN_CATS else "other"
        cat_bytes[cat] = cat_bytes.get(cat, 0) + p.stat().st_size
        cat_files[cat] = cat_files.get(cat, 0) + 1
    eff_h = max(uptime_h, 1e-6)
    by_cat: dict[str, dict[str, Any]] = {}
    tot_b = sum(cat_bytes.values())
    tot_p168 = tot_p336 = 0.0
    for cat in (*KNOWN_CATS, "other"):
        b = cat_bytes.get(cat, 0)
        if b == 0 and cat == "other":
            continue
        mib = b / 1_048_576.0
        fixed = cat == "latest_state.json"
        rate = 0.0 if fixed else mib / eff_h
        p168 = mib if fixed else rate * 168.0
        p336 = mib if fixed else rate * 336.0
        tot_p168 += p168
        tot_p336 += p336
        by_cat[cat] = {
            "files": cat_files.get(cat, 0),
            "rows": cat_rows.get(cat, 1 if fixed else 0),
            "bytes": b, "mib": round(mib, 3),
            "pct_total": round(100.0 * b / max(tot_b, 1), 2),
            "mib_per_h": round(rate, 4),
            "proj_168h_mib": round(p168, 2), "proj_336h_mib": round(p336, 2),
        }
    tot_mib = tot_b / 1_048_576.0
    var_rate = (tot_mib - by_cat.get("latest_state.json", {}).get("mib", 0.0)) / eff_h
    return {
        "uptime_h": round(uptime_h, 4), "total_files": sum(cat_files.values()),
        "total_bytes": tot_b, "total_mib": round(tot_mib, 3), "mib_per_h": round(var_rate, 4),
        "proj_168h_mib": round(tot_p168, 2), "proj_336h_mib": round(tot_p336, 2),
        "v43j_baseline_168h_mib": V43J_BASELINE_168H_MIB,
        "v43j_baseline_mib_per_h": V43J_BASELINE_MIB_PER_H,
        "delta_vs_v43j_168h_mib": round(tot_p168 - V43J_BASELINE_168H_MIB, 2),
        "delta_vs_v43j_pct": round(100.0 * (tot_p168 - V43J_BASELINE_168H_MIB) / V43J_BASELINE_168H_MIB, 2),
        "by_category": by_cat,
    }


def load_vault_dataset(vault_dir: Path) -> dict[str, Any]:
    """Stream V4.3.1/4.3.1b live vault directory into a single frozen analytical dataset."""
    latest = json.loads((vault_dir / "latest_state.json").read_text(encoding="utf-8"))
    uptime_secs = safe_int(latest.get("uptime_secs"))
    uptime_h = uptime_secs / 3600.0
    trunc_map: dict[str, int] = {}
    mid_bad: dict[str, int] = {}
    cat_rows: dict[str, int] = {"latest_state.json": 1}

    def _rec(rel: str, cat: str, st: dict[str, int]) -> None:
        trunc_map[rel] = st.get("trunc_tail", 0)
        if st.get("mid_bad", 0):
            mid_bad[rel] = st["mid_bad"]
        cat_rows[cat] = cat_rows.get(cat, 0) + st.get("rows", 0)

    market_1m, m1_st = _load_market_1m(vault_dir / "market_1m.jsonl")
    _rec("market_1m.jsonl", "market_1m.jsonl", m1_st)

    arm_dirs = sorted(p.name for p in vault_dir.iterdir() if p.is_dir() and p.name in ARM_DIR_TO_ID)
    trades: list[dict[str, Any]] = []
    trades_by_key: dict[tuple[str, str, int], dict[str, Any]] = {}
    dup_trade_keys = regime_drift_nonzero = 0
    events_by_type: dict[str, list[dict[str, Any]]] = {k: [] for k in sorted(KEEP_EVENT_TYPES)}
    markout_keys: list[tuple[str, str, int, str, str, bool]] = []
    ev_counts: dict[str, int] = {}
    ev_bytes: dict[str, int] = {}
    qa_stats = {"total": 0, "tier100": 0, "non_tier100": 0, "zero_cancelled": 0}
    slot_veto_counts: dict[tuple[str, str], int] = {}
    slot_veto_kinds: dict[str, int] = {}
    feeder_stats = {"count": 0, "max_engine_rss_kib": 0, "max_feeder_rss_kib": 0}
    open_snaps: list[tuple[str, str, int, str, str, float, int, int]] = []
    regime_series: dict[tuple[str, str], list[tuple[int, int, int, int, int, int, int, int]]] = {}

    for arm_dir in arm_dirs:
        arm_id = ARM_DIR_TO_ID[arm_dir]
        fam = ARM_FAMILY[arm_id]
        ap = vault_dir / arm_dir

        tr_st: dict[str, int] = {}
        for tr, _ in stream_jsonl_forensic(ap / "trades.jsonl", tr_st):
            rec = dict(tr)
            rec["arm_dir"] = arm_dir
            rec["arm"] = str(tr.get("arm") or arm_id)
            rec["family"] = fam
            rec["has_best_bbo_8h"] = tr.get("best_bbo_after_8h_bps") is not None
            rec["has_be_near_miss"] = safe_int(tr.get("be_near_miss_cnt")) > 0
            trades.append(rec)
            key = (rec["arm"], str(tr.get("tier") or ""), safe_int(tr.get("trade_id")))
            dup_trade_keys += int(key in trades_by_key)
            trades_by_key[key] = rec
        _rec(f"{arm_dir}/trades.jsonl", "trades.jsonl", tr_st)

        ev_st: dict[str, int] = {}
        for ev, rlen in stream_jsonl_forensic(ap / "events.jsonl", ev_st):
            et = str(ev.get("event_type") or "unknown")
            ev_counts[et] = ev_counts.get(et, 0) + 1
            ev_bytes[et] = ev_bytes.get(et, 0) + rlen
            if et in KEEP_EVENT_TYPES:
                ev["arm_dir"], ev["family"] = arm_dir, fam
                events_by_type[et].append(ev)
            elif et == "markout_update":
                markout_keys.append((str(ev.get("arm") or arm_id), str(ev.get("tier") or ""), safe_int(ev.get("trade_id")), str(ev.get("symbol") or ""), str(ev.get("side") or ""), bool(ev.get("completed"))))
            elif et == "queue_abort":
                qa_stats["total"] += 1
                qa_stats["tier100" if str(ev.get("tier") or "") == "Tier100" else "non_tier100"] += 1
                qa_stats["zero_cancelled"] += int(safe_int(ev.get("cancelled_orders")) == 0)
            elif et == "slot_veto_signal":
                vk = str(ev.get("veto_kind") or "unknown")
                slot_veto_kinds[vk] = slot_veto_kinds.get(vk, 0) + 1
                sk = (str(ev.get("arm") or arm_id), str(ev.get("tier") or ""))
                slot_veto_counts[sk] = slot_veto_counts.get(sk, 0) + 1
            elif et == "feeder_status":
                feeder_stats["count"] += 1
                feeder_stats["max_engine_rss_kib"] = max(feeder_stats["max_engine_rss_kib"], safe_int(ev.get("engine_rss_kib")))
                feeder_stats["max_feeder_rss_kib"] = max(feeder_stats["max_feeder_rss_kib"], safe_int(ev.get("feeder_rss_kib")))
        _rec(f"{arm_dir}/events.jsonl", "events.jsonl", ev_st)

        os_st: dict[str, int] = {}
        for row, _ in stream_jsonl_forensic(ap / "open_snap_15m.jsonl", os_st):
            pseq = safe_int(row.get("pulse_seq"))
            for p in row.get("positions") or ():
                open_snaps.append((arm_id, str(p.get("tier") or ""), safe_int(p.get("trade_id")), str(p.get("symbol") or ""), str(p.get("side") or ""), safe_float(p.get("age_s")), safe_int(p.get("upnl_e8")), pseq))
        _rec(f"{arm_dir}/open_snap_15m.jsonl", "open_snap_15m.jsonl", os_st)

        rg_st: dict[str, int] = {}
        for row, _ in stream_jsonl_forensic(ap / "regime_1m.jsonl", rg_st):
            pseq, ts_ns = safe_int(row.get("pulse_seq")), safe_int(row.get("ts_ns"))
            for t in row.get("tiers") or ():
                dr = safe_int(t.get("max_abs_drift_e8"))
                regime_drift_nonzero += int(dr != 0)
                regime_series.setdefault((arm_id, str(t.get("tier") or "")), []).append((
                    pseq, ts_ns, safe_int(t.get("equity_mtm_e8")), safe_int(t.get("wallet_e8")),
                    safe_int(t.get("vault_locked_e8")), safe_int(t.get("manual_reserve_e8")),
                    safe_int(t.get("upnl_e8")), dr,
                ))
        _rec(f"{arm_dir}/regime_1m.jsonl", "regime_1m.jsonl", rg_st)

    for ser in regime_series.values():
        ser.sort(key=lambda r: r[0])
    open_pos_by_key = {
        (str(op.get("arm") or ""), str(op.get("tier") or ""), safe_int(op.get("trade_id"))): op
        for op in (latest.get("open_positions") or ())
    }
    return {
        "meta": {
            "run_id": str(latest.get("run_id") or ""),
            "engine_version": str(latest.get("engine_version") or ""),
            "pulse_seq": safe_int(latest.get("pulse_seq")),
            "uptime_secs": uptime_secs, "uptime_h": round(uptime_h, 4),
            "events_processed": safe_int(latest.get("events_processed")),
            "global_max_abs_drift_e8": safe_int(latest.get("global_max_abs_drift_e8")),
            "total_open_positions": safe_int(latest.get("total_open_positions")),
            "cycle_totals": latest.get("cycle_totals") or {},
            "arms_count": len(arm_dirs), "trades_count": len(trades),
            "duplicate_trade_keys": dup_trade_keys,
            "truncated_tail_lines": trunc_map,
            "total_truncated_tail_lines": sum(trunc_map.values()),
            "corrupt_mid_lines": mid_bad,
            "first_ts_ns": market_1m["stats"]["first_ts_ns"],
            "last_ts_ns": market_1m["stats"]["last_ts_ns"],
        },
        "latest_state": latest,
        "disk_audit": _build_disk_audit(vault_dir, cat_rows, uptime_h),
        "market_1m": market_1m, "trades": trades, "trades_by_key": trades_by_key,
        "open_pos_by_key": open_pos_by_key, "events_by_type": events_by_type,
        "markout_keys": markout_keys, "event_counts": ev_counts, "event_bytes": ev_bytes,
        "queue_abort_stats": qa_stats, "slot_veto_counts": slot_veto_counts,
        "slot_veto_kinds": slot_veto_kinds, "feeder_stats": feeder_stats,
        "open_snaps": open_snaps, "regime_series": regime_series,
        "regime_drift_nonzero": regime_drift_nonzero,
    }
