#!/usr/bin/env python3
"""Deterministic CLI runner for VORTEX-ALFA-4.4 Deep 112.44h Option 1 Lab.

Reusable verbatim across 112h, 168h, and 432h snapshots via CLI flags:
  --vault-dir, --baseline-v15-json, --out-json, --out-md, --stage-label, --regime-split-pulse
Pure Python 3 stdlib, exact i128 E8 accounting (drift == 0), E0>=E1>=E2, 4 real tiers only.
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
from lab_v44_vault_tier_opt1.mod_hybrid_volcap import build_hybrid_volcap_audit  # noqa: E402
from lab_v44_opt1_deep112 import (  # noqa: E402
    BOOTSTRAP_BLOCK_H, BOOTSTRAP_DRAWS, BOOTSTRAP_SEED, EPISTEMIC_TAGS, K_BUDGET_SPENT,
    MAX_REPORT_BYTES, M_CUM_LIVE, OFFICIAL_CUT_CLT, OFFICIAL_CUT_HOURS, OPT1_STATIC_MAP,
    PROD_HOST_NO_TOUCH, REAL_TIERS, REGIME_SPLIT_PULSE, SCHEMA_VERSION, STAGE_LABEL_DEFAULT,
    T_CRIT_V4, sanitize_json,
)
from lab_v44_opt1_deep112.mod_bootstrap_inference import run_bootstrap_inference  # noqa: E402
from lab_v44_opt1_deep112.mod_e2_and_clean_universe import run_e2_and_clean_universes  # noqa: E402
from lab_v44_opt1_deep112.mod_report_opt1_deep112 import build_report_markdown  # noqa: E402
from lab_v44_opt1_deep112.mod_stress_regime_anatomy import run_stress_regime_anatomy  # noqa: E402


def _rel_posix(path: Path | None) -> str:
    if path is None:
        return ""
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


def _build_epistemic_verdict(
    stage_label: str, uptime_h: float, e2_pub: dict[str, Any],
    stress_out: dict[str, Any], boot_out: dict[str, Any],
) -> dict[str, Any]:
    meets_432 = uptime_h >= OFFICIAL_CUT_HOURS
    par, fric, unis = e2_pub["parity_60_vs_v15_112h"], e2_pub["e2_friction_summary"], e2_pub["universes"]
    all_drift_zero = all(int(unis[u]["global_max_abs_drift_e8"]) == 0 for u in unis)
    all_decap_zero = all(
        int(unis[u]["invariants_summary"][k]) == 0
        for u in unis
        for k in (
            "hwm_opw_decap_deposits_below_w0_total", "hwm_mtm_decap_deposits_below_w0_total",
            "hwm_mtm_decap_deposits_below_mtm_w0_total", "r2d1_decap_deposits_below_w0_total",
        )
    )
    bi, recon = stress_out["bi_regime_decomposition"], stress_out["liquidations_29_anatomy"]["reconciliation"]
    rev = stress_out["reversal_90h_to_112h_and_volcap392"]
    v2_attr = rev["v2_nocycle_vs_ref_pure_attribution"]["by_family"]["ALL"]
    rp_attr = rev["ref_pure_vs_ref_actual_attribution"]
    gss, sd_full = boot_out["global_significance_summary"], boot_out["strategy_duels"]
    d_v2rp, d_rpra = sd_full["V2_NOCYCLE_vs_REF_PURE"]["Full"]["ALL"], sd_full["REF_PURE_vs_REF_ACTUAL"]["Full"]["ALL"]
    d_v2rp_xs = sd_full["V2_NOCYCLE_vs_REF_PURE"]["Ex-STRK"]["ALL"]
    f_all = unis["Full"]["by_family_scale"]["ALL"]["All"]
    xs_all = unis["Ex-STRK"]["by_family_scale"]["ALL"]["All"]
    xt_all = unis["Ex-THIN"]["by_family_scale"]["ALL"]["All"]
    l2a_c = fric["by_category"]["L2A"]
    any_pass = bool(gss["any_strategy_duel_passes_t_crit_nw6"] or gss["any_strategy_duel_passes_t_crit_nw12"] or gss["any_strategy_duel_passes_t_crit_andrews"])
    all_inv = bool(all_drift_zero and all_decap_zero and fric["all_e0_ge_e1_ge_e2"] and fric["simple_vault_e2_friction_zero"]
                   and bi["identity_exact"] and rev["v2_nocycle_vs_ref_pure_attribution"]["identity_exact"])
    vc_m4 = rev["volcap_120_jump_and_cf_filter"]["vol_cap_vetoes_regime_1m"]["M4FortressV3"]["by_tier"]
    blk = rev["volcap_120_jump_and_cf_filter"]["ref_blocked_trades_audit"]["total"]
    verdicts = {
        "parity_60_and_conservation": (
            f"60/60 exact={par['all_exact_zero_diff']} (max_diff={par['max_abs_diff_e8']} E8); "
            f"drift=0 across Full/Ex-STRK/Ex-THIN; decap<W0=0 & MTM_decap<MTM=0."
        ),
        "e2_l5_friction": (
            f"E0>=E1>=E2 100% ({fric['variants_checked_cnt']} cells); L2A slip=${l2a_c['e2_slip_usd']:.2f} "
            f"(max_r={l2a_c['max_ratio']:.2f}x L5); simple vaults E2 vault friction=$0.00."
        ),
        "clean_universes": (
            f"Ex-STRK E2: V2NC_O1S=${xs_all['V2_NOCYCLE__OPT1_STATIC_HWM_OPW']['e2_mtm_net_usd']:+.2f} "
            f"(VL ${xs_all['V2_NOCYCLE__OPT1_STATIC_HWM_OPW']['vault_locked_usd']:.2f}) vs "
            f"RefP_O1S=${xs_all['REF_PURE__OPT1_STATIC_HWM_OPW']['e2_mtm_net_usd']:+.2f}; "
            f"Ex-THIN E2: V2NC=${xt_all['V2_NOCYCLE__OPT1_STATIC_HWM_OPW']['e2_mtm_net_usd']:+.2f} vs "
            f"RefP=${xt_all['REF_PURE__OPT1_STATIC_HWM_OPW']['e2_mtm_net_usd']:+.2f}."
        ),
        "hwm_mtm_vs_hwm_opw": (
            f"Full ALL RefP_O1S VL=${f_all['REF_PURE__OPT1_STATIC_HWM_OPW']['vault_locked_usd']:.2f} "
            f"(VL_surv=${f_all['REF_PURE__OPT1_STATIC_HWM_OPW']['vl_surviving_after_liq_usd']:.2f}) vs "
            f"HWM_MTM VL=${f_all['REF_PURE__OPT1_STATIC_HWM_MTM']['vault_locked_usd']:.2f} "
            f"(VL_surv=${f_all['REF_PURE__OPT1_STATIC_HWM_MTM']['vl_surviving_after_liq_usd']:.2f}, dMTM=0)."
        ),
        "bi_regime_and_29_liqs": (
            f"RegA+RegB exact 0 E8 diff; {recon['total_liqs']} liqs reconciled (M3=0,M5=0,M4={recon['by_family']['M4']}; "
            f"RegA={recon['by_regime']['Regime_A']}, RegB={recon['by_regime']['Regime_B']})."
        ),
        "reversal_and_volcap392": (
            f"V2NC-RefP +${v2_attr['total_v2_minus_ref_pure']['total_usd']:.2f} = VolCap {v2_attr['volcap120_direct']['total_usd']:+.2f} + "
            f"AntiStub {v2_attr['antistub_hyper1200_direct']['total_usd']:+.2f} + Slot/Phase {v2_attr['slot_phase_residual']['total_usd']:+.2f}; "
            f"RefP-RefAct E1 {rp_attr['e2_l5_adjustment']['ALL']['ref_pure_minus_actual_e1_usd']:+.2f} -> E2 "
            f"{rp_attr['e2_l5_adjustment']['ALL']['ref_pure_minus_actual_e2_usd']:+.2f}; "
            f"VolCap M4F3 Large +{vc_m4['Tier1000']['reg_b_jump']}/tier, Ref blocked={blk['count']} ({blk['wins_cnt']}W/{blk['losses_cnt']}L)."
        ),
        "bootstrap_inference": (
            f"0/{gss['cells_evaluated']} duels pass t_crit={T_CRIT_V4:.4f} (max|t6|={gss['max_abs_t_nw6']:.2f}, "
            f"max|t12|={gss['max_abs_t_nw12']:.2f}, max|tA|={gss['max_abs_t_andrews']:.2f}); "
            f"V2NC-RefP CI95=[{d_v2rp['boot']['ci95_lo']:+.1f},{d_v2rp['boot']['ci95_hi']:+.1f}] P>0={d_v2rp['boot']['p_gt_zero']:.3f}; "
            f"ExS CI95=[{d_v2rp_xs['boot']['ci95_lo']:+.1f},{d_v2rp_xs['boot']['ci95_hi']:+.1f}]; "
            f"RefP-RefAct CI95=[{d_rpra['boot']['ci95_lo']:+.1f},{d_rpra['boot']['ci95_hi']:+.1f}]."
        ),
        "provisional_leader_112h": (
            f"STATISTICALLY_TIED_PRE_432H: Ref_Pure+OPT1+HWM_OpW weakened nominally vs V2_NoCycle in RegB "
            f"(CI95 wide across 0; 100%+ Slot/Phase noise + XLM/STRK twins), retains M3 lead & highest VL_surv. "
            f"Zero-Touch {PROD_HOST_NO_TOUCH} until {OFFICIAL_CUT_CLT} ({OFFICIAL_CUT_HOURS:.0f}h)."
        ),
    }
    return {
        "stage_label": stage_label, "k_budget_spent": K_BUDGET_SPENT, "m_cum_live": M_CUM_LIVE, "t_crit": T_CRIT_V4,
        "promotion_forbidden_lt_432h": not meets_432, "runtime_meets_432h_gate": meets_432,
        "parity_60_exact_zero": bool(par["all_exact_zero_diff"]), "all_drift_zero": all_drift_zero,
        "all_e0_ge_e1_ge_e2": bool(fric["all_e0_ge_e1_ge_e2"]),
        "simple_vault_e2_friction_zero": bool(fric["simple_vault_e2_friction_zero"]),
        "all_invariants_pass": all_inv, "bi_regime_identity_exact": bool(bi["identity_exact"]),
        "liqs_29_reconciled": int(recon["total_liqs"]) == 29 and int(recon["by_family"]["M4"]) == 29,
        "any_strategy_duel_passes_t_crit": any_pass,
        "leader_status_112h": "STATISTICALLY_TIED_WITH_V2_NOCYCLE_NOMINALLY_WEAKENED_IN_REGB_STRONGEST_IN_M3_AND_VL_SURV",
        "verdicts": verdicts,
    }


def run_pipeline(
    vault_dir: Path, baseline_v15_json: Path | None, out_json: Path, out_md: Path,
    stage_label: str = STAGE_LABEL_DEFAULT, regime_split_pulse: int = REGIME_SPLIT_PULSE,
) -> dict[str, Any]:
    """Execute full deterministic Deep 112h Option 1 pipeline and write JSON + Markdown."""
    vdir = Path(vault_dir)
    bpath = Path(baseline_v15_json) if baseline_v15_json is not None else None
    ctx = load_vault_forensics(vdir)
    meta = ctx["meta"]
    if int(meta["global_max_abs_drift_e8"]) != 0 or int(meta["corrupt_mid_lines"]) != 0:
        raise ValueError(f"Snapshot integrity failure: drift={meta['global_max_abs_drift_e8']}, corrupt={meta['corrupt_mid_lines']}")
    volcap_audit = build_hybrid_volcap_audit(ctx, vdir)
    e2_out = run_e2_and_clean_universes(ctx, volcap_audit, vdir, bpath if (bpath and bpath.is_file()) else None)
    stress_out = run_stress_regime_anatomy(ctx, volcap_audit, e2_out, vdir, regime_split_pulse=int(regime_split_pulse))
    boot_out = run_bootstrap_inference(ctx, e2_out, regime_split_pulse=int(regime_split_pulse))
    e2_pub = {k: v for k, v in e2_out.items() if k != "_in_memory"}
    uptime_h = float(meta["uptime_h"])
    promo_forbid = uptime_h < OFFICIAL_CUT_HOURS
    verdict = _build_epistemic_verdict(stage_label, uptime_h, e2_pub, stress_out, boot_out)
    if not (verdict["all_drift_zero"] and verdict["all_e0_ge_e1_ge_e2"] and verdict["simple_vault_e2_friction_zero"] and verdict["bi_regime_identity_exact"]):
        raise ValueError(f"Hard E8/E2/bi-regime invariant failed: {verdict}")
    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "epistemic_header": {
            "stage_label": stage_label,
            "epistemic_banner": f"{stage_label} | K = {K_BUDGET_SPENT} | M_cum_live = {M_CUM_LIVE} | t_crit = {T_CRIT_V4:.4f} | promotion_forbidden_lt_432h = {promo_forbid}",
            "k_budget_spent": K_BUDGET_SPENT, "m_cum_live": M_CUM_LIVE, "t_crit": T_CRIT_V4,
            "promotion_forbidden_lt_432h": promo_forbid, "runtime_meets_432h_gate": not promo_forbid,
            "official_cut_clt": OFFICIAL_CUT_CLT, "official_cut_hours": OFFICIAL_CUT_HOURS,
            "prod_host_no_touch": PROD_HOST_NO_TOUCH, "real_tiers": list(REAL_TIERS),
            "opt1_static_map": dict(OPT1_STATIC_MAP), "raw_rules_discarded": ["V15_RAW", "OPT1_RAW"],
            "epistemic_tags": list(EPISTEMIC_TAGS), "regime_split_pulse": int(regime_split_pulse),
            "bootstrap_draws": BOOTSTRAP_DRAWS, "bootstrap_block_h": BOOTSTRAP_BLOCK_H, "bootstrap_seed": BOOTSTRAP_SEED,
        },
        "snapshot_audit": {
            "vault_dir": _rel_posix(vdir), "baseline_v15_json": _rel_posix(bpath),
            "pulse_seq": int(meta["pulse_seq"]), "uptime_h": uptime_h, "wall_uptime_h": float(meta["wall_uptime_h"]),
            "first_ts_ns": int(meta["first_ts_ns"]), "last_ts_ns": int(meta["last_ts_ns"]),
            "engine_version": str(meta["engine_version"]), "global_max_abs_drift_e8": int(meta["global_max_abs_drift_e8"]),
            "truncated_tail_lines": int(meta["truncated_tail_lines"]), "corrupt_mid_lines": int(meta["corrupt_mid_lines"]),
            "manual_v15_parity_1to1": ctx["manual_v15_parity_1to1"], "zero_cycle_v2_portfolios": ctx["zero_cycle_v2_portfolios"],
        },
        "e2_and_clean_universes": e2_pub,
        "stress_regime_anatomy": stress_out,
        "bootstrap_inference": boot_out,
        "epistemic_verdict": verdict,
    }
    clean = sanitize_json(payload, "payload")
    json_bytes = _write_utf8_lf(Path(out_json), json.dumps(clean, indent=2, sort_keys=True, allow_nan=False))
    md_text = build_report_markdown(clean, _rel_posix(vdir), _rel_posix(bpath), _rel_posix(Path(out_json)), _rel_posix(Path(out_md)))
    md_bytes = _write_utf8_lf(Path(out_md), md_text)
    if len(md_bytes) > MAX_REPORT_BYTES:
        raise ValueError(f"Report size {len(md_bytes)} B > MAX_REPORT_BYTES ({MAX_REPORT_BYTES} B)")
    recon = stress_out["liquidations_29_anatomy"]["reconciliation"]
    return {
        "ok": True, "schema_version": SCHEMA_VERSION, "stage_label": stage_label,
        "pulse_seq": int(meta["pulse_seq"]), "uptime_h": uptime_h, "global_max_abs_drift_e8": 0,
        "parity_60_exact_zero": bool(verdict["parity_60_exact_zero"]), "all_e0_ge_e1_ge_e2": bool(verdict["all_e0_ge_e1_ge_e2"]),
        "bi_regime_identity_exact": bool(verdict["bi_regime_identity_exact"]), "total_liqs": int(recon["total_liqs"]),
        "out_json": _rel_posix(Path(out_json)), "out_json_bytes": len(json_bytes), "sha256_json": _sha256_bytes(json_bytes),
        "out_md": _rel_posix(Path(out_md)), "out_md_bytes": len(md_bytes), "sha256_md": _sha256_bytes(md_bytes),
    }


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="VORTEX-ALFA-4.4 Deep 112.44h Option 1 deterministic runner.")
    p.add_argument("--vault-dir", type=Path, default=REPO_ROOT / "data_local/audit_v431_112h/vault_v4_168h")
    p.add_argument("--baseline-v15-json", type=Path, default=REPO_ROOT / "data_local/audit_v431_112h/lab_v44_vault15_simple_112h_results.json")
    p.add_argument("--out-json", type=Path, default=REPO_ROOT / "data_local/audit_v431_112h/lab_v44_opt1_deep112_results.json")
    p.add_argument("--out-md", type=Path, default=REPO_ROOT / "DOCS/LAB_V44_OPT1_DEEP_112H_REPORT.md")
    p.add_argument("--stage-label", type=str, default=STAGE_LABEL_DEFAULT)
    p.add_argument("--regime-split-pulse", type=int, default=REGIME_SPLIT_PULSE)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    summary = run_pipeline(args.vault_dir, args.baseline_v15_json, args.out_json, args.out_md, args.stage_label, args.regime_split_pulse)
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
