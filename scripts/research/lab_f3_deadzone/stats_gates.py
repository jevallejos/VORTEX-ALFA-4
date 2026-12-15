"""Paired HAC/Bootstrap statistics, post-hoc LOSO, and G1-G5 promotion gates for Lab Express F3."""

from __future__ import annotations

import pathlib
import sys
from typing import Any

_RESEARCH_DIR = pathlib.Path(__file__).resolve().parent.parent
if str(_RESEARCH_DIR) not in sys.path:
    sys.path.insert(0, str(_RESEARCH_DIR))

import lab_v42_v3_fortress_lab2 as lab2  # noqa: E402

if __package__:
    from . import BLIND_KEY, COMBINED_KEY, DISJOINT_4_SEGMENTS, K_LAB_F3, M_CUM_F3, M_CUM_PREV
else:
    from lab_f3_deadzone import BLIND_KEY, COMBINED_KEY, DISJOINT_4_SEGMENTS, K_LAB_F3, M_CUM_F3, M_CUM_PREV  # noqa: E402


E8: int = int(lab2.E8)
T_CRIT_388: float = float(lab2.t_crit_holm(M_CUM_F3))
BOOT_SEED: int = int(lab2.BOOT_SEED)
BOOT_REPS: int = int(lab2.BOOT_REPS)

_C0_ARM = "C0_V1_HYPER"
_C1_ARM = "C1_F3_LIVE_A24"
_V41_FULL_SEGMENTS: tuple[str, ...] = ("V3_ONLY", "V40_38H", "V41_EOF_42H")
_SYM0_SLUG = str(lab2.DIAG_LOSO_SYMS[0][:-4])
_LOSO_EX_SYM0_KEY = f"LOSO_Ex_{_SYM0_SLUG}"
_EX_SYM0_USD_KEY = f"ex_{_SYM0_SLUG.lower()}_dmtm_vs_c1_usd"


def _rec_net_e8(rec: dict[str, Any] | None) -> int:
    if rec is None:
        return 0
    if ("net_e8" in rec and rec["net_e8"] is not None) or ("net_usd" in rec and rec["net_usd"] is not None):
        return lab2._e8_val(rec, "net_e8", "net_usd")
    return lab2._e8_val(rec, "real_e8", "real_usd") + lab2._e8_val(rec, "open_e8", "open_usd")


def _cut_dmtm(
    cut: dict[str, Any], bench_tag: str, cand_recs: list[dict[str, Any]], bench_recs: list[dict[str, Any]]
) -> tuple[int, float]:
    e8_key, usd_key = f"d_mtm_vs_{bench_tag}_e8", f"d_mtm_vs_{bench_tag}_usd"
    if e8_key in cut and cut[e8_key] is not None:
        val_e8 = int(cut[e8_key])
    else:
        val_e8 = sum(_rec_net_e8(r) for r in cand_recs) - sum(_rec_net_e8(r) for r in bench_recs)
    val_usd = float(cut[usd_key]) if usd_key in cut and cut[usd_key] is not None else float(val_e8) / float(E8)
    return val_e8, val_usd


def compute_paired_stats_f3(
    cand_recs: list[dict[str, Any]],
    bench_recs: list[dict[str, Any]],
    seed: int = BOOT_SEED,
    reps: int = BOOT_REPS,
    boot_cache_entry: tuple[Any, ...] | None = None,
) -> dict[str, Any]:
    """Compute paired (symbol, hour_bucket) bootstrap CI & Newey-West HAC t with M_cum=388."""
    res = lab2.compute_paired_stats_vs_bench(
        cand_recs, bench_recs, boot_cache_entry=boot_cache_entry, seed=seed, reps=reps
    )
    res["t_crit_388"] = T_CRIT_388
    res["passes_t_crit_388"] = float(res["t_nw"]) >= T_CRIT_388
    return res


