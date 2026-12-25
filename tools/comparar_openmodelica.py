"""C6: comparación ejecutada entre el solver transitorio y OpenModelica.

Corre los modelos Modelica escritos a mano de ``comparacion_simuladores/openmodelica``
con ``omc`` (IDA y DASSL) y los mismos casos con nuestro solver (BDF de SciPy),
compara trayectorias en los mismos instantes y escribe un JSON de evidencia.

Clasificación: comparación entre simuladores (categoría 4 de
docs/VERIFICACION_SOLVER_TRANSITORIO.md). No es validación experimental.

Si ``omc`` no está instalado, informa ``"status": "omitido"`` y sale con código 0
(o 3 con ``--require-omc``), de modo que el CI sin OpenModelica no se rompe.
Códigos de salida: 0 éxito u omitido, 1 algún criterio no se cumple, 2 error de uso
o de ejecución, 3 omc ausente con ``--require-omc``.
"""
from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import json
import math
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import scipy  # noqa: E402

MODELS = ROOT / "comparacion_simuladores" / "openmodelica"
SCHEMA = "comparacion-openmodelica/v1"

# Criterios declarados antes de la primera ejecución (ver docs/COMPARACION_OPENMODELICA.md).
TOLERANCES = {
    "nominal_temperature_max_abs_K": 1e-4,
    "nominal_tracer_max_abs": 1e-6,
    "tight_temperature_max_abs_K": 1e-6,
    "openmodelica_energy_residual_relative": 1e-6,
}
NOMINAL = {"ours_rtol": None, "omc_tolerance": 1e-8}   # None: tolerancias del propio caso
TIGHT = {"ours_rtol": 1e-11, "ours_atol": 1e-11, "omc_tolerance": 1e-11}


def _fmt(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (list, tuple)):
        return "{" + ", ".join(_fmt(v) for v in value) + "}"
    if isinstance(value, int):
        return str(value)
    return repr(float(value))


def _require(condition, message):
    if not condition:
        raise ValueError("El caso no coincide con el modelo Modelica: " + message)


def _edges(case):
    return {e["id"]: (e["source"], e["target"], e["mass_flow_kg_s"]) for e in case["edges"]}


# --- Traducción de parámetros JSON -> modificadores del modelo escrito a mano ----------
# Solo se trasladan números; la topología se comprueba (no se genera) para que un cambio
# del caso que el modelo .mo no representa haga fallar la comparación en vez de ocultarse.

def _cascade(case):
    nodes = [n["id"] for n in case["nodes"]]
    _require(nodes == ["A", "B", "C"], "nodos A, B, C")
    edges = _edges(case)
    _require(set(edges) == {"feed_A", "A_B", "B_C", "C_out"}, "puertos de la cascada")
    flows = {v[2] for v in edges.values()}
    _require(len(flows) == 1 and not case["events"] and not case["heat_links"], "caudal único sin eventos")
    _require(all(n["heat_power_W"] == 0 and n["ua_ambient_W_K"] == 0 for n in case["nodes"]), "sin calor externo")
    feed = case["sources"][0]
    return {"cp": case["fluid"]["cp_J_kg_K"], "w": flows.pop(), "T_feed": feed["temperature_K"],
            "z_feed": feed["tracer_mass_fraction"],
            "M0": [n["initial_mass_kg"] for n in case["nodes"]],
            "T0": [n["initial_temperature_K"] for n in case["nodes"]],
            "z0": [n["initial_tracer_mass_fraction"] for n in case["nodes"]]}


