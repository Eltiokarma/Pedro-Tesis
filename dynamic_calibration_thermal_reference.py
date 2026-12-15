"""Independent synthetic truth for calibrating the v3 finite thermal loop.

With the PI disabled, an ideal (instantaneous) valve actuator, ideal sensors,
a constant process inventory and pump/valve/heater inputs that are constant
between recorded steps, the ``dynamic-tank/v3`` service loop is affine in four
temperatures (process tank, wall, jacket and service reservoir).  Each interval
is solved exactly here with ``scipy.linalg.expm`` on an augmented 5x5 matrix.

Independence: this module reads only the JSON configuration.  It does not import
the production RHS, hydraulic solver, heater/pump helpers or integrator of
``dynamic_tank``/``dynamic_hydraulics``/``dynamic_thermal_loop``, nor the oracle in
``thermal_loop_examples``.  The pump/resistance intersection is written out
below.  The physical hypotheses are shared on purpose; the independence is of
numerical implementation, not experimental evidence.

All generated CSV files are synthetic (seeded Gaussian noise or noiseless);
they are never measurements and must not be presented as plant data.
"""
from __future__ import annotations

import copy
import csv
import math
from pathlib import Path

import numpy as np
from scipy.linalg import expm


SEED = 20261215
NOISE_K = 0.05
GRAVITY_M_S2 = 9.80665
# Kv is defined for water at 1000 kg/m3 and a 1 bar drop (IEC 60534 convention).
KV_WATER_DENSITY_KG_M3 = 1000.0
KV_PRESSURE_DROP_PA = 1.0e5
TRUE_PARAMETERS = {"utility_loop.ua_ambient_W_K": 40.0, "utility_loop.heater_efficiency": 0.9}
# Starting estimates: misma fracción que v1: 450/800 y 650/1200 (≈0.55 of the truth).
INITIAL_FRACTION_OF_TRUTH = 0.55
INITIAL_ESTIMATES = {path: round(INITIAL_FRACTION_OF_TRUTH * value, 12)
                     for path, value in TRUE_PARAMETERS.items()}
# Same relative-error threshold as the gate; the synthetic design must predict
# a local standard deviation no larger than a third of it for every parameter.
PARAMETER_RELATIVE_ERROR_THRESHOLD = 0.03
DESIGN_SD_FRACTION_OF_THRESHOLD = 1.0 / 3.0
DESIGN_JACOBIAN_RELATIVE_STEP = 1e-3
BOUNDS = {"utility_loop.ua_ambient_W_K": (2.0, 120.0), "utility_loop.heater_efficiency": (0.4, 1.0)}
TEMPERATURES = ("tank_temperature_K", "wall_temperature_K", "jacket_temperature_K",
                "utility_reservoir_temperature_K")
SAMPLE_TIMES = (0.0, 15.0, 35.0, *(float(time) for time in range(60, 1801, 60)))
VALIDATION_ID = "validation_cooling"
# (id, role, tank/wall/jacket T0, reservoir T0, initial inputs, events)
TRIALS = (
    ("cal_heater_steps", "calibration", 300.15, 320.15,
     {"heater_power_request_W": 6000.0, "valve_opening": 0.6, "pump_speed_fraction": 1.0},
     [(600.0, {"heater_power_request_W": 0.0}),
      (1200.0, {"heater_power_request_W": 3000.0, "valve_opening": 0.35})]),
    ("cal_pump_steps", "calibration", 310.15, 345.15,
     {"heater_power_request_W": 0.0, "valve_opening": 0.5, "pump_speed_fraction": 1.0},
     [(500.0, {"heater_power_request_W": 7000.0}),
      (1100.0, {"pump_speed_fraction": 0.6}),
      (1500.0, {"heater_power_request_W": 0.0})]),
    (VALIDATION_ID, "validation", 315.15, 350.15,
     {"heater_power_request_W": 0.0, "valve_opening": 0.7, "pump_speed_fraction": 1.0},
     [(900.0, {"valve_opening": 0.4})]),
)


def _check_reference_scope(case):
    if case["schema_version"] != "dynamic-tank/v3":
        raise ValueError("The thermal-loop reference requires a dynamic-tank/v3 case")
    if case["controller"]["enabled"]:
        raise ValueError("The affine reference requires the PI disabled")
    instrumentation = case["instrumentation"]
    if instrumentation["valve_actuator"]["enabled"]:
        raise ValueError("The affine reference requires an ideal (disabled) valve actuator")
    if any(sensor["time_constant_s"] != 0 or sensor["bias_K"] != 0
           for sensor in instrumentation["temperature_sensors"].values()):
        raise ValueError("The reference covers physical temperatures with ideal sensors only")
    if case["circuit"]["static_head_m"] != 0:
        raise ValueError("The closed loop returns to the same reservoir: zero static head")
    for values in [case["inputs"]] + [event["changes"] for event in case["events"]]:
        for key in ("feed_flow_kg_s", "outlet_flow_kg_s"):
            if key in values and values[key] != 0.0:
                raise ValueError("The reference requires a constant process inventory without flows")


