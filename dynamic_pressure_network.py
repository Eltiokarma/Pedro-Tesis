"""Liquid network with unknown nodal pressures and pressure-driven flows.

All units are SI (heads in m of liquid, pressures absolute in Pa). One
incompressible liquid with constant rho/Cp. Unknowns:

* differential: mass, sensible energy and tracer of every tank (inventory
  nodes, constant cross-section, gas space at fixed pressure or a closed gas
  cushion with p*V**n constant);
* algebraic: the piezometric head of every junction (node without inventory)
  and the volumetric flow of every element.

Elements fix the flow from the head difference between their end nodes:
pipes ``dH = k q|q|**(n-1) + r q``, valves with a linear inherent Kv
characteristic, pumps ``H = H0 s**2 - kp q**2`` with an ideal check valve,
and prescribed-flow sources. Junction mass balances close the algebraic
system. Tanks and pressure boundaries give the pressure reference.

The DAE is semi-explicit of index 1: with the element flows and junction
heads as algebraic unknowns, their Jacobian is the saddle-point matrix
[[D, B^T], [B, 0]], nonsingular when every junction island has a pressure
reference. It is reduced explicitly: every right-hand-side evaluation
solves the algebraic system (global gradient Newton, warm start) for the
current inventories, so every accepted state is consistent by construction.
A completed run verifies the declared problem; it does not validate a plant.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
from collections.abc import Mapping

import numpy as np
import scipy
from scipy.integrate import solve_ivp

from dynamic_network import _identifier, _items, _keys, _number

SCHEMA_VERSION = "dynamic-pressure-network/v1"
MODEL_VERSION = "1.0.0"
REFERENCE_TEMPERATURE_K = 273.15
MAX_NODES = 64
MAX_ELEMENTS = 256
MAX_EVENTS = 1000
MAX_SAMPLES = 20000
MAX_RHS_EVALUATIONS = 400000
CLASSIFICATIONS = {"published_reproduction", "documented_adaptation", "analytical_limit"}
# Valve head resistance for Kv in m3/h at 1 bar and reference water (1000 kg/m3):
# dH = VALVE_HEAD_FACTOR * (3600/Kv)**2 * q|q|; same convention as dynamic_hydraulics.
VALVE_PRESSURE_PA_PER_BAR = 1e5
VALVE_REFERENCE_DENSITY_KG_M3 = 1000.0
# Newton slope floor: dR/dq of a law without linear term vanishes at q = 0.
# Only the Jacobian is floored (at the slope reached at a head of DELTA_H_M);
# residuals are always exact, so the converged solution is not altered.
DELTA_H_M = 1e-10
ALGEBRAIC_RTOL = 1e-13
ELEMENT_KINDS = ("pipe", "valve", "pump", "flow_source")


class _Cancelled(Exception):
    pass


class _WorkLimit(Exception):
    pass


class SpecificationError(ValueError):
    """Incompatible specification: under- or overdetermined algebraic system."""


def _text(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name}: texto no vacío requerido.")
    return value


# ------------------------------------------------------------- validación

_ELEMENT_FIELDS = {
    "pipe": {"quadratic_coefficient_s2_m5", "linear_coefficient_s_m2", "exponent"},
    "valve": {"kv_m3_h", "opening"},
    "pump": {"shutoff_head_m", "curve_coefficient_s2_m5", "speed_fraction", "max_flow_m3_s"},
    "flow_source": {"volumetric_flow_m3_s"},
}
_EVENT_FIELDS = {
    "elements": {"opening", "speed_fraction", "volumetric_flow_m3_s"},
    "boundaries": {"pressure_Pa", "temperature_K", "tracer_mass_fraction"},
    "tanks": {"gas_pressure_Pa"},
}


def _validate_element(element, nodes):
    if not isinstance(element, Mapping) or element.get("kind") not in ELEMENT_KINDS:
        raise ValueError(f"elements: kind debe ser uno de {list(ELEMENT_KINDS)}.")
    kind = element["kind"]
    _keys(element, {"id", "kind", "source", "target"} | _ELEMENT_FIELDS[kind], "elements")
    identifier = element["id"]
    for end in ("source", "target"):
        if not isinstance(element[end], str) or element[end] not in nodes:
            raise ValueError(f"{identifier}: {end} inexistente {element[end]!r}; debe ser un nodo declarado.")
    if element["source"] == element["target"]:
        raise ValueError(f"{identifier}: autoconexión de un nodo consigo mismo.")
    if kind == "pipe":
        element["quadratic_coefficient_s2_m5"] = _number(element["quadratic_coefficient_s2_m5"],
                                                         identifier + ".quadratic_coefficient_s2_m5", low=0)
        element["linear_coefficient_s_m2"] = _number(element["linear_coefficient_s_m2"],
                                                     identifier + ".linear_coefficient_s_m2", low=0)
        element["exponent"] = _number(element["exponent"], identifier + ".exponent", low=1.0, high=2.0)
        k, r = element["quadratic_coefficient_s2_m5"], element["linear_coefficient_s_m2"]
        if k == 0 and r == 0:
            raise ValueError(f"{identifier}: tubería sin resistencia; une los nodos o declara k o r positivos.")
        if element["exponent"] != 2.0 and r != 0:
            raise ValueError(f"{identifier}: con exponente distinto de 2 la resistencia lineal debe ser 0.")
    elif kind == "valve":
        element["kv_m3_h"] = _number(element["kv_m3_h"], identifier + ".kv_m3_h", positive=True)
        element["opening"] = _number(element["opening"], identifier + ".opening", low=0, high=1)
    elif kind == "pump":
        element["shutoff_head_m"] = _number(element["shutoff_head_m"], identifier + ".shutoff_head_m", low=0)
        element["curve_coefficient_s2_m5"] = _number(element["curve_coefficient_s2_m5"],
                                                     identifier + ".curve_coefficient_s2_m5", positive=True)
        element["speed_fraction"] = _number(element["speed_fraction"], identifier + ".speed_fraction", low=0, high=1)
        element["max_flow_m3_s"] = _number(element["max_flow_m3_s"], identifier + ".max_flow_m3_s", positive=True)
    else:
        element["volumetric_flow_m3_s"] = _number(element["volumetric_flow_m3_s"],
                                                  identifier + ".volumetric_flow_m3_s", low=0)


def _validate_gas(tank, identifier):
    gas = tank["gas"]
    if not isinstance(gas, Mapping) or gas.get("kind") not in ("fixed_pressure", "closed_gas"):
        raise ValueError(f"{identifier}.gas: kind debe ser fixed_pressure o closed_gas.")
    if gas["kind"] == "fixed_pressure":
        _keys(gas, {"kind", "pressure_Pa"}, identifier + ".gas")
        gas["pressure_Pa"] = _number(gas["pressure_Pa"], identifier + ".gas.pressure_Pa", positive=True, high=1e9)
        return
    _keys(gas, {"kind", "initial_pressure_Pa", "total_volume_m3", "polytropic_exponent"}, identifier + ".gas")
    gas["initial_pressure_Pa"] = _number(gas["initial_pressure_Pa"], identifier + ".gas.initial_pressure_Pa",
                                         positive=True, high=1e9)
    gas["total_volume_m3"] = _number(gas["total_volume_m3"], identifier + ".gas.total_volume_m3", positive=True)
    gas["polytropic_exponent"] = _number(gas["polytropic_exponent"], identifier + ".gas.polytropic_exponent",
                                         low=1.0, high=1.67)
    if not gas["total_volume_m3"] > tank["area_m2"] * tank["max_level_m"] * (1 + 1e-9):
        raise ValueError(f"{identifier}: el volumen total del recipiente debe superar A·nivel máximo "
                         "(el colchón de gas no puede desaparecer).")


def validate_pressure_network(config):
    """Return a validated deep copy; unknown fields and incompatible specs fail.

    Raises :class:`SpecificationError` (a ValueError) when the algebraic system
    is underdetermined (junction heads without a pressure reference) or
    overdetermined (prescribed flows that cannot be balanced).
    """
    _keys(config, {"schema_version", "case_id", "title", "provenance", "fluid", "gravity_m_s2",
                   "tanks", "junctions", "boundaries", "elements", "simulation", "events"}, "caso")
    c = copy.deepcopy(dict(config))
    if c["schema_version"] != SCHEMA_VERSION:
        raise ValueError(f"schema_version: se requiere {SCHEMA_VERSION}.")
    for key in ("case_id", "title"):
        _text(c[key], key)
    _keys(c["provenance"], {"classification", "source", "notes"}, "provenance")
    for key, value in c["provenance"].items():
        _text(value, "provenance." + key)
    if c["provenance"]["classification"] not in CLASSIFICATIONS:
        raise ValueError("provenance.classification: categoría de verificación teórica requerida.")
    _keys(c["fluid"], {"cp_J_kg_K", "density_kg_m3"}, "fluid")
    for key in c["fluid"]:
        c["fluid"][key] = _number(c["fluid"][key], "fluid." + key, positive=True)
    c["gravity_m_s2"] = _number(c["gravity_m_s2"], "gravity_m_s2", positive=True, high=100.0)
    s = c["simulation"]
    _keys(s, {"duration_s", "output_interval_s", "max_step_s", "rtol", "atol", "method",
              "min_temperature_K", "max_temperature_K", "min_pressure_Pa"}, "simulation")
    for key in set(s) - {"method"}:
        s[key] = _number(s[key], "simulation." + key, positive=True)
    if s["method"] not in ("BDF", "Radau"):
        raise ValueError("simulation.method: BDF o Radau.")
    if not 1e-13 <= s["rtol"] <= 1e-2 or not 1e-16 <= s["atol"] <= 1e-2:
        raise ValueError("Tolerancias fuera del dominio numérico admitido.")
    lo, hi = s["min_temperature_K"], s["max_temperature_K"]
    if not lo < hi:
        raise ValueError("Intervalo de temperatura vacío.")
    events = c["events"] if isinstance(c["events"], list) else []
    if s["duration_s"] / s["output_interval_s"] + len(events) + 2 > MAX_SAMPLES:
        raise ValueError("Demasiadas muestras de salida.")
    if s["duration_s"] / s["max_step_s"] > MAX_RHS_EVALUATIONS / 10:
        raise ValueError("El paso máximo exige demasiadas evaluaciones.")
    _items(c["tanks"], "tanks", MAX_NODES)
    _items(c["junctions"], "junctions", MAX_NODES)
    _items(c["boundaries"], "boundaries", MAX_NODES)
    _items(c["elements"], "elements", MAX_ELEMENTS, nonempty=True)
    if not c["tanks"] and not c["boundaries"]:
        raise SpecificationError("Subdeterminado: la red no tiene ninguna referencia de presión "
                                 "(ni tanques ni fronteras de presión).")
    ids = set()

    def unique(item, section):
        identifier = _identifier(item.get("id") if isinstance(item, Mapping) else None, section + ".id")
        if identifier in ids:
            raise ValueError(f"Identificador duplicado: {identifier}.")
        ids.add(identifier)
        return identifier

    rho, cp = c["fluid"]["density_kg_m3"], c["fluid"]["cp_J_kg_K"]
    for tank in c["tanks"]:
        _keys(tank, {"id", "area_m2", "bottom_elevation_m", "initial_level_m", "min_level_m", "max_level_m",
                     "initial_temperature_K", "initial_tracer_mass_fraction", "gas"}, "tanks")
        identifier = unique(tank, "tanks")
        for key in ("area_m2", "initial_level_m", "min_level_m", "max_level_m", "initial_temperature_K"):
            tank[key] = _number(tank[key], identifier + "." + key, positive=True)
        tank["bottom_elevation_m"] = _number(tank["bottom_elevation_m"], identifier + ".bottom_elevation_m",
                                             low=-1e4, high=1e4)
        if not tank["min_level_m"] < tank["initial_level_m"] < tank["max_level_m"]:
            raise ValueError(f"{identifier}: nivel inicial fuera del intervalo abierto (mínimo, máximo).")
        if not lo < tank["initial_temperature_K"] < hi:
            raise ValueError(f"{identifier}: temperatura inicial fuera del intervalo abierto.")
        tank["initial_tracer_mass_fraction"] = _number(tank["initial_tracer_mass_fraction"],
                                                       identifier + ".tracer", low=0, high=1)
        if not math.isfinite(tank["max_level_m"] * tank["area_m2"] * rho * cp * hi):
            raise ValueError(f"{identifier}: dominio físico fuera del rango numérico.")
        _validate_gas(tank, identifier)
    for junction in c["junctions"]:
        _keys(junction, {"id", "elevation_m"}, "junctions")
        identifier = unique(junction, "junctions")
        junction["elevation_m"] = _number(junction["elevation_m"], identifier + ".elevation_m", low=-1e4, high=1e4)
    for boundary in c["boundaries"]:
        _keys(boundary, {"id", "elevation_m", "pressure_Pa", "temperature_K", "tracer_mass_fraction"}, "boundaries")
        identifier = unique(boundary, "boundaries")
        boundary["elevation_m"] = _number(boundary["elevation_m"], identifier + ".elevation_m", low=-1e4, high=1e4)
        boundary["pressure_Pa"] = _number(boundary["pressure_Pa"], identifier + ".pressure_Pa",
                                          low=s["min_pressure_Pa"], high=1e9)
        boundary["temperature_K"] = _number(boundary["temperature_K"], identifier + ".temperature_K", low=lo, high=hi)
        boundary["tracer_mass_fraction"] = _number(boundary["tracer_mass_fraction"], identifier + ".tracer",
                                                   low=0, high=1)
    nodes = {item["id"] for section in ("tanks", "junctions", "boundaries") for item in c[section]}
    for element in c["elements"]:
        unique(element, "elements")
        _validate_element(element, nodes)
    _validate_events(c, lo, hi)
    specification_report(c, validated=True)
    try:
        hydraulics = solve_hydraulics(c, _initial_levels(c))
        if not hydraulics["converged"]:
            raise SpecificationError("No se encontró una solución hidráulica inicial consistente: "
                                     + hydraulics["message"])
        rho_g = c["fluid"]["density_kg_m3"] * c["gravity_m_s2"]
        for junction in c["junctions"]:
            if junction["id"] in hydraulics["undetermined_heads"]:
                continue
            pressure = rho_g * (hydraulics["junction_heads_m"][junction["id"]] - junction["elevation_m"])
            if pressure < s["min_pressure_Pa"]:
                raise ValueError(f"{junction['id']}: presión inicial {pressure:.6g} Pa bajo la presión mínima "
                                 "declarada (el líquido no es válido ahí).")
    except (OverflowError, FloatingPointError) as exc:
        raise ValueError("Escalas físicas no representables numéricamente.") from exc
    return c


def _validate_events(c, lo, hi):
    _items(c["events"], "events", MAX_EVENTS)
    section_ids = {section: {item["id"]: item for item in c[section]} for section in _EVENT_FIELDS}
    previous = 0.0
    for event in c["events"]:
        _keys(event, {"time_s", "changes"}, "evento")
        event["time_s"] = _number(event["time_s"], "evento.time_s", positive=True, high=c["simulation"]["duration_s"])
        if event["time_s"] <= previous:
            raise ValueError("Los eventos deben tener tiempos únicos crecientes mayores que cero.")
        previous = event["time_s"]
        _keys(event["changes"], set(), "evento.changes", optional=_EVENT_FIELDS)
        if not event["changes"]:
            raise ValueError("Evento vacío.")
        for section, updates in event["changes"].items():
            _keys(updates, set(), "evento." + section, optional=section_ids[section])
            if not updates:
                raise ValueError("Grupo de cambios vacío.")
            for identifier, values in updates.items():
                item = section_ids[section][identifier]
                allowed = _EVENT_FIELDS[section]
                if section == "elements":
                    allowed = allowed & _ELEMENT_FIELDS[item["kind"]]
                if section == "tanks" and item["gas"]["kind"] != "fixed_pressure":
                    raise ValueError(f"evento.{identifier}: solo un gas a presión fija admite cambiar su presión.")
                _keys(values, set(), "evento." + identifier, optional=allowed)
                if not values:
                    raise ValueError("Cambio vacío.")
                for key, value in values.items():
                    name = "evento." + identifier + "." + key
                    if key in ("opening", "speed_fraction"):
                        values[key] = _number(value, name, low=0, high=1)
                    elif key == "temperature_K":
                        values[key] = _number(value, name, low=lo, high=hi)
                    elif key == "tracer_mass_fraction":
                        values[key] = _number(value, name, low=0, high=1)
                    elif key == "pressure_Pa":
                        values[key] = _number(value, name, low=c["simulation"]["min_pressure_Pa"], high=1e9)
                    elif key == "gas_pressure_Pa":
                        values[key] = _number(value, name, positive=True, high=1e9)
                    else:
                        values[key] = _number(value, name, low=0)


def _apply_changes(case, changes):
    for section, updates in changes.items():
        by_id = {item["id"]: item for item in case[section]}
        for identifier, values in updates.items():
            if section == "tanks":
                by_id[identifier]["gas"]["pressure_Pa"] = values["gas_pressure_Pa"]
            else:
                by_id[identifier].update(copy.deepcopy(values))


# ------------------------------------------------- análisis de especificación

def _islands(case, active):
    """Connected node sets through the elements for which ``active`` is true."""
    parent = {}
    for section in ("tanks", "junctions", "boundaries"):
        for item in case[section]:
            parent[item["id"]] = item["id"]

    def find(node):
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    for element in case["elements"]:
        if active(element):
            parent[find(element["source"])] = find(element["target"])
    groups = {}
    for node in parent:
        groups.setdefault(find(node), set()).add(node)
    return list(groups.values())


def _head_law(element):
    return element["kind"] != "flow_source"


def _open_head_law(element):
    # A closed valve and a stopped pump (always blocked by solve_hydraulics,
    # q = 0) do not join their end nodes.
    if element["kind"] == "valve":
        return element["opening"] > 0
    if element["kind"] == "pump":
        return element["speed_fraction"] > 0
    return _head_law(element)


def _net_prescribed(case, island):
    net = 0.0
    for element in case["elements"]:
        if element["kind"] == "flow_source":
            inside_source, inside_target = element["source"] in island, element["target"] in island
            if inside_target and not inside_source:
                net += element["volumetric_flow_m3_s"]
            elif inside_source and not inside_target:
                net -= element["volumetric_flow_m3_s"]
    return net


def specification_report(config, *, validated=False):
    """Degrees of freedom and pressure references of the algebraic system.

    Islands are node groups joined by head-law elements (pipes, valves,
    pumps). Each island needs a pressure reference (a tank or a boundary):
    without one its junction heads are undetermined (underdetermined) and
    its prescribed flows must balance exactly (otherwise overdetermined,
    no solution). The check is repeated with the valve openings of the
    initial state and after every event: a closed valve may isolate an
    island at run time, which is accepted only if its prescribed flows
    balance (its heads are then reported as undetermined).
    """
    c = config if validated else validate_pressure_network(config)
    references = {item["id"] for item in c["tanks"]} | {item["id"] for item in c["boundaries"]}
    junctions = [j["id"] for j in c["junctions"]]
    connected = {e["source"] for e in c["elements"]} | {e["target"] for e in c["elements"]}
    loose = [j for j in junctions if j not in connected]
    if loose:
        raise SpecificationError(f"Subdeterminado: nodos sin elementos {loose}; su presión no está definida.")
    static = []
    for island in _islands(c, _head_law):
        if island & references:
            continue
        net = _net_prescribed(c, island)
        members = sorted(island)
        if abs(net) > 0:
            raise SpecificationError(
                f"Sobredeterminado: los caudales impuestos en {members} no se pueden balancear "
                f"(neto {net:.6g} m3/s) y esas presiones no tienen referencia.")
        static.append(members)
    if static:
        raise SpecificationError(f"Subdeterminado: las presiones de {static} no tienen referencia "
                                 "(ningún tanque ni frontera unido por tubería, válvula o bomba).")
    states = [("initial", 0.0, c)]
    check = copy.deepcopy(c)
    for event in c["events"]:
        _apply_changes(check, event["changes"])
        states.append(("event", event["time_s"], copy.deepcopy(check)))
    isolated = []
    for label, time, state in states:
        for island in _islands(state, _open_head_law):
            if island & references:
                continue
            net = _net_prescribed(state, island)
            if abs(net) > 0:
                raise SpecificationError(
                    f"Sobredeterminado en t = {time:g} s: con las válvulas cerradas y las bombas paradas, "
                    f"los caudales impuestos "
                    f"en {sorted(island)} no tienen salida (neto {net:.6g} m3/s).")
            isolated.append({"state": label, "time_s": time, "nodes": sorted(island)})
    n_elements = len(c["elements"])
    n_prescribed = sum(1 for e in c["elements"] if e["kind"] == "flow_source")
    return {"unknown_junction_heads": len(junctions), "unknown_element_flows": n_elements - n_prescribed,
            "prescribed_flows": n_prescribed, "junction_balance_equations": len(junctions),
            "element_law_equations": n_elements - n_prescribed, "differential_states": 3 * len(c["tanks"]),
            "pressure_references": sorted(references), "dae_index": 1,
            "islands_isolated_by_closed_valves": isolated, "status": "well_posed"}


# ----------------------------------------------------- hidráulica algebraica

def _initial_levels(case):
    return np.array([tank["initial_level_m"] for tank in case["tanks"]], dtype=float)


def gas_pressure(tank, level):
    """Gas pressure (Pa) above the liquid; closed gas follows p V**n = const."""
    gas = tank["gas"]
    if gas["kind"] == "fixed_pressure":
        return gas["pressure_Pa"]
    volume0 = gas["total_volume_m3"] - tank["area_m2"] * tank["initial_level_m"]
    volume = gas["total_volume_m3"] - tank["area_m2"] * level
    if volume <= 0:
        raise FloatingPointError("Colchón de gas agotado.")
    return gas["initial_pressure_Pa"] * (volume0 / volume) ** gas["polytropic_exponent"]


def valve_coefficient(element, gravity):
    """Head resistance (s2/m5) of the fully open valve: dH = K q|q|/opening**2."""
    return (VALVE_PRESSURE_PA_PER_BAR / (VALVE_REFERENCE_DENSITY_KG_M3 * gravity)) * (3600.0 / element["kv_m3_h"]) ** 2


def element_flow(element, delta_head, gravity):
    """Explicit inverse law: flow (m3/s, source to target) and slope dq/ddH.

    ``delta_head`` is H_source - H_target (m). Used for elements between two
    fixed-head nodes and for initial guesses. The flow is exact; the slope is
    exact except within DELTA_H_M of a zero-flow kink, where it is bounded.
    """
    kind = element["kind"]
    if kind == "flow_source":
        return element["volumetric_flow_m3_s"], 0.0
    if kind == "pump":
        lift = -delta_head
        available = element["shutoff_head_m"] * element["speed_fraction"] ** 2
        kp = element["curve_coefficient_s2_m5"]
        if available <= lift:
            return 0.0, 0.0
        flow = math.sqrt((available - lift) / kp)
        return flow, 1.0 / max(2.0 * kp * flow, 2.0 * math.sqrt(kp * DELTA_H_M))
    if kind == "valve":
        if element["opening"] == 0:
            return 0.0, 0.0
        k, r, n = valve_coefficient(element, gravity) / element["opening"] ** 2, 0.0, 2.0
    else:
        k, r, n = element["quadratic_coefficient_s2_m5"], element["linear_coefficient_s_m2"], element["exponent"]
    head = abs(delta_head)
    sign = 1.0 if delta_head >= 0 else -1.0
    if k == 0:
        return delta_head / r, 1.0 / r
    if n == 2.0:
        flow = 2.0 * head / (r + math.sqrt(r * r + 4.0 * k * head)) if head > 0 else 0.0
        slope = 1.0 / max(2.0 * k * flow + r, 2.0 * math.sqrt(k * DELTA_H_M) + r)
    else:
        flow = (head / k) ** (1.0 / n)
        floor = n * k * (DELTA_H_M / k) ** ((n - 1.0) / n)
        slope = 1.0 / max(n * k * flow ** (n - 1.0), floor)
    return sign * flow, slope


def _node_heads(case, levels):
    """Fixed heads of tanks (from levels) and boundaries; gas pressures."""
    rho, g = case["fluid"]["density_kg_m3"], case["gravity_m_s2"]
    heads, gas = {}, {}
    for tank, level in zip(case["tanks"], levels):
        gas[tank["id"]] = gas_pressure(tank, level)
        heads[tank["id"]] = tank["bottom_elevation_m"] + level + gas[tank["id"]] / (rho * g)
    for boundary in case["boundaries"]:
        heads[boundary["id"]] = boundary["elevation_m"] + boundary["pressure_Pa"] / (rho * g)
    return heads, gas


def element_loss(element, flow, gravity):
    """Head loss H_source - H_target (m) of a flowing element and a Newton slope dR/dq.

    Pipes ``k q|q|**(n-1) + r q``; open valves ``K q|q|/opening**2``; active
    pumps ``-H0 s**2 + kp q|q|`` (a head gain). The slope is exact except
    near q = 0 for laws without a linear term, where it is floored at the
    slope reached at a head of DELTA_H_M.
    """
    kind = element["kind"]
    magnitude = abs(flow)
    if kind == "pump":
        kp = element["curve_coefficient_s2_m5"]
        gain = element["shutoff_head_m"] * element["speed_fraction"] ** 2
        return -gain + kp * flow * magnitude, max(2.0 * kp * magnitude, 2.0 * math.sqrt(kp * DELTA_H_M))
    if kind == "valve":
        k, r, n = valve_coefficient(element, gravity) / element["opening"] ** 2, 0.0, 2.0
    else:
        k, r, n = element["quadratic_coefficient_s2_m5"], element["linear_coefficient_s_m2"], element["exponent"]
    loss = r * flow + (k * flow * magnitude ** (n - 1.0) if k else 0.0)
    slope = r + (n * k * magnitude ** (n - 1.0) if k else 0.0)
    if r == 0:
        slope = max(slope, n * k * (DELTA_H_M / k) ** ((n - 1.0) / n))
    return loss, slope


def _flow_at_one_metre(element, gravity):
    if element["kind"] == "pump":
        gain = element["shutoff_head_m"] * element["speed_fraction"] ** 2
        return math.sqrt(max(gain, 1.0) / element["curve_coefficient_s2_m5"])
    return element_flow(element, 1.0, gravity)[0]


def solve_hydraulics(case, levels, guess=None):
    """Junction heads and element flows for given tank levels (validated case).

    Global gradient formulation (Todini and Pilati, 1988): unknown flows of
    the flowing elements and unknown junction heads, Newton on the symmetric
    saddle-point system [[D, B^T], [B, 0]] with Armijo line search. Junction
    balances are linear, so after a full step they close to round-off and a
    dead-end branch carries exactly zero flow. Pumps have an ideal check
    valve handled by an active set (blocked pumps carry q = 0). Elements
    between two fixed-head nodes use the explicit inverse law. Junctions not
    connected to a pressure reference through flowing elements are reported
    as undetermined: one junction per such island keeps its previous head as
    a gauge, the island's elements carry the flows its balances impose, and a
    nonzero net flow at an unreferenced junction is reported as not converged.
    """
    g = case["gravity_m_s2"]
    fixed, gas = _node_heads(case, levels)
    junction_ids = [j["id"] for j in case["junctions"]]
    elements = case["elements"]
    previous = guess or {}
    start_heads = math.fsum(fixed.values()) / len(fixed)
    heads = {j: float(previous.get("heads", {}).get(j, start_heads)) for j in junction_ids}
    blocked = set(previous.get("blocked", ()))
    blocked |= {e["id"] for e in elements if e["kind"] == "pump" and e["speed_fraction"] == 0}
    toggles = {}
    flows = {}
    iterations, converged, message = 0, False, "convergió"
    eps = np.finfo(float).eps
    for _ in range(2 * len(elements) + 4):
        constant = {}
        free = []
        for e in elements:
            if e["kind"] == "flow_source":
                constant[e["id"]] = e["volumetric_flow_m3_s"]
            elif (e["kind"] == "valve" and e["opening"] == 0) or e["id"] in blocked:
                constant[e["id"]] = 0.0
            elif e["source"] in fixed and e["target"] in fixed:
                constant[e["id"]] = element_flow(e, fixed[e["source"]] - fixed[e["target"]], g)[0]
            else:
                free.append(e)
        references = set(fixed)
        determined, gauges, solved = set(), set(), set()
        free_ids = {x["id"] for x in free}
        for island in _islands(case, lambda e, ids=free_ids: e["id"] in ids):
            if island & references:
                determined |= island
                solved |= island
            elif any(x["source"] in island for x in free):
                # Island without a pressure reference: its elements still carry
                # the flows its balances impose. One junction holds its previous
                # head as a gauge (its balance is checked below); every head of
                # the island is reported as undetermined.
                gauges.add(next(j for j in junction_ids if j in island))
                solved |= island
        unknown_heads = [j for j in junction_ids if j in solved and j not in gauges]
        loose = [e for e in free if e["source"] not in solved and e["target"] not in solved]
        for e in loose:
            if e["kind"] == "pump":
                return _hydraulic_result(case, fixed, gas, heads, {**constant, **flows}, False, iterations,
                                         "Bomba en un lazo sin referencia de presión.", junction_ids, determined,
                                         blocked)
            constant[e["id"]] = 0.0
        free = [e for e in free if e not in loose]
        h_index = {j: len(free) + i for i, j in enumerate(unknown_heads)}
        position = {e["id"]: i for i, e in enumerate(free)}
        size = len(free) + len(unknown_heads)
        q = np.array([flows.get(e["id"], previous.get("flows", {}).get(e["id"], _flow_at_one_metre(e, g)))
                      for e in free], dtype=float)
        x = np.concatenate((q, [heads[j] for j in unknown_heads]))

        def residual(vector):
            all_heads = dict(fixed)
            all_heads.update(heads)
            all_heads.update({j: vector[h_index[j]] for j in unknown_heads})
            out = np.zeros(size)
            tolerance = np.zeros(size)
            slopes = np.zeros(len(free))
            for i, e in enumerate(free):
                loss, slope = element_loss(e, vector[i], g)
                a, b = all_heads[e["source"]], all_heads[e["target"]]
                out[i] = loss - (a - b)
                slopes[i] = slope
                tolerance[i] = 64.0 * eps * max(abs(a), abs(b), abs(loss), 1.0)
            balance = np.zeros(len(unknown_heads))
            for e in elements:
                value = constant[e["id"]] if e["id"] in constant else vector[position[e["id"]]]
                for end, sign in (("source", -1.0), ("target", 1.0)):
                    if e[end] in h_index:
                        balance[h_index[e[end]] - len(free)] += sign * value
            out[len(free):] = balance
            scale = max([1e-5, *map(abs, vector[:len(free)]), *map(abs, constant.values())])
            tolerance[len(free):] = 1e-14 * scale
            return out, tolerance, slopes

        matrix_b = np.zeros((len(unknown_heads), len(free)))
        for i, e in enumerate(free):
            if e["source"] in h_index:
                matrix_b[h_index[e["source"]] - len(free), i] = -1.0
            if e["target"] in h_index:
                matrix_b[h_index[e["target"]] - len(free), i] = 1.0
        out, tolerance, slopes = residual(x)
        for _ in range(200):
            if np.all(np.abs(out) <= tolerance):
                converged = True
                break
            iterations += 1
            jacobian = np.zeros((size, size))
            jacobian[:len(free), :len(free)] = np.diag(slopes)
            jacobian[:len(free), len(free):] = matrix_b.T
            jacobian[len(free):, :len(free)] = matrix_b
            try:
                step = np.linalg.solve(jacobian, -out)
            except np.linalg.LinAlgError:
                step = np.linalg.lstsq(jacobian, -out, rcond=None)[0]
            weight = 1.0 / tolerance
            merit0 = float(np.linalg.norm(weight * out))
            factor = 1.0
            while True:
                trial = x + factor * step
                candidate = residual(trial)
                if float(np.linalg.norm(weight * candidate[0])) <= (1.0 - 1e-4 * factor) * merit0:
                    break
                if factor < 1e-10:
                    break
                factor *= 0.5
            if factor < 1e-10:
                converged = bool(np.all(np.abs(candidate[0]) <= 100.0 * candidate[1]))
                x, (out, tolerance, slopes) = trial, candidate
                message = "Newton estancado en la búsqueda lineal"
                break
            x, (out, tolerance, slopes) = trial, candidate
        else:
            converged = False
            message = "Newton sin convergencia en 200 iteraciones"
        flows = {e["id"]: float(x[i]) for i, e in enumerate(free)}
        flows.update(constant)
        heads.update({j: float(x[h_index[j]]) for j in unknown_heads})
        if not converged:
            break
        # Active set of the ideal check valves.
        all_heads = dict(fixed)
        all_heads.update(heads)
        changed = False
        for e in elements:
            if e["kind"] != "pump" or e["speed_fraction"] == 0 or toggles.get(e["id"], 0) >= 2:
                continue
            gain = e["shutoff_head_m"] * e["speed_fraction"] ** 2
            lift = all_heads[e["target"]] - all_heads[e["source"]]
            # A pump toggled twice sits on the check-valve boundary (lift equal
            # to its shutoff head within round-off): it stays blocked, q = 0.
            if e["id"] not in blocked and flows[e["id"]] < 0:
                blocked.add(e["id"])
                toggles[e["id"]] = toggles.get(e["id"], 0) + 1
                changed = True
            elif e["id"] in blocked and lift < gain * (1.0 - 1e-14) and toggles.get(e["id"], 0) == 0:
                blocked.discard(e["id"])
                flows.pop(e["id"], None)
                toggles[e["id"]] = toggles.get(e["id"], 0) + 1
                changed = True
        if not changed:
            break
        converged = False
    else:
        message = "Conjunto activo de válvulas de retención sin convergencia"
    if converged:
        # Junctions without a pressure reference have no head to absorb an
        # imbalance: a nonzero net flow there has no solution.
        balance = {j: 0.0 for j in set(junction_ids) - determined}
        for e in elements:
            for end, sign in (("source", -1.0), ("target", 1.0)):
                if e[end] in balance:
                    balance[e[end]] += sign * flows.get(e["id"], 0.0)
        scale = max([1e-300, *map(abs, flows.values())])
        unbalanced = sorted(j for j, value in balance.items() if abs(value) > 1e-11 * scale)
        if unbalanced:
            converged = False
            message = f"Caudales sin salida en uniones sin referencia de presión {unbalanced}"
    return _hydraulic_result(case, fixed, gas, heads, flows, converged, iterations, message, junction_ids,
                             determined, blocked)


def _hydraulic_result(case, fixed, gas, heads, flows, converged, iterations, message, junction_ids, determined,
                      blocked):
    all_heads = dict(fixed)
    all_heads.update(heads)
    balance = {j: 0.0 for j in junction_ids}
    for e in case["elements"]:
        value = flows.get(e["id"], 0.0)
        for end, sign in (("source", -1.0), ("target", 1.0)):
            if e[end] in balance:
                balance[e[end]] += sign * value
    flow_values = {e["id"]: float(flows.get(e["id"], 0.0)) for e in case["elements"]}
    return {"converged": bool(converged), "iterations": iterations, "message": message,
            "junction_heads_m": {j: float(heads[j]) for j in junction_ids}, "heads_m": all_heads,
            "gas_pressure_Pa": gas, "flows_m3_s": flow_values,
            "max_junction_imbalance_m3_s": max((abs(v) for v in balance.values()), default=0.0),
            "flow_scale_m3_s": max([1e-300, *map(abs, flow_values.values())]),
            "undetermined_heads": sorted(set(junction_ids) - determined),
            "_guess": {"heads": dict(heads), "flows": dict(flow_values), "blocked": sorted(blocked)}}


def network_state(config, levels=None):
    """Validated public snapshot of the algebraic solution (heads, pressures, flows)."""
    c = validate_pressure_network(config)
    levels = _initial_levels(c) if levels is None else np.asarray(levels, dtype=float)
    result = solve_hydraulics(c, levels)
    result.pop("_guess")
    rho, g = c["fluid"]["density_kg_m3"], c["gravity_m_s2"]
    elevation = {j["id"]: j["elevation_m"] for j in c["junctions"]}
    result["junction_pressure_Pa"] = {j: rho * g * (h - elevation[j]) for j, h in result["junction_heads_m"].items()}
    return result


# ------------------------------------------------------------ transporte

def _transport(case, hydraulics, temperature, tracer):
    """Junction mixing (zero holdup) and every element's donor properties.

    Junction specific energy and tracer solve a linear mixing system with
    the inflowing ports; a junction with no inflow is stagnant (None).
    """
    cp, rho = case["fluid"]["cp_J_kg_K"], case["fluid"]["density_kg_m3"]
    junction_ids = [j["id"] for j in case["junctions"]]
    index = {j: i for i, j in enumerate(junction_ids)}
    props = {}
    for i, tank in enumerate(case["tanks"]):
        props[tank["id"]] = (cp * (temperature[i] - REFERENCE_TEMPERATURE_K), tracer[i])
    for boundary in case["boundaries"]:
        props[boundary["id"]] = (cp * (boundary["temperature_K"] - REFERENCE_TEMPERATURE_K),
                                 boundary["tracer_mass_fraction"])
    flows = hydraulics["flows_m3_s"]
    n = len(junction_ids)
    matrix, rhs = np.zeros((n, n)), np.zeros((n, 2))
    inflow = np.zeros(n)
    for element in case["elements"]:
        q = flows[element["id"]]
        if q == 0:
            continue
        donor, receiver = (element["source"], element["target"]) if q > 0 else (element["target"], element["source"])
        if receiver not in index:
            continue
        r = index[receiver]
        mass = rho * abs(q)
        inflow[r] += mass
        matrix[r, r] += mass
        if donor in index:
            matrix[r, index[donor]] -= mass
        else:
            rhs[r] += mass * np.array(props[donor])
    stagnant = inflow == 0
    for r in np.flatnonzero(stagnant):
        matrix[r, :] = 0.0
        matrix[r, r] = 1.0
        rhs[r] = 0.0
    if n:
        try:
            solution = np.linalg.solve(matrix, rhs)
        except np.linalg.LinAlgError as exc:
            raise FloatingPointError("Mezcla en uniones indeterminada (lazo de uniones sin inventario).") from exc
        if not np.all(np.isfinite(solution)):
            raise FloatingPointError("Mezcla en uniones no finita.")
        for j, row, still in zip(junction_ids, solution, stagnant):
            props[j] = (float(row[0]), float(row[1])) if not still else (0.0, 0.0)
    stagnant_ids = {j for j, still in zip(junction_ids, stagnant) if still}
    return props, stagnant_ids


# --------------------------------------------------------------- simulador

def _physical(case, state):
    n = len(case["tanks"])
    inventory = np.asarray(state[:3 * n], dtype=float).reshape((n, 3))
    mass = inventory[:, 0]
    if np.any(mass <= 0) or not np.all(np.isfinite(inventory)):
        raise FloatingPointError("Inventario no representable (masa no positiva o no finita).")
    rho, cp = case["fluid"]["density_kg_m3"], case["fluid"]["cp_J_kg_K"]
    area = np.array([tank["area_m2"] for tank in case["tanks"]], dtype=float)
    level = mass / (rho * area)
    temperature = REFERENCE_TEMPERATURE_K + inventory[:, 1] / (mass * cp)
    tracer = inventory[:, 2] / mass
    return inventory, level, temperature, tracer


def _initial_state(case):
    rho, cp = case["fluid"]["density_kg_m3"], case["fluid"]["cp_J_kg_K"]
    rows = []
    for tank in case["tanks"]:
        mass = rho * tank["area_m2"] * tank["initial_level_m"]
        rows.append([mass, mass * cp * (tank["initial_temperature_K"] - REFERENCE_TEMPERATURE_K),
                     mass * tank["initial_tracer_mass_fraction"]])
    return np.array(rows, dtype=float).reshape(-1)


def _cached_hydraulics(case, level, memo):
    """Hydraulic solution memoised on the exact level vector (last 16 levels).

    The finite-difference Jacobian of the integrator perturbs energy, tracer
    and ledger states at fixed levels with increments as small as atol times
    sqrt(eps). A warm-started Newton solve reached from a different previous
    point differs in the last bits, and that round-off divided by such an
    increment corrupted the Jacobian and broke the linear conservation
    invariants. Reusing the identical solution for an identical level makes
    those columns exact. Otherwise, warm start from the previous heads.
    """
    key = np.asarray(level, dtype=float).tobytes()
    cache = memo.setdefault("cache", {})
    if key in cache:
        return cache[key]
    hydraulics = solve_hydraulics(case, level, memo.get("heads"))
    if len(cache) >= 16:
        cache.pop(next(iter(cache)))
    cache[key] = hydraulics
    memo["heads"] = hydraulics["_guess"]
    return hydraulics


def _rates(case, state, memo, *, with_detail=False):
    """Solve the algebraic system, then scatter each element flux ONCE.

    Columns: mass (kg/s), sensible energy (W), tracer (kg/s). Junctions hold
    no inventory; boundary ports feed the external ledger.
    """
    inventory, level, temperature, tracer = _physical(case, state)
    hydraulics = _cached_hydraulics(case, level, memo)
    if not hydraulics["converged"]:
        raise FloatingPointError("Sistema algebraico sin convergencia: " + hydraulics["message"])
    props, stagnant = _transport(case, hydraulics, temperature, tracer)
    rho = case["fluid"]["density_kg_m3"]
    index = {tank["id"]: i for i, tank in enumerate(case["tanks"])}
    boundaries = {b["id"] for b in case["boundaries"]}
    rates = np.zeros_like(inventory)
    external, absolute = np.zeros(3), np.zeros(3)
    junction_balance = {j["id"]: np.zeros(3) for j in case["junctions"]}
    ports = []
    for element in case["elements"]:
        q = hydraulics["flows_m3_s"][element["id"]]
        donor, receiver = (element["source"], element["target"]) if q >= 0 else (element["target"], element["source"])
        energy, z = props[donor]
        mass = rho * abs(q)
        flux = np.zeros(3) if mass == 0 else np.array([mass, mass * energy, mass * z])
        if not np.all(np.isfinite(flux)):
            raise FloatingPointError("Transporte por puerto fuera del rango numérico.")
        for node, sign in ((donor, -1.0), (receiver, 1.0)):
            if node in index:
                rates[index[node]] += sign * flux
            elif node in boundaries:
                external -= sign * flux
                absolute += np.abs(flux)
            else:
                junction_balance[node] += sign * flux
        if with_detail:
            ports.append((element, q, donor, flux))
    detail = None
    if with_detail:
        detail = {"hydraulics": hydraulics, "ports": ports, "stagnant": stagnant, "props": props,
                  "junction_balance": junction_balance, "level": level, "temperature": temperature,
                  "tracer": tracer, "inventory": inventory}
    return rates, external, absolute, hydraulics, detail


def _sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def simulate_pressure_network(config, *, cancel=None):
    """BDF/Radau run of the index-1 DAE reduced by nested algebraic solves.

    Right-continuous events re-initialise the algebraic variables from the
    (continuous) inventories. Level, temperature and minimum-pressure limits
    are terminal root events. Cancellation, work limits and failures keep the
    completed samples and never report success.
    """
    c = validate_pressure_network(config)
    active = copy.deepcopy(c)
    sim = c["simulation"]
    rho, g, cp = c["fluid"]["density_kg_m3"], c["gravity_m_s2"], c["fluid"]["cp_J_kg_K"]
    n = len(c["tanks"])
    initial = _initial_state(c)
    y = np.concatenate((initial, np.zeros(6)))
    total0 = initial.reshape((n, 3)).sum(axis=0) if n else np.zeros(3)
    initial_scale = np.abs(initial.reshape((n, 3))).sum(axis=0) if n else np.zeros(3)
    names, units = ("mass", "energy", "tracer"), ("kg", "J", "kg")
    maximum_residual, maximum_relative = np.zeros(3), np.zeros(3)
    audit = {"max_junction_imbalance_m3_s": 0.0, "peak_element_flow_m3_s": 0.0,
             "max_junction_imbalance_relative": 0.0, "max_algebraic_iterations": 0,
             "min_node_pressure_Pa": math.inf, "max_pump_flow_over_envelope": 0.0}
    series, events, diagnostics, initializations = [], [], [], []
    evaluations = 0
    status, reason, time_now = "ok", "completed", 0.0
    tracer_range = [1.0, 0.0]
    memo = {}
    elevation = {j["id"]: j["elevation_m"] for j in c["junctions"]}

    def rhs(time, state):
        nonlocal evaluations
        evaluations += 1
        if cancel is not None and cancel():
            raise _Cancelled()
        if evaluations > MAX_RHS_EVALUATIONS:
            raise _WorkLimit()
        rates, external, absolute, hydraulics, _ = _rates(active, state, memo)
        audit["max_algebraic_iterations"] = max(audit["max_algebraic_iterations"], hydraulics["iterations"])
        return np.concatenate((rates.reshape(-1), external, absolute))

    def node_pressures(hydraulics, level):
        pressures = {}
        for tank, h in zip(active["tanks"], level):
            pressures[tank["id"]] = hydraulics["gas_pressure_Pa"][tank["id"]] + rho * g * h
        for j, head in hydraulics["junction_heads_m"].items():
            if j not in hydraulics["undetermined_heads"]:
                pressures[j] = rho * g * (head - elevation[j])
        return pressures

    def record(time, state):
        rates, external, _, hydraulics, d = _rates(active, state, memo, with_detail=True)
        inventory, level, temperature, tracer = d["inventory"], d["level"], d["temperature"], d["tracer"]
        residual = (inventory.sum(axis=0) if n else np.zeros(3)) - total0 - state[3 * n:3 * n + 3]
        scale = np.maximum.reduce([initial_scale, state[3 * n + 3:3 * n + 6], np.full(3, 1e-12)])
        maximum_residual[:] = np.maximum(maximum_residual, np.abs(residual))
        maximum_relative[:] = np.maximum(maximum_relative, np.abs(residual) / scale)
        audit["max_junction_imbalance_m3_s"] = max(audit["max_junction_imbalance_m3_s"],
                                                   hydraulics["max_junction_imbalance_m3_s"])
        audit["peak_element_flow_m3_s"] = max([audit["peak_element_flow_m3_s"],
                                               *map(abs, hydraulics["flows_m3_s"].values())])
        if audit["peak_element_flow_m3_s"] > 0:
            audit["max_junction_imbalance_relative"] = (audit["max_junction_imbalance_m3_s"]
                                                        / audit["peak_element_flow_m3_s"])
        pressures = node_pressures(hydraulics, level)
        if pressures:
            audit["min_node_pressure_Pa"] = min(audit["min_node_pressure_Pa"], min(pressures.values()))
        if n:
            tracer_range[0] = min(tracer_range[0], float(tracer.min()))
            tracer_range[1] = max(tracer_range[1], float(tracer.max()))
        row = {"time_s": float(time), "tanks": {}, "junctions": {}, "elements": {},
               "balance_residual": {f"{a}_{b}": float(v) for a, b, v in zip(names, units, residual)},
               "algebraic": {"iterations": hydraulics["iterations"],
                             "max_junction_imbalance_m3_s": hydraulics["max_junction_imbalance_m3_s"],
                             "undetermined_heads": hydraulics["undetermined_heads"]}}
        for i, tank in enumerate(active["tanks"]):
            row["tanks"][tank["id"]] = {
                "level_m": float(level[i]), "mass_kg": float(inventory[i, 0]),
                "gas_pressure_Pa": float(hydraulics["gas_pressure_Pa"][tank["id"]]),
                "bottom_pressure_Pa": float(pressures[tank["id"]]),
                "head_m": float(hydraulics["heads_m"][tank["id"]]), "energy_J": float(inventory[i, 1]),
                "tracer_mass_kg": float(inventory[i, 2]), "temperature_K": float(temperature[i]),
                "tracer_mass_fraction": float(tracer[i]), "net_mass_flow_kg_s": float(rates[i, 0]),
                "net_energy_rate_W": float(rates[i, 1]), "net_tracer_flow_kg_s": float(rates[i, 2])}
        for j, head in hydraulics["junction_heads_m"].items():
            undetermined = j in hydraulics["undetermined_heads"]
            energy, z = d["props"][j]
            stagnant = j in d["stagnant"]
            row["junctions"][j] = {
                "head_m": None if undetermined else float(head),
                "pressure_Pa": None if undetermined else float(pressures[j]),
                "temperature_K": None if stagnant else float(REFERENCE_TEMPERATURE_K + energy / cp),
                "tracer_mass_fraction": None if stagnant else float(z),
                "mass_imbalance_kg_s": float(d["junction_balance"][j][0])}
        heads = hydraulics["heads_m"]
        for element, q, donor, flux in d["ports"]:
            item = {"kind": element["kind"], "source": element["source"], "target": element["target"],
                    "volumetric_flow_m3_s": float(q), "mass_flow_kg_s": float(rho * q),
                    "head_drop_m": float(heads[element["source"]] - heads[element["target"]]),
                    # Signed like q (source to target); the donor's energy may be negative
                    # below the 273.15 K reference, so copysign would lose its sign.
                    "donor": donor, "energy_flow_W": float((flux[1] if q > 0 else -flux[1]) if q else 0.0),
                    "tracer_flow_kg_s": float((flux[2] if q > 0 else -flux[2]) if q else 0.0)}
            if element["kind"] == "pump":
                lift = heads[element["target"]] - heads[element["source"]]
                envelope = element["max_flow_m3_s"] * element["speed_fraction"]
                ratio = q / envelope if envelope > 0 else (math.inf if q > 0 else 0.0)
                audit["max_pump_flow_over_envelope"] = max(audit["max_pump_flow_over_envelope"], ratio)
                item.update({"pump_head_m": float(lift), "hydraulic_power_W": float(rho * g * q * max(lift, 0.0)),
                             "within_curve_envelope": bool(ratio <= 1 + 1e-12),
                             "check_valve_closed": bool(q == 0)})
            row["elements"][element["id"]] = item
        if series and time == series[-1]["time_s"]:
            series[-1] = row
        else:
            series.append(row)
        return hydraulics

    boundaries, boundary_names = [], []
    for i, tank in enumerate(c["tanks"]):
        mass_scale = rho * tank["area_m2"]
        for label, bound, sign in (("minimum_level", tank["min_level_m"], 1), ("maximum_level", tank["max_level_m"], -1)):
            def level_event(time, state, i=i, bound=bound, sign=sign, factor=mass_scale):
                return sign * (state[3 * i] / factor - bound)
            level_event.terminal, level_event.direction = True, -1
            boundaries.append(level_event)
            boundary_names.append(f"{tank['id']}.{label}")
        for label, bound, sign in (("temperature_low", sim["min_temperature_K"], 1),
                                   ("temperature_high", sim["max_temperature_K"], -1)):
            def temperature_event(time, state, i=i, bound=bound, sign=sign):
                mass = state[3 * i]
                if mass <= 0:
                    return sign * 1.0
                return sign * (REFERENCE_TEMPERATURE_K + state[3 * i + 1] / (mass * cp) - bound)
            temperature_event.terminal, temperature_event.direction = True, -1
            boundaries.append(temperature_event)
            boundary_names.append(f"{tank['id']}.{label}")
    if c["junctions"]:
        def pressure_event(time, state):
            try:
                _, level, _, _ = _physical(active, state)
                hydraulics = _cached_hydraulics(active, level, memo)
            except FloatingPointError:
                return 1.0
            values = [rho * g * (h - elevation[j]) for j, h in hydraulics["junction_heads_m"].items()
                      if j not in hydraulics["undetermined_heads"]]
            return (min(values) - sim["min_pressure_Pa"]) / sim["min_pressure_Pa"] if values else 1.0
        pressure_event.terminal, pressure_event.direction = True, -1
        boundaries.append(pressure_event)
        boundary_names.append("junction.minimum_pressure")

    def initialise(time, label):
        memo.pop("cache", None)  # the inputs changed: never reuse a pre-event solution
        hydraulics = _cached_hydraulics(active, _physical(active, y)[1], memo)
        initializations.append({"time_s": float(time), "trigger": label, "converged": hydraulics["converged"],
                                "iterations": hydraulics["iterations"],
                                "max_junction_imbalance_m3_s": hydraulics["max_junction_imbalance_m3_s"],
                                "undetermined_heads": hydraulics["undetermined_heads"]})
        if not hydraulics["converged"]:
            raise FloatingPointError("Inicialización algebraica inconsistente en t = %g s." % time)

    duration = sim["duration_s"]
    output_times = [*np.arange(0, duration, sim["output_interval_s"]), duration]
    output_index = 1
    changes = {event["time_s"]: event["changes"] for event in c["events"]}
    initialise(0.0, "initial")
    record(0.0, y)
    for end in sorted({duration, *changes}):
        if cancel is not None and cancel():
            status, reason = "cancelled", "user_cancelled"
            break
        try:
            solution = solve_ivp(rhs, (0.0, end - time_now), y, method=sim["method"], rtol=sim["rtol"],
                                 atol=sim["atol"], max_step=sim["max_step_s"], events=boundaries,
                                 dense_output=True)
            if not solution.success:
                status, reason = "error", "integration_failed"
                diagnostics.append(str(solution.message))
                break
            accepted_time = end if solution.status == 0 else time_now + float(solution.t[-1])
            accepted_state = solution.y[:, -1]
            if not np.all(np.isfinite(accepted_state)):
                raise FloatingPointError("Estado final no finito.")
            while output_index < len(output_times) and output_times[output_index] <= accepted_time:
                sample = float(output_times[output_index])
                record(sample, solution.sol(min(sample - time_now, float(solution.t[-1]))))
                output_index += 1
            record(accepted_time, accepted_state)
            time_now, y = accepted_time, accepted_state
        except (_Cancelled, _WorkLimit) as exc:
            status = "cancelled" if isinstance(exc, _Cancelled) else "error"
            reason = "user_cancelled" if isinstance(exc, _Cancelled) else "evaluation_budget_exceeded"
            break
        except (ValueError, FloatingPointError, OverflowError, ZeroDivisionError, np.linalg.LinAlgError) as exc:
            status, reason = "error", "integration_failed"
            diagnostics.append(f"{type(exc).__name__}: {exc}")
            break
        if solution.status == 1:
            status = "limit"
            reason = boundary_names[next(i for i, hits in enumerate(solution.t_events) if len(hits))]
            events.append({"time_s": time_now, "kind": "terminal_limit", "reason": reason})
            diagnostics.append(f"Parada terminal: {reason} alcanzado en t = {time_now:.9g} s.")
            break
        if end in changes:
            _apply_changes(active, changes[end])
            events.append({"time_s": end, "kind": "input_change", "changes": copy.deepcopy(changes[end])})
            try:
                initialise(end, "event")
                record(end, y)
            except (FloatingPointError, ValueError) as exc:
                status, reason = "error", "inconsistent_initialization"
                diagnostics.append(str(exc))
                break
    tracer_tolerance = max(100 * sim["rtol"], 1e-7)
    if tracer_range[0] < -tracer_tolerance or tracer_range[1] > 1 + tracer_tolerance:
        diagnostics.append("Trazador fuera de [0,1] más allá de la tolerancia; no se recortan estados.")
        if status == "ok":
            status, reason = "error", "tracer_bounds_exceeded"
    if max(maximum_relative) > max(100 * sim["rtol"], 1e-7):
        diagnostics.append("Residuos integrados de conservación fuera de tolerancia.")
        if status == "ok":
            status, reason = "error", "balance_audit_failed"
    if audit["max_pump_flow_over_envelope"] > 1 + 1e-12:
        diagnostics.append("Una bomba operó fuera de su envolvente de curva declarada; punto extrapolado.")
        if status == "ok":
            status, reason = "error", "pump_curve_envelope_exceeded"
    if not math.isfinite(audit["min_node_pressure_Pa"]):
        audit["min_node_pressure_Pa"] = None
    result = {
        "schema_version": SCHEMA_VERSION, "configuration": c,
        "summary": {"success": status == "ok", "status": status, "stop_reason": reason,
                    "final_time_s": series[-1]["time_s"], "requested_duration_s": duration,
                    "samples": len(series), "rhs_evaluations": evaluations},
        "metadata": {"model_version": MODEL_VERSION, "config_sha256": _sha(c),
                     "provenance": c["provenance"], "simulation_data_kind": "synthetic",
                     "validation_state": "unvalidated_against_plant", "time_convention": "right_continuous",
                     "reference_temperature_K": REFERENCE_TEMPERATURE_K, "solver": sim["method"],
                     "dae": "semi-explicit index 1, reduced by nested Newton solve of junction heads",
                     "numpy_version": np.__version__, "scipy_version": scipy.__version__},
        "specification": specification_report(c, validated=True),
        "assumptions": [
            "Líquido incompresible con rho y Cp constantes; presiones absolutas; carga H = z + p/(rho g).",
            "Tanques de sección constante con puerto en el fondo; gas a presión fija o colchón cerrado p V^n = cte.",
            "Uniones sin inventario: balance de masa algebraico y mezcla perfecta instantánea.",
            "Tubería dH = k q|q|^(n-1) + r q; válvula Kv lineal en apertura; bomba H0 s^2 - kp q^2 con retención ideal.",
            "Sin inercia del fluido (sin golpe de ariete), sin compresibilidad del líquido, sin cavitación modelada: "
            "la presión mínima es un límite terminal.",
            "Adiabático; energía sensible respecto a 273.15 K; sin trabajo de bomba en el balance térmico.",
            "Una corrida completada verifica el problema declarado; no acredita una instalación experimental."],
        "audit": {"max_residual": {f"{a}_{b}": float(v) for a, b, v in zip(names, units, maximum_residual)},
                  "max_relative_residual": dict(zip(names, map(float, maximum_relative))),
                  **audit, "min_tracer_mass_fraction": tracer_range[0] if n else None,
                  "max_tracer_mass_fraction": tracer_range[1] if n else None,
                  "initializations": initializations,
                  "scope": "all tanks; ports at pressure boundaries",
                  "evaluated_at": "reported_samples_and_segment_endpoints"},
        "events": events, "diagnostics": diagnostics, "series": series,
    }
    json.dumps(result, allow_nan=False)
    return result
