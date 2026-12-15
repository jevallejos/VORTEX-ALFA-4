"""Causal shield FSMs and strict pre-entry filtering for Lab Express F3."""

from __future__ import annotations

import bisect
import math
import pathlib
import sys
from typing import Any

_LAB_DIR = pathlib.Path(__file__).resolve().parent
_RESEARCH_DIR = _LAB_DIR.parent
if str(_RESEARCH_DIR) not in sys.path:
    sys.path.insert(0, str(_RESEARCH_DIR))

import lab_v42_v3_fortress_lab2 as lab2  # noqa: E402

ARM_ORDER: tuple[str, ...] = (
    "C0_V1_HYPER",
    "C1_F3_LIVE_A24",
    "F3_VC80",
    "F3_VC90",
    "F3_POSTVC_40",
    "F3_POSTVC_50",
    "F3_DUAL_30M",
    "F3_DUAL_60M",
)

CANDIDATE_ORDER: tuple[str, ...] = (
    "F3_VC80",
    "F3_VC90",
    "F3_POSTVC_40",
    "F3_POSTVC_50",
    "F3_DUAL_30M",
    "F3_DUAL_60M",
)


def _make_arm_spec(
    name: str,
    *,
    is_control: bool = False,
    uses_a24: bool = True,
    volcap_bps: float = 120.0,
    extra_kind: str | None = None,
    release_bps: float = 40.0,
    window_min: int = 15,
    min_n: int = 5,
    enter_bps: float = 72.0,
) -> dict[str, Any]:
    return {
        "name": name,
        "is_control": bool(is_control),
        "engine": "CYCLE_V1",
        "antistub": "V3_HYPER_1200",
        "no_vault": False,
        "m3_frozen": True,
        "uses_a24": bool(uses_a24),
        "volcap_bps": float(volcap_bps),
        "extra_kind": extra_kind,
        "release_bps": float(release_bps),
        "window_min": int(window_min),
        "min_n": int(min_n),
        "enter_bps": float(enter_bps),
    }


ARM_SPECS: dict[str, dict[str, Any]] = {
    "C0_V1_HYPER": _make_arm_spec("C0_V1_HYPER", is_control=True, uses_a24=False),
    "C1_F3_LIVE_A24": _make_arm_spec("C1_F3_LIVE_A24", is_control=True, uses_a24=True),
    "F3_VC80": _make_arm_spec("F3_VC80", volcap_bps=80.0, extra_kind="volcap"),
    "F3_VC90": _make_arm_spec("F3_VC90", volcap_bps=90.0, extra_kind="volcap"),
    "F3_POSTVC_40": _make_arm_spec("F3_POSTVC_40", extra_kind="postvc", release_bps=40.0, window_min=15, min_n=5),
    "F3_POSTVC_50": _make_arm_spec("F3_POSTVC_50", extra_kind="postvc", release_bps=50.0, window_min=15, min_n=5),
    "F3_DUAL_30M": _make_arm_spec("F3_DUAL_30M", extra_kind="dual", release_bps=40.0, window_min=30, min_n=15),
    "F3_DUAL_60M": _make_arm_spec("F3_DUAL_60M", extra_kind="dual", release_bps=40.0, window_min=60, min_n=30),
}


def compute_a24_flags(plist: list[dict[str, Any]]) -> list[int]:
    """Compute causal A2.4 hysteresis shield flags (release <= 40 bps)."""
    return lab2.compute_shield_flags(plist, release_bps=40.0)


def compute_postvc_flags(
    plist: list[dict[str, Any]],
    release_bps: float,
    min_closed_after: int = 5,
    breach_ts_list: list[int] | None = None,
    volcap_bps: float = 120.0,
) -> list[int]:
    """Compute causal 1m post-volcap cooldown FSM using a 15m sliding median."""
    w15 = lab2.SlidingWindowSorter(15)
    breaches = sorted(int(b) for b in breach_ts_list) if breach_ts_list else []
    n_b = len(breaches)
    rel, vcap, min_ca = float(release_bps), float(volcap_bps), int(min_closed_after)
    cooling, closed_after, b_idx, prev_ts = False, 0, 0, -1
    flags: list[int] = []

    for p in plist:
        ts_i = int(p["ts_ns"])
        sig60 = float(p.get("sig60", 0.0))
        while b_idx < n_b and breaches[b_idx] <= prev_ts:
            b_idx += 1
        intra_breach = False
        while b_idx < n_b and breaches[b_idx] <= ts_i:
            intra_breach = True
            b_idx += 1
        fin = math.isfinite(sig60)
        w15.push(sig60 if fin else 1e9)
        if (not fin) or sig60 > vcap or intra_breach:
            cooling, closed_after = True, 0
        elif cooling:
            closed_after += 1
            if closed_after >= min_ca and w15.count() >= min_ca and w15.median() <= rel:
                cooling, closed_after = False, 0
        flags.append(1 if cooling else 0)
        prev_ts = ts_i
    return flags


