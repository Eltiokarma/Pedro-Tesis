"""Reproducible two-phase pressure-network cases and independent references (C5c).

The references never import the production network, its algebraic solver or
its integrator. They use the public ``steam_tables`` API and closed forms of
the element laws written from their definitions (linear pipe, Kv valve, pump
curve). Every trajectory is theoretical/synthetic:

* venting through one element from the dome to a header at fixed pressure:
  adiabatic, so the state path dU = h_g dM does not depend on the flow law;
  liquid and vapour masses are integrated with temperature as the
  independent variable and the time follows from the quadrature
  dt = -dM / w(p, rho_g) with the element law evaluated on that path;
* conversion of a ``dynamic-phase-vessel/v1`` case into a network whose flow
  sources impose the same flows (the isolated vessel of C5b is the reference);
* steady state of a drum fed by a pump through a valve against its own
  pressure and vented through a valve: two algebraic equations;
* recomputation of every element law from the reported pressures, densities
  and flows.
"""
from __future__ import annotations

import copy
import math

import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import brentq

import dynamic_phase_vessel_examples as pvx
import steam_tables as st

SCHEMA_VERSION = "dynamic-pressure-network/v2"
GRAVITY = 9.80665
ANALYTICAL = "analytical_limit"
OWN = "Caso propio; referencia independiente con IAPWS-IF97 (steam_tables.py) y las leyes de elemento."


def _simulation(duration, interval, max_step, rtol=1e-10, method="BDF", *, atol_kg=1e-8, atol_J=1e-2,
                min_junction_pressure_Pa=1e3):
    return {"duration_s": duration, "output_interval_s": interval, "max_step_s": max_step, "rtol": rtol,
            "atol_kg": atol_kg, "atol_J": atol_J, "method": method,
            "min_junction_pressure_Pa": min_junction_pressure_Pa}


def _vessel(identifier, initial, *, volume=2.0, area=1.0, metal=0.0, cp=0.0, elevation=0.0, heat=0.0,
            pressure=(1e4, 3e7), liquid=None):
    low, high = liquid if liquid is not None else (0.0, volume)
    return {"id": identifier, "volume_m3": volume, "metal_mass_kg": metal, "metal_cp_J_kg_K": cp,
            "level_area_m2": area, "bottom_elevation_m": elevation, "heat_W": heat, "initial": initial,
            "min_pressure_Pa": pressure[0], "max_pressure_Pa": pressure[1], "min_liquid_volume_m3": low,
            "max_liquid_volume_m3": high}


def _boundary(identifier, phase, pressure, temperature, elevation=0.0):
    return {"id": identifier, "phase": phase, "elevation_m": elevation, "pressure_Pa": pressure,
            "temperature_K": temperature}


def _pipe(identifier, source, target, *, k=0.0, r=0.0, exponent=2.0):
    return {"id": identifier, "kind": "pipe", "source": source, "target": target,
            "quadratic_coefficient_s2_m5": k, "linear_coefficient_s_m2": r, "exponent": exponent}


def _valve(identifier, source, target, kv, opening=1.0):
    return {"id": identifier, "kind": "valve", "source": source, "target": target, "kv_m3_h": kv, "opening": opening}


def _pump(identifier, source, target, shutoff, coefficient, speed=1.0, max_flow=1.0):
    return {"id": identifier, "kind": "pump", "source": source, "target": target, "shutoff_head_m": shutoff,
            "curve_coefficient_s2_m5": coefficient, "speed_fraction": speed, "max_flow_m3_s": max_flow}


def _compressible_valve(identifier, source, target, kv, xT, opening=1.0, gamma=None):
    valve = {**_valve(identifier, source, target, kv, opening), "compressible": True, "xT": xT}
    if gamma is not None:
        valve["specific_heat_ratio"] = gamma
    return valve


def _flow(identifier, source, target, mass_flow):
    return {"id": identifier, "kind": "flow_source", "source": source, "target": target, "mass_flow_kg_s": mass_flow}


def _case(case_id, title, classification, source, notes, vessels, boundaries, elements, simulation, *,
          junctions=(), events=()):
    return {"schema_version": SCHEMA_VERSION, "case_id": case_id, "title": title,
            "provenance": {"classification": classification, "source": source, "notes": notes},
            "gravity_m_s2": GRAVITY, "vessels": list(vessels), "junctions": list(junctions),
            "boundaries": list(boundaries), "elements": list(elements), "simulation": simulation,
            "events": list(events)}


