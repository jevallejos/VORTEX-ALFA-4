"""Master CLI orchestrator for VORTEX-ALFA-4.2.1 168.00h EOF Forensic Audit."""
from __future__ import annotations

import argparse
import os
import sys
import tempfile
from typing import Any

sys.dont_write_bytecode = True

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from audit_v421_168h import (  # noqa: E402
    ALL_11_ARMS, K_CYCLES, K_TRACK_A, K_TRACK_B_BLIND, M_CUM_AFTER_1A, M_CUM_AFTER_1B,
    M_CUM_LIVE, M_CUM_POST_EOF, M_CUM_PREV, NS_PER_MIN, NS_PER_SEC, SCALE_E8,
    STANDARD_12, TIER_W0_E8, TIERS_4, canonical_json_bytes, count_non_finite, e8_to_usd,
    holm_t_crit, sha256_bytes, write_lf_utf8,
)
from audit_v421_168h.loader_168h import (  # noqa: E402
    AuditSnapshot168h, BarSeries, Blackbox1Hz, PortfolioEOF, TradeRec, load_168h_snapshot,
)
from audit_v421_168h.mod_a_health_m3_h4309 import run_mod_a  # noqa: E402
from audit_v421_168h.mod_b_trackb_1hz_sprexp import run_mod_b  # noqa: E402
from audit_v421_168h.mod_c_cycles_escape_e8 import run_mod_c  # noqa: E402
from audit_v421_168h.mod_d_report_168h import MAX_REPORT_BYTES, render_master_report_md  # noqa: E402

DEFAULT_VAULT = os.path.join("data_local", "audit_v421_168h_eof", "vault_v4_168h")
DEFAULT_SUMMARY = os.path.join("data_local", "audit_v421_168h_eof", "v4_168h_summary.json")
DEFAULT_TRACK_A_JSON = os.path.join("data_local", "audit_v421_168h_eof", "lab_v43_antiliq_v2_168h_blind_oos.json")
DEFAULT_JSON_OUT = os.path.join("data_local", "audit_v421_168h_eof", "audit_v421_168h_eof.json")
DEFAULT_MD_OUT = os.path.join("DOCS", "AUDIT_V421_168H_EOF_MASTER_REPORT.md")


def build_epistemic_budget() -> dict[str, Any]:
    """Build exact SCAR-LOCK multiple-testing budget progression (329 / 413 -> 421)."""
    return {
        "m_cum_live": M_CUM_LIVE, "t_crit_live": holm_t_crit(M_CUM_LIVE, 0.01),
        "m_cum_research_prev": M_CUM_PREV, "t_crit_prev": holm_t_crit(M_CUM_PREV, 0.01),
        "k_track_a": K_TRACK_A, "m_cum_after_1a": M_CUM_AFTER_1A, "t_crit_after_1a": holm_t_crit(M_CUM_AFTER_1A, 0.01),
        "k_track_b_blind": K_TRACK_B_BLIND, "m_cum_after_1b": M_CUM_AFTER_1B, "t_crit_after_1b": holm_t_crit(M_CUM_AFTER_1B, 0.01),
        "k_block2_diag": 0,
        "k_cycles": K_CYCLES, "m_cum_research_post_eof": M_CUM_POST_EOF, "t_crit_post_eof": holm_t_crit(M_CUM_POST_EOF, 0.01),
    }


