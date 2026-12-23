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

from .klines_cache import KlinesCache
from .live_matrix_reader import LiveMatrixReader, project_status_to_matrix
from .manual_cmd import MAX_MANUAL_BODY_BYTES, ManualCmdError, enqueue_manual_command
from .status_enricher import _build_audit_json, _enrich_status
from .ui_matrix import render_matrix_html
from .ui_templates import render_dashboard_html, render_legacy_html
from .vault_store import VaultObservatoryStore


def _store_attr(store: Any, name: str) -> Any:
    if store is None:
        return None
    if isinstance(store, VaultObservatoryStore):
        return {"vault_dir": store.vault_dir, "summary_path": store.summary_path, "events_path": store.events_path}.get(name)
    try:
        ns: dict[str, Any] | None = vars(store)
    except TypeError:
        ns = None
    if ns is not None and name in ns:
        return ns[name]
    for cls in type(store).__mro__:
        if name in cls.__dict__:
            val = cls.__dict__[name]
            return val.__get__(store, type(store)) if hasattr(val, "__get__") else val
    return None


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
    vd = _store_attr(store, "vault_dir")
    if vd is not None:
        return (_file_sig(vd / "latest_state.json"), _file_sig(vd / "summary_all.json"))
    return (_file_sig(_store_attr(store, "summary_path")), _file_sig(_store_attr(store, "events_path")))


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
        vault_dir=_store_attr(store, "vault_dir"),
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
                return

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
            vault_dir = _store_attr(store, "vault_dir")
            try:
                code, payload = enqueue_manual_command(path, raw_body, manual_cmd_dir, vault_dir)
                self._send_json(code, payload)
            except ManualCmdError as exc:
                self._send_json(exc.status, {"ok": False, "error": exc.code, "detail": exc.detail})

        def log_message(self, format: str, *args: Any) -> None:
            return

    ObservatoryHandler.live_reader = live_reader
    return ObservatoryHandler
