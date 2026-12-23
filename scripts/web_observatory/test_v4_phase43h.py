#!/usr/bin/env python3
"""Phase 4.3-H Web Observatory tests: Stepper, MODE-DRAIN, Uptime, Cycles, F1/5 4dec, Universal Sort."""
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
import urllib.error
import urllib.request

sys.dont_write_bytecode = True
_SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from web_observatory import E8, TARGET01_ARMS, V4_ARMS, V4_DEFAULT_TIERS, is_target01_arm  # noqa: E402
from web_observatory.http_server import make_observatory_handler  # noqa: E402
from web_observatory.klines_cache import KlinesCache  # noqa: E402
from web_observatory.manual_cmd import enqueue_global_drain, enqueue_set_target  # noqa: E402
from web_observatory.ui_arm_tooltips import ARM_TOOLTIP_META  # noqa: E402
from web_observatory.ui_common_js import COMMON_JS  # noqa: E402
from web_observatory.ui_matrix import render_matrix_html  # noqa: E402
from web_observatory.ui_operator_controls import OPERATOR_CTRL_JS  # noqa: E402
from web_observatory.ui_table_sort import TABLE_SORT_JS  # noqa: E402
from web_observatory.ui_templates import render_dashboard_html, render_legacy_html  # noqa: E402
from web_observatory.vault_store import VaultObservatoryStore  # noqa: E402

_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
_TIER_USD = {"Tier100": 100, "Tier200": 200, "Tier1000": 1000, "Tier2000": 2000}
_BASE_NS = 1_770_000_000_000_000_000


def _req(url: str, method: str = "GET", body: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    hdr = {"Content-Type": "application/json"} if data is not None else {}
    r = urllib.request.Request(url, method=method, data=data, headers=hdr)
    try:
        with _OPENER.open(r, timeout=5.0) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read().decode("utf-8"))


def _seed_43h_vault(vdir: Path) -> None:
    snaps = []
    for arm, sub, _sh, _lb, is_ref, _uv, cv in V4_ARMS:
        (vdir / sub).mkdir(parents=True, exist_ok=True)
        for tier in V4_DEFAULT_TIERS:
            w0 = _TIER_USD[tier] * E8
            vl = 0 if is_ref else (12 * E8 if arm == "M4Manual" else 8 * E8)
            mr = 150_000_000 if (arm == "M4Manual" and tier == "Tier200") else 0
            cyc = 2 if (cv and arm != "M3Ref") else 0
            tb = 150 if (arm == "M4Manual" and tier == "Tier200") else 0
            row = {
                "arm": arm, "tier": tier, "wallet_e8": w0 + vl, "unrealized_pnl_e8": 0,
                "equity_mtm_e8": w0 + 2 * vl + mr, "realized_net_e8": 2 * vl, "fees_e8": 100_000,
                "funding_e8": 0, "max_abs_drift_e8": 0, "trades_closed": 4, "wins": 4, "losses": 0,
                "win_rate": 1.0, "avg_win_usd": 1.0, "avg_loss_usd": 0.0, "active_slots": 1 if tier == "Tier200" else 0,
                "active_longs": 1 if tier == "Tier200" else 0, "active_shorts": 0, "resting_entries": 0,
                "zombies_open": 0, "liquidations_count": 0, "queue_aborts_count": 0,
                "tranche_collapse_count": 0, "skipped_min_notional_count": 0, "mae_p95_bps": 1.0,
                "mae_p99_bps": 1.5, "hold_median_secs": 8.0, "hold_p95_secs": 12.0,
                "markout_1s_bps": 0.1, "markout_5s_bps": 0.2, "markout_15s_bps": 0.3,
                "manual_reserve_e8": mr, "manual_reserve_usd": mr / E8, "manual_win_mod5": 3 if mr else 0,
                "cycles_completed": cyc, "target_bps": tb,
                "veto_breakdown": {"oracle": 0, "hawkes": 0, "friction": 0, "vol_cap": 0, "storm_shield": 0, "dir_drift": 0, "btc_guard": 0, "slot_cap": 0, "imbalance_penalty": 0},
            }
            if cv:
                row["cycle_flush"] = {
                    "variant": "Manual" if arm == "M4Manual" else ("TargetMtmAll" if "Target" in arm else "V2"),
                    "cycle_state": "TARGET_ARMED" if (tb or "Target" in arm) else ("MANUAL" if arm == "M4Manual" else "WATCHING"),
                    "cycle_elapsed_h": 1.0, "cycle_op_gain_e8": 0, "liq_debt_e8": 0, "debt_paid_e8": 0,
                    "g_min_e8": 0, "red_positions_count": 0, "babies_spared": 0, "red_close_cost_e8": 0,
                    "ratio_pct": 0.0, "theta_pct": tb / 100.0 if tb else 10.0, "cycles_completed": cyc,
                    "limbo_hours": 0.0, "vault_locked_e8": vl, "w_op_e8": w0 + vl, "target_bps": tb,
                }
            snaps.append(row)
        for fn in ("trades.jsonl", "events.jsonl", "regime_1m.jsonl", "open_snap_15m.jsonl"):
            (vdir / sub / fn).write_text("", encoding="utf-8")
        (vdir / sub / "summary.json").write_text(json.dumps({"arm": arm, "max_abs_drift_e8": 0, "tiers": [s for s in snaps if s["arm"] == arm]}), encoding="utf-8")
    (vdir / "latest_state.json").write_text(json.dumps({
        "run_id": "v43h_web", "pulse_seq": 10, "ts_ns": _BASE_NS + 15_120_000_000_000,
        "uptime_secs": 15_120, "unlimited_runtime": True, "global_drain_mode": False, "total_open_positions": 14,
        "events_processed": 999, "global_max_abs_drift_e8": 0, "snapshots": snaps, "open_positions": [],
    }), encoding="utf-8")


