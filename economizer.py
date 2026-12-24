"""economizer.py — economizador de gases de chimenea (roadmap A3.6).

Qué hace
--------
El eq_type ``"Heat exch. — economizer"`` (tag ``E``) es un banco de tubos
en el ducto de gases de la caldera: el agua de alimentación (BFW) va por
los tubos (``tube_in`` → ``tube_out``) y el gas de combustión por fuera
(``shell_in`` abajo → ``shell_out`` arriba, a la chimenea).  Es un
intercambiador de 4 puertos como los demás «Heat exch.», así que el
solver lo trata con sus lados separados; lo propio del economizador es el
modelo con la T de salida del gas como dato y sus dos avisos:

  · el gas baja del **rocío ácido** declarado (límite de diseño: el
    ácido sulfúrico condensa y corroe; ~120 °C para gas natural y ~150
    °C para combustibles con azufre son los valores de diseño usuales,
    supuesto del usuario editable).  También avisa si el agua ENTRA bajo
    ese límite: con el coeficiente del agua mucho mayor que el del gas,
    el metal del extremo frío queda cerca de la T del agua y condensa
    aunque el gas salga por encima.
  · el agua llega a la **ebullición** (economizador vaporizante,
    *steaming*): h del agua a la salida ≥ h_l(P) de la misma función de
    entalpía.

Balance (estacionario, sin pérdidas al ambiente):

    Q = H_gas,in − H_gas,out(T_gas,out)
    h_agua,out = h_agua,in + Q/ṁ_agua    →  estado por (h, P) del agua pura

con H de ``stream_enthalpy`` (la MISMA del solver), así que Σ(ṁ·h) cierra
exacto.  El estado del agua a la salida sale de la entalpía: líquido
subenfriado, mezcla saturada a T_sat IF97 con su título, o vapor.

Con ``econ_gas_out_C`` = 0 y la T de la salida del gas sin fijar, el
bloque se resuelve como cualquier intercambiador de 4 puertos (la T libre
sale del balance) y aquí solo se evalúan los avisos.

Supuestos (no son datos publicados)
-----------------------------------
  · Sin pérdidas al ambiente ni ΔP (la del gas y la del agua las fija el
    solver hidráulico como en los demás intercambiadores).
  · Rocío ácido: límite declarado por el usuario (default 120 °C), no
    calculado de la composición del gas (no hay SO₃ en el modelo).
  · No dimensiona el banco: el costo usa la curva del enfriador por aire
    de Turton (tubos aleteados con gas por fuera), supuesto.
"""
from __future__ import annotations

import copy
from typing import Dict, List, Optional

import steam_trap as _trap

ECON_EQ_TYPE = "Heat exch. — economizer"
KGH_TO_TMA = _trap.KGH_TO_TMA

PUERTO_GAS_IN = "shell_in"
PUERTO_GAS_OUT = "shell_out"
PUERTO_AGUA_IN = "tube_in"
PUERTO_AGUA_OUT = "tube_out"

ACID_DEW_DEFAULT_C = 120.0

_FUENTE = ("balance Σ(ṁ·h) con la h del solver · estado del agua por "
           "(h, P) y T_sat IF97 (IAPWS R7-97) · rocío ácido: límite "
           "declarado")


def is_economizer(block) -> bool:
    return (getattr(block, "eq_type", "") or "") == ECON_EQ_TYPE


def identify_streams(fs, block):
    """(gas_in, gas_out, agua_in, agua_out) por puerto, None si falta."""
    ins = _trap._mass_streams(fs, block, outgoing=False)
    outs = _trap._mass_streams(fs, block, outgoing=True)

    def port(lst, name, attr):
        return next((s for s in lst if (getattr(s, attr) or "") == name),
                    None)
    return (port(ins, PUERTO_GAS_IN, "dst_port"),
            port(outs, PUERTO_GAS_OUT, "src_port"),
            port(ins, PUERTO_AGUA_IN, "dst_port"),
            port(outs, PUERTO_AGUA_OUT, "src_port"))


def _h_kW(s):
    import stream_enthalpy as se
    try:
        return se.stream_enthalpy_kW(s)
    except Exception:
        return None


