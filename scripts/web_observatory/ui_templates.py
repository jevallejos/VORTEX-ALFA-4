"""Standalone offline HTML templates for / (5-tab observatory) and /legacy."""

from __future__ import annotations

from .ui_app_js import APP_JS, COMMON_JS, LEGACY_JS
from .ui_charts_js import CHARTS_JS
from .ui_styles import COMMON_CSS

_TIERS: tuple[tuple[str, str], ...] = (
    ("Micro64", "$64 (Micro64)"),
    ("Tier200", "$200 (Tier200)"),
    ("Tier500", "$500 (Tier500)"),
    ("Tier1000", "$1,000 (Tier1000)"),
    ("Control2000", "$2,000 (Control2000)"),
)

_ARMS: tuple[tuple[str, str], ...] = (
    ("M0Gen2Sv", "M0 - M0Gen2Sv"),
    ("M1M2SteroidsHiVol", "M1 - M1M2SteroidsHiVol"),
    ("M2GreenOptSv", "M2 - M2GreenOptSv"),
    ("M3M2Steroids12", "M3 - M3M2Steroids12"),
    ("M4M2Steroids18", "M4 - M4M2Steroids18"),
)


def _options(items: tuple[tuple[str, str], ...], default_val: str) -> str:
    return "".join(
        f'<option value="{k}"{" selected" if k == default_val else ""}>{lbl}</option>'
        for k, lbl in items
    )


def _head(title: str) -> str:
    return (
        '<!doctype html>\n<html lang="es">\n<head>\n'
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
        '<meta name="color-scheme" content="dark">\n'
        f"<title>{title}</title>\n"
        f"<style>{COMMON_CSS}</style>\n</head>\n<body>\n"
        '<a href="#mainContent" class="skip-link">Saltar al contenido</a>\n'
    )


def _audit_box() -> str:
    return (
        '<section id="auditBox" class="card-sec" hidden>\n'
        '<div class="sec-head"><h2>Reporte Forense Completo</h2>'
        '<button type="button" class="btn-primary" onclick="copyAuditText()">Copiar de nuevo</button></div>\n'
        '<pre id="auditPre">(clic en Ver Reporte o Copiar Auditoria)</pre>\n'
        "</section>\n"
    )


