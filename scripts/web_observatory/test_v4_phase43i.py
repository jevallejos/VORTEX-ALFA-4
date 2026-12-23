#!/usr/bin/env python3
"""Phase 4.3-I Web, Telegram, Deploy & E2E tests: 16x4 (M3/M5/M4Manual), Hover Zoom, 6-col Open Panel."""
from __future__ import annotations

import ast
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import tracemalloc
import unittest
import urllib.error
import urllib.request

sys.dont_write_bytecode = True
_REPO = Path(__file__).resolve().parents[2]
_SCRIPTS = _REPO / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import vortex_alfa4_telegram as tg  # noqa: E402
from web_observatory import CAUSAL_DIFF_SPECS, E8, MANUAL_ARMS, M_CUM_V4, T_CRIT_V4, V4_ARMS, V4_DEFAULT_TIERS  # noqa: E402
from web_observatory.http_server import make_observatory_handler  # noqa: E402
from web_observatory.klines_cache import KlinesCache  # noqa: E402
from web_observatory.live_matrix_reader import LiveMatrixReader  # noqa: E402
from web_observatory.ui_arm_tooltips import ARM_TOOLTIP_META  # noqa: E402
from web_observatory.ui_common_js import COMMON_JS  # noqa: E402
from web_observatory.ui_matrix import render_matrix_html  # noqa: E402
from web_observatory.ui_matrix_open_panel import MATRIX_OPEN_PANEL_JS  # noqa: E402
from web_observatory.ui_operator_controls import OPERATOR_CTRL_JS  # noqa: E402
from web_observatory.vault_store import VaultObservatoryStore  # noqa: E402

_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
_TIER_USD = {"Tier100": 100, "Tier200": 200, "Tier1000": 1000, "Tier2000": 2000}
_MANUAL_3 = ("M3Manual", "M5Manual", "M4Manual")
_AUTO_13 = tuple(a for a, *_ in V4_ARMS if a not in MANUAL_ARMS)
_ACTIVE_TG_8 = {"M3CycleV2", "M3TargetV3", "M5HeavyCycleV2", "M5HeavyTargetV3", "M4FortressV3", "M4TargetV3", "M4TargetV4", "M4Manual"}
_SILENCED_TG_8 = {"M3Ref", "M3Target01", "M3Manual", "M5HeavyRef", "M5HeavyTarget01", "M5Manual", "M4Ref", "M4Target01"}
_BASE_OPEN_KEYS = {"symbol", "side", "upnl_e8", "upnl_usd", "upnl_pct_cap", "age_secs"}
_MAN_OPEN_KEYS = {"close_cost_taker_e8", "reserve_covered", "reserve_shortfall_e8"}
_BASE_NS = 1_770_000_000_000_000_000


def _http_json(url: str, method: str = "GET", body: dict | None = None) -> tuple[int, dict]:
    raw = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=raw, method=method, headers={"Content-Type": "application/json"} if raw else {})
    try:
        with _OPENER.open(req, timeout=5.0) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read().decode("utf-8"))


