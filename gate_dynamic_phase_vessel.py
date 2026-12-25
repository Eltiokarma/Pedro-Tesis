"""Evidencia de aceptación del recipiente con cambio de fase (dynamic-phase-vessel/v1).

Referencias independientes del integrador y del solver de estado: identidades
IAPWS-IF97 sobre la línea de saturación, formas cerradas del balance de
energía a volumen específico fijo (tiempos de secado, llenado y condensación),
equilibrio por bisección en presión con la API pública de `steam_tables`,
venteo adiabático integrado con la temperatura como variable independiente y
las ecuaciones (V_w, p) del modelo simple de Åström y Bell (2000).
Verificación teórica sintética; no hay validación experimental ni otro
simulador ejecutado.
"""
from __future__ import annotations

import argparse
import copy
import json
import sys

import dynamic_phase_vessel_examples as ex
from dynamic_phase_vessel import simulate_phase_vessel, validate_phase_vessel, vessel_state

CONSERVATION = 1e-10


def _conserved(result):
    return max(result["audit"]["max_relative_residual"].values()) < CONSERVATION


def _record(result, case):
    return {"summary": result["summary"], "audit": result["audit"], "events": result["events"],
            "diagnostics": result["diagnostics"], "configuration_sha256": result["metadata"]["config_sha256"],
            "solver_settings": case["simulation"]}


def check_property_identities():
    rows = ex.property_identities()
    worst = {key: max(r[key] for r in rows) for key in rows[0] if key != "temperature_K"}
    limits = {"enthalpy_identity_liquid": 1e-14, "enthalpy_identity_vapor": 1e-14, "gibbs_equality": 1e-5,
              "clapeyron": 2e-4, "tsat_psat_roundtrip_K": 1e-9}
    passed = all(worst[k] < limits[k] for k in limits)
    return {"name": "if97_saturation_identities", "passed": bool(passed),
            "reference": "h = u + p v en cada fase; igualdad de g = h - T s entre fases; Clapeyron dp_sat/dT = "
                         "h_fg/(T v_fg) con la Ec. (30) derivada por diferencias centrales; T_sat(p_sat(T)) = T",
            "note": "Gibbs y Clapeyron miden la consistencia propia de IF97 entre la región 4 y las regiones 1 y 2 "
                    "(no son exactas en la formulación industrial); el modelo no usa Clapeyron, solo propiedades "
                    "directas, así que no afecta a la conservación",
            "tolerances": limits, "worst": worst, "rows": rows}


def _closed_case(case, boundary, name):
    result = simulate_phase_vessel(case)
    reference = ex.boundary_time_reference(case, boundary)
    phase = result["audit"]["phase_changes"]
    event = phase[0] if phase else None
    errors = {}
    if event:
        errors = {"event_time_relative": abs(event["time_s"] - reference["time_s"]) / reference["time_s"],
                  "event_pressure_relative": abs(event["pressure_Pa"] - reference["pressure_Pa"])
                  / reference["pressure_Pa"],
                  "event_temperature_K": abs(event["temperature_K"] - reference["temperature_K"])}
    rows = [s for s in result["series"] if s["regime"] == "two_phase"]
    references = ex.closed_vessel_reference(case, [s["time_s"] for s in rows])
    errors["trajectory_pressure_relative"] = max(abs(s["pressure_Pa"] - r["pressure_Pa"]) / r["pressure_Pa"]
                                                 for s, r in zip(rows, references))
    errors["trajectory_quality"] = max(abs(s["quality"] - r["quality"]) for s, r in zip(rows, references))
    expected_event = {"vapor": "dryout", "liquid": "vapor_disappears"}[boundary]
    if case["inputs"]["heat_W"] < 0:
        expected_event = "condensation_starts"
    passed = (event is not None and event["event"] == expected_event and max(errors.values()) < 1e-10
              and _conserved(result))
    return {"name": name, "passed": bool(passed),
            "reference": "U = U0 + Q t exacta; frontera cuando v_f(T) = v o v_g(T) = v (bisección en T con "
                         "saturation_properties) y estado bifásico por bisección en p con properties_px",
            "tolerances": {"relative": 1e-10, "conservation_relative": CONSERVATION},
            "expected_event": expected_event, "reference_event": reference, "errors": errors,
            "run": _record(result, case)}


def check_heated_dryout():
    return _closed_case(ex.heated_dryout_case(), "vapor", "closed_heating_dryout_exact")


def check_heated_fill():
    return _closed_case(ex.heated_fill_case(), "liquid", "closed_heating_liquid_fill_exact")


def check_cooled_condensation():
    return _closed_case(ex.cooled_condensation_case(), "vapor", "closed_cooling_condensation_exact")


