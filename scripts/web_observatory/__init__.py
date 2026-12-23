"""V4.3 CycleV2, TargetV3/V4 & Fortress V3 Web Observatory constants, universes, and strict arm/tier resolution."""
from __future__ import annotations

from typing import Any

E8, E8_F = 100_000_000, 100_000_000.0
CLASSIFICATION, M_CUM_V4, T_CRIT_V4 = "DIAGNOSTIC_ABLATION_ONLY", 344, 4.1806
GOAL_START_USD, GOAL_TARGET_USD = 100.0, 150.0
M4_MANUAL_MAX_TARGET_BPS = 590

V4_ARMS: tuple[tuple[str, str, str, str, bool, str, str], ...] = (
    ("M3Ref", "M3_Ref", "M3R", "M3Ref - M3_11 Ref (2A+2B+OptA+)", True, "M3_11", ""),
    ("M3CycleV2", "M3_CycleV2", "M3V2", "M3CycleV2 - M3_11 Cycle V2 (10%->35% + H1200)", False, "M3_11", "V2"),
    ("M3TargetV3", "M3_TargetV3", "M3V3", "M3TargetV3 - M3_11 Target V3 (+1.0% TargetMtmAll)", False, "M3_11", "TargetMtmAll"),
    ("M3Target01", "M3_Target01", "M3T1", "M3Target01 - M3_11 Target 01 Base Ref (+0.10%/+0.07% 50% Vault NET_50_50)", False, "M3_11", "TargetMtmAll"),
    ("M3Manual", "M3_Manual", "M3M", "M3Manual - M3_11 Manual Close/Cycle + Stepper (+VolCap + Hyper1200 + Fondo 1/5)", False, "M3_11", "Manual"),
    ("M5HeavyRef", "M5_Heavy_Ref", "M5R", "M5HeavyRef - M5_Heavy_17 Ref (2A+2B+OptA+)", True, "M5_HEAVY_17", ""),
    ("M5HeavyCycleV2", "M5_Heavy_CycleV2", "M5V2", "M5HeavyCycleV2 - M5_Heavy_17 Cycle V2 (10%->35% + H1200)", False, "M5_HEAVY_17", "V2"),
    ("M5HeavyTargetV3", "M5_Heavy_TargetV3", "M5V3", "M5HeavyTargetV3 - M5_Heavy_17 Target V3 (+1.0% TargetMtmAll)", False, "M5_HEAVY_17", "TargetMtmAll"),
    ("M5HeavyTarget01", "M5_Heavy_Target01", "M5T1", "M5HeavyTarget01 - M5_Heavy_17 Target 01 Base Ref (+0.10%/+0.07% 50% Vault NET_50_50)", False, "M5_HEAVY_17", "TargetMtmAll"),
    ("M5Manual", "M5_Manual", "M5M", "M5Manual - M5_HEAVY_17 Manual Close/Cycle + Stepper (+VolCap + Hyper1200 + Fondo 1/5)", False, "M5_HEAVY_17", "Manual"),
    ("M4Ref", "M4_Ref", "M4R", "M4Ref - UNIVERSE_18 Ref (2A+2B+OptA+)", True, "UNIVERSE_18", ""),
    ("M4FortressV3", "M4_FortressV3", "M4F3", "M4FortressV3 - UNIVERSE_18 Fortress V3 (V2+H1200+A2.4 72/40)", False, "UNIVERSE_18", "V2+A2.4"),
    ("M4TargetV3", "M4_TargetV3", "M4V3", "M4TargetV3 - UNIVERSE_18 Target V3 (+1.0% TargetMtmAll + A2.4 + DirDrift)", False, "UNIVERSE_18", "TargetMtmAll+A2.4"),
    ("M4TargetV4", "M4_TargetV4", "M4V4", "M4TargetV4 - UNIVERSE_18 Target V4 (+3.0%/+1.0% TargetMtmAll + A2.4 + DirDrift)", False, "UNIVERSE_18", "TargetMtmAll+A2.4"),
    ("M4Target01", "M4_Target01", "M4T1", "M4Target01 - UNIVERSE_18 Target 01 Base Ref (+0.10%/+0.07% 50% Vault NET_50_50)", False, "UNIVERSE_18", "TargetMtmAll"),
    ("M4Manual", "M4_Manual", "M4M", "M4Manual - UNIVERSE_18 Manual Close/Cycle + Stepper (+A2.4 + DirDrift + Fondo 1/5)", False, "UNIVERSE_18", "Manual+A2.4"),
)
FORTRESS_ARMS: frozenset[str] = frozenset({"M4FortressV3"})
STORM_SHIELD_ARMS: frozenset[str] = frozenset({"M4FortressV3", "M4TargetV3", "M4TargetV4", "M4Manual"})
TARGET01_ARMS: frozenset[str] = frozenset({"M3Target01", "M5HeavyTarget01", "M4Target01"})
TARGET_ARMS: frozenset[str] = frozenset({"M3TargetV3", "M5HeavyTargetV3", "M4TargetV3", "M4TargetV4", "M3Target01", "M5HeavyTarget01", "M4Target01"})
DIR_DRIFT_ARMS: frozenset[str] = frozenset({"M4TargetV3", "M4TargetV4", "M4Manual"})
MANUAL_ARMS: frozenset[str] = frozenset({"M3Manual", "M5Manual", "M4Manual"})
V4_TIERS: tuple[tuple[str, str, int], ...] = (
    ("Tier100", "$100", 100),
    ("Tier200", "$200", 200),
    ("Tier1000", "$1,000", 1000),
    ("Tier2000", "$2,000", 2000),
)
V4_DEFAULT_TIERS: tuple[str, ...] = ("Tier100", "Tier200", "Tier1000", "Tier2000")
TARGET_BPS_BY_ARM: dict[str, dict[str, int]] = {
    "M3TargetV3": {t: 100 for t in V4_DEFAULT_TIERS},
    "M5HeavyTargetV3": {t: 100 for t in V4_DEFAULT_TIERS},
    "M4TargetV3": {t: 100 for t in V4_DEFAULT_TIERS},
    "M4TargetV4": {"Tier100": 300, "Tier200": 300, "Tier1000": 100, "Tier2000": 100},
    "M3Target01": {"Tier100": 10, "Tier200": 10, "Tier1000": 7, "Tier2000": 7},
    "M5HeavyTarget01": {"Tier100": 10, "Tier200": 10, "Tier1000": 7, "Tier2000": 7},
    "M4Target01": {"Tier100": 10, "Tier200": 10, "Tier1000": 7, "Tier2000": 7},
}

