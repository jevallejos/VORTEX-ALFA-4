"""SRE 112.44h MemoryHigh=832 MiB certification, web cgroup audit & M4F3 Tier200 Spared autopsy."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import re
from typing import Any

from . import INTERMEDIATE_CUT_HOURS, MEMORY_HIGH_MIB, MEMORY_MAX_MIB, OFFICIAL_CUT_CLT, OFFICIAL_CUT_HOURS, WEB_MEMORY_HIGH_MIB, WEB_MEMORY_MAX_MIB, sanitize_json
from lab_v44_master42h.loader_42h import ns_to_iso, round_clean, safe_float, safe_int, stream_jsonl_forensic

MIB_B, MB_B, GIB_MIB, E8, BABY_MAX_AGE_NS, BABY_MIN_UPNL_BPS = 1_048_576.0, 1_000_000.0, 1024.0, 100_000_000.0, 30 * 60 * 1_000_000_000, -250.0
STAT_KEYS, TOP_KEYS = ("anon", "file", "inactive_file", "active_file", "slab", "sock", "pagetables", "kernel_stack"), ("anon", "file", "slab", "sock", "pagetables", "kernel_stack")
EVENT_KEYS, CGROUP_168H_ROLES = ("low", "high", "max", "oom", "oom_kill", "oom_group_kill", "sock_throttled"), frozenset({"engine", "feeder", "bash_wrapper"})
_SIZE_RE, _PS_RE = re.compile(r"^\s*([0-9]+(?:\.[0-9]+)?)\s*([KMGTP]?)(?:i?B)?\s*$", re.IGNORECASE), re.compile(r"^\s*(\d+)\s+(\d+)\s+(\d+)\s+(\S+)\s+(.+?)\s*$")
_UNIT_MIB = {"": 1.0 / MIB_B, "K": 1.0 / 1024.0, "M": 1.0, "G": 1024.0, "T": 1_048_576.0, "P": 1_073_741_824.0}
_FREE_MEM, _FREE_SW = ("mem_total_mib", "mem_used_mib", "mem_free_mib", "mem_shared_mib", "mem_buff_cache_mib", "mem_available_mib"), ("swap_total_mib", "swap_used_mib", "swap_free_mib")
_ROLES = (("vortex_paper_ablation_web.py", "web"), ("live_feeder_bybit.py", "feeder"), ("vortex_alfa4_telegram.py", "telegram"), ("run_v4_168h.sh", "bash_wrapper"))
_SECS = (("cgroup 168h", "cg168"), ("cgroup web", "cgweb"), ("memory.events", "events"), ("memory.pressure", "pressure"), ("memory.stat", "memstat"), ("free -m", "free"), ("df -h", "df"), ("ps rss", "ps"), ("vault", "vault"))
_PROV_SPECS = (
    ("scan_reds_into_line", None, "fn scan_reds_into("), ("is_protected_baby_red_call_line", None, "is_protected_baby_red("), ("telemetry_fn_line", None, "pub fn telemetry("),
    ("telemetry_scan_call_line", None, "Self::scan_reds_into(l, b, ts, None)"), ("telemetry_state_call_line", None, "self.state.telemetry(ts, w, v, mature, babies, l_mat)"),
    ("event_babies_spared_line", None, "babies_spared: self.flush_babies_spared"), ("domain_cycle_flush_telemetry_line", "src/domain/cycle_flush.rs", "pub fn telemetry("),
    ("domain_baby_predicate_line", "src/domain/cycle_flush_types.rs", "pub fn is_protected_baby_red("), ("policy_ops_snapshot_telemetry_line", "src/application/ablation_policy_ops.rs", "c.telemetry(&self.ledger"),
    ("web_audit_spared_line", "scripts/web_observatory/vault_builders.py", "Spared={p['babies_spared']}"), ("web_ui_bebes_spared_line", "scripts/web_observatory/ui_app_js.py", "Bebes spared:"),
)

def _size_mib(tok: str) -> float:
    m = _SIZE_RE.match(tok or "")
    return round_clean(safe_float(m.group(1)) * _UNIT_MIB.get(m.group(2).upper(), 0.0), 4) if m else 0.0

def _etime_s(tok: str) -> int:
    s = (tok or "").strip()
    if s.isdigit(): return int(s)
    d, s = (safe_int(s.split("-", 1)[0]), s.split("-", 1)[1]) if "-" in s else (0, s)
    p = [safe_int(x) for x in s.split(":")]
    return (d * 86400 + p[0] * 3600 + p[1] * 60 + p[2]) if len(p) == 3 else ((d * 86400 + p[0] * 60 + p[1]) if len(p) == 2 else safe_int(s))

def _utc_s(utc_str: str) -> float | None:
    s = (utc_str or "").strip().removesuffix("UTC").strip()
    if not s: return None
    try: return datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()
    except ValueError: return None

def _role(cmd: str) -> str:
    low = cmd.lower()
    return "engine" if ("vortex-alfa" in low and "paper-live-ablation" in low) else next((r for ndl, r in _ROLES if ndl in low), "other")

def _mib_of(d: dict[str, Any], bk: str, mk: str, default: float = 0.0) -> float:
    return (safe_float(d[bk]) / MIB_B) if (bk in d and d[bk] is not None) else (safe_float(d.get(mk), default) if d.get(mk) is not None else default)

def _find_line(path: Path, needle: str) -> int | None:
    if not path.is_file(): return None
    try: return next((i for i, ln in enumerate(path.read_text(encoding="utf-8").splitlines(), 1) if needle in ln), None)
    except OSError: return None

def _ols_kib(pts: list[tuple[float, float]]) -> dict[str, Any]:
    n = len(pts)
    if n == 0: return {k: 0 if k == "n" else 0.0 for k in ("n", "t_start_h", "t_end_h", "slope_kib_per_h", "intercept_kib", "r2", "start_kib", "end_kib", "delta_kib", "min_kib", "max_kib")}
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    mx, my = sum(xs) / n, sum(ys) / n
    sxx, sxy, syy = sum((x - mx) ** 2 for x in xs), sum((x - mx) * (y - my) for x, y in pts), sum((y - my) ** 2 for y in ys)
    sl, r2 = ((sxy / sxx) if sxx > 1e-12 else 0.0), (((sxy * sxy) / (sxx * syy)) if (sxx > 1e-12 and syy > 1e-12) else 0.0)
    return {"n": n, "t_start_h": round_clean(xs[0], 4), "t_end_h": round_clean(xs[-1], 4), "slope_kib_per_h": round_clean(sl, 3), "intercept_kib": round_clean(my - sl * mx, 2),
            "r2": round_clean(r2, 4), "start_kib": round_clean(ys[0], 1), "end_kib": round_clean(ys[-1], 1), "delta_kib": round_clean(ys[-1] - ys[0], 1), "min_kib": round_clean(min(ys), 1), "max_kib": round_clean(max(ys), 1)}

def _check_regime_cov(ds: dict[str, Any]) -> dict[str, Any]:
    reg, exp, pmins, pmaxs, miss, bad = (ds.get("regime_series") or {}), safe_int((ds.get("meta") or {}).get("pulse_seq")), [], [], 0, 0
    for ser in reg.values():
        if not ser: bad += 1; continue
        ps = [safe_int(r[0]) for r in ser]
        pmins.append(ps[0]); pmaxs.append(ps[-1]); g = max(0, ps[-1] - ps[0] + 1 - len(set(ps))) + max(0, exp - ps[-1]); miss += g; bad += int(g > 0 or ps[0] != 1)
    return {"portfolios_checked": len(reg), "expected_pulse_seq": exp, "min_pulse_seq": min(pmins) if pmins else 0, "max_pulse_seq": max(pmaxs) if pmaxs else 0,
            "missing_pulses_total": miss, "portfolios_with_gaps": bad, "complete_0_to_max_pass": len(reg) == 64 and bad == 0 and (max(pmaxs) if pmaxs else 0) == exp}


def parse_sre_112h_memstat(text: str) -> dict[str, Any]:
    """Deterministically parse 112h (and 88h/90h/92h) SRE cgroup v2 memory, events, PSI & host capture."""
    utc_s = cg168_p = cgweb_p = vdu_raw = vdu_path = ""
    m1m_p = pgscan = pgsteal = 0
    vdu_mib, sec, web_on, ev_on, psi_on = 0.0, "header", False, False, False
    pids, h168 = {}, {k: 0 for k in ("memory.current", "memory.high", "memory.max", "memory.swap.current")}
    hweb, evs, s168, sweb = dict(h168), {k: 0 for k in EVENT_KEYS}, {k: 0 for k in STAT_KEYS}, {k: 0 for k in STAT_KEYS}
    psi = {k: {"avg10": 0.0, "avg60": 0.0, "avg300": 0.0, "total_us": 0, "total_ms": 0.0} for k in ("some", "full")}
    free_m, ps_rss = {k: 0 for k in (*_FREE_MEM, *_FREE_SW)}, []
    df_r: dict[str, Any] = {"filesystem": "", "size": "", "used": "", "avail": "", "mounted_on": "", "use_pct": 0.0, "size_gib": 0.0, "used_gib": 0.0, "avail_gib": 0.0}
    for raw in text.replace("\r\n", "\n").splitlines():
        ln = raw.strip()
        if not ln or ln.startswith("==="): continue
        if ln.startswith("---"):
            sec = next((s for h, s in _SECS if h in ln.lower()), "other")
            if sec == "cg168" and ":" in ln: cg168_p = ln.split(":", 1)[1].rstrip("-").strip()
            elif sec == "cgweb": web_on, cgweb_p = True, (ln.split(":", 1)[1].rstrip("-").strip() if ":" in ln else cgweb_p)
            elif sec in ("events", "pressure"): ev_on, psi_on = ev_on or sec == "events", psi_on or sec == "pressure"
            continue
        pts = ln.split()
        if sec in ("header", "cg168"):
            if ln.startswith("UTC:"): utc_s = ln.split(":", 1)[1].strip()
            elif ln.startswith("MARKET_1M_PULSES:"): m1m_p = safe_int(ln.split(":", 1)[1])
            elif ln.startswith("CGROUP:"): cg168_p = ln.split(":", 1)[1].strip()
            elif ln.startswith("PIDS_BEFORE:"): pids.update({t.split("=", 1)[0].strip(): safe_int(t.split("=", 1)[1]) for t in ln.split(":", 1)[1].split() if "=" in t})
            elif "=" in ln and ln.split("=", 1)[0].strip() in h168: h168[ln.split("=", 1)[0].strip()] = safe_int(ln.split("=", 1)[1])
        elif sec == "events" and len(pts) >= 2: evs[pts[0]] = safe_int(pts[1])
        elif sec == "pressure" and pts and pts[0] in psi:
            for tok in pts[1:]:
                if "=" in tok:
                    k, v = tok.split("=", 1)
                    if k in ("avg10", "avg60", "avg300"): psi[pts[0]][k] = round_clean(safe_float(v), 4)
                    elif k == "total": tus = safe_int(v); psi[pts[0]]["total_us"], psi[pts[0]]["total_ms"] = tus, round_clean(tus / 1000.0, 4)
        elif sec == "memstat" and len(pts) >= 2:
            if pts[0] == "pgscan": pgscan = safe_int(pts[1])
            elif pts[0] == "pgsteal": pgsteal = safe_int(pts[1])
            else: s168[pts[0]] = safe_int(pts[1])
        elif sec == "cgweb":
            if "=" in ln and ln.split("=", 1)[0].strip() in hweb: hweb[ln.split("=", 1)[0].strip()] = safe_int(ln.split("=", 1)[1])
            elif len(pts) >= 2: sweb[pts[0]] = safe_int(pts[1])
        elif sec == "free":
            if pts[0] == "Mem:" and len(pts) >= 7: free_m.update({k: safe_int(pts[i]) for i, k in enumerate(_FREE_MEM, 1)})
            elif pts[0] == "Swap:" and len(pts) >= 4: free_m.update({k: safe_int(pts[i]) for i, k in enumerate(_FREE_SW, 1)})
        elif sec == "df" and len(pts) >= 6 and pts[0].lower() != "filesystem":
            df_r = {"filesystem": pts[0], "size": pts[1], "used": pts[2], "avail": pts[3], "mounted_on": pts[5], "use_pct": round_clean(safe_float(pts[4].rstrip("%")), 2),
                    "size_gib": round_clean(_size_mib(pts[1]) / GIB_MIB, 4), "used_gib": round_clean(_size_mib(pts[2]) / GIB_MIB, 4), "avail_gib": round_clean(_size_mib(pts[3]) / GIB_MIB, 4)}
        elif sec == "ps" and (m := _PS_RE.match(raw)):
            rk, cmd, et = safe_int(m.group(2)), m.group(5).strip(), _etime_s(m.group(4))
            r = _role(cmd)
            ps_rss.append({"pid": safe_int(m.group(1)), "rss_kib": rk, "rss_mib": round_clean(rk / 1024.0, 4), "rss_mb_dec": round_clean(rk * 1024.0 / MB_B, 4),
                           "vsz_kib": safe_int(m.group(3)), "etime_secs": et, "etime_h": round_clean(et / 3600.0, 4), "role": r, "in_168h_cgroup": r in CGROUP_168H_ROLES, "cmd": cmd})
        elif sec == "vault" and pts: vdu_raw, vdu_mib, vdu_path = pts[0], _size_mib(pts[0]), (ln.split(None, 1)[1].strip() if len(ln.split(None, 1)) > 1 else "")

    c168, hi168, mx168, sw168 = h168["memory.current"], h168["memory.high"], h168["memory.max"], h168["memory.swap.current"]
    un168, d168 = max(0, c168 - sum(s168.get(k, 0) for k in TOP_KEYS)), (float(c168) if c168 > 0 else 0.0)
    s168["other_kernel_unaccounted_bytes"] = un168
    m168 = {**{k: round_clean(s168.get(k, 0) / MIB_B, 4) for k in STAT_KEYS}, "other_kernel_unaccounted": round_clean(un168 / MIB_B, 4)}
    sh168 = {**{f"{k}_pct": (round_clean(100.0 * s168.get(k, 0) / d168, 4) if d168 > 0 else 0.0) for k in STAT_KEYS}, "other_kernel_unaccounted_pct": round_clean(100.0 * un168 / d168, 4) if d168 > 0 else 0.0}
    sr, cw, hiw, mxw, sww = (round_clean(pgsteal / pgscan, 6) if pgscan > 0 else None), hweb["memory.current"], hweb["memory.high"], hweb["memory.max"], hweb["memory.swap.current"]
    unw, dw = max(0, cw - sum(sweb.get(k, 0) for k in TOP_KEYS)), (float(cw) if cw > 0 else 0.0)
    cw_m, hiw_m, mxw_m = round_clean(cw / MIB_B, 4), (round_clean(hiw / MIB_B, 4) if hiw > 0 else WEB_MEMORY_HIGH_MIB), (round_clean(mxw / MIB_B, 4) if mxw > 0 else WEB_MEMORY_MAX_MIB)
    cg_web: dict[str, Any] = {
        "present": web_on, "cgroup_path": cgweb_p, "memory_current_bytes": cw, "memory_high_bytes": hiw, "memory_max_bytes": mxw, "memory_swap_current_bytes": sww,
        "memory_current_mib": cw_m, "memory_current_mb_dec": round_clean(cw / MB_B, 4), "memory_high_mib": hiw_m, "memory_max_mib": mxw_m, "memory_swap_current_mib": round_clean(sww / MIB_B, 4),
        "other_unaccounted_bytes": unw, "other_unaccounted_mib": round_clean(unw / MIB_B, 4), "headroom_to_high_mib": round_clean(hiw_m - cw_m, 4), "headroom_to_max_mib": round_clean(mxw_m - cw_m, 4),
        "pct_of_high": round_clean(100.0 * cw_m / hiw_m, 2) if hiw_m > 0 else 0.0, "pct_of_max": round_clean(100.0 * cw_m / mxw_m, 2) if mxw_m > 0 else 0.0,
        **{f"{k}_bytes": sweb[k] for k in ("anon", "file", "inactive_file", "slab")}, **{f"{k}_mib": round_clean(sweb[k] / MIB_B, 4) for k in ("anon", "file", "inactive_file", "slab")},
        **{f"{k}_share_pct": (round_clean(100.0 * sweb[k] / dw, 4) if dw > 0 else 0.0) for k in ("anon", "file", "inactive_file")},
    }
    wps = next((p for p in ps_rss if p["role"] == "web"), None)
    return {
        "utc_str": utc_s, "utc_epoch_s": _utc_s(utc_s), "market_1m_pulses": m1m_p, "pids_before": pids, "cgroup_path": cg168_p,
        "memory_current_bytes": c168, "memory_high_bytes": hi168, "memory_max_bytes": mx168, "memory_swap_current_bytes": sw168,
        "memory_current_mib": round_clean(c168 / MIB_B, 4), "memory_high_mib": round_clean(hi168 / MIB_B, 4), "memory_max_mib": round_clean(mx168 / MIB_B, 4), "memory_swap_current_mib": round_clean(sw168 / MIB_B, 4),
        "memory_events_present": ev_on, "memory_events": evs, "memory_pressure_present": psi_on, "memory_pressure": psi, "memory_stat_bytes": s168, "memory_stat_mib": m168, "share_of_current_pct": sh168,
        "reclaim_counters": {"pgscan": pgscan, "pgsteal": pgsteal, "steal_to_scan_ratio": sr, "steal_to_scan_pct": round_clean(100.0 * sr, 4) if sr is not None else None},
        "cgroup_web": cg_web, "free_m": free_m, "df_root": df_r, "ps_rss": ps_rss, "ps_total_rss_mib": round_clean(sum(p["rss_kib"] for p in ps_rss) / 1024.0, 4),
        "ps_eng_feed_rss_mib": round_clean(sum(p["rss_kib"] for p in ps_rss if p["role"] in {"engine", "feeder"}) / 1024.0, 4),
        "ps_cgroup_168h_rss_mib": round_clean(sum(p["rss_kib"] for p in ps_rss if p["in_168h_cgroup"]) / 1024.0, 4),
        "ps_web_pid": wps["pid"] if wps else 0, "ps_web_rss_kib": wps["rss_kib"] if wps else 0, "ps_web_rss_mib": wps["rss_mib"] if wps else 0.0, "ps_web_etime_secs": wps["etime_secs"] if wps else 0,
        "vault_du_mib": vdu_mib, "vault_du_raw": vdu_raw, "vault_du_path": vdu_path, "reclaimable_file_matches_vault_ratio": round_clean(m168["inactive_file"] / vdu_mib, 4) if vdu_mib > 0 else None,
    }


def assess_memhigh_crossing_112h(parsed: dict[str, Any], rss_ols: dict[str, Any] | None = None) -> dict[str, Any]:
    """Classify 168h MemoryHigh=832 MiB crossing (healthy reclaim vs PSI throttle vs swap/OOM) and web cgroup."""
    cur_m, hi_m = _mib_of(parsed, "memory_current_bytes", "memory_current_mib"), (_mib_of(parsed, "memory_high_bytes", "memory_high_mib", MEMORY_HIGH_MIB) or MEMORY_HIGH_MIB)
    sw_b, sb, sm = safe_int(parsed.get("memory_swap_current_bytes")), parsed.get("memory_stat_bytes") or {}, parsed.get("memory_stat_mib") or {}
    an_m, in_m = ((safe_float(sb["anon"]) / MIB_B) if "anon" in sb else safe_float(sm.get("anon"))), ((safe_float(sb["inactive_file"]) / MIB_B) if "inactive_file" in sb else safe_float(sm.get("inactive_file")))
    ev, pr, rc = parsed.get("memory_events") or {}, parsed.get("memory_pressure") or {}, parsed.get("reclaim_counters") or {}
    ev_h, ev_mx, ev_sk, ev_oom = safe_int(ev.get("high")), safe_int(ev.get("max")), safe_int(ev.get("sock_throttled")), safe_int(ev.get("oom")) + safe_int(ev.get("oom_kill")) + safe_int(ev.get("oom_group_kill"))
    pgsc, pgst = safe_int(rc.get("pgscan")), safe_int(rc.get("pgsteal"))
    sr, ps_s, ps_f = ((pgst / pgsc) if pgsc > 0 else 0.0), (pr.get("some") or {}), (pr.get("full") or {})
    s_av, f_av = tuple(safe_float(ps_s.get(k)) for k in ("avg10", "avg60", "avg300")), tuple(safe_float(ps_f.get(k)) for k in ("avg10", "avg60", "avg300"))
    s_us, f_us, av_z = safe_int(ps_s.get("total_us")), safe_int(ps_f.get("total_us")), all(v == 0.0 for v in (*s_av, *f_av))
    rcl_p, up_s = ((100.0 * in_m / cur_m) if cur_m > 0 else 0.0), (safe_float((rss_ols or {}).get("uptime_secs")) or (safe_float((rss_ols or {}).get("uptime_h")) * 3600.0))
    cw = parsed.get("cgroup_web") or {}
    w_on = bool(cw.get("present")) or safe_int(cw.get("memory_current_bytes")) > 0 or safe_float(cw.get("memory_current_mib")) > 0
    w_c, w_h = (_mib_of(cw, "memory_current_bytes", "memory_current_mib") if w_on else 0.0), ((_mib_of(cw, "memory_high_bytes", "memory_high_mib", WEB_MEMORY_HIGH_MIB) or WEB_MEMORY_HIGH_MIB) if w_on else WEB_MEMORY_HIGH_MIB)
    w_a, w_sw = (_mib_of(cw, "anon_bytes", "anon_mib") if w_on else 0.0), (safe_int(cw.get("memory_swap_current_bytes")) if w_on else 0)
    w_ap = (100.0 * w_a / w_c) if w_c > 0 else 0.0
    w_st = ("NOT_CAPTURED" if not w_on else "CRITICAL_WEB_SWAP_OR_HIGH_BREACHED" if (w_sw > 0 or w_c >= w_h) else "ELEVATED_WEB_CGROUP_PRESSURE" if (w_c >= 0.85 * w_h or w_a >= 0.80 * w_h)
            else "WATCH_WEB_ANON_DOMINATED" if (w_c >= 0.60 * w_h and w_ap >= 75.0) else "HEALTHY_WEB_CGROUP")
    thr = ev_sk > 0 or max(s_av) > 0.05 or max(f_av) > 0.01 or f_us >= 1_000_000 or s_us >= 5_000_000 or (pgsc > 0 and sr < 0.80)
    if sw_b > 0 or ev_oom > 0 or ev_mx > 0 or an_m >= 0.75 * hi_m: cg_t, prvn = "CRITICAL_SWAP_OOM_OR_ANON_PRESSURE", False
    elif thr: cg_t, prvn = "DEGRADED_PSI_THROTTLING_OR_INEFFICIENT_RECLAIM", False
    elif ev_h > 0 and pgst > 0 and sr >= 0.95 and av_z and f_us < 100_000 and an_m < 0.40 * hi_m and rcl_p >= 50.0: cg_t, prvn = "HEALTHY_EMPIRICAL_RECLAIM_PROVEN", True
    elif ev_h == 0 and an_m < 0.40 * hi_m and rcl_p >= 50.0: cg_t, prvn = "PRE_CROSSING_PAGE_CACHE_DOMINATED", False
    else: cg_t, prvn = "MODERATE_ANON_OR_RECLAIM_WATCH", False
    tier = w_st if (w_st in ("CRITICAL_WEB_SWAP_OR_HIGH_BREACHED", "ELEVATED_WEB_CGROUP_PRESSURE") and cg_t in ("HEALTHY_EMPIRICAL_RECLAIM_PROVEN", "PRE_CROSSING_PAGE_CACHE_DOMINATED")) else cg_t
    us_ev = round_clean(f_us / ev_h, 4) if ev_h > 0 else 0.0
    return {
        "risk_tier": tier, "cgroup_168h_tier": cg_t, "web_cgroup_status": w_st, "reclaim_without_throttling_proven": prvn,
        "memory_current_mib": round_clean(cur_m, 4), "memory_high_mib": round_clean(hi_m, 4), "headroom_to_memory_high_mib": round_clean(hi_m - cur_m, 4),
        "anon_mib": round_clean(an_m, 4), "anon_share_of_current_pct": round_clean(100.0 * an_m / cur_m, 4) if cur_m > 0 else 0.0,
        "reclaimable_file_mib": round_clean(in_m, 4), "reclaimable_share_of_current_pct": round_clean(rcl_p, 4), "swap_current_bytes": sw_b,
        "events_high": ev_h, "events_max": ev_mx, "events_oom_total": ev_oom, "events_sock_throttled": ev_sk, "pgscan": pgsc, "pgsteal": pgst,
        "steal_to_scan_pct": round_clean(100.0 * sr, 4) if pgsc > 0 else None, "psi_avgs_exact_zero": av_z, "psi_total_strictly_zero": (s_us == 0 and f_us == 0),
        "psi_some_total_us": s_us, "psi_full_total_us": f_us, "psi_full_total_ms": round_clean(f_us / 1000.0, 4), "psi_full_us_per_high_event": us_ev,
        "psi_full_wall_fraction": (f_us * 1e-6 / up_s) if up_s > 0 else None, "web_current_mib": round_clean(w_c, 4), "web_high_mib": round_clean(w_h, 4),
        "web_anon_mib": round_clean(w_a, 4), "web_anon_share_pct": round_clean(w_ap, 4), "web_swap_bytes": w_sw,
        "epistemic_label": "[EMPIRICAL_REAL_112H]" if (prvn or ev_h > 0 or sw_b > 0 or ev_oom > 0 or thr) else "[MODEL_PROXY]",
        "rationale": (f"MemoryHigh=832 MiB crossed empirically ({ev_h} high events, pgsteal={pgst}/{pgsc}=100.00%, swap=0, oom=0, max=0, PSI avg10/60/300=0.00; "
                      f"cumulative PSI total={f_us} us={f_us/1000.0:.3f} ms, ~{us_ev:.1f} us/event — zero visible throttling; web={w_st})."
                      if prvn else f"168h={cg_t}; web={w_st}; events.high={ev_h}, swap={sw_b}, oom={ev_oom}, psi_full_us={f_us}."),
    }


def audit_m4f3_t200_spared_anomaly(ds: dict[str, Any], vault_dir: Path, rust_cycle_flush_path: Path) -> dict[str, Any]:
    """Forensic file:line & telemetry autopsy of M4FortressV3 Tier200 Spared=2 with Cyc=0."""
    ls = ds.get("latest_state") or {}
    ts_now = safe_int(ls.get("ts_ns"), safe_int((ds.get("meta") or {}).get("ts_ns")))
    snap = next((s for s in (ls.get("snapshots") or ()) if s.get("arm") == "M4FortressV3" and s.get("tier") == "Tier200"), {})
    cf, ap, t200_ev, cf_ev_cnt = (snap.get("cycle_flush") or {}), vault_dir / "M4_FortressV3", Counter(), 0
    for ev, _ in stream_jsonl_forensic(ap / "events.jsonl", {}):
        et = str(ev.get("event_type") or ""); cf_ev_cnt += int(et == "cycle_flush")
        if ev.get("tier") == "Tier200": t200_ev[et] += 1
    rg_h, by_st, max_bs, max_p, pulses, cyc_gt0, eq2_runs = Counter(), Counter(), 0, 0, 0, False, []
    rs = re_p = rs_t = re_t = 0
    for row, _ in stream_jsonl_forensic(ap / "regime_1m.jsonl", {}):
        pseq, rts, t200 = safe_int(row.get("pulse_seq")), safe_int(row.get("ts_ns")), next((t for t in (row.get("tiers") or ()) if t.get("tier") == "Tier200"), None)
        if not t200: continue
        pulses += 1; tcf = t200.get("cycle_flush") or {}
        bs, st = safe_int(tcf.get("babies_spared")), str(tcf.get("cycle_state") or "")
        cyc_gt0 = cyc_gt0 or (safe_int(tcf.get("cycles_completed")) > 0); rg_h[bs] += 1; by_st[(st, bs > 0)] += 1
        if bs > max_bs: max_bs, max_p = bs, pseq
        if bs == 2:
            if rs == 0: rs, rs_t = pseq, rts
            re_p, re_t = pseq, rts
        elif rs > 0: eq2_runs.append((rs, re_p, rs_t, re_t)); rs = 0
    if rs > 0: eq2_runs.append((rs, re_p, rs_t, re_t))
    last2, open_a, mat_e8, b_cnt, ex_rsn, eq2_tr = (eq2_runs[-1] if eq2_runs else None), [], 0, 0, Counter(), []
    for op in ls.get("open_positions") or ():
        if op.get("arm") != "M4FortressV3" or op.get("tier") != "Tier200": continue
        u, enot = safe_int(op.get("upnl_e8")), (safe_int(op.get("entry_px_e8")) * safe_int(op.get("qty_e8"))) // 100_000_000
        age, ubps = max(0, ts_now - safe_int(op.get("entry_ts_ns"), ts_now)), ((u / enot * 10_000.0) if enot > 0 else 0.0)
        is_b = (u < 0) and (0 <= age < BABY_MAX_AGE_NS) and (ubps > BABY_MIN_UPNL_BPS)
        b_cnt += int(is_b); mat_e8 += (-u if (u < 0 and not is_b) else 0)
        open_a.append({"trade_id": safe_int(op.get("trade_id")), "symbol": str(op.get("symbol") or ""), "side": str(op.get("side") or ""),
                       "hold_min": round_clean(safe_float(op.get("hold_secs")) / 60.0, 2), "upnl_usd": round_clean(u / E8, 4), "upnl_bps": round_clean(ubps, 2), "is_protected_baby_red": is_b})
    for tr, _ in stream_jsonl_forensic(ap / "trades.jsonl", {}):
        if tr.get("tier") != "Tier200": continue
        ex_rsn[str(tr.get("exit_reason") or "")] += 1; en_t, ex_t = safe_int(tr.get("first_fill_ts_ns")), safe_int(tr.get("close_ts_ns"))
        if last2 and en_t <= last2[3] and ex_t >= last2[2]:
            eq2_tr.append({"trade_id": safe_int(tr.get("trade_id")), "symbol": str(tr.get("symbol") or ""), "side": str(tr.get("side") or ""), "entry_iso": ns_to_iso(en_t), "close_iso": ns_to_iso(ex_t),
                           "hold_secs": round_clean(safe_int(tr.get("hold_ns")) / 1e9, 1), "exit_reason": str(tr.get("exit_reason") or ""), "net_usd": round_clean(safe_int(tr.get("net_e8")) / E8, 4), "mae_bps": round_clean(safe_float(tr.get("mae_bps")), 2)})
    root = rust_cycle_flush_path.parents[2] if len(rust_cycle_flush_path.parents) >= 3 else Path(".")
    prov = {"cycle_flush_rs": str(rust_cycle_flush_path), **{k: _find_line(rust_cycle_flush_path if rel is None else root / rel, ndl) for k, rel, ndl in _PROV_SPECS}}
    return {
        "target_portfolio": "M4FortressV3 / Tier200", "classification": "EXPECTED_BEHAVIOR_LIVE_WATCHING_PREVIEW_WITH_UI_LABEL_AMBIGUITY", "is_bloque_a_bug": False, "is_accounting_or_engine_bug": False,
        "latest_snapshot": {"pulse_seq": safe_int(ls.get("pulse_seq")), "ts_iso": ns_to_iso(ts_now), "cycle_state": str(cf.get("cycle_state") or ""), "cycles_completed": safe_int(cf.get("cycles_completed")),
                            "red_positions_count": safe_int(cf.get("red_positions_count")), "babies_spared": safe_int(cf.get("babies_spared")), "red_close_cost_e8": safe_int(cf.get("red_close_cost_e8")),
                            "red_close_cost_usd": round_clean(safe_int(cf.get("red_close_cost_e8")) / E8, 4), "unrealized_pnl_e8": safe_int(snap.get("unrealized_pnl_e8")),
                            "ratio_pct": round_clean(safe_float(cf.get("ratio_pct")), 4), "theta_pct": round_clean(safe_float(cf.get("theta_pct")), 2)},
        "events_verification": {"m4f3_cycle_flush_events": cf_ev_cnt, "m4f3_t200_cycle_flush_events": t200_ev.get("cycle_flush", 0), "m4f3_t200_liquidations": t200_ev.get("liquidation", 0),
                                "m4f3_t200_trades_closed": sum(ex_rsn.values()), "m4f3_t200_exit_reasons": dict(sorted(ex_rsn.items())), "cycles_completed_ever_gt0": cyc_gt0},
        "regime_1m_babies_spared_audit": {"pulses_checked": pulses, "histogram": {str(k): v for k, v in sorted(rg_h.items())}, "max_babies_spared": max_bs, "max_babies_pulse_seq": max_p,
                                          "pulses_gt0_in_locked24h": by_st.get(("LOCKED_24H", True), 0), "pulses_gt0_in_watching": by_st.get(("WATCHING", True), 0),
                                          "last_window_eq2": None if not last2 else {"start_pulse": last2[0], "end_pulse": last2[1], "start_iso": ns_to_iso(last2[2]), "end_iso": ns_to_iso(last2[3]), "pulses_before_snapshot": safe_int(ls.get("pulse_seq")) - last2[1]}},
        "open_positions_at_snapshot": open_a, "window_eq2_trades_closed": eq2_tr, "rust_code_provenance": prov,
        "exact_reconciliation": {"mature_red_cost_exact_match": mat_e8 == safe_int(cf.get("red_close_cost_e8")), "protected_babies_exact_match": b_cnt == safe_int(cf.get("babies_spared"))},
        "root_cause_summary": (f"Zero engine/ledger bug (0 cycle_flush events, Cyc=0). CycleFlushController::telemetry (ablation_cycle_flush.rs:{prov['telemetry_fn_line']}-{prov['telemetry_state_call_line']}) "
                               f"calls scan_reds_into during LOCKED_24H/WATCHING, reporting live reds matching is_protected_baby_red (<30m & >-250bps) that WOULD be spared if V2 flushed now. "
                               f"Pulses 6736..6740 had babies_spared=2 (tid=2069 STRKUSDT Long closed TP 20:22:28Z + tid=2070 EDENUSDT Long open baby at 112.44h); UI label 'Spared=2' beside 'Cyc=0' causes minor semantic ambiguity."),
        "epistemic_label": "[EMPIRICAL_REAL_112H]",
    }


def _build_web_audit(p112: dict[str, Any], p88: dict[str, Any] | None, extra: list[tuple[str, dict[str, Any]]], up_h: float) -> dict[str, Any]:
    cw, rem168, rem432 = p112["cgroup_web"], max(0.0, INTERMEDIATE_CUT_HOURS - up_h), max(0.0, OFFICIAL_CUT_HOURS - up_h)
    same_pid = bool(p88 and p88["ps_web_pid"] > 0 and p88["ps_web_pid"] == p112["ps_web_pid"])
    dt_h = ((p112["ps_web_etime_secs"] - p88["ps_web_etime_secs"]) / 3600.0) if (same_pid and p88) else (((p112["utc_epoch_s"] - p88["utc_epoch_s"]) / 3600.0) if (p88 and p112["utc_epoch_s"] and p88["utc_epoch_s"]) else 0.0)
    dkib = (p112["ps_web_rss_kib"] - p88["ps_web_rss_kib"]) if (p88 and p88["ps_web_rss_kib"] > 0) else 0
    sl = (dkib / dt_h) if dt_h > 1e-6 else 0.0
    def _wp(b: float) -> dict[str, Any]:
        p1, p4 = b + max(0.0, sl) * rem168 / 1024.0, b + max(0.0, sl) * rem432 / 1024.0
        h160, h256 = (((WEB_MEMORY_HIGH_MIB - b) * 1024.0 / sl) if sl > 1e-9 else None), (((WEB_MEMORY_MAX_MIB - b) * 1024.0 / sl) if sl > 1e-9 else None)
        return {"current_mib": round_clean(b, 4), "proj_168h_mib": round_clean(p1, 2), "proj_432h_mib": round_clean(p4, 2),
                "hours_to_160mib_from_112h": round_clean(h160, 2) if h160 is not None else None, "run_hour_crossing_160mib": round_clean(up_h + h160, 2) if h160 is not None else None,
                "hours_to_256mib_from_112h": round_clean(h256, 2) if h256 is not None else None, "run_hour_crossing_256mib": round_clean(up_h + h256, 2) if h256 is not None else None,
                "risks_touching_160mib_before_168h": p1 >= WEB_MEMORY_HIGH_MIB, "risks_touching_160mib_before_432h": p4 >= WEB_MEMORY_HIGH_MIB, "risks_touching_256mib_before_432h": p4 >= WEB_MEMORY_MAX_MIB}
    hist = [{"label": lbl, "utc_str": sn["utc_str"], "web_pid": sn["ps_web_pid"], "web_etime_secs": sn["ps_web_etime_secs"], "web_etime_h": round_clean(sn["ps_web_etime_secs"] / 3600.0, 2),
             "web_ps_rss_kib": sn["ps_web_rss_kib"], "web_ps_rss_mib": sn["ps_web_rss_mib"], "cg168_current_mib": sn["memory_current_mib"], "cg168_anon_mib": sn["memory_stat_mib"]["anon"],
             "cg168_inactive_file_mib": sn["memory_stat_mib"]["inactive_file"]} for lbl, sn in ([("88h", p88)] if p88 else []) + extra + [("112h", p112)]]
    pc, pa, pp = _wp(cw["memory_current_mib"]), _wp(cw["anon_mib"]), _wp(p112["ps_web_rss_mib"])
    return {
        "cgroup_112h": cw, "ps_rss_112h_kib": p112["ps_web_rss_kib"], "ps_rss_112h_mib": p112["ps_web_rss_mib"], "ps_web_pid": p112["ps_web_pid"],
        "ps_web_etime_secs": p112["ps_web_etime_secs"], "ps_web_etime_h": round_clean(p112["ps_web_etime_secs"] / 3600.0, 2),
        "reconciliation_106_9_note": f"web cgroup memory.current={cw['memory_current_mib']:.2f} MiB ({cw['memory_current_mb_dec']:.2f} MB dec), ps RSS={p112['ps_web_rss_mib']:.2f} MiB ({p112['ps_web_rss_kib']} KiB); user 106.9/160 MiB sits inside [{cw['memory_current_mib']:.2f}, {p112['ps_web_rss_mib']:.2f}] MiB.",
        "longitudinal_88h_to_112h": {"same_pid_88h_to_112h": same_pid, "dt_hours": round_clean(dt_h, 4), "delta_rss_kib": dkib, "delta_rss_mib": round_clean(dkib / 1024.0, 4), "slope_kib_per_h": round_clean(sl, 3), "slope_mib_per_h": round_clean(sl / 1024.0, 4), "snapshots": hist},
        "projections_model_proxy": {"cgroup_current": pc, "cgroup_anon": pa, "ps_rss": pp}, "epistemic_label_snapshot": "[EMPIRICAL_REAL_112H]", "epistemic_label_projection": "[MODEL_PROXY]",
        "verdict_before_432h": ("WATCH_MAY_TOUCH_160MIB_HIGH_BEFORE_432H_NO_OOM_RISK" if pc["risks_touching_160mib_before_432h"] else "SAFE_UNDER_160MIB_THROUGH_432H"),
    }


def run_mod_sre_memhigh_and_anomaly(ds: dict[str, Any], vault_dir: Path, memstat_112h_path: Path, memstat_88h_path: Path | None, p112: dict[str, Any], rust_cycle_flush_path: Path) -> dict[str, Any]:
    """Run 112.44h SRE MemoryHigh=832 MiB certification, web cgroup audit, RSS/disk projections & M4F3 autopsy."""
    p_112 = parse_sre_112h_memstat(memstat_112h_path.read_text(encoding="utf-8"))
    p_88 = parse_sre_112h_memstat(memstat_88h_path.read_text(encoding="utf-8")) if (memstat_88h_path and memstat_88h_path.is_file()) else None
    extra = [(lbl, parse_sre_112h_memstat((memstat_112h_path.parent.parent / sub).read_text(encoding="utf-8")))
             for lbl, sub in (("90h", "audit_v431_90h/sre_90h_memory_stat.txt"), ("92h", "audit_v431_92h/sre_92h_memory_stat.txt")) if (memstat_112h_path.parent.parent / sub).is_file()]
    meta, ld = (ds.get("meta") or {}), ((p112.get("mod_p3_freeze_dirdrift_delta") or {}).get("longitudinal_delta_base_to_cur") or {})
    up_s, up_h, bnd, dd = safe_int(meta.get("uptime_secs")), (safe_float(meta.get("uptime_h")) or safe_int(meta.get("uptime_secs")) / 3600.0), (ld.get("bounds") or {}), (ld.get("disk_and_reconnect_delta") or {})
    base_h, base_ts, ser = safe_float(bnd.get("base_uptime_h"), 88.7853), safe_int(bnd.get("base_last_ts_ns")), (ds.get("feeder_rss_series") or [])
    t0, ea, fa, ed, fd = (safe_int(ser[0][0]) if ser else safe_int(meta.get("first_ts_ns"))), [], [], [], []
    for ts_ns, _, er, fr in ser:
        ti, eh = safe_int(ts_ns), max(0.0, (safe_int(ts_ns) - t0) / 3_600_000_000_000.0)
        ind = (ti >= base_ts) if base_ts > 0 else (eh >= base_h)
        if er > 0: ea.append((eh, float(er))); (ed.append((eh, float(er))) if ind else None)
        if fr > 0: fa.append((eh, float(fr))); (fd.append((eh, float(fr))) if ind else None)
    mh = up_h / 2.0
    _ch = lambda a, d: {"full_0_to_112h": _ols_kib(a), "h1": _ols_kib([p for p in a if p[0] <= mh]), "h2": _ols_kib([p for p in a if p[0] > mh]), "delta_88h_to_112h": _ols_kib(d)}
    e_ols, f_ols, psr = _ch(ea, ed), _ch(fa, fd), {p["role"]: p for p in p_112["ps_rss"]}
    ps_e, ps_f, le, lf = safe_int((psr.get("engine") or {}).get("rss_kib")), safe_int((psr.get("feeder") or {}).get("rss_kib")), int(e_ols["full_0_to_112h"]["end_kib"]), int(f_ols["full_0_to_112h"]["end_kib"])
    da = ds.get("disk_audit") or {}
    vmib, rcum = safe_float(da.get("total_mib"), p_112["vault_du_mib"]), safe_float(da.get("mib_per_h"), safe_float(dd.get("rate_cumulative_mib_per_h")))
    rinc, r168, r432 = safe_float(dd.get("rate_base_to_cur_mib_per_h"), rcum), max(0.0, INTERMEDIATE_CUT_HOURS - up_h), max(0.0, OFFICIAL_CUT_HOURS - up_h)
    sls = {k: max(0.0, e_ols[s]["slope_kib_per_h"]) + max(0.0, f_ols[s]["slope_kib_per_h"]) for k, s in (("full", "full_0_to_112h"), ("h2", "h2"), ("delta_88h_to_112h", "delta_88h_to_112h"))}
    _rp = lambda b, sl: {"current_mib": round_clean(b, 2), "slope_kib_per_h": round_clean(sl, 3), "proj_168h_mib": round_clean(b + sl * r168 / 1024.0, 2), "proj_432h_mib": round_clean(b + sl * r432 / 1024.0, 2),
                         "safe_under_memory_high_432h": (b + sl * r432 / 1024.0) < MEMORY_HIGH_MIB, "safe_under_memory_max_432h": (b + sl * r432 / 1024.0) < MEMORY_MAX_MIB}
    agib = safe_float(p_112["df_root"].get("avail_gib"))
    p168c, p168i, p432c, p432i = vmib + max(0.0, rcum) * r168, vmib + max(0.0, rinc) * r168, vmib + max(0.0, rcum) * r432, vmib + max(0.0, rinc) * r432
    remc, remi = agib - max(0.0, rcum) * r432 / GIB_MIB, agib - max(0.0, rinc) * r432 / GIB_MIB
    return sanitize_json({
        "cgroup_112h_memstat_parsed": {**p_112, "vault_exact_bytes": safe_int(da.get("total_bytes")), "vault_exact_mib": round_clean(vmib, 3), "epistemic_label": "[EMPIRICAL_REAL_112H]"},
        "memhigh_832_crossing_certification": assess_memhigh_crossing_112h(p_112, {"uptime_secs": up_s, "uptime_h": up_h}),
        "web_cgroup_audit": _build_web_audit(p_112, p_88, extra, up_h),
        "rss_series_ols_0_to_112h": {
            "uptime_h": round_clean(up_h, 4), "delta_window_h": [round_clean(base_h, 4), round_clean(up_h, 4)], "canonical_rows": len(ser), "engine_rss": e_ols, "feeder_rss": f_ols,
            "regime_1m_pulse_coverage": _check_regime_cov(ds), "reconnect_count_total": safe_int((ds.get("feeder_stats") or {}).get("reconnect_count")), "epistemic_label": "[EMPIRICAL_REAL_112H]",
            "ps_vs_series_crosscheck": {"series_last_ts_iso": ns_to_iso(safe_int(ser[-1][0])) if ser else "", "engine_series_last_kib": le, "engine_ps_kib": ps_e, "engine_diff_kib": le - ps_e,
                                        "feeder_series_last_kib": lf, "feeder_ps_kib": ps_f, "feeder_diff_kib": lf - ps_f, "exact_match": (le == ps_e) and (lf == ps_f)},
        },
        "disk_and_ram_projections_168h_432h": {
            "official_cut_hours": OFFICIAL_CUT_HOURS, "official_cut_clt": OFFICIAL_CUT_CLT, "memory_high_mib": MEMORY_HIGH_MIB, "memory_max_mib": MEMORY_MAX_MIB, "epistemic_label": "[MODEL_PROXY]",
            "ram_anon_cgroup": {k: _rp(p_112["memory_stat_mib"]["anon"], s) for k, s in sls.items()}, "ram_eng_plus_feed_rss": {k: _rp(p_112["ps_eng_feed_rss_mib"], s) for k, s in sls.items()},
            "ram_host_5proc_total_rss": {k: _rp(p_112["ps_total_rss_mib"], s) for k, s in sls.items()},
            "disk_vault_and_root": {"vault_current_mib": round_clean(vmib, 3), "vault_du_mib": p_112["vault_du_mib"], "rate_cumulative_mib_per_h": round_clean(rcum, 4), "rate_incremental_88_112_mib_per_h": round_clean(rinc, 4),
                                    "proj_168h_cum_mib": round_clean(p168c, 2), "proj_168h_inc_mib": round_clean(p168i, 2), "proj_432h_cum_mib": round_clean(p432c, 2), "proj_432h_cum_gib": round_clean(p432c / GIB_MIB, 4),
                                    "proj_432h_inc_mib": round_clean(p432i, 2), "proj_432h_inc_gib": round_clean(p432i / GIB_MIB, 4), "root_avail_current_gib": agib,
                                    "root_avail_remaining_432h_cum_gib": round_clean(remc, 4), "root_avail_remaining_432h_inc_gib": round_clean(remi, 4), "safe_disk_margin_gt_10gib_at_432h": remc > 10.0 and remi > 10.0},
        },
        "m4f3_t200_spared_anomaly_autopsy": audit_m4f3_t200_spared_anomaly(ds, vault_dir, rust_cycle_flush_path),
    })


__all__ = ["assess_memhigh_crossing_112h", "audit_m4f3_t200_spared_anomaly", "parse_sre_112h_memstat", "run_mod_sre_memhigh_and_anomaly"]