def loop_flow_and_pump_heat(case, inputs):
    """Pump curve H = H0 s^2 - k_p Q^2 intersected with pipe and valve losses.

    Returns (mass flow kg/s, pump heat to the loop liquid W).  Hydraulic work
    dissipates in the closed loop; the declared fraction of shaft losses also
    reaches the liquid.
    """
    pump, circuit = case["pump"], case["circuit"]
    rho = case["jacket"]["density_kg_m3"]
    speed, opening = inputs["pump_speed_fraction"], inputs["valve_opening"]
    available = pump["shutoff_head_m"] * speed * speed
    if speed <= 0.0 or opening <= 0.0 or available <= 0.0:
        return 0.0, 0.0
    kv_m3_s = circuit["valve_kv_m3_h"] * opening / 3600.0
    # Valve: dp = rho_ref * g * k_v Q^2 with Q = Kv sqrt(dp / 1 bar).
    valve_k = KV_PRESSURE_DROP_PA / (KV_WATER_DENSITY_KG_M3 * GRAVITY_M_S2 * kv_m3_s ** 2)
    total_k = pump["curve_coefficient_s2_m5"] + circuit["resistance_s2_m5"] + valve_k
    volume_flow = math.sqrt(available / total_k)
    if volume_flow > pump["max_flow_m3_s"] * speed:
        raise ValueError("Operating point outside the declared pump curve")
    head = available - pump["curve_coefficient_s2_m5"] * volume_flow ** 2
    hydraulic = rho * GRAVITY_M_S2 * volume_flow * head
    shaft = hydraulic / pump["efficiency"]
    fraction = case["utility_loop"]["pump_loss_to_fluid_fraction"]
    return rho * volume_flow, hydraulic + fraction * (shaft - hydraulic)


def _augmented_matrix(case, inputs):
    tank, wall, jacket, loop = (case[key] for key in ("tank", "wall", "jacket", "utility_loop"))
    c_tank = tank["initial_mass_kg"] * tank["cp_J_kg_K"]
    c_wall = wall["heat_capacity_J_K"]
    c_jacket = jacket["mass_kg"] * jacket["cp_J_kg_K"]
    c_reservoir = loop["mass_kg"] * jacket["cp_J_kg_K"]
    mass_flow, pump_heat = loop_flow_and_pump_heat(case, inputs)
    g = mass_flow * jacket["cp_J_kg_K"]
    k_tw, k_jw, k_wa = wall["ua_tank_W_K"], wall["ua_jacket_W_K"], wall["ua_ambient_W_K"]
    k_ra = loop["ua_ambient_W_K"]
    ambient = inputs["ambient_temperature_K"]
    heater = loop["heater_efficiency"] * min(inputs["heater_power_request_W"], loop["heater_max_power_W"])
    # Rows: C dT/dt = sum of conductances times temperature differences + sources.
    a = np.zeros((5, 5))
    a[0, :] = [-k_tw, k_tw, 0.0, 0.0, inputs["agitator_power_W"]]
    a[1, :] = [k_tw, -(k_tw + k_jw + k_wa), k_jw, 0.0, k_wa * ambient]
    a[2, :] = [0.0, k_jw, -(k_jw + g), g, 0.0]
    a[3, :] = [0.0, 0.0, g, -(g + k_ra), heater + pump_heat + k_ra * ambient]
    a[:4] /= np.array([c_tank, c_wall, c_jacket, c_reservoir])[:, None]
    return a


def reference_temperatures(case, times=SAMPLE_TIMES):
    """Exact piecewise solution at ``times``; columns follow ``TEMPERATURES``."""
    _check_reference_scope(case)
    times = [float(value) for value in times]
    if times != sorted(set(times)) or times[0] < 0 or times[-1] > case["simulation"]["duration_s"]:
        raise ValueError("Reference times must be unique, increasing and inside the simulation")
    state = np.array([case["tank"]["initial_temperature_K"], case["wall"]["initial_temperature_K"],
                      case["jacket"]["initial_temperature_K"],
                      case["utility_loop"]["initial_temperature_K"], 1.0])
    inputs = copy.deepcopy(case["inputs"])
    changes = {float(event["time_s"]): event["changes"] for event in case["events"]}
    wanted, values, previous = set(times), {}, 0.0
    for time in sorted(wanted | set(changes) | {0.0}):
        state = expm(_augmented_matrix(case, inputs) * (time - previous)) @ state
        previous = time
        if time in wanted:
            values[time] = state[:4].copy()
        if time in changes:  # right-continuous inputs, continuous temperatures
            inputs.update(changes[time])
    return np.array([values[time] for time in times])


