"""Thread-safe V4 9-vault data store, anti-double-count metrics engine, and forensic queries."""
from __future__ import annotations

from collections import defaultdict, deque
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import subprocess
import threading
import time
from typing import Any

from . import (
    ARM_META, CAUSAL_DIFF_PAIRS, CLASSIFICATION, E8_F, M_CUM_V4, T_CRIT_V4,
    V4_ARMS, V4_DEFAULT_TIERS, V4_TIERS, format_tier_label, is_forbidden_all,
    norm_arm_any, norm_tier_or_empty, resolve_arm_strict, resolve_tier_strict,
    tier_w0_e8, universe_for_arm,
)
from .goal_metrics import compute_goal_64_to_95, micro64_point_from_tier

HEALTH_TTL_SECS, TARGET_HOURS, MIB = 10.0, 168.0, 1024.0 * 1024.0
_PRUNE_LVL = {"AntiStub": "Nivel 0 (AntiStub)", "BreakevenDecay": "Nivel 1 (BreakevenDecay)", "Emergency": "Nivel 2 (Emergency)"}
_V4_SVCS = ("vortex-alfa4-168h.service", "vortex-alfa4-web.service", "vortex-alfa4-tg.service")
_VETO_KEYS = ("oracle", "hawkes", "friction", "btc_guard", "slot_cap", "imbalance_penalty")
_MK_KEYS = ("markout_1s_bps", "markout_5s_bps", "markout_15s_bps", "markout_60s_bps")


def _i(v: Any, d: int = 0) -> int:
    try: return int(v) if v is not None else d
    except (TypeError, ValueError): return d


def _f(v: Any, d: float = 0.0) -> float:
    try:
        x = float(v) if v is not None else d
        return x if x == x and x not in (float("inf"), float("-inf")) else d
    except (TypeError, ValueError):
        return d


def _quantile(vals: list[float], q: float) -> float:
    if not vals: return 0.0
    s = sorted(vals); idx = max(0.0, min(1.0, q)) * (len(s) - 1); lo = int(idx)
    return s[lo] + (idx - lo) * (s[min(len(s) - 1, lo + 1)] - s[lo])


def _read_json_cached(cache: dict[str, tuple[tuple[int, int, int], dict[str, Any]]], key: str, path: Path | None) -> dict[str, Any] | None:
    if path is None or not path.is_file():
        cache.pop(key, None); return None
    try:
        st = path.stat(); sig = (st.st_mtime_ns, st.st_size, getattr(st, "st_ino", 0))
        if (hit := cache.get(key)) and hit[0] == sig: return hit[1]
        raw = path.read_text(encoding="utf-8", errors="replace").strip()
        if raw and isinstance(obj := json.loads(raw), dict):
            cache[key] = (sig, obj); return obj
    except (OSError, ValueError, TypeError):
        pass
    return hit[1] if (hit := cache.get(key)) else None


class _JsonlTail:
    def __init__(self) -> None:
        self.offset, self.partial, self.sig = 0, "", (0, 0, 0)

    def poll(self, path: Path | None) -> tuple[bool, list[dict[str, Any]]]:
        if path is None or not path.is_file():
            was = self.offset > 0 or bool(self.partial); self.offset, self.partial, self.sig = 0, "", (0, 0, 0)
            return was, []
        try:
            st = path.stat(); sig = (st.st_mtime_ns, st.st_size, getattr(st, "st_ino", 0))
            if sig == self.sig and st.st_size == self.offset: return False, []
            reset = st.st_size < self.offset or bool(sig[2] and self.sig[2] and sig[2] != self.sig[2])
            if reset: self.offset, self.partial = 0, ""
            out: list[dict[str, Any]] = []
            with path.open("rb") as fh:
                fh.seek(self.offset)
                while self.offset < st.st_size and (chunk := fh.read(2 * 1024 * 1024)):
                    self.offset += len(chunk)
                    lines = (self.partial + chunk.decode("utf-8", errors="replace")).splitlines(keepends=True)
                    self.partial = lines.pop() if lines and not lines[-1].endswith("\n") else ""
                    for ln in lines:
                        if s := ln.strip():
                            try:
                                if isinstance(obj := json.loads(s), dict): out.append(obj)
                            except ValueError: pass
            self.sig = sig
            return reset, out
        except OSError:
            return False, []


def _norm_trade(row: dict[str, Any], arm: str) -> dict[str, Any]:
    fees_e8 = _i(row["fees_e8"]) if row.get("fees_e8") is not None else _i(row.get("fee_in_e8")) + _i(row.get("fee_out_e8"))
    fee_in_usd = (_i(row.get("fee_in_e8")) / E8_F) if row.get("fee_in_e8") is not None else (fees_e8 / (2.0 * E8_F))
    fee_out_usd = (_i(row.get("fee_out_e8")) / E8_F) if row.get("fee_out_e8") is not None else (fees_e8 / (2.0 * E8_F))
    ts_ns = _i(row.get("close_ts_ns") or row.get("ts_ns"))
    d: dict[str, Any] = {
        "trade_id": _i(row.get("trade_id")), "arm": arm, "tier": norm_tier_or_empty(row.get("tier")),
        "symbol": str(row.get("symbol") or "").upper(), "side": str(row.get("side") or ""),
        "ts_ns": ts_ns, "close_ts_ns": ts_ns, "first_fill_ts_ns": _i(row.get("first_fill_ts_ns")),
        "hold_secs": _f(row["hold_secs"]) if row.get("hold_secs") is not None else _i(row.get("hold_ns")) / 1e9,
        "fees_usd": fees_e8 / E8_F, "fee_in_usd": fee_in_usd, "fee_out_usd": fee_out_usd, "net_e8": _i(row.get("net_e8")), "drift_e8": _i(row.get("drift_e8")),
        "exit_reason": str(row.get("exit_reason") or ""), "prune_rule": str(row.get("prune_rule") or "None"),
        "fill_ratio": _f(row.get("fill_ratio"), 1.0), "is_stub_fill": bool(row.get("is_stub_fill", False)),
    }
    for dst, src in (("qty", "qty_e8"), ("entry_px", "entry_px_e8"), ("exit_px", "exit_px_e8"), ("gross_usd", "gross_e8"), ("funding_usd", "funding_e8"), ("net_usd", "net_e8"), ("wallet_after_usd", "wallet_after_e8"), ("vault_locked_usd", "vault_locked_e8"), ("sinking_fund_after_usd", "sinking_fund_after_e8")):
        d[dst] = _i(row.get(src)) / E8_F
    for k in ("net_bps", "mfe_bps", "mae_bps", "min_dist_liq_pct", "score_3f", "u_bin_bps", "spread_bin_bps", "spread_byb_bps", "sigma_60s_bps"):
        d[k] = _f(row.get(k))
    return d


