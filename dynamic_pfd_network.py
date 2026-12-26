"""Adaptador explícito del lienzo PFD estacionario a una red ``dynamic-network/v3``.

El lienzo describe un estado estacionario: caudales, temperaturas y
composiciones de corrientes, y equipos con tamaño y duty. No tiene volúmenes de
líquido retenido ni inventarios. Este módulo construye una red transitoria de
inventarios mezclados cuya condición inicial es ese estacionario, y declara de
dónde sale cada número (ver ``docs/PFD_A_RED_TRANSITORIA.md``):

* ``from_pfd``: leído del lienzo o deducido de él sin supuestos (caudal en kg/s,
  temperatura en K, volumen de un recipiente, potencia que reproduce las
  temperaturas del PFD con el Cp constante del fluido).
* ``assumed_default``: valor por defecto de este adaptador (nivel de llenado,
  tiempo de residencia de equipos sin volumen, pérdidas al ambiente, duración).
* ``user``: valor dado por quien llama en ``options``.

Traducción por equipo:

* Recipientes y tanques de almacenamiento: un inventario ``variable`` con masa
  ``rho · V · llenado`` y límites ``rho · V · (0,05; 0,95)``.
* Intercambiador con un solo lado de proceso (el otro es un servicio): un
  inventario ``fixed`` con la potencia neta que reproduce sus temperaturas.
* Intercambiador con dos lados de proceso (puertos tube/shell): por defecto el
  componente distribuido ``dynamic-heat-exchanger/v1`` de la red v3 (N celdas
  por lado y pared sólida). Su UA se ajusta para que el estacionario de las N
  celdas reproduzca exactamente las temperaturas del PFD; el UA continuo por
  efectividad–NTU de la disposición se informa junto a él. Con
  ``options["exchanger_model"] = "lumped"`` se usa el modelo agrupado anterior:
  dos inventarios ``fixed`` acoplados por un ``heat_link``. En ambos casos ese UA
  reproduce el estacionario; no es el UA de diseño del equipo.
* Bombas, válvulas de control, mezcladores y divisores: un inventario ``fixed``
  pequeño (residencia supuesta) con la potencia que reproduce su salida.

Se rechaza, con un mensaje por causa y sin aproximar, todo lo que una red de
líquidos incompresibles con caudales impuestos no representa: reactores,
columnas, separadores, evaporadores y calderas, compresores y turbinas,
corrientes de energía, corrientes con vapor, mezclas de composiciones distintas
en un mismo circuito y bloques cuyas salidas no comparten temperatura.

Todas las magnitudes de la red son SI. Coincidir con el estacionario del PFD
verifica el adaptador; no acredita la dinámica de una instalación.
"""
from __future__ import annotations

import copy
import math
import re
from typing import Any

import numpy as np

from dynamic_network import REFERENCE_TEMPERATURE_K, validate_network

ADAPTER_VERSION = "1.0.0"
SCHEMA_VERSION = "dynamic-network/v3"
# Inventarios fijos: holgura 0,5x–2x solo para cumplir min < inicial < max
# (igual que dynamic_pilot_network.FIXED_MASS_BAND); un fijo no cambia de masa.
FIXED_MASS_BAND = (0.5, 2.0)
DEFAULTS = {
    "vessel_fill_fraction": 0.5,
    "vessel_min_fraction": 0.05,
    "vessel_max_fraction": 0.95,
    "exchanger_residence_s": 30.0,
    "pass_through_residence_s": 5.0,
    "minimum_holdup_kg": 1.0,
    "ua_ambient_W_K": 0.0,
    "ambient_temperature_K": 298.15,
    "density_kg_m3": 1000.0,
    "duration_residence_factor": 3.0,
    "samples": 200,
    # Intercambiador de dos lados de proceso (C3d).
    "exchanger_model": "distributed",
    "exchanger_cells": 20,
    "exchanger_flow_arrangement": "counter_current",
    "exchanger_length_m": 2.0,
    "exchanger_U_W_m2_K": 500.0,
    "exchanger_wall_thickness_m": 0.002,
    "exchanger_wall_conductivity_W_m_K": 15.0,
    "exchanger_wall_density_kg_m3": 7800.0,
    "exchanger_wall_cp_J_kg_K": 500.0,
}
OPTION_KEYS = set(DEFAULTS) | {"holdup_kg", "volume_m3", "duration_s", "exchanger_area_m2"}
EXCHANGER_MODELS = ("distributed", "lumped")
FLOW_ARRANGEMENTS = ("counter_current", "co_current")
# Cierre entre los Cp constantes de los dos lados por debajo del cual no se
# agrega el inventario de cierre (su efecto en dT/dt queda bajo 1e-9 K/s).
CLOSURE_ATOL_W = 1e-6
CLOSURE_RTOL = 1e-9
SEC_PER_YEAR = 8760.0 * 3600.0
TM_TO_KG = 1000.0
# Tolerancias para considerar el PFD convergido en un bloque.
MASS_BALANCE_RTOL = 1e-9
# Inventarios fijos: misma tolerancia relativa que exige la red (entrada − salida
# frente a la suma de caudales del inventario).
FIXED_BALANCE_RTOL = 1e-12
TEMPERATURE_ATOL_K = 1e-6
COMPOSITION_ATOL = 1e-6

_DASHES = str.maketrans({"\u2014": "-", "\u2013": "-"})
_VESSEL = ("Vessel - ", "Storage tank - ")
_EXCHANGERS = {"Heat exch. - fixed tube", "Heat exch. - U-tube", "Heat exch. - floating head",
               "Heat exch. - double pipe", "Heat exch. - multiple pipe", "Heat exch. - flat plate",
               "Heat exch. - spiral plate", "Heat exch. - air cooler"}
_PASS_THROUGH = ("Pump - ", "Splitter - ", "Mixer - static", "Mixer - inline", "Mixer - impeller",
                 "Valve - control globe", "Valve - control", "Valve - 3-way")
_REJECT_BY_PREFIX = (
    ("Reactor", "reactor: la red no tiene reacción química"),
    ("Tower", "columna: requiere equilibrio de fases por etapa"),
    ("Heat exch. - kettle", "rehervidor: cambio de fase"),
    ("Heat exch. - condenser", "condensador: cambio de fase"),
    ("Heat exch. - WHB", "caldera de recuperación: genera vapor (cambio de fase)"),
    ("Evaporator", "evaporador: cambio de fase"),
    ("Boiler", "caldera: cambio de fase"),
    ("Fired heater", "horno: sin modelo transitorio de combustión ni de su serpentín"),
    ("Crystallizer", "cristalizador: cambio de fase sólido-líquido"),
    ("Dryer", "secador: cambio de fase"),
    ("Cooling tower", "torre de enfriamiento: contacto con aire y evaporación"),
    ("Compressor", "compresor: gas compresible"),
    ("Turbine", "turbina: gas o vapor compresible"),
    ("Fan", "ventilador: gas"),
    ("Blower", "soplador: gas"),
    ("Decanter", "separador: reparte composiciones"),
    ("Centrifuge", "separador: reparte composiciones"),
    ("Filter", "separador: reparte composiciones"),
    ("Cyclone", "separador: reparte composiciones"),
    ("Valve - relief", "válvula de alivio: abre por presión y la red no tiene presiones"),
    ("Ambient", "nodo de ambiente sin inventario de líquido"),
)


