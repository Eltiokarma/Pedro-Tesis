"""Reproducible pressure-network cases and independent references.

References here never import the production solver (no nodal Newton, no
right-hand side, no integrator): they use closed forms of the drain and
equalisation laws, quadrature, a loop-based Hardy Cross iteration, Kron
reduction with matrix exponentials and an analytic linearisation written
from scratch. ``dynamic_hydraulics.solve_circuit`` (an existing, separately
tested module) is used as an external algebraic reference for the pump.
Every generated trajectory is theoretical/synthetic, never a plant measurement.
"""
from __future__ import annotations

import copy
import math

import numpy as np
from scipy.integrate import quad
from scipy.linalg import expm
from scipy.optimize import brentq

SCHEMA_VERSION = "dynamic-pressure-network/v1"
WATER = {"cp_J_kg_K": 4180.0, "density_kg_m3": 1000.0}
P_ATM = 101325.0
G = 9.81


def _simulation(duration, interval, max_step, rtol, atol, method="BDF"):
    return {"duration_s": duration, "output_interval_s": interval, "max_step_s": max_step, "rtol": rtol,
            "atol": atol, "method": method, "min_temperature_K": 273.16, "max_temperature_K": 373.0,
            "min_pressure_Pa": 5000.0}


def _base(case_id, title, classification, source, notes, gravity=G):
    return {"schema_version": SCHEMA_VERSION, "case_id": case_id, "title": title,
            "provenance": {"classification": classification, "source": source, "notes": notes},
            "fluid": dict(WATER), "gravity_m_s2": gravity, "tanks": [], "junctions": [], "boundaries": [],
            "elements": [], "simulation": None, "events": []}


def _fixed(pressure):
    return {"kind": "fixed_pressure", "pressure_Pa": pressure}


def _closed(pressure, volume, exponent=1.0):
    return {"kind": "closed_gas", "initial_pressure_Pa": pressure, "total_volume_m3": volume,
            "polytropic_exponent": exponent}


def _tank(identifier, area, elevation, level, minimum, maximum, gas, temperature=293.15, tracer=0.0):
    return {"id": identifier, "area_m2": area, "bottom_elevation_m": elevation, "initial_level_m": level,
            "min_level_m": minimum, "max_level_m": maximum, "initial_temperature_K": temperature,
            "initial_tracer_mass_fraction": tracer, "gas": gas}


def _junction(identifier, elevation):
    return {"id": identifier, "elevation_m": elevation}


def _boundary(identifier, elevation, pressure=P_ATM, temperature=293.15, tracer=0.0):
    return {"id": identifier, "elevation_m": elevation, "pressure_Pa": pressure, "temperature_K": temperature,
            "tracer_mass_fraction": tracer}


def _pipe(identifier, source, target, k=0.0, r=0.0, n=2.0):
    return {"id": identifier, "kind": "pipe", "source": source, "target": target,
            "quadratic_coefficient_s2_m5": k, "linear_coefficient_s_m2": r, "exponent": n}


def _valve(identifier, source, target, kv, opening):
    return {"id": identifier, "kind": "valve", "source": source, "target": target, "kv_m3_h": kv,
            "opening": opening}


def _pump(identifier, source, target, h0, kp, speed, max_flow):
    return {"id": identifier, "kind": "pump", "source": source, "target": target, "shutoff_head_m": h0,
            "curve_coefficient_s2_m5": kp, "speed_fraction": speed, "max_flow_m3_s": max_flow}


def _flow(identifier, source, target, q):
    return {"id": identifier, "kind": "flow_source", "source": source, "target": target, "volumetric_flow_m3_s": q}


def valve_resistance(kv, opening, gravity):
    """Independent restatement of the Kv convention: dH = (1e5/(1000 g)) (3600/Kv)^2 q^2 / opening^2."""
    return (1e5 / (1000.0 * gravity)) * (3600.0 / kv) ** 2 / opening ** 2


# ------------------------------------------------------------------- casos