def with_settings(case, **simulation):
    result = copy.deepcopy(case)
    result["simulation"].update(simulation)
    return result


# ------------------------------------------------------------------ casos

VENT = {"volume_m3": 2.0, "area_m2": 1.0, "pressure_Pa": 6.0e6, "liquid_volume_m3": 1.0, "header_Pa": 5.5e6,
        "header_K": 600.0, "linear_coefficient_s_m2": 5.0e4, "kv_m3_h": 3.0, "duration_s": 150.0}


def _vent_case(element, case_id, title, notes, min_pressure=1e5):
    p = VENT
    height = p["volume_m3"] / p["area_m2"]
    drum = _vessel("drum", {"regime": "two_phase", "pressure_Pa": p["pressure_Pa"],
                            "liquid_volume_m3": p["liquid_volume_m3"]},
                   volume=p["volume_m3"], area=p["area_m2"], pressure=(min_pressure, 3e7), liquid=(0.05, 1.95))
    header = _boundary("header", "vapor", p["header_Pa"], p["header_K"], elevation=height)
    return _case(case_id, title, ANALYTICAL, OWN, notes, [drum], [header], [element],
                 _simulation(p["duration_s"], 5.0, 5.0))


def vent_pipe_case():
    """Dome vented through a linear pipe to a steam header at fixed pressure (w = dp/(g r))."""
    return _vent_case(_pipe("vent", "drum.top", "header", r=VENT["linear_coefficient_s_m2"]),
                      "network_vent_linear_pipe", "Domo venteado por una tubería lineal a un cabezal de vapor",
                      "Adiabático y sin metal; tubería lineal a la misma cota: w = (p - p_h)/(g r). Trayectoria de "
                      "estado dU = h_g dM independiente del caudal; tiempo por cuadratura.")


def vent_valve_case():
    """Dome vented through a Kv valve to a steam header at fixed pressure."""
    return _vent_case(_valve("vent", "drum.top", "header", VENT["kv_m3_h"]),
                      "network_vent_kv_valve", "Domo venteado por una válvula Kv a un cabezal de vapor",
                      "Adiabático y sin metal; válvula Kv con la densidad del vapor saturado aguas arriba: "
                      "w = (Kv/3600) sqrt(1000 rho_g dp / 1e5). Ley incompresible sin factor de expansión: caída "
                      "relativa ≤ 0,084. Tiempo por cuadratura sobre la trayectoria dU = h_g dM. La ley en raíz "
                      "cuadrada no es Lipschitz en dp = 0 (el cabezal se alcanza en tiempo finito): la corrida para "
                      "en la presión mínima declarada, 50 kPa sobre el cabezal.", min_pressure=5.55e6)


