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

Dimensionamiento del orificio (A6.1, ``psv_sizing``)
---------------------------------------------------
  · Área requerida para vapor por API 520 Parte I (ecuación de vapor,
    forma SI): A[mm²] = 190,5·W / (P1·K_d·K_b·K_c·K_N·K_SH), con W en
    kg/h y P1 = ajuste + sobrepresión admisible, en kPa absolutos.  Es la
    fórmula de Napier (W = 51,5·A·P1 en lb/h, in², psia) con los factores
    de corrección de API.  K_N por la fórmula de API (1 hasta
    10 339 kPa); K_SH de la tabla de API 520-I 10.ª ed.
    (``data/api520_ksh_10e.json``).
  · Orificio: la menor letra de API 526 (D…T) cuya área efectiva cubre
    el área requerida.  Avisa si ni el T alcanza y si la capacidad
    declarada es menor que la carga a aliviar.
  · Es un cálculo de diseño para el inspector: el solver no lo usa y el
    balance no cambia.
  · Fuentes, supuestos y la verificación con el Ejemplo 4 de API 520-I:
    docs/A6_PSV_AREA_API520.md.

Lo que NO hace (queda para A6 y A4)
-----------------------------------
  · El validador del lazo (PRV sin PSV aguas abajo, flash sin venteo…)
    está en steam_loop_audit.py (A6.2).
  · K_b de válvulas de fuelle balanceado (API 520-I, figura de K_b) y
    flujo subcrítico: solo se advierte.
  · No verifica el ramal de entrada (regla del 3 %).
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
                f"(ver el área requerida API 520-I en el inspector)")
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


# ═════════════════════════════════════════════════════════════════════
# A6.1 — Área de orificio requerida (API 520 Parte I) y orificio API 526
# ═════════════════════════════════════════════════════════════════════
# Fuentes (detalle y edición en docs/A6_PSV_AREA_API520.md):
#   · API Std 520 Parte I, sección «Sizing for steam relief» (§3.7 en la
#     7.ª ed., §5.7 en la 9.ª y 10.ª): ecuación de vapor, K_N, K_SH,
#     K_d = 0,975 para dimensionamiento preliminar, K_c = 1 sin disco de
#     ruptura.  El estándar no se leyó directamente: la ecuación, la
#     fórmula de K_N, la tabla K_SH de la 10.ª ed. y el Ejemplo 4 se
#     tomaron de su transcripción en fluids 1.3.1 (C. Bell, MIT),
#     funciones API520_A_steam, API520_N y API520_SH.
#   · API Std 526: áreas efectivas de los orificios D…T (in²), misma
#     transcripción (API526_A_sq_inch, API526_letters).
#   · ASME BPVC VIII-1 UG-125(c): sobrepresión admisible 10 % del ajuste
#     o 3 psi (20,7 kPa), lo que sea mayor.

# API 526: letra → área efectiva [in²].  1 in² = 645,16 mm² (exacto).
API526_ORIFICIOS_IN2 = (
    ("D", 0.110), ("E", 0.196), ("F", 0.307), ("G", 0.503), ("H", 0.785),
    ("J", 1.287), ("K", 1.838), ("L", 2.853), ("M", 3.60), ("N", 4.34),
    ("P", 6.38), ("Q", 11.05), ("R", 16.00), ("T", 26.00),
)
IN2_TO_MM2 = 645.16
API526_ORIFICIOS = tuple((letra, a * IN2_TO_MM2)
                         for letra, a in API526_ORIFICIOS_IN2)

