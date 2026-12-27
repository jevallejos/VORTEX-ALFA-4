"""SRE cgroup v2 memory.stat parser, MemoryHigh=832 MiB risk classifier & 168h/432h projections.

Read-only forensic auditor for VORTEX-ALFA-4.4 88.79h delta (K = 0, pure Python stdlib).
Distinguishes empirical [EMPIRICAL_REAL_88H] telemetry from [MODEL_PROXY] forward projections.
"""

from __future__ import annotations

import math
from pathlib import Path
import re
from typing import Any

from . import MEMORY_HIGH_MIB, MEMORY_MAX_MIB, OFFICIAL_CUT_CLT, OFFICIAL_CUT_HOURS
from lab_v44_master42h.loader_42h import ns_to_iso, round_clean, safe_float, safe_int

MIB_BYTES, GIB_MIB = 1_048_576.0, 1024.0
CGROUP_STAT_KEYS = ("anon", "file", "inactive_file", "active_file", "slab", "sock", "pagetables", "kernel_stack")
ACCOUNTED_TOP_KEYS = ("anon", "file", "slab", "sock", "pagetables", "kernel_stack")
CGROUP_168H_ROLES = frozenset({"engine", "feeder", "bash_wrapper"})
_SIZE_RE = re.compile(r"^\s*([0-9]+(?:\.[0-9]+)?)\s*([KMGTP]?)(?:i?B)?\s*$", re.IGNORECASE)
_PS_RE = re.compile(r"^\s*(\d+)\s+(\d+)\s+(\d+)\s+(\S+)\s+(.+?)\s*$")
_UNIT_MIB = {"": 1.0 / MIB_BYTES, "K": 1.0 / 1024.0, "M": 1.0, "G": 1024.0, "T": 1_048_576.0, "P": 1_073_741_824.0}
_SECTION_HINTS = (("memory.stat", "memstat"), ("free -m", "free"), ("df -h", "df"), ("ps rss", "ps"), ("vault", "vault"))
_ROLE_HINTS = (
    ("vortex_paper_ablation_web.py", "web"), ("live_feeder_bybit.py", "feeder"),
    ("vortex_alfa4_telegram.py", "telegram"), ("run_v4_168h.sh", "bash_wrapper"),
)
_FREE_MEM_KEYS = ("mem_total_mib", "mem_used_mib", "mem_free_mib", "mem_shared_mib", "mem_buff_cache_mib", "mem_available_mib")
_FREE_SWAP_KEYS = ("swap_total_mib", "swap_used_mib", "swap_free_mib")


def _parse_size_to_mib(token: str) -> float:
    """Parse human-readable binary size token (e.g. '620M', '13G', '6.0G') to MiB."""
    m = _SIZE_RE.match(token or "")
    return round_clean(safe_float(m.group(1), 0.0) * _UNIT_MIB.get(m.group(2).upper(), 0.0), 4) if m else 0.0


def _parse_etime_secs(token: str) -> int:
    """Parse ps etimes (integer seconds) or etime ([DD-]HH:MM:SS) to integer seconds."""
    tok = (token or "").strip()
    if tok.isdigit(): return int(tok)
    days, tok = (safe_int(tok.split("-", 1)[0], 0), tok.split("-", 1)[1]) if "-" in tok else (0, tok)
    p = [safe_int(x, 0) for x in tok.split(":")]
    if len(p) == 3: return days * 86400 + p[0] * 3600 + p[1] * 60 + p[2]
    return (days * 86400 + p[0] * 60 + p[1]) if len(p) == 2 else safe_int(tok, 0)


def _classify_ps_role(cmd: str) -> str:
    """Classify VORTEX host process role deterministically from its command line."""
    low = cmd.lower()
    if "vortex-alfa" in low and "paper-live-ablation" in low: return "engine"
    return next((role for needle, role in _ROLE_HINTS if needle in low), "other")


