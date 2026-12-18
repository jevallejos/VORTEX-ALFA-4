"""Lab 1A: StormShield A2.4 live parity, A24_STREAK_60M, and directional drift E8 simulator."""

from __future__ import annotations

import bisect
from collections import deque
import math
from pathlib import Path
import sys
from typing import Any

try:
    from . import common_antiliq as _ca
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import common_antiliq as _ca

VARIANTS_1A: tuple[str, ...] = ("BASE_A24_LIVE",) + _ca.CLOSED_VARIANT_CATALOG["1A"]
A24_SIM_VARIANTS: tuple[str, ...] = ("BASE_A24_LIVE", "A24_STREAK_60M")
EPISTEMIC_TAGS_1A: list[str] = ["[EMPIRICAL_VETO_PARITY]", "[EMPIRICAL_REAL_72H]", "[COUNTERFACTUAL_ANTILIQ_E8]"]
FROZEN_PARAMS_1A: dict[str, dict[str, Any]] = {
    "BASE_A24_LIVE": {"rule_id": "BASE_A24_LIVE", "family": "1A", "arm_med4h_bps": 72.0, "release_med2h_bps": 40.0,
                      "window_4h_bars": 240, "window_2h_bars": 120, "min_warmup_bars": 120, "release_streak_bars": 1},
    "A24_STREAK_60M": {"rule_id": "A24_STREAK_60M", "family": "1A", "arm_med4h_bps": 72.0, "release_med2h_bps": 40.0,
                       "window_4h_bars": 240, "window_2h_bars": 120, "min_warmup_bars": 120, "release_streak_bars": 60},
    "SYM_DIR_DRIFT_6H_600": {"rule_id": "SYM_DIR_DRIFT_6H_600", "family": "1A", "lookback_bars": 360, "thresh_bps": 600,
                             "min_valid_bars": 360, "direction_policy": "block_short_on_rally_long_on_dump"},
}


def _op_sort_key(p: dict[str, Any]) -> tuple[int, str, str, str, str, int]:
    """Canonical deterministic sort key for open_positions."""
    return (int(p["entry_ts_ns"]), str(p["arm"]), str(p["tier"]), str(p["symbol"]), str(p["side"]), int(p["entry_px_e8"]))


def _sorted_median_f64(sorted_vals: list[float]) -> float:
    """Compute exact window_median_f64 over a pre-sorted f32-rounded list."""
    n = len(sorted_vals)
    if n == 0: return 0.0
    if n & 1: return float(sorted_vals[n >> 1])
    return 0.5 * (float(sorted_vals[(n >> 1) - 1]) + float(sorted_vals[n >> 1]))


def simulate_a24_series(
    sigma_series: list[float], variant: str = "BASE_A24_LIVE", arm_th: float = 72.0, rel_th: float = 40.0,
) -> list[bool]:
    """Simulate StormShieldTracker 1:1 (f32 ring, 240/120 windows, n4>=120) for A2.4."""
    if variant not in A24_SIM_VARIANTS:
        raise ValueError(f"Unknown A24 simulator variant: {variant!r}")
    q4: deque[float] = deque()
    q2: deque[float] = deque()
    s4: list[float] = []
    s2: list[float] = []
    active, streak = False, 0
    out: list[bool] = []
    for raw in sigma_series:
        v = float(raw)
        if not math.isfinite(v) or v < 0.0:
            out.append(active); continue
        try:
            val = _ca.f32_round(v)
        except OverflowError:
            out.append(active); continue
        if not math.isfinite(val):
            out.append(active); continue
        if len(q4) == 240:
            del s4[bisect.bisect_left(s4, q4.popleft())]
        q4.append(val); bisect.insort(s4, val)
        if len(q2) == 120:
            del s2[bisect.bisect_left(s2, q2.popleft())]
        q2.append(val); bisect.insort(s2, val)
        n4, med4, med2 = len(s4), _sorted_median_f64(s4), _sorted_median_f64(s2)
        if not active:
            if n4 >= 120 and med4 >= arm_th:
                active, streak = True, 0
        else:
            if variant == "BASE_A24_LIVE":
                should_rel = med2 <= rel_th
            else:
                streak = (streak + 1) if (med2 <= rel_th) else 0
                should_rel = streak >= 60
            if should_rel:
                active, streak = False, 0
        out.append(active)
    return out