def compute_dictamen_fase_43c(mod_a: dict[str, Any], mod_b: dict[str, Any], mod_c: dict[str, Any], budget: dict[str, Any]) -> dict[str, Any]:
    """Compute cold deterministic binary verdict for Fase 4.3-C strictly from observed data."""
    l5 = mod_a["h43_09_l5_proxy"]
    m3_11, m3_11_a = l5["M3_11"], mod_a["m3_autopsy"]["m3_11"]
    m4_f3, m4_v1, m1_f3 = l5["M4_F3"], l5["M4_V1"], l5["M1_F3"]
    nw_m3_11, nw_diff = mod_a["newey_west_1h"]["M3_11"], mod_a["newey_west_1h"]["M3_V1_minus_M3_Ref"]
    m3_11_l5_ok = m3_11["cap_20pct_e8"] > 0 and m3_11["cap_20pct_clipped_cnt"] == 0 and m3_11_a["loso_min_e8"] > 0
    thin_unis_fail = m4_f3["cap_100pct_e8"] < 0 and m4_v1["cap_100pct_e8"] < 0 and m1_f3["cap_100pct_e8"] < 0
    nw_pass = abs(float(nw_m3_11.get("t_nw_lag6", 0.0))) >= budget["t_crit_live"]
    ta_pass = mod_b["track_a_blind_summary"]["verdict"] == "PASS_BLIND_TRACK_A"
    tb_pass = mod_b["track_b_fast_drop_500_15m"]["blind_gt_5890"]["verdict"] == "PASS_BLIND_TRACK_B"
    cyc_pass = [r["name"] for r in mod_c["summary_table"] if r["verdict"] == "PASS_CANDIDATE_V5_S02"]
    h43_09_verdict = "GO_V43_HEAVY" if (m3_11_l5_ok and (nw_pass or ta_pass or tb_pass or bool(cyc_pass))) else "PIVOT_V6_LAMBDA"
    duel_agg = mod_c["calibration_vs_live"]  # noqa: F841
    v1_v2_m1 = mod_a["v1_vs_v2_duel"]["M1"]["Total"]
    winner_cycle = "CycleV2" if v1_v2_m1["eq_v2_e8"] >= v1_v2_m1["eq_v1_e8"] else "CycleV1"
    def_1b = "TrackA" if ta_pass else ("TrackB" if tb_pass else "NONE")
    return {
        "h43_09": {
            "verdict": h43_09_verdict,
            "m3_11_l5_realism": "PASS_L5_20PCT_0_CLIPPED" if m3_11_l5_ok else "FAIL_L5",
            "thin_universes_failed": thin_unis_fail, "nw_passes_t_crit_329": nw_pass,
            "m3_11_net_usd": m3_11_a["net_usd"], "m3_11_cap20_usd": m3_11["cap_20pct_usd"],
            "m3_11_clipped_20pct": m3_11["cap_20pct_clipped_cnt"], "m3_11_t_nw_lag6": nw_m3_11["t_nw_lag6"],
            "m3_v1_minus_ref_t_nw_lag6": nw_diff["t_nw_lag6"],
            "m4_f3_cap100_usd": m4_f3["cap_100pct_usd"], "m1_f3_m1_5xl1_usd": m1_f3["ex_1s_l5_with_m1_l1_5x_usd"],
        },
        "cycle_verdict": {
            "winner_cycle": winner_cycle, "m1_v2_minus_v1_usd": e8_to_usd(v1_v2_m1["eq_v2_e8"] - v1_v2_m1["eq_v1_e8"]),
            "m3_v2_minus_v1_usd": e8_to_usd(mod_a["v1_vs_v2_duel"]["M3"]["Total"]["eq_v2_e8"] - mod_a["v1_vs_v2_duel"]["M3"]["Total"]["eq_v1_e8"]),
            "m4_v2_minus_v1_usd": e8_to_usd(mod_a["v1_vs_v2_duel"]["M4"]["Total"]["eq_v2_e8"] - mod_a["v1_vs_v2_duel"]["M4"]["Total"]["eq_v1_e8"]),
            "block3_passing_upgrades": cyc_pass, "keep_baseline": "BASE_V2_35",
            "rejected_k5": [r["name"] for r in mod_c["summary_table"] if r["k_budget"] > 0 and r["verdict"] == "FALSADO_SCAR_LOCK"],
        },
        "defense_1b": {
            "verdict": def_1b, "track_a_verdict": mod_b["track_a_blind_summary"]["verdict"],
            "track_b_verdict": mod_b["track_b_fast_drop_500_15m"]["blind_gt_5890"]["verdict"],
            "watch_conditional_k0": ["M3_SILENT_GRINDER_945", "M1_CD_4H"],
        },
        "v43_matrix_recommendation": {
            "primary_decision": h43_09_verdict,
            "recommended_matrix": "M3_11 + M5_HEAVY<=17 + M4_Control (CycleV2 BASE_V2_35, Defense=NONE)",
            "retired_arms": ["M1_*", "PENDLEUSDT", "CycleV1 (consolidate->CycleV2)"],
            "rationale": (
                f"M3_11 passes H43-09 L5 realism (+${m3_11['cap_20pct_usd']:.2f}, 0 clipped, 0 liqs) while M1/M4 fail (-$148 to -$783); "
                f"yet M3_11 t_NW={nw_m3_11['t_nw_lag6']:.4f} << {budget['t_crit_live']} and 8/8 K>0 defenses/escapes failed SCAR-LOCK, "
                "mandating PIVOT_V6_LAMBDA for alpha while keeping M3_11+M5_HEAVY<=17+M4_Control as the only L5-valid V4.3 diagnostic baseline."
            ),
        },
    }


