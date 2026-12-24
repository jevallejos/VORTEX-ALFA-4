"""Streaming canonical loader, forensic tail tolerance, and anti-inflation views."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Iterator

from . import ARM_FAMILY, CANONICAL_ARMS, CANONICAL_PRIORITY, E8, TIER_CLIP_USD


def safe_float(val: Any, default: float = 0.0) -> float:
    """Return finite float or default (never NaN/Inf)."""
    if val is None or isinstance(val, bool):
        return default
    try:
        out = float(val)
    except (TypeError, ValueError):
        return default
    return out if math.isfinite(out) else default


def opt_float(val: Any) -> float | None:
    """Return finite float or None."""
    out = safe_float(val, math.nan)
    return None if math.isnan(out) else out


def safe_int(val: Any, default: int = 0) -> int:
    """Return integer or default."""
    if val is None or isinstance(val, bool):
        return default
    try:
        return int(val)
    except (TypeError, ValueError):
        return default


def median_sorted(vals: list[float]) -> float | None:
    """Compute exact median of a non-empty list without mutating input."""
    if not vals:
        return None
    s = sorted(vals)
    m = len(s) // 2
    return s[m] if len(s) % 2 else 0.5 * (s[m - 1] + s[m])


def _stream_dicts(path: Path, stats: dict[str, int]) -> Iterator[dict[str, Any]]:
    """Yield parsed dict lines while recording truncated tail vs mid-file malformed counts."""
    stats["trunc_tail"] = 0
    stats["mid_bad"] = 0
    if not path.is_file():
        return
    bad: list[int] = []
    n_lines = 0
    with path.open("rb") as fh:
        for raw in fh:
            line = raw.strip()
            if not line:
                continue
            n_lines += 1
            try:
                obj = json.loads(line)
            except (json.JSONDecodeError, UnicodeDecodeError):
                bad.append(n_lines)
                continue
            if isinstance(obj, dict):
                yield obj
            else:
                bad.append(n_lines)
    trunc = sum(1 for i in bad if i == n_lines)
    stats["trunc_tail"] = trunc
    stats["mid_bad"] = len(bad) - trunc


def iter_jsonl_forensic(path: Path) -> tuple[list[dict[str, Any]], int, int]:
    """Read JSONL tolerating a hot-snapshot truncated tail line; return (rows, trunc_tail, mid_bad)."""
    st: dict[str, int] = {}
    rows = list(_stream_dicts(path, st))
    return rows, st["trunc_tail"], st["mid_bad"]


def _scan_market_1m_l5(path: Path) -> tuple[dict[str, Any], int, int]:
    """Stream market_1m.jsonl to audit BV-01 L5 depth coverage with low RAM."""
    st: dict[str, int] = {}
    pulses = total_rows = l5_pos = 0
    bid_m: dict[str, list[float]] = {}
    ask_m: dict[str, list[float]] = {}
    for rec in _stream_dicts(path, st):
        pulses += 1
        for s in rec.get("symbols") or ():
            sym = str(s.get("symbol") or "")
            if not sym:
                continue
            total_rows += 1
            bl5, al5 = safe_int(s.get("min_bid_l5_e8")), safe_int(s.get("min_ask_l5_e8"))
            if bl5 > 0 and al5 > 0:
                l5_pos += 1
                bid_m.setdefault(sym, []).append(bl5 / E8)
                ask_m.setdefault(sym, []).append(al5 / E8)
    by_sym = {
        sym: {
            "pulses_ok": len(bid_m.get(sym, [])),
            "median_min_bid_l5_usd": round(median_sorted(bid_m.get(sym, [])) or 0.0, 2),
            "median_min_ask_l5_usd": round(median_sorted(ask_m.get(sym, [])) or 0.0, 2),
            "min_bid_l5_usd": round(min(bid_m[sym]) if bid_m.get(sym) else 0.0, 2),
            "min_ask_l5_usd": round(min(ask_m[sym]) if ask_m.get(sym) else 0.0, 2),
        }
        for sym in sorted(set(bid_m) | set(ask_m))
    }
    cov = round(100.0 * l5_pos / total_rows, 4) if total_rows else 0.0
    out = {"pulses": pulses, "total_rows": total_rows, "l5_positive": l5_pos, "coverage_pct": cov, "symbols_count": len(by_sym), "by_symbol": by_sym}
    return out, st["trunc_tail"], st["mid_bad"]


def _extract_bg01_events(path: Path) -> tuple[dict[int, dict[str, Any]], dict[str, int], int, int]:
    """Stream events.jsonl keeping only post_tp_first_hit_60s records."""
    st: dict[str, int] = {}
    cnt = {"total_events": 0, "bg01_count": 0, "eof_truncated": 0, "mo_60s_null": 0}
    out: dict[int, dict[str, Any]] = {}
    for obj in _stream_dicts(path, st):
        cnt["total_events"] += 1
        if obj.get("event_type") == "post_tp_first_hit_60s":
            cnt["bg01_count"] += 1
            cnt["eof_truncated"] += int(bool(obj.get("eof_truncated")))
            cnt["mo_60s_null"] += int(obj.get("mo_60s_bps") is None)
            tid = safe_int(obj.get("trade_id"), -1)
            if tid >= 0:
                out[tid] = obj
    return out, cnt, st["trunc_tail"], st["mid_bad"]


def _build_tp_record(arm_dir: str, tr: dict[str, Any]) -> dict[str, Any]:
    """Normalize a TakeProfitSv trade record across all tiers with side-aligned features."""
    side = str(tr.get("side") or "")
    s = 1.0 if side == "Long" else -1.0
    epx, xpx = safe_int(tr.get("entry_px_e8")), safe_int(tr.get("exit_px_e8"))
    gross_bps = s * ((xpx - epx) / epx) * 10_000.0 if epx > 0 and xpx > 0 else 0.0
    hold_ns = max(0, safe_int(tr.get("hold_ns")))
    close_ns, ff_ns = safe_int(tr.get("close_ts_ns")), safe_int(tr.get("first_fill_ts_ns"))
    opp_l5_e8 = safe_int(tr.get("exit_opp_l5_e8"))
    opp_l5_usd = opp_l5_e8 / E8
    tier, sym = str(tr.get("tier") or ""), str(tr.get("symbol") or "")
    clip_usd = TIER_CLIP_USD.get(tier, safe_int(tr.get("effective_clip_e8")) / E8)
    raw_tfi = safe_float(tr.get("exit_tfi_10s"))
    return {
        "arm_dir": arm_dir, "arm_id": str(tr.get("arm") or arm_dir),
        "family": ARM_FAMILY.get(arm_dir, "UNKNOWN"), "tier": tier,
        "trade_id": safe_int(tr.get("trade_id")), "symbol": sym, "side": side, "side_sign": s,
        "first_fill_ts_ns": ff_ns, "close_ts_ns": close_ns,
        "utc_hour": int((close_ns // 1_000_000_000) % 86_400 // 3_600) if close_ns > 0 else 0,
        "phys_key_exact": (sym, side, ff_ns, close_ns),
        "phys_key_1s": (sym, side, ff_ns // 1_000_000_000, close_ns // 1_000_000_000),
        "entry_px_e8": epx, "exit_px_e8": xpx, "actual_gross_bps": gross_bps,
        "net_bps": safe_float(tr.get("net_bps")), "net_usd": safe_int(tr.get("net_e8")) / E8,
        "tp_target_bps": safe_float(tr.get("tp_target_bps")),
        "tp_clamped_16": safe_int(tr.get("tp_clamped_16")),
        "exit_overshoot_bps": safe_float(tr.get("exit_overshoot_bps")),
        "hold_ns": hold_ns, "hold_secs": hold_ns * 1e-9, "is_sub1s": hold_ns < 1_000_000_000,
        "mae_bps": safe_float(tr.get("mae_bps")), "mfe_bps": safe_float(tr.get("mfe_bps")),
        "filled_notional_usd": safe_int(tr.get("filled_notional_e8")) / E8,
        "effective_clip_usd": clip_usd, "prune_rule": str(tr.get("prune_rule") or "None"),
        "funding_cuts_count": safe_int(tr.get("funding_cuts_count")),
        "tick_bps": safe_float(tr.get("tick_bps")), "sigma_60s_bps": safe_float(tr.get("sigma_60s_bps")),
        "raw_exit_tfi_10s": raw_tfi, "signed_exit_tfi_10s": s * raw_tfi,
        "signed_exit_ofi_10s": s * safe_float(tr.get("exit_ofi_10s")),
        "signed_exit_u_bin_bps": s * safe_float(tr.get("exit_u_bin_bps")),
        "signed_entry_ofi_10s": s * safe_float(tr.get("entry_ofi_10s")),
        "signed_entry_basis_bps": s * safe_float(tr.get("entry_basis_bps")),
        "signed_u_bin_bps": s * safe_float(tr.get("u_bin_bps")),
        "signed_score_3f": s * safe_float(tr.get("score_3f")),
        "exit_er_5m": safe_float(tr.get("exit_er_5m")),
        "exit_sigma_15m_bps": safe_float(tr.get("exit_sigma_15m_bps")),
        "exit_sigma_60s_bps": safe_float(tr.get("exit_sigma_60s_bps")),
        "exit_spread_byb_bps": safe_float(tr.get("exit_spread_byb_bps")),
        "exit_opp_l5_e8": opp_l5_e8, "exit_opp_l5_usd": opp_l5_usd,
        "exit_opp_l5_to_clip_t100": opp_l5_usd / TIER_CLIP_USD["Tier100"],
        "exit_queue_wait_ms": safe_int(tr.get("exit_queue_wait_ms")),
        "entry_hawkes_rho": safe_float(tr.get("entry_hawkes_rho")),
        "entry_spread_bps": safe_float(tr.get("entry_spread_bps")),
        "queue_wait_ms": safe_int(tr.get("queue_wait_ms")),
        "l1_ratio_at_fill": safe_float(tr.get("l1_ratio_at_fill")),
        "partial_fills": safe_int(tr.get("partial_fills")),
    }


def _attach_bg01(rec: dict[str, Any], bg: dict[str, Any]) -> dict[str, Any]:
    """Attach BG-01/BG-04/BG-06 post-TP fields to a normalized Tier100 TP record."""
    out = dict(rec)
    s10_l5 = bg.get("stop10_hit_same_l5_e8")
    s10_int = safe_int(s10_l5) if s10_l5 is not None else None
    out.update({
        "eof_truncated": bool(bg.get("eof_truncated")),
        "mo_5s_bps": opt_float(bg.get("mo_5s_bps")), "mo_15s_bps": opt_float(bg.get("mo_15s_bps")),
        "mo_60s_bps": opt_float(bg.get("mo_60s_bps")),
        "post_mfe_60s_bps": safe_float(bg.get("post_mfe_60s_bps")),
        "post_mae_60s_bps": safe_float(bg.get("post_mae_60s_bps")),
        "first_hit_10_20": str(bg.get("first_hit_10_20") or "Timeout"),
        "first_hit_ms": safe_int(bg.get("first_hit_ms"), 60_000),
        "stop10_hit_spread_bps": opt_float(bg.get("stop10_hit_spread_bps")),
        "stop10_hit_same_l5_e8": s10_int,
        "stop10_hit_same_l5_usd": (s10_int / E8) if s10_int is not None else None,
    })
    for k in ("tp_p4", "tp_p8", "tp_p12", "run_5_15", "run_8_15", "run_10_15", "run_10_20"):
        out[f"{k}_hit"] = str(bg.get(f"{k}_hit") or "timeout")
        out[f"{k}_ms"] = safe_int(bg.get(f"{k}_ms"), 60_000)
    return out


def dedup_physical(rows: list[dict[str, Any]], key_field: str = "phys_key_exact") -> list[dict[str, Any]]:
    """Deduplicate physical trades deterministically prioritizing canonical arms."""
    ordered = sorted(rows, key=lambda r: (CANONICAL_PRIORITY.get(r["arm_dir"], 99), r["arm_dir"], r["close_ts_ns"], r["symbol"], r["trade_id"]))
    seen: set[tuple[Any, ...]] = set()
    kept: list[dict[str, Any]] = []
    for r in ordered:
        k = r[key_field]
        if k not in seen:
            seen.add(k)
            kept.append(r)
    kept.sort(key=lambda r: (r["close_ts_ns"], r["symbol"], r["side"], r["trade_id"]))
    return kept


def load_vault_dataset(vault_dir: Path) -> dict[str, Any]:
    """Load vault snapshot streaming-first and return frozen canonical dataset with 3 anti-inflation views."""
    latest = json.loads((vault_dir / "latest_state.json").read_text(encoding="utf-8"))
    trunc_map: dict[str, int] = {}
    mid_bad: dict[str, int] = {}
    m1_cov, m1_tr, m1_mb = _scan_market_1m_l5(vault_dir / "market_1m.jsonl")
    trunc_map["market_1m.jsonl"] = m1_tr
    if m1_mb:
        mid_bad["market_1m.jsonl"] = m1_mb

    arm_dirs = sorted(p.name for p in vault_dir.iterdir() if p.is_dir() and (p / "trades.jsonl").is_file())
    all_tp: list[dict[str, Any]] = []
    joined_raw: list[dict[str, Any]] = []
    by_arm: dict[str, dict[str, Any]] = {}
    tot_t100 = tot_match = tot_fb = tot_orph = tot_drift = tot_eof = tot_mo_null = 0

    for arm_dir in arm_dirs:
        bg_tid, ev_cnt, ev_tr, ev_mb = _extract_bg01_events(vault_dir / arm_dir / "events.jsonl")
        trunc_map[f"{arm_dir}/events.jsonl"] = ev_tr
        if ev_mb:
            mid_bad[f"{arm_dir}/events.jsonl"] = ev_mb
        tot_eof += ev_cnt["eof_truncated"]
        tot_mo_null += ev_cnt["mo_60s_null"]
        fb_map = {(str(b.get("symbol") or ""), str(b.get("side") or ""), safe_int(b.get("ts_ns")) // 1_000_000_000): tid for tid, b in bg_tid.items()}

        tr_rows, tr_tr, tr_mb = iter_jsonl_forensic(vault_dir / arm_dir / "trades.jsonl")
        trunc_map[f"{arm_dir}/trades.jsonl"] = tr_tr
        if tr_mb:
            mid_bad[f"{arm_dir}/trades.jsonl"] = tr_mb

        arm_tp = arm_t100 = arm_m = arm_fb = arm_dr = 0
        arm_j: list[dict[str, Any]] = []
        reasons: dict[str, int] = {}
        for tr in tr_rows:
            rn = str(tr.get("exit_reason") or "Unknown")
            reasons[rn] = reasons.get(rn, 0) + 1
            arm_dr += int(safe_int(tr.get("drift_e8")) != 0)
            if rn != "TakeProfitSv":
                continue
            rec = _build_tp_record(arm_dir, tr)
            all_tp.append(rec)
            arm_tp += 1
            if rec["tier"] != "Tier100":
                continue
            arm_t100 += 1
            bg = bg_tid.pop(rec["trade_id"], None)
            if bg is None:
                fb_tid = fb_map.get((rec["symbol"], rec["side"], (rec["close_ts_ns"] // 1_000_000_000) + 60))
                if fb_tid is not None and fb_tid in bg_tid:
                    bg, arm_fb = bg_tid.pop(fb_tid), arm_fb + 1
            if bg is not None:
                arm_m += 1
                jrec = _attach_bg01(rec, bg)
                joined_raw.append(jrec)
                arm_j.append(jrec)
        orph = len(bg_tid)
        tot_t100, tot_match, tot_fb, tot_orph, tot_drift = tot_t100 + arm_t100, tot_match + arm_m, tot_fb + arm_fb, tot_orph + orph, tot_drift + arm_dr
        nj = len(arm_j)
        by_arm[arm_dir] = {
            "family": ARM_FAMILY.get(arm_dir, "UNKNOWN"), "total_trades": len(tr_rows),
            "tp_all_tiers": arm_tp, "tp_tier100": arm_t100, "bg01_matched": arm_m,
            "bg01_fallback_matched": arm_fb, "bg01_orphan": orph,
            "join_rate_pct": round(100.0 * arm_m / arm_t100, 4) if arm_t100 else 0.0,
            "exit_reasons": reasons,
            "mean_net_bps": round(sum(r["net_bps"] for r in arm_j) / nj, 4) if nj else 0.0,
            "mean_tp_target_bps": round(sum(r["tp_target_bps"] for r in arm_j) / nj, 4) if nj else 0.0,
            "clamped16_pct": round(100.0 * sum(r["tp_clamped_16"] for r in arm_j) / nj, 2) if nj else 0.0,
            **{f"r1020_{k}_pct": round(100.0 * sum(1 for r in arm_j if r["run_10_20_hit"] == k) / nj, 2) if nj else 0.0 for k in ("plus_b", "minus_a", "timeout")},
        }

    for info in by_arm.values():
        canon = next((c for c in CANONICAL_ARMS if ARM_FAMILY[c] == info["family"]), None)
        if canon and canon in by_arm:
            ci = by_arm[canon]
            info["delta_r1020_plus_b_vs_canon_pp"] = round(info["r1020_plus_b_pct"] - ci["r1020_plus_b_pct"], 2)
            info["delta_tp_target_vs_canon_bps"] = round(info["mean_tp_target_bps"] - ci["mean_tp_target_bps"], 4)

    fam_canon = {a: sorted([r for r in joined_raw if r["arm_dir"] == a], key=lambda r: (r["close_ts_ns"], r["symbol"], r["trade_id"])) for a in CANONICAL_ARMS}
    dedup_ex = dedup_physical(joined_raw, "phys_key_exact")
    dedup_1s = dedup_physical(joined_raw, "phys_key_1s")
    dedup_3f = dedup_physical([r for a in CANONICAL_ARMS for r in fam_canon[a]], "phys_key_exact")
    s10_sym: dict[str, list[float]] = {}
    for r in dedup_ex:
        if r["stop10_hit_spread_bps"] is not None:
            s10_sym.setdefault(r["symbol"], []).append(r["stop10_hit_spread_bps"])
    sym_med_s10 = {k: float(median_sorted(v) or 0.0) for k, v in sorted(s10_sym.items())}
    glob_med_s10 = float(median_sorted([x for vs in s10_sym.values() for x in vs]) or 0.0)
    up_s = safe_int(latest.get("uptime_secs"))
    return {
        "meta": {
            "run_id": str(latest.get("run_id") or ""), "pulse_seq": safe_int(latest.get("pulse_seq")),
            "uptime_secs": up_s, "uptime_h": round(up_s / 3600.0, 4),
            "events_processed": safe_int(latest.get("events_processed")),
            "global_max_abs_drift_e8": safe_int(latest.get("global_max_abs_drift_e8")),
            "trades_drift_nonzero": tot_drift, "total_open_positions": safe_int(latest.get("total_open_positions")),
            "arms_count": len(arm_dirs), "truncated_tail_lines": trunc_map,
            "total_truncated_tail_lines": sum(trunc_map.values()), "corrupt_mid_lines": mid_bad,
            "market_1m_l5_coverage": m1_cov,
            "join_audit": {
                "total_t100_tp": tot_t100, "matched_bg01": tot_match, "fallback_matched": tot_fb,
                "orphan_bg01": tot_orph, "join_rate_pct": round(100.0 * tot_match / tot_t100, 4) if tot_t100 else 0.0,
                "eof_truncated_bg01": tot_eof, "mo_60s_null_bg01": tot_mo_null,
            },
            "sample_counts": {
                "raw_tp_all_tiers": len(all_tp), "raw_bg01_16arms": len(joined_raw),
                "canonical_3fam_sum": sum(len(v) for v in fam_canon.values()),
                "canonical_3fam_dedup": len(dedup_3f), "dedup_physical_exact": len(dedup_ex),
                "dedup_physical_1s": len(dedup_1s),
                "inflation_ratio_16arms_vs_dedup": round(len(joined_raw) / max(len(dedup_ex), 1), 3),
                "by_canonical_arm": {a: len(fam_canon[a]) for a in CANONICAL_ARMS},
            },
            "global_median_stop10_spread_bps": round(glob_med_s10, 4),
            "symbol_median_stop10_spread_bps": {k: round(v, 4) for k, v in sym_med_s10.items()},
        },
        "all_tp_trades": all_tp, "joined_bg01_raw": joined_raw,
        "family_canonical": fam_canon, "dedup_physical": dedup_ex, "dedup_physical_1s": dedup_1s,
        "all_16_arms_audit": by_arm, "symbol_median_stop10_spread": sym_med_s10,
        "global_median_stop10_spread": glob_med_s10,
    }
