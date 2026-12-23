#!/usr/bin/env python3
"""Phase 4.3-G/I Web Observatory tests: 16x4 Target01, 16 tooltips 1:1 Rust, sticky /matrix, F1/5 lock UI."""
from __future__ import annotations

from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import tracemalloc
import unittest
import urllib.request

sys.dont_write_bytecode = True
_SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from web_observatory import (  # noqa: E402
    CAUSAL_DIFF_SPECS, E8, M_CUM_V4, TARGET01_ARMS, T_CRIT_V4, V4_ARMS, V4_DEFAULT_TIERS,
    arm_badge_label, is_target01_arm, target_bps_for,
)
from web_observatory.http_server import make_observatory_handler  # noqa: E402
from web_observatory.klines_cache import KlinesCache  # noqa: E402
from web_observatory.ui_arm_tooltips import ARM_TOOLTIP_META  # noqa: E402
from web_observatory.ui_common_js import COMMON_JS  # noqa: E402
from web_observatory.ui_matrix import render_matrix_html  # noqa: E402
from web_observatory.vault_store import VaultObservatoryStore  # noqa: E402

_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
_TIER_USD = {"Tier100": 100, "Tier200": 200, "Tier1000": 1000, "Tier2000": 2000}
_BASE_NS = 1_770_000_000_000_000_000


def _get(url: str) -> bytes:
    with _OPENER.open(urllib.request.Request(url, method="GET"), timeout=5.0) as r:
        assert r.status == 200
        return r.read()


