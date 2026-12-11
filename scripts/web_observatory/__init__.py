"""V4 Cycle-Flush Web Observatory constants, universes, and strict arm/tier resolution."""
from __future__ import annotations

from typing import Any

E8, E8_F = 100_000_000, 100_000_000.0
CLASSIFICATION, M_CUM_V4, T_CRIT_V4 = "DIAGNOSTIC_ABLATION_ONLY", 321, 4.1649
M_CUM_V13, T_CRIT_V13 = M_CUM_V4, T_CRIT_V4
MICRO64_W0_E8, TARGET_95_E8 = 64 * E8, 95 * E8

V4_ARMS: tuple[tuple[str, str, str, str, bool, str, str], ...] = (
    ("M3Ref", "M3_Ref", "M3Ref", "M3Ref - V1.3.1 Std 12 (2A+2B+OptA+)", True, "STANDARD_12", ""),
    ("M1Ref", "M1_Ref", "M1Ref", "M1Ref - V1.3.1 HiVol 12 (2A+2B+OptA+)", True, "HIVOL_12", ""),
    ("M1CycleV1", "M1_CycleV1", "M1-V1", "M1CycleV1 - HiVol Cycle V1 (15%->35%)", False, "HIVOL_12", "V1"),
    ("M1CycleV2", "M1_CycleV2", "M1-V2", "M1CycleV2 - HiVol Cycle V2 (10%->35%)", False, "HIVOL_12", "V2"),
    ("M1CycleV3", "M1_CycleV3", "M1-V3", "M1CycleV3 - HiVol Cycle V3 (Flex-Ratchet)", False, "HIVOL_12", "V3"),
    ("M4Ref", "M4_Ref", "M4Ref", "M4Ref - V1.3.1 18-Coins (2A+2B+OptA+)", True, "UNIVERSE_18", ""),
    ("M4CycleV1", "M4_CycleV1", "M4-V1", "M4CycleV1 - 18-Coins Cycle V1 (15%->35%)", False, "UNIVERSE_18", "V1"),
    ("M4CycleV2", "M4_CycleV2", "M4-V2", "M4CycleV2 - 18-Coins Cycle V2 (10%->35%)", False, "UNIVERSE_18", "V2"),
    ("M4CycleV3", "M4_CycleV3", "M4-V3", "M4CycleV3 - 18-Coins Cycle V3 (Flex-Ratchet)", False, "UNIVERSE_18", "V3"),
)
V4_TIERS: tuple[tuple[str, str, int], ...] = (
    ("Micro64", "$64", 64), ("Tier200", "$200", 200), ("Tier500", "$500", 500),
    ("Tier1000", "$1,000", 1000), ("Control2000", "$2,000", 2000),
)
V4_DEFAULT_TIERS: tuple[str, ...] = ("Micro64", "Tier500", "Control2000")
V13_ARMS, V13_TIERS = V4_ARMS, V4_TIERS

_STD12 = ("ADAUSDT", "AVAXUSDT", "DOGEUSDT", "DOTUSDT", "LINKUSDT", "NEARUSDT", "PENDLEUSDT", "SOLUSDT", "SUIUSDT", "UNIUSDT", "XLMUSDT", "XRPUSDT")
_HV12 = ("ZETAUSDT", "IOTXUSDT", "STRKUSDT", "RIVERUSDT", "EDENUSDT", "ALGOUSDT", "NMRUSDT", "ENAUSDT", "1000PEPEUSDT", "FILUSDT", "UNIUSDT", "DOGEUSDT")
_EX6 = ("EDENUSDT", "ENAUSDT", "STRKUSDT", "1000PEPEUSDT", "AAVEUSDT", "ALGOUSDT")
UNIVERSES: dict[str, tuple[str, ...]] = {"STANDARD_12": _STD12, "HIVOL_12": _HV12, "UNIVERSE_18": _STD12 + _EX6}

