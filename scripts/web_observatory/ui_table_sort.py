"""Universal client-side HTML table column sorter (0 CDNs, preserves UI-01 server sort)."""
from __future__ import annotations

TABLE_SORT_CSS: str = r"""
thead th.usort-th { padding: 0; }
.usort-btn {
  width: 100%; background: transparent; border: 0; border-radius: 0; padding: 7px 8px;
  min-block-size: 30px; color: inherit; font-weight: 600; font-size: inherit;
  display: inline-flex; align-items: center; justify-content: flex-end; gap: 4px; cursor: pointer;
}
thead th.l .usort-btn { justify-content: flex-start; }
.usort-btn:hover:not(:disabled) { background: rgba(56, 189, 248, 0.11); color: #f8fafc; }
thead th[aria-sort="ascending"] .usort-btn,
thead th[aria-sort="descending"] .usort-btn { color: var(--acc, #38bdf8); background: rgba(56, 189, 248, 0.09); }
.usort-ind { font-size: 10px; opacity: 0.55; flex: none; }
thead th[aria-sort] .usort-ind { opacity: 1; color: var(--acc, #38bdf8); }
"""

TABLE_SORT_JS: str = r"""
window.vortexTableSort = (() => {
  const _state = Object.create(null);
  const _collator = typeof Intl !== "undefined" && Intl.Collator
    ? new Intl.Collator(undefined, { numeric: true, sensitivity: "base" })
    : { compare: (a, b) => String(a).localeCompare(String(b)) };

  function _cellText(td) {
    if (!td) return "";
    const raw = (td.dataset && td.dataset.sortVal != null) ? td.dataset.sortVal : td.textContent;
    return String(raw || "").replace(/\s+/g, " ").trim();
  }

  function _parseVal(txt) {
    if (!txt || txt === "-" || txt === "\u2014" || txt === "N/A" || txt === "Sin datos") {
      return { empty: true, num: null, str: "" };
    }
    const dhm = txt.match(/^(\d+)d\s+(\d+)h\s+(\d+)m/i);
    if (dhm) {
      const secs = Number(dhm[1]) * 86400 + Number(dhm[2]) * 3600 + Number(dhm[3]) * 60;
      return { empty: false, num: secs, str: txt };
    }
    const hms = txt.match(/^(\d+)h\s+(\d+)m\s+(\d+)s/i);
    if (hms) {
      const secs = Number(hms[1]) * 3600 + Number(hms[2]) * 60 + Number(hms[3]);
      return { empty: false, num: secs, str: txt };
    }
    const dur = txt.match(/^([+-]?\d+(?:\.\d+)?)\s*(ms|s|m|h)\b/i);
    if (dur) {
      const mul = { ms: 0.001, s: 1, m: 60, h: 3600 }[dur[2].toLowerCase()] || 1;
      return { empty: false, num: Number(dur[1]) * mul, str: txt };
    }
    const numM = txt.match(/^([+-])?\s*\$?\s*([+-]?\d[\d,]*(?:\.\d+)?)(?:\s*(?:%|bps?|x|MiB|KiB|B|flushes|ciclos)?(?:\b|$|\s|\(|\/))/i);
    if (numM) {
      let val = Number(numM[2].replace(/,/g, ""));
      if (numM[1] === "-") val = -Math.abs(val);
      if (Number.isFinite(val)) return { empty: false, num: val, str: txt };
    }
    return { empty: false, num: null, str: txt };
  }

  function _cmpParsed(a, b, dir) {
    if (a.empty && b.empty) return 0;
    if (a.empty) return 1;
    if (b.empty) return -1;
    let c = 0;
    if (a.num !== null && b.num !== null) {
      c = a.num === b.num ? 0 : (a.num < b.num ? -1 : 1);
    } else if (a.num !== null) {
      c = -1;
    } else if (b.num !== null) {
      c = 1;
    } else {
      c = _collator.compare(a.str, b.str);
    }
    return dir === "asc" ? c : -c;
  }

  function _syncHeaders(tbl, col, dir) {
    const row = tbl.tHead && tbl.tHead.rows && tbl.tHead.rows[0];
    if (!row) return;
    [...row.cells].forEach((th, idx) => {
      if (idx === col && dir) {
        th.setAttribute("aria-sort", dir === "asc" ? "ascending" : "descending");
      } else {
        th.removeAttribute("aria-sort");
      }
      const ind = th.querySelector(".usort-ind");
      if (ind) ind.textContent = (idx === col && dir) ? (dir === "asc" ? "\u25b2" : "\u25bc") : "\u21c5";
    });
  }

  function sortTable(tbl, colIdx, forcedDir) {
    if (!tbl || tbl.dataset.serverSort === "1" || tbl.classList.contains("mx-table")) return;
    const tb = tbl.tBodies && tbl.tBodies[0];
    if (!tb) return;
    const row = tbl.tHead && tbl.tHead.rows && tbl.tHead.rows[0];
    const th = row && row.cells[colIdx];
    const id = tbl.id || "";
    const prev = id ? _state[id] : null;
    const defDir = (th && th.classList.contains("l")) ? "asc" : "desc";
    let dir = forcedDir || defDir;
    if (!forcedDir && prev && prev.col === colIdx) {
      dir = prev.dir === "desc" ? "asc" : "desc";
    }
    if (id) _state[id] = { col: colIdx, dir };
    _syncHeaders(tbl, colIdx, dir);

    const rows = [...tb.rows];
    if (rows.length <= 1) return;
    if (rows.length === 1 && rows[0].cells.length <= 1) return;
    const decorated = rows
      .filter((tr) => !(tr.cells.length === 1 && Number(tr.cells[0].colSpan || 1) > 1))
      .map((tr, orig) => ({ tr, orig, val: _parseVal(_cellText(tr.cells[colIdx])) }));
    if (!decorated.length) return;
    decorated.sort((a, b) => _cmpParsed(a.val, b.val, dir) || (a.orig - b.orig));
    const useMoveBefore = typeof tb.moveBefore === "function";
    for (const item of decorated) {
      if (useMoveBefore) tb.moveBefore(item.tr, null);
      else tb.appendChild(item.tr);
    }
  }

  function enhanceTable(tbl) {
    if (!tbl || tbl.dataset.serverSort === "1" || tbl.classList.contains("mx-table") || tbl.dataset.sortableBound === "1") return;
    const row = tbl.tHead && tbl.tHead.rows && tbl.tHead.rows[0];
    if (!row) return;
    tbl.dataset.sortableBound = "1";
    [...row.cells].forEach((th, colIdx) => {
      if (th.dataset.nosort === "1" || th.querySelector("button")) return;
      th.classList.add("usort-th");
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "usort-btn";
      btn.setAttribute("aria-description", "Ordenar columna");
      while (th.firstChild) btn.appendChild(th.firstChild);
      const ind = document.createElement("span");
      ind.className = "usort-ind";
      ind.setAttribute("aria-hidden", "true");
      ind.textContent = "\u21c5";
      btn.appendChild(ind);
      btn.addEventListener("click", () => sortTable(tbl, colIdx, null));
      th.appendChild(btn);
    });
  }

  function initAll() {
    document.querySelectorAll('table[data-sortable="1"]').forEach(enhanceTable);
  }

  function applySort(tableOrId) {
    const tbl = typeof tableOrId === "string" ? document.getElementById(tableOrId) : tableOrId;
    if (!tbl || tbl.dataset.serverSort === "1" || tbl.classList.contains("mx-table")) return;
    enhanceTable(tbl);
    const st = tbl.id ? _state[tbl.id] : null;
    if (st) sortTable(tbl, st.col, st.dir);
  }

  function getState(tableId) { return _state[tableId] ? { ..._state[tableId] } : null; }
  return { initAll, enhanceTable, sortTable, applySort, getState, _parseVal };
})();
"""

__all__ = ["TABLE_SORT_CSS", "TABLE_SORT_JS"]