def _seed_43i(vdir: Path, live_path: Path) -> None:
    snaps, live_ports, top_opens = [], [], []
    open_spec = {
        ("M3Manual", "Tier200"): [("SOLUSDT", "Long", -120_000_000, 120_000_000, True, 0, 95.0), ("ADAUSDT", "Short", -400_000_000, 400_000_000, False, 150_000_000, 420.0)],
        ("M5Manual", "Tier200"): [("LTCUSDT", "Long", 80_000_000, 0, True, 0, 60.0), ("AAVEUSDT", "Short", -100_000_000, 100_000_000, True, 0, 180.0)],
        ("M4Manual", "Tier200"): [("EDENUSDT", "Long", -310_000_000, 310_000_000, False, 60_000_000, 210.0)],
        ("M3CycleV2", "Tier200"): [("SOLUSDT", "Long", 55_000_000, None, None, None, 45.0)],
        ("M5HeavyTargetV3", "Tier200"): [("OPUSDT", "Short", -35_000_000, None, None, None, 130.0)],
        ("M4FortressV3", "Tier200"): [("PENDLEUSDT", "Long", 90_000_000, None, None, None, 75.0)],
    }
    for arm, sub, *_ in V4_ARMS:
        (vdir / sub).mkdir(parents=True, exist_ok=True)
        for fn in ("trades.jsonl", "events.jsonl", "regime_1m.jsonl", "open_snap_15m.jsonl"):
            (vdir / sub / fn).write_text("", encoding="utf-8")
        is_man = arm in MANUAL_ARMS
        for tier in V4_DEFAULT_TIERS:
            w0, mr = _TIER_USD[tier] * E8, (250_000_000 if (is_man and tier == "Tier200") else 0)
            entries = open_spec.get((arm, tier), [])
            up_sum, op_w = sum(x[2] for x in entries), w0 + 10_000_000 - mr
            n_l, n_s = sum(1 for x in entries if x[1] == "Long"), sum(1 for x in entries if x[1] == "Short")
            snaps.append({
                "arm": arm, "tier": tier, "wallet_e8": op_w, "unrealized_pnl_e8": up_sum,
                "equity_mtm_e8": op_w + up_sum + mr, "realized_net_e8": 10_000_000, "max_abs_drift_e8": 0,
                "active_slots": len(entries), "active_longs": n_l, "active_shorts": n_s,
                "manual_reserve_e8": mr, "manual_win_mod5": 3 if mr else 0,
            })
            port_opens = []
            for sym, side, upnl, cc, cov, sf, age in entries:
                top_row = {"arm": arm, "tier": tier, "symbol": sym, "side": side, "qty_e8": E8, "entry_px_e8": 100 * E8, "mark_px_e8": 99 * E8 if upnl < 0 else 101 * E8, "liq_px_e8": 80 * E8, "upnl_e8": upnl, "hold_secs": age, "entry_ts_ns": _BASE_NS}
                live_row = {"symbol": sym, "side": side, "upnl_e8": upnl, "upnl_usd": round(upnl / E8, 4), "upnl_pct_cap": round((upnl / float(w0)) * 100.0, 4), "age_secs": age}
                if is_man:
                    extra = {"close_cost_taker_e8": cc, "reserve_covered": cov, "reserve_shortfall_e8": sf}
                    top_row.update(extra)
                    live_row.update(extra)
                top_opens.append(top_row)
                port_opens.append(live_row)
            live_ports.append({
                "arm": arm, "tier": tier, "w0_e8": w0, "w_op_e8": w0, "op_wallet_e8": op_w, "vault_locked_e8": 0,
                "upnl_e8": up_sum, "manual_reserve_e8": mr, "manual_reserve_usd": mr / E8, "manual_win_mod5": 3 if mr else 0,
                "e_total_mtm_e8": op_w + up_sum + mr, "realized_net_e8": 10_000_000, "max_abs_drift_e8": 0,
                "active_slots": len(entries), "active_longs": n_l, "active_shorts": n_s, "open_positions": port_opens,
            })
        (vdir / sub / "summary.json").write_text(json.dumps({"arm": arm, "max_abs_drift_e8": 0, "tiers": [s for s in snaps if s["arm"] == arm]}), encoding="utf-8")
    (vdir / "latest_state.json").write_text(json.dumps({
        "run_id": "v43i_test", "pulse_seq": 3, "ts_ns": _BASE_NS + 180_000_000_000, "uptime_secs": 180,
        "unlimited_runtime": True, "global_drain_mode": False, "total_open_positions": len(top_opens),
        "events_processed": 700, "global_max_abs_drift_e8": 0, "snapshots": snaps, "open_positions": top_opens,
    }), encoding="utf-8")
    live_path.write_text(json.dumps({
        "schema_version": 1, "run_id": "v43i_test", "status": "RUNNING", "classification": "DIAGNOSTIC_ABLATION_ONLY",
        "m_cum_ref": M_CUM_V4, "t_crit_ref": T_CRIT_V4, "live_seq": 9, "pulse_seq": 3, "ts_ns": _BASE_NS + 180_000_000_000,
        "wall_ts_ms": int(time.time() * 1000), "uptime_secs": 180, "unlimited_runtime": True, "global_drain_mode": False,
        "total_open_positions": len(top_opens), "events_processed": 700, "global_max_abs_drift_e8": 0, "portfolios": live_ports,
    }), encoding="utf-8", newline="\n")


