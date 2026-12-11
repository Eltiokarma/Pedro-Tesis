"""Propiedades del agua y del vapor según IAPWS-IF97 (tarea A1 del roadmap).

Envuelve la librería ``iapws`` (IAPWS97) en las unidades del repo: bar, °C,
kJ/kg, kJ/(kg·K) y m³/kg. La verificación contra los valores oficiales de la
formulación está en ``gate_steam_tables.py``.

Referencia: IAPWS R7-97(2012), «Revised Release on the IAPWS Industrial
Formulation 1997 for the Thermodynamic Properties of Water and Steam».
Estado de referencia de IF97: u = s = 0 para el líquido saturado en el punto
triple (0,01 °C). No es el estado de referencia de ``stream_enthalpy`` (líquido
a 25 °C): para comparar entre modelos usa diferencias de entalpía.

Este módulo todavía no está conectado al solver (eso es la tarea A2).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from iapws import IAPWS97

BAR_TO_MPA = 0.1
K0 = 273.15
P_CRIT_BAR = 220.64      # IF97, punto crítico
T_CRIT_C = 373.946
T_MIN_C = 0.0
T_MAX_C = 800.0          # límite de las regiones 1-3; la 5 no se usa aquí
P_MAX_BAR = 1000.0


@dataclass(frozen=True)
class EstadoAgua:
    """Un estado del agua. ``x`` es el título másico (None fuera de la campana)."""
    P_bar: float
    T_C: float
    h: float            # kJ/kg
    s: float            # kJ/(kg·K)
    v: float            # m³/kg
    x: float | None
    region: int


def _estado(w: IAPWS97, x=None) -> EstadoAgua:
    if not getattr(w, "status", 1) or w.h is None:
        raise ValueError(f"IAPWS-IF97 no resolvió el estado: {getattr(w, 'msg', '')}")
    return EstadoAgua(P_bar=w.P / BAR_TO_MPA, T_C=w.T - K0, h=w.h, s=w.s, v=w.v,
                      x=x, region=w.region)


def _check_P(P_bar: float, subcritica: bool = False) -> None:
    tope = P_CRIT_BAR if subcritica else P_MAX_BAR
    if not (math.isfinite(P_bar) and 0 < P_bar < tope):
        raise ValueError(f"presión fuera del dominio (0, {tope}) bar: {P_bar}")


def _check_T(T_C: float, tope: float = T_MAX_C) -> None:
    if not (math.isfinite(T_C) and T_MIN_C <= T_C <= tope):
        raise ValueError(f"temperatura fuera del dominio [{T_MIN_C}, {tope}] °C: {T_C}")


def T_sat_C(P_bar: float) -> float:
    """Temperatura de saturación [°C] a la presión dada (región 4)."""
    _check_P(P_bar, subcritica=True)
    return IAPWS97(P=P_bar * BAR_TO_MPA, x=0).T - K0


def P_sat_bar(T_C: float) -> float:
    """Presión de saturación [bar] a la temperatura dada (región 4)."""
    _check_T(T_C, tope=T_CRIT_C - 1e-6)
    return IAPWS97(T=T_C + K0, x=0).P / BAR_TO_MPA


def liquido_saturado(P_bar: float) -> EstadoAgua:
    _check_P(P_bar, subcritica=True)
    return _estado(IAPWS97(P=P_bar * BAR_TO_MPA, x=0), x=0.0)


def vapor_saturado(P_bar: float) -> EstadoAgua:
    _check_P(P_bar, subcritica=True)
    return _estado(IAPWS97(P=P_bar * BAR_TO_MPA, x=1), x=1.0)


def vapor_humedo(P_bar: float, x: float) -> EstadoAgua:
    """Mezcla líquido-vapor saturada con título másico ``x`` en [0, 1]."""
    if not (math.isfinite(x) and 0.0 <= x <= 1.0):
        raise ValueError(f"el título debe estar en [0, 1]: {x}")
    _check_P(P_bar, subcritica=True)
    return _estado(IAPWS97(P=P_bar * BAR_TO_MPA, x=x), x=x)


def estado_PT(P_bar: float, T_C: float) -> EstadoAgua:
    """Líquido comprimido o vapor sobrecalentado (una sola fase).

    Sobre la curva de saturación (|T - Tsat| < 1 mK) el estado es ambiguo:
    usa ``liquido_saturado``, ``vapor_saturado`` o ``vapor_humedo``.
    """
    _check_P(P_bar)
    _check_T(T_C)
    if P_bar < P_CRIT_BAR and abs(T_C - T_sat_C(P_bar)) < 1e-3:
        raise ValueError("estado sobre la curva de saturación: indica el título")
    w = IAPWS97(P=P_bar * BAR_TO_MPA, T=T_C + K0)
    return _estado(w, x=None)


def calor_latente(P_bar: float) -> float:
    """h_fg [kJ/kg] a la presión dada."""
    return vapor_saturado(P_bar).h - liquido_saturado(P_bar).h
