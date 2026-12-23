"""Strict V4.3 HTTP API router, status cache, and offline HTML server for the Cycle-Flush & Fortress V3 observatory."""
from __future__ import annotations

import gzip
from http.server import BaseHTTPRequestHandler
import json
from pathlib import Path
import threading
import time
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from . import (
    ARM_META, E8, M_CUM_V4, TARGET_BPS_BY_ARM, T_CRIT_V4, V4_ARMS, V4_DEFAULT_TIERS, V4_TIERS,
    compute_cycle_totals,
)
from .klines_cache import KlinesCache
from .live_matrix_reader import LiveMatrixReader, project_status_to_matrix
from .manual_cmd import MAX_MANUAL_BODY_BYTES, ManualCmdError, enqueue_manual_command
from .ui_matrix import render_matrix_html
from .ui_templates import render_dashboard_html, render_legacy_html
from .vault_history import (
    arm_badge_any, is_fortress_any, is_manual_any, is_target01_any, is_target_any, sort_arms_canonical,
    synth_arm_meta, target_bps_any, universe_any, uses_dir_drift_any,
    uses_storm_shield_any,
)
from .vault_store import VaultObservatoryStore

_TIER_META_MAP = {t: (lbl, usd) for t, lbl, usd in V4_TIERS}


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


def _file_sig(path: Path | None) -> tuple[int, int]:
    if path is None:
        return (0, 0)
    try:
        st = path.stat()
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return (0, 0)


def _status_disk_sig(store: Any) -> tuple[tuple[int, int], ...]:
    vd = getattr(store, "vault_dir", None)
    if vd is not None:
        return (_file_sig(vd / "latest_state.json"), _file_sig(vd / "summary_all.json"))
    return (_file_sig(getattr(store, "summary_path", None)), _file_sig(getattr(store, "events_path", None)))


