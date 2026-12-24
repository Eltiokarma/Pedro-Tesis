"""Evidencia del adaptador lienzo PFD estacionario → dynamic-network/v3 (C3).

Clasificación: ``documented_adaptation`` (la red reproduce el estacionario del
PFD con supuestos declarados) y ``analytical_limit`` (exponencial matricial
construida desde el JSON público, sin el ensamblador ni el integrador de la
red). ``data_kind = synthetic_theoretical_verification``; no se ejecutó otro
simulador ni hay datos experimentales.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys

import numpy as np

from dynamic_network import simulate_dynamic_network, validate_network
from dynamic_pfd_network import PFDTranslationError, compile_flowsheet_to_network, compile_solved_copy
from dynamic_pfd_network_examples import (EXAMPLE_KEYS, REJECTED_EXAMPLE_KEYS, linear_reference,
                                          synthetic_two_fluid_flowsheet, with_source_step)

PROVENANCES = {"from_pfd", "assumed_default", "user"}
TOL = {"steady_dT_dt_K_s": 1e-9, "steady_drift_K": 1e-6, "relative_residual": 1e-9, "expm_K": 2e-4}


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
    cases["synthetic_two_fluid"] = compile_flowsheet_to_network(synthetic_two_fluid_flowsheet())
    cases["synthetic_two_fluid/solved"] = compile_solved_copy(synthetic_two_fluid_flowsheet())
    return cases


def _recompile(name):
    if name == "synthetic_two_fluid":
        return compile_flowsheet_to_network(synthetic_two_fluid_flowsheet())
    if name == "synthetic_two_fluid/solved":
        return compile_solved_copy(synthetic_two_fluid_flowsheet())
    return compile_solved_copy(_example(name.split("/", 1)[1]))


def _drift(result):
    first, last = result["series"][0], result["series"][-1]
    return {"temperature_K": max(abs(last["nodes"][n]["temperature_K"] - first["nodes"][n]["temperature_K"])
                                 for n in first["nodes"]),
            "relative_mass": max(abs(last["nodes"][n]["mass_kg"] - first["nodes"][n]["mass_kg"])
                                 / first["nodes"][n]["mass_kg"] for n in first["nodes"])}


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
                     "status": result["summary"]["status"], "max_relative_residual": _residual(result),
                     "fluids": sorted(compiled["network"]["fluids"])})
    passed = all(r["status"] == "ok" and r["steady_state_t0"]["max_abs_dT_dt_K_s"] < TOL["steady_dT_dt_K_s"]
                 and r["steady_state_t0"]["max_abs_dM_dt_kg_s"] == 0.0
                 and r["drift_over_run"]["temperature_K"] < TOL["steady_drift_K"]
                 and r["drift_over_run"]["relative_mass"] < TOL["relative_residual"]
                 and r["max_relative_residual"] < TOL["relative_residual"] for r in runs)
    return {"name": "pfd_steady_state_is_network_steady_state", "passed": passed,
            "classification": "documented_adaptation",
            "reference": "Estacionario del PFD (examples_registry resuelto por flowsheet_solver; caso sintético).",
            "tolerances": {k: TOL[k] for k in ("steady_dT_dt_K_s", "steady_drift_K", "relative_residual")},
            "runs": runs}


def step_check(cases):
    runs = []
    for name, step in (("synthetic_two_fluid", 10.0), ("examples/pasteurizer", 5.0)):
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
            runs.append({"case": name, "method": method, "step_K": step, "source": source["id"],
                         "event_time_s": t_event, "status": result["summary"]["status"],
                         "max_abs_error_K": float(np.max(np.abs(sim - ref["temperature_K"]))),
                         "max_relative_residual": _residual(result),
                         "final_response_K": {i: float(sim[-1, k] - sim[0, k]) for k, i in enumerate(ref["ids"])}})
    passed = all(r["status"] == "ok" and r["max_abs_error_K"] < TOL["expm_K"]
                 and r["max_relative_residual"] < TOL["relative_residual"] for r in runs)
    return {"name": "feed_step_vs_matrix_exponential", "passed": passed, "classification": "analytical_limit",
            "reference": "Exponencial matricial armada desde el JSON público (dynamic_pfd_network_examples.linear_reference).",
            "tolerances": {"temperature_K": TOL["expm_K"], "relative_residual": TOL["relative_residual"]},
            "runs": runs}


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
              round_trip_check(cases)]
    return {"schema_version": "dynamic-pfd-network-verification/v1", "success": all(c["passed"] for c in checks),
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
        return 0 if report["success"] else 1
    except (ValueError, OSError, ImportError) as exc:
        print(str(exc), file=sys.stderr); return 2


if __name__ == "__main__": sys.exit(main())