def _ols_kib(pts: list[tuple[float, float]]) -> dict[str, Any]:
    """Compute exact OLS slope (KiB/h), intercept, R^2, and range for (hour, KiB) pairs."""
    n = len(pts)
    if n == 0:
        return {"n": 0, "t_start_h": 0.0, "t_end_h": 0.0, "slope_kib_per_h": 0.0, "intercept_kib": 0.0,
                "r2": 0.0, "start_kib": 0.0, "end_kib": 0.0, "delta_kib": 0.0, "min_kib": 0.0, "max_kib": 0.0}
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    mx, my = sum(xs) / n, sum(ys) / n
    sxx, sxy, syy = sum((x - mx) ** 2 for x in xs), sum((x - mx) * (y - my) for x, y in pts), sum((y - my) ** 2 for y in ys)
    slope = (sxy / sxx) if sxx > 1e-12 else 0.0
    r2 = ((sxy * sxy) / (sxx * syy)) if (sxx > 1e-12 and syy > 1e-12) else 0.0
    return {
        "n": n, "t_start_h": round_clean(xs[0], 4), "t_end_h": round_clean(xs[-1], 4),
        "slope_kib_per_h": round_clean(slope, 3), "intercept_kib": round_clean(my - slope * mx, 2),
        "r2": round_clean(r2, 4), "start_kib": round_clean(ys[0], 1), "end_kib": round_clean(ys[-1], 1),
        "delta_kib": round_clean(ys[-1] - ys[0], 1), "min_kib": round_clean(min(ys), 1), "max_kib": round_clean(max(ys), 1),
    }