def _gas_out_spec(block, go):
    """(T, origen) de la salida del gas, o (None, None)."""
    from flowsheet_solver import _is_temp_locked
    t = float(getattr(block, "econ_gas_out_C", 0.0) or 0.0)
    if t > 0:
        return t, "declarada"
    if go is not None and _is_temp_locked(go):
        return float(go.temperature), "corriente"
    return None, None


def econ_state(block, fs) -> Optional[Dict]:
    """Estado del economizador con las corrientes actuales, o None."""
    import stream_enthalpy as se
    from flowsheet_model import SEC_PER_YEAR, TM_TO_KG
    if not is_economizer(block):
        return None
    gi, go, wi, wo = identify_streams(fs, block)
    if gi is None or wi is None or float(gi.mass_flow or 0) <= 0 \
            or float(wi.mass_flow or 0) <= 0:
        return None
    avisos: List[str] = []
    dew = float(getattr(block, "econ_acid_dew_C", 0.0) or 0.0)
    if dew <= 0:
        dew = ACID_DEW_DEFAULT_C
    base = {"stream_gas_in": gi, "stream_gas_out": go,
            "stream_agua_in": wi, "stream_agua_out": wo, "dew": dew,
            "avisos": avisos, "modelo": False, "spec": None}
    if go is None:
        avisos.append("sin salida de gas («shell_out») conectada")
    if wo is None:
        avisos.append("sin salida de agua («tube_out») conectada")
    if se.pure_water_fraction(wi.composition, wi.main_component) is None:
        avisos.append("el lado de los tubos no es agua pura (> 1 ppm de "
                      "otras especies): el modelo del economizador (IF97) "
                      "no se aplica")
        return base
    P_w = float(wi.pressure_bar or 0.0)
    sat = _trap.saturated_enthalpies(P_w) if P_w > 0 else None
    if sat is None:
        avisos.append(f"P del agua {P_w:.3f} bar a fuera de la saturación "
                      f"IF97 implementada")
        return base
    T_sat, h_l, _h_g = sat
    k = TM_TO_KG / SEC_PER_YEAR            # (t/a) → (kg/s)
    H_gi, H_wi = _h_kW(gi), _h_kW(wi)
    if H_gi is None or H_wi is None:
        avisos.append("entalpía de una entrada sin resolver")
        return base
    T_go, spec = _gas_out_spec(block, go)
    if T_go is not None:
        probe = copy.copy(gi)
        probe.temperature = T_go
        H_go = _h_kW(probe)
        if H_go is None:
            avisos.append(f"entalpía del gas a {T_go:.1f} °C sin resolver")
            return base
    elif go is not None and wo is not None:
        # sin dato propio: lo resolvió el intercambiador genérico
        H_go = _h_kW(go)
        T_go = float(go.temperature)
        if H_go is None:
            return base
    else:
        return base
    Q = H_gi - H_go
    h_wo = (H_wi + Q) / (wi.mass_flow * k)
    w_state = _trap.isenthalpic_state(h_wo, P_w, wi.composition,
                                      T_guess=wi.temperature)
    if w_state is None:
        avisos.append("no se pudo resolver el estado del agua a la salida")
        return base
    T_wo = w_state["T"]
    T_gi, T_wi = float(gi.temperature), float(wi.temperature)
    # ── avisos ──
    if Q <= 0:
        avisos.append(f"el gas no se enfría (entra a {T_gi:.1f} °C, sale a "
                      f"{T_go:.1f} °C): no recupera calor")
    if w_state["phase"] != "liquid":
        beta = w_state["beta"]
        avisos.append(
            f"EL AGUA LLEGA A EBULLICIÓN (economizador vaporizante): h = "
            f"{h_wo:.1f} ≥ h_l = {h_l:.1f} kJ/kg a {P_w:.2f} bar a, sale a "
            f"T_sat {T_sat:.1f} °C con título {beta:.3f}; un economizador "
            f"no vaporizante necesita más caudal de agua, más presión o "
            f"menos enfriamiento del gas")
    if T_go < dew:
        avisos.append(
            f"el gas sale a {T_go:.1f} °C, bajo el límite de rocío ácido "
            f"declarado ({dew:.0f} °C): condensación ácida y corrosión en "
            f"el extremo frío y la chimenea")
    if T_wi < dew:
        avisos.append(
            f"el agua entra a {T_wi:.1f} °C, bajo el límite de rocío ácido "
            f"({dew:.0f} °C): el metal del extremo frío queda cerca de la T "
            f"del agua y condensa ácido aunque el gas salga más caliente")
    if T_go < T_wi - 1e-6:
        avisos.append(
            f"cruce de temperaturas: el gas saldría a {T_go:.1f} °C, más "
            f"frío que el agua que entra ({T_wi:.1f} °C)")
    if T_wo > T_gi + 1e-6:
        avisos.append(
            f"cruce de temperaturas: el agua saldría a {T_wo:.1f} °C, más "
            f"caliente que el gas que entra ({T_gi:.1f} °C)")
    m_w_kgh = wi.mass_flow / KGH_TO_TMA
    base.update({
        "modelo": spec is not None, "spec": spec, "Q_kW": Q,
        "T_gas_in": T_gi, "T_gas_out": T_go, "T_agua_in": T_wi,
        "T_agua_out": T_wo, "P_agua": P_w, "T_sat": T_sat, "h_l": h_l,
        "h_agua_in": H_wi / (wi.mass_flow * k), "h_agua_out": h_wo,
        "fase_agua": w_state["phase"], "beta_agua": w_state["beta"],
        "approach": T_sat - T_wo, "m_agua_kgh": m_w_kgh,
        "m_gas_kgh": gi.mass_flow / KGH_TO_TMA,
        "H_gas_out": H_go,
    })
    return base