def pressurized_drain_case():
    case = _base("pressurized-tank-drain", "Vaciado de un tanque presurizado por tubería, unión y válvula",
                 "analytical_limit",
                 "Ley dH = k q^2 + r q en serie con presión de gas regulada; solución cerrada t(q).",
                 "Caso límite propio: tanque de 2 m2 con gas regulado a 3 bar(a), tubería k = 2e4 s2/m5 y "
                 "r = 500 s/m2 hasta una unión a -1 m y válvula Kv 40 al 50 % hacia la atmósfera a -2 m. "
                 "La parada por nivel mínimo (0,3 m) se compara con el tiempo analítico.")
    case["tanks"] = [_tank("Vessel", 2.0, 0.0, 3.0, 0.3, 4.0, _fixed(3.0e5))]
    case["junctions"] = [_junction("J", -1.0)]
    case["boundaries"] = [_boundary("Atm", -2.0)]
    case["elements"] = [_pipe("line", "Vessel", "J", k=2.0e4, r=500.0), _valve("FV", "J", "Atm", 40.0, 0.5)]
    case["simulation"] = _simulation(2000.0, 10.0, 10.0, 1e-10, 1e-10)
    return case


def closed_gas_drain_case():
    case = _base("closed-gas-drain", "Vaciado de un recipiente con colchón de gas cerrado isotérmico",
                 "analytical_limit", "Cuadratura t(h) = int A/q(h) dh con p V = cte; independiente del integrador.",
                 "Caso límite propio: recipiente de 1 m2 y 5 m3 con 3 m de líquido y gas a 4 bar(a); el gas se "
                 "expande al bajar el nivel; descarga por una tubería k = 5e5 s2/m5 a la atmósfera.")
    case["tanks"] = [_tank("Accumulator", 1.0, 0.0, 3.0, 0.5, 4.5, _closed(4.0e5, 5.0, 1.0))]
    case["boundaries"] = [_boundary("Atm", 0.0)]
    case["elements"] = [_pipe("line", "Accumulator", "Atm", k=5.0e5)]
    case["simulation"] = _simulation(1500.0, 10.0, 10.0, 1e-10, 1e-10)
    return case


def two_tanks_case():
    case = _base("two-tanks-pipe", "Dos tanques unidos por dos tramos de tubería y una unión",
                 "analytical_limit", "Igualación de cargas con dH = k q^2 + r q; solución cerrada t(q).",
                 "Caso límite propio: tanque presurizado (1,2 bar(a), 1,5 m2) y tanque atmosférico elevado "
                 "(0,8 m2, fondo a 3 m) unidos por tramos k = 1e4 y 2e4 s2/m5, r = 200 y 300 s/m2.")
    case["tanks"] = [_tank("Low", 1.5, 0.0, 4.0, 0.2, 6.0, _fixed(1.2e5)),
                     _tank("High", 0.8, 3.0, 1.0, 0.2, 4.0, _fixed(P_ATM), temperature=333.15, tracer=1.0)]
    case["junctions"] = [_junction("Mid", 0.5)]
    case["elements"] = [_pipe("leg1", "Low", "Mid", k=1.0e4, r=200.0), _pipe("leg2", "Mid", "High", k=2.0e4, r=300.0)]
    case["simulation"] = _simulation(1500.0, 10.0, 10.0, 1e-10, 1e-10)
    return case


LOOP_PIPES = (("R1", "A", 150.0), ("A", "B", 400.0), ("A", "C", 600.0), ("B", "D", 500.0),
              ("C", "D", 300.0), ("C", "E", 700.0), ("D", "E", 450.0), ("R2", "B", 250.0))
LOOP_DEMANDS = {"B": 0.05, "C": 0.08, "D": 0.06, "E": 0.07}
LOOP_EXPONENT = 1.852


def loop_network_case():
    case = _base("looped-network-two-reservoirs", "Red mallada con dos embalses (tipo Hardy Cross)",
                 "analytical_limit",
                 "Ecuaciones de malla resueltas por Hardy Cross (Cross, 1936) implementado aparte; "
                 "red y coeficientes propios.",
                 "Caso propio con la forma de los ejemplos de libro: dos embalses, cinco uniones, dos mallas y un "
                 "pseudo-lazo entre embalses; ley de Hazen-Williams dH = k q^1,852 con k propios y demandas fijas. "
                 "No se transcribió ningún ejemplo publicado: los valores son propios y la referencia es la "
                 "iteración de malla, no la solución nodal.")
    case["boundaries"] = [_boundary("R1", 60.0), _boundary("R2", 55.0), _boundary("Consumers", 0.0)]
    case["junctions"] = [_junction("A", 20.0), _junction("B", 20.0), _junction("C", 15.0),
                         _junction("D", 15.0), _junction("E", 10.0)]
    case["elements"] = [_pipe(f"P{a}{b}", a, b, k=k, n=LOOP_EXPONENT) for a, b, k in LOOP_PIPES]
    case["elements"] += [_flow(f"demand{node}", node, "Consumers", q) for node, q in LOOP_DEMANDS.items()]
    case["simulation"] = _simulation(10.0, 1.0, 1.0, 1e-8, 1e-10)
    return case


