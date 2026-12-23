"""Historical arm metadata synthesis and causal differential normalization for V4.1/V4.2.1 retrocompat."""
from __future__ import annotations

import re
from typing import Any, Callable

from . import ARM_META, CAUSAL_DIFF_IDS, E8_F, format_tier_label, norm_tier_or_empty
from .vault_io import _f, _i

_ARM_PARTS_RE = re.compile(r"^(M\d+)(?:Heavy)?(Ref|CycleV\d+|FortressV\d+|TargetV\d+|Target01|Manual)$")
_DIFF_ID_PAIR_RE = re.compile(r"^([a-z0-9_]+)_minus_([a-z0-9_]+)$")


def dir_from_canon(canon: str) -> str:
    """Derive vault directory name (e.g. 'M3_Ref' or 'M5_Heavy_CycleV2') from canonical arm."""
    if canon in ARM_META:
        return ARM_META[canon][0]
    return re.sub(r"^(M\d+)(Heavy)?", lambda m: f"{m.group(1)}_{'Heavy_' if m.group(2) else ''}", canon)


def synth_arm_meta(arm: str, vdir: str = "") -> tuple[str, str, str, bool, str, str]:
    """Return active or synthesized (vdir, short, label, tr_on, univ_name, cyc_var) metadata."""
    if arm in ARM_META:
        return ARM_META[arm]
    vd = vdir or dir_from_canon(arm)
    m = _ARM_PARTS_RE.match(arm)
    fam = m.group(1) if m else arm[:2]
    sub = m.group(2) if m else ""
    tr_on = sub == "Ref"
    if sub.startswith("Fortress"):
        short = f"{fam}F{sub[9:] or '3'}"
        cyc_var = "V1+A2.4"
    elif sub == "Target01":
        short = f"{fam}T1"
        cyc_var = "TargetMtmAll"
    elif sub.startswith("TargetV"):
        short = f"{fam}V{sub[7:]}"
        cyc_var = "TargetMtmAll"
    elif sub.startswith("CycleV"):
        short = f"{fam}V{sub[6:]}"
        cyc_var = f"V{sub[6:]}"
    elif sub == "Manual":
        short = f"{fam}M"
        cyc_var = "Manual"
    elif sub == "Ref":
        short = f"{fam}R"
        cyc_var = ""
    else:
        short = arm[:6]
        cyc_var = ""
    univ_name = "UNIVERSE_18" if fam == "M4" else ("M5_HEAVY_17" if fam == "M5" else "M3_11")
    return (vd, short, f"{arm} (Historical)", tr_on, univ_name, cyc_var)


def _norm_diff_entry(
    row: dict[str, Any], tier: str, diff_id: str, resolve_any: Callable[[Any], str],
) -> dict[str, Any] | None:
    a = resolve_any(row.get("arm_a"))
    b = resolve_any(row.get("arm_b"))
    if (not a or not b) and (m := _DIFF_ID_PAIR_RE.match(diff_id)):
        a, b = resolve_any(m.group(1)), resolve_any(m.group(2))
    pair = str(row.get("pair") or (f"{a} - {b}" if a and b else diff_id)).strip()
    if not pair:
        return None
    d_mtm = _f(row.get("d_mtm_usd") if row.get("d_mtm_usd") is not None else row.get("d_e_mtm_usd"))
    if d_mtm == 0.0 and row.get("d_mtm_e8") is not None:
        d_mtm = _i(row.get("d_mtm_e8")) / E8_F
    d_net = _f(row.get("d_net_usd")) if row.get("d_net_usd") is not None else (_i(row.get("d_net_e8")) / E8_F)
    return {
        "id": diff_id or CAUSAL_DIFF_IDS.get((a, b), ""),
        "pair": pair, "arm_a": a, "arm_b": b, "tier": tier, "tier_label": format_tier_label(tier),
        "d_mtm_usd": round(d_mtm, 4), "d_e_mtm_usd": round(d_mtm, 4),
        "d_op_wallet_usd": round(_f(row.get("d_op_wallet_usd")), 4),
        "d_vault_locked_usd": round(_f(row.get("d_vault_locked_usd")), 4),
        "d_net_usd": round(d_net, 4), "d_fees_usd": round(_f(row.get("d_fees_usd")), 4),
        "d_mae95_bps": round(_f(row.get("d_mae95_bps")), 2),
        "d_mo15s_bps": round(_f(row.get("d_mo15s_bps")), 2),
        "d_wr_pct": round(_f(row.get("d_wr_pct")), 2),
        "d_liq": _i(row.get("d_liq")),
    }