def compute_loso_f3(cand_recs: list[dict[str, Any]], bench_recs: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute post-hoc LOSO summary plus per-symbol dMTM and worst-symbol exclusion."""
    res = lab2.summarize_posthoc_loso_vs_bench(cand_recs, bench_recs)
    cand_sym_e8: dict[str, int] = {}
    bench_sym_e8: dict[str, int] = {}
    for rec in cand_recs:
        sym = str(rec["symbol"])
        cand_sym_e8[sym] = cand_sym_e8.get(sym, 0) + _rec_net_e8(rec)
    for rec in bench_recs:
        sym = str(rec["symbol"])
        bench_sym_e8[sym] = bench_sym_e8.get(sym, 0) + _rec_net_e8(rec)

    all_syms = sorted(set(cand_sym_e8) | set(bench_sym_e8))
    sym_dmtm_e8 = {sym: cand_sym_e8.get(sym, 0) - bench_sym_e8.get(sym, 0) for sym in all_syms}
    total_dmtm_e8 = sum(sym_dmtm_e8.values())
    total_dmtm_usd = float(total_dmtm_e8) / float(E8)

    if sym_dmtm_e8:
        sorted_syms = sorted(all_syms, key=lambda sym: (sym_dmtm_e8[sym], sym))
        worst_sym = sorted_syms[0]
        worst_sym_e8 = sym_dmtm_e8[worst_sym]
        worst_sym_dmtm_usd = float(worst_sym_e8) / float(E8)
        ex_worst_sym_dmtm_usd = float(total_dmtm_e8 - worst_sym_e8) / float(E8)
        sym_dmtm_usd = {sym: float(sym_dmtm_e8[sym]) / float(E8) for sym in sorted_syms}
    else:
        worst_sym, worst_sym_dmtm_usd, ex_worst_sym_dmtm_usd, sym_dmtm_usd = "NONE", 0.0, 0.0, {}

    res["total_dmtm_usd"] = total_dmtm_usd
    res["worst_sym"] = worst_sym
    res["worst_sym_dmtm_usd"] = worst_sym_dmtm_usd
    res["ex_worst_sym_dmtm_usd"] = ex_worst_sym_dmtm_usd
    res["sym_dmtm_usd"] = sym_dmtm_usd
    return res


def evaluate_gates_g1_g5(
    arm_name: str, eval_res: dict[str, Any], loso_vs_c1: dict[str, Any]
) -> dict[str, Any]:
    """Evaluate promotion gates G1..G5 strictly under direct counterfactual on primary friction."""
    meta = eval_res["meta"]
    pf = str(meta["primary_friction"])
    comb_key = str(meta.get("combined_key", COMBINED_KEY))
    blind_key = str(meta.get("blind_key", BLIND_KEY))
    disjoint_segs = tuple(meta.get("disjoint_4_segments") or DISJOINT_4_SEGMENTS)

    c0_v42 = eval_res["arms"][_C0_ARM]["views"]["fixed_clip"]["frictions"][pf]["cuts"]["V42_4H"]
    c1_v42 = eval_res["arms"][_C1_ARM]["views"]["fixed_clip"]["frictions"][pf]["cuts"]["V42_4H"]
    arm_fc = eval_res["arms"][arm_name]["views"]["fixed_clip"]["frictions"][pf]["cuts"]
    arm_cp = eval_res["arms"][arm_name]["views"]["compounded"]["frictions"][pf]["cuts"]
    comb_fc, comb_cp, blind_fc, v42_fc = arm_fc[comb_key], arm_cp[comb_key], arm_fc[blind_key], arm_fc["V42_4H"]

    comb_fc_c0_e8, comb_cp_c0_e8 = int(comb_fc["d_mtm_vs_c0_e8"]), int(comb_cp["d_mtm_vs_c0_e8"])
    comb_fc_c1_e8, comb_cp_c1_e8 = int(comb_fc["d_mtm_vs_c1_e8"]), int(comb_cp["d_mtm_vs_c1_e8"])
    g1 = comb_fc_c0_e8 > 0 and comb_cp_c0_e8 > 0 and comb_fc_c1_e8 > 0 and comb_cp_c1_e8 > 0

    blind_fc_c1_e8 = int(blind_fc["d_mtm_vs_c1_e8"])
    v42_liqs, c1_v42_liqs, c0_v42_liqs = int(v42_fc["liqs"]), int(c1_v42["liqs"]), int(c0_v42["liqs"])
    g2 = blind_fc_c1_e8 >= 0 and v42_liqs < c1_v42_liqs

    tp_sac_vs_c0, tp_sac_vs_c1 = float(comb_fc["tp_sac_pct_vs_c0"]), float(comb_fc["tp_sac_pct_vs_c1"])
    g3 = tp_sac_vs_c0 <= 6.0 and tp_sac_vs_c1 <= 4.0

    ex_sym0_dmtm_vs_c1 = float(loso_vs_c1[_LOSO_EX_SYM0_KEY]["d_mtm_usd"])
    seg_details_vs_c1: dict[str, dict[str, Any]] = {}
    seg_wins = 0
    for sk in disjoint_segs:
        seg_cut = arm_fc[sk]
        d_e8 = int(seg_cut["d_mtm_vs_c1_e8"])
        d_usd = float(seg_cut.get("d_mtm_vs_c1_usd", float(d_e8) / float(E8)))
        win = d_e8 > 0
        seg_wins += int(win)
        seg_details_vs_c1[sk] = {"d_mtm_vs_c1_e8": d_e8, "d_mtm_vs_c1_usd": d_usd, "win": win}
    blind_wins = blind_fc_c1_e8 > 0
    seg_wins_v41_full = sum(
        1 for sk in _V41_FULL_SEGMENTS if sk in arm_fc and int(arm_fc[sk]["d_mtm_vs_c1_e8"]) > 0
    )
    g4 = (ex_sym0_dmtm_vs_c1 >= -5.0) and (seg_wins >= 3) and blind_wins

    invariants = eval_res["invariants"]
    drift_zero_all = bool(invariants["drift_zero_all"])
    lookahead_total = int(invariants["lookahead_violations_total"])
    g5 = drift_zero_all and lookahead_total == 0

    return {
        "arm": arm_name,
        "G1": g1,
        "G2": g2,
        "G3": g3,
        "G4": g4,
        "G5": g5,
        "all_pass": g1 and g2 and g3 and g4 and g5,
        "comb_fc_dmtm_vs_c0_usd": float(comb_fc.get("d_mtm_vs_c0_usd", float(comb_fc_c0_e8) / float(E8))),
        "comb_cp_dmtm_vs_c0_usd": float(comb_cp.get("d_mtm_vs_c0_usd", float(comb_cp_c0_e8) / float(E8))),
        "comb_fc_dmtm_vs_c1_e8": comb_fc_c1_e8,
        "comb_cp_dmtm_vs_c1_e8": comb_cp_c1_e8,
        "comb_fc_dmtm_vs_c1_usd": float(comb_fc.get("d_mtm_vs_c1_usd", float(comb_fc_c1_e8) / float(E8))),
        "comb_cp_dmtm_vs_c1_usd": float(comb_cp.get("d_mtm_vs_c1_usd", float(comb_cp_c1_e8) / float(E8))),
        "blind_fc_dmtm_vs_c1_e8": blind_fc_c1_e8,
        "blind_fc_dmtm_vs_c1_usd": float(blind_fc.get("d_mtm_vs_c1_usd", float(blind_fc_c1_e8) / float(E8))),
        "blind_wins_vs_c1": blind_wins,
        "v42_liqs": v42_liqs,
        "c1_v42_liqs": c1_v42_liqs,
        "c0_v42_liqs": c0_v42_liqs,
        "tp_sac_pct_vs_c0": tp_sac_vs_c0,
        "tp_sac_pct_vs_c1": tp_sac_vs_c1,
        _EX_SYM0_USD_KEY: ex_sym0_dmtm_vs_c1,
        "seg_wins_vs_c1": seg_wins,
        "seg_wins_v41_full": seg_wins_v41_full,
        "seg_details_vs_c1": seg_details_vs_c1,
        "drift_zero_all": drift_zero_all,
        "lookahead_violations_total": lookahead_total,
    }


def _evaluate_pair(
    cand_arm: str,
    bench_arm: str,
    bench_tag: str,
    eval_res: dict[str, Any],
    pf: str,
    comb_key: str,
    blind_key: str,
    boot_cache_entry: tuple[Any, ...] | None,
    boot_seed: int,
    boot_reps: int,
) -> dict[str, Any]:
    cand_comb = eval_res["combined_recs"][(cand_arm, "fixed_clip", pf)]
    bench_comb = eval_res["combined_recs"][(bench_arm, "fixed_clip", pf)]
    cand_blind = eval_res["blind_recs"][(cand_arm, "fixed_clip", pf)]
    bench_blind = eval_res["blind_recs"][(bench_arm, "fixed_clip", pf)]

    comb_stats = compute_paired_stats_f3(
        cand_comb, bench_comb, seed=boot_seed, reps=boot_reps, boot_cache_entry=boot_cache_entry
    )
    comb_loso = compute_loso_f3(cand_comb, bench_comb)
    blind_stats = compute_paired_stats_f3(cand_blind, bench_blind, seed=boot_seed, reps=0)

    arm_cuts = eval_res["arms"][cand_arm]["views"]["fixed_clip"]["frictions"][pf]["cuts"]
    comb_d_e8, comb_d_usd = _cut_dmtm(arm_cuts[comb_key], bench_tag, cand_comb, bench_comb)
    blind_d_e8, blind_d_usd = _cut_dmtm(arm_cuts[blind_key], bench_tag, cand_blind, bench_blind)
    blind_stats["d_mtm_e8"], blind_stats["d_mtm_usd"] = blind_d_e8, blind_d_usd

    return {
        "cand_arm": cand_arm,
        "bench_arm": bench_arm,
        "d_mtm_e8": comb_d_e8,
        "d_mtm_usd": comb_d_usd,
        "combined_stats": comb_stats,
        "combined_loso": comb_loso,
        "blind_stats": blind_stats,
        "blind_d_mtm_e8": blind_d_e8,
        "blind_d_mtm_usd": blind_d_usd,
    }


def run_stats_and_verdict(
    eval_res: dict[str, Any], boot_seed: int = BOOT_SEED, boot_reps: int = BOOT_REPS
) -> dict[str, Any]:
    """Run HAC/bootstrap/LOSO evaluation, G1-G5 gates, and deterministic promotion verdict."""
    meta = eval_res["meta"]
    pf = str(meta["primary_friction"])
    comb_key = str(meta.get("combined_key", COMBINED_KEY))
    blind_key = str(meta.get("blind_key", BLIND_KEY))
    candidate_order = list(meta["candidate_order"])

    boot_cache_c0 = lab2._precompute_boot_matrix(
        eval_res["combined_recs"][(_C0_ARM, "fixed_clip", pf)], boot_seed, boot_reps
    )
    boot_cache_c1 = lab2._precompute_boot_matrix(
        eval_res["combined_recs"][(_C1_ARM, "fixed_clip", pf)], boot_seed, boot_reps
    )

    c1_vs_c0 = _evaluate_pair(
        _C1_ARM, _C0_ARM, "c0", eval_res, pf, comb_key, blind_key, boot_cache_c0, boot_seed, boot_reps
    )

    candidates_out: dict[str, dict[str, Any]] = {}
    gates_out: dict[str, dict[str, Any]] = {}
    for arm_name in candidate_order:
        vs_c0 = _evaluate_pair(
            arm_name, _C0_ARM, "c0", eval_res, pf, comb_key, blind_key, boot_cache_c0, boot_seed, boot_reps
        )
        vs_c1 = _evaluate_pair(
            arm_name, _C1_ARM, "c1", eval_res, pf, comb_key, blind_key, boot_cache_c1, boot_seed, boot_reps
        )
        gate_res = evaluate_gates_g1_g5(arm_name, eval_res, vs_c1["combined_loso"])
        candidates_out[arm_name] = {"vs_c0": vs_c0, "vs_c1": vs_c1, "gates": gate_res}
        gates_out[arm_name] = gate_res

    def _winner_key(arm_name: str) -> tuple[int, int, float, str]:
        views = eval_res["arms"][arm_name]["views"]
        comb_fc = views["fixed_clip"]["frictions"][pf]["cuts"][comb_key]
        comb_cp = views["compounded"]["frictions"][pf]["cuts"][comb_key]
        return (
            int(comb_fc["d_mtm_vs_c1_e8"]),
            int(comb_cp["d_mtm_vs_c1_e8"]),
            -float(comb_fc.get("max_dd_pct", 0.0)),
            str(arm_name),
        )

    passing = [arm for arm in candidate_order if gates_out[arm]["all_pass"]]
    if passing:
        passing.sort(key=_winner_key, reverse=True)
        winner: str | None = passing[0]
        verdict = f"PROMOTE_TO_F3_V421 ({winner})"
    else:
        winner = None
        verdict = "KEEP_A24_72_40"

    return {
        "meta": {
            "m_cum_prev": M_CUM_PREV,
            "k_lab_f3": K_LAB_F3,
            "m_cum_f3": M_CUM_F3,
            "t_crit_388": T_CRIT_388,
            "t_crit_382": float(lab2.t_crit_holm(M_CUM_PREV)),
            "boot_seed": int(boot_seed),
            "boot_reps": int(boot_reps),
            "primary_friction": pf,
            "combined_key": comb_key,
            "blind_key": blind_key,
            "c0_arm": _C0_ARM,
            "c1_arm": _C1_ARM,
            "candidate_order": candidate_order,
        },
        "c1_vs_c0": c1_vs_c0,
        "candidates": candidates_out,
        "gates": gates_out,
        "passing_candidates": passing,
        "winner": winner,
        "verdict": verdict,
    }