def render_dashboard_html() -> str:
    """Return full standalone offline HTML for the 5-tab V1.3 observatory (/)."""
    tier_opts = _options(_TIERS, "Micro64")
    arm_opts = _options(_ARMS, "M3M2Steroids12")
    body = f"""{_head("VORTEX-ALFA-3 V1.3 // Observatorio Forense (:8793)")}
<header class="topbar">
  <div class="brand">
    <h1>VORTEX-ALFA-3 V1.3 // OBSERVATORIO FORENSE :8793</h1>
    <div class="meta-row">
      <span id="stBadge" class="badge b-warn">WAITING</span>
      <span id="driftBadge" class="badge b-ok">DRIFT_E8: 0</span>
      <span id="metaLine">Conectando a /api/status...</span>
    </div>
  </div>
  <div class="controls">
    <label class="ctrl-lbl" for="gTier">Capital:
      <select id="gTier">{tier_opts}</select>
    </label>
    <label class="ctrl-lbl" for="gArm">Brazo de Detalle:
      <select id="gArm">{arm_opts}</select>
    </label>
    <button type="button" id="btnRefresh">Actualizar</button>
    <button type="button" id="btnAuto" class="btn-ok" aria-pressed="true">Auto 5s: ON</button>
    <button type="button" id="btnAudit" class="btn-primary">Copiar Auditoria</button>
    <button type="button" id="btnToggleAudit">Ver Reporte</button>
    <a class="btn btn-alt" href="/legacy">Vista Clasica /legacy</a>
  </div>
</header>
{_audit_box()}
<main id="mainContent">
  <div role="tablist" aria-label="Vistas del Observatorio Forense" class="tablist">
    <button type="button" role="tab" id="t-tab1" aria-selected="true" tabindex="0" data-tab="tab1">1. Centro de Mando (5x5)</button>
    <button type="button" role="tab" id="t-tab2" aria-selected="false" tabindex="-1" data-tab="tab2">2. Velas OHLC y Posiciones</button>
    <button type="button" role="tab" id="t-tab3" aria-selected="false" tabindex="-1" data-tab="tab3">3. Tesoreria A+ y Poda</button>
    <button type="button" role="tab" id="t-tab4" aria-selected="false" tabindex="-1" data-tab="tab4">4. Trades y Capacidad FIFO</button>
    <button type="button" role="tab" id="t-tab5" aria-selected="false" tabindex="-1" data-tab="tab5">5. Meta $64-&gt;$95 y Epistemica</button>
  </div>

  <section role="tabpanel" id="p-tab1" aria-labelledby="t-tab1">
    <div class="card-sec">
      <div class="sec-head">
        <h2>Comparativa 5 Brazos Independientes &mdash; <span id="t1CapLbl">Micro64 ($64)</span></h2>
        <span class="sub">Clic en una fila para seleccionar ese brazo</span>
      </div>
      <div tabindex="0" role="region" aria-label="Tabla de 5 brazos por capital" class="table-wrap">
        <table>
          <thead><tr>
            <th scope="col" class="l">Brazo</th><th scope="col">OpWallet ($)</th><th scope="col">VaultLocked ($)</th>
            <th scope="col">uPnL ($ / % Cap)</th><th scope="col">E_total_MTM ($ / %)</th><th scope="col">Neto Realizado ($)</th>
            <th scope="col">Trades</th><th scope="col">WinRate</th><th scope="col">Liq</th>
            <th scope="col">Slots (L/S)</th><th scope="col">Drift</th>
          </tr></thead>
          <tbody id="armsBody"></tbody>
        </table>
      </div>
    </div>
    <div class="card-sec">
      <div class="sec-head">
        <h2>Matriz Heatmap 5x5 (5 Brazos &times; 5 Capitales)</h2>
        <span class="sub">Clic en cualquier celda para saltar a (Brazo, Capital)</span>
      </div>
      <div tabindex="0" role="region" aria-label="Matriz 5x5 de rentabilidad MTM" class="table-wrap">
        <table>
          <thead><tr>
            <th scope="col" class="l">Brazo</th><th scope="col">Micro64 ($64)</th><th scope="col">Tier200 ($200)</th>
            <th scope="col">Tier500 ($500)</th><th scope="col">Tier1000 ($1k)</th><th scope="col">Control2000 ($2k)</th>
          </tr></thead>
          <tbody id="hmBody"></tbody>
        </table>
      </div>
    </div>
    <div class="card-sec">
      <div class="sec-head"><h2>Diferenciales Causales</h2><span class="sub">Efecto marginal sobre el capital seleccionado</span></div>
      <div class="grid-4" id="diffCards"></div>
    </div>
    <div class="card-sec">
      <div class="sec-head"><h2>Resumen Meta $64 &rarr; $95 (Micro64)</h2><span class="sub">Clic en tarjeta para abrir Tab 5</span></div>
      <div class="grid-5" id="goalStrip"></div>
    </div>
  </section>

  <section role="tabpanel" id="p-tab2" aria-labelledby="t-tab2" hidden>
    <div class="card-sec">
      <div class="sec-head">
        <h2>Velas OHLC &lt;canvas&gt; + Niveles ENTRY / TP / LIQ 5x</h2>
        <span id="kSrcBadge" class="badge b-warn">Offline Fallback</span>
      </div>
      <div class="filters">
        <label class="ctrl-lbl" for="kSym">Par: <select id="kSym"></select></label>
        <div class="tf-group" role="group" aria-label="Intervalo de velas">
          <button type="button" class="tf-btn" data-iv="1m" aria-pressed="false">1m</button><button type="button" class="tf-btn" data-iv="5m" aria-pressed="true">5m</button><button type="button" class="tf-btn" data-iv="15m" aria-pressed="false">15m</button><button type="button" class="tf-btn" data-iv="1h" aria-pressed="false">1h</button>
        </div>
        <span id="ohlcReadout" class="sub">Cargando velas...</span>
      </div>
      <div class="chart-box"><canvas id="ohlcCanvas" class="chart" aria-label="Grafico de velas OHLC con overlay de posicion"></canvas></div>
    </div>
    <div class="card-sec">
      <div class="sec-head">
        <h2>Posiciones Abiertas (<span id="openCnt">0</span>)</h2>
        <span class="sub">Clic en fila para enfocar el grafico | % Precio = nocional, % ROI 5x = margen</span>
      </div>
      <div tabindex="0" role="region" aria-label="Posiciones abiertas del brazo y capital" class="table-wrap">
        <table>
          <thead><tr>
            <th scope="col" class="l">Par</th><th scope="col" class="l">Lado</th><th scope="col">Qty</th>
            <th scope="col">Entry</th><th scope="col">Mark</th><th scope="col">TP</th><th scope="col">Liq</th>
            <th scope="col">Dist. Liq %</th><th scope="col">uPnL ($)</th>
            <th scope="col" title="Retorno porcentual sobre nocional">% Precio</th>
            <th scope="col" title="Retorno porcentual sobre margen aislado 5x">% ROI 5x</th>
            <th scope="col">Fill %</th><th scope="col">MAE bps</th><th scope="col">Edad</th><th scope="col" class="l">Poda</th>
          </tr></thead>
          <tbody id="openBody"></tbody>
        </table>
      </div>
    </div>
  </section>

  <section role="tabpanel" id="p-tab3" aria-labelledby="t-tab3" hidden>
    <div class="card-sec">
      <div class="sec-head"><h2>Tesoreria Opcion A+ &amp; Poda Quirurgica</h2><span class="sub">Sinking Fund (B_mid 1.25% / B_max 2.50%), Vault Pending (Lote 1.0% W_0), Vault Locked</span></div>
      <div id="treasuryBox"></div>
    </div>
    <div class="card-sec">
      <div class="sec-head"><h2>Log de Eventos del Baul</h2>
        <label class="ctrl-lbl" for="evType">Tipo:
          <select id="evType"><option value="">(Cualquier evento)</option><option value="vault_sweep">vault_sweep</option><option value="prune_action">prune_action</option><option value="liquidation">liquidation</option><option value="funding_settlement">funding_settlement</option><option value="queue_abort">queue_abort</option></select>
        </label>
      </div>
      <div tabindex="0" role="region" aria-label="Eventos de tesoreria, poda y liquidacion" class="table-wrap">
        <table>
          <thead><tr>
            <th scope="col" class="l">Hora</th><th scope="col" class="l">Tipo</th><th scope="col" class="l">Par</th>
            <th scope="col" class="l">Detalle / Regla / Fase</th><th scope="col">Delta / Coste ($)</th><th scope="col" class="l">Post-Estado</th>
          </tr></thead>
          <tbody id="eventsBody"></tbody>
        </table>
      </div>
    </div>
  </section>

  <section role="tabpanel" id="p-tab4" aria-labelledby="t-tab4" hidden>
    <div class="card-sec">
      <div class="sec-head"><h2>Trades Forenses del Baul</h2><span id="trRange" class="sub">0 de 0</span></div>
      <div class="filters">
        <label class="ctrl-lbl" for="trSym">Par: <select id="trSym"><option value="">(Cualquier par)</option></select></label>
        <label class="ctrl-lbl" for="trSize">Filas:
          <select id="trSize"><option value="50" selected>50</option><option value="100">100</option><option value="250">250</option></select>
        </label>
      </div>
      <div tabindex="0" role="region" aria-label="Tabla forense de trades cerrados" class="table-wrap">
        <table>
          <thead><tr>
            <th scope="col" class="l">Hora</th><th scope="col" class="l">Par</th><th scope="col" class="l">Lado</th>
            <th scope="col" class="l">Entry &rarr; Exit</th><th scope="col">Hold</th><th scope="col">Fill %</th>
            <th scope="col">Bruto</th><th scope="col">Fee In/Out</th><th scope="col">Funding</th>
            <th scope="col">Neto ($ / bps)</th><th scope="col">MFE / MAE bps</th>
            <th scope="col">Markouts +1s / +5s / +15s / +60s</th><th scope="col" class="l">Exit Reason</th>
            <th scope="col" class="l">Prune Rule</th><th scope="col">Drift E8</th>
          </tr></thead>
          <tbody id="tradesBody"></tbody>
        </table>
      </div>
      <div class="pager">
        <button type="button" id="btnTrPrev">&larr; Anterior</button>
        <span id="trPageInfo">Pagina 1 / 1</span>
        <button type="button" id="btnTrNext">Siguiente &rarr;</button>
      </div>
    </div>
    <div class="card-sec">
      <div class="sec-head"><h2>Capacidad FIFO entre los 5 Tiers ($64 &rarr; $2,000)</h2><span class="sub">Fill Ratio %, Stub &lt;15% % y Avg TP bps</span></div>
      <div class="chart-box"><canvas id="fifoCanvas" class="chart sm" aria-label="Grafico de capacidad FIFO por tier"></canvas></div>
      <div tabindex="0" role="region" aria-label="Tabla de capacidad FIFO por tier" class="table-wrap short">
        <table>
          <thead><tr>
            <th scope="col" class="l">Tier</th><th scope="col">W_0</th><th scope="col">Trades</th>
            <th scope="col">Mean Fill %</th><th scope="col">Stub &lt;15% %</th><th scope="col">Avg TP bps</th><th scope="col">Neto ($)</th>
          </tr></thead>
          <tbody id="fifoBody"></tbody>
        </table>
      </div>
    </div>
  </section>

  <section role="tabpanel" id="p-tab5" aria-labelledby="t-tab5" hidden>
    <div class="card-sec">
      <div class="sec-head"><h2>Meta $64 &rarr; $95 (+48.44% en Micro64)</h2><span class="sub">E_total_MTM = OpWallet + uPnL + VaultLocked</span></div>
      <div class="grid-5" id="goalCards"></div>
      <div class="chart-box"><canvas id="goalCanvas" class="chart sm" aria-label="Curvas E_total_MTM Micro64 vs meta $95"></canvas></div>
    </div>
    <div class="card-sec">
      <div class="sec-head"><h2>Auditoria Epistemica y Salud de Baules</h2><div id="auditMeta"></div></div>
      <div class="grid-5" id="vaultsGrid"></div>
      <div class="card"><div class="lbl">Telemetria de Host y Servicios</div><div id="srvHealthBox"></div></div>
    </div>
  </section>
</main>
<script>{COMMON_JS}\n{CHARTS_JS}\n{APP_JS}\n</script>
</body>
</html>
"""
    return body


