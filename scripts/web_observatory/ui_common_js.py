"""Shared pure-vanilla JS helpers, UI-01 server-query wrappers, and topbar/health renderers."""

from __future__ import annotations

COMMON_JS: str = r"""
const ARMS_ORDER = [
  "M3Ref", "M3CycleV2", "M3TargetV3", "M3Target01",
  "M5HeavyRef", "M5HeavyCycleV2", "M5HeavyTargetV3", "M5HeavyTarget01",
  "M4Ref", "M4FortressV3", "M4TargetV3", "M4TargetV4", "M4Target01", "M4Manual",
];
const ARM_META_UI = {
  M3Ref: { code: "M3R", fam: "M3", univ: "M3_11", variant: "Ref", isTarget: false, isTarget01: false, usesSS: false, usesDD: false },
  M3CycleV2: { code: "M3V2", fam: "M3", univ: "M3_11", variant: "V2+", isTarget: false, isTarget01: false, usesSS: false, usesDD: false },
  M3TargetV3: { code: "M3V3", fam: "M3", univ: "M3_11", variant: "Target V3 (+1.0%)", isTarget: true, isTarget01: false, usesSS: false, usesDD: false },
  M3Target01: { code: "M3T1", fam: "M3", univ: "M3_11", variant: "Target01 (+0.10%/+0.07%)", isTarget: true, isTarget01: true, usesSS: false, usesDD: false },
  M5HeavyRef: { code: "M5R", fam: "M5", univ: "M5_17", variant: "Ref", isTarget: false, isTarget01: false, usesSS: false, usesDD: false },
  M5HeavyCycleV2: { code: "M5V2", fam: "M5", univ: "M5_17", variant: "V2+", isTarget: false, isTarget01: false, usesSS: false, usesDD: false },
  M5HeavyTargetV3: { code: "M5V3", fam: "M5", univ: "M5_17", variant: "Target V3 (+1.0%)", isTarget: true, isTarget01: false, usesSS: false, usesDD: false },
  M5HeavyTarget01: { code: "M5T1", fam: "M5", univ: "M5_17", variant: "Target01 (+0.10%/+0.07%)", isTarget: true, isTarget01: true, usesSS: false, usesDD: false },
  M4Ref: { code: "M4R", fam: "M4", univ: "U18", variant: "Ref", isTarget: false, isTarget01: false, usesSS: false, usesDD: false },
  M4FortressV3: { code: "M4F3", fam: "M4", univ: "U18", variant: "V3 Fortress", isTarget: false, isTarget01: false, usesSS: true, usesDD: false },
  M4TargetV3: { code: "M4V3", fam: "M4", univ: "U18", variant: "Target V3 (+1.0% A2.4)", isTarget: true, isTarget01: false, usesSS: true, usesDD: true },
  M4TargetV4: { code: "M4V4", fam: "M4", univ: "U18", variant: "Target V4 (+3.0%/+1.0%)", isTarget: true, isTarget01: false, usesSS: true, usesDD: true },
  M4Target01: { code: "M4T1", fam: "M4", univ: "U18", variant: "Target01 (+0.10%/+0.07%)", isTarget: true, isTarget01: true, usesSS: false, usesDD: false },
  M4Manual: { code: "M4M", fam: "M4", univ: "U18", variant: "MANUAL", isTarget: false, isTarget01: false, usesSS: true, usesDD: true },
};
const DEFAULT_TIERS = ["Tier100", "Tier200", "Tier1000", "Tier2000"];
const MAX_TOTAL_SLOTS = 10;
const TIER_W0 = { Tier100: 100, Tier200: 200, Tier1000: 1000, Tier2000: 2000 };
const TIER_LBL = { Tier100: "$100", Tier200: "$200", Tier1000: "$1,000", Tier2000: "$2,000" };
const M3_11 = ["ADAUSDT", "AVAXUSDT", "DOGEUSDT", "DOTUSDT", "LINKUSDT", "NEARUSDT", "SOLUSDT", "SUIUSDT", "UNIUSDT", "XLMUSDT", "XRPUSDT"];
const M5_17 = M3_11.concat(["AAVEUSDT", "LTCUSDT", "INJUSDT", "HBARUSDT", "APTUSDT", "OPUSDT"]);
const U18 = M3_11.concat(["PENDLEUSDT", "EDENUSDT", "ENAUSDT", "STRKUSDT", "1000PEPEUSDT", "AAVEUSDT", "ALGOUSDT"]);
const FALLBACK_UNIV = {
  M3Ref: M3_11, M3CycleV2: M3_11, M3TargetV3: M3_11, M3Target01: M3_11,
  M5HeavyRef: M5_17, M5HeavyCycleV2: M5_17, M5HeavyTargetV3: M5_17, M5HeavyTarget01: M5_17,
  M4Ref: U18, M4FortressV3: U18, M4TargetV3: U18, M4TargetV4: U18, M4Target01: U18, M4Manual: U18,
};
function getArmMetaUi(st, arm) {
  const m = st && Array.isArray(st.arms_meta) && st.arms_meta.find((x) => x.arm === arm);
  if (m) {
    return {
      code: m.short || arm, fam: arm.slice(0, 2), univ: m.universe_name || "-",
      variant: m.arm_badge || (m.cycle_variant ? m.cycle_variant : "Ref"),
      isTarget: Boolean(m.is_target || arm.includes("Target")),
      isTarget01: Boolean(m.is_target01 || arm.includes("Target01")),
      usesSS: Boolean(m.uses_storm_shield || m.is_fortress || arm.includes("Fortress")),
      usesDD: Boolean(m.uses_dir_drift),
    };
  }
  if (ARM_META_UI[arm]) return ARM_META_UI[arm];
  const fam = arm.slice(0, 2), isT01 = arm.includes("Target01");
  const v = isT01 ? "Target01 (+0.10%/+0.07%)"
    : (arm === "M4TargetV4" ? "Target V4 (+3.0%/+1.0%)"
      : (arm.includes("Target") ? "Target V3 (+1.0%)"
        : (arm.includes("Fortress") ? "V3 Fortress"
          : (arm.includes("CycleV2") ? "V2+" : (arm.includes("Cycle") ? "V1+" : "Ref")))));
  return {
    code: arm.replace(/Heavy|Cycle|Fortress|Target/g, (s) => (s === "Fortress" ? "F" : "")).slice(0, 5),
    fam, univ: fam === "M4" ? "U18" : (fam === "M5" ? "M5_17" : "M3_11"),
    variant: v, isTarget: arm.includes("Target"), isTarget01: isT01, usesSS: arm.includes("Fortress"), usesDD: arm === "M4TargetV3" || arm === "M4TargetV4",
  };
}
function badgeClassForVariant(v) {
  const s = String(v || "Ref");
  if (s === "MANUAL") return "b-manual";
  if (s.includes("Target01")) return "b-t01";
  if (s === "V3 Fortress") return "b-f3";
  if (s.includes("Target V4")) return "b-tv4";
  if (s.includes("Target V3")) return "b-tv3";
  if (s === "V2+") return "b-v2";
  if (s === "V1+") return "b-v1";
  return "b-ref";
}
const byId = (id) => document.getElementById(id);
const onEvt = (id, ev, fn) => { const el = byId(id); if (el) el.addEventListener(ev, fn); };
const esc = (s) => String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const clsNum = (v) => (Number(v || 0) > 0 ? "pos" : (Number(v || 0) < 0 ? "neg" : ""));
function fmtUsd(v, sign = false, dec = 4) {
  if (v == null || !isFinite(Number(v))) return "-";
  const n = Number(v), pf = sign && n > 0 ? "+" : (n < 0 ? "-" : "");
  return pf + "$" + Math.abs(n).toFixed(dec);
}
function fmtNum(v, d = 2, sign = false) {
  if (v == null || !isFinite(Number(v))) return "-";
  const n = Number(v);
  return ((sign && n > 0) ? "+" : "") + n.toFixed(d);
}
function fmtPx(v) {
  if (v == null || !isFinite(Number(v))) return "-";
  const n = Number(v), a = Math.abs(n);
  return n.toFixed(a >= 1000 ? 2 : a >= 10 ? 3 : a >= 1 ? 4 : a >= 0.05 ? 5 : 6);
}
function fmtHms(secs) {
  if (secs == null || !isFinite(Number(secs))) return "-";
  const t = Math.max(0, Math.floor(Number(secs))), p = (n) => (n < 10 ? "0" : "") + n;
  return `${p(Math.floor(t / 3600))}h ${p(Math.floor((t % 3600) / 60))}m ${p(t % 60)}s`;
}
function fmtDhm(hours) {
  const mins = Math.max(0, Math.round(Number(hours || 0) * 60));
  const d = Math.floor(mins / 1440), h = Math.floor((mins % 1440) / 60), m = mins % 60;
  return `${d}d ${h}h ${m}m`;
}
function upnlVsNetInfo(p) {
  const upnl = Number((p && p.upnl_usd) || 0);
  const net = Number((p && (p.realized_net_usd ?? p.net_usd)) || 0);
  if (upnl >= 0) {
    return { txt: "0.0%", cls: "pos", ratio: 0, title: "Sin perdida flotante (uPnL >= $0)", sub: "Sin drawdown flotante (uPnL >= $0)" };
  }
  const absU = Math.abs(upnl);
  if (net <= 0) {
    return { txt: "NET<=0", cls: "neg", ratio: Infinity, title: `|uPnL| ${fmtUsd(absU, false, 2)} con Neto Realizado <= $0 (${fmtUsd(net, true, 2)})`, sub: `|uPnL| ${fmtUsd(absU, false, 2)} / Net ${fmtUsd(net, true, 2)}` };
  }
  const pct = (absU / net) * 100;
  const cls = pct <= 15 ? "pos" : (pct <= 35 ? "warn" : "neg");
  const txt = pct >= 1000 ? ">999%" : `${pct.toFixed(1)}%`;
  return { txt, cls, ratio: pct, title: `|uPnL| ${fmtUsd(absU, false, 2)} / Neto ${fmtUsd(net, true, 2)} = ${pct.toFixed(1)}%`, sub: `|uPnL| ${fmtUsd(absU, false, 2)} / Net ${fmtUsd(net, true, 2)}` };
}
function fmtChile(tsNs) {
  if (!tsNs) return "-";
  try {
    return new Intl.DateTimeFormat("es-CL", { timeZone: "America/Santiago", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false }).format(new Date(Number(tsNs) / 1e6));
  } catch (e) { return new Date(Number(tsNs) / 1e6).toISOString().slice(5, 19); }
}
const fmtBytes = (b) => { const n = Number(b || 0); return n >= 1048576 ? (n / 1048576).toFixed(2) + " MiB" : n >= 1024 ? (n / 1024).toFixed(1) + " KiB" : n + " B"; };
const getUniverse = (st, arm) => (st && st.universes && Array.isArray(st.universes[arm]) && st.universes[arm].length) ? st.universes[arm] : (FALLBACK_UNIV[arm] || M3_11);
function getActiveArms(st) {
  if (st && Array.isArray(st.active_arms) && st.active_arms.length) return st.active_arms;
  const meta = st && Array.isArray(st.arms_meta) && st.arms_meta.length ? st.arms_meta.map((a) => a.arm) : null;
  if (meta) return meta;
  if (st && Array.isArray(st.portfolios) && st.portfolios.length) {
    const present = [...new Set(st.portfolios.map((p) => p.arm))];
    const ordered = ARMS_ORDER.filter((a) => present.includes(a)).concat(present.filter((a) => !ARMS_ORDER.includes(a)));
    if (ordered.length) return ordered;
  }
  return ARMS_ORDER;
}
function getActiveTiers(st) {
  const meta = st && Array.isArray(st.tiers_meta) && st.tiers_meta.length ? st.tiers_meta.map((t) => t.tier) : null;
  return meta || (st && Array.isArray(st.active_tiers) && st.active_tiers.length ? st.active_tiers : DEFAULT_TIERS);
}
function syncArmSelect(id, st, cur) {
  const sel = byId(id);
  if (!sel) return cur;
  const arms = getActiveArms(st), metaMap = {};
  ((st && st.arms_meta) || []).forEach((a) => { metaMap[a.arm] = `${a.short || a.arm} - ${a.arm}`; });
  const html = arms.map((a) => `<option value="${esc(a)}">${esc(metaMap[a] || `${(ARM_META_UI[a] && ARM_META_UI[a].code) || a} - ${a}`)}</option>`).join("");
  if (sel.dataset.last !== html) { sel.innerHTML = html; sel.dataset.last = html; }
  const next = arms.includes(cur) ? cur : (arms[0] || "M3CycleV2");
  sel.value = next;
  return next;
}
function openMatrixWindow() {
  const w = (window.screen && screen.availWidth) || 1920, h = (window.screen && screen.availHeight) || 1080;
  let win = null;
  try { win = window.open("/matrix", "vortex_matrix", "popup=yes,width=" + w + ",height=" + h + ",left=0,top=0"); } catch (e) {}
  if (!win) { try { win = window.open("/matrix", "_blank"); } catch (e) {} }
  if (win && win.focus) { try { win.focus(); } catch (e) {} }
}
function syncTierSelect(id, st, cur) {
  const sel = byId(id);
  if (!sel) return cur;
  const tiers = getActiveTiers(st), metaMap = {};
  ((st && st.tiers_meta) || []).forEach((t) => { metaMap[t.tier] = t.label; });
  const html = tiers.map((t) => `<option value="${esc(t)}">${esc(metaMap[t] || TIER_LBL[t] || t)} (${esc(t)})</option>`).join("");
  if (sel.dataset.last !== html) { sel.innerHTML = html; sel.dataset.last = html; }
  const next = tiers.includes(cur) ? cur : (tiers[0] || "Tier100");
  sel.value = next;
  return next;
}
function syncSelectOpts(id, values, emptyLabel, preferred) {
  const sel = byId(id);
  if (!sel) return "";
  const cur = preferred !== undefined ? preferred : sel.value;
  const opts = emptyLabel !== null ? [`<option value="">${esc(emptyLabel)}</option>`] : [];
  values.forEach((v) => opts.push(`<option value="${esc(v)}">${esc(v)}</option>`));
  const html = opts.join("");
  if (sel.dataset.last !== html) { sel.innerHTML = html; sel.dataset.last = html; }
  sel.value = values.includes(cur) ? cur : (emptyLabel !== null ? "" : (values[0] || ""));
  return sel.value;
}
function cycStateBadge(st) {
  const s = String(st || "LOCKED_24H");
  const c = s === "MANUAL" ? "b-manual" : (s === "TARGET_ARMED" ? "b-tv3" : (s === "WATCHING" ? "b-info" : (s === "N/A (Ref)" ? "b-cyc" : "b-lock")));
  return `<span class="badge ${c}">${esc(s)}</span>`;
}
function normPort(p) {
  const w0 = Number(p.w0_usd || TIER_W0[p.tier] || 100), al = Number(p.active_longs ?? p.active_long ?? 0), as = Number(p.active_shorts ?? p.active_short ?? 0);
  const eMtm = Number(p.e_total_mtm_usd ?? p.equity_mtm_usd ?? w0), opW = Number(p.op_wallet_usd ?? p.wallet_usd ?? w0), wOp = Number(p.w_op_usd ?? opW);
  const cv = String(p.cycle_variant ?? (p.cycle_flush && p.cycle_flush.variant) ?? "");
  const isTgt = Boolean(p.is_target || (p.arm && String(p.arm).includes("Target")) || cv.includes("Target"));
  const tbps = Number(p.target_bps ?? (p.cycle_flush && p.cycle_flush.target_bps) ?? 0);
  const tpct = Number(p.target_pct ?? (tbps > 0 ? tbps / 100 : 0));
  const gUsd = Number(p.cycle_op_gain_usd ?? (p.cycle_op_gain_e8 != null ? p.cycle_op_gain_e8 / 1e8 : 0));
  const ldUsd = Number(p.liq_debt_usd ?? (p.liq_debt_e8 != null ? p.liq_debt_e8 / 1e8 : 0));
  const dpUsd = Number(p.debt_paid_usd ?? (p.debt_paid_e8 != null ? p.debt_paid_e8 / 1e8 : 0));
  const isTgt01 = Boolean(p.is_target01 || (p.arm && String(p.arm).includes("Target01")));
  const mrUsd = Number(p.manual_reserve_usd ?? (p.manual_reserve_e8 != null ? p.manual_reserve_e8 / 1e8 : 0));
  return {
    ...p, w0_usd: w0, w_op_usd: wOp, op_wallet_usd: opW, e_total_mtm_usd: eMtm,
    e_mtm_pct_w0: Number(p.e_mtm_pct_w0 ?? p.mtm_pct ?? ((eMtm - w0) / Math.max(w0, 1)) * 100),
    realized_net_usd: Number(p.realized_net_usd ?? p.net_usd ?? 0), liquidations: Number(p.liquidations ?? p.liquidations_count ?? 0),
    active_longs: al, active_shorts: as, active_slots: Number(p.active_slots ?? (al + as)),
    upnl_pct_cap: p.upnl_pct_cap != null ? Number(p.upnl_pct_cap) : (wOp > 0 ? (Number(p.upnl_usd || 0) / wOp) * 100 : 0),
    b_mid_usd: Number(p.b_mid_usd ?? (p.b_mid_e8 != null ? p.b_mid_e8 / 1e8 : wOp * 0.0175)),
    b_max_usd: Number(p.b_max_usd ?? (p.b_max_e8 != null ? p.b_max_e8 / 1e8 : wOp * 0.035)),
    min_sweep_lot_usd: Number(p.min_sweep_lot_usd ?? (p.min_sweep_lot_e8 != null ? p.min_sweep_lot_e8 / 1e8 : w0 * 0.01)),
    cycle_variant: cv, cycle_state: String(p.cycle_state || (cv ? (isTgt ? "TARGET_ARMED" : "LOCKED_24H") : "N/A (Ref)")),
    cycle_elapsed_h: Number(p.cycle_elapsed_h || 0), cycle_op_gain_usd: gUsd, liq_debt_usd: ldUsd, debt_paid_usd: dpUsd,
    babies_spared: Number(p.babies_spared || 0), g_min_usd: Number(p.g_min_usd || 0),
    red_positions_count: Number(p.red_positions_count || 0), red_close_cost_usd: Number(p.red_close_cost_usd || 0),
    ratio_pct: Number(p.ratio_pct || 0), theta_pct: Number(p.theta_pct || 0),
    cycles_completed: Number(p.cycles_completed || 0), limbo_hours: Number(p.limbo_hours || 0), vetoes: p.vetoes || {},
    vol_cap_vetoes: Number(p.vol_cap_vetoes ?? (p.vetoes && p.vetoes.vol_cap) ?? 0),
    storm_shield_vetoes: Number(p.storm_shield_vetoes ?? (p.vetoes && p.vetoes.storm_shield) ?? 0),
    dir_drift_vetoes: Number(p.dir_drift_vetoes ?? (p.vetoes && p.vetoes.dir_drift) ?? 0),
    target_bps: tbps, target_pct: tpct, cycle_start_w_op_usd: Number(p.cycle_start_w_op_usd ?? wOp),
    realizable_equity_usd: Number(p.realizable_equity_usd ?? (opW + Number(p.upnl_usd || 0))),
    vault_swept_usd: Number(p.vault_swept_usd ?? 0), closed_positions: Number(p.closed_positions ?? p.red_positions_count ?? 0),
    manual_reserve_usd: mrUsd, manual_win_mod5: Number(p.manual_win_mod5 || 0),
    is_fortress: Boolean(p.is_fortress), is_target: isTgt, is_target01: isTgt01,
    uses_storm_shield: Boolean(p.uses_storm_shield || p.is_fortress), uses_dir_drift: Boolean(p.uses_dir_drift),
    arm_badge: String(p.arm_badge || (ARM_META_UI[p.arm] && ARM_META_UI[p.arm].variant) || (cv ? cv : "Ref")),
  };
}
function normPos(p, wOpUsd, manualResUsd) {
  const e = Number(p.entry_px || 0), m = Number(p.mark_px || 0), d = p.side === "Long" ? 1 : -1;
  const pctPx = p.upnl_pct_price != null ? Number(p.upnl_pct_price) : (e > 0 ? ((m - e) / e) * 100 * d : 0);
  const roi5 = p.upnl_roi_5x_pct != null ? Number(p.upnl_roi_5x_pct) : (Number(p.margin_usd || 0) > 0 ? (Number(p.upnl_usd || 0) / Number(p.margin_usd)) * 100 : pctPx * 5);
  const wOp = Number(p.w_op_usd ?? wOpUsd ?? TIER_W0[p.tier] ?? 100);
  const pctCap = p.upnl_pct_cap != null ? Number(p.upnl_pct_cap) : (wOp > 0 ? (Number(p.upnl_usd || 0) / wOp) * 100 : 0);
  const mrUsd = Number(p.manual_reserve_usd ?? manualResUsd ?? 0);
  const ccUsd = p.close_cost_taker_usd != null ? Number(p.close_cost_taker_usd) : (p.close_cost_taker_e8 != null ? Number(p.close_cost_taker_e8) / 1e8 : Math.max(0, -Number(p.upnl_usd || 0)));
  const rCov = p.reserve_covered != null ? Boolean(p.reserve_covered) : (ccUsd <= mrUsd);
  const rShort = p.reserve_shortfall_usd != null ? Number(p.reserve_shortfall_usd) : (p.reserve_shortfall_e8 != null ? Number(p.reserve_shortfall_e8) / 1e8 : Math.max(0, ccUsd - mrUsd));
  return {
    ...p, w_op_usd: wOp, upnl_pct_cap: pctCap, upnl_pct_price: pctPx, upnl_roi_5x_pct: roi5,
    age_secs: Number(p.age_secs ?? p.hold_secs ?? 0),
    manual_reserve_usd: mrUsd, close_cost_taker_usd: ccUsd, reserve_covered: rCov, reserve_shortfall_usd: rShort,
  };
}
function normTrade(raw) {
  const r = raw.record || raw, f = raw.forensics || raw, mk = raw.markouts || raw, e8 = 1e8;
  const u = (uk, ek) => (r[uk] != null ? Number(r[uk]) : Number(r[ek] || 0) / e8);
  const px = (pk, ek) => (r[pk] != null ? Number(r[pk]) : Number(r[ek] || 0) / e8);
  const fill = Number(raw.fill_ratio ?? f.fill_ratio ?? 1), feeTot = raw.fees_usd != null ? Number(raw.fees_usd) : u("fees_usd", "fees_e8");
  return {
    ts_ns: Number(raw.ts_ns ?? r.ts_ns ?? 0), symbol: r.symbol || raw.symbol || "-", side: r.side || raw.side || "-",
    entry_px: px("entry_px", "entry_px_e8"), exit_px: px("exit_px", "exit_px_e8"),
    hold_secs: Number(raw.hold_secs ?? r.hold_secs ?? (f.hold_ns ? f.hold_ns / 1e9 : 0)),
    fill_ratio: fill, is_stub: Boolean(raw.is_stub ?? raw.is_stub_fill ?? f.is_stub_fill ?? (fill < 0.15)),
    gross_usd: raw.gross_usd != null ? Number(raw.gross_usd) : u("gross_usd", "gross_e8"),
    fee_in_usd: raw.fee_in_usd != null ? Number(raw.fee_in_usd) : (f.fee_in_e8 != null ? Number(f.fee_in_e8) / e8 : feeTot * 0.5),
    fee_out_usd: raw.fee_out_usd != null ? Number(raw.fee_out_usd) : (f.fee_out_e8 != null ? Number(f.fee_out_e8) / e8 : feeTot * 0.5),
    funding_usd: raw.funding_usd != null ? Number(raw.funding_usd) : u("funding_usd", "funding_e8"),
    net_usd: raw.net_usd != null ? Number(raw.net_usd) : u("net_usd", "net_e8"),
    net_bps: Number(raw.net_bps ?? r.net_bps ?? 0), mfe_bps: Number(raw.mfe_bps ?? f.mfe_bps ?? 0), mae_bps: Number(raw.mae_bps ?? f.mae_bps ?? 0),
    mo1s: raw.markout_1s_bps ?? mk.markout_1s_bps ?? null, mo5s: raw.markout_5s_bps ?? mk.markout_5s_bps ?? null,
    mo15s: raw.markout_15s_bps ?? mk.markout_15s_bps ?? null, mo60s: raw.markout_60s_bps ?? mk.markout_60s_bps ?? null,
    exit_reason: r.exit_reason || raw.exit_reason || "-", prune_rule: raw.prune_rule || (raw.treasury && raw.treasury.prune_rule) || "None",
    drift_e8: Number(raw.drift_e8 ?? r.drift_e8 ?? 0),
    queue_wait_ms: raw.queue_wait_ms ?? null, l1_ratio_at_fill: raw.l1_ratio_at_fill ?? null,
    vetoes_caused_while_open: raw.vetoes_caused_while_open ?? null, tp_clamped_16: raw.tp_clamped_16 ?? null,
    age_at_max_mae_s: raw.age_at_max_mae_s ?? null,
    exit_tfi_10s: raw.exit_tfi_10s ?? null, exit_sigma_15m_bps: raw.exit_sigma_15m_bps ?? null,
    exit_er_5m: raw.exit_er_5m ?? null, exit_opp_l5_e8: raw.exit_opp_l5_e8 ?? null,
    exit_queue_wait_ms: raw.exit_queue_wait_ms ?? null,
  };
}
function renderOpenRows(open, selSym, clickFn, withMae) {
  const cols = withMae ? 17 : 16;
  if (!open.length) return `<tr><td colspan="${cols}" class="l mut">Sin posiciones abiertas para este filtro.</td></tr>`;
  return open.map((p) => {
    const sel = selSym && p.symbol === selSym ? "row-sel" : "";
    const rc = p.dist_liq_pct != null && p.dist_liq_pct < 5 ? "row-danger" : (p.age_secs > 300 ? "row-zombie" : "");
    const clk = clickFn ? `class="clickable ${sel} ${rc}" onclick="${clickFn}('${esc(p.symbol)}')"` : `class="${rc}"`;
    let act = "-";
    if (isManualArm(p.arm)) {
      const cc = Number(p.close_cost_taker_usd || 0), mr = Number(p.manual_reserve_usd || 0), sf = Number(p.reserve_shortfall_usd || 0);
      if (!p.reserve_covered) {
        act = `<button type="button" class="btn-manual" disabled title="Falta ${fmtUsd(sf, false, 2)} en F1/5">Cerrar (Falta ${fmtUsd(sf, false, 2)})</button>`;
      } else if (cc > 1e-9) {
        act = `<span class="badge b-cov">CUBIERTO F1/5</span> <button type="button" class="btn-manual" onclick="manualClosePos('${esc(p.arm)}','${esc(p.tier)}','${esc(p.symbol)}','${esc(p.side)}',event,${cc.toFixed(4)},${mr.toFixed(4)})">Cerrar</button>`;
      } else {
        act = `<button type="button" class="btn-manual" onclick="manualClosePos('${esc(p.arm)}','${esc(p.tier)}','${esc(p.symbol)}','${esc(p.side)}',event,0,${mr.toFixed(4)})">Cerrar</button>`;
      }
    }
    return `<tr ${clk}><th scope="row">${esc(p.symbol)}</th><td class="l"><span class="${p.side === "Long" ? "b-long" : "b-short"}">${esc(p.side)}</span></td>`
      + `<td>${fmtNum(p.qty, 4)}</td><td>${fmtPx(p.entry_px)}</td><td>${fmtPx(p.mark_px)}</td><td>${fmtPx(p.tp_px)}</td><td>${fmtPx(p.liq_px)}</td>`
      + `<td class="${p.dist_liq_pct != null && p.dist_liq_pct < 5 ? "neg" : "pos"}">${p.dist_liq_pct != null ? fmtNum(p.dist_liq_pct, 2, true) + "%" : "-"}</td>`
      + `<td class="${clsNum(p.upnl_usd)}">${fmtUsd(p.upnl_usd, true)}</td><td class="${clsNum(p.upnl_pct_cap)}">${fmtNum(p.upnl_pct_cap, 2, true)}%</td><td class="${clsNum(p.upnl_pct_price)}">${fmtNum(p.upnl_pct_price, 2, true)}%</td>`
      + `<td class="${clsNum(p.upnl_roi_5x_pct)}">${fmtNum(p.upnl_roi_5x_pct, 2, true)}%</td><td>${fmtNum((p.fill_ratio ?? 1) * 100, 1)}%</td>`
      + `${withMae ? `<td>${fmtNum(p.mae_bps, 1)}</td>` : ""}<td>${fmtHms(p.age_secs)}</td><td class="l">${esc(p.prune_state || "Normal")}</td><td class="l">${act}</td></tr>`;
  }).join("");
}
async function fetchVaultTrades(arm, tier, optsOrLimit, offsetArg, symArg) {
  const o = (optsOrLimit && typeof optsOrLimit === "object") ? optsOrLimit : { limit: optsOrLimit, offset: offsetArg, symbol: symArg };
  const sortBy = String(o.sort_by || "ts"), sortDir = String(o.sort_dir || "desc");
  const qs = new URLSearchParams({ tier: String(tier || "Tier100"), limit: String(o.limit ?? 100), offset: String(o.offset ?? 0), sort_by: sortBy, sort_dir: sortDir });
  for (const k of ["symbol", "side", "reason", "pnl", "stub"]) if (o[k]) qs.set(k, String(o[k]));
  const r = await fetch(`/api/vault/${encodeURIComponent(arm)}/trades?${qs.toString()}`, { cache: "no-store" });
  if (!r.ok) return null;
  const d = await r.json(), items = (d.items || d.trades || []).map(normTrade);
  const fTot = Number(d.filtered_total ?? d.total ?? d.total_matched ?? items.length), uTot = Number(d.unfiltered_total ?? fTot);
  return { total: fTot, filtered_total: fTot, unfiltered_total: uTot, sort_by: String(d.sort_by || sortBy), sort_dir: String(d.sort_dir || sortDir), available_symbols: Array.isArray(d.available_symbols) ? d.available_symbols : null, available_reasons: Array.isArray(d.available_reasons) ? d.available_reasons : null, items };
}
function updatePagerUi(rangeId, infoId, prevId, nextId, off, size, filteredTotal, count, unfilteredTotal) {
  const pg = Math.floor(off / size) + 1, totPg = Math.max(1, Math.ceil(filteredTotal / size)), totAll = unfilteredTotal != null ? Number(unfilteredTotal) : Number(filteredTotal);
  byId(rangeId).textContent = count ? `Mostrando ${off + 1}\u2013${off + count} de ${filteredTotal} filtrados (de ${totAll} totales)` : `Mostrando 0 de ${filteredTotal} filtrados (de ${totAll} totales)`;
  byId(infoId).textContent = `Pagina ${pg} / ${totPg}`;
  byId(prevId).disabled = off <= 0;
  byId(nextId).disabled = off + size >= filteredTotal;
}
function syncSortHeaders(theadSelector, sortBy, sortDir) {
  const row = document.querySelector(theadSelector);
  if (!row) return;
  row.querySelectorAll("th[data-sort]").forEach((th) => {
    const on = th.dataset.sort === sortBy;
    th.setAttribute("aria-sort", on ? (sortDir === "asc" ? "ascending" : "descending") : "none");
    const ind = th.querySelector(".sort-ind");
    if (ind) ind.textContent = on ? (sortDir === "asc" ? "\u25b2" : "\u25bc") : "\u21c5";
  });
}
function nextSortState(curBy, curDir, clickedBy) {
  return clickedBy === curBy ? { sortBy: curBy, sortDir: curDir === "desc" ? "asc" : "desc" }
    : { sortBy: clickedBy, sortDir: (clickedBy === "symbol" || clickedBy === "side" || clickedBy === "reason") ? "asc" : "desc" };
}
function renderTopbarCommon(d) {
  const st = String(d.status || "WAITING").toUpperCase(), sb = byId("stBadge");
  if (sb) { sb.className = "badge " + (st === "RUNNING" || st === "PULSE" ? "b-ok" : (st === "EOF" || st === "FINAL_SUMMARY" ? "b-info" : (st === "WAITING" ? "b-warn" : "b-bad"))); sb.textContent = st; }
  const dr = Number(d.global_max_abs_drift_e8 || 0), db = byId("driftBadge");
  if (db) { db.className = "badge " + (dr === 0 ? "b-ok" : "b-bad"); db.textContent = "DRIFT_E8: " + dr; }
  const vb = byId("verBanner");
  if (vb) vb.textContent = `VORTEX-ALFA-4.3 | M_cum=${d.m_cum ?? d.m_cum_ref ?? 342} | t_crit=${Number(d.t_crit ?? d.t_crit_ref ?? 4.1793).toFixed(4)}`;
  const ml = byId("metaLine");
  if (ml) ml.textContent = `pulse #${d.pulse_seq ?? d.pulses ?? 0} | ${d.utc_now || "-"} | Eventos: ${Number(d.events_processed || 0).toLocaleString("en-US")} | Run: ${d.run_id || "-"} | ${d.classification || "DIAGNOSTIC_ABLATION_ONLY"}`;
  const el = Math.max(0, Number(d.elapsed_h || 0)), tgt = Math.max(1, Number(d.target_h || 168)), rem = Math.max(0, tgt - el), pct = Math.max(0, Math.min(100, (el / tgt) * 100)), pulses = Number(d.pulses ?? d.pulse_seq ?? 0);
  let msTxt = `LOCKED_24H (faltan ${Math.max(0, 24 - el).toFixed(2)}h para ciclos)`, msCls = "b-warn";
  if (st === "EOF" || st === "FINAL_SUMMARY" || el >= tgt) { msTxt = "COMPLETADO (EOF)"; msCls = "b-info"; }
  else if (el < 24) { msTxt = `LOCKED_24H (faltan ${(24 - el).toFixed(2)}h para ciclos)`; msCls = "b-warn"; }
  else if (el < 49) { msTxt = "RAMPA CYCLE-V2 ACTIVA (10% -> 35% + V3 Fortress)"; msCls = "b-ok"; }
  else { msTxt = "TECHO 35% CYCLE-V2 / V3 FORTRESS"; msCls = "b-cyc"; }
  const mb = byId("timeMilestone");
  if (mb) { mb.className = `badge ${msCls}`; mb.textContent = msTxt; }
  const tbTxt = byId("timeBarTxt");
  if (tbTxt) tbTxt.textContent = `${el.toFixed(2)}h / ${tgt.toFixed(1)}h (${pct.toFixed(2)}%) | ${fmtDhm(el)} | Restan ${rem.toFixed(2)}h (${fmtDhm(rem)}) | Pulsos: ${pulses}`;
  const tbFill = byId("timeBarFill");
  if (tbFill) tbFill.style.width = `${pct.toFixed(2)}%`;
  const tbTrack = byId("timeBarTrack");
  if (tbTrack) { tbTrack.setAttribute("aria-valuemax", String(tgt)); tbTrack.setAttribute("aria-valuenow", el.toFixed(2)); tbTrack.setAttribute("aria-valuetext", `${el.toFixed(2)}h de ${tgt.toFixed(1)}h (${pct.toFixed(2)}%)`); }
}
async function copyAuditText() {
  const btn = byId("btnAudit");
  if (btn) btn.textContent = "Generando...";
  try {
    const r = await fetch("/api/audit?format=text", { cache: "no-store" });
    if (!r.ok) throw new Error("HTTP " + r.status);
    const txt = await r.text();
    if (byId("auditPre")) byId("auditPre").textContent = txt;
    let ok = false;
    if (navigator.clipboard && window.isSecureContext) { try { await navigator.clipboard.writeText(txt); ok = true; } catch (e) {} }
    if (!ok) {
      const ta = document.createElement("textarea"); ta.value = txt; ta.style.cssText = "position:fixed;left:-9999px";
      document.body.appendChild(ta); ta.focus(); ta.select();
      try { ok = document.execCommand("copy"); } catch (e) {}
      document.body.removeChild(ta);
    }
    if (btn) {
      btn.className = ok ? "btn-ok" : "btn-primary"; btn.textContent = ok ? "Auditoria Copiada" : "Ver reporte abajo";
      if (!ok && byId("auditBox")) byId("auditBox").hidden = false;
      setTimeout(() => { btn.className = "btn-primary"; btn.textContent = "Copiar Auditoria"; }, 2400);
    }
  } catch (err) { if (btn) { btn.textContent = "Error: " + err.message; setTimeout(() => { btn.textContent = "Copiar Auditoria"; }, 2400); } }
}
async function toggleAuditBox() {
  const box = byId("auditBox");
  if (!box) return;
  box.hidden = !box.hidden;
  if (!box.hidden && byId("auditPre")) {
    byId("auditPre").textContent = "Cargando reporte...";
    try { byId("auditPre").textContent = await (await fetch("/api/audit?format=text", { cache: "no-store" })).text(); }
    catch (e) { byId("auditPre").textContent = "Error: " + e; }
  }
}
function renderServerHealthHtml(sh, fh, d) {
  if (!sh || !Object.keys(sh).length) return '<div class="mut">Sin telemetria de host disponible.</div>';
  const sv = Object.entries(sh.services || {}).map(([k, v]) => `<span class="badge ${v && v.state === "active" ? "b-ok" : "b-warn"}">${esc(k)}: ${esc((v && v.state) || "?")} (${esc((v && v.mem_mib) || 0)} MiB)</span>`).join("");
  const ram = sh.host_ram_avail_mb != null ? `RAM libre: ${sh.host_ram_avail_mb}/${sh.host_ram_total_mb || 0} MB` : "";
  const dsk = sh.disk_free_gb != null ? `Disco libre: ${sh.disk_free_gb}/${sh.disk_total_gb || 0} GB (${sh.disk_used_pct || 0}%)` : "";
  const fhLine = fh && fh.events_count != null ? `<div class="sub">Feeder: status=${esc(fh.last_status || "-")} | last_ts_ns=${esc(fh.last_ts_ns || 0)} (${esc(fh.last_utc || "-")}) | reconnects=${esc(fh.reconnects_count ?? 0)} | events=${esc(fh.events_count ?? 0)}</div>` : "";
  const src = d || {}, rss = src.rss_kib || {}, bg = src.bg01_1t || src.bg01_events || {}, fbb = src.flight_bb || {};
  const bPlus = bg.plus_b ?? bg.plus20 ?? 0, bMin = bg.minus_a ?? bg.minus10 ?? 0, bTo = bg.timeout ?? 0;
  const v43Line = `<div class="sub">V4.3 Telemetria: L5_BV01=${esc(src.l5_bv01_present ?? 0)}/${esc(src.l5_bv01_total ?? 0)} | RSS eng=${esc(rss.engine_rss_kib ?? fh?.engine_rss_kib ?? 0)} KiB / feed=${esc(rss.feeder_rss_kib ?? fh?.feeder_rss_kib ?? 0)} KiB | BG01_1T=${esc(bg.total ?? 0)} (+B=${esc(bPlus)}/-A=${esc(bMin)}/to=${esc(bTo)}|stop10=${esc(bg.stop10_hit_count ?? 0)}) | flight_bb(fast500=${esc(fbb.fast_dd_500bp ?? 0)},near10=${esc(fbb.near_liq_10pct ?? 0)},liq=${esc(fbb.isolated_liquidation ?? 0)})</div>`;
  const wrn = (sh.warnings || []).slice(-3).map((x) => `<div class="warn">${esc(x)}</div>`).join("");
  return `<div style="display:flex;flex-wrap:wrap;gap:6px;margin-bottom:8px">${sv}</div><div class="sub">${esc([ram, dsk].filter(Boolean).join(" | "))}</div>${fhLine}${v43Line}${wrn}`;
}
function isManualArm(arm) {
  const a = String(arm || "");
  return a === "M4_Manual" || a === "M4Manual";
}
async function postManualCmd(url, body, msg) {
  if (!window.confirm(msg)) return;
  const bar = byId("manualStatusMsg");
  if (bar) { bar.className = "badge b-info"; bar.textContent = "Enviando comando manual..."; }
  try {
    const r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const data = await r.json().catch(() => ({}));
    if (bar) {
      bar.className = "badge " + (r.ok ? "b-ok" : "b-bad");
      bar.textContent = r.ok ? `ACK cmd_id=${data.cmd_id || "?"}` : `Error HTTP ${r.status}: ${data.detail || data.error || "?"}`;
    }
    setTimeout(() => { if (typeof refreshStatus === "function") refreshStatus(); else if (typeof refreshMatrix === "function") refreshMatrix(); }, 1500);
  } catch (e) { if (bar) { bar.className = "badge b-bad"; bar.textContent = "Error red manual: " + String(e); } }
}
function manualClosePos(arm, tier, symbol, side, ev, lossUsd, mrUsd) {
  if (ev && ev.stopPropagation) ev.stopPropagation();
  if (!isManualArm(arm)) return;
  const l = Number(lossUsd || 0), m = Number(mrUsd || 0);
  const fNote = l > 0 ? `\nReembolso F1/5: +${fmtUsd(l, false, 4)} (Saldo F1/5: ${fmtUsd(m, false, 4)} -> ${fmtUsd(Math.max(0, m - l), false, 4)})` : "";
  return postManualCmd("/api/manual/close-position", { arm: "M4Manual", tier, symbol, side }, `Confirmar cierre 1-a-1 M4Manual (${tier})?\n${symbol} ${side} (Cooldown 30m)${fNote}`);
}
function manualCloseCycle(arm, tier, ev) {
  if (ev && ev.stopPropagation) ev.stopPropagation();
  if (!isManualArm(arm)) return;
  return postManualCmd("/api/manual/close-cycle", { arm: "M4Manual", tier }, `Confirmar cierre total de ciclo M4Manual (${tier})?\nLiquida 100% abiertas + NET_50_50.`);
}
"""
