"""Floating 16-arm tooltip metadata, CSS, and delegated hover/focus JS for /matrix."""
from __future__ import annotations

import json

_U_M3 = "M3_11 (11 pares)"
_U_M5 = "M5_HEAVY_17 (+AAVE,LTC,INJ,HBAR,APT,OP)"
_U_M4 = "UNIVERSE_18 (+PENDLE,AAVE,ALGO,EDEN,ENA,STRK,1000PEPE)"
_ALERT_REF = "Telegram Tier200: Silenciado (Ref) + BG-01 [1T]"
_ALERT_T01 = "Telegram Tier200: Silenciado (Target01) + BG-01 [1T]"
_ALERT_MAN_SIL = "Telegram Tier200: Silenciado (Manual M3/M5) + BG-01 [1T]"
_ALERT_ACT = "Telegram Tier200: Activo + BG-01 [1T]"


def _entry(
    code: str, arm: str, fam: str, pairs: int, desc: str, univ: str, cyc: str,
    alerts: str, *, volcap: bool = True, hyper: bool = False, a24: bool = False, exp05: bool = False, poda: bool = False,
) -> dict[str, object]:
    return {
        "title": f"{code} / {arm} \u2022 {fam} ({pairs} pares)",
        "desc": desc,
        "universe": univ,
        "cycle": cyc,
        "defenses": {"volcap": volcap, "hyper": hyper, "a24": a24, "exp05": exp05, "poda": poda},
        "alerts": alerts,
    }


