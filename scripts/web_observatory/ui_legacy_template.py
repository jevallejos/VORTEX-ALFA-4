"""Shared HTML template helpers and /legacy classic UI renderer (UI-01 full-history filters & sort)."""

from __future__ import annotations

from . import V4_ARMS, V4_DEFAULT_TIERS, V4_TIERS
from .ui_app_js import COMMON_JS, LEGACY_JS
from .ui_styles import COMMON_CSS

_TIER_LBL_MAP = {t: f"{lbl} ({t})" for t, lbl, _ in V4_TIERS}
_DEFAULT_TIERS: tuple[tuple[str, str], ...] = tuple((t, _TIER_LBL_MAP[t]) for t in V4_DEFAULT_TIERS)
_ARMS: tuple[tuple[str, str], ...] = tuple((a, f"{sh} - {a}") for a, _, sh, *_ in V4_ARMS)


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


def _time_progress_bar() -> str:
    ticks = (
        ("14.29%", "", "24h", "24h: Desbloqueo ciclos V1 / V3 Fortress (15%) y V2 (10%)"),
        ("21.43%", "", "36h", "36h: Inicio rampa +1%/h en V1 / V3 Fortress"),
        ("29.17%", " time-tick-49", "49h", "49h: Techo 35% alcanzado en V2"),
        ("33.33%", " time-tick-56", "56h", "56h: Techo 35% alcanzado en V1 / V3 Fortress"),
        ("42.86%", "", "72h", "72h: Corte OOS intermedio 72 h"),
        ("100%", " time-tick-end", "168h", "168h: Cierre automatico EOF"),
    )
    tick_html = "".join(
        f'<span class="time-tick{cls}" style="left:{left}" title="{tip}">'
        f'<span class="time-tick-lbl">{lbl}</span></span>'
        for left, cls, lbl, tip in ticks
    )
    return (
        '<section class="time-panel" aria-label="Avance temporal piloto 168 horas">\n'
        '  <div class="time-head">\n'
        '    <div class="time-title-row">\n'
        '      <span class="time-title">AVANCE PILOTO 168H &bull; VORTEX-ALFA-4.2.1</span>\n'
        '      <span id="timeMilestone" class="badge b-warn" role="status" aria-live="polite">'
        'LOCKED_24H (esperando datos)</span>\n'
        '    </div>\n'
        '    <span id="timeBarTxt" class="time-txt">'
        '0.00h / 168.0h (0.00%) | 0d 0h 0m | Restan 168.00h (7d 0h 0m) | Pulsos: 0</span>\n'
        '  </div>\n'
        '  <div id="timeBarTrack" class="time-track" role="progressbar" '
        'aria-label="Avance temporal piloto 168 horas" aria-valuemin="0" '
        'aria-valuemax="168" aria-valuenow="0" aria-valuetext="0.00h de 168.0h (0.00%)">\n'
        '    <div id="timeBarFill" class="time-fill" style="width:0%"></div>\n'
        f'    {tick_html}\n'
        '  </div>\n'
        '</section>\n'
    )


def _audit_box() -> str:
    return (
        '<section id="auditBox" class="card-sec" hidden>\n'
        '<div class="sec-head"><h2>Reporte Forense Completo</h2>'
        '<button type="button" class="btn-primary" onclick="copyAuditText()">Copiar de nuevo</button></div>\n'
        '<pre id="auditPre">(clic en Ver Reporte o Copiar Auditoria)</pre>\n'
        "</section>\n"
    )


def _sort_th(sort_key: str, label: str, *, left: bool = False, active_desc: bool = False) -> str:
    cls = "th-sort l" if left else "th-sort"
    aria_sort = "descending" if active_desc else "none"
    ind = "&#9660;" if active_desc else "&#8645;"
    return (
        f'<th scope="col" class="{cls}" data-sort="{sort_key}" aria-sort="{aria_sort}">'
        f'<button type="button" class="sort-btn" data-sort="{sort_key}" aria-description="Ordenable">'
        f'{label} <span class="sort-ind" aria-hidden="true">{ind}</span></button></th>'
    )


def _trade_filter_controls(
    sym_id: str, side_id: str, rsn_id: str, pnl_id: str, stub_id: str,
    size_id: str, clear_id: str, default_size: int,
) -> str:
    s50 = " selected" if default_size == 50 else ""
    s100 = " selected" if default_size == 100 else ""
    s250 = " selected" if default_size == 250 else ""
    return (
        f'<label class="ctrl-lbl" for="{sym_id}">Par: <select id="{sym_id}"><option value="">(Cualquier par)</option></select></label>\n'
        f'<label class="ctrl-lbl" for="{side_id}">Lado: <select id="{side_id}"><option value="">(Cualquier lado)</option><option value="Long">Long</option><option value="Short">Short</option></select></label>\n'
        f'<label class="ctrl-lbl" for="{rsn_id}">Razon: <select id="{rsn_id}"><option value="">(Cualquier razon)</option></select></label>\n'
        f'<label class="ctrl-lbl" for="{pnl_id}">PnL: <select id="{pnl_id}"><option value="">(Cualquier PnL)</option><option value="pos">Positivos (&gt;0)</option><option value="neg">Negativos (&lt;0)</option><option value="zero">Cero (=0)</option></select></label>\n'
        f'<label class="ctrl-lbl" for="{stub_id}">Stub: <select id="{stub_id}"><option value="">(Cualquier fill)</option><option value="exclude">Excluir stubs</option><option value="only">Solo stubs</option></select></label>\n'
        f'<label class="ctrl-lbl" for="{size_id}">Filas: <select id="{size_id}"><option value="50"{s50}>50</option><option value="100"{s100}>100</option><option value="250"{s250}>250</option></select></label>\n'
        f'<button type="button" id="{clear_id}" class="btn-clear">Limpiar filtros</button>'
    )


