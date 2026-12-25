"""steam_station.py — estación reductora de vapor: válvula reductora (PRV)
y desobrecalentador por inyección de agua (roadmap A3.4).

Válvula reductora (``"Valve — pressure reducing"``, tag ISA ``PCV``)
--------------------------------------------------------------------
Regulador de presión autoactuado: mantiene la presión aguas abajo en su
*presión de ajuste* (``prv_set_pressure_bar``, bar absolutos).

  · Puertos ``entrada`` y ``salida``.
  · Masa y composición pasan iguales (paso directo por tipo «valve»).
  · Presión: la salida queda fijada en la presión de ajuste (lock de origen
    ``solver``, como ``_seed_reactor_pressures``).  Si la entrada llega por
    debajo del ajuste, la válvula queda abierta del todo y no regula: la
    salida toma la presión de la entrada y el solver advierte.
  · Energía: estrangulamiento adiabático sin trabajo → entalpía específica
    conservada (isoentálpico).  La T de salida la invierte el solver con la
    misma función de entalpía de todo el flowsheet (``stream_enthalpy``);
    para vapor de agua pura esa función es IAPWS-IF97 (A2), así que el
    vapor saturado sale sobrecalentado, como en la planta.
  · La salida hereda la fase vapor de la entrada.  Con entrada líquida o
    bifásica advierte: el revaporizado de un líquido que se estrangula es
    del tanque flash (A3.2), no de esta válvula.
  · Gancho de A6: si aguas abajo no hay ninguna PSV (``Valve — relief``),
    advierte «PRV sin PSV aguas abajo».  Es solo ese aviso; el resto de las
    advertencias de seguridad del lazo son de A6.
  · Sin presión de ajuste (0, default) es una válvula de paso como
    cualquier otra.

Desobrecalentador (``"Attemperator — spray"``, tag ``DSH``)
-------------------------------------------------------------
(*Attemperator* es el nombre que usan ASME y los fabricantes para el
desobrecalentador por inyección.  No se llama «Desuperheater» porque la
subcadena «heater» clasifica el bloque como intercambiador en varias
heurísticas del simulador —inspector, auditoría de grados de libertad,
solver— y le pediría un duty que no tiene.)

Inyección de agua en una corriente de vapor sobrecalentado para bajarla a
una temperatura objetivo.

  · Puertos ``entrada`` (vapor), ``agua_in`` (agua de inyección) y
    ``salida`` (vapor desobrecalentado).
  · Objetivo: ``dsh_target_T_C`` (°C) o, si es 0, T_sat(P) +
    ``dsh_sat_margin_K``.  Sin ninguno de los dos el bloque no está activo.
  · Caudal de agua por balance de entalpía con la MISMA función del solver:
        m_agua = m_vapor · (h_vapor − h_obj) / (h_obj − h_agua)
    (ec. de Spirax Sarco, *The Steam and Condensate Loop*, módulo 15.1,
    «Basic desuperheating theory»).  Con h evaluada por ``stream_enthalpy``
    el balance que después verifica el solver cierra exacto y la T que
    invierte para la salida es el objetivo.
  · Advierte si el objetivo cae bajo la saturación (no se puede
    desobrecalentar más sin condensar: se recorta a T_sat), si el vapor ya
    está a o bajo el objetivo, si el agua disponible no alcanza (caudal
    máximo declarado ``dsh_water_max_kg_h`` o caudal de agua fijado por el
    usuario) y si el agua llega a menos presión que el vapor.
  · Presión de salida = la menor de las entradas (regla de propagación del
    solver para bloques de mezcla); ΔP del desobrecalentador 0 (supuesto).

Modelo del agua (documentado en ``docs/A3_4_ESTACION_REDUCTORA.md``): hoy
el vapor de agua pura es IF97 y el líquido sigue con el modelo de Cp (la
tarea A2.3 lo cambia).  El agua de inyección se evalúa con el modelo de Cp;
a 150 °C se desvía −0,3 % de IF97 en Δh desde 25 °C, y eso mueve el caudal
de agua calculado en el mismo orden.

Unidades: caudales del simulador en t/año (8760 h/año) y de la hoja de
datos en kg/h; presiones en bar absolutos.
"""
from __future__ import annotations

import copy
from typing import Dict, List, Optional

