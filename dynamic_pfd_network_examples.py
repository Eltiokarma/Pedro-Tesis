"""Casos y referencia independiente del adaptador lienzo PFD → red transitoria.

* ``synthetic_two_fluid_flowsheet()``: lienzo sintético con dos líquidos
  (tolueno caliente y agua fría) que solo intercambian calor en un
  intercambiador de dos lados de proceso. Sus temperaturas se fijan con el mismo
  modelo calórico del solver estacionario para que el PFD cierre su balance de
  energía; no es una planta ni un caso publicado.
* ``linear_reference(network, step)``: trayectoria de temperaturas con
  exponencial matricial construida aquí, desde los campos públicos del JSON
  (caudales, masas, Cp, UA, potencias). No importa el ensamblador, el RHS ni el
  integrador de ``dynamic_network``. Vale para redes con masas constantes
  (caudales equilibrados en cada inventario), que es lo que produce el
  adaptador a partir de un PFD convergido. Los intercambiadores distribuidos
  se expanden aquí en celdas (fluido caliente, frío y pared) con las
  capacidades y conductancias de ``dynamic_network_multifluid_examples
  ._exchanger_terms``, la misma construcción desde la geometría que usa la
  referencia del gate de redes multifluido.
"""
from __future__ import annotations

import copy

import numpy as np
from scipy.linalg import expm

from flowsheet_model import Block, Flowsheet, Stream, SEC_PER_YEAR, TM_TO_KG

EXAMPLE_KEYS = ("hydraulic", "pasteurizer")
REJECTED_EXAMPLE_KEYS = ("feed_effluent", "distillation", "cw_natural", "leche_gloria")


def _tm_y(kg_s):
    return kg_s * SEC_PER_YEAR / TM_TO_KG


def synthetic_two_fluid_flowsheet():
    """Tolueno 2 kg/s a 80 °C → tanque 2 m³ → bomba → tubos de E-1 → producto;
    agua 3 kg/s a 20 °C → coraza de E-1 → producto. Salida de tolueno 50 °C; la
    del agua se calcula para cerrar Q con las entalpías del solver."""
    import stream_enthalpy as se
    m_h, m_c = 2.0, 3.0
    T_h_in, T_h_out, T_c_in = 80.0, 50.0, 20.0
    tol, wat = {"toluene": 1.0}, {"water": 1.0}
    q_kW = m_h * (se.specific_enthalpy_kJ_kg(tol, T_h_in) - se.specific_enthalpy_kJ_kg(tol, T_h_out))
    h_target = se.specific_enthalpy_kJ_kg(wat, T_c_in) + q_kW / m_c
    lo, hi = T_c_in, 99.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if se.specific_enthalpy_kJ_kg(wat, mid) < h_target else (lo, mid)
    T_c_out = 0.5 * (lo + hi)
    fs = Flowsheet()
    for bid, name, kind, S in ((1, "TK-1", "Vessel — vertical", 2.0), (2, "P-1", "Pump — centrifugal", 1.0),
                               (3, "E-1", "Heat exch. — floating head", 20.0)):
        fs.blocks[bid] = Block(id=bid, name=name, eq_type=kind, S=S)
    fs.blocks[3].duty = q_kW
    rows = ((10, "S-tol", 0, 1, "", "", m_h, T_h_in, tol, "feed"),
            (11, "S-tol-tk", 1, 2, "", "", m_h, T_h_in, tol, "internal"),
            (12, "S-tol-p", 2, 3, "", "tube_in", m_h, T_h_in, tol, "internal"),
            (13, "S-tol-f", 3, 0, "tube_out", "", m_h, T_h_out, tol, "product"),
            (14, "S-agua", 0, 3, "", "shell_in", m_c, T_c_in, wat, "feed"),
            (15, "S-agua-c", 3, 0, "shell_out", "", m_c, T_c_out, wat, "product"))
    for sid, name, src, dst, sp, dp, m, T, comp, role in rows:
        fs.streams[sid] = Stream(id=sid, name=name, src=src, dst=dst, src_port=sp, dst_port=dp,
                                 mass_flow=_tm_y(m), temperature=T, composition=dict(comp),
                                 main_component=next(iter(comp)), role=role, phase="liquid")
    # Especificaciones del PFD: alimentaciones y salida de tolueno fijas; el
    # solver estacionario deduce el resto y reproduce estos valores.
    for sid in (10, 14):
        s = fs.streams[sid]
        s.mass_flow_locked = s.temperature_locked = s.composition_locked = s.phase_locked = True
    fs.streams[13].temperature_locked = True
    fs._next_id = 16
    return fs


