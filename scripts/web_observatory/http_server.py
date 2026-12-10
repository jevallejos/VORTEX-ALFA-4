"""Strict V1.3 HTTP API router and offline HTML server for the 5-vault observatory."""
from __future__ import annotations

from http.server import BaseHTTPRequestHandler
import json
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from . import (
    E8, V13_ARMS, V13_TIERS, universe_for_arm, vault_dir_for_arm,
)
from .klines_cache import KlinesCache
from .ui_templates import render_dashboard_html, render_legacy_html
from .vault_store import VaultObservatoryStore


def _json_bytes(obj: Any) -> bytes:
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def _qstr(qs: dict[str, list[str]], key: str, default: str = "") -> str:
    return qs[key][0] if key in qs else default


def _qint(qs: dict[str, list[str]], key: str, default: int) -> int:
    if key not in qs:
        return default
    raw = qs[key][0].strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ValueError(f"invalid integer parameter {key!r}: {raw!r}") from exc


def _enrich_status(raw: dict[str, Any]) -> dict[str, Any]:
    """Return status payload enriched with V1.3 UI/API aliases and 5x5 heatmap without mutating input."""
    out = dict(raw)
    ports: list[dict[str, Any]] = []
    for p in raw.get("portfolios") or ():
        row = dict(p)
        arm = str(row.get("arm") or "")
        if arm:
            row.setdefault("vault_dir", vault_dir_for_arm(arm))
        row.setdefault("e_total_mtm_usd", row.get("equity_mtm_usd", 0.0))
        row.setdefault("e_mtm_pct_w0", row.get("mtm_pct", 0.0))
        row.setdefault("realized_net_usd", row.get("net_usd", 0.0))
        row.setdefault("liquidations", row.get("liquidations_count", 0))
        act_l = int(row.get("active_longs", row.get("active_long", 0)) or 0)
        act_s = int(row.get("active_shorts", row.get("active_short", 0)) or 0)
        row["active_longs"] = act_l
        row["active_shorts"] = act_s
        row.setdefault("active_slots", act_l + act_s)
        ports.append(row)

    by_key = {(p["arm"], p["tier"]): p for p in ports}
    ts_cands = [int(p.get("ts_ns") or 0) for p in ports]
    ts_cands.extend(int(v.get("latest_ts_ns") or 0) for v in (raw.get("vaults_health") or ()))

    heatmap: list[dict[str, Any]] = []
    for arm, vdir, short, label, _, _ in V13_ARMS:
        cells = []
        for tier, _, usd in V13_TIERS:
            p = by_key.get((arm, tier)) or {}
            cells.append({
                "tier": tier,
                "e_total_mtm_usd": round(float(p.get("e_total_mtm_usd", float(usd))), 4),
                "e_mtm_pct_w0": round(float(p.get("e_mtm_pct_w0", 0.0)), 4),
                "upnl_usd": round(float(p.get("upnl_usd", 0.0)), 4),
                "upnl_pct_cap": round(float(p.get("upnl_pct_cap", 0.0)), 4),
                "trades_closed": int(p.get("trades_closed", 0)),
                "liquidations": int(p.get("liquidations", 0)),
                "drift_e8": int(p.get("max_abs_drift_e8", 0)),
            })
        heatmap.append({"arm": arm, "short": short, "label": label, "vault_dir": vdir, "cells": cells})

    out["portfolios"] = ports
    out["m_cum"] = raw.get("m_cum_ref", 314)
    out["t_crit"] = raw.get("t_crit_ref", 4.162)
    out["server_health"] = raw.get("health", {})
    out["universes"] = {a: list(universe_for_arm(a)) for a, *_ in V13_ARMS}
    out["arms_meta"] = [
        {
            "arm": a, "vault_dir": vd, "short": sh, "label": lb,
            "treasury_enabled": tr, "universe_name": un, "symbols": list(universe_for_arm(a)),
        }
        for a, vd, sh, lb, tr, un in V13_ARMS
    ]
    out["tiers_meta"] = [
        {"tier": t, "label": lbl, "w0_usd": float(usd), "w0_e8": usd * E8}
        for t, lbl, usd in V13_TIERS
    ]
    out["ts_ns"] = max(ts_cands, default=0)
    out["heatmap_5x5"] = heatmap
    return out


def _build_audit_json(raw: dict[str, Any]) -> dict[str, Any]:
    return {
        "classification": raw.get("classification"),
        "m_cum": raw.get("m_cum_ref"),
        "t_crit": raw.get("t_crit_ref"),
        "m_cum_ref": raw.get("m_cum_ref"),
        "t_crit_ref": raw.get("t_crit_ref"),
        "run_id": raw.get("run_id"),
        "status": raw.get("status"),
        "utc_now": raw.get("utc_now"),
        "events_processed": raw.get("events_processed"),
        "global_max_abs_drift_e8": raw.get("global_max_abs_drift_e8"),
        "vaults_health": raw.get("vaults_health"),
        "differentials": raw.get("differentials"),
        "goal_64_to_95": raw.get("goal_64_to_95"),
        "summary_meta": {
            "mode": raw.get("mode"),
            "status": raw.get("status"),
            "run_id": raw.get("run_id"),
            "pulses": raw.get("pulses"),
            "pulse_seq": raw.get("pulse_seq"),
            "elapsed_h": raw.get("elapsed_h"),
            "target_h": raw.get("target_h"),
            "progress_pct": raw.get("progress_pct"),
            "banner": raw.get("banner"),
        },
        "server_health": raw.get("health"),
        "health": raw.get("health"),
    }


