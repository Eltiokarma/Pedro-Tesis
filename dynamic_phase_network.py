"""Pressure network with two-phase water vessels (C5c, ``dynamic-pressure-network/v2``).

Couples the rigid two-phase vessel of ``dynamic_phase_vessel`` (states M, U;
IAPWS-IF97 through ``steam_tables``, read only) to a pressure network whose
flows are fixed by the hydraulics, as ``dynamic_pressure_network`` (v1) does
for an incompressible liquid. v1 is not modified; this module implements v2.

All units are SI; pressures absolute in Pa; mass flows in kg/s. Nodes:

* vessel ports ``<vessel>.top`` (dome; vapour while two-phase) and
  ``<vessel>.bottom`` (liquid while two-phase), with the vessel pressure p at
  the top and p + g (rho_up (H - L) + rho_low L) at the bottom (H = V/A,
  L = V_l/A); the thermodynamics keeps one uniform p (equilibrium);
* pressure boundaries with a declared phase: subcooled liquid (IF97 region 1)
  or superheated steam (region 2);
* junctions without holdup: pressure unknown, algebraic mass balance and
  perfect mixing of enthalpy and specific volume.

Elements reuse the v1 head laws (pipe, valve Kv, pump with check valve) per
unit weight of the fluid that flows through them, whose density is that of
the donor node (upwind): rho g loss(w/rho) = p_a - p_b + rho g (z_a - z_b).
Flow sources prescribe a mass flow. By default vapour flow through a valve
uses the same incompressible Kv law with the upstream density (no expansion
factor, no choking); the audit reports the largest pressure-drop ratio. A
valve declared ``compressible: true`` (C5d) uses instead the compressible-flow
law of IEC 60534-2-1 / ISA-75.01 with the expansion factor
Y = 1 - x/(3 F_gamma x_T), x = dp/p_1, F_gamma = gamma/1.4, and the choked
limit x <= F_gamma x_T; gamma is the declared ``specific_heat_ratio`` or the
IF97 cp/cv of the donor vapour. As x -> 0 the law is the incompressible one.

The DAE is semi-explicit of index 1: given (M, U) of every vessel, the vessel
ports are pressure references and the algebraic system (element mass flows,
junction pressures) has the saddle-point Jacobian of v1; it is solved by
Newton at fixed element densities inside a fixed point on the upwind
densities. Phase changes are the explicit vessel events of
``dynamic_phase_vessel``. A completed run verifies the declared problem; it
does not validate a plant.
"""
from __future__ import annotations

import copy
import hashlib
import json
import functools
import math
from collections.abc import Mapping

import numpy as np
import scipy
from scipy.integrate import solve_ivp

import dynamic_phase_vessel as pv
import steam_tables as st
from dynamic_network import _identifier, _items, _keys, _number
from dynamic_pressure_network import SpecificationError, _flow_at_one_metre, element_flow, element_loss

SCHEMA_VERSION = "dynamic-pressure-network/v2"
MODEL_VERSION = "1.1.0"   # 1.1.0: válvulas de vapor compresibles opcionales (C5d)
MAX_NODES = 64
MAX_ELEMENTS = 256
MAX_EVENTS = 1000
MAX_SAMPLES = 20000
MAX_RHS_EVALUATIONS = 400000
MAX_PHASE_CHANGES = 50
MAX_DENSITY_ITERATIONS = 30
DENSITY_RTOL = 1e-13
GAMMA_RTOL = 1e-10   # gamma de un donante de unión depende de su presión; T por Newton a redondeo
VAPOR_DROP_NOTE = 0.1   # umbral propio, indicativo: por encima la ley Kv incompresible es dudosa
CLASSIFICATIONS = {"published_reproduction", "documented_adaptation", "analytical_limit"}
ELEMENT_KINDS = ("pipe", "valve", "pump", "flow_source")
PORTS = ("top", "bottom")
PORT_PHASE = {"top": "vapor", "bottom": "liquid"}

_ELEMENT_FIELDS = {
    "pipe": {"quadratic_coefficient_s2_m5", "linear_coefficient_s_m2", "exponent"},
    "valve": {"kv_m3_h", "opening"},
    "pump": {"shutoff_head_m", "curve_coefficient_s2_m5", "speed_fraction", "max_flow_m3_s"},
    "flow_source": {"mass_flow_kg_s"},
}
_COMPRESSIBLE_FIELDS = {"compressible", "xT", "specific_heat_ratio"}   # opcionales de una válvula (C5d)
IEC_GAMMA_REFERENCE = 1.4   # F_gamma = gamma / 1.4 (IEC 60534-2-1; transcrito, cotejo pendiente)
_EVENT_FIELDS = {
    "elements": {"opening", "speed_fraction", "mass_flow_kg_s"},
    "boundaries": {"pressure_Pa", "temperature_K"},
    "vessels": {"heat_W"},
}
_VESSEL_FIELDS = {"id", "volume_m3", "metal_mass_kg", "metal_cp_J_kg_K", "level_area_m2", "bottom_elevation_m",
                  "heat_W", "initial", "min_pressure_Pa", "max_pressure_Pa", "min_liquid_volume_m3",
                  "max_liquid_volume_m3"}


ASSUMPTIONS = (
    "Recipientes de dynamic-phase-vessel/v1: rígidos, agua pura en equilibrio, IF97 regiones 1, 2 y 4, metal "
    "a la temperatura del agua, sin «swell».",
    "Puerto superior a la presión del recipiente; puerto inferior con la columna hidrostática de vapor y "
    "líquido (H = V/A); la termodinámica usa una sola presión.",
    "Cada elemento lleva el fluido de su nodo donante (aguas arriba) con su densidad, entalpía y volumen "
    "específico; leyes de carga de v1 por unidad de peso de ese fluido.",
    "Vapor por válvula o tubería con la misma ley incompresible y la densidad aguas arriba: sin factor de "
    "expansión ni flujo crítico; la auditoría informa la caída relativa máxima.",
    "Uniones sin inventario: balance de masa algebraico; mezcla perfecta de entalpía y volumen específico "
    "(volumen ideal, sin exceso).",
    "Sin trabajo de bomba ni disipación en el balance de energía; sin pérdidas al ambiente; sin inercia del "
    "fluido (sin golpe de ariete).",
    "Una zona de la red lleva una sola fase declarada; no hay condensadores, atemperadores ni inyectores.",
    "Una corrida completada verifica el problema declarado; no acredita una instalación experimental.")
COMPRESSIBLE_ASSUMPTION = (
    "Vapor por tubería, o por válvula sin «compressible», con la ley incompresible y la densidad aguas arriba; "
    "las válvulas con compressible: true usan W = (Kv/3600) Y sqrt(1000 rho_1 x p_1/1e5) de IEC 60534-2-1 con "
    "Y = 1 - x/(3 F_gamma x_T), F_gamma = gamma/1,4 y x <= F_gamma x_T (flujo crítico), F_P = 1 (sin reductores), "
    "x_T constante con la apertura y gamma declarado o cp/cv de IF97 del vapor donante.")


class _Cancelled(Exception):
    pass


class _WorkLimit(Exception):
    pass


def _text(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name}: texto no vacío requerido.")
    return value


# ------------------------------------------------------------- validación

def _vessel_as_v1(vessel, simulation):
    """The vessel written as a dynamic-phase-vessel/v1 case (same validation rules)."""
    return {"schema_version": pv.SCHEMA_VERSION, "case_id": "v2-" + vessel["id"], "title": vessel["id"],
            "provenance": {"classification": "analytical_limit", "source": "red v2", "notes": "recipiente de la red"},
            "vessel": {k: vessel[k] for k in ("volume_m3", "metal_mass_kg", "metal_cp_J_kg_K", "level_area_m2")},
            "initial": copy.deepcopy(vessel["initial"]),
            "inputs": {"feed_mass_flow_kg_s": 0.0, "feed_temperature_K": 300.0, "feed_pressure_Pa": 1e7,
                       "steam_mass_flow_kg_s": 0.0, "drain_mass_flow_kg_s": 0.0, "heat_W": vessel["heat_W"]},
            "simulation": {"duration_s": simulation["duration_s"], "output_interval_s": simulation["output_interval_s"],
                           "max_step_s": simulation["max_step_s"], "rtol": simulation["rtol"],
                           "atol_kg": simulation["atol_kg"], "atol_J": simulation["atol_J"],
                           "method": simulation["method"],
                           **{k: vessel[k] for k in ("min_pressure_Pa", "max_pressure_Pa", "min_liquid_volume_m3",
                                                     "max_liquid_volume_m3")}},
            "events": []}