def linear_reference(network, times, *, source_step=None):
    """Temperaturas de inventarios en ``times`` con masas constantes.

    ``source_step = (source_id, nueva_T_K)`` aplica un escalón en t = 0+. El
    sistema lineal se arma desde el JSON público:
    M_i·cp_i·dT_i/dt = Σ ṁ·cp·(T_donante − T_i) + P_i − UA_a·(T_i − T_a) + Σ UA·(T_j − T_i).
    Cada intercambiador distribuido aporta N celdas calientes, N frías y N de
    pared (perfiles en x creciente, como el componente); sus estados van en
    ``exchangers[id]`` del resultado.
    """
    from dynamic_network_multifluid_examples import _exchanger_terms
    nodes = network["nodes"]
    fluids = network["fluids"]
    ids = [nd["id"] for nd in nodes]
    capacity = [nd["initial_mass_kg"] * fluids[nd["fluid"]]["cp_J_kg_K"] for nd in nodes]
    T0 = [nd["initial_temperature_K"] for nd in nodes]
    power = [nd["heat_power_W"] for nd in nodes]
    ambient_ua = [nd["ua_ambient_W_K"] for nd in nodes]
    cell_cp, ports, exchangers, internal = {}, {}, {}, []
    for hx in network.get("heat_exchangers", []):
        n, counter = hx["cells"], hx["flow_arrangement"] == "counter_current"
        cap, cond = _exchanger_terms(hx)
        names = {side: [f"{hx['id']}[{side}][{i}]" for i in range(n)] for side in ("hot", "cold", "wall")}
        exchangers[hx["id"]] = {"start": len(ids), "cells": n}
        for side in ("hot", "cold", "wall"):
            for i, name in enumerate(names[side]):
                ids.append(name)
                capacity.append(cap[side])
                T0.append(hx["initial"][side + "_temperature_K"][i])
                power.append(0.0)
                ambient_ua.append(0.0)
                if side != "wall":
                    cell_cp[name] = fluids[hx["fluid"][side]]["cp_J_kg_K"]
        for side in ("hot", "cold"):
            path = names[side][::-1] if side == "cold" and counter else names[side]
            ports[f"{hx['id']}.{side}_in"], ports[f"{hx['id']}.{side}_out"] = path[0], path[-1]
            channel = sum(e["mass_flow_kg_s"] for e in network["edges"] if e["target"] == f"{hx['id']}.{side}_in")
            internal += [(a, b, channel, cell_cp[b]) for a, b in zip(path, path[1:])]
            internal += [(names[side][i], names["wall"][i], cond[side]) for i in range(n)]
    index = {k: i for i, k in enumerate(ids)}
    sources = {s["id"]: s for s in network["sources"]}
    temps = {k: v["temperature_K"] for k, v in sources.items()}
    if source_step is not None:
        temps[source_step[0]] = source_step[1]
    node_cp = {nd["id"]: fluids[nd["fluid"]]["cp_J_kg_K"] for nd in nodes}
    n = len(ids)
    A, b = np.zeros((n, n)), np.zeros(n)
    flows = [(ports.get(e["source"], e["source"]), ports.get(e["target"], e["target"]), e["mass_flow_kg_s"])
             for e in network["edges"]]
    flows = [(a, t, m, node_cp.get(t, cell_cp.get(t))) for a, t, m in flows if t is not None]
    for donor, target, m, cp in flows + [x for x in internal if len(x) == 4]:
        j, g = index[target], m * cp
        A[j, j] -= g
        if donor in index:
            A[j, index[donor]] += g
        else:
            b[j] += g * temps[donor]
    links = [(l["first"], l["second"], l["ua_W_K"]) for l in network["heat_links"]] + [x for x in internal if len(x) == 3]
    for first, second, ua in links:
        i, j = index[first], index[second]
        A[i, i] -= ua; A[i, j] += ua; A[j, j] -= ua; A[j, i] += ua
    for i in range(n):
        A[i, i] -= ambient_ua[i]
        b[i] += power[i] + ambient_ua[i] * network["ambient_temperature_K"]
    capacity = np.asarray(capacity)
    A /= capacity[:, None]
    b /= capacity
    T0 = np.asarray(T0)
    steady = np.linalg.solve(A, -b)
    full = np.array([steady + expm(A * t) @ (T0 - steady) for t in times])
    m = len(nodes)
    out = {"ids": ids[:m], "temperature_K": full[:, :m], "steady_K": steady[:m], "exchangers": {}}
    for name, info in exchangers.items():
        k, c = info["start"], info["cells"]
        out["exchangers"][name] = {side: full[:, k + j * c:k + (j + 1) * c]
                                   for j, side in enumerate(("hot", "cold", "wall"))}
        out["exchangers"][name]["steady"] = {side: steady[k + j * c:k + (j + 1) * c]
                                             for j, side in enumerate(("hot", "cold", "wall"))}
    return out


def with_source_step(network, source_id, temperature_K, time_s):
    """Copia de la red con un escalón de temperatura de alimentación."""
    case = copy.deepcopy(network)
    case["events"] = [{"time_s": time_s, "changes": {"sources": {source_id: {"temperature_K": temperature_K}}}}]
    return case