class _ArmVaultCache:
    def __init__(self, arm: str, vdir: str) -> None:
        self.arm, self.vdir = arm, vdir
        self.tr_tail, self.ev_tail, self.reg_tail = _JsonlTail(), _JsonlTail(), _JsonlTail()
        self.trades: deque[dict[str, Any]] = deque(maxlen=25_000)
        self.events: deque[dict[str, Any]] = deque(maxlen=10_000)
        self.markout_events: deque[dict[str, Any]] = deque(maxlen=3000)
        self.latest_trade_by_tier: dict[str, dict[str, Any]] = {}; self.markouts_by_tid: dict[int, dict[str, float | None]] = {}
        self.event_counts: dict[tuple[str, str], int] = defaultdict(int)
        self.sweep_counts: dict[str, int] = defaultdict(int); self.cycle_flush_counts: dict[str, int] = defaultdict(int)
        self.prune_counts: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0]); self.prune_by_pos: dict[tuple[str, str, str], dict[str, Any]] = {}
        self.latest_regime: dict[str, Any] | None = None; self.micro64_series: list[dict[str, Any]] = []
        self.trades_total = self.events_total = self.regime_pulses = self.first_ts_ns = 0

    def _note_ts(self, ts_ns: int) -> None:
        if ts_ns > 0 and (self.first_ts_ns == 0 or ts_ns < self.first_ts_ns): self.first_ts_ns = ts_ns

    def ingest_trade(self, row: dict[str, Any]) -> None:
        if (tr := _norm_trade(row, self.arm))["tier"]:
            self.trades.append(tr); self.latest_trade_by_tier[tr["tier"]] = row; self.trades_total += 1; self._note_ts(tr["ts_ns"])

    def ingest_event(self, row: dict[str, Any]) -> None:
        ev = {**row, "arm": self.arm, "tier": norm_tier_or_empty(row.get("tier")), "event_type": str(row.get("event_type") or ""), "ts_ns": _i(row.get("ts_ns"))}
        if ev.get("symbol"): ev["symbol"] = str(ev["symbol"]).upper()
        et, tier = ev["event_type"], ev["tier"]; self.events_total += 1; self._note_ts(ev["ts_ns"]); self.event_counts[(tier, et)] += 1
        if et == "markout_update":
            if (tid := _i(ev.get("trade_id"))) > 0:
                if tid not in self.markouts_by_tid and len(self.markouts_by_tid) >= 30_000: del self.markouts_by_tid[next(iter(self.markouts_by_tid))]
                self.markouts_by_tid[tid] = {k: (round(float(ev[k]), 3) if ev.get(k) is not None else None) for k in _MK_KEYS}
            self.markout_events.append(ev); return
        self.events.append(ev)
        if et == "vault_sweep" and tier: self.sweep_counts[tier] += 1
        elif et == "cycle_flush" and tier: self.cycle_flush_counts[tier] += 1
        elif et == "prune_action" and tier:
            if (idx := {"AntiStub": 0, "BreakevenDecay": 1, "Emergency": 2}.get(str(ev.get("rule") or ""))) is not None: self.prune_counts[tier][idx] += 1
            self.prune_by_pos[(tier, str(ev.get("symbol") or ""), str(ev.get("side") or ""))] = ev

    def ingest_regime(self, row: dict[str, Any]) -> None:
        self.latest_regime = row; self.regime_pulses += 1; ts_ns = _i(row.get("ts_ns")); self._note_ts(ts_ns)
        for tr in row.get("tiers") or ():
            if isinstance(tr, dict) and norm_tier_or_empty(tr.get("tier")) == "Micro64":
                self.micro64_series.append(micro64_point_from_tier(ts_ns, tr)); break

    def poll(self, vault_dir: Path) -> None:
        vp = vault_dir / self.vdir
        if (res := self.tr_tail.poll(vp / "trades.jsonl"))[0]: self.trades.clear(); self.latest_trade_by_tier.clear(); self.trades_total = 0
        for r in res[1]: self.ingest_trade(r)
        if (res := self.ev_tail.poll(vp / "events.jsonl"))[0]:
            for c in (self.events, self.markout_events, self.markouts_by_tid, self.event_counts, self.sweep_counts, self.cycle_flush_counts, self.prune_counts, self.prune_by_pos): c.clear()
            self.events_total = 0
        for r in res[1]: self.ingest_event(r)
        if (res := self.reg_tail.poll(vp / "regime_1m.jsonl"))[0]: self.latest_regime = None; self.micro64_series.clear(); self.regime_pulses = 0
        for r in res[1]: self.ingest_regime(r)


def _cmd_out(args: list[str]) -> str:
    try: return subprocess.check_output(args, text=True, timeout=1.5, stderr=subprocess.DEVNULL)
    except Exception: return ""


def _collect_server_health(base_dir: Path) -> dict[str, Any]:
    services, mem, df, dt, dp = {}, {}, 0.0, 0.0, 0.0
    for svc in _V4_SVCS:
        kv = dict(ln.split("=", 1) for ln in _cmd_out(["systemctl", "show", svc, "-p", "ActiveState", "-p", "SubState", "-p", "NRestarts", "-p", "MemoryCurrent", "-p", "MemoryPeak"]).splitlines() if "=" in ln)
        mc, mp = kv.get("MemoryCurrent", ""), kv.get("MemoryPeak", "")
        services[svc] = {"state": kv.get("ActiveState", "unknown"), "sub": kv.get("SubState", ""), "restarts": _i(kv.get("NRestarts")), "mem_mib": round(int(mc) / MIB, 1) if mc.isdigit() else 0.0, "peak_mib": round(int(mp) / MIB, 1) if mp.isdigit() else 0.0}
    try:
        for ln in Path("/proc/meminfo").read_text(encoding="utf-8", errors="ignore").splitlines():
            if ln.startswith(("MemTotal:", "MemAvailable:", "SwapTotal:", "SwapFree:")): mem[ln.split(":", 1)[0]] = _i(ln.split()[1])
    except OSError: pass
    try:
        du = shutil.disk_usage(str(base_dir if base_dir.exists() else Path.cwd()))
        df, dt, dp = round(du.free / (1024.0 ** 3), 2), round(du.total / (1024.0 ** 3), 2), round(100.0 * du.used / max(1, du.total), 1)
    except OSError: pass
    warns = [ln for ln in _cmd_out(["journalctl", "-u", _V4_SVCS[0], "-n", "120", "--no-pager"]).splitlines() if any(t in ln.lower() for t in ("error", "warn", "traceback", "exception", "fail"))][-8:]
    return {"services": services, "host_ram_avail_mb": round(mem.get("MemAvailable", 0) / 1024.0, 0), "host_ram_total_mb": round(mem.get("MemTotal", 0) / 1024.0, 0), "host_swap_used_mb": round(max(0, mem.get("SwapTotal", 0) - mem.get("SwapFree", 0)) / 1024.0, 0), "disk_free_gb": df, "disk_total_gb": dt, "disk_used_pct": dp, "warnings": warns}