def boundary_properties(boundary):
    """IF97 state of a boundary (SI): specific enthalpy and volume, checked against its phase."""
    p_Pa, T_K = boundary["pressure_Pa"], boundary["temperature_K"]
    try:
        region = st.region(p_Pa / 1e6, T_K)
    except ValueError as exc:
        raise ValueError(f"{boundary['id']}: estado fuera de IF97: {exc}") from exc
    expected = 1 if boundary["phase"] == "liquid" else 2
    if region != expected:
        raise ValueError(f"{boundary['id']}: (p, T) no está en la región IF97 de {boundary['phase']} "
                         "(líquido subenfriado: región 1; vapor sobrecalentado: región 2).")
    props = st.properties_pT(p_Pa / 1e6, T_K)
    return {"p": p_Pa, "z": boundary["elevation_m"], "h": props["h_kJ_kg"] * 1e3, "v": props["v_m3_kg"],
            "phase": boundary["phase"], "T": T_K}


def _validate_element(element, nodes):
    if not isinstance(element, Mapping) or element.get("kind") not in ELEMENT_KINDS:
        raise ValueError(f"elements: kind debe ser uno de {list(ELEMENT_KINDS)}.")
    kind = element["kind"]
    _keys(element, {"id", "kind", "source", "target"} | _ELEMENT_FIELDS[kind], "elements",
          optional=_COMPRESSIBLE_FIELDS if kind == "valve" else ())
    identifier = element["id"]
    for end in ("source", "target"):
        if not isinstance(element[end], str) or element[end] not in nodes:
            raise ValueError(f"{identifier}: {end} inexistente {element[end]!r}; debe ser un nodo declarado "
                             "(unión, frontera o puerto <recipiente>.top / <recipiente>.bottom).")
    if element["source"] == element["target"]:
        raise ValueError(f"{identifier}: autoconexión de un nodo consigo mismo.")
    if kind == "pipe":
        for key in ("quadratic_coefficient_s2_m5", "linear_coefficient_s_m2"):
            element[key] = _number(element[key], f"{identifier}.{key}", low=0)
        element["exponent"] = _number(element["exponent"], identifier + ".exponent", low=1.0, high=2.0)
        k, r = element["quadratic_coefficient_s2_m5"], element["linear_coefficient_s_m2"]
        if k == 0 and r == 0:
            raise ValueError(f"{identifier}: tubería sin resistencia; une los nodos o declara k o r positivos.")
        if element["exponent"] != 2.0 and r != 0:
            raise ValueError(f"{identifier}: con exponente distinto de 2 la resistencia lineal debe ser 0.")
    elif kind == "valve":
        element["kv_m3_h"] = _number(element["kv_m3_h"], identifier + ".kv_m3_h", positive=True)
        element["opening"] = _number(element["opening"], identifier + ".opening", low=0, high=1)
        _validate_compressible(element)
    elif kind == "pump":
        element["shutoff_head_m"] = _number(element["shutoff_head_m"], identifier + ".shutoff_head_m", low=0)
        element["curve_coefficient_s2_m5"] = _number(element["curve_coefficient_s2_m5"],
                                                     identifier + ".curve_coefficient_s2_m5", positive=True)
        element["speed_fraction"] = _number(element["speed_fraction"], identifier + ".speed_fraction", low=0, high=1)
        element["max_flow_m3_s"] = _number(element["max_flow_m3_s"], identifier + ".max_flow_m3_s", positive=True)
    else:
        element["mass_flow_kg_s"] = _number(element["mass_flow_kg_s"], identifier + ".mass_flow_kg_s", low=0)


def _validate_compressible(element):
    """Optional compressible-vapour fields of a valve (C5d); absent means the v1 incompressible law."""
    identifier = element["id"]
    flag = element.get("compressible", False)
    if not isinstance(flag, bool):
        raise ValueError(f"{identifier}.compressible: true o false.")
    if not flag:
        if {"xT", "specific_heat_ratio"} & element.keys():
            raise ValueError(f"{identifier}: xT y specific_heat_ratio solo valen con compressible: true.")
        return
    if "xT" not in element:
        raise ValueError(f"{identifier}: una válvula compresible requiere xT (factor de razón de caída de presión "
                         "del elemento, IEC 60534-2-1).")
    element["xT"] = _number(element["xT"], identifier + ".xT", positive=True, high=1.0)
    if "specific_heat_ratio" in element:
        element["specific_heat_ratio"] = _number(element["specific_heat_ratio"], identifier + ".specific_heat_ratio",
                                                 low=1.0 + 1e-9, high=10.0)


def is_compressible(element):
    return element["kind"] == "valve" and element.get("compressible", False) is True


def validate_phase_network(config):
    """Return a validated deep copy; unknown fields and incompatible specs fail.

    Raises :class:`SpecificationError` (a ValueError) when the algebraic system
    is under- or overdetermined, when an element joins a vapour zone with a
    liquid zone, or when a pump sits in a vapour zone.
    """
    _keys(config, {"schema_version", "case_id", "title", "provenance", "gravity_m_s2", "vessels", "junctions",
                   "boundaries", "elements", "simulation", "events"}, "caso")
    c = copy.deepcopy(dict(config))
    if c["schema_version"] != SCHEMA_VERSION:
        raise ValueError(f"schema_version: se requiere {SCHEMA_VERSION} (la v1 la simula dynamic_pressure_network).")
    for key in ("case_id", "title"):
        _text(c[key], key)
    _keys(c["provenance"], {"classification", "source", "notes"}, "provenance")
    for key, value in c["provenance"].items():
        _text(value, "provenance." + key)
    if c["provenance"]["classification"] not in CLASSIFICATIONS:
        raise ValueError("provenance.classification: categoría de verificación teórica requerida.")
    c["gravity_m_s2"] = _number(c["gravity_m_s2"], "gravity_m_s2", positive=True, high=100.0)
    s = c["simulation"]
    _keys(s, {"duration_s", "output_interval_s", "max_step_s", "rtol", "atol_kg", "atol_J", "method",
              "min_junction_pressure_Pa"}, "simulation")
    for key in set(s) - {"method"}:
        s[key] = _number(s[key], "simulation." + key, positive=True)
    if s["method"] not in ("BDF", "Radau"):
        raise ValueError("simulation.method: BDF o Radau.")
    if not 1e-13 <= s["rtol"] <= 1e-2:
        raise ValueError("Tolerancias fuera del dominio numérico admitido.")
    events = c["events"] if isinstance(c["events"], list) else []
    if s["duration_s"] / s["output_interval_s"] + len(events) + 2 > MAX_SAMPLES:
        raise ValueError("Demasiadas muestras de salida.")
    if s["duration_s"] / s["max_step_s"] > MAX_RHS_EVALUATIONS / 10:
        raise ValueError("El paso máximo exige demasiadas evaluaciones.")
    _items(c["vessels"], "vessels", MAX_NODES, nonempty=True)
    _items(c["junctions"], "junctions", MAX_NODES)
    _items(c["boundaries"], "boundaries", MAX_NODES)
    _items(c["elements"], "elements", MAX_ELEMENTS, nonempty=True)
    ids = set()

    def unique(item, section):
        identifier = _identifier(item.get("id") if isinstance(item, Mapping) else None, section + ".id")
        if identifier in ids:
            raise ValueError(f"Identificador duplicado: {identifier}.")
        ids.add(identifier)
        return identifier

    nodes = set()
    for vessel in c["vessels"]:
        _keys(vessel, _VESSEL_FIELDS, "vessels")
        identifier = unique(vessel, "vessels")
        vessel["bottom_elevation_m"] = _number(vessel["bottom_elevation_m"], identifier + ".bottom_elevation_m",
                                               low=-1e4, high=1e4)
        checked = pv.validate_phase_vessel(_vessel_as_v1(vessel, s))
        for key in ("volume_m3", "metal_mass_kg", "metal_cp_J_kg_K", "level_area_m2"):
            vessel[key] = checked["vessel"][key]
        vessel["initial"] = checked["initial"]
        vessel["heat_W"] = checked["inputs"]["heat_W"]
        for key in ("min_pressure_Pa", "max_pressure_Pa", "min_liquid_volume_m3", "max_liquid_volume_m3"):
            vessel[key] = checked["simulation"][key]
        nodes |= {f"{identifier}.{port}" for port in PORTS}
    for junction in c["junctions"]:
        _keys(junction, {"id", "elevation_m"}, "junctions")
        identifier = unique(junction, "junctions")
        junction["elevation_m"] = _number(junction["elevation_m"], identifier + ".elevation_m", low=-1e4, high=1e4)
        nodes.add(identifier)
    for boundary in c["boundaries"]:
        _keys(boundary, {"id", "phase", "elevation_m", "pressure_Pa", "temperature_K"}, "boundaries")
        identifier = unique(boundary, "boundaries")
        if boundary["phase"] not in ("liquid", "vapor"):
            raise ValueError(f"{identifier}.phase: liquid o vapor.")
        boundary["elevation_m"] = _number(boundary["elevation_m"], identifier + ".elevation_m", low=-1e4, high=1e4)
        boundary["pressure_Pa"] = _number(boundary["pressure_Pa"], identifier + ".pressure_Pa", positive=True,
                                          high=pv.P_MAX_PA)
        boundary["temperature_K"] = _number(boundary["temperature_K"], identifier + ".temperature_K",
                                            low=pv.T_LOW_K, high=pv.T_VAPOR_MAX_K)
        boundary_properties(boundary)
        nodes.add(identifier)
    for element in c["elements"]:
        unique(element, "elements")
        _validate_element(element, nodes)
    _validate_events(c)
    specification_report(c, validated=True)
    try:
        hydraulics = solve_network(c, initial_states(c))
    except (OverflowError, FloatingPointError, ZeroDivisionError) as exc:
        raise ValueError(f"Estado inicial no representable: {exc}") from exc
    if not hydraulics["converged"]:
        raise SpecificationError("No se encontró una solución hidráulica inicial consistente: " + hydraulics["message"])
    low = [j for j, p in hydraulics["junction_pressure_Pa"].items()
           if j not in hydraulics["undetermined"] and p < s["min_junction_pressure_Pa"]]
    if low:
        raise ValueError(f"{low}: presión inicial de unión bajo la mínima declarada.")
    return c


