"""
STREAM_ENTHALPY — entalpía térmica de corrientes (FUENTE ÚNICA).

Entalpía física "térmica" (sensible + latente) referida a líquido a
T_REF=25 °C, o gas a 25 °C para gases permanentes, en kJ/kg.
Desviación por presión: el vapor de agua pura va por IF97 (A2) y el vapor
de las demás corrientes suma la entalpía residual de Peng-Robinson a toda
presión (D1, ``vapor_residual``); el líquido no la lleva.
Integra Cp de cada fase y utiliza un salto de referencia fijo; NO añade
ΔHvap(T) al calor sensible de gas (eso viola dh/dT=Cp). NO incluye
entalpía de formación ni de mezcla (es
una entalpía física de corriente, consistente entre corrientes de igual
composición), por lo que la variación a través de un bloque captura el
cambio sensible/latente — para un HX coincide con el duty térmico.

ESTE módulo es la ÚNICA implementación de entalpía de corriente del
proyecto.  El solver (flowsheet_solver._stream_enthalpy_kW) y la UI
(stream_bubbles, stream_inspector, flowsheet_qt) consumen las MISMAS
funciones de acá — antes había una copia divergente en el solver que
resolvía cp/Δh_vap mejor (vía main_component, components.py legacy y
overrides) mientras la UI caía a 0 silencioso.  Unificadas en la versión
del solver (canónica) en PR-C.

Convención de "no resoluble": las funciones devuelven None (no 0) cuando
no pueden resolver cp/Δh_vap, para que la UI muestre "n/d" en vez de un 0
engañoso.

API:
  specific_enthalpy_kJ_kg(composition, T_C, phase, vapor_fraction=0.0) -> float|None
  stream_enthalpy_kW(stream)                ṁ·h  → kW (potencia entálpica) | None
  block_delta_h_kW(streams_in, streams_out) Σ_out − Σ_in  → kW | None
"""
from __future__ import annotations

import copy
import math
from functools import lru_cache
from typing import Dict, List, Optional

# Constantes compartidas con el modelo (single source of truth).  Fallback
# defensivo por si flowsheet_model no está disponible al importar.
try:
    from flowsheet_model import T_REF_C, SEC_PER_YEAR, TM_TO_KG
except Exception:                       # pragma: no cover
    T_REF_C = 25.0
    SEC_PER_YEAR = 8760.0 * 3600.0
    TM_TO_KG = 1000.0


# ──────────────────────────────────────────────────────────────────────
# Resolución stream-aware de propiedades (movida desde flowsheet_solver
# en PR-C — era la versión canónica que resolvía más casos).
# ──────────────────────────────────────────────────────────────────────
def _canonical_caloric_name(name):
    import thermo_db
    import components
    component = thermo_db.get(name) or components.get(name)
    return component.name if component is not None else name


def _component_qualities(s):
    """Validate an explicit species allocation; unused reaction keys allowed."""
    declared = getattr(s, "component_vapor_fractions", {})
    if not isinstance(declared, dict):
        return None
    result = {}
    for name, fraction in declared.items():
        if not isinstance(fraction, (int, float)) or not math.isfinite(fraction) or not 0 <= fraction <= 1:
            return None
        key = _canonical_caloric_name(name)
        if key in result and result[key] != fraction:
            return None
        result[key] = fraction
    composition = s.composition or ({s.main_component: 1.0} if s.main_component else {})
    if result and any(w > 0 and _canonical_caloric_name(name) not in result
                      for name, w in composition.items()):
        return None
    return result


# ──────────────────────────────────────────────────────────────────────
# Fase vacía y especies supercríticas (auditoría del solver, hallazgo H1).
#
# 1. Una corriente con ``phase=''`` (sin rotular) ya no se evalúa como
#    líquido en silencio. Su fase sale de la MISMA función que usa el
#    solver (flowsheet_solver._infer_phase_from_TP: NRTL + Antoine, o la
#    EOS para un compuesto sin Antoine) a la T y P de la corriente; si
#    NRTL no resuelve una mezcla, el flash φ-φ de Peng-Robinson. Si todas
#    las especies están sobre su Tc, es gas. Si nada de eso resuelve (sin
#    presión, sales, azúcares o sólidos sin constantes), se usa líquido y
#    el solver avisa con [W-FASE-VACIA] (``empty_phase_resolution``).
# 2. Una especie a T >= Tc no tiene líquido. Dentro de una corriente
#    líquida (o en la parte líquida de una bifásica) se trata como GAS
#    DISUELTO: su entalpía es la de gas ideal a T (salto de referencia +
#    ∫Cp_gi). Es la referencia de la ley de Henry (soluto a dilución
#    infinita referido a su gas ideal); el calor de disolución se
#    desprecia. La entalpía residual de PR solo la lleva la fase vapor.
# 3. En una bifásica sin asignación por especie, las especies
#    supercríticas van enteras al vapor y la fracción restante se reparte
#    entre las condensables: β_c = max(0, (β − w_nc)/(1 − w_nc)). Con una
#    asignación explícita (``component_vapor_fractions``) se respeta la
#    asignación y vale el punto 2 para lo que quede disuelto.
# Detalle y números en docs/H1_GASES_COMO_LIQUIDO.md.
# ──────────────────────────────────────────────────────────────────────
def _composition_of(s):
    return s.composition or ({s.main_component: 1.0} if s.main_component else {})


