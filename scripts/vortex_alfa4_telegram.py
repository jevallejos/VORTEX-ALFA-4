#!/usr/bin/env python3
"""Dedicated anti-spam Telegram notifier for VORTEX-ALFA-4.3 (isolated 16-arm CycleV2, TargetV3/V4, Target01, Fortress V3 & M3/M5/M4 Manual vaults).

Pure Python 3 stdlib (zero external dependencies).
Reads TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID exclusively from process environment
variables (never from files or hardcoded literals, and never prints secrets).
"""

from __future__ import annotations

import argparse
from contextlib import closing
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import re
import signal
import sys
import tempfile
import time
from typing import Any, Callable, Iterator
import urllib.error
import urllib.request

DEFAULT_TAG = "🧬 [VORTEX-ALFA-4.3 | CICLOS $0]"
DEFAULT_VAULT_DIR = "data_local/vault_v4_168h"
DEFAULT_STATE_FILE = "data_local/v4_tg_state.json"
DEFAULT_HEARTBEAT_SECS = 0.0
DEFAULT_POLL_SECS = 2.0
DEFAULT_TIERS = "Tier200"
DEFAULT_INCLUDE_TP_ARMS = "M3CycleV2,M3TargetV3,M5HeavyCycleV2,M5HeavyTargetV3,M4FortressV3,M4TargetV3,M4TargetV4,M4Manual"
DEFAULT_TP_TIER = "Tier200"
M_CUM_V4 = 344

SCALE_E8 = 100_000_000
E8_F = 100_000_000.0
TIER200_W0_E8 = 200 * SCALE_E8
TARGET_300_E8 = 300 * SCALE_E8
TIER100_W0_E8 = 100 * SCALE_E8
TARGET_150_E8 = 150 * SCALE_E8
MAX_TELEGRAM_CHARS = 4096
MAX_SEEN_CRITICAL_KEYS = 4096
MAX_RECENT_PRUNE_EMG = 512
MAX_TRACKED_FILES = 256
MAX_HIT_300_ARMS = 64
MAX_MANUAL_ACKS_PER_POLL = 2048
MAX_JSONL_LINE_BYTES = 16 * 1024 * 1024
PRUNE_EMG_DEDUP_WINDOW_NS = 15_000_000_000
NORMAL_TRADE_EXIT_REASONS: frozenset[str] = frozenset({"TakeProfitSv", "BreakevenDecay"})
_IGNORED_EVENT_TYPES: frozenset[str] = frozenset(
    {
        "markout_update",
        "post_close_update",
        "queue_abort",
        "slot_veto_signal",
        "flight_blackbox_60s",
        "shield_veto_signal",
        "funding_settlement",
        "feeder_status",
        "global_drain_mode_changed",
    }
)

V4_ARMS: tuple[tuple[str, str, str, bool, str], ...] = (
    ("M3Ref", "M3_Ref", "M3R", True, ""),
    ("M3CycleV2", "M3_CycleV2", "M3V2", False, "V2"),
    ("M3TargetV3", "M3_TargetV3", "M3V3", False, "TargetMtmAll"),
    ("M3Target01", "M3_Target01", "M3T1", False, "TargetMtmAll"),
    ("M3Manual", "M3_Manual", "M3M", False, "Manual"),
    ("M5HeavyRef", "M5_Heavy_Ref", "M5R", True, ""),
    ("M5HeavyCycleV2", "M5_Heavy_CycleV2", "M5V2", False, "V2"),
    ("M5HeavyTargetV3", "M5_Heavy_TargetV3", "M5V3", False, "TargetMtmAll"),
    ("M5HeavyTarget01", "M5_Heavy_Target01", "M5T1", False, "TargetMtmAll"),
    ("M5Manual", "M5_Manual", "M5M", False, "Manual"),
    ("M4Ref", "M4_Ref", "M4R", True, ""),
    ("M4FortressV3", "M4_FortressV3", "M4F3", False, "V2+A2.4"),
    ("M4TargetV3", "M4_TargetV3", "M4V3", False, "TargetMtmAll+A2.4"),
    ("M4TargetV4", "M4_TargetV4", "M4V4", False, "TargetMtmAll+A2.4"),
    ("M4Target01", "M4_Target01", "M4T1", False, "TargetMtmAll"),
    ("M4Manual", "M4_Manual", "M4M", False, "Manual+A2.4"),
)

ARM_META: dict[str, tuple[str, str, bool, str]] = {
    arm: (vdir, short, is_ref, cv) for arm, vdir, short, is_ref, cv in V4_ARMS
}
ARM_SHORT: dict[str, str] = {arm: short for arm, _, short, _, _ in V4_ARMS}
REF_ARMS: frozenset[str] = frozenset(arm for arm, _, _, is_ref, _ in V4_ARMS if is_ref)
SILENCED_TARGET01_ARMS: frozenset[str] = frozenset({"M3Target01", "M5HeavyTarget01", "M4Target01"})
FORTRESS_ARMS: frozenset[str] = frozenset({"M4FortressV3"})
STORM_SHIELD_ARMS: frozenset[str] = frozenset({"M4FortressV3", "M4TargetV3", "M4TargetV4", "M4Manual"})
TARGET_ARMS: frozenset[str] = frozenset({"M3TargetV3", "M5HeavyTargetV3", "M4TargetV3", "M4TargetV4", "M3Target01", "M5HeavyTarget01", "M4Target01"})
DIR_DRIFT_ARMS: frozenset[str] = frozenset({"M4TargetV3", "M4TargetV4", "M4Manual"})
MANUAL_ARMS: frozenset[str] = frozenset({"M3Manual", "M5Manual", "M4Manual"})
SILENCED_MANUAL_ARMS: frozenset[str] = frozenset({"M3Manual", "M5Manual"})
TARGET_BPS_BY_ARM: dict[str, dict[str, int]] = {
    "M3TargetV3": {"Tier100": 100, "Tier200": 100, "Tier1000": 100, "Tier2000": 100},
    "M5HeavyTargetV3": {"Tier100": 100, "Tier200": 100, "Tier1000": 100, "Tier2000": 100},
    "M4TargetV3": {"Tier100": 100, "Tier200": 100, "Tier1000": 100, "Tier2000": 100},
    "M4TargetV4": {"Tier100": 300, "Tier200": 300, "Tier1000": 100, "Tier2000": 100},
    "M3Target01": {"Tier100": 10, "Tier200": 10, "Tier1000": 7, "Tier2000": 7},
    "M5HeavyTarget01": {"Tier100": 10, "Tier200": 10, "Tier1000": 7, "Tier2000": 7},
    "M4Target01": {"Tier100": 10, "Tier200": 10, "Tier1000": 7, "Tier2000": 7},
}

CYCLE_DIFF_GROUPS: tuple[tuple[str, tuple[tuple[str, str, str], ...]], ...] = (
    (
        "dM3",
        (
            ("M3CycleV2-M3Ref", "M3CycleV2", "M3Ref"),
            ("M3TargetV3-M3CycleV2", "M3TargetV3", "M3CycleV2"),
            ("M3TargetV3-M3Ref", "M3TargetV3", "M3Ref"),
            ("M3T1-M3Ref", "M3Target01", "M3Ref"),
            ("M3T1-M3V3", "M3Target01", "M3TargetV3"),
            ("M3Manual-M3Ref", "M3Manual", "M3Ref"),
            ("M3Manual-M3CycleV2", "M3Manual", "M3CycleV2"),
        ),
    ),
    (
        "dM5",
        (
            ("M5HeavyCycleV2-M5HeavyRef", "M5HeavyCycleV2", "M5HeavyRef"),
            ("M5HeavyTargetV3-M5HeavyCycleV2", "M5HeavyTargetV3", "M5HeavyCycleV2"),
            ("M5HeavyTargetV3-M5HeavyRef", "M5HeavyTargetV3", "M5HeavyRef"),
            ("M5T1-M5Ref", "M5HeavyTarget01", "M5HeavyRef"),
            ("M5T1-M5V3", "M5HeavyTarget01", "M5HeavyTargetV3"),
            ("M5Manual-M5HeavyRef", "M5Manual", "M5HeavyRef"),
            ("M5Manual-M5HeavyCycleV2", "M5Manual", "M5HeavyCycleV2"),
            ("M5HeavyCycleV2-M3CycleV2", "M5HeavyCycleV2", "M3CycleV2"),
            ("M5HeavyTargetV3-M3TargetV3", "M5HeavyTargetV3", "M3TargetV3"),
            ("M5HeavyRef-M3Ref", "M5HeavyRef", "M3Ref"),
        ),
    ),
    (
        "dM4",
        (
            ("M4FortressV3-M4Ref", "M4FortressV3", "M4Ref"),
            ("M4TargetV3-M4FortressV3", "M4TargetV3", "M4FortressV3"),
            ("M4TargetV3-M4Ref", "M4TargetV3", "M4Ref"),
            ("M4TargetV4-M4FortressV3", "M4TargetV4", "M4FortressV3"),
            ("M4TargetV4-M4TargetV3", "M4TargetV4", "M4TargetV3"),
            ("M4TargetV4-M4Ref", "M4TargetV4", "M4Ref"),
            ("M4T1-M4Ref", "M4Target01", "M4Ref"),
            ("M4T1-M4V3", "M4Target01", "M4TargetV3"),
            ("M4FortressV3-M3CycleV2", "M4FortressV3", "M3CycleV2"),
            ("M4Manual-M4Ref", "M4Manual", "M4Ref"),
            ("M4Manual-M4FortressV3", "M4Manual", "M4FortressV3"),
        ),
    ),
    (
        "dRef",
        (
            ("M4Ref-M3Ref", "M4Ref", "M3Ref"),
        ),
    ),
)

_RUST_ARM_TOKENS: dict[str, str] = {
    "M3Ref": "M3_REF",
    "M3CycleV2": "M3_CYCLE_V2",
    "M3TargetV3": "M3_TARGET_V3",
    "M3Target01": "M3_TARGET_01",
    "M3Manual": "M3_MANUAL",
    "M5HeavyRef": "M5_HEAVY_REF",
    "M5HeavyCycleV2": "M5_HEAVY_CYCLE_V2",
    "M5HeavyTargetV3": "M5_HEAVY_TARGET_V3",
    "M5HeavyTarget01": "M5_HEAVY_TARGET_01",
    "M5Manual": "M5_MANUAL",
    "M4Ref": "M4_REF",
    "M4FortressV3": "M4_FORTRESS_V3",
    "M4TargetV3": "M4_TARGET_V3",
    "M4TargetV4": "M4_TARGET_V4",
    "M4Target01": "M4_TARGET_01",
    "M4Manual": "M4_MANUAL",
}

ARM_ALIASES: dict[str, str] = {}
for _arm, _vdir, _short, _ref, _cv in V4_ARMS:
    _extra = (f"{_short[:2]}-{_short[2:]}",) if len(_short) > 2 else ()
    for _tok in (_arm, _vdir, _short, _RUST_ARM_TOKENS[_arm], *_extra):
        ARM_ALIASES[_tok] = _arm
        ARM_ALIASES[_tok.upper().replace("_", "").replace("-", "").replace(" ", "")] = _arm

TIER_ORDER: dict[str, int] = {
    "Tier100": 100,
    "Tier200": 200,
    "Tier1000": 1000,
    "Tier2000": 2000,
}

TIER_LABELS: dict[str, str] = {
    "Tier100": "$100",
    "Tier200": "$200",
    "Tier1000": "$1,000",
    "Tier2000": "$2,000",
}

_TIER_ALIASES: dict[str, str] = {
    "tier100": "Tier100",
    "100": "Tier100",
    "tier200": "Tier200",
    "200": "Tier200",
    "tier1000": "Tier1000",
    "1000": "Tier1000",
    "tier2000": "Tier2000",
    "2000": "Tier2000",
}

_SECRET_URL_RE = re.compile(r"bot\d+:[A-Za-z0-9_-]{8,}")


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconf = stream.reconfigure if hasattr(stream, "reconfigure") else None
        if not callable(reconf):
            continue
        try:
            reconf(encoding="utf-8", errors="replace")
        except (OSError, ValueError):
            continue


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
    """Normalize a V4.3 arm identifier into canonical PascalCase (or '' if unknown)."""
    s = str(raw or "").strip()
    if not s:
        return ""
    if s in ARM_ALIASES:
        return ARM_ALIASES[s]
    comp = s.upper().replace("_", "").replace("-", "").replace(" ", "")
    return ARM_ALIASES.get(comp, "")