def trial_case(experiment_id, parameters=None):
    """Return the JSON case of one trial with ``parameters`` (default: truth)."""
    from dynamic_tank import default_thermal_loop_case  # configuration template only

    spec = next(item for item in TRIALS if item[0] == experiment_id)
    _, _, process_t0, reservoir_t0, inputs, events = spec
    case = default_thermal_loop_case()
    case["case_id"] = experiment_id
    case["title"] = "Ensayo sintético de circuito térmico: " + experiment_id
    case["controller"]["enabled"] = False
    case["tank"]["initial_mass_kg"] = 200.0
    case["utility_loop"].update(mass_kg=60.0, heater_max_power_W=8000.0,
                                initial_temperature_K=reservoir_t0)
    for section in ("tank", "wall", "jacket"):
        case[section]["initial_temperature_K"] = process_t0
    instrumentation = case["instrumentation"]
    instrumentation["valve_actuator"].update(enabled=False, initial_opening=inputs["valve_opening"])
    for name, sensor in instrumentation["temperature_sensors"].items():
        sensor.update(time_constant_s=0.0, bias_K=0.0, initial_temperature_K=process_t0)
    case["inputs"].update(inputs, ambient_temperature_K=288.15)
    case["events"] = [{"time_s": time, "changes": dict(change)} for time, change in events]
    case["simulation"].update(duration_s=1800.0, output_interval_s=50.0, max_step_s=10.0,
                              rtol=1e-9, atol=1e-9)
    for path, value in (parameters or TRUE_PARAMETERS).items():
        section, key = path.split(".")
        case[section][key] = float(value)
    case["provenance"] = {
        "data_kind": "synthetic",
        "source": "Referencia sintética por exponencial matricial; dynamic_calibration_thermal_reference.py.",
        "notes": "Caso límite analítico con verdad sintética; ningún dato de planta.",
    }
    return case


def predicted_relative_sd(true_parameters=None):
    """Local predicted relative standard deviation of each parameter (design check).

    Central-difference Jacobian of the independent reference over the
    calibration trials, residuals scaled by the synthetic noise (0.05 K), and
    covariance (J^T J)^-1.  Linearised and local: a design heuristic, not a
    confidence interval.  The calibrator is not imported.
    """
    truth = dict(true_parameters or TRUE_PARAMETERS)
    columns = {path: [] for path in truth}
    for experiment_id, role, *_ in TRIALS:
        if role != "calibration":
            continue
        for path, value in truth.items():
            step = DESIGN_JACOBIAN_RELATIVE_STEP * value
            high = reference_temperatures(trial_case(experiment_id, {**truth, path: value + step}))
            low = reference_temperatures(trial_case(experiment_id, {**truth, path: value - step}))
            # Derivative with respect to the relative change of the parameter.
            columns[path].append(((high - low) / (2 * DESIGN_JACOBIAN_RELATIVE_STEP)).ravel() / NOISE_K)
    jacobian = np.column_stack([np.concatenate(columns[path]) for path in truth])
    covariance = np.linalg.inv(jacobian.T @ jacobian)
    return {path: float(math.sqrt(covariance[index, index])) for index, path in enumerate(truth)}


def design_rule(true_parameters=None):
    limit = PARAMETER_RELATIVE_ERROR_THRESHOLD * DESIGN_SD_FRACTION_OF_THRESHOLD
    predicted = predicted_relative_sd(true_parameters)
    return {"rule": "predicted_local_relative_sd_le_threshold_times_fraction",
            "parameter_relative_error_threshold": PARAMETER_RELATIVE_ERROR_THRESHOLD,
            "fraction_of_threshold": DESIGN_SD_FRACTION_OF_THRESHOLD,
            "max_predicted_relative_sd": limit,
            "predicted_relative_sd": predicted,
            "passed": all(value <= limit for value in predicted.values()),
            "method": "central_difference_jacobian_of_expm_reference_on_calibration_trials_sigma_0.05_K"}


