"""Causal multi-vault loader for EXP_05_DIR_DRIFT and M2 L5_CLEAN_13."""
from __future__ import annotations
from bisect import bisect_right
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import json, os, sys
try:
    from lab_exp05_m2l5 import CAPITAL_4TIERS_E8, E8, HIVOL_12, STANDARD_12, UNIVERSE_18
except ImportError:  # pragma: no cover
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from lab_exp05_m2l5 import CAPITAL_4TIERS_E8, E8, HIVOL_12, STANDARD_12, UNIVERSE_18

class SchemaContractError(RuntimeError):
    """Raised when required vault JSON/JSONL schema keys are missing."""

@dataclass(frozen=True)
class TradeRec:
    arm: str; tier: str; tier_group: str; symbol: str; side: str; entry_ts_ns: int; exit_ts_ns: int
    entry_p: int; exit_p: int; net_pnl_e8: int; notional_e8: int; margin_e8: int
    is_liq: bool; is_win: bool; exit_reason: str; hold_ms: int; l5_e8: int; l1_e8: int; queue_wait_ms: int

@dataclass(frozen=True)
class OpenPosRec:
    arm: str; tier: str; tier_group: str; symbol: str; side: str
    entry_ts_ns: int; entry_p: int; upnl_e8: int; notional_e8: int; margin_e8: int; l5_e8: int

@dataclass(frozen=True)
class MarketSeries:
    symbol: str; pulses: tuple[int, ...]; ts_ns: tuple[int, ...]; mid_e8: tuple[int, ...]; l5_e8: tuple[int, ...]; gap_count: int

@dataclass(frozen=True)
class ArmData:
    name: str; tiers: tuple[str, ...]; tier_capital_e8: dict[str, int]; tier_groups: dict[str, str]
    trades: tuple[TradeRec, ...]; open_positions: tuple[OpenPosRec, ...]
    realized_pnl_e8: dict[str, int]; open_upnl_e8: dict[str, int]; mtm_e8: dict[str, int]
    conservation_drift_e8: int; slot_vetoes: dict[str, int]; drift_vetoes: dict[str, int]; snapshot_realized_gap_e8: int = 0

@dataclass(frozen=True)
class VaultData:
    tag: str; root_dir: str; min_pulse: int; max_pulse: int; hours: float
    market: dict[str, MarketSeries]; arms: dict[str, ArmData]; max_abs_drift_e8: int; total_gap_count: int

_SIDE_MAP = {"BUY": "LONG", "LONG": "LONG", "L": "LONG", "SELL": "SHORT", "SHORT": "SHORT", "S": "SHORT"}
_A = {k: tuple(v.split()) for k, v in {
    "arms": "snapshots arms portfolios", "cap": "initial_capital_e8 capital_e8 initial_capital_usd",
    "real": "realized_net_e8 realized_pnl_e8 realized_e8 rnet_e8", "upnl": "unrealized_pnl_e8 open_upnl_e8 upnl_e8",
    "sym": "symbol sym pair", "side": "side dir", "ts": "ts_ns timestamp_ns ts_ms ts",
    "ets": "first_fill_ts_ns entry_ts_ns open_ts_ns signal_ts_ns", "xts": "close_ts_ns exit_ts_ns ts_ns",
    "mid": "mid_e8 close_mid_e8 mark_e8 mid", "ep": "entry_px_e8 entry_price_e8 entry_p", "tier": "tier account",
    "not": "filled_notional_e8 notional_e8 target_notional_e8 effective_clip_e8", "mar": "margin_e8 init_margin_e8",
    "l5": "l5_e8 bv01_l5_e8 l5", "l1": "l1_e8 min_l1_depth_e8 bv03_l1_e8", "qw": "queue_wait_ms bv05_ms",
    "hold": "hold_ns hold_ms hold_secs", "pnl": "net_e8 net_pnl_e8 pnl_e8", "mkt": "symbols quotes markets",
}.items()}

def resolve_vault_root(path: str) -> str:
    if os.path.isfile(os.path.join(path, "latest_state.json")): return path
    if os.path.isfile(os.path.join(sub := os.path.join(path, "vault_v4_168h"), "latest_state.json")): return sub
    raise FileNotFoundError(path)

def _err(tag: str, rel: str, concept: str, keys) -> SchemaContractError:
    return SchemaContractError(f"vault={tag} file={rel} missing={concept} keys={sorted(str(k) for k in keys)}")

