"""Lab 1C: Per-(Arm, Tier, Side) Real-Time Heat Shield E8 Simulator."""

from __future__ import annotations

import bisect
import json
from pathlib import Path
import sys
from typing import Any

try:
    from . import common_antiliq as ca
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import common_antiliq as ca

HEAT_BPS_1C: int = 600
LAB_1C_TAGS: list[str] = ["[EMPIRICAL_REAL_72H]", "[COUNTERFACTUAL_ANTILIQ_E8]", "[BOUNDED_OHLC_1M_PROXY]"]
FROZEN_PARAMS_1C: dict[str, dict[str, Any]] = {
    "SYS_SIDE_HEAT_6PCT": {"rule_id": "SYS_SIDE_HEAT_6PCT", "family": "1C", "heat_bps": HEAT_BPS_1C,
                           "scope": "per_arm_tier_side", "wallet_floor_zero_blocks_neg_upnl": True, "auto_release": True},
}


def _open_sort_key(pos: dict[str, Any]) -> tuple[int, str, str, str, str, int]:
    """Canonical sort key for EOF open positions aligned 1:1 across labs."""
    return (int(pos["entry_ts_ns"]), str(pos["arm"]), str(pos["tier"]), str(pos["symbol"]), str(pos["side"]), int(pos["entry_px_e8"]))


def compute_arm_tier_side_heat_series(
    trades: list[dict[str, Any]], open_positions: list[dict[str, Any]], timeline: dict[str, Any],
) -> dict[tuple[str, str], dict[str, list[int]]]:
    """Reconstruct causal op_wallet_e8, side_upnl_e8, and open_cnt per (arm, tier)."""
    ts_ns: list[int] = timeline["ts_ns"]
    n, mid_e8 = len(ts_ns), timeline["mid_e8"]
    heat: dict[tuple[str, str], dict[str, list[int]]] = {}
    wallet_diffs: dict[tuple[str, str], list[int]] = {}

    def _bucket(arm: str, tier: str) -> dict[str, list[int]]:
        key = (arm, tier)
        if key not in heat:
            heat[key] = {"op_wallet_e8": [0] * n, "Long_upnl_e8": [0] * n, "Short_upnl_e8": [0] * n, "Long_open_cnt": [0] * n, "Short_open_cnt": [0] * n}
            wallet_diffs[key] = [0] * n
        return heat[key]

    def _accum_interval(arm: str, tier: str, sym: str, side: str, entry_px_e8: int, qty_e8: int, fee_in_e8: int, lo: int, hi: int) -> None:
        b = _bucket(arm, tier)
        lo_c, hi_c = max(0, lo), min(hi, n)
        if side not in ("Long", "Short") or lo_c >= hi_c:
            return
        upnl_arr, cnt_arr, mids = b[f"{side}_upnl_e8"], b[f"{side}_open_cnt"], mid_e8.get(sym)
        is_long, has_pos = side == "Long", (mids is not None and entry_px_e8 > 0 and qty_e8 > 0)
        m_len = len(mids) if mids is not None else 0
        for i in range(lo_c, hi_c):
            cnt_arr[i] += 1
            if has_pos and i < m_len:
                cur_mid = int(mids[i])  # type: ignore[index]
                if cur_mid > 0:
                    upnl_arr[i] += ca.div_trunc(((cur_mid - entry_px_e8) if is_long else (entry_px_e8 - cur_mid)) * qty_e8, ca.E8) - fee_in_e8

    for t in trades:
        arm, tier = str(t["arm"]), str(t["tier"])
        _bucket(arm, tier)
        c_idx = bisect.bisect_left(ts_ns, int(t["close_ts_ns"]))
        if c_idx < n:
            wallet_diffs[(arm, tier)][c_idx] += int(t["net_e8"])
        start_ts = int(t.get("first_fill_ts_ns") or t.get("entry_ts_ns") or t["signal_ts_ns"])
        _accum_interval(arm, tier, str(t["symbol"]), str(t["side"]), int(t["entry_px_e8"]),
                        int(t["qty_e8"]), int(t["fee_in_e8"]), bisect.bisect_left(ts_ns, start_ts), c_idx)

    for p in open_positions:
        ep, q = int(p["entry_px_e8"]), int(p["qty_e8"])
        fin = int(p["fee_in_e8"]) if p.get("fee_in_e8") is not None else ca.div_trunc(ca.div_trunc(ep * q, ca.E8) * 20, 100_000)
        _accum_interval(str(p["arm"]), str(p["tier"]), str(p["symbol"]), str(p["side"]), ep, q, fin,
                        bisect.bisect_left(ts_ns, int(p["entry_ts_ns"])), n)

    for key, b in heat.items():
        acc = ca.INIT_CAP_E8.get(key[1], 100 * ca.E8)
        wdiff, owal = wallet_diffs[key], b["op_wallet_e8"]
        for i in range(n):
            acc += wdiff[i]
            owal[i] = acc
    return heat


