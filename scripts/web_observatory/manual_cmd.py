"""Strict atomic manual-command queue writer for manual Observatory arms (M3Manual, M5Manual, M4Manual)."""

from __future__ import annotations

import json
import os
import re
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Optional

MAX_MANUAL_BODY_BYTES = 4096
MANUAL_ARM_NAME = "M4Manual"
MANUAL_ARM_NAMES = frozenset({"M3Manual", "M5Manual", "M4Manual"})
_SYM_RE = re.compile(r"^[A-Z0-9]{4,20}$")
_TIER_RE = re.compile(r"^(?:Tier)?([1-9][0-9]{1,5})$")
VALID_TIERS = frozenset({"Tier100", "Tier200", "Tier1000", "Tier2000"})
_SIDES = {"long": "Long", "short": "Short"}
MAX_TARGET_BPS = 590
_POS_ALLOWED_KEYS = frozenset({"arm", "tier", "symbol", "side", "trade_id", "cmd_id"})
_CYC_ALLOWED_KEYS = frozenset({"arm", "tier", "cmd_id"})
_TARGET_ALLOWED_KEYS = frozenset({"arm", "tier", "target_bps", "cmd_id"})
_DRAIN_ALLOWED_KEYS = frozenset({"enabled", "cmd_id"})

_ID_LOCK = threading.Lock()
_LAST_MS = 0
_SEQ = 0


class ManualCmdError(ValueError):
    """Structured error mapped directly to an HTTP response status code."""

    def __init__(self, status: int, code: str, detail: str) -> None:
        super().__init__(detail)
        self.status = status
        self.code = code
        self.detail = detail


def next_cmd_id() -> str:
    """Generates a strictly monotonic 18-digit command ID string safe for u64 and filenames."""
    global _LAST_MS, _SEQ
    with _ID_LOCK:
        now_ms = int(time.time() * 1000)
        if now_ms <= _LAST_MS:
            _SEQ += 1
            if _SEQ >= 100_000:
                _LAST_MS += 1
                _SEQ = 0
        else:
            _LAST_MS = now_ms
            _SEQ = 1
        return f"{_LAST_MS:013d}{_SEQ:05d}"


def _is_inside_dir(candidate: Path, parent: Path) -> bool:
    cand_real = os.path.realpath(str(candidate))
    par_real = os.path.realpath(str(parent))
    try:
        return os.path.commonpath([cand_real, par_real]) == par_real
    except ValueError:
        return False


def _validate_tier(raw: Any) -> str:
    if not isinstance(raw, str):
        raise ManualCmdError(400, "invalid_tier", "tier must be a string such as 'Tier200'")
    m = _TIER_RE.match(raw.strip())
    if not m:
        raise ManualCmdError(400, "invalid_tier", f"unsupported tier: {raw!r}")
    tier = f"Tier{int(m.group(1))}"
    if tier not in VALID_TIERS:
        raise ManualCmdError(400, "invalid_tier", f"unsupported tier: {raw!r}")
    return tier


def _validate_arm(raw: Any) -> str:
    if not isinstance(raw, str) or raw not in MANUAL_ARM_NAMES:
        raise ManualCmdError(
            400,
            "arm_not_manual",
            "manual commands are strictly restricted to M3Manual, M5Manual, or M4Manual",
        )
    return raw


def _validate_cmd_id(raw: Any) -> str:
    if raw is None:
        return next_cmd_id()
    if isinstance(raw, bool):
        raise ManualCmdError(400, "invalid_cmd_id", "cmd_id must be a non-empty string or positive integer")
    if isinstance(raw, int):
        if raw <= 0 or raw >= 2**64:
            raise ManualCmdError(400, "invalid_cmd_id", "integer cmd_id out of u64 bounds")
        return str(raw)
    if isinstance(raw, str):
        cleaned = raw.strip()
        if not cleaned or len(cleaned) > 48 or not re.match(r"^[A-Za-z0-9_-]{1,48}$", cleaned):
            raise ManualCmdError(400, "invalid_cmd_id", "cmd_id contains invalid characters")
        return cleaned
    raise ManualCmdError(400, "invalid_cmd_id", "unsupported cmd_id type")