def parse_memory_stat_txt(text: str) -> dict[str, Any]:
    """Deterministically parse read-only SRE cgroup v2 memory.stat & host hardware capture."""
    utc_str = cgroup_path = vault_du_raw = vault_du_path = ""
    pids_before: dict[str, int] = {}
    hdr = {"memory.current": 0, "memory.high": 0, "memory.max": 0, "memory.swap.current": 0}
    stat_bytes: dict[str, int] = {k: 0 for k in CGROUP_STAT_KEYS}
    free_m = {k: 0 for k in (*_FREE_MEM_KEYS, *_FREE_SWAP_KEYS)}
    df_root: dict[str, Any] = {"filesystem": "", "size": "", "used": "", "avail": "", "mounted_on": "",
                               "use_pct": 0.0, "size_gib": 0.0, "used_gib": 0.0, "avail_gib": 0.0}
    ps_rss: list[dict[str, Any]] = []
    vault_du_mib, section = 0.0, "header"

    for raw_line in text.replace("\r\n", "\n").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("==="): continue
        if line.startswith("---"):
            section = next((sec for hint, sec in _SECTION_HINTS if hint in line.lower()), "other"); continue
        if section == "header":
            if line.startswith("UTC:"): utc_str = line.split(":", 1)[1].strip()
            elif line.startswith("CGROUP:"): cgroup_path = line.split(":", 1)[1].strip()
            elif line.startswith("PIDS_BEFORE:"):
                for tok in line.split(":", 1)[1].split():
                    if "=" in tok:
                        k, v = tok.split("=", 1); pids_before[k.strip()] = safe_int(v.strip(), 0)
            elif "=" in line:
                k, v = line.split("=", 1)
                if k.strip() in hdr: hdr[k.strip()] = safe_int(v.strip(), 0)
        elif section == "memstat":
            parts = line.split()
            if len(parts) >= 2: stat_bytes[parts[0]] = safe_int(parts[1], 0)
        elif section == "free":
            parts = line.split()
            if parts[0] == "Mem:" and len(parts) >= 7:
                for i, k in enumerate(_FREE_MEM_KEYS, 1): free_m[k] = safe_int(parts[i], 0)
            elif parts[0] == "Swap:" and len(parts) >= 4:
                for i, k in enumerate(_FREE_SWAP_KEYS, 1): free_m[k] = safe_int(parts[i], 0)
        elif section == "df":
            parts = line.split()
            if len(parts) >= 6 and parts[0].lower() != "filesystem":
                df_root = {
                    "filesystem": parts[0], "size": parts[1], "used": parts[2], "avail": parts[3],
                    "use_pct": round_clean(safe_float(parts[4].rstrip("%"), 0.0), 2), "mounted_on": parts[5],
                    "size_gib": round_clean(_parse_size_to_mib(parts[1]) / GIB_MIB, 4),
                    "used_gib": round_clean(_parse_size_to_mib(parts[2]) / GIB_MIB, 4),
                    "avail_gib": round_clean(_parse_size_to_mib(parts[3]) / GIB_MIB, 4),
                }
        elif section == "ps":
            m = _PS_RE.match(raw_line)
            if m:
                rss_kib, cmd = safe_int(m.group(2), 0), m.group(5).strip()
                role = _classify_ps_role(cmd)
                ps_rss.append({"pid": safe_int(m.group(1), 0), "rss_kib": rss_kib, "rss_mib": round_clean(rss_kib / 1024.0, 4),
                               "vsz_kib": safe_int(m.group(3), 0), "etime_secs": _parse_etime_secs(m.group(4)),
                               "role": role, "in_168h_cgroup": role in CGROUP_168H_ROLES, "cmd": cmd})
        elif section == "vault":
            parts = line.split(None, 1)
            if parts:
                vault_du_raw, vault_du_mib = parts[0], _parse_size_to_mib(parts[0])
                vault_du_path = parts[1].strip() if len(parts) > 1 else ""

    mem_cur, mem_high, mem_max, mem_swap = hdr["memory.current"], hdr["memory.high"], hdr["memory.max"], hdr["memory.swap.current"]
    unaccounted = max(0, mem_cur - sum(stat_bytes.get(k, 0) for k in ACCOUNTED_TOP_KEYS))
    stat_bytes["other_kernel_unaccounted_bytes"] = unaccounted
    stat_mib = {k: round_clean(stat_bytes.get(k, 0) / MIB_BYTES, 4) for k in CGROUP_STAT_KEYS}
    stat_mib["other_kernel_unaccounted"] = round_clean(unaccounted / MIB_BYTES, 4)
    den = float(mem_cur) if mem_cur > 0 else 0.0
    share_pct = {f"{k}_pct": (round_clean(100.0 * stat_bytes.get(k, 0) / den, 4) if den > 0.0 else 0.0) for k in CGROUP_STAT_KEYS}
    share_pct["other_kernel_unaccounted_pct"] = round_clean(100.0 * unaccounted / den, 4) if den > 0.0 else 0.0
    return {
        "utc_str": utc_str, "cgroup_path": cgroup_path, "pids_before": pids_before,
        "memory_current_bytes": mem_cur, "memory_high_bytes": mem_high, "memory_max_bytes": mem_max, "memory_swap_current_bytes": mem_swap,
        "memory_current_mib": round_clean(mem_cur / MIB_BYTES, 4), "memory_high_mib": round_clean(mem_high / MIB_BYTES, 4),
        "memory_max_mib": round_clean(mem_max / MIB_BYTES, 4), "memory_swap_current_mib": round_clean(mem_swap / MIB_BYTES, 4),
        "memory_stat_bytes": stat_bytes, "memory_stat_mib": stat_mib, "share_of_current_pct": share_pct,
        "free_m": free_m, "df_root": df_root, "ps_rss": ps_rss,
        "ps_total_rss_mib": round_clean(sum(p["rss_kib"] for p in ps_rss) / 1024.0, 4),
        "ps_eng_feed_rss_mib": round_clean(sum(p["rss_kib"] for p in ps_rss if p["role"] in {"engine", "feeder"}) / 1024.0, 4),
        "ps_cgroup_168h_rss_mib": round_clean(sum(p["rss_kib"] for p in ps_rss if p["in_168h_cgroup"]) / 1024.0, 4),
        "vault_du_mib": vault_du_mib, "vault_du_raw": vault_du_raw, "vault_du_path": vault_du_path,
        "reclaimable_file_matches_vault_ratio": round_clean(stat_mib["inactive_file"] / vault_du_mib, 4) if vault_du_mib > 0.0 else None,
    }


def _extract_mib(obj: dict[str, Any], b_key: str, m_key: str, default: float = 0.0) -> float:
    """Read MiB from exact byte field when present, else precomputed MiB field."""
    if b_key in obj and obj[b_key] is not None:
        return safe_float(obj[b_key], 0.0) / MIB_BYTES
    return safe_float(obj.get(m_key), default) if m_key in obj and obj[m_key] is not None else default