class PFDTranslationError(ValueError):
    """El lienzo tiene elementos sin traducción; ``reasons`` lista cada causa."""

    def __init__(self, reasons):
        self.reasons = list(reasons)
        super().__init__("El lienzo no se puede traducir a una red transitoria:\n- " + "\n- ".join(self.reasons))


def _eq_type(block):
    return str(block.eq_type).translate(_DASHES)


def classify_block(block):
    """``('vessel'|'exchanger'|'pass_through', None)`` o ``(None, motivo)``."""
    kind = _eq_type(block)
    for prefix, reason in _REJECT_BY_PREFIX:
        if kind.startswith(prefix):
            return None, reason
    if kind.startswith(_VESSEL):
        return "vessel", None
    if kind in _EXCHANGERS:
        return "exchanger", None
    if kind.startswith(_PASS_THROUGH):
        return "pass_through", None
    return None, "equipo sin traducción transitoria definida"


def _ident(text, used, fallback):
    base = re.sub(r"[^A-Za-z0-9_-]", "", str(text).replace(" ", "_").translate(_DASHES)) or fallback
    if not base[0].isalpha():
        base = fallback[0] + base
    base, candidate, i = base[:56], base[:56], 2
    while candidate in used:
        candidate, i = f"{base}_{i}", i + 1
    used.add(candidate)
    return candidate


def _composition(stream):
    raw = stream.composition or ({stream.main_component: 1.0} if stream.main_component else {})
    total = math.fsum(v for v in raw.values() if isinstance(v, (int, float)))
    if not raw or total <= 0:
        return None
    return {k: v / total for k, v in sorted(raw.items()) if v}


def _same(a, b):
    return a.keys() == b.keys() and all(abs(a[k] - b[k]) <= COMPOSITION_ATOL for k in a)


def _kg_s(stream):
    return stream.mass_flow * TM_TO_KG / SEC_PER_YEAR


def _record(assumptions, target, value, unit, provenance, detail):
    assumptions.append({"target": target, "value": value, "unit": unit, "provenance": provenance, "detail": detail})


def _fluid_properties(composition, temperatures_C):
    """Cp secante del modelo calórico del solver sobre el intervalo de T del
    fluido y densidad de mezcla a la T media; ``None`` en densidad si falta."""
    import stream_enthalpy
    import thermo_db
    lo, hi = min(temperatures_C), max(temperatures_C)
    if hi - lo > 1e-6:
        h_lo = stream_enthalpy.specific_enthalpy_kJ_kg(composition, lo)
        h_hi = stream_enthalpy.specific_enthalpy_kJ_kg(composition, hi)
        cp = None if h_lo is None or h_hi is None else (h_hi - h_lo) / (hi - lo)
    else:
        from flowsheet_model import Stream
        probe = Stream(id=0, name="probe", src=0, dst=0, temperature=lo, composition=dict(composition))
        cp = stream_enthalpy._resolve_cp(probe)
    try:
        rho = thermo_db.density_mix_kg_m3(composition, 0.5 * (lo + hi))
    except Exception:
        rho = None
    return (None if cp is None or not math.isfinite(cp) or cp <= 0 else 1000.0 * cp,
            None if rho is None or not math.isfinite(rho) or rho <= 0 else float(rho))


def _option(options, key, assumptions, target, unit, detail):
    if key in options:
        _record(assumptions, target, options[key], unit, "user", detail)
        return float(options[key])
    _record(assumptions, target, DEFAULTS[key], unit, "assumed_default", detail)
    return float(DEFAULTS[key])


def _positive_option(value, name, *, allow_zero=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) \
            or value < 0 or (value == 0 and not allow_zero):
        raise ValueError(f"options.{name}: número finito {'no negativo' if allow_zero else 'positivo'} requerido.")
    return float(value)


def _validate_options(options):
    """Dominio de cada opción antes de usarla (no se recorta ni se trunca nada)."""
    for key in ("exchanger_residence_s", "pass_through_residence_s", "minimum_holdup_kg", "density_kg_m3",
                "ambient_temperature_K", "duration_residence_factor", "duration_s"):
        if key in options:
            _positive_option(options[key], key)
    if "ua_ambient_W_K" in options:
        _positive_option(options["ua_ambient_W_K"], "ua_ambient_W_K", allow_zero=True)
    if "samples" in options and (isinstance(options["samples"], bool) or not isinstance(options["samples"], int)
                                 or options["samples"] < 1):
        raise ValueError("options.samples: entero positivo requerido.")
    fractions = {key: options.get(key, DEFAULTS[key])
                 for key in ("vessel_min_fraction", "vessel_fill_fraction", "vessel_max_fraction")}
    for key, value in fractions.items():
        _positive_option(value, key)
    if not fractions["vessel_min_fraction"] < fractions["vessel_fill_fraction"] < fractions["vessel_max_fraction"] <= 1:
        raise ValueError("options: se requiere 0 < vessel_min_fraction < vessel_fill_fraction < "
                         f"vessel_max_fraction <= 1; recibido {fractions}.")
    for key in ("holdup_kg", "volume_m3"):
        if key in options:
            if not isinstance(options[key], dict):
                raise ValueError(f"options.{key}: objeto {{equipo: valor}} requerido.")
            for name, value in options[key].items():
                _positive_option(value, f"{key}.{name}")


def effectiveness_ntu_ua(heat_W, hot_capacity_W_K, cold_capacity_W_K, hot_in_K, cold_in_K, arrangement):
    """UA continuo que da ``heat_W`` con la relación efectividad–NTU de la disposición.

    Devuelve ``{"UA_W_K", "effectiveness", "NTU", "capacity_ratio"}``; ``UA_W_K``
    es ``None`` si esa efectividad no se alcanza con la disposición (cruce de
    temperaturas). Fórmulas de flujo paralelo y contracorriente sin mezcla
    transversal (p. ej. Incropera y DeWitt, cap. 11; transcrito, cotejo pendiente).
    """
    c_min, c_max = min(hot_capacity_W_K, cold_capacity_W_K), max(hot_capacity_W_K, cold_capacity_W_K)
    ratio = c_min / c_max
    eps = heat_W / (c_min * (hot_in_K - cold_in_K))
    out = {"effectiveness": eps, "capacity_ratio": ratio, "NTU": None, "UA_W_K": None}
    if not 0.0 < eps < 1.0:
        return out
    if arrangement == "co_current":
        if eps * (1.0 + ratio) >= 1.0:
            return out
        ntu = -math.log1p(-eps * (1.0 + ratio)) / (1.0 + ratio)
    elif abs(1.0 - ratio) < 1e-12:
        ntu = eps / (1.0 - eps)
    else:
        ntu = math.log((1.0 - eps * ratio) / (1.0 - eps)) / (1.0 - ratio)
    out.update(NTU=ntu, UA_W_K=ntu * c_min)
    return out