def _dec(val) -> Decimal | None:
    if isinstance(val, bool) or val is None: return None
    try: return d if (d := Decimal(str(val))).is_finite() else None
    except (InvalidOperation, ValueError, TypeError): return None

def _to_e8(val, is_e8: bool) -> int:
    if isinstance(val, bool) or val is None: return 0
    if is_e8 and isinstance(val, int): return val
    return 0 if (d := _dec(val)) is None else int((d if is_e8 else d * E8).to_integral_value(rounding=ROUND_HALF_UP))

def _pick(d: dict, ak: str) -> tuple[str | None, object]:
    for k in _A[ak]:
        if k in d and d[k] is not None: return k, d[k]
    return None, None

def _pick_e8(d: dict, ak: str, default: int = 0) -> tuple[bool, int]:
    k, val = _pick(d, ak)
    return (False, default) if k is None else (True, _to_e8(val, k.endswith("_e8")))

def _to_ts_ns(val, key: str = "") -> int:
    if (d := _dec(val)) is None or d < 0: return -1
    if key.endswith("_ns") or d >= 10**17: return int(d)
    return int(d * 1_000_000) if (key.endswith("_ms") or d >= 10**11) else int(d * 1_000_000_000)

def _to_ms(val, key: str, default: int = -1) -> int:
    if (d := _dec(val)) is None: return default
    if key.endswith("_ns"): return int(d) // 1_000_000
    return int((d * 1000).to_integral_value(rounding=ROUND_HALF_UP)) if (key.endswith("_secs") or key.endswith("_s")) else int(d.to_integral_value(rounding=ROUND_HALF_UP))

def _norm_arm(name: str) -> str: return name.replace("_", "").replace("-", "").upper()
def _norm_side(raw) -> str: return "" if raw is None or isinstance(raw, bool) else _SIDE_MAP.get(str(raw).strip().upper(), str(raw).strip().upper())
def _tier_group(tier: str, cap_found: bool, cap_e8: int) -> str:
    return ("Small" if cap_e8 <= 500 * E8 else "Large") if (cap_found and cap_e8 > 0) else ("Small" if ("100" in tier or "200" in tier) else "Large")
def _resolve_tier(tv, tiers: tuple[str, ...], tset: set[str]) -> str:
    if tv is None: return tiers[0] if len(tiers) == 1 else ""
    t = str(tv)
    return t if t in tset else (f"Tier{t}" if f"Tier{t}" in tset else (f"T{t}" if f"T{t}" in tset else t))
def _mkt_pulse_and_l5(ms: MarketSeries | None, ts_ns: int) -> tuple[int, int]:
    if ms is None or not ms.ts_ns: return 1, -1
    idx = max(0, bisect_right(ms.ts_ns, ts_ns) - 1)
    return ms.pulses[idx], ms.l5_e8[idx]

def _extract_l5_e8(it: dict) -> int:
    b, a = it.get("min_bid_l5_e8"), it.get("min_ask_l5_e8")
    if b is not None and a is not None and (bi := _to_e8(b, True)) >= 0 and (ai := _to_e8(a, True)) >= 0: return min(bi, ai)
    ok, v = _pick_e8(it, "l5", -1)
    return v if ok else -1

def _stream_jsonl(path: str, tag: str, rel: str):
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            if not (s := line.strip()): continue
            if not isinstance((row := json.loads(s)), dict): raise _err(tag, rel, "row_dict", [])
            yield row