def _enrich_status(raw: dict[str, Any], store: Any = None) -> dict[str, Any]:
    """Return status payload enriched with V4.3 UI/API aliases and dynamic NxT heatmap without mutating input."""
    out = dict(raw)
    ports: list[dict[str, Any]] = []
    meta_for = lambda arm: (ARM_META[arm] if arm in ARM_META else synth_arm_meta(arm, store.vault_dir_for(arm) if store is not None else ""))
    for p in raw.get("portfolios") or ():
        row = dict(p)
        arm = str(row.get("arm") or "")
        tier_s = str(row.get("tier") or "")
        if arm:
            row.setdefault("vault_dir", meta_for(arm)[0])
            row.setdefault("is_fortress", is_fortress_any(arm))
            row.setdefault("is_target", is_target_any(arm))
            row.setdefault("is_target01", is_target01_any(arm))
            row.setdefault("is_manual", is_manual_any(arm))
            row.setdefault("uses_storm_shield", uses_storm_shield_any(arm))
            row.setdefault("uses_dir_drift", uses_dir_drift_any(arm))
            row.setdefault("arm_badge", arm_badge_any(arm))
            tbps = int(row.get("target_bps") or (target_bps_any(arm, tier_s) or 0))
            row["target_bps"] = tbps
            row.setdefault("target_pct", round(tbps / 100.0, 2) if tbps > 0 else 0.0)
        mr_e8 = int(row.get("manual_reserve_e8") or 0)
        row.setdefault("manual_reserve_e8", mr_e8)
        row.setdefault("manual_reserve_usd", round(mr_e8 / E8, 4))
        row.setdefault("manual_win_mod5", int(row.get("manual_win_mod5") or 0))
        row.setdefault("e_total_mtm_usd", row.get("equity_mtm_usd", 0.0))
        row.setdefault("e_mtm_pct_w0", row.get("mtm_pct", 0.0))
        row.setdefault("realized_net_usd", row.get("net_usd", 0.0))
        row.setdefault("liquidations", row.get("liquidations_count", 0))
        vb = row.get("vetoes") if isinstance(row.get("vetoes"), dict) else {}
        row.setdefault("vol_cap_vetoes", int(vb.get("vol_cap", 0) or 0))
        row.setdefault("storm_shield_vetoes", int(vb.get("storm_shield", 0) or 0))
        row.setdefault("dir_drift_vetoes", int(vb.get("dir_drift", 0) or 0))
        act_l, act_s = int(row.get("active_longs", row.get("active_long", 0)) or 0), int(row.get("active_shorts", row.get("active_short", 0)) or 0)
        row["active_longs"], row["active_shorts"] = act_l, act_s
        row.setdefault("active_slots", act_l + act_s)
        ports.append(row)

    active_order = [a for a, *_ in V4_ARMS]
    raw_active_arms = raw.get("active_arms")
    if raw_active_arms:
        active_arms = sort_arms_canonical(set(raw_active_arms), active_order)
    else:
        present = {str(p.get("arm") or "") for p in ports if p.get("arm")}
        active_arms = sort_arms_canonical(present, active_order) if present else active_order

    active_set = set(raw.get("active_tiers") or V4_DEFAULT_TIERS)
    active_tiers = [t for t, _, _ in V4_TIERS if t in active_set] or list(V4_DEFAULT_TIERS)
    by_key = {(p["arm"], p["tier"]): p for p in ports}
    ts_cands = [int(p.get("ts_ns") or 0) for p in ports]
    ts_cands.extend(int(v.get("latest_ts_ns") or 0) for v in (raw.get("vaults_health") or ()))

    heatmap: list[dict[str, Any]] = []
    arms_meta: list[dict[str, Any]] = []
    for arm in active_arms:
        vdir, short, label, tr_on, univ_name, cyc_var = meta_for(arm)
        is_fort, is_tgt, is_tgt01, is_man = is_fortress_any(arm), is_target_any(arm), is_target01_any(arm), is_manual_any(arm)
        uses_ss, uses_dd, badge = uses_storm_shield_any(arm), uses_dir_drift_any(arm), arm_badge_any(arm)
        cells = []
        for tier in active_tiers:
            _, usd = _TIER_META_MAP[tier]
            p = by_key.get((arm, tier)) or {}
            tbps = int(p.get("target_bps") or (target_bps_any(arm, tier) or 0))
            cells.append({
                "tier": tier, "op_wallet_usd": round(float(p.get("op_wallet_usd", float(usd))), 4),
                "vault_locked_usd": round(float(p.get("vault_locked_usd", 0.0)), 4),
                "realized_net_usd": round(float(p.get("realized_net_usd", 0.0)), 4),
                "e_total_mtm_usd": round(float(p.get("e_total_mtm_usd", float(usd))), 4),
                "e_mtm_pct_w0": round(float(p.get("e_mtm_pct_w0", 0.0)), 4),
                "upnl_usd": round(float(p.get("upnl_usd", 0.0)), 4), "upnl_pct_cap": round(float(p.get("upnl_pct_cap", 0.0)), 4),
                "trades_closed": int(p.get("trades_closed", 0)), "win_rate_pct": round(float(p.get("win_rate_pct", 0.0)), 1),
                "active_slots": int(p.get("active_slots", 0)), "active_longs": int(p.get("active_longs", 0)), "active_shorts": int(p.get("active_shorts", 0)),
                "liquidations": int(p.get("liquidations", 0)), "drift_e8": int(p.get("max_abs_drift_e8", 0)),
                "cycle_state": str(p.get("cycle_state") or ("N/A (Ref)" if not cyc_var else ("TARGET_ARMED" if is_tgt else "LOCKED_24H"))),
                "cycle_op_gain_usd": round(float(p.get("cycle_op_gain_usd", 0.0)), 4), "liq_debt_usd": round(float(p.get("liq_debt_usd", 0.0)), 4),
                "babies_spared": int(p.get("babies_spared", 0)), "ratio_pct": round(float(p.get("ratio_pct", 0.0)), 2),
                "theta_pct": round(float(p.get("theta_pct", 0.0)), 2), "cycles_completed": int(p.get("cycles_completed", 0)),
                "vol_cap_vetoes": int(p.get("vol_cap_vetoes", 0)), "storm_shield_vetoes": int(p.get("storm_shield_vetoes", 0)),
                "dir_drift_vetoes": int(p.get("dir_drift_vetoes", 0)), "target_bps": tbps,
                "target_pct": round(tbps / 100.0, 2) if tbps > 0 else 0.0,
                "cycle_start_w_op_usd": round(float(p.get("cycle_start_w_op_usd", float(usd))), 4),
                "realizable_equity_usd": round(float(p.get("realizable_equity_usd", float(usd))), 4),
                "vault_swept_usd": round(float(p.get("vault_swept_usd", 0.0)), 4), "closed_positions": int(p.get("closed_positions", 0)),
                "manual_reserve_e8": int(p.get("manual_reserve_e8", 0)), "manual_reserve_usd": round(float(p.get("manual_reserve_usd", 0.0)), 4),
                "manual_win_mod5": int(p.get("manual_win_mod5", 0)),
                "is_fortress": is_fort, "is_target": is_tgt, "is_target01": is_tgt01, "is_manual": is_man,
                "uses_storm_shield": uses_ss, "uses_dir_drift": uses_dd, "arm_badge": badge,
            })
        heatmap.append({
            "arm": arm, "short": short, "label": label, "vault_dir": vdir, "cycle_variant": cyc_var,
            "is_fortress": is_fort, "is_target": is_tgt, "is_target01": is_tgt01, "is_manual": is_man,
            "uses_storm_shield": uses_ss, "uses_dir_drift": uses_dd, "arm_badge": badge, "cells": cells,
        })
        arms_meta.append({
            "arm": arm, "vault_dir": vdir, "short": short, "label": label,
            "treasury_enabled": tr_on, "universe_name": univ_name, "cycle_variant": cyc_var,
            "is_fortress": is_fort, "is_target": is_tgt, "is_target01": is_tgt01, "is_manual": is_man,
            "uses_storm_shield": uses_ss, "uses_dir_drift": uses_dd,
            "target_bps_by_tier": TARGET_BPS_BY_ARM.get(arm, {}), "arm_badge": badge, "symbols": list(universe_any(arm)),
        })

    out["portfolios"] = ports
    out["active_arms"] = active_arms
    out["active_tiers"] = active_tiers
    out["matrix_dims"] = {"arms": len(active_arms), "tiers": len(active_tiers), "portfolios": len(active_arms) * len(active_tiers)}
    out["uptime_secs"] = int(raw.get("uptime_secs") if raw.get("uptime_secs") is not None else round(float(raw.get("elapsed_h") or 0.0) * 3600.0))
    out["unlimited_runtime"] = bool(raw.get("unlimited_runtime", True))
    out["global_drain_mode"] = bool(raw.get("global_drain_mode", False))
    out["total_open_positions"] = int(raw.get("total_open_positions") if raw.get("total_open_positions") is not None else sum(int(p.get("active_slots", 0)) for p in ports))
    out["cycle_totals"] = compute_cycle_totals(ports, raw.get("cycle_totals"))
    out["m_cum"] = raw.get("m_cum_ref", M_CUM_V4)
    out["t_crit"] = raw.get("t_crit_ref", T_CRIT_V4)
    out["server_health"] = raw.get("health", {})
    out["universes"] = {a: list(universe_any(a)) for a in active_arms}
    out["arms_meta"] = arms_meta
    out["tiers_meta"] = [
        {"tier": t, "label": _TIER_META_MAP[t][0], "w0_usd": float(_TIER_META_MAP[t][1]), "w0_e8": _TIER_META_MAP[t][1] * E8}
        for t in active_tiers
    ]
    out["ts_ns"] = max(ts_cands, default=0)
    out["heatmap"] = heatmap
    return out


