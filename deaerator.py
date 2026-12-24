"""deaerator.py — desaireador térmico presurizado (roadmap A3.3).

Qué hace
--------
Eq_type ``"Deaerator — tray"`` (tag ``DA``): recibe el retorno de
condensado y el agua de reposición (makeup), las calienta con vapor hasta
la saturación a la presión del tanque y entrega agua de alimentación de
caldera (BFW) como líquido saturado.  Un pequeño caudal de vapor sale por el
venteo arrastrando los gases no condensables.

Puertos: ``retorno`` y ``makeup`` (líquidos; se aceptan más entradas
líquidas), ``vapor_calentamiento`` (vapor), ``salida`` (BFW) y ``venteo``.

Datos del bloque (0 = no declarado; ningún default es un dato publicado):

  · ``da_pressure_bar``    presión del tanque [bar a].  Sin ella el bloque no
                           está activo.
  · ``da_vent_fraction``   venteo como fracción del vapor de calentamiento
                           [-].  SUPUESTO declarado por el usuario: el DOE
                           (Steam Tip Sheet #18) dice que el venteo depende
                           del tipo y tamaño del desaireador y del makeup, y
                           no da un número.
  · ``da_steam_max_kg_h``  vapor disponible [kg/h]; 0 = sin límite.

Balance (con la MISMA función de entalpía del solver, ``stream_enthalpy``):

  B = ΣL + S − V,  V = f·S
  Σ L_i·h_i + S·h_s = B·h_f(P) + V·h_g(P)
  ⇒ S = (ΣL·h_f − Σ L_i·h_i) / (h_s − (1 − f)·h_f − f·h_g)

con h_f la del líquido saturado a P (modelo de Cp del líquido, A2.3
pendiente) y h_g la del vapor saturado a P (IAPWS-IF97).  Así el balance que
verifica el solver cierra exacto.

Casos que no cierran con el vapor como incógnita, y su aviso:

  · **Sobra vapor**: los líquidos ya traen más energía que la saturación (p.
    ej. un retorno de condensado caliente que revaporiza).  No se usa vapor
    de calentamiento y el excedente sale por el venteo como revaporizado
    saturado.  El DOE lo señala como caso típico de retorno a alta presión.
    También si el vapor está fijado por el usuario por encima de lo
    requerido: el excedente se ventea.
  · **Falta vapor**: el vapor disponible (máximo declarado o caudal fijado)
    no alcanza.  El BFW sale subenfriado (T < T_sat) y no queda
    desaireado; su T sale del balance de energía con la misma función de
    entalpía.

Además avisa si una entrada llega a menos presión que el tanque (no puede
entrar a un desaireador presurizado sin bomba).

El solver no le aplica el balance de energía genérico: las T de salida las
fija este módulo (como la torre de enfriamiento), con P = P_tanque en las
dos salidas (lock de origen ``solver``).

Fuentes
-------
  · U.S. DOE, *Deaerators in Industrial Steam Systems*, Steam Tip Sheet #18:
    el consumo de vapor es el necesario para llevar el agua entrante a la
    saturación, más lo que se ventea, menos el revaporizado de los retornos.
  · Spirax Sarco, *The Steam and Condensate Loop*, «Pressurised
    deaerators»: diseño típico a 0,2 bar g (≈105 °C).
  · Saturación por IAPWS-IF97 (``steam_tables``).
"""
from __future__ import annotations

import copy
from typing import Dict, List, Optional

DA_EQ_TYPE = "Deaerator — tray"
KGH_TO_TMA = 8760.0 / 1000.0
P_ATM_BAR = 1.013

PUERTO_VAPOR = "vapor_calentamiento"
PUERTOS_LIQUIDO = ("retorno", "makeup")
PUERTO_BFW = "salida"
PUERTO_VENTEO = "venteo"


def is_deaerator(block) -> bool:
    return (getattr(block, "eq_type", "") or "") == DA_EQ_TYPE


def is_active_deaerator(block) -> bool:
    return is_deaerator(block) and float(
        getattr(block, "da_pressure_bar", 0.0) or 0.0) > 0.0


def _mass_streams(fs, block, outgoing):
    key = "src" if outgoing else "dst"
    return [s for s in fs.streams.values()
            if getattr(s, key) == block.id
            and getattr(s, "stream_kind", "mass") == "mass"
            and not getattr(s, "auto_aux", False)]


def _is_vapor(s) -> bool:
    return (s.phase or "").lower() in ("vapor", "gas")


