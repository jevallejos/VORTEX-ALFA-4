#!/usr/bin/env python3
"""Deterministic CLI runner for VORTEX-ALFA-4.4 188h Year-End 2026 Forensic Audit (K = 0).

Integrates all 6 frozen 188h runner outputs (R1, R2, Master, Vault15, Option 1 Deep, M3/M5 Defenses)
with the 3 Wave 1 modules and renders the deterministic <= 28 KiB Markdown report.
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

from lab_v44_188h_ye2026 import (  # noqa: E402
    DEFAULT_PATHS, EPISTEMIC_BANNER, EPISTEMIC_TAGS, K_BUDGET_SPENT, MAX_REPORT_BYTES,
    M_CUM_LIVE, NO_TOUCH_PROD_HOST, OFFICIAL_CUT_CLT, OFFICIAL_CUT_HOURS, REAL_TIERS,
    REGIME_SPLIT_PULSE, SCHEMA_VERSION, SRE_CHECK_HOURS, STAGE_LABEL_188H, T_CRIT_V4,
    sanitize_json,
)
from lab_v44_188h_ye2026.mod_ye2026_delta_and_uniusdt import run_mod_ye2026_delta_and_uniusdt  # noqa: E402
from lab_v44_188h_ye2026.mod_ye2026_pruning_and_leaders import run_mod_ye2026_pruning_and_leaders  # noqa: E402
from lab_v44_188h_ye2026.mod_ye2026_report import build_ye2026_forensic_report_md  # noqa: E402
from lab_v44_188h_ye2026.mod_ye2026_universe_and_sre import run_mod_ye2026_universe_and_sre  # noqa: E402


def _load_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object in {path}")
    return data


def _rel_posix(path: Path) -> str:
    resolved = path.resolve()
    try:
        return resolved.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return resolved.name


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_utf8_lf(path: Path, text: str) -> bytes:
    norm = text.replace("\r\n", "\n").replace("\r", "\n")
    if not norm.endswith("\n"):
        norm += "\n"
    raw = norm.encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return raw


def _opt_existing(path: Path | None) -> Path | None:
    return path if (path is not None and path.is_file()) else None


def _build_frozen_6runners_digest(
    r1_path: Path, r2_path: Path, master_path: Path, v15_path: Path, opt1_path: Path, m3m5_path: Path,
    ls_pulse: int, ls_uptime_h: float,
) -> dict[str, Any]:
    r1, r2, mst = _load_json(r1_path), _load_json(r2_path), _load_json(master_path)
    v15, opt1, m3m5 = _load_json(v15_path), _load_json(opt1_path), _load_json(m3m5_path)
    r1_m, r2_m, mst_m = r1.get("meta") or {}, r2.get("meta") or {}, mst.get("meta") or {}
    mst_cert = (mst.get("mod_a_health_rss_t0") or {}).get("telemetry_17") or {}
    mst_ev = (mst.get("mod_f_synthesis_stats") or {}).get("epistemic_verdict") or {}
    v15_sa, v15_ev = v15.get("snapshot_audit") or {}, (v15.get("benchmarks_and_stats") or {}).get("epistemic_verdict") or {}
    v15_par = v15_sa.get("manual_v15_parity_1to1") or {}
    o1_sa, o1_ev = opt1.get("snapshot_audit") or {}, opt1.get("epistemic_verdict") or {}
    o1_gss = (opt1.get("bootstrap_inference") or {}).get("global_significance_summary") or {}
    o1_recon = (((opt1.get("stress_regime_anatomy") or {}).get("liquidations_29_anatomy") or {}).get("reconciliation") or {})
    m_meta, m_st, m_bd = m3m5.get("ledger_meta") or {}, (m3m5.get("stats") or {}).get("summary") or {}, m3m5.get("breakeven_decay") or {}
    return {
        "r1_188h": {
            "relpath": _rel_posix(r1_path), "sha256": _sha256_file(r1_path),
            "pulse_seq": int(r1_m.get("pulse_seq") or ls_pulse), "uptime_h": round(float(r1_m.get("uptime_h") or ls_uptime_h), 4),
            "global_max_abs_drift_e8": int(r1_m.get("global_max_abs_drift_e8") or 0),
            "verdict_code": str(((r1.get("mod_d") or {}).get("verdict") or {}).get("code") or ""),
        },
        "r2_188h": {
            "relpath": _rel_posix(r2_path), "sha256": _sha256_file(r2_path),
            "pulse_seq": int(r2_m.get("pulse_seq") or ls_pulse), "uptime_h": round(float(r2_m.get("uptime_h") or ls_uptime_h), 4),
            "global_max_abs_drift_e8": int(r2_m.get("global_max_abs_drift_e8") or 0),
            "cycles_global": int((r2_m.get("cycle_totals") or {}).get("global") or 0),
        },
        "master_188h": {
            "relpath": _rel_posix(master_path), "sha256": _sha256_file(master_path),
            "pulse_seq": int(mst_m.get("pulse_seq") or ls_pulse), "uptime_h": round(float(mst_m.get("uptime_h") or ls_uptime_h), 4),
            "global_max_abs_drift_e8": int(mst_m.get("global_max_abs_drift_e8") or 0),
            "cert_17_of_17": int(mst_cert.get("passed_count") or 0) == 17 and int(mst_cert.get("total_checks") or 0) == 17,
            "max_abs_t_nw6": round(float(mst_ev.get("max_abs_t_nw_lag6") or 0.0), 4),
        },
        "v15_188h": {
            "relpath": _rel_posix(v15_path), "sha256": _sha256_file(v15_path),
            "pulse_seq": int(v15_sa.get("pulse_seq") or ls_pulse), "uptime_h": round(float(v15_sa.get("uptime_h") or ls_uptime_h), 4),
            "global_max_abs_drift_e8": max(int(v15_sa.get("global_max_abs_drift_e8") or 0), int((v15.get("simulations_e8") or {}).get("global_max_abs_drift_e8") or 0)),
            "manual_reserve_max_abs_diff_e8": int(v15_par.get("max_abs_diff_e8") or 0),
            "manual_parity_12_of_12": bool(v15_par.get("all_12_exact_zero_diff")),
            "max_abs_t_nw6": round(float(v15_ev.get("max_abs_t_nw6") or 0.0), 4),
        },
        "opt1_188h": {
            "relpath": _rel_posix(opt1_path), "sha256": _sha256_file(opt1_path),
            "pulse_seq": int(o1_sa.get("pulse_seq") or ls_pulse), "uptime_h": round(float(o1_sa.get("uptime_h") or ls_uptime_h), 4),
            "global_max_abs_drift_e8": int(o1_sa.get("global_max_abs_drift_e8") or 0),
            "parity_60_exact_zero": bool(o1_ev.get("parity_60_exact_zero")),
            "all_e0_ge_e1_ge_e2": bool(o1_ev.get("all_e0_ge_e1_ge_e2")),
            "total_liqs": int(o1_recon.get("total_liqs") or 0),
            "cells_evaluated": int(o1_gss.get("cells_evaluated") or 288),
            "passing_t_crit": 1 if bool(o1_ev.get("any_strategy_duel_passes_t_crit")) else 0,
            "max_abs_t_nw6": round(float(o1_gss.get("max_abs_t_nw6") or 0.0), 4),
        },
        "m3m5_188h": {
            "relpath": _rel_posix(m3m5_path), "sha256": _sha256_file(m3m5_path),
            "pulse_seq": int(m_meta.get("pulse_seq") or ls_pulse), "uptime_h": round(float(m_meta.get("uptime_h") or ls_uptime_h), 4),
            "global_max_abs_drift_e8": max(int(m_meta.get("global_max_abs_drift_e8") or 0), int(m_bd.get("global_max_abs_drift_e8") or 0)),
            "corrupt_mid": int(m_meta.get("corrupt_mid_total") or 0),
            "m4_excluded": int(m_meta.get("m4_rows_excluded_assertion") or 0),
            "passing_t_crit": 1 if bool(m_st.get("any_passes_t_crit_344") or m_st.get("any_passes_t_crit_adj_347")) else 0,
            "max_abs_t_nw6": round(float(m_st.get("max_abs_t_nw6") or 0.0), 4),
        },
    }


def _reconcile_latest_state(vault_dir: Path) -> dict[str, Any]:
    ls = _load_json(vault_dir / "latest_state.json")
    snaps = list(ls.get("snapshots") or ())
    max_snap_drift = max((abs(int(s.get("max_abs_drift_e8") or 0)) for s in snaps), default=0)
    ls_drift, uptime_secs = abs(int(ls.get("global_max_abs_drift_e8") or 0)), int(ls.get("uptime_secs") or 0)
    return {
        "run_id": str(ls.get("run_id") or ""), "engine_version": str(ls.get("engine_version") or ""),
        "pulse_seq": int(ls.get("pulse_seq") or 0), "uptime_secs": uptime_secs,
        "uptime_h": round(uptime_secs / 3600.0, 4), "portfolios_reconciled": len(snaps),
        "ls_drift_e8": max(ls_drift, max_snap_drift),
    }


def run_188h_ye2026_pipeline(
    *, vault_dir: Path, sre_file: Path, out_json: Path, out_md: Path | None,
    r1_json: Path, r2_json: Path, master_json: Path, v15_json: Path, opt1_json: Path, m3m5_json: Path,
    vault_177h_ls: Path | None, vault_165h_ls: Path | None,
    sre_177h: Path | None, sre_165h: Path | None, sre_137h: Path | None, sre_115h: Path | None, sre_112h: Path | None,
) -> tuple[dict[str, Any], str, str | None]:
    """Execute full deterministic 188h Year-End 2026 audit pipeline and write JSON + MD."""
    ls_meta = _reconcile_latest_state(vault_dir)
    uptime_h, pulse_seq = float(ls_meta["uptime_h"]), int(ls_meta["pulse_seq"])
    mod1 = run_mod_ye2026_delta_and_uniusdt(
        vault_dir, opt1_json, vault_177h_ls=_opt_existing(vault_177h_ls), vault_165h_ls=_opt_existing(vault_165h_ls),
    )
    mod2 = run_mod_ye2026_pruning_and_leaders(
        vault_dir, r1_json, r2_json, master_json, v15_json, opt1_json, m3m5_json,
        vault_177h_ls=_opt_existing(vault_177h_ls),
    )
    mod3 = run_mod_ye2026_universe_and_sre(
        vault_dir, sre_file,
        sre_177h_path=_opt_existing(sre_177h), sre_165h_path=_opt_existing(sre_165h),
        sre_137h_path=_opt_existing(sre_137h), sre_115h_path=_opt_existing(sre_115h),
        sre_112h_path=_opt_existing(sre_112h),
    )
    digest = _build_frozen_6runners_digest(r1_json, r2_json, master_json, v15_json, opt1_json, m3m5_json, pulse_seq, uptime_h)

    m1_rec = mod1.get("reconciliation") or {}
    m2_int = (mod2.get("core_cap4_188h") or {}).get("integrity") or {}
    m3_int = mod3.get("integrity") or {}
    global_drift = max(
        int(ls_meta["ls_drift_e8"]), int(m1_rec.get("drift_e8") or 0), int(m1_rec.get("conservation_max_abs_err_e8") or 0),
        int(m2_int.get("drift_e8") or 0), int(m3_int.get("drift_e8") or 0),
        *(int(digest[k]["global_max_abs_drift_e8"]) for k in digest),
    )
    trunc_tail = max(int(m1_rec.get("truncated_tail_lines") or 0), int(m2_int.get("truncated_tail_lines") or 0), int(m3_int.get("truncated_tail_lines") or 0))
    corrupt_mid = max(int(m1_rec.get("corrupt_mid_lines") or 0), int(m2_int.get("corrupt_mid") or 0), int(m3_int.get("corrupt_mid") or 0), int(digest["m3m5_188h"]["corrupt_mid"]))
    ports_n = int(ls_meta["portfolios_reconciled"])
    if global_drift != 0 or corrupt_mid != 0 or ports_n != 64:
        raise ValueError(f"Integrity failure: ports={ports_n}, drift={global_drift}, corrupt_mid={corrupt_mid}")

    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION, "stage_label": STAGE_LABEL_188H, "epistemic_banner": EPISTEMIC_BANNER,
        "epistemic_tags": list(EPISTEMIC_TAGS), "k_budget_spent": K_BUDGET_SPENT, "m_cum_live": M_CUM_LIVE,
        "t_crit_v4": T_CRIT_V4, "promotion_forbidden_lt_432h": bool(uptime_h < OFFICIAL_CUT_HOURS),
        "official_cut_clt": OFFICIAL_CUT_CLT, "official_cut_hours": OFFICIAL_CUT_HOURS, "sre_check_hours": SRE_CHECK_HOURS,
        "no_touch_production": NO_TOUCH_PROD_HOST, "real_tiers": list(REAL_TIERS), "regime_split_pulse": REGIME_SPLIT_PULSE,
        "meta": {
            "run_id": ls_meta["run_id"], "engine_version": ls_meta["engine_version"],
            "pulse_seq": pulse_seq, "uptime_secs": int(ls_meta["uptime_secs"]),
            "uptime_h": uptime_h, "portfolios_reconciled": ports_n, "global_max_abs_drift_e8": global_drift,
            "exact_e8_64_pass": ports_n == 64 and global_drift == 0 and corrupt_mid == 0,
            "truncated_tail_lines": trunc_tail, "corrupt_mid_lines": corrupt_mid,
        },
        "frozen_6runners_digest": digest,
        "mod_ye2026_delta_and_uniusdt": mod1,
        "mod_ye2026_pruning_and_leaders": mod2,
        "mod_ye2026_universe_and_sre": mod3,
    }
    clean = sanitize_json(payload, "payload")
    json_bytes = _write_utf8_lf(out_json, json.dumps(clean, indent=2, sort_keys=True, allow_nan=False))
    json_sha = hashlib.sha256(json_bytes).hexdigest()

    md_sha: str | None = None
    if out_md is not None:
        md_bytes = _write_utf8_lf(out_md, build_ye2026_forensic_report_md(clean, sha256_json=json_sha))
        if len(md_bytes) > MAX_REPORT_BYTES:
            raise ValueError(f"Report exceeds 28 KiB cap: {len(md_bytes)} > {MAX_REPORT_BYTES} B")
        md_sha = hashlib.sha256(md_bytes).hexdigest()
    return clean, json_sha, md_sha


def build_arg_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="VORTEX-ALFA-4.4 188h Year-End 2026 Forensic Audit Runner")
    defaults = (
        ("--vault-dir", REPO_ROOT / DEFAULT_PATHS["vault_188h"]),
        ("--sre-file", REPO_ROOT / DEFAULT_PATHS["sre_188h"]),
        ("--out-json", REPO_ROOT / "data_local/audit_v431_188h/audit_v431_188h_ye2026_results.json"),
        ("--out-md", REPO_ROOT / "DOCS/AUDIT_V431_188H_YE2026_FORENSIC_SYNTHESIS_REPORT.md"),
        ("--r1-json", REPO_ROOT / DEFAULT_PATHS["r1_188h"]),
        ("--r2-json", REPO_ROOT / DEFAULT_PATHS["r2_188h"]),
        ("--master-json", REPO_ROOT / DEFAULT_PATHS["master_188h"]),
        ("--v15-json", REPO_ROOT / DEFAULT_PATHS["v15_188h"]),
        ("--opt1-json", REPO_ROOT / DEFAULT_PATHS["opt1_188h"]),
        ("--m3m5-json", REPO_ROOT / DEFAULT_PATHS["m3m5_188h"]),
        ("--vault-177h-ls", REPO_ROOT / DEFAULT_PATHS["vault_177h_ls"]),
        ("--vault-165h-ls", REPO_ROOT / DEFAULT_PATHS["vault_165h_ls"]),
        ("--sre-177h", REPO_ROOT / DEFAULT_PATHS["sre_177h"]),
        ("--sre-165h", REPO_ROOT / DEFAULT_PATHS["sre_165h"]),
        ("--sre-137h", REPO_ROOT / DEFAULT_PATHS["sre_137h"]),
        ("--sre-115h", REPO_ROOT / DEFAULT_PATHS["sre_115h"]),
        ("--sre-112h", REPO_ROOT / DEFAULT_PATHS["sre_112h"]),
    )
    for flag, path in defaults:
        ap.add_argument(flag, type=Path, default=path)
    ap.add_argument("--skip-md", action="store_true", help="Write JSON only without building Markdown report")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    clean, json_sha, md_sha = run_188h_ye2026_pipeline(
        vault_dir=args.vault_dir, sre_file=args.sre_file, out_json=args.out_json, out_md=None if args.skip_md else args.out_md,
        r1_json=args.r1_json, r2_json=args.r2_json, master_json=args.master_json,
        v15_json=args.v15_json, opt1_json=args.opt1_json, m3m5_json=args.m3m5_json,
        vault_177h_ls=args.vault_177h_ls, vault_165h_ls=args.vault_165h_ls,
        sre_177h=args.sre_177h, sre_165h=args.sre_165h, sre_137h=args.sre_137h,
        sre_115h=args.sre_115h, sre_112h=args.sre_112h,
    )
    meta = clean["meta"]
    print(f"SHA256_JSON={json_sha}")
    if md_sha is not None:
        print(f"SHA256_MD={md_sha}")
    print(
        f"RUN_ID={meta['run_id']} UPTIME_H={meta['uptime_h']} PULSES={meta['pulse_seq']} "
        f"PORTFOLIOS={meta['portfolios_reconciled']} DRIFT={meta['global_max_abs_drift_e8']} "
        f"TRUNC_TAIL={meta['truncated_tail_lines']} CORRUPT_MID={meta['corrupt_mid_lines']} "
        f"K={clean['k_budget_spent']} PROMO_FORBIDDEN={clean['promotion_forbidden_lt_432h']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