PUMP_CIRCUIT = {"shutoff_head_m": 40.0, "curve_coefficient_s2_m5": 2.0e4, "speed_fraction": 0.9,
                "max_flow_m3_s": 0.05, "pipe_k": 6.0e3, "kv": 90.0, "opening": 0.7,
                "header_elevation_m": 15.0, "header_pressure_Pa": 2.0e5}


def pump_circuit_case():
    p = PUMP_CIRCUIT
    case = _base("pump-pipe-valve-circuit", "Bomba con curva H-Q, tubería y válvula entre dos fronteras",
                 "analytical_limit", "Intersección de curva de bomba y sistema; referencia dynamic_hydraulics.solve_circuit.",
                 "Caso límite propio con g = 9,80665 m/s2 (la constante de solve_circuit). Sumidero atmosférico a 0 m "
                 "y cabezal a 15 m y 2 bar(a).", gravity=9.80665)
    case["boundaries"] = [_boundary("Sump", 0.0), _boundary("Header", p["header_elevation_m"], p["header_pressure_Pa"])]
    case["junctions"] = [_junction("Discharge", 0.0), _junction("ValveInlet", 10.0)]
    case["elements"] = [_pump("P1", "Sump", "Discharge", p["shutoff_head_m"], p["curve_coefficient_s2_m5"],
                              p["speed_fraction"], p["max_flow_m3_s"]),
                        _pipe("line", "Discharge", "ValveInlet", k=p["pipe_k"]),
                        _valve("FCV", "ValveInlet", "Header", p["kv"], p["opening"])]
    case["simulation"] = _simulation(10.0, 1.0, 1.0, 1e-8, 1e-10)
    return case


def pump_fill_case():
    case = _base("pump-fills-tank", "Bomba con curva que llena un tanque atmosférico", "analytical_limit",
                 "sqrt(c - h) = sqrt(c - h0) - t/(2 A sqrt(kp + k)); solución cerrada.",
                 "Caso límite propio: bomba H0 = 30 m, kp = 1e4 s2/m5 y tubería k = 5e3 s2/m5 desde un sumidero "
                 "atmosférico a 0 m hasta un tanque atmosférico de 1,5 m2 con fondo a 2 m.")
    case["boundaries"] = [_boundary("Sump", 0.0)]
    case["junctions"] = [_junction("Discharge", 0.0)]
    case["tanks"] = [_tank("Tank", 1.5, 2.0, 0.5, 0.1, 20.0, _fixed(P_ATM))]
    case["elements"] = [_pump("P1", "Sump", "Discharge", 30.0, 1.0e4, 1.0, 0.06),
                        _pipe("line", "Discharge", "Tank", k=5.0e3)]
    case["simulation"] = _simulation(800.0, 10.0, 10.0, 1e-10, 1e-10)
    return case


AFFINE_TANKS = (("T1", 1.0, 0.0, 2.0, 1.5e5), ("T2", 0.5, 1.0, 1.0, P_ATM), ("T3", 0.8, 0.5, 1.5, 1.2e5))
AFFINE_PIPES = (("T1", "J1", 2000.0), ("T2", "J1", 3000.0), ("J1", "J2", 1000.0), ("T3", "J2", 2500.0),
                ("J2", "B", 4000.0), ("T2", "T3", 5000.0))
AFFINE_INJECTION = 1.0e-4


