"""steam_utilities.py — servicios de vapor por IAPWS-IF97 (roadmap A2.6).

Qué reemplaza
-------------
Antes, el consumo de vapor de calefacción, la generación de vapor de los
WHB y el tamaño de las calderas usaban calores latentes fijos:
``UTILITIES[...]["delta_h"]`` = 2200 / 2000 / 1700 kJ/kg en
``equipment_ports``, ``DH_STEAM_KJ_KG = 2100`` en ``equipment_sizing`` y
2200 kJ/kg en ``flowsheet_export.auto_size_utility_blocks``.  Ahora:

  · Vapor de calefacción (``steam_LP/MP/HP``): cada servicio declara su
    presión manométrica (``p_bar_g``, la del nombre: 5, 11 y 40 barg).
    El vapor llega saturado y sale como condensado saturado a esa
    presión (la trampa descarga a T_sat; el revaporizado aguas abajo es
    del sistema de condensado), así que entrega

        Δh = h_vapor(T_sat, P) − h_líquido(T_sat, P)

  · Generación de vapor (``bfw_to_steam_*``, WHB): cada servicio declara
    su T_sat (250, 184 y 152 °C); P = p_sat(T_sat) por IF97.  Supuesto
    explícito: el agua de alimentación llega SATURADA al WHB (el
    precalentamiento es de un economizador, que es otro bloque), así que
    el WHB entrega el mismo Δh que arriba.  Si el BFW llega subenfriado
    el vapor real es menor (a 11 bar a con BFW a 105 °C, −15 %).
  · Caldera (``Boiler — fire/water tube``): S = |duty| / (h_vapor −
    h_alimentación) con las corrientes reales del bloque (vapor de agua
    pura con presión a la salida, agua a la entrada).  Si no las tiene,
    supuesto explícito con aviso en ``block._boiler_steam_diagnostics``.

Convención de referencia: los h salen de la MISMA función del solver
(``stream_enthalpy.specific_enthalpy_kJ_kg``; vapor de agua pura por IF97
con H_REF = h_f(25 °C) = 104,838 kJ/kg, líquido por el modelo de Cp), de
modo que ṁ·Δh de los servicios cierra con las corrientes que muestra el
solver.  Frente a h_fg de tablas IF97 puras la diferencia es el error e
del líquido del modelo (docs/A2_IF97_SOLVER.md): 1,3 kJ/kg (0,06 %) a
6 bar a y 5,1 kJ/kg (0,30 %) a 41 bar a.  A2.3 la cerraría.

Fuente: IAPWS R7-97(2012) vía ``steam_tables`` (verificado 44/44 en
``gate_steam_tables.py``).  barg → bar a con 1 atm = 1,01325 bar.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Dict, Optional

P_ATM_BAR = 1.01325          # 1 atm estándar [bar]
_WATER = {"water": 1.0}

FUENTE = "IAPWS-IF97 (R7-97), h del solver (líquido a 25 °C = 0)"


def utility_pressure_bar_a(util: Dict) -> Optional[float]:
    """Presión absoluta [bar a] declarada por un servicio de vapor, o None.

    Calefacción: ``p_bar_g`` + 1 atm.  Generación: p_sat(``T_sat``) IF97.
    Un servicio que no es de vapor (CW, combustible, electricidad) no
    declara presión y devuelve None."""
    import steam_tables as st
    if not util:
        return None
    if util.get("p_bar_g") is not None:
        return float(util["p_bar_g"]) + P_ATM_BAR
    if util.get("type") == "generation" and util.get("T_sat") is not None:
        return st.saturation_pressure_MPa(float(util["T_sat"]) + 273.15) * 10.0
    return None


@lru_cache(maxsize=256)
def latent_heat_kJ_kg(p_bar_a: float) -> float:
    """Δh vapor saturado → líquido saturado a p [bar a], con la h del solver.

    Es h_fg de IF97 más el error e del líquido del modelo (≤ 0,37 % a
    60 bar).  ValueError fuera de la región 4 implementada."""
    import steam_tables as st
    import stream_enthalpy as se
    p = float(p_bar_a)
    T = st.saturation_temperature_K(p / 10.0) - 273.15
    hv = se.specific_enthalpy_kJ_kg(_WATER, T, "vapor", pressure_bar=p)
    hl = se.specific_enthalpy_kJ_kg(_WATER, T, "liquid", pressure_bar=p)
    if hv is None or hl is None:
        raise ValueError(f"sin entalpía del solver a {p} bar a")
    return hv - hl


def latent_heat_if97_kJ_kg(p_bar_a: float) -> float:
    """h_fg de tablas IF97 puras a p [bar a] (referencia de las pruebas)."""
    import steam_tables as st
    return st.saturation_properties(p_MPa=float(p_bar_a) / 10.0)["hfg_kJ_kg"]


def saturation_temperature_C(p_bar_a: float) -> float:
    import steam_tables as st
    return st.saturation_temperature_K(float(p_bar_a) / 10.0) - 273.15


def steam_utility_delta_h(util: Dict) -> Optional[float]:
    """Δh [kJ/kg] de un servicio de vapor (calefacción o generación) a su
    presión declarada, o None si el servicio no es de vapor."""
    p = utility_pressure_bar_a(util)
    if p is None:
        return None
    return latent_heat_kJ_kg(round(p, 9))


# ── Caldera ──────────────────────────────────────────────────────────

def _block_mass_streams(fs, block, outgoing):
    key = "src" if outgoing else "dst"
    return [s for s in fs.streams.values()
            if getattr(s, key) == block.id
            and getattr(s, "stream_kind", "mass") == "mass"
            and not getattr(s, "auto_aux", False)]


def _is_pure_water(s) -> bool:
    import stream_enthalpy as se
    try:
        return se.pure_water_fraction(s.composition or {},
                                      s.main_component or "") >= 1.0 - se.PURE_WATER_TOLERANCE
    except Exception:
        return False


def boiler_steam_state(block, fs, fallback_util_key: str = "") -> Optional[Dict]:
    """Δh que la caldera le da a cada kg de vapor, con su origen.

    1. Corrientes reales: salida de vapor de agua pura con presión y
       entrada(s) de agua pura → Δh = h_vapor − h_alimentación (promedio
       másico; sin caudal, promedio simple), ambos con la h del solver.
    2. Sin entrada de agua: agua saturada a la P del vapor (Δh latente)
       — supuesto, con aviso.
    3. Sin vapor de agua pura con presión: vapor saturado del servicio
       ``fallback_util_key`` (el que resuelve el bloque; si no es de
       vapor, ``steam_HP``) con agua saturada — supuesto, con aviso.

    Devuelve {"delta_h", "p_bar_a", "origen", "aviso"} o None."""
    import equipment_ports as ep
    import stream_enthalpy as se
    outs = [s for s in _block_mass_streams(fs, block, True)
            if (s.phase or "").lower() in ("vapor", "gas") and _is_pure_water(s)
            and float(getattr(s, "pressure_bar", 0.0) or 0.0) > 0]
    if outs:
        steam = max(outs, key=lambda s: float(s.mass_flow or 0.0))
        p = float(steam.pressure_bar)
        h_v = se._specific_stream_enthalpy(steam)
        ins = [s for s in _block_mass_streams(fs, block, False)
               if _is_pure_water(s)]
        hs = [(float(s.mass_flow or 0.0), se._specific_stream_enthalpy(s))
              for s in ins]
        hs = [(m, h) for m, h in hs if h is not None]
        if h_v is not None and hs:
            m_tot = sum(m for m, _ in hs)
            h_in = (sum(m * h for m, h in hs) / m_tot if m_tot > 0
                    else sum(h for _, h in hs) / len(hs))
            if h_v - h_in > 0:
                return {"delta_h": h_v - h_in, "p_bar_a": p,
                        "origen": f"corrientes {steam.name} − alimentación",
                        "aviso": ""}
        if h_v is not None:
            try:
                dh = latent_heat_kJ_kg(round(p, 9))
            except ValueError:
                dh = None
            if dh:
                return {"delta_h": dh, "p_bar_a": p,
                        "origen": f"latente a la P de {steam.name}",
                        "aviso": ("Caldera sin agua de alimentación "
                                  "declarada: se supone agua saturada a "
                                  f"{p:.2f} bar a (Δh = h_fg IF97).")}
    key = fallback_util_key if fallback_util_key in (
        "steam_LP", "steam_MP", "steam_HP") else "steam_HP"
    util = ep.UTILITIES[key]
    p = utility_pressure_bar_a(util)
    return {"delta_h": latent_heat_kJ_kg(round(p, 9)), "p_bar_a": p,
            "origen": f"servicio {util['name']}",
            "aviso": ("Caldera sin corriente de vapor de agua pura con "
                      f"presión: se supone vapor saturado de {util['name']} "
                      f"({p:.2f} bar a) desde agua saturada (Δh = h_fg "
                      "IF97).")}
