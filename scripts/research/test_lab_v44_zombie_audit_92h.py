"""VORTEX-ALFA-4.4 — Deterministic Black-Box Unit Tests for 92h Forensic Zombie Audit."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from scripts.research.lab_v44_zombie_audit_92h import (
    ALL_ARMS, ARM_VAULT_DIR, E8, EPISTEMIC_TAGS, HOUR_S, K_BUDGET_SPENT, KM_HORIZONS_H,
    M_CUM_LIVE, NS_PER_SEC, OFFICIAL_CUT_HOURS, PLACEBO_DRAWS, PLACEBO_SEED, REAL_TIERS,
    T_CRIT_V4, TIER_W0_E8, h43_09_e2_extra_e8, leg_fee_e8, notional_e8, sanitize_json,
)
from scripts.research.lab_v44_zombie_audit_92h.mod_critical_1to1 import run_critical_1to1_audit
from scripts.research.lab_v44_zombie_audit_92h.mod_survival_km import (
    CAUSES, aalen_johansen_cif, kaplan_meier_curve, run_zombie_survival_audit,
)
from scripts.research.lab_v44_zombie_audit_92h.mod_zombie_ledger import (
    load_zombie_ledger, parse_sre_memory_stat, read_jsonl_safe,
)

BASE_TS = 1_798_080_000 * NS_PER_SEC
HOUR_NS = HOUR_S * NS_PER_SEC
MIN_NS = 60 * NS_PER_SEC


def _bar_dict(ts_ns: int, mid_e8: int, lo_e8: int, hi_e8: int, l5_e8: int = 500_000 * E8, oi_e8: int = 1_000_000 * E8, sigma: float = 10.0, sp: float = 2.0, fr: int = 10_000) -> dict:
    return {"open_mid_e8": mid_e8, "high_mid_e8": hi_e8, "low_mid_e8": lo_e8, "close_mid_e8": mid_e8, "close_mark_e8": mid_e8, "close_oi_e8": oi_e8, "min_bid_l5_e8": l5_e8, "min_ask_l5_e8": l5_e8, "funding_rate_e8": fr, "buy_vol_1m_e8": 1000 * E8, "sell_vol_1m_e8": 1000 * E8, "spread_bps": sp, "spread_max_1m_bps": sp, "sigma_60s_bps": sigma}


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(r, sort_keys=True) for r in rows) + ("\n" if rows else ""), encoding="utf-8", newline="\n")


def _build_synthetic_mini_vault(root: Path) -> Path:
    """Create a rich deterministic synthetic vault triggering all 4 CRIT rules, L2A/L2B, reserve, censoring."""
    vault = root / "vault_synth"
    vault.mkdir(parents=True, exist_ok=True)
    for arm in ALL_ARMS:
        adir = vault / ARM_VAULT_DIR[arm]
        adir.mkdir(parents=True, exist_ok=True)
        for fn in ("trades.jsonl", "events.jsonl", "open_snap_15m.jsonl"):
            (adir / fn).write_text("", encoding="utf-8", newline="\n")

    # 60 hours of hourly-dense + key 1m bars for DOTUSDT, STRKUSDT, ALGOUSDT, SOLUSDT
    m1_rows: list[dict] = []
    n_hrs = 60
    for h in range(n_hrs + 1):
        ts = BASE_TS + h * HOUR_NS
        dot_px = int((100.0 - (7.0 if 10 <= h <= 55 else 0.0)) * E8)
        strk_px = int((100.0 + (11.0 if 4 <= h <= 9 else (20.5 if h >= 10 else 0.0))) * E8)
        algo_px = int((100.0 - (3.5 if 2 <= h <= 45 else 0.0)) * E8)
        sol_px = int((100.0 - (4.0 if 2 <= h <= 50 else 0.0)) * E8)
        syms = [
            {"symbol": "DOTUSDT", **_bar_dict(ts, dot_px, dot_px - 20_000_000, dot_px + 20_000_000, l5_e8=200 * E8)},
            {"symbol": "STRKUSDT", **_bar_dict(ts, strk_px, strk_px - 10_000_000, strk_px + 50_000_000, l5_e8=150 * E8, oi_e8=int((1_000_000 + (30_000 if h >= 4 else 0)) * E8), sigma=95.0 if h >= 4 else 12.0)},
            {"symbol": "ALGOUSDT", **_bar_dict(ts, algo_px, algo_px - 15_000_000, algo_px + 15_000_000, l5_e8=300 * E8)},
            {"symbol": "SOLUSDT", **_bar_dict(ts, sol_px, sol_px - 15_000_000, sol_px + 15_000_000, l5_e8=800 * E8)},
        ]
        m1_rows.append({"ts_ns": ts, "pulse_seq": h + 1, "symbols": syms})
    _write_jsonl(vault / "market_1m.jsonl", m1_rows)
    eof_ts = BASE_TS + n_hrs * HOUR_NS

    # Helper to construct closed trade with exact 0 drift
    def mk_trade(arm: str, tier: str, tid: int, sym: str, side: str, t0: int, t1: int, epx: int, xpx: int, qty: int, reason: str, prule: str = "None", fr: float = 1.0, fund: int = 0, mae: float = 10.0, taker_out: bool = False) -> dict:
        sgn = 1 if side == "Long" else -1
        gross = sgn * (xpx - epx) * qty // E8
        fi, fo = leg_fee_e8(notional_e8(epx, qty), False), leg_fee_e8(notional_e8(xpx, qty), taker_out)
        net = gross - fi - fo - fund
        return {"arm": arm, "tier": tier, "trade_id": tid, "symbol": sym, "side": side, "first_fill_ts_ns": t0, "close_ts_ns": t1, "hold_ns": t1 - t0, "entry_px_e8": epx, "exit_px_e8": xpx, "qty_e8": qty, "fill_ratio": fr, "tp_target_bps": 10.0, "gross_e8": gross, "fee_in_e8": fi, "fee_out_e8": fo, "funding_e8": fund, "net_e8": net, "drift_e8": 0, "exit_reason": reason, "prune_rule": prule, "mae_bps": mae, "mfe_bps": 12.0, "vault_locked_e8": 0, "exit_opp_l5_e8": 200 * E8, "vetoes_caused_while_open": 5 if (t1 - t0) >= 8 * HOUR_NS else 0}

    m3_trades: list[dict] = []; m3_events: list[dict] = []
    # 10 closed wins on M3Ref Tier1000 & Tier2000 to seed 1/5 reserve cleanly
    for k in range(1, 11):
        t0, t1 = BASE_TS + k * 2 * MIN_NS, BASE_TS + (k * 2 + 1) * MIN_NS
        m3_trades.append(mk_trade("M3Ref", "Tier1000", k, "SOLUSDT", "Long", t0, t1, 100 * E8, int(100.30 * E8), 10 * E8, "TakeProfitSv"))
    # CRIT_1_EXTREME_STAGNANT: DOTUSDT Long 55h age, mae>=700bp, closes L2B or held to 56h open/closed
    m3_trades.append(mk_trade("M3Ref", "Tier1000", 101, "DOTUSDT", "Long", BASE_TS, BASE_TS + 55 * HOUR_NS, 100 * E8, 93 * E8, 4 * E8, "PruneEmergency", "Emergency", 1.0, 0, 720.0, True))
    m3_events.append({"event_type": "prune_action", "arm": "M3Ref", "tier": "Tier1000", "trade_id": 101, "symbol": "DOTUSDT", "side": "Long", "ts_ns": BASE_TS + 55 * HOUR_NS, "rule": "Emergency", "action": "chronic_taker_close", "cost_e8": 28 * E8, "age_secs": 55 * 3600, "mae_bps": 720.0, "dist_liq_pct": 12.2, "fill_ratio": 1.0})
    # CRIT_2_LIQ_NEAR_CONDITIONAL + L2A: STRKUSDT Short hits dist_liq<=12% at h=4, LIQ at h=10
    m3_trades.append(mk_trade("M3Ref", "Tier1000", 102, "STRKUSDT", "Short", BASE_TS, BASE_TS + 5 * HOUR_NS, 100 * E8, 111 * E8, 4 * E8, "PruneEmergency", "Emergency", 1.0, 0, 1150.0, True))
    m3_events.append({"event_type": "prune_action", "arm": "M3Ref", "tier": "Tier1000", "trade_id": 102, "symbol": "STRKUSDT", "side": "Short", "ts_ns": BASE_TS + 5 * HOUR_NS, "rule": "Emergency", "action": "emergency_taker_close", "cost_e8": 44 * E8, "age_secs": 5 * 3600, "mae_bps": 1150.0, "dist_liq_pct": 7.9, "fill_ratio": 1.0})
    # CRIT_3_PARTIAL_FILL_SATURATED: ALGOUSDT Long fill_ratio=0.25 (2500 bps), age>=8h, BC-01 vetoes active
    m3_trades.append(mk_trade("M3Ref", "Tier1000", 103, "ALGOUSDT", "Long", BASE_TS, BASE_TS + 40 * HOUR_NS, 100 * E8, int(100.12 * E8), 2 * E8, "TakeProfitSv", "BreakevenDecay", 0.25, 0, 365.0, False))
    m3_events.append({"event_type": "prune_action", "arm": "M3Ref", "tier": "Tier1000", "trade_id": 103, "symbol": "ALGOUSDT", "side": "Long", "ts_ns": BASE_TS + 9 * HOUR_NS, "rule": "BreakevenDecay", "action": "requote_breakeven_tp", "cost_e8": 0, "age_secs": 9 * 3600, "mae_bps": 365.0, "dist_liq_pct": 15.8, "fill_ratio": 0.25})
    for h_v in (8, 9, 10, 11, 12, 48, 49, 50):
        for _ in range(10):
            m3_events.append({"event_type": "slot_veto_signal", "arm": "M3Ref", "tier": "Tier1000", "ts_ns": BASE_TS + h_v * HOUR_NS, "veto_kind": "slot_cap"})
    # CRIT_4_FUNDING_BLEEDER: SOLUSDT Long age>=24h, cum_fund >= 16bp * notional (20bp) & cur_upnl < -200bp (-400bp)
    sol_not = notional_e8(100 * E8, 4 * E8)
    sol_fund = (sol_not * 20) // 10_000
    m3_trades.append(mk_trade("M3Ref", "Tier1000", 104, "SOLUSDT", "Long", BASE_TS, BASE_TS + 48 * HOUR_NS, 100 * E8, int(96.0 * E8), 4 * E8, "CycleTargetFlush", "None", 1.0, sol_fund, 415.0, True))
    m3_events.append({"event_type": "funding_settlement", "arm": "M3Ref", "tier": "Tier1000", "trade_id": 104, "ts_ns": BASE_TS + 16 * HOUR_NS, "funding_cost_e8": sol_fund})
    _write_jsonl(vault / "M3_Ref" / "trades.jsonl", m3_trades)
    _write_jsonl(vault / "M3_Ref" / "events.jsonl", m3_events)

    # Real LIQ + blackbox on M4FortressV3 Tier200
    m4_trades = [mk_trade("M4FortressV3", "Tier200", 201, "STRKUSDT", "Short", BASE_TS, BASE_TS + 10 * HOUR_NS, 100 * E8, int(119.445 * E8), 2 * E8, "IsolatedLiquidation", "None", 1.0, 0, 1945.0, True)]
    m4_events = [{"event_type": "flight_blackbox_60s", "arm": "M4FortressV3", "tier": "Tier200", "trade_id": 201, "symbol": "STRKUSDT", "side": "Short", "ts_ns": BASE_TS + 9 * HOUR_NS, "trigger": "dist_liq_10", "mae_bps": 1150.0, "dist_liq_pct": 7.9, "samples": [{"sigma_60s_bps": 95.0, "spread_bps": 3.0, "hawkes_rho": 0.9, "buy_vol_1s_e8": 500 * E8, "sell_vol_1s_e8": 100 * E8, "bid_l1_e8": 50 * E8, "ask_l1_e8": 50 * E8}]}]
    _write_jsonl(vault / "M4_FortressV3" / "trades.jsonl", m4_trades)
    _write_jsonl(vault / "M4_FortressV3" / "events.jsonl", m4_events)

    # Open right-censored LS-01 positions (DOTUSDT & ALGOUSDT on M4Manual)
    open_pos = [
        {"arm": "M4Manual", "tier": "Tier100", "trade_id": 301, "symbol": "DOTUSDT", "side": "Long", "entry_ts_ns": BASE_TS + HOUR_NS, "hold_secs": 59 * 3600.0, "entry_px_e8": 100 * E8, "mark_px_e8": 93 * E8, "qty_e8": 1 * E8, "fill_ratio_bps": 10000, "upnl_e8": -7 * E8, "open_fee_e8": leg_fee_e8(100 * E8, False), "open_fund_e8": 500_000, "mae_bps": 720.0},
        {"arm": "M4Manual", "tier": "Tier2000", "trade_id": 302, "symbol": "ALGOUSDT", "side": "Long", "entry_ts_ns": BASE_TS + 2 * HOUR_NS, "hold_secs": 58 * 3600.0, "entry_px_e8": 100 * E8, "mark_px_e8": 97 * E8, "qty_e8": 10 * E8, "fill_ratio_bps": 2500, "upnl_e8": -30 * E8, "open_fee_e8": leg_fee_e8(1000 * E8, False), "open_fund_e8": 0, "mae_bps": 365.0},
    ]
    snaps = [{"arm": a, "tier": t, "wallet_e8": TIER_W0_E8[t], "equity_mtm_e8": TIER_W0_E8[t], "vault_locked_e8": 0, "manual_reserve_e8": 0, "active_slots": 0, "trades_closed": 10 if (a == "M3Ref" and t == "Tier1000") else 0, "wins": 10 if (a == "M3Ref" and t == "Tier1000") else 0, "avg_win_usd": 2.5, "max_abs_drift_e8": 0} for a in ALL_ARMS for t in REAL_TIERS]
    latest = {"run_id": "synth_92h", "engine_version": "4.3.1", "pulse_seq": n_hrs + 1, "ts_ns": eof_ts, "uptime_secs": int(92.3 * 3600), "events_processed": 1000, "global_max_abs_drift_e8": 0, "total_open_positions": len(open_pos), "snapshots": snaps, "open_positions": open_pos, "cycle_totals": {}}
    (vault / "latest_state.json").write_text(json.dumps(latest, sort_keys=True), encoding="utf-8", newline="\n")
    return vault


class TestLabV44ZombieAudit92h(unittest.TestCase):
    """Comprehensive black-box contract & mathematical tests for VORTEX-ALFA-4.4."""

    def test_kaplan_meier_analytical_and_ties(self) -> None:
        recs = [(1.0, 1), (2.0, 1), (2.0, 0), (4.0, 1), (6.0, 0), (10.0, 1)]
        km = kaplan_meier_curve(recs, horizons_h=(1, 2, 4, 6, 10, 12))
        self.assertEqual((km["n"], km["n_events"], km["n_censored"]), (6, 4, 2))
        s = km["s_at_horizons"]
        self.assertAlmostEqual(s["1h"], 5.0 / 6.0, places=5)
        self.assertAlmostEqual(s["2h"], 2.0 / 3.0, places=5)
        self.assertAlmostEqual(s["4h"], 4.0 / 9.0, places=5)
        self.assertAlmostEqual(s["6h"], 4.0 / 9.0, places=5)
        self.assertAlmostEqual(s["10h"], 0.0, places=5)
        self.assertAlmostEqual(s["12h"], 0.0, places=5)
        vals = [s[f"{h}h"] for h in (1, 2, 4, 6, 10, 12)]
        self.assertTrue(all(0.0 <= v <= 1.0 for v in vals))
        self.assertTrue(all(vals[i] >= vals[i + 1] for i in range(len(vals) - 1)))
        self.assertEqual(km["km_median_h"], 4.0)
        self.assertAlmostEqual(km["rmst_92h_h"], 1.0 + 5.0 / 6.0 + 4.0 / 3.0 + 24.0 / 9.0, places=4)

    def test_aalen_johansen_cif_partition_of_unity(self) -> None:
        recs = [
            (2.0, "GREEN_TP"), (6.0, "GREEN_BE"), (10.0, "CENSORED"), (15.0, "LIQ"),
            (20.0, "FORCED_EXIT_CYCLE_OR_PRUNE"), (30.0, "OTHER_CLOSED"), (40.0, "GREEN_TP"),
            (50.0, "RIGHT_CENSORED_OPEN"), (65.0, "GREEN_BE"), (80.0, "RIGHT_CENSORED_OPEN"),
        ]
        aj = aalen_johansen_cif(recs, KM_HORIZONS_H)
        self.assertAlmostEqual(aj["cif_92h_sum_check"], 100.0, places=4)
        for h in KM_HORIZONS_H:
            lbl = f"{h}h"
            tot = sum(aj["cif_pct_at_horizons"][c][lbl] for c in CAUSES) + aj["still_open_pct"][lbl]
            self.assertAlmostEqual(tot, 100.0, delta=0.06)
            self.assertAlmostEqual(
                aj["cif_pct_at_horizons"]["GREEN_ALL"][lbl],
                aj["cif_pct_at_horizons"]["GREEN_TP"][lbl] + aj["cif_pct_at_horizons"]["GREEN_BE"][lbl],
                delta=0.02,
            )

    def test_anti_censoring_bias_contract(self) -> None:
        pos = []
        for i in range(5):
            pos.append({"arm": "M3Ref", "tier": "Tier100", "universe": "M3_11", "trade_id": i + 1, "symbol": "SOLUSDT", "side": "Long", "is_open": False, "hold_s": 7200.0, "mae_bps": 50.0, "net_e8": 2 * E8, "funding_e8": 0, "funding_gross_paid_e8": 0, "exit_reason": "TakeProfitSv", "prune_rule": "None", "is_green": True, "outcome_class": "GREEN_TP"})
        for i in range(15):
            pos.append({"arm": "M3Ref", "tier": "Tier100", "universe": "M3_11", "trade_id": 100 + i, "symbol": "DOTUSDT", "side": "Long", "is_open": True, "hold_s": 36000.0, "mae_bps": 450.0, "net_e8": -5 * E8, "upnl_e8": -5 * E8, "fee_in_e8": 0, "funding_e8": 0, "funding_gross_paid_e8": 0, "exit_reason": "OPEN_CENSORED_92H", "prune_rule": "None", "is_green": False, "outcome_class": "RIGHT_CENSORED_OPEN"})
        led = {"meta": {"slot_veto_summary": {}}, "positions": pos, "dedup_clean_positions": pos, "dedup_all_positions": pos, "portfolio_context": {}, "l2_prune_events": [], "blackboxes_all": [], "market_1m": {"by_symbol": {}, "ts_by_symbol": {}}}
        surv = run_zombie_survival_audit(led)["survival_and_time_to_green"]
        req_keys = ("raw_green_rate_closed_pct", "conservative_lower_bound_pct", "km_green_prob_pct", "aj_cif_green_pct")
        for grp in (surv["overall_raw_64"]["all"], surv["overall_dedup_clean"]["all"], surv["overall_raw_64"][">=1h"], surv["by_side_raw_64"]["Long"]["all"]):
            for rk in req_keys: self.assertIn(rk, grp)
            self.assertEqual(set(grp["km_green_prob_pct"].keys()), {f"{h}h" for h in KM_HORIZONS_H})
        ov = surv["overall_raw_64"]["all"]
        self.assertEqual(ov["raw_green_rate_closed_pct"], 100.0)
        self.assertEqual(ov["conservative_lower_bound_pct"], 25.0)
        self.assertLess(ov["conservative_lower_bound_pct"], ov["raw_green_rate_closed_pct"])

    def test_firewall_k0_and_epistemic_contract(self) -> None:
        self.assertEqual(K_BUDGET_SPENT, 0)
        self.assertEqual(M_CUM_LIVE, 344)
        self.assertAlmostEqual(T_CRIT_V4, 4.1806, places=4)
        self.assertEqual(OFFICIAL_CUT_HOURS, 432.0)
        self.assertEqual(REAL_TIERS, ("Tier100", "Tier200", "Tier1000", "Tier2000"))
        self.assertEqual((PLACEBO_DRAWS, PLACEBO_SEED), (500, 44092))
        self.assertEqual(len(EPISTEMIC_TAGS), 6)
        self.assertTrue(92.3 < OFFICIAL_CUT_HOURS)
        self.assertFalse(432.0 < OFFICIAL_CUT_HOURS)
        with tempfile.TemporaryDirectory() as td:
            sp = Path(td) / "sre.txt"
            sp.write_text("UTC: 2026-12-28\nMARKET_1M_PULSES: 5539\nmemory.current=400000000\nmemory.high=872415232\nmemory.max=960495616\nmemory.swap.current=0\nanon 50000000\nfile 340000000\ninactive_file 320000000\nactive_file 20000000\nslab 10000000\n/dev/root 29G 5G 24G 17%\n", encoding="utf-8", newline="\n")
            sre = parse_sre_memory_stat(sp)
            self.assertTrue(sre["present"] and sre["swap_zero"])
            self.assertEqual(sre["sre_verdict"], "LOW_RISK_CLEAN_PAGE_CACHE_DOMINATED")

    def test_jsonl_truncated_tail_and_mid_corrupt(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p1, p2, p3 = Path(td) / "a.jsonl", Path(td) / "b.jsonl", Path(td) / "c.jsonl"
            p1.write_text('{"a":1}\n{"a":2}\n{"a":3', encoding="utf-8", newline="\n")
            rows1, tr1, md1 = read_jsonl_safe(p1)
            self.assertEqual((len(rows1), tr1, md1), (2, 1, 0))
            p2.write_text('{"a":1}\n{bad_mid\n{"a":3}\n', encoding="utf-8", newline="\n")
            rows2, tr2, md2 = read_jsonl_safe(p2)
            self.assertEqual((len(rows2), tr2, md2), (2, 0, 1))
            p3.write_text('{"a":1}\n{bad_mid\n{"trunc', encoding="utf-8", newline="\n")
            rows3, tr3, md3 = read_jsonl_safe(p3)
            self.assertEqual((len(rows3), tr3, md3), (1, 1, 1))

    def test_sanitize_json_rejects_non_finite(self) -> None:
        for bad in (float("nan"), float("inf"), float("-inf")):
            with self.assertRaises(ValueError): sanitize_json({"nested": [1, bad]})
        self.assertEqual(sanitize_json({"ok": [1, 2.5, True, None, "x"]}), {"ok": [1, 2.5, True, None, "x"]})

    def test_accounting_e8_monotonicity_and_2x_sha256_determinism(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            vault = _build_synthetic_mini_vault(Path(td))
            digests: list[str] = []
            crit_last: dict = {}
            for _ in range(2):
                led = load_zombie_ledger(vault)
                self.assertEqual(led["meta"]["global_max_abs_drift_e8"], 0)
                self.assertEqual(led["meta"]["truncated_tail_lines"], 0)
                self.assertEqual(led["meta"]["corrupt_mid_lines"], 0)
                self.assertTrue(led["meta"]["uptime_h"] < OFFICIAL_CUT_HOURS)
                surv = run_zombie_survival_audit(led)
                crit = run_critical_1to1_audit(led)
                payload = sanitize_json({"meta": led["meta"], "surv": surv, "crit": crit})
                digests.append(hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest())
                crit_last = crit
            self.assertEqual(digests[0], digests[1])
            self.assertEqual(crit_last["summary"]["vl_touched_total_e8"], 0)
            self.assertTrue(crit_last["summary"]["all_e0_ge_e1_ge_e2"])
            self.assertEqual(crit_last["benchmarks"]["BLIND_L2A_ACTUAL"]["n_events"], 1)
            self.assertEqual(crit_last["benchmarks"]["BLIND_L2B_ACTUAL"]["n_events"], 1)
            for idx, rname in enumerate(("CRIT_1_EXTREME_STAGNANT", "CRIT_2_LIQ_NEAR_CONDITIONAL", "CRIT_3_PARTIAL_FILL_SATURATED", "CRIT_4_FUNDING_BLEEDER")):
                rv = crit_last["rules"][rname]
                opw, res = rv["budget_opw"], rv["budget_reserve_1to1"]
                self.assertGreaterEqual(opw["n_triggered"], 1, f"{rname} should trigger on synthetic vault")
                self.assertLessEqual(rv["variables_count"], 2)
                self.assertEqual((opw["vl_touched_e8"], res["vl_touched_e8"]), (0, 0))
                self.assertTrue(opw["e0_ge_e1_ge_e2_ok"])
                self.assertGreaterEqual(opw["delta_e0_e8"], opw["delta_e1_e8"])
                self.assertGreaterEqual(opw["delta_e1_e8"], opw["delta_e2_e8"])
                self.assertGreaterEqual(res["delta_e0_e8"], res["delta_e1_e8"])
                self.assertGreaterEqual(res["delta_e1_e8"], res["delta_e2_e8"])
                self.assertEqual(opw["loss_avoided_e8"] - opw["forgone_recovery_e8"] - opw["taker_l5_cost_e8"], opw["delta_e2_e8"])
                self.assertEqual(opw["economic_inequality_lhs_e8"] - opw["economic_inequality_rhs_e8"], opw["net_delta_e2_with_slot_ev_e8"])
                self.assertEqual(set(rv["by_tier"].keys()), set(REAL_TIERS))
                self.assertEqual((rv["placebo_500x"]["draws"], rv["placebo_500x"]["seed"]), (PLACEBO_DRAWS, PLACEBO_SEED + idx))
                self.assertEqual(set(rv["slices"].keys()), {"Full", "Ex-STRK", "Ex-THIN"})
                self.assertIn("H1", rv["h1_h2"]); self.assertIn("H2", rv["h1_h2"])
                self.assertEqual(opw["n_triggered"], res["executed_cnt"] + res["skipped_insufficient_reserve_cnt"])
            self.assertIn("sensitivity_36h", crit_last["rules"]["CRIT_1_EXTREME_STAGNANT"])
            self.assertIn("sensitivity_10pct", crit_last["rules"]["CRIT_2_LIQ_NEAR_CONDITIONAL"])
            self.assertGreaterEqual(crit_last["rules"]["CRIT_1_EXTREME_STAGNANT"]["sensitivity_36h"]["n_triggered"], 1)
            self.assertGreaterEqual(crit_last["rules"]["CRIT_2_LIQ_NEAR_CONDITIONAL"]["sensitivity_10pct"]["n_triggered"], 1)
            self.assertEqual(crit_last["rules"]["CRIT_2_LIQ_NEAR_CONDITIONAL"]["slices"]["Ex-STRK"]["n_triggered"], 0)
            self.assertEqual(crit_last["blackbox_waves_92h"]["n_eff_liq_waves"], 1)
            self.assertTrue(crit_last["blackbox_waves_92h"]["underpowered_liq_n_eff_lt_5"])

    def test_h43_09_e2_slippage_and_rust_sentinel_sanitization(self) -> None:
        r0, xb0, ex0 = h43_09_e2_extra_e8(10 * E8, 100 * E8)
        r1, xb1, ex1 = h43_09_e2_extra_e8(60 * E8, 100 * E8)
        r2, xb2, ex2 = h43_09_e2_extra_e8(200 * E8, 100 * E8)
        self.assertAlmostEqual(r0, 0.10, places=6); self.assertEqual((xb0, ex0), (0.0, 0))
        self.assertAlmostEqual(r1, 0.60, places=6); self.assertAlmostEqual(xb1, 2.0, places=6); self.assertGreater(ex1, 0)
        self.assertAlmostEqual(r2, 2.00, places=6); self.assertAlmostEqual(xb2, 25.0, places=6); self.assertGreater(ex2, ex1)
        with tempfile.TemporaryDirectory() as td:
            vault = _build_synthetic_mini_vault(Path(td))
            tr_path = vault / "M3_Ref" / "trades.jsonl"
            rows = [json.loads(ln) for ln in tr_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
            rows[0]["age_at_max_mae_s"] = 4294967295
            rows[0]["best_upnl_after_200bp_bps"] = -2147483648
            _write_jsonl(tr_path, rows)
            led = load_zombie_ledger(vault)
            p0 = next(p for p in led["positions"] if p["arm"] == "M3Ref" and p["trade_id"] == 1)
            self.assertIsNone(p0["age_at_max_mae_s"])
            self.assertIsNone(p0["best_upnl_after_200bp_bps"])
            self.assertEqual(led["meta"]["ls01_open_complete_count"], led["meta"]["open_count"])


if __name__ == "__main__":
    unittest.main()
