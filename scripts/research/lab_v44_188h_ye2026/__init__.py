"""VORTEX-ALFA-4.4 — 188h Year-End 2026 Forensic Audit SSOT Contract (K = 0)."""
from __future__ import annotations
import math
from typing import Any

SCHEMA_VERSION, STAGE_LABEL_188H = "audit_v431_188h_ye2026_v1", "STAGE1_EXPLORATORY_188H_YE2026"
K_BUDGET_SPENT, M_CUM_LIVE, T_CRIT_V4 = 0, 344, 4.1806
OFFICIAL_CUT_CLT, OFFICIAL_CUT_HOURS, SRE_CHECK_HOURS = "2027-01-11 01:01 CLT", 432.0, 336.0
NO_TOUCH_PROD_HOST, PROMOTION_FORBIDDEN_LT_432H = "sniper-tokio-4", True
EPISTEMIC_BANNER = f"{STAGE_LABEL_188H} | K = {K_BUDGET_SPENT} | M_cum_live = {M_CUM_LIVE} | t_crit = {T_CRIT_V4:.4f} | promotion_forbidden_lt_432h = {PROMOTION_FORBIDDEN_LT_432H}"
EPISTEMIC_TAGS: tuple[str, ...] = ("[EMPIRICAL_REAL_188H]", "[EXACT_REACCOUNTING_E8]", "[COUNTERFACTUAL_E8]", "[MODEL_PROXY]", "[INFERENCE]")
E8, NS_PER_SEC, HOUR_NS = 100_000_000, 1_000_000_000, 3_600_000_000_000
REGIME_SPLIT_PULSE, MAX_REPORT_BYTES = 5327, 28 * 1024
TS177_DEFAULT_NS, PSEQ177_DEFAULT, UP177_DEFAULT_SECS = 1798725294564721629, 10673, 640393
MEMORY_HIGH_MIB, MEMORY_MAX_MIB, WEB_MEMORY_HIGH_MIB, WEB_MEMORY_MAX_MIB = 832.0, 1024.0, 160.0, 256.0
REAL_TIERS: tuple[str, ...] = ("Tier100", "Tier200", "Tier1000", "Tier2000")
TIER_W0_E8: dict[str, int] = {t: int(t[4:]) * E8 for t in REAL_TIERS}
CLIP_NUM, CLIP_DEN, LEVERAGE_X = 21, 64, 5
MAX_OPEN_SLOTS, MAX_SLOTS_PER_SIDE, CAP4_OPEN_SLOTS, CAP4_SLOTS_PER_SIDE = 10, 5, 8, 4
TP_SAC_MAX_PCT, L5_ALERT_USD, MAX_WS_STREAMS = 4.0, 5000.0, 24
M3_11_SYMS: tuple[str, ...] = ("ADAUSDT", "AVAXUSDT", "DOGEUSDT", "DOTUSDT", "LINKUSDT", "NEARUSDT", "SOLUSDT", "SUIUSDT", "UNIUSDT", "XLMUSDT", "XRPUSDT")
M3_OPT_11_SYMS: tuple[str, ...] = ("AVAXUSDT", "DOGEUSDT", "DOTUSDT", "HBARUSDT", "LINKUSDT", "LTCUSDT", "NEARUSDT", "SOLUSDT", "SUIUSDT", "UNIUSDT", "XRPUSDT")
M5_17_SYMS: tuple[str, ...] = M3_11_SYMS + ("AAVEUSDT", "LTCUSDT", "INJUSDT", "HBARUSDT", "APTUSDT", "OPUSDT")
M5_L5CLEAN_15_SYMS: tuple[str, ...] = tuple(s for s in M5_17_SYMS if s not in ("AAVEUSDT", "OPUSDT"))
THIN_5_SYMS: frozenset[str] = frozenset({"STRKUSDT", "ALGOUSDT", "PENDLEUSDT", "EDENUSDT", "ENAUSDT"})
THIN_5_PLUS_PEPE: frozenset[str] = THIN_5_SYMS | frozenset({"1000PEPEUSDT"})
DROP_M4_FULL_THRESHOLDS: dict[str, float] = {
    "c1_thin5_pepe_liq_share_min_pct": 80.0, "c2_thin5_pepe_e2_slip_share_min_pct": 80.0,
    "c3_m4_e2_drag_vs_m3m5_max_usd": 0.0, "official_cut_hours": OFFICIAL_CUT_HOURS,
}
DEFAULT_PATHS: dict[str, str] = {
    "vault_188h": "data_local/audit_v431_188h/vault_v4_168h", "sre_188h": "data_local/audit_v431_188h/sre_188h_memory_stat.txt",
    "r1_188h": "data_local/audit_v431_188h/lab_v44_r1_188h_results.json", "r2_188h": "data_local/audit_v431_188h/lab_v44_r2_188h_results.json",
    "master_188h": "data_local/audit_v431_188h/lab_v44_master_188h_results.json", "v15_188h": "data_local/audit_v431_188h/lab_v44_vault15_simple_188h_results.json",
    "opt1_188h": "data_local/audit_v431_188h/lab_v44_opt1_deep112_188h_results.json", "m3m5_188h": "data_local/audit_v431_188h/lab_v44_m3m5_defenses_188h_results.json",
    "vault_177h_ls": "data_local/audit_v431_177h/vault_v4_168h/latest_state.json", "sre_177h": "data_local/audit_v431_177h/sre_177h_memory_stat.txt",
    "opt1_177h": "data_local/audit_v431_177h/lab_v44_opt1_deep112_177h_results.json", "m3m5_177h": "data_local/audit_v431_177h/lab_v44_m3m5_defenses_177h_results.json",
    "arch_177h": "data_local/audit_v431_177h/lab_v44_177h_arch_results.json", "vault_165h_ls": "data_local/audit_v431_165h/vault_v4_168h/latest_state.json",
    "sre_165h": "data_local/audit_v431_165h/sre_165h_memory_stat.txt", "opt1_165h": "data_local/audit_v431_165h/lab_v44_opt1_deep112_165h_results.json",
    "m3m5_165h": "data_local/audit_v431_165h/lab_v44_m3m5_defenses_165h_results.json", "sre_137h": "data_local/audit_v431_137h/sre_137h_memory_stat.txt",
    "opt1_137h": "data_local/audit_v431_137h/lab_v44_opt1_deep112_137h_results.json", "m3m5_137h": "data_local/audit_v431_137h/lab_v44_m3m5_defenses_137h_results.json",
    "sre_115h": "data_local/audit_v431_115h/sre_115h_memory_stat.txt", "m3m5_115h": "data_local/audit_v431_115h/lab_v44_m3m5_defenses_115h_results.json",
    "sre_112h": "data_local/audit_v431_112h/sre_112h_memory_stat.txt", "opt1_112h": "data_local/audit_v431_112h/lab_v44_opt1_deep112_results.json",
    "master_112h": "data_local/audit_v431_112h/lab_v44_master_112h_results.json", "r1_112h": "data_local/audit_v431_112h/lab_v44_r1_112h_results.json",
    "master_88h": "data_local/audit_v431_88h/lab_v44_master_88h_results.json", "r1_88h": "data_local/audit_v431_88h/lab_v44_r1_88h_results.json",
    "master_63h": "data_local/audit_v431_63h/lab_v44_master_63h_results.json", "r1_63h": "data_local/audit_v431_63h/lab_v44_r1_63h_results.json",
    "master_42h": "data_local/audit_v431_42h/lab_v44_master42h_results.json", "r1_42h": "data_local/audit_v431_42h/lab_v44_r1_42h_results.json",
}


