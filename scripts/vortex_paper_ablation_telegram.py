#!/usr/bin/env python3
"""Decoupled Telegram notifier for VORTEX-ALFA-3 V1.2/V1.3 paper-live ablation.

Pure Python 3 stdlib. Zero hardcoded secrets: reads TELEGRAM_BOT_TOKEN and
TELEGRAM_CHAT_ID from process environment or --env-file (.env ignored by git).
Supports both legacy single-file mode (--trades-jsonl / --events-jsonl) and
V1.3 5-vault mode (--vault-dir).
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import time
from typing import Any, Callable
import urllib.error
import urllib.request

DEFAULT_TAG = "🧪 [PAPER-LAB-64U | SIMULACIÓN $0]"
DEFAULT_ARMS = "M1AntiLossSv,M2GreenOptSv,M3AntiLossSprtBounded"
DEFAULT_V13_ARMS = "M0Gen2Sv,M1M2SteroidsHiVol,M2GreenOptSv,M3M2Steroids12,M4M2Steroids18"
DEFAULT_TIER = "Micro64"
E8 = 100_000_000.0
SCALE_E8 = 100_000_000
MICRO64_W0_E8 = 64 * SCALE_E8
TARGET_95_E8 = 95 * SCALE_E8
MAX_SEEN_CRITICAL_KEYS = 4096
MAX_TELEGRAM_CHARS = 4096
PRUNE_EMG_DEDUP_WINDOW_NS = 10_000_000_000

V13_ARMS: tuple[tuple[str, str, str], ...] = (
    ("M0Gen2Sv", "M0_Gen2Sv", "M0"),
    ("M1M2SteroidsHiVol", "M1_HiVol", "M1"),
    ("M2GreenOptSv", "M2_GreenOptSv", "M2"),
    ("M3M2Steroids12", "M3_M2Steroids12", "M3"),
    ("M4M2Steroids18", "M4_18Coins", "M4"),
)
VAULT_DIR_BY_ARM: dict[str, str] = {arm: vdir for arm, vdir, _ in V13_ARMS}

ARM_CANON: dict[str, str] = {
    "M0": "M0Gen2Sv",
    "M0_GEN2_SV": "M0Gen2Sv",
    "M0GEN2SV": "M0Gen2Sv",
    "M1": "M1M2SteroidsHiVol",
    "M1_M2_STEROIDS_HIVOL": "M1M2SteroidsHiVol",
    "M1M2STEROIDSHIVOL": "M1M2SteroidsHiVol",
    "M1_HIVOL": "M1M2SteroidsHiVol",
    "M1HIVOL": "M1M2SteroidsHiVol",
    "M1M2": "M1M2SteroidsHiVol",
    "M1_ANTILOSS_SV": "M1AntiLossSv",
    "M1ANTILOSSSV": "M1AntiLossSv",
    "M2": "M2GreenOptSv",
    "M2_GREEN_OPT_SV": "M2GreenOptSv",
    "M2GREENOPTSV": "M2GreenOptSv",
    "M3": "M3M2Steroids12",
    "M3_M2_STEROIDS_12": "M3M2Steroids12",
    "M3_M2STEROIDS12": "M3M2Steroids12",
    "M3M2STEROIDS12": "M3M2Steroids12",
    "M3M2": "M3M2Steroids12",
    "M3_ANTILOSS_SPRT_BOUNDED": "M3AntiLossSprtBounded",
    "M3ANTILOSSSPRTBOUNDED": "M3AntiLossSprtBounded",
    "M4": "M4M2Steroids18",
    "M4_M2_STEROIDS_18": "M4M2Steroids18",
    "M4M2STEROIDS18": "M4M2Steroids18",
    "M4_18COINS": "M4M2Steroids18",
    "M418COINS": "M4M2Steroids18",
    "M4M2": "M4M2Steroids18",
}

_ARM_LONG_KEYS: tuple[tuple[str, str], ...] = tuple(
    sorted(
        (
            (k.replace("_", ""), v)
            for k, v in ARM_CANON.items()
            if len(k.replace("_", "")) > 2
        ),
        key=lambda kv: len(kv[0]),
        reverse=True,
    )
)
_ARM_SHORT_RE = re.compile(r"(?<![A-Z0-9])(M[0-4])(?![A-Z0-9])")

ARM_SHORT: dict[str, str] = {
    "M0Gen2Sv": "M0",
    "M1M2SteroidsHiVol": "M1",
    "M1AntiLossSv": "M1",
    "M2GreenOptSv": "M2",
    "M3M2Steroids12": "M3",
    "M3AntiLossSprtBounded": "M3",
    "M4M2Steroids18": "M4",
}

TIER_LABELS: dict[str, str] = {
    "Micro64": "$64",
    "Tier200": "$200",
    "Tier500": "$500",
    "Tier1000": "$1,000",
    "Control2000": "$2,000",
}

CAUSAL_DIFF_PAIRS: tuple[tuple[str, str, str], ...] = (
    ("M3-M2", "M3M2Steroids12", "M2GreenOptSv"),
    ("M1-M3", "M1M2SteroidsHiVol", "M3M2Steroids12"),
    ("M4-M3", "M4M2Steroids18", "M3M2Steroids12"),
)


def norm_arm(raw: Any) -> str:
    s = str(raw or "").strip()
    if not s:
        return ""
    up = s.upper()
    if up in ARM_CANON:
        return ARM_CANON[up]
    compact = up.replace("_", "").replace("-", "").replace(" ", "")
    if compact in ARM_CANON:
        return ARM_CANON[compact]
    for k, v in _ARM_LONG_KEYS:
        if k in compact:
            return v
    m = _ARM_SHORT_RE.search(up)
    if m:
        return ARM_CANON[m.group(1)]
    return s


def format_arm_label(raw_arm: Any) -> str:
    arm = norm_arm(raw_arm)
    short = ARM_SHORT.get(arm)
    if not short and arm:
        m = re.match(r"^(M[0-4])(?![0-9])", arm.upper())
        if m:
            short = m.group(1)
    return f"{short} | {arm}" if short else arm


def norm_tier(raw: Any) -> str:
    s_raw = str(raw or "").strip()
    if not s_raw:
        return ""
    s = s_raw.lower().replace(",", "").replace("$", "").replace("_", "").replace(" ", "")
    if s == "all":
        return "ALL"
    if "control" in s or s in ("2000", "tier2000", "control2000"):
        return "Control2000"
    if "micro" in s or s in ("64", "tier64", "micro64"):
        return "Micro64"
    num_part = s[4:] if s.startswith("tier") else s
    if num_part.isdigit():
        n = int(num_part)
        if n == 64:
            return "Micro64"
        if n == 2000:
            return "Control2000"
        if n > 0:
            return f"Tier{n}"
    return s_raw


def format_tier_label(tier: str) -> str:
    norm = norm_tier(tier)
    if norm in TIER_LABELS:
        return TIER_LABELS[norm]
    if norm.startswith("Tier") and norm[4:].isdigit():
        return f"${int(norm[4:]):,}"
    return norm or str(tier)


def tier_w0_e8(tier: str) -> int:
    norm = norm_tier(tier)
    if norm == "Micro64":
        return 64 * SCALE_E8
    if norm == "Control2000":
        return 2000 * SCALE_E8
    if norm.startswith("Tier") and norm[4:].isdigit():
        return int(norm[4:]) * SCALE_E8
    return MICRO64_W0_E8


def parse_tier_filter(raw: str) -> set[str]:
    """Return normalized tier names; an empty set means ALL tiers are allowed."""
    tokens = [norm_tier(x) for x in str(raw or "").split(",") if x.strip()]
    if not tokens or any(t.upper() == "ALL" for t in tokens):
        return set()
    return set(tokens)


def parse_env_file(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not path.exists():
        return out
    for raw_line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        if len(val) >= 2 and ((val[0] == val[-1] == '"') or (val[0] == val[-1] == "'")):
            val = val[1:-1]
        if key:
            out[key] = val
    return out


def resolve_credentials(env_file: str) -> tuple[str, str]:
    file_vars = parse_env_file(Path(env_file)) if env_file else {}
    token = os.environ.get("TELEGRAM_BOT_TOKEN") or file_vars.get("TELEGRAM_BOT_TOKEN", "")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID") or file_vars.get("TELEGRAM_CHAT_ID", "")
    return token.strip(), chat_id.strip()


def fmt_px(px_e8: Any) -> str:
    if px_e8 is None:
        return "-"
    val = float(px_e8) / E8
    if val >= 1000.0:
        return f"{val:.2f}"
    if val >= 1.0:
        s = f"{val:.4f}"
        while s.endswith("0") and len(s.split(".")[1]) > 2:
            s = s[:-1]
        return s
    s = f"{val:.5f}".rstrip("0").rstrip(".")
    return s if "." in s else f"{val:.4f}"


def fmt_usd_signed(val_e8: Any) -> str:
    v = float(val_e8 or 0) / E8
    if v < 0:
        return f"-${abs(v):.4f}"
    return f"+${v:.4f}" if v > 0 else "$0.0000"


def fmt_usd(val_e8: Any) -> str:
    v = float(val_e8 or 0) / E8
    return f"-${abs(v):.4f}" if v < 0 else f"${v:.4f}"


def fmt_usd_signed_plus(val_e8: Any) -> str:
    v = float(val_e8 or 0) / E8
    return f"-${abs(v):.4f}" if v < 0 else f"+${v:.4f}"


def _fmt_pct_signed(pct: float) -> str:
    val = 0.0 if abs(pct) < 1e-12 else pct
    return f"{val:+.2f}%"


def _safe_int(val: Any, default: int = 0) -> int:
    if val is None:
        return default
    try:
        return int(val)
    except (TypeError, ValueError):
        return default


def _format_portfolio_lines(
    tier: str,
    portfolio: dict[str, Any] | None = None,
    wallet_after_e8: Any = None,
) -> tuple[str, str]:
    w0_e8 = max(1, tier_w0_e8(tier))
    if isinstance(portfolio, dict):
        op_wallet_e8 = _safe_int(portfolio.get("op_wallet_e8"), 0)
        vault_locked_e8 = _safe_int(portfolio.get("vault_locked_e8"), 0)
        upnl_e8 = _safe_int(portfolio.get("upnl_e8"), 0)
        if portfolio.get("e_total_mtm_e8") is not None:
            e_total_mtm_e8 = _safe_int(portfolio.get("e_total_mtm_e8"), op_wallet_e8 + upnl_e8 + vault_locked_e8)
        else:
            e_total_mtm_e8 = op_wallet_e8 + upnl_e8 + vault_locked_e8
        if portfolio.get("realized_net_e8") is not None:
            realized_net_e8 = _safe_int(portfolio.get("realized_net_e8"), op_wallet_e8 + vault_locked_e8 - w0_e8)
        else:
            realized_net_e8 = op_wallet_e8 + vault_locked_e8 - w0_e8
        if portfolio.get("w_op_e8") is not None:
            w_op_e8 = max(1, _safe_int(portfolio.get("w_op_e8"), w0_e8))
        else:
            compound_e8 = _safe_int(portfolio.get("compound_e8"), 0)
            w_op_e8 = max(1, w0_e8 + compound_e8)
        if portfolio.get("upnl_pct_cap") is not None:
            upnl_pct_cap = float(portfolio["upnl_pct_cap"])
        else:
            upnl_pct_cap = (upnl_e8 / float(w_op_e8)) * 100.0
        if portfolio.get("mtm_pct") is not None:
            mtm_pct = float(portfolio["mtm_pct"])
        else:
            mtm_pct = ((e_total_mtm_e8 - w0_e8) / float(w0_e8)) * 100.0
    else:
        op_wallet_e8 = _safe_int(wallet_after_e8, w0_e8)
        vault_locked_e8 = 0
        realized_net_e8 = op_wallet_e8 - w0_e8
        upnl_e8 = 0
        upnl_pct_cap = 0.0
        e_total_mtm_e8 = op_wallet_e8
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


def extract_hold_secs(trade: dict[str, Any]) -> float:
    if trade.get("hold_secs") is not None:
        return float(trade["hold_secs"])
    return float(trade.get("hold_ns") or 0) / 1e9


def extract_fees_e8(trade: dict[str, Any]) -> int:
    if trade.get("fees_e8") is not None:
        return int(trade["fees_e8"])
    return int(trade.get("fee_in_e8") or 0) + int(trade.get("fee_out_e8") or 0)


def is_liquidation_reason(reason: Any) -> bool:
    return "liquidation" in str(reason or "").lower()


def is_prune_emergency_reason(reason: Any) -> bool:
    return str(reason or "").strip().lower() == "pruneemergency"


def should_notify_normal_trade(
    trade: dict[str, Any], allowed_arms: set[str], allowed_tiers: set[str]
) -> bool:
    arm = norm_arm(trade.get("arm"))
    tier = norm_tier(trade.get("tier"))
    if allowed_tiers and tier not in allowed_tiers:
        return False
    return not allowed_arms or arm in allowed_arms


def should_notify_trade(
    trade: dict[str, Any], allowed_arms: set[str], target_tier: str
) -> bool:
    tier = norm_tier(trade.get("tier"))
    if is_liquidation_reason(trade.get("exit_reason")) and tier == "Micro64":
        return True
    allowed_tiers = parse_tier_filter(target_tier)
    return should_notify_normal_trade(trade, allowed_arms, allowed_tiers)


def format_trade_message(
    trade: dict[str, Any], tag: str, portfolio: dict[str, Any] | None = None
) -> str:
    arm_lbl = format_arm_label(trade.get("arm"))
    tier = norm_tier(trade.get("tier"))
    tier_lbl = format_tier_label(tier)
    symbol = str(trade.get("symbol") or "-")
    side = str(trade.get("side") or "-")
    reason = str(trade.get("exit_reason") or "-")
    net_e8 = int(trade.get("net_e8") or 0)
    if is_liquidation_reason(reason):
        head = "🚨 LIQUIDACIÓN AISLADA 5x"
    elif net_e8 < 0:
        head = "🔴 LOSS"
    else:
        head = "🟢 WIN"
    net_bps = float(trade.get("net_bps") or 0.0)
    hold_secs = extract_hold_secs(trade)
    fees_e8 = extract_fees_e8(trade)
    port_l1, port_l2 = _format_portfolio_lines(tier, portfolio, trade.get("wallet_after_e8"))
    return "\n".join(
        [
            tag,
            f"{head} | {arm_lbl} ({tier_lbl}) | {symbol} {side}",
            f"Entry: {fmt_px(trade.get('entry_px_e8'))} -> Exit: {fmt_px(trade.get('exit_px_e8'))} ({net_bps:+.2f} bps)",
            f"Neto: {fmt_usd_signed(net_e8)} | Fees: {fmt_usd(fees_e8)} | Hold: {hold_secs:.1f}s",
            port_l1,
            port_l2,
        ]
    )


def format_vault_liquidation_event(
    ev: dict[str, Any], tag: str, wallet_after_e8: int | None
) -> str:
    arm_lbl = format_arm_label(ev.get("arm"))
    tier_lbl = format_tier_label(norm_tier(ev.get("tier")))
    symbol = str(ev.get("symbol") or "-")
    side = str(ev.get("side") or "-")
    tid = ev.get("trade_id")
    tid_lbl = f"Trade #{tid}" if tid is not None else "Trade #-"
    wal_lbl = fmt_usd(wallet_after_e8) if wallet_after_e8 is not None else "no disponible"
    return "\n".join(
        [
            tag,
            f"🚨 LIQUIDACIÓN AISLADA 5x | {arm_lbl} ({tier_lbl}) | {symbol} {side}",
            f"Entry: {fmt_px(ev.get('entry_px_e8'))} -> Mark: {fmt_px(ev.get('mark_px_e8'))} | {tid_lbl}",
            f"Neto: {fmt_usd_signed(ev.get('net_e8'))} | Margen perdido: {fmt_usd(ev.get('margin_lost_e8'))}",
            f"Wallet restante: {wal_lbl}",
        ]
    )


def format_vault_sweep_event(ev: dict[str, Any], tag: str) -> str:
    arm_lbl = format_arm_label(ev.get("arm"))
    tier_lbl = format_tier_label(norm_tier(ev.get("tier")))
    phase = str(ev.get("phase_after") or "-")
    return "\n".join(
        [
            tag,
            f"🏦 VAULT SWEEP (Opción A+) | {arm_lbl} ({tier_lbl}) | Fase: {phase}",
            f"Barrido: +{fmt_usd(ev.get('amount_e8'))} -> VaultLocked: {fmt_usd(ev.get('vault_locked_after_e8'))}",
            f"OpWallet: {fmt_usd(ev.get('op_wallet_after_e8'))} | VaultPending: {fmt_usd(ev.get('vault_pending_after_e8'))}",
        ]
    )


def format_vault_prune_emergency_event(ev: dict[str, Any], tag: str) -> str:
    arm_lbl = format_arm_label(ev.get("arm"))
    tier_lbl = format_tier_label(norm_tier(ev.get("tier")))
    symbol = str(ev.get("symbol") or "-")
    side = str(ev.get("side") or "-")
    dist_liq = float(ev.get("dist_liq_pct") or 0.0)
    mae_bps = float(ev.get("mae_bps") or 0.0)
    age_secs = float(ev.get("age_secs") or 0.0)
    fill_pct = float(ev.get("fill_ratio") or 0.0) * 100.0
    action = str(ev.get("action") or "emergency_taker_close")
    return "\n".join(
        [
            tag,
            f"🧯 PRUNE EMERGENCY (Nivel 2 1:1) | {arm_lbl} ({tier_lbl}) | {symbol} {side}",
            f"Coste: {fmt_usd(ev.get('cost_e8'))} | SinkingFund: {fmt_usd(ev.get('sinking_fund_e8'))} | DistLiq: {dist_liq:.2f}% | MAE: {mae_bps:.1f} bps",
            f"Acción: {action} | Fill: {fill_pct:.1f}% | Edad: {age_secs:.0f}s",
        ]
    )


def format_trade_prune_emergency(
    trade: dict[str, Any], tag: str, portfolio: dict[str, Any] | None = None
) -> str:
    arm_lbl = format_arm_label(trade.get("arm"))
    tier = norm_tier(trade.get("tier"))
    tier_lbl = format_tier_label(tier)
    symbol = str(trade.get("symbol") or "-")
    side = str(trade.get("side") or "-")
    net_e8 = int(trade.get("net_e8") or 0)
    cost_e8 = int(trade["cost_e8"]) if trade.get("cost_e8") is not None else max(0, -net_e8)
    sf_e8 = int(
        trade["sinking_fund_e8"]
        if trade.get("sinking_fund_e8") is not None
        else (trade.get("sinking_fund_after_e8") or 0)
    )
    dist_liq = float(
        trade["dist_liq_pct"]
        if trade.get("dist_liq_pct") is not None
        else (trade.get("min_dist_liq_pct") or 0.0)
    )
    mae_bps = float(trade.get("mae_bps") or 0.0)
    port_l1, port_l2 = _format_portfolio_lines(tier, portfolio, trade.get("wallet_after_e8"))
    return "\n".join(
        [
            tag,
            f"🧯 PRUNE EMERGENCY (Nivel 2 1:1) | {arm_lbl} ({tier_lbl}) | {symbol} {side}",
            f"Coste: {fmt_usd(cost_e8)} | SinkingFund: {fmt_usd(sf_e8)} | DistLiq: {dist_liq:.2f}% | MAE: {mae_bps:.1f} bps",
            port_l1,
            port_l2,
        ]
    )


def format_hit_95_message(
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
            f"🎯 HITO $64 -> $95 ALCANZADO | {arm_lbl} ($64 Micro64)",
            f"E_total_MTM: {fmt_usd(e_total_e8)} (+{pct_vs_64:.2f}% vs $64 | umbral +48.44% cruzado)",
            f"OpWallet: {fmt_usd(op_wallet_e8)} | uPnL: {fmt_usd_signed(upnl_e8)} | VaultLocked: {fmt_usd(vault_locked_e8)}",
        ]
    )


def _read_json_dict(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        obj = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        return obj if isinstance(obj, dict) else None
    except (OSError, ValueError, TypeError):
        return None


def _read_last_valid_jsonl(
    path: Path,
    predicate: Callable[[dict[str, Any]], bool] | None = None,
    max_tail_bytes: int = 131_072,
) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        size = path.stat().st_size
        if size <= 0:
            return None
        with path.open("rb") as f:
            if size > max_tail_bytes:
                f.seek(size - max_tail_bytes)
                f.readline()
            tail = f.read().decode("utf-8", errors="replace")
    except OSError:
        return None
    for line in reversed(tail.splitlines()):
        s = line.strip()
        if not s:
            continue
        try:
            obj = json.loads(s)
        except ValueError:
            continue
        if isinstance(obj, dict) and (predicate is None or predicate(obj)):
            return obj
    return None


def read_latest_pulse(events_path: Path) -> dict[str, Any] | None:
    return _read_last_valid_jsonl(
        events_path,
        predicate=lambda obj: "snapshots" in obj or "portfolios" in obj,
    )


def format_heartbeat_message(pulse: dict[str, Any], tag: str) -> str | None:
    snaps = pulse.get("snapshots") or pulse.get("portfolios") or []
    by_arm: dict[str, dict[str, Any]] = {}
    for row in snaps:
        if isinstance(row, dict) and norm_tier(row.get("tier")) == "Micro64":
            by_arm[norm_arm(row.get("arm"))] = row
    if not by_arm:
        return None
    ev = int(pulse.get("events_processed") or pulse.get("events_total") or 0)
    lines = [tag, f"📊 HEARTBEAT ($64 Micro64 | Ev: {ev:,})"]
    m1_key = "M1M2SteroidsHiVol" if "M1M2SteroidsHiVol" in by_arm else "M1AntiLossSv"
    m3_key = "M3M2Steroids12" if "M3M2Steroids12" in by_arm else "M3AntiLossSprtBounded"
    order = ["M0Gen2Sv", m1_key, "M2GreenOptSv", m3_key]
    if "M4M2Steroids18" in by_arm:
        order.append("M4M2Steroids18")
    for full_arm in order:
        short = ARM_SHORT[full_arm]
        r = by_arm.get(full_arm)
        if r is None:
            lines.append(f"{short}: sin datos")
            continue
        wal = float(r.get("wallet_e8") or 0) / E8
        mtm = float(r.get("equity_mtm_e8") or 0) / E8
        wins = int(r.get("wins") or 0)
        losses = int(r.get("losses") or 0)
        zomb = int(r.get("zombies_open") or 0)
        liq = int(r.get("liquidations_count") or 0)
        drift = int(r.get("max_abs_drift_e8") or 0)
        lines.append(
            f"{short}: Wal ${wal:.4f} | MTM ${mtm:.4f} | {wins}W/{losses}L | Z:{zomb} | L:{liq} | D:{drift}"
        )
    return "\n".join(lines)


def _extract_vault_locked_from_summary(summary_obj: dict[str, Any] | None) -> dict[tuple[str, str], int]:
    out: dict[tuple[str, str], int] = {}
    if not isinstance(summary_obj, dict):
        return out
    for av in summary_obj.get("arm_vaults") or []:
        if not isinstance(av, dict):
            continue
        arm = norm_arm(av.get("arm"))
        for tt in av.get("treasury_tiers") or []:
            if not isinstance(tt, dict):
                continue
            tier = norm_tier(tt.get("tier"))
            if tt.get("vault_locked_e8") is not None:
                out[(arm, tier)] = int(tt["vault_locked_e8"])
    return out


def _extract_compound_from_summary(summary_obj: dict[str, Any] | None) -> dict[tuple[str, str], int]:
    out: dict[tuple[str, str], int] = {}
    if not isinstance(summary_obj, dict):
        return out
    for av in summary_obj.get("arm_vaults") or []:
        if not isinstance(av, dict):
            continue
        arm = norm_arm(av.get("arm"))
        for tt in av.get("treasury_tiers") or []:
            if not isinstance(tt, dict):
                continue
            tier = norm_tier(tt.get("tier"))
            if tt.get("compound_e8") is not None:
                out[(arm, tier)] = int(tt["compound_e8"])
    return out


def _extract_vault_locked_from_regimes(
    vault_dir: Path, expected_pulse_seq: int
) -> dict[tuple[str, str], int]:
    out: dict[tuple[str, str], int] = {}
    for canon_arm, vdir, _ in V13_ARMS:
        rec = _read_last_valid_jsonl(vault_dir / vdir / "regime_1m.jsonl")
        if not rec:
            continue
        reg_seq = rec.get("pulse_seq")
        if (
            expected_pulse_seq > 0
            and isinstance(reg_seq, int)
            and reg_seq > 0
            and reg_seq < expected_pulse_seq
        ):
            continue
        rec_arm = norm_arm(rec.get("arm")) or canon_arm
        for tr in rec.get("tiers") or []:
            if not isinstance(tr, dict):
                continue
            tier = norm_tier(tr.get("tier"))
            if tr.get("vault_locked_e8") is not None:
                out[(rec_arm, tier)] = int(tr["vault_locked_e8"])
    return out


def _extract_compound_from_regimes(
    vault_dir: Path, expected_pulse_seq: int
) -> dict[tuple[str, str], int]:
    out: dict[tuple[str, str], int] = {}
    for canon_arm, vdir, _ in V13_ARMS:
        rec = _read_last_valid_jsonl(vault_dir / vdir / "regime_1m.jsonl")
        if not rec:
            continue
        reg_seq = rec.get("pulse_seq")
        if (
            expected_pulse_seq > 0
            and isinstance(reg_seq, int)
            and reg_seq > 0
            and reg_seq < expected_pulse_seq
        ):
            continue
        rec_arm = norm_arm(rec.get("arm")) or canon_arm
        for tr in rec.get("tiers") or []:
            if not isinstance(tr, dict):
                continue
            tier = norm_tier(tr.get("tier"))
            if tr.get("compound_e8") is not None:
                out[(rec_arm, tier)] = int(tr["compound_e8"])
    return out


def _collect_snapshots_from_summary(summary_obj: dict[str, Any]) -> list[dict[str, Any]]:
    inner = summary_obj.get("summary")
    if isinstance(inner, dict) and isinstance(inner.get("portfolios"), list):
        return [x for x in inner["portfolios"] if isinstance(x, dict)]
    if isinstance(summary_obj.get("portfolios"), list):
        return [x for x in summary_obj["portfolios"] if isinstance(x, dict)]
    if isinstance(summary_obj.get("snapshots"), list):
        return [x for x in summary_obj["snapshots"] if isinstance(x, dict)]
    out: list[dict[str, Any]] = []
    for av in summary_obj.get("arm_vaults") or []:
        if isinstance(av, dict):
            for t in av.get("tiers") or []:
                if isinstance(t, dict):
                    out.append(t)
    return out


def _build_v13_portfolio_index(
    snapshots: list[dict[str, Any]],
    vault_locked_map: dict[tuple[str, str], int],
    compound_map: dict[tuple[str, str], int] | None = None,
) -> dict[tuple[str, str], dict[str, Any]]:
    """Index snapshots by (norm_arm, norm_tier) without double-counting VaultLocked."""
    index: dict[tuple[str, str], dict[str, Any]] = {}
    comp_map = compound_map or {}
    for row in snapshots:
        if not isinstance(row, dict):
            continue
        arm = norm_arm(row.get("arm"))
        tier = norm_tier(row.get("tier"))
        if not arm or not tier:
            continue
        op_wallet_e8 = int(row.get("wallet_e8") or 0)
        upnl_e8 = int(row.get("unrealized_pnl_e8") or 0)
        eq_snap_e8 = int(row.get("equity_mtm_e8") or 0)
        if (arm, tier) in vault_locked_map:
            vault_locked_e8 = vault_locked_map[(arm, tier)]
        elif row.get("vault_locked_e8") is not None:
            vault_locked_e8 = int(row["vault_locked_e8"])
        else:
            vault_locked_e8 = max(0, eq_snap_e8 - op_wallet_e8 - upnl_e8)
        if (arm, tier) in comp_map:
            compound_e8 = comp_map[(arm, tier)]
        elif row.get("compound_e8") is not None:
            compound_e8 = int(row["compound_e8"])
        else:
            compound_e8 = 0
        e_total_mtm_e8 = op_wallet_e8 + upnl_e8 + vault_locked_e8
        w0_e8 = max(1, tier_w0_e8(tier))
        w_op_e8 = max(1, w0_e8 + compound_e8)
        upnl_pct = (upnl_e8 / float(w0_e8)) * 100.0
        upnl_pct_cap = (upnl_e8 / float(w_op_e8)) * 100.0
        mtm_pct = ((e_total_mtm_e8 - w0_e8) / float(w0_e8)) * 100.0
        realized_net_e8 = (
            int(row["realized_net_e8"])
            if row.get("realized_net_e8") is not None
            else (op_wallet_e8 + vault_locked_e8 - w0_e8)
        )
        index[(arm, tier)] = {
            "arm": arm,
            "tier": tier,
            "w0_e8": w0_e8,
            "compound_e8": compound_e8,
            "w_op_e8": w_op_e8,
            "op_wallet_e8": op_wallet_e8,
            "upnl_e8": upnl_e8,
            "upnl_pct": upnl_pct,
            "upnl_pct_cap": upnl_pct_cap,
            "vault_locked_e8": vault_locked_e8,
            "e_total_mtm_e8": e_total_mtm_e8,
            "mtm_pct": mtm_pct,
            "realized_net_e8": realized_net_e8,
            "trades_closed": int(row.get("trades_closed") or 0),
            "liquidations_count": int(row.get("liquidations_count") or 0),
            "max_abs_drift_e8": int(row.get("max_abs_drift_e8") or 0),
        }
    return index


def _lookup_portfolio(
    index: dict[tuple[str, str], dict[str, Any]], canon_arm: str, tier: str
) -> dict[str, Any] | None:
    p = index.get((canon_arm, tier))
    if p is not None:
        return p
    if canon_arm == "M1M2SteroidsHiVol":
        return index.get(("M1AntiLossSv", tier))
    if canon_arm == "M3M2Steroids12":
        return index.get(("M3AntiLossSprtBounded", tier))
    return None


def _format_v13_summary_message(
    index: dict[tuple[str, str], dict[str, Any]],
    tag: str,
    run_id: str,
    events_count: int,
    global_drift_e8: int,
    is_eof: bool,
) -> str | None:
    if not index:
        return None
    title = "🏁 CIERRE EOF V1.3" if is_eof else "📊 HEARTBEAT V1.3"
    run_lbl = run_id or "-"
    drift_key = "GlobalDrift" if is_eof else "DriftMax"
    lines = [tag, f"{title} | Run: {run_lbl} | Ev: {events_count:,} | {drift_key}: {global_drift_e8}"]

    for tier in ("Micro64", "Control2000"):
        lines.append(f"[{tier} ({format_tier_label(tier)})]")
        for canon_arm, _, short in V13_ARMS:
            p = _lookup_portfolio(index, canon_arm, tier)
            if p is None:
                lines.append(f"{short}: sin datos")
                continue
            lines.append(
                f"{short}: Op {fmt_usd(p['op_wallet_e8'])} | VL {fmt_usd(p['vault_locked_e8'])} | "
                f"uPnL {fmt_usd_signed(p['upnl_e8'])}({p['upnl_pct']:+.2f}%) | "
                f"E_MTM {fmt_usd(p['e_total_mtm_e8'])} | "
                f"T:{p['trades_closed']} L:{p['liquidations_count']} D:{p['max_abs_drift_e8']}"
            )

    lines.append("[Diferenciales Causales]")
    for tier in ("Micro64", "Control2000"):
        tl = format_tier_label(tier)
        for lbl, arm_a, arm_b in CAUSAL_DIFF_PAIRS:
            pa = _lookup_portfolio(index, arm_a, tier)
            pb = _lookup_portfolio(index, arm_b, tier)
            if pa is None or pb is None:
                lines.append(f"{tl} {lbl}: sin datos")
                continue
            d_mtm = pa["e_total_mtm_e8"] - pb["e_total_mtm_e8"]
            d_net = pa["realized_net_e8"] - pb["realized_net_e8"]
            d_liq = pa["liquidations_count"] - pb["liquidations_count"]
            lines.append(
                f"{tl} {lbl}: E_MTM {fmt_usd_signed(d_mtm)} | Net {fmt_usd_signed(d_net)} | Liq {d_liq:+d}"
            )

    lines.append("[Progreso $64 -> $95 (Micro64)]")
    leg_e8 = float(TARGET_95_E8 - MICRO64_W0_E8)
    for canon_arm, _, short in V13_ARMS:
        p = _lookup_portfolio(index, canon_arm, "Micro64")
        if p is None:
            lines.append(f"{short}: sin datos")
            continue
        e_tot = p["e_total_mtm_e8"]
        leg_pct = ((e_tot - MICRO64_W0_E8) / leg_e8) * 100.0
        if e_tot >= TARGET_95_E8:
            excess = (e_tot - TARGET_95_E8) / E8
            status = f"META ALCANZADA (+${excess:.2f})"
        else:
            rem = (TARGET_95_E8 - e_tot) / E8
            status = f"FALTA ${rem:.2f}"
        lines.append(f"{short}: ${e_tot / E8:.2f}/$95.00 ({leg_pct:.1f}% tramo) | {status}")

    return "\n".join(lines)


def split_telegram_message(text: str, max_len: int = MAX_TELEGRAM_CHARS) -> list[str]:
    """Split text on line boundaries so every chunk stays within Telegram's max_len."""
    if len(text) <= max_len:
        return [text]
    chunks: list[str] = []
    cur: list[str] = []
    cur_len = 0
    for line in text.split("\n"):
        while len(line) > max_len:
            if cur:
                chunks.append("\n".join(cur))
                cur = []
                cur_len = 0
            chunks.append(line[:max_len])
            line = line[max_len:]
        added = len(line) + (1 if cur else 0)
        if cur and cur_len + added > max_len:
            chunks.append("\n".join(cur))
            cur = [line]
            cur_len = len(line)
        else:
            cur.append(line)
            cur_len += added
    if cur:
        chunks.append("\n".join(cur))
    return chunks or [text[:max_len]]


