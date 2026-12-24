#!/usr/bin/env python3
"""Deterministic CLI runner for VORTEX-ALFA-4.4 (Linea R1) Win Ceilings Forensic Lab."""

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

from lab_v44_win_ceilings import RUST_FORMULA_MAP, SCHEMA_VERSION  # noqa: E402
from lab_v44_win_ceilings.loader_schema import load_vault_dataset  # noqa: E402
from lab_v44_win_ceilings.mod_a_unconditional_bbo import run_mod_a  # noqa: E402
from lab_v44_win_ceilings.mod_b_conditional_regimes import run_mod_b  # noqa: E402
from lab_v44_win_ceilings.mod_c_friction_l5_tails import run_mod_c  # noqa: E402
from lab_v44_win_ceilings.mod_d_stats_placebo import run_mod_d  # noqa: E402
from lab_v44_win_ceilings.mod_e_report_builder import build_forensic_report_md  # noqa: E402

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
    stage_label: str = "STAGE1_DEV_DIAGNOSTIC_17H",
) -> tuple[dict[str, Any], str]:
    """Execute full deterministic R1 win-ceilings pipeline and return (payload, sha256_hex)."""
    dataset = load_vault_dataset(vault_dir)
    mod_a = run_mod_a(dataset)
    mod_b = run_mod_b(dataset)
    mod_c = run_mod_c(dataset)
    mod_d = run_mod_d(dataset, mod_a, mod_b)

    payload = {
        "schema_version": SCHEMA_VERSION,
        "stage_label": stage_label,
        "snapshot_relpath": _rel_posix(vault_dir),
        "rust_formula_map": list(RUST_FORMULA_MAP),
        "meta": dataset["meta"],
        "all_16_arms_audit": dataset["all_16_arms_audit"],
        "mod_a": mod_a,
        "mod_b": mod_b,
        "mod_c": mod_c,
        "mod_d": mod_d,
    }
    clean = sanitize_json(payload)
    serialized = json.dumps(clean, indent=2, sort_keys=True, allow_nan=False) + "\n"
    raw_bytes = serialized.encode("utf-8")
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_bytes(raw_bytes)
    sha256_hex = hashlib.sha256(raw_bytes).hexdigest()

    if out_md is not None:
        md_text = build_forensic_report_md(clean, sha256_hex=sha256_hex)
        md_bytes = md_text.replace("\r\n", "\n").encode("utf-8")
        if len(md_bytes) > MAX_REPORT_BYTES:
            raise ValueError(f"Report exceeds 32 KiB cap: {len(md_bytes)} > {MAX_REPORT_BYTES} B")
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_bytes(md_bytes)

    return clean, sha256_hex


def main(argv: list[str] | None = None) -> int:
    """Parse CLI args, execute pipeline, and print deterministic summary."""
    parser = argparse.ArgumentParser(description="VORTEX-ALFA-4.4 R1 Win Ceilings Forensic Lab")
    parser.add_argument(
        "--vault-dir",
        type=Path,
        default=REPO_ROOT / "data_local" / "audit_v43j_win_ceilings_17h" / "vault_v4_168h",
        help="Path to V4.3-J vault_v4_168h directory",
    )
    parser.add_argument(
        "--out-json",
        type=Path,
        default=REPO_ROOT / "data_local" / "audit_v43j_win_ceilings_17h" / "lab_v44_win_ceilings_results.json",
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
        default="STAGE1_DEV_DIAGNOSTIC_17H",
        help="Epistemic stage label (e.g. STAGE1_DEV_DIAGNOSTIC_17H or STAGE2_BLIND_OOS_168H)",
    )
    args = parser.parse_args(argv)
    clean, sha = run_lab_pipeline(args.vault_dir, args.out_json, args.out_md, args.stage_label)
    sc = clean["meta"]["sample_counts"]
    verdict = clean["mod_d"]["verdict"]["code"]
    print(f"CANONICAL_SHA256={sha}")
    print(
        f"RUN_ID={clean['meta']['run_id']} UPTIME_H={clean['meta']['uptime_h']} "
        f"RAW_BG01={sc['raw_bg01_16arms']} DEDUP_N={sc['dedup_physical_exact']} "
        f"JOIN_PCT={clean['meta']['join_audit']['join_rate_pct']} "
        f"TRUNC_TAIL={clean['meta']['total_truncated_tail_lines']} VERDICT={verdict}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
