"""Unit & integration test suite for VORTEX-ALFA-4.2.1 168h EOF Forensic Audit."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from audit_v421_168h import (  # noqa: E402
    ALL_11_ARMS, M_CUM_AFTER_1A, M_CUM_AFTER_1B, M_CUM_LIVE, M_CUM_POST_EOF, M_CUM_PREV,
    NS_PER_HOUR, NS_PER_MIN, NS_PER_SEC, SCALE_E8, STANDARD_12, TIER_W0_E8, TIERS_4,
    check_e8_drift, div_trunc, holm_t_crit,
)
from audit_v421_168h.loader_168h import (  # noqa: E402
    AuditSnapshot168h, BarSeries, Blackbox1Hz, PortfolioEOF, TradeRec, load_168h_snapshot,
)
from audit_v421_168h.mod_a_health_m3_h4309 import _nw_stats  # noqa: E402
from audit_v421_168h.mod_b_trackb_1hz_sprexp import (  # noqa: E402
    _auroc_ties, _eval_sprexp_polarity_audit, _exec_px_bps, _placebo_500x, _sim_cut_e8,
)
from audit_v421_168h.mod_c_cycles_escape_e8 import CONFIGS_9, M3_NEG_DIAG_CFG  # noqa: E402
from audit_v421_168h.mod_c_cycles_helpers import (  # noqa: E402
    build_sim_context, placebo_500x, settle_flush_e8, simulate_arm_tier,
)
from audit_v421_168h.mod_d_report_168h import MAX_REPORT_BYTES, render_master_report_md  # noqa: E402
from audit_v421_168h_eof_master import (  # noqa: E402
    _build_synthetic_snapshot, assemble_payload, run_self_test,
)

T0 = 1_760_000_000 * NS_PER_SEC


def _make_bars(syms: tuple[str, ...], n_bars: int, px: int = 100 * SCALE_E8) -> tuple[list[int], list[int], dict[str, BarSeries]]:
    pts = [T0 + i * NS_PER_MIN for i in range(n_bars)]
    pseq = list(range(1, n_bars + 1))
    bars = {
        s: BarSeries(pts, pseq, [px] * n_bars, [px] * n_bars, [px] * n_bars, [px] * n_bars,
                     [500 * SCALE_E8] * n_bars, [500 * SCALE_E8] * n_bars, [20.0] * n_bars)
        for s in syms
    }
    return pts, pseq, bars


def _make_trade(
    arm: str, tier: str, sym: str, side: str, tid: int, pts: list[int],
    ep: int, cp: int, qty_e8: int, gr_e8: int, er: str,
    epx: int = 100 * SCALE_E8, xpx: int = 100 * SCALE_E8, mae: float = 50.0, s500: int | None = None,
) -> TradeRec:
    fi = fo = 200_000
    net = gr_e8 - fi - fo
    return TradeRec(
        f"{arm}|{tier}|{tid}", arm, tier, sym, side, tid, pts[ep], pts[ep], pts[cp], ep + 1, cp + 1,
        epx, xpx, qty_e8, (abs(qty_e8) * abs(epx)) // SCALE_E8, gr_e8, fi, fo, fi + fo, 0, net, 0,
        er, "None", er == "IsolatedLiquidation", er.startswith("TakeProfit"), False, er.startswith("CycleFlush"),
        er == "EndOfStreamMtm", mae, 40.0, 60, s500, None, None, 20.0,
    )


def _make_snap(pts: list[int], pseq: list[int], bars: dict[str, BarSeries], trades: list[TradeRec], bbs: list[Blackbox1Hz] | None = None) -> AuditSnapshot168h:
    pfs = {
        (a, t): PortfolioEOF(a, t, TIER_W0_E8[t], TIER_W0_E8[t], 0, TIER_W0_E8[t], 0, 0, 0, 0, 0, 0, 0, 0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, {})
        for a in ALL_11_ARMS for t in TIERS_4
    }
    reg_h = {a: {t: [] for t in TIERS_4} for a in ("M3_Ref", "M3_CycleV1", "M3_CycleV2")}
    integ = {"max_abs_drift_e8": 0, "portfolios_count": 44, "expected_portfolios": 44}
    fi = {"health_pulses": len(pts), "reconnect_events": [], "reconnect_total": 0, "bybit_reconnects": 0, "binance_bbo_reconnects": 0, "binance_trade_reconnects": 0}
    return AuditSnapshot168h("syn", "syn", 1, len(pts), pts[0], pts[-1], pts[-1], pts, pseq, bars, pfs, trades, bbs or [], [], [], reg_h, [], [], fi, integ, {}, {"total_bytes": 1024, "total_mib": 0.0, "total_gib": 0.0})


class TestAuditV421168hEof(unittest.TestCase):
    def test_e8_math_and_scar_lock_t_crit(self) -> None:
        self.assertEqual(div_trunc(7, 3), 2)
        self.assertEqual(div_trunc(-7, 3), -2)
        self.assertEqual(div_trunc(7, -3), -2)
        self.assertEqual(div_trunc(-7, -3), 2)
        with self.assertRaises(ZeroDivisionError):
            div_trunc(1, 0)
        self.assertEqual(check_e8_drift(100 * SCALE_E8, 95 * SCALE_E8, 15 * SCALE_E8, 10 * SCALE_E8), 0)
        self.assertNotEqual(check_e8_drift(100 * SCALE_E8, 96 * SCALE_E8, 15 * SCALE_E8, 10 * SCALE_E8), 0)
        self.assertEqual(holm_t_crit(M_CUM_LIVE), 4.1705)
        self.assertEqual(holm_t_crit(M_CUM_PREV), 4.2220)
        self.assertEqual(holm_t_crit(M_CUM_AFTER_1A), 4.2231)
        self.assertEqual(holm_t_crit(M_CUM_AFTER_1B), 4.2236)
        self.assertEqual(holm_t_crit(M_CUM_POST_EOF), 4.2263)

    def test_zero_lookahead_1hz_and_causal_1m_ordering(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            vdir = os.path.join(td, "vault")
            for arm in ALL_11_ARMS:
                os.makedirs(os.path.join(vdir, arm), exist_ok=True)
            pts = [T0, T0 + NS_PER_MIN, T0 + 2 * NS_PER_MIN]
            with open(os.path.join(vdir, "market_1m.jsonl"), "w", encoding="utf-8") as fh:
                for i, ts in enumerate(pts):
                    fh.write(json.dumps({"ts_ns": ts, "pulse_seq": i + 1, "symbols": [{"symbol": "ADAUSDT", "open_mid_e8": 100 * SCALE_E8, "high_mid_e8": 102 * SCALE_E8, "low_mid_e8": 98 * SCALE_E8, "close_mid_e8": 100 * SCALE_E8, "min_bid_l1_e8": 100 * SCALE_E8, "min_ask_l1_e8": 100 * SCALE_E8, "sigma_60s_bps": 10.0}]}) + "\n")
            pfs = [{"arm": a, "tier": t, "wallet_e8": TIER_W0_E8[t], "equity_mtm_e8": TIER_W0_E8[t], "unrealized_pnl_e8": 0, "realized_net_e8": 0, "fees_e8": 0, "funding_e8": 0, "trades_closed": 0, "wins": 0, "losses": 0, "win_rate": 0.0, "liquidations_count": 0, "active_slots": 0} for a in ALL_11_ARMS for t in TIERS_4]
            with open(os.path.join(vdir, "summary_all.json"), "w", encoding="utf-8") as fh:
                json.dump({"summary": {"portfolios": pfs}}, fh)
            with open(os.path.join(vdir, "latest_state.json"), "w", encoding="utf-8") as fh:
                json.dump({"run_id": "t_zero_la", "ts_ns": pts[-1], "open_positions": []}, fh)
            ev_ts = pts[1]
            ev = {"event_type": "flight_blackbox_60s", "arm": "M1_FortressV3", "tier": "Tier100", "symbol": "ADAUSDT", "side": "Long", "trigger": "near_liq_10pct", "ts_ns": ev_ts, "entry_px_e8": 100 * SCALE_E8, "mark_px_e8": 91 * SCALE_E8, "mae_bps": 900.0, "dist_liq_pct": 9.8,
                  "samples": [{"sec_epoch": (ev_ts // NS_PER_SEC) - 1, "mid_e8": 91 * SCALE_E8}, {"sec_epoch": ev_ts // NS_PER_SEC, "mid_e8": 90 * SCALE_E8}, {"sec_epoch": (ev_ts // NS_PER_SEC) + 1, "mid_e8": 150 * SCALE_E8}, {"sec_epoch": (ev_ts // NS_PER_SEC) + 15, "mid_e8": 180 * SCALE_E8}]}
            with open(os.path.join(vdir, "M1_FortressV3", "events.jsonl"), "w", encoding="utf-8") as fh:
                fh.write(json.dumps(ev) + "\n")
            snap = load_168h_snapshot(vdir, summary_path=os.path.join(td, "none.json"))
            self.assertEqual(snap.integrity["future_samples_dropped_total"], 2)
            self.assertEqual(len(snap.blackboxes[0].samples), 2)
            self.assertTrue(all(s["sec_epoch"] * NS_PER_SEC <= ev_ts for s in snap.blackboxes[0].samples))

        b_pts, b_pseq, bars = _make_bars(("ADAUSDT",), 10)
        bars["ADAUSDT"].close_e8[1] = 96 * SCALE_E8
        bars["ADAUSDT"].close_e8[2] = 94 * SCALE_E8
        tr = _make_trade("M4_CycleV2", "Tier1000", "ADAUSDT", "Long", 1, b_pts, 0, 5, 10 * SCALE_E8, -15 * SCALE_E8, "CycleFlushV2")
        px_fav, bps_fav = _exec_px_bps(tr, b_pts[1], 95 * SCALE_E8, "MakerFirst15s_Taker", 55, bars)
        px_adv, bps_adv = _exec_px_bps(tr, b_pts[2], 95 * SCALE_E8, "MakerFirst15s_Taker", 55, bars)
        self.assertEqual((px_fav, bps_fav), (95 * SCALE_E8, 20))
        self.assertEqual((px_adv, bps_adv), (94 * SCALE_E8, 55))
        self.assertGreater(_sim_cut_e8(tr, 500, b_pts[1], 55, "MakerFirst15s_Taker", bars)["cut_net_e8"], _sim_cut_e8(tr, 500, b_pts[2], 55, "MakerFirst15s_Taker", bars)["cut_net_e8"])

        bars["ADAUSDT"].low_e8[6] = 75 * SCALE_E8
        bars["ADAUSDT"].high_e8[6] = 110 * SCALE_E8
        snap2 = _make_snap(b_pts, b_pseq, bars, [tr])
        res = simulate_arm_tier(build_sim_context(snap2), "M4_CycleV2", "Tier1000", CONFIGS_9[0])
        self.assertEqual(res["outcomes"][tr.uid]["reason"], "SimLiq")
        self.assertEqual(res["liqs"], 1)
        self.assertEqual(res["max_abs_drift_e8"], 0)

    def test_sprexp_v4_vs_v5_and_tie_aware_auroc(self) -> None:
        self.assertAlmostEqual(_auroc_ties([3.0, 2.0, 2.0], [2.0, 1.0]) or 0.0, 5.0 / 6.0, places=5)
        pts, pseq, bars = _make_bars(("ADAUSDT", "SOLUSDT"), 200)
        t_liq = _make_trade("M1_FortressV3", "Tier100", "ADAUSDT", "Long", 1, pts, 10, 100, 1 * SCALE_E8, -19 * SCALE_E8, "IsolatedLiquidation")
        t_tp = _make_trade("M1_FortressV3", "Tier100", "SOLUSDT", "Long", 2, pts, 10, 100, 1 * SCALE_E8, 2 * SCALE_E8, "TakeProfitSv")
        def _smps(sp_end: float, ask_end: int) -> list[dict[str, int | float]]:
            return [{"sec_epoch": (pts[50] // NS_PER_SEC) - 19 + i, "mid_e8": 100 * SCALE_E8, "mark_e8": 100 * SCALE_E8,
                     "bid_l1_e8": 50 * SCALE_E8, "ask_l1_e8": (ask_end if i >= 10 else 50) * SCALE_E8,
                     "spread_bps": sp_end if i >= 10 else 2.0, "sigma_60s_bps": 20.0} for i in range(20)]
        bbs = [
            Blackbox1Hz("M1_FortressV3", "Tier100", "ADAUSDT", "Long", "near_liq_10pct", pts[50], 51, 100 * SCALE_E8, 91 * SCALE_E8, 900.0, 9.5, 0, _smps(6.0, 100)),
            Blackbox1Hz("M1_FortressV3", "Tier100", "SOLUSDT", "Long", "near_liq_10pct", pts[50], 51, 100 * SCALE_E8, 91 * SCALE_E8, 900.0, 9.5, 0, _smps(2.0, 50)),
        ]
        sp = _eval_sprexp_polarity_audit(_make_snap(pts, pseq, bars, [t_liq, t_tp], bbs))
        self.assertEqual(sp["matched_total"], 2)
        g_ft = sp["near_liq_10pct"]["global"]["features"]
        self.assertEqual(g_ft["sprExp_v4"]["auroc"], 1.0)
        self.assertEqual(g_ft["sprExp_v5_ratio"]["auroc"], 1.0)
        self.assertEqual(g_ft["imbAdv_mean"]["auroc"], 1.0)
        self.assertEqual(g_ft["sprExp_v5_ratio"]["liq_p50"], 3.0)
        self.assertEqual(g_ft["sprExp_v5_ratio"]["tp_p50"], 1.0)

    def test_cycle_valve_40_48h(self) -> None:
        pts, pseq, bars = _make_bars(("ADAUSDT", "SOLUSDT"), 3300)
        bars["SOLUSDT"].close_e8[20:] = [962 * SCALE_E8 // 10] * 3280
        tr_win = _make_trade("M4_CycleV2", "Tier100", "ADAUSDT", "Long", 1, pts, 5, 20, 1 * SCALE_E8, 100 * SCALE_E8 + 400_000, "TakeProfitSv")
        tr_red = _make_trade("M4_CycleV2", "Tier100", "SOLUSDT", "Long", 2, pts, 10, 3299, 10 * SCALE_E8, -40 * SCALE_E8, "EndOfStreamMtm")
        tr_m3w = _make_trade("M3_CycleV1", "Tier100", "ADAUSDT", "Long", 3, pts, 5, 20, 1 * SCALE_E8, 100 * SCALE_E8 + 400_000, "TakeProfitSv")
        tr_m3r = _make_trade("M3_CycleV1", "Tier100", "SOLUSDT", "Long", 4, pts, 10, 3299, 10 * SCALE_E8, -40 * SCALE_E8, "EndOfStreamMtm")
        ctx = build_sim_context(_make_snap(pts, pseq, bars, [tr_win, tr_red, tr_m3w, tr_m3r]))
        r_base = simulate_arm_tier(ctx, "M4_CycleV2", "Tier100", CONFIGS_9[0])
        r_valve = simulate_arm_tier(ctx, "M4_CycleV2", "Tier100", CONFIGS_9[1])
        r_m3_v = simulate_arm_tier(ctx, "M3_CycleV1", "Tier100", CONFIGS_9[1])
        self.assertEqual(r_base["flushes"], 0)
        self.assertEqual(r_valve["flushes"], 1)
        self.assertEqual(r_m3_v["flushes"], 0)
        self.assertEqual(r_valve["max_abs_drift_e8"], 0)

    def test_cycle_destrabador_strict_vs_carveout_and_m3_diag(self) -> None:
        syms = ("ADAUSDT", "SOLUSDT", "DOGEUSDT", "DOTUSDT")
        pts, pseq, bars = _make_bars(syms, 3200)
        for s in syms:
            bars[s].low_e8[20:] = [98 * SCALE_E8] * 3180
            bars[s].close_e8[20:] = [98 * SCALE_E8] * 3180
        base_tr = [
            _make_trade("M4_CycleV2", "Tier1000", "ADAUSDT", "Long", 1, pts, 2, 10, 1 * SCALE_E8, 100 * SCALE_E8 + 400_000, "TakeProfitSv"),
            *(_make_trade("M4_CycleV2", "Tier1000", s, "Long", 10 + i, pts, 10, 3199, 10 * SCALE_E8, -25 * SCALE_E8, "EndOfStreamMtm") for i, s in enumerate(syms)),
            _make_trade("M4_CycleV2", "Tier1000", "ADAUSDT", "Long", 99, pts, 2905, 3199, 10 * SCALE_E8, -5 * SCALE_E8, "EndOfStreamMtm"),
        ]
        # With liq_debt == 0: STRICT cuts on M4, skips M3; M3_NEG_DIAG cuts on M3
        m3_tr = [_make_trade("M3_CycleV1", "Tier1000", t.symbol, t.side, 200 + t.trade_id, pts, t.entry_pulse - 1, t.close_pulse - 1, t.qty_e8, t.gross_e8, t.exit_reason) for t in base_tr]
        ctx0 = build_sim_context(_make_snap(pts, pseq, bars, base_tr + m3_tr))
        r_st = simulate_arm_tier(ctx0, "M4_CycleV2", "Tier1000", CONFIGS_9[2])
        r_m3_st = simulate_arm_tier(ctx0, "M3_CycleV1", "Tier1000", CONFIGS_9[2])
        r_m3_dg = simulate_arm_tier(ctx0, "M3_CycleV1", "Tier1000", M3_NEG_DIAG_CFG)
        self.assertGreaterEqual(r_st["stats"]["destr_cuts"], 1)
        self.assertGreaterEqual(r_st["stats"]["vetoes_cd4h"], 1)
        self.assertEqual(r_m3_st["stats"]["destr_cuts"], 0)
        self.assertGreaterEqual(r_m3_dg["stats"]["destr_cuts"], 1)
        self.assertEqual(r_st["max_abs_drift_e8"], 0)

        # With liq_debt > 0: STRICT blocks (guard), CARVEOUT cuts and settles debt with drift=0
        liq_tr = _make_trade("M4_CycleV2", "Tier1000", "ADAUSDT", "Long", 3, pts, 3, 12, 1 * SCALE_E8, -50 * SCALE_E8, "IsolatedLiquidation")
        ctx_d = build_sim_context(_make_snap(pts, pseq, bars, [liq_tr, *base_tr]))
        r_st_d = simulate_arm_tier(ctx_d, "M4_CycleV2", "Tier1000", CONFIGS_9[2])
        r_cv_d = simulate_arm_tier(ctx_d, "M4_CycleV2", "Tier1000", CONFIGS_9[3])
        self.assertEqual(r_st_d["stats"]["destr_cuts"], 0)
        self.assertGreaterEqual(r_cv_d["stats"]["destr_cuts"], 1)
        self.assertEqual(r_cv_d["max_abs_drift_e8"], 0)

    def test_cycle_escape_p1_p2_p3(self) -> None:
        # P1 (2h / 250 bps) rescues before 8h whereas BASE_V2_35 (8h/120) does not
        pts, pseq, bars = _make_bars(("ADAUSDT", "SOLUSDT", "DOGEUSDT", "DOTUSDT"), 3200)
        bars["ADAUSDT"].low_e8[20] = 97 * SCALE_E8
        bars["ADAUSDT"].high_e8[150] = 101 * SCALE_E8
        tr_p1 = _make_trade("M4_CycleV2", "Tier1000", "ADAUSDT", "Long", 1, pts, 10, 300, 10 * SCALE_E8, -195 * SCALE_E8, "IsolatedLiquidation", mae=300.0)
        ctx1 = build_sim_context(_make_snap(pts, pseq, bars, [tr_p1]))
        r_base = simulate_arm_tier(ctx1, "M4_CycleV2", "Tier1000", CONFIGS_9[0])
        r_p1 = simulate_arm_tier(ctx1, "M4_CycleV2", "Tier1000", CONFIGS_9[4])
        r_p1_350 = simulate_arm_tier(ctx1, "M4_CycleV2", "Tier1000", CONFIGS_9[5])
        r_p1_4h = simulate_arm_tier(ctx1, "M4_CycleV2", "Tier1000", CONFIGS_9[6])
        self.assertEqual(r_base["outcomes"][tr_p1.uid]["reason"], "IsolatedLiquidation")
        self.assertEqual(r_p1["outcomes"][tr_p1.uid]["reason"], "CF_BE")
        self.assertEqual(r_p1_350["outcomes"][tr_p1.uid]["reason"], "IsolatedLiquidation")
        self.assertEqual(r_p1_4h["outcomes"][tr_p1.uid]["reason"], "IsolatedLiquidation")
        self.assertEqual(r_p1["liqs"], 0)
        self.assertEqual(r_p1["stats"]["p1_rescued"], 1)

        # P2 Maker-100: only fills if 1m OHLC rebounds to -100 bps before liq
        p2_pts, p2_pseq, p2_bars = _make_bars(("ADAUSDT", "SOLUSDT", "DOTUSDT"), 1200)
        p2_bars["ADAUSDT"].low_e8[20] = 91 * SCALE_E8
        p2_bars["ADAUSDT"].high_e8[21:] = [95 * SCALE_E8] * 1179
        p2_bars["ADAUSDT"].high_e8[750] = 992 * SCALE_E8 // 10
        p2_bars["SOLUSDT"].low_e8[20] = 91 * SCALE_E8
        p2_bars["SOLUSDT"].high_e8[21:] = [95 * SCALE_E8] * 1179
        p2_bars["SOLUSDT"].close_e8[21:] = [94 * SCALE_E8] * 1179
        tr_w = _make_trade("M4_CycleV2", "Tier1000", "DOTUSDT", "Long", 10, p2_pts, 2, 10, 1 * SCALE_E8, 100 * SCALE_E8 + 400_000, "TakeProfitSv")
        tr_reb = _make_trade("M4_CycleV2", "Tier1000", "ADAUSDT", "Long", 11, p2_pts, 10, 900, 10 * SCALE_E8, -195 * SCALE_E8, "IsolatedLiquidation", mae=900.0)
        tr_noreb = _make_trade("M4_CycleV2", "Tier1000", "SOLUSDT", "Long", 12, p2_pts, 10, 900, 10 * SCALE_E8, -195 * SCALE_E8, "IsolatedLiquidation", mae=900.0)
        ctx2 = build_sim_context(_make_snap(p2_pts, p2_pseq, p2_bars, [tr_w, tr_reb, tr_noreb]))
        r_p2 = simulate_arm_tier(ctx2, "M4_CycleV2", "Tier1000", CONFIGS_9[7])
        self.assertEqual(r_p2["outcomes"][tr_reb.uid]["reason"], "CF_P2_M100")
        self.assertEqual(r_p2["outcomes"][tr_noreb.uid]["reason"], "IsolatedLiquidation")
        self.assertEqual(r_p2["stats"]["p2_filled"], 1)

        # P3 Whale: partial flush closes >=500 stagnant reds, spares warm, G_c -> 0, drift == 0
        p3_pts, p3_pseq, p3_bars = _make_bars(("ADAUSDT", "SOLUSDT", "DOGEUSDT", "DOTUSDT"), 3100)
        for s in ("ADAUSDT", "SOLUSDT"):
            p3_bars[s].low_e8[20:] = [94 * SCALE_E8] * 3080
            p3_bars[s].close_e8[20:] = [95 * SCALE_E8] * 3080
        for s in ("DOGEUSDT", "DOTUSDT"):
            p3_bars[s].low_e8[20:] = [98 * SCALE_E8] * 3080
            p3_bars[s].close_e8[20:] = [98 * SCALE_E8] * 3080
        p3_tr = [
            _make_trade("M4_CycleV2", "Tier1000", "ADAUSDT", "Long", 20, p3_pts, 2, 10, 1 * SCALE_E8, 100 * SCALE_E8 + 400_000, "TakeProfitSv"),
            _make_trade("M4_CycleV2", "Tier1000", "ADAUSDT", "Long", 21, p3_pts, 10, 3099, 3 * SCALE_E8, -15 * SCALE_E8, "EndOfStreamMtm"),
            _make_trade("M4_CycleV2", "Tier1000", "SOLUSDT", "Long", 22, p3_pts, 10, 3099, 3 * SCALE_E8, -15 * SCALE_E8, "EndOfStreamMtm"),
            _make_trade("M4_CycleV2", "Tier1000", "DOGEUSDT", "Long", 23, p3_pts, 10, 3099, 10 * SCALE_E8, -20 * SCALE_E8, "EndOfStreamMtm"),
            _make_trade("M4_CycleV2", "Tier1000", "DOTUSDT", "Long", 24, p3_pts, 10, 3099, 10 * SCALE_E8, -20 * SCALE_E8, "EndOfStreamMtm"),
        ]
        ctx3 = build_sim_context(_make_snap(p3_pts, p3_pseq, p3_bars, p3_tr))
        r_p3 = simulate_arm_tier(ctx3, "M4_CycleV2", "Tier1000", CONFIGS_9[8])
        self.assertEqual(r_p3["stats"]["p3_flushes"], 1)
        self.assertEqual(r_p3["stats"]["p3_reds"], 2)
        self.assertEqual(r_p3["stats"]["p3_spared"], 2)
        self.assertEqual(r_p3["outcomes"][p3_tr[1].uid]["reason"], "CF_P3_Whale")
        self.assertEqual(r_p3["outcomes"][p3_tr[3].uid]["reason"], "EndOfStreamMtm")
        self.assertGreater(r_p3["vault_locked_e8"], 0)
        self.assertEqual(r_p3["flushes"], 1)
        self.assertEqual(r_p3["max_abs_drift_e8"], 0)
        self.assertEqual(settle_flush_e8(100 * SCALE_E8, 30 * SCALE_E8, 10 * SCALE_E8, 3500, partial_mode=True)["drift_e8"], 0)

    def test_placebo_500x_determinism(self) -> None:
        pool = {("M4_CycleV2", "Tier1000", "ADAUSDT", "Long"): [-50, 10, 25, -10, 40, 80, -20, 15]}
        obs_k = {("M4_CycleV2", "Tier1000", "ADAUSDT", "Long"): 3}
        p1 = placebo_500x(pool, obs_k, 100, seed=42, n_perm=500)
        p2 = placebo_500x(pool, obs_k, 100, seed=42, n_perm=500)
        self.assertEqual(p1, p2)
        self.assertEqual(p1["n_perm"], 500)

        pts, pseq, bars = _make_bars(("ADAUSDT",), 100)
        t1 = _make_trade("M4_FortressV3", "Tier100", "ADAUSDT", "Long", 1, pts, 5, 50, 1 * SCALE_E8, -19 * SCALE_E8, "IsolatedLiquidation", s500=120)
        t2 = _make_trade("M4_FortressV3", "Tier100", "ADAUSDT", "Long", 2, pts, 6, 55, 1 * SCALE_E8, 2 * SCALE_E8, "TakeProfitSv", s500=120)
        eff = [{"uid": t1.uid, "arm": t1.arm, "tier": t1.tier, "symbol": t1.symbol, "side": t1.side, "action": "CUT_FAST500", "delta_e8": 5 * SCALE_E8}]
        b1 = _placebo_500x([t1, t2], eff, bars, seed=42)
        b2 = _placebo_500x([t1, t2], eff, bars, seed=42)
        self.assertEqual(b1, b2)

    def test_newey_west_1h_and_block_bootstrap(self) -> None:
        w0 = 3300 * SCALE_E8
        pos_series = [w0 + (h + 1) * 2 * SCALE_E8 + ((h % 3) - 1) * (SCALE_E8 // 4) for h in range(168)]
        flat_series = [w0] * 168
        s1 = _nw_stats(pos_series, w0)
        s2 = _nw_stats(pos_series, w0)
        sf = _nw_stats(flat_series, w0)
        self.assertEqual(s1, s2)
        self.assertGreater(s1["t_nw_lag3"], 5.0)
        self.assertGreater(s1["t_nw_lag6"], 5.0)
        self.assertGreater(s1["t_nw_lag12"], 5.0)
        self.assertGreater(s1["block_bootstrap_4h"]["ci95_cum_168h_pct"][0], 0.0)
        self.assertEqual(s1["block_bootstrap_4h"]["prob_gt_0"], 1.0)
        self.assertEqual((sf["t_nw_lag6"], sf["ann_sharpe"]), (0.0, 0.0))

    def test_end_to_end_payload_report_and_self_test(self) -> None:
        self.assertEqual(run_self_test(), 0)
        snap = _build_synthetic_snapshot()
        ta_path = os.path.join("data_local", "audit_v421_168h_eof", "lab_v43_antiliq_v2_168h_blind_oos.json")
        payload = assemble_payload(snap, track_a_json_path=ta_path if os.path.isfile(ta_path) else None)
        payload["mod_a"]["integrity"]["frozen_sha256"] = {f"scripts/research/frozen_{i:02d}.py": f"{i:064x}" for i in range(16)}
        payload["mod_a"]["m3_t2k_volcap_anomaly"]["volcap_jumps"] = [
            {"arm": "M3_CycleV1", "tier": "Tier100", "pulse": 7966, "prev_vc": 0, "new_vc": 235, "zombies": 6}
        ]
        md = render_master_report_md(payload)
        raw = md.encode("utf-8")
        self.assertLessEqual(len(raw), MAX_REPORT_BYTES)
        self.assertNotIn("\r", md)
        self.assertNotIn("NaN", md)
        self.assertNotIn("Infinity", md)
        self.assertEqual(payload["max_abs_drift_e8"], 0)
        self.assertEqual(payload["non_finite_float_count"], 0)
        for tok in ("Block 0", "Block 1", "Block 2", "Block 3", "Dictamen Final Integrado Fase 4.3-C",
                    "M3_FAST_DROP_500_15M", "M3_SILENT_GRINDER_945", "M1_CD_4H", "BASE_V2_35",
                    "CE_P1_P2_P3_WHALE", "4.1705", "4.2263"):
            self.assertIn(tok, md)
        if os.path.isfile(ta_path):
            self.assertIn("CPE_L1_COLLAPSE", md)
            self.assertIn("CPE_COMBO_L1_FLOW", md)
        payload["max_abs_drift_e8"] = float("nan")
        with self.assertRaises(ValueError):
            render_master_report_md(payload)


if __name__ == "__main__":
    unittest.main()
