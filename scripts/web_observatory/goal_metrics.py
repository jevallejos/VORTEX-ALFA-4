"""Observational tracker for the V4 Micro64 ($64 -> $95, +48.44%) milestone."""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

from . import E8_F, MICRO64_W0_E8, TARGET_95_E8, V4_ARMS, norm_tier_or_empty


def fmt_utc(ts_ns: int) -> str:
    """Format nanosecond UTC timestamp as YYYY-MM-DD HH:MM:SSZ."""
    if ts_ns <= 0:
        return "-"
    return datetime.fromtimestamp(ts_ns / 1e9, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")


def compress_series(points: list[dict[str, Any]], max_points: int = 300) -> list[dict[str, Any]]:
    """Deterministically downsample an MTM series preserving endpoints, peak, and first >= $95."""
    if max_points <= 0:
        return []
    if len(points) <= max_points:
        return list(points)
    pts = sorted(points, key=lambda p: int(p.get("ts_ns") or 0))
    n = len(pts)
    peak_idx = max(range(n), key=lambda i: float(pts[i].get("e_mtm_usd") or 0.0))
    hit_idx = next((i for i, p in enumerate(pts) if float(p.get("e_mtm_usd") or 0.0) >= 95.0), None)
    mandatory = [0, n - 1, peak_idx] + ([hit_idx] if hit_idx is not None else [])
    if max_points < 4:
        picked = list(dict.fromkeys(mandatory))[:max_points]
        return [pts[i] for i in sorted(picked)]
    keep = set(mandatory)
    grid = [round(k * (n - 1) / (max_points - 1)) for k in range(max_points)]
    candidates = [idx for idx in dict.fromkeys(grid) if idx not in keep]
    need = max_points - len(keep)
    if len(candidates) > need:
        extra = [candidates[int(j * len(candidates) / need)] for j in range(need)]
    else:
        extra = candidates
    keep.update(extra)
    return [pts[i] for i in sorted(keep)]


def _read_regime_records(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    out: list[dict[str, Any]] = []
    try:
        with path.open("r", encoding="utf-8", errors="replace") as fh:
            for ln in fh:
                s = ln.strip()
                if not s:
                    continue
                try:
                    obj = json.loads(s)
                except ValueError:
                    continue
                if isinstance(obj, dict):
                    out.append(obj)
    except OSError:
        return []
    return out


def micro64_point_from_tier(ts_ns: int, tr: dict[str, Any]) -> dict[str, Any]:
    """Build normalized Micro64 MTM point dict from a regime_1m tier or snapshot dict."""
    op_w = int(tr.get("wallet_e8") or 0)
    upnl = int(tr["upnl_e8"]) if tr.get("upnl_e8") is not None else int(tr.get("unrealized_pnl_e8") or 0)
    cf = tr.get("cycle_flush") if isinstance(tr.get("cycle_flush"), dict) else {}
    vl_raw = cf.get("vault_locked_e8") if cf.get("vault_locked_e8") is not None else tr.get("vault_locked_e8")
    if vl_raw is not None and (int(vl_raw) > 0 or tr.get("equity_mtm_e8") is None):
        vl = int(vl_raw)
    else:
        vl = max(0, int(tr.get("equity_mtm_e8") or 0) - op_w - upnl)
    e_tot = op_w + upnl + vl
    return {"ts_ns": ts_ns, "utc": fmt_utc(ts_ns), "e_mtm_usd": round(e_tot / E8_F, 4), "e_tot_e8": e_tot, "op_wallet_e8": op_w, "upnl_e8": upnl, "vault_locked_e8": vl}


def _extract_micro64_points(items: list[dict[str, Any]]) -> list[tuple[int, int, int, int, int]]:
    """Return sorted deduplicated tuples (ts_ns, e_tot_e8, op_w_e8, upnl_e8, vl_e8)."""
    by_ts: dict[int, tuple[int, int, int, int, int]] = {}
    for item in items:
        if not isinstance(item, dict):
            continue
        ts_ns = int(item.get("ts_ns") or 0)
        if "e_mtm_usd" in item:
            e_tot = int(item["e_tot_e8"]) if "e_tot_e8" in item else round(float(item["e_mtm_usd"]) * E8_F)
            op_w = int(item["op_wallet_e8"]) if "op_wallet_e8" in item else e_tot
            by_ts[ts_ns] = (ts_ns, e_tot, op_w, int(item.get("upnl_e8") or 0), int(item.get("vault_locked_e8") or 0))
            continue
        for tr in item.get("tiers") or ():
            if isinstance(tr, dict) and norm_tier_or_empty(tr.get("tier")) == "Micro64":
                pt = micro64_point_from_tier(ts_ns, tr)
                by_ts[ts_ns] = (ts_ns, pt["e_tot_e8"], pt["op_wallet_e8"], pt["upnl_e8"], pt["vault_locked_e8"])
                break
    return [by_ts[k] for k in sorted(by_ts)]


def _live_micro64_tuple(live: dict[str, Any]) -> tuple[int, int, int, int, int]:
    ts_ns = int(live.get("ts_ns") or 0)
    op_w = int(live["op_wallet_e8"]) if "op_wallet_e8" in live else round(float(live.get("op_wallet_usd") or live.get("wallet_usd") or 0.0) * E8_F)
    upnl = int(live["upnl_e8"]) if "upnl_e8" in live else round(float(live.get("upnl_usd") or 0.0) * E8_F)
    vl = int(live["vault_locked_e8"]) if "vault_locked_e8" in live else round(float(live.get("vault_locked_usd") or 0.0) * E8_F)
    if "e_total_mtm_e8" in live:
        e_tot = int(live["e_total_mtm_e8"])
    elif "e_total_mtm_usd" in live:
        e_tot = round(float(live["e_total_mtm_usd"]) * E8_F)
    else:
        e_tot = op_w + upnl + vl
    return (ts_ns, e_tot, op_w, upnl, vl)


def compute_goal_64_to_95(
    vault_dir: Path | None,
    latest_portfolios: dict[tuple[str, str], dict[str, Any]],
    regime_cache: dict[str, list[dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    """Compute observational $64 -> $95 (+48.44%) Micro64 progress across all 9 V4 arms."""
    arms_out: list[dict[str, Any]] = []
    for arm, vdir, short, label, tr_on, _, cyc_var in V4_ARMS:
        if regime_cache is not None and (arm in regime_cache or vdir in regime_cache):
            raw_items = regime_cache.get(arm) if arm in regime_cache else (regime_cache.get(vdir) or [])
        elif vault_dir is not None:
            raw_items = _read_regime_records(vault_dir / vdir / "regime_1m.jsonl")
        else:
            raw_items = []

        pts = _extract_micro64_points(raw_items)
        live = latest_portfolios.get((arm, "Micro64"))
        if live is not None:
            l_ts, l_tot, l_op, l_upnl, l_vl = _live_micro64_tuple(live)
            if l_ts > 0:
                if not pts or l_ts > pts[-1][0]:
                    pts.append((l_ts, l_tot, l_op, l_upnl, l_vl))
                elif l_ts == pts[-1][0]:
                    pts[-1] = (l_ts, l_tot, l_op, l_upnl, l_vl)
            if l_ts == 0 or not pts or l_ts >= pts[-1][0]:
                cur_tot, cur_op, cur_upnl, cur_vl = l_tot, l_op, l_upnl, l_vl
            else:
                _, cur_tot, cur_op, cur_upnl, cur_vl = pts[-1]
        elif pts:
            _, cur_tot, cur_op, cur_upnl, cur_vl = pts[-1]
        else:
            cur_tot, cur_op, cur_upnl, cur_vl = MICRO64_W0_E8, MICRO64_W0_E8, 0, 0

        series = [
            {"ts_ns": t, "utc": fmt_utc(t), "e_mtm_usd": round(tot / E8_F, 4)}
            for t, tot, _, _, _ in pts
        ]
        cur_usd = cur_tot / E8_F
        peak_e8 = max([tot for _, tot, _, _, _ in pts] + [cur_tot])
        first_hit_ts = next((t for t, tot, _, _, _ in pts if t > 0 and tot >= TARGET_95_E8), None)
        first_hit_utc = fmt_utc(first_hit_ts) if first_hit_ts is not None else None
        delta_usd = cur_usd - 64.0
        pct_from_64 = (delta_usd / 64.0) * 100.0
        progress_pct = max(-100.0, min(999.0, (delta_usd / 31.0) * 100.0))
        remaining_usd = max(0.0, 95.0 - cur_usd)
        hit_95 = cur_usd >= 95.0 or first_hit_utc is not None

        eta_hours: float | None = None
        if not hit_95 and len(pts) >= 2:
            elapsed_h = (pts[-1][0] - pts[0][0]) / 3.6e12
            if elapsed_h >= 0.25 and cur_usd > 64.0:
                rate_per_hour = (cur_usd - 64.0) / elapsed_h
                if rate_per_hour > 0.0:
                    eta_hours = round((95.0 - cur_usd) / rate_per_hour, 2)

        arms_out.append({
            "arm": arm,
            "short": short,
            "label": label,
            "treasury_enabled": tr_on,
            "cycle_variant": cyc_var,
            "current_e_mtm_usd": round(cur_usd, 4),
            "op_wallet_usd": round(cur_op / E8_F, 4),
            "upnl_usd": round(cur_upnl / E8_F, 4),
            "vault_locked_usd": round(cur_vl / E8_F, 4),
            "peak_e_mtm_usd": round(peak_e8 / E8_F, 4),
            "delta_from_64_usd": round(delta_usd, 4),
            "pct_from_64": round(pct_from_64, 4),
            "progress_pct": round(progress_pct, 2),
            "remaining_usd": round(remaining_usd, 4),
            "hit_95": hit_95,
            "first_hit_95_utc": first_hit_utc,
            "eta_hours": eta_hours,
            "mtm_series": compress_series(series, max_points=300),
        })

    return {"start_usd": 64.0, "target_usd": 95.0, "target_pct": 48.44, "arms": arms_out}