_M3_11 = (
    "ADAUSDT", "AVAXUSDT", "DOGEUSDT", "DOTUSDT", "LINKUSDT",
    "NEARUSDT", "SOLUSDT", "SUIUSDT", "UNIUSDT", "XLMUSDT", "XRPUSDT",
)
_M5_HEAVY_17 = _M3_11 + (
    "AAVEUSDT", "LTCUSDT", "INJUSDT", "HBARUSDT", "APTUSDT", "OPUSDT",
)
_UNIVERSE_18 = _M3_11 + (
    "PENDLEUSDT", "EDENUSDT", "ENAUSDT", "STRKUSDT",
    "1000PEPEUSDT", "AAVEUSDT", "ALGOUSDT",
)
UNIVERSES: dict[str, tuple[str, ...]] = {
    "M3_11": _M3_11,
    "M5_HEAVY_17": _M5_HEAVY_17,
    "UNIVERSE_18": _UNIVERSE_18,
}

CAUSAL_DIFF_SPECS: tuple[tuple[str, str, str, str], ...] = (
    ("m3_v2_minus_m3_ref", "M3V2 - M3Ref", "M3CycleV2", "M3Ref"),
    ("m3_v3_minus_m3_v2", "M3V3 - M3V2", "M3TargetV3", "M3CycleV2"),
    ("m3_v3_minus_m3_ref", "M3V3 - M3Ref", "M3TargetV3", "M3Ref"),
    ("m3_t01_minus_m3_ref", "M3T1 - M3Ref", "M3Target01", "M3Ref"),
    ("m3_t01_minus_m3_v3", "M3T1 - M3V3", "M3Target01", "M3TargetV3"),
    ("m3_manual_minus_m3_ref", "M3Manual - M3Ref", "M3Manual", "M3Ref"),
    ("m3_manual_minus_m3_v2", "M3Manual - M3V2", "M3Manual", "M3CycleV2"),
    ("m5_heavy_v2_minus_m5_heavy_ref", "M5V2 - M5Ref", "M5HeavyCycleV2", "M5HeavyRef"),
    ("m5_heavy_v3_minus_m5_heavy_v2", "M5V3 - M5V2", "M5HeavyTargetV3", "M5HeavyCycleV2"),
    ("m5_heavy_v3_minus_m5_heavy_ref", "M5V3 - M5Ref", "M5HeavyTargetV3", "M5HeavyRef"),
    ("m5_heavy_t01_minus_m5_heavy_ref", "M5T1 - M5Ref", "M5HeavyTarget01", "M5HeavyRef"),
    ("m5_heavy_t01_minus_m5_heavy_v3", "M5T1 - M5V3", "M5HeavyTarget01", "M5HeavyTargetV3"),
    ("m5_manual_minus_m5_heavy_ref", "M5Manual - M5Ref", "M5Manual", "M5HeavyRef"),
    ("m5_manual_minus_m5_heavy_v2", "M5Manual - M5V2", "M5Manual", "M5HeavyCycleV2"),
    ("m5_heavy_v2_minus_m3_v2", "M5V2 - M3V2", "M5HeavyCycleV2", "M3CycleV2"),
    ("m5_heavy_v3_minus_m3_v3", "M5V3 - M3V3", "M5HeavyTargetV3", "M3TargetV3"),
    ("m5_heavy_ref_minus_m3_ref", "M5Ref - M3Ref", "M5HeavyRef", "M3Ref"),
    ("m4_fortress_v3_minus_m4_ref", "M4FortressV3 - M4Ref", "M4FortressV3", "M4Ref"),
    ("m4_v3_minus_m4_fortress_v3", "M4V3 - M4FortressV3", "M4TargetV3", "M4FortressV3"),
    ("m4_v3_minus_m4_ref", "M4V3 - M4Ref", "M4TargetV3", "M4Ref"),
    ("m4_v4_minus_m4_fortress_v3", "M4V4 - M4FortressV3", "M4TargetV4", "M4FortressV3"),
    ("m4_v4_minus_m4_v3", "M4V4 - M4V3", "M4TargetV4", "M4TargetV3"),
    ("m4_v4_minus_m4_ref", "M4V4 - M4Ref", "M4TargetV4", "M4Ref"),
    ("m4_t01_minus_m4_ref", "M4T1 - M4Ref", "M4Target01", "M4Ref"),
    ("m4_t01_minus_m4_v3", "M4T1 - M4V3", "M4Target01", "M4TargetV3"),
    ("m4_ref_minus_m3_ref", "M4Ref - M3Ref", "M4Ref", "M3Ref"),
    ("m4_fortress_v3_minus_m3_v2", "M4FortressV3 - M3V2", "M4FortressV3", "M3CycleV2"),
    ("m4_manual_minus_m4_ref", "M4Manual - M4Ref", "M4Manual", "M4Ref"),
    ("m4_manual_minus_m4_fortress_v3", "M4Manual - M4FortressV3", "M4Manual", "M4FortressV3"),
)
CAUSAL_DIFF_PAIRS: tuple[tuple[str, str, str], ...] = tuple(
    (lbl, a, b) for _, lbl, a, b in CAUSAL_DIFF_SPECS
)
CAUSAL_DIFF_IDS: dict[tuple[str, str], str] = {
    (a, b): did for did, _, a, b in CAUSAL_DIFF_SPECS
}

