"""Adaptador explícito del piloto (dynamic-tank v1/v2/v3) a una red dynamic-network/v1.

El compilador traduce un caso de tanque con camisa a una red pública de
inventarios con caudales impuestos. La hidráulica de bomba y válvula se evalúa
una vez por intervalo de entradas constantes con ``solve_circuit`` y se escribe
como caudal impuesto; la red no resuelve presiones.

Convenciones visibles (ver docs/PILOTO_EN_RED.md):

* El líquido del tanque es un inventario ``variable``; la pared, la camisa y el
  depósito del circuito v3 son inventarios ``fixed``.
* La pared es un sólido sin materia que fluya. Para que el resultado sea JSON v1
  público (sin ``_materials``), se representa con una **masa equivalente**
  ``m_eq = heat_capacity_J_K / cp`` del fluido común. Su energía sensible es
  idéntica a la del piloto; su masa no es líquido y se excluye de los totales
  de masa de líquido que informa este módulo.
* Solo se aceptan entradas prescritas: PI, actuador dinámico, lecturas
  indicadas de sensores, fluidos distintos en camisa y tanque, cambios de
  temperatura ambiente y puntos hidráulicos fuera de la curva se rechazan con
  ``ValueError``.

Todas las magnitudes son SI. Una trayectoria coincidente verifica el adaptador
y ambos integradores; no acredita una instalación experimental.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
from collections.abc import Mapping
from typing import Any

import numpy as np

from dynamic_hydraulics import solve_circuit
from dynamic_network import SCHEMA_VERSION as NETWORK_SCHEMA_VERSION
from dynamic_network import simulate_dynamic_network, validate_network
from dynamic_tank import (
    INSTRUMENTED_SCHEMA_VERSION, REFERENCE_TEMPERATURE_K, SCHEMA_VERSION as TANK_V1,
    THERMAL_LOOP_SCHEMA_VERSION, simulate_dynamic_tank, validate_case,
)
from dynamic_thermal_loop import heater_power, pump_heat_to_liquid

COMPILER_VERSION = "1.0.0"
COMPARISON_SCHEMA_VERSION = "dynamic-pilot-network-comparison/v1"
# Holgura de masa de los inventarios fijos: solo cumple min < inicial < max de la
# red; un inventario fijo no cambia de masa y nunca alcanza estos límites.
FIXED_MASS_BAND = (0.5, 2.0)

NODE_TANK, NODE_WALL, NODE_JACKET, NODE_RESERVOIR = "tank", "wall", "jacket", "utility_reservoir"
SOURCE_FEED, SOURCE_UTILITY = "feed", "utility_supply"
EDGE_FEED, EDGE_OUTLET = "feed_to_tank", "tank_outlet"
EDGE_UTILITY_IN, EDGE_UTILITY_OUT = "utility_to_jacket", "jacket_return"
EDGE_LOOP_SUPPLY, EDGE_LOOP_RETURN = "reservoir_to_jacket", "jacket_to_reservoir"
LINK_WALL_TANK, LINK_WALL_JACKET = "wall_tank", "wall_jacket"

# Entradas del piloto sin efecto sobre la trayectoria física con el PI deshabilitado.
_INERT_INPUTS = {"temperature_setpoint_K"}


def _sha256(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     allow_nan=False).encode()).hexdigest()


def _hydraulics(case: Mapping[str, Any], inputs: Mapping[str, Any]) -> dict[str, Any]:
    """Punto de operación cuasiestacionario para entradas constantes (API pública)."""
    pump = dict(case["pump"])
    if case["schema_version"] == THERMAL_LOOP_SCHEMA_VERSION:
        pump["speed_fraction"] = inputs["pump_speed_fraction"]
    return solve_circuit(pump, case["circuit"], inputs["valve_opening"], case["jacket"]["density_kg_m3"])


def _prescribed_parameters(case: Mapping[str, Any], inputs: Mapping[str, Any], when: str) -> tuple[dict, dict]:
    """Valores de red equivalentes a un intervalo de entradas constantes del piloto."""
    hydro = _hydraulics(case, inputs)
    if not hydro["operating_point_valid"]:
        raise ValueError(f"{when}: punto hidráulico fuera de la curva de bomba declarada "
                         "(operating_point_valid=False); el piloto se detiene ahí y no hay "
                         "caudal impuesto equivalente.")
    flow = float(hydro["mass_flow_kg_s"])
    loop = case.get("utility_loop")
    params = {
        "edges": {EDGE_FEED: float(inputs["feed_flow_kg_s"]), EDGE_OUTLET: float(inputs["outlet_flow_kg_s"])},
        "sources": {SOURCE_FEED: {"temperature_K": float(inputs["feed_temperature_K"]),
                                  "tracer_mass_fraction": float(inputs["feed_tracer_mass_fraction"])}},
        "nodes": {NODE_TANK: float(inputs["agitator_power_W"])},
    }
    detail = {"valve_opening": float(inputs["valve_opening"]), "mass_flow_kg_s": flow,
              "flow_m3_s": float(hydro["flow_m3_s"]), "hydraulic_power_W": float(hydro["hydraulic_power_W"]),
              "shaft_power_W": float(hydro["shaft_power_W"]),
              "operating_point_valid": bool(hydro["operating_point_valid"])}
    if loop:
        heater = heater_power(inputs["heater_power_request_W"], loop["heater_max_power_W"], loop["heater_efficiency"])
        pump_heat = pump_heat_to_liquid(hydro["hydraulic_power_W"], hydro["shaft_power_W"],
                                        loop["pump_loss_to_fluid_fraction"])
        params["edges"].update({EDGE_LOOP_SUPPLY: flow, EDGE_LOOP_RETURN: flow})
        params["nodes"][NODE_JACKET] = 0.0
        params["nodes"][NODE_RESERVOIR] = float(heater["heater_heat_W"] + pump_heat)
        detail.update(pump_speed_fraction=float(inputs["pump_speed_fraction"]),
                      heater_heat_W=float(heater["heater_heat_W"]), pump_heat_to_loop_W=float(pump_heat),
                      heater_saturated=bool(heater["heater_saturated"]))
    else:
        params["edges"].update({EDGE_UTILITY_IN: flow, EDGE_UTILITY_OUT: flow})
        params["sources"][SOURCE_UTILITY] = {"temperature_K": float(inputs["utility_supply_temperature_K"])}
        params["nodes"][NODE_JACKET] = float(case["jacket"]["pump_heat_fraction"] * hydro["shaft_power_W"])
        detail.update(pump_speed_fraction=float(case["pump"]["speed_fraction"]),
                      pump_heat_to_jacket_W=params["nodes"][NODE_JACKET])
    return params, detail


def _diff(previous: dict, current: dict) -> dict:
    """Cambios de red (solo secciones y campos admitidos por eventos v1)."""
    changes: dict[str, dict] = {}
    for identifier, value in current["edges"].items():
        if value != previous["edges"][identifier]:
            changes.setdefault("edges", {})[identifier] = {"mass_flow_kg_s": value}
    for identifier, values in current["sources"].items():
        for key, value in values.items():
            if value != previous["sources"][identifier][key]:
                changes.setdefault("sources", {}).setdefault(identifier, {})[key] = value
    for identifier, value in current["nodes"].items():
        if value != previous["nodes"][identifier]:
            changes.setdefault("nodes", {})[identifier] = {"heat_power_W": value}
    return changes


def _fixed_node(identifier: str, mass: float, temperature: float, heat: float, ua: float) -> dict:
    low, high = FIXED_MASS_BAND
    return {"id": identifier, "initial_mass_kg": float(mass), "min_mass_kg": float(low * mass),
            "max_mass_kg": float(high * mass), "initial_temperature_K": float(temperature),
            "initial_tracer_mass_fraction": 0.0, "inventory_mode": "fixed",
            "heat_power_W": float(heat), "ua_ambient_W_K": float(ua)}


def compile_pilot_to_network(config: Mapping[str, Any], *, disable_controller: bool = False,
                             require_indicated_readings: bool = False) -> dict[str, Any]:
    """Compila un caso dynamic-tank v1/v2/v3 a una red dynamic-network/v1 equivalente.

    ``disable_controller=True`` es una adaptación explícita: apaga el PI antes de
    compilar y lo declara en ``mapping`` y en ``provenance.notes``. Sin ella, un
    PI habilitado se rechaza. ``require_indicated_readings=True`` rechaza casos
    con sensores (la red no produce lecturas indicadas).

    Devuelve ``{"network", "mapping", "equivalent_wall_mass_kg", "rejected_features"}``.
    ``rejected_features`` queda vacío: cualquier característica no convertible
    detiene la compilación con ``ValueError``.
    """
    source = copy.deepcopy(dict(config)) if isinstance(config, Mapping) else config
    adaptations: list[str] = []
    if (disable_controller and isinstance(source, Mapping) and isinstance(source.get("controller"), Mapping)
            and source["controller"].get("enabled") is True):
        source["controller"]["enabled"] = False
        adaptations.append("controller.enabled cambiado a false antes de compilar (PI deshabilitado).")
    case = validate_case(source)
    version = case["schema_version"]
    loop = case.get("utility_loop")
    tank, wall, jacket, sim = case["tank"], case["wall"], case["jacket"], case["simulation"]
    if case["controller"]["enabled"]:
        raise ValueError("controller.enabled: el PI muestreado no es convertible a una red de caudales "
                         "impuestos; deshabilítelo de forma explícita (disable_controller=True / --disable-pi).")
    ignored: list[dict[str, str]] = []
    instrumentation = case.get("instrumentation")
    if instrumentation:
        if instrumentation["valve_actuator"]["enabled"]:
            raise ValueError("instrumentation.valve_actuator.enabled: el actuador dinámico de válvula no es "
                             "convertible; la red solo admite caudales constantes por intervalo.")
        if require_indicated_readings:
            raise ValueError("instrumentation.temperature_sensors: la red no calcula lecturas indicadas de "
                             "sensores; solo se convierten entradas prescritas.")
        ignored.append({"field": "instrumentation.temperature_sensors",
                        "reason": "Sensores no invasivos: no alteran la trayectoria física con el PI deshabilitado; "
                                  "la red no informa lecturas indicadas."})
        ignored.append({"field": "instrumentation.valve_actuator",
                        "reason": "Actuador deshabilitado: la posición sigue a la orden de forma ideal."})
    if instrumentation:  # v2 y v3 tienen tracking_time_s
        ignored.append({"field": "instrumentation.tracking_time_s", "reason": "Solo afecta al PI, deshabilitado."})
    if jacket["cp_J_kg_K"] != tank["cp_J_kg_K"] or jacket["density_kg_m3"] != tank["density_kg_m3"]:
        raise ValueError("jacket.cp_J_kg_K/jacket.density_kg_m3: dynamic-network/v1 exige un fluido común; "
                         f"tanque cp={tank['cp_J_kg_K']:g}, rho={tank['density_kg_m3']:g}; "
                         f"camisa cp={jacket['cp_J_kg_K']:g}, rho={jacket['density_kg_m3']:g}.")
    cp = tank["cp_J_kg_K"]
    ambient = case["inputs"]["ambient_temperature_K"]
    inputs = dict(case["inputs"])
    params, detail = _prescribed_parameters(case, inputs, "t=0")
    initial_params = copy.deepcopy(params)
    segments = [{"time_s": 0.0, **detail}]
    events: list[dict[str, Any]] = []
    dropped: list[dict[str, Any]] = []
    for event in case["events"]:
        time, changes = float(event["time_s"]), event["changes"]
        if "ambient_temperature_K" in changes and changes["ambient_temperature_K"] != inputs["ambient_temperature_K"]:
            raise ValueError(f"events t={time:g} s: cambiar ambient_temperature_K no es convertible; "
                             "la red tiene una temperatura ambiente única sin eventos.")
        inputs.update(changes)
        current, detail = _prescribed_parameters(case, inputs, f"evento t={time:g} s")
        segments.append({"time_s": time, **detail})
        network_changes = _diff(params, current)
        params = current
        if network_changes:
            events.append({"time_s": time, "changes": network_changes})
        else:
            dropped.append({"time_s": time, "pilot_changes": dict(changes),
                            "reason": "Sin efecto físico con el PI deshabilitado (p. ej. consigna) o valores repetidos."})
        for key in sorted(set(changes) & _INERT_INPUTS):
            ignored.append({"field": f"events[t={time:g}].{key}", "reason": "Consigna sin PI: no afecta la trayectoria."})
    equivalent_wall_mass = wall["heat_capacity_J_K"] / cp
    if not math.isfinite(equivalent_wall_mass) or equivalent_wall_mass <= 0:
        raise ValueError("wall.heat_capacity_J_K: masa equivalente de pared no representable.")
    nodes = [
        {"id": NODE_TANK, "initial_mass_kg": tank["initial_mass_kg"], "min_mass_kg": tank["min_mass_kg"],
         "max_mass_kg": tank["density_kg_m3"] * tank["volume_capacity_m3"],
         "initial_temperature_K": tank["initial_temperature_K"],
         "initial_tracer_mass_fraction": tank["initial_tracer_mass_fraction"], "inventory_mode": "variable",
         "heat_power_W": initial_params["nodes"][NODE_TANK], "ua_ambient_W_K": 0.0},
        _fixed_node(NODE_WALL, equivalent_wall_mass, wall["initial_temperature_K"], 0.0, wall["ua_ambient_W_K"]),
        _fixed_node(NODE_JACKET, jacket["mass_kg"], jacket["initial_temperature_K"],
                    initial_params["nodes"][NODE_JACKET], 0.0),
    ]
    sources = [{"id": SOURCE_FEED, **initial_params["sources"][SOURCE_FEED]}]
    edges = [{"id": EDGE_FEED, "source": SOURCE_FEED, "target": NODE_TANK,
              "mass_flow_kg_s": initial_params["edges"][EDGE_FEED]},
             {"id": EDGE_OUTLET, "source": NODE_TANK, "target": None,
              "mass_flow_kg_s": initial_params["edges"][EDGE_OUTLET]}]
    if loop:
        nodes.append(_fixed_node(NODE_RESERVOIR, loop["mass_kg"], loop["initial_temperature_K"],
                                 initial_params["nodes"][NODE_RESERVOIR], loop["ua_ambient_W_K"]))
        edges += [{"id": EDGE_LOOP_SUPPLY, "source": NODE_RESERVOIR, "target": NODE_JACKET,
                   "mass_flow_kg_s": initial_params["edges"][EDGE_LOOP_SUPPLY]},
                  {"id": EDGE_LOOP_RETURN, "source": NODE_JACKET, "target": NODE_RESERVOIR,
                   "mass_flow_kg_s": initial_params["edges"][EDGE_LOOP_RETURN]}]
    else:
        sources.append({"id": SOURCE_UTILITY, "tracer_mass_fraction": 0.0,
                        **initial_params["sources"][SOURCE_UTILITY]})
        edges += [{"id": EDGE_UTILITY_IN, "source": SOURCE_UTILITY, "target": NODE_JACKET,
                   "mass_flow_kg_s": initial_params["edges"][EDGE_UTILITY_IN]},
                  {"id": EDGE_UTILITY_OUT, "source": NODE_JACKET, "target": None,
                   "mass_flow_kg_s": initial_params["edges"][EDGE_UTILITY_OUT]}]
    heat_links = [{"id": LINK_WALL_TANK, "first": NODE_WALL, "second": NODE_TANK, "ua_W_K": wall["ua_tank_W_K"]},
                  {"id": LINK_WALL_JACKET, "first": NODE_WALL, "second": NODE_JACKET, "ua_W_K": wall["ua_jacket_W_K"]}]
    notes = [f"Compilado por dynamic_pilot_network.py {COMPILER_VERSION} desde {case['case_id']} ({version}).",
             f"Pared representada como inventario fijo de masa equivalente {equivalent_wall_mass:.12g} kg = "
             f"heat_capacity_J_K/cp; no es líquido y se excluye de la masa de líquido.",
             "Caudales de camisa calculados con solve_circuit por intervalo de entradas constantes.",
             "Inventarios fijos con límites de masa 0.5x-2x solo para cumplir el formato; no cambian de masa.",
             *adaptations, f"Procedencia del piloto: {case['provenance']['source']}"]
    network = {
        "schema_version": NETWORK_SCHEMA_VERSION,
        "case_id": f"{case['case_id']}-network",
        "title": f"{case['title']} (red compilada)",
        "provenance": {"classification": "documented_adaptation",
                       "source": f"Caso piloto {case['case_id']} ({version}); compilación determinista "
                                 f"dynamic_pilot_network {COMPILER_VERSION}.",
                       "notes": " ".join(notes)},
        "fluid": {"cp_J_kg_K": cp, "density_kg_m3": tank["density_kg_m3"]},
        "nodes": nodes, "sources": sources, "edges": edges, "heat_links": heat_links,
        "ambient_temperature_K": ambient,
        "simulation": {key: sim[key] for key in ("duration_s", "output_interval_s", "max_step_s", "rtol", "atol",
                                                 "method", "min_temperature_K", "max_temperature_K")},
        "events": events,
    }
    try:
        network = validate_network(network)
    except ValueError as exc:
        raise ValueError(f"La red compilada no es admisible en {NETWORK_SCHEMA_VERSION}: {exc}") from exc
    mapping = {
        "compiler_version": COMPILER_VERSION,
        "pilot_schema_version": version, "pilot_case_id": case["case_id"],
        "pilot_config_sha256": _sha256(case),
        "nodes": {NODE_TANK: "tank (líquido, inventario variable)",
                  NODE_WALL: "wall (sólido, masa equivalente)",
                  NODE_JACKET: "jacket (inventario fijo)",
                  **({NODE_RESERVOIR: "utility_loop (depósito, inventario fijo)"} if loop else {})},
        "sources": {SOURCE_FEED: "inputs.feed_*",
                    **({} if loop else {SOURCE_UTILITY: "inputs.utility_supply_temperature_K"})},
        "liquid_nodes": [NODE_TANK, NODE_JACKET, *([NODE_RESERVOIR] if loop else [])],
        "solid_equivalent_nodes": [NODE_WALL],
        "hydraulic_segments": segments,
        "dropped_events": dropped,
        "ignored_features": ignored,
        "adaptations": adaptations,
    }
    return {"network": network, "mapping": mapping, "equivalent_wall_mass_kg": float(equivalent_wall_mass),
            "rejected_features": []}


def network_parameters_at(network: Mapping[str, Any], time_s: float) -> dict[str, Any]:
    """Parámetros prescritos vigentes en ``time_s`` (convención continua por la derecha)."""
    state = {"edges": {e["id"]: e["mass_flow_kg_s"] for e in network["edges"]},
             "nodes": {n["id"]: n["heat_power_W"] for n in network["nodes"]},
             "sources": {s["id"]: {"temperature_K": s["temperature_K"],
                                   "tracer_mass_fraction": s["tracer_mass_fraction"]} for s in network["sources"]}}
    for event in network["events"]:
        if event["time_s"] > time_s:
            break
        for identifier, values in event["changes"].get("edges", {}).items():
            state["edges"][identifier] = values["mass_flow_kg_s"]
        for identifier, values in event["changes"].get("nodes", {}).items():
            state["nodes"][identifier] = values["heat_power_W"]
        for identifier, values in event["changes"].get("sources", {}).items():
            state["sources"][identifier].update(values)
    return state


def _relative(a: float, b: float, floor: float) -> float:
    return abs(a - b) / max(abs(b), floor)


def compare_pilot_and_network(config: Mapping[str, Any], *, disable_controller: bool = False,
                              compiled: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Simula el piloto y su red compilada con los dos motores de producción y compara.

    Las muestras se emparejan por tiempo exacto (ambos usan la misma rejilla de
    salida y los instantes de eventos). La masa de pared equivalente no entra en
    la masa de líquido comparada.
    """
    compiled = compiled or compile_pilot_to_network(config, disable_controller=disable_controller)
    pilot_case = copy.deepcopy(dict(config))
    if disable_controller:
        pilot_case["controller"] = dict(pilot_case["controller"], enabled=False)
    pilot = simulate_dynamic_tank(pilot_case)
    network = simulate_dynamic_network(compiled["network"])
    loop = "utility_loop" in pilot["configuration"]
    pilot_rows = {row["time_s"]: row for row in pilot["series"]}
    net_rows = {row["time_s"]: row for row in network["series"]}
    times = sorted(set(pilot_rows) & set(net_rows))
    if not times:
        raise ValueError("Sin instantes comunes entre piloto y red.")
    pairs = [("tank", "tank_temperature_K"), ("wall", "wall_temperature_K"), ("jacket", "jacket_temperature_K")]
    if loop:
        pairs.append((NODE_RESERVOIR, "utility_reservoir_temperature_K"))
    temperature_error = {node: 0.0 for node, _ in pairs}
    mass_error = tracer_error = energy_error = 0.0
    liquid_mass_error = 0.0
    heat_error: dict[str, float] = {}
    flow_error = 0.0
    wall_mass = compiled["equivalent_wall_mass_kg"]
    liquid_nodes = compiled["mapping"]["liquid_nodes"]
    pilot_liquid_fixed = (pilot["configuration"]["jacket"]["mass_kg"]
                          + (pilot["configuration"]["utility_loop"]["mass_kg"] if loop else 0.0))
    for time in times:
        p, n = pilot_rows[time], net_rows[time]["nodes"]
        for node, key in pairs:
            temperature_error[node] = max(temperature_error[node], abs(n[node]["temperature_K"] - p[key]))
        mass_error = max(mass_error, _relative(n["tank"]["mass_kg"], p["mass_kg"], 1.0))
        tracer_error = max(tracer_error, abs(n["tank"]["tracer_mass_fraction"] - p["tracer_mass_fraction"]))
        network_energy = math.fsum(values["energy_J"] for values in n.values())
        energy_error = max(energy_error, _relative(network_energy, p["total_stored_energy_J"], 1.0))
        network_liquid = math.fsum(n[node]["mass_kg"] for node in liquid_nodes)
        liquid_mass_error = max(liquid_mass_error, _relative(network_liquid, p["mass_kg"] + pilot_liquid_fixed, 1.0))
        prescribed = network_parameters_at(compiled["network"], time)
        utility_edge = EDGE_LOOP_SUPPLY if loop else EDGE_UTILITY_IN
        flow_error = max(flow_error, _relative(prescribed["edges"][utility_edge], p["utility_flow_kg_s"], 1e-300)
                         if p["utility_flow_kg_s"] or prescribed["edges"][utility_edge] else 0.0)
        heats = ({NODE_RESERVOIR: p["heater_heat_W"] + p["pump_heat_to_loop_W"]} if loop
                 else {NODE_JACKET: p["pump_heat_to_jacket_W"]})
        for node, value in heats.items():
            error = (_relative(prescribed["nodes"][node], value, 1e-300)
                     if value or prescribed["nodes"][node] else 0.0)
            heat_error[node] = max(heat_error.get(node, 0.0), error)
    initial = pilot_rows[0.0], net_rows[0.0]["nodes"]
    initial_energy_error = _relative(math.fsum(v["energy_J"] for v in initial[1].values()),
                                     initial[0]["total_stored_energy_J"], 1.0)
    return {
        "schema_version": COMPARISON_SCHEMA_VERSION,
        "data_kind": "synthetic_theoretical_verification",
        "comparison_with_external_simulator_executed": False,
        "pilot_case_id": pilot["configuration"]["case_id"],
        "pilot_schema_version": pilot["schema_version"],
        "pilot_config_sha256": pilot["metadata"]["config_sha256"],
        "network_config_sha256": network["metadata"]["config_sha256"],
        "equivalent_wall_mass_kg": wall_mass,
        "mapping": compiled["mapping"],
        "pilot_summary": pilot["summary"], "network_summary": network["summary"],
        "pilot_audit": pilot["audit"], "network_audit": network["audit"],
        "compared_samples": len(times),
        "time_grids_identical": set(pilot_rows) == set(net_rows),
        "max_abs_temperature_error_K": temperature_error,
        "max_relative_tank_mass_error": mass_error,
        "max_relative_liquid_mass_error_excluding_wall": liquid_mass_error,
        "max_abs_tracer_mass_fraction_error": tracer_error,
        "max_relative_total_energy_error": energy_error,
        "initial_total_energy_relative_error": initial_energy_error,
        "max_relative_heat_power_error": heat_error,
        "max_relative_utility_flow_error": flow_error,
        "network_max_relative_residual": max(network["audit"]["max_relative_residual"].values()),
    }