def is_side_heat_triggered(side_upnl_e8: int, op_wallet_e8: int, heat_bps: int = HEAT_BPS_1C) -> bool:
    """Exact integer predicate: side_upnl_e8 <= -heat_bps/10_000 * op_wallet_e8 (or <0 if wallet<=0)."""
    su, ow = int(side_upnl_e8), int(op_wallet_e8)
    return (su < 0) if ow <= 0 else ((su * 10_000) <= (-int(heat_bps) * ow))


def _should_block(
    variant_id: str, arm: str, tier: str, side: str, idx: int,
    heat_series: dict[tuple[str, str], dict[str, list[int]]],
) -> bool:
    """Causal per-(arm, tier, side) heat gating at bar idx (auto-releases above threshold)."""
    if variant_id != "SYS_SIDE_HEAT_6PCT":
        raise ValueError(f"Unknown 1C variant: {variant_id!r}")
    if idx < 0 or side not in ("Long", "Short"):
        return False
    hs = heat_series.get((arm, tier))
    if not hs or idx >= len(hs["op_wallet_e8"]):
        return False
    return is_side_heat_triggered(hs[f"{side}_upnl_e8"][idx], hs["op_wallet_e8"][idx], HEAT_BPS_1C)


def _scan_snap_meta(obj: Any, wallets: dict[str, int], hint_tier: str = "") -> int:
    """Extract max_abs_drift_e8 and any per-tier op_wallet_e8 from a snapshot dict."""
    md = 0
    if isinstance(obj, dict):
        for k in ("drift_e8", "identity_diff_e8", "max_abs_drift_e8"):
            if k in obj and isinstance(obj[k], int) and not isinstance(obj[k], bool): md = max(md, abs(int(obj[k])))
        t_lbl = str(obj["tier"]) if "tier" in obj else hint_tier
        if t_lbl in ca.TIERS_ORDER:
            for wk in ("op_wallet_e8", "wallet_e8", "op_wallet"):
                val = obj.get(wk)
                if isinstance(val, int) and not isinstance(val, bool): wallets[t_lbl] = int(val); break
        for k, v in obj.items():
            if isinstance(v, (dict, list)): md = max(md, _scan_snap_meta(v, wallets, k if k in ca.TIERS_ORDER else t_lbl))
    elif isinstance(obj, list):
        for v in obj:
            if isinstance(v, (dict, list)): md = max(md, _scan_snap_meta(v, wallets, hint_tier))
    return md


