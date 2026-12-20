"""Adversarial QA & Red-Team test suite for VORTEX 118.6h K=0 audit."""
from __future__ import annotations

import ast, contextlib, io, json, math, os, py_compile, re, sys, tempfile, unittest

sys.dont_write_bytecode = True

RESEARCH_DIR = os.path.dirname(os.path.abspath(__file__))
PKG_DIR = os.path.join(RESEARCH_DIR, "lab_v421_118h")
AUDIT_PATH = os.path.join(RESEARCH_DIR, "audit_v421_118h_iso_patterns.py")
TEST_PATH = os.path.abspath(__file__)
if RESEARCH_DIR not in sys.path:
    sys.path.insert(0, RESEARCH_DIR)

import audit_v421_118h_iso_patterns as audit  # noqa: E402
from lab_v421_118h import ARMS_11, K_BUDGET_SPENT, M_CUM_RESEARCH_UNTOUCHED, SCALE_E8, TAGS, TIER_W0_E8, TIERS_4, TRACK_B_SPLIT_PULSE  # noqa: E402
from lab_v421_118h.loader_118h import load_snapshot  # noqa: E402
from lab_v421_118h.mod_b_iso_census_taxonomy import _p1_archetypes, _p3_cluster_metrics, compute_auroc_ties  # noqa: E402
from lab_v421_118h.mod_c_survivors_micro_1hz import _auroc_ties, _bb_features, _compute_mae_ladder  # noqa: E402
from lab_v421_118h.mod_d_report_118h import render_report_md  # noqa: E402

_FORBIDDEN_TOKENS = (
    "lab_v43_" + "antiliq", "CPE_L1_" + "COLLAPSE", "CPE_COMBO_" + "L1_FLOW", "LAB_V43_ANTILIQ_" + "V2_72H_PREREG_REPORT",
    "lab_v43_" + "iso_deep", "M3_FAST_DROP_" + "500_15M", "M3_SILENT_" + "GRINDER_945", "LAB_V43_ISO_" + "DEEP_98H_REPORT",
)
_NET_SUBPROC = frozenset(("urllib", "http", "socket", "subprocess", "ftplib", "smtplib", "ssl"))
_START_NS = 1_700_000_000_000_000_000


def _pkg_files() -> list[str]:
    return sorted(os.path.join(PKG_DIR, f) for f in os.listdir(PKG_DIR) if f.endswith(".py"))


def _mk_trade(arm: str, tier: str, sym: str, side: str, pid: str, reason: str, ets: int, cts: int, net: int, ep: int = 10, cp: int = 20, **kw) -> dict:
    fee, fund = int(kw.pop("fee_e8", 100_000)), int(kw.pop("funding_e8", 0))
    row = {
        "arm": arm, "tier": tier, "symbol": sym, "side": side, "pos_id": pid, "exit_reason": reason,
        "is_breakeven_decay": False, "entry_ts_ns": ets, "close_ts_ns": cts, "entry_pulse": ep, "close_pulse": cp,
        "hold_s": float(cts - ets) / 1e9, "entry_px_e8": 100 * SCALE_E8, "exit_px_e8": 105 * SCALE_E8,
        "notional_e8": 50 * SCALE_E8, "net_pnl_e8": net, "gross_pnl_e8": net + fee + fund, "fee_e8": fee, "funding_e8": fund,
        "mae_bps": 1000.0, "mfe_bps": 50.0, "sec_to_mae_200_bp": 100, "sec_to_mae_500_bp": 200, "sec_to_mae_945_bp": 400,
        "sec_to_mae_1500_bp": None, "best_recovery_after_500bp_bps": -300.0, "upnl_at_30m_bps": -500.0,
        "funding_cuts_count": 0, "fill_ratio": 1.0, "partial_fills": 0, "tick_bps": 1.0, "spread_byb": 2.0, "score_3f": 1.0, "u_bin_bps": 2.0,
    }
    row.update(kw)
    return row