def _is_supercritical(name, T_C):
    """True si la especie está a T >= Tc (no puede existir como líquido).

    Las especies con Cp de fase condensada (partículas) no entran: su
    «líquido» es un sólido arrastrado.
    """
    import thermo_db as td
    c = td.get(name) if name else None
    return (c is not None and c.tc_c is not None and not c.cp_condensed_powers
            and math.isfinite(T_C) and T_C >= c.tc_c)


@lru_cache(maxsize=65536)
def _empty_phase_cached(comp_items, T_C, p_bar):
    names = [n for n, _ in comp_items]
    if names and all(_is_supercritical(n, T_C) for n in names):
        return "vapor", 1.0, "supercritica"
    if p_bar is not None and math.isfinite(p_bar) and p_bar > 0:
        try:
            import flowsheet_solver as fsv
            phase, vf = fsv._infer_phase_from_TP(dict(comp_items), T_C + 273.15, p_bar)
        except Exception:                                  # pragma: no cover
            phase, vf = "", 0.0
        if phase == "vapor":
            return "vapor", 1.0, "inferida"
        if phase == "liquid":
            return "liquid", 0.0, "inferida"
        if phase == "two_phase" and math.isfinite(vf) and 0 <= vf <= 1:
            return "two_phase", float(vf), "inferida"
        eos_result = _empty_phase_eos(comp_items, T_C, p_bar)
        if eos_result is not None:
            return eos_result
    return "liquid", 0.0, "sin_inferir"


def _empty_phase_eos(comp_items, T_C, p_bar):
    """Respaldo cuando NRTL/Antoine no resuelve: flash φ-φ de Peng-Robinson.

    Es el mismo respaldo que _infer_phase_from_TP usa para un compuesto
    sin Antoine, extendido a mezclas. None si falta Tc/Pc/ω o la masa
    molar de alguna especie, o si el flash no converge.
    """
    import eos
    import thermo_db as td
    names, moles, mws = [], [], []
    for name, w in comp_items:
        c = td.get(name)
        if c is None or not c.mw > 0 or eos._eos_consts(name) is None:
            return None
        names.append(name)
        moles.append(w / c.mw)
        mws.append(c.mw)
    try:
        result = eos.flash_TP_eos(names, moles, T_C + 273.15, p_bar)
    except Exception:                                      # pragma: no cover
        return None
    if result is None or result.get("V_frac") is None:
        return None
    V = result["V_frac"]
    if not math.isfinite(V) or not 0 <= V <= 1:
        return None
    if V >= 1 - 1e-8:
        return "vapor", 1.0, "inferida_eos"
    if V <= 1e-8:
        return "liquid", 0.0, "inferida_eos"
    vapor = sum(V * y * mw for y, mw in zip(result["y"], mws))
    liquid = sum((1 - V) * x * mw for x, mw in zip(result["x"], mws))
    if vapor + liquid <= 0:
        return None
    return "two_phase", vapor / (vapor + liquid), "inferida_eos"


def empty_phase_resolution(s):
    """Fase con que se evalúa una corriente sin rotular (``phase=''``).

    Devuelve (fase, fracción de vapor másica, origen) con origen en
    "inferida" (flowsheet_solver._infer_phase_from_TP a T y P),
    "inferida_eos" (flash de Peng-Robinson si NRTL no resolvió),
    "supercritica" (todas las especies sobre su Tc) o "sin_inferir"
    (líquido; el solver lo avisa con [W-FASE-VACIA]). None si la
    composición no es válida.
    """
    comp = _composition_of(s)
    if not comp or any(not math.isfinite(w) or w < 0 for w in comp.values()):
        return None
    total = sum(comp.values())
    if total <= 0 or not math.isfinite(s.temperature):
        return None
    try:
        pressure = float(getattr(s, "pressure_bar", None))
    except (TypeError, ValueError):
        pressure = None
    items = tuple(sorted((n, w / total) for n, w in comp.items() if w > 0))
    return _empty_phase_cached(items, float(s.temperature), pressure)


def resolved_vapor_fraction(s):
    """Actual mass quality from explicit allocation, or the bulk phase spec.

    Una corriente sin fase rotulada usa la fase inferida
    (``empty_phase_resolution``), nunca líquido por defecto.
    """
    qualities = _component_qualities(s)
    if qualities is None:
        return None
    if qualities:
        composition = s.composition or ({s.main_component: 1.0} if s.main_component else {})
        if (not composition or any(not math.isfinite(w) or w < 0 for w in composition.values())
                or sum(composition.values()) <= 0):
            return None
        return sum(w * qualities[_canonical_caloric_name(name)]
                   for name, w in composition.items() if w > 0) / sum(composition.values())
    phase = (s.phase or "").lower()
    vapor_fraction = s.vapor_fraction
    if not phase:
        resolved = empty_phase_resolution(s)
        if resolved is None:
            return None
        phase, vapor_fraction, _ = resolved
    quality = (1.0 if phase in ("gas", "vapor") else
               vapor_fraction if phase in ("two_phase", "2ph", "mixed") else 0.0)
    return quality if math.isfinite(quality) and 0 <= quality <= 1 else None


