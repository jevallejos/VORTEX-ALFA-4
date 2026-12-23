"""Continuous Uptime Xd Yh Zm bar, global MODE-DRAIN button/banner, 3-arm Manual steppers, & cycles UI."""
from __future__ import annotations

OPERATOR_CTRL_CSS: str = r"""
.op-bar {
  display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px;
  background: var(--card, #0b1324); border: 1px solid var(--bd, rgba(148,163,184,0.2));
  border-radius: 9px; padding: 8px 12px; margin-bottom: 10px;
}
.uptime-box, .op-mid, .op-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.op-lbl { font-size: 10.5px; font-weight: 700; color: var(--mut, #94a3b8); letter-spacing: 0.5px; }
.uptime-val {
  font-size: 15px; font-weight: 800; color: #f8fafc; font-variant-numeric: tabular-nums;
  padding: 2px 9px; border-radius: 6px; background: rgba(56, 189, 248, 0.12); border: 1px solid rgba(56, 189, 248, 0.35);
}
.uptime-pill { display: inline-flex; align-items: center; gap: 6px; }
.uptime-dot { width: 8px; height: 8px; border-radius: 50%; background: currentColor; display: inline-block; }
.uptime-pill.is-live .uptime-dot { animation: vtxPulse 1.6s ease-in-out infinite; }
.b-cyc-arm { background: #1e293b; color: #a78bfa; border: 1px solid rgba(167, 139, 250, 0.45); font-size: 10px; padding: 1px 6px; border-radius: 999px; font-weight: 700; }
.btn-drain { font-weight: 800; border-radius: 7px; padding: 5px 12px; min-block-size: 30px; transition: filter 0.15s ease; }
.btn-drain-off { background: #1e293b; color: #e2e8f0; border: 1px solid rgba(148, 163, 184, 0.45); }
.btn-drain-on {
  background: #78350f; color: #fef3c7; border: 1px solid #f59e0b;
  box-shadow: 0 0 10px rgba(245, 158, 11, 0.32); animation: vtxPulse 1.8s ease-in-out infinite;
}
.btn-drain-ready { background: #065f46; color: #d1fae5; border: 1px solid #10b981; }
.drain-banner {
  background: linear-gradient(90deg, rgba(180, 83, 9, 0.28), rgba(120, 53, 15, 0.22));
  border: 1px solid rgba(251, 191, 36, 0.65); color: #fde68a; border-radius: 7px;
  padding: 6px 12px; margin-bottom: 10px; font-size: 11.5px; font-weight: 700;
}
.drain-banner.is-ready {
  background: rgba(6, 78, 59, 0.35); border-color: rgba(52, 211, 153, 0.65); color: #a7f3d0;
}
.stp-box {
  display: inline-flex; align-items: center; gap: 4px; background: rgba(124, 45, 18, 0.35);
  border: 1px solid rgba(251, 146, 60, 0.55); border-radius: 6px; padding: 1px 4px 1px 6px;
}
.stp-lbl { font-size: 9px; color: #fdba74; font-weight: 700; }
.stp-val {
  min-width: 48px; text-align: center; font-size: 10.5px; font-weight: 800; color: #fff7ed;
  font-variant-numeric: tabular-nums;
}
.stp-val.is-on { color: #fde047; }
.stp-btns { display: inline-flex; flex-direction: column; gap: 1px; }
.stp-btn {
  padding: 0 5px; min-block-size: 13px; line-height: 12px; font-size: 8.5px; font-weight: 800;
  background: #9a3412; color: #fff7ed; border: 1px solid rgba(251, 146, 60, 0.7); border-radius: 3px; cursor: pointer;
}
.stp-btn:hover:not(:disabled) { background: #c2410c; }
.f15-hi, .mx-f15, .mx-vl-f15, .b-f15 {
  background: rgba(234, 179, 8, 0.16); color: #fde047; border: 1px solid rgba(250, 204, 21, 0.5);
  border-radius: 5px; padding: 0 5px; font-weight: 800; white-space: nowrap;
}
.f15-val { color: #fde047; font-weight: 800; }
@keyframes vtxPulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.68; } }
@media (prefers-reduced-motion: reduce) {
  .uptime-pill.is-live .uptime-dot, .btn-drain-on { animation: none; }
}
"""


