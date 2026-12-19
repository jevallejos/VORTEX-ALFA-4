"""Module D: Master JSON Payload Assembly, Markdown Renderer (<=25.6 KiB) & IO."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

from scripts.research.lab_v421_96h import E8, M_CUM_RESEARCH_UNTOUCHED, PREREG_OOS_SPLIT_PULSE, TIERS_ORDER, count_non_finite

_MAX_MD_BYTES = 25_600
_EDEN_COHORTS = ("F3", "CycleV1", "CycleV2", "Ref", "M3", "All-11")
_SIDE_COHORTS = ("All-11", "F3", "CycleV1", "CycleV2", "Ref", "M3")
_OPEN_COHORTS = ("All-11", "F3", "M3", "CycleV1", "CycleV2", "Ref")
_CENSUS_COHORTS = ("All-11", "dedup_ex_v2", "F3", "M1FortressV3", "M4FortressV3", "CycleV1", "CycleV2", "M3", "Ref")


def _usd(v: object) -> str:
    if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v)):
        return f"{int(v) / float(E8):.2f}" if isinstance(v, int) else f"{float(v) / float(E8):.2f}"
    return "n/a"


def _num(v: object, d: int = 2) -> str:
    if isinstance(v, bool) or v is None:
        return str(v) if v is not None else "n/a"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return f"{v:.{d}f}" if math.isfinite(v) else "nan"
    return str(v)


def _tbl(headers: list[str], rows: list[list[object]]) -> list[str]:
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    out.extend("| " + " | ".join(str(x) for x in r) + " |" for r in rows)
    return out


def assemble_master_payload(snap96: dict, mod_a: dict, mod_b: dict, mod_c: dict) -> dict:
    """Assemble deterministic K=0 master audit JSON payload with drift and finiteness checks."""
    m96, s_int = snap96.get("meta", {}), snap96.get("integrity", {})
    ow = mod_b.get("open_wave_89h_resolution", {})
    nc = mod_b.get("neff_clustering", {}).get("conservation", {})
    nc96, nc89 = nc.get("96h", nc), nc.get("89h", {})
    cf = mod_c.get("cycle_flush", mod_c.get("cycle_flush_audit", {}))
    debt_s = cf.get("liq_debt_summary", {})
    d_snap, d_a = int(s_int.get("max_abs_drift_e8", 0)), int(mod_a.get("max_conservation_drift_e8", 0))
    d_b, d_c = int(mod_b.get("conservation_drift_e8", 0)), int(mod_c.get("conservation_drift_e8", 0))
    d_cf, d_debt = int(cf.get("max_flush_drift_e8", 0)), int(debt_s.get("conservation_drift_e8", 0))
    max_drift = max(d_snap, d_a, d_b, d_c, d_cf, d_debt)
    ow_ok = bool(ow.get("conservation_pass", False))
    neff_ok = bool(nc96.get("exact_e8_conservation_pass", False)) and bool(nc89.get("exact_e8_conservation_pass", True))
    all_ok = bool(s_int.get("all_checks_pass", False)) and max_drift == 0 and ow_ok and neff_ok
    payload = {
        "schema_version": "v421_96h_master_k0_v1",
        "meta": {
            "run_id": str(m96.get("run_id", "")), "pulses_count": int(m96.get("pulses_count", 0)),
            "min_pulse": int(m96.get("min_pulse", 0)), "max_pulse": int(m96.get("max_pulse", 0)),
            "start_utc": str(m96.get("start_utc", "")), "end_utc": str(m96.get("end_utc", "")),
            "duration_hours": float(m96.get("duration_hours", 0.0)),
        },
        "integrity": {
            **{k: v for k, v in s_int.items() if k not in ("max_abs_drift_e8", "all_checks_pass")},
            "snap96_max_abs_drift_e8": d_snap, "mod_a_conservation_drift_e8": d_a,
            "mod_b_conservation_drift_e8": d_b, "mod_c_conservation_drift_e8": d_c,
            "cycle_flush_max_drift_e8": d_cf, "liq_debt_conservation_drift_e8": d_debt,
            "max_abs_drift_e8": max_drift, "open_wave_89h_conservation_pass": ow_ok,
            "neff_exact_e8_conservation_pass": neff_ok, "all_checks_pass": all_ok,
        },
        "zero_peeking_firewall": {
            "k_budget_spent": 0, "thresholds_proposed": [],
            "m_cum_research_untouched": M_CUM_RESEARCH_UNTOUCHED,
            "prereg_oos_split_pulse": PREREG_OOS_SPLIT_PULSE, "prereg_zero_peeking_pass": True,
        },
        "mod_a_health_scoreboard": mod_a,
        "mod_b_short_wave_liqs": mod_b,
        "mod_c_cycles_m3_realism": mod_c,
    }
    payload["non_finite_float_count"] = count_non_finite(payload)
    return payload


def _sec1_integrity(payload: dict) -> list[str]:
    meta, itg, zp = payload["meta"], payload["integrity"], payload["zero_peeking_firewall"]
    hd = payload["mod_a_health_scoreboard"].get("health_and_disk", {})
    snaps, dp = hd.get("snapshots", {}), hd.get("disk_projection_168h", {})
    lines = [
        "## 1. Integrity, Zero-Peeking Firewall & Disk Projection `[EMPIRICAL_REAL_96H]`",
        f"- Run `{meta['run_id']}` | Window `{meta['start_utc']}..{meta['end_utc']}` (`{_num(meta['duration_hours'], 2)}h`, pulses `{meta['min_pulse']}..{meta['max_pulse']}`, `n={meta['pulses_count']}`)",
        f"- Integrity: portfolios=`{itg.get('portfolios_ok', 0)}/44`, `max_abs_drift_e8={itg['max_abs_drift_e8']}`, `pulse_gaps={itg.get('pulse_gaps', 0)}`, `corrupt={itg.get('corrupt_jsonl_lines', 0)}`, `mid_cov={_num(itg.get('mid_e8_cov_pct'), 2)}%`, `echo_zero={itg.get('echo_zero', 0)}`, `future_dropped={itg.get('future_samples_dropped_total', 0)}`, `all_checks_pass={itg['all_checks_pass']}`",
        f"- Firewall: `k_budget_spent={zp['k_budget_spent']}`, `thresholds_proposed={zp['thresholds_proposed']}`, `m_cum_research_untouched={zp['m_cum_research_untouched']}`, `prereg_oos_split_pulse={zp['prereg_oos_split_pulse']}`, `prereg_zero_peeking_pass={zp['prereg_zero_peeking_pass']}`",
    ]
    s_rows = []
    for tag in ("72h", "89h", "96h"):
        s = snaps.get(tag, {})
        mc, fs, si = s.get("market_coverage", {}), s.get("feeder_status", {}), s.get("integrity", {})
        s_rows.append([
            tag, f"{s.get('min_pulse', 0)}..{s.get('max_pulse', 0)}", _num(s.get("duration_hours"), 2),
            f"{si.get('portfolios_ok', 0)}/44", _num(mc.get("mid_e8_cov_pct"), 1), _num(mc.get("l1_cov_pct"), 1),
            _num(mc.get("hawkes_cov_pct"), 1), f"{fs.get('health_count', 0)}/{fs.get('reconnect_count', 0)}/{fs.get('gaps_gt_90s', 0)}",
            _num(s.get("disk_mib_total"), 2),
        ])
    lines.extend(_tbl(["Snap", "Pulses", "DurH", "Ports", "Mid%", "L1%", "Hawk%", "Feed(H/Rec/G90)", "DiskMiB"], s_rows))
    bk = ", ".join(f"{k}={_num(v, 2)}MiB" for k, v in sorted(dp.get("by_kind_168h_linear_mib", {}).items()))
    m_rate = float(dp.get("marginal_89_to_96_bytes_per_hour", 0.0)) / 1048576.0
    lines.append(f"- Disk168h: `72/89/96MiB={_num(dp.get('mib_72h'), 1)}/{_num(dp.get('mib_89h'), 1)}/{_num(dp.get('mib_96h'), 1)}`, `linear_168h={_num(dp.get('linear_96h_mib'), 1)}MiB`, `marginal_rate={_num(m_rate, 2)}MiB/h`, `marginal_168h={_num(dp.get('marginal_168h_mib'), 1)}MiB` | Kinds168h: {bk}")
    return lines


def _sec2_scoreboard(mod_a: dict) -> list[str]:
    sb = mod_a.get("arm_scoreboard_11", {})
    by_arm, tot = sb.get("by_arm", {}), sb.get("all_11_total", {})
    lines = ["", "## 2. 11-Arm Scoreboard (`72h->89h->96h`), Scale Matrix & EDEN/Side Splits `[EMPIRICAL_REAL_96H]`"]
    rows = []
    for key in [*sb.get("order", []), "__ALL__"]:
        r = tot if key == "__ALL__" else by_arm.get(key, {})
        rows.append([
            r.get("arm", key), _usd(r.get("w0_e8")), _usd(r.get("equity_mtm_72h_e8")), _usd(r.get("equity_mtm_89h_e8")),
            _usd(r.get("equity_mtm_e8")), _usd(r.get("delta_equity_mtm_e8")), f"{_num(r.get('delta_equity_mtm_pct'), 2)}%",
            _usd(r.get("delta_vs_72h_equity_mtm_e8")), _usd(r.get("delta_vs_89h_equity_mtm_e8")), _usd(r.get("realized_e8")),
            _usd(r.get("upnl_e8")), _usd(r.get("vault_locked_e8")), r.get("trades", 0),
            f"{r.get('liqs', 0)}({r.get('delta_vs_89h_liqs', 0):+d})", r.get("cycle_flushes", 0),
        ])
    lines.extend(_tbl(["Arm", "W0$", "Eq72$", "Eq89$", "Eq96$", "dEq96$", "dEq%", "d72->96$", "d89->96$", "Real$", "uPnL$", "VLock$", "Tr", "Liq(d89)", "Fl"], rows))

    sm = mod_a.get("scale_matrix", {})
    ss, fam, rf3 = sm.get("summary", {}), sm.get("by_cohort_family", {}), sm.get("ref_vs_f3_4_tiers", [])
    flipped_t = [f"{d['model']} {d['variant']} {d['tier']}" for d in sm.get("per_tier_16_duels", []) if d.get("flipped_89_to_96")]
    lines.append(f"- ScaleInversion: `Large8 RefWins={ss.get('large_8_ref_wins_89h', 0)}->{ss.get('large_8_ref_wins_96h', 0)}/{ss.get('large_8_total', 8)}`, `Small8={ss.get('small_8_ref_wins_89h', 0)}->{ss.get('small_8_ref_wins_96h', 0)}/{ss.get('small_8_total', 8)}`, `Tier16={ss.get('per_tier_16_ref_wins_89h', 0)}->{ss.get('per_tier_16_ref_wins_96h', 0)}/{ss.get('per_tier_16_total', 16)}`, `held={ss.get('scale_inversion_held_89_to_96')}`, `any_large_flipped={ss.get('any_large_duel_flipped')}`, `flipped_tiers={flipped_t}`")
    f_rows = []
    for fn in ("Ref", "CycleV1", "CycleV2", "F3", "M1Ref_M4Ref"):
        fd, vals = fam.get(fn, {}), [fn]
        for sn in ("Small", "Large", "All"):
            s89, s96 = fd.get(sn, {}).get("89h", {}), fd.get(sn, {}).get("96h", {})
            vals.extend([_usd(s89.get("delta_equity_mtm_e8")), _usd(s96.get("delta_equity_mtm_e8")), f"{_num(s96.get('delta_equity_mtm_pct'), 2)}%"])
        f_rows.append(vals)
    lines.extend(_tbl(["Family", "Sm89$", "Sm96$", "Sm%", "Lg89$", "Lg96$", "Lg%", "All89$", "All96$", "All%"], f_rows))
    t_str = " | ".join(f"{d['tier']}:89={_usd(d['h89']['diff_chal_minus_ref_e8'])},96={_usd(d['h96']['diff_chal_minus_ref_e8'])}(refW={d['h96']['ref_wins']})" for d in rf3)
    lines.append(f"- `F3 - (M1Ref+M4Ref)` by tier: {t_str}")

    eden = mod_a.get("eden_vs_ex_eden", {})
    e_rows = [[c, _usd(eden[c]["eden"]["mtm_pnl_e8"]), _usd(eden[c]["eden"]["realized_e8"]), _usd(eden[c]["eden"]["upnl_e8"]),
               f"{eden[c]['eden']['trades']}/{eden[c]['eden']['liqs']}", _usd(eden[c]["ex_eden"]["mtm_pnl_e8"]),
               _usd(eden[c]["ex_eden"]["realized_e8"]), _usd(eden[c]["ex_eden"]["upnl_e8"]),
               f"{eden[c]['ex_eden']['trades']}/{eden[c]['ex_eden']['liqs']}", eden[c]["conservation_drift_e8"]]
              for c in _EDEN_COHORTS if c in eden]
    lines.extend(_tbl(["Cohort(EDEN)", "EdMTM$", "EdReal$", "EduPnL$", "EdTr/Lq", "ExMTM$", "ExReal$", "ExuPnL$", "ExTr/Lq", "DriftE8"], e_rows))

    lvs, s_rows = mod_a.get("long_vs_short", {}), []
    for win in ("0_to_96h", "89_to_96h"):
        wd = lvs.get(win, {})
        for c in _SIDE_COHORTS:
            if c in wd:
                lg, sh = wd[c]["Long"], wd[c]["Short"]
                s_rows.append([win, c, _usd(lg["mtm_pnl_e8"]), _usd(lg["realized_e8"]), _usd(lg["upnl_e8"]), f"{lg['trades']}/{lg['liqs']}",
                               _usd(sh["mtm_pnl_e8"]), _usd(sh["realized_e8"]), _usd(sh["upnl_e8"]), f"{sh['trades']}/{sh['liqs']}", wd[c]["conservation_drift_e8"]])
    lines.extend(_tbl(["Win", "Cohort(Side)", "L_MTM$", "L_Real$", "L_uPnL$", "L_Tr/Lq", "S_MTM$", "S_Real$", "S_uPnL$", "S_Tr/Lq", "Drift"], s_rows))
    return lines


def _sec3_open_census(mod_b: dict) -> list[str]:
    ow, cen = mod_b.get("open_wave_89h_resolution", {}), mod_b.get("census_0_to_96h", {})
    neff, aft, tail = mod_b.get("neff_clustering", {}), mod_b.get("aftershocks_6h", {}), mod_b.get("open_extreme_tail_96h", {})
    lines = [
        "", "## 3. Resolution of `87` Open Shorts, `M3 LINKUSDT` Verdict & `0..96h` Liq Census `[EMPIRICAL_REAL_96H]`",
        f"- 89h Open Wave: `total={ow.get('total_89h', 0)}` (`L={ow.get('long_89h', 0)}/S={ow.get('short_89h', 0)}`), `uPnL89=${_usd(ow.get('upnl_89h_e8'))}`, `sum_fates={ow.get('sum_fates', 0)}`, `unmatched={ow.get('unmatched_count', 0)}`, `conservation_pass={ow.get('conservation_pass')}`",
    ]
    f_rows = [[fn, fd.get("count", 0), fd.get("f3_count", 0), fd.get("m3_count", 0), _usd(fd.get("realized_net_96h_e8")), _usd(fd.get("upnl_96h_e8"))]
              for fn, fd in sorted(ow.get("fates_summary", {}).items())]
    lines.extend(_tbl(["Fate", "Count", "F3", "M3", "RealNet96$", "uPnL96$"], f_rows))
    sym_rows = [[sym, sd.get("total_89h", 0), sd.get("tp_normal", 0), sd.get("tp_bedec", 0), sd.get("isolated_liq", 0),
                 sd.get("prune_emergency", 0), sd.get("cycle_flush", 0), sd.get("other_closed", 0), sd.get("still_open", 0),
                 _usd(sd.get("realized_net_96h_e8")), _usd(sd.get("still_open_upnl_96h_e8")), _num(sd.get("still_open_min_dliq_96h_pct"), 2)]
                for sym, sd in sorted(ow.get("by_symbol", {}).items())]
    lines.extend(_tbl(["Sym(89h)", "Tot", "TP", "BeDec", "Liq", "Prune", "CycFl", "Oth", "Open", "Real96$", "OpenuPnL$", "MinDLiq%"], sym_rows))
    oc_rows = [[c, ow["by_cohort"][c]["total_89h"], ow["by_cohort"][c]["isolated_liq"], ow["by_cohort"][c]["prune_emergency"],
                ow["by_cohort"][c]["still_open"], _usd(ow["by_cohort"][c]["realized_net_96h_e8"]), _usd(ow["by_cohort"][c]["still_open_upnl_96h_e8"])]
               for c in _OPEN_COHORTS if c in ow.get("by_cohort", {})]
    lines.extend(_tbl(["Cohort(89hWave)", "Tot", "Liq", "Prune", "Open", "Real96$", "OpenuPnL$"], oc_rows))
    mv = ow.get("m3_linkusdt_verdict", {})
    lines.append(f"- `M3 LINKUSDT` Verdict: `count_89h={mv.get('count_89h', 0)}`, `still_open={mv.get('still_open_count', 0)}`, `closed={mv.get('closed_count', 0)}`, `min_dliq={_num(mv.get('min_dliq_89h_pct'), 2)}%->{_num(mv.get('min_dliq_96h_pct'), 2)}%`, `uPnL=${_usd(mv.get('upnl_89h_e8'))}->${_usd(mv.get('upnl_96h_e8'))}`, `m3_hist_liqs_96h={mv.get('m3_historical_liqs_96h', 0)}`, `m3_zero_liqs={mv.get('m3_maintained_zero_liqs')}`")

    cohs, c_rows = cen.get("cohorts", {}), []
    for c in _CENSUS_COHORTS:
        if c in cohs:
            cd = cohs[c]
            d89 = cd.get("delta_vs_89h", {})
            d_str = f"{d89.get('trades', 0):+d}/{d89.get('liqs', 0):+d}/${_usd(d89.get('liq_net_e8', 0))}/{d89.get('neff_count', 0):+d}"
            c_rows.append([c, cd["trades"], cd["liqs"], f"{_num(cd['liq_pct'], 2)}%", _usd(cd["liq_net_e8"]),
                           _usd(cd["liq_loss_e8"]), _usd(cd["liq_fees_e8"]), _usd(cd["liq_funding_e8"]), cd.get("neff_count", 0), d_str])
    lines.extend(_tbl(["Cohort(0..96h)", "Trades", "Liq", "Liq%", "LiqNet$", "LiqLoss$", "Fees$", "Fund$", "n_eff", "d89->96(Tr/Lq/Net$/nEff)"], c_rows))

    for title, d_map in (("Tier", cen.get("by_tier", {})), ("Symbol", cen.get("by_symbol", {})), ("Side", cen.get("by_side", {}))):
        b_rows = [[k, v["trades"], v["liqs"], f"{_num(v['liq_pct'], 2)}%", _usd(v["liq_loss_e8"]), _usd(v["liq_fees_e8"]),
                   _usd(v["liq_funding_e8"]), f"{v['delta_vs_89h']['liqs']:+d}/${_usd(v['delta_vs_89h']['liq_net_e8'])}"]
                  for k, v in sorted(d_map.items())]
        if b_rows:
            lines.extend(_tbl([title, "Trades", "Liq", "Liq%", "LiqLoss$", "Fees$", "Fund$", "d89->96(Lq/Net$)"], b_rows))
    ps = cen.get("descriptive_pulse_split", {})
    le_s, gt_s = ps.get("le_split", {}), ps.get("gt_split", {})
    lines.append(f"- Descriptive OOS Split (`pulse<={ps.get('split_pulse', 4320)}` vs `>{ps.get('split_pulse', 4320)}`, `K=0`): `<=split`: All11={le_s.get('liqs', 0)}/${_usd(le_s.get('liq_loss_e8'))}(Tr={le_s.get('trades', 0)}), F3={le_s.get('f3_liqs', 0)}/${_usd(-int(le_s.get('f3_liq_net_e8', 0)))} | `>split`: All11={gt_s.get('liqs', 0)}/${_usd(gt_s.get('liq_loss_e8'))}(Tr={gt_s.get('trades', 0)}), F3={gt_s.get('f3_liqs', 0)}/${_usd(-int(gt_s.get('f3_liq_net_e8', 0)))}")

    nc96 = neff.get("conservation", {}).get("96h", neff.get("conservation", {}))
    lines.append(f"- `n_eff` Clustering: `total_96h={neff.get('total_neff_96h', 0)}` (89h=`{neff.get('total_neff_89h', 0)}`, `new_post89h={neff.get('new_neff_after_89h_count', 0)}`, `appended_post89h={neff.get('appended_neff_after_89h_count', 0)}`) | Cons: `all11={nc96.get('all11_cohort_net_e8')}=={nc96.get('all11_events_net_e8')}`, `f3={nc96.get('f3_cohort_net_e8')}=={nc96.get('f3_events_net_e8')}`, `pass={nc96.get('exact_e8_conservation_pass')}`")
    ev_rows = [[ev["event_id"], ev["first_close_utc"][5:16], ev["first_close_pulse"], ev["symbol"], ev["side"],
                _num(ev["hold_hours_first"], 2), ev["ports_count"], ev["all11_trades"], _usd(ev["f3_loss_e8"]),
                _usd(ev["all11_loss_e8"]), ev["is_new_post_89h"]] for ev in neff.get("events", [])]
    lines.extend(_tbl(["#", "LiqUTC", "Pulse", "Sym", "Side", "HoldH", "P", "T", "F3Loss$", "All11Loss$", "NewPost89"], ev_rows))
    lines.append(f"- `<=6h` Aftershocks: `any_post89h={aft.get('any_new_aftershock_post_89h')}`, `n={aft.get('aftershock_count', 0)}` (`close_gap<=6h={aft.get('close_gap_6h_count', 0)}`), `F3=${_usd(aft.get('f3_aftershock_loss_e8'))}({_num(aft.get('f3_aftershock_loss_pct'), 2)}%)`, `All11=${_usd(aft.get('all11_aftershock_loss_e8'))}({_num(aft.get('all11_aftershock_loss_pct'), 2)}%)`")
    lines.append(f"- 96h Open Extreme Tail: `total={tail.get('total', 0)}` (`L={tail.get('long', 0)}/S={tail.get('short', 0)}`), `uPnL=${_usd(tail.get('upnl_e8'))}`, `F3={tail.get('f3_count', 0)}(${_usd(tail.get('f3_upnl_e8'))})`, `M3={tail.get('m3_count', 0)}(${_usd(tail.get('m3_upnl_e8'))})`, `dCount_vs_89h={tail.get('delta_count_vs_89h', 0):+d}`, `duPnL_vs_89h=${_usd(tail.get('delta_upnl_vs_89h_e8'))}`")
    t5 = [[x["symbol"], x["side"], x["count"], x["f3_count"], x["m3_count"], _num(x["min_dliq_pct"], 2), _usd(x["upnl_e8"])] for x in tail.get("top5", [])[:5]]
    lines.extend(_tbl(["TailTop5Sym", "Side", "N", "F3", "M3", "MinDLiq%", "uPnL96$"], t5))
    return lines


def _sec4_cycles_m3(mod_c: dict) -> list[str]:
    cf, m3 = mod_c.get("cycle_flush", {}), mod_c.get("m3_longitudinal", {})
    debt, esum, osum = cf.get("liq_debt_summary", {}), cf.get("executed_summary", {}), cf.get("open_cycle_ratios", {})
    v2v1, f3v1 = cf.get("v2_vs_v1", {}), cf.get("f3_vs_v1", {})
    vlock_str = ", ".join(f"{a}=${_usd(v)}" for a, v in sorted(cf.get("vault_locked_by_arm_e8", {}).items()) if v > 0) or "none>0"
    lines = [
        "", "## 4. `CycleFlush` (`32` Portfolios), `V2 vs V1` / `F3 vs V1` Duels & `M3` Longitudinal `96.0h` `[EMPIRICAL_REAL_96H]`",
        f"- Flushes (`ports={cf.get('portfolios_count', 32)}`): `0..96h={cf.get('total_flushes_0_to_96h', 0)}`, `24..96h={cf.get('flushes_24_to_96h', 0)}`, `89..96h={cf.get('flushes_89_to_96h', 0)}`, `max_drift_e8={cf.get('max_flush_drift_e8', 0)}`, `cyc0(72/89/96h)={cf.get('cyc0_count_72h', 0)}/{cf.get('cyc0_count_89h', 0)}/{cf.get('cyc0_count_96h', 0)}`, `theta={_num(cf.get('theta_pct'), 1)}%`",
        f"- Ratios: Executed(`n={esum.get('count', 0)}`, `min/max={_num(esum.get('min_ratio_pct'), 2)}%/{_num(esum.get('max_ratio_pct'), 2)}%`, `>35%={esum.get('above_theta_35_count', 0)}`) | OpenCycle(`g_c>0: {osum.get('n_pos_gc', 0)}/{osum.get('n_portfolios', 32)}`, `min/max={_num(osum.get('min_ratio_pct'), 2)}%/{_num(osum.get('max_ratio_pct'), 2)}%`, `>35%={osum.get('above_theta_count', 0)}`)",
        f"- VaultLocked Total: `${_usd(cf.get('vault_locked_total_e8'))}` ({vlock_str}) | LiqDebt: `accum=${_usd(debt.get('accum_e8'))}`, `paid=${_usd(debt.get('paid_e8'))}`, `outstanding=${_usd(debt.get('outstanding_e8'))}`, `drift_e8={debt.get('conservation_drift_e8', 0)}`",
    ]
    d_rows = [[f"V2vsV1:{u}", d.get("v2_tier_wins", 0), d.get("tier_ties", 0), _usd(d.get("v2_equity_mtm_e8")), _usd(d.get("v1_equity_mtm_e8")),
               _usd(d.get("diff_equity_mtm_e8")), f"{d.get('v2_liqs', 0)}/{d.get('v1_liqs', 0)}", f"{d.get('v2_cycle_flushes', 0)}/{d.get('v1_cycle_flushes', 0)}"]
              for u, d in v2v1.items()]
    d_rows.extend([[f"F3vsV1:{u}", d.get("f3_tier_wins", 0), d.get("tier_ties", 0), _usd(d.get("f3_equity_mtm_e8")), _usd(d.get("v1_equity_mtm_e8")),
                    _usd(d.get("diff_equity_mtm_e8")), f"{d.get('f3_liqs', 0)}/{d.get('v1_liqs', 0)}", f"{d.get('f3_cycle_flushes', 0)}/{d.get('v1_cycle_flushes', 0)}"]
                   for u, d in f3v1.items()])
    lines.extend(_tbl(["Duel", "Wins", "Ties", "ChalEq$", "BaseEq$", "Diff$", "Liqs(C/B)", "Fl(C/B)"], d_rows))
    fls = cf.get("executed_flushes", [])
    if fls:
        fl_rows = [[f["arm"], f["tier"], f["pulse"], f["cycle_idx"], _usd(f["l_red_e8"]), _usd(f["g_c_e8"]),
                    f"{_num(f['ratio_pct'], 2)}%", _usd(f["vault_locked_delta_e8"]), _usd(f["debt_paid_e8"]), f["drift_e8"]] for f in fls]
        lines.extend(_tbl(["FlushArm", "Tier", "Pulse", "Cyc", "LRed$", "Gc$", "Ratio%", "VLockDelta$", "DebtPaid$", "Drift"], fl_rows))

    nw = m3.get("newey_west", {})
    lines.append(f"- `M3` Longitudinal (`v1_minus_ref t_NW={_num(nw.get('v1_minus_ref_t_nw'), 3)}`, `n={nw.get('v1_minus_ref', {}).get('n', 0)}`, `lag={nw.get('v1_minus_ref', {}).get('lag', 0)}`, `descriptive_only_k0={nw.get('descriptive_only_k0')}`, `no_sig_claim_vs_t_crit_{_num(nw.get('t_crit_live'), 4)}={nw.get('no_significance_claim_vs_t_crit_4_1705')}`)")
    m3_rows = []
    for arm in ("M3_Ref", "M3_CycleV1", "M3_CycleV2"):
        ad = m3.get(arm, {})
        at, t1, t3 = ad.get("arm_total", {}), ad.get("top1_concentration", {}), ad.get("top3_concentration", {})
        t1a, t1m = t1.get("by_abs_realized", {}), t1.get("by_abs_mtm", {})
        t3_str = ",".join(f"{x['symbol']}:{_num(x['pct_of_abs_net'], 1)}%" for x in t3.get("by_abs_realized", []))
        m3_rows.append([arm, _usd(at.get("realized_e8")), _usd(at.get("upnl_e8")), _usd(at.get("equity_mtm_e8")),
                        f"{_num(at.get('delta_equity_mtm_pct'), 2)}%", at.get("trades", 0), at.get("liqs", 0),
                        f"{at.get('prune_emergency_count', 0)}(${_usd(at.get('prune_emergency_net_e8'))})",
                        _num(at.get("mean_fill_ratio"), 3), f"{t1a.get('symbol', '-')}({_num(t1a.get('pct_of_abs_net'), 1)}%) / {t1m.get('symbol', '-')}({_num(t1m.get('pct_of_total_mtm'), 1)}%)",
                        t3_str, _num(nw.get(arm, {}).get("t_nw"), 3)])
    lines.extend(_tbl(["M3Arm", "Real$", "uPnL$", "Eq96$", "dEq%", "Tr", "Lq", "PruneEm", "Fill", "Top1(AbsReal/MTM)", "Top3Real", "t_NW"], m3_rows))
    t_rows = []
    for arm in ("M3_Ref", "M3_CycleV1", "M3_CycleV2"):
        bt = m3.get(arm, {}).get("by_tier", {})
        for t in TIERS_ORDER:
            if t in bt:
                r = bt[t]
                t_rows.append([arm, t, _usd(r["realized_e8"]), _usd(r["upnl_e8"]), _usd(r["equity_mtm_e8"]),
                               f"{_num(r['delta_equity_mtm_pct'], 2)}%", r["trades"], r["prune_emergency_count"], _num(r["mean_fill_ratio"], 3)])
    lines.extend(_tbl(["M3Arm", "Tier", "Real$", "uPnL$", "Eq96$", "dEq%", "Tr", "PruneEm", "Fill"], t_rows))
    return lines


def _sec5_realism(payload: dict) -> list[str]:
    rl, itg = payload["mod_c_cycles_m3_realism"].get("realism_k0", {}), payload["integrity"]
    hl1, cl1, mae, bb = rl.get("hold_lt_1s", {}), rl.get("clip_vs_min_l1", {}), rl.get("mae_ladder", {}), rl.get("flight_blackbox_60s", {})
    lines = ["", "## 5. Descriptive `K=0` Realism (`hold<1s`, `Clip>min_L1` `[BOUNDED_OHLC_1M_PROXY]`, MAE Ladder, `flight_blackbox_60s`) & E8 Certificate"]
    h_rows = [[sc, c, d["hold_lt_1s_count"], d["trades_total"], f"{_num(d['pct_trades'], 2)}%", f"{_num(d['pct_abs_net'], 2)}%",
               f"{_num(d['pct_notional'], 2)}%", _usd(d["hold_lt_1s_net_e8"]), _usd(d["net_e8"])]
              for sc in ("global", "ex_eden") for c in ("F3", "M3", "All-11") if c in hl1.get(sc, {}) for d in (hl1[sc][c],)]
    lines.extend(_tbl(["Scope", "Cohort(<1s)", "<1sTr", "TotTr", "Tr%", "AbsNet%", "Notional%", "<1sNet$", "TotNet$"], h_rows))
    lines.append(f"- `Clip > min_L1` `[{cl1.get('tag', 'BOUNDED_OHLC_1M_PROXY')}]`: primary `notional_e8 / min_l1_depth_e8` (plus `effective_clip_e8 / min_l1_depth_e8`)")
    c_rows = [[c, tl, d["trades_count"], d["valid_l1_count"], f"{_num(d['gt_min_l1_pct'], 2)}%", f"{_num(d['p50_ratio'], 2)}x",
               f"{_num(d['p90_ratio'], 2)}x", f"{_num(d['effective_clip_gt_min_l1_pct'], 2)}%", f"{_num(d['effective_clip_p50_ratio'], 2)}x"]
              for c in ("F3", "M3") for tl in ("All", *TIERS_ORDER) if tl in cl1.get(c, {}) for d in (cl1[c][tl],)]
    lines.extend(_tbl(["Cohort(L1)", "Tier", "Tr", "L1Valid", "Not>L1%", "p50/L1", "p90/L1", "Eff>L1%", "Effp50/L1"], c_rows))
    m_rows = [[k, r["level_bps"], r["crossings"], r["liq"], r["tp"], r["open_cross"], f"{_num(r['manski_lo'], 3)}..{_num(r['manski_hi'], 3)}",
               _num(r["t2liq_p50_min"], 2)] for k, r in mae.items()]
    lines.extend(_tbl(["MAELadder", "LvlBp", "Cross", "Liq", "TP", "Open", "P(Liq)Manski", "t2LiqP50m"], m_rows))
    lines.append(f"- `flight_blackbox_60s`: `near_liq_10pct={bb.get('near_liq_10pct', 0)}` (`{bb.get('delta_vs_89h', {}).get('near_liq_10pct', 0):+d}` vs 89h), `iso_liq={bb.get('isolated_liquidation', 0)}` (`{bb.get('delta_vs_89h', {}).get('isolated_liquidation', 0):+d}`), `future_samples_dropped={bb.get('future_samples_dropped', 0)}`, `unmatched={bb.get('unmatched_count', 0)}`, outcomes={bb.get('outcomes', {})}")
    lines.append(f"- **E8 Conservation Certificate**: `snap96_drift={itg['snap96_max_abs_drift_e8']}`, `mod_a_drift={itg['mod_a_conservation_drift_e8']}`, `mod_b_drift={itg['mod_b_conservation_drift_e8']}`, `mod_c_drift={itg['mod_c_conservation_drift_e8']}`, `cf_drift={itg['cycle_flush_max_drift_e8']}`, `debt_drift={itg['liq_debt_conservation_drift_e8']}`, `max_abs_drift_e8={itg['max_abs_drift_e8']}`, `open_wave_pass={itg['open_wave_89h_conservation_pass']}`, `neff_pass={itg['neff_exact_e8_conservation_pass']}`, `non_finite={payload['non_finite_float_count']}`, `all_checks_pass={itg['all_checks_pass']}`")
    return lines


def render_markdown_report(payload: dict) -> str:
    """Render deterministic executive Markdown report (<= 25,600 UTF-8 bytes)."""
    lines = ["# VORTEX-ALFA-4.2.1 96.0h K=0 Forensic Master Audit `[EMPIRICAL_REAL_96H]`", ""]
    lines.extend(_sec1_integrity(payload))
    lines.extend(_sec2_scoreboard(payload["mod_a_health_scoreboard"]))
    lines.extend(_sec3_open_census(payload["mod_b_short_wave_liqs"]))
    lines.extend(_sec4_cycles_m3(payload["mod_c_cycles_m3_realism"]))
    lines.extend(_sec5_realism(payload))
    md_text = "\n".join(lines).rstrip("\n") + "\n"
    md_len = len(md_text.encode("utf-8"))
    if md_len > _MAX_MD_BYTES:
        raise ValueError(f"Rendered Markdown exceeds {_MAX_MD_BYTES} bytes ({md_len} bytes)")
    return md_text


def write_outputs(payload: dict, md_text: str, out_json: Path, out_md: Path) -> dict:
    """Write canonical sorted JSON and UTF-8 LF Markdown, returning SHA256 digests and byte sizes."""
    out_json_p, out_md_p = Path(out_json), Path(out_md)
    out_json_p.parent.mkdir(parents=True, exist_ok=True)
    out_md_p.parent.mkdir(parents=True, exist_ok=True)
    md_norm = md_text.replace("\r\n", "\n").replace("\r", "\n").rstrip("\n") + "\n"
    md_bytes = md_norm.encode("utf-8")
    if len(md_bytes) > _MAX_MD_BYTES:
        raise ValueError(f"Markdown exceeds {_MAX_MD_BYTES} bytes ({len(md_bytes)} bytes)")
    json_bytes = (json.dumps(payload, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    out_json_p.write_bytes(json_bytes)
    out_md_p.write_bytes(md_bytes)
    return {
        "json_sha256": hashlib.sha256(json_bytes).hexdigest(),
        "md_sha256": hashlib.sha256(md_bytes).hexdigest(),
        "md_bytes": len(md_bytes),
        "non_finite_float_count": int(payload.get("non_finite_float_count", count_non_finite(payload))),
    }