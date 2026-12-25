"""Evidencia del intercambiador de dos corrientes contra su solución continua por Laplace.

Verifica ``dynamic_heat_exchanger.simulate_heat_exchanger`` sin modificarlo en tres
casos gas-gas dominados por la pared (contracorriente equilibrado con escalón
caliente, contracorriente desequilibrado con escalón frío y cocorriente):
autoconsistencia de la referencia (Talbot frente a Euler, estacionario cerrado,
salto inicial del límite de Romie), convergencia espacial de ambas salidas con
orden observado y Richardson, independencia del integrador temporal, sistema
semidiscreto exacto, conservación, energía intercambiada y cercanía al límite
de Romie (fluidos sin inventario). Datos sintéticos de verificación teórica.
"""
from __future__ import annotations

import argparse
import json
import math
import sys

import numpy as np
import scipy
from scipy.integrate import trapezoid

from dynamic_heat_exchanger import simulate_heat_exchanger
from dynamic_heat_exchanger_examples import matrix_reference
from dynamic_heat_exchanger_two_stream import (CASE_SPECS, SOURCES, copy_case, dimensionless_groups,
                                               dimensionless_outlets, initial_jumps_romie, outlet_reference,
                                               steady_outlets, two_stream_case)

MESHES = (16, 32, 64, 128)
FIXED_MESH = 32
OUTLETS = ("theta_hot_outlet", "theta_cold_outlet")
TOL = {"talbot_euler_theta": 1e-6, "talbot_euler_energy_relative": 1e-8, "steady_closed_form": 1e-9,
       "romie_initial_jump": 1e-5, "fluid_inventory_gap": 1e-4,
       "last_order_min": .9, "last_order_max": 1.1, "finest_max": 5e-3, "richardson_max": 1e-4,
       "bdf_radau_K": 2e-4, "refined_spatial_change_relative": .01, "semidiscrete_K": 2e-4,
       "energy_relative": 1e-9, "exchanged_energy_N128_relative": 5e-3,
       "exchanged_energy_richardson_relative": 1e-4, "romie_limit_richardson_max": 2e-4}
ROMIE_JUMP_TIME_S = 1e-4


def _evidence(result):
    return {"configuration_sha256": result["metadata"]["config_sha256"], "cells": result["configuration"]["cells"],
            "summary": result["summary"], "audit": result["audit"],
            "solver_settings": result["configuration"]["simulation"]}


def _profiles(result):
    return np.asarray([row["hot_temperature_K"] + row["cold_temperature_K"] + row["wall_temperature_K"]
                       for row in result["series"]])


def _orders(errors):
    return [math.log(a / b, 2) if a > 0 and b > 0 else 0. for a, b in zip(errors, errors[1:])]


def _l1(out, ref, key):
    """Integral en t/t_w de |theta_N - theta| en t > 0 (t = 0 es el estado inicial común)."""
    return float(trapezoid(np.abs(out[key][1:] - ref[key]), x=out["time_over_wall_constant"][1:]))


def _max(out, ref, key):
    return float(np.max(np.abs(out[key][1:] - ref[key])))


