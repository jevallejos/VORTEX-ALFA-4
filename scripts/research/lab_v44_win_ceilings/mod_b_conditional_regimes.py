"""Module B: Conditional regime analysis, causal univariate screening, and candidate rule audit."""

from __future__ import annotations

import math
from typing import Any, Callable

from . import CANONICAL_ARMS

EVAL_CELLS: tuple[str, ...] = ("run_10_20", "run_8_15", "run_5_15", "tp_p8", "tp_p12")
FAMILY_CELLS: tuple[str, ...] = ("run_10_20", "run_8_15", "tp_p8")
M3_11_SYMBOLS: frozenset[str] = frozenset(
    ("ADAUSDT", "AVAXUSDT", "DOGEUSDT", "DOTUSDT", "LINKUSDT", "NEARUSDT", "SOLUSDT", "SUIUSDT", "UNIUSDT", "XLMUSDT", "XRPUSDT")
)

RulePred = Callable[[dict[str, Any]], bool]

CANDIDATE_RULES: tuple[tuple[str, str, RulePred], ...] = (
    ("R1_TFI_ER_TREND", "Causal TFI>=0.30 & ER_5m>=0.50 (directional trend)", lambda r: r["signed_exit_tfi_10s"] >= 0.30 and r["exit_er_5m"] >= 0.50),
    ("R2_TFI_THIN_OPP_WALL", "Causal TFI>=0.25 & opp L5<=250x T100 clip (thin opposing wall)", lambda r: r["signed_exit_tfi_10s"] >= 0.25 and r["exit_opp_l5_to_clip_t100"] <= 250.0),
    ("R3_CLEAN_FAST_HIGHVOL", "Hold<=30s & MAE<=5bp & sigma_15m>=50bp (clean fast high-vol)", lambda r: r["hold_secs"] <= 30.0 and r["mae_bps"] <= 5.0 and r["exit_sigma_15m_bps"] >= 50.0),
    ("R4_CLAMPED16_MOMENTUM", "TP clamped at 16bp & signed TFI>0 (capped momentum)", lambda r: r["tp_clamped_16"] == 1 and r["signed_exit_tfi_10s"] > 0.0),
    ("R5_STRONG_OFI_ORACLE_EXIT", "Causal OFI>=0.20 & Binance u_bin>=1bp (exit book+oracle pressure)", lambda r: r["signed_exit_ofi_10s"] >= 0.20 and r["signed_exit_u_bin_bps"] >= 1.0),
    ("R6_NONSUB1S_TFI_POS", "Non-sub1s hold & signed TFI>=0.20 (sustained flow)", lambda r: (not r["is_sub1s"]) and r["signed_exit_tfi_10s"] >= 0.20),
)

_RULE_BY_ID: dict[str, RulePred] = {rid: fn for rid, _, fn in CANDIDATE_RULES}

FEATURE_SPECS: list[tuple[str, str, bool]] = [
    # BG-05
    ("signed_exit_tfi_10s", "BG-05", True), ("exit_er_5m", "BG-05", False),
    ("exit_sigma_15m_bps", "BG-05", False), ("exit_opp_l5_to_clip_t100", "BG-05", True), ("exit_opp_l5_usd", "BG-05", True),
    # BG-02
    ("exit_spread_byb_bps", "BG-02", False), ("signed_exit_ofi_10s", "BG-02", True),
    ("signed_exit_u_bin_bps", "BG-02", True), ("exit_sigma_60s_bps", "BG-02", False),
    # BG-03/Trade Dynamics
    ("hold_secs", "BG-03/Trade Dynamics", False), ("mae_bps", "BG-03/Trade Dynamics", False),
    ("tp_target_bps", "BG-03/Trade Dynamics", False), ("tp_clamped_16", "BG-03/Trade Dynamics", False),
    ("exit_overshoot_bps", "BG-03/Trade Dynamics", False),
    # BG-06
    ("exit_queue_wait_ms", "BG-06", False),
    # BV-03/BV-05
    ("signed_entry_ofi_10s", "BV-03/BV-05", True), ("entry_hawkes_rho", "BV-03/BV-05", False),
    ("entry_spread_bps", "BV-03/BV-05", False), ("signed_entry_basis_bps", "BV-03/BV-05", True),
    ("queue_wait_ms", "BV-03/BV-05", False), ("l1_ratio_at_fill", "BV-03/BV-05", False),
]


