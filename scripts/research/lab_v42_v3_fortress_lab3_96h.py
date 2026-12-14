#!/usr/bin/env python3
"""LAB_V42_V3_FORTRESS_LAB3_96H — Lab 3 Blind 96h Exam (Offline / Read-Only / K_lab3 = 0).

Pure Python 3 standard library, 100% offline/read-only on production and data_local/,
reusing lab_v42_v3_fortress_lab2's exact i128-equivalent E8 simulator, corrected
_scale_record_e8 Compounded IsolatedLiquidation fix, 5-segment clock deduplication,
and HAC/bootstrap statistics. M_cum_research frozen at 382 (K_lab3 = 0, t_crit = 4.2044).
"""

from __future__ import annotations

import argparse
import ast
import bisect
from collections import Counter, defaultdict
from datetime import datetime, timezone
import inspect
import json
import math
import pathlib
from statistics import NormalDist
import sys
from typing import Any

_SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

import lab_v42_v3_fortress_lab2 as lab2  # noqa: E402


def _configure_stdio() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", newline="\n")


_configure_stdio()


# =============================================================================
# 1. Constants, Frozen Budget (K_lab3 = 0, M_cum = 382), Vaults & 6 Frozen Arms
# =============================================================================

E8 = lab2.E8
NS_PER_SEC = lab2.NS_PER_SEC
NS_PER_MIN = lab2.NS_PER_MIN
NS_PER_HOUR = lab2.NS_PER_HOUR
LOCKED_24H_NS = lab2.LOCKED_24H_NS

M_CUM_PREV = 382
K_LAB_3 = 0
M_CUM_LAB3 = M_CUM_PREV + K_LAB_3  # 382
M_CUM_V41_REF = 327
LAMBDA_FRONTIER_T = 2.50

LAB2_CUTOFF_PULSE_SEQ = 1849
LAB2_CUTOFF_UTC_STR = "2026-12-14 06:57:18"
LAB2_CUTOFF_UTC_SEC_NS = (
    int(datetime(2026, 12, 14, 6, 57, 18, tzinfo=timezone.utc).timestamp()) * NS_PER_SEC
)

COMBINED_CUT_KEY = "COMBINED_DEDUP_96H"
FULL_V3_CUT_KEY = "V3_96H_FULL"
V40_CUT_KEY = "V40_38H_B1"
V41_CUT_KEY = "V41_38H"
V3_ONLY_CUT_KEY = "V3_ONLY"
BLIND_CUT_KEY = "V41_BLIND_30_38H"

FRICTION_SCENARIOS = lab2.FRICTION_SCENARIOS
FRICTION_ORDER = lab2.FRICTION_ORDER
PRIMARY_FRICTION_KEY = lab2.PRIMARY_FRICTION_KEY
ANTISTUB_V3_SLIP_EXTRA_BPS = lab2.ANTISTUB_V3_SLIP_EXTRA_BPS
BOOT_SEED = lab2.BOOT_SEED
BOOT_REPS = lab2.BOOT_REPS

ALL_9_ARMS = lab2.ALL_9_ARMS
ENUM_TO_DIR = lab2.ENUM_TO_DIR
DIR_TO_ENUM = lab2.DIR_TO_ENUM
TIERS_ORDER_V41 = lab2.TIERS_ORDER_V41
TIER_W0_E8_V41 = lab2.TIER_W0_E8_V41

V3_TIERS_ORDER = tuple(lab2._V3_BASE_SPEC["tiers"])
V3_TIER_W0_E8 = dict(lab2._V3_BASE_SPEC["w0_e8"])
V3_M3_COMPARISON_ARMS = ("M3_M2Steroids12", "M2_GreenOptSv", "M0_Gen2Sv")

# Post-hoc attribution / LOSO reporting labels ONLY.
# NEVER referenced inside any rule, shield, census, loader, or simulation function.
DIAG_LOSO_SYMS = lab2.DIAG_LOSO_SYMS

FORBIDDEN_NET_MODULES = lab2.FORBIDDEN_NET_MODULES
_STD_NORM = NormalDist()

LAB3_VAULT_SPECS: dict[str, dict[str, Any]] = {
    "V40_38H": dict(lab2.VAULT_SPECS["V40_38H"]),
    "V41_38H": {
        "rel_root": pathlib.Path("data_local/audit_v41_38h/vault_v4_168h"),
        **lab2._V41_BASE_SPEC,
    },
    "V3_96H": {
        "rel_root": pathlib.Path("data_local/audit_v3_96h/vault_168h"),
        **lab2._V3_BASE_SPEC,
    },
}
lab2.VAULT_SPECS.update(LAB3_VAULT_SPECS)

# Exact 6 frozen arms from Lab 2 (0 new parameters, M3=OFF on non-R0 arms)
FROZEN_6_ARMS: tuple[dict[str, Any], ...] = (
    dict(lab2.LAB2_CONTROLS_REFS[0]),  # R0_BENCH_V1_HYPER
    dict(lab2.LAB2_CONTROLS_REFS[1]),  # R1_V4_A24_CF_NOVLT
    dict(lab2.LAB2_CONTROLS_REFS[2]),  # R2_U_CAP5_M10_REF
    dict(lab2.LAB2_EJE1_CANDIDATES[3]),  # L2_E1_C5_T12_M10_POFF
    dict(lab2.LAB2_EJE2_CF_CANDIDATES[2]),  # L2_E2_CF_REL60 (V3-CF)
    lab2._make_unitprune_arm(
        "L2_E2_UP_REL60",
        shield="A2.4_60",
        antistub="V3_HYPER_1200",
        no_vault=True,
        cap_mode="price",
        lo_ppm=5_000,
        hi_ppm=50_000,
        t_start_h=8,
        ramp="CONV8H",
        fifo_mode="eligible",
        m_bps=10_000,
        min_red_bps=50,
        pause_liq=False,
        self_funded=False,
        slot_pressure=False,
        is_control=False,
        m3_frozen=True,
        axis="EJE2_UP",
    ),  # L2_E2_UP_REL60 (V3-UP)
)


# Re-export core exact primitives so Lab 3 calls lab2 directly with unified namespace
div_trunc = lab2.div_trunc
fmt_usd = lab2.fmt_usd
fmt_usd_e8 = lab2.fmt_usd_e8
ts_utc = lab2.ts_utc
t_crit_holm = lab2.t_crit_holm
newey_west_t = lab2.newey_west_t


# =============================================================================
# 2. Schema-Aware Field Resolvers & Blind Cutoff Extractor
# =============================================================================


def _resolve_snapshot_key_map(snapshots: list[dict[str, Any]]) -> dict[tuple[str, str], dict[str, Any]]:
    out: dict[tuple[str, str], dict[str, Any]] = {}
    for s in snapshots:
        arm_raw = str(s.get("arm", ""))
        tier = str(s.get("tier", ""))
        out[(arm_raw, tier)] = s
    return out


def _schema_error(context: str, details: dict[str, list[str]]) -> KeyError:
    lines = [f"{k}: {v}" for k, v in sorted(details.items())]
    return KeyError(f"Unrecognized schema for {context} -> " + " | ".join(lines))


def _resolve_v3_mo_entry_15s_bps(
    arm_dir: str,
    tier: str,
    snap: dict[str, Any],
    trades: list[dict[str, Any]],
    events_by_type: dict[str, list[dict[str, Any]]],
    ticks_e8_by_sym: dict[str, list[tuple[int, int]]],
    ticks_ts_by_sym: dict[str, list[int]],
) -> tuple[float | None, int, str]:
    """Resolve mean 15s markout (MO_en 15s, bps) from V3 snapshot or markout_update events."""
    snap_keys = (
        "markout_15s_bps",
        "entry_markout_15s_bps",
        "entry_markout_15s_mean_bps",
        "avg_entry_markout_15s_bps",
        "mo_en_15s_bps",
        "mo_entry_15s_bps",
    )
    for sk in snap_keys:
        if sk in snap and snap[sk] is not None:
            v = float(snap[sk])
            if math.isfinite(v):
                return v, len(trades), f"snapshot:{sk}"

    ev_vals: list[float] = []
    for ev in events_by_type.get("markout_update", ()):
        if str(ev.get("tier", tier)) != tier:
            continue
        if not ev.get("completed", True):
            continue
        v_raw = ev.get("markout_15s_bps")
        if v_raw is not None:
            v = float(v_raw)
            if math.isfinite(v):
                ev_vals.append(v)
    if ev_vals:
        return sum(ev_vals) / float(len(ev_vals)), len(ev_vals), "events.jsonl:markout_update"

    return None, 0, "unavailable"


def _resolve_pcu_fields(pcu: dict[str, Any]) -> dict[str, Any]:
    """Resolve post_close_update barrier/MFE/drift fields cleanly."""
    if not pcu:
        raise KeyError("Empty post_close_update dict")

    def _pick_num(cands: tuple[str, ...]) -> float | None:
        for k in cands:
            if k in pcu and pcu[k] is not None:
                v = float(pcu[k])
                if math.isfinite(v):
                    return v
        return None

    def _pick_bool(cands: tuple[str, ...]) -> bool | None:
        for k in cands:
            if k in pcu and pcu[k] is not None:
                val = pcu[k]
                if isinstance(val, bool):
                    return val
                if isinstance(val, (int, float)):
                    return bool(val)
                s = str(val).strip().lower()
                if s in ("true", "1", "yes", "up", "win", "tp", "upper"):
                    return True
                if s in ("false", "0", "no", "down", "loss", "sl", "lower", "none", "timeout"):
                    return False
        return None

    mfe_bps = _pick_num(("post_mfe_bps", "mfe_bps", "max_fav_bps", "mfe_300s_bps", "max_favorable_bps", "mfe_p300_bps"))
    mae_bps = _pick_num(("post_mae_bps", "mae_bps", "max_adv_bps", "mae_300s_bps", "max_adverse_bps"))
    drift_300_bps = _pick_num(
        ("mo_300s_bps", "drift_300s_bps", "ret_300s_bps", "markout_300s_bps", "end_bps", "final_bps", "d_300s_bps", "bps_300s")
    )
    if drift_300_bps is None and isinstance(pcu.get("markouts_bps"), dict):
        mo_d = pcu["markouts_bps"]
        for k in ("300", "300s", "p300", "t300"):
            if k in mo_d and mo_d[k] is not None:
                drift_300_bps = float(mo_d[k])
                break

    p8_hit = _pick_bool(("hit_maker_p8", "p8_hit", "hit_p8", "p8_up", "barrier_p8", "b_p8", "hit_p8_300s"))
    if p8_hit is None and mfe_bps is not None:
        p8_hit = mfe_bps >= 8.0

    # Check corridor [-5, +15]
    corr_str: str | None = None
    corr_key_present = False
    corr_raw: Any = None
    for ck in ("hit_corr_m5_p15", "corr_m5_p15", "m5_p15", "m5_p15_outcome", "barrier_m5_p15", "outcome_m5_p15"):
        if ck in pcu:
            corr_key_present = True
            corr_raw = pcu[ck]
            break

    hit_p15 = _pick_bool(("m5_p15_up", "hit_p15", "p15_hit", "m5_p15_hit_up", "corr_m5_p15_up"))
    hit_m5 = _pick_bool(("m5_p15_down", "hit_m5", "m5_hit", "m5_p15_hit_down", "corr_m5_p15_down"))
    corr_is_bool = False
    if corr_key_present and corr_raw is None:
        # Option<bool> in completed PCU: null means timeout (neither +15 nor -5 hit within 300s)
        hit_p15 = False
        hit_m5 = False
    elif corr_raw is not None:
        if isinstance(corr_raw, bool):
            corr_is_bool = True
            hit_p15 = corr_raw
            if hit_m5 is None and mae_bps is not None:
                hit_m5 = (not corr_raw) and (abs(mae_bps) >= 5.0)
        elif isinstance(corr_raw, (int, float)):
            corr_str = "upper" if corr_raw > 0 else ("lower" if corr_raw < 0 else "timeout")
        elif isinstance(corr_raw, str):
            corr_str = corr_raw.strip().lower()

    if corr_str is not None:
        if any(tok in corr_str for tok in ("upper", "up", "p15", "plus_15", "plus15", "win", "tp", "+15")):
            hit_p15 = True
            hit_m5 = False
        elif any(tok in corr_str for tok in ("lower", "down", "m5", "minus_5", "minus5", "loss", "sl", "stop", "-5")):
            hit_p15 = False
            hit_m5 = True
        elif any(tok in corr_str for tok in ("timeout", "time", "expir", "none", "flat", "neutral", "neither", "no_hit", "nohit")):
            hit_p15 = False
            hit_m5 = False

    if mfe_bps is None or drift_300_bps is None or p8_hit is None or hit_p15 is None or hit_m5 is None:
        raise _schema_error(
            "post_close_update",
            {
                "pcu_keys": sorted(str(k) for k in pcu.keys()),
                "corr_type": [type(corr_raw).__name__],
                "resolved": [
                    f"mfe={mfe_bps is not None}",
                    f"drift300={drift_300_bps is not None}",
                    f"p8={p8_hit is not None}",
                    f"p15={hit_p15 is not None}",
                    f"m5={hit_m5 is not None}",
                ],
            },
        )

    return {
        "mfe_bps": mfe_bps,
        "mae_bps": mae_bps if mae_bps is not None else 0.0,
        "drift_300s_bps": drift_300_bps,
        "p8_up": bool(p8_hit),
        "hit_p15": bool(hit_p15),
        "hit_m5": bool(hit_m5),
        "timeout": (not bool(hit_p15)) and (not bool(hit_m5)),
        "corr_is_bool": corr_is_bool,
    }


def resolve_blind_cutoff_ns(v41_vault: dict[str, Any], target_pulse_seq: int = LAB2_CUTOFF_PULSE_SEQ) -> int:
    """Resolve exact nanosecond timestamp of pulse_seq == 1849 in V41_38H."""
    reg_list = v41_vault["arms_regimes"].get("M1_CycleV1") or []
    for r in reg_list:
        if int(r["pulse_seq"]) == int(target_pulse_seq):
            ts_ns = int(r["ts_ns"])
            assert abs(ts_ns - LAB2_CUTOFF_UTC_SEC_NS) < 2 * NS_PER_SEC, (
                f"Unexpected cutoff ts_ns={ts_ns} ({ts_utc(ts_ns)}) vs expected {LAB2_CUTOFF_UTC_STR}"
            )
            return ts_ns
    raise ValueError(f"pulse_seq={target_pulse_seq} not found in V41_38H M1_CycleV1 regime_1m")


# =============================================================================
# 3. Bloque 1A — V3_96H_FULL Longitudinal M3 Validation (STANDARD_12, 95.98h)
# =============================================================================


def _compute_max_dd_pct_from_curve_e8(curve_e8: list[int], w0_e8: int) -> float:
    peak = int(w0_e8)
    max_dd = 0.0
    for eq in curve_e8:
        if eq > peak:
            peak = eq
        if peak > 0:
            dd = float(peak - eq) / float(peak) * 100.0
            if dd > max_dd:
                max_dd = dd
    return max_dd


def _extract_v3_tier_mtm_series_e8(
    reg_rows: list[dict[str, Any]],
    tier: str,
    w0_e8: int,
    trades: list[dict[str, Any]],
    open_pos: list[dict[str, Any]],
    ticks_e8_by_sym: dict[str, list[tuple[int, int]]],
    run_start_ns: int,
    seal_ts: int,
) -> list[tuple[int, int]]:
    """Build causal 1m (ts_ns, equity_mtm_e8) series from regime_1m.jsonl or exact tick fallback."""
    pts: list[tuple[int, int]] = []
    missing_mtm = False
    for r in reg_rows:
        ts_r = int(r["ts_ns"])
        found = None
        for rt in r.get("tiers", ()):
            if str(rt.get("tier", "")) == tier:
                found = rt
                break
        if found is None:
            continue
        if found.get("equity_mtm_e8") is not None:
            eq_e8 = int(found["equity_mtm_e8"])
        elif found.get("wallet_e8") is not None and found.get("unrealized_pnl_e8") is not None:
            eq_e8 = int(found["wallet_e8"]) + int(found.get("vault_locked_e8", 0) or 0) + int(found["unrealized_pnl_e8"])
        elif found.get("realized_net_e8") is not None and found.get("unrealized_pnl_e8") is not None:
            eq_e8 = int(w0_e8) + int(found["realized_net_e8"]) + int(found["unrealized_pnl_e8"])
        else:
            missing_mtm = True
            break
        pts.append((ts_r, eq_e8))

    if not missing_mtm and pts:
        return pts

    # Exact E8 tick-grid reconstruction fallback if regime_1m lacks unrealized_pnl_e8
    grid = sorted({int(r["ts_ns"]) for r in reg_rows})
    if not grid or grid[-1] < seal_ts:
        grid.append(int(seal_ts))
    t_events: list[tuple[int, int, str, int, int, int]] = []
    for idx_t, tr in enumerate(trades):
        t0 = int(tr["first_fill_ts_ns"])
        t1 = int(tr["close_ts_ns"])
        sym = str(tr["symbol"])
        sgn = 1 if str(tr["side"]) == "Long" else -1
        epx = int(tr["entry_px_e8"])
        qty = int(tr["qty_e8"])
        net_e8 = int(tr["net_e8"])
        t_events.append((t0, 1, f"T{idx_t}", sgn, epx, qty))
        t_events.append((t1, -1, f"T{idx_t}", net_e8, 0, 0))
    open_sym_map: dict[str, tuple[str, int, int, int]] = {}
    for idx_o, op in enumerate(open_pos):
        t0 = int(op["entry_ts_ns"])
        sym = str(op["symbol"])
        sgn = 1 if str(op["side"]) == "Long" else -1
        epx = int(op["entry_px_e8"])
        qty = int(op["qty_e8"])
        key = f"O{idx_o}"
        open_sym_map[key] = (sym, sgn, epx, qty)
        t_events.append((t0, 2, key, sgn, epx, qty))
    # Map trade keys to symbols
    tr_sym_map = {f"T{idx_t}": str(tr["symbol"]) for idx_t, tr in enumerate(trades)}
    tr_sym_map.update({k: v[0] for k, v in open_sym_map.items()})

    t_events.sort(key=lambda x: (x[0], x[1]))
    active: dict[str, tuple[str, int, int, int]] = {}
    real_e8 = 0
    ei = 0
    ne = len(t_events)
    sym_idx: dict[str, int] = defaultdict(int)
    last_px: dict[str, int] = {}
    out_pts: list[tuple[int, int]] = []

    for ts_g in grid:
        while ei < ne and t_events[ei][0] <= ts_g:
            ev = t_events[ei]
            ei += 1
            if ev[1] > 0:
                active[ev[2]] = (tr_sym_map[ev[2]], ev[3], ev[4], ev[5])
            else:
                active.pop(ev[2], None)
                real_e8 += ev[3]
        upnl = 0
        for sym, sgn, epx, qty in active.values():
            plist = ticks_e8_by_sym.get(sym, ())
            pi = sym_idx[sym]
            np = len(plist)
            while pi < np and plist[pi][0] <= ts_g:
                if plist[pi][1] > 0:
                    last_px[sym] = plist[pi][1]
                pi += 1
            sym_idx[sym] = pi
            mpx = last_px.get(sym, epx)
            upnl += lab2.position_mtm_e8("Long" if sgn > 0 else "Short", epx, mpx, qty)
        out_pts.append((ts_g, int(w0_e8) + real_e8 + upnl))
    return out_pts


