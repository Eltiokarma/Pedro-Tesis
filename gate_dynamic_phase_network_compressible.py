"""Evidencia de aceptación del vapor compresible por válvulas de la red v2 (C5d, IEC 60534-2-1).

La ley de producción (``dynamic_phase_network``) se compara con referencias que
no importan la red: la ecuación de IEC 60534-2-1 / ISA-75.01 escrita aparte en
``dynamic_phase_network_examples`` (W = N6 Kv Y sqrt(x p1 rho1)), cp/cv de IF97
por otra identidad termodinámica, límites analíticos (x -> 0 recupera la ley
Kv incompresible; flujo crítico independiente de p2; Phi = Y^2 x de clase C1
en el punto crítico) y la despresurización de un domo por una válvula crítica
integrada con la temperatura como variable independiente y el tiempo por
cuadratura. El ejemplo de la norma está transcrito de memoria: cotejo
pendiente; no se presenta como reproducción publicada. Verificación teórica
sintética; no hay validación experimental ni otro simulador ejecutado.
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import sys

import dynamic_phase_network as pn
import dynamic_phase_network_examples as ex
import steam_tables as st
from dynamic_phase_network import SpecificationError, simulate_phase_network, validate_phase_network

CONSERVATION = 1e-10
ELEMENT_LAW = 1e-10
GAMMA_TOLERANCE = 1e-8
R_UNIVERSAL = 8314.462618   # J/(kmol K), CODATA 2018
P_NORMAL_PA, T_NORMAL_K = 101325.0, 273.15


def _conserved(result):
    return max(result["audit"]["max_relative_residual"].values()) < CONSERVATION


def _record(result, case):
    audit = {k: v for k, v in result["audit"].items() if k != "initializations"}
    return {"summary": result["summary"], "audit": audit, "events": result["events"],
            "diagnostics": result["diagnostics"], "configuration_sha256": result["metadata"]["config_sha256"],
            "solver_settings": case["simulation"]}


def _law_residual(result):
    case = result["configuration"]
    return max(max(ex.element_law_residuals(case, row).values()) for row in result["series"])


# Ejemplo de flujo compresible no crítico de IEC 60534-2-1 (dióxido de carbono, válvula rotativa).
# Datos y resultados TRANSCRITOS DE MEMORIA, sin la norma a la vista: cotejo pendiente.
IEC_EXAMPLE = {"fluid": "CO2", "p1_Pa": 680e3, "p2_Pa": 310e3, "T1_K": 433.0, "molar_mass_kg_kmol": 44.01,
               "Z1": 0.988, "gamma": 1.30, "xT": 0.60, "flow_normal_m3_h": 3800.0,
               "expected": {"F_gamma": 0.929, "x": 0.544, "Y": 0.674, "Kv_m3_h": 62.7}}


def check_iec_example():
    data = IEC_EXAMPLE
    terms = pn.expansion_terms((data["p1_Pa"] - data["p2_Pa"]) / data["p1_Pa"], data["gamma"], data["xT"])
    rho_normal = P_NORMAL_PA * data["molar_mass_kg_kmol"] / (R_UNIVERSAL * T_NORMAL_K)
    rho1 = data["p1_Pa"] * data["molar_mass_kg_kmol"] / (data["Z1"] * R_UNIVERSAL * data["T1_K"])
    mass_flow = data["flow_normal_m3_h"] * rho_normal / 3600.0
    unit = {"kind": "valve", "kv_m3_h": 1.0, "opening": 1.0, "xT": data["xT"]}
    per_kv, _ = pn.compressible_valve_mass_flow(unit, data["p1_Pa"], data["p2_Pa"], rho1, data["gamma"])
    kv = mass_flow / per_kv
    computed = {"F_gamma": terms["F_gamma"], "x": terms["x"], "Y": terms["Y"], "Kv_m3_h": kv,
                "choked": terms["choked"], "x_choked": terms["x_choked"]}
    deviation = {"F_gamma": abs(computed["F_gamma"] - data["expected"]["F_gamma"]),
                 "x": abs(computed["x"] - data["expected"]["x"]), "Y": abs(computed["Y"] - data["expected"]["Y"]),
                 "Kv_relative": abs(kv / data["expected"]["Kv_m3_h"] - 1.0)}
    passed = (deviation["F_gamma"] <= 5e-4 and deviation["x"] <= 5e-4 and deviation["Y"] <= 5e-4
              and deviation["Kv_relative"] <= 1e-3 and not terms["choked"])
    return {"name": "iec_60534_2_1_compressible_example_transcribed", "passed": bool(passed),
            "classification": "documented_adaptation",
            "source_status": "transcrito de memoria; cotejo pendiente con IEC 60534-2-1 (ejemplo de flujo "
                             "compresible no crítico); no es reproducción publicada",
            "reference": "W = N6 Kv Y sqrt(x p1 rho1) con N6 = sqrt(1000) (definición de Kv); rho1 = p1 M/(Z R T1); "
                         "caudal normal a 0 °C y 101,325 kPa por gas ideal; F_P = 1",
            "tolerances": {"F_gamma": 5e-4, "x": 5e-4, "Y": 5e-4, "Kv_relative": 1e-3},
            "inputs": {k: v for k, v in data.items() if k != "expected"}, "expected_transcribed": data["expected"],
            "computed": computed, "deviation": deviation,
            "derived": {"rho_normal_kg_m3": rho_normal, "rho1_kg_m3": rho1, "mass_flow_kg_s": mass_flow}}


def check_law_limits():
    element = {"kind": "valve", "kv_m3_h": 25.0, "opening": 0.6, "xT": 0.7}
    gamma, p1, rho1 = 1.33, 2.0e6, 9.0
    critical = gamma / 1.4 * element["xT"]
    small = []
    for x in (1e-1, 1e-2, 1e-3, 1e-4, 1e-6, 1e-9):
        p2 = p1 * (1.0 - x)
        w, terms = pn.compressible_valve_mass_flow(element, p1, p2, rho1, gamma)
        incompressible = ex.kv_mass_flow(element["kv_m3_h"], element["opening"], rho1, p1 - p2)
        reference, _ = ex.iec_compressible_mass_flow(element["kv_m3_h"], element["opening"], p1, p2, rho1, gamma,
                                                     element["xT"])
        small.append({"x": x, "ratio_to_incompressible": w / incompressible,
                      "ratio_minus_Y": abs(w / incompressible - terms["Y"]),
                      "deviation_over_x": (1.0 - w / incompressible) / x, "expected_slope": 1.0 / (3.0 * critical),
                      "vs_independent_iec": abs(w / reference - 1.0)})
    choked = []
    reference_flow = None
    for p2 in (p1 * (1.0 - critical) * f for f in (0.999, 0.9, 0.5, 0.1, 1e-3)):
        w, terms = pn.compressible_valve_mass_flow(element, p1, p2, rho1, gamma)
        reference_flow = w if reference_flow is None else reference_flow
        choked.append({"p2_Pa": p2, "mass_flow_kg_s": w, "choked": terms["choked"], "Y": terms["Y"],
                       "difference_kg_s": w - reference_flow})
    expected_choked = ex.iec_compressible_mass_flow(element["kv_m3_h"], element["opening"], p1, 1.0, rho1, gamma,
                                                    element["xT"])[0]
    h = 1e-6
    below = pn.expansion_terms(critical * (1 - h), gamma, element["xT"])
    above = pn.expansion_terms(critical * (1 + h), gamma, element["xT"])
    at = pn.expansion_terms(critical, gamma, element["xT"])
    continuity = {"phi_jump": abs(above["phi"] - below["phi"]), "dphi_dx_below": below["dphi_dx"],
                  "dphi_dx_above": above["dphi_dx"], "Y_at_choke": at["Y"]}
    forward, _ = pn.compressible_valve_mass_flow(element, p1, 1.2e6, rho1, gamma)
    backward, _ = pn.compressible_valve_mass_flow(element, 1.2e6, p1, rho1, gamma)
    passed = (all(r["ratio_minus_Y"] < 1e-13 and r["vs_independent_iec"] < 1e-13
                  and abs(r["deviation_over_x"] / r["expected_slope"] - 1.0) < 1e-6 for r in small)
              and abs(small[-1]["ratio_to_incompressible"] - 1.0) < 1e-9
              and all(r["choked"] and r["difference_kg_s"] == 0.0 for r in choked)
              and abs(choked[0]["mass_flow_kg_s"] / expected_choked - 1.0) < 1e-13
              and continuity["phi_jump"] < 1e-12 and abs(continuity["dphi_dx_below"]) < 1e-5
              and continuity["dphi_dx_above"] == 0.0 and abs(continuity["Y_at_choke"] - 2.0 / 3.0) < 1e-15
              and forward == -backward)
    return {"name": "iec_law_analytical_limits", "passed": bool(passed), "classification": "analytical_limit",
            "reference": "W/W_incompresible = Y = 1 - x/(3 F_gamma x_T) exacto, luego -> 1 con pendiente "
                         "1/(3 F_gamma x_T); crítico: W igual para todo p2 < p1 (1 - F_gamma x_T) e igual a la "
                         "ecuación escrita aparte con Y = 2/3; Phi = Y^2 x continuo con derivada nula en x_c; "
                         "flujo inverso antisimétrico",
            "tolerances": {"ratio_minus_Y": 1e-13, "independent_iec": 1e-13, "slope_relative": 1e-6,
                           "x_1e-9_ratio": 1e-9, "choked_difference_kg_s": 0.0},
            "element": element, "gamma": gamma, "p1_Pa": p1, "rho1_kg_m3": rho1, "x_choked": critical,
            "small_x": small, "choked": choked, "continuity_at_choke": continuity,
            "reverse_flow": {"forward_kg_s": forward, "backward_kg_s": backward}}


def check_gamma_if97():
    rows = []
    for p_MPa in (0.01, 0.1, 0.5, 1.0, 3.0, 6.0, 10.0, 15.0):
        T_sat = st.saturation_temperature_K(p_MPa)
        for label, T_K in (("saturated", T_sat), ("superheated_50K", T_sat + 50.0), ("superheated_200K",
                                                                                   T_sat + 200.0)):
            gamma, kappa = pn.vapor_specific_heat_ratio(p_MPa * 1e6, T_K)
            reference = ex.vapor_gamma_cp_cv(p_MPa * 1e6, T_K)
            rows.append({"p_MPa": p_MPa, "state": label, "T_K": T_K, "gamma_w2_kappaT_over_v": gamma,
                         "gamma_cp_over_cv": reference, "relative_difference": abs(gamma / reference - 1.0),
                         "isentropic_exponent": kappa})
    # Límite de gas ideal: a p -> 0, cv -> cp - R (R del agua de IF97, 0,461526 kJ/(kg K)).
    T_K, p_low = 600.0, 100.0
    gamma_low, _ = pn.vapor_specific_heat_ratio(p_low, T_K)
    cp_low = st.properties_pT(p_low / 1e6, T_K)["cp_kJ_kg_K"]
    ideal = cp_low / (cp_low - st.R_KJ_KG_K)
    worst = max(r["relative_difference"] for r in rows)
    passed = worst < GAMMA_TOLERANCE and abs(gamma_low / ideal - 1.0) < 1e-5
    return {"name": "if97_specific_heat_ratio", "passed": bool(passed), "classification": "analytical_limit",
            "reference": "cp/cv = cp/(cp - T v alpha_v^2/kappa_T) con alpha_v y kappa_T por diferencias de la "
                         "región 2 (otra identidad que la de producción, gamma = w^2 kappa_T / v); límite de gas "
                         "ideal cp/(cp - R) a 100 Pa y 600 K",
            "tolerances": {"relative": GAMMA_TOLERANCE, "ideal_gas_limit_relative": 1e-5},
            "max_relative_difference": worst,
            "ideal_gas_limit": {"p_Pa": p_low, "T_K": T_K, "gamma": gamma_low, "cp_over_cp_minus_R": ideal,
                                "relative_difference": abs(gamma_low / ideal - 1.0)},
            "states": rows,
            "note": "Junto a la saturación a presión alta cp/cv del vapor real crece mucho (1,80 a 6 MPa, 3,62 a "
                    "15 MPa) mientras el exponente isentrópico w^2/(p v) queda en 1,23-1,32; IEC pide la razón de "
                    "calores específicos. Se informan ambos y se admite un valor declarado."}


def _vent_errors(case):
    result = simulate_phase_network(case)
    rows = result["series"]
    references = ex.vent_reference(case, [s["time_s"] for s in rows])
    w0 = references[0]["mass_flow_kg_s"]
    errors = {"pressure_relative": max(abs(s["vessels"]["drum"]["pressure_Pa"] - r["pressure_Pa"]) / r["pressure_Pa"]
                                       for s, r in zip(rows, references)),
              "liquid_volume_m3": max(abs(s["vessels"]["drum"]["liquid_volume_m3"] - r["liquid_volume_m3"])
                                      for s, r in zip(rows, references)),
              "mass_flow_relative_to_initial": max(abs(s["elements"]["vent"]["mass_flow_kg_s"] - r["mass_flow_kg_s"])
                                                   / w0 for s, r in zip(rows, references))}
    return result, references, errors


def _gamma_mismatch(result):
    """Reported gamma of every compressible valve against cp/cv of IF97 at its donor (vessel or boundary)."""
    worst = 0.0
    for row in result["series"]:
        for element in result["configuration"]["elements"]:
            item = row["elements"][element["id"]]
            if not pn.is_compressible(element) or item["specific_heat_ratio"] is None:
                continue
            donor = item["donor"]
            if donor in row["junctions"]:
                junction = row["junctions"][donor]
                p = junction["pressure_Pa"]
                state = st.properties_ph(p / 1e6, junction["enthalpy_J_kg"] / 1e3)
                T_K = state["T_K"] if state["region"] == 2 else st.saturation_temperature_K(p / 1e6)
            else:
                vessel = donor.split(".")[0]
                p, T_K = row["vessels"][vessel]["pressure_Pa"], row["vessels"][vessel]["temperature_K"]
            worst = max(worst, abs(item["specific_heat_ratio"] / ex.vapor_gamma_cp_cv(p, T_K) - 1.0))
    return worst


def check_choked_vent():
    case = ex.choked_vent_case()
    result, references, errors = _vent_errors(case)
    floor = case["vessels"][0]["min_pressure_Pa"]
    reference_time = ex.vent_time_at_pressure(case, floor)
    errors["stop_time_relative"] = abs(result["summary"]["final_time_s"] - reference_time) / reference_time
    rows = result["series"]
    choked = [s["elements"]["vent"]["choked"] for s in rows]
    first_free = next((s["time_s"] for s in rows if not s["elements"]["vent"]["choked"]), None)
    header, xT = case["boundaries"][0]["pressure_Pa"], case["elements"][0]["xT"]
    reference_choked = [r for r in references if (r["pressure_Pa"] - header) / r["pressure_Pa"]
                        >= xT * ex.vapor_gamma_cp_cv(r["pressure_Pa"], r["temperature_K"]) / 1.4]
    gamma = _gamma_mismatch(result)
    law = _law_residual(result)
    vented = rows[0]["vessels"]["drum"]["mass_kg"] - rows[-1]["vessels"]["drum"]["mass_kg"]
    passed = (result["summary"]["stop_reason"] == "drum.minimum_pressure" and max(errors.values()) < 1e-7
              and any(choked) and not all(choked) and len(reference_choked) == sum(choked)
              and gamma < GAMMA_TOLERANCE and law < ELEMENT_LAW and _conserved(result))
    return {"name": "choked_dome_vent_quasi_analytic", "passed": bool(passed),
            "classification": case["provenance"]["classification"],
            "reference": "dU = h_g dM integrado con T como variable independiente (Radau rtol 1e-12) y tiempo por "
                         "cuadratura dt = -dM/W(T) con W de IEC escrita aparte y gamma = cp/cv de IF97 por la "
                         "otra identidad; régimen crítico de la referencia contado por muestra",
            "tolerances": {"relative": 1e-7, "liquid_volume_m3": 1e-7, "gamma_relative": GAMMA_TOLERANCE,
                           "element_law_relative": ELEMENT_LAW, "conservation_relative": CONSERVATION},
            "errors": errors, "max_gamma_mismatch": gamma, "max_element_law_residual": law,
            "trajectory": {"initial_pressure_Pa": rows[0]["vessels"]["drum"]["pressure_Pa"],
                           "final_pressure_Pa": rows[-1]["vessels"]["drum"]["pressure_Pa"],
                           "stop_time_s": result["summary"]["final_time_s"], "reference_stop_time_s": reference_time,
                           "initial_mass_flow_kg_s": rows[0]["elements"]["vent"]["mass_flow_kg_s"],
                           "first_subcritical_sample_s": first_free, "choked_samples": sum(choked),
                           "reference_choked_samples": len(reference_choked), "vented_mass_kg": vented,
                           "flashed_liquid_kg_reference": references[0]["liquid_mass_kg"]
                           - references[-1]["liquid_mass_kg"],
                           "initial_gamma": rows[0]["elements"]["vent"]["specific_heat_ratio"],
                           "initial_isentropic_exponent": rows[0]["elements"]["vent"]["isentropic_exponent_if97"]},
            "run": _record(result, case)}


def check_choked_independent_of_downstream():
    runs = []
    for header in (1.0e5, 1.5e5):
        case = ex.choked_vent_case(header_Pa=header, min_pressure_Pa=5.5e5)
        result = simulate_phase_network(case)
        runs.append((header, case, result))
    a, b = runs[0][2]["series"], runs[1][2]["series"]
    same_times = [s["time_s"] for s in a] == [s["time_s"] for s in b]
    difference = max(max(abs(x["vessels"]["drum"]["pressure_Pa"] - y["vessels"]["drum"]["pressure_Pa"])
                         / x["vessels"]["drum"]["pressure_Pa"],
                         abs(x["elements"]["vent"]["mass_flow_kg_s"] - y["elements"]["vent"]["mass_flow_kg_s"])
                         / x["elements"]["vent"]["mass_flow_kg_s"]) for x, y in zip(a, b)) if same_times else math.inf
    all_choked = all(s["elements"]["vent"]["choked"] for _, _, r in runs for s in r["series"])
    passed = same_times and difference <= 1e-12 and all_choked and all(_conserved(r) for _, _, r in runs)
    return {"name": "choked_vent_independent_of_downstream_pressure", "passed": bool(passed),
            "classification": "analytical_limit",
            "reference": "con x >= F_gamma x_T el caudal no depende de p2: dos cabezales (100 y 150 kPa) dan la "
                         "misma trayectoria mientras ambas corridas siguen críticas (parada a 0,55 MPa)",
            "tolerances": {"relative": 1e-12}, "same_sample_times": same_times, "max_relative_difference": difference,
            "all_samples_choked": all_choked, "samples": len(a),
            "runs": [{"header_Pa": h, **_record(r, c)} for h, c, r in runs]}


def check_small_x_network():
    base = ex.vent_valve_case()
    p0 = base["vessels"][0]["initial"]["pressure_Pa"]
    rows = []
    for x in (1e-1, 1e-2, 1e-3, 1e-4):
        header = p0 * (1.0 - x)
        T_header = st.saturation_temperature_K(header / 1e6) + 30.0
        plain = copy.deepcopy(base)
        plain["boundaries"][0].update(pressure_Pa=header, temperature_K=T_header)
        compressible = copy.deepcopy(plain)
        compressible["elements"][0].update(compressible=True, xT=0.7)
        w_plain = pn.network_state(plain)["flows_kg_s"]["vent"]
        state = pn.network_state(compressible)
        w_comp = state["flows_kg_s"]["vent"]
        T_sat = st.saturation_temperature_K(p0 / 1e6)
        gamma = pn.vapor_specific_heat_ratio(p0, T_sat)[0]
        expected_y = 1.0 - (p0 - header) / p0 / (3.0 * gamma / 1.4 * 0.7)
        rows.append({"x": x, "ratio": w_comp / w_plain, "expected_Y": expected_y,
                     "ratio_minus_Y": abs(w_comp / w_plain - expected_y), "ratio_minus_one": 1.0 - w_comp / w_plain})
    passed = all(r["ratio_minus_Y"] < 1e-12 for r in rows) and rows[-1]["ratio_minus_one"] < 1e-4 and all(
        rows[i + 1]["ratio_minus_one"] < rows[i]["ratio_minus_one"] / 9 for i in range(len(rows) - 1))
    return {"name": "small_pressure_ratio_recovers_incompressible_network", "passed": bool(passed),
            "classification": "analytical_limit",
            "reference": "en la red, W_compresible/W_Kv = Y(x) = 1 - x/(3 F_gamma x_T) y -> 1 linealmente en x "
                         "(domo de vent_valve a 6 MPa, cabezal a p0 (1 - x))",
            "tolerances": {"ratio_minus_Y": 1e-12, "ratio_minus_one_at_1e-4": 1e-4, "decay_per_decade": 9},
            "cases": rows}


def check_series_with_junction():
    case = ex.choked_series_case()
    result = simulate_phase_network(case)
    law = _law_residual(result)
    gamma = _gamma_mismatch(result)
    rows = result["series"]
    regimes = {k: [s["elements"][k]["choked"] for s in rows] for k in ("upstream", "downstream")}
    passed = (result["summary"]["success"] and law < ELEMENT_LAW and gamma < 1e-7 and _conserved(result)
              and result["audit"]["max_junction_imbalance_relative"] < 1e-12
              and any(regimes["downstream"]) and not any(regimes["upstream"]))
    return {"name": "series_compressible_valves_with_junction", "passed": bool(passed),
            "classification": case["provenance"]["classification"],
            "reference": "leyes de IEC recalculadas desde presiones, densidades y gamma de la salida; gamma del "
                         "donante de unión contra cp/cv de IF97 en (p, h) de la unión; balance de la unión y libro "
                         "mayor global",
            "tolerances": {"element_law_relative": ELEMENT_LAW, "gamma_relative": 1e-7,
                           "junction_balance_relative": 1e-12, "conservation_relative": CONSERVATION},
            "max_element_law_residual": law, "max_gamma_mismatch": gamma,
            "choked_samples": {k: sum(v) for k, v in regimes.items()},
            "junction_pressure_Pa": {"initial": rows[0]["junctions"]["mid"]["pressure_Pa"],
                                     "final": rows[-1]["junctions"]["mid"]["pressure_Pa"]},
            "run": _record(result, case)}


def check_methods_and_refinement():
    runs = []
    for name, settings in (("BDF", {"rtol": 1e-6}), ("Radau", {"rtol": 1e-6, "method": "Radau"}),
                           ("refined", {"rtol": 1e-10})):
        case = ex.with_settings(ex.choked_vent_case(), **settings)
        result, _, errors = _vent_errors(case)
        runs.append({"method": name, "error": errors["pressure_relative"], "conservation_ok": _conserved(result),
                     "stop_reason": result["summary"]["stop_reason"], **_record(result, case)})
    reduction = runs[2]["error"] < max(1e-9, runs[0]["error"] / 5)
    passed = reduction and all(r["error"] < 1e-4 and r["conservation_ok"] for r in runs)
    return {"name": "bdf_radau_and_refinement_choked_vent", "passed": bool(passed),
            "reference": "misma referencia cuasi-analítica del venteo crítico; BDF y Radau con rtol 1e-6 frente a "
                         "BDF rtol 1e-10",
            "tolerances": {"each_method_error": 1e-4, "refinement_reduction": 5.0, "refinement_floor": 1e-9},
            "runs": runs}


def check_default_unchanged_and_rejections():
    base = ex.vent_valve_case()
    explicit = copy.deepcopy(base)
    explicit["elements"][0]["compressible"] = False
    a, b = simulate_phase_network(base), simulate_phase_network(explicit)
    identical = a["series"] == b["series"] and a["audit"] == b["audit"] and a["assumptions"] == b["assumptions"]
    no_new_keys = "compressible_valves" not in a["audit"] and "compressible" not in a["series"][0]["elements"]["vent"]
    cases = []

    def expect(label, source, mutate, kind=ValueError):
        case = copy.deepcopy(source)
        mutate(case)
        try:
            validate_phase_network(case)
            cases.append({"case": label, "rejected": False})
        except kind as exc:
            cases.append({"case": label, "rejected": True, "error": type(exc).__name__, "message": str(exc)})

    choked = ex.choked_vent_case()
    pumped = ex.pumped_drum_case()
    expect("válvula compresible en una zona de líquido", pumped,
           lambda c: c["elements"][1].update(compressible=True, xT=0.7), SpecificationError)
    expect("compresible sin xT", choked, lambda c: c["elements"][0].pop("xT"))
    expect("xT mayor que 1", choked, lambda c: c["elements"][0].update(xT=1.2))
    expect("xT nulo", choked, lambda c: c["elements"][0].update(xT=0.0))
    expect("xT sin compressible", base, lambda c: c["elements"][0].update(xT=0.7))
    expect("gamma declarada sin compressible", base, lambda c: c["elements"][0].update(specific_heat_ratio=1.3))
    expect("gamma declarada <= 1", choked, lambda c: c["elements"][0].update(specific_heat_ratio=1.0))
    expect("compressible no booleano", choked, lambda c: c["elements"][0].update(compressible="sí"))
    expect("compressible en una tubería", ex.vent_pipe_case(), lambda c: c["elements"][0].update(compressible=True))
    passed = identical and no_new_keys and all(c["rejected"] for c in cases)
    return {"name": "default_behaviour_unchanged_and_rejections", "passed": bool(passed),
            "reference": "compressible: false explícito da la misma corrida que sin el campo (serie, auditoría y "
                         "supuestos idénticos, sin claves nuevas); campos compresibles fuera de dominio rechazados",
            "identical_to_default": identical, "no_new_output_keys": no_new_keys, "cases": cases}


def run_checks():
    checks = [check_iec_example(), check_law_limits(), check_gamma_if97(), check_choked_vent(),
              check_choked_independent_of_downstream(), check_small_x_network(), check_series_with_junction(),
              check_methods_and_refinement(), check_default_unchanged_and_rejections()]
    return {"schema_version": "dynamic-pressure-network-v2-compressible-verification/v1",
            "success": all(c["passed"] for c in checks),
            "data_kind": "synthetic_theoretical_verification",
            "comparison_with_external_simulator_executed": False,
            "experimental_validation": False,
            "published_reproduction": False,
            "checks": checks}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    try:
        from dynamic_calibration_cli import _write_json, guard_outputs
        if args.out:
            guard_outputs([args.out], [], overwrite=args.overwrite)
        report = run_checks()
        if args.out:
            _write_json(args.out, report, overwrite=args.overwrite)
        print(json.dumps({"success": report["success"],
                          "checks": {c["name"]: c["passed"] for c in report["checks"]}},
                         ensure_ascii=False, indent=2, allow_nan=False))
        return 0 if report["success"] else 1
    except (ValueError, OSError, ImportError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