ARM_TOOLTIP_META: dict[str, dict[str, object]] = {
    "M3Ref": _entry(
        "M3R", "M3Ref", "M3", 11,
        "Control clasico congelado sobre 11 majors sin ciclos; corta perdidas fuertes con Poda L2A/L2B (-9.45%) y barre ganancias en Option A+.",
        _U_M3, "OptA+", _ALERT_REF, volcap=False, poda=True,
    ),
    "M3CycleV2": _entry(
        "M3V2", "M3CycleV2", "M3", 11,
        "Nucleo principal con ciclo unico CycleV2 (desbloqueo 24h, rampa 10%->35% a 49h, NET 50/50, inmunidad bebes 30m) sobre 11 majors.",
        _U_M3, "CycleV2 24h 10-35%", _ALERT_ACT, hyper=True,
    ),
    "M3TargetV3": _entry(
        "M3V3", "M3TargetV3", "M3", 11,
        "Laboratorio Target ALL sobre 11 majors; sin reloj 24h, cierra 100% abiertas al cruzar +1.0% neto post-taker y reinicia ciclo.",
        _U_M3, "Target +1% ALL", _ALERT_ACT, hyper=True,
    ),
    "M3Target01": _entry(
        "M3T1", "M3Target01", "M3", 11,
        "Base Ref + TargetMtmAll (+0.10% T100/200, +0.07% T1000/2000) sobre 11 majors; 50% Vault NET_50_50 (Carve-Out) + Poda L2A.",
        _U_M3, "Target +0.10%/+0.07% ALL (50% Vault NET_50_50)", _ALERT_T01, volcap=False, poda=True,
    ),
    "M3Manual": _entry(
        "M3M", "M3Manual", "M3", 11,
        "Brazo discrecional Opcion A sobre 11 majors con VolCap 120 + Hyper1200 (sin A2.4 ni EXP_05), Stepper \u25b2/\u25bc por Tier (OFF / +0.01%..+5.90% NET_50_50), Fondo 1/5 asistido y silenciado en Telegram Tier200.",
        _U_M3, "Manual Stepper (OFF/+0.01%..+5.90%) + F1/5", _ALERT_MAN_SIL, volcap=True, hyper=True, a24=False, exp05=False, poda=False,
    ),
    "M5HeavyRef": _entry(
        "M5R", "M5HeavyRef", "M5", 17,
        "Control clasico congelado (sin ciclos, Poda L2A/L2B) sobre 17 pesadas (M3_11 + AAVE, LTC, INJ, HBAR, APT, OP).",
        _U_M5, "OptA+", _ALERT_REF, volcap=False, poda=True,
    ),
    "M5HeavyCycleV2": _entry(
        "M5V2", "M5HeavyCycleV2", "M5", 17,
        "Expansion de CycleV2 (24h, 10%->35%, NET 50/50) sobre 17 pesadas para medir atraccion causal 1:1 frente a M3V2.",
        _U_M5, "CycleV2 24h 10-35%", _ALERT_ACT, hyper=True,
    ),
    "M5HeavyTargetV3": _entry(
        "M5V3", "M5HeavyTargetV3", "M5", 17,
        "Laboratorio Target ALL sobre 17 pesadas; sin reloj 24h, cierra 100% abiertas al cruzar +1.0% neto post-taker y reinicia ciclo.",
        _U_M5, "Target +1% ALL", _ALERT_ACT, hyper=True,
    ),
    "M5HeavyTarget01": _entry(
        "M5T1", "M5HeavyTarget01", "M5", 17,
        "Base Ref + TargetMtmAll (+0.10% T100/200, +0.07% T1000/2000) sobre 17 pesadas; 50% Vault NET_50_50 (Carve-Out) + Poda L2A.",
        _U_M5, "Target +0.10%/+0.07% ALL (50% Vault NET_50_50)", _ALERT_T01, volcap=False, poda=True,
    ),
    "M5Manual": _entry(
        "M5M", "M5Manual", "M5", 17,
        "Brazo discrecional Opcion A sobre 17 pesadas con VolCap 120 + Hyper1200 (sin A2.4 ni EXP_05), Stepper \u25b2/\u25bc por Tier (OFF / +0.01%..+5.90% NET_50_50), Fondo 1/5 asistido y silenciado en Telegram Tier200.",
        _U_M5, "Manual Stepper (OFF/+0.01%..+5.90%) + F1/5", _ALERT_MAN_SIL, volcap=True, hyper=True, a24=False, exp05=False, poda=False,
    ),
    "M4Ref": _entry(
        "M4R", "M4Ref", "M4", 18,
        "Control historico longitudinal sobre 18 pares (con PENDLE y EXTRA_6), sin ciclos y con Poda L2A/L2B.",
        _U_M4, "OptA+", _ALERT_REF, volcap=False, poda=True,
    ),
    "M4FortressV3": _entry(
        "M4F3", "M4FortressV3", "M4", 18,
        "Fortaleza de referencia sobre 18 pares; combina CycleV2 (24h, 10%->35%) con escudo anti-tormentas StormShield A2.4 (72/40 bps).",
        _U_M4, "CycleV2 24h 10-35%", _ALERT_ACT, hyper=True, a24=True,
    ),
    "M4TargetV3": _entry(
        "M4V3", "M4TargetV3", "M4", 18,
        "Laboratorio Target ALL +1.0% (4 tiers) sobre 18 pares, sin CycleV2, protegido con StormShield A2.4 y filtro direccional EXP_05 (+-600/+-300 6h).",
        _U_M4, "Target +1% ALL", _ALERT_ACT, hyper=True, a24=True, exp05=True,
    ),
    "M4TargetV4": _entry(
        "M4V4", "M4TargetV4", "M4", 18,
        "Igual a M4V3 pero con meta diferenciada por capital: +3.0% en Tier100/Tier200 y +1.0% en Tier1000/Tier2000 (cierre ALL + A2.4 + EXP_05).",
        _U_M4, "Target +3%/+1% ALL", _ALERT_ACT, hyper=True, a24=True, exp05=True,
    ),
    "M4Target01": _entry(
        "M4T1", "M4Target01", "M4", 18,
        "Base Ref + TargetMtmAll (+0.10% T100/200, +0.07% T1000/2000) sobre 18 pares; 50% Vault NET_50_50 (Carve-Out) + Poda L2A.",
        _U_M4, "Target +0.10%/+0.07% ALL (50% Vault NET_50_50)", _ALERT_T01, volcap=False, poda=True,
    ),
    "M4Manual": _entry(
        "M4M", "M4Manual", "M4", 18,
        "Brazo discrecional sobre 18 pares con A2.4 + EXP_05, Stepper ▲/▼ por Tier (OFF o +0.01%..+5.90% NET_50_50) y Fondo 1/5 asistido intacto al auto-cerrar.",
        _U_M4, "Manual Stepper (OFF/+0.01%..+5.90%) + F1/5", _ALERT_ACT, hyper=True, a24=True, exp05=True,
    ),
}

