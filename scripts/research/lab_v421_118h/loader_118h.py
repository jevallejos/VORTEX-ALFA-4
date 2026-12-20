"""Schema-resilient E8 integer loader for VORTEX-ALFA-4.2.1 118.6h audit."""
from __future__ import annotations

import bisect, json, math, os, re
from typing import Any, Iterator

from lab_v421_118h import ARMS_11, REF_ARMS, SCALE_E8, TIER_W0_E8, TIERS_4

SERIES_7 = ("mid_e8", "mark_e8", "index_e8", "bid_e8", "ask_e8", "vol", "hawkes")
CANON_KINDS = ("events", "latest_state", "market_1m", "open_snap_15m", "regime_1m", "trades")
_ARM_MAP = {**{a.replace("_", ""): a for a in ARMS_11}, **{a: a for a in ARMS_11}, **{a.replace("_", "").lower(): a for a in ARMS_11}}
_TIER_MAP = {"100": "Tier100", "200": "Tier200", "1000": "Tier1000", "2000": "Tier2000"}
_MAE_KS = ("sec_to_mae_200_bp", "sec_to_mae_500_bp", "sec_to_mae_945_bp", "sec_to_mae_1500_bp")
_PID_KS, _ETS_KS = ("pos_id", "pos_key", "position_id", "trade_id", "id"), ("entry_ts_ns", "first_fill_ts_ns", "entry_ts", "opened_at_ns", "open_ts_ns")
_SYM_KS, _SIDE_KS = ("symbol", "sym", "ticker"), ("side", "direction")
_TR_FLTS = (("mae_bps", ("mae_bps", "max_adverse_bps"), 0.0), ("mfe_bps", ("mfe_bps", "max_favorable_bps"), 0.0), ("fill_ratio", ("fill_ratio",), 1.0), ("tick_bps", ("tick_bps", "tick_size_bps"), 0.0),
            ("spread_byb", ("spread_byb", "spread_byb_bps", "spread_bps", "bybit_spread_bps"), 0.0), ("score_3f", ("score_3f", "entry_score_3f"), 0.0), ("u_bin_bps", ("u_bin_bps", "sigma_60s_bps", "u_bps"), 0.0))
_PX_KS = (("mid_e8", ("mid_e8", "close_mid_e8", "mid_px_e8")), ("mark_e8", ("close_mark_e8", "mark_e8", "mark_px_e8")), ("index_e8", ("close_index_e8", "index_e8", "index_px_e8", "index_price_e8")),
          ("bid_e8", ("min_bid_l1_e8", "bid_e8", "bid_px_e8", "best_bid_e8", "bid_l1_e8")), ("ask_e8", ("min_ask_l1_e8", "ask_e8", "ask_px_e8", "best_ask_e8", "ask_l1_e8")))
_OK_FEEDER = frozenset(("ok", "health", "healthy", "connected", "alive", "running", "normal"))

def count_non_finite(obj: Any) -> int:
    """Recursively count non-finite float values (NaN/Inf) in nested structures."""
    if isinstance(obj, float): return 0 if math.isfinite(obj) else 1
    if isinstance(obj, dict): return sum(count_non_finite(k) + count_non_finite(v) for k, v in obj.items())
    return sum(count_non_finite(v) for v in obj) if isinstance(obj, (list, tuple, set)) else 0

def _pk(d: dict[str, Any], ks: tuple[str, ...], df: Any = None) -> Any: return next((d[k] for k in ks if k in d and d[k] is not None), df)
def _pi(d: dict[str, Any], ks: tuple[str, ...], df: int = 0) -> int: return df if ((v := _pk(d, ks)) is None or isinstance(v, bool)) else (int(round(v)) if isinstance(v, float) else int(v))
def _pk2(a: dict[str, Any], b: dict[str, Any], ks: tuple[str, ...]) -> Any: return v if (v := _pk(a, ks)) is not None else _pk(b, ks)
def _pi2(a: dict[str, Any], b: dict[str, Any], ks: tuple[str, ...], df: int = 0) -> int: return _pi(a, ks) if _pk(a, ks) is not None else _pi(b, ks, df)
def _pf(d: dict[str, Any], ks: tuple[str, ...], df: float = 0.0) -> float: return out if ((v := _pk(d, ks)) is not None and not isinstance(v, bool) and math.isfinite(out := float(v))) else df
def _ps(d: dict[str, Any], ks: tuple[str, ...], df: str = "") -> str: return str(v) if (v := _pk(d, ks)) is not None else df
def _popt(d: dict[str, Any], ks: tuple[str, ...], rec: bool = False) -> int | float | None:
    if (v := _pk(d, ks)) is None or isinstance(v, bool) or not math.isfinite(n := float(v)) or (n <= -2_000_000_000 if rec else (n >= 4_000_000_000 or n < 0)): return None
    return float(n) if rec else (int(v) if isinstance(v, int) else n)
def _ns(val: Any) -> int:
    if val is None or isinstance(val, bool): return 0
    return (0 if (not math.isfinite(val) or val <= 0) else int(round(val * (10**9 if val < 10**11 else 1)))) if isinstance(val, float) else (0 if (v := int(val)) <= 0 else next((v * m for t, m in ((10**11, 10**9), (10**14, 10**6), (10**17, 10**3)) if v < t), v))
def _vals(x: Any) -> Any: return x.values() if isinstance(x, dict) else (x if isinstance(x, list) else ())
def _norm_arm(val: Any) -> str: return _ARM_MAP.get(s := str(val).strip() if val is not None else "") or _ARM_MAP.get(s.lower().replace("_", ""), s)
def _ntier(val: Any, w0: int = 0, hint: str = "") -> str:
    s = str(val).strip() if val is not None else ""
    return s if s in TIERS_4 else (_TIER_MAP[d] if (d := "".join(c for c in s if c.isdigit())) in _TIER_MAP else next((t for t, tw in TIER_W0_E8.items() if w0 == tw or (hint and t in hint)), s))
def _nside(val: Any) -> str:
    s = str(val).strip().lower() if val is not None else ""
    return "Long" if s in ("long", "buy", "b") else ("Short" if s in ("short", "sell", "s") else (str(val) if val else ""))