def format_arm_label(raw: Any) -> str:
    """Return human-readable label like 'M3V2 | M3CycleV2'."""
    arm = norm_arm(raw)
    if not arm:
        return str(raw or "-")
    short = ARM_SHORT.get(arm, arm)
    return arm if short == arm else f"{short} | {arm}"


def norm_tier(raw: Any) -> str:
    """Normalize a V4.3 capital tier name ('Tier100', 'Tier200', 'Tier1000', 'Tier2000', etc.)."""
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
        return f"Tier{int(num)}"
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
    return (w0_usd if w0_usd < 10**9 else 100) * SCALE_E8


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
    """Parse CSV arm list, 'ALL'/'*', or 'NONE'/'OFF'/'' into canonical V4.3 arm names."""
    s_raw = str(raw or "").strip()
    if not s_raw or s_raw.upper() in ("NONE", "OFF", "0", "FALSE"):
        return set()
    out: set[str] = set()
    for tok in s_raw.split(","):
        s = tok.strip()
        if not s:
            continue
        up = s.upper()
        if up in ("NONE", "OFF"):
            return set()
        if up in ("ALL", "*"):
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


def _extract_cycle_flush_dict(
    snap: dict[str, Any],
    reg_tr: dict[str, Any] | None = None,
    sum_tr: dict[str, Any] | None = None,
) -> dict[str, Any]:
    for obj in (snap, reg_tr, sum_tr):
        if isinstance(obj, dict) and isinstance(obj.get("cycle_flush"), dict):
            return obj["cycle_flush"]
    return {}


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

    cf = _extract_cycle_flush_dict(snap, reg_tr, sum_tr)

    vl_raw: Any = None
    for cand in (
        cf.get("vault_locked_e8"),
        snap.get("vault_locked_e8"),
        (sum_tr or {}).get("vault_locked_e8"),
        (reg_tr or {}).get("vault_locked_e8"),
    ):
        if cand is not None:
            vl_raw = cand
            break

    mr_raw = next(
        (
            obj.get("manual_reserve_e8")
            for obj in (snap, reg_tr, sum_tr, cf)
            if isinstance(obj, dict) and obj.get("manual_reserve_e8") is not None
        ),
        None,
    )
    manual_reserve_e8 = max(0, _i(mr_raw, 0))

    if vl_raw is not None:
        vault_locked_e8 = _i(vl_raw)
    elif snap.get("equity_mtm_e8") is not None:
        vault_locked_e8 = max(0, _i(snap.get("equity_mtm_e8")) - op_wallet_e8 - upnl_e8 - manual_reserve_e8)
    else:
        vault_locked_e8 = 0

    e_total_mtm_e8 = op_wallet_e8 + upnl_e8 + vault_locked_e8 + manual_reserve_e8
    return op_wallet_e8, upnl_e8, vault_locked_e8, e_total_mtm_e8


_CANONICAL_TRACKED_KEYS: frozenset[str] = frozenset(
    f"{vdir}/{fn}"
    for _, vdir, _, _, _ in V4_ARMS
    for fn in ("events.jsonl", "trades.jsonl", "regime_1m.jsonl")
)


def _bounded_file_map(mapping: dict[str, int], max_items: int) -> dict[str, int]:
    """Bound tracked file state to max_items, keeping canonical V4_ARMS vault keys first."""
    if max_items <= 0:
        return {}
    if len(mapping) <= max_items:
        return dict(mapping)
    out: dict[str, int] = {}
    extras: list[tuple[str, int]] = []
    for k, v in mapping.items():
        if k in _CANONICAL_TRACKED_KEYS:
            if len(out) < max_items:
                out[k] = v
        else:
            extras.append((k, v))
    rem = max_items - len(out)
    if rem > 0 and extras:
        for k, v in extras[-rem:]:
            out[k] = v
    return out


def _prune_oldest_ts(mapping: dict[str, int], max_items: int) -> None:
    """Evict oldest timestamp entries in-place until len(mapping) <= max_items."""
    excess = len(mapping) - max(0, max_items)
    if excess > 0:
        for old_k, _ in sorted(mapping.items(), key=lambda kv: kv[1])[:excess]:
            mapping.pop(old_k, None)


