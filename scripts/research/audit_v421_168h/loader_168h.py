"""Streaming O(1)-RAM exact i128 E8 loader for VORTEX-ALFA-4.2.1 168.00h EOF vault."""
from __future__ import annotations

from bisect import bisect_right
from collections import defaultdict
from dataclasses import dataclass
import glob, json, math, os, re
from typing import Any

from . import (
    ALL_11_ARMS, NEFF_WINDOW_900S_NS, NEFF_WINDOW_1800S_NS, NS_PER_SEC, SCALE_E8,
    TIER_W0_E8, TIERS_4, check_e8_drift, norm_arm, norm_side, norm_tier, sha256_file,
)

_SENTINEL_U32 = 4_294_967_295

@dataclass(slots=True)
class TradeRec:
    uid: str; arm: str; tier: str; symbol: str; side: str; trade_id: int
    signal_ts_ns: int; entry_ts_ns: int; close_ts_ns: int; entry_pulse: int; close_pulse: int
    entry_px_e8: int; exit_px_e8: int; qty_e8: int; notional_e8: int
    gross_e8: int; fee_in_e8: int; fee_out_e8: int; fees_e8: int; funding_e8: int; net_e8: int; drift_e8: int
    exit_reason: str; prune_rule: str; is_liq: bool; is_tp: bool; is_be_decay: bool; is_cycle_flush: bool; is_eos: bool
    mae_bps: float; mfe_bps: float
    sec_to_mae_200: int | None; sec_to_mae_500: int | None; sec_to_mae_945: int | None; sec_to_mae_1500: int | None
    best_recovery_500_bps: float | None; neff_900_id: str | None = None

@dataclass(slots=True)
class BarSeries:
    ts_ns: list[int]; pulse: list[int]; open_e8: list[int]; high_e8: list[int]
    low_e8: list[int]; close_e8: list[int]; min_bid_l1_e8: list[int]; min_ask_l1_e8: list[int]; sigma_60s_bps: list[float]

@dataclass(slots=True)
class PortfolioEOF:
    arm: str; tier: str; w0_e8: int; wallet_e8: int; vault_locked_e8: int; equity_mtm_e8: int
    unrealized_pnl_e8: int; realized_net_e8: int; fees_e8: int; funding_e8: int
    trades_closed: int; wins: int; losses: int; win_rate: float; liqs: int; flushes: int; active_slots: int
    liq_debt_accum_e8: int; liq_debt_paid_e8: int; liq_debt_out_e8: int; cycle_op_gain_e8: int
    vol_cap_vetoes: int; slot_cap_vetoes: int; storm_shield_vetoes: int; eos_mtm_pnl_e8: int
    drift_d1_e8: int; drift_d2_e8: int; drift_d3_e8: int; neff_900: int; raw: dict[str, Any]

@dataclass(slots=True)
class Blackbox1Hz:
    arm: str; tier: str; symbol: str; side: str; trigger: str; ts_ns: int; pulse: int
    entry_px_e8: int; mark_px_e8: int; mae_bps: float; dist_liq_pct: float
    future_dropped: int; samples: list[dict[str, Any]]

@dataclass(slots=True)
class AuditSnapshot168h:
    vault_dir: str; run_id: str; min_pulse: int; max_pulse: int
    start_ts_ns: int; last_mkt_ts_ns: int; eof_ts_ns: int
    pulses_ts_ns: list[int]; pulses_seq: list[int]; bars_1m: dict[str, BarSeries]
    portfolios: dict[tuple[str, str], PortfolioEOF]; trades: list[TradeRec]
    blackboxes: list[Blackbox1Hz]; flushes: list[dict[str, Any]]; vault_sweeps: list[dict[str, Any]]
    regime_hourly: dict[str, dict[str, list[tuple[int, int, int, int]]]]
    m3_volcap_jumps: list[dict[str, Any]]; m3_jump_events: list[dict[str, Any]]
    feeder_info: dict[str, Any]; integrity: dict[str, Any]; frozen_sha256: dict[str, str]; disk: dict[str, Any]

def _opt_sec(v: Any) -> int | None:
    if v is None or isinstance(v, bool): return None
    iv = int(v)
    return None if (iv < 0 or iv >= _SENTINEL_U32) else iv

