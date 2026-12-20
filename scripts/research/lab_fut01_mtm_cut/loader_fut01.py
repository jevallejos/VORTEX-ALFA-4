"""Multi-vault causal loader & Peak/Coma Block-A auditor for LAB-FUT-01."""
from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass
import json
from pathlib import Path
import sys
from typing import Any, Iterator

from . import BANDS_BPS, PRE_V5_MAX_PULSE, SCALE, THIN_5

TIERS_4 = ("Tier100", "Tier200", "Tier1000", "Tier2000")
TIER_W0_E8 = {t: int(t[4:]) * SCALE for t in TIERS_4}
L5_TAG_V5, L5_TAG_PROXY = "[EMPIRICAL_REAL_V5_62H]", "[BOUNDED_L5_PROXY_FROM_V5]"
_OPEN_EVS = frozenset({"open", "fill", "open_fill", "entry_fill", "position_open", "trade_open", "entry"})

class SchemaKeyError(KeyError):
    """Raised when a required vault schema key is missing (never includes raw values)."""

@dataclass(slots=True)
class PositionRec:
    pos_id: str; symbol: str; side: str; open_ts_s: int; close_ts_s: int
    open_pulse: int; close_pulse: int; entry_price_e8: int; qty_e8: int
    notional_e8: int; margin_e8: int; entry_fee_e8: int; real_net_pnl_e8: int
    eof_upnl_e8: int; exit_reason: str; duration_ms: int; is_sub1s: bool

@dataclass(slots=True)
class PulseRec:
    pulse: int; ts_s: int; op_wallet_e8: int; vault_locked_e8: int
    open_upnl_e8: int; total_mtm_e8: int; drift_e8: int

@dataclass(slots=True)
class PortfolioData:
    corpus_id: str; arm: str; tier: str; w_0_e8: int; is_small: bool
    pulses: list[PulseRec]; positions: list[PositionRec]; slot_veto_pulses: list[int]
    l5_proxy_tag: str; entry_fee_booked_at_open: bool
    median_tp_roi_bps: int; median_trade_dur_s: int
    market_by_pulse: dict[int, dict[str, tuple[int, int, int, int]]]
    l5_medians: dict[str, tuple[int, int, int]]

@dataclass(slots=True)
class VaultBundle:
    health: dict[str, dict[str, Any]]; corpora: dict[str, list[PortfolioData]]
    diag_m3: list[PortfolioData]; block_a: dict[str, Any]

def _resolve_vault_dir(vault_dir: str) -> Path:
    p = Path(vault_dir)
    return p / "vault_v4_168h" if (p / "vault_v4_168h").is_dir() and not (p / "M1_CycleV1").is_dir() else p

def _iter_jsonl(path: Path | str, counts: dict[str, int] | None = None) -> Iterator[tuple[dict[str, Any], bool]]:
    """Stream JSONL yielding (rec_dict, is_trailing_partial); tolerate 1 final partial line."""
    with Path(path).open("rb") as fh:
        for raw in fh:
            if not raw.strip(): continue
            try: obj = json.loads(raw)
            except (json.JSONDecodeError, UnicodeDecodeError):
                if not raw.endswith(b"\n"):
                    if counts is not None: counts["trailing_eof_partial_lines"] = counts.get("trailing_eof_partial_lines", 0) + 1
                    yield {}, True
                elif counts is not None: counts["corrupt_jsonl_lines"] = counts.get("corrupt_jsonl_lines", 0) + 1
                continue
            if isinstance(obj, dict): yield obj, False
            elif counts is not None: counts["corrupt_jsonl_lines"] = counts.get("corrupt_jsonl_lines", 0) + 1

def _pick(d: dict[str, Any], aliases: tuple[str, ...], file_tag: str, required: bool = True, default: Any = None) -> Any:
    """Resolve schema-adaptive keys with E8 fallback and value-free SchemaKeyError."""
    want_e8 = aliases[0].endswith("_e8")
    for k in aliases:
        if (v := d.get(k)) is not None and not isinstance(v, bool):
            if not want_e8: return v
            if k.endswith("_e8"): return v if isinstance(v, int) else int(round(float(v)))
            return v * SCALE if isinstance(v, int) else int(round(float(v) * SCALE))
    if required: raise SchemaKeyError(f"{file_tag}: missing {aliases[0]}; keys={sorted(d.keys())}")
    return default