def _validate_events(c):
    _items(c["events"], "events", MAX_EVENTS)
    section_ids = {section: {item["id"]: item for item in c[section]} for section in _EVENT_FIELDS}
    previous = 0.0
    check = copy.deepcopy(c)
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
                _keys(values, set(), "evento." + identifier, optional=allowed)
                if not values:
                    raise ValueError("Cambio vacío.")
                for key, value in values.items():
                    name = "evento." + identifier + "." + key
                    if key in ("opening", "speed_fraction"):
                        values[key] = _number(value, name, low=0, high=1)
                    elif key == "heat_W":
                        values[key] = _number(value, name, low=-1e10, high=1e10)
                    elif key == "pressure_Pa":
                        values[key] = _number(value, name, positive=True, high=pv.P_MAX_PA)
                    elif key == "temperature_K":
                        values[key] = _number(value, name, low=pv.T_LOW_K, high=pv.T_VAPOR_MAX_K)
                    else:
                        values[key] = _number(value, name, low=0)
        _apply_changes(check, event["changes"])
        for boundary in check["boundaries"]:
            boundary_properties(boundary)


def _apply_changes(case, changes):
    for section, updates in changes.items():
        by_id = {item["id"]: item for item in case[section]}
        for identifier, values in updates.items():
            by_id[identifier].update(copy.deepcopy(values))


# ------------------------------------------------- análisis de especificación

def _fixed_ids(case):
    return ({f"{v['id']}.{port}" for v in case["vessels"] for port in PORTS}
            | {b["id"] for b in case["boundaries"]})


def _static_phase(case):
    """Phase of every fixed node from its declaration (vessel ports: top vapour, bottom liquid)."""
    phase = {f"{v['id']}.{port}": PORT_PHASE[port] for v in case["vessels"] for port in PORTS}
    phase.update({b["id"]: b["phase"] for b in case["boundaries"]})
    return phase


def _islands(case, active):
    parent = {node: node for node in _fixed_ids(case) | {j["id"] for j in case["junctions"]}}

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
    # A closed valve and a stopped pump (always blocked, w = 0) do not join their end nodes.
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
                net += element["mass_flow_kg_s"]
            elif inside_source and not inside_target:
                net -= element["mass_flow_kg_s"]
    return net


def specification_report(config, *, validated=False):
    """Degrees of freedom, pressure references and phase zones of the algebraic system.

    Zones are node groups joined by any element: each zone carries one fluid
    phase (declared by its boundaries and vessel ports). A zone with both a
    vapour and a liquid node is rejected: the model has no condenser,
    desuperheater or injector element. Pumps only in liquid zones. Islands
    (groups joined by head-law elements) need a pressure reference, as in v1.
    """
    c = config if validated else validate_phase_network(config)
    references = _fixed_ids(c)
    phase = _static_phase(c)
    zones = []
    for zone in _islands(c, lambda e: True):
        phases = {phase[n] for n in zone if n in phase}
        if len(phases) > 1:
            raise SpecificationError(
                f"Incompatible: {sorted(zone)} une nodos de vapor y de líquido "
                f"({sorted(n for n in zone if phase.get(n) == 'vapor')} con "
                f"{sorted(n for n in zone if phase.get(n) == 'liquid')}); no hay elemento de cambio de fase en la red.")
        label = phases.pop() if phases else None
        zones.append({"nodes": sorted(zone), "phase": label})
        for element in c["elements"]:
            if element["kind"] == "pump" and element["source"] in zone and label == "vapor":
                raise SpecificationError(f"Incompatible: la bomba {element['id']} está en una zona de vapor "
                                         "(una bomba de líquido no comprime vapor).")
            if is_compressible(element) and element["source"] in zone and label != "vapor":
                raise SpecificationError(f"Incompatible: la válvula compresible {element['id']} está en una zona "
                                         f"de {label or 'fase sin declarar'}; la ley de IEC 60534-2-1 es para vapor.")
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
                f"(neto {net:.6g} kg/s) y esas presiones no tienen referencia.")
        static.append(members)
    if static:
        raise SpecificationError(f"Subdeterminado: las presiones de {static} no tienen referencia "
                                 "(ningún recipiente ni frontera unido por tubería, válvula o bomba).")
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
                    f"en {sorted(island)} no tienen salida (neto {net:.6g} kg/s).")
            isolated.append({"state": label, "time_s": time, "nodes": sorted(island)})
    n_elements = len(c["elements"])
    n_prescribed = sum(1 for e in c["elements"] if e["kind"] == "flow_source")
    return {"unknown_junction_pressures": len(junctions), "unknown_element_flows": n_elements - n_prescribed,
            "prescribed_flows": n_prescribed, "junction_balance_equations": len(junctions),
            "element_law_equations": n_elements - n_prescribed, "differential_states": 2 * len(c["vessels"]),
            "pressure_references": sorted(references), "phase_zones": zones, "dae_index": 1,
            "islands_isolated_by_closed_valves": isolated, "status": "well_posed"}


# ------------------------------------------------------------ nodos fijos

def initial_states(case):
    """Vessel thermodynamic states at t = 0 (one dict per vessel)."""
    out = []
    for vessel in case["vessels"]:
        mass, energy, regime = pv.initial_inventory(vessel, vessel["initial"])
        out.append(pv.vessel_state(vessel, mass, energy, regime))
    return out


def vessel_ports(vessel, state, gravity):
    """Pressure, elevation, enthalpy and specific volume of both ports of a vessel."""
    height = vessel["volume_m3"] / vessel["level_area_m2"]
    if state["regime"] == "two_phase":
        sat = state["saturation"]
        v_up, v_low = sat["vg"], sat["vf"]
        level = state["liquid_volume_m3"] / vessel["level_area_m2"]
        h_top, h_bottom = state["h_vapor"], state["h_liquid"]
    else:
        v_up = v_low = state["v"]
        level = height if state["regime"] == "liquid" else 0.0
        h_top = h_bottom = state["h_vapor"]
    p_top = state["p_Pa"]
    p_bottom = p_top + gravity * ((height - level) / v_up + level / v_low)
    z = vessel["bottom_elevation_m"]
    phase = state["regime"] if state["regime"] != "two_phase" else None
    T = state["T_K"]
    return {f"{vessel['id']}.top": {"p": p_top, "z": z + height, "h": h_top, "v": v_up, "phase": phase or "vapor",
                                    "T": T},
            f"{vessel['id']}.bottom": {"p": p_bottom, "z": z, "h": h_bottom, "v": v_low,
                                       "phase": phase or "liquid", "T": T}}


def fixed_nodes(case, states, boundary_props=None):
    nodes = {}
    for vessel, state in zip(case["vessels"], states):
        nodes.update(vessel_ports(vessel, state, case["gravity_m_s2"]))
    for boundary in case["boundaries"]:
        nodes[boundary["id"]] = (boundary_props[boundary["id"]] if boundary_props is not None
                                 else boundary_properties(boundary))
    return nodes


# ------------------------------------------------- vapor compresible (C5d)