def _ingest_market_file(path: str, tag: str, rel: str, strict: bool, by_sym: dict[str, dict[int, tuple[int, int, int]]], obs: set[str]) -> None:
    for row in _stream_jsonl(path, tag, rel):
        obs.update(row.keys())
        rp = row.get("pulse_seq", row.get("pulse", row.get("p")))
        r_p = int(rp) if rp is not None and not isinstance(rp, bool) else None
        tsk, tsv = _pick(row, "ts"); r_ts = _to_ts_ns(tsv, tsk or ""); cont = _pick(row, "mkt")[1]
        items = ([(str(sv.get("symbol") or sk), sv) for sk, sv in cont.items() if isinstance(sv, dict)] if isinstance(cont, dict)
                 else ([(str(_pick(sv, "sym")[1]), sv) for sv in cont if isinstance(sv, dict) and _pick(sv, "sym")[1]] if isinstance(cont, list)
                       else ([(str(_pick(row, "sym")[1]), row)] if _pick(row, "sym")[1] else [])))
        for sym, it in items:
            obs.update(it.keys())
            ip = it.get("pulse_seq", it.get("pulse", it.get("p")))
            p = r_p if ip is None or isinstance(ip, bool) else int(ip)
            itsk, itsv = _pick(it, "ts")
            ts_ns = _to_ts_ns(itsv, itsk or "") if itsk else r_ts
            if p is None and ts_ns < 0: raise _err(tag, rel, "pulse_or_ts", it.keys())
            p = (ts_ns // 60_000_000_000) if p is None else p
            ts_ns = (p * 60_000_000_000) if ts_ns < 0 else ts_ns
            has_mid, mid_e8 = _pick_e8(it, "mid", 0)
            if not has_mid:
                if strict: raise _err(tag, rel, "mid_price", it.keys())
                continue
            l5_v, prev = _extract_l5_e8(it), by_sym[sym].get(p)
            if mid_e8 > 0 and (prev is None or (prev[2] < 0 <= l5_v)): by_sym[sym][p] = (ts_ns, mid_e8, l5_v)

def _load_market(root: str, tag: str, arms_to_load: tuple[str, ...]) -> dict[str, MarketSeries]:
    by_sym, obs, used = defaultdict(dict), set(), "market_1m.jsonl"
    if os.path.isfile(mp := os.path.join(root, used)): _ingest_market_file(mp, tag, used, True, by_sym, obs)
    if not by_sym:
        for arm in arms_to_load:
            if os.path.isfile(rp := os.path.join(root, arm, "regime_1m.jsonl")):
                used = f"{arm}/regime_1m.jsonl"; _ingest_market_file(rp, tag, used, False, by_sym, obs)
    if not by_sym: raise _err(tag, used, "market_mid_prices", obs)
    min_abs_p, out = min(p for pm in by_sym.values() for p in pm), {}
    for sym, pm in sorted(by_sym.items()):
        pts = sorted((ts, p - min_abs_p + 1, mid, l5) for p, (ts, mid, l5) in pm.items())
        ps = tuple(x[1] for x in pts)
        out[sym] = MarketSeries(sym, ps, tuple(x[0] for x in pts), tuple(x[2] for x in pts), tuple(x[3] for x in pts),
                                sum(1 for i in range(1, len(ps)) if ps[i] - ps[i - 1] > 1))
    return out

def _parse_events(root: str, tag: str, arm: str) -> tuple[dict[str, int], dict[str, int]]:
    slot_v, drift_v = defaultdict(int), defaultdict(int)
    if not os.path.isfile(evp := os.path.join(root, arm, "events.jsonl")): return {}, {}
    for row in _stream_jsonl(evp, tag, f"{arm}/events.jsonl"):
        et, sym = str(row.get("event_type", row.get("type", ""))).upper(), str(_pick(row, "sym")[1] or "")
        if not sym: continue
        if "SLOT" in et and ("VETO" in et or "FULL" in et): slot_v[sym] += 1
        elif "DRIFT" in et or "EXP_05" in et: drift_v[sym] += 1
    return dict(slot_v), dict(drift_v)

def _parse_trades(root: str, tag: str, arm: str, tiers: tuple[str, ...], t_grp: dict[str, str], market: dict[str, MarketSeries]) -> tuple[TradeRec, ...]:
    rel = f"{arm}/trades.jsonl"
    if not os.path.isfile(tp := os.path.join(root, rel)): return ()
    tset, recs = set(tiers), []
    for row in _stream_jsonl(tp, tag, rel):
        if not (tier := _resolve_tier(_pick(row, "tier")[1], tiers, tset)): raise _err(tag, rel, "trade_tier", row.keys())
        if not (sym := str(_pick(row, "sym")[1] or "")): raise _err(tag, rel, "trade_symbol", row.keys())
        if not (side := _norm_side(_pick(row, "side")[1])): raise _err(tag, rel, "trade_side", row.keys())
        ek, ev = _pick(row, "ets"); xk, xv = _pick(row, "xts"); hk, hv = _pick(row, "hold")
        ets, xts, hm = _to_ts_ns(ev, ek or ""), _to_ts_ns(xv, xk or ""), (_to_ms(hv, hk, -1) if hk is not None else -1)
        if ets < 0 and xts >= 0 and hm >= 0: ets = xts - hm * 1_000_000
        if ets < 0 or xts < 0: raise _err(tag, rel, "trade_timestamps", row.keys())
        hm = ((xts - ets) // 1_000_000) if hm < 0 else hm
        ok_p, pnl = _pick_e8(row, "pnl", 0)
        if not ok_p: raise _err(tag, rel, "trade_net_pnl", row.keys())
        ms = market.get(sym); entry_p, m_l5 = _mkt_pulse_and_l5(ms, ets); exit_p, _ = _mkt_pulse_and_l5(ms, xts)
        l5 = lv if (lv := _extract_l5_e8(row)) >= 0 else m_l5
        a_l1, b_l1 = row.get("entry_ask_l1_e8"), row.get("entry_bid_l1_e8")
        l1 = min(_to_e8(a_l1, True), _to_e8(b_l1, True)) if (a_l1 is not None and b_l1 is not None) else _pick_e8(row, "l1", -1)[1]
        qw = _to_ms(row[qwk], qwk, -1) if (qwk := _pick(row, "qw")[0]) is not None else -1
        if qw < 0 and row.get("first_fill_ts_ns") is not None and row.get("order_sent_ts_ns") is not None:
            qw = max(0, (_to_ts_ns(row["first_fill_ts_ns"], "_ns") - _to_ts_ns(row["order_sent_ts_ns"], "_ns")) // 1_000_000)
        rsn = str(row.get("exit_reason") or row.get("reason") or ""); not_e8 = _pick_e8(row, "not", 0)[1]
        recs.append(TradeRec(arm, tier, t_grp.get(tier) or _tier_group(tier, False, 0), sym, side, ets, xts, entry_p, exit_p,
                             pnl, not_e8, _pick_e8(row, "mar", 0)[1] or (not_e8 // 5), bool(row.get("is_liq", False)) or ("liq" in rsn.lower()), pnl > 0, rsn, hm, l5, l1, qw))
    recs.sort(key=lambda r: (r.exit_ts_ns, r.entry_ts_ns, r.tier, r.symbol))
    return tuple(recs)

def _parse_open_pos(tag: str, arm: str, tiers: tuple[str, ...], t_grp: dict[str, str], rows: list[dict], market: dict[str, MarketSeries]) -> list[OpenPosRec]:
    tset, out = set(tiers), []
    for pos in rows:
        if not (sym := str(_pick(pos, "sym")[1] or "")): raise _err(tag, "latest_state.json", "open_pos_symbol", pos.keys())
        if not (side := _norm_side(_pick(pos, "side")[1])): raise _err(tag, "latest_state.json", "open_pos_side", pos.keys())
        if not (tier := _resolve_tier(_pick(pos, "tier")[1], tiers, tset)): raise _err(tag, "latest_state.json", "open_pos_tier", pos.keys())
        ek, ev = _pick(pos, "ets")
        if ek is None: ek, ev = _pick(pos, "ts")
        ets = max(0, _to_ts_ns(ev, ek or "")); entry_p, m_l5 = _mkt_pulse_and_l5(market.get(sym), ets)
        not_e8, epx, qty = _pick_e8(pos, "not", 0)[1], _pick_e8(pos, "ep", 0)[1], abs(_to_e8(pos.get("qty_e8"), True))
        not_e8 = ((qty * epx) // E8) if (not_e8 == 0 and qty > 0 and epx > 0) else not_e8
        mar_e8, lpx = _pick_e8(pos, "mar", 0)[1], _to_e8(pos.get("liq_px_e8"), True)
        if mar_e8 == 0: mar_e8 = max(1, (abs(epx - lpx) * qty) // E8) if (lpx > 0 and epx > 0 and qty > 0) else (not_e8 // 5)
        l5 = _extract_l5_e8(pos)
        out.append(OpenPosRec(arm, tier, t_grp.get(tier) or _tier_group(tier, False, 0), sym, side, ets, entry_p, _pick_e8(pos, "upnl", 0)[1], not_e8, mar_e8, l5 if l5 >= 0 else m_l5))
    out.sort(key=lambda r: (r.entry_ts_ns, r.tier, r.symbol, r.side))
    return out

def _load_snapshots_arms(state: dict, arms_to_load: tuple[str, ...]) -> dict[str, dict[str, dict]]:
    raw, want, out = _pick(state, "arms")[1], {_norm_arm(a): a for a in arms_to_load}, {}
    if isinstance(raw, list):
        for it in raw:
            if isinstance(it, dict):
                out.setdefault(want.get(_norm_arm(str(it.get("arm") or it.get("name") or "")), str(it.get("arm") or "")), {})[str(_pick(it, "tier")[1] or "DEFAULT")] = it
    elif isinstance(raw, dict):
        for k, v in raw.items():
            if isinstance(v, dict): out[want.get(_norm_arm(str(k)), str(k))] = v
    return out

def load_vault(vault_dir: str, tag: str, arms_to_load: tuple[str, ...]) -> VaultData:
    root = resolve_vault_root(vault_dir)
    with open(os.path.join(root, "latest_state.json"), "r", encoding="utf-8") as fh: state = json.load(fh)
    if not (arms_map := _load_snapshots_arms(state, arms_to_load)): raise _err(tag, "latest_state.json", "arms", state.keys())
    root_pos = state.get("open_positions") if isinstance(state.get("open_positions"), list) else []
    global_drift = abs(int(state.get("global_max_abs_drift_e8", 0)))
    market, arms_out = _load_market(root, tag, arms_to_load), {}
    for arm in arms_to_load:
        if arm not in arms_map: raise _err(tag, "latest_state.json", f"arm_entry:{arm}", arms_map.keys())
        t_map = arms_map[arm]; tiers = tuple(t_map.keys())
        st_real, st_upnl = {t: _pick_e8(td, "real", 0)[1] for t, td in t_map.items()}, {t: _pick_e8(td, "upnl", 0)[1] for t, td in t_map.items()}
        caps = {t: (_pick_e8(td, "cap", 0) if _pick_e8(td, "cap", 0)[0] else ((True, int(td["wallet_e8"]) - st_real[t]) if "wallet_e8" in td else (False, 0))) for t, td in t_map.items()}
        t_cap, t_grp = {t: v[1] for t, v in caps.items()}, {t: _tier_group(t, v[0], v[1]) for t, v in caps.items()}
        slot_v, drift_v = _parse_events(root, tag, arm); trades = _parse_trades(root, tag, arm, tiers, t_grp, market)
        sum_p, use_summary, sum_real = os.path.join(root, arm, "summary.json"), False, {}
        if os.path.isfile(sum_p):
            with open(sum_p, "r", encoding="utf-8") as fh: sj = json.load(fh)
            if isinstance(sj.get("tiers"), list) and sum(int(x.get("trades_closed", 0)) for x in sj["tiers"]) == len(trades):
                use_summary, sum_real = True, {str(x["tier"]): int(x["realized_net_e8"]) for x in sj["tiers"]}
        t_real = {t: sum(r.net_pnl_e8 for r in trades if r.tier == t) for t in tiers}
        if use_summary:
            open_pos, t_upnl, snap_gap = [], {t: 0 for t in tiers}, 0
            drift = max([global_drift, *(abs(t_real[t] - sum_real.get(t, 0)) for t in tiers)])
        else:
            arm_rows = [p for p in root_pos if isinstance(p, dict) and _norm_arm(str(p.get("arm") or "")) == _norm_arm(arm)]
            open_pos = _parse_open_pos(tag, arm, tiers, t_grp, arm_rows, market)
            t_upnl = {t: sum(o.upnl_e8 for o in open_pos if o.tier == t) for t in tiers}
            st_d = max((abs(int(td.get("max_abs_drift_e8", 0))) for td in t_map.values()), default=0)
            drift = max([global_drift, st_d, *(abs(t_upnl[t] - st_upnl.get(t, 0)) for t in tiers)])
            snap_gap = sum(t_real.values()) - sum(st_real.values())
        arms_out[arm] = ArmData(arm, tiers, t_cap, t_grp, trades, tuple(open_pos), t_real, t_upnl, {t: t_real[t] + t_upnl[t] for t in tiers}, drift, slot_v, drift_v, snap_gap)
    min_p, max_p = min((m.pulses[0] for m in market.values() if m.pulses), default=0), max((m.pulses[-1] for m in market.values() if m.pulses), default=0)
    hrs = (max_p - min_p + 1) / 60.0 if market and max_p >= min_p > 0 else 0.0
    return VaultData(tag, root, min_p, max_p, hrs, market, arms_out, max((a.conservation_drift_e8 for a in arms_out.values()), default=0), sum(m.gap_count for m in market.values()))

def make_synthetic_vault(tag: str = "V421") -> VaultData:
    t_up = tag.upper()
    arm_names = (("EXP_00_CTRL", "EXP_05_DIR_DRIFT") if t_up.startswith("V5") else (("M1_CycleV1", "M3_Ref", "M4_CycleV1") if t_up.startswith("V41") else ("M1_FortressV3", "M1_Ref", "M3_CycleV1", "M3_Ref", "M4_FortressV3", "M4_Ref")))
    tiers, t_cap = ("T100", "T200", "T1000", "T2000"), {"T100": 100 * E8, "T200": 200 * E8, "T1000": 1000 * E8, "T2000": CAPITAL_4TIERS_E8 - 1300 * E8}
    t_grp, pulses, syms = {"T100": "Small", "T200": "Small", "T1000": "Large", "T2000": "Large"}, tuple(range(1, 721)), sorted(UNIVERSE_18)
    ts_ns = tuple(1_760_000_000_000_000_000 + p * 60_000_000_000 for p in pulses)
    market = {sym: MarketSeries(sym, pulses, ts_ns, tuple(
        (bp := (20 + idx * 5) * E8) + (bp * ((((p % 24) - 12) * 10) if idx % 3 == 2 else ((1 if idx % 3 == 0 else -1) * (
            0 if p <= 360 else ((660 * (p - 360)) // 60 if p <= 420 else (660 if p <= 520 else (660 - (510 * (p - 520)) // 80 if p <= 600 else 150))))))) // 10_000
        for p in pulses), (((150 * E8) if (sym in HIVOL_12 or sym not in STANDARD_12) else (2500 * E8)),) * 720, 0) for idx, sym in enumerate(syms)}
    s_up = next(s for i, s in enumerate(syms) if i % 3 == 0 and s in STANDARD_12 and s not in HIVOL_12); s_dn = next(s for i, s in enumerate(syms) if i % 3 == 1 and s not in STANDARD_12)
    s_thin, s_std = next(s for s in syms if s not in STANDARD_12 and s != s_dn), next(s for s in syms if s in STANDARD_12 and s not in HIVOL_12 and s != s_up)
    arms_out = {}
    for ai, arm in enumerate(arm_names):
        specs = (("T100", s_up, "LONG", 420, 900_000, (18 + ai) * E8, 200 * E8, False, "TP", 25), ("T200", s_std, "SHORT", 450, 600_000, -(12 + ai) * E8, 300 * E8, False, "SL", 40),
                 ("T1000", s_dn, "LONG", 480, 300_000, -(85 + ai) * E8, 400 * E8, True, "LIQUIDATION", 15), ("T2000", s_thin, "SHORT", 500, 450, (6 + ai) * E8, 450 * E8, False, "SCALP_TP", 12),
                 ("T1000", s_dn, "SHORT", 540, 1_800_000, (42 + ai) * E8, 600 * E8, False, "DRIFT_TP", 30), ("T200", s_up, "LONG", 620, 750, -(4 + ai) * E8, 150 * E8, False, "STOP", 18))
        trs = tuple(TradeRec(arm, t, t_grp[t], sym, side, (ms := market[sym]).ts_ns[pi], ms.ts_ns[pi] + hm * 1_000_000, ms.pulses[pi], min(720, ms.pulses[pi] + max(1, hm // 60_000)),
                             pnl, ne8, ne8 // 5, liq, pnl > 0, rsn, hm, ms.l5_e8[pi], ms.l5_e8[pi] // 5, qw) for t, sym, side, pi, hm, pnl, ne8, liq, rsn, qw in specs)
        ops = (OpenPosRec(arm, "T100", "Small", s_up, "LONG", market[s_up].ts_ns[680], market[s_up].pulses[680], (5 + ai) * E8, 180 * E8, 36 * E8, market[s_up].l5_e8[680]),
               OpenPosRec(arm, "T2000", "Large", s_thin, "SHORT", market[s_thin].ts_ns[690], market[s_thin].pulses[690], -(11 + ai) * E8, 350 * E8, 70 * E8, market[s_thin].l5_e8[690]))
        t_real, t_upnl = {t: sum(r.net_pnl_e8 for r in trs if r.tier == t) for t in tiers}, {t: sum(o.upnl_e8 for o in ops if o.tier == t) for t in tiers}
        arms_out[arm] = ArmData(arm, tiers, dict(t_cap), dict(t_grp), trs, ops, t_real, t_upnl, {t: t_real[t] + t_upnl[t] for t in tiers}, 0, {s_std: 2 + ai}, {s_dn: 3 + ai}, 0)
    return VaultData(tag, f"<synthetic:{tag}>", 1, 720, 12.0, market, arms_out, 0, 0)
