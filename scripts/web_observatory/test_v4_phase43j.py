#!/usr/bin/env python3
"""Phase 4.3-J Web Observatory tests: cycle_* reset counters, legacy compat, UI 16-arm Node, AST/RAM."""
from __future__ import annotations

import ast, json, shutil, subprocess, sys, tempfile, threading, time, tracemalloc, unittest, urllib.error, urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.dont_write_bytecode = True
_REPO = Path(__file__).resolve().parents[2]
if str(_REPO / "scripts") not in sys.path:
    sys.path.insert(0, str(_REPO / "scripts"))

from web_observatory import (  # noqa: E402
    DIR_DRIFT_ARMS, E8, MANUAL_ARMS, M_CUM_V4, STORM_SHIELD_ARMS, T_CRIT_V4, V4_ARMS, V4_DEFAULT_TIERS,
)
from web_observatory.http_server import make_observatory_handler  # noqa: E402
from web_observatory.klines_cache import KlinesCache  # noqa: E402
from web_observatory.live_matrix_reader import LiveMatrixReader  # noqa: E402
from web_observatory.ui_common_js import COMMON_JS  # noqa: E402
from web_observatory.ui_matrix import MATRIX_JS, render_matrix_html  # noqa: E402
from web_observatory.ui_operator_controls import OPERATOR_CTRL_JS  # noqa: E402
from web_observatory.vault_store import VaultObservatoryStore  # noqa: E402

_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
_TIER_USD = {"Tier100": 100, "Tier200": 200, "Tier1000": 1000, "Tier2000": 2000}
_REF_3 = frozenset({"M3Ref", "M5HeavyRef", "M4Ref"})
_CYCLE_13 = tuple(a for a, *_ in V4_ARMS if a not in _REF_3)
_CYCLE_10 = (
    "cycle_start_w_op_e8", "cycle_start_w_op_usd", "cycle_realized_net_e8", "cycle_realized_net_usd",
    "cycle_mtm_pct", "cycle_trades_closed", "cycle_win_rate_pct",
    "cycle_liquidations", "cycle_a24_vetoes", "cycle_dd_vetoes",
)
_BASE_NS = 1_775_000_000_000_000_000


def _http_json(url: str) -> tuple[int, dict]:
    try:
        with _OPENER.open(urllib.request.Request(url), timeout=5.0) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read().decode("utf-8"))