class TestV4Phase43I(unittest.TestCase):
    def _serve(self, vdir: Path, cmd_dir: Path | None = None, live_path: Path | None = None) -> str:
        store = VaultObservatoryStore(vault_dir=vdir)
        kcache = KlinesCache(vault_dir=vdir, store=store, offline=True)
        srv = ThreadingHTTPServer(("127.0.0.1", 0), make_observatory_handler(store, kcache, status_cache_ttl_s=0.0, manual_cmd_dir=cmd_dir, live_matrix_path=live_path))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (srv.shutdown(), srv.server_close()))
        return f"http://127.0.0.1:{srv.server_address[1]}"

    def test_manual_endpoints_3_manual_202_and_13_auto_400(self) -> None:
        self.assertEqual((len(V4_ARMS), len(_MANUAL_3), len(_AUTO_13)), (16, 3, 13))
        with tempfile.TemporaryDirectory(prefix="v43i_man_") as tmp:
            vdir, cdir, lpath = Path(tmp) / "vault", Path(tmp) / "cmds", Path(tmp) / "live.json"
            _seed_43i(vdir, lpath)
            u_off, base = self._serve(vdir), self._serve(vdir, cmd_dir=cdir, live_path=lpath)
            for arm in _MANUAL_3:
                self.assertEqual(_http_json(f"{u_off}/api/manual/close-cycle", "POST", {"arm": arm, "tier": "Tier200"})[0], 503)
                c1, r1 = _http_json(f"{base}/api/manual/close-position", "POST", {"arm": arm, "tier": "Tier200", "symbol": "SOLUSDT", "side": "Long"})
                c2, r2 = _http_json(f"{base}/api/manual/close-cycle", "POST", {"arm": arm, "tier": "Tier200"})
                c3, r3 = _http_json(f"{base}/api/manual/set-target", "POST", {"arm": arm, "tier": "Tier200", "target_bps": 125})
                self.assertEqual((c1, c2, c3), (202, 202, 202), msg=f"manual arm {arm} rejected")
                self.assertEqual((r1["arm"], r2["arm"], r3["arm"]), (arm, arm, arm))
                self.assertEqual((r1["action"], r2["action"], r3["action"]), ("ManualPositionClose", "ManualCycleFlush", "SetManualTarget"))
            self.assertEqual((len(list(cdir.glob("*.json"))), list(cdir.glob("*.tmp"))), (9, []))
            for auto_arm in _AUTO_13:
                for ep, body in (
                    ("/api/manual/close-position", {"arm": auto_arm, "tier": "Tier200", "symbol": "SOLUSDT", "side": "Long"}),
                    ("/api/manual/close-cycle", {"arm": auto_arm, "tier": "Tier200"}),
                    ("/api/manual/set-target", {"arm": auto_arm, "tier": "Tier200", "target_bps": 50}),
                ):
                    code, resp = _http_json(f"{base}{ep}", "POST", body)
                    self.assertEqual((code, resp.get("error")), (400, "arm_not_manual"), msg=f"{auto_arm} {ep}: {resp}")
            self.assertEqual(len(list(cdir.glob("*.json"))), 9)

    def test_api_matrix_64_open_positions_ram_and_fallback_and_tracemalloc(self) -> None:
        with tempfile.TemporaryDirectory(prefix="v43i_mx_") as tmp:
            vdir, lpath = Path(tmp) / "vault", Path(tmp) / "live_matrix.json"
            _seed_43i(vdir, lpath)
            base = self._serve(vdir, live_path=lpath)
            tracemalloc.start()
            try:
                c_ram, d_ram = _http_json(f"{base}/api/matrix")
                lpath.unlink()
                c_fb, d_fb = _http_json(f"{base}/api/matrix")
                _ = LiveMatrixReader(lpath, vault_dir=vdir).read_normalized()
                _ = render_matrix_html()
                _, peak = tracemalloc.get_traced_memory()
            finally:
                tracemalloc.stop()
            self.assertLess(peak, 25 * 1024 * 1024, msg=f"tracemalloc peak {peak} >= 25 MiB")
            self.assertEqual((c_ram, c_fb), (200, 200))
            for exp_src, payload in (("ram_1hz", d_ram), ("vault_fallback", d_fb)):
                self.assertEqual(payload["live_source"], exp_src)
                self.assertEqual(payload["matrix_dims"], {"arms": 16, "tiers": 4, "portfolios": 64})
                self.assertEqual((len(payload["portfolios"]), payload["m_cum"]), (64, 344))
                self.assertAlmostEqual(float(payload["t_crit"]), 4.1806, places=4)
                by_k = {(p["arm"], p["tier"]): p for p in payload["portfolios"]}
                for arm in _MANUAL_3:
                    ops = by_k[(arm, "Tier200")]["open_positions"]
                    self.assertGreater(len(ops), 0, msg=f"{exp_src} missing opens for {arm}")
                    for o in ops:
                        self.assertEqual(set(o.keys()), _BASE_OPEN_KEYS | _MAN_OPEN_KEYS, msg=f"{exp_src} {arm}: {o}")
                m3_ops = {o["symbol"]: o for o in by_k[("M3Manual", "Tier200")]["open_positions"]}
                self.assertEqual((m3_ops["SOLUSDT"]["reserve_covered"], m3_ops["SOLUSDT"]["reserve_shortfall_e8"]), (True, 0))
                self.assertEqual((m3_ops["ADAUSDT"]["reserve_covered"], m3_ops["ADAUSDT"]["reserve_shortfall_e8"]), (False, 150_000_000))
                for arm in _AUTO_13:
                    for o in by_k[(arm, "Tier200")]["open_positions"]:
                        self.assertEqual(set(o.keys()), _BASE_OPEN_KEYS, msg=f"{exp_src} {arm} leaked F1/5: {o}")
                for a in ("M3CycleV2", "M5HeavyTargetV3", "M4FortressV3"):
                    self.assertEqual(len(by_k[(a, "Tier200")]["open_positions"]), 1)

    def test_matrix_html_hover_zoom_6col_open_panel_and_node_runtime(self) -> None:
        html = render_matrix_html()
        self.assertNotRegex(html, r"https?://")
        self.assertNotRegex(html, r"max-width:\s*\d+px")
        for tok in (
            "scale(1.38)", "transform-origin", "#0b1220", "#38bdf8", "#fbbf24", ".mx-cell-sel",
            ":focus-within", "Posiciones Abiertas", 'id="mxOpenPanel"', 'id="tblMxOpen"',
            'data-sortable="1"', "selectMatrixPortfolio", "b-cov", "CUBIERTO F1/5", "Cerrar", "Auto",
        ):
            self.assertIn(tok, html, msg=f"missing /matrix token {tok!r}")
        m_tbl = re.search(r'<table id="tblMxOpen"[^>]*>\s*<thead><tr>(.*?)</tr></thead>', html, re.S)
        self.assertIsNotNone(m_tbl)
        cols = [re.sub(r"<[^>]+>", "", c).strip() for c in re.findall(r"<th\b[^>]*>(.*?)</th>", m_tbl.group(1), re.S)]
        self.assertEqual(cols, ["Par", "Lado", "uPnL ($)", "%Cap", "Edad", "Accion"])
        node = shutil.which("node")
        if node:
            js = r"""
const _els = {}, _ss = {}, _posts = [];
function mkEl(id){return{id,textContent:"",innerHTML:"",className:"",hidden:false,dataset:{},attrs:{},setAttribute(k,v){this.attrs[k]=String(v);},getAttribute(k){return this.attrs[k]??null;},addEventListener(){},classList:{_s:new Set(),toggle(c,on){on?this._s.add(c):this._s.delete(c);},contains(c){return this._s.has(c);}}};}
for(const id of["mxOpenCnt","mxOpenTitle","mxOpenF15","mxOpenLink","mxOpenBody","manualStatusMsg"])_els[id]=mkEl(id);
global.sessionStorage={getItem:(k)=>_ss[k]??null,setItem:(k,v)=>{_ss[k]=String(v);}};
global.fetch=async(url,opt)=>{_posts.push({url,body:JSON.parse(opt.body)});return{ok:true,status:202,json:async()=>({ok:true,cmd_id:"1"})};};
global.window=global;global.window.confirm=()=>true;
global.document={body:{dataset:{}},getElementById:(id)=>_els[id]||null,querySelectorAll:()=>[],addEventListener:()=>{}};
""" + COMMON_JS + "\n" + OPERATOR_CTRL_JS + "\n" + MATRIX_OPEN_PANEL_JS + r"""
const MX={cells:{},status:{portfolios:[
  {arm:"M3Manual",tier:"Tier200",w_op_usd:200,manual_reserve_usd:2.5,manual_win_mod5:3,is_manual:true,open_positions:[
    {symbol:"SOLUSDT",side:"Long",upnl_usd:-1.2,upnl_pct_cap:-0.6,age_secs:95,close_cost_taker_e8:120000000,reserve_covered:true,reserve_shortfall_e8:0},
    {symbol:"ADAUSDT",side:"Short",upnl_usd:-4.0,upnl_pct_cap:-2.0,age_secs:420,close_cost_taker_e8:400000000,reserve_covered:false,reserve_shortfall_e8:150000000}]},
  {arm:"M5Manual",tier:"Tier200",w_op_usd:200,manual_reserve_usd:2.5,manual_win_mod5:4,is_manual:true,open_positions:[
    {symbol:"LTCUSDT",side:"Long",upnl_usd:0.8,upnl_pct_cap:0.4,age_secs:60,close_cost_taker_e8:0,reserve_covered:true,reserve_shortfall_e8:0}]},
  {arm:"M4Manual",tier:"Tier200",w_op_usd:200,manual_reserve_usd:2.5,manual_win_mod5:2,is_manual:true,open_positions:[
    {symbol:"EDENUSDT",side:"Long",upnl_usd:-1.0,upnl_pct_cap:-0.5,age_secs:120,close_cost_taker_e8:100000000,reserve_covered:true,reserve_shortfall_e8:0}]},
  {arm:"M3CycleV2",tier:"Tier200",w_op_usd:200,manual_reserve_usd:0,is_manual:false,open_positions:[
    {symbol:"SOLUSDT",side:"Long",upnl_usd:0.55,upnl_pct_cap:0.28,age_secs:45}]}
]}};
for(const a of["M3Manual","M5Manual","M4Manual","M3CycleV2"]){const td=mkEl(a);td.dataset={arm:a,tier:"Tier200"};MX.cells[`${a}|Tier200`]={td};}
selectMatrixPortfolio("M3Manual","Tier200");
if(!MX.cells["M3Manual|Tier200"].td.classList.contains("mx-cell-sel")||_els.mxOpenF15.hidden)throw new Error("M3Manual select fail");
if(!_els.mxOpenBody.innerHTML.includes('<span class="badge b-cov">CUBIERTO F1/5</span>')||!_els.mxOpenBody.innerHTML.includes("manualClosePos('M3Manual','Tier200','SOLUSDT','Long'"))throw new Error("M3Manual cov fail");
if(!_els.mxOpenBody.innerHTML.includes('disabled title="Falta $1.5000 en F1/5">Cerrar (Falta $1.5000)</button>'))throw new Error("M3Manual lock fail");
selectMatrixPortfolio("M5Manual","Tier200");
if(!_els.mxOpenBody.innerHTML.includes("manualClosePos('M5Manual','Tier200','LTCUSDT','Long'")||_els.mxOpenF15.hidden)throw new Error("M5Manual open fail");
selectMatrixPortfolio("M4Manual","Tier200");
if(!_els.mxOpenBody.innerHTML.includes("manualClosePos('M4Manual','Tier200','EDENUSDT','Long'"))throw new Error("M4Manual open fail");
selectMatrixPortfolio("M3CycleV2","Tier200");
if(!_els.mxOpenBody.innerHTML.includes('<span class="badge b-univ">Auto</span>')||_els.mxOpenBody.innerHTML.includes("Cerrar")||!_els.mxOpenF15.hidden)throw new Error("auto open fail");
for(const a of["M3Manual","M5Manual","M4Manual"]){const sh=renderManualStepperHtml(a,"Tier200",10);if(!sh.includes(`data-stp-arm="${a}"`)||!sh.includes("+0.10%"))throw new Error("stp "+a);}
(async()=>{await _sendManualTarget("M3Manual","Tier200",15);await _sendManualTarget("M5Manual","Tier200",25);await _sendManualTarget("M4Manual","Tier200",35);if(_posts.length!==3||_posts.map(p=>p.body.arm).join(",")!=="M3Manual,M5Manual,M4Manual")throw new Error("stp posts");})();
"""
            with tempfile.TemporaryDirectory(prefix="v43i_js_") as tmp:
                jp = Path(tmp) / "check43i.js"
                jp.write_text(js, encoding="utf-8")
                res = subprocess.run([node, str(jp)], capture_output=True, text=True, check=False)
                self.assertEqual(res.returncode, 0, msg=res.stderr + res.stdout)

    def test_tooltips_16_telegram_silencing_deploy_and_ast_400l_cap(self) -> None:
        self.assertEqual((len(V4_ARMS), len(ARM_TOOLTIP_META), M_CUM_V4, len(CAUSAL_DIFF_SPECS)), (16, 16, 344, 29))
        self.assertEqual(list(ARM_TOOLTIP_META.keys()), [a for a, *_ in V4_ARMS])
        for arm in ("M3Manual", "M5Manual"):
            m = ARM_TOOLTIP_META[arm]
            self.assertEqual(m["defenses"], {"volcap": True, "hyper": True, "a24": False, "exp05": False, "poda": False})
            self.assertIn("Opcion A", str(m["desc"]))
            self.assertIn("Silenciado", str(m["alerts"]))
        self.assertEqual(ARM_TOOLTIP_META["M4Manual"]["defenses"], {"volcap": True, "hyper": True, "a24": True, "exp05": True, "poda": False})
        self.assertIn("Activo", str(ARM_TOOLTIP_META["M4Manual"]["alerts"]))

        tg_all, tg_def = {a for a, *_ in tg.V4_ARMS}, tg.parse_arm_set(tg.DEFAULT_INCLUDE_TP_ARMS)
        self.assertEqual((len(tg_all), tg.M_CUM_V4, tg.MANUAL_ARMS, tg.SILENCED_MANUAL_ARMS), (16, 344, frozenset(_MANUAL_3), frozenset({"M3Manual", "M5Manual"})))
        self.assertEqual((tg_def, tg_all - tg_def), (_ACTIVE_TG_8, _SILENCED_TG_8))
        with tempfile.TemporaryDirectory(prefix="v43i_tg_") as tmp:
            vdir = Path(tmp) / "vault"
            for _, sub, *_ in tg.V4_ARMS:
                (vdir / sub).mkdir(parents=True, exist_ok=True)
            for arm, sub, sym in (("M3Manual", "M3_Manual", "SOLUSDT"), ("M5Manual", "M5_Manual", "LTCUSDT"), ("M4Manual", "M4_Manual", "AAVEUSDT")):
                (vdir / sub / "trades.jsonl").write_text(json.dumps({
                    "trade_id": 5, "arm": arm, "tier": "Tier200", "symbol": sym, "side": "Long", "entry_px_e8": 100 * E8,
                    "exit_px_e8": 101 * E8, "close_ts_ns": _BASE_NS + 10, "net_e8": 10_000_000, "net_bps": 10.0,
                    "exit_reason": "ManualPositionClose", "wallet_after_e8": 20_010_000_000,
                }) + "\n", encoding="utf-8")
            sent: list[str] = []
            self.assertEqual(tg.poll_once(vdir, tg.NotifierState(), tg.TelegramSender(dry_run=True, sink=sent.append)), 1)
            self.assertIn("M4Manual", sent[0])
            self.assertNotIn("M3Manual", sent[0])
            self.assertNotIn("M5Manual", sent[0])

        tg_svc = (_REPO / "deploy" / "v4" / "vortex-alfa4-tg.service").read_text(encoding="utf-8")
        toks = shlex.split(next(ln for ln in tg_svc.splitlines() if ln.startswith("ExecStart="))[len("ExecStart="):])
        s_idx = next(i for i, t in enumerate(toks) if t.endswith("vortex_alfa4_telegram.py"))
        self.assertEqual(tg.parse_arm_set(tg.parse_args(toks[s_idx + 1:]).include_tp_arm), _ACTIVE_TG_8)
        svc_168 = (_REPO / "deploy" / "v4" / "vortex-alfa4-168h.service").read_text(encoding="utf-8")
        for req in ("MemoryHigh=832M", "MemoryMax=1024M", "Environment=VORTEX_MAX_SECS=0", "Restart=no", "KillMode=mixed", "KillSignal=SIGINT"):
            self.assertIn(req, svc_168)

        for p in sorted((_REPO / "scripts" / "web_observatory").glob("*.py")) + [_REPO / "scripts" / "vortex_paper_ablation_web.py"]:
            raw = p.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf") or b"\r\n" in raw, msg=f"BOM/CRLF in {p.name}")
            txt = raw.decode("utf-8")
            cap = 320 if p.name == "test_v4_phase43i.py" else 400
            self.assertLessEqual(len(txt.splitlines()), cap, msg=f"{p.name} exceeds {cap} lines")
            for node in ast.walk(ast.parse(txt, filename=p.name)):
                if isinstance(node, ast.ExceptHandler):
                    self.assertIsNotNone(node.type, msg=f"bare except in {p.name}:{node.lineno}")
                    self.assertFalse(len(node.body) == 1 and isinstance(node.body[0], ast.Pass), msg=f"silent pass in {p.name}:{node.lineno}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
