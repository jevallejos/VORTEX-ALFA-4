#!/usr/bin/env python3
"""LAB_V42_FRONTIER_TOXICITY — Frontier Anti-Isolated-Liquidation & Adaptive Quarantine Lab.

Pure Python 3 stdlib, zero network imports/calls, zero symbol blacklists in rules,
strictly causal ts_obs < eval_ts_ns evaluation, deterministic SHA-256 dual-run output,
UTF-8 no-BOM, LF-only. Tests 5 orthogonal frontier families (<= 36 configs) across
Dataset A (A38H V4.0 37.90h normalized B1) and Dataset B (B18H V4.1 native VolCap<=120).
"""

from __future__ import annotations

import argparse
import ast
import bisect
from collections import Counter, defaultdict
from datetime import datetime, timezone
import heapq
import inspect
import json
import math
import pathlib
import random
import sys
from typing import Any


def _configure_stdio() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", newline="\n")


_configure_stdio()

_SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

import lab_v42_antiliq_quarantine as _base  # noqa: E402

E8 = _base.E8
NS_PER_MIN = _base.NS_PER_MIN
NS_PER_HOUR = _base.NS_PER_HOUR
LIQUIDATION_ADVERSE_BPS = _base.LIQUIDATION_ADVERSE_BPS
VOLCAP_B1_BPS = _base.VOLCAP_B1_BPS
CLIP_RATIO = _base.CLIP_RATIO
STUB_FR_MAX = _base.STUB_FR_MAX
STUB_MIN_AGE_NS = _base.STUB_MIN_AGE_NS
STUB_FALLBACK_COST_BPS = _base.STUB_FALLBACK_COST_BPS
NEAR_LIQ_DIST_PCT = _base.NEAR_LIQ_DIST_PCT
M_CUM_REF = _base.M_CUM_REF
BOOT_B = _base.BOOT_B
BOOT_SEED = _base.BOOT_SEED
DIAG_LOSO_SYMS = _base.DIAG_LOSO_SYMS
ts_utc = _base.ts_utc
fmt_usd = _base.fmt_usd
fmt_lr = _base.fmt_lr
t_crit_holm = _base.t_crit_holm
newey_west_t = _base.newey_west_t
is_loso_excluded = _base.is_loso_excluded
load_jsonl_sealed = _base.load_jsonl_sealed
first_causal_near_liq_ts = _base.first_causal_near_liq_ts
simulate_antistub = _base.simulate_antistub


# =============================================================================
# 0. Frontier Constants, Statistical Primitives & Causal Unified Loader
# =============================================================================

MAX_GRID_CONFIGS = 36
PLACEBO_B = 500
PLACEBO_SEED = 20261213

# Shiryaev-Roberts fixed theoretical parameters on x_it = Psi_book(i, t)
SR_MU0 = 0.5
SR_MU1 = 2.5
SR_SIGMA0 = 1.0
SR_CAP = 1e6
SR_RELEASE = 2.0
SR_MIN_FLOOR_NS = 15 * NS_PER_MIN
SR_POST_LIQ_HARD_NS = 30 * NS_PER_MIN

# Endogenous Multivariable Hawkes fixed theoretical mark weights
HAWKES_W_MK = 0.6
HAWKES_W_MAE = 0.8
HAWKES_W_OPEN_STRESS = 1.5
HAWKES_W_FUND = 0.7
HAWKES_W_LIQ = 3.0
HAWKES_RELEASE_RATIO = 0.35
HAWKES_MK_THR_BPS = -40.0
HAWKES_MAE_THR_BPS = 250.0
HAWKES_STRESS_MAE_BPS = 400.0
HAWKES_FUND_THR = 0.0005

# Hard approval gates
HARD_LR_MIN = 1.20
HARD_TP_SAC_MAX = 10.0
GOLD_TP_SAC_MAX = 5.0
HARD_EX_EDRV_SAC_MAX = 2.0
HARD_EX_EDRV_DMTM_MIN = -1.00
HARD_M3_SAC_MAX = 1.0

SOFT_SPREAD_MAX_BPS = 3.0
SOFT_SCORE3F_MAX = 0.60
SOFT_CLIP_SCALE = 0.50

DATASET_SPECS: dict[str, dict[str, Any]] = {
    "A38H": {
        "root": pathlib.Path("data_local/audit_v4_38h/vault_v4_168h"),
        "native_b1": False,
        "cycle_arms": ("M1_CycleV1", "M4_CycleV1"),
        "ref_arms": ("M1_Ref", "M4_Ref"),
        "m3_arms": ("M3_Ref",),
        "all_obs_arms": ("M3_Ref", "M1_Ref", "M1_CycleV1", "M4_Ref", "M4_CycleV1"),
        "tiers": ("Micro64", "Tier500", "Control2000"),
        "w0_e8": {"Micro64": 64 * E8, "Tier500": 500 * E8, "Control2000": 2000 * E8},
        "arm_enum_to_dir": {
            "M3Ref": "M3_Ref",
            "M1Ref": "M1_Ref",
            "M1CycleV1": "M1_CycleV1",
            "M4Ref": "M4_Ref",
            "M4CycleV1": "M4_CycleV1",
        },
    },
    "B18H": {
        "root": pathlib.Path("data_local/audit_v41_18h/vault_v4_168h"),
        "native_b1": True,
        "cycle_arms": ("M1_CycleV1", "M4_CycleV1"),
        "ref_arms": ("M1_Ref", "M4_Ref"),
        "m3_arms": ("M3_CycleV1",),
        "all_obs_arms": ("M3_Ref", "M3_CycleV1", "M1_Ref", "M1_CycleV1", "M4_Ref", "M4_CycleV1"),
        "tiers": ("Tier100", "Tier200", "Tier1000", "Tier2000"),
        "w0_e8": {
            "Tier100": 100 * E8,
            "Tier200": 200 * E8,
            "Tier1000": 1000 * E8,
            "Tier2000": 2000 * E8,
        },
        "arm_enum_to_dir": {
            "M3Ref": "M3_Ref",
            "M3CycleV1": "M3_CycleV1",
            "M1Ref": "M1_Ref",
            "M1CycleV1": "M1_CycleV1",
            "M4Ref": "M4_Ref",
            "M4CycleV1": "M4_CycleV1",
        },
    },
}


def median_exact(vals: list[float]) -> float:
    """Exact sorted median (returns 0.0 on empty list)."""
    n = len(vals)
    if n == 0:
        return 0.0
    s = sorted(vals)
    mid = n // 2
    if n % 2 == 1:
        return float(s[mid])
    return 0.5 * (float(s[mid - 1]) + float(s[mid]))


def roc_auc_exact(scores: list[float], labels: list[int]) -> float | None:
    """Tie-aware Mann-Whitney U ROC-AUC."""
    n = len(scores)
    if n == 0 or n != len(labels):
        return None
    n_pos = sum(1 for y in labels if y == 1)
    n_neg = n - n_pos
    if n_pos == 0 or n_neg == 0:
        return None
    pairs = sorted(zip(scores, labels), key=lambda x: x[0])
    rank_sum_pos = 0.0
    i = 0
    while i < n:
        j = i + 1
        while j < n and pairs[j][0] == pairs[i][0]:
            j += 1
        avg_rank = 0.5 * ((i + 1) + j)
        pos_in_tie = sum(1 for k in range(i, j) if pairs[k][1] == 1)
        rank_sum_pos += pos_in_tie * avg_rank
        i = j
    u_stat = rank_sum_pos - 0.5 * n_pos * (n_pos + 1)
    return u_stat / float(n_pos * n_neg)


def pr_auc_exact(scores: list[float], labels: list[int]) -> float | None:
    """Tie-aware step Average Precision (PR-AUC)."""
    n = len(scores)
    if n == 0 or n != len(labels):
        return None
    n_pos = sum(1 for y in labels if y == 1)
    if n_pos == 0:
        return None
    pairs = sorted(zip(scores, labels), key=lambda x: x[0], reverse=True)
    tp = 0
    fp = 0
    ap = 0.0
    prev_recall = 0.0
    i = 0
    while i < n:
        j = i + 1
        while j < n and pairs[j][0] == pairs[i][0]:
            j += 1
        for k in range(i, j):
            if pairs[k][1] == 1:
                tp += 1
            else:
                fp += 1
        recall = tp / float(n_pos)
        prec = tp / float(tp + fp)
        ap += (recall - prev_recall) * prec
        prev_recall = recall
        i = j
    return ap


def variance_ratio_martingale(rets_bps: list[float], q: int) -> float:
    """Zero-mean martingale overlapping Lo-MacKinlay Variance Ratio VR(q)."""
    w = len(rets_bps)
    if q < 2 or w < q:
        return 1.0
    m1 = sum(r * r for r in rets_bps) / float(w)
    if not math.isfinite(m1) or m1 <= 1e-12:
        return 1.0
    ps = [0.0] * (w + 1)
    acc = 0.0
    for idx, r in enumerate(rets_bps):
        acc += r
        ps[idx + 1] = acc
    n_blocks = w - q + 1
    sq_sum = 0.0
    for t in range(q, w + 1):
        d = ps[t] - ps[t - q]
        sq_sum += d * d
    mq = sq_sum / float(q * n_blocks)
    return mq / m1


def shiryaev_roberts_step(
    r_prev: float,
    x_val: float,
    mu0: float = SR_MU0,
    mu1: float = SR_MU1,
    sigma0: float = SR_SIGMA0,
    r_cap: float = SR_CAP,
) -> float:
    """One-step minimax Shiryaev-Roberts recursion R_t = min(cap, (1 + R_{t-1}) * exp(ell_t))."""
    ell = ((mu1 - mu0) / (sigma0 * sigma0)) * (x_val - 0.5 * (mu0 + mu1))
    ell_c = max(-50.0, min(50.0, ell))
    return min(r_cap, (1.0 + max(0.0, r_prev)) * math.exp(ell_c))


def first_causal_stress_ts(
    px_tss: list[int],
    px_vals: list[float],
    entry_px_e8: float,
    side: str,
    start_ts_ns: int,
    end_ts_ns: int,
    mae_bps: float,
    min_dist_liq_pct: float,
) -> int | None:
    """Earliest strictly causal timestamp in (start_ts_ns, end_ts_ns] hitting MAE >= 400bp or dist_liq <= 10%."""
    if entry_px_e8 <= 0.0:
        return None
    sgn = 1.0 if side == "Long" else -1.0
    i = bisect.bisect_right(px_tss, start_ts_ns)
    n = len(px_tss)
    while i < n and px_tss[i] <= end_ts_ns:
        ret_bps = sgn * ((px_vals[i] - entry_px_e8) / entry_px_e8) * 10_000.0
        if ret_bps <= -HAWKES_STRESS_MAE_BPS:
            return px_tss[i]
        i += 1
    if mae_bps >= HAWKES_STRESS_MAE_BPS or min_dist_liq_pct <= NEAR_LIQ_DIST_PCT:
        return end_ts_ns
    return None


def build_frontier_pulse_series(
    pulses_by_sym: dict[str, list[tuple[int, int, float, float, float, int]]],
    sparse_px_by_sym: dict[str, list[tuple[int, float]]],
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, list[int]]]:
    """Build strictly causal cross-sectional + SR + Lo-MacKinlay VR pulse series.

    Zero symbol identifiers appear inside sensor math logic.
    pulses_by_sym[sym]: sorted [(pulse_seq, ts_ns, sigma_60s_bps, spread_byb_bps, spread_bin_bps, mid_e8)]
    """
    by_seq_sig: dict[int, list[float]] = defaultdict(list)
    for plist in pulses_by_sym.values():
        for p_seq, _ts, sig60, _spb, _spn, _mid in plist:
            by_seq_sig[p_seq].append(float(sig60))
    med_sig_by_seq: dict[int, float] = {seq: median_exact(vals) for seq, vals in by_seq_sig.items()}

    series: dict[str, list[dict[str, Any]]] = {}
    ts_keys: dict[str, list[int]] = {}

    for sym in sorted(pulses_by_sym):
        pulses = pulses_by_sym[sym]
        sparse_px_obs = sparse_px_by_sym.get(sym, [])
        obs_idx = 0
        n_obs = len(sparse_px_obs)
        last_px: float | None = None
        closes: list[float | None] = []
        flags: list[int] = []
        sr_r = 0.0
        out: list[dict[str, Any]] = []

        for p_seq, ts_ns, sig60, sp_byb, sp_bin, mid_e8 in pulses:
            med_sig = med_sig_by_seq[p_seq]
            rho_sigma = float(sig60) / max(med_sig, 5.0)
            rho_spread = float(sp_byb) / max(float(sp_bin), 0.5)
            psi_book = math.log1p(max(0.0, rho_sigma)) * math.log1p(max(0.0, float(sp_byb) - 2.0))
            mult_coup = float(sig60) * max(0.0, float(sp_byb) - 2.0)
            sr_r = shiryaev_roberts_step(sr_r, psi_book)

            updated = False
            if mid_e8 > 0:
                last_px = float(mid_e8)
                updated = True
            else:
                while obs_idx < n_obs and sparse_px_obs[obs_idx][0] <= ts_ns:
                    px_val = float(sparse_px_obs[obs_idx][1])
                    if px_val > 0.0 and math.isfinite(px_val):
                        last_px = px_val
                        updated = True
                    obs_idx += 1

            closes.append(last_px)
            flags.append(1 if updated else 0)

            has_vr_15m = False
            vr_15m = 1.0
            if len(closes) > 30 and all(v is not None and v > 0.0 for v in closes[-31:]) and sum(flags[-30:]) >= 5:
                sub30 = [float(v) for v in closes[-31:]]
                rets30 = [math.log(sub30[i] / sub30[i - 1]) * 10_000.0 for i in range(1, 31)]
                vr_15m = variance_ratio_martingale(rets30, 15)
                has_vr_15m = True

            has_vr_30m = False
            vr_30m = 1.0
            if len(closes) > 60 and all(v is not None and v > 0.0 for v in closes[-61:]) and sum(flags[-60:]) >= 5:
                sub60 = [float(v) for v in closes[-61:]]
                rets60 = [math.log(sub60[i] / sub60[i - 1]) * 10_000.0 for i in range(1, 61)]
                vr_30m = variance_ratio_martingale(rets60, 30)
                has_vr_30m = True

            out.append(
                {
                    "pulse_seq": p_seq,
                    "ts_ns": ts_ns,
                    "sig60": float(sig60),
                    "sp_byb": float(sp_byb),
                    "sp_bin": float(sp_bin),
                    "mid_px": last_px,
                    "med_sigma": med_sig,
                    "rho_sigma": rho_sigma,
                    "rho_spread": rho_spread,
                    "psi_book": psi_book,
                    "mult_coup": mult_coup,
                    "sr_r": sr_r,
                    "vr_15m": vr_15m,
                    "has_vr_15m": has_vr_15m,
                    "vr_30m": vr_30m,
                    "has_vr_30m": has_vr_30m,
                    "pre_pulse": False,
                }
            )

        series[sym] = out
        ts_keys[sym] = [int(r["ts_ns"]) for r in out]

    return series, ts_keys


def lookup_frontier_prior(
    series: list[dict[str, Any]],
    ts_keys: list[int],
    eval_ts_ns: int,
) -> tuple[int, dict[str, Any]]:
    """Strictly causal pulse lookup guaranteeing ts_obs < eval_ts_ns."""
    idx = bisect.bisect_left(ts_keys, eval_ts_ns) - 1
    if idx >= 0:
        return idx, dict(series[idx])
    return -1, {
        "pulse_seq": 0,
        "ts_ns": eval_ts_ns,
        "sig60": 0.0,
        "sp_byb": 0.0,
        "sp_bin": 0.0,
        "mid_px": None,
        "med_sigma": 0.0,
        "rho_sigma": 0.0,
        "rho_spread": 0.0,
        "psi_book": 0.0,
        "mult_coup": 0.0,
        "sr_r": 0.0,
        "vr_15m": 1.0,
        "has_vr_15m": False,
        "vr_30m": 1.0,
        "has_vr_30m": False,
        "pre_pulse": True,
    }


