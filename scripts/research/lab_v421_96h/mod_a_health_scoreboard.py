"""Module A: Vault Health, Disk Projection, 11-Arm Scoreboard, Scale Matrix, EDEN & Side Splits."""

from __future__ import annotations

from scripts.research.lab_v421_96h import ARMS_ORDER, ARM_W0_E8, COHORT_ARMS, E8, TIERS_ORDER

_MIB: float = float(1024 * 1024)
_MODELS: tuple[str, ...] = ("M1", "M3", "M4")
_VARIANTS: tuple[str, ...] = ("Ref", "CycleV1", "CycleV2", "FortressV3")
_DUELS_8: tuple[tuple[str, str], ...] = (
    ("M1", "CycleV1"), ("M1", "CycleV2"), ("M1", "FortressV3"),
    ("M3", "CycleV1"), ("M3", "CycleV2"),
    ("M4", "CycleV1"), ("M4", "CycleV2"), ("M4", "FortressV3"),
)
_SCALE_TIERS: dict[str, tuple[str, ...]] = {
    **{t: (t,) for t in TIERS_ORDER},
    "Small": ("Tier100", "Tier200"),
    "Large": ("Tier1000", "Tier2000"),
    "All": TIERS_ORDER,
}
_SPLIT_KEYS: tuple[str, ...] = (
    "realized_e8", "closed_trades_realized_e8", "open_accrued_realized_e8",
    "upnl_e8", "mtm_pnl_e8", "trades", "liqs",
)


def _snap_health(snap: dict) -> dict:
    meta, mcov = snap["meta"], snap["market_coverage"]
    cov_summary = {k: v for k, v in mcov.items() if k not in ("min_l1_by_pulse_sym", "market_1m_l1_fields")}
    return {
        "run_id": meta["run_id"], "min_pulse": meta["min_pulse"], "max_pulse": meta["max_pulse"],
        "pulses_count": meta["pulses_count"], "start_ts": meta["start_ts"], "end_ts": meta["end_ts"],
        "start_utc": meta["start_utc"], "end_utc": meta["end_utc"],
        "duration_hours": meta["duration_hours"], "duration_wall_hours": meta["duration_wall_hours"],
        "integrity": dict(snap["integrity"]), "market_coverage": cov_summary,
        "feeder_status": dict(snap["feeder_status"]),
        "disk_bytes_total": meta["disk_bytes_total"],
        "disk_mib_total": meta["disk_bytes_total"] / _MIB,
        "disk_by_kind": dict(meta["disk_by_kind"]),
        "disk_by_kind_mib": {k: v / _MIB for k, v in meta["disk_by_kind"].items()},
        "file_count": meta["file_count"],
    }


def _health_and_disk(snap96: dict, snap89: dict, snap72: dict) -> dict:
    m96, m89, m72 = snap96["meta"], snap89["meta"], snap72["meta"]
    d96, d89 = m96["duration_hours"], m89["duration_hours"]
    b96, b89, b72 = m96["disk_bytes_total"], m89["disk_bytes_total"], m72["disk_bytes_total"]
    lin_168 = b96 * (168.0 / d96) if d96 > 0 else 0.0
    rate_89_96 = ((b96 - b89) / (d96 - d89)) if (d96 > d89) else 0.0
    marg_168 = b96 + rate_89_96 * (168.0 - d96)
    return {
        "snapshots": {"72h": _snap_health(snap72), "89h": _snap_health(snap89), "96h": _snap_health(snap96)},
        "disk_projection_168h": {
            "target_hours": 168.0, "dur_h_72h": m72["duration_hours"], "dur_h_89h": d89, "dur_h_96h": d96,
            "bytes_72h": b72, "bytes_89h": b89, "bytes_96h": b96,
            "mib_72h": b72 / _MIB, "mib_89h": b89 / _MIB, "mib_96h": b96 / _MIB,
            "linear_96h_bytes": lin_168, "linear_96h_mib": lin_168 / _MIB,
            "marginal_89_to_96_bytes_per_hour": rate_89_96,
            "marginal_168h_bytes": marg_168, "marginal_168h_mib": marg_168 / _MIB,
            "by_kind_168h_linear_mib": {k: (v * (168.0 / d96) / _MIB) if d96 > 0 else 0.0
                                        for k, v in m96["disk_by_kind"].items()},
        },
    }