def cells_steady_profile(cells, arrangement, hot_capacity_W_K, cold_capacity_W_K, g_hot_W_K, g_cold_W_K,
                         hot_in_K, cold_in_K):
    """Estacionario exacto de las ecuaciones de celdas de ``dynamic_heat_exchanger``.

    ``g_*`` son las conductancias lado–pared por celda. Devuelve los perfiles
    (caliente, frío, pared) en K, ordenados por x creciente como el componente.
    """
    n = cells
    a, b = np.zeros((3 * n, 3 * n)), np.zeros(3 * n)
    counter = arrangement == "counter_current"
    for i in range(n):
        h, c, w = i, n + i, 2 * n + i
        a[h, h] = -hot_capacity_W_K - g_hot_W_K
        a[h, w] = g_hot_W_K
        if i:
            a[h, h - 1] = hot_capacity_W_K
        else:
            b[h] = -hot_capacity_W_K * hot_in_K
        a[c, c] = -cold_capacity_W_K - g_cold_W_K
        a[c, w] = g_cold_W_K
        up = i + 1 if counter else i - 1
        if 0 <= up < n:
            a[c, n + up] = cold_capacity_W_K
        else:
            b[c] = -cold_capacity_W_K * cold_in_K
        a[w, h], a[w, c], a[w, w] = g_hot_W_K, g_cold_W_K, -g_hot_W_K - g_cold_W_K
    x = np.linalg.solve(a, b)
    return x[:n], x[n:2 * n], x[2 * n:]


def _cold_outlet(profile, arrangement):
    return float(profile[1][0] if arrangement == "counter_current" else profile[1][-1])


def calibrate_cells_ua(cells, arrangement, hot_capacity_W_K, cold_capacity_W_K, hot_in_K, cold_in_K,
                       cold_out_K, ua_max_W_K):
    """UA con el que el estacionario de ``cells`` celdas da la salida fría ``cold_out_K``.

    Con h y área iguales en ambos lados cada conductancia lado–pared por celda
    vale 2·UA/N (la serie de las dos es UA/N; la pared en estacionario no
    acumula). La salida fría crece con UA: bisección (``brentq``) en
    (0, ``ua_max_W_K``). Devuelve ``None`` si ni ``ua_max_W_K`` la alcanza.
    """
    from scipy.optimize import brentq

    def gap(ua):
        g = 2.0 * ua / cells
        prof = cells_steady_profile(cells, arrangement, hot_capacity_W_K, cold_capacity_W_K, g, g, hot_in_K, cold_in_K)
        return _cold_outlet(prof, arrangement) - cold_out_K

    low = 1e-12 * min(hot_capacity_W_K, cold_capacity_W_K)
    if gap(ua_max_W_K) <= 0.0 or gap(low) >= 0.0:
        return None
    return float(brentq(gap, low, ua_max_W_K, xtol=1e-14 * ua_max_W_K, rtol=4 * np.finfo(float).eps, maxiter=500))


def _exchanger_choice(options, key, block, assumptions, target, unit, detail):
    """Valor por bloque: ``options[key]`` (escalar o dict por nombre) → ``user``; si no, el defecto."""
    value = options.get(key)
    if isinstance(value, dict):
        value = value.get(block.name)
    if value is not None:
        _record(assumptions, target, value, unit, "user", detail)
        return value
    _record(assumptions, target, DEFAULTS[key], unit, "assumed_default", detail)
    return DEFAULTS[key]