def species_qualities(s):
    """{especie canónica: fracción de vapor másica} con que se evalúa ``s``.

    Asignación explícita (``component_vapor_fractions``) si la hay. Si no,
    la calidad global, salvo en bifásicas: las especies supercríticas van
    enteras al vapor y las condensables se quedan con el resto de la
    calidad, β_c = max(0, (β − w_nc)/(1 − w_nc)). En líquido y vapor la
    calidad es uniforme (una supercrítica en un líquido es gas disuelto,
    ver ``_liquid_enthalpy``). None si no resuelve.
    """
    qualities = _component_qualities(s)
    bulk = resolved_vapor_fraction(s)
    if qualities is None or bulk is None:
        return None
    if qualities:
        return qualities
    comp = _composition_of(s)
    if not comp or any(not math.isfinite(w) or w < 0 for w in comp.values()):
        return {}
    total = sum(comp.values())
    if total <= 0:
        return {}
    names = {}
    for name, w in comp.items():
        if w > 0:
            key = _canonical_caloric_name(name)
            names[key] = names.get(key, 0.0) + w / total
    if 0 < bulk < 1:
        w_nc = sum(w for n, w in names.items() if _is_supercritical(n, s.temperature))
        if w_nc > 0:
            beta_c = max(0.0, (bulk - w_nc) / (1 - w_nc)) if w_nc < 1 else 1.0
            return {n: (1.0 if _is_supercritical(n, s.temperature) else beta_c)
                    for n in names}
    return {n: bulk for n in names}


def _resolve_cp(s, T_eval=None):
    """Devuelve el Cp (kJ/kg·K) de un stream a la temperatura T_eval
    (default = s.temperature).

    Prioridad:
      1. THERMO_DB (DIPPR-100 polinomio cuártico, mucho más preciso a
         alta T) — si el componente está cubierto.
      2. components.py legacy (Cp lineal) — fallback para componentes
         no en thermo_db (genéricos, etc.).
      3. s.cp > 0 (override manual) — constante.
      4. None.
    """
    if T_eval is None:
        T_eval = s.temperature
    # Resolve each species through the same database -> legacy -> manual
    # sequence as enthalpy. A positive partial mixture sum is not a Cp.
    import thermo_db as td
    import components

    composition = s.composition or ({s.main_component: 1.0}
                                      if s.main_component else {})
    if not composition:
        return s.cp if math.isfinite(s.cp) and s.cp > 0 else None
    if any(not math.isfinite(w) or w < 0 for w in composition.values()):
        return None
    total = sum(composition.values())
    if total <= 0:
        return None
    qualities = species_qualities(s)
    if qualities is None:
        return None
    result = 0.0
    for name, fraction in composition.items():
        if fraction == 0:
            continue
        beta = qualities[_canonical_caloric_name(name)]
        # Una especie supercrítica «líquida» es gas disuelto: Cp de gas.
        liquid_phase = "gas" if _is_supercritical(name, T_eval) else "liquid"
        for phase_fraction, component_phase in ((1-beta, liquid_phase), (beta, "gas")):
            if phase_fraction == 0:
                continue
            cp = td.cp_kJ_kg_K(name, T_eval, component_phase)
            if cp is None or not math.isfinite(cp) or not 0.1 <= cp <= 50:
                legacy = components.get(name)
                cp = legacy.cp(T_eval, component_phase) if legacy is not None else None
            if cp is None or not math.isfinite(cp) or cp <= 0:
                cp = s.cp if math.isfinite(s.cp) and s.cp > 0 else None
            if cp is None:
                return None
            result += fraction / total * phase_fraction * cp
    return result



def _resolve_dh_vap(s):
    """ΔH_vap de un stream (kJ/kg).  None si no se puede calcular.

    Prioridad:
      1. s.delta_h_vap_override (manual del user).
      2. THERMO_DB (Clausius-Clapeyron derivado de Antoine — varía con T).
      3. components.py legacy (constante en Tb).
    """
    if s.delta_h_vap_override > 0:
        return s.delta_h_vap_override

    T_eval = s.temperature

    # --- Prioridad 1: thermo_db (Clausius-Clapeyron) ---
    try:
        import thermo_db as _td
    except ImportError:
        _td = None
    if _td is not None:
        if s.composition:
            dh = _td.delta_h_vap_mix_kJ_kg(s.composition, T_eval)
            if dh > 0:
                return dh
        if s.main_component:
            dh = _td.delta_h_vap_kJ_kg(s.main_component, T_eval)
            if dh is not None and dh > 0:
                return dh

    # --- Prioridad 2: components.py legacy ---
    try:
        import components as comp_mod
    except ImportError:
        return None
    if s.composition:
        dh = comp_mod.delta_h_vap_mix(s.composition)
        if dh > 0:
            return dh
    if s.main_component:
        c = comp_mod.get(s.main_component)
        if c is not None:
            return c.dh_vap
    return None


def stream_enthalpy_kW(s) -> Optional[float]:
    """Entalpía total de una corriente referida a T_REF_C, kW.
    Integra Cp(T) con una referencia fija por especie/fase y mezcla por
    fracción másica. Un caudal cero transporta exactamente cero energía.
    Devuelve None para caudales negativos o propiedades no resolubles.
    """
    if not math.isfinite(s.mass_flow) or s.mass_flow < 0:
        return None
    if s.mass_flow == 0:
        return 0.0
    h = _specific_stream_enthalpy(s)
    return None if h is None else s.mass_flow * TM_TO_KG / SEC_PER_YEAR * h