def _agg_ports(snap: dict, arms: tuple[str, ...], tiers: tuple[str, ...] = TIERS_ORDER) -> dict:
    ports = snap["portfolios"]
    keys = [(a, t) for a in arms for t in tiers if (a, t) in ports]
    w0 = sum(ports[k]["w0_e8"] for k in keys)
    real_e8 = sum(ports[k]["realized_e8"] for k in keys)
    upnl_e8 = sum(ports[k]["upnl_e8"] for k in keys)
    eq_e8 = sum(ports[k]["equity_mtm_e8"] for k in keys)
    deq_e8 = sum(ports[k]["delta_equity_mtm_e8"] for k in keys)
    return {
        "w0_e8": w0, "realized_e8": real_e8, "upnl_e8": upnl_e8,
        "equity_mtm_e8": eq_e8, "delta_equity_mtm_e8": deq_e8,
        "delta_equity_mtm_pct": (deq_e8 * 100.0 / w0) if w0 else 0.0,
        "vault_locked_e8": sum(ports[k]["vault_locked_e8"] for k in keys),
        "liq_debt_e8": sum(ports[k]["liq_debt_e8"] for k in keys),
        "liq_debt_paid_e8": sum(ports[k]["liq_debt_paid_e8"] for k in keys),
        "liq_debt_accum_e8": sum(ports[k]["liq_debt_accum_e8"] for k in keys),
        "trades": sum(ports[k]["trades_count"] for k in keys),
        "liqs": sum(ports[k]["liqs_count"] for k in keys),
        "cycle_flushes": sum(ports[k]["cycle_flushes"] for k in keys),
        "prune_count": sum(ports[k]["prune_count"] for k in keys),
        "open_positions_count": sum(len(ports[k]["open_positions"]) for k in keys),
    }


def _arm_row_with_deltas(r96: dict, r89: dict, r72: dict, label: str) -> dict:
    row = {"arm": label, **r96,
           "equity_mtm_72h_e8": r72["equity_mtm_e8"], "delta_equity_mtm_72h_e8": r72["delta_equity_mtm_e8"],
           "equity_mtm_89h_e8": r89["equity_mtm_e8"], "delta_equity_mtm_89h_e8": r89["delta_equity_mtm_e8"]}
    for tag, base in (("72h", r72), ("89h", r89)):
        for fld in ("realized_e8", "upnl_e8", "equity_mtm_e8", "delta_equity_mtm_e8",
                    "vault_locked_e8", "trades", "liqs", "cycle_flushes"):
            row[f"delta_vs_{tag}_{fld}"] = r96[fld] - base[fld]
    return row


def _arm_scoreboard(snap96: dict, snap89: dict, snap72: dict) -> dict:
    by_arm = {}
    for arm in ARMS_ORDER:
        by_arm[arm] = _arm_row_with_deltas(
            _agg_ports(snap96, (arm,)), _agg_ports(snap89, (arm,)), _agg_ports(snap72, (arm,)), arm,
        )
    all11 = _arm_row_with_deltas(
        _agg_ports(snap96, ARMS_ORDER), _agg_ports(snap89, ARMS_ORDER), _agg_ports(snap72, ARMS_ORDER), "All-11",
    )
    ports_44 = []
    for arm in ARMS_ORDER:
        for tier in TIERS_ORDER:
            p96 = _agg_ports(snap96, (arm,), (tier,))
            p89 = _agg_ports(snap89, (arm,), (tier,))
            ports_44.append({
                "arm": arm, "tier": tier, **p96,
                "delta_vs_89h_equity_mtm_e8": p96["equity_mtm_e8"] - p89["equity_mtm_e8"],
                "delta_vs_89h_realized_e8": p96["realized_e8"] - p89["realized_e8"],
                "delta_vs_89h_upnl_e8": p96["upnl_e8"] - p89["upnl_e8"],
                "delta_vs_89h_trades": p96["trades"] - p89["trades"],
                "delta_vs_89h_liqs": p96["liqs"] - p89["liqs"],
            })
    return {"order": list(ARMS_ORDER), "by_arm": by_arm, "all_11_total": all11, "portfolios_44": ports_44}


