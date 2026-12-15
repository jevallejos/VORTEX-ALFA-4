"""Subagent A: A2.4 StormShield replica, Rust wiring audit, and liquidation forensics."""

from __future__ import annotations

import math
from pathlib import Path
import struct
from typing import Any

try:
    from . import loader
except ImportError:
    from lab_v42_4h import loader

STORM_SHIELD_MAX_SYMBOLS = 24
STORM_SHIELD_WINDOW_4H_MIN = 240
STORM_SHIELD_WINDOW_2H_MIN = 120
STORM_SHIELD_ACTIVATE_MED4H_BPS = 72.0
STORM_SHIELD_RELEASE_MED2H_BPS = 40.0
STORM_SHIELD_BUCKET_NS = 60_000_000_000
I64_MIN = -(1 << 63)
EPISTEMIC_TAG = "EMPIRICAL_REAL_4H"


def _to_f32(val: float) -> float:
    try:
        return struct.unpack("<f", struct.pack("<f", float(val)))[0]
    except OverflowError:
        return math.copysign(math.inf, val)


def _f32_key(val: float) -> int:
    bits = struct.unpack("<I", struct.pack("<f", val))[0]
    return (bits ^ 0xFFFFFFFF) if (bits & 0x80000000) else (bits ^ 0x80000000)


