"""BG-01 [1T], BG-04, and BG-06 post-TP 60s telemetry accumulators and audit formatters."""
from __future__ import annotations

import math
from typing import Any

from .vault_records import _i, _opt_f, _opt_i

BG04_KEYS: tuple[str, ...] = (
    "tp_p4_hit",
    "tp_p8_hit",
    "tp_p12_hit",
    "run_5_15_hit",
    "run_8_15_hit",
    "run_10_15_hit",
)

_STOP10_TRUE = frozenset({"true", "1", "yes", "hit", "up", "stop10", "minusa", "minus_a", "minus10"})


def parse_run_10_20(row: dict[str, Any]) -> str:
    """Normalize run_10_20 / first_hit_10_20 outcomes into 'plus_b', 'minus_a', 'timeout', or ''."""
    raw = str(row.get("first_hit_10_20") or row.get("run_10_20") or "").strip().lower()
    if not raw:
        return ""
    if raw in ("plus20", "plus_20", "plusb", "plus_b", "hit_up", "up", "b"):
        return "plus_b"
    if raw in ("minus10", "minus_10", "minusa", "minus_a", "hit_down", "down", "a"):
        return "minus_a"
    if raw in ("timeout", "to", "none", "neither"):
        return "timeout"
    return ""


def _is_hit_up(val: Any) -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return math.isfinite(val) and val > 0
    s = str(val or "").strip().lower()
    return s in ("up", "hit_up", "hitup", "true", "1", "yes") or s.startswith("plus")


def _is_truthy_stop10(val: Any) -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return math.isfinite(val) and val > 0
    return str(val or "").strip().lower() in _STOP10_TRUE


class Bg01Tracker:
    """O(1)-memory streaming accumulator for Tier100 post_tp_first_hit_60s (BG-01 [1T], BG-04, BG-06)."""

    __slots__ = (
        "total", "plus_b", "minus_a", "timeout",
        "bg04_eval", "bg04_up",
        "stop10_hit_count", "stop10_spread_sum", "stop10_spread_n",
        "stop10_l5_sum", "stop10_l5_n", "eqw_sum", "eqw_n",
    )

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.total: int = 0
        self.plus_b: int = 0
        self.minus_a: int = 0
        self.timeout: int = 0
        self.bg04_eval: list[int] = [0] * len(BG04_KEYS)
        self.bg04_up: list[int] = [0] * len(BG04_KEYS)
        self.stop10_hit_count: int = 0
        self.stop10_spread_sum: float = 0.0
        self.stop10_spread_n: int = 0
        self.stop10_l5_sum: int = 0
        self.stop10_l5_n: int = 0
        self.eqw_sum: int = 0
        self.eqw_n: int = 0

    def record(self, row: dict[str, Any]) -> None:
        self.total += 1
        outcome = parse_run_10_20(row)
        if outcome == "plus_b":
            self.plus_b += 1
        elif outcome == "minus_a":
            self.minus_a += 1
        elif outcome == "timeout":
            self.timeout += 1

        for idx, k in enumerate(BG04_KEYS):
            if k in row:
                self.bg04_eval[idx] += 1
                if _is_hit_up(row.get(k)):
                    self.bg04_up[idx] += 1

        s10_cnt_raw = row.get("stop10_hit_count")
        s10_flag = row.get("stop10_hit")
        s10_sp = _opt_f(row.get("stop10_hit_spread_bps"))
        s10_l5 = _opt_i(row.get("stop10_hit_same_l5_e8"))
        if s10_cnt_raw is not None:
            self.stop10_hit_count += max(0, _i(s10_cnt_raw))
        elif s10_flag is not None:
            if _is_truthy_stop10(s10_flag):
                self.stop10_hit_count += 1
        elif s10_sp is not None or s10_l5 is not None:
            self.stop10_hit_count += 1

        if s10_sp is not None:
            self.stop10_spread_sum += s10_sp
            self.stop10_spread_n += 1
        if s10_l5 is not None:
            self.stop10_l5_sum += s10_l5
            self.stop10_l5_n += 1
        if (eqw := _opt_i(row.get("exit_queue_wait_ms"))) is not None:
            self.eqw_sum += eqw
            self.eqw_n += 1

    def merge(self, other: Bg01Tracker) -> None:
        self.total += other.total
        self.plus_b += other.plus_b
        self.minus_a += other.minus_a
        self.timeout += other.timeout
        for idx in range(len(BG04_KEYS)):
            self.bg04_eval[idx] += other.bg04_eval[idx]
            self.bg04_up[idx] += other.bg04_up[idx]
        self.stop10_hit_count += other.stop10_hit_count
        self.stop10_spread_sum += other.stop10_spread_sum
        self.stop10_spread_n += other.stop10_spread_n
        self.stop10_l5_sum += other.stop10_l5_sum
        self.stop10_l5_n += other.stop10_l5_n
        self.eqw_sum += other.eqw_sum
        self.eqw_n += other.eqw_n

    def to_dict(self) -> dict[str, Any]:
        tot = self.total
        rate = lambda n, d: round(n / d, 4) if d > 0 else 0.0
        pct = lambda n, d: round(100.0 * n / d, 2) if d > 0 else 0.0
        sp_avg = round(self.stop10_spread_sum / self.stop10_spread_n, 3) if self.stop10_spread_n > 0 else None
        l5_avg = round(self.stop10_l5_sum / self.stop10_l5_n, 1) if self.stop10_l5_n > 0 else None
        eqw_avg = round(self.eqw_sum / self.eqw_n, 2) if self.eqw_n > 0 else None
        bg04 = {
            k: {
                "count": self.bg04_up[i],
                "evaluated": self.bg04_eval[i],
                "rate": rate(self.bg04_up[i], self.bg04_eval[i]),
                "pct": pct(self.bg04_up[i], self.bg04_eval[i]),
            }
            for i, k in enumerate(BG04_KEYS)
        }
        return {
            "tier": "Tier100",
            "total": tot,
            "plus_b": self.plus_b,
            "minus_a": self.minus_a,
            "timeout": self.timeout,
            "plus20": self.plus_b,
            "minus10": self.minus_a,
            "run_10_20": {
                "total": tot,
                "plus_b": self.plus_b,
                "minus_a": self.minus_a,
                "timeout": self.timeout,
                "plus_b_rate": rate(self.plus_b, tot),
                "minus_a_rate": rate(self.minus_a, tot),
                "timeout_rate": rate(self.timeout, tot),
                "plus_b_pct": pct(self.plus_b, tot),
                "minus_a_pct": pct(self.minus_a, tot),
                "timeout_pct": pct(self.timeout, tot),
            },
            "bg04": bg04,
            "bg06": {
                "stop10_hit_count": self.stop10_hit_count,
                "stop10_hit_spread_bps_count": self.stop10_spread_n,
                "stop10_hit_spread_bps_avg": sp_avg,
                "stop10_hit_same_l5_e8_count": self.stop10_l5_n,
                "stop10_hit_same_l5_e8_avg": l5_avg,
                "exit_queue_wait_ms_count": self.eqw_n,
                "exit_queue_wait_ms_avg": eqw_avg,
            },
            "stop10_hit_count": self.stop10_hit_count,
            "stop10_hit_spread_bps": sp_avg,
            "stop10_hit_same_l5_e8": l5_avg,
            "exit_queue_wait_ms": eqw_avg,
        }