@dataclass
class NotifierState:
    """Atomic persistent cursor and anti-duplicate registry."""

    version: int = 4
    file_offsets: dict[str, int] = field(default_factory=dict)
    file_inodes: dict[str, int] = field(default_factory=dict)
    seen_critical_keys: list[str] = field(default_factory=list)
    recent_prune_emg_ts: dict[str, int] = field(default_factory=dict)
    hit_300_arms: list[str] = field(default_factory=list)
    last_heartbeat_ts: float = 0.0
    eof_run_id: str = ""
    _seen_set: set[str] = field(default_factory=set, init=False, repr=False)
    _dirty: bool = field(default=False, init=False, repr=False)

    def __post_init__(self) -> None:
        self.seen_critical_keys = list(dict.fromkeys(self.seen_critical_keys))[-MAX_SEEN_CRITICAL_KEYS:]
        self._seen_set = set(self.seen_critical_keys)
        _prune_oldest_ts(self.recent_prune_emg_ts, MAX_RECENT_PRUNE_EMG)
        self.hit_300_arms = list(dict.fromkeys(self.hit_300_arms))[-MAX_HIT_300_ARMS:]
        self.file_offsets = _bounded_file_map(self.file_offsets, MAX_TRACKED_FILES)
        self.file_inodes = _bounded_file_map(self.file_inodes, MAX_TRACKED_FILES)

    @property
    def dirty(self) -> bool:
        return self._dirty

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
            del self.seen_critical_keys[:drop]
            for k in removed:
                self._seen_set.discard(k)
        self._dirty = True

    def is_recent_prune_emg(self, key: str, ts_ns: int) -> bool:
        prev = self.recent_prune_emg_ts.get(key)
        if prev is None:
            return False
        if ts_ns <= 0 or prev <= 0:
            return True
        return abs(ts_ns - prev) <= PRUNE_EMG_DEDUP_WINDOW_NS

    def note_prune_emg(self, key: str, ts_ns: int) -> None:
        self.recent_prune_emg_ts[key] = ts_ns
        if len(self.recent_prune_emg_ts) > MAX_RECENT_PRUNE_EMG:
            _prune_oldest_ts(self.recent_prune_emg_ts, MAX_RECENT_PRUNE_EMG)
        self._dirty = True

    def _set_tracked_int(self, mapping: dict[str, int], key: str, val: int) -> None:
        norm_val = max(0, int(val))
        if mapping.get(key) == norm_val:
            return
        mapping[key] = norm_val
        if len(mapping) > MAX_TRACKED_FILES:
            bounded = _bounded_file_map(mapping, MAX_TRACKED_FILES)
            mapping.clear()
            mapping.update(bounded)
        self._dirty = True

    def set_file_offset(self, key: str, offset: int) -> None:
        self._set_tracked_int(self.file_offsets, key, offset)

    def set_file_inode(self, key: str, ino: int) -> None:
        self._set_tracked_int(self.file_inodes, key, ino)

    def has_hit_300(self, arm: str) -> bool:
        return arm in self.hit_300_arms

    def mark_hit_300(self, arm: str) -> None:
        if arm and arm not in self.hit_300_arms:
            self.hit_300_arms.append(arm)
            if len(self.hit_300_arms) > MAX_HIT_300_ARMS:
                del self.hit_300_arms[: len(self.hit_300_arms) - MAX_HIT_300_ARMS]
            self._dirty = True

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
            hit_300_arms=[str(x) for x in (raw.get("hit_300_arms") or [])],
            last_heartbeat_ts=_f(raw.get("last_heartbeat_ts"), 0.0),
            eof_run_id=str(raw.get("eof_run_id") or ""),
        )

    def save_atomic(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        bounded_prune = dict(self.recent_prune_emg_ts)
        _prune_oldest_ts(bounded_prune, MAX_RECENT_PRUNE_EMG)
        payload = json.dumps(
            {
                "version": 4,
                "file_offsets": _bounded_file_map(self.file_offsets, MAX_TRACKED_FILES),
                "file_inodes": _bounded_file_map(self.file_inodes, MAX_TRACKED_FILES),
                "seen_critical_keys": self.seen_critical_keys[-MAX_SEEN_CRITICAL_KEYS:],
                "recent_prune_emg_ts": bounded_prune,
                "hit_300_arms": list(dict.fromkeys(self.hit_300_arms))[-MAX_HIT_300_ARMS:],
                "last_heartbeat_ts": self.last_heartbeat_ts,
                "eof_run_id": self.eof_run_id,
            },
            separators=(",", ":"),
            ensure_ascii=True,
        )
        fd, tmp_name = tempfile.mkstemp(prefix=".v4_tg_state_", dir=str(path.parent))
        tmp_path = Path(tmp_name)
        fd_owned = True
        try:
            fh = os.fdopen(fd, "w", encoding="utf-8", newline="\n")
            fd_owned = False
            with fh:
                fh.write(payload + "\n")
                fh.flush()
                os.fsync(fh.fileno())
            for attempt in range(5):
                try:
                    os.replace(tmp_path, path)
                    self._dirty = False
                    return
                except PermissionError:
                    if attempt == 4:
                        raise
                    time.sleep(0.01 * (attempt + 1))
        except BaseException:
            if fd_owned:
                try:
                    os.close(fd)
                except OSError as close_exc:
                    sys.stderr.write(f"[v4-tg] WARN: failed closing temp fd: {close_exc}\n")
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
                    status = int((resp.status if hasattr(resp, "status") else 200) or 200)
                    raw_resp = resp.read().decode("utf-8", errors="replace")
                self._last_sent_mono = self.clock_fn()
                if 200 <= status < 300:
                    try:
                        parsed = json.loads(raw_resp)
                    except ValueError:
                        parsed = None
                    if isinstance(parsed, dict) and parsed.get("ok") is False:
                        desc = redact_secrets(str(parsed.get("description") or "ok=false"), self.token, self.chat_id)
                        sys.stderr.write(f"[v4-tg] WARN: Telegram API rejected message: {desc}\n")
                        return False
                    self.sent_count += 1
                    return True
                sys.stderr.write(f"[v4-tg] WARN: unexpected HTTP {status} from Telegram API\n")
            except urllib.error.HTTPError as exc:
                self._last_sent_mono = self.clock_fn()
                try:
                    err_body = exc.read().decode("utf-8", errors="replace")
                except OSError:
                    err_body = ""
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
    arm_norm = norm_arm(ev.get("arm"))
    arm_lbl = format_arm_label(ev.get("arm"))
    tier = norm_tier(ev.get("tier"))
    tier_lbl = f"{format_tier_label(tier)} {tier}".strip()
    raw_var = str(ev.get("variant") or "").strip()
    norm_var = raw_var.upper().replace("_", "").replace("CYCLEFLUSH", "")
    is_manual = (norm_var == "MANUAL") or (arm_norm in MANUAL_ARMS)
    is_target = (not is_manual) and (
        norm_var == "TARGETMTMALL"
        or _i(ev.get("target_bps")) > 0
        or ev.get("vault_swept_e8") is not None
        or arm_norm in TARGET_ARMS
    )
    cyc_num = _i(ev.get("cycle_num"), 0)
    elapsed_h = _f(ev.get("cycle_elapsed_secs")) / 3600.0
    g_raw = ev.get("cycle_op_gain_e8")
    g_op_e8 = _i(g_raw) if g_raw is not None else _i(ev.get("g_cycle_e8"))
    if g_op_e8 == 0 and ev.get("g_cycle_e8") is not None:
        g_op_e8 = _i(ev.get("g_cycle_e8"))
    liq_debt_e8 = _i(ev.get("liq_debt_e8"))
    debt_paid_e8 = _i(ev["debt_paid_e8"]) if ev.get("debt_paid_e8") is not None else _i(ev.get("liq_debt_paid_e8"))
    vl_after_e8 = _i(ev.get("vault_locked_after_e8"))
    cap_ret_e8 = _i(ev.get("capital_retained_e8"))
    op_after_e8 = _i(ev.get("op_wallet_after_e8"))
    taker_fills = _i(ev.get("taker_fills"))
    drift_e8 = _i(ev.get("drift_e8"))
    if is_manual:
        closed_pos = _i(ev["closed_positions"]) if ev.get("closed_positions") is not None else _i(ev.get("reds_closed"))
        start_w_op_e8 = (
            _i(ev["cycle_start_w_op_e8"])
            if ev.get("cycle_start_w_op_e8") is not None
            else max(0, op_after_e8 - cap_ret_e8)
        )
        realizable_eq_e8 = (
            _i(ev["realizable_equity_e8"])
            if ev.get("realizable_equity_e8") is not None
            else (start_w_op_e8 + g_op_e8)
        )
        vt_e8 = _i(ev.get("vault_transfer_e8"))
        net_post_e8 = _i(ev.get("net_post_e8")) if ev.get("net_post_e8") is not None else g_op_e8
        return "\n".join(
            [
                tag,
                f"🧰 MANUAL CYCLE FLUSH (#{cyc_num}) | {arm_lbl} ({tier_lbl})",
                f"Duracion ciclo: {elapsed_h:.2f}h | W_op inicio: {fmt_usd(start_w_op_e8)} -> Eq realizable: {fmt_usd(realizable_eq_e8)} (Net post: {fmt_usd_signed(net_post_e8)})",
                f"debt_paid: {fmt_usd(debt_paid_e8)} | liq_debt: {fmt_usd(liq_debt_e8)} | vault_swept: +{fmt_usd(vt_e8)}",
                f"VaultLocked: {fmt_usd(vl_after_e8)} | Capital compuesto: {fmt_usd_signed(cap_ret_e8)} -> OpWallet: {fmt_usd(op_after_e8)}",
                f"Posiciones cerradas: {closed_pos} | taker={taker_fills} | drift_e8={drift_e8}",
            ]
        )
    if is_target:
        target_bps = _i(ev.get("target_bps")) or TARGET_BPS_BY_ARM.get(arm_norm, {}).get(tier, 100)
        target_pct = target_bps / 100.0
        t_fmt = ".2f" if target_bps < 100 else ".1f"
        closed_pos = _i(ev["closed_positions"]) if ev.get("closed_positions") is not None else _i(ev.get("reds_closed"))
        swept_e8 = _i(ev["vault_swept_e8"]) if ev.get("vault_swept_e8") is not None else _i(ev.get("vault_transfer_e8"))
        start_w_op_e8 = (
            _i(ev["cycle_start_w_op_e8"])
            if ev.get("cycle_start_w_op_e8") is not None
            else max(0, op_after_e8 - cap_ret_e8)
        )
        realizable_eq_e8 = (
            _i(ev["realizable_equity_e8"])
            if ev.get("realizable_equity_e8") is not None
            else (start_w_op_e8 + g_op_e8)
        )
        return "\n".join(
            [
                tag,
                f"🎯 CYCLE TARGET FLUSH (TargetMtmAll #{cyc_num} | +{target_pct:{t_fmt}}% / {target_bps}bps) | {arm_lbl} ({tier_lbl})",
                f"Duracion ciclo: {elapsed_h:.2f}h | W_op inicio: {fmt_usd(start_w_op_e8)} -> Eq realizable: {fmt_usd(realizable_eq_e8)} (G_c: {fmt_usd_signed(g_op_e8)})",
                f"debt_paid: {fmt_usd(debt_paid_e8)} | liq_debt: {fmt_usd(liq_debt_e8)} | vault_swept: +{fmt_usd(swept_e8)}",
                f"VaultLocked: {fmt_usd(vl_after_e8)} | Capital compuesto: {fmt_usd_signed(cap_ret_e8)} -> OpWallet: {fmt_usd(op_after_e8)}",
                f"Posiciones cerradas: {closed_pos} | taker={taker_fills} | drift_e8={drift_e8}",
            ]
        )

    cf_lbl = f"CycleFlush{norm_var}" if norm_var == "V2" else "CycleFlush"
    red_e8 = _i(ev.get("actual_red_cost_e8"))
    net_post_e8 = _i(ev.get("net_post_e8")) if ev.get("net_post_e8") is not None else (g_op_e8 - red_e8)
    ratio_pct = _f(ev.get("ratio_pct"))
    theta_pct = _f(ev.get("theta_pct"))
    actual_red_pct = (red_e8 / float(g_op_e8) * 100.0) if g_op_e8 > 0 else ratio_pct
    vt_e8 = _i(ev.get("vault_transfer_e8"))
    rem_surplus_e8 = max(0, max(0, net_post_e8) - debt_paid_e8)
    vt_pct = (vt_e8 / float(rem_surplus_e8) * 100.0) if rem_surplus_e8 > 0 else 0.0
    vt_note = "50%" if (rem_surplus_e8 > 0 and vt_e8 > 0 and abs(vt_pct - 50.0) <= 1.0) else f"{vt_pct:.1f}% / candado HWM"
    reds_closed = _i(ev.get("reds_closed"))
    babies_spared = _i(ev.get("babies_spared"))
    return "\n".join(
        [
            tag,
            f"🔄 CYCLE FLUSH ({cf_lbl} #{cyc_num}) | {arm_lbl} ({tier_lbl})",
            f"Duracion ciclo: {elapsed_h:.2f}h | G_c: {fmt_usd(g_op_e8)} | Rojas: {fmt_usd(red_e8)} ({actual_red_pct:.2f}% | r={ratio_pct:.2f}% <= theta={theta_pct:.2f}%)",
            f"debt_paid: {fmt_usd(debt_paid_e8)} | liq_debt: {fmt_usd(liq_debt_e8)} | to_vault ({vt_note}): +{fmt_usd(vt_e8)}",
            f"VaultLocked: {fmt_usd(vl_after_e8)} | Capital compuesto: {fmt_usd_signed(cap_ret_e8)} -> OpWallet: {fmt_usd(op_after_e8)}",
            f"Rojas cerradas: {reds_closed} | babies_spared={babies_spared} | taker={taker_fills} | drift_e8={drift_e8}",
        ]
    )


def format_dir_drift_alert(ev: dict[str, Any], tag: str) -> str:
    """Format EXP_05_DIR_DRIFT (DirDrift) shield veto alert cleanly."""
    arm_lbl = format_arm_label(ev.get("arm"))
    tier = norm_tier(ev.get("tier"))
    tier_lbl = f"{format_tier_label(tier)} {tier}".strip()
    symbol = str(ev.get("symbol") or "-").upper()
    side = str(ev.get("side") or "-")
    drift_6h = _f(ev.get("dir_drift_6h_bps"))
    sigma_60 = _f(ev.get("sigma_60s_bps"))
    vetoes_cnt = _i(ev.get("dir_drift_vetoes"))
    extra = f" | Vetos acum: {vetoes_cnt}" if vetoes_cnt > 0 else ""
    return "\n".join(
        [
            tag,
            f"🛡️ DIR DRIFT VETO (EXP_05 DirDrift) | {arm_lbl} ({tier_lbl}) | {symbol} {side}",
            f"dir_drift_6h_bps: {drift_6h:+.2f} bps | sigma_60s: {sigma_60:.2f} bps | mid: {fmt_px(ev.get('mid_e8'))}{extra}",
        ]
    )


def format_liquidation_alert(
    ev: dict[str, Any],
    tag: str,
    from_trade: bool = False,
    portfolio: dict[str, Any] | None = None,
) -> str:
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
    if ev.get("liq_debt_e8") is not None:
        liq_debt_e8 = _i(ev.get("liq_debt_e8"))
    elif isinstance(portfolio, dict) and portfolio.get("liq_debt_e8") is not None:
        liq_debt_e8 = _i(portfolio.get("liq_debt_e8"))
    else:
        liq_debt_e8 = 0
    if from_trade:
        tail = f"Neto: {net_txt} | Wallet restante: {fmt_usd(ev.get('wallet_after_e8'))} | LiqDebt acum: {fmt_usd(liq_debt_e8)}"
    else:
        tail = f"Neto: {net_txt} | Margen perdido: {fmt_usd(ev.get('margin_lost_e8'))} | LiqDebt acum: {fmt_usd(liq_debt_e8)}"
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


def format_hit_300_alert(
    arm: str,
    op_wallet_e8: int,
    upnl_e8: int,
    vault_locked_e8: int,
    e_total_e8: int,
    tag: str,
) -> str:
    arm_lbl = format_arm_label(arm)
    pct_vs_200 = ((e_total_e8 - TIER200_W0_E8) / float(TIER200_W0_E8)) * 100.0
    return "\n".join(
        [
            tag,
            f"🏆 META $200 -> $300 ALCANZADA | {arm_lbl} ($200 Tier200)",
            f"E_total_MTM: {fmt_usd(e_total_e8)} (+{pct_vs_200:.2f}% vs $200 | umbral +50.00% cruzado)",
            f"OpWallet: {fmt_usd(op_wallet_e8)} | uPnL: {fmt_usd_signed(upnl_e8)} | VaultLocked: {fmt_usd(vault_locked_e8)}",
        ]
    )


format_hit_150_alert = format_hit_300_alert


def _extract_compound_e8(
    snap: dict[str, Any],
    reg_tr: dict[str, Any] | None = None,
    sum_tr: dict[str, Any] | None = None,
) -> int:
    cf = _extract_cycle_flush_dict(snap, reg_tr, sum_tr)
    for cand in (
        snap.get("compound_e8"),
        (sum_tr or {}).get("compound_e8"),
        (reg_tr or {}).get("compound_e8"),
        cf.get("compound_e8"),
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
        cf = _extract_cycle_flush_dict(snap, reg_tr, sum_tr)
        mr_raw = next(
            (obj.get("manual_reserve_e8") for obj in (snap, reg_tr, sum_tr, cf) if isinstance(obj, dict) and obj.get("manual_reserve_e8") is not None),
            None,
        )
        manual_reserve_e8 = max(0, _i(mr_raw, 0))
        mw_raw = next(
            (obj.get("manual_win_mod5") for obj in (snap, reg_tr, sum_tr, cf) if isinstance(obj, dict) and obj.get("manual_win_mod5") is not None),
            None,
        )
        manual_win_mod5 = max(0, _i(mw_raw, 0))
        realized_net_e8 = (
            _i(snap["realized_net_e8"])
            if snap.get("realized_net_e8") is not None
            else (op_wallet_e8 + vault_locked_e8 + manual_reserve_e8 - w0_e8)
        )
        liq_debt_raw = (
            cf.get("liq_debt_e8")
            if cf.get("liq_debt_e8") is not None
            else (snap.get("liq_debt_e8") if snap.get("liq_debt_e8") is not None else (reg_tr or {}).get("liq_debt_e8"))
        )
        liq_debt_e8 = _i(liq_debt_raw, 0)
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
            "manual_reserve_e8": manual_reserve_e8,
            "manual_win_mod5": manual_win_mod5,
            "upnl_e8": upnl_e8,
            "upnl_pct_cap": upnl_pct_cap,
            "e_total_mtm_e8": e_total_mtm_e8,
            "mtm_pct": mtm_pct,
            "realized_net_e8": realized_net_e8,
            "liq_debt_e8": liq_debt_e8,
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
        manual_reserve_e8 = max(0, _i(portfolio.get("manual_reserve_e8"), 0))
        upnl_e8 = _i(portfolio.get("upnl_e8"), 0)
        e_total_mtm_e8 = op_wallet_e8 + upnl_e8 + vault_locked_e8 + manual_reserve_e8
        if portfolio.get("realized_net_e8") is not None:
            realized_net_e8 = _i(portfolio.get("realized_net_e8"), op_wallet_e8 + vault_locked_e8 + manual_reserve_e8 - w0_e8)
        else:
            realized_net_e8 = op_wallet_e8 + vault_locked_e8 + manual_reserve_e8 - w0_e8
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
        mr_raw = tr.get("manual_reserve_after_e8") if tr.get("manual_reserve_after_e8") is not None else tr.get("manual_reserve_e8")
        manual_reserve_e8 = max(0, _i(mr_raw, 0))
        upnl_e8 = 0
        e_total_mtm_e8 = op_wallet_e8 + upnl_e8 + vault_locked_e8 + manual_reserve_e8
        realized_net_e8 = op_wallet_e8 + vault_locked_e8 + manual_reserve_e8 - w0_e8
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


def format_manual_position_close_alert(
    trade: dict[str, Any],
    tag: str,
    portfolio: dict[str, Any] | None = None,
) -> str:
    """Format immediate alert for 1-by-1 ManualPositionClose on manual arms (with 30m cooldown and F1/5 note)."""
    arm_lbl = format_arm_label(trade.get("arm"))
    tier = norm_tier(trade.get("tier"))
    tier_lbl = format_tier_label(tier)
    symbol = str(trade.get("symbol") or "-").upper()
    side = str(trade.get("side") or "-")
    net_e8 = _i(trade.get("net_e8"))
    net_bps = _f(trade.get("net_bps"))
    fees_e8 = extract_fees_e8(trade)
    hold_secs = extract_hold_secs(trade)
    port_l1, port_l2 = _format_portfolio_lines(tier, portfolio, trade)
    reimb_e8 = max(0, _i(trade.get("reserve_reimbursed_e8"), 0))
    if trade.get("manual_reserve_after_e8") is not None:
        mr_after_e8 = max(0, _i(trade.get("manual_reserve_after_e8"), 0))
    elif trade.get("manual_reserve_e8") is not None:
        mr_after_e8 = max(0, _i(trade.get("manual_reserve_e8"), 0))
    elif isinstance(portfolio, dict) and portfolio.get("manual_reserve_e8") is not None:
        mr_after_e8 = max(0, _i(portfolio.get("manual_reserve_e8"), 0))
    else:
        mr_after_e8 = 0
    lines = [
        tag,
        f"🖐️ MANUAL POSITION CLOSE (1-a-1 | Cooldown 30m) | {arm_lbl} ({tier_lbl}) | {symbol} {side}",
        f"Entry: {fmt_px(trade.get('entry_px_e8'))} -> Exit: {fmt_px(trade.get('exit_px_e8'))} ({net_bps:+.2f} bps)",
        f"Neto: {fmt_usd_signed_plus(net_e8)} | Fees: {fmt_usd(fees_e8)} | Hold: {hold_secs:.1f}s",
        port_l1,
        port_l2,
    ]
    if reimb_e8 > 0:
        lines.append(f"Fondo 1/5: +{fmt_usd(reimb_e8, 2)} cubierto | Saldo F1/5: {fmt_usd(mr_after_e8, 2)}")
    return "\n".join(lines)


def _compact_cycle_col(arm: str, tier: str, snap: dict[str, Any], sum_tr: dict[str, Any] | None, reg_tr: dict[str, Any] | None) -> str:
    _, _, is_ref, _ = ARM_META[arm]
    if is_ref:
        phase = str((sum_tr or {}).get("treasury_phase") or (reg_tr or {}).get("treasury_phase") or "OptA+")
        liq = _i(snap.get("liquidations_count"))
        drift = _i(snap.get("max_abs_drift_e8"))
        return f"{phase} | L:{liq} D:{drift}"
    cf = _extract_cycle_flush_dict(snap, reg_tr, sum_tr)
    vb = snap.get("veto_breakdown") if isinstance(snap.get("veto_breakdown"), dict) else {}
    ss = _i(snap.get("storm_shield_vetoes") if snap.get("storm_shield_vetoes") is not None else ((reg_tr or {}).get("storm_shield_vetoes") if (reg_tr or {}).get("storm_shield_vetoes") is not None else vb.get("storm_shield")))
    dd = _i(snap.get("dir_drift_vetoes") if snap.get("dir_drift_vetoes") is not None else ((reg_tr or {}).get("dir_drift_vetoes") if (reg_tr or {}).get("dir_drift_vetoes") is not None else vb.get("dir_drift")))
    cyc_n = _i(cf.get("cycles_completed"))
    el_h = _f(cf.get("cycle_elapsed_h"))
    debt_e8 = _i(cf.get("liq_debt_e8"))
    debt_tag = f" Dbt:{fmt_usd(debt_e8, 2)}" if debt_e8 > 0 else ""
    ss_tag = f" SS:{ss}" if (arm in STORM_SHIELD_ARMS or ss > 0) else ""
    dd_tag = f" DD:{dd}" if (arm in DIR_DRIFT_ARMS or dd > 0) else ""
    if arm in TARGET_ARMS:
        st = str(cf.get("cycle_state") or "TARGET_ARMED")
        short_st = "TGT" if st == "TARGET_ARMED" else st
        tbps = _i(cf.get("target_bps")) or TARGET_BPS_BY_ARM.get(arm, {}).get(tier, 100)
        tfmt = ".2f" if tbps < 100 else ".1f"
        return f"{short_st}+{tbps / 100.0:{tfmt}}% {el_h:.1f}h C:{cyc_n}{debt_tag}{ss_tag}{dd_tag}"
    if arm in MANUAL_ARMS:
        mr_raw = next((o.get("manual_reserve_e8") for o in (snap, reg_tr, sum_tr, cf) if isinstance(o, dict) and o.get("manual_reserve_e8") is not None), None)
        mw_raw = next((o.get("manual_win_mod5") for o in (snap, reg_tr, sum_tr, cf) if isinstance(o, dict) and o.get("manual_win_mod5") is not None), None)
        mr_e8 = max(0, _i(mr_raw, 0))
        mw_mod5 = max(0, _i(mw_raw, 0))
        return f"MAN {el_h:.1f}h C:{cyc_n} F1/5:{fmt_usd(mr_e8, 2)}({mw_mod5}/5){debt_tag}{ss_tag}{dd_tag}"
    st = str(cf.get("cycle_state") or "LOCKED_24H")
    short_st = {
        "LOCKED_24H": "LOCK",
        "WATCHING": "WATCH",
    }.get(st, st)
    r_pct = _f(cf.get("ratio_pct"))
    th_pct = _f(cf.get("theta_pct"))
    return f"{short_st} {el_h:.1f}h r:{r_pct:.1f}/{th_pct:.1f}% C:{cyc_n}{debt_tag}{ss_tag}"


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
        if arm in ARM_META:
            if tier_filter and (not tier or tier not in tier_filter):
                continue
            if not tier:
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
            cyc_col = _compact_cycle_col(arm, tier, snap, sum_tr, reg_tr)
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


def _iter_new_jsonl_rows(
    path: Path,
    key: str,
    state: NotifierState,
    *,
    max_line_bytes: int = MAX_JSONL_LINE_BYTES,
) -> Iterator[tuple[int, dict[str, Any]]]:
    """Stream complete JSONL lines from saved byte offset in O(1) RAM."""
    if not path.is_file():
        return
    try:
        st = path.stat()
    except OSError:
        return

    ino = _i(st.st_ino, 0)
    prev_ino = state.file_inodes.get(key, 0)
    offset = state.file_offsets.get(key, 0)
    if st.st_size < offset or (ino > 0 and prev_ino > 0 and ino != prev_ino):
        offset = 0
        if key in state.file_offsets and state.file_offsets[key] != 0:
            state.set_file_offset(key, 0)
    state.set_file_inode(key, ino)
    if st.st_size == offset:
        return

    try:
        with path.open("rb") as fh:
            fh.seek(offset)
            while True:
                line = fh.readline(max_line_bytes)
                if not line:
                    break
                if not line.endswith(b"\n"):
                    if len(line) < max_line_bytes:
                        break
                    rem = fh.readline()
                    if not rem or not rem.endswith(b"\n"):
                        break
                    yield fh.tell(), {}
                    continue
                end_off = fh.tell()
                txt = line.decode("utf-8", errors="replace").strip()
                if not txt:
                    yield end_off, {}
                    continue
                try:
                    obj = json.loads(txt)
                    yield end_off, obj if isinstance(obj, dict) else {}
                except ValueError:
                    yield end_off, {}
    except OSError:
        return


def _lookup_manual_ack(
    events_path: Path | None,
    tier: str,
    tid: int,
    sym: str,
    side: str,
) -> tuple[int, int] | None:
    """Tail recent events.jsonl for matching manual_command_ack reserve reimbursement."""
    if events_path is None or not events_path.is_file():
        return None
    try:
        with events_path.open("rb") as fh:
            fh.seek(0, os.SEEK_END)
            size = fh.tell()
            fh.seek(max(0, size - 65536))
            lines = fh.read().decode("utf-8", errors="replace").splitlines()
    except OSError:
        return None
    for raw_ln in reversed(lines):
        s = raw_ln.strip()
        if not s or "manual_command_ack" not in s:
            continue
        try:
            obj = json.loads(s)
        except ValueError:
            continue
        if not isinstance(obj, dict) or str(obj.get("event_type") or "").strip().lower() != "manual_command_ack":
            continue
        if norm_tier(obj.get("tier")) != tier:
            continue
        if tid > 0 and _i(obj.get("trade_id"), 0) == tid:
            return _i(obj.get("reserve_reimbursed_e8")), _i(obj.get("manual_reserve_after_e8"))
        if sym and str(obj.get("symbol") or "").upper() == sym and str(obj.get("side") or "") == side:
            return _i(obj.get("reserve_reimbursed_e8")), _i(obj.get("manual_reserve_after_e8"))
    return None


def _record_manual_ack(
    manual_acks: dict[tuple[str, Any], tuple[int, int]],
    ack_key: tuple[str, Any],
    pair: tuple[int, int],
) -> None:
    if ack_key not in manual_acks and len(manual_acks) >= MAX_MANUAL_ACKS_PER_POLL:
        manual_acks.pop(next(iter(manual_acks)))
    manual_acks[ack_key] = pair


def _process_event_row(
    arm: str,
    row: dict[str, Any],
    tier_filter: set[str],
    state: NotifierState,
    sender: TelegramSender,
    tag: str,
    portfolio_index: dict[tuple[str, str], dict[str, Any]] | None = None,
    manual_acks: dict[tuple[str, Any], tuple[int, int]] | None = None,
    include_tp_arms: set[str] | None = None,
) -> bool:
    et = str(row.get("event_type") or "").strip().lower()
    if not et or et in _IGNORED_EVENT_TYPES:
        return True
    row_arm = norm_arm(row.get("arm")) or arm
    if row_arm in SILENCED_TARGET01_ARMS:
        return True
    eff_tp_arms = parse_arm_set(DEFAULT_INCLUDE_TP_ARMS) if include_tp_arms is None else include_tp_arms
    if row_arm in SILENCED_MANUAL_ARMS and row_arm not in eff_tp_arms:
        return True
    tier = norm_tier(row.get("tier"))
    if tier_filter and (not tier or tier not in tier_filter):
        return True
    ts_ns = _i(row.get("ts_ns"))

    if et == "manual_command_ack":
        if manual_acks is not None and (row.get("reserve_reimbursed_e8") is not None or row.get("manual_reserve_after_e8") is not None):
            pair = (_i(row.get("reserve_reimbursed_e8")), _i(row.get("manual_reserve_after_e8")))
            tid = _i(row.get("trade_id"), 0)
            if tid > 0:
                _record_manual_ack(manual_acks, (tier, f"tid:{tid}"), pair)
            sym = str(row.get("symbol") or "").upper()
            side = str(row.get("side") or "")
            if sym:
                _record_manual_ack(manual_acks, (tier, f"pos:{sym}:{side}"), pair)
        return True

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
        portfolio = (portfolio_index or {}).get((row_arm, tier))
        if not sender.send(
            format_liquidation_alert({**row, "arm": row_arm, "tier": tier}, tag, from_trade=False, portfolio=portfolio)
        ):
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
        if row_arm not in (REF_ARMS | FORTRESS_ARMS):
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

    if et in ("dir_drift", "dir_drift_alert", "dir_drift_veto"):
        sym = str(row.get("symbol") or "").upper()
        key = f"dd:{row_arm}:{tier}:{sym}:{ts_ns}"
        if state.has_key(key):
            return True
        if not sender.send(format_dir_drift_alert({**row, "arm": row_arm, "tier": tier}, tag)):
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
    manual_acks: dict[tuple[str, Any], tuple[int, int]] | None = None,
    events_path: Path | None = None,
) -> bool:
    reason = str(row.get("exit_reason") or "").strip()
    if not reason:
        return True
    row_arm = norm_arm(row.get("arm")) or arm
    if row_arm in SILENCED_TARGET01_ARMS:
        return True
    if row_arm in SILENCED_MANUAL_ARMS and row_arm not in include_tp_arms:
        return True
    tier = norm_tier(row.get("tier"))
    if tier_filter and (not tier or tier not in tier_filter):
        return True
    ts_ns = _i(row.get("close_ts_ns") or row.get("ts_ns"))
    sym = str(row.get("symbol") or "").upper()
    side = str(row.get("side") or "")
    tid = _i(row.get("trade_id"), 0)

    if reason == "IsolatedLiquidation":
        key = f"liq:{row_arm}:{tier}:tid:{tid}" if tid > 0 else f"liq:{row_arm}:{tier}:{sym}:{side}:{ts_ns}"
        if state.has_key(key):
            return True
        portfolio = (portfolio_index or {}).get((row_arm, tier))
        if not sender.send(
            format_liquidation_alert({**row, "arm": row_arm, "tier": tier}, tag, from_trade=True, portfolio=portfolio)
        ):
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

    if reason == "ManualPositionClose":
        key = f"manpos:{row_arm}:{tier}:tid:{tid}" if tid > 0 else f"manpos:{row_arm}:{tier}:{sym}:{side}:{ts_ns}"
        if state.has_key(key):
            return True
        portfolio = (portfolio_index or {}).get((row_arm, tier))
        trade_payload = {**row, "arm": row_arm, "tier": tier}
        if trade_payload.get("reserve_reimbursed_e8") is None:
            ack_pair = None
            if manual_acks is not None:
                ack_pair = (manual_acks.get((tier, f"tid:{tid}")) if tid > 0 else None) or manual_acks.get((tier, f"pos:{sym}:{side}"))
            if ack_pair is None:
                ack_pair = _lookup_manual_ack(events_path, tier, tid, sym, side)
            if ack_pair is not None:
                trade_payload["reserve_reimbursed_e8"] = ack_pair[0]
                if trade_payload.get("manual_reserve_after_e8") is None:
                    trade_payload["manual_reserve_after_e8"] = ack_pair[1]
        if not sender.send(format_manual_position_close_alert(trade_payload, tag, portfolio=portfolio)):
            return False
        state.mark_key(key)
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


def _check_tier200_hit300(
    arm: str,
    tier: str,
    snap: dict[str, Any],
    reg_tr: dict[str, Any] | None,
    sum_tr: dict[str, Any] | None,
    tier_filter: set[str],
    state: NotifierState,
    sender: TelegramSender,
    tag: str,
    include_tp_arms: set[str] | None = None,
) -> bool:
    norm_a = norm_arm(arm) or arm
    if norm_a in SILENCED_TARGET01_ARMS:
        return True
    eff_tp_arms = parse_arm_set(DEFAULT_INCLUDE_TP_ARMS) if include_tp_arms is None else include_tp_arms
    if norm_a in SILENCED_MANUAL_ARMS and norm_a not in eff_tp_arms:
        return True
    t_norm = norm_tier(tier or snap.get("tier"))
    if tier_filter and (not t_norm or t_norm not in tier_filter):
        return True
    if t_norm != "Tier200":
        return True
    if state.has_hit_300(arm):
        return True
    op_w, upnl, vl, e_tot = compute_portfolio_mtm_e8(snap, reg_tr, sum_tr)
    if e_tot >= TARGET_300_E8:
        if not sender.send(format_hit_300_alert(arm, op_w, upnl, vl, e_tot, tag)):
            return False
        state.mark_hit_300(arm)
    return True


_check_tier100_hit150 = _check_tier200_hit300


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
    emit_eof_summary: bool = False,
    now_ts: float | None = None,
) -> int:
    """Poll all isolated V4.3 vaults once, dispatch anti-spam alerts, and return sent count delta."""
    if not vault_dir.is_dir():
        return 0

    t_filter = parse_tier_filter(DEFAULT_TIERS) if tier_filter is None else tier_filter
    tp_arms = parse_arm_set(DEFAULT_INCLUDE_TP_ARMS) if include_tp_arms is None else include_tp_arms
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

    # 1. Per-vault JSONL event, trade, and regime_1m streams (strict O(1) RAM streaming).
    for arm, vdir, _, _, _ in V4_ARMS:
        vp = vault_dir / vdir
        if not vp.is_dir():
            continue

        manual_acks: dict[tuple[str, Any], tuple[int, int]] = {}
        ev_key = f"{vdir}/events.jsonl"
        with closing(_iter_new_jsonl_rows(vp / "events.jsonl", ev_key, state)) as ev_rows:
            for end_off, row in ev_rows:
                if row and not _process_event_row(arm, row, t_filter, state, sender, tag, portfolio_index=portfolio_index, manual_acks=manual_acks, include_tp_arms=tp_arms):
                    break
                state.set_file_offset(ev_key, end_off)

        tr_key = f"{vdir}/trades.jsonl"
        with closing(_iter_new_jsonl_rows(vp / "trades.jsonl", tr_key, state)) as tr_rows:
            for end_off, row in tr_rows:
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
                    manual_acks=manual_acks,
                    events_path=vp / "events.jsonl",
                ):
                    break
                state.set_file_offset(tr_key, end_off)

        reg_key = f"{vdir}/regime_1m.jsonl"
        with closing(_iter_new_jsonl_rows(vp / "regime_1m.jsonl", reg_key, state)) as reg_rows:
            for end_off, row in reg_rows:
                if row:
                    ok = True
                    for tr in row.get("tiers") or ():
                        if not isinstance(tr, dict):
                            continue
                        tier = norm_tier(tr.get("tier"))
                        if not tier:
                            continue
                        if not _check_tier200_hit300(arm, tier, tr, tr, None, t_filter, state, sender, tag, include_tp_arms=tp_arms):
                            ok = False
                            break
                    if not ok:
                        break
                state.set_file_offset(reg_key, end_off)

    # 2. Tier200 $200 -> $300 check on latest_state.json
    if latest is not None:
        for snap in latest.get("snapshots") or ():
            if not isinstance(snap, dict):
                continue
            arm = norm_arm(snap.get("arm"))
            tier = norm_tier(snap.get("tier"))
            if arm not in ARM_META or not tier:
                continue
            reg_tr = reg_by_key.get((arm, tier))
            _check_tier200_hit300(
                arm,
                tier,
                snap,
                reg_tr,
                sum_tr_by_key.get((arm, tier)),
                t_filter,
                state,
                sender,
                tag,
                include_tp_arms=tp_arms,
            )

    # 3. Tier200 $200 -> $300 check + optional EOF comparative summary on summary_all.json
    eof_run_id = ""
    if sum_all is not None:
        s_inner = sum_all.get("summary") if isinstance(sum_all.get("summary"), dict) else {}
        eof_snaps = s_inner.get("portfolios") or sum_all.get("portfolios") or sum_all.get("snapshots") or []
        for snap in eof_snaps:
            if not isinstance(snap, dict):
                continue
            arm = norm_arm(snap.get("arm"))
            tier = norm_tier(snap.get("tier"))
            if arm in ARM_META and tier:
                _check_tier200_hit300(
                    arm,
                    tier,
                    snap,
                    reg_by_key.get((arm, tier)),
                    sum_tr_by_key.get((arm, tier)),
                    t_filter,
                    state,
                    sender,
                    tag,
                    include_tp_arms=tp_arms,
                )

        raw_rid = str(sum_all.get("run_id") or "").strip()
        ev_tot = _i(s_inner.get("events_total") or sum_all.get("events_total"))
        eof_run_id = raw_rid or f"eof:{ev_tot}:{len(eof_snaps)}"
        if emit_eof_summary and eof_run_id and eof_run_id != state.eof_run_id:
            drift = _i(sum_all.get("global_max_abs_drift_e8") or s_inner.get("global_max_abs_drift_e8"))
            m_cum = _i(s_inner.get("m_cum_ref"), M_CUM_V4)
            cls = str(s_inner.get("classification") or "DIAGNOSTIC_ABLATION_ONLY")
            dims = f"{len(V4_ARMS)}x{len(TIER_ORDER)}={len(V4_ARMS) * len(TIER_ORDER)}"
            title = f"🏁 RESUMEN FINAL EOF ({cls} | {dims} | Run: {eof_run_id} | Ev: {ev_tot:,} | M_cum={m_cum} | drift_e8={drift})"
            eof_msg = format_comparative_table(title, eof_snaps, reg_by_key, sum_tr_by_key, t_filter, tag)
            if eof_msg is not None and sender.send(eof_msg):
                if state.eof_run_id != eof_run_id:
                    state.eof_run_id = eof_run_id
                    state._dirty = True

    # 4. Optional periodic comparative heartbeat (disabled by default when heartbeat_secs <= 0)
    is_finished = bool(
        eof_run_id
        and (not emit_eof_summary or state.eof_run_id == eof_run_id)
        and (not latest_rid or latest_rid == eof_run_id)
    )
    if heartbeat_secs > 0 and latest is not None and not is_finished:
        if (now - state.last_heartbeat_ts) >= heartbeat_secs:
            ev_proc = _i(latest.get("events_processed"))
            drift = _i(latest.get("global_max_abs_drift_e8"))
            title = f"📊 HEARTBEAT (Pulse #{latest_seq} | Ev: {ev_proc:,} | drift_e8={drift})"
            hb_msg = format_comparative_table(
                title,
                latest.get("snapshots") or [],
                reg_by_key,
                sum_tr_by_key,
                t_filter,
                tag,
            )
            if hb_msg is not None and sender.send(hb_msg):
                if state.last_heartbeat_ts != now:
                    state.last_heartbeat_ts = now
                    state._dirty = True

    return sender.sent_count - before_sent