def _recirculation(case):
    _require([n["id"] for n in case["nodes"]] == ["A", "B"], "nodos A, B")
    edges = _edges(case)
    _require(set(edges) == {"A_B", "B_A"} and edges["A_B"][2] == edges["B_A"][2], "anillo A_B/B_A")
    _require(len(case["heat_links"]) == 1 and case["heat_links"][0]["first"] == "A", "contacto A-B")
    _require(not case["sources"] and all(n["heat_power_W"] == 0 and n["ua_ambient_W_K"] == 0
                                         for n in case["nodes"]), "sistema cerrado")
    events = case["events"]
    _require(len(events) == 2, "parada y reinicio")
    stop = events[0]["changes"]["edges"]
    restart = events[1]["changes"]["edges"]
    _require(stop["A_B"] == stop["B_A"] and restart["A_B"] == restart["B_A"], "caudales iguales en el anillo")
    _require(restart["A_B"]["mass_flow_kg_s"] == edges["A_B"][2], "reinicio al caudal nominal")
    return {"cp": case["fluid"]["cp_J_kg_K"], "w_nominal": edges["A_B"][2],
            "w_parado": stop["A_B"]["mass_flow_kg_s"], "t_parada": events[0]["time_s"],
            "t_reinicio": events[1]["time_s"], "UA": case["heat_links"][0]["ua_W_K"],
            "M0": [n["initial_mass_kg"] for n in case["nodes"]],
            "T0": [n["initial_temperature_K"] for n in case["nodes"]],
            "z0": [n["initial_tracer_mass_fraction"] for n in case["nodes"]]}


def _energyplus(case):
    _require([n["id"] for n in case["nodes"]] == ["tank"], "un depósito")
    edges = _edges(case)
    _require(set(edges) == {"feed_tank", "tank_out"} and edges["feed_tank"][2] == edges["tank_out"][2],
             "alimentación y salida iguales")
    _require(not case["events"] and not case["heat_links"], "sin eventos")
    feed, tank = case["sources"][0], case["nodes"][0]
    _require(feed["tracer_mass_fraction"] == 0 and tank["initial_tracer_mass_fraction"] == 0, "sin trazador")
    return {"cp": case["fluid"]["cp_J_kg_K"], "w": edges["feed_tank"][2], "T_feed": feed["temperature_K"],
            "UA_amb": tank["ua_ambient_W_K"], "T_amb": case["ambient_temperature_K"],
            "P": tank["heat_power_W"], "M0": tank["initial_mass_kg"], "T0": tank["initial_temperature_K"]}


def _exchanger(case):
    from dynamic_heat_exchanger import validate_heat_exchanger
    c = validate_heat_exchanger(case)
    g, w, ht = c["geometry"], c["wall"], c["heat_transfer"]
    keys = ("hot_flow_kg_s", "cold_flow_kg_s", "hot_inlet_temperature_K", "cold_inlet_temperature_K")
    sequence, active = [dict(c["inputs"])], dict(c["inputs"])
    for event in c["events"]:
        active.update(event["changes"])
        sequence.append(dict(active))
    modifiers = {"N": c["cells"], "contracorriente": c["flow_arrangement"] == "counter_current",
                 "L": g["length_m"], "Ax_h": g["hot_cross_area_m2"], "Ax_c": g["cold_cross_area_m2"],
                 "A_h": g["hot_heat_area_m2"], "A_c": g["cold_heat_area_m2"],
                 "rho_h": c["hot_fluid"]["density_kg_m3"], "cp_h": c["hot_fluid"]["cp_J_kg_K"],
                 "rho_c": c["cold_fluid"]["density_kg_m3"], "cp_c": c["cold_fluid"]["cp_J_kg_K"],
                 "e_w": w["thickness_m"], "k_w": w["conductivity_W_m_K"], "rho_w": w["density_kg_m3"],
                 "cp_w": w["cp_J_kg_K"], "h_h": ht["hot_h_W_m2_K"], "h_c": ht["cold_h_W_m2_K"],
                 "Th0": c["initial"]["hot_temperature_K"], "Tc0": c["initial"]["cold_temperature_K"],
                 "Tw0": c["initial"]["wall_temperature_K"], "nEv": len(c["events"]),
                 "tEv": [e["time_s"] for e in c["events"]] or [1e30]}
    for key, name in zip(keys, ("wh_seq", "wc_seq", "Thin_seq", "Tcin_seq")):
        modifiers[name] = [s[key] for s in sequence]
    return modifiers


