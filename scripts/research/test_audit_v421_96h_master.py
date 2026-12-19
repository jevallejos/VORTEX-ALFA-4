"""Black-box QA & red-team tests for VORTEX-ALFA-4.2.1 96.0h K=0 master audit."""

from __future__ import annotations

import ast
import json
import math
from pathlib import Path
import re
import sys
import tempfile
import unittest

_REPO = Path(__file__).resolve().parents[2]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from scripts.research.lab_v421_96h import ARMS_ORDER, E8, TIERS_ORDER, TIER_W0_E8, count_non_finite
from scripts.research.lab_v421_96h.loader_96h import load_vault
from scripts.research.lab_v421_96h.mod_b_short_wave_liqs import cluster_neff_events, detect_aftershocks_6h, track_open_wave_resolution
from scripts.research.lab_v421_96h.mod_c_cycles_m3_realism import compute_mae_ladder_manski, compute_newey_west_tstat
from scripts.research.lab_v421_96h.mod_d_report_96h import assemble_master_payload, render_markdown_report, write_outputs

_PKG = _REPO / "scripts" / "research" / "lab_v421_96h"
_PY_LIMITS: dict[Path, int] = {
    _PKG / "__init__.py": 40, _PKG / "loader_96h.py": 340,
    _PKG / "mod_a_health_scoreboard.py": 340, _PKG / "mod_b_short_wave_liqs.py": 340,
    _PKG / "mod_c_cycles_m3_realism.py": 340, _PKG / "mod_d_report_96h.py": 340,
    _REPO / "scripts" / "research" / "audit_v421_96h_master.py": 280,
    Path(__file__).resolve(): 340,
}
_REPORT_MD = _REPO / "DOCS" / "AUDIT_V421_96H_MASTER_REPORT.md"
_MASTER_JSON = _REPO / "data_local" / "audit_v421_96h" / "audit_v421_96h_master.json"
_BASE_NS, _H_NS, _M_NS = 1_765_761_300_000_000_000, 3_600_000_000_000, 60_000_000_000


def _forbidden_specs() -> tuple[tuple[str, ...], tuple[re.Pattern[str], ...]]:
    tokens = (
        "lab_v43_" + "antiliq", "CPE_" + "L1_COLLAPSE", "CPE_" + "COMBO_L1_FLOW",
        "LAB_V43_" + "ANTILIQ_" + "V2_72H_" + "PREREG_REPORT", "sniper-" + "tokio-4",
    )
    pats = (
        re.compile(r"\b" + "reg" + r"la\s*1[ABC]\b", re.IGNORECASE),
        re.compile(r"\b" + "ru" + r"le\s*1[ABC]\b", re.IGNORECASE),
    )
    return tokens, pats


def _mk_tr(
    tid: int, arm: str, sym: str, side: str, ep_ns: int, cp_ns: int, reason: str,
    net_e8: int = -10 * E8, tier: str = "Tier1000", be_decay: bool = False, s500: float | None = None,
) -> dict:
    return {
        "arm": arm, "tier": tier, "symbol": sym, "side": side, "entry_ts": ep_ns, "close_ts": cp_ns,
        "entry_px_e8": 100 * E8, "close_pulse": 100, "hold_secs": (cp_ns - ep_ns) / 1e9,
        "close_reason": reason, "prune_rule": "BreakevenDecay" if be_decay else "None",
        "breakeven_decay": be_decay, "net_e8": net_e8, "fees_e8": 100_000, "funding_e8": 10_000,
        "trade_id": tid, "pos_key": f"{arm}|{tier}|{tid}", "sec_to_mae_500_bp": s500,
    }


