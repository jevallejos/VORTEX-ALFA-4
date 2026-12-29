"""Adversarial unit & integration test suite for VORTEX-ALFA-4.4 M3/M5 Defenses Lab."""
from __future__ import annotations

import copy
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

_RESEARCH_DIR = str(Path(__file__).resolve().parent)
if _RESEARCH_DIR not in sys.path:
    sys.path.insert(0, _RESEARCH_DIR)

from lab_v44_m3m5_defenses import (
    BD_RULES, E8, FILL_TIERS, HOUR_NS, MIN_NS, PROMOTION_FORBIDDEN_LT_432H,
    REAL_TIERS, TIER_W0_E8, leg_fee_e8, notional_e8, sanitize_json,
)
from lab_v44_m3m5_defenses.mod_breakeven_decay_sim import make_causal_bc01_checker, run_breakeven_decay_lab, simulate_position_bd
from lab_v44_m3m5_defenses.mod_m3_m5_ledger import load_m3_m5_ledger, read_jsonl_safe
from lab_v44_m3m5_defenses.mod_prune_and_iso_m3m5 import (
    aalen_johansen_recovery_115h, martingale_p_liq_star, run_prune_and_iso_m3m5,
    simulate_167tp_rebuild_e8, simulate_post_liq_defenses_real,
)
from lab_v44_m3m5_defenses.mod_stats_m3m5 import circular_block_bootstrap, newey_west_hac, placebo_bd3_test, run_stats_m3m5

BASE_TS = 1_767_000_000 * 1_000_000_000


def _px(bps: float, ref: int = 100 * E8) -> int:
    return int(round(ref * (1.0 + bps / 10_000.0)))


def _bar(ts_ns: int, pseq: int, lo_bps: float, mid_bps: float, hi_bps: float,
         sp_bps: float = 1.0, l5_usd: float = 5000.0, fr_e8: int = 10_000) -> dict[str, Any]:
    m, lo, hi = _px(mid_bps), _px(lo_bps), _px(hi_bps)
    return {
        "ts_ns": ts_ns, "pulse_seq": pseq, "mid_e8": m, "open_mid_e8": m, "high_mid_e8": hi,
        "low_mid_e8": lo, "close_mid_e8": m, "spread_bps": sp_bps, "spread_max_1m_bps": sp_bps,
        "min_bid_l5_e8": int(l5_usd * E8), "min_ask_l5_e8": int(l5_usd * E8),
        "sigma_60s_bps": 20.0, "funding_rate_e8": fr_e8, "close_oi_e8": 100_000 * E8,
    }


def _make_closed_trade(
    arm: str, tier: str, tid: int, sym: str, side: str, t0: int, t1: int, epx: int, xpx: int, qty_e8: int,
    reason: str = "TakeProfitSv", prule: str = "None", mae: float = 150.0, is_taker_out: bool = False,
    fund_e8: int = 0, opp_l5_e8: int = 5000 * E8,
) -> dict[str, Any]:
    sgn = 1 if side == "Long" else -1
    diff = sgn * (xpx - epx)
    gross = (diff * qty_e8) // E8 if diff >= 0 else -((-diff * qty_e8) // E8)
    f_in, f_out = leg_fee_e8(notional_e8(epx, qty_e8), False), leg_fee_e8(notional_e8(xpx, qty_e8), is_taker_out)
    return {
        "arm": arm, "tier": tier, "trade_id": tid, "symbol": sym, "side": side, "first_fill_ts_ns": t0,
        "close_ts_ns": t1, "hold_ns": t1 - t0, "entry_px_e8": epx, "exit_px_e8": xpx, "qty_e8": qty_e8,
        "fill_ratio": 1.0, "tp_target_bps": 12.0, "sigma_60s_bps": 20.0, "tick_bps": 0.1, "gross_e8": gross,
        "fee_in_e8": f_in, "fee_out_e8": f_out, "funding_e8": fund_e8, "net_e8": gross - f_in - f_out - fund_e8,
        "drift_e8": 0, "exit_reason": reason, "prune_rule": prule, "mfe_bps": 10.0, "mae_bps": mae,
        "exit_opp_l5_e8": opp_l5_e8, "vetoes_caused_while_open": 0, "open_slots_before": 1,
    }