def _build_audit_json(raw: dict[str, Any]) -> dict[str, Any]:
    return {
        "classification": raw.get("classification"), "m_cum": raw.get("m_cum_ref", M_CUM_V4), "t_crit": raw.get("t_crit_ref", T_CRIT_V4),
        "m_cum_ref": raw.get("m_cum_ref", M_CUM_V4), "t_crit_ref": raw.get("t_crit_ref", T_CRIT_V4),
        "active_arms": raw.get("active_arms"), "active_tiers": raw.get("active_tiers"), "run_id": raw.get("run_id"),
        "status": raw.get("status"), "utc_now": raw.get("utc_now"), "events_processed": raw.get("events_processed"),
        "global_max_abs_drift_e8": raw.get("global_max_abs_drift_e8"), "vaults_health": raw.get("vaults_health"),
        "differentials": raw.get("differentials"), "goal_100_to_150": raw.get("goal_100_to_150"),
        "feeder_health": raw.get("feeder_health"), "post_close_summary": raw.get("post_close_summary"),
        "mid_e8_coverage": raw.get("mid_e8_coverage"), "l5_bv01_present": raw.get("l5_bv01_present"),
        "l5_bv01_total": raw.get("l5_bv01_total"), "rss_kib": raw.get("rss_kib"),
        "bg01_events": raw.get("bg01_events"), "bg01_1t": raw.get("bg01_1t"), "flight_bb": raw.get("flight_bb"),
        "summary_meta": {
            "mode": raw.get("mode"), "status": raw.get("status"), "run_id": raw.get("run_id"),
            "pulses": raw.get("pulses"), "pulse_seq": raw.get("pulse_seq"), "elapsed_h": raw.get("elapsed_h"),
            "target_h": raw.get("target_h"), "progress_pct": raw.get("progress_pct"),
            "uptime_secs": raw.get("uptime_secs"), "unlimited_runtime": raw.get("unlimited_runtime"),
            "global_drain_mode": raw.get("global_drain_mode"), "total_open_positions": raw.get("total_open_positions"),
            "cycle_totals": raw.get("cycle_totals"), "banner": raw.get("banner"),
        },
        "uptime_secs": raw.get("uptime_secs"), "unlimited_runtime": raw.get("unlimited_runtime"),
        "global_drain_mode": raw.get("global_drain_mode"), "total_open_positions": raw.get("total_open_positions"),
        "cycle_totals": raw.get("cycle_totals"),
        "server_health": raw.get("health"), "health": raw.get("health"),
    }


