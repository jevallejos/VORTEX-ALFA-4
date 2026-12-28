#!/usr/bin/env python3
"""Deterministic CLI runner for VORTEX-ALFA-4.4 Forensic Zombie Audit (92h / 168h / 432h).

Reusable verbatim across 92h, 168h, and 432h snapshots via CLI flags:
  --vault-dir, --out-json, --out-md, --stage-label
Pure Python 3 stdlib, exact i128 E8 accounting (drift == 0), zero NaN/Inf, strictly 4 real tiers.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

sys.dont_write_bytecode = True

RESEARCH_DIR = Path(__file__).resolve().parent
REPO_ROOT = RESEARCH_DIR.parents[1]
if str(RESEARCH_DIR) not in sys.path:
    sys.path.insert(0, str(RESEARCH_DIR))

from lab_v44_zombie_audit_92h import (  # noqa: E402
    EPISTEMIC_TAGS,
    K_BUDGET_SPENT,
    KM_HORIZONS_H,
    MAE_BUCKETS_BPS,
    MAX_REPORT_BYTES,
    M_CUM_LIVE,
    OFFICIAL_CUT_CLT,
    OFFICIAL_CUT_HOURS,
    PLACEBO_DRAWS,
    PLACEBO_SEED,
    PROD_HOST_NO_TOUCH,
    REAL_TIERS,
    SCHEMA_VERSION,
    STAGE_LABEL_DEFAULT,
    T_CRIT_V4,
    ZOMBIE_AGE_THRESHOLDS_H,
    sanitize_json,
)
from lab_v44_zombie_audit_92h.mod_critical_1to1 import run_critical_1to1_audit  # noqa: E402
from lab_v44_zombie_audit_92h.mod_report_zombies import build_report_markdown  # noqa: E402
from lab_v44_zombie_audit_92h.mod_survival_km import run_zombie_survival_audit  # noqa: E402
from lab_v44_zombie_audit_92h.mod_zombie_ledger import load_zombie_ledger  # noqa: E402


def _rel_posix(path: Path) -> str:
    resolved = path.resolve()
    try:
        return resolved.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return resolved.as_posix()


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _write_utf8_lf(path: Path, text: str) -> bytes:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    if not normalized.endswith("\n"):
        normalized += "\n"
    raw = normalized.encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return raw


def run_pipeline(
    vault_dir: Path,
    out_json: Path,
    out_md: Path,
    stage_label: str = STAGE_LABEL_DEFAULT,
    sre_stat_path: Path | None = None,
) -> dict[str, Any]:
    """Execute full offline E8 zombie forensic audit and write deterministic JSON + Markdown."""
    ledger = load_zombie_ledger(vault_dir, sre_stat_path=sre_stat_path)
    meta = ledger["meta"]
    if int(meta["global_max_abs_drift_e8"]) != 0:
        raise ValueError(f"Non-zero snapshot drift_e8: {meta['global_max_abs_drift_e8']}")
    if int(meta["corrupt_mid_lines"]) != 0:
        raise ValueError(f"Non-zero corrupt_mid_lines: {meta['corrupt_mid_lines']}")

    survival_audit = run_zombie_survival_audit(ledger)
    critical_1to1 = run_critical_1to1_audit(ledger)
    crit_sum = critical_1to1["summary"]
    if int(crit_sum["vl_touched_total_e8"]) != 0:
        raise ValueError(f"Non-zero vl_touched_total_e8: {crit_sum['vl_touched_total_e8']}")
    if not bool(crit_sum["all_e0_ge_e1_ge_e2"]):
        raise ValueError("Monotonicity violation: E0 >= E1 >= E2 failed on critical 1-to-1 rules")

    uptime_h = float(meta["uptime_h"])
    promotion_forbidden = uptime_h < OFFICIAL_CUT_HOURS
    epistemic_banner = (
        f"{stage_label} | K = {K_BUDGET_SPENT} | M_cum_live = {M_CUM_LIVE} | "
        f"t_crit = {T_CRIT_V4:.4f} | promotion_forbidden_lt_432h = {promotion_forbidden}"
    )

    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "epistemic_header": {
            "stage_label": stage_label,
            "epistemic_banner": epistemic_banner,
            "k_budget_spent": K_BUDGET_SPENT,
            "m_cum_live": M_CUM_LIVE,
            "t_crit": T_CRIT_V4,
            "promotion_forbidden_lt_432h": promotion_forbidden,
            "official_cut_clt": OFFICIAL_CUT_CLT,
            "official_cut_hours": OFFICIAL_CUT_HOURS,
            "prod_host_no_touch": PROD_HOST_NO_TOUCH,
            "real_tiers": list(REAL_TIERS),
            "epistemic_tags": list(EPISTEMIC_TAGS),
            "zombie_age_thresholds_h": list(ZOMBIE_AGE_THRESHOLDS_H),
            "km_horizons_h": list(KM_HORIZONS_H),
            "mae_buckets_bps": [lbl for lbl, _, _ in MAE_BUCKETS_BPS],
            "placebo_draws": PLACEBO_DRAWS,
            "placebo_seed": PLACEBO_SEED,
        },
        "snapshot_audit": {
            "vault_dir": _rel_posix(vault_dir),
            "meta": meta,
            "sre_92h": ledger["sre_92h"],
        },
        "survival_audit": survival_audit,
        "critical_1to1": critical_1to1,
    }

    clean_payload = sanitize_json(payload, "payload")
    json_text = json.dumps(clean_payload, indent=2, sort_keys=True, allow_nan=False)
    json_bytes = _write_utf8_lf(out_json, json_text)
    json_sha = _sha256_bytes(json_bytes)

    md_text = build_report_markdown(
        clean_payload,
        vault_dir_rel=_rel_posix(vault_dir),
        out_json_rel=_rel_posix(out_json),
        out_md_rel=_rel_posix(out_md),
    )
    md_bytes = _write_utf8_lf(out_md, md_text)
    if len(md_bytes) > MAX_REPORT_BYTES:
        raise ValueError(f"Report size {len(md_bytes)} B exceeds hard limit {MAX_REPORT_BYTES} B")
    md_sha = _sha256_bytes(md_bytes)

    return {
        "ok": True,
        "schema_version": SCHEMA_VERSION,
        "stage_label": stage_label,
        "pulse_seq": int(meta["pulse_seq"]),
        "uptime_h": uptime_h,
        "global_max_abs_drift_e8": int(meta["global_max_abs_drift_e8"]),
        "truncated_tail_lines": int(meta["truncated_tail_lines"]),
        "corrupt_mid_lines": int(meta["corrupt_mid_lines"]),
        "vl_touched_total_e8": int(crit_sum["vl_touched_total_e8"]),
        "overall_verdict": str(crit_sum["overall_verdict"]),
        "out_json": _rel_posix(out_json),
        "out_json_bytes": len(json_bytes),
        "sha256_json": json_sha,
        "out_md": _rel_posix(out_md),
        "out_md_bytes": len(md_bytes),
        "sha256_md": md_sha,
    }


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="VORTEX-ALFA-4.4 Offline Forensic Zombie Audit (Kaplan-Meier + Critical 1-to-1) runner."
    )
    parser.add_argument(
        "--vault-dir",
        type=Path,
        default=REPO_ROOT / "data_local" / "audit_v431_92h" / "vault_v4_168h",
        help="Path to snapshot vault directory containing market_1m.jsonl and latest_state.json.",
    )
    parser.add_argument(
        "--out-json",
        type=Path,
        default=REPO_ROOT / "data_local" / "audit_v431_92h" / "lab_v44_zombie_audit_92h_results.json",
        help="Output path for canonical deterministic JSON results.",
    )
    parser.add_argument(
        "--out-md",
        type=Path,
        default=REPO_ROOT / "DOCS" / "LAB_V44_ZOMBIE_AUDIT_92H_REPORT.md",
        help="Output path for forensic Markdown report (<= 26 KiB).",
    )
    parser.add_argument(
        "--stage-label",
        type=str,
        default=STAGE_LABEL_DEFAULT,
        help="Epistemic stage label (e.g. STAGE1_EXPLORATORY_92H, STAGE1_EXPLORATORY_168H, STAGE2_BLIND_OOS_432H).",
    )
    parser.add_argument(
        "--sre-stat",
        type=Path,
        default=None,
        help="Optional explicit path to sre_*_memory_stat.txt (defaults to <vault-dir>/../sre_92h_memory_stat.txt).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    summary = run_pipeline(
        vault_dir=args.vault_dir,
        out_json=args.out_json,
        out_md=args.out_md,
        stage_label=args.stage_label,
        sre_stat_path=args.sre_stat,
    )
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
