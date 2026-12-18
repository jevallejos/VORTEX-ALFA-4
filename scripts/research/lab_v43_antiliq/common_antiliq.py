"""Frozen V4.3 Lab V2 contract: exact E8 math, causal indexing, forensic parity, and SCAR-LOCK."""
from __future__ import annotations
import bisect, hashlib, json, math, statistics, struct
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

E8, NS_PER_SEC = 100_000_000, 1_000_000_000
NS_PER_MIN, NS_PER_HOUR = 60 * NS_PER_SEC, 3600 * NS_PER_SEC
M_CUM_LIVE, M_CUM_RESEARCH_PREV, M_CUM_RESEARCH_NEW_V2, M_CUM_RESEARCH = 329, 388, 3, 391
DEFAULT_OOS_SPLIT_PULSE = 4320
PE_BREAKEVEN_PCT, NEAR_LIQ_10PCT_MAE_BPS, LIQUIDATION_ADVERSE_BPS = 47.86, 944.5, 1944.5
FRICTION_BPS_X10: dict[str, int] = {"taker_0": 55, "taker_5": 105, "taker_10": 155, "maker_0": 20}
PRIMARY_FRICTION: str = "taker_5"
INIT_CAP_E8: dict[str, int] = {"Tier100": 100 * E8, "Tier200": 200 * E8, "Tier1000": 1000 * E8, "Tier2000": 2000 * E8}
TIERS_ORDER: tuple[str, ...] = ("Tier100", "Tier200", "Tier1000", "Tier2000")
ARM_DIR_BY_NAME: dict[str, str] = {
    "M1Ref": "M1_Ref", "M1CycleV1": "M1_CycleV1", "M1CycleV2": "M1_CycleV2", "M1FortressV3": "M1_FortressV3",
    "M3Ref": "M3_Ref", "M3CycleV1": "M3_CycleV1", "M3CycleV2": "M3_CycleV2",
    "M4Ref": "M4_Ref", "M4CycleV1": "M4_CycleV1", "M4CycleV2": "M4_CycleV2", "M4FortressV3": "M4_FortressV3",
}
DIR_TO_ARM_NAME: dict[str, str] = {v: k for k, v in ARM_DIR_BY_NAME.items()}
F3_ARMS: tuple[str, ...] = ("M1FortressV3", "M4FortressV3")
V1_ARMS: tuple[str, ...] = ("M1CycleV1", "M4CycleV1")
V2_ARMS: tuple[str, ...] = ("M1CycleV2", "M4CycleV2")
REF_ARMS: tuple[str, ...] = ("M1Ref", "M4Ref")
M3_ARMS: tuple[str, ...] = ("M3Ref", "M3CycleV1", "M3CycleV2")
CF_M1M4_ARMS: tuple[str, ...] = ("M1FortressV3", "M4FortressV3", "M1CycleV1", "M4CycleV1", "M1CycleV2", "M4CycleV2")
DEDUP_EX_V2_CF_ARMS: tuple[str, ...] = ("M1FortressV3", "M4FortressV3", "M1CycleV1", "M4CycleV1")
EPISTEMIC_TAGS: tuple[str, ...] = ("[EMPIRICAL_REAL_72H]", "[COUNTERFACTUAL_E8]", "[BOUNDED_OHLC_1M_PROXY]")
SCAR_LOCK_FORBIDDEN_RULES: frozenset[str] = frozenset({
    "VC80", "VC90", "POSTVC_40", "POSTVC_50", "DUAL_30M", "DUAL_60M", "A24_MED2H_LE_60",
    "Q_FIX_1H", "Q_FIX_2H", "Q_FIX_4H", "Q3", "BASIS_GT_200_EX_EDEN", "GLOBAL_FUNDING_VETO",
    "GLOBAL_SPREAD_VETO", "GLOBAL_MIN_BID_L1", "PARTIAL_PRUNE_TOP1_24H", "CYCLE_CAP_45", "CYCLE_CAP_50",
    "UNIT_PRUNE", "BLIND_STOP_200", "BLIND_STOP_300", "BLIND_STOP_500",
    "A24_DUAL_REL", "A24_AFTERSHOCK_6H_55", "A24_STREAK_120M", "CPE_OFI_FLOW", "CPE_BALLISTIC_SPEED",
    "SYS_BTC_4H_150", "SYS_BREADTH_4H_70", "SYS_COMBO_BREADTH_STRESS", "SYS_PORT_STRESS_3X300",
})
CLOSED_VARIANT_CATALOG: dict[str, tuple[str, ...]] = {
    "1A": ("A24_STREAK_60M", "SYM_DIR_DRIFT_6H_600"),
    "1B": ("CPE_L1_COLLAPSE", "CPE_COMBO_L1_FLOW", "CPE_DEAD_BOUNCE_945"),
    "1C": ("SYS_SIDE_HEAT_6PCT",),
}
_WALLET_KEYS = frozenset({"op_wallet_e8", "wallet_e8", "op_wallet", "realized_net_e8", "init_cap_e8", "initial_capital_e8", "drift_e8"})