def _duel_rec(snap96: dict, snap89: dict, ref_arms: tuple[str, ...], chal_arms: tuple[str, ...],
              tiers: tuple[str, ...], label_info: dict) -> dict:
    r96, c96 = _agg_ports(snap96, ref_arms, tiers), _agg_ports(snap96, chal_arms, tiers)
    r89, c89 = _agg_ports(snap89, ref_arms, tiers), _agg_ports(snap89, chal_arms, tiers)
    w89 = r89["delta_equity_mtm_e8"] > c89["delta_equity_mtm_e8"]
    w96 = r96["delta_equity_mtm_e8"] > c96["delta_equity_mtm_e8"]
    return {
        **label_info, "w0_e8": r96["w0_e8"],
        "h89": {"ref_delta_e8": r89["delta_equity_mtm_e8"], "chal_delta_e8": c89["delta_equity_mtm_e8"],
                "ref_equity_e8": r89["equity_mtm_e8"], "chal_equity_e8": c89["equity_mtm_e8"],
                "diff_chal_minus_ref_e8": c89["delta_equity_mtm_e8"] - r89["delta_equity_mtm_e8"], "ref_wins": w89},
        "h96": {"ref_delta_e8": r96["delta_equity_mtm_e8"], "chal_delta_e8": c96["delta_equity_mtm_e8"],
                "ref_equity_e8": r96["equity_mtm_e8"], "chal_equity_e8": c96["equity_mtm_e8"],
                "diff_chal_minus_ref_e8": c96["delta_equity_mtm_e8"] - r96["delta_equity_mtm_e8"], "ref_wins": w96},
        "flipped_89_to_96": (w89 != w96),
    }


def _scale_matrix(snap96: dict, snap89: dict) -> dict:
    by_arm_scale: dict[str, dict] = {}
    for arm in ARMS_ORDER:
        by_arm_scale[arm] = {}
        for sname, tiers in _SCALE_TIERS.items():
            a89, a96 = _agg_ports(snap89, (arm,), tiers), _agg_ports(snap96, (arm,), tiers)
            by_arm_scale[arm][sname] = {
                "89h": a89, "96h": a96, "delta_89_to_96_e8": a96["equity_mtm_e8"] - a89["equity_mtm_e8"],
            }
    families = {"Ref": COHORT_ARMS["Ref"], "CycleV1": COHORT_ARMS["CycleV1"], "CycleV2": COHORT_ARMS["CycleV2"],
                "F3": COHORT_ARMS["F3"], "M1Ref_M4Ref": ("M1_Ref", "M4_Ref")}
    by_family = {
        fam: {sn: {"89h": _agg_ports(snap89, arms, ts), "96h": _agg_ports(snap96, arms, ts)} for sn, ts in _SCALE_TIERS.items()}
        for fam, arms in families.items()
    }
    large_8 = [_duel_rec(snap96, snap89, (f"{m}_Ref",), (f"{m}_{v}",), _SCALE_TIERS["Large"],
                         {"model": m, "variant": v, "ref_arm": f"{m}_Ref", "chal_arm": f"{m}_{v}", "scale": "Large"})
               for m, v in _DUELS_8]
    small_8 = [_duel_rec(snap96, snap89, (f"{m}_Ref",), (f"{m}_{v}",), _SCALE_TIERS["Small"],
                         {"model": m, "variant": v, "ref_arm": f"{m}_Ref", "chal_arm": f"{m}_{v}", "scale": "Small"})
               for m, v in _DUELS_8]
    tier_16 = [_duel_rec(snap96, snap89, (f"{m}_Ref",), (f"{m}_{v}",), (t,),
                         {"model": m, "variant": v, "ref_arm": f"{m}_Ref", "chal_arm": f"{m}_{v}", "tier": t})
               for m, v in _DUELS_8 for t in ("Tier1000", "Tier2000")]
    ref_vs_f3_4 = [_duel_rec(snap96, snap89, ("M1_Ref", "M4_Ref"), COHORT_ARMS["F3"], (t,),
                             {"tier": t, "ref_cohort": "M1Ref+M4Ref", "chal_cohort": "F3"})
                   for t in TIERS_ORDER]
    ref_vs_f3_agg = {sn: _duel_rec(snap96, snap89, ("M1_Ref", "M4_Ref"), COHORT_ARMS["F3"], _SCALE_TIERS[sn],
                                   {"scale": sn, "ref_cohort": "M1Ref+M4Ref", "chal_cohort": "F3"})
                     for sn in ("Small", "Large", "All")}
    w_l8_89 = sum(1 for d in large_8 if d["h89"]["ref_wins"])
    w_l8_96 = sum(1 for d in large_8 if d["h96"]["ref_wins"])
    w_s8_89 = sum(1 for d in small_8 if d["h89"]["ref_wins"])
    w_s8_96 = sum(1 for d in small_8 if d["h96"]["ref_wins"])
    w_t16_89 = sum(1 for d in tier_16 if d["h89"]["ref_wins"])
    w_t16_96 = sum(1 for d in tier_16 if d["h96"]["ref_wins"])
    return {
        "tiers_and_scales": list(_SCALE_TIERS.keys()), "by_variant_arm": by_arm_scale, "by_cohort_family": by_family,
        "large_8_duels": large_8, "small_8_duels": small_8, "per_tier_16_duels": tier_16,
        "ref_vs_f3_4_tiers": ref_vs_f3_4, "ref_vs_f3_aggregates": ref_vs_f3_agg,
        "summary": {
            "large_8_ref_wins_89h": w_l8_89, "large_8_ref_wins_96h": w_l8_96, "large_8_total": len(large_8),
            "small_8_ref_wins_89h": w_s8_89, "small_8_ref_wins_96h": w_s8_96, "small_8_total": len(small_8),
            "per_tier_16_ref_wins_89h": w_t16_89, "per_tier_16_ref_wins_96h": w_t16_96, "per_tier_16_total": len(tier_16),
            "scale_inversion_held_89_to_96": (w_l8_89 == len(large_8) and w_l8_96 == len(large_8)),
            "any_large_duel_flipped": any(d["flipped_89_to_96"] for d in large_8),
        },
    }


