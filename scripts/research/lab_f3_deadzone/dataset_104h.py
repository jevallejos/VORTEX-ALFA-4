"""Frozen 104h deduplicated timeline and causal market-state loader (Offline/Read-Only)."""

from __future__ import annotations

from collections import Counter, defaultdict
import json
import math
import pathlib
import sys
from typing import Any

_LAB_DIR = pathlib.Path(__file__).resolve().parent
_RESEARCH_DIR = _LAB_DIR.parent
if str(_RESEARCH_DIR) not in sys.path:
    sys.path.insert(0, str(_RESEARCH_DIR))

import lab_v42_v3_fortress_lab2 as lab2  # noqa: E402
from lab_v42_4h import loader as v42_loader  # noqa: E402
from lab_f3_deadzone import CUT_ORDER, LAB3_CUTOFF_PULSE_SEQ, VOLCAP_B1_BPS  # noqa: E402

V42_LOAD_ARMS: tuple[str, ...] = (
    "M1_FortressV3",
    "M4_FortressV3",
    "M1_CycleV1",
    "M4_CycleV1",
    "M1_Ref",
    "M4_Ref",
)
V42_SPEC: dict[str, Any] = {
    "native_b1": True,
    "arms": V42_LOAD_ARMS,
    "main_arms": ("M1_FortressV3", "M4_FortressV3"),
    "m3_arms": (),
    "all_tick_arms": V42_LOAD_ARMS,
    "arm_enum_to_dir": {**lab2.ENUM_TO_DIR, "M1FortressV3": "M1_FortressV3", "M4FortressV3": "M4_FortressV3"},
    "tiers": lab2.TIERS_ORDER_V41,
    "w0_e8": dict(lab2.TIER_W0_E8_V41),
}


def _find_vault_dir(base_dir: pathlib.Path, parent_rel: str, preferred_names: tuple[str, ...]) -> pathlib.Path:
    parent = base_dir / parent_rel
    for nm in preferred_names:
        cand = parent / nm
        if cand.is_dir() and (cand / "latest_state.json").is_file():
            return cand
    for child in sorted(parent.iterdir()):
        if child.is_dir() and child.name.startswith("vault") and (child / "latest_state.json").is_file():
            return child
    raise FileNotFoundError(f"No vault directory found under {parent}")


def _verify_v42_parity(arms_trades: dict[str, list[dict[str, Any]]], open_positions: list[dict[str, Any]]) -> dict[str, bool]:
    out: dict[str, bool] = {}
    for base in ("M1", "M4"):
        t_f3 = [{**t, "arm": "X"} for t in arms_trades[f"{base}_FortressV3"]]
        t_v1 = [{**t, "arm": "X"} for t in arms_trades[f"{base}_CycleV1"]]
        o_f3 = [{**o, "arm": "X"} for o in open_positions if o.get("arm") == f"{base}FortressV3"]
        o_v1 = [{**o, "arm": "X"} for o in open_positions if o.get("arm") == f"{base}CycleV1"]
        tr_ok, op_ok = (t_f3 == t_v1), (o_f3 == o_v1)
        assert tr_ok and op_ok, f"V42 parity failed for {base}: trades={tr_ok}, open={op_ok}"
        out[base] = tr_ok and op_ok
    return out


