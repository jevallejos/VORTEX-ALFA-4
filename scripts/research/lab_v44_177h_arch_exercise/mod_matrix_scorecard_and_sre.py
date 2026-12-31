"""VORTEX-ALFA-4.4 — Mod 3: Dual-Cgroup SRE 177h Verification & V4.4 Architecture Matrix Scorecard (K = 0)."""
from __future__ import annotations

from datetime import datetime, timezone
import json, math, re
from pathlib import Path
from typing import Any

from . import (
    EPISTEMIC_TAGS, K_BUDGET_SPENT, M3_11_SYMS, M3_OPT_11_SYMS, M5_17_SYMS, M5_L5CLEAN_15_SYMS,
    M_CUM_LIVE, MAX_WS_STREAMS, MEMORY_HIGH_MIB, MEMORY_MAX_MIB, NO_TOUCH_PROD_HOST,
    OFFICIAL_CUT_CLT, OFFICIAL_CUT_HOURS, PROMOTION_FORBIDDEN_LT_432H, REAL_TIERS,
    T_CRIT_V4, THIN_5_PLUS_PEPE, WEB_MEMORY_HIGH_MIB, WEB_MEMORY_MAX_MIB, sanitize_json,
)

MIB_B, GIB_MIB = 1_048_576.0, 1024.0
STAT_KEYS, EVENT_KEYS = ("anon", "file", "inactive_file", "active_file", "slab"), ("low", "high", "max", "oom", "oom_kill", "oom_group_kill", "sock_throttled")
_FREE_MEM = ("mem_total_mib", "mem_used_mib", "mem_free_mib", "mem_shared_mib", "mem_buff_cache_mib", "mem_available_mib")
_FREE_SW = ("swap_total_mib", "swap_used_mib", "swap_free_mib")
_UNIT_MIB = {"": 1.0 / MIB_B, "K": 1.0 / 1024.0, "M": 1.0, "G": 1024.0, "T": 1_048_576.0}
_PROC_MAP = {"VmPeak": "vm_peak_kib", "VmSize": "vm_size_kib", "VmRSS": "vm_rss_kib", "RssAnon": "rss_anon_kib", "RssFile": "rss_file_kib", "RssShmem": "rss_shmem_kib", "Threads": "threads"}
_SIZE_RE = re.compile(r"^\s*([0-9]+(?:\.[0-9]+)?)\s*([KMGT]?)(?:i?B)?\s*$", re.I)
_PROC_KV_RE = re.compile(r"^(VmPeak|VmSize|VmRSS|RssAnon|RssFile|RssShmem|Threads):\s+(\d+)")
_WEB_PS_RE = re.compile(r"^\s*(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+([0-9.]+)\s+(\S+)\s+(.+?)\s*$")
_PS112_RE = re.compile(r"^\s*(\d+)\s+(\d+)\s+(\d+)\s+(\S+)\s+(.+?)\s*$")
_ANTI_CLONE_FLAG, _REDUNDANCY_PENALTY = "CLONE_REF_PURE_VS_V2_NOCYCLE", -15.0
_CAUSAL_WEIGHTS = {"answers_pruning_l2a_l2b": 15.0, "answers_cap4_4l4s": 12.0, "answers_v44_entry_or_l2_intermediate": 10.0, "answers_coin_swap_m3_opt11": 8.0}


def _si(v: Any, d: int = 0) -> int:
    try: return int(str(v).strip()) if (v is not None and not isinstance(v, bool)) else d
    except (TypeError, ValueError): return d

def _sf(v: Any, d: float = 0.0) -> float:
    try: return x if (v is not None and not isinstance(v, bool) and math.isfinite(x := float(str(v).strip()))) else d
    except (TypeError, ValueError): return d

def _r(v: float, nd: int = 4) -> float:
    return round(float(v), nd) if math.isfinite(float(v)) else 0.0

def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(v)))

def _size_mib(tok: str) -> float:
    return _r(_sf(m.group(1)) * _UNIT_MIB.get(m.group(2).upper(), 0.0), 4) if (m := _SIZE_RE.match(tok or "")) else 0.0

def _etime_s(tok: str) -> int:
    if (s := (tok or "").strip()).isdigit(): return int(s)
    d, rest = (_si(s.split("-", 1)[0]), s.split("-", 1)[1]) if "-" in s else (0, s)
    p = [_si(x) for x in rest.split(":")]
    return (d * 86400 + p[0] * 3600 + p[1] * 60 + p[2]) if len(p) == 3 else ((d * 86400 + p[0] * 60 + p[1]) if len(p) == 2 else _si(s))

def _utc_s(utc_str: str) -> float | None:
    if not (s := (utc_str or "").strip().removesuffix("UTC").strip()): return None
    try: return datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()
    except ValueError: return None


def _finalize_cg(raw: dict[str, Any], def_hi: float, def_mx: float) -> dict[str, Any]:
    h, st, pgsc, pgst = raw["hdr"], raw["stat"], raw["pgscan"], raw["pgsteal"]
    cur, hi, mx, sw = h["memory.current"], h["memory.high"], h["memory.max"], h["memory.swap.current"]
    cm, hm, mm = _r(cur / MIB_B, 4), (_r(hi / MIB_B, 4) if hi > 0 else def_hi), (_r(mx / MIB_B, 4) if mx > 0 else def_mx)
    den = float(cur) if cur > 0 else 0.0
    return {
        "present": bool(raw["present"]), "cgroup_path": raw["path"],
        "memory_current_bytes": cur, "memory_high_bytes": hi, "memory_max_bytes": mx, "memory_swap_current_bytes": sw,
        "memory_current_mib": cm, "memory_high_mib": hm, "memory_max_mib": mm, "memory_swap_current_mib": _r(sw / MIB_B, 4),
        "headroom_to_high_mib": _r(hm - cm, 4), "headroom_to_max_mib": _r(mm - cm, 4),
        "pct_of_high": _r(100.0 * cm / hm, 2) if hm > 0 else 0.0, "pct_of_max": _r(100.0 * cm / mm, 2) if mm > 0 else 0.0,
        "memory_events_present": bool(raw["ev_on"]), "memory_events": dict(raw["ev"]),
        "memory_pressure_present": bool(raw["psi_on"]), "memory_pressure": raw["psi"],
        "memory_stat": {**st, "pgscan": pgsc, "pgsteal": pgst, "pg_stats_present": bool(raw["pg_on"]), "steal_to_scan_pct": _r(100.0 * pgst / pgsc, 4) if pgsc > 0 else None},
        "memory_stat_mib": {**{k: _r(st[k] / MIB_B, 4) for k in STAT_KEYS}, "other_unaccounted": _r(max(0, cur - (st["anon"] + st["file"] + st["slab"])) / MIB_B, 4)},
        "shares_of_current_pct": {f"{k}_pct": (_r(100.0 * st[k] / den, 4) if den > 0 else 0.0) for k in ("anon", "file", "inactive_file", "slab")},
    }