def _empty_bucket() -> dict:
    return {k: 0 for k in _SPLIT_KEYS}


def _build_arm_splits(snap: dict) -> tuple[dict, dict]:
    eden_by_arm = {a: {"eden": _empty_bucket(), "ex_eden": _empty_bucket()} for a in ARMS_ORDER}
    side_by_arm = {a: {"Long": _empty_bucket(), "Short": _empty_bucket()} for a in ARMS_ORDER}
    for tr in snap["trades"]:
        arm, ek, sk = tr["arm"], ("eden" if tr["symbol"] == "EDENUSDT" else "ex_eden"), tr["side"]
        is_liq = int(tr["close_reason"] == "IsolatedLiquidation")
        for b in (eden_by_arm[arm][ek], side_by_arm[arm][sk]):
            b["closed_trades_realized_e8"] += tr["net_e8"]
            b["realized_e8"] += tr["net_e8"]
            b["trades"] += 1
            b["liqs"] += is_liq
    for (arm, _), p in snap["portfolios"].items():
        for op in p["open_positions"]:
            ek, sk = ("eden" if op["symbol"] == "EDENUSDT" else "ex_eden"), op["side"]
            o_real, o_upnl = op["open_realized_alloc_e8"], op["upnl_e8"]
            for b in (eden_by_arm[arm][ek], side_by_arm[arm][sk]):
                b["open_accrued_realized_e8"] += o_real
                b["realized_e8"] += o_real
                b["upnl_e8"] += o_upnl
    for d in (eden_by_arm, side_by_arm):
        for arm in ARMS_ORDER:
            for b in d[arm].values():
                b["mtm_pnl_e8"] = b["realized_e8"] + b["upnl_e8"]
    return eden_by_arm, side_by_arm


def _sum_buckets(buckets: list[dict]) -> dict:
    return {k: sum(b[k] for b in buckets) for k in _SPLIT_KEYS}


def _diff_bucket(b_hi: dict, b_lo: dict) -> dict:
    return {k: b_hi[k] - b_lo[k] for k in _SPLIT_KEYS}


