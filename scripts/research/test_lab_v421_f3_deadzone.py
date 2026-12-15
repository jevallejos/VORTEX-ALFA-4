#!/usr/bin/env python3
"""Independent QA / Red-Team black-box unittest suite for Lab Express F3 (Deadzone 72-120 bps)."""

from __future__ import annotations

import ast
import copy
import math
import pathlib
import sys
import unittest
from typing import Any

_RESEARCH_DIR = pathlib.Path(__file__).resolve().parent
if str(_RESEARCH_DIR) not in sys.path:
    sys.path.insert(0, str(_RESEARCH_DIR))

import lab_v42_v3_fortress_lab2 as lab2  # noqa: E402
from lab_f3_deadzone import (  # noqa: E402
    BLIND_KEY,
    COMBINED_KEY,
    CUT_ORDER,
    DISJOINT_4_SEGMENTS,
    K_LAB_F3,
    M_CUM_F3,
    M_CUM_PREV,
)
from lab_f3_deadzone.eval_engine import (  # noqa: E402
    V41_BLIND_KEY,
    V41_PRE_KEY,
    _build_veto_impact_models,
    combine_4cuts_disjoint,
    evaluate_all_arms,
    slice_v41_and_build_blind_8h,
)
from lab_f3_deadzone.liq_autopsy import (  # noqa: E402
    analyze_v42_slot_veto_opportunity,
    build_liquidation_autopsy,
)
from lab_f3_deadzone.shields_f3 import (  # noqa: E402
    ARM_ORDER,
    CANDIDATE_ORDER,
    apply_shield_to_cut,
    compute_fast_dual_flags,
    compute_postvc_flags,
    evaluate_entry_decision,
    precompute_cut_shield_flags,
)
from lab_f3_deadzone.stats_gates import (  # noqa: E402
    T_CRIT_388,
    _LOSO_EX_SYM0_KEY,
    evaluate_gates_g1_g5,
    run_stats_and_verdict,
)


_BASE_TS_NS = 1_797_000_000_000_000_000


def _make_pulse_series(
    sig_vals: list[float],
    *,
    base_ts_ns: int = _BASE_TS_NS,
    sig2h_vals: list[float] | None = None,
    sig4h_vals: list[float] | None = None,
) -> tuple[list[dict[str, Any]], list[int]]:
    plist: list[dict[str, Any]] = []
    ts_keys: list[int] = []
    for i, s60 in enumerate(sig_vals):
        ts = base_ts_ns + (i + 1) * lab2.NS_PER_MIN
        s2h = float(sig2h_vals[i]) if sig2h_vals is not None else 30.0
        s4h = float(sig4h_vals[i]) if sig4h_vals is not None else 30.0
        plist.append(
            {
                "pulse_seq": i + 1,
                "ts_ns": ts,
                "sig60": float(s60),
                "sig2h_med": s2h,
                "sig4h_med": s4h,
            }
        )
        ts_keys.append(ts)
    return plist, ts_keys


def _build_synthetic_eval_for_gates(
    cand_arms: list[str] | None = None,
    *,
    base_ts_ns: int = _BASE_TS_NS,
) -> dict[str, Any]:
    if cand_arms is None:
        cand_arms = ["F3_VC80", "F3_VC90"]
    c0_comb_recs = [
        lab2._qa_make_rec(
            "C0_T1", "SYM_A", "Long", 10_000_000_000, 100_000_000,
            base_ts_ns + 10 * lab2.NS_PER_MIN, base_ts_ns + 20 * lab2.NS_PER_MIN,
            "TakeProfitSv", real_e8=100_000_000, cut_key="V3_ONLY",
        ),
        lab2._qa_make_rec(
            "C0_T2", "SYM_B", "Long", 10_000_000_000, 100_000_000,
            base_ts_ns + 2 * lab2.NS_PER_HOUR, base_ts_ns + 3 * lab2.NS_PER_HOUR,
            "IsolatedLiquidation", real_e8=-800_000_000, cut_key="V42_4H",
        ),
    ]
    c1_comb_recs = [dict(r) for r in c0_comb_recs]
    c0_blind_recs = [dict(c0_comb_recs[1])]
    c1_blind_recs = [dict(c1_comb_recs[1])]

    arms_dict: dict[str, Any] = {
        "C0_V1_HYPER": {
            "views": {"fixed_clip": {"frictions": {"taker_5": {"cuts": {
                COMBINED_KEY: {"d_mtm_vs_c0_e8": 0, "d_mtm_vs_c1_e8": 0},
                BLIND_KEY: {"d_mtm_vs_c0_e8": 0, "d_mtm_vs_c1_e8": 0},
                "V42_4H": {"liqs": 5},
            }}}}}
        },
        "C1_F3_LIVE_A24": {
            "views": {"fixed_clip": {"frictions": {"taker_5": {"cuts": {
                COMBINED_KEY: {"d_mtm_vs_c0_e8": 100_000_000, "d_mtm_vs_c1_e8": 0},
                BLIND_KEY: {"d_mtm_vs_c0_e8": 0, "d_mtm_vs_c1_e8": 0},
                "V42_4H": {"liqs": 5},
            }}}}}
        },
    }
    combined_recs: dict[tuple[str, str, str], list[dict[str, Any]]] = {
        ("C0_V1_HYPER", "fixed_clip", "taker_5"): c0_comb_recs,
        ("C1_F3_LIVE_A24", "fixed_clip", "taker_5"): c1_comb_recs,
    }
    blind_recs: dict[tuple[str, str, str], list[dict[str, Any]]] = {
        ("C0_V1_HYPER", "fixed_clip", "taker_5"): c0_blind_recs,
        ("C1_F3_LIVE_A24", "fixed_clip", "taker_5"): c1_blind_recs,
    }

    for idx, arm in enumerate(cand_arms):
        cand_comb_recs = [
            lab2._qa_make_rec(
                "C0_T1", "SYM_A", "Long", 10_000_000_000, 100_000_000,
                base_ts_ns + 10 * lab2.NS_PER_MIN, base_ts_ns + 20 * lab2.NS_PER_MIN,
                "TakeProfitSv", real_e8=100_000_000, cut_key="V3_ONLY",
            ),
            lab2._qa_make_rec(
                f"{arm}_B", "SYM_B", "Long", 10_000_000_000, 100_000_000,
                base_ts_ns + 4 * lab2.NS_PER_HOUR, base_ts_ns + 5 * lab2.NS_PER_HOUR,
                "TakeProfitSv", real_e8=500_000_000 + idx * 100_000_000, cut_key="V42_4H",
            ),
        ]
        combined_recs[(arm, "fixed_clip", "taker_5")] = cand_comb_recs
        blind_recs[(arm, "fixed_clip", "taker_5")] = [dict(cand_comb_recs[1])]

        d_c1 = 400_000_000 + idx * 100_000_000
        d_c0 = 500_000_000 + idx * 100_000_000
        arms_dict[arm] = {
            "views": {
                "fixed_clip": {
                    "frictions": {
                        "taker_5": {
                            "cuts": {
                                COMBINED_KEY: {
                                    "d_mtm_vs_c0_e8": d_c0,
                                    "d_mtm_vs_c1_e8": d_c1,
                                    "tp_sac_pct_vs_c0": 2.0,
                                    "tp_sac_pct_vs_c1": 1.5,
                                    "max_dd_pct": 1.5,
                                },
                                BLIND_KEY: {"d_mtm_vs_c1_e8": 200_000_000},
                                "V42_4H": {"liqs": 2},
                                "V3_ONLY": {"d_mtm_vs_c1_e8": 100_000_000},
                                "V40_38H": {"d_mtm_vs_c1_e8": 150_000_000},
                                "V41_PRE_38H": {"d_mtm_vs_c1_e8": -20_000_000},
                            }
                        }
                    }
                },
                "compounded": {
                    "frictions": {
                        "taker_5": {
                            "cuts": {
                                COMBINED_KEY: {
                                    "d_mtm_vs_c0_e8": d_c0 + 50_000_000,
                                    "d_mtm_vs_c1_e8": d_c1 + 50_000_000,
                                }
                            }
                        }
                    }
                },
            }
        }

    return {
        "meta": {
            "primary_friction": "taker_5",
            "combined_key": COMBINED_KEY,
            "blind_key": BLIND_KEY,
            "candidate_order": list(cand_arms),
            "disjoint_4_segments": list(DISJOINT_4_SEGMENTS),
        },
        "invariants": {
            "drift_zero_all": True,
            "lookahead_violations_total": 0,
        },
        "arms": arms_dict,
        "combined_recs": combined_recs,
        "blind_recs": blind_recs,
    }