def compute_fast_dual_flags(
    plist: list[dict[str, Any]],
    window_min: int,
    min_n: int,
    enter_bps: float = 72.0,
    release_bps: float = 40.0,
) -> list[int]:
    """Compute causal fast dual-threshold hysteresis FSM over window_min minutes."""
    w = lab2.SlidingWindowSorter(int(window_min))
    mn, ent, rel = int(min_n), float(enter_bps), float(release_bps)
    st = 0
    flags: list[int] = []
    for p in plist:
        sig60 = float(p.get("sig60", 0.0))
        w.push(sig60 if math.isfinite(sig60) else 1e9)
        if st == 0:
            if w.count() >= mn and w.median() >= ent:
                st = 1
        elif w.median() <= rel:
            st = 0
        flags.append(st)
    return flags


def precompute_cut_shield_flags(
    arm_name: str,
    series: dict[str, list[dict[str, Any]]],
    breach_ts_by_sym: dict[str, list[int]] | None = None,
) -> dict[str, dict[str, list[int]]]:
    """Precompute per-symbol causal a24 and extra flag vectors for an arm."""
    spec = ARM_SPECS[arm_name]
    uses_a24, extra_kind = bool(spec["uses_a24"]), spec["extra_kind"]
    vcap, rel = float(spec["volcap_bps"]), float(spec["release_bps"])
    wmin, min_n, ent = int(spec["window_min"]), int(spec["min_n"]), float(spec["enter_bps"])
    breach_map = breach_ts_by_sym or {}

    out: dict[str, dict[str, list[int]]] = {}
    for sym in sorted(series):
        plist = series[sym]
        a24_flags = compute_a24_flags(plist) if uses_a24 else [0] * len(plist)
        if extra_kind is None:
            extra_flags = [0] * len(plist)
        elif extra_kind == "volcap":
            extra_flags = [
                1 if (not math.isfinite(float(p.get("sig60", 0.0))) or float(p.get("sig60", 0.0)) > vcap) else 0
                for p in plist
            ]
        elif extra_kind == "postvc":
            extra_flags = compute_postvc_flags(
                plist, release_bps=rel, min_closed_after=min_n,
                breach_ts_list=breach_map.get(sym), volcap_bps=vcap,
            )
        elif extra_kind == "dual":
            extra_flags = compute_fast_dual_flags(
                plist, window_min=wmin, min_n=min_n, enter_bps=ent, release_bps=rel,
            )
        else:
            raise ValueError(f"Unknown extra_kind: {extra_kind!r}")
        out[sym] = {"a24": a24_flags, "extra": extra_flags}
    return out


def evaluate_entry_decision(
    arm_name: str,
    sym: str,
    entry_ts_ns: int,
    entry_sig60: float,
    series_sym: list[dict[str, Any]],
    ts_keys_sym: list[int],
    precomp_sym: dict[str, list[int]] | None,
    breach_ts_sym: list[int] | None = None,
) -> dict[str, Any]:
    """Evaluate strictly causal pre-entry gate (obs_ts_ns < entry_ts_ns) for one entry."""
    _ = sym, series_sym
    spec = ARM_SPECS[arm_name]
    ts_entry = int(entry_ts_ns)
    idx = bisect.bisect_left(ts_keys_sym, ts_entry) - 1
    obs_ts_ns = int(ts_keys_sym[idx]) if idx >= 0 else None
    assert obs_ts_ns is None or obs_ts_ns < ts_entry, (
        f"Lookahead violation: obs_ts_ns={obs_ts_ns} >= entry_ts_ns={ts_entry}"
    )

    a24_blocked = bool(spec["uses_a24"] and idx >= 0 and precomp_sym is not None and precomp_sym["a24"][idx] == 1)
    extra_kind = spec["extra_kind"]
    if extra_kind == "volcap":
        s60 = float(entry_sig60)
        extra_blocked = (not math.isfinite(s60)) or (s60 > float(spec["volcap_bps"]))
    elif extra_kind == "postvc":
        flag_blk = bool(idx >= 0 and precomp_sym is not None and precomp_sym["extra"][idx] == 1)
        intra_blk = False
        if breach_ts_sym:
            lo_b = obs_ts_ns if obs_ts_ns is not None else -1
            intra_blk = bisect.bisect_right(breach_ts_sym, lo_b) < bisect.bisect_left(breach_ts_sym, ts_entry)
        extra_blocked = flag_blk or intra_blk
    elif extra_kind == "dual":
        extra_blocked = bool(idx >= 0 and precomp_sym is not None and precomp_sym["extra"][idx] == 1)
    elif extra_kind is None:
        extra_blocked = False
    else:
        raise ValueError(f"Unknown extra_kind: {extra_kind!r}")

    blocked = a24_blocked or extra_blocked
    layer = "BOTH" if (a24_blocked and extra_blocked) else ("A24" if a24_blocked else ("EXTRA" if extra_blocked else "PASS"))
    return {
        "blocked": blocked,
        "a24_blocked": a24_blocked,
        "extra_blocked": extra_blocked,
        "obs_ts_ns": obs_ts_ns,
        "layer": layer,
    }