def _r(val: float, ndigits: int = 4) -> float:
    """Round finite float cleanly with zero NaN/Inf and no -0.0."""
    if not math.isfinite(val):
        return 0.0
    out = round(val, ndigits)
    return 0.0 if out == 0.0 else out


def _mean(vals: list[float]) -> float:
    """Return arithmetic mean or 0.0 when empty."""
    return (sum(vals) / len(vals)) if vals else 0.0


def _pearson_corr(xs: list[float | None], ys: list[float | None]) -> float:
    """Compute exact finite Pearson correlation over non-None finite pairs."""
    pairs = [
        (float(x), float(y))
        for x, y in zip(xs, ys)
        if x is not None and y is not None and math.isfinite(float(x)) and math.isfinite(float(y))
    ]
    n = len(pairs)
    if n < 2:
        return 0.0
    mx = sum(x for x, _ in pairs) / n
    my = sum(y for _, y in pairs) / n
    vx = sum((x - mx) ** 2 for x, _ in pairs)
    vy = sum((y - my) ** 2 for _, y in pairs)
    if vx <= 0.0 or vy <= 0.0:
        return 0.0
    cov = sum((x - mx) * (y - my) for x, y in pairs)
    return _r(max(-1.0, min(1.0, cov / math.sqrt(vx * vy))), 6)


def _cell_tags(cell_name: str) -> tuple[str, str, str]:
    """Return (hit_field, up_tag, fail_tag) for Matrix A or Matrix B cell."""
    if cell_name.startswith("tp_"):
        return f"{cell_name}_hit", "hit_up", "hit_entry"
    return f"{cell_name}_hit", "plus_b", "minus_a"


def _cell_delta_r(rows: list[dict[str, Any]], cell_name: str, sym_med: dict[str, float], glob_med: float, model: str = "E1") -> list[float]:
    """Lazily delegate per-row DeltaR computation to Mod A for 100% SSOT parity."""
    if not rows:
        return []
    from .mod_a_unconditional_bbo import cell_delta_r_series

    return cell_delta_r_series(rows, cell_name, sym_med, glob_med, model=model, to_mode="measured")


def get_rule_mask(rows: list[dict[str, Any]], rule_id: str) -> list[bool]:
    """Return deterministic boolean trigger mask for a pre-specified candidate rule."""
    if rule_id not in _RULE_BY_ID:
        raise KeyError(f"Unknown candidate rule_id: {rule_id!r}")
    fn = _RULE_BY_ID[rule_id]
    return [bool(fn(r)) for r in rows]


def compute_auc_rank_biserial(values: list[float], labels: list[int]) -> dict[str, float | int]:
    """Compute exact Mann-Whitney U AUC and rank-biserial correlation with average-rank ties."""
    pairs: list[tuple[float, int]] = []
    n_pos = n_neg = 0
    for v, y in zip(values, labels):
        fv = float(v)
        if not math.isfinite(fv) or y not in (0, 1):
            continue
        pairs.append((fv, int(y)))
        n_pos += int(y == 1)
        n_neg += int(y == 0)
    if n_pos == 0 or n_neg == 0:
        return {"n_pos": n_pos, "n_neg": n_neg, "auc": 0.5, "rank_biserial": 0.0}
    pairs.sort(key=lambda t: t[0])
    rank_sum_pos = 0.0
    n, i = len(pairs), 0
    while i < n:
        j = i + 1
        v0 = pairs[i][0]
        while j < n and pairs[j][0] == v0:
            j += 1
        rank_sum_pos += sum(1 for k in range(i, j) if pairs[k][1] == 1) * (0.5 * (i + j + 1))
        i = j
    u_stat = rank_sum_pos - (n_pos * (n_pos + 1)) / 2.0
    auc = max(0.0, min(1.0, u_stat / (n_pos * n_neg)))
    return {"n_pos": n_pos, "n_neg": n_neg, "auc": auc, "rank_biserial": max(-1.0, min(1.0, 2.0 * auc - 1.0))}


