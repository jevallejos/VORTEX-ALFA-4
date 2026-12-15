"""Forensic liquidation autopsy & V4.2 slot-veto opportunity analysis (Offline/Read-Only)."""

from __future__ import annotations

import bisect
from collections import Counter
import math
import pathlib
import sys
from typing import Any

_LAB_DIR = pathlib.Path(__file__).resolve().parent
_RESEARCH_DIR = _LAB_DIR.parent
if str(_RESEARCH_DIR) not in sys.path:
    sys.path.insert(0, str(_RESEARCH_DIR))

import lab_v42_v3_fortress_lab2 as lab2  # noqa: E402
from lab_f3_deadzone import BLIND_KEY, CUT_ORDER, VOLCAP_B1_BPS  # noqa: E402

BENCH_ARM = "C0_V1_HYPER"
TEST_ARM_ORDER: tuple[str, ...] = (
    "C1_F3_LIVE_A24", "F3_VC80", "F3_VC90", "F3_POSTVC_40", "F3_POSTVC_50", "F3_DUAL_30M", "F3_DUAL_60M",
)
SIGMA_BIN_ORDER: tuple[str, ...] = ("<=40", "40-60", "60-72", "72-90", "90-120", ">120")
CATEGORY_ORDER: tuple[str, ...] = ("CALM_SWAN", "HOT_ENTRY", "POST_VOLCAP", "MID_40_60")
CUT_BUCKET_ORDER: tuple[str, ...] = CUT_ORDER + (BLIND_KEY,)
ALL_BUCKETS: tuple[str, ...] = ("TOTAL",) + CATEGORY_ORDER + CUT_BUCKET_ORDER + ("COHORTE_A", "COHORTE_B")
V42_MAIN_ARMS_DIR: tuple[str, str] = ("M1_FortressV3", "M4_FortressV3")
V42_MAIN_ARMS_ENUM: tuple[str, str] = ("M1FortressV3", "M4FortressV3")
V42_ARM_NORM: dict[str, str] = {"M1FortressV3": "M1_FortressV3", "M4FortressV3": "M4_FortressV3"}
MFE_TARGET_BPS, MAE_STOP_BPS = 14.0, -100.0


def _finite(val: Any, default: float = 0.0) -> float:
    try:
        x = float(val)
    except (TypeError, ValueError):
        return float(default)
    return x if math.isfinite(x) else float(default)


def _sigma_bin(sigma_bps: float) -> str:
    if not math.isfinite(sigma_bps) or sigma_bps > VOLCAP_B1_BPS:
        return ">120"
    for lim, lbl in ((40.0, "<=40"), (60.0, "40-60"), (72.0, "60-72"), (90.0, "72-90")):
        if sigma_bps <= lim:
            return lbl
    return "90-120"


def _resolve_side_sign(ev: dict[str, Any]) -> int:
    s = str(ev.get("side") or "").strip().lower()
    if s in ("long", "short"):
        return 1 if s == "long" else -1
    return lab2._side_sign(ev)


def _resolve_entry_mid_e8(ev: dict[str, Any], mkt_idx: Any, sym: str, ts_ns: int) -> int:
    for key in ("mid_e8", "entry_mid_e8", "entry_px_e8", "mark_px_e8", "price_e8", "ref_px_e8"):
        raw = ev.get(key)
        if raw is not None and not isinstance(raw, bool) and int(raw) > 0:
            return int(raw)
    if mkt_idx is None or not sym:
        return 0
    bar = mkt_idx.bar_at_or_before(sym, ts_ns)
    if bar is not None and int(bar.mid_e8) > 0:
        return int(bar.mid_e8)
    bars, ts_list = getattr(mkt_idx, "by_symbol", {}).get(sym, ()), getattr(mkt_idx, "ts_by_symbol", {}).get(sym, ())
    for b in reversed(bars[:bisect.bisect_right(ts_list, ts_ns)]):
        if int(b.mid_e8) > 0:
            return int(b.mid_e8)
    return 0