def from_phase_vessel(case):
    """The dynamic-phase-vessel/v1 case as a v2 network whose flow sources impose the same flows."""
    vessel, inputs, sim = case["vessel"], case["inputs"], case["simulation"]
    drum = _vessel("drum", copy.deepcopy(case["initial"]), volume=vessel["volume_m3"], area=vessel["level_area_m2"],
                   metal=vessel["metal_mass_kg"], cp=vessel["metal_cp_J_kg_K"], heat=inputs["heat_W"],
                   pressure=(sim["min_pressure_Pa"], sim["max_pressure_Pa"]),
                   liquid=(sim["min_liquid_volume_m3"], sim["max_liquid_volume_m3"]))
    boundaries = [_boundary("feedwater", "liquid", inputs["feed_pressure_Pa"], inputs["feed_temperature_K"]),
                  _boundary("steam_sink", "vapor", 1.0e5, 400.0), _boundary("drain_sink", "liquid", 1.0e5, 300.0)]
    elements = [_flow("feed", "feedwater", "drum.bottom", inputs["feed_mass_flow_kg_s"]),
                _flow("steam", "drum.top", "steam_sink", inputs["steam_mass_flow_kg_s"]),
                _flow("drain", "drum.bottom", "drain_sink", inputs["drain_mass_flow_kg_s"])]
    names = {"feed_mass_flow_kg_s": ("elements", "feed", "mass_flow_kg_s"),
             "steam_mass_flow_kg_s": ("elements", "steam", "mass_flow_kg_s"),
             "drain_mass_flow_kg_s": ("elements", "drain", "mass_flow_kg_s"),
             "feed_temperature_K": ("boundaries", "feedwater", "temperature_K"),
             "feed_pressure_Pa": ("boundaries", "feedwater", "pressure_Pa"),
             "heat_W": ("vessels", "drum", "heat_W")}
    events = []
    for event in case["events"]:
        changes = {}
        for key, value in event["changes"].items():
            section, identifier, field = names[key]
            changes.setdefault(section, {}).setdefault(identifier, {})[field] = value
        events.append({"time_s": event["time_s"], "changes": changes})
    simulation = _simulation(sim["duration_s"], sim["output_interval_s"], sim["max_step_s"], sim["rtol"],
                             sim["method"], atol_kg=sim["atol_kg"], atol_J=sim["atol_J"])
    provenance = case["provenance"]
    return _case("network_" + case["case_id"], case["title"] + " (red v2 con caudales impuestos)",
                 provenance["classification"], provenance["source"],
                 provenance["notes"] + " Escrito como red v2: las fuentes de caudal imponen los caudales del caso "
                 "aislado de C5b, que sirve de referencia.", [drum], boundaries, elements, simulation, events=events)


PUMPED = {"volume_m3": 10.0, "area_m2": 4.0, "elevation_m": 10.0, "pressure_Pa": 5.5e6, "liquid_volume_m3": 5.0,
          "feed_Pa": 1.0e6, "feed_K": 420.0, "header_Pa": 5.3e6, "header_K": 560.0, "steam_kv_m3_h": 50.0,
          "feed_kv_m3_h": 40.0, "shutoff_m": 900.0, "pump_coefficient_s2_m5": 1.1835e7, "heat_W": 1.1e7,
          "metal_kg": 5000.0, "metal_cp": 500.0}


def _pumped_parts(p=PUMPED, *, heat=None):
    height = p["volume_m3"] / p["area_m2"]
    drum = _vessel("drum", {"regime": "two_phase", "pressure_Pa": p["pressure_Pa"],
                            "liquid_volume_m3": p["liquid_volume_m3"]},
                   volume=p["volume_m3"], area=p["area_m2"], metal=p["metal_kg"], cp=p["metal_cp"],
                   elevation=p["elevation_m"], heat=p["heat_W"] if heat is None else heat, pressure=(1e6, 1.2e7),
                   liquid=(0.5, 9.5))
    boundaries = [_boundary("feedwater", "liquid", p["feed_Pa"], p["feed_K"]),
                  _boundary("header", "vapor", p["header_Pa"], p["header_K"], elevation=p["elevation_m"] + height)]
    elements = [_pump("feed_pump", "feedwater", "discharge", p["shutoff_m"], p["pump_coefficient_s2_m5"]),
                _valve("feed_valve", "discharge", "drum.bottom", p["feed_kv_m3_h"]),
                _valve("steam_valve", "drum.top", "header", p["steam_kv_m3_h"])]
    return drum, boundaries, elements, [{"id": "discharge", "elevation_m": 0.0}]


def pumped_drum_case():
    """Heated drum fed by a pump through a valve against its pressure, vented through a valve.

    The initial state is the steady state of :func:`pumped_steady_state`
    (independent of the network solver): the run must stay there.
    """
    drum, boundaries, elements, junctions = _pumped_parts()
    case = _case("network_pumped_drum", "Domo calentado alimentado por bomba y venteado por válvula", ANALYTICAL,
                 OWN, "Bomba H0 - kp q^2 y válvula de alimentación contra la presión del fondo del domo; vapor por "
                 "válvula Kv a un cabezal a presión fija. Estado inicial = estado estacionario de las dos ecuaciones "
                 "algebraicas Q = w_s(p)(h_g(p) - h_alim) y w_bomba(p, nivel) = w_s(p), resueltas aparte; kp elegido "
                 "para que el nivel estacionario quede cerca de la mitad. Escalón de +5 % en el calor a t = 500 s: "
                 "la presión sube, la "
                 "bomba entrega menos y la válvula ventea más.",
                 [drum], boundaries, elements, _simulation(1000.0, 25.0, 25.0, atol_kg=1e-6, atol_J=1.0),
                 junctions=junctions,
                 events=[{"time_s": 500.0, "changes": {"vessels": {"drum": {"heat_W": 1.05 * PUMPED["heat_W"]}}}}])
    steady = pumped_steady_state(case)
    case["vessels"][0]["initial"] = {"regime": "two_phase", "pressure_Pa": steady["pressure_Pa"],
                                     "liquid_volume_m3": steady["liquid_volume_m3"]}
    return case