def assess_memory_high_risk(parsed: dict[str, Any], rss_ols: dict[str, Any] | None = None) -> dict[str, Any]:
    """Classify cgroup v2 MemoryHigh=832 MiB crossing risk deterministically."""
    cur_mib = _extract_mib(parsed, "memory_current_bytes", "memory_current_mib", 0.0)
    high_mib = _extract_mib(parsed, "memory_high_bytes", "memory_high_mib", MEMORY_HIGH_MIB) or MEMORY_HIGH_MIB
    swap_b = safe_int(parsed.get("memory_swap_current_bytes"), 0)
    sb = parsed.get("memory_stat_bytes") if isinstance(parsed.get("memory_stat_bytes"), dict) else {}
    sm = parsed.get("memory_stat_mib") if isinstance(parsed.get("memory_stat_mib"), dict) else {}
    anon_mib = (safe_float(sb["anon"], 0.0) / MIB_BYTES) if "anon" in sb else safe_float(sm.get("anon"), 0.0)
    inact_mib = (safe_float(sb["inactive_file"], 0.0) / MIB_BYTES) if "inactive_file" in sb else safe_float(sm.get("inactive_file"), 0.0)
    headroom = high_mib - cur_mib
    anon_cur_pct = (100.0 * anon_mib / cur_mib) if cur_mib > 0.0 else 0.0
    anon_high_pct = (100.0 * anon_mib / high_mib) if high_mib > 0.0 else 0.0
    recl_cur_pct = (100.0 * inact_mib / cur_mib) if cur_mib > 0.0 else 0.0

    disk_rate: float | None = None
    for src in (rss_ols or {}, parsed):
        if isinstance(src, dict):
            for key in ("vault_growth_mib_per_h", "disk_rate_mib_per_h", "rate_base_to_cur_mib_per_h", "rate_cumulative_mib_per_h"):
                val = safe_float(src.get(key), -1.0)
                if val > 0.0 and math.isfinite(val): disk_rate = val; break
        if disk_rate is not None: break
    hrs_to_high = round_clean(max(0.0, headroom) / disk_rate, 2) if (disk_rate is not None and disk_rate > 0.0) else None

    if swap_b > 0 or anon_mib >= 0.75 * high_mib: tier, action = "CRITICAL_SWAP_OR_ANON_PRESSURE", "SWAP_OUT_AND_CGROUP_V2_THROTTLE_OOM_RISK"
    elif anon_mib >= 0.40 * high_mib or recl_cur_pct < 30.0: tier, action = "ELEVATED_ANON_USAGE", "MIXED_RECLAIM_MONITOR_THROTTLE_AND_SWAP_RISK"
    elif swap_b == 0 and anon_mib < 0.40 * high_mib and recl_cur_pct >= 50.0: tier, action = "LOW_RISK_CLEAN_PAGE_CACHE_DOMINATED", "CLEAN_INACTIVE_FILE_RECLAIM_ZERO_SWAP_ZERO_THROTTLE"
    else: tier, action = "MODERATE_NON_RECLAIMABLE_SHARE_MONITOR", "PARTIAL_FILE_RECLAIM_MONITOR_KERNEL_OVERHEAD"

    proven = bool(cur_mib >= high_mib and swap_b == 0 and safe_int(parsed.get("memory_events_high_count"), 0) > 0)
    return {
        "risk_tier": tier, "memory_current_mib": round_clean(cur_mib, 4), "memory_high_mib": round_clean(high_mib, 4),
        "headroom_to_memory_high_mib": round_clean(headroom, 4), "anon_mib": round_clean(anon_mib, 4),
        "anon_share_of_current_pct": round_clean(anon_cur_pct, 4), "anon_pct_of_memory_high": round_clean(anon_high_pct, 4),
        "reclaimable_file_mib": round_clean(inact_mib, 4), "reclaimable_share_of_current_pct": round_clean(recl_cur_pct, 4),
        "swap_current_bytes": swap_b, "disk_growth_rate_used_mib_per_h": round_clean(disk_rate, 4) if disk_rate is not None else None,
        "hours_until_page_cache_touches_high": hrs_to_high, "expected_kernel_action_at_832mib": action,
        "reclaim_without_throttling_proven": proven, "epistemic_label": "[EMPIRICAL_REAL_88H]" if proven else "[MODEL_PROXY]",
        "snapshot_epistemic_label": "[EMPIRICAL_REAL_88H]",
        "rationale": ("MemoryHigh not yet crossed empirically (current < high); clean inactive_file reclaim without "
                      "swap/throttle is a cgroup v2 projection [MODEL_PROXY] grounded in [EMPIRICAL_REAL_88H] memory.stat."
                      if not proven else "Empirical MemoryHigh reclaim observed with zero swap."),
    }


