"""Evidencia de aceptación de las tablas de vapor IAPWS-IF97 (tarea A1).

Comprobaciones y su clasificación (docs/VERIFICACION_SOLVER_TRANSITORIO.md):
1. Reproducción publicada: Tablas 5, 15, 35, 36 y punto de B23 de IAPWS
   R7-97(2012); el valor calculado redondeado a las 9 cifras publicadas debe
   ser idéntico al publicado.
2. Comparación ejecutada contra otra implementación del mismo estándar
   (paquete `iapws` de PyPI, si está instalado). No es comparación entre
   simuladores: ambos implementan las mismas ecuaciones.
3. Identidades termodinámicas internas (caso límite analítico).
4. Desvío del modelo actual del solver (Antoine + Cp) frente a IF97:
   informativo, sin umbral.

Los valores de referencia de este archivo se transcribieron del PDF oficial
(https://iapws.org/technical-guidance/release/IF97-Rev, sha256
c92f887e989cbf074af1fa982083dc54195d57691eab4fbc950ef6098d4cf1f4), no de
`steam_tables.py`.
"""
from __future__ import annotations

import argparse
import json
import math
import sys

SOURCE = {
    "document": "IAPWS R7-97(2012), Revised Release on the IAPWS Industrial "
                "Formulation 1997 for the Thermodynamic Properties of Water and Steam",
    "url": "https://iapws.org/technical-guidance/release/IF97-Rev",
    "pdf_sha256": "c92f887e989cbf074af1fa982083dc54195d57691eab4fbc950ef6098d4cf1f4",
    "accessed": "2026-12-15",
}

# Tabla 5 (región 1) y Tabla 15 (región 2): (p_MPa, T_K) -> valores publicados.
# Orden de columnas: v [m3/kg], h [kJ/kg], u [kJ/kg], s [kJ/(kg K)],
# cp [kJ/(kg K)], w [m/s]. Cadenas tal como aparecen (9 cifras significativas).
PUBLISHED_PT = {
    "tabla_5": [
        ((3.0, 300.0), ("0.100215168e-2", "0.115331273e3", "0.112324818e3",
                        "0.392294792", "0.417301218e1", "0.150773921e4")),
        ((80.0, 300.0), ("0.971180894e-3", "0.184142828e3", "0.106448356e3",
                         "0.368563852", "0.401008987e1", "0.163469054e4")),
        ((3.0, 500.0), ("0.120241800e-2", "0.975542239e3", "0.971934985e3",
                        "0.258041912e1", "0.465580682e1", "0.124071337e4")),
    ],
    "tabla_15": [
        ((0.0035, 300.0), ("0.394913866e2", "0.254991145e4", "0.241169160e4",
                           "0.852238967e1", "0.191300162e1", "0.427920172e3")),
        ((0.0035, 700.0), ("0.923015898e2", "0.333568375e4", "0.301262819e4",
                           "0.101749996e2", "0.208141274e1", "0.644289068e3")),
        ((30.0, 700.0), ("0.542946619e-2", "0.263149474e4", "0.246861076e4",
                         "0.517540298e1", "0.103505092e2", "0.480386523e3")),
    ],
}
PT_KEYS = ("v_m3_kg", "h_kJ_kg", "u_kJ_kg", "s_kJ_kg_K", "cp_kJ_kg_K", "w_m_s")
PUBLISHED_PSAT = [(300.0, "0.353658941e-2"), (500.0, "0.263889776e1"),
                  (600.0, "0.123443146e2")]                     # Tabla 35
PUBLISHED_TSAT = [(0.1, "0.372755919e3"), (1.0, "0.453035632e3"),
                  (10.0, "0.584149488e3")]                      # Tabla 36
PUBLISHED_B23 = (("0.623150000e3", "0.165291643e2"),)           # Sección 4

DEVIATION_PRESSURES_BAR = (1, 2, 3, 5, 7, 10, 15, 20, 25, 30, 35, 40)


def _same_9(value, published):
    """Compara redondeando a las 9 cifras significativas publicadas."""
    return f"{value:.8e}" == f"{float(published):.8e}"


