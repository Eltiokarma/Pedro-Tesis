"""Atmospheric tanks whose discharges are set by their own hydrostatic level.

All units are SI. One incompressible liquid with common constant rho/Cp; each
tank is well mixed and has a constant cross-section, so h = m/(rho*A). Outlets
are free discharges (orifice q = a*sqrt(2*g*h) or linear q = h/R) that do not
depend on the downstream level: no submerged orifices, no reverse flow, no
algebraic hydraulic network. Pumps impose volumetric flows from boundary
sources and split them among tanks. The model is an explicit ODE (no DAE).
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

SCHEMA_VERSION = "dynamic-gravity-network/v1"
MODEL_VERSION = "1.0.0"
REFERENCE_TEMPERATURE_K = 273.15
MAX_TANKS = 32
MAX_CONNECTIONS = 128
MAX_EVENTS = 1000
MAX_SAMPLES = 20000
MAX_RHS_EVALUATIONS = 200000
SPLIT_TOLERANCE = 1e-12
CLASSIFICATIONS = {"published_reproduction", "documented_adaptation", "analytical_limit"}


class _Cancelled(Exception):
    pass


class _WorkLimit(Exception):
    pass


def _text(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name}: texto no vacío requerido.")
    return value


def _split(value, name, tanks):
    """Pump split {tank_id: fraction}; fractions in [0, 1] summing to one."""
    if not isinstance(value, Mapping) or not value or len(value) > MAX_TANKS:
        raise ValueError(f"{name}: reparto no vacío {{tanque: fracción}} requerido.")
    result = {}
    for target, fraction in value.items():
        if not isinstance(target, str) or target not in tanks:
            raise ValueError(f"{name}: destino inexistente {target!r}; debe ser un tanque.")
        result[target] = _number(fraction, f"{name}.{target}", low=0, high=1)
    total = math.fsum(result.values())
    if abs(total - 1.0) > SPLIT_TOLERANCE:
        raise ValueError(f"{name}: las fracciones suman {total:.15g}, no 1.")
    return result


def validate_gravity_network(config):
    """Return a validated deep copy; unknown fields and inconsistent graphs fail."""
    _keys(config, {"schema_version", "case_id", "title", "provenance", "fluid", "gravity_m_s2",
                   "tanks", "sources", "pumps", "outlets", "simulation", "events"}, "caso")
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
              "min_temperature_K", "max_temperature_K"}, "simulation")
    for key in set(s) - {"method"}:
        s[key] = _number(s[key], "simulation." + key, positive=True)
    if s["method"] not in ("BDF", "Radau"):
        raise ValueError("simulation.method: BDF o Radau.")
    if not 1e-13 <= s["rtol"] <= 1e-2 or not 1e-16 <= s["atol"] <= 1e-2:
        raise ValueError("Tolerancias fuera del dominio numérico admitido.")
    lo, hi = s["min_temperature_K"], s["max_temperature_K"]
    if not lo < hi:
        raise ValueError("Intervalo de temperatura vacío.")
    if s["duration_s"] / s["output_interval_s"] + len(c["events"] if isinstance(c["events"], list) else []) + 2 > MAX_SAMPLES:
        raise ValueError("Demasiadas muestras de salida.")
    if s["duration_s"] / s["max_step_s"] > MAX_RHS_EVALUATIONS / 10:
        raise ValueError("El paso máximo exige demasiadas evaluaciones.")
    _items(c["tanks"], "tanks", MAX_TANKS, nonempty=True)
    _items(c["sources"], "sources", MAX_CONNECTIONS)
    _items(c["pumps"], "pumps", MAX_CONNECTIONS)
    _items(c["outlets"], "outlets", MAX_CONNECTIONS)
    ids = set()

    def unique(item, section):
        identifier = _identifier(item["id"], section + ".id")
        if identifier in ids:
            raise ValueError(f"Identificador duplicado: {identifier}.")
        ids.add(identifier)
        return identifier

    for tank in c["tanks"]:
        _keys(tank, {"id", "area_m2", "initial_level_m", "min_level_m", "max_level_m",
                     "initial_temperature_K", "initial_tracer_mass_fraction"}, "tanks")
        identifier = unique(tank, "tanks")
        for key in ("area_m2", "initial_level_m", "min_level_m", "max_level_m", "initial_temperature_K"):
            tank[key] = _number(tank[key], identifier + "." + key, positive=True)
        if not tank["min_level_m"] < tank["initial_level_m"] < tank["max_level_m"]:
            raise ValueError(f"{identifier}: nivel inicial fuera del intervalo abierto (mínimo, máximo).")
        if not lo < tank["initial_temperature_K"] < hi:
            raise ValueError(f"{identifier}: temperatura inicial fuera del intervalo abierto.")
        tank["initial_tracer_mass_fraction"] = _number(tank["initial_tracer_mass_fraction"],
                                                       identifier + ".tracer", low=0, high=1)
        if not math.isfinite(tank["max_level_m"] * tank["area_m2"] * c["fluid"]["density_kg_m3"]
                             * c["fluid"]["cp_J_kg_K"] * hi):
            raise ValueError(f"{identifier}: dominio físico fuera del rango numérico.")
    tanks = {tank["id"] for tank in c["tanks"]}
    for source in c["sources"]:
        _keys(source, {"id", "temperature_K", "tracer_mass_fraction"}, "sources")
        identifier = unique(source, "sources")
        source["temperature_K"] = _number(source["temperature_K"], identifier + ".temperature_K", low=lo, high=hi)
        source["tracer_mass_fraction"] = _number(source["tracer_mass_fraction"], identifier + ".tracer", low=0, high=1)
    sources = {source["id"] for source in c["sources"]}
    for pump in c["pumps"]:
        _keys(pump, {"id", "source", "volumetric_flow_m3_s", "split"}, "pumps")
        identifier = unique(pump, "pumps")
        if not isinstance(pump["source"], str) or pump["source"] not in sources:
            raise ValueError(f"{identifier}: la bomba debe aspirar de una fuente declarada.")
        pump["volumetric_flow_m3_s"] = _number(pump["volumetric_flow_m3_s"], identifier + ".volumetric_flow_m3_s", low=0)
        pump["split"] = _split(pump["split"], identifier + ".split", tanks)
    for outlet in c["outlets"]:
        if not isinstance(outlet, Mapping) or outlet.get("law") not in ("orifice", "linear"):
            raise ValueError("outlets: law debe ser orifice o linear.")
        parameter = "effective_area_m2" if outlet["law"] == "orifice" else "resistance_s_m2"
        _keys(outlet, {"id", "source", "target", "law", parameter}, "outlets")
        identifier = unique(outlet, "outlets")
        if not isinstance(outlet["source"], str) or outlet["source"] not in tanks:
            raise ValueError(f"{identifier}: la descarga debe salir de un tanque declarado.")
        target = outlet["target"]
        if target is not None and (not isinstance(target, str) or target not in tanks):
            raise ValueError(f"{identifier}: destino inexistente; use un tanque o null (exterior).")
        if target == outlet["source"]:
            raise ValueError(f"{identifier}: autoconexión de un tanque consigo mismo.")
        outlet[parameter] = _number(outlet[parameter], identifier + "." + parameter, positive=True)
    _items(c["events"], "events", MAX_EVENTS)
    allowed = {"pumps": {"volumetric_flow_m3_s", "split"}, "sources": {"temperature_K", "tracer_mass_fraction"}}
    section_ids = {"pumps": {p["id"] for p in c["pumps"]}, "sources": sources}
    previous = 0.0
    for event in c["events"]:
        _keys(event, {"time_s", "changes"}, "evento")
        event["time_s"] = _number(event["time_s"], "evento.time_s", positive=True, high=s["duration_s"])
        if event["time_s"] <= previous:
            raise ValueError("Los eventos deben tener tiempos únicos crecientes mayores que cero.")
        previous = event["time_s"]
        _keys(event["changes"], set(), "evento.changes", optional=allowed)
        if not event["changes"]:
            raise ValueError("Evento vacío.")
        for section, updates in event["changes"].items():
            _keys(updates, set(), "evento." + section, optional=section_ids[section])
            if not updates:
                raise ValueError("Grupo de cambios vacío.")
            for identifier, values in updates.items():
                _keys(values, set(), "evento." + identifier, optional=allowed[section])
                if not values:
                    raise ValueError("Cambio vacío.")
                for key, value in values.items():
                    name = "evento." + identifier + "." + key
                    if key == "split":
                        values[key] = _split(value, name, tanks)
                    elif key == "temperature_K":
                        values[key] = _number(value, name, low=lo, high=hi)
                    elif key == "tracer_mass_fraction":
                        values[key] = _number(value, name, low=0, high=1)
                    else:
                        values[key] = _number(value, name, low=0)
    try:
        state = _initial_state(c)
        if not np.all(np.isfinite(state)):
            raise ValueError("Inventario inicial fuera del rango numérico.")
        check = copy.deepcopy(c)
        _rates(check, state)
        for event in c["events"]:
            _apply_changes(check, event["changes"])
            _rates(check, state)
    except (OverflowError, FloatingPointError) as exc:
        raise ValueError("Escalas físicas no representables numéricamente.") from exc
    return c


def _apply_changes(case, changes):
    for section, updates in changes.items():
        by_id = {item["id"]: item for item in case[section]}
        for identifier, values in updates.items():
            by_id[identifier].update(copy.deepcopy(values))


def _initial_state(case):
    rho, cp = case["fluid"]["density_kg_m3"], case["fluid"]["cp_J_kg_K"]
    rows = []
    for tank in case["tanks"]:
        mass = rho * tank["area_m2"] * tank["initial_level_m"]
        rows.append([mass, mass * cp * (tank["initial_temperature_K"] - REFERENCE_TEMPERATURE_K),
                     mass * tank["initial_tracer_mass_fraction"]])
    return np.array(rows, dtype=float).reshape(-1)


def _physical(case, state):
    inventory = np.asarray(state[:3 * len(case["tanks"])], dtype=float).reshape((-1, 3))
    mass = inventory[:, 0]
    if np.any(mass <= 0) or not np.all(np.isfinite(inventory)):
        raise FloatingPointError("Inventario no representable (masa no positiva o no finita).")
    rho, cp = case["fluid"]["density_kg_m3"], case["fluid"]["cp_J_kg_K"]
    area = np.array([tank["area_m2"] for tank in case["tanks"]])
    level = mass / (rho * area)
    temperature = REFERENCE_TEMPERATURE_K + inventory[:, 1] / (mass * cp)
    tracer = inventory[:, 2] / mass
    return inventory, level, temperature, tracer


def outlet_flow(outlet, level, gravity):
    """Free-discharge volumetric flow (m3/s) from the donor level only."""
    head = max(float(level), 0.0)
    if outlet["law"] == "orifice":
        return outlet["effective_area_m2"] * math.sqrt(2.0 * gravity * head)
    return head / outlet["resistance_s_m2"]


def _transfers(case, level):
    """Every directed transfer once: (id, kind, donor, receiver, volumetric flow)."""
    result = []
    for pump in case["pumps"]:
        for target, fraction in pump["split"].items():
            result.append((f"{pump['id']}->{target}", "pump_branch", pump["source"], target,
                           pump["volumetric_flow_m3_s"] * fraction))
    index = {tank["id"]: i for i, tank in enumerate(case["tanks"])}
    for outlet in case["outlets"]:
        result.append((outlet["id"], "outlet_" + outlet["law"], outlet["source"], outlet["target"],
                       outlet_flow(outlet, level[index[outlet["source"]]], case["gravity_m_s2"])))
    return result


def _rates(case, state, *, with_ports=False):
    """Assemble each transfer ONCE and scatter equal/opposite fluxes.

    Columns: mass (kg/s), sensible energy (W), tracer (kg/s). The external
    ledger only sees boundary ports (pump suctions and discharges to outside).
    """
    inventory, level, temperature, tracer = _physical(case, state)
    index = {tank["id"]: i for i, tank in enumerate(case["tanks"])}
    sources = {source["id"]: source for source in case["sources"]}
    rho, cp = case["fluid"]["density_kg_m3"], case["fluid"]["cp_J_kg_K"]
    rates = np.zeros_like(inventory)
    external, absolute = np.zeros(3), np.zeros(3)
    ports = []
    for identifier, kind, donor, receiver, flow in _transfers(case, level):
        if donor in index:
            t, z = float(temperature[index[donor]]), float(tracer[index[donor]])
        else:
            t, z = sources[donor]["temperature_K"], sources[donor]["tracer_mass_fraction"]
        mass_flow = rho * flow
        flux = np.zeros(3) if mass_flow == 0 else np.array(
            [mass_flow, mass_flow * cp * (t - REFERENCE_TEMPERATURE_K), mass_flow * z])
        if not np.all(np.isfinite(flux)):
            raise FloatingPointError("Transporte por puerto fuera del rango numérico.")
        if donor in index:
            rates[index[donor]] -= flux
        else:
            external += flux
            absolute += np.abs(flux)
        if receiver is not None:
            rates[index[receiver]] += flux
        else:
            external -= flux
            absolute += np.abs(flux)
        if with_ports:
            ports.append({"id": identifier, "kind": kind, "source": donor, "target": receiver,
                          "volumetric_flow_m3_s": float(flow), "mass_flow_kg_s": float(flux[0]),
                          "energy_flow_W": float(flux[1]), "tracer_flow_kg_s": float(flux[2]),
                          "donor_temperature_K": t, "donor_tracer_mass_fraction": z})
    return rates, external, absolute, ports


def steady_levels(config):
    """Closed-form steady levels (m) for the initial pump settings.

    Tanks are solved in topological order of the gravity outlets: total inflow
    Q = sum(a_k)*sqrt(2 g h) + h*sum(1/R_k), a quadratic in sqrt(h). Cycles and
    tanks with inflow but no outlet raise ValueError; the declared level limits
    are not applied, so a returned level may lie outside [min, max].
    """
    c = validate_gravity_network(config)
    g = c["gravity_m_s2"]
    inflow = {tank["id"]: 0.0 for tank in c["tanks"]}
    for pump in c["pumps"]:
        for target, fraction in pump["split"].items():
            inflow[target] += pump["volumetric_flow_m3_s"] * fraction
    outlets = {tank["id"]: [o for o in c["outlets"] if o["source"] == tank["id"]] for tank in c["tanks"]}
    upstream = {tank["id"]: {o["source"] for o in c["outlets"] if o["target"] == tank["id"]} for tank in c["tanks"]}
    levels, pending = {}, [tank["id"] for tank in c["tanks"]]
    while pending:
        ready = [t for t in pending if upstream[t] <= levels.keys()]
        if not ready:
            raise ValueError("Las descargas por gravedad forman un ciclo; no hay solución estacionaria cerrada.")
        for tank in ready:
            pending.remove(tank)
            q = inflow[tank] + math.fsum(outlet_flow(o, levels[o["source"]], g)
                                         for o in c["outlets"] if o["target"] == tank)
            orifice = math.fsum(o["effective_area_m2"] for o in outlets[tank] if o["law"] == "orifice") * math.sqrt(2 * g)
            linear = math.fsum(1.0 / o["resistance_s_m2"] for o in outlets[tank] if o["law"] == "linear")
            if q == 0:
                levels[tank] = 0.0
                continue
            if orifice == 0 and linear == 0:
                raise ValueError(f"{tank}: recibe caudal y no tiene descarga; no existe estado estacionario.")
            if linear == 0:
                root = q / orifice
            else:
                root = 2 * q / (orifice + math.sqrt(orifice * orifice + 4 * linear * q))
            levels[tank] = root * root
    return {tank["id"]: levels[tank["id"]] for tank in c["tanks"]}


def _sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def simulate_gravity_network(config, *, cancel=None):
    """BDF/Radau run with right-continuous events, terminal limits and audits.

    Level limits (emptying and overflow) and temperature bounds are terminal
    root events. Cancellation, work limits and failures keep the completed
    samples and never report success.
    """
    c = validate_gravity_network(config)
    active = copy.deepcopy(c)
    sim = c["simulation"]
    n = len(c["tanks"])
    initial = _initial_state(c)
    y = np.concatenate((initial, np.zeros(6)))
    total0 = initial.reshape((n, 3)).sum(axis=0)
    initial_scale = np.abs(initial.reshape((n, 3))).sum(axis=0)
    names, units = ("mass", "energy", "tracer"), ("kg", "J", "kg")
    maximum_residual, maximum_relative, maximum_rate_relative = np.zeros(3), np.zeros(3), np.zeros(3)
    series, events, diagnostics = [], [], []
    evaluations = 0
    status, reason, time_now = "ok", "completed", 0.0
    tracer_range = [1.0, 0.0]

    def rhs(time, state):
        nonlocal evaluations
        evaluations += 1
        if cancel is not None and cancel():
            raise _Cancelled()
        if evaluations > MAX_RHS_EVALUATIONS:
            raise _WorkLimit()
        rates, external, absolute, _ = _rates(active, state)
        return np.concatenate((rates.reshape(-1), external, absolute))

    def record(time, state):
        inventory, level, temperature, tracer = _physical(active, state)
        rates, external, _, ports = _rates(active, state, with_ports=True)
        residual = inventory.sum(axis=0) - total0 - state[3 * n:3 * n + 3]
        scale = np.maximum.reduce([initial_scale, state[3 * n + 3:3 * n + 6], np.array([1e-12, 1e-12, 1e-12])])
        maximum_residual[:] = np.maximum(maximum_residual, np.abs(residual))
        maximum_relative[:] = np.maximum(maximum_relative, np.abs(residual) / scale)
        transport = np.array([math.fsum(abs(p[k]) for p in ports)
                              for k in ("mass_flow_kg_s", "energy_flow_W", "tracer_flow_kg_s")])
        rate_scale = np.maximum(2 * transport + np.abs(rates).sum(axis=0) + np.abs(external), 1e-12)
        maximum_rate_relative[:] = np.maximum(maximum_rate_relative,
                                              np.abs(rates.sum(axis=0) - external) / rate_scale)
        tracer_range[0] = min(tracer_range[0], float(tracer.min()))
        tracer_range[1] = max(tracer_range[1], float(tracer.max()))
        row = {"time_s": float(time), "tanks": {}, "ports": ports,
               "balance_residual": {f"{a}_{b}": float(v) for a, b, v in zip(names, units, residual)}}
        for i, tank in enumerate(c["tanks"]):
            row["tanks"][tank["id"]] = {
                "level_m": float(level[i]), "mass_kg": float(inventory[i, 0]),
                "volume_m3": float(level[i] * tank["area_m2"]), "energy_J": float(inventory[i, 1]),
                "tracer_mass_kg": float(inventory[i, 2]), "temperature_K": float(temperature[i]),
                "tracer_mass_fraction": float(tracer[i]), "net_mass_flow_kg_s": float(rates[i, 0]),
                "net_energy_rate_W": float(rates[i, 1]), "net_tracer_flow_kg_s": float(rates[i, 2])}
        if series and time == series[-1]["time_s"]:
            series[-1] = row
        else:
            series.append(row)

    rho = c["fluid"]["density_kg_m3"]
    boundaries, boundary_names = [], []
    for i, tank in enumerate(c["tanks"]):
        mass_scale = rho * tank["area_m2"]
        for label, bound, sign, column, factor in (
                ("minimum_level", tank["min_level_m"], 1, 0, mass_scale),
                ("maximum_level", tank["max_level_m"], -1, 0, mass_scale),
                ("temperature_low", sim["min_temperature_K"], 1, None, None),
                ("temperature_high", sim["max_temperature_K"], -1, None, None)):
            if column is not None:
                def boundary(time, state, i=i, bound=bound, sign=sign, factor=factor):
                    return sign * (state[3 * i] / factor - bound)
            else:
                def boundary(time, state, i=i, bound=bound, sign=sign):
                    mass = state[3 * i]
                    if mass <= 0:
                        return sign * 1.0
                    return sign * (REFERENCE_TEMPERATURE_K + state[3 * i + 1] / (mass * c["fluid"]["cp_J_kg_K"]) - bound)
            boundary.terminal, boundary.direction = True, -1
            boundaries.append(boundary)
            boundary_names.append(f"{tank['id']}.{label}")
    duration = sim["duration_s"]
    output_times = [*np.arange(0, duration, sim["output_interval_s"]), duration]
    output_index = 1
    changes = {event["time_s"]: event["changes"] for event in c["events"]}
    record(0.0, y)
    for end in sorted({duration, *changes}):
        if cancel is not None and cancel():
            status, reason = "cancelled", "user_cancelled"
            break
        try:
            # The model is autonomous: each segment restarts its local clock at
            # zero, so a tiny first step after a discontinuity late in the run
            # is not lost in the floating-point spacing of the absolute time.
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
        except (ValueError, FloatingPointError, OverflowError, ZeroDivisionError) as exc:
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
            record(end, y)
    tracer_tolerance = max(100 * sim["rtol"], 1e-7)
    if tracer_range[0] < -tracer_tolerance or tracer_range[1] > 1 + tracer_tolerance:
        diagnostics.append("Trazador fuera de [0,1] más allá de la tolerancia; no se recortan estados.")
        if status == "ok":
            status, reason = "error", "tracer_bounds_exceeded"
    if max(maximum_relative) > max(100 * sim["rtol"], 1e-7):
        diagnostics.append("Residuos integrados de conservación fuera de tolerancia.")
        if status == "ok":
            status, reason = "error", "balance_audit_failed"
    result = {
        "schema_version": SCHEMA_VERSION, "configuration": c,
        "summary": {"success": status == "ok", "status": status, "stop_reason": reason,
                    "final_time_s": series[-1]["time_s"], "requested_duration_s": duration,
                    "samples": len(series), "rhs_evaluations": evaluations},
        "metadata": {"model_version": MODEL_VERSION, "config_sha256": _sha(c),
                     "provenance": c["provenance"], "simulation_data_kind": "synthetic",
                     "validation_state": "unvalidated_against_plant", "time_convention": "right_continuous",
                     "reference_temperature_K": REFERENCE_TEMPERATURE_K, "solver": sim["method"],
                     "numpy_version": np.__version__, "scipy_version": scipy.__version__},
        "assumptions": [
            "Tanques atmosféricos de sección constante; nivel h = m/(rho A); líquido incompresible, Cp/rho comunes constantes.",
            "Descarga libre por orificio q = a sqrt(2 g h) (a incluye Cd) o lineal q = h/R; no depende del nivel aguas abajo.",
            "Sin orificios sumergidos, inversión de flujo, fricción en tuberías, presiones de gas ni red hidráulica algebraica.",
            "Bombas con caudal volumétrico prescrito y reparto fijo por intervalo; sin curva de bomba ni control.",
            "Mezcla perfecta, adiabática; energía sensible respecto a 273.15 K; sin energía cinética, potencial ni trabajo de presión.",
            "Una corrida completada verifica el problema declarado; no acredita una instalación experimental."],
        "audit": {"max_residual": {f"{a}_{b}": float(v) for a, b, v in zip(names, units, maximum_residual)},
                  "max_relative_residual": dict(zip(names, map(float, maximum_relative))),
                  "max_relative_rate_residual": dict(zip(names, map(float, maximum_rate_relative))),
                  "min_tracer_mass_fraction": tracer_range[0], "max_tracer_mass_fraction": tracer_range[1],
                  "scope": "all tanks; pump suctions and discharges to the exterior",
                  "evaluated_at": "reported_samples_and_segment_endpoints"},
        "events": events, "diagnostics": diagnostics, "series": series,
    }
    json.dumps(result, allow_nan=False)
    return result