def load_v42_vault(root: pathlib.Path, check_legacy: bool = False) -> dict[str, Any]:
    """Load V4.2 vault using native market_1m.jsonl loader and sealed JSONL streams."""
    ls_text = (root / "latest_state.json").read_text(encoding="utf-8")
    ls = json.loads(ls_text)
    seal_ts = int(ls["ts_ns"])
    run_start_ns = int(str(ls["run_id"]).split("_")[-1])
    assert int(ls.get("global_max_abs_drift_e8", 0)) == 0, "Non-zero V42 live drift_e8"

    audit: Counter[str] = Counter()
    arms_trades, arms_events, arms_events_by_type, arms_regimes = {}, {}, {}, {}
    legacy_hits = sum(ls_text.count(tok) for tok in lab2.LEGACY_PURGED_TOKENS) if check_legacy else 0
    for arm in V42_LOAD_ARMS:
        ad = root / arm
        tr, tr_a = lab2.load_jsonl_sealed(ad / "trades.jsonl", "close_ts_ns", seal_ts, check_legacy)
        ev, ev_a = lab2.load_jsonl_sealed(ad / "events.jsonl", "ts_ns", seal_ts, check_legacy)
        rg, rg_a = lab2.load_jsonl_sealed(ad / "regime_1m.jsonl", "ts_ns", seal_ts, check_legacy)
        arms_trades[arm], arms_events[arm], arms_regimes[arm] = tr, ev, rg
        legacy_hits += tr_a["legacy_hits"] + ev_a["legacy_hits"] + rg_a["legacy_hits"]
        for k in ("partial_tail", "corrupt", "gt_seal"):
            audit[k] += tr_a[k] + ev_a[k] + rg_a[k]
        ev_by_t: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for e in ev:
            ev_by_t[str(e.get("event_type", ""))].append(e)
        arms_events_by_type[arm] = dict(ev_by_t)

    mkt_idx = v42_loader.load_market_1m(root)
    audit["corrupt"] += int(mkt_idx.stats.get("mid_corrupt_lines", 0))
    audit["partial_tail"] += int(mkt_idx.stats.get("truncated_tail_lines", 0))

    pulses_by_sym: dict[str, list[tuple[int, int, float, float, float, int]]] = {}
    mkt_ticks_e8: dict[str, list[tuple[int, int]]] = defaultdict(list)
    total_mid = ok_mid = 0
    for sym in sorted(mkt_idx.by_symbol):
        p_rows: list[tuple[int, int, float, float, float, int]] = []
        for b in mkt_idx.by_symbol[sym]:
            if b.ts_ns > seal_ts:
                audit["gt_seal"] += 1
                continue
            total_mid += 1
            if b.mid_e8 > 0:
                ok_mid += 1
                mkt_ticks_e8[sym].append((b.ts_ns, b.mid_e8))
            p_rows.append((b.pulse_seq, b.ts_ns, b.sigma_60s_bps, b.spread_bps, b.spread_bin_bps, b.mid_e8))
        if p_rows:
            pulses_by_sym[sym] = sorted(p_rows, key=lambda x: x[0])

    own_ticks_e8 = lab2.extract_clean_ticks_e8_from_vault(arms_trades, arms_events, None)
    for sym, tlist in mkt_ticks_e8.items():
        own_ticks_e8[sym] = sorted(set(own_ticks_e8.get(sym, [])) | set(tlist))
    own_ticks = {sym: [(ts, px / float(lab2.E8)) for ts, px in pl] for sym, pl in own_ticks_e8.items()}

    fund_dedup_e8: dict[str, dict[int, tuple[int, float, int]]] = defaultdict(dict)
    for arm in V42_LOAD_ARMS:
        for e in arms_events_by_type[arm].get("funding_settlement", ()):
            sym, ts = str(e["symbol"]), int(e["ts_ns"])
            hk = ts // lab2.NS_PER_HOUR
            if hk not in fund_dedup_e8[sym]:
                fund_dedup_e8[sym][hk] = (ts, float(e["funding_rate"]), int(e.get("mark_price_e8", 0) or 0))
    fund_e8_by_sym = {sym: sorted(v.values(), key=lambda x: x[0]) for sym, v in fund_dedup_e8.items()}
    fund_by_sym = {sym: [(ts, r, m / float(lab2.E8)) for ts, r, m in fl] for sym, fl in fund_e8_by_sym.items()}

    series, ts_keys = lab2.build_causal_pulse_series(pulses_by_sym, own_ticks_e8, ticks_are_e8=True)
    open_pos = list(ls.get("open_positions", []))
    v42_parity = _verify_v42_parity(arms_trades, open_pos)
    slot_veto_events = [
        e for arm in ("M1_FortressV3", "M4_FortressV3")
        for e in arms_events_by_type[arm].get("slot_veto_signal", ())
    ]
    return {
        "key": "V42_4H",
        "root": root,
        "spec": dict(V42_SPEC),
        "latest_state": ls,
        "run_start_ns": run_start_ns,
        "seal_ts": seal_ts,
        "elapsed_h": (seal_ts - run_start_ns) / float(lab2.NS_PER_HOUR),
        "pulse_seq": int(ls["pulse_seq"]),
        "audit": dict(audit),
        "legacy_hits": legacy_hits,
        "total_mid": total_mid,
        "ok_mid": ok_mid,
        "arms_trades": arms_trades,
        "arms_events": arms_events,
        "arms_events_by_type": arms_events_by_type,
        "arms_regimes": arms_regimes,
        "open_positions": open_pos,
        "pulses_by_sym": pulses_by_sym,
        "own_ticks": own_ticks,
        "own_ticks_e8": own_ticks_e8,
        "fund_by_sym": fund_by_sym,
        "fund_e8_by_sym": fund_e8_by_sym,
        "series": series,
        "ts_keys": ts_keys,
        "market_index": mkt_idx,
        "slot_veto_events": slot_veto_events,
        "v42_parity": v42_parity,
    }