PRV_EQ_TYPE = "Valve — pressure reducing"
DSH_EQ_TYPE = "Attemperator — spray"
PSV_EQ_TYPE = "Valve — relief"

KGH_TO_TMA = 8760.0 / 1000.0
P_ATM_BAR = 1.013

_ALIAS_ENTRADA = ("entrada", "alimentacion")
_ALIAS_SALIDA = ("salida", "producto")
_ALIAS_AGUA = ("agua_in",)

# Bloques que no se atraviesan al buscar la PSV aguas abajo de una PRV:
# cambian la presión (máquinas) o son otra PRV (su propio lado de baja).
_NO_TRAVERSE_KW = ("pump", "compressor", "turbine", "fan", "blower",
                   "pressure reducing")


# ──────────────────────────────────────────────────────────────────────
# Utilidades comunes
# ──────────────────────────────────────────────────────────────────────
def _mass_streams(fs, block, outgoing):
    key = "src" if outgoing else "dst"
    return [s for s in fs.streams.values()
            if getattr(s, key) == block.id
            and getattr(s, "stream_kind", "mass") == "mass"
            and not getattr(s, "auto_aux", False)]


def t_sat_C(p_bar: float) -> Optional[float]:
    """T de saturación del agua [°C] a p [bar a] por IF97 (región 4)."""
    import steam_tables as st
    try:
        return st.saturation_temperature_K(float(p_bar) / 10.0) - 273.15
    except (TypeError, ValueError):
        return None


def specific_h(stream) -> Optional[float]:
    """h específica [kJ/kg] con la función del solver (stream_enthalpy)."""
    import stream_enthalpy as se
    return se._specific_stream_enthalpy(stream)


def _is_vapor(s) -> bool:
    return (s.phase or "").lower() in ("vapor", "gas")


def _is_liquid(s) -> bool:
    return (s.phase or "liquid").lower() == "liquid"


def propagate_demand_upstream(fs, stream, value, max_steps=20) -> List[tuple]:
    """Lleva aguas arriba un caudal fijado por demanda (agua del
    desobrecalentador, vapor del desaireador) a través de bloques de paso
    1-entrada/1-salida (válvulas, PRV, mirillas, bombas…).  Sin esto el
    tramo aguas arriba conservaría el caudal de una pasada anterior: la
    regla de masa del solver solo re-deriva salidas.  Se detiene en un
    caudal fijado por el usuario o en un bloque con más corrientes.
    A5: cruza también el mismo lado de un equipo de 4 puertos
    (``shell_out`` → ``shell_in``, ``tube_out`` → ``tube_in``), p. ej. las
    placas que precalientan el makeup con la purga: los dos lados no se
    mezclan, así que el caudal de un lado es el de su entrada.
    Devuelve lo que cambió."""
    from flowsheet_solver import _is_mass_locked
    changed = []
    cur = stream
    for _ in range(max_steps):
        src = fs.blocks.get(cur.src)
        if src is None:
            break
        ins = _mass_streams(fs, src, outgoing=False)
        outs = _mass_streams(fs, src, outgoing=True)
        if len(ins) == 1 and len(outs) == 1:
            up = ins[0]
        else:
            p = (cur.src_port or "")
            want = p[:-4] + "_in" if p.endswith("_out") else None
            cands = [s for s in ins if want and (s.dst_port or "") == want]
            if len(cands) != 1:
                break
            up = cands[0]
        if _is_mass_locked(up):
            break
        if abs(up.mass_flow - value) > 1e-9:
            up.mass_flow = value
            changed.append((up.name, value))
        cur = up
    return changed


def _same_side_out(fs, block, s_in):
    """Salida del mismo lado de un equipo de 4 puertos (``tube_in`` →
    ``tube_out``, ``shell_in`` → ``shell_out``), o None."""
    p = (s_in.dst_port or "")
    if not p.endswith("_in"):
        return None
    want = p[:-3] + "_out"
    return next((s for s in _mass_streams(fs, block, outgoing=True)
                 if (s.src_port or "") == want), None)