def _build_mini_vault(root: Path, include_m4_decoy: bool = False) -> Path:
    """Create a fast 24h synthetic mini-vault exercising opens, fills, BD, SCAR-LOCK & L2A/L2B."""
    vdir = root / "vault_v4_168h"
    vdir.mkdir(parents=True, exist_ok=True)
    n_mins, syms = 24 * 60, ("SOLUSDT", "OPUSDT", "XLMUSDT")
    mkt_lines: list[str] = []
    for m in range(n_mins):
        ts, s_rows = BASE_TS + m * MIN_NS, []
        for sym in syms:
            if sym == "SOLUSDT":
                if 60 <= m < 240: lo, mid, hi, sp = -165.0, -80.0, -40.0, 2.0
                elif m in (540, 1020): lo, mid, hi, sp = -10.0, -2.5, -1.5, 2.0
                elif m == 600: lo, mid, hi, sp = 1.0, 3.0, 5.2, 4.0
                elif m == 720: lo, mid, hi, sp = 2.0, 5.0, 9.5, 2.0
                elif m == 1080: lo, mid, hi, sp = 1.0, 4.5, 7.5, 1.0
                else: lo, mid, hi, sp = -30.0, -15.0, 0.5, 2.0
                l5 = 5000.0
            elif sym == "OPUSDT":
                lo, mid, hi, sp = ((-650.0, -610.0, -580.0, 5.0) if 180 <= m < 300 else ((-200.0, -150.0, 15.0, 3.0) if m >= 300 else (-100.0, -50.0, -10.0, 3.0)))
                l5 = 120.0
            else:
                lo, mid, hi, sp, l5 = ((-420.0, -350.0, -300.0, 3.0, 200.0) if 120 <= m < 900 else (-500.0, -460.0, -420.0, 3.0, 200.0))
            b = _bar(ts, m + 1, lo, mid, hi, sp, l5)
            s_rows.append({"symbol": sym, **{k: v for k, v in b.items() if k not in ("ts_ns", "pulse_seq")}})
        mkt_lines.append(json.dumps({"ts_ns": ts, "pulse_seq": m + 1, "symbols": s_rows}, separators=(",", ":")))
    (vdir / "market_1m.jsonl").write_text("\n".join(mkt_lines) + "\n", encoding="utf-8")

    epx, qty, eof_ts = 100 * E8, 6 * E8, BASE_TS + (n_mins - 1) * MIN_NS
    arm_data: dict[str, tuple[str, list[dict[str, Any]], list[dict[str, Any]]]] = {
        "M3Ref": ("M3_Ref", [
            _make_closed_trade("M3Ref", "Tier2000", 1, "SOLUSDT", "Long", BASE_TS, BASE_TS + 600 * MIN_NS, epx, _px(4.0), qty, "TakeProfitSv", "BreakevenDecay", 165.0, False, 50_000),
            _make_closed_trade("M3Ref", "Tier2000", 2, "SOLUSDT", "Long", BASE_TS + 360 * MIN_NS, BASE_TS + 1080 * MIN_NS, epx, _px(4.0), qty, "TakeProfitSv", "BreakevenDecay", 165.0, False, 40_000),
            _make_closed_trade("M3Ref", "Tier2000", 3, "XLMUSDT", "Long", BASE_TS + 60 * MIN_NS, BASE_TS + 900 * MIN_NS, epx, _px(-350.0), qty, "PruneEmergency", "Emergency", 420.0, True, 0, 200 * E8),
        ], [
            {"event_type": "funding_settlement", "arm": "M3Ref", "tier": "Tier2000", "trade_id": 1, "ts_ns": BASE_TS + 240 * MIN_NS, "funding_cost_e8": 50_000},
            {"event_type": "prune_action", "arm": "M3Ref", "tier": "Tier2000", "trade_id": 1, "symbol": "SOLUSDT", "side": "Long", "ts_ns": BASE_TS + 485 * MIN_NS, "rule": "BreakevenDecay", "action": "lower_tp_4bp", "cost_e8": 0, "age_secs": 29100.0, "mae_bps": 165.0},
            {"event_type": "prune_action", "arm": "M3Ref", "tier": "Tier2000", "trade_id": 3, "symbol": "XLMUSDT", "side": "Long", "ts_ns": BASE_TS + 900 * MIN_NS, "rule": "Emergency", "action": "chronic_taker_close", "cost_e8": 2_100_000_000, "age_secs": 50400.0, "mae_bps": 420.0},
        ]),
        "M5HeavyRef": ("M5_Heavy_Ref", [
            _make_closed_trade("M5HeavyRef", "Tier2000", 11, "SOLUSDT", "Long", BASE_TS, BASE_TS + 600 * MIN_NS, epx, _px(4.0), qty, "TakeProfitSv", "BreakevenDecay", 165.0, False, 50_000),
            _make_closed_trade("M5HeavyRef", "Tier2000", 12, "OPUSDT", "Long", BASE_TS + 60 * MIN_NS, BASE_TS + 240 * MIN_NS, epx, _px(-610.0), qty, "PruneEmergency", "Emergency", 650.0, True, 0, 120 * E8),
        ], [
            {"event_type": "prune_action", "arm": "M5HeavyRef", "tier": "Tier2000", "trade_id": 12, "symbol": "OPUSDT", "side": "Long", "ts_ns": BASE_TS + 240 * MIN_NS, "rule": "Emergency", "action": "emergency_taker_close", "cost_e8": 3_660_000_000, "age_secs": 10800.0, "mae_bps": 650.0},
            {"event_type": "slot_veto_signal", "arm": "M5HeavyRef", "tier": "Tier2000", "ts_ns": BASE_TS + 530 * MIN_NS},
        ]),
    }
    if include_m4_decoy:
        forb = "Tier" + "500"
        arm_data["M3Ref"][1].append(_make_closed_trade("M3Ref", forb, 99, "SOLUSDT", "Long", BASE_TS, BASE_TS + 120 * MIN_NS, epx, _px(12.0), qty))
        m4_dir = vdir / "M4_Ref"
        m4_dir.mkdir(parents=True, exist_ok=True)
        (m4_dir / "trades.jsonl").write_text(json.dumps(_make_closed_trade("M4Ref", "Tier2000", 777, "BTCUSDT", "Long", BASE_TS, BASE_TS + 120 * MIN_NS, epx, _px(12.0), qty)) + "\n", encoding="utf-8")

    snaps = []
    for arm, (dname, trs, evs) in arm_data.items():
        adir = vdir / dname
        adir.mkdir(parents=True, exist_ok=True)
        (adir / "trades.jsonl").write_text("\n".join(json.dumps(t, separators=(",", ":")) for t in trs) + "\n", encoding="utf-8")
        (adir / "events.jsonl").write_text("\n".join(json.dumps(e, separators=(",", ":")) for e in evs) + "\n", encoding="utf-8")
        snaps.append({
            "arm": arm, "tier": "Tier2000", "wallet_e8": TIER_W0_E8["Tier2000"], "equity_mtm_e8": TIER_W0_E8["Tier2000"],
            "unrealized_pnl_e8": 0, "realized_net_e8": sum(t["net_e8"] for t in trs if t["tier"] == "Tier2000"),
            "fees_e8": 0, "funding_e8": 0, "manual_reserve_e8": 0, "max_abs_drift_e8": 0, "trades_closed": len(trs),
            "wins": 1, "losses": 1, "win_rate": 0.5, "active_slots": 1, "zombies_open": 1, "liquidations_count": 0, "cycles_completed": 0,
        })
    open_pos = [{
        "arm": "M3Ref", "tier": "Tier2000", "trade_id": 4, "symbol": "SOLUSDT", "side": "Long",
        "entry_ts_ns": BASE_TS + 500 * MIN_NS, "hold_secs": (eof_ts - (BASE_TS + 500 * MIN_NS)) / 1e9,
        "entry_px_e8": epx, "mark_px_e8": _px(-15.0), "qty_e8": qty, "fill_ratio_bps": 10000,
        "tp_px_e8": _px(12.0), "liq_px_e8": _px(-1944.5), "upnl_e8": -90_000_000,
        "open_fee_e8": leg_fee_e8(notional_e8(epx, qty), False), "open_fund_e8": 0, "mae_bps": 165.0,
    }]
    if include_m4_decoy:
        snaps.append({"arm": "M4Ref", "tier": "Tier2000", "wallet_e8": TIER_W0_E8["Tier2000"], "max_abs_drift_e8": 0})
        open_pos.append({**open_pos[0], "arm": "M4Ref", "trade_id": 888})
    (vdir / "latest_state.json").write_text(json.dumps({
        "run_id": "synth_test_v44", "engine_version": "4.4-test", "pulse_seq": n_mins,
        "ts_ns": eof_ts, "uptime_secs": n_mins * 60, "global_max_abs_drift_e8": 0,
        "snapshots": snaps, "open_positions": open_pos,
    }, separators=(",", ":")), encoding="utf-8")
    return vdir


