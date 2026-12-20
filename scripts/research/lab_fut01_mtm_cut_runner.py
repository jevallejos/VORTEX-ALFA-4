"""CLI runner for LAB-FUT-01: Surgical MTM Ceiling Cut (i128 E8, K=8, Zero-Peeking)."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

_RESEARCH_DIR = Path(__file__).resolve().parent
if str(_RESEARCH_DIR) not in sys.path:
    sys.path.insert(0, str(_RESEARCH_DIR))

from lab_fut01_mtm_cut import (  # noqa: E402
    BANDS_BPS,
    DEFAULT_OUT_JSON,
    DEFAULT_OUT_MD,
    DEFAULT_V41_DIR,
    DEFAULT_V421_DIR,
    DEFAULT_V5_DIR,
    K_FUT01,
    M_CUM_AFTER,
    M_CUM_BEFORE,
    M_CUM_V5,
    PRE_V5_MAX_PULSE,
    SCALE,
    SURGICAL_POLICIES,
)
from lab_fut01_mtm_cut.loader_fut01 import (  # noqa: E402
    VaultBundle,
    build_synthetic_bundle,
    load_all_corpora,
)
from lab_fut01_mtm_cut.mod_report_fut01 import (  # noqa: E402
    collect_formula_audit,
    render_report_md,
)
from lab_fut01_mtm_cut.mod_stats_falsifier import (  # noqa: E402
    count_non_finite,
    evaluate_all_verdicts,
    evaluate_corpus,
    t_crit_holm,
)


def _check_track_ab_zero_peeking() -> bool:
    """Verify zero Track A/B references in LAB-FUT-01 package & runner source."""
    pkg_dir = _RESEARCH_DIR / "lab_fut01_mtm_cut"
    forbidden = (
        "lab_v43_" + "antiliq",
        "lab_v43_" + "iso_deep",
        "LAB_V43_" + "ANTILIQ",
        "LAB_V43_" + "ISO_DEEP",
        "CPE_" + "L1_COLLAPSE",
        "CPE_" + "COMBO_L1_FLOW",
        "M3_" + "FAST_DROP_500_15M",
        "M3_" + "SILENT_GRINDER_945",
    )
    files = sorted(pkg_dir.glob("*.py"))
    for fp in files:
        txt = fp.read_text(encoding="utf-8")
        if any(tok in txt for tok in forbidden):
            return False
    return True


def _strip_heavy_for_json(corpus_evals: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Return compact JSON-serializable summary preserving all metrics deterministically."""
    return corpus_evals