def render_legacy_html() -> str:
    """Return full standalone offline HTML for the compact /legacy classic view with UI-01 filters & sort."""
    tier_opts = _options(_DEFAULT_TIERS, "Tier100")
    arm_opts = _options(_ARMS, "M1CycleV1")
    leg_controls = _trade_filter_controls("fSym", "fSide", "fReason", "fPnl", "fStub", "fSize", "btnLegClear", 100)
    leg_headers = (
        _sort_th("ts", "Hora", left=True, active_desc=True)
        + _sort_th("symbol", "Par", left=True)
        + _sort_th("side", "Lado", left=True)
        + '<th scope="col" class="l">Entry &rarr; Exit</th>'
        + _sort_th("fill_ratio", "Fill %")
        + _sort_th("gross", "Bruto")
        + _sort_th("fees", "Fees")
        + _sort_th("net_bps", "Neto bps")
        + _sort_th("net", "Neto ($)")
        + _sort_th("hold_s", "Hold")
        + _sort_th("reason", "Razon", left=True)
        + '<th scope="col" class="l">Poda</th>'
    )
    return f"""{_head("VORTEX-ALFA-4.2.1 // Vista Clasica /legacy")}
<header class="topbar">
  <div class="brand">
    <h1>VORTEX-ALFA-4.2.1 // VISTA CLASICA (/legacy)</h1>
    <div class="meta-row">
      <span id="stBadge" class="badge b-warn">WAITING</span>
      <span id="driftBadge" class="badge b-ok">DRIFT_E8: 0</span>
      <span id="verBanner" class="badge b-info">VORTEX-ALFA-4.2.1 | M_cum=329 | t_crit=4.1705</span>
      <span id="metaLine">Conectando a /api/status...</span>
    </div>
  </div>
  <div class="controls">
    <button type="button" class="btn-matrix" onclick="openMatrixWindow()">Matriz de Mando ↗</button>
    <a class="btn btn-alt" href="/">Observatorio 5 Tabs /</a>
    <button type="button" id="btnAudit" class="btn-primary">Copiar Auditoria</button>
    <button type="button" id="btnToggleAudit">Ver Reporte</button>
  </div>
</header>
{_time_progress_bar()}{_audit_box()}
<main id="mainContent">
  <div class="card-sec">
    <div class="filters">
      <label class="ctrl-lbl" for="fArm">Brazo: <select id="fArm">{arm_opts}</select></label>
      <label class="ctrl-lbl" for="fTier">Capital: <select id="fTier">{tier_opts}</select></label>
      {leg_controls}
      <button type="button" id="btnRefresh">Actualizar</button>
    </div>
    <div class="grid-kpis" id="legKpis"></div>
  </div>
  <div class="card-sec">
    <div class="sec-head"><h2>Posiciones Abiertas (<span id="openCnt">0/10</span>)</h2><span class="sub">uPnL ($) + % Cap + % Precio + % ROI 5x</span></div>
    <div tabindex="0" role="region" aria-label="Posiciones abiertas en vista clasica" class="table-wrap short">
      <table>
        <thead><tr>
          <th scope="col" class="l">Par</th><th scope="col" class="l">Lado</th><th scope="col">Qty</th>
          <th scope="col">Entry</th><th scope="col">Mark</th><th scope="col">TP</th><th scope="col">Liq</th>
          <th scope="col">Dist. Liq %</th><th scope="col">uPnL ($)</th>
          <th scope="col" title="uPnL ($) / W_op operativo">% Cap</th>
          <th scope="col">% Precio</th><th scope="col">% ROI 5x</th>
          <th scope="col">Fill %</th><th scope="col">Edad</th><th scope="col" class="l">Poda</th>
        </tr></thead>
        <tbody id="openBody"></tbody>
      </table>
    </div>
  </div>
  <div class="card-sec">
    <div class="sec-head"><h2>Trades Cerrados</h2><span id="trRange" class="sub">Mostrando 0 de 0 filtrados (de 0 totales)</span></div>
    <div tabindex="0" role="region" aria-label="Trades cerrados del baul seleccionado" class="table-wrap">
      <table>
        <thead><tr id="legTrHead">{leg_headers}</tr></thead>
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