def compute_sym_dir_drift_masks(
    mid_e8: dict[str, list[int]], lookback_bars: int = 360, thresh_bps: int = 600,
) -> dict[str, dict[str, list[bool]]]:
    """Compute exact integer directional drift masks per symbol with valid-bar prefix sums."""
    out: dict[str, dict[str, list[bool]]] = {}
    for sym, mids in mid_e8.items():
        n = len(mids)
        long_m, short_m = [False] * n, [False] * n
        valid_prefix: list[int] = [0] * n
        acc = 0
        for i in range(n):
            mi = int(mids[i])
            if mi > 0:
                acc += 1
            valid_prefix[i] = acc
            if i >= lookback_bars and mi > 0:
                m_prev = int(mids[i - lookback_bars])
                if m_prev > 0 and (valid_prefix[i] - valid_prefix[i - lookback_bars]) >= lookback_bars:
                    diff_scaled, bound = (mi - m_prev) * 10_000, thresh_bps * m_prev
                    if diff_scaled >= bound:
                        short_m[i] = True
                    if diff_scaled <= -bound:
                        long_m[i] = True
        out[sym] = {"Long": long_m, "Short": short_m}
    return out


def _is_masked(ts_ns: int, sym: str, mask_by_sym: dict[str, list[bool]], ts_list: list[int]) -> bool:
    """Return causal strict_prev_idx symmetric mask state for (ts_ns, sym)."""
    idx = _ca.strict_prev_idx(ts_ns, ts_list)
    mask = mask_by_sym.get(sym)
    return idx >= 0 and mask is not None and idx < len(mask) and mask[idx]


def _is_masked_dir(
    ts_ns: int, sym: str, side: str, dir_masks: dict[str, dict[str, list[bool]]], ts_list: list[int],
) -> bool:
    """Return causal strict_prev_idx directional mask state for (ts_ns, sym, side)."""
    idx = _ca.strict_prev_idx(ts_ns, ts_list)
    if idx < 0: return False
    sym_map = dir_masks.get(sym)
    mask = sym_map.get(side) if sym_map is not None else None
    return mask is not None and idx < len(mask) and mask[idx]


def _live_parity_stats(
    vault_65h: Path, tl65: dict[str, Any], f3_trades: list[dict[str, Any]], base_act: dict[str, list[bool]],
) -> dict[str, Any]:
    """Stream M1_FortressV3/events.jsonl storm_shield vetoes and measure live vs market_1m phase lag."""
    ts_list, pulses = tl65["ts_ns"], tl65["pulses"]
    ev_path = vault_65h / "M1_FortressV3" / "events.jsonl"
    vetoes: list[tuple[int, int, str, float, float]] = []
    if ev_path.exists():
        for obj in _ca.iter_jsonl(ev_path):
            if obj.get("event_type") == "shield_veto_signal" and obj.get("layer") == "storm_shield":
                ts = int(obj["ts_ns"])
                vetoes.append((_ca.pulse_for_ts(ts, ts_list, pulses), ts, str(obj["symbol"]), float(obj["med_2h_bps"]), float(obj["med_4h_bps"])))
    in_win = [v for v in vetoes if 1361 <= v[0] <= 1763]
    after_2243 = [v for v in vetoes if v[0] > 2243]
    last_v = max(vetoes, key=lambda x: (x[0], x[1])) if vetoes else None
    veto_syms = sorted({v[2] for v in vetoes})
    lag_trades = [t for t in f3_trades if t["symbol"] in veto_syms and 2243 <= _ca.pulse_for_ts(int(t["signal_ts_ns"]), ts_list, pulses) <= 2408]
    sim_lag = sum(1 for t in f3_trades if _is_masked(int(t["signal_ts_ns"]), str(t["symbol"]), base_act, ts_list))
    return {
        "total_storm_shield_vetoes": len(vetoes), "symbols": veto_syms,
        "p_min": min(v[0] for v in vetoes) if vetoes else None, "p_max": max(v[0] for v in vetoes) if vetoes else None,
        "vetoes_p1361_1763_cnt": len(in_win),
        "vetoes_p1361_1763_min_med2_bps": round(min(v[3] for v in in_win), 6) if in_win else None,
        "last_veto": ({"pulse": last_v[0], "ts_ns": last_v[1], "symbol": last_v[2], "med2_bps": round(last_v[3], 6), "med4_bps": round(last_v[4], 6)} if last_v else None),
        "vetoes_after_p2243_cnt": len(after_2243), "phase_lag_p2243_2408_f3_trades": len(lag_trades),
        "phase_lag_p2243_2408_f3_liqs": sum(1 for t in lag_trades if t.get("exit_reason") == "IsolatedLiquidation"),
        "sim_base_f3_phase_lag_blocked": sim_lag,
    }