ARM_META: dict[str, tuple[str, str, str, bool, str, str]] = {
    a: (vd, sh, lb, tr, un, cv) for a, vd, sh, lb, tr, un, cv in V4_ARMS
}
_RUST_NAMES = {
    "M3Ref": "M3_REF",
    "M3CycleV2": "M3_CYCLE_V2",
    "M3TargetV3": "M3_TARGET_V3",
    "M3Target01": "M3_TARGET_01",
    "M3Manual": "M3_MANUAL",
    "M5HeavyRef": "M5_HEAVY_REF",
    "M5HeavyCycleV2": "M5_HEAVY_CYCLE_V2",
    "M5HeavyTargetV3": "M5_HEAVY_TARGET_V3",
    "M5HeavyTarget01": "M5_HEAVY_TARGET_01",
    "M5Manual": "M5_MANUAL",
    "M4Ref": "M4_REF",
    "M4FortressV3": "M4_FORTRESS_V3",
    "M4TargetV3": "M4_TARGET_V3",
    "M4TargetV4": "M4_TARGET_V4",
    "M4Target01": "M4_TARGET_01",
    "M4Manual": "M4_MANUAL",
}
ARM_ALIASES: dict[str, str] = {}
for _a, _vd, _sh, *_ in V4_ARMS:
    _extras = (
        f"{_sh[:2]}-{_sh[2:]}" if len(_sh) > 2 else _sh,
    )
    for _tok in (_a, _vd, _sh, _RUST_NAMES[_a], *_extras):
        ARM_ALIASES[_tok] = _a
        ARM_ALIASES[_tok.upper().replace("_", "").replace("-", "")] = _a
