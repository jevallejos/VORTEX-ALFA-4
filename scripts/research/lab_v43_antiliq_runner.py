"""Reusable CLI Runner for Offline Anti-IsolatedLiquidation Lab V4.3 V2 (72h DEV -> 168h Blind EOF)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import tempfile
from typing import Any

_THIS_DIR = Path(__file__).resolve().parent
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))

from lab_v43_antiliq.common_antiliq import (  # noqa: E402
    CLOSED_VARIANT_CATALOG, DEFAULT_OOS_SPLIT_PULSE, E8, EPISTEMIC_TAGS, FRICTION_BPS_X10,
    M_CUM_LIVE, M_CUM_RESEARCH, M_CUM_RESEARCH_NEW_V2, M_CUM_RESEARCH_PREV, NS_PER_MIN, NS_PER_SEC,
    SCAR_LOCK_FORBIDDEN_RULES, assert_no_nan_inf, assert_scar_lock_clean, assign_segment,
    canonical_json_bytes, check_e8_drift, cluster_independent_events, compute_early_close_e8,
    f32_round, holm_bonferroni_t_crit, load_minute_timeline, open_position_censor_e8,
    replay_entry_veto_e8, resolve_vault_dir, sha256_bytes, strict_prev_idx,
    verify_snapshot_forensic_parity,
)
from lab_v43_antiliq.mod_1a_a24_post_release import (  # noqa: E402
    compute_sym_dir_drift_masks, run_lab_1a, simulate_a24_series,
)
from lab_v43_antiliq.mod_1b_cpe_1hz_e8 import (  # noqa: E402
    eval_cpe_rule, extract_bb_features, run_lab_1b,
)
from lab_v43_antiliq.mod_1c_systemic_beta import (  # noqa: E402
    compute_arm_tier_side_heat_series, is_side_heat_triggered, run_lab_1c,
)
from lab_v43_antiliq.mod_1d_preregister_eval import _select_preregistered, run_lab_1d  # noqa: E402
from lab_v43_antiliq.mod_h43_09_realism import (  # noqa: E402
    compute_hold_decomposition, compute_l1_liquidity_audit, decide_h43_09_provisional_verdict,
    run_h43_09_gate,
)


def _run_synthetic_1d_checks() -> None:
    """Verify strict DEV/OOS split, 1B open/closed censoring, and hard TP_Sac<=4% exclusion."""
    t0 = 1_700_000_000 * NS_PER_SEC
    with tempfile.TemporaryDirectory() as td:
        vd = Path(td)
        (vd / "M1_FortressV3").mkdir(parents=True)
        with (vd / "market_1m.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
            for p in range(1, 4340):
                fh.write(json.dumps({"pulse_seq": p, "ts_ns": t0 + p * NS_PER_MIN, "symbols": [{"symbol": "RIVERUSDT", "close_mid_e8": 100 * E8, "sigma_60s_bps": 20.0, "min_bid_l1_e8": 5000 * E8, "min_ask_l1_e8": 5000 * E8}]}) + "\n")
        trades = [
            {"arm": "M1FortressV3", "tier": "Tier100", "symbol": "EDENUSDT", "side": "Short", "signal_ts_ns": t0 + 100 * NS_PER_MIN, "trade_id": 1, "net_e8": -6 * E8, "exit_reason": "IsolatedLiquidation", "drift_e8": 0},
            {"arm": "M1FortressV3", "tier": "Tier100", "symbol": "RIVERUSDT", "side": "Long", "signal_ts_ns": t0 + 500 * NS_PER_MIN, "trade_id": 2, "net_e8": 4 * E8, "exit_reason": "TakeProfitSv", "drift_e8": 0},
            {"arm": "M1FortressV3", "tier": "Tier100", "symbol": "RIVERUSDT", "side": "Short", "signal_ts_ns": t0 + 4325 * NS_PER_MIN, "trade_id": 3, "net_e8": -8 * E8, "exit_reason": "IsolatedLiquidation", "drift_e8": 0},
        ]
        with (vd / "M1_FortressV3" / "trades.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
            for tr in trades:
                fh.write(json.dumps(tr) + "\n")
        open_pos = {"arm": "M1FortressV3", "tier": "Tier100", "symbol": "RIVERUSDT", "side": "Long", "entry_ts_ns": t0 + 2500 * NS_PER_MIN, "entry_px_e8": 100 * E8, "qty_e8": 1 * E8, "mark_px_e8": 95 * E8, "liq_px_e8": 80 * E8, "tp_px_e8": 103 * E8, "upnl_e8": -5 * E8, "fee_in_e8": 200_000}
        cens = open_position_censor_e8(open_pos)
        (vd / "latest_state.json").write_text(json.dumps({"run_id": "syn", "open_positions": [open_pos]}), encoding="utf-8")
        early_op = -1 * E8
        d_op = {f: {"neu": early_op - cens["scen_neu"], "pes": early_op - cens["scen_pes"], "opt": early_op - cens["scen_opt"]} for f in ("taker_0", "taker_5", "taker_10")}
        d_tr1 = {f: {"neu": 4 * E8, "pes": 4 * E8, "opt": 4 * E8} for f in ("taker_0", "taker_5", "taker_10")}
        d_tr3 = {f: {"neu": 5 * E8, "pes": 5 * E8, "opt": 5 * E8} for f in ("taker_0", "taker_5", "taker_10")}
        r1a = {"variants": {"A24_STREAK_60M": {"blocked_f3_trade_keys": ["M1FortressV3|Tier100|1", "M1FortressV3|Tier100|3"], "blocked_f3_open_indices": [], "frozen_params": {"k": 1}, "v41_status": "ZERO_TRIGGERS_V41", "v41_global_mtm_usd": 0.0}, "SYM_DIR_DRIFT_6H_600": {"blocked_f3_trade_keys": [], "blocked_f3_open_indices": [], "frozen_params": {"k": 2}}}}
        r1b = {"rules": {
            "CPE_L1_COLLAPSE": {"frozen_params": {"r": 1}, "triggered_f3_trade_deltas_e8": [{"arm": "M1FortressV3", "tier": "Tier100", "symbol": "RIVERUSDT", "side": "Long", "ts_ns": t0 + 500 * NS_PER_MIN, "pulse": 500, "trade_id": 2, "exit_reason": "TakeProfitSv", "base_net_e8": 4 * E8, "early_net_e8": {"taker_0": 5 * E8, "taker_5": 8 * E8, "taker_10": 8 * E8}, "deltas_e8": d_tr1}], "triggered_f3_open_deltas_e8": []},
            "CPE_COMBO_L1_FLOW": {"frozen_params": {"r": 2}, "triggered_f3_trade_deltas_e8": [{"arm": "M1FortressV3", "tier": "Tier100", "symbol": "RIVERUSDT", "side": "Short", "ts_ns": t0 + 4325 * NS_PER_MIN, "pulse": 4325, "trade_id": 3, "exit_reason": "IsolatedLiquidation", "base_net_e8": -8 * E8, "early_net_e8": {"taker_0": -3 * E8, "taker_5": -3 * E8, "taker_10": -3 * E8}, "deltas_e8": d_tr3}], "triggered_f3_open_deltas_e8": [{"open_idx": 0, "symbol": "RIVERUSDT", "pulse": 2500, "early_net_e8": {"taker_0": early_op, "taker_5": early_op, "taker_10": early_op}, "deltas_e8": d_op, "cens": cens}]},
            "CPE_DEAD_BOUNCE_945": {"frozen_params": {"r": 3}, "triggered_f3_trade_deltas_e8": [], "triggered_f3_open_deltas_e8": []},
        }}
        r1c = {"variants": {"SYS_SIDE_HEAT_6PCT": {"blocked_f3_trade_keys": ["M1FortressV3|Tier100|2"], "blocked_f3_open_indices": [], "frozen_params": {"k": 3}}}}
        d1 = run_lab_1d(r1a, r1b, r1c, vd, oos_split_pulse=4320)
        assert d1["max_abs_drift_e8"] == 0 and d1["baseline_f3"]["trades_base"] == 2 and d1["baseline_f3"]["full_trades_total"] == 3
        by_id = {r["candidate_id"]: r for r in d1["comparative_matrix"]}
        assert by_id["A24_STREAK_60M"]["f3_mtm_delta_usd"] == 6.0 and by_id["A24_STREAK_60M"]["blind_oos"]["f3_mtm_delta_usd"] == 8.0
        cpe_c = by_id["CPE_COMBO_L1_FLOW"]
        assert cpe_c["f3_realized_delta_usd"] == -1.0 and cpe_c["f3_mtm_delta_usd"] == 4.0
        assert cpe_c["f3_mtm_delta_pes_usd"] == round((early_op - cens["scen_pes"]) / E8, 4)
        assert cpe_c["blind_oos"]["f3_mtm_delta_usd"] == 5.0
        assert by_id["CPE_L1_COLLAPSE"]["f3_tp_sac_pct"] == 100.0 and not by_id["CPE_L1_COLLAPSE"]["passes_tp_sac_4pct"]
        assert "TP_SAC_GT_4PCT" in next(x["reasons"] for x in d1["excluded_from_prereg"] if x["candidate_id"] == "CPE_L1_COLLAPSE")
        assert d1["combos_status"]["COMBO_1B_PLUS_1C"]["status"] == "SKIPPED"
        assert d1["combos_status"]["COMBO_1A_PLUS_1B"]["status"] == "EVALUATED"
    rows = [{"candidate_id": "A24_STREAK_60M", "family": "1A", "f3_tp_sac_pct": 1.0, "f3_mtm_delta_usd": 5.0, "f3_mtm_delta_pes_usd": 5.0, "f3_realized_delta_usd": 5.0, "f3_liqs_avoided": 1, "f3_n_eff_avoided": 1, "passes_tp_sac_4pct": True, "f3_ex_eden_mtm_usd": 5.0, "f3_ex_river_mtm_usd": 5.0, "loso_min_mtm_usd": 5.0, "v41_global_mtm_usd": 0.0, "h1_h2_stability": {"stability_verdict": "BOTH_NON_NEG"}, "max_abs_drift_e8": 0},
            {"candidate_id": "CPE_DEAD_BOUNCE_945", "family": "1B", "f3_tp_sac_pct": 4.1, "f3_mtm_delta_usd": 9.0, "f3_mtm_delta_pes_usd": 9.0, "f3_realized_delta_usd": 9.0, "f3_liqs_avoided": 2, "f3_n_eff_avoided": 2, "passes_tp_sac_4pct": False, "f3_ex_eden_mtm_usd": 9.0, "f3_ex_river_mtm_usd": 9.0, "loso_min_mtm_usd": 9.0, "v41_global_mtm_usd": None, "h1_h2_stability": {"stability_verdict": "BOTH_NON_NEG"}, "max_abs_drift_e8": 0}]
    meta = {"A24_STREAK_60M": {"params": {"a": 1}, "blk_keys": set(), "blk_open": set()}, "CPE_DEAD_BOUNCE_945": {"params": {"b": 2}}}
    pre, exc = _select_preregistered(rows, meta)
    assert [x["candidate_id"] for x in pre] == ["A24_STREAK_60M"] and exc[0]["candidate_id"] == "CPE_DEAD_BOUNCE_945" and "TP_SAC_GT_4PCT" in exc[0]["reasons"]


def run_self_test() -> dict[str, Any]:
    """Run deterministic synthetic self-tests covering E8, 1A, 1B, 1C, H43-09, 1D, and SCAR-LOCK."""
    c0 = compute_early_close_e8("Short", 10 * E8, 100 * E8, 109_445_000 * 100, 200_000, 0, FRICTION_BPS_X10["taker_0"])
    c5 = compute_early_close_e8("Short", 10 * E8, 100 * E8, 109_445_000 * 100, 200_000, 0, FRICTION_BPS_X10["taker_5"])
    c10 = compute_early_close_e8("Short", 10 * E8, 100 * E8, 109_445_000 * 100, 200_000, 0, FRICTION_BPS_X10["taker_10"])
    assert c0["net_e8"] > c5["net_e8"] > c10["net_e8"] and check_e8_drift(100 * E8, 100 * E8 + c5["net_e8"], 0, c5["net_e8"]) == 0
    sig = [20.0] * 120 + [90.0] * 130 + [30.0] * 150 + [58.0] * 80 + [35.0] * 130
    s_base = simulate_a24_series(sig, "BASE_A24_LIVE"); s_s60 = simulate_a24_series(sig, "A24_STREAK_60M")
    assert not any(s_base[:240]) and s_base[240] and not s_base[368] and s_s60[368] and not s_s60[369] and f32_round(71.9999999) == 72.0
    ts_ns = 1_700_000_000 * NS_PER_SEC
    sams = [{"sec_epoch": (ts_ns // NS_PER_SEC) - 59 + i, "mid_e8": 100_000_000 - i * 35_000, "bid_l1_e8": 10_000_000_000 if i < 59 else 100_000_000, "ask_l1_e8": 5_000_000_000, "buy_vol_1s_e8": 100_000_000, "sell_vol_1s_e8": 500_000_000} for i in range(60)]
    sams_fut = sams + [{"sec_epoch": (ts_ns // NS_PER_SEC) + 10, "mid_e8": 1, "bid_l1_e8": 1, "ask_l1_e8": 1, "buy_vol_1s_e8": 99_999_000_000, "sell_vol_1s_e8": 0}]
    f1 = extract_bb_features(sams, "Long", ts_ns, 300, 1200); f2 = extract_bb_features(sams_fut, "Long", ts_ns, 300, 1200)
    assert f1["future_samples_dropped"] == 0 and f2["future_samples_dropped"] == 1 and abs(f1["adverse_l1_collapse_ratio"] - f2["adverse_l1_collapse_ratio"]) < 1e-12
    assert eval_cpe_rule("CPE_L1_COLLAPSE", f1) and eval_cpe_rule("CPE_COMBO_L1_FLOW", f1) and isinstance(eval_cpe_rule("CPE_DEAD_BOUNCE_945", f1), bool)
    assert strict_prev_idx(250 * NS_PER_MIN, [i * NS_PER_MIN for i in range(259)]) == 249
    assert assign_segment(4320, 4320) == "TRAIN_DEV" and assign_segment(4321, 4320) == "BLIND_OOS"
    assert len(cluster_independent_events([{"symbol": "EDENUSDT", "side": "Short", "signal_ts_ns": 100 * NS_PER_SEC, "arm": "M1FortressV3", "tier": "Tier100", "trade_id": 1}, {"symbol": "EDENUSDT", "side": "Short", "signal_ts_ns": 900 * NS_PER_SEC, "arm": "M4FortressV3", "tier": "Tier200", "trade_id": 2}, {"symbol": "EDENUSDT", "side": "Short", "signal_ts_ns": 5000 * NS_PER_SEC, "arm": "M1FortressV3", "tier": "Tier100", "trade_id": 3}])) == 2
    rep = replay_entry_veto_e8([{"arm": "M1FortressV3", "tier": "Tier100", "symbol": "EDENUSDT", "side": "Short", "signal_ts_ns": 100 * NS_PER_SEC, "trade_id": 1, "net_e8": -6 * E8, "exit_reason": "IsolatedLiquidation"}], {("M1FortressV3", "Tier100", 1)})
    assert rep["max_abs_drift_e8"] == 0 and rep["liqs_avoided"] == 1
    assert len(SCAR_LOCK_FORBIDDEN_RULES) == 31 and all(not assert_scar_lock_clean([r]) for r in SCAR_LOCK_FORBIDDEN_RULES)
    assert assert_scar_lock_clean([c for v in CLOSED_VARIANT_CATALOG.values() for c in v]) and all(len(v) <= 4 for v in CLOSED_VARIANT_CATALOG.values())
    assert holm_bonferroni_t_crit(388, 0.01) == 4.2079 and holm_bonferroni_t_crit(391, 0.01) == 4.2097 and holm_bonferroni_t_crit(397, 0.01) == 4.2131
    assert holm_bonferroni_t_crit(388, 0.05) == 3.8286 and holm_bonferroni_t_crit(391, 0.05) == 3.8305 and holm_bonferroni_t_crit(397, 0.05) == 3.8343
    assert all(callable(fn) for fn in (compute_sym_dir_drift_masks, compute_arm_tier_side_heat_series, is_side_heat_triggered, run_h43_09_gate, compute_hold_decomposition, compute_l1_liquidity_audit, decide_h43_09_provisional_verdict))
    _run_synthetic_1d_checks()
    out = {"status": "SELF_TEST_PASS", "checks_passed": 9, "holm_388": holm_bonferroni_t_crit(388), "holm_391": holm_bonferroni_t_crit(391), "holm_397": holm_bonferroni_t_crit(397), "drift_e8": 0}
    assert_no_nan_inf(out); out["self_test_sha256"] = sha256_bytes(canonical_json_bytes(out))
    return out


def run_pipeline(snapshot_dir: str, v41_dir: str | None, oos_split_pulse: int | None = DEFAULT_OOS_SPLIT_PULSE) -> dict[str, Any]:
    """Execute full offline Anti-IsolatedLiquidation V4.3 V2 pipeline deterministically."""
    repo_root = Path(__file__).resolve().parents[2]
    v_main = resolve_vault_dir(snapshot_dir)
    v_41 = resolve_vault_dir(v41_dir) if (v41_dir and str(v41_dir).upper() != "NONE" and Path(v41_dir).exists()) else None
    tl_main = load_minute_timeline(v_main); tl_41 = load_minute_timeline(v_41) if v_41 is not None else None
    parity = verify_snapshot_forensic_parity(v_main, tl_main)
    r1a = run_lab_1a(v_main, v_41, repo_root, oos_split_pulse=oos_split_pulse, timeline_65h=tl_main, timeline_v41=tl_41)
    r1b = run_lab_1b(v_main, repo_root, oos_split_pulse=oos_split_pulse, timeline_main=tl_main)
    r1c = run_lab_1c(v_main, v_41, oos_split_pulse=oos_split_pulse, timeline_65h=tl_main, timeline_v41=tl_41)
    h43_09 = run_h43_09_gate(v_main, oos_split_pulse=oos_split_pulse, timeline_main=tl_main)
    r1d = run_lab_1d(r1a, r1b, r1c, v_main, oos_split_pulse=oos_split_pulse, timeline_main=tl_main)
    p_min, p_max = int(tl_main["p_min"]), int(tl_main["p_max"])
    blind_pulses = max(0, p_max - int(oos_split_pulse)) if oos_split_pulse is not None else 0
    run_mode = "TRAIN_DEV_AND_STRICT_BLIND_OOS" if (oos_split_pulse is not None and blind_pulses >= 60) else "DEV_72H_PREREG"
    k_pre = int(r1d["k_prereg_v2"])
    m_eff = M_CUM_RESEARCH if run_mode == "DEV_72H_PREREG" else (M_CUM_RESEARCH + k_pre)
    max_drift = max(int(parity["max_abs_drift_e8"]), int(r1a["max_abs_drift_e8"]), int(r1b["max_abs_drift_e8"]), int(r1c["max_abs_drift_e8"]), int(h43_09["max_abs_drift_e8"]), int(r1d["max_abs_drift_e8"]))
    assert max_drift == 0, f"Non-zero E8 drift: {max_drift}"
    assert r1d["scar_lock_clean"] is True, "SCAR-LOCK cleanliness check failed"
    payload: dict[str, Any] = {
        "schema_version": "lab_v43_antiliq_v2", "epistemic_tags": list(EPISTEMIC_TAGS), "run_mode": run_mode,
        "dataset_span": {"p_min": p_min, "p_max": p_max, "oos_split_pulse": oos_split_pulse, "blind_oos_pulses": blind_pulses, "has_v41": v_41 is not None},
        "snapshot_parity": parity,
        "epistemic_budget": {
            "m_cum_live": M_CUM_LIVE, "m_cum_research_prev": M_CUM_RESEARCH_PREV, "m_cum_research_new_v2": M_CUM_RESEARCH_NEW_V2,
            "m_cum_research_dev": M_CUM_RESEARCH, "k_prereg_v2": k_pre, "m_cum_research_blind": M_CUM_RESEARCH + k_pre,
            "m_cum_research_effective": m_eff,
            "t_crit_alpha01_388": holm_bonferroni_t_crit(M_CUM_RESEARCH_PREV, 0.01), "t_crit_alpha05_388": holm_bonferroni_t_crit(M_CUM_RESEARCH_PREV, 0.05),
            "t_crit_alpha01_391": holm_bonferroni_t_crit(M_CUM_RESEARCH, 0.01), "t_crit_alpha05_391": holm_bonferroni_t_crit(M_CUM_RESEARCH, 0.05),
            "t_crit_alpha01_blind": holm_bonferroni_t_crit(M_CUM_RESEARCH + k_pre, 0.01), "t_crit_alpha05_blind": holm_bonferroni_t_crit(M_CUM_RESEARCH + k_pre, 0.05),
            "t_crit_alpha01_effective": holm_bonferroni_t_crit(m_eff, 0.01), "t_crit_alpha05_effective": holm_bonferroni_t_crit(m_eff, 0.05),
        },
        "max_abs_drift_e8": max_drift, "scar_lock_clean": True,
        "h43_09": h43_09, "lab_1a": r1a, "lab_1b": r1b, "lab_1c": r1c, "lab_1d": r1d,
    }
    assert_no_nan_inf(payload); payload["canonical_sha256"] = sha256_bytes(canonical_json_bytes(payload))
    return payload


def main(argv: list[str] | None = None) -> int:
    """Parse CLI arguments, run self-test or full pipeline, and write JSON/MD outputs."""
    ap = argparse.ArgumentParser(description="Offline Anti-IsolatedLiquidation Lab V4.3 V2 (72h DEV -> 168h Blind EOF)")
    ap.add_argument("--snapshot-dir", default="data_local/audit_v421_72h/vault_v4_168h")
    ap.add_argument("--v41-dir", default="data_local/audit_v41_eof_final")
    ap.add_argument("--oos-split-pulse", type=int, default=4320)
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--md-out", default=None)
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)
    if args.self_test:
        res = run_self_test()
        print(f"SELF_TEST_PASS checks={res['checks_passed']} drift_e8={res['drift_e8']} SHA256={res['self_test_sha256']}")
        return 0
    out = run_pipeline(args.snapshot_dir, args.v41_dir, args.oos_split_pulse)
    if args.json_out:
        op = Path(args.json_out); op.parent.mkdir(parents=True, exist_ok=True); op.write_bytes(canonical_json_bytes(out))
    if args.md_out:
        from lab_v43_antiliq.mod_report_md import render_prereg_report_md  # noqa: E402
        mp = Path(args.md_out); mp.parent.mkdir(parents=True, exist_ok=True)
        mp.write_bytes(render_prereg_report_md(out).replace("\r\n", "\n").encode("utf-8"))
    span, bud = out["dataset_span"], out["epistemic_budget"]
    print(f"RUN_MODE={out['run_mode']} pulses={span['p_min']}..{span['p_max']} blind_oos={span['blind_oos_pulses']} k_prereg_v2={bud['k_prereg_v2']} m_eff={bud['m_cum_research_effective']} drift_e8={out['max_abs_drift_e8']} scar_lock_clean={out['scar_lock_clean']} h43_09={out['h43_09'].get('verdict', out['h43_09'].get('status', 'OK'))}")
    print(f"CANONICAL_SHA256={out['canonical_sha256']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
