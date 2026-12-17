"""safety_valve.py — modelo de la válvula de seguridad (PSV) como equipo
de proceso (roadmap A3.7).

Qué hace
--------
El eq_type de catálogo ``"Valve — relief"`` (tag ISA ``PSV``) pasa a ser un
equipo de proceso con tres puertos:

  · ``entrada`` — viene del sistema protegido (línea o equipo).
  · ``salida``  — paso hacia aguas abajo (opcional: una PSV al final de un
                  ramal de alivio no lo tiene).
  · ``venteo``  — descarga de alivio (a la atmósfera, a un cabezal de
                  alivio o a un tanque de purga).

Regla de operación (estado estacionario, sin dinámica de apertura):

  · P_entrada < P_ajuste  → cerrada: descarga 0, todo sigue por ``salida``.
  · P_entrada ≥ P_ajuste  → abierta: alivia el *caudal a aliviar*
    (la carga declarada del escenario gobernante; si no se declara, todo el
    caudal entrante, que es el caso de salida bloqueada) hasta su
    *capacidad declarada*.  El resto sigue por ``salida``.
  · Si el caudal a aliviar excede la capacidad, la PSV descarga su
    capacidad y el solver ADVIERTE: la válvula está subdimensionada y la
    presión real seguiría subiendo (algo que un modelo estacionario no
    puede representar).

Balance: masa Σin = Σout (la descarga sale del mismo caudal entrante);
composición idéntica en las dos salidas (no separa); energía adiabática y
sin trabajo → entalpía específica conservada en ambas salidas
(estrangulamiento isoentálpico).  La T de cada salida la resuelve el
solver con la misma función de entalpía que usa para el resto del
flowsheet.

Fuentes del comportamiento
--------------------------
  · ASME BPVC Sección VIII, Div. 1, UG-125 a UG-137 (recipientes) y
    Sección I, PG-67 a PG-73 (calderas): la PSV abre a su presión de
    ajuste y su capacidad certificada debe cubrir el alivio requerido.
  · API RP 520 Parte I (dimensionamiento) y API Std 526 (orificios
    normalizados D…T con área efectiva): la capacidad de una PSV es un
    dato del fabricante para un orificio y una presión de alivio.
  · API Std 521 (escenarios de alivio: salida bloqueada, fuego, falla de
    control): de ahí sale la *carga* a aliviar.

Supuestos (no son datos publicados)
-----------------------------------
  · Apertura ideal todo-o-nada en P_ajuste.  Se ignoran la sobrepresión de
    apertura total (10 % ASME VIII, 3 % ASME I), la purga o *blowdown* de
    cierre y el *simmer*.  Esas tolerancias son de A6.
  · Presiones en bar ABSOLUTOS, igual que las corrientes del simulador.
    La placa de una PSV dice presión manométrica: P_ajuste[bar a] =
    P_placa[bar g] + 1,013.
  · Capacidad y carga en kg/h, como se leen en una hoja de datos.  No hay
    valores por defecto: si la capacidad no se declara, la descarga no se
    limita y el solver lo advierte.
  · Sin presión de ajuste (0, el default) el bloque se comporta como antes
    de A3.7: válvula de paso.  Así los flowsheets viejos con «Valve —
    relief» (p. ej. ``cw_natural``) resuelven idénticos.

Lo que NO hace (queda para A6)
------------------------------
  · No dimensiona el área del orificio (API 520 Parte I, ec. de Napier
    para vapor) ni elige la letra de API 526.
  · No verifica contrapresión, acumulación ni el ramal de entrada (3 %).
"""
from __future__ import annotations

from typing import Dict, List, Optional

PSV_EQ_TYPE = "Valve — relief"

# kg/h ↔ tm/año (el simulador lleva masa en t/año con operación continua
# 8760 h/año: flowsheet_model.SEC_PER_YEAR).
KGH_TO_TMA = 8760.0 / 1000.0

PUERTO_ENTRADA = "entrada"
PUERTO_SALIDA = "salida"
PUERTO_VENTEO = "venteo"
# alias heredados del VALVE_PORTS que tenía la válvula de alivio
_ALIAS_ENTRADA = ("entrada", "alimentacion")
_ALIAS_SALIDA = ("salida", "producto")
_ALIAS_VENTEO = ("venteo",)

P_ATM_BAR = 1.013


def is_psv(block) -> bool:
    """True si el bloque es una válvula de seguridad del catálogo."""
    return (getattr(block, "eq_type", "") or "") == PSV_EQ_TYPE


def is_active_psv(block) -> bool:
    """PSV con presión de ajuste declarada → modelo A3.7 activo."""
    return is_psv(block) and float(
        getattr(block, "psv_set_pressure_bar", 0.0) or 0.0) > 0.0


def _mass_streams(fs, block, outgoing):
    key = "src" if outgoing else "dst"
    return [s for s in fs.streams.values()
            if getattr(s, key) == block.id
            and getattr(s, "stream_kind", "mass") == "mass"
            and not getattr(s, "auto_aux", False)]