class _MockBar:
    def __init__(self, ts_ns: int, mid_e8: int, high_mid_e8: int | None = None, low_mid_e8: int | None = None) -> None:
        self.ts_ns = int(ts_ns)
        self.mid_e8 = int(mid_e8)
        self.high_mid_e8 = int(mid_e8 if high_mid_e8 is None else high_mid_e8)
        self.low_mid_e8 = int(mid_e8 if low_mid_e8 is None else low_mid_e8)


class _MockMarketIndex:
    def __init__(self, bars_by_sym: dict[str, list[_MockBar]]) -> None:
        self.by_symbol = {s: sorted(v, key=lambda b: b.ts_ns) for s, v in bars_by_sym.items()}
        self.ts_by_symbol = {s: [b.ts_ns for b in v] for s, v in self.by_symbol.items()}

    def bar_at_or_before(self, sym: str, ts_ns: int) -> _MockBar | None:
        bars = self.by_symbol.get(sym, ())
        ts_l = self.ts_by_symbol.get(sym, ())
        import bisect
        idx = bisect.bisect_right(ts_l, ts_ns) - 1
        return bars[idx] if idx >= 0 else None

    def slice_window(self, sym: str, lo_ns: int, hi_ns: int) -> list[_MockBar]:
        bars = self.by_symbol.get(sym, ())
        ts_l = self.ts_by_symbol.get(sym, ())
        import bisect
        lo = bisect.bisect_left(ts_l, lo_ns)
        hi = bisect.bisect_right(ts_l, hi_ns)
        return list(bars[lo:hi])


