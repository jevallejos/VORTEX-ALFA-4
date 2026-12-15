"""VORTEX-ALFA-4.2 (~4.22h) deep forensic lab CLI (SCAR-LOCK K=0, read-only)."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys
import tempfile
from typing import Any

sys.dont_write_bytecode = True
_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

from lab_v42_4h import loader, mod_a24_liqs, mod_chassis_e8, mod_depth_slots, mod_volcap_m3

_DEFAULT_SNAPSHOT = Path("data_local") / "audit_v42_4h" / "vault_v4_168h"
_NS_MIN = 60_000_000_000


def _run_self_test() -> int:
    """Run deterministic in-memory self-tests across loader and analytical modules."""
    with tempfile.TemporaryDirectory() as tmp:
        p_tail = Path(tmp) / "tail.jsonl"
        p_tail.write_text('{"ok": 1}\n\n{"trunc": ', encoding="utf-8", newline="\n")
        st_tail: dict[str, int] = {}
        rows = list(loader.iter_jsonl_safe(p_tail, stats=st_tail))
        assert rows == [{"ok": 1}] and st_tail["truncated_tail_lines"] == 1
        assert st_tail["mid_corrupt_lines"] == 0

        p_mid = Path(tmp) / "mid.jsonl"
        p_mid.write_text('{"a": 1}\n{bad\n{"b": 2}\n', encoding="utf-8", newline="\n")
        st_mid: dict[str, int] = {}
        try:
            list(loader.iter_jsonl_safe(p_mid, stats=st_mid))
        except ValueError:
            assert st_mid["mid_corrupt_lines"] == 1
        else:
            raise AssertionError("Expected ValueError on mid-file corrupt JSONL")

    ss = mod_a24_liqs.StormShieldReplica()
    for m in range(119):
        ss.observe_tick("SYM", m * _NS_MIN, 80.0, pulse_seq=m + 1)
    ss.flush_closed_before(120 * _NS_MIN)
    assert ss.state_snapshot("SYM")["n4"] == 119 and not ss.is_active("SYM")

    ss2 = mod_a24_liqs.StormShieldReplica()
    for m in range(120):
        val = 71.99 if m < 60 else 72.00
        ss2.observe_tick("SYM", m * _NS_MIN, val, pulse_seq=m + 1)
    ss2.flush_closed_before(120 * _NS_MIN)
    assert not ss2.is_active("SYM")  # med4 = (71.99 + 72.00)/2 = 71.995 < 72.0
    ss2.observe_tick("SYM", 120 * _NS_MIN, 72.00, pulse_seq=121)
    assert not ss2.is_active("SYM")  # zero-lookahead before bucket close
    ss2.observe_tick("SYM", 121 * _NS_MIN, math.nan, pulse_seq=122)  # NaN ignored, commits 120
    assert ss2.is_active("SYM")
    for m in range(122, 242):
        val = 40.01 if m < 182 else 40.00
        ss2.observe_tick("SYM", m * _NS_MIN, val, pulse_seq=m + 1)
    ss2.flush_closed_before(242 * _NS_MIN)
    assert ss2.is_active("SYM")  # med2 = (40.00 + 40.01)/2 = 40.005 > 40.0
    ss2.observe_tick("SYM", 242 * _NS_MIN, 40.00, pulse_seq=243)
    ss2.flush_closed_before(243 * _NS_MIN)
    assert not ss2.is_active("SYM")  # drops 122 (40.01), med2 = 40.00 <= 40.0

    v_bug = mod_a24_liqs.evaluate_a24_verdict(
        {"EDENUSDT": {"crossed_72": True}},
        [{"arm": "M1FortressV3", "symbol": "EDENUSDT", "while_active": True}],
        0,
        {"wiring_ok": True},
    )
    assert v_bug["verdict"] == "A24_WIRING_BUG"
    v_ok = mod_a24_liqs.evaluate_a24_verdict(
        {"EDENUSDT": {"crossed_72": False, "max_med_4h_all": 73.3, "max_med_4h": 56.3}},
        [],
        0,
        {"wiring_ok": True},
    )
    assert v_ok["verdict"] == "A24_DESIGN_EXPECTED"

    bars_long = [
        loader.MarketBar(1, 1, 10000, 10000, 10150, 9890, 10050, 1000, 1.0, 1.0, 1.0, 10.0, 10)
    ]
    cf_long = mod_depth_slots.compute_slot_veto_counterfactual("Long", 10000, bars_long)
    assert cf_long["missed_mfe_ge14"] and cf_long["dodged_mae_le_neg100"] and cf_long["both_triggered"]
    bars_short = [
        loader.MarketBar(1, 1, 10000, 10000, 10120, 9995, 10080, 1000, 1.0, 1.0, 1.0, 10.0, 10)
    ]
    cf_short = mod_depth_slots.compute_slot_veto_counterfactual("Short", 10000, bars_short)
    assert not cf_short["missed_mfe_ge14"] and cf_short["dodged_mae_le_neg100"]

    assert loader.quantile_sorted([], 0.5) is None
    assert abs((loader.quantile_sorted([10.0, 20.0, 30.0], 0.25) or 0.0) - 15.0) < 1e-12
    assert (100 * loader.E8_SCALE + (-50)) - 99_9999_9950 == 0
    print("SELF-TEST PASS")
    return 0


def _collect_hashes(snapshot_dir: Path) -> dict[str, str]:
    lab_dir = _SCRIPT_DIR / "lab_v42_4h"
    targets = [
        lab_dir / "__init__.py",
        lab_dir / "loader.py",
        lab_dir / "mod_a24_liqs.py",
        lab_dir / "mod_volcap_m3.py",
        lab_dir / "mod_depth_slots.py",
        lab_dir / "mod_chassis_e8.py",
        _SCRIPT_DIR / "audit_v42_4h_deep_lab.py",
        snapshot_dir / "latest_state.json",
        snapshot_dir / "market_1m.jsonl",
    ]
    test_path = _SCRIPT_DIR / "test_audit_v42_4h_deep_lab.py"
    if test_path.exists():
        targets.append(test_path)
    out: dict[str, str] = {}
    for path in targets:
        if path.exists():
            out[path.as_posix()] = loader.sha256_file(path)
    return out


def _print_summary(res: dict[str, Any]) -> None:
    meta = res["meta"]
    a24, vb = res["block_a24_liqs"], res["block_volcap_m3"]
    ds, ce = res["block_depth_slots"], res["block_chassis_e8"]
    rec, osr = ce["e8_reconciliation"], ce["open_snap_reconciliation"]
    p3a, disk = ce["phase3a_invariants"], ce["disk_footprint"]
    vc = vb["volcap_attribution"]["volcap_counter_audit"]
    m3 = vb["m3_tier2000_isolation"]
    sv = ds["slot_veto_audit"]
    cf30 = sv["counterfactual_by_horizon"]["30m"]
    cf60 = sv["counterfactual_by_horizon"]["60m"]

    print(
        f"VORTEX-ALFA-4.2 DEEP LAB | [EMPIRICAL_REAL_4H | K = 0 | M_cum_live = {loader.M_CUM_LIVE} | NO-TOUCH]"
    )
    print(
        f"Snapshot: {meta['snapshot_dir']} | run_id={meta['run_id']} | "
        f"pulses={meta['pulses']} | duration_h={meta['duration_hours']:.4f} | utc={meta['utc_end']}"
    )
    print(
        f"[B1 A2.4] verdict={a24['verdict']['verdict']} | "
        f"crossed_n120={len(a24['storm_shield_summary']['symbols_crossed_72_post_warmup'])} | "
        f"f3_vetoes={a24['storm_shield_summary']['recorded_f3_storm_shield_vetoes']}"
    )
    print(
        f"[B2 Liqs] total_isolated_liqs={a24['liquidation_count']} | "
        f"calm_swan={vb['liquidation_timing']['calm_swan_count']} | "
        f"hot_entry={vb['liquidation_timing']['hot_entry_count']}"
    )
    print(
        f"[B3 VolCap+Feeder] vol_cap_sum_p258={vc['latest_state_vol_cap_sum']} "
        f"(p251_per_gated={vc['milestone_5318']['per_gated_arm_tier_vol_cap']}) | "
        f"feeder_reconnects={vb['feeder_audit']['unique_reconnect_events_count']}"
    )
    print(
        f"[B4 M3_T2000] trade_id={m3['isolated_extra_trade']['trade_id']} "
        f"({m3['isolated_extra_trade']['symbol']} {m3['isolated_extra_trade']['exit_reason']}) | "
        f"p251_mtm={m3['deltas_v1_vs_ref_pulse_251']['equity_mtm_delta']['usd']:+.4f} "
        f"p258_mtm={m3['deltas_v1_vs_ref_final_p258']['equity_mtm_delta']['usd']:+.4f} "
        f"net={m3['deltas_v1_vs_ref_final_p258']['realized_net_delta']['usd']:+.4f}"
    )
    std = ds["l1_distributions"]["by_universe"]["STANDARD_12"]["min_l1_depth_usd"]
    print(
        f"[B5 L1+Slots] STD12_L1 p10=${std['p10']:.2f} p50=${std['p50']:.2f} | "
        f"slot_veto_signal={sv['total_events']} | "
        f"[BOUNDED_OHLC_1M_PROXY] 30m(m14={cf30['missed_mfe_ge14_rate']:.3f},d100={cf30['dodged_mae_le_neg100_rate']:.3f}) "
        f"60m(m14={cf60['missed_mfe_ge14_rate']:.3f},d100={cf60['dodged_mae_le_neg100_rate']:.3f})"
    )
    print(
        f"[B6 Chassis3A+E8] portfolios={rec['portfolios_checked']} "
        f"drift_e8={rec['computed_max_abs_drift_e8']} "
        f"open_snap_diff_e8={osr['max_abs_upnl_diff_e8']} "
        f"mid_cov={p3a['market_mid_e8_coverage']['coverage_pct']:.2f}% "
        f"mid_corrupt_lines={meta['total_mid_corrupt_lines']} "
        f"disk_168h_mib={disk['categories']['total']['projected_168h_mb']:.2f}"
    )


def run_lab(snapshot_dir: Path) -> dict[str, Any]:
    """Execute all 4 forensic modules and enforce E8 + streaming integrity gates."""
    market = loader.load_market_1m(snapshot_dir)
    latest_state = loader.load_latest_state(snapshot_dir)

    res_a = mod_a24_liqs.run(snapshot_dir, market, latest_state)
    res_b = mod_volcap_m3.run(snapshot_dir, market, latest_state)
    res_c = mod_depth_slots.run(snapshot_dir, market, latest_state)
    res_d = mod_chassis_e8.run(snapshot_dir, market, latest_state)

    agg_stats: dict[str, int] = {}
    loader.merge_stats(agg_stats, market.stats)
    loader.merge_stats(agg_stats, res_a["jsonl_stats"])
    loader.merge_stats(agg_stats, res_b["io_stats"])
    loader.merge_stats(agg_stats, res_c["diagnostic_meta"]["regime_stats"])
    loader.merge_stats(agg_stats, res_c["diagnostic_meta"]["events_stats"])
    loader.merge_stats(agg_stats, res_d["parser_stats"])

    return {
        "meta": {
            "snapshot_dir": str(snapshot_dir),
            "run_id": latest_state["run_id"],
            "pulse_seq": int(latest_state["pulse_seq"]),
            "pulses": len(market.pulses),
            "duration_hours": market.duration_hours,
            "utc_start": loader.ns_to_utc(market.pulses[0]["ts_ns"]) if market.pulses else None,
            "utc_end": loader.ns_to_utc(int(latest_state["ts_ns"])),
            "scar_lock": {"K": 0, "M_cum_live": loader.M_CUM_LIVE},
            "epistemic_tags": ["EMPIRICAL_REAL_4H", "BOUNDED_OHLC_1M_PROXY"],
            "total_lines_ok": agg_stats["lines_ok"],
            "total_truncated_tail_lines": agg_stats["truncated_tail_lines"],
            "total_mid_corrupt_lines": agg_stats["mid_corrupt_lines"],
            "sha256": _collect_hashes(snapshot_dir),
        },
        "block_a24_liqs": res_a,
        "block_volcap_m3": res_b,
        "block_depth_slots": res_c,
        "block_chassis_e8": res_d,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="VORTEX-ALFA-4.2 Deep Forensic Lab")
    parser.add_argument("--snapshot-dir", type=Path, default=_DEFAULT_SNAPSHOT)
    parser.add_argument("--json-out", type=Path, default=None)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)

    if args.self_test:
        return _run_self_test()

    result = run_lab(args.snapshot_dir)
    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        with args.json_out.open("w", encoding="utf-8", newline="\n") as fh:
            json.dump(result, fh, indent=2, ensure_ascii=False)
            fh.write("\n")

    _print_summary(result)

    ce = result["block_chassis_e8"]
    rec = ce["e8_reconciliation"]
    if not ce["passed"]:
        print(f"GATE FAIL: chassis failures={ce['failures']}", file=sys.stderr)
        return 1
    if rec["computed_max_abs_drift_e8"] != 0 or rec["reported_global_max_abs_drift_e8"] != 0:
        print("GATE FAIL: non-zero E8 drift", file=sys.stderr)
        return 1
    if result["meta"]["total_mid_corrupt_lines"] != 0:
        print("GATE FAIL: mid_corrupt_lines != 0", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
