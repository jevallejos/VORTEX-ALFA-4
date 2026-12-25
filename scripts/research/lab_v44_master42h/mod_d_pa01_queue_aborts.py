"""Module D (Q4) — First Full Forensic Audit of PA-01 post_abort_15s, PA-02 & BC-01."""

from __future__ import annotations

import random
from typing import Any, Callable

from . import (
    ALL_OPERABLE_23, ARM_FAMILY, ARM_ORDER, E8, MASTER_SEED,
    SYMBOL_BLOCK, TIERS, VIP0_MAKER_BPS,
)
from .loader_42h import opt_float, quantile, round_clean, safe_float, safe_int

PA01_REASONS = ("OracleToxic", "AdverseQueueDepletion", "StaleBehindBbo")
PA01_ARMS = ("M3CycleV2", "M5HeavyCycleV2", "M4FortressV3")
WAIT_BUCKETS = (("0-250", 0, 250), ("250-1000", 250, 1000), ("1000-2000", 1000, 2000), ("2000-5000", 2000, 5000), ("5000+", 5000, 10**12))
HOLD_BUCKETS = (("<5m", 0.0, 300.0), ("5m-1h", 300.0, 3600.0), ("1h-8h", 3600.0, 28800.0), (">=8h", 28800.0, 1e18))
RT_MAKER_BPS, E2_HAIRCUT_BPS, BOOT_N, BOOT_SEED_BASE = 2.0 * VIP0_MAKER_BPS, 2.0, 500, MASTER_SEED + 400


def _pct(num: int | float, den: int | float, digits: int = 2) -> float:
    return round_clean(100.0 * num / den, digits) if den > 0 else 0.0


def _mean(vals: list[float], digits: int = 4) -> float | None:
    return round_clean(sum(vals) / len(vals), digits) if vals else None


def _signed_u(ev: dict[str, Any]) -> float:
    return (1.0 if str(ev.get("side") or "") == "Long" else -1.0) * safe_float(ev.get("u_bps"))


