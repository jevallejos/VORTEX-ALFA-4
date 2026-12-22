"""Algorithmic backward-compatible reader for historical V4.1/V4.2.1 vault directories and diffs."""
from __future__ import annotations

from pathlib import Path
import re
import shutil
import subprocess
from typing import Any, Callable

from . import (
    ARM_META, CAUSAL_DIFF_IDS, E8_F, UNIVERSES,
    arm_badge_label, compact_arm_key, format_tier_label, is_forbidden_all,
    is_fortress_arm, is_manual_arm, is_target01_arm, is_target_arm, norm_arm_any, norm_tier_or_empty,
    target_bps_for, universe_for_arm, uses_dir_drift_arm, uses_storm_shield_arm,
)
from .vault_records import MIB, _f, _i

_V4_SVCS = ("vortex-alfa4-168h.service", "vortex-alfa4-web.service", "vortex-alfa4-tg.service")


def _cmd_out(args: list[str]) -> str:
    try:
        return subprocess.check_output(args, text=True, timeout=1.5, stderr=subprocess.DEVNULL)
    except Exception:
        return ""


def collect_server_health(base_dir: Path) -> dict[str, Any]:
    """Collect host RAM, disk, and systemd service telemetry for /api/status and /api/audit."""
    services, mem, df, dt, dp = {}, {}, 0.0, 0.0, 0.0
    for svc in _V4_SVCS:
        kv = dict(
            ln.split("=", 1)
            for ln in _cmd_out([
                "systemctl", "show", svc,
                "-p", "ActiveState", "-p", "SubState", "-p", "NRestarts",
                "-p", "MemoryCurrent", "-p", "MemoryPeak",
            ]).splitlines()
            if "=" in ln
        )
        mc, mp = kv.get("MemoryCurrent", ""), kv.get("MemoryPeak", "")
        services[svc] = {
            "state": kv.get("ActiveState", "unknown"), "sub": kv.get("SubState", ""),
            "restarts": _i(kv.get("NRestarts")),
            "mem_mib": round(int(mc) / MIB, 1) if mc.isdigit() else 0.0,
            "peak_mib": round(int(mp) / MIB, 1) if mp.isdigit() else 0.0,
        }
    try:
        for ln in Path("/proc/meminfo").read_text(encoding="utf-8", errors="ignore").splitlines():
            if ln.startswith(("MemTotal:", "MemAvailable:", "SwapTotal:", "SwapFree:")):
                mem[ln.split(":", 1)[0]] = _i(ln.split()[1])
    except OSError:
        pass
    try:
        du = shutil.disk_usage(str(base_dir if base_dir.exists() else Path.cwd()))
        df = round(du.free / (1024.0 ** 3), 2)
        dt = round(du.total / (1024.0 ** 3), 2)
        dp = round(100.0 * du.used / max(1, du.total), 1)
    except OSError:
        pass
    warns = [
        ln for ln in _cmd_out(["journalctl", "-u", _V4_SVCS[0], "-n", "120", "--no-pager"]).splitlines()
        if any(t in ln.lower() for t in ("error", "warn", "traceback", "exception", "fail"))
    ][-8:]
    return {
        "services": services,
        "host_ram_avail_mb": round(mem.get("MemAvailable", 0) / 1024.0, 0),
        "host_ram_total_mb": round(mem.get("MemTotal", 0) / 1024.0, 0),
        "host_swap_used_mb": round(max(0, mem.get("SwapTotal", 0) - mem.get("SwapFree", 0)) / 1024.0, 0),
        "disk_free_gb": df, "disk_total_gb": dt, "disk_used_pct": dp, "warnings": warns,
    }

_VAULT_SENTINELS = ("trades.jsonl", "events.jsonl", "regime_1m.jsonl", "summary.json", "open_snap_15m.jsonl")
_HIST_VAULT_DIR_RE = re.compile(r"^M\d+_(?:Heavy_)?(?:Ref|CycleV\d+|FortressV\d+|TargetV\d+|Target01|Manual)$")
_ARM_PARTS_RE = re.compile(r"^(M\d+)(?:Heavy)?(Ref|CycleV\d+|FortressV\d+|TargetV\d+|Target01|Manual)$")
_DIFF_ID_PAIR_RE = re.compile(r"^([a-z0-9_]+)_minus_([a-z0-9_]+)$")