def _outcome_counts(rows: list[dict[str, Any]], idxs: list[int], cell: str) -> tuple[int, int, int, int]:
    """Return (n, n_up, n_fail, n_to) for indexed rows on cell."""
    hit_key, up_tag, fail_tag = _cell_tags(cell)
    n = len(idxs)
    n_up = sum(1 for i in idxs if rows[i][hit_key] == up_tag)
    n_fail = sum(1 for i in idxs if rows[i][hit_key] == fail_tag)
    return n, n_up, n_fail, n - n_up - n_fail


def _subset_cell_basic(rows: list[dict[str, Any]], idxs: list[int], cell: str, dr_map: dict[tuple[str, str], list[float]]) -> dict[str, Any]:
    """Compute basic probabilities and E0/E1/E2 DeltaEV bps for indexed rows."""
    n, n_up, n_fail, n_to = _outcome_counts(rows, idxs, cell)
    return {
        "n": n, "p_up": _r(n_up / n if n else 0.0), "p_fail": _r(n_fail / n if n else 0.0), "p_to": _r(n_to / n if n else 0.0),
        "e0_bps": _r(_mean([dr_map[(cell, "E0")][i] for i in idxs])),
        "e1_bps": _r(_mean([dr_map[(cell, "E1")][i] for i in idxs])),
        "e2_bps": _r(_mean([dr_map[(cell, "E2")][i] for i in idxs])),
    }