def validate_set_target_payload(payload: Any) -> dict[str, Any]:
    """Validates SetManualTarget JSON for manual arms (0 = OFF, 1..=590 bps)."""
    if not isinstance(payload, dict):
        raise ManualCmdError(400, "invalid_json", "request body must be a JSON object")
    extra = set(payload.keys()) - _TARGET_ALLOWED_KEYS
    if extra:
        raise ManualCmdError(400, "unexpected_fields", f"unexpected fields: {sorted(extra)}")
    arm = _validate_arm(payload.get("arm"))
    tier = _validate_tier(payload.get("tier"))
    cmd_id = _validate_cmd_id(payload.get("cmd_id"))
    raw_bps = payload.get("target_bps")
    if isinstance(raw_bps, bool) or not isinstance(raw_bps, int) or raw_bps < 0 or raw_bps > MAX_TARGET_BPS:
        raise ManualCmdError(400, "invalid_target_bps", f"target_bps must be integer in 0..={MAX_TARGET_BPS}")
    return {
        "cmd_id": cmd_id,
        "op": "set_target",
        "action": "SetManualTarget",
        "arm": arm,
        "tier": tier,
        "target_bps": raw_bps,
        "ts_ms": int(time.time() * 1000),
    }


def validate_global_drain_payload(payload: Any) -> dict[str, Any]:
    """Validates global SetGlobalDrain JSON (enabled: strict bool across all 64 portfolios)."""
    if not isinstance(payload, dict):
        raise ManualCmdError(400, "invalid_json", "request body must be a JSON object")
    extra = set(payload.keys()) - _DRAIN_ALLOWED_KEYS
    if extra:
        raise ManualCmdError(400, "unexpected_fields", f"unexpected fields: {sorted(extra)}")
    cmd_id = _validate_cmd_id(payload.get("cmd_id"))
    enabled = payload.get("enabled")
    if not isinstance(enabled, bool):
        raise ManualCmdError(400, "invalid_enabled_bool", "enabled must be a strict JSON boolean (true or false)")
    return {
        "cmd_id": cmd_id,
        "op": "set_global_drain",
        "action": "SetGlobalDrain",
        "enabled": enabled,
        "ts_ms": int(time.time() * 1000),
    }


def validate_manual_payload(endpoint: str, payload: Any) -> dict[str, Any]:
    """Validates request JSON for /api/manual/* and /api/system/drain-mode."""
    if endpoint == "/api/manual/set-target":
        return validate_set_target_payload(payload)
    if endpoint == "/api/system/drain-mode":
        return validate_global_drain_payload(payload)
    if not isinstance(payload, dict):
        raise ManualCmdError(400, "invalid_json", "request body must be a JSON object")
    arm = _validate_arm(payload.get("arm"))
    tier = _validate_tier(payload.get("tier"))
    cmd_id = _validate_cmd_id(payload.get("cmd_id"))
    if endpoint == "/api/manual/close-cycle":
        extra = set(payload.keys()) - _CYC_ALLOWED_KEYS
        if extra:
            raise ManualCmdError(400, "unexpected_fields", f"unexpected fields: {sorted(extra)}")
        return {
            "cmd_id": cmd_id,
            "action": "ManualCycleFlush",
            "arm": arm,
            "tier": tier,
            "ts_ms": int(time.time() * 1000),
        }
    if endpoint == "/api/manual/close-position":
        extra = set(payload.keys()) - _POS_ALLOWED_KEYS
        if extra:
            raise ManualCmdError(400, "unexpected_fields", f"unexpected fields: {sorted(extra)}")
        sym_raw = payload.get("symbol")
        if not isinstance(sym_raw, str) or not _SYM_RE.match(sym_raw.strip()):
            raise ManualCmdError(400, "invalid_symbol", "symbol must match ^[A-Z0-9]{4,20}$")
        side_raw = payload.get("side")
        side = _SIDES.get(side_raw.strip().lower()) if isinstance(side_raw, str) else None
        if side is None:
            raise ManualCmdError(400, "invalid_side", "side must be 'Long' or 'Short'")
        tid_raw = payload.get("trade_id")
        if tid_raw is not None:
            if isinstance(tid_raw, bool) or not isinstance(tid_raw, int) or tid_raw < 0:
                raise ManualCmdError(400, "invalid_trade_id", "trade_id must be a non-negative integer")
        out: dict[str, Any] = {
            "cmd_id": cmd_id,
            "action": "ManualPositionClose",
            "arm": arm,
            "tier": tier,
            "symbol": sym_raw.strip(),
            "side": side,
            "ts_ms": int(time.time() * 1000),
        }
        if tid_raw is not None:
            out["trade_id"] = tid_raw
        return out
    raise ManualCmdError(404, "unknown_endpoint", f"unknown manual endpoint: {endpoint}")