def _pulse_in_bounds(ts_ns: int, bounds: list[tuple[int, int]] | None) -> bool:
    if bounds is None:
        return True
    return any(int(lo) <= ts_ns <= int(hi) for lo, hi in bounds)


def apply_shield_to_cut(arm_name: str, recs: list[dict[str, Any]], cut: dict[str, Any]) -> dict[str, Any]:
    """Filter cut entries causally and compute layer veto counts plus %TimeBlocked."""
    series: dict[str, list[dict[str, Any]]] = cut.get("series") or {}
    ts_keys: dict[str, list[int]] = cut.get("ts_keys") or {
        s: [int(p["ts_ns"]) for p in pl] for s, pl in series.items()
    }
    raw_breaches: dict[str, list[int]] = cut.get("breach_ts_by_sym") or {}
    breach_map = {s: sorted(int(b) for b in v) for s, v in raw_breaches.items()}
    precomp = precompute_cut_shield_flags(arm_name, series, breach_ts_by_sym=breach_map)

    kept_recs: list[dict[str, Any]] = []
    vetoed_by_uid: dict[str, dict[str, Any]] = {}
    a24_only = extra_only = both = lookahead_violations = 0

    for r in recs:
        sym, uid, sig_ts = str(r["symbol"]), str(r["uid"]), int(r["signal_ts_ns"])
        raw_s60 = r.get("sig60_entry")
        entry_s60 = float(r.get("sigma_60s_bps", 0.0) if raw_s60 is None else raw_s60)
        dec = evaluate_entry_decision(
            arm_name, sym, sig_ts, entry_s60,
            series.get(sym, []), ts_keys.get(sym, []), precomp.get(sym), breach_map.get(sym),
        )
        obs_ts = dec["obs_ts_ns"]
        if obs_ts is not None and not (obs_ts < sig_ts):
            lookahead_violations += 1
        if dec["blocked"]:
            vetoed_by_uid[uid] = {**dec, "uid": uid, "symbol": sym, "signal_ts_ns": sig_ts, "sig60_entry": entry_s60}
            if dec["layer"] == "BOTH":
                both += 1
            elif dec["layer"] == "A24":
                a24_only += 1
            elif dec["layer"] == "EXTRA":
                extra_only += 1
        else:
            kept_recs.append(r)

    tradeable_syms = (
        sorted({str(s) for s in cut["tradeable_symbols"]})
        if "tradeable_symbols" in cut
        else sorted({str(r["symbol"]) for r in recs})
    )
    win_bounds = cut.get("active_window_bounds")
    if win_bounds is None and "start_ns" in cut and "seal_ts" in cut:
        win_bounds = [(int(cut["start_ns"]), int(cut["seal_ts"]))]

    blocked_sym_mins = total_sym_mins = 0
    for sym in tradeable_syms:
        plist = series.get(sym, ())
        sym_flags = precomp.get(sym)
        if not plist or sym_flags is None:
            continue
        a24_arr, ext_arr = sym_flags["a24"], sym_flags["extra"]
        for i, p in enumerate(plist):
            if not _pulse_in_bounds(int(p["ts_ns"]), win_bounds):
                continue
            total_sym_mins += 1
            if a24_arr[i] == 1 or ext_arr[i] == 1:
                blocked_sym_mins += 1

    pct_time_blocked = (100.0 * float(blocked_sym_mins) / float(total_sym_mins)) if total_sym_mins > 0 else 0.0
    return {
        "arm_name": arm_name,
        "kept_recs": kept_recs,
        "vetoed_by_uid": vetoed_by_uid,
        "layer_counts": {
            "a24_only": a24_only,
            "extra_only": extra_only,
            "both": both,
            "total_vetoed": a24_only + extra_only + both,
            "total_entries": len(recs),
        },
        "time_blocked": {
            "blocked_sym_mins": blocked_sym_mins,
            "total_sym_mins": total_sym_mins,
            "pct_time_blocked": pct_time_blocked,
        },
        "lookahead_violations": lookahead_violations,
    }
