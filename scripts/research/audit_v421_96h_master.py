"""CLI master runner & synthetic --self-test for VORTEX-ALFA-4.2.1 96.0h K=0 audit."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import inspect
import json
from pathlib import Path
import sys
import tempfile

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from scripts.research.lab_v421_96h import ARMS_ORDER, E8, TIERS_ORDER, TIER_W0_E8
from scripts.research.lab_v421_96h.loader_96h import load_vault
from scripts.research.lab_v421_96h.mod_a_health_scoreboard import compute_mod_a
from scripts.research.lab_v421_96h.mod_b_short_wave_liqs import compute_mod_b
from scripts.research.lab_v421_96h.mod_c_cycles_m3_realism import compute_mod_c
from scripts.research.lab_v421_96h.mod_d_report_96h import (
    assemble_master_payload,
    render_markdown_report,
    write_outputs,
)

_BASE_NS = 1_765_761_300_000_000_000
_PULSE_NS = 60_000_000_000
_SYMS = ("EDENUSDT", "LINKUSDT", "AAVEUSDT", "RIVERUSDT", "ENAUSDT")


def _utc(ts_ns: int) -> str:
    return datetime.fromtimestamp(ts_ns / 1e9, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def _call_mod(fn: object, *snaps: dict) -> dict:
    n_req = len(inspect.signature(fn).parameters)  # type: ignore[arg-type]
    return fn(*snaps[:n_req])  # type: ignore[misc]


def _mk_trade(
    tid: int, arm: str, tier: str, sym: str, side: str, ep: int, cp: int,
    gross_e8: int, fee_e8: int, fund_e8: int, not_e8: int, reason: str,
    prune_rule: str = "None", hold_s: float | None = None, mae_bps: float = 40.0,
    s200: float | None = None, s500: float | None = None, s945: float | None = None,
    s1500: float | None = None, rec500: float | None = None,
) -> dict:
    ets, cts = _BASE_NS + ep * _PULSE_NS, _BASE_NS + cp * _PULSE_NS
    hs = hold_s if hold_s is not None else max(60.0, float((cp - ep) * 60))
    fin, fout = fee_e8 // 2, fee_e8 - (fee_e8 // 2)
    net_e8 = gross_e8 - fee_e8 - fund_e8
    return {
        "arm": arm, "tier": tier, "symbol": sym, "side": side, "entry_ts": ets, "close_ts": cts,
        "entry_pulse": ep, "close_pulse": cp, "hold_secs": hs, "close_reason": reason,
        "prune_rule": prune_rule, "breakeven_decay": (prune_rule == "BreakevenDecay"),
        "net_e8": net_e8, "gross_e8": gross_e8, "fees_e8": fee_e8, "fee_in_e8": fin,
        "fee_out_e8": fout, "funding_e8": fund_e8, "notional_e8": not_e8, "mae_bps": mae_bps,
        "max_adverse_bps": mae_bps, "pos_key": f"{arm}|{tier}|{tid}", "trade_id": tid,
        "clip_usd": not_e8 / float(E8), "is_stub_fill": False, "target_notional_e8": not_e8,
        "effective_clip_e8": not_e8, "entry_px_e8": 100 * E8, "exit_px_e8": 99 * E8,
        "qty_e8": not_e8 // 100, "partial_fills_count": 1, "open_slots_before": 1,
        "open_slots_same_side_at_entry": 1, "fill_ratio": 1.0, "mfe_bps": 120.0,
        "min_dist_liq_pct": 1.0 if reason == "IsolatedLiquidation" else 22.0,
        "score_3f": 0.5, "sigma_60s_bps": 32.0, "sec_to_mae_200_bp": s200,
        "sec_to_mae_500_bp": s500, "sec_to_mae_945_bp": s945, "sec_to_mae_1500_bp": s1500,
        "best_recovery_after_500bp_bps": rec500, "first_be_touch_ts_ns": None,
    }


def _mk_open(arm: str, tier: str, sym: str, side: str, ep: int, max_p: int, not_e8: int, upnl_e8: int, dliq: float) -> dict:
    ets = _BASE_NS + ep * _PULSE_NS
    ent = 100 * E8
    liq = int(ent * (1.0 + dliq / 100.0)) if side == "Short" else int(ent * (1.0 - dliq / 100.0))
    mrk = ent + (2 * E8 if side == "Short" else -2 * E8)
    fee_i, fund_i = not_e8 * 2 // 10_000, 100_000
    return {
        "pos_key": f"{arm}|{tier}|{sym}|{side}|{ets}", "arm": arm, "tier": tier, "symbol": sym,
        "side": side, "entry_ts": ets, "entry_pulse": ep, "entry_px_e8": ent, "mark_px_e8": mrk,
        "liq_px_e8": liq, "notional_e8": not_e8, "mark_notional_e8": not_e8, "upnl_e8": upnl_e8,
        "dliq_pct": dliq, "dliq_mark_pct": dliq, "mae_bps": 250.0, "inst_mae_bps": 200.0,
        "open_fee_e8": fee_i, "open_fund_e8": fund_i, "open_realized_alloc_e8": -fee_i - fund_i,
        "raw_open_fields": {"qty_e8": not_e8 // 100, "tp_px_e8": 95 * E8, "sl_px_e8": None,
                            "hold_secs": float((max_p - ep) * 60), "entry_ts_ns": ets},
    }


def _synth_snap(max_p: int, disk_mib: float) -> dict:
    tid, trades, opens, flushes, bedecs, bb_near, bb_iso = 1, {}, {}, [], [], [], []
    is_89, is_96 = (max_p == 5361), (max_p == 5760)
    for arm in ARMS_ORDER:
        is_ref, is_v1, is_f3 = arm.endswith("Ref"), arm.endswith("CycleV1"), arm.endswith("FortressV3")
        for tier in TIERS_ORDER:
            k, w0 = (arm, tier), TIER_W0_E8[tier]
            tr_list, op_list = [], []
            gain = 6 * E8 if (is_ref and tier in ("Tier1000", "Tier2000")) else 2 * E8
            tr_list.append(_mk_trade(tid, arm, tier, "EDENUSDT", "Long", 300, 600, gain, 100_000, 10_000, 400 * E8, "TakeProfitSv", hold_s=(0.4 if tier == "Tier100" else None)))
            tid += 1
            if max_p >= 4600:
                tr_list.append(_mk_trade(tid, arm, tier, "AAVEUSDT", "Short", 4400, 4500, 3 * E8, 100_000, 10_000, 600 * E8, "TakeProfitSv", hold_s=(0.5 if tier == "Tier200" else None)))
                tid += 1
            if is_f3 and tier == "Tier1000" and max_p >= 5100:
                tr_list.append(_mk_trade(tid, arm, tier, "EDENUSDT", "Short", 4800, 5000, -40 * E8, 200_000, 20_000, 1800 * E8, "IsolatedLiquidation", mae_bps=1950.0, s200=300.0, s500=700.0, s945=1800.0, s1500=2400.0))
                tid += 1
            if is_v1 and tier == "Tier1000" and max_p >= 5100:
                tr_list.append(_mk_trade(tid, arm, tier, "EDENUSDT", "Short", 4801, 5001, -35 * E8, 200_000, 20_000, 1200 * E8, "IsolatedLiquidation", mae_bps=1950.0, s200=310.0, s500=710.0, s945=1810.0, s1500=2410.0))
                tid += 1
            if is_89:
                if arm == "M3_Ref" and tier == "Tier1000":
                    op_list.append(_mk_open(arm, tier, "LINKUSDT", "Short", 5200, max_p, 500 * E8, -12 * E8, 6.0))
                elif arm == "M3_CycleV1" and tier == "Tier2000":
                    op_list.append(_mk_open(arm, tier, "LINKUSDT", "Short", 5205, max_p, 800 * E8, -18 * E8, 7.2))
                elif arm == "M1_FortressV3" and tier == "Tier1000":
                    op_list.append(_mk_open(arm, tier, "RIVERUSDT", "Short", 5210, max_p, 600 * E8, -20 * E8, 5.5))
                    op_list.append(_mk_open(arm, tier, "AAVEUSDT", "Short", 5220, max_p, 400 * E8, -8 * E8, 6.8))
                elif arm == "M4_FortressV3" and tier == "Tier2000":
                    op_list.append(_mk_open(arm, tier, "ENAUSDT", "Short", 5230, max_p, 900 * E8, -15 * E8, 6.1))
                elif arm == "M1_CycleV1" and tier == "Tier200":
                    op_list.append(_mk_open(arm, tier, "EDENUSDT", "Short", 5240, max_p, 300 * E8, -9 * E8, 8.2))
            elif is_96:
                if arm == "M3_Ref" and tier == "Tier1000":
                    tr_list.append(_mk_trade(tid, arm, tier, "LINKUSDT", "Short", 5200, 5450, 4 * E8, 100_000, 10_000, 500 * E8, "TakeProfitSv"))
                    tid += 1
                elif arm == "M3_CycleV1" and tier == "Tier2000":
                    op_list.append(_mk_open(arm, tier, "LINKUSDT", "Short", 5205, max_p, 800 * E8, -5 * E8, 9.5))
                elif arm == "M1_FortressV3" and tier == "Tier1000":
                    tr_list.append(_mk_trade(tid, arm, tier, "RIVERUSDT", "Short", 5210, 5500, -30 * E8, 150_000, 10_000, 600 * E8, "IsolatedLiquidation", mae_bps=1950.0, s200=200.0, s500=550.0, s945=1200.0, s1500=1800.0))
                    tr_list.append(_mk_trade(tid + 1, arm, tier, "RIVERUSDT", "Short", 5540, 5620, -25 * E8, 150_000, 10_000, 550 * E8, "IsolatedLiquidation", mae_bps=1950.0, s200=180.0, s500=450.0, s945=900.0, s1500=1500.0))
                    tr_list.append(_mk_trade(tid + 2, arm, tier, "AAVEUSDT", "Short", 5220, 5520, 2 * E8, 100_000, 5_000, 400 * E8, "TakeProfitSv", prune_rule="BreakevenDecay", mae_bps=550.0, s200=250.0, s500=900.0, rec500=520.0))
                    tid += 3
                    bedecs.append({"tier": tier, "symbol": "AAVEUSDT", "side": "Short", "action": "TakeProfitSv", "rule": "BreakevenDecay", "arm": arm, "ts": _BASE_NS + 5520 * _PULSE_NS, "pulse": 5520, "cost_e8": 0, "mae_bps": 550.0, "dist_liq_pct": 12.0, "age_secs": 18000.0, "fill_ratio": 1.0})
                elif arm == "M4_FortressV3" and tier == "Tier2000":
                    tr_list.append(_mk_trade(tid, arm, tier, "ENAUSDT", "Short", 5230, 5560, -3 * E8, 100_000, 5_000, 900 * E8, "PruneEmergency"))
                    tid += 1
                    op_list.append(_mk_open(arm, tier, "ALGOUSDT", "Short", 5600, max_p, 700 * E8, -14 * E8, 6.2))
                elif arm == "M1_CycleV1" and tier == "Tier200":
                    tr_list.append(_mk_trade(tid, arm, tier, "EDENUSDT", "Short", 5240, 5580, -2 * E8, 100_000, 5_000, 300 * E8, "CycleFlushV1"))
                    tid += 1
            trades[k], opens[k] = tr_list, op_list

    all_trades = [tr for lst in trades.values() for tr in lst]
    ports = {}
    for arm in ARMS_ORDER:
        is_ref = arm.endswith("Ref")
        for tier in TIERS_ORDER:
            k, w0 = (arm, tier), TIER_W0_E8[tier]
            tr_l, op_l = trades[k], opens[k]
            c_net = sum(t["net_e8"] for t in tr_l)
            o_real = sum(o["open_realized_alloc_e8"] for o in op_l)
            real = c_net + o_real
            upnl = sum(o["upnl_e8"] for o in op_l)
            f_pulses: list[tuple[int, int]] = []
            if not is_ref and tier == "Tier1000" and max_p >= 3000:
                f_pulses.append((3000, 3 * E8))
            if arm == "M1_CycleV1" and tier == "Tier2000" and max_p >= 5000:
                f_pulses.append((5000, 4 * E8))
            if arm == "M1_CycleV2" and tier == "Tier2000" and max_p >= 5550:
                f_pulses.append((5550, 4 * E8))
            if arm == "M1_FortressV3" and tier == "Tier1000" and max_p >= 5550:
                f_pulses.append((5550, 2 * E8))
            vlock = 0
            for c_idx, (fp, vdelta) in enumerate(f_pulses, start=1):
                vlock += vdelta
                flushes.append({"arm": arm, "tier": tier, "ts": _BASE_NS + fp * _PULSE_NS, "pulse": fp, "drift_e8": 0, "cycle_idx": c_idx, "variant": arm.split("_")[1], "l_red_e8": 2 * E8, "g_c_e8": 10 * E8, "cycle_op_gain_e8": 8 * E8, "ratio_r": 25.0, "theta_pct": 20.0, "vault_locked_delta_e8": vdelta, "vault_locked_after_e8": vlock, "op_wallet_after_e8": w0 + real - vlock, "debt_paid_e8": 1 * E8, "liq_debt_e8": 0, "capital_retained_e8": 2 * E8, "net_post_e8": 5 * E8, "reds_closed": 1, "babies_spared": 0, "taker_fills": 1, "cycle_elapsed_secs": 3600.0})
            cf_c = len(f_pulses)
            d_paid, d_rem = cf_c * E8, 0
            ports[k] = {
                "w0_e8": w0, "realized_e8": real, "upnl_e8": upnl, "equity_mtm_e8": w0 + real + upnl,
                "delta_equity_mtm_e8": real + upnl, "vault_locked_e8": vlock, "wallet_e8": w0 + real - vlock,
                "vault_pending_e8": 0, "sinking_fund_e8": 0,
                "fees_e8": sum(t["fees_e8"] for t in tr_l) + sum(o["open_fee_e8"] for o in op_l),
                "funding_e8": sum(t["funding_e8"] for t in tr_l) + sum(o["open_fund_e8"] for o in op_l),
                "liq_debt_e8": d_rem, "liq_debt_paid_e8": d_paid, "liq_debt_accum_e8": d_rem + d_paid,
                "cycle_flushes": cf_c, "cycle_index": cf_c, "l_red_e8": 1 * E8 if not is_ref else 0,
                "g_c_e8": 6 * E8 if not is_ref else 0, "trades_count": len(tr_l),
                "liqs_count": sum(1 for t in tr_l if t["close_reason"] == "IsolatedLiquidation"),
                "prune_count": sum(1 for t in tr_l if t["close_reason"].startswith("Prune")),
                "prune_trades_count": sum(1 for t in tr_l if t["close_reason"].startswith("Prune")),
                "closed_trades_net_e8": c_net, "open_accrued_realized_e8": o_real, "open_positions": op_l,
            }

    ts5500 = _BASE_NS + 5500 * _PULSE_NS
    smps = [{"sec_epoch": ts5500 // 1_000_000_000 - i, "mid_e8": 100 * E8 + i * 100_000, "mark_e8": 100 * E8, "bid_l1_e8": 500 * E8, "ask_l1_e8": 500 * E8, "spread_bps": 5.0, "sigma_bps": 45.0, "hawkes_rho": 0.9, "ofi_1m": 0.25} for i in range(60)]
    if is_96:
        bb_near.append({"tier": "Tier2000", "symbol": "ALGOUSDT", "side": "Short", "trigger": "near_liq_10pct", "arm": "M4_FortressV3", "ts": ts5500, "pulse": 5500, "entry_px_e8": 100 * E8, "mark_px_e8": 102 * E8, "dist_liq_pct": 6.2, "mae_bps": 300.0, "samples": smps})
        bb_iso.append({"tier": "Tier1000", "symbol": "RIVERUSDT", "side": "Short", "trigger": "isolated_liquidation", "arm": "M1_FortressV3", "ts": ts5500, "pulse": 5500, "entry_px_e8": 100 * E8, "mark_px_e8": 119 * E8, "dist_liq_pct": 0.5, "mae_bps": 1950.0, "samples": smps})

    l1_map = {(t["entry_pulse"], t["symbol"]): (450 * E8 if t["symbol"] == "AAVEUSDT" else 1000 * E8) for t in all_trades}
    m3_hr, m3_tier = {}, {}
    for arm in ("M3_Ref", "M3_CycleV1", "M3_CycleV2"):
        w_tot = sum(TIER_W0_E8.values())
        end_eq = sum(ports[(arm, t)]["equity_mtm_e8"] for t in TIERS_ORDER)
        hrs = max_p // 60
        m3_hr[arm] = [(h * 60, _BASE_NS + h * 60 * _PULSE_NS, w_tot + (end_eq - w_tot) * h // hrs + (0 if h == hrs else ((h % 3) - 1) * 5_000_000)) for h in range(1, hrs + 1)]
        m3_tier[arm] = {t: [(h * 60, _BASE_NS + h * 60 * _PULSE_NS, TIER_W0_E8[t] + (ports[(arm, t)]["equity_mtm_e8"] - TIER_W0_E8[t]) * h // hrs + (0 if h == hrs else ((h % 3) - 1) * 1_000_000)) for h in range(1, hrs + 1)] for t in TIERS_ORDER}

    end_ns = _BASE_NS + max_p * _PULSE_NS
    b_tot = int(disk_mib * 1024 * 1024)
    return {
        "meta": {"min_pulse": 1, "max_pulse": max_p, "pulses_count": max_p, "start_ts": _BASE_NS, "end_ts": end_ns, "start_utc": _utc(_BASE_NS), "end_utc": _utc(end_ns), "duration_hours": max_p / 60.0, "duration_wall_hours": max_p / 60.0, "run_id": "v4_synth_self_test", "disk_bytes_total": b_tot, "disk_by_kind": {"market_1m": b_tot // 2, "trades": b_tot // 4, "events": b_tot // 4}, "file_count": 48},
        "integrity": {"portfolios_ok": 44, "max_abs_drift_e8": 0, "pulse_gaps": 0, "corrupt_jsonl_lines": 0, "mid_e8_cov_pct": 100.0, "echo_zero": 0, "future_samples_dropped_total": 0, "all_checks_pass": True},
        "market_coverage": {"mid_e8_cov_pct": 100.0, "mark_cov_pct": 100.0, "index_cov_pct": 100.0, "basis_cov_pct": 100.0, "funding_cov_pct": 100.0, "l1_cov_pct": 100.0, "hawkes_cov_pct": 100.0, "echo_zero": 0, "symbols_count": len(_SYMS), "rows_count": max_p * len(_SYMS), "pulse_gaps": 0, "market_1m_l1_fields": {"key": "min_l1_depth_e8", "unit": "usd_e8", "scale_e8": E8, "equals_min_bid_ask": True, "bid_key": "min_bid_l1_e8", "ask_key": "min_ask_l1_e8"}, "min_l1_by_pulse_sym": l1_map},
        "feeder_status": {"health_count": max_p // 15, "reconnect_count": 0, "reconnect_by_stream": {}, "gaps_gt_90s": 0, "total_gap_seconds": 0.0, "min_health_dt_seconds": 60.0, "max_health_dt_seconds": 60.0, "last_health_detail": {}},
        "portfolios": ports, "trades": all_trades,
        "events": {"cycle_flushes": flushes, "breakeven_decays": bedecs, "drawdown_ladders": [], "flight_blackbox": {"near_liq_10pct": bb_near, "isolated_liquidation": bb_iso, "future_samples_dropped": 0}, "event_counts_by_type": {"cycle_flush": len(flushes), "breakeven_decay": len(bedecs)}},
        "m3_hourly_equity": m3_hr, "m3_hourly_equity_by_tier": m3_tier,
    }


def _run_self_test() -> int:
    snap72, snap89, snap96 = _synth_snap(4320, 720.0), _synth_snap(5361, 893.5), _synth_snap(5760, 960.0)
    mod_a = compute_mod_a(snap96, snap89, snap72)
    mod_b = _call_mod(compute_mod_b, snap96, snap89, snap72)
    mod_c = _call_mod(compute_mod_c, snap96, snap89, snap72)
    p1 = assemble_master_payload(snap96, mod_a, mod_b, mod_c)
    p2 = assemble_master_payload(snap96, mod_a, mod_b, mod_c)
    md1, md2 = render_markdown_report(p1), render_markdown_report(p2)
    with tempfile.TemporaryDirectory() as tmp:
        td = Path(tmp)
        r1 = write_outputs(p1, md1, td / "a1.json", td / "a1.md")
        r2 = write_outputs(p2, md2, td / "a2.json", td / "a2.md")
        assert r1["json_sha256"] == r2["json_sha256"], "JSON nondeterminism"
        assert r1["md_sha256"] == r2["md_sha256"], "MD nondeterminism"
        assert r1["md_bytes"] <= 25_600, f"MD too large: {r1['md_bytes']}"
        assert p1["non_finite_float_count"] == 0, "Non-finite floats found"
        assert p1["integrity"]["max_abs_drift_e8"] == 0, "Non-zero E8 drift"
        assert p1["zero_peeking_firewall"]["prereg_zero_peeking_pass"] is True
        assert b"\r" not in (td / "a1.md").read_bytes(), "CR byte found in MD"
    print(json.dumps({"self_test": "PASS", **r1, "max_abs_drift_e8": p1["integrity"]["max_abs_drift_e8"], "all_checks_pass": p1["integrity"]["all_checks_pass"]}, sort_keys=True))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="VORTEX-ALFA-4.2.1 96.0h K=0 Forensic Master Audit")
    ap.add_argument("--vault-96h", default="data_local/audit_v421_96h/vault_v4_168h")
    ap.add_argument("--vault-89h", default="data_local/audit_v421_89h/vault_v4_168h")
    ap.add_argument("--vault-72h", default="data_local/audit_v421_72h/vault_v4_168h")
    ap.add_argument("--out-json", default="data_local/audit_v421_96h/audit_v421_96h_master.json")
    ap.add_argument("--out-md", default="DOCS/AUDIT_V421_96H_MASTER_REPORT.md")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)
    if args.self_test:
        return _run_self_test()
    snap72 = load_vault(args.vault_72h, lightweight=True)
    snap89 = load_vault(args.vault_89h, lightweight=True)
    snap96 = load_vault(args.vault_96h, lightweight=False)
    mod_a = compute_mod_a(snap96, snap89, snap72)
    mod_b = _call_mod(compute_mod_b, snap96, snap89, snap72)
    mod_c = _call_mod(compute_mod_c, snap96, snap89, snap72)
    payload = assemble_master_payload(snap96, mod_a, mod_b, mod_c)
    md_text = render_markdown_report(payload)
    res = write_outputs(payload, md_text, Path(args.out_json), Path(args.out_md))
    print(json.dumps({**res, "max_abs_drift_e8": payload["integrity"]["max_abs_drift_e8"], "all_checks_pass": payload["integrity"]["all_checks_pass"]}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