def expansion_terms(x, gamma, xT):
    """IEC 60534-2-1 terms of a compressible flow at pressure-drop ratio x = dp/p_1 >= 0.

    F_gamma = gamma/1.4; choked ratio x_c = F_gamma x_T; x_eff = min(x, x_c);
    Y = 1 - x_eff/(3 x_c). Returns also Phi = Y^2 x_eff, the squared mass-flow
    factor (W^2 proportional to rho_1 p_1 Phi), and dPhi/dx, which is
    (1 - x/(3 x_c))(1 - x/x_c) below the choke and 0 above: Phi is C1 at x_c.
    """
    critical = gamma / IEC_GAMMA_REFERENCE * xT
    choked = x >= critical
    effective = critical if choked else x
    y = 1.0 - effective / (3.0 * critical)
    slope = 0.0 if choked else y * (1.0 - x / critical)
    return {"x": x, "x_choked": critical, "x_effective": effective, "Y": y, "choked": bool(choked),
            "phi": y * y * effective, "dphi_dx": slope, "F_gamma": gamma / IEC_GAMMA_REFERENCE}


def compressible_drive(drop, p_source, p_target, gamma, xT):
    """Equivalent incompressible drive S (Pa) of a compressible valve and dS/dp_source, dS/dp_target.

    ``drop`` = p_source - p_target + rho_1 g (z_source - z_target); the
    upstream pressure p_1 is the source's when drop >= 0, the target's
    otherwise. S = sign(drop) p_1 Phi(|drop|/p_1): the v1 element residual
    rho g K q|q| = S then gives W = (Kv/3600) Y sqrt(1000 rho_1 x_eff p_1/1e5),
    and S = drop + O(drop^2/p_1) as x -> 0. Both derivatives are continuous.
    """
    upstream = p_source if drop >= 0 else p_target
    if not upstream > 0:
        raise FloatingPointError("Presión aguas arriba no positiva en una válvula compresible.")
    terms = expansion_terms(abs(drop) / upstream, gamma, xT)
    sign = 1.0 if drop >= 0 else -1.0
    value = sign * upstream * terms["phi"]
    secant = terms["phi"] - terms["x"] * terms["dphi_dx"]   # dS/dp_1 a caída fija, por el signo
    if drop >= 0:
        d_source, d_target = terms["dphi_dx"] + secant, -terms["dphi_dx"]
    else:
        d_source, d_target = terms["dphi_dx"], -(terms["dphi_dx"] + secant)
    return value, d_source, d_target, terms


def compressible_valve_mass_flow(element, p_source, p_target, density, gamma, gravity=9.80665, dz=0.0):
    """Mass flow (kg/s, source to target) of a compressible valve between two known pressures."""
    if element["opening"] == 0:
        return 0.0, None
    drop = p_source - p_target + density * gravity * dz
    value, _, _, terms = compressible_drive(drop, p_source, p_target, gamma, element["xT"])
    return element_flow(element, value / (density * gravity), gravity)[0] * density, terms


@functools.lru_cache(maxsize=4096)
def _if97_vapor_ratio(p_Pa, T_K):
    p_MPa = p_Pa / 1e6
    props = st._region2(p_MPa, T_K)   # región 2 (también metaestable junto a la saturación); solo lectura
    step = p_MPa * 1e-3   # diferencia centrada de cinco puntos: truncamiento ~h^4 y redondeo ~eps/h, ambos ~1e-12

    def volume(k):
        return st._region2(p_MPa + k * step, T_K)["v_m3_kg"]
    dv_dp = (volume(-2) - 8.0 * volume(-1) + 8.0 * volume(1) - volume(2)) / (12e6 * step)
    v = props["v_m3_kg"]
    compressibility = -dv_dp / v
    gamma = props["w_m_s"] ** 2 * compressibility / v
    return gamma, props["w_m_s"] ** 2 / (p_Pa * v)


def vapor_specific_heat_ratio(p_Pa, T_K):
    """IF97 cp/cv of steam at (p, T) from w^2 = gamma (dp/drho)_T: gamma = w^2 kappa_T / v.

    w and v from region 2 of ``steam_tables`` (read only); kappa_T by a
    five-point central difference in p (relative step 1e-3). Returns (gamma, kappa_s) where
    kappa_s = w^2/(p v) is the isentropic exponent, reported for information.
    """
    return _if97_vapor_ratio(float(p_Pa), float(T_K))


def _donor_temperature(p_Pa, h_J_kg):
    """Temperature of a vapour donor from (p, h); saturated vapour if (p, h) falls in the dome."""
    p_MPa, h_kJ = p_Pa / 1e6, h_J_kg / 1e3
    state = st.properties_ph(p_MPa, h_kJ)
    if state["region"] == 1:
        return None
    if state["region"] != 2:
        return st.saturation_temperature_K(p_MPa)
    temperature = state["T_K"]
    for _ in range(3):   # Newton en T sobre h(p, T) de la región 2: quita el ruido de la inversión por brentq
        props = st._region2(p_MPa, temperature)
        temperature -= (props["h_kJ_kg"] - h_kJ) / props["cp_kJ_kg_K"]
    return temperature


def _element_gamma(element, node, props, pressure, fixed):
    """Specific-heat ratio of a compressible valve's donor; None if the donor is not vapour."""
    if node in fixed:
        if fixed[node]["phase"] != "vapor":
            return None
        if "specific_heat_ratio" in element:
            return element["specific_heat_ratio"]
        return vapor_specific_heat_ratio(fixed[node]["p"], fixed[node]["T"])[0]
    if props is None or props.get("h") is None:
        return None
    temperature = _donor_temperature(pressure, props["h"])
    if temperature is None:
        return None
    if "specific_heat_ratio" in element:
        return element["specific_heat_ratio"]
    return vapor_specific_heat_ratio(pressure, temperature)[0]


# ----------------------------------------------------- hidráulica algebraica

def _fixed_pair_flow(element, a, b, gravity, gamma=None):
    """Explicit mass flow of an element between two fixed nodes, with upwind density.

    With ``gamma`` (a compressible valve with a vapour donor) the head is the
    equivalent drive S of :func:`compressible_drive` per unit weight.
    """
    def head(v):
        drive = (a["p"] - b["p"]) * v / gravity + a["z"] - b["z"]
        if gamma is None:
            return drive
        return compressible_drive(drive * gravity / v, a["p"], b["p"], gamma, element["xT"])[0] * v / gravity

    if element["kind"] == "pump":
        return element_flow(element, head(a["v"]), gravity)[0] / a["v"]
    forward = head(a["v"])
    if forward > 0:
        return element_flow(element, forward, gravity)[0] / a["v"]
    backward = head(b["v"])
    if backward < 0:
        return element_flow(element, backward, gravity)[0] / b["v"]
    return 0.0  # hidrostática equilibrada con cualquier sentido: sin flujo


def _zone_volume(case, fixed):
    """Fallback specific volume of every node: mean over the fixed nodes of its zone."""
    out = {}
    for zone in _islands(case, lambda e: True):
        values = [fixed[n]["v"] for n in zone if n in fixed]
        h = [fixed[n]["h"] for n in zone if n in fixed]
        for node in zone:
            out[node] = (math.fsum(values) / len(values), math.fsum(h) / len(h)) if values else (None, None)
    return out


def _mixing(case, fixed, flows, fallback):
    """Junction enthalpy and specific volume from perfect mixing of the inflows (linear system)."""
    junction_ids = [j["id"] for j in case["junctions"]]
    index = {j: i for i, j in enumerate(junction_ids)}
    n = len(junction_ids)
    matrix, rhs, inflow = np.zeros((n, n)), np.zeros((n, 2)), np.zeros(n)
    for element in case["elements"]:
        w = flows[element["id"]]
        if w == 0:
            continue
        donor, receiver = (element["source"], element["target"]) if w > 0 else (element["target"], element["source"])
        if receiver not in index:
            continue
        r = index[receiver]
        inflow[r] += abs(w)
        matrix[r, r] += abs(w)
        if donor in index:
            matrix[r, index[donor]] -= abs(w)
        else:
            rhs[r] += abs(w) * np.array([fixed[donor]["h"], fixed[donor]["v"]])
    stagnant = inflow == 0
    for r in np.flatnonzero(stagnant):
        matrix[r, :] = 0.0
        matrix[r, r] = 1.0
        volume, enthalpy = fallback[junction_ids[r]]
        rhs[r] = [enthalpy or 0.0, volume or 1e-3]
    props = {}
    if n:
        try:
            solution = np.linalg.solve(matrix, rhs)
        except np.linalg.LinAlgError as exc:
            raise FloatingPointError("Mezcla en uniones indeterminada (lazo de uniones sin inventario).") from exc
        if not np.all(np.isfinite(solution)) or np.any(solution[:, 1] <= 0):
            raise FloatingPointError("Mezcla en uniones no representable.")
        for j, row in zip(junction_ids, solution):
            props[j] = {"h": float(row[0]), "v": float(row[1])}
    return props, {j for j, still in zip(junction_ids, stagnant) if still}


