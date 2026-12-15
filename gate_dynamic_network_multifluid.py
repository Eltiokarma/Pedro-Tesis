"""Acceptance evidence for dynamic-network/v3: separate circuits of distinct fluids.

Classification: analytical limit (independent matrix exponential, continuum
effectiveness-NTU) plus internal comparison against the verified standalone
exchanger. No comparison with an external simulator is executed.
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import sys

import numpy as np

from dynamic_heat_exchanger import simulate_heat_exchanger
from dynamic_network import simulate_dynamic_network
from dynamic_network_examples import example_cases as v1_cases
from dynamic_network_component_examples import example_cases as v2_cases
from dynamic_network_multifluid_examples import (FLUIDS, PROPERTY_NOTE, as_single_fluid_v3, effectiveness_ntu,
                                                 example_cases, recirculation_reference, standalone_equivalent)

SPACE_CELLS = (8, 16, 32, 64, 128)


def _profiles(result, hot_tank="OilTank", cold_tank="WaterTank"):
    return np.array([[p["nodes"][hot_tank]["temperature_K"], p["nodes"][cold_tank]["temperature_K"]]
                     + sum([p["heat_exchangers"]["HX1"][s+"_temperature_K"] for s in ("hot", "cold", "wall")], [])
                     for p in result["series"]])


def _evidence(result):
    return {"configuration_sha256": result["metadata"]["config_sha256"], "summary": result["summary"],
            "audit": result["audit"], "solver_settings": result["configuration"]["simulation"]}


def _conserved(result):
    return (max(result["audit"]["max_relative_residual"].values()) < 1e-9
            and all(v["max_relative_mass_residual"] < 1e-9 for v in result["audit"].get("by_fluid", {}).values()))


def matrix_exponential_checks():
    checks = []
    for orientation in ("co_current", "counter_current"):
        case = example_cases()["oil_water_recirculation.json"]
        case["heat_exchangers"][0]["flow_arrangement"] = orientation
        runs, profiles = [], {}
        for name in ("BDF", "Radau", "refined"):
            candidate = copy.deepcopy(case)
            if name == "Radau": candidate["simulation"]["method"] = "Radau"
            if name == "refined": candidate["simulation"].update(rtol=1e-10, atol=1e-12, max_step_s=1.)
            result = simulate_dynamic_network(candidate)
            reference = recirculation_reference(candidate, [p["time_s"] for p in result["series"]])
            profiles[name] = _profiles(result)
            water_tracer = max(max(p["heat_exchangers"]["HX1"]["cold_tracer_mass_fraction"]
                                   + [p["nodes"]["WaterTank"]["tracer_mass_fraction"]]) for p in result["series"])
            runs.append({"method": name, "profile_error_K": float(np.max(np.abs(_profiles(result)-reference))),
                         "max_tracer_in_water_circuit": float(water_tracer), **_evidence(result)})
        bdf_radau = (float(np.max(np.abs(profiles["BDF"]-profiles["Radau"])))
                     if profiles["BDF"].shape == profiles["Radau"].shape else math.inf)
        passed = (all(r["summary"]["success"] and r["profile_error_K"] < 2e-4 and _conserved({"audit": r["audit"]})
                      and r["max_tracer_in_water_circuit"] == 0. for r in runs) and bdf_radau < 4e-4
                  and runs[-1]["profile_error_K"] < max(1e-8, runs[0]["profile_error_K"]/5))
        checks.append({"name": "two_fluid_closed_circuits_"+orientation, "passed": bool(passed),
                       "classification": "analytical_limit",
                       "reference": "independent matrix exponential: oil tank, water tank, oil cells, water cells, "
                                    "solid wall and a cross-fluid tank contact; stop/restart of both circuits "
                                    "at the same instant and a later water-only flow change",
                       "tolerances": {"profile_K": 2e-4, "conservation_relative": 1e-9,
                                      "refinement_reduction": 5., "tracer_in_water_circuit": 0.,
                                      "BDF_Radau_K": 4e-4,
                                      "BDF_Radau_K_note": "implied by both runs within 2e-4 K of the same reference"},
                       "runs": runs, "BDF_Radau_difference_K": bdf_radau})
    return checks


def effectiveness_check():
    case = example_cases()["oil_water_feed.json"]
    case["simulation"].update(duration_s=1500., output_interval_s=100., max_step_s=10., rtol=1e-9, atol=1e-10)
    reference = effectiveness_ntu(case)
    errors, records = [], []
    for n in SPACE_CELLS:
        candidate = copy.deepcopy(case)
        candidate["heat_exchangers"][0]["cells"] = n
        candidate["heat_exchangers"][0]["initial"] = {k: 300. for k in ("hot_temperature_K", "cold_temperature_K", "wall_temperature_K")}
        result = simulate_dynamic_network(candidate)
        last, before = (result["series"][i]["heat_exchangers"]["HX1"] for i in (-1, -2))
        keys = ("hot_outlet_temperature_K", "cold_outlet_temperature_K")
        error = max(abs(last[k]-reference[k]) for k in keys)
        errors.append(error)
        records.append({"cells": n, "outlet_error_K": error, "final_100s_drift_K": max(abs(last[k]-before[k]) for k in keys),
                        "outlets_K": {k: last[k] for k in keys}, **_evidence(result)})
    orders = [math.log(a/b, 2) for a, b in zip(errors, errors[1:])]
    passed = (all(r["summary"]["success"] and r["final_100s_drift_K"] < 1e-5 and _conserved(r) for r in records)
              and all(a > b for a, b in zip(errors, errors[1:]))
              and errors[-1] < .2 and .8 < orders[-1] < 1.2 and abs(1-reference["capacity_ratio"]) > .1)
    return {"name": "steady_effectiveness_ntu_unequal_capacities", "passed": bool(passed),
            "classification": "analytical_limit",
            "reference": "continuum counter-current effectiveness-NTU with full wall resistance; oil hot side, water cold side",
            "continuum_solution": reference, "observed_orders": orders, "runs": records,
            "tolerances": {"finest_outlet_K": .2, "final_100s_drift_K": 1e-5, "last_order_min": .8,
                           "last_order_max": 1.2, "conservation_relative": 1e-9, "min_abs_one_minus_Cr": .1}}


def standalone_check():
    checks = []
    for orientation in ("co_current", "counter_current"):
        case = example_cases()["oil_water_feed.json"]
        case["heat_exchangers"][0]["flow_arrangement"] = orientation
        case["events"] = [
            {"time_s": 12.25, "changes": {"sources": {"OilFeed": {"temperature_K": 360., "tracer_mass_fraction": .5}}}},
            {"time_s": 60., "changes": {"edges": {"water_in": {"mass_flow_kg_s": 0.}, "water_out": {"mass_flow_kg_s": 0.}}}},
            {"time_s": 83.3, "changes": {"edges": {"water_in": {"mass_flow_kg_s": .25}, "water_out": {"mass_flow_kg_s": .25}},
                                         "sources": {"WaterFeed": {"temperature_K": 310.}}}}]
        joint = simulate_dynamic_network(case)
        separate = simulate_heat_exchanger(standalone_equivalent(case))
        same_times = [a["time_s"] for a in joint["series"]] == [b["time_s"] for b in separate["series"]]
        error = max(max(abs(x-y) for x, y in zip(a["heat_exchangers"]["HX1"][s+"_temperature_K"], b[s+"_temperature_K"]))
                    for a, b in zip(joint["series"], separate["series"]) for s in ("hot", "cold", "wall"))
        passed = (joint["summary"]["success"] and separate["summary"]["success"] and same_times
                  and error < 2e-4 and _conserved(joint))
        checks.append({"name": "matches_standalone_exchanger_"+orientation, "passed": bool(passed),
                       "classification": "internal comparison against verified component (dynamic_heat_exchanger)",
                       "reference": "dynamic-heat-exchanger/v1 with distinct hot/cold fluids and the same boundaries/events",
                       "max_profile_difference_K": float(error), "same_sample_times": same_times,
                       "tolerances": {"profile_K": 2e-4, "conservation_relative": 1e-9},
                       "network": _evidence(joint),
                       "standalone": {"configuration_sha256": separate["metadata"]["config_sha256"],
                                      "summary": separate["summary"], "audit": separate["audit"]}})
    return checks


def _relative_difference(a, b):
    worst = 0.
    for p, q in zip(a["series"], b["series"]):
        if p["time_s"] != q["time_s"]: return math.inf
        pairs = [(p["nodes"][k][f], q["nodes"][k][f]) for k in p["nodes"] for f in p["nodes"][k]]
        for unit in p.get("heat_exchangers", {}):
            for s in ("hot", "cold", "wall"):
                pairs += list(zip(p["heat_exchangers"][unit][s+"_temperature_K"], q["heat_exchangers"][unit][s+"_temperature_K"]))
        pairs += [(x[f], y[f]) for x, y in zip(p["ports"], q["ports"]) for f in ("mass_flow_kg_s", "energy_flow_W", "tracer_flow_kg_s")]
        for x, y in pairs:
            worst = max(worst, abs(x-y)/max(abs(x), abs(y), 1e-300) if x != y else 0.)
    return worst if len(a["series"]) == len(b["series"]) else math.inf


def single_fluid_regression():
    checks = []
    for label, case in (("v1_recirculation", v1_cases()["recirculation.json"]),
                        ("v1_split_merge", v1_cases()["split_merge.json"]),
                        ("v2_coupled_recirculation", v2_cases()["coupled_recirculation.json"]),
                        ("v2_coupled_feed", v2_cases()["coupled_feed.json"])):
        old = simulate_dynamic_network(case)
        new = simulate_dynamic_network(as_single_fluid_v3(case))
        difference = _relative_difference(old, new)
        checks.append({"name": "single_fluid_v3_reproduces_"+label, "passed": bool(
                           old["summary"]["success"] and new["summary"]["success"] and difference <= 1e-12),
                       "classification": "regression",
                       "max_relative_difference": difference, "tolerances": {"relative": 1e-12},
                       "legacy_configuration_sha256": old["metadata"]["config_sha256"],
                       "v3_configuration_sha256": new["metadata"]["config_sha256"]})
    return checks


def run_checks():
    checks = [*matrix_exponential_checks()]
    checks.append(effectiveness_check())
    checks += standalone_check()
    checks += single_fluid_regression()
    return {"schema_version": "dynamic-network-multifluid-verification/v1", "success": all(c["passed"] for c in checks),
            "data_kind": "synthetic_theoretical_verification", "comparison_with_external_simulator_executed": False,
            "fluids": FLUIDS, "fluid_property_provenance": PROPERTY_NOTE, "checks": checks}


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