ARM_TOOLTIP_CSS: str = r"""
.mx-row-hd-hover { cursor: help; transition: background-color 0.12s ease; }
.mx-row-hd-hover:hover, .mx-row-hd-hover:focus-visible { background: #13223b; }
.mx-tip {
  position: fixed; z-index: 90; pointer-events: none;
  width: min(410px, calc(100vw - 24px));
  background: rgba(7, 12, 23, 0.97);
  border: 1px solid rgba(56, 189, 248, 0.55);
  border-radius: 8px; padding: 10px 12px;
  box-shadow: 0 12px 28px rgba(0, 0, 0, 0.65);
  color: #f1f5f9; font-size: 11px; line-height: 1.4;
}
.mx-tip[hidden] { display: none; }
.mx-tip-hd { font-size: 12px; font-weight: 800; color: #38bdf8; padding-bottom: 4px; margin-bottom: 5px; border-bottom: 1px solid rgba(56, 189, 248, 0.25); }
.mx-tip-desc { color: #e2e8f0; margin-bottom: 7px; }
.mx-tip-grid { display: grid; grid-template-columns: 68px minmax(0, 1fr); gap: 3px 8px; margin-bottom: 7px; font-size: 10.5px; }
.mx-tip-k { color: #94a3b8; font-weight: 700; }
.mx-tip-v { color: #f8fafc; word-break: break-word; }
.mx-tip-pills { display: flex; flex-wrap: wrap; gap: 4px; }
.mx-pill-on { padding: 1px 6px; border-radius: 999px; font-size: 9.5px; font-weight: 700; background: rgba(16, 185, 129, 0.18); color: #34d399; border: 1px solid rgba(52, 211, 153, 0.45); }
.mx-pill-off { padding: 1px 6px; border-radius: 999px; font-size: 9.5px; font-weight: 700; background: rgba(148, 163, 184, 0.08); color: #64748b; border: 1px solid rgba(148, 163, 184, 0.2); }
@media (prefers-reduced-motion: reduce) { .mx-row-hd-hover { transition: none; } }
"""

_ARM_TOOLTIP_JSON: str = json.dumps(ARM_TOOLTIP_META, ensure_ascii=True, separators=(",", ":"))