def render_operator_bar_html() -> str:
    """Return shared continuous Uptime Xd Yh Zm, global Cycles badge, and MODE-DRAIN bar HTML."""
    return (
        '<section class="op-bar" aria-label="Uptime continuo, ciclos y MODE-DRAIN">\n'
        '  <div class="uptime-box"><span class="op-lbl">UPTIME CONTINUO</span>'
        '<span id="uptimeDhm" class="uptime-val">0d 00h 00m</span>'
        '<span id="uptimeLivePill" class="badge uptime-pill b-warn" role="status" aria-live="polite">'
        '<span class="uptime-dot" aria-hidden="true"></span><span>WAITING</span></span></div>\n'
        '  <div class="op-mid"><span id="cycGlobalBadge" class="badge b-cyc">Ciclos: 0 (M3: 0 &bull; M5: 0 &bull; M4: 0)</span></div>\n'
        '  <div class="op-actions"><button type="button" id="btnDrainMode" class="btn-drain btn-drain-off" aria-pressed="false" onclick="toggleGlobalDrainMode()">MODE-DRAIN: OFF</button></div>\n'
        '</section>\n'
        '<div id="drainBanner" class="drain-banner" role="status" hidden></div>\n'
    )


OPERATOR_CTRL_JS: str = r"""
const _DRAIN_CTRL = { lockUntil: 0, lockedState: false };
const _STP = {
  bps: Object.create(null), lockUntil: Object.create(null),
  debounce: Object.create(null), holdWait: null, holdTick: null, lastPtrMs: 0,
};

function fmtUptimeDhm(uptimeSecs, elapsedH) {
  const secs = uptimeSecs != null && isFinite(Number(uptimeSecs))
    ? Math.max(0, Math.floor(Number(uptimeSecs)))
    : Math.max(0, Math.round(Number(elapsedH || 0) * 3600));
  const totM = Math.floor(secs / 60);
  const d = Math.floor(totM / 1440), h = Math.floor((totM % 1440) / 60), m = totM % 60;
  const p2 = (n) => (n < 10 ? "0" : "") + n;
  return `${d}d ${p2(h)}h ${p2(m)}m`;
}

function computeCycleTotalsUi(d) {
  const ct = d && d.cycle_totals;
  if (ct && typeof ct.global === "number" && ct.by_group && ct.by_arm) return ct;
  const byArm = Object.create(null);
  const byGroup = { M3: 0, M5: 0, M4: 0 };
  let global = 0;
  ((d && d.portfolios) || []).forEach((p) => {
    const arm = String(p.arm || "");
    const c = Math.max(0, Number(p.cycles_completed || 0));
    global += c;
    if (arm) byArm[arm] = (byArm[arm] || 0) + c;
    if (arm.startsWith("M3")) byGroup.M3 += c;
    else if (arm.startsWith("M5")) byGroup.M5 += c;
    else if (arm) byGroup.M4 += c;
  });
  return { global, by_group: byGroup, by_arm: byArm };
}

function renderOperatorBar(d) {
  const st = String((d && d.status) || "WAITING").toUpperCase();
  const upEl = byId("uptimeDhm");
  if (upEl) upEl.textContent = fmtUptimeDhm(d && d.uptime_secs, d && d.elapsed_h);
  const pill = byId("uptimeLivePill");
  if (pill) {
    const live = st === "RUNNING" || st === "PULSE";
    const eof = st === "FINAL_SUMMARY" || st === "EOF";
    const cls = live ? "badge uptime-pill b-ok is-live" : (eof ? "badge uptime-pill b-info" : "badge uptime-pill b-warn");
    const txt = live ? "ACTIVO \u00b7 CONTINUO" : (eof ? "DETENIDO (EOF)" : st);
    if (pill.className !== cls) pill.className = cls;
    const sp = pill.querySelector("span:last-child");
    if (sp && sp.textContent !== txt) sp.textContent = txt;
  }
  const cyc = computeCycleTotalsUi(d);
  const cycB = byId("cycGlobalBadge");
  if (cycB) {
    const g = cyc.by_group || {};
    cycB.textContent = `Ciclos: ${cyc.global || 0} (M3: ${g.M3 || 0} \u00b7 M5: ${g.M5 || 0} \u00b7 M4: ${g.M4 || 0})`;
  }
  const srvOpen = (d && d.total_open_positions != null)
    ? Number(d.total_open_positions)
    : ((d && d.portfolios) || []).reduce((s, p) => s + Number(p.active_slots || 0), 0);
  const now = Date.now();
  const srvDrain = Boolean(d && d.global_drain_mode);
  const drainOn = now < _DRAIN_CTRL.lockUntil ? _DRAIN_CTRL.lockedState : srvDrain;
  if (now >= _DRAIN_CTRL.lockUntil || srvDrain === _DRAIN_CTRL.lockedState) {
    if (srvDrain === _DRAIN_CTRL.lockedState) _DRAIN_CTRL.lockUntil = 0;
  }
  const btn = byId("btnDrainMode");
  if (btn) {
    btn.setAttribute("aria-pressed", drainOn ? "true" : "false");
    if (!drainOn) {
      btn.className = "btn-drain btn-drain-off";
      btn.textContent = "MODE-DRAIN: OFF";
    } else if (srvOpen > 0) {
      btn.className = "btn-drain btn-drain-on";
      btn.textContent = `MODE-DRAIN: ON \u00b7 ${srvOpen} abiertas`;
    } else {
      btn.className = "btn-drain btn-drain-ready";
      btn.textContent = "MODE-DRAIN: ON \u00b7 0 abiertas (LISTO)";
    }
  }
  const bnr = byId("drainBanner");
  if (bnr) {
    bnr.hidden = !drainOn;
    if (drainOn) {
      bnr.className = srvOpen === 0 ? "drain-banner is-ready" : "drain-banner";
      bnr.textContent = srvOpen === 0
        ? "MODE-DRAIN ACTIVO \u2014 0 nuevas entradas \u00b7 0 posiciones abiertas (LISTO para detener servicio)"
        : `MODE-DRAIN ACTIVO \u2014 0 nuevas entradas \u00b7 ${srvOpen} posiciones abiertas esperando cierre natural`;
    }
  }
}

async function toggleGlobalDrainMode() {
  const btn = byId("btnDrainMode");
  const cur = Boolean(btn && btn.getAttribute("aria-pressed") === "true");
  const next = !cur;
  const msg = next
    ? "Activar MODE-DRAIN global?\nCongelara TODAS las nuevas entradas y cancelara ordenes limite pendientes en los 64 portafolios, dejando vivos los zombis abiertos hasta su cierre natural."
    : "Desactivar MODE-DRAIN global?\nReanudara nuevas entradas en los 64 portafolios desde el siguiente tick.";
  if (!window.confirm(msg)) return;
  _DRAIN_CTRL.lockedState = next;
  _DRAIN_CTRL.lockUntil = Date.now() + 2800;
  renderOperatorBar({ ...(window.MX ? MX.status : (window.ST ? ST.status : {})), global_drain_mode: next });
  const bar = byId("manualStatusMsg");
  if (bar) { bar.className = "badge b-info"; bar.textContent = "Enviando MODE-DRAIN..."; }
  try {
    const r = await fetch("/api/system/drain-mode", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ enabled: next }),
    });
    const data = await r.json().catch(() => ({}));
    if (bar) {
      bar.className = "badge " + (r.ok ? "b-ok" : "b-bad");
      bar.textContent = r.ok ? `MODE-DRAIN=${next ? "ON" : "OFF"} (${data.cmd_id || "ack"})` : `Error HTTP ${r.status}: ${data.detail || data.error || "?"}`;
    }
    if (!r.ok) _DRAIN_CTRL.lockUntil = 0;
    setTimeout(() => { if (typeof refreshStatus === "function") refreshStatus(); else if (typeof refreshMatrix === "function") refreshMatrix(); }, 1200);
  } catch (e) {
    _DRAIN_CTRL.lockUntil = 0;
    if (bar) { bar.className = "badge b-bad"; bar.textContent = "Error red MODE-DRAIN: " + String(e); }
  }
}

function fmtTargetBps(bps) {
  const b = Math.max(0, Math.min(590, Math.round(Number(bps || 0))));
  return b <= 0 ? "OFF" : `+${(b / 100).toFixed(2)}%`;
}

function _normStpArm(arm) {
  const c = typeof canonManualArm === "function" ? canonManualArm(arm) : "";
  return c || String(arm || "M4Manual").trim() || "M4Manual";
}

function _stpKey(arm, tier) {
  return `${_normStpArm(arm)}|${String(tier || "")}`;
}

function _parseStpArgs(a, b, c, argc) {
  if (argc >= 3 || (typeof b === "string" && /^Tier/i.test(b))) {
    return [_normStpArm(a), String(b || ""), c];
  }
  return ["M4Manual", String(a || ""), b];
}

function renderManualStepperHtml(armOrTier, tierOrBps, bpsArg) {
  const [arm, tier, rawBps] = _parseStpArgs(armOrTier, tierOrBps, bpsArg, arguments.length);
  const b = Math.max(0, Math.min(590, Math.round(Number(rawBps || 0))));
  const valCls = b > 0 ? "stp-val is-on" : "stp-val";
  return `<div class="stp-box" data-stp-arm="${esc(arm)}" data-stp-tier="${esc(tier)}" onclick="event.stopPropagation()">`
    + `<span class="stp-lbl">Auto</span>`
    + `<span class="${valCls}" id="stpVal-${esc(arm)}-${esc(tier)}">${esc(fmtTargetBps(b))}</span>`
    + `<span class="stp-btns">`
    + `<button type="button" class="stp-btn" data-stp-arm="${esc(arm)}" data-stp-tier="${esc(tier)}" data-delta="1" title="Subir +0.01% (max +5.90%)" aria-label="Subir target ${esc(arm)} ${esc(tier)} +0.01%">&#9650;</button>`
    + `<button type="button" class="stp-btn" data-stp-arm="${esc(arm)}" data-stp-tier="${esc(tier)}" data-delta="-1" title="Bajar -0.01% (min OFF)" aria-label="Bajar target ${esc(arm)} ${esc(tier)} -0.01%">&#9660;</button>`
    + `</span></div>`;
}

function _paintStepperTier(arm, tier, bps) {
  const cArm = _normStpArm(arm);
  document.querySelectorAll(`.stp-box[data-stp-arm="${cArm}"][data-stp-tier="${tier}"] .stp-val`).forEach((el) => {
    el.textContent = fmtTargetBps(bps);
    el.className = bps > 0 ? "stp-val is-on" : "stp-val";
  });
}

function syncManualStepper(armOrTier, tierOrSrvBps, srvBpsArg) {
  const [arm, tier, rawSrv] = _parseStpArgs(armOrTier, tierOrSrvBps, srvBpsArg, arguments.length);
  const key = _stpKey(arm, tier);
  const srv = Math.max(0, Math.min(590, Math.round(Number(rawSrv || 0))));
  const now = Date.now();
  const lock = Number(_STP.lockUntil[key] || 0);
  if (now < lock && _STP.bps[key] !== srv) {
    _paintStepperTier(arm, tier, _STP.bps[key]);
    return;
  }
  if (srv === _STP.bps[key]) _STP.lockUntil[key] = 0;
  _STP.bps[key] = srv;
  _paintStepperTier(arm, tier, srv);
}

async function _sendManualTarget(arm, tier, bps) {
  const cArm = _normStpArm(arm);
  const bar = byId("manualStatusMsg");
  if (bar) { bar.className = "badge b-info"; bar.textContent = `Fijando ${cArm} ${tier} ${fmtTargetBps(bps)}...`; }
  try {
    const r = await fetch("/api/manual/set-target", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ arm: cArm, tier, target_bps: bps }),
    });
    const data = await r.json().catch(() => ({}));
    if (bar) {
      bar.className = "badge " + (r.ok ? "b-ok" : "b-bad");
      bar.textContent = r.ok ? `Target ${cArm} ${tier}=${fmtTargetBps(bps)} (${data.cmd_id || "ack"})` : `Error HTTP ${r.status}: ${data.detail || data.error || "?"}`;
    }
  } catch (e) {
    if (bar) { bar.className = "badge b-bad"; bar.textContent = "Error red target: " + String(e); }
  }
}

function stepManualTarget(armOrTier, tierOrDelta, deltaArg) {
  const [arm, tier, rawDelta] = _parseStpArgs(armOrTier, tierOrDelta, deltaArg, arguments.length);
  const key = _stpKey(arm, tier);
  const cur = Math.max(0, Math.min(590, Math.round(Number(_STP.bps[key] || 0))));
  const next = Math.max(0, Math.min(590, cur + Number(rawDelta || 0)));
  _STP.bps[key] = next;
  _STP.lockUntil[key] = Date.now() + 2500;
  _paintStepperTier(arm, tier, next);
  if (_STP.debounce[key]) clearTimeout(_STP.debounce[key]);
  _STP.debounce[key] = setTimeout(() => _sendManualTarget(arm, tier, _STP.bps[key]), 450);
}

function _stopStpHold() {
  if (_STP.holdWait) { clearTimeout(_STP.holdWait); _STP.holdWait = null; }
  if (_STP.holdTick) { clearInterval(_STP.holdTick); _STP.holdTick = null; }
}

function initOperatorControls() {
  if (document.body && document.body.dataset.opCtrlInit === "1") return;
  if (document.body) document.body.dataset.opCtrlInit = "1";
  const findBtn = (t) => (t && t.closest ? t.closest(".stp-btn[data-stp-tier][data-delta]") : null);
  document.addEventListener("pointerdown", (e) => {
    const btn = findBtn(e.target);
    if (!btn || e.button > 0) return;
    e.stopPropagation();
    _stopStpHold();
    _STP.lastPtrMs = Date.now();
    const arm = btn.dataset.stpArm || "M4Manual", tier = btn.dataset.stpTier, delta = Number(btn.dataset.delta || 0);
    stepManualTarget(arm, tier, delta);
    _STP.holdWait = setTimeout(() => {
      _STP.holdTick = setInterval(() => stepManualTarget(arm, tier, delta), 55);
    }, 340);
  });
  ["pointerup", "pointercancel", "pointerleave"].forEach((ev) => document.addEventListener(ev, _stopStpHold));
  document.addEventListener("click", (e) => {
    const btn = findBtn(e.target);
    if (!btn) return;
    e.stopPropagation();
    if (Date.now() - _STP.lastPtrMs < 400) return;
    stepManualTarget(btn.dataset.stpArm || "M4Manual", btn.dataset.stpTier, Number(btn.dataset.delta || 0));
  });
}
"""

__all__ = ["OPERATOR_CTRL_CSS", "OPERATOR_CTRL_JS", "render_operator_bar_html"]