def _donor(element, w, fixed, junction_props, fallback):
    """Upwind node and its (h, v); a zero flow takes a fixed end or the zone fallback."""
    if w > 0:
        node = element["source"]
    elif w < 0:
        node = element["target"]
    else:
        node = next((n for n in (element["source"], element["target"]) if n in fixed), element["source"])
    props = fixed.get(node) or junction_props.get(node)
    if props is None:
        volume, enthalpy = fallback[node]
        props = {"h": enthalpy, "v": volume}
    return node, props


def _solve_fixed_density(case, fixed, elevation, pressures, flows, blocked, volume, gamma=None):
    """Newton on element mass flows and junction pressures at fixed element densities.

    Element residual (Pa): rho g loss(w/rho) - (p_a - p_b) - rho g (z_a - z_b);
    junction residual: sum of mass inflows. Same saddle-point structure,
    Armijo search and check-valve active set as v1. A compressible valve with
    a vapour donor (``gamma[id]`` set) replaces the drive by S(drive, p_1) of
    :func:`compressible_drive`; its row of the Jacobian takes -dS/dp instead
    of the -1, +1 of the saddle point.
    """
    gamma = gamma or {}
    g = case["gravity_m_s2"]
    junction_ids = [j["id"] for j in case["junctions"]]
    elements = case["elements"]
    toggles = {}
    iterations, converged, message = 0, False, "convergió"
    eps = np.finfo(float).eps
    determined = set()
    for _ in range(2 * len(elements) + 4):
        constant, free = {}, []
        for e in elements:
            if e["kind"] == "flow_source":
                constant[e["id"]] = e["mass_flow_kg_s"]
            elif (e["kind"] == "valve" and e["opening"] == 0) or e["id"] in blocked:
                constant[e["id"]] = 0.0
            elif e["source"] in fixed and e["target"] in fixed:
                constant[e["id"]] = _fixed_pair_flow(e, fixed[e["source"]], fixed[e["target"]], g,
                                                     gamma.get(e["id"]))
            else:
                free.append(e)
        free_ids = {x["id"] for x in free}
        determined, gauges, solved = set(), set(), set()
        for island in _islands(case, lambda e: e["id"] in free_ids):
            if island & set(fixed):
                determined |= island
                solved |= island
            elif any(x["source"] in island for x in free):
                # Island without a pressure reference: its elements still carry the
                # flows its balances impose. One junction holds its previous pressure
                # as a gauge (its balance is checked below); the island stays undetermined.
                gauges.add(next(j for j in junction_ids if j in island))
                solved |= island
        unknown = [j for j in junction_ids if j in solved and j not in gauges]
        loose = [e for e in free if e["source"] not in solved and e["target"] not in solved]
        for e in loose:
            if e["kind"] == "pump":
                return False, iterations, "Bomba en un lazo sin referencia de presión.", flows, determined
            constant[e["id"]] = 0.0
        free = [e for e in free if e not in loose]
        p_index = {j: len(free) + i for i, j in enumerate(unknown)}
        position = {e["id"]: i for i, e in enumerate(free)}
        size = len(free) + len(unknown)
        compressible_rows = {e["id"]: None for e in free if gamma.get(e["id"]) is not None}
        rho = np.array([1.0 / volume[e["id"]] for e in free])
        x = np.array([flows[e["id"]] if e["id"] in flows else r * _flow_at_one_metre(e, g)
                      for e, r in zip(free, rho)] + [pressures[j] for j in unknown], dtype=float)

        def residual(vector):
            all_p = {n: f["p"] for n, f in fixed.items()}
            all_p.update(pressures)
            all_p.update({j: vector[p_index[j]] for j in unknown})
            out, tolerance, slopes = np.zeros(size), np.zeros(size), np.zeros(len(free))
            for i, e in enumerate(free):
                loss, slope = element_loss(e, vector[i] / rho[i], g)
                a, b = all_p[e["source"]], all_p[e["target"]]
                weight = rho[i] * g
                if e["id"] in compressible_rows:
                    drive = (a - b) + weight * (elevation[e["source"]] - elevation[e["target"]])
                    value, d_a, d_b, _ = compressible_drive(drive, a, b, gamma[e["id"]], e["xT"])
                    out[i] = weight * loss - value
                    compressible_rows[e["id"]] = (d_a, d_b)
                else:
                    out[i] = weight * loss - (a - b) - weight * (elevation[e["source"]] - elevation[e["target"]])
                slopes[i] = g * slope
                tolerance[i] = 64.0 * eps * max(abs(a), abs(b), abs(weight * loss), 1.0)
            balance = np.zeros(len(unknown))
            for e in elements:
                value = constant[e["id"]] if e["id"] in constant else vector[position[e["id"]]]
                for end, sign in (("source", -1.0), ("target", 1.0)):
                    if e[end] in p_index:
                        balance[p_index[e[end]] - len(free)] += sign * value
            out[len(free):] = balance
            scale = max([1e-8, *map(abs, vector[:len(free)]), *map(abs, constant.values())])
            tolerance[len(free):] = 1e-14 * scale
            return out, tolerance, slopes

        matrix_b = np.zeros((len(unknown), len(free)))
        for i, e in enumerate(free):
            if e["source"] in p_index:
                matrix_b[p_index[e["source"]] - len(free), i] = -1.0
            if e["target"] in p_index:
                matrix_b[p_index[e["target"]] - len(free), i] = 1.0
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
            for i, e in enumerate(free):
                if e["id"] in compressible_rows:
                    d_a, d_b = compressible_rows[e["id"]]
                    for end, derivative in (("source", d_a), ("target", d_b)):
                        if e[end] in p_index:
                            jacobian[i, p_index[e[end]]] = -derivative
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
                if float(np.linalg.norm(weight * candidate[0])) <= (1.0 - 1e-4 * factor) * merit0 or factor < 1e-10:
                    break
                factor *= 0.5
            x, (out, tolerance, slopes) = trial, candidate
            if factor < 1e-10:
                converged = bool(np.all(np.abs(out) <= 100.0 * tolerance))
                message = "Newton estancado en la búsqueda lineal"
                break
        else:
            converged, message = False, "Newton sin convergencia en 200 iteraciones"
        flows = {e["id"]: float(x[i]) for i, e in enumerate(free)}
        flows.update(constant)
        pressures.update({j: float(x[p_index[j]]) for j in unknown})
        if not converged:
            break
        all_p = {n: f["p"] for n, f in fixed.items()}
        all_p.update(pressures)
        changed = False
        for e in elements:
            if e["kind"] != "pump" or e["speed_fraction"] == 0 or toggles.get(e["id"], 0) >= 2:
                continue
            gain = e["shutoff_head_m"] * e["speed_fraction"] ** 2
            lift = ((all_p[e["target"]] - all_p[e["source"]]) * volume[e["id"]] / g
                    + elevation[e["target"]] - elevation[e["source"]])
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
        # Junctions without a pressure reference cannot absorb a net mass flow.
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
    return converged, iterations, message, flows, determined