def parse_sre_memstat(text: str) -> dict[str, Any]:
    """Parse 177h/165h/137h/115h/112h SRE cgroup v2 capture isolating cgroup_168h, cgroup_web, and web_proc."""
    utc_s, vdu_raw, vdu_path, m1m_p, vdu_mib, sec, cur_cg, pids, ps_rows = "", "", "", 0, 0.0, "header", "168h", {}, []
    cgs = {k: {"present": False, "path": "", "ev_on": False, "psi_on": False, "pg_on": False, "pgscan": 0, "pgsteal": 0, "hdr": {"memory.current": 0, "memory.high": 0, "memory.max": 0, "memory.swap.current": 0}, "ev": {e: 0 for e in EVENT_KEYS}, "stat": {s: 0 for s in STAT_KEYS}, "psi": {p: {"avg10": 0.0, "avg60": 0.0, "avg300": 0.0, "total_us": 0, "total_ms": 0.0} for p in ("some", "full")}} for k in ("168h", "web")}
    wproc: dict[str, Any] = {"present": False, "pid": 0, "ppid": 0, "rss_kib": 0, "rss_mib": 0.0, "vsz_kib": 0, "mem_pct": 0.0, "elapsed_str": "", "elapsed_secs": 0, "elapsed_h": 0.0, "command": "", "vm_peak_kib": 0, "vm_size_kib": 0, "vm_rss_kib": 0, "rss_anon_kib": 0, "rss_file_kib": 0, "rss_shmem_kib": 0, "threads": 0}
    free_m = {k: 0 for k in (*_FREE_MEM, *_FREE_SW)}
    df_r = {"filesystem": "", "size": "", "used": "", "avail": "", "mounted_on": "", "use_pct": 0.0, "size_gib": 0.0, "used_gib": 0.0, "avail_gib": 0.0}
    for raw in text.replace("\r\n", "\n").splitlines():
        if not (ln := raw.strip()) or ln.startswith("==="): continue
        if ln.startswith("---"):
            low = ln.lower()
            if "cgroup 168h" in low or "cgroup web" in low:
                cur_cg, sec = ("web" if "cgroup web" in low else "168h"), "cg"
                cgs[cur_cg]["present"], cgs[cur_cg]["path"] = True, (ln.split(":", 1)[1].rstrip("-").strip() if ":" in ln else "")
            elif any(k in low for k in ("memory.events", "memory.pressure", "memory.stat")):
                cur_cg = "web" if "web" in low else ("168h" if "168h" in low else cur_cg)
                sec = "events" if "memory.events" in low else ("pressure" if "memory.pressure" in low else "stat")
                if sec in ("events", "pressure"): cgs[cur_cg]["ev_on" if sec == "events" else "psi_on"] = True
            elif "web proc" in low: sec, wproc["present"] = "web_proc", True
            else: sec = next((s for h, s in (("free -m", "free"), ("df -h", "df"), ("ps rss", "ps"), ("vault", "vault")) if h in low), "other")
            continue
        pts = ln.split()
        if sec == "header":
            if ln.startswith("UTC:"): utc_s = ln.split(":", 1)[1].strip()
            elif ln.startswith("MARKET_1M_PULSES:"): m1m_p = _si(ln.split(":", 1)[1])
            elif ln.startswith("PIDS_BEFORE:"): pids.update({t.split("=", 1)[0].strip(): _si(t.split("=", 1)[1]) for t in ln.split(":", 1)[1].split() if "=" in t})
        elif sec in ("cg", "stat"):
            cg = cgs[cur_cg]
            if sec == "cg" and "=" in ln and (k := ln.split("=", 1)[0].strip()) in cg["hdr"]: cg["hdr"][k] = _si(ln.split("=", 1)[1])
            elif len(pts) >= 2 and pts[0] in ("pgscan", "pgsteal"): cg[pts[0]], cg["pg_on"] = _si(pts[1]), True
            elif len(pts) >= 2 and pts[0] in cg["stat"]: cg["stat"][pts[0]] = _si(pts[1])
        elif sec == "events" and len(pts) >= 2 and pts[0] in cgs[cur_cg]["ev"]: cgs[cur_cg]["ev"][pts[0]] = _si(pts[1])
        elif sec == "pressure" and pts and pts[0] in cgs[cur_cg]["psi"]:
            row = cgs[cur_cg]["psi"][pts[0]]
            for k, v in (tok.split("=", 1) for tok in pts[1:] if "=" in tok):
                if k in ("avg10", "avg60", "avg300"): row[k] = _r(_sf(v), 4)
                elif k == "total": tus = _si(v); row["total_us"], row["total_ms"] = tus, _r(tus / 1000.0, 4)
        elif sec == "web_proc":
            if (mk := _PROC_KV_RE.match(ln)) is not None: wproc[_PROC_MAP[mk.group(1)]] = _si(mk.group(2))
            elif (mp := _WEB_PS_RE.match(raw)) is not None:
                rk, es = _si(mp.group(3)), _etime_s(mp.group(6))
                wproc.update(pid=_si(mp.group(1)), ppid=_si(mp.group(2)), rss_kib=rk, rss_mib=_r(rk / 1024.0, 4), vsz_kib=_si(mp.group(4)), mem_pct=_r(_sf(mp.group(5)), 2), elapsed_str=mp.group(6), elapsed_secs=es, elapsed_h=_r(es / 3600.0, 4), command=mp.group(7).strip())
        elif sec == "free" and ((pts[0] == "Mem:" and len(pts) >= 7) or (pts[0] == "Swap:" and len(pts) >= 4)):
            free_m.update({k: _si(pts[i]) for i, k in enumerate(_FREE_MEM if pts[0] == "Mem:" else _FREE_SW, 1)})
        elif sec == "df" and len(pts) >= 6 and pts[0].lower() != "filesystem":
            df_r = {"filesystem": pts[0], "size": pts[1], "used": pts[2], "avail": pts[3], "mounted_on": pts[5], "use_pct": _r(_sf(pts[4].rstrip("%")), 2), "size_gib": _r(_size_mib(pts[1]) / GIB_MIB, 4), "used_gib": _r(_size_mib(pts[2]) / GIB_MIB, 4), "avail_gib": _r(_size_mib(pts[3]) / GIB_MIB, 4)}
        elif sec == "ps" and (m1 := _PS112_RE.match(raw)) is not None:
            rk, es = _si(m1.group(2)), _etime_s(m1.group(4))
            ps_rows.append({"pid": _si(m1.group(1)), "rss_kib": rk, "rss_mib": _r(rk / 1024.0, 4), "vsz_kib": _si(m1.group(3)), "elapsed_secs": es, "command": m1.group(5).strip()})
        elif sec == "vault" and pts:
            vdu_raw, vdu_mib, vdu_path = pts[0], _size_mib(pts[0]), (ln.split(None, 1)[1].strip() if len(ln.split(None, 1)) > 1 else "")
    cg168, cgweb = _finalize_cg(cgs["168h"], MEMORY_HIGH_MIB, MEMORY_MAX_MIB), _finalize_cg(cgs["web"], WEB_MEMORY_HIGH_MIB, WEB_MEMORY_MAX_MIB)
    ra_b, cg_anon_b = wproc["rss_anon_kib"] * 1024, cgweb["memory_stat"]["anon"]
    wproc.update(vm_rss_mib=_r(wproc["vm_rss_kib"] / 1024.0, 4), vm_rss_mb_si=_r(wproc["vm_rss_kib"] / 1000.0, 4), rss_anon_bytes=ra_b, rss_anon_mib=_r(wproc["rss_anon_kib"] / 1024.0, 4), rss_file_mib=_r(wproc["rss_file_kib"] / 1024.0, 4), rss_anon_matches_cgroup_anon=bool(wproc["present"] and ra_b > 0 and ra_b == cg_anon_b), rss_anon_minus_cgroup_anon_bytes=(ra_b - cg_anon_b) if wproc["present"] else None)
    return sanitize_json({"utc_str": utc_s, "utc_epoch_s": _utc_s(utc_s), "market_1m_pulses": m1m_p, "pids_before": pids, "cgroup_168h": cg168, "cgroup_web": cgweb, "web_proc": wproc, "free_m": free_m, "df_root": df_r, "ps_rss": ps_rows, "vault_du_mib": vdu_mib, "vault_du_raw": vdu_raw, "vault_du_path": vdu_path})