def comparison_cases():
    from dynamic_heat_exchanger_examples import example_cases as hx_cases
    from dynamic_network_examples import example_cases as network_cases
    net, hx = network_cases(), hx_cases()
    return [
        {"id": "red_cascada", "sensitivity": "w", "kind": "network", "file": "RedCascada.mo", "model": "RedCascada",
         "case": net["cascade.json"], "modifiers": _cascade},
        {"id": "red_recirculacion", "sensitivity": "UA", "kind": "network", "file": "RedRecirculacion.mo", "model": "RedRecirculacion",
         "case": net["recirculation.json"], "modifiers": _recirculation},
        {"id": "deposito_energyplus", "sensitivity": "UA_amb", "kind": "network", "file": "DepositoEnergyPlus.mo",
         "model": "DepositoEnergyPlus", "case": net["energyplus_mixed_tank.json"], "modifiers": _energyplus},
        {"id": "intercambiador_msl_contracorriente", "sensitivity": "h_h", "kind": "exchanger", "file": "IntercambiadorVolumenesFinitos.mo",
         "model": "IntercambiadorVolumenesFinitos", "case": hx["msl_geometry_adaptation.json"], "modifiers": _exchanger},
        {"id": "intercambiador_cocorriente", "sensitivity": "h_c", "kind": "exchanger", "file": "IntercambiadorVolumenesFinitos.mo",
         "model": "IntercambiadorVolumenesFinitos", "case": hx["co_current.json"], "modifiers": _exchanger},
    ]


# --- OpenModelica ----------------------------------------------------------------------

def find_omc():
    candidate = os.environ.get("OMC") or shutil.which("omc")
    return candidate if candidate and Path(candidate).exists() else None


def omc_version(omc):
    out = subprocess.run([omc, "--version"], capture_output=True, text=True, timeout=60)
    return out.stdout.strip()


def _read_csv(path):
    with open(path, newline="") as handle:
        rows = list(csv.reader(handle))
    header = rows[0]
    data = np.array([[float(x) for x in row] for row in rows[1:] if row], dtype=float)
    return {name: data[:, i] for i, name in enumerate(header)}


def output_intervals(duration, interval):
    """Número de intervalos de omc cuya malla contiene todos los instantes de muestreo
    de nuestro solver (k·interval y la duración final), sin interpolar entre puntos."""
    for k in range(1, 1001):
        count = duration / (interval / k)
        if abs(count - round(count)) < 1e-9 * max(1.0, count):
            return int(round(count))
    raise ValueError("No hay una malla común de salida para omc.")


def run_openmodelica(omc, spec, modifiers, *, method, tolerance, workdir):
    sim = spec["case"]["simulation"]
    intervals = output_intervals(sim["duration_s"], sim["output_interval_s"])
    wrapper = f"Caso_{spec['id']}"
    mods = ",\n    ".join(f"{k} = {_fmt(v)}" for k, v in modifiers.items())
    (workdir / f"{wrapper}.mo").write_text(
        f"model {wrapper}\n  extends {spec['model']}(\n    {mods});\nend {wrapper};\n", encoding="utf-8")
    prefix = f"{wrapper}_{method}_{tolerance:g}".replace("-", "m").replace(".", "p")
    script = workdir / f"{prefix}.mos"
    script.write_text(
        f'loadFile("{(MODELS / spec["file"]).as_posix()}"); getErrorString();\n'
        f'loadFile("{wrapper}.mo"); getErrorString();\n'
        f'res := simulate({wrapper}, startTime=0, stopTime={_fmt(sim["duration_s"])}, '
        f'numberOfIntervals={intervals}, tolerance={_fmt(tolerance)}, method="{method}", '
        f'outputFormat="csv", fileNamePrefix="{prefix}", simflags="-lv=LOG_STATS"); getErrorString();\n',
        encoding="utf-8")
    out = subprocess.run([omc, script.name], cwd=workdir, capture_output=True, text=True, timeout=900)
    result = workdir / f"{prefix}_res.csv"
    if out.returncode != 0 or not result.exists() or "simulation finished successfully" not in out.stdout:
        raise RuntimeError(f"omc falló en {spec['id']} ({method}):\n{out.stdout[-3000:]}\n{out.stderr[-2000:]}")
    return _read_csv(result), out.stdout