def _seed_16x4_f15_vault(vdir: Path) -> None:
    snaps, opens = [], []
    for arm, sub, _sh, _lbl, is_ref, _uv, cv in V4_ARMS:
        (vdir / sub).mkdir(parents=True, exist_ok=True)
        for tier in V4_DEFAULT_TIERS:
            w0 = _TIER_USD[tier] * E8
            is_t01 = arm in TARGET01_ARMS
            vl = 15 * E8 if not is_ref else 5 * E8
            if arm == "M4Manual":
                vl = 0
            mr = 250_000_000 if (arm == "M4Manual" and tier == "Tier200") else 0
            wm5 = 4 if (arm == "M4Manual" and tier == "Tier200") else 0
            op = w0 + 50_000_000 - mr
            upnl = -280_000_000 if (arm == "M4Manual" and tier == "Tier200") else 0
            row = {
                "arm": arm, "tier": tier, "wallet_e8": op, "unrealized_pnl_e8": upnl,
                "equity_mtm_e8": op + upnl + vl + mr, "realized_net_e8": 50_000_000,
                "fees_e8": 1_000_000, "funding_e8": 0, "max_abs_drift_e8": 0,
                "trades_closed": 5, "wins": 5, "losses": 0, "win_rate": 1.0,
                "avg_win_usd": 0.1, "avg_loss_usd": 0.0, "active_slots": 3 if upnl else 0,
                "active_longs": 3 if upnl else 0, "active_shorts": 0, "resting_entries": 0,
                "zombies_open": 0, "liquidations_count": 0, "queue_aborts_count": 0,
                "tranche_collapse_count": 0, "skipped_min_notional_count": 0,
                "mae_p95_bps": 2.0, "mae_p99_bps": 3.0, "hold_median_secs": 10.0, "hold_p95_secs": 20.0,
                "markout_1s_bps": 0.2, "markout_5s_bps": 0.4, "markout_15s_bps": 0.6,
                "manual_reserve_e8": mr, "manual_reserve_usd": mr / E8, "manual_win_mod5": wm5,
                "veto_breakdown": {"oracle": 0, "hawkes": 0, "friction": 0, "vol_cap": 0, "storm_shield": 0, "dir_drift": 0, "btc_guard": 0, "slot_cap": 0, "imbalance_penalty": 0},
            }
            if cv:
                tb = target_bps_for(arm, tier) or 0
                row["cycle_flush"] = {
                    "variant": "Manual" if "Manual" in arm else ("TargetMtmAll" if "Target" in arm else "V2"),
                    "cycle_state": "MANUAL" if "Manual" in arm else ("TARGET_ARMED" if "Target" in arm else "WATCHING"),
                    "cycle_elapsed_h": 1.0, "cycle_op_gain_e8": 0, "liq_debt_e8": 0, "debt_paid_e8": 0,
                    "g_min_e8": 0, "red_positions_count": 0, "babies_spared": 0, "red_close_cost_e8": 0,
                    "ratio_pct": 0.0, "theta_pct": tb / 100.0 if tb else 11.0, "cycles_completed": 1 if is_t01 else 0,
                    "limbo_hours": 0.0, "vault_locked_e8": vl, "w_op_e8": op, "target_bps": tb,
                }
            snaps.append(row)
        (vdir / sub / "trades.jsonl").write_text("", encoding="utf-8")
        evs = []
        if arm == "M4Manual":
            evs = [
                {"event_type": "manual_command_rejected", "ts_ns": _BASE_NS + 1, "arm": "M4Manual", "requested_arm": "M4Manual",
                 "tier": "Tier200", "cmd_id": "rej1", "action": "ManualPositionClose", "symbol": "SOLUSDT", "side": "Long",
                 "reason": "insufficient_manual_reserve", "required_reserve_e8": 400_000_000, "available_reserve_e8": 250_000_000},
                {"event_type": "manual_command_ack", "ts_ns": _BASE_NS + 2, "arm": "M4Manual", "tier": "Tier200",
                 "cmd_id": "ok1", "action": "ManualPositionClose", "symbol": "ETHUSDT", "side": "Long", "closed_count": 1,
                 "realized_net_e8": -100_000_000, "reserve_reimbursed_e8": 100_000_000, "manual_reserve_after_e8": 250_000_000},
            ]
        (vdir / sub / "events.jsonl").write_text("\n".join(json.dumps(x) for x in evs) + ("\n" if evs else ""), encoding="utf-8")
        (vdir / sub / "regime_1m.jsonl").write_text("", encoding="utf-8")
        (vdir / sub / "open_snap_15m.jsonl").write_text("", encoding="utf-8")
        (vdir / sub / "summary.json").write_text(json.dumps({"arm": arm, "max_abs_drift_e8": 0, "tiers": [s for s in snaps if s["arm"] == arm]}), encoding="utf-8")

    for sym, side, upnl, cc, cov, sf, tier in (
        ("SOLUSDT", "Long", -400_000_000, 400_000_000, False, 150_000_000, "Tier200"),
        ("AAVEUSDT", "Long", -120_000_000, 120_000_000, True, 0, "Tier200"),
        ("EDENUSDT", "Long", 240_000_000, 0, True, 0, "Tier200"),
        ("AVAXUSDT", "Long", 50_000_000, 0, True, 0, "Tier1000"),
    ):
        opens.append({
            "arm": "M4Manual", "tier": tier, "symbol": sym, "side": side, "qty_e8": 100_000_000,
            "entry_px_e8": 100 * E8, "mark_px_e8": 96 * E8 if upnl < 0 else 102 * E8, "liq_px_e8": 80 * E8,
            "upnl_e8": upnl, "hold_secs": 30.0, "entry_ts_ns": _BASE_NS,
            "close_cost_taker_e8": cc, "reserve_covered": cov, "reserve_shortfall_e8": sf,
        })
    (vdir / "latest_state.json").write_text(json.dumps({
        "run_id": "v43g_test", "pulse_seq": 5, "ts_ns": _BASE_NS + 5_000_000_000, "events_processed": 500,
        "global_max_abs_drift_e8": 0, "snapshots": snaps, "open_positions": opens,
    }), encoding="utf-8")