def _check_regime_coverage(ds: dict[str, Any]) -> dict[str, Any]:
    """Verify regime_1m.jsonl pulse continuity (1..pulse_seq) across all 64 portfolios."""
    reg, expected = ds.get("regime_series") or {}, safe_int((ds.get("meta") or {}).get("pulse_seq"), 0)
    pmins, pmaxs, missing_tot, bad_ports = [], [], 0, 0
    for ser in reg.values():
        if not ser: bad_ports += 1; continue
        pseqs = [safe_int(r[0], 0) for r in ser]
        pmins.append(pseqs[0]); pmaxs.append(pseqs[-1])
        gaps = max(0, pseqs[-1] - pseqs[0] + 1 - len(set(pseqs))) + max(0, expected - pseqs[-1])
        missing_tot += gaps; bad_ports += int(gaps > 0 or pseqs[0] != 1)
    return {
        "portfolios_checked": len(reg), "expected_pulse_seq": expected,
        "min_pulse_seq": min(pmins) if pmins else 0, "max_pulse_seq": max(pmaxs) if pmaxs else 0,
        "missing_pulses_total": missing_tot, "portfolios_with_gaps": bad_ports,
        "complete_0_to_max_pass": len(reg) == 64 and bad_ports == 0 and (max(pmaxs) if pmaxs else 0) == expected,
    }