def extract_prior_volcap_breaches(vault: dict[str, Any]) -> dict[str, list[int]]:
    """Extract sorted unique entry/veto timestamps with sigma_60s_bps > 120.0."""
    raw: dict[str, set[int]] = defaultdict(set)
    for tr_list in vault["arms_trades"].values():
        for t in tr_list:
            if t.get("exit_reason") == "EndOfStreamMtm":
                continue
            s60 = float(t.get("sigma_60s_bps", 0.0))
            if not math.isfinite(s60) or s60 > VOLCAP_B1_BPS:
                raw[str(t["symbol"])].add(int(t["signal_ts_ns"]))
    for ev_by_t in vault["arms_events_by_type"].values():
        for ev in ev_by_t.get("slot_veto_signal", ()):
            s60 = float(ev.get("sigma_60s_bps", 0.0))
            if not math.isfinite(s60) or s60 > VOLCAP_B1_BPS:
                raw[str(ev["symbol"])].add(int(ev["ts_ns"]))
    return {sym: sorted(ts_set) for sym, ts_set in sorted(raw.items())}


def resolve_lab3_cutoff_ns(v41_vault: dict[str, Any], target_pulse_seq: int = LAB3_CUTOFF_PULSE_SEQ) -> int:
    """Resolve exact nanosecond timestamp of pulse_seq == 2285 in V41_EOF_42H."""
    for r in v41_vault["arms_regimes"].get("M1_CycleV1", ()):
        if int(r["pulse_seq"]) == int(target_pulse_seq):
            return int(r["ts_ns"])
    raise ValueError(f"pulse_seq={target_pulse_seq} not found in V41_EOF_42H")