def _op_drag(d: dict[str, Any]) -> tuple[int, int, Any, bool]:
    fks = ("open_fee_e8", "fee_in_e8", "entry_fee_e8", "fee_e8", "open_fund_e8", "funding_e8", "fund_e8")
    return _pi(d, fks[:4]), _pi(d, fks[4:]), _pk(d, ("open_realized_drag_e8", "open_realized_alloc_e8", "accrued_realized_e8", "realized_e8", "realized_pnl_e8")), any(k in d for k in fks)
def _upd_vlock(dst: dict[tuple[str, str], tuple[int, int]], arm: str, tier: str, ts_ns: int, vl: Any) -> None:
    if arm and tier and vl is not None and not isinstance(vl, bool) and ((prev := dst.get((arm, tier))) is None or ts_ns >= prev[0]): dst[(arm, tier)] = (ts_ns, int(round(vl)) if isinstance(vl, float) else int(vl))
def _walk_files(snap_dir: str) -> tuple[list[tuple[str, str, str]], dict[str, Any]]:
    files, by_k, other = [], {k: 0 for k in CANON_KINDS}, 0
    for root, dirs, names in os.walk(snap_dir):
        dirs.sort()
        for name in sorted(names):
            if not os.path.isfile(ap := os.path.join(root, name)): continue
            rel_lo, base = os.path.relpath(ap, snap_dir).replace("\\", "/").lower(), name.lower()
            arm = next((a for a in ARMS_11 if a.lower() in rel_lo or a.replace("_", "").lower() in rel_lo), "")
            kind = "latest_state" if ("latest_state" in base and base.endswith(".json")) else (next((k for k in ("market_1m", "regime_1m", "trades", "events") if k in base), "open_snap_15m" if "open_snap" in base else "other") if base.endswith(".jsonl") else "other")
            files.append((ap, kind, arm)); sz = os.path.getsize(ap)
            if kind in by_k: by_k[kind] += sz
            else: other += sz
    if other > 0: by_k["other"] = other
    return files, {"total_bytes": (tot := sum(by_k.values())), "total_mib": tot / 1_048_576.0, "by_kind_bytes": by_k}
def _iter_jsonl(files: list[tuple[str, str, str]], kinds: tuple[str, ...], cap_k: tuple[str, ...] = ()) -> Iterator[tuple[str, str, dict[str, Any] | None]]:
    for ap, kind, arm in files:
        if kind not in kinds: continue
        cap = 30 if kind in cap_k else None
        with open(ap, "r", encoding="utf-8") as fh:
            for idx, line in enumerate(fh):
                if cap is not None and idx >= cap: break
                if line.strip():
                    try: yield kind, arm, json.loads(line)
                    except Exception: yield kind, arm, None