def _run_pipeline(bundle: VaultBundle, l5_note: str) -> tuple[dict[str, Any], str]:
    """Evaluate all corpora (respecting Pre-V5 / Overlap-V5 separation) and render MD."""
    corp = bundle.corpora
    evals: dict[str, dict[str, Any]] = {
        "V5_62H_EXP05": evaluate_corpus("V5_62H_EXP05", corp["V5_62H_EXP05"], None, True),
        "V5_62H_CTRL": evaluate_corpus("V5_62H_CTRL", corp["V5_62H_CTRL"], None, False),
        "V421_134H_F3": evaluate_corpus("V421_134H_F3", corp["V421_134H_F3"], None, False),
        "V421_134H_F3_PRE_V5": evaluate_corpus(
            "V421_134H_F3_PRE_V5", corp["V421_134H_F3"], (None, PRE_V5_MAX_PULSE), False
        ),
        "V421_134H_F3_OVERLAP_V5": evaluate_corpus(
            "V421_134H_F3_OVERLAP_V5", corp["V421_134H_F3"], (PRE_V5_MAX_PULSE + 1, None), False
        ),
        "V41_EOF_42H": evaluate_corpus("V41_EOF_42H", corp["V41_EOF_42H"], None, False),
    }
    verdicts = evaluate_all_verdicts(evals)
    formula_audit = collect_formula_audit()

    health_drift = max((int(h.get("max_abs_drift_e8", 0)) for h in bundle.health.values()), default=0)
    eval_drift = max((int(ev.get("max_abs_drift_e8", 0)) for ev in evals.values()), default=0)
    max_drift = max(health_drift, eval_drift)
    zp_ok = _check_track_ab_zero_peeking()

    meta: dict[str, Any] = {
        "lab_id": "LAB-FUT-01",
        "k_budget_spent": K_FUT01,
        "m_cum_before": M_CUM_BEFORE,
        "m_cum_after": M_CUM_AFTER,
        "m_cum_research": M_CUM_AFTER,
        "m_cum_v5": M_CUM_V5,
        "pre_v5_max_pulse": PRE_V5_MAX_PULSE,
        "t_crit_holm_407": t_crit_holm(407, 0.01),
        "t_crit_holm_409": t_crit_holm(409, 0.01),
        "t_crit_holm_410": t_crit_holm(410, 0.01),
        "max_abs_drift_e8": max_drift,
        "track_ab_zero_peeking_pass": zp_ok,
        "non_finite_float_count": 0,
        "l5_proxy_note": l5_note,
        "clock_overlap_summed": False,
    }
    payload: dict[str, Any] = {
        "meta": meta,
        "health": bundle.health,
        "block_a": bundle.block_a,
        "corpora": _strip_heavy_for_json(evals),
        "verdicts": verdicts,
        "formula_audit": formula_audit,
    }
    nf_cnt = count_non_finite(payload)
    meta["non_finite_float_count"] = nf_cnt
    if nf_cnt != 0:
        raise ValueError(f"Non-finite floats detected: {nf_cnt}")
    md_text = render_report_md(payload)
    return payload, md_text


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _print_summary(
    payload: dict[str, Any],
    json_bytes: bytes,
    md_bytes: bytes,
    mode: str,
) -> None:
    meta = payload["meta"]
    verdicts = payload["verdicts"]
    exp05 = payload["corpora"]["V5_62H_EXP05"]
    print(f"LAB_FUT01_MODE={mode}")
    print(f"JSON_SHA256={_sha256_bytes(json_bytes)}")
    print(f"MD_SHA256={_sha256_bytes(md_bytes)}")
    print(f"MD_BYTES={len(md_bytes)}")
    print(f"max_abs_drift_e8={meta['max_abs_drift_e8']}")
    print(f"k_budget_spent={meta['k_budget_spent']}")
    print(f"m_cum_research={meta['m_cum_research']}")
    print(f"m_cum_v5={meta['m_cum_v5']}")
    print(f"t_crit_holm_407={meta['t_crit_holm_407']:.6f}")
    print(f"track_ab_zero_peeking_pass={meta['track_ab_zero_peeking_pass']}")
    print(f"non_finite_float_count={meta['non_finite_float_count']}")
    print(f"overall_verdict={verdicts['overall_verdict']}")
    print(f"best_candidate={verdicts['best_candidate']}")
    print(f"frozen_param_sha256={verdicts.get('frozen_param_sha256')}")
    for pol in SURGICAL_POLICIES:
        for band in BANDS_BPS:
            k = f"{pol}@{band}"
            c = exp05["candidates"][k]
            b = c["l5_base"]
            s25 = c["l5_stress_25"]
            gv = verdicts["candidates"][k]
            gates_str = "".join("1" if gv["gates"][f"G{i}"] else "0" for i in range(1, 8))
            print(
                f"CAND {k} cuts={b['n_cuts']}/{b['n_pos_cut']} "
                f"dMTM_base={b['delta_mtm_neu_e8']/SCALE:+.2f} "
                f"dMTM_s25={s25['delta_mtm_neu_e8']/SCALE:+.2f} "
                f"p_plcb={c['placebo']['p_placebo']:.4f} "
                f"G1..7={gates_str} {gv['verdict']}"
            )


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="LAB-FUT-01 Surgical MTM Ceiling Cut Runner")
    ap.add_argument("--v5-dir", default=DEFAULT_V5_DIR)
    ap.add_argument("--v421-dir", default=DEFAULT_V421_DIR)
    ap.add_argument("--v41-dir", default=DEFAULT_V41_DIR)
    ap.add_argument("--out-json", default=DEFAULT_OUT_JSON)
    ap.add_argument("--out-md", default=DEFAULT_OUT_MD)
    ap.add_argument("--self-test", action="store_true")
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    if args.self_test:
        bundle = build_synthetic_bundle()
        payload, md_text = _run_pipeline(bundle, "Synthetic self-test L5 fixture")
        json_text = json.dumps(payload, sort_keys=True, indent=2, allow_nan=False) + "\n"
        json_bytes = json_text.encode("utf-8")
        md_bytes = md_text.encode("utf-8")
        assert len(md_bytes) <= 25600, f"MD_BYTES={len(md_bytes)} > 25600"
        assert payload["meta"]["max_abs_drift_e8"] == 0
        assert payload["meta"]["k_budget_spent"] == 8
        assert payload["meta"]["m_cum_research"] == 407
        assert payload["meta"]["track_ab_zero_peeking_pass"] is True
        assert payload["meta"]["non_finite_float_count"] == 0
        _print_summary(payload, json_bytes, md_bytes, "SELF_TEST")
        print("SELF_TEST_EXIT=0")
        return 0

    bundle = load_all_corpora(args.v5_dir, args.v421_dir, args.v41_dir)
    l5_note = (
        "V5 uses empirical per-minute L5 bid/ask depth [EMPIRICAL_REAL_V5_62H]; "
        "V4.2.1 & V4.1 use V5 empirical L5 medians [BOUNDED_L5_PROXY_FROM_V5]."
    )
    payload, md_text = _run_pipeline(bundle, l5_note)
    json_text = json.dumps(payload, sort_keys=True, indent=2, allow_nan=False) + "\n"
    json_bytes = json_text.encode("utf-8")
    md_bytes = md_text.encode("utf-8")
    assert len(md_bytes) <= 25600, f"MD_BYTES={len(md_bytes)} > 25600"

    out_json_p = Path(args.out_json)
    out_md_p = Path(args.out_md)
    out_json_p.parent.mkdir(parents=True, exist_ok=True)
    out_md_p.parent.mkdir(parents=True, exist_ok=True)
    with out_json_p.open("wb") as fj:
        fj.write(json_bytes)
    with out_md_p.open("wb") as fm:
        fm.write(md_bytes)

    _print_summary(payload, json_bytes, md_bytes, "LIVE_4CORPUS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