def classify_web_memory_state(
    web_cg: dict[str, Any], web_proc: dict[str, Any] | None = None, *,
    anon_slope_kib_per_h: float = 0.0, current_uptime_h: float = 177.8869,
) -> dict[str, Any]:
    """Classify web.service memory: PAGE_CACHE_RECLAIMABLE_SAFE | ANON_LEAK_WATCH_BELOW_MAX | ANON_OOM_RISK_BEFORE_432H."""
    st = web_cg.get("memory_stat") if isinstance(web_cg.get("memory_stat"), dict) else {}
    ev = web_cg.get("memory_events") if isinstance(web_cg.get("memory_events"), dict) else {}
    wp = web_proc if isinstance(web_proc, dict) else {}
    _cm = lambda k, fl: (_sf(st[k]) / MIB_B) if (k in st and st[k] is not None) else ((_sf(web_cg[f"{k}_bytes"]) / MIB_B) if (f"{k}_bytes" in web_cg and web_cg[f"{k}_bytes"] is not None) else _sf(web_cg.get(fl)))
    cur_m = (_sf(web_cg["memory_current_bytes"]) / MIB_B) if "memory_current_bytes" in web_cg else _sf(web_cg.get("memory_current_mib", web_cg.get("current_mib")))
    anon_m, file_m, inact_m = _cm("anon", "anon_mib"), _cm("file", "file_mib"), _cm("inactive_file", "inactive_file_mib")
    rss_anon_m = (_sf(wp["rss_anon_kib"]) / 1024.0) if wp.get("rss_anon_kib") else _sf(wp.get("rss_anon_mib"), anon_m)
    rss_file_m = (_sf(wp["rss_file_kib"]) / 1024.0) if wp.get("rss_file_kib") else _sf(wp.get("rss_file_mib"))
    swap_b = _si(web_cg.get("memory_swap_current_bytes", web_cg.get("swap_bytes", 0)))
    ev_h, ev_mx = _si(ev.get("high", web_cg.get("ev_high", 0))), _si(ev.get("max", web_cg.get("ev_max", 0)))
    ev_oom = _si(ev.get("oom", web_cg.get("ev_oom", 0))) + _si(ev.get("oom_kill", 0)) + _si(ev.get("oom_group_kill", 0))
    pgsc, pgst = _si(st.get("pgscan", web_cg.get("pgscan", 0))), _si(st.get("pgsteal", web_cg.get("pgsteal", 0)))
    steal_pct, sl, pos_sl = (_r(100.0 * pgst / pgsc, 4) if pgsc > 0 else None), _sf(anon_slope_kib_per_h), max(0.0, _sf(anon_slope_kib_per_h))
    r432 = max(0.0, OFFICIAL_CUT_HOURS - _sf(current_uptime_h))
    a432, c432 = anon_m + pos_sl * r432 / 1024.0, cur_m + pos_sl * r432 / 1024.0
    if ev_oom > 0 or ev_mx > 0 or swap_b > 0 or anon_m >= WEB_MEMORY_HIGH_MIB or a432 >= WEB_MEMORY_MAX_MIB:
        state, act, rat = "ANON_OOM_RISK_BEFORE_432H", True, f"OOM/high-anon risk: anon={anon_m:.2f} MiB, proj432={a432:.2f} MiB, swap={swap_b}, max={ev_mx}, oom={ev_oom}."
    elif a432 >= WEB_MEMORY_HIGH_MIB or sl >= 150.0:
        state, act, rat = "ANON_LEAK_WATCH_BELOW_MAX", False, f"Watch below MemoryMax={WEB_MEMORY_MAX_MIB:.0f} MiB: anon={anon_m:.2f} MiB, slope={sl:.2f} KiB/h, proj432={a432:.2f} MiB (<High={a432 < WEB_MEMORY_HIGH_MIB})."
    else:
        state, act, rat = "PAGE_CACHE_RECLAIMABLE_SAFE", False, f"Safe reclaim proven: cur={cur_m:.2f} MiB, anon={anon_m:.2f} MiB (proj432={a432:.2f} MiB << {WEB_MEMORY_HIGH_MIB:.0f} MiB), inactive_file={inact_m:.2f} MiB, pgsteal/pgscan={pgst}/{pgsc} ({steal_pct}%), swap=0, max=0, oom=0."
    return sanitize_json({
        "state": state, "action_required_before_432h": act, "epistemic_label": "[EMPIRICAL_REAL_177H]",
        "projection_epistemic_label": "[MODEL_PROXY]", "rationale": rat, "anon_mib": _r(anon_m, 4),
        "rss_anon_mib": _r(rss_anon_m, 4), "file_mib": _r(file_m, 4), "inactive_file_mib": _r(inact_m, 4),
        "rss_file_mib": _r(rss_file_m, 4), "current_mib": _r(cur_m, 4), "swap_bytes": swap_b,
        "ev_high": ev_h, "ev_max": ev_mx, "ev_oom": ev_oom, "pgscan": pgsc, "pgsteal": pgst,
        "steal_to_scan_pct": steal_pct, "anon_slope_kib_per_h": _r(sl, 3), "current_uptime_h": _r(_sf(current_uptime_h), 4),
        "anon_proj_432h_mib": _r(a432, 2), "current_proj_432h_mib": _r(c432, 2),
        "under_high_at_432h": a432 < WEB_MEMORY_HIGH_MIB, "under_max_at_432h": a432 < WEB_MEMORY_MAX_MIB,
        "rss_anon_matches_cgroup_anon": bool(wp.get("rss_anon_matches_cgroup_anon", False)),
    })