def assert_scar_lock_clean(candidate_ids: list[str] | tuple[str, ...], raise_on_fail: bool = False) -> bool:
    """Return True iff zero candidate IDs match SCAR_LOCK_FORBIDDEN_RULES."""
    forb = {r.upper() for r in SCAR_LOCK_FORBIDDEN_RULES}
    for cid in candidate_ids:
        norm = str(cid).strip().upper()
        parts = {p for p in norm.replace("+", " ").replace("-", "_").split() if p}
        if norm in forb or any(f in parts for f in forb) or any(norm.startswith(f + "_") or norm.endswith("_" + f) for f in forb):
            if raise_on_fail: raise ValueError(f"SCAR-LOCK violation: forbidden rule in {cid!r}")
            return False
    return True

def div_trunc(num: int, den: int) -> int:
    """Truncated integer division toward zero matching Rust i128 `/`."""
    if den == 0: raise ZeroDivisionError("division by zero in div_trunc")
    q = abs(int(num)) // abs(int(den))
    return -q if ((num < 0) ^ (den < 0)) else q

def f32_round(val: float) -> float:
    """Round float64 to exact IEEE-754 float32 precision and return as float."""
    return float(struct.unpack("f", struct.pack("f", float(val)))[0])

def e8_to_usd(val_e8: int) -> float:
    """Convert E8 integer ledger amount to USD float rounded to 6 decimals."""
    return round(float(val_e8) / float(E8), 6)

