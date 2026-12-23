"""Bottom 6-column live open-positions panel for /matrix (zero extra fetches, 0 CDNs)."""
from __future__ import annotations

MATRIX_OPEN_PANEL_CSS: str = r"""
.mx-open-panel {
  flex: 1 0 auto; display: flex; flex-direction: column; gap: 6px;
  background: #0b1324; border: 1px solid var(--bd); border-radius: 8px; padding: 8px 12px;
}
.mx-open-panel [hidden] { display: none !important; }
.mx-open-hd { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px; }
.mx-open-hd-l { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.mx-open-hd h2 {
  margin: 0; font-size: 14.5px; font-weight: 800; color: var(--acc);
  border-left: 3px solid var(--acc); padding-left: 8px; letter-spacing: 0.2px;
}
.mx-open-hd .badge { font-size: 12px; padding: 3px 9px; }
.mx-open-ext {
  font-size: 11px; padding: 3px 9px; min-block-size: 26px;
  color: #cbd5e1; border-color: rgba(148, 163, 184, 0.35);
}
.mx-open-wrap {
  max-height: min(640px, 46vh); overflow-y: auto; overflow-x: auto;
  border: 1px solid var(--bd); border-radius: 7px; background: #080f1e; scrollbar-width: thin;
}
table.mx-open-table {
  width: 100%; border-collapse: separate; border-spacing: 0;
  font-size: 14px; font-variant-numeric: tabular-nums;
}
.mx-open-table thead th {
  position: sticky; top: 0; z-index: 3; background: #091120; color: #cbd5e1;
  font-size: 13.5px; font-weight: 700; text-align: right; white-space: nowrap;
  padding: 8px 12px; border-bottom: 1px solid rgba(148, 163, 184, 0.28);
}
.mx-open-table thead th.usort-th { padding: 0; }
.mx-open-table thead th .usort-btn { padding: 8px 12px; font-size: 13.5px; min-block-size: 34px; }
.mx-open-table thead th.l,
.mx-open-table tbody th.l,
.mx-open-table tbody td.l { text-align: left; }
.mx-open-table tbody th,
.mx-open-table tbody td {
  padding: 8px 12px; border-bottom: 1px solid rgba(30, 41, 59, 0.72);
  text-align: right; white-space: nowrap; vertical-align: middle;
}
.mx-open-table tbody th[scope="row"] { font-weight: 800; color: #f8fafc; }
.mx-open-table tbody tr:nth-child(even) { background: rgba(148, 163, 184, 0.035); }
.mx-open-table tbody tr:hover { background: rgba(56, 189, 248, 0.08); }
.mx-open-table .b-long {
  background: #064e3b; color: #6ee7b7; border: 1px solid rgba(52, 211, 153, 0.42);
  padding: 2px 8px; border-radius: 5px; font-size: 12.5px; font-weight: 800;
}
.mx-open-table .b-short {
  background: #7f1d1d; color: #fecaca; border: 1px solid rgba(248, 113, 113, 0.45);
  padding: 2px 8px; border-radius: 5px; font-size: 12.5px; font-weight: 800;
}
.mx-open-table .btn-manual { padding: 4px 11px; font-size: 12.5px; min-block-size: 28px; border-radius: 6px; }
.mx-open-table .badge { font-size: 12px; padding: 3px 8px; }
"""


def render_matrix_open_panel_html() -> str:
    """Return bottom 6-column live open-positions panel HTML for /matrix."""
    return (
        '<section id="mxOpenPanel" class="mx-open-panel" aria-label="Posiciones abiertas del portafolio seleccionado">\n'
        '  <div class="mx-open-hd">\n'
        '    <div class="mx-open-hd-l">\n'
        '      <h2>Posiciones Abiertas (<span id="mxOpenCnt">0/10</span>)</h2>\n'
        '      <span id="mxOpenTitle" class="badge b-manual">M4Manual &middot; Tier200</span>\n'
        '      <span id="mxOpenF15" class="badge b-f15 f15-val" hidden></span>\n'
        '    </div>\n'
        '    <a id="mxOpenLink" class="btn mx-open-ext" href="/?arm=M4Manual&amp;tier=Tier200">Abrir en / &#8599;</a>\n'
        '  </div>\n'
        '  <div class="mx-open-wrap" role="region" tabindex="0" aria-label="Tabla de posiciones abiertas del portafolio seleccionado">\n'
        '    <table id="tblMxOpen" class="mx-open-table" data-sortable="1">\n'
        '      <thead><tr>'
        '<th scope="col" class="l">Par</th>'
        '<th scope="col" class="l">Lado</th>'
        '<th scope="col">uPnL ($)</th>'
        '<th scope="col">%Cap</th>'
        '<th scope="col">Edad</th>'
        '<th scope="col" class="l">Accion</th>'
        '</tr></thead>\n'
        '      <tbody id="mxOpenBody"><tr><td colspan="6" class="l mut">Cargando posiciones abiertas...</td></tr></tbody>\n'
        '    </table>\n'
        '  </div>\n'
        '</section>'
    )