def _forward_excursion_bps(ev: dict[str, Any], mkt_idx: Any, win30_ns: int) -> tuple[float, float] | None:
    sym, ts_ns = str(ev.get("symbol", "")), int(ev.get("ts_ns") or 0)
    epx = _resolve_entry_mid_e8(ev, mkt_idx, sym, ts_ns)
    if epx <= 0 or mkt_idx is None or not sym:
        return None
    valid_hl = [
        (int(b.high_mid_e8) or int(b.mid_e8), int(b.low_mid_e8) or int(b.mid_e8))
        for b in mkt_idx.slice_window(sym, ts_ns + 1, ts_ns + win30_ns)
        if (int(b.high_mid_e8) > 0 or int(b.mid_e8) > 0) and (int(b.low_mid_e8) > 0 or int(b.mid_e8) > 0)
    ]
    if not valid_hl:
        return None
    max_hi, min_lo, scale = max(h for h, _ in valid_hl), min(lo for _, lo in valid_hl), 10_000.0 / float(epx)
    if _resolve_side_sign(ev) > 0:
        return float(max_hi - epx) * scale, float(min_lo - epx) * scale
    return float(epx - min_lo) * scale, float(epx - max_hi) * scale


def _new_bucket() -> dict[str, Any]:
    return {"total": 0, "caught": 0, "evaded_sim": 0, "missed": 0, "saved_usd": 0.0, "evaded_saved_usd": 0.0, "c0_loss_usd": 0.0}


def _acc_bucket(b: dict[str, Any], out: dict[str, Any], c0_loss_usd: float) -> None:
    b["total"] += 1
    b["c0_loss_usd"] += c0_loss_usd
    b[out["status"].lower()] += 1
    b["saved_usd"] += float(out["saved_usd"])
    b["evaded_saved_usd"] += float(out["evaded_saved_usd"])


def _finalize_bucket(b: dict[str, Any]) -> dict[str, Any]:
    tot, caught, evaded = int(b["total"]), int(b["caught"]), int(b["evaded_sim"])
    return {
        "total": tot, "caught": caught, "evaded_sim": evaded, "missed": int(b["missed"]),
        "saved_usd": float(b["saved_usd"]), "evaded_saved_usd": float(b["evaded_saved_usd"]),
        "saved_usd_incl_evaded": float(b["saved_usd"]) + float(b["evaded_saved_usd"]),
        "c0_loss_usd": float(b["c0_loss_usd"]),
        "capture_rate": (float(caught) / float(tot)) if tot > 0 else 0.0,
        "avoided_rate": (float(caught + evaded) / float(tot)) if tot > 0 else 0.0,
    }


def _get_vetoed_map(eval_res: dict[str, Any], arm_name: str, ck: str) -> dict[str, dict[str, Any]]:
    raw = (eval_res.get("veto_details") or {}).get((arm_name, ck))
    if isinstance(raw, dict):
        return raw
    tel = ((eval_res.get("shield_telemetry") or {}).get(arm_name) or {}).get(ck)
    if isinstance(tel, dict) and isinstance(tel.get("vetoed_by_uid"), dict):
        return tel["vetoed_by_uid"]
    fb = (eval_res.get("shield_vetoes") or {}).get((arm_name, ck))
    return fb.get("vetoed_by_uid", fb) if isinstance(fb, dict) else {}


def _get_sim_recs(sim_cache: dict[Any, Any], arm_name: str, friction: str, ck: str) -> list[dict[str, Any]]:
    nested = sim_cache.get((arm_name, "fixed_clip", friction))
    if isinstance(nested, dict) and ck in nested:
        return list(nested[ck].get("recs", ()))
    flat = sim_cache.get((arm_name, "fixed_clip", friction, ck))
    return list(flat.get("recs", ())) if isinstance(flat, dict) else []