def make_observatory_handler(
    store: VaultObservatoryStore, klines_cache: KlinesCache,
) -> type[BaseHTTPRequestHandler]:
    """Create strict BaseHTTPRequestHandler bound to VaultObservatoryStore and KlinesCache."""

    class ObservatoryHandler(BaseHTTPRequestHandler):
        def _send(self, code: int, ctype: str, body: bytes) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def _send_json(self, code: int, payload: Any) -> None:
            self._send(code, "application/json; charset=utf-8", _json_bytes(payload))

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            qs = parse_qs(parsed.query, keep_blank_values=True)
            try:
                if path in ("/", "/index.html"):
                    self._send(200, "text/html; charset=utf-8", render_dashboard_html().encode("utf-8"))
                    return
                if path in ("/legacy", "/legacy/"):
                    self._send(200, "text/html; charset=utf-8", render_legacy_html().encode("utf-8"))
                    return
                if path == "/health":
                    self._send_json(200, {"ok": True})
                    return
                if path == "/api/status":
                    self._send_json(200, _enrich_status(store.get_audit_payload()))
                    return
                if path == "/api/audit":
                    if _qstr(qs, "format").strip().lower() in ("text", "txt"):
                        self._send(200, "text/plain; charset=utf-8", store.build_audit_text().encode("utf-8"))
                    else:
                        self._send_json(200, _build_audit_json(store.get_audit_payload()))
                    return
                if path.startswith("/api/vault/"):
                    parts = [unquote(p) for p in path[len("/api/vault/"):].split("/")]
                    if len(parts) == 2:
                        arm_raw, sub = parts
                        if sub == "trades":
                            res = store.get_arm_trades(
                                arm_raw, _qstr(qs, "tier"),
                                limit=_qint(qs, "limit", 100), offset=_qint(qs, "offset", 0),
                                symbol=_qstr(qs, "symbol"), reason=_qstr(qs, "reason"),
                            )
                            res["vault_dir"] = vault_dir_for_arm(res["arm"])
                            res["total"] = res["total_matched"]
                            self._send_json(200, res)
                            return
                        if sub == "events":
                            res = store.get_arm_events(
                                arm_raw, _qstr(qs, "tier"),
                                limit=_qint(qs, "limit", 100), event_type=_qstr(qs, "event_type"),
                            )
                            res["vault_dir"] = vault_dir_for_arm(res["arm"])
                            res["total"] = res["total_matched"]
                            self._send_json(200, res)
                            return
                        if sub == "fifo":
                            res = store.get_arm_fifo_curve(arm_raw)
                            res["vault_dir"] = vault_dir_for_arm(res["arm"])
                            res["scales"] = res["tiers"]
                            self._send_json(200, res)
                            return
                    self._send_json(404, {"error": "Not Found"})
                    return
                if path == "/api/klines":
                    res = klines_cache.get_klines(
                        symbol=_qstr(qs, "symbol"),
                        interval=_qstr(qs, "interval", "5m"),
                        arm=_qstr(qs, "arm"),
                        tier=_qstr(qs, "tier"),
                        limit=_qint(qs, "limit", 120),
                    )
                    self._send_json(200, res)
                    return
                if path == "/api/trades":
                    page = max(1, _qint(qs, "page", 1))
                    page_sz = _qint(qs, "page_size", _qint(qs, "limit", 100))
                    lim = min(max(1, page_sz), 1000)
                    off = max(0, _qint(qs, "offset", (page - 1) * lim))
                    res = store.get_arm_trades(
                        _qstr(qs, "arm"), _qstr(qs, "tier"),
                        limit=lim, offset=off,
                        symbol=_qstr(qs, "symbol"), reason=_qstr(qs, "reason"),
                    )
                    tot = res["total_matched"]
                    items = res["items"]
                    res["vault_dir"] = vault_dir_for_arm(res["arm"])
                    res["total"] = tot
                    res["page"] = (off // lim) + 1
                    res["page_size"] = lim
                    res["total_pages"] = max(1, (tot + lim - 1) // lim)
                    res["start_rank"] = off + 1 if items else 0
                    res["end_rank"] = off + len(items)
                    self._send_json(200, res)
                    return
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
                return
            self._send_json(404, {"error": "Not Found"})

        def log_message(self, format: str, *args: Any) -> None:
            return

    return ObservatoryHandler