def steam_demand(fs, stream, assign: bool = False, _seen=None,
                 path=None) -> Optional[float]:
    """A4: caudal [t/año] que le pide a ``stream`` lo que tiene aguas abajo,
    o None si no se puede saber.

    Es el control de presión de un sistema de vapor visto en estado
    estacionario: la caldera produce lo que piden los usuarios.  Se recorre
    aguas abajo hasta llegar a algo que fija su propio caudal:

      · un caudal fijado por el usuario, o el vapor de un usuario que el
        solver dimensionó por entalpía (``size_declared_hx_utilities``);
      · el vapor del desaireador o el agua de un desobrecalentador, que
        fijan sus propios módulos (se toma el valor actual).

    Y en cada bloque se aplica su balance de masa hacia atrás:

      · divisor pasivo: entrada = Σ salidas;
      · mezclador: la entrada que se busca = salida − las demás entradas
        (las demás las fija lo que tienen aguas arriba, p. ej. el
        revaporizado de un tanque flash);
      · desobrecalentador: vapor = salida / (1 + r), con r = agua/vapor del
        balance de entalpía de ``dsh_state`` (no depende del caudal);
      · caldera con purga declarada: alimentación = vapor / (1 − f);
      · equipo de 4 puertos: el mismo lado (``tube_in`` → ``tube_out``);
      · bloque de 1 entrada y 1 salida: el mismo caudal.

    Cualquier otro caso (producto final, divisor activo, separador…)
    devuelve None: la demanda no se conoce y el llamador no toca nada.
    Con ``assign`` escribe el caudal en cada corriente del camino que no
    esté fijada (usuario o entalpía).  Así el camino queda coherente de una
    vez: la regla de masa del solver solo llena ceros.  Si se pasa un set
    en ``path``, se le agregan los id de los bloques recorridos."""
    from flowsheet_solver import _is_mass_locked
    seen = set() if _seen is None else _seen
    if stream.id in seen:
        return None
    seen.add(stream.id)
    if _is_mass_locked(stream):
        return float(stream.mass_flow)
    b = fs.blocks.get(stream.dst)
    if b is None:
        return None
    if path is not None:
        path.add(b.id)

    def rec(s):
        return steam_demand(fs, s, assign, seen, path)

    ins = _mass_streams(fs, b, outgoing=False)
    outs = _mass_streams(fs, b, outgoing=True)
    eq = (getattr(b, "eq_type", "") or "")
    import deaerator as _da
    import boiler_blowdown as _bd
    d: Optional[float] = None
    if _da.is_deaerator(b):
        _, steam, _, _ = _da.identify_streams(fs, b)
        if _da.is_active_deaerator(b) and stream is steam:
            d = float(stream.mass_flow)
    elif is_active_dsh(b):
        steam, water, out = dsh_streams(fs, b)
        if stream is water:
            d = float(stream.mass_flow)
        elif stream is steam and out is not None:
            d_out = rec(out)
            if d_out is not None:
                d = _dsh_steam_for(fs, b, steam, water, d_out)
    elif _bd.is_active(b, fs):
        feeds, vapor, _ = _bd.identify_streams(fs, b)
        if len(feeds) == 1 and stream is feeds[0] and vapor is not None:
            f, _ = _bd.blowdown_fraction(b)
            d_v = rec(vapor)
            if d_v is not None and f is not None:
                d = d_v / (1.0 - f)
    elif eq.startswith("Splitter"):
        if not getattr(b, "splitter_active", False) and len(ins) == 1 \
                and outs:
            ds = [rec(s) for s in outs]
            if all(x is not None for x in ds):
                d = sum(ds)
    elif eq.startswith("Mixer"):
        if len(outs) == 1:
            d_out = rec(outs[0])
            if d_out is not None:
                d = max(0.0, d_out - sum(float(s.mass_flow or 0.0)
                                         for s in ins if s is not stream))
    elif len(ins) >= 2 and len(outs) >= 2:
        out = _same_side_out(fs, b, stream)
        if out is not None:
            d = rec(out)
    elif len(ins) == 1 and len(outs) == 1:
        d = rec(outs[0])
    if d is not None and assign and abs(stream.mass_flow - d) > 1e-12:
        stream.mass_flow = d
    return d