def apply_economizer(block, fs, st=None) -> bool:
    """Escribe las dos salidas cuando la T del gas es un dato."""
    from flowsheet_solver import (_is_mass_locked, _is_temp_locked,
                                  _is_comp_locked, _is_pressure_locked,
                                  _is_phase_locked)
    st = st if st is not None else econ_state(block, fs)
    if st is None or not st["modelo"]:
        return False
    set_ = _trap._set
    changed = False
    gi, go = st["stream_gas_in"], st["stream_gas_out"]
    wi, wo = st["stream_agua_in"], st["stream_agua_out"]
    if go is not None:
        changed |= set_(go, "mass_flow", gi.mass_flow, _is_mass_locked(go))
        changed |= set_(go, "pressure_bar", gi.pressure_bar,
                        _is_pressure_locked(go))
        changed |= set_(go, "phase", gi.phase, _is_phase_locked(go))
        changed |= set_(go, "temperature", st["T_gas_out"],
                        _is_temp_locked(go))
        if not _is_comp_locked(go) and go.composition != gi.composition:
            go.composition = dict(gi.composition)
            go.main_component = gi.main_component
            changed = True
    if wo is not None:
        two = st["fase_agua"] == "two_phase"
        changed |= set_(wo, "mass_flow", wi.mass_flow, _is_mass_locked(wo))
        changed |= set_(wo, "pressure_bar", st["P_agua"],
                        _is_pressure_locked(wo))
        changed |= set_(wo, "phase", st["fase_agua"], _is_phase_locked(wo))
        changed |= set_(wo, "vapor_fraction",
                        st["beta_agua"] if two else 0.0,
                        _is_phase_locked(wo))
        changed |= set_(wo, "temperature", st["T_agua_out"],
                        _is_temp_locked(wo))
        if not _is_comp_locked(wo):
            if wo.composition != wi.composition:
                wo.composition = dict(wi.composition)
                changed = True
            if wo.main_component != "water":
                wo.main_component = "water"
    return changed


def solve_economizers(fs) -> List[str]:
    msgs = []
    for b in fs.blocks.values():
        if not is_economizer(b):
            continue
        st = econ_state(b, fs)
        if st is None:
            continue
        apply_economizer(b, fs, st)
        if "Q_kW" in st:
            msgs.append(
                f"✓ Economizador {b.name}: {st['Q_kW']:,.0f} kW, gas "
                f"{st['T_gas_in']:.0f} → {st['T_gas_out']:.0f} °C, agua "
                f"{st['T_agua_in']:.0f} → {st['T_agua_out']:.1f} °C")
        for aviso in st["avisos"]:
            msgs.append(f"⚠ Economizador {b.name}: {aviso}")
    return msgs
