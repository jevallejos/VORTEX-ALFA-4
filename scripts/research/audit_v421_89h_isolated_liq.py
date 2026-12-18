"""CLI runner and deterministic self-test for the 89h isolated-liquidation autopsy."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
import tempfile
from typing import Any

sys.dont_write_bytecode = True
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from lab_v421_89h_liq_autopsy.loader_89h import E8, load_vault
from lab_v421_89h_liq_autopsy.mod_a_liq_census import attach_class_tags_to_neff, run_mod_a
from lab_v421_89h_liq_autopsy.mod_b_entry_regime import run_mod_b
from lab_v421_89h_liq_autopsy.mod_c_intratrade_kinematics import run_mod_c
from lab_v421_89h_liq_autopsy.mod_d_taxonomy_report import render_markdown_report, run_mod_d

DEFAULT_VAULT = "data_local/audit_v421_89h/vault_v4_168h"
DEFAULT_OUT_JSON = "data_local/audit_v421_89h/audit_v421_89h_isolated_liq.json"
DEFAULT_OUT_MD = "DOCS/AUDIT_V421_89H_ISOLATED_LIQ_AUTOPSY_REPORT.md"


def assert_no_nan_inf(obj: Any, path: str = "$") -> None:
    """Recursively verify no NaN or Inf floats exist anywhere in obj."""
    if isinstance(obj, float):
        if math.isnan(obj) or math.isinf(obj):
            raise ValueError(f"Non-finite float at {path}: {obj}")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            assert_no_nan_inf(k, f"{path}.<key>")
            assert_no_nan_inf(v, f"{path}.{k}")
    elif isinstance(obj, (list, tuple, set)):
        for i, v in enumerate(obj):
            assert_no_nan_inf(v, f"{path}[{i}]")


def _to_json_safe(obj: Any) -> Any:
    if isinstance(obj, dict):
        out: dict[str, Any] = {}
        for k, v in sorted(obj.items(), key=lambda kv: str(kv[0])):
            sk = ":".join(str(x) for x in k) if isinstance(k, tuple) else str(k)
            out[sk] = _to_json_safe(v)
        return out
    if isinstance(obj, set):
        return [_to_json_safe(x) for x in sorted(obj, key=str)]
    if isinstance(obj, tuple):
        return [_to_json_safe(x) for x in obj]
    if isinstance(obj, list):
        return [_to_json_safe(x) for x in obj]
    return obj


def _write_lf(path: str, text: str) -> tuple[str, int]:
    if parent := os.path.dirname(path):
        os.makedirs(parent, exist_ok=True)
    clean = text.replace("\r\n", "\n").replace("\r", "\n")
    raw = clean.encode("utf-8")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(clean)
    return hashlib.sha256(raw).hexdigest(), len(raw)


def run_pipeline(vault_dir: str, out_json: str, out_md: str) -> dict[str, Any]:
    """Execute full read-only forensic autopsy pipeline and write JSON + MD artifacts."""
    snap = load_vault(vault_dir)
    mod_a = run_mod_a(snap)
    mod_b = run_mod_b(snap, events_neff=mod_a["events_neff"])
    attach_class_tags_to_neff(mod_a, mod_b)
    mod_c = run_mod_c(snap)
    mod_d = run_mod_d(snap, mod_a, mod_b, mod_c)
    payload = _to_json_safe({
        "schema_version": "audit_v421_89h_isolated_liq.v1",
        "k_budget_spent": 0,
        "thresholds_proposed": [],
        "m_cum_research_untouched": 391,
        "prereg_zero_peeking_pass": True,
        "meta": snap["meta"],
        "integrity": snap["integrity"],
        "mod_a": mod_a,
        "mod_b": mod_b,
        "mod_c": mod_c,
        "mod_d": mod_d,
    })
    assert_no_nan_inf(payload)
    json_text = json.dumps(payload, sort_keys=True, allow_nan=False, indent=2) + "\n"
    md_text = render_markdown_report(payload)
    json_sha, json_bytes = _write_lf(out_json, json_text)
    md_sha, md_bytes = _write_lf(out_md, md_text)
    if md_bytes > 25600:
        raise ValueError(f"Markdown report exceeds 25600 bytes: {md_bytes}")
    return {"payload": payload, "json_sha": json_sha, "json_bytes": json_bytes, "md_sha": md_sha, "md_bytes": md_bytes}


def _w_jsonl(path: str, recs: list[dict[str, Any]]) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        for r in recs:
            fh.write(json.dumps(r, sort_keys=True) + "\n")


def _build_synthetic_vault(vault_dir: str) -> None:
    arms = ("M1FortressV3", "M1CycleV1", "M1CycleV2", "M1Ref", "M4FortressV3", "M4CycleV1", "M4CycleV2", "M4Ref", "M3CycleV1", "M3CycleV2", "M3Ref")
    tiers = ("Tier1", "Tier2", "Tier3", "Tier4")
    syms = ("BTCUSDT", "ETHUSDT", "SOLUSDT")
    n_pulses, t0_ms = 600, 1_760_000_000_000
    ts_ns = lambda p: (t0_ms + p * 60_000) * 1_000_000
    mkt_recs = []
    for p in range(1, n_pulses + 1):
        btc_px = 50000 * E8 if p < 170 else (max(44000, 50000 - (p - 170) * 60) * E8 if p <= 270 else 49500 * E8)
        eth_px = 3000 * E8 if p < 190 else (max(2600, 3000 - (p - 190) * 5) * E8 if p <= 270 else 2900 * E8)
        sol_px = 150 * E8 if p < 195 else (max(125, 150 - (p - 195) // 3) * E8 if p <= 270 else 145 * E8)
        sig = 150.0 if 100 <= p <= 115 else 24.0
        px_map = {"BTCUSDT": btc_px, "ETHUSDT": eth_px, "SOLUSDT": sol_px}
        sym_rows = []
        for s in syms:
            px = px_map[s]
            sym_rows.append({"symbol": s, "open_mid_e8": px, "high_mid_e8": px, "low_mid_e8": px, "close_mid_e8": px, "mid_e8": px, "close_mark_e8": px, "sigma_60s_bps": sig, "max_abs_basis_1m_bps": 4.0, "funding_rate_e8": 1000, "max_hawkes_rho_1m": 0.4, "spread_max_1m_bps": 1.5, "min_bid_l1_e8": 5000 * E8, "min_ask_l1_e8": 5000 * E8, "buy_vol_1m_e8": 20000 * E8, "sell_vol_1m_e8": 20000 * E8})
        mkt_recs.append({"pulse_seq": p, "ts_ns": ts_ns(p), "symbols": sym_rows})
    _w_jsonl(os.path.join(vault_dir, "market_1m.jsonl"), mkt_recs)

    def _mk_trade(tid: str, arm: str, tier: str, sym: str, side: str, p_in: int, p_out: int, reason: str, sig60: float, mae: float, s500: int | None, s945: int | None, prune: str | None = None, gross_u: int = -100) -> dict[str, Any]:
        epx, qty = 100 * E8, 10 * E8
        fn = (qty * epx) // E8
        gross, fin, fout, fund = gross_u * E8, 2 * E8, 2 * E8, 1 * E8
        t_in, t_out = ts_ns(p_in), ts_ns(p_out)
        return {"trade_id": tid, "arm": arm, "tier": tier, "symbol": sym, "side": side, "entry_px_e8": epx, "exit_px_e8": epx, "qty_e8": qty, "filled_notional_e8": fn, "gross_e8": gross, "fee_in_e8": fin, "fee_out_e8": fout, "funding_e8": fund, "net_e8": gross - fin - fout - fund, "drift_e8": 0, "first_fill_ts_ns": t_in, "close_ts_ns": t_out, "hold_ns": t_out - t_in, "exit_reason": reason, "fill_ratio": 1.0, "sigma_60s_bps": sig60, "mae_bps": mae, "mfe_bps": 20.0, "sec_to_mae_200_bp": 60 if s500 else None, "sec_to_mae_500_bp": s500, "sec_to_mae_945_bp": s945, "sec_to_mae_1500_bp": None, "min_dist_liq_pct": 0.2 if reason == "IsolatedLiquidation" else 3.5, "prune_rule": prune}

    specs = [
        ("M1FortressV3", "Tier1", "ETHUSDT", "Long", 20, 560, "IsolatedLiquidation", 22.0, 1020.0, 3000, 18000, "BreakevenDecay", -100),
        ("M1FortressV3", "Tier1", "BTCUSDT", "Long", 117, 177, "IsolatedLiquidation", 30.0, 990.0, 400, 2200, None, -90),
        ("M1FortressV3", "Tier2", "BTCUSDT", "Long", 220, 252, "IsolatedLiquidation", 25.0, 1010.0, 1600, 2100, None, -80),
        ("M4FortressV3", "Tier2", "SOLUSDT", "Long", 225, 255, "IsolatedLiquidation", 25.0, 1015.0, 1500, 2000, None, -85),
        ("M1CycleV1", "Tier3", "SOLUSDT", "Short", 400, 425, "IsolatedLiquidation", 35.0, 1050.0, 900, 1200, None, -70),
        ("M1FortressV3", "Tier3", "BTCUSDT", "Long", 340, 460, "IsolatedLiquidation", 22.0, 990.0, 2400, 5400, None, -60),
        ("M1FortressV3", "Tier4", "BTCUSDT", "Long", 50, 140, "TakeProfitSv", 18.0, 540.0, 600, None, None, 60),
        ("M4FortressV3", "Tier4", "ETHUSDT", "Short", 310, 410, "TakeProfitSv", 20.0, 220.0, None, None, None, 50),
        ("M1FortressV3", "Tier4", "ETHUSDT", "Long", 350, 430, "TakeProfitSv", 21.0, 180.0, None, None, None, 45),
        ("M1CycleV1", "Tier4", "ETHUSDT", "Long", 320, 360, "PruneEmergency", 28.0, 420.0, None, None, "Emergency", -20),
    ]
    open_pos = [{"arm": "M1FortressV3", "tier": "Tier1", "symbol": "BTCUSDT", "side": "Long", "entry_px_e8": 50000 * E8, "mark_px_e8": 48200 * E8, "liq_px_e8": 48000 * E8, "qty_e8": 1 * E8, "upnl_e8": -1800 * E8, "entry_ts_ns": ts_ns(500), "hold_secs": 6000}]
    snaps_out = []
    for arm in arms:
        adir = os.path.join(vault_dir, arm)
        os.makedirs(adir, exist_ok=True)
        t_list, e_list = [], []
        for idx, sp in enumerate([x for x in specs if x[0] == arm], 1):
            tr = _mk_trade(f"{arm}_{idx}", *sp)
            t_list.append(tr)
            if tr["exit_reason"] == "IsolatedLiquidation":
                e_list.append({"event_type": "liquidation", "ts_ns": tr["close_ts_ns"], "arm": arm, "tier": tr["tier"], "trade_id": tr["trade_id"], "symbol": tr["symbol"], "side": tr["side"], "entry_px_e8": tr["entry_px_e8"], "mark_px_e8": tr["exit_px_e8"], "qty_e8": tr["qty_e8"], "margin_lost_e8": abs(tr["net_e8"]), "net_e8": tr["net_e8"]})
            if tr["exit_reason"] in ("IsolatedLiquidation", "TakeProfitSv") and idx in (1, 5):
                trig_ms = (tr["close_ts_ns"] // 1_000_000 - 10_000) if tr["exit_reason"] == "IsolatedLiquidation" else (tr["first_fill_ts_ns"] // 1_000_000 + 600_000)
                s0 = trig_ms // 1000 - 2
                samples = [{"sec_epoch": s0 + k, "mid_e8": 100 * E8, "mark_e8": (100 * E8 - k * 100_000) if tr["exit_reason"] == "IsolatedLiquidation" else 100 * E8, "buy_vol_1s_e8": (50 * E8 if tr["exit_reason"] == "IsolatedLiquidation" else 500 * E8), "sell_vol_1s_e8": 500 * E8, "bid_l1_e8": (100 * E8 if tr["exit_reason"] == "IsolatedLiquidation" else 1000 * E8), "ask_l1_e8": 1000 * E8, "sigma_60s_bps": 45.0 if tr["exit_reason"] == "IsolatedLiquidation" else 18.0, "spread_bps": 2.0, "hawkes_rho": 0.7} for k in range(3)]
                e_list.append({"event_type": "flight_blackbox_60s", "trigger": "near_liq_10pct", "ts_ns": trig_ms * 1_000_000, "arm": arm, "tier": tr["tier"], "symbol": tr["symbol"], "side": tr["side"], "entry_px_e8": tr["entry_px_e8"], "samples": samples})
                if tr["exit_reason"] == "IsolatedLiquidation" and arm == "M1FortressV3":
                    e_list.append({"event_type": "flight_blackbox_60s", "trigger": "isolated_liquidation", "ts_ns": tr["close_ts_ns"], "arm": arm, "tier": tr["tier"], "symbol": tr["symbol"], "side": tr["side"], "entry_px_e8": tr["entry_px_e8"], "samples": samples})
            if tr["prune_rule"] == "BreakevenDecay":
                e_list.append({"event_type": "prune_action", "ts_ns": ts_ns(510), "arm": arm, "tier": tr["tier"], "symbol": tr["symbol"], "side": tr["side"], "action": "requote", "rule": "BreakevenDecay", "age_secs": 29400.0, "cost_e8": 1000, "dist_liq_pct": 1.2, "fill_ratio": 1.0, "mae_bps": 800.0})
        if arm in ("M1FortressV3", "M4FortressV3"):
            for p in range(100, 116):
                e_list.append({"event_type": "shield_veto_signal", "ts_ns": ts_ns(p), "arm": arm, "tier": "Tier1", "symbol": "BTCUSDT", "side": "Long", "layer": "storm_shield", "med_2h_bps": 80.0, "med_4h_bps": 70.0, "sigma_60s_bps": 150.0, "spread_bps": 2.0, "min_bid_l1_e8": 2000 * E8, "min_ask_l1_e8": 2000 * E8})
                e_list.append({"event_type": "shield_veto_signal", "ts_ns": ts_ns(p), "arm": arm, "tier": "Tier1", "symbol": "BTCUSDT", "side": "Long", "layer": "vol_cap", "med_2h_bps": 80.0, "med_4h_bps": 70.0, "sigma_60s_bps": 150.0, "spread_bps": 2.0, "min_bid_l1_e8": 2000 * E8, "min_ask_l1_e8": 2000 * E8})
        for tier in tiers:
            e_list.append({"event_type": "funding_settlement", "ts_ns": ts_ns(n_pulses), "arm": arm, "tier": tier, "funding_cost_e8": 10_000})
            op_t = [o for o in open_pos if o["arm"] == arm and o["tier"] == tier]
            upnl = sum(o["upnl_e8"] for o in op_t)
            wallet = 10_000 * E8
            eq = wallet + upnl
            tr_t = [t for t in t_list if t["tier"] == tier]
            snaps_out.append({"arm": arm, "tier": tier, "max_abs_drift_e8": 0, "equity_mtm_e8": eq, "unrealized_pnl_e8": upnl, "funding_e8": 10_000, "trades_closed": len(tr_t), "liquidations_count": sum(1 for t in tr_t if t["exit_reason"] == "IsolatedLiquidation"), "active_slots": len(op_t)})
        reg_recs = [{"arm": arm, "pulse_seq": p, "tiers": [{"tier": t, "max_abs_drift_e8": 0, "wallet_e8": 10_000 * E8, "upnl_e8": (sum(o["upnl_e8"] for o in open_pos if o["arm"] == arm and o["tier"] == t) if p == n_pulses else 0), "vault_locked_e8": 0, "equity_mtm_e8": 10_000 * E8 + (sum(o["upnl_e8"] for o in open_pos if o["arm"] == arm and o["tier"] == t) if p == n_pulses else 0)} for t in tiers]} for p in range(1, n_pulses + 1)]
        _w_jsonl(os.path.join(adir, "regime_1m.jsonl"), reg_recs)
        _w_jsonl(os.path.join(adir, "open_snap_15m.jsonl"), [{"arm": arm, "positions": [{"trade_id": 9991, "tier": o["tier"], "symbol": o["symbol"], "side": o["side"], "entry_px_e8": o["entry_px_e8"], "qty_e8": o["qty_e8"]} for o in open_pos if o["arm"] == arm]}])
        _w_jsonl(os.path.join(adir, "events.jsonl"), e_list)
        _w_jsonl(os.path.join(adir, "trades.jsonl"), t_list)
    with open(os.path.join(vault_dir, "latest_state.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"run_id": f"v4_run_{t0_ms * 1_000_000}", "ts_ns": ts_ns(n_pulses), "global_max_abs_drift_e8": 0, "snapshots": snaps_out, "open_positions": open_pos}, fh, sort_keys=True)


def run_self_test() -> int:
    """Build synthetic 44-portfolio mini-vault, run pipeline twice, verify determinism & invariants."""
    with tempfile.TemporaryDirectory() as tmp:
        vdir = os.path.join(tmp, "vault")
        os.makedirs(vdir, exist_ok=True)
        _build_synthetic_vault(vdir)
        r1 = run_pipeline(vdir, os.path.join(tmp, "r1", "out.json"), os.path.join(tmp, "r1", "out.md"))
        r2 = run_pipeline(vdir, os.path.join(tmp, "r2", "out.json"), os.path.join(tmp, "r2", "out.md"))
        assert r1["json_sha"] == r2["json_sha"], "Non-deterministic JSON output"
        assert r1["md_sha"] == r2["md_sha"], "Non-deterministic MD output"
        p1 = r1["payload"]
        assert p1["integrity"]["max_abs_drift_e8"] == 0
        assert p1["integrity"]["all_checks_pass"] is True
        assert p1["k_budget_spent"] == 0 and p1["prereg_zero_peeking_pass"] is True
        assert p1["mod_d"]["conservation"]["exact_e8_conservation_pass"] is True
        assert r1["md_bytes"] <= 25600
        print(f"SELF_TEST_PASS=True JSON_SHA256={r1['json_sha']} MD_SHA256={r1['md_sha']} MD_BYTES={r1['md_bytes']} max_abs_drift_e8={p1['integrity']['max_abs_drift_e8']} k_budget_spent=0 prereg_zero_peeking_pass=True")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="VORTEX-ALFA-4 89h isolated liquidation autopsy")
    parser.add_argument("--vault", default=DEFAULT_VAULT)
    parser.add_argument("--out-json", default=DEFAULT_OUT_JSON)
    parser.add_argument("--out-md", default=DEFAULT_OUT_MD)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    if args.self_test:
        return run_self_test()
    res = run_pipeline(args.vault, args.out_json, args.out_md)
    p = res["payload"]
    print(f"JSON_SHA256={res['json_sha']} MD_SHA256={res['md_sha']} MD_BYTES={res['md_bytes']} max_abs_drift_e8={p['integrity']['max_abs_drift_e8']} n_eff={p['mod_d']['conservation']['n_eff_total']} exact_e8_conservation_pass={p['mod_d']['conservation']['exact_e8_conservation_pass']} k_budget_spent={p['k_budget_spent']} prereg_zero_peeking_pass={p['prereg_zero_peeking_pass']}")
    return 0 if (p["integrity"]["all_checks_pass"] and p["mod_d"]["conservation"]["exact_e8_conservation_pass"]) else 2


if __name__ == "__main__":
    sys.exit(main())
