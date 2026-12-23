"""1 Hz RAM live_matrix.json reader and lean /api/matrix projector for VORTEX-ALFA-4.3."""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import stat
import threading
import time
from typing import Any

from . import (
    ARM_META, CLASSIFICATION, E8, E8_F, M_CUM_V4, TARGET_BPS_BY_ARM,
    T_CRIT_V4, V4_ARMS, V4_DEFAULT_TIERS, V4_TIERS, compute_cycle_totals, norm_tier_or_empty,
)
from .vault_history import (
    arm_badge_any, is_fortress_any, is_manual_any, is_target01_any, is_target_any,
    sort_arms_canonical, synth_arm_meta, target_bps_any,
    uses_dir_drift_any, uses_storm_shield_any,
)
from .vault_io import _f, _i

_ACTIVE_ORDER: list[str] = [a for a, *_ in V4_ARMS]
_TIER_MAP: dict[str, tuple[str, int]] = {t: (lbl, usd) for t, lbl, usd in V4_TIERS}
_TIER_RANK: dict[str, int] = {t: i for i, (t, _, _) in enumerate(V4_TIERS)}


def _pick(p: dict[str, Any], cf: dict[str, Any], *keys: str) -> Any:
    return next((src[k] for src in (p, cf) for k in keys if k and src.get(k) is not None), None)


def _e8(p: dict[str, Any], cf: dict[str, Any], ek: str, uk: str, d_e8: int = 0, aek: str = "", auk: str = "") -> int:
    if (ev := _pick(p, cf, ek, aek)) is not None:
        return _i(ev, d_e8)
    return _i(round(_f(uv) * E8), d_e8) if (uv := _pick(p, cf, uk, auk)) is not None else d_e8


def _usd(p: dict[str, Any], cf: dict[str, Any], uk: str, ek: str, default: float = 0.0) -> float:
    if (uv := _pick(p, cf, uk)) is not None:
        return _f(uv, default)
    return _i(ev) / E8_F if (ev := _pick(p, cf, ek)) is not None else default