def _build_sre_177h_block(
    sre_177h_path: Path, sre_165h_path: Path | None, sre_137h_path: Path | None,
    sre_115h_path: Path | None, sre_112h_path: Path | None, uptime_h: float,
) -> dict[str, Any]:
    _ld = lambda p: parse_sre_memstat(Path(p).read_text(encoding="utf-8")) if (p and Path(p).is_file()) else None
    p177 = parse_sre_memstat(Path(sre_177h_path).read_text(encoding="utf-8"))
    p165, p137, p115, p112 = _ld(sre_165h_path), _ld(sre_137h_path), _ld(sre_115h_path), _ld(sre_112h_path)
    c168, cweb, wproc = p177["cgroup_168h"], p177["cgroup_web"], p177["web_proc"]
    def _dt(old: dict[str, Any] | None) -> float:
        if not old: return 0.0
        if old.get("utc_epoch_s") and p177.get("utc_epoch_s") and p177["utc_epoch_s"] > old["utc_epoch_s"]:
            return (p177["utc_epoch_s"] - old["utc_epoch_s"]) / 3600.0
        dp = _si(p177.get("market_1m_pulses")) - _si(old.get("market_1m_pulses"))
        return (dp / 60.0) if dp > 0 else 0.0
    def _pt(lbl: str, hr: float, p: dict[str, Any]) -> dict[str, Any]:
        g, w = p["cgroup_168h"], p["cgroup_web"]
        return {"label": lbl, "uptime_h": _r(hr, 4), "utc_str": p["utc_str"], "pulses": p["market_1m_pulses"], "pids": p["pids_before"], "vault_du_mib": p["vault_du_mib"], "epistemic_label": "[EMPIRICAL_REAL_177H]", "cg168_current_mib": g["memory_current_mib"], "cg168_anon_mib": g["memory_stat_mib"]["anon"], "cg168_inactive_file_mib": g["memory_stat_mib"]["inactive_file"], "cg168_events_high": g["memory_events"]["high"], "cg168_pgscan": g["memory_stat"]["pgscan"] if g["memory_stat"]["pg_stats_present"] else None, "cg168_pgsteal": g["memory_stat"]["pgsteal"] if g["memory_stat"]["pg_stats_present"] else None, "web_current_mib": w["memory_current_mib"], "web_anon_mib": w["memory_stat_mib"]["anon"], "web_inactive_file_mib": w["memory_stat_mib"]["inactive_file"], "web_events_high": w["memory_events"]["high"] if w["memory_events_present"] else None, "web_pgscan": w["memory_stat"]["pgscan"] if w["memory_stat"]["pg_stats_present"] else None, "web_pgsteal": w["memory_stat"]["pgsteal"] if w["memory_stat"]["pg_stats_present"] else None}
    traj = [_pt(lbl, hr, p) for lbl, hr, p in (("112.44h", 112.44, p112), ("115.25h", 115.25, p115), ("137.60h", 137.60, p137), ("166.04h", 166.04, p165), (f"{uptime_h:.2f}h", uptime_h, p177)) if p]
    dt165, dt137, dt115, dt112 = _dt(p165), _dt(p137), _dt(p115), _dt(p112)
    wa177, ga177, v177 = cweb["memory_stat_mib"]["anon"], c168["memory_stat_mib"]["anon"], p177["vault_du_mib"]
    _sl = lambda ref, dt: ((wa177 - ref["cgroup_web"]["memory_stat_mib"]["anon"]) * 1024.0 / dt) if (ref and dt > 1e-6) else 0.0
    sl165, sl137, sl115, sl112 = _sl(p165, dt165), _sl(p137, dt137), _sl(p115, dt115), _sl(p112, dt112)
    web_cls = classify_web_memory_state(cweb, wproc, anon_slope_kib_per_h=(sl165 if p165 else (sl137 if p137 else (sl115 if p115 else sl112))), current_uptime_h=uptime_h)
    if p137:
        fp_cls = classify_web_memory_state(cweb, wproc, anon_slope_kib_per_h=sl137, current_uptime_h=uptime_h)
        web_cls["full_pid_window_137_to_177"] = {"dt_h": _r(dt137, 4), "slope_kib_per_h": _r(sl137, 3), "anon_proj_432h_mib": fp_cls["anon_proj_432h_mib"], "state": fp_cls["state"]}
    r432, avail_gib, size_gib = max(0.0, OFFICIAL_CUT_HOURS - uptime_h), _sf(p177["df_root"].get("avail_gib")), _sf(p177["df_root"].get("size_gib"))
    def _prow(cur: float, rate_h: float, ch: float | None = None, cm: float | None = None) -> dict[str, Any]:
        p432 = cur + max(0.0, rate_h) * r432
        return {"current_mib": _r(cur, 4), "rate_mib_per_h": _r(rate_h, 4), "rate_kib_per_h": _r(rate_h * 1024.0, 3), "proj_432h_mib": _r(p432, 2), **({"under_high_at_432h": p432 < ch} if ch is not None else {}), **({"under_max_at_432h": p432 < cm} if cm is not None else {})}
    def _pb(cur: float, fn: Any, ch: float | None = None, cm: float | None = None) -> dict[str, Any]:
        wins = (("incremental_165_to_177h", p165, dt165), ("incremental_137_to_177h", p137, dt137), ("incremental_115_to_177h", p115, dt115), ("incremental_112_to_177h", p112, dt112))
        return {"global_0_to_177h": _prow(cur, (cur / uptime_h) if uptime_h > 0 else 0.0, ch, cm), **{lbl: _prow(cur, (cur - fn(ref)) / dt, ch, cm) for lbl, ref, dt in wins if ref and dt > 1e-6}}
    vdisk = _pb(v177, lambda p: p["vault_du_mib"])
    for row in vdisk.values():
        row["proj_432h_gib"], row["root_avail_remaining_432h_gib"] = _r(row["proj_432h_mib"] / GIB_MIB, 4), _r(avail_gib - max(0.0, row["proj_432h_mib"] - v177) / GIB_MIB, 4)
    ev168, psi168, st168 = c168["memory_events"], c168["memory_pressure"], c168["memory_stat"]
    psi168_z = all(psi168[s][k] == 0.0 for s in ("some", "full") for k in ("avg10", "avg60", "avg300"))
    psiw_z = all(cweb["memory_pressure"][s][k] == 0.0 for s in ("some", "full") for k in ("avg10", "avg60", "avg300"))
    s168_ok = (c168["memory_swap_current_bytes"] == 0 and ev168["oom"] == 0 and ev168["max"] == 0 and st168["pgscan"] > 0 and (st168["pgsteal"] >= st168["pgscan"] - 1 or (st168["steal_to_scan_pct"] or 0.0) >= 99.99) and psi168_z)
    p177_pids = p177["pids_before"]
    return {
        "epistemic_tags": ["[EMPIRICAL_REAL_177H]", "[MODEL_PROXY]"], "epistemic_label": "[EMPIRICAL_REAL_177H]",
        "uptime_h": _r(uptime_h, 4), "no_touch_prod_host": NO_TOUCH_PROD_HOST, "official_cut_hours": OFFICIAL_CUT_HOURS, "official_cut_clt": OFFICIAL_CUT_CLT,
        "parsed_177h": p177, "longitudinal_trajectory": traj,
        "pid_continuity": {"eng_pid": p177_pids.get("ENG", 0), "tg_pid": p177_pids.get("TG", 0), "web_pid_177h": p177_pids.get("WEB", wproc["pid"]), "eng_pid_unchanged": all(p["pids_before"].get("ENG") == p177_pids.get("ENG") for p in (p112, p115, p137, p165) if p), "tg_pid_unchanged": all(p["pids_before"].get("TG") == p177_pids.get("TG") for p in (p112, p115, p137, p165) if p), "web_pid_unchanged_137_to_177": all(p["pids_before"].get("WEB") == p177_pids.get("WEB") for p in (p137, p165) if p), "web_elapsed_str": wproc["elapsed_str"], "web_elapsed_secs": wproc["elapsed_secs"], "web_elapsed_h": wproc["elapsed_h"]},
        "byte_parity_and_reclaim_verification": {"rss_anon_kib": wproc["rss_anon_kib"], "rss_anon_bytes": wproc["rss_anon_bytes"], "cgroup_web_anon_bytes": cweb["memory_stat"]["anon"], "rss_anon_minus_cgroup_anon_bytes": wproc["rss_anon_minus_cgroup_anon_bytes"], "rss_anon_matches_cgroup_anon": wproc["rss_anon_matches_cgroup_anon"], "web_events_high_137h": p137["cgroup_web"]["memory_events"]["high"] if p137 else None, "web_events_high_165h": p165["cgroup_web"]["memory_events"]["high"] if p165 else None, "web_events_high_177h": cweb["memory_events"]["high"], "web_events_high_unchanged_137_to_177": all(p["cgroup_web"]["memory_events"]["high"] == cweb["memory_events"]["high"] for p in (p137, p165) if p), "web_pgscan": cweb["memory_stat"]["pgscan"], "web_pgsteal": cweb["memory_stat"]["pgsteal"], "web_steal_to_scan_pct": cweb["memory_stat"]["steal_to_scan_pct"], "web_swap_bytes": cweb["memory_swap_current_bytes"], "web_events_max": cweb["memory_events"]["max"], "web_events_oom": cweb["memory_events"]["oom"], "web_psi_avgs_exact_zero": psiw_z, "vault_du_raw": p177["vault_du_raw"], "vault_du_mib": v177, "df_root": p177["df_root"], "free_m": p177["free_m"]},
        "web_classification": web_cls,
        "service_168h_health": {"status": "HEALTHY_EMPIRICAL_RECLAIM_PROVEN" if s168_ok else "CHECK_168H_MEMORY_STATE", "action_required_before_432h": not s168_ok, "epistemic_label": "[EMPIRICAL_REAL_177H]", "memory_current_mib": c168["memory_current_mib"], "memory_high_mib": c168["memory_high_mib"], "memory_max_mib": c168["memory_max_mib"], "anon_mib": ga177, "inactive_file_mib": c168["memory_stat_mib"]["inactive_file"], "events_high": ev168["high"], "events_max": ev168["max"], "events_oom": ev168["oom"] + ev168["oom_kill"] + ev168["oom_group_kill"], "swap_bytes": c168["memory_swap_current_bytes"], "pgscan": st168["pgscan"], "pgsteal": st168["pgsteal"], "steal_to_scan_pct": st168["steal_to_scan_pct"], "psi_full_total_us": psi168["full"]["total_us"], "psi_full_total_ms": psi168["full"]["total_ms"], "psi_avgs_exact_zero": psi168_z},
        "projections_432h": {"epistemic_label": "[MODEL_PROXY]", "dt_165_to_177_h": _r(dt165, 4), "dt_137_to_177_h": _r(dt137, 4), "dt_115_to_177_h": _r(dt115, 4), "dt_112_to_177_h": _r(dt112, 4), "rem_to_432h": _r(r432, 4), "df_size_gib": size_gib, "df_avail_gib": avail_gib, "web_anon": _pb(wa177, lambda p: p["cgroup_web"]["memory_stat_mib"]["anon"], WEB_MEMORY_HIGH_MIB, WEB_MEMORY_MAX_MIB), "cg168h_anon": _pb(ga177, lambda p: p["cgroup_168h"]["memory_stat_mib"]["anon"], MEMORY_HIGH_MIB, MEMORY_MAX_MIB), "vault_disk": vdisk},
    }