def _reference_matrix(case: Mapping[str, Any]) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """Matriz lineal dT/dt = A T + b desde capacidades y conductancias del piloto.

    Construcción independiente de ambos integradores (útil para masa constante
    sin eventos). Estados: tanque, pared, camisa y, en v3, depósito.
    """
    c = validate_case(case)
    t, w, j, i = c["tank"], c["wall"], c["jacket"], c["inputs"]
    if i["feed_flow_kg_s"] != i["outlet_flow_kg_s"] or c["events"]:
        raise ValueError("La referencia expm exige masa constante y ausencia de eventos.")
    loop = c.get("utility_loop")
    cp = t["cp_J_kg_K"]
    hydro = _hydraulics(c, i)
    flow_cp = hydro["mass_flow_kg_s"] * j["cp_J_kg_K"]
    feed_cp = i["feed_flow_kg_s"] * cp
    names = ["tank", "wall", "jacket"] + (["utility_reservoir"] if loop else [])
    capacity = [t["initial_mass_kg"] * cp, w["heat_capacity_J_K"], j["mass_kg"] * j["cp_J_kg_K"]]
    size = len(names)
    G = np.zeros((size, size))   # conductancias simétricas entre estados
    A = np.zeros((size, size))
    b = np.zeros(size)
    G[0, 1] = G[1, 0] = w["ua_tank_W_K"]
    G[1, 2] = G[2, 1] = w["ua_jacket_W_K"]
    for k in range(size):
        A[k, :] += G[k, :]
        A[k, k] -= G[k, :].sum()
    A[0, 0] -= feed_cp
    b[0] += feed_cp * i["feed_temperature_K"] + i["agitator_power_W"]
    A[1, 1] -= w["ua_ambient_W_K"]
    b[1] += w["ua_ambient_W_K"] * i["ambient_temperature_K"]
    if loop:
        capacity.append(loop["mass_kg"] * j["cp_J_kg_K"])
        A[2, 2] -= flow_cp; A[2, 3] += flow_cp
        A[3, 3] -= flow_cp + loop["ua_ambient_W_K"]; A[3, 2] += flow_cp
        heater = heater_power(i["heater_power_request_W"], loop["heater_max_power_W"], loop["heater_efficiency"])
        b[3] += (loop["ua_ambient_W_K"] * i["ambient_temperature_K"] + heater["heater_heat_W"]
                 + pump_heat_to_liquid(hydro["hydraulic_power_W"], hydro["shaft_power_W"],
                                       loop["pump_loss_to_fluid_fraction"]))
    else:
        A[2, 2] -= flow_cp
        b[2] += flow_cp * i["utility_supply_temperature_K"] + j["pump_heat_fraction"] * hydro["shaft_power_W"]
    capacity = np.array(capacity)
    return A / capacity[:, None], b / capacity, names