def check_published():
    import steam_tables as st
    rows = []
    for table, cases in PUBLISHED_PT.items():
        for (p, T), values in cases:
            props = st.properties_pT(p, T)
            for key, pub in zip(PT_KEYS, values):
                rows.append({"table": table, "p_MPa": p, "T_K": T, "property": key,
                             "published": pub, "computed": props[key],
                             "computed_9": f"{props[key]:.8e}",
                             "identical_9_digits": _same_9(props[key], pub)})
    for T, pub in PUBLISHED_PSAT:
        val = st.saturation_pressure_MPa(T)
        rows.append({"table": "tabla_35", "T_K": T, "property": "p_sat_MPa",
                     "published": pub, "computed": val, "computed_9": f"{val:.8e}",
                     "identical_9_digits": _same_9(val, pub)})
    for p, pub in PUBLISHED_TSAT:
        val = st.saturation_temperature_K(p)
        rows.append({"table": "tabla_36", "p_MPa": p, "property": "T_sat_K",
                     "published": pub, "computed": val, "computed_9": f"{val:.8e}",
                     "identical_9_digits": _same_9(val, pub)})
    for T_pub, p_pub in PUBLISHED_B23:
        val = st.b23_pressure_MPa(float(T_pub))
        rows.append({"table": "B23_ec5", "T_K": float(T_pub), "property": "p_B23_MPa",
                     "published": p_pub, "computed": val, "computed_9": f"{val:.8e}",
                     "identical_9_digits": _same_9(val, p_pub)})
        val = st.b23_temperature_K(float(p_pub))
        rows.append({"table": "B23_ec6", "p_MPa": float(p_pub), "property": "T_B23_K",
                     "published": T_pub, "computed": val, "computed_9": f"{val:.8e}",
                     "identical_9_digits": _same_9(val, T_pub)})
    return {"name": "reproduccion_tablas_oficiales", "classification": "reproduccion_publicada",
            "source": SOURCE, "source_accessed": True,
            "criterion": "valor calculado redondeado a 9 cifras significativas idéntico al publicado",
            "rows_compared": len(rows),
            "rows_identical": sum(r["identical_9_digits"] for r in rows),
            "passed": all(r["identical_9_digits"] for r in rows), "rows": rows}


def _grids():
    import numpy as np
    import steam_tables as st
    r1, r2 = [], []
    for T in np.linspace(st.T_MIN_K, st.T_R1_MAX_K, 15):
        ps = st.saturation_pressure_MPa(T)
        for k in range(15):
            r1.append((min(float(ps * (100.0 / ps) ** (k / 14.0)), 100.0), float(T)))
    for T in np.linspace(st.T_MIN_K, st.T_R2_MAX_K, 16):
        if T <= st.T_R1_MAX_K:
            top = st.saturation_pressure_MPa(T) * (1 - 1e-12)
        elif T <= st.T_B23_MAX_K:
            top = st.b23_pressure_MPa(T)
        else:
            top = 100.0
        for k in range(15):
            r2.append((min(float(1e-4 * (top / 1e-4) ** (k / 14.0)), float(top)), float(T)))
    r4 = [float(T) for T in np.linspace(st.T_MIN_K, st.T_R1_MAX_K, 200)]
    return r1, r2, r4