def check_drained_liquid():
    case = ex.drained_liquid_case()
    result = simulate_phase_vessel(case)
    phase = result["audit"]["phase_changes"]
    event = phase[0] if phase else None
    passed = False
    record = {}
    if event:
        row = next(s for s in result["series"] if s["time_s"] == event["time_s"] and s["regime"] == "two_phase")
        liquid = vessel_state(case["vessel"], row["mass_kg"], row["internal_energy_J"], "liquid")
        mass0 = result["series"][0]["mass_kg"]
        exact_mass = mass0 - case["inputs"]["drain_mass_flow_kg_s"] * event["time_s"]
        record = {"quality_at_event": row["quality"],
                  "pressure_jump_relative": abs(liquid["p_Pa"] - row["pressure_Pa"]) / row["pressure_Pa"],
                  "temperature_jump_K": abs(liquid["T_K"] - row["temperature_K"]),
                  "mass_vs_exact_relative": abs(row["mass_kg"] - exact_mass) / exact_mass}
        passed = (event["event"] == "vapor_appears" and abs(row["quality"]) < 1e-9
                  and record["pressure_jump_relative"] < 1e-7 and record["temperature_jump_K"] < 1e-6
                  and record["mass_vs_exact_relative"] < 1e-12 and result["summary"]["success"] and _conserved(result))
    return {"name": "liquid_drain_vapor_appears", "passed": bool(passed),
            "reference": "en el evento, el estado bifásico y el de líquido comprimido calculados desde el mismo "
                         "(M, U) coinciden (título 0, misma p y T); M(t) = M0 - m t exacta",
            "tolerances": {"quality": 1e-9, "pressure_relative": 1e-7, "temperature_K": 1e-6},
            "errors": record, "run": _record(result, case)}


def _vented_error(case):
    result = simulate_phase_vessel(case)
    rows = result["series"]
    references = ex.vented_drum_reference(case, [s["time_s"] for s in rows])
    errors = {"pressure_relative": max(abs(s["pressure_Pa"] - r["pressure_Pa"]) / r["pressure_Pa"]
                                       for s, r in zip(rows, references)),
              "liquid_volume_m3": max(abs(s["liquid_volume_m3"] - r["liquid_volume_m3"])
                                      for s, r in zip(rows, references))}
    return result, references, errors


def check_vented_drum():
    case = ex.vented_drum_case()
    result, references, errors = _vented_error(case)
    flashed_model = result["series"][0]["liquid_mass_kg"] - result["series"][-1]["liquid_mass_kg"]
    flashed_reference = references[-1]["flashed_mass_kg"]
    errors["flashed_mass_relative"] = abs(flashed_model - flashed_reference) / flashed_reference
    passed = (result["summary"]["stop_reason"] == "minimum_pressure" and max(errors.values()) < 1e-7
              and _conserved(result))
    return {"name": "adiabatic_venting_flash", "passed": bool(passed),
            "reference": "balance entálpico dU = h_g dM integrado con T como variable independiente (masas de "
                         "líquido y vapor; derivadas por diferencias centrales de IF97, Radau rtol 1e-12)",
            "tolerances": {"relative": 1e-7, "conservation_relative": CONSERVATION},
            "errors": errors,
            "flash": {"vented_mass_kg": references[-1]["vented_mass_kg"], "flashed_mass_kg_model": flashed_model,
                      "flashed_mass_kg_reference": flashed_reference,
                      "flashed_fraction_of_vented": flashed_reference / references[-1]["vented_mass_kg"],
                      "final_pressure_Pa": result["series"][-1]["pressure_Pa"]},
            "run": _record(result, case)}


def _astrom_bell_error(case):
    result = simulate_phase_vessel(case)
    rows = result["series"]
    references = ex.astrom_bell_reference(case, [s["time_s"] for s in rows])
    errors = {"pressure_relative": max(abs(s["pressure_Pa"] - r["pressure_Pa"]) / r["pressure_Pa"]
                                       for s, r in zip(rows, references)),
              "water_volume_m3": max(abs(s["liquid_volume_m3"] - r["liquid_volume_m3"])
                                     for s, r in zip(rows, references))}
    return result, references, errors