def write_manual_command_atomic(
    cmd_dir: Path,
    vault_dir: Optional[Path],
    command: dict[str, Any],
) -> Path:
    """Atomically writes <cmd_id>.json via mkstemp + fsync + os.replace outside vault_dir."""
    if vault_dir is not None and _is_inside_dir(cmd_dir, vault_dir):
        raise ManualCmdError(400, "unsafe_cmd_dir", "manual_cmd_dir must not reside inside vault_dir")
    cmd_id = str(command["cmd_id"])
    final_path = cmd_dir / f"{cmd_id}.json"
    encoded = (json.dumps(command, separators=(",", ":"), sort_keys=True) + "\n").encode("utf-8")
    try:
        cmd_dir.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix=f".{cmd_id}_", suffix=".tmp", dir=str(cmd_dir))
    except OSError as exc:
        raise ManualCmdError(500, "queue_write_failed", f"failed creating command temp file: {exc}") from exc
    tmp_path = Path(tmp_name)
    try:
        try:
            fh = os.fdopen(fd, "wb")
        except BaseException:
            os.close(fd)
            raise
        with fh:
            fh.write(encoded)
            fh.flush()
            os.fsync(fh.fileno())
        for attempt in range(4):
            try:
                os.replace(tmp_path, final_path)
                break
            except PermissionError:
                if attempt >= 3:
                    raise
                time.sleep(0.01 * (attempt + 1))
    except BaseException as exc:
        tmp_path.unlink(missing_ok=True)
        if isinstance(exc, OSError):
            raise ManualCmdError(500, "queue_write_failed", f"failed writing command file: {exc}") from exc
        raise
    return final_path


def enqueue_set_target(
    cmd_dir: Optional[Path],
    arm: Any,
    tier: Any,
    target_bps: Any,
    vault_dir: Optional[Path] = None,
    cmd_id: Any = None,
) -> tuple[int, dict[str, Any]]:
    """Validates and enqueues atomic SetManualTarget command for manual arms."""
    if cmd_dir is None:
        raise ManualCmdError(503, "manual_disabled", "--manual-cmd-dir is not configured")
    payload: dict[str, Any] = {"arm": arm, "tier": tier, "target_bps": target_bps}
    if cmd_id is not None:
        payload["cmd_id"] = cmd_id
    cmd = validate_set_target_payload(payload)
    write_manual_command_atomic(cmd_dir, vault_dir, cmd)
    return 202, {
        "ok": True,
        "cmd_id": cmd["cmd_id"],
        "op": "set_target",
        "action": cmd["action"],
        "arm": cmd["arm"],
        "tier": cmd["tier"],
        "target_bps": cmd["target_bps"],
    }


def enqueue_global_drain(
    cmd_dir: Optional[Path],
    enabled: Any,
    vault_dir: Optional[Path] = None,
    cmd_id: Any = None,
) -> tuple[int, dict[str, Any]]:
    """Validates and enqueues atomic global SetGlobalDrain MODE-DRAIN command."""
    if cmd_dir is None:
        raise ManualCmdError(503, "manual_disabled", "--manual-cmd-dir is not configured")
    payload: dict[str, Any] = {"enabled": enabled}
    if cmd_id is not None:
        payload["cmd_id"] = cmd_id
    cmd = validate_global_drain_payload(payload)
    write_manual_command_atomic(cmd_dir, vault_dir, cmd)
    return 202, {
        "ok": True,
        "cmd_id": cmd["cmd_id"],
        "op": "set_global_drain",
        "action": cmd["action"],
        "enabled": cmd["enabled"],
    }


def enqueue_manual_command(
    endpoint: str,
    raw_body: bytes,
    manual_cmd_dir: Optional[Path],
    vault_dir: Optional[Path] = None,
) -> tuple[int, dict[str, Any]]:
    """Validates HTTP request body and enqueues one atomic command."""
    if manual_cmd_dir is None:
        raise ManualCmdError(503, "manual_disabled", "--manual-cmd-dir is not configured")
    if len(raw_body) > MAX_MANUAL_BODY_BYTES:
        raise ManualCmdError(400, "body_too_large", f"body exceeds {MAX_MANUAL_BODY_BYTES} bytes")
    if not raw_body:
        raise ManualCmdError(400, "empty_body", "request body cannot be empty")
    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ManualCmdError(400, "invalid_json", f"malformed JSON body: {exc}") from exc
    cmd = validate_manual_payload(endpoint, payload)
    write_manual_command_atomic(manual_cmd_dir, vault_dir, cmd)
    res: dict[str, Any] = {"ok": True, "cmd_id": cmd["cmd_id"], "action": cmd["action"]}
    if "op" in cmd:
        res["op"] = cmd["op"]
    if "arm" in cmd:
        res["arm"] = cmd["arm"]
    if "tier" in cmd:
        res["tier"] = cmd["tier"]
    if "target_bps" in cmd:
        res["target_bps"] = cmd["target_bps"]
    if "enabled" in cmd:
        res["enabled"] = cmd["enabled"]
    return 202, res