CAUSAL_DIFF_PAIRS: tuple[tuple[str, str, str], ...] = (
    ("M1V1 - M1Ref", "M1CycleV1", "M1Ref"),
    ("M1V2 - M1Ref", "M1CycleV2", "M1Ref"),
    ("M1V3 - M1Ref", "M1CycleV3", "M1Ref"),
    ("M4V1 - M4Ref", "M4CycleV1", "M4Ref"),
    ("M4V2 - M4Ref", "M4CycleV2", "M4Ref"),
    ("M4V3 - M4Ref", "M4CycleV3", "M4Ref"),
    ("M1Ref - M3Ref", "M1Ref", "M3Ref"),
    ("M4Ref - M3Ref", "M4Ref", "M3Ref"),
)
ARM_META: dict[str, tuple[str, str, str, bool, str, str]] = {a: (vd, sh, lb, tr, un, cv) for a, vd, sh, lb, tr, un, cv in V4_ARMS}
_RUST_NAMES = {
    "M3Ref": "M3_REF", "M1Ref": "M1_REF",
    "M1CycleV1": "M1_CYCLE_V1", "M1CycleV2": "M1_CYCLE_V2", "M1CycleV3": "M1_CYCLE_V3",
    "M4Ref": "M4_REF",
    "M4CycleV1": "M4_CYCLE_V1", "M4CycleV2": "M4_CYCLE_V2", "M4CycleV3": "M4_CYCLE_V3",
}
ARM_ALIASES: dict[str, str] = {}
for _a, _vd, _sh, *_ in V4_ARMS:
    for _tok in (_a, _vd, _sh, _RUST_NAMES[_a]):
        ARM_ALIASES[_tok] = _a
        ARM_ALIASES[_tok.upper().replace("_", "").replace("-", "")] = _a
LEGACY_ARM_ALIASES: dict[str, str] = {
    "M1ANTILOSSSV": "M1Ref", "M3ANTILOSSSPRTBOUNDED": "M3Ref",
    "M3M2STEROIDS12": "M3Ref", "M1M2STEROIDSHIVOL": "M1Ref", "M4M2STEROIDS18": "M4Ref",
    "M3": "M3Ref", "M1": "M1Ref", "M4": "M4Ref",
}
_TIER_ALIASES: dict[str, str] = {
    "micro64": "Micro64", "tier64": "Micro64", "64": "Micro64", "tier200": "Tier200", "200": "Tier200",
    "tier500": "Tier500", "500": "Tier500", "tier1000": "Tier1000", "1000": "Tier1000",
    "control2000": "Control2000", "tier2000": "Control2000", "2000": "Control2000",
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
    """Normalize V4 or legacy V1.3 arm names; returns '' if unrecognized."""
    k = compact_arm_key(raw)
    return ARM_ALIASES.get(k) or ARM_ALIASES.get(str(raw or "").strip()) or LEGACY_ARM_ALIASES.get(k) or ""


def resolve_arm_strict(raw: Any) -> str:
    """Strictly resolve a V4 arm identifier, rejecting aggregates and unknown names."""
    if is_forbidden_all(raw):
        raise ValueError(f"forbidden aggregate or empty arm: {raw!r}")
    if (key := compact_arm_key(raw)) in ARM_ALIASES:
        return ARM_ALIASES[key]
    raise ValueError(f"unknown V4 arm: {raw!r}")


def resolve_tier_strict(raw: Any) -> str:
    """Strictly resolve a V4 capital tier, rejecting aggregates and unknown tiers."""
    if is_forbidden_all(raw):
        raise ValueError(f"forbidden aggregate or empty tier: {raw!r}")
    key = str(raw).strip().lower().replace("$", "").replace(",", "").replace("_", "").replace("-", "").replace(" ", "")
    if key in _TIER_ALIASES:
        return _TIER_ALIASES[key]
    raise ValueError(f"unknown V4 tier: {raw!r}")


def norm_tier_or_empty(raw: Any) -> str:
    """Normalize a V4 tier name or return '' when empty, forbidden, or unknown."""
    try:
        return resolve_tier_strict(raw)
    except ValueError:
        return ""


def tier_w0_e8(tier: str) -> int:
    """Return exact W_0 in E8 units for a valid V4 tier."""
    return _TIER_USD[resolve_tier_strict(tier)] * E8


def format_tier_label(tier: str) -> str:
    """Return display label (e.g. '$64', '$500') for a V4 tier."""
    return _TIER_LABELS.get(norm_tier_or_empty(tier), str(tier))


def vault_dir_for_arm(arm: str) -> str:
    """Return isolated vault subdirectory name for a valid V4 arm."""
    return ARM_META[resolve_arm_strict(arm)][0]


def universe_for_arm(arm: str) -> tuple[str, ...]:
    """Return exact immutable operable symbol universe tuple for a valid V4 arm."""
    return UNIVERSES[ARM_META[resolve_arm_strict(arm)][4]]


def cycle_variant_for_arm(arm: str) -> str:
    """Return Cycle-Flush variant ('V1', 'V2', 'V3', or '') for a valid V4 arm."""
    return ARM_META[resolve_arm_strict(arm)][5]
