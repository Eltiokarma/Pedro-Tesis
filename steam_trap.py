"""steam_trap.py — trampa de vapor como equipo de proceso (roadmap A3.1).

Qué hace
--------
El eq_type ``"Steam trap"`` (tag ISA ``ST``) tiene tres puertos:

  · ``entrada``  — condensado (y el vapor que llegue) del equipo o del
                   cabezal drenado, a la presión de vapor P₁.
  · ``descarga`` — hacia el retorno de condensado, a la contrapresión P₂
                   declarada en el bloque.
  · ``vapor``    — opcional: el vapor que la trampa RETIENE sigue en el
                   sistema de vapor (p. ej. la trampa de una pierna de
                   drenaje de un cabezal: el cabezal continúa).

Regla de operación (estado estacionario):

  · **Operación normal**: la trampa descarga el líquido que le llega y
    retiene el vapor.  El vapor que entra sale por ``vapor``; si ese
    puerto no está conectado, el balance estacionario lo obliga a salir
    por ``descarga`` y el solver ADVIERTE (en planta eso es vapor que
    atraviesa la trampa: el equipo de aguas arriba no condensa todo).
  · **Fallada abierta** (``trap_failed_open``): además del condensado
    descarga vapor vivo por el orificio.  La pérdida máxima la da la
    ecuación de Napier para vapor saturado en flujo crítico:

        W [lb/h] = 51,45 · C · A [in²] · P₁ [psia]

    con A el área del orificio y C un coeficiente de descarga.  La
    pérdida que entra al balance es min(W, vapor que llega a la trampa):
    un modelo estacionario no puede sacar más vapor del que el flowsheet
    le manda.  Si llega menos que W, el solver ADVIERTE cuánto vapor vivo
    tendría que llegar (eso se declara aguas arriba).

La descarga se expande sin calor ni trabajo (isoentálpica) hasta P₂: si
su entalpía supera la del líquido saturado a P₂ sale como mezcla
saturada a T_sat(P₂) con el título que cierra el balance (revaporizado
en la línea de retorno).  El título se calcula con la MISMA función de
entalpía del solver (``stream_enthalpy``), así que Σ(ṁ·h) entra = sale
exacto.  La saturación (T_sat, p_sat) es IAPWS-IF97 (``steam_tables``).

Fuentes
-------
  · Napier (1866), en la forma que usa API RP 520 Parte I para vapor
    (coeficiente 51,5 en unidades US: lb/h, in², psia).
  · U.S. DOE, *Inspect and Repair Steam Traps*, Steam Tip Sheet #1
    (DOE/GO-102006-2248, enero 2006), p. 1: pérdida de una trampa
    fallada abierta W [lb/h] = 24,24 · Pa [psia] · D² [in].  Como
    51,45 · π/4 · 0,60 = 24,245 (el DOE redondea a 24,24), la fórmula del
    DOE es la de Napier con C = 0,60.  **El texto del DOE no se pudo descargar en la sesión que
    escribió este módulo (red restringida): la cita de página queda por
    verificar** (docs/A3_TRAMPA_FLASH.md).
  · Tipos de trampa (termodinámica, flotador, termostática): Spirax Sarco,
    *The Steam and Condensate Loop* (2007), bloque 11 «Steam Traps and
    Steam Trapping».  La termostática descarga condensado subenfriado por
    diseño; flotador y termodinámica, cerca de la saturación.

Supuestos (no son datos publicados)
-----------------------------------
  · Diámetro del orificio y coeficiente C: los declara el usuario.  El
    default C = 0,60 es el que lleva implícito la fórmula del DOE; no es
    un dato de una trampa concreta.  Sin diámetro (0) la pérdida de
    Napier no se calcula y el solver lo advierte.
  · Flujo crítico: Napier vale si P₂/P₁ ≤ ~0,58 (relación crítica
    (2/(k+1))^(k/(k−1)) con k = 1,135 para vapor saturado).  Si no, se
    advierte que Napier sobrestima la pérdida.
  · Contrapresión P₂ en bar ABSOLUTOS; default 1,013 (retorno venteado a
    la atmósfera).  La trampa no tiene dinámica (ciclos de apertura).
  · Tolerancias de aviso: sobrecalentamiento > 0,5 K y subenfriamiento
    > 2 K respecto de T_sat(P₁).  Son umbrales numéricos de aviso, no
    datos de fabricante.
  · Solo agua pura (≤ 1 ppm de otras especies, criterio de A2): con otra
    composición el bloque no aplica el modelo y lo advierte.
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional

TRAP_EQ_TYPE = "Steam trap"
ISA_TAG = "ST"

# kg/h ↔ t/año (operación continua 8760 h/año, como safety_valve).
KGH_TO_TMA = 8760.0 / 1000.0
LB_TO_KG = 0.45359237
BAR_TO_PSI = 14.503774
MM_TO_IN = 1.0 / 25.4
P_ATM_BAR = 1.013

NAPIER_COEF_US = 51.45          # lb/h por (in² · psia), vapor saturado
DOE_DISCHARGE_COEF = 0.60       # implícito en 24,24 ≈ 51,45·π/4·0,60
K_STEAM_SAT = 1.135             # supuesto (exponente isoentrópico, vapor saturado)
CRITICAL_RATIO = (2.0 / (K_STEAM_SAT + 1.0)) ** (K_STEAM_SAT / (K_STEAM_SAT - 1.0))

TOL_SUPERHEAT_K = 0.5
TOL_SUBCOOL_K = 2.0

TRAP_TYPES = {
    "termodinamica": "Termodinámica",
    "flotador": "Flotador",
    "termostatica": "Termostática",
}

PUERTO_ENTRADA = "entrada"
PUERTO_DESCARGA = "descarga"
PUERTO_VAPOR = "vapor"

_FUENTE = ("Napier (API 520-I, 51,5·A·P) · DOE Steam Tip Sheet #1 "
           "(24,24·Pa·D², C = 0,60 implícito) · IF97")


def is_trap(block) -> bool:
    return (getattr(block, "eq_type", "") or "") == TRAP_EQ_TYPE


# ──────────────────────────────────────────────────────────────────────
# Física de base (compartida con el tanque flash)
# ──────────────────────────────────────────────────────────────────────
def napier_loss_kg_h(p_in_bar_a: float, d_orifice_mm: float,
                     coef: float = DOE_DISCHARGE_COEF) -> float:
    """Pérdida de vapor saturado por un orificio en flujo crítico [kg/h].

    W [lb/h] = 51,45 · C · A [in²] · P₁ [psia] (Napier)."""
    if p_in_bar_a <= 0 or d_orifice_mm <= 0 or coef <= 0:
        return 0.0
    d_in = d_orifice_mm * MM_TO_IN
    area_in2 = math.pi / 4.0 * d_in * d_in
    w_lb_h = NAPIER_COEF_US * coef * area_in2 * (p_in_bar_a * BAR_TO_PSI)
    return w_lb_h * LB_TO_KG


def saturation_T_C(p_bar: float) -> Optional[float]:
    """T_sat IF97 [°C] a p [bar a], o None fuera de la región 4."""
    import steam_tables as st
    try:
        return st.saturation_temperature_K(p_bar / 10.0) - 273.15
    except (ValueError, TypeError):
        return None


def _water(comp: Dict[str, float]) -> Dict[str, float]:
    return dict(comp) if comp else {"water": 1.0}


def saturated_enthalpies(p_bar: float, composition=None):
    """(T_sat, h_l, h_g) en la base del solver a p [bar a].

    h_l y h_g salen de ``stream_enthalpy.specific_enthalpy_kJ_kg``, la
    misma función que usa el solver: el líquido con el modelo de Cp (A2.3
    pendiente) y el vapor con IF97 menos H_REF."""
    import stream_enthalpy as se
    T = saturation_T_C(p_bar)
    if T is None:
        return None
    comp = _water(composition or {})
    hl = se.specific_enthalpy_kJ_kg(comp, T, "liquid", pressure_bar=p_bar)
    hg = se.specific_enthalpy_kJ_kg(comp, T, "vapor", pressure_bar=p_bar)
    if hl is None or hg is None:
        return None
    return T, hl, hg


def isenthalpic_state(h_kJ_kg: float, p_bar: float, composition=None,
                      T_guess: float = 100.0):
    """Estado de agua pura a (h, p) con la función de entalpía del solver.

    Devuelve dict(phase, T, beta, T_sat, h_l, h_g) o None.  Entre h_l y
    h_g: mezcla saturada a T_sat con β = (h − h_l)/(h_g − h_l).  Por
    debajo: líquido subenfriado (T por inversión del modelo).  Por
    encima: vapor sobrecalentado (T por inversión IF97)."""
    import stream_enthalpy as se
    from flowsheet_model import Stream
    sat = saturated_enthalpies(p_bar, composition)
    if sat is None or not math.isfinite(h_kJ_kg):
        return None
    T_sat, hl, hg = sat
    out = {"T_sat": T_sat, "h_l": hl, "h_g": hg}
    if hl < h_kJ_kg < hg:
        out.update(phase="two_phase", T=T_sat,
                   beta=(h_kJ_kg - hl) / (hg - hl))
        return out
    phase = "liquid" if h_kJ_kg <= hl else "vapor"
    probe = Stream(id=-1, name="_probe", src=0, dst=0, mass_flow=1.0,
                   temperature=T_guess, pressure_bar=p_bar, phase=phase,
                   composition=_water(composition or {}),
                   main_component="water")
    from flowsheet_model import SEC_PER_YEAR, TM_TO_KG
    target_kW = h_kJ_kg * TM_TO_KG / SEC_PER_YEAR
    if phase == "liquid":
        T = se.temperature_for_enthalpy(probe, target_kW, hi_C=T_sat)
    else:
        T = se.temperature_for_enthalpy(probe, target_kW, lo_C=T_sat)
    if T is None:
        return None
    out.update(phase=phase, T=T, beta=0.0 if phase == "liquid" else 1.0)
    return out


# ──────────────────────────────────────────────────────────────────────
# Corrientes del bloque
# ──────────────────────────────────────────────────────────────────────
def _mass_streams(fs, block, outgoing):
    key = "src" if outgoing else "dst"
    return [s for s in fs.streams.values()
            if getattr(s, key) == block.id
            and getattr(s, "stream_kind", "mass") == "mass"
            and not getattr(s, "auto_aux", False)]


def identify_streams(fs, block):
    """(entradas, descarga | None, vapor | None) por puerto.

    Sin puertos: la única salida es la descarga."""
    ins = _mass_streams(fs, block, outgoing=False)
    outs = _mass_streams(fs, block, outgoing=True)
    vap = next((s for s in outs if (s.src_port or "") == PUERTO_VAPOR), None)
    rest = [s for s in outs if s is not vap]
    desc = next((s for s in rest
                 if (s.src_port or "") == PUERTO_DESCARGA), None)
    if desc is None and rest:
        desc = rest[0]
    return ins, desc, vap


def _split_inlet(s):
    """(m_líq, m_vap) [t/a], h_líq, h_vap [kJ/kg] de una entrada."""
    import stream_enthalpy as se
    beta = se.resolved_vapor_fraction(s)
    if beta is None:
        return None
    comp = s.composition or ({s.main_component: 1.0} if s.main_component
                             else {})
    p = float(s.pressure_bar or 0.0)
    hl = se.specific_enthalpy_kJ_kg(comp, s.temperature, "liquid",
                                    pressure_bar=p) if beta < 1 else 0.0
    hg = se.specific_enthalpy_kJ_kg(comp, s.temperature, "vapor",
                                    pressure_bar=p) if beta > 0 else 0.0
    if hl is None or hg is None:
        return None
    m = float(s.mass_flow or 0.0)
    return m * (1 - beta), m * beta, hl, hg


def trap_state(block, fs) -> Optional[Dict]:
    """Estado de operación de la trampa con las corrientes actuales.

    None si no es una trampa o la entrada aún no tiene caudal.  Caudales
    en t/año (unidades del simulador) y kg/h (unidades de catálogo)."""
    import stream_enthalpy as se
    if not is_trap(block):
        return None
    ins, desc, vap = identify_streams(fs, block)
    ins = [s for s in ins if float(s.mass_flow or 0.0) > 0]
    if not ins:
        return None
    avisos: List[str] = []
    feed = max(ins, key=lambda s: s.mass_flow)
    comp = feed.composition or ({feed.main_component: 1.0}
                                if feed.main_component else {})
    m_in = sum(s.mass_flow for s in ins)
    p_in = min(float(s.pressure_bar or 0.0) for s in ins)
    trap_type = (getattr(block, "trap_type", "") or "termodinamica")
    failed = bool(getattr(block, "trap_failed_open", False))
    d_mm = float(getattr(block, "trap_orifice_mm", 0.0) or 0.0)
    coef = float(getattr(block, "trap_discharge_coef", 0.0) or 0.0)
    p_back = float(getattr(block, "trap_back_pressure_bar", 0.0) or 0.0)
    base = {"m_in": m_in, "m_in_kgh": m_in / KGH_TO_TMA, "P_in": p_in,
            "P_back": p_back, "trap_type": trap_type, "fallada": failed,
            "d_mm": d_mm, "coef": coef, "streams_in": ins,
            "stream_descarga": desc, "stream_vapor": vap, "avisos": avisos,
            "modelo": False}
    if any(se.pure_water_fraction(s.composition, s.main_component) is None
           for s in ins):
        avisos.append("la entrada no es agua pura (> 1 ppm de otras "
                      "especies): el modelo de trampa (IF97) no se aplica")
        return base
    if desc is None:
        avisos.append("sin corriente de descarga conectada (puerto "
                      "«descarga»)")
        return base
    T_sat_in = saturation_T_C(p_in) if p_in > 0 else None
    if T_sat_in is None:
        avisos.append(f"P de entrada {p_in:.3f} bar a fuera de la "
                      f"saturación IF97 implementada")
        return base
    if p_back <= 0:
        p_back = P_ATM_BAR
        base["P_back"] = p_back
    if p_back >= p_in:
        avisos.append(
            f"contrapresión {p_back:.2f} ≥ P de entrada {p_in:.2f} bar a: "
            f"sin presión diferencial la trampa no descarga; se evalúa la "
            f"descarga a la P de entrada")
        p_back = p_in
    m_liq = m_vap = H_liq = 0.0
    h_vap_in = None
    T_vap_in = feed.temperature
    for s in ins:
        part = _split_inlet(s)
        if part is None:
            avisos.append(f"{s.name}: fase o propiedades sin resolver")
            return base
        ml, mv, hl, hg = part
        m_liq += ml
        H_liq += ml * hl
        if mv > 0:
            # vapor de varias entradas: entalpía media ponderada
            h_vap_in = hg if h_vap_in is None else (
                (h_vap_in * m_vap + hg * mv) / (m_vap + mv))
            T_vap_in = s.temperature
        m_vap += mv
        beta_s = mv / s.mass_flow
        if beta_s > 0 and s.temperature > T_sat_in + TOL_SUPERHEAT_K:
            avisos.append(
                f"le llega vapor sobrecalentado ({s.temperature:.1f} °C > "
                f"T_sat {T_sat_in:.1f} °C a {p_in:.2f} bar a): no hay "
                f"condensado que descargar, fuera de la función de una "
                f"trampa")
        if (beta_s < 1 and trap_type != "termostatica"
                and s.temperature < T_sat_in - TOL_SUBCOOL_K):
            avisos.append(
                f"le llega líquido subenfriado ({s.temperature:.1f} °C, "
                f"{T_sat_in - s.temperature:.1f} K bajo T_sat): una trampa "
                f"{TRAP_TYPES.get(trap_type, trap_type).lower()} descarga "
                f"cerca de la saturación; el condensado se está quedando en "
                f"el equipo o la trampa sobra")
    h_liq_in = H_liq / m_liq if m_liq > 0 else None
    w_napier_kgh = napier_loss_kg_h(p_in, d_mm, coef) if failed else 0.0
    base["demanda"] = leak_demand(block, fs) is not None
    m_vap_kgh = m_vap / KGH_TO_TMA
    if failed:
        if d_mm <= 0:
            avisos.append("fallada abierta sin diámetro de orificio "
                          "declarado: no se calcula la pérdida de Napier")
        elif coef <= 0:
            avisos.append("fallada abierta sin coeficiente de descarga: no "
                          "se calcula la pérdida de Napier")
        else:
            avisos.append(
                f"TRAMPA FALLADA ABIERTA: pierde {w_napier_kgh:,.1f} kg/h de "
                f"vapor vivo por un orificio de {d_mm:g} mm a {p_in:.2f} bar "
                f"a (Napier, C = {coef:g})")
            if p_back / p_in > CRITICAL_RATIO:
                avisos.append(
                    f"P₂/P₁ = {p_back / p_in:.2f} > {CRITICAL_RATIO:.2f}: "
                    f"el flujo no es crítico y Napier sobrestima la pérdida")
        loss_kgh = min(w_napier_kgh, m_vap_kgh)
        if w_napier_kgh > m_vap_kgh * (1 + 1e-9) and w_napier_kgh > 0:
            avisos.append(
                f"al flowsheet le llegan {m_vap_kgh:,.1f} kg/h de vapor a la "
                f"trampa y el orificio dejaría pasar {w_napier_kgh:,.1f}: el "
                f"balance solo pierde lo que llega; declarar aguas arriba el "
                f"vapor vivo que alimenta la fuga")
    else:
        loss_kgh = 0.0
    loss = loss_kgh * KGH_TO_TMA
    retained = m_vap - loss
    if retained > 1e-12 and vap is None:
        avisos.append(
            f"le llegan {retained / KGH_TO_TMA:,.1f} kg/h de vapor que "
            f"debería retener y no tiene salida «vapor»: el balance "
            f"estacionario lo manda a la descarga (vapor que atraviesa la "
            f"trampa; el equipo de aguas arriba no condensa todo)")
        loss += retained
        loss_kgh = loss / KGH_TO_TMA
        retained = 0.0
    m_desc = m_liq + loss
    H_desc = H_liq + (loss * h_vap_in if loss > 0 else 0.0)
    desc_state = None
    if m_desc > 0:
        desc_state = isenthalpic_state(H_desc / m_desc, p_back, comp,
                                       T_guess=feed.temperature)
        if desc_state is None:
            avisos.append("no se pudo resolver el estado de la descarga")
            return base
    base.update({
        "modelo": True, "P_back": p_back, "T_sat_in": T_sat_in,
        "m_liq": m_liq, "m_vap_in": m_vap, "m_vap_in_kgh": m_vap_kgh,
        "h_liq_in": h_liq_in, "h_vap_in": h_vap_in, "T_vap_in": T_vap_in,
        "napier_kgh": w_napier_kgh, "perdida": loss, "perdida_kgh": loss_kgh,
        "retenido": retained, "retenido_kgh": retained / KGH_TO_TMA,
        "m_desc": m_desc, "m_desc_kgh": m_desc / KGH_TO_TMA,
        "h_desc": H_desc / m_desc if m_desc > 0 else None,
        "desc": desc_state,
        "composition": dict(comp) if comp else {"water": 1.0},
    })
    return base


def _set(s, attr, value, locked):
    if locked or value is None:
        return False
    old = getattr(s, attr)
    if isinstance(value, float) and isinstance(old, (int, float)):
        if abs(old - value) <= 1e-9 * max(1.0, abs(value)):
            return False
    elif old == value:
        return False
    setattr(s, attr, value)
    return True


# ──────────────────────────────────────────────────────────────────────
# Propuesta (pendiente de Karma): la fuga de una trampa fallada abierta
# como DEMANDA de vapor aguas arriba
# ──────────────────────────────────────────────────────────────────────
def _is_vapor_inlet(s) -> bool:
    import stream_enthalpy as se
    if (s.phase or "").lower() not in ("vapor", "gas"):
        return False
    return se.pure_water_fraction(s.composition, s.main_component) is not None


def leak_demand(block, fs):
    """(entrada, caudal [t/a]) si la fuga de Napier debe tirarse del
    cabezal aguas arriba; None si no aplica.

    Aplica cuando la trampa está fallada abierta con orificio y C
    declarados, tiene UNA entrada de vapor de agua pura (fase vapor) cuyo
    caudal no fijó el usuario, y no tiene salida «vapor» (si la tiene, el
    vapor que llega sigue en el sistema: no es la pierna de drenaje de un
    cabezal).  Entonces el caudal de la entrada es la pérdida de Napier,
    W, igual que el desaireador fija su vapor de calentamiento.  Con la
    entrada fijada por el usuario, líquida o de dos fases se sigue como
    antes (la pérdida es min(W, vapor que llega) y se advierte)."""
    from flowsheet_solver import _is_mass_locked
    if not is_trap(block) or not getattr(block, "trap_failed_open", False):
        return None
    d_mm = float(getattr(block, "trap_orifice_mm", 0.0) or 0.0)
    coef = float(getattr(block, "trap_discharge_coef", 0.0) or 0.0)
    if d_mm <= 0 or coef <= 0:
        return None
    ins, desc, vap = identify_streams(fs, block)
    if len(ins) != 1 or vap is not None or desc is None:
        return None
    s = ins[0]
    if _is_mass_locked(s) or not _is_vapor_inlet(s):
        return None
    p_in = float(s.pressure_bar or 0.0)
    if p_in <= 0 or saturation_T_C(p_in) is None:
        return None
    return s, napier_loss_kg_h(p_in, d_mm, coef) * KGH_TO_TMA


def propagate_leak_upstream(fs, stream, max_steps=20):
    """Lleva aguas arriba el caudal de ``stream`` (la fuga ya escrita).

    Como ``steam_station.propagate_demand_upstream`` cruza bloques de paso
    1-entrada/1-salida (válvulas, PRV, mirillas…) y, además, un cabezal
    (bloque sin modelo propio con varias salidas, todas resueltas, y UNA
    entrada libre): esa entrada pasa a Σsalidas − Σotras entradas.  Se
    detiene en un caudal fijado por el usuario, en un bloque con modelo
    propio o en una salida sin resolver.  Si TODAS las entradas del cabezal están fijadas, la fuga
    se descuenta de su única otra salida libre (el usuario aguas abajo
    recibe menos vapor).  Devuelve [(nombre, caudal)] de lo que cambió."""
    from flowsheet_solver import _is_mass_locked, _has_material_producer
    changed = []
    cur = stream
    for _ in range(max_steps):
        src = fs.blocks.get(cur.src)
        if src is None:
            break
        ins = _mass_streams(fs, src, outgoing=False)
        outs = _mass_streams(fs, src, outgoing=True)
        if not ins or _has_material_producer(fs, cur):
            break
        free = [s for s in ins if not _is_mass_locked(s)]
        if not free and len(outs) > 1:
            # cabezal con su vapor fijado: la fuga sale de la otra salida
            # libre (si hay exactamente una), Σin − Σotras salidas
            libres = [o for o in outs
                      if o is not cur and not _is_mass_locked(o)]
            if len(libres) == 1:
                o = libres[0]
                new = (sum(x.mass_flow for x in ins)
                       - sum(x.mass_flow for x in outs if x is not o))
                if new >= 0 and abs(o.mass_flow - new) > 1e-9:
                    o.mass_flow = new
                    changed.append((o.name, new))
            break
        if len(free) != 1:
            break
        up = free[0]
        if len(ins) == 1 and len(outs) == 1:
            new = cur.mass_flow
        else:
            if any(float(o.mass_flow or 0.0) <= 0.0
                   and not _is_mass_locked(o) for o in outs):
                break          # salida sin resolver: lo cierra el solver
            new = (sum(o.mass_flow for o in outs)
                   - sum(s.mass_flow for s in ins if s is not up))
            if new < 0:
                break
        if abs(up.mass_flow - new) > 1e-9:
            up.mass_flow = new
            changed.append((up.name, new))
        cur = up
    return changed


def apply_leak_demand(block, fs) -> List[tuple]:
    """Escribe la fuga como caudal de la entrada y la propaga aguas
    arriba.  Devuelve lo que cambió (para la propagación de masa)."""
    dem = leak_demand(block, fs)
    if dem is None:
        return []
    s, val = dem
    changed = []
    if abs(float(s.mass_flow or 0.0) - val) > 1e-9:
        s.mass_flow = val
        changed.append((s.name, val))
    changed += propagate_leak_upstream(fs, s)
    return changed


def apply_trap(block, fs, st=None) -> bool:
    """Escribe las salidas de la trampa según ``trap_state``.

    Respeta los locks del usuario.  Devuelve True si cambió algo."""
    from flowsheet_solver import (_is_mass_locked, _is_temp_locked,
                                  _is_comp_locked, _is_pressure_locked,
                                  _is_phase_locked)
    st = st if st is not None else trap_state(block, fs)
    if st is None or not st["modelo"]:
        return False
    changed = False
    comp = st["composition"]
    desc, vap = st["stream_descarga"], st["stream_vapor"]
    d = st["desc"]
    if desc is not None:
        changed |= _set(desc, "mass_flow", max(0.0, st["m_desc"]),
                        _is_mass_locked(desc))
        if d is not None:
            changed |= _set(desc, "pressure_bar", st["P_back"],
                            _is_pressure_locked(desc))
            changed |= _set(desc, "phase", d["phase"], _is_phase_locked(desc))
            changed |= _set(desc, "vapor_fraction",
                            d["beta"] if d["phase"] == "two_phase" else 0.0,
                            _is_phase_locked(desc))
            changed |= _set(desc, "temperature", d["T"], _is_temp_locked(desc))
    if vap is not None:
        changed |= _set(vap, "mass_flow", max(0.0, st["retenido"]),
                        _is_mass_locked(vap))
        changed |= _set(vap, "pressure_bar", st["P_in"],
                        _is_pressure_locked(vap))
        changed |= _set(vap, "phase", "vapor", _is_phase_locked(vap))
        changed |= _set(vap, "vapor_fraction", 0.0, _is_phase_locked(vap))
        changed |= _set(vap, "temperature", st["T_vap_in"]
                        if st["m_vap_in"] > 0 else st["T_sat_in"],
                        _is_temp_locked(vap))
    for s in (desc, vap):
        if s is not None and not _is_comp_locked(s):
            if s.composition != comp:
                s.composition = dict(comp)
                changed = True
            if s.main_component != "water":
                s.main_component = "water"
    return changed


def solve_steam_traps(fs) -> List[str]:
    """Aplica el modelo a todas las trampas y devuelve los mensajes."""
    msgs = []
    for b in fs.blocks.values():
        if not is_trap(b):
            continue
        apply_leak_demand(b, fs)       # propuesta: fuga como demanda
        st = trap_state(b, fs)
        if st is None:
            continue
        apply_trap(b, fs, st)
        if st["modelo"]:
            d = st["desc"]
            fase = ("—" if d is None else
                    f"VF {d['beta']:.3f}" if d["phase"] == "two_phase"
                    else d["phase"])
            estado = "FALLADA ABIERTA" if st["fallada"] else "normal"
            dem = (" (fuga tomada como demanda del cabezal aguas arriba)"
                   if st.get("demanda") else "")
            msgs.append(
                f"✓ Trampa {b.name}: {estado}, descarga "
                f"{st['m_desc_kgh']:,.0f} kg/h a {st['P_back']:.2f} bar a "
                f"({fase}); vapor perdido {st['perdida_kgh']:,.1f} kg/h"
                f"{dem}")
        for aviso in st["avisos"]:
            msgs.append(f"⚠ Trampa {b.name}: {aviso}")
    return msgs