def usd_e8(val_e8: int, digits: int = 4) -> float:
    """Convert exact i128 E8 integer to finite rounded USD float."""
    val = int(val_e8) / E8
    return round(val, digits) if math.isfinite(val) else 0.0


def eval_h43_09_l5_e2(notional_e8: int, l5_e8: int) -> tuple[float, float, int, bool, bool]:
    """Exact H43-09 L5 slippage: 0 <=20%, linear 0..15bp in 20..100%, 15+25*(r-1) >100%."""
    if notional_e8 <= 0 or l5_e8 <= 0: return 0.0, 0.0, 0, False, False
    r = notional_e8 / l5_e8
    g20, g100 = r > 0.20, r > 1.00
    xb = 0.0 if not g20 else (15.0 * (r - 0.20) / 0.80 if not g100 else 15.0 + 25.0 * (r - 1.0))
    return r, xb, max(0, int(round(notional_e8 * xb / 10_000.0))), g20, g100


def sanitize_json(obj: Any, ctx: str = "root") -> Any:
    """Recursively reject NaN/Inf floats and unsupported JSON types."""
    if obj is None or isinstance(obj, (bool, int, str)): return obj
    if isinstance(obj, float):
        if not math.isfinite(obj): raise ValueError(f"Non-finite float at {ctx}: {obj!r}")
        return obj
    if isinstance(obj, dict): return {str(k): sanitize_json(v, f"{ctx}.{k}") for k, v in obj.items()}
    if isinstance(obj, (list, tuple)): return [sanitize_json(v, f"{ctx}[{i}]") for i, v in enumerate(obj)]
    raise TypeError(f"Unsupported JSON type at {ctx}: {type(obj).__name__}")