KD_PRELIMINAR = 0.975             # API 520-I: K_d preliminar (vapor)
SOBREPRESION_DEFAULT_PCT = 10.0   # API 520-I / ASME VIII UG-125(c)
SOBREPRESION_MIN_KPA = 20.684     # 3 psi (ASME VIII UG-125(c))
KN_P_MAX_KPA = 10339.0            # API 520-I: K_N = 1 hasta 1500 psia
KN_P_LIMITE_KPA = 22057.0         # API 520-I: K_N no definido encima
CONTRAPRESION_CONVENCIONAL_MAX = 0.10   # API 520-I: válvula convencional
# Relación crítica P2/P1 de un gas ideal con k = 1,3 (vapor
# sobrecalentado, supuesto): (2/(k+1))^(k/(k−1)) = 0,546.  Por encima el
# flujo puede ser subcrítico y la ecuación de vapor no aplica.
K_VAPOR_SUPUESTO = 1.3
R_CRITICA = (2.0 / (K_VAPOR_SUPUESTO + 1.0)) ** (
    K_VAPOR_SUPUESTO / (K_VAPOR_SUPUESTO - 1.0))

_KSH_CACHE: Dict = {}


def _ksh_tabla():
    if not _KSH_CACHE:
        import json
        import os
        ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "data", "api520_ksh_10e.json")
        with open(ruta, encoding="utf-8") as fh:
            d = json.load(fh)
        _KSH_CACHE.update(P=d["P_kPa"], T=d["T_C"], K=d["K_SH"])
    return _KSH_CACHE


def _tramo(xs, x):
    """Índice i con xs[i] ≤ x ≤ xs[i+1] (x ya acotado al rango)."""
    from bisect import bisect_right
    i = bisect_right(xs, x) - 1
    return max(0, min(i, len(xs) - 2))


def k_n(p1_kpa: float) -> float:
    """Factor de presión K_N de API 520-I (vapor, P1 en kPa absolutos).

    1 hasta 10 339 kPa; por encima (0,02764·P1 − 1000)/(0,03324·P1 − 1061),
    definido hasta 22 057 kPa."""
    if p1_kpa <= KN_P_MAX_KPA:
        return 1.0
    if p1_kpa > KN_P_LIMITE_KPA:
        raise ValueError(f"P1 = {p1_kpa:,.0f} kPa > {KN_P_LIMITE_KPA:,.0f} "
                         f"kPa: K_N de API 520-I no definido")
    return (0.02764 * p1_kpa - 1000.0) / (0.03324 * p1_kpa - 1061.0)


def t_sat_c(p1_kpa: float) -> Optional[float]:
    """T de saturación del agua [°C] por IAPWS-IF97 (steam_tables)."""
    try:
        import steam_tables
        return steam_tables.saturation_temperature_K(p1_kpa / 1000.0) \
            - 273.15
    except Exception:
        return None


def k_sh(t_c: float, p1_kpa: float) -> float:
    """Factor de sobrecalentamiento K_SH (API 520-I 10.ª ed., tabla).

    Vapor saturado (T ≤ T_sat(P1) + 0,5 K) → 1.  Debajo de la primera
    columna (205 °C) → 1, como en fluids (no se extrapola por encima de
    1).  Interpolación bilineal en la tabla; presiones bajo 500 kPa usan
    la fila de 500 kPa (supuesto).  Sobre 625 °C o 22 000 kPa:
    ValueError (la tabla no lo cubre)."""
    ts = t_sat_c(p1_kpa)
    if ts is not None and t_c <= ts + 0.5:
        return 1.0
    tab = _ksh_tabla()
    T, P, K = tab["T"], tab["P"], tab["K"]
    if t_c < T[0]:
        return 1.0
    if t_c > T[-1] + 1e-9:
        raise ValueError(f"T = {t_c:.1f} °C > {T[-1]:g} °C: fuera de la "
                         f"tabla K_SH de API 520-I")
    if p1_kpa > P[-1] + 1e-9:
        raise ValueError(f"P1 = {p1_kpa:,.0f} kPa > {P[-1]:,.0f} kPa: fuera "
                         f"de la tabla K_SH de API 520-I")
    p = max(p1_kpa, P[0])
    i, j = _tramo(P, p), _tramo(T, t_c)
    fp = (p - P[i]) / (P[i + 1] - P[i])
    ft = (t_c - T[j]) / (T[j + 1] - T[j])
    k0 = K[i][j] + ft * (K[i][j + 1] - K[i][j])
    k1 = K[i + 1][j] + ft * (K[i + 1][j + 1] - K[i + 1][j])
    return k0 + fp * (k1 - k0)


