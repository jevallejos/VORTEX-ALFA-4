#!/usr/bin/env python3
"""Deterministic CLI runner for VORTEX-ALFA-4.4 112.44h Multi-Agent Forensic Audit.

Integrates all 7 verbatim frozen 112h runner outputs (R1, R2, Master, Pruning,
Vault15, Opt1, Zombie) with the 3 surgical Wave 1 audit modules and consolidated
<=28 KiB Markdown report builder.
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

from lab_v44_112h_audit import (  # noqa: E402
    EPISTEMIC_LABELS, EPISTEMIC_TAG, MAX_REPORT_BYTES, M_CUM_LIVE, NO_TOUCH_PROD_HOST,
    OFFICIAL_CUT_CLT, OFFICIAL_CUT_HOURS, SCHEMA_VERSION, STAGE_LABEL_112H, T_CRIT_V4, sanitize_json,
)
from lab_v44_112h_audit.mod_report_112h import build_synthesis_report_112h_md  # noqa: E402
from lab_v44_112h_audit.mod_sre_memhigh_and_anomaly import run_mod_sre_memhigh_and_anomaly  # noqa: E402
from lab_v44_112h_audit.mod_v44_leader_stress import run_mod_v44_leader_stress  # noqa: E402
from lab_v44_112h_audit.mod_wave112_liqs_l2a import run_mod_wave112_liqs_l2a  # noqa: E402
from lab_v44_master42h.loader_42h import load_vault_dataset, safe_float, safe_int  # noqa: E402


def _load_json(path: Path) -> dict[str, Any]:
    """Load required UTF-8 JSON object from disk."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object in {path}")
    return data


def _rel_posix(path: Path) -> str:
    """Return deterministic relative POSIX path under REPO_ROOT, else basename."""
    resolved = path.resolve()
    try:
        return resolved.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return resolved.name