@lru_cache(maxsize=16384)
def _integral_dippr(coefs, mw, lo, hi):
    """Cache numerical integration by immutable coefficients, never name.

    Edits to the property database/overlay naturally produce a new key.
    """
    mid, half = (lo + hi) / 2.0 + 273.15, (hi - lo) / 2.0
    a, b, c, d, e = coefs
    values = []
    for x in (-math.sqrt(3/5), 0.0, math.sqrt(3/5)):
        T = mid + half*x
        cp = ((((e*T+d)*T+c)*T+b)*T+a) / (1000*mw)
        # Match the existing resolver's policy before using its fast path.
        if not math.isfinite(cp) or cp < .1 or cp > 50:
            return None
        values.append(cp)
    return half * (5*values[0] + 8*values[1] + 5*values[2]) / 9


def _integral_cp(s, lo, hi, phase):
    """Three-point Gauss integration: exact for the quartic DIPPR Cp.

    Cp is always evaluated in the requested phase.  Never differentiate
    a temperature-dependent latent heat as though it were sensible heat.
    """
    if s.main_component:
        import thermo_db as td
        comp = td.get(s.main_component)
        if comp is not None and comp.cp_condensed_powers:
            # Outside the validity range Cp is held at the range limit
            # (same policy as thermo_db.cp_J_mol_K; the audit warns).
            low, high = comp.cp_condensed_range_K

            def _cp_at(T):
                return sum(a * T**p for p, a in comp.cp_condensed_powers)

            def _segment(u, v):
                return sum(a * (math.log(v/u) if p == -1 else
                                (v**(p+1)-u**(p+1))/(p+1))
                           for p, a in comp.cp_condensed_powers)

            def _antiderivative(T):
                # Integral of Cp from `low` to T with the clamped Cp.
                if T < low:
                    return _cp_at(low) * (T - low)
                if T > high:
                    return _segment(low, high) + _cp_at(high) * (T - high)
                return _segment(low, T)

            return _antiderivative(hi + 273.15) - _antiderivative(lo + 273.15)
        if comp is not None and phase in ("gas", "vapor") and comp.cp_gas_shomate:
            # Shomate contains E/t², so use its analytic integral rather
            # than the polynomial quadrature. Split at validity boundaries.
            tlo, thi = sorted((lo + 273.15, hi + 273.15))
            cursor, integral = tlo, 0.0
            for aT, bT, a, b, c, d, e in comp.cp_gas_shomate:
                end = min(thi, bT)
                if aT <= cursor <= end:
                    u, v = cursor / 1000, end / 1000
                    integral += 1000 * (a*(v-u) + b*(v*v-u*u)/2
                        + c*(v**3-u**3)/3 + d*(v**4-u**4)/4 - e*(1/v-1/u))
                    cursor = end
                    if cursor >= thi:
                        return (1 if hi >= lo else -1) * integral / comp.mw
            return None
        if comp is not None and comp.mw > 0:
            coefs = comp.cp_gas_coefs if phase in ("gas", "vapor") else comp.cp_liq_coefs
            if coefs is not None:
                integral = _integral_dippr(tuple(coefs), comp.mw, lo, hi)
                if integral is not None:
                    return integral
    probe = copy.copy(s)
    probe.phase = phase
    mid, half = (lo + hi) / 2.0, (hi - lo) / 2.0
    values = [_resolve_cp(probe, mid + half * x)
              for x in (-math.sqrt(3 / 5), 0.0, math.sqrt(3 / 5))]
    if any(v is None or not math.isfinite(v) or v <= 0 for v in values):
        return None
    return half * (5 * values[0] + 8 * values[1] + 5 * values[2]) / 9


def _species_streams(s):
    """Resolve every positive mass fraction, never drop unknown species."""
    comp = s.composition or ({s.main_component: 1.0} if s.main_component else {})
    if not comp:
        return [(1.0, s)]
    if any(not math.isfinite(w) or w < 0 for w in comp.values()):
        return None
    total = sum(comp.values())
    if total <= 0:
        return None
    parts = []
    for name, w in comp.items():
        if w == 0:
            continue
        # A caloric probe only needs these slots, not the complete mutable
        # flowsheet Stream (which carries UI, hydraulic and locking state).
        probe = _CompStream({name: 1.0}, s.temperature, s.phase, s.vapor_fraction)
        probe.main_component = name
        probe.cp = s.cp
        probe.delta_h_vap_override = s.delta_h_vap_override
        parts.append((w / total, probe))
    return parts


def _gas_reference_offset(s):
    """Fixed h_gas(25 C), relative to h_liquid(25 C)=0 where defined.

    Use formation-enthalpy differences when available (Hess' law).
    Otherwise follow liquid sensible -> boiling latent -> gas sensible.
    Permanent gases with Tc below 25 C use gas at 25 C as reference:
    extrapolating a nonexistent liquid to 25 C is not a valid reference.
    This offset is ideal-gas: the pressure departure of the vapor is added
    afterwards by ``vapor_residual`` (D1); excess enthalpy is not modelled.
    """
    import thermo_db as td
    c = td.get(s.main_component) if s.main_component else None
    if c is not None and c.cp_condensed_powers:
        return 0.0  # carried particles retain their condensed reference
    if c is not None and s.delta_h_vap_override <= 0:
        if c.tc_c is not None and c.tc_c <= T_REF_C:
            return 0.0
        if (c.mw > 0 and c.dh_f_gas_kJ_mol is not None
                and c.dh_f_liq_kJ_mol is not None):
            return (c.dh_f_gas_kJ_mol - c.dh_f_liq_kJ_mol) * 1000 / c.mw
    # A manual latent-heat override is anchored at the normal boiling
    # point as well (25 C only when no boiling point is known).
    # A normal boiling point below the reference is still usable if the
    # subcritical liquid Cp and the boiling latent heat are available.
    tb = c.tb_c if c is not None else T_REF_C
    probe = copy.copy(s)
    probe.temperature = tb
    latent = _resolve_dh_vap(probe)
    if latent is None:
        # No liquid reference data: use the declared gas reference at 25 C.
        return 0.0
    hl = _integral_cp(s, T_REF_C, tb, "liquid")
    hg = _integral_cp(s, T_REF_C, tb, "gas")
    if hl is None or hg is None:
        return None
    return hl + latent - hg


