"""dynamic-network/v3 cases (two fluids) and independent problem-specific references.

The references here derive capacities and conductances again from geometry and
properties. They do not import the network assembler, its RHS, the exchanger
coefficient builder or the exchanger reference matrix. All trajectories are
theoretical/synthetic, never plant measurements.

Fluid properties are "valores propios ilustrativos": constant Cp/rho of the
order of liquid water and of a mineral thermal oil, chosen for verification.
They are not data of any product and are not taken from a cited table.
"""
from __future__ import annotations

import copy
import math

import numpy as np
from scipy.linalg import expm

from dynamic_heat_exchanger import default_case
from dynamic_network_components import component_from_case

FLUIDS = {
    "agua": {"cp_J_kg_K": 4180.0, "density_kg_m3": 998.0},
    "aceite": {"cp_J_kg_K": 2100.0, "density_kg_m3": 870.0},
}
PROPERTY_NOTE = ("Propiedades constantes de agua y aceite termico: valores propios ilustrativos del orden "
                 "de esos liquidos, sin fuente tabulada; no describen un producto comercial.")


def _node(identifier, fluid, mass, temperature, tracer=0.0):
    return {"id": identifier, "fluid": fluid, "initial_mass_kg": mass, "min_mass_kg": mass/2,
            "max_mass_kg": mass*3, "initial_temperature_K": temperature,
            "initial_tracer_mass_fraction": tracer, "inventory_mode": "fixed",
            "heat_power_W": 0.0, "ua_ambient_W_K": 0.0}


def _edge(identifier, source, target, flow):
    return {"id": identifier, "source": source, "target": target, "mass_flow_kg_s": flow}


def _exchanger(identifier, cells, hot="aceite", cold="agua", *, initial=(300., 300., 300.), hot_tracer=0.):
    hx = default_case()
    hx["cells"] = cells
    hx["hot_fluid"] = copy.deepcopy(FLUIDS[hot])
    hx["cold_fluid"] = copy.deepcopy(FLUIDS[cold])
    hx["initial"].update(hot_temperature_K=initial[0], cold_temperature_K=initial[1], wall_temperature_K=initial[2])
    hx["simulation"].update(max_temperature_K=400.)
    component = component_from_case(identifier, hx, hot_tracer=hot_tracer)
    component["fluid"] = {"hot": hot, "cold": cold}
    return component


def _base(identifier, title):
    return {"schema_version": "dynamic-network/v3", "case_id": identifier, "title": title,
            "provenance": {"classification": "analytical_limit",
                           "source": "Balances propios de volumenes finitos; referencia independiente en dynamic_network_multifluid_examples.py.",
                           "notes": "Caso sintetico de verificacion con dos fluidos. " + PROPERTY_NOTE},
            "fluids": copy.deepcopy(FLUIDS), "nodes": [], "sources": [], "edges": [], "heat_links": [],
            "heat_exchangers": [], "ambient_temperature_K": 300.0,
            "simulation": {"duration_s": 300.0, "output_interval_s": 5.0, "max_step_s": 5.0,
                           "rtol": 1e-8, "atol": 1e-9, "method": "BDF",
                           "min_temperature_K": 275.0, "max_temperature_K": 400.0},
            "events": []}


def example_cases():
    ring = _base("oil-water-recirculation", "Aceite termico y agua en circuitos separados por un intercambiador")
    ring["nodes"] = [_node("OilTank", "aceite", 20., 360., 1.), _node("WaterTank", "agua", 30., 290.)]
    ring["heat_exchangers"] = [_exchanger("HX1", 6, initial=(360., 290., 320.), hot_tracer=1.)]
    ring["edges"] = [_edge("oil_supply", "OilTank", "HX1.hot_in", .3), _edge("oil_return", "HX1.hot_out", "OilTank", .3),
                     _edge("water_supply", "WaterTank", "HX1.cold_in", .2), _edge("water_return", "HX1.cold_out", "WaterTank", .2)]
    # A tank-to-tank contact crossing fluids: heat only, no mass or tracer.
    ring["heat_links"] = [{"id": "tank_contact", "first": "OilTank", "second": "WaterTank", "ua_W_K": 20.}]
    every = ("oil_supply", "oil_return", "water_supply", "water_return")
    ring["events"] = [
        {"time_s": 40., "changes": {"edges": {e: {"mass_flow_kg_s": 0.} for e in every}}},
        {"time_s": 70., "changes": {"edges": {e: {"mass_flow_kg_s": (.3 if e.startswith("oil") else .2)} for e in every}}},
        {"time_s": 150., "changes": {"edges": {"water_supply": {"mass_flow_kg_s": .1}, "water_return": {"mass_flow_kg_s": .1}}}},
    ]

    feed = _base("oil-water-feed", "Aceite y agua alimentados a un intercambiador en contracorriente")
    feed["heat_exchangers"] = [_exchanger("HX1", 8)]
    feed["sources"] = [{"id": "OilFeed", "fluid": "aceite", "temperature_K": 380., "tracer_mass_fraction": 1.},
                       {"id": "WaterFeed", "fluid": "agua", "temperature_K": 300., "tracer_mass_fraction": 0.}]
    feed["edges"] = [_edge("oil_in", "OilFeed", "HX1.hot_in", .3), _edge("oil_out", "HX1.hot_out", None, .3),
                     _edge("water_in", "WaterFeed", "HX1.cold_in", .2), _edge("water_out", "HX1.cold_out", None, .2)]
    feed["simulation"].update(duration_s=400., output_interval_s=10., max_step_s=10.)
    return {"oil_water_recirculation.json": ring, "oil_water_feed.json": feed}