class TestLabV421F3Deadzone(unittest.TestCase):
    """Black-box & red-team audit tests for Lab Express F3."""

    def test_01_zero_lookahead_future_mutation_all_arms(self) -> None:
        """Future mutations at t >= entry_ts_ns (pulses & intra-minute breaches) never alter any of the 8 arms."""
        sym = "SYM_A"
        sig_vals = [30.0] * 14 + [75.0] * 10
        plist, ts_keys = _make_pulse_series(sig_vals)

        # Case A: intra-minute entry between pulse index 14 and 15
        entry_intra = ts_keys[14] + 15 * lab2.NS_PER_SEC
        # Case B: exact pulse boundary entry equal to ts_keys[15]
        entry_boundary = ts_keys[15]

        for entry_ts in (entry_intra, entry_boundary):
            for arm in ARM_ORDER:
                pre_base = precompute_cut_shield_flags(arm, {sym: plist}, breach_ts_by_sym={sym: []})
                dec_base = evaluate_entry_decision(
                    arm, sym, entry_ts, 75.0, plist, ts_keys, pre_base[sym], breach_ts_sym=[]
                )
                self.assertIsNotNone(dec_base["obs_ts_ns"])
                self.assertLess(int(dec_base["obs_ts_ns"]), entry_ts)

                mut_plist = [dict(p) for p in plist]
                for p in mut_plist:
                    if int(p["ts_ns"]) >= entry_ts:
                        p["sig60"] = 9999.0
                        p["sig2h_med"] = 9999.0
                        p["sig4h_med"] = 9999.0
                mut_breaches = [entry_ts, entry_ts + 1, entry_ts + 30 * lab2.NS_PER_SEC]

                pre_mut = precompute_cut_shield_flags(arm, {sym: mut_plist}, breach_ts_by_sym={sym: mut_breaches})
                dec_mut = evaluate_entry_decision(
                    arm, sym, entry_ts, 75.0, mut_plist, ts_keys, pre_mut[sym], breach_ts_sym=mut_breaches
                )
                self.assertEqual(dec_base, dec_mut, f"Lookahead violation on {arm} at entry_ts={entry_ts}")

        # Verify apply_shield_to_cut reports zero lookahead violations across all 8 arms
        cut = {
            "series": {sym: plist},
            "ts_keys": {sym: ts_keys},
            "breach_ts_by_sym": {sym: [entry_intra + 5]},
            "tradeable_symbols": [sym],
            "active_window_bounds": [(ts_keys[0], ts_keys[-1])],
        }
        recs = [
            lab2._qa_make_rec(
                "U_CAUSAL", sym, "Long", 10_000_000_000, 100_000_000,
                entry_intra, entry_intra + 10 * lab2.NS_PER_MIN, "TakeProfitSv",
                sig60_entry=75.0, cut_key="V42_4H",
            )
        ]
        for arm in ARM_ORDER:
            res = apply_shield_to_cut(arm, recs, cut)
            self.assertEqual(res["lookahead_violations"], 0, f"Lookahead count != 0 on {arm}")

    def test_02_vc80_exact_boundaries(self) -> None:
        """F3_VC80 passes 80.00, vetoes 80.01, and vetoes NaN/+Inf/-Inf."""
        sym = "SYM_A"
        plist, ts_keys = _make_pulse_series([30.0] * 5)
        entry_ts = ts_keys[-1] + 10 * lab2.NS_PER_SEC
        pre = {"a24": [0] * len(plist), "extra": [0] * len(plist)}

        dec_pass = evaluate_entry_decision("F3_VC80", sym, entry_ts, 80.00, plist, ts_keys, pre)
        self.assertFalse(dec_pass["blocked"])
        self.assertFalse(dec_pass["extra_blocked"])
        self.assertEqual(dec_pass["layer"], "PASS")

        for bad_val in (80.01, float("nan"), float("inf"), float("-inf")):
            dec_veto = evaluate_entry_decision("F3_VC80", sym, entry_ts, bad_val, plist, ts_keys, pre)
            self.assertTrue(dec_veto["blocked"], f"Expected veto for {bad_val!r}")
            self.assertTrue(dec_veto["extra_blocked"], f"Expected extra_blocked for {bad_val!r}")
            self.assertEqual(dec_veto["layer"], "EXTRA")

        pulse_chk, _ = _make_pulse_series([80.00, 80.01, float("nan"), float("inf"), float("-inf")])
        flags = precompute_cut_shield_flags("F3_VC80", {sym: pulse_chk})[sym]["extra"]
        self.assertEqual(flags, [0, 1, 1, 1, 1])

    def test_03_vc90_exact_boundaries(self) -> None:
        """F3_VC90 passes 90.00, vetoes 90.01, and vetoes NaN/+Inf/-Inf."""
        sym = "SYM_A"
        plist, ts_keys = _make_pulse_series([30.0] * 5)
        entry_ts = ts_keys[-1] + 10 * lab2.NS_PER_SEC
        pre = {"a24": [0] * len(plist), "extra": [0] * len(plist)}

        dec_pass = evaluate_entry_decision("F3_VC90", sym, entry_ts, 90.00, plist, ts_keys, pre)
        self.assertFalse(dec_pass["blocked"])
        self.assertFalse(dec_pass["extra_blocked"])
        self.assertEqual(dec_pass["layer"], "PASS")

        for bad_val in (90.01, float("nan"), float("inf"), float("-inf")):
            dec_veto = evaluate_entry_decision("F3_VC90", sym, entry_ts, bad_val, plist, ts_keys, pre)
            self.assertTrue(dec_veto["blocked"], f"Expected veto for {bad_val!r}")
            self.assertTrue(dec_veto["extra_blocked"], f"Expected extra_blocked for {bad_val!r}")
            self.assertEqual(dec_veto["layer"], "EXTRA")

        pulse_chk, _ = _make_pulse_series([90.00, 90.01, float("nan"), float("inf"), float("-inf")])
        flags = precompute_cut_shield_flags("F3_VC90", {sym: pulse_chk})[sym]["extra"]
        self.assertEqual(flags, [0, 1, 1, 1, 1])

    def test_04_postvc40_hysteresis_and_intraminute_breach(self) -> None:
        """POSTVC_40: 120.00 no trigger, 120.01 triggers, closed_after=4 blocked, =5 releases <=40.00, re-breach resets, intra-minute breach blocks."""
        # 1) 120.00 does NOT trigger; 120.01 triggers; closed_after=4 stays blocked despite med_15m<=40; closed_after=5 releases at 40.00
        sig_rel = [40.00] * 10 + [120.00, 120.01] + [40.00] * 5
        pl_rel, _ = _make_pulse_series(sig_rel)
        fl_rel = compute_postvc_flags(pl_rel, release_bps=40.0, min_closed_after=5)
        self.assertEqual(fl_rel[:11], [0] * 11, "120.00 must not trigger cooling")
        self.assertEqual(fl_rel[11], 1, "120.01 must trigger cooling")
        # indices 12,13,14,15 are closed_after=1,2,3,4 -> must stay blocked even though 15m median is 40.00
        self.assertEqual(fl_rel[12:16], [1, 1, 1, 1], "closed_after <= 4 must stay blocked")
        # index 16 is closed_after=5 with med_15m == 40.00 -> must release
        self.assertEqual(fl_rel[16], 0, "closed_after == 5 with med_15m == 40.00 must release")

        # 2) At closed_after=5 with med_15m == 40.01 -> stays blocked
        sig_blk = [40.01] * 10 + [120.01] + [40.01] * 6
        pl_blk, _ = _make_pulse_series(sig_blk)
        fl_blk = compute_postvc_flags(pl_blk, release_bps=40.0, min_closed_after=5)
        self.assertEqual(fl_blk[10:], [1] * 7, "med_15m == 40.01 must stay blocked past closed_after=5")

        # 3) Re-breach > 120.0 resets closed_after=0
        sig_re = [40.00] * 10 + [120.01] + [40.00] * 4 + [120.01] + [40.00] * 5
        pl_re, _ = _make_pulse_series(sig_re)
        fl_re = compute_postvc_flags(pl_re, release_bps=40.0, min_closed_after=5)
        # First breach at 10; closed_after=1..4 at 11..14; re-breach at 15 resets closed_after=0;
        # closed_after=1..4 at 16..19 remain 1; closed_after=5 at 20 releases to 0
        self.assertEqual(fl_re[10:20], [1] * 10)
        self.assertEqual(fl_re[20], 0)

        # 4) Intra-minute breach_ts: last_pulse_ts < b_ts < entry_ts_ns blocks immediately AND triggers cooling in compute_postvc_flags
        sym = "SYM_A"
        pl_intra, ts_intra = _make_pulse_series([30.0] * 8)
        last_pulse_ts = ts_intra[0]
        b_ts = last_pulse_ts + 10 * lab2.NS_PER_SEC
        entry_ts = last_pulse_ts + 20 * lab2.NS_PER_SEC
        self.assertLess(last_pulse_ts, b_ts)
        self.assertLess(b_ts, entry_ts)
        self.assertLess(entry_ts, ts_intra[1])

        pre_no_b = precompute_cut_shield_flags("F3_POSTVC_40", {sym: pl_intra}, breach_ts_by_sym={sym: []})
        dec_no_b = evaluate_entry_decision(
            "F3_POSTVC_40", sym, entry_ts, 30.0, pl_intra, ts_intra, pre_no_b[sym], breach_ts_sym=[]
        )
        self.assertFalse(dec_no_b["blocked"])

        dec_with_b = evaluate_entry_decision(
            "F3_POSTVC_40", sym, entry_ts, 30.0, pl_intra, ts_intra, pre_no_b[sym], breach_ts_sym=[b_ts]
        )
        self.assertTrue(dec_with_b["blocked"])
        self.assertTrue(dec_with_b["extra_blocked"])
        self.assertEqual(dec_with_b["layer"], "EXTRA")
        self.assertEqual(dec_with_b["obs_ts_ns"], last_pulse_ts)

        fl_intra = compute_postvc_flags(pl_intra, release_bps=40.0, min_closed_after=5, breach_ts_list=[b_ts])
        # Pulse 0 at ts_intra[0] < b_ts -> 0; Pulse 1 at ts_intra[1] >= b_ts -> triggers cooling (closed_after=0) -> 1;
        # Pulses 2..5 -> closed_after=1..4 -> 1; Pulse 6 -> closed_after=5 with med_15m=30.0 -> 0
        self.assertEqual(fl_intra, [0, 1, 1, 1, 1, 1, 0, 0])

    def test_05_postvc50_exact_release(self) -> None:
        """POSTVC_50 releases at 50.00 when closed_after=5 and stays blocked at 50.01."""
        sym = "SYM_B"
        pl_50, ts_50 = _make_pulse_series([50.00] * 10 + [120.01] + [50.00] * 5)
        fl_50 = compute_postvc_flags(pl_50, release_bps=50.0, min_closed_after=5)
        self.assertEqual(fl_50[10:15], [1, 1, 1, 1, 1])
        self.assertEqual(fl_50[15], 0)

        pl_5001, ts_5001 = _make_pulse_series([50.01] * 10 + [120.01] + [50.01] * 6)
        fl_5001 = compute_postvc_flags(pl_5001, release_bps=50.0, min_closed_after=5)
        self.assertEqual(fl_5001[10:], [1] * 7)

        pre_50 = precompute_cut_shield_flags("F3_POSTVC_50", {sym: pl_50})
        pre_5001 = precompute_cut_shield_flags("F3_POSTVC_50", {sym: pl_5001})
        self.assertFalse(evaluate_entry_decision("F3_POSTVC_50", sym, ts_50[15] + 1, 30.0, pl_50, ts_50, pre_50[sym])["blocked"])
        self.assertTrue(evaluate_entry_decision("F3_POSTVC_50", sym, ts_5001[15] + 1, 30.0, pl_5001, ts_5001, pre_5001[sym])["blocked"])

    def test_06_dual30m_warmup_and_hysteresis(self) -> None:
        """DUAL_30M: n30=14 with med=90 stays 0, n30=15 with med=72.0 triggers 1, stays 1 while med > 40.0, releases <= 40.00."""
        sym = "SYM_A"
        pl_warm, _ = _make_pulse_series([90.0] * 14 + [72.0])
        fl_warm = compute_fast_dual_flags(pl_warm, window_min=30, min_n=15)
        self.assertEqual(fl_warm[:14], [0] * 14)
        self.assertEqual(fl_warm[14], 1)

        # Exact 72.00 triggers at n30=15, whereas 71.99 stays 0
        pl_72, _ = _make_pulse_series([72.0] * 15)
        self.assertEqual(compute_fast_dual_flags(pl_72, window_min=30, min_n=15)[14], 1)
        pl_7199, _ = _make_pulse_series([71.99] * 15)
        self.assertEqual(compute_fast_dual_flags(pl_7199, window_min=30, min_n=15)[14], 0)

        # Hysteresis release: 15x 72.0 then 16x 40.01 -> median at idx 30 is 40.01 -> stays 1
        pl_hi, ts_hi = _make_pulse_series([72.0] * 15 + [40.01] * 16)
        fl_hi = compute_fast_dual_flags(pl_hi, window_min=30, min_n=15)
        self.assertEqual(fl_hi[14:], [1] * 17)

        # 15x 72.0 then 16x 40.00 -> at idx 29 (15x 72, 15x 40) med=56.0 -> 1; at idx 30 (14x 72, 16x 40) med=40.00 -> 0
        pl_rel, ts_rel = _make_pulse_series([72.0] * 15 + [40.00] * 16)
        fl_rel = compute_fast_dual_flags(pl_rel, window_min=30, min_n=15)
        self.assertEqual(fl_rel[14:30], [1] * 16)
        self.assertEqual(fl_rel[30], 0)

        pre_hi = precompute_cut_shield_flags("F3_DUAL_30M", {sym: pl_hi})
        pre_rel = precompute_cut_shield_flags("F3_DUAL_30M", {sym: pl_rel})
        self.assertTrue(evaluate_entry_decision("F3_DUAL_30M", sym, ts_hi[30] + 1, 30.0, pl_hi, ts_hi, pre_hi[sym])["blocked"])
        self.assertFalse(evaluate_entry_decision("F3_DUAL_30M", sym, ts_rel[30] + 1, 30.0, pl_rel, ts_rel, pre_rel[sym])["blocked"])

    def test_07_dual60m_warmup_and_hysteresis(self) -> None:
        """DUAL_60M: n60=29 with med=90 stays 0, n60=30 with med=72.0 triggers 1, stays 1 while med > 40.0, releases <= 40.00."""
        sym = "SYM_B"
        pl_warm, _ = _make_pulse_series([90.0] * 29 + [72.0])
        fl_warm = compute_fast_dual_flags(pl_warm, window_min=60, min_n=30)
        self.assertEqual(fl_warm[:29], [0] * 29)
        self.assertEqual(fl_warm[29], 1)

        pl_72, _ = _make_pulse_series([72.0] * 30)
        self.assertEqual(compute_fast_dual_flags(pl_72, window_min=60, min_n=30)[29], 1)
        pl_7199, _ = _make_pulse_series([71.99] * 30)
        self.assertEqual(compute_fast_dual_flags(pl_7199, window_min=60, min_n=30)[29], 0)

        pl_hi, ts_hi = _make_pulse_series([72.0] * 30 + [40.01] * 31)
        fl_hi = compute_fast_dual_flags(pl_hi, window_min=60, min_n=30)
        self.assertEqual(fl_hi[29:], [1] * 32)

        pl_rel, ts_rel = _make_pulse_series([72.0] * 30 + [40.00] * 31)
        fl_rel = compute_fast_dual_flags(pl_rel, window_min=60, min_n=30)
        self.assertEqual(fl_rel[29:60], [1] * 31)
        self.assertEqual(fl_rel[60], 0)

        pre_hi = precompute_cut_shield_flags("F3_DUAL_60M", {sym: pl_hi})
        pre_rel = precompute_cut_shield_flags("F3_DUAL_60M", {sym: pl_rel})
        self.assertTrue(evaluate_entry_decision("F3_DUAL_60M", sym, ts_hi[60] + 1, 30.0, pl_hi, ts_hi, pre_hi[sym])["blocked"])
        self.assertFalse(evaluate_entry_decision("F3_DUAL_60M", sym, ts_rel[60] + 1, 30.0, pl_rel, ts_rel, pre_rel[sym])["blocked"])

    def test_08_e8_accounting_and_boveda_net_50_50_active(self) -> None:
        """Synthetic evaluate_all_arms >24h with CycleFlush verifies drift==0, no_vault==False, vault_locked>0, wallet+vault-w0==realized, friction monotonicity."""
        t0 = _BASE_TS_NS
        sym_a, sym_b = "SYM_A", "SYM_B"
        epx = 10_000_000_000  # $100
        qty = 100_000_000     # 1.0 unit -> notional $100
        red_px = 9_970_000_000  # -$0.30 gross (~35 bps total cost <= 15% of +$5.00 cycle gain)

        # Disjoint cut time spans: V3_ONLY (4h), V40_38H (4h), V41_EOF_42H (30h > 24h), V42_4H (4h)
        v3_s, v3_e = t0, t0 + 4 * lab2.NS_PER_HOUR
        v40_s, v40_e = v3_e + lab2.NS_PER_MIN, v3_e + 4 * lab2.NS_PER_HOUR + lab2.NS_PER_MIN
        v41_s, v41_e = v40_e + lab2.NS_PER_MIN, v40_e + 30 * lab2.NS_PER_HOUR + lab2.NS_PER_MIN
        v42_s, v42_e = v41_e + lab2.NS_PER_MIN, v41_e + 4 * lab2.NS_PER_HOUR + lab2.NS_PER_MIN
        t_lab3_cut_ns = v41_s + 26 * lab2.NS_PER_HOUR

        def _make_cut_pulses(start_ns: int, end_ns: int) -> tuple[dict[str, list[dict[str, Any]]], dict[str, list[int]], list[int]]:
            n_m = int((end_ns - start_ns) // lab2.NS_PER_MIN) + 1
            pl_a: list[dict[str, Any]] = []
            pl_b: list[dict[str, Any]] = []
            master: list[int] = []
            for m in range(n_m):
                ts = start_ns + m * lab2.NS_PER_MIN
                if ts > end_ns:
                    break
                master.append(ts)
                row = {"pulse_seq": m + 1, "ts_ns": ts, "sig60": 25.0, "sig2h_med": 25.0, "sig4h_med": 25.0}
                pl_a.append(dict(row))
                pl_b.append(dict(row))
            return {sym_a: pl_a, sym_b: pl_b}, {sym_a: list(master), sym_b: list(master)}, master

        cuts: dict[str, dict[str, Any]] = {}
        bounds = {"v40_s": v40_s, "v40_e": v40_e, "v41_s": v41_s, "v41_e": v41_e}

        specs = {
            "V3_ONLY": (
                v3_s, v3_e,
                [lab2._qa_make_rec("V3_TP", sym_a, "Long", epx, qty, v3_s + lab2.NS_PER_MIN, v3_s + lab2.NS_PER_HOUR, "TakeProfitSv", real_e8=200_000_000, cut_key="V3_ONLY")],
                {sym_a: [(v3_s, epx)], sym_b: [(v3_s, epx)]},
            ),
            "V40_38H": (
                v40_s, v40_e,
                [lab2._qa_make_rec("V40_TP", sym_a, "Long", epx, qty, v40_s + lab2.NS_PER_MIN, v40_s + lab2.NS_PER_HOUR, "TakeProfitSv", real_e8=200_000_000, cut_key="V40_38H")],
                {sym_a: [(v40_s, epx)], sym_b: [(v40_s, epx)]},
            ),
            "V41_EOF_42H": (
                v41_s, v41_e,
                [
                    lab2._qa_make_rec("V41_TP1", sym_a, "Long", epx, qty, v41_s + 5 * lab2.NS_PER_MIN, v41_s + 2 * lab2.NS_PER_HOUR, "TakeProfitSv", real_e8=500_000_000, cut_key="V41_EOF_42H"),
                    lab2._qa_make_rec("V41_RED", sym_b, "Long", epx, qty, v41_s + lab2.NS_PER_HOUR, v41_e, "Open", exit_px_e8=red_px, cut_key="V41_EOF_42H"),
                    lab2._qa_make_rec("V41_TP2", sym_a, "Long", epx, qty, v41_s + 27 * lab2.NS_PER_HOUR, v41_s + 28 * lab2.NS_PER_HOUR, "TakeProfitSv", real_e8=150_000_000, cut_key="V41_EOF_42H"),
                ],
                {sym_a: [(v41_s, epx)], sym_b: [(v41_s, epx), (v41_s + 2 * lab2.NS_PER_HOUR, red_px)]},
            ),
            "V42_4H": (
                v42_s, v42_e,
                [lab2._qa_make_rec("V42_TP", sym_a, "Long", epx, qty, v42_s + lab2.NS_PER_MIN, v42_s + lab2.NS_PER_HOUR, "TakeProfitSv", real_e8=250_000_000, cut_key="V42_4H")],
                {sym_a: [(v42_s, epx)], sym_b: [(v42_s, epx)]},
            ),
        }

        for ck, (cs, ce, recs, ticks) in specs.items():
            ser, tkeys, master = _make_cut_pulses(cs, ce)
            ctx = lab2._qa_build_cut_ctx(recs, ticks, master, cs, ce, cut_key=ck)
            cuts[ck] = {
                "cut_key": ck,
                "start_ns": cs,
                "seal_ts": ce,
                "span_h": float(ce - cs) / float(lab2.NS_PER_HOUR),
                "base_main": recs,
                "series": ser,
                "ts_keys": tkeys,
                "breach_ts_by_sym": {},
                "active_window_bounds": [(cs, ce)],
                "tradeable_symbols": [sym_a, sym_b],
                "cut_ctx": ctx,
            }

        ds = {
            "cuts": cuts,
            "bounds": bounds,
            "t_lab3_cut_ns": t_lab3_cut_ns,
            "t_lab3_cut_utc": lab2.ts_utc(t_lab3_cut_ns),
            "v41_pre_h": float(t_lab3_cut_ns - v41_s) / float(lab2.NS_PER_HOUR),
            "v41_blind_span_h": float(v41_e - t_lab3_cut_ns) / float(lab2.NS_PER_HOUR),
            "blind_new_span_h": float(v41_e - t_lab3_cut_ns + v42_e - v42_s) / float(lab2.NS_PER_HOUR),
        }

        eval_res = evaluate_all_arms(ds, slot_veto_summary={"p_slot_pressure": 0.25}, primary_friction="taker_5")
        inv = eval_res["invariants"]
        self.assertEqual(inv["max_abs_drift_e8"], 0)
        self.assertTrue(inv["drift_zero_all"])
        self.assertTrue(inv["no_vault_false_all"])
        self.assertTrue(inv["friction_monotonicity_all"])
        self.assertEqual(inv["lookahead_violations_total"], 0)
        self.assertEqual(inv["double_prune_violations"], 0)
        self.assertEqual(inv["realized_sum_mismatches"], 0)

        for arm in ARM_ORDER:
            for view in ("fixed_clip", "compounded"):
                for fk in lab2.FRICTION_ORDER:
                    v41_sim = eval_res["sim_cache"][(arm, view, fk)]["V41_EOF_42H"]
                    self.assertGreaterEqual(int(v41_sim["cycle_flushes_count"]), 1, f"Expected CycleFlush on {arm}|{view}|{fk}")
                    self.assertGreater(int(v41_sim["vault_locked_e8"]), 0, f"Expected vault_locked_e8 > 0 on {arm}|{view}|{fk}")
                    self.assertEqual(int(v41_sim["max_abs_drift_e8"]), 0)
                    for ck in CUT_ORDER:
                        sr = eval_res["sim_cache"][(arm, view, fk)][ck]
                        for port in sr["portfolios"]:
                            self.assertEqual(
                                int(port["wallet_e8"]) + int(port["vault_locked_e8"]) - int(port["w0_e8"]),
                                int(port["realized_net_e8"]),
                                f"Exact E8 conservation failed on {arm}|{view}|{fk}|{ck}",
                            )
                            self.assertEqual(int(port["max_abs_drift_e8"]), 0)

                # Strict friction monotonicity on V41_EOF_42H (CycleFlush exit fee varies across all 4 scenarios)
                v41_mtms = [
                    int(eval_res["arms"][arm]["views"][view]["frictions"][fk]["cuts"]["V41_EOF_42H"]["mtm_e8"])
                    for fk in lab2.FRICTION_ORDER
                ]
                self.assertTrue(v41_mtms[0] > v41_mtms[1] > v41_mtms[2] > v41_mtms[3], f"Non-strict friction monotonicity: {v41_mtms}")

        # Verify exact NET_50_50 sweep formula on V41_EOF_42H fixed_clip taker_5
        c0_v41 = eval_res["sim_cache"][("C0_V1_HYPER", "fixed_clip", "taker_5")]["V41_EOF_42H"]
        fl_rec = next(r for r in c0_v41["recs"] if r["uid"] == "V41_RED")
        self.assertEqual(fl_rec["kind"], "CycleFlushV1")
        net_post_at_flush = 500_000_000 + int(fl_rec["real_e8"])
        self.assertEqual(int(c0_v41["vault_locked_e8"]), net_post_at_flush // 2)

    def test_09_epistemic_budget_and_constants(self) -> None:
        """Epistemic budget K_LAB_F3=6, M_CUM_PREV=382, M_CUM_F3=388, T_CRIT_388, 4 segments, 6 candidates."""
        self.assertEqual(K_LAB_F3, 6)
        self.assertEqual(M_CUM_PREV, 382)
        self.assertEqual(M_CUM_F3, 388)
        self.assertEqual(M_CUM_PREV + K_LAB_F3, M_CUM_F3)
        self.assertLess(abs(T_CRIT_388 - lab2.t_crit_holm(388)), 1e-12)
        self.assertEqual(len(DISJOINT_4_SEGMENTS), 4)
        self.assertEqual(len(CANDIDATE_ORDER), 6)
        self.assertEqual(len(ARM_ORDER), 8)
        self.assertEqual(ARM_ORDER[:2], ("C0_V1_HYPER", "C1_F3_LIVE_A24"))
        self.assertEqual(ARM_ORDER[2:], CANDIDATE_ORDER)
        self.assertEqual(len(CUT_ORDER), 4)

    def test_10_gates_g1_g5_promote_and_winner_selection(self) -> None:
        """Passing G1..G5 produces PROMOTE_TO_F3_V421 (<winner>) with deterministic tie-breaking."""
        ev = _build_synthetic_eval_for_gates(["F3_VC80", "F3_VC90"])
        res = run_stats_and_verdict(ev, boot_seed=lab2.BOOT_SEED, boot_reps=50)
        self.assertEqual(res["winner"], "F3_VC90")
        self.assertEqual(res["verdict"], "PROMOTE_TO_F3_V421 (F3_VC90)")
        self.assertEqual(res["passing_candidates"], ["F3_VC90", "F3_VC80"])
        self.assertTrue(res["gates"]["F3_VC90"]["all_pass"])
        self.assertTrue(res["gates"]["F3_VC80"]["all_pass"])

        # Deterministic tie-breaking: tie on FC d_mtm_vs_c1_e8 -> higher CP d_mtm_vs_c1_e8 wins
        ev_tie1 = copy.deepcopy(ev)
        ev_tie1["arms"]["F3_VC80"]["views"]["fixed_clip"]["frictions"]["taker_5"]["cuts"][COMBINED_KEY]["d_mtm_vs_c1_e8"] = 500_000_000
        ev_tie1["arms"]["F3_VC90"]["views"]["fixed_clip"]["frictions"]["taker_5"]["cuts"][COMBINED_KEY]["d_mtm_vs_c1_e8"] = 500_000_000
        ev_tie1["arms"]["F3_VC80"]["views"]["compounded"]["frictions"]["taker_5"]["cuts"][COMBINED_KEY]["d_mtm_vs_c1_e8"] = 700_000_000
        ev_tie1["arms"]["F3_VC90"]["views"]["compounded"]["frictions"]["taker_5"]["cuts"][COMBINED_KEY]["d_mtm_vs_c1_e8"] = 550_000_000
        res_tie1 = run_stats_and_verdict(ev_tie1, boot_seed=lab2.BOOT_SEED, boot_reps=50)
        self.assertEqual(res_tie1["winner"], "F3_VC80")
        self.assertEqual(res_tie1["verdict"], "PROMOTE_TO_F3_V421 (F3_VC80)")

        # Tie on FC and CP -> lower max_dd_pct wins
        ev_tie2 = copy.deepcopy(ev_tie1)
        ev_tie2["arms"]["F3_VC80"]["views"]["compounded"]["frictions"]["taker_5"]["cuts"][COMBINED_KEY]["d_mtm_vs_c1_e8"] = 700_000_000
        ev_tie2["arms"]["F3_VC90"]["views"]["compounded"]["frictions"]["taker_5"]["cuts"][COMBINED_KEY]["d_mtm_vs_c1_e8"] = 700_000_000
        ev_tie2["arms"]["F3_VC80"]["views"]["fixed_clip"]["frictions"]["taker_5"]["cuts"][COMBINED_KEY]["max_dd_pct"] = 2.0
        ev_tie2["arms"]["F3_VC90"]["views"]["fixed_clip"]["frictions"]["taker_5"]["cuts"][COMBINED_KEY]["max_dd_pct"] = 0.8
        res_tie2 = run_stats_and_verdict(ev_tie2, boot_seed=lab2.BOOT_SEED, boot_reps=50)
        self.assertEqual(res_tie2["winner"], "F3_VC90")
        self.assertEqual(res_tie2["verdict"], "PROMOTE_TO_F3_V421 (F3_VC90)")

    def test_11_gates_g1_g5_individual_failures_keep(self) -> None:
        """Failing any single sub-condition of G1..G5 fails that gate and yields KEEP_A24_72_40."""
        base_ev = _build_synthetic_eval_for_gates(["F3_VC80"])
        base_loso = {_LOSO_EX_SYM0_KEY: {"d_mtm_usd": -5.00}}
        self.assertTrue(evaluate_gates_g1_g5("F3_VC80", base_ev, base_loso)["all_pass"])

        # G1 individual sub-failures
        for view, key in (
            ("fixed_clip", "d_mtm_vs_c0_e8"),
            ("compounded", "d_mtm_vs_c0_e8"),
            ("fixed_clip", "d_mtm_vs_c1_e8"),
            ("compounded", "d_mtm_vs_c1_e8"),
        ):
            ev_g1 = copy.deepcopy(base_ev)
            ev_g1["arms"]["F3_VC80"]["views"][view]["frictions"]["taker_5"]["cuts"][COMBINED_KEY][key] = 0
            g = evaluate_gates_g1_g5("F3_VC80", ev_g1, base_loso)
            self.assertFalse(g["G1"])
            self.assertTrue(g["G2"] and g["G3"] and g["G4"] and g["G5"])
            self.assertFalse(g["all_pass"])
            self.assertEqual(run_stats_and_verdict(ev_g1, boot_reps=20)["verdict"], "KEEP_A24_72_40")

        # G2 failures: blind < 0, and v42_liqs >= c1_v42_liqs
        ev_g2_bl = copy.deepcopy(base_ev)
        ev_g2_bl["arms"]["F3_VC80"]["views"]["fixed_clip"]["frictions"]["taker_5"]["cuts"][BLIND_KEY]["d_mtm_vs_c1_e8"] = -1
        g_bl = evaluate_gates_g1_g5("F3_VC80", ev_g2_bl, base_loso)
        self.assertFalse(g_bl["G2"])
        self.assertFalse(g_bl["all_pass"])
        self.assertEqual(run_stats_and_verdict(ev_g2_bl, boot_reps=20)["verdict"], "KEEP_A24_72_40")

        ev_g2_lq = copy.deepcopy(base_ev)
        ev_g2_lq["arms"]["F3_VC80"]["views"]["fixed_clip"]["frictions"]["taker_5"]["cuts"]["V42_4H"]["liqs"] = 5
        g_lq = evaluate_gates_g1_g5("F3_VC80", ev_g2_lq, base_loso)
        self.assertFalse(g_lq["G2"])
        self.assertTrue(g_lq["G1"] and g_lq["G3"] and g_lq["G4"] and g_lq["G5"])
        self.assertEqual(run_stats_and_verdict(ev_g2_lq, boot_reps=20)["verdict"], "KEEP_A24_72_40")

        # G3 failures: tp_sac_c0 > 6.0, or tp_sac_c1 > 4.0 (while exact 6.0 / 4.0 pass)
        ev_g3_edge = copy.deepcopy(base_ev)
        c_comb = ev_g3_edge["arms"]["F3_VC80"]["views"]["fixed_clip"]["frictions"]["taker_5"]["cuts"][COMBINED_KEY]
        c_comb["tp_sac_pct_vs_c0"], c_comb["tp_sac_pct_vs_c1"] = 6.0, 4.0
        self.assertTrue(evaluate_gates_g1_g5("F3_VC80", ev_g3_edge, base_loso)["G3"])

        for key, bad_pct in (("tp_sac_pct_vs_c0", 6.01), ("tp_sac_pct_vs_c1", 4.01)):
            ev_g3 = copy.deepcopy(base_ev)
            ev_g3["arms"]["F3_VC80"]["views"]["fixed_clip"]["frictions"]["taker_5"]["cuts"][COMBINED_KEY][key] = bad_pct
            g3 = evaluate_gates_g1_g5("F3_VC80", ev_g3, base_loso)
            self.assertFalse(g3["G3"])
            self.assertTrue(g3["G1"] and g3["G2"] and g3["G4"] and g3["G5"])
            self.assertEqual(run_stats_and_verdict(ev_g3, boot_reps=20)["verdict"], "KEEP_A24_72_40")

        # G4 failures: ex_sym0 < -5.0, < 3/4 segments, or blind <= 0
        g4_ex = evaluate_gates_g1_g5("F3_VC80", base_ev, {_LOSO_EX_SYM0_KEY: {"d_mtm_usd": -5.01}})
        self.assertFalse(g4_ex["G4"])
        self.assertTrue(g4_ex["G1"] and g4_ex["G2"] and g4_ex["G3"] and g4_ex["G5"])

        ev_g4_ex = copy.deepcopy(base_ev)
        ev_g4_ex["combined_recs"][("F3_VC80", "fixed_clip", "taker_5")] = [
            lab2._qa_make_rec(
                "NEG_SYM_B", "SYM_B", "Long", 10_000_000_000, 100_000_000,
                _BASE_TS_NS + lab2.NS_PER_HOUR, _BASE_TS_NS + 2 * lab2.NS_PER_HOUR,
                "TakeProfitSv", real_e8=-1_500_000_000, cut_key="V42_4H",
            )
        ]
        self.assertEqual(run_stats_and_verdict(ev_g4_ex, boot_reps=20)["verdict"], "KEEP_A24_72_40")

        ev_g4_seg = copy.deepcopy(base_ev)
        ev_g4_seg["arms"]["F3_VC80"]["views"]["fixed_clip"]["frictions"]["taker_5"]["cuts"]["V40_38H"]["d_mtm_vs_c1_e8"] = 0
        g4_seg = evaluate_gates_g1_g5("F3_VC80", ev_g4_seg, base_loso)
        self.assertFalse(g4_seg["G4"])
        self.assertEqual(g4_seg["seg_wins_vs_c1"], 2)
        self.assertTrue(g4_seg["G1"] and g4_seg["G2"] and g4_seg["G3"] and g4_seg["G5"])
        self.assertEqual(run_stats_and_verdict(ev_g4_seg, boot_reps=20)["verdict"], "KEEP_A24_72_40")

        ev_g4_bl0 = copy.deepcopy(base_ev)
        ev_g4_bl0["arms"]["F3_VC80"]["views"]["fixed_clip"]["frictions"]["taker_5"]["cuts"][BLIND_KEY]["d_mtm_vs_c1_e8"] = 0
        g4_bl0 = evaluate_gates_g1_g5("F3_VC80", ev_g4_bl0, base_loso)
        self.assertFalse(g4_bl0["G4"])
        self.assertTrue(g4_bl0["G1"] and g4_bl0["G2"] and g4_bl0["G3"] and g4_bl0["G5"])
        self.assertEqual(run_stats_and_verdict(ev_g4_bl0, boot_reps=20)["verdict"], "KEEP_A24_72_40")

        # G5 failures: drift_zero_all=False, or lookahead_violations_total > 0
        for inv_patch in ({"drift_zero_all": False}, {"lookahead_violations_total": 1}):
            ev_g5 = copy.deepcopy(base_ev)
            ev_g5["invariants"].update(inv_patch)
            g5 = evaluate_gates_g1_g5("F3_VC80", ev_g5, base_loso)
            self.assertFalse(g5["G5"])
            self.assertTrue(g5["G1"] and g5["G2"] and g5["G3"] and g5["G4"])
            self.assertEqual(run_stats_and_verdict(ev_g5, boot_reps=20)["verdict"], "KEEP_A24_72_40")

    def test_12_bounded_slot_offset_never_alters_gates(self) -> None:
        """[BOUNDED_SLOT_OFFSET] positive offset has binding_for_gates==False and never flips G1/G2/G4 failures."""
        cand_comb = {
            "d_mtm_vs_c1_usd": -2.0,
            "d_mtm_vs_c0_usd": -1.5,
            "slot_h_freed_vs_c1": 10.0,
            "slot_h_freed_vs_c0": 12.0,
        }
        c0_sim = {"mtm_usd": 120.0, "slot_ns": 100 * lab2.NS_PER_HOUR}
        c1_sim = {"mtm_usd": 100.0, "slot_ns": 100 * lab2.NS_PER_HOUR}
        models = _build_veto_impact_models(cand_comb, c0_sim, c1_sim, p_slot_pressure=0.5)

        self.assertTrue(models["direct"]["binding_for_gates"])
        self.assertEqual(models["direct"]["tag"], "[DIRECT_COUNTERFACTUAL]")
        self.assertFalse(models["bounded_slot_offset"]["binding_for_gates"])
        self.assertEqual(models["bounded_slot_offset"]["tag"], "[BOUNDED_SLOT_OFFSET]")
        self.assertGreater(models["bounded_slot_offset"]["offset_vs_c1_usd"], 0.0)
        self.assertGreater(models["bounded_slot_offset"]["d_mtm_vs_c1_usd"], 0.0)
        self.assertLess(models["direct"]["d_mtm_vs_c1_usd"], 0.0)

        # Attach positive bounded_slot_offset to candidates failing G1, G2, or G4 -> gates still fail & verdict stays KEEP
        for fail_mode in ("G1", "G2", "G4"):
            ev = _build_synthetic_eval_for_gates(["F3_VC80"])
            fc_cuts = ev["arms"]["F3_VC80"]["views"]["fixed_clip"]["frictions"]["taker_5"]["cuts"]
            if fail_mode == "G1":
                fc_cuts[COMBINED_KEY]["d_mtm_vs_c1_e8"] = -200_000_000
                fc_cuts[COMBINED_KEY]["d_mtm_vs_c1_usd"] = -2.0
            elif fail_mode == "G2":
                fc_cuts[BLIND_KEY]["d_mtm_vs_c1_e8"] = -100_000_000
            elif fail_mode == "G4":
                fc_cuts["V40_38H"]["d_mtm_vs_c1_e8"] = -50_000_000
            ev["arms"]["F3_VC80"]["views"]["fixed_clip"]["veto_impact_models"] = models
            ev["arms"]["F3_VC80"]["views"]["fixed_clip"]["frictions"]["taker_5"]["veto_impact_models"] = models

            verdict_res = run_stats_and_verdict(ev, boot_reps=20)
            self.assertFalse(verdict_res["gates"]["F3_VC80"][fail_mode])
            self.assertFalse(verdict_res["gates"]["F3_VC80"]["all_pass"])
            self.assertEqual(verdict_res["verdict"], "KEEP_A24_72_40")

    def test_13_slice_v41_conservation_and_4cut_overlap_skip(self) -> None:
        """slice_v41_and_build_blind_8h conserves pre + v41_blind == full and BLIND_NEW_8H == v41_blind + v42; combine_4cuts_disjoint skips V3_ONLY overlap."""
        t0 = _BASE_TS_NS
        grid = [t0 + h * lab2.NS_PER_HOUR for h in range(5)]
        cut_ns = t0 + 2 * lab2.NS_PER_HOUR
        v41_recs = [
            lab2._qa_make_rec("PRE_TP", "SYM_A", "Long", 10_000_000_000, 100_000_000, t0 + 10 * lab2.NS_PER_MIN, t0 + 60 * lab2.NS_PER_MIN, "TakeProfitSv", real_e8=150_000_000, cut_key="V41_EOF_42H"),
            lab2._qa_make_rec("CROSS_LIQ", "SYM_B", "Long", 10_000_000_000, 100_000_000, t0 + 30 * lab2.NS_PER_MIN, t0 + 3 * lab2.NS_PER_HOUR, "IsolatedLiquidation", real_e8=-300_000_000, cut_key="V41_EOF_42H"),
            lab2._qa_make_rec("BLIND_LIQ", "SYM_B", "Long", 10_000_000_000, 100_000_000, t0 + 150 * lab2.NS_PER_MIN, t0 + 4 * lab2.NS_PER_HOUR, "IsolatedLiquidation", real_e8=-200_000_000, cut_key="V41_EOF_42H"),
            lab2._qa_make_rec("BLIND_TP", "SYM_A", "Long", 10_000_000_000, 100_000_000, t0 + 180 * lab2.NS_PER_MIN, t0 + 4 * lab2.NS_PER_HOUR, "TakeProfitSv", real_e8=400_000_000, cut_key="V41_EOF_42H"),
        ]
        v41_sim = {
            "agg_pnl_curve_usd": [0.0, 1.5, 4.25, 2.0, 6.75],
            "recs": v41_recs,
            "max_abs_drift_e8": 0,
            "vault_locked_e8": 123_456,
        }
        v42_recs = [
            lab2._qa_make_rec("V42_LIQ", "SYM_A", "Long", 10_000_000_000, 100_000_000, t0 + 5 * lab2.NS_PER_HOUR, t0 + 6 * lab2.NS_PER_HOUR, "IsolatedLiquidation", real_e8=-150_000_000, cut_key="V42_4H"),
        ]
        v42_sim = {"mtm_usd": 2.50, "recs": v42_recs, "max_abs_drift_e8": 0, "vault_locked_e8": 50_000}

        sliced = slice_v41_and_build_blind_8h(v41_sim, {"grid": grid}, v42_sim, cut_ns)
        pre_u = sliced[V41_PRE_KEY]["curve_mtm_usd"]
        v41_b_u = sliced[V41_BLIND_KEY]["curve_mtm_usd"]
        self.assertAlmostEqual(pre_u + v41_b_u, 6.75, places=12)
        self.assertAlmostEqual(sliced[BLIND_KEY]["curve_mtm_usd"], v41_b_u + 2.50, places=12)
        self.assertEqual(sliced[V41_PRE_KEY]["liqs"], 0)
        self.assertEqual(sliced[V41_BLIND_KEY]["liqs"], 2)
        self.assertEqual(sliced[V41_BLIND_KEY]["liqs_pre_entry"], 1)
        self.assertEqual(sliced[V41_BLIND_KEY]["liqs_new_entry"], 1)
        self.assertEqual(sliced[BLIND_KEY]["liqs"], 3)
        self.assertEqual(sliced[BLIND_KEY]["liqs_pre_entry"], 1)
        self.assertEqual(sliced[BLIND_KEY]["liqs_new_entry"], 2)

        # combine_4cuts_disjoint skips V3_ONLY curve points inside [v40_s, v40_e] and [v41_s, v41_e]
        bounds = {
            "v40_s": t0 + 2 * lab2.NS_PER_HOUR,
            "v40_e": t0 + 4 * lab2.NS_PER_HOUR,
            "v41_s": t0 + 6 * lab2.NS_PER_HOUR,
            "v41_e": t0 + 8 * lab2.NS_PER_HOUR,
        }
        v3_grid = [t0 + h * lab2.NS_PER_HOUR for h in range(10)]
        # Inject deep -90.0 drawdown INSIDE V40 overlap (h=3) and INSIDE V41 overlap (h=7)
        v3_curve = [0.0, 0.0, 0.0, -90.0, 0.0, 0.0, 0.0, -90.0, 0.0, 0.0]

        def _zero_sim(grid_len: int) -> dict[str, Any]:
            return {
                "recs": [], "w0_sum_e8": 10_000_000_000, "w0_sum_usd": 100.0,
                "real_e8": 0, "open_e8": 0, "mtm_e8": 0, "real_usd": 0.0, "open_usd": 0.0, "mtm_usd": 0.0,
                "vault_locked_e8": 0, "max_abs_drift_e8": 0, "max_dd_pct": 0.0, "worst_port_dd_pct": 0.0,
                "unit_prunes_count": 0, "cycle_flushes_count": 0, "hol_blocked_ns": 0, "payback_locked_ns": 0,
                "hol_blocked_hours": 0.0, "payback_locked_hours": 0.0, "sum_orig_eff_clip_e8": 0,
                "sum_scaled_eff_clip_e8": 0, "slot_ns": 0, "agg_pnl_curve_usd": [0.0] * grid_len,
            }

        sim_map = {
            "V3_ONLY": {**_zero_sim(len(v3_grid)), "agg_pnl_curve_usd": v3_curve},
            "V40_38H": _zero_sim(3),
            "V41_EOF_42H": _zero_sim(3),
            "V42_4H": _zero_sim(2),
        }
        ctx_map = {
            "V3_ONLY": {"grid": v3_grid},
            "V40_38H": {"grid": [bounds["v40_s"], bounds["v40_s"] + lab2.NS_PER_HOUR, bounds["v40_e"]]},
            "V41_EOF_42H": {"grid": [bounds["v41_s"], bounds["v41_s"] + lab2.NS_PER_HOUR, bounds["v41_e"]]},
            "V42_4H": {"grid": [t0 + 9 * lab2.NS_PER_HOUR, t0 + 10 * lab2.NS_PER_HOUR]},
        }
        comb_skip = combine_4cuts_disjoint(CUT_ORDER, sim_map, ctx_map, bounds)
        self.assertEqual(comb_skip["max_dd_usd"], 0.0, "Overlap spikes in V3_ONLY must be skipped")

        # Put a drawdown spike OUTSIDE overlap (h=5) -> must be counted
        sim_map["V3_ONLY"]["agg_pnl_curve_usd"] = [0.0, 0.0, 0.0, -90.0, 0.0, -25.0, 0.0, -90.0, 0.0, 0.0]
        comb_non_ov = combine_4cuts_disjoint(CUT_ORDER, sim_map, ctx_map, bounds)
        self.assertAlmostEqual(comb_non_ov["max_dd_usd"], 25.0, places=9)

    def test_14_autopsy_and_slot_veto_opportunity(self) -> None:
        """build_liquidation_autopsy classifies CALM_SWAN/HOT_ENTRY/POST_VOLCAP/COHORTE_A/B & CAUGHT/MISSED; analyze_v42_slot_veto_opportunity computes MFE/MAE & p_slot_pressure."""
        t0 = _BASE_TS_NS
        sym_a, sym_b = "SYM_A", "SYM_B"
        t_lab3_cut_ns = t0 + 2 * lab2.NS_PER_HOUR

        # Pulses for V41 and V42
        pl_v41, ts_v41 = _make_pulse_series([25.0] * 120, base_ts_ns=t0)
        pl_v42, ts_v42 = _make_pulse_series([30.0] * 120, base_ts_ns=t0 + 3 * lab2.NS_PER_HOUR)

        # C0 liquidations covering all autopsy classes:
        # 1) CALM_SWAN in V41 (pre-cut): sig60=20 <= 40, pre15 <= 25 <= 60, no breach -> MISSED by F3_VC80 & F3_POSTVC_40
        liq_calm = lab2._qa_make_rec(
            "L_CALM", sym_a, "Long", 10_000_000_000, 100_000_000,
            ts_v41[20], ts_v41[50], "IsolatedLiquidation", real_e8=-500_000_000, sig60_entry=20.0, cut_key="V41_EOF_42H",
        )
        # 2) HOT_ENTRY + COHORTE_A in V42 (hold_min=50 >= 45, sig60=85) -> CAUGHT by F3_VC80, MISSED by C1
        liq_hot_a = lab2._qa_make_rec(
            "L_HOT_A", sym_a, "Long", 10_000_000_000, 100_000_000,
            ts_v42[20], ts_v42[70], "IsolatedLiquidation", real_e8=-700_000_000, sig60_entry=85.0, cut_key="V42_4H",
        )
        # 3) POST_VOLCAP + COHORTE_B in V42 (hold_min=20 < 45, sig60=35, pre-5m breach) -> CAUGHT by F3_POSTVC_40, MISSED by F3_VC80
        b_ts = ts_v42[75]
        liq_pvc_b = lab2._qa_make_rec(
            "L_PVC_B", sym_b, "Short", 10_000_000_000, 100_000_000,
            ts_v42[80], ts_v42[100], "IsolatedLiquidation", real_e8=-600_000_000, sig60_entry=35.0, cut_key="V42_4H",
        )

        ds_fake = {
            "t_lab3_cut_ns": t_lab3_cut_ns,
            "cuts": {
                "V3_ONLY": {"base_main": [], "series": {}, "ts_keys": {}, "breach_ts_by_sym": {}},
                "V40_38H": {"base_main": [], "series": {}, "ts_keys": {}, "breach_ts_by_sym": {}},
                "V41_EOF_42H": {"base_main": [liq_calm], "series": {sym_a: pl_v41}, "ts_keys": {sym_a: ts_v41}, "breach_ts_by_sym": {}},
                "V42_4H": {
                    "base_main": [liq_hot_a, liq_pvc_b],
                    "series": {sym_a: pl_v42, sym_b: pl_v42},
                    "ts_keys": {sym_a: ts_v42, sym_b: ts_v42},
                    "breach_ts_by_sym": {sym_b: [b_ts]},
                },
            },
        }
        eval_fake = {
            "meta": {"primary_friction": "taker_5"},
            "sim_cache": {
                ("C0_V1_HYPER", "fixed_clip", "taker_5"): {
                    "V3_ONLY": {"recs": []}, "V40_38H": {"recs": []},
                    "V41_EOF_42H": {"recs": [liq_calm]}, "V42_4H": {"recs": [liq_hot_a, liq_pvc_b]},
                },
                ("C1_F3_LIVE_A24", "fixed_clip", "taker_5"): {
                    "V3_ONLY": {"recs": []}, "V40_38H": {"recs": []},
                    "V41_EOF_42H": {"recs": [liq_calm]}, "V42_4H": {"recs": [liq_hot_a, liq_pvc_b]},
                },
                ("F3_VC80", "fixed_clip", "taker_5"): {
                    "V3_ONLY": {"recs": []}, "V40_38H": {"recs": []},
                    "V41_EOF_42H": {"recs": [liq_calm]}, "V42_4H": {"recs": [liq_pvc_b]},
                },
                ("F3_POSTVC_40", "fixed_clip", "taker_5"): {
                    "V3_ONLY": {"recs": []}, "V40_38H": {"recs": []},
                    "V41_EOF_42H": {"recs": [liq_calm]}, "V42_4H": {"recs": [liq_hot_a]},
                },
            },
            "shield_telemetry": {
                "C1_F3_LIVE_A24": {"V3_ONLY": {"vetoed_by_uid": {}}, "V40_38H": {"vetoed_by_uid": {}}, "V41_EOF_42H": {"vetoed_by_uid": {}}, "V42_4H": {"vetoed_by_uid": {}}},
                "F3_VC80": {"V3_ONLY": {"vetoed_by_uid": {}}, "V40_38H": {"vetoed_by_uid": {}}, "V41_EOF_42H": {"vetoed_by_uid": {}}, "V42_4H": {"vetoed_by_uid": {"L_HOT_A": {"layer": "EXTRA", "a24_blocked": False, "extra_blocked": True, "obs_ts_ns": ts_v42[19]}}}},
                "F3_POSTVC_40": {"V3_ONLY": {"vetoed_by_uid": {}}, "V40_38H": {"vetoed_by_uid": {}}, "V41_EOF_42H": {"vetoed_by_uid": {}}, "V42_4H": {"vetoed_by_uid": {"L_PVC_B": {"layer": "EXTRA", "a24_blocked": False, "extra_blocked": True, "obs_ts_ns": ts_v42[79]}}}},
            },
        }
        autopsy = build_liquidation_autopsy(ds_fake, eval_fake)
        self.assertEqual(autopsy["total_c0_liqs"], 3)
        self.assertEqual(autopsy["c0_by_category"]["CALM_SWAN"]["count"], 1)
        self.assertEqual(autopsy["c0_by_category"]["HOT_ENTRY"]["count"], 1)
        self.assertEqual(autopsy["c0_by_category"]["POST_VOLCAP"]["count"], 1)
        self.assertEqual(autopsy["v42_cohorte_a_uids"], ["L_HOT_A"])
        self.assertEqual(autopsy["v42_cohorte_b_uids"], ["L_PVC_B"])

        cm_vc80 = autopsy["capture_matrix"]["F3_VC80"]
        self.assertEqual(cm_vc80["caught_total"], 1)
        self.assertEqual(cm_vc80["missed_total"], 2)
        self.assertEqual(cm_vc80["by_category"]["HOT_ENTRY"]["caught"], 1)
        self.assertEqual(cm_vc80["by_category"]["CALM_SWAN"]["missed"], 1)
        self.assertEqual(cm_vc80["v42_cohorte_a"]["caught"], 1)
        self.assertEqual(cm_vc80["v42_cohorte_b"]["missed"], 1)

        cm_pvc = autopsy["capture_matrix"]["F3_POSTVC_40"]
        self.assertEqual(cm_pvc["caught_total"], 1)
        self.assertEqual(cm_pvc["by_category"]["POST_VOLCAP"]["caught"], 1)
        self.assertEqual(cm_pvc["v42_cohorte_b"]["caught"], 1)

        # analyze_v42_slot_veto_opportunity
        epx_m = 10_000_000_000
        # Long bar 10m after t0 hits +20 bps (MFE >= 14, no MAE <= -100)
        # Short bar 10m after t0 hits +200 bps (adverse -200 bps <= -100 MAE) and -15 bps (favorable +15 bps >= 14 MFE)
        mkt_idx = _MockMarketIndex(
            {
                sym_a: [_MockBar(t0, epx_m), _MockBar(t0 + 10 * lab2.NS_PER_MIN, epx_m, high_mid_e8=10_020_000_000, low_mid_e8=9_990_000_000)],
                sym_b: [_MockBar(t0, epx_m), _MockBar(t0 + 10 * lab2.NS_PER_MIN, epx_m, high_mid_e8=10_200_000_000, low_mid_e8=9_985_000_000)],
            }
        )
        v42_vault = {
            "seal_ts": t0 + 45 * lab2.NS_PER_MIN,
            "market_index": mkt_idx,
            "slot_veto_events": [
                {"event_type": "slot_veto_signal", "arm": "M1FortressV3", "tier": "Tier100", "symbol": sym_a, "side": "Long", "ts_ns": t0, "sigma_60s_bps": 80.0, "veto_kind": "SLOT_CAP"},
                {"event_type": "slot_veto_signal", "arm": "M4FortressV3", "tier": "Tier200", "symbol": sym_b, "side": "Short", "ts_ns": t0, "sigma_60s_bps": 130.0, "veto_kind": "VOLCAP"},
            ],
            "arms_trades": {
                "M1_FortressV3": [{"exit_reason": "TakeProfitSv"}, {"exit_reason": "EndOfStreamMtm"}],
                "M4_FortressV3": [{"exit_reason": "TakeProfitSv"}],
            },
            "open_positions": [{"arm": "M1FortressV3"}],
        }
        opp = analyze_v42_slot_veto_opportunity(v42_vault)
        self.assertEqual(opp["epistemic_tag"], "[BOUNDED_OHLC_1M_PROXY]")
        self.assertEqual(opp["n_vetoes"], 2)
        self.assertEqual(opp["n_entries_v42"], 3)  # 1 closed M1 + 1 open M1 + 1 closed M4
        self.assertAlmostEqual(opp["p_slot_pressure"], 2.0 / 5.0, places=12)
        self.assertEqual(opp["by_sigma_60s_bin"]["72-90"], 1)
        self.assertEqual(opp["by_sigma_60s_bin"][">120"], 1)
        f30 = opp["forward_30m_proxy"]
        self.assertEqual(f30["n_evaluated"], 2)
        self.assertEqual(f30["mfe_ge_14_count"], 2)
        self.assertEqual(f30["mae_le_neg100_count"], 1)
        self.assertEqual(f30["mfe_only_no_mae_count"], 1)

    def test_15_ast_hygiene_and_encoding(self) -> None:
        """0 forbidden net imports, 0 symbol literals in target modules, UTF-8 no-BOM, LF-only, and line budgets."""
        pkg_dir = _RESEARCH_DIR / "lab_f3_deadzone"
        runner_path = _RESEARCH_DIR / "lab_v421_f3_deadzone_104h.py"
        all_files = sorted(pkg_dir.glob("*.py")) + [runner_path, pathlib.Path(__file__).resolve()]
        strict_no_sym = {"dataset_104h.py", "shields_f3.py", "eval_engine.py", "liq_autopsy.py", pathlib.Path(__file__).name}
        max_lines_320 = {"shields_f3.py", "stats_gates.py", "liq_autopsy.py"}

        for fpath in all_files:
            raw = fpath.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"BOM found in {fpath.name}")
            self.assertNotIn(b"\r", raw, f"CR/CRLF found in {fpath.name}")
            src = raw.decode("utf-8")
            n_lines = len(src.splitlines())
            if fpath.name != pathlib.Path(__file__).name:
                limit = 320 if fpath.name in max_lines_320 else 350
                self.assertLessEqual(n_lines, limit, f"{fpath.name} exceeds {limit} lines: {n_lines}")

            tree = ast.parse(src, filename=str(fpath))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertNotIn(alias.name.split(".")[0], lab2.FORBIDDEN_NET_MODULES, f"Forbidden import in {fpath.name}")
                elif isinstance(node, ast.ImportFrom) and node.module:
                    self.assertNotIn(node.module.split(".")[0], lab2.FORBIDDEN_NET_MODULES, f"Forbidden import in {fpath.name}")
                elif fpath.name in strict_no_sym and isinstance(node, ast.Constant) and isinstance(node.value, str):
                    hit = lab2._ast_check_symbol_literal(node.value)
                    self.assertIsNone(hit, f"Symbol literal {hit!r} in {fpath.name}:{getattr(node, 'lineno', 0)}")


if __name__ == "__main__":
    unittest.main()