def _feature_quantiles(rows: list[dict[str, Any]], field: str, cell: str, e1_series: list[float]) -> list[dict[str, Any]]:
    """Build quartile (n>=120) or tercile (else) buckets, or distinct buckets for binary features."""
    n = len(rows)
    if n == 0:
        return []
    indexed = sorted(((float(rows[i][field]), i) for i in range(n)), key=lambda t: (t[0], t[1]))
    distinct = sorted({v for v, _ in indexed})
    if len(distinct) <= 2:
        groups = [(f"val={dv:g}", [t for t in indexed if t[0] == dv]) for dv in distinct]
    else:
        k = 4 if n >= 120 else 3
        pfx = "Q" if k == 4 else "T"
        groups = [(f"{pfx}{b + 1}", sl) for b in range(k) if (sl := indexed[(b * n) // k : ((b + 1) * n) // k])]
    out: list[dict[str, Any]] = []
    for label, grp in groups:
        idxs = [i for _, i in grp]
        gn, n_up, n_fail, n_to = _outcome_counts(rows, idxs, cell)
        out.append({
            "bucket": label, "n": gn, "min_val": _r(grp[0][0], 6), "max_val": _r(grp[-1][0], 6),
            "p_up": _r(n_up / gn if gn else 0.0), "p_fail": _r(n_fail / gn if gn else 0.0),
            "p_to": _r(n_to / gn if gn else 0.0), "delta_ev_e1_bps": _r(_mean([e1_series[i] for i in idxs])),
        })
    return out


def _sign_alignment_audit(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Audit Long vs Short directional sign alignment against 60s markout."""
    out: dict[str, dict[str, Any]] = {}
    for side in ("Long", "Short"):
        sub = [r for r in rows if r["side"] == side]
        mo60 = [r["mo_60s_bps"] for r in sub]
        out[side] = {
            "n": len(sub),
            "mean_raw_exit_tfi_10s": _r(_mean([r["raw_exit_tfi_10s"] for r in sub]), 6),
            "mean_signed_exit_tfi_10s": _r(_mean([r["signed_exit_tfi_10s"] for r in sub]), 6),
            "corr_raw_tfi_mo60": _pearson_corr([r["raw_exit_tfi_10s"] for r in sub], mo60),
            "corr_signed_tfi_mo60": _pearson_corr([r["signed_exit_tfi_10s"] for r in sub], mo60),
            "corr_signed_ofi_mo60": _pearson_corr([r["signed_exit_ofi_10s"] for r in sub], mo60),
            "corr_signed_ubin_mo60": _pearson_corr([r["signed_exit_u_bin_bps"] for r in sub], mo60),
        }
    return out


def _trade_dynamics_regimes(rows: list[dict[str, Any]], dr_map: dict[tuple[str, str], list[float]]) -> dict[str, list[dict[str, Any]]]:
    """Compute explicit hold-time and MAE regime breakdowns across evaluation cells."""
    n_tot = len(rows)
    hold_defs: tuple[tuple[str, RulePred], ...] = (
        ("<1s", lambda r: r["hold_secs"] < 1.0), ("1..10s", lambda r: 1.0 <= r["hold_secs"] <= 10.0),
        ("10..60s", lambda r: 10.0 < r["hold_secs"] <= 60.0), (">60s", lambda r: r["hold_secs"] > 60.0),
    )
    mae_defs: tuple[tuple[str, RulePred], ...] = (
        ("<=5bp", lambda r: r["mae_bps"] <= 5.0), ("5..25bp", lambda r: 5.0 < r["mae_bps"] <= 25.0), (">25bp", lambda r: r["mae_bps"] > 25.0),
    )

    def _build(defs: tuple[tuple[str, RulePred], ...]) -> list[dict[str, Any]]:
        res: list[dict[str, Any]] = []
        for label, pred in defs:
            idxs = [i for i, r in enumerate(rows) if pred(r)]
            res.append({
                "bucket": label, "n": len(idxs), "share_pct": _r(100.0 * len(idxs) / n_tot, 2) if n_tot else 0.0,
                "by_cell": {c: _subset_cell_basic(rows, idxs, c, dr_map) for c in EVAL_CELLS},
            })
        return res

    return {"hold_secs": _build(hold_defs), "mae_bps": _build(mae_defs)}


def _eval_rule_cell(rows: list[dict[str, Any]], trig: list[int], mid: int, cell: str, dr_map: dict[tuple[str, str], list[float]]) -> dict[str, Any]:
    """Evaluate triggered rows on one cell including H1/H2, exclusions, and LOSO."""
    n, n_up, n_fail, n_to = _outcome_counts(rows, trig, cell)
    e1 = dr_map[(cell, "E1")]
    h1, h2 = [i for i in trig if i < mid], [i for i in trig if i >= mid]
    ex_eden = [i for i in trig if not rows[i]["symbol"].upper().startswith("EDEN")]
    ex_strk = [i for i in trig if not rows[i]["symbol"].upper().startswith("STRK")]
    ex_sub1s = [i for i in trig if not rows[i]["is_sub1s"]]
    syms = sorted({rows[i]["symbol"] for i in trig})
    if not syms:
        loso_min, loso_sym = 0.0, ""
    elif len(syms) == 1:
        loso_min, loso_sym = 0.0, syms[0]
    else:
        cands = [(_mean([e1[i] for i in trig if rows[i]["symbol"] != sym]), sym) for sym in syms]
        loso_min, loso_sym = min(cands, key=lambda t: (t[0], t[1]))
    return {
        "n": n, "n_up": n_up, "n_fail": n_fail, "n_to": n_to,
        "p_up": _r(n_up / n if n else 0.0), "p_fail": _r(n_fail / n if n else 0.0), "p_to": _r(n_to / n if n else 0.0),
        "e0_bps": _r(_mean([dr_map[(cell, "E0")][i] for i in trig])),
        "e1_bps": _r(_mean([e1[i] for i in trig])),
        "e2_bps": _r(_mean([dr_map[(cell, "E2")][i] for i in trig])),
        "h1_n": len(h1), "h1_e1_bps": _r(_mean([e1[i] for i in h1])),
        "h2_n": len(h2), "h2_e1_bps": _r(_mean([e1[i] for i in h2])),
        "ex_eden_e1_bps": _r(_mean([e1[i] for i in ex_eden])),
        "ex_strk_e1_bps": _r(_mean([e1[i] for i in ex_strk])),
        "ex_sub1s_e1_bps": _r(_mean([e1[i] for i in ex_sub1s])),
        "loso_min_e1_bps": _r(loso_min), "loso_worst_sym": loso_sym,
    }


def run_mod_b(dataset: dict[str, Any]) -> dict[str, Any]:
    """Run Module B: sign audit, univariate screen, trade regimes, candidate rules, and family splits."""
    rows, fam_canon = dataset["dedup_physical"], dataset["family_canonical"]
    sym_med, glob_med = dataset["symbol_median_stop10_spread"], float(dataset["global_median_stop10_spread"])
    n_tot, mid = len(rows), len(rows) // 2
    dr_map = {(c, m): _cell_delta_r(rows, c, sym_med, glob_med, m) for c in EVAL_CELLS for m in ("E0", "E1", "E2")}

    univariate: list[dict[str, Any]] = []
    for field, group, aligned in FEATURE_SPECS:
        auc_by_cell: dict[str, dict[str, float | int]] = {}
        for cell in EVAL_CELLS:
            hit_key, up_tag, fail_tag = _cell_tags(cell)
            vals = [float(r[field]) for r in rows if r[hit_key] in (up_tag, fail_tag)]
            lbls = [1 if r[hit_key] == up_tag else 0 for r in rows if r[hit_key] in (up_tag, fail_tag)]
            res = compute_auc_rank_biserial(vals, lbls)
            auc_by_cell[cell] = {
                "n_pos": int(res["n_pos"]), "n_neg": int(res["n_neg"]),
                "auc": _r(float(res["auc"]), 6), "rank_biserial": _r(float(res["rank_biserial"]), 6),
            }
        univariate.append({
            "feature": field, "sensor_group": group, "directional_aligned": aligned, "auc_by_cell": auc_by_cell,
            "quantiles_run_10_20": _feature_quantiles(rows, field, "run_10_20", dr_map[("run_10_20", "E1")]),
            "quantiles_tp_p8": _feature_quantiles(rows, field, "tp_p8", dr_map[("tp_p8", "E1")]),
        })
    univariate.sort(key=lambda d: (-abs(float(d["auc_by_cell"]["run_10_20"]["auc"]) - 0.5), d["feature"]))

    fam_e1 = {(a, c): _cell_delta_r(fam_canon.get(a, []), c, sym_med, glob_med, "E1") for a in CANONICAL_ARMS for c in ("run_10_20", "tp_p8")}
    cand_rules: list[dict[str, Any]] = []
    for rule_id, desc, _ in CANDIDATE_RULES:
        trig = [i for i, keep in enumerate(get_rule_mask(rows, rule_id)) if keep]
        by_fam: dict[str, dict[str, dict[str, Any]]] = {"run_10_20": {}, "tp_p8": {}}
        for arm in CANONICAL_ARMS:
            frows = fam_canon.get(arm, [])
            ftrig = [i for i, keep in enumerate(get_rule_mask(frows, rule_id)) if keep]
            fn_tot, fn_tr = len(frows), len(ftrig)
            fcov = _r(100.0 * fn_tr / fn_tot, 2) if fn_tot else 0.0
            for cell in ("run_10_20", "tp_p8"):
                _, fn_up, _, _ = _outcome_counts(frows, ftrig, cell)
                by_fam[cell][arm] = {
                    "n_total": fn_tot, "n_triggered": fn_tr, "coverage_pct": fcov,
                    "e1_bps": _r(_mean([fam_e1[(arm, cell)][i] for i in ftrig])), "p_up": _r(fn_up / fn_tr if fn_tr else 0.0),
                }
        cand_rules.append({
            "rule_id": rule_id, "description": desc, "n_total": n_tot, "n_triggered": len(trig),
            "coverage_pct": _r(100.0 * len(trig) / n_tot, 2) if n_tot else 0.0,
            "by_cell": {c: _eval_rule_cell(rows, trig, mid, c, dr_map) for c in EVAL_CELLS},
            "by_family_r1020": by_fam["run_10_20"], "by_family_tp_p8": by_fam["tp_p8"],
        })

    m3_syms = M3_11_SYMBOLS | {r["symbol"] for r in fam_canon.get("M3_CycleV2", [])}
    fam_groups = {arm: fam_canon.get(arm, []) for arm in CANONICAL_ARMS}
    fam_groups["M4_EX_M3"] = [r for r in rows if r["symbol"] not in m3_syms]
    fam_comp: dict[str, dict[str, dict[str, Any]]] = {}
    for name, grp in fam_groups.items():
        g_dr = {(c, m): _cell_delta_r(grp, c, sym_med, glob_med, m) for c in FAMILY_CELLS for m in ("E0", "E1", "E2")}
        fam_comp[name] = {c: _subset_cell_basic(grp, list(range(len(grp))), c, g_dr) for c in FAMILY_CELLS}

    return {
        "sign_alignment_audit": _sign_alignment_audit(rows),
        "univariate_features": univariate,
        "trade_dynamics_regimes": _trade_dynamics_regimes(rows, dr_map),
        "candidate_rules": cand_rules,
        "family_comparison": fam_comp,
    }
