#!/usr/bin/env python3
"""Deterministic CLI runner for VORTEX-ALFA-4.4 (Linea R2) Small Cycles Forensic Lab."""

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

from lab_v44_cycles import RUST_FORMULA_MAP, SCHEMA_VERSION  # noqa: E402
from lab_v44_cycles.loader_v431 import load_vault_dataset  # noqa: E402
from lab_v44_cycles.mod_a_telemetry_cert import run_mod_a  # noqa: E402
from lab_v44_cycles.mod_b_flush_anatomy import run_mod_b  # noqa: E402
from lab_v44_cycles.mod_c_liq_deconfound import run_mod_c  # noqa: E402
from lab_v44_cycles.mod_d_counterfactual_l5 import run_mod_d  # noqa: E402
from lab_v44_cycles.mod_e_stats_frontier import run_mod_e  # noqa: E402

MAX_REPORT_BYTES = 32 * 1024


def _rel_posix(path: Path) -> str:
    """Return deterministic relative POSIX path under REPO_ROOT, else basename."""
    resolved = path.resolve()
    try:
        return resolved.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return resolved.name


def sanitize_json(obj: Any, ctx: str = "root") -> Any:
    """Recursively validate zero NaN/Inf floats and normalize containers for deterministic JSON."""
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


def run_lab_pipeline(
    vault_dir: Path,
    out_json: Path,
    out_md: Path | None = None,
    stage_label: str = "STAGE1_EXPLORATORY_19H",
) -> tuple[dict[str, Any], str]:
    """Execute full deterministic R2 small-cycles pipeline and return (payload, sha256_hex)."""
    dataset = load_vault_dataset(vault_dir)
    mod_a = run_mod_a(dataset)
    mod_b = run_mod_b(dataset)
    mod_c = run_mod_c(dataset)
    mod_d = run_mod_d(dataset)
    mod_e = run_mod_e(dataset)

    payload = {
        "schema_version": SCHEMA_VERSION,
        "stage_label": stage_label,
        "promotion_forbidden_lt_168h": bool(dataset["meta"]["uptime_h"] < 168.0),
        "snapshot_relpath": _rel_posix(vault_dir),
        "rust_formula_map": list(RUST_FORMULA_MAP),
        "meta": dataset["meta"],
        "mod_a_telemetry_cert": mod_a,
        "mod_b_flush_anatomy": mod_b,
        "mod_c_liq_deconfound": mod_c,
        "mod_d_counterfactual_l5": mod_d,
        "mod_e_stats_frontier": mod_e,
    }
    clean = sanitize_json(payload)
    serialized = json.dumps(clean, indent=2, sort_keys=True, allow_nan=False) + "\n"
    raw_bytes = serialized.encode("utf-8")
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_bytes(raw_bytes)
    sha256_hex = hashlib.sha256(raw_bytes).hexdigest()

    if out_md is not None:
        from lab_v44_cycles.mod_f_report_builder import build_forensic_report_md  # noqa: E402

        md_text = build_forensic_report_md(clean, sha256_hex=sha256_hex)
        md_bytes = md_text.replace("\r\n", "\n").encode("utf-8")
        if len(md_bytes) > MAX_REPORT_BYTES:
            raise ValueError(f"Report exceeds 32 KiB cap: {len(md_bytes)} > {MAX_REPORT_BYTES} B")
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_bytes(md_bytes)

    return clean, sha256_hex


def main(argv: list[str] | None = None) -> int:
    """Parse CLI args, execute pipeline, and print deterministic summary."""
    parser = argparse.ArgumentParser(description="VORTEX-ALFA-4.4 R2 Small Cycles Forensic Lab")
    parser.add_argument(
        "--vault-dir",
        type=Path,
        default=REPO_ROOT / "data_local" / "audit_v431_cycles_19h" / "vault_v4_168h",
        help="Path to V4.3.1 vault_v4_168h directory",
    )
    parser.add_argument(
        "--out-json",
        type=Path,
        default=REPO_ROOT / "data_local" / "audit_v431_cycles_19h" / "lab_v44_cycles_results.json",
        help="Path to write deterministic JSON results",
    )
    parser.add_argument(
        "--out-md",
        type=Path,
        default=None,
        help="Optional path to write <=32 KiB forensic Markdown report",
    )
    parser.add_argument(
        "--stage-label",
        type=str,
        default="STAGE1_EXPLORATORY_19H",
        help="Epistemic stage label (e.g. STAGE1_EXPLORATORY_19H or STAGE2_BLIND_OOS_168H)",
    )
    args = parser.parse_args(argv)
    clean, sha = run_lab_pipeline(args.vault_dir, args.out_json, args.out_md, args.stage_label)
    meta = clean["meta"]
    cert = clean["mod_a_telemetry_cert"]
    cyc_g = (meta.get("cycle_totals") or {}).get("global", 0)
    ev = clean["mod_e_stats_frontier"]["epistemic_verdict"]
    verdict = f"{ev['stage']}(max|t|={ev['max_abs_t_nw_ex_liq']:.2f})"
    print(f"CANONICAL_SHA256={sha}")
    print(
        f"RUN_ID={meta['run_id']} ENGINE={meta['engine_version']} UPTIME_H={meta['uptime_h']} "
        f"CYCLES={cyc_g} CERT={cert['passed_count']}/{cert['total_checks']} "
        f"DRIFT={meta['global_max_abs_drift_e8']} TRUNC_TAIL={meta['total_truncated_tail_lines']} "
        f"VERDICT={verdict}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