def reference_phase_offset_kJ_kg(s, phase="gas"):
    """Reference offset for converting gas-based reaction heat to this basis.

    Reaction balances use sum(m_out * offset) - sum(m_in * offset)
    when combining gas-reference reaction heats with thermal enthalpies.
    """
    if phase not in ("gas", "vapor"):
        return 0.0
    parts = _species_streams(s)
    if parts is None:
        return None
    result = 0.0
    for w, probe in parts:
        offset = _gas_reference_offset(probe)
        if offset is None:
            return None
        result += w * offset
    return result


def _specific_stream_enthalpy(s):
    if not math.isfinite(s.temperature) or s.temperature <= -273.15:
        return None
    qualities = species_qualities(s)
    if qualities is None:
        return None
    bulk_beta = resolved_vapor_fraction(s)
    parts = _species_streams(s)
    if parts is None:
        return None
    # Agua pura (A2): la parte vapor del agua usa IF97 a la presión de la
    # corriente. Un ΔH_vap manual del usuario conserva el modelo anterior.
    pure_water = (s.delta_h_vap_override <= 0 and pure_water_fraction(
        s.composition, s.main_component) is not None)
    pressure = getattr(s, "pressure_bar", None)
    result = 0.0
    for w, probe in parts:
        beta = qualities.get(_canonical_caloric_name(probe.main_component), bulk_beta)
        hl = _liquid_enthalpy(probe, s.temperature) if beta < 1 else 0.0
        hg = None
        if beta > 0 and pure_water and _is_water(probe.main_component):
            hg = water_vapor_enthalpy_if97_kJ_kg(s.temperature, pressure)
        if beta > 0 and hg is None:
            hg = _ideal_gas_enthalpy(probe, s.temperature)
            if hg is None:
                return None
        if hg is None:
            hg = 0.0
        if hl is None:
            return None
        result += w * ((1 - beta) * hl + beta * hg)
    residual = vapor_residual(s)
    if residual is not None and residual["status"] == "aplicado":
        result += residual["h_kJ_kg"]
    return result


def _ideal_gas_enthalpy(s, temperature):
    """h de gas ideal en la base del módulo: salto de referencia + ∫Cp_gi."""
    offset = _gas_reference_offset(s)
    sensible = _integral_cp(s, T_REF_C, temperature, "gas")
    if offset is None or sensible is None:
        return None
    return offset + sensible


# Banda de empalme bajo la Tc: entre T1 = CRITICAL_BLEND_TR·Tc (en K) y Tc
# la h del líquido pasa linealmente del modelo de Cp líquido a la de gas
# ideal. El modelo de Cp no lleva el calor latente a cero en el punto
# crítico (h_g − h_l → 0); sin el empalme h salta en Tc y la inversión
# T(h) cae en el salto. 2 % de Tc es supuesto (banda angosta para no tocar
# líquidos reales: agua sobre 361 °C, CO₂ sobre 24,9 °C, metanol sobre
# 228 °C). En la banda dh/dT es alto, como el Cp real cerca del punto
# crítico, pero no sale de una ecuación de estado.
CRITICAL_BLEND_TR = 0.98


def _liquid_enthalpy(s, temperature):
    """Use a reachable boiling reference for cryogenic permanent gases.

    Their zero is gas at 25 C: cool that gas to Tb, condense there, then
    integrate liquid Cp from Tb. Integrating liquid Cp from 25 C crosses
    the critical point and extrapolates a phase that does not exist.

    Sobre la Tc no hay líquido: la especie es gas disuelto y su entalpía
    es la de gas ideal a T (referencia de Henry, sin calor de disolución).
    Entre CRITICAL_BLEND_TR·Tc y Tc se empalma linealmente con el gas ideal
    para que h(T) sea continua.
    """
    import thermo_db as td
    if _is_supercritical(s.main_component, temperature):
        return _ideal_gas_enthalpy(s, temperature)
    hl = _subcritical_liquid_enthalpy(s, temperature)
    component = td.get(s.main_component) if s.main_component else None
    if hl is None or component is None or component.tc_c is None or component.cp_condensed_powers:
        return hl
    tc_k = component.tc_c + 273.15
    t1_c = CRITICAL_BLEND_TR * tc_k - 273.15
    if temperature <= t1_c:
        return hl
    hg = _ideal_gas_enthalpy(s, temperature)
    if hg is None:
        return None
    weight = (temperature - t1_c) / (component.tc_c - t1_c)
    return hl + weight * (hg - hl)