def _distributed_exchanger(block, hxid, pair, fluids, options, assumptions, warnings, reasons, used, residences):
    """Componente ``dynamic-heat-exchanger/v1`` que arranca en el estacionario del PFD.

    Devuelve ``(componente, nodo_de_cierre | None, informe)`` o ``(None, None, None)``
    tras anotar el motivo en ``reasons``.
    """
    from dynamic_heat_exchanger import _coefficients
    from equipment_costs import EQUIPMENT_DATA
    hot = next(v for v in pair.values() if v[2]["role"] == "hot")
    cold = next(v for v in pair.values() if v[2]["role"] == "cold")
    side_label = {"tube": "tubos", "shell": "coraza"}
    fid = {"hot": hot[0]["fluid"], "cold": cold[0]["fluid"]}
    flow = {r: math.fsum(_kg_s(s) for s in v[2]["outs"]) for r, v in (("hot", hot), ("cold", cold))}
    capacity = {r: flow[r] * fluids[fid[r]]["cp_J_kg_K"] for r in flow}
    t_in = {r: v[2]["ins"][0].temperature + 273.15 for r, v in (("hot", hot), ("cold", cold))}
    t_out = {r: v[0]["initial_temperature_K"] for r, v in (("hot", hot), ("cold", cold))}
    q_cold, q_hot = cold[1], -hot[1]
    prefix = f"heat_exchangers.{hxid}"
    if q_cold <= 0 or q_hot <= 0 or t_in["hot"] <= t_in["cold"]:
        reasons.append(f"{block.name}: el intercambiador distribuido necesita calor positivo de la entrada caliente a "
                       f"la fría (Q frío = {q_cold:.6g} W, Q caliente = {q_hot:.6g} W).")
        return None, None, None

    # Disposición: opción del usuario, atributo del bloque si existe, o contracorriente.
    choice = options.get("exchanger_flow_arrangement")
    choice = choice.get(block.name) if isinstance(choice, dict) else choice
    block_value = getattr(block, "flow_arrangement", None)
    if choice is not None:
        arrangement, origin, detail = choice, "user", "Disposición de flujo dada en options."
    elif block_value in FLOW_ARRANGEMENTS:
        arrangement, origin, detail = block_value, "from_pfd", "Disposición de flujo del bloque del lienzo."
    else:
        arrangement, origin = DEFAULTS["exchanger_flow_arrangement"], "assumed_default"
        detail = ("El bloque del lienzo no declara disposición; contracorriente, la misma que supone el solver "
                  "estacionario al revisar LMTD y cruce de temperaturas.")
    _record(assumptions, f"{prefix}.flow_arrangement", arrangement, "-", origin, detail)
    cells = int(_exchanger_choice(options, "exchanger_cells", block, assumptions, f"{prefix}.cells", "-",
                                  "Celdas axiales por lado del intercambiador distribuido."))

    entu = effectiveness_ntu_ua(q_cold, capacity["hot"], capacity["cold"], t_in["hot"], t_in["cold"], arrangement)
    if entu["UA_W_K"] is None:
        reasons.append(f"{block.name}: con disposición {arrangement} no se alcanza la efectividad del PFD "
                       f"(ε = {entu['effectiveness']:.6g}, Cr = {entu['capacity_ratio']:.6g}); cruce de temperaturas.")
        return None, None, None

    # Área de intercambio: options, tamaño S del bloque (m²) o UA_ε-NTU / U supuesto.
    areas = options.get("exchanger_area_m2", {})
    if block.name in areas:
        area = float(areas[block.name])
        _record(assumptions, f"{prefix}.geometry.heat_area_m2", area, "m2", "user", "Área de intercambio por lado.")
    elif block.S > 0 and EQUIPMENT_DATA.get(block.eq_type, {}).get("S_unit") == "m²":
        area = float(block.S) * max(int(block.n or 1), 1)
        _record(assumptions, f"{prefix}.geometry.heat_area_m2", area, "m2", "from_pfd",
                f"Tamaño S del equipo {block.eq_type} (área de transferencia, m²) × {max(int(block.n or 1), 1)} en paralelo.")
    else:
        u_assumed = _option(options, "exchanger_U_W_m2_K", assumptions, f"{prefix}.U_W_m2_K", "W/(m2 K)",
                            "U global supuesto solo para fijar el área cuando el PFD no la da; valor propio "
                            "ilustrativo, no de una correlación ni de un fabricante.")
        area = entu["UA_W_K"] / u_assumed
        _record(assumptions, f"{prefix}.geometry.heat_area_m2", area, "m2",
                "user" if "exchanger_U_W_m2_K" in options else "assumed_default",
                f"Área = UA_ε-NTU / U = {entu['UA_W_K']:.6g} / {u_assumed:g}.")
    wall = {}
    for key, field, unit in (("exchanger_wall_thickness_m", "thickness_m", "m"),
                             ("exchanger_wall_conductivity_W_m_K", "conductivity_W_m_K", "W/(m K)"),
                             ("exchanger_wall_density_kg_m3", "density_kg_m3", "kg/m3"),
                             ("exchanger_wall_cp_J_kg_K", "cp_J_kg_K", "J/(kg K)")):
        wall[field] = _option(options, key, assumptions, f"{prefix}.wall.{field}", unit,
                              "Pared supuesta: los valores por defecto son los del caso sintético de "
                              "dynamic_heat_exchanger (propios, ilustrativos; no son datos de fabricante).")
    length = _option(options, "exchanger_length_m", assumptions, f"{prefix}.geometry.length_m", "m",
                     "Longitud: solo reparte la masa retenida (área de paso = masa / (ρ·L)); no cambia el "
                     "estacionario ni las capacidades.")

    wall_ua = wall["conductivity_W_m_K"] * area / wall["thickness_m"]
    ua = calibrate_cells_ua(cells, arrangement, capacity["hot"], capacity["cold"], t_in["hot"], t_in["cold"],
                            t_out["cold"], wall_ua * (1.0 - 1e-9))
    if ua is None:
        reasons.append(f"{block.name}: con {cells} celdas, área {area:.6g} m² y la pared supuesta, el estacionario "
                       f"discreto no alcanza la salida fría del PFD ({t_out['cold']:.6g} K); aumente "
                       "options['exchanger_cells'] o el área, o use options['exchanger_model'] = 'lumped'.")
        return None, None, None
    h = 2.0 / (area * (1.0 / ua - wall["thickness_m"] / (wall["conductivity_W_m_K"] * area)))
    masses = {"hot": hot[0]["initial_mass_kg"], "cold": cold[0]["initial_mass_kg"]}
    component = {
        "id": hxid,
        "fluid": dict(fid),
        "provenance": {"classification": "documented_adaptation",
                       "source": f"Intercambiador {block.name} del lienzo PFD traducido por dynamic_pfd_network "
                                 f"{ADAPTER_VERSION}.",
                       "notes": ("h calibrado para que el estacionario de las celdas reproduzca las temperaturas del "
                                 "PFD (h iguales en ambos lados); masas, longitud y pared son supuestos declarados. "
                                 "No es el UA de diseño del equipo.")},
        "cells": cells,
        "flow_arrangement": arrangement,
        "geometry": {"length_m": length,
                     "hot_cross_area_m2": masses["hot"] / (fluids[fid["hot"]]["density_kg_m3"] * length),
                     "cold_cross_area_m2": masses["cold"] / (fluids[fid["cold"]]["density_kg_m3"] * length),
                     "hot_heat_area_m2": area, "cold_heat_area_m2": area},
        "hot_fluid": dict(fluids[fid["hot"]]),
        "cold_fluid": dict(fluids[fid["cold"]]),
        "wall": wall,
        "heat_transfer": {"hot_h_W_m2_K": h, "cold_h_W_m2_K": h},
        "initial": {},
        "initial_tracer_mass_fraction": {"hot": 0.0, "cold": 0.0},
    }
    _, g_hot, g_cold, _, _ = _coefficients(component)
    profile = cells_steady_profile(cells, arrangement, capacity["hot"], capacity["cold"], g_hot, g_cold,
                                   t_in["hot"], t_in["cold"])
    component["initial"] = {k + "_temperature_K": [float(v) for v in p]
                            for k, p in zip(("hot", "cold", "wall"), profile)}
    cold_residual = _cold_outlet(profile, arrangement) - t_out["cold"]
    hot_model_out = float(profile[0][-1])
    for role in ("hot", "cold"):
        side = side_label[(hot if role == "hot" else cold)[2]["side"]]
        _record(assumptions, f"{prefix}.geometry.{role}_cross_area_m2", component["geometry"][role + "_cross_area_m2"],
                "m2", "from_pfd", f"Lado {role} ({side}): masa retenida / (ρ·L) = {masses[role]:.6g} kg / "
                f"({fluids[fid[role]]['density_kg_m3']:.6g} · {length:g}).")
    _record(assumptions, f"{prefix}.heat_transfer.h_ratio_hot_cold", 1.0, "-", "assumed_default",
            "Reparto de la resistencia de película: h caliente = h frío (el PFD solo fija el UA total).")
    _record(assumptions, f"{prefix}.heat_transfer.h_W_m2_K", h, "W/(m2 K)", "from_pfd",
            f"h que da UA = {ua:.6g} W/K con el área y la pared: 1/UA = 2/(h·A) + e/(k·A).")
    _record(assumptions, f"{prefix}.UA_W_K", ua, "W/K", "from_pfd",
            f"UA ajustado para que el estacionario de {cells} celdas ({arrangement}) dé las salidas del PFD. "
            f"UA continuo por ε-NTU = {entu['UA_W_K']:.6g} W/K (ε = {entu['effectiveness']:.6g}, "
            f"NTU = {entu['NTU']:.6g}, Cr = {entu['capacity_ratio']:.6g}); diferencia {ua / entu['UA_W_K'] - 1:+.3%} "
            "por la discretización. No es el UA de diseño.")
    _record(assumptions, f"{prefix}.initial", "perfil estacionario", "K", "from_pfd",
            "Perfiles iniciales de fluidos y pared: estacionario exacto de las celdas con las entradas del PFD.")
    report = {"model": "distributed", "id": hxid, "cells": cells, "flow_arrangement": arrangement,
              "UA_W_K": ua, "UA_effectiveness_ntu_W_K": entu["UA_W_K"], "effectiveness": entu["effectiveness"],
              "NTU": entu["NTU"], "capacity_ratio": entu["capacity_ratio"], "heat_W": q_cold,
              "closure_W": q_cold - q_hot, "heat_area_m2": area, "h_W_m2_K": h,
              "cold_outlet_residual_K": cold_residual, "hot_mass_flow_kg_s": flow["hot"],
              "inlet_temperature_K": dict(t_in), "pfd_outlet_temperature_K": dict(t_out), "closure_node": None}
    closure = q_cold - q_hot
    if abs(closure) <= max(CLOSURE_RTOL * q_cold, CLOSURE_ATOL_W):
        return component, None, report
    # Con Cp constantes por fluido, Q del lado caliente y del frío no coinciden
    # exactamente; un inventario pequeño a la salida caliente aplica la diferencia.
    closure_id = _ident(f"{block.name}_cierre", used, "C")
    tau = _option(options, "pass_through_residence_s", assumptions, f"nodes.{closure_id}.residence_s", "s",
                  "Residencia del inventario de cierre a la salida caliente.")
    minimum = float(options.get("minimum_holdup_kg", DEFAULTS["minimum_holdup_kg"]))
    mass = max(flow["hot"] * tau, minimum)
    _record(assumptions, f"nodes.{closure_id}.heat_power_W", closure, "W", "from_pfd",
            f"Cierre entre los dos Cp constantes: el lado frío recibe {q_cold:.6g} W y el caliente cede "
            f"{q_hot:.6g} W en el PFD; la salida del componente ({hot_model_out:.6g} K) pasa a la del PFD "
            f"({t_out['hot']:.6g} K).")
    if abs(closure) > max(1e-3 * q_cold, 1.0):
        warnings.append(f"{block.name}: el calor de los dos lados difiere {closure:.6g} W con los Cp constantes; "
                        f"un inventario de cierre ({closure_id}) lo aplica a la salida caliente.")
    residences.append(tau)
    report["closure_node"] = closure_id
    node = {"id": closure_id, "fluid": fid["hot"], "initial_mass_kg": mass, "min_mass_kg": FIXED_MASS_BAND[0] * mass,
            "max_mass_kg": FIXED_MASS_BAND[1] * mass, "initial_temperature_K": t_out["hot"],
            "initial_tracer_mass_fraction": 0.0, "inventory_mode": "fixed", "heat_power_W": closure,
            "ua_ambient_W_K": hot[0]["ua_ambient_W_K"]}
    return component, node, report