def _mk_op(
    arm: str, sym: str, side: str, ep_ns: int, dliq: float,
    upnl_e8: int = -E8, tier: str = "Tier1000", mae_bps: float = 100.0,
) -> dict:
    return {
        "pos_key": f"{arm}|{tier}|{sym}|{side}|{ep_ns}", "arm": arm, "tier": tier, "symbol": sym,
        "side": side, "entry_ts": ep_ns, "entry_pulse": 10, "entry_px_e8": 100 * E8,
        "notional_e8": 500 * E8, "upnl_e8": upnl_e8, "dliq_pct": dliq, "mae_bps": mae_bps,
    }


def _empty_snap(end_ts_ns: int) -> dict:
    return {
        "meta": {"end_ts": end_ts_ns}, "trades": [],
        "portfolios": {(a, t): {"open_positions": []} for a in ARMS_ORDER for t in TIERS_ORDER},
    }


class TestFirewallAndHygiene(unittest.TestCase):
    """AST stdlib-only, K=0 zero-peeking, line-budget, and LF/UTF-8 hygiene checks."""

    def _assert_clean_text(self, label: str, txt: str, tokens: tuple[str, ...], pats: tuple[re.Pattern[str], ...]) -> None:
        low = txt.lower()
        for tok in tokens:
            self.assertNotIn(tok.lower(), low, f"{label}: forbidden token")
        for pat in pats:
            self.assertIsNone(pat.search(txt), f"{label}: forbidden regex")

    def test_ast_stdlib_imports_and_zero_peeking(self) -> None:
        allowed = set(sys.stdlib_module_names) | {"__future__", "scripts"}
        tokens, pats = _forbidden_specs()
        for path in _PY_LIMITS:
            src = path.read_bytes().decode("utf-8")
            self._assert_clean_text(str(path), src, tokens, pats)
            for node in ast.walk(ast.parse(src, filename=str(path))):
                if isinstance(node, ast.Import):
                    for al in node.names:
                        self.assertIn(al.name.split(".")[0], allowed, f"{path}: {al.name}")
                        if al.name.startswith("scripts"):
                            self.assertTrue(al.name.startswith("scripts.research.lab_v421_96h"), f"{path}: {al.name}")
                elif isinstance(node, ast.ImportFrom) and node.module:
                    self.assertIn(node.module.split(".")[0], allowed, f"{path}: {node.module}")
                    if node.module.startswith("scripts"):
                        self.assertTrue(node.module.startswith("scripts.research.lab_v421_96h"), f"{path}: {node.module}")
                vals: list[str] = []
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    vals.append(node.value)
                elif isinstance(node, ast.Name):
                    vals.append(node.id)
                elif isinstance(node, ast.Attribute):
                    vals.append(node.attr)
                elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    vals.append(node.name)
                elif isinstance(node, ast.arg):
                    vals.append(node.arg)
                elif isinstance(node, ast.alias):
                    vals.extend(x for x in (node.name, node.asname) if x)
                for val in vals:
                    self._assert_clean_text(f"{path}:AST", val, tokens, pats)
        self._assert_clean_text("ReportMD", _REPORT_MD.read_bytes().decode("utf-8"), tokens, pats)

    def test_hygiene_line_budgets_and_no_pycache(self) -> None:
        for path in (*_PY_LIMITS, _REPORT_MD):
            raw = path.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"BOM in {path}")
            self.assertNotIn(b"\r", raw, f"CR in {path}")
            txt = raw.decode("utf-8")
            if path in _PY_LIMITS:
                self.assertLessEqual(len(txt.splitlines()), _PY_LIMITS[path], f"Lines in {path}")
        self.assertEqual(list((_REPO / "scripts" / "research").rglob("__pycache__")), [])