_ARM_TOKEN_RE = re.compile(
    r"^(M\d+)(HEAVY)?(REF|R|CYCLEV\d+|V\d+|FORTRESSV\d+|F\d+|TARGETV\d+|TARGET01|MANUAL)$", re.I
)


def canon_from_token(raw: str) -> str:
    """Convert any arm token or directory name into canonical PascalCase without underscores."""
    if hit := norm_arm_any(raw):
        return hit
    cleaned = re.sub(r"[^A-Za-z0-9]+", "", str(raw or "").strip())
    if not cleaned:
        return ""
    if m := _ARM_TOKEN_RE.match(cleaned):
        fam = m.group(1).upper()
        heavy = "Heavy" if m.group(2) else ""
        tail = m.group(3).upper()
        if tail in ("REF", "R"):
            sub = "Ref"
        elif tail == "TARGET01":
            sub = "Target01"
        elif tail == "MANUAL":
            sub = "Manual"
        elif tail.startswith("CYCLEV"):
            sub = f"CycleV{tail[6:]}"
        elif tail.startswith("V"):
            sub = f"CycleV{tail[1:]}"
        elif tail.startswith("FORTRESSV"):
            sub = f"FortressV{tail[9:]}"
        elif tail.startswith("TARGETV"):
            sub = f"TargetV{tail[7:]}"
        else:
            sub = f"FortressV{tail[1:]}"
        return f"{fam}{heavy}{sub}"
    return cleaned


def dir_from_canon(canon: str) -> str:
    """Derive vault directory name (e.g. 'M3_Ref' or 'M5_Heavy_CycleV2') from canonical arm."""
    if canon in ARM_META:
        return ARM_META[canon][0]
    s = re.sub(r"^(M\d+)(Heavy)?", lambda m: f"{m.group(1)}_{'Heavy_' if m.group(2) else ''}", canon)
    return s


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


def arm_badge_any(arm: str) -> str:
    """Return UI badge label for active or historical arms."""
    if arm in ARM_META:
        return arm_badge_label(arm)
    _, _, _, _, _, cyc_var = synth_arm_meta(arm)
    if "Manual" in arm or cyc_var == "Manual":
        return "MANUAL"
    if "Target01" in arm:
        return "Target01 (+0.10%/+0.07%)"
    if "TargetV4" in arm:
        return "Target V4 (+3.0%/+1.0%)"
    if "TargetV" in arm:
        return "Target V3 (+1.0%)"
    if "Fortress" in arm:
        return "V3 Fortress"
    if cyc_var == "V2":
        return "V2+"
    if cyc_var.startswith("V"):
        return f"{cyc_var}+"
    return "Ref"


def is_fortress_any(arm: str) -> bool:
    """Return True if active or historical arm is a Fortress variant."""
    if arm in ARM_META:
        return is_fortress_arm(arm)
    return "Fortress" in arm


def is_target_any(arm: str) -> bool:
    """Return True if active or historical arm uses TargetMtmAll cycle flushing."""
    return is_target_arm(arm) if arm in ARM_META else ("TargetV" in arm or "Target01" in arm)


def is_target01_any(arm: str) -> bool:
    """Return True if active or historical arm is a Target01 base Ref variant."""
    return is_target01_arm(arm) if arm in ARM_META else ("Target01" in arm)


def is_manual_any(arm: str) -> bool:
    """Return True if active or historical arm is the M4Manual variant."""
    return is_manual_arm(arm) if arm in ARM_META else ("Manual" in arm)


def uses_storm_shield_any(arm: str) -> bool:
    """Return True if active or historical arm enforces StormShield A2.4."""
    return uses_storm_shield_arm(arm) if arm in ARM_META else ("Fortress" in arm or "Manual" in arm)


def uses_dir_drift_any(arm: str) -> bool:
    """Return True if active or historical arm enforces EXP_05_DIR_DRIFT."""
    return uses_dir_drift_arm(arm) if arm in ARM_META else ("Manual" in arm)


def target_bps_any(arm: str, tier: str) -> int | None:
    """Return target bps for active TargetMtmAll arm+tier, else None."""
    if arm not in ARM_META:
        return None
    try:
        return target_bps_for(arm, tier)
    except ValueError:
        return None