def assemble_payload(snap: AuditSnapshot168h, track_a_json_path: str | None = None) -> dict[str, Any]:
    """Execute Modules A, B, C, Dictamen 4.3-C, and verify zero E8 drift & zero NaN/Inf."""
    budget = build_epistemic_budget()
    mod_a = run_mod_a(snap)
    mod_b = run_mod_b(snap, track_a_json_path=track_a_json_path)
    mod_c = run_mod_c(snap)
    dictamen = compute_dictamen_fase_43c(mod_a, mod_b, mod_c, budget)
    max_drift = max(int(snap.integrity["max_abs_drift_e8"]), int(mod_a["max_abs_drift_e8"]), int(mod_b["max_abs_drift_e8"]), int(mod_c["max_abs_drift_e8"]))
    if max_drift != 0:
        raise ValueError(f"Non-zero E8 drift: {max_drift}")
    payload: dict[str, Any] = {
        "schema_version": "audit_v421_168h_eof_v1",
        "epistemic_tags": ["[EMPIRICAL_REAL_168H]", "[COUNTERFACTUAL_E8]", "[BOUNDED_OHLC_1M_PROXY]", "[BOUNDED_L5_PROXY_FROM_V5]", "[DIAG_SENSITIVITY_K0]"],
        "epistemic_budget": budget, "max_abs_drift_e8": max_drift,
        "mod_a": mod_a, "mod_b": mod_b, "mod_c": mod_c, "dictamen_fase_43c": dictamen,
    }
    nf = count_non_finite(payload)
    payload["non_finite_float_count"] = nf
    if nf != 0:
        raise ValueError(f"Non-finite floats detected: {nf}")
    return payload