class TestBlackBoxAndRedTeam(unittest.TestCase):
    """Synthetic functional and red-team edge-case checks."""

    def test_open_wave_resolution_all_7_fates(self) -> None:
        s89, s96 = _empty_snap(_BASE_NS + 10 * _H_NS), _empty_snap(_BASE_NS + 17 * _H_NS)
        cases = [
            ("M1_FortressV3", "EDENUSDT", 1, 5.0, "TakeProfitSv", False),
            ("M1_CycleV1", "AAVEUSDT", 2, 6.0, "TakeProfitSv", True),
            ("M4_FortressV3", "RIVERUSDT", 3, 4.0, "IsolatedLiquidation", False),
            ("M1_Ref", "ALGOUSDT", 4, 7.0, "PruneEmergency", False),
            ("M1_CycleV2", "ENAUSDT", 5, 8.0, "CycleFlushV2", False),
            ("M4_CycleV1", "STRKUSDT", 6, 9.0, "ManualClose", False),
        ]
        for tid, (arm, sym, hr, dliq, reason, be_dec) in enumerate(cases, 1):
            ep_ns = _BASE_NS + hr * _H_NS
            s89["portfolios"][(arm, "Tier1000")]["open_positions"].append(_mk_op(arm, sym, "Short", ep_ns, dliq))
            s96["trades"].append(_mk_tr(tid, arm, sym, "Short", ep_ns, _BASE_NS + (10 + tid) * _H_NS, reason, be_decay=be_dec))
        s89["portfolios"][("M3_Ref", "Tier1000")]["open_positions"].append(_mk_op("M3_Ref", "LINKUSDT", "Short", _BASE_NS + 7 * _H_NS, 3.5))
        s96["portfolios"][("M3_Ref", "Tier1000")]["open_positions"].append(_mk_op("M3_Ref", "LINKUSDT", "Short", _BASE_NS + 7 * _H_NS, 2.0, upnl_e8=-2 * E8))
        s89["portfolios"][("M3_CycleV1", "Tier1000")]["open_positions"].append(_mk_op("M3_CycleV1", "DOTUSDT", "Short", _BASE_NS + 8 * _H_NS, 12.0))
        res = track_open_wave_resolution(s96, s89)
        self.assertEqual((res["total_89h"], res["sum_fates"], res["unmatched_count"], res["drift_e8"]), (7, 7, 0, 0))
        self.assertTrue(res["conservation_pass"])
        for fate in ("TakeProfitSv_Normal", "TakeProfitSv_BreakevenDecay", "IsolatedLiquidation",
                     "PruneEmergency", "CycleFlush", "OtherClosed", "StillOpen"):
            self.assertEqual(res["fates_summary"][fate]["count"], 1)
        mv = res["m3_linkusdt_verdict"]
        self.assertEqual((mv["count_89h"], mv["still_open_count"], mv["closed_count"]), (1, 1, 0))
        self.assertEqual((mv["min_dliq_89h_pct"], mv["min_dliq_96h_pct"]), (3.5, 2.0))
        self.assertTrue(mv["m3_maintained_zero_liqs"])

    def test_neff_clustering_and_aftershocks_6h(self) -> None:
        cutoff = _BASE_NS + 15 * _H_NS
        trades = [
            _mk_tr(1, "M1_FortressV3", "EDENUSDT", "Short", _BASE_NS + 1 * _H_NS, _BASE_NS + 2 * _H_NS, "IsolatedLiquidation", -10 * E8),
            _mk_tr(2, "M1_CycleV1", "EDENUSDT", "Short", _BASE_NS + 2 * _H_NS + 10 * _M_NS, _BASE_NS + 2 * _H_NS + 25 * _M_NS, "IsolatedLiquidation", -20 * E8),
            _mk_tr(3, "M4_FortressV3", "RIVERUSDT", "Short", _BASE_NS + 1 * _H_NS, _BASE_NS + 3 * _H_NS, "IsolatedLiquidation", -15 * E8),
            _mk_tr(4, "M4_CycleV1", "RIVERUSDT", "Short", _BASE_NS + 2 * _H_NS, _BASE_NS + 5 * _H_NS, "IsolatedLiquidation", -25 * E8),
            _mk_tr(5, "M1_CycleV2", "EDENUSDT", "Long", _BASE_NS + 1 * _H_NS, _BASE_NS + 2 * _H_NS, "IsolatedLiquidation", -12 * E8),
            _mk_tr(6, "M4_FortressV3", "EDENUSDT", "Short", _BASE_NS + 16 * _H_NS, _BASE_NS + 17 * _H_NS, "IsolatedLiquidation", -8 * E8),
            _mk_tr(7, "M1_Ref", "EDENUSDT", "Short", _BASE_NS + 1 * _H_NS, _BASE_NS + 2 * _H_NS, "TakeProfitSv", 5 * E8),
        ]
        neff = cluster_neff_events(trades, cutoff_ts_ns=cutoff)
        self.assertEqual((neff["total_liq_trades"], neff["total_neff"], neff["new_neff_after_89h_count"]), (6, 4, 1))
        cons = neff["conservation"]
        self.assertEqual((cons["all11_cohort_net_e8"], cons["all11_events_net_e8"]), (-90 * E8, -90 * E8))
        self.assertEqual((cons["f3_cohort_net_e8"], cons["f3_events_net_e8"]), (-33 * E8, -33 * E8))
        self.assertTrue(cons["exact_e8_conservation_pass"])

        ev_base = {"symbol": "EDENUSDT", "side": "Short", "first_close_utc": "2026-12-15 02:00:00 UTC",
                   "all11_trades": 1, "f3_trades": 1, "is_new_post_89h": False, "has_post_89h_trades": False}
        events = [
            {**ev_base, "event_id": 1, "first_entry_ts": _BASE_NS, "first_close_ts": _BASE_NS + 2 * _H_NS, "last_close_ts": _BASE_NS + 2 * _H_NS, "all11_loss_e8": 30 * E8, "f3_loss_e8": 10 * E8},
            {**ev_base, "event_id": 2, "first_entry_ts": _BASE_NS + 8 * _H_NS, "first_close_ts": _BASE_NS + 9 * _H_NS, "last_close_ts": _BASE_NS + 9 * _H_NS, "all11_loss_e8": 20 * E8, "f3_loss_e8": 10 * E8},
            {**ev_base, "event_id": 3, "first_entry_ts": _BASE_NS + 15 * _H_NS + 6 * _M_NS, "first_close_ts": _BASE_NS + 16 * _H_NS, "last_close_ts": _BASE_NS + 16 * _H_NS, "all11_loss_e8": 10 * E8, "f3_loss_e8": 5 * E8},
        ]
        aft = detect_aftershocks_6h(events, cutoff_ts_ns=cutoff)
        self.assertEqual((aft["aftershock_count"], aft["aftershocks"][0]["event_id"]), (1, 2))
        self.assertAlmostEqual(aft["aftershocks"][0]["entry_gap_hours"], 6.0, places=12)
        self.assertAlmostEqual(aft["all11_aftershock_loss_pct"], 100.0 * 20 / 60, places=12)
        self.assertAlmostEqual(aft["f3_aftershock_loss_pct"], 100.0 * 10 / 25, places=12)

    def test_load_vault_rejects_future_blackbox_samples(self) -> None:
        t0, trig_ns = _BASE_NS, _BASE_NS + _M_NS
        trig_s = trig_ns // 1_000_000_000
        with tempfile.TemporaryDirectory() as tmp:
            vdir = Path(tmp) / "vault_v4_168h"
            vdir.mkdir()
            snaps = [{"arm": a, "tier": t, "realized_net_e8": 0, "unrealized_pnl_e8": 0, "equity_mtm_e8": TIER_W0_E8[t],
                      "wallet_e8": TIER_W0_E8[t], "fees_e8": 0, "funding_e8": 0, "trades_closed": 0, "liquidations_count": 0,
                      "max_abs_drift_e8": 0, "cycle_flush": {"liq_debt_e8": 0, "debt_paid_e8": 0, "cycles_completed": 0,
                      "red_close_cost_e8": 0, "cycle_op_gain_e8": 0}} for a in ARMS_ORDER for t in TIERS_ORDER]
            (vdir / "latest_state.json").write_text(json.dumps(
                {"run_id": "synth_bb", "global_max_abs_drift_e8": 0, "snapshots": snaps, "open_positions": []}), encoding="utf-8")
            (vdir / "market_1m.jsonl").write_text(json.dumps({"pulse_seq": 1, "ts_ns": t0, "symbols": [{
                "symbol": "EDENUSDT", "mid_e8": 100 * E8, "close_mark_e8": 100 * E8, "close_index_e8": 100 * E8,
                "max_abs_basis_1m_bps": 1.0, "funding_rate_e8": 0, "max_hawkes_rho_1m": 0.1, "min_l1_depth_e8": 100 * E8,
                "min_bid_l1_e8": 100 * E8, "min_ask_l1_e8": 100 * E8, "high_mid_e8": 101 * E8, "low_mid_e8": 99 * E8,
            }]}) + "\n", encoding="utf-8")
            for arm in ARMS_ORDER:
                adir = vdir / arm
                adir.mkdir()
                (adir / "trades.jsonl").write_text("", encoding="utf-8")
                (adir / "open_snap_15m.jsonl").write_text("", encoding="utf-8")
                (adir / "regime_1m.jsonl").write_text(json.dumps({"arm": arm, "pulse_seq": 1, "ts_ns": t0, "tiers": [
                    {"tier": t, "equity_mtm_e8": TIER_W0_E8[t], "wallet_e8": TIER_W0_E8[t], "vault_locked_e8": 0, "upnl_e8": 0, "max_abs_drift_e8": 0}
                    for t in TIERS_ORDER]}) + "\n", encoding="utf-8")
                ev = "" if arm != "M1_FortressV3" else json.dumps({
                    "event_type": "flight_blackbox_60s", "arm": arm, "tier": "Tier1000", "symbol": "EDENUSDT", "side": "Short",
                    "trigger": "near_liq_10pct", "ts_ns": trig_ns, "entry_px_e8": 100 * E8, "mark_px_e8": 105 * E8, "dist_liq_pct": 5.0,
                    "mae_bps": 500.0, "samples": [{"sec_epoch": trig_s - 5}, {"sec_epoch": trig_s}, {"sec_epoch": trig_s + 10}],
                }) + "\n"
                (adir / "events.jsonl").write_text(ev, encoding="utf-8")
            snap = load_vault(vdir, lightweight=True)
        self.assertEqual((snap["integrity"]["portfolios_ok"], snap["integrity"]["future_samples_dropped_total"]), (44, 1))
        self.assertFalse(snap["integrity"]["all_checks_pass"])
        loaded = snap["events"]["flight_blackbox"]["near_liq_10pct"][0]["samples"]
        self.assertEqual(len(loaded), 2)
        self.assertTrue(all(s["sec_epoch"] <= trig_s for s in loaded))

    def test_newey_west_analytical_and_zero_variance(self) -> None:
        xs = [1.0, -2.0, 3.0, 0.5, 4.0, -1.0, 2.5, 1.5]
        n, mean = len(xs), sum(xs) / len(xs)
        lag = max(1, int(4 * (n / 100.0) ** (2.0 / 9.0)))
        c = [x - mean for x in xs]
        lrv = sum(v * v for v in c) / n + sum(
            2.0 * (1.0 - k / (lag + 1.0)) * sum(c[t] * c[t - k] for t in range(k, n)) / n for k in range(1, min(lag + 1, n))
        )
        se, t_exp = math.sqrt(lrv / n), mean / math.sqrt(lrv / n)
        got = compute_newey_west_tstat(xs)
        self.assertEqual((got["n"], got["lag"]), (n, lag))
        self.assertAlmostEqual(got["mean"], mean, places=12)
        self.assertAlmostEqual(got["se_nw"], se, places=12)
        self.assertAlmostEqual(got["t_nw"], t_exp, places=12)
        self.assertAlmostEqual(got["t_stat"], t_exp, places=12)
        for bad in ([], [5.0], [0.0] * 30, [2.5] * 30):
            r = compute_newey_west_tstat(bad)
            self.assertEqual((r["se_nw"], r["t_nw"], r["t_stat"]), (0.0, 0.0, 0.0))
            self.assertTrue(all(math.isfinite(v) for v in r.values() if isinstance(v, float)))

    def test_manski_bounds_and_markdown_guard_determinism(self) -> None:
        trades = [
            _mk_tr(1, "M1_FortressV3", "EDENUSDT", "Short", _BASE_NS, _BASE_NS + _H_NS, "IsolatedLiquidation", s500=100.0),
            _mk_tr(2, "M4_FortressV3", "EDENUSDT", "Short", _BASE_NS, _BASE_NS + _H_NS, "IsolatedLiquidation", s500=120.0),
            _mk_tr(3, "M1_FortressV3", "AAVEUSDT", "Short", _BASE_NS, _BASE_NS + _H_NS, "TakeProfitSv", s500=200.0),
            _mk_tr(4, "M1_FortressV3", "AAVEUSDT", "Short", _BASE_NS, _BASE_NS + _H_NS, "TakeProfitSv", s500=None),
            _mk_tr(5, "M3_Ref", "LINKUSDT", "Short", _BASE_NS, _BASE_NS + _H_NS, "IsolatedLiquidation", s500=100.0),
        ]
        ports = {("M1_FortressV3", "Tier1000"): {"open_positions": [
            _mk_op("M1_FortressV3", "LINKUSDT", "Short", _BASE_NS, 4.0, mae_bps=600.0),
            _mk_op("M1_FortressV3", "DOTUSDT", "Short", _BASE_NS, 5.0, mae_bps=500.0),
            _mk_op("M1_FortressV3", "ENAUSDT", "Short", _BASE_NS, 8.0, mae_bps=499.9),
        ]}}
        m = compute_mae_ladder_manski(trades, ports, "F3", 500)
        self.assertEqual((m["crossings"], m["closed_cross"], m["open_cross"], m["liq"], m["tp"]), (5, 3, 2, 2, 1))
        self.assertAlmostEqual(m["manski_lo"], 2.0 / 5.0, places=12)
        self.assertAlmostEqual(m["manski_hi"], 4.0 / 5.0, places=12)
        self.assertTrue(0.0 <= m["manski_lo"] <= m["manski_hi"] <= 1.0)

        with self.assertRaises(ValueError):
            render_markdown_report(assemble_master_payload({"meta": {"run_id": "X" * 26_000}}, {}, {}, {}))
        small = assemble_master_payload({"meta": {"run_id": "det_qa"}}, {}, {}, {})
        md = render_markdown_report(small)
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            r1 = write_outputs(small, md, td / "a.json", td / "a.md")
            r2 = write_outputs(small, md, td / "b.json", td / "b.md")
            self.assertEqual((r1["json_sha256"], r1["md_sha256"]), (r2["json_sha256"], r2["md_sha256"]))
            self.assertNotIn(b"\r", (td / "a.md").read_bytes())
            with self.assertRaises(ValueError):
                write_outputs(small, "Y" * 25_601, td / "x.json", td / "x.md")