def _pick_ts(d: dict[str, Any], aliases: tuple[str, ...], ftag: str, required: bool = True) -> tuple[int, int]:
    for k in aliases:
        if (v := d.get(k)) is not None and not isinstance(v, bool):
            iv = int(round(float(v))) if isinstance(v, float) else int(v)
            ms = (iv // 1_000_000 if k.endswith("_ns") else iv if k.endswith("_ms") else (int(round(float(v) * 1000.0)) if isinstance(v, float) else iv * 1000) if (k.endswith(("_s", "_sec")) or k == "sec_epoch" or iv < 10**11) else (iv if iv < 10**14 else (iv // 1000 if iv < 10**17 else iv // 1_000_000)))
            return ms // 1000, ms
    if required: raise SchemaKeyError(f"{ftag}: missing {aliases[0]}; keys={sorted(d.keys())}")
    return -1, -1

def _norm_arm(raw: Any) -> str: return str(raw or "").strip().replace("_", "").lower()
def _norm_side(raw: Any) -> str:
    s = str(raw or "").strip().upper()
    return "LONG" if s in ("LONG", "BUY", "B") else ("SHORT" if s in ("SHORT", "SELL", "S") else s)
def _norm_tier(raw: Any, w0_e8: int = 0) -> str:
    s = str(raw).strip() if raw is not None else ""
    if s in TIERS_4: return s
    dg = "".join(c for c in s if c.isdigit())
    return f"Tier{dg}" if dg and f"Tier{dg}" in TIERS_4 else next((t for t, tw in TIER_W0_E8.items() if tw == w0_e8), s or "Tier100")
def _imedian(vals: list[int]) -> int:
    if not vals: return 0
    s = sorted(vals); m = len(s) >> 1
    return s[m] if (len(s) & 1) else (s[m - 1] + s[m]) // 2
def _pulse_at(ts_s: int, p_ts: list[int], p_seq: list[int]) -> int:
    return 0 if not p_ts else p_seq[max(0, bisect_right(p_ts, ts_s) - 1)]

def _iter_regime(path: Path, counts: dict[str, int]) -> Iterator[tuple[str, PulseRec, int | None]]:
    for rec, isp in _iter_jsonl(path, counts):
        if isp: continue
        p, (ts_s, _) = int(_pick(rec, ("pulse", "pulse_seq", "pulse_idx", "p"), "regime_1m")), _pick_ts(rec, ("ts_s", "ts", "timestamp_s", "ts_ms", "ts_ns"), "regime_1m")
        sub = rec.get("tiers") or rec.get("portfolios") or rec.get("snapshots")
        rows = [(_norm_tier(_pick(v, ("tier", "tier_id", "portfolio"), "regime_1m", False, k)), v) for k, v in sub.items() if isinstance(v, dict)] if isinstance(sub, dict) else ([(_norm_tier(_pick(v, ("tier", "tier_id", "portfolio"), "regime_1m")), v) for v in sub if isinstance(v, dict)] if isinstance(sub, list) else [(_norm_tier(_pick(rec, ("tier", "tier_id", "portfolio"), "regime_1m")), rec)])
        for tier, td in rows:
            op, vl = int(_pick(td, ("op_wallet_e8", "wallet_e8", "operating_wallet_e8", "cash_e8", "balance_e8", "op_wallet", "wallet"), "regime_1m")), int(_pick(td, ("vault_locked_e8", "vault_e8", "locked_vault_e8", "vlock_e8", "vault_locked"), "regime_1m", False, 0))
            up, mtm = int(_pick(td, ("open_upnl_e8", "upnl_e8", "unrealized_pnl_e8", "unrealized_e8", "open_upnl", "upnl"), "regime_1m")), int(_pick(td, ("total_mtm_e8", "equity_mtm_e8", "equity_e8", "e_total_mtm_e8", "total_equity_e8", "mtm_e8", "total_mtm", "equity"), "regime_1m"))
            w0 = _pick(td, ("w_0_e8", "w0_e8", "initial_equity_e8", "capital_e8"), "regime_1m", False)
            yield tier, PulseRec(p, ts_s, op, vl, up, mtm, (op + vl + up) - mtm), (int(w0) if w0 is not None else None)

def audit_vault_health(vault_dir: str, vault_label: str, expected_arm_files: int | None = None) -> dict[str, Any]:
    """Scan all arm JSONL files checking corruption, regime_1m pulse gaps, and i128 drift."""
    vdir, counts = _resolve_vault_dir(vault_dir), {"corrupt_jsonl_lines": 0, "trailing_eof_partial_lines": 0}
    arm_dirs = sorted(p for p in vdir.iterdir() if p.is_dir() and not p.name.startswith("."))
    arm_files = pulse_gaps = max_drift = 0; min_p = max_p = min_ts = max_ts = None
    if (mp := vdir / "market_1m.jsonl").is_file():
        for _ in _iter_jsonl(mp, counts): pass
    for adir in arm_dirs:
        for jp in sorted(adir.glob("*.jsonl")):
            arm_files += 1
            if jp.name != "regime_1m.jsonl":
                for _ in _iter_jsonl(jp, counts): pass
            else:
                pset: set[int] = set()
                for _, pr, _ in _iter_regime(jp, counts):
                    pset.add(pr.pulse); max_drift = max(max_drift, abs(pr.drift_e8))
                    min_p, max_p = (pr.pulse if min_p is None else min(min_p, pr.pulse)), (pr.pulse if max_p is None else max(max_p, pr.pulse))
                    min_ts, max_ts = (pr.ts_s if min_ts is None else min(min_ts, pr.ts_s)), (pr.ts_s if max_ts is None else max(max_ts, pr.ts_s))
                if pset: pulse_gaps += (max(pset) - min(pset) + 1) - len(pset)
    hrs = ((max_ts - min_ts) / 3600.0) if (min_ts is not None and max_ts is not None and max_ts > min_ts) else (((max_p - min_p + 1) / 60.0) if min_p is not None and max_p is not None else 0.0)
    files_ok = expected_arm_files is None or arm_files == expected_arm_files
    return {"vault_label": vault_label, "vault_dir": str(vdir), "arm_dirs": len(arm_dirs), "arm_files": arm_files, "expected_arm_files": expected_arm_files, "arm_files_ok": files_ok, "corrupt_jsonl_lines": counts["corrupt_jsonl_lines"], "trailing_eof_partial_lines": counts["trailing_eof_partial_lines"], "pulse_gaps": pulse_gaps, "max_abs_drift_e8": max_drift, "min_pulse": min_p or 0, "max_pulse": max_p or 0, "hours": hrs, "all_ok": counts["corrupt_jsonl_lines"] == 0 and pulse_gaps == 0 and max_drift == 0 and files_ok}

def _load_market(vdir: Path, counts: dict[str, int], v5_meds: dict[str, tuple[int, int, int]] | None) -> tuple[dict[int, dict[str, tuple[int, int, int, int]]], dict[str, tuple[int, int, int]]]:
    if not (mpath := vdir / "market_1m.jsonl").is_file(): return {}, v5_meds or {}
    mkt: dict[int, dict[str, tuple[int, int, int, int]]] = {}; bids, asks, sprs, gb, ga, gs = {}, {}, {}, [], [], []
    for rec, isp in _iter_jsonl(mpath, counts):
        if isp: continue
        p, sn = int(_pick(rec, ("pulse", "pulse_seq", "pulse_idx", "p"), "market_1m")), (rec.get("symbols") or rec.get("bars") or rec.get("markets") or rec.get("data"))
        items = list(sn.items()) if isinstance(sn, dict) else ([(_pick(x, ("symbol", "sym"), "market_1m"), x) for x in sn if isinstance(x, dict)] if isinstance(sn, list) else [(_pick(rec, ("symbol", "sym"), "market_1m"), rec)])
        pmap = mkt.setdefault(p, {})
        for sym, b in items:
            s = str(sym); mrk = int(_pick(b, ("mark_e8", "close_mark_e8", "mark_px_e8", "mid_e8", "close_mid_e8", "close_e8", "price_e8", "mark", "mid", "close", "price"), "market_1m"))
            bl5, al5 = int(_pick(b, ("min_bid_l5_e8", "bid_l5_e8", "l5_bid_e8", "bid_depth_l5_e8", "min_bid_l5", "bid_l5"), "market_1m", False, 0)), int(_pick(b, ("min_ask_l5_e8", "ask_l5_e8", "l5_ask_e8", "ask_depth_l5_e8", "min_ask_l5", "ask_l5"), "market_1m", False, 0))
            sp = _pick(b, ("spread_1m_bps_e8", "spread_bps_e8", "spread_max_1m_bps_e8", "spread_bps", "spread_max_1m_bps", "spread"), "market_1m", False, None); sp_i = int(sp) if sp is not None else -1
            if v5_meds is None:
                if bl5 > 0: bids.setdefault(s, []).append(bl5); gb.append(bl5)
                if al5 > 0: asks.setdefault(s, []).append(al5); ga.append(al5)
                if sp_i >= 0: sprs.setdefault(s, []).append(sp_i); gs.append(sp_i)
                pmap[s] = (mrk, bl5, al5, max(0, sp_i))
            else:
                mb, ma, ms = v5_meds.get(s, v5_meds.get("__GLOBAL__", (0, 0, 0))); pmap[s] = (mrk, bl5 or mb, al5 or ma, sp_i if sp_i >= 0 else ms)
    if v5_meds is not None: return mkt, v5_meds
    meds = {s: (_imedian(bids.get(s, gb)), _imedian(asks.get(s, ga)), _imedian(sprs.get(s, gs))) for s in set(bids) | set(asks) | set(sprs)}; meds["__GLOBAL__"] = (_imedian(gb), _imedian(ga), _imedian(gs))
    return mkt, meds

def _build_v41_causal_market(pulses: list[PulseRec], obs: list[tuple[int, str, int]], v5_meds: dict[str, tuple[int, int, int]]) -> dict[int, dict[str, tuple[int, int, int, int]]]:
    obs.sort(key=lambda x: x[0]); last_px, mkt, idx, n, g = {}, {}, 0, len(obs), v5_meds.get("__GLOBAL__", (0, 0, 0))
    for pr in pulses:
        while idx < n and obs[idx][0] <= pr.ts_s:
            if obs[idx][2] > 0: last_px[obs[idx][1]] = obs[idx][2]
            idx += 1
        mkt[pr.pulse] = {sym: (px, *v5_meds.get(sym, g)) for sym, px in last_px.items()}
    return mkt

def _extract_open_map(obj: dict[str, Any], default_arm: str = "") -> tuple[dict[tuple[str, str], list[dict[str, Any]]], bool]:
    out: dict[tuple[str, str], list[dict[str, Any]]] = {}; has_key = "open_positions" in obj or "positions" in obj
    def add(items: Any, ad: str, td: str) -> None:
        for op in items or ():
            if isinstance(op, dict): out.setdefault((_norm_arm(op.get("arm") or ad), _norm_tier(op.get("tier") or op.get("tier_id") or op.get("portfolio") or td)), []).append(op)
    add(obj.get("open_positions") or obj.get("positions"), default_arm, "")
    for key in ("snapshots", "portfolios"):
        coll = obj.get(key)
        for it in (coll.values() if isinstance(coll, dict) else (coll if isinstance(coll, list) else ())):
            if isinstance(it, dict):
                has_key = has_key or ("open_positions" in it or "positions" in it)
                add(it.get("open_positions") or it.get("positions"), str(it.get("arm") or default_arm), str(it.get("tier") or it.get("tier_id") or it.get("portfolio") or ""))
    return out, has_key

def _pos_from_raw(raw: dict[str, Any], arm: str, tier: str, ftag: str, p_ts: list[int], p_seq: list[int], is_open: bool, idx: int) -> PositionRec:
    sym, side = str(_pick(raw, ("symbol", "sym", "ticker"), ftag)), _norm_side(_pick(raw, ("side", "direction"), ftag))
    epx = int(_pick(raw, ("entry_price_e8", "entry_px_e8", "avg_entry_px_e8", "entry_price", "entry_px", "price_e8"), ftag))
    cts_s, cts_ms = (-1, -1) if is_open else _pick_ts(raw, ("close_ts_ns", "close_ts_ms", "close_ts_s", "close_ts", "ts_ns", "ts_ms", "ts_s", "ts"), ftag)
    ots_s, ots_ms = _pick_ts(raw, ("first_fill_ts_ns", "open_ts_ns", "entry_ts_ns", "open_ts_ms", "entry_ts_ms", "open_ts_s", "entry_ts_s", "open_ts", "entry_ts", "opened_at_ns", "ts_ns", "ts_ms", "ts_s", "ts"), ftag, False)
    dms, hns, hs = raw.get("duration_ms") or raw.get("hold_ms"), raw.get("hold_ns"), raw.get("hold_secs") or raw.get("hold_s") or raw.get("duration_s")
    dur_ms = int(round(float(dms))) if (dms is not None and not isinstance(dms, bool)) else (int(hns) // 1_000_000 if hns is not None else (int(round(float(hs) * 1000.0)) if hs is not None else (max(0, cts_ms - ots_ms) if (not is_open and ots_ms >= 0 and cts_ms >= ots_ms) else 0)))
    if ots_s < 0 and cts_ms >= 0: ots_ms = max(0, cts_ms - dur_ms); ots_s = ots_ms // 1000
    pid = str(_pick(raw, ("pos_id", "pos_key", "position_id", "trade_id", "id"), ftag, False) or f"{arm}:{tier}:{sym}:{side}:{ots_s}:{idx}")
    qty, notl = int(_pick(raw, ("qty_e8", "filled_qty_e8", "size_e8", "qty", "size"), ftag, False, 0)), int(_pick(raw, ("notional_e8", "filled_notional_e8", "entry_notional_e8", "effective_clip_e8", "target_notional_e8", "mark_notional_e8", "notional", "clip_usd"), ftag, False, 0))
    if notl <= 0 and qty > 0 and epx > 0: notl = (qty * epx) // SCALE
    if qty <= 0 and notl > 0 and epx > 0: qty = (notl * SCALE) // epx
    mgn = int(_pick(raw, ("margin_e8", "init_margin_e8", "collateral_e8", "margin"), ftag, False, 0)) or (notl // max(1, int(_pick(raw, ("leverage",), ftag, False, 5) or 5)))
    efee = int(_pick(raw, ("entry_fee_e8", "fee_in_e8", "open_fee_e8", "entry_fee"), ftag, False, -1))
    if efee < 0: totf = int(_pick(raw, ("fee_e8", "fees_e8"), ftag, False, 0)); efee = totf // 2 if (not is_open and totf > 0) else max(0, totf)
    op, cp = int(_pick(raw, ("open_pulse", "entry_pulse"), ftag, False, 0)) or _pulse_at(ots_s, p_ts, p_seq), -1 if is_open else (int(_pick(raw, ("close_pulse", "pulse_seq", "pulse"), ftag, False, 0)) or _pulse_at(cts_s, p_ts, p_seq))
    pnl = 0 if is_open else _pick(raw, ("real_net_pnl_e8", "net_e8", "net_pnl_e8", "pnl_e8", "realized_pnl_e8", "net_pnl"), ftag, False, None)
    if pnl is None: pnl = (int(gr) - int(_pick(raw, ("fee_e8", "fees_e8"), ftag, False, efee)) - int(_pick(raw, ("funding_e8", "fund_e8"), ftag, False, 0))) if (gr := _pick(raw, ("gross_e8", "gross_pnl_e8", "gross"), ftag, False)) is not None else int(_pick(raw, ("real_net_pnl_e8", "net_e8", "net_pnl_e8"), ftag))
    upnl = int(_pick(raw, ("eof_upnl_e8", "upnl_e8", "unrealized_e8", "unrealized_pnl_e8"), ftag, False, 0)) if is_open else 0
    return PositionRec(pid, sym, side, ots_s, cts_s, op, cp, epx, qty, notl, mgn, efee, int(pnl), upnl, "OPEN_EOF" if is_open else str(_pick(raw, ("exit_reason", "close_reason", "reason"), ftag, False, "CLOSED")), dur_ms, (not is_open) and (0 <= dur_ms < 1000))

def _load_arm(vdir: Path, arm: str, cid: str, mkt: dict[int, dict[str, tuple[int, int, int, int]]], meds: dict[str, tuple[int, int, int]], tag: str, ls_open: dict[tuple[str, str], list[dict[str, Any]]], has_ls_open: bool, ls_w0: dict[tuple[str, str], int], counts: dict[str, int]) -> list[PortfolioData]:
    adir, ak, pulses_by_t, w0_by_t = vdir / arm, _norm_arm(arm), {}, {}
    for tier, pr, w0 in _iter_regime(adir / "regime_1m.jsonl", counts):
        pulses_by_t.setdefault(tier, {})[pr.pulse] = pr
        if w0 is not None: w0_by_t[tier] = w0
    sorted_p = {t: [pm[k] for k in sorted(pm)] for t, pm in pulses_by_t.items()}
    ref_p = sorted_p.get(next(iter(sorted_p), ""), []); p_ts, p_seq = [x.ts_s for x in ref_p], [x.pulse for x in ref_p]
    sum_open, has_sum_open = _extract_open_map(json.loads(spath.read_text(encoding="utf-8")), arm) if (spath := adir / "summary.json").is_file() else ({}, False)
    last_snap: dict[str, Any] | None = None
    for rec, isp in (_iter_jsonl(ospath, counts) if (ospath := adir / "open_snap_15m.jsonl").is_file() else ()):
        if not isp: last_snap = rec
    snap_rows = list(last_snap.get("positions") or last_snap.get("open_positions") or ([last_snap] if "symbol" in last_snap or "sym" in last_snap else [])) if last_snap else []
    closed_by_t, obs, vetoes, ev_opens = {}, [], {}, {}
    for idx, (t, isp) in enumerate(_iter_jsonl(tpath, counts) if (tpath := adir / "trades.jsonl").is_file() else ()):
        if isp: continue
        tier = _norm_tier(_pick(t, ("tier", "tier_id", "portfolio"), "trades"))
        pos = _pos_from_raw(t, arm, tier, "trades", p_ts, p_seq, False, idx); closed_by_t.setdefault(tier, []).append(pos)
        if not mkt:
            obs.append((pos.open_ts_s, pos.symbol, pos.entry_price_e8))
            if (ex := _pick(t, ("exit_px_e8", "exit_price_e8", "close_px_e8", "close_price_e8", "exit_px"), "trades", False)) is not None: obs.append((pos.close_ts_s, pos.symbol, int(ex)))
    for rec, isp in (_iter_jsonl(epath, counts) if (epath := adir / "events.jsonl").is_file() else ()):
        if isp: continue
        et, (ts_s, _) = str(_pick(rec, ("event_type", "event", "type", "kind"), "events", False, "")).lower(), _pick_ts(rec, ("ts_s", "ts", "timestamp_s", "ts_ms", "ts_ns"), "events", False)
        ep = int(_pick(rec, ("pulse", "pulse_seq", "pulse_idx", "p"), "events", False, 0)) or (_pulse_at(ts_s, p_ts, p_seq) if ts_s >= 0 else 0)
        if not mkt and ts_s >= 0 and (sym := rec.get("symbol") or rec.get("sym")) and (mpx := _pick(rec, ("mark_e8", "mark_px_e8", "mid_e8", "price_e8", "px_e8", "entry_px_e8", "exit_px_e8"), "events", False)) is not None: obs.append((ts_s, str(sym), int(mpx)))
        if "slot_veto" in et:
            rt = _pick(rec, ("tier", "tier_id", "portfolio"), "events", False)
            for tg in ([_norm_tier(rt)] if rt is not None else list(sorted_p)): vetoes.setdefault(tg, set()).add(ep)
        elif et in _OPEN_EVS and (rt := _pick(rec, ("tier", "tier_id", "portfolio"), "events", False)) is not None: ev_opens.setdefault(_norm_tier(rt), []).append(rec)
    out: list[PortfolioData] = []
    for tier in sorted(sorted_p, key=lambda t: (TIERS_4.index(t) if t in TIERS_4 else 99, t)):
        plist, closed = sorted_p[tier], closed_by_t.get(tier, [])
        t_pts, t_seq = [x.ts_s for x in plist], [x.pulse for x in plist]
        w0 = ls_w0.get((ak, tier)) or w0_by_t.get(tier) or TIER_W0_E8.get(tier) or (plist[0].op_wallet_e8 + plist[0].vault_locked_e8 if plist else 0)
        seen_ids, seen_sigs = {p.pos_id for p in closed}, {(p.symbol, p.side, p.open_ts_s) for p in closed}
        snap_t = [s for s in snap_rows if _norm_tier(s.get("tier") or s.get("tier_id"), w0) == tier and str(_pick(s, ("pos_id", "trade_id", "id"), "open_snap", False, "")) not in seen_ids]
        raw_opens = ls_open.get((ak, tier), []) if has_ls_open else (sum_open.get((ak, tier), []) if has_sum_open else (snap_t or ev_opens.get(tier, [])))
        snap_idx: dict[tuple[str, str, int], list[dict[str, Any]]] = {}
        for s in snap_t: snap_idx.setdefault((_norm_side(s.get("side") or s.get("direction")), str(s.get("symbol") or s.get("sym")), int(_pick(s, ("entry_px_e8", "entry_price_e8"), "open_snap", False, 0))), []).append(s)
        opens: list[PositionRec] = []
        for idx, ro in enumerate(raw_opens):
            pos = _pos_from_raw(ro, arm, tier, "open_pos", t_pts, t_seq, True, idx)
            if pos.pos_id in seen_ids or (pos.symbol, pos.side, pos.open_ts_s) in seen_sigs: continue
            if matches := snap_idx.get((pos.side, pos.symbol, pos.entry_price_e8)):
                sp = matches.pop(0)
                pos = PositionRec(str(_pick(sp, ("pos_id", "trade_id", "id"), "open_snap", False, pos.pos_id)), pos.symbol, pos.side, pos.open_ts_s, -1, pos.open_pulse, -1, pos.entry_price_e8, pos.qty_e8, pos.notional_e8, pos.margin_e8, int(_pick(sp, ("open_fee_e8", "entry_fee_e8", "fee_in_e8"), "open_snap", False, pos.entry_fee_e8)), 0, pos.eof_upnl_e8, "OPEN_EOF", pos.duration_ms, False)
            seen_ids.add(pos.pos_id); seen_sigs.add((pos.symbol, pos.side, pos.open_ts_s)); opens.append(pos)
            if not mkt and pos.open_ts_s >= 0: obs.append((pos.open_ts_s, pos.symbol, pos.entry_price_e8))
        cmkt = mkt if mkt else _build_v41_causal_market(plist, list(obs), meds)
        if not mkt and plist and opens:
            eof_m = cmkt.get(plist[-1].pulse, {})
            for i, p in enumerate(opens):
                if p.eof_upnl_e8 == 0 and (mrk := eof_m.get(p.symbol, (0,))[0]) > 0 and p.entry_price_e8 > 0:
                    opens[i] = PositionRec(p.pos_id, p.symbol, p.side, p.open_ts_s, -1, p.open_pulse, -1, p.entry_price_e8, p.qty_e8, p.notional_e8, p.margin_e8, p.entry_fee_e8, 0, (((mrk - p.entry_price_e8) if p.side == "LONG" else (p.entry_price_e8 - mrk)) * p.qty_e8) // SCALE, "OPEN_EOF", p.duration_ms, False)
        ofee, csum, eof_cash = sum(p.entry_fee_e8 for p in opens), sum(p.real_net_pnl_e8 for p in closed), (plist[-1].op_wallet_e8 + plist[-1].vault_locked_e8 if plist else w0)
        booked = ofee > 0 and abs((w0 + csum - ofee) - eof_cash) < abs((w0 + csum) - eof_cash)
        tp_rois = [(p.real_net_pnl_e8 * 10_000) // max(1, p.notional_e8) for p in closed if "tp" in p.exit_reason.lower() or "takeprofit" in p.exit_reason.lower()] or [(p.real_net_pnl_e8 * 10_000) // max(1, p.notional_e8) for p in closed if p.real_net_pnl_e8 > 0]
        out.append(PortfolioData(cid, arm, tier, w0, w0 <= 200 * SCALE, plist, closed + opens, sorted(vetoes.get(tier, ())), tag, booked, _imedian(tp_rois), _imedian([p.duration_ms // 1000 for p in closed]), cmkt, meds))
    return out
def _load_vault_spec(vdir: Path, arms: tuple[str, ...], cid: str, v5_meds: dict[str, tuple[int, int, int]] | None, tag: str) -> tuple[list[PortfolioData], dict[str, tuple[int, int, int]]]:
    counts = {"corrupt_jsonl_lines": 0, "trailing_eof_partial_lines": 0}; mkt, meds = _load_market(vdir, counts, v5_meds); ls_open, has_ls_open, ls_w0 = {}, False, {}
    if (lpath := vdir / "latest_state.json").is_file():
        ls = json.loads(lpath.read_text(encoding="utf-8")); ls_open, has_ls_open = _extract_open_map(ls)
        ls_w0 = {(_norm_arm(s.get("arm")), _norm_tier(s.get("tier"))): int(w0) for s in (ls.get("snapshots") or ()) if isinstance(s, dict) and (w0 := _pick(s, ("w_0_e8", "w0_e8", "initial_equity_e8"), "latest_state", False)) is not None}
    plist = [p for arm in arms if (vdir / arm).is_dir() for p in _load_arm(vdir, arm, cid, mkt, meds, tag, ls_open, has_ls_open, ls_w0, counts)]
    if any(p.entry_fee_booked_at_open for p in plist):
        for p in plist:
            if not any(x.close_ts_s < 0 for x in p.positions): p.entry_fee_booked_at_open = True
    return plist, meds
def load_all_corpora(v5_dir: str, v421_dir: str, v41_dir: str) -> VaultBundle:
    """Audit all three vaults and load target LAB-FUT-01 corpora plus Block A."""
    v5_p, v421_p, v41_p = _resolve_vault_dir(v5_dir), _resolve_vault_dir(v421_dir), _resolve_vault_dir(v41_dir)
    health = {"V5_62H": audit_vault_health(str(v5_p), "V5_62H", 28), "V421_134H": audit_vault_health(str(v421_p), "V421_134H", 44), "V41_EOF_42H": audit_vault_health(str(v41_p), "V41_EOF_42H")}
    exp05, v5_meds = _load_vault_spec(v5_p, ("EXP_05_DIR_DRIFT",), "V5_62H_EXP05", None, L5_TAG_V5)
    ctrl, _ = _load_vault_spec(v5_p, ("EXP_00_CTRL",), "V5_62H_CTRL", v5_meds, L5_TAG_V5)
    f3, _ = _load_vault_spec(v421_p, ("M1_FortressV3", "M4_FortressV3"), "V421_134H_F3", v5_meds, L5_TAG_PROXY)
    m3, _ = _load_vault_spec(v421_p, ("M3_CycleV1",), "V421_134H_M3_DIAG", v5_meds, L5_TAG_PROXY)
    v41, _ = _load_vault_spec(v41_p, ("M1_CycleV1", "M4_CycleV1"), "V41_EOF_42H", v5_meds, L5_TAG_PROXY)
    corpora = {"V5_62H_EXP05": exp05, "V5_62H_CTRL": ctrl, "V421_134H_F3": f3, "V41_EOF_42H": v41}
    return VaultBundle(health, corpora, m3, compute_block_a(corpora, m3))

def _slice_metrics(plist: list[PortfolioData], p_min: int | None = None, p_max: int | None = None) -> dict[str, Any]:
    pmaps = [{pr.pulse: pr for pr in pf.pulses if (p_min is None or pr.pulse >= p_min) and (p_max is None or pr.pulse <= p_max)} for pf in plist]
    last_pr: list[PulseRec | None] = [None] * len(plist); series: list[tuple[int, int, int, int]] = []
    for p in sorted({p for pm in pmaps for p in pm}):
        tot_mtm = tot_w0 = ts_s = 0
        for i, pm in enumerate(pmaps):
            if p in pm: last_pr[i] = pm[p]
            if (cur := last_pr[i]) is not None: tot_mtm += cur.total_mtm_e8; tot_w0 += plist[i].w_0_e8; ts_s = max(ts_s, cur.ts_s)
        if tot_w0 > 0: series.append((p, ts_s, tot_mtm, tot_w0))
    if not series: return {"pulses_count": 0, "peak_mtm_pct": 0.0, "end_mtm_pct": 0.0, "pct_time_red": 0.0, "minutes_above_band": {b: 0 for b in BANDS_BPS}, "first_crossings": {b: None for b in BANDS_BPS}}
    peak, end_pct, red_pct = max((m - w) * 100.0 / w for _, _, m, w in series), (series[-1][2] - series[-1][3]) * 100.0 / series[-1][3], sum(1 for _, _, m, w in series if m < w) * 100.0 / len(series)
    mins, crossings = {b: sum(1 for _, _, m, w in series if (m - w) * 10_000 >= b * w) for b in BANDS_BPS}, {}
    for b in BANDS_BPS:
        if (hit := next(((p, ts_s) for p, ts_s, m, w in series if (m - w) * 10_000 >= b * w), None)) is None: crossings[b] = None; continue
        cp, cts = hit; n_open = n_green = n_bab = n_r30 = n_r60 = m_notl = 0; ratios: list[tuple[float, int]] = []
        for pf in plist:
            g = pf.l5_medians.get("__GLOBAL__", (0, 0, 0))
            for pos in pf.positions:
                if not ((pos.open_ts_s <= cts if pos.open_ts_s >= 0 else pos.open_pulse <= cp) and (pos.close_ts_s == -1 or pos.close_ts_s > cts)): continue
                n_open += 1; bar = pf.market_by_pulse.get(cp, {}).get(pos.symbol); mrk = bar[0] if bar else 0
                upnl = (((mrk - pos.entry_price_e8) if pos.side == "LONG" else (pos.entry_price_e8 - mrk)) * pos.qty_e8) // SCALE if (mrk > 0 and pos.entry_price_e8 > 0) else 0
                if upnl >= 0: n_green += 1; continue
                age_s = max(0, cts - pos.open_ts_s) if pos.open_ts_s >= 0 else max(0, (cp - pos.open_pulse) * 60)
                if age_s < 1800: n_bab += 1; continue
                if age_s < 3600: n_r30 += 1
                else: n_r60 += 1
                m_notl += pos.notional_e8; med = pf.l5_medians.get(pos.symbol, g)
                l5 = (bar[1] if (bar and bar[1] > 0) else med[0]) if pos.side == "LONG" else (bar[2] if (bar and bar[2] > 0) else med[1])
                ratios.append((pos.notional_e8 / l5 if l5 > 0 else 0.0, pos.notional_e8))
        crossings[b] = {"first_cross_pulse": cp, "n_open": n_open, "n_green": n_green, "n_babies_lt30m": n_bab, "n_red_30_60m": n_r30, "n_red_ge60m": n_r60, "mature_red_notional_e8": m_notl, "max_notional_over_l5": max((r for r, _ in ratios), default=0.0), "wavg_notional_over_l5": (sum(r * w for r, w in ratios) / m_notl) if m_notl > 0 else 0.0}
    return {"pulses_count": len(series), "peak_mtm_pct": peak, "end_mtm_pct": end_pct, "pct_time_red": red_pct, "minutes_above_band": mins, "first_crossings": crossings}
def compute_block_a(corpora: dict[str, list[PortfolioData]], diag_m3: list[PortfolioData] | None = None) -> dict[str, Any]:
    """Compute Block A (K=0) MTM peak/coma and first-crossing metrics per corpus and tier."""
    slices = [("V5_62H_EXP05", corpora.get("V5_62H_EXP05", []), None, None), ("V5_62H_CTRL", corpora.get("V5_62H_CTRL", []), None, None), ("V421_134H_F3_PRE_V5", corpora.get("V421_134H_F3", []), None, PRE_V5_MAX_PULSE), ("V421_134H_F3_OVERLAP_V5", corpora.get("V421_134H_F3", []), PRE_V5_MAX_PULSE + 1, None), ("V421_134H_F3_TOTAL", corpora.get("V421_134H_F3", []), None, None), ("V41_EOF_42H", corpora.get("V41_EOF_42H", []), None, None), ("V421_134H_M3_DIAG", diag_m3 or [], None, None)]
    return {name: {"aggregate": _slice_metrics(plist, pmin, pmax), "by_tier": {t: _slice_metrics([p for p in plist if p.tier == t], pmin, pmax) for t in sorted({p.tier for p in plist}, key=lambda t: (TIERS_4.index(t) if t in TIERS_4 else 99, t))}, "by_portfolio": {f"{p.arm}|{p.tier}": _slice_metrics([p], pmin, pmax) for p in plist}} for name, plist, pmin, pmax in slices}
def build_synthetic_bundle() -> VaultBundle:
    """Build deterministic 4-corpus miniature fixture for --self-test and unit validation."""
    thin_list, clean_13 = sorted(THIN_5), ("BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "DOGEUSDT", "ADAUSDT", "AVAXUSDT", "LINKUSDT", "DOTUSDT", "LTCUSDT", "TRXUSDT", "STRKUSDT")
    meds = {**{s: (50 * SCALE, 50 * SCALE, 15 * SCALE) for s in thin_list}, "STRKUSDT": (120 * SCALE, 120 * SCALE, 10 * SCALE), **{s: (50_000 * SCALE, 50_000 * SCALE, 2 * SCALE) for s in clean_13}, "__GLOBAL__": (10_000 * SCALE, 10_000 * SCALE, 5 * SCALE)}
    def mk_pf(cid: str, arm: str, tier: str, tag: str, p0: int, n_p: int, ramp: bool) -> PortfolioData:
        w0, u, pulses, mkt, t80 = TIER_W0_E8[tier], TIER_W0_E8[tier] // 100, [], {}, (p0 + 80) * 60
        for k in range(n_p):
            p, ts_s, vl = p0 + k, (p0 + k) * 60, (w0 * 60) // 10_000 if k >= 60 else 0
            upnl = (-w0 * 40 // 10_000) if (10 <= k < 30) else ((w0 * min(300, (k - 76) * 10)) // 10_000 if (ramp and 76 <= k <= 108) else (-w0 * 80 // 10_000 if k > 110 else 0))
            pulses.append(PulseRec(p, ts_s, w0, vl, upnl, w0 + vl + upnl, 0))
            mkt[p] = {"EDENUSDT": (95 * SCALE, *meds["EDENUSDT"]), "STRKUSDT": (106 * SCALE, *meds["STRKUSDT"]), thin_list[0]: (97 * SCALE, *meds[thin_list[0]]), "BTCUSDT": (105 * SCALE, *meds["BTCUSDT"]), "ETHUSDT": (100 * SCALE, *meds["ETHUSDT"])}
        pos = [PositionRec(f"{arm}:{tier}:tp", "BTCUSDT", "LONG", (p0 + 5) * 60, (p0 + 20) * 60, p0 + 5, p0 + 20, 100 * SCALE, (2 * u) // 100, 2 * u, (4 * u) // 10, u // 2500, (3 * u) // 100, 0, "TakeProfit", 900_000, False), PositionRec(f"{arm}:{tier}:sub", "ETHUSDT", "SHORT", (p0 + 25) * 60, (p0 + 25) * 60, p0 + 25, p0 + 25, 100 * SCALE, u // 100, u, u // 5, u // 5000, -u // 1000, 0, "StopLoss", 450, True), PositionRec(f"{arm}:{tier}:r60", "EDENUSDT", "LONG", t80 - 4500, -1, p0 + 5, -1, 100 * SCALE, (5 * u) // 100, 5 * u, u, u // 1000, 0, -u // 4, "OPEN_EOF", 4500_000, False), PositionRec(f"{arm}:{tier}:r30", "STRKUSDT", "SHORT", t80 - 2100, -1, p0 + 45, -1, 100 * SCALE, (4 * u) // 100, 4 * u, (8 * u) // 10, (8 * u) // 10000, 0, -(24 * u) // 100, "OPEN_EOF", 2100_000, False), PositionRec(f"{arm}:{tier}:bab", thin_list[0], "LONG", t80 - 300, -1, p0 + 75, -1, 100 * SCALE, (3 * u) // 100, 3 * u, (6 * u) // 10, (6 * u) // 10000, 0, -(9 * u) // 100, "OPEN_EOF", 300_000, False), PositionRec(f"{arm}:{tier}:grn", "BTCUSDT", "LONG", t80 - 3000, -1, p0 + 30, -1, 100 * SCALE, (10 * u) // 100, 10 * u, 2 * u, u // 500, 0, u // 2, "OPEN_EOF", 3000_000, False)]
        return PortfolioData(cid, arm, tier, w0, w0 <= 200 * SCALE, pulses, pos, [p0 + 78, p0 + 91], tag, True, 150, 450, mkt, meds)
    corpora = {"V5_62H_EXP05": [mk_pf("V5_62H_EXP05", "EXP_05_DIR_DRIFT", t, L5_TAG_V5, 1, 140, True) for t in TIERS_4], "V5_62H_CTRL": [mk_pf("V5_62H_CTRL", "EXP_00_CTRL", t, L5_TAG_V5, 1, 140, False) for t in TIERS_4], "V421_134H_F3": [mk_pf("V421_134H_F3", a, t, L5_TAG_PROXY, PRE_V5_MAX_PULSE - 110, 220, True) for a in ("M1_FortressV3", "M4_FortressV3") for t in TIERS_4], "V41_EOF_42H": [mk_pf("V41_EOF_42H", a, t, L5_TAG_PROXY, 1, 140, True) for a in ("M1_CycleV1", "M4_CycleV1") for t in TIERS_4]}
    diag_m3 = [mk_pf("V421_134H_M3_DIAG", "M3_CycleV1", t, L5_TAG_PROXY, PRE_V5_MAX_PULSE - 110, 220, False) for t in TIERS_4]
    return VaultBundle({k: {"vault_label": k, "corrupt_jsonl_lines": 0, "trailing_eof_partial_lines": 0, "pulse_gaps": 0, "max_abs_drift_e8": 0, "all_ok": True} for k in ("V5_62H", "V421_134H", "V41_EOF_42H")}, corpora, diag_m3, compute_block_a(corpora, diag_m3))
if __name__ == "__main__" and "--self-test" in sys.argv:
    b = build_synthetic_bundle(); assert len(b.corpora) == 4 and len(b.diag_m3) == 4; print("SELF_TEST_OK", sorted(b.corpora), sorted(b.block_a))