def universe_any(arm: str) -> tuple[str, ...]:
    """Return operable symbol universe tuple for active or historical arms."""
    if arm in ARM_META:
        return universe_for_arm(arm)
    _, _, _, _, univ_name, _ = synth_arm_meta(arm)
    return UNIVERSES.get(univ_name, UNIVERSES["UNIVERSE_18"])


def discover_vault_arms(
    vault_dir: Path | None,
    active_arms: dict[str, Any],
    hist_arms: dict[str, Any],
    make_cache: Callable[[str, str], Any],
) -> None:
    """Scan vault_dir for any historical V4.1/V4.2.1 arm directories without touching active constants."""
    if vault_dir is None or not vault_dir.is_dir():
        return
    active_vdirs = {c.vdir for c in active_arms.values()}
    try:
        entries = sorted(vault_dir.iterdir(), key=lambda p: p.name)
    except OSError:
        return
    for sub in entries:
        if not sub.is_dir() or sub.name in active_vdirs:
            continue
        if not (_HIST_VAULT_DIR_RE.match(sub.name) or any((sub / fn).is_file() for fn in _VAULT_SENTINELS)):
            continue
        canon = canon_from_token(sub.name)
        if canon and canon not in active_arms and canon not in hist_arms:
            hist_arms[canon] = make_cache(canon, sub.name)


def ensure_arm_cache(
    raw_arm: Any,
    active_arms: dict[str, Any],
    hist_arms: dict[str, Any],
    make_cache: Callable[[str, str], Any],
) -> str:
    """Resolve raw_arm to active cache or register a discovered historical arm cache."""
    if canon := norm_arm_any(raw_arm):
        return canon
    raw_s = str(raw_arm or "").strip()
    if not raw_s or is_forbidden_all(raw_s):
        return ""
    ck = compact_arm_key(raw_s)
    for k, c in hist_arms.items():
        if compact_arm_key(k) == ck or compact_arm_key(c.vdir) == ck or compact_arm_key(synth_arm_meta(k, c.vdir)[1]) == ck:
            return k
    canon = canon_from_token(raw_s)
    if canon and re.match(r"^M\d+[A-Za-z0-9]+$", canon):
        if canon not in active_arms and canon not in hist_arms:
            hist_arms[canon] = make_cache(canon, dir_from_canon(canon))
        return canon
    return ""


def resolve_historical_arm(raw_arm: Any, hist_arms: dict[str, Any]) -> str:
    """Resolve raw_arm strictly against discovered historical arms in hist_arms."""
    if is_forbidden_all(raw_arm):
        raise ValueError(f"forbidden aggregate or empty arm: {raw_arm!r}")
    ck = compact_arm_key(raw_arm)
    for k, c in hist_arms.items():
        short = synth_arm_meta(k, c.vdir)[1]
        if ck in (compact_arm_key(k), compact_arm_key(c.vdir), compact_arm_key(short)):
            return k
    raise ValueError(f"unknown V4.3 arm: {raw_arm!r}")


def sort_arms_canonical(present: set[str], active_order: tuple[str, ...] | list[str]) -> list[str]:
    """Return active arms in canonical order (filtered to present when non-empty), or M1->M3->M5->M4 for historical vaults."""
    active_list = list(active_order)
    if not present:
        return active_list
    if present.issubset(set(active_list)):
        return [a for a in active_list if a in present]
    fam_rank = {"M1": 1, "M3": 3, "M5": 5, "M4": 4}
    def _key(arm: str) -> tuple[int, int, str]:
        m = _ARM_PARTS_RE.match(arm)
        fam = m.group(1) if m else arm[:2]
        sub = m.group(2) if m else arm
        v_rank = (
            0 if sub == "Ref" else (
                1 if sub == "CycleV1" else (
                    2 if sub == "CycleV2" else (
                        3 if sub.startswith("Fortress") else (
                            4 if sub == "TargetV3" else (
                                5 if sub == "TargetV4" else (
                                    6 if sub == "Target01" else (7 if sub == "Manual" else 8)
                                )
                            )
                        )
                    )
                )
            )
        )
        return (fam_rank.get(fam, 9), v_rank, arm)
    return sorted(present, key=_key)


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