def affine_network_case():
    case = _base("linear-resistance-network", "Tres tanques, dos uniones y una frontera con resistencias lineales",
                 "analytical_limit", "Sistema afín exacto: reducción de Kron y exponencial matricial.",
                 "Caso límite propio: resistencias lineales q = dH/r, gases a presión fija y una inyección "
                 "volumétrica impuesta de 1e-4 m3/s de la frontera al tanque T2.")
    case["tanks"] = [_tank(i, a, z, h, 0.01, 6.0, _fixed(p)) for i, a, z, h, p in AFFINE_TANKS]
    case["junctions"] = [_junction("J1", 0.0), _junction("J2", 0.0)]
    case["boundaries"] = [_boundary("B", 0.0, 1.1e5)]
    case["elements"] = [_pipe(f"R{a}{b}", a, b, r=r) for a, b, r in AFFINE_PIPES]
    case["elements"].append(_flow("inject", "B", "T2", AFFINE_INJECTION))
    case["simulation"] = _simulation(2000.0, 20.0, 20.0, 1e-10, 1e-12)
    return case


LINEARISED = {"A1": 1.0, "V1": 4.0, "n": 1.4, "h1": 1.5, "p1": 2.0e5, "A2": 0.6, "h2": 1.0, "q": 0.02,
              "H0": 30.0, "kp": 2.0e4, "opening": 0.6}


def linearised_plant_case():
    """Pump -> closed-gas tank -> pipe -> atmospheric tank -> valve -> sump, at steady state by construction."""
    p = LINEARISED
    rho_g = WATER["density_kg_m3"] * G
    sump = P_ATM / rho_g
    head1 = p["h1"] + p["p1"] / rho_g
    head2 = p["h2"] + P_ATM / rho_g
    speed = math.sqrt((head1 - sump + p["kp"] * p["q"] ** 2) / p["H0"])
    k12 = (head1 - head2) / p["q"] ** 2
    valve_k_open = (head2 - sump) / p["q"] ** 2 * p["opening"] ** 2
    kv = 3600.0 / math.sqrt(valve_k_open * 1000.0 * G / 1e5)
    case = _base("closed-gas-pump-plant", "Bomba, tanque con gas cerrado politrópico y tanque atmosférico",
                 "analytical_limit", "Linealización analítica independiente y exponencial matricial.",
                 "Caso límite propio en estacionario por construcción: velocidad de bomba, k de la tubería y Kv "
                 "se derivan de h1 = 1,5 m, p1 = 2 bar(a), h2 = 1 m y q = 0,02 m3/s; gas con n = 1,4.")
    case["boundaries"] = [_boundary("Sump", 0.0)]
    case["tanks"] = [_tank("Pressurized", p["A1"], 0.0, p["h1"], 0.1, 3.0, _closed(p["p1"], p["V1"], p["n"])),
                     _tank("Open", p["A2"], 0.0, p["h2"], 0.05, 3.0, _fixed(P_ATM))]
    case["elements"] = [_pump("P1", "Sump", "Pressurized", p["H0"], p["kp"], speed, 0.05),
                        _pipe("line", "Pressurized", "Open", k=k12),
                        _valve("LV", "Open", "Sump", kv, p["opening"])]
    case["simulation"] = _simulation(1500.0, 10.0, 10.0, 1e-10, 1e-12)
    return case


def events_plant_case():
    case = _base("events-plant", "Planta con bomba, válvulas, colchón de gas y eventos", "analytical_limit",
                 "Conservación, reinicialización algebraica en eventos y diagnóstico de presiones indeterminadas.",
                 "Caso propio de demostración: escalón de temperatura y trazador en el sumidero (200 s), parada de "
                 "la bomba con retención ideal (400 s) y cierre de las dos válvulas de drenaje, que aísla la unión "
                 "J4 entre ambas (600 s).")
    case["boundaries"] = [_boundary("Sump", 0.0), _boundary("Drain", 0.0)]
    case["junctions"] = [_junction("J1", 0.0), _junction("J2", 3.0), _junction("J3", 0.0), _junction("J4", 0.0)]
    case["tanks"] = [_tank("TK", 1.0, 4.0, 1.0, 0.1, 2.5, _closed(1.2e5, 3.0, 1.0))]
    case["elements"] = [_pump("P1", "Sump", "J1", 40.0, 1.0e4, 1.0, 0.08), _valve("V1", "J1", "J2", 60.0, 1.0),
                        _pipe("fill", "J2", "TK", k=8.0e3), _pipe("drain", "TK", "J3", k=2.0e4, r=100.0),
                        _valve("V2", "J3", "J4", 40.0, 0.5), _valve("V3", "J4", "Drain", 40.0, 0.5)]
    case["events"] = [
        {"time_s": 200.0, "changes": {"boundaries": {"Sump": {"temperature_K": 323.15, "tracer_mass_fraction": 1.0}}}},
        {"time_s": 400.0, "changes": {"elements": {"P1": {"speed_fraction": 0.0}}}},
        {"time_s": 600.0, "changes": {"elements": {"V2": {"opening": 0.0}, "V3": {"opening": 0.0}}}}]
    case["simulation"] = _simulation(800.0, 10.0, 5.0, 1e-10, 1e-10)
    return case