def flash_tank_case():
    """Drum blowdown by a valve into a flash tank that vents to a low-pressure header and drains."""
    drum, boundaries, elements, junctions = _pumped_parts()
    flash = _vessel("flash", {"regime": "two_phase", "pressure_Pa": 5.0e5, "liquid_volume_m3": 0.5},
                    volume=2.0, area=1.0, elevation=0.0, pressure=(4.76e5, 3e7), liquid=(0.02, 1.98))
    boundaries = boundaries + [_boundary("lp_header", "vapor", 4.75e5, 450.0, elevation=2.0),
                               _boundary("condensate", "liquid", 1.0e5, 340.0, elevation=-3.0)]
    elements = elements + [_valve("blowdown", "drum.bottom", "flash.bottom", 3.0),
                           _valve("flash_vent", "flash.top", "lp_header", 200.0),
                           _valve("flash_drain", "flash.bottom", "condensate", 2.0, opening=0.5)]
    return _case("network_flash_tank", "Purga del domo a un tanque flash con venteo y drenaje", ANALYTICAL, OWN,
                 "Dos recipientes bifásicos: la purga de líquido saturado del domo se evapora en parte en el tanque "
                 "flash. Comprobación de conservación de masa y energía con libro mayor global, balance de "
                 "uniones y leyes de elemento recalculadas desde la salida; escalón de apertura de la purga.",
                 [drum, flash], boundaries, elements, _simulation(200.0, 5.0, 5.0, atol_kg=1e-6, atol_J=1.0),
                 junctions=junctions,
                 events=[{"time_s": 100.0, "changes": {"elements": {"blowdown": {"opening": 0.5}}}}])


def pump_fill_case():
    """Closed vessel filled by a pump with cold water until the vapour disappears."""
    drum = _vessel("drum", {"regime": "two_phase", "pressure_Pa": 1.0e6, "liquid_volume_m3": 0.8},
                   volume=1.0, area=1.0, metal=50.0, cp=500.0, pressure=(1e4, 2.0e6), liquid=(0.0, 1.0))
    boundaries = [_boundary("feedwater", "liquid", 5.0e5, 300.0)]
    elements = [_pump("feed_pump", "feedwater", "drum.bottom", 200.0, 3.0e7)]
    return _case("network_pump_fill", "Recipiente cerrado llenado por bomba hasta que desaparece el vapor",
                 ANALYTICAL, OWN,
                 "El agua fría condensa vapor al mezclarse; el líquido llena el recipiente (evento "
                 "vapor_disappears), la presión del líquido comprimido sube y la corrida para en la presión "
                 "máxima declarada, bajo el cierre de la bomba.",
                 [drum], boundaries, elements, _simulation(400.0, 5.0, 5.0, atol_kg=1e-8, atol_J=1e-2))


CHOKED = {"volume_m3": 2.0, "area_m2": 1.0, "pressure_Pa": 1.0e6, "liquid_volume_m3": 1.0, "header_Pa": 1.5e5,
          "header_K": 450.0, "kv_m3_h": 10.0, "xT": 0.70, "duration_s": 600.0, "min_pressure_Pa": 2.5e5}