def _dsh_steam_for(fs, block, steam, water, d_out) -> float:
    """Vapor que necesita el desobrecalentador para entregar ``d_out``
    [t/año] de salida.  Con el agua libre, salida = vapor·(1 + r) y r sale
    del balance de entalpía (no depende del caudal).  Con el agua fijada o
    recortada por su máximo, vapor = salida − agua."""
    m0 = float(steam.mass_flow or 0.0)
    if m0 <= 0:
        steam.mass_flow = 1.0               # sonda: r no depende del caudal
    try:
        st = dsh_state(block, fs)
    finally:
        steam.mass_flow = m0
    from flowsheet_solver import _is_mass_locked
    if st is not None and st["calculable"] and not st["no_alcanza"] \
            and not (water is not None and _is_mass_locked(water)) \
            and st["m_s_kgh"] > 0:
        r = st["m_req_kgh"] / st["m_s_kgh"]
        return d_out / (1.0 + r)
    w = float(water.mass_flow or 0.0) if water is not None else 0.0
    return max(0.0, d_out - w)


# ──────────────────────────────────────────────────────────────────────
# Válvula reductora (PRV)
# ──────────────────────────────────────────────────────────────────────
def is_prv(block) -> bool:
    return (getattr(block, "eq_type", "") or "") == PRV_EQ_TYPE


def is_active_prv(block) -> bool:
    return is_prv(block) and float(
        getattr(block, "prv_set_pressure_bar", 0.0) or 0.0) > 0.0


def prv_streams(fs, block):
    """(entrada | None, salida | None) de la PRV."""
    ins = _mass_streams(fs, block, outgoing=False)
    outs = _mass_streams(fs, block, outgoing=True)
    feed = next((s for s in ins if (s.dst_port or "") in _ALIAS_ENTRADA),
                ins[0] if ins else None)
    out = next((s for s in outs if (s.src_port or "") in _ALIAS_SALIDA),
               outs[0] if outs else None)
    return feed, out


def prv_outlet_pressure(block, fs) -> Optional[float]:
    """Presión de salida que impone la PRV: el ajuste, o la de la entrada
    si llega por debajo (válvula abierta del todo, no regula)."""
    if not is_active_prv(block):
        return None
    feed, _ = prv_streams(fs, block)
    p_set = float(block.prv_set_pressure_bar)
    if feed is not None and float(feed.pressure_bar or 0.0) > 0:
        return min(p_set, float(feed.pressure_bar))
    return p_set


def seed_prv_pressures(fs) -> int:
    """Fija (lock de origen ``solver``) la presión de salida de cada PRV
    activa.  Respeta una presión fijada por el usuario.  Idempotente."""
    n = 0
    for b in fs.blocks.values():
        if not is_active_prv(b):
            continue
        _, out = prv_streams(fs, b)
        if out is None:
            continue
        if getattr(out, "pressure_locked", False) and \
                getattr(out, "pressure_lock_origin", "") not in ("", "heuristic", "solver"):
            continue
        p = prv_outlet_pressure(b, fs)
        out.pressure_bar = p
        out.pressure_locked = True
        out.pressure_lock_origin = "solver"
        n += 1
    return n


def psv_downstream(fs, block, max_blocks: int = 60) -> Optional[str]:
    """Nombre de la primera PSV («Valve — relief») aguas abajo de la PRV,
    o None.  Recorre el grafo desde la salida sin atravesar máquinas ni
    otra PRV.  Gancho del aviso de A6 («PRV sin PSV aguas abajo»)."""
    seen = {block.id}
    frontier = [s.dst for s in _mass_streams(fs, block, outgoing=True)]
    while frontier and len(seen) < max_blocks:
        bid = frontier.pop(0)
        if bid in seen or bid not in fs.blocks:
            continue
        seen.add(bid)
        nb = fs.blocks[bid]
        eq = (nb.eq_type or "")
        if eq == PSV_EQ_TYPE:
            return nb.name
        if any(kw in eq.lower() for kw in _NO_TRAVERSE_KW):
            continue
        frontier.extend(s.dst for s in _mass_streams(fs, nb, outgoing=True))
    return None