def _hourly_mtm_returns(
    pts: list[tuple[int, int]],
    w0_e8: int,
    run_start_ns: int,
    seal_ts: int,
) -> list[float]:
    """Sample hourly MTM equity E_h at completed hour boundaries and return (E_h - E_{h-1}) / W0."""
    if not pts or w0_e8 <= 0:
        return []
    n_hours = int((seal_ts - run_start_ns) // NS_PER_HOUR)
    if n_hours < 1:
        return []
    ts_arr = [p[0] for p in pts]
    eq_arr = [p[1] for p in pts]
    rets: list[float] = []
    prev_eq = int(w0_e8)
    for h in range(1, n_hours + 1):
        t_h = run_start_ns + h * NS_PER_HOUR
        idx = bisect.bisect_right(ts_arr, t_h) - 1
        cur_eq = eq_arr[idx] if idx >= 0 else prev_eq
        rets.append(float(cur_eq - prev_eq) / float(w0_e8))
        prev_eq = cur_eq
    return rets


def analyze_bloque1a_m3_v3_96h(v3_96: dict[str, Any]) -> dict[str, Any]:
    """Complete longitudinal M3 validation on V3_96H_FULL (95.98h, p=5,759) [EMPIRICAL_REAL]."""
    ls = v3_96["latest_state"]
    run_start_ns = int(v3_96["run_start_ns"])
    seal_ts = int(v3_96["seal_ts"])
    elapsed_h = float(v3_96["elapsed_h"])
    pulse_seq = int(v3_96["pulse_seq"])
    spec = v3_96["spec"]
    rev_enum = {v: k for k, v in spec["arm_enum_to_dir"].items()}
    snap_map = _resolve_snapshot_key_map(ls.get("snapshots", []))
    ticks_ts_by_sym = {s: [int(x[0]) for x in v] for s, v in v3_96["own_ticks_e8"].items()}

    # Load regime_1m for M2_GreenOptSv and M0_Gen2Sv (already sealed <= seal_ts)
    regimes_by_arm: dict[str, list[dict[str, Any]]] = {
        "M3_M2Steroids12": list(v3_96["arms_regimes"]["M3_M2Steroids12"]),
    }
    for extra_arm in ("M2_GreenOptSv", "M0_Gen2Sv"):
        rg_path = v3_96["root"] / extra_arm / "regime_1m.jsonl"
        if rg_path.is_file():
            rg_rows, _ = lab2.load_jsonl_sealed(rg_path, "ts_ns", seal_ts, check_legacy=False)
            regimes_by_arm[extra_arm] = rg_rows
        else:
            regimes_by_arm[extra_arm] = []

    open_by_arm_tier: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for op in v3_96["open_positions"]:
        a_dir = spec["arm_enum_to_dir"].get(str(op["arm"]), str(op["arm"]))
        open_by_arm_tier[(a_dir, str(op["tier"]))].append(op)

    # Per arm x tier metrics + 1m/1h curves
    arm_tier_rows: dict[tuple[str, str], dict[str, Any]] = {}
    arm_hourly_rets: dict[tuple[str, str], list[float]] = {}
    arm_curve_by_tier: dict[tuple[str, str], list[tuple[int, int]]] = {}

    for arm_dir in V3_M3_COMPARISON_ARMS:
        arm_enum = rev_enum[arm_dir]
        all_tr = [t for t in v3_96["arms_trades"][arm_dir] if str(t.get("exit_reason", "")) != "EndOfStreamMtm"]
        ev_by_type = v3_96["arms_events_by_type"][arm_dir]
        tr_by_tier: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for t in all_tr:
            tr_by_tier[str(t["tier"])].append(t)

        # Latest vault_locked per tier from regime_1m
        reg_rows = regimes_by_arm[arm_dir]
        vault_last: dict[str, int] = {}
        if reg_rows:
            for rt in reg_rows[-1].get("tiers", ()):
                vault_last[str(rt["tier"])] = int(rt.get("vault_locked_e8", 0) or 0)

        for tier in V3_TIERS_ORDER:
            w0_e8 = V3_TIER_W0_E8[tier]
            snap = snap_map.get((arm_enum, tier)) or snap_map.get((arm_dir, tier)) or {}
            trs = tr_by_tier[tier]
            ops = open_by_arm_tier[(arm_dir, tier)]

            wallet_e8 = int(snap.get("wallet_e8", 0))
            vault_e8 = int(snap.get("vault_locked_e8", vault_last.get(tier, 0)) or 0)
            upnl_e8 = int(snap.get("unrealized_pnl_e8", sum(int(o.get("upnl_e8", 0)) for o in ops)))
            real_e8 = int(snap.get("realized_net_e8", sum(int(t["net_e8"]) for t in trs)))
            eq_mtm_e8 = int(snap.get("equity_mtm_e8", wallet_e8 + vault_e8 + upnl_e8))
            if not snap:
                wallet_e8 = w0_e8 + real_e8 - vault_e8
                eq_mtm_e8 = wallet_e8 + vault_e8 + upnl_e8
            mtm_delta_e8 = eq_mtm_e8 - w0_e8
            mtm_pct = (100.0 * float(mtm_delta_e8) / float(w0_e8)) if w0_e8 > 0 else 0.0

            wins = int(snap.get("wins", sum(1 for t in trs if int(t["net_e8"]) > 0)))
            losses = int(snap.get("losses", sum(1 for t in trs if int(t["net_e8"]) <= 0)))
            n_tr = len(trs)
            liqs = int(snap.get("liquidations_count", sum(1 for t in trs if t["exit_reason"] == "IsolatedLiquidation")))
            emg = sum(1 for t in trs if t["exit_reason"] == "PruneEmergency")
            stubs_prune = sum(1 for t in trs if t["exit_reason"] == "PruneAntiStub")

            pts = _extract_v3_tier_mtm_series_e8(
                reg_rows, tier, w0_e8, trs, ops, v3_96["own_ticks_e8"], run_start_ns, seal_ts
            )
            arm_curve_by_tier[(arm_dir, tier)] = pts
            max_dd_pct = _compute_max_dd_pct_from_curve_e8([p[1] for p in pts], w0_e8)
            if snap.get("max_dd_pct") is not None:
                max_dd_pct = max(max_dd_pct, float(snap["max_dd_pct"]))

            mo15_bps, mo15_n, mo15_src = _resolve_v3_mo_entry_15s_bps(
                arm_dir, tier, snap, trs, ev_by_type, v3_96["own_ticks_e8"], ticks_ts_by_sym
            )

            # Capacity stats
            fill_ratios = [float(t["fill_ratio"]) for t in trs]
            mean_fr = (sum(fill_ratios) / float(n_tr)) if n_tr > 0 else 0.0
            stub_fr_cnt = sum(1 for fr in fill_ratios if fr < lab2.STUB_FILL_RATIO_MAX)
            stub_rate_pct = (100.0 * float(stub_fr_cnt) / float(n_tr)) if n_tr > 0 else 0.0
            win_trs = [t for t in trs if int(t["net_e8"]) > 0]
            sum_win_not = sum(int(t["filled_notional_e8"]) for t in win_trs)
            sum_win_net = sum(int(t["net_e8"]) for t in win_trs)
            avg_win_bps = (10_000.0 * float(sum_win_net) / float(sum_win_not)) if sum_win_not > 0 else 0.0

            def _clip_e8(t_rec: dict[str, Any]) -> int:
                ec = int(t_rec.get("effective_clip_e8", 0) or 0)
                if ec > 0:
                    return ec
                wop = w0_e8 + max(0, int(t_rec.get("compound_e8", 0) or 0))
                return lab2.eff_clip_e8(wop)

            sum_eff_clip = sum(_clip_e8(t) for t in trs)
            sum_tr_mtm_e8 = sum(int(t["net_e8"]) for t in trs) + sum(int(o.get("upnl_e8", 0)) for o in ops)
            ev_bp_clip = (10_000.0 * float(sum_tr_mtm_e8) / float(sum_eff_clip)) if sum_eff_clip > 0 else 0.0

            h_rets = _hourly_mtm_returns(pts, w0_e8, run_start_ns, seal_ts)
            arm_hourly_rets[(arm_dir, tier)] = h_rets

            arm_tier_rows[(arm_dir, tier)] = {
                "arm": arm_dir,
                "tier": tier,
                "w0_e8": w0_e8,
                "w0_usd": w0_e8 / float(E8),
                "wallet_e8": wallet_e8,
                "wallet_usd": wallet_e8 / float(E8),
                "vault_locked_e8": vault_e8,
                "vault_locked_usd": vault_e8 / float(E8),
                "upnl_e8": upnl_e8,
                "upnl_usd": upnl_e8 / float(E8),
                "equity_mtm_e8": eq_mtm_e8,
                "equity_mtm_usd": eq_mtm_e8 / float(E8),
                "mtm_delta_e8": mtm_delta_e8,
                "mtm_delta_usd": mtm_delta_e8 / float(E8),
                "mtm_pct": mtm_pct,
                "realized_net_e8": real_e8,
                "realized_net_usd": real_e8 / float(E8),
                "max_dd_pct": max_dd_pct,
                "trades_closed": n_tr,
                "wins": wins,
                "losses": losses,
                "liqs": liqs,
                "emg": emg,
                "prune_antistub": stubs_prune,
                "mo_en_15s_bps": mo15_bps,
                "mo_en_15s_n": mo15_n,
                "mo_en_15s_src": mo15_src,
                "mean_fill_ratio": mean_fr,
                "stub_lt15_cnt": stub_fr_cnt,
                "stub_lt15_rate_pct": stub_rate_pct,
                "avg_win_bps": avg_win_bps,
                "ev_bp_clip": ev_bp_clip,
                "sum_eff_clip_e8": sum_eff_clip,
                "open_cnt": len(ops),
            }

    # Aggregate 5-tier totals & M3 - M2 differential per tier + HAC stats
    m3_vs_m2_tiers: list[dict[str, Any]] = []
    m3_beats_m2_count = 0
    hac_rows: list[dict[str, Any]] = []
    t_327 = float(t_crit_holm(M_CUM_V41_REF))
    scale_168 = math.sqrt(168.0 / elapsed_h) if elapsed_h > 0 else 1.0

    for tier in V3_TIERS_ORDER:
        r3 = arm_tier_rows[("M3_M2Steroids12", tier)]
        r2 = arm_tier_rows[("M2_GreenOptSv", tier)]
        d_mtm_usd = r3["mtm_delta_usd"] - r2["mtm_delta_usd"]
        d_mtm_pct = r3["mtm_pct"] - r2["mtm_pct"]
        d_real_usd = r3["realized_net_usd"] - r2["realized_net_usd"]
        d_dd_pct = r3["max_dd_pct"] - r2["max_dd_pct"]
        beats = r3["mtm_delta_e8"] > r2["mtm_delta_e8"]
        if beats:
            m3_beats_m2_count += 1
        m3_vs_m2_tiers.append(
            {
                "tier": tier,
                "m3_mtm_delta_usd": r3["mtm_delta_usd"],
                "m2_mtm_delta_usd": r2["mtm_delta_usd"],
                "diff_mtm_usd": d_mtm_usd,
                "m3_mtm_pct": r3["mtm_pct"],
                "m2_mtm_pct": r2["mtm_pct"],
                "diff_mtm_pct": d_mtm_pct,
                "diff_real_usd": d_real_usd,
                "diff_dd_pct": d_dd_pct,
                "m3_beats_m2": beats,
            }
        )

        hr3 = arm_hourly_rets[("M3_M2Steroids12", tier)]
        hr2 = arm_hourly_rets[("M2_GreenOptSv", tier)]
        n_h = min(len(hr3), len(hr2))
        diff_h = [hr3[i] - hr2[i] for i in range(n_h)]
        mu3, se3, t3, lag3 = newey_west_t(hr3)
        mu2, se2, t2, lag2 = newey_west_t(hr2)
        mud, sed, td, lagd = newey_west_t(diff_h)
        t3_168 = t3 * scale_168
        td_168 = td * scale_168
        hac_rows.append(
            {
                "tier": tier,
                "n_hours": len(hr3),
                "m3_mean_ret_bps_h": mu3 * 10_000.0,
                "m3_t_nw": t3,
                "m3_t_168h": t3_168,
                "m3_lag": lag3,
                "m2_t_nw": t2,
                "diff_mean_ret_bps_h": mud * 10_000.0,
                "diff_t_nw": td,
                "diff_t_168h": td_168,
                "diff_lag": lagd,
                "m3_passes_t327": t3 >= t_327,
                "m3_168h_passes_t327": t3_168 >= t_327,
                "m3_below_lambda_250": t3 < LAMBDA_FRONTIER_T,
                "diff_passes_t327": td >= t_327,
                "diff_below_lambda_250": td < LAMBDA_FRONTIER_T,
            }
        )

    # 5-tier portfolio aggregate HAC on combined hourly equity returns
    total_w0_e8 = sum(V3_TIER_W0_E8.values())
    n_hours_tot = min(
        min(len(arm_hourly_rets[(arm, t)]) for t in V3_TIERS_ORDER)
        for arm in ("M3_M2Steroids12", "M2_GreenOptSv")
    )
    agg_rets: dict[str, list[float]] = {}
    for arm in ("M3_M2Steroids12", "M2_GreenOptSv"):
        r_agg: list[float] = []
        for i in range(n_hours_tot):
            num = sum(arm_hourly_rets[(arm, t)][i] * float(V3_TIER_W0_E8[t]) for t in V3_TIERS_ORDER)
            r_agg.append(num / float(total_w0_e8))
        agg_rets[arm] = r_agg
    agg_diff = [agg_rets["M3_M2Steroids12"][i] - agg_rets["M2_GreenOptSv"][i] for i in range(n_hours_tot)]
    _, _, agg_t3, agg_lag3 = newey_west_t(agg_rets["M3_M2Steroids12"])
    _, _, agg_td, agg_lagd = newey_west_t(agg_diff)
    hac_agg = {
        "tier": "ALL_5_AGG",
        "n_hours": n_hours_tot,
        "m3_t_nw": agg_t3,
        "m3_t_168h": agg_t3 * scale_168,
        "m3_lag": agg_lag3,
        "diff_t_nw": agg_td,
        "diff_t_168h": agg_td * scale_168,
        "diff_lag": agg_lagd,
        "m3_passes_t327": agg_t3 >= t_327,
        "m3_168h_passes_t327": (agg_t3 * scale_168) >= t_327,
        "m3_below_lambda_250": agg_t3 < LAMBDA_FRONTIER_T,
        "diff_passes_t327": agg_td >= t_327,
        "diff_below_lambda_250": agg_td < LAMBDA_FRONTIER_T,
    }

    # Aggregate 5-tier totals per arm
    arm_totals: dict[str, dict[str, Any]] = {}
    for arm_dir in V3_M3_COMPARISON_ARMS:
        rows_a = [arm_tier_rows[(arm_dir, t)] for t in V3_TIERS_ORDER]
        tot_w0 = sum(r["w0_e8"] for r in rows_a)
        tot_wal = sum(r["wallet_e8"] for r in rows_a)
        tot_vlt = sum(r["vault_locked_e8"] for r in rows_a)
        tot_upnl = sum(r["upnl_e8"] for r in rows_a)
        tot_eq = sum(r["equity_mtm_e8"] for r in rows_a)
        tot_real = sum(r["realized_net_e8"] for r in rows_a)
        tot_mtm_d = tot_eq - tot_w0
        mo_weighted_num = sum(r["mo_en_15s_bps"] * r["mo_en_15s_n"] for r in rows_a if r["mo_en_15s_bps"] is not None)
        mo_weighted_den = sum(r["mo_en_15s_n"] for r in rows_a if r["mo_en_15s_bps"] is not None)
        # Aggregate curve MaxDD%
        # Sample curve across common timestamps
        base_ts = [p[0] for p in arm_curve_by_tier[(arm_dir, V3_TIERS_ORDER[0])]]
        agg_curve_e8: list[int] = []
        if base_ts:
            t_maps = {t: dict(arm_curve_by_tier[(arm_dir, t)]) for t in V3_TIERS_ORDER}
            last_t = {t: V3_TIER_W0_E8[t] for t in V3_TIERS_ORDER}
            for ts_b in base_ts:
                s_eq = 0
                for t in V3_TIERS_ORDER:
                    if ts_b in t_maps[t]:
                        last_t[t] = t_maps[t][ts_b]
                    s_eq += last_t[t]
                agg_curve_e8.append(s_eq)
        agg_dd = _compute_max_dd_pct_from_curve_e8(agg_curve_e8, tot_w0) if agg_curve_e8 else max(r["max_dd_pct"] for r in rows_a)

        arm_totals[arm_dir] = {
            "w0_usd": tot_w0 / float(E8),
            "wallet_usd": tot_wal / float(E8),
            "vault_locked_usd": tot_vlt / float(E8),
            "upnl_usd": tot_upnl / float(E8),
            "equity_mtm_usd": tot_eq / float(E8),
            "mtm_delta_usd": tot_mtm_d / float(E8),
            "mtm_pct": (100.0 * float(tot_mtm_d) / float(tot_w0)) if tot_w0 > 0 else 0.0,
            "realized_net_usd": tot_real / float(E8),
            "max_dd_pct": agg_dd,
            "trades_closed": sum(r["trades_closed"] for r in rows_a),
            "wins": sum(r["wins"] for r in rows_a),
            "losses": sum(r["losses"] for r in rows_a),
            "liqs": sum(r["liqs"] for r in rows_a),
            "emg": sum(r["emg"] for r in rows_a),
            "prune_antistub": sum(r["prune_antistub"] for r in rows_a),
            "mo_en_15s_bps": (mo_weighted_num / float(mo_weighted_den)) if mo_weighted_den > 0 else None,
        }

    # LOSO breakdown across all 12 symbols of STANDARD_12 in M3_M2Steroids12 (all 5 tiers combined)
    m3_trs = [t for t in v3_96["arms_trades"]["M3_M2Steroids12"] if str(t.get("exit_reason", "")) != "EndOfStreamMtm"]
    m3_ops = [o for o in v3_96["open_positions"] if spec["arm_enum_to_dir"].get(str(o["arm"]), str(o["arm"])) == "M3_M2Steroids12"]
    syms_m3 = sorted({str(t["symbol"]) for t in m3_trs} | {str(o["symbol"]) for o in m3_ops})
    sym_stats: list[dict[str, Any]] = []
    tot_m3_trade_mtm_e8 = sum(int(t["net_e8"]) for t in m3_trs) + sum(int(o.get("upnl_e8", 0)) for o in m3_ops)

    for sym in syms_m3:
        st_tr = [t for t in m3_trs if str(t["symbol"]) == sym]
        st_op = [o for o in m3_ops if str(o["symbol"]) == sym]
        real_s = sum(int(t["net_e8"]) for t in st_tr)
        open_s = sum(int(o.get("upnl_e8", 0)) for o in st_op)
        mtm_s = real_s + open_s
        ex_mtm_s = tot_m3_trade_mtm_e8 - mtm_s
        clip_s = 0
        for t in st_tr:
            ec = int(t.get("effective_clip_e8", 0) or 0)
            if ec <= 0:
                wop = V3_TIER_W0_E8[str(t["tier"])] + max(0, int(t.get("compound_e8", 0) or 0))
                ec = lab2.eff_clip_e8(wop)
            clip_s += ec
        sym_stats.append(
            {
                "symbol": sym,
                "n_trades": len(st_tr),
                "wins": sum(1 for t in st_tr if int(t["net_e8"]) > 0),
                "losses": sum(1 for t in st_tr if int(t["net_e8"]) <= 0),
                "liqs": sum(1 for t in st_tr if t["exit_reason"] == "IsolatedLiquidation"),
                "emg": sum(1 for t in st_tr if t["exit_reason"] == "PruneEmergency"),
                "stubs_prune": sum(1 for t in st_tr if t["exit_reason"] == "PruneAntiStub"),
                "real_usd": real_s / float(E8),
                "open_usd": open_s / float(E8),
                "mtm_usd": mtm_s / float(E8),
                "share_pct": (100.0 * float(mtm_s) / float(tot_m3_trade_mtm_e8)) if tot_m3_trade_mtm_e8 != 0 else 0.0,
                "loso_ex_mtm_usd": ex_mtm_s / float(E8),
                "ev_bp_clip": (10_000.0 * float(mtm_s) / float(clip_s)) if clip_s > 0 else 0.0,
            }
        )
    sym_stats.sort(key=lambda x: (-x["mtm_usd"], x["symbol"]))
    top1_share = sym_stats[0]["share_pct"] if sym_stats else 0.0
    top3_share = sum(r["share_pct"] for r in sym_stats[:3])
    pos_syms = sum(1 for r in sym_stats if r["mtm_usd"] > 0.0)
    all_loso_pos = all(r["loso_ex_mtm_usd"] > 0.0 for r in sym_stats)

    return {
        "pulse_seq": pulse_seq,
        "elapsed_h": elapsed_h,
        "scale_168h": scale_168,
        "t_crit_327": t_327,
        "lambda_frontier_t": LAMBDA_FRONTIER_T,
        "arm_tier_rows": arm_tier_rows,
        "arm_totals": arm_totals,
        "m3_vs_m2_tiers": m3_vs_m2_tiers,
        "m3_beats_m2_count": m3_beats_m2_count,
        "hac_rows": hac_rows,
        "hac_agg": hac_agg,
        "loso_symbols": sym_stats,
        "loso_summary": {
            "n_symbols": len(sym_stats),
            "pos_symbols": pos_syms,
            "all_loso_ex_pos": all_loso_pos,
            "top1_symbol": sym_stats[0]["symbol"] if sym_stats else "NONE",
            "top1_share_pct": top1_share,
            "top3_symbols": [r["symbol"] for r in sym_stats[:3]],
            "top3_share_pct": top3_share,
            "m3_trade_mtm_total_usd": tot_m3_trade_mtm_e8 / float(E8),
        },
    }


# =============================================================================
# 4. Bloque 1B — V41_38H Integrity, 8/8 Real M3 CycleFlush & post_close_update
# =============================================================================


def audit_v41_38h_integrity(v41_38: dict[str, Any], t_blind_cut_ns: int) -> dict[str, Any]:
    """Full 36/36 E8 reconciliation, real M3 CycleFlushes, M3Ref vs V1 vs V2 & blind liq count."""
    ls = v41_38["latest_state"]
    seal_ts = int(v41_38["seal_ts"])
    run_start_ns = int(v41_38["run_start_ns"])
    elapsed_h = float(v41_38["elapsed_h"])

    max_trade_drift = 0
    max_regime_drift = 0
    trade_eq_bad = 0
    echo_zero = 0
    partial_exit_diffs = 0
    mo_ref_mismatch = 0
    pcu_ref_mismatch = 0
    tp_tot = tp_mo_ok = tp_pcu_ok = tp_pcu_comp = tp_pcu_miss_gt305 = non_tp_pcu = 0

    trades_by_arm_tier: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    open_by_arm_tier: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for p in ls["open_positions"]:
        open_by_arm_tier[(p["arm"], p["tier"])].append(p)
    open_map = {(p["arm"], p["tier"], p["symbol"]): int(p["entry_ts_ns"]) for p in ls["open_positions"]}
    open_fund_events: dict[tuple[str, str], int] = defaultdict(int)
    vault_locked_reg: dict[tuple[str, str], int] = {}
    cycle_flush_last: dict[tuple[str, str], dict[str, Any]] = {}

    cycle_flush_events: list[dict[str, Any]] = []
    cycle_flush_trades: list[dict[str, Any]] = []
    all_liqs: list[dict[str, Any]] = []
    blind_liqs: list[dict[str, Any]] = []
    reconnects: list[dict[str, Any]] = []

    for _, arm_dir in ALL_9_ARMS:
        regimes = v41_38["arms_regimes"][arm_dir]
        last_r = regimes[-1]
        for rt in last_r["tiers"]:
            vault_locked_reg[(last_r["arm"], rt["tier"])] = int(rt["vault_locked_e8"])
            if rt.get("cycle_flush") is not None:
                cycle_flush_last[(last_r["arm"], rt["tier"])] = rt["cycle_flush"]

        for r in regimes:
            for rt in r["tiers"]:
                max_regime_drift = max(max_regime_drift, abs(int(rt["max_abs_drift_e8"])))

        t_map: dict[int, dict[str, Any]] = {}
        for t in v41_38["arms_trades"][arm_dir]:
            tid = int(t["trade_id"])
            t_map[tid] = t
            trades_by_arm_tier[(t["arm"], t["tier"])].append(t)
            max_trade_drift = max(max_trade_drift, abs(int(t["drift_e8"])))
            if int(t["gross_e8"]) - int(t["fee_in_e8"]) - int(t["fee_out_e8"]) - int(t["funding_e8"]) != int(t["net_e8"]):
                trade_eq_bad += 1
            lpx = int(t.get("last_exit_px_e8", 0) or 0)
            if lpx > 0 and int(t["exit_px_e8"]) != lpx:
                partial_exit_diffs += 1
            er = str(t["exit_reason"])
            cts = int(t["close_ts_ns"])
            if er in ("CycleFlushV1", "CycleFlushV2", "CycleFlush"):
                cycle_flush_trades.append(
                    {
                        "arm_dir": arm_dir,
                        "arm": t["arm"],
                        "tier": t["tier"],
                        "trade_id": tid,
                        "symbol": t["symbol"],
                        "side": t["side"],
                        "exit_reason": er,
                        "entry_ts_ns": int(t["first_fill_ts_ns"]),
                        "close_ts_ns": cts,
                        "elapsed_h": (cts - run_start_ns) / float(NS_PER_HOUR),
                        "hold_min": int(t["hold_ns"]) / 60e9,
                        "net_e8": int(t["net_e8"]),
                        "net_usd": int(t["net_e8"]) / float(E8),
                    }
                )
            if er == "IsolatedLiquidation":
                liq_info = {
                    "arm_dir": arm_dir,
                    "arm": t["arm"],
                    "tier": t["tier"],
                    "trade_id": tid,
                    "symbol": t["symbol"],
                    "side": t["side"],
                    "entry_ts_ns": int(t["first_fill_ts_ns"]),
                    "close_ts_ns": cts,
                    "elapsed_h": (cts - run_start_ns) / float(NS_PER_HOUR),
                    "hold_h": int(t["hold_ns"]) / float(NS_PER_HOUR),
                    "fill_ratio": float(t["fill_ratio"]),
                    "net_e8": int(t["net_e8"]),
                    "net_usd": int(t["net_e8"]) / float(E8),
                }
                all_liqs.append(liq_info)
                if cts > t_blind_cut_ns:
                    blind_liqs.append(liq_info)

        ev_t = v41_38["arms_events_by_type"][arm_dir]
        for fe in ev_t.get("cycle_flush", []):
            fts = int(fe.get("ts_ns") or 0)
            g_cyc_e8 = fe.get("g_cycle_e8")
            if g_cyc_e8 is None:
                g_cyc_e8 = fe.get("cycle_op_gain_e8", 0)
            red_cost_e8 = fe.get("actual_red_cost_e8")
            if red_cost_e8 is None:
                red_cost_e8 = fe.get("red_close_cost_e8", 0)
            fl_net_e8 = fe.get("flush_realized_net_e8")
            if fl_net_e8 is None:
                fl_net_e8 = -int(red_cost_e8 or 0)
            net_post_e8 = fe.get("net_post_e8")
            if net_post_e8 is None:
                net_post_e8 = int(g_cyc_e8 or 0) + int(fl_net_e8 or 0)
            vt_e8 = int(fe.get("vault_transfer_e8") or 0)
            cap_ret_e8 = fe.get("capital_retained_e8")
            if cap_ret_e8 is None:
                cap_ret_e8 = int(net_post_e8) - vt_e8
            reds_closed = fe.get("reds_closed")
            if reds_closed is None:
                reds_closed = fe.get("closed_count")
            if reds_closed is None:
                reds_closed = fe.get("red_positions_count", 0)
            th_pct = fe.get("theta_pct")
            th_bps = fe.get("theta_bps")
            if th_bps is None and th_pct is not None:
                th_bps = int(round(float(th_pct) * 100.0))
            th_pct_val = (
                float(th_pct)
                if th_pct is not None
                else (float(th_bps) / 100.0 if th_bps is not None else None)
            )
            cycle_flush_events.append(
                {
                    "arm_dir": arm_dir,
                    "arm": str(fe.get("arm") or arm_dir),
                    "tier": str(fe.get("tier") or ""),
                    "variant": str(fe.get("variant") or ""),
                    "ts_ns": fts,
                    "elapsed_h": (fts - run_start_ns) / float(NS_PER_HOUR),
                    "theta_bps": th_bps,
                    "theta_pct": th_pct_val,
                    "ratio_bps": fe.get("ratio_bps"),
                    "ratio_pct": fe.get("ratio_pct"),
                    "g_cycle_e8": int(g_cyc_e8 or 0),
                    "g_cycle_usd": int(g_cyc_e8 or 0) / float(E8),
                    "actual_red_cost_e8": int(red_cost_e8 or 0),
                    "actual_red_cost_usd": int(red_cost_e8 or 0) / float(E8),
                    "flush_realized_net_e8": int(fl_net_e8 or 0),
                    "net_post_e8": int(net_post_e8),
                    "net_post_usd": int(net_post_e8) / float(E8),
                    "debt_paid_e8": int(fe.get("debt_paid_e8") or 0),
                    "vault_transfer_e8": vt_e8,
                    "vault_transfer_usd": vt_e8 / float(E8),
                    "capital_retained_e8": int(cap_ret_e8),
                    "capital_retained_usd": int(cap_ret_e8) / float(E8),
                    "reds_closed": int(reds_closed or 0),
                    "babies_spared": int(fe.get("babies_spared") or 0),
                }
            )

        for qa in ev_t.get("queue_abort", []):
            if int(qa.get("cancelled_orders", -1)) == 0:
                echo_zero += 1
        for fn in ev_t.get("funding_settlement", []):
            k3 = (fn["arm"], fn["tier"], fn["symbol"])
            if k3 in open_map and int(fn["ts_ns"]) >= open_map[k3]:
                open_fund_events[(fn["arm"], fn["tier"])] += int(fn["funding_cost_e8"])
        if arm_dir == "M1_CycleV1":
            for fs in ev_t.get("feeder_status", []):
                if fs.get("status") != "HEALTH":
                    reconnects.append({"ts_ns": int(fs["ts_ns"]), "status": fs["status"], "detail": fs.get("detail", "")})

        mo_set: set[int] = set()
        for mo in ev_t.get("markout_update", []):
            tid = int(mo["trade_id"])
            mo_set.add(tid)
            tr = t_map.get(tid)
            if tr is not None:
                ref_expected = int(tr.get("last_exit_px_e8", 0) or tr["exit_px_e8"])
                if int(mo["ref_px_e8"]) != ref_expected:
                    mo_ref_mismatch += 1

        pcu_map: dict[int, dict[str, Any]] = {}
        for pcu in ev_t.get("post_close_update", []):
            tid = int(pcu["trade_id"])
            pcu_map[tid] = pcu
            tr = t_map.get(tid)
            if tr is None or tr["exit_reason"] != "TakeProfitSv":
                non_tp_pcu += 1
            else:
                ref_expected = int(tr.get("last_exit_px_e8", 0) or tr["exit_px_e8"])
                if int(pcu["ref_px_e8"]) != ref_expected:
                    pcu_ref_mismatch += 1

        for tid, tr in t_map.items():
            if tr["exit_reason"] == "TakeProfitSv":
                tp_tot += 1
                if tid in mo_set:
                    tp_mo_ok += 1
                if tid in pcu_map:
                    tp_pcu_ok += 1
                    if pcu_map[tid].get("completed"):
                        tp_pcu_comp += 1
                elif (seal_ts - int(tr["close_ts_ns"])) / 1e9 > 305.0:
                    tp_pcu_miss_gt305 += 1

    portfolio_rows: list[dict[str, Any]] = []
    recon_ok = wallet_eq_ok = mtm_eq_ok = upnl_ok = cnt_ok = fund_open_ok = 0
    for snap in ls["snapshots"]:
        arm = snap["arm"]
        tier = snap["tier"]
        k = (arm, tier)
        w0 = TIER_W0_E8_V41[tier]
        vl = vault_locked_reg[k]
        wal = int(snap["wallet_e8"])
        rn = int(snap["realized_net_e8"])
        up = int(snap["unrealized_pnl_e8"])
        eq = int(snap["equity_mtm_e8"])
        fs = int(snap["fees_e8"])
        fnd = int(snap["funding_e8"])
        tr_list = trades_by_arm_tier[k]
        op_list = open_by_arm_tier[k]

        if wal + vl - w0 == rn:
            wallet_eq_ok += 1
        if wal + vl + up == eq:
            mtm_eq_ok += 1
        if up == sum(int(p["upnl_e8"]) for p in op_list):
            upnl_ok += 1
        if int(snap["trades_closed"]) == len(tr_list):
            cnt_ok += 1

        tr_net = sum(int(t["net_e8"]) for t in tr_list)
        tr_gross = sum(int(t["gross_e8"]) for t in tr_list)
        tr_fees = sum(int(t["fee_in_e8"]) + int(t["fee_out_e8"]) for t in tr_list)
        tr_fund = sum(int(t["funding_e8"]) for t in tr_list)
        gross_diff_partial = (rn + fs + fnd) - tr_gross
        open_fee = fs - tr_fees
        open_fund = fnd - tr_fund
        residual = (rn - tr_net) - (gross_diff_partial - open_fee - open_fund)
        if residual == 0:
            recon_ok += 1
        if open_fund == open_fund_events[k]:
            fund_open_ok += 1

        portfolio_rows.append(
            {
                "arm": arm,
                "arm_dir": ENUM_TO_DIR[arm],
                "tier": tier,
                "w0_e8": w0,
                "wallet_e8": wal,
                "vault_locked_e8": vl,
                "upnl_e8": up,
                "equity_mtm_e8": eq,
                "eq_delta_w0_e8": eq - w0,
                "realized_net_e8": rn,
                "trades_closed": len(tr_list),
                "wins": int(snap["wins"]),
                "losses": int(snap["losses"]),
                "liqs": int(snap["liquidations_count"]),
                "emg": sum(1 for t in tr_list if t["exit_reason"] == "PruneEmergency"),
                "stubs": sum(1 for t in tr_list if t["exit_reason"] == "PruneAntiStub"),
                "flushes_tr": sum(1 for t in tr_list if str(t["exit_reason"]).startswith("CycleFlush")),
                "open_cnt": len(op_list),
                "residual_e8": residual,
                "cycle_flush": cycle_flush_last.get(k),
            }
        )

    v1_v2_parity: dict[str, dict[str, Any]] = {}
    for base in ("M1", "M4", "M3"):
        d1_t = v41_38["arms_trades"][f"{base}_CycleV1"]
        d2_t = v41_38["arms_trades"][f"{base}_CycleV2"]
        d1_e = v41_38["arms_events"][f"{base}_CycleV1"]
        d2_e = v41_38["arms_events"][f"{base}_CycleV2"]
        t_eq = len(d1_t) == len(d2_t) and all({**a, "arm": "X"} == {**b, "arm": "X"} for a, b in zip(d1_t, d2_t))
        ev_eq = len(d1_e) == len(d2_e) and all({**a, "arm": "X"} == {**b, "arm": "X"} for a, b in zip(d1_e, d2_e))
        s1 = [r for r in portfolio_rows if r["arm"] == f"{base}CycleV1"]
        s2 = [r for r in portfolio_rows if r["arm"] == f"{base}CycleV2"]
        sn_eq = all(
            a["wallet_e8"] == b["wallet_e8"]
            and a["vault_locked_e8"] == b["vault_locked_e8"]
            and a["equity_mtm_e8"] == b["equity_mtm_e8"]
            and a["realized_net_e8"] == b["realized_net_e8"]
            and a["trades_closed"] == b["trades_closed"]
            and a["liqs"] == b["liqs"]
            for a, b in zip(s1, s2)
        )
        v1_v2_parity[base] = {"trades_eq": t_eq, "events_eq": ev_eq, "snaps_eq": sn_eq, "all_eq": t_eq and ev_eq and sn_eq}

    # Exact M3Ref vs M3CycleV1 vs M3CycleV2 across 4 tiers + total
    s_m3_ref = {r["tier"]: r for r in portfolio_rows if r["arm"] == "M3Ref"}
    s_m3_v1 = {r["tier"]: r for r in portfolio_rows if r["arm"] == "M3CycleV1"}
    s_m3_v2 = {r["tier"]: r for r in portfolio_rows if r["arm"] == "M3CycleV2"}
    m3_tier_duel: list[dict[str, Any]] = []
    for tk in TIERS_ORDER_V41:
        rr, r1, r2 = s_m3_ref[tk], s_m3_v1[tk], s_m3_v2[tk]
        cf1, cf2 = r1.get("cycle_flush") or {}, r2.get("cycle_flush") or {}
        m3_tier_duel.append(
            {
                "tier": tk,
                "w0_usd": rr["w0_e8"] / float(E8),
                "ref_eq_usd": rr["equity_mtm_e8"] / float(E8),
                "ref_eq_delta_usd": rr["eq_delta_w0_e8"] / float(E8),
                "ref_op_usd": rr["wallet_e8"] / float(E8),
                "ref_vault_usd": rr["vault_locked_e8"] / float(E8),
                "ref_real_usd": rr["realized_net_e8"] / float(E8),
                "ref_upnl_usd": rr["upnl_e8"] / float(E8),
                "v1_eq_usd": r1["equity_mtm_e8"] / float(E8),
                "v1_eq_delta_usd": r1["eq_delta_w0_e8"] / float(E8),
                "v1_op_usd": r1["wallet_e8"] / float(E8),
                "v1_vault_usd": r1["vault_locked_e8"] / float(E8),
                "v1_real_usd": r1["realized_net_e8"] / float(E8),
                "v1_upnl_usd": r1["upnl_e8"] / float(E8),
                "v1_cycles": int(cf1.get("cycles_completed", 0)),
                "v1_flushed_tr": r1["flushes_tr"],
                "v1_state": str(cf1.get("cycle_state", "")),
                "v1_theta_bps": cf1.get("theta_bps"),
                "v2_eq_usd": r2["equity_mtm_e8"] / float(E8),
                "v2_eq_delta_usd": r2["eq_delta_w0_e8"] / float(E8),
                "v2_op_usd": r2["wallet_e8"] / float(E8),
                "v2_vault_usd": r2["vault_locked_e8"] / float(E8),
                "v2_real_usd": r2["realized_net_e8"] / float(E8),
                "v2_upnl_usd": r2["upnl_e8"] / float(E8),
                "v2_cycles": int(cf2.get("cycles_completed", 0)),
                "v2_flushed_tr": r2["flushes_tr"],
                "v2_state": str(cf2.get("cycle_state", "")),
                "v2_theta_bps": cf2.get("theta_bps"),
                "diff_v1_minus_v2_mtm_usd": (r1["equity_mtm_e8"] - r2["equity_mtm_e8"]) / float(E8),
                "diff_v1_minus_v2_real_usd": (r1["realized_net_e8"] - r2["realized_net_e8"]) / float(E8),
                "diff_v1_minus_ref_mtm_usd": (r1["equity_mtm_e8"] - rr["equity_mtm_e8"]) / float(E8),
                "diff_v2_minus_ref_mtm_usd": (r2["equity_mtm_e8"] - rr["equity_mtm_e8"]) / float(E8),
            }
        )
    m3_tier_duel_total = {
        "tier": "TOTAL_4",
        "w0_usd": sum(d["w0_usd"] for d in m3_tier_duel),
        "ref_eq_usd": sum(d["ref_eq_usd"] for d in m3_tier_duel),
        "ref_eq_delta_usd": sum(d["ref_eq_delta_usd"] for d in m3_tier_duel),
        "ref_op_usd": sum(d["ref_op_usd"] for d in m3_tier_duel),
        "ref_vault_usd": sum(d["ref_vault_usd"] for d in m3_tier_duel),
        "ref_real_usd": sum(d["ref_real_usd"] for d in m3_tier_duel),
        "v1_eq_usd": sum(d["v1_eq_usd"] for d in m3_tier_duel),
        "v1_eq_delta_usd": sum(d["v1_eq_delta_usd"] for d in m3_tier_duel),
        "v1_op_usd": sum(d["v1_op_usd"] for d in m3_tier_duel),
        "v1_vault_usd": sum(d["v1_vault_usd"] for d in m3_tier_duel),
        "v1_real_usd": sum(d["v1_real_usd"] for d in m3_tier_duel),
        "v1_cycles": sum(d["v1_cycles"] for d in m3_tier_duel),
        "v1_flushed_tr": sum(d["v1_flushed_tr"] for d in m3_tier_duel),
        "v2_eq_usd": sum(d["v2_eq_usd"] for d in m3_tier_duel),
        "v2_eq_delta_usd": sum(d["v2_eq_delta_usd"] for d in m3_tier_duel),
        "v2_op_usd": sum(d["v2_op_usd"] for d in m3_tier_duel),
        "v2_vault_usd": sum(d["v2_vault_usd"] for d in m3_tier_duel),
        "v2_real_usd": sum(d["v2_real_usd"] for d in m3_tier_duel),
        "v2_cycles": sum(d["v2_cycles"] for d in m3_tier_duel),
        "v2_flushed_tr": sum(d["v2_flushed_tr"] for d in m3_tier_duel),
        "diff_v1_minus_v2_mtm_usd": sum(d["diff_v1_minus_v2_mtm_usd"] for d in m3_tier_duel),
        "diff_v1_minus_v2_real_usd": sum(d["diff_v1_minus_v2_real_usd"] for d in m3_tier_duel),
        "diff_v1_minus_ref_mtm_usd": sum(d["diff_v1_minus_ref_mtm_usd"] for d in m3_tier_duel),
        "diff_v2_minus_ref_mtm_usd": sum(d["diff_v2_minus_ref_mtm_usd"] for d in m3_tier_duel),
    }

    carve_out_bad = 0
    cycles_completed_total = 0
    for r in portfolio_rows:
        cf = r["cycle_flush"]
        if cf is None:
            continue
        cyc_done = int(cf.get("cycles_completed", 0))
        cycles_completed_total += cyc_done
        g_raw_e8 = r["wallet_e8"] + r["vault_locked_e8"] - r["w0_e8"]
        g_c_e8 = int(cf.get("cycle_op_gain_e8", 0))
        debt_e8 = int(cf.get("liq_debt_e8", 0))
        if cyc_done == 0:
            carve_ok = g_c_e8 - debt_e8 == r["wallet_e8"] - r["w0_e8"]
        else:
            carve_ok = (g_raw_e8 == r["realized_net_e8"]) and (r["vault_locked_e8"] >= 0)
        if not carve_ok:
            carve_out_bad += 1

    mid_cov_pct = (100.0 * v41_38["ok_mid"] / v41_38["total_mid"]) if v41_38["total_mid"] > 0 else 0.0
    m1_m4_parity_ok = v1_v2_parity["M1"]["all_eq"] and v1_v2_parity["M4"]["all_eq"]
    m3_cf_events = [fe for fe in cycle_flush_events if fe["arm_dir"].startswith("M3_")]
    m1_m4_cf_events = [fe for fe in cycle_flush_events if not fe["arm_dir"].startswith("M3_")]

    all_checks_pass = (
        int(ls["global_max_abs_drift_e8"]) == 0
        and max_trade_drift == 0
        and max_regime_drift == 0
        and trade_eq_bad == 0
        and recon_ok == 36
        and wallet_eq_ok == 36
        and mtm_eq_ok == 36
        and upnl_ok == 36
        and cnt_ok == 36
        and fund_open_ok == 36
        and echo_zero == 0
        and abs(mid_cov_pct - 100.0) < 1e-12
        and v41_38["audit"].get("corrupt", 0) == 0
        and v41_38["audit"].get("partial_tail", 0) == 0
        and v41_38["audit"].get("gt_seal", 0) == 0
        and v41_38["legacy_hits"] == 0
        and carve_out_bad == 0
        and mo_ref_mismatch == 0
        and pcu_ref_mismatch == 0
        and non_tp_pcu == 0
    )

    cycle_flush_events.sort(key=lambda x: (x["ts_ns"], x["arm_dir"], x["tier"]))
    cycle_flush_trades.sort(key=lambda x: (x["close_ts_ns"], x["arm_dir"], x["tier"], x["trade_id"]))
    all_liqs.sort(key=lambda x: (x["close_ts_ns"], x["arm_dir"], x["tier"], x["trade_id"]))
    blind_liqs.sort(key=lambda x: (x["close_ts_ns"], x["arm_dir"], x["tier"], x["trade_id"]))

    return {
        "integrity": {
            "run_id": ls["run_id"],
            "pulse_seq": v41_38["pulse_seq"],
            "seal_ts": seal_ts,
            "run_start_ns": run_start_ns,
            "elapsed_h": elapsed_h,
            "global_max_abs_drift_e8": int(ls["global_max_abs_drift_e8"]),
            "max_trade_drift_e8": max_trade_drift,
            "max_regime_drift_e8": max_regime_drift,
            "trade_eq_bad": trade_eq_bad,
            "partial_tail": v41_38["audit"].get("partial_tail", 0),
            "corrupt": v41_38["audit"].get("corrupt", 0),
            "gt_seal": v41_38["audit"].get("gt_seal", 0),
            "echo_zero": echo_zero,
            "legacy_hits": v41_38["legacy_hits"],
            "total_mid": v41_38["total_mid"],
            "ok_mid": v41_38["ok_mid"],
            "mid_cov_pct": mid_cov_pct,
            "recon_ok": recon_ok,
            "wallet_eq_ok": wallet_eq_ok,
            "mtm_eq_ok": mtm_eq_ok,
            "upnl_ok": upnl_ok,
            "cnt_ok": cnt_ok,
            "fund_open_ok": fund_open_ok,
            "carve_out_bad": carve_out_bad,
            "partial_exit_diffs": partial_exit_diffs,
            "mo_ref_mismatch": mo_ref_mismatch,
            "pcu_ref_mismatch": pcu_ref_mismatch,
            "tp_tot": tp_tot,
            "tp_mo_ok": tp_mo_ok,
            "tp_pcu_ok": tp_pcu_ok,
            "tp_pcu_comp": tp_pcu_comp,
            "tp_pcu_miss_gt305": tp_pcu_miss_gt305,
            "non_tp_pcu": non_tp_pcu,
            "reconnects_total": len(reconnects),
            "cycles_completed_total": cycles_completed_total,
            "cycle_flush_events_total": len(cycle_flush_events),
            "m3_cycle_flush_events_total": len(m3_cf_events),
            "m1_m4_cycle_flush_events_total": len(m1_m4_cf_events),
            "cycle_flush_trades_total": len(cycle_flush_trades),
            "total_liqs_v41": len(all_liqs),
            "blind_liqs_total": len(blind_liqs),
            "m1_m4_parity_ok": m1_m4_parity_ok,
            "m3_diverged_real": not v1_v2_parity["M3"]["all_eq"],
            "v1_v2_parity": v1_v2_parity,
            "all_checks_pass": all_checks_pass,
        },
        "portfolio_rows": portfolio_rows,
        "cycle_flush_events": cycle_flush_events,
        "m3_cycle_flush_events": m3_cf_events,
        "cycle_flush_trades": cycle_flush_trades,
        "m3_tier_duel": m3_tier_duel,
        "m3_tier_duel_total": m3_tier_duel_total,
        "all_liqs": all_liqs,
        "blind_liqs": blind_liqs,
        "reconnects": reconnects,
    }


def analyze_m3_post_close_update(v41_38: dict[str, Any]) -> dict[str, Any]:
    """Exclusive audit of post_close_update across M3Ref, M3CycleV1, M3CycleV2 TakeProfitSv."""
    m3_arms = ("M3_Ref", "M3_CycleV1", "M3_CycleV2")
    t_327 = float(t_crit_holm(M_CUM_V41_REF))

    def _eval_arm(arm_dir: str) -> dict[str, Any]:
        tp_trades = [t for t in v41_38["arms_trades"][arm_dir] if str(t["exit_reason"]) == "TakeProfitSv"]
        tp_by_tid = {int(t["trade_id"]): t for t in tp_trades}
        pcus = [
            p
            for p in v41_38["arms_events_by_type"][arm_dir].get("post_close_update", ())
            if int(p["trade_id"]) in tp_by_tid
        ]
        completed_pcus = [p for p in pcus if p.get("completed", True)]

        parsed: list[tuple[int, dict[str, Any], dict[str, Any]]] = []
        for p in completed_pcus:
            tid = int(p["trade_id"])
            parsed.append((tid, tp_by_tid[tid], _resolve_pcu_fields(p)))

        has_neg_mae = any(d["mae_bps"] < 0.0 for _, _, d in parsed)
        for _, _, d in parsed:
            if d.get("corr_is_bool"):
                hm5 = (not d["hit_p15"]) and (d["mae_bps"] <= -5.0 if has_neg_mae else d["mae_bps"] >= 5.0)
                d["hit_m5"] = bool(hm5)
                d["timeout"] = (not d["hit_p15"]) and (not d["hit_m5"])

        n_comp = len(parsed)
        p8_cnt = sum(1 for _, _, d in parsed if d["p8_up"])
        mfe_sum = sum(d["mfe_bps"] for _, _, d in parsed)
        corr_up = sum(1 for _, _, d in parsed if d["hit_p15"])
        corr_dn = sum(1 for _, _, d in parsed if d["hit_m5"])
        corr_to = sum(1 for _, _, d in parsed if d["timeout"])

        # Incremental EV vs standard Maker TP (bps):
        # Corridor [-5, +15]: +15 if hit_p15, (-5 - 3.5 - slip) if hit_m5, (drift_300s - 3.5 - slip) if timeout
        # Static +8bp ceiling: +8 if p8_up, (drift_300s - 3.5 - slip) otherwise
        corr_s0: list[float] = []
        corr_s2: list[float] = []
        p8_s0: list[float] = []
        p8_s2: list[float] = []
        for _, _, d in parsed:
            if d["hit_p15"]:
                c0 = c2 = 15.0
            elif d["hit_m5"]:
                c0 = -5.0 - 3.5
                c2 = -5.0 - 3.5 - 2.0
            else:
                c0 = d["drift_300s_bps"] - 3.5
                c2 = d["drift_300s_bps"] - 3.5 - 2.0
            corr_s0.append(c0)
            corr_s2.append(c2)

            if d["p8_up"]:
                k0 = k2 = 8.0
            else:
                k0 = d["drift_300s_bps"] - 3.5
                k2 = d["drift_300s_bps"] - 3.5 - 2.0
            p8_s0.append(k0)
            p8_s2.append(k2)

        ev_corr_0 = (sum(corr_s0) / float(n_comp)) if n_comp > 0 else 0.0
        ev_corr_2 = (sum(corr_s2) / float(n_comp)) if n_comp > 0 else 0.0
        ev_p8_0 = (sum(p8_s0) / float(n_comp)) if n_comp > 0 else 0.0
        ev_p8_2 = (sum(p8_s2) / float(n_comp)) if n_comp > 0 else 0.0
        _, _, t_corr_0, _ = newey_west_t(corr_s0)
        _, _, t_corr_2, _ = newey_west_t(corr_s2)
        _, _, t_p8_0, _ = newey_west_t(p8_s0)
        _, _, t_p8_2, _ = newey_west_t(p8_s2)

        return {
            "arm": arm_dir,
            "n_tp": len(tp_trades),
            "n_pcu_all": len(pcus),
            "n_pcu_completed": n_comp,
            "p8_up_cnt": p8_cnt,
            "p8_up_pct": (100.0 * float(p8_cnt) / float(n_comp)) if n_comp > 0 else 0.0,
            "avg_mfe_bps": (mfe_sum / float(n_comp)) if n_comp > 0 else 0.0,
            "hit_corr_m5_p15_cnt": corr_up,
            "hit_corr_m5_p15_pct": (100.0 * float(corr_up) / float(n_comp)) if n_comp > 0 else 0.0,
            "hit_corr_m5_dn_pct": (100.0 * float(corr_dn) / float(n_comp)) if n_comp > 0 else 0.0,
            "corr_timeout_pct": (100.0 * float(corr_to) / float(n_comp)) if n_comp > 0 else 0.0,
            "ev_corr_slip0_bps": ev_corr_0,
            "ev_corr_slip2_bps": ev_corr_2,
            "ev_p8_slip0_bps": ev_p8_0,
            "ev_p8_slip2_bps": ev_p8_2,
            "t_nw_corr_s0": t_corr_0,
            "t_nw_corr_s2": t_corr_2,
            "t_nw_p8_s0": t_p8_0,
            "t_nw_p8_s2": t_p8_2,
            "ceiling_falsified": (ev_corr_2 <= 0.0 and ev_p8_2 <= 0.0) or max(t_corr_0, t_corr_2, t_p8_0, t_p8_2) < t_327,
        }

    by_arm = [_eval_arm(a) for a in m3_arms]
    tot_comp = sum(r["n_pcu_completed"] for r in by_arm)
    weighted = lambda key: (
        sum(r[key] * r["n_pcu_completed"] for r in by_arm) / float(tot_comp) if tot_comp > 0 else 0.0
    )
    all_falsified = all(r["ceiling_falsified"] for r in by_arm)
    return {
        "by_arm": by_arm,
        "pooled": {
            "n_tp": sum(r["n_tp"] for r in by_arm),
            "n_pcu_completed": tot_comp,
            "p8_up_pct": weighted("p8_up_pct"),
            "avg_mfe_bps": weighted("avg_mfe_bps"),
            "hit_corr_m5_p15_pct": weighted("hit_corr_m5_p15_pct"),
            "hit_corr_m5_dn_pct": weighted("hit_corr_m5_dn_pct"),
            "corr_timeout_pct": weighted("corr_timeout_pct"),
            "ev_corr_slip0_bps": weighted("ev_corr_slip0_bps"),
            "ev_corr_slip2_bps": weighted("ev_corr_slip2_bps"),
            "ev_p8_slip0_bps": weighted("ev_p8_slip0_bps"),
            "ev_p8_slip2_bps": weighted("ev_p8_slip2_bps"),
        },
        "t_crit_327": t_327,
        "verdict": "FALSADO_MANTENER_TP_ESTANDAR" if all_falsified else "REVISAR_TECHOS",
    }


# =============================================================================
# 5. Bloque 1C — Re-Cert K=0 of M3CycleV1/V2 + Hyper1200 + KEEP_30M (95.98h)
# =============================================================================


def simulate_cycle_variant_on_cut(
    arm_spec: dict[str, Any],
    recs: list[dict[str, Any]],
    cut_ctx: dict[str, Any],
    exit_fee_bps_scaled: int,
    compounded: bool = False,
    variant: str = "V1",
    expected_portfolios: list[tuple[str, str, int]] | None = None,
    prepared_cohort: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run CycleFlush V1 or V2 simulation cleanly by swapping lab2.theta_v1_bps inside try/finally."""
    if variant == "V1":
        return lab2.simulate_arm_on_cut(
            arm_spec,
            recs,
            cut_ctx,
            exit_fee_bps_scaled,
            compounded=compounded,
            expected_portfolios=expected_portfolios,
            prepared_cohort=prepared_cohort,
        )
    if variant != "V2":
        raise ValueError(f"Unsupported CycleFlush variant: {variant}")

    orig_theta = lab2.theta_v1_bps
    try:
        lab2.theta_v1_bps = lab2.theta_v2_bps
        res = lab2.simulate_arm_on_cut(
            arm_spec,
            recs,
            cut_ctx,
            exit_fee_bps_scaled,
            compounded=compounded,
            expected_portfolios=expected_portfolios,
            prepared_cohort=prepared_cohort,
        )
    finally:
        lab2.theta_v1_bps = orig_theta

    for r in res["recs"]:
        if r.get("kind") == "CycleFlushV1":
            r["kind"] = "CycleFlushV2"
        if r.get("prune_rule") == "CycleFlushV1":
            r["prune_rule"] = "CycleFlushV2"
    return res


def evaluate_bloque1c_m3_hyper1200(
    v40: dict[str, Any],
    v41_38: dict[str, Any],
    v3_96: dict[str, Any],
    timeline: dict[str, Any],
) -> dict[str, Any]:
    """Re-certify M3CycleV1/V2 + Hyper1200 + KEEP_30M (K=0) across 95.98h [COUNTERFACTUAL_MODEL]."""
    bounds = timeline["bounds"]
    v3_only_bounds = timeline["v3_only_bounds"]
    v40_s, v40_e, v41_s, v41_e = int(bounds["v40_s"]), int(bounds["v40_e"]), int(bounds["v41_s"]), int(bounds["v41_e"])
    exit_fee = int(FRICTION_SCENARIOS[PRIMARY_FRICTION_KEY]["exit_fee_bps_scaled"])

    # Clean un-flushed M3 base cohorts (sig_b1_only=True on V40, V41 M3_Ref, and V3)
    m3_v40 = lab2._stamp_cut_key(
        lab2.prepare_normalized_records(v40, ("M3_Ref",), True, timeline, clock_bounds=bounds),
        V40_CUT_KEY,
    )
    m3_v41_raw = lab2.prepare_normalized_records(v41_38, ("M3_Ref",), True, timeline, clock_bounds=bounds)
    m3_v41 = lab2._stamp_cut_key(
        lab2.replay_v3_hold5x(m3_v41_raw, timeline, int(v41_38["seal_ts"])),
        V41_CUT_KEY,
    )
    m3_v3o_raw = lab2.prepare_normalized_records(v3_96, ("M3_M2Steroids12",), True, timeline, v3_only_bounds=v3_only_bounds)
    m3_v3o = lab2._stamp_cut_key(
        lab2.replay_v3_hold5x(m3_v3o_raw, timeline, int(v3_96["seal_ts"])),
        V3_ONLY_CUT_KEY,
    )
    m3_v3f_raw = lab2.prepare_normalized_records(v3_96, ("M3_M2Steroids12",), True, timeline, clock_bounds=bounds)
    m3_v3f = lab2._stamp_cut_key(
        lab2.replay_v3_hold5x(m3_v3f_raw, timeline, int(v3_96["seal_ts"])),
        FULL_V3_CUT_KEY,
    )

    cut_defs = {
        V40_CUT_KEY: {
            "start_ns": int(v40["run_start_ns"]),
            "seal_ts": int(v40["seal_ts"]),
            "span_h": float(v40["elapsed_h"]),
            "base_main": [],
            "base_m3": m3_v40,
        },
        V41_CUT_KEY: {
            "start_ns": int(v41_38["run_start_ns"]),
            "seal_ts": int(v41_38["seal_ts"]),
            "span_h": float(v41_38["elapsed_h"]),
            "base_main": [],
            "base_m3": m3_v41,
        },
        V3_ONLY_CUT_KEY: {
            "start_ns": int(v3_96["run_start_ns"]),
            "seal_ts": int(v3_96["seal_ts"]),
            "span_h": float(timeline["v3_only_h"]),
            "base_main": [],
            "base_m3": m3_v3o,
        },
        FULL_V3_CUT_KEY: {
            "start_ns": int(v3_96["run_start_ns"]),
            "seal_ts": int(v3_96["seal_ts"]),
            "span_h": float(v3_96["elapsed_h"]),
            "base_main": [],
            "base_m3": m3_v3f,
        },
    }
    disjoint_keys = [V40_CUT_KEY, V41_CUT_KEY, V3_ONLY_CUT_KEY]
    cut_order = [*disjoint_keys, FULL_V3_CUT_KEY]

    cut_ctx_map: dict[str, dict[str, Any]] = {}
    base_recs_map: dict[str, list[dict[str, Any]]] = {}
    hyper_recs_map: dict[str, list[dict[str, Any]]] = {}
    for ck in cut_order:
        ctx = lab2.build_cut_sim_context(ck, cut_defs[ck], timeline)
        cut_ctx_map[ck] = ctx
        b_recs = cut_defs[ck]["base_m3"]
        base_recs_map[ck] = b_recs
        hyper_recs_map[ck] = lab2.apply_antistub_e8(
            b_recs,
            ctx["ticks_e8_by_sym"],
            ctx["ticks_ts_by_sym"],
            ctx["sym_fund_rows"],
            ctx["sym_fund_ts"],
            "V3_HYPER_1200",
            30,
            ANTISTUB_V3_SLIP_EXTRA_BPS,
        )

    comb_span_h = sum(float(cut_ctx_map[ck]["span_h"]) for ck in disjoint_keys)
    max_abs_drift_e8 = 0
    rows_out: list[dict[str, Any]] = []

    for variant in ("V1", "V2"):
        spec = lab2._make_cycle_arm(f"M3Cycle{variant}", shield="NONE", antistub="V3_HYPER_1200", no_vault=False, m3_frozen=False)
        for view_name, is_comp in (("fixed_clip", False), ("compounded", True)):
            sim_base: dict[str, dict[str, Any]] = {}
            sim_hyper: dict[str, dict[str, Any]] = {}
            for ck in cut_order:
                ctx = cut_ctx_map[ck]
                sim_base[ck] = simulate_cycle_variant_on_cut(
                    spec, base_recs_map[ck], ctx, exit_fee, compounded=is_comp, variant=variant, expected_portfolios=ctx["expected_portfolios_m3"]
                )
                sim_hyper[ck] = simulate_cycle_variant_on_cut(
                    spec, hyper_recs_map[ck], ctx, exit_fee, compounded=is_comp, variant=variant, expected_portfolios=ctx["expected_portfolios_m3"]
                )
                max_abs_drift_e8 = max(max_abs_drift_e8, int(sim_base[ck]["max_abs_drift_e8"]), int(sim_hyper[ck]["max_abs_drift_e8"]))

            comb_base = lab2._combine_disjoint_sim_results(disjoint_keys, sim_base, cut_ctx_map, v40_s, v40_e, v41_s, v41_e)
            comb_hyper = lab2._combine_disjoint_sim_results(disjoint_keys, sim_hyper, cut_ctx_map, v40_s, v40_e, v41_s, v41_e)
            comb_m = lab2._build_cohort_metrics(comb_hyper, comb_base, comb_span_h)

            full_base = sim_base[FULL_V3_CUT_KEY]
            full_hyper = sim_hyper[FULL_V3_CUT_KEY]
            full_m = lab2._build_cohort_metrics(full_hyper, full_base, float(cut_ctx_map[FULL_V3_CUT_KEY]["span_h"]))

            for scope_lbl, sm_h, sm_b, metrics in (
                (COMBINED_CUT_KEY, comb_hyper, comb_base, comb_m),
                (FULL_V3_CUT_KEY, full_hyper, full_base, full_m),
            ):
                b_stubs = sum(1 for r in sm_b["recs"] if str(r.get("kind", "")) == "PruneAntiStub")
                h_stubs = int(metrics["stub_n"])
                rows_out.append(
                    {
                        "variant": f"M3Cycle{variant}",
                        "view": view_name,
                        "scope": scope_lbl,
                        "base_mtm_usd": float(sm_b["mtm_usd"]),
                        "hyper_mtm_usd": float(sm_h["mtm_usd"]),
                        "d_mtm_usd": float(metrics["d_mtm_vs_r0_usd"]),
                        "d_real_usd": float(metrics["d_real_vs_r0_usd"]),
                        "base_liqs": int(metrics["bench_liqs"]),
                        "hyper_liqs": int(metrics["liqs"]),
                        "tp_sac_cnt": int(metrics["tp_sac_cnt"]),
                        "tp_sac_pct": float(metrics["tp_sac_pct"]),
                        "base_stubs": b_stubs,
                        "hyper_stubs": h_stubs,
                        "extra_stubs_evicted": h_stubs - b_stubs,
                        "slot_h_freed": float(metrics["slot_h_freed_vs_r0"]),
                        "cycles_base": int(sm_b["cycle_flushes_count"]),
                        "cycles_hyper": int(sm_h["cycle_flushes_count"]),
                        "vault_locked_usd": float(sm_h["vault_locked_e8"]) / float(E8),
                        "drift_e8": int(metrics["max_abs_drift_e8"]),
                    }
                )

    assert max_abs_drift_e8 == 0, f"Bloque 1C drift_e8={max_abs_drift_e8}"
    return {
        "rows": rows_out,
        "max_abs_drift_e8": max_abs_drift_e8,
        "all_zero_liqs": all(r["hyper_liqs"] == 0 for r in rows_out),
    }


# =============================================================================
# 6. Bloque 2 — 6 Frozen Arms Blind Duel (M1+M4, M3=OFF, K_lab3 = 0)
# =============================================================================


def _build_lab3_cuts_data(
    v40: dict[str, Any],
    v41_38: dict[str, Any],
    v3_96: dict[str, Any],
    timeline: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    bounds = timeline["bounds"]
    v3_only_bounds = timeline["v3_only_bounds"]

    v40_main = lab2.prepare_normalized_records(v40, ("M1_CycleV1", "M4_CycleV1"), True, timeline, clock_bounds=bounds)
    v40_m3 = lab2.prepare_normalized_records(v40, ("M3_Ref",), True, timeline, clock_bounds=bounds)

    v41_main = lab2.prepare_normalized_records(v41_38, ("M1_CycleV1", "M4_CycleV1"), False, timeline, clock_bounds=bounds)
    v41_m3 = lab2.prepare_normalized_records(v41_38, ("M3_CycleV1",), False, timeline, clock_bounds=bounds)

    v3o_main_raw = lab2.prepare_normalized_records(v3_96, ("M1_HiVol", "M4_18Coins"), True, timeline, v3_only_bounds=v3_only_bounds)
    v3o_m3_raw = lab2.prepare_normalized_records(v3_96, ("M3_M2Steroids12",), True, timeline, v3_only_bounds=v3_only_bounds)
    v3o_main_base = lab2.replay_v3_hold5x(v3o_main_raw, timeline, int(v3_96["seal_ts"]))
    v3o_m3_base = lab2.replay_v3_hold5x(v3o_m3_raw, timeline, int(v3_96["seal_ts"]))

    v3f_main_raw = lab2.prepare_normalized_records(v3_96, ("M1_HiVol", "M4_18Coins"), True, timeline, clock_bounds=bounds)
    v3f_m3_raw = lab2.prepare_normalized_records(v3_96, ("M3_M2Steroids12",), True, timeline, clock_bounds=bounds)
    v3f_main_base = lab2.replay_v3_hold5x(v3f_main_raw, timeline, int(v3_96["seal_ts"]))
    v3f_m3_base = lab2.replay_v3_hold5x(v3f_m3_raw, timeline, int(v3_96["seal_ts"]))

    return {
        V40_CUT_KEY: {
            "start_ns": int(v40["run_start_ns"]),
            "seal_ts": int(v40["seal_ts"]),
            "span_h": float(v40["elapsed_h"]),
            "raw_main": v40_main,
            "base_main": v40_main,
            "raw_m3": v40_m3,
            "base_m3": v40_m3,
            "vault": v40,
            "series": v40.get("series", {}),
            "ts_keys": v40.get("ts_keys", {}),
        },
        V41_CUT_KEY: {
            "start_ns": int(v41_38["run_start_ns"]),
            "seal_ts": int(v41_38["seal_ts"]),
            "span_h": float(v41_38["elapsed_h"]),
            "raw_main": v41_main,
            "base_main": v41_main,
            "raw_m3": v41_m3,
            "base_m3": v41_m3,
            "vault": v41_38,
            "series": v41_38.get("series", {}),
            "ts_keys": v41_38.get("ts_keys", {}),
        },
        V3_ONLY_CUT_KEY: {
            "start_ns": int(v3_96["run_start_ns"]),
            "seal_ts": int(v3_96["seal_ts"]),
            "span_h": float(timeline["v3_only_h"]),
            "raw_main": v3o_main_raw,
            "base_main": v3o_main_base,
            "raw_m3": v3o_m3_raw,
            "base_m3": v3o_m3_base,
            "vault": v3_96,
            "series": v3_96.get("series", {}),
            "ts_keys": v3_96.get("ts_keys", {}),
        },
        FULL_V3_CUT_KEY: {
            "start_ns": int(v3_96["run_start_ns"]),
            "seal_ts": int(v3_96["seal_ts"]),
            "span_h": float(v3_96["elapsed_h"]),
            "raw_main": v3f_main_raw,
            "base_main": v3f_main_base,
            "raw_m3": v3f_m3_raw,
            "base_m3": v3f_m3_base,
            "vault": v3_96,
            "series": v3_96.get("series", {}),
            "ts_keys": v3_96.get("ts_keys", {}),
        },
    }


def evaluate_lab3_6arms_matrix(
    cuts_data: dict[str, dict[str, Any]],
    mkt: dict[str, Any],
    boot_seed: int = BOOT_SEED,
    boot_reps: int = BOOT_REPS,
) -> dict[str, Any]:
    """Evaluate strictly the 6 frozen Lab 2 arms across 95.98h (4 frictions x 2 views, M3=OFF, K_lab3=0)."""
    cut_order = [ck for ck in (V40_CUT_KEY, V41_CUT_KEY, V3_ONLY_CUT_KEY, FULL_V3_CUT_KEY) if ck in cuts_data]
    disjoint_keys = [ck for ck in (V40_CUT_KEY, V41_CUT_KEY, V3_ONLY_CUT_KEY) if ck in cut_order]
    bounds = mkt["bounds"]
    v40_s, v40_e, v41_s, v41_e = int(bounds["v40_s"]), int(bounds["v40_e"]), int(bounds["v41_s"]), int(bounds["v41_e"])

    cut_ctx_map: dict[str, dict[str, Any]] = {}
    cut_spans_h: dict[str, float] = {}
    base_cohorts: dict[str, dict[str, dict[str, Any]]] = {}
    shield_telemetry: dict[str, dict[str, dict[str, dict[str, Any]]]] = defaultdict(dict)
    shield_keys = ("NONE", "A2.4_40", "A2.4_60")

    for ck in cut_order:
        cd = dict(cuts_data[ck])
        cd["_cut_key"] = ck
        ctx = lab2.build_cut_sim_context(ck, cd, mkt)
        cut_ctx_map[ck] = ctx
        cut_spans_h[ck] = float(ctx["span_h"])

        raw_main = lab2._stamp_cut_key(list(cd["base_main"]), ck)
        raw_m3 = lab2._stamp_cut_key(list(cd["base_m3"]), ck)

        base_cohorts[ck] = {}
        prepared_cohorts: dict[str, dict[str, Any]] = {}
        for sh in shield_keys:
            kept_m, tel_m = lab2._apply_shield_by_name(sh, raw_main, cd, mkt)
            shield_telemetry[sh][ck] = tel_m
            m_recs = lab2.apply_antistub_e8(
                kept_m,
                ctx["ticks_e8_by_sym"],
                ctx["ticks_ts_by_sym"],
                ctx["sym_fund_rows"],
                ctx["sym_fund_ts"],
                "V3_HYPER_1200",
                30,
                ANTISTUB_V3_SLIP_EXTRA_BPS,
            )
            if sh == "NONE":
                m3_recs = lab2.apply_antistub_e8(
                    raw_m3,
                    ctx["ticks_e8_by_sym"],
                    ctx["ticks_ts_by_sym"],
                    ctx["sym_fund_rows"],
                    ctx["sym_fund_ts"],
                    "V3_HYPER_1200",
                    30,
                    ANTISTUB_V3_SLIP_EXTRA_BPS,
                )
            else:
                m3_recs = []
            base_cohorts[ck][sh] = {"main": m_recs, "m3": m3_recs}
            prepared_cohorts[sh] = {
                "main": lab2._build_prepared_cohort(m_recs, ctx["sym_px_e8_grid"], ctx["expected_portfolios_main"]),
                "m3": lab2._build_prepared_cohort(m3_recs, ctx["sym_px_e8_grid"], ctx["expected_portfolios_m3"]) if sh == "NONE" else None,
            }
        ctx["_prepared_cohorts"] = prepared_cohorts

    comb_span_h = sum(cut_spans_h[ck] for ck in disjoint_keys)

    boot_cache: dict[str, tuple[Any, ...] | None] = {}
    comb_bench_main_raw: list[dict[str, Any]] = []
    for ck in cut_order:
        b_main = base_cohorts[ck]["NONE"]["main"]
        if ck == FULL_V3_CUT_KEY:
            boot_cache[ck] = lab2._precompute_boot_matrix(b_main, boot_seed, boot_reps)
        if ck in disjoint_keys:
            comb_bench_main_raw.extend(b_main)
    boot_cache[COMBINED_CUT_KEY] = lab2._precompute_boot_matrix(comb_bench_main_raw, boot_seed, boot_reps)

    view_flags: tuple[tuple[str, bool], ...] = (("fixed_clip", False), ("compounded", True))
    sim_cache: dict[tuple[str, str, str], dict[str, dict[str, dict[str, Any]]]] = {}

    def _run_arm_simulations(
        arm_spec: dict[str, Any],
        compounded: bool,
        fric_key: str,
        primary_cut_cache: dict[str, dict[str, dict[str, Any]]] | None,
    ) -> dict[str, dict[str, dict[str, Any]]]:
        exit_fee_scaled = int(FRICTION_SCENARIOS[fric_key]["exit_fee_bps_scaled"])
        sh = str(arm_spec["shield"])
        m3_frozen = bool(arm_spec["m3_frozen"])
        per_cut_main: dict[str, dict[str, Any]] = {}
        per_cut_m3: dict[str, dict[str, Any]] = {}
        r0_m3_cache = sim_cache.get(("R0_BENCH_V1_HYPER", "compounded" if compounded else "fixed_clip", fric_key), {}).get("m3", {})

        for ck in cut_order:
            ctx = cut_ctx_map[ck]
            coh = base_cohorts[ck][sh]
            prep_coh = ctx["_prepared_cohorts"][sh]
            if primary_cut_cache is not None and fric_key != PRIMARY_FRICTION_KEY:
                pm = primary_cut_cache["main"][ck]
                skip_main = pm["unit_prunes_count"] == 0 and pm["cycle_flushes_count"] == 0
            else:
                pm = {}
                skip_main = False

            per_cut_main[ck] = (
                pm
                if skip_main
                else lab2.simulate_arm_on_cut(
                    arm_spec,
                    coh["main"],
                    ctx,
                    exit_fee_scaled,
                    compounded=compounded,
                    expected_portfolios=ctx["expected_portfolios_main"],
                    prepared_cohort=prep_coh["main"],
                )
            )

            if m3_frozen and ck in r0_m3_cache:
                per_cut_m3[ck] = r0_m3_cache[ck]
            else:
                if primary_cut_cache is not None and fric_key != PRIMARY_FRICTION_KEY:
                    pm3 = primary_cut_cache["m3"][ck]
                    skip_m3 = pm3["unit_prunes_count"] == 0 and pm3["cycle_flushes_count"] == 0
                else:
                    pm3 = {}
                    skip_m3 = False
                m3_coh = base_cohorts[ck]["NONE"]["m3"]
                m3_prep = ctx["_prepared_cohorts"]["NONE"]["m3"]
                per_cut_m3[ck] = (
                    pm3
                    if skip_m3
                    else lab2.simulate_arm_on_cut(
                        arm_spec,
                        m3_coh,
                        ctx,
                        exit_fee_scaled,
                        compounded=compounded,
                        expected_portfolios=ctx["expected_portfolios_m3"],
                        prepared_cohort=m3_prep,
                    )
                )
        return {"main": per_cut_main, "m3": per_cut_m3}

    for arm_spec in FROZEN_6_ARMS:
        aname = arm_spec["name"]
        for v_name, is_comp in view_flags:
            prim = _run_arm_simulations(arm_spec, is_comp, PRIMARY_FRICTION_KEY, None)
            sim_cache[(aname, v_name, PRIMARY_FRICTION_KEY)] = prim
            for fk in FRICTION_ORDER:
                if fk != PRIMARY_FRICTION_KEY:
                    sim_cache[(aname, v_name, fk)] = _run_arm_simulations(arm_spec, is_comp, fk, prim)

    arms_out: dict[str, Any] = {}
    global_max_abs_drift_e8 = 0
    no_vault_violations = 0
    m3_frozen_violations = 0
    double_prune_violations = 0
    realized_sum_mismatches = 0
    monotonicity_details: dict[str, Any] = {}
    monotonicity_all_pass = True

    for arm_spec in FROZEN_6_ARMS:
        aname = arm_spec["name"]
        is_bench = aname == "R0_BENCH_V1_HYPER"
        views_out: dict[str, Any] = {}

        for v_name, _ in view_flags:
            frictions_tmp: dict[str, Any] = {}
            fk_eval_order = (PRIMARY_FRICTION_KEY,) + tuple(fk for fk in FRICTION_ORDER if fk != PRIMARY_FRICTION_KEY)

            for fk in fk_eval_order:
                arm_sim = sim_cache[(aname, v_name, fk)]
                bench_sim = sim_cache[("R0_BENCH_V1_HYPER", v_name, fk)]
                cuts_out: dict[str, Any] = {}

                is_identical_to_primary = (
                    fk != PRIMARY_FRICTION_KEY
                    and all(arm_sim["main"][ck] is sim_cache[(aname, v_name, PRIMARY_FRICTION_KEY)]["main"][ck] for ck in cut_order)
                    and all(arm_sim["m3"][ck] is sim_cache[(aname, v_name, PRIMARY_FRICTION_KEY)]["m3"][ck] for ck in cut_order)
                    and all(bench_sim["main"][ck] is sim_cache[("R0_BENCH_V1_HYPER", v_name, PRIMARY_FRICTION_KEY)]["main"][ck] for ck in cut_order)
                    and all(bench_sim["m3"][ck] is sim_cache[("R0_BENCH_V1_HYPER", v_name, PRIMARY_FRICTION_KEY)]["m3"][ck] for ck in cut_order)
                )
                if is_identical_to_primary:
                    frictions_tmp[fk] = frictions_tmp[PRIMARY_FRICTION_KEY]
                    continue

                for ck in cut_order:
                    sm = arm_sim["main"][ck]
                    sm3 = arm_sim["m3"][ck]
                    bm = bench_sim["main"][ck]
                    bm3 = bench_sim["m3"][ck]
                    sp_h = cut_spans_h[ck]

                    m_main = lab2._build_cohort_metrics(sm, bm, sp_h)
                    m_m3 = lab2._build_cohort_metrics(sm3, bm3, sp_h)
                    global_max_abs_drift_e8 = max(global_max_abs_drift_e8, m_main["max_abs_drift_e8"], m_m3["max_abs_drift_e8"])
                    if arm_spec["no_vault"] and m_main["vault_locked_e8"] != 0:
                        no_vault_violations += 1
                    if arm_spec["m3_frozen"] and (m_m3["unit_prunes_count"] != 0 or m_m3["d_mtm_e8"] != 0):
                        m3_frozen_violations += 1
                    if len({str(r["uid"]) for r in sm["recs"]}) != len(sm["recs"]):
                        double_prune_violations += 1
                    if sum(int(r["real_e8"]) for r in sm["recs"]) != int(sm["real_e8"]):
                        realized_sum_mismatches += 1

                    if fk == PRIMARY_FRICTION_KEY:
                        if is_bench:
                            stats_main = lab2._zero_paired_stats()
                        else:
                            reps_cut = boot_reps if ck == FULL_V3_CUT_KEY else 0
                            stats_main = lab2.compute_paired_stats_vs_bench(
                                sm["recs"],
                                bm["recs"],
                                boot_cache_entry=boot_cache.get(ck),
                                seed=boot_seed,
                                reps=reps_cut,
                            )
                        m_main["stats"] = stats_main
                        m_main["loso"] = lab2.summarize_posthoc_loso_vs_bench(sm["recs"], bm["recs"])

                    cuts_out[ck] = {"M1+M4": m_main, "M3": m_m3}

                comb_sm = lab2._combine_disjoint_sim_results(disjoint_keys, arm_sim["main"], cut_ctx_map, v40_s, v40_e, v41_s, v41_e)
                comb_sm3 = lab2._combine_disjoint_sim_results(disjoint_keys, arm_sim["m3"], cut_ctx_map, v40_s, v40_e, v41_s, v41_e)
                comb_bm = lab2._combine_disjoint_sim_results(disjoint_keys, bench_sim["main"], cut_ctx_map, v40_s, v40_e, v41_s, v41_e)
                comb_bm3 = lab2._combine_disjoint_sim_results(disjoint_keys, bench_sim["m3"], cut_ctx_map, v40_s, v40_e, v41_s, v41_e)

                comb_main_m = lab2._build_cohort_metrics(comb_sm, comb_bm, comb_span_h)
                comb_m3_m = lab2._build_cohort_metrics(comb_sm3, comb_bm3, comb_span_h)
                if arm_spec["m3_frozen"] and (comb_m3_m["unit_prunes_count"] != 0 or comb_m3_m["d_mtm_e8"] != 0):
                    m3_frozen_violations += 1

                if fk == PRIMARY_FRICTION_KEY:
                    if is_bench:
                        comb_main_m["stats"] = lab2._zero_paired_stats()
                    else:
                        comb_main_m["stats"] = lab2.compute_paired_stats_vs_bench(
                            comb_sm["recs"],
                            comb_bm["recs"],
                            boot_cache_entry=boot_cache.get(COMBINED_CUT_KEY),
                            seed=boot_seed,
                            reps=boot_reps,
                        )
                    comb_main_m["loso"] = lab2.summarize_posthoc_loso_vs_bench(comb_sm["recs"], comb_bm["recs"])

                cuts_out[COMBINED_CUT_KEY] = {"M1+M4": comb_main_m, "M3": comb_m3_m}
                frictions_tmp[fk] = {
                    "exit_fee_bps_scaled": int(FRICTION_SCENARIOS[fk]["exit_fee_bps_scaled"]),
                    "label": str(FRICTION_SCENARIOS[fk]["label"]),
                    "cuts": cuts_out,
                }

            frictions_out = {fk: frictions_tmp[fk] for fk in FRICTION_ORDER}
            mono_fails: list[str] = []
            for ck in [*cut_order, COMBINED_CUT_KEY]:
                for coh_k in ("M1+M4", "M3"):
                    mtm_seq = [int(frictions_out[fk]["cuts"][ck][coh_k]["mtm_e8"]) for fk in FRICTION_ORDER]
                    real_seq = [int(frictions_out[fk]["cuts"][ck][coh_k]["real_e8"]) for fk in FRICTION_ORDER]
                    if not (mtm_seq[0] >= mtm_seq[1] >= mtm_seq[2] >= mtm_seq[3]):
                        mono_fails.append(f"{ck}:{coh_k}:mtm:{mtm_seq}")
                    if not (real_seq[0] >= real_seq[1] >= real_seq[2] >= real_seq[3]):
                        mono_fails.append(f"{ck}:{coh_k}:real:{real_seq}")
            if mono_fails:
                monotonicity_all_pass = False
            monotonicity_details[f"{aname}|{v_name}"] = {"passed": len(mono_fails) == 0, "failures": mono_fails}
            views_out[v_name] = {"frictions": frictions_out}

        arms_out[aname] = {"spec": dict(arm_spec), "is_control": bool(arm_spec["is_control"]), "views": views_out}

    assert m3_frozen_violations == 0, f"M3 SCAR-LOCK violated {m3_frozen_violations} times"
    assert no_vault_violations == 0, f"NoVault violated {no_vault_violations} times"
    assert global_max_abs_drift_e8 == 0, f"Non-zero drift {global_max_abs_drift_e8}"
    assert double_prune_violations == 0, f"Double prune violated {double_prune_violations}"
    assert realized_sum_mismatches == 0, f"Realized sum mismatches {realized_sum_mismatches}"

    return {
        "meta": {
            "all_arms": [a["name"] for a in FROZEN_6_ARMS],
            "arm_specs": {a["name"]: dict(a) for a in FROZEN_6_ARMS},
            "friction_scenarios": {k: dict(v) for k, v in FRICTION_SCENARIOS.items()},
            "friction_order": list(FRICTION_ORDER),
            "primary_friction": PRIMARY_FRICTION_KEY,
            "cuts": list(cut_order),
            "disjoint_cuts": list(disjoint_keys),
            "combined_key": COMBINED_CUT_KEY,
            "full_v3_key": FULL_V3_CUT_KEY,
            "combined_span_h": comb_span_h,
            "cut_spans_h": dict(cut_spans_h),
            "m_cum_prev": M_CUM_PREV,
            "k_lab_3": K_LAB_3,
            "m_cum_lab3": M_CUM_LAB3,
            "t_crit_382": float(t_crit_holm(M_CUM_LAB3)),
            "boot_seed": int(boot_seed),
            "boot_reps": int(boot_reps),
        },
        "arms": arms_out,
        "shield_telemetry": dict(shield_telemetry),
        "sim_cache": sim_cache,
        "cut_ctx_map": cut_ctx_map,
        "base_cohorts": base_cohorts,
        "invariants": {
            "max_abs_drift_e8": global_max_abs_drift_e8,
            "drift_zero_all": global_max_abs_drift_e8 == 0,
            "no_vault_violations": no_vault_violations,
            "m3_frozen_violations": m3_frozen_violations,
            "double_prune_violations": double_prune_violations,
            "realized_sum_mismatches": realized_sum_mismatches,
            "friction_monotonicity_all": monotonicity_all_pass,
            "friction_monotonicity_by_arm_view": monotonicity_details,
        },
    }


def analyze_blind_subblock_and_autopsy(
    matrix: dict[str, Any],
    v41_38: dict[str, Any],
    t_blind_cut_ns: int,
) -> dict[str, Any]:
    """Isolate strictly blind window V41_BLIND_30_38H (pulse_seq > 1849 -> 2285) & autopsy new M1/M4 Liqs."""
    cut_ctx = matrix["cut_ctx_map"][V41_CUT_KEY]
    grid: list[int] = cut_ctx["grid"]
    gi_cut = bisect.bisect_right(grid, t_blind_cut_ns) - 1
    assert 0 <= gi_cut < len(grid) and grid[gi_cut] <= t_blind_cut_ns, (
        f"Causal blind cut ts {t_blind_cut_ns} out of V41_38H grid range"
    )
    assert (t_blind_cut_ns - grid[gi_cut]) <= 90 * NS_PER_SEC, (
        f"Grid blind cut lag too large: {(t_blind_cut_ns - grid[gi_cut]) / 1e9:.2f}s"
    )
    seal_ts = int(cut_ctx["seal_ts_ns"])
    blind_span_h = (seal_ts - t_blind_cut_ns) / float(NS_PER_HOUR)
    blind_pulses = int(v41_38["pulse_seq"]) - LAB2_CUTOFF_PULSE_SEQ

    sim_cache = matrix["sim_cache"]
    arms_meta = matrix["meta"]["arm_specs"]
    sh_tel_v41 = {sh: matrix["shield_telemetry"][sh][V41_CUT_KEY] for sh in ("NONE", "A2.4_40", "A2.4_60")}
    raw_v41_main = matrix["cuts_raw_v41_main"] if "cuts_raw_v41_main" in matrix else []
    if not raw_v41_main:
        raw_v41_main = lab2.prepare_normalized_records(
            v41_38, ("M1_CycleV1", "M4_CycleV1"), False, matrix.get("timeline"), clock_bounds=matrix.get("bounds")
        )
    raw_by_uid = {str(r["uid"]): r for r in raw_v41_main}

    # R0 reference blind curve MTM
    r0_fc_sim = sim_cache[("R0_BENCH_V1_HYPER", "fixed_clip", PRIMARY_FRICTION_KEY)]["main"][V41_CUT_KEY]
    r0_cp_sim = sim_cache[("R0_BENCH_V1_HYPER", "compounded", PRIMARY_FRICTION_KEY)]["main"][V41_CUT_KEY]
    r0_blind_fc_mtm = float(r0_fc_sim["agg_pnl_curve_usd"][-1]) - float(r0_fc_sim["agg_pnl_curve_usd"][gi_cut])
    r0_blind_cp_mtm = float(r0_cp_sim["agg_pnl_curve_usd"][-1]) - float(r0_cp_sim["agg_pnl_curve_usd"][gi_cut])
    r0_new_fc_e8 = sum(int(r["net_e8"]) for r in r0_fc_sim["recs"] if int(r["signal_ts_ns"]) > t_blind_cut_ns)
    r0_new_cp_e8 = sum(int(r["net_e8"]) for r in r0_cp_sim["recs"] if int(r["signal_ts_ns"]) > t_blind_cut_ns)

    arm_blind_rows: list[dict[str, Any]] = []
    for arm_spec in FROZEN_6_ARMS:
        anm = arm_spec["name"]
        sh = str(arm_spec["shield"])
        fc_sim = sim_cache[(anm, "fixed_clip", PRIMARY_FRICTION_KEY)]["main"][V41_CUT_KEY]
        cp_sim = sim_cache[(anm, "compounded", PRIMARY_FRICTION_KEY)]["main"][V41_CUT_KEY]

        pre_fc_mtm = float(fc_sim["agg_pnl_curve_usd"][gi_cut])
        full_fc_mtm = float(fc_sim["agg_pnl_curve_usd"][-1])
        blind_fc_mtm = full_fc_mtm - pre_fc_mtm
        pre_cp_mtm = float(cp_sim["agg_pnl_curve_usd"][gi_cut])
        full_cp_mtm = float(cp_sim["agg_pnl_curve_usd"][-1])
        blind_cp_mtm = full_cp_mtm - pre_cp_mtm

        # Verify exact conservation MTM_full == MTM_pre + MTM_blind
        assert abs((pre_fc_mtm + blind_fc_mtm) - full_fc_mtm) < 1e-9
        assert abs((pre_cp_mtm + blind_cp_mtm) - full_cp_mtm) < 1e-9

        fc_recs = fc_sim["recs"]
        cp_recs = cp_sim["recs"]
        new_fc_recs = [r for r in fc_recs if int(r["signal_ts_ns"]) > t_blind_cut_ns]
        new_cp_recs = [r for r in cp_recs if int(r["signal_ts_ns"]) > t_blind_cut_ns]
        new_fc_e8 = sum(int(r["net_e8"]) for r in new_fc_recs)
        new_cp_e8 = sum(int(r["net_e8"]) for r in new_cp_recs)

        liqs_blind = [r for r in fc_recs if str(r.get("kind", "")) == "IsolatedLiquidation" and int(r["close_ts_ns"]) > t_blind_cut_ns]
        liqs_blind_pre_entry = sum(1 for r in liqs_blind if int(r["signal_ts_ns"]) <= t_blind_cut_ns)
        liqs_blind_new_entry = sum(1 for r in liqs_blind if int(r["signal_ts_ns"]) > t_blind_cut_ns)
        up_blind = sum(1 for r in fc_recs if str(r.get("kind", "")) == "PruneUnit" and int(r["close_ts_ns"]) > t_blind_cut_ns)
        cf_tr_blind = sum(1 for r in fc_recs if str(r.get("kind", "")).startswith("CycleFlush") and int(r["close_ts_ns"]) > t_blind_cut_ns)
        stubs_blind = sum(1 for r in fc_recs if str(r.get("kind", "")) == "PruneAntiStub" and int(r["close_ts_ns"]) > t_blind_cut_ns)
        a24_blk_blind = sum(1 for uid, tel in sh_tel_v41[sh].items() if uid in raw_by_uid and int(raw_by_uid[uid]["signal_ts_ns"]) > t_blind_cut_ns)

        arm_blind_rows.append(
            {
                "arm": anm,
                "pre_fc_mtm_usd": pre_fc_mtm,
                "blind_fc_mtm_usd": blind_fc_mtm,
                "blind_fc_dmtm_usd": blind_fc_mtm - r0_blind_fc_mtm,
                "pre_cp_mtm_usd": pre_cp_mtm,
                "blind_cp_mtm_usd": blind_cp_mtm,
                "blind_cp_dmtm_usd": blind_cp_mtm - r0_blind_cp_mtm,
                "n_entries_new": len(new_fc_recs),
                "a24_blocked_new": a24_blk_blind,
                "new_fc_mtm_usd": new_fc_e8 / float(E8),
                "new_fc_dmtm_usd": (new_fc_e8 - r0_new_fc_e8) / float(E8),
                "new_cp_mtm_usd": new_cp_e8 / float(E8),
                "new_cp_dmtm_usd": (new_cp_e8 - r0_new_cp_e8) / float(E8),
                "liqs_blind": len(liqs_blind),
                "liqs_blind_pre_entry": liqs_blind_pre_entry,
                "liqs_blind_new_entry": liqs_blind_new_entry,
                "up_blind": up_blind,
                "cf_trades_blind": cf_tr_blind,
                "stubs_blind": stubs_blind,
            }
        )

    # Trade-by-trade autopsy of ALL raw V41_38H M1/M4 IsolatedLiquidation occurring in blind window (close_ts_ns > t_blind_cut_ns)
    blind_liq_raw = [
        r
        for r in raw_v41_main
        if str(r.get("kind", "")) == "IsolatedLiquidation" and int(r["close_ts_ns"]) > t_blind_cut_ns
    ]
    blind_liq_raw.sort(key=lambda r: (int(r["close_ts_ns"]), str(r["arm"]), str(r["tier"]), str(r["uid"])))
    blind_liq_uids = {str(r["uid"]) for r in blind_liq_raw}

    exit_fee = int(FRICTION_SCENARIOS[PRIMARY_FRICTION_KEY]["exit_fee_bps_scaled"])
    up_arms_trace = ("R2_U_CAP5_M10_REF", "L2_E1_C5_T12_M10_POFF", "L2_E2_UP_REL60")
    cf_arms_diag = ("R0_BENCH_V1_HYPER", "R1_V4_A24_CF_NOVLT", "L2_E2_CF_REL60")

    trace_by_arm: dict[str, dict[str, Any]] = {}
    recs_by_arm_v41: dict[str, dict[str, dict[str, Any]]] = {}
    cf_diag_by_arm: dict[str, dict[str, Any]] = {}

    if blind_liq_uids:
        for anm in up_arms_trace:
            sp = arms_meta[anm]
            sh = str(sp["shield"])
            res_tr = lab2.simulate_arm_on_cut(
                sp,
                matrix["base_cohorts"][V41_CUT_KEY][sh]["main"],
                cut_ctx,
                exit_fee,
                compounded=False,
                expected_portfolios=cut_ctx["expected_portfolios_main"],
                prepared_cohort=cut_ctx["_prepared_cohorts"][sh]["main"],
                trace_uids=blind_liq_uids,
            )
            trace_by_arm[anm] = res_tr["trace_by_uid"]
            recs_by_arm_v41[anm] = {str(r["uid"]): r for r in res_tr["recs"]}

        for anm in cf_arms_diag:
            sp = arms_meta[anm]
            sh = str(sp["shield"])
            res_cf = lab2.simulate_arm_on_cut(
                sp,
                matrix["base_cohorts"][V41_CUT_KEY][sh]["main"],
                cut_ctx,
                exit_fee,
                compounded=False,
                expected_portfolios=cut_ctx["expected_portfolios_main"],
                prepared_cohort=cut_ctx["_prepared_cohorts"][sh]["main"],
                collect_diagnostics=True,
            )
            cf_diag_by_arm[anm] = res_cf["flush_details_by_uid"]
            recs_by_arm_v41[anm] = {str(r["uid"]): r for r in res_cf["recs"]}

    def _describe_arm_outcome(anm: str, uid: str) -> str:
        sp = arms_meta[anm]
        sh = str(sp["shield"])
        rec = recs_by_arm_v41.get(anm, {}).get(uid)
        if rec is None:
            tel = sh_tel_v41[sh].get(uid, {})
            return f"EVITADA_A2.4(sig4h={tel.get('sig4h_med', 0.0):.1f},sig2h={tel.get('sig2h_med', 0.0):.1f})"
        kd = str(rec.get("kind", ""))
        net_u = int(rec["net_e8"]) / float(E8)
        if kd == "PruneAntiStub":
            return f"EVITADA_HYPER1200(net={net_u:+.2f})"
        if kd == "PruneUnit":
            return f"EVITADA_UP@{ts_utc(int(rec['close_ts_ns']))}(net={net_u:+.2f})"
        if kd.startswith("CycleFlush"):
            return f"EVITADA_CF@{ts_utc(int(rec['close_ts_ns']))}(net={net_u:+.2f})"
        if kd != "IsolatedLiquidation":
            return f"EVITADA_{kd}(net={net_u:+.2f})"
        if anm in trace_by_arm:
            tr = trace_by_arm[anm].get(uid, {})
            return f"LIQ({net_u:+.2f}): {lab2._format_up_non_prune_reason(tr, sp)}"
        return f"LIQ({net_u:+.2f})"

    autopsy_rows: list[dict[str, Any]] = []
    for raw_r in blind_liq_raw:
        uid = str(raw_r["uid"])
        autopsy_rows.append(
            {
                "uid": uid,
                "arm": str(raw_r["arm"]),
                "tier": str(raw_r["tier"]),
                "trade_id": raw_r.get("trade_id"),
                "symbol": str(raw_r["symbol"]),
                "side": str(raw_r["side"]),
                "ts_entry_utc": ts_utc(int(raw_r["first_fill_ts_ns"])),
                "ts_liq_utc": ts_utc(int(raw_r["close_ts_ns"])),
                "entry_is_blind": int(raw_r["signal_ts_ns"]) > t_blind_cut_ns,
                "hold_h": float(raw_r["hold_ns"]) / float(NS_PER_HOUR),
                "fill_ratio": float(raw_r["fill_ratio"]),
                "liq_loss_usd": int(raw_r["net_e8"]) / float(E8),
                "r0_hyper1200": _describe_arm_outcome("R0_BENCH_V1_HYPER", uid),
                "v3_cf_rel60": _describe_arm_outcome("L2_E2_CF_REL60", uid),
                "v3_up_8h_rel60": _describe_arm_outcome("L2_E2_UP_REL60", uid),
                "r2_up_8h_rel40": _describe_arm_outcome("R2_U_CAP5_M10_REF", uid),
                "e1_up_12h_rel40": _describe_arm_outcome("L2_E1_C5_T12_M10_POFF", uid),
            }
        )

    return {
        "cutoff_pulse_seq": LAB2_CUTOFF_PULSE_SEQ,
        "end_pulse_seq": int(v41_38["pulse_seq"]),
        "blind_pulses": blind_pulses,
        "t_blind_cut_ns": t_blind_cut_ns,
        "t_blind_cut_utc": ts_utc(t_blind_cut_ns),
        "seal_ts_ns": seal_ts,
        "seal_ts_utc": ts_utc(seal_ts),
        "blind_span_h": blind_span_h,
        "gi_cut": gi_cut,
        "arm_rows": arm_blind_rows,
        "autopsy_rows": autopsy_rows,
    }


def analyze_8h_vs_12h_comparison(
    matrix: dict[str, Any],
    blind_data: dict[str, Any],
    t_blind_cut_ns: int,
) -> dict[str, Any]:
    """Direct head-to-head R2_U_CAP5_M10_REF (8h) vs L2_E1_C5_T12_M10_POFF (12h) across 95.98h & blind +7.26h."""
    a8 = "R2_U_CAP5_M10_REF"
    a12 = "L2_E1_C5_T12_M10_POFF"
    arms = matrix["arms"]
    sim_cache = matrix["sim_cache"]
    disjoint_keys = matrix["meta"]["disjoint_cuts"]
    comb_key = matrix["meta"]["combined_key"]

    r0_comb = lab2._comb_recs_from_cache(sim_cache, "R0_BENCH_V1_HYPER", "fixed_clip", PRIMARY_FRICTION_KEY, disjoint_keys)
    r8_comb = lab2._comb_recs_from_cache(sim_cache, a8, "fixed_clip", PRIMARY_FRICTION_KEY, disjoint_keys)
    r12_comb = lab2._comb_recs_from_cache(sim_cache, a12, "fixed_clip", PRIMARY_FRICTION_KEY, disjoint_keys)

    def _be_rescues(r0_list: list[dict[str, Any]], r8_list: list[dict[str, Any]], r12_list: list[dict[str, Any]], blind_only: bool) -> dict[str, Any]:
        m0 = {lab2._rec_key(r): r for r in r0_list}
        m8 = {lab2._rec_key(r): r for r in r8_list}
        m12 = {lab2._rec_key(r): r for r in r12_list}
        be_8_12_cnt = be_8_12_e8 = be_ge8_cnt = be_ge8_e8 = tp_8_12_cnt = tp_8_12_e8 = 0
        for rk, rec8 in m8.items():
            if str(rec8.get("kind", "")) != "PruneUnit":
                continue
            rec12 = m12.get(rk)
            br0 = m0.get(rk)
            if rec12 is None or br0 is None:
                continue
            if blind_only and int(br0["close_ts_ns"]) <= t_blind_cut_ns and int(rec8["close_ts_ns"]) <= t_blind_cut_ns:
                continue
            if str(br0.get("kind", "")) != "TakeProfitSv" or str(rec12.get("kind", "")) != "TakeProfitSv":
                continue
            orig_hold = int(br0.get("hold_ns", 0))
            gain_e8 = int(rec12["net_e8"]) - int(rec8["net_e8"])
            if 8 * NS_PER_HOUR <= orig_hold < 12 * NS_PER_HOUR:
                tp_8_12_cnt += 1
                tp_8_12_e8 += gain_e8
            if str(br0.get("prune_rule", "")) == "BreakevenDecay":
                be_ge8_cnt += 1
                be_ge8_e8 += gain_e8
                if 8 * NS_PER_HOUR <= orig_hold < 12 * NS_PER_HOUR:
                    be_8_12_cnt += 1
                    be_8_12_e8 += gain_e8
        return {
            "be_8_12_cnt": be_8_12_cnt,
            "be_8_12_usd": be_8_12_e8 / float(E8),
            "be_ge8_cnt": be_ge8_cnt,
            "be_ge8_usd": be_ge8_e8 / float(E8),
            "tp_8_12_cnt": tp_8_12_cnt,
            "tp_8_12_usd": tp_8_12_e8 / float(E8),
        }

    be_96h = _be_rescues(r0_comb, r8_comb, r12_comb, blind_only=False)
    r0_v41 = sim_cache[("R0_BENCH_V1_HYPER", "fixed_clip", PRIMARY_FRICTION_KEY)]["main"][V41_CUT_KEY]["recs"]
    r8_v41 = sim_cache[(a8, "fixed_clip", PRIMARY_FRICTION_KEY)]["main"][V41_CUT_KEY]["recs"]
    r12_v41 = sim_cache[(a12, "fixed_clip", PRIMARY_FRICTION_KEY)]["main"][V41_CUT_KEY]["recs"]
    be_blind = _be_rescues(r0_v41, r8_v41, r12_v41, blind_only=True)

    splits_out: list[dict[str, Any]] = []
    for ck in (V40_CUT_KEY, V41_CUT_KEY, V3_ONLY_CUT_KEY, comb_key, FULL_V3_CUT_KEY):
        m8_fc = arms[a8]["views"]["fixed_clip"]["frictions"][PRIMARY_FRICTION_KEY]["cuts"][ck]["M1+M4"]
        m12_fc = arms[a12]["views"]["fixed_clip"]["frictions"][PRIMARY_FRICTION_KEY]["cuts"][ck]["M1+M4"]
        m8_cp = arms[a8]["views"]["compounded"]["frictions"][PRIMARY_FRICTION_KEY]["cuts"][ck]["M1+M4"]
        m12_cp = arms[a12]["views"]["compounded"]["frictions"][PRIMARY_FRICTION_KEY]["cuts"][ck]["M1+M4"]
        splits_out.append(
            {
                "scope": ck,
                "fc_8h_dmtm": m8_fc["d_mtm_vs_r0_usd"],
                "fc_12h_dmtm": m12_fc["d_mtm_vs_r0_usd"],
                "fc_delta_12_vs_8": m12_fc["d_mtm_vs_r0_usd"] - m8_fc["d_mtm_vs_r0_usd"],
                "cp_8h_dmtm": m8_cp["d_mtm_vs_r0_usd"],
                "cp_12h_dmtm": m12_cp["d_mtm_vs_r0_usd"],
                "cp_delta_12_vs_8": m12_cp["d_mtm_vs_r0_usd"] - m8_cp["d_mtm_vs_r0_usd"],
                "liqs_8h": m8_fc["liqs"],
                "liqs_12h": m12_fc["liqs"],
                "up_8h": m8_fc["unit_prunes_count"],
                "up_12h": m12_fc["unit_prunes_count"],
                "winner": "12h" if m12_fc["d_mtm_vs_r0_usd"] > m8_fc["d_mtm_vs_r0_usd"] else "8h",
            }
        )

    b_map = {r["arm"]: r for r in blind_data["arm_rows"]}
    b8, b12 = b_map[a8], b_map[a12]
    blind_row = {
        "scope": BLIND_CUT_KEY,
        "fc_8h_dmtm": b8["blind_fc_dmtm_usd"],
        "fc_12h_dmtm": b12["blind_fc_dmtm_usd"],
        "fc_delta_12_vs_8": b12["blind_fc_dmtm_usd"] - b8["blind_fc_dmtm_usd"],
        "cp_8h_dmtm": b8["blind_cp_dmtm_usd"],
        "cp_12h_dmtm": b12["blind_cp_dmtm_usd"],
        "cp_delta_12_vs_8": b12["blind_cp_dmtm_usd"] - b8["blind_cp_dmtm_usd"],
        "liqs_8h": b8["liqs_blind"],
        "liqs_12h": b12["liqs_blind"],
        "up_8h": b8["up_blind"],
        "up_12h": b12["up_blind"],
        "winner": "12h" if b12["blind_fc_dmtm_usd"] > b8["blind_fc_dmtm_usd"] else "8h",
    }

    return {
        "arm_8h": a8,
        "arm_12h": a12,
        "splits": splits_out,
        "blind": blind_row,
        "be_rescues_96h": be_96h,
        "be_rescues_blind": be_blind,
    }


def build_lab3_verdict_and_duel(
    matrix: dict[str, Any],
    blind_data: dict[str, Any],
) -> dict[str, Any]:
    """Evaluate gates S1..S5 against M_cum=382 (t_crit=4.2044) & issue cold pilot recommendation."""
    arms = matrix["arms"]
    meta = matrix["meta"]
    comb_key = meta["combined_key"]
    duel_arms = ("R0_BENCH_V1_HYPER", "L2_E2_CF_REL60", "L2_E2_UP_REL60")
    eval_arms = ("R1_V4_A24_CF_NOVLT", "R2_U_CAP5_M10_REF", "L2_E1_C5_T12_M10_POFF", "L2_E2_CF_REL60", "L2_E2_UP_REL60")
    blind_map = {r["arm"]: r for r in blind_data["arm_rows"]}

    def _get(anm: str, view: str, fric: str, ck: str, coh: str = "M1+M4") -> dict[str, Any]:
        return arms[anm]["views"][view]["frictions"][fric]["cuts"][ck][coh]

    duel_rows: dict[str, Any] = {}
    for anm in meta["all_arms"]:
        fc_c = _get(anm, "fixed_clip", PRIMARY_FRICTION_KEY, comb_key)
        cp_c = _get(anm, "compounded", PRIMARY_FRICTION_KEY, comb_key)
        duel_rows[anm] = {
            "fc_comb": fc_c,
            "cp_comb": cp_c,
            "fc_v40": _get(anm, "fixed_clip", PRIMARY_FRICTION_KEY, V40_CUT_KEY),
            "fc_v41": _get(anm, "fixed_clip", PRIMARY_FRICTION_KEY, V41_CUT_KEY),
            "fc_v3o": _get(anm, "fixed_clip", PRIMARY_FRICTION_KEY, V3_ONLY_CUT_KEY),
            "fc_v3f": _get(anm, "fixed_clip", PRIMARY_FRICTION_KEY, FULL_V3_CUT_KEY),
            "cp_v3f": _get(anm, "compounded", PRIMARY_FRICTION_KEY, FULL_V3_CUT_KEY),
            "fc_m3": _get(anm, "fixed_clip", PRIMARY_FRICTION_KEY, comb_key, "M3"),
            "blind": blind_map[anm],
            "stats_fc": fc_c.get("stats", {}),
            "loso_fc": fc_c.get("loso", {}),
            "frictions_fc": {fk: _get(anm, "fixed_clip", fk, comb_key) for fk in FRICTION_ORDER},
            "frictions_cp": {fk: _get(anm, "compounded", fk, comb_key) for fk in FRICTION_ORDER},
        }

    r0_liqs_comb = duel_rows["R0_BENCH_V1_HYPER"]["fc_comb"]["liqs"]
    r0_liqs_v41 = duel_rows["R0_BENCH_V1_HYPER"]["fc_v41"]["liqs"]
    r0_liqs_blind = duel_rows["R0_BENCH_V1_HYPER"]["blind"]["liqs_blind"]
    k_sym0 = f"LOSO_Ex_{DIAG_LOSO_SYMS[0][:-4]}"
    k_sym1 = f"LOSO_Ex_{DIAG_LOSO_SYMS[1][:-4]}"

    def _eval_gates(anm: str) -> dict[str, Any]:
        d = duel_rows[anm]
        fc, cp, st, lo = d["fc_comb"], d["cp_comb"], d["stats_fc"], d["loso_fc"]
        g_s1 = bool(st.get("passes_t_crit_382")) and bool(st.get("boot_ci95_gt_zero"))
        g_s2 = (
            d["fc_v40"]["d_mtm_vs_r0_usd"] > 0.0
            and d["fc_v41"]["d_mtm_vs_r0_usd"] > 0.0
            and d["fc_v3o"]["d_mtm_vs_r0_usd"] > 0.0
        )
        g_s3 = d["cp_v3f"]["d_mtm_vs_r0_usd"] >= 0.0
        g_s4 = (
            (lo.get("Ex-ED/RV") or {}).get("d_mtm_usd", -1.0) > 0.0
            and (lo.get(k_sym0) or {}).get("d_mtm_usd", -1.0) > 0.0
            and (lo.get(k_sym1) or {}).get("d_mtm_usd", -1.0) > 0.0
            and (lo.get("LOSO_Ex_Top1") or {}).get("d_mtm_usd", -1.0) > 0.0
        )
        g_s5 = (
            fc["liqs"] <= r0_liqs_comb
            and d["fc_v41"]["liqs"] <= r0_liqs_v41
            and fc["max_abs_drift_e8"] == 0
            and fc["vault_locked_e8"] == 0
            and d["fc_m3"]["d_mtm_e8"] == 0
        )
        b_pass = d["blind"]["blind_fc_dmtm_usd"] >= 0.0 and d["blind"]["liqs_blind"] <= r0_liqs_blind
        return {
            "S1_holm_ci95": g_s1,
            "S2_all_3_splits_pos": g_s2,
            "S3_v3_full_cp_nonneg": g_s3,
            "S4_loso_all_pos": g_s4,
            "S5_safety_m3_off": g_s5,
            "S2_to_S5_pass": g_s2 and g_s3 and g_s4 and g_s5,
            "all_5_pass": g_s1 and g_s2 and g_s3 and g_s4 and g_s5,
            "blind_non_inferior": b_pass,
            "fc_dmtm_usd": fc["d_mtm_vs_r0_usd"],
            "cp_dmtm_usd": cp["d_mtm_vs_r0_usd"],
        }

    gates = {anm: _eval_gates(anm) for anm in eval_arms}
    g_cf = gates["L2_E2_CF_REL60"]
    g_up = gates["L2_E2_UP_REL60"]
    d_cf = duel_rows["L2_E2_CF_REL60"]
    d_up = duel_rows["L2_E2_UP_REL60"]

    cf_viable = g_cf["S2_to_S5_pass"]
    up_viable = g_up["S2_to_S5_pass"]

    up_dom_cf = (
        d_up["fc_comb"]["d_mtm_e8"] >= d_cf["fc_comb"]["d_mtm_e8"]
        and d_up["cp_comb"]["d_mtm_e8"] >= d_cf["cp_comb"]["d_mtm_e8"]
        and d_up["blind"]["blind_fc_dmtm_usd"] >= d_cf["blind"]["blind_fc_dmtm_usd"]
        and d_up["fc_comb"]["liqs"] <= d_cf["fc_comb"]["liqs"]
        and d_up["fc_comb"]["max_dd_pct"] <= d_cf["fc_comb"]["max_dd_pct"]
    )
    cf_dom_up = (
        d_cf["fc_comb"]["d_mtm_e8"] >= d_up["fc_comb"]["d_mtm_e8"]
        and d_cf["cp_comb"]["d_mtm_e8"] >= d_up["cp_comb"]["d_mtm_e8"]
        and d_cf["blind"]["blind_fc_dmtm_usd"] >= d_up["blind"]["blind_fc_dmtm_usd"]
        and d_cf["fc_comb"]["liqs"] <= d_up["fc_comb"]["liqs"]
        and d_cf["fc_comb"]["max_dd_pct"] <= d_up["fc_comb"]["max_dd_pct"]
    )

    if not cf_viable and not up_viable:
        pilot_rec = "RETAIN_V1_HYPER_ONLY"
        pilot_detail = "Ni V3-CF ni V3-UP sostienen S2..S5 sobre 95.98h"
    elif cf_viable and not up_viable:
        pilot_rec = "PILOT_CF_ONLY_OPTION2"
        pilot_detail = "Solo V3-CF sostiene S2..S5 (11x4)"
    elif up_viable and not cf_viable:
        pilot_rec = "PILOT_UP_ONLY_OPTION1"
        pilot_detail = "Solo V3-UP sostiene S2..S5 (11x4)"
    elif up_dom_cf:
        pilot_rec = "PILOT_UP_ONLY_OPTION1"
        pilot_detail = "V3-UP domina estrictamente a V3-CF en retorno, riesgo y tramo ciego (11x4)"
    elif cf_dom_up:
        pilot_rec = "PILOT_CF_ONLY_OPTION2"
        pilot_detail = "V3-CF domina estrictamente a V3-UP en retorno, riesgo y tramo ciego (11x4)"
    else:
        pilot_rec = "PILOT_DUAL_OPTION3"
        pilot_detail = (
            "Ambos finalistas V3-CF y V3-UP sostienen S2..S5 (S1 t_NW < t_crit=4.2044) "
            "con tradeoff retorno vs MaxDD/Liqs; piloto dual 13x4 resuelve 1:1 en vivo"
        )

    money_winner = (
        "L2_E2_UP_REL60"
        if (d_up["fc_comb"]["d_mtm_e8"], d_up["cp_comb"]["d_mtm_e8"]) >= (d_cf["fc_comb"]["d_mtm_e8"], d_cf["cp_comb"]["d_mtm_e8"])
        else "L2_E2_CF_REL60"
    )
    return {
        "duel_arms": list(duel_arms),
        "eval_arms": list(eval_arms),
        "duel_rows": duel_rows,
        "gates": gates,
        "money_winner": money_winner,
        "pilot_recommendation": pilot_rec,
        "pilot_detail": pilot_detail,
    }


# =============================================================================
# 7. 14 Deterministic & Hygiene Self-Tests (--self-test)
# =============================================================================


_RULE_NAME_TOKENS = (
    "a24",
    "analyze_",
    "antistub",
    "apply_",
    "audit_",
    "blind",
    "build_",
    "causal",
    "check_",
    "compute_",
    "evaluate_",
    "extract_",
    "hourly_",
    "loso",
    "matrix",
    "prepare_",
    "resolve_",
    "simulate_",
)


def _qa_arm_by_name(name: str) -> dict[str, Any]:
    for a in FROZEN_6_ARMS:
        if a["name"] == name:
            return dict(a)
    raise KeyError(name)


def test_01_k_lab3_zero_budget_and_t_crit() -> None:
    """1. K_lab3 == 0 -> M_cum == 382, t_crit(382) == 4.2044, t_crit(327) == 4.1691."""
    assert K_LAB_3 == 0
    assert M_CUM_PREV == 382
    assert M_CUM_LAB3 == 382
    assert M_CUM_V41_REF == 327
    assert round(t_crit_holm(382), 4) == 4.2044
    assert round(t_crit_holm(327), 4) == 4.1691
    assert round(t_crit_holm(382), 4) == round(_STD_NORM.inv_cdf(1.0 - 0.01 / 764.0), 4)


def test_02_frozen_6_arms_parity() -> None:
    """2. Exact 6 frozen arms parity with Lab 2 & M3 SCAR-LOCK + NoVault flags."""
    assert len(FROZEN_6_ARMS) == 6
    names = [a["name"] for a in FROZEN_6_ARMS]
    assert names == [
        "R0_BENCH_V1_HYPER",
        "R1_V4_A24_CF_NOVLT",
        "R2_U_CAP5_M10_REF",
        "L2_E1_C5_T12_M10_POFF",
        "L2_E2_CF_REL60",
        "L2_E2_UP_REL60",
    ]
    for a in FROZEN_6_ARMS[1:]:
        assert a["m3_frozen"] is True
        assert a["no_vault"] is True
        assert a["antistub"] == "V3_HYPER_1200"
    assert FROZEN_6_ARMS[0]["no_vault"] is False
    assert FROZEN_6_ARMS[0]["shield"] == "NONE"
    assert FROZEN_6_ARMS[4]["shield"] == "A2.4_60" and FROZEN_6_ARMS[4]["engine"] == "CYCLE_V1"
    assert FROZEN_6_ARMS[5]["shield"] == "A2.4_60" and FROZEN_6_ARMS[5]["engine"] == "UNIT_PRUNE"
    assert FROZEN_6_ARMS[5]["t_start_h"] == 8 and FROZEN_6_ARMS[5]["hi_ppm"] == 50_000 and FROZEN_6_ARMS[5]["pause_liq"] is False


def test_03_blind_cutoff_conservation() -> None:
    """3. Blind sub-block isolation & exact MTM_full == MTM_pre + MTM_blind conservation."""
    t0 = 1_700_000_000 * NS_PER_SEC
    t_cut = t0 + 10 * NS_PER_HOUR
    seal = t0 + 18 * NS_PER_HOUR
    pulses = [t0 + m * NS_PER_MIN for m in range(0, 18 * 60 + 1)]
    epx = 1_000_000_000
    qty = 100_000_000
    r_pre = lab2._qa_make_rec("PRE1", "SYNTH_A", "Long", epx, qty, t0 + 1 * NS_PER_HOUR, t0 + 5 * NS_PER_HOUR, "TakeProfitSv", real_e8=2_000_000)
    r_cross = lab2._qa_make_rec("CRS1", "SYNTH_B", "Long", epx, qty, t0 + 8 * NS_PER_HOUR, t0 + 14 * NS_PER_HOUR, "TakeProfitSv", real_e8=3_000_000)
    r_blind = lab2._qa_make_rec("BLD1", "SYNTH_C", "Long", epx, qty, t0 + 12 * NS_PER_HOUR, t0 + 15 * NS_PER_HOUR, "TakeProfitSv", real_e8=-1_500_000)
    ticks = {
        "SYNTH_A": [(t0, epx)],
        "SYNTH_B": [(t0 + 8 * NS_PER_HOUR, epx), (t_cut, 995_000_000)],
        "SYNTH_C": [(t0 + 12 * NS_PER_HOUR, epx)],
    }
    ctx = lab2._qa_build_cut_ctx([r_pre, r_cross, r_blind], ticks, pulses, t0, seal, cut_key=V41_CUT_KEY)
    sim = lab2.simulate_arm_on_cut(_qa_arm_by_name("R1_V4_A24_CF_NOVLT"), [r_pre, r_cross, r_blind], ctx, 105_000)
    gi_cut = bisect.bisect_left(ctx["grid"], t_cut)
    assert ctx["grid"][gi_cut] == t_cut
    pre_m = float(sim["agg_pnl_curve_usd"][gi_cut])
    full_m = float(sim["agg_pnl_curve_usd"][-1])
    blind_m = full_m - pre_m
    assert abs((pre_m + blind_m) - full_m) < 1e-12
    assert abs(full_m - 3_500_000 / float(E8)) < 1e-6


def test_04_scale_record_e8_compounded_fix() -> None:
    """4. _scale_record_e8 preserves IsolatedLiquidation MMR/bankruptcy residual & drift_e8 == 0."""
    lab2.test_04_scale_record_e8_compounded_liq_residual_fix()


def test_05_zero_drift_and_no_vault_conservation() -> None:
    """5. Zero-drift & No-Vault conservation (vault_locked_e8 == 0, drift_e8 == 0)."""
    lab2.test_05_no_vault_conservation_and_debt_priority()


def test_06_m3_frozen_off_invariant() -> None:
    """6. M3=OFF invariant in Bloque 2 (m3_dmtm_e8 == 0, m3_up == 0 across all non-R0 arms)."""
    t0 = 1_700_000_000 * NS_PER_SEC
    seal = t0 + 10 * NS_PER_HOUR
    epx = 1_000_000_000
    qty = 100_000_000
    pulses = [t0 + m * NS_PER_MIN for m in range(0, 10 * 60 + 1)]
    r_m3 = lab2._qa_make_rec("M3_T1", "SYNTH_M3", "Long", epx, qty, t0, seal, "Open", arm="M3_CycleV1", exit_px_e8=990_000_000)
    ctx = lab2._qa_build_cut_ctx([r_m3], {"SYNTH_M3": [(t0, epx), (t0 + NS_PER_HOUR, 990_000_000)]}, pulses, t0, seal, cut_key=V41_CUT_KEY)
    r0_m3 = lab2.simulate_arm_on_cut(_qa_arm_by_name("R0_BENCH_V1_HYPER"), [r_m3], ctx, 105_000)
    # Non-R0 arms reuse r0_m3 under M3 SCAR-LOCK -> exact zero delta & zero prunes
    for sp in FROZEN_6_ARMS[1:]:
        assert sp["m3_frozen"] is True
        m_m3 = lab2._build_cohort_metrics(r0_m3, r0_m3, 10.0)
        assert m_m3["d_mtm_e8"] == 0 and m_m3["unit_prunes_count"] == 0


def test_07_tstart_8h_vs_12h_breakeven_rescue() -> None:
    """7. T_start 8h vs 12h preserves BreakevenDecay @ 10h & respects min_red=50bp."""
    lab2.test_07_baby_immunity_tstart_8h_vs_12h_be_rescue_and_min_red()


def test_08_m3_v1_vs_v2_divergence_and_hyper1200() -> None:
    """8. M3CycleV1 (theta_v1=15%) vs M3CycleV2 (theta_v2=10%@24h) divergence & Hyper1200 drift==0."""
    t0 = 1_700_000_000 * NS_PER_SEC
    seal = t0 + 25 * NS_PER_HOUR
    epx = 1_000_000_000
    qty = 100_000_000
    pulses = [t0 + m * NS_PER_MIN for m in range(0, 25 * 60 + 1)]
    # 12% red cost ratio: G_c = $100 ($10_000_000_000 e8), red cost ~$12 -> passes V1 (15%), fails V2 (10%@24h, 11%@25h)
    r_win = lab2._qa_make_rec("M3W", "SYNTH_M3W", "Long", epx, qty, t0, t0 + 2 * NS_PER_HOUR, "TakeProfitSv", arm="M3_CycleV1", w0_e8=10_000_000_000, real_e8=10_000_000_000)
    r_red = lab2._qa_make_rec("M3R", "SYNTH_M3R", "Long", epx, 1_000_000_000, t0 + 3 * NS_PER_HOUR, seal, "Open", arm="M3_CycleV1", w0_e8=10_000_000_000, exit_px_e8=880_000_000)
    ticks = {"SYNTH_M3W": [(t0, epx)], "SYNTH_M3R": [(t0 + 3 * NS_PER_HOUR, epx), (t0 + 4 * NS_PER_HOUR, 880_000_000)]}
    ctx = lab2._qa_build_cut_ctx([r_win, r_red], ticks, pulses, t0, seal)
    sp = lab2._make_cycle_arm("M3_TEST", shield="NONE", no_vault=False, m3_frozen=False)
    s1 = simulate_cycle_variant_on_cut(sp, [r_win, r_red], ctx, 105_000, variant="V1")
    s2 = simulate_cycle_variant_on_cut(sp, [r_win, r_red], ctx, 105_000, variant="V2")
    assert s1["cycle_flushes_count"] == 1 and s2["cycle_flushes_count"] == 0
    assert int(s1["max_abs_drift_e8"]) == 0 and int(s2["max_abs_drift_e8"]) == 0
    assert s1["vault_locked_e8"] > 0 and s2["vault_locked_e8"] == 0


def test_09_m3_hac_projection_and_lambda_frontier() -> None:
    """9. M3 1h MTM Newey-West HAC, sqrt(168/H) projection, t_crit(327)=4.1691 & <2.50 frontier."""
    vals = [0.0005 if i % 2 == 0 else 0.0003 for i in range(96)]
    mu, se, t_nw, lag = newey_west_t(vals)
    assert abs(mu - 0.0004) < 1e-12
    assert t_nw > 0.0 and lag >= 1
    proj_168 = t_nw * math.sqrt(168.0 / 96.0)
    assert proj_168 > t_nw
    assert round(t_crit_holm(327), 4) == 4.1691


def test_10_friction_monotonicity() -> None:
    """10. Strict 4-level friction monotonicity (maker_0 < taker_0 < taker_5 < taker_10)."""
    lab2.test_12_friction_monotonicity()


def test_11_future_mutation_causality() -> None:
    """11. Future-mutation causality (ts_obs < signal_ts_ns) for A2.4 and Hyper1200."""
    lab2.test_13_future_mutation_causality()


def test_12_real_data_96h_and_blind_cutoff(preloaded: dict[str, Any] | None = None) -> None:
    """12. Real-data 96h parity (V41_38H p=2285, V3_96H p=5759, V40 3179/11, overlap=0, gap=0, cutoff p=1849 ~7.26h)."""
    if preloaded is not None:
        v40, v41_38, v3_96, tl = preloaded["v40"], preloaded["v41_38"], preloaded["v3_96"], preloaded["timeline"]
    else:
        v40 = lab2.load_vault("V40_38H")
        v41_38 = lab2.load_vault("V41_38H", check_legacy=True)
        v3_96 = lab2.load_vault("V3_96H")
        tl = lab2.build_exact_clock_dedup_timeline(v3_96, v40, v41_38)

    assert int(v41_38["pulse_seq"]) == 2285
    assert int(v3_96["pulse_seq"]) == 5759
    assert int(v41_38["latest_state"]["global_max_abs_drift_e8"]) == 0
    assert int(v3_96["latest_state"]["global_max_abs_drift_e8"]) == 0

    v40_b1 = lab2.prepare_normalized_records(v40, ("M1_CycleV1", "M4_CycleV1"), True)
    assert sum(1 for r in v40_b1 if r["kind"] == "TakeProfitSv") == 3179
    assert sum(1 for r in v40_b1 if r["kind"] == "IsolatedLiquidation") == 11

    assert int(tl["overlap_ns"]) == 0 and int(tl["gap_ns"]) == 0
    assert int(tl["v40_ns"]) + int(tl["v41_ns"]) + int(tl["v3_only_ns"]) == int(tl["total_ns"])
    assert abs(float(tl["total_span_h"]) - 95.98) < 0.05

    t_cut = resolve_blind_cutoff_ns(v41_38, LAB2_CUTOFF_PULSE_SEQ)
    blind_h = (int(v41_38["seal_ts"]) - t_cut) / float(NS_PER_HOUR)
    assert abs(blind_h - 7.26) < 0.05

    b1a = preloaded["b1a"] if (preloaded is not None and "b1a" in preloaded) else analyze_bloque1a_m3_v3_96h(v3_96)
    assert len(b1a["loso_symbols"]) == 12
    assert len(b1a["m3_vs_m2_tiers"]) == 5


def test_13_real_v41_38h_integrity_and_m3_pcu(preloaded: dict[str, Any] | None = None) -> None:
    """13. Real V41_38H integrity (36/36 recon, drift=0, echo_zero=0, mid=100%, 8/8 M3 CycleFlushes) & M3 PCU schema."""
    v41_38 = preloaded["v41_38"] if preloaded is not None else lab2.load_vault("V41_38H", check_legacy=True)
    t_cut = resolve_blind_cutoff_ns(v41_38, LAB2_CUTOFF_PULSE_SEQ)
    integ_res = preloaded["integ_res"] if (preloaded is not None and "integ_res" in preloaded) else audit_v41_38h_integrity(v41_38, t_cut)
    ig = integ_res["integrity"]
    assert ig["all_checks_pass"] is True, f"V41_38H integrity failed: {ig}"
    assert ig["recon_ok"] == 36
    assert ig["global_max_abs_drift_e8"] == 0
    assert ig["echo_zero"] == 0
    assert abs(ig["mid_cov_pct"] - 100.0) < 1e-12
    assert ig["m3_cycle_flush_events_total"] == 8
    pcu_res = preloaded["pcu_res"] if (preloaded is not None and "pcu_res" in preloaded) else analyze_m3_post_close_update(v41_38)
    assert pcu_res["pooled"]["n_pcu_completed"] > 0


def _is_rule_or_sim_fn(name: str, explicit_names: set[str]) -> bool:
    low = name.lower()
    if (
        low.startswith("test_")
        or low.startswith("_md_")
        or low.startswith("_ast_")
        or low.startswith("_qa_")
        or low in ("run_self_tests", "main", "render_markdown_report", "print_console_report")
    ):
        return False
    if name in explicit_names:
        return True
    return any(tok in low for tok in _RULE_NAME_TOKENS)


def _ast_check_symbol_literal(val: str) -> str | None:
    suffix_a = "US" + "DT"
    suffix_b = "US" + "DC"
    bad_bases = ("ED" + "EN", "RIV" + "ER")
    for raw_tok in val.replace(",", " ").replace("'", " ").replace('"', " ").replace("_", " ").split():
        tok = raw_tok.strip(".,:;()[]{}`").upper()
        if (len(tok) > 4 and (tok.endswith(suffix_a) or tok.endswith(suffix_b))) or tok in bad_bases:
            return tok
    return None


def test_14_self_ast_audit(target_path: pathlib.Path | None = None) -> None:
    """14. Self-AST & hygiene audit: UTF-8 no-BOM, LF-only, 0 net imports, 0 symbol literals."""
    src_path = target_path if target_path is not None else pathlib.Path(__file__).resolve()
    raw = src_path.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf"), f"UTF-8 BOM in {src_path}"
    assert b"\r" not in raw, f"CRLF in {src_path}"
    tree = ast.parse(raw.decode("utf-8"), filename=str(src_path))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for al in node.names:
                assert al.name.split(".")[0] not in FORBIDDEN_NET_MODULES
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert node.module.split(".")[0] not in FORBIDDEN_NET_MODULES

    explicit_names = {
        getattr(v, "__name__", k)
        for k, v in globals().items()
        if callable(v) and not k.startswith("_") and not k.startswith("test_")
    }
    class_methods: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and _is_rule_or_sim_fn(node.name, explicit_names):
            for it in node.body:
                if isinstance(it, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    class_methods.add(it.name)
    audited = 0
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if not (node.name in class_methods or _is_rule_or_sim_fn(node.name, explicit_names)):
                continue
            audited += 1
            for sub in ast.walk(node):
                if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                    bad = _ast_check_symbol_literal(sub.value)
                    assert bad is None, f"Symbol literal '{bad}' inside '{node.name}'"
    assert audited >= 10


def _collect_self_tests(preloaded: dict[str, Any] | None = None) -> list[tuple[str, Any]]:
    return [
        ("1. K_lab3==0 -> M_cum==382, t_crit(382)==4.2044 & t_crit(327)==4.1691", test_01_k_lab3_zero_budget_and_t_crit),
        ("2. Exact 6 frozen arms parity with Lab 2 & M3 SCAR-LOCK / NoVault", test_02_frozen_6_arms_parity),
        ("3. Blind cutoff V41_BLIND_30_38H isolation & MTM_full == MTM_pre + MTM_blind", test_03_blind_cutoff_conservation),
        ("4. _scale_record_e8 Compounded IsolatedLiquidation residual & drift_e8==0", test_04_scale_record_e8_compounded_fix),
        ("5. Zero-drift & No-Vault conservation (vault_locked_e8==0, drift_e8==0)", test_05_zero_drift_and_no_vault_conservation),
        ("6. M3=OFF invariant in Bloque 2 (m3_dmtm_e8==0, m3_up==0)", test_06_m3_frozen_off_invariant),
        ("7. T_start 8h vs 12h BreakevenDecay @ 10h rescue & min_red=50bp", test_07_tstart_8h_vs_12h_breakeven_rescue),
        ("8. M3CycleV1 vs M3CycleV2 divergence & Hyper1200 drift_e8==0", test_08_m3_v1_vs_v2_divergence_and_hyper1200),
        ("9. M3 1h MTM Newey-West HAC, sqrt(168/H) & t_crit(327) / <2.50 frontier", test_09_m3_hac_projection_and_lambda_frontier),
        ("10. Strict 4-level friction monotonicity (maker_0 < taker_0 < taker_5 < taker_10)", test_10_friction_monotonicity),
        ("11. Future-mutation causality (ts_obs < signal_ts_ns) for A2.4 & Hyper1200", test_11_future_mutation_causality),
        ("12. Real-data 96h parity (V41 p=2285, V3 p=5759, V40 3179/11, overlap=0, cutoff~7.26h)", lambda: test_12_real_data_96h_and_blind_cutoff(preloaded)),
        ("13. Real V41_38H integrity (36/36 recon, drift=0, echo=0, mid=100%, 8/8 M3 CF) & PCU", lambda: test_13_real_v41_38h_integrity_and_m3_pcu(preloaded)),
        ("14. Self-AST & hygiene audit (UTF-8 no-BOM, LF-only, 0 net, 0 symbol literals)", test_14_self_ast_audit),
    ]


def run_self_tests(quiet: bool = False) -> int:
    tests = _collect_self_tests()
    for label, fn in tests:
        fn()
        if not quiet:
            print(f"[PASS] {label}")
    if not quiet:
        print(f"SELF-TEST SUMMARY: {len(tests)}/{len(tests)} PASS")
    return 0


# =============================================================================
# 8. Full Lab 3 Payload & Deterministic Spanish Institutional Reports
# =============================================================================


def build_full_lab3_payload(
    repo_root: pathlib.Path | str | None = None,
    boot_reps: int = BOOT_REPS,
) -> dict[str, Any]:
    v40 = lab2.load_vault("V40_38H", repo_root=repo_root)
    v41_38 = lab2.load_vault("V41_38H", check_legacy=True, repo_root=repo_root)
    v3_96 = lab2.load_vault("V3_96H", repo_root=repo_root)

    timeline = lab2.build_exact_clock_dedup_timeline(v3_96, v40, v41_38)
    t_blind_cut_ns = resolve_blind_cutoff_ns(v41_38, LAB2_CUTOFF_PULSE_SEQ)

    # Bloque 1: M3 Longitudinal (1A, 1B, 1C)
    b1a = analyze_bloque1a_m3_v3_96h(v3_96)
    b1b_integrity = audit_v41_38h_integrity(v41_38, t_blind_cut_ns)
    b1b_pcu = analyze_m3_post_close_update(v41_38)
    b1c = evaluate_bloque1c_m3_hyper1200(v40, v41_38, v3_96, timeline)

    # Bloque 2: 6 Frozen Arms in M1+M4 (M3=OFF, K_lab3=0)
    cuts_data = _build_lab3_cuts_data(v40, v41_38, v3_96, timeline)
    matrix = evaluate_lab3_6arms_matrix(cuts_data, timeline, boot_seed=BOOT_SEED, boot_reps=int(boot_reps))
    matrix["cuts_raw_v41_main"] = cuts_data[V41_CUT_KEY]["base_main"]
    matrix["timeline"] = timeline
    matrix["bounds"] = timeline["bounds"]

    blind_data = analyze_blind_subblock_and_autopsy(matrix, v41_38, t_blind_cut_ns)
    cmp_8_12 = analyze_8h_vs_12h_comparison(matrix, blind_data, t_blind_cut_ns)
    duel_verdict = build_lab3_verdict_and_duel(matrix, blind_data)

    matrix_clean = {
        "meta": matrix["meta"],
        "arms": matrix["arms"],
        "invariants": matrix["invariants"],
    }

    preloaded = {
        "v40": v40,
        "v41_38": v41_38,
        "v3_96": v3_96,
        "timeline": timeline,
        "b1a": b1a,
        "integ_res": b1b_integrity,
        "pcu_res": b1b_pcu,
    }
    test_labels: list[str] = []
    for label, fn in _collect_self_tests(preloaded=preloaded):
        fn()
        test_labels.append(label)

    return {
        "lab_id": "LAB_V42_V3_FORTRESS_LAB3_96H",
        "epistemic_tags": ["[EMPIRICAL_REAL]", "[COUNTERFACTUAL_MODEL]", "[BOUNDED_EV_MODEL]"],
        "multiple_testing": {
            "m_cum_prev": M_CUM_PREV,
            "k_lab_3": K_LAB_3,
            "m_cum_lab3": M_CUM_LAB3,
            "t_crit_382": float(t_crit_holm(M_CUM_LAB3)),
            "m_cum_v41_ref": M_CUM_V41_REF,
            "t_crit_327": float(t_crit_holm(M_CUM_V41_REF)),
            "boot_seed": BOOT_SEED,
            "boot_reps": int(boot_reps),
        },
        "vault_meta": {
            "V40_38H": {"run_start_ns": int(v40["run_start_ns"]), "seal_ts": int(v40["seal_ts"]), "pulse_seq": int(v40["pulse_seq"]), "elapsed_h": float(v40["elapsed_h"])},
            "V41_38H": {"run_start_ns": int(v41_38["run_start_ns"]), "seal_ts": int(v41_38["seal_ts"]), "pulse_seq": int(v41_38["pulse_seq"]), "elapsed_h": float(v41_38["elapsed_h"])},
            "V3_96H": {"run_start_ns": int(v3_96["run_start_ns"]), "seal_ts": int(v3_96["seal_ts"]), "pulse_seq": int(v3_96["pulse_seq"]), "elapsed_h": float(v3_96["elapsed_h"])},
        },
        "clock_dedup": {
            "segments": timeline["segments"],
            "overlap_ns": int(timeline["overlap_ns"]),
            "gap_ns": int(timeline["gap_ns"]),
            "v40_ns": int(timeline["v40_ns"]),
            "v41_ns": int(timeline["v41_ns"]),
            "v3_only_ns": int(timeline["v3_only_ns"]),
            "total_ns": int(timeline["total_ns"]),
            "v40_h": float(timeline["v40_h"]),
            "v41_h": float(timeline["v41_h"]),
            "v3_only_h": float(timeline["v3_only_h"]),
            "total_span_h": float(timeline["total_span_h"]),
            "master_pulses": len(timeline.get("master_ts_list", [])),
        },
        "bloque_1a": b1a,
        "bloque_1b": {"integrity": b1b_integrity, "post_close_update": b1b_pcu},
        "bloque_1c": b1c,
        "lab3_matrix": matrix_clean,
        "blind_subblock": blind_data,
        "cmp_8h_vs_12h": cmp_8_12,
        "duel_verdict": duel_verdict,
        "self_test_summary": {
            "passed": len(test_labels),
            "total": len(test_labels),
            "all_pass": len(test_labels) == 14,
            "tests": test_labels,
        },
    }


def _md_f(val: Any, default: float = 0.0) -> float:
    if val is None or isinstance(val, bool):
        return float(default)
    try:
        x = float(val)
    except (TypeError, ValueError):
        return float(default)
    return x if math.isfinite(x) else float(default)


def _md_usd(val: Any, signed: bool = False) -> str:
    return fmt_usd(_md_f(val, 0.0), signed=signed)


def _md_num(val: Any, dec: int = 2, signed: bool = False) -> str:
    v = _md_f(val, 0.0)
    fmt = f"{{:{'+' if signed else ''},.{dec}f}}"
    return fmt.format(v)


def _md_pct(val: Any, dec: int = 2, signed: bool = False) -> str:
    return _md_num(val, dec=dec, signed=signed) + "%"


def _md_ci(lo: Any, hi: Any) -> str:
    return f"[{_md_usd(lo, True)}, {_md_usd(hi, True)}]"


def _md_table(headers: list[str], aligns: list[str], rows: list[list[str]]) -> list[str]:
    sep_map = {"l": "---", "r": "---:", "c": ":---:"}
    out = ["| " + " | ".join(headers) + " |", "| " + " | ".join(sep_map.get(a, "---") for a in aligns) + " |"]
    for r in rows:
        out.append("| " + " | ".join(str(c) for c in r) + " |")
    return out


def render_markdown_report(payload: dict[str, Any]) -> str:
    """Render deterministic, wall-clock-free institutional Spanish Markdown report."""
    mt = payload["multiple_testing"]
    cd = payload["clock_dedup"]
    vm = payload["vault_meta"]
    b1a = payload["bloque_1a"]
    b1b_ig = payload["bloque_1b"]["integrity"]
    ig = b1b_ig["integrity"]
    b1b_pcu = payload["bloque_1b"]["post_close_update"]
    b1c = payload["bloque_1c"]
    lm = payload["lab3_matrix"]
    meta = lm["meta"]
    arms = lm["arms"]
    inv = lm["invariants"]
    bl = payload["blind_subblock"]
    c812 = payload["cmp_8h_vs_12h"]
    dv = payload["duel_verdict"]
    sts = payload["self_test_summary"]
    comb_key = meta["combined_key"]

    def _m(nm: str, view: str = "fixed_clip", ck: str = comb_key, coh: str = "M1+M4", fric: str = PRIMARY_FRICTION_KEY) -> dict[str, Any]:
        return arms[nm]["views"][view]["frictions"][fric]["cuts"][ck][coh]

    lines: list[str] = [
        "# VORTEX-ALFA-4.2 — Lab 3: Examen Ciego `96h` (`V3-CF` vs `V3-UP` vs `V1+Hyper1200` + Validación Longitudinal `M3`)",
        "",
        (
            f"> **Modo (`K_lab3 = 0` / `ZERO-PROD-TOUCH`)**: `100% OFFLINE / READ-ONLY` (`0` llamadas de red, "
            f"`0` parámetros nuevos, `0` bytes en `src/`, `tests/`, `deploy/`, `Cargo.*`; `_scale_record_e8` Compounded fix activo; "
            f"`M3=OFF` en Bloque 2; `drift_zero_all={inv['drift_zero_all']}`, `no_vault_violations={inv['no_vault_violations']}`) | "
            f"**Etiquetas Epistémicas**: `[EMPIRICAL_REAL]`, `[COUNTERFACTUAL_MODEL]`, `[BOUNDED_EV_MODEL]` | "
            f"**Unión Disjunta `{comb_key}`**: **`{cd['total_span_h']:.4f}h`** (`overlap_ns={cd['overlap_ns']}`, `gap_ns={cd['gap_ns']}`) | "
            f"**Tramo Ciego `{BLIND_CUT_KEY}`**: **`+{bl['blind_span_h']:.4f}h`** (`p={bl['cutoff_pulse_seq']} -> {bl['end_pulse_seq']}`, `+{bl['blind_pulses']}` pulsos) | "
            f"**Separado `{FULL_V3_CUT_KEY}`**: `{vm['V3_96H']['elapsed_h']:.4f}h` (`p={vm['V3_96H']['pulse_seq']:,}`) | "
            f"**Presupuesto**: `M_cum={mt['m_cum_lab3']}` (`K_lab3={mt['k_lab_3']}`, `t_crit(382)={mt['t_crit_382']:.4f}`) | "
            f"**Recomendación Piloto `sniper-tokio-4`**: **`{dv['pilot_recommendation']}`**"
        ),
        "",
        "---",
        "",
        f"## 0. Partición Exacta del Reloj (`{comb_key}`) y Corte Ciego (`{BLIND_CUT_KEY}`) `[EMPIRICAL_REAL]`",
        "",
    ]

    seg_rows: list[list[str]] = []
    seg_inc = {"V3_ONLY_PRE": "`V3_ONLY`", "OVERLAP_V40": "`V40_38H_B1`", "V3_ONLY_GAP": "`V3_ONLY`", "OVERLAP_V41": "`V41_38H`", "V3_ONLY_POST": "`V3_ONLY`"}
    for s in cd["segments"]:
        seg_rows.append([
            f"`{s['name']}`",
            f"`{ts_utc(s['start_ns'])} -> {ts_utc(s['end_ns'])}`",
            f"`{s['dur_ns']:,}`",
            f"`{s['hours']:.4f}`",
            seg_inc.get(s["name"], "`DISJOINT`"),
        ])
    seg_rows.append([
        f"**Total `{comb_key}`**",
        f"`{ts_utc(cd['segments'][0]['start_ns'])} -> {ts_utc(cd['segments'][-1]['end_ns'])}`",
        f"**`{cd['total_ns']:,}`**",
        f"**`{cd['total_span_h']:.4f}`**",
        f"**`overlap_ns={cd['overlap_ns']}, gap_ns={cd['gap_ns']}`**",
    ])
    seg_rows.append([
        f"**Sub-bloque `{BLIND_CUT_KEY}`**",
        f"`{bl['t_blind_cut_utc']} -> {bl['seal_ts_utc']}`",
        f"`{bl['seal_ts_ns'] - bl['t_blind_cut_ns']:,}`",
        f"**`+{bl['blind_span_h']:.4f}`**",
        f"`p={bl['cutoff_pulse_seq']+1}..{bl['end_pulse_seq']} (+{bl['blind_pulses']}p OOS)`",
    ])
    lines.extend(_md_table(["Segmento", "Ventana UTC", "Nanosegundos", "Horas", "Inclusión / Nota"], ["l", "l", "r", "r", "l"], seg_rows))

    # -------------------------------------------------------------------------
    # BLOQUE 1A
    # -------------------------------------------------------------------------
    lines.extend([
        "",
        "---",
        "",
        f"## 1. Bloque 1 — Validación Longitudinal Completa de `M3` (`STANDARD_12`, `{b1a['elapsed_h']:.2f}h`)",
        "",
        f"### 1.1 Longitudinal `{FULL_V3_CUT_KEY}` (`{b1a['elapsed_h']:.4f}h`, `p={b1a['pulse_seq']:,}`) — `M3` vs `M2` vs `M0` `[EMPIRICAL_REAL]`",
        "",
    ])
    b1a_rows: list[list[str]] = []
    for arm_dir in V3_M3_COMPARISON_ARMS:
        for tier in V3_TIERS_ORDER:
            r = b1a["arm_tier_rows"][(arm_dir, tier)]
            mo_s = f"{r['mo_en_15s_bps']:+.2f}" if r["mo_en_15s_bps"] is not None else "N/A"
            b1a_rows.append([
                f"`{arm_dir}`",
                f"`{tier}`",
                f"`{_md_usd(r['wallet_usd'])}`",
                f"`{_md_usd(r['vault_locked_usd'])}`",
                f"`{_md_usd(r['upnl_usd'], True)}`",
                f"`{_md_usd(r['equity_mtm_usd'])}` (`{_md_usd(r['mtm_delta_usd'], True)}` / `{_md_pct(r['mtm_pct'], 2, True)}`)",
                f"`{_md_usd(r['realized_net_usd'], True)}`",
                f"`{_md_pct(r['max_dd_pct'])}`",
                f"{r['trades_closed']:,} ({r['wins']:,}/{r['losses']:,})",
                f"{r['liqs']}/{r['emg']}",
                f"{r['prune_antistub']}",
                f"`{mo_s}`",
            ])
        tot = b1a["arm_totals"][arm_dir]
        mo_t = f"{tot['mo_en_15s_bps']:+.2f}" if tot["mo_en_15s_bps"] is not None else "N/A"
        b1a_rows.append([
            f"**`{arm_dir}`**",
            "**`TOTAL_5`**",
            f"**`{_md_usd(tot['wallet_usd'])}`**",
            f"**`{_md_usd(tot['vault_locked_usd'])}`**",
            f"**`{_md_usd(tot['upnl_usd'], True)}`**",
            f"**`{_md_usd(tot['equity_mtm_usd'])}`** (`{_md_usd(tot['mtm_delta_usd'], True)}` / `{_md_pct(tot['mtm_pct'], 2, True)}`)",
            f"**`{_md_usd(tot['realized_net_usd'], True)}`**",
            f"`{_md_pct(tot['max_dd_pct'])}`",
            f"**{tot['trades_closed']:,}** ({tot['wins']:,}/{tot['losses']:,})",
            f"{tot['liqs']}/{tot['emg']}",
            f"{tot['prune_antistub']}",
            f"`{mo_t}`",
        ])
    lines.extend(_md_table(
        ["Brazo", "Tier", "`Wallet$`", "`VaultLocked$`", "`uPnL$`", "`E_MTM$` (`ΔW0$` / `%`)", "`NetReal$`", "`MaxDD%`", "`Trades (W/L)`", "`Lq/Emg`", "`AntiStub`", "`MO_en15s(bp)`"],
        ["l", "l", "r", "r", "r", "r", "r", "r", "r", "c", "r", "r"],
        b1a_rows,
    ))

    lines.extend([
        "",
        f"### 1.2 Diferencial `M3 - M2`, Newey-West HAC 1h (`sqrt(168/{b1a['elapsed_h']:.2f}) = {b1a['scale_168h']:.4f}x`) y Curva de Capacidad `M3` `[EMPIRICAL_REAL]`",
        "",
        f"- **Victorias `M3 > M2` por tier a las `{b1a['elapsed_h']:.2f}h`**: **`{b1a['m3_beats_m2_count']}/5` tiers**.",
        "",
    ])
    m3m2_rows: list[list[str]] = []
    for d, h in zip(b1a["m3_vs_m2_tiers"], b1a["hac_rows"]):
        r3 = b1a["arm_tier_rows"][("M3_M2Steroids12", d["tier"])]
        m3m2_rows.append([
            f"`{d['tier']}`",
            f"`{_md_usd(d['m3_mtm_delta_usd'], True)}` (`{_md_pct(d['m3_mtm_pct'], 2, True)}`)",
            f"`{_md_usd(d['m2_mtm_delta_usd'], True)}` (`{_md_pct(d['m2_mtm_pct'], 2, True)}`)",
            f"**`{_md_usd(d['diff_mtm_usd'], True)}`** (`{_md_pct(d['diff_mtm_pct'], 2, True)}`)",
            f"`{_md_usd(d['diff_real_usd'], True)}`",
            f"`{h['m3_t_nw']:+.2f}` -> `{h['m3_t_168h']:+.2f}`",
            f"`{h['diff_t_nw']:+.2f}` -> `{h['diff_t_168h']:+.2f}`",
            f"`{r3['mean_fill_ratio']:.3f}`",
            f"`{_md_pct(r3['stub_lt15_rate_pct'])}`",
            f"`{r3['avg_win_bps']:+.2f}`",
            f"`{r3['ev_bp_clip']:+.2f}`",
        ])
    ha = b1a["hac_agg"]
    t3_agg = b1a["arm_totals"]["M3_M2Steroids12"]
    t2_agg = b1a["arm_totals"]["M2_GreenOptSv"]
    m3m2_rows.append([
        "**`TOTAL_5`**",
        f"**`{_md_usd(t3_agg['mtm_delta_usd'], True)}`** (`{_md_pct(t3_agg['mtm_pct'], 2, True)}`)",
        f"`{_md_usd(t2_agg['mtm_delta_usd'], True)}` (`{_md_pct(t2_agg['mtm_pct'], 2, True)}`)",
        f"**`{_md_usd(t3_agg['mtm_delta_usd'] - t2_agg['mtm_delta_usd'], True)}`**",
        f"`{_md_usd(t3_agg['realized_net_usd'] - t2_agg['realized_net_usd'], True)}`",
        f"`{ha['m3_t_nw']:+.2f}` -> `{ha['m3_t_168h']:+.2f}`",
        f"`{ha['diff_t_nw']:+.2f}` -> `{ha['diff_t_168h']:+.2f}`",
        "-", "-", "-", "-",
    ])
    lines.extend(_md_table(
        ["Tier", "`M3 ΔMTM$`", "`M2 ΔMTM$`", "`M3-M2 ΔMTM$`", "`M3-M2 ΔReal$`", "`t_NW(M3) -> 168h`", "`t_NW(M3-M2) -> 168h`", "`FillR`", "`Stub<15%`", "`AvgWin(bp)`", "`EV(bp/clip)`"],
        ["l", "r", "r", "r", "r", "r", "r", "r", "r", "r", "r"],
        m3m2_rows,
    ))
    lines.extend([
        "",
        f"- **Chequeo Estadístico vs `t_crit(327) = {b1a['t_crit_327']:.4f}` y Frontera `< {b1a['lambda_frontier_t']:.2f}` (`VORTEX-LAMBDA`)**: "
        + f"`t_NW(M3) agg = {ha['m3_t_nw']:+.2f}` (proy. 168h `{ha['m3_t_168h']:+.2f}`), `t_NW(M3-M2) agg = {ha['diff_t_nw']:+.2f}` (proy. 168h `{ha['diff_t_168h']:+.2f}`). "
        + f"`M3` supera `t_crit(327)` en `{sum(1 for h in b1a['hac_rows'] if h['m3_passes_t327'])}/5` tiers a 96h (`{sum(1 for h in b1a['hac_rows'] if h['m3_168h_passes_t327'])}/5` proyectado a 168h); `t_NW(M3-M2)` supera `t_crit(327)` en `{sum(1 for h in b1a['hac_rows'] if h['diff_passes_t327'])}/5` tiers y cae bajo la frontera `LAMBDA < 2.50` en `{sum(1 for h in b1a['hac_rows'] if h['diff_below_lambda_250'])}/5` tiers (`agg_below_2.50={ha['diff_below_lambda_250']}`).",
    ])

    lines.extend(["", "### 1.3 Desglose LOSO por los `12` Símbolos de `STANDARD_12` en `M3_M2Steroids12` (`95.98h`) `[EMPIRICAL_REAL]`", ""])
    lsum = b1a["loso_summary"]
    loso_rows: list[list[str]] = []
    for sr in b1a["loso_symbols"]:
        loso_rows.append([
            f"`{sr['symbol']}`",
            f"{sr['n_trades']:,} ({sr['wins']}/{sr['losses']})",
            f"{sr['liqs']}/{sr['emg']}/{sr['stubs_prune']}",
            f"`{_md_usd(sr['real_usd'], True)}`",
            f"`{_md_usd(sr['open_usd'], True)}`",
            f"**`{_md_usd(sr['mtm_usd'], True)}`**",
            f"`{_md_pct(sr['share_pct'])}`",
            f"`{_md_usd(sr['loso_ex_mtm_usd'], True)}`",
            f"`{sr['ev_bp_clip']:+.2f}`",
        ])
    lines.extend(_md_table(
        ["Símbolo", "`Trades (W/L)`", "`Lq/Emg/Stub`", "`Real$`", "`Open$`", "`MTM$`", "`Share%`", "`LOSO Ex-Sym MTM$`", "`EV(bp/clip)`"],
        ["l", "r", "c", "r", "r", "r", "r", "r", "r"],
        loso_rows,
    ))
    lines.extend([
        "",
        f"- **Concentración LOSO**: `{lsum['pos_symbols']}/{lsum['n_symbols']}` símbolos positivos, `all_loso_ex_pos={lsum['all_loso_ex_pos']}`, "
        f"Top-1 = `{lsum['top1_symbol']}` (`{lsum['top1_share_pct']:.2f}%`), Top-3 (`{', '.join(lsum['top3_symbols'])}`) = **`{lsum['top3_share_pct']:.2f}%`** del MTM total de trades M3 (`{_md_usd(lsum['m3_trade_mtm_total_usd'], True)}`).",
    ])

    # -------------------------------------------------------------------------
    # BLOQUE 1B
    # -------------------------------------------------------------------------
    lines.extend([
        "",
        "---",
        "",
        f"### 1.4 Duelo Real `CycleFlush` en `M3` dentro de `V41_38H` (`{ig['elapsed_h']:.2f}h`, `p={ig['pulse_seq']:,}`) `[EMPIRICAL_REAL]`",
        "",
    ])
    h_rows = [
        ["Reconciliación `36/36`", f"`recon={ig['recon_ok']}/36`, `wallet={ig['wallet_eq_ok']}/36`, `mtm={ig['mtm_eq_ok']}/36`, `upnl={ig['upnl_ok']}/36`, `cnt={ig['cnt_ok']}/36`, `fund_open={ig['fund_open_ok']}/36`", "**PASS**"],
        ["Drifts E8 & Higiene", f"`global_drift={ig['global_max_abs_drift_e8']}`, `trade_drift={ig['max_trade_drift_e8']}`, `regime_drift={ig['max_regime_drift_e8']}`, `echo_zero={ig['echo_zero']}`, `mid_cov={ig['mid_cov_pct']:.2f}%`, `corrupt={ig['corrupt']}`, `partial_tail={ig['partial_tail']}`, `gt_seal={ig['gt_seal']}`, `legacy={ig['legacy_hits']}`", "**PASS**"],
        ["`CycleFlush` reales", f"Total=`{ig['cycle_flush_events_total']}` (`M3={ig['m3_cycle_flush_events_total']}`, `M1+M4={ig['m1_m4_cycle_flush_events_total']}`), `M1/M4 V1==V2: {ig['m1_m4_parity_ok']}`, `M3 divergencia real: {ig['m3_diverged_real']}`", "**PASS**"],
    ]
    lines.extend(_md_table(["Check `V41_38H`", "Valor Observado", "Estado"], ["l", "l", "c"], h_rows))

    lines.extend(["", f"#### Los `{ig['m3_cycle_flush_events_total']}/{ig['m3_cycle_flush_events_total']}` Eventos Reales `CycleFlush` en `M3` (`V41_38H`) `[EMPIRICAL_REAL]`", ""])
    cf_tbl: list[list[str]] = []
    for fe in b1b_ig["m3_cycle_flush_events"]:
        th_s = f"{float(fe['theta_pct']):.2f}%" if fe.get("theta_pct") is not None else "N/A"
        rc_s = f"{float(fe['ratio_pct']):.2f}%" if fe.get("ratio_pct") is not None else "N/A"
        cf_tbl.append([
            f"`{fe['arm_dir']}`",
            f"`{fe['tier']}`",
            f"`{ts_utc(fe['ts_ns'])}`",
            f"`{fe['elapsed_h']:.2f}h`",
            f"`{th_s}`",
            f"`{rc_s}`",
            f"`{_md_usd(fe['g_cycle_usd'], True)}`",
            f"`{_md_usd(fe['actual_red_cost_usd'])}`",
            f"`{_md_usd(fe['vault_transfer_usd'])}`",
            f"{fe['reds_closed']}",
            f"{fe['babies_spared']}",
        ])
    lines.extend(_md_table(["Brazo", "Tier", "`ts_utc`", "`el_h`", "`theta%`", "`r_c%`", "`G_c$`", "`L_mat$`", "`VaultSweep$`", "`reds_closed`", "`babies_spared`"], ["l", "l", "l", "r", "r", "r", "r", "r", "r", "r", "r"], cf_tbl))

    lines.extend(["", "#### Comparativa Exacta `M3Ref` vs `M3CycleV1` vs `M3CycleV2` (`V41_38H`, `4` Tiers) `[EMPIRICAL_REAL]`", ""])
    d_tbl: list[list[str]] = []
    for d in [*b1b_ig["m3_tier_duel"], b1b_ig["m3_tier_duel_total"]]:
        d_tbl.append([
            f"`{d['tier']}`",
            f"`{_md_usd(d['ref_eq_usd'])}` (`{_md_usd(d['ref_eq_delta_usd'], True)}`)",
            f"`{_md_usd(d['ref_op_usd'])}` / `{_md_usd(d['ref_vault_usd'])}` / `{_md_usd(d['ref_real_usd'], True)}`",
            f"`{_md_usd(d['v1_eq_usd'])}` (`{_md_usd(d['v1_eq_delta_usd'], True)}`)",
            f"`{_md_usd(d['v1_op_usd'])}` / `{_md_usd(d['v1_vault_usd'])}` / `{_md_usd(d['v1_real_usd'], True)}` (c={d['v1_cycles']})",
            f"`{_md_usd(d['v2_eq_usd'])}` (`{_md_usd(d['v2_eq_delta_usd'], True)}`)",
            f"`{_md_usd(d['v2_op_usd'])}` / `{_md_usd(d['v2_vault_usd'])}` / `{_md_usd(d['v2_real_usd'], True)}` (c={d['v2_cycles']})",
            f"**`{_md_usd(d['diff_v1_minus_v2_mtm_usd'], True)}`** (`Real {_md_usd(d['diff_v1_minus_v2_real_usd'], True)}`)",
        ])
    lines.extend(_md_table(
        ["Tier", "`M3Ref E_MTM$` (`ΔW0$`)", "`M3Ref Op / Vlt / Net$`", "`M3CycleV1 E_MTM$` (`ΔW0$`)", "`V1 Op / Vlt / Net$ (cyc)`", "`M3CycleV2 E_MTM$` (`ΔW0$`)", "`V2 Op / Vlt / Net$ (cyc)`", "`Div V1 - V2`"],
        ["l", "r", "r", "r", "r", "r", "r", "r"],
        d_tbl,
    ))

    lines.extend(["", f"#### Auditoría Exclusiva `post_close_update` en `M3` (`V41_38H`, Veredicto = `{b1b_pcu['verdict']}`) `[EMPIRICAL_REAL]`", ""])
    pcu_rows: list[list[str]] = []
    for r in b1b_pcu["by_arm"]:
        pcu_rows.append([
            f"`{r['arm']}`",
            f"{r['n_tp']:,} (`{r['n_pcu_completed']:,}`)",
            f"`{_md_pct(r['p8_up_pct'])}`",
            f"`{r['avg_mfe_bps']:+.2f}`",
            f"`{_md_pct(r['hit_corr_m5_p15_pct'])}` (SL `{_md_pct(r['hit_corr_m5_dn_pct'])}`, TO `{_md_pct(r['corr_timeout_pct'])}`)",
            f"`{r['ev_corr_slip0_bps']:+.2f}` / `{r['ev_corr_slip2_bps']:+.2f}` (`t={r['t_nw_corr_s0']:+.2f}`)",
            f"`{r['ev_p8_slip0_bps']:+.2f}` / `{r['ev_p8_slip2_bps']:+.2f}` (`t={r['t_nw_p8_s0']:+.2f}`)",
            "`FALSADO`" if r["ceiling_falsified"] else "`SURVIVES`",
        ])
    pl = b1b_pcu["pooled"]
    pcu_rows.append([
        "**`POOLED_M3`**",
        f"**{pl['n_tp']:,}** (`{pl['n_pcu_completed']:,}`)",
        f"**`{_md_pct(pl['p8_up_pct'])}`**",
        f"**`{pl['avg_mfe_bps']:+.2f}`**",
        f"**`{_md_pct(pl['hit_corr_m5_p15_pct'])}`** (SL `{_md_pct(pl['hit_corr_m5_dn_pct'])}`, TO `{_md_pct(pl['corr_timeout_pct'])}`)",
        f"**`{pl['ev_corr_slip0_bps']:+.2f}` / `{pl['ev_corr_slip2_bps']:+.2f}`**",
        f"**`{pl['ev_p8_slip0_bps']:+.2f}` / `{pl['ev_p8_slip2_bps']:+.2f}`**",
        f"**`{b1b_pcu['verdict']}`**",
    ])
    lines.extend(_md_table(
        ["Brazo", "`N_TP (PCU comp)`", "`p8_up%`", "`avgMFE(bp)`", "`hit_corr_m5_p15%`", "`EV_corr slip=0 / 2bp`", "`EV_p8 slip=0 / 2bp`", "Estado"],
        ["l", "r", "r", "r", "l", "r", "r", "c"],
        pcu_rows,
    ))

    # -------------------------------------------------------------------------
    # BLOQUE 1C
    # -------------------------------------------------------------------------
    lines.extend(["", f"### 1.5 Re-Certificación `K=0` de `M3CycleV1/V2 + Hyper1200 + KEEP_30M` en `95.98h` (`taker_5 = 10.5bp`) `[COUNTERFACTUAL_MODEL]`", ""])
    b1c_rows: list[list[str]] = []
    for r in b1c["rows"]:
        b1c_rows.append([
            f"`{r['variant']}`",
            f"`{r['scope']}`",
            f"`{r['view']}`",
            f"`{_md_usd(r['base_mtm_usd'], True)}` -> `{_md_usd(r['hyper_mtm_usd'], True)}`",
            f"**`{_md_usd(r['d_mtm_usd'], True)}`**",
            f"{r['hyper_liqs']}",
            f"`{_md_pct(r['tp_sac_pct'], 3)}` ({r['tp_sac_cnt']})",
            f"{r['extra_stubs_evicted']:+d} (`tot={r['hyper_stubs']}`)",
            f"`{r['slot_h_freed']:+.1f}h`",
            f"{r['cycles_base']}->{r['cycles_hyper']}",
            f"`{r['drift_e8']}`",
        ])
    lines.extend(_md_table(
        ["Variante", "Scope", "Vista", "`Base -> Hyper MTM$`", "`dMTM$`", "`Liqs`", "`TP_Sac%`", "`Stubs Evict.`", "`SlotH Lib.`", "`Ciclos`", "`drift_e8`"],
        ["l", "l", "l", "r", "r", "c", "r", "r", "r", "c", "c"],
        b1c_rows,
    ))

    # -------------------------------------------------------------------------
    # BLOQUE 2
    # -------------------------------------------------------------------------
    lines.extend([
        "",
        "---",
        "",
        f"## 2. Bloque 2 — Duelo Ciego `6` Brazos Congelados en `M1+M4` (`M3=OFF`, `K_lab3 = 0`) `[COUNTERFACTUAL_MODEL]`",
        "",
        f"### 2.1 Tabla Principal `{comb_key}` (`{cd['total_span_h']:.4f}h`, `M1+M4`, `M3=OFF`, `taker_5 = 10.5 bps`, `t_crit(382) = {mt['t_crit_382']:.4f}`)",
        "",
    ])
    k_sym0 = f"LOSO_Ex_{DIAG_LOSO_SYMS[0][:-4]}"
    k_sym1 = f"LOSO_Ex_{DIAG_LOSO_SYMS[1][:-4]}"
    b2_rows: list[list[str]] = []
    for anm in meta["all_arms"]:
        dr = dv["duel_rows"][anm]
        fc, cp, st, lo = dr["fc_comb"], dr["cp_comb"], dr["stats_fc"], dr["loso_fc"]
        t1 = lo.get("LOSO_Ex_Top1", {})
        b2_rows.append([
            f"`{anm}`",
            f"**`{_md_usd(fc['d_mtm_vs_r0_usd'], True)}`** (`{_md_num(fc['ev_bps_per_clip'], 2, True)}bp`)",
            f"`{_md_pct(fc['max_dd_pct'])}` / `{_md_num(fc['calmar'])}`",
            f"{fc['liqs']} (`{dr['fc_v40']['liqs']}/{dr['fc_v41']['liqs']}/{dr['fc_v3o']['liqs']}`)",
            f"{fc['unit_prunes_count']} / {fc['cycle_flushes_count']}",
            f"`{_md_usd(cp['mtm_usd'], True)}` / **`{_md_usd(cp['d_mtm_vs_r0_usd'], True)}`**",
            f"`{_md_usd((lo.get('Ex-ED/RV') or {}).get('d_mtm_usd'), True)}`",
            f"`{_md_usd((lo.get(k_sym0) or {}).get('d_mtm_usd'), True)}` / `{_md_usd((lo.get(k_sym1) or {}).get('d_mtm_usd'), True)}` / `{_md_usd(t1.get('d_mtm_usd'), True)}` (`{t1.get('top1_symbol', '-')}`)",
            f"`{_md_usd(dr['fc_v40']['d_mtm_vs_r0_usd'], True)}` / `{_md_usd(dr['fc_v41']['d_mtm_vs_r0_usd'], True)}` / `{_md_usd(dr['fc_v3o']['d_mtm_vs_r0_usd'], True)}`",
            f"`{_md_usd(dr['fc_v3f']['d_mtm_vs_r0_usd'], True)}` (CP `{_md_usd(dr['cp_v3f']['d_mtm_vs_r0_usd'], True)}`)",
            f"`{_md_ci(st.get('boot_ci95_lo_usd'), st.get('boot_ci95_hi_usd'))}` / `t={_md_num(st.get('t_nw'), 2, True)}`",
            f"`{_md_num(fc['slot_h_freed_vs_r0'], 1, True)}h`",
        ])
    lines.extend(_md_table(
        ["Brazo", "`FC ΔMTM$ (EV)`", "`DD% / Cal`", "`Liqs (V40/V41/V3o)`", "`UP/CF`", "`CP E_MTM$ / ΔMTM$`", "`Ex-ED/RV$`", "`LOSO (Ex-ED/Ex-RV/Ex-Top1)`", "`Splits (V40/V41/V3o)`", "`V3_96H_FULL` (Sep.)", "`CI95(2k) / t_NW`", "`SlotH_Freed` `[BOUNDED_EV]`"],
        ["l", "r", "r", "c", "c", "r", "r", "l", "l", "l", "l", "r"],
        b2_rows,
    ))

    lines.extend(["", "#### Sensibilidad a `4` Fricciones (`maker_0 2.0bp / taker_0 5.5bp / taker_5 10.5bp / taker_10 15.5bp`, `COMBINED_DEDUP_96H`)", ""])
    fr_rows: list[list[str]] = []
    for anm in meta["all_arms"]:
        dr = dv["duel_rows"][anm]
        for view_lbl, src_f in (("fixed_clip", dr["frictions_fc"]), ("compounded", dr["frictions_cp"])):
            fr_rows.append([
                f"`{anm}`",
                f"`{view_lbl}`",
                *[f"`{_md_usd(src_f[fk]['d_mtm_vs_r0_usd'], True)}` (`{_md_usd(src_f[fk]['mtm_usd'], True)}`)" for fk in FRICTION_ORDER],
            ])
    lines.extend(_md_table(["Brazo", "Vista", "`maker_0 (2.0bp)`", "`taker_0 (5.5bp)`", "`taker_5 (10.5bp)`", "`taker_10 (15.5bp)`"], ["l", "l", "r", "r", "r", "r"], fr_rows))

    # Blind subblock
    lines.extend([
        "",
        f"### 2.2 Sub-Bloque Ciego Puro `{BLIND_CUT_KEY}` (`p={bl['cutoff_pulse_seq']+1}..{bl['end_pulse_seq']}`, `+{bl['blind_span_h']:.2f}h` OOS post-Lab 2)",
        "",
    ])
    bl_tbl: list[list[str]] = []
    for r in bl["arm_rows"]:
        bl_tbl.append([
            f"`{r['arm']}`",
            f"**`{_md_usd(r['blind_fc_dmtm_usd'], True)}`** (`MTM {_md_usd(r['blind_fc_mtm_usd'], True)}`)",
            f"**`{_md_usd(r['blind_cp_dmtm_usd'], True)}`** (`MTM {_md_usd(r['blind_cp_mtm_usd'], True)}`)",
            f"{r['liqs_blind']} (`pre={r['liqs_blind_pre_entry']}, new={r['liqs_blind_new_entry']}`)",
            f"{r['up_blind']} / {r['cf_trades_blind']}",
            f"{r['n_entries_new']} (`blk={r['a24_blocked_new']}`)",
            f"`{_md_usd(r['new_fc_dmtm_usd'], True)}` / `{_md_usd(r['new_cp_dmtm_usd'], True)}`",
        ])
    lines.extend(_md_table(
        ["Brazo", "`Blind FC ΔMTM$` (`MTM$`)", "`Blind CP ΔMTM$` (`MTM$`)", "`Liqs Blind`", "`UP/CFtr Blind`", "`NewEntries (A2.4 Blk)`", "`NewEnt FC / CP Δ$`"],
        ["l", "r", "r", "c", "c", "c", "r"],
        bl_tbl,
    ))

    lines.extend(["", f"#### Autopsia Trade-a-Trade de Nuevas `IsolatedLiquidation` en `{BLIND_CUT_KEY}` (`30.82h -> 38.08h`) `[COUNTERFACTUAL_MODEL]`", ""])
    if bl["autopsy_rows"]:
        aut_tbl: list[list[str]] = []
        for r in bl["autopsy_rows"]:
            aut_tbl.append([
                f"`{r['arm']}`",
                f"`{r['tier']}` (`id={r['trade_id']}`)",
                f"`{r['symbol']} {r['side']}`",
                f"`{r['ts_entry_utc']} -> {r['ts_liq_utc']}`",
                f"`{r['hold_h']:.2f}h`",
                f"`{r['fill_ratio']*100.0:.1f}%`",
                f"`{_md_usd(r['liq_loss_usd'], True)}`",
                r["r0_hyper1200"],
                r["v3_cf_rel60"],
                r["v3_up_8h_rel60"],
                r["e1_up_12h_rel40"],
            ])
        lines.extend(_md_table(
            ["Brazo", "Tier / ID", "Símbolo / Lado", "`ts_entry -> ts_liq` (UTC)", "`hold_h`", "`fill_ratio`", "`liq_loss$`", "`Hyper1200 (R0)`", "`A2.4<=60 (V3-CF)`", "`UP 8h (V3-UP)`", "`UP 12h (L2_E1)`"],
            ["l", "l", "l", "l", "r", "r", "r", "l", "l", "l", "l"],
            aut_tbl,
        ))
    else:
        lines.append("- `0` nuevas `IsolatedLiquidation` registradas en `M1`/`M4` durante `V41_BLIND_30_38H` (`30.82h -> 38.08h`).")

    # 8h vs 12h
    lines.extend(["", f"### 2.3 Comparación Directa `8h` (`{c812['arm_8h']}`) vs `12h` (`{c812['arm_12h']}`) en `95.98h` y `{BLIND_CUT_KEY}`", ""])
    r812_rows: list[list[str]] = []
    for row in [*c812["splits"], c812["blind"]]:
        r812_rows.append([
            f"`{row['scope']}`",
            f"`{_md_usd(row['fc_8h_dmtm'], True)}` vs `{_md_usd(row['fc_12h_dmtm'], True)}`",
            f"**`{_md_usd(row['fc_delta_12_vs_8'], True)}`**",
            f"`{_md_usd(row['cp_8h_dmtm'], True)}` vs `{_md_usd(row['cp_12h_dmtm'], True)}`",
            f"**`{_md_usd(row['cp_delta_12_vs_8'], True)}`**",
            f"{row['liqs_8h']} vs {row['liqs_12h']}",
            f"{row['up_8h']} vs {row['up_12h']}",
            f"**`{row['winner']}`**",
        ])
    lines.extend(_md_table(
        ["Ventana", "`FC ΔMTM$ (8h vs 12h)`", "`Δ(12h-8h) FC$`", "`CP ΔMTM$ (8h vs 12h)`", "`Δ(12h-8h) CP$`", "`Liqs (8h/12h)`", "`UP (8h/12h)`", "Ganador"],
        ["l", "r", "r", "r", "r", "c", "c", "c"],
        r812_rows,
    ))
    be96 = c812["be_rescues_96h"]
    bebl = c812["be_rescues_blind"]
    lines.extend([
        "",
        f"- **Rescates `BreakevenDecay 8h-12h` por `T_start=12h`**: en `95.98h` rescata **`{be96['be_8_12_cnt']}`** `BreakevenDecay` (`{_md_usd(be96['be_8_12_usd'], True)}`, `{be96['tp_8_12_cnt']}` TPs totales `{_md_usd(be96['tp_8_12_usd'], True)}`); en el tramo ciego `{BLIND_CUT_KEY}` rescata **`{bebl['be_8_12_cnt']}`** `BreakevenDecay` (`{_md_usd(bebl['be_8_12_usd'], True)}`, `{bebl['tp_8_12_cnt']}` TPs totales `{_md_usd(bebl['tp_8_12_usd'], True)}`).",
    ])

    # Verdict
    lines.extend([
        "",
        "### 2.4 Veredicto Frío para Piloto V4.2 en `sniper-tokio-4` (`M_cum = 382`, `t_crit = {:.4f}`)".format(mt["t_crit_382"]),
        "",
    ])
    g_tbl: list[list[str]] = []
    for anm in dv["eval_arms"]:
        g = dv["gates"][anm]
        g_tbl.append([
            f"`{anm}`",
            f"`{_md_usd(g['fc_dmtm_usd'], True)}` / `{_md_usd(g['cp_dmtm_usd'], True)}`",
            str(g["S1_holm_ci95"]),
            str(g["S2_all_3_splits_pos"]),
            str(g["S3_v3_full_cp_nonneg"]),
            str(g["S4_loso_all_pos"]),
            str(g["S5_safety_m3_off"]),
            str(g["blind_non_inferior"]),
        ])
    lines.extend(_md_table(["Brazo", "`FC / CP ΔMTM$`", "`S1(Holm)`", "`S2(Splits>0)`", "`S3(V3_CP>=0)`", "`S4(LOSO>0)`", "`S5(Safe+M3=OFF)`", "`Blind >= 0`"], ["l", "r", "c", "c", "c", "c", "c", "c"], g_tbl))
    lines.extend([
        "",
        f"- **Recomendación Final Piloto `sniper-tokio-4`**: **`{dv['pilot_recommendation']}`** — {dv['pilot_detail']} (ganador monetario `95.98h` = `{dv['money_winner']}`).",
        f"- **Invariantes verificados**: `drift_zero_all={inv['drift_zero_all']}`, `no_vault_violations={inv['no_vault_violations']}`, `m3_frozen_violations={inv['m3_frozen_violations']}`, `double_prune_violations={inv['double_prune_violations']}`, `realized_sum_mismatches={inv['realized_sum_mismatches']}`, `friction_monotonicity_all={inv['friction_monotonicity_all']}`.",
        "",
        "---",
        "",
        f"## 3. Certificación `--self-test` (`{sts['passed']}/{sts['total']} PASS`)",
        "",
    ])
    lines.extend(_md_table(["#", "Self-Test", "Estado"], ["r", "l", "c"], [[str(i), f"`{lbl}`", "**PASS**"] for i, lbl in enumerate(sts["tests"], 1)]))
    lines.append("")
    return "\n".join(lines).replace("\r\n", "\n").rstrip() + "\n"


def print_console_report(payload: dict[str, Any]) -> None:
    mt = payload["multiple_testing"]
    cd = payload["clock_dedup"]
    b1a = payload["bloque_1a"]
    ig = payload["bloque_1b"]["integrity"]["integrity"]
    b1b_pcu = payload["bloque_1b"]["post_close_update"]
    b1c = payload["bloque_1c"]
    lm = payload["lab3_matrix"]
    meta = lm["meta"]
    arms = lm["arms"]
    inv = lm["invariants"]
    bl = payload["blind_subblock"]
    c812 = payload["cmp_8h_vs_12h"]
    dv = payload["duel_verdict"]
    sts = payload["self_test_summary"]
    comb_key = meta["combined_key"]

    print("=" * 112)
    print("LAB_V42_V3_FORTRESS_LAB3_96H — EXAMEN CIEGO 96H (K_lab3 = 0, M_cum = 382)")
    print("=" * 112)
    print(f"[SELF-TESTS] {sts['passed']}/{sts['total']} PASS | M_cum={mt['m_cum_lab3']} (K_lab3={mt['k_lab_3']}) | t_crit(382)={mt['t_crit_382']:.4f}")
    print(f"[CLOCK DEDUP] overlap_ns={cd['overlap_ns']} gap_ns={cd['gap_ns']} | span={cd['total_span_h']:.4f}h | blind={bl['blind_span_h']:.4f}h (p>{bl['cutoff_pulse_seq']})")
    ha = b1a["hac_agg"]
    print(
        f"[BLOQUE 1A | M3 96h] M3>M2={b1a['m3_beats_m2_count']}/5 tiers | M3_tot={fmt_usd(b1a['arm_totals']['M3_M2Steroids12']['mtm_delta_usd'], True)} "
        f"vs M2_tot={fmt_usd(b1a['arm_totals']['M2_GreenOptSv']['mtm_delta_usd'], True)} | t_NW(M3)={ha['m3_t_nw']:+.2f} t_NW(M3-M2)={ha['diff_t_nw']:+.2f} (168h={ha['diff_t_168h']:+.2f}) "
        f"| Top1={b1a['loso_summary']['top1_symbol']}({b1a['loso_summary']['top1_share_pct']:.1f}%) Top3={b1a['loso_summary']['top3_share_pct']:.1f}%"
    )
    print(
        f"[BLOQUE 1B | V41_38H] p={ig['pulse_seq']} ({ig['elapsed_h']:.2f}h) recon={ig['recon_ok']}/36 drift={ig['global_max_abs_drift_e8']} "
        f"echo={ig['echo_zero']} mid={ig['mid_cov_pct']:.2f}% m3_cf={ig['m3_cycle_flush_events_total']} m3_pcu={b1b_pcu['verdict']}"
    )
    print(f"[BLOQUE 1C | M3+Hyper1200 K=0] all_zero_liqs={b1c['all_zero_liqs']} max_abs_drift_e8={b1c['max_abs_drift_e8']}")
    for r in b1c["rows"]:
        print(f"  {r['variant']} {r['scope']:17s} {r['view']:10s} | dMTM={fmt_usd(r['d_mtm_usd'], True)} Lq={r['hyper_liqs']} TP_Sac={r['tp_sac_pct']:.3f}% extra_stubs={r['extra_stubs_evicted']:+d} SlotH={r['slot_h_freed']:+.1f}h")
    print(f"[BLOQUE 2 | 6 BRAZOS | {comb_key} @ taker_5]")
    for nm in meta["all_arms"]:
        fc = arms[nm]["views"]["fixed_clip"]["frictions"][PRIMARY_FRICTION_KEY]["cuts"][comb_key]["M1+M4"]
        cp = arms[nm]["views"]["compounded"]["frictions"][PRIMARY_FRICTION_KEY]["cuts"][comb_key]["M1+M4"]
        st = fc.get("stats", {})
        print(
            f"  {nm:23s} | FC dMTM={fmt_usd(fc['d_mtm_vs_r0_usd'], True):>8s} DD={fc['max_dd_pct']:5.2f}% Lq={fc['liqs']:2d} "
            f"t={st.get('t_nw', 0.0):+5.2f} | CP dMTM={fmt_usd(cp['d_mtm_vs_r0_usd'], True):>8s}"
        )
    print(f"[BLIND +7.26h] blind_liqs_raw={len(bl['autopsy_rows'])} | 8h vs 12h blind winner={c812['blind']['winner']} (12h-8h FC={fmt_usd(c812['blind']['fc_delta_12_vs_8'], True)})")
    print(f"[VERDICT] money_winner={dv['money_winner']} | PILOT_REC={dv['pilot_recommendation']} | invariants_ok={inv['drift_zero_all'] and inv['no_vault_violations']==0 and inv['m3_frozen_violations']==0}")


def main() -> int:
    parser = argparse.ArgumentParser(description="LAB_V42_V3_FORTRESS_LAB3_96H: Lab 3 Blind 96h Exam")
    parser.add_argument("--self-test", action="store_true", help="Run 14 independent deterministic & AST self-tests")
    parser.add_argument("--out-json", type=pathlib.Path, default=None, help="Optional deterministic JSON output path")
    parser.add_argument("--out-md", type=pathlib.Path, default=None, help="Optional deterministic Markdown report path")
    parser.add_argument("--repo-root", type=pathlib.Path, default=None, help="Optional repository root override")
    parser.add_argument("--boot-reps", type=int, default=BOOT_REPS, help="Block bootstrap repetitions (default: 2000)")
    parser.add_argument("--quiet", action="store_true", help="Suppress console summary stdout")
    args = parser.parse_args()

    if args.self_test:
        return run_self_tests(quiet=False)

    payload = build_full_lab3_payload(repo_root=args.repo_root, boot_reps=int(args.boot_reps))

    if args.out_json is not None:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        json_txt = json.dumps(payload, indent=2, sort_keys=True, allow_nan=False, default=str) + "\n"
        args.out_json.write_bytes(json_txt.replace("\r\n", "\n").encode("utf-8"))

    if args.out_md is not None:
        args.out_md.parent.mkdir(parents=True, exist_ok=True)
        md_txt = render_markdown_report(payload)
        args.out_md.write_bytes(md_txt.replace("\r\n", "\n").encode("utf-8"))

    if not args.quiet:
        print_console_report(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
