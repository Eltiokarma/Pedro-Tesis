"""Evidencia de aceptación de la red de presiones con recipientes bifásicos (dynamic-pressure-network/v2).

Referencias independientes del integrador y del solver algebraico de
producción: venteo adiabático del domo por una tubería lineal o una válvula Kv
integrado con la temperatura como variable independiente y el tiempo por
cuadratura; el recipiente aislado de C5b con los mismos caudales impuestos;
el estado estacionario de un domo alimentado por bomba y venteado por válvula
(dos ecuaciones algebraicas); leyes de elemento recalculadas desde la salida;
continuidad en un cambio de fase dentro de la red. Verificación teórica
sintética; no hay validación experimental ni otro simulador ejecutado.
"""
from __future__ import annotations

import argparse
import copy
import json
import sys

import dynamic_phase_network_examples as ex
import dynamic_phase_vessel_examples as pvx
import steam_tables as st
from dynamic_phase_network import SpecificationError, simulate_phase_network, validate_phase_network
from dynamic_phase_vessel import simulate_phase_vessel, vessel_state

CONSERVATION = 1e-10
JUNCTION_BALANCE = 1e-12
ELEMENT_LAW = 1e-10


def _conserved(result):
    return max(result["audit"]["max_relative_residual"].values()) < CONSERVATION


def _record(result, case):
    audit = {k: v for k, v in result["audit"].items() if k != "initializations"}
    return {"summary": result["summary"], "audit": audit, "events": result["events"],
            "diagnostics": result["diagnostics"], "initializations": result["audit"]["initializations"],
            "configuration_sha256": result["metadata"]["config_sha256"], "solver_settings": case["simulation"]}


def _law_residual(result):
    case = result["configuration"]
    return max(max(ex.element_law_residuals(case, row).values()) for row in result["series"])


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


def _vent_check(case, name, law):
    result, references, errors = _vent_errors(case)
    extra = {}
    stop_ok = result["summary"]["success"]
    if result["summary"]["stop_reason"] == "drum.minimum_pressure":
        floor = case["vessels"][0]["min_pressure_Pa"]
        reference_time = ex.vent_time_at_pressure(case, floor)
        extra = {"stop_time_s": result["summary"]["final_time_s"], "reference_stop_time_s": reference_time}
        errors["stop_time_relative"] = abs(result["summary"]["final_time_s"] - reference_time) / reference_time
        stop_ok = True
    vented = result["series"][0]["vessels"]["drum"]["mass_kg"] - result["series"][-1]["vessels"]["drum"]["mass_kg"]
    flashed = references[0]["liquid_mass_kg"] - references[-1]["liquid_mass_kg"]
    passed = stop_ok and max(errors.values()) < 1e-7 and _conserved(result)
    return {"name": name, "passed": bool(passed), "classification": case["provenance"]["classification"],
            "reference": "dU = h_g dM integrado con T como variable independiente (Radau rtol 1e-12, derivadas de "
                         "IF97 por diferencias centrales); tiempo por cuadratura dt = -dM/w(T) con " + law,
            "tolerances": {"relative": 1e-7, "liquid_volume_m3": 1e-7, "conservation_relative": CONSERVATION},
            "errors": errors, **extra,
            "trajectory": {"initial_pressure_Pa": result["series"][0]["vessels"]["drum"]["pressure_Pa"],
                           "final_pressure_Pa": result["series"][-1]["vessels"]["drum"]["pressure_Pa"],
                           "initial_mass_flow_kg_s": references[0]["mass_flow_kg_s"],
                           "vented_mass_kg": vented, "flashed_liquid_kg_reference": flashed,
                           "max_vapor_pressure_drop_ratio": result["audit"]["max_vapor_pressure_drop_ratio"]},
            "run": _record(result, case)}


def check_vent_pipe():
    return _vent_check(ex.vent_pipe_case(), "dome_vent_linear_pipe_quasi_analytic",
                       "la tubería lineal w = (p - p_h)/(g r)")


def check_vent_valve():
    return _vent_check(ex.vent_valve_case(), "dome_vent_kv_valve_quasi_analytic",
                       "la definición de Kv, w = (Kv a/3600) sqrt(1000 rho_g dp/1e5)")


