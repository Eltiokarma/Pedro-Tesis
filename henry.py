"""
Ley de Henry para gases disueltos en agua (flash con modelo de actividad).

Por qué existe: el flash NRTL (`nrtl.flash_TP`) trataba los gases como
líquidos condensables con la ley de Raoult y una presión de vapor de Antoine
extrapolada por encima de su temperatura crítica.  Para el CO₂ a 32 °C eso
da Psat = 75 bar y K = 69 a 1 atm; con la ley de Henry K ≈ 1 900.  Un gas
sobre su Tc no tiene presión de vapor: lo que lo retiene en el líquido es su
solubilidad, p_i = H_i · x_i (convención asimétrica, γ*_i = 1 a dilución
infinita).

Constantes
----------
Fuente: R. Sander, «Compilation of Henry's law constants (version 4.0) for
water as solvent», Atmos. Chem. Phys. 15, 4399–4981 (2015),
doi:10.5194/acp-15-4399-2015.  La red de esta sesión no alcanza
acp.copernicus.org ni henrys-law.org, así que los números se tomaron de la
digitalización de esa compilación que distribuye el paquete `thermo` 0.6.1
(C. Bell, licencia MIT), archivo
`thermo/Interaction Parameters/Sander_henry_T_dep.json`, fuente «Sander T
dep», par (gas, agua 7732-18-5).  Ese archivo da

    ln(H_px / Pa) = A + B / T        (H_px en base fracción molar)

que es la forma de van 't Hoff de Sander: B = −d ln Hcp / d(1/T).  La
columna Hcp(298,15 K) de la tabla se obtiene con 55 345 mol/m³ de agua
(997,05 kg/m³ / 18,015 g/mol) y sirve para comparar con la compilación.

Contraste (citado de memoria, sin la página a la vista): los valores
recomendados de Sander para CO₂ son Hcp = 3,3·10⁻⁴ mol m⁻³ Pa⁻¹ y
d ln Hcp/d(1/T) = 2 400 K; la digitalización da 3,42·10⁻⁴ y 2 357 K (3,6 %
y 1,8 % de diferencia).  La correlación de Carroll, Slupsky y Mather (J.
Phys. Chem. Ref. Data 20, 1201, 1991; también de memoria) da 1 620 bar a
25 °C y 1 839 bar a 30 °C; la tabla de abajo, 1 619 y 1 844 bar.

Rango: la forma de van 't Hoff con entalpía de disolución constante es buena
cerca de 25 °C.  Lejos de ahí pierde exactitud (CO₂ a 87 °C: 6 315 bar con
esta tabla contra ≈ 4 590 bar con Carroll 1991).  Fuera de 0–60 °C se avisa.

Solvente: todas las constantes son en agua.  En un líquido con otros
solventes solo se cuenta lo que disuelve el agua (H_mezcla = H_agua / x'_agua,
con x'_agua la fracción molar de agua libre de gases): es una cota baja de
la solubilidad, que en un orgánico suele ser mayor.  Sin agua en el líquido
el gas queda como no condensable.
"""

from __future__ import annotations

import math
from typing import Optional

# CAS → (nombre canónico, A, B):  ln(H_px/Pa) = A + B/T.
# Sander (2015) vía thermo 0.6.1 «Sander T dep» (ver docstring).
# Hcp(298,15 K) [mol m⁻³ Pa⁻¹] y d ln Hcp/d(1/T) [K] van como comentario.
HENRY_WATER = {
    "124-38-9":  ("co2",      26.809303730298204, -2357.427583678173),   # 3,42e-4; 2357
    "1333-74-0": ("hydrogen", 24.564468404850654, -560.3679170506139),   # 7,78e-6; 560
    "7727-37-9": ("nitrogen", 27.668590414916586, -1427.4427449955385),  # 6,40e-6; 1427
    "7782-44-7": ("oxygen",   27.563639475880688, -1601.8023402937147),  # 1,28e-5; 1602
    "74-82-8":   ("methane",  28.007050169351437, -1730.7202544017841),  # 1,26e-5; 1731
    "630-08-0":  ("co",       27.535987481356877, -1502.7040235470524),  # 9,40e-6; 1503
    "7440-37-1": ("argon",    27.533777884469494, -1620.5101956218482),  # 1,40e-5; 1621
    "7783-06-4": ("h2s",      24.506356083664105, -1975.8218110342955),  # 9,51e-4; 1976
    "74-84-0":   ("ethane",   29.93500616379458,  -2438.206665395767),   # 1,97e-5; 2438
    "74-85-1":   ("ethylene", 27.56633393854454,  -2044.1636781951806),  # 5,61e-5; 2044
    "74-98-6":   ("propane",  31.304585953952426, -2767.1349074608966),  # 1,51e-5; 2767
}

HENRY_SOURCE = "Sander 2015"   # referencia completa en el docstring

# Rango en el que se considera fiable la forma de van 't Hoff (supuesto:
# Sander no da rango; se elige 0–60 °C alrededor de los datos a 25 °C).
T_VALID_K = (273.15, 333.15)

WATER_CAS = "7732-18-5"


def _component(name: str):
    try:
        import thermo_db as _td
    except ImportError:
        return None
    return _td.get(name)


def is_water(name: str) -> bool:
    comp = _component(name)
    return comp is not None and getattr(comp, "cas", "") == WATER_CAS


def is_supercritical(name: str, T_K: float) -> bool:
    """True si el componente tiene Tc conocida y T ≥ Tc."""
    comp = _component(name)
    if comp is None or comp.tc_c is None:
        return False
    try:
        tc_K = float(comp.tc_c) + 273.15
    except (TypeError, ValueError):
        return False
    return math.isfinite(tc_K) and tc_K > 0 and T_K >= tc_K


def has_henry(name: str) -> bool:
    comp = _component(name)
    return comp is not None and getattr(comp, "cas", "") in HENRY_WATER


def henry_water_bar(name: str, T_K: float) -> Optional[float]:
    """Constante de Henry del gas en agua pura, en bar, base fracción molar
    (p_i = H · x_i).  None si no hay dato."""
    comp = _component(name)
    if comp is None or not math.isfinite(T_K) or T_K <= 0:
        return None
    rec = HENRY_WATER.get(getattr(comp, "cas", ""))
    if rec is None:
        return None
    _, A, B = rec
    return math.exp(A + B / T_K) / 1e5


def in_valid_range(T_K: float) -> bool:
    return T_VALID_K[0] <= T_K <= T_VALID_K[1]