def _mk_open(arm: str, tier: str, sym: str, side: str, pid: str, ets: int, upnl: int = 0, **kw) -> dict:
    row = {
        "arm": arm, "tier": tier, "symbol": sym, "side": side, "pos_id": pid, "entry_ts_ns": ets,
        "entry_pulse": kw.pop("entry_pulse", 10), "entry_px_e8": 100 * SCALE_E8, "notional_e8": 50 * SCALE_E8,
        "upnl_e8": upnl, "upnl_bps": upnl * 10000.0 / (50 * SCALE_E8), "dliq_pct": 5.0, "mae_bps": 1000.0,
        "open_realized_drag_e8": 0, "sec_to_mae_200_bp": 100, "sec_to_mae_500_bp": 200, "sec_to_mae_945_bp": 400, "sec_to_mae_1500_bp": None,
    }
    row.update(kw)
    return row


def _empty_snap(pulse: int = 7117) -> dict:
    ports = {(a, t): {
        "arm": a, "tier": t, "w0_e8": TIER_W0_E8[t], "equity_e8": TIER_W0_E8[t], "wallet_e8": TIER_W0_E8[t],
        "realized_e8": 0, "upnl_e8": 0, "vault_locked_e8": 0, "liq_debt_accum_e8": 0, "liq_debt_paid_e8": 0,
        "liq_debt_outstanding_e8": 0, "cycle_count": 0, "g_c_e8": 0, "l_red_e8": 0, "open_positions": [],
    } for a in ARMS_11 for t in TIERS_4}
    return {
        "snap_dir": "synthetic", "run_id": "synth", "pulse": pulse, "start_ts_ns": _START_NS,
        "last_ts_ns": _START_NS + pulse * 60_000_000_000, "duration_h": pulse / 60.0,
        "disk": {"total_bytes": 1048576, "total_mib": 1.0, "by_kind_bytes": {"events": 524288}},
        "integrity": {
            "portfolios_found": 44, "max_abs_drift_e8": 0, "state_drift_e8": 0, "open_pos_drift_e8": 0,
            "closed_trade_internal_drift_e8": 0, "pulse_gaps": 0, "corrupt_jsonl_lines": 0, "mid_e8_cov_pct": 100.0,
            "market_series_cov_pct": {k: 100.0 for k in ("mid_e8", "mark_e8", "index_e8", "bid_e8", "ask_e8", "vol", "hawkes")},
            "echo_zero": 0, "future_samples_dropped_total": 0, "feeder_healthy_pulses": pulse, "feeder_reconnections": 0, "feeder_gaps_gt_90s": 0,
        },
        "portfolios": ports, "trades": [], "flushes": [], "blackboxes": [], "shield_vetoes_post": [], "market_1m": {},
    }


class TestFirewallAndSelfTest(unittest.TestCase):
    """Double AST firewall, forbidden-token veto, and K=0 self-test checks."""

    def test_ast_and_source_double_firewall(self) -> None:
        allowed_roots = set(sys.stdlib_module_names) | {"lab_v421_118h"}
        for path in [AUDIT_PATH, *_pkg_files()]:
            with open(path, "r", encoding="utf-8") as fh:
                src = fh.read()
            src_lo = src.lower()
            for tok in _FORBIDDEN_TOKENS:
                self.assertNotIn(tok.lower(), src_lo, f"{path} leaked token {tok}")
            for node in ast.walk(ast.parse(src, filename=path)):
                if isinstance(node, ast.Import):
                    for al in node.names:
                        root = al.name.split(".")[0]
                        self.assertIn(root, allowed_roots, f"disallowed import {al.name} in {path}")
                        self.assertNotIn(root, _NET_SUBPROC, f"net/subproc import {al.name} in {path}")
                elif isinstance(node, ast.ImportFrom):
                    if node.level == 0:
                        root = (node.module or "").split(".")[0]
                        self.assertIn(root, allowed_roots, f"disallowed from-import {node.module} in {path}")
                        self.assertNotIn(root, _NET_SUBPROC, f"net/subproc from-import {node.module} in {path}")
                    for al in node.names:
                        for tok in _FORBIDDEN_TOKENS:
                            self.assertNotIn(tok.lower(), al.name.lower())
                elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                    for tok in _FORBIDDEN_TOKENS:
                        self.assertNotIn(tok.lower(), node.value.lower())
                elif isinstance(node, (ast.Name, ast.Attribute)):
                    ident = (node.id if isinstance(node, ast.Name) else node.attr).lower()
                    for tok in _FORBIDDEN_TOKENS:
                        self.assertNotIn(tok.lower(), ident)

    def test_firewall_constants_and_self_test(self) -> None:
        self.assertEqual(K_BUDGET_SPENT, 0)
        self.assertEqual(M_CUM_RESEARCH_UNTOUCHED, 399)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(audit.run_self_test(), 0)
        res = json.loads(buf.getvalue().strip())
        self.assertTrue(res["self_test_pass"])
        self.assertEqual(res["max_abs_drift_e8"], 0)
        self.assertEqual(res["non_finite_float_count"], 0)
        payload = audit._assemble_payload(audit._build_synthetic_snapshot(7117, True), audit._build_synthetic_snapshot(5890, False))
        fw = payload["firewall"]
        self.assertEqual(fw["k_budget_spent"], 0)
        self.assertEqual(fw["thresholds_proposed"], [])
        self.assertEqual(fw["m_cum_research_untouched"], 399)
        self.assertTrue(fw["dual_zero_peeking_pass"])


