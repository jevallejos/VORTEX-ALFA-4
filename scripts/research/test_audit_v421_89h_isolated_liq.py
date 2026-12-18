"""Independent black-box QA and red-team test suite for the 89h isolated-liq autopsy."""

from __future__ import annotations

import ast
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from typing import Any

sys.dont_write_bytecode = True
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from audit_v421_89h_isolated_liq import _build_synthetic_vault, assert_no_nan_inf, run_pipeline, run_self_test
from lab_v421_89h_liq_autopsy.loader_89h import E8, load_vault
from lab_v421_89h_liq_autopsy.mod_a_liq_census import attach_class_tags_to_neff, cluster_neff_events, run_mod_a
from lab_v421_89h_liq_autopsy.mod_b_entry_regime import FEATURE_NAMES, build_entry_ctx, compute_matched_auroc, extract_entry_features_causal, run_mod_b
from lab_v421_89h_liq_autopsy.mod_c_intratrade_kinematics import run_mod_c
from lab_v421_89h_liq_autopsy.mod_d_taxonomy_report import run_mod_d

_PKG_DIR = os.path.join(_HERE, "lab_v421_89h_liq_autopsy")
_RUNNER_PATH = os.path.join(_HERE, "audit_v421_89h_isolated_liq.py")
_LINE_CAPS = {
    "__init__.py": 40,
    "loader_89h.py": 340,
    "mod_a_liq_census.py": 340,
    "mod_b_entry_regime.py": 340,
    "mod_c_intratrade_kinematics.py": 340,
    "mod_d_taxonomy_report.py": 340,
    "audit_v421_89h_isolated_liq.py": 300,
}
_FORBIDDEN_MODULES = frozenset({
    "urllib", "http", "socket", "ssl", "ftplib", "smtplib", "subprocess",
    "numpy", "pandas", "scipy", "sklearn", "torch", "requests", "httpx", "aiohttp", "importlib",
})


def _audit_target_files() -> list[str]:
    pkg_files = sorted(os.path.join(_PKG_DIR, fn) for fn in os.listdir(_PKG_DIR) if fn.endswith(".py"))
    return pkg_files + [_RUNNER_PATH]