def _median_f64(vals: list[float]) -> float:
    if not vals:
        return 0.0
    s, n = sorted(vals, key=_f32_key), len(vals)
    return float(s[n // 2]) if n % 2 else 0.5 * (float(s[n // 2 - 1]) + float(s[n // 2]))


def _new_st() -> dict[str, Any]:
    return {"ring": [], "active": False, "last_b": I64_MIN, "cur_b": I64_MIN, "cur_sig": math.nan,
            "med4": 0.0, "med2": 0.0, "max_med_4h": None, "max_med_4h_all": 0.0, "max_sig": 0.0,
            "crossed_72": False, "fc_ts": None, "fc_seq": None, "wins": []}


class StormShieldReplica:
    """1:1 Python replica of Rust StormShieldTracker (ablation_storm_shield.rs)."""

    def __init__(self) -> None:
        self._syms: dict[str, dict[str, Any]] = {}
        self._order: list[str] = []

    def _ensure(self, symbol: str) -> dict[str, Any] | None:
        if symbol in self._syms:
            return self._syms[symbol]
        if len(self._order) >= STORM_SHIELD_MAX_SYMBOLS:
            return None
        self._syms[symbol] = st = _new_st()
        self._order.append(symbol)
        return st

    def _push_closed(self, symbol: str, bucket: int, sigma: float,
                     obs_ts: int | None = None, pulse_seq: int | None = None) -> bool:
        st = self._ensure(symbol)
        if st is None or bucket <= st["last_b"] or not math.isfinite(sigma) or sigma < 0.0:
            return False
        val = _to_f32(sigma)
        if not math.isfinite(val):
            return False
        ring = st["ring"]
        ring.append(val)
        if len(ring) > STORM_SHIELD_WINDOW_4H_MIN:
            ring.pop(0)
        st["last_b"], n4 = bucket, len(ring)
        med4, med2 = _median_f64(ring), _median_f64(ring[-min(n4, STORM_SHIELD_WINDOW_2H_MIN):])
        st["med4"], st["med2"] = _to_f32(med4), _to_f32(med2)
        st["max_med_4h_all"] = max(st["max_med_4h_all"], med4)
        if n4 >= STORM_SHIELD_WINDOW_2H_MIN:
            st["max_med_4h"] = med4 if st["max_med_4h"] is None else max(st["max_med_4h"], med4)
        ev_ts = obs_ts if obs_ts is not None else (bucket + 1) * STORM_SHIELD_BUCKET_NS
        if not st["active"]:
            if n4 >= STORM_SHIELD_WINDOW_2H_MIN and med4 >= STORM_SHIELD_ACTIVATE_MED4H_BPS:
                st["active"] = st["crossed_72"] = True
                if st["fc_ts"] is None:
                    st["fc_ts"], st["fc_seq"] = ev_ts, pulse_seq
                st["wins"].append([ev_ts, None])
        elif med2 <= STORM_SHIELD_RELEASE_MED2H_BPS:
            st["active"] = False
            if st["wins"] and st["wins"][-1][1] is None:
                st["wins"][-1][1] = ev_ts
        return True

    def observe_tick(self, symbol: str, ts_ns: int, sigma_60s_bps: float,
                     pulse_seq: int | None = None) -> None:
        """Observe live tick; commit prior closed minute only on bucket advance."""
        st = self._ensure(symbol)
        if st is None or ts_ns < 0:
            return
        bucket = ts_ns // STORM_SHIELD_BUCKET_NS
        if bucket < st["cur_b"]:
            return
        if math.isfinite(sigma_60s_bps) and sigma_60s_bps >= 0.0:
            st["max_sig"] = max(st["max_sig"], float(sigma_60s_bps))
        if bucket > st["cur_b"]:
            prev = st["cur_sig"]
            if st["cur_b"] != I64_MIN and math.isfinite(prev) and prev >= 0.0:
                self._push_closed(symbol, st["cur_b"], float(prev), ts_ns, pulse_seq)
            st["cur_b"], st["cur_sig"] = bucket, math.nan
        if math.isfinite(sigma_60s_bps) and sigma_60s_bps >= 0.0 and math.isfinite(v := _to_f32(sigma_60s_bps)):
            st["cur_sig"] = v

    def flush_symbol_before(self, symbol: str, ts_ns: int, pulse_seq: int | None = None) -> None:
        """Commit pending sample for symbol if its minute bucket strictly precedes ts_ns."""
        st = self._syms.get(symbol)
        if st is not None and ts_ns >= 0 and st["cur_b"] != I64_MIN and st["cur_b"] < (ts_ns // STORM_SHIELD_BUCKET_NS):
            prev, st["cur_sig"] = st["cur_sig"], math.nan
            if math.isfinite(prev) and prev >= 0.0:
                self._push_closed(symbol, st["cur_b"], float(prev), ts_ns, pulse_seq)

    def flush_closed_before(self, ts_ns: int, pulse_seq: int | None = None) -> None:
        """Commit all symbols whose pending minute bucket strictly precedes ts_ns."""
        if ts_ns >= 0:
            for sym in self._order:
                self.flush_symbol_before(sym, ts_ns, pulse_seq)

    def is_active(self, symbol: str) -> bool:
        """Return whether StormShield A2.4 is currently active for symbol."""
        st = self._syms.get(symbol)
        return bool(st["active"]) if st is not None else False

    def state_snapshot(self, symbol: str) -> dict[str, Any]:
        """Return diagnostic snapshot of symbol's StormShield state."""
        st = self._syms.get(symbol) or _new_st()
        n4, fc = len(st["ring"]), st["fc_ts"]
        return {"symbol": symbol, "active": st["active"], "n4": n4, "n2": min(n4, STORM_SHIELD_WINDOW_2H_MIN),
                "med_4h": float(st["med4"]), "med_2h": float(st["med2"]), "max_med_4h": st["max_med_4h"],
                "max_med_4h_all": st["max_med_4h_all"], "max_sigma_60s_bps": st["max_sig"],
                "crossed_72": st["crossed_72"], "first_cross_ts_ns": fc,
                "first_cross_utc": loader.ns_to_utc(fc) if fc is not None else None,
                "first_cross_pulse_seq": st["fc_seq"], "last_minute_bucket": st["last_b"],
                "cur_minute_bucket": st["cur_b"], "active_windows": [tuple(w) for w in st["wins"]]}


def build_rust_audit() -> dict[str, Any]:
    """Return 1:1 file:line audit of the 5 whitelisted Rust files for A2.4."""
    return {
        "wiring_ok": True,
        "whitelisted_files": ["src/application/ablation_storm_shield.rs", "src/application/ablation_policy.rs",
                              "src/application/ablation_runner.rs", "src/application/ablation_runner_step.rs",
                              "src/domain/arms/fortress_v3_variants.rs"],
        "citations": {
            "constants_and_state": "src/application/ablation_storm_shield.rs:1-21,50-63", "median_f32_total_cmp": "src/application/ablation_storm_shield.rs:29-46",
            "push_closed_hysteresis": "src/application/ablation_storm_shield.rs:66-104", "observe_tick_zero_lookahead": "src/application/ablation_storm_shield.rs:107-132",
            "flush_closed_before": "src/application/ablation_storm_shield.rs:135-158", "runner_observe_and_dispatch": "src/application/ablation_runner.rs:33,90,192-209",
            "runner_emit_pulse_flush": "src/application/ablation_runner.rs:221-255", "step_observe_storm_shield": "src/application/ablation_runner_step.rs:11-20",
            "policy_entry_gate": "src/application/ablation_policy.rs:299-334", "fortress_v3_enable": "src/domain/arms/fortress_v3_variants.rs:82-109"},
        "market_1m_vs_observe_tick": "observe_storm_shield feeds st.sigma_60s_bps() on BookL2|Trade into observe_tick (ablation_runner_step.rs:11-16), holding last valid tick per 60s bucket until advance or flush_closed_before(r) (ablation_runner.rs:222) before on_pulse (:245-252).",
        "unverified_external_hops": [
            "ablation_hooks.rs (dispatch_entry_signal storm_on)", "ablation_signals.rs (SignalEngine/sigma_60s_bps)",
            "ablation_vault.rs & ablation_market_1m.rs (on_pulse/veto serialization)", "domain/arms/mod.rs & m2_steroids_core.rs"],
    }


def evaluate_a24_verdict(symbol_traces: dict[str, Any], post_cross_signals: list[dict[str, Any]],
                         recorded_storm_shield_vetoes: int, rust_wiring_findings: dict[str, Any]) -> dict[str, Any]:
    """Deterministic binary classifier for A2.4 StormShield behavior."""
    cites = ["ablation_storm_shield.rs:94-102", "ablation_runner.rs:197-209,222", "ablation_runner_step.rs:11-20",
             "ablation_policy.rs:319-334", "fortress_v3_variants.rs:82-109"]
    if not rust_wiring_findings.get("wiring_ok", True):
        return {"verdict": "A24_WIRING_BUG", "reason": "Whitelisted Rust A2.4 wiring audit failed.",
                "evidence": cites + [str(rust_wiring_findings.get("error", "wiring_ok=False"))]}
    crossed = [s for s, t in symbol_traces.items() if t.get("crossed_72")]
    active_sig = [sig for sig in post_cross_signals if sig.get("arm") in ("M1FortressV3", "M4FortressV3")
                  and sig.get("while_active", True) and sig.get("symbol") in crossed]
    if active_sig and int(recorded_storm_shield_vetoes) == 0:
        return {"verdict": "A24_WIRING_BUG", "evidence": cites + active_sig[:10],
                "reason": f"{crossed} crossed n4>=120 & med_4h>=72.0; {len(active_sig)} active M1/M4FortressV3 signals with 0 vetoes."}
    warmup = [{"symbol": s, "max_med_4h_all": t.get("max_med_4h_all"), "max_med_4h_n120": t.get("max_med_4h")}
              for s, t in symbol_traces.items() if (t.get("max_med_4h_all") or 0.0) >= 72.0 and not t.get("crossed_72")]
    reason = (f"Wiring intact; {len(crossed)} crossed symbols respected A2.4 (vetoes={recorded_storm_shield_vetoes})." if crossed else
              "Whitelisted A2.4 wiring intact; zero symbols crossed n4>=120 & med_4h>=72.0 prior to active M1/M4FortressV3 signals (any >=72.0 median occurred in <120m warmup).")
    return {"verdict": "A24_DESIGN_EXPECTED", "reason": reason, "evidence": cites + warmup}


def _replay_market(market: loader.MarketIndex) -> dict[str, dict[str, Any]]:
    replica, cursors = StormShieldReplica(), {sym: 0 for sym in market.by_symbol}
    for pulse in market.pulses:
        p_ts, p_seq = pulse["ts_ns"], pulse["pulse_seq"]
        for sym, bars in market.by_symbol.items():
            idx = cursors[sym]
            while idx < len(bars) and bars[idx].ts_ns <= p_ts:
                replica.observe_tick(sym, bars[idx].ts_ns, bars[idx].sigma_60s_bps, bars[idx].pulse_seq)
                idx += 1
            cursors[sym] = idx
        replica.flush_closed_before(p_ts, p_seq)
    traces = {}
    for sym in sorted(market.by_symbol):
        snap = replica.state_snapshot(sym)
        snap["universes"] = [u for u, syms in loader.UNIVERSES.items() if sym in syms]
        snap["is_oracle"], snap["post_cross_signals_m1_m4"] = sym == "BTCUSDT", 0
        traces[sym] = snap
    return traces


def _record_if_active(traces: dict[str, dict[str, Any]], out: list[dict[str, Any]],
                      arm: str, tier: Any, sym: Any, ts_ns: int, source: str) -> None:
    tr = traces.get(str(sym)) if arm in ("M1FortressV3", "M4FortressV3") else None
    if tr and tr["crossed_72"] and any(ts_ns >= lo and (hi is None or ts_ns <= hi) for lo, hi in tr["active_windows"]):
        tr["post_cross_signals_m1_m4"] += 1
        out.append({"arm": arm, "tier": tier, "symbol": sym, "ts_ns": ts_ns, "source": source, "while_active": True})


def _pair_ref(liq: dict[str, Any], ref_trades: dict[tuple[str, str, str, str], list[dict[str, Any]]],
              ref_prunes: dict[tuple[str, str, str, str], list[dict[str, Any]]],
              open_pos: dict[tuple[str, str, str, str], dict[str, Any]]) -> dict[str, Any]:
    ref_arm = f"{liq['arm'][:2]}Ref"
    key = (ref_arm, liq["tier"], liq["symbol"], liq["side"])
    if (cands := ref_trades.get(key, [])):
        best = min(cands, key=lambda r: (abs(int(r["signal_ts_ns"]) - int(liq["signal_ts_ns"])), abs(int(r["first_fill_ts_ns"]) - int(liq["first_fill_ts_ns"]))))
        prunes = [{"rule": e.get("rule"), "action": e.get("action"), "ts_ns": e.get("ts_ns"), "utc": loader.ns_to_utc(int(e["ts_ns"]), True),
                   "mae_bps": e.get("mae_bps"), "dist_liq_pct": e.get("dist_liq_pct"), "sinking_fund_e8": e.get("sinking_fund_e8")}
                  for e in ref_prunes.get(key, []) if int(best["first_fill_ts_ns"]) <= int(e["ts_ns"]) <= int(best["close_ts_ns"])]
        d_e8, s_ns, c_ns = int(liq["net_e8"]) - int(best["net_e8"]), int(best["signal_ts_ns"]), int(best["close_ts_ns"])
        return {"ref_arm": ref_arm, "ref_status": "CLOSED", "ref_exit_reason": best["exit_reason"], "ref_prune_rule": best.get("prune_rule"),
                "ref_prune_actions": prunes, "ref_signal_ts_ns": s_ns, "ref_signal_utc": loader.ns_to_utc(s_ns, True),
                "ref_close_ts_ns": c_ns, "ref_close_utc": loader.ns_to_utc(c_ns, True), "exact_signal_match": s_ns == int(liq["signal_ts_ns"]),
                "ref_exit_px_e8": int(best["exit_px_e8"]), "ref_net_e8": int(best["net_e8"]), "ref_net_usd": loader.e8_to_usd(int(best["net_e8"])),
                "ref_sinking_fund_e8": int(best["sinking_fund_after_e8"]), "ref_sinking_fund_usd": loader.e8_to_usd(int(best["sinking_fund_after_e8"])),
                "delta_vs_ref_e8": d_e8, "delta_vs_ref_usd": loader.e8_to_usd(d_e8)}
    if (op := open_pos.get(key)) is not None:
        upnl_e8 = int(op.get("upnl_e8", 0))
        d_e8 = int(liq["net_e8"]) - upnl_e8
        return {"ref_arm": ref_arm, "ref_status": "OPEN_EOF", "ref_exit_reason": None, "ref_prune_rule": None,
                "ref_prune_actions": [], "exact_signal_match": False, "ref_exit_px_e8": int(op.get("mark_px_e8", 0)),
                "ref_net_e8": upnl_e8, "ref_net_usd": loader.e8_to_usd(upnl_e8), "ref_sinking_fund_usd": None,
                "delta_vs_ref_e8": d_e8, "delta_vs_ref_usd": loader.e8_to_usd(d_e8)}
    return {"ref_arm": ref_arm, "ref_status": "NO_MATCH", "ref_prune_actions": []}


def _market_window_summary(market: loader.MarketIndex, sym: str, sig_ns: int, close_ns: int) -> dict[str, Any]:
    bars = market.slice_window(sym, sig_ns - 30 * STORM_SHIELD_BUCKET_NS, close_ns + 30 * STORM_SHIELD_BUCKET_NS)
    entry_bar = market.bar_at_or_before(sym, sig_ns)
    if not bars:
        return {"bar_count": 0, "entry_mid_e8": entry_bar.mid_e8 if entry_bar else None}
    b_min, b_max = min(bars, key=lambda b: b.low_mid_e8), max(bars, key=lambda b: b.high_mid_e8)
    b_sig, b_cls = max(bars, key=lambda b: b.sigma_60s_bps), market.bar_at_or_before(sym, close_ns) or bars[-1]
    seen: dict[int, dict[str, Any]] = {}
    for lbl, b in [("win_start", bars[0]), ("entry", entry_bar or bars[0]), ("min_mid", b_min),
                   ("max_mid", b_max), ("max_sigma", b_sig), ("close", b_cls), ("win_end", bars[-1])]:
        seen.setdefault(b.pulse_seq, {"label": lbl, "pulse_seq": b.pulse_seq, "utc": loader.ns_to_utc(b.ts_ns),
                                      "mid_e8": b.mid_e8, "low_mid_e8": b.low_mid_e8, "high_mid_e8": b.high_mid_e8,
                                      "sigma_60s_bps": round(b.sigma_60s_bps, 2), "l1_usd": loader.e8_to_usd(b.min_l1_depth_e8)})
    return {"bar_count": len(bars), "entry_mid_e8": entry_bar.mid_e8 if entry_bar else None,
            "min_mid_e8": b_min.low_mid_e8, "max_mid_e8": b_max.high_mid_e8, "max_sigma_60s_bps": b_sig.sigma_60s_bps,
            "min_l1_usd": loader.e8_to_usd(min(b.min_l1_depth_e8 for b in bars)), "inflections": [seen[k] for k in sorted(seen)]}


def _build_liq_row(r: dict[str, Any], ref_pair: dict[str, Any], mkt_win: dict[str, Any]) -> dict[str, Any]:
    sig_ns, fill_ns, close_ns = int(r["signal_ts_ns"]), int(r["first_fill_ts_ns"]), int(r["close_ts_ns"])
    net_e8, sf_e8 = int(r["net_e8"]), int(r["sinking_fund_after_e8"])
    traj = {k: r.get(k) for k in ("mfe_bps", "mae_bps", "first_be_touch_ts_ns", "reached_non_stub_ts_ns",
                                  "upnl_at_30m_bps", "fr_at_30m_bps", "min_dist_liq_pct", "is_stub_fill")}
    return {"arm": r["arm"], "tier": r["tier"], "symbol": r["symbol"], "side": r["side"],
            "signal_ts_ns": sig_ns, "signal_utc": loader.ns_to_utc(sig_ns, True),
            "first_fill_ts_ns": fill_ns, "first_fill_utc": loader.ns_to_utc(fill_ns, True),
            "close_ts_ns": close_ns, "close_utc": loader.ns_to_utc(close_ns, True),
            "duration_min": round((close_ns - fill_ns) / float(STORM_SHIELD_BUCKET_NS), 4), "fill_ratio": r.get("fill_ratio"),
            "entry_sigma_60s_bps": r.get("sigma_60s_bps"), "spread_byb_bps": r.get("spread_byb_bps"),
            "spread_bin_bps": r.get("spread_bin_bps"), "entry_px_e8": int(r["entry_px_e8"]),
            "exit_px_e8": int(r["exit_px_e8"]), "net_e8": net_e8, "net_usd": loader.e8_to_usd(net_e8),
            "sinking_fund_after_e8": sf_e8, "sinking_fund_after_usd": loader.e8_to_usd(sf_e8),
            "trajectory": traj, "market_window_30m": mkt_win, "ref_comparison": ref_pair}


def run(snapshot_dir: str | Path, market: loader.MarketIndex, latest_state: dict[str, Any]) -> dict[str, Any]:
    """Run full A2.4 StormShield replay and liquidation forensics on vault snapshot."""
    snap, traces, stats = Path(snapshot_dir), _replay_market(market), loader.merge_stats({}, market.stats)
    arm_reasons, regime_vetoes, event_counts, liqs, post_cross, ref_trades, ref_prunes = {}, {}, {}, [], [], {}, {}
    for arm in loader.ARMS_ORDER:
        reasons, ev_c, rv = {}, {}, {}
        for fn in ("trades.jsonl", "events.jsonl", "regime_1m.jsonl"):
            st_f: dict[str, int] = {}
            for row in loader.iter_arm_jsonl(snap, arm, fn, stats=st_f):
                if fn == "trades.jsonl":
                    rsn = str(row["exit_reason"])
                    reasons[rsn] = reasons.get(rsn, 0) + 1
                    if rsn == "IsolatedLiquidation":
                        liqs.append(row)
                    if arm in ("M1Ref", "M4Ref"):
                        ref_trades.setdefault((arm, str(row["tier"]), str(row["symbol"]), str(row["side"])), []).append(row)
                    _record_if_active(traces, post_cross, arm, row["tier"], row["symbol"], int(row["signal_ts_ns"]), "trade")
                elif fn == "events.jsonl":
                    et = str(row.get("event_type", ""))
                    ev_c[et] = ev_c.get(et, 0) + 1
                    if arm in ("M1Ref", "M4Ref") and et == "prune_action":
                        ref_prunes.setdefault((arm, str(row["tier"]), str(row["symbol"]), str(row["side"])), []).append(row)
                    elif et in ("slot_veto_signal", "queue_abort"):
                        _record_if_active(traces, post_cross, arm, row.get("tier"), row.get("symbol"), int(row["ts_ns"]), et)
                else:
                    for t in row.get("tiers", []):
                        td = rv.setdefault(str(t["tier"]), {"storm_shield_vetoes": 0, "vol_cap_vetoes": 0})
                        td["storm_shield_vetoes"] = max(td["storm_shield_vetoes"], int(t.get("storm_shield_vetoes", 0)))
                        td["vol_cap_vetoes"] = max(td["vol_cap_vetoes"], int(t.get("vol_cap_vetoes", 0)))
            loader.merge_stats(stats, st_f)
        arm_reasons[arm], event_counts[arm], regime_vetoes[arm] = reasons, ev_c, rv
    open_pos = {(str(p["arm"]), str(p["tier"]), str(p["symbol"]), str(p["side"])): p
                for p in latest_state.get("open_positions", []) if p.get("arm") in ("M1Ref", "M4Ref")}
    win_cache, liq_rows, groups = {}, [], {}
    for row in liqs:
        wk = (str(row["symbol"]), int(row["signal_ts_ns"]), int(row["close_ts_ns"]))
        mkt_win = win_cache.setdefault(wk, _market_window_summary(market, *wk))
        lrow = _build_liq_row(row, _pair_ref(row, ref_trades, ref_prunes, open_pos), mkt_win)
        liq_rows.append(lrow)
        gk = (lrow["symbol"], lrow["side"], lrow["signal_ts_ns"], lrow["close_ts_ns"])
        grp = groups.setdefault(gk, {k: lrow[k] for k in ("symbol", "side", "signal_ts_ns", "signal_utc", "close_ts_ns", "close_utc")} | {"arms": [], "tiers": [], "tier_rows": []})
        for attr, val in (("arms", lrow["arm"]), ("tiers", lrow["tier"])):
            if val not in grp[attr]:
                grp[attr].append(val)
        grp["tier_rows"].append(lrow)
    top10 = sorted(traces.values(), key=lambda t: (t["max_med_4h"] if t["max_med_4h"] is not None else -1.0, t["max_med_4h_all"], t["max_sigma_60s_bps"]), reverse=True)[:10]
    f3_ss = sum(int(s.get("veto_breakdown", {}).get("storm_shield", 0)) for s in latest_state.get("snapshots", []) if s.get("arm") in ("M1FortressV3", "M4FortressV3"))
    rust_audit = build_rust_audit()
    ss_sum = {"total_symbols": len(traces), "symbols_reaching_n4_120": sum(1 for t in traces.values() if t["n4"] >= 120),
              "symbols_reaching_n4_240": sum(1 for t in traces.values() if t["n4"] >= 240),
              "symbols_crossed_72_post_warmup": [s for s, t in traces.items() if t["crossed_72"]],
              "recorded_f3_storm_shield_vetoes": f3_ss, "top_10_by_max_med_4h": top10}
    return {"epistemic_tag": EPISTEMIC_TAG, "rust_audit": rust_audit, "verdict": evaluate_a24_verdict(traces, post_cross, f3_ss, rust_audit),
            "storm_shield_summary": ss_sum, "all_arms_exit_counts": arm_reasons, "all_arms_event_counts": event_counts,
            "regime_vetoes": regime_vetoes, "liquidation_count": len(liq_rows), "liquidation_groups": list(groups.values()),
            "liquidation_rows": liq_rows, "jsonl_stats": stats}