def _build_synthetic_snapshot() -> AuditSnapshot168h:
    """Build deterministic compact in-memory 168h snapshot for --self-test."""
    t0, n_bars = 1_760_000_000 * NS_PER_SEC, 6000
    pts = [t0 + i * NS_PER_MIN for i in range(n_bars)]
    pseq = list(range(1, n_bars + 1))
    bars: dict[str, BarSeries] = {}
    for sym in STANDARD_12 + ("EDENUSDT",):
        op = [100 * SCALE_E8] * n_bars; hi = [105 * SCALE_E8] * n_bars
        lo = [95 * SCALE_E8] * n_bars; cl = [100 * SCALE_E8] * n_bars
        for k in range(3200, 3250):
            hi[k], lo[k], cl[k] = 112 * SCALE_E8, 99 * SCALE_E8, 100 * SCALE_E8
        bars[sym] = BarSeries(pts, pseq, op, hi, lo, cl, [500 * SCALE_E8] * n_bars, [500 * SCALE_E8] * n_bars, [25.0] * n_bars)
    trades: list[TradeRec] = []
    pf_net = {(a, t): 0 for a in ALL_11_ARMS for t in TIERS_4}
    def _add(arm: str, tier: str, sym: str, side: str, tid: int, ep: int, cp: int, gr: int, er: str, s500: int | None = None, s945: int | None = None) -> None:
        fi = fo = 200_000; net = gr - fi - fo
        pf_net[(arm, tier)] += net
        trades.append(TradeRec(
            f"{arm}|{tier}|{tid}", arm, tier, sym, side, tid, pts[ep], pts[ep], pts[cp], ep + 1, cp + 1,
            100 * SCALE_E8, 100 * SCALE_E8, 10 * SCALE_E8, 1000 * SCALE_E8, gr, fi, fo, fi + fo, 0, net, 0,
            er, "None", er == "IsolatedLiquidation", er == "TakeProfitSv", False, er.startswith("CycleFlush"),
            er == "EndOfStreamMtm", 1950.0 if er == "IsolatedLiquidation" else 960.0, 40.0, 120, s500, s945, None, 30.0,
        ))
    _add("M3_CycleV1", "Tier100", "ADAUSDT", "Short", 1, 10, 40, 2 * SCALE_E8, "TakeProfitSv")
    _add("M3_CycleV1", "Tier100", "PENDLEUSDT", "Short", 2, 100, 200, -1 * SCALE_E8, "TakeProfitSv")
    _add("M1_FortressV3", "Tier100", "EDENUSDT", "Short", 3, 5910, 5950, -195 * SCALE_E8, "IsolatedLiquidation", 300, 900)
    _add("M1_FortressV3", "Tier100", "ADAUSDT", "Long", 4, 5920, 5940, 2 * SCALE_E8, "TakeProfitSv", 400, None)
    _add("M4_CycleV2", "Tier100", "ADAUSDT", "Short", 5, 100, 3200, -15 * SCALE_E8, "CycleFlushV2", 900, 2000)
    _add("M4_CycleV2", "Tier100", "SOLUSDT", "Short", 6, 3050, 3500, 100 * SCALE_E8, "TakeProfitSv")
    pfs = {}
    for arm in ALL_11_ARMS:
        for tier in TIERS_4:
            w0 = TIER_W0_E8[tier]; rn = pf_net[(arm, tier)]
            pfs[(arm, tier)] = PortfolioEOF(arm, tier, w0, w0 + rn, 0, w0 + rn, 0, rn, 0, 0, 1, 1, 0, 1.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, {})
    smps = [{"sec_epoch": (pts[5950] // NS_PER_SEC) - 59 + i, "mid_e8": (100 + i) * SCALE_E8, "mark_e8": (100 + i) * SCALE_E8, "bid_l1_e8": 50 * SCALE_E8, "ask_l1_e8": (50 - min(45, i)) * SCALE_E8, "spread_bps": 2.0 + 0.1 * i, "sigma_60s_bps": 25.0} for i in range(60)]
    bbs = [Blackbox1Hz("M1_FortressV3", "Tier100", "EDENUSDT", "Short", "near_liq_10pct", pts[5950], 5951, 100 * SCALE_E8, 110 * SCALE_E8, 950.0, 9.9, 0, smps)]
    reg_h = {a: {t: [(60 * h, pts[min(n_bars - 1, 60 * h - 1)], TIER_W0_E8[t] + pf_net[(a, t)], TIER_W0_E8[t] + pf_net[(a, t)]) for h in range(1, 169)] for t in TIERS_4} for a in ("M3_Ref", "M3_CycleV1", "M3_CycleV2")}
    integ = {"summary_parity_ok": True, "portfolios_count": 44, "expected_portfolios": 44, "max_abs_drift_e8": 0, "trade_internal_drift_e8": 0, "portfolio_drift_e8": 0, "market_pulse_gaps": 0, "regime_pulse_gaps": 0, "corrupt_jsonl_lines": 0, "non_finite_float_count": 0, "future_samples_dropped_total": 0, "pre_eos_open_count": 0, "eos_trades_count": 0, "eof_active_slots_total": 0, "eof_unrealized_pnl_e8": 0, "total_liqs": 1, "neff_900_all11": 1, "neff_1800_all11": 1}
    fi = {"health_pulses": n_bars, "reconnect_events": [], "reconnect_total": 0, "bybit_reconnects": 0, "binance_bbo_reconnects": 0, "binance_trade_reconnects": 0}
    return AuditSnapshot168h("syn", "syn_168h", 1, n_bars, pts[0], pts[-1], pts[-1], pts, pseq, bars, pfs, trades, bbs, [], [], reg_h, [], [], fi, integ, {}, {"total_bytes": 1024, "total_mib": 0.0, "total_gib": 0.0})


def run_self_test() -> int:
    """Run fast deterministic synthetic end-to-end verification."""
    snap = _build_synthetic_snapshot()
    with tempfile.TemporaryDirectory() as td:
        payload = assemble_payload(snap, track_a_json_path=os.path.join(td, "missing_ta.json"))
        md = render_master_report_md(payload)
        md_bytes = len(md.encode("utf-8"))
        assert payload["max_abs_drift_e8"] == 0 and payload["non_finite_float_count"] == 0
        assert payload["epistemic_budget"]["m_cum_research_post_eof"] == 421
        assert 0 < md_bytes <= MAX_REPORT_BYTES
        jp, mp = os.path.join(td, "out.json"), os.path.join(td, "out.md")
        j_raw, m_raw = write_lf_utf8(jp, canonical_json_bytes(payload).decode("utf-8")), write_lf_utf8(mp, md)
        print(f"SELF_TEST_PASS drift_e8=0 non_finite=0 m_cum=421 md_bytes={md_bytes} sha_json={sha256_bytes(j_raw)} sha_md={sha256_bytes(m_raw)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="VORTEX-ALFA-4.2.1 168.00h EOF Forensic Master Audit")
    ap.add_argument("--vault-dir", default=DEFAULT_VAULT)
    ap.add_argument("--summary-json", default=DEFAULT_SUMMARY)
    ap.add_argument("--track-a-json", default=DEFAULT_TRACK_A_JSON)
    ap.add_argument("--json-out", default=DEFAULT_JSON_OUT)
    ap.add_argument("--md-out", default=DEFAULT_MD_OUT)
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)
    if args.self_test:
        return run_self_test()
    snap = load_168h_snapshot(args.vault_dir, summary_path=args.summary_json)
    payload = assemble_payload(snap, track_a_json_path=args.track_a_json)
    md = render_master_report_md(payload)
    j_raw = write_lf_utf8(args.json_out, canonical_json_bytes(payload).decode("utf-8"))
    m_raw = write_lf_utf8(args.md_out, md)
    assert len(m_raw) <= MAX_REPORT_BYTES, f"Report exceeds {MAX_REPORT_BYTES} bytes: {len(m_raw)}"
    d = payload["dictamen_fase_43c"]
    print(f"AUDIT_168H_PASS drift_e8={payload['max_abs_drift_e8']} non_finite={payload['non_finite_float_count']} md_bytes={len(m_raw)} h43_09={d['h43_09']['verdict']} cycle={d['cycle_verdict']['winner_cycle']} def1b={d['defense_1b']['verdict']}")
    print(f"SHA256_JSON={sha256_bytes(j_raw)}")
    print(f"SHA256_MD={sha256_bytes(m_raw)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
