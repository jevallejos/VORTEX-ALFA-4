#!/usr/bin/env python3
"""Black-box deterministic QA test suite for VORTEX-ALFA-4.4 R1 Win Ceilings Lab."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest
from typing import Any

sys.dont_write_bytecode = True

RESEARCH_DIR = Path(__file__).resolve().parent
if str(RESEARCH_DIR) not in sys.path:
    sys.path.insert(0, str(RESEARCH_DIR))

from lab_v44_win_ceilings import (  # noqa: E402
    FIXED_SEED, INCR_TAKER_FEE_BPS, MAKER_FEE_BPS, MATRIX_A_SPECS, MATRIX_B_SPECS, TAKER_FEE_BPS,
)
from lab_v44_win_ceilings.loader_schema import _build_tp_record, dedup_physical, iter_jsonl_forensic  # noqa: E402
from lab_v44_win_ceilings.mod_a_unconditional_bbo import cell_delta_r_series, closed_form_breakeven, evaluate_cell  # noqa: E402
from lab_v44_win_ceilings.mod_d_stats_placebo import (  # noqa: E402
    block_bootstrap_ci, holm_bonferroni, newey_west_hac, permutation_placebo, power_n_min, wilson_ci,
)
from lab_v44_win_ceilings_runner import run_lab_pipeline  # noqa: E402


def _count_non_finite(obj: Any) -> int:
    if isinstance(obj, float):
        return 0 if math.isfinite(obj) else 1
    if isinstance(obj, dict):
        return sum(_count_non_finite(k) + _count_non_finite(v) for k, v in obj.items())
    if isinstance(obj, (list, tuple)):
        return sum(_count_non_finite(v) for v in obj)
    return 0


def _raw_trade(
    tid: int, arm: str, sym: str, side: str, ff_ns: int, cl_ns: int, tier: str = "Tier100",
    tfi: float = 0.45, ofi: float = 0.25, ubin: float = 1.6, tp_bps: float = 12.0, cl16: int = 0,
) -> dict[str, Any]:
    epx = 100_0000_0000
    xpx = 100_1200_0000 if side == "Long" else 99_8800_0000
    return {
        "trade_id": tid, "arm": arm, "tier": tier, "symbol": sym, "side": side, "entry_px_e8": epx, "exit_px_e8": xpx,
        "first_fill_ts_ns": ff_ns, "close_ts_ns": cl_ns, "hold_ns": cl_ns - ff_ns, "net_bps": 8.0, "net_e8": 262_500,
        "tp_target_bps": tp_bps, "tp_clamped_16": cl16, "exit_overshoot_bps": 0.2, "mae_bps": 3.0, "mfe_bps": 12.5,
        "filled_notional_e8": 32_8125_0000, "effective_clip_e8": 32_8125_0000, "prune_rule": "None",
        "funding_cuts_count": 0, "tick_bps": 1.0, "sigma_60s_bps": 18.0, "exit_tfi_10s": tfi, "exit_ofi_10s": ofi,
        "exit_u_bin_bps": ubin, "entry_ofi_10s": ofi, "entry_basis_bps": -1.5, "u_bin_bps": ubin, "score_3f": 0.7,
        "exit_er_5m": 0.65, "exit_sigma_15m_bps": 62.0, "exit_sigma_60s_bps": 15.0, "exit_spread_byb_bps": 2.0,
        "exit_opp_l5_e8": 500_000_000_000, "exit_queue_wait_ms": 2500, "entry_hawkes_rho": 0.85, "entry_spread_bps": 1.8,
        "queue_wait_ms": 150, "l1_ratio_at_fill": 0.05, "partial_fills": 1, "drift_e8": 0, "exit_reason": "TakeProfitSv",
    }


def _bg01_ev(tid: int, arm: str, sym: str, side: str, cl_ns: int, tp_h: str, run_h: str, mo60: float) -> dict[str, Any]:
    fh = {"plus_b": "Plus20", "minus_a": "Minus10", "timeout": "Timeout"}[run_h]
    tp_ms = 9_000 if tp_h != "timeout" else 60_000
    run_ms = 11_000 if run_h != "timeout" else 60_000
    return {
        "event_type": "post_tp_first_hit_60s", "ts_ns": cl_ns + 60_000_000_000, "arm": arm, "tier": "Tier100",
        "trade_id": tid, "symbol": sym, "side": side, "tp_target_bps": 12.0,
        "mo_5s_bps": mo60 * 0.4, "mo_15s_bps": mo60 * 0.7, "mo_60s_bps": mo60,
        "post_mfe_60s_bps": max(0.0, mo60 + 4.0), "post_mae_60s_bps": max(0.0, -mo60 + 3.0),
        "first_hit_10_20": fh, "first_hit_ms": run_ms, "eof_truncated": False,
        **{f"{n}_hit": tp_h for n, *_ in MATRIX_A_SPECS}, **{f"{n}_ms": tp_ms for n, *_ in MATRIX_A_SPECS},
        **{f"{n}_hit": run_h for n, *_ in MATRIX_B_SPECS}, **{f"{n}_ms": run_ms for n, *_ in MATRIX_B_SPECS},
        "stop10_hit_spread_bps": 2.4 if run_h == "minus_a" else None,
        "stop10_hit_same_l5_e8": 400_000_000_000 if run_h == "minus_a" else None,
    }


def _build_synthetic_vault(vault_dir: Path) -> None:
    vault_dir.mkdir(parents=True, exist_ok=True)
    latest = {
        "run_id": "test_v44_r1_run", "pulse_seq": 100, "uptime_secs": 61_380,
        "events_processed": 50_000, "global_max_abs_drift_e8": 0, "total_open_positions": 3,
    }
    (vault_dir / "latest_state.json").write_text(json.dumps(latest), encoding="utf-8")
    m1 = [
        {
            "pulse_seq": p, "ts_ns": 1_800_000_000_000_000_000 + p * 60_000_000_000,
            "symbols": [{"symbol": s, "min_bid_l5_e8": 900_000_000_000, "min_ask_l5_e8": 950_000_000_000} for s in ("DOTUSDT", "SOLUSDT", "ADAUSDT")],
        }
        for p in (1, 2)
    ]
    (vault_dir / "market_1m.jsonl").write_text("\n".join(json.dumps(r) for r in m1) + "\n", encoding="utf-8")

    base_ns = 1_800_000_000_000_000_000
    specs = [
        ("DOTUSDT", "Long", "hit_up", "plus_b", 11.0, 0.55, 0.30, 2.0, 16.0, 1, 5_000_000_000),
        ("SOLUSDT", "Short", "hit_entry", "minus_a", -12.0, -0.10, -0.05, -0.5, 10.0, 0, 20_000_000_000),
        ("ADAUSDT", "Long", "timeout", "timeout", 1.5, 0.35, 0.22, 1.4, 12.0, 0, 400_000_000),
        ("DOTUSDT", "Short", "hit_up", "plus_b", 9.0, -0.50, -0.28, -1.8, 16.0, 1, 8_000_000_000),
        ("SOLUSDT", "Long", "hit_entry", "minus_a", -11.0, 0.05, 0.02, 0.2, 10.0, 0, 45_000_000_000),
        ("ADAUSDT", "Short", "timeout", "timeout", -2.5, -0.40, -0.25, -1.5, 12.0, 0, 12_000_000_000),
    ]
    arm_cfgs = (
        ("M3_CycleV2", "M3CycleV2", specs[:4], True), ("M3_Manual", "M3Manual", specs[:4], False),
        ("M5_Heavy_CycleV2", "M5HeavyCycleV2", specs[:5], False), ("M4_FortressV3", "M4FortressV3", specs, False),
    )
    for arm_dir, arm_id, arm_specs, add_trunc in arm_cfgs:
        adir = vault_dir / arm_dir
        adir.mkdir(parents=True, exist_ok=True)
        t_lines, e_lines = [], []
        for idx, (sym, side, tp_h, run_h, mo60, tfi, ofi, ubin, tp_b, cl16, hold_ns) in enumerate(arm_specs, 1):
            ff, cl = base_ns + idx * 120_000_000_000, base_ns + idx * 120_000_000_000 + hold_ns
            t_lines.append(json.dumps(_raw_trade(idx, arm_id, sym, side, ff, cl, "Tier100", tfi, ofi, ubin, tp_b, cl16)))
            t_lines.append(json.dumps(_raw_trade(100 + idx, arm_id, sym, side, ff, cl, "Tier200", tfi, ofi, ubin, tp_b, cl16)))
            e_lines.append(json.dumps(_bg01_ev(idx, arm_id, sym, side, cl, tp_h, run_h, mo60)))
        tr_text = "\n".join(t_lines) + "\n" + ('{"trade_id":999,"symbol":"DOT' if add_trunc else "")
        (adir / "trades.jsonl").write_text(tr_text, encoding="utf-8")
        (adir / "events.jsonl").write_text("\n".join(e_lines) + "\n", encoding="utf-8")


class TestLabV44WinCeilings(unittest.TestCase):
    """Deterministic black-box tests for VORTEX-ALFA-4.4 R1 Win Ceilings Lab."""

    def test_breakeven_and_cost_monotonicity(self) -> None:
        self.assertAlmostEqual(INCR_TAKER_FEE_BPS, TAKER_FEE_BPS - MAKER_FEE_BPS, places=9)
        self.assertGreater(INCR_TAKER_FEE_BPS, 0.0)
        be0 = closed_form_breakeven(w_bps=20.0, loss_eff_bps=13.5, p_to=0.0, v_to_bps=0.0)
        self.assertAlmostEqual(be0["p_star_cond_hit"], round(13.5 / 33.5, 4), places=6)
        self.assertAlmostEqual(be0["p_star_total"], be0["p_star_cond_hit"], places=6)
        be_to = closed_form_breakeven(w_bps=20.0, loss_eff_bps=13.5, p_to=0.40, v_to_bps=-2.5)
        self.assertAlmostEqual(be_to["p_star_cond_hit"], round(13.5 / 33.5, 4), places=6)
        self.assertAlmostEqual(be_to["p_star_total"], round((0.60 * 13.5 - 0.40 * (-2.5)) / 33.5, 4), places=6)
        self.assertEqual(closed_form_breakeven(0.0, 0.0), {"p_star_total": 0.0, "p_star_cond_hit": 0.0})

        def _row(sym: str, gross: float, sp: float, s10: float | None, mo60: float, th: str, rh: str, ms: int) -> dict[str, Any]:
            return {
                "symbol": sym, "actual_gross_bps": gross, "exit_spread_byb_bps": sp,
                "stop10_hit_spread_bps": s10, "mo_60s_bps": mo60,
                **{f"{n}_hit": th for n, *_ in MATRIX_A_SPECS}, **{f"{n}_ms": ms for n, *_ in MATRIX_A_SPECS},
                **{f"{n}_hit": rh for n, *_ in MATRIX_B_SPECS}, **{f"{n}_ms": ms for n, *_ in MATRIX_B_SPECS},
            }

        rows = [
            _row("DOTUSDT", 12.0, 2.0, 3.0, 1.0, "hit_up", "plus_b", 5000),
            _row("SOLUSDT", 12.0, 2.4, 3.6, -1.5, "hit_entry", "minus_a", 9000),
            _row("ADAUSDT", 10.0, 1.8, None, 0.5, "timeout", "timeout", 60000),
        ]
        sym_med = {"DOTUSDT": 2.5, "SOLUSDT": 3.2, "ADAUSDT": 2.0}
        for cell in [s[0] for s in MATRIX_A_SPECS] + [s[0] for s in MATRIX_B_SPECS]:
            e0 = cell_delta_r_series(rows, cell, sym_med, 2.4, model="E0", to_mode="measured")
            e1 = cell_delta_r_series(rows, cell, sym_med, 2.4, model="E1", to_mode="measured")
            e2 = cell_delta_r_series(rows, cell, sym_med, 2.4, model="E2", to_mode="measured")
            for a, b, c in zip(e0, e1, e2):
                self.assertGreaterEqual(a, b)
                self.assertGreaterEqual(b, c)
            self.assertGreater(e0[1], e1[1])
            self.assertGreater(e1[1], e2[1])
            self.assertGreater(e0[2], e1[2])
            self.assertGreater(e1[2], e2[2])
            ev = evaluate_cell(rows, cell, sym_med, 2.4)["models"]
            self.assertGreaterEqual(ev["E0"]["delta_ev_bps"], ev["E1"]["delta_ev_bps"])
            self.assertGreaterEqual(ev["E1"]["delta_ev_bps"], ev["E2"]["delta_ev_bps"])

    def test_physical_dedup_prevents_inflation(self) -> None:
        base_ns = 1_800_000_000_000_000_000
        arms_t1 = ("M4_Manual", "M3_Manual", "M4_FortressV3", "M5_Heavy_CycleV2", "M3_Ref", "M3_CycleV2")
        arms_t2 = ("M4_Target01", "M4_Ref", "M4_FortressV3", "M5_Manual", "M5_Heavy_Ref", "M5_Heavy_CycleV2")
        rows = [_build_tp_record(a, _raw_trade(i, a, "DOTUSDT", "Long", base_ns, base_ns + 5_000_000_000)) for i, a in enumerate(arms_t1, 1)]
        rows += [_build_tp_record(a, _raw_trade(i, a, "SOLUSDT", "Short", base_ns + 9_000_000_000, base_ns + 15_000_000_000)) for i, a in enumerate(arms_t2, 10)]
        self.assertEqual(len(rows), 12)
        d_fwd, d_rev = dedup_physical(rows, "phys_key_exact"), dedup_physical(list(reversed(rows)), "phys_key_exact")
        self.assertEqual(len(d_fwd), 2)
        self.assertEqual([r["arm_dir"] for r in d_fwd], ["M3_CycleV2", "M5_Heavy_CycleV2"])
        self.assertEqual([r["arm_dir"] for r in d_rev], ["M3_CycleV2", "M5_Heavy_CycleV2"])

    def test_forensic_truncated_tail_tolerance(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p_tail = Path(tmp) / "tail_trunc.jsonl"
            p_tail.write_text('{"id":1}\n{"id":2}\n{"id":3,"sym":"SOL', encoding="utf-8")
            rows, trunc_tail, mid_bad = iter_jsonl_forensic(p_tail)
            self.assertEqual((len(rows), trunc_tail, mid_bad), (2, 1, 0))
            p_mid = Path(tmp) / "mid_bad.jsonl"
            p_mid.write_text('{"id":1}\nCORRUPT_LINE\n{"id":3}\n', encoding="utf-8")
            rows2, trunc2, mid2 = iter_jsonl_forensic(p_mid)
            self.assertEqual((len(rows2), trunc2, mid2), (2, 0, 1))

    def test_long_short_sign_alignment(self) -> None:
        rl = _build_tp_record("M3_CycleV2", _raw_trade(1, "M3CycleV2", "DOTUSDT", "Long", 1_000_000_000, 5_000_000_000, tfi=0.65, ofi=0.40, ubin=2.50))
        rsp = _build_tp_record("M3_CycleV2", _raw_trade(2, "M3CycleV2", "DOTUSDT", "Short", 1_000_000_000, 5_000_000_000, tfi=0.65, ofi=0.40, ubin=2.50))
        rsn = _build_tp_record("M3_CycleV2", _raw_trade(3, "M3CycleV2", "DOTUSDT", "Short", 1_000_000_000, 5_000_000_000, tfi=-0.65, ofi=-0.40, ubin=-2.50))
        for field, val in (("signed_exit_tfi_10s", 0.65), ("signed_exit_ofi_10s", 0.40), ("signed_exit_u_bin_bps", 2.50)):
            self.assertAlmostEqual(rl[field], val, places=9)
            self.assertAlmostEqual(rsp[field], -val, places=9)
            self.assertAlmostEqual(rsn[field], val, places=9)
        self.assertAlmostEqual(rl["actual_gross_bps"], rsn["actual_gross_bps"], places=6)

    def test_newey_west_wilson_holm_placebo(self) -> None:
        osc = [2.0 if i % 2 == 0 else 4.0 for i in range(60)]
        blk = [2.0 if (i // 5) % 2 == 0 else 4.0 for i in range(60)]
        nw_osc, nw_blk = newey_west_hac(osc), newey_west_hac(blk)
        self.assertAlmostEqual(nw_osc["mean"], 3.0, places=6)
        self.assertEqual(nw_osc["lag"], int(math.floor(4.0 * ((60 / 100.0) ** (2.0 / 9.0)))))
        self.assertGreater(nw_blk["se"], nw_osc["se"])
        self.assertGreater(nw_osc["t_stat"], 0.0)
        self.assertLess(nw_osc["p_two_sided"], 0.01)

        w0, w50, w100 = wilson_ci(0, 100), wilson_ci(50, 100), wilson_ci(100, 100)
        for w in (w0, w50, w100):
            self.assertTrue(0.0 <= w["lo"] <= w["p"] <= w["hi"] <= 1.0)
        self.assertAlmostEqual(w50["lo"] + w50["hi"], 1.0, places=4)
        self.assertAlmostEqual(wilson_ci(20, 100)["lo"], round(1.0 - wilson_ci(80, 100)["hi"], 4), places=4)
        self.assertEqual(wilson_ci(0, 0), {"p": 0.0, "lo": 0.0, "hi": 0.0})

        self.assertEqual(holm_bonferroni([0.01, 0.04, 0.03, 0.005]), [0.03, 0.06, 0.06, 0.02])
        self.assertEqual(holm_bonferroni([0.4, 0.8]), [0.8, 0.8])

        rows = [{"symbol": "DOTUSDT" if i < 30 else "SOLUSDT"} for i in range(60)]
        mask = [(i % 3 == 0) for i in range(60)]
        delta_r = [6.0 if m else -4.0 for m in mask]
        p1 = permutation_placebo(rows, mask, delta_r, n_perm=1000, seed=FIXED_SEED, strata_key="symbol")
        p2 = permutation_placebo(rows, mask, delta_r, n_perm=1000, seed=FIXED_SEED, strata_key="symbol")
        self.assertEqual(p1, p2)
        self.assertLess(p1["p_placebo_ge"], 0.01)
        self.assertEqual(permutation_placebo(rows, mask, [1.0] * 60, n_perm=200, seed=FIXED_SEED)["p_placebo_ge"], 1.0)
        self.assertEqual(block_bootstrap_ci(blk, 5, 500, FIXED_SEED), block_bootstrap_ci(blk, 5, 500, FIXED_SEED))
        pw = power_n_min(std_bps=12.0, current_n=170, uptime_h=17.0)
        self.assertGreater(pw["by_delta_bps"]["1"]["n_min"], pw["by_delta_bps"]["3"]["n_min"])
        self.assertEqual(_count_non_finite(pw), 0)

    def test_runner_2x_sha256_determinism(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tpath = Path(tmp)
            vault_dir = tpath / "vault_v4_168h"
            _build_synthetic_vault(vault_dir)
            out1, out2, md1, md2 = tpath / "r1.json", tpath / "r2.json", tpath / "r1.md", tpath / "r2.md"
            p1, sha1 = run_lab_pipeline(vault_dir, out1, out_md=md1)
            p2, sha2 = run_lab_pipeline(vault_dir, out2, out_md=md2)
            self.assertEqual(sha1, sha2)
            self.assertEqual(len(sha1), 64)
            raw1, raw2 = out1.read_bytes(), out2.read_bytes()
            self.assertEqual(raw1, raw2)
            self.assertEqual(hashlib.sha256(raw1).hexdigest(), sha1)
            self.assertEqual(md1.read_bytes(), md2.read_bytes())
            self.assertLessEqual(len(md1.read_bytes()), 32 * 1024)

            def _reject(tok: str) -> Any:
                raise ValueError(f"Non-standard JSON constant: {tok}")

            parsed = json.loads(raw1.decode("utf-8"), parse_constant=_reject)
            self.assertEqual((_count_non_finite(parsed), _count_non_finite(p1)), (0, 0))
            self.assertEqual((p1["meta"]["total_truncated_tail_lines"], p1["meta"]["corrupt_mid_lines"]), (1, {}))
            self.assertLess(p1["meta"]["sample_counts"]["dedup_physical_exact"], p1["meta"]["sample_counts"]["raw_bg01_16arms"])
            self.assertEqual(p2["mod_d"]["verdict"]["stage_restriction"], "STAGE1_DEV_DIAGNOSTIC_NO_PROD_PROMOTION_UNDER_168H")


if __name__ == "__main__":
    unittest.main()