def _blocked_sets(
    trades: list[dict[str, Any]], open_positions: list[dict[str, Any]],
    mask_obj: dict[str, Any], ts_list: list[int], directional: bool,
) -> tuple[set[tuple[str, str, int]], set[int]]:
    """Collect zero-lookahead blocked trade keys and open-position indices via strict_prev_idx."""
    if directional:
        blk_t = {_ca.trade_key(t) for t in trades if _is_masked_dir(int(t["signal_ts_ns"]), str(t["symbol"]), str(t["side"]), mask_obj, ts_list)}
        blk_o = {i for i, p in enumerate(open_positions) if _is_masked_dir(int(p["entry_ts_ns"]), str(p["symbol"]), str(p["side"]), mask_obj, ts_list)}
    else:
        blk_t = {_ca.trade_key(t) for t in trades if _is_masked(int(t["signal_ts_ns"]), str(t["symbol"]), mask_obj, ts_list)}
        blk_o = {i for i, p in enumerate(open_positions) if _is_masked(int(p["entry_ts_ns"]), str(p["symbol"]), mask_obj, ts_list)}
    return blk_t, blk_o


def _eval_arm_subset(
    arm_name: str, trades: list[dict[str, Any]], open_positions: list[dict[str, Any]],
    blk_t: set[tuple[str, str, int]], blk_o: set[int],
) -> dict[str, Any]:
    """Replay one arm subset preserving exact open-position index remapping."""
    t_sub = [t for t in trades if t["arm"] == arm_name]
    imap = [i for i, p in enumerate(open_positions) if p["arm"] == arm_name]
    return _ca.replay_entry_veto_e8(t_sub, blk_t, [open_positions[i] for i in imap], {j for j, o in enumerate(imap) if o in blk_o})


def _eval_segments(
    trades: list[dict[str, Any]], open_positions: list[dict[str, Any]], blk_t: set[tuple[str, str, int]],
    blk_o: set[int], full_res: dict[str, Any], ts_list: list[int], pulses: list[int], oos_split_pulse: int | None,
) -> dict[str, Any]:
    """Evaluate FULL, TRAIN_DEV, and BLIND_OOS segments using pulse_for_ts + assign_segment."""
    segs: dict[str, Any] = {"FULL": full_res}
    for seg in ("TRAIN_DEV", "BLIND_OOS"):
        t_sub = [t for t in trades if _ca.assign_segment(_ca.pulse_for_ts(int(t["signal_ts_ns"]), ts_list, pulses), oos_split_pulse) == seg]
        imap = [i for i, p in enumerate(open_positions) if _ca.assign_segment(_ca.pulse_for_ts(int(p["entry_ts_ns"]), ts_list, pulses), oos_split_pulse) == seg]
        segs[seg] = _ca.replay_entry_veto_e8(t_sub, blk_t, [open_positions[i] for i in imap], {j for j, o in enumerate(imap) if o in blk_o})
    return segs