ARM_TOOLTIP_JS: str = (
    f"const ARM_TOOLTIP_META = {_ARM_TOOLTIP_JSON};\n"
    f"const _ALERT_REF_JS = {json.dumps(_ALERT_REF, ensure_ascii=True)};\n"
    f"const _ALERT_T01_JS = {json.dumps(_ALERT_T01, ensure_ascii=True)};\n"
    f"const _ALERT_MAN_SIL_JS = {json.dumps(_ALERT_MAN_SIL, ensure_ascii=True)};\n"
    f"const _ALERT_ACT_JS = {json.dumps(_ALERT_ACT, ensure_ascii=True)};\n"
    + r"""const ARM_DEF_LABELS = [["volcap", "VolCap 120"], ["hyper", "Hyper1200"], ["a24", "A2.4 (72/40)"], ["exp05", "EXP_05 (6h)"], ["poda", "Poda L2A/L2B"]];
let _mxTipTh = null, _mxTipArm = "", _mxTipDismissed = null;
function buildArmTooltipMeta(arm) {
  if (ARM_TOOLTIP_META[arm]) return ARM_TOOLTIP_META[arm];
  const st = typeof MX !== "undefined" ? MX.status : null;
  const m = typeof getArmMetaUi === "function" ? getArmMetaUi(st, arm) : { code: arm, fam: arm.slice(0, 2), univ: "-", variant: "Ref" };
  const fam = String(m.fam || arm.slice(0, 2)), fch = fam.charAt(1);
  const isT01 = Boolean(m.isTarget01 || arm.includes("Target01"));
  const isRef = !isT01 && (arm.endsWith("Ref") || m.variant === "Ref");
  const isFort = Boolean(m.usesSS || arm.includes("Fortress"));
  const isTgt = Boolean(m.isTarget || arm.includes("Target"));
  const isV2 = arm.includes("CycleV2") || m.variant === "V2+";
  const isLegacyCyc = !isV2 && (arm.includes("Cycle") || m.variant === "V1+");
  const isMan = typeof isManualArm === "function" && isManualArm(arm);
  const isManSil = isMan && (fam === "M3" || fam === "M5");
  const nPairs = fch === "4" ? 18 : (fch === "5" ? 17 : (fch === "3" ? 11 : 1));
  const univ = m.univ && m.univ !== "-" ? `${m.univ} (${nPairs} ${nPairs === 1 ? "par" : "pares"})` : `${fam} (${nPairs} ${nPairs === 1 ? "par" : "pares"})`;
  const cycle = isT01 ? "Target +0.10%/+0.07% ALL (50% Vault NET_50_50)" : (isMan ? "Manual Stepper (OFF/+0.01%..+5.90%) + F1/5" : (isTgt ? "Target ALL" : ((isV2 || isFort) ? "CycleV2 24h 10-35%" : (isLegacyCyc ? "Ciclo V1+ (historico)" : "OptA+"))));
  const desc = isT01 ? `Base Ref + TargetMtmAll (+0.10%/+0.07%) sobre ${univ}; 50% Vault NET_50_50 (Carve-Out) + Poda L2A.`
    : (isManSil ? `Brazo discrecional Opcion A sobre ${univ} con VolCap 120 + Hyper1200 (sin A2.4 ni EXP_05), Stepper y Fondo 1/5 asistido.`
      : (isFort ? `Variante historica Fortress sobre ${univ} con escudo StormShield A2.4 y ciclos.`
        : (isTgt ? `Variante historica Target ALL sobre ${univ} con cierre de ciclo por meta MTM.`
          : (isRef ? `Control historico congelado sobre ${univ} sin ciclos y con Poda L2A/L2B.`
            : `Brazo historico (${m.variant || cycle}) sobre ${univ} con telemetria aislada.`))));
  return {
    title: `${m.code || arm} / ${arm} \u2022 ${fam} (${nPairs} ${nPairs === 1 ? "par" : "pares"})`,
    desc, universe: univ, cycle,
    defenses: isT01
      ? { volcap: false, hyper: false, a24: false, exp05: false, poda: true }
      : (isManSil
        ? { volcap: true, hyper: true, a24: false, exp05: false, poda: false }
        : { volcap: !isRef, hyper: !isRef, a24: isFort || Boolean(m.usesSS), exp05: Boolean(m.usesDD), poda: isRef }),
    alerts: isT01 ? _ALERT_T01_JS : (isManSil ? _ALERT_MAN_SIL_JS : (isRef ? _ALERT_REF_JS : _ALERT_ACT_JS)),
  };
}
function renderArmTipHtml(meta) {
  const d = meta.defenses || {};
  const pills = ARM_DEF_LABELS.map(([k, lbl]) => {
    const raw = d[k];
    const on = typeof raw === "string" ? !/^(off|false|0|no)$/i.test(raw) : Boolean(raw);
    return `<span class="${on ? "mx-pill-on" : "mx-pill-off"}">${esc(lbl)}: ${on ? "ON" : "OFF"}</span>`;
  }).join("");
  return `<div class="mx-tip-hd">${esc(meta.title)}</div><div class="mx-tip-desc">${esc(meta.desc)}</div>`
    + `<div class="mx-tip-grid"><span class="mx-tip-k">Universo</span><span class="mx-tip-v">${esc(meta.universe)}</span>`
    + `<span class="mx-tip-k">Ciclo</span><span class="mx-tip-v">${esc(meta.cycle)}</span>`
    + `<span class="mx-tip-k">Alertas</span><span class="mx-tip-v">${esc(meta.alerts)}</span></div>`
    + `<div class="mx-tip-pills">${pills}</div>`;
}
function positionArmTip(th) {
  const tip = byId("mxArmTip");
  if (!tip || tip.hidden || !th) return;
  const rect = th.getBoundingClientRect(), tr = tip.getBoundingClientRect();
  const tipW = tr.width || 410, tipH = tr.height || 180;
  let left = rect.right + 10;
  if (left + tipW > window.innerWidth - 10) {
    left = rect.left - tipW - 10 >= 10 ? rect.left - tipW - 10 : Math.max(10, window.innerWidth - tipW - 10);
  }
  const top = Math.max(10, Math.min(rect.top, window.innerHeight - tipH - 10));
  tip.style.left = `${Math.round(left)}px`;
  tip.style.top = `${Math.round(top)}px`;
}
function hideArmTip() {
  const tip = byId("mxArmTip");
  if (_mxTipTh) { _mxTipTh.removeAttribute("aria-describedby"); _mxTipTh = null; }
  if (tip) tip.hidden = true;
}
function showArmTip(th) {
  const tip = byId("mxArmTip");
  if (!tip || !th) return;
  const arm = th.dataset.arm || "";
  if (!arm) return;
  if (_mxTipTh && _mxTipTh !== th) _mxTipTh.removeAttribute("aria-describedby");
  _mxTipTh = th;
  th.setAttribute("aria-describedby", "mxArmTip");
  if (_mxTipArm !== arm) { tip.innerHTML = renderArmTipHtml(buildArmTooltipMeta(arm)); _mxTipArm = arm; }
  tip.hidden = false;
  positionArmTip(th);
}
function initArmTooltips() {
  const body = byId("mxBody");
  if (!body || body.dataset.tipsInit === "1") return;
  body.dataset.tipsInit = "1";
  const findTh = (t) => (t && t.closest ? t.closest("th.mx-row-hd[data-arm]") : null);
  body.addEventListener("mouseover", (e) => { const th = findTh(e.target); if (th && _mxTipDismissed !== th) showArmTip(th); });
  body.addEventListener("mousemove", (e) => {
    const th = findTh(e.target);
    if (!th || _mxTipDismissed === th) return;
    if (_mxTipTh !== th || (byId("mxArmTip") && byId("mxArmTip").hidden)) showArmTip(th);
    else positionArmTip(th);
  });
  body.addEventListener("mouseout", (e) => {
    const th = findTh(e.target);
    if (!th || (e.relatedTarget instanceof Node && th.contains(e.relatedTarget))) return;
    if (_mxTipDismissed === th) _mxTipDismissed = null;
    if (document.activeElement !== th && _mxTipTh === th) hideArmTip();
  });
  body.addEventListener("focusin", (e) => { const th = findTh(e.target); if (th) { _mxTipDismissed = null; showArmTip(th); } });
  body.addEventListener("focusout", (e) => {
    const th = findTh(e.target);
    if (!th || (e.relatedTarget instanceof Node && th.contains(e.relatedTarget))) return;
    if (_mxTipDismissed === th) _mxTipDismissed = null;
    if (_mxTipTh === th) hideArmTip();
  });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && _mxTipTh) { _mxTipDismissed = _mxTipTh; hideArmTip(); } });
  const wrap = document.querySelector(".mx-grid-wrap");
  if (wrap) {
    wrap.addEventListener("scroll", () => {
      if (!_mxTipTh) return;
      if (!_mxTipTh.isConnected) { hideArmTip(); return; }
      const r = _mxTipTh.getBoundingClientRect(), w = wrap.getBoundingClientRect();
      if (r.bottom < w.top || r.top > w.bottom) hideArmTip(); else positionArmTip(_mxTipTh);
    }, { passive: true });
  }
  window.addEventListener("resize", () => { if (_mxTipTh && _mxTipTh.isConnected) positionArmTip(_mxTipTh); else hideArmTip(); });
}
"""
)

__all__ = ["ARM_TOOLTIP_META", "ARM_TOOLTIP_CSS", "ARM_TOOLTIP_JS"]
