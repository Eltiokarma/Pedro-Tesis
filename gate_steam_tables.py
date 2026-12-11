"""
GATE STEAM TABLES — verificación de ``steam_tables.py`` contra IAPWS-IF97.

1. Valores oficiales de verificación de IAPWS R7-97(2012): tablas 5 (región
   1), 15 (región 2), 35 y 36 (región 4). Tolerancia relativa 1e-8: los valores
   publicados tienen 9 cifras significativas. Si uno falla, el gate falla.
2. Desviación del modelo actual del repo (Antoine + Cp integrado, el que usan
   ``steam_expander`` y ``stream_enthalpy``) frente a IF97 en el rango de un
   lazo de vapor industrial. Se REPORTA, no falla: es la medida que pide A1.

Uso
---
    python gate_steam_tables.py [--out salida.json]
    echo $?    # 0 = todos los valores oficiales coinciden
"""
from __future__ import annotations

import argparse
import json
import sys

import steam_tables as st

K0 = st.K0
REL_TOL = 1e-8

# (T [K], p [MPa], v [m3/kg], h [kJ/kg], s [kJ/(kg K)])
TABLA_5_REGION_1 = [
    (300, 3, 0.100215168e-2, 0.115331273e3, 0.392294792),
    (300, 80, 0.971180894e-3, 0.184142828e3, 0.368563852),
    (500, 3, 0.120241800e-2, 0.975542239e3, 0.258041912e1),
]
TABLA_15_REGION_2 = [
    (300, 0.0035, 0.394913866e2, 0.254991145e4, 0.852238967e1),
    (700, 0.0035, 0.923015898e2, 0.333568375e4, 0.101749996e2),
    (700, 30, 0.542946619e-2, 0.263149474e4, 0.517540298e1),
]
TABLA_35_PSAT = [(300, 0.353658941e-2), (500, 0.263889776e1), (600, 0.123443146e2)]
TABLA_36_TSAT = [(0.1, 0.372755919e3), (1, 0.453035632e3), (10, 0.584149488e3)]

# Presiones típicas de un lazo de vapor industrial (cabezales LP a HP), bar abs.
PRESIONES_LAZO_BAR = [1.01325, 2, 4, 7, 10, 15, 20, 40]


def _rel(a: float, b: float) -> float:
    return abs(a - b) / abs(b)


def verificar_oficiales() -> list[dict]:
    filas = []
    for tabla, datos in (("5", TABLA_5_REGION_1), ("15", TABLA_15_REGION_2)):
        for T, p, v, h, s in datos:
            e = st.estado_PT(p * 10, T - K0)
            for nombre, calc, ref in (("v", e.v, v), ("h", e.h, h), ("s", e.s, s)):
                filas.append({"tabla": tabla, "T_K": T, "p_MPa": p, "prop": nombre,
                              "calculado": calc, "oficial": ref,
                              "ok": _rel(calc, ref) <= REL_TOL})
    for T, p in TABLA_35_PSAT:
        calc = st.P_sat_bar(T - K0) / 10
        filas.append({"tabla": "35", "T_K": T, "prop": "p_sat_MPa", "calculado": calc,
                      "oficial": p, "ok": _rel(calc, p) <= REL_TOL})
    for p, T in TABLA_36_TSAT:
        calc = st.T_sat_C(p * 10) + K0
        filas.append({"tabla": "36", "p_MPa": p, "prop": "T_sat_K", "calculado": calc,
                      "oficial": T, "ok": _rel(calc, T) <= REL_TOL})
    return filas


def desviacion_modelo_actual() -> list[dict]:
    """Modelo actual vs IF97. Entalpías relativas al líquido a 25 °C."""
    from steam_expander import saturation_temperature_C
    from stream_enthalpy import specific_enthalpy_kJ_kg

    agua = {"water": 1.0}
    h25_if97 = st.estado_PT(1.01325, 25.0).h
    filas = []
    for P in PRESIONES_LAZO_BAR:
        ts_if = st.T_sat_C(P)
        ts_act = saturation_temperature_C(P)
        hfg_if = st.calor_latente(P)
        hl_act = specific_enthalpy_kJ_kg(agua, ts_act, "liquid")
        hg_act = specific_enthalpy_kJ_kg(agua, ts_act, "gas")
        hg_if = st.vapor_saturado(P).h - h25_if97
        filas.append({
            "P_bar": P,
            "Tsat_IF97_C": ts_if, "Tsat_actual_C": ts_act, "dTsat_K": ts_act - ts_if,
            "hfg_IF97": hfg_if, "hfg_actual": hg_act - hl_act,
            "dhfg_pct": 100 * ((hg_act - hl_act) - hfg_if) / hfg_if,
            "hg_IF97_desde_25C": hg_if, "hg_actual_desde_25C": hg_act,
            "dhg_pct": 100 * (hg_act - hg_if) / hg_if,
        })
    return filas


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    ap.add_argument("--out", help="archivo JSON con el resultado")
    args = ap.parse_args(argv)

    oficiales = verificar_oficiales()
    fallas = [f for f in oficiales if not f["ok"]]
    print("=" * 78)
    print("1. VALORES OFICIALES IAPWS-IF97 (R7-97, tablas 5, 15, 35, 36)")
    print("=" * 78)
    for f in oficiales:
        print(f"  [{'PASS' if f['ok'] else 'FAIL'}] tabla {f['tabla']:>2} {f['prop']:<10}"
              f" calculado {f['calculado']:.9e}  oficial {f['oficial']:.9e}")
    print(f"  {len(oficiales) - len(fallas)}/{len(oficiales)} coinciden (tol. rel. {REL_TOL:g})")

    dev = desviacion_modelo_actual()
    print()
    print("=" * 78)
    print("2. MODELO ACTUAL (Antoine + Cp) vs IF97 — se reporta, no falla")
    print("=" * 78)
    print(f"  {'P bar':>7} {'ΔTsat K':>8} {'hfg IF97':>9} {'hfg act':>9} {'Δhfg %':>7}"
          f" {'Δhg %':>7}")
    for d in dev:
        print(f"  {d['P_bar']:7.2f} {d['dTsat_K']:8.3f} {d['hfg_IF97']:9.1f}"
              f" {d['hfg_actual']:9.1f} {d['dhfg_pct']:7.2f} {d['dhg_pct']:7.2f}")

    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump({"oficiales": oficiales, "desviacion_modelo_actual": dev,
                       "ok": not fallas}, fh, ensure_ascii=False, indent=2)
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