class TestV4Target01AndReserve(unittest.TestCase):
    def test_tooltips_16_of_16_rust_parity_and_constants(self) -> None:
        self.assertEqual((M_CUM_V4, len(V4_ARMS), len(CAUSAL_DIFF_SPECS)), (344, 16, 29))
        self.assertAlmostEqual(T_CRIT_V4, 4.1806, places=4)
        self.assertEqual([a for a, *_ in V4_ARMS][-1], "M4Manual")
        self.assertEqual(arm_badge_label("M3Target01"), "Target01 (+0.10%/+0.07%)")
        expected_defs = {
            "M3Ref": (False, False, False, False, True),
            "M3CycleV2": (True, True, False, False, False),
            "M3TargetV3": (True, True, False, False, False),
            "M3Target01": (False, False, False, False, True),
            "M3Manual": (True, True, False, False, False),
            "M5HeavyRef": (False, False, False, False, True),
            "M5HeavyCycleV2": (True, True, False, False, False),
            "M5HeavyTargetV3": (True, True, False, False, False),
            "M5HeavyTarget01": (False, False, False, False, True),
            "M5Manual": (True, True, False, False, False),
            "M4Ref": (False, False, False, False, True),
            "M4FortressV3": (True, True, True, False, False),
            "M4TargetV3": (True, True, True, True, False),
            "M4TargetV4": (True, True, True, True, False),
            "M4Target01": (False, False, False, False, True),
            "M4Manual": (True, True, True, True, False),
        }
        self.assertEqual(list(ARM_TOOLTIP_META.keys()), [a for a, *_ in V4_ARMS])
        for arm, exp in expected_defs.items():
            meta = ARM_TOOLTIP_META[arm]
            d = meta["defenses"]
            got = (bool(d["volcap"]), bool(d["hyper"]), bool(d["a24"]), bool(d["exp05"]), bool(d["poda"]))
            self.assertEqual(got, exp, msg=f"tooltip defense mismatch on {arm}: {d}")
            if is_target01_arm(arm):
                self.assertIn("Silenciado", str(meta["alerts"]))
                self.assertEqual((target_bps_for(arm, "Tier100"), target_bps_for(arm, "Tier1000")), (10, 7))
        for m_arm in ("M3Manual", "M5Manual"):
            self.assertIn("Opcion A", str(ARM_TOOLTIP_META[m_arm]["desc"]))
            self.assertIn("Fondo 1/5", str(ARM_TOOLTIP_META[m_arm]["desc"]))
            self.assertIn("Silenciado", str(ARM_TOOLTIP_META[m_arm]["alerts"]))
        self.assertIn("Fondo 1/5", str(ARM_TOOLTIP_META["M4Manual"]["desc"]))

    def test_matrix_sticky_api_f15_reserve_ui_lock_and_tracemalloc(self) -> None:
        with tempfile.TemporaryDirectory(prefix="va43g_web_") as tmp:
            vdir = Path(tmp) / "vault"
            _seed_16x4_f15_vault(vdir)
            tracemalloc.start()
            try:
                store = VaultObservatoryStore(vault_dir=vdir)
                st = store.get_audit_payload()
                aud_txt = store.build_audit_text()
                _, peak = tracemalloc.get_traced_memory()
            finally:
                tracemalloc.stop()
            self.assertLess(peak, 25 * 1024 * 1024)
            self.assertEqual((st["m_cum_ref"], len(st["portfolios"]), len(st["differentials"])), (344, 64, 116))
            self.assertIn("F1/5=$2.5000(4/5)", aud_txt)
            for p in st["portfolios"]:
                self.assertEqual(
                    p["e_total_mtm_e8"],
                    p["op_wallet_e8"] + p["upnl_e8"] + p["vault_locked_e8"] + p["manual_reserve_e8"],
                )
                if p["arm"] in TARGET01_ARMS:
                    self.assertTrue(p["is_target01"])
                    self.assertGreater(p["vault_locked_e8"], 0)
                    self.assertEqual(p["manual_reserve_e8"], 0)
                    self.assertEqual(p["target_bps"], 10 if p["tier"] in ("Tier100", "Tier200") else 7)

            kcache = KlinesCache(vault_dir=vdir, store=store, offline=True)
            srv = ThreadingHTTPServer(("127.0.0.1", 0), make_observatory_handler(store, kcache, status_cache_ttl_s=0.0))
            base = f"http://127.0.0.1:{srv.server_address[1]}"
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            try:
                st_http = json.loads(_get(f"{base}/api/status"))
                opens = {(o["symbol"], o["tier"]): o for o in st_http["open_positions"]}
                self.assertEqual((opens[("SOLUSDT", "Tier200")]["reserve_covered"], opens[("SOLUSDT", "Tier200")]["reserve_shortfall_e8"]), (False, 150_000_000))
                self.assertEqual((opens[("AAVEUSDT", "Tier200")]["reserve_covered"], opens[("AAVEUSDT", "Tier200")]["close_cost_taker_e8"]), (True, 120_000_000))
                self.assertEqual((opens[("AVAXUSDT", "Tier1000")]["reserve_covered"], opens[("AVAXUSDT", "Tier1000")]["close_cost_taker_e8"]), (True, 0))
                mx_html = render_matrix_html()
                for tok in ("position: sticky", "height: auto; min-height: 100%", ".b-t01", ".b-f15", ".btn-manual:disabled", "+0.10", "F1/5"):
                    self.assertIn(tok, mx_html)
                evs = json.loads(_get(f"{base}/api/vault/M4Manual/events?tier=Tier200"))["items"]
                self.assertTrue(any(e.get("reserve_reimbursed_e8") == 100_000_000 for e in evs))
                self.assertTrue(any(e.get("required_reserve_e8") == 400_000_000 for e in evs))
            finally:
                srv.shutdown()
                srv.server_close()

            node = shutil.which("node")
            if node:
                js = COMMON_JS + r"""
const mr = 2.5;
const u = normPos({arm:"M4Manual",tier:"Tier200",symbol:"SOLUSDT",side:"Long",qty:1,entry_px:100,mark_px:96,tp_px:0,liq_px:80,dist_liq_pct:16,upnl_usd:-4,close_cost_taker_usd:4,reserve_covered:false,reserve_shortfall_usd:1.5,age_secs:30},200,mr);
const c = normPos({arm:"M4Manual",tier:"Tier200",symbol:"AAVEUSDT",side:"Long",qty:1,entry_px:100,mark_px:98.8,tp_px:0,liq_px:80,dist_liq_pct:18,upnl_usd:-1.2,close_cost_taker_usd:1.2,reserve_covered:true,reserve_shortfall_usd:0,age_secs:30},200,mr);
const g = normPos({arm:"M4Manual",tier:"Tier1000",symbol:"AVAXUSDT",side:"Long",qty:1,entry_px:100,mark_px:101,tp_px:0,liq_px:80,dist_liq_pct:21,upnl_usd:1,close_cost_taker_usd:0,reserve_covered:true,reserve_shortfall_usd:0,age_secs:30},1000,0);
const html = renderOpenRows([u, c, g], "", "", false);
if (!html.includes('disabled title="Falta $1.5000 en F1/5">Cerrar (Falta $1.5000)</button>')) throw new Error("uncovered button not disabled: " + html);
if (!html.includes('<span class="badge b-f15">CUBIERTO F1/5</span> <button type="button" class="btn-manual" onclick="manualClosePos(\'M4Manual\',\'Tier200\',\'AAVEUSDT\',\'Long\',event,1.2000,2.5000)">Cerrar</button>')) throw new Error("covered button mismatch: " + html);
if (!html.includes('onclick="manualClosePos(\'M4Manual\',\'Tier1000\',\'AVAXUSDT\',\'Long\',event,0,0.0000)">Cerrar</button>')) throw new Error("green 0-reserve button mismatch: " + html);
let confirmed = ""; global.window = { confirm: (m) => { confirmed = m; return false; } };
manualClosePos("M4Manual","Tier200","AAVEUSDT","Long",null,1.2,2.5);
if (!confirmed.includes("Reembolso F1/5: +$1.2000 (Saldo F1/5: $2.5000 -> $1.3000)")) throw new Error("confirm breakdown mismatch: " + confirmed);
"""
                js_p = Path(tmp) / "ui_check.js"
                js_p.write_text(js, encoding="utf-8")
                proc = subprocess.run([node, str(js_p)], capture_output=True, text=True, check=False)
                self.assertEqual(proc.returncode, 0, msg=proc.stderr + proc.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