def _unwrap_ev(raw: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    if (kind := _pk(raw, ("kind", "type", "event_type", "event"))) is not None:
        m = dict(raw)
        for sk in ("payload", "data", "detail", "body"):
            if isinstance(raw.get(sk), dict): m.update(raw[sk])
        return str(kind), m
    return (str(next(iter(raw))), dict(v)) if len(raw) == 1 and isinstance(v := next(iter(raw.values())), dict) else ("unknown", raw)
def _iter_raw_ports(st: dict[str, Any]) -> list[tuple[str, str, dict[str, Any]]]:
    out, an = [], _pk(st, ("arms", "arm_states"))
    for ak, av in (an.items() if isinstance(an, dict) else ((_ps(x, ("arm", "name", "arm_id")), x) for x in (an if isinstance(an, list) else []))):
        if isinstance(av, dict):
            nd = _pk(av, ("tiers", "portfolios"), av)
            for tk, tv in (list(nd.items()) if isinstance(nd, dict) else [(None, v) for v in (nd if isinstance(nd, list) else [])]):
                if isinstance(tv, dict) and ((t := _ntier(tk if tk is not None else _pk(tv, ("tier",)), _pi(tv, ("w0_e8", "initial_equity_e8")))) in TIERS_4 or "w0_e8" in tv): out.append((_norm_arm(ak), t, tv))
    if not out:
        for ck in ("portfolios", "snapshots"):
            for pk, pv in ((pn.items() if isinstance(pn, dict) else enumerate(pn)) if isinstance(pn := st.get(ck), (dict, list)) else ()):
                if isinstance(pv, dict):
                    arm, tr = _ps(pv, ("arm", "name", "arm_id")), _pk(pv, ("tier",))
                    if not arm and isinstance(pk, str) and (sep := next((s for s in ("|", ":", "/") if s in pk), "")): arm, tr = pk.split(sep, 1)
                    out.append((_norm_arm(arm), _ntier(tr, _pi(pv, ("w0_e8", "initial_equity_e8", "initial_wallet_e8", "capital_e8"))), pv))
            if out: break
    return out
def _mkt(acc: dict[str, set[str]], rec: Any) -> None:
    if isinstance(rec, dict):
        for k, v in rec.items(): acc.setdefault(str(k), set()).add(type(v).__name__)

def inspect_snapshot_schema(snap_dir: str) -> dict[str, Any]:
    """Inspect keys, types, and enums without emitting raw numbers or records."""
    files, _ = _walk_files(snap_dir)
    sc: dict[str, Any] = {k: {} for k in ("file_counts_by_kind", "latest_state_keys", "portfolio_keys", "portfolio_cycle_flush_keys", "open_pos_keys", "market_1m_keys", "market_1m_bar_keys", "regime_1m_keys", "open_snap_15m_keys", "open_snap_15m_pos_keys", "trade_keys", "event_keys_by_kind", "blackbox_sample_keys")}
    sc.update({"event_kinds": set(), "event_enums": {"trigger": set(), "veto_kind": set(), "feeder_status": set()}, "trade_enums": {k: set() for k in ("exit_reason", "prune_rule", "side", "tier", "arm")}})
    for ap, kind, _ in files:
        sc["file_counts_by_kind"][kind] = sc["file_counts_by_kind"].get(kind, 0) + 1
        if kind == "latest_state":
            with open(ap, "r", encoding="utf-8") as fh:
                if isinstance((st := json.load(fh)), dict):
                    _mkt(sc["latest_state_keys"], st)
                    for _, _, pv in _iter_raw_ports(st):
                        _mkt(sc["portfolio_keys"], pv); _mkt(sc["portfolio_cycle_flush_keys"], pv.get("cycle_flush"))
                        for op in _vals(_pk(pv, ("open_positions", "positions"))): _mkt(sc["open_pos_keys"], op)
                    for op in _vals(_pk(st, ("open_positions",))): _mkt(sc["open_pos_keys"], op)
    for kind, _, obj in _iter_jsonl(files, ("market_1m", "regime_1m", "open_snap_15m", "trades", "events"), ("market_1m", "regime_1m", "open_snap_15m")):
        if not isinstance(obj, dict): continue
        if kind == "trades":
            _mkt(sc["trade_keys"], obj)
            for ek, ks in (("exit_reason", ("exit_reason", "close_reason", "reason")), ("prune_rule", ("prune_rule", "rule")), ("side", _SIDE_KS), ("tier", ("tier",)), ("arm", ("arm",))):
                if (v := _pk(obj, ks)) is not None: sc["trade_enums"][ek].add(str(v))
        elif kind == "events":
            ekind, ev = _unwrap_ev(obj); sc["event_kinds"].add(ekind); _mkt(sc["event_keys_by_kind"].setdefault(ekind, {}), ev)
            if (tr := _pk(ev, ("trigger",))) is not None: sc["event_enums"]["trigger"].add(str(tr))
            if "veto" in ekind.lower() and (vk := _pk(ev, ("veto_kind", "layer", "veto_layer", "shield_layer", "rule"))) is not None: sc["event_enums"]["veto_kind"].add(str(vk))
            if "feeder" in ekind.lower() and (fs := _pk(ev, ("status", "state"))) is not None: sc["event_enums"]["feeder_status"].add(str(fs))
            if isinstance((smps := _pk(ev, ("samples",))), list) and smps: _mkt(sc["blackbox_sample_keys"], smps[0])
        else:
            _mkt(sc[f"{kind}_keys"], obj); sn = _pk(obj, ("symbols", "bars", "markets", "data")) if kind == "market_1m" else _pk(obj, ("open_positions", "positions"), [])
            for sub in (sn.values() if isinstance(sn, dict) else (sn if isinstance(sn, list) else ([obj] if kind == "market_1m" else []))): _mkt(sc["market_1m_bar_keys" if kind == "market_1m" else "open_snap_15m_pos_keys"], sub)
    return (fin := lambda x: sorted(x) if isinstance(x, set) else ({str(k): fin(v) for k, v in sorted(x.items())} if isinstance(x, dict) else x))(sc)

def _extract_portfolios(st: dict[str, Any]) -> tuple[dict[tuple[str, str], dict[str, Any]], int, int]:
    ports, st_drift, seen = {}, abs(_pi(st, ("global_max_abs_drift_e8",))), {}
    def _add_op(arm: str, tier: str, op: Any) -> None:
        if not isinstance(op, dict) or (arm, tier) not in ports: return
        ops, rid, sym, side = ports[(arm, tier)]["open_positions"], _pk(op, _PID_KS), _ps(op, _SYM_KS), _nside(_pk(op, _SIDE_KS))
        ets, epx, qty = _ns(_pk(op, _ETS_KS)), _pi(op, ("entry_px_e8", "entry_price_e8", "avg_entry_px_e8")), _pi(op, ("qty_e8", "filled_qty_e8", "size_e8"))
        not_e8 = _pi(op, ("notional_e8", "filled_notional_e8", "entry_notional_e8", "mark_notional_e8", "effective_clip_e8", "target_notional_e8")) or ((qty * epx) // SCALE_E8 if qty > 0 and epx > 0 else 0)
        if (key := ("id", str(rid)) if rid is not None else ("sig", sym, side, ets, not_e8, epx)) in seen.setdefault((arm, tier), set()): return
        seen[(arm, tier)].add(key); ou, dliq, lpx, mpx = _pi(op, ("upnl_e8", "unrealized_e8", "unrealized_pnl_e8")), _pf(op, ("dliq_pct", "dist_liq_pct", "dliq_mark_pct", "liq_dist_pct")), _pi(op, ("liq_px_e8", "liquidation_px_e8")), _pi(op, ("mark_px_e8", "mark_price_e8"))
        if dliq <= 0.0 and lpx > 0 and mpx > 0 and side in ("Long", "Short"): dliq = max(0.0, ((mpx - lpx) if side == "Long" else (lpx - mpx)) * 100.0 / mpx)
        fee_i, fund_i, drag_raw, has_ff = _op_drag(op)
        ops.append({"arm": arm, "tier": tier, "symbol": sym, "side": side, "pos_id": str(rid) if rid is not None else f"{arm}:{tier}:open{len(ops)}", "entry_ts_ns": ets,
                    "entry_pulse": _pi(op, ("entry_pulse", "open_pulse", "pulse_seq", "pulse")), "entry_px_e8": epx, "notional_e8": not_e8, "upnl_e8": ou,
                    "upnl_bps": _pf(op, ("upnl_bps", "unrealized_bps"), (ou * 10000.0 / not_e8 if not_e8 > 0 else 0.0)), "dliq_pct": dliq, "mae_bps": _pf(op, ("mae_bps", "max_adverse_bps", "inst_mae_bps")),
                    "open_realized_drag_e8": int(drag_raw) if drag_raw is not None else ((-fee_i - fund_i) if has_ff else 0), "_fee_in_e8": fee_i, "_fund_e8": fund_i, "_has_drag": drag_raw is not None, "_has_ff": has_ff, "_post_fund_e8": 0, **{mk: _popt(op, (mk,)) for mk in _MAE_KS}})
    for raw_arm, tier, p in _iter_raw_ports(st):
        if (arm := _norm_arm(raw_arm)) not in ARMS_11 or tier not in TIERS_4: continue
        cf = p["cycle_flush"] if isinstance(p.get("cycle_flush"), dict) else {}
        w0, real, upnl = _pi(p, ("w0_e8", "initial_equity_e8", "initial_wallet_e8", "capital_e8"), TIER_W0_E8[tier]), _pi(p, ("realized_net_e8", "realized_e8", "realized_pnl_e8", "cum_realized_e8")), _pi(p, ("upnl_e8", "unrealized_e8", "unrealized_pnl_e8"))
        vlock, eq_raw = _pi2(cf, p, ("vault_locked_e8", "vault_locked_after_e8", "vault_e8", "locked_vault_e8", "vlock_e8")), _pk(p, ("equity_e8", "equity_mtm_e8", "total_equity_e8", "mtm_equity_e8"))
        eq, wallet = (int(round(eq_raw)) if isinstance(eq_raw, float) else (int(eq_raw) if eq_raw is not None else w0 + real + upnl)), _pi(p, ("wallet_e8", "op_wallet_e8", "operating_wallet_e8"), w0 + real - vlock)
        st_drift = max(st_drift, abs((eq - w0) - (real + upnl)), abs(_pi(p, ("max_abs_drift_e8",))), abs(wallet - (w0 + real - vlock)) if arm not in REF_ARMS else 0)
        d_paid, d_out, d_acc = _pi2(cf, p, ("liq_debt_paid_e8", "debt_paid_e8")), _pi2(cf, p, ("liq_debt_outstanding_e8", "liq_debt_e8", "debt_outstanding_e8", "debt_rem_e8")), _pk2(cf, p, ("liq_debt_accum_e8", "liq_debt_total_e8", "debt_accum_e8"))
        ports[(arm, tier)] = {"arm": arm, "tier": tier, "w0_e8": w0, "equity_e8": eq, "wallet_e8": wallet, "realized_e8": real, "upnl_e8": upnl, "vault_locked_e8": vlock,
                              "liq_debt_accum_e8": int(d_acc) if d_acc is not None else d_paid + d_out, "liq_debt_paid_e8": d_paid, "liq_debt_outstanding_e8": d_out,
                              "cycle_count": _pi2(cf, p, ("cycle_count", "cycles_completed", "cycle_index", "cycle_flushes", "cycles")), "g_c_e8": _pi2(cf, p, ("g_c_e8", "g_cycle_e8", "cycle_gain_e8")), "l_red_e8": _pi2(cf, p, ("l_red_e8", "actual_red_cost_e8", "red_loss_e8")), "open_positions": []}
        for op in _vals(_pk(p, ("open_positions", "positions"))): _add_op(arm, tier, op)
    for op in _vals(_pk(st, ("open_positions",))):
        if isinstance(op, dict): _add_op(_norm_arm(_ps(op, ("arm", "name", "arm_id"))), _ntier(_pk(op, ("tier",)), _pi(op, ("w0_e8",)), _ps(op, _PID_KS)), op)
    return ports, st_drift, max((abs(sum(o["upnl_e8"] for o in p["open_positions"]) - p["upnl_e8"]) for p in ports.values()), default=0)
def _p_from_ts(ts_ns: int, ts_arr: list[int], p_arr: list[int], start_ns: int) -> int:
    if not ts_ns: return 0
    if ts_arr:
        i = bisect.bisect_right(ts_arr, ts_s := ts_ns // 10**9) - 1
        return p_arr[0] if i < 0 else (p_arr[i + 1] if (i + 1 < len(ts_arr) and abs(ts_arr[i + 1] - ts_s) < abs(ts_s - ts_arr[i])) else p_arr[i])
    return int((ts_ns - start_ns) // 60_000_000_000) + 1 if (start_ns > 0 and ts_ns >= start_ns) else 0
def _load_market_and_aux(files: list[tuple[str, str, str]], load_market: bool) -> dict[str, Any]:
    corrupt, echo_zero, rows, cov, pulses, ts_map, mkt_tmp, arm_p, os_raw = 0, 0, 0, {k: 0 for k in SERIES_7}, set(), {}, {}, {}, {}
    for kind, arm_hint, obj in _iter_jsonl(files, ("market_1m", "regime_1m", "open_snap_15m")):
        if not isinstance(obj, dict): corrupt += 1; continue
        p, ts_ns = _pi(obj, ("pulse_seq", "pulse", "pulse_idx")), _ns(_pk(obj, ("ts_ns", "ts", "sec_epoch")))
        if kind == "open_snap_15m":
            sa, st_, ord_v = _norm_arm(_ps(obj, ("arm",), arm_hint)), _ntier(_pk(obj, ("tier",))), (ts_ns if ts_ns > 0 else p)
            pl = list(_vals(raw)) if (raw := _pk(obj, ("open_positions", "positions"))) is not None else ([obj] if ("symbol" in obj or "sym" in obj) else [])
            prev_ord, _, prev_pl = os_raw.get((sa, st_), (-1, 0, []))
            if ord_v > prev_ord: os_raw[(sa, st_)] = (ord_v, ts_ns, list(pl))
            elif ord_v == prev_ord: prev_pl.extend(pl)
        elif kind == "regime_1m" and p > 0:
            arm_p.setdefault(_norm_arm(_ps(obj, ("arm",), arm_hint)), set()).add(p)
            if ts_ns > 0: ts_map.setdefault(ts_ns // 10**9, p)
        elif kind == "market_1m":
            if p > 0: pulses.add(p)
            if p > 0 and ts_ns > 0: ts_map[ts_ns // 10**9] = p
            sn = _pk(obj, ("symbols", "bars", "markets", "data"))
            bars = ([(str(sk), sv) for sk, sv in sn.items() if isinstance(sv, dict)] if isinstance(sn, dict) else [(_ps(sv, ("symbol", "sym")), sv) for sv in sn if isinstance(sv, dict)] if isinstance(sn, list) else [(_ps(obj, ("symbol", "sym")), obj)] if any(k in obj for k in ("symbol", "sym", "mid_e8", "close_mid_e8")) else [])
            for sym, b in bars:
                rows += 1; mid = _pi(b, _PX_KS[0][1]); has_sp = mid > 0 and _pk(b, ("spread_bps",)) is not None; echo_zero += int(mid <= 0 or _pk(b, ("echo", "echo_cnt", "echo_count")) == 0)
                for sk, ks in _PX_KS: cov[sk] += int(_pi(b, ks) > 0 or (sk in ("bid_e8", "ask_e8") and has_sp))
                cov["vol"] += int(_pk(b, ("buy_vol_1m_e8", "sell_vol_1m_e8", "vol", "vol_e8", "vol_usd_e8", "buy_vol_e8", "total_vol_e8", "sigma_60s_bps", "sigma_bps")) is not None)
                cov["hawkes"] += int(_pk(b, ("max_hawkes_rho_1m", "hawkes_rho", "hawkes", "hawkes_rho_max", "hawkes_e8")) is not None)
                if load_market and sym and (bts := _ns(_pk(b, ("ts_ns", "ts", "sec_epoch"))) or ts_ns) > 0:
                    mkt_tmp.setdefault(sym, {})[bts // 10**9] = (mid, _pi(b, ("high_mid_e8", "high_e8", "max_mid_e8")) or mid, _pi(b, ("low_mid_e8", "low_e8", "min_mid_e8")) or mid)
    gaps = max((max(pulses) - min(pulses) + 1 - len(pulses)) if pulses else 0, sum((max(ps) - min(ps) + 1 - len(ps)) for ps in arm_p.values() if ps))
    pts_map = {s: sorted(v.items()) for s, v in sorted(mkt_tmp.items())} if load_market else {}
    mkt, hl_1m = {s: {"ts_s": [p[0] for p in pts], "mid_e8": [p[1][0] for p in pts]} for s, pts in pts_map.items()}, {s: ([p[0] for p in pts], [p[1][1] for p in pts], [p[1][2] for p in pts]) for s, pts in pts_map.items()}
    open_snap: dict[tuple[str, str, str, str], list[tuple[int, int, str, int, int, Any, bool]]] = {}
    for (sa, st_), (_, sts, pl) in os_raw.items():
        for sp in pl:
            if isinstance(sp, dict) and (arm := _norm_arm(_ps(sp, ("arm",), sa))) and (tier := _ntier(_pk(sp, ("tier",)), _pi(sp, ("w0_e8",)), st_)) and (sym := _ps(sp, _SYM_KS)) and (side := _nside(_pk(sp, _SIDE_KS))):
                open_snap.setdefault((arm, tier, sym, side), []).append((sts, _ns(_pk(sp, _ETS_KS)), _ps(sp, _PID_KS), *_op_drag(sp)))
    return {"corrupt": corrupt, "echo_zero": echo_zero, "pulse_gaps": gaps, "cov_pct": {k: (cov[k] * 100.0 / rows if rows else 0.0) for k in SERIES_7}, "ts_pulse_map": ts_map, "market_1m": mkt, "hl_1m": hl_1m, "open_snap": open_snap, "max_pulse": max(pulses) if pulses else 0}
def _load_trades(files: list[tuple[str, str, str]], ts_arr: list[int], p_arr: list[int], start_ns: int, vlock_out: dict[tuple[str, str], tuple[int, int]] | None = None) -> tuple[list[dict[str, Any]], int, int]:
    corrupt, err_m, err_p, trades = 0, 0, 0, []
    for idx, (_, arm_hint, t) in enumerate(_iter_jsonl(files, ("trades",))):
        if not isinstance(t, dict): corrupt += 1; continue
        arm, cts, hv = _norm_arm(_ps(t, ("arm",), arm_hint)), _ns(_pk(t, ("close_ts_ns", "close_ts", "ts_ns"))), _pk(t, ("hold_ns",))
        pid = _ps(t, _PID_KS, f"{arm or arm_hint}:{idx}"); tier = _ntier(_pk(t, ("tier",)), _pi(t, ("w0_e8",)), pid); _upd_vlock(vlock_out, arm, tier, cts, _pk(t, ("vault_locked_e8",))) if vlock_out is not None else None
        h_ns = (hv if isinstance(hv, int) else int(round(hv))) if (isinstance(hv, (int, float)) and not isinstance(hv, bool) and math.isfinite(hv) and hv >= 0) else None
        ets = _ns(_pk(t, _ETS_KS)) or (max(0, cts - h_ns) if (cts > 0 and h_ns is not None) else 0)
        hold_s = (h_ns / 1e9) if h_ns is not None else _pf(t, ("hold_s", "hold_secs", "duration_s"), max(0.0, (cts - ets) / 1e9) if cts >= ets else 0.0)
        reason, prule, net, gross = _ps(t, ("exit_reason", "close_reason", "reason")), _ps(t, ("prune_rule", "rule")), _pi(t, ("net_pnl_e8", "net_e8")), _pi(t, ("gross_pnl_e8", "gross_e8"))
        fee, fund = _pi(t, ("fee_e8", "fees_e8"), _pi(t, ("fee_in_e8",)) + _pi(t, ("fee_out_e8",))), _pi(t, ("funding_e8", "fund_e8", "funding_pnl_e8"))
        err_m, err_p = max(err_m, abs((gross - fee - fund) - net)), max(err_p, abs((gross - fee + fund) - net))
        trades.append({"arm": arm, "tier": tier, "symbol": _ps(t, _SYM_KS), "side": _nside(_pk(t, _SIDE_KS)), "pos_id": pid, "exit_reason": reason,
                       "is_breakeven_decay": bool(_pk(t, ("is_breakeven_decay", "breakeven_decay"), False)) or "breakeven" in prule.lower() or "breakeven" in reason.lower(), "entry_ts_ns": ets, "close_ts_ns": cts,
                       "entry_pulse": _pi(t, ("entry_pulse",)) or _p_from_ts(ets, ts_arr, p_arr, start_ns), "close_pulse": _pi(t, ("close_pulse", "pulse_seq", "pulse")) or _p_from_ts(cts, ts_arr, p_arr, start_ns),
                       "hold_s": hold_s, "entry_px_e8": _pi(t, ("entry_px_e8", "entry_price_e8")), "exit_px_e8": _pi(t, ("exit_px_e8", "close_px_e8", "exit_price_e8")),
                       "notional_e8": _pi(t, ("filled_notional_e8", "notional_e8", "entry_notional_e8", "effective_clip_e8", "target_notional_e8")) or int(round(_pf(t, ("clip_usd",)) * SCALE_E8)),
                       "net_pnl_e8": net, "gross_pnl_e8": gross, "fee_e8": fee, "funding_e8": fund, "best_recovery_after_500bp_bps": _popt(t, ("best_recovery_after_500bp_bps",), rec=True),
                       "upnl_at_30m_bps": _popt(t, ("upnl_at_30m_bps", "upnl_30m_bps"), rec=True), "funding_cuts_count": _pi(t, ("funding_cuts_count", "funding_cuts", "fund_cuts")),
                       "partial_fills": _pi(t, ("partial_fills", "partial_fills_count")), **{fk: _pf(t, ks, df) for fk, ks, df in _TR_FLTS}, **{mk: _popt(t, (mk,)) for mk in _MAE_KS}})
    trades.sort(key=lambda x: (x["close_ts_ns"], x["entry_ts_ns"], x["arm"], x["tier"], x["pos_id"]))
    return trades, corrupt, min(err_m, err_p)
def _load_events(files: list[tuple[str, str, str]], ts_arr: list[int], p_arr: list[int], start_ns: int, load_bb: bool) -> dict[str, Any]:
    corrupt, h_max, fut_tot, flushes, vetoes, bbs, h_pulses, recons, gaps90, fund_evs, sweep_vlock = 0, 0, 0, [], [], [], set(), set(), set(), {}, {}
    for _, arm_hint, raw in _iter_jsonl(files, ("events",)):
        if not isinstance(raw, dict): corrupt += 1; continue
        ek, ev = _unwrap_ev(raw); pid, kl = _ps(ev, _PID_KS), ek.lower().replace("-", "_")
        arm, tier, ts_ns = _norm_arm(_ps(ev, ("arm",), arm_hint)), _ntier(_pk(ev, ("tier",)), _pi(ev, ("w0_e8",)), pid), _ns(_pk(ev, ("ts_ns", "trigger_ts_ns", "sec_epoch", "ts")))
        pulse = _pi(ev, ("pulse_seq", "pulse")) or _p_from_ts(ts_ns, ts_arr, p_arr, start_ns)
        if "flush" in kl:
            lred, gc, debt_paid = _pi(ev, ("l_red_e8", "actual_red_cost_e8", "red_loss_e8", "lred_e8")), _pi(ev, ("g_c_e8", "g_cycle_e8", "cycle_gain_e8", "gc_e8")), _pi(ev, ("debt_paid_e8", "liq_debt_paid_e8"))
            w_reinv = _pi(ev, ("wallet_reinvest_e8", "reinvest_e8", "op_wallet_delta_e8")) if ((wr := _pk(ev, ("wallet_reinvest_e8", "reinvest_e8", "op_wallet_delta_e8"))) is not None and not isinstance(wr, bool)) else (_pi(ev, ("capital_retained_e8",)) - debt_paid if ((cr := _pk(ev, ("capital_retained_e8",))) is not None and not isinstance(cr, bool)) else 0)
            flushes.append({"arm": arm, "tier": tier, "pulse": pulse, "ts_ns": ts_ns, "cycle_num": _pi(ev, ("cycle_num", "cycle_idx", "cycle_index", "cycle")), "l_red_e8": lred, "g_c_e8": gc, "ratio_pct": _pf(ev, ("ratio_pct", "ratio_r"), (lred * 100.0 / gc if gc > 0 else 0.0)),
                            "vlock_delta_e8": _pi(ev, ("vlock_delta_e8", "vault_transfer_e8", "vault_locked_delta_e8", "vault_delta_e8")), "debt_paid_e8": debt_paid, "wallet_reinvest_e8": w_reinv, "closed_count": _pi(ev, ("closed_count", "reds_closed", "closed_positions_count")), "drift_e8": _pi(ev, ("drift_e8", "flush_drift_e8"))})
        elif "vault_sweep" in kl or "vaultsweep" in kl: _upd_vlock(sweep_vlock, arm, tier, ts_ns, _pk(ev, ("vault_locked_after_e8", "vault_locked_e8")))
        elif "veto" in kl: vetoes.append((ts_ns, pulse, arm, _ps(ev, _SYM_KS), _nside(_pk(ev, _SIDE_KS)), _ps(ev, ("veto_kind", "layer", "veto_layer", "shield_layer", "rule"), kl)))
        elif "funding" in kl:
            if arm and tier and (sym := _ps(ev, _SYM_KS)) and (side := _nside(_pk(ev, _SIDE_KS))) and ts_ns > 0 and (amt := _pi(ev, ("funding_e8", "fund_e8", "amount_e8", "delta_e8", "funding_pnl_e8", "pnl_e8"))) != 0: fund_evs.setdefault((arm, tier, sym, side), []).append((ts_ns, amt))
        elif "blackbox" in kl:
            trig_ts, kept, dropped = _ns(_pk(ev, ("trigger_ts_ns", "ts_ns", "sec_epoch", "ts"), ts_ns)), [], 0
            for smp in (_pk(ev, ("samples",), []) or []):
                if (sts := _ns(_pk(smp, ("ts_ns", "sec_epoch", "t_ns", "ts")) if isinstance(smp, dict) else smp[0])) > trig_ts: dropped += 1
                elif load_bb and isinstance(smp, dict):
                    mid, mrk, bid, ask = _pi(smp, ("mid_e8", "mid_px_e8")), _pi(smp, ("mark_e8", "mark_px_e8")), _pi(smp, ("bid_e8", "bid_px_e8", "best_bid_e8")), _pi(smp, ("ask_e8", "ask_px_e8", "best_ask_e8"))
                    if (bid <= 0 or ask <= 0) and mid > 0 and _pk(smp, ("spread_bps",)) is not None: half = int(mid * _pf(smp, ("spread_bps",)) / 20_000.0); bid, ask = (mid - half if bid <= 0 else bid), (mid + half if ask <= 0 else ask)
                    kept.append((sts, mid, mrk, bid, ask, _pi(smp, ("bid_l1_e8", "bid_l1_qty_e8", "vol_e8", "vol")), _pi(smp, ("ask_l1_e8", "ask_l1_qty_e8", "hawkes_e8", "hawkes_rho"))))
                elif load_bb and isinstance(smp, (list, tuple)) and len(smp) >= 7: kept.append((sts, *smp[1:7]))
            fut_tot += dropped
            if load_bb: bbs.append({"arm": arm, "tier": tier, "symbol": _ps(ev, _SYM_KS), "side": _nside(_pk(ev, _SIDE_KS)), "pos_id": pid, "trigger": _ps(ev, ("trigger", "trigger_kind"), kl), "trigger_ts_ns": trig_ts, "pulse": pulse, "future_dropped": dropped, "samples": kept})
        elif any(x in kl for x in ("feeder", "reconnect", "gap", "health")):
            stream, fstat = _ps(ev, ("stream", "channel", "symbol"), "global"), _ps(ev, ("status", "state")).strip().lower()
            fdet_raw = next((ev[k] for k in ("detail", "message", "reason", "msg") if isinstance(ev.get(k), str) and ev[k]), "") or (json.dumps(ev["detail"], sort_keys=True) if isinstance(ev.get("detail"), dict) else "")
            fdet, gap_s = fdet_raw.lower(), _pf(ev, ("gap_s", "gap_secs", "gap_seconds"), _pf(ev, ("gap_ms",), -1.0) / 1000.0 if _pk(ev, ("gap_ms",)) is not None else -1.0)
            if gap_s < 0.0 and (gm := re.search(r"gap[^0-9.-]*([0-9]+(?:\.[0-9]+)?)\s*(ms|s)?", fdet)): gap_s = float(gm.group(1)) / (1000.0 if gm.group(2) == "ms" else 1.0)
            is_gap90 = gap_s > 90.0 or ("GAP" in fdet_raw and "NO_GAP" not in fdet_raw and not (0.0 <= gap_s <= 90.0)) or (fstat not in _OK_FEEDER and ("gap" in f"{kl} {fstat} {fdet}" or fstat in ("stale", "timeout", "lag")) and gap_s < 0.0)
            is_recon = _pi(ev, ("reconnections", "reconnect_count")) > 0 or fstat in ("reconnect", "reconnecting", "reset", "restarting") or (fstat not in _OK_FEEDER and ("reconnect" in kl or "reconnect" in fdet or "disconnect" in fdet))
            if (hc := _pk(ev, ("healthy_pulses", "feeder_healthy_pulses"))) is not None: h_max = max(h_max, int(hc))
            elif is_recon: recons.add((ts_ns, fdet_raw or stream or fstat or kl))
            elif is_gap90: gaps90.add((ts_ns, fdet_raw or stream or fstat or kl))
            elif (fstat in _OK_FEEDER or not fstat) and (hp := pulse or ts_ns): h_pulses.add(hp)
    flushes.sort(key=lambda x: (x["ts_ns"], x["pulse"], x["arm"], x["tier"], x["cycle_num"])); vetoes.sort(); bbs.sort(key=lambda x: (x["trigger_ts_ns"], x["pulse"], x["arm"], x["tier"], x["pos_id"]))
    return {"corrupt": corrupt, "flushes": flushes, "vetoes": vetoes, "blackboxes": bbs, "future_dropped_total": fut_tot, "healthy_pulses": max(h_max, len(h_pulses)), "reconnections": len(recons), "gaps_gt_90s": len(gaps90), "fund_evs": fund_evs, "sweep_vlock": sweep_vlock}
def _reconcile_open_drag(ports: dict[tuple[str, str], dict[str, Any]], trades: list[dict[str, Any]], open_snap: dict[tuple[str, str, str, str], list[tuple[int, int, str, int, int, Any, bool]]] | None = None, fund_evs: dict[tuple[str, str, str, str], list[tuple[int, int]]] | None = None) -> int:
    closed_pt, used = {}, {}
    for t in trades: closed_pt[(t["arm"], t["tier"])] = closed_pt.get((t["arm"], t["tier"]), 0) + t["net_pnl_e8"]
    for (arm, tier), p in ports.items():
        for o in p["open_positions"]:
            sk = (arm, tier, o["symbol"], o["side"])
            if open_snap and not o["_has_drag"] and not o["_has_ff"] and (cands := open_snap.get(sk)):
                u = used.setdefault(sk, set())
                if avail := [(0 if (c[2] and c[2] == o["pos_id"]) else 1, abs(c[1] - o["entry_ts_ns"]) if c[1] > 0 and o["entry_ts_ns"] > 0 else 0, idx, c) for idx, c in enumerate(cands) if idx not in u]:
                    _, _, idx, (sts, _, _, fee_i, fund_i, drag_raw, has_ff) = min(avail); u.add(idx)
                    if drag_raw is not None: o["open_realized_drag_e8"], o["_has_drag"] = int(drag_raw), True
                    elif has_ff: o["_fee_in_e8"], o["_fund_e8"], o["_has_ff"], o["_snap_ts_ns"] = fee_i, fund_i, True, sts
            if fund_evs and (fe := fund_evs.get(sk)) and ((o["_has_ff"] and o.get("_snap_ts_ns", 0) > 0) or (not o["_has_ff"] and o["entry_ts_ns"] > 0)):
                o["_post_fund_e8"] = sum(amt for fts, amt in fe if fts > max(o.get("_snap_ts_ns", 0) if o["_has_ff"] else 0, o["entry_ts_ns"] - 1))
    errs, has_full = {(sf, se): 0 for sf in (-1, 1) for se in (1, -1)}, False
    for k, p in ports.items():
        rem, ops = p["realized_e8"] - closed_pt.get(k, 0), p["open_positions"]
        if ops and all((o["_has_ff"] or o["_post_fund_e8"] != 0) and not o["_has_drag"] for o in ops):
            has_full = True
            for sf, se in errs: errs[(sf, se)] += abs(sum(-o["_fee_in_e8"] + sf * o["_fund_e8"] + se * o["_post_fund_e8"] for o in ops) - rem)
    s_ff, s_ev = min(errs, key=lambda p: (errs[p], 0 if p == (-1, -1) else (1 if p[0] == p[1] else 2))) if has_full else (-1, -1)
    max_drift = 0
    for k, p in ports.items():
        rem, ops = p["realized_e8"] - closed_pt.get(k, 0), p["open_positions"]
        for o in ops:
            if not o["_has_drag"] and (o["_has_ff"] or o["_post_fund_e8"] != 0): o["open_realized_drag_e8"] = -o["_fee_in_e8"] + s_ff * o["_fund_e8"] + s_ev * o["_post_fund_e8"]
        if (resid := rem - sum(o["open_realized_drag_e8"] for o in ops)) != 0 and ops:
            tgs = [o for o in ops if not o["_has_drag"] and not o["_has_ff"] and o["_post_fund_e8"] == 0] or ops
            tot_n = sum(max(1, o["notional_e8"]) for o in tgs); allocs = [(resid * max(1, o["notional_e8"])) // tot_n for o in tgs]
            if (diff := resid - sum(allocs)) != 0: allocs[max(range(len(tgs)), key=lambda i: tgs[i]["notional_e8"])] += diff
            for o, a in zip(tgs, allocs): o["open_realized_drag_e8"] += a
        max_drift = max(max_drift, abs(rem - sum(o["open_realized_drag_e8"] for o in ops)))
        for o in ops:
            for tk in ("_fee_in_e8", "_fund_e8", "_has_drag", "_has_ff", "_snap_ts_ns", "_post_fund_e8"): o.pop(tk, None)
    return max_drift

def load_snapshot(snap_dir: str, load_market: bool = True, load_blackbox: bool = True) -> dict[str, Any]:
    """Load and validate an entire VORTEX 4.2.1 vault snapshot into SnapshotData."""
    files, disk = _walk_files(snap_dir); st = {}
    for ap, kind, _ in files:
        if kind == "latest_state":
            with open(ap, "r", encoding="utf-8") as fh: st = json.load(fh); break
    ports, st_drift, op_upnl_drift = _extract_portfolios(st); mkt_res = _load_market_and_aux(files, load_market)
    ts_pairs = sorted(mkt_res["ts_pulse_map"].items()); ts_arr, p_arr = [x[0] for x in ts_pairs], [x[1] for x in ts_pairs]
    pulse = _pi(st, ("pulse_seq", "pulse", "last_pulse", "max_pulse")) or mkt_res["max_pulse"]
    start_ns, last_ns = _ns(_pk(st, ("start_ts_ns", "start_ts", "started_at_ns"))) or (ts_arr[0] * 10**9 if ts_arr else 0), _ns(_pk(st, ("last_ts_ns", "last_ts", "ts_ns", "end_ts_ns"))) or (ts_arr[-1] * 10**9 if ts_arr else 0)
    dur_h = _pf(st, ("duration_h", "duration_hours"), (last_ns - start_ns) / 3.6e12 if last_ns > start_ns else pulse / 60.0)
    for o in (op for p in ports.values() for op in p["open_positions"]):
        if o["entry_pulse"] == 0 and o["entry_ts_ns"] > 0: o["entry_pulse"] = _p_from_ts(o["entry_ts_ns"], ts_arr, p_arr, start_ns)
        if o["mae_bps"] == 0.0 and o["entry_px_e8"] > 0:
            mm, epx, ets_s, is_l = max(0.0, -o["upnl_bps"]), o["entry_px_e8"], o["entry_ts_ns"] // 10**9, o["side"] == "Long"
            if ets_s > 0 and o["side"] in ("Long", "Short") and (hl := mkt_res["hl_1m"].get(o["symbol"])):
                for i in range(bisect.bisect_left(hl[0], ets_s), len(hl[0])):
                    if (px := (hl[2] if is_l else hl[1])[i]) > 0:
                        adv, dt_s = max(0.0, ((epx - px) if is_l else (px - epx)) * 10000.0 / epx), max(0, hl[0][i] - ets_s); mm = max(mm, adv)
                        for lvl, mk in zip((200, 500, 945, 1500), _MAE_KS):
                            if o[mk] is None and adv >= lvl: o[mk] = dt_s
            o["mae_bps"] = mm
    tr_vlock: dict[tuple[str, str], tuple[int, int]] = {}; trades, tr_corrupt, tr_drift = _load_trades(files, ts_arr, p_arr, start_ns, tr_vlock); ev_res = _load_events(files, ts_arr, p_arr, start_ns, load_blackbox)
    for (arm, tier), p in ports.items():
        if arm in REF_ARMS and p["vault_locked_e8"] == 0:
            sv, tv = ev_res["sweep_vlock"].get((arm, tier)), tr_vlock.get((arm, tier))
            if cands := [x for x in (((sv[0], 1), sv[1]) if sv is not None else None, ((tv[0], 0), tv[1]) if tv is not None else None) if x is not None]: p["vault_locked_e8"] = max(cands, key=lambda x: x[0])[1]
    op_real_drift = _reconcile_open_drag(ports, trades, mkt_res["open_snap"], ev_res["fund_evs"])
    max_drift = max(st_drift, op_upnl_drift, op_real_drift, tr_drift, *(abs(f["drift_e8"]) for f in ev_res["flushes"]), 0)
    return {"snap_dir": snap_dir, "run_id": _ps(st, ("run_id", "runId", "session_id"), "unknown"), "pulse": pulse, "start_ts_ns": start_ns, "last_ts_ns": last_ns, "duration_h": dur_h, "disk": disk,
            "integrity": {"portfolios_found": len(ports), "max_abs_drift_e8": max_drift, "state_drift_e8": st_drift, "open_pos_drift_e8": max(op_upnl_drift, op_real_drift),
                          "closed_trade_internal_drift_e8": tr_drift, "pulse_gaps": mkt_res["pulse_gaps"], "corrupt_jsonl_lines": mkt_res["corrupt"] + tr_corrupt + ev_res["corrupt"],
                          "mid_e8_cov_pct": mkt_res["cov_pct"]["mid_e8"], "market_series_cov_pct": mkt_res["cov_pct"], "echo_zero": mkt_res["echo_zero"],
                          "future_samples_dropped_total": ev_res["future_dropped_total"], "feeder_healthy_pulses": ev_res["healthy_pulses"], "feeder_reconnections": ev_res["reconnections"], "feeder_gaps_gt_90s": ev_res["gaps_gt_90s"]},
            "portfolios": ports, "trades": trades, "flushes": ev_res["flushes"], "blackboxes": ev_res["blackboxes"], "shield_vetoes_post": ev_res["vetoes"], "market_1m": mkt_res["market_1m"]}