MATRIX_OPEN_PANEL_JS: str = r"""
const MX_OPEN = { arm: "M4Manual", tier: "Tier200", lastSig: "" };
const _MX_SEL_KEY = "vortex_mx_sel";

function _saveMatrixSelection() {
  try {
    if (typeof sessionStorage !== "undefined") {
      sessionStorage.setItem(_MX_SEL_KEY, JSON.stringify({ arm: MX_OPEN.arm, tier: MX_OPEN.tier }));
    }
  } catch (e) {}
}

function syncMatrixCellSelection() {
  if (typeof MX === "undefined" || !MX.cells) return;
  Object.values(MX.cells).forEach((slot) => {
    if (!slot || !slot.td || !slot.td.classList) return;
    const on = slot.td.dataset.arm === MX_OPEN.arm && slot.td.dataset.tier === MX_OPEN.tier;
    slot.td.classList.toggle("mx-cell-sel", on);
  });
}

function initMatrixOpenPanel() {
  try {
    if (typeof sessionStorage !== "undefined") {
      const raw = sessionStorage.getItem(_MX_SEL_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (parsed && typeof parsed.arm === "string" && parsed.arm && typeof parsed.tier === "string" && parsed.tier) {
          MX_OPEN.arm = parsed.arm;
          MX_OPEN.tier = parsed.tier;
        }
      }
    }
  } catch (e) {}
  onEvt("mxOpenLink", "click", (e) => {
    if (e && e.preventDefault) e.preventDefault();
    if (typeof openDetail === "function") openDetail(MX_OPEN.arm, MX_OPEN.tier);
  });
}

function selectMatrixPortfolio(arm, tier, ev) {
  if (ev && ev.target && ev.target.closest && ev.target.closest("button, a, input, select, .stp-box")) return;
  const nextArm = String(arm || "").trim(), nextTier = String(tier || "").trim();
  if (!nextArm || !nextTier) return;
  MX_OPEN.arm = nextArm;
  MX_OPEN.tier = nextTier;
  _saveMatrixSelection();
  syncMatrixCellSelection();
  if (typeof MX !== "undefined" && MX.status) renderMatrixOpenPanel(MX.status);
}

function _buildMxOpenAction(arm, tier, p, cc, mr, rCov, sf) {
  if (!isManualArm(arm)) return '<span class="badge b-univ">Auto</span>';
  const sf4 = fmtUsd(sf, false, 4);
  if (!rCov) {
    return `<button type="button" class="btn-manual" disabled title="Falta ${sf4} en F1/5">Cerrar (Falta ${sf4})</button>`;
  }
  const lossArg = cc > 1e-9 ? cc.toFixed(4) : "0";
  const click = `manualClosePos('${esc(arm)}','${esc(tier)}','${esc(p.symbol)}','${esc(p.side)}',event,${lossArg},${mr.toFixed(4)})`;
  const covBadge = cc > 1e-9 ? '<span class="badge b-cov">CUBIERTO F1/5</span> ' : "";
  return `${covBadge}<button type="button" class="btn-manual" onclick="${click}">Cerrar</button>`;
}

function renderMatrixOpenPanel(d) {
  const ports = (d && Array.isArray(d.portfolios)) ? d.portfolios : [];
  let port = ports.find((p) => p.arm === MX_OPEN.arm && p.tier === MX_OPEN.tier) || null;
  if (!port && ports.length) {
    port = ports.find((p) => p.arm === "M4Manual" && p.tier === "Tier200") || ports[0];
    if (port) {
      MX_OPEN.arm = port.arm;
      MX_OPEN.tier = port.tier;
    }
  }
  syncMatrixCellSelection();
  const arm = port ? port.arm : MX_OPEN.arm;
  const tier = port ? port.tier : MX_OPEN.tier;
  const isMan = isManualArm(arm) || Boolean(port && port.is_manual);
  const mr = port ? Number(port.manual_reserve_usd ?? (port.manual_reserve_e8 != null ? port.manual_reserve_e8 / 1e8 : 0)) : 0;
  const mod5 = port ? Number(port.manual_win_mod5 || 0) : 0;
  const wOp = port ? Number(port.w_op_usd ?? (port.w_op_e8 != null ? port.w_op_e8 / 1e8 : (port.op_wallet_usd ?? TIER_W0[tier] ?? 100))) : (TIER_W0[tier] || 100);
  const openList = (port && Array.isArray(port.open_positions)) ? port.open_positions : [];
  const meta = getArmMetaUi(d, arm);

  const cntEl = byId("mxOpenCnt");
  const cntTxt = `${openList.length}/${MAX_TOTAL_SLOTS}`;
  if (cntEl && cntEl.textContent !== cntTxt) cntEl.textContent = cntTxt;

  const titleEl = byId("mxOpenTitle");
  if (titleEl) {
    const tCls = `badge ${badgeClassForVariant(meta.variant)}`;
    const tTxt = `${arm} \u00b7 ${tier}`;
    if (titleEl.className !== tCls) titleEl.className = tCls;
    if (titleEl.textContent !== tTxt) titleEl.textContent = tTxt;
  }

  const f15El = byId("mxOpenF15");
  if (f15El) {
    if (isMan) {
      const fTxt = fmtF15Summary(mr, mod5, true);
      if (f15El.hidden) f15El.hidden = false;
      if (f15El.textContent !== fTxt) f15El.textContent = fTxt;
    } else if (!f15El.hidden || f15El.textContent) {
      f15El.hidden = true;
      f15El.textContent = "";
    }
  }

  const linkEl = byId("mxOpenLink");
  const href = `/?arm=${encodeURIComponent(arm)}&tier=${encodeURIComponent(tier)}`;
  if (linkEl && linkEl.getAttribute("href") !== href) linkEl.setAttribute("href", href);

  const rowsData = openList.map((p) => {
    const upnl = p.upnl_usd != null ? Number(p.upnl_usd) : Number(p.upnl_e8 || 0) / 1e8;
    const pctCap = p.upnl_pct_cap != null ? Number(p.upnl_pct_cap) : (wOp > 0 ? (upnl / wOp) * 100 : 0);
    const ageSecs = Number(p.age_secs ?? p.hold_secs ?? 0);
    const cc = p.close_cost_taker_usd != null ? Number(p.close_cost_taker_usd)
      : (p.close_cost_taker_e8 != null ? Number(p.close_cost_taker_e8) / 1e8 : Math.max(0, -upnl));
    const rCov = p.reserve_covered != null ? Boolean(p.reserve_covered) : (cc <= mr + 1e-9);
    const sf = p.reserve_shortfall_usd != null ? Number(p.reserve_shortfall_usd)
      : (p.reserve_shortfall_e8 != null ? Number(p.reserve_shortfall_e8) / 1e8 : Math.max(0, cc - mr));
    return { p, upnl, pctCap, ageSecs, cc, rCov, sf };
  });

  const sig = `${arm}|${tier}|${isMan ? 1 : 0}|${mr.toFixed(4)}|` + rowsData.map((x) => (
    `${x.p.symbol}:${x.p.side}:${x.upnl.toFixed(4)}:${x.pctCap.toFixed(2)}:${Math.floor(x.ageSecs)}:${x.rCov ? 1 : 0}:${x.cc.toFixed(4)}:${x.sf.toFixed(4)}`
  )).join(";");
  if (MX_OPEN.lastSig === sig) return;
  MX_OPEN.lastSig = sig;

  const body = byId("mxOpenBody");
  if (!body) return;
  body.innerHTML = rowsData.length ? rowsData.map(({ p, upnl, pctCap, ageSecs, cc, rCov, sf }) => (
    `<tr><th scope="row" class="l">${esc(p.symbol)}</th>`
    + `<td class="l"><span class="${p.side === "Long" ? "b-long" : "b-short"}">${esc(p.side)}</span></td>`
    + `<td class="${clsNum(upnl)}">${fmtUsd(upnl, true, 4)}</td>`
    + `<td class="${clsNum(pctCap)}">${fmtNum(pctCap, 2, true)}%</td>`
    + `<td>${fmtHms(ageSecs)}</td>`
    + `<td class="l">${_buildMxOpenAction(arm, tier, p, cc, mr, rCov, sf)}</td></tr>`
  )).join("") : `<tr><td colspan="6" class="l mut">Sin posiciones abiertas en ${esc(arm)} &middot; ${esc(tier)}.</td></tr>`;

  if (window.vortexTableSort) vortexTableSort.applySort("tblMxOpen");
}
"""

__all__ = ["MATRIX_OPEN_PANEL_CSS", "MATRIX_OPEN_PANEL_JS", "render_matrix_open_panel_html"]