def run_self_test() -> int:
    """Execute deterministic 100% offline self-test suite (zero network calls)."""
    _ensure_utf8_stdio()
    assert redact_secrets("https://api.telegram.org/bot123456:FAKE_TOKEN_VALUE/sendMessage chat=-998877", "123456:FAKE_TOKEN_VALUE", "-998877").count("FAKE_TOKEN_VALUE") == 0

    # CLI & parser contracts
    def_args = parse_args([])
    assert def_args.tiers == "Tier200"
    assert def_args.include_tp_arm == "M3CycleV2,M3TargetV3,M5HeavyCycleV2,M5HeavyTargetV3,M4FortressV3,M4TargetV3,M4TargetV4,M4Manual"
    assert def_args.tp_tier == "Tier200"
    assert def_args.heartbeat_secs == 0.0
    assert def_args.eof_summary is False
    assert parse_args(["--eof-summary"]).eof_summary is True
    assert parse_args(["--eof-summary", "--no-eof-summary"]).eof_summary is False
    assert M_CUM_V4 == 344
    assert len(V4_ARMS) == 16
    assert parse_arm_set("NONE") == set()
    assert parse_arm_set("OFF") == set()
    assert parse_arm_set("") == set()
    assert len(parse_arm_set("ALL")) == 16
    active_default_arms = parse_arm_set(DEFAULT_INCLUDE_TP_ARMS)
    assert active_default_arms == {
        "M3CycleV2", "M3TargetV3", "M5HeavyCycleV2", "M5HeavyTargetV3",
        "M4FortressV3", "M4TargetV3", "M4TargetV4", "M4Manual",
    }
    assert parse_arm_set("ALL") - active_default_arms == {
        "M3Ref", "M5HeavyRef", "M4Ref", "M3Target01", "M5HeavyTarget01", "M4Target01", "M3Manual", "M5Manual",
    }
    assert norm_arm("M5_Heavy_Ref") == "M5HeavyRef"
    assert norm_arm("M5_HEAVY_CYCLE_V2") == "M5HeavyCycleV2"
    assert norm_arm("M4_FORTRESS_V3") == "M4FortressV3"
    assert norm_arm("M3_TARGET_V3") == "M3TargetV3"
    assert norm_arm("M3_TARGET_01") == "M3Target01"
    assert norm_arm("M3_Manual") == "M3Manual"
    assert norm_arm("M3_MANUAL") == "M3Manual"
    assert norm_arm("M3M") == "M3Manual"
    assert norm_arm("M5_Heavy_TargetV3") == "M5HeavyTargetV3"
    assert norm_arm("M5_HEAVY_TARGET_01") == "M5HeavyTarget01"
    assert norm_arm("M5_Manual") == "M5Manual"
    assert norm_arm("M5_MANUAL") == "M5Manual"
    assert norm_arm("M5M") == "M5Manual"
    assert norm_arm("M4_TARGET_V3") == "M4TargetV3"
    assert norm_arm("M4_TARGET_V4") == "M4TargetV4"
    assert norm_arm("M4_TARGET_01") == "M4Target01"
    assert norm_arm("M4_Manual") == "M4Manual"
    assert norm_arm("M4_MANUAL") == "M4Manual"
    dd_sample = format_dir_drift_alert(
        {"arm": "M4TargetV4", "tier": "Tier200", "symbol": "SOLUSDT", "side": "Long", "dir_drift_6h_bps": -42.5, "sigma_60s_bps": 18.0, "mid_e8": 100 * SCALE_E8, "dir_drift_vetoes": 3},
        DEFAULT_TAG,
    )
    assert "DIR DRIFT VETO" in dd_sample and "M4V4 | M4TargetV4" in dd_sample and "-42.50 bps" in dd_sample
    tgt_alias = format_cycle_flush_alert(
        {
            "arm": "M3TargetV3", "tier": "Tier200", "variant": "TargetMtmAll", "cycle_num": 2,
            "cycle_elapsed_secs": 3600.0, "target_bps": 100, "cycle_start_w_op_e8": 20_000_000_000,
            "realizable_equity_e8": 20_240_000_000, "cycle_op_gain_e8": 240_000_000,
            "closed_positions": 3, "vault_swept_e8": 120_000_000, "liq_debt_paid_e8": 20_000_000,
            "vault_locked_after_e8": 120_000_000, "capital_retained_e8": 100_000_000,
            "op_wallet_after_e8": 20_100_000_000, "taker_fills": 3, "drift_e8": 0,
        },
        DEFAULT_TAG,
    )
    assert "TargetMtmAll #2 | +1.0% / 100bps" in tgt_alias and "vault_swept: +$1.2000" in tgt_alias
    assert "debt_paid: $0.2000" in tgt_alias and "Posiciones cerradas: 3" in tgt_alias
    man_cyc_sample = format_cycle_flush_alert(
        {
            "arm": "M4Manual", "tier": "Tier200", "variant": "Manual", "cycle_num": 1,
            "cycle_elapsed_secs": 7200.0, "target_bps": 0, "cycle_start_w_op_e8": 20_000_000_000,
            "realizable_equity_e8": 20_160_000_000, "net_post_e8": 160_000_000,
            "closed_positions": 2, "debt_paid_e8": 10_000_000, "liq_debt_e8": 0,
            "vault_transfer_e8": 75_000_000, "vault_locked_after_e8": 75_000_000,
            "capital_retained_e8": 75_000_000, "op_wallet_after_e8": 20_075_000_000, "taker_fills": 2, "drift_e8": 0,
        },
        DEFAULT_TAG,
    )
    assert "MANUAL CYCLE FLUSH (#1)" in man_cyc_sample and "M4M | M4Manual" in man_cyc_sample and "vault_swept: +$0.7500" in man_cyc_sample
    man_pos_sample = format_manual_position_close_alert(
        {
            "arm": "M4Manual", "tier": "Tier200", "symbol": "AAVEUSDT", "side": "Short",
            "entry_px_e8": 150 * SCALE_E8, "exit_px_e8": 148 * SCALE_E8, "hold_ns": 120_000_000_000,
            "fee_in_e8": 0, "fee_out_e8": 500_000, "net_e8": -125_000_000, "net_bps": -13.3,
            "reserve_reimbursed_e8": 125_000_000, "manual_reserve_after_e8": 375_000_000,
        },
        DEFAULT_TAG,
    )
    assert "MANUAL POSITION CLOSE" in man_pos_sample and "Cooldown 30m" in man_pos_sample and "M4M | M4Manual" in man_pos_sample
    assert "Fondo 1/5: +$1.25 cubierto | Saldo F1/5: $3.75" in man_pos_sample
    assert norm_tier("100") == "Tier100"
    assert norm_tier("tier200") == "Tier200"
    assert norm_tier("1000") == "Tier1000"
    assert norm_tier("2000") == "Tier2000"
    assert norm_tier("all") == "ALL"
    assert norm_tier("300") == "Tier300"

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

        # Stream noise test: 400 noisy events across arms (must produce 0 alerts & advance offsets)
        for idx in range(50):
            for etype in ("markout_update", "post_close_update", "queue_abort", "slot_veto_signal", "flight_blackbox_60s", "shield_veto_signal", "funding_settlement", "feeder_status"):
                _app("M3_CycleV2", "events.jsonl", {"event_type": etype, "ts_ns": base_ns + idx, "arm": "M3CycleV2", "tier": "Tier200"})

        # (1) Tier200 critical + WIN + Manual events
        _app("M3_CycleV2", "events.jsonl", {
            "event_type": "cycle_flush", "ts_ns": base_ns + 100, "arm": "M3CycleV2", "tier": "Tier200",
            "variant": "V2", "cycle_num": 1, "cycle_elapsed_secs": 95400.0,
            "g_cycle_e8": 2_000_000_000, "cycle_op_gain_e8": 2_000_000_000,
            "actual_red_cost_e8": 150_000_000, "net_post_e8": 1_850_000_000,
            "debt_paid_e8": 350_000_000, "liq_debt_e8": 50_000_000,
            "vault_transfer_e8": 750_000_000, "capital_retained_e8": 1_100_000_000,
            "op_wallet_after_e8": 21_100_000_000, "vault_locked_after_e8": 750_000_000,
            "reds_closed": 2, "babies_spared": 3, "taker_fills": 2,
            "theta_pct": 11.0, "ratio_pct": 7.5, "drift_e8": 0,
        })
        _app("M5_Heavy_CycleV2", "events.jsonl", {
            "event_type": "cycle_flush", "ts_ns": base_ns + 150, "arm": "M5HeavyCycleV2", "tier": "Tier200",
            "variant": "V2", "cycle_num": 1, "cycle_elapsed_secs": 90000.0,
            "g_cycle_e8": 1_000_000_000, "cycle_op_gain_e8": 1_000_000_000,
            "actual_red_cost_e8": 100_000_000, "net_post_e8": 900_000_000,
            "debt_paid_e8": 0, "liq_debt_e8": 0,
            "vault_transfer_e8": 450_000_000, "capital_retained_e8": 450_000_000,
            "op_wallet_after_e8": 20_450_000_000, "vault_locked_after_e8": 450_000_000,
            "reds_closed": 1, "babies_spared": 1, "taker_fills": 1,
            "theta_pct": 11.0, "ratio_pct": 10.0, "drift_e8": 0,
        })
        _app("M4_FortressV3", "events.jsonl", {
            "event_type": "cycle_flush", "ts_ns": base_ns + 175, "arm": "M4FortressV3", "tier": "Tier200",
            "variant": "V2", "cycle_num": 1, "cycle_elapsed_secs": 90000.0,
            "g_cycle_e8": 1_000_000_000, "cycle_op_gain_e8": 1_000_000_000,
            "actual_red_cost_e8": 50_000_000, "net_post_e8": 950_000_000,
            "debt_paid_e8": 0, "liq_debt_e8": 0,
            "vault_transfer_e8": 475_000_000, "capital_retained_e8": 475_000_000,
            "op_wallet_after_e8": 20_475_000_000, "vault_locked_after_e8": 475_000_000,
            "reds_closed": 1, "babies_spared": 2, "taker_fills": 1,
            "theta_pct": 11.0, "ratio_pct": 5.0, "drift_e8": 0,
        })
        _app("M4_TargetV4", "events.jsonl", {
            "event_type": "cycle_flush", "ts_ns": base_ns + 185, "arm": "M4TargetV4", "tier": "Tier200",
            "variant": "TargetMtmAll", "cycle_num": 1, "cycle_elapsed_secs": 18000.0,
            "target_bps": 300, "cycle_start_w_op_e8": 20_000_000_000,
            "realizable_equity_e8": 20_640_000_000, "cycle_op_gain_e8": 640_000_000,
            "debt_paid_e8": 0, "liq_debt_e8": 0,
            "vault_transfer_e8": 320_000_000, "capital_retained_e8": 320_000_000,
            "op_wallet_after_e8": 20_320_000_000, "vault_locked_after_e8": 320_000_000,
            "reds_closed": 2, "taker_fills": 2, "drift_e8": 0,
        })
        _app("M4_Manual", "events.jsonl", {
            "event_type": "cycle_flush", "ts_ns": base_ns + 195, "arm": "M4Manual", "tier": "Tier200",
            "variant": "Manual", "cycle_num": 1, "cycle_elapsed_secs": 3600.0, "target_bps": 0,
            "cycle_start_w_op_e8": 20_000_000_000, "realizable_equity_e8": 20_100_000_000,
            "net_post_e8": 100_000_000, "debt_paid_e8": 0, "liq_debt_e8": 0,
            "vault_transfer_e8": 50_000_000, "capital_retained_e8": 50_000_000,
            "op_wallet_after_e8": 20_050_000_000, "vault_locked_after_e8": 50_000_000,
            "closed_positions": 2, "taker_fills": 2, "drift_e8": 0,
        })
        _app("M4_TargetV3", "trades.jsonl", {
            "trade_id": 21, "arm": "M4TargetV3", "tier": "Tier200", "symbol": "EDENUSDT", "side": "Short",
            "entry_px_e8": 10 * SCALE_E8, "exit_px_e8": 9_900_000_00, "close_ts_ns": base_ns + 250,
            "hold_ns": 6_000_000_000, "fee_in_e8": 0, "fee_out_e8": 200_000,
            "net_e8": 18_000_000, "net_bps": 18.0, "exit_reason": "TakeProfitSv", "wallet_after_e8": 20_018_000_000,
        })
        _app("M4_TargetV4", "trades.jsonl", {
            "trade_id": 22, "arm": "M4TargetV4", "tier": "Tier200", "symbol": "ENAUSDT", "side": "Long",
            "entry_px_e8": 5 * SCALE_E8, "exit_px_e8": 5_050_000_00, "close_ts_ns": base_ns + 260,
            "hold_ns": 5_000_000_000, "fee_in_e8": 0, "fee_out_e8": 200_000,
            "net_e8": 16_000_000, "net_bps": 16.0, "exit_reason": "CycleTargetFlush", "wallet_after_e8": 20_320_000_000,
        })
        _app("M4_Manual", "events.jsonl", {
            "event_type": "manual_command_ack", "ts_ns": base_ns + 266, "arm": "M4Manual", "tier": "Tier200",
            "cmd_id": "cmd_23", "action": "ManualPositionClose", "symbol": "AAVEUSDT", "side": "Short",
            "trade_id": 23, "closed_count": 1, "realized_net_e8": -150_000_000,
            "reserve_reimbursed_e8": 150_000_000, "manual_reserve_after_e8": 250_000_000,
        })
        _app("M4_Manual", "trades.jsonl", {
            "trade_id": 23, "arm": "M4Manual", "tier": "Tier200", "symbol": "AAVEUSDT", "side": "Short",
            "entry_px_e8": 150 * SCALE_E8, "exit_px_e8": 151 * SCALE_E8, "close_ts_ns": base_ns + 265,
            "hold_ns": 12_000_000_000, "fee_in_e8": 0, "fee_out_e8": 400_000,
            "net_e8": -150_000_000, "net_bps": -11.0, "exit_reason": "ManualPositionClose", "wallet_after_e8": 20_000_000_000,
        })
        # All 3 Target01 arms MUST be completely silenced (cycle_flush, trades, liq, dir_drift, hit300)
        for t01_arm, t01_dir, t01_sym in (
            ("M3Target01", "M3_Target01", "NEARUSDT"),
            ("M5HeavyTarget01", "M5_Heavy_Target01", "APTUSDT"),
            ("M4Target01", "M4_Target01", "STRKUSDT"),
        ):
            _app(t01_dir, "events.jsonl", {
                "event_type": "cycle_flush", "ts_ns": base_ns + 270, "arm": t01_arm, "tier": "Tier200",
                "variant": "TargetMtmAll", "cycle_num": 1, "cycle_elapsed_secs": 900.0, "target_bps": 10,
                "cycle_start_w_op_e8": 20_000_000_000, "realizable_equity_e8": 20_030_000_000,
                "cycle_op_gain_e8": 30_000_000, "vault_swept_e8": 0, "vault_locked_after_e8": 0,
                "capital_retained_e8": 30_000_000, "op_wallet_after_e8": 20_030_000_000, "closed_positions": 1,
            })
            _app(t01_dir, "events.jsonl", {
                "event_type": "liquidation", "ts_ns": base_ns + 271, "arm": t01_arm, "tier": "Tier200",
                "symbol": t01_sym, "side": "Long", "entry_px_e8": 10 * SCALE_E8, "mark_px_e8": 8 * SCALE_E8,
                "margin_lost_e8": 500_000_000, "net_e8": -500_000_000, "trade_id": 801,
            })
            _app(t01_dir, "trades.jsonl", {
                "trade_id": 802, "arm": t01_arm, "tier": "Tier200", "symbol": t01_sym, "side": "Long",
                "entry_px_e8": 10 * SCALE_E8, "exit_px_e8": 10_100_000_00, "close_ts_ns": base_ns + 272,
                "net_e8": 10_000_000, "net_bps": 10.0, "exit_reason": "TakeProfitSv", "wallet_after_e8": 20_040_000_000,
            })
        # M3Manual & M5Manual MUST be completely silenced by default (cycle_flush, ManualPosClose F1/5, TP, Liq, Hit300),
        # and fire all alerts cleanly when explicitly opted in via --include-tp-arm.
        for sm_idx, (sm_arm, sm_dir, sm_sym) in enumerate((
            ("M3Manual", "M3_Manual", "LINKUSDT"),
            ("M5Manual", "M5_Manual", "OPUSDT"),
        )):
            tid_base = 820 + sm_idx * 10
            _app(sm_dir, "events.jsonl", {
                "event_type": "cycle_flush", "ts_ns": base_ns + 280 + sm_idx, "arm": sm_arm, "tier": "Tier200",
                "variant": "Manual", "cycle_num": 1, "cycle_elapsed_secs": 3600.0, "target_bps": 0,
                "cycle_start_w_op_e8": 20_000_000_000, "realizable_equity_e8": 20_100_000_000,
                "net_post_e8": 100_000_000, "debt_paid_e8": 0, "liq_debt_e8": 0,
                "vault_transfer_e8": 50_000_000, "capital_retained_e8": 50_000_000,
                "op_wallet_after_e8": 20_050_000_000, "vault_locked_after_e8": 50_000_000,
                "closed_positions": 2, "taker_fills": 2, "drift_e8": 0,
            })
            _app(sm_dir, "events.jsonl", {
                "event_type": "manual_command_ack", "ts_ns": base_ns + 282 + sm_idx, "arm": sm_arm, "tier": "Tier200",
                "cmd_id": f"cmd_{tid_base}", "action": "ManualPositionClose", "symbol": sm_sym, "side": "Short",
                "trade_id": tid_base, "closed_count": 1, "realized_net_e8": -150_000_000,
                "reserve_reimbursed_e8": 150_000_000, "manual_reserve_after_e8": 250_000_000,
            })
            _app(sm_dir, "trades.jsonl", {
                "trade_id": tid_base, "arm": sm_arm, "tier": "Tier200", "symbol": sm_sym, "side": "Short",
                "entry_px_e8": 15 * SCALE_E8, "exit_px_e8": 15_200_000_00, "close_ts_ns": base_ns + 283 + sm_idx,
                "hold_ns": 12_000_000_000, "fee_in_e8": 0, "fee_out_e8": 400_000,
                "net_e8": -150_000_000, "net_bps": -11.0, "exit_reason": "ManualPositionClose", "wallet_after_e8": 20_000_000_000,
            })
            _app(sm_dir, "trades.jsonl", {
                "trade_id": tid_base + 1, "arm": sm_arm, "tier": "Tier200", "symbol": sm_sym, "side": "Long",
                "entry_px_e8": 15 * SCALE_E8, "exit_px_e8": 15_150_000_00, "close_ts_ns": base_ns + 284 + sm_idx,
                "hold_ns": 8_000_000_000, "fee_in_e8": 0, "fee_out_e8": 200_000,
                "net_e8": 15_000_000, "net_bps": 12.0, "exit_reason": "TakeProfitSv", "wallet_after_e8": 20_015_000_000,
            })
            _app(sm_dir, "trades.jsonl", {
                "trade_id": tid_base + 2, "arm": sm_arm, "tier": "Tier200", "symbol": sm_sym, "side": "Long",
                "entry_px_e8": 15 * SCALE_E8, "exit_px_e8": 12 * SCALE_E8, "close_ts_ns": base_ns + 285 + sm_idx,
                "net_e8": -1_000_000_000, "exit_reason": "IsolatedLiquidation", "wallet_after_e8": 19_015_000_000,
            })
        _app("M4_FortressV3", "trades.jsonl", {
            "trade_id": 19, "arm": "M4FortressV3", "tier": "Tier200", "symbol": "SOLUSDT", "side": "Long",
            "entry_px_e8": 100 * SCALE_E8, "exit_px_e8": 101 * SCALE_E8, "close_ts_ns": base_ns + 225,
            "hold_ns": 9_000_000_000, "fee_in_e8": 0, "fee_out_e8": 400_000,
            "net_e8": 14_000_000, "net_bps": 14.0, "exit_reason": "TakeProfitSv", "wallet_after_e8": 20_014_000_000,
        })
        _app("M5_Heavy_CycleV2", "trades.jsonl", {
            "trade_id": 20, "arm": "M5HeavyCycleV2", "tier": "Tier200", "symbol": "LTCUSDT", "side": "Long",
            "entry_px_e8": 80 * SCALE_E8, "exit_px_e8": 81 * SCALE_E8, "close_ts_ns": base_ns + 240,
            "hold_ns": 7_000_000_000, "fee_in_e8": 0, "fee_out_e8": 400_000,
            "net_e8": 15_000_000, "net_bps": 15.0, "exit_reason": "TakeProfitSv", "wallet_after_e8": 20_015_000_000,
        })
        # Ref normal TakeProfitSv MUST be silenced under default include_tp_arms
        _app("M3_Ref", "trades.jsonl", {
            "trade_id": 10, "arm": "M3Ref", "tier": "Tier200", "symbol": "ADAUSDT", "side": "Long",
            "entry_px_e8": 100 * SCALE_E8, "exit_px_e8": 101 * SCALE_E8, "close_ts_ns": base_ns + 200,
            "hold_ns": 8_500_000_000, "fee_in_e8": 0, "fee_out_e8": 400_000,
            "net_e8": 12_000_000, "net_bps": 12.0, "exit_reason": "TakeProfitSv", "wallet_after_e8": 20_012_000_000,
        })
        _app("M3_Ref", "trades.jsonl", {
            "trade_id": 11, "arm": "M3Ref", "tier": "Tier200", "symbol": "DOGEUSDT", "side": "Short",
            "entry_px_e8": 10 * SCALE_E8, "exit_px_e8": 10 * SCALE_E8, "close_ts_ns": base_ns + 300,
            "net_e8": -1_000_000, "net_bps": -1.0, "exit_reason": "PruneAntiStub", "wallet_after_e8": 20_011_000_000,
        })
        # Cross-file liquidation dedup in Tier200 with LiqDebt from cycle_flush
        _app("M5_Heavy_CycleV2", "events.jsonl", {
            "event_type": "liquidation", "ts_ns": base_ns + 400, "arm": "M5HeavyCycleV2", "tier": "Tier200",
            "symbol": "AVAXUSDT", "side": "Long", "entry_px_e8": 20 * SCALE_E8, "mark_px_e8": 16 * SCALE_E8,
            "margin_lost_e8": 1_500_000_000, "net_e8": -1_500_000_000, "trade_id": 77,
        })
        _app("M5_Heavy_CycleV2", "trades.jsonl", {
            "trade_id": 77, "arm": "M5HeavyCycleV2", "tier": "Tier200", "symbol": "AVAXUSDT", "side": "Long",
            "entry_px_e8": 20 * SCALE_E8, "exit_px_e8": 16 * SCALE_E8, "close_ts_ns": base_ns + 400,
            "net_e8": -1_500_000_000, "exit_reason": "IsolatedLiquidation", "wallet_after_e8": 18_500_000_000,
        })
        _app("M5_Heavy_Ref", "events.jsonl", {
            "event_type": "prune_action", "ts_ns": base_ns + 500, "arm": "M5HeavyRef", "tier": "Tier200",
            "symbol": "INJUSDT", "side": "Long", "rule": "Emergency", "action": "emergency_taker_close",
            "cost_e8": 120_000_000, "dist_liq_pct": 8.5, "mae_bps": 1150.0, "sinking_fund_e8": 30_000_000,
        })
        _app("M5_Heavy_Ref", "trades.jsonl", {
            "trade_id": 88, "arm": "M5HeavyRef", "tier": "Tier200", "symbol": "INJUSDT", "side": "Long",
            "close_ts_ns": base_ns + 1_000_000_000, "net_e8": -120_000_000,
            "exit_reason": "PruneEmergency", "wallet_after_e8": 19_880_000_000,
        })
        _app("M3_Ref", "events.jsonl", {
            "event_type": "vault_sweep", "ts_ns": base_ns + 600, "arm": "M3Ref", "tier": "Tier200",
            "amount_e8": 100_000_000, "op_wallet_after_e8": 20_100_000_000,
            "vault_pending_after_e8": 0, "vault_locked_after_e8": 100_000_000, "phase_after": "Payback",
        })

        # (2) Out-of-scope Tier100 / Tier1000 / Tier2000 & missing-tier events MUST be strictly silenced when --tiers Tier200
        for bad_tier in ("Tier100", "Tier1000", "Tier2000", ""):
            _app("M5_Heavy_CycleV2", "events.jsonl", {
                "event_type": "cycle_flush", "ts_ns": base_ns + 1000, "arm": "M5HeavyCycleV2", "tier": bad_tier,
                "variant": "V2", "cycle_num": 9, "cycle_elapsed_secs": 90000.0,
                "cycle_op_gain_e8": 500_000_000, "actual_red_cost_e8": 50_000_000, "net_post_e8": 450_000_000,
                "debt_paid_e8": 0, "liq_debt_e8": 0, "vault_transfer_e8": 225_000_000,
                "capital_retained_e8": 225_000_000, "op_wallet_after_e8": 20_225_000_000, "vault_locked_after_e8": 225_000_000,
                "reds_closed": 1, "babies_spared": 0, "taker_fills": 1, "theta_pct": 11.0, "ratio_pct": 10.0, "drift_e8": 0,
            })
            _app("M4_Ref", "events.jsonl", {
                "event_type": "vault_sweep", "ts_ns": base_ns + 1100, "arm": "M4Ref", "tier": bad_tier,
                "amount_e8": 200_000_000, "op_wallet_after_e8": 20_200_000_000,
                "vault_pending_after_e8": 0, "vault_locked_after_e8": 200_000_000, "phase_after": "Payback",
            })
            _app("M4_Ref", "trades.jsonl", {
                "trade_id": 901, "arm": "M4Ref", "tier": bad_tier, "symbol": "SUIUSDT", "side": "Long",
                "entry_px_e8": 2 * SCALE_E8, "exit_px_e8": 2_050_000_00, "close_ts_ns": base_ns + 1200,
                "net_e8": 50_000_000, "net_bps": 25.0, "exit_reason": "TakeProfitSv", "wallet_after_e8": 20_050_000_000,
            })
            _app("M3_CycleV2", "trades.jsonl", {
                "trade_id": 902, "arm": "M3CycleV2", "tier": bad_tier, "symbol": "XRPUSDT", "side": "Short",
                "entry_px_e8": 1 * SCALE_E8, "exit_px_e8": 1_200_000_00, "close_ts_ns": base_ns + 1300,
                "net_e8": -5_000_000_000, "exit_reason": "IsolatedLiquidation", "wallet_after_e8": 15_000_000_000,
            })

        # Latest state + summary_all: M3CycleV2 Tier200 hits $300 exact (Op=$240 + uPnL=$20 + VL=$40 = $300; poisoned eq=$999 ignored)
        # Target01 + silenced manual arms (M3Manual, M5Manual) intentionally >= $300 to prove hit300 silencing by default.
        snaps: list[dict[str, Any]] = []
        for arm, _, _, is_ref, cv in V4_ARMS:
            for tier, w0_usd in (("Tier100", 100), ("Tier200", 200), ("Tier1000", 1000), ("Tier2000", 2000)):
                is_sil_200 = arm in (SILENCED_TARGET01_ARMS | SILENCED_MANUAL_ARMS) and tier == "Tier200"
                op_w = (310 * SCALE_E8 if is_sil_200 else (240 * SCALE_E8 if (arm == "M3CycleV2" and tier == "Tier200") else w0_usd * SCALE_E8))
                upnl = 20 * SCALE_E8 if (arm == "M3CycleV2" and tier == "Tier200") else 0
                vl = 40 * SCALE_E8 if (arm == "M3CycleV2" and tier == "Tier200") else 0
                mr_e8 = 250_000_000 if (arm in MANUAL_ARMS and tier == "Tier200") else 0
                row: dict[str, Any] = {
                    "arm": arm, "tier": tier, "wallet_e8": op_w, "unrealized_pnl_e8": upnl,
                    "equity_mtm_e8": 999 * SCALE_E8 if (arm == "M3CycleV2" and tier == "Tier200") else (op_w + upnl + vl + mr_e8),
                    "vault_locked_e8": vl, "manual_reserve_e8": mr_e8,
                    "manual_win_mod5": 3 if (arm in MANUAL_ARMS and tier == "Tier200") else 0,
                    "liquidations_count": 1 if (arm == "M5HeavyCycleV2" and tier == "Tier200") else 0,
                    "max_abs_drift_e8": 0,
                }
                if not is_ref:
                    row["cycle_flush"] = {
                        "variant": cv,
                        "cycle_state": "MANUAL_ONLY" if arm in MANUAL_ARMS else "WATCHING",
                        "cycle_elapsed_h": 25.0,
                        "cycle_op_gain_e8": 150_000_000,
                        "liq_debt_e8": 1_500_000_000 if (arm == "M5HeavyCycleV2" and tier == "Tier200") else 0,
                        "debt_paid_e8": 0,
                        "babies_spared": 0,
                        "ratio_pct": 6.5,
                        "theta_pct": 11.0,
                        "cycles_completed": 1,
                        "vault_locked_e8": vl,
                    }
                snaps.append(row)
        (vdir / "latest_state.json").write_text(
            json.dumps({"run_id": "v43_selftest", "pulse_seq": 10, "ts_ns": base_ns + 700, "events_processed": 1234, "global_max_abs_drift_e8": 0, "snapshots": snaps}),
            encoding="utf-8",
        )
        (vdir / "summary_all.json").write_text(
            json.dumps({"run_id": "v43_selftest", "global_max_abs_drift_e8": 0, "arm_vaults": [], "summary": {"classification": "DIAGNOSTIC_ABLATION_ONLY", "m_cum_ref": 344, "events_total": 1300, "global_max_abs_drift_e8": 0, "portfolios": snaps}}),
            encoding="utf-8",
        )

        # Pass 1: --tiers Tier200, heartbeat_secs=0.0, emit_eof_summary=False, default include_tp_arms (silences Ref TP, Target01 & CycleTargetFlush trades!)
        # Expected 13 alerts: 5 CycleFlush (M3V2+M5V2+M4F3+M4V4 TargetMtmAll+M4Manual) + 3 WIN (M4F3+M5V2+M4V3) + 1 ManualPosClose (F1/5) + 1 Liq (M5V2) + 1 PruneEmg + 1 Sweep + 1 Hit300.
        sent: list[str] = []
        sender = TelegramSender(dry_run=True, sink=sent.append)
        st = NotifierState.load(state_path)
        n1 = poll_once(
            vdir,
            st,
            sender,
            heartbeat_secs=0.0,
            tier_filter=parse_tier_filter("Tier200"),
            include_tp_arms=parse_arm_set(DEFAULT_INCLUDE_TP_ARMS),
            tp_tier="Tier200",
            emit_eof_summary=False,
            now_ts=100_000.0,
        )
        st.save_atomic(state_path)

        assert n1 == 13, f"expected 13 Tier200 alerts (0 HB, 0 EOF, 0 Ref TP, 0 Target01, 0 Tier100/1000/2000 leaks), got {n1}: {sent}"
        joined = "\n".join(sent)
        assert "CycleFlushV2" in joined and "TargetMtmAll #1 | +3.0% / 300bps" in joined and "MANUAL CYCLE FLUSH (#1)" in joined
        assert "M3V2 | M3CycleV2" in joined and "M5V2 | M5HeavyCycleV2" in joined and "M4F3 | M4FortressV3" in joined and "M4V4 | M4TargetV4" in joined and "M4M | M4Manual" in joined
        assert "MANUAL POSITION CLOSE" in joined and "AAVEUSDT Short" in joined
        assert "Fondo 1/5: +$1.50 cubierto | Saldo F1/5: $2.50" in joined
        assert "G_c: $20.0000" in joined and "debt_paid: $3.5000" in joined
        assert "vault_swept: +$3.2000" in joined and "Posiciones cerradas: 2" in joined
        assert "to_vault" in joined and "babies_spared=3" in joined and "taker=2" in joined
        assert "SOLUSDT Long" in joined and "LTCUSDT Long" in joined and "EDENUSDT Short" in joined
        assert "ENAUSDT Long" not in joined and "ADAUSDT Long" not in joined and "DOGEUSDT Short" not in joined
        assert "ISOLATED LIQUIDATION" in joined and "LiqDebt acum: $15.0000" in joined
        assert "PRUNE EMERGENCY" in joined and "VAULT SWEEP" in joined
        assert "META $200 -> $300 ALCANZADA | M3V2 | M3CycleV2 ($200 Tier200)" in joined
        for forbidden_tok in ("Tier100", "Tier1000", "Tier2000", "SUIUSDT", "XRPUSDT", "NEARUSDT", "APTUSDT", "STRKUSDT", "LINKUSDT", "OPUSDT", "M3Target01", "M5HeavyTarget01", "M4Target01", "M3Manual", "M5Manual", "HEARTBEAT", "RESUMEN FINAL EOF"):
            assert forbidden_tok not in joined, f"unexpected token {forbidden_tok!r} in Tier200 no-summary output: {joined}"

        # Pass 2: Reload state & re-poll -> 0 duplicates (with summary_all.json still present, emit_eof_summary=False)
        sent_dup: list[str] = []
        st2 = NotifierState.load(state_path)
        n2 = poll_once(
            vdir,
            st2,
            TelegramSender(dry_run=True, sink=sent_dup.append),
            heartbeat_secs=0.0,
            tier_filter=parse_tier_filter("Tier200"),
            include_tp_arms=parse_arm_set(DEFAULT_INCLUDE_TP_ARMS),
            tp_tier="Tier200",
            emit_eof_summary=False,
            now_ts=120_000.0,
        )
        assert n2 == 0, f"expected 0 duplicates after reload, got {n2}: {sent_dup}"

        # Pass 3: Verify --include-tp-arm NONE silences TakeProfitSv in Tier200
        _app("M3_CycleV2", "trades.jsonl", {
            "trade_id": 55, "arm": "M3CycleV2", "tier": "Tier200", "symbol": "SOLUSDT", "side": "Long",
            "entry_px_e8": 100 * SCALE_E8, "exit_px_e8": 101 * SCALE_E8, "close_ts_ns": base_ns + 2000,
            "net_e8": 5_000_000, "net_bps": 5.0, "exit_reason": "TakeProfitSv", "wallet_after_e8": 20_017_000_000,
        })
        sent_none: list[str] = []
        n3 = poll_once(
            vdir,
            st2,
            TelegramSender(dry_run=True, sink=sent_none.append),
            heartbeat_secs=0.0,
            tier_filter=parse_tier_filter("Tier200"),
            include_tp_arms=parse_arm_set("NONE"),
            tp_tier="Tier200",
            emit_eof_summary=False,
        )
        assert n3 == 0, f"expected 0 alerts with --include-tp-arm NONE, got {n3}: {sent_none}"

        # Pass 4: Explicit emit_eof_summary=True still respects tier_filter={"Tier200"} and prints dM3/dM5/dM4/dRef
        sent_eof: list[str] = []
        n4 = poll_once(
            vdir,
            st2,
            TelegramSender(dry_run=True, sink=sent_eof.append),
            heartbeat_secs=14400.0,
            tier_filter=parse_tier_filter("Tier200"),
            include_tp_arms=parse_arm_set(DEFAULT_INCLUDE_TP_ARMS),
            tp_tier="Tier200",
            emit_eof_summary=True,
            now_ts=130_000.0,
        )
        assert n4 == 1, f"expected 1 EOF summary when emit_eof_summary=True, got {n4}: {sent_eof}"
        assert "RESUMEN FINAL EOF" in sent_eof[0]
        assert "16x4=64" in sent_eof[0] and "M_cum=344" in sent_eof[0] and "M3M" in sent_eof[0] and "M5M" in sent_eof[0] and "M4M" in sent_eof[0] and "MAN " in sent_eof[0]
        assert "F1/5:$2.50(3/5)" in sent_eof[0] and "M3T1" in sent_eof[0] and "M5T1" in sent_eof[0] and "M4T1" in sent_eof[0]
        assert "M3T1-M3Ref" in sent_eof[0] and "M5T1-M5V3" in sent_eof[0] and "M4T1-M4V3" in sent_eof[0]
        assert "M3Manual-M3Ref" in sent_eof[0] and "M3Manual-M3CycleV2" in sent_eof[0]
        assert "M5Manual-M5HeavyRef" in sent_eof[0] and "M5Manual-M5HeavyCycleV2" in sent_eof[0]
        assert "dM3:" in sent_eof[0] and "dM5:" in sent_eof[0] and "dM4:" in sent_eof[0] and "dRef:" in sent_eof[0]
        assert sent_eof[0].index("dM3:") < sent_eof[0].index("dM5:") < sent_eof[0].index("dM4:") < sent_eof[0].index("dRef:")
        assert "Tier100" not in sent_eof[0] and "Tier1000" not in sent_eof[0] and "Tier2000" not in sent_eof[0]

        # Pass 5: Explicit opt-in include_tp_arms="M3Manual,M5Manual" emits all M3Manual & M5Manual alerts with F1/5 formatting
        sent_opt: list[str] = []
        st_opt = NotifierState()
        poll_once(
            vdir,
            st_opt,
            TelegramSender(dry_run=True, sink=sent_opt.append),
            heartbeat_secs=0.0,
            tier_filter=parse_tier_filter("Tier200"),
            include_tp_arms=parse_arm_set("M3Manual,M5Manual"),
            tp_tier="Tier200",
            emit_eof_summary=False,
            now_ts=140_000.0,
        )
        for opt_lbl, opt_sym in (("M3M | M3Manual", "LINKUSDT"), ("M5M | M5Manual", "OPUSDT")):
            arm_msgs = [m for m in sent_opt if opt_lbl in m]
            assert len(arm_msgs) == 5, f"expected 5 opt-in alerts for {opt_lbl}, got {len(arm_msgs)}: {arm_msgs}"
            opt_joined = "\n".join(arm_msgs)
            assert "MANUAL CYCLE FLUSH (#1)" in opt_joined
            assert "MANUAL POSITION CLOSE" in opt_joined and f"{opt_sym} Short" in opt_joined
            assert "Fondo 1/5: +$1.50 cubierto | Saldo F1/5: $2.50" in opt_joined
            assert "🟢 WIN" in opt_joined and f"{opt_sym} Long" in opt_joined
            assert "ISOLATED LIQUIDATION" in opt_joined
            assert f"META $200 -> $300 ALCANZADA | {opt_lbl}" in opt_joined

        sample_msg = next(m for m in sent if "🟢 WIN" in m)

    try:
        print(f"--- SAMPLE TRADE MESSAGE ---\n{sample_msg}\n--- END SAMPLE TRADE MESSAGE ---")
    except UnicodeEncodeError:
        safe_sample = sample_msg.encode("ascii", "ignore").decode("ascii")
        print(f"--- SAMPLE TRADE MESSAGE ---\n{safe_sample}\n--- END SAMPLE TRADE MESSAGE ---")
    print("SELF-TEST PASS (13 Tier200 alerts incl. M4Manual F1/5 + TargetMtmAll + 16 arms + 0 Ref/Target01/M3Manual/M5Manual leaks + opt-in M3Manual/M5Manual F1/5 verified + 0 Tier100/1000/2000 leaks + 0 HB/EOF by default + 0 restart duplicates, 0 network calls)")
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Dedicated anti-spam Telegram notifier for VORTEX-ALFA-4.3 (isolated 16-arm CycleV2, TargetV3/V4, Target01, Fortress V3 & M3/M5/M4 Manual vaults).")
    p.add_argument("--vault-dir", default=DEFAULT_VAULT_DIR, help=f"V4.3 vault root directory (default: {DEFAULT_VAULT_DIR})")
    p.add_argument("--state-file", default=DEFAULT_STATE_FILE, help=f"Atomic state JSON path (default: {DEFAULT_STATE_FILE})")
    p.add_argument("--heartbeat-secs", type=float, default=DEFAULT_HEARTBEAT_SECS, help="Comparative heartbeat interval in seconds (default: 0.0, disabled)")
    p.add_argument("--poll-secs", type=float, default=DEFAULT_POLL_SECS, help="Polling interval in seconds (default: 2.0)")
    p.add_argument("--tag", default=DEFAULT_TAG, help="Fixed message header tag")
    p.add_argument("--include-tp-arm", "--include-tp-arms", dest="include_tp_arm", default=DEFAULT_INCLUDE_TP_ARMS, help=f"Arms for individual normal trade alerts ('ALL', CSV, or 'NONE'/'OFF'; default: {DEFAULT_INCLUDE_TP_ARMS})")
    p.add_argument("--tp-tier", default=DEFAULT_TP_TIER, help=f"Capital tier scope for normal trade alerts (default: {DEFAULT_TP_TIER})")
    p.add_argument("--tiers", default=DEFAULT_TIERS, help="Global tier filter CSV for alerts/tables (default: Tier200)")
    p.add_argument("--eof-summary", dest="eof_summary", action="store_true", default=False, help="Emit comparative EOF summary when summary_all.json appears (disabled by default)")
    p.add_argument("--no-eof-summary", dest="eof_summary", action="store_false", help="Disable comparative EOF summary (default)")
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

    sigs: list[signal.Signals] = [signal.SIGINT]
    if hasattr(signal, "SIGTERM"):
        sigs.append(signal.SIGTERM)
    for sig in sigs:
        try:
            signal.signal(sig, _handle_sig)
        except (OSError, ValueError):
            continue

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
            emit_eof_summary=bool(args.eof_summary),
        )
        if state.dirty or not state_path.exists():
            state.save_atomic(state_path)
        if args.once or stop_requested:
            break
        time.sleep(max(0.25, float(args.poll_secs)))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