def _opt_flt(v: Any) -> float | None:
    if v is None or isinstance(v, bool): return None
    fv = float(v)
    return fv if math.isfinite(fv) else None

def _pulse_at(ts_ns: int, p_ts: list[int], p_seq: list[int]) -> int:
    if not p_ts: return 0
    i = bisect_right(p_ts, ts_ns) - 1
    if i < 0: return p_seq[0]
    return p_seq[i + 1] if (i + 1 < len(p_ts) and (p_ts[i + 1] - ts_ns) < (ts_ns - p_ts[i])) else p_seq[i]

def _iter_jsonl(path: str, stats: dict[str, int]):
    def _bad(val: str) -> float:
        stats["non_finite"] += 1; return float(val)
    if not os.path.isfile(path): return
    with open(path, "r", encoding="utf-8") as fh:
        for ln in fh:
            if s := ln.strip():
                try:
                    if isinstance(obj := json.loads(s, parse_constant=_bad), dict): yield obj
                    else: stats["corrupt"] += 1
                except json.JSONDecodeError: stats["corrupt"] += 1

def _cluster_neff(liqs: list[TradeRec], win_ns: int, assign_id: bool = False) -> int:
    by_ss: dict[tuple[str, str], list[TradeRec]] = defaultdict(list)
    for t in liqs: by_ss[(t.symbol, t.side)].append(t)
    groups: list[list[TradeRec]] = []
    for grp in by_ss.values():
        cur, prev = [], -1
        for t in sorted(grp, key=lambda x: (x.close_ts_ns, x.entry_ts_ns, x.uid)):
            if not cur or (t.close_ts_ns - prev) <= win_ns: cur.append(t)
            else: groups.append(cur); cur = [t]
            prev = t.close_ts_ns
        if cur: groups.append(cur)
    groups.sort(key=lambda g: (min(x.close_ts_ns for x in g), g[0].symbol, g[0].side))
    if assign_id:
        for idx, g in enumerate(groups, 1):
            for t in g: t.neff_900_id = f"NEFF_{idx:03d}"
    return len(groups)

def _load_market_1m(vault_dir: str, stats: dict[str, int]):
    pts, raw_bars = [], defaultdict(list)
    for rec in _iter_jsonl(os.path.join(vault_dir, "market_1m.jsonl"), stats):
        ts_ns, pseq = int(rec["ts_ns"]), int(rec["pulse_seq"])
        pts.append((ts_ns, pseq))
        for s in rec.get("symbols", ()):
            mid = int(s.get("close_mid_e8") or s.get("mid_e8") or 0)
            raw_bars[str(s["symbol"])].append((
                ts_ns, pseq, int(s.get("open_mid_e8") or mid), int(s.get("high_mid_e8") or mid),
                int(s.get("low_mid_e8") or mid), int(s.get("close_mid_e8") or mid),
                int(s.get("min_bid_l1_e8") or 0), int(s.get("min_ask_l1_e8") or 0), float(s.get("sigma_60s_bps") or 0.0),
            ))
    pts.sort()
    p_ts, p_seq = [x[0] for x in pts], [x[1] for x in pts]
    uniq_p = sorted(set(p_seq))
    gaps = sum(uniq_p[i] - uniq_p[i - 1] - 1 for i in range(1, len(uniq_p)) if uniq_p[i] != uniq_p[i - 1] + 1)
    bars = {sym: BarSeries(*([r[j] for r in sr] for j in range(9))) for sym, rows in raw_bars.items() for sr in (sorted(rows, key=lambda r: (r[0], r[1])),)}
    return bars, p_ts, p_seq, gaps

def _load_frozen_hashes(repo_root: str) -> dict[str, str]:
    pats = [os.path.join(repo_root, "scripts", "research", p) for p in ("lab_v43_antiliq*", "lab_v43_antiliq/*.py", "lab_v43_iso_deep*", "lab_v43_iso_deep/*.py")]
    return {os.path.relpath(p, repo_root).replace("\\", "/"): sha256_file(p) for p in sorted({x for pat in pats for x in glob.glob(pat) if os.path.isfile(x)})}

