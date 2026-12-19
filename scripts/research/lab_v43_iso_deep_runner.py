"""Track B (V4.3) Anti-IsolatedLiquidation Exhaustive Deep Lab CLI Runner."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import sys
import tempfile

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if _THIS_DIR not in sys.path:
    sys.path.insert(0, _THIS_DIR)

from lab_v43_iso_deep import (
    ALL_11_ARMS,
    BPS_DENOM,
    CANDIDATE_IDS,
    E8,
    K_BUDGET_TRACK_B,
    M_CUM_AFTER,
    M_CUM_BEFORE,
    M_CUM_MONDAY_PROJ,
    NS_PER_HOUR,
    NS_PER_SEC,
    OOS_SPLIT_PULSE_TRACK_B,
    TIERS,
)
from lab_v43_iso_deep.loader_deep import (
    BarSeries,
    BlackboxRec,
    PortfolioState,
    SnapshotData,
    TradeRec,
    compute_block0_delta,
    inspect_schema_keys,
    load_v41_snapshot,
    load_v421_snapshot,
)
from lab_v43_iso_deep.mod_accounting_stats import aggregate_candidate, count_non_finite, t_crit_holm
from lab_v43_iso_deep.mod_m1_m2_entry import evaluate_m1_m2
from lab_v43_iso_deep.mod_m3_m4_intratrade import compute_break_even_table, evaluate_m3_m4
from lab_v43_iso_deep.mod_report_deep import build_provenance_table, render_markdown_report

_PKG_DIR = os.path.join(_THIS_DIR, "lab_v43_iso_deep")
_TA_MOD = "anti" + "liq"
_FORBIDDEN_TOKENS = (
    "lab_v43_" + _TA_MOD,
    "CPE_L1_" + "COLLAPSE",
    "CPE_COMBO_" + "L1_FLOW",
    "adverse_l1_" + "collapse_ratio",
)


def _check_track_a_firewall() -> bool:
    """Verify zero Track A imports or forbidden identifiers in Track B package."""
    for fname in sorted(os.listdir(_PKG_DIR)):
        if not fname.endswith(".py"):
            continue
        with open(os.path.join(_PKG_DIR, fname), "r", encoding="utf-8") as fh:
            src = fh.read()
        for tok in _FORBIDDEN_TOKENS:
            if tok in src:
                return False
        tree = ast.parse(src, filename=fname)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import) and any(_TA_MOD in a.name for a in node.names):
                return False
            if isinstance(node, ast.ImportFrom) and node.module and _TA_MOD in node.module:
                return False
    return True


def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _write_lf_text(path: str, text: str) -> int:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    raw = text.replace("\r\n", "\n").encode("utf-8")
    with open(path, "wb") as fh:
        fh.write(raw)
    return len(raw)


def _assemble_payload(
    snap_98h: SnapshotData,
    snap_96h: SnapshotData | None,
    snap_v41: SnapshotData | None,
) -> dict:
    """Run all 8 candidates, CycleFlush, Placebo 500x, and G1-G7 aggregation."""
    block0 = compute_block0_delta(snap_96h, snap_98h) if snap_96h is not None else {}
    be_table = compute_break_even_table(snap_98h.emp_calib)
    res_98h = {**evaluate_m1_m2(snap_98h), **evaluate_m3_m4(snap_98h)}
    res_v41 = ({**evaluate_m1_m2(snap_v41), **evaluate_m3_m4(snap_v41)} if snap_v41 is not None else {})
    cands = [
        aggregate_candidate(cid, idx, res_98h[cid], res_v41.get(cid), snap_98h, snap_v41, be_table)
        for idx, cid in enumerate(CANDIDATE_IDS)
    ]
    cand_drift = max((c["f3"]["max_abs_drift_e8"] for c in cands), default=0)
    cf_drift = max((c["cycle_flush"]["max_abs_drift_e8"] for c in cands), default=0)
    integ = dict(snap_98h.integrity)
    max_drift = max(int(integ.get("max_abs_drift_e8", 0)), cand_drift, cf_drift)
    integ["max_abs_drift_e8"] = max_drift
    fw_pass = _check_track_a_firewall()
    payload = {
        "run_id": snap_98h.run_id or "V43_TRACK_B_ISO_DEEP",
        "k_budget_spent": K_BUDGET_TRACK_B,
        "m_cum_before": M_CUM_BEFORE,
        "m_cum_research": M_CUM_AFTER,
        "m_cum_monday_proj": M_CUM_MONDAY_PROJ,
        "t_crit_before": t_crit_holm(M_CUM_BEFORE),
        "t_crit_after": t_crit_holm(M_CUM_AFTER),
        "t_crit_monday_proj": t_crit_holm(M_CUM_MONDAY_PROJ),
        "oos_split_pulse": OOS_SPLIT_PULSE_TRACK_B,
        "track_a_zero_peeking_pass": fw_pass,
        "integrity": integ,
        "block0": block0,
        "emp_calib": snap_98h.emp_calib,
        "be_table": be_table,
        "candidates": cands,
        "provenance": build_provenance_table(_PKG_DIR),
    }
    nf_count = int(integ.get("non_finite_float_count", 0)) + count_non_finite(payload)
    payload["non_finite_float_count"] = nf_count
    payload["integrity"]["non_finite_float_count"] = nf_count
    return payload


def _build_synthetic_snapshots() -> tuple[SnapshotData, SnapshotData, SnapshotData]:
    """Construct compact deterministic in-memory snapshots for --self-test."""
    t0 = 1_760_000_000 * NS_PER_SEC
    eof96, eof98 = t0 + 5768 * 60 * NS_PER_SEC, t0 + 5890 * 60 * NS_PER_SEC
    bars = {"BTCUSDT": BarSeries(
        [t0 + i * 60 * NS_PER_SEC for i in range(6000)],
        list(range(1, 6001)),
        [100 * E8] * 6000, [112 * E8] * 6000, [94 * E8] * 6000, [100 * E8] * 6000,
    )}
    # Make bar index 2900 (t >= 48h for entry at t0+100m) touch -950 bps for Short (109.5)
    for k in range(2900, 3100):
        bars["BTCUSDT"].open_e8[k] = 110 * E8
        bars["BTCUSDT"].high_e8[k] = 110 * E8
    def _tr(uid: str, arm: str, tier: str, sym: str, side: str, ep: int, cp: int, net: int,
            is_liq: bool = False, is_tp: bool = False, is_be: bool = False, s500: int | None = None, s945: int | None = None) -> TradeRec:
        ets, cts = t0 + ep * 60 * NS_PER_SEC, t0 + cp * 60 * NS_PER_SEC
        not_e8 = 1000 * E8
        return TradeRec(uid, arm, tier, sym, side, ets, cts, ep, cp, 100 * E8, 105 * E8, 10 * E8, not_e8,
                        net, net + 20_000, 20_000, 0, 10_000, "IsolatedLiquidation" if is_liq else ("TakeProfitSv_Normal" if is_tp else "Other"),
                        is_liq, is_tp, is_be, False, 960.0 if is_liq else 520.0, 120, s500, s945, None, False, 0, 0.0, 0, "NEFF_001" if is_liq else None)

    tr98 = [
        _tr("M1F3|T100|1", "M1_FortressV3", "Tier100", "BTCUSDT", "Short", 10, 50, -195 * E8, is_liq=True, s500=300, s945=1200),
        _tr("M1F3|T100|2", "M1_FortressV3", "Tier100", "BTCUSDT", "Short", 80, 120, -195 * E8, is_liq=True, s500=400, s945=1500),
        _tr("M1F3|T100|3", "M1_FortressV3", "Tier100", "BTCUSDT", "Short", 100, 3200, 1200_000, is_tp=True, is_be=True, s500=450, s945=2000),
        _tr("M4F3|T1000|4", "M4_FortressV3", "Tier1000", "BTCUSDT", "Short", 3100, 3200, -195 * E8, is_liq=True, s500=240, s945=1000),
        _tr("M4F3|T1000|5", "M4_FortressV3", "Tier1000", "BTCUSDT", "Short", 3220, 3260, 1500_000, is_tp=True),
    ]
    ops98 = [
        TradeRec("M1F3|T100|op1", "M1_FortressV3", "Tier100", "AAVEUSDT", "Short", t0 + 500 * 60 * NS_PER_SEC, eof98, 500, 5890,
                 100 * E8, 108 * E8, 10 * E8, 1000 * E8, 0, 0, 0, 0, 200_000, "Open", False, False, False, False, 800.0, None, None, None, None, True, -80 * E8, 2.02, 110 * E8, None),
    ]
    bbs = [
        BlackboxRec("M1_FortressV3", "Tier100", "BTCUSDT", "Short", "near_liq_10pct", t0 + 3120 * 60 * NS_PER_SEC, 3120, "M1F3|T100|1", t0 + 10 * 60 * NS_PER_SEC, 30, 0, 25.0, 0.20, 0.70),
    ]
    pfs96, pfs98 = {}, {}
    for arm in ALL_11_ARMS:
        for tier in TIERS:
            w0 = 100 * E8
            pfs96[(arm, tier)] = PortfolioState(arm, tier, w0, w0, 0, 0, 0, 0, 0, 0, 200 * E8, 0, 0, 0, 0)
            up = -80 * E8 if (arm == "M1_FortressV3" and tier == "Tier100") else 0
            pfs98[(arm, tier)] = PortfolioState(arm, tier, w0, w0 + up, 0, up, 0, 20 * E8, 0, 20 * E8, 200 * E8, 0, 0, 0, 0)
    integ = {"portfolios_count": 44, "expected_portfolios": 44, "max_abs_drift_e8": 0, "pulse_gaps": 0, "corrupt_jsonl_lines": 0, "non_finite_float_count": 0, "future_samples_dropped_total": 0, "funding_sign": 1, "all_checks_pass": True}
    emp = {"mean_liq_loss_bps": 1950.0, "mean_tp_gain_bps": 12.0, "n_liq": 3, "n_tp": 2}
    s96 = SnapshotData("96h", "selftest", 1, 5768, eof96, t0, pfs96, tr98[:2], ops98, {}, [], [], [], integ, {}, emp)
    s98 = SnapshotData("98h", "selftest", 1, 5890, eof98, t0, pfs98, tr98, ops98, bars, [], bbs, [], integ, {}, emp)
    sv41 = SnapshotData("v41", "selftest_v41", 1, 2520, t0 + 2520 * 60 * NS_PER_SEC, t0, {}, tr98[:2], [], bars, [], [], [], integ, {}, emp)
    return s98, s96, sv41


def _run_self_test() -> int:
    s98, s96, sv41 = _build_synthetic_snapshots()
    payload = _assemble_payload(s98, s96, sv41)
    md = render_markdown_report(payload)
    md_bytes = len(md.encode("utf-8"))
    tc399, tc401 = payload["t_crit_after"], payload["t_crit_monday_proj"]
    assert round(tc399, 4) == 4.2142 and round(tc401, 4) == 4.2154, (tc399, tc401)
    assert payload["integrity"]["max_abs_drift_e8"] == 0
    assert payload["non_finite_float_count"] == 0
    assert payload["k_budget_spent"] == 8 and payload["m_cum_research"] == 399
    assert payload["track_a_zero_peeking_pass"] is True
    assert 0 < md_bytes <= 25_600, md_bytes
    with tempfile.TemporaryDirectory() as tmpd:
        jp, mp = os.path.join(tmpd, "st.json"), os.path.join(tmpd, "st.md")
        _write_lf_text(jp, json.dumps(payload, sort_keys=True, indent=2) + "\n")
        _write_lf_text(mp, md)
        assert os.path.isfile(jp) and os.path.isfile(mp)
    print(f"SELF_TEST_OK drift={payload['integrity']['max_abs_drift_e8']} non_finite={payload['non_finite_float_count']} md_bytes={md_bytes} t_crit_399={tc399:.4f} t_crit_401={tc401:.4f} zero_peeking={payload['track_a_zero_peeking_pass']}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="VORTEX-ALFA-4.3 Track B Anti-Liq Deep Lab")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--schema-check", action="store_true")
    ap.add_argument("--snapshot-98h", default="data_local/audit_v421_98h/vault_v4_168h")
    ap.add_argument("--snapshot-96h", default="data_local/audit_v421_96h/vault_v4_168h")
    ap.add_argument("--v41-dir", default="data_local/audit_v41_eof_final")
    ap.add_argument("--json-out", default="data_local/audit_v421_98h/lab_v43_iso_deep_98h.json")
    ap.add_argument("--md-out", default="DOCS/LAB_V43_ISO_DEEP_98H_REPORT.md")
    args = ap.parse_args(argv)

    if args.self_test:
        return _run_self_test()
    if args.schema_check:
        v41_vault = os.path.join(args.v41_dir, "vault_v4_168h") if os.path.isdir(os.path.join(args.v41_dir, "vault_v4_168h")) else args.v41_dir
        out = {"98h": inspect_schema_keys(args.snapshot_98h), "96h": inspect_schema_keys(args.snapshot_96h), "v41": inspect_schema_keys(v41_vault)}
        print(json.dumps(out, sort_keys=True, indent=2))
        return 0

    snap_98h = load_v421_snapshot(args.snapshot_98h, label="98h", load_bars=True, load_blackboxes=True, load_open_snaps=True)
    snap_96h = load_v421_snapshot(args.snapshot_96h, label="96h", load_bars=False, load_blackboxes=False, load_open_snaps=False)
    snap_v41 = load_v41_snapshot(args.v41_dir)
    payload = _assemble_payload(snap_98h, snap_96h, snap_v41)
    md_text = render_markdown_report(payload)
    _write_lf_text(args.json_out, json.dumps(payload, sort_keys=True, indent=2) + "\n")
    md_bytes = _write_lf_text(args.md_out, md_text)
    print(json.dumps({
        "JSON_SHA256": _sha256_file(args.json_out),
        "MD_SHA256": _sha256_file(args.md_out),
        "MD_BYTES": md_bytes,
        "max_abs_drift_e8": payload["integrity"]["max_abs_drift_e8"],
        "pulse_gaps": payload["integrity"]["pulse_gaps"],
        "corrupt_jsonl_lines": payload["integrity"]["corrupt_jsonl_lines"],
        "future_samples_dropped_total": payload["integrity"]["future_samples_dropped_total"],
        "k_budget_spent": payload["k_budget_spent"],
        "m_cum_research": payload["m_cum_research"],
        "track_a_zero_peeking_pass": payload["track_a_zero_peeking_pass"],
        "non_finite_float_count": payload["non_finite_float_count"],
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
