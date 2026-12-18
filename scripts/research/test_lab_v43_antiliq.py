"""Black-box & red-team verification suite for Offline Anti-IsolatedLiquidation Lab V4.3 V2."""

from __future__ import annotations

import ast
import bisect
import inspect
import json
import math
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
RESEARCH_DIR = Path(__file__).resolve().parent
if str(RESEARCH_DIR) not in sys.path:
    sys.path.insert(0, str(RESEARCH_DIR))

SNAPSHOT_72H = REPO_ROOT / "data_local" / "audit_v421_72h" / "vault_v4_168h"
V41_DIR = REPO_ROOT / "data_local" / "audit_v41_eof_final"

from lab_v43_antiliq import common_antiliq as ca  # noqa: E402
from lab_v43_antiliq import mod_1a_a24_post_release as m1a  # noqa: E402
from lab_v43_antiliq import mod_1b_cpe_1hz_e8 as m1b  # noqa: E402
from lab_v43_antiliq import mod_1c_systemic_beta as m1c  # noqa: E402
from lab_v43_antiliq import mod_1d_preregister_eval as m1d  # noqa: E402
from lab_v43_antiliq import mod_h43_09_realism as mh43  # noqa: E402
import lab_v43_antiliq_runner as runner  # noqa: E402

_REAL_72H_RUN_CACHE: dict[str, Any] | None = None


def _get_real_72h_run() -> dict[str, Any]:
    """Run and cache the full 72.0h + V4.1 pipeline once for shared verification."""
    global _REAL_72H_RUN_CACHE
    if _REAL_72H_RUN_CACHE is None:
        _REAL_72H_RUN_CACHE = runner.run_pipeline(str(SNAPSHOT_72H), str(V41_DIR), 4320)
    return _REAL_72H_RUN_CACHE