def validate_open_snap_15m_parity(
    vault_dir: Path, heat_f3: dict[tuple[str, str], dict[str, list[int]]], timeline: dict[str, Any],
) -> dict[str, Any]:
    """Validate reconstructed (arm, tier, side) open counts, uPnL, and triggers vs open_snap_15m."""
    vdir, pulse_to_idx = ca.resolve_vault_dir(vault_dir), {int(p): i for i, p in enumerate(timeline["pulses"])}
    ts_ns: list[int] = timeline["ts_ns"]
    n = len(ts_ns)
    snaps = exact_cnt_snaps = cells = exact_cells = trig_agree = tot_cnt_diff = tot_upnl_diff_e8 = max_drift = 0
    for arm in ca.F3_ARMS:
        sp = vdir / ca.ARM_DIR_BY_NAME[arm] / "open_snap_15m.jsonl"
        if not sp.exists(): continue
        for snap in ca.iter_jsonl(sp):
            idx = pulse_to_idx.get(int(snap["pulse_seq"]), ca.strict_prev_idx(int(snap["ts_ns"]) + 1, ts_ns))
            if idx < 0 or idx >= n: continue
            snaps += 1; snap_wallets: dict[str, int] = {}; max_drift = max(max_drift, _scan_snap_meta(snap, snap_wallets))
            exp_cnt: dict[tuple[str, str], int] = {}; exp_upnl: dict[tuple[str, str], int] = {}
            for pos in snap.get("positions", ()):
                side, tier = str(pos.get("side", "")), str(pos.get("tier", ""))
                if side not in ("Long", "Short") or tier not in ca.TIERS_ORDER: continue
                exp_cnt[(tier, side)] = exp_cnt.get((tier, side), 0) + 1
                if pos.get("upnl_e8") is not None: pu = int(pos["upnl_e8"])
                else:
                    ent, mk, q = int(pos.get("entry_px_e8", 0)), int(pos.get("mark_px_e8", 0)), int(pos.get("qty_e8", 0))
                    if ent > 0 and mk > 0 and q > 0:
                        fin = int(pos["fee_in_e8"]) if pos.get("fee_in_e8") is not None else ca.div_trunc(ca.div_trunc(ent * q, ca.E8) * 20, 100_000)
                        pu = ca.div_trunc(((mk - ent) if side == "Long" else (ent - mk)) * q, ca.E8) - fin
                    else: pu = 0
                exp_upnl[(tier, side)] = exp_upnl.get((tier, side), 0) + pu
            snap_diff = 0
            for tier in ca.TIERS_ORDER:
                hm = heat_f3.get((arm, tier))
                rec_wal = hm["op_wallet_e8"][idx] if hm else ca.INIT_CAP_E8.get(tier, 100 * ca.E8)
                exp_wal = snap_wallets.get(tier, rec_wal)
                for side in ("Long", "Short"):
                    rec_c, rec_u = (hm[f"{side}_open_cnt"][idx], hm[f"{side}_upnl_e8"][idx]) if hm else (0, 0)
                    exp_c, exp_u = exp_cnt.get((tier, side), 0), exp_upnl.get((tier, side), 0)
                    cdiff = abs(rec_c - exp_c)
                    cells += 1; exact_cells += int(cdiff == 0); snap_diff += cdiff; tot_upnl_diff_e8 += abs(rec_u - exp_u)
                    trig_agree += int(is_side_heat_triggered(rec_u, rec_wal, HEAT_BPS_1C) == is_side_heat_triggered(exp_u, exp_wal, HEAT_BPS_1C))
            exact_cnt_snaps += int(snap_diff == 0); tot_cnt_diff += snap_diff
    return {
        "snaps_checked": snaps, "exact_count_matches": exact_cnt_snaps, "cell_checks": cells,
        "cell_exact_counts": exact_cells, "trigger_agreements": trig_agree,
        "trigger_agreement_pct": round((100.0 * trig_agree / cells) if cells else 100.0, 4),
        "mean_abs_upnl_diff_usd": round(((tot_upnl_diff_e8 / cells) / ca.E8) if cells else 0.0, 6),
        "mean_abs_count_diff": round((tot_cnt_diff / cells) if cells else 0.0, 6), "max_abs_drift_e8": max_drift,
    }


def _filter_eval(
    trades: list[dict[str, Any]], open_pos: list[dict[str, Any]], blk_keys: set[tuple[str, str, int]],
    blk_open: set[int], t_mask: list[bool], o_mask: list[bool],
) -> dict[str, Any]:
    """Evaluate replay_entry_veto_e8 on a masked trade/open subset with index remapping."""
    t_sub = [t for t, keep in zip(trades, t_mask) if keep]
    imap = [i for i, keep in enumerate(o_mask) if keep]
    return ca.replay_entry_veto_e8(t_sub, blk_keys, [open_pos[i] for i in imap], {j for j, o in enumerate(imap) if o in blk_open})


def _load_family(
    vault_dir: Path, arms: tuple[str, ...], timeline: dict[str, Any], latest_state: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[tuple[str, str], dict[str, list[int]]]]:
    """Load arm trades, canonically sorted EOF open positions, and causal side-heat series."""
    trades = ca.load_arm_trades(vault_dir, arms)
    opens = sorted((p for p in latest_state["open_positions"] if str(p["arm"]) in arms), key=_open_sort_key)
    return trades, opens, compute_arm_tier_side_heat_series(trades, opens, timeline)


def _blocked_sets(
    variant_id: str, trades: list[dict[str, Any]], open_pos: list[dict[str, Any]],
    ts_ns: list[int], heat_series: dict[tuple[str, str], dict[str, list[int]]],
) -> tuple[set[tuple[str, str, int]], set[int]]:
    """Compute strictly zero-lookahead blocked trade keys and EOF open-position indices."""
    blk_t = {ca.trade_key(t) for t in trades if _should_block(
        variant_id, str(t["arm"]), str(t["tier"]), str(t["side"]), ca.strict_prev_idx(int(t["signal_ts_ns"]), ts_ns), heat_series)}
    blk_o = {i for i, p in enumerate(open_pos) if _should_block(
        variant_id, str(p["arm"]), str(p["tier"]), str(p["side"]), ca.strict_prev_idx(int(p["entry_ts_ns"]), ts_ns), heat_series)}
    return blk_t, blk_o