def solve_network(case, states, guess=None, boundary_props=None):
    """Junction pressures, element mass flows and upwind fluid properties for given vessel states.

    Outer fixed point on the upwind element densities (exact after the flow
    directions settle when no junction mixes different fluids); inner Newton
    at fixed densities. Junctions not joined to a reference through flowing
    elements are reported as undetermined; one per island keeps its previous
    pressure as a gauge and the island's elements carry the flows its balances
    impose (a nonzero net flow there is reported as not converged).
    """
    fixed = fixed_nodes(case, states, boundary_props)
    elevation = {j["id"]: j["elevation_m"] for j in case["junctions"]}
    elevation.update({n: f["z"] for n, f in fixed.items()})
    previous = guess or {}
    start = math.fsum(f["p"] for f in fixed.values()) / len(fixed)
    pressures = {j["id"]: float(previous.get("pressures", {}).get(j["id"], start)) for j in case["junctions"]}
    blocked = set(previous.get("blocked", ()))
    blocked |= {e["id"] for e in case["elements"] if e["kind"] == "pump" and e["speed_fraction"] == 0}
    fallback = _zone_volume(case, fixed)
    flows = dict(previous.get("flows", {}))
    volume = {}
    for e in case["elements"]:
        guess_v = previous.get("volume", {}).get(e["id"])
        volume[e["id"]] = guess_v if guess_v else fallback[e["source"]][0]
    gamma = {}
    for e in case["elements"]:
        if is_compressible(e):
            if e["id"] in previous.get("gamma", {}):
                gamma[e["id"]] = previous["gamma"][e["id"]]
            else:
                node = e["source"] if e["source"] in fixed else e["target"]
                gamma[e["id"]] = _element_gamma(e, node, None, None, fixed) if node in fixed else None
    converged, iterations, message, density_iterations = False, 0, "", 0
    used_gamma = dict(gamma)
    determined = set()
    junction_props, stagnant = {}, set()
    for density_iterations in range(1, MAX_DENSITY_ITERATIONS + 1):
        used_gamma = dict(gamma)
        converged, count, message, flows, determined = _solve_fixed_density(
            case, fixed, elevation, pressures, dict(flows), blocked, volume, used_gamma)
        iterations += count
        if not converged:
            break
        junction_props, stagnant = _mixing(case, fixed, flows, fallback)
        donors = {e["id"]: _donor(e, flows[e["id"]], fixed, junction_props, fallback) for e in case["elements"]}
        new = {k: donor[1]["v"] for k, donor in donors.items()}
        change = max(abs(new[k] / volume[k] - 1.0) for k in new)
        volume = new
        if gamma:
            updated = {}
            for e in case["elements"]:
                if e["id"] in gamma:
                    node, props = donors[e["id"]]
                    updated[e["id"]] = _element_gamma(e, node, props, pressures.get(node), fixed)
            for k, value in updated.items():
                if (value is None) != (gamma[k] is None):
                    change = math.inf
                elif value is not None and abs(value / gamma[k] - 1.0) > GAMMA_RTOL:
                    change = math.inf
            gamma = updated
        if change <= DENSITY_RTOL:
            break
    else:
        converged, message = False, "Punto fijo de densidades de elemento sin convergencia"
    if converged and message == "":
        message = "convergió"
    all_p = {n: f["p"] for n, f in fixed.items()}
    all_p.update(pressures)
    balance = {j["id"]: 0.0 for j in case["junctions"]}
    for e in case["elements"]:
        for end, sign in (("source", -1.0), ("target", 1.0)):
            if e[end] in balance:
                balance[e[end]] += sign * flows.get(e["id"], 0.0)
    flow_values = {e["id"]: float(flows.get(e["id"], 0.0)) for e in case["elements"]}
    return {"converged": bool(converged), "iterations": iterations, "density_iterations": density_iterations,
            "message": message or "convergió", "fixed": fixed, "elevation_m": elevation,
            "junction_pressure_Pa": {j["id"]: float(pressures[j["id"]]) for j in case["junctions"]},
            "pressure_Pa": all_p, "flows_kg_s": flow_values, "element_specific_volume_m3_kg": volume,
            "junction_props": junction_props, "stagnant": stagnant, "fallback": fallback,
            "specific_heat_ratio": used_gamma,
            "max_junction_imbalance_kg_s": max((abs(v) for v in balance.values()), default=0.0),
            "flow_scale_kg_s": max([1e-300, *map(abs, flow_values.values())]),
            "undetermined": sorted({j["id"] for j in case["junctions"]} - determined),
            "_guess": {"pressures": dict(pressures), "flows": dict(flow_values), "volume": dict(volume),
                       "blocked": sorted(blocked), "gamma": dict(gamma)}}


def network_state(config):
    """Validated public snapshot of the initial algebraic solution."""
    c = validate_phase_network(config)
    result = solve_network(c, initial_states(c))
    return {"converged": result["converged"], "iterations": result["iterations"],
            "density_iterations": result["density_iterations"],
            "pressure_Pa": result["pressure_Pa"], "flows_kg_s": result["flows_kg_s"],
            "element_density_kg_m3": {k: 1.0 / v for k, v in result["element_specific_volume_m3_kg"].items()},
            "max_junction_imbalance_kg_s": result["max_junction_imbalance_kg_s"],
            "undetermined": result["undetermined"]}


# --------------------------------------------------------------- simulador

def _sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def _port_fluxes(case, hydraulics):
    """Every element's mass and enthalpy flux, from its upwind node, scattered once."""
    vessel_index = {}
    for i, vessel in enumerate(case["vessels"]):
        for port in PORTS:
            vessel_index[f"{vessel['id']}.{port}"] = i
    boundaries = {b["id"] for b in case["boundaries"]}
    rates = np.zeros((len(case["vessels"]), 2))
    external, absolute = np.zeros(2), np.zeros(2)
    junction_balance = {j["id"]: np.zeros(2) for j in case["junctions"]}
    ports = []
    for element in case["elements"]:
        w = hydraulics["flows_kg_s"][element["id"]]
        donor, props = _donor(element, w, hydraulics["fixed"], hydraulics["junction_props"], hydraulics["fallback"])
        receiver = element["target"] if donor == element["source"] else element["source"]
        mass = abs(w)
        flux = np.zeros(2) if mass == 0 else np.array([mass, mass * props["h"]])
        if not np.all(np.isfinite(flux)):
            raise FloatingPointError("Transporte por puerto fuera del rango numérico.")
        for node, sign in ((donor, -1.0), (receiver, 1.0)):
            if node in vessel_index:
                rates[vessel_index[node]] += sign * flux
            elif node in boundaries:
                external -= sign * flux
                absolute += np.abs(flux)
            else:
                junction_balance[node] += sign * flux
        ports.append((element, w, donor, props, flux))
    return rates, external, absolute, junction_balance, ports