def _make_trade(
    arm: str, tier: str, trade_id: int, symbol: str, side: str,
    signal_ts_ns: int, first_fill_ts_ns: int, close_ts_ns: int,
    entry_px_e8: int, qty_e8: int, fee_in_e8: int, net_e8: int,
    exit_reason: str = "TakeProfitSv", mae_bps: float = 100.0,
    entry_ts_ns: int | None = None, extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    rec: dict[str, Any] = {
        "arm": arm, "tier": tier, "trade_id": trade_id, "symbol": symbol, "side": side,
        "signal_ts_ns": signal_ts_ns, "first_fill_ts_ns": first_fill_ts_ns, "close_ts_ns": close_ts_ns,
        "entry_px_e8": entry_px_e8, "qty_e8": qty_e8, "fee_in_e8": fee_in_e8,
        "net_e8": net_e8, "drift_e8": 0, "exit_reason": exit_reason, "mae_bps": mae_bps,
    }
    if entry_ts_ns is not None:
        rec["entry_ts_ns"] = entry_ts_ns
    if extra:
        rec.update(extra)
    return rec


def _make_open(
    arm: str, tier: str, symbol: str, side: str, entry_ts_ns: int,
    entry_px_e8: int, qty_e8: int, mark_px_e8: int, liq_px_e8: int,
    tp_px_e8: int, upnl_e8: int, fee_in_e8: int | None = None,
) -> dict[str, Any]:
    rec: dict[str, Any] = {
        "arm": arm, "tier": tier, "symbol": symbol, "side": side,
        "entry_ts_ns": entry_ts_ns, "entry_px_e8": entry_px_e8, "qty_e8": qty_e8,
        "mark_px_e8": mark_px_e8, "liq_px_e8": liq_px_e8, "tp_px_e8": tp_px_e8,
        "upnl_e8": upnl_e8,
    }
    if fee_in_e8 is not None:
        rec["fee_in_e8"] = fee_in_e8
    return rec


def _make_1m_timeline(n_bars: int, t0_ns: int, sym_mids: dict[str, list[int]],
                      bid_l1: dict[str, list[int]] | None = None,
                      ask_l1: dict[str, list[int]] | None = None) -> dict[str, Any]:
    return {
        "pulses": list(range(1, n_bars + 1)),
        "ts_ns": [t0_ns + i * ca.NS_PER_MIN for i in range(n_bars)],
        "mid_e8": sym_mids,
        "sigma_bps": {s: [20.0] * n_bars for s in sym_mids},
        "min_bid_l1_e8": bid_l1 or {s: [10_000 * ca.E8] * n_bars for s in sym_mids},
        "min_ask_l1_e8": ask_l1 or {s: [10_000 * ca.E8] * n_bars for s in sym_mids},
        "has_btc_price": "BTCUSDT" in sym_mids,
        "p_min": 1 if n_bars > 0 else 0,
        "p_max": n_bars,
    }


def _make_bb(sym: str, side: str, ts_ns: int, entry_px_e8: int, mark_px_e8: int,
             samples: list[dict[str, Any]], arm: str = "M1FortressV3", tier: str = "Tier100") -> dict[str, Any]:
    return {
        "event_type": "flight_blackbox_60s", "trigger": "near_liq_10pct",
        "ts_ns": ts_ns, "arm": arm, "tier": tier, "symbol": sym, "side": side,
        "entry_px_e8": entry_px_e8, "mark_px_e8": mark_px_e8, "samples": samples,
    }


class TestLabV43AntiLiqV2(unittest.TestCase):
    """Comprehensive black-box, exact-E8, anti-lookahead & red-team tests for V4.3 Lab V2."""

    def test_01_scar_lock_purged_rules_catalog_and_symbol_neutrality(self) -> None:
        self.assertEqual(len(ca.SCAR_LOCK_FORBIDDEN_RULES), 31)
        f13_purged = (
            "A24_DUAL_REL", "A24_STREAK_120M", "A24_AFTERSHOCK_6H_55",
            "CPE_BALLISTIC_SPEED", "CPE_OFI_FLOW",
            "SYS_BTC_4H_150", "SYS_BREADTH_4H_70", "SYS_PORT_STRESS_3X300", "SYS_COMBO_BREADTH_STRESS",
        )
        for tok in f13_purged + ("UNIT_PRUNE", "BLIND_STOP_200", "BLIND_STOP_300", "BLIND_STOP_500"):
            self.assertIn(tok, ca.SCAR_LOCK_FORBIDDEN_RULES)
        for rule in ca.SCAR_LOCK_FORBIDDEN_RULES:
            self.assertFalse(ca.assert_scar_lock_clean([rule]))
            self.assertFalse(ca.assert_scar_lock_clean([rule.lower()]))
            self.assertFalse(ca.assert_scar_lock_clean([f"TEST_{rule}"]))
            self.assertFalse(ca.assert_scar_lock_clean([f"{rule}_TEST"]))
            self.assertFalse(ca.assert_scar_lock_clean([f"OK+{rule}"]))
            with self.assertRaises(ValueError):
                ca.assert_scar_lock_clean([rule], raise_on_fail=True)

        self.assertEqual(ca.CLOSED_VARIANT_CATALOG, {
            "1A": ("A24_STREAK_60M", "SYM_DIR_DRIFT_6H_600"),
            "1B": ("CPE_L1_COLLAPSE", "CPE_COMBO_L1_FLOW", "CPE_DEAD_BOUNCE_945"),
            "1C": ("SYS_SIDE_HEAT_6PCT",),
        })
        all_v2 = [cid for grp in ca.CLOSED_VARIANT_CATALOG.values() for cid in grp]
        self.assertEqual(len(all_v2), 6)
        self.assertTrue(ca.assert_scar_lock_clean(all_v2, raise_on_fail=True))

        # Zero symbol names in catalog, frozen params, or rule-logic implementations.
        sym_pattern = re.compile(r"\b(EDEN|RIVER|BTC|ETH|SOL|FIL|ENA)(USDT)?\b|USDT")
        rule_objs: list[Any] = [
            ca.CLOSED_VARIANT_CATALOG, m1a.FROZEN_PARAMS_1A, m1b._FROZEN_PARAMS, m1c.FROZEN_PARAMS_1C,
        ]
        rule_fns = (
            m1a.simulate_a24_series, m1a.compute_sym_dir_drift_masks, m1a._is_masked, m1a._is_masked_dir,
            m1b.compute_causal_bounce_before_945, m1b.extract_bb_features, m1b.eval_cpe_rule,
            m1c.compute_arm_tier_side_heat_series, m1c.is_side_heat_triggered, m1c._should_block,
        )
        blob = json.dumps(rule_objs, sort_keys=True) + "\n" + "\n".join(inspect.getsource(fn) for fn in rule_fns)
        self.assertIsNone(sym_pattern.search(blob.upper()), "Symbol token found in catalog/rule logic")

        # Behavioral symbol neutrality: EDENUSDT vs arbitrary symbol produce identical masks and heat.
        mids_a = [100 * ca.E8] * 360 + [106 * ca.E8]
        d_eden = m1a.compute_sym_dir_drift_masks({"EDENUSDT": mids_a})["EDENUSDT"]
        d_xyz = m1a.compute_sym_dir_drift_masks({"XYZUSDT": mids_a})["XYZUSDT"]
        self.assertEqual(d_eden, d_xyz)

        # Purged variants rejected at runtime by 1A, 1B, and 1C evaluators.
        for bad_1a in ("A24_DUAL_REL", "A24_STREAK_120M", "A24_AFTERSHOCK_6H_55"):
            with self.assertRaises(ValueError):
                m1a.simulate_a24_series([50.0] * 10, bad_1a)
        for bad_1b in ("CPE_BALLISTIC_SPEED", "CPE_OFI_FLOW"):
            with self.assertRaises(ValueError):
                m1b.eval_cpe_rule(bad_1b, {"adverse_l1_collapse_ratio": 0.01})
        for bad_1c in ("SYS_BTC_4H_150", "SYS_BREADTH_4H_70", "SYS_PORT_STRESS_3X300", "SYS_COMBO_BREADTH_STRESS"):
            with self.assertRaises(ValueError):
                m1c._should_block(bad_1c, "M1FortressV3", "Tier100", "Short", 0, {})

    def test_02_a24_post_release_warmup_streak_and_zero_lookahead(self) -> None:
        self.assertEqual(ca.f32_round(71.9999999), 72.0)
        self.assertLess(ca.f32_round(71.99), 72.0)

        # Warmup n4 >= 120 and exact f32 boundary.
        s_warm = m1a.simulate_a24_series([100.0] * 120, "A24_STREAK_60M")
        self.assertFalse(any(s_warm[:119]))
        self.assertTrue(s_warm[119])
        self.assertTrue(m1a.simulate_a24_series([71.9999999] * 120, "A24_STREAK_60M")[119])
        self.assertFalse(any(m1a.simulate_a24_series([71.99] * 120, "A24_STREAK_60M")))

        # 60-bar streak release (at idx 369 = 310 + 59) vs BASE_A24_LIVE 1-bar release (at idx 310) + reset on 40.1.
        sig = [20.0] * 120 + [90.0] * 130 + [30.0] * 150
        s_base = m1a.simulate_a24_series(sig, "BASE_A24_LIVE")
        s_60 = m1a.simulate_a24_series(sig, "A24_STREAK_60M")
        self.assertTrue(s_base[240] and s_base[309] and not s_base[310])
        self.assertTrue(all(s_60[240:369]) and not s_60[369])

        prefix = [110.0] * 60 + [40.0] * 1 + [110.0] * 1 + [40.0] * 60 + [40.1] * 58
        s60_cont = m1a.simulate_a24_series(prefix + [40.0] * 5, "A24_STREAK_60M")
        self.assertTrue(s60_cont[179])
        self.assertFalse(s60_cont[180])

        s60_reset = m1a.simulate_a24_series(prefix + [40.1] + [40.0] * 65, "A24_STREAK_60M")
        self.assertTrue(all(s60_reset[179:240]))
        self.assertFalse(s60_reset[240])

        # Invalid/NaN/Inf/negative/overflow samples are ignored without mutating state.
        s_bad = m1a.simulate_a24_series([80.0] * 119 + [-5.0, float("nan"), float("inf"), 1e50, 80.0], "A24_STREAK_60M")
        self.assertFalse(any(s_bad[:-1]))
        self.assertTrue(s_bad[-1])

        # Anti-lookahead: mutating sigma at p >= trigger (idx >= 250) leaves entry at 250*NS_PER_MIN invariant.
        ts_list = [i * ca.NS_PER_MIN for i in range(300)]
        self.assertEqual(ca.strict_prev_idx(250 * ca.NS_PER_MIN, ts_list), 249)
        self.assertEqual(ca.strict_prev_idx(250 * ca.NS_PER_MIN + 1, ts_list), 250)
        trades = [_make_trade("M1FortressV3", "Tier100", 1, "ALPHAUSDT", "Long", 250 * ca.NS_PER_MIN, 250 * ca.NS_PER_MIN, 260 * ca.NS_PER_MIN, 100 * ca.E8, ca.E8, 0, ca.E8)]
        opens = [_make_open("M1FortressV3", "Tier100", "ALPHAUSDT", "Long", 250 * ca.NS_PER_MIN, 100 * ca.E8, ca.E8, 100 * ca.E8, 120 * ca.E8, 95 * ca.E8, 0)]
        for var in m1a.A24_SIM_VARIANTS:
            m_calm = {"ALPHAUSDT": m1a.simulate_a24_series([20.0] * 300, var)}
            m_spike = {"ALPHAUSDT": m1a.simulate_a24_series([20.0] * 250 + [500.0] * 50, var)}
            self.assertEqual(m1a._blocked_sets(trades, opens, m_calm, ts_list, False), m1a._blocked_sets(trades, opens, m_spike, ts_list, False))
            self.assertEqual(m1a._blocked_sets(trades, opens, m_calm, ts_list, False), (set(), set()))

            m_arm = {"ALPHAUSDT": m1a.simulate_a24_series([90.0] * 300, var)}
            m_drop = {"ALPHAUSDT": m1a.simulate_a24_series([90.0] * 250 + [0.0] * 50, var)}
            self.assertEqual(m1a._blocked_sets(trades, opens, m_arm, ts_list, False), m1a._blocked_sets(trades, opens, m_drop, ts_list, False))
            self.assertTrue(m1a._is_masked(250 * ca.NS_PER_MIN, "ALPHAUSDT", m_drop, ts_list))

    def test_03_sym_dir_drift_6h_600_integer_boundary_warmup_and_lookahead(self) -> None:
        base = 100 * ca.E8
        # Exact +600.0 bps -> blocks Short, allows Long.
        m_p600 = [base] * 360 + [106 * ca.E8]
        # +599.9999 bps (105.999999 * E8) and +599.999999 bps (106 * E8 - 1) -> allows both.
        m_p599 = [base] * 360 + [106 * ca.E8 - 100, 106 * ca.E8 - 1]
        # Exact -600.0 bps -> blocks Long, allows Short.
        m_m600 = [base] * 360 + [94 * ca.E8]
        # -599.9999 bps -> allows both.
        m_m599 = [base] * 360 + [94 * ca.E8 + 100, 94 * ca.E8 + 1]
        # Zero-bar gap inside 360-bar window: idx 10 is 0 -> blocked until idx 371 (360 valid bars post-gap).
        m_gap = [base] * 10 + [0] + [base] * 349 + [106 * ca.E8] + [base] * 9 + [106 * ca.E8, 106 * ca.E8]
        masks = m1a.compute_sym_dir_drift_masks({
            "P600": m_p600, "P599": m_p599, "M600": m_m600, "M599": m_m599, "GAP": m_gap,
            "WARM": [base] * 359 + [200 * ca.E8],
        })
        self.assertTrue(masks["P600"]["Short"][360])
        self.assertFalse(masks["P600"]["Long"][360])
        self.assertFalse(masks["P599"]["Short"][360] or masks["P599"]["Long"][360])
        self.assertFalse(masks["P599"]["Short"][361] or masks["P599"]["Long"][361])
        self.assertTrue(masks["M600"]["Long"][360])
        self.assertFalse(masks["M600"]["Short"][360])
        self.assertFalse(masks["M599"]["Long"][360] or masks["M599"]["Short"][360])
        self.assertFalse(masks["M599"]["Long"][361] or masks["M599"]["Short"][361])
        self.assertFalse(masks["WARM"]["Short"][359] or masks["WARM"]["Long"][359])
        self.assertFalse(masks["GAP"]["Short"][360])
        self.assertFalse(masks["GAP"]["Short"][370])  # m_prev at idx 10 is 0
        self.assertTrue(masks["GAP"]["Short"][371])   # 360 valid bars (idx 11..371)

        # Anti-lookahead: signal at 360 * NS_PER_MIN uses strict_prev_idx == 359 (NOT 360!).
        ts_list = [i * ca.NS_PER_MIN for i in range(400)]
        t_sig = 360 * ca.NS_PER_MIN
        m_no_drift = m1a.compute_sym_dir_drift_masks({"SYM": [base] * 360 + [200 * ca.E8] * 40})
        self.assertFalse(m1a._is_masked_dir(t_sig, "SYM", "Short", m_no_drift, ts_list))
        self.assertTrue(m1a._is_masked_dir(t_sig + 1, "SYM", "Short", m_no_drift, ts_list))

        # When index 360 IS >= +600 bps, signal at 361*NS_PER_MIN (strict_prev_idx==360) is blocked & invariant to p >= 361.
        t_sig_361 = 361 * ca.NS_PER_MIN
        seq_base = [base] * 360 + [106 * ca.E8] + [106 * ca.E8] * 39
        seq_mut = [base] * 360 + [106 * ca.E8] + [50 * ca.E8] * 39
        mk_a = m1a.compute_sym_dir_drift_masks({"SYM": seq_base})
        mk_b = m1a.compute_sym_dir_drift_masks({"SYM": seq_mut})
        tr = [_make_trade("M1FortressV3", "Tier100", 1, "SYM", "Short", t_sig_361, t_sig_361, t_sig_361 + ca.NS_PER_MIN, base, ca.E8, 0, ca.E8),
              _make_trade("M1FortressV3", "Tier100", 2, "SYM", "Long", t_sig_361, t_sig_361, t_sig_361 + ca.NS_PER_MIN, base, ca.E8, 0, ca.E8)]
        op = [_make_open("M1FortressV3", "Tier100", "SYM", "Short", t_sig_361, base, ca.E8, base, 120 * ca.E8, 95 * ca.E8, 0)]
        ba, bb = m1a._blocked_sets(tr, op, mk_a, ts_list, True), m1a._blocked_sets(tr, op, mk_b, ts_list, True)
        self.assertEqual(ba, bb)
        self.assertEqual(ba, ({("M1FortressV3", "Tier100", 1)}, {0}))

    def test_04_cpe_dead_bounce_945_prohibition_and_causal_reconstruction(self) -> None:
        # Prohibition Test A (Source & AST): mod_1b_cpe_1hz_e8.py must never reference best_recovery_after_500bp_bps.
        m1b_path = RESEARCH_DIR / "lab_v43_antiliq" / "mod_1b_cpe_1hz_e8.py"
        m1b_src = m1b_path.read_text(encoding="utf-8")
        self.assertNotIn("best_recovery_after_500bp_bps", m1b_src)
        tree = ast.parse(m1b_src)
        for node in ast.walk(tree):
            if isinstance(node, ast.Name):
                self.assertNotEqual(node.id, "best_recovery_after_500bp_bps")
            elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                self.assertNotIn("best_recovery_after_500bp_bps", node.value)

        # Prohibition Test B (Black-box invariance): different best_recovery_after_500bp_bps yield identical output.
        base_sec = 1_700_000_000
        def _run_with_fake_rec(val: float) -> dict[str, Any]:
            with tempfile.TemporaryDirectory() as td:
                vd = Path(td)
                (vd / "M1_FortressV3").mkdir(parents=True)
                tl_lines = [json.dumps({"pulse_seq": 3678 + i, "ts_ns": (base_sec + i * 60) * ca.NS_PER_SEC,
                                        "symbols": [{"symbol": "SYM", "close_mid_e8": 100 * ca.E8, "sigma_60s_bps": 20.0}]}) for i in range(15)]
                (vd / "market_1m.jsonl").write_text("\n".join(tl_lines) + "\n", encoding="utf-8")
                t_ent, t_trg = (base_sec + 60) * ca.NS_PER_SEC, (base_sec + 420) * ca.NS_PER_SEC
                tr = _make_trade("M1FortressV3", "Tier100", 1, "SYM", "Long", t_ent, t_ent, (base_sec + 600) * ca.NS_PER_SEC,
                                 100 * ca.E8, ca.E8, 20_000, -19 * ca.E8, "IsolatedLiquidation", 1944.5,
                                 extra={"best_recovery_after_500bp_bps": val})
                (vd / "M1_FortressV3" / "trades.jsonl").write_text(json.dumps(tr) + "\n", encoding="utf-8")
                (vd / "latest_state.json").write_text(json.dumps({"open_positions": []}), encoding="utf-8")
                s_trig = t_trg // ca.NS_PER_SEC
                sams = [{"sec_epoch": s_trig - 59 + i, "mid_e8": int((94.0 - i * 0.05) * ca.E8),
                         "bid_l1_e8": (10 * ca.E8 if i < 59 else ca.E8), "ask_l1_e8": 10 * ca.E8,
                         "buy_vol_1s_e8": ca.E8, "sell_vol_1s_e8": 5 * ca.E8} for i in range(60)]
                bb = _make_bb("SYM", "Long", t_trg, 100 * ca.E8, int(90.55 * ca.E8), sams)
                (vd / "M1_FortressV3" / "events.jsonl").write_text(json.dumps(bb) + "\n", encoding="utf-8")
                return m1b.run_lab_1b(vd, REPO_ROOT)

        r_zero, r_huge = _run_with_fake_rec(0.0), _run_with_fake_rec(9999.0)
        self.assertEqual(r_zero["rules"]["CPE_DEAD_BOUNCE_945"], r_huge["rules"]["CPE_DEAD_BOUNCE_945"])
        self.assertEqual(r_zero["dead_bounce_sensitivity_k0"], r_huge["dead_bounce_sensitivity_k0"])
        self.assertEqual(r_zero["deciles_k0"], r_huge["deciles_k0"])

        # Causal bounce reconstruction: straight cliff vs +150 bps bounce + anti-lookahead.
        t_ent_ns = base_sec * ca.NS_PER_SEC
        t_trg_ns = (base_sec + 300) * ca.NS_PER_SEC
        ts_1m = [(base_sec + i * 60) * ca.NS_PER_SEC for i in range(10)]
        # Cliff Long: 100 -> 97 -> 95 (-500) -> 94 (-600) -> 93 (-700) on 1m (t=0..240), then 93 -> 90.55 (-945) on 1s (t=241..300).
        mids_cliff_l = [100 * ca.E8, 97 * ca.E8, 95 * ca.E8, 94 * ca.E8, 93 * ca.E8] + [90 * ca.E8] * 5
        sams_cliff_l = [{"sec_epoch": (base_sec + 241 + i), "mid_e8": int((93.0 - i * (2.45 / 59.0)) * ca.E8),
                         "bid_l1_e8": 10 * ca.E8 if i < 59 else ca.E8, "ask_l1_e8": 10 * ca.E8,
                         "buy_vol_1s_e8": ca.E8, "sell_vol_1s_e8": ca.E8} for i in range(60)]
        f_cliff = m1b.extract_bb_features(sams_cliff_l, "Long", t_trg_ns, 100 * ca.E8, t_ent_ns, mids_cliff_l, ts_1m)
        self.assertTrue(f_cliff["crossed_500_causally"])
        self.assertEqual(f_cliff["max_bounce_before_945_bps"], 0.0)
        self.assertLessEqual(f_cliff["adverse_l1_collapse_ratio"], 0.15)
        self.assertTrue(m1b.eval_cpe_rule("CPE_DEAD_BOUNCE_945", f_cliff))

        # OFI-branch triggers CPE_DEAD_BOUNCE_945 even when L1 > 0.15; fails if OFI < 0.20 and L1 > 0.15.
        self.assertTrue(m1b.eval_cpe_rule("CPE_DEAD_BOUNCE_945", {
            "max_bounce_before_945_bps": 120.0, "adverse_l1_collapse_ratio": 0.50,
            "adverse_ofi_30s": 0.20, "adverse_ofi_15s": 0.20,
        }))
        self.assertFalse(m1b.eval_cpe_rule("CPE_DEAD_BOUNCE_945", {
            "max_bounce_before_945_bps": 120.0, "adverse_l1_collapse_ratio": 0.1501,
            "adverse_ofi_30s": 0.25, "adverse_ofi_15s": 0.1999,
        }))

        # Prior +150 bps bounce (-600 -> -450 -> -945) before t_trigger suppresses CPE_DEAD_BOUNCE_945.
        mids_bounce_l = [100 * ca.E8, 94 * ca.E8, 95_500_000 * 100, 93 * ca.E8, 93 * ca.E8] + [100 * ca.E8] * 5
        f_bounce = m1b.extract_bb_features(sams_cliff_l, "Long", t_trg_ns, 100 * ca.E8, t_ent_ns, mids_bounce_l, ts_1m)
        self.assertTrue(f_bounce["crossed_500_causally"])
        self.assertAlmostEqual(f_bounce["max_bounce_before_945_bps"], 150.0, places=4)
        self.assertFalse(m1b.eval_cpe_rule("CPE_DEAD_BOUNCE_945", f_bounce))

        # Inverse Short prior +150 bps bounce inside 1s ring: 106 -> 104.5 -> 109.45.
        sams_b_s = [
            {"sec_epoch": base_sec + 298, "mid_e8": 106 * ca.E8, "bid_l1_e8": 10 * ca.E8, "ask_l1_e8": 10 * ca.E8, "buy_vol_1s_e8": ca.E8, "sell_vol_1s_e8": ca.E8},
            {"sec_epoch": base_sec + 299, "mid_e8": 104_500_000 * 100, "bid_l1_e8": 10 * ca.E8, "ask_l1_e8": 10 * ca.E8, "buy_vol_1s_e8": ca.E8, "sell_vol_1s_e8": ca.E8},
            {"sec_epoch": base_sec + 300, "mid_e8": 109_450_000 * 100, "bid_l1_e8": 10 * ca.E8, "ask_l1_e8": ca.E8, "buy_vol_1s_e8": ca.E8, "sell_vol_1s_e8": ca.E8},
        ]
        f_b_s = m1b.extract_bb_features(sams_b_s, "Short", t_trg_ns, 100 * ca.E8, t_ent_ns)
        self.assertAlmostEqual(f_b_s["max_bounce_before_945_bps"], 150.0, places=4)
        self.assertFalse(m1b.eval_cpe_rule("CPE_DEAD_BOUNCE_945", f_b_s))

        # Anti-lookahead: mutating 1m bars >= t_trigger AND adding 1s samples > t_trigger produces ZERO change.
        mids_fut = mids_cliff_l[:5] + [200 * ca.E8] * 5
        sams_fut = sams_cliff_l + [{"sec_epoch": (t_trg_ns // ca.NS_PER_SEC) + 1, "mid_e8": 200 * ca.E8,
                                    "bid_l1_e8": 1, "ask_l1_e8": 1, "buy_vol_1s_e8": 99 * ca.E8, "sell_vol_1s_e8": 0}]
        f_mut = m1b.extract_bb_features(sams_fut, "Long", t_trg_ns, 100 * ca.E8, t_ent_ns, mids_fut, ts_1m)
        self.assertEqual(f_cliff["future_samples_dropped"], 0)
        self.assertGreater(f_mut["future_samples_dropped"], 0)
        for k in m1b.METRICS_K0 + ("crossed_500_causally", "n_valid_samples"):
            self.assertEqual(f_cliff[k], f_mut[k])

        # With empty 1s samples, mutating 1m bar AT or AFTER t_trigger also yields zero change.
        b_clean, _ = m1b.compute_causal_bounce_before_945("Long", 100 * ca.E8, t_ent_ns, t_trg_ns, [], mids_cliff_l[:5] + [90 * ca.E8] * 5, ts_1m)
        b_mut, _ = m1b.compute_causal_bounce_before_945("Long", 100 * ca.E8, t_ent_ns, t_trg_ns, [], mids_cliff_l[:5] + [200 * ca.E8] * 5, ts_1m)
        self.assertEqual(b_clean, b_mut)

    def test_05_1b_e8_conservation_censoring_realized_vs_mtm_and_dedup(self) -> None:
        self.assertEqual((ca.div_trunc(-7, 2), ca.div_trunc(7, -2), ca.div_trunc(-7, -2)), (-3, -3, 3))
        with self.assertRaises(ZeroDivisionError):
            ca.div_trunc(1, 0)

        for side in ("Long", "Short"):
            nets = {fn: ca.compute_early_close_e8(side, 12_345_678_9, 100 * ca.E8, 109_445_000 * 100, 250_000, 17_500, ca.FRICTION_BPS_X10[fn])["net_e8"]
                    for fn in ("maker_0", "taker_0", "taker_5", "taker_10")}
            self.assertGreater(nets["maker_0"], nets["taker_0"])
            self.assertGreater(nets["taker_0"], nets["taker_5"])
            self.assertGreater(nets["taker_5"], nets["taker_10"])

        ts = 1_700_000_000 * ca.NS_PER_SEC
        sam = [{"sec_epoch": ts // ca.NS_PER_SEC, "mid_e8": 100 * ca.E8, "bid_l1_e8": ca.E8, "ask_l1_e8": ca.E8, "buy_vol_1s_e8": ca.E8, "sell_vol_1s_e8": ca.E8}]
        tl_s = _make_1m_timeline(1, ts, {"SYM": [100 * ca.E8]})
        op_s = _make_open("M1FortressV3", "Tier100", "SYM", "Short", ts - 100 * ca.NS_PER_SEC, 100 * ca.E8, ca.E8, 109_445_000 * 100, 119_445_000 * 100, 98 * ca.E8, -944_520_000)
        op_l = _make_open("M1FortressV3", "Tier100", "SYM", "Long", ts - 100 * ca.NS_PER_SEC, 100 * ca.E8, ca.E8, 90_555_000 * 100, 80_555_000 * 100, 102 * ca.E8, -944_520_000)
        rec_os = m1b._build_record(_make_bb("SYM", "Short", ts, 100 * ca.E8, 109_445_000 * 100, sam), None, op_s, 0, True, tl_s)
        rec_ol = m1b._build_record(_make_bb("SYM", "Long", ts, 100 * ca.E8, 90_555_000 * 100, sam), None, op_l, 1, True, tl_s)
        for rec in (rec_os, rec_ol):
            self.assertLessEqual(rec["cens"]["scen_opt"], rec["cens"]["scen_neu"])
            self.assertLessEqual(rec["cens"]["scen_neu"], rec["cens"]["scen_pes"])
            for fr in ("taker_0", "taker_5", "taker_10"):
                d = rec["deltas_e8"][fr]
                self.assertGreaterEqual(d["opt"], d["neu"])
                self.assertGreaterEqual(d["neu"], d["pes"])

        # Mixed closed (2 liq + 1 tp) + 1 censored open -> bounds [50.0, 75.0], lo <= resolved <= hi, realized vs MTM.
        t1 = _make_trade("M1FortressV3", "Tier100", 1, "SYM", "Short", ts - 200 * ca.NS_PER_SEC, ts - 200 * ca.NS_PER_SEC, ts + 200 * ca.NS_PER_SEC, 100 * ca.E8, ca.E8, 20_000, -19 * ca.E8, "IsolatedLiquidation", 1944.5)
        t2 = _make_trade("M1FortressV3", "Tier100", 2, "SYM", "Short", ts - 200 * ca.NS_PER_SEC, ts - 200 * ca.NS_PER_SEC, ts + 200 * ca.NS_PER_SEC, 100 * ca.E8, ca.E8, 20_000, -19 * ca.E8, "IsolatedLiquidation", 1944.5)
        tp = _make_trade("M1FortressV3", "Tier100", 3, "SYM", "Short", ts - 200 * ca.NS_PER_SEC, ts - 200 * ca.NS_PER_SEC, ts + 200 * ca.NS_PER_SEC, 100 * ca.E8, ca.E8, 20_000, 2 * ca.E8, "TakeProfitSv", 950.0)
        recs = [m1b._build_record(_make_bb("SYM", "Short", ts, 100 * ca.E8, 109_445_000 * 100, sam), t, None, None, True, tl_s) for t in (t1, t2, tp)] + [rec_os]
        ev = m1b._eval_dataset(recs, "BLIND_PE_945")
        self.assertEqual(ev["max_abs_drift_e8"], 0)
        self.assertEqual(ev["p_liq_bounds_pct"], [50.0, 75.0])
        self.assertTrue(50.0 <= ev["p_liq_resolved_pct"] <= 75.0)
        self.assertGreaterEqual(ev["delta_opt_e8"], ev["delta_neu_e8"])
        self.assertGreaterEqual(ev["delta_neu_e8"], ev["delta_pes_e8"])
        self.assertGreater(ev["friction"]["taker_0"]["delta_neu_e8"], ev["friction"]["taker_5"]["delta_neu_e8"])
        self.assertGreater(ev["friction"]["taker_5"]["delta_neu_e8"], ev["friction"]["taker_10"]["delta_neu_e8"])
        self.assertEqual(ev["delta_realized_e8"] - ev["delta_neu_e8"], rec_os["cens"]["scen_neu"])

        # 1-exit-per-position dedup (2 blackboxes > 5 min apart for same trade and same open position).
        with tempfile.TemporaryDirectory() as td:
            vd = Path(td)
            (vd / "M1_FortressV3").mkdir(parents=True)
            tl_lines = [json.dumps({"pulse_seq": 3678 + i, "ts_ns": (ts // ca.NS_PER_SEC + i * 60) * ca.NS_PER_SEC,
                                    "symbols": [{"symbol": "SYM", "close_mid_e8": 100 * ca.E8, "sigma_60s_bps": 20.0}]}) for i in range(25)]
            (vd / "market_1m.jsonl").write_text("\n".join(tl_lines) + "\n", encoding="utf-8")
            tr_d = _make_trade("M1FortressV3", "Tier100", 101, "SYM", "Short", ts + 60 * ca.NS_PER_SEC, ts + 60 * ca.NS_PER_SEC, ts + 1200 * ca.NS_PER_SEC, 100 * ca.E8, ca.E8, 20_000, -19 * ca.E8, "IsolatedLiquidation", 1944.5)
            op_d = _make_open("M1FortressV3", "Tier100", "SYM2", "Short", ts + 120 * ca.NS_PER_SEC, 100 * ca.E8, ca.E8, 109_445_000 * 100, 119_445_000 * 100, 98 * ca.E8, -944_520_000)
            (vd / "M1_FortressV3" / "trades.jsonl").write_text(json.dumps(tr_d) + "\n", encoding="utf-8")
            (vd / "latest_state.json").write_text(json.dumps({"open_positions": [op_d]}), encoding="utf-8")
            bbs = [_make_bb("SYM", "Short", ts + 360 * ca.NS_PER_SEC, 100 * ca.E8, 109_445_000 * 100, sam),
                   _make_bb("SYM", "Short", ts + 720 * ca.NS_PER_SEC, 100 * ca.E8, 110_000_000 * 100, sam),
                   _make_bb("SYM2", "Short", ts + 420 * ca.NS_PER_SEC, 100 * ca.E8, 109_445_000 * 100, sam),
                   _make_bb("SYM2", "Short", ts + 780 * ca.NS_PER_SEC, 100 * ca.E8, 111_000_000 * 100, sam)]
            (vd / "M1_FortressV3" / "events.jsonl").write_text("\n".join(json.dumps(b) for b in bbs) + "\n", encoding="utf-8")
            r1b = m1b.run_lab_1b(vd, REPO_ROOT)
            self.assertEqual(r1b["max_abs_drift_e8"], 0)
            self.assertEqual(r1b["rules"]["BLIND_PE_945"]["f3_native"]["triggered"], 2)
            self.assertEqual(r1b["rules"]["BLIND_PE_945"]["f3_tier_expanded"]["triggered"], 2)
            self.assertEqual(r1b["rules"]["BLIND_PE_945"]["triggered_f3_trade_deltas_e8"]["M1FortressV3|Tier100|101"]["ts_ns"], bbs[0]["ts_ns"])
            self.assertEqual(r1b["rules"]["BLIND_PE_945"]["triggered_f3_open_deltas_e8"]["0"]["ts_ns"], bbs[2]["ts_ns"])

    def test_06_sys_side_heat_6pct_integer_boundary_asymmetry_release_and_lookahead(self) -> None:
        # Exact integer predicate: -6.0000% of 100*E8 vs -5.9999%.
        self.assertTrue(m1c.is_side_heat_triggered(-6 * ca.E8, 100 * ca.E8))
        self.assertFalse(m1c.is_side_heat_triggered(-6 * ca.E8 + 100, 100 * ca.E8))
        self.assertFalse(m1c.is_side_heat_triggered(-6 * ca.E8 + 1, 100 * ca.E8))
        self.assertTrue(m1c.is_side_heat_triggered(-1, 0))
        self.assertFalse(m1c.is_side_heat_triggered(0, 0))

        t0 = 1_700_000_000 * ca.NS_PER_SEC
        # Bar 1: open Long @ 100*E8. Bar 2: 94*E8 (-6.0000%). Bar 3: 94*E8+100 (-5.9999%). Bar 4: 94.5*E8. Bar 5: trade closes +100*E8 -> OpWallet=200*E8!
        # Bar 6: open Long2 @ 100*E8, drops to 89*E8 (-11*E8 = -5.5% of 200*E8 -> allowed), Bar 8: 88*E8 (-12*E8 = -6.0% of 200*E8 -> blocked!).
        mids = [
            100 * ca.E8, 100 * ca.E8, 94 * ca.E8, 94 * ca.E8 + 100, 94_500_000 * 100,
            100 * ca.E8, 100 * ca.E8, 89 * ca.E8, 88 * ca.E8, 100 * ca.E8,
        ]
        tl = _make_1m_timeline(10, t0, {"SYM": mids})
        ts_ns = tl["ts_ns"]
        # Active trades creating side uPnL and realized wallet evolution:
        tr_pos1 = _make_trade("M1FortressV3", "Tier100", 1, "SYM", "Long", ts_ns[1], ts_ns[1], ts_ns[5], 100 * ca.E8, ca.E8, 0, 100 * ca.E8)
        tr_pos2 = _make_trade("M1FortressV3", "Tier100", 2, "SYM", "Long", ts_ns[6], ts_ns[6], ts_ns[9], 100 * ca.E8, ca.E8, 0, 0)
        heat = m1c.compute_arm_tier_side_heat_series([tr_pos1, tr_pos2], [], tl)

        # Next-bar blocking at Bar 3 (strict_prev_idx == 2): Long blocked, Short allowed!
        cand_bar3_l = _make_trade("M1FortressV3", "Tier100", 10, "SYM", "Long", ts_ns[3], ts_ns[3], ts_ns[4], 100 * ca.E8, ca.E8, 0, 0)
        cand_bar3_s = _make_trade("M1FortressV3", "Tier100", 11, "SYM", "Short", ts_ns[3], ts_ns[3], ts_ns[4], 100 * ca.E8, ca.E8, 0, 0)
        # Next-bar after -5.9999% (Bar 4, idx 3): Long allowed!
        cand_bar4_l = _make_trade("M1FortressV3", "Tier100", 12, "SYM", "Long", ts_ns[4], ts_ns[4], ts_ns[5], 100 * ca.E8, ca.E8, 0, 0)
        # Next-bar after Bar 7 (-11*E8 on 200*E8 wallet -> idx 7): Long allowed!
        cand_bar8_l = _make_trade("M1FortressV3", "Tier100", 13, "SYM", "Long", ts_ns[8], ts_ns[8], ts_ns[9], 100 * ca.E8, ca.E8, 0, 0)
        # Next-bar after Bar 8 (-12*E8 on 200*E8 wallet -> idx 8): Long blocked, Short allowed!
        cand_bar9_l = _make_trade("M1FortressV3", "Tier100", 14, "SYM", "Long", ts_ns[9], ts_ns[9], ts_ns[9] + ca.NS_PER_MIN, 100 * ca.E8, ca.E8, 0, 0)
        cand_bar9_s = _make_trade("M1FortressV3", "Tier100", 15, "SYM", "Short", ts_ns[9], ts_ns[9], ts_ns[9] + ca.NS_PER_MIN, 100 * ca.E8, ca.E8, 0, 0)

        blk_t, _ = m1c._blocked_sets("SYS_SIDE_HEAT_6PCT", [cand_bar3_l, cand_bar3_s, cand_bar4_l, cand_bar8_l, cand_bar9_l, cand_bar9_s], [], ts_ns, heat)
        self.assertEqual(blk_t, {("M1FortressV3", "Tier100", 10), ("M1FortressV3", "Tier100", 14)})

        # Auto-release check: after recovery at Bar 4 (-5.5% uPnL), Bar 5 allows Long.
        mids_rec = [100 * ca.E8, 100 * ca.E8, 94 * ca.E8, 94 * ca.E8, 94_500_000 * 100, 100 * ca.E8]
        tl_rec = _make_1m_timeline(6, t0, {"SYM": mids_rec})
        heat_rec = m1c.compute_arm_tier_side_heat_series([_make_trade("M1FortressV3", "Tier100", 1, "SYM", "Long", tl_rec["ts_ns"][1], tl_rec["ts_ns"][1], tl_rec["ts_ns"][5], 100 * ca.E8, ca.E8, 0, 0)], [], tl_rec)
        self.assertTrue(m1c._should_block("SYS_SIDE_HEAT_6PCT", "M1FortressV3", "Tier100", "Long", 2, heat_rec))
        self.assertFalse(m1c._should_block("SYS_SIDE_HEAT_6PCT", "M1FortressV3", "Tier100", "Long", 4, heat_rec))

        # Realized loss (-50*E8) lowers OpWallet to 50*E8 so -3*E8 (-6.0% of 50*E8) triggers.
        tl_loss = _make_1m_timeline(5, t0, {"SYM": [100 * ca.E8, 100 * ca.E8, 97 * ca.E8, 100 * ca.E8, 100 * ca.E8]})
        t_loss = _make_trade("M1FortressV3", "Tier100", 20, "SYM", "Short", tl_loss["ts_ns"][0], tl_loss["ts_ns"][0], tl_loss["ts_ns"][1], 100 * ca.E8, ca.E8, 0, -50 * ca.E8)
        t_open_l = _make_trade("M1FortressV3", "Tier100", 21, "SYM", "Long", tl_loss["ts_ns"][1], tl_loss["ts_ns"][1], tl_loss["ts_ns"][4], 100 * ca.E8, ca.E8, 0, 0)
        heat_loss = m1c.compute_arm_tier_side_heat_series([t_loss, t_open_l], [], tl_loss)
        self.assertEqual(heat_loss[("M1FortressV3", "Tier100")]["op_wallet_e8"][2], 50 * ca.E8)
        self.assertTrue(m1c._should_block("SYS_SIDE_HEAT_6PCT", "M1FortressV3", "Tier100", "Long", 2, heat_loss))
        self.assertFalse(m1c._should_block("SYS_SIDE_HEAT_6PCT", "M1FortressV3", "Tier100", "Short", 2, heat_loss))

        # Anti-lookahead: mutating prices/trades at p >= trigger (idx >= 5 for trigger at ts_ns[5]) causes ZERO change.
        tl_mut = _make_1m_timeline(10, t0, {"SYM": mids[:5] + [1 * ca.E8] * 5})
        tr_mut = [_make_trade("M1FortressV3", "Tier100", 1, "SYM", "Long", ts_ns[1], ts_ns[1], ts_ns[7], 100 * ca.E8, ca.E8, 0, -90 * ca.E8),
                  _make_trade("M1FortressV3", "Tier100", 99, "SYM", "Long", ts_ns[5], ts_ns[5], ts_ns[8], 100 * ca.E8, 10 * ca.E8, 0, -90 * ca.E8)]
        heat_mut = m1c.compute_arm_tier_side_heat_series(tr_mut, [], tl_mut)
        probe_trades = [cand_bar3_l, cand_bar3_s, cand_bar4_l,
                        _make_trade("M1FortressV3", "Tier100", 16, "SYM", "Long", ts_ns[5], ts_ns[5], ts_ns[6], 100 * ca.E8, ca.E8, 0, 0)]
        self.assertEqual(m1c._blocked_sets("SYS_SIDE_HEAT_6PCT", probe_trades, [], ts_ns, heat),
                         m1c._blocked_sets("SYS_SIDE_HEAT_6PCT", probe_trades, [], ts_ns, heat_mut))

    def test_07_h43_09_synthetic_realism_gate(self) -> None:
        t0 = 1_700_000_000 * ca.NS_PER_SEC
        # Exact nanosecond hold boundaries: 999_999_999 excluded <1s; 1_000_000_000 kept. Same for <2s, <5s.
        tr_h = [
            _make_trade("M1FortressV3", "Tier100", 1, "SYM", "Long", t0, t0, t0 + 999_999_999, 100 * ca.E8, ca.E8, 0, 5 * ca.E8),
            _make_trade("M1FortressV3", "Tier100", 2, "SYM", "Long", t0, t0, t0 + 1_000_000_000, 100 * ca.E8, ca.E8, 0, 4 * ca.E8),
            _make_trade("M1FortressV3", "Tier100", 3, "SYM", "Long", t0, t0, t0 + 1_999_999_999, 100 * ca.E8, ca.E8, 0, 3 * ca.E8),
            _make_trade("M1FortressV3", "Tier100", 4, "SYM", "Long", t0, t0, t0 + 2_000_000_000, 100 * ca.E8, ca.E8, 0, 6 * ca.E8),
            _make_trade("M1FortressV3", "Tier100", 5, "SYM", "Long", t0, t0, t0 + 4_999_999_999, 100 * ca.E8, ca.E8, 0, 2 * ca.E8),
            _make_trade("M1FortressV3", "Tier100", 6, "SYM", "Long", t0, t0, t0 + 5_000_000_000, 100 * ca.E8, ca.E8, 0, 1 * ca.E8),
        ]
        op_h = [_make_open("M1FortressV3", "Tier100", "SYM", "Long", t0, 100 * ca.E8, ca.E8, 100 * ca.E8, 80 * ca.E8, 110 * ca.E8, 2 * ca.E8)]
        hd = mh43.compute_hold_decomposition(tr_h, op_h)
        self.assertEqual(hd["max_abs_drift_e8"], 0)
        self.assertEqual(hd["lt_1s"]["excluded_cnt"], 1)
        self.assertEqual(hd["lt_1s"]["remaining_trades_cnt"], 5)
        self.assertEqual(hd["lt_1s"]["remaining_realized_e8"], 16 * ca.E8)
        self.assertEqual(hd["lt_1s"]["remaining_mtm_e8"], 18 * ca.E8)
        self.assertEqual(hd["lt_2s"]["excluded_cnt"], 3)
        self.assertEqual(hd["lt_2s"]["remaining_trades_cnt"], 3)
        self.assertEqual(hd["lt_5s"]["excluded_cnt"], 5)
        self.assertEqual(hd["lt_5s"]["remaining_trades_cnt"], 1)

        # L1 audit: clip > L1, fallback idx-1 when l1==0, missing l1, pro_rata_l1_cap, excess_slip_5bps, ex_1s_and_excess_slip_5bps.
        tl = _make_1m_timeline(
            4, t0, {"SYM": [100 * ca.E8] * 4},
            bid_l1={"SYM": [0, 50 * ca.E8, 0, 200 * ca.E8]},
            ask_l1={"SYM": [0, 50 * ca.E8, 50 * ca.E8, 200 * ca.E8]},
        )
        tr_l1 = [
            # idx=2 has bid_l1=0 -> falls back to idx=1 (50*E8); clip=100*E8 > 50*E8; hold=2s (>=1s).
            _make_trade("M1FortressV3", "Tier100", 1, "SYM", "Long", tl["ts_ns"][2], tl["ts_ns"][2], tl["ts_ns"][2] + 2 * ca.NS_PER_SEC, 100 * ca.E8, ca.E8, 0, 10 * ca.E8),
            # idx=0 has bid_l1=0 and no idx-1 -> missing L1; hold=0.5s (<1s).
            _make_trade("M1FortressV3", "Tier100", 2, "SYM", "Long", tl["ts_ns"][0], tl["ts_ns"][0], tl["ts_ns"][0] + 500_000_000, 100 * ca.E8, ca.E8, 0, 4 * ca.E8),
            # idx=3 has ask_l1=200*E8 >= clip=100*E8; hold=2s (>=1s).
            _make_trade("M1FortressV3", "Tier100", 3, "SYM", "Short", tl["ts_ns"][3], tl["ts_ns"][3], tl["ts_ns"][3] + 2 * ca.NS_PER_SEC, 100 * ca.E8, ca.E8, 0, 6 * ca.E8),
        ]
        l1 = mh43.compute_l1_liquidity_audit(tr_l1, op_h, tl)
        self.assertEqual(l1["max_abs_drift_e8"], 0)
        self.assertEqual(l1["valid_l1_cnt"], 2)
        self.assertEqual(l1["l1_zero_or_missing_cnt"], 1)
        self.assertEqual(l1["clip_gt_l1_cnt"], 1)
        self.assertEqual(l1["pro_rata_l1_cap_realized_e8"], 5 * ca.E8 + 4 * ca.E8 + 6 * ca.E8)
        exp_slip_1 = 10 * ca.E8 - ca.div_trunc((100 * ca.E8 - 50 * ca.E8) * 5, 10_000)
        self.assertEqual(l1["excess_slip_5bps_realized_e8"], exp_slip_1 + 4 * ca.E8 + 6 * ca.E8)
        self.assertEqual(l1["ex_1s_remaining_cnt"], 2)
        self.assertEqual(l1["ex_1s_and_excess_slip_5bps_realized_e8"], exp_slip_1 + 6 * ca.E8)
        self.assertEqual(l1["ex_1s_and_excess_slip_5bps_mtm_e8"], exp_slip_1 + 6 * ca.E8 + 2 * ca.E8)

        # All 3 provisional verdict branches with final_decision_deferred_to_168h == True.
        v_pass = mh43.decide_h43_09_provisional_verdict(
            {"lt_1s": {"remaining_mtm_usd": 100.0, "excluded_pct": 5.0}},
            {"lt_1s": {"remaining_mtm_usd": 50.0}},
            {"ex_1s_and_excess_slip_5bps_mtm_usd": 40.0, "pct_clip_gt_l1": 20.0},
        )
        v_bord = mh43.decide_h43_09_provisional_verdict(
            {"lt_1s": {"remaining_mtm_usd": 100.0, "excluded_pct": 12.0}},
            {"lt_1s": {"remaining_mtm_usd": 50.0}},
            {"ex_1s_and_excess_slip_5bps_mtm_usd": 40.0, "pct_clip_gt_l1": 20.0},
        )
        v_crit1 = mh43.decide_h43_09_provisional_verdict(
            {"lt_1s": {"remaining_mtm_usd": 0.0, "excluded_pct": 5.0}},
            {"lt_1s": {"remaining_mtm_usd": -1.0}},
            {"ex_1s_and_excess_slip_5bps_mtm_usd": 40.0, "pct_clip_gt_l1": 20.0},
        )
        v_crit2 = mh43.decide_h43_09_provisional_verdict(
            {"lt_1s": {"remaining_mtm_usd": 100.0, "excluded_pct": 25.0}},
            {"lt_1s": {"remaining_mtm_usd": 50.0}},
            {"ex_1s_and_excess_slip_5bps_mtm_usd": 40.0, "pct_clip_gt_l1": 20.0},
        )
        self.assertEqual(v_pass["verdict"], "PASS_PROVISIONAL")
        self.assertEqual(v_bord["verdict"], "BORDERLINE_WAIT_168H")
        self.assertEqual(v_crit1["verdict"], "CRITICAL_RED_FLAG")
        self.assertEqual(v_crit2["verdict"], "CRITICAL_RED_FLAG")
        for v in (v_pass, v_bord, v_crit1, v_crit2):
            self.assertTrue(v["final_decision_deferred_to_168h"])

    def test_08_1d_tp_sac_4pct_exclusion_combos_and_holm_bonferroni(self) -> None:
        # Exact Holm-Bonferroni critical z values for 388, 391, 397 (alpha=0.01 and 0.05).
        self.assertEqual((ca.holm_bonferroni_t_crit(388, 0.01), ca.holm_bonferroni_t_crit(388, 0.05)), (4.2079, 3.8286))
        self.assertEqual((ca.holm_bonferroni_t_crit(391, 0.01), ca.holm_bonferroni_t_crit(391, 0.05)), (4.2097, 3.8305))
        self.assertEqual((ca.holm_bonferroni_t_crit(397, 0.01), ca.holm_bonferroni_t_crit(397, 0.05)), (4.2131, 3.8343))

        t0 = 1_700_000_000 * ca.NS_PER_SEC
        with tempfile.TemporaryDirectory() as td:
            vd = Path(td)
            (vd / "M1_FortressV3").mkdir(parents=True)
            with (vd / "market_1m.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
                for p in range(1, 101):
                    fh.write(json.dumps({"pulse_seq": p, "ts_ns": t0 + p * ca.NS_PER_MIN,
                                         "symbols": [{"symbol": "RIVERUSDT", "close_mid_e8": 100 * ca.E8, "sigma_60s_bps": 20.0}]}) + "\n")
            # 10_000 TakeProfitSv trades (+0.5*E8 each) + 3 IsolatedLiquidation trades -> exact 4.01%, 3.00%, 1.00%.
            tp_net, liq1_net, liq2_net, liq3_net = ca.E8 // 2, -500 * ca.E8, -300 * ca.E8, -300 * ca.E8
            with (vd / "M1_FortressV3" / "trades.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
                for tid in range(1, 10_001):
                    fh.write(json.dumps(_make_trade("M1FortressV3", "Tier100", tid, "RIVERUSDT", "Long", t0 + 10 * ca.NS_PER_MIN, t0 + 10 * ca.NS_PER_MIN, t0 + 20 * ca.NS_PER_MIN, 100 * ca.E8, ca.E8, 0, tp_net, "TakeProfitSv")) + "\n")
                fh.write(json.dumps(_make_trade("M1FortressV3", "Tier100", 20001, "EDENUSDT", "Short", t0 + 10 * ca.NS_PER_MIN, t0 + 10 * ca.NS_PER_MIN, t0 + 20 * ca.NS_PER_MIN, 100 * ca.E8, ca.E8, 0, liq1_net, "IsolatedLiquidation")) + "\n")
                fh.write(json.dumps(_make_trade("M1FortressV3", "Tier100", 20002, "RIVERUSDT", "Short", t0 + 10 * ca.NS_PER_MIN, t0 + 10 * ca.NS_PER_MIN, t0 + 20 * ca.NS_PER_MIN, 100 * ca.E8, ca.E8, 0, liq2_net, "IsolatedLiquidation")) + "\n")
                fh.write(json.dumps(_make_trade("M1FortressV3", "Tier100", 20003, "RIVERUSDT", "Long", t0 + 10 * ca.NS_PER_MIN, t0 + 10 * ca.NS_PER_MIN, t0 + 20 * ca.NS_PER_MIN, 100 * ca.E8, ca.E8, 0, liq3_net, "IsolatedLiquidation")) + "\n")
            (vd / "latest_state.json").write_text(json.dumps({"run_id": "syn1d", "open_positions": []}), encoding="utf-8")

            def _rec_1b(tid: int, d_e8: int) -> dict[str, Any]:
                d = {f: {"neu": d_e8, "pes": d_e8, "opt": d_e8} for f in ("taker_0", "taker_5", "taker_10")}
                return {"arm": "M1FortressV3", "tier": "Tier100", "trade_id": tid, "deltas_e8": d, "early_net_e8": {f: d_e8 for f in d}}

            # Case A: 1A has tp_sac_pct=4.01% (mtm>0) & 1B has tp_sac_pct=1.0% (mtm>0) -> 1A excluded, COMBO_1A_PLUS_1B SKIPPED.
            r1a_fail = {"variants": {
                "A24_STREAK_60M": {"blocked_f3_trade_keys": [["M1FortressV3", "Tier100", 20001]] + [["M1FortressV3", "Tier100", i] for i in range(1, 402)], "blocked_f3_open_indices": [], "frozen_params": {"k": 1}},
                "SYM_DIR_DRIFT_6H_600": {"blocked_f3_trade_keys": [], "blocked_f3_open_indices": [], "frozen_params": {"k": 2}},
            }}
            r1b_ok = {"rules": {
                "CPE_L1_COLLAPSE": {"frozen_params": {"r": 1}, "triggered_f3_trade_deltas_e8": [_rec_1b(20001, 500 * ca.E8), _rec_1b(20002, 300 * ca.E8)] + [_rec_1b(i, -tp_net) for i in range(501, 601)], "triggered_f3_open_deltas_e8": []},
                "CPE_COMBO_L1_FLOW": {"frozen_params": {"r": 2}, "triggered_f3_trade_deltas_e8": [], "triggered_f3_open_deltas_e8": []},
                "CPE_DEAD_BOUNCE_945": {"frozen_params": {"r": 3}, "triggered_f3_trade_deltas_e8": [], "triggered_f3_open_deltas_e8": []},
            }}
            r1c_empty = {"variants": {"SYS_SIDE_HEAT_6PCT": {"blocked_f3_trade_keys": [], "blocked_f3_open_indices": [], "frozen_params": {"k": 3}}}}

            d_fail = m1d.run_lab_1d(r1a_fail, r1b_ok, r1c_empty, vd, oos_split_pulse=None)
            self.assertEqual(d_fail["max_abs_drift_e8"], 0)
            by_id_a = {r["candidate_id"]: r for r in d_fail["comparative_matrix"]}
            self.assertEqual(by_id_a["A24_STREAK_60M"]["f3_tp_sac_pct"], 4.01)
            self.assertGreater(by_id_a["A24_STREAK_60M"]["f3_mtm_delta_usd"], 0.0)
            self.assertEqual(by_id_a["CPE_L1_COLLAPSE"]["f3_tp_sac_pct"], 1.0)
            self.assertNotIn("A24_STREAK_60M", [c["candidate_id"] for c in d_fail["preregistered_candidates"]])
            exc_a = next(x for x in d_fail["excluded_from_prereg"] if x["candidate_id"] == "A24_STREAK_60M")
            self.assertIn("TP_SAC_GT_4PCT", exc_a["reasons"])
            self.assertEqual(d_fail["combos_status"]["COMBO_1A_PLUS_1B"]["status"], "SKIPPED")

            # Case B: Both 1A (3.00% TP sac, blocks 20001 + 20003) and 1B (1.00% TP sac, triggers 20001 + 20002) <= 4.0% -> EVALUATED & deduped.
            r1a_pass = {"variants": {
                "A24_STREAK_60M": {"blocked_f3_trade_keys": [["M1FortressV3", "Tier100", 20001], ["M1FortressV3", "Tier100", 20003]] + [["M1FortressV3", "Tier100", i] for i in range(1, 301)], "blocked_f3_open_indices": [], "frozen_params": {"k": 1}},
                "SYM_DIR_DRIFT_6H_600": {"blocked_f3_trade_keys": [], "blocked_f3_open_indices": [], "frozen_params": {"k": 2}},
            }}
            d_ok = m1d.run_lab_1d(r1a_pass, r1b_ok, r1c_empty, vd, oos_split_pulse=None)
            self.assertEqual(d_ok["max_abs_drift_e8"], 0)
            self.assertEqual(d_ok["combos_status"]["COMBO_1A_PLUS_1B"]["status"], "EVALUATED")
            pair = d_ok["orthogonal_pairs"]["COMBO_1A_PLUS_1B"]
            self.assertEqual(pair["dedup_skipped_trades"], 1)
            self.assertEqual(pair["residual_1b_mtm_usd"], 250.0)
            self.assertEqual(pair["row"]["f3_mtm_delta_usd"], 900.0)
            self.assertIn("COMBO_1A_PLUS_1B", [c["candidate_id"] for c in d_ok["preregistered_candidates"]])

    def test_09_real_72h_parity_prereg_v41_and_determinism(self) -> None:
        real = _get_real_72h_run()
        sp = real["snapshot_parity"]
        self.assertTrue(sp["parity_ok"])
        self.assertEqual(sp["run_id"], "v4_run_1797297307911698424")
        self.assertGreaterEqual(sp["p_max"], 4320)
        self.assertTrue(sp["pulses_ge_4320"])
        self.assertEqual(sp["portfolios_count"], 44)
        self.assertEqual(sp["pulse_gaps"], 0)
        self.assertEqual(sp["corrupt_jsonl_lines"], 0)
        self.assertEqual(sp["open_snap_15m_max_abs_diff_e8"], 0)
        self.assertEqual(sp["max_abs_drift_e8"], 0)

        self.assertEqual(real["run_mode"], "DEV_72H_PREREG")
        self.assertEqual(real["max_abs_drift_e8"], 0)
        self.assertEqual(real["lab_1a"]["max_abs_drift_e8"], 0)
        self.assertEqual(real["lab_1b"]["max_abs_drift_e8"], 0)
        self.assertEqual(real["lab_1c"]["max_abs_drift_e8"], 0)
        self.assertEqual(real["h43_09"]["max_abs_drift_e8"], 0)
        self.assertEqual(real["lab_1d"]["max_abs_drift_e8"], 0)
        self.assertTrue(real["scar_lock_clean"])
        self.assertTrue(real["lab_1d"]["scar_lock_clean"])
        self.assertEqual(real["lab_1b"]["blackbox_census"]["unmatched_cf_near_liq"], 0)
        self.assertEqual(real["lab_1b"]["blackbox_census"]["future_samples_dropped_total"], 0)
        ca.assert_no_nan_inf(real)

        # H43-09 provisional gate invariants.
        prov = real["h43_09"]["provisional_verdict"]
        self.assertIn(prov["verdict"], ("PASS_PROVISIONAL", "BORDERLINE_WAIT_168H", "CRITICAL_RED_FLAG"))
        self.assertTrue(prov["final_decision_deferred_to_168h"])

        # Pre-registered candidates invariants.
        r1d = real["lab_1d"]
        prereg = r1d["preregistered_candidates"]
        self.assertEqual(len(prereg), r1d["k_prereg_v2"])
        self.assertLessEqual(len(prereg), 6)
        self.assertEqual(len({c["candidate_id"] for c in prereg}), len(prereg))
        for cand in prereg:
            self.assertTrue(ca.assert_scar_lock_clean([cand["candidate_id"]]))
            self.assertLessEqual(cand["dev_f3_tp_sac_pct"], 4.0)
            self.assertTrue(cand["dev_passes_tp_sac_4pct"])
            self.assertGreater(cand["dev_f3_mtm_delta_usd"], 0.0)
            self.assertEqual(cand["max_abs_drift_e8"], 0)
            self.assertEqual(cand["param_sha256"], ca.sha256_bytes(ca.canonical_json_bytes(cand["frozen_params"])))

        # V4.1 evaluation and graceful None handling.
        for vid, vdata in real["lab_1a"]["variants"].items():
            self.assertEqual(vdata["v41_status"], "EVALUATED", vid)
            self.assertEqual(vdata["v41_global"]["max_abs_drift_e8"], 0)
        for vid, vdata in real["lab_1c"]["variants"].items():
            self.assertEqual(vdata["v41_status"], "EVALUATED", vid)
            self.assertEqual(vdata["v41_global"]["max_abs_drift_e8"], 0)
        r1c_no41 = m1c.run_lab_1c(SNAPSHOT_72H, None)
        self.assertEqual(r1c_no41["max_abs_drift_e8"], 0)
        self.assertEqual(r1c_no41["variants"]["SYS_SIDE_HEAT_6PCT"]["v41_status"], "N/A_NO_VAULT_V41")
        self.assertIsNone(r1c_no41["variants"]["SYS_SIDE_HEAT_6PCT"]["v41_global"])

        # Dual-run determinism on CANONICAL_SHA256.
        real2 = runner.run_pipeline(str(SNAPSHOT_72H), str(V41_DIR), 4320)
        self.assertRegex(real["canonical_sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(real["canonical_sha256"], real2["canonical_sha256"])
        self.assertEqual(ca.canonical_json_bytes(real), ca.canonical_json_bytes(real2))

    def test_10_oos_split_3000_physical_truncation_zero_leak_and_cli(self) -> None:
        real = _get_real_72h_run()
        res_oos = runner.run_pipeline(str(SNAPSHOT_72H), str(V41_DIR), 3000)
        self.assertEqual(res_oos["run_mode"], "TRAIN_DEV_AND_STRICT_BLIND_OOS")
        self.assertEqual(res_oos["max_abs_drift_e8"], 0)
        self.assertEqual(res_oos["epistemic_budget"]["m_cum_research_effective"], ca.M_CUM_RESEARCH + res_oos["epistemic_budget"]["k_prereg_v2"])

        for lab_key in ("lab_1a", "lab_1c"):
            for vid, vdata in res_oos[lab_key]["variants"].items():
                self.assertEqual(vdata["f3_global"], real[lab_key]["variants"][vid]["f3_global"])
                segs = vdata["f3_segments"]
                for mkey in ("trades_base", "trades_blocked", "liqs_base", "liqs_avoided", "realized_delta_e8", "mtm_delta_e8"):
                    self.assertEqual(segs["TRAIN_DEV"][mkey] + segs["BLIND_OOS"][mkey], segs["FULL"][mkey])

        for rid, rdata in res_oos["lab_1b"]["rules"].items():
            segs = rdata["f3_segments"]
            for mkey in ("triggered", "liq", "tp", "other", "open", "delta_opt_e8", "delta_neu_e8", "delta_pes_e8", "delta_realized_e8"):
                self.assertEqual(segs["TRAIN_DEV"][mkey] + segs["BLIND_OOS"][mkey], segs["FULL"][mkey], f"{rid}.{mkey}")

        # Physical truncation at pulse <= 3000 must match 1A and 1C TRAIN_DEV identically (zero lookahead leak).
        v72 = ca.resolve_vault_dir(SNAPSHOT_72H)
        tl_full = ca.load_minute_timeline(v72)
        cut = bisect.bisect_right(tl_full["pulses"], 3000)
        tl_iso = {
            "pulses": tl_full["pulses"][:cut], "ts_ns": tl_full["ts_ns"][:cut],
            "mid_e8": {s: arr[:cut] for s, arr in tl_full["mid_e8"].items()},
            "sigma_bps": {s: arr[:cut] for s, arr in tl_full["sigma_bps"].items()},
            "has_btc_price": tl_full["has_btc_price"],
            "p_min": tl_full["pulses"][0], "p_max": tl_full["pulses"][cut - 1],
        }
        ts_f, ps_f = tl_full["ts_ns"], tl_full["pulses"]
        f3_t_iso = [t for t in ca.load_arm_trades(v72, ca.F3_ARMS) if ca.pulse_for_ts(int(t["signal_ts_ns"]), ts_f, ps_f) <= 3000]
        f3_o_iso = sorted([p for p in ca.load_latest_state(v72).get("open_positions", [])
                           if p.get("arm") in ca.F3_ARMS and ca.pulse_for_ts(int(p["entry_ts_ns"]), ts_f, ps_f) <= 3000], key=m1a._op_sort_key)

        base_iso = {s: m1a.simulate_a24_series(sigs, "BASE_A24_LIVE") for s, sigs in tl_iso["sigma_bps"].items()}
        act_iso = {s: m1a.simulate_a24_series(sigs, "A24_STREAK_60M") for s, sigs in tl_iso["sigma_bps"].items()}
        inc_iso = {s: [a and (not b) for a, b in zip(act_iso[s], base_iso[s])] for s in act_iso}
        bt_a, bo_a = m1a._blocked_sets(f3_t_iso, f3_o_iso, inc_iso, tl_iso["ts_ns"], False)
        self.assertEqual(ca.replay_entry_veto_e8(f3_t_iso, bt_a, f3_o_iso, bo_a),
                         res_oos["lab_1a"]["variants"]["A24_STREAK_60M"]["f3_segments"]["TRAIN_DEV"])

        dir_iso = m1a.compute_sym_dir_drift_masks(tl_iso["mid_e8"], 360, 600)
        bt_d, bo_d = m1a._blocked_sets(f3_t_iso, f3_o_iso, dir_iso, tl_iso["ts_ns"], True)
        self.assertEqual(ca.replay_entry_veto_e8(f3_t_iso, bt_d, f3_o_iso, bo_d),
                         res_oos["lab_1a"]["variants"]["SYM_DIR_DRIFT_6H_600"]["f3_segments"]["TRAIN_DEV"])

        heat_iso = m1c.compute_arm_tier_side_heat_series(f3_t_iso, f3_o_iso, tl_iso)
        bt_c, bo_c = m1c._blocked_sets("SYS_SIDE_HEAT_6PCT", f3_t_iso, f3_o_iso, tl_iso["ts_ns"], heat_iso)
        self.assertEqual(ca.replay_entry_veto_e8(f3_t_iso, bt_c, f3_o_iso, bo_c),
                         res_oos["lab_1c"]["variants"]["SYS_SIDE_HEAT_6PCT"]["f3_segments"]["TRAIN_DEV"])

        # CLI --self-test subprocess check.
        proc = subprocess.run(
            [sys.executable, "-B", str(RESEARCH_DIR / "lab_v43_antiliq_runner.py"), "--self-test"],
            cwd=str(REPO_ROOT), capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        self.assertIn("SELF_TEST_PASS", proc.stdout)
        self.assertIn("drift_e8=0", proc.stdout)
        self.assertIn("SHA256=", proc.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