def check_iapws():
    try:
        import iapws
        from iapws import iapws97 as ref
    except ImportError:
        return {"name": "cotejo_paquete_iapws", "classification": "comparacion_ejecutada_misma_norma",
                "executed": False, "passed": True,
                "note": "paquete iapws no instalado; cotejo no ejecutado"}
    import steam_tables as st
    tol = 1e-9
    r1, r2, r4 = _grids()
    worst = {}

    def rel(a, b):
        return abs(a - b) / abs(b) if b else abs(a - b)

    def compare(label, mine, theirs):
        for key, rkey in (("v_m3_kg", "v"), ("h_kJ_kg", "h"), ("s_kJ_kg_K", "s"),
                          ("cp_kJ_kg_K", "cp")):
            d = rel(mine[key], float(theirs[rkey]))
            worst[label + ":" + rkey] = max(worst.get(label + ":" + rkey, 0.0), d)

    for p, T in r1:
        if st.region(p, T) != 1:
            raise ValueError(f"malla de región 1 mal construida en ({p}, {T})")
        compare("region_1", st.properties_pT(p, T), ref._Region1(T, p))
    for p, T in r2:
        if st.region(p, T) != 2:
            raise ValueError(f"malla de región 2 mal construida en ({p}, {T})")
        compare("region_2", st.properties_pT(p, T), ref._Region2(T, p))
    for T in r4:
        ps = st.saturation_pressure_MPa(T)
        worst["region_4:p_sat"] = max(worst.get("region_4:p_sat", 0.0), rel(ps, ref._PSat_T(T)))
        worst["region_4:T_sat"] = max(worst.get("region_4:T_sat", 0.0),
                                      rel(st.saturation_temperature_K(ps), ref._TSat_P(ps)))
        sat = st.saturation_properties(T_K=T)
        rl, rv = ref._Region1(T, ps), ref._Region2(T, ps)
        for key, rkey, src in (("hf_kJ_kg", "h", rl), ("hg_kJ_kg", "h", rv),
                               ("sf_kJ_kg_K", "s", rl), ("sg_kJ_kg_K", "s", rv),
                               ("vf_m3_kg", "v", rl), ("vg_m3_kg", "v", rv)):
            worst["region_4:" + key] = max(worst.get("region_4:" + key, 0.0),
                                           rel(sat[key], float(src[rkey])))
    return {"name": "cotejo_paquete_iapws", "classification": "comparacion_ejecutada_misma_norma",
            "note": "comparación entre dos implementaciones de la misma norma IF97, "
                    "no entre simuladores", "executed": True,
            "iapws_version": getattr(iapws, "__version__", "desconocida"),
            "points": {"region_1": len(r1), "region_2": len(r2), "region_4": len(r4)},
            "tolerance_relative": tol, "max_relative_difference": worst,
            "passed": max(worst.values()) <= tol}


def check_identities():
    import numpy as np
    import steam_tables as st
    r1, r2, r4 = _grids()
    out = {}
    hupv = 0.0
    cp_err = 0.0
    for p, T in r1 + r2:
        d = st.properties_pT(p, T)
        hupv = max(hupv, abs(d["h_kJ_kg"] - (d["u_kJ_kg"] + 1000.0 * p * d["v_m3_kg"]))
                   / abs(d["h_kJ_kg"]) if abs(d["h_kJ_kg"]) > 1.0 else
                   abs(d["h_kJ_kg"] - (d["u_kJ_kg"] + 1000.0 * p * d["v_m3_kg"])))
        f = st._region1 if d["region"] == 1 else st._region2
        dT = 1e-3
        Tc = min(max(T, st.T_MIN_K + dT), st.T_R2_MAX_K - dT)
        num = (f(p, Tc + dT)["h_kJ_kg"] - f(p, Tc - dT)["h_kJ_kg"]) / (2 * dT)
        cp_err = max(cp_err, abs(num - f(p, Tc)["cp_kJ_kg_K"]) / f(p, Tc)["cp_kJ_kg_K"])
    out["h_igual_u_mas_pv"] = {"max_relative": hupv, "tolerance": 1e-12,
                               "note": "absoluta en kJ/kg cuando |h| < 1 kJ/kg (cerca del punto triple)",
                               "passed": hupv <= 1e-12}
    out["cp_vs_dh_dT_numerica"] = {"max_relative": cp_err, "tolerance": 1e-6,
                                   "step_K": 1e-3, "passed": cp_err <= 1e-6}
    rt_h = rt_s = 0.0
    for p, T in r1[1::3] + r2[1::3]:
        d = st.properties_pT(p, T)
        back_h = st.properties_ph(p, d["h_kJ_kg"])["T_K"]
        back_s = st.properties_ps(p, d["s_kJ_kg_K"])["T_K"]
        rt_h = max(rt_h, abs(back_h - T) / T)
        rt_s = max(rt_s, abs(back_s - T) / T)
    out["ida_y_vuelta_ph"] = {"max_relative_T": rt_h, "tolerance": 1e-9, "passed": rt_h <= 1e-9}
    out["ida_y_vuelta_ps"] = {"max_relative_T": rt_s, "tolerance": 1e-9, "passed": rt_s <= 1e-9}
    ts = max(abs(st.saturation_temperature_K(st.saturation_pressure_MPa(T)) - T) / T for T in r4)
    out["Tsat_de_psat"] = {"max_relative": ts, "tolerance": 1e-9,
                           "note": "la norma declara las Ecs. (30) y (31) «completamente "
                                   "consistentes»; se acepta redondeo de coma flotante",
                           "passed": ts <= 1e-9}
    return {"name": "identidades_termodinamicas", "classification": "caso_limite_analitico",
            "points": len(r1) + len(r2), "checks": out,
            "passed": all(v["passed"] for v in out.values())}