def _sha256_file(path: Path) -> str:
    """Return lowercase SHA-256 hex digest of an existing file."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _reconcile_64_portfolios(ds: dict[str, Any]) -> dict[str, Any]:
    """Verify exact i128 E8 zero-drift reconciliation across all 64 portfolios."""
    snaps = list((ds.get("latest_state") or {}).get("snapshots") or ())
    max_snap_drift = max((abs(safe_int(s.get("max_abs_drift_e8"))) for s in snaps), default=0)
    global_drift = abs(safe_int((ds.get("meta") or {}).get("global_max_abs_drift_e8")))
    reg_nonzero = safe_int(ds.get("regime_drift_nonzero"))
    return {
        "portfolios_reconciled": len(snaps),
        "global_max_abs_drift_e8": max(global_drift, max_snap_drift),
        "regime_drift_nonzero_rows": reg_nonzero,
        "exact_e8_64_pass": len(snaps) == 64 and global_drift == 0 and max_snap_drift == 0 and reg_nonzero == 0,
    }


def _build_frozen_digest(
    r1: dict[str, Any], r1_p: Path, r2: dict[str, Any], r2_p: Path,
    m112: dict[str, Any], m112_p: Path, p112: dict[str, Any], p112_p: Path,
    v15: dict[str, Any], v15_p: Path, opt1: dict[str, Any], opt1_p: Path,
    z112: dict[str, Any], z112_p: Path,
) -> dict[str, Any]:
    """Build deterministic compact digest across all 7 frozen 112h runner outputs."""
    r1_sc, r2_ev = r1.get("sample_counts") or {}, r2.get("epistemic_verdict") or {}
    mm, mt = m112.get("meta") or {}, (m112.get("mod_a_health_rss_t0") or {}).get("telemetry_17") or {}
    mf = m112.get("mod_f_synthesis_stats") or {}
    mev, mdm = mf.get("epistemic_verdict") or {}, mf.get("v44_decision_matrix") or {}
    p1 = (p112.get("mod_p1_antistub") or {}).get("antistub_join_and_population") or {}
    p2 = p112.get("mod_p2_prune_emergency") or {}
    p2_l2 = p2.get("l2a_vs_l2b_strict_audit") or {}
    p2_f08 = (p2.get("universe_decomposition_and_scar_lock_f08") or {}).get("verdicts") or {}
    p3_rss = ((p112.get("mod_p3_freeze_dirdrift_delta") or {}).get("longitudinal_delta_base_to_cur") or {}).get("rss_window_audit") or {}
    v15_m, v15_par = v15.get("meta") or {}, v15.get("manual_parity_audit") or {}
    opt_m, opt_inv = opt1.get("meta") or {}, opt1.get("invariants_and_parity") or {}
    opt_inf = (opt1.get("inference_and_verdicts") or {}).get("inference_summary") or {}
    z_m, z_cv = z112.get("meta") or {}, (z112.get("critical_rules_audit") or {}).get("verdict_summary") or {}
    z_liq = (z112.get("sensors_360_audit") or {}).get("blackbox_and_oi_summary") or {}
    return {
        "r1_112h": {
            "relpath": _rel_posix(r1_p), "sha256": _sha256_file(r1_p),
            "raw_bg01": safe_int(r1_sc.get("raw_bg01_16arms")),
            "dedup_n": safe_int(r1_sc.get("dedup_physical_exact")),
            "verdict": (r1.get("verdict") or {}).get("code"),
        },
        "r2_112h": {
            "relpath": _rel_posix(r2_p), "sha256": _sha256_file(r2_p),
            "cycles_count": safe_int((r2.get("meta") or {}).get("cycles_count")),
            "max_abs_t_nw_ex_liq": r2_ev.get("max_abs_t_nw_ex_liq"),
            "cert_passed": r2.get("cert_passed"),
        },
        "master_112h": {
            "relpath": _rel_posix(m112_p), "sha256": _sha256_file(m112_p),
            "stage_label": m112.get("stage_label"), "uptime_h": mm.get("uptime_h"),
            "pulse_seq": safe_int(mm.get("pulse_seq")), "trades_count": safe_int(mm.get("trades_count")),
            "total_open_positions": safe_int(mm.get("total_open_positions")),
            "cycles_global": safe_int((mm.get("cycle_totals") or {}).get("global")),
            "global_max_abs_drift_e8": safe_int(mm.get("global_max_abs_drift_e8")),
            "truncated_tail_lines": safe_int(mm.get("total_truncated_tail_lines")),
            "cert_passed": safe_int(mt.get("passed_count")), "cert_total": safe_int(mt.get("total_checks")),
            "max_abs_t_nw_lag6": mev.get("max_abs_t_nw_lag6"), "max_abs_t_nw_auto": mev.get("max_abs_t_nw_auto"),
            "passing_t_crit": safe_int(mev.get("passing_t_crit_count")),
            "decision_matrix": {k: v.get("status") for k, v in sorted(mdm.items()) if isinstance(v, dict)},
        },
        "pruning_112h": {
            "relpath": _rel_posix(p112_p), "sha256": _sha256_file(p112_p),
            "uptime_h": (p112.get("meta") or {}).get("uptime_h"),
            "antistub_closed": safe_int(p1.get("closed_prune_antistub_cnt")),
            "l2a_count": safe_int((p2_l2.get("L2A") or {}).get("count")),
            "l2b_count": safe_int((p2_l2.get("L2B") or {}).get("count")),
            "f08_status": p2_f08.get("F08_STATUS"),
            "n_eff_physical_waves": safe_int((p2.get("flow_velocity_blackbox_discrimination") or {}).get("n_eff_physical_waves")),
            "rss_window_diagnosis": p3_rss.get("overall_diagnosis"),
        },
        "vault15_112h": {
            "relpath": _rel_posix(v15_p), "sha256": _sha256_file(v15_p),
            "uptime_h": v15_m.get("uptime_h"), "pulse_seq": safe_int(v15_m.get("pulse_seq")),
            "global_max_abs_drift_e8": safe_int(v15_m.get("global_max_abs_drift_e8")),
            "manual_parity_12_of_12": bool(v15_par.get("all_12_exact_zero_diff")),
            "max_abs_t_nw6": safe_float((v15.get("epistemic_verdict") or {}).get("max_abs_t_nw6")),
        },
        "opt1_112h": {
            "relpath": _rel_posix(opt1_p), "sha256": _sha256_file(opt1_p),
            "uptime_h": opt_m.get("uptime_h"), "pulse_seq": safe_int(opt_m.get("pulse_seq")),
            "global_max_abs_drift_e8": safe_int(opt_m.get("global_max_abs_drift_e8")),
            "decomposition_exact": bool((opt1.get("hyb_volcap_audit") or {}).get("decomposition_v2_vs_ref_pure", {}).get("accounting_identity_exact")),
            "all_invariants_pass": bool(opt_inv.get("all_invariants_pass")),
            "max_abs_t_nw6": safe_float(opt_inf.get("max_abs_t_nw6")),
        },
        "zombie_112h": {
            "relpath": _rel_posix(z112_p), "sha256": _sha256_file(z112_p),
            "uptime_h": z_m.get("uptime_h"), "pulse_seq": safe_int(z_m.get("pulse_seq")),
            "global_max_abs_drift_e8": safe_int(z_m.get("global_max_abs_drift_e8")),
            "overall_verdict": z_cv.get("overall_verdict"),
            "rules_passed": safe_int(z_cv.get("rules_passed")),
            "n_eff_liq_waves": safe_int(z_liq.get("n_eff_liq_waves")),
        },
    }


def run_112h_audit_pipeline(
    vault_dir: Path, master_42h_json: Path, master_63h_json: Path, master_88h_json: Path, master_112h_json: Path,
    pruning_63h_json: Path, pruning_88h_json: Path, pruning_112h_json: Path, r1_112h_json: Path, r2_112h_json: Path,
    v15_90h_json: Path, v15_112h_json: Path, opt1_90h_json: Path, opt1_112h_json: Path,
    zombie_92h_json: Path, zombie_112h_json: Path, memstat_112h_txt: Path, memstat_88h_txt: Path | None,
    ls88_json: Path | None, rust_cycle_flush_rs: Path, out_json: Path, out_md: Path | None = None,
) -> tuple[dict[str, Any], str, str | None]:
    """Execute full deterministic 112.44h forensic audit and return (payload, json_sha, md_sha)."""
    ds = load_vault_dataset(vault_dir)
    m42, m63, m88, m112 = _load_json(master_42h_json), _load_json(master_63h_json), _load_json(master_88h_json), _load_json(master_112h_json)
    p63, p88, p112 = _load_json(pruning_63h_json), _load_json(pruning_88h_json), _load_json(pruning_112h_json)
    r1_112, r2_112 = _load_json(r1_112h_json), _load_json(r2_112h_json)
    v15_90, v15_112 = _load_json(v15_90h_json), _load_json(v15_112h_json)
    opt1_90, opt1_112 = _load_json(opt1_90h_json), _load_json(opt1_112h_json)
    z92, z112 = _load_json(zombie_92h_json), _load_json(zombie_112h_json)
    ls88 = _load_json(ls88_json) if (ls88_json is not None and ls88_json.is_file()) else None

    recon = _reconcile_64_portfolios(ds)
    uptime_h_112 = safe_float((ds.get("meta") or {}).get("uptime_h"))
    mod1 = run_mod_wave112_liqs_l2a(ds, m88, m112, p88, p112, z112)
    mod2 = run_mod_sre_memhigh_and_anomaly(ds, vault_dir, memstat_112h_txt, memstat_88h_txt, p112, rust_cycle_flush_rs)
    mod3 = run_mod_v44_leader_stress(ds, m42, m63, m88, m112, p63, p88, p112, v15_90, v15_112, opt1_90, opt1_112, z92, z112, ls88=ls88)

    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION, "epistemic_tag": EPISTEMIC_TAG, "epistemic_labels": list(EPISTEMIC_LABELS),
        "stage_label": STAGE_LABEL_112H, "k_budget_spent": 0, "m_cum_live": M_CUM_LIVE, "t_crit_v4": T_CRIT_V4,
        "official_cut_clt": OFFICIAL_CUT_CLT, "official_cut_hours": OFFICIAL_CUT_HOURS,
        "promotion_forbidden_lt_432h": bool(uptime_h_112 < OFFICIAL_CUT_HOURS), "no_touch_production": NO_TOUCH_PROD_HOST,
        "meta": {
            "run_id": str((ds.get("meta") or {}).get("run_id") or ""),
            "engine_version": str((ds.get("meta") or {}).get("engine_version") or ""),
            "uptime_h_42h": safe_float((m42.get("meta") or {}).get("uptime_h")),
            "uptime_h_63h": safe_float((m63.get("meta") or {}).get("uptime_h")),
            "uptime_h_88h": safe_float((m88.get("meta") or {}).get("uptime_h")),
            "uptime_h_112h": uptime_h_112,
            "pulse_seq_42h": safe_int((m42.get("meta") or {}).get("pulse_seq")),
            "pulse_seq_63h": safe_int((m63.get("meta") or {}).get("pulse_seq")),
            "pulse_seq_88h": safe_int((m88.get("meta") or {}).get("pulse_seq")),
            "pulse_seq_112h": safe_int((ds.get("meta") or {}).get("pulse_seq")),
            "ts_ns_88h": safe_int((m88.get("meta") or {}).get("ts_ns")),
            "ts_ns_112h": safe_int((ds.get("meta") or {}).get("ts_ns")),
            "global_max_abs_drift_e8": recon["global_max_abs_drift_e8"],
            "portfolios_reconciled": recon["portfolios_reconciled"],
            "exact_e8_64_pass": recon["exact_e8_64_pass"],
            "total_truncated_tail_lines": safe_int((ds.get("meta") or {}).get("total_truncated_tail_lines")),
            "corrupt_mid_lines_count": len((ds.get("meta") or {}).get("corrupt_mid_lines") or {}),
        },
        "frozen_runners_digest": _build_frozen_digest(
            r1_112, r1_112h_json, r2_112, r2_112h_json, m112, master_112h_json,
            p112, pruning_112h_json, v15_112, v15_112h_json, opt1_112, opt1_112h_json, z112, zombie_112h_json,
        ),
        "mod_wave112_liqs_l2a": mod1, "mod_sre_memhigh_and_anomaly": mod2, "mod_v44_leader_stress": mod3,
    }
    clean = sanitize_json(payload)
    json_bytes = (json.dumps(clean, indent=2, sort_keys=True, allow_nan=False) + "\n").encode("utf-8")
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_bytes(json_bytes)
    json_sha = hashlib.sha256(json_bytes).hexdigest()

    md_sha: str | None = None
    if out_md is not None:
        md_bytes = build_synthesis_report_112h_md(clean, sha256_hex=json_sha).replace("\r\n", "\n").encode("utf-8")
        if len(md_bytes) > MAX_REPORT_BYTES:
            raise ValueError(f"Synthesis report exceeds 28 KiB cap: {len(md_bytes)} > {MAX_REPORT_BYTES} B")
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_bytes(md_bytes)
        md_sha = hashlib.sha256(md_bytes).hexdigest()
    return clean, json_sha, md_sha


def main(argv: list[str] | None = None) -> int:
    """Parse CLI args, run 112.44h forensic audit, and print canonical SHA-256 digests."""
    dl = REPO_ROOT / "data_local"
    d42, d63, d88 = dl / "audit_v431_42h", dl / "audit_v431_63h", dl / "audit_v431_88h"
    d90, d92, d112 = dl / "audit_v431_90h", dl / "audit_v431_92h", dl / "audit_v431_112h"
    ap = argparse.ArgumentParser(description="VORTEX-ALFA-4.4 112.44h Multi-Agent Forensic Audit Runner")
    defaults = (
        ("--vault-dir", d112 / "vault_v4_168h"),
        ("--master-42h", d42 / "lab_v44_master42h_results.json"),
        ("--master-63h", d63 / "lab_v44_master_63h_results.json"),
        ("--master-88h", d88 / "lab_v44_master_88h_results.json"),
        ("--master-112h", d112 / "lab_v44_master_112h_results.json"),
        ("--pruning-63h", d63 / "lab_v44_pruning_audit_63h_results.json"),
        ("--pruning-88h", d88 / "lab_v44_pruning_audit_88h_results.json"),
        ("--pruning-112h", d112 / "lab_v44_pruning_audit_112h_results.json"),
        ("--r1-112h", d112 / "lab_v44_r1_112h_results.json"),
        ("--r2-112h", d112 / "lab_v44_r2_112h_results.json"),
        ("--v15-90h", d90 / "lab_v44_vault15_simple_90h_results.json"),
        ("--v15-112h", d112 / "lab_v44_vault15_simple_112h_results.json"),
        ("--opt1-90h", d90 / "lab_v44_vault_tier_opt1_90h_results.json"),
        ("--opt1-112h", d112 / "lab_v44_vault_tier_opt1_112h_results.json"),
        ("--zombie-92h", d92 / "lab_v44_zombie_audit_92h_results.json"),
        ("--zombie-112h", d112 / "lab_v44_zombie_audit_112h_results.json"),
        ("--memstat-112h", d112 / "sre_112h_memory_stat.txt"),
        ("--memstat-88h", d88 / "sre_88h_memory_stat.txt"),
        ("--ls88-json", d88 / "vault_v4_168h" / "latest_state.json"),
        ("--rust-cycle-flush", REPO_ROOT / "src" / "application" / "ablation_cycle_flush.rs"),
        ("--out-json", d112 / "lab_v44_112h_audit_results.json"),
        ("--out-md", REPO_ROOT / "DOCS" / "AUDIT_V431_112H_FORENSIC_SYNTHESIS_REPORT.md"),
    )
    for flag, path in defaults:
        ap.add_argument(flag, type=Path, default=path)
    ap.add_argument("--skip-md", action="store_true", help="Write JSON only without building Markdown report")
    args = ap.parse_args(argv)
    clean, json_sha, md_sha = run_112h_audit_pipeline(
        args.vault_dir, args.master_42h, args.master_63h, args.master_88h, args.master_112h,
        args.pruning_63h, args.pruning_88h, args.pruning_112h, args.r1_112h, args.r2_112h,
        args.v15_90h, args.v15_112h, args.opt1_90h, args.opt1_112h, args.zombie_92h, args.zombie_112h,
        args.memstat_112h, args.memstat_88h, args.ls88_json, args.rust_cycle_flush,
        args.out_json, None if args.skip_md else args.out_md,
    )
    meta = clean["meta"]
    print(f"SHA256_JSON={json_sha}")
    if md_sha is not None:
        print(f"SHA256_MD={md_sha}")
    print(
        f"RUN_ID={meta['run_id']} UPTIME_H={meta['uptime_h_112h']} PULSES={meta['pulse_seq_112h']} "
        f"PORTFOLIOS={meta['portfolios_reconciled']} DRIFT={meta['global_max_abs_drift_e8']} "
        f"TRUNC_TAIL={meta['total_truncated_tail_lines']} K={clean['k_budget_spent']} "
        f"PROMO_FORBIDDEN={clean['promotion_forbidden_lt_432h']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