def check_astrom_bell():
    case = ex.astrom_bell_drum_case()
    result, references, errors = _astrom_bell_error(case)
    rows = result["series"]
    before = [s for s in rows if s["time_s"] <= case["events"][0]["time_s"]]
    drift = max(abs(s["pressure_Pa"] - rows[0]["pressure_Pa"]) / rows[0]["pressure_Pa"] for s in before)
    slope = ex.astrom_bell_initial_slope(case)
    after = [s for s in rows if s["time_s"] > case["events"][0]["time_s"]][0]
    secant = (after["pressure_Pa"] - before[-1]["pressure_Pa"]) / (after["time_s"] - before[-1]["time_s"])
    passed = (result["summary"]["success"] and errors["pressure_relative"] < 1e-8 and errors["water_volume_m3"] < 1e-6
              and drift < 1e-12 and secant < 0 and abs(secant - slope["dp_dt_Pa_s"]) / abs(slope["dp_dt_Pa_s"]) < 0.05
              and _conserved(result))
    return {"name": "astrom_bell_drum_balances", "passed": bool(passed),
            "classification": case["provenance"]["classification"],
            "reference": "ecuaciones (V_w, p) del modelo simple de Åström y Bell (2000) con coeficientes e_ij de "
                         "IF97 por diferencias centrales, Radau rtol 1e-11; régimen estacionario por balance",
            "tolerances": {"pressure_relative": 1e-8, "water_volume_m3": 1e-6, "steady_drift_relative": 1e-12,
                           "initial_slope_relative": 0.05},
            "errors": errors, "steady_drift_relative": drift,
            "initial_slope": {"reference_dp_dt_Pa_s": slope["dp_dt_Pa_s"],
                              "reference_dVw_dt_m3_s": slope["dVw_dt_m3_s"], "model_secant_dp_dt_Pa_s": secant},
            "pressure_drop_Pa": rows[0]["pressure_Pa"] - rows[-1]["pressure_Pa"],
            "provenance": case["provenance"], "run": _record(result, case)}


def check_invalid_specifications():
    base = ex.astrom_bell_drum_case()
    cases = []

    def expect(label, mutate):
        case = copy.deepcopy(base)
        mutate(case)
        try:
            validate_phase_vessel(case)
            cases.append({"case": label, "rejected": False})
        except ValueError as exc:
            cases.append({"case": label, "rejected": True, "message": str(exc)})

    expect("alimentación no subenfriada", lambda c: c["inputs"].update(feed_pressure_Pa=1e6))
    expect("líquido inicial fuera de la región 1",
           lambda c: c.update(initial={"regime": "liquid", "pressure_Pa": 1e5, "temperature_K": 450.0}))
    expect("vapor inicial fuera de la región 2",
           lambda c: c.update(initial={"regime": "vapor", "pressure_Pa": 5e6, "temperature_K": 450.0}))
    expect("recipiente sin espacio de vapor declarado bifásico",
           lambda c: c["initial"].update(liquid_volume_m3=c["vessel"]["volume_m3"]))
    expect("campo desconocido", lambda c: c["vessel"].update(swell=True))
    expect("saturación sobre la región 3", lambda c: c["initial"].update(pressure_Pa=17e6))
    passed = all(c["rejected"] for c in cases)
    return {"name": "invalid_specifications_rejected", "passed": bool(passed), "cases": cases}


def check_methods_and_refinement():
    rows = []
    for label, base, measure in (("vented_drum", ex.vented_drum_case(), lambda c: _vented_error(c)),
                                 ("astrom_bell", ex.astrom_bell_drum_case(), lambda c: _astrom_bell_error(c))):
        runs = []
        for name, settings in (("BDF", {"rtol": 1e-6}), ("Radau", {"rtol": 1e-6, "method": "Radau"}),
                               ("refined", {"rtol": 1e-10})):
            case = ex.with_settings(base, **settings)
            result, _, errors = measure(case)
            runs.append({"method": name, "error": errors["pressure_relative"], "conservation_ok": _conserved(result),
                         "stop_reason": result["summary"]["stop_reason"], **_record(result, case)})
        reduction = runs[2]["error"] < max(1e-9, runs[0]["error"] / 5)
        rows.append({"case": label, "runs": runs, "refinement_ok": bool(reduction)})
    passed = all(r["refinement_ok"] and all(x["error"] < 1e-4 and x["conservation_ok"] for x in r["runs"])
                 for r in rows)
    return {"name": "bdf_radau_and_refinement", "passed": bool(passed),
            "reference": "mismas referencias independientes; BDF y Radau con rtol 1e-6 frente a BDF rtol 1e-10",
            "tolerances": {"each_method_error": 1e-4, "refinement_reduction": 5.0, "refinement_floor": 1e-9},
            "cases": rows}


def run_checks():
    checks = [check_property_identities(), check_heated_dryout(), check_heated_fill(), check_cooled_condensation(),
              check_drained_liquid(), check_vented_drum(), check_astrom_bell(), check_invalid_specifications(),
              check_methods_and_refinement()]
    return {"schema_version": "dynamic-phase-vessel-verification/v1",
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