def _eval_variant(
    vid: str, directional: bool, f3_mask: dict[str, Any], v1_mask: dict[str, Any],
    f3_trades: list[dict[str, Any]], f3_ops: list[dict[str, Any]], v1_trades: list[dict[str, Any]], v1_ops: list[dict[str, Any]],
    ts65: list[int], p65: list[int], oos_split_pulse: int | None,
    v41_trades: list[dict[str, Any]], v41_ops: list[dict[str, Any]],
    ts41: list[int] | None, v41_mask: dict[str, Any] | None, v41_full_mask: dict[str, Any] | None,
) -> dict[str, Any]:
    """Evaluate one Lab 1A variant across F3, V1, and V4.1 with exact E8 conservation."""
    blk_f3_t, blk_f3_o = _blocked_sets(f3_trades, f3_ops, f3_mask, ts65, directional)
    f3_loso = _ca.eval_loso_entry_veto(f3_trades, blk_f3_t, f3_ops, blk_f3_o)
    f3_m1 = _eval_arm_subset("M1FortressV3", f3_trades, f3_ops, blk_f3_t, blk_f3_o)
    f3_m4 = _eval_arm_subset("M4FortressV3", f3_trades, f3_ops, blk_f3_t, blk_f3_o)
    f3_segs = _eval_segments(f3_trades, f3_ops, blk_f3_t, blk_f3_o, f3_loso["Global"], ts65, p65, oos_split_pulse)
    blk_v1_t, blk_v1_o = _blocked_sets(v1_trades, v1_ops, v1_mask, ts65, directional)
    v1_cf_global = _ca.replay_entry_veto_e8(v1_trades, blk_v1_t, v1_ops, blk_v1_o)
    drifts = [f3_m1["max_abs_drift_e8"], f3_m4["max_abs_drift_e8"], v1_cf_global["max_abs_drift_e8"],
              *(r["max_abs_drift_e8"] for r in f3_loso.values()), *(r["max_abs_drift_e8"] for r in f3_segs.values())]
    v41_global = v41_ex_eden = v41_vs_no_shield = None
    v41_status = "N/A_NO_VAULT_V41"
    if ts41 is not None and v41_mask is not None:
        b41_it, b41_io = _blocked_sets(v41_trades, v41_ops, v41_mask, ts41, directional)
        v41_loso = _ca.eval_loso_entry_veto(v41_trades, b41_it, v41_ops, b41_io)
        v41_global, v41_ex_eden, v41_status = v41_loso["Global"], v41_loso["Ex-EDEN"], "EVALUATED"
        drifts.extend(r["max_abs_drift_e8"] for r in v41_loso.values())
        if v41_full_mask is not None:
            b41_tt, b41_to = _blocked_sets(v41_trades, v41_ops, v41_full_mask, ts41, directional)
            v41_vs_no_shield = _ca.replay_entry_veto_e8(v41_trades, b41_tt, v41_ops, b41_to)
            drifts.append(v41_vs_no_shield["max_abs_drift_e8"])
    payload: dict[str, Any] = {
        "variant_id": vid, "frozen_params": dict(FROZEN_PARAMS_1A[vid]),
        "f3_m1": f3_m1, "f3_m4": f3_m4, "f3_global": f3_loso["Global"], "f3_ex_eden": f3_loso["Ex-EDEN"],
        "f3_loso": f3_loso, "f3_segments": f3_segs, "v1_cf_global": v1_cf_global,
        "v41_global": v41_global, "v41_ex_eden": v41_ex_eden, "v41_status": v41_status,
        "blocked_f3_trade_keys": [[k[0], k[1], k[2]] for k in sorted(blk_f3_t)],
        "blocked_f3_open_indices": sorted(blk_f3_o), "max_abs_drift_e8": max(drifts) if drifts else 0,
    }
    if not directional:
        payload["v41_vs_no_shield_global"] = v41_vs_no_shield
        payload["extra_blocked_hours_by_sym"] = {sym: round(cnt / 60.0, 4) for sym in sorted(f3_mask) if (cnt := sum(1 for x in f3_mask[sym] if x)) > 0}
    else:
        n_syms = max(1, len(f3_mask))
        payload["blocked_hours_short"] = round(sum(sum(1 for x in m["Short"] if x) for m in f3_mask.values()) / (n_syms * 60.0), 4)
        payload["blocked_hours_long"] = round(sum(sum(1 for x in m["Long"] if x) for m in f3_mask.values()) / (n_syms * 60.0), 4)
        payload["blocked_hours_by_sym"] = {sym: {"Long": round(sum(1 for x in m["Long"] if x) / 60.0, 4), "Short": round(sum(1 for x in m["Short"] if x) / 60.0, 4)}
                                           for sym, m in sorted(f3_mask.items()) if any(m["Long"]) or any(m["Short"])}
    return payload