def example_cases():
    """Fresh copies of the cases stored in data/pressure_network_examples/."""
    return {"pressurized_drain.json": pressurized_drain_case(), "two_tanks_pipe.json": two_tanks_case(),
            "loop_network.json": loop_network_case(), "pump_fill.json": pump_fill_case(),
            "events_plant.json": events_plant_case()}


def with_settings(case, **simulation):
    candidate = copy.deepcopy(case)
    candidate["simulation"].update(simulation)
    return candidate


# ----------------------------------------------------------- referencias

def _head(elevation, level, pressure, rho_g):
    return elevation + level + pressure / rho_g


def _quadratic_linear_flow(u, k, r):
    """Positive root of k q^2 + r q = u (u >= 0)."""
    return 2.0 * u / (r + math.sqrt(r * r + 4.0 * k * u)) if u > 0 else 0.0


def _time_from_flow(q0, q, k, r, area):
    """t = A (2 k (q0 - q) + r ln(q0/q)) from (2 k q + r) dq/dt = -q/A."""
    return area * (2.0 * k * (q0 - q) + r * math.log(q0 / q))


def pressurized_drain_reference(case):
    tank, boundary = case["tanks"][0], case["boundaries"][0]
    pipe, valve = case["elements"]
    rho_g = case["fluid"]["density_kg_m3"] * case["gravity_m_s2"]
    k = pipe["quadratic_coefficient_s2_m5"] + valve_resistance(valve["kv_m3_h"], valve["opening"], case["gravity_m_s2"])
    r = pipe["linear_coefficient_s_m2"]
    offset = tank["bottom_elevation_m"] + tank["gas"]["pressure_Pa"] / rho_g - _head(boundary["elevation_m"], 0.0,
                                                                                    boundary["pressure_Pa"], rho_g)
    q0 = _quadratic_linear_flow(tank["initial_level_m"] + offset, k, r)

    def time_at_level(level):
        return _time_from_flow(q0, _quadratic_linear_flow(level + offset, k, r), k, r, tank["area_m2"])

    def level_at(times):
        out = []
        for t in np.asarray(times, dtype=float):
            if t == 0:
                out.append(tank["initial_level_m"])
                continue
            out.append(brentq(lambda h: time_at_level(h) - t, -offset + 1e-12, tank["initial_level_m"],
                              xtol=1e-15, rtol=1e-15, maxiter=500))
        return np.array(out)

    return {"level_at": level_at, "time_at_level": time_at_level, "k": k, "r": r, "q0": q0}


def closed_gas_drain_reference(case):
    tank, boundary, pipe = case["tanks"][0], case["boundaries"][0], case["elements"][0]
    rho_g = case["fluid"]["density_kg_m3"] * case["gravity_m_s2"]
    gas = tank["gas"]
    area, h0 = tank["area_m2"], tank["initial_level_m"]
    k = pipe["quadratic_coefficient_s2_m5"]
    out_head = _head(boundary["elevation_m"], 0.0, boundary["pressure_Pa"], rho_g)

    def flow(h):
        pressure = gas["initial_pressure_Pa"] * ((gas["total_volume_m3"] - area * h0)
                                                 / (gas["total_volume_m3"] - area * h)) ** gas["polytropic_exponent"]
        return math.sqrt(max(_head(tank["bottom_elevation_m"], h, pressure, rho_g) - out_head, 0.0) / k)

    def time_at_level(level):
        return quad(lambda h: area / flow(h), level, h0, epsabs=0.0, epsrel=1e-13, limit=200)[0]

    def level_at(times):
        out = []
        for t in np.asarray(times, dtype=float):
            out.append(h0 if t == 0 else brentq(lambda h: time_at_level(h) - t, 0.3, h0, xtol=1e-14, maxiter=500))
        return np.array(out)

    return {"level_at": level_at, "time_at_level": time_at_level}