def _seed_43j(vdir: Path, live_path: Path, *, legacy: bool = False) -> None:
    snaps, live_ports = [], []
    for arm, sub, _sh, _lb, _tr, _un, cvar in V4_ARMS:
        (vdir / sub).mkdir(parents=True, exist_ok=True)
        for fn in ("trades.jsonl", "events.jsonl", "regime_1m.jsonl", "open_snap_15m.jsonl"):
            (vdir / sub / fn).write_text("", encoding="utf-8")
        is_cyc, is_man = arm not in _REF_3, arm in MANUAL_ARMS
        ss_tot, dd_tot = (4 if arm in STORM_SHIELD_ARMS else 0), (3 if arm in DIR_DRIFT_ARMS else 0)
        for tier in V4_DEFAULT_TIERS:
            w0, vl = _TIER_USD[tier] * E8, (250_000_000 if (is_cyc and not legacy) else (150_000_000 if is_cyc else 0))
            mr, mw5, net_e8 = ((125_000_000, 2) if is_man else (0, 0)) + (420_000_000 if legacy else 500_000_000,)
            op_w = w0 + (300_000_000 if legacy else (250_000_000 if is_cyc else 500_000_000))
            eq, (tr_c, wins_c, liqs_c) = op_w + vl + mr, ((9, 7, 2) if legacy else (12, 10, 1))
            wr_f, mtm_pct = wins_c / float(tr_c), round(((eq - w0) / float(w0)) * 100.0, 4)
            cf = (
                {"variant": "Manual" if is_man else ("V2" if "V2" in cvar else "TargetMtmAll"),
                 "cycle_state": "MANUAL" if is_man else ("LOCKED_24H" if "V2" in cvar else "TARGET_ARMED"),
                 "cycles_completed": 1, "vault_locked_e8": vl, "w_op_e8": op_w,
                 "cycle_start_w_op_e8": 0 if (legacy and "V2" in cvar) else op_w} if is_cyc else None
            )
            snap = {
                "arm": arm, "tier": tier, "wallet_e8": op_w, "unrealized_pnl_e8": 0, "equity_mtm_e8": eq,
                "realized_net_e8": net_e8, "max_abs_drift_e8": 0, "trades_closed": tr_c, "wins": wins_c,
                "losses": tr_c - wins_c, "win_rate": wr_f, "liquidations_count": liqs_c, "active_slots": 0,
                "active_longs": 0, "active_shorts": 0, "manual_reserve_e8": mr, "manual_win_mod5": mw5,
                "veto_breakdown": {"vol_cap": 0, "storm_shield": ss_tot, "dir_drift": dd_tot},
                "cycles_completed": 1 if is_cyc else 0,
            }
            lport = {
                "arm": arm, "tier": tier, "w0_e8": w0, "w_op_e8": op_w, "op_wallet_e8": op_w,
                "vault_locked_e8": vl, "manual_reserve_e8": mr, "manual_win_mod5": mw5, "upnl_e8": 0,
                "e_total_mtm_e8": eq, "realized_net_e8": net_e8, "max_abs_drift_e8": 0, "trades_closed": tr_c,
                "win_rate_pct": round(wr_f * 100.0, 1), "liquidations": liqs_c, "storm_shield_vetoes": ss_tot,
                "dir_drift_vetoes": dd_tot, "active_slots": 0, "active_longs": 0, "active_shorts": 0,
                "cycles_completed": 1 if is_cyc else 0, "open_positions": [],
            }
            if cf is not None:
                snap["cycle_flush"], lport["cycle_flush"] = cf, cf
            if not legacy:
                cyc = {
                    "cycle_start_w_op_e8": op_w if is_cyc else w0, "cycle_start_w_op_usd": (op_w if is_cyc else w0) / E8,
                    "cycle_realized_net_e8": 0 if is_cyc else net_e8, "cycle_realized_net_usd": 0.0 if is_cyc else (net_e8 / E8),
                    "cycle_mtm_pct": 0.0 if is_cyc else mtm_pct, "cycle_trades_closed": 0 if is_cyc else tr_c,
                    "cycle_win_rate_pct": 0.0 if is_cyc else round(wr_f * 100.0, 1),
                    "cycle_liquidations": 0 if is_cyc else liqs_c, "cycle_a24_vetoes": 0 if is_cyc else ss_tot,
                    "cycle_dd_vetoes": 0 if is_cyc else dd_tot,
                }
                snap.update(cyc)
                lport.update(cyc)
            snaps.append(snap)
            live_ports.append(lport)
        (vdir / sub / "summary.json").write_text(json.dumps({"arm": arm, "max_abs_drift_e8": 0, "tiers": []}), encoding="utf-8")
    rid = "v43j_leg" if legacy else "v43j_run"
    (vdir / "latest_state.json").write_text(json.dumps({
        "run_id": rid, "pulse_seq": 4, "ts_ns": _BASE_NS, "uptime_secs": 300, "unlimited_runtime": True,
        "global_drain_mode": False, "total_open_positions": 0, "events_processed": 900,
        "global_max_abs_drift_e8": 0, "snapshots": snaps, "open_positions": [],
    }), encoding="utf-8")
    live_path.write_text(json.dumps({
        "schema_version": 1, "run_id": rid, "status": "RUNNING", "classification": "DIAGNOSTIC_ABLATION_ONLY",
        "m_cum_ref": M_CUM_V4, "t_crit_ref": T_CRIT_V4, "live_seq": 7, "pulse_seq": 4, "ts_ns": _BASE_NS,
        "wall_ts_ms": int(time.time() * 1000), "uptime_secs": 300, "unlimited_runtime": True,
        "global_drain_mode": False, "total_open_positions": 0, "events_processed": 900,
        "global_max_abs_drift_e8": 0, "portfolios": live_ports,
    }), encoding="utf-8", newline="\n")


