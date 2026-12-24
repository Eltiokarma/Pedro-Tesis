"""Viscosidad del agua pura (IAPWS 2008) y propiedades para el inspector (A2.5).

Fuente de la viscosidad: IAPWS R12-08, «Release on the IAPWS Formulation
2008 for the Viscosity of Ordinary Water Substance» (septiembre de 2008),
https://iapws.org/technical-guidance/release/viscosity.

Ecuaciones implementadas (numeración del documento):
- Ec. (2)   μ̄ = μ̄0(T̄) · μ̄1(T̄, ρ̄) · μ̄2(T̄, ρ̄).
- Ec. (11)  μ̄0, término de gas diluido (Tabla 1, coeficientes H_i).
- Ec. (12)  μ̄1, término de densidad finita (Tabla 2, coeficientes H_ij).
- Sección «uso industrial»: μ̄2 = 1 con la densidad de IAPWS-IF97. El
  realce crítico μ̄2 solo es apreciable muy cerca del punto crítico, dentro
  de la región 3 de IF97, que `steam_tables.py` no implementa: en el
  dominio de este módulo μ̄2 = 1 no es una simplificación.
Referencias: T* = 647.096 K, ρ* = 322.0 kg/m³, μ* = 1.00e-6 Pa·s.

La verificación (Tabla 4 de R12-08, μ̄2 = 1) está en
`tests/test_water_transport.py`, cotejada además contra el paquete
`iapws` 1.5.5 (otra implementación de la misma norma).

La conductividad térmica (IAPWS R15-11) NO está implementada: su término
de realce crítico necesita (∂ρ/∂p)_T a la temperatura de referencia
1,5·T* con densidad fija, que IF97 (formulación en p y T) no da de forma
directa; el inspector tampoco muestra conductividad. Queda anotado en
`docs/A2_IF97_SOLVER.md`.

`pure_water_display_properties` junta ρ, Cp (IF97) y μ (R12-08) para el
inspector de corrientes. Es solo visualización: el solver no la usa.
"""
from __future__ import annotations

import math

T_STAR_K = 647.096
RHO_STAR_KG_M3 = 322.0
MU_STAR_PA_S = 1.00e-6

# Tabla 1 (Ec. 11): H_0 … H_3.
_H0 = (1.67752, 2.20462, 0.6366564, -0.241605)

# Tabla 2 (Ec. 12): (i, j, H_ij), solo los coeficientes no nulos.
_H1 = (
    (0, 0, 5.20094e-1), (1, 0, 8.50895e-2), (2, 0, -1.08374),
    (3, 0, -2.89555e-1), (0, 1, 2.22531e-1), (1, 1, 9.99115e-1),
    (2, 1, 1.88797), (3, 1, 1.26613), (5, 1, 1.20573e-1),
    (0, 2, -2.81378e-1), (1, 2, -9.06851e-1), (2, 2, -7.72479e-1),
    (3, 2, -4.89837e-1), (4, 2, -2.57040e-1), (0, 3, 1.61913e-1),
    (1, 3, 2.57399e-1), (0, 4, -3.25372e-2), (3, 4, 6.98452e-2),
    (4, 5, 8.72102e-3), (3, 6, -4.35673e-3), (5, 6, -5.93264e-4),
)

SOURCE_IF97 = "IF97"
SOURCE_IAPWS2008 = "IAPWS 2008"
SOURCE_MODEL = "modelo"

SOURCE_NOTES = {
    SOURCE_IF97: "IAPWS-IF97 (R7-97, 2012), steam_tables.py",
    SOURCE_IAPWS2008: "IAPWS 2008 (R12-08), μ̄2 = 1 con ρ de IF97",
}


def viscosity_Pa_s(T_K, rho_kg_m3):
    """Viscosidad [Pa·s] por IAPWS R12-08 (Ecs. 2, 11, 12 con μ̄2 = 1).

    Entradas: temperatura [K] y densidad [kg/m³] (en el uso industrial, la
    de IF97). ValueError para valores no finitos o no positivos.
    """
    T_K, rho = float(T_K), float(rho_kg_m3)
    if not (math.isfinite(T_K) and math.isfinite(rho)) or T_K <= 0 or rho <= 0:
        raise ValueError(f"estado no válido: T = {T_K} K, ρ = {rho} kg/m³")
    Tr = T_K / T_STAR_K
    Dr = rho / RHO_STAR_KG_M3
    mu0 = 100.0 * math.sqrt(Tr) / sum(H / Tr ** i for i, H in enumerate(_H0))
    a, b = 1.0 / Tr - 1.0, Dr - 1.0
    mu1 = math.exp(Dr * sum(H * a ** i * b ** j for i, j, H in _H1))
    return mu0 * mu1 * MU_STAR_PA_S


def _if97_state(T_C, pressure_bar, phase):
    """(props IF97, nota de estado) para agua pura de una fase, o None.

    Vapor: región 2 a p_ef = min(p, p_sat(T)), el mismo criterio que la h
    del solver (`stream_enthalpy.water_vapor_enthalpy_if97_kJ_kg`).
    Líquido: región 1 a p_ef = max(p, p_sat(T)). Fuera del dominio
    implementado (región 3, T < 0 °C o > 800 °C, p ≤ 0) devuelve None.
    """
    import steam_tables as st
    try:
        T_K = float(T_C) + 273.15
        p_MPa = float(pressure_bar) / 10.0
        if not (math.isfinite(T_K) and math.isfinite(p_MPa)) or p_MPa <= 0:
            return None
        sat = (st.saturation_pressure_MPa(T_K)
               if st.T_MIN_K <= T_K <= st.T_R1_MAX_K else None)
        if phase in ("gas", "vapor"):
            if sat is not None and p_MPa >= sat:
                return st._region2(sat, T_K), "vapor saturado a T (p ≥ p_sat)"
            props = st.properties_pT(p_MPa, T_K)
            return (props, "") if props["region"] == 2 else None
        if phase == "liquid":
            if sat is None:
                return None
            if p_MPa < sat:
                return st._region1(sat, T_K), "líquido saturado a T (p < p_sat)"
            props = st.properties_pT(p_MPa, T_K)
            return (props, "") if props["region"] == 1 else None
    except (TypeError, ValueError):
        return None
    return None


def pure_water_display_properties(composition, main_component, T_C,
                                  pressure_bar, phase):
    """ρ [kg/m³], Cp [kJ/(kg·K)] y μ [Pa·s] del agua pura para el inspector.

    Devuelve None si la corriente no es agua pura (criterio de
    `stream_enthalpy.pure_water_fraction`, ≤ 1 ppm de otras especies), si
    es bifásica o si el estado cae fuera del dominio implementado de IF97:
    en esos casos el inspector conserva el modelo actual. Si no, un dict
    con ``rho``, ``cp``, ``mu``, ``region`` y ``state_note``.
    """
    import stream_enthalpy as se
    if se.pure_water_fraction(composition, main_component) is None:
        return None
    if pressure_bar is None:
        return None
    phase = (phase or "liquid").lower()
    found = _if97_state(T_C, pressure_bar, phase)
    if found is None:
        return None
    props, note = found
    rho = 1.0 / props["v_m3_kg"]
    T_K = float(T_C) + 273.15
    return {"rho": rho, "cp": props["cp_kJ_kg_K"],
            "mu": viscosity_Pa_s(T_K, rho),
            "region": 2 if phase in ("gas", "vapor") else 1,
            "state_note": note}