def run_checks():
    checks, runs, refs, romie, outs = [], {}, {}, {}, {}
    for name in CASE_SPECS:
        for n in MESHES:
            runs[name, n] = simulate_heat_exchanger(two_stream_case(name, n))
            outs[name, n] = dimensionless_outlets(runs[name, n])
        times = outs[name, MESHES[0]]["time_s"]
        for n in MESHES[1:]:
            if not np.array_equal(times, outs[name, n]["time_s"]):
                raise ValueError("Las mallas no comparten los tiempos de muestreo.")
        case = runs[name, MESHES[0]]["configuration"]
        refs[name] = outlet_reference(case, times[1:])
        romie[name] = outlet_reference(case, times[1:], romie_limit=True)

    # 1. Autoconsistencia de la referencia continua (sin producción).
    for name in CASE_SPECS:
        case = runs[name, MESHES[0]]["configuration"]
        times = outs[name, MESHES[0]]["time_s"][1:]
        euler = outlet_reference(case, times, method="euler")
        ref = refs[name]
        talbot_euler = max(float(np.max(np.abs(ref[k] - euler[k]))) for k in OUTLETS)
        energy_scale = float(np.max(np.abs(ref["external_energy_J_per_K"])))
        talbot_euler_energy = float(np.max(np.abs(ref["external_energy_J_per_K"] - euler["external_energy_J_per_K"]))) / energy_scale
        late = outlet_reference(case, np.array([50. * dimensionless_groups(case)["wall_time_constant_s"]]))
        steady = steady_outlets(case)
        steady_error = max(abs(float(late[k][0]) - steady[k]) for k in OUTLETS)
        jump_ref = outlet_reference(case, np.array([ROMIE_JUMP_TIME_S]), romie_limit=True)
        jumps = initial_jumps_romie(case)
        jump_error = max(abs(float(jump_ref[k][0]) - jumps[k]) for k in OUTLETS)
        gap = max(float(np.max(np.abs(ref[k] - romie[name][k]))) for k in OUTLETS)
        passed = (talbot_euler < TOL["talbot_euler_theta"] and talbot_euler_energy < TOL["talbot_euler_energy_relative"]
                  and steady_error < TOL["steady_closed_form"] and jump_error < TOL["romie_initial_jump"]
                  and gap < TOL["fluid_inventory_gap"])
        checks.append({
            "name": f"reference_consistency_{name}", "passed": bool(passed),
            "reference": "transformada de Laplace del continuo (pared eliminada, modos anclados), sin código de producción",
            "talbot_vs_euler_max_theta": talbot_euler, "talbot_vs_euler_energy_relative": talbot_euler_energy,
            "steady_closed_form": steady, "laplace_at_50_wall_constants": {k: float(late[k][0]) for k in OUTLETS},
            "steady_max_error": steady_error,
            "romie_initial_jump_expected": jumps, "romie_laplace_at_t_s": ROMIE_JUMP_TIME_S,
            "romie_initial_jump_max_error": jump_error,
            "fluid_inventory_effect_max_theta": gap,
            "fluid_inventory_effect_meaning": "max |theta(C_f > 0) - theta(C_f = 0)| en la malla de muestreo (t >= 2,5 s)",
            "tolerances": {k: TOL[k] for k in ("talbot_euler_theta", "talbot_euler_energy_relative",
                                               "steady_closed_form", "romie_initial_jump", "fluid_inventory_gap")}})

    # 2. Convergencia espacial y Richardson (ambas salidas).
    for name in CASE_SPECS:
        ref = refs[name]
        l1 = {k: [_l1(outs[name, n], ref, k) for n in MESHES] for k in OUTLETS}
        mx = {k: [_max(outs[name, n], ref, k) for n in MESHES] for k in OUTLETS}
        orders = {k: _orders(l1[k]) for k in OUTLETS}
        richardson = {}
        for k in OUTLETS:
            pairs = []
            for coarse, fine in zip(MESHES, MESHES[1:]):
                extrapolated = 2 * outs[name, fine][k][1:] - outs[name, coarse][k][1:]
                pairs.append(float(np.max(np.abs(extrapolated - ref[k]))))
            richardson[k] = {"by_pair_max": dict(zip([f"{a}/{b}" for a, b in zip(MESHES, MESHES[1:])], pairs)),
                             "observed_orders": _orders(pairs)}
        case = runs[name, MESHES[0]]["configuration"]
        steady = steady_outlets(case)
        final = {k: {"N128": float(outs[name, 128][k][-1]),
                     "richardson_64_128": float(2 * outs[name, 128][k][-1] - outs[name, 64][k][-1]),
                     "closed_form": steady[k]} for k in OUTLETS}
        monotone = all(a > b for k in OUTLETS for e in (l1[k], mx[k]) for a, b in zip(e, e[1:]))
        last_orders_ok = all(TOL["last_order_min"] <= orders[k][-1] <= TOL["last_order_max"] for k in OUTLETS)
        finest_ok = all(mx[k][-1] < TOL["finest_max"] for k in OUTLETS)
        rich_ok = all(richardson[k]["by_pair_max"]["64/128"] < TOL["richardson_max"] for k in OUTLETS)
        steady_ok = all(abs(final[k]["richardson_64_128"] - steady[k]) < TOL["richardson_max"] for k in OUTLETS)
        success = all(runs[name, n]["summary"]["success"] for n in MESHES)
        checks.append({
            "name": f"spatial_convergence_{name}",
            "passed": bool(success and monotone and last_orders_ok and finest_ok and rich_ok and steady_ok),
            "reference": "solución continua por Laplace (Talbot) con capacidad de ambos fluidos",
            "provenance": case["provenance"], "dimensionless_groups": dimensionless_groups(case),
            "norm": "L1 = integral en t/t_w de |theta_N - theta| en cada salida (t_w = C_w / W_min); máx. en t >= 2,5 s",
            "meshes": list(MESHES), "outlet_L1": l1, "outlet_max": mx, "observed_orders_L1": orders,
            "richardson_2theta_fine_minus_theta_coarse": richardson,
            "final_time_vs_effectiveness_NTU": final,
            "tolerances": {"monotone_decrease_L1_and_max": True,
                           "last_order_in": [TOL["last_order_min"], TOL["last_order_max"]],
                           "N128_max": TOL["finest_max"], "richardson_64_128_max": TOL["richardson_max"],
                           "final_richardson_vs_closed_form": TOL["richardson_max"]},
            "runs": [_evidence(runs[name, n]) for n in MESHES]})

    # 3. Integración temporal con malla fija, y sistema semidiscreto exacto.
    for name in CASE_SPECS:
        bdf = runs[name, FIXED_MESH]
        case = bdf["configuration"]
        radau = simulate_heat_exchanger(copy_case(case, method="Radau"))
        refined = simulate_heat_exchanger(copy_case(case, rtol=1e-11, atol=1e-12, max_step_s=1.))
        runs["radau", name], runs["refined", name] = radau, refined
        difference = float(np.max(np.abs(_profiles(bdf) - _profiles(radau))))
        base = {k: _l1(outs[name, FIXED_MESH], refs[name], k) for k in OUTLETS}
        fine = {k: _l1(dimensionless_outlets(refined), refs[name], k) for k in OUTLETS}
        change = max(abs(fine[k] - base[k]) / base[k] for k in OUTLETS)
        times = outs[name, FIXED_MESH]["time_s"]
        exact = matrix_reference(case, times)
        semidiscrete = float(np.max(np.abs(_profiles(bdf) - exact)))
        passed = (all(r["summary"]["success"] for r in (bdf, radau, refined)) and difference < TOL["bdf_radau_K"]
                  and change < TOL["refined_spatial_change_relative"] and semidiscrete < TOL["semidiscrete_K"])
        checks.append({"name": f"time_integration_{name}", "passed": bool(passed),
                       "reference": ("BDF frente a Radau; frente a rtol=1e-11, atol=1e-12, max_step=1 s; y "
                                     "exponencial de matriz del sistema afín de 3N estados "
                                     "(dynamic_heat_exchanger_examples.matrix_reference, sin _rates)"),
                       "cells": FIXED_MESH, "BDF_Radau_max_difference_K": difference,
                       "spatial_L1_BDF": base, "spatial_L1_refined": fine,
                       "refined_spatial_error_relative_change": change,
                       "semidiscrete_expm_max_profile_error_K": semidiscrete,
                       "tolerances": {"BDF_Radau_K": TOL["bdf_radau_K"],
                                      "refined_spatial_change_relative": TOL["refined_spatial_change_relative"],
                                      "semidiscrete_K": TOL["semidiscrete_K"]},
                       "runs": {"BDF": _evidence(bdf), "Radau": _evidence(radau), "refined": _evidence(refined)}})

    # 4. Conservación (auditoría del módulo) en todas las corridas.
    energy = max(r["audit"]["max_energy_residual_relative"] for r in runs.values())
    rate = max(r["audit"]["max_energy_rate_residual_relative"] for r in runs.values())
    checks.append({"name": "conservation", "passed": bool(energy < TOL["energy_relative"]),
                   "max_energy_residual_relative": energy, "max_energy_rate_residual_relative": rate,
                   "runs_audited": len(runs), "tolerances": {"energy_relative": TOL["energy_relative"]}})

    # 5. Energía intercambiada con el exterior frente a la transformada de su integral.
    for name in CASE_SPECS:
        case = runs[name, MESHES[0]]["configuration"]
        tw = dimensionless_groups(case)["wall_time_constant_s"]
        times = outs[name, MESHES[0]]["time_s"]
        evaluations = {}
        for label, target in (("one_wall_constant", tw), ("final", times[-1])):
            index = int(np.argmin(np.abs(times - target)))
            reference = float(refs[name]["external_energy_J_per_K"][index - 1])
            simulated = [float(outs[name, n]["external_energy_J_per_K"][index]) for n in MESHES]
            errors = [abs(s - reference) / abs(reference) for s in simulated]
            rich = 2 * simulated[-1] - simulated[-2]
            evaluations[label] = {"time_s": float(times[index]), "reference_J_per_K": reference,
                                  "simulated_J_per_K": dict(zip(map(str, MESHES), simulated)),
                                  "relative_errors": dict(zip(map(str, MESHES), errors)),
                                  "richardson_relative_error": abs(rich - reference) / abs(reference)}
        passed = all(e["relative_errors"]["128"] < TOL["exchanged_energy_N128_relative"]
                     and e["richardson_relative_error"] < TOL["exchanged_energy_richardson_relative"]
                     for e in evaluations.values())
        checks.append({"name": f"exchanged_energy_{name}", "passed": bool(passed),
                       "reference": "Talbot de [W_h (T_h,in - T_h,out) + W_c (T_c,in - T_c,out)](s) / s",
                       "simulated_quantity": "cumulative_external_energy_J / amplitud del escalón",
                       "evaluations": evaluations,
                       "tolerances": {"N128_relative": TOL["exchanged_energy_N128_relative"],
                                      "richardson_relative": TOL["exchanged_energy_richardson_relative"]}})

    # 6. Límite de Romie: la extrapolación de producción frente a fluidos sin inventario.
    values = {}
    for name in CASE_SPECS:
        values[name] = {k: float(np.max(np.abs(2 * outs[name, 128][k][1:] - outs[name, 64][k][1:] - romie[name][k])))
                        for k in OUTLETS}
    checks.append({"name": "romie_limit_formulation",
                   "passed": bool(all(v < TOL["romie_limit_richardson_max"] for d in values.values() for v in d.values())),
                   "reference": "Laplace con C_h = C_c = 0 (formulación de Romie 1984, descripción transcrita)",
                   "richardson_64_128_max_vs_romie": values,
                   "note": ("Producción no admite fluidos sin inventario; con C_f/C_w = 1e-4 la diferencia "
                            "entre ambos continuos (check 1) queda por debajo de 6e-5."),
                   "tolerances": {"richardson_max": TOL["romie_limit_richardson_max"]}})

    return {"schema_version": "dynamic-heat-exchanger-two-stream-verification/v1",
            "success": all(c["passed"] for c in checks),
            "data_kind": "synthetic_theoretical_verification", "classification": "analytical_limit",
            "comparison_with_external_simulator_executed": False,
            "complete_published_exchanger_case_reproduced": False,
            "published_tabulated_values_checked": False,
            "published_formulation": SOURCES[0],
            "why_not_published_reproduction": (
                "Las ecuaciones, la inicialización uniforme y el escalón de una entrada son los de la formulación "
                "publicada, pero no se pudo leer la fuente primaria (red restringida): los parámetros numéricos son "
                "propios y no hay valores tabulados publicados contra los que comparar."),
            "numpy_version": np.__version__, "scipy_version": scipy.__version__, "checks": checks}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    try:
        from dynamic_calibration_cli import _write_json, guard_outputs
        if args.out: guard_outputs([args.out], [], overwrite=args.overwrite)
        report = run_checks()
        if args.out: _write_json(args.out, report, overwrite=args.overwrite)
        print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
        return 0 if report["success"] else 1
    except (ValueError, OSError, ImportError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
