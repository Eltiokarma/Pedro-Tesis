"""steam_loop_audit.py — validador de seguridad del lazo de vapor (A6.2).

Cuatro advertencias de diseño que se leen de la **topología** del
flowsheet (tipo de equipo, puertos y conexiones) y del estado resuelto de
las corrientes; nunca del nombre ni del tag de un bloque.  Las publica el
auditor unificado (``flowsheet_consistency_audit``) en la categoría
``steam_safety`` con severidad ``warning``.  Criterios, fuentes y
mediciones en ``docs/A6_PSV_AREA_API520.md`` (§ A6.2).

  1. ``prv_sin_psv``      — PRV activa sin PSV en su mismo lado de baja.
  2. ``vapor_humedo``     — condensado en una línea de vapor (cabezal,
                            PRV o desobrecalentador) sin trampa que lo
                            drene antes (golpe de ariete).
     ``usuario_sin_trampa`` — un usuario de vapor descarga su condensado
                            al sistema de condensado (tanque flash,
                            desaireador) sin trampa ni válvula de nivel.
  3. ``flash_sin_alivio`` — tanque flash sin venteo a la atmósfera ni PSV
                            en su espacio de vapor.
  4. ``contrapresion``    — trampa cuya descarga llega a una presión mayor
                            que la que admite su ΔP.

«Mismo lado de presión»: se recorre el grafo sólo a través de bloques que
no cambian la presión de forma intencional (divisores, mezcladores,
cabezales de servicio, mirillas y desobrecalentadores).  Cualquier otro
bloque corta el recorrido: válvulas, trampas, tanques, intercambiadores,
máquinas.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

PRV_EQ = "Valve — pressure reducing"
PSV_EQ = "Valve — relief"
TRAP_EQ = "Steam trap"
FLASH_EQ = "Flash tank — condensate"
DA_EQ = "Deaerator — tray"
DSH_EQ = "Attemperator — spray"
HEADER_EQ = "Utility header"

# Bloques de paso a la misma presión (no cortan el recorrido).
_SAME_P_PREFIXES = ("Splitter", "Mixer — static", "Mixer — inline",
                    "Sight glass", HEADER_EQ, DSH_EQ)
# Elementos de una línea de vapor donde no debe llegar condensado.
_STEAM_LINE_PREFIXES = ("Splitter", HEADER_EQ, PRV_EQ, DSH_EQ)
# Bloques que no son «usuarios» de vapor aunque reciban vapor y entreguen
# agua (equipos del propio lazo o máquinas).
_NOT_USER_KW = ("trap", "flash tank", "deaerator", "pressure reducing",
                "relief", "attemperator", "sight glass", "splitter",
                "mixer", "header", "boiler", "turbine", "pump", "compressor",
                "valve", "condenser")
# Dispositivos que drenan condensado de un usuario: trampa o válvula de
# control de nivel (drenaje controlado de equipos grandes).
_DRAIN_EQ = (TRAP_EQ, "Valve — control globe")

# Venteo atmosférico: tanque a ≤ 1,013 + 0,1 bar a cuyo vapor sale a un
# extremo abierto (supuesto: 0,1 bar es la pérdida de una línea de venteo).
P_ATM_BAR = 1.013
VENT_TOL_BAR = 0.10
# Contrapresión máxima de una trampa termodinámica: 80 % de la presión de
# entrada (Spirax Sarco, hojas técnicas TD; de memoria, sin página).
TD_MAX_BACKPRESSURE_RATIO = 0.80
# ΔP mínima para flotador y termostática (supuesto: umbral numérico; las
# tablas de capacidad de catálogo empiezan alrededor de 0,1 bar).
MIN_DP_BAR = 0.10
# Tolerancia al comparar la contrapresión declarada con la real.
P_TOL_BAR = 0.05
# Título por debajo del cual una corriente de vapor «lleva condensado».
WET_QUALITY = 0.999

_MAX_BLOCKS = 80


# ──────────────────────────────────────────────────────────────────────
# Utilidades de grafo y de estado
# ──────────────────────────────────────────────────────────────────────
def _eq(block) -> str:
    return getattr(block, "eq_type", "") or ""


def _mass_streams(fs, block_id, outgoing: bool):
    key = "src" if outgoing else "dst"
    return [s for s in fs.streams.values()
            if getattr(s, key) == block_id
            and getattr(s, "stream_kind", "mass") == "mass"
            and not getattr(s, "auto_aux", False)]


def _is_same_p(block) -> bool:
    return _eq(block).startswith(_SAME_P_PREFIXES)


def _is_water(s) -> bool:
    import stream_enthalpy as se
    return se.pure_water_fraction(s.composition, s.main_component) is not None


def _quality(s) -> Optional[float]:
    import stream_enthalpy as se
    try:
        return se.resolved_vapor_fraction(s)
    except Exception:
        return None


def _same_p_reach(fs, start_streams) -> Tuple[List, List]:
    """Recorre desde ``start_streams`` a través de bloques de misma
    presión.  Devuelve (bloques alcanzados que cortan el recorrido,
    corrientes que salen a un extremo abierto)."""
    seen = set()
    ends, open_ends = [], []
    frontier = list(start_streams)
    while frontier and len(seen) < _MAX_BLOCKS:
        s = frontier.pop(0)
        if s.dst not in fs.blocks:
            open_ends.append(s)
            continue
        if s.dst in seen:
            continue
        seen.add(s.dst)
        b = fs.blocks[s.dst]
        if _is_same_p(b):
            frontier.extend(_mass_streams(fs, b.id, outgoing=True))
        else:
            ends.append((b, s))
    return ends, open_ends


def _psv_in_zone(fs, start_streams) -> Optional[str]:
    ends, _ = _same_p_reach(fs, start_streams)
    return next((b.name for b, _s in ends if _eq(b) == PSV_EQ), None)


# ──────────────────────────────────────────────────────────────────────
# 1. PRV sin PSV en su lado de baja
# ──────────────────────────────────────────────────────────────────────
def psv_downstream_same_zone(fs, block) -> Optional[str]:
    """Primera PSV alcanzable desde la salida de la PRV sin atravesar nada
    que cambie la presión (ni trampas, ni tanques, ni intercambiadores)."""
    return _psv_in_zone(fs, _mass_streams(fs, block.id, outgoing=True))


def check_prv(fs) -> List[Dict]:
    import steam_station as ss
    out = []
    for b in fs.blocks.values():
        if not ss.is_active_prv(b):
            continue
        feed, _o = ss.prv_streams(fs, b)
        if feed is None or float(feed.mass_flow or 0.0) <= 0:
            continue
        if psv_downstream_same_zone(fs, b) is not None:
            continue
        p_in = float(feed.pressure_bar or 0.0)
        out.append({"code": "prv_sin_psv", "block": b.name, "message": (
            f"{b.name}: PRV sin PSV aguas abajo en su lado de baja "
            f"(ajuste {float(b.prv_set_pressure_bar):.2f} bar a): si falla "
            f"abierta, ese lado queda expuesto a {p_in:.2f} bar a. Poner una "
            f"PSV en el cabezal de baja, antes de cualquier válvula, trampa, "
            f"tanque o equipo (API 521, falla de un control automático; "
            f"ASME VIII UG-125; de memoria)."),
            "data": {"P_in": p_in}})
    return out


# ──────────────────────────────────────────────────────────────────────
# 2. Trampa ausente: condensado en la línea de vapor, usuario sin trampa
# ──────────────────────────────────────────────────────────────────────
def _downstream_of_drain(fs, stream) -> bool:
    """True si la corriente viene (por bloques de misma presión, aguas
    arriba) de la descarga de una trampa o de la salida líquida de un
    tanque flash: es línea de condensado, no de vapor."""
    seen = set()
    frontier = [stream]
    while frontier and len(seen) < _MAX_BLOCKS:
        s = frontier.pop(0)
        if s.src not in fs.blocks or s.src in seen:
            continue
        seen.add(s.src)
        b = fs.blocks[s.src]
        eq = _eq(b)
        if eq == TRAP_EQ:
            return (s.src_port or "") != "vapor"
        if eq == FLASH_EQ:
            return (s.src_port or "") != "vapor"
        if _is_same_p(b):
            frontier.extend(_mass_streams(fs, b.id, outgoing=False))
            continue
        return False
    return False


def check_wet_steam(fs) -> List[Dict]:
    out = []
    for s in fs.streams.values():
        if (getattr(s, "stream_kind", "mass") != "mass"
                or float(s.mass_flow or 0.0) <= 0 or s.dst not in fs.blocks):
            continue
        dst = fs.blocks[s.dst]
        if not _eq(dst).startswith(_STEAM_LINE_PREFIXES):
            continue
        if _eq(dst) == DSH_EQ and (s.dst_port or "") == "agua_in":
            continue
        if not _is_water(s):
            continue
        q = _quality(s)
        if q is None or q <= 0.0 or q >= WET_QUALITY:
            continue
        if _downstream_of_drain(fs, s):
            continue
        out.append({"code": "vapor_humedo", "block": dst.name, "message": (
            f"{dst.name}: le llega vapor con condensado ({s.name}, título "
            f"{q:.3f}) sin trampa que lo drene antes: el condensado que "
            f"corre por una línea de vapor causa golpe de ariete. Poner una "
            f"pierna de drenaje con trampa (puerto «vapor» de la trampa "
            f"hacia el cabezal) antes de este punto (Spirax Sarco, The Steam "
            f"and Condensate Loop, bloque 10; de memoria)."),
            "data": {"stream": s.name, "quality": q}})
    return out


def _is_steam_user(fs, block) -> bool:
    eq = _eq(block).lower()
    if any(kw in eq for kw in _NOT_USER_KW):
        return False
    ins = _mass_streams(fs, block.id, outgoing=False)
    return any(_is_water(s) and float(s.mass_flow or 0) > 0
               and (_quality(s) or 0.0) >= WET_QUALITY for s in ins)


def check_user_without_trap(fs) -> List[Dict]:
    out = []
    for b in fs.blocks.values():
        if not _is_steam_user(fs, b):
            continue
        for s in _mass_streams(fs, b.id, outgoing=True):
            if not _is_water(s) or float(s.mass_flow or 0) <= 0:
                continue
            q = _quality(s)
            if q is None or q >= WET_QUALITY:
                continue
            ends, _ = _same_p_reach(fs, [s])
            bad = [nb for nb, _x in ends if _eq(nb) in (FLASH_EQ, DA_EQ)]
            if not bad or any(_eq(nb) in _DRAIN_EQ for nb, _x in ends):
                continue
            out.append({"code": "usuario_sin_trampa", "block": b.name,
                        "message": (
                f"{b.name}: su condensado ({s.name}) llega a {bad[0].name} "
                f"sin trampa ni válvula de nivel: el vapor vivo pasa al "
                f"sistema de condensado (golpe de ariete por condensación y "
                f"pérdida de vapor). Poner una trampa a la salida del equipo "
                f"(DOE Steam Tip Sheet #1; Spirax Sarco, bloque 11; de "
                f"memoria)."), "data": {"stream": s.name,
                                        "destino": bad[0].name}})
    return out


# ──────────────────────────────────────────────────────────────────────
# 3. Tanque flash sin venteo ni PSV
# ──────────────────────────────────────────────────────────────────────
def check_flash_relief(fs) -> List[Dict]:
    import flash_tank as ft
    out = []
    for b in fs.blocks.values():
        if _eq(b) != FLASH_EQ:
            continue
        ins = [s for s in _mass_streams(fs, b.id, outgoing=False)
               if float(s.mass_flow or 0) > 0]
        if not ins:
            continue
        p_t = float(getattr(b, "flash_tank_pressure_bar", 0.0) or 0.0) \
            or ft.P_ATM_BAR
        outs = _mass_streams(fs, b.id, outgoing=True)
        vap = [s for s in outs if (s.src_port or "") == ft.PUERTO_VAPOR]
        ends, open_ends = _same_p_reach(fs, vap)
        if any(_eq(nb) == PSV_EQ for nb, _x in ends):
            continue
        if open_ends and p_t <= P_ATM_BAR + VENT_TOL_BAR:
            continue
        why = ("sin salida de vapor conectada" if not vap else
               f"a {p_t:.2f} bar a y su vapor no llega a una PSV")
        out.append({"code": "flash_sin_alivio", "block": b.name, "message": (
            f"{b.name}: tanque flash {why}. Un recipiente a presión necesita "
            f"un camino de alivio: venteo a la atmósfera si es un receptor "
            f"atmosférico, o PSV en su espacio de vapor (o en el cabezal al "
            f"que descarga, sin válvulas entre medio) (ASME VIII UG-125 y "
            f"UG-133; de memoria)."),
            "data": {"P_tank": p_t}})
    return out


# ──────────────────────────────────────────────────────────────────────
# 4. Retorno contra contrapresión excesiva
# ──────────────────────────────────────────────────────────────────────
def _receiving_pressure(fs, desc) -> Optional[Tuple[float, str]]:
    """Presión del primer elemento que fija la presión del retorno al que
    descarga la trampa (tanque flash, desaireador o la entrada del bloque
    siguiente), atravesando mirillas, mezcladores y divisores."""
    ends, _open = _same_p_reach(fs, [desc])
    best = None
    for nb, s in ends:
        eq = _eq(nb)
        if eq == FLASH_EQ:
            p = float(getattr(nb, "flash_tank_pressure_bar", 0.0) or 0.0) \
                or P_ATM_BAR
        elif eq == DA_EQ:
            p = float(getattr(nb, "da_pressure_bar", 0.0) or 0.0)
        elif eq.startswith("Pump"):
            continue          # retorno bombeado: la bomba fija la succión
        else:
            p = float(s.pressure_bar or 0.0)
        if p > 0 and (best is None or p > best[0]):
            best = (p, nb.name)
    return best


def check_back_pressure(fs) -> List[Dict]:
    import steam_trap as st
    out = []
    for b in fs.blocks.values():
        if not st.is_trap(b):
            continue
        ins, desc, _vap = st.identify_streams(fs, b)
        ins = [s for s in ins if float(s.mass_flow or 0) > 0]
        if not ins or desc is None:
            continue
        p1 = min(float(s.pressure_bar or 0.0) for s in ins)
        if p1 <= 0:
            continue
        p_decl = float(getattr(b, "trap_back_pressure_bar", 0.0) or 0.0) \
            or st.P_ATM_BAR
        rec = _receiving_pressure(fs, desc)
        p2, where = (p_decl, "la contrapresión declarada")
        if rec is not None and rec[0] > p_decl + P_TOL_BAR:
            p2, where = rec[0], rec[1]
        ttype = getattr(b, "trap_type", "") or "termodinamica"
        if ttype == "termodinamica":
            limit = TD_MAX_BACKPRESSURE_RATIO * p1
            rule = (f"una termodinámica admite hasta "
                    f"{TD_MAX_BACKPRESSURE_RATIO:.0%} de P₁ = {limit:.2f} bar a")
        else:
            limit = p1 - MIN_DP_BAR
            rule = (f"una de {st.TRAP_TYPES.get(ttype, ttype).lower()} "
                    f"necesita ΔP ≥ {MIN_DP_BAR:.1f} bar, P₂ ≤ {limit:.2f} "
                    f"bar a")
        mismatch = rec is not None and rec[0] > p_decl + P_TOL_BAR
        if p2 <= limit and not mismatch:
            continue
        if p2 > limit:
            msg = (f"{b.name}: descarga contra {p2:.2f} bar a ({where}) con "
                   f"{p1:.2f} bar a a la entrada; {rule}. El condensado se "
                   f"queda en el equipo (anegamiento y golpe de ariete): "
                   f"bajar la presión del retorno o subir la del usuario "
                   f"(Spirax Sarco, bloque 11; de memoria).")
        else:
            msg = (f"{b.name}: la trampa se calculó con contrapresión "
                   f"{p_decl:.2f} bar a pero descarga a {where}, a "
                   f"{p2:.2f} bar a: declarar trap_back_pressure_bar = "
                   f"{p2:.2f} para que el revaporizado y la ΔP sean los "
                   f"reales.")
        out.append({"code": "contrapresion", "block": b.name, "message": msg,
                    "data": {"P1": p1, "P2": p2, "P_declarada": p_decl,
                             "limite": limit}})
    return out


CHECKS = (check_prv, check_wet_steam, check_user_without_trap,
          check_flash_relief, check_back_pressure)


def audit_steam_loop(fs) -> List[Dict]:
    """Todas las advertencias del lazo de vapor (lista de dicts con
    ``code``, ``block``, ``message`` y ``data``)."""
    out: List[Dict] = []
    for check in CHECKS:
        out.extend(check(fs))
    return out
