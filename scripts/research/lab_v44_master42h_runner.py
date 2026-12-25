#!/usr/bin/env python3
"""Deterministic CLI runner for VORTEX-ALFA-4.4 Master 360-Degree Forensic Audit.

Reusable without modifications across 42h / 72h / 168h / 336h continuous V4.3.1 vaults.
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

from lab_v44_master42h import (  # noqa: E402
    DEFAULT_T0_ISO,
    RUST_FORMULA_MAP,
    SCHEMA_VERSION,
)
from lab_v44_master42h.loader_42h import load_vault_dataset, parse_iso_to_ns  # noqa: E402
from lab_v44_master42h.mod_a_health_rss_t0 import run_mod_a  # noqa: E402
from lab_v44_master42h.mod_b_cycles_v2_v3_stepper import run_mod_b  # noqa: E402
from lab_v44_master42h.mod_c_universe_strk_l2a import run_mod_c  # noqa: E402
from lab_v44_master42h.mod_d_pa01_queue_aborts import run_mod_d  # noqa: E402
from lab_v44_master42h.mod_e_zombies_bz02_r5 import run_mod_e  # noqa: E402
from lab_v44_master42h.mod_f_synthesis_stats import run_mod_f  # noqa: E402

MAX_REPORT_BYTES = 40 * 1024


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
    if uptime_h < 72.0:
        return "STAGE1_EXPLORATORY_42H"
    if uptime_h < 168.0:
        return "STAGE1_EXPLORATORY_72H"
    if uptime_h < 336.0:
        return "STAGE2_BLIND_OOS_168H"
    return "STAGE3_BLIND_OOS_336H"


def run_master_pipeline(
    vault_dir: Path,
    out_json: Path,
    out_md: Path | None = None,
    *,
    t0_iso: str = DEFAULT_T0_ISO,
    stage_label: str | None = None,
    r1_json: Path | None = None,
    r2_json: Path | None = None,
    r1_baseline_json: Path | None = None,
    r2_baseline_json: Path | None = None,
) -> tuple[dict[str, Any], str]:
    """Execute full deterministic 360-degree audit pipeline and return (payload, sha256)."""
    t0_ns = parse_iso_to_ns(t0_iso)
    dataset = load_vault_dataset(vault_dir)
    uptime_h = float(dataset["meta"]["uptime_h"])
    eff_stage = stage_label or _default_stage_label(uptime_h)

    r1_cur = _load_optional_json(r1_json)
    r2_cur = _load_optional_json(r2_json)
    r1_base = _load_optional_json(r1_baseline_json)
    r2_base = _load_optional_json(r2_baseline_json)

    mod_a = run_mod_a(dataset, t0_ns=t0_ns)
    mod_b = run_mod_b(dataset, t0_ns=t0_ns)
    mod_c = run_mod_c(dataset)
    mod_d = run_mod_d(dataset)
    mod_e = run_mod_e(dataset)
    mod_f = run_mod_f(
        dataset, r1_cur, r2_cur, r1_base, r2_base,
        mod_a, mod_b, mod_c, mod_d, mod_e,
    )

    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "stage_label": eff_stage,
        "promotion_forbidden_lt_168h": bool(uptime_h < 168.0),
        "snapshot_relpath": _rel_posix(vault_dir),
        "t0_iso": t0_iso,
        "t0_ns": t0_ns,
        "rust_formula_map": list(RUST_FORMULA_MAP),
        "meta": dataset["meta"],
        "frozen_r1_summary": {
            "loaded": r1_cur is not None,
            "relpath": _rel_posix(r1_json) if (r1_json and r1_cur is not None) else None,
            "verdict": ((r1_cur or {}).get("mod_d") or {}).get("verdict"),
            "sample_counts": ((r1_cur or {}).get("meta") or {}).get("sample_counts"),
        },
        "frozen_r2_summary": {
            "loaded": r2_cur is not None,
            "relpath": _rel_posix(r2_json) if (r2_json and r2_cur is not None) else None,
            "cert_passed": ((r2_cur or {}).get("mod_a_telemetry_cert") or {}).get("passed_count"),
            "cert_total": ((r2_cur or {}).get("mod_a_telemetry_cert") or {}).get("total_checks"),
            "epistemic_verdict": ((r2_cur or {}).get("mod_e_stats_frontier") or {}).get("epistemic_verdict"),
        },
        "mod_a_health_rss_t0": mod_a,
        "mod_b_cycles_v2_v3_stepper": mod_b,
        "mod_c_universe_strk_l2a": mod_c,
        "mod_d_pa01_queue_aborts": mod_d,
        "mod_e_zombies_bz02_r5": mod_e,
        "mod_f_synthesis_stats": mod_f,
    }
    clean = sanitize_json(payload)
    serialized = json.dumps(clean, indent=2, sort_keys=True, allow_nan=False) + "\n"
    raw_bytes = serialized.encode("utf-8")
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_bytes(raw_bytes)
    sha256_hex = hashlib.sha256(raw_bytes).hexdigest()

    if out_md is not None:
        from lab_v44_master42h.mod_g_report_builder import build_forensic_report_md  # noqa: E402

        md_text = build_forensic_report_md(clean, sha256_hex=sha256_hex)
        md_bytes = md_text.replace("\r\n", "\n").encode("utf-8")
        if len(md_bytes) > MAX_REPORT_BYTES:
            raise ValueError(f"Report exceeds 40 KiB cap: {len(md_bytes)} > {MAX_REPORT_BYTES} B")
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_bytes(md_bytes)

    return clean, sha256_hex


def main(argv: list[str] | None = None) -> int:
    """Parse CLI args, run master pipeline, and print deterministic summary."""
    ap = argparse.ArgumentParser(description="VORTEX-ALFA-4.4 Master 360-Degree Forensic Audit")
    ap.add_argument(
        "--vault-dir",
        type=Path,
        default=REPO_ROOT / "data_local" / "audit_v431_42h" / "vault_v4_168h",
        help="Path to V4.3.1 vault_v4_168h directory",
    )
    ap.add_argument(
        "--out-json",
        type=Path,
        default=REPO_ROOT / "data_local" / "audit_v431_42h" / "lab_v44_master42h_results.json",
        help="Path to write deterministic JSON payload",
    )
    ap.add_argument("--out-md", type=Path, default=None, help="Optional <=40 KiB Markdown report path")
    ap.add_argument("--t0-iso", type=str, default=DEFAULT_T0_ISO, help="Clean Stepper T0 UTC ISO timestamp")
    ap.add_argument("--stage-label", type=str, default=None, help="Epistemic stage label override")
    ap.add_argument(
        "--r1-json",
        type=Path,
        default=REPO_ROOT / "data_local" / "audit_v431_42h" / "lab_v44_r1_42h_results.json",
        help="Optional frozen R1 results JSON for this snapshot",
    )
    ap.add_argument(
        "--r2-json",
        type=Path,
        default=REPO_ROOT / "data_local" / "audit_v431_42h" / "lab_v44_r2_42h_results.json",
        help="Optional frozen R2 results JSON for this snapshot",
    )
    ap.add_argument(
        "--r1-baseline-json",
        type=Path,
        default=REPO_ROOT / "data_local" / "audit_v43j_win_ceilings_17h" / "lab_v44_win_ceilings_results.json",
        help="Optional 17h R1 baseline JSON for evolution comparison",
    )
    ap.add_argument(
        "--r2-baseline-json",
        type=Path,
        default=REPO_ROOT / "data_local" / "audit_v431_cycles_19h" / "lab_v44_cycles_results.json",
        help="Optional 19h R2 baseline JSON for evolution comparison",
    )
    args = ap.parse_args(argv)
    clean, sha = run_master_pipeline(
        args.vault_dir,
        args.out_json,
        args.out_md,
        t0_iso=args.t0_iso,
        stage_label=args.stage_label,
        r1_json=args.r1_json,
        r2_json=args.r2_json,
        r1_baseline_json=args.r1_baseline_json,
        r2_baseline_json=args.r2_baseline_json,
    )
    meta = clean["meta"]
    t17 = clean["mod_a_health_rss_t0"]["telemetry_17"]
    ev = clean["mod_f_synthesis_stats"].get("epistemic_verdict") or {}
    print(f"CANONICAL_SHA256={sha}")
    print(
        f"RUN_ID={meta['run_id']} UPTIME_H={meta['uptime_h']} PULSES={meta['pulse_seq']} "
        f"CERT={t17['passed_count']}/{t17['total_checks']} DRIFT={meta['global_max_abs_drift_e8']} "
        f"TRUNC_TAIL={meta['total_truncated_tail_lines']} STAGE={clean['stage_label']} "
        f"MAX_T_NW6={ev.get('max_abs_t_nw_lag6', 0.0)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