def _subcritical_liquid_enthalpy(s, temperature):
    """h del líquido con el modelo de Cp (sin empalme crítico)."""
    import thermo_db as td
    component = td.get(s.main_component) if s.main_component else None
    if (component is None or component.tc_c is None
            or component.tc_c > T_REF_C or component.cp_condensed_powers):
        return _integral_cp(s, T_REF_C, temperature, "liquid")
    boiling = component.tb_c
    probe = copy.copy(s)
    probe.temperature = boiling
    latent = _resolve_dh_vap(probe)
    gas_to_boiling = _integral_cp(s, T_REF_C, boiling, "gas")
    liquid_sensible = _integral_cp(s, boiling, temperature, "liquid")
    if latent is None or gas_to_boiling is None or liquid_sensible is None:
        return None
    return gas_to_boiling - latent + liquid_sensible


# ──────────────────────────────────────────────────────────────────────
# Entalpía residual de Peng-Robinson para el vapor (tarea D1 del roadmap).
#
# La referencia no cambia: gas ideal + salto de referencia del modelo
# (ΔH_f gas − líquido o ΔH_vap). A la FASE VAPOR de las corrientes que no
# son agua pura se le suma H^R(T, p) = H(T, p) − H^gi(T) de Peng-Robinson
# (eos.residual_enthalpy_mix; reglas de van der Waals, k_ij = 0). El agua
# pura ya lleva su desviación por IF97 (A2) y no se toca; el líquido sigue
# con el modelo de Cp. Se aplica a TODA presión: h = h_gi + H^R, sin
# umbral ni peso (decisión de Karma, 2026-12-24). El gas ideal es el
# límite p → 0 de H^R, que es continua en p, así que no hay saltos de h
# entre presiones vecinas (una rampa o un escalón los introducían).
# Medición en docs/D1_ENTALPIA_RESIDUAL.md. Sin residual (y con aviso
# [W-EOS-RESIDUAL] del solver) cuando:
#   · alguna especie del vapor no tiene tc_c/pc_bar/omega en thermo_db;
#   · PR no tiene raíz de vapor: una sola raíz con V < V_c,PR = 3,951·b y
#     T < Σ y_i·Tc_i (regla de Kay), es decir, la corriente rotulada vapor
#     es un líquido comprimido para la EOS.
# Un ΔH_vap manual (delta_h_vap_override) conserva el modelo anterior.
# Las especies con Cp de fase condensada (partículas arrastradas) no
# forman parte del vapor.
# ──────────────────────────────────────────────────────────────────────
_PR_VC_OVER_B = 0.30740 / 0.07780   # Z_c / Ω_b de Peng-Robinson = 3,951


def _vapor_moles(s):
    """{nombre: masa en el vapor por kg de corriente} o None si no resuelve."""
    import thermo_db as td
    qualities = species_qualities(s)
    if qualities is None:
        return None
    comp = s.composition or ({s.main_component: 1.0} if s.main_component else {})
    if not comp or any(not math.isfinite(w) or w < 0 for w in comp.values()):
        return None
    total = sum(comp.values())
    if total <= 0:
        return None
    vapor = {}
    for name, w in comp.items():
        if w <= 0:
            continue
        b = qualities[_canonical_caloric_name(name)]
        c = td.get(name)
        if b <= 0 or (c is not None and c.cp_condensed_powers):
            continue
        key = c.name if c is not None else name
        vapor[key] = vapor.get(key, 0.0) + w / total * b
    return vapor


@lru_cache(maxsize=65536)
def _vapor_residual_cached(vapor_items, T_C, p_bar):
    import eos
    import thermo_db as td
    missing = sorted(n for n, _ in vapor_items
                     if eos._eos_consts(n) is None or td.get(n) is None
                     or not td.get(n).mw > 0)
    if missing:
        return {"status": "sin_constantes", "faltan": tuple(missing),
                "h_kJ_kg": 0.0, "s_kJ_kgK": 0.0}
    names = [n for n, _ in vapor_items]
    moles = [m / td.get(n).mw for n, m in vapor_items]   # kmol por kg corriente ×1e-3
    mass = sum(m for _, m in vapor_items)
    n_tot = sum(moles)
    props = [eos._eos_consts(n) for n in names]
    T_K, P_Pa = T_C + 273.15, p_bar * 1e5
    y = [v / n_tot for v in moles]
    state = eos.residual_state_mix(props, y, T_K, P_Pa, "vapor")
    if state is None:
        return {"status": "sin_raiz", "faltan": (), "h_kJ_kg": 0.0, "s_kJ_kgK": 0.0}
    t_pc = sum(yi * p[0] for yi, p in zip(y, props))
    if state["n_roots"] == 1 and state["V_over_b"] < _PR_VC_OVER_B and T_K < t_pc:
        return {"status": "fase_liquida", "faltan": (), "h_kJ_kg": 0.0,
                "s_kJ_kgK": 0.0, "Z": state["Z"]}
    # J/mol × mol/g = J/g = kJ/kg de vapor; × masa de vapor por kg de corriente.
    mw = mass / n_tot
    return {"status": "aplicado", "faltan": (), "Z": state["Z"],
            "h_kJ_kg": state["H_R"] / mw * mass,
            "s_kJ_kgK": state["S_R"] / mw * mass}