def check_isolated_match():
    rows = []
    for base in (pvx.astrom_bell_drum_case(), pvx.vented_drum_case()):
        network = ex.from_phase_vessel(base)
        alone = simulate_phase_vessel(base)
        coupled = simulate_phase_network(network)
        a, b = alone["series"], coupled["series"]
        same_times = [s["time_s"] for s in a] == [s["time_s"] for s in b]
        errors = {"pressure_relative": max(abs(x["pressure_Pa"] - y["vessels"]["drum"]["pressure_Pa"])
                                           / x["pressure_Pa"] for x, y in zip(a, b)),
                  "liquid_volume_m3": max(abs(x["liquid_volume_m3"] - y["vessels"]["drum"]["liquid_volume_m3"])
                                          for x, y in zip(a, b)),
                  "mass_relative": max(abs(x["mass_kg"] - y["vessels"]["drum"]["mass_kg"]) / x["mass_kg"]
                                       for x, y in zip(a, b))}
        stop = alone["summary"]["stop_reason"]
        same_stop = coupled["summary"]["stop_reason"] in (stop, "drum." + stop)
        rows.append({"case": base["case_id"], "same_sample_times": same_times, "same_stop_reason": same_stop,
                     "stop_reason_vessel": stop, "stop_reason_network": coupled["summary"]["stop_reason"],
                     "errors": errors, "conservation_ok": _conserved(coupled),
                     "passed": bool(same_times and same_stop and errors["pressure_relative"] < 1e-8
                                    and errors["liquid_volume_m3"] < 1e-7 and errors["mass_relative"] < 1e-9
                                    and _conserved(coupled)),
                     "run": _record(coupled, network)})
    return {"name": "isolated_vessel_match_imposed_flows", "passed": all(r["passed"] for r in rows),
            "reference": "dynamic-phase-vessel/v1 (C5b) con los mismos caudales, calor y eventos; la red los impone "
                         "con fuentes de caudal desde y hacia fronteras",
            "tolerances": {"pressure_relative": 1e-8, "liquid_volume_m3": 1e-7, "mass_relative": 1e-9},
            "cases": rows}


def check_pumped_steady_state():
    case = ex.pumped_drum_case()
    reference = ex.pumped_steady_state(case)
    result = simulate_phase_network(case)
    rows = result["series"]
    step = case["events"][0]["time_s"]
    before = [s for s in rows if s["time_s"] < step]
    drift = {"pressure_relative": max(abs(s["vessels"]["drum"]["pressure_Pa"] - reference["pressure_Pa"])
                                      / reference["pressure_Pa"] for s in before),
             "liquid_volume_m3": max(abs(s["vessels"]["drum"]["liquid_volume_m3"] - reference["liquid_volume_m3"])
                                     for s in before),
             "feed_flow_relative": max(abs(s["elements"]["feed_pump"]["mass_flow_kg_s"] - reference["feed_flow_kg_s"])
                                       / reference["feed_flow_kg_s"] for s in before),
             "steam_flow_relative": max(abs(s["elements"]["steam_valve"]["mass_flow_kg_s"]
                                            - reference["steam_flow_kg_s"]) / reference["steam_flow_kg_s"]
                                        for s in before)}
    final = rows[-1]
    response = {"pressure_rise_Pa": final["vessels"]["drum"]["pressure_Pa"] - reference["pressure_Pa"],
                "feed_flow_change_kg_s": final["elements"]["feed_pump"]["mass_flow_kg_s"] - reference["feed_flow_kg_s"],
                "steam_flow_change_kg_s": final["elements"]["steam_valve"]["mass_flow_kg_s"]
                - reference["steam_flow_kg_s"]}
    law = _law_residual(result)
    passed = (result["summary"]["success"] and max(drift.values()) < 1e-10 and response["pressure_rise_Pa"] > 0
              and response["feed_flow_change_kg_s"] < 0 and response["steam_flow_change_kg_s"] > 0
              and law < ELEMENT_LAW and _conserved(result))
    return {"name": "pumped_drum_steady_state", "passed": bool(passed),
            "classification": case["provenance"]["classification"],
            "reference": "Q = w_s(p)(h_g(p) - h_alim) y w_bomba(p, nivel) = w_s(p) resueltas con brentq (Kv por su "
                         "definición, curva de bomba en serie con la válvula, presión de fondo con la columna de vapor "
                         "y líquido); después de un escalón de calor la presión sube, la bomba entrega menos y la "
                         "válvula ventea más",
            "tolerances": {"steady_drift": 1e-10, "element_law_relative": ELEMENT_LAW,
                           "conservation_relative": CONSERVATION},
            "steady_state_reference": reference, "drift_before_step": drift, "response_after_step": response,
            "max_element_law_residual": law, "run": _record(result, case)}