def compute_t_crit(m_cum: int, alpha: float = 0.01) -> float:
    """Exact two-sided Bonferroni normal quantile z solving erfc(z / sqrt(2)) == alpha / m_cum."""
    target, lo, hi, s2 = max(1e-15, float(alpha) / max(int(m_cum), 1)), 0.0, 12.0, math.sqrt(2.0)
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if math.erfc(mid / s2) > target: lo = mid
        else: hi = mid
    return _r(0.5 * (lo + hi), 4)


def check_clone_redundancy(arm_names: list[str] | tuple[str, ...]) -> list[str]:
    """Flag Ref_Pure + V2_NoCycle co-located as arm IDs in the same M3/M5 universe."""
    ids = {str(a).split("(")[0].strip().lower() for a in arm_names}
    return [_ANTI_CLONE_FLAG] if (any("ref_pure" in a or "refpure" in a for a in ids) and any("v2_nocycle" in a or "v2nocycle" in a for a in ids)) else []


def build_matrix_scorecard(sre_177h_block: dict[str, Any], uptime_h: float) -> dict[str, Any]:
    """Build quantitative V4.4 architecture scorecard (2x4 vs 3x3 vs 2x3 vs V4.3.1 current) anchored to 177h SRE."""
    parsed = sre_177h_block.get("parsed_177h") if isinstance(sre_177h_block.get("parsed_177h"), dict) else sre_177h_block
    up_h = max(_sf(uptime_h, 177.8869), 1.0)
    cg168_anon = _sf(parsed.get("cgroup_168h", {}).get("memory_stat_mib", {}).get("anon"), 76.0938)
    web_anon = _sf(parsed.get("cgroup_web", {}).get("memory_stat_mib", {}).get("anon"), 101.1953)
    vault_mib = _sf(parsed.get("vault_du_mib"), 1331.2)
    df_root = parsed.get("df_root") if isinstance(parsed.get("df_root"), dict) else {}
    df_avail_gib, df_size_gib = _sf(df_root.get("avail_gib"), 12.0), _sf(df_root.get("size_gib"), 19.0)
    vault_432h_base_gib = (vault_mib / GIB_MIB) * (OFFICIAL_CUT_HOURS / up_h)
    ws_24 = len(set(M5_17_SYMS) | set(THIN_5_PLUS_PEPE) | {"BTCUSDT"})
    ws_m3opt_m5 = len(set(M3_OPT_11_SYMS) | set(M5_17_SYMS) | {"BTCUSDT"})
    ws_m3opt_clean = len(set(M3_OPT_11_SYMS) | set(M5_L5CLEAN_15_SYMS) | {"BTCUSDT"})
    ws_3x3 = len(set(M3_11_SYMS) | set(M3_OPT_11_SYMS) | set(M5_17_SYMS) | {"BTCUSDT"})
    ws_3x3_clean = len(set(M3_11_SYMS) | set(M3_OPT_11_SYMS) | set(M5_L5CLEAN_15_SYMS) | {"BTCUSDT"})
    overlap_cnt, t_crit_base, n_t4, n_t5 = len(set(M3_11_SYMS) & set(M3_OPT_11_SYMS)), compute_t_crit(M_CUM_LIVE), len(REAL_TIERS), len(REAL_TIERS) + 1
    specs = (
        {"id": "V431_CURRENT_16", "label": "V4.3.1 Current Frozen Matrix (16 arms)", "universes": ["M3_11", "M5_17", "M4_23"], "u": 3, "arms": 16, "apu": None, "spec": "M3[5] + M5[5] + M4[6]", "slots": ["M3[5]: Ref/CycleV2/TargetV3/Target01/Manual", "M5[5]: Ref/CycleV2/TargetV3/Target01/Manual", "M4[6]: Ref/FortressV3/TargetV3/TargetV4/Target01/Manual"], "ws": ws_24, "ws_clean": ws_24, "k_new": 0, "ctrl": 3, "dm_w": 0, "dm_x": 0, "flags": ["M4_TOXIC_THIN5_DRAG_6_ARMS", "MULTI_TARGET_AND_MANUAL_OVERHEAD"], "cov": {"answers_pruning_l2a_l2b": False, "answers_cap4_4l4s": False, "answers_coin_swap_m3_opt11": False, "answers_v44_entry_or_l2_intermediate": False}, "notes": "Frozen production baseline until 432h; carries 6 toxic M4 Thin-5 arms and answers none of the 4 V4.4 questions."},
        {"id": "MATRIX_2X4_8", "label": "V4.4 Matrix 2x4 (2 universes x 4 distinct arms = 8 arms)", "universes": ["M3_Opt11", "M5_17"], "u": 2, "arms": 8, "apu": 4, "spec": "M3_Opt11[4] + M5_17[4]", "slots": ["Ref_Control (L2A+L2B+OptA+)", "Core_Pure (L0/L1+OPT1+HWM_OpW+PostLiqCD+CB2)", "Core_Cap4 (Core_Pure + 4L/4S)", "Core_V44_Slot4 (L2B_CD24h or V4.4 Entry; distinct non-clone arm)"], "ws": ws_m3opt_m5, "ws_clean": ws_m3opt_clean, "k_new": 6, "ctrl": 2, "dm_w": 2 * math.comb(4, 2), "dm_x": math.comb(2, 2) * 4, "flags": [], "cov": {"answers_pruning_l2a_l2b": True, "answers_cap4_4l4s": True, "answers_coin_swap_m3_opt11": False, "answers_v44_entry_or_l2_intermediate": True}, "notes": "Zero redundancies; tests pruning, 4L/4S cap, and 4th distinct V4.4 slot live; selects M3_Opt11 vs M3_11 ex-ante via 432h + 4-8 ene tape replay (not simultaneous live A/B)."},
        {"id": "MATRIX_3X3_9", "label": "V4.4 Matrix 3x3 (3 universes x 3 arms = 9 arms)", "universes": ["M3_11", "M3_Opt11", "M5_17"], "u": 3, "arms": 9, "apu": 3, "spec": "M3_11[3] + M3_Opt11[3] + M5_17[3]", "slots": ["Ref_Control (L2A+L2B+OptA+)", "Core_Pure (L0/L1+OPT1+HWM_OpW+PostLiqCD+CB2)", "Core_Cap4 (Core_Pure + 4L/4S)"], "ws": ws_3x3, "ws_clean": ws_3x3_clean, "k_new": 6, "ctrl": 3, "dm_w": 3 * math.comb(3, 2), "dm_x": math.comb(3, 2) * 3, "flags": ["DUPLICATE_REF_CONTROL_ACROSS_M3_11_AND_M3_OPT11", "HIGH_UNIVERSE_OVERLAP_M3_11_VS_M3_OPT11_9_OF_11_COINS", "NO_4TH_SLOT_FOR_ENTRY_OR_L2_ABLATION"], "cov": {"answers_pruning_l2a_l2b": True, "answers_cap4_4l4s": True, "answers_coin_swap_m3_opt11": True, "answers_v44_entry_or_l2_intermediate": False}, "notes": "Sole matrix with direct simultaneous live A/B of M3_Opt11 vs M3_11, but heavily penalized for duplicating Ref_Control across 9/11 overlapping coins, highest delta_m_cum, and losing Slot 4."},
        {"id": "MATRIX_2X3_6", "label": "V4.4 Matrix 2x3 Lean (2 universes x 3 arms = 6 arms)", "universes": ["M3_Opt11", "M5_17"], "u": 2, "arms": 6, "apu": 3, "spec": "M3_Opt11[3] + M5_17[3] (or M5_L5Clean -> 16 WS)", "slots": ["Ref_Control (L2A+L2B+OptA+)", "Core_Pure (L0/L1+OPT1+HWM_OpW+PostLiqCD+CB2)", "Core_Cap4 (Core_Pure + 4L/4S)"], "ws": ws_m3opt_m5, "ws_clean": ws_m3opt_clean, "k_new": 4, "ctrl": 2, "dm_w": 2 * math.comb(3, 2), "dm_x": math.comb(2, 2) * 3, "flags": [], "cov": {"answers_pruning_l2a_l2b": True, "answers_cap4_4l4s": True, "answers_coin_swap_m3_opt11": False, "answers_v44_entry_or_l2_intermediate": False}, "notes": "Zero redundancies and lowest M_cum/RAM/disk footprint; ideal lean core ablation if no distinct Slot 4 candidate passes 432h gating; relies on ex-ante replay for M3_Opt11 vs M3_11."},
    )
    archs: dict[str, Any] = {}
    for sp in specs:
        p4, p5 = sp["arms"] * n_t4, sp["arms"] * n_t5
        r168_4, r168_5 = cg168_anon * (0.55 + 0.45 * p4 / 64.0), cg168_anon * (0.55 + 0.45 * p5 / 64.0)
        rweb_4, rweb_5 = web_anon * (0.65 + 0.35 * p4 / 64.0), web_anon * (0.65 + 0.35 * p5 / 64.0)
        vd_4 = vault_432h_base_gib * (0.22 * sp["ws"] / 24.0 + 0.78 * (sp["arms"] / 16.0) * (n_t4 / 4.0))
        vd_5 = vault_432h_base_gib * (0.22 * sp["ws"] / 24.0 + 0.78 * (sp["arms"] / 16.0) * (n_t5 / 4.0))
        vd_4_cln = vault_432h_base_gib * (0.22 * sp["ws_clean"] / 24.0 + 0.78 * (sp["arms"] / 16.0) * (n_t4 / 4.0))
        dm, m_post = sp["dm_w"] + sp["dm_x"], M_CUM_LIVE + sp["dm_w"] + sp["dm_x"]
        tc_post, flags = compute_t_crit(m_post), list(sp["flags"]) + check_clone_redundancy(sp["slots"])
        causal_pts = sum(w for k, w in _CAUSAL_WEIGHTS.items() if sp["cov"][k])
        ram_pts = 15.0 * _clamp(1.0 - 0.5 * (r168_4 / MEMORY_HIGH_MIB + rweb_4 / WEB_MEMORY_HIGH_MIB), 0.0, 1.0)
        disk_pts, mt_pts = 15.0 * _clamp(1.0 - vd_4 / 4.0, 0.0, 1.0), _clamp(25.0 - 0.75 * dm, 0.0, 25.0)
        pen_pts = 0.0 if not flags else _REDUNDANCY_PENALTY * len(flags)
        raw_sc = causal_pts + ram_pts + disk_pts + mt_pts + pen_pts
        archs[sp["id"]] = {
            "arch_id": sp["id"], "label": sp["label"], "universes": sp["universes"], "universes_count": sp["u"],
            "arms_count": sp["arms"], "arms_per_universe": sp["apu"], "arms_per_universe_spec": sp["spec"], "arm_slots": sp["slots"],
            "portfolios_4t": p4, "portfolios_5t": p5, "ws_streams": sp["ws"],
            "ws_streams_within_limit": sp["ws"] <= MAX_WS_STREAMS, "ws_streams_if_m5_l5clean": sp["ws_clean"],
            "k_new_arms": sp["k_new"], "control_arms_count": sp["ctrl"],
            "redundancy_flags": flags, "redundancy_count": len(flags), "redundancy_penalty": _r(pen_pts, 2),
            "multiple_testing": {"delta_m_cum_within": sp["dm_w"], "delta_m_cum_cross": sp["dm_x"], "delta_m_cum": dm, "m_cum_post": m_post, "t_crit_post": tc_post, "delta_t_crit": _r(tc_post - t_crit_base, 4)},
            "resource_scaling": {"cg168h_ram_4t_mib": _r(r168_4, 2), "cg168h_ram_5t_mib": _r(r168_5, 2), "cg168h_headroom_high_4t_mib": _r(MEMORY_HIGH_MIB - r168_4, 2), "cg168h_headroom_high_5t_mib": _r(MEMORY_HIGH_MIB - r168_5, 2), "cg168h_under_high_4t": r168_4 < MEMORY_HIGH_MIB, "cg168h_under_high_5t": r168_5 < MEMORY_HIGH_MIB, "web_ram_4t_mib": _r(rweb_4, 2), "web_ram_5t_mib": _r(rweb_5, 2), "web_headroom_high_4t_mib": _r(WEB_MEMORY_HIGH_MIB - rweb_4, 2), "web_headroom_high_5t_mib": _r(WEB_MEMORY_HIGH_MIB - rweb_5, 2), "web_under_high_4t": rweb_4 < WEB_MEMORY_HIGH_MIB, "web_under_high_5t": rweb_5 < WEB_MEMORY_HIGH_MIB, "vault_disk_432h_4t_gib": _r(vd_4, 4), "vault_disk_432h_5t_gib": _r(vd_5, 4), "vault_disk_432h_4t_if_m5_l5clean_gib": _r(vd_4_cln, 4), "vault_disk_savings_vs_v431_4t_pct": _r(100.0 * (1.0 - vd_4 / max(vault_432h_base_gib, 1e-6)), 2), "root_avail_after_fresh_432h_4t_gib": _r(df_avail_gib - vd_4, 4), "root_avail_after_fresh_432h_5t_gib": _r(df_avail_gib - vd_5, 4)},
            "causal_coverage": {**sp["cov"], "questions_answered_count": sum(1 for v in sp["cov"].values() if v), "notes": sp["notes"]},
            "score_breakdown": {"causal_pts": _r(causal_pts, 2), "resource_ram_pts": _r(ram_pts, 2), "resource_disk_pts": _r(disk_pts, 2), "resource_pts": _r(ram_pts + disk_pts, 2), "multiple_testing_pts": _r(mt_pts, 2), "redundancy_penalty_pts": _r(pen_pts, 2), "raw_score": _r(raw_sc, 2), "score_100": _r(_clamp(raw_sc, 0.0, 100.0), 2)},
        }
    ranked = sorted(archs.values(), key=lambda x: (-x["score_breakdown"]["score_100"], x["multiple_testing"]["delta_m_cum"], x["arms_count"]))
    ranking = [{"rank": i + 1, "arch_id": a["arch_id"], "arms_count": a["arms_count"], "portfolios_4t": a["portfolios_4t"], "portfolios_5t": a["portfolios_5t"], "ws_streams": a["ws_streams"], "delta_m_cum": a["multiple_testing"]["delta_m_cum"], "t_crit_post": a["multiple_testing"]["t_crit_post"], "redundancy_count": a["redundancy_count"], "questions_answered_count": a["causal_coverage"]["questions_answered_count"], "score_100": a["score_breakdown"]["score_100"]} for i, a in enumerate(ranked)]
    return sanitize_json({
        "epistemic_tags": ["[MODEL_PROXY]", "[INFERENCE]"], "k_budget_spent": K_BUDGET_SPENT,
        "m_cum_baseline": M_CUM_LIVE, "t_crit_baseline": t_crit_base, "t_crit_matches_ssot": abs(t_crit_base - T_CRIT_V4) < 1e-6,
        "max_ws_streams": MAX_WS_STREAMS, "all_blocked_until_432h": bool(PROMOTION_FORBIDDEN_LT_432H),
        "official_cut_hours": OFFICIAL_CUT_HOURS, "official_cut_clt": OFFICIAL_CUT_CLT,
        "empirical_anchors_177h": {"uptime_h": _r(up_h, 4), "cg168_anon_mib": _r(cg168_anon, 4), "web_anon_mib": _r(web_anon, 4), "vault_du_mib": _r(vault_mib, 4), "vault_432h_base_gib": _r(vault_432h_base_gib, 4), "df_size_gib": _r(df_size_gib, 4), "df_avail_gib": _r(df_avail_gib, 4), "m3_11_vs_m3_opt11_overlap_count": overlap_cnt, "m3_11_vs_m3_opt11_overlap_pct": _r(100.0 * overlap_cnt / len(M3_11_SYMS), 4)},
        "scaling_assumptions": {"cg168h_fixed_share": 0.55, "cg168h_port_share": 0.45, "web_fixed_share": 0.65, "web_port_share": 0.35, "vault_market_1m_share": 0.22, "vault_per_arm_share": 0.78, "base_portfolios": 64, "base_arms": 16, "base_tiers": 4, "base_ws_streams": 24},
        "rubric_weights": {"causal_coverage_max": 45.0, "causal_weights": dict(_CAUSAL_WEIGHTS), "resource_efficiency_max": 30.0, "multiple_testing_max": 25.0, "redundancy_penalty_per_flag": _REDUNDANCY_PENALTY},
        "anti_clone_guard": {"flag_name": _ANTI_CLONE_FLAG, "penalty_points": _REDUNDANCY_PENALTY, "rule": "Co-locating Ref_Pure and V2_NoCycle in the same M3/M5 universe triggers an automatic -15 redundancy penalty.", "demo_clone_check_flags": check_clone_redundancy(["Ref_Control", "Ref_Pure", "V2_NoCycle", "Core_Cap4"])},
        "architectures": archs, "ranking": ranking,
        "recommendation": {"recommended_primary": "MATRIX_2X4_8", "recommended_lean": "MATRIX_2X3_6", "all_blocked_until_432h": bool(PROMOTION_FORBIDDEN_LT_432H), "promotion_forbidden_lt_432h": bool(PROMOTION_FORBIDDEN_LT_432H), "no_touch_prod_host": NO_TOUCH_PROD_HOST, "official_cut_clt": OFFICIAL_CUT_CLT, "rationale": "MATRIX_2X4_8 ranks #1 when Slot 4 carries a genuinely distinct candidate (L2B_CD24h or V4.4 Entry, never a Ref_Pure/V2_NoCycle clone); MATRIX_2X3_6 is the optimal lean fallback with minimal M_cum/RAM/disk; MATRIX_3X3_9 uniquely tests M3_Opt11 vs M3_11 live but incurs 3 redundancy penalties; all changes remain blocked until 432h."},
    })