def choked_vent_case(header_Pa=None, min_pressure_Pa=None, gamma=None):
    """Dome vented through a compressible valve (IEC 60534-2-1) to a steam header: choked, then subcritical."""
    p = CHOKED
    header = p["header_Pa"] if header_Pa is None else header_Pa
    floor = p["min_pressure_Pa"] if min_pressure_Pa is None else min_pressure_Pa
    height = p["volume_m3"] / p["area_m2"]
    drum = _vessel("drum", {"regime": "two_phase", "pressure_Pa": p["pressure_Pa"],
                            "liquid_volume_m3": p["liquid_volume_m3"]},
                   volume=p["volume_m3"], area=p["area_m2"], pressure=(floor, 3e7), liquid=(0.05, 1.95))
    boundary = _boundary("header", "vapor", header, p["header_K"], elevation=height)
    valve = _compressible_valve("vent", "drum.top", "header", p["kv_m3_h"], p["xT"], gamma=gamma)
    source = "IEC 60534-2-1 / ISA-75.01 (flujo compresible; ecuaciones transcritas, cotejo pendiente); " + OWN
    return _case("network_choked_vent", "Domo venteado por una válvula compresible con flujo crítico", ANALYTICAL,
                 source,
                 "Adiabático y sin metal; válvula compresible x_T = 0,70 con gamma = cp/cv de IF97 del vapor "
                 "saturado: crítica mientras x = (p - p_h)/p >= F_gamma x_T (p sobre unos 0,48 MPa), subcrítica "
                 "después. Trayectoria de estado dU = h_g dM independiente de la ley; tiempo por cuadratura con "
                 "W = (Kv/3600) Y sqrt(1000 rho_g x p/1e5) escrita aparte. Parada en la presión mínima declarada.",
                 [drum], [boundary], [valve], _simulation(p["duration_s"], 10.0, 10.0))


def choked_series_case():
    """Dome vented through two compressible valves in series with a junction between them."""
    case = choked_vent_case(header_Pa=1.0e5, min_pressure_Pa=4.0e5)
    height = CHOKED["volume_m3"] / CHOKED["area_m2"]
    case["case_id"] = "network_compressible_series"
    case["title"] = "Domo venteado por dos válvulas compresibles en serie"
    case["provenance"]["notes"] = ("Dos válvulas compresibles en serie con una unión sin inventario: la presión de "
                                   "la unión es incógnita y la segunda válvula toma de ella p_1 y la densidad y "
                                   "gamma por mezcla e IF97 (p, h). Comprobación de leyes recalculadas desde la "
                                   "salida, balance de la unión y conservación.")
    case["junctions"] = [{"id": "mid", "elevation_m": height}]
    case["elements"] = [_compressible_valve("upstream", "drum.top", "mid", 10.0, 0.70),
                        _compressible_valve("downstream", "mid", "header", 14.0, 0.60)]
    case["simulation"] = _simulation(300.0, 10.0, 10.0, min_junction_pressure_Pa=1.0e4)
    return case


def example_cases():
    """Cases stored in data/phase_network_examples/, keyed by file name."""
    return {"vent_pipe.json": vent_pipe_case(), "vent_valve.json": vent_valve_case(),
            "pumped_drum.json": pumped_drum_case(), "flash_tank.json": flash_tank_case(),
            "pump_fill.json": pump_fill_case(), "choked_vent.json": choked_vent_case(),
            "astrom_bell_drum.json": from_phase_vessel(pvx.astrom_bell_drum_case())}


# ----------------------------------------------------------- referencias

def kv_mass_flow(kv, opening, density, drop):
    """Kv definition (Q in m3/h = Kv a sqrt(dp/1 bar / (rho/1000 kg/m3))), as a mass flow in kg/s."""
    return math.copysign(kv * opening / 3600.0 * math.sqrt(1000.0 * density * abs(drop) / 1e5), drop)


def iec_compressible_mass_flow(kv, opening, p1, p2, rho1, gamma, xT):
    """IEC 60534-2-1 compressible mass flow (kg/s), written from its definition independently of the network.

    W = N6 Kv Y sqrt(x p1 rho1) with x = (p1 - p2)/p1, F_gamma = gamma/1.4,
    x limited to F_gamma x_T (choked) and Y = 1 - x/(3 F_gamma x_T). The
    constant is that of the Kv definition used for liquids (W in kg/h = Kv
    sqrt(1000 rho dp/1 bar)), i.e. N6 = sqrt(1000) = 31.62 for kg/h, bar and
    kg/m3, so x -> 0 gives the incompressible Kv law.
    """
    x = (p1 - p2) / p1
    limit = gamma / 1.4 * xT
    x_eff = min(x, limit)
    y = 1.0 - x_eff / (3.0 * limit)
    n6 = math.sqrt(1000.0)
    return kv * opening * n6 * y * math.sqrt(x_eff * (p1 / 1e5) * rho1) / 3600.0, {"x": x, "x_limit": limit,
                                                                                  "Y": y, "choked": x >= limit}