_TIER_ALIASES: dict[str, str] = {
    "tier100": "Tier100", "100": "Tier100",
    "tier200": "Tier200", "200": "Tier200",
    "tier1000": "Tier1000", "1000": "Tier1000",
    "tier2000": "Tier2000", "2000": "Tier2000",
}
_TIER_LABELS = {t: lbl for t, lbl, _ in V4_TIERS}
_TIER_USD = {t: usd for t, _, usd in V4_TIERS}
_FORBIDDEN = frozenset({"", "all", "todos", "todas", "todo", "any", "*", "all_arms", "all_tiers"})


def is_forbidden_all(raw: Any) -> bool:
    """Return True if raw represents an empty, wildcard, or cross-entity aggregate selector."""
    if raw is None:
        return True
    s = str(raw).strip().lower()
    if s in _FORBIDDEN or "*" in s or s.startswith(("todos ", "todas ", "all ")):
        return True
    return any(p.strip() in _FORBIDDEN for p in s.replace(";", ",").split(","))


def compact_arm_key(raw: Any) -> str:
    """Return uppercased arm token stripped of underscores, dashes, and spaces."""
    return str(raw or "").strip().upper().replace("_", "").replace("-", "").replace(" ", "")


def norm_arm_any(raw: Any) -> str:
    """Normalize active V4.3 arm names; returns '' if unrecognized."""
    k = compact_arm_key(raw)
    return ARM_ALIASES.get(k) or ARM_ALIASES.get(str(raw or "").strip()) or ""


def resolve_arm_strict(raw: Any) -> str:
    """Strictly resolve an active V4.3 arm identifier, rejecting aggregates and unknown names."""
    if is_forbidden_all(raw):
        raise ValueError(f"forbidden aggregate or empty arm: {raw!r}")
    if (key := compact_arm_key(raw)) in ARM_ALIASES:
        return ARM_ALIASES[key]
    raise ValueError(f"unknown V4.3 arm: {raw!r}")


def resolve_tier_strict(raw: Any) -> str:
    """Strictly resolve a V4.3 capital tier, rejecting aggregates and unknown tiers."""
    if is_forbidden_all(raw):
        raise ValueError(f"forbidden aggregate or empty tier: {raw!r}")
    key = str(raw).strip().lower().replace("$", "").replace(",", "").replace("_", "").replace("-", "").replace(" ", "")
    if key in _TIER_ALIASES:
        return _TIER_ALIASES[key]
    raise ValueError(f"unknown V4.3 tier: {raw!r}")


def norm_tier_or_empty(raw: Any) -> str:
    """Normalize a V4.3 tier name or return '' when empty, forbidden, or unknown."""
    try:
        return resolve_tier_strict(raw)
    except ValueError:
        return ""


def tier_w0_e8(tier: str) -> int:
    """Return exact W_0 in E8 units for a valid V4.3 tier."""
    return _TIER_USD[resolve_tier_strict(tier)] * E8


def format_tier_label(tier: str) -> str:
    """Return display label (e.g. '$100', '$1,000') for a V4.3 tier."""
    return _TIER_LABELS.get(norm_tier_or_empty(tier), str(tier))


