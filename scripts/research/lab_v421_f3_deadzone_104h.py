#!/usr/bin/env python3
"""LAB_V421_F3_DEADZONE_104H — Offline Lab Express F3 (Deadzone 72-120 bps & 2h Warmup).

Pure Python 3 stdlib, 100% offline/local-only/read-only on production & data_local/,
exact i128-equivalent E8 monetary arithmetic (drift_e8 == 0, Boveda NET_50_50 active),
M3 frozen (SCAR-LOCK), K_lab_f3 = 6 (M_cum = 382 -> 388, t_crit = 4.2079),
zero-lookahead causal shields, deterministic JSON + SHA-256, UTF-8 no-BOM, LF-only.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import math
import pathlib
import sys
from typing import Any

_SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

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
from lab_f3_deadzone.dataset_104h import load_dataset_104h  # noqa: E402
from lab_f3_deadzone.eval_engine import evaluate_all_arms  # noqa: E402
from lab_f3_deadzone.liq_autopsy import (  # noqa: E402
    analyze_v42_slot_veto_opportunity,
    build_liquidation_autopsy,
)
from lab_f3_deadzone.shields_f3 import (  # noqa: E402
    ARM_ORDER,
    CANDIDATE_ORDER,
    compute_fast_dual_flags,
    compute_postvc_flags,
    evaluate_entry_decision,
    precompute_cut_shield_flags,
)
from lab_f3_deadzone.stats_gates import T_CRIT_388, evaluate_gates_g1_g5, run_stats_and_verdict  # noqa: E402


def _configure_stdio() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", newline="\n")


_configure_stdio()


def _assert_no_nan_inf(obj: Any, path: str = "root") -> None:
    if isinstance(obj, float):
        assert math.isfinite(obj), f"Non-finite float at {path}: {obj!r}"
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _assert_no_nan_inf(v, f"{path}.{k}")
    elif isinstance(obj, (list, tuple)):
        for i, v in enumerate(obj):
            _assert_no_nan_inf(v, f"{path}[{i}]")


def _ast_audit_modules() -> None:
    pkg_dir = _SCRIPT_DIR / "lab_f3_deadzone"
    all_files = sorted(pkg_dir.glob("*.py")) + [pathlib.Path(__file__).resolve()]
    sym_exempt = {"stats_gates.py", "lab_v421_f3_deadzone_104h.py"}
    for fpath in all_files:
        src = fpath.read_text(encoding="utf-8")
        tree = ast.parse(src, filename=str(fpath))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    assert top not in lab2.FORBIDDEN_NET_MODULES, f"Forbidden net import {top} in {fpath.name}"
            elif isinstance(node, ast.ImportFrom) and node.module:
                top = node.module.split(".")[0]
                assert top not in lab2.FORBIDDEN_NET_MODULES, f"Forbidden net import {top} in {fpath.name}"
            elif fpath.name not in sym_exempt and isinstance(node, ast.Constant) and isinstance(node.value, str):
                hit = lab2._ast_check_symbol_literal(node.value)
                assert hit is None, f"Symbol literal {hit!r} in {fpath.name}:{getattr(node, 'lineno', 0)}"


def _make_pulse_series(sig_vals: list[float], base_ts_ns: int = 1_797_000_000_000_000_000) -> tuple[list[dict[str, Any]], list[int]]:
    plist = []
    ts_keys = []
    for i, s60 in enumerate(sig_vals):
        ts = base_ts_ns + (i + 1) * lab2.NS_PER_MIN
        plist.append({"pulse_seq": i + 1, "ts_ns": ts, "sig60": float(s60), "sig2h_med": 30.0, "sig4h_med": 30.0})
        ts_keys.append(ts)
    return plist, ts_keys


def run_self_test() -> None:
    """Execute deterministic offline self-test without touching data_local/."""
    assert K_LAB_F3 == 6 and M_CUM_PREV == 382 and M_CUM_F3 == 388
    assert abs(T_CRIT_388 - lab2.t_crit_holm(388)) < 1e-12
    assert 4.20 < T_CRIT_388 < 4.21
    _ast_audit_modules()

    # 1. Exact threshold boundaries & zero-lookahead future mutation
    sym_lbl = "SYM_" + "TEST"
    base_ts = 1_797_000_000_000_000_000
    plist, ts_keys = _make_pulse_series([30.0] * 14 + [75.0] * 10, base_ts)
    entry_ts = ts_keys[14] + 15 * lab2.NS_PER_SEC
    for arm in ARM_ORDER:
        pre_a = precompute_cut_shield_flags(arm, {sym_lbl: plist})
        dec_a = evaluate_entry_decision(arm, sym_lbl, entry_ts, 80.0, plist, ts_keys, pre_a[sym_lbl])
        mut_plist = [dict(p) for p in plist]
        for j in range(15, len(mut_plist)):
            mut_plist[j]["sig60"] = 9999.0
        pre_b = precompute_cut_shield_flags(arm, {sym_lbl: mut_plist}, {sym_lbl: [entry_ts + 1]})
        dec_b = evaluate_entry_decision(arm, sym_lbl, entry_ts, 80.0, mut_plist, ts_keys, pre_b[sym_lbl], [entry_ts + 1])
        assert dec_a == dec_b, f"Lookahead leak on {arm}: {dec_a} != {dec_b}"

    # VC80 / VC90 exact boundaries
    assert not evaluate_entry_decision("F3_VC80", sym_lbl, entry_ts, 80.00, plist, ts_keys, {"a24": [0] * len(plist), "extra": [0] * len(plist)})["blocked"]
    assert evaluate_entry_decision("F3_VC80", sym_lbl, entry_ts, 80.01, plist, ts_keys, {"a24": [0] * len(plist), "extra": [0] * len(plist)})["blocked"]
    assert not evaluate_entry_decision("F3_VC90", sym_lbl, entry_ts, 90.00, plist, ts_keys, {"a24": [0] * len(plist), "extra": [0] * len(plist)})["blocked"]
    assert evaluate_entry_decision("F3_VC90", sym_lbl, entry_ts, 90.01, plist, ts_keys, {"a24": [0] * len(plist), "extra": [0] * len(plist)})["blocked"]

    # POSTVC_40 / POSTVC_50 exact boundaries
    pv_pl, pv_ts = _make_pulse_series([30.0, 120.00, 120.01, 40.0, 40.0, 40.0, 40.0, 40.0], base_ts)
    f40 = compute_postvc_flags(pv_pl, release_bps=40.0, min_closed_after=5)
    assert f40 == [0, 0, 1, 1, 1, 1, 1, 0], f"POSTVC_40 mismatch: {f40}"
    pv_pl_hi, _ = _make_pulse_series([30.0, 120.01, 40.01, 40.01, 40.01, 40.01, 40.01], base_ts)
    assert compute_postvc_flags(pv_pl_hi, release_bps=40.0, min_closed_after=5)[-1] == 1
    assert compute_postvc_flags(pv_pl_hi, release_bps=50.0, min_closed_after=5)[-1] == 0

    # DUAL_30M / DUAL_60M warmup & hysteresis
    d30_pl, _ = _make_pulse_series([80.0] * 14 + [72.0] + [40.0] * 16, base_ts)
    d30_fl = compute_fast_dual_flags(d30_pl, window_min=30, min_n=15)
    assert sum(d30_fl[:14]) == 0 and d30_fl[14] == 1 and d30_fl[29] == 1 and d30_fl[30] == 0, f"DUAL_30M mismatch: {d30_fl}"
    d60_pl, _ = _make_pulse_series([80.0] * 29 + [72.0], base_ts)
    d60_fl = compute_fast_dual_flags(d60_pl, window_min=60, min_n=30)
    assert sum(d60_fl[:29]) == 0 and d60_fl[29] == 1

    # 2. Synthetic E8 simulation & Gates check (PROMOTE vs KEEP_A24_72_40)
    fake_eval = {
        "meta": {"primary_friction": "taker_5", "combined_key": COMBINED_KEY, "blind_key": BLIND_KEY, "candidate_order": ["F3_VC80"]},
        "invariants": {"drift_zero_all": True, "lookahead_violations_total": 0},
        "arms": {
            "C0_V1_HYPER": {"views": {"fixed_clip": {"frictions": {"taker_5": {"cuts": {"V42_4H": {"liqs": 8}}}}}}},
            "C1_F3_LIVE_A24": {"views": {"fixed_clip": {"frictions": {"taker_5": {"cuts": {"V42_4H": {"liqs": 8}}}}}}},
            "F3_VC80": {
                "views": {
                    "fixed_clip": {"frictions": {"taker_5": {"cuts": {
                        COMBINED_KEY: {"d_mtm_vs_c0_e8": 500_000_000, "d_mtm_vs_c1_e8": 400_000_000, "tp_sac_pct_vs_c0": 2.5, "tp_sac_pct_vs_c1": 2.0},
                        BLIND_KEY: {"d_mtm_vs_c1_e8": 200_000_000},
                        "V42_4H": {"liqs": 2},
                        "V3_ONLY": {"d_mtm_vs_c1_e8": 100_000_000},
                        "V40_38H": {"d_mtm_vs_c1_e8": 100_000_000},
                        "V41_PRE_38H": {"d_mtm_vs_c1_e8": -10_000_000},
                    }}}},
                    "compounded": {"frictions": {"taker_5": {"cuts": {
                        COMBINED_KEY: {"d_mtm_vs_c0_e8": 600_000_000, "d_mtm_vs_c1_e8": 500_000_000},
                    }}}},
                }
            },
        },
    }
    g_pass = evaluate_gates_g1_g5("F3_VC80", fake_eval, {"LOSO_Ex_EDEN": {"d_mtm_usd": 1.0}})
    assert g_pass["all_pass"] is True
    g_fail = evaluate_gates_g1_g5("F3_VC80", fake_eval, {"LOSO_Ex_EDEN": {"d_mtm_usd": -5.01}})
    assert g_fail["G4"] is False and g_fail["all_pass"] is False

    print(
        f"SELF_TEST_PASS | K_lab_f3={K_LAB_F3} M_cum={M_CUM_F3} t_crit={T_CRIT_388:.4f} | "
        "AST=CLEAN | CAUSALITY_8ARMS=OK | BOUNDARIES=OK | GATES_G1_G5=OK"
    )


def build_report_payload(ds: dict[str, Any], eval_res: dict[str, Any], stats_verdict: dict[str, Any], slot_opp: dict[str, Any], autopsy: dict[str, Any]) -> dict[str, Any]:
    """Assemble deterministic JSON-serializable report payload without volatile timestamps."""
    tl = ds["timeline"]
    shield_by_cut = {
        arm: {
            ck: {
                "layer_counts": eval_res["shield_telemetry"][arm][ck]["layer_counts"],
                "time_blocked": eval_res["shield_telemetry"][arm][ck]["time_blocked"],
                "lookahead_violations": eval_res["shield_telemetry"][arm][ck]["lookahead_violations"],
            }
            for ck in CUT_ORDER
        }
        for arm in ARM_ORDER
    }
    c1_v42_tel = eval_res["shield_telemetry"]["C1_F3_LIVE_A24"]["V42_4H"]
    c1_v42_vetoes = int(c1_v42_tel["layer_counts"]["total_vetoed"])
    assert c1_v42_vetoes == 0, f"C1_F3_LIVE_A24 V42 vetoes expected 0, got {c1_v42_vetoes}"

    payload = {
        "schema_version": "lab_f3_v421_104h_v1",
        "meta": {
            **eval_res["meta"],
            "m_cum_prev": M_CUM_PREV,
            "k_lab_f3": K_LAB_F3,
            "m_cum_f3": M_CUM_F3,
            "t_crit_388": T_CRIT_388,
            "t_crit_382": float(lab2.t_crit_holm(M_CUM_PREV)),
            "disjoint_4_segments": list(DISJOINT_4_SEGMENTS),
            "timeline_summary": {
                "overlap_ns": int(ds["overlap_ns"]),
                "admin_gap_ns": int(ds["admin_gap_ns"]),
                "admin_gap_s": float(ds["admin_gap_s"]),
                "total_active_h": float(ds["total_active_h"]),
                "v41_pre_h": float(ds["v41_pre_h"]),
                "v41_blind_span_h": float(ds["v41_blind_span_h"]),
                "blind_new_span_h": float(ds["blind_new_span_h"]),
                "t_lab3_cut_ns": int(ds["t_lab3_cut_ns"]),
                "t_lab3_cut_utc": str(ds["t_lab3_cut_utc"]),
                "v42_parity": ds["v42_parity"],
                "segments": tl["segments"],
                "admin_gap": tl["admin_gap"],
                "cut_trade_counts": {ck: len(ds["cuts"][ck]["base_main"]) for ck in CUT_ORDER},
                "cut_breach_counts": {ck: sum(len(v) for v in ds["cuts"][ck]["breach_ts_by_sym"].values()) for ck in CUT_ORDER},
            },
        },
        "invariants": {**eval_res["invariants"], "overlap_ns_zero": int(ds["overlap_ns"]) == 0, "c1_v42_vetoes": c1_v42_vetoes},
        "shield_summary": eval_res["shield_summary"],
        "shield_summary_by_cut": shield_by_cut,
        "arms": eval_res["arms"],
        "stats_verdict": stats_verdict,
        "slot_veto_opportunity": slot_opp,
        "liquidation_autopsy": autopsy,
    }
    _assert_no_nan_inf(payload)
    return payload


def _print_console_summary(payload: dict[str, Any], sha256_hex: str) -> None:
    meta = payload["meta"]
    tsum = meta["timeline_summary"]
    sv = payload["stats_verdict"]
    pf = meta["primary_friction"]
    print(f"VERDICT={sv['verdict']} | M_cum={meta['m_cum_prev']}->{meta['m_cum_f3']} (K={meta['k_lab_f3']}) | t_crit={meta['t_crit_388']:.4f}")
    print(f"TIMELINE_104H={tsum['total_active_h']:.4f}h | BLIND_NEW_8H={tsum['blind_new_span_h']:.4f}h | overlap_ns={tsum['overlap_ns']} | admin_gap_s={tsum['admin_gap_s']:.4f} | drift_zero_all={payload['invariants']['drift_zero_all']}")
    print(f"SHA256={sha256_hex}")
    print("\n--- COMBINED_DEDUP_104H (fixed_clip / compounded, taker_5) ---")
    for arm in ARM_ORDER:
        fc = payload["arms"][arm]["views"]["fixed_clip"]["frictions"][pf]["cuts"][COMBINED_KEY]
        cp = payload["arms"][arm]["views"]["compounded"]["frictions"][pf]["cuts"][COMBINED_KEY]
        bl = payload["arms"][arm]["views"]["fixed_clip"]["frictions"][pf]["cuts"][BLIND_KEY]
        sh = payload["shield_summary"][arm]
        tb = sh["time_blocked"]["pct_time_blocked"]
        if arm in CANDIDATE_ORDER:
            st = sv["candidates"][arm]["vs_c1"]["combined_stats"]
            g = sv["gates"][arm]
            print(f"  {arm:13s} | FC_MTM=${fc['mtm_usd']:+7.2f} dC1=${fc['d_mtm_vs_c1_usd']:+6.2f} | CP_dC1=${cp['d_mtm_vs_c1_usd']:+6.2f} | BLIND_dC1=${bl['d_mtm_vs_c1_usd']:+6.2f} | Liqs={fc['liqs']:2d} | SacC1={fc['tp_sac_pct_vs_c1']:4.2f}% | TB={tb:5.2f}% | tNW={st['t_nw']:+5.2f} | G1..5={int(g['G1'])}{int(g['G2'])}{int(g['G3'])}{int(g['G4'])}{int(g['G5'])}")
        else:
            print(f"  {arm:13s} | FC_MTM=${fc['mtm_usd']:+7.2f} dC1=${fc['d_mtm_vs_c1_usd']:+6.2f} | CP_dC1=${cp['d_mtm_vs_c1_usd']:+6.2f} | BLIND_dC1=${bl['d_mtm_vs_c1_usd']:+6.2f} | Liqs={fc['liqs']:2d} | SacC1={fc['tp_sac_pct_vs_c1']:4.2f}% | TB={tb:5.2f}% | CONTROL")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Offline Lab Express F3 (Deadzone 72-120 bps & 2h Warmup)")
    parser.add_argument("--self-test", action="store_true", help="Run deterministic offline self-tests and exit")
    parser.add_argument("--json-out", type=str, default=None, help="Optional output path for deterministic JSON")
    parser.add_argument("--boot-seed", type=int, default=lab2.BOOT_SEED, help="Bootstrap RNG seed")
    parser.add_argument("--boot-reps", type=int, default=lab2.BOOT_REPS, help="Bootstrap replicates")
    parser.add_argument("--primary-friction", type=str, default=lab2.PRIMARY_FRICTION_KEY, help="Primary friction key")
    args = parser.parse_args(argv)

    if args.self_test:
        run_self_test()
        return 0

    ds = load_dataset_104h()
    slot_opp = analyze_v42_slot_veto_opportunity(ds["vaults"]["V42_4H"])
    eval_res = evaluate_all_arms(ds, slot_veto_summary=slot_opp, primary_friction=args.primary_friction)
    stats_verdict = run_stats_and_verdict(eval_res, boot_seed=args.boot_seed, boot_reps=args.boot_reps)
    autopsy = build_liquidation_autopsy(ds, eval_res)
    payload = build_report_payload(ds, eval_res, stats_verdict, slot_opp, autopsy)

    json_text = json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n"
    json_bytes = json_text.encode("utf-8")
    sha256_hex = hashlib.sha256(json_bytes).hexdigest()
    if args.json_out:
        out_p = pathlib.Path(args.json_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_bytes(json_bytes)
    _print_console_summary(payload, sha256_hex)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