def deviation_study():
    """Desvío informativo del modelo actual (Antoine + Cp) frente a IF97."""
    import steam_tables as st
    import thermo_db
    from steam_expander import saturation_temperature_C
    from stream_enthalpy import specific_enthalpy_kJ_kg
    water = {"water": 1.0}
    rows = []
    for p_bar in DEVIATION_PRESSURES_BAR:
        p = p_bar / 10.0
        sat = st.saturation_properties(p_MPa=p)
        T = sat["T_K"]
        T_C = T - 273.15
        psat_model = thermo_db.vapor_pressure_bar("water", T_C)
        Tsat_model = saturation_temperature_C(float(p_bar)) + 273.15
        hl = specific_enthalpy_kJ_kg(water, T_C, "liquid", 0.0)
        hv = specific_enthalpy_kJ_kg(water, T_C, "vapor", 1.0)
        hl25 = specific_enthalpy_kJ_kg(water, 25.0, "liquid", 0.0)
        hfg_model = hv - hl
        dh_model = hl - hl25
        dh_if97 = sat["hf_kJ_kg"] - st.properties_pT(p, 298.15)["h_kJ_kg"]
        rows.append({
            "p_bar": p_bar, "T_sat_IF97_K": T,
            "p_sat_modelo_bar_a_T_sat_IF97": psat_model,
            "p_sat_desvio_pct": 100.0 * (psat_model - p_bar) / p_bar,
            "T_sat_modelo_K": Tsat_model, "T_sat_desvio_K": Tsat_model - T,
            "h_fg_IF97_kJ_kg": sat["hfg_kJ_kg"], "h_fg_modelo_kJ_kg": hfg_model,
            "h_fg_desvio_pct": 100.0 * (hfg_model - sat["hfg_kJ_kg"]) / sat["hfg_kJ_kg"],
            "dh_liquido_25C_a_Tsat_IF97_kJ_kg": dh_if97,
            "dh_liquido_25C_a_Tsat_modelo_kJ_kg": dh_model,
            "dh_liquido_desvio_pct": 100.0 * (dh_model - dh_if97) / dh_if97})
    worst = {k: max((r[k] for r in rows), key=abs)
             for k in ("p_sat_desvio_pct", "T_sat_desvio_K", "h_fg_desvio_pct",
                       "dh_liquido_desvio_pct")}
    return {"name": "desvio_modelo_actual", "classification": "informativo_sin_umbral",
            "model": "thermo_db.vapor_pressure_bar (Antoine), "
                     "steam_expander.saturation_temperature_C, "
                     "stream_enthalpy.specific_enthalpy_kJ_kg (Cp + calor latente)",
            "method": "h_fg y Δh sensible del líquido (25 °C → T_sat) evaluados a la "
                      "T_sat de IF97; se comparan diferencias, no entalpías absolutas "
                      "(las referencias de cero difieren)",
            "rows": rows, "max_abs": worst, "passed": True}


def run_checks():
    checks = [check_published(), check_iapws(), check_identities(), deviation_study()]
    iapws_check = checks[1]
    return {"schema_version": "steam-tables-if97-verification/v1",
            "success": all(c["passed"] for c in checks),
            "data_kind": "published_reference_and_identities",
            "source": SOURCE,
            "comparison_with_iapws_package_executed": iapws_check["executed"],
            "comparison_with_external_simulator_executed": False,
            "checks": checks}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out"); parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    try:
        from dynamic_calibration_cli import guard_outputs, _write_json
        if args.out: guard_outputs([args.out], [], overwrite=args.overwrite)
        report = run_checks()
        if args.out: _write_json(args.out, report, overwrite=args.overwrite)
        print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
        return 0 if report["success"] else 1
    except (ValueError, OSError, ImportError) as exc:
        print(str(exc), file=sys.stderr); return 2


if __name__ == "__main__": sys.exit(main())