class TestLoaderAndE8Conservation(unittest.TestCase):
    """Disk loader edge cases and strict E8 integer conservation."""

    def test_synthetic_vault_disk_and_conservation(self) -> None:
        t0, trig_ts = _START_NS, _START_NS + 300_000_000_000
        tr_spec = [
            ("M1_FortressV3", "SOLUSDT", "Short", "f3_liq", "IsolatedLiquidation", t0 + 60_000_000_000, trig_ts, 2, 6, -5_000_000, 100_000),
            ("M1_FortressV3", "SOLUSDT", "Short", "f3_tp", "TakeProfitSv", t0, t0 + 120_000_000_000, 1, 3, 2_000_000, 100_000),
            ("M4_FortressV3", "EDENUSDT", "Long", "ed_liq", "IsolatedLiquidation", t0, t0 + 36_000_000_000_000, 1, 601, -4_000_000, 100_000),
            ("M1_CycleV1", "SOLUSDT", "Short", "v1_liq", "IsolatedLiquidation", t0 + 60_000_000_000, trig_ts, 2, 6, -5_000_000, 100_000),
            ("M1_CycleV2", "SOLUSDT", "Short", "v2_liq", "IsolatedLiquidation", t0 + 60_000_000_000, trig_ts, 2, 6, -5_000_000, 100_000),
            ("M3_CycleV1", "EDENUSDT", "Long", "m3_tp", "TakeProfitSv", t0 + 18_000_000_000_000, t0 + 54_000_000_000_000, 301, 901, 1_000_000, 50_000),
        ]
        trades_rows = [
            {"arm": a, "tier": "Tier100", "symbol": s, "side": sd, "pos_id": pid, "exit_reason": er, "entry_ts_ns": ets,
             "close_ts_ns": cts, "entry_pulse": ep, "close_pulse": cp, "gross_pnl_e8": g, "fee_e8": f, "funding_e8": 0, "net_pnl_e8": g - f}
            for a, s, sd, pid, er, ets, cts, ep, cp, g, f in tr_spec
        ]
        real_map = {("M1_FortressV3", "Tier100"): -3_250_000, ("M4_FortressV3", "Tier100"): -4_100_000,
                    ("M1_CycleV1", "Tier100"): -5_100_000, ("M1_CycleV2", "Tier100"): -5_100_000, ("M3_CycleV1", "Tier100"): 950_000}
        arms_state = {}
        for arm in ARMS_11:
            arms_state[arm] = {"tiers": {}}
            for tier in TIERS_4:
                w0, real = TIER_W0_E8[tier], real_map.get((arm, tier), 0)
                upnl = -1_000_000 if (arm, tier) == ("M1_FortressV3", "Tier100") else 0
                ops = [{"pos_id": "open_sol", "symbol": "SOLUSDT", "side": "Short", "entry_ts_ns": t0, "entry_px_e8": 100 * SCALE_E8,
                        "qty_e8": 50_000_000, "mark_px_e8": 100 * SCALE_E8, "liq_px_e8": 105 * SCALE_E8, "upnl_e8": upnl,
                        "open_realized_drag_e8": -50_000}] if upnl else []
                ps = {"w0_e8": w0, "realized_net_e8": real, "upnl_e8": upnl, "equity_e8": w0 + real + upnl,
                      "wallet_e8": w0 + real, "vault_locked_e8": 0, "open_positions": ops}
                if (arm, tier) == ("M1_CycleV1", "Tier100"):
                    ps.update({"liq_debt_accum_e8": 5_100_000, "liq_debt_paid_e8": 1_500_000, "liq_debt_outstanding_e8": 3_600_000})
                arms_state[arm]["tiers"][tier] = ps
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, "latest_state.json"), "w", encoding="utf-8") as fh:
                json.dump({"run_id": "vault_test", "pulse_seq": 6, "start_ts_ns": t0, "last_ts_ns": trig_ts, "arms": arms_state}, fh)
            with open(os.path.join(td, "trades.jsonl"), "w", encoding="utf-8") as fh:
                fh.writelines(json.dumps(tr) + "\n" for tr in trades_rows)
            with open(os.path.join(td, "market_1m.jsonl"), "w", encoding="utf-8") as fh:
                for p in range(1, 7):
                    sm = (100 + p - 1) * SCALE_E8
                    fh.write(json.dumps({"pulse_seq": p, "ts_ns": t0 + (p - 1) * 60_000_000_000, "symbols": {
                        "BTCUSDT": {"mid_e8": (100 + p) * SCALE_E8, "mark_e8": 100 * SCALE_E8, "index_e8": 100 * SCALE_E8,
                                    "bid_e8": 99 * SCALE_E8, "ask_e8": 101 * SCALE_E8, "buy_vol_1m_e8": SCALE_E8, "max_hawkes_rho_1m": 0.1},
                        "SOLUSDT": {"mid_e8": sm, "high_mid_e8": 110 * SCALE_E8 if p == 3 else sm, "low_mid_e8": sm, "mark_e8": sm,
                                    "index_e8": sm, "bid_e8": sm - 10_000, "ask_e8": sm + 10_000, "buy_vol_1m_e8": SCALE_E8, "max_hawkes_rho_1m": 0.1},
                        "EDENUSDT": {"mid_e8": (10 + p) * SCALE_E8, "mark_e8": 10 * SCALE_E8, "index_e8": 10 * SCALE_E8,
                                     "bid_e8": 9 * SCALE_E8, "ask_e8": 11 * SCALE_E8, "buy_vol_1m_e8": SCALE_E8, "max_hawkes_rho_1m": 0.1},
                    }}) + "\n")
            bb_samples = [{"ts_ns": trig_ts - (9 - i) * 1_000_000_000, "mid_e8": (100 + i) * SCALE_E8, "mark_e8": (100 + i) * SCALE_E8,
                           "bid_e8": (100 + i) * SCALE_E8 - 10_000, "ask_e8": (100 + i) * SCALE_E8 + 10_000,
                           "bid_l1_e8": 10 * SCALE_E8, "ask_l1_e8": 10 * SCALE_E8} for i in range(10)] + [
                {"ts_ns": trig_ts + k * 1_000_000_000, "mid_e8": 999 * SCALE_E8, "mark_e8": 999 * SCALE_E8,
                 "bid_e8": 998 * SCALE_E8, "ask_e8": 999 * SCALE_E8, "bid_l1_e8": SCALE_E8, "ask_l1_e8": SCALE_E8} for k in (1, 2)]
            evs = [
                {"kind": "vault_sweep", "arm": "M1_Ref", "tier": "Tier100", "ts_ns": t0 + 240_000_000_000, "vault_locked_after_e8": 12_345_678},
                {"kind": "cycle_flush", "arm": "M1_CycleV1", "tier": "Tier100", "pulse_seq": 6, "ts_ns": trig_ts, "cycle_num": 1,
                 "l_red_e8": 2_000_000, "g_c_e8": 10_000_000, "vlock_delta_e8": 3_000_000, "debt_paid_e8": 1_500_000, "capital_retained_e8": 5_000_000, "drift_e8": 0},
                {"kind": "flight_blackbox_60s", "arm": "M1_FortressV3", "tier": "Tier100", "symbol": "SOLUSDT", "side": "Short",
                 "pos_id": "f3_liq", "trigger": "isolated_liquidation", "trigger_ts_ns": trig_ts, "pulse_seq": 6, "samples": bb_samples},
            ]
            with open(os.path.join(td, "events.jsonl"), "w", encoding="utf-8") as fh:
                fh.writelines(json.dumps(ev) + "\n" for ev in evs)
            snap = load_snapshot(td, load_market=True, load_blackbox=True)
        self.assertEqual((snap["integrity"]["portfolios_found"], snap["integrity"]["max_abs_drift_e8"], snap["integrity"]["pulse_gaps"]), (44, 0, 0))
        self.assertEqual(snap["integrity"]["future_samples_dropped_total"], 2)
        self.assertEqual(snap["portfolios"][("M1_Ref", "Tier100")]["vault_locked_e8"], 12_345_678)
        self.assertEqual(snap["flushes"][0]["wallet_reinvest_e8"], 3_500_000)
        op = snap["portfolios"][("M1_FortressV3", "Tier100")]["open_positions"][0]
        self.assertEqual(op["notional_e8"], 50 * SCALE_E8)
        self.assertAlmostEqual(op["dliq_pct"], 5.0, places=6)
        self.assertAlmostEqual(op["mae_bps"], 1000.0, places=6)
        self.assertEqual(len(snap["blackboxes"][0]["samples"]), 10)
        payload = audit._assemble_payload(snap, _empty_snap(5))
        self.assertEqual((payload["max_abs_drift_e8"], payload["non_finite_float_count"]), (0, 0))
        mb = payload["mod_b"]
        cen, nf = mb["census"]["full_118h"]["cohorts"], mb["neff_clustering"]
        for ck, clk, lk in (("All-11", "all_clusters_118h", "all11_loss_e8"), ("dedup_ex_v2", "dedup_clusters_118h", "dedup_loss_e8"), ("F3", "f3_clusters_118h", "f3_loss_e8")):
            self.assertEqual((sum(c[lk] for c in nf[clk]), sum(c["trades_count"] for c in nf[clk])), (cen[ck]["liq_loss_e8"], cen[ck]["liqs"]))
        for cn in ("dedup_ex_v2", "F3"):
            p1 = mb["patterns"]["p1_death_archetypes"][cn]["global"]
            self.assertEqual((sum(a["count"] for a in p1["archetypes"].values()), sum(a["loss_e8"] for a in p1["archetypes"].values())), (p1["total_liqs"], p1["total_loss_e8"]))
            for ax in mb["patterns"]["p2_utc_seasonality"][cn]["global"].values():
                self.assertEqual((sum(s["total_trades"] for s in ax["sessions"].values()), sum(s["liqs"] for s in ax["sessions"].values())), (ax["total_trades"], ax["total_liqs"]))
            p3 = mb["patterns"]["p3_market_synchrony"][cn]["global"]
            self.assertEqual(p3["BETA_WAVE_SYNCHRONIZED"]["n_eff"] + p3["IDIOSYNCRATIC_SOLO_SQUEEZE"]["n_eff"], p3["total_n_eff"])

    def test_pulse_seq_gap_detection(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, "market_1m.jsonl"), "w", encoding="utf-8") as fh:
                for p in (1, 2, 4):
                    fh.write(json.dumps({"pulse_seq": p, "ts_ns": _START_NS + p * 60_000_000_000, "symbols": {"BTCUSDT": {"mid_e8": 100 * SCALE_E8}}}) + "\n")
            snap = load_snapshot(td, load_market=True, load_blackbox=False)
        self.assertEqual(snap["integrity"]["pulse_gaps"], 1)