def identify_streams(fs, block):
    """(líquidos, vapor | None, bfw | None, venteo | None)."""
    ins = _mass_streams(fs, block, outgoing=False)
    outs = _mass_streams(fs, block, outgoing=True)
    steam = next((s for s in ins if (s.dst_port or "") == PUERTO_VAPOR),
                 None)
    if steam is None:
        steam = next((s for s in ins if _is_vapor(s)), None)
    liquids = [s for s in ins if s is not steam]
    vent = next((s for s in outs if (s.src_port or "") == PUERTO_VENTEO),
                None)
    if vent is None:
        vent = next((s for s in outs if (getattr(fs.blocks.get(s.dst),
                     "eq_type", "") or "") == "Ambient"), None)
    rest = [s for s in outs if s is not vent]
    bfw = next((s for s in rest if (s.src_port or "") == PUERTO_BFW),
               rest[0] if rest else None)
    return liquids, steam, bfw, vent


def _probe(template, T, P, phase):
    import stream_enthalpy as se
    p = copy.copy(template)
    p.composition = {"water": 1.0}
    p.main_component = "water"
    p.temperature = T
    p.pressure_bar = P
    p.phase = phase
    p.vapor_fraction = 1.0 if phase == "vapor" else 0.0
    p.mass_flow = 1.0
    return se._specific_stream_enthalpy(p)


def deaerator_state(block, fs) -> Optional[Dict]:
    """Balance del desaireador con las corrientes actuales.  Caudales en
    t/año (simulador) y kg/h (hoja de datos)."""
    if not is_active_deaerator(block):
        return None
    import stream_enthalpy as se
    import steam_tables as st
    liquids, steam, bfw, vent = identify_streams(fs, block)
    if not liquids or bfw is None:
        return None
    if any(float(s.mass_flow or 0.0) <= 0 for s in liquids):
        return None
    P = float(block.da_pressure_bar)
    try:
        Tsat = st.saturation_temperature_K(P / 10.0) - 273.15
    except ValueError:
        return None
    f = min(max(float(getattr(block, "da_vent_fraction", 0.0) or 0.0),
                0.0), 1.0)
    avisos: List[str] = []
    if steam is None:
        avisos.append("sin corriente de vapor de calentamiento conectada "
                      "(puerto «vapor_calentamiento»)")
    if vent is None:
        avisos.append("sin corriente de venteo conectada: los no "
                      "condensables no tienen salida")
    for s in liquids + ([steam] if steam is not None else []):
        if 0 < float(s.pressure_bar or 0) < P - 1e-9:
            avisos.append(f"{s.name} llega a {float(s.pressure_bar):.2f} "
                          f"bar a, por debajo del tanque ({P:.2f} bar a): "
                          f"no puede entrar sin bomba")
    L = sum(float(s.mass_flow) for s in liquids) / KGH_TO_TMA
    HL = 0.0
    for s in liquids:
        h = se._specific_stream_enthalpy(s)
        if h is None:
            return None
        HL += float(s.mass_flow) / KGH_TO_TMA * h
    template = bfw
    h_f = _probe(template, Tsat, P, "liquid")
    h_g = _probe(vent if vent is not None else template, Tsat, P, "vapor")
    h_s = se._specific_stream_enthalpy(steam) if steam is not None else None
    if h_f is None or h_g is None:
        return None
    steam_locked = steam is not None and bool(
        getattr(steam, "mass_flow_locked", False))
    s_max = float(getattr(block, "da_steam_max_kg_h", 0.0) or 0.0)
    num = L * h_f - HL                     # kW·h/kg… kJ/h: energía que falta
    S_req = 0.0
    caso = "cierra"
    if steam is not None and h_s is not None:
        den = h_s - (1.0 - f) * h_f - f * h_g
        if den <= 0:
            avisos.append("el vapor de calentamiento no trae más energía que "
                          "la mezcla de salida: no puede calentar")
            S_req = float("nan")
        elif num > 0:
            S_req = num / den
    elif num > 0:
        S_req = float("nan")
    # Vapor disponible
    S_disp = None
    if steam_locked:
        S_disp, origen = float(steam.mass_flow) / KGH_TO_TMA, "caudal de vapor fijado"
    elif s_max > 0:
        S_disp, origen = s_max, "vapor máximo declarado"
    T_bfw = Tsat
    V_flash = 0.0
    if num <= 0:
        # Sobra energía en los líquidos: no hace falta vapor; el excedente
        # sale como revaporizado por el venteo.
        S = S_disp if steam_locked else 0.0
        caso = "sobra"
    elif S_req != S_req:                    # nan: sin vapor conectado
        S, caso = 0.0, "falta"
    elif S_disp is not None and S_req > S_disp * (1 + 1e-9):
        S, caso = S_disp, "falta"
    elif steam_locked and S_disp > S_req * (1 + 1e-3) + 1e-9:
        S, caso = S_disp, "sobra"
    else:
        S = S_disp if steam_locked else S_req
    if caso == "sobra":
        # V por energía: Σ L h + S h_s = (L + S − V) h_f + V h_g
        E_in = HL + S * (h_s or 0.0)
        V = max(0.0, (E_in - (L + S) * h_f) / (h_g - h_f))
        V_flash = V - f * S
        B = L + S - V
        avisos.append(
            f"sobra vapor: los líquidos y el vapor traen más energía que la "
            f"saturación a {P:.2f} bar a; el excedente sale por el venteo "
            f"({V:,.0f} kg/h de vapor). Recuperarlo es una medida de ahorro "
            f"(DOE Steam Tip Sheet #18)")
    elif caso == "falta":
        V = f * S
        B = L + S - V
        if S_req == S_req:
            avisos.append(
                f"falta vapor: se requieren {S_req:,.0f} kg/h y el {origen} "
                f"es {S_disp:,.0f} kg/h; el BFW sale bajo la saturación y no "
                f"queda desaireado")
        # T del BFW por energía, invirtiendo la misma función de entalpía
        target_h = (HL + S * (h_s or 0.0) - V * h_g) / B if B > 0 else None
        T_bfw = None
        if target_h is not None:
            probe = copy.copy(bfw)
            probe.composition, probe.main_component = {"water": 1.0}, "water"
            probe.phase, probe.vapor_fraction = "liquid", 0.0
            probe.pressure_bar = P
            probe.mass_flow = B * KGH_TO_TMA
            T_bfw = se.temperature_for_enthalpy(
                probe, target_h * B / 3600.0, lo_C=0.0, hi_C=Tsat)
    else:
        V = f * S
        B = L + S - V
    return {
        "P": P, "Tsat": Tsat, "f_venteo": f, "h_f": h_f, "h_g": h_g,
        "h_s": h_s, "L_kgh": L, "S_req_kgh": S_req if S_req == S_req else None,
        "S_kgh": S, "V_kgh": V, "V_flash_kgh": V_flash, "B_kgh": B,
        "T_bfw": T_bfw, "caso": caso, "S_disp_kgh": S_disp,
        "liquidos": liquids, "stream_vapor": steam, "stream_bfw": bfw,
        "stream_venteo": vent, "avisos": avisos,
    }