def two_tanks_reference(case):
    low, high = case["tanks"]
    rho_g = case["fluid"]["density_kg_m3"] * case["gravity_m_s2"]
    k = sum(e["quadratic_coefficient_s2_m5"] for e in case["elements"])
    r = sum(e["linear_coefficient_s_m2"] for e in case["elements"])
    area = 1.0 / (1.0 / low["area_m2"] + 1.0 / high["area_m2"])

    def difference(h_low, h_high):
        return (_head(low["bottom_elevation_m"], h_low, low["gas"]["pressure_Pa"], rho_g)
                - _head(high["bottom_elevation_m"], h_high, high["gas"]["pressure_Pa"], rho_g))

    u0 = difference(low["initial_level_m"], high["initial_level_m"])
    q0 = _quadratic_linear_flow(abs(u0), k, r)

    def time_at_difference(u):
        return _time_from_flow(q0, _quadratic_linear_flow(abs(u), k, r), k, r, area)

    def difference_at(times):
        out = []
        for t in np.asarray(times, dtype=float):
            out.append(abs(u0) if t == 0 else brentq(lambda u: time_at_difference(u) - t, 1e-300, abs(u0),
                                                     xtol=1e-300, rtol=1e-15, maxiter=2000))
        return math.copysign(1.0, u0) * np.array(out)

    total = rho_g / case["gravity_m_s2"] * (low["area_m2"] * low["initial_level_m"]
                                            + high["area_m2"] * high["initial_level_m"])
    return {"difference": difference, "difference_at": difference_at, "u0": u0, "initial_total_mass_kg": total}


def hardy_cross(case, *, tolerance=1e-15, max_iterations=20000):
    """Loop-based Hardy Cross on the network of fixed-head nodes, pipes and demands.

    Fixed-head nodes hang from a ground node by pseudo-elements of constant
    head; fundamental loops come from a BFS spanning tree. Corrections
    dQ = -sum(h)/sum(n k |q|^(n-1)) are applied loop by loop until all
    |dQ| < tolerance. Returns flows per pipe id and junction heads.
    """
    rho_g = case["fluid"]["density_kg_m3"] * case["gravity_m_s2"]
    fixed = {b["id"]: b["elevation_m"] + b["pressure_Pa"] / rho_g for b in case["boundaries"]}
    pipes = [e for e in case["elements"] if e["kind"] == "pipe"]
    demands = {}
    for e in case["elements"]:
        if e["kind"] == "flow_source":
            demands[e["source"]] = demands.get(e["source"], 0.0) + e["volumetric_flow_m3_s"]
    used = {e["source"] for e in pipes} | {e["target"] for e in pipes}
    edges = [(e["id"], e["source"], e["target"]) for e in pipes]
    edges += [(f"ground->{b}", "GROUND", b) for b in fixed if b in used]
    adjacency = {}
    for identifier, a, b in edges:
        adjacency.setdefault(a, []).append((identifier, b, 1.0))
        adjacency.setdefault(b, []).append((identifier, a, -1.0))
    parent, order, queue = {"GROUND": None}, ["GROUND"], ["GROUND"]
    tree = set()
    while queue:
        node = queue.pop(0)
        for identifier, other, direction in adjacency[node]:
            if other not in parent:
                parent[other] = (identifier, node, direction)
                tree.add(identifier)
                order.append(other)
                queue.append(other)
    flows = {identifier: 0.0 for identifier, *_ in edges}
    children = {node: [] for node in order}
    for node in order[1:]:
        children[parent[node][1]].append(node)
    for node in reversed(order[1:]):
        identifier, up, direction = parent[node]
        into_node = demands.get(node, 0.0) + sum(_tree_flow_into(flows, parent, child) for child in children[node])
        flows[identifier] = direction * into_node
    loops = []
    for identifier, a, b in edges:
        if identifier in tree:
            continue
        path_a, path_b = _path_to_root(parent, a), _path_to_root(parent, b)
        common = set(path_a) & set(path_b)
        loop = [(identifier, 1.0)]
        for node in path_b:
            if node not in common:
                loop.append((parent[node][0], -parent[node][2]))
        for node in path_a:
            if node not in common:
                loop.append((parent[node][0], parent[node][2]))
        loops.append(loop)
    for loop in loops:
        for edge, direction in loop:
            flows[edge] += 0.01 * direction
    law = {e["id"]: (e["quadratic_coefficient_s2_m5"], e["exponent"]) for e in pipes}
    head_of_pseudo = {f"ground->{b}": fixed[b] for b in fixed}
    for iteration in range(max_iterations):
        largest = 0.0
        for loop in loops:
            residual, derivative = 0.0, 0.0
            for edge, direction in loop:
                if edge in law:
                    k, n = law[edge]
                    q = flows[edge]
                    residual += direction * k * q * abs(q) ** (n - 1.0)
                    derivative += n * k * abs(q) ** (n - 1.0)
                else:
                    residual -= direction * head_of_pseudo[edge]
            correction = -residual / derivative
            for edge, direction in loop:
                flows[edge] += direction * correction
            largest = max(largest, abs(correction))
        if largest < tolerance:
            break
    heads = {"GROUND": 0.0}
    for node in order[1:]:
        edge, up, direction = parent[node]
        if edge in law:
            k, n = law[edge]
            loss = k * flows[edge] * abs(flows[edge]) ** (n - 1.0)
            heads[node] = heads[up] - direction * loss
        else:
            heads[node] = head_of_pseudo[edge]
    junctions = {j["id"]: heads[j["id"]] for j in case["junctions"]}
    return {"flows_m3_s": {e["id"]: flows[e["id"]] for e in pipes}, "junction_heads_m": junctions,
            "iterations": iteration + 1, "loops": len(loops)}


