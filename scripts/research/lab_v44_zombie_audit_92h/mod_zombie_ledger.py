"""VORTEX-ALFA-4.4 — Forensic 92h Zombie Audit streaming vault ledger & SRE parser."""

from __future__ import annotations

import json, math
from pathlib import Path
from typing import Any, Iterator

from . import (
    ALL_ARMS, ARM_FAMILY, ARM_UNIVERSE, ARM_VAULT_DIR, CLEAN_NO_CYCLE_ARMS, DEDUP_BUCKET_S,
    E8, HOUR_S, LIQ_ADVERSE_BPS, NS_PER_SEC, REAL_TIERS, leg_fee_e8, notional_e8,
)

MIB_BYTES, HOUR_NS, DEDUP_BUCKET_NS = 1_048_576.0, HOUR_S * NS_PER_SEC, DEDUP_BUCKET_S * NS_PER_SEC
RUST_SENTINELS = frozenset({4294967295, -2147483648})
FORCED_EXIT_REASONS = frozenset({"CycleFlushV2", "CycleTargetFlush", "ManualCycleFlush", "PruneEmergency", "PruneAntiStub", "ManualPositionClose"})
CLEAN_ARM_SET = frozenset(CLEAN_NO_CYCLE_ARMS)
ARM_RANK = {a: i for i, a in enumerate((
    "M4FortressV3", "M5HeavyCycleV2", "M3CycleV2", "M4Ref", "M5HeavyRef", "M3Ref", "M4Manual", "M5Manual",
    "M3Manual", "M4TargetV4", "M4TargetV3", "M5HeavyTargetV3", "M3TargetV3", "M4Target01", "M5HeavyTarget01", "M3Target01",
))}
TIER_RANK = {"Tier1000": 0, "Tier200": 1, "Tier100": 2, "Tier2000": 3}
LS01_REQUIRED_FIELDS = ("trade_id", "open_fund_e8", "open_fee_e8", "fill_ratio_bps", "mae_bps")
OPT_TRADE_KEYS = ("age_at_max_mae_s", "best_upnl_after_200bp_bps", "best_upnl_after_max_mae_bps", "sec_to_mae_200_bp", "sec_to_mae_500_bp", "sec_to_mae_945_bp", "best_bbo_after_8h_bps")
MKT_INT = ("open_mid_e8", "high_mid_e8", "low_mid_e8", "close_mid_e8", "close_mark_e8", "close_oi_e8", "min_bid_l5_e8", "min_ask_l5_e8", "funding_rate_e8", "buy_vol_1m_e8", "sell_vol_1m_e8")
MKT_FLT = ("spread_bps", "spread_max_1m_bps", "sigma_60s_bps")

def _safe_int(val: Any, default: int = 0) -> int:
    if val is None or isinstance(val, bool): return default
    try: return int(val)
    except (TypeError, ValueError): return default

def _safe_float(val: Any, default: float = 0.0) -> float:
    if val is None or isinstance(val, bool): return default
    try: out = float(val)
    except (TypeError, ValueError): return default
    return out if math.isfinite(out) else default

def _clean_opt_num(val: Any, as_float: bool = False) -> int | float | None:
    """Filter BZ-01/BZ-02 Rust unset sentinels (u32::MAX / i32::MIN) and non-finite floats to None."""
    if val is None or isinstance(val, bool): return None
    try: num = float(val)
    except (TypeError, ValueError): return None
    if not math.isfinite(num) or num in (4294967295.0, -2147483648.0): return None
    if as_float: return num
    iv = int(round(num)) if isinstance(val, float) else int(val)
    return None if iv in RUST_SENTINELS else iv