def vault_dir_for_arm(arm: str) -> str:
    """Return isolated vault subdirectory name for a valid V4.3 arm."""
    return ARM_META[resolve_arm_strict(arm)][0]


def universe_for_arm(arm: str) -> tuple[str, ...]:
    """Return exact immutable operable symbol universe tuple for a valid V4.3 arm."""
    return UNIVERSES[ARM_META[resolve_arm_strict(arm)][4]]


def is_fortress_arm(arm: str) -> bool:
    """Return True if arm is a Fortress V3 variant."""
    return resolve_arm_strict(arm) in FORTRESS_ARMS


def is_target_arm(arm: str) -> bool:
    """Return True if arm uses TargetMtmAll cycle flushing."""
    return resolve_arm_strict(arm) in TARGET_ARMS


def is_target01_arm(arm: str) -> bool:
    """Return True if arm is a Target01 base Ref variant (+0.10%/+0.07% + 50% Vault NET_50_50)."""
    return resolve_arm_strict(arm) in TARGET01_ARMS


def compute_cycle_totals(portfolios: list[dict[str, Any]], raw_totals: Any = None) -> dict[str, Any]:
    """Compute canonical closed-cycle totals globally, by group (M3/M5/M4), and by arm."""
    arms_order = [a for a, *_ in V4_ARMS]
    by_arm = {a: 0 for a in arms_order}
    if isinstance(raw_totals, dict) and isinstance(raw_totals.get("by_arm"), dict):
        for k, v in raw_totals["by_arm"].items():
            try:
                by_arm[str(k)] = max(0, int(v or 0))
            except (TypeError, ValueError):
                continue
    elif portfolios:
        for p in portfolios:
            arm = str(p.get("arm") or "")
            if arm:
                try:
                    by_arm[arm] = by_arm.get(arm, 0) + max(0, int(p.get("cycles_completed") or 0))
                except (TypeError, ValueError):
                    continue
    by_group = {"M3": 0, "M5": 0, "M4": 0}
    for arm, cnt in by_arm.items():
        if arm.startswith("M3"):
            by_group["M3"] += cnt
        elif arm.startswith("M5"):
            by_group["M5"] += cnt
        else:
            by_group["M4"] += cnt
    return {"global": sum(by_arm.values()), "by_group": by_group, "by_arm": by_arm}


def uses_storm_shield_arm(arm: str) -> bool:
    """Return True if arm enforces StormShield A2.4 entry gating."""
    return resolve_arm_strict(arm) in STORM_SHIELD_ARMS


def uses_dir_drift_arm(arm: str) -> bool:
    """Return True if arm enforces EXP_05_DIR_DRIFT entry gating."""
    return resolve_arm_strict(arm) in DIR_DRIFT_ARMS


def target_bps_for(arm: str, tier: str) -> int | None:
    """Return cycle target threshold in bps (10, 7, 100, or 300) for TargetMtmAll arms, else None."""
    canon_arm = resolve_arm_strict(arm)
    canon_tier = resolve_tier_strict(tier)
    tbl = TARGET_BPS_BY_ARM.get(canon_arm)
    return tbl.get(canon_tier) if tbl is not None else None


def is_manual_arm(arm: str) -> bool:
    """Return True if arm is one of the manual operator-controlled variants (M3Manual, M5Manual, M4Manual)."""
    return resolve_arm_strict(arm) in MANUAL_ARMS


def arm_badge_label(arm: str) -> str:
    """Return canonical UI badge label ('Ref', 'V2+', 'V3 Fortress', 'Target01', 'Target V3/V4', 'MANUAL') for an arm."""
    canon = resolve_arm_strict(arm)
    if canon in MANUAL_ARMS:
        return "MANUAL"
    if canon in TARGET01_ARMS:
        return "Target01 (+0.10%/+0.07%)"
    if canon == "M4TargetV4":
        return "Target V4 (+3.0%/+1.0%)"
    if canon == "M4TargetV3":
        return "Target V3 (+1.0% A2.4)"
    if canon in TARGET_ARMS:
        return "Target V3 (+1.0%)"
    if canon in FORTRESS_ARMS:
        return "V3 Fortress"
    cv = ARM_META[canon][5]
    if cv == "V2":
        return "V2+"
    return "Ref"
