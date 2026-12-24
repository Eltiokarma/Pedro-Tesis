"""flash_tank.py — tanque flash de revaporizado (roadmap A3.2).

Qué hace
--------
El eq_type ``"Flash tank — condensate"`` (tag ``V``, recipiente) recibe
condensado (o la descarga de trampas, ya en dos fases) a alta presión y lo
separa a la presión del tanque P_t en:

  · ``vapor``   (arriba)  — vapor flash saturado a P_t, al cabezal de baja.
  · ``liquido`` (abajo)   — condensado saturado a P_t, al retorno.

Con varias ``entrada`` se mezclan (varias trampas a un mismo tanque).

Balance (estado estacionario, adiabático, sin trabajo):

    h_m = Σ(ṁ·h)_entrada / Σṁ_entrada
    x   = (h_m − h_l(P_t)) / (h_g(P_t) − h_l(P_t))      fracción de flash
    ṁ_vapor = x · Σṁ,   ṁ_líquido = (1 − x) · Σṁ

con h_l, h_g y h_m de la MISMA función de entalpía del solver
(``stream_enthalpy``): Σ(ṁ·h) entra = sale exacto.  T_sat(P_t) es
IAPWS-IF97.  Es la fórmula de revaporizado de los manuales de vapor
(fracción = (h_f,1 − h_f,2)/h_fg,2 para condensado saturado a P₁); aquí h
sale del modelo del solver: el líquido de agua pura sigue con el modelo
de Cp (A2.3 pendiente) y el vapor con IF97, así que x difiere de la de
tablas IF97 puras en (e(P₁) − e(P_t))/h_fg, ≤ ~0,4 % de h_fg
(docs/A2_IF97_SOLVER.md).

Avisos: la entrada no está por encima de la saturación a P_t (no hay
flash: todo sale líquido), entra solo vapor (no hay condensado), una
entrada a menor presión que el tanque (no podría entrar), sin salida de
vapor o de líquido conectada, entrada que no es agua pura.

Supuestos (no son datos publicados)
-----------------------------------
  · Separación ideal: vapor seco y líquido sin vapor arrastrado; sin
    pérdidas de calor del tanque.
  · Presión del tanque en bar ABSOLUTOS; default 1,013 (tanque venteado).
  · No dimensiona el tanque (velocidad de vapor, tiempo de residencia):
    el costo usa la curva de «Vessel — vertical» con el volumen que da el
    dimensionado genérico de recipientes.
"""
from __future__ import annotations

from typing import Dict, List, Optional

import steam_trap as _trap

FLASH_EQ_TYPE = "Flash tank — condensate"
KGH_TO_TMA = _trap.KGH_TO_TMA
P_ATM_BAR = _trap.P_ATM_BAR

PUERTO_VAPOR = "vapor"
PUERTO_LIQUIDO = "liquido"

_FUENTE = ("balance de entalpía con la h del solver · T_sat IF97 "
           "(IAPWS R7-97)")


def is_flash_tank(block) -> bool:
    return (getattr(block, "eq_type", "") or "") == FLASH_EQ_TYPE


def identify_streams(fs, block):
    """(entradas, vapor | None, líquido | None) por puerto.

    Sin puertos: la salida de fase vapor declarada es el vapor; la otra,
    el líquido."""
    ins = _trap._mass_streams(fs, block, outgoing=False)
    outs = _trap._mass_streams(fs, block, outgoing=True)
    vap = next((s for s in outs if (s.src_port or "") == PUERTO_VAPOR), None)
    liq = next((s for s in outs
                if (s.src_port or "") == PUERTO_LIQUIDO), None)
    rest = [s for s in outs if s is not vap and s is not liq]
    if vap is None and rest:
        vap = next((s for s in rest if (s.phase or "") in ("vapor", "gas")),
                   None)
        rest = [s for s in rest if s is not vap]
    if liq is None and rest:
        liq = rest[0]
    return ins, vap, liq