def _build_portfolio_row(arm: str, tier: str, row: dict[str, Any] | None, sum_tr: dict[str, Any] | None, reg_tr: dict[str, Any] | None, tr_row: dict[str, Any] | None, cache: _ArmVaultCache, slots: tuple[int, int], ts_ns: int) -> dict[str, Any]:
    _, short, label, tr_on, _, cyc_var = ARM_META[arm]
    w0_e8, has_data, r = tier_w0_e8(tier), row is not None, row or {}
    op_w, upnl, eq_snap = (_i(r["wallet_e8"]) if r.get("wallet_e8") is not None else w0_e8), _i(r.get("unrealized_pnl_e8")), _i(r.get("equity_mtm_e8"))
    pick = lambda k, tk=None: next((s[key] for s, key in ((sum_tr, k), (reg_tr, k), (tr_row, tk or k), (r, k)) if s is not None and s.get(key) is not None), None)
    raw_cf = r.get("cycle_flush") or (reg_tr or {}).get("cycle_flush") or (sum_tr or {}).get("cycle_flush")
    cf: dict[str, Any] = raw_cf if isinstance(raw_cf, dict) else {}
    if tr_on:
        vl = _i(vr) if (vr := pick("vault_locked_e8")) is not None else (max(0, eq_snap - op_w - upnl) if has_data else 0)
        sf, vp, comp = _i(pick("sinking_fund_e8", "sinking_fund_after_e8")), _i(pick("vault_pending_e8")), _i(pick("compound_e8"))
        w_op = w0_e8 + comp
        eff_clip = ec if (ec := _i(pick("effective_clip_e8"))) > 0 else (w_op * 21) // 64
        deficit = _i(ed) if (ed := pick("deficit_e8")) is not None else max(0, w0_e8 + comp + sf + vp - op_w)
        exp_ph = str(pick("treasury_phase") or "")
        phase = exp_ph if exp_ph and exp_ph != "None" else ("HouseMoney" if vl >= w0_e8 else "Payback")
        sweeps = _i(sum_tr["sweeps_count"]) if sum_tr and sum_tr.get("sweeps_count") is not None else cache.sweep_counts.get(tier, 0)
    elif cyc_var:
        vl = _i(cf["vault_locked_e8"]) if cf.get("vault_locked_e8") is not None else (max(0, eq_snap - op_w - upnl) if has_data else 0)
        sf = vp = deficit = sweeps = 0
        w_op = _i(cf["w_op_e8"]) if cf.get("w_op_e8") is not None else (w0_e8 + _i(pick("compound_e8")))
        comp = _i(pick("compound_e8")) if pick("compound_e8") is not None else max(0, w_op - w0_e8)
        eff_clip = ec if (ec := _i(pick("effective_clip_e8"))) > 0 else (w_op * 21) // 64
        phase = str(cf.get("cycle_state") or "LOCKED_24H")
    else:
        vl = sf = vp = comp = deficit = sweeps = 0; w_op, eff_clip, phase = w0_e8, (w0_e8 * 21) // 64, "None"
    p_as, p_bd, p_em = (_i(sum_tr[k]) if sum_tr and sum_tr.get(k) is not None else d for k, d in zip(("prunes_anti_stub", "prunes_breakeven_decay", "prunes_emergency"), cache.prune_counts.get(tier, [0, 0, 0])))
    e_tot, net_e8, fees_e8, fund_e8 = op_w + upnl + vl, _i(r.get("realized_net_e8")), _i(r.get("fees_e8")), _i(r.get("funding_e8"))
    vb = r.get("veto_breakdown") if isinstance(r.get("veto_breakdown"), dict) else {}
    act_l, act_s = slots if (slots[0] or slots[1]) else (_i(r.get("active_longs")), _i(r.get("active_shorts")))
    out: dict[str, Any] = {
        "arm": arm, "short": short, "label": label, "tier": tier, "tier_label": format_tier_label(tier), "treasury_enabled": tr_on, "has_data": has_data, "ts_ns": ts_ns,
        "w0_e8": w0_e8, "w_op_e8": w_op, "op_wallet_e8": op_w, "wallet_usd": op_w / E8_F, "upnl_e8": upnl, "upnl_pct_cap": (upnl / max(1, w_op)) * 100.0,
        "vault_locked_e8": vl, "e_total_mtm_e8": e_tot, "equity_mtm_usd": e_tot / E8_F, "mtm_pct": ((e_tot - w0_e8) / max(1, w0_e8)) * 100.0,
        "sinking_fund_e8": sf, "vault_pending_e8": vp, "compound_e8": comp, "deficit_e8": deficit, "effective_clip_e8": eff_clip,
        "b_mid_e8": (w_op * 175) // 10_000, "b_max_e8": (w_op * 350) // 10_000, "min_sweep_lot_e8": w0_e8 // 100 if w0_e8 >= 100 else 1,
        "treasury_phase": phase, "sweeps_count": sweeps, "prunes_anti_stub": p_as, "prunes_breakeven_decay": p_bd, "prunes_emergency": p_em,
        "realized_net_e8": net_e8, "net_usd": net_e8 / E8_F, "fees_usd": fees_e8 / E8_F, "funding_usd": fund_e8 / E8_F, "gross_usd": (net_e8 + fees_e8 + fund_e8) / E8_F,
        "active_long": act_l, "active_short": act_s, "vetoes": {k: _i(vb.get(k)) for k in _VETO_KEYS},
        "cycle_variant": str(cf.get("variant") or cyc_var),
        "cycle_state": str(cf.get("cycle_state") or ("N/A (Ref)" if not cyc_var else "LOCKED_24H")),
        "cycle_elapsed_h": round(_f(cf.get("cycle_elapsed_h")), 2),
        "cycle_realized_net_usd": _i(cf.get("cycle_realized_net_e8")) / E8_F,
        "g_min_usd": _i(cf.get("g_min_e8")) / E8_F,
        "red_positions_count": _i(cf.get("red_positions_count")),
        "red_close_cost_usd": _i(cf.get("red_close_cost_e8")) / E8_F,
        "ratio_pct": _f(cf.get("ratio_pct")), "theta_pct": _f(cf.get("theta_pct")),
        "r_min_pct": (_i(cf["r_min_bps"]) / 100.0 if cf.get("r_min_bps") is not None else None),
        "entry_freeze": bool(cf.get("entry_freeze", False)),
        "cycles_completed": _i(cf["cycles_completed"]) if cf.get("cycles_completed") is not None else cache.cycle_flush_counts.get(tier, 0),
        "limbo_hours": round(_f(cf.get("limbo_hours")), 3),
        "cycle_flush": cf if cf else None,
    }
    for k in ("w0", "w_op", "op_wallet", "upnl", "vault_locked", "e_total_mtm", "sinking_fund", "vault_pending", "compound", "deficit", "effective_clip"): out[f"{k}_usd"] = out[f"{k}_e8"] / E8_F
    for k in ("trades_closed", "wins", "losses", "zombies_open", "liquidations_count", "queue_aborts_count", "tranche_collapse_count", "skipped_min_notional_count", "max_abs_drift_e8"): out[k] = _i(r.get(k))
    for dst, src, mul in (("win_rate_pct", "win_rate", 100.0), ("avg_win_usd", "avg_win_usd", 1.0), ("avg_loss_usd", "avg_loss_usd", 1.0), ("mae_p95_bps", "mae_p95_bps", 1.0), ("mae_p99_bps", "mae_p99_bps", 1.0), ("hold_med_secs", "hold_median_secs", 1.0), ("hold_p95_secs", "hold_p95_secs", 1.0), ("markout_1s_bps", "markout_1s_bps", 1.0), ("markout_5s_bps", "markout_5s_bps", 1.0), ("markout_15s_bps", "markout_15s_bps", 1.0)): out[dst] = _f(r.get(src)) * mul
    return out