def _bucket_metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute core PA-01 unconditional and conditional-on-would-fill metrics."""
    n = len(rows)
    wf = [r for r in rows if r.get("would_fill_ms") is not None]
    mo5 = [v for r in rows if (v := opt_float(r.get("mo_5s_bbo_bps"))) is not None]
    mo15 = [v for r in rows if (v := opt_float(r.get("mo_15s_bbo_bps"))) is not None]
    mfe15 = [safe_float(r.get("mfe_15s_bbo_bps")) for r in rows]
    mae15 = [safe_float(r.get("mae_15s_bbo_bps")) for r in rows]
    wf_mo5 = [v for r in wf if (v := opt_float(r.get("mo_5s_bbo_bps"))) is not None]
    wf_mo15 = [v for r in wf if (v := opt_float(r.get("mo_15s_bbo_bps"))) is not None]
    wf_mfe = [safe_float(r.get("mfe_15s_bbo_bps")) for r in wf]
    wf_mae = [safe_float(r.get("mae_15s_bbo_bps")) for r in wf]
    return {
        "n": n, "would_fill_cnt": len(wf), "would_fill_rate_pct": _pct(len(wf), n),
        "eof_trunc_cnt": sum(1 for r in rows if bool(r.get("eof_truncated"))),
        "mo_5s_mean_bps": _mean(mo5), "mo_5s_med_bps": quantile(mo5, 0.5),
        "mo_15s_mean_bps": _mean(mo15), "mo_15s_med_bps": quantile(mo15, 0.5),
        "mfe_15s_mean_bps": _mean(mfe15), "mfe_15s_med_bps": quantile(mfe15, 0.5),
        "mae_15s_mean_bps": _mean(mae15), "mae_15s_med_bps": quantile(mae15, 0.5),
        "wf_mo_5s_mean_bps": _mean(wf_mo5), "wf_mo_15s_mean_bps": _mean(wf_mo15),
        "wf_mo_15s_med_bps": quantile(wf_mo15, 0.5),
        "wf_mfe_15s_mean_bps": _mean(wf_mfe), "wf_mae_15s_mean_bps": _mean(wf_mae),
    }


def _deciles(rows: list[dict[str, Any]], key_fn: Callable[[dict[str, Any]], float], lo_k: str, hi_k: str) -> list[dict[str, Any]]:
    """Slice rows into 10 deterministic equal-frequency deciles by key_fn."""
    n = len(rows)
    if n == 0:
        return []
    ordered = sorted(rows, key=lambda r: (key_fn(r), safe_int(r.get("ts_ns"))))
    out: list[dict[str, Any]] = []
    for i in range(10):
        chunk = ordered[(i * n) // 10 : ((i + 1) * n) // 10]
        vals = [key_fn(r) for r in chunk]
        out.append({"decile": i + 1, lo_k: round_clean(min(vals), 4) if vals else None, hi_k: round_clean(max(vals), 4) if vals else None, **_bucket_metrics(chunk)})
    return out


def _boot_ci95_mean(vals: list[float], seed: int, n_boot: int = BOOT_N) -> tuple[float | None, float | None]:
    """Deterministic percentile bootstrap 95% CI for sample mean."""
    n = len(vals)
    if n == 0:
        return None, None
    if n == 1:
        v = round_clean(vals[0], 4)
        return v, v
    rng = random.Random(seed)
    means = [sum(rng.choices(vals, k=n)) / n for _ in range(n_boot)]
    return quantile(means, 0.025, 4), quantile(means, 0.975, 4)


def _build_pa01_overview(pa01: list[dict[str, Any]]) -> dict[str, Any]:
    """Build Section 1: PA-01 100% overview and all 7 required stratifications."""
    adv_u = [e for e in pa01 if _signed_u(e) < 0.0]
    fav_u = [e for e in pa01 if _signed_u(e) > 0.0]
    zer_u = [e for e in pa01 if _signed_u(e) == 0.0]
    qr_zero = [e for e in pa01 if safe_float(e.get("q_ratio")) <= 0.0]
    qr_pos = [e for e in pa01 if safe_float(e.get("q_ratio")) > 0.0]
    return {
        "overall": {
            **_bucket_metrics(pa01),
            "arms_covered": sorted({str(e.get("arm") or "") for e in pa01}),
            "symbols_covered": len({str(e.get("symbol") or "") for e in pa01}),
            "tiers_covered": sorted({str(e.get("tier") or "") for e in pa01}),
        },
        "by_reason": {r: _bucket_metrics([e for e in pa01 if str(e.get("reason")) == r]) for r in PA01_REASONS},
        "by_arm": {a: _bucket_metrics([e for e in pa01 if str(e.get("arm")) == a]) for a in PA01_ARMS},
        "by_symbol": {s: {"block": SYMBOL_BLOCK[s], **_bucket_metrics([e for e in pa01 if str(e.get("symbol")) == s])} for s in ALL_OPERABLE_23},
        "by_u_bps_decile": {
            "abs_u_bps_deciles": _deciles(pa01, lambda e: abs(safe_float(e.get("u_bps"))), "min_abs_u_bps", "max_abs_u_bps"),
            "signed_direction_split": {
                "sign_convention": "signed_u = (+1 Long, -1 Short) * u_bps; adverse < 0, favorable > 0",
                "adverse_u_bps": _bucket_metrics(adv_u), "favorable_u_bps": _bucket_metrics(fav_u), "zero_u_bps": _bucket_metrics(zer_u),
            },
            "signed_direction_by_reason": {
                r: {
                    "adverse_u_bps": _bucket_metrics([e for e in pa01 if str(e.get("reason")) == r and _signed_u(e) < 0.0]),
                    "favorable_u_bps": _bucket_metrics([e for e in pa01 if str(e.get("reason")) == r and _signed_u(e) > 0.0]),
                }
                for r in PA01_REASONS
            },
        },
        "by_q_ratio_decile": {
            "q_ratio_eq_0": _bucket_metrics(qr_zero),
            "q_ratio_pos_deciles": _deciles(qr_pos, lambda e: safe_float(e.get("q_ratio")), "min_q_ratio", "max_q_ratio"),
        },
        "by_wait_ms_bucket": {lbl: _bucket_metrics([e for e in pa01 if lo <= safe_int(e.get("wait_ms")) < hi]) for lbl, lo, hi in WAIT_BUCKETS},
    }


def _eval_counterfactual(rows: list[dict[str, Any]], seed: int, note: str = "") -> dict[str, Any]:
    """Evaluate recoverable false aborts, adverse selection avoided, EV_neto E0/E1/E2 & verdict."""
    wf = [e for e in rows if e.get("would_fill_ms") is not None]
    n_tot, n_wf = len(rows), len(wf)
    mo15 = [v for e in wf if (v := opt_float(e.get("mo_15s_bbo_bps"))) is not None]
    n_mo = len(mo15)
    tp12 = sum(1 for e in wf if safe_float(e.get("mfe_15s_bbo_bps")) >= 12.0 and safe_float(e.get("mae_15s_bbo_bps")) > -12.0)
    gt4, lt_neg4 = sum(1 for v in mo15 if v > RT_MAKER_BPS), sum(1 for v in mo15 if v < -RT_MAKER_BPS)
    mae25 = sum(1 for e in wf if safe_float(e.get("mae_15s_bbo_bps")) <= -25.0)
    mae12 = sum(1 for e in wf if safe_float(e.get("mae_15s_bbo_bps")) <= -12.0)

    ev0 = _mean(mo15, 4)
    shift = lambda x, d: round_clean(x - d, 4) if x is not None else None
    ev1, ev2 = shift(ev0, RT_MAKER_BPS), shift(ev0, RT_MAKER_BPS + E2_HAIRCUT_BPS)
    ci0_lo, ci0_hi = _boot_ci95_mean(mo15, seed)
    ci1_lo, ci1_hi = shift(ci0_lo, RT_MAKER_BPS), shift(ci0_hi, RT_MAKER_BPS)
    ci2_lo, ci2_hi = shift(ci0_lo, RT_MAKER_BPS + E2_HAIRCUT_BPS), shift(ci0_hi, RT_MAKER_BPS + E2_HAIRCUT_BPS)
    verdict = "RELAX_CANDIDATE_STAGE2" if (ev1 is not None and ci1_lo is not None and ev1 > 0.0 and ci1_lo > 0.0) else "SCAR_LOCK_PROTECTIVE_ABORT"
    out: dict[str, Any] = {
        "n_total": n_tot, "n_wf": n_wf, "would_fill_rate_pct": _pct(n_wf, n_tot), "n_mo15": n_mo,
        "tp12_proxy_cnt": tp12, "tp12_proxy_pct": _pct(tp12, n_wf),
        "net_pos_mo15_gt4_cnt": gt4, "net_pos_mo15_gt4_pct": _pct(gt4, n_mo),
        "adverse_mo15_lt_neg4_cnt": lt_neg4, "adverse_mo15_lt_neg4_pct": _pct(lt_neg4, n_mo),
        "severe_adverse_mae_le_neg25_cnt": mae25, "severe_adverse_mae_le_neg25_pct": _pct(mae25, n_wf),
        "toxic_adverse_mae_le_neg12_cnt": mae12, "toxic_adverse_mae_le_neg12_pct": _pct(mae12, n_wf),
        "ev_e0_bps": ev0, "e0_boot_ci95": [ci0_lo, ci0_hi],
        "ev_e1_bps": ev1, "e1_boot_ci95": [ci1_lo, ci1_hi],
        "ev_e2_bps": ev2, "e2_boot_ci95": [ci2_lo, ci2_hi],
        "boot_seed": seed, "verdict": verdict,
    }
    if note:
        out["note"] = note
    return out


def _build_false_abort_matrix(pa01: list[dict[str, Any]]) -> dict[str, Any]:
    """Build Section 2: false aborts vs adverse selection, EV E0/E1/E2 & relaxation tests."""
    by_r = {r: [e for e in pa01 if str(e.get("reason") or "") == r] for r in PA01_REASONS}
    ot, aq, sb = by_r["OracleToxic"], by_r["AdverseQueueDepletion"], by_r["StaleBehindBbo"]
    ot_q25 = quantile([abs(safe_float(e.get("u_bps"))) for e in ot], 0.25, 6)
    by_reason = {r: _eval_counterfactual(by_r[r], BOOT_SEED_BASE + i + 1) for i, r in enumerate(PA01_REASONS)}

    cand_defs: list[tuple[str, list[dict[str, Any]], str]] = [
        ("oracle_toxic_abs_u_q1", [e for e in ot if ot_q25 is not None and abs(safe_float(e.get("u_bps"))) <= ot_q25], f"OracleToxic lowest |u_bps| quartile (<= {ot_q25} bp)"),
        ("oracle_toxic_abs_u_lt_2bp", [e for e in ot if abs(safe_float(e.get("u_bps"))) < 2.0], "OracleToxic |u_bps| < 2.0 bp"),
        ("oracle_toxic_abs_u_lt_3bp", [e for e in ot if abs(safe_float(e.get("u_bps"))) < 3.0], "OracleToxic |u_bps| < 3.0 bp"),
        ("oracle_toxic_abs_u_lt_5bp", [e for e in ot if abs(safe_float(e.get("u_bps"))) < 5.0], "OracleToxic |u_bps| < 5.0 bp"),
        ("oracle_toxic_favorable_signed_u", [e for e in ot if _signed_u(e) > 0.0], "OracleToxic fired with favorable signed u_bps (TFI-triggered)"),
        ("adverse_qd_q_ratio_ge_050", [e for e in aq if safe_float(e.get("q_ratio")) >= 0.50], "Infeasible under deployed green_opt rule (q_ratio < 0.40)"),
        ("adverse_qd_q_ratio_ge_070", [e for e in aq if safe_float(e.get("q_ratio")) >= 0.70], "Infeasible under deployed green_opt rule (q_ratio < 0.40)"),
        ("adverse_qd_q_ratio_ge_025", [e for e in aq if safe_float(e.get("q_ratio")) >= 0.25], "Actual upper band q_ratio in [0.25, 0.40) under green_opt"),
        ("adverse_qd_wait_ms_le_500", [e for e in aq if safe_int(e.get("wait_ms")) <= 500], "AdverseQueueDepletion wait_ms <= 500 ms"),
        ("stale_bbo_wait_ms_le_2500", [e for e in sb if safe_int(e.get("wait_ms")) <= 2500], "StaleBehindBbo wait_ms <= 2500 ms"),
        ("stale_bbo_abs_u_lt_2bp", [e for e in sb if abs(safe_float(e.get("u_bps"))) < 2.0], "StaleBehindBbo |u_bps| < 2.0 bp"),
        ("stale_bbo_favorable_signed_u", [e for e in sb if _signed_u(e) > 0.0], "StaleBehindBbo favorable signed u_bps > 0"),
    ]
    cands = {k: _eval_counterfactual(rows, BOOT_SEED_BASE + 10 + i, note) for i, (k, rows, note) in enumerate(cand_defs)}
    passed = [k for k, v in cands.items() if v["verdict"] == "RELAX_CANDIDATE_STAGE2"]
    return {
        "assumptions": {
            "rt_maker_fee_bps": RT_MAKER_BPS, "e2_conservative_haircut_bps": E2_HAIRCUT_BPS,
            "n_boot": BOOT_N, "base_seed": BOOT_SEED_BASE, "relax_gate": "EV_E1 > 0.0 AND e1_boot_ci95_lo > 0.0",
        },
        "overall": _eval_counterfactual(pa01, BOOT_SEED_BASE),
        "by_reason": by_reason, "candidate_relaxations": cands,
        "summary_verdicts": {
            "by_reason": {r: by_reason[r]["verdict"] for r in PA01_REASONS},
            "any_relax_candidate_passed": bool(passed), "passed_candidates": passed,
        },
    }


def _agg_pa02(rows: list[dict[str, Any]]) -> dict[str, Any]:
    st = sum(safe_int(s.get("stale_entry_cancels_count")) for s in rows)
    po = sum(safe_int(s.get("post_only_rejects_count")) for s in rows)
    qa = sum(safe_int(s.get("queue_aborts_count")) for s in rows)
    tc = sum(safe_int(s.get("trades_closed")) for s in rows)
    return {
        "portfolios": len(rows), "stale_entry_cancels": st, "post_only_rejects": po,
        "queue_aborts": qa, "trades_closed": tc,
        "stale_per_trade": round_clean(st / max(tc, 1), 3), "post_only_per_trade": round_clean(po / max(tc, 1), 3),
    }


def _build_pa02_and_bc01(dataset: dict[str, Any]) -> dict[str, Any]:
    """Build Section 3: PA-02 stale/post-only aggregation and BC-01 zombie congestion audit."""
    snaps = dataset["latest_state"].get("snapshots") or []
    pa02 = {
        "global": _agg_pa02(snaps),
        "by_family": {f: _agg_pa02([s for s in snaps if ARM_FAMILY.get(str(s.get("arm") or "")) == f]) for f in ("M3", "M5", "M4")},
        "by_arm": {a: _agg_pa02([s for s in snaps if str(s.get("arm") or "") == a]) for a in ARM_ORDER},
        "by_tier": {t: _agg_pa02([s for s in snaps if str(s.get("tier") or "") == t]) for t in TIERS},
    }

    sv_kinds, sv_arm_k = dataset.get("slot_veto_kinds") or {}, dataset.get("slot_veto_by_arm_kind") or {}
    sv_tot = sum(sv_kinds.values())
    sv_by_arm = {
        a: {"total": (sc := safe_int(sv_arm_k.get((a, "slot_cap")))) + (sd := safe_int(sv_arm_k.get((a, "side_cap")))),
            "slot_cap": sc, "side_cap": sd, "slot_cap_pct": _pct(sc, sc + sd)}
        for a in ARM_ORDER
    }
    top_syms = sorted(
        ({"symbol": sym, "block": SYMBOL_BLOCK.get(sym, "UNKNOWN"),
          "total": (ts := safe_int(d.get("slot_cap")) + safe_int(d.get("side_cap"))),
          "slot_cap": safe_int(d.get("slot_cap")), "side_cap": safe_int(d.get("side_cap")), "pct_total": _pct(ts, sv_tot)}
         for sym, d in (dataset.get("slot_veto_by_symbol") or {}).items()),
        key=lambda x: (-x["total"], x["symbol"]),
    )

    trades = dataset.get("trades") or []
    tot_tr, tot_vc = len(trades), sum(safe_int(t.get("vetoes_caused_while_open")) for t in trades)
    hold_map: dict[str, dict[str, Any]] = {}
    for lbl, lo, hi in HOLD_BUCKETS:
        sub = [t for t in trades if lo <= (safe_int(t.get("hold_ns")) / 1e9) < hi]
        vc = sum(safe_int(t.get("vetoes_caused_while_open")) for t in sub)
        wins = sum(1 for t in sub if safe_int(t.get("net_e8")) > 0)
        net_usd = sum(safe_int(t.get("net_e8")) for t in sub) / E8
        hold_map[lbl] = {
            "trades_cnt": len(sub), "trades_pct": _pct(len(sub), tot_tr),
            "vetoes_caused_sum": vc, "vetoes_caused_pct": _pct(vc, tot_vc),
            "vetoes_per_trade": round_clean(vc / max(len(sub), 1), 1), "win_rate_pct": _pct(wins, len(sub)),
            "total_net_usd": round_clean(net_usd, 4), "avg_net_usd": round_clean(net_usd / max(len(sub), 1), 4),
        }
    z1_tr = hold_map["1h-8h"]["trades_cnt"] + hold_map[">=8h"]["trades_cnt"]
    z1_vc = hold_map["1h-8h"]["vetoes_caused_sum"] + hold_map[">=8h"]["vetoes_caused_sum"]
    z8_tr, z8_vc = hold_map[">=8h"]["trades_cnt"], hold_map[">=8h"]["vetoes_caused_sum"]

    g_p2 = pa02["global"]
    tot_entries = g_p2["trades_closed"] + len(dataset.get("open_positions") or [])
    tot_attempts = tot_entries + g_p2["queue_aborts"] + g_p2["stale_entry_cancels"] + g_p2["post_only_rejects"]
    emp_conv = tot_entries / max(tot_attempts, 1)
    n_arms, n_ports = max(safe_int(dataset["meta"].get("arms_count")), 1), max(len(snaps), 1)
    sv_counts = dataset.get("slot_veto_counts") or {}
    by_tier_opp: dict[str, dict[str, Any]] = {}
    for tier in TIERS:
        tr_t = [t for t in trades if str(t.get("tier") or "") == tier]
        vc_t = sum(safe_int(t.get("vetoes_caused_while_open")) for t in tr_t)
        vc_z1 = sum(safe_int(t.get("vetoes_caused_while_open")) for t in tr_t if safe_int(t.get("hold_ns")) >= 3600_000_000_000)
        vc_z8 = sum(safe_int(t.get("vetoes_caused_while_open")) for t in tr_t if safe_int(t.get("hold_ns")) >= 28800_000_000_000)
        sh_z1, sh_z8 = (vc_z1 / vc_t if vc_t > 0 else 0.0), (vc_z8 / vc_t if vc_t > 0 else 0.0)
        sv_t = sum(v for (_, ti), v in sv_counts.items() if ti == tier)
        h_all = [t for t in tr_t if safe_int(t.get("hold_ns")) < 3600_000_000_000]
        h_tp = [t for t in h_all if str(t.get("exit_reason") or "") == "TakeProfitSv"]
        avg_tp = (sum(safe_int(t.get("net_e8")) for t in h_tp) / max(len(h_tp), 1)) / E8
        avg_h = (sum(safe_int(t.get("net_e8")) for t in h_all) / max(len(h_all), 1)) / E8
        z_sv_8, z_sv_1 = sv_t * sh_z8, sv_t * sh_z1
        by_tier_opp[tier] = {
            "dedup_slot_vetoes": sv_t, "zombie_share_ge1h_pct": round_clean(100.0 * sh_z1, 2),
            "zombie_share_ge8h_pct": round_clean(100.0 * sh_z8, 2),
            "est_zombie_dedup_vetoes_ge1h": round_clean(z_sv_1, 1), "est_zombie_dedup_vetoes_ge8h": round_clean(z_sv_8, 1),
            "healthy_tp_cnt": len(h_tp), "avg_healthy_tp_net_usd": round_clean(avg_tp, 4), "avg_healthy_all_net_usd": round_clean(avg_h, 4),
            "base_opp_cost_ge8h_usd": round_clean(z_sv_8 * emp_conv * avg_tp, 2),
            "base_opp_cost_ge1h_usd": round_clean(z_sv_1 * emp_conv * avg_tp, 2),
            "base_per_arm_ge8h_usd": round_clean((z_sv_8 * emp_conv * avg_tp) / n_arms, 2),
        }

    sens: dict[str, dict[str, Any]] = {}
    for sc_name, conv in (("conservative_1pct", 0.01), ("empirical_base", emp_conv), ("moderate_5pct", 0.05), ("upper_10pct", 0.10)):
        c8 = sum(d["est_zombie_dedup_vetoes_ge8h"] * conv * d["avg_healthy_tp_net_usd"] for d in by_tier_opp.values())
        c1 = sum(d["est_zombie_dedup_vetoes_ge1h"] * conv * d["avg_healthy_tp_net_usd"] for d in by_tier_opp.values())
        c8_all = sum(d["est_zombie_dedup_vetoes_ge8h"] * conv * d["avg_healthy_all_net_usd"] for d in by_tier_opp.values())
        sens[sc_name] = {
            "fill_conversion_rate": round_clean(conv, 5), "ge8h_total_64p_usd": round_clean(c8, 2),
            "ge8h_per_portfolio_usd": round_clean(c8 / n_ports, 2), "ge8h_all_healthy_64p_usd": round_clean(c8_all, 2),
            "ge1h_total_64p_usd": round_clean(c1, 2), "ge1h_per_portfolio_usd": round_clean(c1 / n_ports, 2),
        }

    return {
        "pa02_stale_and_post_only": pa02,
        "bc01_slot_veto_and_zombie_congestion": {
            "slot_veto_signal_summary": {
                "total_dedup_events": sv_tot, "dedup_window_secs": 60,
                "by_kind": {k: {"cnt": safe_int(sv_kinds.get(k)), "pct": _pct(safe_int(sv_kinds.get(k)), sv_tot)} for k in ("slot_cap", "side_cap")},
                "raw_tick_slot_cap_vetoes": sum(safe_int((s.get("veto_breakdown") or {}).get("slot_cap")) for s in snaps),
                "raw_tick_imbalance_vetoes": sum(safe_int((s.get("veto_breakdown") or {}).get("imbalance_penalty")) for s in snaps),
                "by_arm": sv_by_arm, "by_tier": {t: sum(v for (_, ti), v in sv_counts.items() if ti == t) for t in TIERS},
                "top_10_symbols": top_syms[:10],
            },
            "vetoes_caused_by_hold_bucket": hold_map,
            "zombie_concentration": {
                "total_closed_trades": tot_tr, "total_vetoes_caused_while_open": tot_vc,
                "zombies_ge1h_trades_cnt": z1_tr, "zombies_ge1h_trades_pct": _pct(z1_tr, tot_tr),
                "zombies_ge1h_vetoes_sum": z1_vc, "zombies_ge1h_vetoes_pct": _pct(z1_vc, tot_vc),
                "zombies_ge8h_trades_cnt": z8_tr, "zombies_ge8h_trades_pct": _pct(z8_tr, tot_tr),
                "zombies_ge8h_vetoes_sum": z8_vc, "zombies_ge8h_vetoes_pct": _pct(z8_vc, tot_vc),
            },
            "opportunity_cost_usd_estimate": {
                "formula": "sum_tier(dedup_slot_vetoes * zombie_veto_share * healthy_fill_conversion * avg_healthy_tp_net_usd)",
                "empirical_fill_conversion": round_clean(emp_conv, 5),
                "empirical_fill_numerator_entries": tot_entries, "empirical_fill_denominator_attempts": tot_attempts,
                "by_tier": by_tier_opp, "sensitivity_band": sens,
                "assumptions_disclosed": [
                    "Uses 60s-deduplicated slot_veto_signal events (not raw tick vetoes or multi-slot vetoes_caused sums) to avoid double counting.",
                    "Zombie veto attribution shares (>=1h, >=8h) are measured per tier from closed trades vetoes_caused_while_open.",
                    "Base fill conversion = empirical filled_entries / (filled_entries + queue_aborts + stale_cancels + post_only_rejects).",
                    "Sensitivity band spans 1%..10% conversion and reports both <1h TakeProfitSv mean and <1h all-trades mean net USD.",
                    "Upper-bound marginal model: assumes freed slots convert independently without added liquidity impact or secondary vetoes.",
                ],
            },
        },
    }


def run_mod_d(dataset: dict[str, Any]) -> dict[str, Any]:
    """Execute Q4: PA-01 post_abort_15s counterfactual audit, PA-02 & BC-01."""
    pa01 = dataset["events_by_type"].get("post_abort_15s") or []
    return {
        "pa01_overview_and_stratification": _build_pa01_overview(pa01),
        "false_aborts_vs_adverse_selection_matrix": _build_false_abort_matrix(pa01),
        "pa02_and_bc01_audit": _build_pa02_and_bc01(dataset),
    }
