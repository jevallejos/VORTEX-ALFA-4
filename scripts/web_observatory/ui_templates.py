"""Standalone offline HTML templates for / (5-tab V4.3 Cycle-Flush & Fortress V3 observatory) and /legacy."""

from __future__ import annotations

from .ui_app_js import APP_JS, COMMON_JS
from .ui_charts_js import CHARTS_JS
from .ui_legacy_template import (
    _ARMS, _DEFAULT_TIERS, _audit_box, _head, _options, _sort_th,
    _trade_filter_controls, render_legacy_html,
)
from .ui_operator_controls import OPERATOR_CTRL_JS, render_operator_bar_html
from .ui_table_sort import TABLE_SORT_JS


def render_dashboard_html() -> str:
    """Return full standalone offline HTML for the 5-tab V4.3 CycleV2 & Fortress V3 observatory (/)."""
    tier_opts = _options(_DEFAULT_TIERS, "Tier100")
    arm_opts = _options(_ARMS, "M3CycleV2")
    n_arms = len(_ARMS)
    n_tiers = len(_DEFAULT_TIERS)
    tr_controls = _trade_filter_controls("trSym", "trSide", "trReason", "trPnl", "trStub", "trSize", "btnTrClear", 50)
    tr_headers = (
        _sort_th("ts", "Hora", left=True, active_desc=True)
        + _sort_th("symbol", "Par", left=True)
        + _sort_th("side", "Lado", left=True)
        + '<th scope="col" class="l">Entry &rarr; Exit</th>'
        + _sort_th("hold_s", "Hold")
        + _sort_th("fill_ratio", "Fill %")
        + _sort_th("queue_wait_ms", "Queue ms")
        + _sort_th("gross", "Bruto")
        + _sort_th("fees", "Fee In/Out")
        + '<th scope="col">Funding</th>'
        + _sort_th("net_bps", "Neto bps")
        + _sort_th("net", "Neto ($)")
        + _sort_th("mfe_bps", "MFE bps")
        + _sort_th("mae_bps", "MAE bps")
        + '<th scope="col">Markouts +1s / +5s / +15s / +60s</th>'
        + _sort_th("reason", "Exit Reason", left=True)
        + '<th scope="col" class="l">Prune Rule</th>'
        + '<th scope="col">Drift E8</th>'
    )
    return f"""{_head("VORTEX-ALFA-4.3 // Observatorio Forense de Ciclos (:8794)")}
<header class="topbar">
  <div class="brand">
    <h1>VORTEX-ALFA-4.3 // OBSERVATORIO FORENSE DE CICLOS :8794</h1>
    <div class="meta-row">
      <span id="stBadge" class="badge b-warn">WAITING</span>
      <span id="driftBadge" class="badge b-ok">DRIFT_E8: 0</span>
      <span id="verBanner" class="badge b-info">VORTEX-ALFA-4.3 | M_cum=344 | t_crit=4.1806</span>
      <span id="manualStatusMsg" class="badge b-lock"></span>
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
    <button type="button" class="btn-matrix" onclick="openMatrixWindow()">Matriz de Mando ↗</button>
    <button type="button" id="btnRefresh">Actualizar</button>
    <button type="button" id="btnAuto" class="btn-ok" aria-pressed="true">Auto 5s: ON</button>
    <button type="button" id="btnAudit" class="btn-primary">Copiar Auditoria</button>
    <button type="button" id="btnToggleAudit">Ver Reporte</button>
    <a class="btn btn-alt" href="/legacy">Vista Clasica /legacy</a>
  </div>
</header>
{render_operator_bar_html()}{_audit_box()}
<main id="mainContent">
  <div role="tablist" aria-label="Vistas del Observatorio Forense" class="tablist">
    <button type="button" role="tab" id="t-tab1" aria-selected="true" tabindex="0" data-tab="tab1">1. Centro de Mando (<span id="tab1ArmCnt">{n_arms}</span> Brazos)</button>
    <button type="button" role="tab" id="t-tab2" aria-selected="false" tabindex="-1" data-tab="tab2">2. Velas OHLC y Posiciones</button>
    <button type="button" role="tab" id="t-tab3" aria-selected="false" tabindex="-1" data-tab="tab3">3. Ciclos Flush, Tesoreria A+ y Poda</button>
    <button type="button" role="tab" id="t-tab4" aria-selected="false" tabindex="-1" data-tab="tab4">4. Trades y Capacidad FIFO</button>
    <button type="button" role="tab" id="t-tab5" aria-selected="false" tabindex="-1" data-tab="tab5">5. Meta $100-&gt;$150 y Epistemica</button>
  </div>

  <section role="tabpanel" id="p-tab1" aria-labelledby="t-tab1">
    <div class="card-sec matrix-cta">
      <div class="sec-head" style="margin-bottom:0">
        <div>
          <h2>Matriz de Mando <span id="t1MatrixDim">{n_arms}&times;{n_tiers}</span> en Ventana Dedicada</h2>
          <div class="sub">Vista fullscreen 100vw &times; 100vh en orden M3 &rarr; M5 &rarr; M4 con % Cap, VaultLocked, r%/&theta;% / Target (+0.10%/+0.07%/+1.0%/+3.0%), Fondo 1/5 y vetos A2.4 StormShield + DirDrift</div>
        </div>
        <button type="button" class="btn-matrix" onclick="openMatrixWindow()">Matriz de Mando ↗</button>
      </div>
    </div>
    <div class="card-sec">
      <div class="sec-head">
        <h2>Comparativa <span id="t1ArmCnt">{n_arms}</span> Brazos Independientes &mdash; <span id="t1CapLbl">Tier100 ($100)</span></h2>
        <span class="sub">Clic en una fila para seleccionar ese brazo</span>
      </div>
      <div tabindex="0" role="region" aria-label="Tabla comparativa de brazos por capital" class="table-wrap">
        <table id="tblArms" data-sortable="1">
          <thead><tr>
            <th scope="col" class="l">Brazo</th><th scope="col" class="l">Variante</th><th scope="col">OpWallet ($)</th><th scope="col">VaultLocked ($)</th>
            <th scope="col">uPnL ($ / % Cap)</th><th scope="col">E_total_MTM ($ / %)</th><th scope="col">Neto Realizado ($)</th>
            <th scope="col" title="|uPnL| / Neto Realizado cuando uPnL &lt; 0">uPnL / Neto</th>
            <th scope="col">Trades</th><th scope="col">Ciclos</th><th scope="col">WinRate</th><th scope="col">Liq</th>
            <th scope="col">Slots (L/S)</th><th scope="col" title="Vetos VolCap sigma&gt;120">VolCap</th>
            <th scope="col" title="Vetos Fortress A2.4 StormShield">A2.4</th><th scope="col" title="Vetos EXP_05_DIR_DRIFT">DirDrift</th><th scope="col">Drift</th>
          </tr></thead>
          <tbody id="armsBody"></tbody>
        </table>
      </div>
    </div>
    <div class="card-sec">
      <div class="sec-head">
        <h2>Telemetria en Vivo Cycle-Flush &amp; TargetMtmAll &mdash; <span id="t1CycLbl">Tier100 ($100)</span></h2>
        <span class="sub">Estado de ciclo, G_c / G_min o Target (+1.0%/+3.0%), deuda de liquidacion, bebes spared, theta y limbo</span>
      </div>
      <div tabindex="0" role="region" aria-label="Telemetria en vivo de ciclos cycle-flush" class="table-wrap">
        <table id="tblCycles" data-sortable="1">
          <thead><tr>
            <th scope="col" class="l">Brazo</th><th scope="col" class="l">Estado</th><th scope="col">Ciclo (h)</th>
            <th scope="col">G_c / G_min ($)</th><th scope="col">LiqDebt / Paid ($)</th><th scope="col">Rojas / Bebes Spared</th>
            <th scope="col">r% vs theta%</th><th scope="col">Ciclos</th><th scope="col">Limbo (h)</th>
            <th scope="col">VaultLocked ($)</th><th scope="col">Drift E8</th>
          </tr></thead>
          <tbody id="cycleBody"></tbody>
        </table>
      </div>
    </div>
    <div class="card-sec">
      <div class="sec-head"><h2>Diferenciales Causales (<span id="t1DiffCnt">29</span> Pares V4.3)</h2><span class="sub">Efecto marginal sobre el capital seleccionado (orden M3 &rarr; M5 &rarr; M4)</span></div>
      <div tabindex="0" role="region" aria-label="Diferenciales causales 29 pares" class="table-wrap">
        <table id="tblDiffs" data-sortable="1">
          <thead><tr>
            <th scope="col" class="l">Par Causal</th><th scope="col" class="l">Tier</th>
            <th scope="col">dE_MTM ($)</th><th scope="col">dNet ($)</th><th scope="col">dVault ($)</th>
            <th scope="col">dFees ($)</th><th scope="col">dMAE95 (bp)</th><th scope="col">dWR %</th><th scope="col">dLiq</th>
          </tr></thead>
          <tbody id="diffsBody"></tbody>
        </table>
      </div>
    </div>
    <div class="card-sec">
      <div class="sec-head"><h2>Resumen Meta $100 &rarr; $150 (<span id="t1GoalCnt">{n_arms}</span> Brazos en Tier100)</h2><span class="sub">Clic en tarjeta para abrir Tab 5</span></div>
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
        <h2>Posiciones Abiertas (<span id="openCnt">0/10</span>) <span id="manualCycleBar"></span></h2>
        <span class="sub">Clic en fila para enfocar el grafico | % Cap = uPnL/W_op, % Precio = nocional, % ROI 5x = margen</span>
      </div>
      <div tabindex="0" role="region" aria-label="Posiciones abiertas del brazo y capital" class="table-wrap">
        <table id="tblOpen" data-sortable="1">
          <thead><tr>
            <th scope="col" class="l">Par</th><th scope="col" class="l">Lado</th><th scope="col">Qty</th>
            <th scope="col">Entry</th><th scope="col">Mark</th><th scope="col">TP</th><th scope="col">Liq</th>
            <th scope="col">Dist. Liq %</th><th scope="col">uPnL ($)</th>
            <th scope="col" title="uPnL ($) / W_op operativo">% Cap</th>
            <th scope="col" title="Retorno porcentual sobre nocional">% Precio</th>
            <th scope="col" title="Retorno porcentual sobre margen aislado 5x">% ROI 5x</th>
            <th scope="col">Fill %</th><th scope="col">MAE bps</th><th scope="col">Edad</th><th scope="col" class="l">Poda</th><th scope="col" class="l">Accion</th>
          </tr></thead>
          <tbody id="openBody"></tbody>
        </table>
      </div>
    </div>
  </section>

  <section role="tabpanel" id="p-tab3" aria-labelledby="t-tab3" hidden>
    <div class="card-sec">
      <div class="sec-head"><h2>Ciclos Cycle-Flush, TargetMtmAll, Tesoreria Opcion A+ &amp; Poda Quirurgica</h2><span class="sub">Ciclos V2 / TargetMtmAll (+0.10%/+0.07% Target01 50% Vault NET_50_50, +1.0% / +3.0%) / V3 Fortress / Manual Stepper + Fondo 1/5 o Sinking Fund Ref</span></div>
      <div id="treasuryBox"></div>
    </div>
    <div class="card-sec">
      <div class="sec-head"><h2>Log de Eventos del Baul</h2>
        <label class="ctrl-lbl" for="evType">Tipo:
          <select id="evType"><option value="">(Cualquier evento)</option><option value="cycle_flush">cycle_flush</option><option value="manual_command_ack">manual_command_ack</option><option value="manual_command_rejected">manual_command_rejected</option><option value="vault_sweep">vault_sweep</option><option value="prune_action">prune_action</option><option value="liquidation">liquidation</option><option value="funding_settlement">funding_settlement</option><option value="feeder_status">feeder_status</option></select>
        </label>
      </div>
      <div tabindex="0" role="region" aria-label="Eventos de ciclo flush, tesoreria, poda, feeder y liquidacion" class="table-wrap">
        <table id="tblEvents" data-sortable="1">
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
      <div class="sec-head"><h2>Trades Forenses del Baul</h2><span id="trRange" class="sub">Mostrando 0 de 0 filtrados (de 0 totales)</span></div>
      <div class="filters">
        {tr_controls}
      </div>
      <div tabindex="0" role="region" aria-label="Tabla forense de trades cerrados" class="table-wrap">
        <table id="tblTrades" data-server-sort="1">
          <thead><tr id="trHead">{tr_headers}</tr></thead>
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
      <div class="sec-head"><h2>Capacidad FIFO entre Tiers Activos ($100 &rarr; $2,000)</h2><span class="sub">Fill Ratio %, Stub &lt;15% % y Avg TP bps</span></div>
      <div class="chart-box"><canvas id="fifoCanvas" class="chart sm" aria-label="Grafico de capacidad FIFO por tier"></canvas></div>
      <div tabindex="0" role="region" aria-label="Tabla de capacidad FIFO por tier" class="table-wrap short">
        <table id="tblFifo" data-sortable="1">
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
      <div class="sec-head"><h2>Meta $100 &rarr; $150 (+50.00% en Tier100)</h2><span class="sub">E_total_MTM = OpWallet + uPnL + VaultLocked</span></div>
      <div class="grid-5" id="goalCards"></div>
      <div class="chart-box"><canvas id="goalCanvas" class="chart sm" aria-label="Curvas E_total_MTM Tier100 vs meta $150"></canvas></div>
    </div>
    <div class="card-sec">
      <div class="sec-head"><h2>Auditoria Epistemica y Salud de Baules</h2><div id="auditMeta"></div></div>
      <div class="grid-3" id="epistemicSummary" style="margin-bottom:10px"></div>
      <div tabindex="0" role="region" aria-label="Salud de baules y escudos" class="table-wrap short" style="margin-bottom:10px">
        <table id="tblVaults" data-sortable="1">
          <thead><tr>
            <th scope="col" class="l">Brazo</th><th scope="col" class="l">Estado</th><th scope="col">Drift E8</th>
            <th scope="col">Trades</th><th scope="col">Events</th><th scope="col">QAbort</th>
            <th scope="col">SlotVeto</th><th scope="col">A2.4</th><th scope="col">DirDrift</th>
            <th scope="col">FlightBB</th><th scope="col">BG01</th><th scope="col">MB</th>
          </tr></thead>
          <tbody id="vaultsBody"></tbody>
        </table>
      </div>
      <div class="sec-head" style="margin-top:8px"><h2>Salud de Mercado (24 Simbolos)</h2><span class="sub">Barras market_1m.jsonl ordenables</span></div>
      <div tabindex="0" role="region" aria-label="Salud de mercado 24 simbolos" class="table-wrap short" style="margin-bottom:10px">
        <table id="tblMarket" data-sortable="1">
          <thead><tr>
            <th scope="col" class="l">Simbolo</th><th scope="col">Barras</th><th scope="col">Mid ($)</th>
            <th scope="col">SpreadMax (bp)</th><th scope="col">Sigma60s (bp)</th><th scope="col">Min L1 ($)</th><th scope="col">Ticks 1m</th>
          </tr></thead>
          <tbody id="marketBody"></tbody>
        </table>
      </div>
      <div class="card"><div class="lbl">Telemetria de Host y Servicios</div><div id="srvHealthBox"></div></div>
    </div>
  </section>
</main>
<script>{COMMON_JS}\n{OPERATOR_CTRL_JS}\n{TABLE_SORT_JS}\n{CHARTS_JS}\n{APP_JS}\n</script>
</body>
</html>
"""


__all__ = ["render_dashboard_html", "render_legacy_html"]
