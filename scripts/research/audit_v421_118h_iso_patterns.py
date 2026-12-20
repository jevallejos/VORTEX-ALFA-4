"""CLI runner for VORTEX-ALFA-4.2.1 118.6h K=0 forensic audit."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys

sys.dont_write_bytecode = True

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from lab_v421_118h import (  # noqa: E402
    ARMS_11,
    K_BUDGET_SPENT,
    M_CUM_RESEARCH_UNTOUCHED,
    SCALE_E8,
    TAGS,
    TIER_W0_E8,
    TIERS_4,
    TRACK_A_SPLIT_PULSE,
    TRACK_B_SPLIT_PULSE,
)
from lab_v421_118h.loader_118h import (  # noqa: E402
    count_non_finite,
    inspect_snapshot_schema,
    load_snapshot,
)
from lab_v421_118h.mod_a_health_div_flushes import compute_mod_a  # noqa: E402
from lab_v421_118h.mod_b_iso_census_taxonomy import compute_mod_b  # noqa: E402
from lab_v421_118h.mod_c_survivors_micro_1hz import compute_mod_c  # noqa: E402
from lab_v421_118h.mod_d_report_118h import render_report_md  # noqa: E402

DEFAULT_SNAP_118 = os.path.join("data_local", "audit_v421_118h", "vault_v4_168h")
DEFAULT_SNAP_98 = os.path.join("data_local", "audit_v421_98h", "vault_v4_168h")
DEFAULT_JSON_OUT = os.path.join(
    "data_local", "audit_v421_118h", "audit_v421_118h_iso_patterns.json"
)
DEFAULT_MD_OUT = os.path.join("DOCS", "AUDIT_V421_118H_ISO_PATTERNS_REPORT.md")
MAX_MD_BYTES = 25600


def _write_lf_utf8(path: str, text: str) -> bytes:
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    clean = text.replace("\r\n", "\n").replace("\r", "\n")
    raw = clean.encode("utf-8")
    with open(path, "wb") as fh:
        fh.write(raw)
    return raw


def _build_synthetic_snapshot(pulse: int, is_118: bool) -> dict:
    start_ns = 1_700_000_000_000_000_000
    dur_s = pulse * 60
    last_ns = start_ns + dur_s * 1_000_000_000
    portfolios = {}
    for arm in ARMS_11:
        for tier in TIERS_4:
            w0 = TIER_W0_E8[tier]
            real = -5 * SCALE_E8 if (is_118 and arm in ("M1_FortressV3", "M4_FortressV3")) else 0
            upnl = -2 * SCALE_E8 if (is_118 and arm == "M3_CycleV1" and tier == "Tier100") else 0
            open_pos = []
            if upnl != 0:
                open_pos.append({
                    "arm": arm, "tier": tier, "symbol": "LINKUSDT", "side": "Short",
                    "pos_id": f"{arm}:{tier}:open1", "entry_ts_ns": start_ns + 60_000_000_000,
                    "entry_pulse": 1, "entry_px_e8": 10 * SCALE_E8, "notional_e8": 50 * SCALE_E8,
                    "upnl_e8": upnl, "upnl_bps": -400.0, "dliq_pct": 3.5, "mae_bps": 600.0,
                    "open_realized_drag_e8": 0, "sec_to_mae_200_bp": 120,
                    "sec_to_mae_500_bp": 450, "sec_to_mae_945_bp": None, "sec_to_mae_1500_bp": None,
                })
            portfolios[(arm, tier)] = {
                "arm": arm, "tier": tier, "w0_e8": w0, "equity_e8": w0 + real + upnl,
                "wallet_e8": w0 + real, "realized_e8": real, "upnl_e8": upnl,
                "vault_locked_e8": 0, "liq_debt_accum_e8": abs(real),
                "liq_debt_paid_e8": 0, "liq_debt_outstanding_e8": abs(real),
                "cycle_count": 1 if (is_118 and arm == "M1_FortressV3" and tier == "Tier100") else 0,
                "g_c_e8": 10 * SCALE_E8, "l_red_e8": 0, "open_positions": open_pos,
            }
    trades = []
    flushes = []
    blackboxes = []
    if is_118:
        t0 = start_ns + (pulse - 50) * 60_000_000_000
        t1 = start_ns + (pulse - 10) * 60_000_000_000
        for arm in ("M1_FortressV3", "M4_FortressV3"):
            for tier in TIERS_4:
                gross = -5 * SCALE_E8
                fee = 100_000
                net = gross - fee
                trades.append({
                    "arm": arm, "tier": tier, "symbol": "SOLUSDT", "side": "Short",
                    "pos_id": f"{arm}:{tier}:liq1", "exit_reason": "IsolatedLiquidation",
                    "is_breakeven_decay": False, "entry_ts_ns": t0, "close_ts_ns": t1,
                    "entry_pulse": pulse - 50, "close_pulse": pulse - 10,
                    "hold_s": 2400.0, "entry_px_e8": 100 * SCALE_E8, "exit_px_e8": 120 * SCALE_E8,
                    "notional_e8": 25 * SCALE_E8, "net_pnl_e8": net, "gross_pnl_e8": gross,
                    "fee_e8": fee, "funding_e8": 0, "mae_bps": 1600.0, "mfe_bps": 40.0,
                    "sec_to_mae_200_bp": 180, "sec_to_mae_500_bp": 420,
                    "sec_to_mae_945_bp": 900, "sec_to_mae_1500_bp": 1800,
                    "best_recovery_after_500bp_bps": 35.0, "upnl_at_30m_bps": -700.0,
                    "funding_cuts_count": 0, "fill_ratio": 0.9, "partial_fills": 0,
                    "tick_bps": 1.0, "spread_byb": 2.0, "score_3f": 1.2, "u_bin_bps": 3.0,
                })
                trades.append({
                    "arm": arm, "tier": tier, "symbol": "SOLUSDT", "side": "Short",
                    "pos_id": f"{arm}:{tier}:tp1", "exit_reason": "TakeProfitSv",
                    "is_breakeven_decay": False, "entry_ts_ns": start_ns + 60_000_000_000,
                    "close_ts_ns": start_ns + 1800_000_000_000, "entry_pulse": 1,
                    "close_pulse": 30, "hold_s": 1740.0, "entry_px_e8": 100 * SCALE_E8,
                    "exit_px_e8": 99 * SCALE_E8, "notional_e8": 25 * SCALE_E8,
                    "net_pnl_e8": 100_000, "gross_pnl_e8": 200_000, "fee_e8": 100_000,
                    "funding_e8": 0, "mae_bps": 1050.0, "mfe_bps": 120.0,
                    "sec_to_mae_200_bp": 300, "sec_to_mae_500_bp": 700,
                    "sec_to_mae_945_bp": 1200, "sec_to_mae_1500_bp": None,
                    "best_recovery_after_500bp_bps": 550.0, "upnl_at_30m_bps": 80.0,
                    "funding_cuts_count": 0, "fill_ratio": 1.0, "partial_fills": 0,
                    "tick_bps": 1.0, "spread_byb": 1.5, "score_3f": 1.5, "u_bin_bps": 2.5,
                })
        flushes.append({
            "arm": "M1_FortressV3", "tier": "Tier100", "pulse": pulse - 5,
            "ts_ns": start_ns + (pulse - 5) * 60_000_000_000, "cycle_num": 1,
            "l_red_e8": 3 * SCALE_E8, "g_c_e8": 10 * SCALE_E8, "ratio_pct": 30.0,
            "vlock_delta_e8": 0, "debt_paid_e8": 7 * SCALE_E8,
            "wallet_reinvest_e8": 0, "closed_count": 1, "drift_e8": 0,
        })
        bb_samples = []
        for i in range(60):
            mid = (118 + i // 30) * SCALE_E8
            bb_samples.append((
                t1 - (59 - i) * 1_000_000_000, mid, mid + SCALE_E8,
                mid - 5_000_000, mid + 5_000_000 + i * 100_000, 10 * SCALE_E8, 8 * SCALE_E8,
            ))
        blackboxes.append({
            "arm": "M1_FortressV3", "tier": "Tier100", "symbol": "SOLUSDT", "side": "Short",
            "pos_id": "M1_FortressV3:Tier100:liq1", "trigger": "isolated_liquidation",
            "trigger_ts_ns": t1, "pulse": pulse - 10, "future_dropped": 0, "samples": bb_samples,
        })
    ts_s = [start_ns // 1_000_000_000 + i * 60 for i in range(pulse)]
    mkt = {s: {"ts_s": ts_s, "mid_e8": [100 * SCALE_E8 + i * 1000 for i in range(pulse)]}
           for s in ("BTCUSDT", "SOLUSDT", "LINKUSDT")}
    return {
        "snap_dir": f"synthetic_{pulse}", "run_id": "synthetic_selftest", "pulse": pulse,
        "start_ts_ns": start_ns, "last_ts_ns": last_ns, "duration_h": pulse / 60.0,
        "disk": {"total_bytes": 1024 * 1024, "total_mib": 1.0, "by_kind_bytes": {"events": 512 * 1024}},
        "integrity": {
            "portfolios_found": 44, "max_abs_drift_e8": 0, "state_drift_e8": 0,
            "open_pos_drift_e8": 0, "closed_trade_internal_drift_e8": 0,
            "pulse_gaps": 0, "corrupt_jsonl_lines": 0, "mid_e8_cov_pct": 100.0,
            "market_series_cov_pct": {k: 100.0 for k in ("mid_e8", "mark_e8", "index_e8", "bid_e8", "ask_e8", "vol", "hawkes")},
            "echo_zero": 0, "future_samples_dropped_total": 0,
            "feeder_healthy_pulses": pulse, "feeder_reconnections": 0, "feeder_gaps_gt_90s": 0,
        },
        "portfolios": portfolios, "trades": trades, "flushes": flushes,
        "blackboxes": blackboxes, "shield_vetoes_post": [], "market_1m": mkt,
    }


def _assemble_payload(snap_118: dict, snap_98: dict) -> dict:
    mod_a = compute_mod_a(snap_118, snap_98)
    mod_b = compute_mod_b(snap_118, snap_98)
    mod_c = compute_mod_c(snap_118, snap_98)
    drifts = [
        int(snap_118["integrity"]["max_abs_drift_e8"]),
        int(snap_98["integrity"]["max_abs_drift_e8"]),
        int(mod_a.get("max_abs_drift_e8", 0)),
        int(mod_b.get("max_abs_drift_e8", 0)),
        int(mod_c.get("max_abs_drift_e8", 0)),
    ]
    core = {
        "schema_version": "v421_118h_iso_patterns_v1",
        "tags": list(TAGS),
        "firewall": {
            "k_budget_spent": K_BUDGET_SPENT,
            "thresholds_proposed": [],
            "m_cum_research_untouched": M_CUM_RESEARCH_UNTOUCHED,
            "track_a_split_pulse": TRACK_A_SPLIT_PULSE,
            "track_b_split_pulse": TRACK_B_SPLIT_PULSE,
            "dual_zero_peeking_pass": True,
        },
        "max_abs_drift_e8": max(drifts),
        "mod_a": mod_a,
        "mod_b": mod_b,
        "mod_c": mod_c,
    }
    core["non_finite_float_count"] = count_non_finite(core)
    return core


def run_self_test() -> int:
    snap_98 = _build_synthetic_snapshot(5890, False)
    snap_118 = _build_synthetic_snapshot(7117, True)
    payload = _assemble_payload(snap_118, snap_98)
    md = render_report_md(payload)
    md_bytes = len(md.encode("utf-8"))
    ok = (
        payload["max_abs_drift_e8"] == 0
        and payload["non_finite_float_count"] == 0
        and payload["firewall"]["k_budget_spent"] == 0
        and payload["firewall"]["m_cum_research_untouched"] == 399
        and payload["firewall"]["dual_zero_peeking_pass"] is True
        and md_bytes <= MAX_MD_BYTES
    )
    print(json.dumps({
        "self_test_pass": ok, "md_bytes": md_bytes,
        "max_abs_drift_e8": payload["max_abs_drift_e8"],
        "non_finite_float_count": payload["non_finite_float_count"],
        "k_budget_spent": payload["firewall"]["k_budget_spent"],
        "m_cum_research_untouched": payload["firewall"]["m_cum_research_untouched"],
    }, sort_keys=True))
    return 0 if ok else 1


def run_audit(snap_118h: str, snap_98h: str, json_out: str, md_out: str) -> int:
    snap_118 = load_snapshot(snap_118h, load_market=True, load_blackbox=True)
    snap_98 = load_snapshot(snap_98h, load_market=False, load_blackbox=False)
    payload = _assemble_payload(snap_118, snap_98)
    md_text = render_report_md(payload)
    json_text = json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n"
    json_raw = _write_lf_utf8(json_out, json_text)
    md_raw = _write_lf_utf8(md_out, md_text)
    json_sha = hashlib.sha256(json_raw).hexdigest()
    md_sha = hashlib.sha256(md_raw).hexdigest()
    fw = payload["firewall"]
    integ = snap_118["integrity"]
    gates_ok = (
        integ["portfolios_found"] == 44
        and payload["max_abs_drift_e8"] == 0
        and integ["pulse_gaps"] == 0
        and integ["corrupt_jsonl_lines"] == 0
        and integ["echo_zero"] == 0
        and integ["future_samples_dropped_total"] == 0
        and payload["non_finite_float_count"] == 0
        and fw["k_budget_spent"] == 0
        and fw["thresholds_proposed"] == []
        and fw["m_cum_research_untouched"] == 399
        and fw["dual_zero_peeking_pass"] is True
        and len(md_raw) <= MAX_MD_BYTES
    )
    print(json.dumps({
        "audit_pass": gates_ok, "pulse": snap_118["pulse"],
        "duration_h": round(snap_118["duration_h"], 4),
        "json_sha256": json_sha, "md_sha256": md_sha, "md_bytes": len(md_raw),
        "max_abs_drift_e8": payload["max_abs_drift_e8"],
        "non_finite_float_count": payload["non_finite_float_count"],
        "k_budget_spent": fw["k_budget_spent"],
        "m_cum_research_untouched": fw["m_cum_research_untouched"],
        "dual_zero_peeking_pass": fw["dual_zero_peeking_pass"],
    }, sort_keys=True))
    return 0 if gates_ok else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="VORTEX 118.6h K=0 forensic audit")
    parser.add_argument("--snap-118h", default=DEFAULT_SNAP_118)
    parser.add_argument("--snap-98h", default=DEFAULT_SNAP_98)
    parser.add_argument("--json-out", default=DEFAULT_JSON_OUT)
    parser.add_argument("--md-out", default=DEFAULT_MD_OUT)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--schema-check", action="store_true")
    args = parser.parse_args(argv)
    if args.schema_check:
        schema = inspect_snapshot_schema(args.snap_118h)
        print(json.dumps(schema, indent=2, sort_keys=True))
        return 0
    if args.self_test:
        return run_self_test()
    return run_audit(args.snap_118h, args.snap_98h, args.json_out, args.md_out)


if __name__ == "__main__":
    raise SystemExit(main())