def apply_deaerator(block, fs, state) -> List[tuple]:
    """Escribe caudales, T, P, fase y composición de las salidas (y el
    vapor, si no está fijado).  Respeta los locks.  Devuelve lo que
    cambió (para la propagación de masa)."""
    from flowsheet_solver import (_is_mass_locked, _is_temp_locked,
                                  _is_comp_locked)
    changed = []
    steam = state["stream_vapor"]
    pairs = [(state["stream_bfw"], state["B_kgh"], state["T_bfw"], "liquid"),
             (state["stream_venteo"], state["V_kgh"], state["Tsat"], "vapor")]
    if steam is not None and not _is_mass_locked(steam):
        val = state["S_kgh"] * KGH_TO_TMA
        if abs(steam.mass_flow - val) > 1e-9:
            steam.mass_flow = val
            changed.append((steam.name, val))
        import steam_station as _ss
        changed += _ss.propagate_demand_upstream(fs, steam, val)
    for s, m_kgh, T, phase in pairs:
        if s is None:
            continue
        val = max(0.0, m_kgh * KGH_TO_TMA)
        if not _is_mass_locked(s) and abs(s.mass_flow - val) > 1e-9:
            s.mass_flow = val
            changed.append((s.name, val))
        if T is not None and not _is_temp_locked(s):
            s.temperature = T
        if not _is_comp_locked(s):
            s.composition = {"water": 1.0}
            s.main_component = "water"
        if not getattr(s, "phase_locked", False):
            s.phase = phase
            s.vapor_fraction = 1.0 if phase == "vapor" else 0.0
        if not (getattr(s, "pressure_locked", False)
                and getattr(s, "pressure_lock_origin", "")
                not in ("", "heuristic", "solver")):
            s.pressure_bar = state["P"]
            s.pressure_locked = True
            s.pressure_lock_origin = "solver"
    return changed


def solve_deaerators(fs) -> List[str]:
    msgs: List[str] = []
    for b in fs.blocks.values():
        st = deaerator_state(b, fs)
        if st is None:
            continue
        apply_deaerator(b, fs, st)
        msgs.append(f"✓ DA {b.name}: BFW {st['B_kgh']:,.0f} kg/h a "
                    f"{st['P']:.2f} bar a, vapor {st['S_kgh']:,.0f} kg/h, "
                    f"venteo {st['V_kgh']:,.0f} kg/h")
        for aviso in st["avisos"]:
            msgs.append(f"⚠ DA {b.name}: {aviso}")
    return msgs
