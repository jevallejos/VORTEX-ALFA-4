#!/usr/bin/env python3
"""V4.3.1 telemetry tests: post_abort_15s fast-skip, BUG-02/BG-01B, BV-07-OI, BUG-01 parity."""
from __future__ import annotations

import asyncio
import io
import json
from pathlib import Path
import sys
import tempfile
import tracemalloc
import unittest

sys.dont_write_bytecode = True
REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "scripts"))

import live_feeder_bybit as feeder  # noqa: E402
from web_observatory import E8, V4_ARMS  # noqa: E402
from web_observatory._test_v43_fixtures import (  # noqa: E402
    BASE_TS_NS, _build_v43_vault, _make_bg01_event, _make_trade, _write_jsonl,
)
from web_observatory.live_matrix_reader import LiveMatrixReader  # noqa: E402
from web_observatory.vault_records import _TradeRec  # noqa: E402
from web_observatory.vault_store import VaultObservatoryStore  # noqa: E402
from web_observatory.vault_trades_query import query_arm_trades  # noqa: E402

_PEPE_OI_E8 = 15_000_000_000_000_000_000
_I64_MAX = (1 << 63) - 1
_BASE_T0_MS = 1_700_000_000_000


def _mk_tuple(tid: int) -> tuple[float, float, float, float]:
    n = tid % 1000
    return (round(n * 0.011 + 0.5, 3), round(n * 0.023 + 1.0, 3), round(-n * 0.017 - 0.25, 3), round(n * 0.031 + 2.0, 3))


def _mk_event(arm: str, tier: str, tid: int, ts_ns: int) -> dict:
    m1, m5, m15, m60 = _mk_tuple(tid)
    return {
        "event_type": "markout_update", "ts_ns": ts_ns, "arm": arm, "tier": tier, "trade_id": tid,
        "markout_1s_bps": m1, "markout_5s_bps": m5, "markout_15s_bps": m15, "markout_60s_bps": m60,
    }


def _mk_bar(sym: str, o: int, h: int, l: int, c: int, ticks: int, oi: int | None) -> dict:
    return {
        "symbol": sym, "mid_e8": c, "open_mid_e8": o, "high_mid_e8": h,
        "low_mid_e8": l, "close_mid_e8": c, "ticks_1m": ticks, "close_oi_e8": oi,
    }