def identify_streams(fs, block):
    """(entradas, salida_de_paso | None, venteo | None).

    El venteo se reconoce por su puerto (``venteo``); si las salidas no
    traen puerto, por ir a un bloque Ambient.  La salida de paso es la
    otra salida."""
    ins = _mass_streams(fs, block, outgoing=False)
    outs = _mass_streams(fs, block, outgoing=True)
    vent = next((s for s in outs
                 if (s.src_port or "") in _ALIAS_VENTEO), None)
    if vent is None:
        vent = next((s for s in outs
                     if (getattr(fs.blocks.get(s.dst), "eq_type", "")
                         or "") == "Ambient"), None)
    if vent is None and len(outs) == 1 and (outs[0].src_port or "") \
            not in _ALIAS_SALIDA:
        # Ramal de alivio puro: una sola salida sin puerto de paso.
        vent = outs[0]
    rest = [s for s in outs if s is not vent]
    paso = next((s for s in rest
                 if (s.src_port or "") in _ALIAS_SALIDA), None)
    if paso is None and rest:
        paso = rest[0]
    return ins, paso, vent


def psv_state(block, fs) -> Optional[Dict]:
    """Estado de operación de la PSV con las corrientes actuales.

    Devuelve None si el bloque no es una PSV activa o la entrada aún no
    tiene caudal.  Caudales en t/año (unidades del simulador) y en kg/h
    (unidades de la hoja de datos)."""
    if not is_active_psv(block):
        return None
    ins, paso, vent = identify_streams(fs, block)
    if not ins:
        return None
    m_in = sum(float(s.mass_flow or 0.0) for s in ins)
    if m_in <= 0:
        return None
    feed = max(ins, key=lambda s: float(s.mass_flow or 0.0))
    p_in = float(feed.pressure_bar or 0.0)
    p_set = float(block.psv_set_pressure_bar)
    cap_kgh = float(getattr(block, "psv_capacity_kg_h", 0.0) or 0.0)
    load_kgh = float(getattr(block, "psv_relief_load_kg_h", 0.0) or 0.0)
    m_in_kgh = m_in / KGH_TO_TMA
    abierta = p_in >= p_set
    avisos: List[str] = []
    if vent is None:
        avisos.append("sin corriente de venteo conectada: la PSV no tiene "
                      "por dónde descargar (conectar el puerto «venteo»)")
    if cap_kgh <= 0:
        avisos.append("capacidad declarada no informada: la descarga no se "
                      "limita (dato de la hoja del fabricante, API 526)")
    if not abierta:
        demanda_kgh = 0.0
        descarga_kgh = 0.0
        if paso is None and m_in > 0:
            avisos.append(
                f"cerrada (P = {p_in:.2f} < {p_set:.2f} bar a) y sin salida "
                f"de paso: la entrada de {m_in_kgh:,.0f} kg/h no tiene "
                f"destino — en operación normal un ramal de alivio no "
                f"lleva caudal")
    else:
        if paso is None:
            # ramal de alivio: todo lo que entra se descarga
            demanda_kgh = load_kgh if load_kgh > 0 else m_in_kgh
            descarga_kgh = m_in_kgh
        else:
            demanda_kgh = load_kgh if load_kgh > 0 else m_in_kgh
            descarga_kgh = min(demanda_kgh, m_in_kgh)
            if cap_kgh > 0:
                descarga_kgh = min(descarga_kgh, cap_kgh)
            if load_kgh <= 0:
                # Sin escenario declarado, «todo lo que entra» es el caso
                # de salida bloqueada; pero la salida de paso está
                # conectada.  Lo más probable es que la presión aguas
                # arriba supere el ajuste por error y el proceso esté
                # mandando su caudal al venteo: no puede quedar en «ok».
                avisos.append(
                    f"abierta sin carga a aliviar declarada (P = {p_in:.2f} "
                    f"≥ ajuste {p_set:.2f} bar a): se asume salida bloqueada "
                    f"y descarga {descarga_kgh:,.0f} de {m_in_kgh:,.0f} kg/h "
                    f"al venteo aunque la salida de paso está conectada. "
                    f"Revisar la presión aguas arriba o declarar la carga del "
                    f"escenario (API 521)")
        if load_kgh > m_in_kgh * (1 + 1e-9):
            avisos.append(
                f"la carga a aliviar declarada ({load_kgh:,.0f} kg/h) "
                f"supera el caudal que entra ({m_in_kgh:,.0f} kg/h); se "
                f"descarga lo que entra")
        if cap_kgh > 0 and demanda_kgh > cap_kgh * (1 + 1e-9):
            avisos.append(
                f"caudal a aliviar {demanda_kgh:,.0f} kg/h EXCEDE la "
                f"capacidad declarada {cap_kgh:,.0f} kg/h: PSV "
                f"subdimensionada, la presión seguiría subiendo "
                f"(dimensionamiento API 520: tarea A6)")
    paso_kgh = m_in_kgh - descarga_kgh
    return {
        "P_in": p_in, "P_set": p_set, "abierta": abierta,
        "m_in": m_in, "m_in_kgh": m_in_kgh,
        "demanda_kgh": demanda_kgh, "capacidad_kgh": cap_kgh,
        "carga_declarada_kgh": load_kgh,
        "descarga_kgh": descarga_kgh, "descarga": descarga_kgh * KGH_TO_TMA,
        "paso_kgh": paso_kgh, "paso": paso_kgh * KGH_TO_TMA,
        "excede_capacidad": (abierta and cap_kgh > 0
                             and demanda_kgh > cap_kgh * (1 + 1e-9)),
        "streams_in": ins, "stream_paso": paso, "stream_venteo": vent,
        "avisos": avisos,
    }