def vapor_gamma_cp_cv(p_Pa, T_K):
    """cp/cv of steam (IF97 region 2) as cp / (cp - T v alpha^2 / kappa_T), derivatives by central differences.

    Independent route from the network's w^2 kappa_T / v: alpha_v from a
    temperature difference, kappa_T from a pressure difference.
    """
    p = p_Pa / 1e6
    base = st._region2(p, T_K)
    v, cp = base["v_m3_kg"], base["cp_kJ_kg_K"] * 1e3
    dT, dp = T_K * 1e-6, p * 1e-6
    alpha = (st._region2(p, T_K + dT)["v_m3_kg"] - st._region2(p, T_K - dT)["v_m3_kg"]) / (2 * dT * v)
    kappa = -(st._region2(p + dp, T_K)["v_m3_kg"] - st._region2(p - dp, T_K)["v_m3_kg"]) / (2e6 * dp * v)
    return cp / (cp - T_K * v * alpha ** 2 / kappa)


def _sat(T_K):
    s = st.saturation_properties(T_K=T_K)
    return {"p": s["p_MPa"] * 1e6, "vf": s["vf_m3_kg"], "vg": s["vg_m3_kg"], "uf": s["uf_kJ_kg"] * 1e3,
            "ug": s["ug_kJ_kg"] * 1e3, "hf": s["hf_kJ_kg"] * 1e3, "hg": s["hg_kJ_kg"] * 1e3}


def _dT(key, T_K, step=1e-3):
    return (_sat(T_K + step)[key] - _sat(T_K - step)[key]) / (2 * step)


def _vent_solution(case):
    vessel = case["vessels"][0]
    element = case["elements"][0]
    header = case["boundaries"][0]["pressure_Pa"]
    top = vessel["bottom_elevation_m"] + vessel["volume_m3"] / vessel["level_area_m2"]
    if top != case["boundaries"][0]["elevation_m"]:
        raise ValueError("La referencia exige el cabezal a la cota del domo.")
    capacity = vessel["metal_mass_kg"] * vessel["metal_cp_J_kg_K"]
    s0 = st.saturation_properties(p_MPa=vessel["initial"]["pressure_Pa"] / 1e6)
    T0 = s0["T_K"]
    L0 = vessel["initial"]["liquid_volume_m3"] / s0["vf_m3_kg"]
    G0 = (vessel["volume_m3"] - vessel["initial"]["liquid_volume_m3"]) / s0["vg_m3_kg"]

    def flow(T_K):
        s = _sat(T_K)
        drop = s["p"] - header
        if element["kind"] == "pipe":
            return drop / (case["gravity_m_s2"] * element["linear_coefficient_s_m2"])
        if element.get("compressible"):
            gamma = element.get("specific_heat_ratio") or vapor_gamma_cp_cv(s["p"], T_K)
            return iec_compressible_mass_flow(element["kv_m3_h"], element["opening"], s["p"], header,
                                              1.0 / s["vg"], gamma, element["xT"])[0]
        return kv_mass_flow(element["kv_m3_h"], element["opening"], 1.0 / s["vg"], drop)

    def rhs(T_K, y):
        L, G, _ = y
        s = _sat(T_K)
        a = np.array([[s["vf"], s["vg"]], [s["uf"] - s["hg"], s["ug"] - s["hg"]]])
        b = -np.array([L * _dT("vf", T_K) + G * _dT("vg", T_K), L * _dT("uf", T_K) + G * _dT("ug", T_K) + capacity])
        dL, dG = np.linalg.solve(a, b)
        return [dL, dG, -(dL + dG) / flow(T_K)]

    T_end = st.saturation_temperature_K((header + 1e-6 * (vessel["initial"]["pressure_Pa"] - header)) / 1e6)
    solution = solve_ivp(rhs, (T0, T_end), [L0, G0, 0.0], method="Radau", rtol=1e-12, atol=[1e-10, 1e-10, 1e-9],
                         dense_output=True)
    return solution, T0, T_end, flow