def _density_consistency(result):
    """Each element's density equals its donor's (vessel port, junction mix or boundary by IF97)."""
    case = result["configuration"]
    boundary = {}
    for b in case["boundaries"]:
        props = st.properties_pT(b["pressure_Pa"] / 1e6, b["temperature_K"])
        boundary[b["id"]] = 1.0 / props["v_m3_kg"]
    worst = 0.0
    for row in result["series"]:
        for element_id, item in row["elements"].items():
            donor = item["donor"]
            if donor in boundary:
                expected = boundary[donor]
            elif donor in row["junctions"]:
                expected = row["junctions"][donor]["density_kg_m3"]
            else:
                vessel, port = donor.split(".")
                expected = row["vessels"][vessel][f"{port}_density_kg_m3"]
            worst = max(worst, abs(item["density_kg_m3"] - expected) / expected)
    return worst


def check_flash_tank():
    case = ex.flash_tank_case()
    result = simulate_phase_network(case)
    law = _law_residual(result)
    density = _density_consistency(result)
    first, last = result["series"][0], result["series"][-1]
    passed = (result["summary"]["success"] and _conserved(result)
              and result["audit"]["max_junction_imbalance_relative"] < JUNCTION_BALANCE and law < ELEMENT_LAW
              and density < 1e-12 and all(v["regime"] == "two_phase" for v in last["vessels"].values()))
    return {"name": "flash_tank_two_vessel_network", "passed": bool(passed),
            "reference": "libro mayor global de masa y energía (recipientes, fronteras y calor); leyes de elemento "
                         "recalculadas desde presiones, densidades y caudales informados; densidad de cada elemento "
                         "igual a la de su nodo donante (puerto, mezcla de unión o IF97 en la frontera)",
            "tolerances": {"conservation_relative": CONSERVATION, "junction_balance_relative": JUNCTION_BALANCE,
                           "element_law_relative": ELEMENT_LAW, "density_relative": 1e-12},
            "max_relative_residual": result["audit"]["max_relative_residual"], "max_element_law_residual": law,
            "max_density_mismatch_relative": density,
            "flash": {"blowdown_kg_s_initial": first["elements"]["blowdown"]["mass_flow_kg_s"],
                      "flash_vent_kg_s_initial": first["elements"]["flash_vent"]["mass_flow_kg_s"],
                      "flash_pressure_Pa_final": last["vessels"]["flash"]["pressure_Pa"],
                      "drum_pressure_Pa_final": last["vessels"]["drum"]["pressure_Pa"]},
            "run": _record(result, case)}


def check_pump_fill():
    case = ex.pump_fill_case()
    result = simulate_phase_network(case)
    phase = result["audit"]["phase_changes"]
    event = phase[0] if phase else None
    record = {}
    passed = False
    if event:
        row = next(s for s in result["series"] if s["time_s"] == event["time_s"])
        vessel = result["configuration"]["vessels"][0]
        state = row["vessels"]["drum"]
        two_phase = vessel_state(vessel, state["mass_kg"], state["internal_energy_J"], "two_phase")
        last = result["series"][-1]
        pump = last["elements"]["feed_pump"]
        record = {"event_time_s": event["time_s"], "quality_at_event": two_phase["x"],
                  "pressure_jump_relative": abs(two_phase["p_Pa"] - state["pressure_Pa"]) / state["pressure_Pa"],
                  "temperature_jump_K": abs(two_phase["T_K"] - state["temperature_K"]),
                  "final_pressure_Pa": last["vessels"]["drum"]["pressure_Pa"],
                  "final_pump_flow_kg_s": pump["mass_flow_kg_s"], "final_pump_head_m": pump["pump_head_m"],
                  "shutoff_head_m": case["elements"][0]["shutoff_head_m"]}
        passed = (event["event"] == "vapor_disappears" and abs(two_phase["x"]) < 1e-9
                  and record["pressure_jump_relative"] < 1e-7 and record["temperature_jump_K"] < 1e-6
                  and result["summary"]["stop_reason"] == "drum.maximum_pressure"
                  and pump["mass_flow_kg_s"] > 0 and pump["pump_head_m"] < record["shutoff_head_m"]
                  and _law_residual(result) < ELEMENT_LAW and _conserved(result))
    return {"name": "pump_fill_vapor_disappears_in_network", "passed": bool(passed),
            "reference": "en el evento, el estado bifásico y el de líquido comprimido desde el mismo (M, U) "
                         "coinciden; parada terminal en la presión máxima declarada con la bomba aún bajo su cierre",
            "tolerances": {"quality": 1e-9, "pressure_relative": 1e-7, "temperature_K": 1e-6},
            "errors": record, "run": _record(result, case)}