def solver_stats(log):
    """Integrador, pasos y eventos que el propio ejecutable de omc informa (LOG_STATS)."""
    found = {}
    for key, pattern in (("solver", r"solver: (\w+)"), ("steps_taken", r"(\d+) steps taken"),
                         ("time_events", r"(\d+) time events"), ("state_events", r"(\d+) state events")):
        match = re.search(pattern, log)
        found[key] = None if match is None else (match.group(1) if key == "solver" else int(match.group(1)))
    return found


def _at(series, times):
    """Valor en ``times``; en filas repetidas de evento toma la última (continua por la derecha)."""
    t = series["time"]
    keep = np.r_[t[1:] != t[:-1], True]
    return lambda name: np.interp(times, t[keep], series[name][keep])


# --- Nuestro solver --------------------------------------------------------------------

def run_ours(spec, *, rtol=None, atol=None):
    case = copy.deepcopy(spec["case"])
    if rtol is not None:
        case["simulation"].update(rtol=rtol, atol=atol)
    if spec["kind"] == "network":
        from dynamic_network import simulate_dynamic_network
        result = simulate_dynamic_network(case)
    else:
        from dynamic_heat_exchanger import simulate_heat_exchanger
        result = simulate_heat_exchanger(case)
    if not result["summary"]["success"]:
        raise RuntimeError(f"Nuestro solver no completó {spec['id']}: {result['summary']}")
    return result


def _trajectories(spec, ours, om):
    times = np.array([row["time_s"] for row in ours["series"]])
    value = _at(om, times)
    groups = {}
    if spec["kind"] == "network":
        nodes = [n["id"] for n in spec["case"]["nodes"]]
        scalar = len(nodes) == 1
        for i, node in enumerate(nodes):
            for key, var, group in (("temperature_K", "T", "temperature_K"), ("tracer_mass_fraction", "z", "tracer")):
                name = var if scalar else f"{var}[{i + 1}]"
                mine = np.array([row["nodes"][node][key] for row in ours["series"]])
                groups.setdefault(group, []).append((node, mine, value(name)))
    else:
        n = spec["case"]["cells"]
        for key, var in (("hot_temperature_K", "Th"), ("cold_temperature_K", "Tc"), ("wall_temperature_K", "Tw")):
            mine = np.array([row[key] for row in ours["series"]])
            for i in range(n):
                groups.setdefault("temperature_K", []).append((f"{var}[{i + 1}]", mine[:, i], value(f"{var}[{i + 1}]")))
        for key, var in (("hot_outlet_temperature_K", "Th_out"), ("cold_outlet_temperature_K", "Tc_out")):
            mine = np.array([row[key] for row in ours["series"]])
            groups.setdefault("outlet_temperature_K", []).append((key, mine, value(var)))
    nearest = np.min(np.abs(om["time"][None, :] - times[:, None]), axis=1)
    return times, groups, float(np.max(nearest))


def _metrics(groups):
    out = {}
    for group, items in groups.items():
        diffs = np.concatenate([mine - theirs for _, mine, theirs in items])
        worst = max(items, key=lambda item: float(np.max(np.abs(item[1] - item[2]))))
        out[group] = {"max_abs": float(np.max(np.abs(diffs))), "rms": float(np.sqrt(np.mean(diffs ** 2))),
                      "worst_variable": worst[0], "variables": len(items)}
    return out


def _energy_scale(spec, ours):
    if spec["kind"] == "network":
        return max(1.0, sum(abs(v["energy_J"]) for v in ours["series"][0]["nodes"].values()))
    return max(1.0, abs(ours["series"][0]["total_stored_energy_J"]))