@dataclass
class NotifierState:
    trades_offset: int = 0
    last_heartbeat_ts: float = 0.0
    file_offsets: dict[str, int] = field(default_factory=dict)
    hit_95_arms: list[str] = field(default_factory=list)
    seen_critical_keys: list[str] = field(default_factory=list)
    eof_run_id: str = ""

    @classmethod
    def load(cls, path: Path) -> NotifierState:
        if not path.exists():
            return cls()
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                raw_offsets = raw.get("file_offsets")
                file_offsets: dict[str, int] = {}
                if isinstance(raw_offsets, dict):
                    for k, v in raw_offsets.items():
                        if isinstance(k, str):
                            try:
                                file_offsets[k] = max(0, int(v))
                            except (TypeError, ValueError):
                                continue
                raw_hit = raw.get("hit_95_arms")
                hit_95_arms: list[str] = []
                if isinstance(raw_hit, list):
                    hit_95_arms = list(
                        dict.fromkeys(norm_arm(x) for x in raw_hit if isinstance(x, str) and x.strip())
                    )
                raw_seen = raw.get("seen_critical_keys")
                seen_critical_keys: list[str] = []
                if isinstance(raw_seen, list):
                    seen_critical_keys = list(
                        dict.fromkeys(str(x) for x in raw_seen if isinstance(x, str) and x)
                    )[-MAX_SEEN_CRITICAL_KEYS:]
                return cls(
                    trades_offset=max(0, int(raw.get("trades_offset") or 0)),
                    last_heartbeat_ts=float(raw.get("last_heartbeat_ts") or 0.0),
                    file_offsets=file_offsets,
                    hit_95_arms=hit_95_arms,
                    seen_critical_keys=seen_critical_keys,
                    eof_run_id=str(raw.get("eof_run_id") or ""),
                )
        except (OSError, ValueError, TypeError):
            pass
        return cls()

    def has_critical_key(self, key: str) -> bool:
        return key in self.seen_critical_keys

    def record_critical_key(self, key: str) -> None:
        if key not in self.seen_critical_keys:
            self.seen_critical_keys.append(key)
            overflow = len(self.seen_critical_keys) - MAX_SEEN_CRITICAL_KEYS
            if overflow > 0:
                del self.seen_critical_keys[:overflow]

    def has_recent_prune_emg(self, arm: str, tier: str, symbol: str, trade_ts_ns: int) -> bool:
        prefix = f"prune_emg:{arm}:{tier}:{symbol}:"
        if f"{prefix}{trade_ts_ns}" in self.seen_critical_keys:
            return True
        for k in self.seen_critical_keys:
            if k.startswith(prefix):
                try:
                    ev_ts = int(k[len(prefix) :])
                except ValueError:
                    continue
                if 0 <= (trade_ts_ns - ev_ts) <= PRUNE_EMG_DEDUP_WINDOW_NS:
                    return True
        return False

    def save_atomic(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        data = json.dumps(
            {
                "trades_offset": self.trades_offset,
                "last_heartbeat_ts": self.last_heartbeat_ts,
                "file_offsets": self.file_offsets,
                "hit_95_arms": list(dict.fromkeys(self.hit_95_arms)),
                "seen_critical_keys": self.seen_critical_keys[-MAX_SEEN_CRITICAL_KEYS:],
                "eof_run_id": self.eof_run_id,
            },
            separators=(",", ":"),
        )
        fd, tmp_name = tempfile.mkstemp(prefix=".tg_state_", dir=str(path.parent))
        tmp_path = Path(tmp_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
                f.write(data + "\n")
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, path)
        except OSError:
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
            raise


class TelegramSender:
    """Rate-limited, resilient HTTP sender with dry-run, chunking & test sink support."""

    def __init__(
        self,
        token: str,
        chat_id: str,
        min_interval_secs: float,
        dry_run: bool,
        sink: Callable[[str], bool] | None = None,
    ) -> None:
        self.token = token
        self.chat_id = chat_id
        self.min_interval_secs = max(0.0, min_interval_secs)
        self.dry_run = dry_run
        self.sink = sink
        self._last_send_mono: float = 0.0

    def _send_chunk(self, chunk: str) -> bool:
        if self.sink is not None:
            return self.sink(chunk)
        if self.dry_run:
            print(f"--- DRY-RUN TELEGRAM ---\n{chunk}\n", flush=True)
            return True
        if not self.token or not self.chat_id:
            print("[tg-notifier] Missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID", file=sys.stderr)
            return False

        elapsed = time.monotonic() - self._last_send_mono
        if self._last_send_mono > 0.0 and elapsed < self.min_interval_secs:
            time.sleep(self.min_interval_secs - elapsed)

        url = f"https://api.telegram.org/bot{self.token}/sendMessage"
        payload = json.dumps(
            {"chat_id": self.chat_id, "text": chunk, "disable_web_page_preview": True}
        ).encode("utf-8")
        for attempt in range(3):
            req = urllib.request.Request(
                url,
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=10) as resp:
                    self._last_send_mono = time.monotonic()
                    if 200 <= resp.status < 300:
                        return True
            except urllib.error.HTTPError as err:
                wait = min(30.0, float(1 << attempt))
                if err.code == 429:
                    try:
                        body = json.loads(err.read().decode("utf-8", errors="replace"))
                        wait = min(30.0, float(body.get("parameters", {}).get("retry_after", wait)))
                    except (ValueError, OSError):
                        pass
                elif err.code < 500:
                    print(f"[tg-notifier] HTTP {err.code} rejected message", file=sys.stderr)
                    return False
                if attempt < 2:
                    time.sleep(wait)
            except (urllib.error.URLError, TimeoutError, OSError) as err:
                if attempt < 2:
                    time.sleep(float(1 << attempt))
                else:
                    print(f"[tg-notifier] Network error: {err}", file=sys.stderr)
        return False

    def send(self, text: str) -> bool:
        for chunk in split_telegram_message(text, MAX_TELEGRAM_CHARS):
            if not self._send_chunk(chunk):
                return False
        return True


def _iter_complete_jsonl(path: Path, start_offset: int) -> tuple[bool, list[tuple[int, dict[str, Any] | None]]]:
    """Read complete newline-terminated lines from path starting at start_offset.

    Returns (was_truncated, [(line_byte_len, parsed_dict_or_None), ...]).
    """
    if not path.is_file():
        return False, []
    size = path.stat().st_size
    truncated = size < start_offset
    offset = 0 if truncated else start_offset
    if size <= offset:
        return truncated, []
    rows: list[tuple[int, dict[str, Any] | None]] = []
    with path.open("rb") as f:
        f.seek(offset)
        while offset < size:
            raw_line = f.readline()
            if not raw_line or not raw_line.endswith(b"\n"):
                break
            line_len = len(raw_line)
            offset += line_len
            s = raw_line.decode("utf-8", errors="replace").strip()
            obj: dict[str, Any] | None = None
            if s:
                try:
                    parsed = json.loads(s)
                    if isinstance(parsed, dict):
                        obj = parsed
                except ValueError:
                    obj = None
            rows.append((line_len, obj))
    return truncated, rows


def _peek_trade_wallets(trades_path: Path, offset: int) -> dict[tuple[str, str, int], int]:
    wallets: dict[tuple[str, str, int], int] = {}
    try:
        _, rows = _iter_complete_jsonl(trades_path, offset)
    except OSError:
        return wallets
    for _, obj in rows:
        if not obj:
            continue
        tid = obj.get("trade_id")
        wal = obj.get("wallet_after_e8")
        if tid is None or wal is None:
            continue
        arm = norm_arm(obj.get("arm"))
        tier = norm_tier(obj.get("tier"))
        try:
            wallets[(arm, tier, int(tid))] = int(wal)
        except (TypeError, ValueError):
            continue
    return wallets


def _check_hit_95_alerts(
    index: dict[tuple[str, str], dict[str, Any]],
    state_path: Path,
    state: NotifierState,
    sender: TelegramSender,
    tag: str,
) -> int:
    sent = 0
    seen_order = [arm for arm, _, _ in V13_ARMS]
    for arm, tier in index:
        if tier == "Micro64" and arm not in seen_order:
            seen_order.append(arm)
    for arm in seen_order:
        if arm in state.hit_95_arms:
            continue
        p = index.get((arm, "Micro64"))
        if p is None:
            continue
        if p["e_total_mtm_e8"] >= TARGET_95_E8:
            msg = format_hit_95_message(
                arm,
                p["op_wallet_e8"],
                p["upnl_e8"],
                p["vault_locked_e8"],
                p["e_total_mtm_e8"],
                tag,
            )
            if not sender.send(msg):
                break
            state.hit_95_arms.append(arm)
            state.save_atomic(state_path)
            sent += 1
    return sent


def process_once(
    trades_path: Path,
    events_path: Path,
    state_path: Path,
    state: NotifierState,
    sender: TelegramSender,
    cfg: tuple[str, set[str], str, float],
    now_ts: float | None = None,
    summary_path: Path | None = None,
) -> tuple[int, bool]:
    tag, allowed_arms, target_tier, heartbeat_secs = cfg
    sent_trades = 0
    sent_hb = False
    now = time.time() if now_ts is None else now_ts

    if trades_path.exists():
        try:
            truncated, rows = _iter_complete_jsonl(trades_path, state.trades_offset)
            if truncated:
                state.trades_offset = 0
                state.save_atomic(state_path)
            dirty = False
            for line_len, obj in rows:
                if obj is not None and should_notify_trade(obj, allowed_arms, target_tier):
                    msg = format_trade_message(obj, tag)
                    if not sender.send(msg):
                        break
                    sent_trades += 1
                    state.trades_offset += line_len
                    state.save_atomic(state_path)
                    dirty = False
                    continue
                state.trades_offset += line_len
                dirty = True
            if dirty:
                state.save_atomic(state_path)
        except OSError as err:
            print(f"[tg-notifier] I/O warning: {err}", file=sys.stderr)

    summary_obj = _read_json_dict(summary_path) if summary_path is not None else None
    if summary_obj is not None:
        snaps = _collect_snapshots_from_summary(summary_obj)
        vl_map = _extract_vault_locked_from_summary(summary_obj)
        comp_map = _extract_compound_from_summary(summary_obj)
        idx = _build_v13_portfolio_index(snaps, vl_map, comp_map)
        sent_trades += _check_hit_95_alerts(idx, state_path, state, sender, tag)

    if heartbeat_secs > 0 and (now - state.last_heartbeat_ts) >= heartbeat_secs:
        pulse = read_latest_pulse(events_path)
        hb_msg = format_heartbeat_message(pulse, tag) if pulse is not None else None
        if hb_msg is None and summary_obj is not None:
            snaps = _collect_snapshots_from_summary(summary_obj)
            vl_map = _extract_vault_locked_from_summary(summary_obj)
            comp_map = _extract_compound_from_summary(summary_obj)
            idx = _build_v13_portfolio_index(snaps, vl_map, comp_map)
            inner = summary_obj.get("summary") if isinstance(summary_obj.get("summary"), dict) else summary_obj
            ev_total = int(inner.get("events_total") or 0)
            g_drift = int(summary_obj.get("global_max_abs_drift_e8") or inner.get("global_max_abs_drift_e8") or 0)
            hb_msg = _format_v13_summary_message(
                idx, tag, str(summary_obj.get("run_id") or "-"), ev_total, g_drift, is_eof=False
            )
        if hb_msg and sender.send(hb_msg):
            state.last_heartbeat_ts = now
            state.save_atomic(state_path)
            sent_hb = True

    if summary_obj is not None:
        inner = summary_obj.get("summary") if isinstance(summary_obj.get("summary"), dict) else summary_obj
        ev_total = int(inner.get("events_total") or 0)
        run_id = str(summary_obj.get("run_id") or f"legacy_eof_{ev_total}")
        if run_id != state.eof_run_id:
            snaps = _collect_snapshots_from_summary(summary_obj)
            vl_map = _extract_vault_locked_from_summary(summary_obj)
            comp_map = _extract_compound_from_summary(summary_obj)
            idx = _build_v13_portfolio_index(snaps, vl_map, comp_map)
            g_drift = int(summary_obj.get("global_max_abs_drift_e8") or inner.get("global_max_abs_drift_e8") or 0)
            eof_msg = _format_v13_summary_message(idx, tag, run_id, ev_total, g_drift, is_eof=True)
            if eof_msg and sender.send(eof_msg):
                state.eof_run_id = run_id
                state.save_atomic(state_path)
    return sent_trades, sent_hb


def _process_vault_events(
    events_path: Path,
    events_key: str,
    canon_arm: str,
    pending_wallets: dict[tuple[str, str, int], int],
    latest_wallets: dict[tuple[str, str], int],
    state_path: Path,
    state: NotifierState,
    sender: TelegramSender,
    tag: str,
) -> int:
    sent = 0
    try:
        start_off = state.file_offsets.get(events_key, 0)
        truncated, rows = _iter_complete_jsonl(events_path, start_off)
        if truncated:
            state.file_offsets[events_key] = 0
            state.save_atomic(state_path)
        dirty = False
        for line_len, obj in rows:
            if obj:
                ev_type = str(obj.get("event_type") or "").strip().lower()
                arm = norm_arm(obj.get("arm")) or canon_arm
                tier = norm_tier(obj.get("tier"))
                msg: str | None = None
                dedup_key: str | None = None
                if ev_type == "liquidation":
                    tid = obj.get("trade_id")
                    tid_str = str(tid) if tid is not None else str(obj.get("ts_ns") or 0)
                    dedup_key = f"liq:{arm}:{tier}:{tid_str}"
                    if not state.has_critical_key(dedup_key):
                        wal_after = None
                        if tid is not None:
                            try:
                                wal_after = pending_wallets.get((arm, tier, int(tid)))
                            except (TypeError, ValueError):
                                wal_after = None
                        if wal_after is None:
                            wal_after = latest_wallets.get((arm, tier))
                        msg = format_vault_liquidation_event(obj, tag, wal_after)
                elif ev_type == "vault_sweep":
                    ts_ns = int(obj.get("ts_ns") or 0)
                    vl_after = int(obj.get("vault_locked_after_e8") or 0)
                    dedup_key = f"sweep:{arm}:{tier}:{ts_ns}:{vl_after}"
                    if not state.has_critical_key(dedup_key):
                        msg = format_vault_sweep_event(obj, tag)
                elif ev_type == "prune_action" and str(obj.get("rule") or "").strip().lower() == "emergency":
                    sym = str(obj.get("symbol") or "-")
                    ts_ns = int(obj.get("ts_ns") or 0)
                    dedup_key = f"prune_emg:{arm}:{tier}:{sym}:{ts_ns}"
                    if not state.has_critical_key(dedup_key):
                        msg = format_vault_prune_emergency_event(obj, tag)

                if msg is not None and dedup_key is not None:
                    if not sender.send(msg):
                        break
                    state.record_critical_key(dedup_key)
                    state.file_offsets[events_key] = state.file_offsets.get(events_key, 0) + line_len
                    state.save_atomic(state_path)
                    sent += 1
                    dirty = False
                    continue

            state.file_offsets[events_key] = state.file_offsets.get(events_key, 0) + line_len
            dirty = True
        if dirty:
            state.save_atomic(state_path)
    except OSError as err:
        print(f"[tg-notifier] I/O warning ({events_key}): {err}", file=sys.stderr)
    return sent


def _process_vault_trades(
    trades_path: Path,
    trades_key: str,
    canon_arm: str,
    allowed_arms: set[str],
    tg_tiers: set[str],
    state_path: Path,
    state: NotifierState,
    sender: TelegramSender,
    tag: str,
    portfolio_index: dict[tuple[str, str], dict[str, Any]] | None = None,
) -> int:
    sent = 0
    try:
        start_off = state.file_offsets.get(trades_key, 0)
        truncated, rows = _iter_complete_jsonl(trades_path, start_off)
        if truncated:
            state.file_offsets[trades_key] = 0
            state.save_atomic(state_path)
        dirty = False
        for line_len, obj in rows:
            if obj:
                arm = norm_arm(obj.get("arm")) or canon_arm
                tier = norm_tier(obj.get("tier"))
                reason = str(obj.get("exit_reason") or "").strip()
                port = _lookup_portfolio(portfolio_index, arm, tier) if portfolio_index else None
                msg: str | None = None
                dedup_key: str | None = None

                if is_liquidation_reason(reason):
                    tid = obj.get("trade_id")
                    tid_str = (
                        str(tid)
                        if tid is not None
                        else str(obj.get("close_ts_ns") or obj.get("ts_ns") or 0)
                    )
                    dedup_key = f"liq:{arm}:{tier}:{tid_str}"
                    if not state.has_critical_key(dedup_key):
                        msg = format_trade_message(obj, tag, portfolio=port)
                elif is_prune_emergency_reason(reason):
                    sym = str(obj.get("symbol") or "-")
                    raw_ts = obj.get("close_ts_ns") if obj.get("close_ts_ns") is not None else obj.get("ts_ns")
                    t_ts = int(raw_ts or 0)
                    dedup_key = f"prune_emg:{arm}:{tier}:{sym}:{t_ts}"
                    if not state.has_recent_prune_emg(arm, tier, sym, t_ts):
                        msg = format_trade_prune_emergency(obj, tag, portfolio=port)
                elif should_notify_normal_trade(obj, allowed_arms, tg_tiers):
                    msg = format_trade_message(obj, tag, portfolio=port)

                if msg is not None:
                    if not sender.send(msg):
                        break
                    if dedup_key is not None:
                        state.record_critical_key(dedup_key)
                    state.file_offsets[trades_key] = state.file_offsets.get(trades_key, 0) + line_len
                    state.save_atomic(state_path)
                    sent += 1
                    dirty = False
                    continue

            state.file_offsets[trades_key] = state.file_offsets.get(trades_key, 0) + line_len
            dirty = True
        if dirty:
            state.save_atomic(state_path)
    except OSError as err:
        print(f"[tg-notifier] I/O warning ({trades_key}): {err}", file=sys.stderr)
    return sent


def _load_v13_state_and_summary(
    vault_dir: Path,
) -> tuple[
    dict[str, Any] | None,
    dict[str, Any] | None,
    dict[tuple[str, str], dict[str, Any]],
    str,
    int,
    int,
]:
    latest_obj = _read_json_dict(vault_dir / "latest_state.json")
    summary_obj = _read_json_dict(vault_dir / "summary_all.json")
    if latest_obj is None and summary_obj is None:
        return None, None, {}, "", 0, 0

    latest_run_id = str(latest_obj.get("run_id") or "") if latest_obj is not None else ""
    sum_run_id = str(summary_obj.get("run_id") or "") if summary_obj is not None else ""
    use_summary = summary_obj is not None and (
        latest_obj is None or not latest_run_id or not sum_run_id or sum_run_id == latest_run_id
    )

    if use_summary:
        assert summary_obj is not None
        inner = summary_obj.get("summary") if isinstance(summary_obj.get("summary"), dict) else {}
        run_id = sum_run_id or latest_run_id
        events_count = int(inner.get("events_total") or (latest_obj or {}).get("events_processed") or 0)
        global_drift = int(
            summary_obj.get("global_max_abs_drift_e8")
            or inner.get("global_max_abs_drift_e8")
            or (latest_obj or {}).get("global_max_abs_drift_e8")
            or 0
        )
        snaps = _collect_snapshots_from_summary(summary_obj)
        vl_map = _extract_vault_locked_from_regimes(vault_dir, 0)
        vl_map.update(_extract_vault_locked_from_summary(summary_obj))
        comp_map = _extract_compound_from_regimes(vault_dir, 0)
        comp_map.update(_extract_compound_from_summary(summary_obj))
    else:
        assert latest_obj is not None
        run_id = latest_run_id
        pulse_seq = int(latest_obj.get("pulse_seq") or 0)
        events_count = int(latest_obj.get("events_processed") or 0)
        global_drift = int(latest_obj.get("global_max_abs_drift_e8") or 0)
        snaps = [x for x in (latest_obj.get("snapshots") or []) if isinstance(x, dict)]
        vl_map = _extract_vault_locked_from_regimes(vault_dir, pulse_seq)
        comp_map = _extract_compound_from_regimes(vault_dir, pulse_seq)

    index = _build_v13_portfolio_index(snaps, vl_map, comp_map)
    return latest_obj, summary_obj, index, run_id, events_count, global_drift


def process_vault_once(
    vault_dir: Path,
    state_path: Path,
    state: NotifierState,
    sender: TelegramSender,
    tag: str,
    allowed_arms: set[str],
    tg_tiers: set[str],
    heartbeat_secs: float,
    now_ts: float | None = None,
) -> tuple[int, bool, bool]:
    """Run one V1.3 5-vault poll pass. Returns (alerts_sent, sent_heartbeat, sent_eof)."""
    now = time.time() if now_ts is None else now_ts
    latest_obj, summary_obj, index, run_id, events_count, global_drift = _load_v13_state_and_summary(
        vault_dir
    )
    latest_wallets = {k: v["op_wallet_e8"] for k, v in index.items()}

    sent_alerts = 0
    for canon_arm, vdir, _ in V13_ARMS:
        arm_dir = vault_dir / vdir
        if not arm_dir.is_dir():
            continue
        events_path = arm_dir / "events.jsonl"
        trades_path = arm_dir / "trades.jsonl"
        events_key = f"{vdir}/events.jsonl"
        trades_key = f"{vdir}/trades.jsonl"

        trades_off = state.file_offsets.get(trades_key, 0)
        pending_wallets = _peek_trade_wallets(trades_path, trades_off)
        sent_alerts += _process_vault_events(
            events_path,
            events_key,
            canon_arm,
            pending_wallets,
            latest_wallets,
            state_path,
            state,
            sender,
            tag,
        )
        sent_alerts += _process_vault_trades(
            trades_path,
            trades_key,
            canon_arm,
            allowed_arms,
            tg_tiers,
            state_path,
            state,
            sender,
            tag,
            portfolio_index=index,
        )

    if index:
        sent_alerts += _check_hit_95_alerts(index, state_path, state, sender, tag)

    sent_hb = False
    if heartbeat_secs > 0 and (now - state.last_heartbeat_ts) >= heartbeat_secs and index:
        hb_msg = _format_v13_summary_message(
            index, tag, run_id, events_count, global_drift, is_eof=False
        )
        if hb_msg and sender.send(hb_msg):
            state.last_heartbeat_ts = now
            state.save_atomic(state_path)
            sent_hb = True

    sent_eof = False
    if summary_obj is not None:
        inner = summary_obj.get("summary") if isinstance(summary_obj.get("summary"), dict) else {}
        eof_ev = int(inner.get("events_total") or 0)
        eof_run_id = str(summary_obj.get("run_id") or f"eof_{eof_ev}")
        latest_rid = str(latest_obj.get("run_id") or "") if latest_obj is not None else ""
        rid_matches = (not latest_rid) or (not summary_obj.get("run_id")) or (eof_run_id == latest_rid)
        if rid_matches and eof_run_id != state.eof_run_id:
            eof_snaps = _collect_snapshots_from_summary(summary_obj)
            eof_vl = _extract_vault_locked_from_summary(summary_obj)
            eof_comp = _extract_compound_from_summary(summary_obj)
            eof_idx = _build_v13_portfolio_index(eof_snaps, eof_vl, eof_comp)
            eof_drift = int(
                summary_obj.get("global_max_abs_drift_e8")
                or inner.get("global_max_abs_drift_e8")
                or 0
            )
            eof_msg = _format_v13_summary_message(
                eof_idx, tag, eof_run_id, eof_ev, eof_drift, is_eof=True
            )
            if eof_msg and sender.send(eof_msg):
                state.eof_run_id = eof_run_id
                state.save_atomic(state_path)
                sent_eof = True

    return sent_alerts, sent_hb, sent_eof


def _self_test_legacy_and_units(root: Path) -> None:
    assert norm_arm("M0Gen2Sv") == "M0Gen2Sv"
    assert norm_arm("M0") == "M0Gen2Sv"
    assert norm_arm("M1") == "M1M2SteroidsHiVol"
    assert norm_arm("M1M2SteroidsHiVol") == "M1M2SteroidsHiVol"
    assert norm_arm("M1_M2_STEROIDS_HIVOL") == "M1M2SteroidsHiVol"
    assert norm_arm("M1_HiVol") == "M1M2SteroidsHiVol"
    assert norm_arm("M1AntiLossSv") == "M1AntiLossSv"
    assert norm_arm("M1_ANTILOSS_SV") == "M1AntiLossSv"
    assert norm_arm("M2GreenOptSv") == "M2GreenOptSv"
    assert norm_arm("M3") == "M3M2Steroids12"
    assert norm_arm("M3M2Steroids12") == "M3M2Steroids12"
    assert norm_arm("M3_M2_STEROIDS_12") == "M3M2Steroids12"
    assert norm_arm("M3AntiLossSprtBounded") == "M3AntiLossSprtBounded"
    assert norm_arm("M4") == "M4M2Steroids18"
    assert norm_arm("M4_18Coins") == "M4M2Steroids18"
    assert norm_arm("M1M2Foo") == "M1M2SteroidsHiVol"
    assert norm_arm("M3M2Bar") == "M3M2Steroids12"
    assert format_arm_label("M0Gen2Sv") == "M0 | M0Gen2Sv"
    assert format_arm_label("M1M2SteroidsHiVol") == "M1 | M1M2SteroidsHiVol"
    assert format_arm_label("M1AntiLossSv") == "M1 | M1AntiLossSv"
    assert format_arm_label("M1") == "M1 | M1M2SteroidsHiVol"
    assert format_arm_label("M2GreenOptSv") == "M2 | M2GreenOptSv"
    assert format_arm_label("M3M2Steroids12") == "M3 | M3M2Steroids12"
    assert format_arm_label("M3AntiLossSprtBounded") == "M3 | M3AntiLossSprtBounded"
    assert format_arm_label("M4M2Steroids18") == "M4 | M4M2Steroids18"

    assert norm_tier("Micro64") == "Micro64"
    assert norm_tier("micro") == "Micro64"
    assert norm_tier(64) == "Micro64"
    assert norm_tier("200") == "Tier200"
    assert norm_tier("Tier200") == "Tier200"
    assert norm_tier("500") == "Tier500"
    assert norm_tier("$1,000") == "Tier1000"
    assert norm_tier("2000") == "Control2000"
    assert norm_tier("control") == "Control2000"
    assert norm_tier("2500") == "Tier2500"
    assert parse_tier_filter("Micro64,Tier200") == {"Micro64", "Tier200"}
    assert parse_tier_filter("ALL") == set()
    assert should_notify_normal_trade({"arm": "M3M2Steroids12", "tier": "Tier200"}, {"M3M2Steroids12"}, {"Micro64", "Tier200"})
    assert should_notify_normal_trade({"arm": "M3M2Steroids12", "tier": "Tier500"}, {"M3M2Steroids12"}, set())

    a_def = parse_args([])
    assert a_def.arms == DEFAULT_ARMS and a_def.tg_tiers == "Micro64"
    a_v13 = parse_args(["--vault-dir", str(root / "v13")])
    assert a_v13.arms == DEFAULT_V13_ARMS and a_v13.tg_tiers == "Micro64"
    a_leg = parse_args(["--tier", "Control2000"])
    assert a_leg.tier == "Control2000" and a_leg.tg_tiers == "Control2000"
    a_both = parse_args(["--tier", "Control2000", "--tg-tiers", "Micro64,Tier500"])
    assert a_both.tier == "Control2000" and a_both.tg_tiers == "Micro64,Tier500"

    long_msg = "\n".join(f"line_{i:04d}_" + ("x" * 90) for i in range(60))
    chunks = split_telegram_message(long_msg, MAX_TELEGRAM_CHARS)
    assert len(chunks) >= 2 and all(len(c) <= MAX_TELEGRAM_CHARS for c in chunks)
    assert "\n".join(chunks) == long_msg

    env_p = root / ".env"
    env_p.write_text(
        '# comment\nexport TELEGRAM_BOT_TOKEN="tok_test_123"\nTELEGRAM_CHAT_ID=999999\n',
        encoding="utf-8",
        newline="\n",
    )
    parsed = parse_env_file(env_p)
    assert parsed["TELEGRAM_BOT_TOKEN"] == "tok_test_123"
    assert parsed["TELEGRAM_CHAT_ID"] == "999999"

    trades_p = root / "trades.jsonl"
    events_p = root / "events.jsonl"
    state_p = root / "state.json"

    def mk_trade(
        arm: str, tier: str, sym: str, side: str, epx: int, xpx: int, net: int, bps: float, reason: str, wal: int
    ) -> str:
        return json.dumps(
            {
                "ts_ns": 1_765_000_000_000_000_000,
                "arm": arm,
                "tier": tier,
                "symbol": sym,
                "side": side,
                "qty_e8": 100_000_000,
                "entry_px_e8": epx,
                "exit_px_e8": xpx,
                "gross_e8": net + 840_000,
                "fees_e8": 840_000,
                "funding_e8": 0,
                "net_e8": net,
                "net_bps": bps,
                "hold_secs": 42.1,
                "exit_reason": reason,
                "wallet_after_e8": wal,
                "drift_e8": 0,
            }
        )

    lines = [
        mk_trade("M0Gen2Sv", "Micro64", "ADAUSDT", "Long", 50_000_000, 50_100_000, 100_000, 1.0, "TakeProfitSv", 6_400_100_000),
        mk_trade("M0Gen2Sv", "Micro64", "XRPUSDT", "Short", 100_000_000, 120_000_000, -2_100_000_000, -1944.5, "IsolatedLiquidation", 4_300_000_000),
        mk_trade("M2GreenOptSv", "Control2000", "SOLUSDT", "Long", 14_210_000_000, 14_227_000_000, 16_800_000, 11.96, "TakeProfitSv", 200_016_800_000),
        mk_trade("M2GreenOptSv", "Micro64", "SOLUSDT", "Long", 14_210_000_000, 14_227_000_000, 1_680_000, 11.96, "TakeProfitSv", 6_401_680_000),
    ]
    trades_p.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    events_p.write_text(
        json.dumps(
            {
                "ts_ns": 1_765_000_000_000_000_000,
                "events_processed": 12345,
                "snapshots": [
                    {"arm": "M0Gen2Sv", "tier": "Micro64", "wallet_e8": 6_375_000_000, "equity_mtm_e8": 6_350_000_000, "wins": 1, "losses": 2, "zombies_open": 3, "liquidations_count": 1, "max_abs_drift_e8": 0},
                    {"arm": "M1AntiLossSv", "tier": "Micro64", "wallet_e8": 6_400_000_000, "equity_mtm_e8": 6_400_000_000, "wins": 0, "losses": 0, "zombies_open": 0, "liquidations_count": 0, "max_abs_drift_e8": 0},
                    {"arm": "M2GreenOptSv", "tier": "Micro64", "wallet_e8": 6_401_680_000, "equity_mtm_e8": 6_401_680_000, "wins": 1, "losses": 0, "zombies_open": 0, "liquidations_count": 0, "max_abs_drift_e8": 0},
                    {"arm": "M3AntiLossSprtBounded", "tier": "Micro64", "wallet_e8": 6_398_000_000, "equity_mtm_e8": 6_398_000_000, "wins": 0, "losses": 1, "zombies_open": 0, "liquidations_count": 0, "max_abs_drift_e8": 0},
                ],
            }
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )

    sent: list[str] = []
    sender = TelegramSender("", "", 0.0, False, sink=lambda msg: (sent.append(msg), True)[1])
    allowed = {norm_arm(x) for x in DEFAULT_ARMS.split(",")}
    state = NotifierState.load(state_p)
    cfg = (DEFAULT_TAG, allowed, norm_tier(DEFAULT_TIER), 14400.0)

    n1, hb1 = process_once(trades_p, events_p, state_p, state, sender, cfg, now_ts=1000.0)
    assert n1 == 2 and not hb1, f"expected 2 trades and no hb at t=1000, got {n1}, {hb1}"
    assert DEFAULT_TAG in sent[0] and "🚨 LIQUIDACIÓN AISLADA 5x | M0 | M0Gen2Sv ($64) | XRPUSDT Short" in sent[0]
    assert "Wallet: $43.0000 | Vault: $0.0000 | Neto: -$21.0000" in sent[0]
    assert "uPnL: +$0.0000 (+0.00%) | MTM: $43.0000 (-32.81%)" in sent[0]
    assert DEFAULT_TAG in sent[1] and "🟢 WIN | M2 | M2GreenOptSv ($64) | SOLUSDT Long" in sent[1]
    assert "Entry: 142.10 -> Exit: 142.27 (+11.96 bps)" in sent[1]
    assert "Neto: +$0.0168 | Fees: $0.0084 | Hold: 42.1s" in sent[1]
    assert "Wallet: $64.0168 | Vault: $0.0000 | Neto: +$0.0168" in sent[1]
    assert "uPnL: +$0.0000 (+0.00%) | MTM: $64.0168 (+0.03%)" in sent[1]

    state2 = NotifierState.load(state_p)
    n2, hb2 = process_once(trades_p, events_p, state_p, state2, sender, cfg, now_ts=2000.0)
    assert n2 == 0 and not hb2 and len(sent) == 2

    partial = mk_trade("M3AntiLossSprtBounded", "Micro64", "AVAXUSDT", "Short", 2_000_000_000, 2_020_000_000, -1_200_000, -12.0, "DynamicStop", 6_398_800_000)
    with trades_p.open("a", encoding="utf-8", newline="\n") as f:
        f.write(partial[:25])
    n3, _ = process_once(trades_p, events_p, state_p, state2, sender, cfg, now_ts=2010.0)
    assert n3 == 0 and len(sent) == 2
    with trades_p.open("a", encoding="utf-8", newline="\n") as f:
        f.write(partial[25:] + "\n")
    n4, hb4 = process_once(trades_p, events_p, state_p, state2, sender, cfg, now_ts=20000.0)
    assert n4 == 1 and hb4 and len(sent) == 4
    assert "🔴 LOSS | M3 | M3AntiLossSprtBounded ($64) | AVAXUSDT Short" in sent[2]
    assert "Wallet: $63.9880 | Vault: $0.0000 | Neto: -$0.0120" in sent[2]
    assert "uPnL: +$0.0000 (+0.00%) | MTM: $63.9880 (-0.02%)" in sent[2]
    for trade_msg in (sent[0], sent[1], sent[2]):
        low = trade_msg.lower()
        assert "razon" not in low and "razón" not in low and "drift" not in low
    missing_fallback = format_trade_message(
        {"arm": "M1", "tier": "Micro64", "symbol": "SOLUSDT", "side": "Long"},
        DEFAULT_TAG,
    )
    assert "Wallet: $64.0000 | Vault: $0.0000 | Neto: +$0.0000" in missing_fallback
    assert "uPnL: +$0.0000 (+0.00%) | MTM: $64.0000 (+0.00%)" in missing_fallback
    assert "razon" not in missing_fallback.lower() and "drift" not in missing_fallback.lower()
    assert "📊 HEARTBEAT ($64 Micro64 | Ev: 12,345)" in sent[3]
    assert "M0: Wal $63.7500" in sent[3] and "M2: Wal $64.0168" in sent[3]

    trades_p.write_text(lines[3] + "\n", encoding="utf-8", newline="\n")
    n5, _ = process_once(trades_p, events_p, state_p, state2, sender, cfg, now_ts=20010.0)
    assert n5 == 1 and len(sent) == 5

    # Verify bounded FIFO seen_critical_keys cap (4096).
    fifo_state = NotifierState()
    for i in range(4150):
        fifo_state.record_critical_key(f"k_{i}")
    assert len(fifo_state.seen_critical_keys) == MAX_SEEN_CRITICAL_KEYS
    assert fifo_state.seen_critical_keys[0] == "k_54"
    assert fifo_state.seen_critical_keys[-1] == "k_4149"

    # Verify legacy --summary-json ($95 milestone + EOF once).
    leg_sum_p = root / "legacy_summary.json"
    leg_sum_p.write_text(
        json.dumps(
            {
                "run_id": "leg_run_1",
                "events_total": 999,
                "global_max_abs_drift_e8": 0,
                "portfolios": [
                    {
                        "arm": "M3AntiLossSprtBounded",
                        "tier": "Micro64",
                        "wallet_e8": 9_600_000_000,
                        "equity_mtm_e8": 9_600_000_000,
                        "unrealized_pnl_e8": 0,
                        "realized_net_e8": 3_200_000_000,
                        "trades_closed": 10,
                        "liquidations_count": 0,
                        "max_abs_drift_e8": 0,
                    }
                ],
            }
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    n6, _ = process_once(
        trades_p, events_p, state_p, state2, sender, cfg, now_ts=20020.0, summary_path=leg_sum_p
    )
    assert n6 == 1 and len(sent) == 7
    assert "🎯 HITO $64 -> $95 ALCANZADO | M3 | M3AntiLossSprtBounded ($64 Micro64)" in sent[5]
    assert "🏁 CIERRE EOF V1.3 | Run: leg_run_1 | Ev: 999 | GlobalDrift: 0" in sent[6]
    n7, _ = process_once(
        trades_p, events_p, state_p, state2, sender, cfg, now_ts=20030.0, summary_path=leg_sum_p
    )
    assert n7 == 0 and len(sent) == 7


def _self_test_v13_vault(root: Path) -> None:
    vault_dir = root / "v13_vault"
    state_p = root / "v13_state.json"
    all_tiers = ("Micro64", "Tier200", "Tier500", "Tier1000", "Control2000")

    def mk_vault_trade(
        tid: int,
        arm: str,
        tier: str,
        sym: str,
        side: str,
        epx: int,
        xpx: int,
        net: int,
        bps: float,
        reason: str,
        wal: int,
        ts_ns: int = 1_765_000_000_000_000_000,
    ) -> str:
        return json.dumps(
            {
                "run_id": "v13_run_777",
                "trade_id": tid,
                "arm": arm,
                "tier": tier,
                "symbol": sym,
                "side": side,
                "qty_e8": 100_000_000,
                "entry_px_e8": epx,
                "exit_px_e8": xpx,
                "close_ts_ns": ts_ns,
                "hold_ns": 42_100_000_000,
                "gross_e8": net + 840_000,
                "fee_in_e8": 500_000,
                "fee_out_e8": 340_000,
                "funding_e8": 0,
                "net_e8": net,
                "net_bps": bps,
                "exit_reason": reason,
                "wallet_after_e8": wal,
                "drift_e8": 0,
                "sinking_fund_after_e8": 2_500_000_000,
                "mae_bps": 620.0,
                "min_dist_liq_pct": 8.5,
            }
        )

    for _, vdir, _ in V13_ARMS:
        (vault_dir / vdir).mkdir(parents=True, exist_ok=True)
        (vault_dir / vdir / "trades.jsonl").write_text("", encoding="utf-8", newline="\n")
        (vault_dir / vdir / "events.jsonl").write_text("", encoding="utf-8", newline="\n")

    # M0: Liquidation on Tier500 in BOTH events.jsonl & trades.jsonl (must fire once with wallet_after_e8),
    # plus a fallback liquidation on Tier1000 in trades.jsonl only (must also fire),
    # plus suppressed TakeProfitSv on Tier200.
    (vault_dir / "M0_Gen2Sv" / "events.jsonl").write_text(
        json.dumps(
            {
                "event_type": "liquidation",
                "ts_ns": 1_765_000_000_000_000_100,
                "arm": "M0Gen2Sv",
                "tier": "Tier500",
                "symbol": "XRPUSDT",
                "side": "Short",
                "qty_e8": 100_000_000,
                "entry_px_e8": 100_000_000,
                "mark_px_e8": 120_000_000,
                "margin_lost_e8": 2_000_000_000,
                "net_e8": -2_100_000_000,
                "trade_id": 1,
            }
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    (vault_dir / "M0_Gen2Sv" / "trades.jsonl").write_text(
        "\n".join(
            [
                mk_vault_trade(1, "M0Gen2Sv", "Tier500", "XRPUSDT", "Short", 100_000_000, 120_000_000, -2_100_000_000, -1944.5, "IsolatedLiquidation", 47_900_000_000),
                mk_vault_trade(2, "M0Gen2Sv", "Tier200", "ADAUSDT", "Long", 50_000_000, 50_100_000, 100_000, 1.0, "TakeProfitSv", 20_000_100_000),
                mk_vault_trade(3, "M0Gen2Sv", "Tier1000", "DOGEUSDT", "Long", 20_000_000, 16_000_000, -4_000_000_000, -1944.5, "IsolatedLiquidation", 96_000_000_000),
            ]
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )

    # M1: PruneAction(Emergency) on Control2000 + matching PruneEmergency trade 25ms later (must fire once),
    # plus AntiStub event (must NOT fire critical alert), plus fallback PruneEmergency on Tier200 (must fire).
    (vault_dir / "M1_HiVol" / "events.jsonl").write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "event_type": "prune_action",
                        "ts_ns": 1_765_000_001_000_000_000,
                        "arm": "M1M2SteroidsHiVol",
                        "tier": "Tier200",
                        "symbol": "SUIUSDT",
                        "side": "Long",
                        "rule": "AntiStub",
                        "action": "maker_bbo_evict",
                        "cost_e8": 500_000,
                        "fill_ratio": 0.08,
                        "age_secs": 1900.0,
                        "mae_bps": 12.0,
                        "dist_liq_pct": 18.0,
                        "sinking_fund_e8": 100_000_000,
                    }
                ),
                json.dumps(
                    {
                        "event_type": "prune_action",
                        "ts_ns": 1_765_000_002_000_000_000,
                        "arm": "M1M2SteroidsHiVol",
                        "tier": "Control2000",
                        "symbol": "AVAXUSDT",
                        "side": "Long",
                        "rule": "Emergency",
                        "action": "emergency_taker_close",
                        "cost_e8": 1_250_000_000,
                        "fill_ratio": 1.0,
                        "age_secs": 86500.0,
                        "mae_bps": 620.0,
                        "dist_liq_pct": 8.5,
                        "sinking_fund_e8": 2_500_000_000,
                    }
                ),
            ]
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    (vault_dir / "M1_HiVol" / "trades.jsonl").write_text(
        "\n".join(
            [
                mk_vault_trade(1, "M1M2SteroidsHiVol", "Control2000", "AVAXUSDT", "Long", 2_000_000_000, 1_875_000_000, -1_250_000_000, -625.0, "PruneEmergency", 198_750_000_000, ts_ns=1_765_000_002_025_000_000),
                mk_vault_trade(2, "M1M2SteroidsHiVol", "Tier200", "DOTUSDT", "Short", 500_000_000, 530_000_000, -300_000_000, -610.0, "PruneEmergency", 17_000_000_000, ts_ns=1_765_000_003_000_000_000),
            ]
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )

    # M2: Normal Micro64 TakeProfitSv (allowed -> fires with hold_secs=42.1s & fees=$0.0084) + suppressed Tier500.
    (vault_dir / "M2_GreenOptSv" / "trades.jsonl").write_text(
        "\n".join(
            [
                mk_vault_trade(1, "M2GreenOptSv", "Tier500", "SOLUSDT", "Long", 14_210_000_000, 14_227_000_000, 16_800_000, 11.96, "TakeProfitSv", 50_016_800_000),
                mk_vault_trade(2, "M2GreenOptSv", "Micro64", "SOLUSDT", "Long", 14_210_000_000, 14_227_000_000, 1_680_000, 11.96, "TakeProfitSv", 6_401_680_000),
            ]
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )

    # M3: VaultSweep on Tier1000 (critical -> fires even though --tg-tiers Micro64).
    (vault_dir / "M3_M2Steroids12" / "events.jsonl").write_text(
        json.dumps(
            {
                "event_type": "vault_sweep",
                "ts_ns": 1_765_000_004_000_000_000,
                "arm": "M3M2Steroids12",
                "tier": "Tier1000",
                "amount_e8": 1_000_000_000,
                "op_wallet_after_e8": 100_500_000_000,
                "vault_pending_after_e8": 250_000_000,
                "vault_locked_after_e8": 1_000_000_000,
                "phase_after": "Payback",
            }
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )

    # M4: Normal PruneAntiStub on Micro64 (allowed) + suppressed Control2000 TakeProfitSv.
    (vault_dir / "M4_18Coins" / "trades.jsonl").write_text(
        "\n".join(
            [
                mk_vault_trade(1, "M4M2Steroids18", "Control2000", "AAVEUSDT", "Long", 15_000_000_000, 15_020_000_000, 2_000_000, 12.5, "TakeProfitSv", 200_002_000_000),
                mk_vault_trade(2, "M4M2Steroids18", "Micro64", "EDENUSDT", "Long", 1_000_000_000, 1_000_200_000, 20_000, 1.5, "PruneAntiStub", 6_400_020_000),
            ]
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )

    # Build 25-portfolio latest_state.json + regime_1m.jsonl.
    # Anti-double-counting check:
    # - M1 Micro64 has OpWallet=$80 + uPnL=$0 + VaultLocked=$10 => E_total_MTM=$90 (< $95, must NOT fire!)
    # - M3 Micro64 has OpWallet=$75 + uPnL=+$2 + VaultLocked=$18.50 => E_total_MTM=$95.50 (>= $95, MUST fire once!)
    micro_metrics: dict[str, tuple[int, int, int, int, int, int]] = {
        "M0Gen2Sv": (6_300_000_000, -100_000_000, 0, -200_000_000, 4, 1),
        "M1M2SteroidsHiVol": (8_000_000_000, 0, 1_000_000_000, 2_600_000_000, 12, 0),
        "M2GreenOptSv": (6_401_680_000, 20_000_000, 0, 1_680_000, 2, 0),
        "M3M2Steroids12": (7_500_000_000, 200_000_000, 1_850_000_000, 2_950_000_000, 18, 0),
        "M4M2Steroids18": (8_200_000_000, 150_000_000, 500_000_000, 2_300_000_000, 20, 0),
    }
    snapshots: list[dict[str, Any]] = []
    for canon_arm, vdir, _ in V13_ARMS:
        reg_tiers: list[dict[str, Any]] = []
        for tier in all_tiers:
            if tier == "Micro64":
                wal, upnl, vl, net, tr_c, liq_c = micro_metrics[canon_arm]
            else:
                w0 = tier_w0_e8(tier)
                wal = w0 + (100_000_000 if canon_arm in ("M3M2Steroids12", "M4M2Steroids18") else 0)
                upnl = 50_000_000 if canon_arm == "M4M2Steroids18" else 0
                vl = 200_000_000 if canon_arm in ("M1M2SteroidsHiVol", "M3M2Steroids12", "M4M2Steroids18") else 0
                net = (wal + vl) - w0
                tr_c = 5
                liq_c = 1 if (canon_arm == "M0Gen2Sv" and tier == "Tier500") else 0
            eq_mtm = wal + vl + upnl
            snapshots.append(
                {
                    "arm": canon_arm,
                    "tier": tier,
                    "wallet_e8": wal,
                    "equity_mtm_e8": eq_mtm,
                    "unrealized_pnl_e8": upnl,
                    "realized_net_e8": net,
                    "fees_e8": 1_000_000,
                    "funding_e8": 0,
                    "max_abs_drift_e8": 0,
                    "trades_closed": tr_c,
                    "wins": tr_c,
                    "losses": 0,
                    "liquidations_count": liq_c,
                }
            )
            reg_tiers.append(
                {
                    "tier": tier,
                    "wallet_e8": wal,
                    "equity_mtm_e8": eq_mtm,
                    "upnl_e8": upnl,
                    "vault_locked_e8": vl,
                }
            )
        (vault_dir / vdir / "regime_1m.jsonl").write_text(
            json.dumps({"pulse_seq": 7, "ts_ns": 1_765_000_005_000_000_000, "arm": canon_arm, "tiers": reg_tiers}) + "\n",
            encoding="utf-8",
            newline="\n",
        )

    assert len(snapshots) == 25
    (vault_dir / "latest_state.json").write_text(
        json.dumps(
            {
                "run_id": "v13_run_777",
                "pulse_seq": 7,
                "ts_ns": 1_765_000_005_000_000_000,
                "events_processed": 54321,
                "global_max_abs_drift_e8": 0,
                "snapshots": snapshots,
                "open_positions": [],
            }
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )

    sent: list[str] = []
    sender = TelegramSender("", "", 0.0, False, sink=lambda msg: (sent.append(msg), True)[1])
    allowed = {norm_arm(x) for x in DEFAULT_V13_ARMS.split(",")}
    tg_tiers = parse_tier_filter("Micro64")
    state = NotifierState.load(state_p)

    # Pass 1 at t=1000 (before 4h heartbeat):
    # Expected 8 alerts:
    # 1. M0 Tier500 liquidation (events.jsonl, deduped against trades.jsonl, with wallet $479.0000)
    # 2. M0 Tier1000 liquidation fallback (trades.jsonl)
    # 3. M1 Control2000 prune_action(Emergency) (events.jsonl, deduped against PruneEmergency trade)
    # 4. M1 Tier200 PruneEmergency fallback (trades.jsonl)
    # 5. M2 Micro64 TakeProfitSv (allowed tier)
    # 6. M3 Tier1000 vault_sweep (events.jsonl)
    # 7. M4 Micro64 PruneAntiStub (allowed tier)
    # 8. M3 Micro64 $64->$95 crossing ($95.50; M1 at $90.00 must NOT trigger!)
    n1, hb1, eof1 = process_vault_once(
        vault_dir, state_p, state, sender, DEFAULT_TAG, allowed, tg_tiers, 14400.0, now_ts=1000.0
    )
    assert n1 == 8 and not hb1 and not eof1, f"expected 8 alerts, got {n1}, msgs={sent}"
    joined = "\n===\n".join(sent)
    assert "🚨 LIQUIDACIÓN AISLADA 5x | M0 | M0Gen2Sv ($500) | XRPUSDT Short" in joined
    assert "Wallet restante: $479.0000" in joined
    assert "🚨 LIQUIDACIÓN AISLADA 5x | M0 | M0Gen2Sv ($1,000) | DOGEUSDT Long" in joined
    assert "🧯 PRUNE EMERGENCY (Nivel 2 1:1) | M1 | M1M2SteroidsHiVol ($2,000) | AVAXUSDT Long" in joined
    assert "🧯 PRUNE EMERGENCY (Nivel 2 1:1) | M1 | M1M2SteroidsHiVol ($200) | DOTUSDT Short" in joined
    assert "Wallet: $200.0000 | Vault: $2.0000 | Neto: +$2.0000" in joined
    assert "uPnL: +$0.0000 (+0.00%) | MTM: $202.0000 (+1.00%)" in joined
    assert "🟢 WIN | M2 | M2GreenOptSv ($64) | SOLUSDT Long" in joined
    assert "Fees: $0.0084 | Hold: 42.1s" in joined
    assert "Wallet: $64.0168 | Vault: $0.0000 | Neto: +$0.0168" in joined
    assert "uPnL: +$0.2000 (+0.31%) | MTM: $64.2168 (+0.34%)" in joined
    assert "🏦 VAULT SWEEP (Opción A+) | M3 | M3M2Steroids12 ($1,000) | Fase: Payback" in joined
    assert "🟢 WIN | M4 | M4M2Steroids18 ($64) | EDENUSDT Long" in joined
    assert "Wallet: $82.0000 | Vault: $5.0000 | Neto: +$23.0000" in joined
    assert "uPnL: +$1.5000 (+2.34%) | MTM: $88.5000 (+38.28%)" in joined
    assert "MTM: $93.5000" not in joined
    assert "ADAUSDT" not in joined and "AAVEUSDT" not in joined
    assert "SUIUSDT" not in joined
    for alert_msg in sent[:8]:
        low = alert_msg.lower()
        assert "razon" not in low and "razón" not in low and "drift" not in low
    assert "🎯 HITO $64 -> $95 ALCANZADO | M3 | M3M2Steroids12 ($64 Micro64)" in joined
    assert "E_total_MTM: $95.5000" in joined
    assert "OpWallet: $75.0000 | uPnL: +$2.0000 | VaultLocked: $18.5000" in joined
    assert "HITO $64 -> $95 ALCANZADO | M1 | M1M2SteroidsHiVol" not in joined
    assert len(state.hit_95_arms) == 1 and state.hit_95_arms[0] == "M3M2Steroids12"

    # Pass 2 after full state reload at t=15000 (triggers 4h heartbeat, zero duplicates!):
    state2 = NotifierState.load(state_p)
    n2, hb2, eof2 = process_vault_once(
        vault_dir, state_p, state2, sender, DEFAULT_TAG, allowed, tg_tiers, 14400.0, now_ts=15000.0
    )
    assert n2 == 0 and hb2 and not eof2 and len(sent) == 9
    hb_msg = sent[8]
    assert len(hb_msg) <= MAX_TELEGRAM_CHARS
    assert "📊 HEARTBEAT V1.3 | Run: v13_run_777 | Ev: 54,321 | DriftMax: 0" in hb_msg
    for short in ("M0:", "M1:", "M2:", "M3:", "M4:"):
        assert short in hb_msg
    assert "[Micro64 ($64)]" in hb_msg and "[Control2000 ($2,000)]" in hb_msg
    assert "$64 M3-M2:" in hb_msg and "$64 M1-M3:" in hb_msg and "$64 M4-M3:" in hb_msg
    assert "$2,000 M3-M2:" in hb_msg and "$2,000 M1-M3:" in hb_msg and "$2,000 M4-M3:" in hb_msg
    assert "M3: $95.50/$95.00" in hb_msg and "META ALCANZADA (+$0.50)" in hb_msg
    assert "M1: $90.00/$95.00" in hb_msg and "FALTA $5.00" in hb_msg

    # Pass 3: partial line + completion + summary_all.json EOF closure (with reload dedup):
    extra = mk_vault_trade(3, "M2GreenOptSv", "Micro64", "NEARUSDT", "Long", 500_000_000, 501_000_000, 100_000, 2.0, "TakeProfitSv", 6_401_780_000)
    with (vault_dir / "M2_GreenOptSv" / "trades.jsonl").open("a", encoding="utf-8", newline="\n") as f:
        f.write(extra[:30])
    n3, hb3, eof3 = process_vault_once(
        vault_dir, state_p, state2, sender, DEFAULT_TAG, allowed, tg_tiers, 14400.0, now_ts=15010.0
    )
    assert n3 == 0 and not hb3 and not eof3 and len(sent) == 9
    with (vault_dir / "M2_GreenOptSv" / "trades.jsonl").open("a", encoding="utf-8", newline="\n") as f:
        f.write(extra[30:] + "\n")

    arm_vaults = []
    for canon_arm, vdir, _ in V13_ARMS:
        arm_snaps = [s for s in snapshots if s["arm"] == canon_arm]
        tr_tiers = [
            {
                "tier": s["tier"],
                "vault_locked_e8": s["equity_mtm_e8"] - s["wallet_e8"] - s["unrealized_pnl_e8"],
            }
            for s in arm_snaps
        ]
        arm_vaults.append(
            {
                "run_id": "v13_run_777",
                "arm": canon_arm,
                "vault_dir": vdir,
                "tiers": arm_snaps,
                "treasury_tiers": tr_tiers,
            }
        )
    (vault_dir / "summary_all.json").write_text(
        json.dumps(
            {
                "run_id": "v13_run_777",
                "global_max_abs_drift_e8": 0,
                "arm_vaults": arm_vaults,
                "summary": {
                    "events_total": 54321,
                    "global_max_abs_drift_e8": 0,
                    "portfolios": snapshots,
                },
            }
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )

    n4, hb4, eof4 = process_vault_once(
        vault_dir, state_p, state2, sender, DEFAULT_TAG, allowed, tg_tiers, 14400.0, now_ts=15020.0
    )
    assert n4 == 1 and not hb4 and eof4 and len(sent) == 11
    assert "🟢 WIN | M2 | M2GreenOptSv ($64) | NEARUSDT Long" in sent[9]
    assert "razon" not in sent[9].lower() and "razón" not in sent[9].lower() and "drift" not in sent[9].lower()
    assert "🏁 CIERRE EOF V1.3 | Run: v13_run_777 | Ev: 54,321 | GlobalDrift: 0" in sent[10]
    assert len(sent[10]) <= MAX_TELEGRAM_CHARS

    state3 = NotifierState.load(state_p)
    n5, hb5, eof5 = process_vault_once(
        vault_dir, state_p, state3, sender, DEFAULT_TAG, allowed, tg_tiers, 14400.0, now_ts=15030.0
    )
    assert n5 == 0 and not hb5 and not eof5 and len(sent) == 11
    assert state3.eof_run_id == "v13_run_777"

    # Pass 4: verify vault trades.jsonl truncation resets per-file offset and delivers new trade.
    trunc_trade = mk_vault_trade(4, "M4M2Steroids18", "Micro64", "SOLUSDT", "Long", 14_000_000_000, 14_010_000_000, 100_000, 1.0, "TakeProfitSv", 6_400_100_000)
    (vault_dir / "M4_18Coins" / "trades.jsonl").write_text(trunc_trade + "\n", encoding="utf-8", newline="\n")
    n6, hb6, eof6 = process_vault_once(
        vault_dir, state_p, state3, sender, DEFAULT_TAG, allowed, tg_tiers, 14400.0, now_ts=15040.0
    )
    assert n6 == 1 and not hb6 and not eof6 and len(sent) == 12
    assert "🟢 WIN | M4 | M4M2Steroids18 ($64) | SOLUSDT Long" in sent[11]
    assert "razon" not in sent[11].lower() and "razón" not in sent[11].lower() and "drift" not in sent[11].lower()

    # Pass 5: verify V1.3 fallback when latest_state.json does not exist yet.
    cold_vault = root / "v13_cold_vault"
    (cold_vault / "M1_HiVol").mkdir(parents=True, exist_ok=True)
    (cold_vault / "M1_HiVol" / "trades.jsonl").write_text(
        mk_vault_trade(1, "M1M2SteroidsHiVol", "Micro64", "SOLUSDT", "Long", 14_210_000_000, 14_227_000_000, 1_680_000, 11.96, "TakeProfitSv", 6_401_680_000) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    cold_sent: list[str] = []
    cold_sender = TelegramSender("", "", 0.0, False, sink=lambda msg: (cold_sent.append(msg), True)[1])
    cold_state_p = root / "v13_cold_state.json"
    cold_n, _, _ = process_vault_once(
        cold_vault, cold_state_p, NotifierState.load(cold_state_p), cold_sender, DEFAULT_TAG, allowed, tg_tiers, 14400.0, now_ts=1000.0
    )
    assert cold_n == 1 and len(cold_sent) == 1
    assert "Wallet: $64.0168 | Vault: $0.0000 | Neto: +$0.0168" in cold_sent[0]
    assert "uPnL: +$0.0000 (+0.00%) | MTM: $64.0168 (+0.03%)" in cold_sent[0]
    assert "razon" not in cold_sent[0].lower() and "drift" not in cold_sent[0].lower()


def run_self_test() -> int:
    with tempfile.TemporaryDirectory(prefix="va3_tg_test_") as tmp:
        root = Path(tmp)
        _self_test_legacy_and_units(root)
        _self_test_v13_vault(root)
    sample_idx = _build_v13_portfolio_index(
        [
            {
                "arm": "M1M2SteroidsHiVol",
                "tier": "Micro64",
                "wallet_e8": 8_000_000_000,
                "equity_mtm_e8": 9_000_000_000,
                "unrealized_pnl_e8": -200_000_000,
                "realized_net_e8": 2_800_000_000,
                "trades_closed": 10,
                "liquidations_count": 0,
                "max_abs_drift_e8": 0,
            }
        ],
        {("M1M2SteroidsHiVol", "Micro64"): 1_200_000_000},
        {("M1M2SteroidsHiVol", "Micro64"): 1_600_000_000},
    )
    sample_port = sample_idx[("M1M2SteroidsHiVol", "Micro64")]
    sample_msg = format_trade_message(
        {
            "arm": "M1M2SteroidsHiVol",
            "tier": "Micro64",
            "symbol": "SOLUSDT",
            "side": "Long",
            "entry_px_e8": 14_210_000_000,
            "exit_px_e8": 14_227_000_000,
            "net_e8": 1_680_000,
            "net_bps": 11.96,
            "hold_secs": 42.1,
            "fees_e8": 840_000,
            "exit_reason": "TakeProfitSv",
            "wallet_after_e8": 8_000_000_000,
            "drift_e8": 0,
        },
        DEFAULT_TAG,
        portfolio=sample_port,
    )
    sample_lines = sample_msg.splitlines()
    assert sample_lines[1] == "🟢 WIN | M1 | M1M2SteroidsHiVol ($64) | SOLUSDT Long"
    assert sample_lines[4] == "Wallet: $80.0000 | Vault: $12.0000 | Neto: +$28.0000"
    assert sample_lines[5] == "uPnL: -$2.0000 (-2.50%) | MTM: $90.0000 (+40.62%)"
    assert "razon" not in sample_msg.lower() and "razón" not in sample_msg.lower() and "drift" not in sample_msg.lower()
    try:
        print(f"--- SAMPLE MESSAGE ---\n{sample_msg}\n--- END SAMPLE MESSAGE ---")
    except UnicodeEncodeError:
        safe_sample = sample_msg.encode("ascii", "ignore").decode("ascii")
        print(f"--- SAMPLE MESSAGE ---\n{safe_sample}\n--- END SAMPLE MESSAGE ---")
    print(
        "SELF-TEST PASS: legacy (5 msgs) + V1.3 5-vault/25-portfolio (11 msgs) verified, 0 duplicates, 0 network calls."
    )
    return 0


class _TrackExplicitAction(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        setattr(namespace, self.dest, values)
        setattr(namespace, f"_{self.dest}_explicit", True)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Decoupled Telegram notifier for VORTEX-ALFA-3 ablation")
    p.add_argument("--trades-jsonl", default="data_local/pilot_trades.jsonl")
    p.add_argument("--events-jsonl", default="data_local/pilot_events.jsonl")
    p.add_argument("--vault-dir", default="")
    p.add_argument("--summary-json", default="")
    p.add_argument("--state-file", default="data_local/tg_notifier_state.json")
    p.add_argument("--env-file", default="")
    p.add_argument("--tag", default=DEFAULT_TAG)
    p.add_argument("--arms", default=DEFAULT_ARMS, action=_TrackExplicitAction)
    p.add_argument("--tier", default=DEFAULT_TIER, action=_TrackExplicitAction)
    p.add_argument("--tg-tiers", default=DEFAULT_TIER, action=_TrackExplicitAction)
    p.add_argument("--min-interval-secs", type=float, default=1.5)
    p.add_argument("--heartbeat-secs", type=float, default=14400.0)
    p.add_argument("--poll-secs", type=float, default=2.0)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--once", action="store_true")
    p.add_argument("--self-test", action="store_true")
    args = p.parse_args(argv)
    if args.vault_dir and not getattr(args, "_arms_explicit", False):
        args.arms = DEFAULT_V13_ARMS
    if getattr(args, "_tier_explicit", False) and not getattr(args, "_tg_tiers_explicit", False):
        args.tg_tiers = args.tier
    elif getattr(args, "_tg_tiers_explicit", False) and not getattr(args, "_tier_explicit", False):
        args.tier = args.tg_tiers
    return args


def main() -> int:
    args = parse_args()
    if args.self_test:
        return run_self_test()
    token, chat_id = resolve_credentials(args.env_file)
    if not args.dry_run and (not token or not chat_id):
        print(
            "[tg-notifier] TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID required (env or --env-file)",
            file=sys.stderr,
        )
        return 2
    state_p = Path(args.state_file)
    state = NotifierState.load(state_p)
    sender = TelegramSender(token, chat_id, args.min_interval_secs, args.dry_run)
    allowed_arms = {norm_arm(x) for x in args.arms.split(",") if x.strip()}
    vault_dir = Path(args.vault_dir) if args.vault_dir else None
    trades_p = Path(args.trades_jsonl)
    events_p = Path(args.events_jsonl)
    summary_p = Path(args.summary_json) if args.summary_json else None
    tg_tiers = parse_tier_filter(args.tg_tiers)
    cfg = (args.tag, allowed_arms, args.tg_tiers, args.heartbeat_secs)
    while True:
        if vault_dir is not None:
            process_vault_once(
                vault_dir,
                state_p,
                state,
                sender,
                args.tag,
                allowed_arms,
                tg_tiers,
                args.heartbeat_secs,
            )
        else:
            process_once(
                trades_p,
                events_p,
                state_p,
                state,
                sender,
                cfg,
                summary_path=summary_p,
            )
        if args.once:
            break
        try:
            time.sleep(max(0.2, args.poll_secs))
        except KeyboardInterrupt:
            break
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