def _build_open_position(row: dict[str, Any], arm: str, tier: str, port: dict[str, Any], cache: _ArmVaultCache) -> dict[str, Any]:
    sym, side = str(row.get("symbol") or "").upper(), str(row.get("side") or "")
    qty_e8, entry_e8, mark_e8, liq_e8, upnl_e8 = _i(row.get("qty_e8")), _i(row.get("entry_px_e8")), _i(row.get("mark_px_e8")), _i(row.get("liq_px_e8")), _i(row.get("upnl_e8"))
    notional_e8_i = (entry_e8 * qty_e8) // 100_000_000
    entry_px, mark_px, liq_px = entry_e8 / E8_F, mark_e8 / E8_F, liq_e8 / E8_F
    margin_e8, sign = notional_e8_i // 5, (1.0 if side == "Long" else -1.0)
    dliq = (((mark_px - liq_px) / mark_px * 100.0) if side == "Long" else ((liq_px - mark_px) / mark_px * 100.0)) if (mark_px > 0 and liq_px > 0) else None
    mae_bps = _f(row["mae_bps"]) if row.get("mae_bps") is not None else (max(0.0, -sign * ((mark_px - entry_px) / entry_px) * 10_000.0) if (entry_px > 0 and mark_px > 0) else 0.0)
    eff_clip, hold_secs, entry_ts_ns, pr_on = port["effective_clip_e8"], _f(row.get("hold_secs")), _i(row.get("entry_ts_ns")), (port["treasury_enabled"] or bool(port["cycle_variant"]))
    fill_ratio = _f(row["fill_ratio"]) if row.get("fill_ratio") is not None else (min(1.0, notional_e8_i / max(1, eff_clip)) if eff_clip > 0 else 1.0)
    ev_p, p_state = cache.prune_by_pos.get((tier, sym, side)), str(row.get("prune_state") or "")
    if not p_state:
        p_state = _PRUNE_LVL.get(str(ev_p.get("rule") or ""), str(ev_p.get("rule") or "Pruned")) if (ev_p is not None and ev_p["ts_ns"] >= entry_ts_ns) else ("Nivel 1 @ 8h" if (pr_on and hold_secs >= 28_800 and mae_bps > 120.0) else ("Nivel 0" if (pr_on and fill_ratio < 0.15 and hold_secs > 1800) else "Normal"))
    return {
        "arm": arm, "tier": tier, "symbol": sym, "side": side, "qty": qty_e8 / E8_F, "qty_e8": qty_e8, "entry_px": entry_px, "mark_px": mark_px, "liq_px": liq_px,
        "notional_usd": notional_e8_i / E8_F, "margin_usd": margin_e8 / E8_F, "tp_px": (_i(row["tp_px_e8"]) / E8_F) if row.get("tp_px_e8") is not None else None,
        "sl_px": (_i(row["sl_px_e8"]) / E8_F) if row.get("sl_px_e8") is not None else None, "dist_liq_pct": round(dliq, 2) if dliq is not None else None,
        "upnl_e8": upnl_e8, "upnl_usd": upnl_e8 / E8_F, "upnl_pct_price": round((upnl_e8 / notional_e8_i) * 100.0, 4) if notional_e8_i > 0 else 0.0,
        "upnl_roi_5x_pct": round((upnl_e8 / margin_e8) * 100.0, 3) if margin_e8 > 0 else 0.0, "mae_bps": round(mae_bps, 2), "fill_ratio": round(fill_ratio, 4),
        "prune_state": p_state, "hold_secs": hold_secs, "entry_ts_ns": entry_ts_ns,
    }


