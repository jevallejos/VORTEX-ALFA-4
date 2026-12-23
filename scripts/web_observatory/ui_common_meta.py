"""SSOT JS constants and shared badge/button CSS tokens for all V4.3 Web Observatory views."""

from __future__ import annotations

import json

from . import (
    CAUSAL_DIFF_SPECS,
    UNIVERSES,
    V4_ARMS,
    V4_DEFAULT_TIERS,
    V4_TIERS,
    arm_badge_label,
    is_manual_arm,
    is_target01_arm,
    is_target_arm,
    uses_dir_drift_arm,
    uses_storm_shield_arm,
)

_UNIV_UI_MAP: dict[str, str] = {
    "M3_11": "M3_11",
    "M5_HEAVY_17": "M5_17",
    "UNIVERSE_18": "U18",
}


def _js(obj: object) -> str:
    return json.dumps(obj, ensure_ascii=True, separators=(",", ":"))


def _build_ui_constants_js() -> str:
    arms_order = [arm for arm, *_ in V4_ARMS]
    arm_meta_ui = {
        arm: {
            "code": short,
            "fam": arm[:2],
            "univ": _UNIV_UI_MAP.get(univ_key, univ_key),
            "variant": arm_badge_label(arm),
            "isTarget": is_target_arm(arm),
            "isTarget01": is_target01_arm(arm),
            "isManual": is_manual_arm(arm),
            "usesSS": uses_storm_shield_arm(arm),
            "usesDD": uses_dir_drift_arm(arm),
        }
        for arm, _vd, short, _lbl, _tr, univ_key, _cv in V4_ARMS
    }
    tier_w0 = {t: usd for t, _lbl, usd in V4_TIERS}
    tier_lbl = {t: lbl for t, lbl, _usd in V4_TIERS}
    fallback_entries = ",".join(
        f"{_js(arm)}:{_UNIV_UI_MAP.get(univ_key, 'M3_11')}"
        for arm, _vd, _sh, _lbl, _tr, univ_key, _cv in V4_ARMS
    )
    diff_specs = [list(spec) for spec in CAUSAL_DIFF_SPECS]
    return "\n".join([
        f"const ARMS_ORDER = {_js(arms_order)};",
        f"const ARM_META_UI = {_js(arm_meta_ui)};",
        f"const DEFAULT_TIERS = {_js(list(V4_DEFAULT_TIERS))};",
        "const MAX_TOTAL_SLOTS = 10;",
        f"const TIER_W0 = {_js(tier_w0)};",
        f"const TIER_LBL = {_js(tier_lbl)};",
        f"const M3_11 = {_js(list(UNIVERSES['M3_11']))};",
        f"const M5_17 = {_js(list(UNIVERSES['M5_HEAVY_17']))};",
        f"const U18 = {_js(list(UNIVERSES['UNIVERSE_18']))};",
        f"const FALLBACK_UNIV = {{{fallback_entries}}};",
        f"const DIFF_SPECS = {_js(diff_specs)};",
    ])


UI_CONSTANTS_JS: str = _build_ui_constants_js()

SHARED_BADGE_CSS: str = r"""
.btn-ok { background: #065f46; border-color: #10b981; color: #ecfdf5; font-weight: 700; }
.btn-alt { background: #312e81; border-color: #4f46e5; color: #eef2ff; font-weight: 700; }
.badge { display: inline-flex; align-items: center; padding: 2px 8px; border-radius: 999px; font-size: 10.5px; font-weight: 700; white-space: nowrap; }
.b-ok { background: #064e3b; color: #6ee7b7; border: 1px solid rgba(52, 211, 153, 0.35); }
.b-warn { background: #78350f; color: #fde68a; border: 1px solid rgba(251, 191, 36, 0.35); }
.b-bad { background: #7f1d1d; color: #fecaca; border: 1px solid rgba(248, 113, 113, 0.4); }
.b-info { background: #0c4a6e; color: #7dd3fc; border: 1px solid rgba(56, 189, 248, 0.35); }
.b-cyc { background: #312e81; color: #c4b5fd; border: 1px solid rgba(167, 139, 250, 0.4); }
.b-ref { background: #0c4a6e; color: #7dd3fc; border: 1px solid rgba(56, 189, 248, 0.45); }
.b-v1 { background: #312e81; color: #c4b5fd; border: 1px solid rgba(167, 139, 250, 0.45); }
.b-v2 { background: #134e4a; color: #5eead4; border: 1px solid rgba(45, 212, 191, 0.4); }
.b-f3 { background: #78350f; color: #fde68a; border: 1px solid rgba(251, 191, 36, 0.55); }
.b-t01 { background: #1e293b; color: #7dd3fc; border: 1px solid rgba(56, 189, 248, 0.55); }
.b-cov { background: #064e3b; color: #6ee7b7; border: 1px solid rgba(52, 211, 153, 0.5); }
.b-tv3 { background: #1e3a5f; color: #93c5fd; border: 1px solid rgba(96, 165, 250, 0.5); }
.b-tv4 { background: #4c1d95; color: #e9d5ff; border: 1px solid rgba(192, 132, 252, 0.55); }
.b-manual { background: #431407; color: #fdba74; border: 1px solid rgba(249, 115, 22, 0.65); }
.btn-manual { background: #9a3412; color: #fff7ed; border: 1px solid #fb923c; border-radius: 6px; padding: 2px 8px; font-size: 10.5px; font-weight: 700; cursor: pointer; white-space: nowrap; }
.btn-manual:hover:not(:disabled) { background: #c2410c; border-color: #fdba74; }
.btn-manual:disabled { opacity: 0.45; cursor: not-allowed; }
.b-dd { background: #422006; color: #fdba74; border: 1px solid rgba(251, 146, 60, 0.45); }
"""

__all__ = ["SHARED_BADGE_CSS", "UI_CONSTANTS_JS"]