def aggregate_bg01_1t(arms: dict[str, Any], active_arms: list[str] | tuple[str, ...]) -> dict[str, Any]:
    """Compute Tier100 BG-01 [1T] aggregate and per-arm dict across active arms."""
    agg = Bg01Tracker()
    by_arm: dict[str, dict[str, Any]] = {}
    for arm in active_arms:
        cache = arms.get(arm)
        tracker = cache.bg01_1t if cache is not None else Bg01Tracker()
        agg.merge(tracker)
        by_arm[arm] = tracker.to_dict()
    out = agg.to_dict()
    out["by_arm"] = by_arm
    return out


def _fmt_bg01_row(label: str, d: dict[str, Any]) -> str:
    r10 = d.get("run_10_20") or {}
    bg4 = d.get("bg04") or {}
    bg6 = d.get("bg06") or {}
    b4_s = " ".join(
        f"{short}={b.get('count', 0)}/{b.get('pct', 0.0):.1f}%"
        for short, key in (
            ("p4", "tp_p4_hit"), ("p8", "tp_p8_hit"), ("p12", "tp_p12_hit"),
            ("r5", "run_5_15_hit"), ("r8", "run_8_15_hit"), ("r10", "run_10_15_hit"),
        )
        for b in (bg4.get(key) or {},)
    )
    sp = bg6.get("stop10_hit_spread_bps_avg")
    l5 = bg6.get("stop10_hit_same_l5_e8_avg")
    eq = bg6.get("exit_queue_wait_ms_avg")
    sp_s = f"{sp:.2f}bp" if (sp is not None and math.isfinite(sp)) else "-"
    l5_s = f"{int(round(l5))}" if (l5 is not None and math.isfinite(l5)) else "-"
    eq_s = f"{eq:.1f}ms" if (eq is not None and math.isfinite(eq)) else "-"
    return (
        f"BG01_1T[{label}]: n={d.get('total', 0)} "
        f"run_10_20(+B={r10.get('plus_b', 0)}/{r10.get('plus_b_pct', 0.0):.1f}%,"
        f"-A={r10.get('minus_a', 0)}/{r10.get('minus_a_pct', 0.0):.1f}%,"
        f"TO={r10.get('timeout', 0)}/{r10.get('timeout_pct', 0.0):.1f}%) "
        f"| BG04({b4_s}) | BG06(stop10={bg6.get('stop10_hit_count', 0)},spread={sp_s},same_l5_e8={l5_s},exit_qwait={eq_s})"
    )


def format_bg01_audit_lines(bg01_1t: dict[str, Any], active_arms: list[str] | tuple[str, ...]) -> list[str]:
    """Format aggregate + per-arm BG-01 [1T] lines for /api/audit?format=text."""
    if not bg01_1t:
        return []
    lines = [_fmt_bg01_row("ALL", bg01_1t)]
    by_arm = bg01_1t.get("by_arm") or {}
    for arm in active_arms:
        if arm in by_arm:
            lines.append(_fmt_bg01_row(arm, by_arm[arm]))
    return lines
