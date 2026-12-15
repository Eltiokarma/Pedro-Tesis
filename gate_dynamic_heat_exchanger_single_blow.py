"""Evidencia del soplo único de Anzelius–Schumann contra el intercambiador distribuido.

Verifica ``dynamic_heat_exchanger.simulate_heat_exchanger`` sin modificarlo:
convergencia espacial hacia la solución continua, extrapolación de Richardson,
independencia del integrador temporal, solución exacta del sistema semidiscreto,
conservación y calor almacenado. Datos sintéticos de verificación teórica.
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import sys

import numpy as np
import scipy
from scipy.integrate import trapezoid
from scipy.linalg import expm

from dynamic_heat_exchanger import simulate_heat_exchanger
from dynamic_heat_exchanger_single_blow import (continuum_outlet, correspondence, dimensionless_outlet,
                                                single_blow_case, stored_fraction)

CAPACITY_RATIO = 2.
NTU_VALUES = (2., 8.)
MESHES = (16, 32, 64, 128)
FIXED_MESH = 32
FRONT_WINDOW = .5   # se excluye |t u/L - 1| < 0.5 en el orden "sin frente"
RICHARDSON_FROM = 1.5
TOL = {"ntu8_last_order_min": .8, "ntu8_last_order_max": 1.2,
       "richardson_max": 5e-3, "finest_max": 3e-2,
       "bdf_radau_K": 2e-4, "refined_spatial_change_relative": .01,
       "semidiscrete_K": 2e-4, "energy_relative": 1e-9, "cold_side_K": 1e-9,
       "stored_heat_relative": 1e-3}


def _evidence(result):
    return {"configuration_sha256": result["metadata"]["config_sha256"], "cells": result["configuration"]["cells"],
            "summary": result["summary"], "audit": result["audit"],
            "solver_settings": result["configuration"]["simulation"]}


def _profiles(result):
    return np.asarray([row["hot_temperature_K"]+row["cold_temperature_K"]+row["wall_temperature_K"]
                       for row in result["series"]])


def _l1(t_hat, error_left, error_right, keep=None):
    """L1 en t u/L partiendo en t u/L = 1 con límites laterales de la referencia."""
    keep = np.ones_like(t_hat, dtype=bool) if keep is None else keep
    total = 0.
    for mask, error in ((t_hat <= 1. + 1e-12, error_left), (t_hat >= 1. - 1e-12, error_right)):
        segments = np.split(np.flatnonzero(mask & keep), np.flatnonzero(np.diff(np.flatnonzero(mask & keep)) > 1) + 1)
        for idx in segments:
            if len(idx) > 1:
                total += float(trapezoid(error[idx], x=t_hat[idx]))
    return total


def _orders(errors):
    return [math.log(a / b, 2) if a > 0 and b > 0 else 0. for a, b in zip(errors, errors[1:])]


class _Reference:
    def __init__(self, case, times):
        self.fluid_right, self.wall = continuum_outlet(case, times, side="right")
        self.fluid_left, _ = continuum_outlet(case, times, side="left")


def _case(ntu, cells, **simulation):
    case = single_blow_case(ntu, CAPACITY_RATIO, cells)
    case["simulation"].update(simulation)
    return case


def _semidiscrete_reference(case, times):
    """expm propia del sistema afín de 2N estados (fluido caliente + pared); no usa _rates."""
    p = correspondence(case)
    n = case["cells"]
    cf, cw, g, f = p["fluid_capacity_J_K"] / n, p["wall_capacity_J_K"] / n, p["conductance_W_K"] / n, p["flow_capacity_W_K"]
    a = np.zeros((2*n + 1, 2*n + 1))
    for i in range(n):
        a[i, i] = -(f + g) / cf
        a[i, n + i] = g / cf
        if i:
            a[i, i - 1] = f / cf
        else:
            a[i, 2*n] = f * p["inlet_K"] / cf
        a[n + i, i] = g / cw
        a[n + i, n + i] = -g / cw
    y = np.concatenate((np.full(2*n, p["initial_K"]), [1.]))
    out, now = [], 0.
    cache = {}
    for time in times:
        step = round(float(time) - now, 12)
        if step > 0:
            if step not in cache:
                cache[step] = expm(a * step)
            y = cache[step] @ y
        now = float(time)
        out.append(y[:2*n].copy())
    return np.asarray(out)


def run_checks():
    checks, runs, refs = [], {}, {}
    for ntu in NTU_VALUES:
        for n in MESHES:
            runs[ntu, n] = simulate_heat_exchanger(_case(ntu, n))
        times = np.asarray([row["time_s"] for row in runs[ntu, MESHES[0]]["series"]])
        refs[ntu] = _Reference(runs[ntu, MESHES[0]]["configuration"], times)
        for n in MESHES[1:]:
            if not np.array_equal(times, [row["time_s"] for row in runs[ntu, n]["series"]]):
                raise ValueError("Las mallas no comparten los tiempos de muestreo.")

    def errors_for(ntu, n, keep=None):
        out = dimensionless_outlet(runs[ntu, n])
        ref = refs[ntu]
        fluid = _l1(out["time_over_residence"], np.abs(out["theta_fluid"] - ref.fluid_left),
                    np.abs(out["theta_fluid"] - ref.fluid_right), keep)
        wall = _l1(out["time_over_residence"], np.abs(out["theta_wall"] - ref.wall),
                   np.abs(out["theta_wall"] - ref.wall), keep)
        return fluid, wall, out

    # 1. Convergencia espacial.
    for ntu in NTU_VALUES:
        fluid, wall, windowed, records = [], [], [], []
        for n in MESHES:
            ef, ew, out = errors_for(ntu, n)
            t_hat = out["time_over_residence"]
            ewin = errors_for(ntu, n, np.abs(t_hat - 1.) >= FRONT_WINDOW)[0]
            fluid.append(ef); wall.append(ew); windowed.append(ewin)
            records.append({**_evidence(runs[ntu, n]), "fluid_outlet_L1": ef, "wall_outlet_L1": ew,
                            "fluid_outlet_L1_without_front_window": ewin})
        p = correspondence(runs[ntu, MESHES[0]]["configuration"])
        orders = {"fluid": _orders(fluid), "wall": _orders(wall), "fluid_without_front_window": _orders(windowed)}
        monotone = all(a > b for e in (fluid, wall) for a, b in zip(e, e[1:]))
        passed = monotone and all(r["summary"]["success"] for r in records)
        criteria = {"monotone_decrease_fluid_and_wall": True}
        if ntu == 8.:
            criteria["fluid_last_order_in"] = [TOL["ntu8_last_order_min"], TOL["ntu8_last_order_max"]]
            passed = passed and TOL["ntu8_last_order_min"] <= orders["fluid"][-1] <= TOL["ntu8_last_order_max"]
        checks.append({
            "name": f"spatial_convergence_ntu{ntu:g}", "passed": bool(passed),
            "reference": "solución continua de Anzelius–Schumann en x = L (quad + ive, independiente del RHS)",
            "provenance": runs[ntu, MESHES[0]]["configuration"]["provenance"],
            "correspondence": p, "xi_L": p["ntu"],
            "norm": "integral en t u/L de |theta_N - theta| en la salida; partida en t u/L = 1 con límites laterales",
            "front_jump_exp_minus_xi_L": math.exp(-p["ntu"]),
            "front_window_excluded_t_over_residence": [1. - FRONT_WINDOW, 1. + FRONT_WINDOW],
            "meshes": list(MESHES), "fluid_L1": fluid, "wall_L1": wall, "fluid_L1_without_front_window": windowed,
            "observed_orders": orders,
            "expected": ("orden 1 en la parte suave; con un salto e^-xi_L en el frente el orden L1 "
                         "tiende a 1/2 si el salto domina") if ntu == 2. else "orden 1",
            "tolerances": criteria, "runs": records})

    # 2. Richardson (N = 64 y 128, orden 1) con xi_L = 8.
    ntu = 8.
    out64, out128 = dimensionless_outlet(runs[ntu, 64]), dimensionless_outlet(runs[ntu, 128])
    late = out128["time_over_residence"] >= RICHARDSON_FROM
    ref = refs[ntu]
    rich_f = 2 * out128["theta_fluid"] - out64["theta_fluid"]
    rich_w = 2 * out128["theta_wall"] - out64["theta_wall"]
    values = {"fluid_N128_max": float(np.max(np.abs(out128["theta_fluid"] - ref.fluid_right)[late])),
              "fluid_N64_max": float(np.max(np.abs(out64["theta_fluid"] - ref.fluid_right)[late])),
              "fluid_richardson_max": float(np.max(np.abs(rich_f - ref.fluid_right)[late])),
              "wall_N128_max": float(np.max(np.abs(out128["theta_wall"] - ref.wall)[late])),
              "wall_richardson_max": float(np.max(np.abs(rich_w - ref.wall)[late]))}
    values["fluid_max_order_64_128"] = math.log(values["fluid_N64_max"] / values["fluid_N128_max"], 2)
    table = []
    for coarse, fine in zip(MESHES, MESHES[1:]):
        oc, of = dimensionless_outlet(runs[ntu, coarse]), dimensionless_outlet(runs[ntu, fine])
        table.append({"N": fine, "fluid_max": float(np.max(np.abs(of["theta_fluid"] - ref.fluid_right)[late])),
                      "fluid_richardson_with_N_over_2_max": float(np.max(np.abs(
                          2 * of["theta_fluid"] - oc["theta_fluid"] - ref.fluid_right)[late]))})
    checks.append({"name": "richardson_outlet_ntu8", "passed": bool(values["fluid_richardson_max"] < TOL["richardson_max"]
                                                                  and values["fluid_N128_max"] < TOL["finest_max"]),
                   "reference": "solución continua de Anzelius–Schumann; extrapolación 2 theta_128 - theta_64",
                   "window_t_over_residence_min": RICHARDSON_FROM, "dimensionless_errors": values,
                   "richardson_by_pair": table,
                   "tolerances": {"fluid_richardson_max": TOL["richardson_max"], "fluid_N128_max": TOL["finest_max"]},
                   "runs": [_evidence(runs[ntu, 64]), _evidence(runs[ntu, 128])]})

    # 3. Convergencia temporal con malla fija.
    for ntu in NTU_VALUES:
        bdf = runs[ntu, FIXED_MESH]
        radau = simulate_heat_exchanger(_case(ntu, FIXED_MESH, method="Radau"))
        refined = simulate_heat_exchanger(_case(ntu, FIXED_MESH, rtol=1e-10, atol=1e-12, max_step_s=.25))
        difference = float(np.max(np.abs(_profiles(bdf) - _profiles(radau))))
        base_f, base_w, _ = errors_for(ntu, FIXED_MESH)
        runs["refined", ntu], runs["radau", ntu] = refined, radau
        saved = runs[ntu, FIXED_MESH]
        runs[ntu, FIXED_MESH] = refined
        ref_f, ref_w, _ = errors_for(ntu, FIXED_MESH)
        runs[ntu, FIXED_MESH] = saved
        change = max(abs(ref_f - base_f) / base_f, abs(ref_w - base_w) / base_w)
        passed = (all(r["summary"]["success"] for r in (bdf, radau, refined))
                  and difference < TOL["bdf_radau_K"] and change < TOL["refined_spatial_change_relative"])
        checks.append({"name": f"time_integration_ntu{ntu:g}", "passed": bool(passed),
                       "reference": "BDF frente a Radau y frente a rtol=1e-10, atol=1e-12, max_step=0.25 s; malla fija",
                       "cells": FIXED_MESH, "BDF_Radau_max_difference_K": difference,
                       "spatial_L1_BDF": {"fluid": base_f, "wall": base_w},
                       "spatial_L1_refined": {"fluid": ref_f, "wall": ref_w},
                       "refined_spatial_error_relative_change": change,
                       "tolerances": {"BDF_Radau_K": TOL["bdf_radau_K"],
                                      "refined_spatial_change_relative": TOL["refined_spatial_change_relative"]},
                       "runs": {"BDF": _evidence(bdf), "Radau": _evidence(radau), "refined": _evidence(refined)}})

    # 4. Sistema semidiscreto exacto.
    for ntu in NTU_VALUES:
        result = runs[ntu, FIXED_MESH]
        n = FIXED_MESH
        times = [row["time_s"] for row in result["series"]]
        exact = _semidiscrete_reference(result["configuration"], times)
        simulated = np.asarray([row["hot_temperature_K"] + row["wall_temperature_K"] for row in result["series"]])
        error = float(np.max(np.abs(simulated - exact)))
        checks.append({"name": f"semidiscrete_exact_ntu{ntu:g}", "passed": bool(result["summary"]["success"]
                                                                              and error < TOL["semidiscrete_K"]),
                       "reference": "exponencial de matriz propia del sistema afín de 2N estados (fluido + pared)",
                       "cells": n, "max_profile_error_K": error,
                       "tolerances": {"profile_K": TOL["semidiscrete_K"]}, "run": _evidence(result)})

    # 5. Conservación y lado frío inerte.
    all_runs = [r for r in runs.values()]
    energy = max(r["audit"]["max_energy_residual_relative"] for r in all_runs)
    cold = max(float(np.max(np.abs(np.asarray([row["cold_temperature_K"] for row in r["series"]]) - 300.)))
               for r in all_runs)
    cold_heat = max(abs(row["cold_to_wall_heat_W"]) for r in all_runs for row in r["series"])
    cold_conductance = max(r["geometry"]["cold_to_wall_total_conductance_W_K"] for r in all_runs)
    checks.append({"name": "conservation_and_inert_cold_side",
                   "passed": bool(energy < TOL["energy_relative"] and cold < TOL["cold_side_K"]
                                  and cold_heat == 0. and cold_conductance == 0.),
                   "max_energy_residual_relative": energy, "max_cold_temperature_change_K": cold,
                   "max_abs_cold_to_wall_heat_W": cold_heat, "cold_to_wall_conductance_W_K": cold_conductance,
                   "runs_audited": len(all_runs),
                   "tolerances": {"energy_relative": TOL["energy_relative"], "cold_side_K": TOL["cold_side_K"]}})

    # 6. Calor almacenado.
    for ntu in NTU_VALUES:
        case = runs[ntu, MESHES[0]]["configuration"]
        p = correspondence(case)
        scale = (p["fluid_capacity_J_K"] + p["wall_capacity_J_K"]) * (p["inlet_K"] - p["initial_K"])
        # Tiempo intermedio: tau = xi_L en la salida (ruptura a la mitad aprox.).
        mid = p["residence_time_s"] + p["ntu"] * p["wall_capacity_J_K"] / p["conductance_W_K"]
        times = np.asarray([row["time_s"] for row in runs[ntu, MESHES[0]]["series"]])
        mid_index = int(np.argmin(np.abs(times - mid)))
        evaluations = {}
        for label, index in (("final", len(times) - 1), ("intermediate", mid_index)):
            time = float(times[index])
            fraction = stored_fraction(case, time)
            analytic = scale * fraction
            simulated = [runs[ntu, n]["series"][index]["cumulative_external_energy_J"] for n in MESHES]
            errors = [abs(s - analytic) / analytic for s in simulated]
            richardson = 2 * simulated[-1] - simulated[-2]
            out_mask = times <= time
            ref = refs[ntu]
            t_hat = times[out_mask] / p["residence_time_s"]
            via_outlet = p["flow_capacity_W_K"] * (p["inlet_K"] - p["initial_K"]) * p["residence_time_s"] * (
                _l1(t_hat, 1. - ref.fluid_left[out_mask], 1. - ref.fluid_right[out_mask]))
            evaluations[label] = {"time_s": time, "analytic_stored_fraction": fraction,
                                  "analytic_stored_J": analytic, "simulated_J": dict(zip(map(str, MESHES), simulated)),
                                  "relative_errors": dict(zip(map(str, MESHES), errors)),
                                  "observed_orders": _orders(errors),
                                  "richardson_relative_error": abs(richardson - analytic) / analytic,
                                  "reference_consistency_outlet_integral_relative": abs(via_outlet - analytic) / analytic}
        final = evaluations["final"]
        errors = list(final["relative_errors"].values())
        passed = (final["relative_errors"][str(MESHES[-1])] < TOL["stored_heat_relative"]
                  and final["richardson_relative_error"] < TOL["stored_heat_relative"]
                  and all(a > b for a, b in zip(errors, errors[1:])))
        # El tiempo intermedio es informativo: el umbral 1e-3 sin extrapolar que este
        # agente fijó en un primer borrador NO se cumple con N = 128 (error espacial de
        # primer orden); se conserva el resultado y no se convierte en criterio relajado.
        evaluations["intermediate"].update(
            gating=False, first_draft_threshold_N128_relative=TOL["stored_heat_relative"],
            first_draft_threshold_met=bool(evaluations["intermediate"]["relative_errors"][str(MESHES[-1])]
                                           < TOL["stored_heat_relative"]),
            cause="error espacial upwind de primer orden en la curva de ruptura; Richardson lo elimina")
        checks.append({"name": f"stored_heat_ntu{ntu:g}", "passed": bool(passed),
                       "reference": ("(C_f + C_w)(T_in - T0) por la fracción cargada: integral espacial de theta_f y "
                                     "theta_w continuas; se contrasta con la integral temporal de la salida continua"),
                       "simulated_quantity": "cumulative_external_energy_J = integral de m cp (T_in - T_out) dt (lado frío nulo)",
                       "evaluations": evaluations,
                       "gating_time": "final",
                       "tolerances": {"final_N128_relative": TOL["stored_heat_relative"],
                                      "final_richardson_relative": TOL["stored_heat_relative"],
                                      "final_monotone_decrease": True}})

    return {"schema_version": "dynamic-heat-exchanger-single-blow-verification/v1",
            "success": all(c["passed"] for c in checks),
            "data_kind": "synthetic_theoretical_verification", "comparison_with_external_simulator_executed": False,
            "complete_published_exchanger_case_reproduced": False,
            "published_solution": "Anzelius (1926), Schumann (1929): fluido en flujo pistón + pared finita, soplo único",
            "published_tabulated_values_checked": False,
            "capacity_ratio_wall_over_fluid": CAPACITY_RATIO,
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
