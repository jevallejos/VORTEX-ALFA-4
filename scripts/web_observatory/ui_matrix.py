"""Standalone fullscreen /matrix command matrix HTML/CSS/JS renderer (100vw x 100vh, 0 CDNs)."""
from __future__ import annotations

from .ui_app_js import COMMON_JS
from .ui_arm_tooltips import ARM_TOOLTIP_CSS, ARM_TOOLTIP_JS
from .ui_matrix_css import MATRIX_CSS
from .ui_matrix_open_panel import MATRIX_OPEN_PANEL_CSS, MATRIX_OPEN_PANEL_JS, render_matrix_open_panel_html
from .ui_operator_controls import OPERATOR_CTRL_CSS, OPERATOR_CTRL_JS, render_operator_bar_html
from .ui_table_sort import TABLE_SORT_CSS, TABLE_SORT_JS

MATRIX_JS: str = r"""
const MX = { auto: true, busy: false, status: null, sig: "", cells: Object.create(null) };
function mxBg(pct) {
  const n = Number(pct || 0);
  const a = Math.min(0.24, Math.abs(n) / 55 + 0.06);
  if (n > 0.001) return `linear-gradient(180deg, rgba(16, 185, 129, ${a.toFixed(2)}), rgba(15, 23, 42, 0.94))`;
  if (n < -0.001) return `linear-gradient(180deg, rgba(248, 113, 113, ${a.toFixed(2)}), rgba(15, 23, 42, 0.94))`;
  return "#0f172a";
}
function openDetail(arm, tier) {
  const target = `/?arm=${encodeURIComponent(arm)}&tier=${encodeURIComponent(tier)}`;
  try {
    if (window.opener && !window.opener.closed) {
      window.opener.location.href = target;
      window.opener.focus();
      return;
    }
  } catch (e) {}
  window.location.href = target;
}
function buildMatrixCellParts(arm, tier, c, isCycle) {
  const meta = getArmMetaUi(MX.status, arm);
  const isMan = isManualArm(arm) || Boolean(c.is_manual);
  const isCycArm = Boolean(isCycle || isMan);
  const totPct = Number(c.e_mtm_pct_w0 ?? c.mtm_pct ?? 0);
  const totNet = Number(c.realized_net_usd ?? c.net_usd ?? 0);
  const totTrades = Number(c.trades_closed ?? 0);
  const totWr = Number(c.win_rate_pct ?? 0);
  const totLiq = Number(c.liquidations ?? c.liquidations_count ?? 0);
  const totSs = Number(c.storm_shield_vetoes ?? (c.vetoes && c.vetoes.storm_shield) ?? 0);
  const totDd = Number(c.dir_drift_vetoes ?? (c.vetoes && c.vetoes.dir_drift) ?? 0);
  const pct = isCycArm ? Number(c.cycle_mtm_pct ?? totPct) : totPct;
  const dispNet = isCycArm ? Number(c.cycle_realized_net_usd ?? (c.cycle_realized_net_e8 != null ? Number(c.cycle_realized_net_e8) / 1e8 : totNet)) : totNet;
  const dispTrades = isCycArm ? Number(c.cycle_trades_closed ?? totTrades) : totTrades;
  const dispWr = isCycArm ? Number(c.cycle_win_rate_pct ?? totWr) : totWr;
  const dispLiq = isCycArm ? Number(c.cycle_liquidations ?? totLiq) : totLiq;
  const dispSs = isCycArm ? Number(c.cycle_a24_vetoes ?? totSs) : totSs;
  const dispDd = isCycArm ? Number(c.cycle_dd_vetoes ?? totDd) : totDd;
  const retCls = pct > 0.001 ? "mx-ret-pos" : (pct < -0.001 ? "mx-ret-neg" : "mx-ret-flat");
  const uvn = isCycArm ? upnlVsNetInfo(c, dispNet) : upnlVsNetInfo(c);
  const isFort = Boolean(c.is_fortress || c.uses_storm_shield || meta.usesSS || meta.variant === "V3 Fortress");
  const isTgt = Boolean(c.is_target || meta.isTarget || Number(c.target_bps || 0) > 0);
  const isDd = Boolean(c.uses_dir_drift || meta.usesDD || totDd > 0 || dispDd > 0);
  const mrUsd = Number(c.manual_reserve_usd ?? 0);
  const vlTotalF15 = Number(c.vault_locked_usd || 0) + mrUsd;
  const vlHtml = isMan
    ? `<span class="mx-vl-f15" title="VaultLocked (${fmtUsd(c.vault_locked_usd, false, 4)}) + F1/5 (${fmtUsd(mrUsd, false, 4)})">&#128274; ${fmtUsd(vlTotalF15, false, 4)}</span>`
    : (c.vault_locked_usd > 0.0001
      ? `<span class="mx-vl" title="VaultLocked">&#128274; ${fmtUsd(c.vault_locked_usd, false, 2)}</span>`
      : "");
  let cycTxt = "Ref";
  let cycCls = "mut";
  if (isCycArm) {
    if (c.liq_debt_usd > 0.0001) { cycTxt = `Debt:${fmtUsd(c.liq_debt_usd, false, 2)}`; cycCls = "neg"; }
    else if (isMan) {
      const tb = Number(c.target_bps || 0);
      cycTxt = tb > 0 ? `AUTO ${fmtTargetBps(tb)} #${c.cycles_completed}` : (c.cycles_completed > 0 ? `MANUAL #${c.cycles_completed}` : "MANUAL");
      cycCls = "warn";
    } else if (isTgt) {
      const tgtLbl = fmtTargetPct(c.target_bps);
      cycTxt = c.cycles_completed > 0 ? `${tgtLbl} #${c.cycles_completed}` : `Tgt ${tgtLbl}`;
      cycCls = "info";
    } else if (c.cycle_state === "WATCHING") { cycTxt = `${fmtNum(c.ratio_pct, 1)}%/${fmtNum(c.theta_pct, 0)}%`; cycCls = "info"; }
    else if (c.cycle_state === "LOCKED_24H") { cycTxt = "LOCK"; cycCls = "mut"; }
    else { cycTxt = c.cycle_state || "CYCLE"; cycCls = "info"; }
  }
  const cycCellHtml = `<span class="mx-pair" title="Ciclos cerrados"><span class="mx-k">Cyc</span><span class="b-cyc-arm">${Number(c.cycles_completed || 0)}</span></span>`;
  const f15Html = isMan
    ? `<span class="mx-f15" title="Fondo 1/5 asistido">${fmtF15Summary(mrUsd, c.manual_win_mod5)}</span>`
    : "";
  const a24Title = isCycArm ? `A2.4 StormShield Vetoes (Ciclo: ${dispSs} | Total corrida: ${totSs})` : "A2.4 StormShield Vetoes";
  const ddTitle = isCycArm ? `EXP_05 DirDrift Vetoes (Ciclo: ${dispDd} | Total corrida: ${totDd})` : "EXP_05 DirDrift Vetoes";
  const a24Html = (isFort || totSs > 0 || dispSs > 0)
    ? `<span class="mx-pair mx-a24" title="${esc(a24Title)}"><span class="mx-k">A2.4</span><span class="mx-v ${dispSs > 0 ? "warn" : "mut"}">${dispSs}</span></span>`
    : "";
  const ddHtml = isDd
    ? `<span class="mx-pair mx-a24" title="${esc(ddTitle)}"><span class="mx-k">DD</span><span class="mx-v ${dispDd > 0 ? "warn" : "mut"}">${dispDd}</span></span>`
    : "";
  const retTitle = isCycArm ? ` title="${esc(`Total corrida: ${fmtNum(totPct, 2, true)}% | Ciclo vs W_base: ${fmtNum(pct, 2, true)}%`)}"` : "";
  const netTitle = isCycArm ? ` title="${esc(`Neto total corrida: ${fmtUsd(totNet, true, 2)}`)}"` : "";
  const trTitle = isCycArm ? ` title="${esc(`Total corrida: ${totTrades} (${fmtNum(totWr, 0)}%)`)}"` : "";
  const liqTitle = isCycArm ? ` title="${esc(`Total corrida: ${totLiq}`)}"` : "";
  const upnlCap = `${fmtUsd(c.upnl_usd, true, 2)} (${fmtNum(c.upnl_pct_cap, 2, true)}%)`;
  const topHtml = `<div class="mx-cell-hd"><span class="mx-hd-l"><span class="mx-eq">${fmtUsd(c.e_total_mtm_usd, false, 2)}</span><span class="mx-ret ${retCls}"${retTitle}>${fmtNum(pct, 2, true)}%</span></span><span class="mx-hd-r" title="Operating Wallet (OpW)"><span class="mx-k">OpW</span><span class="mx-wal-top">${fmtUsd(c.op_wallet_usd, false, 2)}</span></span></div>`
    + `<div class="mx-kv">`
    + `<div class="mx-pair"><span class="mx-k">Vault</span>${vlHtml || '<span class="mx-v mut">$0.00</span>'}</div>`
    + `<div class="mx-pair"${netTitle}><span class="mx-k">Neto</span><span class="mx-v ${clsNum(dispNet)}">${fmtUsd(dispNet, true, 2)}</span></div>`
    + `<div class="mx-pair"><span class="mx-k">uPnL</span><span class="mx-v ${clsNum(c.upnl_usd)}">${esc(upnlCap)}</span></div>`
    + `<div class="mx-pair" title="${esc(uvn.title)}"><span class="mx-k">uPnL/Net</span><span class="mx-v ${uvn.cls}">${esc(uvn.txt)}</span></div>`
    + `</div>`;
  const footHtml = `<span class="mx-pair"${trTitle}><span class="mx-k">T</span><span class="mx-v">${dispTrades} (${fmtNum(dispWr, 0)}%)</span></span>`
    + `<span class="mx-pair"><span class="mx-k">Slots</span><span class="mx-v">${c.active_slots} (${c.active_longs}/${c.active_shorts})</span></span>`
    + `<span class="mx-pair"${liqTitle}><span class="mx-k">Liq</span><span class="mx-v ${dispLiq > 0 ? "mx-liq-bad" : ""}">${dispLiq}</span></span>`
    + `<span class="mx-pair"><span class="mx-k">Est</span><span class="mx-v ${cycCls}">${esc(cycTxt)}</span></span>`
    + `${cycCellHtml}${f15Html}${a24Html}${ddHtml}`;
  return { hasLiq: dispLiq > 0, isMan, bg: mxBg(pct), topHtml, footHtml };
}
function rebuildMatrixSkeleton(d, arms, tiers, sig) {
  if (typeof hideArmTip === "function") hideArmTip();
  const dimTxt = `${arms.length}\u00d7${tiers.length}`;
  if (byId("mxDim")) byId("mxDim").textContent = dimTxt;
  document.title = `Matriz de Mando ${arms.length}x${tiers.length} // VORTEX-ALFA-4.3`;
  if (byId("mxHead")) {
    byId("mxHead").innerHTML = `<th scope="col" class="mx-th-arm">Brazo / Familia (${arms.length}x${tiers.length})</th>`
      + tiers.map((t) => `<th scope="col">${esc(t)} <span class="mx-th-cap">(${esc(TIER_LBL[t] || t)})</span></th>`).join("");
  }
  const body = byId("mxBody");
  if (!body) return;
  let prevFam = "";
  body.innerHTML = arms.map((arm, idx) => {
    const m = getArmMetaUi(d, arm);
    const sepCls = idx > 0 && m.fam !== prevFam ? ' class="mx-fam-sep"' : "";
    const grpHtml = m.fam !== prevFam
      ? `<tr class="mx-grp-row" data-group="${esc(m.fam)}"><th colspan="${tiers.length + 1}"><div class="mx-grp-bar"><span>GRUPO ${esc(m.fam)} &bull; ${esc(m.univ)}</span><span id="mxGrpCyc-${esc(m.fam)}" class="badge b-cyc">Ciclos ${esc(m.fam)}: 0</span></div></th></tr>`
      : "";
    prevFam = m.fam;
    const vCls = badgeClassForVariant(m.variant);
    const isMan = isManualArm(arm) || m.variant === "MANUAL";
    const rowEdge = idx < 2 ? "top" : (idx >= arms.length - 2 ? "bottom" : "");
    const rowHd = `<th scope="row" class="mx-row-hd mx-row-hd-hover" data-arm="${esc(arm)}" tabindex="0"><div class="mx-arm-top"><span class="mx-arm-code">${esc(m.code)}</span><span class="mx-arm-canon">/ ${esc(arm)}</span></div><div class="mx-arm-tags"><span class="badge mx-tag ${vCls}">${esc(m.variant)}</span><span class="badge mx-tag b-univ">${esc(m.fam)} &bull; ${esc(m.univ)}</span><span class="badge mx-tag b-cyc-arm" data-arm-cyc="${esc(arm)}">Cyc: 0</span></div></th>`;
    const cellsHtml = tiers.map((t, colIdx) => `<td class="mx-cell${isMan ? " mx-cell-manual" : ""}" data-arm="${esc(arm)}" data-tier="${esc(t)}" data-col="${colIdx}" data-row-edge="${rowEdge}" tabindex="0" role="button" onclick="selectMatrixPortfolio('${esc(arm)}','${esc(t)}',event)" onkeydown="if(event.target===this&&(event.key==='Enter'||event.key===' ')){event.preventDefault();selectMatrixPortfolio('${esc(arm)}','${esc(t)}',event);}"><div class="mx-cell-top"></div><div class="mx-foot"><span class="mx-foot-dyn"></span>${isMan ? `${renderManualStepperHtml(arm, t, 0)} ${renderManualCycleBtn(arm, t)}` : ""}</div></td>`).join("");
    return `${grpHtml}<tr data-arm="${esc(arm)}"${sepCls}>${rowHd}${cellsHtml}</tr>`;
  }).join("");
  MX.cells = Object.create(null);
  body.querySelectorAll("td.mx-cell[data-arm][data-tier]").forEach((td) => {
    MX.cells[`${td.dataset.arm}|${td.dataset.tier}`] = {
      td, top: td.querySelector(".mx-cell-top"), foot: td.querySelector(".mx-foot-dyn"),
      hasLiq: false, isMan: td.classList.contains("mx-cell-manual"), bg: "", topHtml: "", footHtml: "",
    };
  });
  MX.sig = sig;
}
function renderMatrix(d) {
  renderTopbarCommon(d);
  const srcB = byId("srcBadge");
  if (srcB) {
    const isRam = d.live_source === "ram_1hz";
    const sCls = isRam ? "badge b-ok" : "badge b-univ";
    const sTxt = isRam ? "1 Hz RAM" : "60s Vault";
    if (srcB.className !== sCls) srcB.className = sCls;
    if (srcB.textContent !== sTxt) srcB.textContent = sTxt;
  }
  const arms = getActiveArms(d);
  const tiers = getActiveTiers(d);
  const clkEl = byId("mxClock"), clkTxt = fmtUptimeDhm(d.uptime_secs, d.elapsed_h);
  if (clkEl && clkEl.textContent !== clkTxt) clkEl.textContent = clkTxt;
  const sig = arms.join(",") + "|" + tiers.join(",");
  if (MX.sig !== sig) rebuildMatrixSkeleton(d, arms, tiers, sig);
  const cycT = computeCycleTotalsUi(d);
  Object.entries(cycT.by_group || {}).forEach(([gk, gv]) => {
    const gel = byId(`mxGrpCyc-${gk}`);
    if (gel) gel.textContent = `Ciclos ${gk}: ${gv || 0}`;
  });
  arms.forEach((arm) => {
    const ael = document.querySelector(`[data-arm-cyc="${arm}"]`);
    if (ael) ael.textContent = `Cyc: ${(cycT.by_arm && cycT.by_arm[arm]) || 0}`;
  });
  const portByKey = {}, hmCellByKey = {};
  (d.portfolios || []).forEach((p) => { portByKey[`${p.arm}|${p.tier}`] = p; });
  (d.heatmap || []).forEach((row) => {
    (row.cells || []).forEach((cell) => { hmCellByKey[`${row.arm}|${cell.tier}`] = { ...cell, arm: row.arm, short: row.short }; });
  });
  arms.forEach((arm) => {
    const m = getArmMetaUi(d, arm);
    const isCyc = m.variant !== "Ref";
    tiers.forEach((t) => {
      const slot = MX.cells[`${arm}|${t}`];
      if (!slot) return;
      const raw = portByKey[`${arm}|${t}`] || hmCellByKey[`${arm}|${t}`] || { arm, tier: t, w0_usd: TIER_W0[t] || 100 };
      const c = normPort(raw);
      const parts = buildMatrixCellParts(arm, t, c, isCyc || Boolean(c.cycle_variant));
      if (parts.isMan) syncManualStepper(arm, t, c.target_bps);
      if (slot.hasLiq !== parts.hasLiq) { slot.td.classList.toggle("mx-has-liq", parts.hasLiq); slot.hasLiq = parts.hasLiq; }
      if (slot.isMan !== parts.isMan) { slot.td.classList.toggle("mx-cell-manual", parts.isMan); slot.isMan = parts.isMan; }
      if (slot.bg !== parts.bg) { slot.td.style.setProperty("--mx-bg", parts.bg); slot.bg = parts.bg; }
      if (slot.topHtml !== parts.topHtml) { slot.top.innerHTML = parts.topHtml; slot.topHtml = parts.topHtml; }
      if (slot.footHtml !== parts.footHtml) { slot.foot.innerHTML = parts.footHtml; slot.footHtml = parts.footHtml; }
    });
  });
  if (typeof renderMatrixOpenPanel === "function") renderMatrixOpenPanel(d);
}
async function refreshMatrix() {
  if (MX.busy) return;
  MX.busy = true;
  try {
    const r = await fetch("/api/matrix", { cache: "no-store" });
    if (!r.ok) throw new Error("HTTP " + r.status);
    MX.status = await r.json();
    renderMatrix(MX.status);
  } catch (e) {
    if (byId("stBadge")) { byId("stBadge").className = "badge b-bad"; byId("stBadge").textContent = "OFFLINE"; }
  } finally {
    MX.busy = false;
  }
}
function updateFsButton() {
  const btn = byId("btnFullscreen");
  if (!btn) return;
  const on = Boolean(document.fullscreenElement);
  btn.setAttribute("aria-pressed", on ? "true" : "false");
  btn.textContent = on ? "Salir Pantalla Completa (F11)" : "Pantalla Completa (F11)";
}
async function toggleFullscreen() {
  try {
    if (!document.fullscreenElement) await document.documentElement.requestFullscreen();
    else await document.exitFullscreen();
  } catch (e) {}
  updateFsButton();
}
function initMatrix() {
  onEvt("btnFullscreen", "click", toggleFullscreen);
  document.addEventListener("fullscreenchange", updateFsButton);
  onEvt("btnRefresh", "click", refreshMatrix);
  onEvt("btnAuto", "click", (e) => {
    MX.auto = !MX.auto;
    e.currentTarget.setAttribute("aria-pressed", MX.auto ? "true" : "false");
    e.currentTarget.className = MX.auto ? "btn-ok" : "";
    e.currentTarget.textContent = MX.auto ? "Auto 1s: ON" : "Auto 1s: PAUSA";
    if (MX.auto && !document.hidden) refreshMatrix();
  });
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden && MX.auto) refreshMatrix();
  });
  if (typeof initArmTooltips === "function") initArmTooltips();
  if (typeof initOperatorControls === "function") initOperatorControls();
  if (typeof initMatrixOpenPanel === "function") initMatrixOpenPanel();
  if (window.vortexTableSort) vortexTableSort.initAll();
  refreshMatrix();
  setInterval(() => { if (MX.auto && !document.hidden) refreshMatrix(); }, 1000);
}
initMatrix();
"""