class TestV4Phase43H(unittest.TestCase):
    def test_endpoints_set_target_and_drain_mode_validation_503_400_202(self) -> None:
        with tempfile.TemporaryDirectory(prefix="v43h_api_") as tmp:
            vdir, cmd_dir = Path(tmp) / "vault", Path(tmp) / "cmds"
            _seed_43h_vault(vdir)
            store = VaultObservatoryStore(vault_dir=vdir)
            kcache = KlinesCache(vault_dir=vdir, store=store, offline=True)

            srv503 = ThreadingHTTPServer(("127.0.0.1", 0), make_observatory_handler(store, kcache, status_cache_ttl_s=0.0))
            u503 = f"http://127.0.0.1:{srv503.server_address[1]}"
            threading.Thread(target=srv503.serve_forever, daemon=True).start()
            try:
                c1, _ = _req(f"{u503}/api/manual/set-target", "POST", {"arm": "M4Manual", "tier": "Tier200", "target_bps": 100})
                c2, _ = _req(f"{u503}/api/system/drain-mode", "POST", {"enabled": True})
                self.assertEqual((c1, c2), (503, 503))
            finally:
                srv503.shutdown()
                srv503.server_close()

            srv = ThreadingHTTPServer(("127.0.0.1", 0), make_observatory_handler(store, kcache, status_cache_ttl_s=0.0, manual_cmd_dir=cmd_dir))
            base = f"http://127.0.0.1:{srv.server_address[1]}"
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            try:
                for bad in (
                    {"arm": "M3Ref", "tier": "Tier200", "target_bps": 50},
                    {"arm": "M4Manual", "tier": "Tier200", "target_bps": 591},
                    {"arm": "M4Manual", "tier": "Tier200", "target_bps": -1},
                    {"arm": "M4Manual", "tier": "Tier200", "target_bps": True},
                    {"arm": "M4Manual", "tier": "Tier200", "target_bps": "100"},
                ):
                    code, _ = _req(f"{base}/api/manual/set-target", "POST", bad)
                    self.assertEqual(code, 400, msg=f"expected 400 for {bad}")
                for bad_d in ({"enabled": "true"}, {"enabled": 1}, {"enabled": None}, {}):
                    code, _ = _req(f"{base}/api/system/drain-mode", "POST", bad_d)
                    self.assertEqual(code, 400, msg=f"expected 400 drain for {bad_d}")

                c_off, r_off = _req(f"{base}/api/manual/set-target", "POST", {"arm": "M4Manual", "tier": "Tier200", "target_bps": 0})
                c_max, r_max = _req(f"{base}/api/manual/set-target", "POST", {"arm": "M4Manual", "tier": "Tier200", "target_bps": 590})
                self.assertEqual((c_off, r_off["target_bps"]), (202, 0))
                self.assertEqual((c_max, r_max["target_bps"]), (202, 590))
                c_don, r_don = _req(f"{base}/api/system/drain-mode", "POST", {"enabled": True})
                c_doff, r_doff = _req(f"{base}/api/system/drain-mode", "POST", {"enabled": False})
                self.assertEqual((c_don, r_don["enabled"]), (202, True))
                self.assertEqual((c_doff, r_doff["enabled"]), (202, False))
                enqueue_set_target(cmd_dir, "M4Manual", "Tier100", 25)
                enqueue_global_drain(cmd_dir, True)
                self.assertGreaterEqual(len(list(cmd_dir.glob("*.json"))), 6)

                st_code, st = _req(f"{base}/api/status")
                mx_code, mx = _req(f"{base}/api/matrix")
                self.assertEqual((st_code, mx_code), (200, 200))
                for p_obj in (st, mx):
                    self.assertTrue(p_obj["unlimited_runtime"])
                    self.assertFalse(p_obj["global_drain_mode"])
                    self.assertEqual((p_obj["uptime_secs"], p_obj["total_open_positions"]), (15_120, 14))
                    self.assertEqual(p_obj["cycle_totals"]["global"], 88)
                    self.assertEqual(p_obj["cycle_totals"]["by_group"], {"M3": 24, "M5": 24, "M4": 40})
            finally:
                srv.shutdown()
                srv.server_close()

    def test_ui_html_tooltips_sort_stepper_uptime_drain_and_tracemalloc(self) -> None:
        tracemalloc.start()
        try:
            html_m, html_d, html_l = render_matrix_html(), render_dashboard_html(), render_legacy_html()
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        self.assertLess(peak, 25 * 1024 * 1024)
        for route, h in (("/matrix", html_m), ("/", html_d), ("/legacy", html_l)):
            self.assertIn('id="uptimeDhm"', h, msg=route)
            self.assertIn('id="btnDrainMode"', h, msg=route)
            self.assertIn('id="cycGlobalBadge"', h, msg=route)
            self.assertNotIn("AVANCE PILOTO 168H", h, msg=route)
            self.assertNotIn('id="timeBarTrack"', h, msg=route)
            self.assertNotRegex(h, r"https?://")
        for tok in ('id="tblArms" data-sortable="1"', 'id="tblCycles" data-sortable="1"', 'id="tblDiffs" data-sortable="1"',
                    'id="tblOpen" data-sortable="1"', 'id="tblEvents" data-sortable="1"', 'id="tblFifo" data-sortable="1"',
                    'id="tblVaults" data-sortable="1"', 'id="tblMarket" data-sortable="1"', 'id="tblTrades" data-server-sort="1"'):
            self.assertIn(tok, html_d)
        self.assertIn('id="tblLegOpen" data-sortable="1"', html_l)
        self.assertIn('id="tblLegTrades" data-server-sort="1"', html_l)
        self.assertIn("mx-vl-f15", html_m)
        for arm in TARGET01_ARMS:
            self.assertTrue(is_target01_arm(arm))
            self.assertIn("NET_50_50", str(ARM_TOOLTIP_META[arm]["desc"]))
        self.assertIn("Stepper", str(ARM_TOOLTIP_META["M4Manual"]["desc"]))

        node = shutil.which("node")
        if node:
            js = (
                "global.window = global; global.document = { body: { dataset: {} }, querySelectorAll: () => [], addEventListener: () => {} };\n"
                + COMMON_JS + "\n" + OPERATOR_CTRL_JS + "\n" + TABLE_SORT_JS + "\n" + r"""
if (fmtUptimeDhm(8 * 86400 + 3 * 3600 + 5 * 60, 0) !== "8d 03h 05m") throw new Error("8d uptime fail");
const stpHtml = renderManualStepperHtml("Tier200", 0);
if (stpHtml.includes("<select") || !stpHtml.includes("OFF") || !stpHtml.includes("data-delta=\"1\"")) throw new Error("stepper html invalid");
if (fmtTargetBps(0) !== "OFF" || fmtTargetBps(1) !== "+0.01%" || fmtTargetBps(590) !== "+5.90%") throw new Error("fmtTargetBps fail");
const p1 = vortexTableSort._parseVal("-$12.3456"), p2 = vortexTableSort._parseVal("+$9.0000"), pEmpty = vortexTableSort._parseVal("-");
if (!(p1.num === -12.3456 && p2.num === 9 && pEmpty.empty)) throw new Error("sort parser fail");
const pDhm = vortexTableSort._parseVal("2d 01h 00m"), pHms = vortexTableSort._parseVal("01h 00m 05s");
if (!(pDhm.num === 176400 && pHms.num === 3605)) throw new Error("duration parser fail");
"""
            )
            with tempfile.TemporaryDirectory(prefix="v43h_js_") as tmp:
                p = Path(tmp) / "check.js"
                p.write_text(js, encoding="utf-8")
                res = subprocess.run([node, str(p)], capture_output=True, text=True, check=False)
                self.assertEqual(res.returncode, 0, msg=res.stderr + res.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