class TestV431Telemetry(unittest.TestCase):
    def test_1_post_abort_15s_fast_skip_and_tracemalloc(self) -> None:
        with tempfile.TemporaryDirectory(prefix="v431_pa15_") as tmp:
            vdir = Path(tmp)
            _build_v43_vault(vdir, trades_per_arm=2, mkt_pulses=1)
            evs = [
                {"event_type": "feeder_status", "ts_ns": BASE_TS_NS + 1, "status": "HEALTH", "detail": "ok"},
                {"event_type": "vault_sweep", "ts_ns": BASE_TS_NS + 2, "arm": "M3CycleV2", "tier": "Tier100", "amount_e8": E8},
            ] + [
                {
                    "event_type": "post_abort_15s", "ts_ns": BASE_TS_NS + 100 + i, "arm": "M3CycleV2",
                    "tier": "Tier100", "symbol": "SOLUSDT", "side": "Long", "ret_15s_bps": 4.2,
                }
                for i in range(5000)
            ]
            _write_jsonl(vdir / "M3_CycleV2" / "events.jsonl", evs)

            tracemalloc.start()
            try:
                store = VaultObservatoryStore(vault_dir=vdir)
                _ = store.get_audit_payload()
                _ = store.build_audit_text()
                res = store.get_arm_events("M3CycleV2", "Tier100", event_type="post_abort_15s")
                res_all = store.get_arm_events("M3CycleV2", "Tier100", limit=50)
                c = store._arms["M3CycleV2"]
                _, peak = tracemalloc.get_traced_memory()
            finally:
                tracemalloc.stop()

            self.assertLess(len(c.events), 100)
            self.assertEqual(res["counts_by_type"]["post_abort_15s"], 5000)
            self.assertEqual(res["items"], [])
            self.assertEqual(res["total_matched"], 5000)
            self.assertIn("post_abort_15s", res_all["available_types"])
            self.assertTrue(all(it["event_type"] != "post_abort_15s" for it in res_all["items"]))
            self.assertLess(peak, 25 * 1024 * 1024, msg=f"peak={peak / (1024 * 1024):.2f} MiB")

    def test_2_bug02_bg01b_exit_qwait_and_legacy_retrocompat(self) -> None:
        with tempfile.TemporaryDirectory(prefix="v431_bg01b_") as tmp:
            vdir = Path(tmp) / "v431"
            _build_v43_vault(vdir, trades_per_arm=2, mkt_pulses=1)
            e1 = _make_bg01_event("M3CycleV2", 1, "SOLUSDT", 80, exit_qwait_ms=420)
            e2 = _make_bg01_event("M3CycleV2", 2, "SOLUSDT", 140, fh="Minus10", r10_20="minus_a", exit_qwait_ms=840)
            e1.update({"ret_60s_bbo_bps": 14.25, "end_60s_spread_bps": 1.8, "post_mfe_60s_bbo_bps": 21.5, "post_mae_60s_bbo_bps": -3.2})
            e2.update({"ret_60s_bbo_bps": -8.75, "end_60s_spread_bps": 2.4, "post_mfe_60s_bbo_bps": 5.0, "post_mae_60s_bbo_bps": -11.4})
            _write_jsonl(vdir / "M3_CycleV2" / "events.jsonl", [e1, e2])

            store = VaultObservatoryStore(vault_dir=vdir)
            payload = store.get_audit_payload()
            m3_bg6 = payload["bg01_1t"]["by_arm"]["M3CycleV2"]["bg06"]
            self.assertEqual((m3_bg6["exit_queue_wait_ms_count"], m3_bg6["exit_queue_wait_ms_avg"]), (2, 630.0))
            self.assertIsNotNone(payload["bg01_1t"]["bg06"]["exit_queue_wait_ms_avg"])
            m3_line = next(ln for ln in store.build_audit_text().splitlines() if ln.startswith("BG01_1T[M3CycleV2]:"))
            self.assertIn("exit_qwait=630.0ms", m3_line)

            leg_dir = Path(tmp) / "v43j_legacy"
            _build_v43_vault(leg_dir, trades_per_arm=2, mkt_pulses=1)
            for arm, sub, *_ in V4_ARMS:
                leg_ev = _make_bg01_event(arm, 1, "SOLUSDT", 90, exit_qwait_ms=None)
                self.assertNotIn("exit_queue_wait_ms", leg_ev)
                _write_jsonl(leg_dir / sub / "events.jsonl", [leg_ev])

            leg_store = VaultObservatoryStore(vault_dir=leg_dir)
            leg_bg6 = leg_store.get_audit_payload()["bg01_1t"]["bg06"]
            self.assertIsNone(leg_bg6["exit_queue_wait_ms_avg"])
            self.assertEqual(leg_bg6["exit_queue_wait_ms_count"], 0)
            all_line = next(ln for ln in leg_store.build_audit_text().splitlines() if ln.startswith("BG01_1T[ALL]:"))
            self.assertIn("exit_qwait=-", all_line)

    def test_3_bv07_oi_feeder_carryover_and_market_1m_ingest(self) -> None:
        self.assertGreater(_PEPE_OI_E8, _I64_MAX)
        syms = feeder.resolve_symbols("v4")
        sym_set = frozenset(syms)
        tickers = {s: feeder.TickerState() for s in syms}
        health, out, buf = feeder.FeederHealth(), feeder.NdjsonStdout(asyncio.Event()), io.BytesIO()
        out._buf = buf
        t1_ms = _BASE_T0_MS + 28_800_000

        for ts_ms, r_ns, data in (
            (1000, 1_000_000_000, {"symbol": "1000PEPEUSDT", "fundingRate": "0.0001", "nextFundingTime": str(_BASE_T0_MS), "markPrice": "0.00001234"}),
            (2500, 2_500_000_000, {"symbol": "1000PEPEUSDT", "openInterest": "150000000000"}),
            (4000, 4_000_000_000, {"symbol": "1000PEPEUSDT", "markPrice": "0.00001235"}),
            (5500, 5_500_000_000, {"symbol": "1000PEPEUSDT", "fundingRate": "0.0002", "nextFundingTime": str(t1_ms), "markPrice": "0.00001236"}),
        ):
            feeder.handle_bybit_ticker({"ts": ts_ms, "data": data}, r_ns, tickers, out, health, sym_set)

        emitted = [json.loads(ln) for ln in buf.getvalue().decode("utf-8").splitlines() if ln.strip()]
        self.assertEqual(len(emitted), 4)
        self.assertIsNone(emitted[0]["open_interest_e8"])
        self.assertEqual([e["open_interest_e8"] for e in emitted[1:]], [_PEPE_OI_E8, _PEPE_OI_E8, _PEPE_OI_E8])
        self.assertTrue(emitted[3]["is_settlement"])

        with tempfile.TemporaryDirectory(prefix="v431_mkt_oi_") as tmp:
            vdir = Path(tmp)
            _build_v43_vault(vdir, trades_per_arm=1, mkt_pulses=1)
            _write_jsonl(vdir / "market_1m.jsonl", [
                {
                    "ts_ns": BASE_TS_NS + 60_000_000_000, "pulse_seq": 1, "btc_u_bps": 0.4,
                    "symbols": [
                        _mk_bar("BTCUSDT", 50_000 * E8, 50_010 * E8, 49_990 * E8, 50_000 * E8, 12, None),
                        _mk_bar("1000PEPEUSDT", 1_230, 1_240, 1_225, 1_234, 20, None),
                    ],
                },
                {
                    "ts_ns": BASE_TS_NS + 120_000_000_000, "pulse_seq": 2, "btc_u_bps": 0.7,
                    "symbols": [
                        _mk_bar("BTCUSDT", 50_000 * E8, 50_030 * E8, 49_995 * E8, 50_020 * E8, 15, 45_000 * E8),
                        _mk_bar("1000PEPEUSDT", 1_234, 1_242, 1_232, 1_236, 25, _PEPE_OI_E8),
                    ],
                },
            ])
            store = VaultObservatoryStore(vault_dir=vdir)
            self.assertEqual(store.get_audit_payload()["mid_e8_coverage"]["present"], 4)
            ctx = store.get_klines_context("M3CycleV2", "Tier100", "1000PEPEUSDT")
            self.assertEqual(len(ctx["mid_bars"]), 2)
            self.assertAlmostEqual(ctx["mid_bars"][1][4], 1_236 / float(E8), places=10)

    def test_4_bug01_out_of_order_trade_id_markout_join_parity(self) -> None:
        with tempfile.TemporaryDirectory(prefix="v431_bug01_") as tmp:
            vdir = Path(tmp)
            _build_v43_vault(vdir, trades_per_arm=1, mkt_pulses=1)
            m3_dir = vdir / "M3_CycleV2"

            small_specs = [(901, 50, 30), (12, 20, -10), (450, 50, 80), (7, 10, 5), (1200, 70, 40), (33, 35, 15)]
            small_rows = [{**_make_trade("M3CycleV2", "Tier100", tid, "SOLUSDT", "Long", off), "net_e8": net * E8} for tid, off, net in small_specs]
            _write_jsonl(m3_dir / "trades.jsonl", small_rows)
            _write_jsonl(m3_dir / "events.jsonl", [_mk_event("M3CycleV2", "Tier100", tid, BASE_TS_NS + 500 + i) for i, tid in enumerate((33, 901, 7, 1200, 12, 450))])

            store_mem = VaultObservatoryStore(vault_dir=vdir)
            got_mem = store_mem.get_arm_trades("M3CycleV2", "Tier100", limit=50, sort_by="ts", sort_dir="desc")
            c_mem = store_mem._arms["M3CycleV2"]
            self.assertEqual((c_mem.trades_total, len(c_mem.trades)), (6, 6))
            self.assertEqual([it["trade_id"] for it in got_mem["items"]], [1200, 901, 450, 33, 12, 7])
            for it in got_mem["items"]:
                self.assertEqual((it["markout_1s_bps"], it["markout_5s_bps"], it["markout_15s_bps"], it["markout_60s_bps"]), _mk_tuple(it["trade_id"]))

            early_tids, late_tids = [9001, 17, 5050, 4, 8888, 22], [9500, 31, 6100, 9, 9999, 44]
            big_rows = (
                [{**_make_trade("M3CycleV2", "Tier100", tid, "SOLUSDT", "Long", 10 + i), "net_e8": (500 + i * 10) * E8} for i, tid in enumerate(early_tids)]
                + [{**_make_trade("M3CycleV2", "Tier100", 100 + i, "DOGEUSDT", "Short", 100 + i), "net_e8": ((i % 15) - 5) * E8} for i in range(2028)]
                + [{**_make_trade("M3CycleV2", "Tier100", tid, "AVAXUSDT", "Long", 3000 + i), "net_e8": (600 + i * 10) * E8} for i, tid in enumerate(late_tids)]
            )
            tracked = early_tids + late_tids
            _write_jsonl(m3_dir / "trades.jsonl", big_rows)
            _write_jsonl(m3_dir / "events.jsonl", [_mk_event("M3CycleV2", "Tier100", tid, BASE_TS_NS + 9000 + i) for i, tid in enumerate(reversed(tracked))])

            store_disk = VaultObservatoryStore(vault_dir=vdir)
            _ = store_disk.get_audit_payload()
            c_disk = store_disk._arms["M3CycleV2"]
            self.assertEqual((c_disk.trades_total, len(c_disk.trades)), (2040, 2000))

            all_recs, mk_map, seen = [_TradeRec(r, "M3CycleV2", "Tier100") for r in big_rows], dict(c_disk.markouts_by_tid), set()
            for sby, sdir, lim in (("ts", "asc", 10), ("ts", "desc", 10), ("net", "desc", 20)):
                got_d = store_disk.get_arm_trades("M3CycleV2", "Tier100", limit=lim, offset=0, sort_by=sby, sort_dir=sdir)
                got_m = query_arm_trades(
                    "M3CycleV2", "Tier100", all_recs, mk_map,
                    use_disk_stream=False, disk_path=None, legacy_filter_arm=False,
                    limit=lim, offset=0, sort_by=sby, sort_dir=sdir,
                )
                self.assertEqual((got_d["items"], got_d["totals"]), (got_m["items"], got_m["totals"]), msg=f"parity {sby}/{sdir}")
                for it in got_d["items"]:
                    if it["trade_id"] in tracked:
                        seen.add(it["trade_id"])
                        self.assertEqual((it["markout_1s_bps"], it["markout_5s_bps"], it["markout_15s_bps"], it["markout_60s_bps"]), _mk_tuple(it["trade_id"]))
            self.assertEqual(seen, set(tracked))

    def test_5_v431b_ls01_tid02_rc02_bv03b_and_legacy_retrocompat(self) -> None:
        with tempfile.TemporaryDirectory(prefix="v431b_obs_") as tmp:
            vdir, ldir = Path(tmp) / "v431b", Path(tmp) / "legacy"
            _build_v43_vault(vdir, trades_per_arm=2, mkt_pulses=1)
            sum_p, lm_p = vdir / "summary_all.json", vdir / "live_matrix.json"
            sum_obj = {**json.loads(sum_p.read_text("utf-8")), "engine_version": "v4.3.1"}
            sum_p.unlink()
            rc02 = {"cycle_peak_realizable_gain_e8": 5 * E8, "cycle_peak_ts_ns": BASE_TS_NS + 50, "cycle_min_realizable_gain_e8": -E8}
            lat = {**json.loads((vdir / "latest_state.json").read_text("utf-8")), "engine_version": "v4.3.1"}
            lat["snapshots"] = [{**s, **rc02, **({"cycle_min_ratio_post24h_bps": 1420} if s["arm"] == "M3CycleV2" else {})} for s in lat["snapshots"]]
            op0 = {"arm": "M3CycleV2", "tier": "Tier100", "symbol": "SOLUSDT", "side": "Long", "qty_e8": E8, "entry_px_e8": 100 * E8, "mark_px_e8": 100 * E8, "liq_px_e8": 81 * E8, "upnl_e8": 0, "hold_secs": 120.0, "entry_ts_ns": BASE_TS_NS}
            lat["open_positions"] = [{**op0, "trade_id": 77, "open_fund_e8": 50_000, "open_fee_e8": 200_000, "fill_ratio_bps": 4000, "mae_bps": 345.67}]
            (vdir / "latest_state.json").write_text(json.dumps(lat), encoding="utf-8")
            lm_p.write_text(json.dumps({"schema_version": 1, "engine_version": "v4.3.1", "status": "RUNNING", "live_seq": 1, "ts_ns": BASE_TS_NS, "portfolios": lat["snapshots"]}), encoding="utf-8")
            _write_jsonl(vdir / "M3_CycleV2" / "trades.jsonl", [{**_make_trade("M3CycleV2", "Tier100", 77, "SOLUSDT", "Long", 30), "entry_tfi_10s": 0.4, "entry_er_5m": 0.65, "entry_sigma_15m_bps": 42.1, "entry_btc_u_bps": 7.5, "entry_same_l5_usd": 50000.0}])
            _write_jsonl(vdir / "M3_CycleV2" / "events.jsonl", [{"event_type": "prune_action", "ts_ns": BASE_TS_NS + 10, "arm": "M3CycleV2", "tier": "Tier100", "trade_id": 77, "symbol": "SOLUSDT", "side": "Long", "rule": "BreakevenDecay", "action": "requote_breakeven_tp", "cost_e8": 0, "mae_bps": 150.0}, {"event_type": "funding_settlement", "ts_ns": BASE_TS_NS + 20, "arm": "M3CycleV2", "tier": "Tier100", "trade_id": 77, "symbol": "SOLUSDT", "mark_price_e8": 100 * E8, "funding_cost_e8": 50_000}, {"event_type": "cycle_flush", "ts_ns": BASE_TS_NS + 30, "arm": "M3CycleV2", "tier": "Tier100", "variant": "V2", "cycle_num": 1, **rc02, "cycle_min_ratio_post24h_bps": 1420}])
            tracemalloc.start()
            try:
                st, lm = VaultObservatoryStore(vault_dir=vdir), LiveMatrixReader(lm_p, vault_dir=vdir).read_normalized()
                pay, evs, trs = st.get_audit_payload(), st.get_arm_events("M3CycleV2", "Tier100")["items"], st.get_arm_trades("M3CycleV2", "Tier100")["items"]
                sum_p.write_text(json.dumps(sum_obj), encoding="utf-8")
                pay_eof, (_, peak) = st.get_audit_payload(), tracemalloc.get_traced_memory()
            finally:
                tracemalloc.stop()
            self.assertEqual((pay["status"], pay_eof["status"], pay["open_positions"][0]["mae_bps"], len(trs)), ("PULSE", "FINAL_SUMMARY", 345.67, 1))
            self.assertEqual({e["event_type"]: e["trade_id"] for e in evs if e["event_type"] in ("prune_action", "funding_settlement")}, {"prune_action": 77, "funding_settlement": 77})
            self.assertTrue(lm is not None and len(lm["portfolios"]) == 64 and peak < 25 * 1024 * 1024)
            _build_v43_vault(ldir, trades_per_arm=1, mkt_pulses=1)
            (ldir / "summary_all.json").unlink()
            leg_lat = {**json.loads((ldir / "latest_state.json").read_text("utf-8")), "open_positions": [op0]}
            (ldir / "latest_state.json").write_text(json.dumps(leg_lat), encoding="utf-8")
            _write_jsonl(ldir / "M3_CycleV2" / "events.jsonl", [{"event_type": "prune_action", "ts_ns": BASE_TS_NS + 1, "arm": "M3CycleV2", "tier": "Tier100", "symbol": "SOLUSDT", "side": "Long", "rule": "AntiStub", "action": "maker_bbo_evict", "cost_e8": 0, "mae_bps": 5.0}, {"event_type": "funding_settlement", "ts_ns": BASE_TS_NS + 2, "arm": "M3CycleV2", "tier": "Tier100", "symbol": "SOLUSDT", "mark_price_e8": 100 * E8, "funding_cost_e8": 1000}])
            leg_lm = ldir / "live_matrix.json"
            leg_lm.write_text(json.dumps({"schema_version": 1, "status": "RUNNING", "live_seq": 1, "ts_ns": BASE_TS_NS, "portfolios": leg_lat["snapshots"]}), encoding="utf-8")
            leg_pay = VaultObservatoryStore(vault_dir=ldir).get_audit_payload()
            self.assertEqual((leg_pay["status"], leg_pay["open_positions"][0]["mae_bps"], len(LiveMatrixReader(leg_lm, vault_dir=ldir).read_normalized()["portfolios"])), ("PULSE", 0.0, 64))


if __name__ == "__main__":
    unittest.main(verbosity=2)
