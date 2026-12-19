"""Adversarial QA & Black-Box Verification Suite for VORTEX-ALFA-4.3 Track B."""

from __future__ import annotations

import ast
import copy
import json
import math
import os
import sys
import tempfile
import unittest

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if _THIS_DIR not in sys.path:
    sys.path.insert(0, _THIS_DIR)

from lab_v43_iso_deep import (  # noqa: E402
    ALL_11_ARMS, CANDIDATE_IDS, E8, M_CUM_AFTER, M_CUM_BEFORE,
    M_CUM_MONDAY_PROJ, NS_PER_SEC, TIERS,
)
from lab_v43_iso_deep.loader_deep import (  # noqa: E402
    BarSeries, BlackboxRec, PortfolioState, SnapshotData, TradeRec,
    compute_block0_delta, load_v421_snapshot,
)
from lab_v43_iso_deep.mod_accounting_stats import (  # noqa: E402
    aggregate_candidate, count_non_finite, run_placebo_500x,
    settle_cycle_flush_e8, simulate_cycle_flush_e8, t_crit_holm,
)
from lab_v43_iso_deep.mod_m1_m2_entry import evaluate_m1_m2  # noqa: E402
from lab_v43_iso_deep.mod_m3_m4_intratrade import (  # noqa: E402
    break_even_prob_bps, compute_break_even_table, evaluate_m3_m4, simulate_cut_e8,
)
from lab_v43_iso_deep.mod_report_deep import (  # noqa: E402
    PROVENANCE_TARGETS, build_provenance_table, render_markdown_report,
)

_T0 = 1_760_000_000 * NS_PER_SEC
_NS_MIN = 60 * NS_PER_SEC


def _mk_trade(
    uid: str, arm: str, tier: str, sym: str, side: str, ep_m: int, cp_m: int,
    net_e8: int = 0, is_liq: bool = False, is_tp: bool = False, is_be: bool = False,
    s500: int | None = None, s945: int | None = None, is_open: bool = False,
    upnl_e8: int = 0, mae_bps: float = 0.0,
) -> TradeRec:
    ets, cts = _T0 + ep_m * _NS_MIN, _T0 + cp_m * _NS_MIN
    qty_e8, px_e8, not_e8 = 10 * E8, 100 * E8, 1000 * E8
    efee, fees = 200_000, 550_000
    reason = "IsolatedLiquidation" if is_liq else ("TakeProfitSv_Normal" if is_tp else ("Open" if is_open else ("BreakevenDecay" if is_be else "Other")))
    return TradeRec(
        uid, arm, tier, sym, side, ets, cts, ep_m, cp_m, px_e8, px_e8, qty_e8, not_e8,
        net_e8, net_e8 + fees, fees, 0, efee, reason, is_liq, is_tp, is_be, False, mae_bps,
        None, s500, s945, None, is_open, upnl_e8, 2.0, 110 * E8, "NEFF_001" if is_liq else None,
    )


def _mk_bars(n_mins: int, base_e8: int = 100 * E8, high_e8: int | None = None, low_e8: int | None = None) -> BarSeries:
    hi = base_e8 if high_e8 is None else high_e8
    lo = base_e8 if low_e8 is None else low_e8
    return BarSeries(
        [_T0 + i * _NS_MIN for i in range(n_mins)], list(range(1, n_mins + 1)),
        [base_e8] * n_mins, [hi] * n_mins, [lo] * n_mins, [base_e8] * n_mins,
    )


def _mk_portfolios(
    upnl_map: dict[tuple[str, str], int] | None = None,
    gc_map: dict[tuple[str, str], int] | None = None,
    vlock_map: dict[tuple[str, str], int] | None = None,
) -> dict[tuple[str, str], PortfolioState]:
    pfs: dict[tuple[str, str], PortfolioState] = {}
    umap, gmap, vmap = upnl_map or {}, gc_map or {}, vlock_map or {}
    for arm in ALL_11_ARMS:
        for tier in TIERS:
            w0, up = 100 * E8, umap.get((arm, tier), 0)
            gc, vl = gmap.get((arm, tier), 0), vmap.get((arm, tier), 0)
            pfs[(arm, tier)] = PortfolioState(arm, tier, w0, w0 + up, 0, up, vl, 0, 0, 0, gc, 0, 0, 0, 0)
    return pfs