def ns_to_iso_utc(ts_ns: int) -> str:
    """Format epoch nanoseconds as compact ISO-8601 UTC string."""
    return datetime.fromtimestamp(float(ts_ns) / float(NS_PER_SEC), tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def compute_early_close_e8(side: str, qty_e8: int, entry_px_e8: int, exit_px_e8: int, fee_in_e8: int, funding_e8: int, exit_bps_x10: int = 105) -> dict[str, int]:
    """Compute exact E8 close PnL matching live Rust: net = gross - fee_in - fee_out - funding."""
    diff = (int(exit_px_e8) - int(entry_px_e8)) if side == "Long" else (int(entry_px_e8) - int(exit_px_e8))
    gross_e8 = div_trunc(diff * int(qty_e8), E8)
    fee_out_e8 = div_trunc(div_trunc(abs(int(exit_px_e8)) * abs(int(qty_e8)), E8) * int(exit_bps_x10), 100_000)
    net_e8 = gross_e8 - int(fee_in_e8) - fee_out_e8 - int(funding_e8)
    return {"gross_e8": gross_e8, "fee_out_e8": fee_out_e8, "net_e8": net_e8, "red_cost_e8": max(0, -net_e8)}

def check_e8_drift(init_cap_e8: int, wallet_e8: int, vault_locked_e8: int, realized_net_e8: int) -> int:
    """Verify exact ledger identity: (OpWallet + VaultLocked) - (InitCap + RealizedNet) == 0."""
    return (int(wallet_e8) + int(vault_locked_e8)) - (int(init_cap_e8) + int(realized_net_e8))

def open_position_censor_e8(pos: dict[str, Any]) -> dict[str, int]:
    """Compute exact integer E8 censoring bounds (opt, neu, pes) for an open EOF position."""
    ep, q, mk = int(pos.get("entry_px_e8", 0)), int(pos.get("qty_e8", 0)), int(pos.get("mark_px_e8", 0))
    lq, tp, up, side = int(pos.get("liq_px_e8", 0)), int(pos.get("tp_px_e8", 0)), int(pos.get("upnl_e8", 0)), str(pos.get("side", ""))
    if ep <= 0 or q <= 0 or tp <= 0 or lq <= 0 or mk <= 0 or side not in ("Long", "Short"):
        fin = div_trunc(div_trunc(abs(ep) * abs(q), E8) * 20, 100_000) if ep > 0 and q > 0 else 0
        return {"fee_in_e8": fin, "est_fund_eof_e8": 0, "scen_opt": up, "scen_neu": up, "scen_pes": max(up, 0)}
    gross = div_trunc(((mk - ep) if side == "Long" else (ep - mk)) * q, E8)
    fin = int(pos["fee_in_e8"]) if pos.get("fee_in_e8") is not None else div_trunc(div_trunc(ep * q, E8) * 20, 100_000)
    fund = gross - fin - up
    l55 = compute_early_close_e8(side, q, ep, lq, fin, fund, 55)["net_e8"]
    t20 = compute_early_close_e8(side, q, ep, tp, fin, fund, 20)["net_e8"]
    so, sn, sp = min(up, l55), up, max(up, t20)
    if not (so <= sn <= sp): raise ValueError("Censoring scenario monotonicity violated")
    return {"fee_in_e8": fin, "est_fund_eof_e8": fund, "scen_opt": so, "scen_neu": sn, "scen_pes": sp}

def cluster_independent_events(records: list[dict[str, Any]], ts_key: str = "signal_ts_ns", window_secs: float = 1800.0) -> list[dict[str, Any]]:
    """Single-linkage cluster events per (symbol, side) within <= window_secs into n_eff events."""
    win_ns = int(round(window_secs * NS_PER_SEC)); by_ss: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for rec in records: by_ss.setdefault((str(rec["symbol"]), str(rec["side"])), []).append(rec)
    clusters: list[list[dict[str, Any]]] = []
    for key in sorted(by_ss):
        grp = sorted(by_ss[key], key=lambda r: (int(r[ts_key]), str(r.get("arm", "")), str(r.get("tier", "")), int(r.get("trade_id", 0))))
        cur: list[dict[str, Any]] = []; last_ts = -10**20
        for rec in grp:
            ts = int(rec[ts_key])
            if not cur or (ts - last_ts) <= win_ns: cur.append(rec)
            else: clusters.append(cur); cur = [rec]
            last_ts = ts
        if cur: clusters.append(cur)
    clusters.sort(key=lambda g: (min(int(r[ts_key]) for r in g), str(g[0]["symbol"]), str(g[0]["side"])))
    return [{"event_id": f"E{idx:02d}", "symbol": str(g[0]["symbol"]), "side": str(g[0]["side"]), "first_ts_ns": min(int(r[ts_key]) for r in g), "last_ts_ns": max(int(r[ts_key]) for r in g), "count": len(g), "arms": sorted({str(r.get("arm", "")) for r in g})} for idx, g in enumerate(clusters, 1)]

def assign_segment(pulse: int, oos_split_pulse: int | None) -> str:
    """Assign pulse strictly to TRAIN_DEV (<= split) or BLIND_OOS (> split)."""
    return "TRAIN_DEV" if (oos_split_pulse is None or int(pulse) <= int(oos_split_pulse)) else "BLIND_OOS"

def trade_key(trade: dict[str, Any]) -> tuple[str, str, int]:
    """Return canonical unique trade key (arm, tier, trade_id)."""
    return (str(trade["arm"]), str(trade["tier"]), int(trade["trade_id"]))

def replay_entry_veto_e8(trades: list[dict[str, Any]], blocked_trade_keys: set[tuple[str, str, int]], open_positions: list[dict[str, Any]] | None = None, blocked_open_indices: set[int] | None = None) -> dict[str, Any]:
    """Replay entry-veto counterfactual with exact per-(arm, tier) E8 conservation (drift=0)."""
    bw: dict[tuple[str, str], int] = {}; br: dict[tuple[str, str], int] = {}; cw: dict[tuple[str, str], int] = {}; cr: dict[tuple[str, str], int] = {}
    max_drift = av_liq_e8 = tp_b = tp_s = tp_e8 = blk_cnt = 0; lb: list[dict[str, Any]] = []; lc: list[dict[str, Any]] = []
    for t in trades:
        at = (str(t["arm"]), str(t["tier"])); icap = INIT_CAP_E8.get(at[1], 100 * E8)
        if at not in bw: bw[at] = cw[at] = icap; br[at] = cr[at] = 0
        net = int(t["net_e8"]); bw[at] += net; br[at] += net; is_blk = trade_key(t) in blocked_trade_keys
        if is_blk: blk_cnt += 1
        else: cw[at] += net; cr[at] += net
        max_drift = max(max_drift, abs(check_e8_drift(icap, bw[at], 0, br[at])), abs(check_e8_drift(icap, cw[at], 0, cr[at])))
        er = t.get("exit_reason")
        if er == "IsolatedLiquidation":
            lb.append(t)
            if is_blk: av_liq_e8 += max(0, -net)
            else: lc.append(t)
        elif er == "TakeProfitSv":
            tp_b += 1
            if is_blk: tp_s += 1; tp_e8 += net
    r_delta = sum(cr.values()) - sum(br.values()); bo_idx = blocked_open_indices or set(); op_l = open_positions or []
    bo_upnl = sum(int(op_l[i]["upnl_e8"]) for i in bo_idx if 0 <= i < len(op_l))
    bo_pes = sum(open_position_censor_e8(op_l[i])["scen_pes"] for i in bo_idx if 0 <= i < len(op_l))
    mtm_d, mtm_pes = r_delta - bo_upnl, r_delta - bo_pes; neb, nec = len(cluster_independent_events(lb)), len(cluster_independent_events(lc))
    return {
        "trades_base": len(trades), "trades_blocked": blk_cnt, "liqs_base": len(lb), "liqs_cf": len(lc), "liqs_avoided": len(lb) - len(lc),
        "n_eff_base": neb, "n_eff_cf": nec, "n_eff_avoided": neb - nec, "avoided_liq_e8": av_liq_e8, "avoided_liq_usd": round(av_liq_e8 / E8, 4),
        "tp_base": tp_b, "tp_sacrificed_cnt": tp_s, "tp_sac_pct": round((100.0 * tp_s / tp_b) if tp_b > 0 else 0.0, 4), "tp_sac_e8": tp_e8,
        "tp_sac_usd": round(tp_e8 / E8, 4), "realized_delta_e8": r_delta, "realized_delta_usd": round(r_delta / E8, 4),
        "blocked_open_cnt": len(bo_idx), "blocked_open_upnl_e8": bo_upnl, "blocked_open_upnl_usd": round(bo_upnl / E8, 4),
        "blocked_open_pes_e8": bo_pes, "mtm_delta_e8": mtm_d, "mtm_delta_usd": round(mtm_d / E8, 4),
        "mtm_delta_pes_e8": mtm_pes, "mtm_delta_pes_usd": round(mtm_pes / E8, 4), "max_abs_drift_e8": max_drift,
    }

def eval_loso_entry_veto(trades: list[dict[str, Any]], blocked_trade_keys: set[tuple[str, str, int]], open_positions: list[dict[str, Any]] | None = None, blocked_open_indices: set[int] | None = None) -> dict[str, Any]:
    """Evaluate Global, Ex-EDEN, Ex-RIVER, and Leave-One-Symbol-Out across liquidated symbols."""
    op_l = open_positions or []; blk_o = blocked_open_indices or set(); liq_syms = sorted({str(t["symbol"]) for t in trades if t.get("exit_reason") == "IsolatedLiquidation"})
    out: dict[str, Any] = {"Global": replay_entry_veto_e8(trades, blocked_trade_keys, op_l, blk_o)}
    for sym in ["EDENUSDT", "RIVERUSDT"] + [s for s in liq_syms if s not in ("EDENUSDT", "RIVERUSDT")]:
        t_sub = [t for t in trades if t["symbol"] != sym]; imap = [i for i, p in enumerate(op_l) if p["symbol"] != sym]
        out[f"Ex-{sym.replace('USDT', '')}"] = replay_entry_veto_e8(t_sub, blocked_trade_keys, [op_l[i] for i in imap], {j for j, o in enumerate(imap) if o in blk_o})
    return out

def resolve_vault_dir(base_dir: str | Path) -> Path:
    """Resolve snapshot root to the directory holding latest_state.json / market_1m.jsonl."""
    p = Path(base_dir)
    if (p / "latest_state.json").exists() or (p / "market_1m.jsonl").exists(): return p
    if (p / "vault_v4_168h").exists(): return p / "vault_v4_168h"
    raise FileNotFoundError(f"Cannot resolve vault directory under {p}")

def iter_jsonl(path: Path) -> Iterator[dict[str, Any]]:
    """Stream JSON objects line by line in O(1) RAM."""
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            if line.strip(): yield json.loads(line)

def load_arm_trades(vault_dir: Path, arm_names: tuple[str, ...]) -> list[dict[str, Any]]:
    """Load trades for specified arms sorted deterministically by (signal_ts_ns, arm, tier, trade_id)."""
    rows: list[dict[str, Any]] = []
    for arm in arm_names:
        tp = vault_dir / ARM_DIR_BY_NAME.get(arm, arm) / "trades.jsonl"
        if tp.exists(): rows.extend(iter_jsonl(tp))
    rows.sort(key=lambda r: (int(r["signal_ts_ns"]), str(r["arm"]), str(r["tier"]), int(r["trade_id"])))
    return rows

def load_latest_state(vault_dir: Path) -> dict[str, Any]:
    """Load latest_state.json from resolved vault directory."""
    return json.loads((vault_dir / "latest_state.json").read_text(encoding="utf-8"))

def load_minute_timeline(vault_dir: Path) -> dict[str, Any]:
    """Load causal 1m pulse/mid/sigma/L1 timeline from market_1m.jsonl or V4.1 regime_1m.jsonl."""
    pulses: list[int] = []; ts_ns: list[int] = []; corrupt = 0
    mid_e8: dict[str, list[int]] = {}; sigma_bps: dict[str, list[float]] = {}; min_bid_l1_e8: dict[str, list[int]] = {}; min_ask_l1_e8: dict[str, list[int]] = {}
    mpath = vault_dir / "market_1m.jsonl"
    if mpath.exists():
        with mpath.open("r", encoding="utf-8") as fh:
            for line in fh:
                if not line.strip(): continue
                try: obj = json.loads(line)
                except json.JSONDecodeError: corrupt += 1; continue
                idx = len(pulses); pulses.append(int(obj["pulse_seq"])); ts_ns.append(int(obj["ts_ns"]))
                for s in obj.get("symbols", ()):
                    sym = str(s["symbol"])
                    mid_e8.setdefault(sym, [0] * idx).append(int(s.get("close_mid_e8") or s.get("mid_e8") or 0))
                    sigma_bps.setdefault(sym, [0.0] * idx).append(float(s.get("sigma_60s_bps", 0.0)))
                    min_bid_l1_e8.setdefault(sym, [0] * idx).append(int(s.get("min_bid_l1_e8") or s.get("bid_l1_e8") or 0))
                    min_ask_l1_e8.setdefault(sym, [0] * idx).append(int(s.get("min_ask_l1_e8") or s.get("ask_l1_e8") or 0))
                for sym in mid_e8:
                    if len(mid_e8[sym]) <= idx:
                        mid_e8[sym].append(mid_e8[sym][-1] if mid_e8[sym] else 0); sigma_bps[sym].append(sigma_bps[sym][-1] if sigma_bps[sym] else 0.0)
                        min_bid_l1_e8[sym].append(0); min_ask_l1_e8[sym].append(0)
    else:
        for adir in ("M1_CycleV1", "M3_CycleV1", "M4_CycleV1"):
            rp = vault_dir / adir / "regime_1m.jsonl"
            for idx, obj in enumerate(iter_jsonl(rp)) if rp.exists() else ():
                if len(pulses) <= idx: pulses.append(int(obj["pulse_seq"])); ts_ns.append(int(obj["ts_ns"]))
                for s in obj.get("symbols", ()):
                    sym = str(s["symbol"]); am = mid_e8.setdefault(sym, [0] * idx); asg = sigma_bps.setdefault(sym, [0.0] * idx); ab = min_bid_l1_e8.setdefault(sym, [0] * idx); aa = min_ask_l1_e8.setdefault(sym, [0] * idx)
                    if len(am) == idx:
                        am.append(int(s.get("mid_e8") or 0)); asg.append(float(s.get("sigma_60s_bps", 0.0))); ab.append(int(s.get("min_bid_l1_e8") or 0)); aa.append(int(s.get("min_ask_l1_e8") or 0))
    pulse_gaps = (sum(max(0, pulses[i] - pulses[i - 1] - 1) for i in range(1, len(pulses))) + (1 if pulses and pulses[0] != 1 else 0)) if pulses else 0
    return {"pulses": pulses, "ts_ns": ts_ns, "mid_e8": mid_e8, "sigma_bps": sigma_bps, "min_bid_l1_e8": min_bid_l1_e8, "min_ask_l1_e8": min_ask_l1_e8, "has_btc_price": "BTCUSDT" in mid_e8, "p_min": pulses[0] if pulses else 0, "p_max": pulses[-1] if pulses else 0, "pulse_gaps": pulse_gaps, "corrupt_lines": corrupt}

def _find_portfolio_dicts(obj: Any, out: list[dict[str, Any]]) -> None:
    if isinstance(obj, dict):
        if len(_WALLET_KEYS & obj.keys()) >= 2 or ("drift_e8" in obj and ("tier" in obj or "arm" in obj or "op_wallet_e8" in obj or "wallet_e8" in obj)):
            out.append(obj); return
        for k, v in obj.items():
            if k != "open_positions": _find_portfolio_dicts(v, out)
    elif isinstance(obj, list):
        for v in obj: _find_portfolio_dicts(v, out)

def _nested_vault_e8(obj: Any) -> int:
    if isinstance(obj, dict):
        return sum(val if isinstance(val, int) and not isinstance(val, bool) and any(t in k.lower() for t in ("vault", "treasury", "locked", "swept")) else (_nested_vault_e8(val) if isinstance(val, (dict, list)) else 0) for k, val in obj.items())
    return sum(_nested_vault_e8(x) for x in obj) if isinstance(obj, list) else 0

def _portfolio_drift_e8(p: dict[str, Any], sweeps: dict[tuple[str, str], int] | None = None) -> int:
    if "drift_e8" in p: return abs(int(p["drift_e8"]))
    wk = next((k for k in ("op_wallet_e8", "wallet_e8", "op_wallet") if k in p), None)
    if wk is None: return 0
    arm, tier = str(p.get("arm", "")), str(p.get("tier", "Tier100"))
    icap = int(p.get("init_cap_e8", p.get("initial_capital_e8", INIT_CAP_E8.get(tier, 100 * E8))))
    locked = _nested_vault_e8(p) or (sweeps or {}).get((arm, tier), 0)
    real = int(p.get("realized_net_e8", p.get("realized_pnl_e8", p.get("net_realized_e8", 0))))
    return abs(check_e8_drift(icap, int(p[wk]), locked, real))

def verify_snapshot_forensic_parity(vault_dir: Path, timeline: dict[str, Any]) -> dict[str, Any]:
    """Verify snapshot integrity: run_id, pulses >= 4320, 44 portfolios, 0 gaps, 0 corrupt, E8 drift=0."""
    vdir = resolve_vault_dir(vault_dir); ls = load_latest_state(vdir); ports: list[dict[str, Any]] = []; _find_portfolio_dicts(ls, ports)
    sweeps: dict[tuple[str, str], int] = {}; corrupt = int(timeline.get("corrupt_lines", 0)); t_drift = snap_cnt = snap_diff = 0
    for arm, adir in ARM_DIR_BY_NAME.items():
        for fn in ("trades.jsonl", "events.jsonl", "open_snap_15m.jsonl"):
            fp = vdir / adir / fn
            if not fp.exists(): continue
            with fp.open("r", encoding="utf-8") as fh:
                for ln in fh:
                    if not ln.strip(): continue
                    try: obj = json.loads(ln)
                    except json.JSONDecodeError: corrupt += 1; continue
                    if fn == "trades.jsonl": t_drift = max(t_drift, abs(int(obj.get("drift_e8", 0))))
                    elif fn == "events.jsonl":
                        et, tier = str(obj.get("event_type", "")).lower(), obj.get("tier")
                        if tier and "vault" in et and "sweep" in et:
                            amt = next((int(v) for k, v in obj.items() if isinstance(v, int) and not isinstance(v, bool) and k.endswith("_e8") and any(t in k.lower() for t in ("amount", "swept", "sweep", "vault"))), 0)
                            sweeps[(arm, str(tier))] = sweeps.get((arm, str(tier)), 0) + amt
                    elif fn == "open_snap_15m.jsonl":
                        snap_cnt += 1
                        for k in ("drift_e8", "identity_diff_e8", "max_abs_drift_e8"):
                            if k in obj: snap_diff = max(snap_diff, abs(int(obj[k])))
                        sub: list[dict[str, Any]] = []; _find_portfolio_dicts(obj, sub)
                        for item in sub: snap_diff = max(snap_diff, _portfolio_drift_e8(item, sweeps))
    p_drift = max((_portfolio_drift_e8(p, sweeps) for p in ports), default=0); pulses = timeline["pulses"]; gaps = int(timeline.get("pulse_gaps", 0)); md = max(p_drift, t_drift, snap_diff)
    ok = bool(ls.get("run_id")) and len(pulses) >= DEFAULT_OOS_SPLIT_PULSE and len(ports) == 44 and gaps == 0 and corrupt == 0 and md == 0
    return {"run_id": ls.get("run_id"), "p_min": int(timeline["p_min"]), "p_max": int(timeline["p_max"]), "pulses_count": len(pulses), "pulses_ge_4320": bool(len(pulses) >= DEFAULT_OOS_SPLIT_PULSE and int(timeline["p_max"]) >= DEFAULT_OOS_SPLIT_PULSE), "pulse_gaps": gaps, "portfolios_count": len(ports), "portfolios_expected": 44, "portfolios_max_abs_drift_e8": p_drift, "trades_max_abs_drift_e8": t_drift, "open_snap_15m_snaps_total": snap_cnt, "open_snap_15m_max_abs_diff_e8": snap_diff, "corrupt_jsonl_lines": corrupt, "max_abs_drift_e8": md, "parity_ok": ok}

def strict_prev_idx(ts_ns: int, ts_list: list[int]) -> int:
    """Return highest bar index i with ts_list[i] < ts_ns strictly (zero-lookahead), or -1."""
    return bisect.bisect_left(ts_list, int(ts_ns)) - 1

def pulse_for_ts(ts_ns: int, ts_list: list[int], pulses: list[int]) -> int:
    """Map timestamp to active pulse_seq (latest pulse with ts <= ts_ns, clamped to first)."""
    return int(pulses[max(0, bisect.bisect_right(ts_list, int(ts_ns)) - 1)]) if pulses else 0

def holm_bonferroni_t_crit(m_cum: int, alpha: float = 0.01) -> float:
    """Two-sided Bonferroni/Holm step-down z_crit = Phi^-1(1 - alpha / (2 * M_cum))."""
    return round(float(statistics.NormalDist().inv_cdf(1.0 - float(alpha) / (2.0 * float(max(1, int(m_cum)))))), 4)

def canonical_json_bytes(obj: Any) -> bytes:
    """Serialize object deterministically as sorted canonical UTF-8 JSON bytes."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")

def sha256_bytes(data: bytes) -> str:
    """Compute lowercase hexadecimal SHA-256 digest."""
    return hashlib.sha256(data).hexdigest()

def assert_no_nan_inf(obj: Any, path: str = "root") -> None:
    """Recursively verify zero NaN or Inf values exist in JSON structure."""
    if isinstance(obj, float) and not math.isfinite(obj): raise ValueError(f"Non-finite float at {path}: {obj!r}")
    if isinstance(obj, dict):
        for k, v in obj.items(): assert_no_nan_inf(v, f"{path}.{k}")
    elif isinstance(obj, (list, tuple)):
        for i, v in enumerate(obj): assert_no_nan_inf(v, f"{path}[{i}]")