def _pack_split(split_by_arm: dict, snap: dict, k1: str, k2: str, cohorts: tuple[str, ...]) -> dict:
    out = {}
    for name in (*cohorts, *ARMS_ORDER):
        arms = COHORT_ARMS.get(name, (name,))
        b1 = _sum_buckets([split_by_arm[a][k1] for a in arms])
        b2 = _sum_buckets([split_by_arm[a][k2] for a in arms])
        tot = _sum_buckets([b1, b2])
        ref = _agg_ports(snap, arms)
        drift = max(
            abs(tot["realized_e8"] - ref["realized_e8"]),
            abs(tot["upnl_e8"] - ref["upnl_e8"]),
            abs(tot["mtm_pnl_e8"] - ref["delta_equity_mtm_e8"]),
            abs(tot["trades"] - ref["trades"]),
            abs(tot["liqs"] - ref["liqs"]),
        )
        out[name] = {k1: b1, k2: b2, "total": tot, "conservation_drift_e8": drift}
    return out


def compute_mod_a(snap96: dict, snap89: dict, snap72: dict) -> dict:
    """Compute Module A (Health, Disk, 11-Arm Scoreboard, Scale Matrix, EDEN & Side splits)."""
    eden96, side96 = _build_arm_splits(snap96)
    _, side89 = _build_arm_splits(snap89)
    eden_cohorts = ("F3", "CycleV1", "CycleV2", "Ref", "M3", "All-11")
    side_cohorts = ("All-11", "F3", "CycleV1", "CycleV2", "Ref", "M3")
    eden_res = _pack_split(eden96, snap96, "eden", "ex_eden", eden_cohorts)
    side_0_96 = _pack_split(side96, snap96, "Long", "Short", side_cohorts)
    side_89_96 = {}
    for name in (*side_cohorts, *ARMS_ORDER):
        arms = COHORT_ARMS.get(name, (name,))
        l_d = _diff_bucket(_sum_buckets([side96[a]["Long"] for a in arms]), _sum_buckets([side89[a]["Long"] for a in arms]))
        s_d = _diff_bucket(_sum_buckets([side96[a]["Short"] for a in arms]), _sum_buckets([side89[a]["Short"] for a in arms]))
        tot = _sum_buckets([l_d, s_d])
        r96, r89 = _agg_ports(snap96, arms), _agg_ports(snap89, arms)
        drift = max(
            abs(tot["realized_e8"] - (r96["realized_e8"] - r89["realized_e8"])),
            abs(tot["upnl_e8"] - (r96["upnl_e8"] - r89["upnl_e8"])),
            abs(tot["mtm_pnl_e8"] - (r96["delta_equity_mtm_e8"] - r89["delta_equity_mtm_e8"])),
            abs(tot["trades"] - (r96["trades"] - r89["trades"])),
            abs(tot["liqs"] - (r96["liqs"] - r89["liqs"])),
        )
        side_89_96[name] = {"Long": l_d, "Short": s_d, "total": tot, "conservation_drift_e8": drift}

    sb = _arm_scoreboard(snap96, snap89, snap72)
    sb_drift = max(
        abs(sum(sb["by_arm"][a]["equity_mtm_e8"] for a in ARMS_ORDER) - sb["all_11_total"]["equity_mtm_e8"]),
        abs(sum(p["equity_mtm_e8"] for p in sb["portfolios_44"]) - sb["all_11_total"]["equity_mtm_e8"]),
    )
    max_cons_drift = max(
        sb_drift,
        *(v["conservation_drift_e8"] for v in eden_res.values()),
        *(v["conservation_drift_e8"] for v in side_0_96.values()),
        *(v["conservation_drift_e8"] for v in side_89_96.values()),
    )
    return {
        "health_and_disk": _health_and_disk(snap96, snap89, snap72),
        "arm_scoreboard_11": sb,
        "scale_matrix": _scale_matrix(snap96, snap89),
        "eden_vs_ex_eden": eden_res,
        "long_vs_short": {"0_to_96h": side_0_96, "89_to_96h": side_89_96},
        "max_conservation_drift_e8": max_cons_drift,
    }