def area_vapor_api520(w_kgh: float, p1_kpa: float, ksh: float = 1.0,
                      kd: float = KD_PRELIMINAR, kb: float = 1.0,
                      kc: float = 1.0) -> Dict:
    """Área de orificio requerida [mm²] por la ecuación de vapor de
    API 520-I (SI): A = 190,5·W / (P1·K_d·K_b·K_c·K_N·K_SH).

    W en kg/h; P1 = presión de alivio en kPa absolutos (ajuste +
    sobrepresión admisible + atmosférica)."""
    kn = k_n(p1_kpa)
    area = 190.5 * w_kgh / (p1_kpa * kd * kb * kc * kn * ksh)
    return {"area_mm2": area, "K_N": kn, "K_SH": ksh, "K_d": kd,
            "K_b": kb, "K_c": kc, "P1_kPa": p1_kpa, "W_kgh": w_kgh}


def capacidad_vapor_api520(area_mm2: float, p1_kpa: float,
                           ksh: float = 1.0, kd: float = KD_PRELIMINAR,
                           kb: float = 1.0, kc: float = 1.0) -> float:
    """Inversa de area_vapor_api520: caudal de vapor [kg/h] que alivia un
    orificio de área dada a P1 (forma de Napier con los factores de API)."""
    return area_mm2 * p1_kpa * kd * kb * kc * k_n(p1_kpa) * ksh / 190.5


def orificio_api526(area_mm2: float):
    """(letra, área efectiva mm²) del menor orificio API 526 que cubre el
    área, o None si excede el T."""
    for letra, a in API526_ORIFICIOS:
        if a >= area_mm2 * (1 - 1e-12):
            return letra, a
    return None


def presion_alivio_bar(p_set_bar: float, sobrepresion_pct: float) -> Dict:
    """P1 de alivio [bar a] = ajuste + sobrepresión admisible.

    La sobrepresión es % del ajuste MANOMÉTRICO, con mínimo de 3 psi
    (ASME VIII UG-125(c))."""
    p_set_g = max(p_set_bar - P_ATM_BAR, 0.0)
    sobre = p_set_g * sobrepresion_pct / 100.0
    minimo = sobre < SOBREPRESION_MIN_KPA / 100.0
    if minimo:
        sobre = SOBREPRESION_MIN_KPA / 100.0
    return {"P1_bar": p_set_bar + sobre, "sobrepresion_bar": sobre,
            "minimo_3psi": minimo}


