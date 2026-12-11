"""CSS design tokens and layout styles for the V4 5-tab Cycle-Flush and legacy UIs."""

from __future__ import annotations

COMMON_CSS: str = r"""
:root {
  color-scheme: dark;
  --bg: #070b12; --bg2: #0d1320; --card: #111827; --card2: #0b101b;
  --bd: #1f2937; --bd2: #334155; --txt: #e5e7eb; --mut: #94a3b8;
  --acc: #38bdf8; --ok: #10b981; --warn: #f59e0b; --bad: #ef4444; --purp: #a78bfa;
  --mono: ui-monospace, SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace;
  scrollbar-color: #475569 #0b101b;
}
html { box-sizing: border-box; font-size: 13px; }
body { margin: 0; padding: 12px 16px 26px; background: var(--bg); color: var(--txt); font-family: var(--mono); line-height: 1.45; }
:where(a, button, select, input, [tabindex="0"]):focus-visible { outline: 2px solid var(--acc); outline-offset: 2px; }
.skip-link { position: absolute; left: -9999px; top: 6px; background: #0284c7; color: #f8fafc; padding: 6px 10px; border-radius: 6px; z-index: 50; text-decoration: none; }
.skip-link:focus { left: 10px; }
.topbar {
  display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px;
  background: var(--card); border: 1px solid var(--bd); border-radius: 8px; padding: 10px 14px; margin-bottom: 10px;
}
.brand h1 { margin: 0; font-size: 15px; color: var(--acc); letter-spacing: 0.3px; }
.meta-row { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-top: 4px; font-size: 11px; color: var(--mut); }
.controls { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.ctrl-lbl { display: inline-flex; align-items: center; gap: 5px; font-size: 11.5px; color: var(--mut); }
select, input[type="text"] {
  background: #090e18; color: var(--txt); border: 1px solid var(--bd2); border-radius: 6px;
  padding: 5px 8px; min-block-size: 30px; font-family: inherit; font-size: 12px;
}
a.btn, button {
  background: #1e293b; color: var(--txt); border: 1px solid var(--bd2); border-radius: 6px;
  padding: 5px 11px; min-block-size: 30px; cursor: pointer; font-family: inherit; font-size: 11.5px;
  text-decoration: none; display: inline-flex; align-items: center; gap: 5px; white-space: nowrap;
}
a.btn:hover, button:hover:not(:disabled) { background: #334155; }
button:disabled { opacity: 0.45; cursor: not-allowed; }
.btn-primary { background: #0369a1; border-color: #0284c7; color: #f0f9ff; font-weight: 700; }
.btn-primary:hover:not(:disabled) { background: #0284c7; }
.btn-ok { background: #065f46; border-color: #10b981; color: #ecfdf5; font-weight: 700; }
.btn-alt { background: #312e81; border-color: #4f46e5; color: #eef2ff; font-weight: 700; }
.btn-alt:hover:not(:disabled) { background: #3730a3; }
.tf-group { display: inline-flex; gap: 4px; }
.tf-btn[aria-pressed="true"] { background: #0369a1; border-color: var(--acc); color: #f8fafc; font-weight: 700; }
.badge { display: inline-flex; align-items: center; padding: 2px 8px; border-radius: 999px; font-size: 10.5px; font-weight: 700; white-space: nowrap; }
.b-ok { background: #064e3b; color: #6ee7b7; border: 1px solid rgba(16, 185, 129, 0.35); }
.b-warn { background: #78350f; color: #fcd34d; border: 1px solid rgba(245, 158, 11, 0.35); }
.b-bad { background: #7f1d1d; color: #fca5a5; border: 1px solid rgba(239, 68, 68, 0.35); }
.b-info { background: #0c4a6e; color: #7dd3fc; border: 1px solid rgba(56, 189, 248, 0.35); }
.b-cyc { background: #312e81; color: #c4b5fd; border: 1px solid rgba(167, 139, 250, 0.4); }
.b-lock { background: #1e293b; color: #cbd5e1; border: 1px solid rgba(148, 163, 184, 0.35); }
.b-freeze { background: #7c2d12; color: #fdba74; border: 1px solid rgba(251, 146, 60, 0.45); margin-left: 4px; }
.b-long { background: #064e3b; color: #6ee7b7; padding: 1px 6px; border-radius: 4px; font-size: 10.5px; font-weight: 700; }
.b-short { background: #7f1d1d; color: #fca5a5; padding: 1px 6px; border-radius: 4px; font-size: 10.5px; font-weight: 700; }
.b-stub { background: #78350f; color: #fde68a; padding: 1px 5px; border-radius: 4px; font-size: 10px; font-weight: 700; margin-left: 4px; }
.tablist {
  display: flex; flex-wrap: nowrap; overflow-x: auto; gap: 4px; border-bottom: 1px solid var(--bd2);
  margin-bottom: 12px; scrollbar-width: thin; scroll-snap-type: inline proximity;
}
[role="tab"] {
  position: relative; flex: none; scroll-snap-align: start; background: transparent; border: 0;
  border-radius: 6px 6px 0 0; padding: 9px 14px; min-block-size: 36px; color: var(--mut); font-weight: 600; font-size: 12px;
}
[role="tab"]:hover:not([aria-selected="true"]) { color: var(--txt); background: rgba(148, 163, 184, 0.08); }
[role="tab"][aria-selected="true"] { color: var(--acc); background: rgba(56, 189, 248, 0.09); }
[role="tab"][aria-selected="true"]::after { content: ""; position: absolute; inset: auto 0 0; border-block-end: 3px solid var(--acc); }
[role="tabpanel"][hidden], [hidden] { display: none !important; }
.card-sec { background: var(--card); border: 1px solid var(--bd); border-radius: 8px; padding: 12px; margin-bottom: 12px; }
.sec-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 10px; }
.sec-head h2 { margin: 0; font-size: 13.5px; color: var(--acc); }
.sub { color: var(--mut); font-size: 11px; }
.grid-kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(175px, 1fr)); gap: 10px; margin-bottom: 12px; }
.grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-bottom: 12px; }
.grid-3 { display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 10px; margin-bottom: 12px; }
.grid-4 { display: grid; grid-template-columns: repeat(auto-fit, minmax(215px, 1fr)); gap: 10px; margin-bottom: 12px; }
.grid-5 { display: grid; grid-template-columns: repeat(auto-fit, minmax(195px, 1fr)); gap: 10px; margin-bottom: 12px; }
@media (max-width: 980px) { .grid-2 { grid-template-columns: 1fr; } }
.card { background: var(--card2); border: 1px solid var(--bd); border-radius: 8px; padding: 10px 12px; }
.lbl { color: var(--mut); font-size: 10.5px; text-transform: uppercase; letter-spacing: 0.4px; margin-bottom: 4px; }
.val { font-size: 17px; font-weight: 700; }
.table-wrap {
  overflow: auto; max-inline-size: 100%; max-block-size: 470px; border: 1px solid var(--bd);
  border-radius: 6px; background: var(--card2); scrollbar-width: thin;
}
.table-wrap.short { max-block-size: 320px; }
table { width: 100%; border-collapse: separate; border-spacing: 0; font-size: 11.5px; font-variant-numeric: tabular-nums; }
thead th {
  position: sticky; inset-block-start: 0; z-index: 3; background: #0f172a; color: var(--mut);
  font-weight: 600; padding: 7px 8px; border-bottom: 1px solid var(--bd2); text-align: right; white-space: nowrap;
}
thead th.l { z-index: 4; inset-inline-start: 0; }
th.l, td.l { text-align: left; }
tbody td, tbody th[scope="row"] { padding: 6px 8px; border-bottom: 1px solid rgba(31, 41, 55, 0.72); text-align: right; white-space: nowrap; }
tbody th[scope="row"] {
  position: sticky; inset-inline-start: 0; z-index: 1; background: var(--card2);
  text-align: left; font-weight: 700; color: var(--txt);
}
tbody tr.clickable { cursor: pointer; }
tbody tr.clickable:hover { background: rgba(56, 189, 248, 0.08); }
tbody tr.clickable:hover th[scope="row"] { background: #102033; }
tbody tr.row-sel { background: rgba(56, 189, 248, 0.14); }
tbody tr.row-sel th[scope="row"] { background: #12283f; }
tbody tr.row-danger { background: rgba(239, 68, 68, 0.14); }
tbody tr.row-zombie { background: rgba(245, 158, 11, 0.08); }
.hm-cell { cursor: pointer; text-align: right; transition: outline-color 0.15s; border-left: 1px solid rgba(31, 41, 55, 0.6); }
.hm-cell:hover { filter: brightness(1.18); }
.hm-active { outline: 2px solid var(--acc); outline-offset: -2px; }
.hm-val { font-weight: 700; display: block; }
.hm-pct { font-size: 10.5px; color: var(--mut); display: block; }
.chart-box { background: #070b12; border: 1px solid var(--bd); border-radius: 6px; padding: 6px; margin-bottom: 10px; }
canvas.chart { display: block; width: 100%; height: 340px; touch-action: pan-y; }
canvas.chart.sm { height: 260px; }
.bar-track { position: relative; height: 14px; background: #1e293b; border-radius: 7px; margin: 22px 0 6px; }
.bar-fill { height: 100%; border-radius: 7px; background: linear-gradient(90deg, #0284c7, #10b981); transition: width 0.25s ease; }
.bar-tick { position: absolute; top: -4px; bottom: -4px; width: 2px; background: #f8fafc; z-index: 3; }
.bar-tick-lbl { position: absolute; top: -18px; transform: translateX(-50%); font-size: 10px; color: var(--mut); white-space: nowrap; }
.info-banner {
  background: rgba(56, 189, 248, 0.09); border: 1px solid rgba(56, 189, 248, 0.35);
  color: #bae6fd; border-radius: 6px; padding: 10px 12px; margin-bottom: 12px; font-size: 12px;
}
.filters, .pager { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; margin-bottom: 10px; }
.pager { margin-top: 10px; margin-bottom: 0; }
.pos { color: var(--ok); font-weight: 600; }
.neg { color: var(--bad); font-weight: 600; }
.warn { color: var(--warn); font-weight: 600; }
.mut { color: var(--mut); }
.info { color: var(--acc); font-weight: 600; }
pre {
  margin: 0; padding: 10px; background: #060910; border: 1px solid var(--bd); border-radius: 6px;
  overflow: auto; max-height: 360px; font-size: 11px; line-height: 1.4; color: #cbd5e1;
}
@media (prefers-reduced-motion: reduce) { .bar-fill, .hm-cell { transition: none; } }
"""
