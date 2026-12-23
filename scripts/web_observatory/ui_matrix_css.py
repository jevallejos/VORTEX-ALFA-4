"""Standalone CSS design tokens and layout styles for the fullscreen /matrix command matrix."""

from __future__ import annotations

from .ui_common_meta import SHARED_BADGE_CSS

MATRIX_CSS: str = SHARED_BADGE_CSS + "\n" + r"""
:root {
  color-scheme: dark;
  --bg: #070c17;
  --surf: #0f172a;
  --surf2: #111c33;
  --bd: rgba(148, 163, 184, 0.2);
  --bd2: rgba(56, 189, 248, 0.35);
  --txt: #f1f5f9;
  --mut: #94a3b8;
  --ok: #34d399;
  --warn: #fbbf24;
  --bad: #f87171;
  --acc: #38bdf8;
  --purp: #c084fc;
  --mono: ui-monospace, SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace;
}
*, *::before, *::after { box-sizing: border-box; }
html, body {
  margin: 0; padding: 0; width: 100%; min-height: 100vh;
  background: var(--bg); color: var(--txt); font-family: var(--mono); font-size: 12px; line-height: 1.3;
  overflow-x: hidden; font-variant-numeric: tabular-nums;
}
:where(a, button, [tabindex="0"]):focus-visible { outline: 2px solid var(--acc); outline-offset: 2px; }
.mx-shell {
  display: flex; flex-direction: column; width: 100vw; max-width: 100%; min-height: 100vh;
  padding: 8px 12px; gap: 6px;
}
.mx-top {
  display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px;
  background: #0b1324; border: 1px solid var(--bd); border-radius: 8px; padding: 6px 10px;
}
.mx-brand { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.mx-brand h1 { margin: 0; font-size: 14px; font-weight: 800; color: var(--acc); letter-spacing: 0.3px; }
.mx-clock {
  display: inline-flex; align-items: center; padding: 2px 9px; border-radius: 6px;
  background: rgba(56, 189, 248, 0.14); border: 1px solid rgba(56, 189, 248, 0.45);
  color: #e0f2fe; font-size: 12px; font-weight: 800; font-variant-numeric: tabular-nums;
}
.mx-meta { font-size: 11px; color: var(--mut); }
.mx-ctrls { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
a.btn, button {
  background: #172338; color: var(--txt); border: 1px solid rgba(148, 163, 184, 0.3); border-radius: 6px;
  padding: 4px 10px; min-block-size: 28px; cursor: pointer; font-family: inherit; font-size: 11px;
  font-weight: 600; text-decoration: none; display: inline-flex; align-items: center; gap: 5px; white-space: nowrap;
}
a.btn:hover, button:hover { background: #243652; }
.btn-fs { background: #0369a1; border-color: #38bdf8; color: #f0f9ff; }
.btn-fs[aria-pressed="true"] { background: #0e7490; border-color: #67e8f9; }
.btn-ok, .btn-alt { font-weight: 600; }
.badge { padding: 2px 7px; font-size: 10px; }
.btn-manual { border-radius: 5px; padding: 1px 6px; font-size: 9.5px; }
.b-univ { background: #1e293b; color: #cbd5e1; border: 1px solid rgba(148, 163, 184, 0.3); }
.mx-grid-wrap {
  flex: 1; display: flex; flex-direction: column; min-height: 0; overflow: auto;
  border: 1px solid var(--bd); border-radius: 8px; background: var(--surf);
}
.mx-grp-row th { background: #071021; border-top: 2px solid rgba(56, 189, 248, 0.45); border-bottom: 1px solid rgba(56, 189, 248, 0.25); padding: 4px 8px; text-align: left; }
.mx-grp-bar { display: flex; align-items: center; justify-content: space-between; font-size: 11px; font-weight: 800; color: #7dd3fc; letter-spacing: 0.4px; }
table.mx-table {
  width: 100%; height: auto; min-height: 100%; border-collapse: separate; border-spacing: 0; table-layout: fixed;
  font-variant-numeric: tabular-nums;
}
.mx-table thead th {
  position: sticky; top: 0; z-index: 4; background: #091120; color: #cbd5e1;
  padding: 6px 8px; text-align: left; border-bottom: 1px solid rgba(148, 163, 184, 0.28);
  font-size: 11.5px; font-weight: 700; white-space: nowrap;
}
.mx-table thead th.mx-th-arm { width: 196px; }
.mx-th-cap { color: var(--acc); }
.mx-table tbody tr.mx-fam-sep > th,
.mx-table tbody tr.mx-fam-sep > td { border-top: 2px solid rgba(56, 189, 248, 0.5); }
.mx-row-hd {
  background: #0a1222; border-right: 1px solid rgba(148, 163, 184, 0.22);
  border-bottom: 1px solid rgba(148, 163, 184, 0.14); padding: 3px 6px; text-align: left; vertical-align: middle;
}
.mx-arm-top { display: flex; align-items: baseline; gap: 5px; margin-bottom: 2px; }
.mx-arm-code { font-size: 12px; font-weight: 800; color: #f8fafc; }
.mx-arm-canon { font-size: 10px; color: var(--mut); }
.mx-arm-tags { display: flex; flex-wrap: wrap; gap: 4px; }
.mx-tag { padding: 1px 5px; font-size: 9.5px; }
.mx-cell {
  padding: 3px 6px; text-align: left; vertical-align: middle; cursor: pointer;
  border-left: 1px solid rgba(148, 163, 184, 0.14); border-bottom: 1px solid rgba(148, 163, 184, 0.14);
  transition: box-shadow 0.15s ease, filter 0.15s ease;
}
.mx-cell:hover { box-shadow: inset 0 0 0 1px rgba(56, 189, 248, 0.75); filter: brightness(1.07); }
.mx-cell.mx-has-liq { border-left: 3px solid var(--bad); }
.mx-cell-hd {
  display: flex; justify-content: space-between; align-items: baseline; gap: 8px;
  margin-bottom: 3px; padding-bottom: 2px; border-bottom: 1px solid rgba(148, 163, 184, 0.14);
}
.mx-hd-l { display: inline-flex; align-items: baseline; gap: 6px; min-width: 0; }
.mx-hd-r { display: inline-flex; align-items: baseline; gap: 4px; margin-left: auto; white-space: nowrap; }
.mx-eq { font-size: 14px; font-weight: 800; color: #f8fafc; }
.mx-wal-top { font-size: 14px; font-weight: 800; color: var(--txt); white-space: nowrap; }
.mx-ret { font-size: 10.5px; font-weight: 700; padding: 1px 6px; border-radius: 999px; white-space: nowrap; }
.mx-ret-pos { background: rgba(16, 185, 129, 0.22); color: var(--ok); border: 1px solid rgba(52, 211, 153, 0.45); }
.mx-ret-neg { background: rgba(248, 113, 113, 0.22); color: var(--bad); border: 1px solid rgba(248, 113, 113, 0.45); }
.mx-ret-flat { background: rgba(148, 163, 184, 0.14); color: #cbd5e1; border: 1px solid rgba(148, 163, 184, 0.25); }
.mx-kv {
  display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 2px 8px;
  margin-bottom: 4px; font-size: 10.5px;
}
.mx-pair { display: inline-flex; align-items: baseline; gap: 5px; min-width: 0; flex-wrap: wrap; }
.mx-k { color: var(--mut); font-size: 9.5px; font-weight: 600; white-space: nowrap; }
.mx-v { color: var(--txt); font-weight: 700; white-space: nowrap; }
.mx-vl {
  font-size: 9.5px; font-weight: 700; color: #7dd3fc;
  background: rgba(56, 189, 248, 0.14); border: 1px solid rgba(56, 189, 248, 0.35);
  border-radius: 4px; padding: 0 4px; white-space: nowrap;
}
.mx-foot {
  display: flex; flex-wrap: wrap; align-items: center; gap: 4px 9px; padding-top: 3px;
  border-top: 1px dashed rgba(148, 163, 184, 0.18); font-size: 10px; color: var(--mut);
}
.mx-foot-dyn { display: contents; }
.mx-liq-bad {
  color: #fecaca; background: rgba(248, 113, 113, 0.25); border: 1px solid rgba(248, 113, 113, 0.55);
  border-radius: 4px; padding: 0 4px; font-weight: 800;
}
.mx-a24 { color: var(--warn); font-weight: 700; }
.pos { color: var(--ok); }
.neg { color: var(--bad); }
.warn { color: var(--warn); }
.info { color: var(--acc); }
.mut { color: var(--mut); }
@media (prefers-reduced-motion: reduce) { .mx-cell { transition: none; } }
"""

__all__ = ["MATRIX_CSS"]
