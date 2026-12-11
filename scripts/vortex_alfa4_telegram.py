#!/usr/bin/env python3
"""Dedicated anti-spam Telegram notifier for VORTEX-ALFA-4 (9 isolated Cycle-Flush/Ref vaults).

Pure Python 3 stdlib (zero external dependencies).
Reads TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID exclusively from process environment
variables (never from files or hardcoded literals, and never prints secrets).
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import re
import signal
import sys
import tempfile
import time
from typing import Any, Callable
import urllib.error
import urllib.request

DEFAULT_TAG = "🧬 [VORTEX-ALFA-4 | CICLOS $0]"
DEFAULT_VAULT_DIR = "data_local/vault_v4_168h"
DEFAULT_STATE_FILE = "data_local/v4_tg_state.json"
DEFAULT_HEARTBEAT_SECS = 14400.0
DEFAULT_POLL_SECS = 2.0
DEFAULT_TP_TIER = "Micro64"

SCALE_E8 = 100_000_000
E8_F = 100_000_000.0
MICRO64_W0_E8 = 64 * SCALE_E8
TARGET_95_E8 = 95 * SCALE_E8
MAX_TELEGRAM_CHARS = 4096
MAX_SEEN_CRITICAL_KEYS = 8192
PRUNE_EMG_DEDUP_WINDOW_NS = 15_000_000_000
NORMAL_TRADE_EXIT_REASONS: frozenset[str] = frozenset({"TakeProfitSv", "BreakevenDecay"})

V4_ARMS: tuple[tuple[str, str, str, bool, str], ...] = (
    ("M3Ref", "M3_Ref", "M3R", True, ""),
    ("M1Ref", "M1_Ref", "M1R", True, ""),
    ("M1CycleV1", "M1_CycleV1", "M1V1", False, "V1"),
    ("M1CycleV2", "M1_CycleV2", "M1V2", False, "V2"),
    ("M1CycleV3", "M1_CycleV3", "M1V3", False, "V3"),
    ("M4Ref", "M4_Ref", "M4R", True, ""),
    ("M4CycleV1", "M4_CycleV1", "M4V1", False, "V1"),
    ("M4CycleV2", "M4_CycleV2", "M4V2", False, "V2"),
    ("M4CycleV3", "M4_CycleV3", "M4V3", False, "V3"),
)

ARM_META: dict[str, tuple[str, str, bool, str]] = {
    arm: (vdir, short, is_ref, cv) for arm, vdir, short, is_ref, cv in V4_ARMS
}
VAULT_DIR_BY_ARM: dict[str, str] = {arm: vdir for arm, vdir, _, _, _ in V4_ARMS}
ARM_SHORT: dict[str, str] = {arm: short for arm, _, short, _, _ in V4_ARMS}
REF_ARMS: frozenset[str] = frozenset(arm for arm, _, _, is_ref, _ in V4_ARMS if is_ref)
V3_ARMS: frozenset[str] = frozenset(arm for arm, _, _, _, cv in V4_ARMS if cv == "V3")

CYCLE_DIFF_GROUPS: tuple[tuple[str, tuple[tuple[str, str, str], ...]], ...] = (
    (
        "dM1",
        (
            ("M1CycleV1-M1Ref", "M1CycleV1", "M1Ref"),
            ("M1CycleV2-M1Ref", "M1CycleV2", "M1Ref"),
            ("M1CycleV3-M1Ref", "M1CycleV3", "M1Ref"),
        ),
    ),
    (
        "dM4",
        (
            ("M4CycleV1-M4Ref", "M4CycleV1", "M4Ref"),
            ("M4CycleV2-M4Ref", "M4CycleV2", "M4Ref"),
            ("M4CycleV3-M4Ref", "M4CycleV3", "M4Ref"),
        ),
    ),
)

_RUST_ARM_TOKENS: dict[str, str] = {
    "M3Ref": "M3_REF",
    "M1Ref": "M1_REF",
    "M1CycleV1": "M1_CYCLE_V1",
    "M1CycleV2": "M1_CYCLE_V2",
    "M1CycleV3": "M1_CYCLE_V3",
    "M4Ref": "M4_REF",
    "M4CycleV1": "M4_CYCLE_V1",
    "M4CycleV2": "M4_CYCLE_V2",
    "M4CycleV3": "M4_CYCLE_V3",
}

ARM_ALIASES: dict[str, str] = {}
for _arm, _vdir, _short, _ref, _cv in V4_ARMS:
    for _tok in (_arm, _vdir, _short, _RUST_ARM_TOKENS[_arm]):
        ARM_ALIASES[_tok] = _arm
        ARM_ALIASES[_tok.upper().replace("_", "").replace("-", "").replace(" ", "")] = _arm

TIER_ORDER: dict[str, int] = {
    "Micro64": 64,
    "Tier200": 200,
    "Tier500": 500,
    "Tier1000": 1000,
    "Control2000": 2000,
}

TIER_LABELS: dict[str, str] = {
    "Micro64": "$64",
    "Tier200": "$200",
    "Tier500": "$500",
    "Tier1000": "$1,000",
    "Control2000": "$2,000",
}

_TIER_ALIASES: dict[str, str] = {
    "micro64": "Micro64",
    "tier64": "Micro64",
    "64": "Micro64",
    "tier200": "Tier200",
    "200": "Tier200",
    "tier500": "Tier500",
    "500": "Tier500",
    "tier1000": "Tier1000",
    "1000": "Tier1000",
    "control2000": "Control2000",
    "tier2000": "Control2000",
    "2000": "Control2000",
}

_SECRET_URL_RE = re.compile(r"bot\d+:[A-Za-z0-9_-]{8,}")


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconf = getattr(stream, "reconfigure", None)
        if callable(reconf):
            try:
                reconf(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass


def _i(val: Any, default: int = 0) -> int:
    try:
        return int(val) if val is not None else default
    except (TypeError, ValueError):
        return default


def _f(val: Any, default: float = 0.0) -> float:
    try:
        x = float(val) if val is not None else default
        return x if x == x and x not in (float("inf"), float("-inf")) else default
    except (TypeError, ValueError):
        return default


def norm_arm(raw: Any) -> str:
    """Normalize a V4 arm identifier into canonical PascalCase (or '' if unknown)."""
    s = str(raw or "").strip()
    if not s:
        return ""
    if s in ARM_ALIASES:
        return ARM_ALIASES[s]
    comp = s.upper().replace("_", "").replace("-", "").replace(" ", "")
    return ARM_ALIASES.get(comp, "")


def format_arm_label(raw: Any) -> str:
    """Return human-readable label like 'M1V3 | M1CycleV3'."""
    arm = norm_arm(raw)
    if not arm:
        return str(raw or "-")
    short = ARM_SHORT.get(arm, arm)
    return arm if short == arm else f"{short} | {arm}"


def norm_tier(raw: Any) -> str:
    """Normalize a V4 capital tier name ('Micro64', 'Tier500', 'Control2000', etc.)."""
    s = str(raw or "").strip()
    if not s:
        return ""
    comp = s.lower().replace("$", "").replace(",", "").replace("_", "").replace("-", "").replace(" ", "")
    if comp == "all":
        return "ALL"
    if comp in _TIER_ALIASES:
        return _TIER_ALIASES[comp]
    num = comp[4:] if comp.startswith("tier") else comp
    if num.isdigit() and int(num) > 0:
        n = int(num)
        if n == 64:
            return "Micro64"
        if n == 2000:
            return "Control2000"
        return f"Tier{n}"
    return s


def tier_sort_key(tier: str) -> tuple[int, str]:
    norm = norm_tier(tier)
    if norm in TIER_ORDER:
        return (TIER_ORDER[norm], norm)
    if norm.startswith("Tier") and norm[4:].isdigit():
        return (int(norm[4:]), norm)
    return (10**9, norm)


def tier_w0_e8(tier: str) -> int:
    w0_usd, _ = tier_sort_key(tier)
    return (w0_usd if w0_usd < 10**9 else 64) * SCALE_E8


def format_tier_label(tier: str) -> str:
    norm = norm_tier(tier)
    if norm in TIER_LABELS:
        return TIER_LABELS[norm]
    if norm.startswith("Tier") and norm[4:].isdigit():
        return f"${int(norm[4:]):,}"
    return norm or str(tier)


def parse_tier_filter(raw: str) -> set[str]:
    """Return normalized tier filter set; empty set means ALL active tiers."""
    tokens = [norm_tier(tok) for tok in str(raw or "").split(",") if tok.strip()]
    if not tokens or any(t.upper() == "ALL" for t in tokens):
        return set()
    return {t for t in tokens if t}


def parse_arm_set(raw: str) -> set[str]:
    """Parse CSV arm list or 'ALL'/'*' into canonical V4 arm names."""
    out: set[str] = set()
    for tok in str(raw or "").split(","):
        s = tok.strip()
        if not s:
            continue
        if s.upper() in ("ALL", "*"):
            return {arm for arm, *_ in V4_ARMS}
        arm = norm_arm(s)
        if arm:
            out.add(arm)
    return out


def fmt_usd(e8: Any, dec: int = 4) -> str:
    val = _i(e8) / E8_F
    if val < 0:
        return f"-${abs(val):,.{dec}f}"
    return f"${val:,.{dec}f}"


def fmt_usd_signed(e8: Any, dec: int = 4) -> str:
    val = _i(e8) / E8_F
    sign = "+" if val > 0 else ("-" if val < 0 else "")
    return f"{sign}${abs(val):,.{dec}f}"


def fmt_usd_signed_plus(e8: Any, dec: int = 4) -> str:
    val = _i(e8) / E8_F
    if abs(val) < (0.5 * (10.0**-dec)):
        return f"+${0.0:,.{dec}f}"
    sign = "+" if val >= 0 else "-"
    return f"{sign}${abs(val):,.{dec}f}"


def _fmt_pct_signed(pct: float) -> str:
    val = float(pct)
    if abs(val) < 0.005:
        val = 0.0
    return f"{val:+.2f}%"


def extract_hold_secs(trade: dict[str, Any]) -> float:
    if trade.get("hold_secs") is not None:
        return _f(trade.get("hold_secs"))
    return _f(trade.get("hold_ns")) / 1e9


def extract_fees_e8(trade: dict[str, Any]) -> int:
    if trade.get("fees_e8") is not None:
        return _i(trade.get("fees_e8"))
    return _i(trade.get("fee_in_e8")) + _i(trade.get("fee_out_e8"))


def fmt_px(e8: Any) -> str:
    v = _i(e8) / E8_F
    av = abs(v)
    if av >= 1000.0:
        return f"{v:.2f}"
    if av >= 10.0:
        return f"{v:.3f}"
    if av >= 1.0:
        return f"{v:.4f}"
    if av >= 0.05:
        return f"{v:.5f}"
    return f"{v:.6f}"


def redact_secrets(text: str, token: str = "", chat_id: str = "") -> str:
    """Scrub Telegram bot token, chat_id, and bot<id>:<secret> patterns from logs."""
    out = str(text or "")
    if token:
        out = out.replace(f"bot{token}", "bot<REDACTED>").replace(token, "<REDACTED>")
    if chat_id and len(chat_id) >= 4:
        out = out.replace(chat_id, "<REDACTED_CHAT>")
    return _SECRET_URL_RE.sub("bot<REDACTED>", out)


def chunk_message(text: str, max_chars: int = MAX_TELEGRAM_CHARS) -> list[str]:
    """Split long text on line boundaries keeping every chunk <= max_chars."""
    if len(text) <= max_chars:
        return [text]
    chunks: list[str] = []
    cur: list[str] = []
    cur_len = 0
    for line in text.splitlines():
        if len(line) > max_chars:
            if cur:
                chunks.append("\n".join(cur))
                cur, cur_len = [], 0
            for idx in range(0, len(line), max_chars):
                chunks.append(line[idx : idx + max_chars])
            continue
        add_len = len(line) + (1 if cur else 0)
        if cur_len + add_len > max_chars:
            chunks.append("\n".join(cur))
            cur, cur_len = [line], len(line)
        else:
            cur.append(line)
            cur_len += add_len
    if cur:
        chunks.append("\n".join(cur))
    return chunks or [""]


def compute_portfolio_mtm_e8(
    snap: dict[str, Any],
    reg_tr: dict[str, Any] | None = None,
    sum_tr: dict[str, Any] | None = None,
) -> tuple[int, int, int, int]:
    """Return (op_wallet_e8, upnl_e8, vault_locked_e8, e_total_mtm_e8) without double-counting."""
    op_raw = snap.get("wallet_e8")
    if op_raw is None and reg_tr is not None:
        op_raw = reg_tr.get("wallet_e8")
    op_wallet_e8 = _i(op_raw)

    upnl_raw = snap.get("unrealized_pnl_e8")
    if upnl_raw is None:
        upnl_raw = snap.get("upnl_e8")
    if upnl_raw is None and reg_tr is not None:
        upnl_raw = reg_tr.get("upnl_e8") if reg_tr.get("upnl_e8") is not None else reg_tr.get("unrealized_pnl_e8")
    upnl_e8 = _i(upnl_raw)

    cf = snap.get("cycle_flush")
    if not isinstance(cf, dict):
        cf = (reg_tr or {}).get("cycle_flush") if isinstance((reg_tr or {}).get("cycle_flush"), dict) else None
    if not isinstance(cf, dict):
        cf = (sum_tr or {}).get("cycle_flush") if isinstance((sum_tr or {}).get("cycle_flush"), dict) else None

    vl_raw: Any = None
    for cand in (
        (cf or {}).get("vault_locked_e8"),
        snap.get("vault_locked_e8"),
        (sum_tr or {}).get("vault_locked_e8"),
        (reg_tr or {}).get("vault_locked_e8"),
    ):
        if cand is not None:
            vl_raw = cand
            break

    if vl_raw is not None:
        vault_locked_e8 = _i(vl_raw)
    elif snap.get("equity_mtm_e8") is not None:
        vault_locked_e8 = max(0, _i(snap.get("equity_mtm_e8")) - op_wallet_e8 - upnl_e8)
    else:
        vault_locked_e8 = 0

    e_total_mtm_e8 = op_wallet_e8 + upnl_e8 + vault_locked_e8
    return op_wallet_e8, upnl_e8, vault_locked_e8, e_total_mtm_e8


@dataclass
class NotifierState:
    """Atomic persistent cursor, V3 FSM state, and anti-duplicate registry."""

    version: int = 4
    file_offsets: dict[str, int] = field(default_factory=dict)
    file_inodes: dict[str, int] = field(default_factory=dict)
    seen_critical_keys: list[str] = field(default_factory=list)
    recent_prune_emg_ts: dict[str, int] = field(default_factory=dict)
    v3_states: dict[str, dict[str, Any]] = field(default_factory=dict)
    hit_95_arms: list[str] = field(default_factory=list)
    last_heartbeat_ts: float = 0.0
    eof_run_id: str = ""
    _seen_set: set[str] = field(default_factory=set, init=False, repr=False)

    def __post_init__(self) -> None:
        self.seen_critical_keys = list(dict.fromkeys(self.seen_critical_keys))[-MAX_SEEN_CRITICAL_KEYS:]
        self._seen_set = set(self.seen_critical_keys)
        self.hit_95_arms = list(dict.fromkeys(self.hit_95_arms))

    def has_key(self, key: str) -> bool:
        return key in self._seen_set

    def mark_key(self, key: str) -> None:
        if key in self._seen_set:
            return
        self.seen_critical_keys.append(key)
        self._seen_set.add(key)
        if len(self.seen_critical_keys) > MAX_SEEN_CRITICAL_KEYS:
            drop = len(self.seen_critical_keys) - MAX_SEEN_CRITICAL_KEYS
            removed = self.seen_critical_keys[:drop]
            self.seen_critical_keys = self.seen_critical_keys[drop:]
            for k in removed:
                if k not in self.seen_critical_keys:
                    self._seen_set.discard(k)

    def is_recent_prune_emg(self, key: str, ts_ns: int) -> bool:
        prev = self.recent_prune_emg_ts.get(key)
        if prev is None:
            return False
        if ts_ns <= 0 or prev <= 0:
            return True
        return abs(ts_ns - prev) <= PRUNE_EMG_DEDUP_WINDOW_NS

    def note_prune_emg(self, key: str, ts_ns: int) -> None:
        self.recent_prune_emg_ts[key] = ts_ns
        if len(self.recent_prune_emg_ts) > 512:
            oldest = sorted(self.recent_prune_emg_ts.items(), key=lambda kv: kv[1])[:128]
            for k, _ in oldest:
                self.recent_prune_emg_ts.pop(k, None)

    def has_hit_95(self, arm: str) -> bool:
        return arm in self.hit_95_arms

    def mark_hit_95(self, arm: str) -> None:
        if arm and arm not in self.hit_95_arms:
            self.hit_95_arms.append(arm)

    @classmethod
    def load(cls, path: Path) -> NotifierState:
        if not path.is_file():
            return cls()
        try:
            raw = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        except (OSError, ValueError, TypeError):
            return cls()
        if not isinstance(raw, dict):
            return cls()
        return cls(
            version=_i(raw.get("version"), 4),
            file_offsets={str(k): max(0, _i(v)) for k, v in (raw.get("file_offsets") or {}).items()},
            file_inodes={str(k): max(0, _i(v)) for k, v in (raw.get("file_inodes") or {}).items()},
            seen_critical_keys=[str(x) for x in (raw.get("seen_critical_keys") or [])],
            recent_prune_emg_ts={str(k): _i(v) for k, v in (raw.get("recent_prune_emg_ts") or {}).items()},
            v3_states={
                str(k): {
                    "state": str((v or {}).get("state") or ""),
                    "cycles_completed": _i((v or {}).get("cycles_completed")),
                    "last_pulse_seq": _i((v or {}).get("last_pulse_seq")),
                }
                for k, v in (raw.get("v3_states") or {}).items()
                if isinstance(v, dict)
            },
            hit_95_arms=[str(x) for x in (raw.get("hit_95_arms") or [])],
            last_heartbeat_ts=_f(raw.get("last_heartbeat_ts"), 0.0),
            eof_run_id=str(raw.get("eof_run_id") or ""),
        )

    def save_atomic(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(
            {
                "version": 4,
                "file_offsets": self.file_offsets,
                "file_inodes": self.file_inodes,
                "seen_critical_keys": self.seen_critical_keys[-MAX_SEEN_CRITICAL_KEYS:],
                "recent_prune_emg_ts": self.recent_prune_emg_ts,
                "v3_states": self.v3_states,
                "hit_95_arms": list(dict.fromkeys(self.hit_95_arms)),
                "last_heartbeat_ts": self.last_heartbeat_ts,
                "eof_run_id": self.eof_run_id,
            },
            separators=(",", ":"),
            ensure_ascii=True,
        )
        fd, tmp_name = tempfile.mkstemp(prefix=".v4_tg_state_", dir=str(path.parent))
        tmp_path = Path(tmp_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(payload + "\n")
                fh.flush()
                os.fsync(fh.fileno())
            for attempt in range(5):
                try:
                    os.replace(tmp_path, path)
                    return
                except PermissionError:
                    if attempt == 4:
                        raise
                    time.sleep(0.01 * (attempt + 1))
        except OSError:
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
            raise


class TelegramSender:
    """Rate-limited Telegram Bot API sender with 429 retry, chunking, dry-run & test sink."""

    def __init__(
        self,
        token: str = "",
        chat_id: str = "",
        *,
        dry_run: bool = False,
        sink: Callable[[str], None] | None = None,
        min_interval_secs: float = 1.1,
        timeout_secs: float = 15.0,
        max_retries: int = 3,
        sleep_fn: Callable[[float], None] = time.sleep,
        urlopen_fn: Callable[..., Any] = urllib.request.urlopen,
        clock_fn: Callable[[], float] = time.monotonic,
    ) -> None:
        self.token = token.strip()
        self.chat_id = chat_id.strip()
        self.dry_run = dry_run
        self.sink = sink
        self.min_interval_secs = max(0.0, float(min_interval_secs))
        self.timeout_secs = max(1.0, float(timeout_secs))
        self.max_retries = max(1, int(max_retries))
        self.sleep_fn = sleep_fn
        self.urlopen_fn = urlopen_fn
        self.clock_fn = clock_fn
        self._last_sent_mono = 0.0
        self.sent_count = 0

    def send(self, text: str) -> bool:
        if not text:
            return True
        for chunk in chunk_message(text, MAX_TELEGRAM_CHARS):
            if not self._send_chunk(chunk):
                return False
        return True

    def _throttle(self) -> None:
        if self.min_interval_secs <= 0.0 or self._last_sent_mono <= 0.0:
            return
        elapsed = self.clock_fn() - self._last_sent_mono
        if elapsed < self.min_interval_secs:
            self.sleep_fn(self.min_interval_secs - elapsed)

    def _send_chunk(self, chunk: str) -> bool:
        if self.sink is not None:
            self.sink(chunk)
            self.sent_count += 1
            return True
        if self.dry_run:
            sys.stdout.write(f"[DRY-RUN TG]\n{chunk}\n---\n")
            sys.stdout.flush()
            self.sent_count += 1
            return True
        if not self.token or not self.chat_id:
            sys.stderr.write("[v4-tg] ERROR: missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID in environment\n")
            return False

        url = f"https://api.telegram.org/bot{self.token}/sendMessage"
        body = json.dumps(
            {
                "chat_id": self.chat_id,
                "text": chunk,
                "disable_web_page_preview": True,
            },
            ensure_ascii=False,
        ).encode("utf-8")

        for attempt in range(self.max_retries):
            self._throttle()
            req = urllib.request.Request(
                url,
                data=body,
                headers={"Content-Type": "application/json; charset=utf-8"},
                method="POST",
            )
            try:
                with self.urlopen_fn(req, timeout=self.timeout_secs) as resp:
                    status = int(getattr(resp, "status", 200) or 200)
                    raw_resp = resp.read().decode("utf-8", errors="replace")
                self._last_sent_mono = self.clock_fn()
                if 200 <= status < 300:
                    try:
                        parsed = json.loads(raw_resp)
                        if isinstance(parsed, dict) and parsed.get("ok") is False:
                            desc = redact_secrets(str(parsed.get("description") or "ok=false"), self.token, self.chat_id)
                            sys.stderr.write(f"[v4-tg] WARN: Telegram API rejected message: {desc}\n")
                            return False
                    except ValueError:
                        pass
                    self.sent_count += 1
                    return True
                sys.stderr.write(f"[v4-tg] WARN: unexpected HTTP {status} from Telegram API\n")
            except urllib.error.HTTPError as exc:
                self._last_sent_mono = self.clock_fn()
                err_body = ""
                try:
                    err_body = exc.read().decode("utf-8", errors="replace")
                except OSError:
                    pass
                safe_err = redact_secrets(err_body or str(exc), self.token, self.chat_id)
                if exc.code == 429:
                    retry_after = 2.0
                    try:
                        ej = json.loads(err_body)
                        retry_after = float((ej.get("parameters") or {}).get("retry_after") or retry_after)
                    except (ValueError, TypeError, AttributeError):
                        hdr_ra = exc.headers.get("Retry-After") if exc.headers else None
                        if hdr_ra and str(hdr_ra).strip().isdigit():
                            retry_after = float(str(hdr_ra).strip())
                    wait_s = min(60.0, max(0.5, retry_after) + 0.5)
                    sys.stderr.write(f"[v4-tg] WARN: HTTP 429 rate-limited; sleeping {wait_s:.1f}s\n")
                    self.sleep_fn(wait_s)
                    continue
                if 500 <= exc.code < 600 and attempt + 1 < self.max_retries:
                    wait_s = 1.5 * (attempt + 1)
                    sys.stderr.write(f"[v4-tg] WARN: HTTP {exc.code} ({safe_err[:120]}); retrying in {wait_s:.1f}s\n")
                    self.sleep_fn(wait_s)
                    continue
                sys.stderr.write(f"[v4-tg] ERROR: HTTP {exc.code}: {safe_err[:160]}\n")
                return False
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                self._last_sent_mono = self.clock_fn()
                safe_exc = redact_secrets(str(exc), self.token, self.chat_id)
                if attempt + 1 < self.max_retries:
                    wait_s = 1.5 * (attempt + 1)
                    sys.stderr.write(f"[v4-tg] WARN: network error ({safe_exc[:120]}); retrying in {wait_s:.1f}s\n")
                    self.sleep_fn(wait_s)
                    continue
                sys.stderr.write(f"[v4-tg] ERROR: network failure: {safe_exc[:160]}\n")
                return False
        return False


def format_cycle_flush_alert(ev: dict[str, Any], tag: str) -> str:
    arm_lbl = format_arm_label(ev.get("arm"))
    tier = norm_tier(ev.get("tier"))
    tier_lbl = f"{format_tier_label(tier)} {tier}".strip()
    variant = str(ev.get("variant") or "").upper().replace("CYCLEFLUSH", "")
    cf_lbl = f"CycleFlush{variant}" if variant in ("V1", "V2", "V3") else "CycleFlush"
    cyc_num = _i(ev.get("cycle_num"), 0)
    elapsed_h = _f(ev.get("cycle_elapsed_secs")) / 3600.0
    g_e8 = _i(ev.get("g_cycle_e8"))
    red_e8 = _i(ev.get("actual_red_cost_e8"))
    ratio_pct = _f(ev.get("ratio_pct"))
    theta_pct = _f(ev.get("theta_pct"))
    actual_red_pct = (red_e8 / float(g_e8) * 100.0) if g_e8 > 0 else ratio_pct
    vt_e8 = _i(ev.get("vault_transfer_e8"))
    vt_pct = (vt_e8 / float(g_e8) * 100.0) if g_e8 > 0 else 0.0
    vt_note = "50%" if (g_e8 > 0 and vt_e8 > 0 and abs(vt_pct - 50.0) <= 1.0) else f"{vt_pct:.1f}% / candado HWM"
    vl_after_e8 = _i(ev.get("vault_locked_after_e8"))
    cap_ret_e8 = _i(ev.get("capital_retained_e8"))
    op_after_e8 = _i(ev.get("op_wallet_after_e8"))
    reds_closed = _i(ev.get("reds_closed"))
    maker_fills = _i(ev.get("maker_fills"))
    taker_fills = _i(ev.get("taker_fills"))
    drift_e8 = _i(ev.get("drift_e8"))
    return "\n".join(
        [
            tag,
            f"🔄 CYCLE FLUSH ({cf_lbl} #{cyc_num}) | {arm_lbl} ({tier_lbl})",
            f"Duracion ciclo: {elapsed_h:.2f}h | G_ciclo: {fmt_usd(g_e8)} | Rojas reales: {fmt_usd(red_e8)} ({actual_red_pct:.2f}% | r={ratio_pct:.2f}% <= theta={theta_pct:.2f}%)",
            f"VaultLocked transferido ({vt_note}): +{fmt_usd(vt_e8)} -> VaultLocked: {fmt_usd(vl_after_e8)}",
            f"Capital compuesto: {fmt_usd_signed(cap_ret_e8)} -> OpWallet: {fmt_usd(op_after_e8)}",
            f"Rojas cerradas: {reds_closed} (maker={maker_fills} / taker={taker_fills}) | drift_e8={drift_e8}",
        ]
    )


def format_v3_transition_alert(
    arm: str,
    tier: str,
    new_state: str,
    prev_state: str,
    cf: dict[str, Any],
    tag: str,
) -> str:
    arm_lbl = format_arm_label(arm)
    tier_lbl = f"{format_tier_label(tier)} {tier}".strip()
    ratio_pct = _f(cf.get("ratio_pct"))
    theta_pct = _f(cf.get("theta_pct"))
    freeze = bool(cf.get("entry_freeze", False))
    elapsed_h = _f(cf.get("cycle_elapsed_h"))
    reds = _i(cf.get("red_positions_count"))
    r_min_bps = cf.get("r_min_bps")
    r_min_txt = f"{_i(r_min_bps) / 100.0:.2f}%" if r_min_bps is not None else "-"
    if new_state == "ARMED":
        head = f"🎯 V3 ARMED (CycleFlex-Ratchet) | {arm_lbl} ({tier_lbl})"
    else:
        head = f"🔓 V3 DISARMED (CycleFlex-Ratchet: {prev_state} -> {new_state}) | {arm_lbl} ({tier_lbl})"
    return "\n".join(
        [
            tag,
            head,
            f"r(t): {ratio_pct:.2f}% vs theta_v3: {theta_pct:.2f}% | r_min: {r_min_txt} | Rojas: {reds} | Ciclo: {elapsed_h:.2f}h",
            f"entry_freeze: {'ON (true)' if freeze else 'OFF (false)'}",
        ]
    )


def format_liquidation_alert(ev: dict[str, Any], tag: str, from_trade: bool = False) -> str:
    arm_lbl = format_arm_label(ev.get("arm"))
    tier = norm_tier(ev.get("tier"))
    tier_lbl = f"{format_tier_label(tier)} {tier}".strip()
    symbol = str(ev.get("symbol") or "-").upper()
    side = str(ev.get("side") or "-")
    tid = _i(ev.get("trade_id"), 0)
    tid_txt = f"Trade #{tid}" if tid > 0 else "Trade #-"
    entry_px = fmt_px(ev.get("entry_px_e8"))
    exit_or_mark = fmt_px(ev.get("exit_px_e8") if from_trade else ev.get("mark_px_e8"))
    net_txt = fmt_usd_signed(ev.get("net_e8"))
    if from_trade:
        tail = f"Neto: {net_txt} | Wallet restante: {fmt_usd(ev.get('wallet_after_e8'))}"
    else:
        tail = f"Neto: {net_txt} | Margen perdido: {fmt_usd(ev.get('margin_lost_e8'))}"
    return "\n".join(
        [
            tag,
            f"🚨 ISOLATED LIQUIDATION (-19.45% 5x) | {arm_lbl} ({tier_lbl}) | {symbol} {side}",
            f"Entry: {entry_px} -> {'Exit' if from_trade else 'Mark'}: {exit_or_mark} | {tid_txt}",
            tail,
        ]
    )


def format_prune_emergency_alert(ev: dict[str, Any], tag: str, from_trade: bool = False) -> str:
    arm_lbl = format_arm_label(ev.get("arm"))
    tier = norm_tier(ev.get("tier"))
    tier_lbl = f"{format_tier_label(tier)} {tier}".strip()
    symbol = str(ev.get("symbol") or "-").upper()
    side = str(ev.get("side") or "-")
    action = str(ev.get("action") or "").strip().lower()
    if action == "emergency_taker_close":
        lvl = "Nivel 2A"
    elif action == "chronic_taker_close":
        lvl = "Nivel 2B"
    else:
        lvl = "Nivel 2A/2B"
    net_e8 = _i(ev.get("net_e8"))
    cost_e8 = _i(ev.get("cost_e8")) if ev.get("cost_e8") is not None else max(0, -net_e8)
    sf_e8 = _i(ev.get("sinking_fund_e8") if ev.get("sinking_fund_e8") is not None else ev.get("sinking_fund_after_e8"))
    dist_liq = _f(ev.get("dist_liq_pct") if ev.get("dist_liq_pct") is not None else ev.get("min_dist_liq_pct"))
    mae_bps = _f(ev.get("mae_bps"))
    extra = f" | Wallet: {fmt_usd(ev.get('wallet_after_e8'))}" if from_trade and ev.get("wallet_after_e8") is not None else ""
    return "\n".join(
        [
            tag,
            f"🧯 PRUNE EMERGENCY ({lvl}) | {arm_lbl} ({tier_lbl}) | {symbol} {side}",
            f"Coste: {fmt_usd(cost_e8)} | SinkingFund: {fmt_usd(sf_e8)} | DistLiq: {dist_liq:.2f}% | MAE: {mae_bps:.1f} bps{extra}",
        ]
    )


def format_vault_sweep_alert(ev: dict[str, Any], tag: str) -> str:
    arm_lbl = format_arm_label(ev.get("arm"))
    tier = norm_tier(ev.get("tier"))
    tier_lbl = f"{format_tier_label(tier)} {tier}".strip()
    phase = str(ev.get("phase_after") or "-")
    return "\n".join(
        [
            tag,
            f"🏦 VAULT SWEEP (Opcion A+) | {arm_lbl} ({tier_lbl}) | Fase: {phase}",
            f"Barrido: +{fmt_usd(ev.get('amount_e8'))} -> VaultLocked: {fmt_usd(ev.get('vault_locked_after_e8'))}",
            f"OpWallet: {fmt_usd(ev.get('op_wallet_after_e8'))} | VaultPending: {fmt_usd(ev.get('vault_pending_after_e8'))}",
        ]
    )


def format_hit_95_alert(
    arm: str,
    op_wallet_e8: int,
    upnl_e8: int,
    vault_locked_e8: int,
    e_total_e8: int,
    tag: str,
) -> str:
    arm_lbl = format_arm_label(arm)
    pct_vs_64 = ((e_total_e8 - MICRO64_W0_E8) / float(MICRO64_W0_E8)) * 100.0
    return "\n".join(
        [
            tag,
            f"🏆 META $64 -> $95 ALCANZADA | {arm_lbl} ($64 Micro64)",
            f"E_total_MTM: {fmt_usd(e_total_e8)} (+{pct_vs_64:.2f}% vs $64 | umbral +48.44% cruzado)",
            f"OpWallet: {fmt_usd(op_wallet_e8)} | uPnL: {fmt_usd_signed(upnl_e8)} | VaultLocked: {fmt_usd(vault_locked_e8)}",
        ]
    )


def _extract_compound_e8(
    snap: dict[str, Any],
    reg_tr: dict[str, Any] | None = None,
    sum_tr: dict[str, Any] | None = None,
) -> int:
    cf = snap.get("cycle_flush")
    if not isinstance(cf, dict):
        cf = (reg_tr or {}).get("cycle_flush") if isinstance((reg_tr or {}).get("cycle_flush"), dict) else None
    if not isinstance(cf, dict):
        cf = (sum_tr or {}).get("cycle_flush") if isinstance((sum_tr or {}).get("cycle_flush"), dict) else None
    for cand in (
        snap.get("compound_e8"),
        (sum_tr or {}).get("compound_e8"),
        (reg_tr or {}).get("compound_e8"),
        (cf or {}).get("compound_e8"),
    ):
        if cand is not None:
            return max(0, _i(cand, 0))
    return 0


def _build_portfolio_index(
    latest: dict[str, Any] | None,
    sum_all: dict[str, Any] | None,
    reg_by_key: dict[tuple[str, str], dict[str, Any]],
    sum_tr_by_key: dict[tuple[str, str], dict[str, Any]],
) -> dict[tuple[str, str], dict[str, Any]]:
    """Index per-(arm, tier) live portfolio metrics strictly without VaultLocked double-counting."""
    snaps_by_key: dict[tuple[str, str], dict[str, Any]] = {}
    if isinstance(sum_all, dict):
        s_inner = sum_all.get("summary") if isinstance(sum_all.get("summary"), dict) else {}
        eof_snaps = s_inner.get("portfolios") or sum_all.get("portfolios") or sum_all.get("snapshots") or ()
        for row in eof_snaps:
            if not isinstance(row, dict):
                continue
            arm = norm_arm(row.get("arm"))
            tier = norm_tier(row.get("tier"))
            if arm in ARM_META and tier:
                snaps_by_key[(arm, tier)] = row
        for av in sum_all.get("arm_vaults") or ():
            if not isinstance(av, dict):
                continue
            for row in av.get("tiers") or ():
                if not isinstance(row, dict):
                    continue
                arm = norm_arm(row.get("arm") or av.get("arm"))
                tier = norm_tier(row.get("tier"))
                if arm in ARM_META and tier and (arm, tier) not in snaps_by_key:
                    snaps_by_key[(arm, tier)] = row

    if isinstance(latest, dict):
        for row in latest.get("snapshots") or ():
            if not isinstance(row, dict):
                continue
            arm = norm_arm(row.get("arm"))
            tier = norm_tier(row.get("tier"))
            if arm in ARM_META and tier:
                snaps_by_key[(arm, tier)] = row

    for key, reg_tr in reg_by_key.items():
        if key not in snaps_by_key and key[0] in ARM_META and key[1]:
            snaps_by_key[key] = reg_tr

    index: dict[tuple[str, str], dict[str, Any]] = {}
    for (arm, tier), snap in snaps_by_key.items():
        reg_tr = reg_by_key.get((arm, tier))
        sum_tr = sum_tr_by_key.get((arm, tier))
        op_wallet_e8, upnl_e8, vault_locked_e8, e_total_mtm_e8 = compute_portfolio_mtm_e8(
            snap, reg_tr, sum_tr
        )
        w0_e8 = max(1, tier_w0_e8(tier))
        compound_e8 = _extract_compound_e8(snap, reg_tr, sum_tr)
        w_op_e8 = max(1, w0_e8 + compound_e8)
        realized_net_e8 = (
            _i(snap["realized_net_e8"])
            if snap.get("realized_net_e8") is not None
            else (op_wallet_e8 + vault_locked_e8 - w0_e8)
        )
        upnl_pct_cap = (upnl_e8 / float(w_op_e8)) * 100.0
        mtm_pct = ((e_total_mtm_e8 - w0_e8) / float(w0_e8)) * 100.0
        index[(arm, tier)] = {
            "arm": arm,
            "tier": tier,
            "w0_e8": w0_e8,
            "compound_e8": compound_e8,
            "w_op_e8": w_op_e8,
            "op_wallet_e8": op_wallet_e8,
            "vault_locked_e8": vault_locked_e8,
            "upnl_e8": upnl_e8,
            "upnl_pct_cap": upnl_pct_cap,
            "e_total_mtm_e8": e_total_mtm_e8,
            "mtm_pct": mtm_pct,
            "realized_net_e8": realized_net_e8,
        }
    return index


def _format_portfolio_lines(
    tier: str,
    portfolio: dict[str, Any] | None = None,
    trade: dict[str, Any] | None = None,
) -> tuple[str, str]:
    w0_e8 = max(1, tier_w0_e8(tier))
    if isinstance(portfolio, dict):
        op_wallet_e8 = _i(portfolio.get("op_wallet_e8"), 0)
        vault_locked_e8 = max(0, _i(portfolio.get("vault_locked_e8"), 0))
        upnl_e8 = _i(portfolio.get("upnl_e8"), 0)
        e_total_mtm_e8 = op_wallet_e8 + upnl_e8 + vault_locked_e8
        if portfolio.get("realized_net_e8") is not None:
            realized_net_e8 = _i(portfolio.get("realized_net_e8"), op_wallet_e8 + vault_locked_e8 - w0_e8)
        else:
            realized_net_e8 = op_wallet_e8 + vault_locked_e8 - w0_e8
        if portfolio.get("w_op_e8") is not None:
            w_op_e8 = max(1, _i(portfolio.get("w_op_e8"), w0_e8))
        else:
            compound_e8 = max(0, _i(portfolio.get("compound_e8"), 0))
            w_op_e8 = max(1, w0_e8 + compound_e8)
        upnl_pct_cap = (upnl_e8 / float(w_op_e8)) * 100.0
        mtm_pct = ((e_total_mtm_e8 - w0_e8) / float(w0_e8)) * 100.0
    else:
        tr = trade or {}
        wal_raw = tr.get("wallet_after_e8")
        op_wallet_e8 = _i(wal_raw, w0_e8) if wal_raw is not None else w0_e8
        vault_locked_e8 = max(0, _i(tr.get("vault_locked_e8"), 0))
        upnl_e8 = 0
        e_total_mtm_e8 = op_wallet_e8 + upnl_e8 + vault_locked_e8
        realized_net_e8 = op_wallet_e8 + vault_locked_e8 - w0_e8
        upnl_pct_cap = 0.0
        mtm_pct = ((e_total_mtm_e8 - w0_e8) / float(w0_e8)) * 100.0

    line1 = (
        f"Wallet: {fmt_usd(op_wallet_e8)} | "
        f"Vault: {fmt_usd(vault_locked_e8)} | "
        f"Neto: {fmt_usd_signed_plus(realized_net_e8)}"
    )
    line2 = (
        f"uPnL: {fmt_usd_signed_plus(upnl_e8)} ({_fmt_pct_signed(upnl_pct_cap)}) | "
        f"MTM: {fmt_usd(e_total_mtm_e8)} ({_fmt_pct_signed(mtm_pct)})"
    )
    return line1, line2


def format_trade_alert(
    trade: dict[str, Any],
    tag: str,
    portfolio: dict[str, Any] | None = None,
) -> str:
    """Format simplified WIN/LOSS trade alert with live 5-indicator portfolio block."""
    arm_lbl = format_arm_label(trade.get("arm"))
    tier = norm_tier(trade.get("tier"))
    tier_lbl = format_tier_label(tier)
    symbol = str(trade.get("symbol") or "-").upper()
    side = str(trade.get("side") or "-")
    net_e8 = _i(trade.get("net_e8"))
    head = "🔴 LOSS" if net_e8 < 0 else "🟢 WIN"
    net_bps = _f(trade.get("net_bps"))
    fees_e8 = extract_fees_e8(trade)
    hold_secs = extract_hold_secs(trade)
    port_l1, port_l2 = _format_portfolio_lines(tier, portfolio, trade)
    return "\n".join(
        [
            tag,
            f"{head} | {arm_lbl} ({tier_lbl}) | {symbol} {side}",
            f"Entry: {fmt_px(trade.get('entry_px_e8'))} -> Exit: {fmt_px(trade.get('exit_px_e8'))} ({net_bps:+.2f} bps)",
            f"Neto: {fmt_usd_signed_plus(net_e8)} | Fees: {fmt_usd(fees_e8)} | Hold: {hold_secs:.1f}s",
            port_l1,
            port_l2,
        ]
    )


format_opt_in_tp_alert = format_trade_alert


def _compact_cycle_col(arm: str, snap: dict[str, Any], sum_tr: dict[str, Any] | None, reg_tr: dict[str, Any] | None) -> str:
    _, _, is_ref, _ = ARM_META[arm]
    if is_ref:
        phase = str((sum_tr or {}).get("treasury_phase") or (reg_tr or {}).get("treasury_phase") or "OptA+")
        liq = _i(snap.get("liquidations_count"))
        drift = _i(snap.get("max_abs_drift_e8"))
        return f"{phase} | L:{liq} D:{drift}"
    cf = snap.get("cycle_flush") or (reg_tr or {}).get("cycle_flush") or (sum_tr or {}).get("cycle_flush") or {}
    st = str(cf.get("cycle_state") or "LOCKED_24H")
    short_st = {
        "LOCKED_24H": "LOCK",
        "WATCHING": "WATCH",
        "ARMED": "ARMED",
        "EXECUTING_MAKER": "EXEC",
    }.get(st, st)
    frz = " FRZ" if cf.get("entry_freeze") else ""
    el_h = _f(cf.get("cycle_elapsed_h"))
    r_pct = _f(cf.get("ratio_pct"))
    th_pct = _f(cf.get("theta_pct"))
    cyc_n = _i(cf.get("cycles_completed"))
    return f"{short_st}{frz} {el_h:.1f}h r:{r_pct:.1f}/{th_pct:.1f}% C:{cyc_n}"


def format_comparative_table(
    header_title: str,
    snapshots: list[dict[str, Any]],
    reg_by_key: dict[tuple[str, str], dict[str, Any]],
    sum_tr_by_key: dict[tuple[str, str], dict[str, Any]],
    tier_filter: set[str],
    tag: str,
) -> str | None:
    snap_by_key: dict[tuple[str, str], dict[str, Any]] = {}
    present_tiers: set[str] = set()
    for row in snapshots:
        if not isinstance(row, dict):
            continue
        arm = norm_arm(row.get("arm"))
        tier = norm_tier(row.get("tier"))
        if arm in ARM_META and tier:
            if tier_filter and tier not in tier_filter:
                continue
            snap_by_key[(arm, tier)] = row
            present_tiers.add(tier)
    if not present_tiers:
        return None

    tiers_sorted = sorted(present_tiers, key=tier_sort_key)
    lines = [tag, header_title]
    for tier in tiers_sorted:
        w0_e8 = tier_w0_e8(tier)
        lines.append(f"[{format_tier_label(tier)} {tier}]")
        e_mtm_by_arm: dict[str, int] = {}
        for arm, _, short, _, _ in V4_ARMS:
            snap = snap_by_key.get((arm, tier))
            if snap is None:
                lines.append(f"{short:<4} | sin datos")
                continue
            reg_tr = reg_by_key.get((arm, tier))
            sum_tr = sum_tr_by_key.get((arm, tier))
            _, upnl_e8, vl_e8, e_mtm_e8 = compute_portfolio_mtm_e8(snap, reg_tr, sum_tr)
            e_mtm_by_arm[arm] = e_mtm_e8
            mtm_pct = ((e_mtm_e8 - w0_e8) / float(max(1, w0_e8))) * 100.0
            cyc_col = _compact_cycle_col(arm, snap, sum_tr, reg_tr)
            lines.append(
                f"{short:<4} | E:{fmt_usd(e_mtm_e8, 2)}({mtm_pct:+.1f}%) VL:{fmt_usd(vl_e8, 2)} uP:{fmt_usd_signed(upnl_e8, 2)} | {cyc_col}"
            )
        for grp_lbl, pairs in CYCLE_DIFF_GROUPS:
            parts: list[str] = []
            for label, arm_a, arm_b in pairs:
                if arm_a in e_mtm_by_arm and arm_b in e_mtm_by_arm:
                    diff_e8 = e_mtm_by_arm[arm_a] - e_mtm_by_arm[arm_b]
                    parts.append(f"{label}={fmt_usd_signed(diff_e8, 2)}")
            if parts:
                lines.append(f"{grp_lbl}: {' | '.join(parts)}")
    return "\n".join(lines)


def _read_json_dict(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        obj = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        return obj if isinstance(obj, dict) else None
    except (OSError, ValueError, TypeError):
        return None


def _read_new_jsonl_rows(path: Path, key: str, state: NotifierState) -> list[tuple[int, dict[str, Any]]]:
    """Read complete JSONL lines from offset; returns [(end_offset, obj), ...] without mutating state."""
    if not path.is_file():
        return []
    try:
        st = path.stat()
    except OSError:
        return []

    ino = _i(getattr(st, "st_ino", 0), 0)
    prev_ino = state.file_inodes.get(key, 0)
    offset = state.file_offsets.get(key, 0)
    if st.st_size < offset or (ino > 0 and prev_ino > 0 and ino != prev_ino):
        offset = 0

    rows: list[tuple[int, dict[str, Any]]] = []
    try:
        with path.open("rb") as fh:
            fh.seek(offset)
            while True:
                line = fh.readline()
                if not line or not line.endswith(b"\n"):
                    break
                end_off = fh.tell()
                txt = line.decode("utf-8", errors="replace").strip()
                if not txt:
                    rows.append((end_off, {}))
                    continue
                try:
                    obj = json.loads(txt)
                    rows.append((end_off, obj if isinstance(obj, dict) else {}))
                except ValueError:
                    rows.append((end_off, {}))
    except OSError:
        return rows
    state.file_inodes[key] = ino
    return rows


def _process_event_row(
    arm: str,
    row: dict[str, Any],
    tier_filter: set[str],
    state: NotifierState,
    sender: TelegramSender,
    tag: str,
) -> bool:
    et = str(row.get("event_type") or "").strip().lower()
    if not et or et in ("markout_update", "queue_abort", "funding_settlement", "feeder_status"):
        return True
    row_arm = norm_arm(row.get("arm")) or arm
    tier = norm_tier(row.get("tier"))
    if tier_filter and tier and tier not in tier_filter:
        return True
    ts_ns = _i(row.get("ts_ns"))

    if et == "cycle_flush":
        cyc_num = _i(row.get("cycle_num"))
        key = f"cf:{row_arm}:{tier}:{cyc_num}:{ts_ns}"
        if state.has_key(key):
            return True
        if not sender.send(format_cycle_flush_alert({**row, "arm": row_arm, "tier": tier}, tag)):
            return False
        state.mark_key(key)
        return True

    if et == "liquidation":
        tid = _i(row.get("trade_id"), 0)
        sym = str(row.get("symbol") or "").upper()
        side = str(row.get("side") or "")
        key = f"liq:{row_arm}:{tier}:tid:{tid}" if tid > 0 else f"liq:{row_arm}:{tier}:{sym}:{side}:{ts_ns}"
        if state.has_key(key):
            return True
        if not sender.send(format_liquidation_alert({**row, "arm": row_arm, "tier": tier}, tag, from_trade=False)):
            return False
        state.mark_key(key)
        return True

    if et == "prune_action":
        rule = str(row.get("rule") or "")
        if rule != "Emergency" or row_arm not in REF_ARMS:
            return True
        sym = str(row.get("symbol") or "").upper()
        side = str(row.get("side") or "")
        emg_pos_key = f"{row_arm}:{tier}:{sym}:{side}"
        key = f"prune_emg:{emg_pos_key}:{ts_ns}"
        if state.has_key(key) or state.is_recent_prune_emg(emg_pos_key, ts_ns):
            state.mark_key(key)
            return True
        if not sender.send(format_prune_emergency_alert({**row, "arm": row_arm, "tier": tier}, tag, from_trade=False)):
            return False
        state.mark_key(key)
        state.note_prune_emg(emg_pos_key, ts_ns)
        return True

    if et == "vault_sweep":
        if row_arm not in REF_ARMS:
            return True
        amt = _i(row.get("amount_e8"))
        vl = _i(row.get("vault_locked_after_e8"))
        key = f"sweep:{row_arm}:{tier}:{ts_ns}:{amt}:{vl}"
        if state.has_key(key):
            return True
        if not sender.send(format_vault_sweep_alert({**row, "arm": row_arm, "tier": tier}, tag)):
            return False
        state.mark_key(key)
        return True

    return True


def _process_trade_row(
    arm: str,
    row: dict[str, Any],
    tier_filter: set[str],
    include_tp_arms: set[str],
    tp_tier_filter: set[str],
    portfolio_index: dict[tuple[str, str], dict[str, Any]] | None,
    state: NotifierState,
    sender: TelegramSender,
    tag: str,
) -> bool:
    reason = str(row.get("exit_reason") or "").strip()
    if not reason:
        return True
    row_arm = norm_arm(row.get("arm")) or arm
    tier = norm_tier(row.get("tier"))
    if tier_filter and tier and tier not in tier_filter:
        return True
    ts_ns = _i(row.get("close_ts_ns") or row.get("ts_ns"))
    sym = str(row.get("symbol") or "").upper()
    side = str(row.get("side") or "")
    tid = _i(row.get("trade_id"), 0)

    if reason == "IsolatedLiquidation":
        key = f"liq:{row_arm}:{tier}:tid:{tid}" if tid > 0 else f"liq:{row_arm}:{tier}:{sym}:{side}:{ts_ns}"
        if state.has_key(key):
            return True
        if not sender.send(format_liquidation_alert({**row, "arm": row_arm, "tier": tier}, tag, from_trade=True)):
            return False
        state.mark_key(key)
        return True

    if reason == "PruneEmergency":
        if row_arm not in REF_ARMS:
            return True
        emg_pos_key = f"{row_arm}:{tier}:{sym}:{side}"
        key = f"prune_emg:{emg_pos_key}:{ts_ns}"
        if state.has_key(key) or state.is_recent_prune_emg(emg_pos_key, ts_ns):
            state.mark_key(key)
            return True
        if not sender.send(format_prune_emergency_alert({**row, "arm": row_arm, "tier": tier}, tag, from_trade=True)):
            return False
        state.mark_key(key)
        state.note_prune_emg(emg_pos_key, ts_ns)
        return True

    if reason in NORMAL_TRADE_EXIT_REASONS and row_arm in include_tp_arms:
        if tp_tier_filter and tier not in tp_tier_filter:
            return True
        key = f"tp:{row_arm}:{tier}:tid:{tid}" if tid > 0 else f"tp:{row_arm}:{tier}:{sym}:{side}:{ts_ns}"
        if state.has_key(key):
            return True
        portfolio = (portfolio_index or {}).get((row_arm, tier))
        if not sender.send(format_trade_alert({**row, "arm": row_arm, "tier": tier}, tag, portfolio=portfolio)):
            return False
        state.mark_key(key)
        return True

    return True


def _check_v3_transition(
    arm: str,
    tier: str,
    cf: dict[str, Any] | None,
    pulse_seq: int,
    tier_filter: set[str],
    state: NotifierState,
    sender: TelegramSender,
    tag: str,
) -> bool:
    if not isinstance(cf, dict):
        return True
    variant = str(cf.get("variant") or "").upper()
    if variant != "V3" and arm not in V3_ARMS:
        return True
    if tier_filter and tier and tier not in tier_filter:
        return True

    curr_state = str(cf.get("cycle_state") or "").strip().upper()
    if not curr_state:
        return True
    curr_cycles = _i(cf.get("cycles_completed"), 0)
    st_key = f"{arm}:{tier}"
    prev = state.v3_states.get(st_key) or {}
    prev_state = str(prev.get("state") or "")
    prev_cycles = _i(prev.get("cycles_completed"), 0)
    prev_seq = _i(prev.get("last_pulse_seq"), 0)

    if pulse_seq > 0 and prev_seq > 0:
        if pulse_seq < prev_seq:
            return True
        if pulse_seq == prev_seq and curr_state == prev_state and curr_cycles == prev_cycles:
            return True

    should_send = False
    if curr_state == "ARMED" and prev_state != "ARMED":
        should_send = True
    elif prev_state == "ARMED" and curr_state in ("WATCHING", "LOCKED_24H") and curr_cycles <= prev_cycles:
        should_send = True

    if should_send:
        msg = format_v3_transition_alert(arm, tier, curr_state, prev_state, cf, tag)
        if not sender.send(msg):
            return False

    state.v3_states[st_key] = {
        "state": curr_state,
        "cycles_completed": curr_cycles,
        "last_pulse_seq": max(prev_seq, pulse_seq),
    }
    return True


def _check_micro64_hit95(
    arm: str,
    snap: dict[str, Any],
    reg_tr: dict[str, Any] | None,
    sum_tr: dict[str, Any] | None,
    tier_filter: set[str],
    state: NotifierState,
    sender: TelegramSender,
    tag: str,
) -> bool:
    if tier_filter and "Micro64" not in tier_filter:
        return True
    if state.has_hit_95(arm):
        return True
    op_w, upnl, vl, e_tot = compute_portfolio_mtm_e8(snap, reg_tr, sum_tr)
    if e_tot >= TARGET_95_E8:
        if not sender.send(format_hit_95_alert(arm, op_w, upnl, vl, e_tot, tag)):
            return False
        state.mark_hit_95(arm)
    return True


def _collect_regime_lookup(vault_dir: Path, latest_pulse_seq: int) -> dict[tuple[str, str], dict[str, Any]]:
    """Read latest regime_1m.jsonl tier entries when pulse_seq >= latest_pulse_seq."""
    out: dict[tuple[str, str], dict[str, Any]] = {}
    for arm, vdir, _, _, _ in V4_ARMS:
        rpath = vault_dir / vdir / "regime_1m.jsonl"
        if not rpath.is_file():
            continue
        last_obj: dict[str, Any] | None = None
        try:
            with rpath.open("rb") as fh:
                fh.seek(0, os.SEEK_END)
                size = fh.tell()
                fh.seek(max(0, size - 65536))
                tail = fh.read().decode("utf-8", errors="replace").splitlines()
            for raw_ln in reversed(tail):
                s = raw_ln.strip()
                if not s:
                    continue
                try:
                    obj = json.loads(s)
                    if isinstance(obj, dict) and "tiers" in obj:
                        last_obj = obj
                        break
                except ValueError:
                    continue
        except OSError:
            continue
        if last_obj is None:
            continue
        r_seq = _i(last_obj.get("pulse_seq"), 0)
        if latest_pulse_seq > 0 and r_seq > 0 and r_seq < latest_pulse_seq:
            continue
        for tr in last_obj.get("tiers") or ():
            if isinstance(tr, dict):
                t = norm_tier(tr.get("tier"))
                if t:
                    out[(arm, t)] = tr
    return out


def _resolve_tp_tier_filter(tp_tier: str | set[str] | None) -> set[str]:
    if isinstance(tp_tier, set):
        normed = {norm_tier(t) for t in tp_tier if str(t or "").strip()}
        return set() if any(t.upper() == "ALL" for t in normed) else {t for t in normed if t}
    raw = DEFAULT_TP_TIER if tp_tier is None else str(tp_tier)
    if not raw.strip():
        return parse_tier_filter(DEFAULT_TP_TIER)
    return parse_tier_filter(raw)


def poll_once(
    vault_dir: Path,
    state: NotifierState,
    sender: TelegramSender,
    *,
    tag: str = DEFAULT_TAG,
    heartbeat_secs: float = DEFAULT_HEARTBEAT_SECS,
    tier_filter: set[str] | None = None,
    include_tp_arms: set[str] | None = None,
    tp_tier: str | set[str] | None = DEFAULT_TP_TIER,
    now_ts: float | None = None,
) -> int:
    """Poll all 9 isolated V4 vaults once, dispatch anti-spam alerts, and return sent count delta."""
    if not vault_dir.is_dir():
        return 0

    t_filter = tier_filter or set()
    tp_arms = include_tp_arms or set()
    tp_t_filter = _resolve_tp_tier_filter(tp_tier)
    before_sent = sender.sent_count
    now = time.time() if now_ts is None else float(now_ts)

    latest = _read_json_dict(vault_dir / "latest_state.json")
    sum_all = _read_json_dict(vault_dir / "summary_all.json")
    latest_seq = _i((latest or {}).get("pulse_seq"), 0)
    reg_by_key = _collect_regime_lookup(vault_dir, latest_seq)

    latest_rid = str((latest or {}).get("run_id") or "").strip()
    sum_rid = str((sum_all or {}).get("run_id") or "").strip()
    use_summary_for_port = sum_all is not None and (
        latest is None or not latest_rid or not sum_rid or sum_rid == latest_rid
    )

    sum_tr_by_key: dict[tuple[str, str], dict[str, Any]] = {}
    if sum_all is not None:
        for av in sum_all.get("arm_vaults") or ():
            if not isinstance(av, dict):
                continue
            av_arm = norm_arm(av.get("arm"))
            if not av_arm:
                continue
            for tt in av.get("treasury_tiers") or ():
                if isinstance(tt, dict) and (t := norm_tier(tt.get("tier"))):
                    sum_tr_by_key[(av_arm, t)] = tt

    portfolio_index = _build_portfolio_index(
        latest,
        sum_all if use_summary_for_port else None,
        reg_by_key,
        sum_tr_by_key if use_summary_for_port else {},
    )

    # 1. Per-vault JSONL event, trade, and regime_1m streams.
    for arm, vdir, _, _, _ in V4_ARMS:
        vp = vault_dir / vdir
        if not vp.is_dir():
            continue

        ev_key = f"{vdir}/events.jsonl"
        for end_off, row in _read_new_jsonl_rows(vp / "events.jsonl", ev_key, state):
            if row and not _process_event_row(arm, row, t_filter, state, sender, tag):
                break
            state.file_offsets[ev_key] = end_off

        tr_key = f"{vdir}/trades.jsonl"
        for end_off, row in _read_new_jsonl_rows(vp / "trades.jsonl", tr_key, state):
            if row and not _process_trade_row(
                arm,
                row,
                t_filter,
                tp_arms,
                tp_t_filter,
                portfolio_index,
                state,
                sender,
                tag,
            ):
                break
            state.file_offsets[tr_key] = end_off

        reg_key = f"{vdir}/regime_1m.jsonl"
        for end_off, row in _read_new_jsonl_rows(vp / "regime_1m.jsonl", reg_key, state):
            if row:
                p_seq = _i(row.get("pulse_seq"), 0)
                ok = True
                for tr in row.get("tiers") or ():
                    if not isinstance(tr, dict):
                        continue
                    tier = norm_tier(tr.get("tier"))
                    if not tier:
                        continue
                    if not _check_v3_transition(arm, tier, tr.get("cycle_flush"), p_seq, t_filter, state, sender, tag):
                        ok = False
                        break
                    if tier == "Micro64" and not _check_micro64_hit95(arm, tr, tr, None, t_filter, state, sender, tag):
                        ok = False
                        break
                if not ok:
                    break
            state.file_offsets[reg_key] = end_off

    # 2. V3 state transitions & Micro64 $64 -> $95 check on latest_state.json
    if latest is not None:
        for snap in latest.get("snapshots") or ():
            if not isinstance(snap, dict):
                continue
            arm = norm_arm(snap.get("arm"))
            tier = norm_tier(snap.get("tier"))
            if arm not in ARM_META or not tier:
                continue
            reg_tr = reg_by_key.get((arm, tier))
            cf = snap.get("cycle_flush") or (reg_tr or {}).get("cycle_flush")
            _check_v3_transition(arm, tier, cf, latest_seq, t_filter, state, sender, tag)
            if tier == "Micro64":
                _check_micro64_hit95(arm, snap, reg_tr, sum_tr_by_key.get((arm, tier)), t_filter, state, sender, tag)

    # 3. Micro64 $64 -> $95 check + EOF comparative summary on summary_all.json
    eof_run_id = ""
    if sum_all is not None:
        s_inner = sum_all.get("summary") if isinstance(sum_all.get("summary"), dict) else {}
        eof_snaps = s_inner.get("portfolios") or sum_all.get("portfolios") or sum_all.get("snapshots") or []
        for snap in eof_snaps:
            if not isinstance(snap, dict):
                continue
            arm = norm_arm(snap.get("arm"))
            tier = norm_tier(snap.get("tier"))
            if arm in ARM_META and tier == "Micro64":
                _check_micro64_hit95(arm, snap, reg_by_key.get((arm, tier)), sum_tr_by_key.get((arm, tier)), t_filter, state, sender, tag)

        raw_rid = str(sum_all.get("run_id") or "").strip()
        ev_tot = _i(s_inner.get("events_total") or sum_all.get("events_total"))
        eof_run_id = raw_rid or f"eof:{ev_tot}:{len(eof_snaps)}"
        if eof_run_id and eof_run_id != state.eof_run_id:
            drift = _i(sum_all.get("global_max_abs_drift_e8") or s_inner.get("global_max_abs_drift_e8"))
            m_cum = _i(s_inner.get("m_cum_ref"), 321)
            cls = str(s_inner.get("classification") or "DIAGNOSTIC_ABLATION_ONLY")
            title = f"🏁 RESUMEN FINAL EOF ({cls} | Run: {eof_run_id} | Ev: {ev_tot:,} | M_cum={m_cum} | drift_e8={drift})"
            eof_msg = format_comparative_table(title, eof_snaps, reg_by_key, sum_tr_by_key, t_filter, tag)
            if eof_msg is not None and sender.send(eof_msg):
                state.eof_run_id = eof_run_id

    # 4. Periodic comparative 4h heartbeat (only while active and not yet finalized for current run)
    is_finished = bool(eof_run_id and state.eof_run_id == eof_run_id and (not latest_rid or latest_rid == eof_run_id))
    if heartbeat_secs > 0 and latest is not None and not is_finished:
        if (now - state.last_heartbeat_ts) >= heartbeat_secs:
            ev_proc = _i(latest.get("events_processed"))
            drift = _i(latest.get("global_max_abs_drift_e8"))
            title = f"📊 HEARTBEAT 4H (Pulse #{latest_seq} | Ev: {ev_proc:,} | drift_e8={drift})"
            hb_msg = format_comparative_table(
                title,
                latest.get("snapshots") or [],
                reg_by_key,
                sum_tr_by_key,
                t_filter,
                tag,
            )
            if hb_msg is not None and sender.send(hb_msg):
                state.last_heartbeat_ts = now

    return sender.sent_count - before_sent


def run_self_test() -> int:
    """Execute deterministic 100% offline self-test suite (zero network calls)."""
    _ensure_utf8_stdio()
    assert redact_secrets("https://api.telegram.org/bot123456:FAKE_TOKEN_VALUE/sendMessage chat=-998877", "123456:FAKE_TOKEN_VALUE", "-998877").count("FAKE_TOKEN_VALUE") == 0

    with tempfile.TemporaryDirectory(prefix="v4_tg_selftest_") as tmp:
        root = Path(tmp)
        vdir = root / "vault"
        state_path = root / "state.json"
        for _, sub, _, _, _ in V4_ARMS:
            (vdir / sub).mkdir(parents=True, exist_ok=True)

        base_ns = 1_770_000_000_000_000_000

        def _app(sub: str, fname: str, obj: dict[str, Any]) -> None:
            with (vdir / sub / fname).open("a", encoding="utf-8", newline="\n") as fh:
                fh.write(json.dumps(obj, separators=(",", ":")) + "\n")

        for arm, sub, _, is_ref, cv in V4_ARMS:
            if not is_ref:
                _app(sub, "events.jsonl", {
                    "event_type": "cycle_flush", "ts_ns": base_ns + 100, "arm": arm, "tier": "Tier500",
                    "variant": cv, "cycle_num": 1, "cycle_elapsed_secs": 95400.0,
                    "g_cycle_e8": 2_000_000_000, "actual_red_cost_e8": 150_000_000, "net_post_e8": 1_850_000_000,
                    "vault_transfer_e8": 1_000_000_000, "capital_retained_e8": 850_000_000,
                    "op_wallet_after_e8": 50_850_000_000, "vault_locked_after_e8": 1_000_000_000,
                    "reds_closed": 2, "maker_fills": 2, "taker_fills": 0,
                    "theta_pct": 12.5, "ratio_pct": 7.5, "drift_e8": 0,
                })
            _app(sub, "trades.jsonl", {
                "trade_id": 10, "arm": arm, "tier": "Micro64", "symbol": "SOLUSDT", "side": "Long",
                "entry_px_e8": 100 * SCALE_E8, "exit_px_e8": 101 * SCALE_E8, "close_ts_ns": base_ns + 200,
                "hold_ns": 8_500_000_000, "fee_in_e8": 0, "fee_out_e8": 400_000,
                "net_e8": 10_000_000, "net_bps": 10.0, "exit_reason": "TakeProfitSv", "wallet_after_e8": 64 * SCALE_E8,
            })
            _app(sub, "trades.jsonl", {
                "trade_id": 11, "arm": arm, "tier": "Micro64", "symbol": "DOGEUSDT", "side": "Short",
                "entry_px_e8": 10 * SCALE_E8, "exit_px_e8": 10 * SCALE_E8, "close_ts_ns": base_ns + 300,
                "net_e8": -1_000_000, "net_bps": -1.0, "exit_reason": "PruneAntiStub", "wallet_after_e8": 63_990_000_000,
            })

        _app("M1_CycleV2", "events.jsonl", {
            "event_type": "liquidation", "ts_ns": base_ns + 400, "arm": "M1CycleV2", "tier": "Control2000",
            "symbol": "AVAXUSDT", "side": "Long", "entry_px_e8": 20 * SCALE_E8, "mark_px_e8": 16 * SCALE_E8,
            "margin_lost_e8": 10_000_000_000, "net_e8": -10_000_000_000, "trade_id": 77,
        })
        _app("M1_CycleV2", "trades.jsonl", {
            "trade_id": 77, "arm": "M1CycleV2", "tier": "Control2000", "symbol": "AVAXUSDT", "side": "Long",
            "entry_px_e8": 20 * SCALE_E8, "exit_px_e8": 16 * SCALE_E8, "close_ts_ns": base_ns + 400,
            "net_e8": -10_000_000_000, "exit_reason": "IsolatedLiquidation", "wallet_after_e8": 1900 * SCALE_E8,
        })
        _app("M1_Ref", "events.jsonl", {
            "event_type": "prune_action", "ts_ns": base_ns + 500, "arm": "M1Ref", "tier": "Micro64",
            "symbol": "ZETAUSDT", "side": "Long", "rule": "Emergency", "action": "emergency_taker_close",
            "cost_e8": 120_000_000, "dist_liq_pct": 8.5, "mae_bps": 1150.0, "sinking_fund_e8": 30_000_000,
        })
        _app("M1_Ref", "trades.jsonl", {
            "trade_id": 88, "arm": "M1Ref", "tier": "Micro64", "symbol": "ZETAUSDT", "side": "Long",
            "close_ts_ns": base_ns + 1_000_000_000, "net_e8": -120_000_000,
            "exit_reason": "PruneEmergency", "wallet_after_e8": 62 * SCALE_E8,
        })
        _app("M3_Ref", "events.jsonl", {
            "event_type": "vault_sweep", "ts_ns": base_ns + 600, "arm": "M3Ref", "tier": "Micro64",
            "amount_e8": 100_000_000, "op_wallet_after_e8": 65 * SCALE_E8,
            "vault_pending_after_e8": 0, "vault_locked_after_e8": 100_000_000, "phase_after": "Payback",
        })

        # Latest state: V3 ARMED + Micro64 $95 exact (Op=$70 + uPnL=$5 + VL=$20 = $95; poisoned eq=$999 ignored)
        snaps: list[dict[str, Any]] = []
        for arm, _, _, is_ref, cv in V4_ARMS:
            for tier, w0_usd in (("Micro64", 64), ("Tier500", 500), ("Control2000", 2000)):
                op_w = 70 * SCALE_E8 if (arm == "M1CycleV3" and tier == "Micro64") else w0_usd * SCALE_E8
                upnl = 5 * SCALE_E8 if (arm == "M1CycleV3" and tier == "Micro64") else 0
                vl = 20 * SCALE_E8 if (arm == "M1CycleV3" and tier == "Micro64") else 0
                row: dict[str, Any] = {
                    "arm": arm, "tier": tier, "wallet_e8": op_w, "unrealized_pnl_e8": upnl,
                    "equity_mtm_e8": 999 * SCALE_E8 if (arm == "M1CycleV3" and tier == "Micro64") else (op_w + upnl + vl),
                    "vault_locked_e8": vl, "liquidations_count": 0, "max_abs_drift_e8": 0,
                }
                if not is_ref:
                    row["cycle_flush"] = {
                        "variant": cv,
                        "cycle_state": "ARMED" if (arm == "M1CycleV3" and tier == "Micro64") else "WATCHING",
                        "cycle_elapsed_h": 25.0, "ratio_pct": 6.5, "theta_pct": 11.2,
                        "r_min_bps": 650 if cv == "V3" else None,
                        "entry_freeze": (arm == "M1CycleV3" and tier == "Micro64"),
                        "cycles_completed": 1, "vault_locked_e8": vl,
                    }
                snaps.append(row)
        (vdir / "latest_state.json").write_text(
            json.dumps({"run_id": "v4_selftest", "pulse_seq": 10, "ts_ns": base_ns + 700, "events_processed": 1234, "global_max_abs_drift_e8": 0, "snapshots": snaps}),
            encoding="utf-8",
        )

        # Phase 1: default silent mode for normal trades across all 9 arms & 3 tiers.
        sent: list[str] = []
        sender = TelegramSender(dry_run=True, sink=sent.append)
        st = NotifierState.load(state_path)
        n1 = poll_once(vdir, st, sender, heartbeat_secs=14400.0, now_ts=100_000.0)
        st.save_atomic(state_path)

        assert n1 == 12, f"expected 12 messages (6 CycleFlush + 1 Liq + 1 Prune + 1 Sweep + 1 V3 ARMED + 1 Hit95 + 1 HB), got {n1}: {sent}"
        joined = "\n".join(sent)
        assert "SOLUSDT Long" not in joined and "DOGEUSDT Short" not in joined
        assert "CycleFlushV1" in joined and "CycleFlushV2" in joined and "CycleFlushV3" in joined
        assert "V3 ARMED" in joined and "ISOLATED LIQUIDATION" in joined and "PRUNE EMERGENCY" in joined
        assert "VAULT SWEEP" in joined and "META $64 -> $95 ALCANZADA" in joined and "HEARTBEAT 4H" in joined
        assert "M1CycleV3-M1Ref=" in joined and "M4CycleV3-M4Ref=" in joined

        # Phase 2: activate --include-tp-arm ALL --tp-tier Micro64 over existing state (respects trades_offset: 0 old trades re-sent),
        # then append new Micro64 + Tier500 + Control2000 trades and verify decoupled Micro64 live format.
        st_live = NotifierState.load(state_path)
        sent_zero: list[str] = []
        n_old = poll_once(
            vdir,
            st_live,
            TelegramSender(dry_run=True, sink=sent_zero.append),
            heartbeat_secs=0.0,
            include_tp_arms=parse_arm_set("ALL"),
            tp_tier="Micro64",
        )
        assert n_old == 0, f"expected 0 re-sent historical trades on offset resume, got {n_old}: {sent_zero}"

        for row in snaps:
            if row["arm"] == "M1CycleV3" and row["tier"] == "Micro64":
                row["wallet_e8"] = 6_402_380_000
                row["unrealized_pnl_e8"] = -14_200_000
                row["vault_locked_e8"] = 0
                row["equity_mtm_e8"] = 999 * SCALE_E8
                row["realized_net_e8"] = 2_380_000
                row["cycle_flush"]["vault_locked_e8"] = 0
        (vdir / "latest_state.json").write_text(
            json.dumps({"run_id": "v4_selftest", "pulse_seq": 10, "ts_ns": base_ns + 750, "events_processed": 1260, "global_max_abs_drift_e8": 0, "snapshots": snaps}),
            encoding="utf-8",
        )
        _app("M1_CycleV3", "trades.jsonl", {
            "trade_id": 101, "arm": "M1CycleV3", "tier": "Micro64", "symbol": "EDENUSDT", "side": "Short",
            "entry_px_e8": 10_000_000, "exit_px_e8": 9_988_000, "close_ts_ns": base_ns + 760,
            "hold_ns": 12_300_000_000, "fee_in_e8": 0, "fee_out_e8": 420_000,
            "net_e8": 2_380_000, "net_bps": 12.0, "exit_reason": "TakeProfitSv", "wallet_after_e8": 6_402_380_000,
        })
        _app("M1_CycleV3", "trades.jsonl", {
            "trade_id": 102, "arm": "M1CycleV3", "tier": "Tier500", "symbol": "EDENUSDT", "side": "Short",
            "entry_px_e8": 10_000_000, "exit_px_e8": 9_988_000, "close_ts_ns": base_ns + 765,
            "net_e8": 18_000_000, "net_bps": 12.0, "exit_reason": "TakeProfitSv", "wallet_after_e8": 50_018_000_000,
        })
        _app("M3_Ref", "trades.jsonl", {
            "trade_id": 103, "arm": "M3Ref", "tier": "Micro64", "symbol": "SOLUSDT", "side": "Long",
            "entry_px_e8": 100 * SCALE_E8, "exit_px_e8": 99_900_000_00, "close_ts_ns": base_ns + 770,
            "hold_secs": 45.0, "fees_e8": 120_000,
            "net_e8": -500_000, "net_bps": -10.0, "exit_reason": "BreakevenDecay", "wallet_after_e8": 6_399_500_000,
        })

        sent_live: list[str] = []
        n_live = poll_once(
            vdir,
            st_live,
            TelegramSender(dry_run=True, sink=sent_live.append),
            heartbeat_secs=0.0,
            include_tp_arms=parse_arm_set("ALL"),
            tp_tier="Micro64",
        )
        assert n_live == 2, f"expected 2 Micro64 trade alerts (1 WIN + 1 LOSS, Tier500 silenced), got {n_live}: {sent_live}"
        sample_msg = next(m for m in sent_live if "M1CycleV3" in m)
        loss_msg = next(m for m in sent_live if "M3Ref" in m)
        assert "🟢 WIN | M1V3 | M1CycleV3 ($64) | EDENUSDT Short" in sample_msg
        assert "Wallet: $64.0238 | Vault: $0.0000 | Neto: +$0.0238" in sample_msg
        assert "uPnL: -$0.1420 (-0.22%) | MTM: $63.8818 (-0.18%)" in sample_msg
        assert "🔴 LOSS | M3R | M3Ref ($64) | SOLUSDT Long" in loss_msg
        for txt in sent_live:
            low = txt.lower()
            assert "razón" not in low and "razon" not in low and "drift" not in low and "opt-in" not in low

        # Phase 3: reload after restart + V3 DISARMED + EOF summary (restore $95 MTM for DISARMED state transition test)
        for row in snaps:
            if row["arm"] == "M1CycleV3" and row["tier"] == "Micro64":
                row["cycle_flush"]["cycle_state"] = "WATCHING"
                row["cycle_flush"]["entry_freeze"] = False
        (vdir / "latest_state.json").write_text(
            json.dumps({"run_id": "v4_selftest", "pulse_seq": 11, "ts_ns": base_ns + 800, "events_processed": 1300, "global_max_abs_drift_e8": 0, "snapshots": snaps}),
            encoding="utf-8",
        )
        (vdir / "summary_all.json").write_text(
            json.dumps({"run_id": "v4_selftest", "global_max_abs_drift_e8": 0, "arm_vaults": [], "summary": {"classification": "DIAGNOSTIC_ABLATION_ONLY", "m_cum_ref": 321, "events_total": 1300, "global_max_abs_drift_e8": 0, "portfolios": snaps}}),
            encoding="utf-8",
        )
        sent2: list[str] = []
        sender2 = TelegramSender(dry_run=True, sink=sent2.append)
        st2 = NotifierState.load(state_path)
        n2 = poll_once(vdir, st2, sender2, heartbeat_secs=14400.0, now_ts=100_010.0)
        st2.save_atomic(state_path)
        assert n2 == 2, f"expected 2 messages (V3 DISARMED + EOF), got {n2}: {sent2}"
        assert "V3 DISARMED" in sent2[0] and "RESUMEN FINAL EOF" in sent2[1]

        # Polling again after EOF produces zero duplicates.
        n3 = poll_once(vdir, NotifierState.load(state_path), TelegramSender(dry_run=True, sink=sent2.append), heartbeat_secs=14400.0, now_ts=120_000.0)
        assert n3 == 0, f"expected 0 duplicates after EOF, got {n3}"

    try:
        print(f"--- SAMPLE TRADE MESSAGE ---\n{sample_msg}\n--- END SAMPLE TRADE MESSAGE ---")
    except UnicodeEncodeError:
        safe_sample = sample_msg.encode("ascii", "ignore").decode("ascii")
        print(f"--- SAMPLE TRADE MESSAGE ---\n{safe_sample}\n--- END SAMPLE TRADE MESSAGE ---")
    print("SELF-TEST PASS (12 immediate+HB + 2 Micro64 live + 2 DISARMED+EOF + 0 restart duplicates, 0 network calls)")
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Dedicated anti-spam Telegram notifier for VORTEX-ALFA-4 (9 isolated vaults).")
    p.add_argument("--vault-dir", default=DEFAULT_VAULT_DIR, help=f"V4 9-vault root directory (default: {DEFAULT_VAULT_DIR})")
    p.add_argument("--state-file", default=DEFAULT_STATE_FILE, help=f"Atomic state JSON path (default: {DEFAULT_STATE_FILE})")
    p.add_argument("--heartbeat-secs", type=float, default=DEFAULT_HEARTBEAT_SECS, help="Comparative heartbeat interval in seconds (default: 14400)")
    p.add_argument("--poll-secs", type=float, default=DEFAULT_POLL_SECS, help="Polling interval in seconds (default: 2.0)")
    p.add_argument("--tag", default=DEFAULT_TAG, help="Fixed message header tag")
    p.add_argument("--include-tp-arm", "--include-tp-arms", dest="include_tp_arm", default="", help="Optional 'ALL' or comma-separated arms for individual normal trade alerts (OFF by default)")
    p.add_argument("--tp-tier", default=DEFAULT_TP_TIER, help=f"Capital tier scope for normal trade alerts (default: {DEFAULT_TP_TIER})")
    p.add_argument("--tiers", default="ALL", help="Global tier filter CSV for critical alerts/tables (default: ALL active tiers)")
    p.add_argument("--dry-run", action="store_true", help="Print formatted messages to stdout without network calls")
    p.add_argument("--once", action="store_true", help="Run a single poll pass and exit")
    p.add_argument("--self-test", action="store_true", help="Run deterministic offline self-test suite and exit")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    _ensure_utf8_stdio()
    args = parse_args(argv)
    if args.self_test:
        return run_self_test()

    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not args.dry_run and (not token or not chat_id):
        sys.stderr.write("[v4-tg] ERROR: TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID must be set in environment.\n")
        return 2

    vault_dir = Path(args.vault_dir)
    state_path = Path(args.state_file)
    tier_filter = parse_tier_filter(args.tiers)
    include_tp_arms = parse_arm_set(args.include_tp_arm)
    sender = TelegramSender(token=token, chat_id=chat_id, dry_run=args.dry_run)
    state = NotifierState.load(state_path)

    stop_requested = False

    def _handle_sig(_signum: int, _frame: Any) -> None:
        nonlocal stop_requested
        stop_requested = True

    for sig in (signal.SIGINT, getattr(signal, "SIGTERM", None)):
        if sig is not None:
            try:
                signal.signal(sig, _handle_sig)
            except (OSError, ValueError):
                pass

    while True:
        poll_once(
            vault_dir,
            state,
            sender,
            tag=args.tag,
            heartbeat_secs=float(args.heartbeat_secs),
            tier_filter=tier_filter,
            include_tp_arms=include_tp_arms,
            tp_tier=args.tp_tier,
        )
        state.save_atomic(state_path)
        if args.once or stop_requested:
            break
        time.sleep(max(0.25, float(args.poll_secs)))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
