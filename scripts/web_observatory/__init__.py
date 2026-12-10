"""V1.3 Web Observatory package constants, universes, and strict arm/tier resolution."""
from __future__ import annotations

from typing import Any

E8, E8_F = 100_000_000, 100_000_000.0
CLASSIFICATION, M_CUM_V13, T_CRIT_V13 = "DIAGNOSTIC_ABLATION_ONLY", 314, 4.162
MICRO64_W0_E8, TARGET_95_E8 = 64 * E8, 95 * E8
V13_ARMS: tuple[tuple[str, str, str, str, bool, str], ...] = (
    ("M0Gen2Sv", "M0_Gen2Sv", "M0", "M0 - Gen2Sv (Congelado V1.2)", False, "STANDARD_12"),
    ("M1M2SteroidsHiVol", "M1_HiVol", "M1", "M1 - M2 Steroids HiVol", True, "HIVOL_12"),
    ("M2GreenOptSv", "M2_GreenOptSv", "M2", "M2 - GreenOptSv (Campeon V1.2)", False, "STANDARD_12"),
    ("M3M2Steroids12", "M3_M2Steroids12", "M3", "M3 - M2 Steroids 12", True, "STANDARD_12"),
    ("M4M2Steroids18", "M4_18Coins", "M4", "M4 - M2 Steroids 18", True, "UNIVERSE_18"),
)
V13_TIERS: tuple[tuple[str, str, int], ...] = (
    ("Micro64", "$64", 64), ("Tier200", "$200", 200), ("Tier500", "$500", 500),
    ("Tier1000", "$1,000", 1000), ("Control2000", "$2,000", 2000),
)
_STD12 = ("ADAUSDT", "AVAXUSDT", "DOGEUSDT", "DOTUSDT", "LINKUSDT", "NEARUSDT", "PENDLEUSDT", "SOLUSDT", "SUIUSDT", "UNIUSDT", "XLMUSDT", "XRPUSDT")
_HV12 = ("ZETAUSDT", "IOTXUSDT", "STRKUSDT", "RIVERUSDT", "EDENUSDT", "ALGOUSDT", "NMRUSDT", "ENAUSDT", "1000PEPEUSDT", "FILUSDT", "UNIUSDT", "DOGEUSDT")
_EX6 = ("EDENUSDT", "ENAUSDT", "STRKUSDT", "1000PEPEUSDT", "AAVEUSDT", "ALGOUSDT")
UNIVERSES: dict[str, tuple[str, ...]] = {"STANDARD_12": _STD12, "HIVOL_12": _HV12, "UNIVERSE_18": _STD12 + _EX6}
CAUSAL_DIFF_PAIRS: tuple[tuple[str, str, str], ...] = (
    ("M2 - M0", "M2GreenOptSv", "M0Gen2Sv"), ("M3 - M2", "M3M2Steroids12", "M2GreenOptSv"),
    ("M1 - M3", "M1M2SteroidsHiVol", "M3M2Steroids12"), ("M4 - M3", "M4M2Steroids18", "M3M2Steroids12"),
)
ARM_META: dict[str, tuple[str, str, str, bool, str]] = {a: (vd, sh, lb, tr, un) for a, vd, sh, lb, tr, un in V13_ARMS}
_RUST_NAMES = {"M0Gen2Sv": "M0_GEN2_SV", "M1M2SteroidsHiVol": "M1_M2_STEROIDS_HIVOL", "M2GreenOptSv": "M2_GREEN_OPT_SV", "M3M2Steroids12": "M3_M2_STEROIDS_12", "M4M2Steroids18": "M4_M2_STEROIDS_18"}
ARM_ALIASES: dict[str, str] = {}
for _a, _vd, _sh, _, _, _ in V13_ARMS:
    for _tok in (_a, _vd, _sh, _RUST_NAMES[_a]):
        ARM_ALIASES[_tok] = _a
        ARM_ALIASES[_tok.upper().replace("_", "").replace("-", "")] = _a
LEGACY_ARM_ALIASES: dict[str, str] = {"M1ANTILOSSSV": "M1M2SteroidsHiVol", "M3ANTILOSSSPRTBOUNDED": "M3M2Steroids12"}
_TIER_ALIASES: dict[str, str] = {
    "micro64": "Micro64", "tier64": "Micro64", "64": "Micro64", "tier200": "Tier200", "200": "Tier200",
    "tier500": "Tier500", "500": "Tier500", "tier1000": "Tier1000", "1000": "Tier1000",
    "control2000": "Control2000", "tier2000": "Control2000", "2000": "Control2000",
}
_TIER_LABELS = {t: lbl for t, lbl, _ in V13_TIERS}
_TIER_USD = {t: usd for t, _, usd in V13_TIERS}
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
    """Normalize either V1.3 or legacy V1.2 arm names; returns '' if unrecognized."""
    k = compact_arm_key(raw)
    return ARM_ALIASES.get(k) or LEGACY_ARM_ALIASES.get(k) or ""


def resolve_arm_strict(raw: Any) -> str:
    """Strictly resolve a V1.3 arm identifier, rejecting aggregates and unknown names."""
    if is_forbidden_all(raw):
        raise ValueError(f"forbidden aggregate or empty arm: {raw!r}")
    if (key := compact_arm_key(raw)) in ARM_ALIASES:
        return ARM_ALIASES[key]
    raise ValueError(f"unknown V1.3 arm: {raw!r}")


def resolve_tier_strict(raw: Any) -> str:
    """Strictly resolve a V1.3 capital tier, rejecting aggregates and unknown tiers."""
    if is_forbidden_all(raw):
        raise ValueError(f"forbidden aggregate or empty tier: {raw!r}")
    key = str(raw).strip().lower().replace("$", "").replace(",", "").replace("_", "").replace("-", "").replace(" ", "")
    if key in _TIER_ALIASES:
        return _TIER_ALIASES[key]
    raise ValueError(f"unknown V1.3 tier: {raw!r}")


def norm_tier_or_empty(raw: Any) -> str:
    """Normalize a V1.3 tier name or return '' when empty, forbidden, or unknown."""
    try:
        return resolve_tier_strict(raw)
    except ValueError:
        return ""


def tier_w0_e8(tier: str) -> int:
    """Return exact W_0 in E8 units for a valid V1.3 tier."""
    return _TIER_USD[resolve_tier_strict(tier)] * E8


def format_tier_label(tier: str) -> str:
    """Return display label (e.g. '$64', '$1,000') for a V1.3 tier."""
    return _TIER_LABELS.get(norm_tier_or_empty(tier), str(tier))


def vault_dir_for_arm(arm: str) -> str:
    """Return isolated vault subdirectory name for a valid V1.3 arm."""
    return ARM_META[resolve_arm_strict(arm)][0]


def universe_for_arm(arm: str) -> tuple[str, ...]:
    """Return exact immutable operable symbol universe tuple for a valid V1.3 arm."""
    return UNIVERSES[ARM_META[resolve_arm_strict(arm)][4]]