def render_legacy_html() -> str:
    """Return full standalone offline HTML for the compact /legacy classic view."""
    tier_opts = _options(_TIERS, "Micro64")
    arm_opts = _options(_ARMS, "M3M2Steroids12")
    body = f"""{_head("VORTEX-ALFA-3 V1.3 // Vista Clasica /legacy")}
<header class="topbar">
  <div class="brand">
    <h1>VORTEX-ALFA-3 V1.3 // VISTA CLASICA (/legacy)</h1>
    <div class="meta-row">
      <span id="stBadge" class="badge b-warn">WAITING</span>
      <span id="driftBadge" class="badge b-ok">DRIFT_E8: 0</span>
      <span id="metaLine">Conectando a /api/status...</span>
    </div>
  </div>
  <div class="controls">
    <a class="btn btn-alt" href="/">Observatorio 5 Tabs /</a>
    <button type="button" id="btnAudit" class="btn-primary">Copiar Auditoria</button>
    <button type="button" id="btnToggleAudit">Ver Reporte</button>
  </div>
</header>
{_audit_box()}
<main id="mainContent">
  <div class="card-sec">
    <div class="filters">
      <label class="ctrl-lbl" for="fArm">Brazo: <select id="fArm">{arm_opts}</select></label>
      <label class="ctrl-lbl" for="fTier">Capital: <select id="fTier">{tier_opts}</select></label>
      <label class="ctrl-lbl" for="fSym">Par: <select id="fSym"><option value="">(Cualquier par)</option></select></label>
      <label class="ctrl-lbl" for="fReason">Razon: <select id="fReason"><option value="">(Cualquier razon)</option></select></label>
      <label class="ctrl-lbl" for="fSize">Filas:
        <select id="fSize"><option value="50">50</option><option value="100" selected>100</option><option value="250">250</option></select>
      </label>
      <button type="button" id="btnRefresh">Actualizar</button>
    </div>
    <div class="grid-kpis" id="legKpis"></div>
  </div>
  <div class="card-sec">
    <div class="sec-head"><h2>Posiciones Abiertas (<span id="openCnt">0</span>)</h2><span class="sub">Dual uPnL: $ + % Precio + % ROI 5x</span></div>
    <div tabindex="0" role="region" aria-label="Posiciones abiertas en vista clasica" class="table-wrap short">
      <table>
        <thead><tr>
          <th scope="col" class="l">Par</th><th scope="col" class="l">Lado</th><th scope="col">Qty</th>
          <th scope="col">Entry</th><th scope="col">Mark</th><th scope="col">TP</th><th scope="col">Liq</th>
          <th scope="col">Dist. Liq %</th><th scope="col">uPnL ($)</th>
          <th scope="col">% Precio</th><th scope="col">% ROI 5x</th>
          <th scope="col">Fill %</th><th scope="col">Edad</th><th scope="col" class="l">Poda</th>
        </tr></thead>
        <tbody id="openBody"></tbody>
      </table>
    </div>
  </div>
  <div class="card-sec">
    <div class="sec-head"><h2>Trades Cerrados</h2><span id="trRange" class="sub">0 de 0</span></div>
    <div tabindex="0" role="region" aria-label="Trades cerrados del baul seleccionado" class="table-wrap">
      <table>
        <thead><tr>
          <th scope="col" class="l">Hora</th><th scope="col" class="l">Par</th><th scope="col" class="l">Lado</th>
          <th scope="col" class="l">Entry &rarr; Exit</th><th scope="col">Fill %</th><th scope="col">Bruto</th>
          <th scope="col">Fees</th><th scope="col">Neto bps</th><th scope="col">Neto ($)</th>
          <th scope="col">Hold</th><th scope="col" class="l">Razon</th><th scope="col" class="l">Poda</th>
        </tr></thead>
        <tbody id="trBody"></tbody>
      </table>
    </div>
    <div class="pager">
      <button type="button" id="btnPrev">&larr; Anterior</button>
      <span id="pgInfo">Pagina 1 / 1</span>
      <button type="button" id="btnNext">Siguiente &rarr;</button>
    </div>
  </div>
</main>
<script>{COMMON_JS}\n{LEGACY_JS}\n</script>
</body>
</html>
"""
    return body