class VaultObservatoryStore:
    """Isolated 9-vault V4 Cycle-Flush observatory store with clean legacy fallback."""

    def __init__(self, vault_dir: Path | None = None, summary_path: Path | None = None, events_path: Path | None = None, trades_path: Path | None = None) -> None:
        self.vault_dir, self.summary_path = (Path(vault_dir) if vault_dir else None), (Path(summary_path) if summary_path else None)
        self.events_path, self.trades_path = (Path(events_path) if events_path else None), (Path(trades_path) if trades_path else None)
        self._lock, self._arms = threading.Lock(), {a: _ArmVaultCache(a, vd) for a, vd, *_ in V4_ARMS}
        self._jcache: dict[str, tuple[tuple[int, int, int], dict[str, Any]]] = {}
        self._leg_ev_tail, self._leg_tr_tail = _JsonlTail(), _JsonlTail()
        self._leg_pulse: dict[str, Any] | None = None
        self._leg_first_ts_ns, self._leg_pulses, self._health_ts, self._health_cache, self._last_mode = 0, 0, 0.0, {}, ""
        self._last_active_tiers: list[str] = list(V4_DEFAULT_TIERS)

    def _detect_mode(self) -> str:
        vd = self.vault_dir
        if vd is not None and ((vd / "latest_state.json").is_file() or (vd / "summary_all.json").is_file() or any((vd / c.vdir).is_dir() for c in self._arms.values())): return "vault_v4"
        if any(p is not None and p.is_file() for p in (self.summary_path, self.events_path, self.trades_path)): return "legacy"
        return "vault_v4" if vd is not None else "legacy"

    def _refresh_unlocked(self) -> tuple[str, dict[str, Any] | None, dict[str, Any] | None, dict[str, dict[str, Any]]]:
        mode = self._detect_mode()
        if self._last_mode and mode != self._last_mode:
            self._arms = {a: _ArmVaultCache(a, vd) for a, vd, *_ in V4_ARMS}
            self._leg_pulse = None; self._leg_first_ts_ns = self._leg_pulses = 0; self._leg_ev_tail, self._leg_tr_tail = _JsonlTail(), _JsonlTail()
        self._last_mode = mode
        if mode == "vault_v4" and self.vault_dir is not None:
            latest = _read_json_cached(self._jcache, "latest", self.vault_dir / "latest_state.json")
            sum_all = _read_json_cached(self._jcache, "sum_all", self.vault_dir / "summary_all.json")
            av_map = {a: av for av in (sum_all or {}).get("arm_vaults") or () if isinstance(av, dict) and (a := norm_arm_any(av.get("arm")))}
            for arm, c in self._arms.items():
                c.poll(self.vault_dir)
                if arm not in av_map and (arm_s := _read_json_cached(self._jcache, f"sum:{arm}", self.vault_dir / c.vdir / "summary.json")): av_map[arm] = arm_s
            return mode, latest, sum_all, av_map
        sum_leg = _read_json_cached(self._jcache, "leg_sum", self.summary_path)
        if (ev_res := self._leg_ev_tail.poll(self.events_path))[0]:
            self._leg_pulse, self._leg_first_ts_ns, self._leg_pulses = None, 0, 0
            for c in self._arms.values(): c.micro64_series.clear()
        for row in ev_res[1]:
            self._leg_pulse, self._leg_pulses = row, self._leg_pulses + 1; ts_ns = _i(row.get("ts_ns"))
            if ts_ns > 0 and (self._leg_first_ts_ns == 0 or ts_ns < self._leg_first_ts_ns): self._leg_first_ts_ns = ts_ns
            for sn in row.get("snapshots") or ():
                if isinstance(sn, dict) and (arm := norm_arm_any(sn.get("arm"))) in self._arms and norm_tier_or_empty(sn.get("tier")) == "Micro64":
                    self._arms[arm].micro64_series.append(micro64_point_from_tier(ts_ns, sn))
        if (tr_res := self._leg_tr_tail.poll(self.trades_path))[0]:
            for c in self._arms.values(): c.trades.clear(); c.latest_trade_by_tier.clear(); c.trades_total = 0
        for row in tr_res[1]:
            if (arm := norm_arm_any(row.get("arm"))) in self._arms: self._arms[arm].ingest_trade(row)
        return mode, self._leg_pulse, sum_leg, {}

    def _get_health(self, force: bool = False) -> dict[str, Any]:
        now = time.monotonic()
        if force or not self._health_cache or (now - self._health_ts) >= HEALTH_TTL_SECS:
            self._health_cache, self._health_ts = _collect_server_health(self.vault_dir or (self.events_path.parent if self.events_path else Path.cwd())), now
        return self._health_cache

    def get_audit_payload(self, force_health: bool = False) -> dict[str, Any]:
        """Return isolated 9xN portfolios, differentials, open positions, $64->$95 goal, and vault health."""
        with self._lock:
            mode, latest, sum_all, av_map = self._refresh_unlocked()
            if sum_all is not None:
                status, raw_open, s_in = "FINAL_SUMMARY", [], (sum_all.get("summary") or {})
                raw_snaps = s_in.get("portfolios") or sum_all.get("portfolios") or sum_all.get("snapshots") or []
                ev_proc = _i(s_in.get("events_total") or sum_all.get("events_total") or sum_all.get("events_processed"))
                run_id, pulse_seq, last_ts_ns = str(sum_all.get("run_id") or (latest or {}).get("run_id") or ""), _i((latest or {}).get("pulse_seq")), _i((latest or {}).get("ts_ns"))
                global_drift = _i(sum_all.get("global_max_abs_drift_e8") or s_in.get("global_max_abs_drift_e8"))
            elif latest is not None:
                status, raw_snaps, raw_open = "PULSE", latest.get("snapshots") or [], latest.get("open_positions") or []
                ev_proc, pulse_seq, last_ts_ns, run_id, global_drift = _i(latest.get("events_processed")), _i(latest.get("pulse_seq")), _i(latest.get("ts_ns")), str(latest.get("run_id") or ""), _i(latest.get("global_max_abs_drift_e8"))
            else:
                has_dir = self.vault_dir is not None and (self.vault_dir.is_dir() or any((self.vault_dir / c.vdir).is_dir() for c in self._arms.values()))
                status, raw_snaps, raw_open, ev_proc, pulse_seq, last_ts_ns, run_id, global_drift = ("WAITING" if has_dir else "OFFLINE"), [], [], 0, 0, 0, "", 0
            present_tiers = {t for r in raw_snaps if isinstance(r, dict) and (t := norm_tier_or_empty(r.get("tier")))}
            active_tiers = [t for t, _, _ in V4_TIERS if t in present_tiers] or list(V4_DEFAULT_TIERS)
            self._last_active_tiers = list(active_tiers)
            snap_by_key = {(a, t): r for r in raw_snaps if isinstance(r, dict) and (a := norm_arm_any(r.get("arm"))) in self._arms and (t := norm_tier_or_empty(r.get("tier")))}
            slots: dict[tuple[str, str], list[int]] = defaultdict(lambda: [0, 0])
            for p in raw_open:
                if isinstance(p, dict) and (a := norm_arm_any(p.get("arm"))) in self._arms and (t := norm_tier_or_empty(p.get("tier"))): slots[(a, t)][0 if p.get("side") == "Long" else 1] += 1
            sum_tr = {(arm, t): tt for arm, av in av_map.items() for tt in av.get("treasury_tiers") or () if isinstance(tt, dict) and (t := norm_tier_or_empty(tt.get("tier")))}
            reg_tr = {(arm, t): rt for arm, c in self._arms.items() if (reg := c.latest_regime) and (latest is None or _i(reg.get("pulse_seq")) >= pulse_seq) for rt in reg.get("tiers") or () if isinstance(rt, dict) and (t := norm_tier_or_empty(rt.get("tier")))}
            portfolios = [_build_portfolio_row(arm, tier, snap_by_key.get((arm, tier)), sum_tr.get((arm, tier)), reg_tr.get((arm, tier)), self._arms[arm].latest_trade_by_tier.get(tier), self._arms[arm], (slots[(arm, tier)][0], slots[(arm, tier)][1]), last_ts_ns) for arm, *_ in V4_ARMS for tier in active_tiers]
            by_key = {(p["arm"], p["tier"]): p for p in portfolios}
            open_pos = sorted([_build_open_position(p, a, t, by_key[(a, t)], self._arms[a]) for p in raw_open if isinstance(p, dict) and (a := norm_arm_any(p.get("arm"))) in self._arms and (t := norm_tier_or_empty(p.get("tier"))) and (a, t) in by_key], key=lambda x: x["upnl_usd"])
            diffs = [{"pair": lbl, "arm_a": a, "arm_b": b, "tier": tier, "tier_label": format_tier_label(tier), "d_mtm_usd": round(pa["e_total_mtm_usd"] - pb["e_total_mtm_usd"], 4), "d_op_wallet_usd": round(pa["op_wallet_usd"] - pb["op_wallet_usd"], 4), "d_vault_locked_usd": round(pa["vault_locked_usd"] - pb["vault_locked_usd"], 4), "d_net_usd": round(pa["net_usd"] - pb["net_usd"], 4), "d_fees_usd": round(pa["fees_usd"] - pb["fees_usd"], 4), "d_mae95_bps": round(pa["mae_p95_bps"] - pb["mae_p95_bps"], 2), "d_mo15s_bps": round(pa["markout_15s_bps"] - pb["markout_15s_bps"], 2), "d_liq": pa["liquidations_count"] - pb["liquidations_count"]} for tier in active_tiers for lbl, a, b in CAUSAL_DIFF_PAIRS if (pa := by_key.get((a, tier))) and (pb := by_key.get((b, tier)))]
            goal = compute_goal_64_to_95(self.vault_dir if mode == "vault_v4" else None, {k: v for k, v in by_key.items() if v["has_data"]}, regime_cache={a: list(c.micro64_series) for a, c in self._arms.items()})
            run_ts = int(run_id[7:]) if run_id.startswith("v4_run_") and run_id[7:].isdigit() else (int(run_id[8:]) if run_id.startswith("v13_run_") and run_id[8:].isdigit() else 0)
            first_cands = [c.first_ts_ns for c in self._arms.values() if c.first_ts_ns > 0] + ([self._leg_first_ts_ns] if self._leg_first_ts_ns > 0 else []) + ([run_ts] if run_ts > 0 else [])
            first_ts, last_ts_ns = (min(first_cands) if first_cands else last_ts_ns), (last_ts_ns or max([_i((c.latest_regime or {}).get("ts_ns")) for c in self._arms.values()] + [0]))
            elapsed_h = max(0.0, (last_ts_ns - first_ts) / 3.6e12) if (first_ts > 0 and last_ts_ns >= first_ts) else 0.0
            vaults_health = [{"arm": arm, "vault_dir": vdir, "short": short, "label": label, "treasury_enabled": tr_on, "cycle_variant": cyc_var, "universe_name": univ, "universe_size": len(universe_for_arm(arm)), "dir_exists": bool(vp and vp.is_dir()), "files_mb": {fn.replace(".", "_"): round((vp / fn).stat().st_size / MIB, 2) if (vp and (vp / fn).is_file()) else 0.0 for fn in ("trades.jsonl", "events.jsonl", "regime_1m.jsonl", "summary.json")}, "trades_count": c.trades_total, "events_count": c.events_total, "regime_pulses": c.regime_pulses, "latest_btc_u_bps": _f(reg.get("btc_u_bps")), "latest_pulse_seq": _i(reg.get("pulse_seq")), "latest_ts_ns": _i(reg.get("ts_ns")), "symbols_count": len(reg.get("symbols") or ())} for arm, vdir, short, label, tr_on, univ, cyc_var in V4_ARMS for c in (self._arms[arm],) for vp in ((self.vault_dir / vdir) if self.vault_dir is not None else None,) for reg in (c.latest_regime or {},)]
        return {
            "mode": mode, "status": status, "classification": CLASSIFICATION, "m_cum_ref": M_CUM_V4, "t_crit_ref": T_CRIT_V4,
            "banner": f"VORTEX-ALFA-4 {CLASSIFICATION} ($0.00 | M_cum={M_CUM_V4} | t_crit={T_CRIT_V4})",
            "active_tiers": active_tiers, "run_id": run_id or "-", "utc_now": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
            "pulses": pulse_seq or max((c.regime_pulses for c in self._arms.values()), default=self._leg_pulses),
            "pulse_seq": pulse_seq, "elapsed_h": round(elapsed_h, 2), "target_h": TARGET_HOURS, "progress_pct": round(min(100.0, (elapsed_h / TARGET_HOURS) * 100.0), 1),
            "events_processed": ev_proc, "global_max_abs_drift_e8": max([global_drift] + [abs(p["max_abs_drift_e8"]) for p in portfolios]),
            "portfolios": portfolios, "differentials": diffs, "open_positions": open_pos, "goal_64_to_95": goal, "vaults_health": vaults_health, "health": self._get_health(force=force_health),
        }

    def snapshot(self, force_health: bool = False) -> dict[str, Any]:
        """Alias for get_audit_payload."""
        return self.get_audit_payload(force_health=force_health)

    def get_arm_trades(self, arm: str, tier: str, limit: int = 100, offset: int = 0, symbol: str = "", reason: str = "") -> dict[str, Any]:
        """Query closed trades strictly isolated to one (arm, tier) with markout correlation."""
        canon_arm, canon_tier = resolve_arm_strict(arm), resolve_tier_strict(tier)
        if (symbol.strip() and is_forbidden_all(symbol)) or (reason.strip() and is_forbidden_all(reason)): raise ValueError("forbidden aggregate filter in arm trades query")
        sym_f, rsn_f = symbol.strip().upper(), reason.strip()
        with self._lock:
            self._refresh_unlocked(); c = self._arms[canon_arm]
            tier_tr, markouts = [t for t in c.trades if t["tier"] == canon_tier], dict(c.markouts_by_tid)
        matched = sorted([t for t in tier_tr if (not sym_f or t["symbol"] == sym_f) and (not rsn_f or t["exit_reason"] == rsn_f)], key=lambda t: (t["ts_ns"], t["trade_id"]), reverse=True)
        by_rsn, by_sym = defaultdict(lambda: [0, 0.0, 0.0, 0.0, 0.0, 0.0]), defaultdict(lambda: [0, 0, 0.0, 0.0, 0.0])
        tot_w = 0; tg = tf = tfn = tn = 0.0
        for t in matched:
            w = 1 if t["net_e8"] > 0 else 0; tot_w += w; tg += t["gross_usd"]; tf += t["fees_usd"]; tfn += t["funding_usd"]; tn += t["net_usd"]
            rk = by_rsn[t["exit_reason"] or "-"]; rk[0] += 1; rk[1] += t["gross_usd"]; rk[2] += t["fees_usd"]; rk[3] += t["net_usd"]; rk[4] += t["net_bps"]; rk[5] += t["hold_secs"]
            sk = by_sym[t["symbol"] or "-"]; sk[0] += 1; sk[1] += w; sk[2] += t["gross_usd"]; sk[3] += t["fees_usd"]; sk[4] += t["net_usd"]
        off, lim, def_mk, total = max(0, _i(offset)), min(max(1, _i(limit, 100)), 1000), {k: None for k in _MK_KEYS}, len(matched)
        return {
            "arm": canon_arm, "tier": canon_tier, "total_matched": total, "limit": lim, "offset": off,
            "available_symbols": sorted(set(universe_for_arm(canon_arm)) | {t["symbol"] for t in tier_tr if t["symbol"]}),
            "available_reasons": sorted({t["exit_reason"] for t in tier_tr if t["exit_reason"]}),
            "totals": {"n": total, "wins": tot_w, "losses": total - tot_w, "wr_pct": round(100.0 * tot_w / total, 1) if total else 0.0, "gross_usd": round(tg, 4), "fees_usd": round(tf, 4), "funding_usd": round(tfn, 4), "net_usd": round(tn, 4)},
            "by_reason": [{"exit_reason": r, "n": v[0], "gross_usd": round(v[1], 4), "fees_usd": round(v[2], 4), "net_usd": round(v[3], 4), "avg_bps": round(v[4] / v[0], 2), "avg_hold_secs": round(v[5] / v[0], 1)} for r, v in sorted(by_rsn.items(), key=lambda kv: kv[1][3])],
            "by_symbol": [{"symbol": s, "n": v[0], "wins": v[1], "losses": v[0] - v[1], "wr_pct": round(100.0 * v[1] / v[0], 1), "gross_usd": round(v[2], 4), "fees_usd": round(v[3], 4), "net_usd": round(v[4], 4)} for s, v in sorted(by_sym.items(), key=lambda kv: kv[1][4])],
            "items": [{**t, **markouts.get(t["trade_id"], def_mk)} for t in matched[off: off + lim]],
        }

    def get_arm_events(self, arm: str, tier: str, limit: int = 100, event_type: str = "") -> dict[str, Any]:
        """Query Cycle-Flush, Option A+, and Pruning forensic events isolated to one (arm, tier)."""
        canon_arm, canon_tier = resolve_arm_strict(arm), resolve_tier_strict(tier)
        if event_type.strip() and is_forbidden_all(event_type): raise ValueError(f"forbidden event_type filter: {event_type!r}")
        et_f = event_type.strip()
        with self._lock:
            self._refresh_unlocked(); c = self._arms[canon_arm]
            counts = {et: cnt for (t, et), cnt in c.event_counts.items() if t == canon_tier or (et == "feeder_status" and not t)}
            src = c.markout_events if et_f == "markout_update" else c.events
            matched = sorted([e for e in src if (et_f == "feeder_status" and e["event_type"] == "feeder_status") or (et_f != "feeder_status" and e["tier"] == canon_tier and e["event_type"] != "feeder_status" and (not et_f or e["event_type"] == et_f))], key=lambda e: e["ts_ns"], reverse=True)
        return {"arm": canon_arm, "tier": canon_tier, "total_matched": len(matched), "counts_by_type": counts, "available_types": sorted(counts), "items": matched[:min(max(1, _i(limit, 100)), 1000)]}

    def get_arm_fifo_curve(self, arm: str) -> dict[str, Any]:
        """Return active-tier FIFO fill-ratio curve for a single arm."""
        canon_arm = resolve_arm_strict(arm)
        with self._lock:
            mode, latest, sum_all, av_map = self._refresh_unlocked()
            trades, av = list(self._arms[canon_arm].trades), (av_map.get(canon_arm) if mode == "vault_v4" else None)
            snap_src = (sum_all.get("summary") or {}).get("portfolios") or sum_all.get("portfolios") or [] if sum_all else ((latest or {}).get("snapshots") or [])
            snap_tiers = {t for r in snap_src if isinstance(r, dict) and (t := norm_tier_or_empty(r.get("tier")))}
            fallback_tiers = list(self._last_active_tiers)
        curve = {norm_tier_or_empty(r.get("tier")): r for r in (av or {}).get("fill_ratio_curve") or () if isinstance(r, dict)}
        by_t: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for t in trades: by_t[t["tier"]].append(t)
        tier_set = (snap_tiers or set(fallback_tiers)) | set(curve) | set(by_t)
        rows = []
        for tier, lbl, usd in [x for x in V4_TIERS if x[0] in tier_set]:
            tl, b = by_t.get(tier, []), curve.get(tier); n, frs = (_i(b["trades"]) if b else len(tl)), [t["fill_ratio"] for t in tl]
            stubs, fulls = (_i(b["stub_fills_lt_15pct"]) if b else sum(1 for fr in frs if fr < 0.15)), (_i(b["full_fills_ge_99pct"]) if b else sum(1 for fr in frs if fr >= 0.99))
            tp_bps = [t["net_bps"] for t in tl if t["exit_reason"] == "TakeProfitSv"]
            rows.append({"tier": tier, "tier_label": lbl, "w0_usd": usd, "trades_closed": n, "mean_fill_ratio": round(_f(b["mean_fill_ratio"]) if b else (sum(frs) / len(frs) if frs else 0.0), 4), "p10_fill_ratio": round(_f(b["p10_fill_ratio"]) if b else _quantile(frs, 0.10), 4), "p50_fill_ratio": round(_f(b["p50_fill_ratio"]) if b else _quantile(frs, 0.50), 4), "p90_fill_ratio": round(_f(b["p90_fill_ratio"]) if b else _quantile(frs, 0.90), 4), "stub_fills_lt_15pct": stubs, "full_fills_ge_99pct": fulls, "stub_pct_lt15": round((stubs / n) * 100.0, 2) if n > 0 else 0.0, "avg_bps_tp": round(sum(tp_bps) / len(tp_bps), 2) if tp_bps else 0.0, "net_usd": round(sum(t["net_usd"] for t in tl), 4)})
        return {"arm": canon_arm, "tiers": rows}

    def get_klines_context(self, arm: str, tier: str, symbol: str) -> dict[str, Any]:
        """Return live position, trade markers, and price points for one (arm, tier, symbol)."""
        canon_arm, canon_tier, sym = resolve_arm_strict(arm), resolve_tier_strict(tier), str(symbol or "").strip().upper()
        if not sym or is_forbidden_all(sym): raise ValueError(f"invalid symbol: {symbol!r}")
        payload = self.get_audit_payload()
        open_pos = next((p for p in payload["open_positions"] if p["arm"] == canon_arm and p["tier"] == canon_tier and p["symbol"] == sym), None)
        with self._lock:
            c = self._arms[canon_arm]
            trades = sorted([t for t in c.trades if t["tier"] == canon_tier and t["symbol"] == sym], key=lambda t: t["ts_ns"])[-200:]
            evs = [e for e in c.events if e["tier"] == canon_tier and e.get("symbol") == sym]
        markers, pts = [], []
        for t in trades:
            t0_ms, t1_ms = ((t["first_fill_ts_ns"] // 1_000_000) if t["first_fill_ts_ns"] > 0 else (t["ts_ns"] // 1_000_000)), t["ts_ns"] // 1_000_000
            markers.append({"trade_id": t["trade_id"], "side": t["side"], "entry_ts_ms": t0_ms, "exit_ts_ms": t1_ms, "entry_px": t["entry_px"], "exit_px": t["exit_px"], "net_usd": t["net_usd"], "net_bps": t["net_bps"], "exit_reason": t["exit_reason"], "fill_ratio": t["fill_ratio"]})
            pts.extend((tms, px) for tms, px in ((t0_ms, t["entry_px"]), (t1_ms, t["exit_px"])) if tms > 0 and px > 0)
        pts.extend((ev["ts_ns"] // 1_000_000, _i(px) / E8_F) for ev in evs if ev["ts_ns"] > 0 and (px := ev.get("mark_price_e8") or ev.get("mark_px_e8")))
        if open_pos is not None and open_pos["mark_px"] > 0: pts.append((int(time.time() * 1000), open_pos["mark_px"]))
        pts.sort(key=lambda x: x[0])
        return {"arm": canon_arm, "tier": canon_tier, "symbol": sym, "in_arm_universe": sym in universe_for_arm(canon_arm), "open_position": open_pos, "trade_markers": markers, "price_points": pts}

    def build_audit_text(self) -> str:
        """Build complete V4 Cycle-Flush forensic plain-text audit report."""
        d = self.get_audit_payload(force_health=True); h = d["health"]; n_t = len(d["active_tiers"])
        svcs_txt = " | ".join(f"{k}={v.get('state', 'unknown')}({v.get('mem_mib', 0.0)}MiB)" for k, v in (h.get("services") or {}).items())
        lines = [f"=== VORTEX-ALFA-4 FORENSIC AUDIT ({d['classification']}) ===", f"UTC: {d['utc_now']} | MODE: {d['mode']} | STATUS: {d['status']} | RUN: {d['run_id']}", f"PROGRESO: {d['elapsed_h']:.2f}h / {d['target_h']:.0f}h ({d['progress_pct']:.1f}%) | PULSES: {d['pulses']} | EVENTS: {d['events_processed']:,} | DRIFT_E8: {d['global_max_abs_drift_e8']}", f"HOST_RAM: {h['host_ram_avail_mb']:.0f}/{h['host_ram_total_mb']:.0f}MB | DISK_FREE: {h['disk_free_gb']}/{h['disk_total_gb']}GB ({h['disk_used_pct']}% used) | SERVICES: {svcs_txt}", "", "=== [1/4] META $64 -> $95 (Micro64, +48.44%) ==="]
        lines += [f"{a['short']:5s} {a['arm']:10s} | E_MTM=${a['current_e_mtm_usd']:7.4f} (Op=${a['op_wallet_usd']:7.4f} uPnL={a['upnl_usd']:+7.4f} VL=${a['vault_locked_usd']:6.4f}) | Peak=${a['peak_e_mtm_usd']:7.4f} | Prog={a['progress_pct']:+6.2f}% | Hit95={a['hit_95']} ({a['first_hit_95_utc'] or '-'}) | ETA={a['eta_hours']}h" for a in d["goal_64_to_95"]["arms"]]
        lines += ["", f"=== [2/4] MATRIZ {len(d['portfolios'])} PORTAFOLIOS (9 BRAZOS x {n_t} TIERS) ==="] + [f"{p['short']:5s} {p['tier']:11s} | Op=${p['op_wallet_usd']:9.4f} VL=${p['vault_locked_usd']:8.4f} E_MTM=${p['e_total_mtm_usd']:9.4f} ({p['mtm_pct']:+6.2f}%) | uPnL={p['upnl_usd']:+8.4f} ({p['upnl_pct_cap']:+5.2f}%Cap) | Net={p['net_usd']:+8.4f} | {p['cycle_state']:15s} Cyc={p['cycles_completed']} r={p['ratio_pct']:.2f}%/th={p['theta_pct']:.2f}% T={p['trades_closed']} {p['wins']}/{p['losses']} L={p['liquidations_count']} D={p['max_abs_drift_e8']}" for p in d["portfolios"]]
        lines += ["", "=== [3/4] DIFERENCIALES CAUSALES V4 ==="] + [f"{df['tier']:11s} | {df['pair']:14s} | dE_MTM={df['d_mtm_usd']:+9.4f} | dNet={df['d_net_usd']:+9.4f} | dVL={df['d_vault_locked_usd']:+8.4f} | dMAE95={df['d_mae95_bps']:+6.1f} | dLiq={df['d_liq']:+d}" for df in d["differentials"]]
        lines += ["", f"=== [4/4] POSICIONES ABIERTAS ({len(d['open_positions'])}) & VAULTS ==="] + [f"{op['arm']:10s} {op['tier']:11s} {op['symbol']:12s} {op['side']:5s} | uPnL={op['upnl_usd']:+8.4f} ({op['upnl_pct_price']:+5.2f}%Px / {op['upnl_roi_5x_pct']:+6.2f}%ROI5x) | DLiq={op['dist_liq_pct']}% MAE={op['mae_bps']:.1f}bp Fill={op['fill_ratio']*100:.1f}% | {op['prune_state']}" for op in d["open_positions"][:30]]
        lines += [f"VAULT {vh['short']:5s} ({vh['vault_dir']:11s}): trades={vh['trades_count']} events={vh['events_count']} reg={vh['regime_pulses']} btc_u={vh['latest_btc_u_bps']:+.2f}bp mb={vh['files_mb']}" for vh in d["vaults_health"]]
        return "\n".join(lines) + "\n"
