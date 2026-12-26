#!/usr/bin/env python3
"""Deterministic CLI runner for VORTEX-ALFA-4.4 Pruning & 63h Longitudinal Audit.

Reusable without code changes across 63h -> 168h -> 432h (2027-01-11 official cut).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
from typing import Any

sys.dont_write_bytecode = True

RESEARCH_DIR = Path(__file__).resolve().parent
REPO_ROOT = RESEARCH_DIR.parents[1]
if str(RESEARCH_DIR) not in sys.path:
    sys.path.insert(0, str(RESEARCH_DIR))

from lab_v44_master42h import DEFAULT_T0_ISO, M_CUM_REF, T_CRIT_V4  # noqa: E402
from lab_v44_master42h.loader_42h import load_vault_dataset, parse_iso_to_ns  # noqa: E402
from lab_v44_pruning_audit import (  # noqa: E402
    PRUNING_SEED,
    RUST_PRUNING_FORMULA_MAP,
    SCHEMA_VERSION,
)
from lab_v44_pruning_audit.mod_p1_antistub import run_mod_p1  # noqa: E402
from lab_v44_pruning_audit.mod_p2_prune_emergency import run_mod_p2  # noqa: E402
from lab_v44_pruning_audit.mod_p3_freeze_dirdrift_delta import run_mod_p3  # noqa: E402

MAX_REPORT_BYTES = 40 * 1024
OFFICIAL_CUT_HOURS = 432.0


def _rel_posix(path: Path) -> str:
    """Return deterministic relative POSIX path under REPO_ROOT, else basename."""
    resolved = path.resolve()
    try:
        return resolved.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return resolved.name


def sanitize_json(obj: Any, ctx: str = "root") -> Any:
    """Recursively validate zero NaN/Inf floats and normalize containers."""
    if obj is None or isinstance(obj, (bool, int, str)):
        return obj
    if isinstance(obj, float):
        if not math.isfinite(obj):
            raise ValueError(f"Non-finite float at {ctx}: {obj!r}")
        return obj
    if isinstance(obj, dict):
        return {str(k): sanitize_json(v, f"{ctx}.{k}") for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize_json(v, f"{ctx}[{i}]") for i, v in enumerate(obj)]
    raise TypeError(f"Unsupported JSON value type at {ctx}: {type(obj).__name__}")


def _load_optional_json(path: Path | None) -> dict[str, Any] | None:
    """Load optional JSON file if present, returning None cleanly when absent."""
    if path is None or not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else None


def _default_stage_label(uptime_h: float) -> str:
    if uptime_h < 168.0:
        return "STAGE1_EXPLORATORY_63H"
    if uptime_h < OFFICIAL_CUT_HOURS:
        return "STAGE1_EXPLORATORY_168H"
    return "STAGE2_BLIND_OOS_432H"


def _extract_master_digest(master: dict[str, Any] | None, path: Path | None) -> dict[str, Any]:
    """Extract compact deterministic summary from a frozen Master42h JSON."""
    if master is None:
        return {"loaded": False, "relpath": None}
    meta = master.get("meta") or {}
    mod_a = master.get("mod_a_health_rss_t0") or {}
    t17 = mod_a.get("telemetry_17") or {}
    mod_f = master.get("mod_f_synthesis_stats") or {}
    ev = mod_f.get("epistemic_verdict") or {}
    r1 = master.get("frozen_r1_summary") or {}
    r2 = master.get("frozen_r2_summary") or {}
    return {
        "loaded": True,
        "relpath": _rel_posix(path) if path is not None else None,
        "stage_label": master.get("stage_label"),
        "uptime_h": meta.get("uptime_h"),
        "pulse_seq": meta.get("pulse_seq"),
        "trades_count": meta.get("trades_count"),
        "total_open_positions": meta.get("total_open_positions"),
        "global_max_abs_drift_e8": meta.get("global_max_abs_drift_e8"),
        "truncated_tail_lines": meta.get("total_truncated_tail_lines"),
        "cert_passed": t17.get("passed_count"),
        "cert_total": t17.get("total_checks"),
        "max_abs_t_nw_lag6": ev.get("max_abs_t_nw_lag6"),
        "r1_verdict": (r1.get("verdict") or {}).get("code"),
        "r1_dedup_n": (r1.get("sample_counts") or {}).get("dedup_physical_exact"),
        "r2_cert_passed": r2.get("cert_passed"),
        "r2_max_t_ex_liq": (r2.get("epistemic_verdict") or {}).get("max_abs_t_nw_ex_liq"),
        "decision_matrix_status": {
            k: v.get("status")
            for k, v in sorted((mod_f.get("v44_decision_matrix") or {}).items())
            if isinstance(v, dict)
        },
    }


def run_pruning_audit_pipeline(
    vault_dir: Path,
    out_json: Path,
    out_md: Path | None = None,
    *,
    baseline_master_json: Path | None = None,
    current_master_json: Path | None = None,
    t0_iso: str = DEFAULT_T0_ISO,
    stage_label: str | None = None,
) -> tuple[dict[str, Any], str]:
    """Execute full deterministic pruning & longitudinal audit and return (payload, sha256)."""
    t0_ns = parse_iso_to_ns(t0_iso)
    dataset = load_vault_dataset(vault_dir)
    uptime_h = float(dataset["meta"]["uptime_h"])
    eff_stage = stage_label or _default_stage_label(uptime_h)

    base_master = _load_optional_json(baseline_master_json)
    cur_master = _load_optional_json(current_master_json)

    mod_p1 = run_mod_p1(dataset)
    mod_p2 = run_mod_p2(dataset)
    mod_p3 = run_mod_p3(dataset, vault_dir, base_master, cur_master, t0_ns=t0_ns)

    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "stage_label": eff_stage,
        "k_budget_spent": 0,
        "m_cum_live": M_CUM_REF,
        "t_crit_v4": T_CRIT_V4,
        "pruning_seed": PRUNING_SEED,
        "official_cut_date": "2027-01-11",
        "official_cut_hours": OFFICIAL_CUT_HOURS,
        "promotion_forbidden_lt_432h": bool(uptime_h < OFFICIAL_CUT_HOURS),
        "snapshot_relpath": _rel_posix(vault_dir),
        "t0_iso": t0_iso,
        "t0_ns": t0_ns,
        "rust_pruning_formula_map": list(RUST_PRUNING_FORMULA_MAP),
        "meta": dataset["meta"],
        "baseline_master_digest": _extract_master_digest(base_master, baseline_master_json),
        "current_master_digest": _extract_master_digest(cur_master, current_master_json),
        "mod_p1_antistub": mod_p1,
        "mod_p2_prune_emergency": mod_p2,
        "mod_p3_freeze_dirdrift_delta": mod_p3,
    }
    clean = sanitize_json(payload)
    serialized = json.dumps(clean, indent=2, sort_keys=True, allow_nan=False) + "\n"
    raw_bytes = serialized.encode("utf-8")
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_bytes(raw_bytes)
    sha256_hex = hashlib.sha256(raw_bytes).hexdigest()

    if out_md is not None:
        from lab_v44_pruning_audit.mod_p4_report_builder import build_pruning_report_md  # noqa: E402

        md_text = build_pruning_report_md(clean, sha256_hex=sha256_hex)
        md_bytes = md_text.replace("\r\n", "\n").encode("utf-8")
        if len(md_bytes) > MAX_REPORT_BYTES:
            raise ValueError(f"Report exceeds 40 KiB cap: {len(md_bytes)} > {MAX_REPORT_BYTES} B")
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_bytes(md_bytes)

    return clean, sha256_hex


def main(argv: list[str] | None = None) -> int:
    """Parse CLI args, run pruning & 63h delta pipeline, and print deterministic summary."""
    ap = argparse.ArgumentParser(description="VORTEX-ALFA-4.4 Pruning & Longitudinal Delta Audit")
    ap.add_argument(
        "--vault-dir", type=Path,
        default=REPO_ROOT / "data_local" / "audit_v431_63h" / "vault_v4_168h",
        help="Path to V4.3.1 vault_v4_168h directory",
    )
    ap.add_argument(
        "--baseline-master-json", type=Path,
        default=REPO_ROOT / "data_local" / "audit_v431_42h" / "lab_v44_master42h_results.json",
        help="Optional baseline Master42h JSON (e.g. 42h) for longitudinal delta",
    )
    ap.add_argument(
        "--current-master-json", type=Path,
        default=REPO_ROOT / "data_local" / "audit_v431_63h" / "lab_v44_master_63h_results.json",
        help="Optional current Master42h JSON (e.g. 63h) for cross-check digest",
    )
    ap.add_argument(
        "--out-json", type=Path,
        default=REPO_ROOT / "data_local" / "audit_v431_63h" / "lab_v44_pruning_audit_63h_results.json",
        help="Path to write deterministic JSON payload",
    )
    ap.add_argument("--out-md", type=Path, default=None, help="Optional <=40 KiB Markdown report path")
    ap.add_argument("--t0-iso", type=str, default=DEFAULT_T0_ISO, help="Clean Stepper T0 UTC ISO timestamp")
    ap.add_argument("--stage-label", type=str, default=None, help="Epistemic stage label override")
    args = ap.parse_args(argv)
    clean, sha = run_pruning_audit_pipeline(
        args.vault_dir, args.out_json, args.out_md,
        baseline_master_json=args.baseline_master_json,
        current_master_json=args.current_master_json,
        t0_iso=args.t0_iso, stage_label=args.stage_label,
    )
    meta = clean["meta"]
    p1_n = clean["mod_p1_antistub"]["antistub_join_and_population"]["closed_prune_antistub_cnt"]
    p2_v = clean["mod_p2_prune_emergency"]["universe_decomposition_and_scar_lock_f08"]["verdicts"]["F08_STATUS"]
    p3_r = clean["mod_p3_freeze_dirdrift_delta"]["longitudinal_delta_base_to_cur"]["rss_window_audit"]["overall_diagnosis"]
    print(f"CANONICAL_SHA256={sha}")
    print(
        f"RUN_ID={meta['run_id']} UPTIME_H={meta['uptime_h']} PULSES={meta['pulse_seq']} "
        f"DRIFT={meta['global_max_abs_drift_e8']} TRUNC_TAIL={meta['total_truncated_tail_lines']} "
        f"ANTISTUB={p1_n} F08={p2_v} RSS={p3_r} STAGE={clean['stage_label']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