def prv_state(block, fs) -> Optional[Dict]:
    """Estado de la PRV con las corrientes actuales (None si no está
    activa o no tiene entrada con caudal)."""
    if not is_active_prv(block):
        return None
    feed, out = prv_streams(fs, block)
    if feed is None or float(feed.mass_flow or 0.0) <= 0:
        return None
    p_in = float(feed.pressure_bar or 0.0)
    p_set = float(block.prv_set_pressure_bar)
    p_out = float(out.pressure_bar) if out is not None else p_set
    avisos: List[str] = []
    regula = p_in > p_set
    if not regula:
        avisos.append(
            f"la entrada llega a {p_in:.2f} bar a, por debajo del ajuste "
            f"{p_set:.2f} bar a: la PRV queda abierta del todo y no regula "
            f"(la salida toma la presión de la entrada)")
    if out is None:
        avisos.append("sin corriente de salida conectada")
    if _is_liquid(feed):
        avisos.append(
            "entrada líquida: la PRV de esta estación es para vapor; el "
            "revaporizado de un líquido estrangulado es del tanque flash "
            "(A3.2) y aquí no se calcula")
    elif not _is_vapor(feed):
        avisos.append(
            "entrada bifásica: la salida conserva la fase de la entrada; el "
            "secado del vapor húmedo al estrangular no se calcula")
    psv = psv_downstream(fs, block)
    if psv is None:
        avisos.append(
            f"PRV sin PSV aguas abajo: si falla abierta, el lado de baja "
            f"queda expuesto a {p_in:.2f} bar a (gancho de A6)")
    T_in = float(feed.temperature)
    T_out = float(out.temperature) if out is not None else None
    ts_in = t_sat_C(p_in) if p_in > 0 else None
    ts_out = t_sat_C(p_out) if p_out > 0 else None
    h_in = specific_h(feed)
    h_out = specific_h(out) if (out is not None
                                and float(out.mass_flow or 0) > 0) else None
    return {
        "P_in": p_in, "P_set": p_set, "P_out": p_out, "regula": regula,
        "T_in": T_in, "T_out": T_out, "Tsat_in": ts_in, "Tsat_out": ts_out,
        "sobrecalentamiento_out": (T_out - ts_out
                                   if T_out is not None and ts_out is not None
                                   and _is_vapor(feed) else None),
        "h_in": h_in, "h_out": h_out,
        "m_kgh": float(feed.mass_flow) / KGH_TO_TMA,
        "psv_aguas_abajo": psv,
        "stream_in": feed, "stream_out": out, "avisos": avisos,
    }


def solve_prvs(fs) -> List[str]:
    """Pasa la fase vapor a la salida de cada PRV activa (sin fase la
    salida se leería líquida y la entalpía del vapor daría una T absurda)
    y devuelve los mensajes de estado y avisos."""
    msgs: List[str] = []
    for b in fs.blocks.values():
        if not is_active_prv(b):
            continue
        feed, out = prv_streams(fs, b)
        if feed is None or out is None:
            continue
        if feed.phase and not getattr(out, "phase_locked", False):
            out.phase = feed.phase
        st = prv_state(b, fs)
        if st is None:
            continue
        msgs.append(f"✓ PRV {b.name}: {st['P_in']:.2f} → {st['P_out']:.2f} "
                    f"bar a (ajuste {st['P_set']:.2f}), isoentálpica")
        for aviso in st["avisos"]:
            msgs.append(f"⚠ PRV {b.name}: {aviso}")
    return msgs


# ──────────────────────────────────────────────────────────────────────
# Desobrecalentador
# ──────────────────────────────────────────────────────────────────────
def is_dsh(block) -> bool:
    return (getattr(block, "eq_type", "") or "") == DSH_EQ_TYPE


def is_active_dsh(block) -> bool:
    return is_dsh(block) and (
        float(getattr(block, "dsh_target_T_C", 0.0) or 0.0) > 0.0
        or float(getattr(block, "dsh_sat_margin_K", 0.0) or 0.0) > 0.0)


def dsh_streams(fs, block):
    """(vapor_in | None, agua_in | None, salida | None)."""
    ins = _mass_streams(fs, block, outgoing=False)
    outs = _mass_streams(fs, block, outgoing=True)
    water = next((s for s in ins if (s.dst_port or "") in _ALIAS_AGUA), None)
    if water is None:
        water = next((s for s in ins if _is_liquid(s)), None)
    steam = next((s for s in ins if s is not water
                  and (s.dst_port or "") in _ALIAS_ENTRADA), None)
    if steam is None:
        steam = next((s for s in ins if s is not water), None)
    out = next((s for s in outs if (s.src_port or "") in _ALIAS_SALIDA),
               outs[0] if outs else None)
    return steam, water, out


