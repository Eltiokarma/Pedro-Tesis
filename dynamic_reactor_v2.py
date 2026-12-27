"""Tanque agitado transitorio con red de reacciones y camisa dinámica (``dynamic-reactor/v2``).

Amplía ``dynamic-reactor/v1`` (que no cambia) en dos direcciones:

* **Red de reacciones.** N especies y R reacciones irreversibles simultáneas con
  matriz estequiométrica ν (N×R), ley de potencias con órdenes propios, Arrhenius y
  calor de reacción propios por reacción. Cada especie declara su fórmula
  (elemento → átomos) y la validación exige que cada reacción conserve todos los
  elementos (A·ν = 0).
* **Camisa dinámica.** Inventario de fluido de servicio de masa y Cp constantes
  con su balance de energía, caudal másico y temperatura de entrada, y un calor
  directo opcional sobre la camisa (p. ej. la retirada de calor Q̇_K de Klatt y
  Engell). El modo ``prescribed`` conserva la camisa de temperatura impuesta de v1.

Ecuaciones (SI), con D = q/V:

    dC_i/dt = D (C_i,in − C_i) + Σ_j ν_ij r_j
    r_j     = k0_j exp(−(E/R)_j / T) Π_i max(C_i, 0)^{n_ij}
    ρ Cp V dT/dt = ρ Cp q (T_in − T) + Σ_j (−ΔH_j) r_j V + UA (T_c − T) + Q_ext
    m_c c_c dT_c/dt = ṁ_c c_c (T_c,in − T_c) − UA (T_c − T) + Q_c        (modo dynamic)

En modo ``prescribed`` T_c es una entrada. Los libros (moles por especie que
entran y salen, avance de cada reacción, entalpías, calores) se integran como
estados auxiliares y se auditan en cada muestra; los balances de elementos se
auditan desde las concentraciones y los moles que cruzan la frontera, sin usar
los avances.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import re

import numpy as np
import scipy
from scipy.integrate import solve_ivp
from scipy.optimize import root

from dynamic_network import _identifier, _keys, _number

SCHEMA_VERSION = "dynamic-reactor/v2"
MODEL_VERSION = "2.0.0"
TREF = 298.15
MAX_SPECIES = 20
MAX_REACTIONS = 20
MAX_RHS_EVALUATIONS = 400000
MAX_SAMPLES = 200000
MAX_EVENTS = 1000
AUDIT_TOLERANCE = 1e-8
ELEMENT_BALANCE_TOLERANCE = 1e-12
CLASSIFICATIONS = ("published_reproduction", "documented_adaptation", "analytical_limit")
JACKET_MODES = ("prescribed", "dynamic")
COMMON_INPUTS = ("flow_m3_s", "feed_temperature_K", "external_heat_W", "feed_concentrations_mol_m3")
JACKET_INPUTS = {"prescribed": ("coolant_temperature_K",),
                 "dynamic": ("coolant_flow_kg_s", "coolant_inlet_temperature_K", "coolant_heat_W")}
REACTION_KEYS = ("id", "stoichiometry", "orders", "pre_exponential_factor_SI", "activation_temperature_K",
                 "heat_of_reaction_J_mol")
ENERGY_LEDGERS = ("enthalpy_in_J", "enthalpy_out_J", "reaction_heat_J", "jacket_heat_J", "external_heat_J")
JACKET_LEDGERS = ("coolant_enthalpy_in_J", "coolant_enthalpy_out_J", "coolant_heat_J")


def default_case():
    """Serie A→B→C exotérmica con camisa dinámica; parámetros sintéticos, no de planta."""
    return {
        "schema_version": SCHEMA_VERSION, "case_id": "synthetic-series-jacketed-cstr",
        "title": "Tanque agitado con reacciones en serie A→B→C y camisa dinámica",
        "provenance": {"classification": "analytical_limit",
                       "source": "Balances propios de materia y energía; referencias algebraicas y analíticas.",
                       "notes": "Parámetros sintéticos; no son datos de planta, fabricante ni literatura."},
        "reactor": {"volume_m3": 0.1, "density_kg_m3": 1000., "cp_J_kg_K": 4000., "ua_W_K": 2000.},
        "species": [{"id": "A", "elements": {"C": 4, "H": 8}}, {"id": "B", "elements": {"C": 4, "H": 8}},
                    {"id": "C", "elements": {"C": 4, "H": 8}}],
        "reactions": [
            {"id": "r1", "stoichiometry": {"A": -1., "B": 1.}, "orders": {"A": 1.},
             "pre_exponential_factor_SI": 1e6, "activation_temperature_K": 6000., "heat_of_reaction_J_mol": -5e4},
            {"id": "r2", "stoichiometry": {"B": -1., "C": 1.}, "orders": {"B": 1.},
             "pre_exponential_factor_SI": 5e7, "activation_temperature_K": 7500., "heat_of_reaction_J_mol": -3e4}],
        "jacket": {"mode": "dynamic", "mass_kg": 20., "cp_J_kg_K": 4180.},
        "initial": {"concentrations_mol_m3": {"A": 0., "B": 0., "C": 0.}, "temperature_K": 300.,
                    "jacket_temperature_K": 300.},
        "inputs": {"flow_m3_s": 1e-4, "feed_concentrations_mol_m3": {"A": 1000., "B": 0., "C": 0.},
                   "feed_temperature_K": 300., "external_heat_W": 0., "coolant_flow_kg_s": 0.1,
                   "coolant_inlet_temperature_K": 295., "coolant_heat_W": 0.},
        "simulation": {"duration_s": 3000., "output_interval_s": 10., "max_step_s": 10., "rtol": 1e-8,
                       "atol": 1e-9, "method": "BDF", "min_temperature_K": 250., "max_temperature_K": 450.},
        "events": [],
    }


def upgrade_v1_case(config):
    """Traduce un caso ``dynamic-reactor/v1`` válido a v2 con camisa prescrita.

    A y B se declaran isómeros con un pseudoelemento ``X`` (A→B conserva X); la
    física y el orden de los estados y libros coinciden con v1.
    """
    from dynamic_reactor import validate_reactor
    v1 = validate_reactor(config)
    k, ini, inp = v1["kinetics"], v1["initial"], v1["inputs"]
    case = {
        "schema_version": SCHEMA_VERSION, "case_id": v1["case_id"], "title": v1["title"],
        "provenance": dict(v1["provenance"]), "reactor": dict(v1["reactor"]),
        "species": [{"id": "A", "elements": {"X": 1.}}, {"id": "B", "elements": {"X": 1.}}],
        "reactions": [{"id": "r1", "stoichiometry": {"A": -1., "B": 1.}, "orders": {"A": k["order"]},
                       "pre_exponential_factor_SI": k["pre_exponential_factor_SI"],
                       "activation_temperature_K": k["activation_temperature_K"],
                       "heat_of_reaction_J_mol": k["heat_of_reaction_J_mol"]}],
        "jacket": {"mode": "prescribed"},
        "initial": {"concentrations_mol_m3": {"A": ini["concentration_A_mol_m3"], "B": ini["concentration_B_mol_m3"]},
                    "temperature_K": ini["temperature_K"]},
        "inputs": _upgrade_inputs(inp), "simulation": dict(v1["simulation"]),
        "events": [{"time_s": e["time_s"], "changes": _upgrade_inputs(e["changes"])} for e in v1["events"]],
    }
    return validate_reactor_v2(case)


def _upgrade_inputs(values):
    out, feed = {}, {}
    for key, value in values.items():
        if key == "feed_concentration_A_mol_m3": feed["A"] = value
        elif key == "feed_concentration_B_mol_m3": feed["B"] = value
        else: out[key] = value
    if feed: out["feed_concentrations_mol_m3"] = feed
    return out


# ---------------------------------------------------------------- validación

def validate_reactor_v2(config):
    """Valida el caso completo (incluidos todos los eventos) antes de integrar."""
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            return _validate(config)
    except (FloatingPointError, OverflowError, ZeroDivisionError) as exc:
        raise ValueError("Parámetros derivados fuera del rango numérico.") from exc


def _concentration_map(values, species, name, *, partial=False):
    _keys(values, set() if partial else set(species), name, optional=species if partial else ())
    if partial and not values:
        raise ValueError(f"{name}: cambio vacío.")
    return {s: _number(values[s], f"{name}.{s}", low=0) for s in species if s in values}


def _validate(config):
    top = ("schema_version", "case_id", "title", "provenance", "reactor", "species", "reactions", "jacket",
           "initial", "inputs", "simulation", "events")
    _keys(config, set(top), "reactor")
    c = copy.deepcopy(dict(config))
    if c["schema_version"] != SCHEMA_VERSION:
        raise ValueError(f"schema_version: se requiere {SCHEMA_VERSION}.")
    for name in ("case_id", "title"):
        if not isinstance(c[name], str) or not c[name].strip():
            raise ValueError(f"{name}: texto no vacío requerido.")
    _keys(c["provenance"], {"classification", "source", "notes"}, "provenance")
    for value in c["provenance"].values():
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Procedencia textual completa requerida.")
    if c["provenance"]["classification"] not in CLASSIFICATIONS:
        raise ValueError("Clasificación de procedencia desconocida.")
    r = c["reactor"]
    _keys(r, {"volume_m3", "density_kg_m3", "cp_J_kg_K", "ua_W_K"}, "reactor")
    for key in ("volume_m3", "density_kg_m3", "cp_J_kg_K"):
        r[key] = _number(r[key], "reactor." + key, positive=True)
    r["ua_W_K"] = _number(r["ua_W_K"], "reactor.ua_W_K", low=0)

    # Especies y elementos.
    if not isinstance(c["species"], list) or not 1 <= len(c["species"]) <= MAX_SPECIES:
        raise ValueError(f"species: lista de 1 a {MAX_SPECIES} especies.")
    species = []
    for sp in c["species"]:
        _keys(sp, {"id", "elements"}, "species[]")
        sid = _identifier(sp["id"], "species.id")
        if sid in species:
            raise ValueError(f"species: id repetido {sid}.")
        species.append(sid)
        if not isinstance(sp["elements"], dict) or not sp["elements"]:
            raise ValueError(f"species.{sid}.elements: fórmula no vacía requerida.")
        for element in list(sp["elements"]):
            if not isinstance(element, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,15}", element):
                raise ValueError(f"species.{sid}.elements: símbolo de elemento inválido.")
            sp["elements"][element] = _number(sp["elements"][element], f"species.{sid}.elements.{element}", low=0)
        if not any(v > 0 for v in sp["elements"].values()):
            raise ValueError(f"species.{sid}.elements: al menos un átomo requerido.")
    elements = sorted({e for sp in c["species"] for e in sp["elements"]})
    atoms = {sp["id"]: sp["elements"] for sp in c["species"]}

    # Reacciones.
    if not isinstance(c["reactions"], list) or not 1 <= len(c["reactions"]) <= MAX_REACTIONS:
        raise ValueError(f"reactions: lista de 1 a {MAX_REACTIONS} reacciones.")
    seen = set()
    for rx in c["reactions"]:
        _keys(rx, set(REACTION_KEYS), "reactions[]")
        rid = _identifier(rx["id"], "reactions.id")
        if rid in seen:
            raise ValueError(f"reactions: id repetido {rid}.")
        seen.add(rid)
        nu, orders = rx["stoichiometry"], rx["orders"]
        _keys(nu, set(), f"reactions.{rid}.stoichiometry", optional=species)
        _keys(orders, set(), f"reactions.{rid}.orders", optional=species)
        for s in list(nu):
            nu[s] = _number(nu[s], f"reactions.{rid}.stoichiometry.{s}")
            if nu[s] == 0:
                raise ValueError(f"reactions.{rid}.stoichiometry.{s}: coeficiente nulo; omítalo.")
        if not any(v < 0 for v in nu.values()) or not any(v > 0 for v in nu.values()):
            raise ValueError(f"reactions.{rid}: requiere al menos un reactivo y un producto.")
        for s in list(orders):
            orders[s] = _number(orders[s], f"reactions.{rid}.orders.{s}", low=0, high=3)
            if 0 < orders[s] < 1:
                raise ValueError(f"reactions.{rid}.orders.{s}: orden 0 o entre 1 y 3 (derivada finita en C=0).")
        if not any(nu.get(s, 0) < 0 and orders.get(s, 0) >= 1 for s in species):
            raise ValueError(f"reactions.{rid}: algún reactivo consumido debe tener orden ≥ 1 para que la tasa "
                             "se anule al agotarse.")
        for element in elements:
            terms = [nu[s] * atoms[s].get(element, 0.) for s in nu]
            if abs(math.fsum(terms)) > ELEMENT_BALANCE_TOLERANCE * max(sum(abs(t) for t in terms), 1.):
                raise ValueError(f"reactions.{rid}: no conserva el elemento {element} "
                                 f"(Σν·a = {math.fsum(terms):.6g}).")
        rx["pre_exponential_factor_SI"] = _number(rx["pre_exponential_factor_SI"], f"reactions.{rid}.k0", low=0)
        rx["activation_temperature_K"] = _number(rx["activation_temperature_K"], f"reactions.{rid}.E/R", low=0)
        rx["heat_of_reaction_J_mol"] = _number(rx["heat_of_reaction_J_mol"], f"reactions.{rid}.dH")

    # Camisa.
    j = c["jacket"]
    if not isinstance(j, dict) or j.get("mode") not in JACKET_MODES:
        raise ValueError("jacket.mode: prescribed o dynamic.")
    mode = j["mode"]
    if mode == "prescribed":
        _keys(j, {"mode"}, "jacket")
    else:
        _keys(j, {"mode", "mass_kg", "cp_J_kg_K"}, "jacket")
        for key in ("mass_kg", "cp_J_kg_K"):
            j[key] = _number(j[key], "jacket." + key, positive=True)

    # Simulación.
    sim = c["simulation"]
    _keys(sim, {"duration_s", "output_interval_s", "max_step_s", "rtol", "atol", "method", "min_temperature_K",
                "max_temperature_K"}, "simulation")
    for key in set(sim) - {"method"}:
        sim[key] = _number(sim[key], "simulation." + key, positive=True)
    if sim["method"] not in ("BDF", "Radau"):
        raise ValueError("simulation.method: BDF o Radau.")
    if not 1e-12 <= sim["rtol"] <= 1e-2 or not 1e-14 <= sim["atol"] <= 1e-2:
        raise ValueError("Tolerancias fuera del dominio numérico permitido.")
    low, high = sim["min_temperature_K"], sim["max_temperature_K"]
    if not low < high:
        raise ValueError("Intervalo térmico vacío.")
    if sim["duration_s"] / sim["output_interval_s"] > MAX_SAMPLES:
        raise ValueError("Demasiadas muestras; aumente output_interval_s.")
    if sim["duration_s"] / sim["max_step_s"] > MAX_RHS_EVALUATIONS / 10:
        raise ValueError("Demasiados pasos solicitados; aumente max_step_s.")

    # Estado inicial.
    ini = c["initial"]
    ini_keys = {"concentrations_mol_m3", "temperature_K"} | ({"jacket_temperature_K"} if mode == "dynamic" else set())
    _keys(ini, ini_keys, "initial")
    ini["concentrations_mol_m3"] = _concentration_map(ini["concentrations_mol_m3"], species, "initial.concentrations_mol_m3")
    for key in ini_keys - {"concentrations_mol_m3"}:
        ini[key] = _number(ini[key], "initial." + key, low=low, high=high)
        if not low < ini[key] < high:
            raise ValueError(f"initial.{key}: fuera del intervalo abierto de parada.")

    input_keys = COMMON_INPUTS + JACKET_INPUTS[mode]

    def check_inputs(values, partial):
        _keys(values, set() if partial else set(input_keys), "inputs", optional=input_keys if partial else ())
        for key in values:
            name = "inputs." + key
            if key == "feed_concentrations_mol_m3":
                values[key] = _concentration_map(values[key], species, name, partial=partial)
            elif key.endswith("temperature_K"):
                values[key] = _number(values[key], name, low=low, high=high)
            elif key.endswith("heat_W"):
                values[key] = _number(values[key], name)
            else:
                values[key] = _number(values[key], name, low=0)
    check_inputs(c["inputs"], False)
    if not isinstance(c["events"], list) or len(c["events"]) > MAX_EVENTS:
        raise ValueError(f"events: lista de hasta {MAX_EVENTS} cambios.")
    previous = 0.
    for event in c["events"]:
        _keys(event, {"time_s", "changes"}, "evento")
        event["time_s"] = _number(event["time_s"], "evento.time_s", positive=True, high=sim["duration_s"])
        if event["time_s"] <= previous:
            raise ValueError("Eventos con tiempos únicos y crecientes requeridos.")
        previous = event["time_s"]
        if not isinstance(event["changes"], dict) or not event["changes"]:
            raise ValueError("Evento vacío.")
        check_inputs(event["changes"], True)

    # Cotas de magnitud: tasas, calores e integrales máximos deben ser finitos.
    total_atoms = lambda conc: sum(conc[s] * sum(atoms[s].values()) for s in species)
    c_max = max(1., total_atoms(ini["concentrations_mol_m3"]))
    active = copy.deepcopy(c["inputs"])
    scenarios = []
    for change in [{}, *(e["changes"] for e in c["events"])]:
        for key, value in change.items():
            if key == "feed_concentrations_mol_m3": active[key].update(value)
            else: active[key] = value
        c_max = max(c_max, total_atoms(active["feed_concentrations_mol_m3"]))
        scenarios.append(copy.deepcopy(active))
    min_atoms = min(min((v for v in atoms[s].values() if v > 0), default=1.) for s in species)
    c_max /= min(min_atoms, 1.)
    capacity = r["density_kg_m3"] * r["cp_J_kg_K"] * r["volume_m3"]
    jcap = j["mass_kg"] * j["cp_J_kg_K"] if mode == "dynamic" else 1.
    heat_rx = 0.
    for rx in c["reactions"]:
        k_max = rx["pre_exponential_factor_SI"] * math.exp(-rx["activation_temperature_K"] / high)
        rate = k_max * c_max ** sum(rx["orders"].values())
        heat_rx += abs(rx["heat_of_reaction_J_mol"]) * rate * r["volume_m3"]
        if not math.isfinite(rate * r["volume_m3"] * sim["duration_s"]):
            raise ValueError("Tasas de reacción fuera del rango numérico.")
    span = 2 * max(abs(high - TREF), abs(low - TREF))
    for act in scenarios:
        bound = (r["density_kg_m3"] * r["cp_J_kg_K"] * act["flow_m3_s"] * span + heat_rx + r["ua_W_K"] * (high - low)
                 + abs(act["external_heat_W"]))
        jbound = (act.get("coolant_flow_kg_s", 0.) * j.get("cp_J_kg_K", 0.) * span
                  + r["ua_W_K"] * (high - low) + abs(act.get("coolant_heat_W", 0.)))
        if not all(math.isfinite(v) for v in (bound / capacity, bound * sim["duration_s"], capacity * high,
                                               jbound / jcap, jbound * sim["duration_s"], jcap * high,
                                               act["flow_m3_s"] / r["volume_m3"] * c_max * sim["duration_s"])):
            raise ValueError("Flujos o integrales fuera del rango numérico.")
    return c


# ---------------------------------------------------------------- modelo compilado

class _Model:
    """Matrices del caso validado; no se serializa."""

    def __init__(self, c):
        self.c = c
        self.species = [s["id"] for s in c["species"]]
        self.reactions = [r["id"] for r in c["reactions"]]
        self.elements = sorted({e for s in c["species"] for e in s["elements"]})
        ns, nr = len(self.species), len(self.reactions)
        self.ns, self.nr = ns, nr
        self.nu = np.zeros((ns, nr))
        self.orders = np.zeros((nr, ns))
        for j, rx in enumerate(c["reactions"]):
            for i, s in enumerate(self.species):
                self.nu[i, j] = rx["stoichiometry"].get(s, 0.)
                self.orders[j, i] = rx["orders"].get(s, 0.)
        self.k0 = np.array([rx["pre_exponential_factor_SI"] for rx in c["reactions"]])
        self.ear = np.array([rx["activation_temperature_K"] for rx in c["reactions"]])
        self.dh = np.array([rx["heat_of_reaction_J_mol"] for rx in c["reactions"]])
        self.atoms = np.array([[s["elements"].get(e, 0.) for s in c["species"]] for e in self.elements])
        r = c["reactor"]
        self.v, self.rcp, self.ua = r["volume_m3"], r["density_kg_m3"] * r["cp_J_kg_K"], r["ua_W_K"]
        self.dynamic = c["jacket"]["mode"] == "dynamic"
        self.jcp = c["jacket"]["cp_J_kg_K"] if self.dynamic else 0.
        self.jcap = c["jacket"]["mass_kg"] * self.jcp if self.dynamic else 0.
        self.nphys = ns + 1 + (1 if self.dynamic else 0)
        self.ledgers = ([f"moles_{s}_in_mol" for s in self.species] + [f"moles_{s}_out_mol" for s in self.species]
                        + [f"extent_{r}_mol" for r in self.reactions] + list(ENERGY_LEDGERS)
                        + (list(JACKET_LEDGERS) if self.dynamic else []))
        self.n = self.nphys + len(self.ledgers)
        self.it = ns  # índice de T
        self.ij = ns + 1 if self.dynamic else None
        self.l0 = self.nphys

    def feed(self, inputs):
        return np.array([inputs["feed_concentrations_mol_m3"][s] for s in self.species])

    def rates(self, conc, temperature):
        kt = self.k0 * np.exp(-self.ear / temperature)
        cpos = np.maximum(conc, 0.)
        return kt, kt * np.prod(cpos[None, :] ** self.orders, axis=1)

    def rate_derivatives(self, conc, temperature):
        """∂r/∂C (R×N) y ∂r/∂T (R) analíticos."""
        kt, rates = self.rates(conc, temperature)
        cpos = np.maximum(conc, 0.)
        drdc = np.zeros((self.nr, self.ns))
        for j in range(self.nr):
            for i in range(self.ns):
                n = self.orders[j, i]
                if n == 0:
                    continue
                others = np.prod([cpos[l] ** self.orders[j, l] for l in range(self.ns) if l != i])
                drdc[j, i] = kt[j] * n * (cpos[i] ** (n - 1) if n != 1 else 1.) * others
        return drdc, rates * self.ear / temperature ** 2

    def terms(self, state, inputs):
        conc = np.asarray(state[:self.ns], float)
        temp = float(state[self.it])
        kt, rates = self.rates(conc, temp)
        q = inputs["flow_m3_s"]
        tc = float(state[self.ij]) if self.dynamic else inputs["coolant_temperature_K"]
        t = {"rate_constants_SI": kt, "rates_mol_m3_s": rates, "molar_in_mol_s": q * self.feed(inputs),
             "molar_out_mol_s": q * conc, "extent_rates_mol_s": rates * self.v,
             "enthalpy_in_W": self.rcp * q * (inputs["feed_temperature_K"] - TREF),
             "enthalpy_out_W": self.rcp * q * (temp - TREF),
             "reaction_heat_W": float(np.dot(-self.dh, rates) * self.v),
             "jacket_heat_W": self.ua * (tc - temp), "external_heat_W": inputs["external_heat_W"],
             "jacket_temperature_K": tc}
        if self.dynamic:
            m = inputs["coolant_flow_kg_s"]
            t.update(coolant_enthalpy_in_W=m * self.jcp * (inputs["coolant_inlet_temperature_K"] - TREF),
                     coolant_enthalpy_out_W=m * self.jcp * (tc - TREF), coolant_heat_W=inputs["coolant_heat_W"])
        if not all(np.all(np.isfinite(x)) for x in t.values()):
            raise ValueError("Términos de balance no finitos.")
        return t

    def derivatives(self, state, inputs):
        t = self.terms(state, inputs)
        out = np.empty(self.n)
        out[:self.ns] = (t["molar_in_mol_s"] - t["molar_out_mol_s"] + self.nu @ t["extent_rates_mol_s"]) / self.v
        out[self.it] = (t["enthalpy_in_W"] - t["enthalpy_out_W"] + t["reaction_heat_W"] + t["jacket_heat_W"]
                        + t["external_heat_W"]) / (self.rcp * self.v)
        led = [t["molar_in_mol_s"], t["molar_out_mol_s"], t["extent_rates_mol_s"],
               [t[k[:-1] + "W"] for k in ENERGY_LEDGERS]]
        if self.dynamic:
            out[self.ij] = (t["coolant_enthalpy_in_W"] - t["coolant_enthalpy_out_W"] - t["jacket_heat_W"]
                            + t["coolant_heat_W"]) / self.jcap
            led.append([t[k[:-1] + "W"] for k in JACKET_LEDGERS])
        out[self.l0:] = np.concatenate([np.asarray(x, float) for x in led])
        return out, t

    def physical_jacobian(self, state, inputs):
        """Jacobiano analítico de (C, T[, T_c]) respecto de sí mismos."""
        conc, temp = np.asarray(state[:self.ns], float), float(state[self.it])
        drdc, drdt = self.rate_derivatives(conc, temp)
        d = inputs["flow_m3_s"] / self.v
        ns, it = self.ns, self.it
        jac = np.zeros((self.nphys, self.nphys))
        jac[:ns, :ns] = -d * np.eye(ns) + self.nu @ drdc
        jac[:ns, it] = self.nu @ drdt
        jac[it, :ns] = (-self.dh @ drdc) / self.rcp
        jac[it, it] = -d + (-self.dh @ drdt) / self.rcp - self.ua / (self.rcp * self.v)
        if self.dynamic:
            ij = self.ij
            jac[it, ij] = self.ua / (self.rcp * self.v)
            jac[ij, it] = self.ua / self.jcap
            jac[ij, ij] = -(inputs["coolant_flow_kg_s"] * self.jcp + self.ua) / self.jcap
        return jac

    def full_jacobian(self, state, inputs):
        conc, temp = np.asarray(state[:self.ns], float), float(state[self.it])
        drdc, drdt = self.rate_derivatives(conc, temp)
        q, ns, nr, it, l0 = inputs["flow_m3_s"], self.ns, self.nr, self.it, self.l0
        jac = np.zeros((self.n, self.n))
        jac[:self.nphys, :self.nphys] = self.physical_jacobian(state, inputs)
        jac[l0 + ns:l0 + 2 * ns, :ns] = q * np.eye(ns)                      # moles que salen
        jac[l0 + 2 * ns:l0 + 2 * ns + nr, :ns] = drdc * self.v                # avances
        jac[l0 + 2 * ns:l0 + 2 * ns + nr, it] = drdt * self.v
        e0 = l0 + 2 * ns + nr
        jac[e0 + 1, it] = self.rcp * q                                        # entalpía que sale
        jac[e0 + 2, :ns] = (-self.dh @ drdc) * self.v                         # calor de reacción
        jac[e0 + 2, it] = (-self.dh @ drdt) * self.v
        jac[e0 + 3, it] = -self.ua                                            # camisa → reactor
        if self.dynamic:
            jac[e0 + 3, self.ij] = self.ua
            jac[e0 + 6, self.ij] = inputs["coolant_flow_kg_s"] * self.jcp     # entalpía de servicio que sale
        return jac


def _active_inputs(c, inputs):
    active = copy.deepcopy(c["inputs"])
    for key, value in (inputs or {}).items():
        if key == "feed_concentrations_mol_m3": active[key].update(value)
        else: active[key] = value
    return active


def jacobian(config, state, inputs=None):
    """Jacobiano analítico de los estados físicos (C_1..C_N, T[, T_c]) en ``state``."""
    c = validate_reactor_v2(config)
    return _Model(c).physical_jacobian(np.asarray(state, float), _active_inputs(c, inputs))


def steady_state(config, *, guess=None, inputs=None):
    """Estacionario cercano a ``guess`` por Newton (``scipy.optimize.root``) con jacobiano analítico.

    No enumera estacionarios múltiples: devuelve la raíz a la que converge desde la
    conjetura (por defecto, el estado inicial del caso) y la clasifica con los
    autovalores del jacobiano físico.
    """
    c = validate_reactor_v2(config)
    model = _Model(c)
    if inputs:
        probe = copy.deepcopy(c)
        probe["events"] = [{"time_s": c["simulation"]["duration_s"], "changes": copy.deepcopy(inputs)}]
        validate_reactor_v2(probe)
    active = _active_inputs(c, inputs)
    if guess is None:
        ini = c["initial"]
        guess = [ini["concentrations_mol_m3"][s] for s in model.species] + [ini["temperature_K"]]
        if model.dynamic: guess.append(ini["jacket_temperature_K"])
    x0 = np.asarray(guess, float)
    if x0.shape != (model.nphys,) or not np.all(np.isfinite(x0)):
        raise ValueError(f"guess: vector de {model.nphys} valores finitos requerido.")
    pad = np.zeros(len(model.ledgers))
    fun = lambda x: model.derivatives(np.concatenate([x, pad]), active)[0][:model.nphys]
    jac = lambda x: model.physical_jacobian(x, active)
    sol = root(fun, x0, jac=jac, method="hybr", options={"xtol": 1e-13})
    x = sol.x
    residual = fun(x)
    jm = jac(x)
    # Criterio de convergencia propio: el paso de Newton restante es despreciable frente al estado.
    try:
        step = np.linalg.solve(jm, residual)
        newton_step = float(np.max(np.abs(step) / np.maximum(np.abs(x), 1.)))
    except np.linalg.LinAlgError:
        newton_step = math.inf
    eig = np.linalg.eigvals(jm)
    state = {f"concentration_{s}_mol_m3": float(x[i]) for i, s in enumerate(model.species)}
    state["temperature_K"] = float(x[model.it])
    if model.dynamic: state["jacket_temperature_K"] = float(x[model.ij])
    return {"schema_version": SCHEMA_VERSION + "/steady-state", "converged": bool(np.isfinite(newton_step) and newton_step < 1e-10),
            "message": str(sol.message), "relative_newton_step": newton_step,
            "state": state, "state_vector": x.tolist(), "residual": residual.tolist(),
            "max_abs_residual": float(np.max(np.abs(residual))), "jacobian_1_s": jm.tolist(),
            "eigenvalues_1_s": [[float(e.real), float(e.imag)] for e in eig],
            "stability": "stable" if eig.real.max() < 0 else "unstable", "inputs": active,
            "metadata": {"model_version": MODEL_VERSION, "config_sha256": _sha(c), "provenance": c["provenance"],
                         "simulation_data_kind": "synthetic"},
            "method": "Newton híbrido (MINPACK hybrj) sobre los balances físicos con jacobiano analítico; "
                      "convergido si el paso de Newton restante es < 1e-10 relativo",
            "limitations": "Una raíz por conjetura; no enumera estacionarios múltiples."}


class _Cancelled(Exception): pass
class _WorkLimit(Exception): pass


def _sha(c):
    return hashlib.sha256(json.dumps(c, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def _flat_inputs(inputs):
    out = {}
    for key, value in inputs.items():
        if key == "feed_concentrations_mol_m3":
            out.update({f"feed_concentration_{s}_mol_m3": v for s, v in value.items()})
        else:
            out[key] = value
    return out


def simulate_dynamic_reactor_v2(config, *, cancel=None):
    """Integra por segmentos entre eventos; parada terminal y diagnosticada por límites de T y T_c."""
    c = validate_reactor_v2(config)
    model = _Model(c)
    sim, ini = c["simulation"], c["initial"]
    ns, v, rcp = model.ns, model.v, model.rcp
    y = np.zeros(model.n)
    y[:ns] = [ini["concentrations_mol_m3"][s] for s in model.species]
    y[model.it] = ini["temperature_K"]
    if model.dynamic: y[model.ij] = ini["jacket_temperature_K"]
    moles0 = v * y[:ns].copy()
    atoms0 = model.atoms @ moles0
    energy0 = rcp * v * (y[model.it] - TREF)
    jenergy0 = model.jcap * (y[model.ij] - TREF) if model.dynamic else 0.
    inputs = copy.deepcopy(c["inputs"])
    series, events, diagnostics = [], [], []
    evaluations, now = 0, 0.
    status, reason = "ok", "completed"
    keys = ([f"moles_{s}" for s in model.species] + [f"element_{e}" for e in model.elements] + ["energy_reactor"]
            + (["energy_jacket", "energy_total"] if model.dynamic else []))
    worst = dict.fromkeys(keys, 0.)
    absolute = {"elements_mol": 0., "energy_J": 0.}
    min_conc = {s: float(y[i]) for i, s in enumerate(model.species)}

    def rhs(time, state):
        nonlocal evaluations
        evaluations += 1
        if cancel is not None and cancel(): raise _Cancelled()
        if evaluations > MAX_RHS_EVALUATIONS: raise _WorkLimit()
        return model.derivatives(state, inputs)[0]

    def jac(time, state):
        return model.full_jacobian(state, inputs)

    def record(time, state):
        _, t = model.derivatives(state, inputs)
        led = dict(zip(model.ledgers, map(float, state[model.l0:])))
        moles = v * np.asarray(state[:ns], float)
        n_in = np.array([led[f"moles_{s}_in_mol"] for s in model.species])
        n_out = np.array([led[f"moles_{s}_out_mol"] for s in model.species])
        ext = np.array([led[f"extent_{r}_mol"] for r in model.reactions])
        gen = model.nu @ ext
        for i, s in enumerate(model.species):
            res = moles[i] - moles0[i] - (n_in[i] - n_out[i] + gen[i])
            scale = max(abs(moles[i]), moles0[i], n_in[i], n_out[i], *(abs(model.nu[i]) * np.abs(ext)))
            worst[f"moles_{s}"] = max(worst[f"moles_{s}"], abs(res) / scale if scale > 0 else 0.)
        # Elementos: solo concentraciones y moles que cruzan la frontera (sin avances).
        atoms_now, atoms_in, atoms_out = model.atoms @ moles, model.atoms @ n_in, model.atoms @ n_out
        for k, e in enumerate(model.elements):
            res = atoms_now[k] - atoms0[k] - (atoms_in[k] - atoms_out[k])
            scale = max(abs(atoms_now[k]), atoms0[k], atoms_in[k], atoms_out[k])
            worst[f"element_{e}"] = max(worst[f"element_{e}"], abs(res) / scale if scale > 0 else 0.)
            absolute["elements_mol"] = max(absolute["elements_mol"], abs(res))
        energy = rcp * v * (float(state[model.it]) - TREF)
        flows = (led["enthalpy_in_J"] - led["enthalpy_out_J"] + led["reaction_heat_J"] + led["jacket_heat_J"]
                 + led["external_heat_J"])
        res_e = energy - energy0 - flows
        scale_e = max(abs(energy), abs(energy0), *(abs(led[x]) for x in ENERGY_LEDGERS))
        worst["energy_reactor"] = max(worst["energy_reactor"], abs(res_e) / scale_e if scale_e > 0 else 0.)
        res_total = res_e
        jenergy = None
        if model.dynamic:
            jenergy = model.jcap * (float(state[model.ij]) - TREF)
            jflows = (led["coolant_enthalpy_in_J"] - led["coolant_enthalpy_out_J"] - led["jacket_heat_J"]
                      + led["coolant_heat_J"])
            res_j = jenergy - jenergy0 - jflows
            scale_j = max(abs(jenergy), abs(jenergy0), abs(led["jacket_heat_J"]), *(abs(led[x]) for x in JACKET_LEDGERS))
            res_total = (energy + jenergy) - (energy0 + jenergy0) - (
                led["enthalpy_in_J"] - led["enthalpy_out_J"] + led["reaction_heat_J"] + led["external_heat_J"]
                + led["coolant_enthalpy_in_J"] - led["coolant_enthalpy_out_J"] + led["coolant_heat_J"])
            scale_t = max(scale_e, scale_j, abs(energy + jenergy))
            worst["energy_jacket"] = max(worst["energy_jacket"], abs(res_j) / scale_j if scale_j > 0 else 0.)
            worst["energy_total"] = max(worst["energy_total"], abs(res_total) / scale_t if scale_t > 0 else 0.)
        absolute["energy_J"] = max(absolute["energy_J"], abs(res_total))
        for i, s in enumerate(model.species):
            min_conc[s] = min(min_conc[s], float(state[i]))
        row = {"time_s": float(time)}
        row.update({f"concentration_{s}_mol_m3": float(state[i]) for i, s in enumerate(model.species)})
        row["temperature_K"] = float(state[model.it])
        row["jacket_temperature_K"] = float(t["jacket_temperature_K"])
        row.update({f"rate_{r}_mol_m3_s": float(t["rates_mol_m3_s"][j]) for j, r in enumerate(model.reactions)})
        row.update(reaction_heat_W=t["reaction_heat_W"], jacket_heat_W=t["jacket_heat_W"],
                   net_flow_enthalpy_W=t["enthalpy_in_W"] - t["enthalpy_out_W"], stored_energy_J=energy,
                   stored_jacket_energy_J=jenergy, energy_balance_error_J=res_total, **led, **_flat_inputs(inputs))
        if series and series[-1]["time_s"] == row["time_s"]: series[-1] = row
        else: series.append(row)

    limits = []
    for index, label in ((model.it, "temperature"), (model.ij, "jacket_temperature")):
        if index is None: continue
        for side in ("low", "high"):
            def fun(time, state, index=index, side=side):
                return (float(state[index]) - sim["min_temperature_K"] if side == "low"
                        else sim["max_temperature_K"] - float(state[index]))
            fun.terminal, fun.direction = True, -1
            limits.append((fun, f"{label}_{side}", index, sim["min_temperature_K" if side == "low" else "max_temperature_K"]))
    changes = {e["time_s"]: e["changes"] for e in c["events"]}
    count = int(math.floor(sim["duration_s"] / sim["output_interval_s"] + 1e-9))
    times = [i * sim["output_interval_s"] for i in range(1, count + 1) if i * sim["output_interval_s"] < sim["duration_s"]]
    times.append(sim["duration_s"])
    sample = 0
    record(0., y)
    try:
        for end in sorted({sim["duration_s"], *changes}):
            if cancel is not None and cancel(): raise _Cancelled()
            solution = solve_ivp(rhs, (now, end), y, method=sim["method"], rtol=sim["rtol"], atol=sim["atol"],
                                 max_step=sim["max_step_s"], jac=jac, events=[l[0] for l in limits], dense_output=True)
            if solution.t.size == 0 or not np.all(np.isfinite(solution.y[:, -1])):
                raise ValueError("Estado no finito.")
            now, y = float(solution.t[-1]), solution.y[:, -1].copy()
            while sample < len(times) and times[sample] <= now:
                record(times[sample], solution.sol(times[sample]) if times[sample] < now else y)
                sample += 1
            record(now, y)
            if not solution.success:
                status, reason = "error", "integration_failed"
                diagnostics.append(str(solution.message))
                break
            if solution.status == 1:
                hit = next(k for k, te in enumerate(solution.t_events) if len(te) > 0)
                _, label, index, limit = limits[hit]
                status, reason = "limit", label
                events.append({"time_s": now, "kind": "terminal_limit", "reason": label,
                               "value_K": float(y[index]), "limit_K": limit})
                diagnostics.append(f"Parada terminal: {label} con {float(y[index]):.6g} K alcanzó el límite "
                                   f"{limit:.6g} K en t={now:.6g} s; no se recorta el estado.")
                break
            if end in changes:
                for key, value in changes[end].items():
                    if key == "feed_concentrations_mol_m3": inputs[key].update(value)
                    else: inputs[key] = value
                events.append({"time_s": end, "kind": "input_change", "changes": changes[end]})
                record(end, y)
    except (_Cancelled, _WorkLimit) as exc:
        status = "cancelled" if isinstance(exc, _Cancelled) else "error"
        reason = "user_cancelled" if isinstance(exc, _Cancelled) else "evaluation_budget_exceeded"
    except (ValueError, FloatingPointError, OverflowError, ZeroDivisionError) as exc:
        status, reason = "error", "integration_failed"
        diagnostics.append(f"{type(exc).__name__}: {exc}")
    if status in ("ok", "limit") and max(worst.values()) > AUDIT_TOLERANCE:
        status, reason = "error", "balance_audit_failed"
        diagnostics.append(f"Residuo relativo de balance {max(worst.values()):.3e} > {AUDIT_TOLERANCE:g}.")
    final_keys = [f"concentration_{s}_mol_m3" for s in model.species] + ["temperature_K", "jacket_temperature_K"]
    result = {
        "schema_version": SCHEMA_VERSION, "configuration": c,
        "summary": {"success": status == "ok", "status": status, "stop_reason": reason,
                    "final_time_s": series[-1]["time_s"], "requested_duration_s": sim["duration_s"],
                    "samples": len(series), "rhs_evaluations": evaluations,
                    "final_state": {k: series[-1][k] for k in final_keys}},
        "metadata": {"model_version": MODEL_VERSION, "config_sha256": _sha(c), "provenance": c["provenance"],
                     "simulation_data_kind": "synthetic", "validation_state": "unvalidated_against_plant",
                     "numpy_version": np.__version__, "scipy_version": scipy.__version__,
                     "time_convention": "right_continuous", "solver": sim["method"], "reference_temperature_K": TREF,
                     "species": model.species, "reactions": model.reactions, "elements": model.elements,
                     "stoichiometric_matrix": model.nu.tolist(), "atom_matrix": model.atoms.tolist(),
                     "jacket_mode": c["jacket"]["mode"]},
        "audit": {"max_relative_residual": worst, "max_absolute_residual": absolute,
                  "tolerance_relative": AUDIT_TOLERANCE, "min_concentration_mol_m3": min_conc,
                  "scope": "moles por especie con avances; elementos desde concentraciones y moles que cruzan la frontera "
                           "(sin avances); energía del líquido, de la camisa y total",
                  "evaluated_at": "reported_samples_and_segment_endpoints"},
        "assumptions": ["Líquido perfectamente mezclado de volumen, densidad y Cp constantes; caudal de entrada = salida.",
                        "Reacciones irreversibles con ley de potencias (órdenes 0 o 1–3) y Arrhenius; ΔH constantes.",
                        "Camisa prescrita (T_c impuesta) o dinámica: inventario perfectamente mezclado de masa y Cp "
                        "constantes, UA constante, sin pared con capacidad propia.",
                        "Entradas por escalones continuos por la derecha; sin control automático.",
                        "Parada terminal en los límites de temperatura del líquido y de la camisa; el estado no se recorta.",
                        "Entalpía referida a 298,15 K con Cp común a alimentación y contenido; sin calor de mezcla.",
                        "Una especie consumida con orden 0 (solvente en exceso) puede volverse negativa; la auditoría "
                        "informa el mínimo de cada concentración."],
        "events": events, "diagnostics": diagnostics, "series": series,
    }
    json.dumps(result, allow_nan=False)
    return result
