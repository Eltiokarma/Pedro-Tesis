"""
evaporator_steam.py — vapor de calefacción del evaporador (A4).

El evaporador (``Evaporator — vertical``) concentra su alimentación con el
factor declarado (``solve_evaporators``) y el calor que eso pide sale del
balance de energía del bloque.  Sin puertos de calefacción conectados ese
calor queda como duty del bloque, como siempre.

Con los dos puertos de calefacción conectados —``steam_in`` (vapor) y
``cond_out`` (condensado), los mismos nombres del rehervidor kettle— el
evaporador es un usuario de vapor igual que un intercambiador del lazo:

    m_vapor = (H_concentrado + H_vahos − H_alimentación) / (h_vapor − h_cond)

con h de IF97 para el agua pura (``size_declared_hx_utilities``, A2.6).  El
par de calefacción tiene que declarar T de entrada y de salida (y fase),
con el caudal libre y role ``utility``: es la misma condición que el
solver pide al servicio de un intercambiador.  El lado de calefacción
conserva su masa por separado (no se mezcla con el proceso).

Múltiple efecto: cada evaporador toma su calor del vapor que se le
conecte.  Que los vahos de un efecto calienten el siguiente no está
modelado (``leche_gloria`` manda los vahos de EV-101 y EV-102 a
condensación por separado); conectar los vahos al ``steam_in`` del efecto
siguiente no se probó y no se promete.
"""
from __future__ import annotations

STEAM_IN = "steam_in"
COND_OUT = "cond_out"
HEATING_PORTS = (STEAM_IN, COND_OUT)


def is_evaporator(block) -> bool:
    return "evaporator" in (getattr(block, "eq_type", "") or "").lower()


def heating_streams(block, fs):
    """(vapor de entrada, condensado de salida) conectados a los puertos de
    calefacción, o None en lo que falte."""
    steam = next((s for s in fs.streams.values()
                  if s.dst == block.id and (s.dst_port or "") == STEAM_IN),
                 None)
    cond = next((s for s in fs.streams.values()
                 if s.src == block.id and (s.src_port or "") == COND_OUT),
                None)
    return steam, cond


def is_steam_heated(block, fs) -> bool:
    """Evaporador con los dos puertos de calefacción conectados."""
    if not is_evaporator(block):
        return False
    steam, cond = heating_streams(block, fs)
    return steam is not None and cond is not None


def process_inlets(block, fs):
    """Entradas del lado de proceso (todas menos la de vapor)."""
    return [s for s in fs.streams.values() if s.dst == block.id
            and (s.dst_port or "") != STEAM_IN]


def process_outlets(block, fs):
    """Salidas del lado de proceso (todas menos la de condensado)."""
    return [s for s in fs.streams.values() if s.src == block.id
            and (s.src_port or "") != COND_OUT]


def steam_state(block, fs):
    """Lo que el inspector muestra del lado de calefacción, o None.

    Devuelve vapor (kg/h), h de entrada y de salida (kJ/kg, las del solver:
    IF97 para agua pura), Δh, calor entregado Q = m·Δh (kW), vahos (kg/h)
    y economía (kg de vahos por kg de vapor)."""
    if not is_steam_heated(block, fs):
        return None
    steam, cond = heating_streams(block, fs)
    if steam.mass_flow <= 0:
        return None
    from copy import copy
    from flowsheet_model import SEC_PER_YEAR, TM_TO_KG
    from stream_enthalpy import stream_enthalpy_kW
    unit_in, unit_out = copy(steam), copy(cond)
    m_kg_s = steam.mass_flow * TM_TO_KG / SEC_PER_YEAR
    # h específica: caudal unitario de 1 kg/s en las mismas unidades.
    unit_in.mass_flow = unit_out.mass_flow = SEC_PER_YEAR / TM_TO_KG
    h_in = stream_enthalpy_kW(unit_in)
    h_out = stream_enthalpy_kW(unit_out)
    if h_in is None or h_out is None:
        return None
    dh = h_in - h_out
    vap = next((s for s in process_outlets(block, fs)
                if (s.src_port or "") in ("venteo", "vapor")), None)
    m_vap = (vap.mass_flow * TM_TO_KG / SEC_PER_YEAR * 3600.0
             if vap is not None else 0.0)
    m_kgh = m_kg_s * 3600.0
    return {
        "steam": steam, "cond": cond,
        "m_steam_kg_h": m_kgh,
        "h_in_kJ_kg": h_in, "h_out_kJ_kg": h_out, "dh_kJ_kg": dh,
        "Q_kW": m_kg_s * dh,
        "m_vahos_kg_h": m_vap,
        "economia": (m_vap / m_kgh) if m_kgh > 0 else None,
    }