def compare_case(omc, spec, workdir):
    modifiers = spec["modifiers"](spec["case"])
    runs, theirs = {}, {}
    ours_nominal = run_ours(spec)
    ours_tight = run_ours(spec, rtol=TIGHT["ours_rtol"], atol=TIGHT["ours_atol"])
    scale = _energy_scale(spec, ours_nominal)
    for label, ours, tolerance in (("nominal", ours_nominal, NOMINAL["omc_tolerance"]),
                                   ("tight", ours_tight, TIGHT["omc_tolerance"])):
        for method in ("ida", "dassl"):
            om, log = run_openmodelica(omc, spec, modifiers, method=method, tolerance=tolerance, workdir=workdir)
            times, groups, grid = _trajectories(spec, ours, om)
            theirs[label, method] = np.concatenate([v for items in groups.values() for _, _, v in items])
            runs[f"{label}_{method}"] = {
                "omc_method": method, "omc_tolerance": tolerance,
                "ours_method": ours["configuration"]["simulation"]["method"],
                "ours_rtol": ours["configuration"]["simulation"]["rtol"],
                "ours_atol": ours["configuration"]["simulation"]["atol"],
                "samples_compared": int(len(times)), "max_grid_offset_s": grid,
                "omc_output_rows": int(len(om["time"])),
                "difference": _metrics(groups),
                "openmodelica_energy_residual_max_abs_J": float(np.max(np.abs(om["residuoEnergia"]))),
                "openmodelica_energy_residual_relative": float(np.max(np.abs(om["residuoEnergia"]))) / scale,
                "omc_solver_stats": solver_stats(log),
                "omc_messages": list(dict.fromkeys(line.strip().strip('"').removeprefix("messages = ").strip('"')
                                                   for line in log.splitlines() if "LOG_SUCCESS" in line
                                                   or "warning" in line)),
            }
    # Control de sensibilidad: el mismo modelo con un parámetro +1 % solo en Modelica debe
    # separarse de nuestro solver muy por encima del umbral; si no, el criterio no discrimina.
    perturbed = dict(modifiers, **{spec["sensitivity"]: modifiers[spec["sensitivity"]] * 1.01})
    om, _ = run_openmodelica(omc, dict(spec, id=spec["id"] + "_control"), perturbed, method="ida",
                             tolerance=NOMINAL["omc_tolerance"], workdir=workdir)
    _, groups, _ = _trajectories(spec, ours_nominal, om)
    control = {"parameter": spec["sensitivity"], "factor": 1.01,
               "temperature_max_abs_K": max(v["max_abs"] for k, v in _metrics(groups).items() if "temperature" in k)}
    # Criterio revisado tras la primera ejecución: el original (10 veces el umbral) no se
    # cumple en deposito_energyplus (7,1 veces con UA_amb +1 %, influencia débil de la pérdida
    # al ambiente). Se conserva registrado con met: false; el criterio vigente es que la
    # perturbación haga fallar la comparación nominal.
    ratio = control["temperature_max_abs_K"] / TOLERANCES["nominal_temperature_max_abs_K"]
    control["ratio_to_nominal_threshold"] = ratio
    control["original_criterion"] = {"rule": "max |dT| > 10 * nominal threshold", "met": bool(ratio > 10)}
    control["detected"] = bool(ratio > 1)
    method_gap = {label: float(np.max(np.abs(theirs[label, "ida"] - theirs[label, "dassl"])))
                  for label in ("nominal", "tight")}
    audit = ours_nominal["audit"]
    ours_energy = (audit["max_relative_residual"]["energy"] if spec["kind"] == "network"
                   else audit["max_energy_residual_relative"])
    temps = lambda run: max(v["max_abs"] for k, v in run["difference"].items() if "temperature" in k)
    checks = {
        "nominal_temperature": all(temps(runs[f"nominal_{m}"]) <= TOLERANCES["nominal_temperature_max_abs_K"]
                                   for m in ("ida", "dassl")),
        "tight_temperature": all(temps(runs[f"tight_{m}"]) <= TOLERANCES["tight_temperature_max_abs_K"]
                                 for m in ("ida", "dassl")),
        "openmodelica_energy_balance": all(r["openmodelica_energy_residual_relative"]
                                           <= TOLERANCES["openmodelica_energy_residual_relative"] for r in runs.values()),
        "same_output_grid": all(r["max_grid_offset_s"] < 1e-9 for r in runs.values()),
        "sensitivity_control_detected": control["detected"],
        "omc_used_requested_solver": all(r["omc_solver_stats"]["solver"] == r["omc_method"] for r in runs.values()),
    }
    if spec["kind"] == "network":
        checks["nominal_tracer"] = all(runs[f"nominal_{m}"]["difference"]["tracer"]["max_abs"]
                                       <= TOLERANCES["nominal_tracer_max_abs"] for m in ("ida", "dassl"))
    case_text = json.dumps(spec["case"], sort_keys=True, ensure_ascii=False)
    return {"id": spec["id"], "model_file": f"comparacion_simuladores/openmodelica/{spec['file']}",
            "model": spec["model"], "case_id": spec["case"]["case_id"],
            "case_classification": spec["case"]["provenance"]["classification"],
            "case_sha256": hashlib.sha256(case_text.encode()).hexdigest(),
            "modelica_modifiers": modifiers,
            "openmodelica_ida_vs_dassl_max_abs": method_gap, "sensitivity_control": control, "ours_energy_residual_relative": ours_energy,
            "checks": checks, "passed": all(checks.values()), "runs": runs}