class TestV4Phase43J(unittest.TestCase):
    def _serve(self, vdir: Path, live_path: Path | None = None) -> str:
        store = VaultObservatoryStore(vault_dir=vdir)
        kcache = KlinesCache(vault_dir=vdir, store=store, offline=True)
        srv = ThreadingHTTPServer(("127.0.0.1", 0), make_observatory_handler(store, kcache, status_cache_ttl_s=0.0, live_matrix_path=live_path))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (srv.shutdown(), srv.server_close()))
        return f"http://127.0.0.1:{srv.server_address[1]}"

    def test_1_api_matrix_ram_and_vault_fallback_cycle_reset(self) -> None:
        with tempfile.TemporaryDirectory(prefix="v43j_mx_") as tmp:
            vdir, lpath = Path(tmp) / "vault", Path(tmp) / "live_matrix.json"
            _seed_43j(vdir, lpath, legacy=False)
            base = self._serve(vdir, live_path=lpath)
            c_ram, d_ram = _http_json(f"{base}/api/matrix")
            lpath.unlink()
            c_fb, d_fb = _http_json(f"{base}/api/matrix")
            self.assertEqual((c_ram, c_fb), (200, 200))
            for src, payload in (("ram_1hz", d_ram), ("vault_fallback", d_fb)):
                self.assertEqual((payload["live_source"], len(payload["portfolios"])), (src, 64))
                by_k = {(p["arm"], p["tier"]): p for p in payload["portfolios"]}
                for p in payload["portfolios"]:
                    self.assertTrue(all(k in p for k in _CYCLE_10), msg=f"{src} missing cycle_* on {p['arm']}")
                for arm in _CYCLE_13:
                    p = by_k[(arm, "Tier200")]
                    self.assertEqual((p["cycles_completed"], p["cycle_trades_closed"], p["cycle_realized_net_e8"], p["cycle_liquidations"], p["cycle_a24_vetoes"], p["cycle_dd_vetoes"]), (1, 0, 0, 0, 0, 0))
                    self.assertEqual((p["cycle_mtm_pct"], p["cycle_realized_net_usd"], p["cycle_win_rate_pct"]), (0.0, 0.0, 0.0))
                    self.assertEqual((p["cycle_start_w_op_e8"], p["trades_closed"], p["realized_net_e8"], p["vault_locked_e8"], p["liquidations"]), (p["op_wallet_e8"], 12, 500_000_000, 250_000_000, 1))
                    if arm in MANUAL_ARMS:
                        self.assertEqual((p["manual_reserve_e8"], p["manual_win_mod5"]), (125_000_000, 2))
                for arm in _REF_3:
                    p = by_k[(arm, "Tier200")]
                    self.assertEqual((p["cycles_completed"], p["cycle_trades_closed"], p["cycle_realized_net_e8"], p["cycle_liquidations"]), (0, 12, 500_000_000, 1))
                    self.assertGreater(p["cycle_mtm_pct"], 0.0)

    def test_2_legacy_v41_v421_vault_fallback_compat(self) -> None:
        with tempfile.TemporaryDirectory(prefix="v43j_leg_") as tmp:
            vdir, lpath = Path(tmp) / "vault", Path(tmp) / "live_matrix.json"
            _seed_43j(vdir, lpath, legacy=True)
            base = self._serve(vdir, live_path=lpath)
            _, d_ram = _http_json(f"{base}/api/matrix")
            lpath.unlink()
            _, d_fb = _http_json(f"{base}/api/matrix")
            for src, payload in (("ram_1hz", d_ram), ("vault_fallback", d_fb)):
                by_k = {(p["arm"], p["tier"]): p for p in payload["portfolios"]}
                for arm in ("M3CycleV2", "M5HeavyCycleV2", "M4FortressV3", "M4TargetV3", "M3Ref"):
                    p = by_k[(arm, "Tier200")]
                    self.assertEqual(p["cycle_start_w_op_e8"], max(p["w0_e8"], p["w_op_e8"]), msg=f"{src} {arm}")
                    self.assertGreater(p["cycle_start_w_op_e8"], 0)
                    self.assertEqual((p["cycle_realized_net_e8"], p["cycle_trades_closed"], p["cycle_liquidations"]), (420_000_000, 9, 2))
                    self.assertAlmostEqual(p["cycle_win_rate_pct"], p["win_rate_pct"], places=1)
                    self.assertAlmostEqual(p["cycle_mtm_pct"], p["e_mtm_pct_w0"], places=4)
                self.assertEqual((by_k[("M4TargetV3", "Tier200")]["cycle_a24_vetoes"], by_k[("M4TargetV3", "Tier200")]["cycle_dd_vetoes"]), (4, 3))

    def test_3_ui_matrix_structural_and_node_runtime_all_16_arms(self) -> None:
        html = render_matrix_html()
        for tok in ("cycle_mtm_pct", "cycle_realized_net_usd", "cycle_trades_closed", "cycle_win_rate_pct", "cycle_liquidations", "cycle_a24_vetoes", "cycle_dd_vetoes", "Total corrida"):
            self.assertIn(tok, html)
        node = shutil.which("node")
        self.assertIsNotNone(node, "Node.js required for ui_matrix runtime check")
        ports_js = [
            {
                "arm": arm, "tier": "Tier200", "w0_usd": 200.0, "w_op_usd": 202.5, "op_wallet_usd": 202.5,
                "vault_locked_usd": 2.5 if arm not in _REF_3 else 0.0, "manual_reserve_usd": 1.25 if arm in MANUAL_ARMS else 0.0,
                "manual_win_mod5": 2 if arm in MANUAL_ARMS else 0, "upnl_usd": 0.0, "e_total_mtm_usd": 206.25 if arm in MANUAL_ARMS else 205.0,
                "e_mtm_pct_w0": 2.5, "realized_net_usd": 5.0, "trades_closed": 12, "win_rate_pct": 83.3, "liquidations": 1,
                "active_slots": 0, "active_longs": 0, "active_shorts": 0, "cycles_completed": 1 if arm not in _REF_3 else 0,
                "storm_shield_vetoes": 4 if arm in STORM_SHIELD_ARMS else 0, "dir_drift_vetoes": 3 if arm in DIR_DRIFT_ARMS else 0,
                "cycle_variant": cvar, "is_manual": arm in MANUAL_ARMS, "uses_storm_shield": arm in STORM_SHIELD_ARMS,
                "uses_dir_drift": arm in DIR_DRIFT_ARMS, "cycle_start_w_op_usd": 202.5 if arm not in _REF_3 else 200.0,
                "cycle_realized_net_usd": 0.0 if arm not in _REF_3 else 5.0, "cycle_mtm_pct": 0.0 if arm not in _REF_3 else 2.5,
                "cycle_trades_closed": 0 if arm not in _REF_3 else 12, "cycle_win_rate_pct": 0.0 if arm not in _REF_3 else 83.3,
                "cycle_liquidations": 0 if arm not in _REF_3 else 1, "cycle_a24_vetoes": 0 if arm not in _REF_3 else (4 if arm in STORM_SHIELD_ARMS else 0),
                "cycle_dd_vetoes": 0 if arm not in _REF_3 else (3 if arm in DIR_DRIFT_ARMS else 0),
            }
            for arm, _, _, _, _, _, cvar in V4_ARMS
        ]
        js = (
            "global.window=global;global.document={getElementById:()=>null,querySelectorAll:()=>[],addEventListener:()=>{}};\n"
            + COMMON_JS + "\n" + OPERATOR_CTRL_JS + "\n" + MATRIX_JS.replace("initMatrix();", "") + "\n"
            + f"const PORTS={json.dumps(ports_js)},REF=new Set({json.dumps(sorted(_REF_3))}),SS=new Set({json.dumps(sorted(STORM_SHIELD_ARMS))}),DD=new Set({json.dumps(sorted(DIR_DRIFT_ARMS))});\n"
            + r"""MX.status={portfolios:PORTS};for(const raw of PORTS){const c=normPort(raw),isCyc=!REF.has(raw.arm),out=buildMatrixCellParts(raw.arm,"Tier200",c,isCyc),full=out.topHtml+out.footHtml;if(isCyc){for(const t of ["0.00%","$0.00","0.0%","0 (0%)","<span class=\"mx-k\">Liq</span><span class=\"mx-v \">0</span>","Total corrida","$202.50","<span class=\"mx-k\">Cyc</span><span class=\"b-cyc-arm\">1</span>"])if(!full.includes(t))throw new Error(raw.arm+" miss "+t);if(raw.is_manual){if(!full.includes("F1/5 $1.2500 (2/5)")||!full.includes("$3.7500"))throw new Error(raw.arm+" F1/5");}else if(!full.includes("$2.50"))throw new Error(raw.arm+" VL");if(SS.has(raw.arm)&&(!full.includes("<span class=\"mx-k\">A2.4</span><span class=\"mx-v mut\">0</span>")||!full.includes("Total corrida: 4")))throw new Error(raw.arm+" A2.4");if(DD.has(raw.arm)&&(!full.includes("<span class=\"mx-k\">DD</span><span class=\"mx-v mut\">0</span>")||!full.includes("Total corrida: 3")))throw new Error(raw.arm+" DD");}else{for(const t of ["+2.50%","+$5.00","12 (83%)","mx-liq-bad\">1</span>"])if(!full.includes(t))throw new Error("Ref "+raw.arm+" miss "+t);if(!out.hasLiq||full.includes("Total corrida"))throw new Error("Ref "+raw.arm+" leak");}}"""
        )
        with tempfile.TemporaryDirectory(prefix="v43j_js_") as tmp:
            jp = Path(tmp) / "check43j.js"
            jp.write_text(js, encoding="utf-8")
            res = subprocess.run([node, str(jp)], capture_output=True, text=True, check=False)
            self.assertEqual(res.returncode, 0, msg=res.stderr + res.stdout)

    def test_4_ast_caps_encoding_and_tracemalloc_budget(self) -> None:
        for p in sorted((_REPO / "scripts" / "web_observatory").glob("*.py")) + [_REPO / "scripts" / "vortex_paper_ablation_web.py"]:
            raw = p.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf") or b"\r\n" in raw, msg=f"BOM/CRLF in {p.name}")
            txt = raw.decode("utf-8")
            cap = 240 if p.name == "test_v4_phase43j.py" else 400
            self.assertLessEqual(len(txt.splitlines()), cap, msg=f"{p.name} > {cap} lines")
            for n in ast.walk(ast.parse(txt, filename=p.name)):
                if isinstance(n, ast.ExceptHandler):
                    self.assertIsNotNone(n.type, msg=f"bare except in {p.name}:{n.lineno}")
                    self.assertFalse(len(n.body) == 1 and isinstance(n.body[0], ast.Pass), msg=f"silent pass in {p.name}:{n.lineno}")
        with tempfile.TemporaryDirectory(prefix="v43j_ram_") as tmp:
            vdir, lpath = Path(tmp) / "vault", Path(tmp) / "live_matrix.json"
            _seed_43j(vdir, lpath, legacy=False)
            tracemalloc.start()
            try:
                _ = VaultObservatoryStore(vault_dir=vdir).get_audit_payload()
                _ = LiveMatrixReader(lpath, vault_dir=vdir).read_normalized()
                _ = render_matrix_html()
                _, peak = tracemalloc.get_traced_memory()
            finally:
                tracemalloc.stop()
            self.assertLess(peak, 25 * 1024 * 1024, msg=f"tracemalloc peak {peak} >= 25 MiB")


if __name__ == "__main__":
    unittest.main(verbosity=2)