def _classify_arm_outcome(vinfo: dict[str, Any] | None, sim_r: dict[str, Any] | None, c0_net_usd: float) -> dict[str, Any]:
    if vinfo is not None:
        return {
            "status": "CAUGHT", "layer": str(vinfo.get("layer", "UNKNOWN")),
            "a24_blocked": bool(vinfo.get("a24_blocked", False)), "extra_blocked": bool(vinfo.get("extra_blocked", False)),
            "obs_ts_ns": int(vinfo["obs_ts_ns"]) if vinfo.get("obs_ts_ns") is not None else None,
            "sim_kind": "VETOED", "sim_net_usd": 0.0, "saved_usd": -c0_net_usd, "evaded_saved_usd": 0.0,
        }
    sim_kind = str(sim_r.get("kind", "")) if sim_r is not None else "MISSING"
    s_net = float(lab2._e8_val(sim_r, "net_e8", "net_usd")) / float(lab2.E8) if sim_r is not None else c0_net_usd
    is_evaded = sim_r is not None and sim_kind != "IsolatedLiquidation"
    return {
        "status": "EVADED_SIM" if is_evaded else "MISSED", "layer": None,
        "a24_blocked": False, "extra_blocked": False, "obs_ts_ns": None, "sim_kind": sim_kind,
        "sim_net_usd": s_net, "saved_usd": 0.0, "evaded_saved_usd": (s_net - c0_net_usd) if is_evaded else 0.0,
    }


def analyze_v42_slot_veto_opportunity(v42_vault: dict[str, Any]) -> dict[str, Any]:
    """Analyze V4.2 slot_veto_signal frequency, 30m post-veto MFE/MAE proxy, and slot pressure."""
    veto_events = [e for e in v42_vault.get("slot_veto_events", ()) if str(e.get("event_type", "slot_veto_signal")) == "slot_veto_signal"]
    mkt_idx, seal_ts, win30_ns = v42_vault.get("market_index"), int(v42_vault.get("seal_ts") or 0), 30 * lab2.NS_PER_MIN
    by_arm, by_tier, by_veto_kind = Counter(), Counter(), Counter()
    by_sigma_bin = {k: 0 for k in SIGMA_BIN_ORDER}
    bin_exc = {k: {"evaluated": 0, "mfe_ge_14": 0, "mae_le_neg100": 0} for k in SIGMA_BIN_ORDER}
    mfe_vals: list[float] = []
    mae_vals: list[float] = []
    n_eval = n_uneval = n_full_30m = mfe_ge_14 = mae_le_neg100 = both_hits = mfe_only = 0

    for ev in veto_events:
        arm = V42_ARM_NORM.get(str(ev.get("arm", "UNKNOWN")), str(ev.get("arm", "UNKNOWN")))
        sbin = _sigma_bin(float(ev["sigma_60s_bps"]) if ev.get("sigma_60s_bps") is not None else 0.0)
        by_arm[arm] += 1
        by_tier[str(ev.get("tier", "UNKNOWN"))] += 1
        by_veto_kind[str(ev.get("veto_kind") or ev.get("reason") or ev.get("kind") or "UNKNOWN")] += 1
        by_sigma_bin[sbin] += 1
        exc = _forward_excursion_bps(ev, mkt_idx, win30_ns)
        if exc is None:
            n_uneval += 1
            continue
        mfe_bps, mae_bps = exc
        n_eval += 1
        n_full_30m += int(seal_ts <= 0 or (int(ev.get("ts_ns") or 0) + win30_ns) <= seal_ts)
        mfe_vals.append(mfe_bps)
        mae_vals.append(mae_bps)
        hit_mfe, hit_mae = mfe_bps >= MFE_TARGET_BPS, mae_bps <= MAE_STOP_BPS
        bin_exc[sbin]["evaluated"] += 1
        bin_exc[sbin]["mfe_ge_14"] += int(hit_mfe)
        bin_exc[sbin]["mae_le_neg100"] += int(hit_mae)
        mfe_ge_14 += int(hit_mfe)
        mae_le_neg100 += int(hit_mae)
        both_hits += int(hit_mfe and hit_mae)
        mfe_only += int(hit_mfe and not hit_mae)

    arms_trades, open_pos = v42_vault.get("arms_trades", {}), v42_vault.get("open_positions", ())
    entries_by_arm = {
        ad: len([t for t in arms_trades.get(ad, ()) if t.get("exit_reason") != "EndOfStreamMtm"]) + len([o for o in open_pos if o.get("arm") == ae])
        for ad, ae in zip(V42_MAIN_ARMS_DIR, V42_MAIN_ARMS_ENUM)
    }
    n_entries_v42, n_vetoes = sum(entries_by_arm.values()), len(veto_events)
    p_slot_pressure = float(n_vetoes) / float(n_vetoes + n_entries_v42) if (n_vetoes + n_entries_v42) > 0 else 0.0
    arm_pressure = {a: (float(by_arm[a]) / float(by_arm[a] + entries_by_arm[a]) if (by_arm[a] + entries_by_arm[a]) > 0 else 0.0) for a in V42_MAIN_ARMS_DIR}
    return {
        "epistemic_tag": "[BOUNDED_OHLC_1M_PROXY]", "n_vetoes": n_vetoes, "n_entries_v42": n_entries_v42,
        "p_slot_pressure": p_slot_pressure, "entries_by_arm": entries_by_arm, "p_slot_pressure_by_arm": arm_pressure,
        "by_arm": dict(sorted(by_arm.items())), "by_tier": dict(sorted(by_tier.items())),
        "by_veto_kind": dict(sorted(by_veto_kind.items())), "by_sigma_60s_bin": by_sigma_bin,
        "forward_30m_proxy": {
            "n_evaluated": n_eval, "n_unevaluated": n_uneval, "n_full_30m_window": n_full_30m,
            "mfe_target_bps": MFE_TARGET_BPS, "mae_stop_bps": MAE_STOP_BPS,
            "mfe_ge_14_count": mfe_ge_14, "mfe_ge_14_rate": (float(mfe_ge_14) / float(n_eval)) if n_eval > 0 else 0.0,
            "mae_le_neg100_count": mae_le_neg100, "mae_le_neg100_rate": (float(mae_le_neg100) / float(n_eval)) if n_eval > 0 else 0.0,
            "both_mfe_and_mae_count": both_hits, "mfe_only_no_mae_count": mfe_only,
            "mfe_p50_bps": _finite(lab2.median_exact(mfe_vals)), "mfe_p90_bps": _finite(lab2.percentile_exact(mfe_vals, 90.0)),
            "mae_p10_bps": _finite(lab2.percentile_exact(mae_vals, 10.0)), "mae_p50_bps": _finite(lab2.median_exact(mae_vals)),
            "by_sigma_60s_bin": bin_exc,
        },
    }