def _mixed_composition(streams):
    total = sum(float(s.mass_flow or 0.0) for s in streams)
    mixed: Dict[str, float] = {}
    if total <= 0:
        return mixed
    for s in streams:
        comp = s.composition or ({s.main_component: 1.0}
                                 if s.main_component else {})
        for sp, fr in comp.items():
            mixed[sp] = mixed.get(sp, 0.0) + float(s.mass_flow) * fr / total
    return mixed


def dsh_outlet_pressure(steam, water, out) -> float:
    """Presión de salida: la fijada en la salida o la menor de las
    entradas (regla de propagación del solver para mezclas)."""
    if out is not None and getattr(out, "pressure_locked", False) \
            and float(out.pressure_bar or 0) > 0:
        return float(out.pressure_bar)
    ps = [float(s.pressure_bar) for s in (steam, water)
          if s is not None and float(s.pressure_bar or 0) > 0]
    return min(ps) if ps else float(steam.pressure_bar or P_ATM_BAR)


def dsh_state(block, fs) -> Optional[Dict]:
    """Caudal de agua de inyección y avisos del desobrecalentador."""
    if not is_active_dsh(block):
        return None
    steam, water, out = dsh_streams(fs, block)
    if steam is None or float(steam.mass_flow or 0.0) <= 0:
        return None
    avisos: List[str] = []
    p_out = dsh_outlet_pressure(steam, water, out)
    ts = t_sat_C(p_out)
    t_dec = float(getattr(block, "dsh_target_T_C", 0.0) or 0.0)
    margin = float(getattr(block, "dsh_sat_margin_K", 0.0) or 0.0)
    if t_dec > 0:
        t_obj, origen = t_dec, "declarada"
    else:
        t_obj, origen = (ts + margin if ts is not None else None), \
            f"T_sat + {margin:g} K"
    bajo_sat = False
    if ts is not None and t_obj is not None and t_obj < ts - 1e-9:
        bajo_sat = True
        avisos.append(
            f"objetivo {t_obj:.1f} °C bajo la saturación ({ts:.1f} °C a "
            f"{p_out:.2f} bar a): no se puede desobrecalentar más sin "
            f"condensar; se apunta a vapor saturado")
        t_obj = ts
    m_s = float(steam.mass_flow) / KGH_TO_TMA
    h_s = specific_h(steam)
    # h objetivo: la salida con su composición, en vapor, a (T_obj, P_out).
    probe = copy.copy(out if out is not None else steam)
    mix = _mixed_composition([s for s in (steam, water) if s is not None
                              and float(s.mass_flow or 0) > 0]) \
        or dict(steam.composition or {})
    probe.composition = mix or probe.composition
    probe.main_component = (max(mix, key=mix.get) if mix
                            else steam.main_component)
    probe.phase = "vapor"
    probe.vapor_fraction = 1.0
    probe.pressure_bar = p_out
    probe.temperature = t_obj if t_obj is not None else steam.temperature
    probe.mass_flow = 1.0
    h_obj = specific_h(probe)
    h_w = specific_h(water) if water is not None else None
    m_req = 0.0
    if water is None:
        avisos.append("sin corriente de agua de inyección conectada "
                      "(puerto «agua_in»)")
    elif not _is_liquid(water):
        avisos.append("el agua de inyección no está declarada como líquido")
    if water is not None and \
            float(water.pressure_bar or 0) < float(steam.pressure_bar or 0):
        avisos.append(
            f"el agua llega a {float(water.pressure_bar):.2f} bar a, por "
            f"debajo del vapor ({float(steam.pressure_bar):.2f} bar a): "
            f"no puede inyectarse")
    if None in (h_s, h_obj, h_w) or t_obj is None:
        calculable = False
    else:
        calculable = True
        if steam.temperature <= t_obj + 1e-9 or h_s <= h_obj:
            avisos.append(
                f"el vapor ya entra a {steam.temperature:.1f} °C, a o bajo "
                f"el objetivo {t_obj:.1f} °C: no se inyecta agua")
        elif h_obj <= h_w:
            calculable = False
            avisos.append("el agua de inyección no está más fría que el "
                          "objetivo: no puede desobrecalentar")
        else:
            m_req = m_s * (h_s - h_obj) / (h_obj - h_w)
    m_max = float(getattr(block, "dsh_water_max_kg_h", 0.0) or 0.0)
    water_locked = water is not None and bool(
        getattr(water, "mass_flow_locked", False))
    if water_locked:
        m_disp = float(water.mass_flow) / KGH_TO_TMA
        origen_disp = "caudal de agua fijado"
    elif m_max > 0:
        m_disp = m_max
        origen_disp = "caudal máximo declarado"
    else:
        m_disp, origen_disp = None, ""
    m_w = m_req
    no_alcanza = sobra = False
    if m_disp is not None:
        if m_req > m_disp * (1 + 1e-9):
            no_alcanza = True
            avisos.append(
                f"el agua no alcanza: se requieren {m_req:,.0f} kg/h y el "
                f"{origen_disp} es {m_disp:,.0f} kg/h; la salida queda "
                f"sobre el objetivo")
            m_w = m_disp
        elif water_locked:
            m_w = m_disp
            if m_disp > m_req * (1 + 1e-3) + 1e-9:
                sobra = True
                avisos.append(
                    f"sobra agua: con {m_disp:,.0f} kg/h fijados (se "
                    f"requieren {m_req:,.0f}) la salida quedaría bajo el "
                    f"objetivo y condensaría; el modelo no condensa")
    h_mix = None
    if calculable and (m_s + m_w) > 0:
        h_mix = (m_s * h_s + m_w * h_w) / (m_s + m_w)
    return {
        "P_out": p_out, "Tsat": ts, "T_obj": t_obj, "origen_obj": origen,
        "bajo_saturacion": bajo_sat, "T_in": float(steam.temperature),
        "h_s": h_s, "h_w": h_w, "h_obj": h_obj, "h_mix": h_mix,
        "m_s_kgh": m_s, "m_req_kgh": m_req, "m_w_kgh": m_w,
        "m_w": m_w * KGH_TO_TMA, "m_out": (m_s + m_w) * KGH_TO_TMA,
        "m_out_kgh": m_s + m_w, "m_disp_kgh": m_disp,
        "no_alcanza": no_alcanza, "sobra": sobra, "calculable": calculable,
        "stream_vapor": steam, "stream_agua": water, "stream_out": out,
        "avisos": avisos,
    }