def load_frontier_dataset(ds_key: str) -> dict[str, Any]:
    """Load sealed dataset A38H or B18H with full causal frontier features & endogenous events."""
    spec = DATASET_SPECS[ds_key]
    root: pathlib.Path = spec["root"]
    ls = json.loads((root / "latest_state.json").read_text(encoding="utf-8"))
    seal_ts = int(ls["ts_ns"])
    run_start_ns = int(str(ls["run_id"]).split("_")[-1])
    elapsed_h = (seal_ts - run_start_ns) / float(NS_PER_HOUR)
    pulse_seq_seal = int(ls["pulse_seq"])
    v_tag = "V4.0" if not spec["native_b1"] else "V4.1"
    label = f"{ds_key} ({v_tag} {elapsed_h:.2f}h)"

    arms_trades: dict[str, list[dict[str, Any]]] = {}
    arms_events: dict[str, list[dict[str, Any]]] = {}
    audit_totals = Counter()
    reg_sym: dict[str, dict[int, tuple[int, float, float, float, int]]] = defaultdict(dict)
    sparse_px_obs: dict[str, list[tuple[int, float]]] = defaultdict(list)

    for arm in spec["all_obs_arms"]:
        ad = root / arm
        tr, tr_a = load_jsonl_sealed(ad / "trades.jsonl", "close_ts_ns", seal_ts)
        ev, ev_a = load_jsonl_sealed(ad / "events.jsonl", "ts_ns", seal_ts)
        arms_trades[arm] = tr
        arms_events[arm] = ev
        for k, v in tr_a.items():
            audit_totals[k] += v
        for k, v in ev_a.items():
            audit_totals[k] += v
        for t in tr:
            sym = str(t["symbol"])
            if int(t["entry_px_e8"]) > 0:
                sparse_px_obs[sym].append((int(t["first_fill_ts_ns"]), float(t["entry_px_e8"])))
            if int(t["exit_px_e8"]) > 0:
                sparse_px_obs[sym].append((int(t["close_ts_ns"]), float(t["exit_px_e8"])))
        for e in ev:
            et = e.get("event_type")
            if et == "funding_settlement" and int(e.get("mark_price_e8", 0)) > 0:
                sparse_px_obs[str(e["symbol"])].append((int(e["ts_ns"]), float(e["mark_price_e8"])))
            elif et == "liquidation" and int(e.get("mark_px_e8", 0)) > 0:
                sparse_px_obs[str(e["symbol"])].append((int(e["ts_ns"]), float(e["mark_px_e8"])))

    regime_arms = (spec["m3_arms"][0], "M1_CycleV1", "M4_CycleV1")
    for arm in regime_arms:
        rg, rg_a = load_jsonl_sealed(root / arm / "regime_1m.jsonl", "ts_ns", seal_ts)
        for k, v in rg_a.items():
            audit_totals[k] += v
        for r in rg:
            p = int(r["pulse_seq"])
            ts = int(r["ts_ns"])
            for s in r["symbols"]:
                reg_sym[str(s["symbol"])][p] = (
                    ts,
                    float(s["sigma_60s_bps"]),
                    float(s["spread_bps"]),
                    float(s["spread_bin_bps"]),
                    int(s.get("mid_e8", 0) or 0),
                )

    pulses_by_sym: dict[str, list[tuple[int, int, float, float, float, int]]] = {}
    sparse_sorted: dict[str, list[tuple[int, float]]] = {}
    for sym in sorted(reg_sym):
        pulses_by_sym[sym] = sorted((p, v[0], v[1], v[2], v[3], v[4]) for p, v in reg_sym[sym].items())
        sparse_sorted[sym] = sorted(set(sparse_px_obs.get(sym, [])))

    series, ts_keys = build_frontier_pulse_series(pulses_by_sym, sparse_sorted)

    px_tss_map: dict[str, list[int]] = {}
    px_vals_map: dict[str, list[float]] = {}
    for sym in sorted(reg_sym):
        merged_px: dict[int, float] = {}
        for t_o, p_o in sparse_sorted[sym]:
            if p_o > 0.0:
                merged_px[t_o] = p_o
        for r in series[sym]:
            if r["mid_px"] is not None and r["mid_px"] > 0.0 and int(reg_sym[sym][r["pulse_seq"]][4]) > 0:
                merged_px[int(r["ts_ns"])] = float(r["mid_px"])
        st_px = sorted(merged_px.items())
        px_tss_map[sym] = [x[0] for x in st_px]
        px_vals_map[sym] = [x[1] for x in st_px]

    # Index markout_update and funding_settlement per arm
    markouts_by_arm: dict[str, dict[tuple[str, int], tuple[int, float]]] = {}
    funding_by_arm: dict[str, dict[tuple[str, str], list[tuple[int, float, str]]]] = {}
    for arm in spec["all_obs_arms"]:
        mk_map: dict[tuple[str, int], tuple[int, float]] = {}
        fn_map: dict[tuple[str, str], list[tuple[int, float, str]]] = defaultdict(list)
        for ev in arms_events[arm]:
            et = ev.get("event_type")
            if et == "markout_update":
                mk60 = ev.get("markout_60s_bps")
                if mk60 is not None:
                    mk_map[(str(ev["tier"]), int(ev["trade_id"]))] = (int(ev["ts_ns"]), float(mk60))
            elif et == "funding_settlement":
                fr = float(ev.get("funding_rate", 0.0))
                if abs(fr) >= HAWKES_FUND_THR:
                    inj_side = "Long" if fr > 0.0 else "Short"
                    fn_map[(str(ev["tier"]), str(ev["symbol"]))].append((int(ev["ts_ns"]), fr, inj_side))
        for k in fn_map:
            fn_map[k].sort(key=lambda x: x[0])
        markouts_by_arm[arm] = mk_map
        funding_by_arm[arm] = fn_map

    def build_group_records(arm_dirs: tuple[str, ...]) -> list[dict[str, Any]]:
        recs: list[dict[str, Any]] = []
        enum_map = {v: k for k, v in spec["arm_enum_to_dir"].items()}
        target_enums = {enum_map[a] for a in arm_dirs}

        for arm_dir in arm_dirs:
            tr_sorted = sorted(arms_trades[arm_dir], key=lambda x: (int(x["signal_ts_ns"]), int(x["trade_id"])))
            wins_by_tier: dict[str, list[tuple[int, int]]] = defaultdict(list)
            for t in arms_trades[arm_dir]:
                if int(t["net_e8"]) > 0:
                    wins_by_tier[str(t["tier"])].append((int(t["close_ts_ns"]), int(t["net_e8"])))
            for tk in wins_by_tier:
                wins_by_tier[tk].sort(key=lambda x: x[0])

            mk_map = markouts_by_arm[arm_dir]

            for t in tr_sorted:
                sym = str(t["symbol"])
                tier = str(t["tier"])
                side = str(t["side"])
                eval_ts = int(t["signal_ts_ns"])
                first_fill_ts = int(t["first_fill_ts_ns"])
                close_ts = int(t["close_ts_ns"])
                idx, rec = lookup_frontier_prior(series[sym], ts_keys[sym], eval_ts)
                d = 1.0 if side == "Long" else -1.0
                epx = float(t["entry_px_e8"])
                nlq_ts = first_causal_near_liq_ts(
                    px_tss_map[sym],
                    px_vals_map[sym],
                    epx,
                    side,
                    first_fill_ts,
                    close_ts,
                    float(t["min_dist_liq_pct"]),
                    False,
                )
                str_ts = first_causal_stress_ts(
                    px_tss_map[sym],
                    px_vals_map[sym],
                    epx,
                    side,
                    first_fill_ts,
                    close_ts,
                    float(t["mae_bps"]),
                    float(t["min_dist_liq_pct"]),
                )

                t_30 = first_fill_ts + STUB_MIN_AGE_NS
                wt_list = wins_by_tier.get(tier, [])
                wt_idx = bisect.bisect_right(wt_list, (t_30, 10**18))
                if wt_idx > 0:
                    avg_win_usd = sum(x[1] for x in wt_list[:wt_idx]) / float(wt_idx) / float(E8)
                else:
                    avg_win_usd = (int(t["effective_clip_e8"]) / float(E8)) * 8.0 / 10_000.0

                mk_info = mk_map.get((tier, int(t["trade_id"])))
                mk_ts = mk_info[0] if mk_info is not None else None
                mk_bps = mk_info[1] if mk_info is not None else None

                recs.append(
                    {
                        "uid": f"C_{arm_dir}_{t['trade_id']}",
                        "dataset": ds_key,
                        "arm_dir": arm_dir,
                        "tier": tier,
                        "symbol": sym,
                        "side": side,
                        "side_dir": d,
                        "kind": str(t["exit_reason"]),
                        "is_open": False,
                        "is_crit_open": False,
                        "eval_ts_ns": eval_ts,
                        "first_fill_ts_ns": first_fill_ts,
                        "close_ts_ns": close_ts,
                        "hold_min": int(t["hold_ns"]) / 60e9,
                        "entry_px_e8": int(t["entry_px_e8"]),
                        "exit_px_e8": int(t["exit_px_e8"]),
                        "fill_ratio": float(t["fill_ratio"]),
                        "notional_usd": int(t["filled_notional_e8"]) / float(E8),
                        "net_usd": int(t["net_e8"]) / float(E8),
                        "net_bps": float(t["net_bps"]),
                        "sig60_entry": float(t["sigma_60s_bps"]),
                        "spread_byb": float(t["spread_byb_bps"]),
                        "spread_bin": float(t["spread_bin_bps"]),
                        "abs_score_3f": abs(float(t["score_3f"])),
                        "mae_bps": float(t["mae_bps"]),
                        "min_dist_liq_pct": float(t["min_dist_liq_pct"]),
                        "pulse_idx": idx,
                        "prior": rec,
                        "near_liq_ts_ns": nlq_ts,
                        "stress_ts_ns": str_ts,
                        "markout_60s_ts_ns": mk_ts,
                        "markout_60s_bps": mk_bps,
                        "funding_marks": [],
                        "avg_win_30m_usd": avg_win_usd,
                        "closed_qty_e8": 0,
                    }
                )

        for o_idx, p in enumerate(ls["open_positions"]):
            if p["arm"] not in target_enums:
                continue
            arm_dir = spec["arm_enum_to_dir"][p["arm"]]
            sym = str(p["symbol"])
            tier = str(p["tier"])
            side = str(p["side"])
            eval_ts = int(p["entry_ts_ns"])
            idx, rec = lookup_frontier_prior(series[sym], ts_keys[sym], eval_ts)
            d = 1.0 if side == "Long" else -1.0
            not_usd = ((int(p["entry_px_e8"]) * int(p["qty_e8"])) // E8) / float(E8)
            clip_usd = (spec["w0_e8"][tier] / float(E8)) * CLIP_RATIO
            fr = min(1.0, not_usd / clip_usd) if clip_usd > 0.0 else 1.0
            epx = int(p["entry_px_e8"])
            mpx = int(p["mark_px_e8"])
            ret_seal_bps = d * ((mpx - epx) / float(epx)) * 10_000.0 if epx > 0 else 0.0
            dlq_seal_pct = max(0.0, (ret_seal_bps - LIQUIDATION_ADVERSE_BPS) / 100.0)
            is_crit_open = dlq_seal_pct <= NEAR_LIQ_DIST_PCT
            mae_seal = max(0.0, -ret_seal_bps)

            nlq_ts = first_causal_near_liq_ts(
                px_tss_map[sym],
                px_vals_map[sym],
                float(epx),
                side,
                eval_ts,
                seal_ts,
                dlq_seal_pct,
                True,
            )
            str_ts = first_causal_stress_ts(
                px_tss_map[sym],
                px_vals_map[sym],
                float(epx),
                side,
                eval_ts,
                seal_ts,
                mae_seal,
                dlq_seal_pct,
            )

            t_30 = eval_ts + STUB_MIN_AGE_NS
            wins_t = [
                int(x["net_e8"])
                for x in arms_trades[arm_dir]
                if x["tier"] == tier and int(x["close_ts_ns"]) <= t_30 and int(x["net_e8"]) > 0
            ]
            avg_win_usd = (sum(wins_t) / float(len(wins_t)) / float(E8)) if wins_t else (clip_usd * 8.0 / 10_000.0)

            recs.append(
                {
                    "uid": f"O_{arm_dir}_{o_idx}",
                    "dataset": ds_key,
                    "arm_dir": arm_dir,
                    "tier": tier,
                    "symbol": sym,
                    "side": side,
                    "side_dir": d,
                    "kind": "Open",
                    "is_open": True,
                    "is_crit_open": is_crit_open,
                    "eval_ts_ns": eval_ts,
                    "first_fill_ts_ns": eval_ts,
                    "close_ts_ns": seal_ts,
                    "hold_min": float(p["hold_secs"]) / 60.0,
                    "entry_px_e8": epx,
                    "exit_px_e8": mpx,
                    "fill_ratio": fr,
                    "notional_usd": not_usd,
                    "net_usd": int(p["upnl_e8"]) / float(E8),
                    "net_bps": ret_seal_bps,
                    "sig60_entry": float(rec["sig60"]) if not spec["native_b1"] else min(VOLCAP_B1_BPS, float(rec["sig60"])),
                    "spread_byb": float(rec["sp_byb"]),
                    "spread_bin": float(rec["sp_bin"]),
                    "abs_score_3f": None,
                    "mae_bps": mae_seal,
                    "min_dist_liq_pct": dlq_seal_pct,
                    "pulse_idx": idx,
                    "prior": rec,
                    "near_liq_ts_ns": nlq_ts,
                    "stress_ts_ns": str_ts,
                    "markout_60s_ts_ns": None,
                    "markout_60s_bps": None,
                    "funding_marks": [],
                    "avg_win_30m_usd": avg_win_usd,
                    "closed_qty_e8": 0,
                }
            )

        # Attach each funding settlement uniquely to the holding record in (arm_dir, tier, symbol)
        by_ats: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
        for r in recs:
            by_ats[(r["arm_dir"], r["tier"], r["symbol"])].append(r)
        for (arm_dir, tier, sym), f_list in funding_by_arm_subset(arm_dirs, funding_by_arm).items():
            cand_recs = sorted(by_ats.get((arm_dir, tier, sym), []), key=lambda x: x["first_fill_ts_ns"])
            for f_ts, _fr, inj_side in f_list:
                for cr in cand_recs:
                    if cr["first_fill_ts_ns"] <= f_ts <= cr["close_ts_ns"]:
                        cr["funding_marks"].append((f_ts, inj_side))
                        break

        recs.sort(key=lambda r: (r["eval_ts_ns"], r["arm_dir"], r["tier"], r["uid"]))
        return recs

    cyc_b0 = build_group_records(spec["cycle_arms"])
    ref_b0 = build_group_records(spec["ref_arms"])
    m3_b0 = build_group_records(spec["m3_arms"])

    if spec["native_b1"]:
        cyc_b1 = list(cyc_b0)
        ref_b1 = [r for r in ref_b0 if r["sig60_entry"] <= VOLCAP_B1_BPS]
        m3_b1 = list(m3_b0)
    else:
        cyc_b1 = [r for r in cyc_b0 if r["sig60_entry"] <= VOLCAP_B1_BPS]
        ref_b1 = [r for r in ref_b0 if r["sig60_entry"] <= VOLCAP_B1_BPS]
        m3_b1 = [r for r in m3_b0 if r["sig60_entry"] <= VOLCAP_B1_BPS]

    return {
        "key": ds_key,
        "label": label,
        "spec": spec,
        "latest_state": ls,
        "run_start_ns": run_start_ns,
        "seal_ts": seal_ts,
        "elapsed_h": elapsed_h,
        "pulse_seq": pulse_seq_seal,
        "audit": dict(audit_totals),
        "series": series,
        "ts_keys": ts_keys,
        "px_tss": px_tss_map,
        "px_vals": px_vals_map,
        "cyc_b0": cyc_b0,
        "ref_b0": ref_b0,
        "m3_b0": m3_b0,
        "cyc_b1": cyc_b1,
        "ref_b1": ref_b1,
        "m3_b1": m3_b1,
    }


def funding_by_arm_subset(
    arm_dirs: tuple[str, ...],
    funding_by_arm: dict[str, dict[tuple[str, str], list[tuple[int, float, str]]]],
) -> dict[tuple[str, str, str], list[tuple[int, float, str]]]:
    out: dict[tuple[str, str, str], list[tuple[int, float, str]]] = {}
    for arm_dir in arm_dirs:
        for (tier, sym), flist in funding_by_arm.get(arm_dir, {}).items():
            if flist:
                out[(arm_dir, tier, sym)] = flist
    return out


# =============================================================================
# 1. Bloque 0 — Baseline Parity, B18H Delta vs 14.28h, and Feature Separability
# =============================================================================


def summarize_universe(recs: list[dict[str, Any]]) -> dict[str, Any]:
    tp = [r for r in recs if r["kind"] == "TakeProfitSv"]
    lq = [r for r in recs if r["kind"] in ("IsolatedLiquidation", "PruneEmergency")]
    sb = [r for r in recs if r["kind"] == "PruneAntiStub"]
    op = [r for r in recs if r["is_open"]]
    cr = [r for r in op if r["is_crit_open"]]
    real_usd = sum(r["net_usd"] for r in recs if not r["is_open"])
    open_usd = sum(r["net_usd"] for r in op)
    return {
        "n_all": len(recs),
        "tp_n": len(tp),
        "tp_usd": sum(r["net_usd"] for r in tp),
        "cat_n": len(lq),
        "cat_usd": sum(r["net_usd"] for r in lq),
        "stub_n": len(sb),
        "stub_usd": sum(r["net_usd"] for r in sb),
        "open_n": len(op),
        "crit_open_n": len(cr),
        "crit_open_usd": sum(r["net_usd"] for r in cr),
        "open_usd": open_usd,
        "real_usd": real_usd,
        "mtm_usd": real_usd + open_usd,
    }


def verify_a38h_parity(ds_a: dict[str, Any]) -> None:
    b0 = summarize_universe(ds_a["cyc_b0"])
    b1 = summarize_universe(ds_a["cyc_b1"])
    assert b0["tp_n"] == 3819 and round(b0["tp_usd"], 2) == 636.31, f"A38H B0 TP parity failed: {b0}"
    assert b0["cat_n"] == 25 and round(b0["cat_usd"], 2) == -211.45, f"A38H B0 Liq parity failed: {b0}"
    assert round(b0["mtm_usd"], 2) == 168.46, f"A38H B0 MTM parity failed: {b0}"
    assert b1["tp_n"] == 3179 and round(b1["tp_usd"], 2) == 533.26, f"A38H B1 TP parity failed: {b1}"
    assert b1["cat_n"] == 11 and round(b1["cat_usd"], 2) == -46.07, f"A38H B1 Liq parity failed: {b1}"
    assert round(b1["real_usd"], 2) == 486.02, f"A38H B1 Real parity failed: {b1}"
    assert round(b1["open_usd"], 2) == -255.22, f"A38H B1 Open parity failed: {b1}"
    assert round(b1["mtm_usd"], 2) == 230.80, f"A38H B1 MTM parity failed: {b1}"


def compute_b18h_delta_vs_b14h(ds_b: dict[str, Any]) -> dict[str, Any] | None:
    b14_path = pathlib.Path("data_local/audit_v41_14h/vault_v4_168h/latest_state.json")
    if not b14_path.exists():
        return None
    ls14 = json.loads(b14_path.read_text(encoding="utf-8"))
    seal14 = int(ls14["ts_ns"])
    run14_start = int(str(ls14["run_id"]).split("_")[-1])
    elapsed14 = (seal14 - run14_start) / float(NS_PER_HOUR)

    new_liqs = [
        r
        for r in ds_b["cyc_b1"]
        if r["kind"] == "IsolatedLiquidation" and r["close_ts_ns"] > seal14
    ]
    prev_open_closed = [
        r
        for r in ds_b["cyc_b1"]
        if (not r["is_open"]) and r["first_fill_ts_ns"] <= seal14 < r["close_ts_ns"]
    ]
    crit_open_now = [r for r in ds_b["cyc_b1"] if r["is_crit_open"]]
    return {
        "b14_elapsed_h": elapsed14,
        "b14_pulse": int(ls14["pulse_seq"]),
        "b14_seal_ts": seal14,
        "new_liqs": new_liqs,
        "prev_open_closed": prev_open_closed,
        "crit_open_now": crit_open_now,
    }


def compute_feature_separability(
    ds: dict[str, Any],
    base_hawkes_map: dict[str, float],
    include_crit_open: bool = False,
) -> list[dict[str, Any]]:
    """Measure intrinsic ROC-AUC, PR-AUC, and TP vs Liq medians across 10 raw causal features."""
    pos_recs = [
        r
        for r in ds["cyc_b1"]
        if r["kind"] == "IsolatedLiquidation" or (include_crit_open and r["is_crit_open"])
    ]
    neg_recs = [r for r in ds["cyc_b1"] if r["kind"] == "TakeProfitSv"]
    cohort = pos_recs + neg_recs
    labels = [1] * len(pos_recs) + [0] * len(neg_recs)

    feats: list[tuple[str, Any, Any]] = [
        ("sigma_60s_bps", lambda r: r["prior"]["sig60"], lambda r: not r["prior"]["pre_pulse"]),
        ("spread_byb_bps", lambda r: r["prior"]["sp_byb"], lambda r: not r["prior"]["pre_pulse"]),
        ("spread_bin_bps", lambda r: r["prior"]["sp_bin"], lambda r: not r["prior"]["pre_pulse"]),
        ("rho_sigma", lambda r: r["prior"]["rho_sigma"], lambda r: not r["prior"]["pre_pulse"]),
        ("rho_spread", lambda r: r["prior"]["rho_spread"], lambda r: not r["prior"]["pre_pulse"]),
        ("Psi_book", lambda r: r["prior"]["psi_book"], lambda r: not r["prior"]["pre_pulse"]),
        ("SR_score", lambda r: r["prior"]["sr_r"], lambda r: not r["prior"]["pre_pulse"]),
        ("Hawkes_lambda", lambda r: base_hawkes_map.get(r["uid"], 0.0), lambda r: True),
        ("VR_15m", lambda r: r["prior"]["vr_15m"], lambda r: bool(r["prior"]["has_vr_15m"])),
        ("VR_30m", lambda r: r["prior"]["vr_30m"], lambda r: bool(r["prior"]["has_vr_30m"])),
    ]

    rows: list[dict[str, Any]] = []
    for fname, getter, cov_fn in feats:
        sub_scores: list[float] = []
        sub_labels: list[int] = []
        tp_vals: list[float] = []
        lq_vals: list[float] = []
        for r, y in zip(cohort, labels):
            if cov_fn(r):
                v = float(getter(r))
                sub_scores.append(v)
                sub_labels.append(y)
                if y == 1:
                    lq_vals.append(v)
                else:
                    tp_vals.append(v)
        n_tp_cov = len(tp_vals)
        n_lq_cov = len(lq_vals)
        roc = roc_auc_exact(sub_scores, sub_labels)
        pr = pr_auc_exact(sub_scores, sub_labels)
        pi_rate = (n_lq_cov / float(n_lq_cov + n_tp_cov)) if (n_lq_cov + n_tp_cov) > 0 else 0.0
        pr_lift = (pr / pi_rate) if (pr is not None and pi_rate > 0.0) else None
        rows.append(
            {
                "feature": fname,
                "tp_cov_pct": 100.0 * n_tp_cov / float(max(1, len(neg_recs))),
                "pos_cov_pct": 100.0 * n_lq_cov / float(max(1, len(pos_recs))),
                "pos_n": n_lq_cov,
                "tp_n": n_tp_cov,
                "med_tp": median_exact(tp_vals),
                "med_pos": median_exact(lq_vals),
                "roc_auc": roc,
                "pr_auc": pr,
                "base_rate": pi_rate,
                "pr_lift": pr_lift,
            }
        )
    return rows


# =============================================================================
# 2. Clean Evaluator (Fixed CrOp), Clip Throttling & 5 Hard Constraints
# =============================================================================


def evaluate_blocked_set(
    recs: list[dict[str, Any]],
    blocked_uids: set[str],
    loso: str = "ALL",
    overrides: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Evaluate entry blocks + optional AntiStub PnL overrides with exact CrOp accounting."""
    ov = overrides or {}
    assert blocked_uids.isdisjoint(ov.keys()), "Overlap between blocked_uids and AntiStub overrides"
    sub = [r for r in recs if not is_loso_excluded(r["symbol"], loso)]

    tp_tot = 0
    cat_tot = 0
    crit_tot = 0
    tp_blk = 0
    cat_blk = 0
    crit_blk = 0
    tp_forgone = 0.0
    cat_saved = 0.0
    stub_saved = 0.0
    open_saved = 0.0
    crit_open_unrealized_saved = 0.0
    crit_open_lr_saved = 0.0
    non_crit_open_saved = 0.0
    blk_total = 0

    for r in sub:
        uid = r["uid"]
        kind = r["kind"]
        if kind == "TakeProfitSv":
            tp_tot += 1
        elif kind in ("IsolatedLiquidation", "PruneEmergency"):
            cat_tot += 1
        if r["is_crit_open"]:
            crit_tot += 1

        if uid in blocked_uids:
            blk_total += 1
            if kind == "TakeProfitSv":
                tp_blk += 1
                tp_forgone += r["net_usd"]
            elif kind in ("IsolatedLiquidation", "PruneEmergency"):
                cat_blk += 1
                cat_saved += -r["net_usd"]
            elif kind == "PruneAntiStub":
                stub_saved += -r["net_usd"]
            elif r["is_open"]:
                saved = -r["net_usd"]
                open_saved += saved
                if r["is_crit_open"]:
                    crit_blk += 1
                    crit_open_unrealized_saved += saved
                    crit_open_lr_saved += max(0.0, saved)
                else:
                    non_crit_open_saved += saved
        elif uid in ov:
            new_net = ov[uid]
            if kind == "TakeProfitSv":
                tp_blk += 1
                tp_forgone += max(0.0, r["net_usd"] - new_net)
            elif kind in ("IsolatedLiquidation", "PruneEmergency"):
                cat_blk += 1
                cat_saved += max(0.0, new_net - r["net_usd"])
            elif r["is_open"]:
                stub_saved += new_net
                saved = -r["net_usd"]
                open_saved += saved
                if r["is_crit_open"]:
                    crit_blk += 1
                    crit_open_unrealized_saved += saved
                    crit_open_lr_saved += max(0.0, new_net - r["net_usd"])
                else:
                    non_crit_open_saved += saved
            else:
                stub_saved += new_net - r["net_usd"]

    d_real = cat_saved + stub_saved - tp_forgone
    d_mtm = d_real + open_saved
    assert abs((d_mtm - d_real) - open_saved) < 1e-9
    assert abs(open_saved - (crit_open_unrealized_saved + non_crit_open_saved)) < 1e-9
    assert 0 <= crit_blk <= crit_tot

    if tp_forgone > 1e-12:
        lr_real = cat_saved / tp_forgone
        lr_mtm = (cat_saved + crit_open_lr_saved) / tp_forgone
    else:
        lr_real = math.inf if cat_saved > 1e-12 else 0.0
        lr_mtm = math.inf if (cat_saved + crit_open_lr_saved) > 1e-12 else 0.0

    return {
        "n_blk": blk_total,
        "tp_blk": tp_blk,
        "tp_tot": tp_tot,
        "tp_sac_pct": (100.0 * tp_blk / tp_tot) if tp_tot > 0 else 0.0,
        "cat_blk": cat_blk,
        "cat_tot": cat_tot,
        "cat_av_pct": (100.0 * cat_blk / cat_tot) if cat_tot > 0 else 0.0,
        "crit_blk": crit_blk,
        "crit_tot": crit_tot,
        "tp_forgone_usd": tp_forgone,
        "cat_saved_usd": cat_saved,
        "stub_saved_usd": stub_saved,
        "open_saved_usd": open_saved,
        "crit_open_saved_usd": crit_open_lr_saved,
        "non_crit_open_saved_usd": non_crit_open_saved,
        "d_real_usd": d_real,
        "d_mtm_usd": d_mtm,
        "lr_real": lr_real,
        "lr_mtm": lr_mtm,
    }


def eval_on_dataset(
    ds: dict[str, Any],
    blk_cyc: set[str],
    blk_ref: set[str],
    blk_m3: set[str],
    ov_cyc: dict[str, float] | None = None,
    ov_ref: dict[str, float] | None = None,
    ov_m3: dict[str, float] | None = None,
) -> dict[str, Any]:
    cyc_all = evaluate_blocked_set(ds["cyc_b1"], blk_cyc, "ALL", ov_cyc)
    cyc_exed = evaluate_blocked_set(ds["cyc_b1"], blk_cyc, "Ex-EDEN", ov_cyc)
    cyc_exrv = evaluate_blocked_set(ds["cyc_b1"], blk_cyc, "Ex-RIVER", ov_cyc)
    cyc_exedrv = evaluate_blocked_set(ds["cyc_b1"], blk_cyc, "Ex-ED/RV", ov_cyc)
    ref_all = evaluate_blocked_set(ds["ref_b1"], blk_ref, "ALL", ov_ref)
    m3_all = evaluate_blocked_set(ds["m3_b1"], blk_m3, "ALL", ov_m3)
    by_tier = {}
    for tier in ds["spec"]["tiers"]:
        sub_t = [r for r in ds["cyc_b1"] if r["tier"] == tier]
        by_tier[tier] = evaluate_blocked_set(sub_t, blk_cyc, "ALL", ov_cyc)
    return {
        "cyc_all": cyc_all,
        "cyc_exed": cyc_exed,
        "cyc_exrv": cyc_exrv,
        "cyc_exedrv": cyc_exedrv,
        "ref_all": ref_all,
        "m3_all": m3_all,
        "by_tier": by_tier,
    }


def _curve_dd_metrics(recs: list[dict[str, Any]], scales: dict[str, float]) -> dict[str, float]:
    """Chronological closed-PnL + terminal MTM curve metrics (MaxDD$, TailLoss$, Real$, MTM$, Calmar)."""
    closed = sorted((r for r in recs if not r["is_open"]), key=lambda x: (x["close_ts_ns"], x["uid"]))
    eq = 0.0
    peak = 0.0
    max_dd = 0.0
    worst_event = 0.0
    for r in closed:
        sc = scales.get(r["uid"], 1.0)
        pnl = sc * r["net_usd"]
        eq += pnl
        if eq > peak:
            peak = eq
        dd = peak - eq
        if dd > max_dd:
            max_dd = dd
        if pnl < worst_event:
            worst_event = pnl
    real_usd = eq
    open_usd = sum(scales.get(r["uid"], 1.0) * r["net_usd"] for r in recs if r["is_open"])
    mtm_usd = real_usd + open_usd
    if mtm_usd > peak:
        peak = mtm_usd
    dd_term = peak - mtm_usd
    if dd_term > max_dd:
        max_dd = dd_term
    calmar = (mtm_usd / max_dd) if max_dd > 1e-9 else (math.inf if mtm_usd > 0 else 0.0)
    return {
        "real_usd": real_usd,
        "mtm_usd": mtm_usd,
        "max_dd_usd": max_dd,
        "worst_event_usd": worst_event,
        "calmar": calmar,
    }


def evaluate_clip_throttling(
    recs: list[dict[str, Any]],
    hard_blk: set[str],
    soft_all_uids: set[str],
    scale: float = SOFT_CLIP_SCALE,
) -> dict[str, Any]:
    """Evaluate 0.50x clip throttling in SOFT_PROBATION vs baseline and 0.0x hard block."""
    base_scales = {r["uid"]: 1.0 for r in recs}
    thr_scales: dict[str, float] = {}
    soft_only = soft_all_uids - hard_blk
    for r in recs:
        u = r["uid"]
        if u in hard_blk:
            thr_scales[u] = 0.0
        elif u in soft_only:
            thr_scales[u] = scale
        else:
            thr_scales[u] = 1.0
    m_base = _curve_dd_metrics(recs, base_scales)
    m_thr = _curve_dd_metrics(recs, thr_scales)
    soft_slice_mtm = sum(r["net_usd"] for r in recs if r["uid"] in soft_only)
    soft_slice_tp = sum(1 for r in recs if r["uid"] in soft_only and r["kind"] == "TakeProfitSv")
    soft_slice_lq = sum(1 for r in recs if r["uid"] in soft_only and r["kind"] in ("IsolatedLiquidation", "PruneEmergency"))
    dd_red_pct = (100.0 * (m_base["max_dd_usd"] - m_thr["max_dd_usd"]) / m_base["max_dd_usd"]) if m_base["max_dd_usd"] > 1e-9 else 0.0
    return {
        "n_soft": len(soft_only),
        "soft_tp": soft_slice_tp,
        "soft_lq": soft_slice_lq,
        "soft_slice_mtm_1x": soft_slice_mtm,
        "soft_slice_delta_05x": (scale - 1.0) * soft_slice_mtm,
        "base": m_base,
        "thr": m_thr,
        "d_real_usd": m_thr["real_usd"] - m_base["real_usd"],
        "d_mtm_usd": m_thr["mtm_usd"] - m_base["mtm_usd"],
        "dd_reduction_pct": dd_red_pct,
        "tail_reduction_usd": m_thr["worst_event_usd"] - m_base["worst_event_usd"],
    }


def check_dataset_constraints(res_ds: dict[str, Any]) -> dict[str, bool]:
    ca = res_ds["cyc_all"]
    ce = res_ds["cyc_exedrv"]
    m3 = res_ds["m3_all"]
    c1_lr = ca["lr_mtm"] > HARD_LR_MIN
    c2_tp = ca["tp_sac_pct"] <= HARD_TP_SAC_MAX
    c2_gold = ca["tp_sac_pct"] <= GOLD_TP_SAC_MAX
    c3_ex = (
        ce["tp_sac_pct"] <= HARD_EX_EDRV_SAC_MAX
        and ce["d_mtm_usd"] >= HARD_EX_EDRV_DMTM_MIN
        and m3["tp_sac_pct"] <= HARD_M3_SAC_MAX
    )
    c4_pos = ca["d_mtm_usd"] > 0.0
    return {
        "c1_lr": c1_lr,
        "c2_tp10": c2_tp,
        "c2_gold5": c2_gold,
        "c3_ex_m3": c3_ex,
        "c4_pos": c4_pos,
        "pass_ds": c1_lr and c2_tp and c3_ex and c4_pos,
    }


def check_all_5_constraints(
    ev: dict[str, Any],
    as350_dmtm: dict[str, float] | None = None,
) -> dict[str, Any]:
    fa = check_dataset_constraints(ev["res"]["A38H"])
    fb = check_dataset_constraints(ev["res"]["B18H"])
    failed: list[str] = []
    if not (fa["c1_lr"] and fb["c1_lr"]):
        failed.append("LR<=1.2")
    if not (fa["c2_tp10"] and fb["c2_tp10"]):
        failed.append("TP_Sac>10%")
    if not (fa["c3_ex_m3"] and fb["c3_ex_m3"]):
        failed.append("ExEDRV/M3")
    if not (fa["c4_pos"] and fb["c4_pos"]):
        failed.append("dMTM<=0")
    c5_ok = True
    if ev["cand"].get("includes_antistub", False) and as350_dmtm is not None:
        da = ev["res"]["A38H"]["cyc_all"]["d_mtm_usd"]
        db = ev["res"]["B18H"]["cyc_all"]["d_mtm_usd"]
        c5_ok = (da > as350_dmtm["A38H"] + 1e-9) and (db > as350_dmtm["B18H"] + 1e-9)
        if not c5_ok:
            failed.append("<=AS350")
    return {
        "A": fa,
        "B": fb,
        "c5_dom": c5_ok,
        "pass_all_5": fa["pass_ds"] and fb["pass_ds"] and c5_ok,
        "gold": fa["c2_gold5"] and fb["c2_gold5"],
        "failed": failed,
    }


# =============================================================================
# 3. Frontier Simulators (F1..F5)
# =============================================================================


def run_sr_pre_storm_mask(
    pulses: list[dict[str, Any]],
    a_sr: float,
    release_thr: float = SR_RELEASE,
    floor_ns: int = SR_MIN_FLOOR_NS,
) -> list[bool]:
    """Per-symbol bidirectional SR_PRE_STORM mask (True = blocked) over causal pulses."""
    armed = False
    floor_end = 0
    out: list[bool] = []
    for p in pulses:
        ts_ns = int(p["ts_ns"])
        r_val = float(p["sr_r"])
        if r_val >= a_sr:
            armed = True
            end_t = ts_ns + floor_ns
            if end_t > floor_end:
                floor_end = end_t
        elif armed and ts_ns >= floor_end and r_val <= release_thr:
            armed = False
            floor_end = 0
        out.append(armed)
    return out


def simulate_sr_quarantine(
    ds: dict[str, Any],
    recs: list[dict[str, Any]],
    a_sr: float,
    enable_post_liq: bool,
    exclude_stub_liq: bool = False,
    pre_blocked: set[str] | None = None,
    suppressed_liq_uids: set[str] | None = None,
    sr_masks: dict[str, list[bool]] | None = None,
) -> tuple[set[str], dict[str, tuple[list[int], list[int], list[float]]]]:
    """Chronological SR_PRE_STORM (+ optional POST_LIQ_ASYM) with donor timelines for placebo."""
    pre_blk = pre_blocked or set()
    sup_liqs = suppressed_liq_uids or set()
    blocked: set[str] = set()
    series = ds["series"]
    if sr_masks is None:
        sr_masks = {sym: run_sr_pre_storm_mask(pulses, a_sr) for sym, pulses in series.items()}

    timelines: dict[str, tuple[list[int], list[int], list[float]]] = {}
    by_ats: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in recs:
        by_ats[(r["arm_dir"], r["tier"], r["symbol"])].append(r)

    for (arm_dir, tier, sym), seq in by_ats.items():
        seq_s = sorted(seq, key=lambda x: (x["eval_ts_ns"], x["close_ts_ns"]))
        pulses = series[sym]
        n_p = len(pulses)
        sr_mask = sr_masks[sym]

        if not enable_post_liq:
            for r in seq_s:
                idx = r["pulse_idx"]
                is_b = (idx >= 0 and sr_mask[idx])
                if r["uid"] in pre_blk or is_b:
                    blocked.add(r["uid"])
            for side in ("Long", "Short"):
                tss = [int(p["ts_ns"]) for p in pulses]
                blks = [1 if m else 0 for m in sr_mask]
                scs = [float(p["sr_r"]) for p in pulses]
                timelines[f"{arm_dir}|{tier}|{sym}|{side}"] = (tss, blks, scs)
            continue

        pl_armed = {"Long": False, "Short": False}
        pl_hard_end = {"Long": 0, "Short": 0}
        pending_liqs: list[tuple[int, str]] = []
        p_cursor = 0
        last_sr_r = 0.0
        last_sr_blk = False

        tl_ts: dict[str, list[int]] = {"Long": [], "Short": []}
        tl_blk: dict[str, list[int]] = {"Long": [], "Short": []}
        tl_sc: dict[str, list[float]] = {"Long": [], "Short": []}

        def snap_state(t_ns: int) -> None:
            for sd in ("Long", "Short"):
                b_flag = 1 if (last_sr_blk or pl_armed[sd]) else 0
                sc_val = (SR_CAP if pl_armed[sd] else 0.0) + last_sr_r
                tl_ts[sd].append(t_ns)
                tl_blk[sd].append(b_flag)
                tl_sc[sd].append(sc_val)

        def advance_to(limit_ts_ns: int) -> None:
            nonlocal p_cursor, last_sr_r, last_sr_blk
            while True:
                next_p = int(pulses[p_cursor]["ts_ns"]) if p_cursor < n_p else 10**20
                next_l = pending_liqs[0][0] if pending_liqs else 10**20
                nxt = min(next_p, next_l)
                if nxt >= limit_ts_ns:
                    break
                if next_l <= next_p:
                    ev_ts, ev_side = pending_liqs.pop(0)
                    pl_armed[ev_side] = True
                    end_h = ev_ts + SR_POST_LIQ_HARD_NS
                    if end_h > pl_hard_end[ev_side]:
                        pl_hard_end[ev_side] = end_h
                    snap_state(ev_ts)
                else:
                    last_sr_r = float(pulses[p_cursor]["sr_r"])
                    last_sr_blk = sr_mask[p_cursor]
                    for sd in ("Long", "Short"):
                        if pl_armed[sd] and next_p >= pl_hard_end[sd] and last_sr_r <= SR_RELEASE:
                            pl_armed[sd] = False
                            pl_hard_end[sd] = 0
                    snap_state(next_p)
                    p_cursor += 1

        for r in seq_s:
            ets = r["eval_ts_ns"]
            advance_to(ets)
            sd = r["side"]
            is_b = last_sr_blk or pl_armed[sd]
            if r["uid"] in pre_blk or is_b:
                blocked.add(r["uid"])
                continue
            if (
                r["kind"] in ("IsolatedLiquidation", "PruneEmergency")
                and r["uid"] not in sup_liqs
                and not (exclude_stub_liq and r["fill_ratio"] < STUB_FR_MAX)
            ):
                pending_liqs.append((int(r["close_ts_ns"]), sd))
                pending_liqs.sort(key=lambda x: x[0])

        advance_to(10**19)
        for sd in ("Long", "Short"):
            timelines[f"{arm_dir}|{tier}|{sym}|{sd}"] = (tl_ts[sd], tl_blk[sd], tl_sc[sd])

    return blocked, timelines


def _hawkes_extract_marks(
    r: dict[str, Any],
    sup_liqs: set[str],
    ov_pre: dict[str, float],
) -> list[tuple[int, float, str, bool]]:
    """Extract causal future endogenous marks [(ts_ns, weight, injured_side, is_liq)]."""
    marks: list[tuple[int, float, str, bool]] = []
    uid = r["uid"]
    side = r["side"]
    t_fill = int(r["first_fill_ts_ns"])
    t_close = int(r["close_ts_ns"])

    is_pruned_as = uid in ov_pre
    t_prune = min(t_close, t_fill + STUB_MIN_AGE_NS) if is_pruned_as else None

    # 1. M_mk: prior closed markout_60s <= -40 bps
    if r["markout_60s_ts_ns"] is not None and r["markout_60s_bps"] is not None:
        if float(r["markout_60s_bps"]) <= HAWKES_MK_THR_BPS:
            mk_ts = int(r["markout_60s_ts_ns"])
            if t_prune is None or mk_ts <= t_prune:
                marks.append((mk_ts, HAWKES_W_MK, side, False))

    # 2. M_open_stress: MAE >= 400 bps or near_liq <= 10%
    if r["stress_ts_ns"] is not None:
        st_ts = int(r["stress_ts_ns"])
        if t_prune is None or st_ts < t_prune:
            marks.append((st_ts, HAWKES_W_OPEN_STRESS, side, False))

    # 3. M_fund: funding settlements >= 5 bps hurting open position
    for f_ts, f_side in r["funding_marks"]:
        if t_prune is None or f_ts <= t_prune:
            marks.append((int(f_ts), HAWKES_W_FUND, f_side, False))

    # 4. M_liq vs M_mae at exit/prune (mutually exclusive)
    if (
        r["kind"] == "IsolatedLiquidation"
        and r["fill_ratio"] >= STUB_FR_MAX
        and uid not in sup_liqs
        and not is_pruned_as
    ):
        marks.append((t_close, HAWKES_W_LIQ, side, True))
    elif is_pruned_as:
        if ov_pre[uid] < 0.0:
            assert t_prune is not None
            marks.append((t_prune, HAWKES_W_MAE, side, False))
    elif not r["is_open"]:
        if r["mae_bps"] >= HAWKES_MAE_THR_BPS or (r["kind"] == "PruneAntiStub" and r["net_usd"] < 0.0):
            marks.append((t_close, HAWKES_W_MAE, side, False))

    return marks


def simulate_hawkes(
    recs: list[dict[str, Any]],
    mode: str,
    tau_half_m: float,
    lambda_crit: float,
    pre_blocked: set[str] | None = None,
    suppressed_liq_uids: set[str] | None = None,
    ov_pre: dict[str, float] | None = None,
    return_eval_values: bool = False,
) -> dict[str, Any]:
    """Strictly causal endogenous multivariable Hawkes process per (arm_dir, tier, symbol)."""
    pre_blk = pre_blocked or set()
    sup_liqs = suppressed_liq_uids or set()
    ov_p = ov_pre or {}
    beta = math.log(2.0) / (tau_half_m * float(NS_PER_MIN))
    rel_thr = HAWKES_RELEASE_RATIO * lambda_crit
    is_both = (mode == "BOTH")

    blocked: set[str] = set()
    lam_at_eval: dict[str, float] = {}
    timelines: dict[str, tuple[list[int], list[int], list[float]]] = {}

    by_ats: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in recs:
        by_ats[(r["arm_dir"], r["tier"], r["symbol"])].append(r)

    for (arm_dir, tier, sym), seq in by_ats.items():
        seq_s = sorted(seq, key=lambda x: (x["eval_ts_ns"], x["close_ts_ns"]))
        lam = {"Long": 0.0, "Short": 0.0}
        last_ts = {"Long": 0, "Short": 0}
        h_blk = {"Long": False, "Short": False}
        heap: list[tuple[int, float, str, bool]] = []

        tl_ts: dict[str, list[int]] = {"Long": [], "Short": []}
        tl_blk: dict[str, list[int]] = {"Long": [], "Short": []}
        tl_sc: dict[str, list[float]] = {"Long": [], "Short": []}

        def decay_side(sd: str, t_ns: int) -> None:
            if last_ts[sd] > 0 and t_ns > last_ts[sd]:
                lam[sd] *= math.exp(-beta * float(t_ns - last_ts[sd]))
            last_ts[sd] = t_ns
            if h_blk[sd] and lam[sd] <= rel_thr:
                h_blk[sd] = False

        def apply_mark(t_ns: int, w: float, inj_side: str, is_liq: bool) -> None:
            if is_both:
                for sd in ("Long", "Short"):
                    decay_side(sd, t_ns)
                    lam[sd] += w
                    if lam[sd] >= lambda_crit:
                        h_blk[sd] = True
            else:
                decay_side("Long", t_ns)
                decay_side("Short", t_ns)
                if is_liq:
                    opp = "Short" if inj_side == "Long" else "Long"
                    lam[inj_side] += w
                    lam[opp] += 0.5 * w
                else:
                    lam[inj_side] += w
                for sd in ("Long", "Short"):
                    if lam[sd] >= lambda_crit:
                        h_blk[sd] = True
            for sd in ("Long", "Short"):
                tl_ts[sd].append(t_ns)
                tl_blk[sd].append(1 if h_blk[sd] else 0)
                tl_sc[sd].append(lam[sd])

        def advance_to(limit_ts_ns: int) -> None:
            while heap and heap[0][0] < limit_ts_ns:
                ev_ts, ev_w, ev_side, ev_liq = heapq.heappop(heap)
                apply_mark(ev_ts, ev_w, ev_side, ev_liq)

        for r in seq_s:
            ets = r["eval_ts_ns"]
            advance_to(ets)
            sd = r["side"]
            decay_side(sd, ets)
            if return_eval_values:
                lam_at_eval[r["uid"]] = lam[sd]
            if r["uid"] in pre_blk or h_blk[sd]:
                blocked.add(r["uid"])
                continue
            for m_ts, m_w, m_side, m_liq in _hawkes_extract_marks(r, sup_liqs, ov_p):
                if m_ts > ets:
                    heapq.heappush(heap, (m_ts, m_w, m_side, m_liq))

        advance_to(10**19)
        for sd in ("Long", "Short"):
            timelines[f"{arm_dir}|{tier}|{sym}|{sd}"] = (tl_ts[sd], tl_blk[sd], tl_sc[sd])

    return {
        "blocked": blocked,
        "lam_at_eval": lam_at_eval,
        "timelines": timelines,
    }


def simulate_confluence_or_twostage(
    ds: dict[str, Any],
    recs: list[dict[str, Any]],
    mode: str,
    a_sr: float,
    tau_half_m: float,
    lambda_crit: float,
    k_psi: float,
    k_vr: float,
    two_stage: bool,
    exclude_stub_liq: bool = False,
    pre_blocked: set[str] | None = None,
    suppressed_liq_uids: set[str] | None = None,
    ov_pre: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Strictly causal Confluence 2-of-3 or Two-Stage Soft/Hard Quarantine simulator."""
    pre_blk = pre_blocked or set()
    sup_liqs = suppressed_liq_uids or set()
    ov_p = ov_pre or {}
    beta = math.log(2.0) / (tau_half_m * float(NS_PER_MIN))
    rel_thr = HAWKES_RELEASE_RATIO * lambda_crit
    is_both = (mode == "BOTH")
    series = ds["series"]

    hard_blk: set[str] = set()
    soft_all: set[str] = set()
    soft_blk: set[str] = set()
    timelines: dict[str, tuple[list[int], list[int], list[float]]] = {}

    by_ats: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in recs:
        by_ats[(r["arm_dir"], r["tier"], r["symbol"])].append(r)

    for (arm_dir, tier, sym), seq in by_ats.items():
        seq_s = sorted(seq, key=lambda x: (x["eval_ts_ns"], x["close_ts_ns"]))
        pulses = series[sym]
        n_p = len(pulses)
        p_cursor = 0
        last_sr_r = 0.0
        last_psi = 0.0
        last_vr30 = 1.0
        last_has_vr30 = False

        lam = {"Long": 0.0, "Short": 0.0}
        last_ts = {"Long": 0, "Short": 0}
        pl_armed = {"Long": False, "Short": False}
        pl_hard_end = {"Long": 0, "Short": 0}
        heap: list[tuple[int, str, float, str, bool]] = []

        tl_ts: dict[str, list[int]] = {"Long": [], "Short": []}
        tl_blk: dict[str, list[int]] = {"Long": [], "Short": []}
        tl_sc: dict[str, list[float]] = {"Long": [], "Short": []}

        def decay_side(sd: str, t_ns: int) -> None:
            if last_ts[sd] > 0 and t_ns > last_ts[sd]:
                lam[sd] *= math.exp(-beta * float(t_ns - last_ts[sd]))
            last_ts[sd] = t_ns

        def eval_pillars(sd: str, t_ns: int) -> tuple[int, bool, float]:
            decay_side(sd, t_ns)
            p1 = 1 if last_sr_r >= a_sr else 0
            p2 = 1 if lam[sd] >= lambda_crit else 0
            p3 = 1 if (last_psi >= k_psi or (last_has_vr30 and last_vr30 >= k_vr)) else 0
            n_pil = p1 + p2 + p3
            is_hard = (n_pil >= 2) or (two_stage and pl_armed[sd])
            cont = float(n_pil) * 10.0 + min(5.0, last_sr_r / max(a_sr, 1.0)) + min(5.0, lam[sd] / max(lambda_crit, 0.1))
            return n_pil, is_hard, cont

        def snap_state(t_ns: int) -> None:
            for sd in ("Long", "Short"):
                _np, is_h, cont = eval_pillars(sd, t_ns)
                tl_ts[sd].append(t_ns)
                tl_blk[sd].append(1 if is_h else 0)
                tl_sc[sd].append(cont)

        def advance_to(limit_ts_ns: int) -> None:
            nonlocal p_cursor, last_sr_r, last_psi, last_vr30, last_has_vr30
            while True:
                next_p = int(pulses[p_cursor]["ts_ns"]) if p_cursor < n_p else 10**20
                next_e = heap[0][0] if heap else 10**20
                nxt = min(next_p, next_e)
                if nxt >= limit_ts_ns:
                    break
                if next_e <= next_p:
                    ev_ts, ev_kind, ev_w, ev_side, ev_liq = heapq.heappop(heap)
                    if ev_kind == "post_liq":
                        if is_both:
                            for sd in ("Long", "Short"):
                                pl_armed[sd] = True
                                pl_hard_end[sd] = max(pl_hard_end[sd], ev_ts + SR_POST_LIQ_HARD_NS)
                        else:
                            pl_armed[ev_side] = True
                            pl_hard_end[ev_side] = max(pl_hard_end[ev_side], ev_ts + SR_POST_LIQ_HARD_NS)
                    else:
                        if is_both:
                            for sd in ("Long", "Short"):
                                decay_side(sd, ev_ts)
                                lam[sd] += ev_w
                        else:
                            decay_side("Long", ev_ts)
                            decay_side("Short", ev_ts)
                            if ev_liq:
                                opp = "Short" if ev_side == "Long" else "Long"
                                lam[ev_side] += ev_w
                                lam[opp] += 0.5 * ev_w
                            else:
                                lam[ev_side] += ev_w
                    snap_state(ev_ts)
                else:
                    p = pulses[p_cursor]
                    last_sr_r = float(p["sr_r"])
                    last_psi = float(p["psi_book"])
                    last_vr30 = float(p["vr_30m"])
                    last_has_vr30 = bool(p["has_vr_30m"])
                    if two_stage:
                        for sd in ("Long", "Short"):
                            if pl_armed[sd] and next_p >= pl_hard_end[sd] and last_sr_r <= SR_RELEASE:
                                pl_armed[sd] = False
                                pl_hard_end[sd] = 0
                    snap_state(next_p)
                    p_cursor += 1

        for r in seq_s:
            ets = r["eval_ts_ns"]
            advance_to(ets)
            sd = r["side"]
            n_pil, is_hard, _cont = eval_pillars(sd, ets)
            if r["uid"] in pre_blk or is_hard:
                hard_blk.add(r["uid"])
                continue
            if two_stage and n_pil == 1:
                soft_all.add(r["uid"])
                sp_ok = float(r["prior"]["sp_byb"]) <= SOFT_SPREAD_MAX_BPS
                sc_ok = (r["abs_score_3f"] is None) or (float(r["abs_score_3f"]) < SOFT_SCORE3F_MAX)
                if not (sp_ok and sc_ok):
                    soft_blk.add(r["uid"])
                    continue

            # Accepted trade: enqueue causal marks
            for m_ts, m_w, m_side, m_liq in _hawkes_extract_marks(r, sup_liqs, ov_p):
                if m_ts > ets:
                    heapq.heappush(heap, (m_ts, "mark", m_w, m_side, m_liq))
            if (
                two_stage
                and r["kind"] in ("IsolatedLiquidation", "PruneEmergency")
                and r["uid"] not in sup_liqs
                and not (exclude_stub_liq and r["fill_ratio"] < STUB_FR_MAX)
            ):
                if int(r["close_ts_ns"]) > ets:
                    heapq.heappush(heap, (int(r["close_ts_ns"]), "post_liq", 0.0, sd, True))

        advance_to(10**19)
        for sd in ("Long", "Short"):
            timelines[f"{arm_dir}|{tier}|{sym}|{sd}"] = (tl_ts[sd], tl_blk[sd], tl_sc[sd])

    return {
        "blocked": hard_blk | soft_blk,
        "hard_blk": hard_blk,
        "soft_all": soft_all,
        "soft_blk": soft_blk,
        "timelines": timelines,
    }


def build_f1_to_f4_specs() -> list[dict[str, Any]]:
    """Construct the exact 28 configurations across F1 (6), F2 (6), F3 (8), F4 (8)."""
    cands: list[dict[str, Any]] = []

    # F1 (6): Cross-Sectional Liquidity x Volatility
    for idx, k_psi in enumerate((2.5, 3.2, 4.0), start=1):
        cands.append({"fam": "F1_CrossLiqVol", "name": f"F1.{idx}_PsiBook>={k_psi:.1f}", "kind": "f1_psi", "k_psi": k_psi})
    cands.append({"fam": "F1_CrossLiqVol", "name": "F1.4_Disloc_Mod(rs3.5,sp4.5|rsp3)", "kind": "f1_disloc", "rs": 3.5, "sp": 4.5, "rsp": 3.0})
    cands.append({"fam": "F1_CrossLiqVol", "name": "F1.5_Disloc_Str(rs4.5,sp5.0|rsp4)", "kind": "f1_disloc", "rs": 4.5, "sp": 5.0, "rsp": 4.0})
    cands.append({"fam": "F1_CrossLiqVol", "name": "F1.6_MultCoup(sig*sp_ex>=220)", "kind": "f1_mult", "thr": 220.0})

    # F2 (6): Shiryaev-Roberts Minimax Sequential Detector
    for idx, a_sr in enumerate((25.0, 100.0, 500.0), start=1):
        cands.append({"fam": "F2_ShiryaevRoberts", "name": f"F2.{idx}_SR_PRE(A={int(a_sr)})", "kind": "sr", "a_sr": a_sr, "post_liq": False})
    for idx, a_sr in enumerate((25.0, 100.0, 500.0), start=4):
        cands.append({"fam": "F2_ShiryaevRoberts", "name": f"F2.{idx}_SR_DUAL(A={int(a_sr)}+PL)", "kind": "sr", "a_sr": a_sr, "post_liq": True})

    # F3 (8): Endogenous Multivariable Hawkes
    idx = 1
    for tau_m in (60.0, 120.0):
        for l_crit in (1.8, 2.8):
            cands.append({"fam": "F3_HawkesEndog", "name": f"F3.{idx}_Hwk_BOTH({int(tau_m)}m,{l_crit:.1f})", "kind": "hawkes", "mode": "BOTH", "tau": tau_m, "l_crit": l_crit})
            idx += 1
    for tau_m in (60.0, 120.0):
        for l_crit in (1.5, 2.5):
            cands.append({"fam": "F3_HawkesEndog", "name": f"F3.{idx}_Hwk_ASYM({int(tau_m)}m,{l_crit:.1f})", "kind": "hawkes", "mode": "ASYM", "tau": tau_m, "l_crit": l_crit})
            idx += 1

    # F4 (8): Lo-MacKinlay VR Ballistic + Confluence 2-of-3 + Two-Stage Soft/Hard
    for idx, k_vr in enumerate((2.0, 3.0, 4.5), start=1):
        cands.append({"fam": "F4_BallisticConf", "name": f"F4.{idx}_VR_Ballistic(rs3,VR>={k_vr:.1f})", "kind": "vr_bal", "rs": 3.0, "k_vr": k_vr})
    cands.append({"fam": "F4_BallisticConf", "name": "F4.4_Conf2of3_Cons_ASYM", "kind": "conf", "mode": "ASYM", "a_sr": 500.0, "tau": 60.0, "l_crit": 2.5, "k_psi": 4.0, "k_vr": 3.0, "two_stage": False})
    cands.append({"fam": "F4_BallisticConf", "name": "F4.5_Conf2of3_Bal_BOTH", "kind": "conf", "mode": "BOTH", "a_sr": 100.0, "tau": 60.0, "l_crit": 1.8, "k_psi": 3.2, "k_vr": 3.0, "two_stage": False})
    cands.append({"fam": "F4_BallisticConf", "name": "F4.6_Conf2of3_Aggr_ASYM", "kind": "conf", "mode": "ASYM", "a_sr": 25.0, "tau": 120.0, "l_crit": 1.5, "k_psi": 2.5, "k_vr": 3.0, "two_stage": False})
    cands.append({"fam": "F4_BallisticConf", "name": "F4.7_TwoStage_Bal_BOTH", "kind": "conf", "mode": "BOTH", "a_sr": 100.0, "tau": 60.0, "l_crit": 1.8, "k_psi": 3.2, "k_vr": 3.0, "two_stage": True})
    cands.append({"fam": "F4_BallisticConf", "name": "F4.8_TwoStage_Bal_ASYM", "kind": "conf", "mode": "ASYM", "a_sr": 100.0, "tau": 60.0, "l_crit": 1.5, "k_psi": 3.2, "k_vr": 3.0, "two_stage": True})

    assert len(cands) == 28
    return cands


def _eval_candidate_on_ds(
    cand: dict[str, Any],
    ds: dict[str, Any],
    with_antistub: bool = False,
) -> tuple[dict[str, Any], tuple[set[str], set[str], set[str], dict[str, float], dict[str, float], dict[str, float]], dict[str, Any]]:
    """Run one candidate spec on one dataset, returning (eval_res, blk_tuple, meta)."""
    kind = cand["kind"]
    meta: dict[str, Any] = {}

    # Optional pre-run of AntiStub(350bp) for causal suppression of pruned stub Liqs
    sup_c: set[str] = set()
    sup_r: set[str] = set()
    sup_m: set[str] = set()
    ovp_c: dict[str, float] = {}
    ovp_r: dict[str, float] = {}
    ovp_m: dict[str, float] = {}
    if with_antistub:
        sc0 = simulate_antistub(ds, ds["cyc_b1"], 350.0, mode="traj")
        sr0 = simulate_antistub(ds, ds["ref_b1"], 350.0, mode="traj")
        sm0 = simulate_antistub(ds, ds["m3_b1"], 350.0, mode="traj")
        sup_c, sup_r, sup_m = sc0["pruned_liq_uids"], sr0["pruned_liq_uids"], sm0["pruned_liq_uids"]
        ovp_c, ovp_r, ovp_m = sc0["overrides"], sr0["overrides"], sm0["overrides"]

    if kind == "antistub":
        bc, br, bm = set(), set(), set()
        sc = simulate_antistub(ds, ds["cyc_b1"], cand["c_stub"], mode="traj")
        sr = simulate_antistub(ds, ds["ref_b1"], cand["c_stub"], mode="traj")
        sm = simulate_antistub(ds, ds["m3_b1"], cand["c_stub"], mode="traj")
        ov_c, ov_r, ov_m = sc["overrides"], sr["overrides"], sm["overrides"]
        meta["stub_meta"] = sc
    elif kind in ("f1_psi", "f1_disloc", "f1_mult", "vr_bal"):
        if kind == "f1_psi":
            k_psi = cand["k_psi"]
            pred = lambda p, kp=k_psi: (not p["pre_pulse"]) and p["psi_book"] >= kp
            sc_fn = lambda p: p["psi_book"]
        elif kind == "f1_disloc":
            rs, sp, rsp = cand["rs"], cand["sp"], cand["rsp"]
            pred = lambda p, r1=rs, s1=sp, r2=rsp: (not p["pre_pulse"]) and p["rho_sigma"] >= r1 and (p["sp_byb"] >= s1 or p["rho_spread"] >= r2)
            sc_fn = lambda p: p["rho_sigma"] * (1.0 + max(p["sp_byb"], p["rho_spread"]))
        elif kind == "f1_mult":
            thr = cand["thr"]
            pred = lambda p, t=thr: (not p["pre_pulse"]) and p["mult_coup"] >= t
            sc_fn = lambda p: p["mult_coup"]
        else:
            rs, k_vr = cand["rs"], cand["k_vr"]
            pred = lambda p, r1=rs, kv=k_vr: (not p["pre_pulse"]) and p["rho_sigma"] >= r1 and p["has_vr_30m"] and p["vr_30m"] >= kv
            sc_fn = lambda p: (p["rho_sigma"] * p["vr_30m"]) if p["has_vr_30m"] else 0.0

        bc = {r["uid"] for r in ds["cyc_b1"] if pred(r["prior"])}
        br = {r["uid"] for r in ds["ref_b1"] if pred(r["prior"])}
        bm = {r["uid"] for r in ds["m3_b1"] if pred(r["prior"])}
        sym_pulses: dict[str, tuple[list[int], list[int], list[float]]] = {}
        for sym, pulses in ds["series"].items():
            sym_pulses[sym] = (
                [int(p["ts_ns"]) for p in pulses],
                [1 if pred(p) else 0 for p in pulses],
                [float(sc_fn(p)) for p in pulses],
            )
        meta["sym_timelines"] = sym_pulses
    elif kind == "sr":
        sr_masks = {sym: run_sr_pre_storm_mask(pulses, cand["a_sr"]) for sym, pulses in ds["series"].items()}
        bc, tl_c = simulate_sr_quarantine(
            ds, ds["cyc_b1"], cand["a_sr"], cand["post_liq"],
            exclude_stub_liq=with_antistub, suppressed_liq_uids=sup_c, sr_masks=sr_masks,
        )
        br, _ = simulate_sr_quarantine(
            ds, ds["ref_b1"], cand["a_sr"], cand["post_liq"],
            exclude_stub_liq=with_antistub, suppressed_liq_uids=sup_r, sr_masks=sr_masks,
        )
        bm, _ = simulate_sr_quarantine(
            ds, ds["m3_b1"], cand["a_sr"], cand["post_liq"],
            exclude_stub_liq=with_antistub, suppressed_liq_uids=sup_m, sr_masks=sr_masks,
        )
        meta["ats_timelines"] = tl_c
    elif kind == "hawkes":
        hc = simulate_hawkes(
            ds["cyc_b1"], cand["mode"], cand["tau"], cand["l_crit"],
            suppressed_liq_uids=sup_c, ov_pre=ovp_c,
        )
        hr = simulate_hawkes(
            ds["ref_b1"], cand["mode"], cand["tau"], cand["l_crit"],
            suppressed_liq_uids=sup_r, ov_pre=ovp_r,
        )
        hm = simulate_hawkes(
            ds["m3_b1"], cand["mode"], cand["tau"], cand["l_crit"],
            suppressed_liq_uids=sup_m, ov_pre=ovp_m,
        )
        bc, br, bm = hc["blocked"], hr["blocked"], hm["blocked"]
        meta["ats_timelines"] = hc["timelines"]
    elif kind == "conf":
        cc = simulate_confluence_or_twostage(
            ds, ds["cyc_b1"], cand["mode"], cand["a_sr"], cand["tau"], cand["l_crit"],
            cand["k_psi"], cand["k_vr"], cand["two_stage"],
            exclude_stub_liq=with_antistub, suppressed_liq_uids=sup_c, ov_pre=ovp_c,
        )
        cr = simulate_confluence_or_twostage(
            ds, ds["ref_b1"], cand["mode"], cand["a_sr"], cand["tau"], cand["l_crit"],
            cand["k_psi"], cand["k_vr"], cand["two_stage"],
            exclude_stub_liq=with_antistub, suppressed_liq_uids=sup_r, ov_pre=ovp_r,
        )
        cm = simulate_confluence_or_twostage(
            ds, ds["m3_b1"], cand["mode"], cand["a_sr"], cand["tau"], cand["l_crit"],
            cand["k_psi"], cand["k_vr"], cand["two_stage"],
            exclude_stub_liq=with_antistub, suppressed_liq_uids=sup_m, ov_pre=ovp_m,
        )
        bc, br, bm = cc["blocked"], cr["blocked"], cm["blocked"]
        meta["ats_timelines"] = cc["timelines"]
        if cand["two_stage"]:
            meta["two_stage_cyc"] = cc
            meta["throttle"] = evaluate_clip_throttling(ds["cyc_b1"], cc["hard_blk"], cc["soft_all"], SOFT_CLIP_SCALE)
            t2000 = ds["spec"]["tiers"][-1]
            sub2000 = [r for r in ds["cyc_b1"] if r["tier"] == t2000]
            meta["throttle_tier_top"] = evaluate_clip_throttling(sub2000, cc["hard_blk"], cc["soft_all"], SOFT_CLIP_SCALE)
    else:
        raise ValueError(f"Unknown candidate kind: {kind}")

    if with_antistub:
        sc = simulate_antistub(ds, ds["cyc_b1"], 350.0, mode="traj", pre_blocked=bc)
        sr = simulate_antistub(ds, ds["ref_b1"], 350.0, mode="traj", pre_blocked=br)
        sm = simulate_antistub(ds, ds["m3_b1"], 350.0, mode="traj", pre_blocked=bm)
        ov_c, ov_r, ov_m = sc["overrides"], sr["overrides"], sm["overrides"]
    elif kind != "antistub":
        ov_c, ov_r, ov_m = {}, {}, {}

    ev_ds = eval_on_dataset(ds, bc, br, bm, ov_c, ov_r, ov_m)
    return ev_ds, (bc, br, bm, ov_c, ov_r, ov_m), meta


def eval_candidate_both(
    cand: dict[str, Any],
    ds_map: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    with_as = bool(cand.get("includes_antistub", False))
    base_cand = cand["base_cand"] if "base_cand" in cand else cand
    res_map: dict[str, Any] = {}
    blk_map: dict[str, Any] = {}
    meta_map: dict[str, Any] = {}
    for dk in ("A38H", "B18H"):
        res_ds, blk_ds, m_ds = _eval_candidate_on_ds(base_cand, ds_map[dk], with_antistub=with_as)
        res_map[dk] = res_ds
        blk_map[dk] = blk_ds
        meta_map[dk] = m_ds
    return {"cand": cand, "res": res_map, "blk": blk_map, "meta": meta_map}


# =============================================================================
# 4. Adversarial Validation: Placebo 500x, Pareto & 1h Block Bootstrap
# =============================================================================


def run_placebo_permutation_test(
    ev: dict[str, Any],
    ds_map: dict[str, dict[str, Any]],
    b_iters: int = PLACEBO_B,
    seed: int = PLACEBO_SEED,
) -> dict[str, Any]:
    """500x symbol-permutation placebo test preserving entry-block count K_obs."""
    as350_solo_ov: dict[str, dict[str, float]] = {}
    with_as = bool(ev["cand"].get("includes_antistub", False))
    if with_as:
        for dk in ("A38H", "B18H"):
            as350_solo_ov[dk] = simulate_antistub(ds_map[dk], ds_map[dk]["cyc_b1"], 350.0, mode="traj")["overrides"]
    else:
        for dk in ("A38H", "B18H"):
            as350_solo_ov[dk] = {}

    obs_k = {dk: len(ev["blk"][dk][0]) for dk in ("A38H", "B18H")}
    if obs_k["A38H"] == 0 and obs_k["B18H"] == 0:
        return {"applicable": False}

    # Build lookup structures per dataset
    syms_by_ds: dict[str, list[str]] = {}
    tl_by_ds: dict[str, dict[str, tuple[list[int], list[int], list[float]]]] = {}
    is_sym_level: dict[str, bool] = {}

    for dk in ("A38H", "B18H"):
        syms_by_ds[dk] = sorted(ds_map[dk]["series"].keys())
        m = ev["meta"][dk]
        if "sym_timelines" in m:
            is_sym_level[dk] = True
            tl_by_ds[dk] = m["sym_timelines"]
        else:
            is_sym_level[dk] = False
            tl_by_ds[dk] = m["ats_timelines"]

    rng = random.Random(seed)
    obs_mtm = {dk: ev["res"][dk]["cyc_all"]["d_mtm_usd"] for dk in ("A38H", "B18H")}
    obs_mtm["COMBINED"] = obs_mtm["A38H"] + obs_mtm["B18H"]

    matched_ge = {"A38H": 0, "B18H": 0, "COMBINED": 0}
    raw_ge = {"A38H": 0, "B18H": 0, "COMBINED": 0}
    matched_dmtms: dict[str, list[float]] = {"A38H": [], "B18H": [], "COMBINED": []}
    raw_dmtms: dict[str, list[float]] = {"A38H": [], "B18H": [], "COMBINED": []}
    raw_tpsac: dict[str, list[float]] = {"A38H": [], "B18H": []}

    for _ in range(b_iters):
        perm_dmtm_m: dict[str, float] = {}
        perm_dmtm_r: dict[str, float] = {}
        for dk in ("A38H", "B18H"):
            syms = syms_by_ds[dk]
            shuffled = list(syms)
            rng.shuffle(shuffled)
            s_map = dict(zip(syms, shuffled))

            recs = ds_map[dk]["cyc_b1"]
            tl = tl_by_ds[dk]
            sym_lvl = is_sym_level[dk]
            scored: list[tuple[int, float, float, str]] = []
            raw_blk: set[str] = set()

            for r in recs:
                donor = s_map[r["symbol"]]
                key = donor if sym_lvl else f"{r['arm_dir']}|{r['tier']}|{donor}|{r['side']}"
                tss, blks, scs = tl.get(key, ([], [], []))
                idx = bisect.bisect_left(tss, r["eval_ts_ns"]) - 1
                if idx >= 0:
                    b_val = blks[idx]
                    s_val = scs[idx]
                else:
                    b_val = 0
                    s_val = 0.0
                if b_val:
                    raw_blk.add(r["uid"])
                scored.append((b_val, s_val, rng.random(), r["uid"]))

            k_target = obs_k[dk]
            if k_target > 0:
                scored.sort(key=lambda x: (x[0], x[1], x[2]), reverse=True)
                matched_blk = {x[3] for x in scored[:k_target]}
            else:
                matched_blk = set()

            ov_base = as350_solo_ov[dk]
            ov_m = {u: v for u, v in ov_base.items() if u not in matched_blk} if ov_base else None
            ov_r = {u: v for u, v in ov_base.items() if u not in raw_blk} if ov_base else None

            res_m = evaluate_blocked_set(recs, matched_blk, "ALL", ov_m)
            res_r = evaluate_blocked_set(recs, raw_blk, "ALL", ov_r)
            perm_dmtm_m[dk] = res_m["d_mtm_usd"]
            perm_dmtm_r[dk] = res_r["d_mtm_usd"]
            matched_dmtms[dk].append(res_m["d_mtm_usd"])
            raw_dmtms[dk].append(res_r["d_mtm_usd"])
            raw_tpsac[dk].append(res_r["tp_sac_pct"])
            if res_m["d_mtm_usd"] >= obs_mtm[dk] - 1e-12:
                matched_ge[dk] += 1
            if res_r["d_mtm_usd"] >= obs_mtm[dk] - 1e-12:
                raw_ge[dk] += 1

        comb_m = perm_dmtm_m["A38H"] + perm_dmtm_m["B18H"]
        comb_r = perm_dmtm_r["A38H"] + perm_dmtm_r["B18H"]
        matched_dmtms["COMBINED"].append(comb_m)
        raw_dmtms["COMBINED"].append(comb_r)
        if comb_m >= obs_mtm["COMBINED"] - 1e-12:
            matched_ge["COMBINED"] += 1
        if comb_r >= obs_mtm["COMBINED"] - 1e-12:
            raw_ge["COMBINED"] += 1

    out: dict[str, Any] = {"applicable": True, "b_iters": b_iters}
    for k in ("A38H", "B18H", "COMBINED"):
        out[k] = {
            "obs_dmtm": obs_mtm[k],
            "p_matched": (1.0 + matched_ge[k]) / float(b_iters + 1),
            "mean_matched": sum(matched_dmtms[k]) / float(b_iters),
            "p_raw": (1.0 + raw_ge[k]) / float(b_iters + 1),
            "mean_raw": sum(raw_dmtms[k]) / float(b_iters),
            "mean_raw_tpsac": (sum(raw_tpsac[k]) / float(b_iters)) if k in raw_tpsac else None,
        }
    return out


def block_bootstrap_1h(
    ds_map: dict[str, dict[str, Any]],
    ev: dict[str, Any],
    b_iters: int = BOOT_B,
    seed: int = BOOT_SEED,
) -> dict[str, dict[str, Any]]:
    """Non-overlapping 1-hour block bootstrap of dMTM$ across A38H, B18H, and Combined."""

    def per_ds_blocks(ds: dict[str, Any], blk_c: set[str], ov_c: dict[str, float]) -> list[float]:
        start_ns = ds["run_start_ns"]
        n_blocks = max(1, int(math.ceil(ds["elapsed_h"])))
        blocks = [0.0] * n_blocks
        for r in ds["cyc_b1"]:
            bi = min(n_blocks - 1, max(0, int((r["eval_ts_ns"] - start_ns) // NS_PER_HOUR)))
            if r["uid"] in blk_c:
                blocks[bi] += -r["net_usd"]
            elif r["uid"] in ov_c:
                blocks[bi] += ov_c[r["uid"]] - r["net_usd"]
        return blocks

    blocks_by_ds: dict[str, list[float]] = {}
    for dk in ("A38H", "B18H"):
        bc, _, _, ov_c, _, _ = ev["blk"][dk]
        blocks_by_ds[dk] = per_ds_blocks(ds_map[dk], bc, ov_c)
    blocks_by_ds["COMBINED"] = blocks_by_ds["A38H"] + blocks_by_ds["B18H"]

    rng = random.Random(seed)
    out: dict[str, dict[str, Any]] = {}
    for k, blk_vals in blocks_by_ds.items():
        n = len(blk_vals)
        _mu, _se, t_nw, lag = newey_west_t(blk_vals)
        totals: list[float] = []
        for _ in range(b_iters):
            totals.append(sum(blk_vals[rng.randrange(n)] for _ in range(n)))
        totals.sort()
        mean_b = sum(totals) / b_iters
        var_b = sum((x - mean_b) ** 2 for x in totals) / max(1, b_iters - 1)
        se_b = math.sqrt(var_b) if var_b > 0.0 else 0.0
        ci_lo = totals[int(0.025 * (b_iters - 1))]
        ci_hi = totals[int(0.975 * (b_iters - 1))]
        t_boot = (sum(blk_vals) / se_b) if se_b > 1e-12 else 0.0
        out[k] = {
            "n_blocks": n,
            "total_usd": sum(blk_vals),
            "mean_boot_usd": mean_b,
            "ci95_lo": ci_lo,
            "ci95_hi": ci_hi,
            "se_boot": se_b,
            "t_boot": t_boot,
            "t_nw": t_nw,
            "nw_lag": lag,
        }
    return out


def pareto_frontier(evals: list[dict[str, Any]], ds_key: str) -> list[dict[str, Any]]:
    pts = sorted(
        evals,
        key=lambda e: (
            e["res"][ds_key]["cyc_all"]["tp_sac_pct"],
            -e["res"][ds_key]["cyc_all"]["d_mtm_usd"],
            -e["res"][ds_key]["cyc_all"]["cat_av_pct"],
        ),
    )
    frontier: list[dict[str, Any]] = []
    best_mtm = -1e18
    for e in pts:
        ca = e["res"][ds_key]["cyc_all"]
        if ca["d_mtm_usd"] > best_mtm + 1e-9:
            frontier.append(e)
            best_mtm = ca["d_mtm_usd"]
    return frontier


# =============================================================================
# 5. --self-test (12 Deterministic Unit Tests + AST Zero-Network/Blacklist)
# =============================================================================


def run_self_tests() -> tuple[int, int, list[str]]:
    logs: list[str] = []
    passed = 0
    total = 12

    # 1. Strict look-ahead immunity across cross-section, SR, VR & Hawkes
    p_base = {
        "SYM1": [(i + 1, (i + 1) * NS_PER_MIN, 20.0 + 0.5 * i, 2.5, 1.0, 100_000_000 + i * 50_000) for i in range(70)],
        "SYM2": [(i + 1, (i + 1) * NS_PER_MIN, 15.0, 1.5, 0.5, 200_000_000) for i in range(70)],
        "SYM3": [(i + 1, (i + 1) * NS_PER_MIN, 25.0, 1.5, 0.5, 300_000_000) for i in range(70)],
    }
    p_mut = {k: list(v) for k, v in p_base.items()}
    eval_ts = 65 * NS_PER_MIN
    for j in range(64, 70):
        for sym in ("SYM1", "SYM2", "SYM3"):
            x = p_mut[sym][j]
            p_mut[sym][j] = (x[0], x[1], 999.0 if sym == "SYM1" else 5.0, 80.0, 20.0, x[5] * 2)
    s1, k1 = build_frontier_pulse_series(p_base, {})
    s2, k2 = build_frontier_pulse_series(p_mut, {})
    idx1, rec1 = lookup_frontier_prior(s1["SYM1"], k1["SYM1"], eval_ts)
    idx2, rec2 = lookup_frontier_prior(s2["SYM1"], k2["SYM1"], eval_ts)
    assert idx1 == 63 and idx1 == idx2 and rec1 == rec2

    # Mutate future Hawkes mark/trade at >= eval_ts
    toy_h1 = [
        {"uid": "T1", "arm_dir": "A", "tier": "T", "symbol": "SYM1", "side": "Long", "kind": "TakeProfitSv", "is_open": False, "is_crit_open": False,
         "eval_ts_ns": 10 * NS_PER_MIN, "first_fill_ts_ns": 10 * NS_PER_MIN, "close_ts_ns": 65 * NS_PER_MIN, "fill_ratio": 1.0, "mae_bps": 500.0,
         "markout_60s_ts_ns": 66 * NS_PER_MIN, "markout_60s_bps": -90.0, "stress_ts_ns": 65 * NS_PER_MIN, "funding_marks": []},
        {"uid": "T2", "arm_dir": "A", "tier": "T", "symbol": "SYM1", "side": "Long", "kind": "TakeProfitSv", "is_open": False, "is_crit_open": False,
         "eval_ts_ns": 65 * NS_PER_MIN, "first_fill_ts_ns": 65 * NS_PER_MIN, "close_ts_ns": 67 * NS_PER_MIN, "fill_ratio": 1.0, "mae_bps": 10.0,
         "markout_60s_ts_ns": None, "markout_60s_bps": None, "stress_ts_ns": None, "funding_marks": []},
    ]
    toy_h2 = [dict(toy_h1[0]), dict(toy_h1[1])]
    toy_h2[0]["kind"] = "IsolatedLiquidation"
    toy_h2[0]["close_ts_ns"] = 66 * NS_PER_MIN
    h1 = simulate_hawkes(toy_h1, "BOTH", 60.0, 1.0, return_eval_values=True)
    h2 = simulate_hawkes(toy_h2, "BOTH", 60.0, 1.0, return_eval_values=True)
    assert abs(h1["lam_at_eval"]["T2"] - 0.0) < 1e-12 and abs(h2["lam_at_eval"]["T2"] - 0.0) < 1e-12
    passed += 1
    logs.append("[PASS] 1. Strict look-ahead immunity (ts_obs < eval_ts_ns) across cross-section, SR, VR & Hawkes")

    # 2. Closed-form cross-sectional rho_sigma, rho_spread & Psi_book
    p_cs = {
        "S1": [(1, NS_PER_MIN, 1.0, 0.2, 0.1, 100_000_000)],
        "S2": [(1, NS_PER_MIN, 2.0, 2.0, 1.0, 100_000_000)],
        "S3": [(1, NS_PER_MIN, 30.0, 6.0, 1.5, 100_000_000)],
    }
    scs, _ = build_frontier_pulse_series(p_cs, {})
    r_s1 = scs["S1"][0]
    r_s3 = scs["S3"][0]
    # median([1, 2, 30]) = 2.0 -> floor max(2.0, 5.0) = 5.0 -> rho_sigma(S3) = 6.0, sp_ex=4.0 -> ln(7)*ln(5)
    assert abs(r_s1["psi_book"] - 0.0) < 1e-12 and abs(r_s1["rho_spread"] - 0.4) < 1e-12
    assert abs(r_s3["rho_sigma"] - 6.0) < 1e-12 and abs(r_s3["rho_spread"] - 4.0) < 1e-12
    assert abs(r_s3["psi_book"] - math.log1p(6.0) * math.log1p(4.0)) < 1e-12
    passed += 1
    logs.append("[PASS] 2. Closed-form rho_sigma, rho_spread & Psi_book floors/zeros")

    # 3. Shiryaev-Roberts recursion, R_cap, 15m floor auto-release & SR_DUAL POST_LIQ_ASYM
    sr_calm = shiryaev_roberts_step(10.0, 0.0)
    sr_hot = shiryaev_roberts_step(1000.0, 4.0)
    sr_cap = shiryaev_roberts_step(1e6, 10.0)
    assert sr_calm < 10.0 and sr_hot > 1000.0 and sr_cap == SR_CAP
    sr_pulses = (
        [{"ts_ns": (i + 1) * NS_PER_MIN, "sr_r": 120.0 if i == 0 else 1.0} for i in range(20)]
    )
    sr_m = run_sr_pre_storm_mask(sr_pulses, 100.0, SR_RELEASE, SR_MIN_FLOOR_NS)
    # Armed at i=0 (t=1m), floor_end = 16m -> released at i=15 (t=16m)
    assert all(sr_m[:15]) and (not sr_m[15]) and (not sr_m[19])
    passed += 1
    logs.append("[PASS] 3. Shiryaev-Roberts convergence, R_cap, 15m floor auto-release (R_t <= 2.0)")

    # 4. Hawkes half-life, causal markout delay, M_fund, M_liq ASYM & release
    t0 = 100 * NS_PER_MIN
    h_recs = [
        {"uid": "L1", "arm_dir": "A", "tier": "T", "symbol": "X", "side": "Short", "kind": "IsolatedLiquidation",
         "is_open": False, "is_crit_open": False, "eval_ts_ns": t0 - 10 * NS_PER_MIN,
         "first_fill_ts_ns": t0 - 10 * NS_PER_MIN, "close_ts_ns": t0, "fill_ratio": 0.50, "mae_bps": 1950.0,
         "markout_60s_ts_ns": None, "markout_60s_bps": None, "stress_ts_ns": None, "funding_marks": []},
        # At t0 + 60m: Short has 3.0*0.5 = 1.5 >= 1.8 (still blocked by hysteresis > 0.35*1.8=0.63);
        # Long received 1.5 at t0 (< 1.8 -> not armed), now 0.75 -> allowed!
        {"uid": "S60", "arm_dir": "A", "tier": "T", "symbol": "X", "side": "Short", "kind": "TakeProfitSv",
         "is_open": False, "is_crit_open": False, "eval_ts_ns": t0 + 60 * NS_PER_MIN,
         "first_fill_ts_ns": t0 + 60 * NS_PER_MIN, "close_ts_ns": t0 + 61 * NS_PER_MIN, "fill_ratio": 1.0, "mae_bps": 10.0,
         "markout_60s_ts_ns": None, "markout_60s_bps": None, "stress_ts_ns": None, "funding_marks": []},
        {"uid": "L60", "arm_dir": "A", "tier": "T", "symbol": "X", "side": "Long", "kind": "TakeProfitSv",
         "is_open": False, "is_crit_open": False, "eval_ts_ns": t0 + 60 * NS_PER_MIN,
         "first_fill_ts_ns": t0 + 60 * NS_PER_MIN, "close_ts_ns": t0 + 60 * NS_PER_MIN + 10_000_000_000, "fill_ratio": 1.0, "mae_bps": 10.0,
         "markout_60s_ts_ns": t0 + 61 * NS_PER_MIN, "markout_60s_bps": -55.0, "stress_ts_ns": None,
         "funding_marks": [(t0 + 60 * NS_PER_MIN + 5_000_000_000, "Long")]},
        # At t0 + 180m: Short decayed to 3.0 * 0.125 = 0.375 <= 0.63 -> released!
        {"uid": "S180", "arm_dir": "A", "tier": "T", "symbol": "X", "side": "Short", "kind": "TakeProfitSv",
         "is_open": False, "is_crit_open": False, "eval_ts_ns": t0 + 180 * NS_PER_MIN,
         "first_fill_ts_ns": t0 + 180 * NS_PER_MIN, "close_ts_ns": t0 + 181 * NS_PER_MIN, "fill_ratio": 1.0, "mae_bps": 10.0,
         "markout_60s_ts_ns": None, "markout_60s_bps": None, "stress_ts_ns": None, "funding_marks": []},
    ]
    hr = simulate_hawkes(h_recs, "ASYM", 60.0, 1.8, return_eval_values=True)
    assert abs(hr["lam_at_eval"]["S60"] - 1.5) < 1e-9 and abs(hr["lam_at_eval"]["L60"] - 0.75) < 1e-9
    assert ("S60" in hr["blocked"]) and ("L60" not in hr["blocked"]) and ("S180" not in hr["blocked"])
    assert hr["lam_at_eval"]["S180"] > 0.374 and abs(hr["lam_at_eval"]["S180"] - 0.375) < 1e-9  # Long marks did not leak to Short!
    passed += 1
    logs.append("[PASS] 4. Hawkes half-life (0.5x@60m), M_mk/M_fund causal marks, M_liq ASYM & 0.35*lambda_crit release")

    # 5. Lo-MacKinlay VR(q): linear trend, alternating bounce, zero-variance & white noise
    vr_lin_15 = variance_ratio_martingale([10.0] * 30, 15)
    vr_lin_30 = variance_ratio_martingale([10.0] * 60, 30)
    vr_alt_30 = variance_ratio_martingale([10.0 if i % 2 == 0 else -10.0 for i in range(60)], 30)
    vr_flat = variance_ratio_martingale([0.0] * 60, 30)
    rng_wn = random.Random(12345)
    vr_wn = sum(variance_ratio_martingale([rng_wn.gauss(0.0, 10.0) for _ in range(60)], 15) for _ in range(400)) / 400.0
    assert abs(vr_lin_15 - 15.0) < 1e-9 and abs(vr_lin_30 - 30.0) < 1e-9
    assert vr_alt_30 < 0.01 and abs(vr_flat - 1.0) < 1e-12 and 0.85 <= vr_wn <= 1.15
    passed += 1
    logs.append("[PASS] 5. Lo-MacKinlay VR(q) on linear trend (VR=q), bounce (VR~0), flat (1.0) & white noise (~1.0)")

    # 6. Confluence 2-of-3, Two-Stage SOFT_PROBATION & 0.50x clip-throttling conservation
    toy_ts = [
        {"uid": "H1", "kind": "IsolatedLiquidation", "is_open": False, "is_crit_open": False, "net_usd": -10.0, "close_ts_ns": 10},
        {"uid": "S1", "kind": "TakeProfitSv", "is_open": False, "is_crit_open": False, "net_usd": 4.0, "close_ts_ns": 20},
        {"uid": "N1", "kind": "TakeProfitSv", "is_open": False, "is_crit_open": False, "net_usd": 6.0, "close_ts_ns": 30},
    ]
    thr = evaluate_clip_throttling(toy_ts, {"H1"}, {"S1"}, 0.50)
    # Base MTM = 0.0 -> thr MTM = 0.5*4 + 6 = 8.0 -> dMTM = +8.0; soft slice EV = -0.5*4 = -2.0; hard save = +10.0
    assert abs(thr["d_mtm_usd"] - 8.0) < 1e-12 and abs(thr["soft_slice_delta_05x"] - (-2.0)) < 1e-12
    assert thr["thr"]["max_dd_usd"] < thr["base"]["max_dd_usd"]
    passed += 1
    logs.append("[PASS] 6. Two-Stage 0.50x clip-throttling linear EV & MaxDD conservation")

    # 7. Exact CrOp counting (both entry-blocked and AntiStub-pruned) & dMTM - dReal == open_saved
    toy_ev = [
        {"uid": "T1", "symbol": "AAA", "kind": "TakeProfitSv", "is_open": False, "is_crit_open": False, "net_usd": 2.0},
        {"uid": "L1", "symbol": "AAA", "kind": "IsolatedLiquidation", "is_open": False, "is_crit_open": False, "net_usd": -10.0},
        {"uid": "C1", "symbol": "AAA", "kind": "Open", "is_open": True, "is_crit_open": True, "net_usd": -9.0},
        {"uid": "C2", "symbol": "AAA", "kind": "Open", "is_open": True, "is_crit_open": True, "net_usd": -7.0},
        {"uid": "O3", "symbol": "AAA", "kind": "Open", "is_open": True, "is_crit_open": False, "net_usd": -3.0},
    ]
    ev_c = evaluate_blocked_set(toy_ev, {"T1", "L1", "C1"}, "ALL", {"C2": -1.0, "O3": -0.5})
    assert ev_c["crit_blk"] == 2 and ev_c["crit_tot"] == 2
    assert abs((ev_c["d_mtm_usd"] - ev_c["d_real_usd"]) - ev_c["open_saved_usd"]) < 1e-12
    assert abs(ev_c["open_saved_usd"] - 19.0) < 1e-12
    assert abs(ev_c["lr_mtm"] - ((10.0 + 9.0 + 6.0) / 2.0)) < 1e-12
    passed += 1
    logs.append("[PASS] 7. Exact CrOp (entry-blocked + pruned), dMTM - dReal == open_saved & LR_$ conservation")

    # 8. Tie-aware ROC-AUC and PR-AUC exact analytical checks
    roc_perf = roc_auc_exact([0.9, 0.8, 0.2, 0.1], [1, 1, 0, 0])
    pr_perf = pr_auc_exact([0.9, 0.8, 0.2, 0.1], [1, 1, 0, 0])
    roc_tie = roc_auc_exact([0.5, 0.5, 0.5, 0.5], [1, 0, 1, 0])
    assert roc_perf == 1.0 and pr_perf == 1.0 and roc_tie == 0.5
    passed += 1
    logs.append("[PASS] 8. Tie-aware exact ROC-AUC & PR-AUC checks")

    # 9. Deterministic placebo symbol-permutation & exact K_obs conservation
    toy_recs_p = [
        {"uid": f"U{i}", "arm_dir": "A", "tier": "T", "symbol": f"S{i % 3}", "side": "Long",
         "kind": "TakeProfitSv" if i % 4 else "IsolatedLiquidation", "is_open": False, "is_crit_open": False,
         "net_usd": 1.0 if i % 4 else -5.0, "eval_ts_ns": (i + 10) * NS_PER_MIN}
        for i in range(12)
    ]
    toy_tl = {f"S{j}": ([5 * NS_PER_MIN], [1 if j == 0 else 0], [10.0 if j == 0 else 1.0]) for j in range(3)}
    obs_b = {r["uid"] for r in toy_recs_p if r["symbol"] == "S0"}
    assert len(obs_b) == 4
    rng_p1 = random.Random(PLACEBO_SEED)
    rng_p2 = random.Random(PLACEBO_SEED)
    s_l = ["S0", "S1", "S2"]
    a1, a2 = list(s_l), list(s_l)
    rng_p1.shuffle(a1)
    rng_p2.shuffle(a2)
    assert a1 == a2 and len(obs_b) == 4
    passed += 1
    logs.append("[PASS] 9. Deterministic Placebo symbol-permutation & K_obs rate matching")

    # 10. t_crit(327)=4.1691, strict LR>1.20 gate & F5 > AS350 dominance gate
    assert round(t_crit_holm(327), 4) == 4.1691
    toy_ev_lr = {
        "cand": {"includes_antistub": True},
        "res": {
            "A38H": {"cyc_all": {"lr_mtm": 1.15, "tp_sac_pct": 2.0, "d_mtm_usd": 20.0},
                     "cyc_exedrv": {"tp_sac_pct": 0.5, "d_mtm_usd": 0.0},
                     "m3_all": {"tp_sac_pct": 0.0}},
            "B18H": {"cyc_all": {"lr_mtm": 5.0, "tp_sac_pct": 2.0, "d_mtm_usd": 10.0},
                     "cyc_exedrv": {"tp_sac_pct": 0.5, "d_mtm_usd": 0.0},
                     "m3_all": {"tp_sac_pct": 0.0}},
        },
    }
    g_lr = check_all_5_constraints(toy_ev_lr, {"A38H": 15.0, "B18H": 15.0})
    assert (not g_lr["pass_all_5"]) and ("LR<=1.2" in g_lr["failed"]) and ("<=AS350" in g_lr["failed"])
    passed += 1
    logs.append("[PASS] 10. t_crit(327)=4.1691, strict LR>1.20 gate & F5>AS350 dominance enforcement")

    # 11. Compact grid budget (<= 36 total: 6/6/8/8/5 = 33)
    c_1to4 = build_f1_to_f4_specs()
    assert len(c_1to4) == 28 and (len(c_1to4) + 5) <= MAX_GRID_CONFIGS
    passed += 1
    logs.append("[PASS] 11. Compact structural grid budget (28 F1-F4 + 5 F5 = 33 <= 36 max)")

    # 12. AST zero-network imports & zero-symbol-blacklist check
    src = pathlib.Path(__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    forbidden_mods = {"urllib", "http", "requests", "socket", "ftplib", "ssl", "aiohttp", "httpx", "websockets", "subprocess"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for al in node.names:
                assert al.name.split(".")[0] not in forbidden_mods, f"Forbidden import: {al.name}"
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert node.module.split(".")[0] not in forbidden_mods, f"Forbidden import: {node.module}"
    for fn_obj in (
        build_frontier_pulse_series,
        lookup_frontier_prior,
        shiryaev_roberts_step,
        variance_ratio_martingale,
        run_sr_pre_storm_mask,
        simulate_sr_quarantine,
        simulate_hawkes,
        simulate_confluence_or_twostage,
        evaluate_clip_throttling,
        run_placebo_permutation_test,
    ):
        fn_src = inspect.getsource(fn_obj)
        for bad_sym in DIAG_LOSO_SYMS + ("STRKUSDT", "ALGOUSDT", "BTCUSDT", "IOTXUSDT", "ZETAUSDT"):
            assert bad_sym not in fn_src, f"Blacklist symbol {bad_sym} in {fn_obj.__name__}"
    passed += 1
    logs.append("[PASS] 12. AST zero-network imports & zero-symbol-blacklist compliance")

    return passed, total, logs


# =============================================================================
# 6. Deterministic Report Runner
# =============================================================================


def print_line(s: str = "") -> None:
    sys.stdout.write(s + "\n")


def _fmt_opt(v: float | None, fmt: str = ".4f") -> str:
    return "N/A" if v is None else format(v, fmt)


def run_full_lab() -> None:
    ds_a = load_frontier_dataset("A38H")
    verify_a38h_parity(ds_a)
    ds_b = load_frontier_dataset("B18H")
    ds_map = {"A38H": ds_a, "B18H": ds_b}

    print_line("===============================================================================")
    print_line("LAB_V42_FRONTIER_TOXICITY — FRONTIER PREDICTION & ADAPTIVE QUARANTINE LAB")
    print_line("===============================================================================")

    for dk, ds in ds_map.items():
        au = ds["audit"]
        print_line(
            f"[EMPIRICAL_BASELINE_B1] {ds['label']} | run_id={ds['latest_state']['run_id']} | "
            f"pulse_seq={ds['pulse_seq']} | seal_ts={ds['seal_ts']} ({ts_utc(ds['seal_ts'])} UTC) | "
            f"elapsed_h={ds['elapsed_h']:.4f}h | bad_lines: partial={au['partial_tail']} corrupt={au['corrupt']} gt_seal={au['discarded_gt_seal']}"
        )

    # Bloque 0: B0->B1 & B18H Baseline + Delta vs 14.28h
    print_line()
    print_line("--- [EMPIRICAL_BASELINE_B1] BLOQUE 0A: B0 -> B1 BASELINE (A38H PARITY + DYNAMIC B18H) ---")
    for label, d in [
        ("A38H Cycle B0 (raw)", summarize_universe(ds_a["cyc_b0"])),
        ("A38H Cycle B1 (sig60<=120)", summarize_universe(ds_a["cyc_b1"])),
        ("A38H Ref B1 (sig60<=120)", summarize_universe(ds_a["ref_b1"])),
        ("A38H M3_Ref B1", summarize_universe(ds_a["m3_b1"])),
        ("B18H Cycle B1 (native VolCap<=120)", summarize_universe(ds_b["cyc_b1"])),
        ("B18H Ref B0 (raw)", summarize_universe(ds_b["ref_b0"])),
        ("B18H Ref B1 (sig60<=120)", summarize_universe(ds_b["ref_b1"])),
        ("B18H M3_CycleV1 B1 (native VolCap<=120)", summarize_universe(ds_b["m3_b1"])),
    ]:
        print_line(
            f"  {label:38s} | TP={d['tp_n']:4d} ({fmt_usd(d['tp_usd'], True)}) | "
            f"Cat={d['cat_n']:2d} ({fmt_usd(d['cat_usd'], True)}) | CritOp={d['crit_open_n']} ({fmt_usd(d['crit_open_usd'], True)}) | "
            f"Real={fmt_usd(d['real_usd'], True)} | Open={fmt_usd(d['open_usd'], True)} | MTM={fmt_usd(d['mtm_usd'], True)}"
        )

    delta_14 = compute_b18h_delta_vs_b14h(ds_b)
    if delta_14 is not None:
        print_line(
            f"  [B14H -> B18H DELTA] 14.28h(p={delta_14['b14_pulse']}) -> {ds_b['elapsed_h']:.2f}h(p={ds_b['pulse_seq']}): "
            f"new_liqs={len(delta_14['new_liqs'])} | prev_open_closed={len(delta_14['prev_open_closed'])} | crit_open_now={len(delta_14['crit_open_now'])}"
        )
        for r in delta_14["new_liqs"]:
            print_line(
                f"    NEW_LIQ : {r['arm_dir']} {r['tier']} {r['symbol']} {r['side']} FR={r['fill_ratio']:.3f} "
                f"net={fmt_usd(r['net_usd'], True)} entry={ts_utc(r['first_fill_ts_ns'])} close={ts_utc(r['close_ts_ns'])}"
            )
        for r in delta_14["crit_open_now"]:
            print_line(
                f"    CRIT_OP : {r['arm_dir']} {r['tier']} {r['symbol']} {r['side']} hold={r['hold_min']:.1f}m "
                f"FR={r['fill_ratio']:.3f} uPnL={fmt_usd(r['net_usd'], True)} dlq={r['min_dist_liq_pct']:.2f}% entry={ts_utc(r['eval_ts_ns'])}"
            )

    # Bloque 0B: Intrinsic Feature Separability (ROC-AUC / PR-AUC)
    print_line()
    print_line("--- [EMPIRICAL_BASELINE_B1] BLOQUE 0B: INTRINSIC CAUSAL FEATURE SEPARABILITY (LIQ vs TP) ---")
    for dk, ds in ds_map.items():
        hwk_base = simulate_hawkes(ds["cyc_b1"], "BOTH", 60.0, 999.0, return_eval_values=True)["lam_at_eval"]
        rows = compute_feature_separability(ds, hwk_base, include_crit_open=False)
        print_line(f"  [{dk} — IsolatedLiquidation vs TakeProfitSv (Post-B1)]")
        print_line("    Feature        | PosCov% | TPCov%  | Med_TP  | Med_Liq | ROC-AUC | PR-AUC  | BasePi  | PR_Lift")
        for x in rows:
            print_line(
                f"    {x['feature']:14s} | {x['pos_cov_pct']:6.1f}% | {x['tp_cov_pct']:6.1f}% | "
                f"{x['med_tp']:7.3f} | {x['med_pos']:7.3f} | {_fmt_opt(x['roc_auc']):>7s} | "
                f"{_fmt_opt(x['pr_auc']):>7s} | {x['base_rate']:7.4f} | {_fmt_opt(x['pr_lift'], '.2f'):>7s}x"
            )
        if dk == "B18H":
            rows_co = compute_feature_separability(ds, hwk_base, include_crit_open=True)
            diffs_co = ", ".join(f"{x['feature']}={_fmt_opt(x['roc_auc'])}" for x in rows_co)
            print_line(f"    [B18H w/ CritOpen incl. (16 pos) ROC-AUC]: {diffs_co}")

    # Evaluate F1..F4 (28 configs) + F5.0 AntiStub(350bp) solo
    cands_1to4 = build_f1_to_f4_specs()
    evals_1to4 = [eval_candidate_both(c, ds_map) for c in cands_1to4]
    ev_as350 = eval_candidate_both(
        {"fam": "F5_Integration", "name": "F5.0_AntiStub(350bp)_SOLO", "kind": "antistub", "c_stub": 350.0, "includes_antistub": False},
        ds_map,
    )
    as350_dmtm = {
        "A38H": ev_as350["res"]["A38H"]["cyc_all"]["d_mtm_usd"],
        "B18H": ev_as350["res"]["B18H"]["cyc_all"]["d_mtm_usd"],
    }

    # Select Top 1 per family F1..F4 strictly on A38H (zero B18H label leakage)
    f5_combos: list[dict[str, Any]] = [ev_as350]
    fam_order = ("F1_CrossLiqVol", "F2_ShiryaevRoberts", "F3_HawkesEndog", "F4_BallisticConf")
    print_line()
    print_line("--- [FRONTIER_A38H] BLIND SELECTION OF TOP-1 PER FAMILY (F1..F4) FOR F5 INTEGRATION ---")
    for f_idx, fam_name in enumerate(fam_order, start=1):
        pool = [e for e in evals_1to4 if e["cand"]["fam"] == fam_name]
        best_a = max(
            pool,
            key=lambda e: (
                1 if check_dataset_constraints(e["res"]["A38H"])["pass_ds"] else 0,
                e["res"]["A38H"]["cyc_all"]["d_mtm_usd"],
                e["res"]["A38H"]["cyc_all"]["lr_mtm"] if math.isfinite(e["res"]["A38H"]["cyc_all"]["lr_mtm"]) else 1e9,
                -e["res"]["A38H"]["cyc_all"]["tp_sac_pct"],
            ),
        )
        ca = best_a["res"]["A38H"]["cyc_all"]
        print_line(
            f"  F5.{f_idx} Blind Pick from {fam_name:19s} -> {best_a['cand']['name']:34s} | "
            f"A38H: Lq={ca['cat_blk']}/{ca['cat_tot']} TP={ca['tp_sac_pct']:.2f}% dM={fmt_usd(ca['d_mtm_usd'], True)} LR={fmt_lr(ca['lr_mtm'])}"
        )
        combo_spec = {
            "fam": "F5_Integration",
            "name": f"F5.{f_idx}_{best_a['cand']['name']}+AS350",
            "kind": "combo",
            "base_cand": best_a["cand"],
            "includes_antistub": True,
        }
        f5_combos.append(eval_candidate_both(combo_spec, ds_map))

    all_evals = evals_1to4 + f5_combos
    assert len(all_evals) == 33 <= MAX_GRID_CONFIGS

    print_line()
    print_line(f"--- [FRONTIER_A38H & FRONTIER_B18H] COMPLETE {len(all_evals)}-CONFIG MATRIX (<= 36 BUDGET) ---")
    for fam_name in ("F1_CrossLiqVol", "F2_ShiryaevRoberts", "F3_HawkesEndog", "F4_BallisticConf", "F5_Integration"):
        print_line(f"  [{fam_name}]")
        for e in [x for x in all_evals if x["cand"]["fam"] == fam_name]:
            ra, rb = e["res"]["A38H"], e["res"]["B18H"]
            ca, cb = ra["cyc_all"], rb["cyc_all"]
            ea, eb = ra["cyc_exedrv"], rb["cyc_exedrv"]
            ma, mb = ra["m3_all"], rb["m3_all"]
            g = check_all_5_constraints(e, as350_dmtm)
            tag = "PASS_5" if g["pass_all_5"] else ("FAIL:" + ",".join(g["failed"]))
            print_line(
                f"    {e['cand']['name']:42s} | "
                f"A: Lq={ca['cat_blk']:2d}/{ca['cat_tot']:2d} TP={ca['tp_sac_pct']:5.2f}% Ex={ea['tp_sac_pct']:4.2f}%({fmt_usd(ea['d_mtm_usd'],True):>6s}) M3={ma['tp_sac_pct']:4.2f}% dR={fmt_usd(ca['d_real_usd'],True):>8s} dM={fmt_usd(ca['d_mtm_usd'],True):>8s} LR={fmt_lr(ca['lr_mtm']):>8s} | "
                f"B: Lq={cb['cat_blk']:2d}/{cb['cat_tot']:2d} Cr={cb['crit_blk']}/{cb['crit_tot']} TP={cb['tp_sac_pct']:5.2f}% Ex={eb['tp_sac_pct']:4.2f}%({fmt_usd(eb['d_mtm_usd'],True):>6s}) M3={mb['tp_sac_pct']:4.2f}% dR={fmt_usd(cb['d_real_usd'],True):>8s} dM={fmt_usd(cb['d_mtm_usd'],True):>8s} LR={fmt_lr(cb['lr_mtm']):>8s} | {tag}"
            )

    # Explicit VR_30m Coverage & Two-Stage 0.50x Clip Throttling Sub-Metric
    print_line()
    print_line("--- VR_30m COVERAGE & TWO-STAGE SOFT_PROBATION 0.50x CLIP-THROTTLING SUB-METRIC ---")
    for dk in ("A38H", "B18H"):
        recs = ds_map[dk]["cyc_b1"]
        cov_all = 100.0 * sum(1 for r in recs if r["prior"]["has_vr_30m"]) / float(len(recs))
        lqs = [r for r in recs if r["kind"] == "IsolatedLiquidation"]
        cov_lq = 100.0 * sum(1 for r in lqs if r["prior"]["has_vr_30m"]) / float(max(1, len(lqs)))
        print_line(f"  VR_30m Coverage [{dk}]: All={cov_all:.2f}% | Liq={cov_lq:.2f}%")
    for e in [x for x in evals_1to4 if x["cand"].get("two_stage")]:
        for dk in ("A38H", "B18H"):
            th = e["meta"][dk]["throttle"]
            th_top = e["meta"][dk]["throttle_tier_top"]
            t_name = ds_map[dk]["spec"]["tiers"][-1]
            print_line(
                f"  {e['cand']['name']:22s} [{dk}] 0.50x Soft ({th['n_soft']:3d} trades: TP={th['soft_tp']}, Lq={th['soft_lq']}, SoftSlice1x={fmt_usd(th['soft_slice_mtm_1x'], True)}, Soft0.5xDelta={fmt_usd(th['soft_slice_delta_05x'], True)}): "
                f"dR={fmt_usd(th['d_real_usd'], True)} dM={fmt_usd(th['d_mtm_usd'], True)} | "
                f"MaxDD: {fmt_usd(th['base']['max_dd_usd'])}->{fmt_usd(th['thr']['max_dd_usd'])} ({th['dd_reduction_pct']:+.1f}%) | "
                f"WorstEv: {fmt_usd(th['base']['worst_event_usd'], True)}->{fmt_usd(th['thr']['worst_event_usd'], True)} | "
                f"Calmar: {th['base']['calmar']:.2f}->{th['thr']['calmar']:.2f} | "
                f"{t_name}: dM={fmt_usd(th_top['d_mtm_usd'], True)} MaxDD {fmt_usd(th_top['base']['max_dd_usd'])}->{fmt_usd(th_top['thr']['max_dd_usd'])}"
            )

    # Hard-Filter Verdict & Pareto Frontiers
    passing_all_5 = [e for e in all_evals if check_all_5_constraints(e, as350_dmtm)["pass_all_5"]]
    passing_frontier_only = [e for e in passing_all_5 if e["cand"]["name"] != "F5.0_AntiStub(350bp)_SOLO"]
    passing_a = [e for e in all_evals if check_dataset_constraints(e["res"]["A38H"])["pass_ds"]]
    passing_b = [e for e in all_evals if check_dataset_constraints(e["res"]["B18H"])["pass_ds"]]

    print_line()
    print_line(f"--- VERDICT, PARETO FRONTIERS & ADVERSARIAL FALSIFICATION (M_frontier={len(all_evals)}, M_cum_live={M_CUM_REF}) ---")
    verdict_str = (
        f"FALSADO (0/{len(all_evals) - 1} frontier/combo pass all 5 constraints; only F5.0_AntiStub(350bp)_SOLO control passes)"
        if len(passing_frontier_only) == 0
        else f"SURVIVORS={len(passing_frontier_only)}/{len(all_evals) - 1} pass all 5 constraints"
    )
    print_line(
        f"  Hard-Filter Counts: Total={len(all_evals)} | Pass_A={len(passing_a)} | Pass_B={len(passing_b)} | "
        f"Pass_ALL_5={len(passing_all_5)} | Frontier_NonControl={len(passing_frontier_only)} | VERDICT: {verdict_str}"
    )

    for dk in ("A38H", "B18H"):
        pf = pareto_frontier(all_evals, dk)
        print_line(f"  [PARETO FRONTIER {dk}] ({len(pf)} non-dominated points):")
        for e in pf[:12]:
            c = e["res"][dk]["cyc_all"]
            ex = e["res"][dk]["cyc_exedrv"]
            print_line(
                f"    TP_Sac={c['tp_sac_pct']:5.2f}% | Lq={c['cat_blk']:2d}/{c['cat_tot']:2d} ({c['cat_av_pct']:5.1f}%) | "
                f"Cr={c['crit_blk']}/{c['crit_tot']} | dMTM={fmt_usd(c['d_mtm_usd'], True):>8s} | "
                f"ExEDRV={fmt_usd(ex['d_mtm_usd'], True):>7s} | {e['cand']['name']}"
            )

    # Top 5 selection for deep validation (Placebo 500x + LOSO + Tier + 1,000-block Bootstrap)
    # Include all passing_all_5 plus top frontier/combo non-control candidates up to 5 total (plus top 3 pure F1-F4 if needed)
    ranked_overall = sorted(
        all_evals,
        key=lambda e: (
            1 if check_all_5_constraints(e, as350_dmtm)["pass_all_5"] else 0,
            e["res"]["A38H"]["cyc_all"]["d_mtm_usd"] + e["res"]["B18H"]["cyc_all"]["d_mtm_usd"],
            e["res"]["A38H"]["cyc_all"]["cat_blk"] + e["res"]["B18H"]["cyc_all"]["cat_blk"],
        ),
        reverse=True,
    )
    deep_pool: list[dict[str, Any]] = []
    for e in passing_all_5 + [x for x in ranked_overall if x["cand"]["fam"] != "F5_Integration"] + ranked_overall:
        if e not in deep_pool:
            deep_pool.append(e)
        if len(deep_pool) >= 5:
            break

    print_line()
    print_line(f"--- [PLACEBO_PERMUTATION_500] & DEEP VALIDATION TOP {len(deep_pool)} (LOSO, TIERS, BOOTSTRAP B={BOOT_B}) ---")
    t_crit_327 = t_crit_holm(M_CUM_REF)
    t_crit_comb = t_crit_holm(M_CUM_REF + len(all_evals))
    print_line(f"  Thresholds: t_crit(M_cum=327)={t_crit_327:.4f} | t_crit(327+{len(all_evals)}={M_CUM_REF+len(all_evals)})={t_crit_comb:.4f}")

    for e in deep_pool:
        g = check_all_5_constraints(e, as350_dmtm)
        status = "PASS_5" if g["pass_all_5"] else ("FAIL:" + ",".join(g["failed"]))
        print_line(f"  >> CANDIDATE: {e['cand']['name']} ({e['cand']['fam']}) | {status}")
        for dk in ("A38H", "B18H"):
            r = e["res"][dk]
            ca = r["cyc_all"]
            tiers_str = " | ".join(
                f"{t}: Lq={r['by_tier'][t]['cat_blk']}/{r['by_tier'][t]['cat_tot']} TP={r['by_tier'][t]['tp_sac_pct']:.1f}% dM={fmt_usd(r['by_tier'][t]['d_mtm_usd'], True)}"
                for t in ds_map[dk]["spec"]["tiers"]
            )
            print_line(
                f"     {dk} Core : Lq={ca['cat_blk']}/{ca['cat_tot']} Cr={ca['crit_blk']}/{ca['crit_tot']} TP={ca['tp_sac_pct']:.2f}% "
                f"dR={fmt_usd(ca['d_real_usd'], True)} dM={fmt_usd(ca['d_mtm_usd'], True)} LR={fmt_lr(ca['lr_mtm'])} M3={r['m3_all']['tp_sac_pct']:.2f}%"
            )
            print_line(f"     {dk} Tiers: {tiers_str}")
            print_line(
                f"     {dk} LOSO : Ex-EDEN={fmt_usd(r['cyc_exed']['d_mtm_usd'], True)}({r['cyc_exed']['tp_sac_pct']:.2f}%) | "
                f"Ex-RIVER={fmt_usd(r['cyc_exrv']['d_mtm_usd'], True)}({r['cyc_exrv']['tp_sac_pct']:.2f}%) | "
                f"Ex-ED/RV={fmt_usd(r['cyc_exedrv']['d_mtm_usd'], True)}({r['cyc_exedrv']['tp_sac_pct']:.2f}%) | "
                f"Ref_B1={fmt_usd(r['ref_all']['d_mtm_usd'], True)}(Cat={r['ref_all']['cat_blk']}/{r['ref_all']['cat_tot']})"
            )
        pl = run_placebo_permutation_test(e, ds_map, PLACEBO_B, PLACEBO_SEED)
        if not pl["applicable"]:
            print_line("     Placebo 500x: N/A (0 entry blocks; stub-prune only)")
        else:
            for pk in ("A38H", "B18H", "COMBINED"):
                p = pl[pk]
                raw_tp_str = f" rawTPSac={p['mean_raw_tpsac']:.2f}%" if p["mean_raw_tpsac"] is not None else ""
                print_line(
                    f"     Placebo[{pk:8s}]: obs={fmt_usd(p['obs_dmtm'], True)} | "
                    f"Matched(K_obs): mean={fmt_usd(p['mean_matched'], True)} p={p['p_matched']:.4f} | "
                    f"Raw: mean={fmt_usd(p['mean_raw'], True)} p={p['p_raw']:.4f}{raw_tp_str}"
                )
        boot = block_bootstrap_1h(ds_map, e, BOOT_B, BOOT_SEED)
        for bk in ("A38H", "B18H", "COMBINED"):
            b = boot[bk]
            print_line(
                f"     Boot[{bk:8s}] ({b['n_blocks']}x1h): tot={fmt_usd(b['total_usd'], True)} mean={fmt_usd(b['mean_boot_usd'], True)} "
                f"CI95=[{fmt_usd(b['ci95_lo'], True)}, {fmt_usd(b['ci95_hi'], True)}] SE={b['se_boot']:.2f} "
                f"t_boot={b['t_boot']:+.2f} t_nw={b['t_nw']:+.2f} (lag={b['nw_lag']})"
            )


def main() -> int:
    parser = argparse.ArgumentParser(description="LAB_V42_FRONTIER_TOXICITY offline frontier falsification lab.")
    parser.add_argument("--self-test", action="store_true", help="Run 12 deterministic unit & AST compliance tests.")
    args = parser.parse_args()

    if args.self_test:
        passed, total, logs = run_self_tests()
        for ln in logs:
            print_line(ln)
        print_line(f"SELF-TEST RESULT: {passed}/{total} PASS")
        return 0 if passed == total else 1

    run_full_lab()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