def _tree_flow_into(flows, parent, node):
    identifier, up, direction = parent[node]
    return flows[identifier] * direction


def _path_to_root(parent, node):
    path = []
    while parent[node] is not None:
        path.append(node)
        node = parent[node][1]
    path.append(node)
    return path


def pump_circuit_reference(case):
    from dynamic_hydraulics import solve_circuit
    p = PUMP_CIRCUIT
    rho = case["fluid"]["density_kg_m3"]
    g = case["gravity_m_s2"]
    sump = next(b for b in case["boundaries"] if b["id"] == "Sump")
    header = next(b for b in case["boundaries"] if b["id"] == "Header")
    static = (header["elevation_m"] + header["pressure_Pa"] / (rho * g)) - (sump["elevation_m"] + sump["pressure_Pa"] / (rho * g))
    return solve_circuit({"shutoff_head_m": p["shutoff_head_m"], "curve_coefficient_s2_m5": p["curve_coefficient_s2_m5"],
                          "speed_fraction": p["speed_fraction"], "efficiency": 1.0, "max_flow_m3_s": p["max_flow_m3_s"]},
                         {"static_head_m": static, "resistance_s2_m5": p["pipe_k"], "valve_kv_m3_h": p["kv"]},
                         p["opening"], rho_kg_m3=rho)


def pump_fill_reference(case, times):
    tank, sump = case["tanks"][0], case["boundaries"][0]
    pump, pipe = case["elements"]
    rho_g = case["fluid"]["density_kg_m3"] * case["gravity_m_s2"]
    c = (pump["shutoff_head_m"] * pump["speed_fraction"] ** 2
         - (tank["bottom_elevation_m"] + tank["gas"]["pressure_Pa"] / rho_g
            - sump["elevation_m"] - sump["pressure_Pa"] / rho_g))
    total_k = pump["curve_coefficient_s2_m5"] + pipe["quadratic_coefficient_s2_m5"]
    root = math.sqrt(c - tank["initial_level_m"]) - np.asarray(times, dtype=float) / (2 * tank["area_m2"] * math.sqrt(total_k))
    return c - root ** 2