def apply_dsh(block, fs, st) -> List[tuple]:
    """Escribe el caudal de agua, el de salida, la composición y la fase
    de salida.  Respeta los locks.  Devuelve lo que cambió."""
    from flowsheet_solver import _is_mass_locked, _is_comp_locked
    changed = []
    water, out = st["stream_agua"], st["stream_out"]
    if water is not None and not _is_mass_locked(water):
        if abs(water.mass_flow - st["m_w"]) > 1e-9:
            water.mass_flow = max(0.0, st["m_w"])
            changed.append((water.name, water.mass_flow))
        changed += propagate_demand_upstream(fs, water, water.mass_flow)
    if out is not None:
        if not _is_mass_locked(out):
            m_out = st["stream_vapor"].mass_flow + (
                water.mass_flow if water is not None else 0.0)
            if abs(out.mass_flow - m_out) > 1e-9:
                out.mass_flow = m_out
                changed.append((out.name, out.mass_flow))
        if not _is_comp_locked(out):
            mix = _mixed_composition([s for s in (st["stream_vapor"], water)
                                      if s is not None and s.mass_flow > 0])
            if mix:
                out.composition = mix
                out.main_component = max(mix, key=mix.get)
        if not getattr(out, "phase_locked", False):
            out.phase = "vapor"
    return changed


def solve_desuperheaters(fs) -> List[str]:
    """Calcula y aplica el agua de inyección de cada desobrecalentador
    activo.  Devuelve mensajes de estado y avisos."""
    msgs: List[str] = []
    for b in fs.blocks.values():
        st = dsh_state(b, fs)
        if st is None:
            continue
        apply_dsh(b, fs, st)
        if st["T_obj"] is not None:
            msgs.append(f"✓ DSH {b.name}: agua {st['m_w_kgh']:,.0f} kg/h "
                        f"para {st['T_obj']:.1f} °C a {st['P_out']:.2f} bar a")
        for aviso in st["avisos"]:
            msgs.append(f"⚠ DSH {b.name}: {aviso}")
    return msgs