def _stream_jsonl_safe(path: Path, counters: list[int]) -> Iterator[dict[str, Any]]:
    """Yield parsed JSON dicts line-by-line; populate counters=[truncated_tail, corrupt_mid]."""
    counters[0] = counters[1] = 0
    if not path.is_file(): return
    bad_idxs: list[int] = []; n_lines = 0
    with path.open("rb") as fh:
        for raw in fh:
            stripped = raw.strip()
            if not stripped: continue
            n_lines += 1
            try: obj = json.loads(stripped.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                bad_idxs.append(n_lines); continue
            if isinstance(obj, dict): yield obj
            else: bad_idxs.append(n_lines)
    trunc = 1 if (bad_idxs and bad_idxs[-1] == n_lines) else 0
    counters[0], counters[1] = trunc, len(bad_idxs) - trunc

def read_jsonl_safe(path: Path) -> tuple[list[dict[str, Any]], int, int]:
    """Stream UTF-8 JSONL safely, returning (rows, truncated_tail, corrupt_mid)."""
    counters = [0, 0]
    return list(_stream_jsonl_safe(path, counters)), counters[0], counters[1]

def parse_sre_memory_stat(path: Path) -> dict[str, Any]:
    """Parse read-only 92h SRE cgroup v2 memory.stat & host disk capture."""
    if not path.is_file(): return {"present": False}
    utc = vault_disk_size = disk_size = disk_used = disk_avail = ""
    market_1m_pulses, disk_use_pct = 0, 0.0
    st = {"anon": 0, "file": 0, "inactive_file": 0, "active_file": 0, "slab": 0}
    kv = {"memory.current": 0, "memory.high": 0, "memory.max": 0, "memory.swap.current": 0}
    for raw_line in path.read_text(encoding="utf-8").replace("\r\n", "\n").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("==="): continue
        if line.startswith("UTC:"): utc = line.split(":", 1)[1].strip()
        elif line.startswith("MARKET_1M_PULSES:"): market_1m_pulses = _safe_int(line.split(":", 1)[1].strip())
        elif "=" in line and line.split("=", 1)[0].strip() in kv:
            k, v = line.split("=", 1); kv[k.strip()] = _safe_int(v.strip())
        elif line.startswith("/dev/root"):
            p = line.split()
            if len(p) >= 5: disk_size, disk_used, disk_avail, disk_use_pct = p[1], p[2], p[3], round(_safe_float(p[4].rstrip("%")), 2)
        elif "vault_v4_168h" in line and not line.startswith("---"):
            p = line.split()
            if p: vault_disk_size = p[0]
        else:
            p = line.split()
            if len(p) == 2 and p[0] in st: st[p[0]] = _safe_int(p[1])
    _mib = lambda b: round(b / MIB_BYTES, 4)
    mc, mh, mm, sw = kv["memory.current"], kv["memory.high"], kv["memory.max"], kv["memory.swap.current"]
    mc_m, mh_m, mm_m = _mib(mc), _mib(mh), _mib(mm)
    an, fl, ia, ac, sl = st["anon"], st["file"], st["inactive_file"], st["active_file"], st["slab"]
    an_m, ia_m = _mib(an), _mib(ia)
    an_pct = round(100.0 * an / mc, 2) if mc > 0 else 0.0
    ia_pct = round(100.0 * ia / mc, 2) if mc > 0 else 0.0
    swap_zero = sw == 0
    return {
        "present": True, "utc": utc, "market_1m_pulses": market_1m_pulses,
        "memory_current_bytes": mc, "memory_current_mib": mc_m, "memory_high_bytes": mh, "memory_high_mib": mh_m,
        "memory_max_bytes": mm, "memory_max_mib": mm_m, "swap_current_bytes": sw, "swap_zero": swap_zero,
        "anon_bytes": an, "anon_mib": an_m, "anon_pct_of_current": an_pct, "file_bytes": fl, "file_mib": _mib(fl),
        "inactive_file_bytes": ia, "inactive_file_mib": ia_m, "inactive_file_pct_of_current": ia_pct,
        "active_file_bytes": ac, "active_file_mib": _mib(ac), "slab_bytes": sl, "slab_mib": _mib(sl),
        "anon_headroom_to_832mib_mib": round(mh_m - an_m, 2), "current_headroom_to_832mib_mib": round(mh_m - mc_m, 2),
        "vault_disk_size": vault_disk_size, "disk_size": disk_size, "disk_used": disk_used, "disk_avail": disk_avail,
        "disk_use_pct": disk_use_pct,
        "sre_verdict": "LOW_RISK_CLEAN_PAGE_CACHE_DOMINATED" if (swap_zero and ia_pct >= 70.0 and an_m < 200.0) else "CHECK_MEMORY",
    }

def _load_market_1m(path: Path) -> tuple[dict[str, Any], int, int]:
    """Stream market_1m.jsonl into compact per-symbol bar lists + parallel ts lists."""
    counts, by_sym = [0, 0], {}
    pulses = first_ts = last_ts = 0
    for rec in _stream_jsonl_safe(path, counts):
        pulses += 1; ts_ns, pseq = _safe_int(rec.get("ts_ns")), _safe_int(rec.get("pulse_seq"))
        if ts_ns > 0 and (first_ts == 0 or ts_ns < first_ts): first_ts = ts_ns
        if ts_ns > last_ts: last_ts = ts_ns
        for s in rec.get("symbols") or ():
            sym = str(s.get("symbol") or "")
            if not sym: continue
            bar: dict[str, Any] = {"ts_ns": ts_ns, "pulse_seq": pseq}
            for k in MKT_INT: bar[k] = _safe_int(s.get(k))
            for k in MKT_FLT: bar[k] = _safe_float(s.get(k))
            by_sym.setdefault(sym, []).append(bar)
    ts_by_sym: dict[str, list[int]] = {}
    for sym, bars in by_sym.items():
        bars.sort(key=lambda b: b["ts_ns"]); ts_by_sym[sym] = [b["ts_ns"] for b in bars]
    return {"by_symbol": by_sym, "ts_by_symbol": ts_by_sym, "pulses": pulses, "first_ts_ns": first_ts, "last_ts_ns": last_ts}, counts[0], counts[1]

def _summarize_blackbox(ev: dict[str, Any], arm_fallback: str) -> dict[str, Any]:
    """Compress 60s 1Hz blackbox samples into scalar peaks + OFI and discard raw samples."""
    peak_sigma = peak_spread = peak_rho = 0.0
    buy_tot = sell_tot = min_l1 = 0
    for s in ev.get("samples") or ():
        peak_sigma = max(peak_sigma, _safe_float(s.get("sigma_60s_bps")))
        peak_spread = max(peak_spread, _safe_float(s.get("spread_bps")))
        peak_rho = max(peak_rho, _safe_float(s.get("hawkes_rho")))
        buy_tot += _safe_int(s.get("buy_vol_1s_e8")); sell_tot += _safe_int(s.get("sell_vol_1s_e8"))
        for lv in (_safe_int(s.get("bid_l1_e8")), _safe_int(s.get("ask_l1_e8"))):
            if lv > 0 and (min_l1 == 0 or lv < min_l1): min_l1 = lv
    vol_tot = buy_tot + sell_tot
    return {
        "arm": str(ev.get("arm") or arm_fallback), "tier": str(ev.get("tier") or ""), "trade_id": _safe_int(ev.get("trade_id")),
        "symbol": str(ev.get("symbol") or ""), "side": str(ev.get("side") or ""), "ts_ns": _safe_int(ev.get("ts_ns")),
        "trigger": str(ev.get("trigger") or ""), "mae_bps": _safe_float(ev.get("mae_bps")),
        "dist_liq_pct": _safe_float(ev.get("dist_liq_pct")), "peak_sigma_60s_bps": round(peak_sigma, 4),
        "peak_spread_bps": round(peak_spread, 4), "peak_hawkes_rho": round(peak_rho, 4),
        "ofi_1m": round((buy_tot - sell_tot) / vol_tot, 4) if vol_tot > 0 else 0.0, "min_l1_e8": min_l1,
    }

def _classify_outcome(is_open: bool, exit_reason: str, prune_rule: str, net_e8: int) -> str:
    if is_open: return "RIGHT_CENSORED_OPEN"
    if exit_reason == "TakeProfitSv" and prune_rule == "BreakevenDecay" and net_e8 > 0: return "GREEN_BE"
    if exit_reason == "TakeProfitSv" and net_e8 > 0: return "GREEN_TP"
    if exit_reason == "IsolatedLiquidation": return "LIQ"
    return "FORCED_EXIT_CYCLE_OR_PRUNE" if exit_reason in FORCED_EXIT_REASONS else "OTHER_CLOSED"

def _dedup_ex_ante(positions: list[dict[str, Any]], allowed_arms: frozenset[str] | None) -> list[dict[str, Any]]:
    """Select one deterministic ex-ante outcome-blind rep per (symbol, side, entry_5m_bucket)."""
    best: dict[tuple[str, str, int], tuple[tuple[int, int, int], dict[str, Any]]] = {}
    for pos in positions:
        if allowed_arms is not None and pos["arm"] not in allowed_arms: continue
        dk, prio = pos["dedup_key"], (ARM_RANK.get(pos["arm"], 99), TIER_RANK.get(pos["tier"], 99), pos["trade_id"])
        prev = best.get(dk)
        if prev is None or prio < prev[0]: best[dk] = (prio, pos)
    out = [pair[1] for pair in best.values()]
    out.sort(key=lambda p: (p["entry_ts_ns"], p["symbol"], p["side"], p["arm"], p["tier"], p["trade_id"]))
    return out

def _build_position(rec: dict[str, Any], is_open: bool, eof_ts_ns: int, fund_by_k: dict[Any, Any], prune_by_k: dict[Any, Any], bb_by_k: dict[Any, Any], be_keys: set[Any]) -> dict[str, Any]:
    arm, tier, tid = str(rec.get("arm") or ""), str(rec.get("tier") or ""), _safe_int(rec.get("trade_id"))
    key, symbol, side = (arm, tier, tid), str(rec.get("symbol") or ""), str(rec.get("side") or "")
    qty_e8, entry_px_e8 = _safe_int(rec.get("qty_e8")), _safe_int(rec.get("entry_px_e8"))
    not_e8, had_be, f_ev = notional_e8(entry_px_e8, qty_e8), key in be_keys, fund_by_k.get(key, [])
    if not is_open:
        entry_ts_ns = _safe_int(rec.get("first_fill_ts_ns")) or _safe_int(rec.get("order_sent_ts_ns")) or _safe_int(rec.get("signal_ts_ns"))
        end_ts_ns, hold_s, exit_px_e8 = _safe_int(rec.get("close_ts_ns")), _safe_int(rec.get("hold_ns")) / 1e9, _safe_int(rec.get("exit_px_e8"))
        fill_ratio_bps, tp_target_bps = int(round(_safe_float(rec.get("fill_ratio"), 1.0) * 10000.0)), _safe_float(rec.get("tp_target_bps"), 0.0) or 10.0
        gross_e8, fee_in_e8, fee_out_e8 = _safe_int(rec.get("gross_e8")), _safe_int(rec.get("fee_in_e8")), _safe_int(rec.get("fee_out_e8"))
        funding_e8, upnl_e8, net_e8, drift_e8 = _safe_int(rec.get("funding_e8")), 0, _safe_int(rec.get("net_e8")), _safe_int(rec.get("drift_e8"))
        exit_reason, prune_rule, mfe_bps = str(rec.get("exit_reason") or ""), str(rec.get("prune_rule") or "None"), _safe_float(rec.get("mfe_bps"))
        opt_fields = {k: _clean_opt_num(rec.get(k)) for k in OPT_TRADE_KEYS}
        be_nm, vetoes, exit_opp_l5 = int(_clean_opt_num(rec.get("be_near_miss_cnt")) or 0), _safe_int(rec.get("vetoes_caused_while_open")), _safe_int(rec.get("exit_opp_l5_e8"))
    else:
        entry_ts_ns, end_ts_ns, hold_s = _safe_int(rec.get("entry_ts_ns")), eof_ts_ns, _safe_float(rec.get("hold_secs"))
        exit_px_e8, fill_ratio_bps, tp_target_bps = _safe_int(rec.get("mark_px_e8")), _safe_int(rec.get("fill_ratio_bps")) or 10000, 10.0
        upnl_e8, fee_in_e8, funding_e8 = _safe_int(rec.get("upnl_e8")), _safe_int(rec.get("open_fee_e8")), _safe_int(rec.get("open_fund_e8"))
        fee_out_e8 = leg_fee_e8(notional_e8(exit_px_e8, qty_e8), True)
        gross_e8, net_e8, drift_e8 = upnl_e8 + fee_out_e8, upnl_e8 - fee_in_e8 - funding_e8, 0
        exit_reason, prune_rule, mfe_bps = "OPEN_CENSORED_92H", ("BreakevenDecay" if had_be else "None"), 0.0
        opt_fields, be_nm, vetoes, exit_opp_l5 = {k: None for k in OPT_TRADE_KEYS}, 0, 0, 0
    mae_bps = _safe_float(rec.get("mae_bps"))
    mdl_raw = None if is_open else _clean_opt_num(rec.get("min_dist_liq_pct"), True)
    min_dist_liq_pct = float(mdl_raw) if mdl_raw is not None else max(0.0, (abs(LIQ_ADVERSE_BPS) - mae_bps) / 100.0)
    entry_5m_bucket, fund_paid_e8 = entry_ts_ns // DEDUP_BUCKET_NS, max(0, funding_e8)
    return {
        "key": key, "arm": arm, "tier": tier, "family": ARM_FAMILY.get(arm, ""), "universe": ARM_UNIVERSE.get(arm, ""),
        "trade_id": tid, "symbol": symbol, "side": side, "is_open": is_open, "entry_ts_ns": entry_ts_ns, "end_ts_ns": end_ts_ns,
        "hold_s": hold_s, "entry_5m_bucket": entry_5m_bucket, "dedup_key": (symbol, side, entry_5m_bucket),
        "qty_e8": qty_e8, "entry_px_e8": entry_px_e8, "exit_px_e8": exit_px_e8, "notional_e8": not_e8, "fill_ratio_bps": fill_ratio_bps,
        "tp_target_bps": tp_target_bps, "gross_e8": gross_e8, "fee_in_e8": fee_in_e8, "fee_out_e8": fee_out_e8, "funding_e8": funding_e8,
        "funding_paid_e8": fund_paid_e8, "funding_gross_paid_e8": sum(fc for _, fc in f_ev if fc > 0) if f_ev else fund_paid_e8,
        "funding_paid_bps": (funding_e8 * 10000.0 / not_e8) if not_e8 > 0 else 0.0, "upnl_e8": upnl_e8, "net_e8": net_e8, "drift_e8": drift_e8,
        "exit_reason": exit_reason, "prune_rule": prune_rule, "is_green": (not is_open) and (exit_reason == "TakeProfitSv") and (net_e8 > 0),
        "outcome_class": _classify_outcome(is_open, exit_reason, prune_rule, net_e8), "mae_bps": mae_bps, "mfe_bps": mfe_bps,
        "min_dist_liq_pct": min_dist_liq_pct, **opt_fields, "be_near_miss_cnt": be_nm, "had_be_prune_event": had_be,
        "vetoes_caused_while_open": vetoes, "funding_events": f_ev, "prune_events": prune_by_k.get(key, []),
        "blackbox_events": bb_by_k.get(key, []), "exit_opp_l5_e8": exit_opp_l5,
    }

def load_zombie_ledger(vault_dir: Path, sre_stat_path: Path | None = None) -> dict[str, Any]:
    """Load unified 92h closed U open (LS-01) forensic ledger from a V4.3.1 vault."""
    latest = json.loads((vault_dir / "latest_state.json").read_text(encoding="utf-8"))
    sre_92h = parse_sre_memory_stat(sre_stat_path if sre_stat_path is not None else (vault_dir.parent / "sre_92h_memory_stat.txt"))
    io_tot, trunc_by_file, mid_by_file = [0, 0], {}, {}
    def _track(rel: str, tr: int, md: int) -> None:
        io_tot[0] += tr; io_tot[1] += md
        if tr: trunc_by_file[rel] = tr
        if md: mid_by_file[rel] = md

    market_1m, m_tr, m_md = _load_market_1m(vault_dir / "market_1m.jsonl")
    _track("market_1m.jsonl", m_tr, m_md)
    snapshots_by_key = {(str(s.get("arm") or ""), str(s.get("tier") or "")): s for s in (latest.get("snapshots") or ())}
    max_abs_drift_e8 = max([abs(_safe_int(latest.get("global_max_abs_drift_e8")))] + [abs(_safe_int(s.get("max_abs_drift_e8"))) for s in snapshots_by_key.values()])
    raw_trades: list[dict[str, Any]] = []; l2_prune_events: list[dict[str, Any]] = []; blackboxes_all: list[dict[str, Any]] = []
    closed_keys: set[tuple[str, str, int]] = set(); be_keys: set[tuple[str, str, int]] = set(); snap_keys: set[tuple[str, str, int]] = set()
    win_net: dict[tuple[str, str], int] = {}; win_cnt: dict[tuple[str, str], int] = {}; vault_locked: dict[tuple[str, str], int] = {}
    fund_by_k: dict[tuple[str, str, int], list[tuple[int, int]]] = {}; prune_by_k: dict[tuple[str, str, int], list[dict[str, Any]]] = {}; bb_by_k: dict[tuple[str, str, int], list[dict[str, Any]]] = {}
    sv_tot: dict[tuple[str, str], int] = {}; sv_kind: dict[tuple[str, str], dict[str, int]] = {}; sv_hrs: dict[tuple[str, str], set[int]] = {}; sv_hrly: dict[tuple[str, str], dict[int, int]] = {}
    sv_summary, ev_counts = {"total": 0, "slot_cap": 0, "side_cap": 0}, {"funding_settlement": 0, "prune_action": 0, "flight_blackbox_60s": 0, "slot_veto_signal": 0}
    dup_trade_keys = snap_lines = snap_pos_rows = 0

    for arm in ALL_ARMS:
        adir_name = ARM_VAULT_DIR[arm]; adir = vault_dir / adir_name
        t_rows, t_tr, t_md = read_jsonl_safe(adir / "trades.jsonl"); _track(f"{adir_name}/trades.jsonl", t_tr, t_md)
        for tr in t_rows:
            t_arm, tier, tid = str(tr.get("arm") or arm), str(tr.get("tier") or ""), _safe_int(tr.get("trade_id"))
            tr["arm"] = t_arm; k, pt = (t_arm, tier, tid), (t_arm, tier)
            dup_trade_keys += int(k in closed_keys); closed_keys.add(k)
            max_abs_drift_e8 = max(max_abs_drift_e8, abs(_safe_int(tr.get("drift_e8"))))
            vault_locked[pt] = max(vault_locked.get(pt, 0), _safe_int(tr.get("vault_locked_e8")))
            net_e8 = _safe_int(tr.get("net_e8"))
            if net_e8 > 0: win_net[pt] = win_net.get(pt, 0) + net_e8; win_cnt[pt] = win_cnt.get(pt, 0) + 1
            raw_trades.append(tr)
        ev_c = [0, 0]
        for ev in _stream_jsonl_safe(adir / "events.jsonl", ev_c):
            et = str(ev.get("event_type") or "")
            if et == "funding_settlement":
                ev_counts[et] += 1; k = (str(ev.get("arm") or arm), str(ev.get("tier") or ""), _safe_int(ev.get("trade_id")))
                fund_by_k.setdefault(k, []).append((_safe_int(ev.get("ts_ns")), _safe_int(ev.get("funding_cost_e8"))))
            elif et == "prune_action":
                ev_counts[et] += 1; ea, etr, tid, rule = str(ev.get("arm") or arm), str(ev.get("tier") or ""), _safe_int(ev.get("trade_id")), str(ev.get("rule") or "")
                k = (ea, etr, tid)
                if rule == "BreakevenDecay": be_keys.add(k)
                cp = {"ts_ns": _safe_int(ev.get("ts_ns")), "rule": rule, "action": str(ev.get("action") or ""), "cost_e8": _safe_int(ev.get("cost_e8")),
                      "age_secs": _safe_float(ev.get("age_secs")), "mae_bps": _safe_float(ev.get("mae_bps")), "dist_liq_pct": _safe_float(ev.get("dist_liq_pct")), "fill_ratio": _safe_float(ev.get("fill_ratio"))}
                prune_by_k.setdefault(k, []).append(cp)
                if rule == "Emergency":
                    l2_prune_events.append({"arm": ea, "tier": etr, "trade_id": tid, "symbol": str(ev.get("symbol") or ""), "side": str(ev.get("side") or ""), **{f: cp[f] for f in ("ts_ns", "action", "cost_e8", "age_secs", "mae_bps", "dist_liq_pct")}})
            elif et == "flight_blackbox_60s":
                ev_counts[et] += 1; bb = _summarize_blackbox(ev, arm)
                bb_by_k.setdefault((bb["arm"], bb["tier"], bb["trade_id"]), []).append(bb); blackboxes_all.append(bb)
            elif et == "slot_veto_signal":
                ev_counts[et] += 1; pt, vk, hb = (str(ev.get("arm") or arm), str(ev.get("tier") or "")), str(ev.get("veto_kind") or "unknown"), _safe_int(ev.get("ts_ns")) // HOUR_NS
                sv_tot[pt] = sv_tot.get(pt, 0) + 1; bk = sv_kind.setdefault(pt, {"slot_cap": 0, "side_cap": 0}); bk[vk] = bk.get(vk, 0) + 1
                sv_hrs.setdefault(pt, set()).add(hb); hm = sv_hrly.setdefault(pt, {}); hm[hb] = hm.get(hb, 0) + 1
                sv_summary["total"] += 1; sv_summary[vk] = sv_summary.get(vk, 0) + 1
            elif et in ("vault_sweep", "cycle_flush"):
                pt = (str(ev.get("arm") or arm), str(ev.get("tier") or ""))
                vault_locked[pt] = max(vault_locked.get(pt, 0), _safe_int(ev.get("vault_locked_after_e8")))
        _track(f"{adir_name}/events.jsonl", ev_c[0], ev_c[1])
        os_c = [0, 0]
        for row in _stream_jsonl_safe(adir / "open_snap_15m.jsonl", os_c):
            snap_lines += 1; s_arm = str(row.get("arm") or arm)
            for p in row.get("positions") or (): snap_pos_rows += 1; snap_keys.add((s_arm, str(p.get("tier") or ""), _safe_int(p.get("trade_id"))))
        _track(f"{adir_name}/open_snap_15m.jsonl", os_c[0], os_c[1])

    for flist in fund_by_k.values(): flist.sort(key=lambda x: x[0])
    eof_ts_ns, raw_open = max(_safe_int(latest.get("ts_ns")), market_1m["last_ts_ns"]), list(latest.get("open_positions") or ())
    open_keys = {(str(op.get("arm") or ""), str(op.get("tier") or ""), _safe_int(op.get("trade_id"))) for op in raw_open}
    ls01_ok = sum(1 for op in raw_open if all(op.get(f) is not None for f in LS01_REQUIRED_FIELDS) and _safe_int(op.get("trade_id")) > 0)
    positions = [_build_position(tr, False, eof_ts_ns, fund_by_k, prune_by_k, bb_by_k, be_keys) for tr in raw_trades] + [_build_position(op, True, eof_ts_ns, fund_by_k, prune_by_k, bb_by_k, be_keys) for op in raw_open]
    dedup_all, dedup_clean = _dedup_ex_ante(positions, None), _dedup_ex_ante(positions, CLEAN_ARM_SET)
    portfolio_context = {
        (arm, tier): {
            "wallet_e8": _safe_int(s.get("wallet_e8")), "equity_mtm_e8": _safe_int(s.get("equity_mtm_e8")),
            "vault_locked_e8": vault_locked.get((arm, tier), _safe_int(s.get("vault_locked_e8"))),
            "manual_reserve_e8": _safe_int(s.get("manual_reserve_e8")), "active_slots": _safe_int(s.get("active_slots")),
            "trades_closed": _safe_int(s.get("trades_closed")), "wins": _safe_int(s.get("wins")),
            "avg_win_e8": (win_net[(arm, tier)] // win_cnt[(arm, tier)]) if win_cnt.get((arm, tier), 0) > 0 else int(round(_safe_float(s.get("avg_win_usd")) * E8)),
            "slot_veto_total": sv_tot.get((arm, tier), 0), "slot_veto_by_kind": dict(sv_kind.get((arm, tier), {"slot_cap": 0, "side_cap": 0})),
            "slot_veto_hours": set(sv_hrs.get((arm, tier), set())), "slot_veto_hourly": dict(sv_hrly.get((arm, tier), {})),
        }
        for arm in ALL_ARMS for tier in REAL_TIERS for s in (snapshots_by_key.get((arm, tier)) or {},)
    }
    uptime_secs = _safe_int(latest.get("uptime_secs"))
    meta = {
        "run_id": str(latest.get("run_id") or ""), "engine_version": str(latest.get("engine_version") or ""), "pulse_seq": _safe_int(latest.get("pulse_seq")),
        "ts_ns": _safe_int(latest.get("ts_ns")), "eof_ts_ns": eof_ts_ns, "uptime_secs": uptime_secs, "uptime_h": round(uptime_secs / 3600.0, 4),
        "events_processed": _safe_int(latest.get("events_processed")), "global_max_abs_drift_e8": max_abs_drift_e8,
        "total_open_positions": _safe_int(latest.get("total_open_positions")), "arms_count": len(ALL_ARMS), "portfolios_count": len(portfolio_context),
        "closed_count": len(raw_trades), "open_count": len(raw_open), "unified_count": len(positions), "dedup_all_count": len(dedup_all),
        "dedup_clean_count": len(dedup_clean), "duplicate_trade_keys": dup_trade_keys, "open_closed_key_overlap": len(closed_keys & open_keys),
        "ls01_open_complete_count": ls01_ok, "truncated_tail_lines": io_tot[0], "truncated_tail_by_file": trunc_by_file, "corrupt_mid_lines": io_tot[1],
        "corrupt_mid_by_file": mid_by_file, "first_ts_ns": market_1m["first_ts_ns"], "last_ts_ns": market_1m["last_ts_ns"],
        "slot_veto_summary": sv_summary, "event_counts": ev_counts, "cycle_totals": latest.get("cycle_totals") or {},
        "open_snap_15m_audit": {
            "snap_lines": snap_lines, "position_rows": snap_pos_rows, "unique_keys": len(snap_keys),
            "matched_closed": sum(1 for k in snap_keys if k in closed_keys), "matched_open": sum(1 for k in snap_keys if k in open_keys),
            "unmatched": len(snap_keys) - len(snap_keys & (closed_keys | open_keys)),
        },
    }
    return {
        "meta": meta, "sre_92h": sre_92h, "positions": positions, "dedup_all_positions": dedup_all, "dedup_clean_positions": dedup_clean,
        "market_1m": market_1m, "portfolio_context": portfolio_context, "blackboxes_all": blackboxes_all, "l2_prune_events": l2_prune_events, "snapshots_by_key": snapshots_by_key,
    }

__all__ = ["load_zombie_ledger", "parse_sre_memory_stat", "read_jsonl_safe"]
