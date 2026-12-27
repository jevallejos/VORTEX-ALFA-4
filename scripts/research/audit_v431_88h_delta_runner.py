#!/usr/bin/env python3
"""Deterministic CLI runner for VORTEX-ALFA-4.4 88.79h Multi-Agent Forensic Delta Audit.

Integrates frozen 42h/63h/88h outputs with surgical 63h->88h delta modules:
  1. mod_w3_l2a_strk         (Wave 3 L2A STRK, 30m cooldown, M4F3/V3/V4, n_eff, L2B)
  2. mod_m4m_unfreeze_opta   (M4Manual T2000 Cyc 26->28, deconfounding, Option A+ vs V2)
  3. mod_sre_memstat         (cgroup memory.stat anon vs file, MemoryHigh 832 MiB, 168h/432h)
  4. mod_report_88h          (<=28 KiB consolidated synthesis report in DOCS/)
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

from lab_v44_88h_delta import (  # noqa: E402
    EPISTEMIC_TAG,
    MAX_REPORT_BYTES,
    M_CUM_LIVE,
    NO_TOUCH_PROD_HOST,
    OFFICIAL_CUT_CLT,
    OFFICIAL_CUT_HOURS,
    SCHEMA_VERSION,
    STAGE_LABEL_88H,
    T_CRIT_V4,
    sanitize_json,
)
from lab_v44_88h_delta.mod_m4m_unfreeze_opta import run_mod_m4m_unfreeze_opta  # noqa: E402
from lab_v44_88h_delta.mod_sre_memstat import run_mod_sre_memstat  # noqa: E402
from lab_v44_88h_delta.mod_w3_l2a_strk import run_mod_w3_l2a_strk  # noqa: E402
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


def _master_digest(master: dict[str, Any], path: Path) -> dict[str, Any]:
    """Extract compact deterministic summary from a frozen Master 360 JSON."""
    meta = master.get("meta") or {}
    t17 = (master.get("mod_a_health_rss_t0") or {}).get("telemetry_17") or {}
    r1 = master.get("frozen_r1_summary") or {}
    mod_f = master.get("mod_f_synthesis_stats") or {}
    ev = mod_f.get("epistemic_verdict") or {}
    dm = mod_f.get("v44_decision_matrix") or {}
    r3 = master.get("mod_c_universe_strk_l2a") or {}
    pe_tot = (r3.get("prune_emergency_audit") or {}).get("totals") or {}
    return {
        "relpath": _rel_posix(path),
        "sha256": _sha256_file(path),
        "stage_label": master.get("stage_label"),
        "uptime_h": meta.get("uptime_h"),
        "pulse_seq": safe_int(meta.get("pulse_seq")),
        "trades_count": safe_int(meta.get("trades_count")),
        "total_open_positions": safe_int(meta.get("total_open_positions")),
        "cycles_global": safe_int((meta.get("cycle_totals") or {}).get("global")),
        "global_max_abs_drift_e8": safe_int(meta.get("global_max_abs_drift_e8")),
        "truncated_tail_lines": safe_int(meta.get("total_truncated_tail_lines")),
        "cert_passed": safe_int(t17.get("passed_count")),
        "cert_total": safe_int(t17.get("total_checks")),
        "r1_raw_bg01": safe_int((r1.get("sample_counts") or {}).get("raw_bg01_16arms")),
        "r1_dedup_n": safe_int((r1.get("sample_counts") or {}).get("dedup_physical_exact")),
        "r1_verdict": (r1.get("verdict") or {}).get("code"),
        "prune_emergency_total": safe_int(pe_tot.get("count")),
        "max_abs_t_nw_lag6": ev.get("max_abs_t_nw_lag6"),
        "max_abs_t_nw_auto": ev.get("max_abs_t_nw_auto"),
        "passing_t_crit": safe_int(ev.get("passing_t_crit_count")),
        "decision_matrix": {k: v.get("status") for k, v in sorted(dm.items()) if isinstance(v, dict)},
    }


def _pruning_digest(pruning: dict[str, Any], path: Path) -> dict[str, Any]:
    """Extract compact deterministic summary from a frozen Pruning Audit JSON."""
    p1 = pruning.get("mod_p1_antistub") or {}
    p2 = pruning.get("mod_p2_prune_emergency") or {}
    p3 = pruning.get("mod_p3_freeze_dirdrift_delta") or {}
    pop = p1.get("antistub_join_and_population") or {}
    cf1 = (p1.get("counterfactual_market_1m") or {}).get("EOF") or {}
    l2 = p2.get("l2a_vs_l2b_strict_audit") or {}
    f08 = (p2.get("universe_decomposition_and_scar_lock_f08") or {}).get("verdicts") or {}
    bb = p2.get("flow_velocity_blackbox_discrimination") or {}
    rss = (p3.get("longitudinal_delta_base_to_cur") or {}).get("rss_window_audit") or {}
    return {
        "relpath": _rel_posix(path),
        "sha256": _sha256_file(path),
        "uptime_h": (pruning.get("meta") or {}).get("uptime_h"),
        "antistub_closed": safe_int(pop.get("closed_prune_antistub_cnt")),
        "antistub_open_lt15": safe_int(pop.get("open_stubs_lt15_cnt")),
        "antistub_eof_delta_usd": safe_float(cf1.get("delta_real_minus_cf_usd")),
        "l2a_count": safe_int((l2.get("L2A") or {}).get("count")),
        "l2a_e1_usd": safe_float((l2.get("L2A") or {}).get("e1_usd")),
        "l2a_e2_usd": safe_float((l2.get("L2A") or {}).get("e2_usd")),
        "l2a_saved_vs_cf_e1_usd": safe_float((l2.get("L2A") or {}).get("saved_vs_market_cf_e1_usd")),
        "l2b_count": safe_int((l2.get("L2B") or {}).get("count")),
        "l2b_e1_usd": safe_float((l2.get("L2B") or {}).get("e1_usd")),
        "l2b_saved_vs_cf_e1_usd": safe_float((l2.get("L2B") or {}).get("saved_vs_market_cf_e1_usd")),
        "f08_status": f08.get("F08_STATUS"),
        "n_eff_physical_waves": safe_int(bb.get("n_eff_physical_waves")),
        "rss_window_diagnosis": rss.get("overall_diagnosis"),
    }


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


def run_88h_delta_pipeline(
    vault_dir: Path,
    master_42h_json: Path,
    master_63h_json: Path,
    master_88h_json: Path,
    pruning_63h_json: Path,
    pruning_88h_json: Path,
    r1_88h_json: Path,
    r2_88h_json: Path,
    memstat_txt: Path,
    out_json: Path,
    out_md: Path | None = None,
) -> tuple[dict[str, Any], str, str | None]:
    """Execute full deterministic 88.79h delta audit and return (payload, json_sha, md_sha)."""
    ds = load_vault_dataset(vault_dir)
    m42, m63, m88 = _load_json(master_42h_json), _load_json(master_63h_json), _load_json(master_88h_json)
    p63, p88 = _load_json(pruning_63h_json), _load_json(pruning_88h_json)
    r1_88, r2_88 = _load_json(r1_88h_json), _load_json(r2_88h_json)

    recon = _reconcile_64_portfolios(ds)
    uptime_h_88 = safe_float((ds.get("meta") or {}).get("uptime_h"))
    mod_w3 = run_mod_w3_l2a_strk(ds, m63, m88, p88)
    mod_m4m = run_mod_m4m_unfreeze_opta(ds, m63, m88, p88, r1_88)
    mod_sre = run_mod_sre_memstat(ds, memstat_txt, p88)

    r1_sc = r1_88.get("sample_counts") or {}
    r2_ev = r2_88.get("epistemic_verdict") or {}
    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "epistemic_tag": EPISTEMIC_TAG,
        "stage_label": STAGE_LABEL_88H,
        "k_budget_spent": 0,
        "m_cum_live": M_CUM_LIVE,
        "t_crit_v4": T_CRIT_V4,
        "official_cut_clt": OFFICIAL_CUT_CLT,
        "official_cut_hours": OFFICIAL_CUT_HOURS,
        "promotion_forbidden_lt_432h": bool(uptime_h_88 < OFFICIAL_CUT_HOURS),
        "no_touch_production": NO_TOUCH_PROD_HOST,
        "meta": {
            "run_id": str((ds.get("meta") or {}).get("run_id") or ""),
            "engine_version": str((ds.get("meta") or {}).get("engine_version") or ""),
            "uptime_h_42h": (m42.get("meta") or {}).get("uptime_h"),
            "uptime_h_63h": (m63.get("meta") or {}).get("uptime_h"),
            "uptime_h_88h": uptime_h_88,
            "pulse_seq_42h": safe_int((m42.get("meta") or {}).get("pulse_seq")),
            "pulse_seq_63h": safe_int((m63.get("meta") or {}).get("pulse_seq")),
            "pulse_seq_88h": safe_int((ds.get("meta") or {}).get("pulse_seq")),
            "ts_ns_63h": safe_int((m63.get("meta") or {}).get("ts_ns")),
            "ts_ns_88h": safe_int((ds.get("meta") or {}).get("ts_ns")),
            "global_max_abs_drift_e8": recon["global_max_abs_drift_e8"],
            "portfolios_reconciled": recon["portfolios_reconciled"],
            "exact_e8_64_pass": recon["exact_e8_64_pass"],
            "total_truncated_tail_lines": safe_int((ds.get("meta") or {}).get("total_truncated_tail_lines")),
            "corrupt_mid_lines_count": len((ds.get("meta") or {}).get("corrupt_mid_lines") or {}),
        },
        "frozen_runners_digest": {
            "r1_88h": {
                "relpath": _rel_posix(r1_88h_json), "sha256": _sha256_file(r1_88h_json),
                "raw_bg01": safe_int(r1_sc.get("raw_bg01_16arms")),
                "dedup_n": safe_int(r1_sc.get("dedup_physical_exact")),
                "verdict": (r1_88.get("verdict") or {}).get("code"),
            },
            "r2_88h": {
                "relpath": _rel_posix(r2_88h_json), "sha256": _sha256_file(r2_88h_json),
                "cycles_count": safe_int((r2_88.get("meta") or {}).get("cycles_count")),
                "max_abs_t_nw_ex_liq": r2_ev.get("max_abs_t_nw_ex_liq"),
                "cert_passed": r2_88.get("cert_passed"),
            },
            "master_42h": _master_digest(m42, master_42h_json),
            "master_63h": _master_digest(m63, master_63h_json),
            "master_88h": _master_digest(m88, master_88h_json),
            "pruning_63h": _pruning_digest(p63, pruning_63h_json),
            "pruning_88h": _pruning_digest(p88, pruning_88h_json),
        },
        "mod_w3_l2a_strk": mod_w3,
        "mod_m4m_unfreeze_opta": mod_m4m,
        "mod_sre_memstat": mod_sre,
    }
    clean = sanitize_json(payload)
    json_bytes = (json.dumps(clean, indent=2, sort_keys=True, allow_nan=False) + "\n").encode("utf-8")
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_bytes(json_bytes)
    json_sha = hashlib.sha256(json_bytes).hexdigest()

    md_sha: str | None = None
    if out_md is not None:
        from lab_v44_88h_delta.mod_report_88h import build_synthesis_report_88h_md  # noqa: E402

        md_text = build_synthesis_report_88h_md(clean, sha256_hex=json_sha)
        md_bytes = md_text.replace("\r\n", "\n").encode("utf-8")
        if len(md_bytes) > MAX_REPORT_BYTES:
            raise ValueError(f"Synthesis report exceeds 28 KiB cap: {len(md_bytes)} > {MAX_REPORT_BYTES} B")
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_bytes(md_bytes)
        md_sha = hashlib.sha256(md_bytes).hexdigest()

    return clean, json_sha, md_sha


def main(argv: list[str] | None = None) -> int:
    """Parse CLI args, execute 88.79h delta audit, and print deterministic hashes."""
    d88 = REPO_ROOT / "data_local" / "audit_v431_88h"
    d63 = REPO_ROOT / "data_local" / "audit_v431_63h"
    d42 = REPO_ROOT / "data_local" / "audit_v431_42h"
    ap = argparse.ArgumentParser(description="VORTEX-ALFA-4.4 88.79h Multi-Agent Forensic Delta Runner")
    ap.add_argument("--vault-dir", type=Path, default=d88 / "vault_v4_168h")
    ap.add_argument("--master-42h", type=Path, default=d42 / "lab_v44_master42h_results.json")
    ap.add_argument("--master-63h", type=Path, default=d63 / "lab_v44_master_63h_results.json")
    ap.add_argument("--master-88h", type=Path, default=d88 / "lab_v44_master_88h_results.json")
    ap.add_argument("--pruning-63h", type=Path, default=d63 / "lab_v44_pruning_audit_63h_results.json")
    ap.add_argument("--pruning-88h", type=Path, default=d88 / "lab_v44_pruning_audit_88h_results.json")
    ap.add_argument("--r1-88h", type=Path, default=d88 / "lab_v44_r1_88h_results.json")
    ap.add_argument("--r2-88h", type=Path, default=d88 / "lab_v44_r2_88h_results.json")
    ap.add_argument("--memstat-txt", type=Path, default=d88 / "sre_88h_memory_stat.txt")
    ap.add_argument("--out-json", type=Path, default=d88 / "lab_v44_88h_delta_results.json")
    ap.add_argument("--out-md", type=Path, default=REPO_ROOT / "DOCS" / "AUDIT_V431_88H_FORENSIC_SYNTHESIS_REPORT.md")
    ap.add_argument("--skip-md", action="store_true", help="Write JSON only without building Markdown report")
    args = ap.parse_args(argv)
    clean, json_sha, md_sha = run_88h_delta_pipeline(
        args.vault_dir, args.master_42h, args.master_63h, args.master_88h,
        args.pruning_63h, args.pruning_88h, args.r1_88h, args.r2_88h,
        args.memstat_txt, args.out_json, None if args.skip_md else args.out_md,
    )
    meta = clean["meta"]
    print(f"SHA256_JSON={json_sha}")
    if md_sha is not None:
        print(f"SHA256_MD={md_sha}")
    print(
        f"RUN_ID={meta['run_id']} UPTIME_H={meta['uptime_h_88h']} PULSES={meta['pulse_seq_88h']} "
        f"PORTFOLIOS={meta['portfolios_reconciled']} DRIFT={meta['global_max_abs_drift_e8']} "
        f"TRUNC_TAIL={meta['total_truncated_tail_lines']} K={clean['k_budget_spent']} "
        f"PROMO_FORBIDDEN={clean['promotion_forbidden_lt_432h']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
