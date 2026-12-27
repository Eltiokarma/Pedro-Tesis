"""Tanque agitado transitorio con reacción A→B, cinética de Arrhenius y energía acopladas.

Líquido de volumen y propiedades constantes; reacción irreversible de orden n
(1 ≤ n ≤ 3); camisa con temperatura prescrita (sin dinámica propia); calor externo
opcional. Con caudal nulo el modelo es un reactor por lotes. Las entradas cambian
por escalones continuos por la derecha. Unidades SI en todo el módulo.

    dC_A/dt = (q/V)(C_A,in − C_A) − r
    dC_B/dt = (q/V)(C_B,in − C_B) + r
    r = k0·exp(−E/(R T))·C_A^n          (E/R se da como activation_temperature_K)
    ρ Cp V dT/dt = ρ Cp q (T_in − T) + (−ΔH) r V + UA (T_c − T) + Q_ext

Los libros de moles (A, B, A+B) y de energía se integran como estados auxiliares
junto con el modelo y se auditan en cada muestra.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math

import numpy as np
import scipy
from scipy.integrate import solve_ivp
from scipy.optimize import brentq

from dynamic_network import _keys, _number

SCHEMA_VERSION = "dynamic-reactor/v1"
MODEL_VERSION = "1.0.0"
TREF = 298.15
MAX_RHS_EVALUATIONS = 200000
MAX_SAMPLES = 200000
MAX_EVENTS = 1000
AUDIT_TOLERANCE = 1e-8
CLASSIFICATIONS = ("published_reproduction", "documented_adaptation", "analytical_limit")
INPUT_KEYS = ("flow_m3_s", "feed_concentration_A_mol_m3", "feed_concentration_B_mol_m3",
              "feed_temperature_K", "coolant_temperature_K", "external_heat_W")
NC = 3  # estados físicos: C_A, C_B, T
LEDGERS = ("moles_A_in_mol", "moles_B_in_mol", "moles_A_out_mol", "moles_B_out_mol", "extent_mol",
           "enthalpy_in_J", "enthalpy_out_J", "reaction_heat_J", "jacket_heat_J", "external_heat_J")


def default_case():
    """Caso sintético de primer orden con camisa; no es un dato de planta."""
    return {
        "schema_version": SCHEMA_VERSION, "case_id": "synthetic-jacketed-cstr",
        "title": "Tanque agitado con reacción A→B de primer orden y camisa",
        "provenance": {"classification": "analytical_limit",
                       "source": "Balances propios de materia y energía; referencias algebraicas y analíticas.",
                       "notes": "Parámetros sintéticos; no son datos de planta, fabricante ni literatura."},
        "reactor": {"volume_m3": 0.1, "density_kg_m3": 1000., "cp_J_kg_K": 4000., "ua_W_K": 2000.},
        "kinetics": {"order": 1., "pre_exponential_factor_SI": 1e6, "activation_temperature_K": 6000.,
                     "heat_of_reaction_J_mol": -5e4},
        "initial": {"concentration_A_mol_m3": 0., "concentration_B_mol_m3": 0., "temperature_K": 300.},
        "inputs": {"flow_m3_s": 1e-4, "feed_concentration_A_mol_m3": 1000., "feed_concentration_B_mol_m3": 0.,
                   "feed_temperature_K": 300., "coolant_temperature_K": 300., "external_heat_W": 0.},
        "simulation": {"duration_s": 3000., "output_interval_s": 10., "max_step_s": 10., "rtol": 1e-8,
                       "atol": 1e-9, "method": "BDF", "min_temperature_K": 250., "max_temperature_K": 450.},
        "events": [],
    }


def validate_reactor(config):
    """Valida el caso completo (incluidos todos los eventos) antes de integrar."""
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            return _validate(config)
    except (FloatingPointError, OverflowError, ZeroDivisionError) as exc:
        raise ValueError("Parámetros derivados fuera del rango numérico.") from exc


def _check_inputs(values, low, high):
    """Dominio de las entradas (en sitio): temperaturas en [low, high], caudal y concentraciones ≥ 0."""
    for key, value in values.items():
        if key.endswith("temperature_K"):
            values[key] = _number(value, "inputs." + key, low=low, high=high)
        elif key == "external_heat_W":
            values[key] = _number(value, "inputs." + key)
        else:
            values[key] = _number(value, "inputs." + key, low=0)


def _validate(config):
    template = default_case()
    _keys(config, set(template), "reactor")
    c = copy.deepcopy(dict(config))
    if c["schema_version"] != SCHEMA_VERSION:
        raise ValueError(f"schema_version: se requiere {SCHEMA_VERSION}.")
    for name in ("case_id", "title"):
        if not isinstance(c[name], str) or not c[name].strip():
            raise ValueError(f"{name}: texto no vacío requerido.")
    for section in ("provenance", "reactor", "kinetics", "initial", "inputs", "simulation"):
        _keys(c[section], set(template[section]), section)
    for value in c["provenance"].values():
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Procedencia textual completa requerida.")
    if c["provenance"]["classification"] not in CLASSIFICATIONS:
        raise ValueError("Clasificación de procedencia desconocida.")
    r = c["reactor"]
    for key in ("volume_m3", "density_kg_m3", "cp_J_kg_K"):
        r[key] = _number(r[key], "reactor." + key, positive=True)
    r["ua_W_K"] = _number(r["ua_W_K"], "reactor.ua_W_K", low=0)
    k = c["kinetics"]
    k["order"] = _number(k["order"], "kinetics.order", low=1, high=3)
    k["pre_exponential_factor_SI"] = _number(k["pre_exponential_factor_SI"], "kinetics.pre_exponential_factor_SI", low=0)
    k["activation_temperature_K"] = _number(k["activation_temperature_K"], "kinetics.activation_temperature_K", low=0)
    k["heat_of_reaction_J_mol"] = _number(k["heat_of_reaction_J_mol"], "kinetics.heat_of_reaction_J_mol")
    sim = c["simulation"]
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
    ini = c["initial"]
    for key in ("concentration_A_mol_m3", "concentration_B_mol_m3"):
        ini[key] = _number(ini[key], "initial." + key, low=0)
    ini["temperature_K"] = _number(ini["temperature_K"], "initial.temperature_K", low=low, high=high)
    if not low < ini["temperature_K"] < high:
        raise ValueError("Temperatura inicial fuera del intervalo abierto de parada.")

    def check_inputs(values):
        _check_inputs(values, low, high)
    check_inputs(c["inputs"])
    if not isinstance(c["events"], list) or len(c["events"]) > MAX_EVENTS:
        raise ValueError(f"events: lista de hasta {MAX_EVENTS} cambios.")
    previous = 0.
    for event in c["events"]:
        _keys(event, {"time_s", "changes"}, "evento")
        event["time_s"] = _number(event["time_s"], "evento.time_s", positive=True, high=sim["duration_s"])
        if event["time_s"] <= previous:
            raise ValueError("Eventos con tiempos únicos y crecientes requeridos.")
        previous = event["time_s"]
        _keys(event["changes"], set(), "evento.changes", optional=INPUT_KEYS)
        if not event["changes"]:
            raise ValueError("Evento vacío.")
        check_inputs(event["changes"])
    # Cotas de magnitud: la tasa máxima posible y las integrales deben ser finitas.
    active = dict(c["inputs"])
    c_max = max(ini["concentration_A_mol_m3"] + ini["concentration_B_mol_m3"], active["feed_concentration_A_mol_m3"])
    for event in c["events"]:
        c_max = max(c_max, event["changes"].get("feed_concentration_A_mol_m3", 0.))
    k_max = k["pre_exponential_factor_SI"] * math.exp(-k["activation_temperature_K"] / high)
    rate_max = k_max * max(c_max, 1.) ** k["order"]
    capacity = r["density_kg_m3"] * r["cp_J_kg_K"] * r["volume_m3"]
    for change in [{}, *(e["changes"] for e in c["events"])]:
        active.update(change)
        bound = (r["density_kg_m3"] * r["cp_J_kg_K"] * active["flow_m3_s"] * 2 * max(abs(high - TREF), abs(low - TREF))
                 + abs(k["heat_of_reaction_J_mol"]) * rate_max * r["volume_m3"]
                 + r["ua_W_K"] * (high - low) + abs(active["external_heat_W"]))
        if not all(math.isfinite(v) for v in (bound / capacity, bound * sim["duration_s"], capacity * high,
                                               active["flow_m3_s"] / r["volume_m3"] * c_max * sim["duration_s"])):
            raise ValueError("Flujos o integrales fuera del rango numérico.")
    return c


def _rate_constant(c, temperature):
    k = c["kinetics"]
    return k["pre_exponential_factor_SI"] * math.exp(-k["activation_temperature_K"] / temperature)


def _terms(c, state, inputs):
    """Términos de los balances en el estado dado (SI)."""
    r, k = c["reactor"], c["kinetics"]
    ca, cb, temp = float(state[0]), float(state[1]), float(state[2])
    kt = _rate_constant(c, temp)
    rate = kt * max(ca, 0.) ** k["order"]
    q, v, rcp = inputs["flow_m3_s"], r["volume_m3"], r["density_kg_m3"] * r["cp_J_kg_K"]
    t = {"rate_constant_SI": kt, "reaction_rate_mol_m3_s": rate,
         "molar_A_in_mol_s": q * inputs["feed_concentration_A_mol_m3"],
         "molar_B_in_mol_s": q * inputs["feed_concentration_B_mol_m3"],
         "molar_A_out_mol_s": q * ca, "molar_B_out_mol_s": q * cb, "extent_rate_mol_s": rate * v,
         "enthalpy_in_W": rcp * q * (inputs["feed_temperature_K"] - TREF),
         "enthalpy_out_W": rcp * q * (temp - TREF),
         "reaction_heat_W": -k["heat_of_reaction_J_mol"] * rate * v,
         "jacket_heat_W": r["ua_W_K"] * (inputs["coolant_temperature_K"] - temp),
         "external_heat_W": inputs["external_heat_W"]}
    if not all(math.isfinite(x) for x in t.values()):
        raise ValueError("Términos de balance no finitos.")
    return t


def _derivatives(c, state, inputs):
    t = _terms(c, state, inputs)
    v = c["reactor"]["volume_m3"]
    capacity = c["reactor"]["density_kg_m3"] * c["reactor"]["cp_J_kg_K"] * v
    power = t["enthalpy_in_W"] - t["enthalpy_out_W"] + t["reaction_heat_W"] + t["jacket_heat_W"] + t["external_heat_W"]
    return np.array([(t["molar_A_in_mol_s"] - t["molar_A_out_mol_s"] - t["extent_rate_mol_s"]) / v,
                     (t["molar_B_in_mol_s"] - t["molar_B_out_mol_s"] + t["extent_rate_mol_s"]) / v,
                     power / capacity,
                     t["molar_A_in_mol_s"], t["molar_B_in_mol_s"], t["molar_A_out_mol_s"], t["molar_B_out_mol_s"],
                     t["extent_rate_mol_s"], t["enthalpy_in_W"], t["enthalpy_out_W"], t["reaction_heat_W"],
                     t["jacket_heat_W"], t["external_heat_W"]]), t


def _rate_derivatives(c, state):
    k = c["kinetics"]
    ca, temp = max(float(state[0]), 0.), float(state[2])
    n, kt = k["order"], _rate_constant(c, temp)
    drdc = n * kt * ca ** (n - 1) if ca > 0 else (kt if n == 1 else 0.)
    return drdc, kt * k["activation_temperature_K"] / temp ** 2 * ca ** n


def jacobian(c, state, inputs):
    """Jacobiano analítico 2×2 de (C_A, T); C_B no retroalimenta y aporta el autovalor −q/V."""
    r = c["reactor"]
    d = inputs["flow_m3_s"] / r["volume_m3"]
    beta = -c["kinetics"]["heat_of_reaction_J_mol"] / (r["density_kg_m3"] * r["cp_J_kg_K"])
    gamma = r["ua_W_K"] / (r["density_kg_m3"] * r["cp_J_kg_K"] * r["volume_m3"])
    drdc, drdt = _rate_derivatives(c, state)
    return np.array([[-d - drdc, -drdt], [beta * drdc, -d - gamma + beta * drdt]])


def _full_jacobian(c, state, inputs):
    """Jacobiano analítico del sistema aumentado (estados físicos y libros de auditoría)."""
    r = c["reactor"]
    q, v = inputs["flow_m3_s"], r["volume_m3"]
    rcp, dh = r["density_kg_m3"] * r["cp_J_kg_K"], c["kinetics"]["heat_of_reaction_J_mol"]
    drdc, drdt = _rate_derivatives(c, state)
    d = q / v
    jac = np.zeros((NC + len(LEDGERS), NC + len(LEDGERS)))
    jac[0, 0], jac[0, 2] = -d - drdc, -drdt
    jac[1, 0], jac[1, 1], jac[1, 2] = drdc, -d, drdt
    jac[2, 0], jac[2, 2] = -dh / rcp * drdc, -d - r["ua_W_K"] / (rcp * v) - dh / rcp * drdt
    jac[5, 0], jac[6, 1] = q, q
    jac[7, 0], jac[7, 2] = drdc * v, drdt * v
    jac[9, 2] = rcp * q
    jac[10, 0], jac[10, 2] = -dh * v * drdc, -dh * v * drdt
    jac[11, 2] = -r["ua_W_K"]
    return jac


def _concentration_given_temperature(c, temperature, inputs):
    """C_A estacionario a T fija: raíz única de (q/V)(C_in − C) = k C^n en [0, C_in]."""
    d = inputs["flow_m3_s"] / c["reactor"]["volume_m3"]
    cin, n, kt = inputs["feed_concentration_A_mol_m3"], c["kinetics"]["order"], _rate_constant(c, temperature)
    if d == 0:
        return 0. if kt > 0 else None
    if cin == 0 or kt == 0:
        return cin
    if n == 1:
        return d * cin / (d + kt)
    return brentq(lambda x: d * (cin - x) - kt * x ** n, 0., cin, xtol=1e-14 * cin, rtol=4 * np.finfo(float).eps)


def steady_states(config, *, inputs=None, temperature_range_K=None, grid_points=20001):
    """Enumera los estacionarios por brentq sobre el balance de energía con C_A eliminado.

    El barrido usa una malla uniforme en T; raíces tangentes (dobles) o separadas por
    menos de un paso de malla pueden no detectarse. Clasifica con autovalores del
    jacobiano analítico 2×2 de (C_A, T). No usa el integrador.
    """
    c = validate_reactor(config)
    active = dict(c["inputs"])
    if inputs:
        _keys(inputs, set(), "inputs", optional=INPUT_KEYS)
        overrides = dict(inputs)
        _check_inputs(overrides, c["simulation"]["min_temperature_K"], c["simulation"]["max_temperature_K"])
        active.update(overrides)
    low, high = temperature_range_K or (c["simulation"]["min_temperature_K"], c["simulation"]["max_temperature_K"])
    low, high = _number(low, "temperature_range_K", positive=True), _number(high, "temperature_range_K", positive=True)
    if not low < high or not isinstance(grid_points, int) or not 3 <= grid_points <= 10**6:
        raise ValueError("Intervalo de búsqueda o malla inválidos.")
    if active["flow_m3_s"] == 0 and c["reactor"]["ua_W_K"] == 0:
        raise ValueError("Lote adiabático: no hay estacionarios aislados en temperatura.")
    r, k = c["reactor"], c["kinetics"]
    rcp, v = r["density_kg_m3"] * r["cp_J_kg_K"], r["volume_m3"]

    def energy(temperature):
        ca = _concentration_given_temperature(c, temperature, active)
        rate = _rate_constant(c, temperature) * ca ** k["order"]
        return (rcp * active["flow_m3_s"] * (active["feed_temperature_K"] - temperature)
                - k["heat_of_reaction_J_mol"] * rate * v + r["ua_W_K"] * (active["coolant_temperature_K"] - temperature)
                + active["external_heat_W"])

    grid = np.linspace(low, high, grid_points)
    values = [energy(t) for t in grid]
    roots = []
    for i in range(grid_points - 1):
        if values[i] == 0:
            roots.append(float(grid[i]))
        elif values[i] * values[i + 1] < 0:
            roots.append(float(brentq(energy, grid[i], grid[i + 1], xtol=1e-12, rtol=4 * np.finfo(float).eps)))
    if values[-1] == 0:
        roots.append(float(grid[-1]))
    d = active["flow_m3_s"] / v
    out = []
    for temperature in roots:
        ca = _concentration_given_temperature(c, temperature, active)
        cb = (active["feed_concentration_B_mol_m3"] + active["feed_concentration_A_mol_m3"] - ca) if d > 0 else None
        jac = jacobian(c, [ca, 0., temperature], active)
        eig = np.linalg.eigvals(jac)
        real = eig.real
        kind = ("saddle" if real.min() < 0 < real.max() else "focus" if abs(eig.imag).max() > 0 else "node")
        out.append({"temperature_K": temperature, "concentration_A_mol_m3": float(ca),
                    "concentration_B_mol_m3": None if cb is None else float(cb),
                    "jacobian_1_s": jac.tolist(), "trace_1_s": float(np.trace(jac)), "determinant_1_s2": float(np.linalg.det(jac)),
                    "eigenvalues_1_s": [[float(e.real), float(e.imag)] for e in eig],
                    "stability": "stable" if real.max() < 0 else "unstable", "type": kind})
    return {"schema_version": SCHEMA_VERSION + "/steady-states", "inputs": active,
            "temperature_range_K": [low, high], "grid_points": grid_points, "steady_states": out,
            "metadata": {"model_version": MODEL_VERSION, "config_sha256": _sha(c), "provenance": c["provenance"],
                         "simulation_data_kind": "synthetic"},
            "method": "brentq sobre el balance de energía con C_A(T) eliminado; jacobiano analítico 2×2",
            "limitations": "Raíces tangentes o más cercanas que el paso de malla pueden omitirse."}


class _Cancelled(Exception): pass
class _WorkLimit(Exception): pass


def _sha(c):
    return hashlib.sha256(json.dumps(c, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def simulate_dynamic_reactor(config, *, cancel=None):
    """Integra por segmentos entre eventos; parada terminal y diagnosticada por límites de T."""
    c = validate_reactor(config)
    sim, r = c["simulation"], c["reactor"]
    v, rcp = r["volume_m3"], r["density_kg_m3"] * r["cp_J_kg_K"]
    ini = c["initial"]
    y = np.array([ini["concentration_A_mol_m3"], ini["concentration_B_mol_m3"], ini["temperature_K"], *[0.] * len(LEDGERS)])
    moles0 = (v * y[0], v * y[1])
    energy0 = rcp * v * (y[2] - TREF)
    inputs = dict(c["inputs"])
    series, events, diagnostics = [], [], []
    evaluations, now = 0, 0.
    status, reason = "ok", "completed"
    worst = {"moles_A": 0., "moles_B": 0., "moles_total": 0., "energy": 0.}
    absolute = {"moles_total_mol": 0., "energy_J": 0.}
    min_ca = float(y[0])

    def rhs(time, state):
        nonlocal evaluations
        evaluations += 1
        if cancel is not None and cancel(): raise _Cancelled()
        if evaluations > MAX_RHS_EVALUATIONS: raise _WorkLimit()
        return _derivatives(c, state, inputs)[0]

    def jac(time, state):
        return _full_jacobian(c, state, inputs)

    def record(time, state):
        nonlocal min_ca
        _, t = _derivatives(c, state, inputs)
        led = dict(zip(LEDGERS, map(float, state[NC:])))
        na, nb = v * float(state[0]), v * float(state[1])
        res_a = na - moles0[0] - (led["moles_A_in_mol"] - led["moles_A_out_mol"] - led["extent_mol"])
        res_b = nb - moles0[1] - (led["moles_B_in_mol"] - led["moles_B_out_mol"] + led["extent_mol"])
        res_t = res_a + res_b
        energy = rcp * v * (float(state[2]) - TREF)
        flows = led["enthalpy_in_J"] - led["enthalpy_out_J"] + led["reaction_heat_J"] + led["jacket_heat_J"] + led["external_heat_J"]
        res_e = energy - energy0 - flows
        scale_a = max(abs(na), moles0[0], led["moles_A_in_mol"], led["moles_A_out_mol"], led["extent_mol"])
        scale_b = max(abs(nb), moles0[1], led["moles_B_in_mol"], led["moles_B_out_mol"], led["extent_mol"])
        scale_e = max(abs(energy), abs(energy0), *(abs(led[x]) for x in LEDGERS[5:]))
        for key, res, scale in (("moles_A", res_a, scale_a), ("moles_B", res_b, scale_b),
                                ("moles_total", res_t, max(scale_a, scale_b)), ("energy", res_e, scale_e)):
            worst[key] = max(worst[key], abs(res) / scale if scale > 0 else 0.)
        absolute["moles_total_mol"] = max(absolute["moles_total_mol"], abs(res_t))
        absolute["energy_J"] = max(absolute["energy_J"], abs(res_e))
        min_ca = min(min_ca, float(state[0]))
        row = {"time_s": float(time), "concentration_A_mol_m3": float(state[0]),
               "concentration_B_mol_m3": float(state[1]), "temperature_K": float(state[2]),
               "rate_constant_SI": t["rate_constant_SI"], "reaction_rate_mol_m3_s": t["reaction_rate_mol_m3_s"],
               "reaction_heat_W": t["reaction_heat_W"], "jacket_heat_W": t["jacket_heat_W"],
               "net_flow_enthalpy_W": t["enthalpy_in_W"] - t["enthalpy_out_W"],
               "stored_energy_J": energy, "mole_balance_error_mol": res_t, "energy_balance_error_J": res_e,
               **led, **inputs}
        if series and series[-1]["time_s"] == row["time_s"]: series[-1] = row
        else: series.append(row)

    def lower(time, state): return float(state[2]) - sim["min_temperature_K"]
    def upper(time, state): return sim["max_temperature_K"] - float(state[2])
    for fun in (lower, upper): fun.terminal, fun.direction = True, -1
    changes = {e["time_s"]: e["changes"] for e in c["events"]}
    count = int(math.floor(sim["duration_s"] / sim["output_interval_s"] + 1e-9))
    times = [i * sim["output_interval_s"] for i in range(1, count + 1) if i * sim["output_interval_s"] < sim["duration_s"]]
    times.append(sim["duration_s"])
    sample = 0
    atol = sim["atol"]
    record(0., y)
    try:
        for end in sorted({sim["duration_s"], *changes}):
            if cancel is not None and cancel(): raise _Cancelled()
            solution = solve_ivp(rhs, (now, end), y, method=sim["method"], rtol=sim["rtol"], atol=atol,
                                 max_step=sim["max_step_s"], jac=jac, events=[lower, upper], dense_output=True)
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
                low_hit = len(solution.t_events[0]) > 0
                status, reason = "limit", "temperature_low" if low_hit else "temperature_high"
                limit = sim["min_temperature_K"] if low_hit else sim["max_temperature_K"]
                events.append({"time_s": now, "kind": "terminal_limit", "reason": reason,
                               "temperature_K": float(y[2]), "limit_K": limit})
                diagnostics.append(f"Parada terminal: T={float(y[2]):.6g} K alcanzó el límite {limit:.6g} K "
                                   f"en t={now:.6g} s; no se recorta el estado.")
                break
            if end in changes:
                inputs.update(changes[end])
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
    result = {
        "schema_version": SCHEMA_VERSION, "configuration": c,
        "summary": {"success": status == "ok", "status": status, "stop_reason": reason,
                    "final_time_s": series[-1]["time_s"], "requested_duration_s": sim["duration_s"],
                    "samples": len(series), "rhs_evaluations": evaluations,
                    "final_state": {k: series[-1][k] for k in ("concentration_A_mol_m3", "concentration_B_mol_m3", "temperature_K")}},
        "metadata": {"model_version": MODEL_VERSION, "config_sha256": _sha(c), "provenance": c["provenance"],
                     "simulation_data_kind": "synthetic", "validation_state": "unvalidated_against_plant",
                     "numpy_version": np.__version__, "scipy_version": scipy.__version__,
                     "time_convention": "right_continuous", "solver": sim["method"], "reference_temperature_K": TREF},
        "audit": {"max_relative_residual": worst, "max_absolute_residual": absolute,
                  "tolerance_relative": AUDIT_TOLERANCE, "min_concentration_A_mol_m3": min_ca,
                  "scope": "moles de A, de B y A+B; energía sensible del líquido con entalpías de entrada y salida, "
                           "calor de reacción, camisa y calor externo",
                  "evaluated_at": "reported_samples_and_segment_endpoints"},
        "assumptions": ["Líquido perfectamente mezclado de volumen, densidad y Cp constantes; caudal de entrada = salida.",
                        "Reacción irreversible A→B de orden 1 ≤ n ≤ 3 en A con Arrhenius; ΔH constante.",
                        "Camisa de temperatura prescrita y UA constante; sin dinámica de camisa ni de pared.",
                        "Entradas por escalones continuos por la derecha; sin control automático.",
                        "Parada terminal en los límites de temperatura; el estado nunca se recorta.",
                        "Entalpía referida a 298,15 K con Cp común a alimentación y contenido; sin calor de mezcla."],
        "events": events, "diagnostics": diagnostics, "series": series,
    }
    json.dumps(result, allow_nan=False)
    return result