def make_observatory_handler(
    store: VaultObservatoryStore,
    klines_cache: KlinesCache,
    status_cache_ttl_s: float = 2.0,
    manual_cmd_dir: Any = None,
    live_matrix_path: Any = None,
) -> type[BaseHTTPRequestHandler]:
    """Create strict BaseHTTPRequestHandler bound to VaultObservatoryStore and KlinesCache with cached /api/status."""
    status_lock = threading.Lock()
    status_cache: dict[str, Any] = {"ts": 0.0, "sig": None, "body": b""}
    matrix_fb_cache: dict[tuple[Any, bool], tuple[bytes, bytes]] = {}
    ttl_s = max(0.0, float(status_cache_ttl_s))
    live_reader = LiveMatrixReader(
        Path(live_matrix_path) if live_matrix_path else None,
        vault_dir=getattr(store, "vault_dir", None),
    )

    def _build_status_payload() -> dict[str, Any]:
        payload = _enrich_status(store.get_audit_payload(), store=store)
        payload["manual_enabled"] = manual_cmd_dir is not None
        return payload

    def _get_status_bytes() -> bytes:
        now, sig = time.monotonic(), _status_disk_sig(store)
        with status_lock:
            if status_cache["body"] and ttl_s > 0.0 and (now - status_cache["ts"]) < ttl_s and status_cache["sig"] == sig:
                return status_cache["body"]
            body = _json_bytes(_build_status_payload())
            status_cache.update(ts=time.monotonic(), sig=_status_disk_sig(store), body=body)
            return body

    def _get_matrix_bytes(accept_gzip: bool) -> tuple[bytes, str]:
        man_on = manual_cmd_dir is not None
        if (live := live_reader.read_normalized(manual_enabled=man_on)) is not None:
            raw = _json_bytes(live)
            return (gzip.compress(raw, compresslevel=1), "gzip") if accept_gzip else (raw, "")
        now, sig = time.monotonic(), _status_disk_sig(store)
        with status_lock:
            if (hit := matrix_fb_cache.get((sig, man_on))) is not None:
                return (hit[1], "gzip") if accept_gzip else (hit[0], "")
            if status_cache["body"] and ttl_s > 0.0 and (now - status_cache["ts"]) < ttl_s and status_cache["sig"] == sig:
                payload = json.loads(status_cache["body"])
            else:
                payload = _build_status_payload()
                sig = _status_disk_sig(store)
                status_cache.update(ts=time.monotonic(), sig=sig, body=_json_bytes(payload))
            raw = _json_bytes(project_status_to_matrix(payload, manual_enabled=man_on))
            pair = (raw, gzip.compress(raw, compresslevel=1))
            if len(matrix_fb_cache) >= 4:
                matrix_fb_cache.clear()
            matrix_fb_cache[(sig, man_on)] = pair
            return (pair[1], "gzip") if accept_gzip else (pair[0], "")

    def _query_trades(arm_raw: str, qs: dict[str, list[str]], lim: int, off: int) -> dict[str, Any]:
        return store.get_arm_trades(
            arm_raw, _qstr(qs, "tier"),
            limit=lim, offset=off,
            symbol=_qstr(qs, "symbol"), reason=_qstr(qs, "reason"),
            exit_reason=_qstr(qs, "exit_reason"), side=_qstr(qs, "side"),
            pnl=_qstr(qs, "pnl"), stub=_qstr(qs, "stub"),
            sort_by=_qstr(qs, "sort_by", "ts"), sort_dir=_qstr(qs, "sort_dir", "desc"),
        )

    class ObservatoryHandler(BaseHTTPRequestHandler):
        def _send(self, code: int, ctype: str, body: bytes, content_encoding: str = "") -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            if content_encoding:
                self.send_header("Content-Encoding", content_encoding)
                self.send_header("Vary", "Accept-Encoding")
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
                if path in ("/matrix", "/matrix/"):
                    self._send(200, "text/html; charset=utf-8", render_matrix_html().encode("utf-8"))
                    return
                if path in ("/legacy", "/legacy/"):
                    self._send(200, "text/html; charset=utf-8", render_legacy_html().encode("utf-8"))
                    return
                if path == "/health":
                    self._send_json(200, {"ok": True})
                    return
                if path == "/api/status":
                    self._send(200, "application/json; charset=utf-8", _get_status_bytes())
                    return
                if path == "/api/matrix":
                    ae = str(self.headers.get("Accept-Encoding") or "").lower()
                    body, enc = _get_matrix_bytes("gzip" in ae)
                    self._send(200, "application/json; charset=utf-8", body, content_encoding=enc)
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
                            res = _query_trades(arm_raw, qs, _qint(qs, "limit", 100), _qint(qs, "offset", 0))
                            res["vault_dir"] = store.vault_dir_for(res["arm"])
                            res["total"] = res["total_matched"]
                            self._send_json(200, res)
                            return
                        if sub == "events":
                            res = store.get_arm_events(
                                arm_raw, _qstr(qs, "tier"),
                                limit=_qint(qs, "limit", 100), event_type=_qstr(qs, "event_type"),
                            )
                            res["vault_dir"] = store.vault_dir_for(res["arm"])
                            res["total"] = res["total_matched"]
                            self._send_json(200, res)
                            return
                        if sub == "fifo":
                            res = store.get_arm_fifo_curve(arm_raw)
                            res["vault_dir"] = store.vault_dir_for(res["arm"])
                            res["scales"] = res["tiers"]
                            self._send_json(200, res)
                            return
                    self._send_json(404, {"error": "Not Found"})
                    return
                if path == "/api/klines":
                    res = klines_cache.get_klines(
                        symbol=_qstr(qs, "symbol"), interval=_qstr(qs, "interval", "5m"),
                        arm=_qstr(qs, "arm"), tier=_qstr(qs, "tier"), limit=_qint(qs, "limit", 120),
                    )
                    self._send_json(200, res)
                    return
                if path == "/api/trades":
                    page = max(1, _qint(qs, "page", 1))
                    page_sz = _qint(qs, "page_size", _qint(qs, "limit", 100))
                    lim = min(max(1, page_sz), 1000)
                    off = max(0, _qint(qs, "offset", (page - 1) * lim))
                    res = _query_trades(_qstr(qs, "arm"), qs, lim, off)
                    tot = res["total_matched"]
                    items = res["items"]
                    res["vault_dir"] = store.vault_dir_for(res["arm"])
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

        def do_POST(self) -> None:
            path = urlparse(self.path).path
            if path not in (
                "/api/manual/close-position", "/api/manual/close-cycle",
                "/api/manual/set-target", "/api/system/drain-mode",
            ):
                self._send_json(404, {"error": "Not Found"})
                return
            try:
                clen = int(self.headers.get("Content-Length", "0"))
            except (TypeError, ValueError):
                self._send_json(400, {"ok": False, "error": "invalid_content_length", "detail": "invalid Content-Length"})
                return
            if clen < 0 or clen > MAX_MANUAL_BODY_BYTES:
                self._send_json(400, {"ok": False, "error": "body_too_large", "detail": f"body exceeds {MAX_MANUAL_BODY_BYTES} bytes"})
                return
            raw_body = self.rfile.read(clen) if clen > 0 else b""
            vault_dir = getattr(store, "vault_dir", None)
            try:
                code, payload = enqueue_manual_command(path, raw_body, manual_cmd_dir, vault_dir)
                self._send_json(code, payload)
            except ManualCmdError as exc:
                self._send_json(exc.status, {"ok": False, "error": exc.code, "detail": exc.detail})

        def log_message(self, format: str, *args: Any) -> None:
            return

    ObservatoryHandler.live_reader = live_reader
    return ObservatoryHandler
