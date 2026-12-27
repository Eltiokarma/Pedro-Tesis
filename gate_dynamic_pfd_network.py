"""Evidencia del adaptador lienzo PFD estacionario → dynamic-network/v3 (C3).

Clasificación: ``documented_adaptation`` (la red reproduce el estacionario del
PFD con supuestos declarados) y ``analytical_limit`` (exponencial matricial
construida desde el JSON público, sin el ensamblador ni el integrador de la
red). ``data_kind = synthetic_theoretical_verification``; no se ejecutó otro
simulador ni hay datos experimentales.

C3d: el intercambiador de dos lados se traduce por defecto al componente
distribuido; el check 6 compara su estacionario con la efectividad–NTU continua
(``dynamic_network_multifluid_examples.effectiveness_ntu``) al refinar N, y el
modelo agrupado sigue cubierto como opción (``exchanger_model = "lumped"``).
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys

import math

import numpy as np

from dynamic_network import simulate_dynamic_network, validate_network
from dynamic_pfd_network import PFDTranslationError, compile_flowsheet_to_network, compile_solved_copy
from dynamic_pfd_network_examples import (EXAMPLE_KEYS, REJECTED_EXAMPLE_KEYS, linear_reference,
                                          synthetic_two_fluid_flowsheet, with_source_step)

PROVENANCES = {"from_pfd", "assumed_default", "user"}
TOL = {"steady_dT_dt_K_s": 1e-9, "steady_drift_K": 1e-6, "relative_residual": 1e-9, "expm_K": 2e-4,
       "finest_outlet_K": 0.2, "last_order": (0.8, 1.2), "lumped_ua_relative": 1e-9, "pfd_outlet_K": 1e-9}
SPACE_CELLS = (8, 16, 32, 64, 128)
LUMPED = {"exchanger_model": "lumped"}


def _closure_flowsheet():
    """Sintético con la salida del agua 0,3 K sobre el cierre de entalpías: los
    dos lados ya no ceden y reciben el mismo calor con Cp constantes."""
    from flowsheet_model import Flowsheet
    d = synthetic_two_fluid_flowsheet().to_dict()
    d["streams"] = {int(k): v for k, v in d["streams"].items()}
    d["blocks"] = {int(k): v for k, v in d["blocks"].items()}
    d["streams"][15]["temperature"] += 0.3
    return Flowsheet.from_dict(d)


SYNTHETIC = {
    "synthetic_two_fluid": lambda: compile_flowsheet_to_network(synthetic_two_fluid_flowsheet()),
    "synthetic_two_fluid/solved": lambda: compile_solved_copy(synthetic_two_fluid_flowsheet()),
    "synthetic_two_fluid/lumped": lambda: compile_flowsheet_to_network(synthetic_two_fluid_flowsheet(), options=LUMPED),
    "synthetic_two_fluid/co_current": lambda: compile_flowsheet_to_network(
        synthetic_two_fluid_flowsheet(), options={"exchanger_flow_arrangement": "co_current"}),
    "synthetic_two_fluid/closure": lambda: compile_flowsheet_to_network(_closure_flowsheet()),
}


def _sha(case):
    return hashlib.sha256(json.dumps(case, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def _example(key):
    from export_examples import _headless_mocks
    _headless_mocks()
    import examples_registry
    return examples_registry.load_example(key)


def _cases():
    cases = {}
    for key in EXAMPLE_KEYS:
        cases["examples/" + key] = compile_solved_copy(_example(key))
    for name, build in SYNTHETIC.items():
        cases[name] = build()
    return cases


def _recompile(name):
    if name in SYNTHETIC:
        return SYNTHETIC[name]()
    return compile_solved_copy(_example(name.split("/", 1)[1]))


def _drift(result):
    first, last = result["series"][0], result["series"][-1]
    cells = [abs(a - b) for hx in first.get("heat_exchangers", {}) for side in ("hot", "cold", "wall")
             for a, b in zip(last["heat_exchangers"][hx][side + "_temperature_K"],
                             first["heat_exchangers"][hx][side + "_temperature_K"])]
    return {"temperature_K": max([abs(last["nodes"][n]["temperature_K"] - first["nodes"][n]["temperature_K"])
                                  for n in first["nodes"]] + cells),
            "relative_mass": max(abs(last["nodes"][n]["mass_kg"] - first["nodes"][n]["mass_kg"])
                                 / first["nodes"][n]["mass_kg"] for n in first["nodes"])}


def _solver(result):
    """Cómo terminó la corrida: sin esto un ``status`` distinto de ``ok`` no dice por qué."""
    summary = result["summary"]
    return {"status": summary["status"], "stop_reason": summary["stop_reason"],
            "final_time_s": summary["final_time_s"], "requested_duration_s": summary["requested_duration_s"],
            "rhs_evaluations": summary["rhs_evaluations"], "diagnostics": list(result.get("diagnostics", []))}


def _why(run):
    """Texto de una corrida que no terminó en ``ok``."""
    solver = run["solver"]
    text = (f"{solver['status']}/{solver['stop_reason']} en t = {solver['final_time_s']:.6g} de "
            f"{solver['requested_duration_s']:.6g} s tras {solver['rhs_evaluations']} evaluaciones")
    return text + (" · " + " | ".join(solver["diagnostics"]) if solver["diagnostics"] else "")


def _residual(result):
    values = list(result["audit"]["max_relative_residual"].values())
    values += [v["max_relative_mass_residual"] for v in result["audit"].get("by_fluid", {}).values()]
    return max(values)


def steady_state_check(cases):
    runs = []
    for name, compiled in cases.items():
        result = simulate_dynamic_network(compiled["network"])
        drift = _drift(result)
        runs.append({"case": name, "sha256": _sha(compiled["network"]), "steady_state_t0": compiled["steady_state"],
                     "drift_over_run": drift, "duration_s": compiled["network"]["simulation"]["duration_s"],
                     "status": result["summary"]["status"], "solver": _solver(result),
                     "max_relative_residual": _residual(result),
                     "fluids": sorted(compiled["network"]["fluids"]),
                     "exchangers": {k: {f: v[f] for f in ("model", "UA_W_K", "closure_W") if f in v}
                                    for k, v in compiled.get("exchangers", {}).items()}})
    failures = []
    for r in runs:
        reasons = [_why(r)] if r["status"] != "ok" else []
        if r["steady_state_t0"]["max_abs_dT_dt_K_s"] >= TOL["steady_dT_dt_K_s"]:
            reasons.append(f"|dT/dt| en t = 0 = {r['steady_state_t0']['max_abs_dT_dt_K_s']:.3g} K/s")
        if r["steady_state_t0"]["max_abs_dM_dt_kg_s"] != 0.0:
            reasons.append(f"|dM/dt| en t = 0 = {r['steady_state_t0']['max_abs_dM_dt_kg_s']:.3g} kg/s")
        if r["drift_over_run"]["temperature_K"] >= TOL["steady_drift_K"]:
            reasons.append(f"deriva de temperatura {r['drift_over_run']['temperature_K']:.3g} K")
        if r["drift_over_run"]["relative_mass"] >= TOL["relative_residual"]:
            reasons.append(f"deriva relativa de masa {r['drift_over_run']['relative_mass']:.3g}")
        if not r["max_relative_residual"] < TOL["relative_residual"]:
            reasons.append(f"residuo relativo {r['max_relative_residual']:.3g}")
        failures += [f"{r['case']}: {reason}" for reason in reasons]
    passed = not failures
    return {"name": "pfd_steady_state_is_network_steady_state", "passed": passed,
            "classification": "documented_adaptation",
            "reference": "Estacionario del PFD (examples_registry resuelto por flowsheet_solver; caso sintético con "
                         "intercambiador distribuido, agrupado, en cocorriente y con inventario de cierre).",
            "tolerances": {k: TOL[k] for k in ("steady_dT_dt_K_s", "steady_drift_K", "relative_residual")},
            "failures": failures, "runs": runs}


def step_check(cases):
    runs = []
    for name, step in (("synthetic_two_fluid", 10.0), ("synthetic_two_fluid/lumped", 10.0),
                       ("examples/pasteurizer", 5.0)):
        network = cases[name]["network"]
        source = network["sources"][0]
        t_event = 0.1 * network["simulation"]["duration_s"]
        for method in ("BDF", "Radau"):
            case = with_source_step(network, source["id"], source["temperature_K"] + step, t_event)
            case["simulation"]["method"] = method
            result = simulate_dynamic_network(case)
            times = np.array([p["time_s"] for p in result["series"]])
            ref = linear_reference(network, np.clip(times - t_event, 0.0, None),
                                   source_step=(source["id"], source["temperature_K"] + step))
            sim = np.array([[p["nodes"][i]["temperature_K"] for i in ref["ids"]] for p in result["series"]])
            error = float(np.max(np.abs(sim - ref["temperature_K"])))
            cell_error = 0.0
            for hx, profiles in ref["exchangers"].items():
                for side in ("hot", "cold", "wall"):
                    got = np.array([p["heat_exchangers"][hx][side + "_temperature_K"] for p in result["series"]])
                    cell_error = max(cell_error, float(np.max(np.abs(got - profiles[side]))))
            runs.append({"case": name, "method": method, "step_K": step, "source": source["id"],
                         "event_time_s": t_event, "status": result["summary"]["status"], "solver": _solver(result),
                         "max_abs_error_K": max(error, cell_error), "max_abs_error_inventories_K": error,
                         "max_abs_error_exchanger_cells_K": cell_error,
                         "exchanger_cells": sum(hx["cells"] for hx in network["heat_exchangers"]),
                         "max_relative_residual": _residual(result),
                         "final_response_K": {i: float(sim[-1, k] - sim[0, k]) for k, i in enumerate(ref["ids"])}})
    failures = []
    for r in runs:
        reasons = [_why(r)] if r["status"] != "ok" else []
        if not r["max_abs_error_K"] < TOL["expm_K"]:
            reasons.append(f"error frente a la exponencial matricial {r['max_abs_error_K']:.3g} K")
        if not r["max_relative_residual"] < TOL["relative_residual"]:
            reasons.append(f"residuo relativo {r['max_relative_residual']:.3g}")
        failures += [f"{r['case']} ({r['method']}): {reason}" for reason in reasons]
    passed = not failures
    return {"name": "feed_step_vs_matrix_exponential", "passed": passed, "classification": "analytical_limit",
            "reference": "Exponencial matricial armada desde el JSON público (dynamic_pfd_network_examples.linear_reference); "
                         "las celdas del intercambiador distribuido se arman desde su geometría con "
                         "dynamic_network_multifluid_examples._exchanger_terms, como en el gate de redes multifluido.",
            "tolerances": {"temperature_K": TOL["expm_K"], "relative_residual": TOL["relative_residual"]},
            "failures": failures, "runs": runs}


def _fed_exchanger(compiled, block="E-1"):
    """Caso v3 mínimo con el componente traducido alimentado a las entradas del PFD (para ε-NTU)."""
    network, report = compiled["network"], compiled["exchangers"][block]
    hx = next(h for h in network["heat_exchangers"] if h["id"] == report["id"])
    flows = {side: sum(e["mass_flow_kg_s"] for e in network["edges"] if e["target"] == f"{hx['id']}.{side}_in")
             for side in ("hot", "cold")}
    return {"fluids": network["fluids"], "heat_exchangers": [hx],
            "sources": [{"id": "in_" + side, "temperature_K": report["inlet_temperature_K"][side]}
                        for side in ("hot", "cold")],
            "edges": [{"id": side, "source": "in_" + side, "target": f"{hx['id']}.{side}_in",
                       "mass_flow_kg_s": flows[side]} for side in ("hot", "cold")]}


def effectiveness_ntu_check():
    """El estacionario de N celdas (= PFD por construcción) converge a ε-NTU continuo al refinar N."""
    from dynamic_network_multifluid_examples import effectiveness_ntu
    runs = []
    for arrangement in ("counter_current", "co_current"):
        errors = []
        for cells in SPACE_CELLS:
            compiled = compile_flowsheet_to_network(synthetic_two_fluid_flowsheet(), options={
                "exchanger_cells": cells, "exchanger_flow_arrangement": arrangement})
            report, hx = compiled["exchangers"]["E-1"], compiled["network"]["heat_exchangers"][0]
            continuum = effectiveness_ntu(_fed_exchanger(compiled))
            pfd = report["pfd_outlet_temperature_K"]
            counter = arrangement == "counter_current"
            cells_out = {"hot": hx["initial"]["hot_temperature_K"][-1],
                         "cold": hx["initial"]["cold_temperature_K"][0 if counter else -1]}
            error = max(abs(continuum["hot_outlet_temperature_K"] - pfd["hot"]),
                        abs(continuum["cold_outlet_temperature_K"] - pfd["cold"]))
            errors.append(error)
            runs.append({"arrangement": arrangement, "cells": cells, "UA_cells_W_K": report["UA_W_K"],
                         "UA_from_geometry_W_K": continuum["UA_W_K"],
                         "UA_effectiveness_ntu_W_K": report["UA_effectiveness_ntu_W_K"],
                         "UA_relative_difference": report["UA_W_K"] / report["UA_effectiveness_ntu_W_K"] - 1,
                         "cells_outlet_minus_pfd_K": max(abs(cells_out[k] - pfd[k]) for k in pfd),
                         "continuum_outlet_minus_pfd_K": error, "steady_state_t0": compiled["steady_state"]})
        orders = [math.log(a / b, 2) for a, b in zip(errors, errors[1:])]
        runs.append({"arrangement": arrangement, "observed_orders": orders})
    # N = 1: una celda mezclada por lado; su UA debe ser el del modelo agrupado.
    one = compile_flowsheet_to_network(synthetic_two_fluid_flowsheet(), options={"exchanger_cells": 1})
    lumped = compile_flowsheet_to_network(synthetic_two_fluid_flowsheet(), options=LUMPED)
    one_vs_lumped = one["exchangers"]["E-1"]["UA_W_K"] / lumped["exchangers"]["E-1"]["UA_W_K"] - 1
    series = [r for r in runs if "cells" in r]
    order_rows = [r for r in runs if "observed_orders" in r]
    passed = (all(abs(r["UA_from_geometry_W_K"] / r["UA_cells_W_K"] - 1) < 1e-9
                  and r["cells_outlet_minus_pfd_K"] < TOL["pfd_outlet_K"]
                  and r["steady_state_t0"]["max_abs_dT_dt_K_s"] < TOL["steady_dT_dt_K_s"] for r in series)
              and all(all(a["continuum_outlet_minus_pfd_K"] > b["continuum_outlet_minus_pfd_K"]
                          for a, b in zip(rows, rows[1:]))
                      for rows in ([r for r in series if r["arrangement"] == k] for k in ("counter_current", "co_current")))
              and all(r["continuum_outlet_minus_pfd_K"] < TOL["finest_outlet_K"] for r in series if r["cells"] == SPACE_CELLS[-1])
              and all(TOL["last_order"][0] < r["observed_orders"][-1] < TOL["last_order"][1] for r in order_rows)
              and abs(one_vs_lumped) < TOL["lumped_ua_relative"])
    return {"name": "distributed_exchanger_converges_to_effectiveness_ntu", "passed": bool(passed),
            "classification": "analytical_limit",
            "reference": "Efectividad–NTU continua con resistencia de pared (dynamic_network_multifluid_examples."
                         "effectiveness_ntu, la del gate de redes multifluido) evaluada con el UA que el adaptador "
                         "ajusta para N celdas; el estacionario de N celdas reproduce el PFD por construcción.",
            "tolerances": {k: TOL[k] for k in ("finest_outlet_K", "last_order", "lumped_ua_relative", "pfd_outlet_K",
                                               "steady_dT_dt_K_s")},
            "one_cell_vs_lumped_UA_relative": one_vs_lumped, "runs": runs}


def _rejected(fs):
    try:
        compile_flowsheet_to_network(fs)
    except PFDTranslationError as exc:
        return exc.reasons
    return []


def rejection_check():
    from flowsheet_model import Flowsheet
    runs = []
    for key in REJECTED_EXAMPLE_KEYS:
        try:
            compile_solved_copy(_example(key)); reasons = []
        except PFDTranslationError as exc:
            reasons = exc.reasons
        runs.append({"case": "examples/" + key, "rejected": bool(reasons), "reasons": reasons})
    base = synthetic_two_fluid_flowsheet().to_dict()
    mutations = {
        "vapor_stream": lambda d: d["streams"][15].update(phase="vapor", vapor_fraction=1.0),
        "mixed_compositions": lambda d: d["streams"][11].update(composition={"toluene": 0.9, "water": 0.1}),
        "outlets_at_different_temperature": lambda d: (d["streams"].__setitem__(16, {**d["streams"][11], "id": 16,
            "name": "S-purga", "dst": 0, "temperature": 60.0, "mass_flow": 0.0, "role": "product"})),
        "unconverged_mass_balance": lambda d: d["streams"][13].update(mass_flow=d["streams"][13]["mass_flow"] * 1.01),
        "reactor_block": lambda d: d["blocks"][2].update(eq_type="Reactor — CSTR (agitado)"),
        "energy_stream": lambda d: d["streams"][11].update(stream_kind="energy"),
    }
    for name, mutate in mutations.items():
        d = copy.deepcopy(base)
        d["streams"] = {int(k): v for k, v in d["streams"].items()}
        d["blocks"] = {int(k): v for k, v in d["blocks"].items()}
        mutate(d)
        reasons = _rejected(Flowsheet.from_dict(d))
        runs.append({"case": "synthetic/" + name, "rejected": bool(reasons), "reasons": reasons})
    return {"name": "untranslatable_elements_rejected_with_reason", "passed": all(r["rejected"] for r in runs),
            "classification": "documented_adaptation", "reference": "Lista de rechazos de docs/PFD_A_RED_TRANSITORIA.md",
            "runs": runs}


def provenance_check(cases):
    runs = []
    for name, compiled in cases.items():
        kinds = sorted({a["provenance"] for a in compiled["assumptions"]})
        runs.append({"case": name, "provenances": kinds, "assumptions": len(compiled["assumptions"]),
                     "all_declared": set(kinds) <= PROVENANCES and bool(kinds)})
    user = compile_flowsheet_to_network(synthetic_two_fluid_flowsheet(),
                                        options={"vessel_fill_fraction": 0.7, "holdup_kg": {"P-1": 4.0}})
    tank = next(n for n in user["network"]["nodes"] if n["id"] == "TK-1")
    expected = 0.7 * user["network"]["fluids"]["toluene"]["density_kg_m3"] * 2.0
    user_ok = (abs(tank["initial_mass_kg"] - expected) < 1e-9 * expected
               and any(a["provenance"] == "user" and a["target"] == "nodes.TK-1.initial_mass_kg"
                       for a in user["assumptions"]))
    runs.append({"case": "synthetic_two_fluid/user_options", "user_overrides_marked": user_ok})
    return {"name": "every_deduced_value_has_provenance", "classification": "documented_adaptation",
            "passed": all(r.get("all_declared", True) for r in runs) and user_ok, "runs": runs}


def round_trip_check(cases):
    runs = []
    for name, compiled in cases.items():
        network = compiled["network"]
        again = _recompile(name)["network"]
        reloaded = json.loads(json.dumps(network, ensure_ascii=False, allow_nan=False))
        runs.append({"case": name, "sha256": _sha(network), "stable": _sha(again) == _sha(network),
                     "validate_network_idempotent": validate_network(reloaded) == network})
    return {"name": "round_trip_validate_and_stable_sha", "classification": "documented_adaptation",
            "passed": all(r["stable"] and r["validate_network_idempotent"] for r in runs), "runs": runs}


def run_checks():
    cases = _cases()
    checks = [steady_state_check(cases), step_check(cases), rejection_check(), provenance_check(cases),
              round_trip_check(cases), effectiveness_ntu_check()]
    failures = [f"{c['name']}: " + (reason if isinstance(reason, str) else json.dumps(reason, ensure_ascii=False))
                for c in checks if not c["passed"] for reason in (c.get("failures") or ["ver sus runs"])]
    return {"schema_version": "dynamic-pfd-network-verification/v1", "success": all(c["passed"] for c in checks),
            "failures": failures,
            "data_kind": "synthetic_theoretical_verification", "comparison_with_external_simulator_executed": False,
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
        for failure in report["failures"]:
            print("FALLA " + failure, file=sys.stderr)
        return 0 if report["success"] else 1
    except (ValueError, OSError, ImportError) as exc:
        print(str(exc), file=sys.stderr); return 2


if __name__ == "__main__": sys.exit(main())