def _causal_liq_record(r: dict[str, Any], ck: str, cut_d: dict[str, Any], t_lab3_cut_ns: int) -> dict[str, Any]:
    win15_ns, win60_ns = 15 * lab2.NS_PER_MIN, 60 * lab2.NS_PER_MIN
    sym, sig_ts, close_ts = str(r["symbol"]), int(r["signal_ts_ns"]), int(r["close_ts_ns"])
    fill_ts = int(r.get("first_fill_ts_ns", sig_ts))
    raw_sig60 = r.get("sig60_entry")
    sig60_ok = raw_sig60 is not None and math.isfinite(float(raw_sig60))
    entry_sig60 = float(raw_sig60) if sig60_ok else 0.0
    hold_min = _finite(r.get("hold_min", (close_ts - fill_ts) / 60e9), 0.0)
    net_e8 = lab2._e8_val(r, "net_e8", "net_usd")
    net_usd = float(net_e8) / float(lab2.E8)

    sym_ser, sym_ts, b_ts = cut_d.get("series", {}).get(sym, ()), cut_d.get("ts_keys", {}).get(sym, ()), cut_d.get("breach_ts_by_sym", {}).get(sym, ())
    i_sig, b_sig = bisect.bisect_left(sym_ts, sig_ts), bisect.bisect_left(b_ts, sig_ts)
    max_pre15 = max((_finite(p.get("sig60"), 0.0) for p in sym_ser[bisect.bisect_left(sym_ts, sig_ts - win15_ns):i_sig]), default=0.0)
    max_pre60 = max((_finite(p.get("sig60"), 0.0) for p in sym_ser[bisect.bisect_left(sym_ts, sig_ts - win60_ns):i_sig]), default=0.0)
    has_pre15_br = bisect.bisect_left(b_ts, sig_ts - win15_ns) < b_sig
    has_pre60_br = bisect.bisect_left(b_ts, sig_ts - win60_ns) < b_sig
    _, prior_p = lab2.lookup_prior(sym_ser, sym_ts, sig_ts)

    return {
        "cut_key": ck, "uid": str(r["uid"]), "trade_id": r.get("trade_id"),
        "arm": str(r.get("arm", "")), "tier": str(r.get("tier", "")), "symbol": sym, "side": str(r.get("side", "")),
        "signal_ts_ns": sig_ts, "first_fill_ts_ns": fill_ts, "close_ts_ns": close_ts,
        "sig_ts_utc": lab2.ts_utc(sig_ts), "close_ts_utc": lab2.ts_utc(close_ts),
        "hold_min": hold_min, "entry_sig60": entry_sig60 if sig60_ok else None,
        "net_e8": net_e8, "net_usd": net_usd, "loss_usd": -net_usd,
        "max_pre15m_pulse_sig60": max_pre15, "has_pre15m_volcap_breach": has_pre15_br,
        "max_pre60m_pulse_sig60": max_pre60, "has_pre60m_volcap_breach": has_pre60_br,
        "prior_sig4h_med": _finite(prior_p.get("sig4h_med"), 0.0), "prior_sig2h_med": _finite(prior_p.get("sig2h_med"), 0.0),
        "is_calm_swan": sig60_ok and entry_sig60 <= 40.0 and max_pre15 <= 60.0 and not has_pre15_br,
        "is_hot_entry": sig60_ok and 60.0 < entry_sig60 <= VOLCAP_B1_BPS,
        "is_mid_40_60": sig60_ok and 40.0 < entry_sig60 <= 60.0,
        "is_post_volcap": (max_pre60 > VOLCAP_B1_BPS) or has_pre60_br,
        "v42_cohort": "COHORTE_A" if (ck == "V42_4H" and hold_min >= 45.0) else ("COHORTE_B" if ck == "V42_4H" else None),
        "is_blind_8h": (ck == "V42_4H") or (ck == "V41_EOF_42H" and close_ts > t_lab3_cut_ns),
    }


