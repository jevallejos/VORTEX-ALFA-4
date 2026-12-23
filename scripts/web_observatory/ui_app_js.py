"""Vanilla JS state controller for the V4.3 5-tab Cycle-Flush & Fortress V3 observatory and JS exports."""

from __future__ import annotations

from .ui_common_js import COMMON_JS
from .ui_legacy_js import LEGACY_JS

APP_JS: str = r"""
const ST = { tier: "Tier100", arm: "M3CycleV2", tab: "tab1", kSym: "", kIv: "5m", evType: "", trSym: "", trSide: "", trReason: "", trPnl: "", trStub: "", trSortBy: "ts", trSortDir: "desc", trSize: 50, trOff: 0, trTotal: 0, trUnfiltered: 0, auto: true, status: null, audit: null, klines: null, fifo: null };
const DIFF_SPECS = [
  ["m3_v2_minus_m3_ref", "M3V2 - M3Ref", "M3CycleV2", "M3Ref"],
  ["m3_v3_minus_m3_v2", "M3V3 - M3V2", "M3TargetV3", "M3CycleV2"],
  ["m3_v3_minus_m3_ref", "M3V3 - M3Ref", "M3TargetV3", "M3Ref"],
  ["m3_t01_minus_m3_ref", "M3T1 - M3Ref", "M3Target01", "M3Ref"],
  ["m3_t01_minus_m3_v3", "M3T1 - M3V3", "M3Target01", "M3TargetV3"],
  ["m5_heavy_v2_minus_m5_heavy_ref", "M5V2 - M5Ref", "M5HeavyCycleV2", "M5HeavyRef"],
  ["m5_heavy_v3_minus_m5_heavy_v2", "M5V3 - M5V2", "M5HeavyTargetV3", "M5HeavyCycleV2"],
  ["m5_heavy_v3_minus_m5_heavy_ref", "M5V3 - M5Ref", "M5HeavyTargetV3", "M5HeavyRef"],
  ["m5_heavy_t01_minus_m5_heavy_ref", "M5T1 - M5Ref", "M5HeavyTarget01", "M5HeavyRef"],
  ["m5_heavy_t01_minus_m5_heavy_v3", "M5T1 - M5V3", "M5HeavyTarget01", "M5HeavyTargetV3"],
  ["m5_heavy_v2_minus_m3_v2", "M5V2 - M3V2", "M5HeavyCycleV2", "M3CycleV2"],
  ["m5_heavy_v3_minus_m3_v3", "M5V3 - M3V3", "M5HeavyTargetV3", "M3TargetV3"],
  ["m5_heavy_ref_minus_m3_ref", "M5Ref - M3Ref", "M5HeavyRef", "M3Ref"],
  ["m4_fortress_v3_minus_m4_ref", "M4FortressV3 - M4Ref", "M4FortressV3", "M4Ref"],
  ["m4_v3_minus_m4_fortress_v3", "M4V3 - M4FortressV3", "M4TargetV3", "M4FortressV3"],
  ["m4_v3_minus_m4_ref", "M4V3 - M4Ref", "M4TargetV3", "M4Ref"],
  ["m4_v4_minus_m4_fortress_v3", "M4V4 - M4FortressV3", "M4TargetV4", "M4FortressV3"],
  ["m4_v4_minus_m4_v3", "M4V4 - M4V3", "M4TargetV4", "M4TargetV3"],
  ["m4_v4_minus_m4_ref", "M4V4 - M4Ref", "M4TargetV4", "M4Ref"],
  ["m4_t01_minus_m4_ref", "M4T1 - M4Ref", "M4Target01", "M4Ref"],
  ["m4_t01_minus_m4_v3", "M4T1 - M4V3", "M4Target01", "M4TargetV3"],
  ["m4_ref_minus_m3_ref", "M4Ref - M3Ref", "M4Ref", "M3Ref"],
  ["m4_fortress_v3_minus_m3_v2", "M4FortressV3 - M3V2", "M4FortressV3", "M3CycleV2"],
  ["m4_manual_minus_m4_ref", "M4Manual - M4Ref", "M4Manual", "M4Ref"],
  ["m4_manual_minus_m4_fortress_v3", "M4Manual - M4FortressV3", "M4Manual", "M4FortressV3"],
];
function computeDifferentials(d, tier) {
  const activeSet = new Set(getActiveArms(d));
  const raw = (d.differentials || []).filter((x) => x.tier === tier), byArm = {};
  (d.portfolios || []).filter((p) => p.tier === tier).forEach((p) => { byArm[p.arm] = normPort(p); });
  const seen = new Set();
  const res = DIFF_SPECS.filter(([, , ak, bk]) => activeSet.has(ak) && activeSet.has(bk)).map(([did, lbl, ak, bk]) => {
    const a = byArm[ak], b = byArm[bk], f = raw.find((x) => x.id === did || (x.arm_a === ak && x.arm_b === bk) || String(x.pair || "").replace(/\s+/g, "") === lbl.replace(/\s+/g, ""));
    seen.add(`${ak}|${bk}`);
    const wrD = (a && b) ? Number(a.win_rate_pct || 0) - Number(b.win_rate_pct || 0) : 0;
    if (f) return { ...f, id: f.id || did, pair: lbl, d_e_mtm_usd: Number(f.d_e_mtm_usd ?? f.d_mtm_usd ?? 0), d_wr_pct: f.d_wr_pct ?? wrD };
    if (!a || !b) return { id: did, pair: lbl, d_e_mtm_usd: 0, d_net_usd: 0, d_fees_usd: 0, d_liq: 0, d_wr_pct: 0 };
    return { id: did, pair: lbl, d_e_mtm_usd: a.e_total_mtm_usd - b.e_total_mtm_usd, d_net_usd: a.realized_net_usd - b.realized_net_usd, d_fees_usd: Number(a.fees_usd || 0) - Number(b.fees_usd || 0), d_liq: a.liquidations - b.liquidations, d_wr_pct: wrD };
  });
  for (const x of raw) {
    const key = `${x.arm_a || x.pair}|${x.arm_b || ""}`;
    if (!seen.has(key)) {
      seen.add(key);
      res.push({ ...x, d_e_mtm_usd: Number(x.d_e_mtm_usd ?? x.d_mtm_usd ?? 0), d_wr_pct: Number(x.d_wr_pct ?? 0) });
    }
  }
  return res;
}
function renderTab1(d) {
  const activeArms = getActiveArms(d), activeTiers = getActiveTiers(d);
  const capTxt = `${ST.tier} (${TIER_LBL[ST.tier] || "$" + (TIER_W0[ST.tier] || 100)})`;
  const ports = (d.portfolios || []).filter((p) => p.tier === ST.tier).map(normPort).sort((a, b) => activeArms.indexOf(a.arm) - activeArms.indexOf(b.arm));
  if (byId("tab1ArmCnt")) byId("tab1ArmCnt").textContent = String(activeArms.length);
  if (byId("t1ArmCnt")) byId("t1ArmCnt").textContent = String(activeArms.length);
  if (byId("t1GoalCnt")) byId("t1GoalCnt").textContent = String(activeArms.length);
  if (byId("t1MatrixDim")) byId("t1MatrixDim").textContent = `${activeArms.length}\u00d7${activeTiers.length}`;
  byId("t1CapLbl").textContent = capTxt; byId("t1CycLbl").textContent = capTxt;
  byId("armsBody").innerHTML = ports.length ? ports.map((p) => {
    const bCls = badgeClassForVariant(p.arm_badge || (p.cycle_variant || "Ref"));
    const vb = `<span class="badge ${bCls}">${esc(p.arm_badge || (p.cycle_variant || "Ref"))}</span>`;
    const vc = Number(p.vol_cap_vetoes ?? (p.vetoes && p.vetoes.vol_cap) ?? 0), ss = Number(p.storm_shield_vetoes ?? (p.vetoes && p.vetoes.storm_shield) ?? 0), dd = Number(p.dir_drift_vetoes ?? (p.vetoes && p.vetoes.dir_drift) ?? 0), uvn = upnlVsNetInfo(p);
    return `<tr class="clickable ${p.arm === ST.arm ? "row-sel" : ""}" onclick="pickArm('${esc(p.arm)}')"><th scope="row">${esc(p.short || p.arm)} <span class="mut">${esc(p.arm)}</span></th><td class="l">${vb}</td><td>${fmtUsd(p.op_wallet_usd)}</td><td>${fmtUsd(p.vault_locked_usd)}</td><td class="${clsNum(p.upnl_usd)}">${fmtUsd(p.upnl_usd, true)} <span class="sub">(${fmtNum(p.upnl_pct_cap, 2, true)}% Cap)</span></td><td class="${clsNum(p.e_mtm_pct_w0)}">${fmtUsd(p.e_total_mtm_usd)} <span class="sub">(${fmtNum(p.e_mtm_pct_w0, 2, true)}%)</span></td><td class="${clsNum(p.realized_net_usd)}">${fmtUsd(p.realized_net_usd, true)}</td><td class="${uvn.cls}" title="${esc(uvn.title)}">${esc(uvn.txt)}</td><td>${p.trades_closed ?? 0}</td><td>${p.cycles_completed ?? 0}</td><td>${fmtNum(p.win_rate_pct, 1)}%</td><td class="${p.liquidations > 0 ? "neg" : "pos"}">${p.liquidations}</td><td>${p.active_slots} (${p.active_longs}L/${p.active_shorts}S)</td><td class="${vc > 0 ? "warn" : "mut"}">${vc}</td><td class="${ss > 0 ? "warn" : "mut"}">${ss}</td><td class="${dd > 0 ? "warn" : "mut"}">${dd}</td><td class="${(p.max_abs_drift_e8 || 0) === 0 ? "pos" : "neg"}">${p.max_abs_drift_e8 ?? 0}</td></tr>`;
  }).join("") : '<tr><td colspan="17" class="l mut">Sin datos de portafolios aun.</td></tr>';
  byId("cycleBody").innerHTML = ports.length ? ports.map((p) => {
    const c = Boolean(p.cycle_variant), t = Boolean(p.is_target), mn = Boolean(p.is_manual || isManualArm(p.arm));
    const curGainUsd = t ? (p.realizable_equity_usd - p.cycle_start_w_op_usd) : p.cycle_op_gain_usd;
    const tDec = Number(p.target_bps || 0) > 0 && Number(p.target_bps || 0) < 100 ? 2 : 1;
    const gs = c ? (t
      ? `<span class="${clsNum(curGainUsd)}">${fmtUsd(curGainUsd, true, 2)}</span> <span class="sub">/ +${fmtNum(p.target_pct || 1.0, tDec)}% (${fmtUsd(p.target_usd, false, 2)})</span>`
      : `<span class="${clsNum(p.cycle_op_gain_usd)}">${fmtUsd(p.cycle_op_gain_usd, true, 2)}</span> <span class="sub">/ ${fmtUsd(p.g_min_usd, false, 2)}</span>`) : "-";
    const ds = c ? `<span class="${p.liq_debt_usd > 0 ? "neg" : ""}">${fmtUsd(p.liq_debt_usd, false, 2)}</span> <span class="sub">/ ${fmtUsd(p.debt_paid_usd, false, 2)}</span>` : "-";
    const rs = c ? (t ? `${p.closed_positions ?? 0} cerradas` : `${p.red_positions_count} (${fmtUsd(p.red_close_cost_usd, false, 2)}) / ${p.babies_spared}`) : "-";
    const curPct = (t && p.cycle_start_w_op_usd > 0) ? ((curGainUsd / p.cycle_start_w_op_usd) * 100.0) : p.ratio_pct;
    const mr4 = fmtUsd(p.manual_reserve_usd ?? 0, false, 4);
    const f15Lbl = `<span class="b-f15">F1/5 ${mr4} (${p.manual_win_mod5 || 0}/5)</span>`;
    const rt = c ? (mn ? `${fmtTargetBps(p.target_bps || 0)} | ${f15Lbl}` : (t ? `${fmtNum(curPct, 2, true)}% / +${fmtNum(p.target_pct || 1.0, tDec)}%` : `${fmtNum(p.ratio_pct, 2)}% vs ${fmtNum(p.theta_pct, 2)}%`)) : "-";
    const manBtn = mn ? ` <button type="button" class="btn-manual" onclick="event.stopPropagation();manualCloseCycle('${esc(p.arm)}','${esc(p.tier)}',event)">Cerrar Ciclo</button>` : "";
    const vlCell = mn ? `<span class="f15-val" title="VL + F1/5">${fmtUsd(p.vault_locked_usd + (p.manual_reserve_usd ?? 0), false, 4)}</span>` : fmtUsd(p.vault_locked_usd);
    return `<tr class="clickable ${p.arm === ST.arm ? "row-sel" : ""}" onclick="pickArm('${esc(p.arm)}')"><th scope="row">${esc(p.short || p.arm)} <span class="mut">${esc(p.arm)}</span></th><td class="l">${cycStateBadge(p.cycle_state)}${manBtn}</td><td>${c ? fmtNum(p.cycle_elapsed_h, 2) + "h" : "-"}</td><td>${gs}</td><td>${ds}</td><td>${rs}</td><td>${rt}</td><td>${p.cycles_completed}</td><td>${c ? fmtNum(p.limbo_hours, 2) + "h" : "-"}</td><td>${vlCell}</td><td class="${(p.max_abs_drift_e8 || 0) === 0 ? "pos" : "neg"}">${p.max_abs_drift_e8 ?? 0}</td></tr>`;
  }).join("") : '<tr><td colspan="11" class="l mut">Sin telemetria de ciclos aun.</td></tr>';
  const diffs = computeDifferentials(d, ST.tier);
  if (byId("t1DiffCnt")) byId("t1DiffCnt").textContent = String(diffs.length);
  if (byId("diffsBody")) byId("diffsBody").innerHTML = diffs.length ? diffs.map((x) => `<tr><th scope="row">${esc(x.pair)}</th><td class="l">${esc(x.tier || ST.tier)}</td><td class="${clsNum(x.d_e_mtm_usd)}">${fmtUsd(x.d_e_mtm_usd, true)}</td><td class="${clsNum(x.d_net_usd)}">${fmtUsd(x.d_net_usd, true)}</td><td class="${clsNum(x.d_vault_locked_usd)}">${fmtUsd(x.d_vault_locked_usd ?? 0, true)}</td><td>${fmtUsd(x.d_fees_usd, true)}</td><td>${fmtNum(x.d_mae95_bps ?? 0, 1, true)}</td><td class="${clsNum(x.d_wr_pct)}">${fmtNum(x.d_wr_pct, 1, true)}%</td><td>${x.d_liq > 0 ? "+" : ""}${x.d_liq}</td></tr>`).join("") : '<tr><td colspan="9" class="l mut">Sin diferenciales.</td></tr>';
  if (window.vortexTableSort) { vortexTableSort.applySort("tblArms"); vortexTableSort.applySort("tblCycles"); vortexTableSort.applySort("tblDiffs"); }
  byId("goalStrip").innerHTML = ((d.goal_100_to_150 && d.goal_100_to_150.arms) || []).map((a) => `<div class="card" style="cursor:pointer" onclick="activateTab('tab5',true)"><div class="lbl">${esc(a.short || a.arm)} &bull; Meta $100 &rarr; $150</div><div class="val ${a.hit_150 ? "pos" : "info"}">${fmtUsd(a.current_e_mtm_usd, false, 2)} <span class="sub">(${fmtNum(a.progress_pct, 1)}%)</span></div><div class="sub">${a.hit_150 ? "META ALCANZADA" : "Falta " + fmtUsd(a.remaining_usd, false, 2)}</div></div>`).join("");
}
function renderTab2(d) {
  const rawP = (d.portfolios || []).find((x) => x.arm === ST.arm && x.tier === ST.tier);
  const wOpUsd = rawP ? Number(rawP.w_op_usd ?? rawP.op_wallet_usd ?? TIER_W0[ST.tier] ?? 100) : (TIER_W0[ST.tier] || 100);
  const mrUsd = rawP ? Number(rawP.manual_reserve_usd ?? (rawP.manual_reserve_e8 != null ? rawP.manual_reserve_e8 / 1e8 : 0)) : 0;
  const mwMod5 = rawP ? Number(rawP.manual_win_mod5 || 0) : 0;
  const open = (d.open_positions || []).filter((p) => p.arm === ST.arm && p.tier === ST.tier).map((p) => normPos(p, wOpUsd, mrUsd));
  const univ = getUniverse(d, ST.arm), defSym = open.length && univ.includes(open[0].symbol) ? open[0].symbol : (univ[0] || "");
  ST.kSym = syncSelectOpts("kSym", univ, null, univ.includes(ST.kSym) ? ST.kSym : defSym);
  const pos = open.find((p) => p.symbol === ST.kSym) || null;
  drawOhlcChart(byId("ohlcCanvas"), ST.klines, pos);
  const rawSrc = String((ST.klines && ST.klines.source) || ""), isByb = rawSrc.toLowerCase().includes("bybit"), sb = byId("kSrcBadge");
  sb.className = "badge " + (isByb ? "b-ok" : "b-warn");
  sb.textContent = isByb ? "Bybit V5" : (rawSrc && !rawSrc.toLowerCase().includes("offline") ? rawSrc : "Offline Fallback");
  byId("ohlcReadout").textContent = pos
    ? `${pos.symbol} ${pos.side} | Entry ${fmtPx(pos.entry_px)} | TP ${fmtPx(pos.tp_px)} | Liq5x ${fmtPx(pos.liq_px)} | uPnL ${fmtUsd(pos.upnl_usd, true)} (${fmtNum(pos.upnl_pct_cap, 2, true)}% Cap / ${fmtNum(pos.upnl_pct_price, 2, true)}% Precio / ${fmtNum(pos.upnl_roi_5x_pct, 2, true)}% ROI 5x)`
    : `${ST.kSym || "-"} (${ST.kIv}) | Sin posicion abierta en ${ST.arm} (${ST.tier})`;
  byId("openCnt").textContent = `${open.length}/${MAX_TOTAL_SLOTS}`;
  if (byId("manualCycleBar")) {
    if (isManualArm(ST.arm)) {
      const tBps = rawP ? Number(rawP.target_bps || 0) : 0;
      byId("manualCycleBar").innerHTML = `<span class="badge b-f15 f15-val">F1/5: ${fmtUsd(mrUsd, false, 4)} (${mwMod5}/5)</span> ${renderManualStepperHtml(ST.tier, tBps)} <button type="button" class="btn-manual" onclick="manualCloseCycle('${esc(ST.arm)}','${esc(ST.tier)}',event)">Cerrar Ciclo</button>`;
      syncManualStepper(ST.tier, tBps);
    } else {
      byId("manualCycleBar").innerHTML = "";
    }
  }
  byId("openBody").innerHTML = renderOpenRows(open, ST.kSym, "pickSymbol", true);
  if (window.vortexTableSort) vortexTableSort.applySort("tblOpen");
}
function renderTab3(d) {
  const rawP = (d.portfolios || []).find((x) => x.arm === ST.arm && x.tier === ST.tier), box = byId("treasuryBox");
  if (!rawP) { box.innerHTML = '<div class="mut">Sin datos de ciclo o tesoreria.</div>'; return; }
  const p = normPort(rawP), vc = Number(p.vol_cap_vetoes ?? (p.vetoes && p.vetoes.vol_cap) ?? 0), ss = Number(p.storm_shield_vetoes ?? (p.vetoes && p.vetoes.storm_shield) ?? 0), dd = Number(p.dir_drift_vetoes ?? (p.vetoes && p.vetoes.dir_drift) ?? 0);
  if (p.is_manual || isManualArm(p.arm) || String(p.cycle_variant || "").toLowerCase() === "manual") {
    const gainUsd = p.realizable_equity_usd - p.cycle_start_w_op_usd;
    const mrUsd = Number(p.manual_reserve_usd ?? 0), tBps = Number(p.target_bps || 0);
    const vlF15 = Number(p.vault_locked_usd || 0) + mrUsd;
    const manAction = `${renderManualStepperHtml(p.tier, tBps)} <button type="button" class="btn-manual" onclick="manualCloseCycle('${esc(p.arm)}','${esc(p.tier)}',event)">Cerrar Ciclo</button>`;
    const f15Txt = `F1/5: ${fmtUsd(mrUsd, false, 4)} (${p.manual_win_mod5 || 0}/5)`;
    box.innerHTML = `<div class="grid-3">
      <div class="card"><div class="lbl">Control Manual (${esc(p.arm)} &bull; ${esc(p.tier)})</div><div class="val" style="display:flex;flex-wrap:wrap;gap:6px;align-items:center">${cycStateBadge(p.cycle_state || "MANUAL")} ${manAction}</div><div class="sub" style="margin-top:6px">Ciclo: <b>${fmtNum(p.cycle_elapsed_h, 2)}h</b> | Ciclos: <b>${p.cycles_completed}</b> | <span class="badge b-f15">${esc(f15Txt)}</span></div><div class="sub">VolCap: <b>${vc}</b> | A2.4: <b>${ss}</b> | DirDrift: <b>${dd}</b></div></div>
      <div class="card"><div class="lbl">Equity Realizable vs Base &amp; Fondo 1/5</div><div class="val ${clsNum(gainUsd)}">${fmtUsd(p.realizable_equity_usd, false, 4)} <span class="sub">(${fmtUsd(gainUsd, true, 4)})</span></div><div class="sub">W_start: ${fmtUsd(p.cycle_start_w_op_usd, false, 4)} &rarr; EqRealiz: ${fmtUsd(p.realizable_equity_usd, false, 4)} | <b class="f15-val">${esc(f15Txt)}</b></div><div class="sub">Stepper: OFF / +0.01%..+5.90% NET_50_50 (F1/5 intacto)</div></div>
      <div class="card"><div class="lbl">VaultLocked + F1/5, LiqDebt &amp; Drift</div><div class="val f15-val">${fmtUsd(vlF15, false, 4)}</div><div class="sub">VaultLocked: <b>${fmtUsd(p.vault_locked_usd, false, 4)}</b> | F1/5: <b class="f15-val">${fmtUsd(mrUsd, false, 4)}</b></div><div class="sub">LiqDebt: <b class="${p.liq_debt_usd > 0 ? "neg" : "pos"}">${fmtUsd(p.liq_debt_usd)}</b> | DebtPaid: <b class="pos">${fmtUsd(p.debt_paid_usd)}</b> | Drift: <span class="${(p.max_abs_drift_e8 || 0) === 0 ? "pos" : "neg"}">${p.max_abs_drift_e8 ?? 0}</span></div></div></div>`;
    syncManualStepper(p.tier, tBps);
    return;
  }
  if (p.is_target) {
    const tgtPct = Number(p.target_pct || 1.0), tDec = Number(p.target_bps || 0) > 0 && Number(p.target_bps || 0) < 100 ? 2 : 1;
    const gainUsd = p.realizable_equity_usd - p.cycle_start_w_op_usd;
    const gainPct = p.cycle_start_w_op_usd > 0 ? (gainUsd / p.cycle_start_w_op_usd) * 100.0 : 0.0;
    const barPct = Math.max(0, Math.min(100, tgtPct > 0 ? (gainPct / tgtPct) * 100.0 : 0));
    box.innerHTML = `<div class="grid-3">
      <div class="card"><div class="lbl">CycleTargetFlush (${esc(p.cycle_variant)} | ${esc(p.arm)} &bull; ${esc(p.tier)})</div><div class="val info">${cycStateBadge(p.cycle_state)} <span class="badge ${p.is_target01 ? "b-t01" : "b-tv3"}">+${fmtNum(tgtPct, tDec)}% (${p.target_bps || 100}bp)</span></div><div class="sub" style="margin-top:6px">Ciclo transcurrido: <b>${fmtNum(p.cycle_elapsed_h, 2)}h</b> | Flushes completados: <b>${p.cycles_completed}</b></div><div class="sub">VolCap (&sigma;&gt;120): <b class="${vc > 0 ? "warn" : ""}">${vc}</b> | A2.4: <b class="${ss > 0 ? "warn" : ""}">${ss}</b> | DirDrift: <b class="${dd > 0 ? "warn" : ""}">${dd}</b></div></div>
      <div class="card"><div class="lbl">Meta MTM Realizable (+${fmtNum(tgtPct, tDec)}% TargetMtmAll)</div><div class="val ${clsNum(gainUsd)}">${fmtNum(gainPct, 2, true)}% <span class="sub">/ +${fmtNum(tgtPct, tDec)}% (${fmtUsd(p.target_usd, false, 2)})</span></div><div class="bar-track"><div class="bar-fill" style="width:${barPct.toFixed(1)}%"></div><span class="bar-tick" style="left:100%"><span class="bar-tick-lbl" style="transform:translateX(-90%)">+${fmtNum(tgtPct, tDec)}%</span></span></div><div class="sub">W_start: ${fmtUsd(p.cycle_start_w_op_usd)} &rarr; EqRealiz: ${fmtUsd(p.realizable_equity_usd)} | Cerradas: <b>${p.closed_positions ?? 0}</b></div></div>
      <div class="card"><div class="lbl">LiqDebt, VaultLocked &amp; Podas</div><div class="val ${clsNum(gainUsd)}">${fmtUsd(gainUsd, true)} <span class="sub">/ Target ${fmtUsd(p.target_usd, false, 2)}</span></div><div class="sub">LiqDebt: <b class="${p.liq_debt_usd > 0 ? "neg" : "pos"}">${fmtUsd(p.liq_debt_usd)}</b> | DebtPaid: <b class="pos">${fmtUsd(p.debt_paid_usd)}</b></div><div class="sub">VaultLocked: <b class="pos">${fmtUsd(p.vault_locked_usd)}</b> | W_op: ${fmtUsd(p.w_op_usd)} | Drift E8: <span class="${(p.max_abs_drift_e8 || 0) === 0 ? "pos" : "neg"}">${p.max_abs_drift_e8 ?? 0}</span></div><div class="sub">Podas: AntiStub=${p.prunes_anti_stub ?? 0} | BE Decay=${p.prunes_breakeven_decay ?? 0} | Clip: ${fmtUsd(p.effective_clip_usd)}</div></div></div>`;
    return;
  }
  if (p.cycle_variant) {
    const theta = Math.max(p.theta_pct, 0.01), rPct = Math.min(100, (p.ratio_pct / 35.0) * 100), thTick = Math.min(100, (p.theta_pct / 35.0) * 100);
    const gPct = p.g_min_usd > 0 ? Math.max(0, Math.min(100, (p.cycle_op_gain_usd / p.g_min_usd) * 100)) : 0;
    box.innerHTML = `<div class="grid-3">
      <div class="card"><div class="lbl">Cycle-Flush ${esc(p.cycle_variant)} (${esc(p.arm)} &bull; ${esc(p.tier)})</div><div class="val info">${cycStateBadge(p.cycle_state)}</div><div class="sub" style="margin-top:6px">Ciclo transcurrido: <b>${fmtNum(p.cycle_elapsed_h, 2)}h</b> | Ciclos completados: <b>${p.cycles_completed}</b></div><div class="sub">Limbo (post-cap): <b>${fmtNum(p.limbo_hours, 3)}h</b> | VolCap (&sigma;&gt;120): <b class="${vc > 0 ? "warn" : ""}">${vc}</b> | StormShield A2.4: <b class="${ss > 0 ? "warn" : ""}">${ss}</b></div></div>
      <div class="card"><div class="lbl">Ratio Rojas / G_c vs Theta</div><div class="val ${p.ratio_pct <= theta && p.theta_pct > 0 ? "pos" : "warn"}">${fmtNum(p.ratio_pct, 2)}% <span class="sub">/ theta ${fmtNum(p.theta_pct, 2)}%</span></div><div class="bar-track"><div class="bar-fill" style="width:${rPct.toFixed(1)}%;background:${p.ratio_pct <= theta && p.theta_pct > 0 ? "#10b981" : "#f59e0b"}"></div><span class="bar-tick" style="left:${thTick.toFixed(1)}%"><span class="bar-tick-lbl">&theta; ${fmtNum(p.theta_pct, 1)}%</span></span></div><div class="sub">Rojas maduras: ${p.red_positions_count} (Costo: ${fmtUsd(p.red_close_cost_usd, false, 4)}) | Bebes spared: <b>${p.babies_spared}</b></div></div>
      <div class="card"><div class="lbl">G_c, LiqDebt, VaultLocked &amp; Podas</div><div class="val ${clsNum(p.cycle_op_gain_usd)}">${fmtUsd(p.cycle_op_gain_usd, true)} <span class="sub">/ G_min ${fmtUsd(p.g_min_usd, false, 2)} (${fmtNum(gPct, 0)}%)</span></div><div class="sub">LiqDebt: <b class="${p.liq_debt_usd > 0 ? "neg" : "pos"}">${fmtUsd(p.liq_debt_usd)}</b> | DebtPaid: <b class="pos">${fmtUsd(p.debt_paid_usd)}</b></div><div class="sub">VaultLocked: <b class="pos">${fmtUsd(p.vault_locked_usd)}</b> | W_op: ${fmtUsd(p.w_op_usd)} | Drift E8: <span class="${(p.max_abs_drift_e8 || 0) === 0 ? "pos" : "neg"}">${p.max_abs_drift_e8 ?? 0}</span></div><div class="sub">Podas: AntiStub=${p.prunes_anti_stub ?? 0} | BE Decay=${p.prunes_breakeven_decay ?? 0} | Clip: ${fmtUsd(p.effective_clip_usd)}</div></div></div>`;
    return;
  }
  const sf = Number(p.sinking_fund_usd || 0), vp = Number(p.vault_pending_usd || 0);
  const sfPct = Math.min(100, (sf / Math.max(p.b_max_usd, 1e-6)) * 100), midTick = Math.min(100, (p.b_mid_usd / Math.max(p.b_max_usd, 1e-6)) * 100), vpPct = Math.min(100, (vp / Math.max(p.min_sweep_lot_usd, 1e-6)) * 100);
  box.innerHTML = `<div class="grid-3">
    <div class="card"><div class="lbl">Sinking Fund (Colchon Poda 0.0175 / 0.035)</div><div class="val info">${fmtUsd(sf)} <span class="sub">/ B_max ${fmtUsd(p.b_max_usd, false, 2)}</span></div><div class="bar-track"><div class="bar-fill" style="width:${sfPct.toFixed(1)}%"></div><span class="bar-tick" style="left:${midTick.toFixed(1)}%"><span class="bar-tick-lbl">B_mid (1.75%)</span></span><span class="bar-tick" style="left:100%"><span class="bar-tick-lbl" style="transform:translateX(-90%)">B_max (3.50%)</span></span></div><div class="sub">B_mid=${fmtUsd(p.b_mid_usd)} | Nivel 0/1/2A/2B activos (Ref) | Veto VolCap: <b>${vc}</b></div></div>
    <div class="card"><div class="lbl">Vault Pending (Lote Barrido)</div><div class="val warn">${fmtUsd(vp)} <span class="sub">/ Lote ${fmtUsd(p.min_sweep_lot_usd, false, 2)}</span></div><div class="bar-track"><div class="bar-fill" style="width:${vpPct.toFixed(1)}%;background:#f59e0b"></div><span class="bar-tick" style="left:100%"><span class="bar-tick-lbl" style="transform:translateX(-90%)">Lote 1.0% W_0</span></span></div><div class="sub">Sweeps ejecutados: ${p.sweeps_count ?? 0}</div></div>
    <div class="card"><div class="lbl">Vault Locked + Compound &amp; Poda</div><div class="val pos">${fmtUsd(p.vault_locked_usd)} <span class="badge b-info">${esc(p.treasury_phase || "Payback")}</span></div><div class="sub">Compound: ${fmtUsd(p.compound_usd)} | HWM Deficit: <span class="${Number(p.deficit_usd || 0) > 0 ? "neg" : "pos"}">${fmtUsd(p.deficit_usd)}</span></div><div class="sub">W_op: ${fmtUsd(p.w_op_usd)} | Effective Clip (21/64*W_op): ${fmtUsd(p.effective_clip_usd)}</div><div class="sub">Podas: AntiStub=${p.prunes_anti_stub ?? 0} | BE Decay=${p.prunes_breakeven_decay ?? 0} | Emergency=${p.prunes_emergency ?? 0}</div></div></div>`;
}
function renderEventsTable(rows) {
  const e8 = 1e8, usd = (u, k) => (u != null ? u : Number(k || 0) / e8);
  byId("eventsBody").innerHTML = rows.length ? rows.map((ev) => {
    const t = String(ev.event_type || ev.type || "-");
    let det = String(ev.reason || ev.status || ev.detail || "-"), dlt = "-", post = ev.cancelled_orders != null ? `Cancel:${ev.cancelled_orders}` : (ev.completed != null ? "Markout" : "-");
    if (t === "cycle_flush") {
      const varLow = String(ev.variant || "").toLowerCase().replace(/_/g, "");
      const isMan = varLow === "manual";
      const isTgt = !isMan && (varLow === "targetmtmall" || Number(ev.target_bps || 0) > 0 || ev.vault_swept_e8 != null);
      if (isMan) {
        det = `ManualCycleFlush #${ev.cycle_num ?? "-"} (Cerradas:${ev.reds_closed ?? 0})`;
        dlt = fmtUsd(usd(ev.vault_transfer_usd, ev.vault_transfer_e8), true);
        post = `Paid:${fmtUsd(usd(ev.debt_paid_usd, ev.debt_paid_e8), false, 2)} VL:${fmtUsd(usd(ev.vault_locked_after_usd, ev.vault_locked_after_e8), false, 2)} Op:${fmtUsd(usd(ev.op_wallet_after_usd, ev.op_wallet_after_e8), false, 2)}`;
      } else if (isTgt) {
        const tbps = Number(ev.target_bps || 0), tPct = tbps > 0 ? `+${(tbps / 100).toFixed(tbps < 100 ? 2 : 1)}%` : "+1.0%";
        const closed = ev.closed_positions ?? ev.reds_closed ?? 0;
        const wStart = usd(ev.cycle_start_w_op_usd, ev.cycle_start_w_op_e8), eqReal = usd(ev.realizable_equity_usd, ev.realizable_equity_e8);
        const swept = usd(ev.vault_swept_usd ?? ev.vault_transfer_usd, ev.vault_swept_e8 ?? ev.vault_transfer_e8);
        const paid = usd(ev.liq_debt_paid_usd ?? ev.debt_paid_usd, ev.liq_debt_paid_e8 ?? ev.debt_paid_e8);
        det = `CycleTargetFlush (TargetMtmAll #${ev.cycle_num ?? "-"} | ${tPct}/${tbps}bps | Cerradas:${closed} | ${fmtUsd(wStart, false, 2)}->${fmtUsd(eqReal, false, 2)})`;
        dlt = fmtUsd(swept, true);
        post = `Paid:${fmtUsd(paid, false, 2)} VL:${fmtUsd(usd(ev.vault_locked_after_usd, ev.vault_locked_after_e8), false, 2)} Op:${fmtUsd(usd(ev.op_wallet_after_usd, ev.op_wallet_after_e8), false, 2)}`;
      } else {
        det = `${ev.variant || "-"} Ciclo #${ev.cycle_num ?? "-"} (Rojas:${ev.reds_closed ?? 0} Spared:${ev.babies_spared ?? 0} | ${fmtNum(ev.ratio_pct, 2)}% <= ${fmtNum(ev.theta_pct, 2)}%)`;
        dlt = fmtUsd(usd(ev.vault_transfer_usd, ev.vault_transfer_e8), true);
        post = `G_c:${fmtUsd(usd(ev.cycle_op_gain_usd, ev.cycle_op_gain_e8 ?? ev.g_cycle_e8), true, 2)} Paid:${fmtUsd(usd(ev.debt_paid_usd, ev.debt_paid_e8), false, 2)} Net:${fmtUsd(usd(ev.net_post_usd, ev.net_post_e8), true, 2)} VL:${fmtUsd(usd(ev.vault_locked_after_usd, ev.vault_locked_after_e8), false, 2)} Op:${fmtUsd(usd(ev.op_wallet_after_usd, ev.op_wallet_after_e8), false, 2)}`;
      }
    } else if (t === "manual_command_ack") {
      const reimb = ev.reserve_reimbursed_e8 != null ? usd(null, ev.reserve_reimbursed_e8) : 0;
      const mrAfter = ev.manual_reserve_after_e8 != null ? ` | F1/5:${fmtUsd(usd(null, ev.manual_reserve_after_e8), false, 2)}` : "";
      const reimbTxt = reimb > 0 ? ` | Reimb:+${fmtUsd(reimb, false, 2)}` : "";
      det = `${ev.action || "ManualAck"} cmd:${ev.cmd_id || "-"} ${ev.side || ""}`.trim();
      dlt = fmtUsd(usd(ev.realized_net_usd, ev.realized_net_e8), true);
      post = (ev.cycles_completed != null ? `Ciclo #${ev.cycles_completed} (Cerradas:${ev.closed_count ?? 0})` : `Cooldown 30m (Cerradas:${ev.closed_count ?? 1})`) + reimbTxt + mrAfter;
    } else if (t === "manual_command_rejected") {
      const reqR = ev.required_reserve_e8 != null ? ` | Req:${fmtUsd(usd(null, ev.required_reserve_e8), false, 2)}` : "";
      const avR = ev.available_reserve_e8 != null ? ` | F1/5:${fmtUsd(usd(null, ev.available_reserve_e8), false, 2)}` : "";
      det = `RECHAZADO (${ev.reason || "-"}) arm:${ev.requested_arm || "-"} cmd:${ev.cmd_id || "-"}`;
      post = `Action:${ev.action || "-"}${reqR}${avR}`;
    } else if (t === "vault_sweep") {
      det = `Fase: ${ev.phase_after || "-"}`; dlt = fmtUsd(usd(ev.amount_usd, ev.amount_e8), true);
      post = `VL:${fmtUsd(usd(ev.vault_locked_after_usd, ev.vault_locked_after_e8), false, 2)} Op:${fmtUsd(usd(ev.op_wallet_after_usd, ev.op_wallet_after_e8), false, 2)}`;
    } else if (t === "prune_action") {
      det = `${ev.rule || "-"} (${ev.action || "-"})`; dlt = fmtUsd(-usd(ev.cost_usd, ev.cost_e8), true);
      post = `SF:${fmtUsd(usd(ev.sinking_fund_usd, ev.sinking_fund_e8), false, 2)} MAE:${fmtNum(ev.mae_bps, 1)}bp`;
    } else if (t === "liquidation") {
      det = `${ev.side || "-"} #${ev.trade_id ?? "-"}`; dlt = fmtUsd(usd(ev.net_usd, ev.net_e8), true);
      post = `Margen:${fmtUsd(usd(ev.margin_lost_usd, ev.margin_lost_e8), false, 2)}`;
    } else if (t === "feeder_status") {
      det = `${ev.status || "-"}: ${ev.detail || "-"}`;
      post = (ev.engine_rss_kib != null || ev.feeder_rss_kib != null) ? `RSS eng:${ev.engine_rss_kib ?? 0}KiB feed:${ev.feeder_rss_kib ?? 0}KiB` : "-";
    } else if (ev.funding_cost_usd != null || ev.funding_cost_e8 != null) {
      dlt = fmtUsd(usd(ev.funding_cost_usd, ev.funding_cost_e8), true);
    }
    return `<tr><td class="l">${esc(fmtChile(ev.ts_ns))}</td><td class="l"><b>${esc(t)}</b></td><td class="l">${esc(ev.symbol || "-")}</td><td class="l">${esc(det)}</td><td>${dlt}</td><td class="l">${esc(post)}</td></tr>`;
  }).join("") : '<tr><td colspan="6" class="l mut">Sin eventos en el baul para este filtro.</td></tr>';
  if (window.vortexTableSort) vortexTableSort.applySort("tblEvents");
}
function renderTab5(d) {
  const g = d.goal_100_to_150 || { start_usd: 100, target_usd: 150, target_pct: 50.0, arms: [] };
  byId("goalCards").innerHTML = (g.arms || []).map((a) => {
    const pct = Math.max(0, Math.min(100, Number(a.progress_pct || 0)));
    return `<div class="card"><div class="lbl">${esc(a.short || a.arm)} (${esc(a.arm)})</div><div class="val ${a.hit_150 ? "pos" : "info"}">${fmtUsd(a.current_e_mtm_usd)} <span class="badge ${a.hit_150 ? "b-ok" : "b-info"}">${a.hit_150 ? "HIT $150" : fmtNum(pct, 1) + "%"}</span></div><div class="bar-track" style="margin:10px 0 6px"><div class="bar-fill" style="width:${pct.toFixed(1)}%"></div></div><div class="sub">Peak: ${fmtUsd(a.peak_e_mtm_usd)} | Falta: ${fmtUsd(a.remaining_usd)} | ETA: ${a.eta_hours != null ? fmtNum(a.eta_hours, 1) + "h" : "-"}</div><div class="sub">1er Hit $150: ${esc(a.first_hit_150_utc || "-")}</div></div>`;
  }).join("");
  drawGoalSeriesChart(byId("goalCanvas"), g);
  const au = ST.audit || {}, cls = au.classification || d.classification || "DIAGNOSTIC_ABLATION_ONLY";
  byId("auditMeta").innerHTML = `<span class="badge b-info">${esc(cls)}</span> <span class="badge b-warn">M_cum = ${esc(au.m_cum ?? au.m_cum_ref ?? d.m_cum ?? d.m_cum_ref ?? 342)}</span> <span class="badge b-warn">t_crit = ${esc(au.t_crit ?? au.t_crit_ref ?? d.t_crit ?? d.t_crit_ref ?? 4.1793)}</span>`;
  const fh = au.feeder_health || d.feeder_health || {}, pc = au.post_close_summary || d.post_close_summary || {}, mc = au.mid_e8_coverage || d.mid_e8_coverage || {};
  const rss = au.rss_kib || d.rss_kib || {}, bg = au.bg01_events || d.bg01_events || {}, b1t = au.bg01_1t || d.bg01_1t || {}, fbb = au.flight_bb || d.flight_bb || {};
  const r10 = b1t.run_10_20 || {}, bg4 = b1t.bg04 || {}, bg6 = b1t.bg06 || {};
  const b4Txt = ["tp_p4_hit", "tp_p8_hit", "tp_p12_hit", "run_5_15_hit", "run_8_15_hit", "run_10_15_hit"].map((k, i) => `${["p4", "p8", "p12", "r5", "r8", "r10"][i]}=${(bg4[k] && bg4[k].count) ?? 0}(${fmtNum((bg4[k] && bg4[k].pct) ?? 0, 0)}%)`).join(" ");
  const l5p = au.l5_bv01_present ?? d.l5_bv01_present ?? mc.l5_bv01_present ?? 0, l5t = au.l5_bv01_total ?? d.l5_bv01_total ?? mc.l5_bv01_total ?? 0;
  if (byId("epistemicSummary")) {
    byId("epistemicSummary").innerHTML = `<div class="card"><div class="lbl">Feeder Health &amp; RSS (BV-06)</div><div class="val ${Number(fh.reconnects_count || 0) > 0 ? "warn" : "pos"}">${esc(fh.last_status || "OK")} <span class="sub">(${esc(fh.events_count ?? 0)} ev)</span></div><div class="sub">last_ts_ns: ${esc(fh.last_ts_ns || 0)} (${esc(fh.last_utc || "-")}) | rss_kib(eng=${esc(rss.engine_rss_kib ?? fh.engine_rss_kib ?? 0)}, feed=${esc(rss.feeder_rss_kib ?? fh.feeder_rss_kib ?? 0)})</div><div class="sub">reconnects_count: ${esc(fh.reconnects_count ?? 0)} | ${esc(fh.last_detail || "-")}</div></div>`
      + `<div class="card"><div class="lbl">BG-01 [1T] / BG-04 / BG-06 &amp; Flight BB</div><div class="val info">${esc(pc.completed ?? 0)} / ${esc(pc.total ?? 0)} <span class="sub">| BG01_1T=${esc(b1t.total ?? bg.total ?? 0)}</span></div><div class="sub">10_20: +B=${esc(r10.plus_b ?? bg.plus20 ?? 0)}(${fmtNum(r10.plus_b_pct ?? 0, 1)}%) / -A=${esc(r10.minus_a ?? bg.minus10 ?? 0)}(${fmtNum(r10.minus_a_pct ?? 0, 1)}%) / to=${esc(r10.timeout ?? bg.timeout ?? 0)}</div><div class="sub">BG04: ${esc(b4Txt)}</div><div class="sub">BG06: stop10=${esc(bg6.stop10_hit_count ?? 0)} | spr=${bg6.stop10_hit_spread_bps_avg != null ? fmtNum(bg6.stop10_hit_spread_bps_avg, 2) + "bp" : "-"} | eq=${bg6.exit_queue_wait_ms_avg != null ? fmtNum(bg6.exit_queue_wait_ms_avg, 1) + "ms" : "-"} | fbb=${esc(fbb.total ?? 0)}</div></div>`
      + `<div class="card"><div class="lbl">Cobertura mid_e8 &amp; L5_BV01 (${esc(mc.source || "market_1m.jsonl")})</div><div class="val ${Number(mc.coverage_pct || 0) >= 95 ? "pos" : "warn"}">${fmtNum(mc.coverage_pct ?? 0, 2)}% <span class="sub">| L5=${esc(l5p)}/${esc(l5t)}</span></div><div class="sub">Slots con mid_e8: ${esc(mc.present ?? 0)} / ${esc(mc.total ?? 0)} | Pulsos: ${esc(mc.market_1m_pulses ?? 0)} (${esc(mc.market_1m_mb ?? 0)} MB)</div><div class="sub">Simbolos con historial RAM: ${esc(mc.symbols_with_history ?? 0)} | L5_BV01=${fmtNum(mc.l5_bv01_pct ?? (l5t > 0 ? (100 * l5p / l5t) : 0), 1)}%</div></div>`;
  }
  const vhs = au.vaults_health || d.vaults_health || [];
  if (byId("vaultsBody")) {
    byId("vaultsBody").innerHTML = vhs.length ? vhs.map((v) => {
      const pres = v.present ?? v.dir_exists, fm = v.files_mb || {};
      return `<tr><th scope="row">${esc(v.short || v.arm)} <span class="mut">${esc(v.arm)}</span></th><td class="l">${pres ? "OK" : "MISS"}</td><td class="${(v.max_abs_drift_e8 || 0) === 0 ? "pos" : "neg"}">${v.max_abs_drift_e8 ?? 0}</td><td>${v.trades_count ?? 0}</td><td>${v.events_count ?? 0}</td><td>${v.queue_abort_count ?? 0}</td><td>${v.slot_veto_count ?? 0}</td><td>${v.storm_shield_vetoes ?? 0}</td><td>${v.dir_drift_vetoes ?? 0}</td><td>${v.flight_bb_count ?? 0}</td><td>${v.bg01_post_tp_count ?? 0}</td><td>${fmtNum(Number(fm.trades_jsonl ?? 0) + Number(fm.events_jsonl ?? 0), 2)}</td></tr>`;
    }).join("") : '<tr><td colspan="12" class="l mut">Sin baules.</td></tr>';
  }
  const mkt = au.market_symbols || d.market_symbols || [];
  if (byId("marketBody")) {
    byId("marketBody").innerHTML = mkt.length ? mkt.map((m) => `<tr><th scope="row">${esc(m.symbol)}</th><td>${m.bars_count ?? 0}</td><td>${fmtPx(m.last_mid)}</td><td>${fmtNum(m.spread_max_1m_bps, 2)}</td><td>${fmtNum(m.sigma_60s_bps, 2)}</td><td>${fmtUsd(m.min_l1_depth_usd, false, 0)}</td><td>${m.ticks_1m ?? 0}</td></tr>`).join("") : '<tr><td colspan="7" class="l mut">Sin datos de mercado 1m aun.</td></tr>';
  }
  if (window.vortexTableSort) { vortexTableSort.applySort("tblVaults"); vortexTableSort.applySort("tblMarket"); }
  byId("srvHealthBox").innerHTML = renderServerHealthHtml(au.server_health || d.server_health || d.health || au.health, fh, au.l5_bv01_total != null ? au : d);
}
async function loadKlines() {
  if (!ST.kSym) return;
  try {
    const r = await fetch(`/api/klines?symbol=${encodeURIComponent(ST.kSym)}&interval=${encodeURIComponent(ST.kIv)}&arm=${encodeURIComponent(ST.arm)}&tier=${encodeURIComponent(ST.tier)}&limit=120`, { cache: "no-store" });
    if (r.ok) { ST.klines = await r.json(); if (ST.status) renderTab2(ST.status); }
  } catch (e) {}
}
async function loadEvents() {
  try {
    let q = `tier=${encodeURIComponent(ST.tier)}&limit=100` + (ST.evType ? `&event_type=${encodeURIComponent(ST.evType)}` : "");
    const r = await fetch(`/api/vault/${encodeURIComponent(ST.arm)}/events?${q}`, { cache: "no-store" });
    if (r.ok) { const d = await r.json(); renderEventsTable(d.items || d.events || []); }
  } catch (e) {}
}
async function loadTrades() {
  try {
    const res = await fetchVaultTrades(ST.arm, ST.tier, {
      limit: ST.trSize, offset: ST.trOff, symbol: ST.trSym, side: ST.trSide,
      reason: ST.trReason, pnl: ST.trPnl, stub: ST.trStub, sort_by: ST.trSortBy, sort_dir: ST.trSortDir,
    });
    if (!res) return;
    const syms = res.available_symbols || (ST.status ? getUniverse(ST.status, ST.arm) : []);
    ST.trSym = syncSelectOpts("trSym", syms, "(Cualquier par)", ST.trSym);
    ST.trReason = syncSelectOpts("trReason", res.available_reasons || [], "(Cualquier razon)", ST.trReason);
    ST.trTotal = res.filtered_total; ST.trUnfiltered = res.unfiltered_total;
    ST.trSortBy = res.sort_by; ST.trSortDir = res.sort_dir;
    syncSortHeaders("#trHead", ST.trSortBy, ST.trSortDir);
    updatePagerUi("trRange", "trPageInfo", "btnTrPrev", "btnTrNext", ST.trOff, ST.trSize, ST.trTotal, res.items.length, ST.trUnfiltered);
    byId("tradesBody").innerHTML = res.items.length ? res.items.map((t) => {
      const qTip = `L1Ratio=${t.l1_ratio_at_fill ?? "-"} | VetoesOpen=${t.vetoes_caused_while_open ?? "-"} | TPClamp16=${t.tp_clamped_16 ?? "-"} | AgeMaxMAE=${t.age_at_max_mae_s ?? "-"}s | ExitQWait=${t.exit_queue_wait_ms ?? "-"}ms | ExitTFI10s=${t.exit_tfi_10s ?? "-"} | ExitSig15m=${t.exit_sigma_15m_bps ?? "-"}bp | ExitER5m=${t.exit_er_5m ?? "-"} | ExitOppL5=${t.exit_opp_l5_e8 ?? "-"}`;
      const qwTxt = `${t.queue_wait_ms != null ? esc(t.queue_wait_ms) + "ms" : "-"}${t.exit_queue_wait_ms != null ? " / " + esc(t.exit_queue_wait_ms) + "ms" : ""}`;
      const isManRsn = t.exit_reason === "ManualPositionClose" || t.exit_reason === "ManualCycleFlush";
      const rsnHtml = t.exit_reason === "CycleTargetFlush" ? '<span class="badge b-tv3">CycleTargetFlush</span>' : (isManRsn ? `<span class="badge b-manual">${esc(t.exit_reason)}</span>` : esc(t.exit_reason));
      return `<tr><td class="l">${esc(fmtChile(t.ts_ns))}</td><th scope="row">${esc(t.symbol)}</th><td class="l"><span class="${t.side === "Long" ? "b-long" : "b-short"}">${esc(t.side)}</span></td><td class="l">${fmtPx(t.entry_px)} &rarr; ${fmtPx(t.exit_px)}</td><td>${fmtHms(t.hold_secs)}</td><td>${fmtNum(t.fill_ratio * 100, 1)}%${t.is_stub ? '<span class="b-stub">STUB &lt;15%</span>' : ""}</td><td title="${esc(qTip)}">${qwTxt}</td><td class="${clsNum(t.gross_usd)}">${fmtUsd(t.gross_usd, true)}</td><td>${fmtUsd(t.fee_in_usd)} / ${fmtUsd(t.fee_out_usd)}</td><td class="${clsNum(t.funding_usd)}">${fmtUsd(t.funding_usd, true)}</td><td class="${clsNum(t.net_bps)}">${fmtNum(t.net_bps, 1, true)}bp</td><td class="${clsNum(t.net_usd)}">${fmtUsd(t.net_usd, true)}</td><td>${fmtNum(t.mfe_bps, 1)}</td><td>${fmtNum(t.mae_bps, 1)}</td><td>${[t.mo1s, t.mo5s, t.mo15s, t.mo60s].map((x) => (x != null ? fmtNum(x, 1, true) : "-")).join(" / ")}</td><td class="l">${rsnHtml}</td><td class="l">${esc(t.prune_rule)}</td><td class="${t.drift_e8 === 0 ? "pos" : "neg"}">${t.drift_e8}</td></tr>`;
    }).join("") : '<tr><td colspan="18" class="l mut">Sin trades cerrados para este filtro.</td></tr>';
  } catch (e) {}
}
function clearTradesFilters() {
  ST.trSym = ""; ST.trSide = ""; ST.trReason = ""; ST.trPnl = ""; ST.trStub = "";
  ST.trSortBy = "ts"; ST.trSortDir = "desc"; ST.trOff = 0;
  ["trSym", "trSide", "trReason", "trPnl", "trStub"].forEach((id) => { const el = byId(id); if (el) el.value = ""; });
  loadTrades();
}
async function loadFifo() {
  try {
    const r = await fetch(`/api/vault/${encodeURIComponent(ST.arm)}/fifo`, { cache: "no-store" });
    if (!r.ok) return;
    ST.fifo = await r.json(); drawFifoCapacityChart(byId("fifoCanvas"), ST.fifo);
    const rows = Array.isArray(ST.fifo) ? ST.fifo : (ST.fifo.tiers || ST.fifo.tiers_capacity || ST.fifo.rows || []);
    byId("fifoBody").innerHTML = rows.length ? rows.map((x) => `<tr><th scope="row">${esc(x.tier_label || x.tier)}</th><td>${fmtUsd(x.w0_usd ?? TIER_W0[x.tier], false, 0)}</td><td>${x.trades_closed ?? 0}</td><td>${fmtNum(x.mean_fill_pct ?? (x.mean_fill_ratio != null ? x.mean_fill_ratio * 100 : 0), 1)}%</td><td>${fmtNum(x.stub_pct_lt15 ?? x.stub_fills_lt15_pct ?? 0, 1)}%</td><td class="${clsNum(x.avg_bps_tp ?? x.avg_net_bps)}">${fmtNum(x.avg_bps_tp ?? x.avg_net_bps, 2, true)}</td><td class="${clsNum(x.net_usd)}">${fmtUsd(x.net_usd, true)}</td></tr>`).join("") : '<tr><td colspan="7" class="l mut">Sin datos FIFO aun.</td></tr>';
    if (window.vortexTableSort) vortexTableSort.applySort("tblFifo");
  } catch (e) {}
}
async function loadAuditJson() {
  try { const r = await fetch("/api/audit", { cache: "no-store" }); if (r.ok) { ST.audit = await r.json(); if (ST.status) renderTab5(ST.status); } } catch (e) {}
}
function refreshTabData() {
  if (ST.status) { ({ tab1: renderTab1, tab2: renderTab2, tab3: renderTab3, tab5: renderTab5 })[ST.tab]?.(ST.status); }
  if (ST.tab === "tab2") loadKlines(); else if (ST.tab === "tab3") loadEvents();
  else if (ST.tab === "tab4") { loadTrades(); loadFifo(); } else if (ST.tab === "tab5") loadAuditJson();
}
async function refreshStatus() {
  try {
    const r = await fetch("/api/status", { cache: "no-store" });
    if (!r.ok) throw new Error("HTTP " + r.status);
    ST.status = await r.json(); ST.tier = syncTierSelect("gTier", ST.status, ST.tier); ST.arm = syncArmSelect("gArm", ST.status, ST.arm); renderTopbarCommon(ST.status); refreshTabData();
  } catch (e) { if (byId("stBadge")) { byId("stBadge").className = "badge b-bad"; byId("stBadge").textContent = "OFFLINE"; } }
}
function activateTab(tabId, focusBtn) {
  ST.tab = tabId;
  document.querySelectorAll('[role="tab"]').forEach((btn) => {
    const on = btn.dataset.tab === tabId; btn.setAttribute("aria-selected", on ? "true" : "false"); btn.tabIndex = on ? 0 : -1;
    if (on) { btn.scrollIntoView({ block: "nearest", inline: "nearest" }); if (focusBtn) btn.focus(); }
  });
  document.querySelectorAll('[role="tabpanel"]').forEach((p) => { p.hidden = p.id !== "p-" + tabId; });
  refreshTabData();
}
function pickArm(arm) { ST.arm = arm; byId("gArm").value = arm; ST.trOff = 0; ST.trSym = ""; ST.trReason = ""; ST.klines = null; refreshTabData(); }
function pickSymbol(sym) { ST.kSym = sym; byId("kSym").value = sym; ST.klines = null; loadKlines(); }
function initApp() {
  const qp = new URLSearchParams(window.location.search || "");
  const qArm = qp.get("arm"), qTier = qp.get("tier");
  if (qArm && !/^(|all|todos|todas|\*)$/i.test(qArm)) { ST.arm = qArm; if (byId("gArm")) byId("gArm").value = qArm; }
  if (qTier && TIER_W0[qTier]) { ST.tier = qTier; if (byId("gTier")) byId("gTier").value = qTier; }
  onEvt("gTier", "change", (e) => { ST.tier = e.target.value; ST.trOff = 0; refreshTabData(); });
  onEvt("gArm", "change", (e) => { ST.arm = e.target.value; ST.trOff = 0; ST.trSym = ""; ST.trReason = ""; ST.klines = null; refreshTabData(); });
  onEvt("btnRefresh", "click", refreshStatus);
  onEvt("btnAuto", "click", (e) => { ST.auto = !ST.auto; e.currentTarget.setAttribute("aria-pressed", ST.auto ? "true" : "false"); e.currentTarget.className = ST.auto ? "btn-ok" : ""; e.currentTarget.textContent = ST.auto ? "Auto 5s: ON" : "Auto 5s: OFF"; });
  onEvt("btnAudit", "click", copyAuditText); onEvt("btnToggleAudit", "click", toggleAuditBox);
  onEvt("kSym", "change", (e) => { ST.kSym = e.target.value; ST.klines = null; loadKlines(); });
  document.querySelectorAll(".tf-btn").forEach((b) => b.addEventListener("click", () => {
    ST.kIv = b.dataset.iv; ST.klines = null;
    document.querySelectorAll(".tf-btn").forEach((x) => x.setAttribute("aria-pressed", x === b ? "true" : "false")); loadKlines();
  }));
  onEvt("evType", "change", (e) => { ST.evType = e.target.value; loadEvents(); });
  onEvt("trSym", "change", (e) => { ST.trSym = e.target.value; ST.trOff = 0; loadTrades(); });
  onEvt("trSide", "change", (e) => { ST.trSide = e.target.value; ST.trOff = 0; loadTrades(); });
  onEvt("trReason", "change", (e) => { ST.trReason = e.target.value; ST.trOff = 0; loadTrades(); });
  onEvt("trPnl", "change", (e) => { ST.trPnl = e.target.value; ST.trOff = 0; loadTrades(); });
  onEvt("trStub", "change", (e) => { ST.trStub = e.target.value; ST.trOff = 0; loadTrades(); });
  onEvt("trSize", "change", (e) => { ST.trSize = Number(e.target.value || 50); ST.trOff = 0; loadTrades(); });
  onEvt("btnTrClear", "click", clearTradesFilters);
  onEvt("trHead", "click", (e) => {
    const btn = e.target && e.target.closest("[data-sort]");
    if (!btn) return;
    const nxt = nextSortState(ST.trSortBy, ST.trSortDir, btn.dataset.sort);
    ST.trSortBy = nxt.sortBy; ST.trSortDir = nxt.sortDir; ST.trOff = 0;
    loadTrades();
  });
  onEvt("btnTrPrev", "click", () => { ST.trOff = Math.max(0, ST.trOff - ST.trSize); loadTrades(); });
  onEvt("btnTrNext", "click", () => { if (ST.trOff + ST.trSize < ST.trTotal) { ST.trOff += ST.trSize; loadTrades(); } });
  const tabs = [...document.querySelectorAll('[role="tab"]')];
  tabs.forEach((btn, i) => {
    btn.addEventListener("click", () => activateTab(btn.dataset.tab, false));
    btn.addEventListener("keydown", (e) => {
      const k = e.key, ni = k === "ArrowRight" ? (i + 1) % tabs.length : k === "ArrowLeft" ? (i - 1 + tabs.length) % tabs.length : k === "Home" ? 0 : k === "End" ? tabs.length - 1 : -1;
      if (ni >= 0) { e.preventDefault(); activateTab(tabs[ni].dataset.tab, true); }
    });
  });
  window.addEventListener("resize", () => {
    if (ST.tab === "tab2" && ST.status) renderTab2(ST.status);
    else if (ST.tab === "tab4" && ST.fifo) drawFifoCapacityChart(byId("fifoCanvas"), ST.fifo);
    else if (ST.tab === "tab5" && ST.status) drawGoalSeriesChart(byId("goalCanvas"), ST.status.goal_100_to_150);
  });
  refreshStatus();
  if (typeof initOperatorControls === "function") initOperatorControls();
  if (window.vortexTableSort) vortexTableSort.initAll();
  setInterval(() => { if (ST.auto) refreshStatus(); }, 5000);
}
initApp();
"""

__all__ = ["APP_JS", "COMMON_JS", "LEGACY_JS"]