def vent_reference(case, times):
    """Adiabatic venting through the single element of ``case``; T is the independent variable.

    V = L v_f + G v_g and d(L u_f + G u_g + C T) = h_g d(L + G) give dL/dT and
    dG/dT (property derivatives by central differences); dt/dT = -(dL/dT +
    dG/dT) / w(T) with the element law from its definition at the same
    elevation: linear pipe w = dp/(g r); Kv valve from the Kv definition.
    """
    solution, T0, T_end, flow = _vent_solution(case)
    if solution.y[2, -1] < max(times):
        raise ValueError("La referencia no cubre la duración pedida.")
    rows = []
    for t in times:
        T_K = T0 if t == 0 else brentq(lambda T: solution.sol(T)[2] - t, T_end, T0, xtol=1e-12, rtol=1e-15)
        L, G, _ = solution.sol(T_K)
        s = _sat(T_K)
        rows.append({"time_s": t, "temperature_K": T_K, "pressure_Pa": s["p"], "liquid_mass_kg": float(L),
                     "vapor_mass_kg": float(G), "liquid_volume_m3": float(L * s["vf"]), "mass_flow_kg_s": flow(T_K)})
    return rows


def vent_time_at_pressure(case, pressure_Pa):
    """Time at which the vented dome reaches ``pressure_Pa`` (same quadrature)."""
    solution, _, _, _ = _vent_solution(case)
    return float(solution.sol(st.saturation_temperature_K(pressure_Pa / 1e6))[2])


def pumped_steady_state(case):
    """Steady state of the pumped drum: Q = w_s(p) (h_g(p) - h_feed), then w_pump(p, L) = w_s(p).

    Independent of the network solver: Kv definition for both valves, pump
    curve H0 s^2 - kp q^2 in series with the feed valve (the same subcooled
    water in both), bottom pressure p + g (rho_g (H - L) + rho_f L).
    """
    drum = case["vessels"][0]
    by_id = {e["id"]: e for e in case["elements"]}
    pump, feed_valve, steam_valve = by_id["feed_pump"], by_id["feed_valve"], by_id["steam_valve"]
    feed = next(b for b in case["boundaries"] if b["id"] == "feedwater")
    header = next(b for b in case["boundaries"] if b["id"] == "header")
    props = st.properties_pT(feed["pressure_Pa"] / 1e6, feed["temperature_K"])
    h_feed, rho_feed = props["h_kJ_kg"] * 1e3, 1.0 / props["v_m3_kg"]
    g = case["gravity_m_s2"]

    def steam(p_Pa):
        s = st.saturation_properties(p_MPa=p_Pa / 1e6)
        drop = p_Pa - header["pressure_Pa"]
        return kv_mass_flow(steam_valve["kv_m3_h"], steam_valve["opening"], 1.0 / s["vg_m3_kg"], drop), s

    def energy(p_Pa):
        w, s = steam(p_Pa)
        return drum["heat_W"] - w * (s["hg_kJ_kg"] * 1e3 - h_feed)

    p_star = brentq(energy, header["pressure_Pa"] * (1 + 1e-9), st.P_SAT_MAX_MPA * 1e6 * 0.999, xtol=1e-6, rtol=1e-15)
    w_star, s = steam(p_star)
    height = drum["volume_m3"] / drum["level_area_m2"]
    # Valve resistance in metres of the flowing liquid per (m3/s)^2, from the Kv definition.
    k_valve = 1e5 / (1000.0 * g) * (3600.0 / (feed_valve["kv_m3_h"] * feed_valve["opening"])) ** 2

    def pump_flow(level):
        bottom = p_star + g * ((height - level) / s["vg_m3_kg"] + level / s["vf_m3_kg"])
        lift = (bottom - feed["pressure_Pa"]) / (rho_feed * g) + drum["bottom_elevation_m"] - feed["elevation_m"]
        available = pump["shutoff_head_m"] * pump["speed_fraction"] ** 2 - lift
        return rho_feed * math.sqrt(max(available, 0.0) / (pump["curve_coefficient_s2_m5"] + k_valve))

    level = brentq(lambda L: pump_flow(L) - w_star, 0.0, height, xtol=1e-13, rtol=1e-15)
    return {"pressure_Pa": p_star, "level_m": level, "liquid_volume_m3": level * drum["level_area_m2"],
            "steam_flow_kg_s": w_star, "feed_flow_kg_s": pump_flow(level), "temperature_K": s["T_K"]}