def _normalize_open_positions(
    raw_open: Any,
    *,
    w_op_e8: int,
    mr_e8: int,
    is_man: bool,
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    if not isinstance(raw_open, (list, tuple)):
        return out
    eff_port_mr = max(0, mr_e8)
    for item in raw_open:
        if not isinstance(item, dict):
            continue
        sym = str(item.get("symbol") or "").strip().upper()
        side_l = str(item.get("side") or "").strip().lower()
        side = "Long" if side_l == "long" else ("Short" if side_l == "short" else "")
        if not sym or not side:
            continue
        if item.get("upnl_e8") is not None:
            u_e8 = _i(item["upnl_e8"])
        elif item.get("upnl_usd") is not None:
            u_e8 = _i(round(_f(item["upnl_usd"]) * E8))
        else:
            u_e8 = 0
        u_usd = round(u_e8 / E8_F, 4)
        u_pct = (
            round(_f(item["upnl_pct_cap"]), 4)
            if item.get("upnl_pct_cap") is not None
            else (round((u_e8 / float(w_op_e8)) * 100.0, 4) if w_op_e8 > 0 else 0.0)
        )
        age_raw = item.get("age_secs") if item.get("age_secs") is not None else item.get("hold_secs")
        entry: dict[str, Any] = {
            "symbol": sym,
            "side": side,
            "upnl_e8": u_e8,
            "upnl_usd": u_usd,
            "upnl_pct_cap": u_pct,
            "age_secs": round(max(0.0, _f(age_raw)), 1),
        }
        has_man = any(item.get(k) is not None for k in ("close_cost_taker_e8", "reserve_covered", "reserve_shortfall_e8"))
        if is_man or has_man:
            eff_mr = max(0, _i(item["manual_reserve_e8"])) if item.get("manual_reserve_e8") is not None else eff_port_mr
            cc_e8 = max(0, _i(item["close_cost_taker_e8"])) if item.get("close_cost_taker_e8") is not None else max(0, -u_e8)
            cov = bool(item["reserve_covered"]) if item.get("reserve_covered") is not None else (cc_e8 <= eff_mr)
            sf_e8 = max(0, _i(item["reserve_shortfall_e8"])) if item.get("reserve_shortfall_e8") is not None else max(0, cc_e8 - eff_mr)
            entry["close_cost_taker_e8"] = cc_e8
            entry["reserve_covered"] = cov
            entry["reserve_shortfall_e8"] = sf_e8
        out.append(entry)
    out.sort(key=lambda x: (x["upnl_e8"], x["symbol"], x["side"]))
    return out


def _normalize_portfolio(
    p: dict[str, Any],
    fb_open_by_key: dict[tuple[str, str], list[dict[str, Any]]] | None = None,
) -> dict[str, Any] | None:
    arm, tier = str(p.get("arm") or "").strip(), norm_tier_or_empty(p.get("tier"))
    if not arm or not tier:
        return None
    vd_cfg, short, _lbl, _tr, _un, cyc_def = ARM_META[arm] if arm in ARM_META else synth_arm_meta(arm, str(p.get("vault_dir") or ""))
    w0_e8, cf = (w0_usd := _TIER_MAP[tier][1]) * E8, p.get("cycle_flush") if isinstance(p.get("cycle_flush"), dict) else {}
    op_e8 = _e8(p, {}, "op_wallet_e8", "op_wallet_usd", w0_e8, "wallet_e8", "wallet_usd")
    up_e8, vl_e8 = _e8(p, {}, "upnl_e8", "upnl_usd", 0, "unrealized_pnl_e8"), _e8(p, cf, "vault_locked_e8", "vault_locked_usd", 0)
    mr_e8, mw_mod5 = _e8(p, {}, "manual_reserve_e8", "manual_reserve_usd", 0), _i(p.get("manual_win_mod5"))
    eq_e8, net_e8, w_op_e8 = op_e8 + up_e8 + vl_e8 + mr_e8, _e8(p, {}, "realized_net_e8", "realized_net_usd", 0, "", "net_usd"), _e8(p, cf, "w_op_e8", "w_op_usd", op_e8)
    op_usd, up_usd, vl_usd, mr_usd, eq_usd, net_usd, w_op_usd = op_e8 / E8_F, up_e8 / E8_F, vl_e8 / E8_F, mr_e8 / E8_F, eq_e8 / E8_F, net_e8 / E8_F, w_op_e8 / E8_F
    upnl_pct_cap = _f(p["upnl_pct_cap"]) if p.get("upnl_pct_cap") is not None else ((up_e8 / float(w_op_e8)) * 100.0 if w_op_e8 > 0 else 0.0)
    wr_pct = _f(p["win_rate_pct"]) if p.get("win_rate_pct") is not None else (_f(p.get("win_rate")) * 100.0)
    act_l, act_s = _i(_pick(p, {}, "active_longs", "active_long")), _i(_pick(p, {}, "active_shorts", "active_short"))
    act_slots = _i(p["active_slots"], act_l + act_s) if p.get("active_slots") is not None else (act_l + act_s)
    vb = p.get("vetoes") if isinstance(p.get("vetoes"), dict) else (p.get("veto_breakdown") if isinstance(p.get("veto_breakdown"), dict) else {})
    vc, ss, dd = (_i(p[k]) if p.get(k) is not None else _i(vb.get(vk)) for k, vk in (("vol_cap_vetoes", "vol_cap"), ("storm_shield_vetoes", "storm_shield"), ("dir_drift_vetoes", "dir_drift")))
    is_fort, is_tgt, is_tgt01, is_man = is_fortress_any(arm), is_target_any(arm), is_target01_any(arm), is_manual_any(arm)
    cvar = str(p.get("cycle_variant") or cf.get("variant") or cyc_def or "")
    cstate = str(p.get("cycle_state") or cf.get("cycle_state") or ("N/A (Ref)" if not cvar else ("MANUAL" if is_man else ("TARGET_ARMED" if is_tgt else "LOCKED_24H"))))
    tbps = _i(p.get("target_bps") or cf.get("target_bps") or (target_bps_any(arm, tier) or 0))
    raw_open = p["open_positions"] if isinstance(p.get("open_positions"), list) else ((fb_open_by_key or {}).get((arm, tier), ()))
    open_pos = _normalize_open_positions(raw_open, w_op_e8=w_op_e8, mr_e8=mr_e8, is_man=is_man)
    mtm_pct_w0 = round(((eq_e8 - w0_e8) / float(w0_e8)) * 100.0, 4) if w0_e8 > 0 else 0.0
    trades_closed = _i(p.get("trades_closed"))
    wr_pct_r = round(wr_pct, 1)
    liqs = _i(_pick(p, {}, "liquidations", "liquidations_count"))
    cs_e8 = _i(p["cycle_start_w_op_e8"]) if p.get("cycle_start_w_op_e8") is not None else 0
    if cs_e8 <= 0 and cf.get("cycle_start_w_op_e8") is not None:
        cs_e8 = _i(cf["cycle_start_w_op_e8"])
    cs_u_p = _f(p["cycle_start_w_op_usd"]) if p.get("cycle_start_w_op_usd") is not None else 0.0
    cs_u_cf = _f(cf["cycle_start_w_op_usd"]) if cf.get("cycle_start_w_op_usd") is not None else 0.0
    if cs_e8 <= 0 and cs_u_p > 0.0:
        cs_e8 = _i(round(cs_u_p * E8))
    elif cs_e8 <= 0 and cs_u_cf > 0.0:
        cs_e8 = _i(round(cs_u_cf * E8))
    if cs_e8 <= 0:
        cs_e8 = max(w0_e8, w_op_e8)
    cs_usd = cs_u_p if cs_u_p > 0.0 else (cs_e8 / E8_F)
    if p.get("cycle_realized_net_e8") is not None:
        cyc_net_e8 = _i(p["cycle_realized_net_e8"])
    elif p.get("cycle_realized_net_usd") is not None:
        cyc_net_e8 = _i(round(_f(p["cycle_realized_net_usd"]) * E8))
    else:
        cyc_net_e8 = net_e8
    cyc_net_usd = _f(p["cycle_realized_net_usd"]) if p.get("cycle_realized_net_usd") is not None else (cyc_net_e8 / E8_F)
    cyc_mtm_pct = round(_f(p["cycle_mtm_pct"]), 4) if p.get("cycle_mtm_pct") is not None else mtm_pct_w0
    cyc_trades = _i(p["cycle_trades_closed"]) if p.get("cycle_trades_closed") is not None else trades_closed
    cyc_wr_pct = round(_f(p["cycle_win_rate_pct"]), 1) if p.get("cycle_win_rate_pct") is not None else wr_pct_r
    cyc_liqs = _i(p["cycle_liquidations"]) if p.get("cycle_liquidations") is not None else liqs
    cyc_a24 = _i(p["cycle_a24_vetoes"]) if p.get("cycle_a24_vetoes") is not None else ss
    cyc_dd = _i(p["cycle_dd_vetoes"]) if p.get("cycle_dd_vetoes") is not None else dd
    return {
        "arm": arm, "tier": tier, "short": short, "vault_dir": str(p.get("vault_dir") or vd_cfg), "w0_usd": float(w0_usd), "w0_e8": w0_e8,
        "w_op_e8": w_op_e8, "w_op_usd": w_op_usd, "op_wallet_e8": op_e8, "op_wallet_usd": op_usd, "upnl_e8": up_e8, "upnl_usd": up_usd,
        "vault_locked_e8": vl_e8, "vault_locked_usd": vl_usd, "e_total_mtm_e8": eq_e8, "e_total_mtm_usd": eq_usd, "equity_mtm_usd": eq_usd,
        "e_mtm_pct_w0": mtm_pct_w0, "upnl_pct_cap": round(upnl_pct_cap, 4),
        "realized_net_e8": net_e8, "realized_net_usd": net_usd, "trades_closed": trades_closed, "win_rate_pct": wr_pct_r,
        "active_slots": act_slots, "active_longs": act_l, "active_shorts": act_s, "liquidations": liqs,
        "max_abs_drift_e8": _i(p.get("max_abs_drift_e8")), "cycle_variant": cvar, "cycle_state": cstate,
        "cycle_elapsed_h": round(_f(_pick(p, cf, "cycle_elapsed_h")), 4), "cycle_op_gain_usd": round(_usd(p, cf, "cycle_op_gain_usd", "cycle_op_gain_e8"), 4),
        "liq_debt_usd": round(_usd(p, cf, "liq_debt_usd", "liq_debt_e8"), 4), "debt_paid_usd": round(_usd(p, cf, "debt_paid_usd", "debt_paid_e8"), 4),
        "babies_spared": _i(_pick(p, cf, "babies_spared")), "ratio_pct": round(_f(_pick(p, cf, "ratio_pct")), 2), "theta_pct": round(_f(_pick(p, cf, "theta_pct")), 2),
        "cycles_completed": _i(_pick(p, cf, "cycles_completed")), "target_bps": tbps, "target_pct": round(tbps / 100.0, 2) if tbps > 0 else 0.0,
        "cycle_start_w_op_e8": cs_e8, "cycle_start_w_op_usd": cs_usd,
        "cycle_realized_net_e8": cyc_net_e8, "cycle_realized_net_usd": cyc_net_usd,
        "cycle_mtm_pct": cyc_mtm_pct, "cycle_trades_closed": cyc_trades, "cycle_win_rate_pct": cyc_wr_pct,
        "cycle_liquidations": cyc_liqs, "cycle_a24_vetoes": cyc_a24, "cycle_dd_vetoes": cyc_dd,
        "realizable_equity_usd": round(_usd(p, cf, "realizable_equity_usd", "realizable_equity_e8", op_usd + up_usd), 4),
        "closed_positions": _i(_pick(p, cf, "closed_positions")), "vol_cap_vetoes": vc, "storm_shield_vetoes": ss, "dir_drift_vetoes": dd,
        "vetoes": {**{str(k): _i(v) for k, v in vb.items()}, "vol_cap": vc, "storm_shield": ss, "dir_drift": dd}, "is_fortress": is_fort, "is_target": is_tgt,
        "is_target01": is_tgt01, "is_manual": is_man, "uses_storm_shield": uses_storm_shield_any(arm), "uses_dir_drift": uses_dir_drift_any(arm), "arm_badge": arm_badge_any(arm),
        "manual_reserve_e8": mr_e8, "manual_reserve_usd": round(mr_usd, 4), "manual_win_mod5": mw_mod5,
        "open_positions": open_pos,
    }


def _normalize_matrix_payload(raw: dict[str, Any], *, live_source: str, live_seq: int, live_age_ms: int | None, manual_enabled: bool) -> dict[str, Any]:
    fb_open_by_key: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for op in raw.get("open_positions") or ():
        if isinstance(op, dict):
            oa, ot = str(op.get("arm") or "").strip(), norm_tier_or_empty(op.get("tier"))
            if oa and ot:
                fb_open_by_key.setdefault((oa, ot), []).append(op)
    ports = [np for r in (raw.get("portfolios") or ()) if isinstance(r, dict) and (np := _normalize_portfolio(r, fb_open_by_key)) is not None]
    raw_arms = {str(a) for a in (raw.get("active_arms") or ()) if a}
    active_arms = sort_arms_canonical(raw_arms or ({p["arm"] for p in ports} or set(_ACTIVE_ORDER)), _ACTIVE_ORDER)
    arm_rank = {a: idx for idx, a in enumerate(active_arms)}
    raw_tiers = {t for x in (raw.get("active_tiers") or ()) if (t := norm_tier_or_empty(x))}
    active_tiers = [t for t, _, _ in V4_TIERS if t in (raw_tiers or ({p["tier"] for p in ports} or set(V4_DEFAULT_TIERS)))] or list(V4_DEFAULT_TIERS)
    ports.sort(key=lambda p: (arm_rank.get(p["arm"], 999), _TIER_RANK.get(p["tier"], 99)))
    meta_in = {str(m["arm"]): {k: v for k, v in m.items() if k != "symbols"} for m in (raw.get("arms_meta") or ()) if isinstance(m, dict) and m.get("arm")}
    arms_meta = [
        meta_in[a] if a in meta_in else {
            "arm": a, "vault_dir": m[0], "short": m[1], "label": m[2], "treasury_enabled": m[3], "universe_name": m[4], "cycle_variant": m[5],
            "is_fortress": is_fortress_any(a), "is_target": is_target_any(a), "is_target01": is_target01_any(a), "is_manual": is_manual_any(a), "uses_storm_shield": uses_storm_shield_any(a),
            "uses_dir_drift": uses_dir_drift_any(a), "target_bps_by_tier": TARGET_BPS_BY_ARM.get(a, {}), "arm_badge": arm_badge_any(a),
        } for a in active_arms for m in ((ARM_META[a] if a in ARM_META else synth_arm_meta(a, "")),)
    ]
    ts_ns, wall_ms = _i(raw.get("ts_ns")), (_i(raw["wall_ts_ms"]) if raw.get("wall_ts_ms") is not None else None)
    utc_now = str(raw.get("utc_now") or datetime.fromtimestamp(wall_ms / 1000.0 if wall_ms else (ts_ns / 1e9 if ts_ns > 0 else time.time()), tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"))
    pseq, tgt_h, el_h = _i(raw.get("pulse_seq")), _f(raw.get("target_h"), 0.0), round(_f(raw.get("elapsed_h")), 2)
    prog = round(_f(raw["progress_pct"]), 1) if raw.get("progress_pct") is not None else 0.0
    uptime_secs = _i(raw.get("uptime_secs"), int(max(0.0, round(_f(raw.get("elapsed_h")) * 3600.0))))
    unlimited_rt = bool(raw.get("unlimited_runtime", True))
    drain_on = bool(raw.get("global_drain_mode", False))
    total_open = _i(raw.get("total_open_positions"), sum(p["active_slots"] for p in ports))
    cycle_totals = compute_cycle_totals(ports, raw.get("cycle_totals"))
    m_cum, t_crit = _i(raw.get("m_cum") or raw.get("m_cum_ref"), M_CUM_V4), _f(raw.get("t_crit") or raw.get("t_crit_ref"), T_CRIT_V4)
    return {
        "live_source": live_source, "live_seq": live_seq, "live_age_ms": live_age_ms, "manual_enabled": bool(manual_enabled), "status": str(raw.get("status") or ("PULSE" if live_source == "ram_1hz" else "WAITING")),
        "run_id": str(raw.get("run_id") or "-"), "classification": str(raw.get("classification") or CLASSIFICATION), "m_cum": m_cum, "m_cum_ref": _i(raw.get("m_cum_ref"), m_cum),
        "t_crit": t_crit, "t_crit_ref": _f(raw.get("t_crit_ref"), t_crit), "utc_now": utc_now, "pulse_seq": pseq, "pulses": _i(raw.get("pulses"), pseq) if raw.get("pulses") is not None else pseq,
        "ts_ns": ts_ns, "wall_ts_ms": wall_ms, "elapsed_h": el_h, "target_h": tgt_h, "progress_pct": prog,
        "uptime_secs": uptime_secs, "unlimited_runtime": unlimited_rt, "global_drain_mode": drain_on,
        "total_open_positions": total_open, "cycle_totals": cycle_totals, "events_processed": _i(raw.get("events_processed")),
        "global_max_abs_drift_e8": max([_i(raw.get("global_max_abs_drift_e8"))] + [abs(p["max_abs_drift_e8"]) for p in ports]), "active_arms": active_arms, "active_tiers": active_tiers,
        "matrix_dims": {"arms": len(active_arms), "tiers": len(active_tiers), "portfolios": len(active_arms) * len(active_tiers)}, "arms_meta": arms_meta,
        "tiers_meta": [{"tier": t, "label": _TIER_MAP[t][0], "w0_usd": float(_TIER_MAP[t][1]), "w0_e8": _TIER_MAP[t][1] * E8} for t in active_tiers], "portfolios": ports,
    }


def project_status_to_matrix(status_payload: dict[str, Any], *, manual_enabled: bool = False) -> dict[str, Any]:
    """Project full /api/status payload into lean /api/matrix schema without mutating input."""
    return _normalize_matrix_payload(status_payload, live_source="vault_fallback", live_seq=0, live_age_ms=None, manual_enabled=manual_enabled)


class LiveMatrixReader:
    """Stat-cached reader for 1 Hz RAM live_matrix.json with strict staleness & EOF fallback."""

    def __init__(self, live_matrix_path: Path | None, vault_dir: Path | None = None, max_age_secs: float = 15.0) -> None:
        self.live_matrix_path, self.vault_dir = (Path(live_matrix_path) if live_matrix_path else None), (Path(vault_dir) if vault_dir else None)
        self.max_age_secs, self._lock, self._sig, self._cached, self.parse_count = max(0.0, _f(max_age_secs, 15.0)), threading.Lock(), None, None, 0

    def read_normalized(self, *, manual_enabled: bool = False) -> dict[str, Any] | None:
        if self.live_matrix_path is None or (self.vault_dir is not None and (self.vault_dir / "summary_all.json").is_file()):
            return None
        try:
            st = self.live_matrix_path.stat()
        except OSError:
            return None
        if not stat.S_ISREG(st.st_mode) or (age_s := max(0.0, time.time() - st.st_mtime)) > self.max_age_secs:
            return None
        sig, age_ms = (st.st_mtime_ns, st.st_size), int(round(age_s * 1000.0))
        with self._lock:
            if sig == self._sig and self._cached is not None:
                return {**self._cached, "live_age_ms": age_ms, "manual_enabled": bool(manual_enabled)}
            try:
                raw = json.loads(self.live_matrix_path.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, json.JSONDecodeError):
                return None
            self.parse_count += 1
            if not isinstance(raw, dict) or str(raw.get("status") or "").upper() == "FINAL_SUMMARY" or not isinstance(raw.get("portfolios"), list) or not raw["portfolios"]:
                self._sig, self._cached = None, None
                return None
            lseq = _i(raw.get("live_seq") if raw.get("live_seq") is not None else raw.get("pulse_seq"))
            norm = _normalize_matrix_payload(raw, live_source="ram_1hz", live_seq=lseq, live_age_ms=age_ms, manual_enabled=manual_enabled)
            self._sig, self._cached = (sig, norm) if norm["portfolios"] else (None, None)
            return dict(norm) if norm["portfolios"] else None