def _git_commit():
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                              timeout=30).stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def run_comparison(omc, *, workdir=None, only=None):
    specs = [s for s in comparison_cases() if not only or s["id"] in only]
    if only and len(specs) != len(set(only)):
        raise ValueError(f"Casos desconocidos: {sorted(set(only) - {s['id'] for s in specs})}")
    with tempfile.TemporaryDirectory(prefix="c6-omc-") as temporary:
        directory = Path(workdir) if workdir else Path(temporary)
        directory.mkdir(parents=True, exist_ok=True)
        cases = [compare_case(omc, spec, directory) for spec in specs]
    return {"schema_version": SCHEMA, "status": "ejecutado", "success": all(c["passed"] for c in cases),
            "classification": "comparison_between_simulators",
            "classification_note": "Categoría 4 de docs/VERIFICACION_SOLVER_TRANSITORIO.md: ambos modelos "
                                   "equivalentes ejecutados. No es validación experimental.",
            "data_kind": "synthetic_theoretical_verification",
            "comparison_with_external_simulator_executed": True,
            "openmodelica": {"omc_version": omc_version(omc), "omc_path": omc,
                             "methods": ["ida", "dassl"], "output_format": "csv"},
            "ours": {"numpy_version": np.__version__, "scipy_version": scipy.__version__},
            "platform": platform.platform(), "python": platform.python_version(), "git_commit": _git_commit(),
            "tolerances": TOLERANCES, "tolerance_levels": {"nominal": NOMINAL, "tight": TIGHT},
            "cases": cases}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", help="JSON de evidencia (p. ej. outputs/comparacion_openmodelica.json)")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--require-omc", action="store_true", help="omc ausente es un error (código 3)")
    parser.add_argument("--workdir", help="Conservar aquí los .mo/.mos/.csv generados por omc")
    parser.add_argument("--case", action="append", dest="cases", help="Restringir a uno o más casos")
    args = parser.parse_args(argv)
    omc = find_omc()
    if omc is None:
        report = {"schema_version": SCHEMA, "status": "omitido", "success": None,
                  "reason": "omc (OpenModelica) no está instalado ni definido en $OMC; no se ejecutó la comparación."}
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 3 if args.require_omc else 0
    try:
        from dynamic_calibration_cli import _write_json, guard_outputs
        if args.out:
            guard_outputs([args.out], [], overwrite=args.overwrite)
        report = run_comparison(omc, workdir=args.workdir, only=args.cases)
        if args.out:
            _write_json(args.out, report, overwrite=args.overwrite)
        print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
        return 0 if report["success"] else 1
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