def _mk_bb(uid: str, arm: str, tier: str, sym: str, side: str, trig_m: int, entry_m: int) -> BlackboxRec:
    return BlackboxRec(
        arm, tier, sym, side, "near_liq_10pct", _T0 + trig_m * _NS_MIN, trig_m, uid,
        _T0 + entry_m * _NS_MIN, 20, 0, 20.0, 0.20, 0.75,
    )


class TestLabV43IsoDeep(unittest.TestCase):
    """Black-box adversarial verification of Track B modules and runner."""

    def test_ast_firewall_and_hygiene(self) -> None:
        pkg_dir = os.path.join(_THIS_DIR, "lab_v43_iso_deep")
        runner_path = os.path.join(_THIS_DIR, "lab_v43_iso_deep_runner.py")
        self_path = os.path.abspath(__file__)
        forbidden_mods = {"numpy", "pandas", "scipy", "requests", "socket", "urllib", "http", "subprocess"}
        allowed_mods = set(sys.stdlib_module_names) | {"lab_v43_iso_deep"}
        forbidden_tokens = ("anti" + "liq", "CPE_L1_" + "COLLAPSE", "CPE_COMBO_" + "L1_FLOW", "adverse_l1_" + "collapse_ratio")
        hardcoded_syms = ("EDENUSDT", "RIVERUSDT", "ENAUSDT", "FILUSDT", "1000PEPEUSDT", "AAVEUSDT", "UNIUSDT", "LINKUSDT", "BTCUSDT")
        targets = [(os.path.join(pkg_dir, f), f, 40 if f == "__init__.py" else 340, True) for f in sorted(os.listdir(pkg_dir)) if f.endswith(".py")]
        targets.extend([(runner_path, "lab_v43_iso_deep_runner.py", 280, True), (self_path, "test_lab_v43_iso_deep.py", 360, True)])

        violations: list[str] = []
        for fpath, name, max_lines, check_tokens in targets:
            with open(fpath, "rb") as fh:
                raw = fh.read()
            if raw.startswith(b"\xef\xbb\xbf"):
                violations.append(f"{name}: UTF-8 BOM detected")
            if b"\r" in raw:
                violations.append(f"{name}: CR byte (CRLF) detected")
            src = raw.decode("utf-8")
            lines = src.splitlines()
            if len(lines) > max_lines:
                violations.append(f"{name}: {len(lines)} lines > {max_lines}")
            tree = ast.parse(src, filename=name)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        top = alias.name.split(".")[0]
                        if top in forbidden_mods or top not in allowed_mods:
                            violations.append(f"{name}: forbidden/non-stdlib import {alias.name}")
                elif isinstance(node, ast.ImportFrom) and node.level == 0:
                    top = (node.module or "").split(".")[0]
                    if top in forbidden_mods or top not in allowed_mods:
                        violations.append(f"{name}: forbidden/non-stdlib from-import {node.module}")
            if check_tokens:
                for lno, line in enumerate(lines, 1):
                    low = line.lower()
                    for tok in forbidden_tokens:
                        if (tok in low) if tok == ("anti" + "liq") else (tok in line):
                            violations.append(f"{name}:{lno}: forbidden Track A token (len={len(tok)})")
                if name in ("mod_m1_m2_entry.py", "mod_m3_m4_intratrade.py"):
                    for sym in hardcoded_syms:
                        if sym in src:
                            violations.append(f"{name}: hardcoded symbol {sym}")
        for root, dirs, _ in os.walk(_THIS_DIR):
            if "__pycache__" in dirs:
                violations.append(f"__pycache__ found at {root}")
        self.assertEqual(violations, [], "\n".join(violations))

    def test_zero_lookahead_future_mutation(self) -> None:
        t_cut_m = 3200
        t_cut_ns = _T0 + t_cut_m * _NS_MIN
        bars_a = _mk_bars(3205, 100 * E8, 103 * E8, 98 * E8)
        for k in range(2980, 3010):
            bars_a.open_e8[k], bars_a.high_e8[k] = 110 * E8, 110 * E8
        bars_b = _mk_bars(3205, 100 * E8, 102 * E8, 99 * E8)
        tr_base = [
            _mk_trade("M1F3|T100|T1", "M1_FortressV3", "Tier100", "SYMA", "Short", 10, 50, -195 * E8, is_liq=True, s500=300, s945=1200),
            _mk_trade("M1F3|T100|T2", "M1_FortressV3", "Tier100", "SYMA", "Short", 120, 180, -195 * E8, is_liq=True, s500=400, s945=1500),
            _mk_trade("M1F3|T100|T3", "M1_FortressV3", "Tier100", "SYMA", "Short", 320, 360, 5 * E8, is_tp=True),
            _mk_trade("M1F3|T100|T4", "M1_FortressV3", "Tier100", "SYMA", "Long", 100, 140, 5 * E8, is_tp=True),
            _mk_trade("M1F3|T100|T5", "M1_FortressV3", "Tier100", "SYMA", "Short", 100, 3100, -10 * E8, is_be=True, s945=1800),
            _mk_trade("M4F3|T1000|S1", "M4_FortressV3", "Tier1000", "SYMA", "Short", 400, 450, 2 * E8, is_tp=True),
            _mk_trade("M4F3|T1000|S2", "M4_FortressV3", "Tier1000", "SYMB", "Short", 410, 700, 2 * E8, is_tp=True),
            _mk_trade("M4F3|T1000|S3", "M4_FortressV3", "Tier1000", "SYMC", "Short", 420, 700, 2 * E8, is_tp=True),
            _mk_trade("M4F3|T1000|S4", "M4_FortressV3", "Tier1000", "SYMD", "Short", 430, 700, -195 * E8, is_liq=True),
            _mk_trade("M4F3|T1000|S5", "M4_FortressV3", "Tier1000", "SYME", "Short", 440, 700, 2 * E8, is_tp=True),
            _mk_trade("M4F3|T1000|S6", "M4_FortressV3", "Tier1000", "SYMF", "Short", 460, 700, 2 * E8, is_tp=True),
        ]
        ops_base = [_mk_trade("M1F3|T100|OP1", "M1_FortressV3", "Tier100", "SYMA", "Short", 3000, t_cut_m, is_open=True, upnl_e8=-40 * E8)]
        bbs_base = [_mk_bb("M1F3|T100|T5", "M1_FortressV3", "Tier100", "SYMA", "Short", 150, 100)]
        integ = {"max_abs_drift_e8": 0, "non_finite_float_count": 0}
        emp = {"mean_liq_loss_bps": 1950.0, "mean_tp_gain_bps": 12.0, "n_liq": 3, "n_tp": 6}
        snap_base = SnapshotData("98h", "base", 1, t_cut_m, t_cut_ns, _T0, _mk_portfolios(), tr_base, ops_base, {"SYMA": bars_a, "SYMB": bars_b}, [], bbs_base, [], integ, {}, emp)

        snap_mut = copy.deepcopy(snap_base)
        snap_mut.max_pulse, snap_mut.eof_ts_ns = 4000, _T0 + 4000 * _NS_MIN
        for sym in ("SYMA", "SYMB"):
            bs = snap_mut.bars_1m[sym]
            for k in range(3205, 4001):
                bs.ts_ns.append(_T0 + k * _NS_MIN); bs.pulse.append(k + 1)
                bs.open_e8.append(300 * E8); bs.high_e8.append(500 * E8); bs.low_e8.append(1 * E8); bs.close_e8.append(400 * E8)
        snap_mut.trades.extend([
            _mk_trade("M1F3|T100|FUT1", "M1_FortressV3", "Tier100", "SYMA", "Short", 3300, 3350, -195 * E8, is_liq=True, s500=120, s945=600),
            _mk_trade("M4F3|T1000|FUT2", "M4_FortressV3", "Tier1000", "SYMB", "Short", 3400, 3450, -195 * E8, is_liq=True, s500=120, s945=600),
        ])
        snap_mut.open_positions.append(_mk_trade("M1F3|T100|OP_FUT", "M1_FortressV3", "Tier100", "SYMB", "Short", 3500, 4000, is_open=True, upnl_e8=-90 * E8))
        snap_mut.blackboxes.append(_mk_bb("M1F3|T100|FUT1", "M1_FortressV3", "Tier100", "SYMA", "Short", 3340, 3300))

        r_base = {**evaluate_m1_m2(snap_base), **evaluate_m3_m4(snap_base)}
        r_mut = {**evaluate_m1_m2(snap_mut), **evaluate_m3_m4(snap_mut)}
        for cid in CANDIDATE_IDS:
            for fric in ("Base", "Stress_25", "Stress_50"):
                pre_b = [e for e in r_base[cid]["effects_by_friction"][fric] if e["decision_ts_ns"] <= t_cut_ns]
                pre_m = [e for e in r_mut[cid]["effects_by_friction"][fric] if e["decision_ts_ns"] <= t_cut_ns]
                self.assertTrue(len(pre_b) > 0, f"{cid} had 0 causal decisions before cutoff")
                self.assertEqual(pre_b, pre_m, f"Lookahead mismatch in {cid}/{fric}")

        cd4_uids = {e["uid"] for e in r_base["M1_CD_4H"]["effects_by_friction"]["Base"]}
        cd6_uids = {e["uid"] for e in r_base["M1_CD_6H"]["effects_by_friction"]["Base"]}
        self.assertIn("M1F3|T100|T2", cd4_uids)
        self.assertNotIn("M1F3|T100|T3", cd4_uids)  # vetoed liq T2 did not chain cooldown
        self.assertIn("M1F3|T100|T3", cd6_uids)     # T1 at 50m still within 6h of 320m
        self.assertNotIn("M1F3|T100|T4", cd4_uids)  # opposite side Long untouched
        self.assertNotIn("M1F3|T100|T4", cd6_uids)
        self.assertEqual({e["uid"] for e in r_base["M2_CAP_SIDE_3"]["effects_by_friction"]["Base"]}, {"M4F3|T1000|S4", "M4F3|T1000|S5"})
        self.assertEqual({e["uid"] for e in r_base["M2_CAP_SIDE_4"]["effects_by_friction"]["Base"]}, {"M4F3|T1000|S5"})

    def test_closed_form_math_and_cycle_flush(self) -> None:
        be = compute_break_even_table({"mean_liq_loss_bps": 1950.0, "mean_tp_gain_bps": 12.0})
        self.assertAlmostEqual(be["theo_5x_1944_5"]["L500"]["Base"] * 100.0, 26.43, places=2)
        self.assertAlmostEqual(be["theo_5x_1944_5"]["L500"]["Stress_25"] * 100.0, 27.71, places=2)
        self.assertAlmostEqual(be["theo_5x_1944_5"]["L500"]["Stress_50"] * 100.0, 28.99, places=2)
        self.assertAlmostEqual(be["theo_5x_2000_13"]["L945"]["Base"] * 100.0, 47.86, places=2)
        for cut, lq, tp in ((500.0, 1944.5, 11.5), (945.0, 2000.0, 13.0)):
            slope = (break_even_prob_bps(cut, 55.5, lq, tp) - break_even_prob_bps(cut, 5.5, lq, tp)) / 50.0
            self.assertLess(abs(slope - 1.0 / (lq + tp)), 1e-12)

        for m in (170, 329, 391, 393, 399, 401):
            t = t_crit_holm(m)
            self.assertLess(abs(math.erfc(t / math.sqrt(2.0)) - 0.01 / m), 1e-12)
        self.assertEqual(t_crit_holm(1), 3.50)

        odd = settle_cycle_flush_e8(101, 20, 10)
        self.assertTrue(odd["eligible"])
        self.assertEqual((odd["vlock_delta_e8"], odd["retain_e8"], odd["drift_e8"]), (35, 36, 0))
        self.assertFalse(settle_cycle_flush_e8(100 * E8, 36 * E8, 0)["eligible"])

        eof = _T0 + 200 * _NS_MIN
        key = ("M1_FortressV3", "Tier100")
        pfs = _mk_portfolios({key: -55 * E8}, {key: 100 * E8}, {key: 5 * E8})
        pfs[key].liq_debt_outstanding_e8 = 10 * E8
        ops = [
            _mk_trade("op_cut", "M1_FortressV3", "Tier100", "SYMA", "Short", 10, 200, is_open=True, upnl_e8=-25 * E8),
            _mk_trade("op_keep", "M1_FortressV3", "Tier100", "SYMB", "Short", 10, 200, is_open=True, upnl_e8=-30 * E8),
        ]
        snap = SnapshotData("98h", "cf", 1, 200, eof, _T0, pfs, [], ops, {}, [], [], [], {}, {}, {})
        effs = [{"uid": "op_cut", "arm": "M1_FortressV3", "tier": "Tier100", "cut_net_e8": -25 * E8, "delta_realized_e8": -25 * E8, "is_tp_sac": False}]
        cf = simulate_cycle_flush_e8(snap, effs)
        self.assertEqual((cf["Baseline"]["eligible_count"], cf["Route_Gc"]["eligible_count"], cf["Route_LiqDebt"]["eligible_count"]), (0, 0, 1))
        self.assertEqual(cf["Route_Gc"]["total_g_c_e8"], 75 * E8)
        self.assertEqual(cf["Route_LiqDebt"]["total_g_c_e8"], 100 * E8)
        self.assertEqual(cf["Route_LiqDebt"]["total_l_red_e8"], 30 * E8)
        self.assertEqual(cf["Route_LiqDebt"]["total_debt_paid_e8"], 35 * E8)
        self.assertEqual(cf["Route_LiqDebt"]["total_liq_debt_after_e8"], 0)
        self.assertEqual((cf["Route_LiqDebt"]["total_vlock_delta_e8"], cf["Route_LiqDebt"]["total_retain_e8"]), (1750_000_000, 1750_000_000))
        self.assertEqual(cf["Route_LiqDebt"]["total_vault_locked_after_e8"], 2250_000_000)
        self.assertEqual(cf["max_abs_drift_e8"], 0)

    def test_edge_cases_and_invariants(self) -> None:
        tr_m5 = [
            _mk_trade("M1F3|T100|L0", "M1_FortressV3", "Tier100", "SYMA", "Short", 10, 50, -195 * E8, is_liq=True, s500=300),
            _mk_trade("M1F3|T100|BOTH", "M1_FortressV3", "Tier100", "SYMA", "Short", 100, 140, -195 * E8, is_liq=True, s500=300),
        ]
        res_m5 = evaluate_m3_m4(SnapshotData("98h", "m5", 1, 200, _T0 + 200 * _NS_MIN, _T0, _mk_portfolios(), tr_m5, [], {}, [], [], [], {}, {}, {}))
        both_effs = [e for e in res_m5["M5_COMBO_CD4H_FAST500"]["effects_by_friction"]["Base"] if e["uid"] == "M1F3|T100|BOTH"]
        self.assertEqual(len(both_effs), 1)
        self.assertEqual(both_effs[0]["action"], "VETO_CD4H")

        with tempfile.TemporaryDirectory() as tmpd:
            t_sec = 1_760_000_100
            ls = {"run_id": "mv", "ts_ns": (t_sec + 60) * NS_PER_SEC, "snapshots": [
                {"arm": a, "tier": t, "w0_e8": 100 * E8, "equity_mtm_e8": 100 * E8, "realized_net_e8": 0, "unrealized_pnl_e8": 0}
                for a in ALL_11_ARMS for t in TIERS
            ]}
            with open(os.path.join(tmpd, "latest_state.json"), "w", encoding="utf-8", newline="\n") as fh:
                json.dump(ls, fh)
            with open(os.path.join(tmpd, "market_1m.jsonl"), "w", encoding="utf-8", newline="\n") as fh:
                for p in (1, 2, 3):
                    fh.write(json.dumps({"ts_ns": (t_sec - 60 + p * 60) * NS_PER_SEC, "pulse_seq": p, "symbols": [{"symbol": "SYMA", "mid_e8": 100 * E8}]}) + "\n")
            adir = os.path.join(tmpd, "M1_FortressV3")
            os.makedirs(adir)
            with open(os.path.join(adir, "trades.jsonl"), "w", encoding="utf-8", newline="\n") as fh:
                fh.write(json.dumps({"trade_id": "T1", "tier": "Tier100", "symbol": "SYMA", "side": "Short", "entry_ts_ns": (t_sec - 60) * NS_PER_SEC, "close_ts_ns": (t_sec + 30) * NS_PER_SEC, "entry_px_e8": 100 * E8, "exit_px_e8": 110 * E8, "qty_e8": 10 * E8, "net_e8": -10 * E8, "gross_e8": -10 * E8, "fees_e8": 0, "exit_reason": "Other"}) + "\n")
            samples = [{"sec_epoch": t_sec - 11 + i, "sigma_60s_bps": 12.0, "ask_l1_e8": 100 * E8, "mid_e8": 100 * E8} for i in range(12)]
            samples += [{"sec_epoch": t_sec + 1 + j, "sigma_60s_bps": 999.0, "ask_l1_e8": 1, "mid_e8": (101 + j) * E8} for j in range(3)]
            with open(os.path.join(adir, "events.jsonl"), "w", encoding="utf-8", newline="\n") as fh:
                fh.write(json.dumps({"event_type": "flight_blackbox_60s", "ts_ns": t_sec * NS_PER_SEC, "tier": "Tier100", "symbol": "SYMA", "side": "Short", "trigger": "near_liq_10pct", "trade_id": "T1", "samples": samples}) + "\n")
            snap_mv = load_v421_snapshot(tmpd, label="98h")
            self.assertEqual(snap_mv.integrity["future_samples_dropped_total"], 3)
            self.assertEqual(len(snap_mv.blackboxes), 1)
            bb = snap_mv.blackboxes[0]
            self.assertEqual((bb.n_causal_samples, bb.future_samples_dropped), (12, 3))
            self.assertEqual((bb.peak_sigma_60s, bb.same_side_l1_collapse_ratio_30s, bb.monotonic_adverse_ticks_frac_10s), (12.0, 1.0, 0.0))

        eof_m = 3200
        eof_ns = _T0 + eof_m * _NS_MIN
        bars_rec = _mk_bars(3205, 100 * E8, 102 * E8, 99 * E8)
        bars_zmb = _mk_bars(3205, 100 * E8, 102 * E8, 99 * E8)
        for k in range(2900, 2910):
            bars_zmb.open_e8[k], bars_zmb.high_e8[k] = 112 * E8, 113 * E8
        bars_f5 = _mk_bars(3205, 100 * E8, 102 * E8, 99 * E8)
        bars_f5.high_e8[3005] = 106 * E8
        closed_t = [
            _mk_trade("M1F3|T100|L1", "M1_FortressV3", "Tier100", "SYMF5", "Short", 10, 50, -195 * E8, is_liq=True, s500=300),
            _mk_trade("M1F3|T100|REC", "M1_FortressV3", "Tier100", "SYMREC", "Short", 10, 3130, 5 * E8, is_tp=True, s945=36_000),
        ]
        zmb_op = _mk_trade("M1F3|T100|ZMB", "M1_FortressV3", "Tier100", "SYMZMB", "Short", 20, eof_m, is_open=True, upnl_e8=-120 * E8, mae_bps=1000.0)
        open_t = [
            zmb_op,
            _mk_trade("M1F3|T100|OP_F5", "M1_FortressV3", "Tier100", "SYMF5", "Short", 3000, eof_m, is_open=True, upnl_e8=15 * E8),
            _mk_trade("M1F3|T100|OP_CD", "M1_FortressV3", "Tier100", "SYMF5", "Short", 100, eof_m, is_open=True, upnl_e8=-10 * E8),
            _mk_trade("M4F3|T1000|C1", "M4_FortressV3", "Tier1000", "SYMA", "Short", 100, eof_m, is_open=True, upnl_e8=-5 * E8),
            _mk_trade("M4F3|T1000|C2", "M4_FortressV3", "Tier1000", "SYMB", "Short", 110, eof_m, is_open=True, upnl_e8=5 * E8),
            _mk_trade("M4F3|T1000|C3", "M4_FortressV3", "Tier1000", "SYMC", "Short", 120, eof_m, is_open=True, upnl_e8=-15 * E8),
            _mk_trade("M4F3|T1000|C4", "M4_FortressV3", "Tier1000", "SYMD", "Short", 130, eof_m, is_open=True, upnl_e8=20 * E8),
            _mk_trade("M4F3|T1000|C5", "M4_FortressV3", "Tier1000", "SYME", "Short", 140, eof_m, is_open=True, upnl_e8=-30 * E8),
        ]
        snap_all = SnapshotData("98h", "inv", 1, eof_m, eof_ns, _T0, _mk_portfolios(), closed_t, open_t, {"SYMREC": bars_rec, "SYMZMB": bars_zmb, "SYMF5": bars_f5}, [], [_mk_bb("M1F3|T100|ZMB", "M1_FortressV3", "Tier100", "SYMZMB", "Short", 2950, 20)], [], {}, {}, {})
        all_res = {**evaluate_m1_m2(snap_all), **evaluate_m3_m4(snap_all)}
        for cid in CANDIDATE_IDS:
            open_effs = [e for fr in ("Base", "Stress_25", "Stress_50") for e in all_res[cid]["effects_by_friction"][fr] if e["is_open"]]
            self.assertTrue(len(open_effs) > 0, f"{cid} missing open effect")
            for e in open_effs:
                self.assertLessEqual(e["delta_mtm_pes_e8"], e["delta_mtm_neu_e8"])
                self.assertLessEqual(e["delta_mtm_neu_e8"], e["delta_mtm_opt_e8"])

        z_uids = {e["uid"]: e for e in all_res["M4_VET_ZOMBIE_48H_945"]["effects_by_friction"]["Base"]}
        self.assertNotIn("M1F3|T100|REC", z_uids)
        self.assertEqual(z_uids["M1F3|T100|ZMB"]["cut_net_e8"], simulate_cut_e8(zmb_op, None, _T0 + 2900 * _NS_MIN, 55, eof_ns, cut_px_e8=112 * E8)["cut_net_e8"])

        pool = {("M1_FortressV3", "Tier100", "SYMA", "Short"): [10, -20, 30, -5, 15]}
        self.assertEqual(run_placebo_500x(pool, {("M1_FortressV3", "Tier100", "SYMA", "Short"): 2}, 40, seed=42), run_placebo_500x(pool, {("M1_FortressV3", "Tier100", "SYMA", "Short"): 2}, 40, seed=42))
        self.assertEqual(count_non_finite({"a": 1.0, "b": [2, {"c": (3.5,)}]}), 0)
        self.assertEqual(count_non_finite({"a": float("nan"), "b": [float("inf"), {float("-inf")}]}), 3)

    def test_provenance_and_report_bounds(self) -> None:
        prov = build_provenance_table(os.path.join(_THIS_DIR, "lab_v43_iso_deep"))
        self.assertEqual(len(prov), len(PROVENANCE_TARGETS))
        self.assertTrue(all(r["line"] is not None and ":MISSING" not in r["ref"] for r in prov))

        eof_m, eof_ns = 3200, _T0 + 3200 * _NS_MIN
        bars = _mk_bars(3205, 100 * E8, 102 * E8, 99 * E8)
        for k in range(2900, 3100):
            bars.open_e8[k], bars.high_e8[k] = 110 * E8, 110 * E8
        tr = [
            _mk_trade("M1F3|T100|1", "M1_FortressV3", "Tier100", "SYMA", "Short", 10, 50, -195 * E8, is_liq=True, s500=300, s945=1200),
            _mk_trade("M1F3|T100|2", "M1_FortressV3", "Tier100", "SYMA", "Short", 100, 3100, 10 * E8, is_tp=True, s945=1800),
        ]
        emp = {"mean_liq_loss_bps": 1950.0, "mean_tp_gain_bps": 12.0, "n_liq": 1, "n_tp": 1}
        integ = {"portfolios_count": 44, "expected_portfolios": 44, "max_abs_drift_e8": 0, "pulse_gaps": 0, "corrupt_jsonl_lines": 0, "non_finite_float_count": 0, "future_samples_dropped_total": 0}
        snap = SnapshotData("98h", "rep", 1, eof_m, eof_ns, _T0, _mk_portfolios(), tr, [], {"SYMA": bars}, [], [_mk_bb("M1F3|T100|2", "M1_FortressV3", "Tier100", "SYMA", "Short", 150, 100)], [], integ, {}, emp)
        snap96 = SnapshotData("96h", "rep96", 1, 3000, _T0 + 3000 * _NS_MIN, _T0, _mk_portfolios(), tr[:1], [], {}, [], [], [], integ, {}, emp)
        be_table = compute_break_even_table(emp)
        res = {**evaluate_m1_m2(snap), **evaluate_m3_m4(snap)}
        cands = [aggregate_candidate(cid, idx, res[cid], None, snap, None, be_table) for idx, cid in enumerate(CANDIDATE_IDS)]
        payload = {
            "run_id": "SYNTH_TEST", "k_budget_spent": 8, "m_cum_before": M_CUM_BEFORE,
            "m_cum_research": M_CUM_AFTER, "m_cum_monday_proj": M_CUM_MONDAY_PROJ,
            "integrity": integ, "block0": compute_block0_delta(snap96, snap),
            "emp_calib": emp, "be_table": be_table, "candidates": cands, "provenance": prov,
        }
        md = render_markdown_report(payload)
        self.assertTrue(0 < len(md.encode("utf-8")) <= 25_600)
        self.assertNotIn("\r", md)
        with self.assertRaises(ValueError):
            render_markdown_report({**payload, "run_id": "X" * 26_000})


if __name__ == "__main__":
    unittest.main()