def expm_reference(case: Mapping[str, Any], times: list[float]) -> dict[str, np.ndarray]:
    """Temperaturas exactas por exponencial de matriz aumentada [[A, b], [0, 0]]."""
    from scipy.linalg import expm
    A, b, names = _reference_matrix(case)
    c = validate_case(case)
    size = len(names)
    augmented = np.zeros((size + 1, size + 1))
    augmented[:size, :size], augmented[:size, size] = A, b
    initial = [c["tank"]["initial_temperature_K"], c["wall"]["initial_temperature_K"],
               c["jacket"]["initial_temperature_K"]]
    if size == 4:
        initial.append(c["utility_loop"]["initial_temperature_K"])
    x0 = np.append(np.array(initial) - REFERENCE_TEMPERATURE_K, 1.0)
    shift = np.append(np.full(size, REFERENCE_TEMPERATURE_K), 0.0)
    # Trabajar en desviaciones respecto a 273.15 K mejora el condicionamiento; el
    # término constante se corrige para que dT/dt = A T + b siga siendo exacto.
    augmented[:size, size] = b + A @ np.full(size, REFERENCE_TEMPERATURE_K)
    profile = np.array([(expm(augmented * time) @ x0 + shift)[:size] for time in times])
    return {name: profile[:, k] for k, name in enumerate(names)}


EXAMPLE_SOURCES = {
    "heating_500kg_network.json": ("data/dynamic_examples/heating_500kg.json", True),
    "thermal_loop_network.json": ("data/thermal_loop_examples/coupled_disturbances.json", False),
}


def example_networks(root: str | None = None) -> dict[str, dict[str, Any]]:
    """Redes de data/pilot_network_examples regeneradas desde sus casos piloto.

    ``heating_500kg`` se compila con el PI deshabilitado de forma explícita;
    ``coupled_disturbances`` ya tiene el PI y el actuador deshabilitados.
    """
    from pathlib import Path
    base = Path(root) if root else Path(__file__).resolve().parent
    result = {}
    for name, (path, disable) in EXAMPLE_SOURCES.items():
        case = json.loads((base / path).read_text(encoding="utf-8"))
        result[name] = compile_pilot_to_network(case, disable_controller=disable)["network"]
    return result


if __name__ == "__main__":  # pragma: no cover
    import sys
    from dynamic_pilot_network_cli import main
    sys.exit(main())