def run_lab_1a(
    vault_65h: Path, vault_v41: Path | None, repo_root: Path | None = None,
    oos_split_pulse: int | None = 4320, timeline_65h: dict[str, Any] | None = None, timeline_v41: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run Lab 1A live veto parity and closed V2 catalog E8 counterfactuals."""
    _ = repo_root
    catalog_1a = _ca.CLOSED_VARIANT_CATALOG["1A"]
    _ca.assert_scar_lock_clean(catalog_1a, raise_on_fail=True)
    v65 = _ca.resolve_vault_dir(vault_65h)
    tl65 = timeline_65h if timeline_65h is not None else _ca.load_minute_timeline(v65)
    ts65, p65, st65 = tl65["ts_ns"], tl65["pulses"], _ca.load_latest_state(v65)
    f3_trades, v1_trades = _ca.load_arm_trades(v65, _ca.F3_ARMS), _ca.load_arm_trades(v65, _ca.V1_ARMS)
    f3_ops = sorted((p for p in st65.get("open_positions", []) if p.get("arm") in _ca.F3_ARMS), key=_op_sort_key)
    v1_ops = sorted((p for p in st65.get("open_positions", []) if p.get("arm") in _ca.V1_ARMS), key=_op_sort_key)
    vv41 = _ca.resolve_vault_dir(vault_v41) if vault_v41 is not None else None
    tlv41 = timeline_v41 if (vv41 is None or timeline_v41 is not None) else _ca.load_minute_timeline(vv41)
    ts41 = tlv41["ts_ns"] if tlv41 is not None else None
    v41_trades = _ca.load_arm_trades(vv41, _ca.V1_ARMS) if vv41 is not None else []
    v41_ops = sorted((p for p in _ca.load_latest_state(vv41).get("open_positions", []) if p.get("arm") in _ca.V1_ARMS), key=_op_sort_key) if vv41 is not None else []

    base65 = {sym: simulate_a24_series(sigs, "BASE_A24_LIVE") for sym, sigs in tl65["sigma_bps"].items()}
    base41 = {sym: simulate_a24_series(sigs, "BASE_A24_LIVE") for sym, sigs in tlv41["sigma_bps"].items()} if tlv41 is not None else None
    parity = _live_parity_stats(v65, tl65, f3_trades, base65)
    inc_z65 = {sym: [False] * len(sigs) for sym, sigs in base65.items()}
    inc_z41 = {sym: [False] * len(sigs) for sym, sigs in base41.items()} if base41 is not None else None
    base_summary = _eval_variant("BASE_A24_LIVE", False, inc_z65, base65, f3_trades, f3_ops, v1_trades, v1_ops,
                                 ts65, p65, oos_split_pulse, v41_trades, v41_ops, ts41, inc_z41, base41)
    variants_out: dict[str, Any] = {}
    for vid in catalog_1a:
        if vid == "A24_STREAK_60M":
            act65 = {sym: simulate_a24_series(sigs, vid) for sym, sigs in tl65["sigma_bps"].items()}
            inc65 = {sym: [a and (not b) for a, b in zip(act65[sym], base65[sym])] for sym in act65}
            act41 = {sym: simulate_a24_series(sigs, vid) for sym, sigs in tlv41["sigma_bps"].items()} if tlv41 is not None else None
            inc41 = {sym: [a and (not b) for a, b in zip(act41[sym], base41[sym])] for sym in act41} if (act41 is not None and base41 is not None) else None
            variants_out[vid] = _eval_variant(vid, False, inc65, act65, f3_trades, f3_ops, v1_trades, v1_ops, ts65, p65, oos_split_pulse, v41_trades, v41_ops, ts41, inc41, act41)
        elif vid == "SYM_DIR_DRIFT_6H_600":
            dir65 = compute_sym_dir_drift_masks(tl65["mid_e8"], 360, 600)
            dir41 = compute_sym_dir_drift_masks(tlv41["mid_e8"], 360, 600) if tlv41 is not None else None
            variants_out[vid] = _eval_variant(vid, True, dir65, dir65, f3_trades, f3_ops, v1_trades, v1_ops, ts65, p65, oos_split_pulse, v41_trades, v41_ops, ts41, dir41, None)
        else:
            raise ValueError(f"Unsupported Lab 1A catalog variant: {vid!r}")

    global_drift = max([base_summary["max_abs_drift_e8"], *(v["max_abs_drift_e8"] for v in variants_out.values())])
    live_parity = {"live_veto_parity": parity, "base_a24_live": base_summary}
    code_audit = {"epistemic_tag": "[EMPIRICAL_VETO_PARITY]", "activate_bps": 72.0, "release_bps": 40.0,
                  "window_4h_bars": 240, "window_2h_bars": 120, "min_warmup_bars": 120, "live_veto_parity": parity, "base_a24_live": base_summary}
    out = {"lab_id": "1A", "epistemic_tags": EPISTEMIC_TAGS_1A, "oos_split_pulse": oos_split_pulse,
           "live_parity": live_parity, "code_audit": code_audit, "variants": variants_out, "max_abs_drift_e8": global_drift}
    _ca.assert_no_nan_inf(out, "lab_1a")
    return out


if __name__ == "__main__":
    _root = Path(__file__).resolve().parents[3]
    _v65 = _root / "data_local" / "audit_v421_72h" / "vault_v4_168h"
    if not _v65.exists():
        _v65 = _root / "data_local" / "audit_v421_65h"
    _res = run_lab_1a(_v65, _root / "data_local" / "audit_v41_eof_final", _root)
    for _vn, _vd in _res["variants"].items():
        _fg, _v1, _v41 = _vd["f3_global"], _vd["v1_cf_global"], _vd["v41_global"]
        _v41_d = _v41["realized_delta_usd"] if _v41 is not None else 0.0
        print(f"{_vn}: F3_blk={_fg['trades_blocked']} liq_av={_fg['liqs_avoided']} d=${_fg['realized_delta_usd']:.2f} | V1=${_v1['realized_delta_usd']:.2f} | V41=${_v41_d:.2f} | drift={_vd['max_abs_drift_e8']}")