def write_thermal_loop_example(directory, *, noise=True, overwrite=False,
                               true_parameters=None, initial_estimates=None):
    """Write a complete labelled synthetic v3 study; refuse existing files by default.

    Alternative truth/starting values produce informative cases only; they are
    never written into the versioned example folder.
    """
    from dynamic_calibration_cli import _write_json

    root = Path(directory)
    truth_values = dict(true_parameters or TRUE_PARAMETERS)
    initial_values = dict(initial_estimates or INITIAL_ESTIMATES)
    alternative = truth_values != TRUE_PARAMETERS or initial_values != INITIAL_ESTIMATES
    versioned = Path(__file__).resolve().parent / "data" / "calibration_examples" / "thermal_loop"
    if alternative and root.resolve() == versioned:
        raise ValueError("Alternative truth or starting values are informative only; "
                         "use a temporary folder, not the versioned example")
    names = ["study.json", "reference.json"] + [trial[0] + suffix for trial in TRIALS
                                                 for suffix in (".json", ".csv")]
    if not overwrite and any((root / name).exists() for name in names):
        raise FileExistsError("The example would overwrite an existing file.")
    root.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)
    experiments, truths = [], {}
    source = ("Exponencial matricial independiente " + ("con ruido gaussiano sembrado" if noise
              else "sin ruido") + "; no son mediciones.")
    for experiment_id, role, *_ in TRIALS:
        truth = reference_temperatures(trial_case(experiment_id, truth_values))
        truths[experiment_id] = [[float(value) for value in row] for row in truth]
        observed = truth + rng.normal(0.0, NOISE_K, size=truth.shape) if noise else truth
        case = trial_case(experiment_id, initial_values)
        case["provenance"]["notes"] += " Parámetros iniciales deliberadamente distintos de la referencia."
        _write_json(root / (experiment_id + ".json"), case, overwrite=overwrite)
        with (root / (experiment_id + ".csv")).open("w" if overwrite else "x", newline="",
                                                     encoding="utf-8") as handle:
            writer = csv.writer(handle, lineterminator="\n")
            writer.writerow(["time_s", *TEMPERATURES,
                             *((name + "_uncertainty" for name in TEMPERATURES) if noise else ())])
            for time, row in zip(SAMPLE_TIMES, observed):
                writer.writerow([time, *(f"{value:.9f}" for value in row),
                                 *((NOISE_K,) * len(TEMPERATURES) if noise else ())])
        experiments.append({"experiment_id": experiment_id, "role": role,
                            "case_file": experiment_id + ".json",
                            "measurements_file": experiment_id + ".csv",
                            "data_kind": "synthetic", "source": source, "time_offset_s": 0.0})
    study = {
        "schema_version": "dynamic-calibration-study/v1",
        "study_id": "synthetic-thermal-loop-v3" + ("" if noise else "-noiseless"),
        "equipment_id": "synthetic-finite-thermal-loop-01",
        "parameters": [{"path": path, "initial": initial_values[path],
                        "lower": BOUNDS[path][0], "upper": BOUNDS[path][1]}
                       for path in truth_values],
        "observables": {name: {"scale_K": NOISE_K, "max_validation_rmse_K": 0.15,
                               "max_validation_abs_error_K": 0.3} for name in TEMPERATURES},
        "experiments": experiments,
        "options": {"max_evaluations": 100},
    }
    reference = {
        "data_kind": "synthetic",
        "classification": "analytical_limit_case_with_synthetic_truth_not_experimental_validation",
        "method": ("piecewise affine four-temperature system (tank, wall, jacket, reservoir) via "
                   "scipy.linalg.expm; separate pump/resistance intersection; not dynamic_tank integration"),
        "true_parameters": truth_values,
        "initial_estimates": initial_values,
        "initial_estimate_rule": {
            "fraction_of_truth": INITIAL_FRACTION_OF_TRUTH,
            "basis": "same fraction as the v1 example: 450/800 and 650/1200",
            "applied": not alternative,
        },
        "design_rule": design_rule(truth_values),
        "noise_standard_deviation_K": NOISE_K if noise else 0.0,
        "random_seed": SEED if noise else None,
        "sample_times_s": list(SAMPLE_TIMES),
        "noiseless_reference_K": {"columns": list(TEMPERATURES), **truths},
        "notes": "The criteria demonstrate the software only. They are not industrial acceptance tolerances.",
    }
    for name, payload in (("study.json", study), ("reference.json", reference)):
        _write_json(root / name, payload, overwrite=overwrite)
    return root / "study.json"


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Genera el estudio sintético v3 del circuito térmico.")
    parser.add_argument("directory")
    parser.add_argument("--noiseless", action="store_true", help="Sin ruido (verdad exacta).")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    print(write_thermal_loop_example(args.directory, noise=not args.noiseless, overwrite=args.overwrite))