def compile_flowsheet_to_network(fs, *, options=None, case_id="pfd-network", title=None):
    """Traduce un ``Flowsheet`` ya resuelto a ``dynamic-network/v3``.

    Usa los valores actuales de las corrientes (resuelva el balance antes, o
    use :func:`compile_solved_copy`). Devuelve ``{"network", "assumptions",
    "mapping", "warnings", "steady_state"}``. Lanza :class:`PFDTranslationError`
    con todas las causas si algo no tiene traducción.
    """
    options = dict(options or {})
    unknown = set(options) - OPTION_KEYS
    if unknown:
        raise ValueError(f"options: claves desconocidas {sorted(unknown)}; admitidas {sorted(OPTION_KEYS)}.")
    _validate_options(options)
    reasons, warnings, assumptions = [], [], []
    exchanger_model = options.get("exchanger_model", DEFAULTS["exchanger_model"])
    if exchanger_model not in EXCHANGER_MODELS:
        raise ValueError(f"options['exchanger_model']: {exchanger_model!r}; admitidos {list(EXCHANGER_MODELS)}.")
    arrangement_option = options.get("exchanger_flow_arrangement", {})
    for value in (arrangement_option.values() if isinstance(arrangement_option, dict) else [arrangement_option]):
        if value not in FLOW_ARRANGEMENTS:
            raise ValueError(f"options['exchanger_flow_arrangement']: {value!r}; admitidos {list(FLOW_ARRANGEMENTS)}.")
    cells_option = options.get("exchanger_cells", DEFAULTS["exchanger_cells"])
    if isinstance(cells_option, bool) or not isinstance(cells_option, int) or not 1 <= cells_option <= 128:
        raise ValueError("options['exchanger_cells']: entero entre 1 y 128.")
    blocks = dict(fs.blocks)
    kinds = {}
    for bid, block in blocks.items():
        kind, reason = classify_block(block)
        if kind is None:
            reasons.append(f"{block.name} ({block.eq_type}): {reason}.")
        kinds[bid] = kind
    streams = []
    for stream in fs.streams.values():
        if getattr(stream, "stream_kind", "mass") != "mass":
            reasons.append(f"{stream.name}: corriente de energía; la red solo transporta materia.")
            continue
        if stream.src not in blocks and stream.dst not in blocks:
            reasons.append(f"{stream.name}: corriente sin equipo en ningún extremo.")
            continue
        phase = (stream.phase or "liquid").lower()
        if phase != "liquid" or stream.vapor_fraction > 0:
            reasons.append(f"{stream.name}: fase {phase!r} (fracción de vapor {stream.vapor_fraction:g}); "
                           "la red solo admite líquido incompresible.")
            continue
        if not math.isfinite(stream.mass_flow) or stream.mass_flow < 0:
            reasons.append(f"{stream.name}: caudal no válido ({stream.mass_flow!r}).")
            continue
        if _composition(stream) is None:
            reasons.append(f"{stream.name}: sin composición; no hay Cp ni densidad.")
            continue
        streams.append(stream)
    if not blocks:
        reasons.append("El lienzo no tiene equipos.")
    if reasons:
        raise PFDTranslationError(reasons)

    by_block_in = {bid: [s for s in streams if s.dst == bid] for bid in blocks}
    by_block_out = {bid: [s for s in streams if s.src == bid] for bid in blocks}
    for bid, block in blocks.items():
        ins, outs = by_block_in[bid], by_block_out[bid]
        if not ins or not outs:
            reasons.append(f"{block.name}: necesita al menos una entrada y una salida de materia.")
            continue
        m_in, m_out = math.fsum(_kg_s(s) for s in ins), math.fsum(_kg_s(s) for s in outs)
        if abs(m_in - m_out) > MASS_BALANCE_RTOL * max(m_in, m_out, 1e-300):
            reasons.append(f"{block.name}: entra {m_in:.9g} kg/s y sale {m_out:.9g} kg/s; "
                           "resuelva el balance del lienzo (F5) antes de traducirlo.")
    if reasons:
        raise PFDTranslationError(reasons)

    # Lados de cada intercambiador: dos lados de proceso solo con puertos explícitos.
    sides = {}
    for bid, block in blocks.items():
        if kinds[bid] != "exchanger":
            continue
        ins, outs = by_block_in[bid], by_block_out[bid]
        if len(ins) == 1 and len(outs) == 1:
            sides[bid] = {"single": (ins, outs)}
            continue
        groups = {}
        for s in ins:
            groups.setdefault((s.dst_port or "").rsplit("_", 1)[0], [[], []])[0].append(s)
        for s in outs:
            groups.setdefault((s.src_port or "").rsplit("_", 1)[0], [[], []])[1].append(s)
        if set(groups) == {"tube", "shell"} and all(len(a) == 1 and len(b) == 1 for a, b in groups.values()):
            sides[bid] = {k: tuple(v) for k, v in groups.items()}
        else:
            reasons.append(f"{block.name}: {len(ins)} entradas y {len(outs)} salidas sin puertos tube/shell "
                           "explícitos; no se puede emparejar cada entrada con su salida.")
    if reasons:
        raise PFDTranslationError(reasons)

    # Unidades de la red: un inventario por bloque, o uno por lado de proceso.
    used, units = set(), {}
    stream_endpoint = {}
    exchanger_ids = {}
    for bid, block in blocks.items():
        if bid in sides and "tube" in sides[bid] and exchanger_model == "distributed":
            # Un componente distribuido; cada lado es un circuito propio. La
            # clave interna «<id>.hot|cold» no es un identificador de la red.
            hxid = exchanger_ids[bid] = _ident(block.name, used, "HX")
            tube_hot = sides[bid]["tube"][0][0].temperature >= sides[bid]["shell"][0][0].temperature
            for side in ("tube", "shell"):
                role = "hot" if (side == "tube") == tube_hot else "cold"
                ins, outs = sides[bid][side]
                uid = f"{hxid}.{role}"
                units[uid] = {"block": bid, "kind": "exchanger_side", "side": side, "role": role,
                              "ins": list(ins), "outs": list(outs), "target": f"heat_exchangers.{hxid}.{role}"}
                for s in ins:
                    stream_endpoint.setdefault(s.id, {})["target"] = uid
                for s in outs:
                    stream_endpoint.setdefault(s.id, {})["source"] = uid
        elif bid in sides and "tube" in sides[bid]:
            for side, label in (("tube", "tubos"), ("shell", "coraza")):
                ins, outs = sides[bid][side]
                uid = _ident(f"{block.name}_{label}", used, "U")
                units[uid] = {"block": bid, "kind": "exchanger_side", "side": side, "ins": list(ins), "outs": list(outs)}
                for s in ins:
                    stream_endpoint.setdefault(s.id, {})["target"] = uid
                for s in outs:
                    stream_endpoint.setdefault(s.id, {})["source"] = uid
        else:
            uid = _ident(block.name, used, "U")
            units[uid] = {"block": bid, "kind": kinds[bid], "ins": by_block_in[bid], "outs": by_block_out[bid]}
            for s in by_block_in[bid]:
                stream_endpoint.setdefault(s.id, {})["target"] = uid
            for s in by_block_out[bid]:
                stream_endpoint.setdefault(s.id, {})["source"] = uid
    # Balance por inventario con la tolerancia que la red aplica a los fijos
    # (dynamic_network._check_fixed_inventories): un intercambiador de dos lados
    # cierra el bloque aunque cada lado no cierre, y un fijo no admite 1e-9.
    for uid, unit in units.items():
        if unit["kind"] == "vessel":
            continue
        m_in = math.fsum(_kg_s(s) for s in unit["ins"])
        m_out = math.fsum(_kg_s(s) for s in unit["outs"])
        if abs(m_in - m_out) > FIXED_BALANCE_RTOL * (m_in + m_out):
            reasons.append(f"{uid}: inventario fijo con entrada {m_in:.12g} kg/s y salida {m_out:.12g} kg/s; "
                           "resuelva el balance del lienzo (F5) antes de traducirlo.")
    if reasons:
        raise PFDTranslationError(reasons)
    sources = {}
    for s in streams:
        ends = stream_endpoint.setdefault(s.id, {})
        if s.src not in blocks:
            sid = _ident(f"{s.name or s.id}_alim", used, "F")
            sources[sid] = s
            ends["source"] = sid
        ends.setdefault("target", None)

    # Temperatura de cada inventario: la de sus salidas (mezcla perfecta).
    for uid, unit in units.items():
        temps = [s.temperature for s in unit["outs"]]
        if max(temps) - min(temps) > TEMPERATURE_ATOL_K:
            reasons.append(f"{blocks[unit['block']].name}: salidas a temperaturas distintas "
                           f"({', '.join(f'{t:g} °C' for t in temps)}); no es un inventario mezclado.")
        unit["T_C"] = temps[0]
    if reasons:
        raise PFDTranslationError(reasons)

    # Circuitos hidráulicos (componentes conexas por materia) y su fluido.
    parent = {k: k for k in list(units) + list(sources)}

    def find(k):
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    for s in streams:
        a, b = stream_endpoint[s.id]["source"], stream_endpoint[s.id]["target"]
        if b is not None:
            parent[find(a)] = find(b)
    circuits = {}
    for s in streams:
        circuits.setdefault(find(stream_endpoint[s.id]["source"]), []).append(s)
    fluids, fluid_of_circuit, fluid_used = {}, {}, set()
    compositions = []          # [(composición, fluid_id, [T °C], [corrientes])]
    for root, members in circuits.items():
        ref = _composition(members[0])
        for s in members[1:]:
            if not _same(ref, _composition(s)):
                reasons.append(f"Circuito de {members[0].name}: {s.name} tiene otra composición; la red "
                               "transitoria no mezcla composiciones distintas en un mismo circuito.")
                break
        for entry in compositions:
            if _same(entry[0], ref):
                entry[2].extend(s.temperature for s in members)
                entry[3].extend(members)
                fluid_of_circuit[root] = entry[1]
                break
        else:
            principal = max(ref, key=ref.get)
            fid = _ident(principal if len(ref) == 1 else principal + "_mezcla", fluid_used, "fluido")
            compositions.append((ref, fid, [s.temperature for s in members], list(members)))
            fluid_of_circuit[root] = fid
    if reasons:
        raise PFDTranslationError(reasons)
    for composition, fid, temps, members in compositions:
        cp, rho = _fluid_properties(composition, temps)
        if cp is None:
            reasons.append(f"Fluido {fid} ({composition}): el modelo calórico no da Cp.")
            continue
        _record(assumptions, f"fluids.{fid}.cp_J_kg_K", cp, "J/(kg K)", "from_pfd",
                f"Cp constante: secante de la entalpía del solver entre {min(temps):g} y {max(temps):g} °C.")
        if rho is None:
            rho = _option(options, "density_kg_m3", assumptions, f"fluids.{fid}.density_kg_m3", "kg/m3",
                          "Sin densidad de mezcla en thermo_db para esta composición.")
        else:
            _record(assumptions, f"fluids.{fid}.density_kg_m3", rho, "kg/m3", "from_pfd",
                    f"Densidad de mezcla (thermo_db, Rackett) a {0.5 * (min(temps) + max(temps)):g} °C.")
        fluids[fid] = {"cp_J_kg_K": cp, "density_kg_m3": rho}
    if reasons:
        raise PFDTranslationError(reasons)

    def fluid_of(key):
        return fluid_of_circuit[find(key)]

    ambient = _option(options, "ambient_temperature_K", assumptions, "ambient_temperature_K", "K",
                      "Temperatura ambiente única de la red.")
    ua_ambient = _option(options, "ua_ambient_W_K", assumptions, "nodes.*.ua_ambient_W_K", "W/K",
                         "Pérdidas al ambiente: el PFD estacionario es adiabático salvo los duty declarados.")
    holdups, volumes = dict(options.get("holdup_kg", {})), dict(options.get("volume_m3", {}))

    nodes, heat_links, residences = [], [], []
    hx_pairs = {}
    for uid, unit in units.items():
        block = blocks[unit["block"]]
        fid = fluid_of(uid)
        cp, rho = fluids[fid]["cp_J_kg_K"], fluids[fid]["density_kg_m3"]
        throughput = math.fsum(_kg_s(s) for s in unit["outs"])
        T_K = unit["T_C"] + 273.15
        energy_in = math.fsum(_kg_s(s) * (s.temperature + 273.15 - REFERENCE_TEMPERATURE_K) for s in unit["ins"])
        energy_out = throughput * (T_K - REFERENCE_TEMPERATURE_K)
        heat = cp * (energy_out - energy_in)
        mode = "fixed"
        if unit["kind"] == "vessel":
            if block.name in volumes:
                volume = float(volumes[block.name])
                _record(assumptions, f"nodes.{uid}.volume_m3", volume, "m3", "user", "Volumen del recipiente.")
            elif block.S > 0:
                volume = float(block.S)
                _record(assumptions, f"nodes.{uid}.volume_m3", volume, "m3", "from_pfd",
                        f"Tamaño S del equipo {block.eq_type} (m³).")
            else:
                raise PFDTranslationError([f"{block.name}: recipiente sin volumen (S = 0); indíquelo en "
                                           "options['volume_m3']."])
            fill = _option(options, "vessel_fill_fraction", assumptions, f"nodes.{uid}.fill_fraction", "-",
                           "Fracción de llenado inicial: el PFD no tiene nivel.")
            lo_f = _option(options, "vessel_min_fraction", assumptions, f"nodes.{uid}.min_fill_fraction", "-",
                           "Nivel mínimo de parada.")
            hi_f = _option(options, "vessel_max_fraction", assumptions, f"nodes.{uid}.max_fill_fraction", "-",
                           "Nivel máximo de parada.")
            capacity = rho * volume
            mass, low, high, mode = fill * capacity, lo_f * capacity, hi_f * capacity, "variable"
            origin = "user" if "vessel_fill_fraction" in options else "assumed_default"
            _record(assumptions, f"nodes.{uid}.initial_mass_kg", mass, "kg", origin,
                    f"Densidad · volumen · llenado = {rho:.6g} · {volume:.6g} · {fill:g}; inventario variable "
                    f"entre {low:.6g} y {high:.6g} kg.")
        else:
            key = "exchanger_residence_s" if unit["kind"] in ("exchanger", "exchanger_side") else "pass_through_residence_s"
            prefix = unit.get("target", f"nodes.{uid}")
            if block.name in holdups:
                mass = float(holdups[block.name]) / (2 if unit["kind"] == "exchanger_side" else 1)
                _record(assumptions, f"{prefix}.initial_mass_kg", mass, "kg", "user", "Masa retenida.")
            else:
                tau = _option(options, key, assumptions, f"{prefix}.residence_s", "s",
                              "Tiempo de residencia supuesto: el PFD no da volumen retenido para este equipo.")
                minimum = float(options.get("minimum_holdup_kg", DEFAULTS["minimum_holdup_kg"]))
                mass = max(throughput * tau, minimum)
                _record(assumptions, f"{prefix}.initial_mass_kg", mass, "kg",
                        "user" if key in options else "assumed_default",
                        f"Caudal · residencia = {throughput:.6g} kg/s · {tau:g} s (mínimo {minimum:g} kg); "
                        "inventario fijo.")
            low, high = FIXED_MASS_BAND[0] * mass, FIXED_MASS_BAND[1] * mass
        node = {"id": uid, "fluid": fid, "initial_mass_kg": mass, "min_mass_kg": low, "max_mass_kg": high,
                "initial_temperature_K": T_K, "initial_tracer_mass_fraction": 0.0, "inventory_mode": mode,
                "heat_power_W": 0.0, "ua_ambient_W_K": ua_ambient}
        residences.append(mass / throughput if throughput > 0 else 0.0)
        if "role" not in unit:
            nodes.append(node)
        if unit["kind"] == "exchanger_side":
            hx_pairs.setdefault(unit["block"], {})[unit["side"]] = (node, heat, unit)
            continue
        node["heat_power_W"] = heat
        duty_W = 1000.0 * float(block.duty or 0.0)
        _record(assumptions, f"nodes.{uid}.heat_power_W", heat, "W", "from_pfd",
                f"Potencia neta que reproduce las temperaturas del PFD con el Cp del fluido; "
                f"duty declarado en el PFD: {duty_W:.6g} W.")
        if abs(heat - duty_W) > max(1e-3 * max(abs(heat), abs(duty_W)), 1.0):
            warnings.append(f"{block.name}: el duty del PFD ({duty_W:.6g} W) difiere de la potencia que "
                            f"reproduce sus temperaturas ({heat:.6g} W); la red usa la segunda.")
    exchangers, components, extra_edges = {}, [], []
    for bid, pair in hx_pairs.items():
        if bid in exchanger_ids:
            component, closure_node, report = _distributed_exchanger(
                blocks[bid], exchanger_ids[bid], pair, fluids, options, assumptions, warnings, reasons, used, residences)
            if component is not None:
                components.append(component)
                exchangers[blocks[bid].name] = report
                if closure_node is not None:
                    nodes.append(closure_node)
                    extra_edges.append((f"{exchanger_ids[bid]}.hot_out", closure_node["id"],
                                        report["hot_mass_flow_kg_s"], pair["tube" if pair["tube"][2]["role"] == "hot" else "shell"][2]))
            continue
        block = blocks[bid]
        (n_t, q_t, u_t), (n_s, q_s, u_s) = pair["tube"], pair["shell"]
        hot, cold = ((n_t, q_t), (n_s, q_s)) if u_t["ins"][0].temperature >= u_s["ins"][0].temperature \
            else ((n_s, q_s), (n_t, q_t))
        q_cold, q_hot = cold[1], -hot[1]
        gap = hot[0]["initial_temperature_K"] - cold[0]["initial_temperature_K"]
        if q_cold <= 0 or gap <= 0:
            reasons.append(f"{block.name}: el modelo agrupado de dos inventarios necesita calor positivo y salida "
                           f"caliente sobre la fría (Q = {q_cold:.6g} W, ΔT de salidas = {gap:.6g} K).")
            continue
        ua = q_cold / gap
        link_id = _ident(f"{block.name}_pared", used, "L")
        heat_links.append({"id": link_id, "first": hot[0]["id"], "second": cold[0]["id"], "ua_W_K": ua})
        hot[0]["heat_power_W"] = q_cold - q_hot
        _record(assumptions, f"heat_links.{link_id}.ua_W_K", ua, "W/K", "from_pfd",
                f"UA = Q / (T salida caliente − T salida fría) del modelo agrupado; Q del lado frío = {q_cold:.6g} W. "
                "No es el UA de diseño del equipo.")
        _record(assumptions, f"nodes.{hot[0]['id']}.heat_power_W", q_cold - q_hot, "W", "from_pfd",
                f"Cierre entre los dos lados con Cp constantes (lado caliente cede {q_hot:.6g} W).")
        _record(assumptions, f"nodes.{cold[0]['id']}.heat_power_W", 0.0, "W", "from_pfd",
                "El lado frío solo recibe calor por la pared.")
        exchangers[block.name] = {"model": "lumped", "heat_link": link_id, "UA_W_K": ua, "heat_W": q_cold,
                                  "closure_W": q_cold - q_hot}
    if reasons:
        raise PFDTranslationError(reasons)
    # Con pérdidas al ambiente declaradas, la potencia de cada inventario las
    # compensa para que la condición inicial siga siendo el estacionario del PFD.
    if ua_ambient != 0:
        for node in nodes:
            loss = ua_ambient * (node["initial_temperature_K"] - ambient)
            node["heat_power_W"] += loss
            _record(assumptions, f"nodes.{node['id']}.ambient_loss_compensation_W", loss, "W", "from_pfd",
                    f"Pérdida al ambiente UA · (T − T_amb) en el estacionario, sumada a heat_power_W "
                    f"(total {node['heat_power_W']:.6g} W) para conservar las temperaturas del PFD.")

    edges, edge_of, edge_ids = [], {}, set()
    closure_after = {e[3]["outs"][0].id: e for e in extra_edges}
    for s in streams:
        eid = _ident(s.name or f"s{s.id}", edge_ids, "E")
        edge_of[s.name] = eid
        source, target = stream_endpoint[s.id]["source"], stream_endpoint[s.id]["target"]
        if source in units and "role" in units[source]:
            source += "_out"
        if target in units and "role" in units[target]:
            target += "_in"
        if s.id in closure_after:
            port, closure_id, flow, _ = closure_after[s.id]
            link = _ident(f"{closure_id}_entrada", edge_ids, "E")
            edges.append({"id": link, "source": port, "target": closure_id, "mass_flow_kg_s": flow})
            source = closure_id
        edges.append({"id": eid, "source": source, "target": target, "mass_flow_kg_s": _kg_s(s)})
    source_list = [{"id": sid, "fluid": fluid_of(sid), "temperature_K": s.temperature + 273.15,
                    "tracer_mass_fraction": 0.0} for sid, s in sources.items()]
    _record(assumptions, "sources.*.tracer_mass_fraction / nodes.*.initial_tracer_mass_fraction", 0.0, "-",
            "assumed_default", "Trazador pasivo en cero: el PFD no lo define.")

    temps = [n["initial_temperature_K"] for n in nodes] + [s["temperature_K"] for s in source_list] + [ambient]
    lo_T, hi_T = max(1.0, min(temps) - 60.0), max(temps) + 60.0
    if "duration_s" in options:
        duration = float(options["duration_s"])
        _record(assumptions, "simulation.duration_s", duration, "s", "user", "Duración de la corrida.")
    else:
        factor = float(options.get("duration_residence_factor", DEFAULTS["duration_residence_factor"]))
        duration = float(f"{max(factor * max(residences + [1.0]), 10.0):.3g}")
        _record(assumptions, "simulation.duration_s", duration, "s",
                "user" if "duration_residence_factor" in options else "assumed_default",
                f"{factor:g} veces la mayor residencia de un inventario.")
    samples = int(options.get("samples", DEFAULTS["samples"]))
    interval = duration / samples
    # Con intercambiadores distribuidos el arranque es un estacionario exacto
    # de muchas celdas: la tasa del libro externo de energía del núcleo (estado
    # que parte de 0 J) es solo ruido de redondeo, y con atol = 1e-9 J ese ruido
    # obliga a BDF/Radau a pasos de centésimas de segundo. 1e-4 (kg, J) sigue
    # muy por debajo de las masas y energías de la red.
    atol = 1e-4 if components else 1e-9
    if components:
        _record(assumptions, "simulation.atol", atol, "kg | J", "assumed_default",
                "Tolerancia absoluta del integrador con intercambiadores distribuidos: el libro externo de "
                "energía parte de 0 J y en el estacionario su tasa es ruido de redondeo; con 1e-9 los pasos "
                "se vuelven de centésimas de segundo. rtol = 1e-8 sigue gobernando masas y energías.")
    network = {
        "schema_version": SCHEMA_VERSION,
        "case_id": case_id,
        "title": title or "Red transitoria generada desde el lienzo PFD",
        "provenance": {
            "classification": "documented_adaptation",
            "source": f"Lienzo PFD estacionario traducido por dynamic_pfd_network {ADAPTER_VERSION}.",
            "notes": ("Condición inicial = estacionario del PFD. Inventarios, residencias, niveles, ambiente y "
                      "duración son supuestos del adaptador o del usuario (ver assumptions); no son datos de "
                      "planta. Cp constante por fluido."),
        },
        "fluids": fluids,
        "nodes": nodes,
        "sources": source_list,
        "edges": edges,
        "heat_links": heat_links,
        "heat_exchangers": components,
        "ambient_temperature_K": ambient,
        "simulation": {"duration_s": duration, "output_interval_s": interval, "max_step_s": interval,
                       "rtol": 1e-8, "atol": atol, "method": "BDF",
                       "min_temperature_K": lo_T, "max_temperature_K": hi_T},
        "events": [],
    }
    network = validate_network(network)
    mapping = {"blocks": {}, "streams": edge_of, "sources": {sid: s.name for sid, s in sources.items()}}
    for uid, unit in units.items():
        name = blocks[unit["block"]].name
        if "role" in unit:
            uid = exchanger_ids[unit["block"]]
            if uid in mapping["blocks"].get(name, []):
                continue
        mapping["blocks"].setdefault(name, []).append(uid)
    for report in exchangers.values():
        if report.get("closure_node"):
            mapping["blocks"][blocks[next(b for b, h in exchanger_ids.items() if h == report["id"])].name].append(
                report["closure_node"])
    return {"network": network, "assumptions": assumptions, "mapping": mapping, "warnings": warnings,
            "exchangers": exchangers, "steady_state": steady_state_residual(network),
            "adapter_version": ADAPTER_VERSION}