def if97_flash_fraction(p_in_bar, p_tank_bar, T_in_C=None):
    """Fracción de flash con tablas IF97 puras (referencia, no la del
    balance del solver).  Condensado a (P₁, T₁) —saturado si T₁ es None—
    que revaporiza a P_t: x = (h₁ − h_f(P_t)) / h_fg(P_t)."""
    import steam_tables as st
    try:
        s2 = st.saturation_properties(p_MPa=p_tank_bar / 10.0)
        s1 = st.saturation_properties(p_MPa=p_in_bar / 10.0)
        if T_in_C is None or T_in_C + 273.15 >= s1["T_K"] - 1e-3:
            h1 = s1["hf_kJ_kg"]            # líquido saturado a P₁
        else:                              # subenfriado: región 1
            h1 = st.properties_pT(p_in_bar / 10.0, T_in_C + 273.15)["h_kJ_kg"]
    except (ValueError, TypeError):
        return None
    return max(0.0, (h1 - s2["hf_kJ_kg"]) / s2["hfg_kJ_kg"])


def flash_state(block, fs) -> Optional[Dict]:
    """Estado del tanque con las corrientes actuales, o None."""
    import stream_enthalpy as se
    if not is_flash_tank(block):
        return None
    ins, vap, liq = identify_streams(fs, block)
    ins = [s for s in ins if float(s.mass_flow or 0.0) > 0]
    if not ins:
        return None
    avisos: List[str] = []
    p_t = float(getattr(block, "flash_tank_pressure_bar", 0.0) or 0.0)
    if p_t <= 0:
        p_t = P_ATM_BAR
    m_in = sum(s.mass_flow for s in ins)
    feed = max(ins, key=lambda s: s.mass_flow)
    comp = feed.composition or ({feed.main_component: 1.0}
                                if feed.main_component else {})
    base = {"m_in": m_in, "m_in_kgh": m_in / KGH_TO_TMA, "P_t": p_t,
            "streams_in": ins, "stream_vapor": vap, "stream_liquido": liq,
            "avisos": avisos, "modelo": False}
    if any(se.pure_water_fraction(s.composition, s.main_component) is None
           for s in ins):
        avisos.append("la entrada no es agua pura (> 1 ppm de otras "
                      "especies): el modelo de revaporizado (IF97) no se "
                      "aplica")
        return base
    for s in ins:
        if float(s.pressure_bar or 0.0) < p_t - 1e-9:
            avisos.append(
                f"{s.name} entra a {s.pressure_bar:.2f} bar a, por debajo "
                f"del tanque ({p_t:.2f} bar a): no podría entrar")
    H = 0.0
    for s in ins:
        h = se.stream_enthalpy_kW(s)
        if h is None:
            avisos.append(f"{s.name}: entalpía sin resolver")
            return base
        H += h
    from flowsheet_model import SEC_PER_YEAR, TM_TO_KG
    h_m = H * SEC_PER_YEAR / (m_in * TM_TO_KG)
    st = _trap.isenthalpic_state(h_m, p_t, comp, T_guess=feed.temperature)
    if st is None:
        avisos.append(f"P del tanque {p_t:.3f} bar a fuera de la saturación "
                      f"IF97 implementada")
        return base
    x = st["beta"]
    if st["phase"] == "liquid":
        avisos.append(
            f"la entrada no está por encima de la saturación a "
            f"{p_t:.2f} bar a (h = {h_m:.1f} ≤ h_l = {st['h_l']:.1f} kJ/kg): "
            f"no hay revaporizado, todo sale líquido a {st['T']:.1f} °C")
    elif st["phase"] == "vapor":
        avisos.append(
            f"la entrada está por encima del vapor saturado a {p_t:.2f} "
            f"bar a: no hay condensado, todo sale vapor a {st['T']:.1f} °C")
    if vap is None and x > 0:
        avisos.append("sin salida «vapor» conectada: el vapor flash no "
                      "tiene por dónde salir")
    if liq is None and x < 1:
        avisos.append("sin salida «liquido» conectada: el condensado no "
                      "tiene por dónde salir")
    # Referencia IF97 pura (una sola entrada líquida o saturada)
    x_if97 = None
    if len(ins) == 1:
        s = ins[0]
        beta_in = se.resolved_vapor_fraction(s)
        p_in = float(s.pressure_bar or 0.0)
        if beta_in == 0.0 and p_in > 0:
            x_if97 = if97_flash_fraction(p_in, p_t, s.temperature)
    m_v = x * m_in
    base.update({
        "modelo": True, "h_m": h_m, "x": x, "phase": st["phase"],
        "T": st["T"], "T_sat": st["T_sat"], "h_l": st["h_l"],
        "h_g": st["h_g"], "m_vapor": m_v, "m_vapor_kgh": m_v / KGH_TO_TMA,
        "m_liquido": m_in - m_v,
        "m_liquido_kgh": (m_in - m_v) / KGH_TO_TMA,
        "x_if97": x_if97, "composition": dict(comp) if comp
        else {"water": 1.0},
    })
    return base


