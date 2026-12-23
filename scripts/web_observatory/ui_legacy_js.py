"""Vanilla JS controller for the /legacy classic observatory view with UI-01 full-history filters & sort."""

from __future__ import annotations

LEGACY_JS: str = r"""
const LEG = { arm: "M3CycleV2", tier: "Tier100", sym: "", side: "", reason: "", pnl: "", stub: "", sortBy: "ts", sortDir: "desc", size: 100, off: 0, total: 0, unfilteredTotal: 0, status: null };
function renderLegacyStatus(d) {
  LEG.status = d; LEG.tier = syncTierSelect("fTier", d, LEG.tier); LEG.arm = syncArmSelect("fArm", d, LEG.arm); renderTopbarCommon(d);
  const rawP = (d.portfolios || []).find((x) => x.arm === LEG.arm && x.tier === LEG.tier), p = rawP ? normPort(rawP) : null;
  const wOpUsd = p ? p.w_op_usd : (TIER_W0[LEG.tier] || 100);
  const mrUsd = p ? Number(p.manual_reserve_usd ?? 0) : 0;
  const open = (d.open_positions || []).filter((x) => x.arm === LEG.arm && x.tier === LEG.tier && (!LEG.sym || x.symbol === LEG.sym)).map((x) => normPos(x, wOpUsd, mrUsd));
  if (p) {
    const isMan = p.is_manual || isManualArm(p.arm);
    const vlVal = isMan ? fmtUsd(p.vault_locked_usd + mrUsd, false, 4) : fmtUsd(p.vault_locked_usd);
    const vlLbl = isMan ? "Vault (VL + F1/5)" : "VaultLocked";
    const vlSub = isMan
      ? `VL: ${fmtUsd(p.vault_locked_usd, false, 4)} + F1/5: ${fmtUsd(mrUsd, false, 4)} (${p.cycles_completed} cyc)`
      : (p.cycle_variant ? `Ciclo ${esc(p.cycle_variant)}: ${esc(p.cycle_state)} (${p.cycles_completed} flushes)` : `Fase: ${esc(p.treasury_phase || "Payback")}`);
    const uvn = upnlVsNetInfo(p);
    const cards = [
      ["OpWallet", fmtUsd(p.op_wallet_usd), "", `W_op: ${fmtUsd(p.w_op_usd)}`],
      [vlLbl, isMan ? `<span class="f15-val">${vlVal}</span>` : vlVal, "info", vlSub],
      ["E_total_MTM", fmtUsd(p.e_total_mtm_usd), clsNum(p.e_mtm_pct_w0), `${fmtNum(p.e_mtm_pct_w0, 2, true)}% vs W_0`],
      ["uPnL ($ / % Cap)", fmtUsd(p.upnl_usd, true), clsNum(p.upnl_usd), `${fmtNum(p.upnl_pct_cap, 2, true)}% Cap | Slots: ${p.active_slots || open.length}/${MAX_TOTAL_SLOTS}`],
      ["Neto Realizado", fmtUsd(p.realized_net_usd, true), clsNum(p.realized_net_usd), `Fees: ${fmtUsd(p.fees_usd)} | Fund: ${fmtUsd(p.funding_usd, true)}`],
      ["uPnL / Neto", esc(uvn.txt), uvn.cls, esc(uvn.sub)],
      ["Trades / WR / Liq", `${p.trades_closed ?? 0} (${fmtNum(p.win_rate_pct, 1)}%)`, p.liquidations > 0 ? "neg" : "pos", `Liq: ${p.liquidations} | Drift: ${p.max_abs_drift_e8 ?? 0}`],
    ];
    if (isMan) {
      cards.push(["Fondo 1/5 (Asistido)", `<span class="f15-val">${fmtUsd(mrUsd, false, 4)}</span>`, "pos", `<span class="badge b-f15">${Number(p.manual_win_mod5 || 0)}/5 wins</span> | Auto: ${fmtTargetBps(p.target_bps || 0)}`]);
    }
    byId("legKpis").innerHTML = cards.map(([l, v, c, s]) => `<div class="card"><div class="lbl">${l}</div><div class="val ${c}">${v}</div><div class="sub">${s}</div></div>`).join("");
  } else byId("legKpis").innerHTML = '<div class="card"><div class="lbl">Estado</div><div class="val mut">Esperando datos</div></div>';
  byId("openCnt").textContent = `${open.length}/${MAX_TOTAL_SLOTS}`;
  byId("openBody").innerHTML = renderOpenRows(open, "", "", false);
  if (window.vortexTableSort) vortexTableSort.applySort("tblLegOpen");
}
async function refreshLegacyStatus() {
  try { const r = await fetch("/api/status", { cache: "no-store" }); if (r.ok) renderLegacyStatus(await r.json()); } catch (e) {}
}
async function refreshLegacyTrades() {
  try {
    const res = await fetchVaultTrades(LEG.arm, LEG.tier, {
      limit: LEG.size, offset: LEG.off, symbol: LEG.sym, side: LEG.side,
      reason: LEG.reason, pnl: LEG.pnl, stub: LEG.stub, sort_by: LEG.sortBy, sort_dir: LEG.sortDir,
    });
    if (!res) return;
    const syms = res.available_symbols || (LEG.status ? getUniverse(LEG.status, LEG.arm) : []);
    LEG.sym = syncSelectOpts("fSym", syms, "(Cualquier par)", LEG.sym);
    LEG.reason = syncSelectOpts("fReason", res.available_reasons || [], "(Cualquier razon)", LEG.reason);
    LEG.total = res.filtered_total;
    LEG.unfilteredTotal = res.unfiltered_total;
    LEG.sortBy = res.sort_by;
    LEG.sortDir = res.sort_dir;
    syncSortHeaders("#legTrHead", LEG.sortBy, LEG.sortDir);
    updatePagerUi("trRange", "pgInfo", "btnPrev", "btnNext", LEG.off, LEG.size, LEG.total, res.items.length, LEG.unfilteredTotal);
    byId("trBody").innerHTML = res.items.length ? res.items.map((t) => `<tr><td class="l">${esc(fmtChile(t.ts_ns))}</td><th scope="row">${esc(t.symbol)}</th><td class="l"><span class="${t.side === "Long" ? "b-long" : "b-short"}">${esc(t.side)}</span></td><td class="l">${fmtPx(t.entry_px)} &rarr; ${fmtPx(t.exit_px)}</td><td>${fmtNum(t.fill_ratio * 100, 1)}%${t.is_stub ? '<span class="b-stub">STUB &lt;15%</span>' : ""}</td><td class="${clsNum(t.gross_usd)}">${fmtUsd(t.gross_usd, true)}</td><td>${fmtUsd(t.fee_in_usd + t.fee_out_usd)}</td><td class="${clsNum(t.net_bps)}">${fmtNum(t.net_bps, 2, true)}</td><td class="${clsNum(t.net_usd)}">${fmtUsd(t.net_usd, true)}</td><td>${fmtHms(t.hold_secs)}</td><td class="l">${esc(t.exit_reason)}</td><td class="l">${esc(t.prune_rule)}</td></tr>`).join("") : '<tr><td colspan="12" class="l mut">Sin trades cerrados para este filtro.</td></tr>';
  } catch (e) {}
}
function clearLegacyFilters() {
  LEG.sym = ""; LEG.side = ""; LEG.reason = ""; LEG.pnl = ""; LEG.stub = "";
  LEG.sortBy = "ts"; LEG.sortDir = "desc"; LEG.off = 0;
  ["fSym", "fSide", "fReason", "fPnl", "fStub"].forEach((id) => { const el = byId(id); if (el) el.value = ""; });
  refreshLegacyTrades();
}
function initLegacy() {
  const onChg = () => { LEG.off = 0; if (LEG.status) renderLegacyStatus(LEG.status); refreshLegacyTrades(); };
  onEvt("fArm", "change", (e) => { LEG.arm = e.target.value; LEG.sym = ""; LEG.reason = ""; onChg(); });
  onEvt("fTier", "change", (e) => { LEG.tier = e.target.value; LEG.reason = ""; onChg(); });
  onEvt("fSym", "change", (e) => { LEG.sym = e.target.value; onChg(); });
  onEvt("fSide", "change", (e) => { LEG.side = e.target.value; onChg(); });
  onEvt("fReason", "change", (e) => { LEG.reason = e.target.value; onChg(); });
  onEvt("fPnl", "change", (e) => { LEG.pnl = e.target.value; onChg(); });
  onEvt("fStub", "change", (e) => { LEG.stub = e.target.value; onChg(); });
  onEvt("fSize", "change", (e) => { LEG.size = Number(e.target.value || 100); onChg(); });
  onEvt("btnLegClear", "click", clearLegacyFilters);
  onEvt("legTrHead", "click", (e) => {
    const btn = e.target && e.target.closest("[data-sort]");
    if (!btn) return;
    const nxt = nextSortState(LEG.sortBy, LEG.sortDir, btn.dataset.sort);
    LEG.sortBy = nxt.sortBy; LEG.sortDir = nxt.sortDir; LEG.off = 0;
    refreshLegacyTrades();
  });
  onEvt("btnRefresh", "click", () => { refreshLegacyStatus(); refreshLegacyTrades(); });
  onEvt("btnAudit", "click", copyAuditText); onEvt("btnToggleAudit", "click", toggleAuditBox);
  onEvt("btnPrev", "click", () => { LEG.off = Math.max(0, LEG.off - LEG.size); refreshLegacyTrades(); });
  onEvt("btnNext", "click", () => { if (LEG.off + LEG.size < LEG.total) { LEG.off += LEG.size; refreshLegacyTrades(); } });
  refreshLegacyStatus(); refreshLegacyTrades();
  if (typeof initOperatorControls === "function") initOperatorControls();
  if (window.vortexTableSort) vortexTableSort.initAll();
  setInterval(refreshLegacyStatus, 5000); setInterval(refreshLegacyTrades, 10000);
}
initLegacy();
"""