class TestAlgorithmsAndReport(unittest.TestCase):
    """Verify F3/V1 divergence, flushes, P1/P3, AUROC ties, 1Hz causality, Manski, MD."""

    def test_f3_vs_v1_divergence_and_cycle_flush_autopsy(self) -> None:
        s98, s118 = _empty_snap(TRACK_B_SPLIT_PULSE), _empty_snap(6200)
        t_ref = _START_NS + 6000 * 60_000_000_000
        s118["trades"].extend([
            _mk_trade("M1_FortressV3", "Tier100", "SOLUSDT", "Short", "f3_veto", "IsolatedLiquidation", t_ref, t_ref + 600_000_000_000, -5_000_000, 6000, 6010),
            _mk_trade("M4_FortressV3", "Tier1000", "LINKUSDT", "Long", "f3_occ", "IsolatedLiquidation", t_ref, t_ref + 600_000_000_000, -8_000_000, 6000, 6010),
            _mk_trade("M1_CycleV1", "Tier100", "AAVEUSDT", "Long", "pre_liq", "IsolatedLiquidation", t_ref - 5_000_000_000_000, t_ref - 3_600_000_000_000, -2_000_000, 5910, 5940),
            _mk_trade("M1_CycleV1", "Tier100", "AAVEUSDT", "Long", "post1", "IsolatedLiquidation", t_ref + 600_000_000_000, t_ref + 3_600_000_000_000, -2_000_000, 6010, 6060),
            _mk_trade("M1_CycleV1", "Tier100", "DOTUSDT", "Short", "post2", "IsolatedLiquidation", t_ref + 1_200_000_000_000, t_ref + 7_200_000_000_000, -3_000_000, 6020, 6120),
            _mk_trade("M1_CycleV1", "Tier100", "NEARUSDT", "Long", "out6h", "IsolatedLiquidation", t_ref + 1_800_000_000_000, t_ref + 25_000_000_000_000, -1_000_000, 6030, 6190),
        ])
        s118["portfolios"][("M4_CycleV1", "Tier1000")]["open_positions"].append(_mk_open("M4_CycleV1", "Tier1000", "LINKUSDT", "Long", "v1_old", t_ref - 300_000_000_000, -500_000))
        s118["portfolios"][("M4_CycleV1", "Tier1000")]["upnl_e8"] = -500_000
        s118["shield_vetoes_post"].append((t_ref - 5_000_000_000, 6000, "M1_CycleV1", "SOLUSDT", "Short", "side_cap"))
        s118["flushes"].append({
            "arm": "M1_CycleV1", "tier": "Tier100", "pulse": 6000, "ts_ns": t_ref, "cycle_num": 1, "l_red_e8": 2_000_000,
            "g_c_e8": 10_000_000, "ratio_pct": 20.0, "vlock_delta_e8": 4_000_000, "debt_paid_e8": 2_000_000, "wallet_reinvest_e8": 2_000_000, "closed_count": 1, "drift_e8": 0,
        })
        for arm, tier, real in (("M1_FortressV3", "Tier100", -5_000_000), ("M4_FortressV3", "Tier1000", -8_000_000), ("M1_CycleV1", "Tier100", -8_000_000), ("M4_CycleV1", "Tier1000", 0)):
            p = s118["portfolios"][(arm, tier)]
            p["realized_e8"], p["wallet_e8"], p["equity_e8"] = real, p["w0_e8"] + real, p["w0_e8"] + real + p["upnl_e8"]
        ma = audit.compute_mod_a(s118, s98)
        causes = {x["pos_id"]: x["mechanical_cause"] for x in ma["f3_vs_v1_divergence_p_gt_5890"]["f3_exclusive_liqs"]}
        self.assertEqual(causes["f3_veto"], "counterpart_shield_veto:side_cap")
        self.assertEqual(causes["f3_occ"], "counterpart_slot_or_position_occupied")
        fl = ma["cycle_flush_autopsy"]["flushes"][0]
        self.assertEqual((fl["computed_flush_drift_e8"], fl["unlock_trigger"], fl["post_6h_liq_count"]), (0, "prior_isolated_liq", 2))

    def test_archetypes_bounces_and_beta_vs_idiosyncratic(self) -> None:
        t0 = _START_NS
        liqs = [_mk_trade("M1_FortressV3", "Tier100", "SOLUSDT", "Short", f"a{i}", "IsolatedLiquidation", t0, t0 + int(hs * 1e9), -1_000_000, best_recovery_after_500bp_bps=rec)
                for i, (hs, rec) in enumerate([(7200.0, -401.0), (7201.0, -400.0), (43200.0, -250.0), (43201.0, 0.0), (129601.0, 0.1)])]
        p1 = _p1_archetypes(liqs)
        self.assertEqual({k: v["count"] for k, v in p1["archetypes"].items()}, {"FLASH_CRASH": 1, "INTRADAY_TREND": 2, "OVERNIGHT_GRIND": 1, "VETERAN_ZOMBIE": 1})
        self.assertEqual(sum(v["bounce_ge_100bp_cnt"] for v in p1["archetypes"].values()), 4)
        self.assertEqual(sum(v["bounce_ge_250bp_cnt"] for v in p1["archetypes"].values()), 3)
        self.assertEqual(sum(v["rec_gt_0_cnt"] for v in p1["archetypes"].values()), 1)
        syms = ["BTCUSDT"] + [f"ALT{i:02d}USDT" for i in range(1, 23)] + ["EDENUSDT"]
        ts_s = [t0 // 1_000_000_000 + m * 60 for m in range(41)]
        mkt = {s: {"ts_s": ts_s, "mid_e8": [100 * SCALE_E8 - m * 100_000 for m in range(21)] + [
            (100 * SCALE_E8 + (m - 20) * 5_000_000 if s == "EDENUSDT" else 98 * SCALE_E8 - (m - 20) * 100_000) for m in range(21, 41)]} for s in syms}
        cl_b = {"cluster_id": "C1", "symbol": "ALT01USDT", "side": "Long", "loss_e8": 100, "trades_count": 1, "entry_ts_ns": t0, "close_ts_ns": t0 + 1200_000_000_000}
        cl_i = {"cluster_id": "C2", "symbol": "EDENUSDT", "side": "Short", "loss_e8": 100, "trades_count": 1, "entry_ts_ns": t0 + 1260_000_000_000, "close_ts_ns": t0 + 2400_000_000_000}
        self.assertEqual(_p3_cluster_metrics(cl_b, mkt, "BTCUSDT")["class"], "BETA_WAVE_SYNCHRONIZED")
        self.assertEqual(_p3_cluster_metrics(cl_i, mkt, "BTCUSDT")["class"], "IDIOSYNCRATIC_SOLO_SQUEEZE")

    def test_auroc_ties_and_1hz_causal_bb_features(self) -> None:
        for fn in (compute_auroc_ties, _auroc_ties):
            self.assertAlmostEqual(fn([1.0, 2.0, 2.0], [2.0, 3.0]), 1.0 / 6.0, places=12)
            self.assertAlmostEqual(fn([2.0, 2.0], [2.0, 2.0]), 0.5, places=12)
            self.assertEqual((fn([5.0, 6.0], [1.0, 2.0]), fn([1.0, 2.0], [5.0, 6.0])), (1.0, 0.0))
            self.assertIsNone(fn([], [1.0]))
        trig_ns = 100 * 1_000_000_000
        causal = [(trig_ns - (59 - i) * 1_000_000_000, int((100.0 + i / 59.0) * SCALE_E8), int((100.0 + i / 59.0) * SCALE_E8),
                   int((100.0 + i / 59.0) * SCALE_E8) - (3_000_000 if i >= 50 else 1_000_000),
                   int((100.0 + i / 59.0) * SCALE_E8) + (3_000_000 if i >= 50 else 1_000_000),
                   (20 if i >= 50 else 10) * SCALE_E8, (5 if i >= 50 else 10) * SCALE_E8) for i in range(60)]
        future = [(trig_ns + k * 1_000_000_000, 999 * SCALE_E8, 999 * SCALE_E8, 990 * SCALE_E8, 1008 * SCALE_E8, SCALE_E8, 99 * SCALE_E8) for k in (1, 2, 3)]
        f_full, drop = _bb_features({"trigger_ts_ns": trig_ns, "side": "Short", "samples": causal + future})
        f_clean, drop0 = _bb_features({"trigger_ts_ns": trig_ns, "side": "Short", "samples": causal})
        self.assertEqual((drop, drop0, f_full), (3, 0, f_clean))
        self.assertAlmostEqual(f_full["delta_mid_60s_bps"], 100.0, places=4)
        self.assertAlmostEqual(f_full["book_imbalance_adverse_log_l1"], math.log(4.0), places=6)
        self.assertAlmostEqual(f_full["spread_expansion_ratio"], 3.0, places=6)

    def test_manski_h43_03_t2liq_monotonicity_and_report_determinism(self) -> None:
        t0 = _START_NS
        trades = [_mk_trade("M1_FortressV3", "Tier100", "SOLUSDT", "Short", f"l{i}", "IsolatedLiquidation", t0, t0 + 1_200_000_000_000,
                            -1_000_000, mae_bps=1600.0 if i == 0 else 1000.0, sec_to_mae_200_bp=100, sec_to_mae_500_bp=200,
                            sec_to_mae_945_bp=400, sec_to_mae_1500_bp=900 if i == 0 else None) for i in range(3)] + [
            _mk_trade("M1_FortressV3", "Tier100", "SOLUSDT", "Short", "tp945", "TakeProfitSv", t0, t0 + 1_200_000_000_000,
                      100_000, mae_bps=1000.0, sec_to_mae_200_bp=100, sec_to_mae_500_bp=200, sec_to_mae_945_bp=400),
        ] + [_mk_trade("M1_FortressV3", "Tier100", "SOLUSDT", "Short", f"tp5_{i}", "TakeProfitSv", t0, t0 + 1_200_000_000_000,
                       100_000, mae_bps=600.0, sec_to_mae_200_bp=100, sec_to_mae_500_bp=200, sec_to_mae_945_bp=None) for i in range(6)]
        open_pos = [
            _mk_open("M1_FortressV3", "Tier100", "SOLUSDT", "Short", "op1", t0, mae_bps=1000.0, sec_to_mae_200_bp=100, sec_to_mae_500_bp=200, sec_to_mae_945_bp=400),
            _mk_open("M4_FortressV3", "Tier100", "EDENUSDT", "Long", "op_e1", t0, mae_bps=1000.0, sec_to_mae_200_bp=100, sec_to_mae_500_bp=200, sec_to_mae_945_bp=400),
            _mk_open("M4_FortressV3", "Tier100", "EDENUSDT", "Long", "op_e2", t0, mae_bps=1000.0, sec_to_mae_200_bp=100, sec_to_mae_500_bp=200, sec_to_mae_945_bp=400),
        ]
        ladder, h43, drift = _compute_mae_ladder(trades, open_pos)
        self.assertEqual(drift, 0)
        self.assertEqual(h43["F3_945_ex_eden"]["status"], "RESOLVED_ABOVE_BE")
        self.assertEqual(h43["F3_500_ex_eden"]["status"], "RESOLVED_BELOW_BE")
        self.assertEqual(h43["F3_945_global"]["status"], "CENSORED_STRADDLES_BE")
        f3_ex = ladder["F3"]["ex_eden"]
        t2s = [f3_ex[lvl]["t2liq_p50_m"] for lvl in ("200", "500", "945", "1500")]
        self.assertTrue(all(t2s[i] >= t2s[i + 1] for i in range(3)))
        for lvl in ("200", "500", "945", "1500"):
            self.assertLessEqual(f3_ex[lvl]["manski_lo"], f3_ex[lvl]["manski_hi"])
        payload = audit._assemble_payload(audit._build_synthetic_snapshot(7117, True), audit._build_synthetic_snapshot(5890, False))
        md1, md2 = render_report_md(payload), render_report_md(payload)
        self.assertEqual(md1, md2)
        self.assertLessEqual(len(md1.encode("utf-8")), 25600)
        for tag in TAGS:
            self.assertIn(tag, md1)
        self.assertNotIn("NaN", md1)
        self.assertNotIn("Inf", md1)
        self.assertIsNone(re.search(r"(?<![A-Za-z])(?:nan|[-+]?inf(?:inity)?)(?![A-Za-z])", md1, re.I))


class TestHygiene(unittest.TestCase):
    """Line limits, UTF-8/LF hygiene, 0 __pycache__, and py_compile validation."""

    def test_line_counts_encoding_pyc_and_compile(self) -> None:
        limits = {"__init__.py": 40, "audit_v421_118h_iso_patterns.py": 280, "test_audit_v421_118h_iso_patterns.py": 360}
        with tempfile.TemporaryDirectory() as td:
            for idx, path in enumerate([AUDIT_PATH, TEST_PATH, *_pkg_files()]):
                base = os.path.basename(path)
                with open(path, "rb") as fh:
                    raw = fh.read()
                self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"BOM found in {base}")
                self.assertNotIn(b"\r", raw, f"CR found in {base}")
                self.assertTrue(raw.endswith(b"\n"), f"missing trailing LF in {base}")
                self.assertLessEqual(len(raw.decode("utf-8").splitlines()), limits.get(base, 340), f"line limit exceeded in {base}")
                py_compile.compile(path, cfile=os.path.join(td, f"m{idx}.pyc"), doraise=True)
        for entry in os.scandir(RESEARCH_DIR):
            self.assertNotEqual(entry.name, "__pycache__", "unexpected __pycache__ in scripts/research")
            self.assertFalse(entry.name.endswith(".pyc"))
        for _, dirs, files in os.walk(PKG_DIR):
            self.assertNotIn("__pycache__", dirs)
            self.assertFalse(any(f.endswith(".pyc") for f in files))


if __name__ == "__main__":
    unittest.main()