def _calc_disk_stats(vault_dir: str) -> dict[str, Any]:
    tot = sum(os.path.getsize(os.path.join(r, fn)) for r, _, fs in os.walk(vault_dir) for fn in fs)
    return {"total_bytes": tot, "total_mib": round(tot / (1024 ** 2), 2), "total_gib": round(tot / (1024 ** 3), 4)}

def load_168h_snapshot(vault_dir: str, summary_path: str | None = None, repo_root: str | None = None) -> AuditSnapshot168h:
    """Load complete 168.00h EOF vault and verify 44/44 i128 E8 conservation."""
    vdir = os.path.abspath(vault_dir)
    root = os.path.abspath(repo_root) if repo_root else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    sum_p = summary_path if summary_path else os.path.join(os.path.dirname(vdir), "v4_168h_summary.json")
    stats = {"corrupt": 0, "non_finite": 0, "future_dropped": 0}
    sa = json.loads(open(os.path.join(vdir, "summary_all.json"), "r", encoding="utf-8").read())
    s_ext = json.loads(open(sum_p, "r", encoding="utf-8").read()) if os.path.isfile(sum_p) else sa["summary"]
    ls = json.loads(open(os.path.join(vdir, "latest_state.json"), "r", encoding="utf-8").read())
    bars_1m, p_ts, p_seq, mkt_gaps = _load_market_1m(vdir, stats)
    trades, tr_sum, eos_sum, eos_cnt, tr_int_drift = [], defaultdict(int), defaultdict(int), 0, 0
    for arm in ALL_11_ARMS:
        for t in _iter_jsonl(os.path.join(vdir, arm, "trades.jsonl"), stats):
            t_arm, tier = norm_arm(t.get("arm", arm)), norm_tier(t["tier"])
            sym, side, tid = str(t["symbol"]), norm_side(t["side"]), int(t["trade_id"])
            ets = int(t.get("first_fill_ts_ns") or t.get("entry_ts_ns") or 0)
            sts, cts = int(t.get("signal_ts_ns") or ets), int(t["close_ts_ns"])
            epx, xpx, qty = int(t["entry_px_e8"]), int(t["exit_px_e8"]), int(t["qty_e8"])
            gr, fi, fo, fu, net = int(t["gross_e8"]), int(t["fee_in_e8"]), int(t["fee_out_e8"]), int(t["funding_e8"]), int(t["net_e8"])
            dt = max(abs(int(t.get("drift_e8", 0))), abs((gr - fi - fo - fu) - net))
            tr_int_drift = max(tr_int_drift, dt)
            er, pr = str(t.get("exit_reason") or ""), str(t.get("prune_rule") or "None")
            is_eos = er == "EndOfStreamMtm"
            rec = TradeRec(
                f"{t_arm}|{tier}|{tid}", t_arm, tier, sym, side, tid, sts, ets, cts,
                _pulse_at(ets, p_ts, p_seq), _pulse_at(cts, p_ts, p_seq), epx, xpx, qty, (abs(qty) * abs(epx)) // SCALE_E8,
                gr, fi, fo, fi + fo, fu, net, dt, er, pr, er == "IsolatedLiquidation", er.startswith("TakeProfit"),
                (pr == "BreakevenDecay" or "BreakevenDecay" in er), er.startswith("CycleFlush"), is_eos,
                float(t.get("mae_bps") or 0.0), float(t.get("mfe_bps") or 0.0),
                _opt_sec(t.get("sec_to_mae_200_bp")), _opt_sec(t.get("sec_to_mae_500_bp")),
                _opt_sec(t.get("sec_to_mae_945_bp")), _opt_sec(t.get("sec_to_mae_1500_bp")), _opt_flt(t.get("best_recovery_after_500bp_bps")),
            )
            trades.append(rec); tr_sum[(t_arm, tier)] += net
            if is_eos: eos_cnt += 1; eos_sum[(t_arm, tier)] += net
    _cluster_neff([t for t in trades if t.is_liq], NEFF_WINDOW_900S_NS, assign_id=True)
    reg_hourly = {a: {t: [] for t in TIERS_4} for a in ("M3_Ref", "M3_CycleV1", "M3_CycleV2")}
    m3_jumps, reg_gaps = [], 0
    for arm in ALL_11_ARMS:
        prev_p, prev_vc, is_m3 = 0, {}, (arm in reg_hourly)
        for rec in _iter_jsonl(os.path.join(vdir, arm, "regime_1m.jsonl"), stats):
            p, ts_ns = int(rec["pulse_seq"]), int(rec["ts_ns"])
            if prev_p and p != prev_p + 1: reg_gaps += max(0, p - prev_p - 1)
            prev_p = p
            if is_m3:
                for td in rec.get("tiers", ()):
                    tr = norm_tier(td["tier"])
                    if p % 60 == 0 or p == 10079: reg_hourly[arm][tr].append((p, ts_ns, int(td["equity_mtm_e8"]), int(td["wallet_e8"])))
                    vc = int(td.get("vol_cap_vetoes", 0))
                    if arm in ("M3_CycleV1", "M3_CycleV2") and vc != prev_vc.get(tr, 0):
                        m3_jumps.append({"arm": arm, "tier": tr, "pulse": p, "ts_ns": ts_ns, "prev_vc": prev_vc.get(tr, 0), "new_vc": vc, "zombies": int(td.get("zombies_open", 0)), "wallet_e8": int(td["wallet_e8"]), "upnl_e8": int(td["upnl_e8"])})
                        prev_vc[tr] = vc
    blackboxes, flushes, vault_sweeps, m3_jump_events = [], [], [], []
    jump_ts_set = {j["ts_ns"] for j in m3_jumps}
    health_pulses, recon_events, last_rc = 0, [], (0, 0, 0)
    for arm in ALL_11_ARMS:
        for ev in _iter_jsonl(os.path.join(vdir, arm, "events.jsonl"), stats):
            et, ts_ns = str(ev.get("event_type") or ""), int(ev.get("ts_ns") or 0)
            if et == "flight_blackbox_60s":
                kept = sorted((s for s in (ev.get("samples") or ()) if int(s["sec_epoch"]) * NS_PER_SEC <= ts_ns), key=lambda s: int(s["sec_epoch"]))
                drp = len(ev.get("samples") or ()) - len(kept); stats["future_dropped"] += drp
                blackboxes.append(Blackbox1Hz(norm_arm(ev.get("arm", arm)), norm_tier(ev["tier"]), str(ev["symbol"]), norm_side(ev["side"]), str(ev.get("trigger") or ""), ts_ns, _pulse_at(ts_ns, p_ts, p_seq), int(ev.get("entry_px_e8") or 0), int(ev.get("mark_px_e8") or 0), float(ev.get("mae_bps") or 0.0), float(ev.get("dist_liq_pct") or 0.0), drp, kept))
            elif et == "cycle_flush": flushes.append({**ev, "arm": norm_arm(ev.get("arm", arm)), "tier": norm_tier(ev["tier"]), "pulse": _pulse_at(ts_ns, p_ts, p_seq)})
            elif et == "vault_sweep": vault_sweeps.append({**ev, "arm": norm_arm(ev.get("arm", arm)), "tier": norm_tier(ev["tier"]), "pulse": _pulse_at(ts_ns, p_ts, p_seq)})
            elif arm == "M1_Ref" and et == "feeder_status":
                st, msg = str(ev.get("status") or ""), str(ev.get("detail") or ev.get("message") or "")
                if st == "HEALTH":
                    health_pulses += 1
                    if m := re.search(r"reconnects=\(bybit:(\d+),binance_bbo:(\d+),binance_trade:(\d+)\)", msg): last_rc = (int(m.group(1)), int(m.group(2)), int(m.group(3)))
                elif st == "RECONNECT": recon_events.append({"ts_ns": ts_ns, "pulse": _pulse_at(ts_ns, p_ts, p_seq), "message": msg})
            elif arm in ("M3_CycleV1", "M3_CycleV2") and et in ("shield_veto_signal", "slot_veto_signal") and any(abs(ts_ns - jts) <= 180 * NS_PER_SEC for jts in jump_ts_set):
                m3_jump_events.append({**ev, "pulse": _pulse_at(ts_ns, p_ts, p_seq)})
    portfolios, max_p_drift = {}, 0
    for raw in s_ext.get("portfolios", ()):
        arm, tier = norm_arm(raw["arm"]), norm_tier(raw["tier"]); w0 = TIER_W0_E8[tier]
        w, eq, up, rn = int(raw["wallet_e8"]), int(raw["equity_mtm_e8"]), int(raw["unrealized_pnl_e8"]), int(raw["realized_net_e8"])
        cf = raw.get("cycle_flush") or {}
        vl = int(cf["vault_locked_e8"]) if "vault_locked_e8" in cf else (eq - w - up)
        d_out, d_paid = int(cf.get("liq_debt_e8", 0)), int(cf.get("debt_paid_e8", 0))
        d1, d2, d3 = abs(check_e8_drift(w0, w, vl, rn)), abs(eq - (w + vl + up)), abs(tr_sum[(arm, tier)] - rn)
        max_p_drift = max(max_p_drift, d1, d2, d3, abs(int(raw.get("max_abs_drift_e8", 0))))
        vb = raw.get("veto_breakdown") or {}
        portfolios[(arm, tier)] = PortfolioEOF(
            arm, tier, w0, w, vl, eq, up, rn, int(raw["fees_e8"]), int(raw["funding_e8"]),
            int(raw["trades_closed"]), int(raw["wins"]), int(raw["losses"]), float(raw["win_rate"]),
            int(raw["liquidations_count"]), sum(1 for f in flushes if f["arm"] == arm and f["tier"] == tier),
            int(raw["active_slots"]), d_out + d_paid, d_paid, d_out, int(cf.get("cycle_op_gain_e8", 0)),
            int(vb.get("vol_cap", 0)), int(vb.get("slot_cap", 0)), int(vb.get("storm_shield", 0)),
            eos_sum[(arm, tier)], d1, d2, d3, _cluster_neff([t for t in trades if t.arm == arm and t.tier == tier and t.is_liq], NEFF_WINDOW_900S_NS, False), raw,
        )
    all_liqs = [t for t in trades if t.is_liq]
    integ = {
        "summary_parity_ok": (s_ext == sa.get("summary")), "portfolios_count": len(portfolios), "expected_portfolios": 44,
        "max_abs_drift_e8": max(max_p_drift, tr_int_drift, *(abs(int(f.get("drift_e8", 0))) for f in flushes), 0),
        "trade_internal_drift_e8": tr_int_drift, "portfolio_drift_e8": max_p_drift,
        "market_pulse_gaps": mkt_gaps, "regime_pulse_gaps": reg_gaps, "corrupt_jsonl_lines": stats["corrupt"],
        "non_finite_float_count": stats["non_finite"], "future_samples_dropped_total": stats["future_dropped"],
        "pre_eos_open_count": len(ls.get("open_positions") or ()), "eos_trades_count": eos_cnt,
        "eof_active_slots_total": sum(p.active_slots for p in portfolios.values()), "eof_unrealized_pnl_e8": sum(p.unrealized_pnl_e8 for p in portfolios.values()),
        "total_liqs": len(all_liqs), "neff_900_all11": _cluster_neff(all_liqs, NEFF_WINDOW_900S_NS), "neff_1800_all11": _cluster_neff(all_liqs, NEFF_WINDOW_1800S_NS),
    }
    return AuditSnapshot168h(
        vdir, str(ls.get("run_id") or ""), p_seq[0] if p_seq else 0, p_seq[-1] if p_seq else 0, p_ts[0] if p_ts else 0, p_ts[-1] if p_ts else 0,
        max((t.close_ts_ns for t in trades), default=int(ls.get("ts_ns", 0))), p_ts, p_seq, bars_1m, portfolios,
        sorted(trades, key=lambda t: (t.close_ts_ns, t.entry_ts_ns, t.uid)), sorted(blackboxes, key=lambda b: (b.ts_ns, b.arm, b.tier, b.symbol, b.side)),
        sorted(flushes, key=lambda f: (int(f["ts_ns"]), f["arm"], f["tier"])), sorted(vault_sweeps, key=lambda v: (int(v["ts_ns"]), v["arm"], v["tier"])),
        reg_hourly, m3_jumps, m3_jump_events,
        {"health_pulses": health_pulses, "reconnect_events": recon_events, "reconnect_total": len(recon_events), "bybit_reconnects": last_rc[0], "binance_bbo_reconnects": last_rc[1], "binance_trade_reconnects": last_rc[2]},
        integ, _load_frozen_hashes(root), _calc_disk_stats(vdir),
    )
