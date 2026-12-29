#!/usr/bin/env python3
"""VORTEX-ALFA-4.4 — CLI Runner for M3_11 & M5_HEAVY_17 Defenses Lab (115h / 168h / 432h)."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

sys.dont_write_bytecode = True

RESEARCH_DIR = Path(__file__).resolve().parent
if str(RESEARCH_DIR) not in sys.path:
    sys.path.insert(0, str(RESEARCH_DIR))

from lab_v44_m3m5_defenses import (  # noqa: E402
    EPISTEMIC_TAGS,
    K_LAB_BD,
    MAX_REPORT_BYTES,
    M_CUM_LIVE,
    OFFICIAL_CUT_CLT,
    OFFICIAL_CUT_HOURS,
    PROD_HOST_NO_TOUCH,
    PROMOTION_FORBIDDEN_LT_432H,
    REGIME_SPLIT_PULSE,
    RUST_GROUND_TRUTH_REFS,
    SCHEMA_VERSION,
    STAGE_LABEL_DEFAULT,
    T_CRIT_344,
    T_CRIT_ADJ_347,
    sanitize_json,
)
from lab_v44_m3m5_defenses.mod_breakeven_decay_sim import run_breakeven_decay_lab  # noqa: E402
from lab_v44_m3m5_defenses.mod_m3_m5_ledger import load_m3_m5_ledger  # noqa: E402
from lab_v44_m3m5_defenses.mod_prune_and_iso_m3m5 import run_prune_and_iso_m3m5  # noqa: E402
from lab_v44_m3m5_defenses.mod_report_m3m5 import render_report_md  # noqa: E402
from lab_v44_m3m5_defenses.mod_stats_m3m5 import run_stats_m3m5  # noqa: E402


def _resolve_sre_path(vault_dir: Path, sre_arg: str | None) -> Path | None:
    if sre_arg:
        p = Path(sre_arg)
        return p if p.is_file() else None
    parent = vault_dir.parent
    direct = parent / "sre_115h_memory_stat.txt"
    if direct.is_file():
        return direct
    cands = sorted(parent.glob("sre_*_memory_stat.txt"))
    return cands[-1] if cands else None


def _strip_in_memory(obj: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in obj.items() if k != "_in_memory"}


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def run_pipeline(
    vault_dir: Path,
    out_json: Path,
    out_md: Path,
    stage_label: str = STAGE_LABEL_DEFAULT,
    regime_split_pulse: int = REGIME_SPLIT_PULSE,
    sre_stat_path: Path | None = None,
) -> dict[str, Any]:
    """Run full deterministic M3/M5 defenses lab pipeline and write JSON + MD."""
    sre_p = sre_stat_path if sre_stat_path is not None else _resolve_sre_path(vault_dir, None)
    ledger = load_m3_m5_ledger(vault_dir, sre_stat_path=sre_p, regime_split_pulse=regime_split_pulse)
    bd_out = run_breakeven_decay_lab(ledger)
    prune_iso_out = run_prune_and_iso_m3m5(ledger)
    stats_out = run_stats_m3m5(ledger, bd_out, prune_iso_out, regime_split_pulse=regime_split_pulse)

    epistemic_header = (
        f"{stage_label} | M_cum_live = {M_CUM_LIVE} (t_crit = {T_CRIT_344:.4f}) | "
        f"K_lab_bd = {K_LAB_BD} (t_crit_adj_347 = {T_CRIT_ADJ_347:.4f}) | "
        f"promotion_forbidden_lt_432h = {PROMOTION_FORBIDDEN_LT_432H}"
    )
    cli_command = (
        f"python -B scripts/research/lab_v44_m3m5_defenses_runner.py "
        f"--vault-dir {vault_dir.as_posix()} --out-json {out_json.as_posix()} "
        f"--out-md {out_md.as_posix()} --stage-label {stage_label} "
        f"--regime-split-pulse {int(regime_split_pulse)}"
    )

    core_payload: dict[str, Any] = sanitize_json({
        "schema_version": SCHEMA_VERSION,
        "stage_label": stage_label,
        "epistemic_header": epistemic_header,
        "epistemic_tags": list(EPISTEMIC_TAGS),
        "promotion_forbidden_lt_432h": PROMOTION_FORBIDDEN_LT_432H,
        "official_cut_clt": OFFICIAL_CUT_CLT,
        "official_cut_hours": OFFICIAL_CUT_HOURS,
        "prod_host_no_touch": PROD_HOST_NO_TOUCH,
        "rust_ground_truth_refs": RUST_GROUND_TRUTH_REFS,
        "cli_command": cli_command,
        "ledger_meta": ledger["meta"],
        "sre_115h": ledger["sre_115h"],
        "breakeven_decay": _strip_in_memory(bd_out),
        "prune_and_iso": _strip_in_memory(prune_iso_out),
        "stats": stats_out,
    })

    canonical_bytes = json.dumps(
        core_payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False,
    ).encode("utf-8")
    canonical_sha = _sha256_bytes(canonical_bytes)
    payload: dict[str, Any] = {**core_payload, "canonical_sha256": canonical_sha}

    json_text = json.dumps(
        payload, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False,
    ) + "\n"
    json_bytes = json_text.encode("utf-8")

    md_text = render_report_md(payload)
    if "\r" in md_text:
        raise ValueError("Report markdown contains CR characters; pure LF required")
    md_bytes = md_text.encode("utf-8")
    if len(md_bytes) > MAX_REPORT_BYTES:
        raise ValueError(f"Report markdown exceeds {MAX_REPORT_BYTES} bytes: {len(md_bytes)}")

    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_bytes(json_bytes)
    out_md.write_bytes(md_bytes)

    return {
        "canonical_sha256": canonical_sha,
        "sha256_json": _sha256_bytes(json_bytes),
        "sha256_md": _sha256_bytes(md_bytes),
        "json_bytes": len(json_bytes),
        "md_bytes": len(md_bytes),
        "drift_e8": max(
            int(ledger["meta"]["global_max_abs_drift_e8"]),
            int(bd_out["global_max_abs_drift_e8"]),
        ),
        "corrupt_mid": int(ledger["meta"]["corrupt_mid_total"]),
        "m4_excluded": int(ledger["meta"]["m4_rows_excluded_assertion"]),
    }


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description="VORTEX-ALFA-4.4 Offline Lab for M3_11 & M5_HEAVY_17 Defenses",
    )
    ap.add_argument("--vault-dir", required=True, help="Path to vault_v4_168h directory")
    ap.add_argument("--out-json", required=True, help="Output JSON results path")
    ap.add_argument("--out-md", required=True, help="Output Markdown forensic report path")
    ap.add_argument("--stage-label", default=STAGE_LABEL_DEFAULT, help="Epistemic stage label")
    ap.add_argument(
        "--regime-split-pulse",
        type=int,
        default=REGIME_SPLIT_PULSE,
        help="Regime A/B split pulse sequence (default 5327)",
    )
    ap.add_argument("--sre-stat", default=None, help="Optional explicit sre_*_memory_stat.txt path")
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    vault_dir = Path(args.vault_dir)
    out_json = Path(args.out_json)
    out_md = Path(args.out_md)
    sre_p = _resolve_sre_path(vault_dir, args.sre_stat)
    res = run_pipeline(
        vault_dir=vault_dir,
        out_json=out_json,
        out_md=out_md,
        stage_label=str(args.stage_label),
        regime_split_pulse=int(args.regime_split_pulse),
        sre_stat_path=sre_p,
    )
    print(
        f"LAB_V44_M3M5_DEFENSES_OK stage={args.stage_label} "
        f"canonical_sha256={res['canonical_sha256']} "
        f"sha256_json={res['sha256_json']} sha256_md={res['sha256_md']} "
        f"json_bytes={res['json_bytes']} md_bytes={res['md_bytes']} "
        f"drift_e8={res['drift_e8']} corrupt_mid={res['corrupt_mid']} m4_excl={res['m4_excluded']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