def build_historical_diffs(
    active_arms: list[str], active_tiers: list[str], by_key: dict[tuple[str, str], dict[str, Any]],
    sum_all: dict[str, Any] | None, existing_keys: set[tuple[str, str, str]],
    resolve_any: Callable[[Any], str],
) -> list[dict[str, Any]]:
    """Compute historical arm differentials and parse legacy differentials from old summary JSONs."""
    out: list[dict[str, Any]] = []
    seen = set(existing_keys)
    hist_only = [a for a in active_arms if a not in ARM_META]
    if hist_only:
        pairs: list[tuple[str, str, str]] = []
        fam_ref = {a[:2]: a for a in active_arms if a.endswith("Ref")}
        for a in active_arms:
            if not a.endswith("Ref") and (ref := fam_ref.get(a[:2])) and (a not in ARM_META or ref not in ARM_META):
                sh_a = synth_arm_meta(a)[1]
                pairs.append((f"{sh_a} - {ref}", a, ref))
        for fam in ("M1", "M5", "M4"):
            if (r_a := fam_ref.get(fam)) and (r_b := fam_ref.get("M3")) and (r_a not in ARM_META or r_b not in ARM_META):
                pairs.append((f"{r_a} - {r_b}", r_a, r_b))
        for tier in active_tiers:
            for lbl, a, b in pairs:
                if (a, b, tier) in seen:
                    continue
                if (pa := by_key.get((a, tier))) and (pb := by_key.get((b, tier))):
                    seen.add((a, b, tier))
                    d_mtm = round(pa["e_total_mtm_usd"] - pb["e_total_mtm_usd"], 4)
                    out.append({
                        "id": CAUSAL_DIFF_IDS.get((a, b), ""),
                        "pair": lbl, "arm_a": a, "arm_b": b, "tier": tier, "tier_label": format_tier_label(tier),
                        "d_mtm_usd": d_mtm, "d_e_mtm_usd": d_mtm,
                        "d_op_wallet_usd": round(pa["op_wallet_usd"] - pb["op_wallet_usd"], 4),
                        "d_vault_locked_usd": round(pa["vault_locked_usd"] - pb["vault_locked_usd"], 4),
                        "d_net_usd": round(pa["net_usd"] - pb["net_usd"], 4),
                        "d_fees_usd": round(pa["fees_usd"] - pb["fees_usd"], 4),
                        "d_mae95_bps": round(pa["mae_p95_bps"] - pb["mae_p95_bps"], 2),
                        "d_mo15s_bps": round(pa["markout_15s_bps"] - pb["markout_15s_bps"], 2),
                        "d_wr_pct": round(pa["win_rate_pct"] - pb["win_rate_pct"], 2),
                        "d_liq": pa["liquidations_count"] - pb["liquidations_count"],
                    })
    if isinstance(sum_all, dict):
        s_in = sum_all.get("summary") if isinstance(sum_all.get("summary"), dict) else {}
        raw_d = sum_all.get("differentials") or sum_all.get("paired_differentials") or s_in.get("differentials") or s_in.get("paired_differentials")
        items: list[tuple[str, str, dict[str, Any]]] = []
        if isinstance(raw_d, list):
            for row in raw_d:
                if isinstance(row, dict) and (t := norm_tier_or_empty(row.get("tier"))):
                    items.append((t, str(row.get("id") or row.get("key") or ""), row))
        elif isinstance(raw_d, dict):
            for k1, v1 in raw_d.items():
                if not isinstance(v1, dict):
                    continue
                if t := norm_tier_or_empty(k1):
                    for k2, v2 in v1.items():
                        if isinstance(v2, dict):
                            items.append((t, str(k2), v2))
                else:
                    for k2, v2 in v1.items():
                        if isinstance(v2, dict) and (t2 := norm_tier_or_empty(k2)):
                            items.append((t2, str(k1), v2))
        for tier, did, row in items:
            if norm := _norm_diff_entry(row, tier, did, resolve_any):
                key = (norm["arm_a"] or norm["pair"], norm["arm_b"], tier)
                if key not in seen:
                    seen.add(key)
                    out.append(norm)
    return out