def element_law_residuals(case, row):
    """Relative residual of every element law recomputed from one reported sample.

    Node pressures from the sample (vessel ports, junctions) and the case
    (boundaries); density and mass flow from the sample. Laws written from
    their definitions: pipe dp = rho g (k q|q|^(n-1) + r q) + ..., Kv valve,
    pump lift = H0 s^2 - kp q^2 with an ideal check valve.
    """
    case = copy.deepcopy(case)
    for event in case["events"]:  # convención continua por la derecha
        if event["time_s"] <= row["time_s"]:
            for section, updates in event["changes"].items():
                by_id = {item["id"]: item for item in case[section]}
                for identifier, values in updates.items():
                    by_id[identifier].update(values)
    g = case["gravity_m_s2"]
    pressure, elevation = {}, {}
    for vessel in case["vessels"]:
        state = row["vessels"][vessel["id"]]
        height = vessel["volume_m3"] / vessel["level_area_m2"]
        pressure[vessel["id"] + ".top"] = state["top_port_pressure_Pa"]
        pressure[vessel["id"] + ".bottom"] = state["bottom_port_pressure_Pa"]
        elevation[vessel["id"] + ".top"] = vessel["bottom_elevation_m"] + height
        elevation[vessel["id"] + ".bottom"] = vessel["bottom_elevation_m"]
    for junction in case["junctions"]:
        pressure[junction["id"]] = row["junctions"][junction["id"]]["pressure_Pa"]
        elevation[junction["id"]] = junction["elevation_m"]
    for boundary in case["boundaries"]:
        pressure[boundary["id"]], elevation[boundary["id"]] = boundary["pressure_Pa"], boundary["elevation_m"]
    out = {}
    for element in case["elements"]:
        item = row["elements"][element["id"]]
        if element["kind"] == "flow_source":
            imposed = element["mass_flow_kg_s"]
            out[element["id"]] = abs(item["mass_flow_kg_s"] - imposed) / max(imposed, 1e-12)
            continue
        rho, w = item["density_kg_m3"], item["mass_flow_kg_s"]
        a, b = element["source"], element["target"]
        drive = pressure[a] - pressure[b] + rho * g * (elevation[a] - elevation[b])
        scale = max(abs(pressure[a]), abs(pressure[b]))
        if element["kind"] == "valve" and element.get("compressible") and item["specific_heat_ratio"] is not None:
            if not element["opening"]:
                expected = 0.0
            else:  # ley de IEC con la gamma informada (la gamma se coteja aparte contra cp/cv de IF97)
                up, down = (a, b) if drive >= 0 else (b, a)
                p_up = pressure[up]
                expected = math.copysign(iec_compressible_mass_flow(
                    element["kv_m3_h"], element["opening"], p_up, p_up - abs(drive), rho,
                    item["specific_heat_ratio"], element["xT"])[0], drive)
            out[element["id"]] = abs(w - expected) / max(abs(expected), 1e-6)
        elif element["kind"] == "valve":
            expected = kv_mass_flow(element["kv_m3_h"], element["opening"], rho, drive) if element["opening"] else 0.0
            out[element["id"]] = abs(w - expected) / max(abs(expected), 1e-6)
        elif element["kind"] == "pipe":
            q = w / rho
            loss = element["linear_coefficient_s_m2"] * q + element["quadratic_coefficient_s2_m5"] * q * abs(q) ** (
                element["exponent"] - 1)
            out[element["id"]] = abs(rho * g * loss - drive) / scale
        else:
            q = w / rho
            gain = element["shutoff_head_m"] * element["speed_fraction"] ** 2
            lift = -drive / (rho * g)
            if w == 0:
                out[element["id"]] = 0.0 if lift >= gain * (1 - 1e-12) else 1.0
            else:
                out[element["id"]] = abs(gain - element["curve_coefficient_s2_m5"] * q * q - lift) * rho * g / scale
    return out