def extend_timeline_with_v42(tl3: dict[str, Any], v42: dict[str, Any]) -> dict[str, Any]:
    """Extend 3-vault deduplicated timeline with V4.2 live vault (zero overlap)."""
    b = dict(tl3["bounds"])
    v41_e = int(b["v41_e"])
    v42_s, v42_e = int(v42["run_start_ns"]), int(v42["seal_ts"])
    assert v41_e < v42_s <= v42_e, f"Unexpected V42 bounds: v41_e={v41_e}, v42=({v42_s},{v42_e})"

    admin_gap_ns = v42_s - v41_e
    admin_gap_s = admin_gap_ns / float(lab2.NS_PER_SEC)
    v42_ns = v42_e - v42_s
    segments = list(tl3["segments"]) + [
        {"name": "V42_LIVE_4H", "start_ns": v42_s, "end_ns": v42_e, "dur_ns": v42_ns, "hours": v42_ns / float(lab2.NS_PER_HOUR)}
    ]
    overlap_ns = int(tl3["overlap_ns"]) + max(0, v41_e - v42_s)
    assert overlap_ns == 0, f"Extended overlap_ns={overlap_ns}"

    ticks_e8_by_sym, ticks_by_sym, ticks_ts_by_sym = {}, {}, {}
    for sym in sorted(set(tl3["ticks_e8_by_sym"]) | set(v42["own_ticks_e8"])):
        ded = sorted(set(tl3["ticks_e8_by_sym"].get(sym, ())) | set(v42["own_ticks_e8"].get(sym, ())))
        ticks_e8_by_sym[sym] = ded
        ticks_by_sym[sym] = [(ts, px / float(lab2.E8)) for ts, px in ded]
        ticks_ts_by_sym[sym] = [ts for ts, _ in ded]

    ref_v42 = sorted(v42["pulses_by_sym"])[0]
    master_ts_list = list(tl3["master_ts_list"]) + [p[1] for p in v42["pulses_by_sym"][ref_v42] if p[1] > v41_e]

    fund_dedup: dict[str, dict[int, tuple[int, float, int]]] = defaultdict(dict)
    for src in (tl3["fund_e8_by_sym"], v42["fund_e8_by_sym"]):
        for sym, flist in src.items():
            for ts, rate, mpx_e8 in flist:
                hk = ts // lab2.NS_PER_HOUR
                if hk not in fund_dedup[sym]:
                    fund_dedup[sym][hk] = (ts, rate, mpx_e8)
    fund_e8_by_sym = {sym: sorted(hmap.values(), key=lambda x: x[0]) for sym, hmap in sorted(fund_dedup.items())}
    fund_by_sym = {sym: [(ts, r, m / float(lab2.E8)) for ts, r, m in fl] for sym, fl in fund_e8_by_sym.items()}
    fund_ts_by_sym = {sym: [ts for ts, _, _ in fl] for sym, fl in fund_e8_by_sym.items()}

    b.update({"v42_s": v42_s, "v42_e": v42_e, "end_all_104h": v42_e})
    total_active_ns = int(tl3["total_ns"]) + v42_ns
    return {
        **tl3,
        "bounds": b,
        "segments": segments,
        "admin_gap": {"name": "ADMIN_GAP", "start_ns": v41_e, "end_ns": v42_s, "dur_ns": admin_gap_ns, "seconds": admin_gap_s},
        "admin_gap_ns": admin_gap_ns,
        "admin_gap_s": admin_gap_s,
        "overlap_ns": overlap_ns,
        "v42_ns": v42_ns,
        "v42_h": v42_ns / float(lab2.NS_PER_HOUR),
        "total_active_ns": total_active_ns,
        "total_active_h": total_active_ns / float(lab2.NS_PER_HOUR),
        "ticks_e8_by_sym": ticks_e8_by_sym,
        "ticks_by_sym": ticks_by_sym,
        "ticks_ts_by_sym": ticks_ts_by_sym,
        "master_ts_list": master_ts_list,
        "fund_e8_by_sym": fund_e8_by_sym,
        "fund_by_sym": fund_by_sym,
        "fund_ts_by_sym": fund_ts_by_sym,
    }


