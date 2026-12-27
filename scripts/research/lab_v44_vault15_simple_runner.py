#!/usr/bin/env python3
"""Deterministic CLI runner for VORTEX-ALFA-4.4 Lab 'Simple + Vault 1/5 WIN'.

Reusable verbatim across 90h, 168h, and 432h snapshots via CLI flags:
  --vault-dir, --out-json, --out-md, --stage-label
Pure Python 3 stdlib, exact i128 E8 accounting (drift == 0), zero NaN/Inf.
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

from lab_v44_vault15_simple import (  # noqa: E402
    K_BUDGET_SPENT,
    MAX_REPORT_BYTES,
    M_CUM_LIVE,
    OFFICIAL_CUT_CLT,
    OFFICIAL_CUT_HOURS,
    PROD_HOST_NO_TOUCH,
    SCHEMA_VERSION,
    STAGE_LABEL_DEFAULT,
    T_CRIT_V4,
    sanitize_json,
)
from lab_v44_vault15_simple.mod_report_vault15 import build_report_markdown  # noqa: E402
from lab_v44_vault15_simple.mod_sim_vault15 import run_vault15_simulations  # noqa: E402
from lab_v44_vault15_simple.mod_stats_benchmarks import run_benchmarks_and_stats  # noqa: E402
from lab_v44_vault15_simple.mod_stream_ledger import load_vault_forensics  # noqa: E402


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


def _public_simulations_block(sim_out: dict[str, Any]) -> dict[str, Any]:
    return {
        "global_max_abs_drift_e8": int(sim_out["global_max_abs_drift_e8"]),
        "by_portfolio": sim_out["by_portfolio"],
        "by_family_scale": sim_out["by_family_scale"],
        "compound_proxy_bounds": sim_out["compound_proxy_bounds"],
    }


def run_pipeline(
    vault_dir: Path,
    out_json: Path,
    out_md: Path,
    stage_label: str = STAGE_LABEL_DEFAULT,
) -> dict[str, Any]:
    """Execute full offline E8 pipeline and write deterministic JSON + Markdown."""
    ctx = load_vault_forensics(vault_dir)
    meta = ctx["meta"]
    if int(meta["global_max_abs_drift_e8"]) != 0:
        raise ValueError(f"Non-zero snapshot drift_e8: {meta['global_max_abs_drift_e8']}")
    if int(meta["corrupt_mid_lines"]) != 0:
        raise ValueError(f"Non-zero corrupt_mid_lines: {meta['corrupt_mid_lines']}")

    sim_out = run_vault15_simulations(ctx)
    if int(sim_out["global_max_abs_drift_e8"]) != 0:
        raise ValueError(f"Non-zero simulation drift_e8: {sim_out['global_max_abs_drift_e8']}")

    stats_out = run_benchmarks_and_stats(ctx, sim_out)
    uptime_h = float(meta["uptime_h"])
    promotion_forbidden = uptime_h < OFFICIAL_CUT_HOURS

    if isinstance(stats_out.get("epistemic_verdict"), dict):
        stats_out["epistemic_verdict"]["stage_label"] = stage_label
        stats_out["epistemic_verdict"]["promotion_forbidden_lt_432h"] = promotion_forbidden

    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "epistemic_header": {
            "stage_label": stage_label,
            "epistemic_banner": (
                f"{stage_label} | K = {K_BUDGET_SPENT} | M_cum_live = {M_CUM_LIVE} | "
                f"t_crit = {T_CRIT_V4:.4f} | promotion_forbidden_lt_432h = {promotion_forbidden}"
            ),
            "k_budget_spent": K_BUDGET_SPENT,
            "m_cum_live": M_CUM_LIVE,
            "t_crit": T_CRIT_V4,
            "promotion_forbidden_lt_432h": promotion_forbidden,
            "official_cut_clt": OFFICIAL_CUT_CLT,
            "official_cut_hours": OFFICIAL_CUT_HOURS,
            "prod_host_no_touch": PROD_HOST_NO_TOUCH,
        },
        "snapshot_audit": {
            "vault_dir": _rel_posix(vault_dir),
            "pulse_seq": int(meta["pulse_seq"]),
            "uptime_h": float(meta["uptime_h"]),
            "wall_uptime_h": float(meta["wall_uptime_h"]),
            "first_ts_ns": int(meta["first_ts_ns"]),
            "last_ts_ns": int(meta["last_ts_ns"]),
            "engine_version": str(meta["engine_version"]),
            "global_max_abs_drift_e8": int(meta["global_max_abs_drift_e8"]),
            "truncated_tail_lines": int(meta["truncated_tail_lines"]),
            "corrupt_mid_lines": int(meta["corrupt_mid_lines"]),
            "file_audit": meta["file_audit"],
            "manual_v15_parity_1to1": ctx["manual_v15_parity_1to1"],
            "zero_cycle_v2_portfolios": ctx["zero_cycle_v2_portfolios"],
        },
        "counterfactual_autopsy": ctx["counterfactual_autopsy"],
        "simulations_e8": _public_simulations_block(sim_out),
        "benchmarks_and_stats": stats_out,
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
        raise ValueError(
            f"Report size {len(md_bytes)} B exceeds hard limit {MAX_REPORT_BYTES} B"
        )
    md_sha = _sha256_bytes(md_bytes)

    return {
        "ok": True,
        "schema_version": SCHEMA_VERSION,
        "stage_label": stage_label,
        "pulse_seq": int(meta["pulse_seq"]),
        "uptime_h": float(meta["uptime_h"]),
        "global_max_abs_drift_e8": 0,
        "manual_parity_12_of_12": bool(ctx["manual_v15_parity_1to1"]["all_12_exact_zero_diff"]),
        "out_json": _rel_posix(out_json),
        "out_json_bytes": len(json_bytes),
        "sha256_json": json_sha,
        "out_md": _rel_posix(out_md),
        "out_md_bytes": len(md_bytes),
        "sha256_md": md_sha,
    }


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="VORTEX-ALFA-4.4 Offline Lab 'Simple + Vault 1/5 WIN' deterministic runner."
    )
    parser.add_argument(
        "--vault-dir",
        type=Path,
        default=REPO_ROOT / "data_local" / "audit_v431_90h" / "vault_v4_168h",
        help="Path to snapshot vault directory containing market_1m.jsonl and latest_state.json.",
    )
    parser.add_argument(
        "--out-json",
        type=Path,
        default=REPO_ROOT
        / "data_local"
        / "audit_v431_90h"
        / "lab_v44_vault15_simple_90h_results.json",
        help="Output path for canonical deterministic JSON results.",
    )
    parser.add_argument(
        "--out-md",
        type=Path,
        default=REPO_ROOT / "DOCS" / "LAB_V44_VAULT15_SIMPLE_90H_REPORT.md",
        help="Output path for forensic Markdown report (<= 26 KiB).",
    )
    parser.add_argument(
        "--stage-label",
        type=str,
        default=STAGE_LABEL_DEFAULT,
        help="Epistemic stage label (e.g. STAGE1_EXPLORATORY_90H, STAGE2_168H, STAGE3_432H).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    summary = run_pipeline(
        vault_dir=args.vault_dir,
        out_json=args.out_json,
        out_md=args.out_md,
        stage_label=args.stage_label,
    )
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