def run_mod_matrix_scorecard_and_sre(
    vault_dir: Path, sre_177h_path: Path, *,
    sre_165h_path: Path | None = None, sre_137h_path: Path | None = None,
    sre_115h_path: Path | None = None, sre_112h_path: Path | None = None,
) -> dict[str, Any]:
    """Execute 177h dual-cgroup SRE verification and quantitative V4.4 architecture matrix scorecard (K = 0)."""
    ls_path, uptime_h = Path(vault_dir) / "latest_state.json", 0.0
    if ls_path.is_file():
        uptime_h = _si(json.loads(ls_path.read_text(encoding="utf-8")).get("uptime_secs")) / 3600.0
    if uptime_h <= 0.0:
        uptime_h = max(parse_sre_memstat(Path(sre_177h_path).read_text(encoding="utf-8"))["market_1m_pulses"] / 60.0, 177.8869)
    sre_block = _build_sre_177h_block(Path(sre_177h_path), sre_165h_path, sre_137h_path, sre_115h_path, sre_112h_path, uptime_h)
    return sanitize_json({"module": "mod_matrix_scorecard_and_sre", "epistemic_tags": list(EPISTEMIC_TAGS), "sre_177h_verification": sre_block, "matrix_scorecard_v44": build_matrix_scorecard(sre_block, uptime_h)})


__all__ = ["parse_sre_memstat", "classify_web_memory_state", "compute_t_crit", "check_clone_redundancy", "build_matrix_scorecard", "run_mod_matrix_scorecard_and_sre"]