def _read_jsonl(path: str) -> list[dict[str, Any]]:
    with open(path, "r", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _write_jsonl(path: str, recs: list[dict[str, Any]]) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        for r in recs:
            fh.write(json.dumps(r, sort_keys=True) + "\n")


def _mk_liq(tid: str, sym: str, side: str, ent_ms: int, cls_ms: int, arm: str = "M1FortressV3") -> dict[str, Any]:
    return {"trade_id": tid, "arm": arm, "tier": "Tier1", "symbol": sym, "side": side, "entry_ts_ms": ent_ms, "close_ts_ms": cls_ms}


def _mk_auroc_row(arm: str, sym: str, side: str, ep: int, val: float) -> dict[str, Any]:
    return {"arm": arm, "symbol": sym, "side": side, "entry_pulse": ep, "feat": val}


class TestAuditV42189hIsolatedLiq(unittest.TestCase):
    """Red-team QA suite covering firewall, E8 conservation, anti-lookahead, and stats."""

    def test_a_ast_and_zero_peeking_firewall(self) -> None:
        files = _audit_target_files()
        self.assertEqual({os.path.basename(p) for p in files}, set(_LINE_CAPS.keys()))
        forbidden_tokens = ("CPE_" + "L1_COLLAPSE", "CPE_" + "COMBO_L1_FLOW", "lab_" + "v43_antiliq")
        allowed_roots = sys.stdlib_module_names | {"lab_v421_89h_liq_autopsy"}
        for path in files:
            with open(path, "r", encoding="utf-8") as fh:
                src = fh.read()
            src_low = src.lower()
            for tok in forbidden_tokens:
                self.assertNotIn(tok, src, f"Forbidden token in {path}")
                self.assertNotIn(tok.lower(), src_low, f"Forbidden token (ci) in {path}")
            tree = ast.parse(src, filename=path)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        root = alias.name.split(".")[0]
                        self.assertNotIn(root, _FORBIDDEN_MODULES, f"Forbidden import {root} in {path}")
                        self.assertIn(root, allowed_roots, f"Non-stdlib import {root} in {path}")
                elif isinstance(node, ast.ImportFrom) and node.level == 0:
                    root = (node.module or "").split(".")[0]
                    self.assertNotIn(root, _FORBIDDEN_MODULES, f"Forbidden import {root} in {path}")
                    self.assertIn(root, allowed_roots, f"Non-stdlib import {root} in {path}")
                elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                    self.assertNotIn(node.func.id, ("__import__", "eval", "exec"), f"Forbidden call in {path}")

    def test_b_exact_e8_drift_parity_and_conservation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            vdir = os.path.join(tmp, "vault")
            os.makedirs(vdir, exist_ok=True)
            _build_synthetic_vault(vdir)
            snap = load_vault(vdir)
            self.assertEqual(snap["integrity"]["max_abs_drift_e8"], 0)
            self.assertIs(snap["integrity"]["all_checks_pass"], True)

            mod_a = run_mod_a(snap)
            mod_b = run_mod_b(snap, events_neff=mod_a["events_neff"])
            attach_class_tags_to_neff(mod_a, mod_b)
            mod_c = run_mod_c(snap)
            mod_d = run_mod_d(snap, mod_a, mod_b, mod_c)

            self.assertIs(mod_a["conservation"]["all_equal"], True)
            self.assertEqual(sum(int(e["all11_net_e8"]) for e in mod_a["events_neff"]), mod_a["cohorts"]["All-11"]["net_e8"])
            self.assertEqual(sum(int(e["f3_net_e8"]) for e in mod_a["events_neff"]), mod_a["cohorts"]["F3"]["net_e8"])
            self.assertEqual(sum(int(e["n_trades_hit"]) for e in mod_a["events_neff"]), mod_a["cohorts"]["All-11"]["count"])
            self.assertEqual(
                mod_a["cohorts"]["dedup_ex_v2"]["net_e8"] + mod_a["cohorts"]["CycleV2"]["net_e8"],
                mod_a["cohorts"]["All-11"]["net_e8"],
            )

            cons_d = mod_d["conservation"]
            self.assertIs(cons_d["exact_e8_conservation_pass"], True)
            for key in ("archetypes", "attackability"):
                self.assertEqual(sum(int(r["f3_loss_e8"]) for r in mod_d[key]), cons_d["f3_loss_e8_total"])
                self.assertEqual(sum(int(r["all11_loss_e8"]) for r in mod_d[key]), cons_d["all11_loss_e8_total"])

            ladder = mod_c["part1_drawdown_ladder"]
            for cname in ("F3", "Cycle_Fortress"):
                for lvl in ("500", "945"):
                    cell = ladder[cname]["cohorts_crossing"][lvl]
                    self.assertTrue(cell["conservation_ok"])
                    self.assertEqual(
                        cell["n_crossed"],
                        cell["n_liq"] + cell["n_survived_tp"] + cell["n_still_open"] + cell["n_other_closed"],
                    )

            # Negative red-team: inject 1 E8 drift in a trade -> fails integrity gate
            v_td = os.path.join(tmp, "vault_trade_drift")
            os.makedirs(v_td, exist_ok=True)
            _build_synthetic_vault(v_td)
            tpath = os.path.join(v_td, "M1FortressV3", "trades.jsonl")
            trecs = _read_jsonl(tpath)
            trecs[0]["net_e8"] = int(trecs[0]["net_e8"]) + 1
            _write_jsonl(tpath, trecs)
            snap_td = load_vault(v_td)
            self.assertGreaterEqual(snap_td["integrity"]["max_abs_drift_e8"], 1)
            self.assertIs(snap_td["integrity"]["all_checks_pass"], False)

            # Negative red-team: inject 1 E8 drift in a portfolio snapshot -> fails integrity gate
            v_pd = os.path.join(tmp, "vault_port_drift")
            os.makedirs(v_pd, exist_ok=True)
            _build_synthetic_vault(v_pd)
            lpath = os.path.join(v_pd, "latest_state.json")
            with open(lpath, "r", encoding="utf-8") as fh:
                lstate = json.load(fh)
            lstate["snapshots"][0]["equity_mtm_e8"] = int(lstate["snapshots"][0]["equity_mtm_e8"]) + 1
            with open(lpath, "w", encoding="utf-8", newline="\n") as fh:
                json.dump(lstate, fh, sort_keys=True)
            snap_pd = load_vault(v_pd)
            self.assertGreaterEqual(snap_pd["integrity"]["max_abs_drift_e8"], 1)
            self.assertIs(snap_pd["integrity"]["all_checks_pass"], False)

    def test_c_anti_lookahead_mutation_mod_b(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            vdir = os.path.join(tmp, "vault")
            os.makedirs(vdir, exist_ok=True)
            _build_synthetic_vault(vdir)
            snap = load_vault(vdir)
            target = next(t for t in snap["trades"] if int(t["entry_pulse"]) >= 400)
            ep = int(target["entry_pulse"])

            ctx_before = build_entry_ctx(snap)
            f_noctx_before = extract_entry_features_causal(snap, target)
            f_ctx_before = extract_entry_features_causal(snap, target, ctx=ctx_before)
            for fn in FEATURE_NAMES:
                self.assertIsNotNone(f_noctx_before[fn], f"Expected non-None feature {fn}")
                self.assertIsNotNone(f_ctx_before[fn], f"Expected non-None feature {fn} with ctx")

            # Mutate ALL market_1m columns on disk at pulses >= entry_pulse & reload
            mpath = os.path.join(vdir, "market_1m.jsonl")
            mrecs = _read_jsonl(mpath)
            raw_num_keys = (
                "open_mid_e8", "high_mid_e8", "low_mid_e8", "close_mid_e8", "mid_e8", "close_mark_e8",
                "sigma_60s_bps", "max_abs_basis_1m_bps", "funding_rate_e8", "max_hawkes_rho_1m",
                "spread_max_1m_bps", "min_bid_l1_e8", "min_ask_l1_e8", "buy_vol_1m_e8", "sell_vol_1m_e8",
            )
            for idx, rec in enumerate(mrecs):
                if int(rec["pulse_seq"]) >= ep:
                    for srow in rec["symbols"]:
                        for rk in raw_num_keys:
                            srow[rk] = (999_999_999 if isinstance(srow[rk], int) else 98765.4321) if (idx & 1) == 0 else (1 if isinstance(srow[rk], int) else -4321.0)
            _write_jsonl(mpath, mrecs)
            snap_disk = load_vault(vdir)
            target_disk = next(t for t in snap_disk["trades"] if t["trade_id"] == target["trade_id"] and t["arm"] == target["arm"])

            # Also mutate in-memory snap columns across ALL symbols at pulses >= entry_pulse
            mem_num_keys = (
                "open_e8", "high_e8", "low_e8", "close_e8", "mid_e8", "mark_e8",
                "sig60_bps", "max_abs_basis_1m_bps", "funding_rate_e8", "hawkes_rho",
                "spread_max_1m_bps", "min_bid_l1_usd", "min_ask_l1_usd", "buy_vol_usd", "sell_vol_usd",
            )
            for sym, m in snap["market_1m"].items():
                for idx, p in enumerate(m["pulses"]):
                    if p >= ep:
                        for mk in mem_num_keys:
                            v = m[mk][idx]
                            m[mk][idx] = (888_888_888 if isinstance(v, int) else 54321.0) if (idx & 1) == 0 else (2 if isinstance(v, int) else -1234.0)
                        if sym in snap["regime_1m"]["med4h_by_sym"]:
                            snap["regime_1m"]["med4h_by_sym"][sym][idx] = 77777.0

            expected_keys = set(FEATURE_NAMES) | {"utc_bucket"}
            self.assertEqual(set(f_noctx_before.keys()), expected_keys)
            f_noctx_mem = extract_entry_features_causal(snap, target)
            f_ctx_mem = extract_entry_features_causal(snap, target, ctx=build_entry_ctx(snap))
            f_noctx_disk = extract_entry_features_causal(snap_disk, target_disk)
            f_ctx_disk = extract_entry_features_causal(snap_disk, target_disk, ctx=build_entry_ctx(snap_disk))
            for k in expected_keys:
                self.assertEqual(f_noctx_before[k], f_noctx_mem[k], f"In-memory lookahead leak (no-ctx) on {k}")
                self.assertEqual(f_ctx_before[k], f_ctx_mem[k], f"In-memory lookahead leak (ctx) on {k}")
                self.assertEqual(f_noctx_before[k], f_noctx_disk[k], f"Disk-reload lookahead leak (no-ctx) on {k}")
                self.assertEqual(f_ctx_before[k], f_ctx_disk[k], f"Disk-reload lookahead leak (ctx) on {k}")

    def test_d_neff_clustering_edge_cases(self) -> None:
        m = 60_000
        # (i) Same symbol + side + |close_a - close_b| <= 30m (incl. exact 30m boundary) -> merges
        c1 = cluster_neff_events([_mk_liq("1", "BTCUSDT", "Long", 0, 10 * m), _mk_liq("2", "BTCUSDT", "Long", 20 * m, 40 * m)])
        self.assertEqual((len(c1), len(c1[0])), (1, 2))
        # (ii) Same symbol + side + overlapping intervals even if close gap > 30m -> merges
        c2 = cluster_neff_events([_mk_liq("1", "BTCUSDT", "Long", 0, 100 * m), _mk_liq("2", "BTCUSDT", "Long", 50 * m, 160 * m)])
        self.assertEqual((len(c2), len(c2[0])), (1, 2))
        # (iii) Transitive 3-trade overlap chain -> merges into 1
        c3 = cluster_neff_events([
            _mk_liq("1", "ETHUSDT", "Short", 0, 20 * m),
            _mk_liq("2", "ETHUSDT", "Short", 15 * m, 80 * m),
            _mk_liq("3", "ETHUSDT", "Short", 75 * m, 140 * m),
        ])
        self.assertEqual((len(c3), len(c3[0])), (1, 3))
        # (iv) Opposite side stays separate
        self.assertEqual(len(cluster_neff_events([_mk_liq("1", "BTCUSDT", "Long", 0, 10 * m), _mk_liq("2", "BTCUSDT", "Short", 0, 10 * m)])), 2)
        # (v) Different symbol stays separate
        self.assertEqual(len(cluster_neff_events([_mk_liq("1", "BTCUSDT", "Long", 0, 10 * m), _mk_liq("2", "ETHUSDT", "Long", 0, 10 * m)])), 2)
        # (vi) Same symbol + side + disjoint > 30m stays separate
        self.assertEqual(len(cluster_neff_events([_mk_liq("1", "BTCUSDT", "Long", 0, 10 * m), _mk_liq("2", "BTCUSDT", "Long", 15 * m, 40 * m + 1)])), 2)

    def test_e_simpson_paradox_and_h1_h2_stability(self) -> None:
        strata_fn = lambda r: (r["arm"], r["symbol"], r["side"])
        liq_s = [_mk_auroc_row("A", "SymA", "Long", 50, 1.0)] + [_mk_auroc_row("A", "SymB", "Long", 50, 30.0 + i) for i in range(20)]
        tp_s = [_mk_auroc_row("A", "SymA", "Long", 50, 2.0 + i) for i in range(20)] + [_mk_auroc_row("A", "SymB", "Long", 50, 50.0)]
        res = compute_matched_auroc(liq_s, tp_s, "feat", strata_fn, mid_pulse=100)
        self.assertGreater(res["raw_auroc"], 0.80)
        self.assertLessEqual(res["auroc"], 0.50)
        self.assertEqual(res["auroc"], 0.0)

        def _stab(h1_l: list[float], h1_t: list[float], h2_l: list[float], h2_t: list[float]) -> str:
            lr = [_mk_auroc_row("A", "S", "Long", 50, v) for v in h1_l] + [_mk_auroc_row("A", "S", "Long", 150, v) for v in h2_l]
            tr = [_mk_auroc_row("A", "S", "Long", 50, v) for v in h1_t] + [_mk_auroc_row("A", "S", "Long", 150, v) for v in h2_t]
            return compute_matched_auroc(lr, tr, "feat", strata_fn, mid_pulse=100)["stability"]

        self.assertEqual(_stab([10.0], [1.0], [10.0], [1.0]), "STABLE_POS")
        self.assertEqual(_stab([1.0], [10.0], [1.0], [10.0]), "STABLE_NEG")
        self.assertEqual(_stab([10.0], [1.0], [1.0], [10.0]), "SIGN_FLIP")
        self.assertEqual(_stab([1.0], [10.0], [10.0], [1.0]), "SIGN_FLIP")
        self.assertEqual(_stab([5.0], [5.0], [5.0], [5.0]), "NOISE")
        self.assertEqual(_stab([10.0], [1.0], [], [1.0]), "INSUFFICIENT_HALF")
        self.assertEqual(_stab([], [1.0], [10.0], [1.0]), "INSUFFICIENT_HALF")

    def test_f_1hz_future_sample_rejection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            v_clean, v_dirty = os.path.join(tmp, "clean"), os.path.join(tmp, "dirty")
            os.makedirs(v_clean, exist_ok=True)
            os.makedirs(v_dirty, exist_ok=True)
            _build_synthetic_vault(v_clean)
            _build_synthetic_vault(v_dirty)

            epath = os.path.join(v_dirty, "M1FortressV3", "events.jsonl")
            erecs = _read_jsonl(epath)
            injected = 0
            for ev in erecs:
                if ev.get("event_type") == "flight_blackbox_60s":
                    trig_s = int(ev["ts_ns"]) // 1_000_000_000
                    ev["samples"].append({
                        "sec_epoch": trig_s + 5, "mid_e8": 1, "mark_e8": 1,
                        "buy_vol_1s_e8": 999_999 * E8, "sell_vol_1s_e8": 0,
                        "bid_l1_e8": 0, "ask_l1_e8": 999_999 * E8,
                        "sigma_60s_bps": 9999.0, "spread_bps": 9999.0, "hawkes_rho": 99.0,
                    })
                    injected += 1
            self.assertGreater(injected, 0)
            _write_jsonl(epath, erecs)

            snap_clean, snap_dirty = load_vault(v_clean), load_vault(v_dirty)
            self.assertEqual(snap_dirty["integrity"]["future_samples_dropped_total"], injected)
            self.assertIs(snap_dirty["integrity"]["all_checks_pass"], False)

            part2_clean = run_mod_c(snap_clean)["part2_flight_blackbox_60s"]
            self.assertEqual(run_mod_c(snap_dirty)["part2_flight_blackbox_60s"], part2_clean)

            # Second-line defense in mod_c even if an in-memory snapshot holds future sample
            fe0 = snap_clean["flight_events"][0]
            fe0["samples"].append({**fe0["samples"][-1], "ts_ms": int(fe0["trigger_ts_ms"]) + 5000, "sigma_bps": 9999.0, "bid_l1_usd": 0.0})
            self.assertEqual(run_mod_c(snap_clean)["part2_flight_blackbox_60s"], part2_clean)

    def test_g_hygiene_non_finite_and_self_test(self) -> None:
        for path in _audit_target_files():
            name = os.path.basename(path)
            with open(path, "rb") as fh:
                raw = fh.read()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"UTF-8 BOM in {name}")
            self.assertNotIn(b"\r", raw, f"CR byte found in {name}")
            n_lines = len(raw.decode("utf-8").splitlines())
            self.assertLessEqual(n_lines, _LINE_CAPS[name], f"{name} lines {n_lines} > {_LINE_CAPS[name]}")

        assert_no_nan_inf({"ok": [1, 2.5, "x", None, (0, -1.0)]})
        for bad in (float("nan"), float("inf"), float("-inf"), {"a": [1, {"b": float("nan")}]}, (float("inf"),), {float("nan"): 1}):
            with self.assertRaises(ValueError):
                assert_no_nan_inf(bad)

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = run_self_test()
        self.assertEqual(rc, 0)
        self.assertIn("SELF_TEST_PASS=True", buf.getvalue())

    def test_h_pipeline_determinism_and_caps(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            vdir = os.path.join(tmp, "vault")
            os.makedirs(vdir, exist_ok=True)
            _build_synthetic_vault(vdir)
            r1 = run_pipeline(vdir, os.path.join(tmp, "r1.json"), os.path.join(tmp, "r1.md"))
            r2 = run_pipeline(vdir, os.path.join(tmp, "r2.json"), os.path.join(tmp, "r2.md"))
            self.assertEqual(r1["json_sha"], r2["json_sha"])
            self.assertEqual(r1["md_sha"], r2["md_sha"])
            self.assertLessEqual(r1["md_bytes"], 25600)


if __name__ == "__main__":
    unittest.main()