def check_methods_and_refinement():
    rows = []
    for label, base in (("vent_pipe", ex.vent_pipe_case()), ("vent_valve", ex.vent_valve_case())):
        runs = []
        for name, settings in (("BDF", {"rtol": 1e-6}), ("Radau", {"rtol": 1e-6, "method": "Radau"}),
                               ("refined", {"rtol": 1e-10})):
            case = ex.with_settings(base, **settings)
            result, _, errors = _vent_errors(case)
            runs.append({"method": name, "error": errors["pressure_relative"], "conservation_ok": _conserved(result),
                         "stop_reason": result["summary"]["stop_reason"], **_record(result, case)})
        reduction = runs[2]["error"] < max(1e-9, runs[0]["error"] / 5)
        rows.append({"case": label, "runs": runs, "refinement_ok": bool(reduction)})
    passed = all(r["refinement_ok"] and all(x["error"] < 1e-4 and x["conservation_ok"] for x in r["runs"])
                 for r in rows)
    return {"name": "bdf_radau_and_refinement", "passed": bool(passed),
            "reference": "misma referencia cuasi-analítica; BDF y Radau con rtol 1e-6 frente a BDF rtol 1e-10",
            "tolerances": {"each_method_error": 1e-4, "refinement_reduction": 5.0, "refinement_floor": 1e-9},
            "cases": rows}


def check_incompatible_specifications():
    cases = []

    def expect(label, base, mutate, kind=SpecificationError):
        case = copy.deepcopy(base)
        mutate(case)
        try:
            validate_phase_network(case)
            cases.append({"case": label, "rejected": False})
        except kind as exc:
            cases.append({"case": label, "rejected": True, "error": type(exc).__name__, "message": str(exc)})
        except ValueError as exc:
            cases.append({"case": label, "rejected": False, "error": type(exc).__name__, "message": str(exc)})

    pumped = ex.pumped_drum_case()
    expect("domo (vapor) unido a una frontera de líquido", pumped,
           lambda c: c["elements"].append(ex._valve("bad", "drum.top", "feedwater", 1.0)))
    expect("bomba en una zona de vapor", pumped,
           lambda c: c["elements"].append(ex._pump("bad", "drum.top", "header", 100.0, 1e6)))
    expect("caudales impuestos sin salida en una unión (sobredeterminado)", pumped,
           lambda c: (c["junctions"].append({"id": "dead_end", "elevation_m": 0.0}),
                      c["elements"].append(ex._flow("bad", "feedwater", "dead_end", 1.0))))
    expect("unión sin referencia de presión (subdeterminado)", pumped,
           lambda c: (c["junctions"].extend([{"id": "j1", "elevation_m": 0.0}, {"id": "j2", "elevation_m": 0.0}]),
                      c["elements"].append(ex._pipe("bad", "j1", "j2", r=1.0))))
    expect("unión suelta, sin elementos", pumped, lambda c: c["junctions"].append({"id": "loose", "elevation_m": 0.0}))
    expect("válvula cerrada por evento que deja un caudal impuesto sin salida", pumped,
           lambda c: (c["junctions"].append({"id": "j1", "elevation_m": 0.0}),
                      c["elements"].extend([ex._flow("bad", "feedwater", "j1", 1.0),
                                            ex._valve("bad_valve", "j1", "drum.bottom", 10.0)]),
                      c["events"].append({"time_s": 600.0,
                                          "changes": {"elements": {"bad_valve": {"opening": 0.0}}}})))
    expect("frontera de vapor declarada con (p, T) de líquido", pumped,
           lambda c: c["boundaries"][1].update(temperature_K=450.0), ValueError)
    expect("esquema v1 en el simulador v2", pumped, lambda c: c.update(schema_version="dynamic-pressure-network/v1"),
           ValueError)
    expect("puerto de recipiente inexistente", pumped, lambda c: c["elements"][2].update(source="drum.side"),
           ValueError)
    expect("campo desconocido en el recipiente", pumped, lambda c: c["vessels"][0].update(swell=True), ValueError)
    passed = all(c["rejected"] for c in cases)
    return {"name": "incompatible_specifications_rejected", "passed": bool(passed), "cases": cases}


def run_checks():
    checks = [check_vent_pipe(), check_vent_valve(), check_isolated_match(), check_pumped_steady_state(),
              check_flash_tank(), check_pump_fill(), check_methods_and_refinement(),
              check_incompatible_specifications()]
    return {"schema_version": "dynamic-pressure-network-v2-verification/v1",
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