def as_single_fluid_v3(case, fluid_id="liquido"):
    """Rewrite a v1/v2 case as v3 with one declared fluid; no other change."""
    v3 = copy.deepcopy(case)
    v3["schema_version"] = "dynamic-network/v3"
    v3["fluids"] = {fluid_id: v3.pop("fluid")}
    for section in ("nodes", "sources"):
        for item in v3[section]:
            item["fluid"] = fluid_id
    v3.setdefault("heat_exchangers", [])
    for hx in v3["heat_exchangers"]:
        hx["fluid"] = {"hot": fluid_id, "cold": fluid_id}
    return v3


def _exchanger_terms(unit):
    """Cell capacities and side-to-wall conductances, derived from geometry here."""
    g, w, h, n = unit["geometry"], unit["wall"], unit["heat_transfer"], unit["cells"]
    mean_area = .5*(g["hot_heat_area_m2"]+g["cold_heat_area_m2"])
    capacity = {side: unit[side+"_fluid"]["density_kg_m3"]*g[side+"_cross_area_m2"]*g["length_m"]
                * unit[side+"_fluid"]["cp_J_kg_K"]/n for side in ("hot", "cold")}
    capacity["wall"] = w["density_kg_m3"]*mean_area*w["thickness_m"]*w["cp_J_kg_K"]/n
    conductance = {}
    for side in ("hot", "cold"):
        film = h[side+"_h_W_m2_K"]*g[side+"_heat_area_m2"]
        half_wall_resistance = w["thickness_m"]/(2*w["conductivity_W_m_K"]*mean_area)
        conductance[side] = 0. if film == 0 else 1./(1./film+half_wall_resistance)/n
    return capacity, conductance


def recirculation_reference(case, times):
    """Matrix exponential for two tanks of different fluids, one exchanger and a tank contact.

    State: [T_hot_tank, T_cold_tank, hot cells, cold cells, wall cells] (K).
    Fixed inventories make the temperature system linear and piecewise
    constant between events, so expm is exact up to round-off.
    """
    unit = case["heat_exchangers"][0]
    n = unit["cells"]
    counter = unit["flow_arrangement"] == "counter_current"
    fluids = case["fluids"]
    tanks = {node["id"]: node for node in case["nodes"]}
    hot_tank = next(e["source"] for e in case["edges"] if e["target"] == unit["id"]+".hot_in")
    cold_tank = next(e["source"] for e in case["edges"] if e["target"] == unit["id"]+".cold_in")
    tank_capacity = [tanks[t]["initial_mass_kg"]*fluids[tanks[t]["fluid"]]["cp_J_kg_K"] for t in (hot_tank, cold_tank)]
    cp = {side: fluids[unit["fluid"][side]]["cp_J_kg_K"] for side in ("hot", "cold")}
    capacity, conductance = _exchanger_terms(unit)
    contact = math.fsum(link["ua_W_K"] for link in case["heat_links"]
                        if {link["first"], link["second"]} == {hot_tank, cold_tank})
    flow = {edge["id"]: edge["mass_flow_kg_s"] for edge in case["edges"]}
    supply = {"hot": next(e["id"] for e in case["edges"] if e["target"] == unit["id"]+".hot_in"),
              "cold": next(e["id"] for e in case["edges"] if e["target"] == unit["id"]+".cold_in")}
    H, C, W = 2, 2+n, 2+2*n

    def matrix():
        a = np.zeros((2+3*n, 2+3*n))
        fh, fc = flow[supply["hot"]]*cp["hot"], flow[supply["cold"]]*cp["cold"]
        cold_order = list(range(n-1, -1, -1)) if counter else list(range(n))
        for side, base, capacity_flow, order, tank in (("hot", H, fh, list(range(n)), 0),
                                                        ("cold", C, fc, cold_order, 1)):
            for k, i in enumerate(order):
                upstream = tank if k == 0 else base+order[k-1]
                a[base+i, upstream] += capacity_flow/capacity[side]
                a[base+i, base+i] -= capacity_flow/capacity[side]
                a[base+i, base+i] -= conductance[side]/capacity[side]
                a[base+i, W+i] += conductance[side]/capacity[side]
                a[W+i, base+i] += conductance[side]/capacity["wall"]
                a[W+i, W+i] -= conductance[side]/capacity["wall"]
            outlet = base+order[-1]
            a[tank, outlet] += capacity_flow/tank_capacity[tank]
            a[tank, tank] -= capacity_flow/tank_capacity[tank]
        a[0, 0] -= contact/tank_capacity[0]
        a[0, 1] += contact/tank_capacity[0]
        a[1, 1] -= contact/tank_capacity[1]
        a[1, 0] += contact/tank_capacity[1]
        return a

    state = np.r_[tanks[hot_tank]["initial_temperature_K"], tanks[cold_tank]["initial_temperature_K"],
                  *[np.broadcast_to(np.asarray(unit["initial"][s+"_temperature_K"], float), (n,))
                    for s in ("hot", "cold", "wall")]]
    events = iter(case["events"])
    event, now, a, cache, results = next(events, None), 0., matrix(), {}, []

    def advance(target):
        nonlocal state, now
        dt = target-now
        if dt > 0:
            if dt not in cache: cache[dt] = expm(a*dt)
            state, now = cache[dt]@state, target

    for time in times:
        while event is not None and event["time_s"] <= time:
            advance(event["time_s"])
            for eid, values in event["changes"].get("edges", {}).items():
                flow[eid] = values["mass_flow_kg_s"]
            a, cache = matrix(), {}
            event = next(events, None)
        advance(float(time))
        results.append(state.copy())
    return np.asarray(results)