def compile_solved_copy(fs, **kwargs):
    """Resuelve una COPIA del lienzo con el solver estacionario y la traduce.

    El lienzo original no cambia. Si el solver termina en ``error`` se rechaza.
    Devuelve lo mismo que :func:`compile_flowsheet_to_network` más
    ``solver_status``.
    """
    from flowsheet_model import Flowsheet
    import flowsheet_solver
    clone = Flowsheet.from_dict(copy.deepcopy(fs.to_dict()))
    status = getattr(flowsheet_solver.solve(clone), "overall_status", "unknown")
    if status == "error":
        solver_reason = "El solver estacionario terminó con error; corrija el lienzo antes de traducirlo."
        try:
            compile_flowsheet_to_network(clone, **kwargs)
        except PFDTranslationError as exc:      # causas estructurales: más útiles que el error del solver
            raise PFDTranslationError(exc.reasons + [solver_reason]) from None
        raise PFDTranslationError([solver_reason])
    result = compile_flowsheet_to_network(clone, **kwargs)
    result["solver_status"] = status
    if status != "ok":
        result["warnings"].insert(0, f"El solver estacionario terminó con estado {status!r}.")
    return result


def steady_state_residual(network):
    """Derivadas del modelo de red en t = 0: deben ser ≈ 0 si la red arranca en
    el estacionario. Usa el ensamblador de producción (no es una referencia
    independiente; la independiente es la simulación del gate)."""
    from dynamic_network import _initial_state, _rates
    from dynamic_network_components import prepare_multifluid_network
    graph = prepare_multifluid_network(network)[1]
    state = _initial_state(graph)
    rates, external, absolute, _, _ = _rates(graph, state)
    inventory = state.reshape((-1, 3))
    cp = np.array([graph.get("_materials", {}).get(n["id"], graph["fluid"])["cp_J_kg_K"] for n in graph["nodes"]])
    temperature = REFERENCE_TEMPERATURE_K + inventory[:, 1] / (inventory[:, 0] * cp)
    dT = (rates[:, 1] - cp * (temperature - REFERENCE_TEMPERATURE_K) * rates[:, 0]) / (inventory[:, 0] * cp)
    scale = max(float(absolute[1]), 1e-300)
    return {"max_abs_dT_dt_K_s": float(np.max(np.abs(dT))),
            "max_abs_dM_dt_kg_s": float(np.max(np.abs(rates[:, 0]))),
            "max_relative_energy_rate": float(np.max(np.abs(rates[:, 1]))) / scale}


def assumptions_table(result):
    """Filas legibles (destino, valor, unidad, procedencia, detalle) para la UI."""
    return [[a["target"], f"{a['value']:.6g}" if isinstance(a["value"], (int, float)) else str(a["value"]),
             a["unit"], a["provenance"], a["detail"]] for a in result["assumptions"]]