class TestGeneratedMasterAuditOutputs(unittest.TestCase):
    """Exact conservation and invariant checks on generated 96.0h JSON & Markdown."""

    def test_master_json_and_report_conservation(self) -> None:
        data = json.loads(_MASTER_JSON.read_bytes().decode("utf-8"))
        md_raw = _REPORT_MD.read_bytes()
        self.assertLessEqual(len(md_raw), 25_600)
        self.assertIn("[BOUNDED_OHLC_1M_PROXY]", md_raw.decode("utf-8"))
        self.assertEqual(data["schema_version"], "v421_96h_master_k0_v1")
        itg, zp = data["integrity"], data["zero_peeking_firewall"]
        self.assertTrue(itg["all_checks_pass"])
        self.assertEqual((itg["max_abs_drift_e8"], itg["portfolios_ok"], itg["pulse_gaps"]), (0, 44, 0))
        self.assertEqual((itg["corrupt_jsonl_lines"], itg["mid_e8_cov_pct"], itg["echo_zero"]), (0, 100.0, 0))
        self.assertEqual((itg["future_samples_dropped_total"], data["non_finite_float_count"], count_non_finite(data)), (0, 0, 0))
        self.assertEqual((zp["k_budget_spent"], zp["thresholds_proposed"], zp["m_cum_research_untouched"]), (0, [], 391))
        self.assertTrue(zp["prereg_zero_peeking_pass"])

        mod_a, mod_b, mod_c = data["mod_a_health_scoreboard"], data["mod_b_short_wave_liqs"], data["mod_c_cycles_m3_realism"]
        sb = mod_a["arm_scoreboard_11"]
        self.assertEqual(set(sb["by_arm"]), set(ARMS_ORDER))
        for row in [*sb["by_arm"].values(), sb["all_11_total"]]:
            self.assertEqual(row["equity_mtm_72h_e8"] + row["delta_vs_72h_equity_mtm_e8"], row["equity_mtm_e8"])
            self.assertEqual(row["equity_mtm_89h_e8"] + row["delta_vs_89h_equity_mtm_e8"], row["equity_mtm_e8"])
            self.assertEqual(row["delta_equity_mtm_72h_e8"] + row["delta_vs_72h_delta_equity_mtm_e8"], row["delta_equity_mtm_e8"])
            self.assertEqual(row["delta_equity_mtm_89h_e8"] + row["delta_vs_89h_delta_equity_mtm_e8"], row["delta_equity_mtm_e8"])
            self.assertEqual(row["realized_e8"] + row["upnl_e8"], row["delta_equity_mtm_e8"])
        self.assertTrue(set(ARMS_ORDER).issubset(mod_a["eden_vs_ex_eden"]))
        for rec in mod_a["eden_vs_ex_eden"].values():
            self.assertEqual(rec["conservation_drift_e8"], 0)
            for k in rec["total"]:
                self.assertEqual(rec["eden"][k] + rec["ex_eden"][k], rec["total"][k])
        for win in ("0_to_96h", "89_to_96h"):
            self.assertTrue(set(ARMS_ORDER).issubset(mod_a["long_vs_short"][win]))
            for rec in mod_a["long_vs_short"][win].values():
                self.assertEqual(rec["conservation_drift_e8"], 0)
                for k in rec["total"]:
                    self.assertEqual(rec["Long"][k] + rec["Short"][k], rec["total"][k])
        ow = mod_b["open_wave_89h_resolution"]
        self.assertEqual((ow["total_89h"], ow["sum_fates"], ow["unmatched_count"]), (87, 87, 0))
        self.assertEqual(sum(v["count"] for v in ow["fates_summary"].values()), 87)
        self.assertTrue(ow["conservation_pass"])
        nc96 = mod_b["neff_clustering"]["conservation"]["96h"]
        self.assertEqual(mod_b["neff_clustering"]["total_neff_96h"], 15)
        self.assertEqual(nc96["all11_cohort_net_e8"], nc96["all11_events_net_e8"])
        self.assertEqual(nc96["f3_cohort_net_e8"], nc96["f3_events_net_e8"])
        debt = mod_c["cycle_flush"]["liq_debt_summary"]
        self.assertEqual((debt["accum_e8"] - debt["paid_e8"], debt["conservation_drift_e8"]), (debt["outstanding_e8"], 0))
        self.assertEqual(mod_c["realism_k0"]["clip_vs_min_l1"]["tag"], "BOUNDED_OHLC_1M_PROXY")


if __name__ == "__main__":
    unittest.main()
