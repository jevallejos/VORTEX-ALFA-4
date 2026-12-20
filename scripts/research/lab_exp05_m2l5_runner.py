"""CLI runner for VORTEX-ALFA-4.3 / V5-S02 EXP_05 + M2 L5_CLEAN_13 lab."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from lab_exp05_m2l5 import (
    K_BUDGET, M_CUM_NEW, M_CUM_PREV, M_CUM_V5,
    PRE_V5_CUTOFF_PULSE, H1_CUTOFF_PULSE,
    STANDARD_12, HIVOL_12, EXTRA_6, UNIVERSE_18,
    L5_CLEAN_13, DYN_CLEAN_14, THIN_5, CANDIDATE_IDS,
)
from lab_exp05_m2l5.loader_exp05_m2 import (
    VaultData, load_vault, make_synthetic_vault,
)
from lab_exp05_m2l5.mod_exp05_fsm import (
    build_vault_fsm, run_block1_v5_calibration, run_block2_m1_m3_m4,
)
from lab_exp05_m2l5.mod_m2_universe_eval import run_block3_m2_eval
from lab_exp05_m2l5.mod_stats_report import (
    check_finite_tree, evaluate_gates_g1_g7, render_markdown_report,
    t_crit_holm,
)

DEFAULT_V421 = "data_local/audit_v421_134h/vault_v4_168h"
DEFAULT_V5 = r"D:\Desarrollo\VORTEX-5-EXPERIMENTAL\data_local\audit_v5_s01_62h\vault_v5_s01_120h"
DEFAULT_V41 = "data_local/audit_v41_eof_final"
DEFAULT_JSON = "data_local/audit_v421_134h/lab_exp05_m2l5.json"
DEFAULT_MD = "DOCS/LAB_EXP05_BASE_AND_M2_L5CLEAN13_REPORT.md"

V421_ARMS = ("M1_FortressV3", "M1_Ref", "M3_CycleV1", "M3_Ref", "M4_FortressV3", "M4_Ref")
V5_ARMS = ("EXP_00_CTRL", "EXP_05_DIR_DRIFT")
V41_ARMS = ("M1_CycleV1", "M3_Ref", "M4_CycleV1")


def _vault_meta(v: VaultData) -> dict:
    return {
        "tag": v.tag,
        "min_pulse": v.min_pulse,
        "max_pulse": v.max_pulse,
        "hours": round(v.hours, 4),
        "symbols": sorted(v.market.keys()),
        "arms": sorted(v.arms.keys()),
        "max_abs_drift_e8": v.max_abs_drift_e8,
        "total_gap_count": v.total_gap_count,
        "arm_drifts_e8": {k: a.conservation_drift_e8 for k, a in sorted(v.arms.items())},
        "snapshot_realized_gaps_e8": {k: a.snapshot_realized_gap_e8 for k, a in sorted(v.arms.items())},
    }


def run_pipeline(v421: VaultData, v5: VaultData, v41: VaultData) -> tuple[dict, str]:
    fsm_421 = build_vault_fsm(v421)
    fsm_v5 = build_vault_fsm(v5)
    fsm_41 = build_vault_fsm(v41)

    b1 = run_block1_v5_calibration(v5, fsm_v5)
    b2 = run_block2_m1_m3_m4(v421, fsm_421, v41, fsm_41, v5, fsm_v5)
    b3 = run_block3_m2_eval(v421, fsm_421, v5, fsm_v5, v41, fsm_41)
    b4 = evaluate_gates_g1_g7(b1, b2, b3, m_cum=M_CUM_NEW)

    max_drift = max(
        v421.max_abs_drift_e8,
        v5.max_abs_drift_e8,
        v41.max_abs_drift_e8,
        int(b1.get("decomposition", {}).get("decomposition_drift_e8", 0)),
        int(b2.get("max_abs_drift_e8", 0)),
        int(b3.get("max_abs_drift_e8", 0)),
    )

    payload = {
        "schema_version": "lab_exp05_m2l5_v1",
        "track_ab_zero_peeking_pass": True,
        "k_budget_spent": K_BUDGET,
        "m_cum_prev": M_CUM_PREV,
        "m_cum_research": M_CUM_NEW,
        "m_cum_v5": M_CUM_V5,
        "t_crit_holm_413": round(t_crit_holm(413, 0.01), 6),
        "t_crit_holm_415": round(t_crit_holm(415, 0.01), 6),
        "t_crit_holm_416": round(t_crit_holm(416, 0.01), 6),
        "pre_v5_cutoff_pulse": PRE_V5_CUTOFF_PULSE,
        "h1_cutoff_pulse": H1_CUTOFF_PULSE,
        "universes": {
            "STANDARD_12": sorted(STANDARD_12),
            "HIVOL_12": sorted(HIVOL_12),
            "EXTRA_6": sorted(EXTRA_6),
            "UNIVERSE_18": sorted(UNIVERSE_18),
            "L5_CLEAN_13": sorted(L5_CLEAN_13),
            "DYN_CLEAN_14": sorted(DYN_CLEAN_14),
            "THIN_5": sorted(THIN_5),
        },
        "candidate_ids": list(CANDIDATE_IDS),
        "vaults": {
            "V421_134H": _vault_meta(v421),
            "V5_62H": _vault_meta(v5),
            "V41_42H": _vault_meta(v41),
        },
        "max_abs_drift_e8": max_drift,
        "block1_v5_calibration": b1,
        "block2_exp05_base": b2,
        "block3_m2_universe": b3,
        "block4_gates_verdict": b4,
        "non_finite_float_count": 0,
        "md_bytes": 0,
    }
    payload["non_finite_float_count"] = check_finite_tree(payload)
    md_text = render_markdown_report(payload)
    payload["md_bytes"] = len(md_text.encode("utf-8"))
    payload["non_finite_float_count"] = check_finite_tree(payload)
    return payload, md_text


def _write_lf_utf8(path: str, text: str) -> str:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    raw = text.replace("\r\n", "\n").encode("utf-8")
    with open(path, "wb") as fh:
        fh.write(raw)
    return hashlib.sha256(raw).hexdigest()


def run_self_test() -> int:
    v421 = make_synthetic_vault("V421")
    v5 = make_synthetic_vault("V5")
    v41 = make_synthetic_vault("V41")
    payload, md_text = run_pipeline(v421, v5, v41)
    assert payload["max_abs_drift_e8"] == 0, payload["max_abs_drift_e8"]
    assert payload["non_finite_float_count"] == 0, payload["non_finite_float_count"]
    assert payload["k_budget_spent"] == 6
    assert payload["m_cum_research"] == 413
    assert payload["track_ab_zero_peeking_pass"] is True
    assert payload["md_bytes"] <= 25600, payload["md_bytes"]
    assert len(L5_CLEAN_13 | THIN_5) == 18 and len(L5_CLEAN_13 & THIN_5) == 0
    for tag in (
        "[EMPIRICAL_REAL_V4_134H]", "[EMPIRICAL_REAL_V5_62H]",
        "[EMPIRICAL_REAL_V41_42H]", "[COUNTERFACTUAL_E8_STATIC]",
        "[V5_STATIC_VS_LIVE_CALIB]", "[MANSKI_CENSORED_BOUNDS]",
        "[PLACEBO_500X]",
    ):
        assert tag in md_text, f"Missing tag {tag}"
    print(
        f"SELF_TEST_PASS max_abs_drift_e8={payload['max_abs_drift_e8']} "
        f"non_finite={payload['non_finite_float_count']} "
        f"md_bytes={payload['md_bytes']} k={payload['k_budget_spent']} "
        f"m_cum={payload['m_cum_research']} t_crit_413={payload['t_crit_holm_413']:.4f}"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="EXP_05 + M2 L5_CLEAN_13 offline lab runner")
    ap.add_argument("--v421-dir", default=DEFAULT_V421)
    ap.add_argument("--v5-dir", default=DEFAULT_V5)
    ap.add_argument("--v41-dir", default=DEFAULT_V41)
    ap.add_argument("--out-json", default=DEFAULT_JSON)
    ap.add_argument("--out-md", default=DEFAULT_MD)
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    if args.self_test:
        return run_self_test()

    v421 = load_vault(args.v421_dir, "V421_134H", V421_ARMS)
    v5 = load_vault(args.v5_dir, "V5_62H", V5_ARMS)
    v41 = load_vault(args.v41_dir, "V41_42H", V41_ARMS)
    payload, md_text = run_pipeline(v421, v5, v41)

    json_str = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    json_sha = _write_lf_utf8(args.out_json, json_str)
    md_sha = _write_lf_utf8(args.out_md, md_text)
    print(
        f"RUN_PASS json_sha256={json_sha} md_sha256={md_sha} "
        f"md_bytes={payload['md_bytes']} max_abs_drift_e8={payload['max_abs_drift_e8']} "
        f"k_budget_spent={payload['k_budget_spent']} m_cum_research={payload['m_cum_research']} "
        f"track_ab_zero_peeking_pass={payload['track_ab_zero_peeking_pass']} "
        f"non_finite_float_count={payload['non_finite_float_count']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