def run_mod_sre_memstat(ds: dict[str, Any], memstat_path: Path, p88: dict[str, Any]) -> dict[str, Any]:
    """Run full 88.79h SRE memory.stat, RSS OLS, and 168h/432h RAM & disk audit."""
    parsed = parse_memory_stat_txt(memstat_path.read_text(encoding="utf-8"))
    meta = ds.get("meta") or {}
    uptime_h = safe_float(meta.get("uptime_h"), 0.0) or (safe_int(meta.get("uptime_secs"), 0) / 3600.0)
    p3_delta = (p88.get("mod_p3_freeze_dirdrift_delta") or {}).get("longitudinal_delta_base_to_cur") or {}
    bnd = p3_delta.get("bounds") or {}
    base_h, base_ts_ns = safe_float(bnd.get("base_uptime_h"), 63.1844), safe_int(bnd.get("base_last_ts_ns"), 0)
    series = ds.get("feeder_rss_series") or []
    t0_run = safe_int(series[0][0], 0) if series else safe_int(meta.get("first_ts_ns"), 0)
    eng_all, feed_all, eng_d, feed_d = [], [], [], []
    for ts_ns, _, er, fr in series:
        ts_i = safe_int(ts_ns, 0)
        el_h = max(0.0, (ts_i - t0_run) / 3_600_000_000_000.0)
        in_d = (ts_i >= base_ts_ns) if base_ts_ns > 0 else (el_h >= base_h)
        if er > 0:
            eng_all.append((el_h, float(er)))
            if in_d: eng_d.append((el_h, float(er)))
        if fr > 0:
            feed_all.append((el_h, float(fr)))
            if in_d: feed_d.append((el_h, float(fr)))

    mid_h = uptime_h / 2.0
    _chan = lambda a, d: {"full_0_to_88h": _ols_kib(a), "h1": _ols_kib([p for p in a if p[0] <= mid_h]),
                          "h2": _ols_kib([p for p in a if p[0] > mid_h]), "delta_63h_to_88h": _ols_kib(d)}
    eng_ols, feed_ols = _chan(eng_all, eng_d), _chan(feed_all, feed_d)
    ps_by_role = {p["role"]: p for p in parsed["ps_rss"]}
    ps_eng, ps_feed = safe_int((ps_by_role.get("engine") or {}).get("rss_kib"), 0), safe_int((ps_by_role.get("feeder") or {}).get("rss_kib"), 0)
    last_eng, last_feed = int(eng_ols["full_0_to_88h"]["end_kib"]), int(feed_ols["full_0_to_88h"]["end_kib"])

    disk_a, disk_p88 = ds.get("disk_audit") or {}, p3_delta.get("disk_and_reconnect_delta") or {}
    vault_mib = safe_float(disk_a.get("total_mib"), parsed["vault_du_mib"])
    rate_cum = safe_float(disk_a.get("mib_per_h"), safe_float(disk_p88.get("rate_cumulative_mib_per_h"), 0.0))
    rate_inc = safe_float(disk_p88.get("rate_base_to_cur_mib_per_h"), rate_cum)
    parsed_out = {
        **parsed, "vault_exact_bytes": safe_int(disk_a.get("total_bytes"), 0), "vault_exact_mib": round_clean(vault_mib, 3),
        "inactive_file_to_vault_exact_ratio": round_clean(parsed["memory_stat_mib"]["inactive_file"] / vault_mib, 4) if vault_mib > 0.0 else None,
        "epistemic_label": "[EMPIRICAL_REAL_88H]",
    }
    risk = assess_memory_high_risk(parsed_out, {"rate_base_to_cur_mib_per_h": rate_inc, "rate_cumulative_mib_per_h": rate_cum})
    if rate_cum > 0.0:
        risk["hours_until_page_cache_touches_high_cum_rate"] = round_clean(max(0.0, risk["headroom_to_memory_high_mib"]) / rate_cum, 2)

    rem_168, rem_432 = max(0.0, 168.0 - uptime_h), max(0.0, OFFICIAL_CUT_HOURS - uptime_h)
    cur_ef = parsed["ps_eng_feed_rss_mib"] or round_clean((last_eng + last_feed) / 1024.0, 4)
    cur_anon, cur_5p, cg_rss = parsed["memory_stat_mib"]["anon"], parsed["ps_total_rss_mib"], parsed["ps_cgroup_168h_rss_mib"]
    slopes = {k: max(0.0, eng_ols[src]["slope_kib_per_h"]) + max(0.0, feed_ols[src]["slope_kib_per_h"])
              for k, src in (("full", "full_0_to_88h"), ("h2", "h2"), ("delta_63h_to_88h", "delta_63h_to_88h"))}
    def _proj(base: float, sl: float) -> dict[str, Any]:
        p168, p432 = base + sl * rem_168 / 1024.0, base + sl * rem_432 / 1024.0
        return {"current_mib": round_clean(base, 2), "slope_kib_per_h": round_clean(sl, 3),
                "proj_168h_mib": round_clean(p168, 2), "proj_432h_mib": round_clean(p432, 2),
                "pct_of_memory_high_432h": round_clean(100.0 * p432 / MEMORY_HIGH_MIB, 2),
                "headroom_to_high_432h_mib": round_clean(MEMORY_HIGH_MIB - p432, 2),
                "safe_under_memory_high_432h": p432 < MEMORY_HIGH_MIB, "safe_under_memory_max_432h": p432 < MEMORY_MAX_MIB}

    p168_c, p168_i = vault_mib + max(0.0, rate_cum) * rem_168, vault_mib + max(0.0, rate_inc) * rem_168
    p432_c, p432_i = vault_mib + max(0.0, rate_cum) * rem_432, vault_mib + max(0.0, rate_inc) * rem_432
    avail_gib = safe_float(parsed["df_root"].get("avail_gib"), 0.0)
    add_c_gib, add_i_gib = max(0.0, rate_cum) * rem_432 / GIB_MIB, max(0.0, rate_inc) * rem_432 / GIB_MIB
    rem_c_gib, rem_i_gib = avail_gib - add_c_gib, avail_gib - add_i_gib
    shared_mib = round_clean(max(0.0, cg_rss - cur_anon), 4)
    cg_pids = "+".join(f"{p['role']}({p['pid']})" for p in parsed["ps_rss"] if p["in_168h_cgroup"])
    web_mib = round_clean(safe_float((ps_by_role.get("web") or {}).get("rss_mib"), 0.0), 2)
    tg_mib = round_clean(safe_float((ps_by_role.get("telegram") or {}).get("rss_mib"), 0.0), 2)
    return {
        "cgroup_memory_stat_parsed": parsed_out, "memory_high_832_risk_assessment": risk,
        "rss_series_ols_0_to_88h": {
            "uptime_h": round_clean(uptime_h, 4), "delta_window_h": [round_clean(base_h, 4), round_clean(uptime_h, 4)],
            "canonical_rows": len(series), "engine_rss": eng_ols, "feeder_rss": feed_ols,
            "regime_1m_pulse_coverage": _check_regime_coverage(ds),
            "ps_vs_series_crosscheck": {
                "series_last_ts_iso": ns_to_iso(safe_int(series[-1][0], 0)) if series else "",
                "engine_series_last_kib": last_eng, "engine_ps_kib": ps_eng, "engine_diff_kib": last_eng - ps_eng,
                "feeder_series_last_kib": last_feed, "feeder_ps_kib": ps_feed, "feeder_diff_kib": last_feed - ps_feed,
                "exact_match": (last_eng == ps_eng) and (last_feed == ps_feed),
            },
            "reconnect_count_total": safe_int((ds.get("feeder_stats") or {}).get("reconnect_count"), 0),
            "epistemic_label": "[EMPIRICAL_REAL_88H]",
        },
        "disk_and_ram_projections_168h_432h": {
            "official_cut_hours": OFFICIAL_CUT_HOURS, "official_cut_clt": OFFICIAL_CUT_CLT,
            "memory_high_mib": MEMORY_HIGH_MIB, "memory_max_mib": MEMORY_MAX_MIB,
            "ram_anon_cgroup": {k: _proj(cur_anon, s) for k, s in slopes.items()},
            "ram_eng_plus_feed_rss": {k: _proj(cur_ef, s) for k, s in slopes.items()},
            "ram_host_5proc_total_rss": {k: _proj(cur_5p, s) for k, s in slopes.items()},
            "disk_vault_and_root": {
                "vault_current_mib": round_clean(vault_mib, 3), "vault_du_mib": parsed["vault_du_mib"],
                "rate_cumulative_mib_per_h": round_clean(rate_cum, 4), "rate_incremental_63_88_mib_per_h": round_clean(rate_inc, 4),
                "proj_168h_cum_mib": round_clean(p168_c, 2), "proj_168h_cum_gib": round_clean(p168_c / GIB_MIB, 4),
                "proj_168h_inc_mib": round_clean(p168_i, 2), "proj_168h_inc_gib": round_clean(p168_i / GIB_MIB, 4),
                "proj_432h_cum_mib": round_clean(p432_c, 2), "proj_432h_cum_gib": round_clean(p432_c / GIB_MIB, 4),
                "proj_432h_inc_mib": round_clean(p432_i, 2), "proj_432h_inc_gib": round_clean(p432_i / GIB_MIB, 4),
                "root_avail_current_gib": avail_gib, "future_writes_88h_to_432h_cum_gib": round_clean(add_c_gib, 4),
                "future_writes_88h_to_432h_inc_gib": round_clean(add_i_gib, 4),
                "root_avail_remaining_432h_cum_gib": round_clean(rem_c_gib, 4), "root_avail_remaining_432h_inc_gib": round_clean(rem_i_gib, 4),
                "safe_disk_margin_gt_10gib_at_432h": rem_c_gib > 10.0 and rem_i_gib > 10.0,
            },
            "epistemic_label": "[MODEL_PROXY]",
        },
        "ps_rss_breakdown": {
            "processes": parsed["ps_rss"], "total_5proc_rss_mib": cur_5p, "eng_plus_feed_rss_mib": cur_ef,
            "cgroup_168h_3proc_rss_mib": cg_rss, "cgroup_168h_anon_mib": cur_anon,
            "cgroup_rss_minus_anon_shared_file_mib": shared_mib, "outside_168h_cgroup_rss_mib": round_clean(max(0.0, cur_5p - cg_rss), 4),
            "cgroup_isolation_note": (
                f"vortex-alfa4-168h.service cgroup (MemoryHigh={MEMORY_HIGH_MIB:.0f}M, MemoryMax={MEMORY_MAX_MIB:.0f}M) "
                f"contains ONLY {cg_pids} = {cg_rss:.2f} MiB ps RSS, matching cgroup anon={cur_anon:.2f} MiB plus {shared_mib:.2f} MiB "
                f"shared/file-backed .so & binary pages. web ({web_mib:.2f} MiB, vortex-alfa4-web.service High=160M/Max=256M) "
                f"and telegram ({tg_mib:.2f} MiB, vortex-alfa4-tg.service High=96M/Max=128M) run in separate cgroups."
            ),
            "host_ram_total_mib": parsed["free_m"]["mem_total_mib"], "host_ram_available_mib": parsed["free_m"]["mem_available_mib"],
            "host_swap_used_mib": parsed["free_m"]["swap_used_mib"], "epistemic_label": "[EMPIRICAL_REAL_88H]",
        },
    }


__all__ = ["assess_memory_high_risk", "parse_memory_stat_txt", "run_mod_sre_memstat"]