def simulate_phase_network(config, *, cancel=None):
    """BDF/Radau run of the index-1 DAE with explicit vessel phase events and audits."""
    c = validate_phase_network(config)
    active = copy.deepcopy(c)
    sim = c["simulation"]
    g = c["gravity_m_s2"]
    vessels = c["vessels"]
    n = len(vessels)
    regimes = []
    rows0 = []
    for vessel in vessels:
        mass, energy, regime = pv.initial_inventory(vessel, vessel["initial"])
        regimes.append(regime)
        rows0.append([mass, energy])
    initial = np.array(rows0, dtype=float).reshape(-1)
    y = np.concatenate((initial, np.zeros(4)))
    total0 = initial.reshape((n, 2)).sum(axis=0)
    initial_scale = np.abs(initial.reshape((n, 2))).sum(axis=0)
    memo = {"boundary": {b["id"]: boundary_properties(b) for b in active["boundaries"]}}
    series, events, diagnostics, phase_log, initializations = [], [], [], [], []
    maximum_relative = np.zeros(2)
    audit = {"max_junction_imbalance_kg_s": 0.0, "peak_element_flow_kg_s": 0.0,
             "max_junction_imbalance_relative": 0.0, "max_algebraic_iterations": 0, "max_density_iterations": 0,
             "max_vapor_pressure_drop_ratio": 0.0, "max_pump_flow_over_envelope": 0.0,
             "min_junction_pressure_Pa": math.inf}
    compressible = [e["id"] for e in c["elements"] if is_compressible(e)]
    if compressible:
        audit.update({"compressible_valves": compressible, "max_compressible_pressure_ratio_over_choked": 0.0,
                      "choked_samples": 0})
    evaluations = 0
    status, reason, time_now = "ok", "completed", 0.0

    def states_of(vector):
        key = (np.asarray(vector[:2 * n], dtype=float).tobytes(), tuple(regimes))
        cache = memo.setdefault("states", {})
        if key in cache:
            return cache[key]
        out = []
        for i, vessel in enumerate(active["vessels"]):
            mass, energy = float(vector[2 * i]), float(vector[2 * i + 1])
            if not (mass > 0 and math.isfinite(energy)):
                raise FloatingPointError("Inventario no representable.")
            out.append(pv.vessel_state(vessel, mass, energy, regimes[i]))
        if len(cache) >= 64:
            cache.pop(next(iter(cache)))
        cache[key] = out
        return out

    def hydraulics_of(vector):
        """Algebraic solution memoised on the exact vessel inventories (see REDES_CON_PRESION.md)."""
        key = (np.asarray(vector[:2 * n], dtype=float).tobytes(), tuple(regimes))
        cache = memo.setdefault("hydraulics", {})
        if key in cache:
            return cache[key]
        result = solve_network(active, states_of(vector), memo.get("guess"), memo["boundary"])
        if not result["converged"]:
            raise FloatingPointError("Sistema algebraico sin convergencia: " + result["message"])
        if len(cache) >= 16:
            cache.pop(next(iter(cache)))
        cache[key] = result
        memo["guess"] = result["_guess"]
        return result

    def rates_of(vector):
        hydraulics = hydraulics_of(vector)
        rates, external, absolute, balance, ports = _port_fluxes(active, hydraulics)
        heat = np.array([vessel["heat_W"] for vessel in active["vessels"]])
        rates[:, 1] += heat
        external = external + np.array([0.0, heat.sum()])
        absolute = absolute + np.array([0.0, np.abs(heat).sum()])
        return rates, external, absolute, balance, ports, hydraulics

    def rhs(time, vector):
        nonlocal evaluations
        evaluations += 1
        if cancel is not None and cancel():
            raise _Cancelled()
        if evaluations > MAX_RHS_EVALUATIONS:
            raise _WorkLimit()
        rates, external, absolute, _, _, hydraulics = rates_of(vector)
        audit["max_algebraic_iterations"] = max(audit["max_algebraic_iterations"], hydraulics["iterations"])
        audit["max_density_iterations"] = max(audit["max_density_iterations"], hydraulics["density_iterations"])
        return np.concatenate((rates.reshape(-1), external, absolute))

    def record(time, vector):
        rates, external, _, balance, ports, hydraulics = rates_of(vector)
        states = states_of(vector)
        inventory = np.asarray(vector[:2 * n], dtype=float).reshape((n, 2))
        residual = inventory.sum(axis=0) - total0 - vector[2 * n:2 * n + 2]
        scale = np.maximum.reduce([initial_scale, np.abs(vector[2 * n + 2:2 * n + 4]), np.full(2, 1e-12)])
        maximum_relative[:] = np.maximum(maximum_relative, np.abs(residual) / scale)
        audit["max_junction_imbalance_kg_s"] = max(audit["max_junction_imbalance_kg_s"],
                                                   hydraulics["max_junction_imbalance_kg_s"])
        audit["peak_element_flow_kg_s"] = max([audit["peak_element_flow_kg_s"],
                                               *map(abs, hydraulics["flows_kg_s"].values())])
        if audit["peak_element_flow_kg_s"] > 0:
            audit["max_junction_imbalance_relative"] = (audit["max_junction_imbalance_kg_s"]
                                                        / audit["peak_element_flow_kg_s"])
        pressure = hydraulics["pressure_Pa"]
        row = {"time_s": float(time), "vessels": {}, "junctions": {}, "elements": {},
               "balance_residual": {"mass_kg": float(residual[0]), "energy_J": float(residual[1])},
               "algebraic": {"iterations": hydraulics["iterations"],
                             "density_iterations": hydraulics["density_iterations"],
                             "max_junction_imbalance_kg_s": hydraulics["max_junction_imbalance_kg_s"],
                             "undetermined": hydraulics["undetermined"]}}
        for i, (vessel, state) in enumerate(zip(active["vessels"], states)):
            top, bottom = hydraulics["fixed"][vessel["id"] + ".top"], hydraulics["fixed"][vessel["id"] + ".bottom"]
            row["vessels"][vessel["id"]] = {
                "regime": state["regime"], "pressure_Pa": float(state["p_Pa"]), "temperature_K": float(state["T_K"]),
                "quality": None if state["x"] is None else float(state["x"]),
                "mass_kg": float(inventory[i, 0]), "internal_energy_J": float(inventory[i, 1]),
                "vapor_mass_kg": float(state["vapor_mass_kg"]), "liquid_mass_kg": float(state["liquid_mass_kg"]),
                "liquid_volume_m3": float(state["liquid_volume_m3"]),
                "level_m": float(state["liquid_volume_m3"] / vessel["level_area_m2"]),
                "top_port_pressure_Pa": float(top["p"]), "bottom_port_pressure_Pa": float(bottom["p"]),
                "top_density_kg_m3": float(1.0 / top["v"]), "bottom_density_kg_m3": float(1.0 / bottom["v"]),
                "net_mass_flow_kg_s": float(rates[i, 0]), "net_energy_rate_W": float(rates[i, 1]),
                "heat_W": float(vessel["heat_W"])}
        for j, p in hydraulics["junction_pressure_Pa"].items():
            undetermined = j in hydraulics["undetermined"]
            props = hydraulics["junction_props"].get(j)
            stagnant = j in hydraulics["stagnant"]
            if not undetermined:
                audit["min_junction_pressure_Pa"] = min(audit["min_junction_pressure_Pa"], p)
            row["junctions"][j] = {
                "pressure_Pa": None if undetermined else float(p),
                "enthalpy_J_kg": None if stagnant or props is None else float(props["h"]),
                "density_kg_m3": None if stagnant or props is None else float(1.0 / props["v"]),
                "mass_imbalance_kg_s": float(balance[j][0])}
        for element, w, donor, props, flux in ports:
            density = 1.0 / props["v"]
            drop = pressure[element["source"]] - pressure[element["target"]]
            phase = (hydraulics["fixed"][donor]["phase"] if donor in hydraulics["fixed"]
                     else _junction_phase(active, donor, hydraulics))
            item = {"kind": element["kind"], "source": element["source"], "target": element["target"],
                    "mass_flow_kg_s": float(w), "volumetric_flow_m3_s": float(w / density),
                    "density_kg_m3": float(density), "donor": donor, "donor_phase": phase,
                    "pressure_drop_Pa": float(drop),
                    "energy_flow_W": float(math.copysign(flux[1], w) if w else 0.0)}
            gamma = hydraulics["specific_heat_ratio"].get(element["id"])
            if is_compressible(element):
                item.update(_compressible_record(element, gamma, pressure, hydraulics["elevation_m"], density, g,
                                                 hydraulics["fixed"].get(donor)))
                if item["choked"] is not None:
                    audit["max_compressible_pressure_ratio_over_choked"] = max(
                        audit["max_compressible_pressure_ratio_over_choked"], item["pressure_ratio_x"]
                        / item["choked_pressure_ratio_x"])
                    audit["choked_samples"] += int(item["choked"] and w != 0)
            elif phase == "vapor" and w != 0 and element["kind"] != "flow_source":
                ratio = abs(drop) / pressure[donor]
                audit["max_vapor_pressure_drop_ratio"] = max(audit["max_vapor_pressure_drop_ratio"], ratio)
            if element["kind"] == "pump":
                lift = (pressure[element["target"]] - pressure[element["source"]]) / (density * g) + (
                    hydraulics["elevation_m"][element["target"]] - hydraulics["elevation_m"][element["source"]])
                envelope = element["max_flow_m3_s"] * element["speed_fraction"]
                q = w / density
                ratio = q / envelope if envelope > 0 else (math.inf if q > 0 else 0.0)
                audit["max_pump_flow_over_envelope"] = max(audit["max_pump_flow_over_envelope"], ratio)
                item.update({"pump_head_m": float(lift), "hydraulic_power_W": float(w * g * max(lift, 0.0)),
                             "within_curve_envelope": bool(ratio <= 1 + 1e-12), "check_valve_closed": bool(w == 0)})
            row["elements"][element["id"]] = item
        if series and time == series[-1]["time_s"]:
            series[-1] = row
        else:
            series.append(row)
        return hydraulics

    def make_events():
        functions, names = [], []
        for i, vessel in enumerate(active["vessels"]):
            def safe(function, fallback, index=i):
                def wrapped(time, vector):
                    try:
                        return function(states_of(vector)[index], vector)
                    except FloatingPointError:
                        return fallback
                return wrapped

            for name, target in pv._PHASE_EVENTS[regimes[i]]:
                f = safe(lambda state, vector, name=name: pv._phase_margin(name, state), 1.0)
                f.terminal, f.direction = True, -1
                functions.append(f)
                names.append(("phase", i, name, target))
            for label, sign, key in (("minimum_pressure", 1, "min_pressure_Pa"),
                                     ("maximum_pressure", -1, "max_pressure_Pa")):
                f = safe(lambda state, vector, sign=sign, key=key, vessel=vessel:
                         sign * (state["p_Pa"] - vessel[key]) / vessel[key], -1.0)
                f.terminal, f.direction = True, -1
                functions.append(f)
                names.append(("limit", i, label, None))
            if regimes[i] == "two_phase":
                for label, sign, key in (("minimum_liquid_volume", 1, "min_liquid_volume_m3"),
                                         ("maximum_liquid_volume", -1, "max_liquid_volume_m3")):
                    if vessel[key] in (0.0, vessel["volume_m3"]):
                        continue
                    f = safe(lambda state, vector, sign=sign, key=key, vessel=vessel:
                             sign * (state["liquid_volume_m3"] - vessel[key]) / vessel["volume_m3"], -1.0)
                    f.terminal, f.direction = True, -1
                    functions.append(f)
                    names.append(("limit", i, label, None))
            limit_T = pv.T_SAT_MAX_K if regimes[i] != "vapor" else pv.T_VAPOR_MAX_K
            f = safe(lambda state, vector, limit_T=limit_T: (limit_T - 1e-6 - state["T_K"]) / limit_T, -1.0)
            f.terminal, f.direction = True, -1
            functions.append(f)
            names.append(("limit", i, "if97_domain_temperature", None))
        if active["junctions"]:
            def junction_event(time, vector):
                try:
                    hydraulics = hydraulics_of(vector)
                except FloatingPointError:
                    return 1.0
                values = [p for j, p in hydraulics["junction_pressure_Pa"].items()
                          if j not in hydraulics["undetermined"]]
                bound = sim["min_junction_pressure_Pa"]
                return (min(values) - bound) / bound if values else 1.0
            junction_event.terminal, junction_event.direction = True, -1
            functions.append(junction_event)
            names.append(("limit", None, "junction.minimum_pressure", None))
        return functions, names

    def initialise(time, label):
        memo.pop("hydraulics", None)  # las entradas cambiaron: no reusar una solución previa al evento
        memo.pop("states", None)
        hydraulics = hydraulics_of(y)
        initializations.append({"time_s": float(time), "trigger": label, "converged": hydraulics["converged"],
                                "iterations": hydraulics["iterations"],
                                "density_iterations": hydraulics["density_iterations"],
                                "max_junction_imbalance_kg_s": hydraulics["max_junction_imbalance_kg_s"],
                                "undetermined": hydraulics["undetermined"]})

    duration = sim["duration_s"]
    output_times = [*np.arange(0, duration, sim["output_interval_s"]), duration]
    output_index = 1
    changes = {event["time_s"]: event["changes"] for event in c["events"]}
    atol = [sim["atol_kg"], sim["atol_J"]] * n + [sim["atol_kg"], sim["atol_J"]] * 2
    initialise(0.0, "initial")
    record(0.0, y)
    stops = sorted({duration, *changes})
    stop_index = 0
    while stop_index < len(stops):
        end = stops[stop_index]
        if cancel is not None and cancel():
            status, reason = "cancelled", "user_cancelled"
            break
        functions, names = make_events()
        try:
            solution = solve_ivp(rhs, (0.0, end - time_now), y, method=sim["method"], rtol=sim["rtol"], atol=atol,
                                 max_step=sim["max_step_s"], events=functions, dense_output=True)
            if not solution.success:
                status, reason = "error", "integration_failed"
                diagnostics.append(str(solution.message))
                break
            accepted_time = end if solution.status == 0 else time_now + float(solution.t[-1])
            accepted_state = solution.y[:, -1]
            if not np.all(np.isfinite(accepted_state)):
                raise FloatingPointError("Estado final no finito.")
            while output_index < len(output_times) and output_times[output_index] < accepted_time:
                sample = float(output_times[output_index])
                record(sample, solution.sol(sample - time_now))
                output_index += 1
            if output_index < len(output_times) and output_times[output_index] == accepted_time:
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
            hit = next(i for i, hits in enumerate(solution.t_events) if len(hits))
            kind, index, name, target = names[hit]
            label = name if index is None else f"{active['vessels'][index]['id']}.{name}"
            if kind == "limit":
                status, reason = "limit", label
                events.append({"time_s": time_now, "kind": "terminal_limit", "reason": label})
                diagnostics.append(f"Parada terminal: {label} alcanzado en t = {time_now:.9g} s.")
                break
            before = regimes[index]
            regimes[index] = target
            try:
                after = states_of(y)[index]
                initialise(time_now, "phase_change")
            except FloatingPointError as exc:
                status, reason = "error", "phase_change_failed"
                diagnostics.append(f"Cambio de fase {label} sin estado consistente: {exc}")
                break
            phase_log.append({"time_s": time_now, "vessel": active["vessels"][index]["id"], "event": name,
                              "from": before, "to": target, "pressure_Pa": float(after["p_Pa"]),
                              "temperature_K": float(after["T_K"])})
            events.append({"time_s": time_now, "kind": "phase_change", "vessel": active["vessels"][index]["id"],
                           "event": name, "from": before, "to": target})
            record(time_now, y)
            if len(phase_log) > MAX_PHASE_CHANGES:
                status, reason = "error", "phase_chattering"
                diagnostics.append("Demasiados cambios de fase: posible oscilación en una frontera.")
                break
            continue
        if end in changes:
            _apply_changes(active, changes[end])
            memo["boundary"] = {b["id"]: boundary_properties(b) for b in active["boundaries"]}
            events.append({"time_s": end, "kind": "input_change", "changes": copy.deepcopy(changes[end])})
            try:
                initialise(end, "event")
                record(end, y)
            except (FloatingPointError, ValueError) as exc:
                status, reason = "error", "inconsistent_initialization"
                diagnostics.append(str(exc))
                break
        stop_index += 1
    if max(maximum_relative) > max(100 * sim["rtol"], 1e-7):
        diagnostics.append("Residuos integrados de conservación fuera de tolerancia.")
        if status == "ok":
            status, reason = "error", "balance_audit_failed"
    if audit["max_pump_flow_over_envelope"] > 1 + 1e-12:
        diagnostics.append("Una bomba operó fuera de su envolvente de curva declarada; punto extrapolado.")
        if status == "ok":
            status, reason = "error", "pump_curve_envelope_exceeded"
    if audit["max_vapor_pressure_drop_ratio"] > VAPOR_DROP_NOTE:
        diagnostics.append(f"Caída de presión relativa del vapor hasta {audit['max_vapor_pressure_drop_ratio']:.3g} "
                           f"(> {VAPOR_DROP_NOTE}, umbral propio): la ley incompresible con la densidad aguas arriba "
                           "es dudosa ahí (sin factor de expansión ni flujo crítico).")
    assumptions = list(ASSUMPTIONS)
    if compressible:
        assumptions[3] = COMPRESSIBLE_ASSUMPTION
    if not math.isfinite(audit["min_junction_pressure_Pa"]):
        audit["min_junction_pressure_Pa"] = None
    result = {
        "schema_version": SCHEMA_VERSION, "configuration": c,
        "summary": {"success": status == "ok", "status": status, "stop_reason": reason,
                    "final_time_s": series[-1]["time_s"], "requested_duration_s": duration,
                    "final_regimes": {v["id"]: r for v, r in zip(vessels, regimes)},
                    "phase_changes": len(phase_log), "samples": len(series), "rhs_evaluations": evaluations},
        "metadata": {"model_version": MODEL_VERSION, "config_sha256": _sha(c), "provenance": c["provenance"],
                     "simulation_data_kind": "synthetic", "validation_state": "unvalidated_against_plant",
                     "time_convention": "right_continuous", "properties": "IAPWS-IF97 (steam_tables.py)",
                     "vessel_model": f"{pv.SCHEMA_VERSION} {pv.MODEL_VERSION}", "solver": sim["method"],
                     "dae": "semi-explicit index 1, reduced by nested Newton solve of junction pressures",
                     "numpy_version": np.__version__, "scipy_version": scipy.__version__},
        "specification": specification_report(c, validated=True),
        "assumptions": assumptions,
        "audit": {"max_relative_residual": dict(zip(("mass", "energy"), map(float, maximum_relative))),
                  **audit, "phase_changes": phase_log, "initializations": initializations,
                  "scope": "all vessels (water and metal); ports at pressure boundaries; heat",
                  "evaluated_at": "reported_samples_and_segment_endpoints"},
        "events": events, "diagnostics": diagnostics, "series": series,
    }
    json.dumps(result, allow_nan=False)
    return result