def vapor_residual(s):
    """Entalpía y entropía residual de PR de la fase vapor de la corriente.

    Devuelve None si no corresponde (sin vapor, agua pura, ΔH_vap manual o
    sin presión positiva) o un dict con ``status``:
      "aplicado"       h_kJ_kg y s_kJ_kgK por kg de CORRIENTE (no de vapor)
      "sin_constantes" ``faltan``: especies sin tc_c/pc_bar/omega
      "fase_liquida"   PR solo da una raíz de tipo líquido
      "sin_raiz"       la cúbica no tiene raíz física
    En los tres últimos casos el modelo sigue siendo el de gas ideal.
    """
    pressure = getattr(s, "pressure_bar", None)
    try:
        pressure = float(pressure)
        T_C = float(s.temperature)
    except (TypeError, ValueError):
        return None
    if (not math.isfinite(pressure) or pressure <= 0
            or not math.isfinite(T_C) or T_C <= -273.15
            or s.delta_h_vap_override > 0
            or pure_water_fraction(s.composition, s.main_component) is not None):
        return None
    vapor = _vapor_moles(s)
    if not vapor:
        return None
    return _vapor_residual_cached(tuple(sorted(vapor.items())), T_C, pressure)


# ──────────────────────────────────────────────────────────────────────
# IAPWS-IF97 para el vapor de agua pura (tarea A2 del roadmap).
#
# Criterio de «agua pura»: fracción másica de especies que no son agua
# <= PURE_WATER_TOLERANCE (1 ppm). Solo ahí la parte VAPOR del agua usa
# IF97; las trazas siguen con el modelo de Cp y las mezclas no cambian.
# El líquido conserva el modelo de Cp (A1 midió <= 0,18 % de desvío en
# Δh sensible frente a IF97 hasta 250 °C), y así no se mueve ninguna
# corriente de agua de enfriamiento ni ejemplo sin vapor.
#
# Traslado del cero: IF97 refiere u = s = 0 al líquido en el punto
# triple; este módulo, al líquido a 25 °C. Desfase constante:
#     h_vap = h_IF97(p_ef, T) − H_REF_IF97,  H_REF_IF97 = h_f,IF97(25 °C)
# (104,838 kJ/kg; el líquido saturado, a 3,17 kPa; a 1 atm serían 0,1
# kJ/kg más). Con desfase constante toda diferencia vapor–vapor
# (turbina, válvula reductora, desobrecalentamiento) es IF97 exacta, y a
# 25 °C el vapor saturado vale h_fg,IF97 = 2441,7 kJ/kg frente a 2442,4
# del modelo anterior (ΔH_f gas − líquido): los balances que mezclan agua
# pura con otras corrientes no saltan por el cambio de cero.
# p_ef = min(p, p_sat(T)): una corriente rotulada vapor por debajo de su
# saturación a p se evalúa como vapor saturado a T (continuo en T).
# Fuera del dominio implementado de IF97 (región 3, T < 0 °C o > 800 °C,
# presión no positiva o ausente) se usa el modelo anterior.
# ──────────────────────────────────────────────────────────────────────
PURE_WATER_TOLERANCE = 1e-6
_BAR_PER_MPA = 10.0


def _is_water(name):
    import thermo_db
    water = thermo_db.get("water")
    return water is not None and thermo_db.get(name) is water


def pure_water_fraction(composition, main_component=""):
    """Fracción másica de agua si la corriente es «agua pura», si no None.

    Agua pura = especies distintas del agua suman <= PURE_WATER_TOLERANCE
    (fracción másica normalizada). Composición vacía: decide
    ``main_component``.
    """
    comp = composition or ({main_component: 1.0} if main_component else {})
    if not comp or any(not math.isfinite(w) or w < 0 for w in comp.values()):
        return None
    total = sum(comp.values())
    if total <= 0:
        return None
    water = sum(w for name, w in comp.items() if w > 0 and _is_water(name)) / total
    return water if water > 0 and 1.0 - water <= PURE_WATER_TOLERANCE else None


@lru_cache(maxsize=1)
def if97_reference_kJ_kg():
    """H_REF_IF97: h IF97 del líquido saturado a 25 °C (cero de este módulo)."""
    import steam_tables as st
    return st.saturation_properties(T_K=T_REF_C + 273.15)["hf_kJ_kg"]


@lru_cache(maxsize=65536)
def _if97_vapor_h(T_C, pressure_bar):
    """h IF97 absoluta del vapor a (p_ef, T) [kJ/kg], o None fuera de dominio."""
    import steam_tables as st
    try:
        T_K = T_C + 273.15
        p_MPa = pressure_bar / _BAR_PER_MPA
        if not (math.isfinite(T_K) and math.isfinite(p_MPa)) or p_MPa <= 0:
            return None
        if T_K <= st.T_R1_MAX_K and p_MPa >= st.saturation_pressure_MPa(T_K):
            return st.saturation_properties(T_K=T_K)["hg_kJ_kg"]
        return st.properties_pT(p_MPa, T_K)["h_kJ_kg"]   # región 2 o ValueError
    except ValueError:
        return None


def water_vapor_enthalpy_if97_kJ_kg(T_C, pressure_bar):
    """Entalpía del vapor de agua pura por IF97 en la base de este módulo.

    h = h_IF97(p_ef, T) − H_REF_IF97 con p_ef = min(p, p_sat(T)).
    Devuelve None fuera del dominio implementado de IF97 o sin presión.
    """
    if pressure_bar is None:
        return None
    try:
        T_C, pressure_bar = float(T_C), float(pressure_bar)
    except (TypeError, ValueError):
        return None
    h = _if97_vapor_h(T_C, pressure_bar)
    return None if h is None else h - if97_reference_kJ_kg()