def psv_sizing(block, fs) -> Optional[Dict]:
    """Dimensionamiento API 520-I / API 526 de una PSV activa para vapor.

    Carga W = caudal a aliviar declarado o, si no se declaró, todo lo que
    entra (salida bloqueada, igual que psv_state).  T de la corriente que
    alimenta la PSV (define K_SH).  Es un cálculo de diseño: no depende
    de que la válvula esté abierta ahora y el solver no lo usa."""
    if not is_active_psv(block):
        return None
    ins, _paso, _vent = identify_streams(fs, block)
    ins = [s for s in ins if float(s.mass_flow or 0.0) > 0]
    if not ins:
        return None
    feed = max(ins, key=lambda s: float(s.mass_flow or 0.0))
    m_in_kgh = sum(float(s.mass_flow or 0.0) for s in ins) / KGH_TO_TMA
    load = float(getattr(block, "psv_relief_load_kg_h", 0.0) or 0.0)
    w = load if load > 0 else m_in_kgh
    p_set = float(block.psv_set_pressure_bar)
    pct = float(getattr(block, "psv_overpressure_pct",
                        SOBREPRESION_DEFAULT_PCT) or 0.0)
    if pct <= 0:
        pct = SOBREPRESION_DEFAULT_PCT
    p2 = float(getattr(block, "psv_backpressure_bar", 0.0) or 0.0)
    if p2 <= 0:
        p2 = P_ATM_BAR
    cap = float(getattr(block, "psv_capacity_kg_h", 0.0) or 0.0)
    t_c = float(feed.temperature)
    pa = presion_alivio_bar(p_set, pct)
    p1_kpa = pa["P1_bar"] * 100.0
    avisos: List[str] = []
    out = {"W_kgh": w, "carga_declarada": load > 0, "T_in_C": t_c,
           "P_set_bar": p_set, "sobrepresion_pct": pct,
           "sobrepresion_bar": pa["sobrepresion_bar"],
           "minimo_3psi": pa["minimo_3psi"], "P1_bar": pa["P1_bar"],
           "P1_kPa": p1_kpa, "P2_bar": p2, "T_sat_C": t_sat_c(p1_kpa),
           "area_mm2": None, "orificio": None, "area_orificio_mm2": None,
           "capacidad_orificio_kgh": None, "capacidad_kgh": cap,
           "sobrecalentado": False, "excede_T": False,
           "capacidad_insuficiente": False, "avisos": avisos}
    fase = (feed.phase or "").lower()
    vf = float(getattr(feed, "vapor_fraction", 0.0) or 0.0)
    if fase not in ("vapor", "gas") and not (fase == "two_phase"
                                             and vf >= 0.999):
        avisos.append(
            "la entrada no es vapor (fase «%s»): la ecuación de vapor de "
            "API 520-I no aplica a líquido ni a mezcla; área no calculada"
            % (feed.phase or "sin fase"))
        return out
    comp = getattr(feed, "composition", None) or {}
    if comp and float(comp.get("water", 0.0) or 0.0) < 0.999:
        avisos.append("la entrada no es agua pura: la ecuación de vapor de "
                      "API 520-I es para vapor de agua; área no calculada")
        return out
    try:
        ksh = k_sh(t_c, p1_kpa)
        res = area_vapor_api520(w, p1_kpa, ksh=ksh)
    except ValueError as exc:
        avisos.append(f"{exc}; área no calculada")
        return out
    out.update(res)
    out["sobrecalentado"] = (out["T_sat_C"] is not None
                             and t_c > out["T_sat_C"] + 0.5)
    orif = orificio_api526(res["area_mm2"])
    if orif is None:
        out["excede_T"] = True
        letra_t, a_t = API526_ORIFICIOS[-1]
        cap_t = capacidad_vapor_api520(a_t, p1_kpa, ksh=ksh)
        avisos.append(
            f"área requerida {res['area_mm2']:,.0f} mm² EXCEDE el orificio "
            f"más grande de API 526 ({letra_t}, {a_t:,.0f} mm², alivia "
            f"{cap_t:,.0f} kg/h): repartir la carga entre varias PSV")
    else:
        out["orificio"], out["area_orificio_mm2"] = orif
        out["capacidad_orificio_kgh"] = capacidad_vapor_api520(
            orif[1], p1_kpa, ksh=ksh)
    if cap > 0 and w > cap * (1 + 1e-9):
        out["capacidad_insuficiente"] = True
        avisos.append(
            f"capacidad declarada {cap:,.0f} kg/h MENOR que la carga a "
            f"aliviar {w:,.0f} kg/h: la PSV no cubre el escenario "
            f"(API 520-I)")
    if p2 / pa["P1_bar"] > R_CRITICA:
        avisos.append(
            f"contrapresión {p2:.2f} bar a = {p2 / pa['P1_bar']:.2f}·P1 > "
            f"{R_CRITICA:.3f}: el flujo puede ser subcrítico y la ecuación "
            f"de vapor sobrestima la capacidad")
    p_set_g = p_set - P_ATM_BAR
    if p_set_g > 0 and (p2 - P_ATM_BAR) / p_set_g > \
            CONTRAPRESION_CONVENCIONAL_MAX + 1e-12:
        avisos.append(
            f"contrapresión {p2 - P_ATM_BAR:.2f} bar g = "
            f"{(p2 - P_ATM_BAR) / p_set_g:.0%} del ajuste: una válvula "
            f"convencional no sirve sobre 10 % (API 520-I); con fuelle "
            f"balanceado K_b sale de la curva del fabricante (aquí se usa "
            f"K_b = 1)")
    return out