def _compressible_record(element, gamma, pressure, elevation, density, gravity, fixed_donor):
    """Reported IEC terms of a compressible valve at one sample (None while closed or not vapour)."""
    out = {"compressible": True, "xT": element["xT"], "specific_heat_ratio": gamma,
           "specific_heat_ratio_source": "declarado" if "specific_heat_ratio" in element else "IF97 cp/cv",
           "isentropic_exponent_if97": None, "pressure_ratio_x": None, "choked_pressure_ratio_x": None,
           "expansion_factor_Y": None, "choked": None}
    if gamma is None or element["opening"] == 0:
        return out
    a, b = element["source"], element["target"]
    drop = pressure[a] - pressure[b] + density * gravity * (elevation[a] - elevation[b])
    upstream = pressure[a] if drop >= 0 else pressure[b]
    terms = expansion_terms(abs(drop) / upstream, gamma, element["xT"])
    if fixed_donor is not None and fixed_donor["phase"] == "vapor":
        out["isentropic_exponent_if97"] = float(vapor_specific_heat_ratio(fixed_donor["p"], fixed_donor["T"])[1])
    out.update({"specific_heat_ratio": float(gamma), "pressure_ratio_x": float(terms["x"]),
                "choked_pressure_ratio_x": float(terms["x_choked"]), "expansion_factor_Y": float(terms["Y"]),
                "choked": terms["choked"]})
    return out


def _junction_phase(case, junction, hydraulics):
    phase = _static_phase(case)
    for zone in _islands(case, lambda e: True):
        if junction in zone:
            labels = {hydraulics["fixed"][n]["phase"] for n in zone if n in hydraulics["fixed"]}
            return labels.pop() if len(labels) == 1 else None
    return phase.get(junction)