class TestLabV44M3M5Defenses(unittest.TestCase):
    def test_01_zero_lookahead_future_mutation(self) -> None:
        """Test 1: Future mutation of bars, funding & vetoes > ts_k produces BIT-FOR-BIT identical replay."""
        n_mins, bars = 24 * 60, []
        for m in range(n_mins):
            if 60 <= m < 240: lo, mid, hi = -160.0, -90.0, -50.0
            elif m in (540, 600): lo, mid, hi = 0.0, 2.0, 3.0
            elif m in (780, 990): lo, mid, hi = 0.0, 2.0, 2.6
            else: lo, mid, hi = -25.0, -10.0, 0.5
            bars.append(_bar(BASE_TS + m * MIN_NS, m + 1, lo, mid, hi, sp_bps=1.0))
        ts_list = [b["ts_ns"] for b in bars]
        k, epx, qty = 17 * 60, 100 * E8, 5 * E8
        ts_k = bars[k]["ts_ns"]
        base_pos: dict[str, Any] = {
            "arm": "M3Ref", "tier": "Tier2000", "family": "M3", "trade_id": 1, "symbol": "SOLUSDT",
            "side": "Long", "is_open": True, "entry_ts_ns": BASE_TS, "end_ts_ns": ts_list[-1],
            "entry_px_e8": epx, "exit_px_e8": epx, "qty_e8": qty, "tp_init_bps": 12.0,
            "fee_in_e8": leg_fee_e8(notional_e8(epx, qty), False), "fee_out_e8": 0, "funding_e8": 0,
            "gross_e8": 0, "net_e8": 0, "exit_reason": "OPEN_CENSORED_115H",
            "funding_events": [(BASE_TS + 4 * HOUR_NS, 250_000), (BASE_TS + 12 * HOUR_NS, 250_000)],
            "bz02": {"be_near_miss_cnt": 0, "best_bbo_after_8h_bps": None, "first_be_touch_ts_ns": None},
        }
        vetos = [BASE_TS + 775 * MIN_NS, BASE_TS + 985 * MIN_NS]
        chk_orig = make_causal_bc01_checker(vetos, [])

        mut_bars, mut_pos = copy.deepcopy(bars), copy.deepcopy(base_pos)
        for j in range(k + 1, n_mins):
            mult = 1.50 if (j % 2 == 0) else 0.50
            mut_bars[j].update({"mid_e8": int(epx * mult), "high_mid_e8": int(epx * 1.55), "low_mid_e8": int(epx * 0.45),
                                "close_mid_e8": int(epx * mult), "spread_bps": 500.0, "funding_rate_e8": 5_000_000})
        mut_pos["funding_events"].extend([(ts_k + MIN_NS, 999_999_999), (ts_k + 3 * HOUR_NS, -888_888_888)])
        chk_mut = make_causal_bc01_checker(vetos + [ts_k + MIN_NS, ts_k + 2 * HOUR_NS], [(ts_k + MIN_NS, ts_k + 4 * HOUR_NS, "Long")] * 6)

        for rule in ("BD1_FUNDING_COMP", "BD2_TWO_STEP_ASYM", "BD3_NEARMISS_TIEBREAK", "BD_COMBO_123"):
            r_orig = simulate_position_bd(base_pos, bars, ts_list, 1000, chk_orig, rule, "FILL_BASE", "M3", end_ts_cap_ns=ts_k)
            r_mut = simulate_position_bd(mut_pos, mut_bars, ts_list, 1000, chk_mut, rule, "FILL_BASE", "M3", end_ts_cap_ns=ts_k)
            self.assertEqual(r_orig, r_mut, f"Look-ahead leak detected in {rule}")
            self.assertTrue(r_orig["touched_bd"])
            if rule == "BD2_TWO_STEP_ASYM":
                self.assertTrue(r_orig["touched_step1_8bp"])
            if rule in ("BD3_NEARMISS_TIEBREAK", "BD_COMBO_123"):
                self.assertTrue(r_orig["bd3_triggered"])

    def test_02_hard_physical_monotonicities(self) -> None:
        """Test 2: FILL_PESS<=BASE<=OPT, Manski_Pess<=Base<=Opt, E0>=E1>=E2, drift==0."""
        with tempfile.TemporaryDirectory() as td:
            ledger = load_m3_m5_ledger(_build_mini_vault(Path(td)))
            bd, pr = run_breakeven_decay_lab(ledger), run_prune_and_iso_m3m5(ledger)
            self.assertTrue(bd["all_fill_tiers_monotonic"])
            self.assertTrue(bd["all_manski_monotonic"])
            for rule in BD_RULES:
                for v in ("M3_ALL", "M5_ALL", "M3M5_ALL", "dedup_physical"):
                    co, cb, cp = bd["grid"][rule]["FILL_OPT"][v], bd["grid"][rule]["FILL_BASE"][v], bd["grid"][rule]["FILL_PESS"][v]
                    self.assertLessEqual(cp["total_net_e8"], cb["total_net_e8"])
                    self.assertLessEqual(cb["total_net_e8"], co["total_net_e8"])
                    self.assertLessEqual(cp["fill_rate_pct"], cb["fill_rate_pct"])
                    self.assertLessEqual(cb["fill_rate_pct"], co["fill_rate_pct"])
                    for ft in FILL_TIERS:
                        c = bd["grid"][rule][ft][v]
                        self.assertLessEqual(c["manski_pess_e8"], c["base_eof_mtm_e8"])
                        self.assertLessEqual(c["base_eof_mtm_e8"], c["manski_opt_e8"])
            l2 = pr["prune_emergency_audit"]["M3M5_ALL"]
            for cls in ("L2A", "L2B", "combined"):
                self.assertTrue(l2[cls]["monotonic_e0_ge_e1_ge_e2"])
                self.assertGreaterEqual(l2[cls]["e0_e8"], l2[cls]["e1_e8"])
                self.assertGreaterEqual(l2[cls]["e1_e8"], l2[cls]["e2_e8"])
            self.assertGreater(l2["L2A"]["slip_e8"], 0)
            self.assertEqual(ledger["meta"]["global_max_abs_drift_e8"], 0)
            self.assertEqual(bd["global_max_abs_drift_e8"], 0)
            self.assertEqual(pr["stress_sim_proxy"]["rebuild_167tp"]["primary_tier2000"]["drift_e8"], 0)

    def test_03_sanity_scar_lock(self) -> None:
        """Test 3: CTRL_SCAR_MINUS2BP destroys net EV on recovering post-8h trades."""
        with tempfile.TemporaryDirectory() as td:
            ledger = load_m3_m5_ledger(_build_mini_vault(Path(td)))
            bd, pr = run_breakeven_decay_lab(ledger), run_prune_and_iso_m3m5(ledger)
            st = run_stats_m3m5(ledger, bd, pr, regime_split_pulse=720)
            self.assertTrue(bd["sanity_scar_lock_reproduced"])
            self.assertLess(bd["grid"]["CTRL_SCAR_MINUS2BP"]["FILL_BASE"]["M3M5_ALL"]["delta_vs_base_e8"], 0)
            self.assertLess(bd["grid"]["CTRL_SCAR_MINUS2BP"]["FILL_BASE"]["dedup_physical"]["delta_vs_base_e8"], 0)
            self.assertTrue(st["summary"]["scar_lock_verified"])
            self.assertEqual(st["bd_candidates"]["CTRL_SCAR_MINUS2BP"]["M3M5_ALL"]["stage1_verdict"], "SCAR_LOCK_NEGATIVE_CONTROL_REPRODUCED")

    def test_04_martingale_and_167tp_closed_form(self) -> None:
        """Test 4: Exact Martingale p_liq*(d) closed form & exact 167-TP rebuild mechanics."""
        for d, exp0, exp50 in ((600.0, 0.30375, 557.5 / 1950.0), (945.0, 0.47625, 902.5 / 1950.0), (1400.0, 0.70375, 1357.5 / 1950.0)):
            self.assertAlmostEqual(martingale_p_liq_star(d, 7.5, 0.0, 0.0, 2000.0), exp0, places=9)
            self.assertAlmostEqual(martingale_p_liq_star(d, 7.5, 0.0, 50.0, 2000.0), exp50, places=9)
        reb = simulate_167tp_rebuild_e8("Tier2000", 12.0)
        self.assertEqual((reb["n_tp_hwm_opw"], reb["decap_deposits_below_w0"], reb["n_tp_no_hwm_large"], reb["drift_e8"]), (167, 0, 223, 0))
        pre = reb["pre_liq_300tp_vault"]
        self.assertGreater(pre["HWM_OPW"]["vl_surv_liq_e8"], pre["HWM_MTM"]["vl_surv_liq_e8"])
        self.assertAlmostEqual(aalen_johansen_recovery_115h([(1.0, "GREEN"), (2.0, "CENSORED"), (3.0, "LIQ"), (4.0, "FORCED_OTHER")])["sum_check_pct"], 100.0, places=5)

    def test_05_m3m5_isolation_zero_forbidden_tier_zero_tp_sac(self) -> None:
        """Test 5: Pure M3/M5 isolation (M4 excluded), zero forbidden tier, TP_Sac == 0% when liqs == 0."""
        forbidden = "Tier" + "500"
        self.assertNotIn(forbidden, REAL_TIERS)
        for py_file in sorted((Path(__file__).resolve().parent / "lab_v44_m3m5_defenses").glob("*.py")):
            self.assertNotIn(forbidden, py_file.read_text(encoding="utf-8"), f"Forbidden tier in {py_file.name}")
        with tempfile.TemporaryDirectory() as td:
            ledger = load_m3_m5_ledger(_build_mini_vault(Path(td), include_m4_decoy=True))
            self.assertEqual(ledger["meta"]["m4_rows_excluded_assertion"], 0)
            self.assertEqual(sum(1 for p in ledger["positions"] if p["arm"].startswith("M4")), 0)
            self.assertEqual(sum(1 for p in ledger["positions"] if p["tier"] == forbidden), 0)
            post_liq = simulate_post_liq_defenses_real(ledger["positions"])
            self.assertEqual(post_liq["liqs_total"], 0)
            self.assertTrue(post_liq["all_zero_sacrifice"])
            for h_key in ("8h", "12h"):
                self.assertEqual((post_liq["post_liq_cooldown"][h_key]["tp_sac_pct"], post_liq["post_liq_cooldown"][h_key]["entries_blocked"]), (0.0, 0))
            self.assertEqual((post_liq["circuit_breaker"]["tp_sac_pct"], post_liq["circuit_breaker"]["entries_blocked"]), (0.0, 0))

    def test_06_integrity_jsonl_firewall_determinism(self) -> None:
        """Test 6: NaN/Inf rejection, truncated/corrupt JSONL tolerance, firewall & 2x SHA-256 determinism."""
        for bad in ({"x": float("nan")}, [1.0, float("inf")], {"neg": float("-inf")}):
            with self.assertRaises(ValueError):
                sanitize_json(bad)
        self.assertTrue(PROMOTION_FORBIDDEN_LT_432H)
        self.assertGreater(newey_west_hac([1.0, 2.0, 3.0, 2.5, 1.5, 2.0, 3.0, 2.5] * 4, auto_andrews=True)["t_stat"], 0.0)
        self.assertEqual(circular_block_bootstrap([1.0, 2.0, -0.5, 3.0] * 6), circular_block_bootstrap([1.0, 2.0, -0.5, 3.0] * 6))
        self.assertEqual((placebo_bd3_test([10, 20, 30], 0, 0)["p_placebo"], placebo_bd3_test([10, 20, 30], 0, 0)["beats_random_p05"]), (1.0, False))
        self.assertTrue(placebo_bd3_test([-100] * 20 + [500, 600], 2, 1100)["beats_random_p05"])

        with tempfile.TemporaryDirectory() as td:
            tpath = Path(td)
            (p_trunc := tpath / "trunc.jsonl").write_text('{"a":1}\n{"a":2}\n{"a":3', encoding="utf-8")
            self.assertEqual((len(read_jsonl_safe(p_trunc)[0]), read_jsonl_safe(p_trunc)[1], read_jsonl_safe(p_trunc)[2]), (2, 1, 0))
            (p_mid := tpath / "mid.jsonl").write_text('{"a":1}\n{BROKEN\n{"a":2}\n', encoding="utf-8")
            self.assertEqual((len(read_jsonl_safe(p_mid)[0]), read_jsonl_safe(p_mid)[1], read_jsonl_safe(p_mid)[2]), (2, 0, 1))

            vdir, digests = _build_mini_vault(tpath), []
            for _ in range(2):
                led = load_m3_m5_ledger(vdir)
                bd, pr = run_breakeven_decay_lab(led), run_prune_and_iso_m3m5(led)
                st = run_stats_m3m5(led, bd, pr, regime_split_pulse=720)
                self.assertTrue(st["meta"]["promotion_forbidden_lt_432h"] and st["summary"]["promotion_forbidden_lt_432h"])
                self.assertEqual(st["prune_candidates"]["L2A_OFF_vs_ON_E1"]["M3M5_ALL"]["stage1_verdict"], "UNDERPOWERED_N_EFF_LIQ_LT_5_NO_PROMOTION")
                payload = {"meta": {k: v for k, v in led["meta"].items() if k != "load_elapsed_s"},
                           "bd": {k: v for k, v in bd.items() if k != "_in_memory"},
                           "pr": {k: v for k, v in pr.items() if k != "_in_memory"}, "st": st}
                digests.append(hashlib.sha256(json.dumps(sanitize_json(payload), sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest())
            self.assertEqual(digests[0], digests[1])


if __name__ == "__main__":
    unittest.main()