def _if97_superheat_floor_C(probe, target, lo_C):
    """Cota inferior de T para invertir vapor de agua pura por IF97.

    Por debajo de T_sat(p) el vapor se evalúa saturado a T, y h_g(T) tiene
    un máximo cerca de 235 °C: sobre ~31 bar la función h(T) no es monótona
    entre ese máximo y T_sat(p). Si el objetivo está en la rama
    sobrecalentada (h >= h a T_sat(p)), la raíz se busca desde T_sat(p).
    """
    import steam_tables as st
    if (probe.delta_h_vap_override > 0 or resolved_vapor_fraction(probe) != 1.0
            or pure_water_fraction(probe.composition, probe.main_component) is None):
        return lo_C
    try:
        t_sat = st.saturation_temperature_K(float(probe.pressure_bar) / _BAR_PER_MPA) - 273.15
    except (AttributeError, TypeError, ValueError):
        return lo_C
    saved = probe.temperature
    probe.temperature = t_sat
    h_sat = _specific_stream_enthalpy(probe)
    probe.temperature = saved
    return max(lo_C, t_sat) if h_sat is not None and target >= h_sat else lo_C


def temperature_for_enthalpy(s, target_kW, lo_C=-273.14, hi_C=2000.0):
    """Invert the same fixed-phase caloric model without mutating the stream.

    Returns None for invalid/unbracketed states.  Phase and (mass) quality
    are fixed: a pressure-enthalpy equilibrium flash is a separate problem.
    """
    if s.mass_flow <= 0 or not math.isfinite(target_kW):
        return None
    target = target_kW * SEC_PER_YEAR / (s.mass_flow * TM_TO_KG)
    probe = copy.copy(s)
    lo_C = _if97_superheat_floor_C(probe, target, lo_C)
    # Expand around the current state: avoids evaluating invalid Cp at
    # arbitrary extreme temperatures when the answer is nearby.
    centre = min(max(s.temperature, lo_C), hi_C)
    bracket = []
    for width in (0, 10, 30, 100, 300, 1000, hi_C - lo_C):
        for T in (max(lo_C, centre - width), min(hi_C, centre + width)):
            probe.temperature = T
            h = _specific_stream_enthalpy(probe)
            if h is not None and math.isfinite(h):
                bracket.append((T, h - target))
        bracket.sort()
        for (lo, flo), (hi, fhi) in zip(bracket, bracket[1:]):
            if abs(flo) <= 1e-8:
                return lo
            if flo * fhi <= 0:
                for _ in range(80):
                    mid = (lo + hi) / 2
                    probe.temperature = mid
                    hmid = _specific_stream_enthalpy(probe)
                    if hmid is None:
                        return None
                    fm = hmid - target
                    if abs(fm) <= 1e-8 or hi - lo < 1e-8:
                        return mid
                    if flo * fm <= 0:
                        hi = mid
                    else:
                        lo, flo = mid, fm
                return (lo + hi) / 2
    return None


# ──────────────────────────────────────────────────────────────────────
# Shim composición→stream para reusar la resolución stream-aware desde la
# API basada en composición (la usa la UI: bubbles / inspector).
# ──────────────────────────────────────────────────────────────────────
class _CompStream:
    """Stream mínimo construido desde (composition, T, phase, vfrac) para
    alimentar _resolve_cp / _resolve_dh_vap sin un Stream real."""
    __slots__ = ("composition", "temperature", "phase", "vapor_fraction",
                 "main_component", "cp", "delta_h_vap_override", "mass_flow",
                 "pressure_bar")

    def __init__(self, composition, T_C, phase, vapor_fraction, pressure_bar=None):
        self.composition = composition or {}
        self.temperature = float(T_C)
        self.phase = (phase or "")
        self.vapor_fraction = float(vapor_fraction or 0.0)
        self.main_component = ""
        self.cp = 0.0
        self.delta_h_vap_override = 0.0
        self.mass_flow = 1.0
        self.pressure_bar = pressure_bar


def specific_enthalpy_kJ_kg(composition: Dict[str, float], T_C: float,
                            phase: str = "liquid",
                            vapor_fraction: float = 0.0,
                            pressure_bar: Optional[float] = None) -> Optional[float]:
    """Entalpía específica [kJ/kg] mediante el mismo modelo que el solver.

    h_liq = integral(Cp_liq, 25, T); h_gas = offset + integral(Cp_gas,25,T).
    Two-phase interpolates these with the MASS vapor fraction.  Excess/
    mixing enthalpy is outside this caloric model. Con ``pressure_bar``
    dado, el vapor de agua pura usa IF97 (``water_vapor_enthalpy_if97_kJ_kg``)
    y el vapor de las demás corrientes suma la entalpía residual de
    Peng-Robinson a toda presión (``vapor_residual``).
    Sin presión, modelo anterior.
    """
    sh = _CompStream(composition, T_C, phase, vapor_fraction, pressure_bar)
    return _specific_stream_enthalpy(sh)


def block_delta_h_kW(streams_in: List, streams_out: List) -> Optional[float]:
    """ΔH a través de un bloque [kW] = Σ(ṁ·h)_salida − Σ(ṁ·h)_entrada.
    Para un HX coincide aproximadamente con el duty térmico.

    Devuelve None si ALGUNA corriente no resuelve su entalpía (para no
    reportar un ΔH engañoso construido sobre ceros silenciosos)."""
    h_in = 0.0
    for s in streams_in:
        h = stream_enthalpy_kW(s)
        if h is None:
            return None
        h_in += h
    h_out = 0.0
    for s in streams_out:
        h = stream_enthalpy_kW(s)
        if h is None:
            return None
        h_out += h
    return h_out - h_in