def effectiveness_ntu(case):
    """Continuum steady outlets for the fed exchanger, including wall resistance."""
    unit = case["heat_exchangers"][0]
    g, w, h = unit["geometry"], unit["wall"], unit["heat_transfer"]
    fluids, sources = case["fluids"], {s["id"]: s for s in case["sources"]}
    side_edge = {side: next(e for e in case["edges"] if e["target"] == unit["id"]+"."+side+"_in") for side in ("hot", "cold")}
    capacity_flow = {side: side_edge[side]["mass_flow_kg_s"]*fluids[unit["fluid"][side]]["cp_J_kg_K"] for side in ("hot", "cold")}
    inlet = {side: sources[side_edge[side]["source"]]["temperature_K"] for side in ("hot", "cold")}
    mean_area = .5*(g["hot_heat_area_m2"]+g["cold_heat_area_m2"])
    ua = 1./(1./(h["hot_h_W_m2_K"]*g["hot_heat_area_m2"]) + 1./(h["cold_h_W_m2_K"]*g["cold_heat_area_m2"])
             + w["thickness_m"]/(w["conductivity_W_m_K"]*mean_area))
    c_min, c_max = min(capacity_flow.values()), max(capacity_flow.values())
    ratio, ntu = c_min/c_max, ua/c_min
    if unit["flow_arrangement"] == "co_current":
        effectiveness = -math.expm1(-ntu*(1+ratio))/(1+ratio)
    else:
        factor = math.exp(-ntu*(1-ratio))
        effectiveness = (1-factor)/(1-ratio*factor)
    heat = effectiveness*c_min*(inlet["hot"]-inlet["cold"])
    return {"hot_outlet_temperature_K": inlet["hot"]-heat/capacity_flow["hot"],
            "cold_outlet_temperature_K": inlet["cold"]+heat/capacity_flow["cold"],
            "heat_W": heat, "effectiveness": effectiveness, "NTU": ntu, "capacity_ratio": ratio, "UA_W_K": ua}


def standalone_equivalent(case):
    """dynamic-heat-exchanger/v1 input with the same equipment, boundaries and schedule as a fed v3 case."""
    unit = case["heat_exchangers"][0]
    sources = {s["id"]: s for s in case["sources"]}
    supply = {side: next(e for e in case["edges"] if e["target"] == unit["id"]+"."+side+"_in") for side in ("hot", "cold")}
    hx = default_case()
    hx.update({k: copy.deepcopy(unit[k]) for k in ("cells", "flow_arrangement", "geometry", "hot_fluid",
                                                   "cold_fluid", "wall", "heat_transfer", "initial")})
    hx["simulation"] = copy.deepcopy(case["simulation"])
    hx["inputs"] = {side+"_"+key: value for side in ("hot", "cold") for key, value in
                    (("flow_kg_s", supply[side]["mass_flow_kg_s"]),
                     ("inlet_temperature_K", sources[supply[side]["source"]]["temperature_K"]))}
    hx["events"] = []
    for event in case["events"]:
        changes = {}
        for side in ("hot", "cold"):
            edge = event["changes"].get("edges", {}).get(supply[side]["id"], {})
            if "mass_flow_kg_s" in edge: changes[side+"_flow_kg_s"] = edge["mass_flow_kg_s"]
            source = event["changes"].get("sources", {}).get(supply[side]["source"], {})
            if "temperature_K" in source: changes[side+"_inlet_temperature_K"] = source["temperature_K"]
        if changes: hx["events"].append({"time_s": event["time_s"], "changes": changes})
    return hx