def _cluster_lt12_avoided(open_pos: list[dict[str, Any]], blk_open: set[int]) -> dict[str, Any]:
    """Count and sum upnl_usd of blocked EOF Long & Short positions with < 12% DLiq."""
    cnt = l_cnt = s_cnt = upnl_e8 = 0
    for i in sorted(blk_open):
        p = open_pos[i]
        side, mk, lq = str(p["side"]), int(p["mark_px_e8"]), int(p["liq_px_e8"])
        if mk <= 0 or lq <= 0 or side not in ("Long", "Short"):
            continue
        if ((lq - mk) if side == "Short" else (mk - lq)) * 100 < 12 * mk:
            cnt += 1; l_cnt += int(side == "Long"); s_cnt += int(side == "Short"); upnl_e8 += int(p["upnl_e8"])
    return {"count": cnt, "long_count": l_cnt, "short_count": s_cnt, "upnl_usd": round(upnl_e8 / ca.E8, 4), "upnl_e8": upnl_e8}


def run_lab_1c(
    vault_65h: Path, vault_v41: Path | None, oos_split_pulse: int | None = 4320,
    timeline_65h: dict[str, Any] | None = None, timeline_v41: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run Lab 1C closed catalog variant SYS_SIDE_HEAT_6PCT on dev and v41."""
    variant_ids = ca.CLOSED_VARIANT_CATALOG["1C"]
    ca.assert_scar_lock_clean(variant_ids, raise_on_fail=True)
    v65 = ca.resolve_vault_dir(vault_65h)
    tl65 = timeline_65h if timeline_65h is not None else ca.load_minute_timeline(v65)
    ls65, ts65, p65 = ca.load_latest_state(v65), tl65["ts_ns"], tl65["pulses"]
    f3_t, f3_o, heat_f3 = _load_family(v65, ca.F3_ARMS, tl65, ls65)
    v1_t, v1_o, heat_v1 = _load_family(v65, ca.V1_ARMS, tl65, ls65)
    parity = validate_open_snap_15m_parity(v65, heat_f3, tl65)
    t_segs = [ca.assign_segment(ca.pulse_for_ts(int(t["signal_ts_ns"]), ts65, p65), oos_split_pulse) for t in f3_t]
    o_segs = [ca.assign_segment(ca.pulse_for_ts(int(p["entry_ts_ns"]), ts65, p65), oos_split_pulse) for p in f3_o]

    has_v41 = vault_v41 is not None
    if has_v41:
        vv41 = ca.resolve_vault_dir(vault_v41)
        tl41 = timeline_v41 if timeline_v41 is not None else ca.load_minute_timeline(vv41)
        v41_t, v41_o, heat_41 = _load_family(vv41, ca.V1_ARMS, tl41, ca.load_latest_state(vv41))

    f3_at_keys = [(a, ti) for a in ca.F3_ARMS for ti in ca.TIERS_ORDER]
    n65, variants, max_drift = len(ts65), {}, int(parity["max_abs_drift_e8"])
    for vid in variant_ids:
        bk_f3, bo_f3 = _blocked_sets(vid, f3_t, f3_o, ts65, heat_f3)
        bk_v1, bo_v1 = _blocked_sets(vid, v1_t, v1_o, ts65, heat_v1)
        f3_loso = ca.eval_loso_entry_veto(f3_t, bk_f3, f3_o, bo_f3)
        f3_m1 = _filter_eval(f3_t, f3_o, bk_f3, bo_f3, [t["arm"] == "M1FortressV3" for t in f3_t], [p["arm"] == "M1FortressV3" for p in f3_o])
        f3_m4 = _filter_eval(f3_t, f3_o, bk_f3, bo_f3, [t["arm"] == "M4FortressV3" for t in f3_t], [p["arm"] == "M4FortressV3" for p in f3_o])
        f3_segments = {
            "FULL": f3_loso["Global"],
            "TRAIN_DEV": _filter_eval(f3_t, f3_o, bk_f3, bo_f3, [s == "TRAIN_DEV" for s in t_segs], [s == "TRAIN_DEV" for s in o_segs]),
            "BLIND_OOS": _filter_eval(f3_t, f3_o, bk_f3, bo_f3, [s == "BLIND_OOS" for s in t_segs], [s == "BLIND_OOS" for s in o_segs]),
        }
        v1_loso = ca.eval_loso_entry_veto(v1_t, bk_v1, v1_o, bo_v1)
        v1_m1 = _filter_eval(v1_t, v1_o, bk_v1, bo_v1, [t["arm"] == "M1CycleV1" for t in v1_t], [p["arm"] == "M1CycleV1" for p in v1_o])
        v1_m4 = _filter_eval(v1_t, v1_o, bk_v1, bo_v1, [t["arm"] == "M4CycleV1" for t in v1_t], [p["arm"] == "M4CycleV1" for p in v1_o])
        if has_v41:
            bk_41, bo_41 = _blocked_sets(vid, v41_t, v41_o, tl41["ts_ns"], heat_41)
            v41_loso = ca.eval_loso_entry_veto(v41_t, bk_41, v41_o, bo_41)
            v41_global, v41_ex_eden, v41_status = v41_loso["Global"], v41_loso["Ex-EDEN"], "EVALUATED"
        else:
            v41_global, v41_ex_eden, v41_status = None, None, "N/A_NO_VAULT_V41"

        hrs_s = sum(1 for a, ti in f3_at_keys for i in range(n65) if _should_block(vid, a, ti, "Short", i, heat_f3)) / (len(f3_at_keys) * 60.0)
        hrs_l = sum(1 for a, ti in f3_at_keys for i in range(n65) if _should_block(vid, a, ti, "Long", i, heat_f3)) / (len(f3_at_keys) * 60.0)
        eval_blocks = [f3_m1, f3_m4, *f3_loso.values(), *f3_segments.values(), v1_m1, v1_m4, *v1_loso.values()]
        if v41_global is not None:
            eval_blocks.extend([v41_global, v41_ex_eden])
        v_drift = max(int(b["max_abs_drift_e8"]) for b in eval_blocks)
        max_drift = max(max_drift, v_drift)
        variants[vid] = {
            "variant_id": vid, "frozen_params": dict(FROZEN_PARAMS_1C[vid]), "v41_status": v41_status,
            "f3_m1": f3_m1, "f3_m4": f3_m4, "f3_global": f3_loso["Global"], "f3_ex_eden": f3_loso["Ex-EDEN"],
            "f3_loso": f3_loso, "f3_segments": f3_segments,
            "v1_m1": v1_m1, "v1_m4": v1_m4, "v1_global": v1_loso["Global"], "v1_cf_global": v1_loso["Global"],
            "v1_ex_eden": v1_loso["Ex-EDEN"], "v1_loso": v1_loso, "v41_global": v41_global, "v41_ex_eden": v41_ex_eden,
            "open_cluster_lt12_avoided_f3": _cluster_lt12_avoided(f3_o, bo_f3),
            "open_cluster_lt12_avoided_v1": _cluster_lt12_avoided(v1_o, bo_v1),
            "blocked_hours_short": round(hrs_s, 4), "blocked_hours_long": round(hrs_l, 4),
            "blocked_f3_trade_keys": [[k[0], k[1], k[2]] for k in sorted(bk_f3)],
            "blocked_f3_open_indices": sorted(bo_f3), "max_abs_drift_e8": v_drift,
        }

    out = {"lab_id": "1C", "epistemic_tags": list(LAB_1C_TAGS), "oos_split_pulse": oos_split_pulse,
           "open_snap_15m_parity": parity, "variants": variants, "max_abs_drift_e8": max_drift}
    ca.assert_no_nan_inf(out, "lab_1c")
    return out


if __name__ == "__main__":
    _root = Path(__file__).resolve().parents[3]
    _v65 = _root / "data_local" / "audit_v421_72h" / "vault_v4_168h"
    if not _v65.exists(): _v65 = _root / "data_local" / "audit_v421_65h"
    res = run_lab_1c(_v65, _root / "data_local" / "audit_v41_eof_final")
    print(json.dumps({"epistemic_tags": res["epistemic_tags"], "open_snap_15m_parity": res["open_snap_15m_parity"],
                      "max_abs_drift_e8": res["max_abs_drift_e8"], "variants": {
                          k: {m: v[m] for m in ("v41_status", "blocked_hours_short", "blocked_hours_long",
                                                "open_cluster_lt12_avoided_f3", "open_cluster_lt12_avoided_v1", "max_abs_drift_e8")}
                          for k, v in res["variants"].items()}}, indent=2))