def load_dataset_104h(repo_root: pathlib.Path | str | None = None) -> dict[str, Any]:
    """Load V3_98H + V40_38H + V41_EOF_42H + V42_4H into frozen 4-cut 104h structure."""
    base_dir = lab2._resolve_repo_root(repo_root)
    v3_dir = _find_vault_dir(base_dir, "data_local/audit_v3_98h", ("vault_168h",))
    v40_dir = _find_vault_dir(base_dir, "data_local/audit_v4_38h", ("vault_v4_168h",))
    v41_dir = _find_vault_dir(base_dir, "data_local/audit_v41_eof_final", ("vault_v4_168h",))
    v42_dir = _find_vault_dir(base_dir, "data_local/audit_v42_4h", ("vault_v4_168h",))

    lab2.VAULT_SPECS["V3_98H"] = {"rel_root": v3_dir.relative_to(base_dir), **lab2._V3_BASE_SPEC}
    lab2.VAULT_SPECS["V41_EOF_42H"] = {"rel_root": v41_dir.relative_to(base_dir), **lab2._V41_BASE_SPEC}

    v3_98 = lab2.load_vault("V3_98H", repo_root=base_dir)
    v40_38 = lab2.load_vault("V40_38H", repo_root=base_dir)
    v41_eof = lab2.load_vault("V41_EOF_42H", repo_root=base_dir)
    v42_4h = load_v42_vault(v42_dir)

    tl3 = lab2.build_exact_clock_dedup_timeline(v3_98, v40_38, v41_eof)
    timeline = extend_timeline_with_v42(tl3, v42_4h)
    bounds, v3_only_bounds = timeline["bounds"], timeline["v3_only_bounds"]
    t_lab3_cut_ns = resolve_lab3_cutoff_ns(v41_eof, LAB3_CUTOFF_PULSE_SEQ)

    v3o_raw = lab2.prepare_normalized_records(v3_98, ("M1_HiVol", "M4_18Coins"), True, timeline, v3_only_bounds=v3_only_bounds)
    v3o_main = lab2.replay_v3_hold5x(v3o_raw, timeline, int(v3_98["seal_ts"]))
    v40_main = lab2.prepare_normalized_records(v40_38, ("M1_CycleV1", "M4_CycleV1"), True, timeline, clock_bounds=bounds)
    v41_main = lab2.prepare_normalized_records(v41_eof, ("M1_CycleV1", "M4_CycleV1"), False, timeline, clock_bounds=bounds)
    v42_main = lab2.prepare_normalized_records(v42_4h, ("M1_FortressV3", "M4_FortressV3"), False, timeline, clock_bounds=bounds)

    cut_meta = {
        "V3_ONLY": (
            v3_98, v3o_main, float(timeline["v3_only_h"]),
            [(int(bounds["v3_s"]), int(bounds["v40_s"]) - 1), (int(bounds["v40_e"]) + 1, int(bounds["v41_s"]) - 1)],
        ),
        "V40_38H": (v40_38, v40_main, float(v40_38["elapsed_h"]), [(int(bounds["v40_s"]), int(bounds["v40_e"]))]),
        "V41_EOF_42H": (v41_eof, v41_main, float(v41_eof["elapsed_h"]), [(int(bounds["v41_s"]), int(bounds["v41_e"]))]),
        "V42_4H": (v42_4h, v42_main, float(v42_4h["elapsed_h"]), [(int(bounds["v42_s"]), int(bounds["v42_e"]))]),
    }
    cuts: dict[str, dict[str, Any]] = {}
    for ck in CUT_ORDER:
        vault, raw_main, span_h, win_bounds = cut_meta[ck]
        stamped = lab2._stamp_cut_key(raw_main, ck)
        cd = {"start_ns": int(vault["run_start_ns"]), "seal_ts": int(vault["seal_ts"]), "span_h": span_h, "base_main": stamped, "base_m3": []}
        cuts[ck] = {
            "cut_key": ck,
            "start_ns": int(vault["run_start_ns"]),
            "seal_ts": int(vault["seal_ts"]),
            "span_h": span_h,
            "base_main": stamped,
            "series": vault["series"],
            "ts_keys": vault["ts_keys"],
            "breach_ts_by_sym": extract_prior_volcap_breaches(vault),
            "active_window_bounds": win_bounds,
            "tradeable_symbols": sorted({str(r["symbol"]) for r in stamped}),
            "cut_ctx": lab2.build_cut_sim_context(ck, cd, timeline),
            "vault": vault,
        }

    v41_blind_h = (int(bounds["v41_e"]) - t_lab3_cut_ns) / float(lab2.NS_PER_HOUR)
    v41_pre_h = (t_lab3_cut_ns - int(bounds["v41_s"])) / float(lab2.NS_PER_HOUR)
    return {
        "repo_root": str(base_dir),
        "vaults": {"V3_98H": v3_98, "V40_38H": v40_38, "V41_EOF_42H": v41_eof, "V42_4H": v42_4h},
        "timeline": timeline,
        "bounds": bounds,
        "t_lab3_cut_ns": t_lab3_cut_ns,
        "t_lab3_cut_utc": lab2.ts_utc(t_lab3_cut_ns),
        "v41_pre_h": v41_pre_h,
        "v41_blind_span_h": v41_blind_h,
        "blind_new_span_h": v41_blind_h + float(timeline["v42_h"]),
        "overlap_ns": timeline["overlap_ns"],
        "admin_gap_ns": timeline["admin_gap_ns"],
        "admin_gap_s": timeline["admin_gap_s"],
        "total_active_h": timeline["total_active_h"],
        "v42_parity": v42_4h["v42_parity"],
        "cuts": cuts,
    }