def affine_reference(case, times):
    """Kron-reduced affine model dh/dt = M h + b solved with expm (no production code)."""
    rho_g = case["fluid"]["density_kg_m3"] * case["gravity_m_s2"]
    tanks = [t["id"] for t in case["tanks"]]
    junctions = [j["id"] for j in case["junctions"]]
    nodes = tanks + junctions + [b["id"] for b in case["boundaries"]]
    index = {n: i for i, n in enumerate(nodes)}
    conductance = np.zeros((len(nodes), len(nodes)))
    injection = np.zeros(len(nodes))
    for e in case["elements"]:
        if e["kind"] == "pipe":
            a, b, w = index[e["source"]], index[e["target"]], 1.0 / e["linear_coefficient_s_m2"]
            conductance[a, a] += w
            conductance[b, b] += w
            conductance[a, b] -= w
            conductance[b, a] -= w
        else:
            injection[index[e["target"]]] += e["volumetric_flow_m3_s"]
            injection[index[e["source"]]] -= e["volumetric_flow_m3_s"]
    nt, nj = len(tanks), len(junctions)
    T, J, B = slice(0, nt), slice(nt, nt + nj), slice(nt + nj, len(nodes))
    boundary_heads = np.array([b["elevation_m"] + b["pressure_Pa"] / rho_g for b in case["boundaries"]])
    offset = np.array([t["bottom_elevation_m"] + t["gas"]["pressure_Pa"] / rho_g for t in case["tanks"]])
    gjj_inv = np.linalg.inv(conductance[J, J])
    reduced_tt = conductance[T, T] - conductance[T, J] @ gjj_inv @ conductance[J, T]
    reduced_tb = conductance[T, B] - conductance[T, J] @ gjj_inv @ conductance[J, B]
    reduced_injection = injection[T] - conductance[T, J] @ gjj_inv @ injection[J]
    area = np.array([t["area_m2"] for t in case["tanks"]])
    # inflow to tanks = -G_red (offset + h) - G_TB H_B + injection
    M = -reduced_tt / area[:, None]
    b = (-reduced_tt @ offset - reduced_tb @ boundary_heads + reduced_injection) / area
    augmented = np.zeros((nt + 1, nt + 1))
    augmented[:nt, :nt], augmented[:nt, nt] = M, b
    start = np.append([t["initial_level_m"] for t in case["tanks"]], 1.0)
    return np.array([(expm(augmented * t) @ start)[:nt] for t in times])


def linearised_reference(case, delta_speed, times):
    """Analytic Jacobian of the two-tank plant and expm of the step response (level deviations)."""
    p = LINEARISED
    rho_g = case["fluid"]["density_kg_m3"] * case["gravity_m_s2"]
    pump, pipe, valve = case["elements"]
    q = p["q"]
    dp_dh = p["n"] * p["p1"] * p["A1"] / (p["V1"] - p["A1"] * p["h1"])
    dH1 = 1.0 + dp_dh / rho_g
    dqp_dh1 = -dH1 / (2 * pump["curve_coefficient_s2_m5"] * q)
    dq12_dH = 1.0 / (2 * pipe["quadratic_coefficient_s2_m5"] * q)
    dqv_dH2 = 1.0 / (2 * valve_resistance(valve["kv_m3_h"], valve["opening"], case["gravity_m_s2"]) * q)
    dqp_ds = pump["shutoff_head_m"] * 2 * pump["speed_fraction"] / (2 * pump["curve_coefficient_s2_m5"] * q)
    A = np.array([[(dqp_dh1 - dq12_dH * dH1) / p["A1"], dq12_dH / p["A1"]],
                  [dq12_dH * dH1 / p["A2"], (-dq12_dH - dqv_dH2) / p["A2"]]])
    b = np.array([dqp_ds / p["A1"], 0.0]) * delta_speed
    augmented = np.zeros((3, 3))
    augmented[:2, :2], augmented[:2, 2] = A, b
    start = np.array([0.0, 0.0, 1.0])
    return np.array([(expm(augmented * t) @ start)[:2] for t in times]), A


def linearised_steady_residual(case):
    """Independent check that the constructed point is steady (flows in m3/s)."""
    p = LINEARISED
    rho_g = case["fluid"]["density_kg_m3"] * case["gravity_m_s2"]
    pump, pipe, valve = case["elements"]
    sump = P_ATM / rho_g
    h1 = p["h1"] + p["p1"] / rho_g
    h2 = p["h2"] + P_ATM / rho_g
    qp = math.sqrt((pump["shutoff_head_m"] * pump["speed_fraction"] ** 2 - (h1 - sump)) / pump["curve_coefficient_s2_m5"])
    q12 = math.sqrt((h1 - h2) / pipe["quadratic_coefficient_s2_m5"])
    qv = math.sqrt((h2 - sump) / valve_resistance(valve["kv_m3_h"], valve["opening"], case["gravity_m_s2"]))
    return max(abs(qp - p["q"]), abs(q12 - p["q"]), abs(qv - p["q"]))