def build_liquidation_autopsy(ds: dict[str, Any], eval_res: dict[str, Any]) -> dict[str, Any]:
    """Build causal liquidation autopsy for canonical C0 IsolatedLiquidations across F3 arms."""
    primary_friction = str(eval_res["meta"]["primary_friction"])
    sim_cache, veto_details = eval_res["sim_cache"], eval_res.get("veto_details") or {}
    shield_tel = eval_res.get("shield_telemetry") or {}
    t_lab3_cut_ns, cuts = int(ds["t_lab3_cut_ns"]), ds["cuts"]
    cut_keys = [ck for ck in CUT_ORDER if ck in cuts]
    arms_eval = [anm for anm in TEST_ARM_ORDER if any((anm, "fixed_clip", primary_friction) in sim_cache or (anm, "fixed_clip", primary_friction, ck) in sim_cache or (anm, ck) in veto_details or anm in shield_tel for ck in cut_keys)]
    raw_pre = {ck: sum(1 for r in cuts[ck].get("base_main", ()) if str(r.get("kind", "")) == "IsolatedLiquidation") for ck in cut_keys}
    c0_by_cut = {ck: [r for r in _get_sim_recs(sim_cache, BENCH_ARM, primary_friction, ck) if str(r.get("kind", "")) == "IsolatedLiquidation"] for ck in cut_keys}
    sim_by_uid = {(anm, ck): {str(r["uid"]): r for r in _get_sim_recs(sim_cache, anm, primary_friction, ck)} for ck in cut_keys for anm in arms_eval}
    arm_buckets = {anm: {bk: _new_bucket() for bk in ALL_BUCKETS} for anm in arms_eval}
    arm_layers: dict[str, Counter[str]] = {anm: Counter() for anm in arms_eval}
    c0_counts = {bk: {"count": 0, "loss_usd": 0.0} for bk in ALL_BUCKETS}
    v42_a_uids, v42_b_uids, rows = [], [], []
    for ck in cut_keys:
        for r in c0_by_cut[ck]:
            row = _causal_liq_record(r, ck, cuts[ck], t_lab3_cut_ns)
            uid, c0_loss, net_usd = row["uid"], float(row["loss_usd"]), float(row["net_usd"])
            row_bks = ["TOTAL", ck] + [bk for fk, bk in (("is_calm_swan", "CALM_SWAN"), ("is_hot_entry", "HOT_ENTRY"), ("is_post_volcap", "POST_VOLCAP"), ("is_mid_40_60", "MID_40_60"), ("is_blind_8h", BLIND_KEY)) if row[fk]]
            if row["v42_cohort"]:
                row_bks.append(row["v42_cohort"])
                (v42_a_uids if row["v42_cohort"] == "COHORTE_A" else v42_b_uids).append(uid)
            for bk in row_bks:
                c0_counts[bk]["count"] += 1
                c0_counts[bk]["loss_usd"] += c0_loss
            arm_outcomes: dict[str, dict[str, Any]] = {}
            for anm in arms_eval:
                out = _classify_arm_outcome(_get_vetoed_map(eval_res, anm, ck).get(uid), sim_by_uid[(anm, ck)].get(uid), net_usd)
                arm_outcomes[anm] = out
                if out["status"] == "CAUGHT":
                    arm_layers[anm][str(out["layer"])] += 1
                for bk in row_bks:
                    _acc_bucket(arm_buckets[anm][bk], out, c0_loss)
            row["arm_outcomes"] = arm_outcomes
            rows.append(row)
    rows.sort(key=lambda x: ({ck: i for i, ck in enumerate(CUT_ORDER)}.get(x["cut_key"], 99), x["close_ts_ns"], x["arm"], x["tier"], x["uid"]))
    capture_matrix = {
        anm: {
            **(lambda tot: {
                "caught_total": tot["caught"], "evaded_sim_total": tot["evaded_sim"], "missed_total": tot["missed"],
                "total_c0_liqs": tot["total"], "saved_usd_total": tot["saved_usd"],
                "evaded_saved_usd_total": tot["evaded_saved_usd"], "saved_usd_incl_evaded": tot["saved_usd_incl_evaded"],
                "c0_loss_usd_total": tot["c0_loss_usd"], "capture_rate": tot["capture_rate"],
            })(_finalize_bucket(arm_buckets[anm]["TOTAL"])),
            "caught_by_layer": dict(sorted(arm_layers[anm].items())),
            "by_category": {c: _finalize_bucket(arm_buckets[anm][c]) for c in CATEGORY_ORDER},
            "by_cut": {c: _finalize_bucket(arm_buckets[anm][c]) for c in CUT_BUCKET_ORDER},
            "v42_cohorte_a": _finalize_bucket(arm_buckets[anm]["COHORTE_A"]),
            "v42_cohorte_b": _finalize_bucket(arm_buckets[anm]["COHORTE_B"]),
        }
        for anm in arms_eval
    }

    c0_post = {ck: len(c0_by_cut[ck]) for ck in cut_keys}
    hyper_prev = {ck: raw_pre[ck] - c0_post[ck] for ck in cut_keys}
    return {
        "primary_friction": primary_friction, "bench_arm": BENCH_ARM, "arms_evaluated": arms_eval,
        "raw_liqs_pre_hyper": {**raw_pre, "TOTAL": sum(raw_pre.values())},
        "c0_liqs_post_hyper": {**c0_post, "TOTAL": sum(c0_post.values())},
        "hyper1200_prevented": {**hyper_prev, "TOTAL": sum(hyper_prev.values())},
        "total_c0_liqs": len(rows), "total_c0_liq_loss_usd": sum(row["loss_usd"] for row in rows),
        "c0_by_category": {c: c0_counts[c] for c in CATEGORY_ORDER},
        "c0_by_cut": {c: c0_counts[c] for c in CUT_BUCKET_ORDER},
        "v42_cohorte_a_uids": v42_a_uids, "v42_cohorte_b_uids": v42_b_uids,
        "capture_matrix": capture_matrix, "liquidation_rows": rows,
    }