def apply_flash_tank(block, fs, st=None) -> bool:
    """Escribe las salidas del tanque según ``flash_state``."""
    from flowsheet_solver import (_is_mass_locked, _is_temp_locked,
                                  _is_comp_locked, _is_pressure_locked,
                                  _is_phase_locked)
    st = st if st is not None else flash_state(block, fs)
    if st is None or not st["modelo"]:
        return False
    set_ = _trap._set
    changed = False
    vap, liq = st["stream_vapor"], st["stream_liquido"]
    two = st["phase"] == "two_phase"
    m_v, m_l = st["m_vapor"], st["m_liquido"]
    # Sin la salida de una fase, su masa va a la otra (con aviso): la
    # masa se conserva aunque la separación quede incompleta.
    if vap is None:
        m_v, m_l = 0.0, st["m_in"]
    if liq is None:
        m_v, m_l = st["m_in"], 0.0
    for s, m, fase, T in (
            (vap, m_v, "vapor", st["T_sat"] if two or st["phase"] == "liquid"
             else st["T"]),
            (liq, m_l, "liquid", st["T_sat"] if two or st["phase"] == "vapor"
             else st["T"])):
        if s is None:
            continue
        if (vap is None or liq is None) and two:
            # una sola salida: lleva la mezcla tal cual
            fase_s, beta_s, T_s = "two_phase", st["x"], st["T_sat"]
        elif fase == "vapor" and st["phase"] == "vapor":
            fase_s, beta_s, T_s = "vapor", 0.0, st["T"]
        else:
            fase_s, beta_s, T_s = fase, 0.0, T
        changed |= set_(s, "mass_flow", max(0.0, m), _is_mass_locked(s))
        changed |= set_(s, "pressure_bar", st["P_t"], _is_pressure_locked(s))
        changed |= set_(s, "phase", fase_s, _is_phase_locked(s))
        changed |= set_(s, "vapor_fraction", beta_s, _is_phase_locked(s))
        changed |= set_(s, "temperature", T_s, _is_temp_locked(s))
        if not _is_comp_locked(s):
            if s.composition != st["composition"]:
                s.composition = dict(st["composition"])
                changed = True
            if s.main_component != "water":
                s.main_component = "water"
    return changed


def solve_flash_tanks(fs) -> List[str]:
    msgs = []
    for b in fs.blocks.values():
        if not is_flash_tank(b):
            continue
        st = flash_state(b, fs)
        if st is None:
            continue
        apply_flash_tank(b, fs, st)
        if st["modelo"]:
            msgs.append(
                f"✓ Flash {b.name}: {st['P_t']:.2f} bar a, fracción de flash "
                f"{st['x']:.4f} ({st['m_vapor_kgh']:,.0f} kg/h de vapor)")
        for aviso in st["avisos"]:
            msgs.append(f"⚠ Tanque flash {b.name}: {aviso}")
    return msgs
