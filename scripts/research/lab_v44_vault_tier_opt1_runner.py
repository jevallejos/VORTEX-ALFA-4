#!/usr/bin/env python3
"""Deterministic CLI runner for VORTEX-ALFA-4.4 Lab Option 1 (1/7-1/5-1/4) + HWM_MTM + HybVolCap.

Reusable verbatim across 90h, 168h, and 432h snapshots via CLI flags:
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

from lab_v44_vault15_simple.mod_stream_ledger import load_vault_forensics  # noqa: E402
from lab_v44_vault_tier_opt1 import (  # noqa: E402
    BASELINE_VAULT15_JSON_REL,
    K_BUDGET_SPENT,
    MAX_REPORT_BYTES,
    M_CUM_LIVE,
    OFFICIAL_CUT_CLT,
    OFFICIAL_CUT_HOURS,
    OPT1_STATIC_MAP,
    PROD_HOST_NO_TOUCH,
    REAL_TIERS,
    SCHEMA_VERSION,
    STAGE_LABEL_DEFAULT,
    T_CRIT_V4,
    sanitize_json,
)
from lab_v44_vault_tier_opt1.mod_hybrid_volcap import (  # noqa: E402
    build_hybrid_volcap_audit,
    build_v2_vs_ref_decomposition,
)
from lab_v44_vault_tier_opt1.mod_report_opt1 import build_report_markdown  # noqa: E402
from lab_v44_vault_tier_opt1.mod_sim_opt1_hwm import run_opt1_hwm_simulations  # noqa: E402
from lab_v44_vault_tier_opt1.mod_stats_opt1 import run_opt1_stats  # noqa: E402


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


def _public_volcap_block(volcap_audit: dict[str, Any], decomp: dict[str, Any]) -> dict[str, Any]:
    out = {k: v for k, v in volcap_audit.items() if k != "_in_memory"}
    out["v2_vs_ref_decomposition"] = decomp
    return out


def _public_simulations_block(sim_out: dict[str, Any]) -> dict[str, Any]:
    return {
        "global_max_abs_drift_e8": int(sim_out["global_max_abs_drift_e8"]),
        "by_portfolio": sim_out["by_portfolio"],
        "by_family_scale": sim_out["by_family_scale"],
        "compound_proxy_bounds": sim_out["compound_proxy_bounds"],
        "invariants_summary": sim_out["invariants_summary"],
    }


def run_pipeline(
    vault_dir: Path,
    out_json: Path,
    out_md: Path,
    stage_label: str = STAGE_LABEL_DEFAULT,
    baseline_json: Path | None = None,
) -> dict[str, Any]:
    """Execute full offline E8 pipeline and write deterministic JSON + Markdown."""
    ctx = load_vault_forensics(vault_dir)
    meta = ctx["meta"]
    if int(meta["global_max_abs_drift_e8"]) != 0:
        raise ValueError(f"Non-zero snapshot drift_e8: {meta['global_max_abs_drift_e8']}")
    if int(meta["corrupt_mid_lines"]) != 0:
        raise ValueError(f"Non-zero corrupt_mid_lines: {meta['corrupt_mid_lines']}")

    volcap_audit = build_hybrid_volcap_audit(ctx, vault_dir)
    sim_out = run_opt1_hwm_simulations(ctx, volcap_audit)
    if int(sim_out["global_max_abs_drift_e8"]) != 0:
        raise ValueError(f"Non-zero simulation drift_e8: {sim_out['global_max_abs_drift_e8']}")

    bpath = baseline_json if baseline_json is not None else (REPO_ROOT / BASELINE_VAULT15_JSON_REL)
    stats_out = run_opt1_stats(ctx, volcap_audit, sim_out, baseline_json_path=bpath if bpath.is_file() else None)
    decomp = build_v2_vs_ref_decomposition(volcap_audit, stats_out)
    if not decomp.get("accounting_identity_exact"):
        raise ValueError("V2 vs Ref decomposition accounting identity failed")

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
            "real_tiers": list(REAL_TIERS),
            "opt1_static_map": dict(OPT1_STATIC_MAP),
            "raw_rules_discarded": ["V15_RAW", "OPT1_RAW"],
        },
        "snapshot_audit": {
            "vault_dir": _rel_posix(vault_dir),
            "pulse_seq": int(meta["pulse_seq"]),
            "uptime_h": uptime_h,
            "wall_uptime_h": float(meta["wall_uptime_h"]),
            "first_ts_ns": int(meta["first_ts_ns"]),
            "last_ts_ns": int(meta["last_ts_ns"]),
            "engine_version": str(meta["engine_version"]),
            "global_max_abs_drift_e8": int(meta["global_max_abs_drift_e8"]),
            "truncated_tail_lines": int(meta["truncated_tail_lines"]),
            "corrupt_mid_lines": int(meta["corrupt_mid_lines"]),
            "manual_v15_parity_1to1": ctx["manual_v15_parity_1to1"],
            "zero_cycle_v2_portfolios": ctx["zero_cycle_v2_portfolios"],
        },
        "hybrid_volcap_audit": _public_volcap_block(volcap_audit, decomp),
        "simulations_e8": _public_simulations_block(sim_out),
        "stats_and_duels": stats_out,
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

    par = stats_out.get("parity_vs_vault15_simple") or {}
    return {
        "ok": True,
        "schema_version": SCHEMA_VERSION,
        "stage_label": stage_label,
        "pulse_seq": int(meta["pulse_seq"]),
        "uptime_h": uptime_h,
        "global_max_abs_drift_e8": 0,
        "parity_d7676cf_exact_zero": bool(par.get("all_exact_zero_diff")),
        "decomposition_exact": bool(decomp.get("accounting_identity_exact")),
        "out_json": _rel_posix(out_json),
        "out_json_bytes": len(json_bytes),
        "sha256_json": json_sha,
        "out_md": _rel_posix(out_md),
        "out_md_bytes": len(md_bytes),
        "sha256_md": md_sha,
    }


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="VORTEX-ALFA-4.4 Offline Lab Option 1 + HWM_MTM + HybVolCap deterministic runner."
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
        default=REPO_ROOT / "data_local" / "audit_v431_90h" / "lab_v44_vault_tier_opt1_90h_results.json",
        help="Output path for canonical deterministic JSON results.",
    )
    parser.add_argument(
        "--out-md",
        type=Path,
        default=REPO_ROOT / "DOCS" / "LAB_V44_VAULT_TIER_OPT1_90H_REPORT.md",
        help="Output path for forensic Markdown report (<= 26 KiB).",
    )
    parser.add_argument(
        "--stage-label",
        type=str,
        default=STAGE_LABEL_DEFAULT,
        help="Epistemic stage label (e.g. STAGE1_EXPLORATORY_90H, STAGE1_EXPLORATORY_168H, STAGE2_BLIND_OOS_432H).",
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