def render_matrix_html() -> str:
    """Return standalone fullscreen 100vw x 100vh command matrix HTML for GET /matrix."""
    return (
        '<!doctype html>\n<html lang="es">\n<head>\n'
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
        '<meta name="color-scheme" content="dark">\n'
        '<title>Matriz de Mando 16x4 // VORTEX-ALFA-4.3</title>\n'
        f'<style>{MATRIX_CSS}\n{OPERATOR_CTRL_CSS}\n{ARM_TOOLTIP_CSS}\n{TABLE_SORT_CSS}\n{MATRIX_OPEN_PANEL_CSS}</style>\n</head>\n<body>\n'
        '<div class="mx-shell">\n'
        '  <header class="mx-top">\n'
        '    <div class="mx-brand">\n'
        '      <h1>Matriz de Mando <span id="mxDim">16&times;4</span></h1>\n'
        '      <span id="mxClock" class="mx-clock">0d 00h 00m</span>\n'
        '      <span id="stBadge" class="badge b-warn">WAITING</span>\n'
        '      <span id="driftBadge" class="badge b-ok">DRIFT_E8: 0</span>\n'
        '      <span id="srcBadge" class="badge b-univ">60s Vault</span>\n'
        '      <span id="verBanner" class="badge b-info">VORTEX-ALFA-4.3 | M_cum=344 | t_crit=4.1806</span>\n'
        '      <span id="manualStatusMsg" class="badge b-lock"></span>\n'
        '      <span id="metaLine" class="mx-meta">Conectando a /api/matrix...</span>\n'
        '    </div>\n'
        '    <div class="mx-ctrls">\n'
        '      <button type="button" id="btnFullscreen" class="btn-fs" aria-pressed="false">Pantalla Completa (F11)</button>\n'
        '      <button type="button" id="btnRefresh">Actualizar</button>\n'
        '      <button type="button" id="btnAuto" class="btn-ok" aria-pressed="true">Auto 1s: ON</button>\n'
        '      <a class="btn" href="/">Observatorio /</a>\n'
        '      <a class="btn btn-alt" href="/legacy">/legacy</a>\n'
        '    </div>\n'
        '  </header>\n'
        f'  {render_operator_bar_html()}'
        '  <main class="mx-grid-wrap" aria-label="Matriz de mando fullscreen">\n'
        '    <table class="mx-table">\n'
        '      <thead><tr id="mxHead"><th scope="col" class="mx-th-arm">Brazo / Familia</th></tr></thead>\n'
        '      <tbody id="mxBody"><tr><td class="mut" style="padding:12px">Cargando Matriz de Mando...</td></tr></tbody>\n'
        '    </table>\n'
        '  </main>\n'
        f'  {render_matrix_open_panel_html()}\n'
        '  <div id="mxArmTip" class="mx-tip" role="tooltip" hidden></div>\n'
        '</div>\n'
        f'<script>{COMMON_JS}\n{OPERATOR_CTRL_JS}\n{TABLE_SORT_JS}\n{ARM_TOOLTIP_JS}\n{MATRIX_OPEN_PANEL_JS}\n{MATRIX_JS}\n</script>\n'
        '</body>\n</html>\n'
    )


__all__ = ["MATRIX_CSS", "MATRIX_JS", "render_matrix_html"]
