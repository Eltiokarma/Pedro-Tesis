"""steam_savings.py — indicadores del lazo de vapor y comparador de medidas
de ahorro (roadmap A5).

Qué hace
--------
1. **Indicadores** de cualquier flowsheet resuelto que tenga un lazo de
   vapor (una caldera con salida de vapor de agua pura):

   · eficiencia de la caldera (PCI), por el método directo y por el de
     pérdidas en chimenea;
   · % de retorno de condensado y fracción de makeup;
   · vapor flash recuperado y venteado;
   · costo del vapor en USD/t con los precios de ``econ_defaults.py``
     (combustible y electricidad) y el del agua de reposición.

2. **Comparador «sin medida / con medida»** para seis medidas: recuperar
   el revaporizado (flash), retornar condensado, reparar trampas,
   economizador, recuperar la purga y aislar líneas.  Cada medida se
   aplica como **una modificación de una copia del flowsheet** (bloques y
   corrientes nuevos, cortados o reconfigurados) y la copia se vuelve a
   resolver con el solver de siempre.  La única que no se puede armar con
   bloques es el aislamiento (el simulador no tiene pérdidas de calor de
   tuberías): va por una correlación de convección natural y radiación,
   con fuente, y queda marcada «correlación, no re-resuelto».

   Una de las dos variantes es siempre el caso base.  Si el base ya tiene
   la medida (p. ej. el economizador del ejemplo lácteo), la variante
   «sin» se la quita; si no la tiene, la variante «con» se la pone.  El
   ahorro es siempre costo(sin) − costo(con).

Cierre del lazo
---------------
Cambiar el lazo cambia la alimentación de la caldera, el makeup y el
caudal de humos.  ``resolver_lazo`` los cierra así:

  · Si el solver ya calcula alimentación y makeup (PR #198,
    ``deaerator.solve_auto_makeup``) y la copia no los tiene fijados, no
    hay nada que hacer.  Si el flowsheet los trae fijados (el ejemplo de
    ``main`` antes de #198), se ajustan por Gauss-Newton sobre el
    desbalance de masa de todos los bloques, resolviendo el flowsheet
    entero en cada paso (lo mismo que hacía ``tools/a4_lazo_lacteo.py``).
  · El caudal de humos se recalcula con el balance de combustión:
    m_comb·PCI = Q_agua + m_comb·g·(h_gas(T_chimenea) − h_gas(25 °C)),
    con Q_agua = calor al agua en caldera + economizador.

Fuentes
-------
La red de la sesión que escribió el módulo no alcanza energy.gov ni los
sitios de fabricantes: todo lo del U.S. DOE y de Spirax Sarco se cita
**de memoria, sin página verificada** (ver docs/A5_AHORRO_VAPOR.md §5).

  · U.S. DOE, Steam Tip Sheets (AMO/ITP): #1 trampas (pérdida de Napier,
    24,24·P·D²), #2 aislamiento (tabla de pérdidas de tubería desnuda),
    #3 economizador, #8 retorno de condensado, #9 purga mínima, #10
    recuperación de calor de purga, #12 revaporizado.  Steam System
    Assessment Tool (SSAT): definición de costo del vapor por
    combustible + electricidad + agua.
  · Correlación de Churchill y Chu (1975) para convección natural en un
    cilindro horizontal; propiedades del aire de Incropera y DeWitt,
    Tabla A.4 (de memoria).
"""
from __future__ import annotations

import copy
import math
from typing import Dict, List, Optional

import boiler_blowdown as _bd
import deaerator as _da
import economizer as _eco
import flash_tank as _ft
import steam_trap as _trap

KGH = 8760.0 / 1000.0            # kg/h → t/año (unidad del simulador)
HORAS = 8760.0                   # h/año: el simulador opera continuo
KW_PER_TMA = 1000.0 / (8760.0 * 3600.0)   # t/año → kg/s

# Combustible: gas natural ≈ metano (supuesto, como el ejemplo A4).
M_CH4 = 16.0425                  # g/mol
M_CO2 = 44.0095                  # g/mol
PCI_CH4_KJ_KG = 802.31 / 16.043 * 1000.0  # ΔcH° NIST (de memoria), = A4
T_REF_C = 25.0                   # referencia de la pérdida en chimenea

# Sin humos en el flowsheet: η declarada.  0,85 es la «efficiency» del
# servicio fuel_gas del repo (equipment_ports.UTILITIES), SIN fuente.
ETA_SUPUESTA = 0.85

# Precio del agua de reposición tratada (agua + ablandamiento + químicos):
# SUPUESTO sin fuente.  No vive en econ_defaults.py para no agregar una
# fila al diálogo de perfiles; si un perfil trae «makeup_water», manda él.
PRECIO_AGUA_DEFAULT = 1.0        # USD/t

_FUENTE_COSTO = ("combustible + electricidad de bombas + agua de reposición "
                 "(estructura del SSAT del U.S. DOE, de memoria); precios de "
                 "econ_defaults.py")


# ──────────────────────────────────────────────────────────────────────
# utilidades
# ──────────────────────────────────────────────────────────────────────
def _kgh(s) -> float:
    return float(s.mass_flow or 0.0) / KGH


def _ins(fs, b):
    return _trap._mass_streams(fs, b, outgoing=False)


def _outs(fs, b):
    return _trap._mass_streams(fs, b, outgoing=True)


def _pure_water(s) -> bool:
    import stream_enthalpy as se
    return se.pure_water_fraction(s.composition, s.main_component) is not None


def _is_vapor(s) -> bool:
    return (s.phase or "").lower() in ("vapor", "gas")


def _h_kW(s) -> float:
    import stream_enthalpy as se
    try:
        h = se.stream_enthalpy_kW(s)
    except Exception:
        h = None
    return float(h or 0.0)


def _eq(b) -> str:
    return (getattr(b, "eq_type", "") or "")


def _downstream_1to1(fs, s, max_steps=20):
    """Sigue ``s`` aguas abajo por bloques de 1 entrada y 1 salida y por
    el mismo lado de equipos de 4 puertos; devuelve [(bloque, corriente
    de entrada)] recorridos."""
    out = []
    cur = s
    for _ in range(max_steps):
        b = fs.blocks.get(cur.dst)
        if b is None:
            break
        out.append((b, cur))
        ins, outs = _ins(fs, b), _outs(fs, b)
        nxt = None
        if len(ins) == 1 and len(outs) == 1:
            nxt = outs[0]
        else:
            p = (cur.dst_port or "")
            if p.endswith("_in"):
                want = p[:-3] + "_out"
                nxt = next((o for o in outs if (o.src_port or "") == want),
                           None)
        if nxt is None:
            break
        cur = nxt
    return out


def _new_block(fs, name, eq_type, **kw):
    from flowsheet_model import Block
    from equipment_costs import EQUIPMENT_DATA
    bid = fs.new_id()
    while bid in fs.blocks or bid in fs.streams:
        bid = fs.new_id()
    S = float(EQUIPMENT_DATA.get(eq_type, {}).get("S_min", 1.0) or 1.0)
    b = Block(id=bid, name=name, eq_type=eq_type, S=S, **kw)
    fs.blocks[bid] = b
    return b


def _new_stream(fs, name, src, src_port, dst, dst_port, **kw):
    from flowsheet_model import Stream
    sid = fs.new_id()
    while sid in fs.blocks or sid in fs.streams:
        sid = fs.new_id()
    d = dict(id=sid, name=name, src=src.id if src else 0,
             dst=dst.id if dst else 0, src_port=src_port,
             dst_port=dst_port, composition={"water": 1.0},
             main_component="water")
    d.update(kw)
    s = Stream(**d)
    fs.streams[sid] = s
    return s


# ──────────────────────────────────────────────────────────────────────
# detección del lazo
# ──────────────────────────────────────────────────────────────────────
def detectar_lazo(fs) -> Optional[Dict]:
    """Partes del lazo de vapor del flowsheet, o None si no tiene.

    Lazo = una caldera (``Boiler — fire/water tube``) con salida de vapor
    de agua pura.  Se toma la de mayor caudal si hay varias."""
    best = None
    for b in fs.blocks.values():
        if not _bd.is_boiler(b):
            continue
        feeds, vapor, purga = _bd.identify_streams(fs, b)
        if vapor is None or not _pure_water(vapor):
            continue
        if best is None or vapor.mass_flow > best["vapor"].mass_flow:
            best = {"caldera": b, "alimentacion": feeds, "vapor": vapor,
                    "purga": purga}
    if best is None:
        return None
    fs_b = best["caldera"]
    # Economizador en la alimentación: su salida de agua llega a la caldera.
    best["economizador"] = None
    for b in fs.blocks.values():
        if not _eco.is_economizer(b):
            continue
        gi, go, wi, wo = _eco.identify_streams(fs, b)
        if wo is not None and any(blk is fs_b for blk, _ in
                                  _downstream_1to1(fs, wo)):
            best["economizador"] = b
            break
    best["desaireadores"] = [b for b in fs.blocks.values()
                             if _da.is_deaerator(b)]
    best["tanques_flash"] = [b for b in fs.blocks.values()
                             if _ft.is_flash_tank(b)]
    best["trampas"] = [b for b in fs.blocks.values() if _trap.is_trap(b)]
    best["perdidas_agua"] = [s for s in fs.streams.values()
                             if s.dst == 0 and s.src in fs.blocks
                             and _pure_water(s)
                             and (s.role or "") != "product"]
    best["makeup"] = [s for s in fs.streams.values()
                      if s.src == 0 and s.dst in fs.blocks
                      and _pure_water(s) and not _is_vapor(s)
                      and any(_da.is_deaerator(blk) and
                              (cur.dst_port or "") == "makeup"
                              for blk, cur in _downstream_1to1(fs, s))]
    best["bombas"] = [b for b in fs.blocks.values()
                      if "pump" in _eq(b).lower()
                      and _ins(fs, b) and all(_pure_water(s)
                                              for s in _ins(fs, b))]
    return best


# ──────────────────────────────────────────────────────────────────────
# combustión
# ──────────────────────────────────────────────────────────────────────
def _humos(fs, lazo):
    """(corriente de humos fija, composición, T caliente, T chimenea) o
    None.  Busca la entrada de gas del economizador o la salida
    «chimenea» de la caldera; la variante sin economizador guarda los
    datos en ``fs._a5_combustion``."""
    ctx = getattr(fs, "_a5_combustion", None)
    if ctx:
        return None, ctx["comp"], ctx["T_hot"], ctx["T_stack"]
    eco = lazo.get("economizador")
    if eco is not None:
        gi, go, wi, wo = _eco.identify_streams(fs, eco)
        if gi is not None and (gi.composition or {}).get("carbon dioxide"):
            T_st = float(go.temperature) if go is not None else \
                float(gi.temperature)
            return gi, dict(gi.composition), float(gi.temperature), T_st
    for s in _outs(fs, lazo["caldera"]):
        if (s.src_port or "") == _bd.PUERTO_CHIMENEA and \
                (s.composition or {}).get("carbon dioxide"):
            return s, dict(s.composition), float(s.temperature), \
                float(s.temperature)
    return None


def _h_gas(comp, T):
    from stream_enthalpy import specific_enthalpy_kJ_kg
    return float(specific_enthalpy_kJ_kg(comp, T, "vapor") or 0.0)


def calor_al_agua_kW(fs, lazo) -> Dict:
    """Calor que el combustible entrega al agua: caldera + economizador."""
    q_cal = float(lazo["caldera"].duty or 0.0)
    q_eco = 0.0
    eco = lazo.get("economizador")
    if eco is not None:
        gi, go, wi, wo = _eco.identify_streams(fs, eco)
        if wi is not None and wo is not None:
            q_eco = _h_kW(wo) - _h_kW(wi)
    return {"caldera": q_cal, "economizador": q_eco, "total": q_cal + q_eco}


def combustion(fs, lazo) -> Dict:
    """Combustible, η y pérdida en chimenea.

    Con humos en el flowsheet (gas natural ≈ metano, supuesto):

      · g = kg de humos por kg de combustible, del carbono de los humos:
        m_comb = m_humos·w_CO2·M_CH4/M_CO2;
      · η por chimenea = 1 − g·(h_gas(T_chim) − h_gas(25 °C))/PCI (sin
        pérdidas por envolvente: cota superior);
      · combustible requerido = Q_agua/(η·PCI);
      · η directa = Q_agua/(m_comb·PCI), con el combustible que dicen los
        humos declarados.

    Sin humos: η = ETA_SUPUESTA (0,85, sin fuente) y se avisa."""
    q = calor_al_agua_kW(fs, lazo)
    out = {"Q_agua_kW": q["total"], "Q_caldera_kW": q["caldera"],
           "Q_economizador_kW": q["economizador"], "PCI_kJ_kg": PCI_CH4_KJ_KG,
           "supuesto": False, "avisos": []}
    h = _humos(fs, lazo)
    if h is None:
        eta = ETA_SUPUESTA
        out.update(eta=eta, eta_directa=None, eta_chimenea=None,
                   supuesto=True, humos=None, g=None, T_chimenea=None,
                   T_caliente=None)
        out["avisos"].append("sin humos en el flowsheet: η = 0,85 "
                             "supuesta (valor del repo, sin fuente)")
    else:
        s, comp, T_hot, T_st = h
        w_co2 = float(comp.get("carbon dioxide", 0.0))
        g = M_CO2 / (M_CH4 * w_co2)
        perdida = g * (_h_gas(comp, T_st) - _h_gas(comp, T_REF_C))
        eta = 1.0 - perdida / PCI_CH4_KJ_KG
        eta_dir = None
        if s is not None and s.mass_flow > 0 and q["total"] > 0:
            m_f = s.mass_flow * w_co2 * M_CH4 / M_CO2 * KW_PER_TMA  # kg/s
            eta_dir = q["total"] / (m_f * PCI_CH4_KJ_KG)
        out.update(eta=eta, eta_directa=eta_dir, eta_chimenea=eta,
                   humos=s, comp_humos=comp, g=g, T_chimenea=T_st,
                   T_caliente=T_hot,
                   perdida_chimenea_kJ_kg=perdida)
    m_f_kg_s = q["total"] / (out["eta"] * PCI_CH4_KJ_KG) \
        if q["total"] > 0 else 0.0
    out["combustible_kgh"] = m_f_kg_s * 3600.0
    out["combustible_kW"] = m_f_kg_s * PCI_CH4_KJ_KG
    if out.get("g"):
        out["humos_requeridos_kgh"] = out["combustible_kgh"] * out["g"]
    return out


# ──────────────────────────────────────────────────────────────────────
# indicadores
# ──────────────────────────────────────────────────────────────────────
def precios() -> Dict:
    """Precios del perfil activo de econ_defaults (USD/t y USD/kWh)."""
    import econ_defaults as ed
    p = ed.get_utility_prices()
    agua = p.get("makeup_water", {}).get("price", PRECIO_AGUA_DEFAULT)
    return {"combustible_usd_t": float(p["fuel_gas"]["price"]),
            "electricidad_usd_kwh": float(p["electricity"]["price"]),
            "agua_usd_t": float(agua),
            "perfil": ed.active_profile()}


def indicadores(fs, lazo=None, prec=None) -> Optional[Dict]:
    """Indicadores del lazo de un flowsheet YA resuelto, o None."""
    import equipment_ports as ep
    lazo = lazo or detectar_lazo(fs)
    if lazo is None:
        return None
    prec = prec or precios()
    vapor = _kgh(lazo["vapor"])
    alim = sum(_kgh(s) for s in lazo["alimentacion"])
    purga = _kgh(lazo["purga"]) if lazo["purga"] is not None else 0.0
    comb = combustion(fs, lazo)
    # Retorno: líquido que vuelve al desaireador por fuera del makeup.
    retorno = makeup_da = None
    if lazo["desaireadores"]:
        retorno = makeup_da = 0.0
        for da in lazo["desaireadores"]:
            liqs, _, _, _ = _da.identify_streams(fs, da)
            for s in liqs:
                if (s.dst_port or "") == "makeup":
                    makeup_da += _kgh(s)
                else:
                    retorno += _kgh(s)
    makeup = sum(_kgh(s) for s in lazo["makeup"])
    # Flash: vapor de tanques flash que sigue en el lazo o se ventea.
    fl_rec = fl_vent = 0.0
    fl_rec_kW = 0.0
    filas_flash = []
    for t in lazo["tanques_flash"]:
        _, vap, _ = _ft.identify_streams(fs, t)
        if vap is None:
            continue
        dest = _flash_destino(fs, vap)
        m = _kgh(vap)
        if dest == "recuperado":
            fl_rec += m
            fl_rec_kW += _h_kW(vap)
        else:
            fl_vent += m
        filas_flash.append({"tanque": t.name, "kgh": m, "destino": dest,
                            "P_bar": float(getattr(
                                t, "flash_tank_pressure_bar", 0.0) or 0.0)})
    perdidas = {s.name: _kgh(s) for s in lazo["perdidas_agua"]}
    # Electricidad de las bombas del lazo (potencia al eje / η motor del
    # servicio «electricity» de equipment_ports, como el panel económico).
    w_bombas = sum(abs(float(b.duty or 0.0)) for b in lazo["bombas"])
    kwh = sum(ep.utility_consumption("electricity", float(b.duty or 0.0),
                                     ep.duty_ya_es_electrico(b))
              for b in lazo["bombas"])
    # Costos anuales.
    t_comb = comb["combustible_kgh"] * KGH
    c_comb = t_comb * prec["combustible_usd_t"]
    c_elec = kwh * prec["electricidad_usd_kwh"]
    c_agua = makeup * KGH * prec["agua_usd_t"]
    total = c_comb + c_elec + c_agua
    t_vapor = vapor * KGH
    return {
        "caldera": lazo["caldera"].name,
        "vapor_kgh": vapor, "alimentacion_kgh": alim, "purga_kgh": purga,
        "purga_pct": 100.0 * purga / alim if alim > 0 else None,
        "eta": comb["eta"], "eta_directa": comb.get("eta_directa"),
        "eta_supuesta": comb["supuesto"],
        "T_chimenea_C": comb.get("T_chimenea"),
        "Q_agua_kW": comb["Q_agua_kW"],
        "Q_caldera_kW": comb["Q_caldera_kW"],
        "Q_economizador_kW": comb["Q_economizador_kW"],
        "combustible_kgh": comb["combustible_kgh"],
        "combustible_kW": comb["combustible_kW"],
        "humos_requeridos_kgh": comb.get("humos_requeridos_kgh"),
        "retorno_kgh": retorno,
        "retorno_pct": (100.0 * retorno / vapor
                        if retorno is not None and vapor > 0 else None),
        "makeup_kgh": makeup,
        "makeup_pct": 100.0 * makeup / alim if alim > 0 else None,
        "flash_recuperado_kgh": fl_rec, "flash_recuperado_kW": fl_rec_kW,
        "flash_venteado_kgh": fl_vent, "flash": filas_flash,
        "perdidas_agua_kgh": perdidas,
        "bombas_kW": w_bombas, "electricidad_kwh_a": kwh,
        "costo_combustible_usd_a": c_comb,
        "costo_electricidad_usd_a": c_elec,
        "costo_agua_usd_a": c_agua,
        "costo_total_usd_a": total,
        "costo_vapor_usd_t": total / t_vapor if t_vapor > 0 else None,
        "precios": dict(prec),
        "avisos": list(comb["avisos"]),
    }


def _flash_destino(fs, vap) -> str:
    """«recuperado» si el revaporizado llega a un mezclador, cabezal o
    usuario; «venteado» si sale del flowsheet o solo va a una PSV."""
    seen = set()
    stack = [vap]
    while stack:
        s = stack.pop()
        if s.id in seen:
            continue
        seen.add(s.id)
        if not s.dst:
            continue
        b = fs.blocks.get(s.dst)
        if b is None:
            continue
        eq = _eq(b)
        if eq.startswith("Splitter"):
            stack.extend(o for o in _outs(fs, b))
            continue
        if eq == "Valve — relief":
            continue
        if s.mass_flow > 0:
            return "recuperado"
    return "venteado"


# ──────────────────────────────────────────────────────────────────────
# cierre del lazo y resolución de una variante
# ──────────────────────────────────────────────────────────────────────
def _cierres_declarados(fs, lazo) -> List:
    """Caudales fijados por el usuario que en un lazo real fijan los
    controles: el makeup y la alimentación de la caldera."""
    out = []
    for s in lazo["makeup"]:
        if getattr(s, "mass_flow_locked", False):
            out.append(s)
    caldera = lazo["caldera"]
    for s in fs.streams.values():
        if not getattr(s, "mass_flow_locked", False) or s in out:
            continue
        if not _pure_water(s) or _is_vapor(s) or s.src == 0:
            continue
        if any(b is caldera for b, _ in _downstream_1to1(fs, s)):
            out.append(s)
    return out


def _residuos(fs) -> List[float]:
    """Σ entradas − Σ salidas de masa de cada bloque [t/año]."""
    r = []
    for b in fs.blocks.values():
        ins, outs = _ins(fs, b), _outs(fs, b)
        if not ins or not outs:
            continue
        r.append(sum(s.mass_flow for s in ins)
                 - sum(s.mass_flow for s in outs))
    return r


def _gauss_newton(fs, xs, tol=1e-6, max_iter=10):
    import numpy as np
    import flowsheet_solver as F
    x = np.array([s.mass_flow for s in xs], dtype=float)

    def run(v):
        for s, val in zip(xs, v):
            s.mass_flow = float(val)
        res = F.solve(fs)
        return np.array(_residuos(fs)), res

    r, res = run(x)
    it = 0
    for it in range(max_iter):
        if np.max(np.abs(r)) < tol:
            break
        J = np.zeros((len(r), len(x)))
        for i in range(len(x)):
            d = np.zeros(len(x))
            d[i] = max(1e-3 * abs(x[i]), 1e-2)
            ri, _ = run(x + d)
            J[:, i] = (ri - r) / d[i]
        dx = np.linalg.lstsq(J, -r, rcond=None)[0]
        x = x + dx
        r, res = run(x)
    return res, float(np.max(np.abs(r))) if len(r) else 0.0, it


def resolver_lazo(fs, max_humos=6):
    """Resuelve ``fs`` (in situ) cerrando el lazo: alimentación y makeup
    (si vienen fijados) y caudal de humos.  Devuelve (res, info)."""
    import flowsheet_solver as F
    res = F.solve(fs)
    lazo = detectar_lazo(fs)
    info = {"cierre": "solver", "residuo_masa_tma": 0.0, "vueltas_gn": 0,
            "humos": "sin humos"}
    if lazo is None:
        return res, info
    xs = _cierres_declarados(fs, lazo)
    if xs and (res.mass_balance_errors
               or max((abs(v) for v in _residuos(fs)), default=0) > 1e-6):
        res, rmax, it = _gauss_newton(fs, xs)
        info.update(cierre="gauss-newton", residuo_masa_tma=rmax,
                    vueltas_gn=it, fijados=[s.name for s in xs])
    else:
        info["residuo_masa_tma"] = max((abs(v) for v in _residuos(fs)),
                                       default=0.0)
    # Humos: el caudal declarado se ajusta al combustible requerido.
    h = _humos(fs, lazo)
    if h is not None and h[0] is not None and \
            getattr(h[0], "mass_flow_locked", False) and h[0].src == 0:
        s = h[0]
        for _ in range(max_humos):
            c = combustion(fs, lazo)
            nuevo = c["humos_requeridos_kgh"] * KGH
            if abs(nuevo - s.mass_flow) < 1e-6:
                break
            s.mass_flow = nuevo
            res = F.solve(fs)
        info["humos"] = "ajustados al combustible"
    return res, info


# ──────────────────────────────────────────────────────────────────────
# aislamiento: correlación (no hay pérdidas de tubería en el solver)
# ──────────────────────────────────────────────────────────────────────
# Aire seco a 1 atm (Incropera y DeWitt, Fundamentals of Heat and Mass
# Transfer, Tabla A.4; DE MEMORIA): T [K], ν [m²/s], k [W/m·K], Pr.
_AIRE = [(250, 11.44e-6, 22.3e-3, 0.720), (300, 15.89e-6, 26.3e-3, 0.707),
         (350, 20.92e-6, 30.0e-3, 0.700), (400, 26.41e-6, 33.8e-3, 0.690),
         (450, 32.39e-6, 37.3e-3, 0.686), (500, 38.79e-6, 40.7e-3, 0.684),
         (550, 45.57e-6, 43.9e-3, 0.683)]
SIGMA = 5.670374419e-8
EPS_ACERO = 0.80          # supuesto: acero oxidado sin pintar
EPS_FORRO = 0.10          # supuesto: forro de aluminio sobre el aislante
K_AISLANTE = 0.040        # W/m·K, lana mineral a ~100 °C (supuesto)
ESPESOR_AISLANTE_M = 0.050  # supuesto
T_AMB_C = 23.9            # 75 °F, el ambiente de la tabla del DOE #2
# Diámetro exterior de tubería de acero cédula 40 por DN (ASME B36.10M).
OD_DN_MM = {15: 21.3, 20: 26.7, 25: 33.4, 32: 42.2, 40: 48.3, 50: 60.3,
            65: 73.0, 80: 88.9, 100: 114.3, 150: 168.3, 200: 219.1,
            250: 273.0, 300: 323.8}
V_VAPOR_M_S = 25.0        # velocidad de diseño (Spirax Sarco, de memoria)
L_TRAMO_M = 10.0          # supuesto: tramo sin aislar por cabezal


def _aire(T_K):
    t = _AIRE
    if T_K <= t[0][0]:
        return t[0][1:]
    for a, b in zip(t, t[1:]):
        if T_K <= b[0]:
            f = (T_K - a[0]) / (b[0] - a[0])
            return tuple(a[i] + f * (b[i] - a[i]) for i in (1, 2, 3))
    return t[-1][1:]


def h_conv_cilindro(D_m, T_s_C, T_amb_C=T_AMB_C) -> float:
    """Convección natural en un cilindro horizontal [W/m²·K], Churchill y
    Chu (1975): Nu = {0,60 + 0,387·Ra^(1/6)/[1+(0,559/Pr)^(9/16)]^(8/27)}²."""
    dT = T_s_C - T_amb_C
    if dT <= 0:
        return 0.0
    Tf = 0.5 * (T_s_C + T_amb_C) + 273.15
    nu, k, pr = _aire(Tf)
    alpha = nu / pr
    ra = 9.80665 * (1.0 / Tf) * dT * D_m ** 3 / (nu * alpha)
    nu_d = (0.60 + 0.387 * ra ** (1.0 / 6.0)
            / (1.0 + (0.559 / pr) ** (9.0 / 16.0)) ** (8.0 / 27.0)) ** 2
    return nu_d * k / D_m


def q_superficie_W_m(D_m, T_s_C, eps, T_amb_C=T_AMB_C) -> float:
    """Pérdida por metro de una superficie cilíndrica a T_s [W/m]."""
    hc = h_conv_cilindro(D_m, T_s_C, T_amb_C)
    Ts, Ta = T_s_C + 273.15, T_amb_C + 273.15
    q = hc * (T_s_C - T_amb_C) + eps * SIGMA * (Ts ** 4 - Ta ** 4)
    return q * math.pi * D_m


def perdida_desnuda_W_m(dn_mm, T_vapor_C, T_amb_C=T_AMB_C,
                        eps=EPS_ACERO) -> float:
    """Tubería desnuda: la pared a la T del vapor (supuesto: condensación
    y pared sin resistencia)."""
    return q_superficie_W_m(OD_DN_MM[dn_mm] / 1000.0, T_vapor_C, eps,
                            T_amb_C)


def perdida_aislada_W_m(dn_mm, T_vapor_C, espesor_m=ESPESOR_AISLANTE_M,
                        k=K_AISLANTE, eps=EPS_FORRO,
                        T_amb_C=T_AMB_C) -> float:
    """Tubería aislada: conducción radial por el aislante en serie con
    convección y radiación del forro.  T del forro por bisección."""
    r1 = OD_DN_MM[dn_mm] / 2000.0
    r2 = r1 + espesor_m
    R_cond = math.log(r2 / r1) / (2.0 * math.pi * k)     # m·K/W
    lo, hi = T_amb_C, T_vapor_C
    for _ in range(100):
        Ts = 0.5 * (lo + hi)
        q_out = q_superficie_W_m(2 * r2, Ts, eps, T_amb_C)
        q_in = (T_vapor_C - Ts) / R_cond
        if q_out > q_in:
            hi = Ts
        else:
            lo = Ts
    return (T_vapor_C - 0.5 * (lo + hi)) / R_cond


def dn_por_velocidad(m_kgh, rho_kg_m3, v=V_VAPOR_M_S) -> int:
    """El DN más chico cuyo diámetro interior (≈ OD − 2·3 mm) lleva el
    caudal a ≤ v (supuesto de diseño)."""
    q = m_kgh / 3600.0 / rho_kg_m3
    for dn, od in sorted(OD_DN_MM.items()):
        di = (od - 6.0) / 1000.0
        if q / (math.pi / 4.0 * di * di) <= v:
            return dn
    return max(OD_DN_MM)


def inventario_cabezales(fs, lazo, L=L_TRAMO_M) -> List[Dict]:
    """Tramos supuestos: L metros por cabezal (divisor con entrada de
    vapor de agua pura), con el DN que da la velocidad de diseño."""
    import steam_tables as stt
    out = []
    for b in fs.blocks.values():
        if not _eq(b).startswith("Splitter"):
            continue
        ins = _ins(fs, b)
        if len(ins) != 1:
            continue
        s = ins[0]
        if not (_is_vapor(s) and _pure_water(s)) or s.mass_flow <= 0:
            continue
        P = float(s.pressure_bar or 0.0)
        T = float(s.temperature)
        sat = stt.saturation_properties(P / 10.0)
        if T + 273.15 <= sat["T_K"] + 0.01:
            rho = 1.0 / sat["vg_m3_kg"]          # vapor saturado
        else:
            rho = 1.0 / stt.properties_pT(P / 10.0, T + 273.15)["v_m3_kg"]
        dn = dn_por_velocidad(_kgh(s), rho)
        out.append({"cabezal": b.name, "P_bar": P, "T_C": T, "DN": dn,
                    "L_m": L, "kgh": _kgh(s)})
    return out


# ──────────────────────────────────────────────────────────────────────
# medidas
# ──────────────────────────────────────────────────────────────────────
class Medida:
    clave = ""
    nombre = ""
    fuente = ""
    modelo = "re-resuelto"   # o "correlación, no re-resuelto"

    def estado(self, fs, lazo):
        """('presente' | 'ausente' | 'no aplica', detalle)."""
        raise NotImplementedError

    def quitar(self, fs, lazo):
        raise NotImplementedError

    def poner(self, fs, lazo):
        raise NotImplementedError


class RecuperarFlash(Medida):
    clave = "flash"
    nombre = "Recuperar el revaporizado (flash)"
    fuente = ("U.S. DOE, Steam Tip Sheet #12 «Flash High-Pressure "
              "Condensate to Regenerate Low-Pressure Steam» (de memoria, "
              "sin página)")

    def _recuperados(self, fs, lazo):
        out = []
        for t in lazo["tanques_flash"]:
            _, vap, _ = _ft.identify_streams(fs, t)
            if vap is None or _flash_destino(fs, vap) != "recuperado":
                continue
            # la corriente que entra al mezclador/usuario
            cur = vap
            for _ in range(10):
                b = fs.blocks.get(cur.dst)
                if b is None or not _eq(b).startswith("Splitter"):
                    break
                nxt = [o for o in _outs(fs, b) if o.mass_flow > 0 or
                       not getattr(o, "mass_flow_locked", False)]
                nxt = [o for o in nxt if _eq(fs.blocks.get(o.dst)) !=
                       "Valve — relief"]
                if len(nxt) != 1:
                    break
                cur = nxt[0]
            out.append((t, cur))
        return out

    def estado(self, fs, lazo):
        rec = self._recuperados(fs, lazo)
        if rec:
            return "presente", ", ".join(
                f"{t.name} → {fs.blocks[s.dst].name}" for t, s in rec
                if s.dst in fs.blocks)
        return "no aplica", "ningún tanque flash con revaporizado útil"

    def quitar(self, fs, lazo):
        """El revaporizado se ventea a la atmósfera en vez de ir al
        cabezal."""
        for t, s in self._recuperados(fs, lazo):
            s.dst, s.dst_port, s.role = 0, "", "waste"
            s.name = s.name + " (venteado)"


class RetornarCondensado(Medida):
    clave = "retorno"
    nombre = "Retornar el condensado"
    fuente = ("U.S. DOE, Steam Tip Sheet #8 «Return Condensate to the "
              "Boiler» (de memoria, sin página)")
    # Fracción del condensado recogido que vuelve con la medida: 95 %
    # (supuesto: siempre se pierde algo en drenajes y fugas).  Con 100 %
    # la salida en cero del divisor activo deja las dos salidas a 25 °C
    # (comportamiento del solver anotado en docs/A5_AHORRO_VAPOR.md §7).
    retorno_objetivo = 0.95

    def _divisor(self, fs, lazo):
        for b in fs.blocks.values():
            if not (_eq(b).startswith("Splitter")
                    and getattr(b, "splitter_active", False)):
                continue
            ins, outs = _ins(fs, b), _outs(fs, b)
            if len(ins) != 1 or not _pure_water(ins[0]) or \
                    _is_vapor(ins[0]):
                continue
            tira = [o for o in outs if o.dst == 0]
            sigue = [o for o in outs if o.dst != 0]
            if len(tira) == 1 and len(sigue) == 1:
                return b, sigue[0], tira[0]
        return None

    def estado(self, fs, lazo):
        d = self._divisor(fs, lazo)
        if d is None:
            return "no aplica", "sin divisor de condensado no retornado"
        b, sigue, tira = d
        f = tira.mass_flow / max(sigue.mass_flow + tira.mass_flow, 1e-30)
        if f > 1e-9:
            return "ausente", (f"{b.name}: {100 * f:.1f} % del condensado "
                               f"recogido no vuelve")
        return "presente", f"{b.name}: todo el condensado vuelve"

    def _fijar(self, fs, lazo, f_tira):
        b, sigue, tira = self._divisor(fs, lazo)
        sigue.split_fraction = 1.0 - f_tira
        tira.split_fraction = f_tira
        outs = _outs(fs, b)
        b.splitter_fractions = [sigue.split_fraction if o is sigue
                                else tira.split_fraction for o in outs]

    def poner(self, fs, lazo):
        self._fijar(fs, lazo, 1.0 - self.retorno_objetivo)

    def quitar(self, fs, lazo):
        self._fijar(fs, lazo, 0.20)     # supuesto: el 20 % del ejemplo A4


class RepararTrampas(Medida):
    clave = "trampas"
    nombre = "Reparar trampas (una fallada abierta)"
    fuente = ("U.S. DOE, Steam Tip Sheet #1 «Inspect and Repair Steam "
              "Traps»: W = 24,24·P[psia]·D²[in] (de memoria, sin página; "
              "= Napier con C = 0,60, steam_trap.py)")
    orificio_mm = 25.4 / 16.0   # 1/16 in: supuesto (fila de la tabla DOE)

    def estado(self, fs, lazo):
        if not lazo["trampas"]:
            return "no aplica", "el flowsheet no tiene trampas de vapor"
        fall = [t for t in lazo["trampas"]
                if getattr(t, "trap_failed_open", False)]
        if fall:
            return "ausente", ", ".join(t.name for t in fall) + \
                " falladas abiertas"
        return "presente", ("trampas sanas; la variante «sin» agrega una "
                            "pierna de drenaje en la salida de la caldera "
                            f"con una trampa fallada ({self.orificio_mm:.2f}"
                            " mm, a la atmósfera)")

    def poner(self, fs, lazo):
        for t in lazo["trampas"]:
            t.trap_failed_open = False

    def quitar(self, fs, lazo):
        """Pierna de drenaje en la línea principal de vapor: un divisor
        nuevo tras la caldera y una trampa fallada abierta que descarga a
        la atmósfera.  La fuga de Napier queda como caudal fijado del
        ramal (es lo que el orificio deja pasar)."""
        v = lazo["vapor"]
        P = float(v.pressure_bar or 0.0)
        T = float(v.temperature)
        sp = _new_block(fs, "SP-A5", "Splitter — flow divider")
        st = _new_block(fs, "ST-A5", _trap.TRAP_EQ_TYPE,
                        trap_type="termodinamica", trap_failed_open=True,
                        trap_orifice_mm=self.orificio_mm,
                        trap_discharge_coef=_trap.DOE_DISCHARGE_COEF,
                        trap_back_pressure_bar=_trap.P_ATM_BAR)
        dst, dport = v.dst, v.dst_port
        v.dst, v.dst_port = sp.id, "alimentacion"
        w = _trap.napier_loss_kg_h(P, self.orificio_mm) * KGH
        kw = dict(temperature=T, temperature_locked=True, phase="vapor",
                  phase_locked=True, pressure_bar=P)
        _new_stream(fs, "S-A5 vapor principal", sp, "producto_1",
                    fs.blocks[dst], dport, **kw)
        _new_stream(fs, "S-A5 pierna de drenaje", sp, "producto_2", st,
                    "entrada", mass_flow=w, mass_flow_locked=True, **kw)
        _new_stream(fs, "S-A5 descarga trampa fallada", st, "descarga",
                    None, "", role="waste")


class Economizador(Medida):
    clave = "economizador"
    nombre = "Economizador de gases de chimenea"
    fuente = ("U.S. DOE, Steam Tip Sheet #3 «Use Feedwater Economizers for "
              "Waste Heat Recovery» (de memoria, sin página)")

    def estado(self, fs, lazo):
        e = lazo.get("economizador")
        if e is not None:
            h = _humos(fs, lazo)
            T = f"{h[2]:.0f} → {h[3]:.0f} °C" if h else ""
            return "presente", f"{e.name} (humos {T})"
        return "no aplica", ("sin economizador ni humos en el flowsheet "
                             "(agregarlo pide el gas de la caldera)")

    def quitar(self, fs, lazo):
        """Se saca el economizador: la alimentación entra directo a la
        caldera y los humos salen a la chimenea a la T de la caldera."""
        e = lazo["economizador"]
        gi, go, wi, wo = _eco.identify_streams(fs, e)
        fs._a5_combustion = {"comp": dict(gi.composition),
                             "T_hot": float(gi.temperature),
                             "T_stack": float(gi.temperature)}
        wi.dst, wi.dst_port = wo.dst, wo.dst_port
        for s in (wo, gi, go):
            if s is not None:
                del fs.streams[s.id]
        del fs.blocks[e.id]


class RecuperarPurga(Medida):
    clave = "purga"
    nombre = "Recuperar el calor de la purga"
    fuente = ("U.S. DOE, Steam Tip Sheet #10 «Recover Heat from Boiler "
              "Blowdown» (de memoria, sin página); cadena flash + placas "
              "de A3.5 (docs/A3_PURGA_ECONOMIZADOR.md)")
    # Drenaje = makeup + 20 K (supuesto).  Con 10 K el chequeo de F del
    # solver (pensado para carcasa y tubos) advierte cruce en las placas.
    aproximacion_K = 20.0

    def _mezclador_lp(self, fs, lazo):
        """Mezclador de vapor con un puerto libre y la P más baja."""
        best = None
        for b in fs.blocks.values():
            if not _eq(b).startswith("Mixer"):
                continue
            outs = _outs(fs, b)
            if len(outs) != 1 or not (_is_vapor(outs[0])
                                      and _pure_water(outs[0])):
                continue
            usados = {s.dst_port for s in _ins(fs, b)}
            libre = next((p for p in ("alimentacion_1", "alimentacion_2",
                                      "alimentacion_3", "alimentacion_4")
                          if p not in usados), None)
            if libre is None:
                continue
            P = min(float(s.pressure_bar or 0.0) for s in _ins(fs, b))
            if best is None or P < best[2]:
                best = (b, libre, P)
        return best

    def _makeup_al_da(self, fs, lazo):
        for da in lazo["desaireadores"]:
            liqs, _, _, _ = _da.identify_streams(fs, da)
            s = next((x for x in liqs if (x.dst_port or "") == "makeup"),
                     None)
            if s is not None:
                return da, s
        return None

    def estado(self, fs, lazo):
        p = lazo["purga"]
        if p is None:
            return "no aplica", "la caldera no tiene purga conectada"
        if p.dst and _ft.is_flash_tank(fs.blocks.get(p.dst)):
            return "presente", f"purga a {fs.blocks[p.dst].name}"
        if p.dst:
            return "no aplica", "la purga ya va a otro equipo"
        if self._mezclador_lp(fs, lazo) is None or \
                self._makeup_al_da(fs, lazo) is None:
            return "no aplica", ("sin cabezal de baja que reciba el flash "
                                 "o sin makeup al desaireador")
        return "ausente", f"{p.name} al drenaje"

    def poner(self, fs, lazo):
        """Flash a la P del cabezal de baja (vapor al mezclador) y placas
        que precalientan el makeup con el líquido (drenaje a makeup +
        ``aproximacion_K``)."""
        p = lazo["purga"]
        mx, puerto, P_lp = self._mezclador_lp(fs, lazo)
        da, mk = self._makeup_al_da(fs, lazo)
        T_mk_src = min((float(s.temperature) for s in lazo["makeup"]),
                       default=float(mk.temperature))
        T_lp = _trap.saturation_T_C(P_lp)
        v = _new_block(fs, "V-A5", _ft.FLASH_EQ_TYPE,
                       flash_tank_pressure_bar=P_lp)
        hx = _new_block(fs, "E-A5", "Heat exch. — flat plate")
        p.dst, p.dst_port = v.id, "entrada"
        p.name = p.name + " (a recuperación)"
        _new_stream(fs, "S-A5 flash de purga", v, "vapor", mx, puerto,
                    temperature=T_lp, temperature_locked=True,
                    phase="vapor", phase_locked=True, pressure_bar=P_lp)
        _new_stream(fs, "S-A5 líquido de purga", v, "liquido", hx,
                    "tube_in")
        _new_stream(fs, "S-A5 drenaje de purga", hx, "tube_out", None, "",
                    temperature=T_mk_src + self.aproximacion_K,
                    temperature_locked=True, phase="liquid",
                    phase_locked=True, role="waste")
        dport = mk.dst_port
        mk.dst, mk.dst_port = hx.id, "shell_in"
        _new_stream(fs, "S-A5 makeup precalentado", hx, "shell_out", da,
                    dport, phase="liquid", phase_locked=True,
                    pressure_bar=float(mk.pressure_bar or 1.013))

    def quitar(self, fs, lazo):
        p = lazo["purga"]
        p.dst, p.dst_port = 0, ""


class AislarLineas(Medida):
    clave = "aislamiento"
    nombre = "Aislar líneas de vapor"
    fuente = ("U.S. DOE, Steam Tip Sheet #2 «Insulate Steam Distribution "
              "and Condensate Return Lines» (tabla de pérdidas de tubería "
              "desnuda, de memoria, sin página); Churchill y Chu (1975); "
              "Incropera Tabla A.4 (de memoria)")
    modelo = "correlación, no re-resuelto"

    def estado(self, fs, lazo):
        inv = inventario_cabezales(fs, lazo)
        if not inv:
            return "no aplica", "sin cabezales de vapor"
        return "presente", ("el solver no modela pérdidas de tubería: el "
                            "caso base equivale a líneas aisladas; la "
                            f"variante «sin» deja {L_TRAMO_M:g} m desnudos "
                            "por cabezal (supuesto)")

    def evaluar(self, fs, lazo, ind_base, inventario=None):
        """Pérdida desnuda − aislada de cada tramo, convertida en
        combustible con la η de la caldera del caso base."""
        import steam_tables as stt
        inv = inventario or inventario_cabezales(fs, lazo)
        filas = []
        dq = 0.0
        dm = 0.0
        for t in inv:
            q0 = perdida_desnuda_W_m(t["DN"], t["T_C"]) * t["L_m"] / 1000.0
            q1 = perdida_aislada_W_m(t["DN"], t["T_C"]) * t["L_m"] / 1000.0
            sat = stt.saturation_properties(t["P_bar"] / 10.0)
            hfg = sat["hg_kJ_kg"] - sat["hf_kJ_kg"]
            filas.append(dict(t, Q_desnudo_kW=q0, Q_aislado_kW=q1,
                              condensado_kgh=(q0 - q1) / hfg * 3600.0))
            dq += q0 - q1
            dm += (q0 - q1) / hfg * 3600.0
        eta = ind_base["eta"]
        dcomb_kgh = dq / (eta * PCI_CH4_KJ_KG) * 3600.0
        prec = ind_base["precios"]
        return {"tramos": filas, "dQ_kW": dq, "dvapor_kgh": dm,
                "dcombustible_kgh": dcomb_kgh,
                "ahorro_usd_a": dcomb_kgh * KGH * prec["combustible_usd_t"]}


MEDIDAS = [RecuperarFlash, RetornarCondensado, RepararTrampas,
           Economizador, RecuperarPurga, AislarLineas]


# ──────────────────────────────────────────────────────────────────────
# comparador
# ──────────────────────────────────────────────────────────────────────
def _variante(fs_base, medida_cls, accion):
    fs = copy.deepcopy(fs_base)
    lazo = detectar_lazo(fs)
    m = medida_cls()
    getattr(m, accion)(fs, lazo)
    res, info = resolver_lazo(fs)
    return fs, res, info


def _resumen(fs, res, info, prec):
    ind = indicadores(fs, prec=prec)
    return {"estado": res.overall_status, "ind": ind, "cierre": info,
            "errores_masa": list(res.mass_balance_errors)}


def comparar(fs, medidas=None, prec=None, base_resuelto=False) -> Dict:
    """Caso base y, para cada medida, la variante «sin» y la «con».

    ``fs`` no se modifica: se trabaja sobre copias.  Devuelve
    {"base": resumen, "medidas": [fila…]}; cada fila trae estado,
    detalle, modelo, fuente, las dos variantes y el ahorro."""
    prec = prec or precios()
    base = copy.deepcopy(fs)
    res_b, info_b = resolver_lazo(base)
    lazo_b = detectar_lazo(base)
    if lazo_b is None:
        return {"base": None, "medidas": [], "motivo": "sin lazo de vapor"}
    rb = _resumen(base, res_b, info_b, prec)
    filas = []
    for cls in (medidas or MEDIDAS):
        m = cls()
        est, det = m.estado(base, lazo_b)
        fila = {"clave": m.clave, "nombre": m.nombre, "fuente": m.fuente,
                "modelo": m.modelo, "estado_base": est, "detalle": det}
        if est == "no aplica":
            filas.append(fila)
            continue
        if isinstance(m, AislarLineas):
            ev = m.evaluar(base, lazo_b, rb["ind"])
            fila.update(sin=None, con=rb, base_es="con", aislamiento=ev,
                        ahorro_usd_a=ev["ahorro_usd_a"],
                        dcombustible_kgh=ev["dcombustible_kgh"],
                        dmakeup_kgh=0.0, dvapor_kgh=ev["dvapor_kgh"])
            filas.append(fila)
            continue
        if est == "presente":
            fs_v, res_v, info_v = _variante(base, cls, "quitar")
            sin, con, base_es = _resumen(fs_v, res_v, info_v, prec), rb, \
                "con"
        else:
            fs_v, res_v, info_v = _variante(base, cls, "poner")
            sin, con, base_es = rb, _resumen(fs_v, res_v, info_v, prec), \
                "sin"
        fila.update(sin=sin, con=con, base_es=base_es)
        if sin["ind"] and con["ind"]:
            a, b = sin["ind"], con["ind"]
            fila.update(
                ahorro_usd_a=a["costo_total_usd_a"] - b["costo_total_usd_a"],
                dcombustible_kgh=a["combustible_kgh"] - b["combustible_kgh"],
                dmakeup_kgh=a["makeup_kgh"] - b["makeup_kgh"],
                dvapor_kgh=a["vapor_kgh"] - b["vapor_kgh"])
        filas.append(fila)
    return {"base": rb, "medidas": filas}


# ──────────────────────────────────────────────────────────────────────
# informe de texto
# ──────────────────────────────────────────────────────────────────────
def _n(x, d=2):
    if x is None:
        return "—"
    s = f"{x:,.{d}f}"
    return s.replace(",", "\u2009").replace(".", ",")


def informe_texto(comp: Dict, titulo="") -> str:
    """Informe en texto plano (Markdown) del comparador."""
    rb = comp.get("base")
    if rb is None:
        return "Sin lazo de vapor: no hay indicadores."
    i = rb["ind"]
    L = []
    if titulo:
        L += [f"# {titulo}", ""]
    L += ["## Indicadores del caso base", "",
          f"Estado del solver: `{rb['estado']}` · cierre: "
          f"{rb['cierre']['cierre']} · perfil de precios "
          f"{i['precios']['perfil']}", "",
          "| Indicador | Valor |", "|---|---:|",
          f"| Vapor generado ({i['caldera']}) | {_n(i['vapor_kgh'], 3)} kg/h |",
          f"| Calor al agua (caldera + economizador) | "
          f"{_n(i['Q_agua_kW'], 3)} kW |",
          f"| Eficiencia de caldera, PCI (pérdida en chimenea"
          f"{', supuesta' if i['eta_supuesta'] else ''}) | "
          f"{_n(100 * i['eta'], 2)} % |",
          f"| Eficiencia de caldera, PCI (directa, combustible de los "
          f"humos) | {_n(None if i['eta_directa'] is None else 100 * i['eta_directa'], 2)} % |",
          f"| Combustible (gas natural ≈ CH₄) | "
          f"{_n(i['combustible_kgh'], 3)} kg/h |",
          f"| Retorno de condensado / vapor generado | "
          f"{_n(i['retorno_pct'], 1)} % ({_n(i['retorno_kgh'], 3)} kg/h) |",
          f"| Makeup / alimentación | {_n(i['makeup_pct'], 1)} % "
          f"({_n(i['makeup_kgh'], 3)} kg/h) |",
          f"| Purga / alimentación | {_n(i['purga_pct'], 1)} % |",
          f"| Vapor flash recuperado | "
          f"{_n(i['flash_recuperado_kgh'], 3)} kg/h |",
          f"| Vapor flash venteado | {_n(i['flash_venteado_kgh'], 3)} kg/h |",
          f"| Costo del vapor | {_n(i['costo_vapor_usd_t'], 2)} USD/t |",
          f"| — combustible | {_n(i['costo_combustible_usd_a'], 0)} USD/año |",
          f"| — electricidad de bombas | "
          f"{_n(i['costo_electricidad_usd_a'], 0)} USD/año |",
          f"| — agua de reposición | {_n(i['costo_agua_usd_a'], 0)} USD/año |",
          ""]
    L += ["## Comparador «sin medida / con medida»", "",
          "| Medida | En el base | Modelo | Estado sin / con | "
          "Δ combustible (kg/h) | Δ makeup (kg/h) | Ahorro (USD/año) | "
          "Ahorro (% del combustible) |",
          "|---|---|---|---|---:|---:|---:|---:|"]
    comb0 = i["combustible_kgh"]
    for f in comp["medidas"]:
        if f["estado_base"] == "no aplica":
            L.append(f"| {f['nombre']} | no aplica | — | — | — | — | — | — |")
            continue
        est = (f"{f['sin']['estado'] if f.get('sin') else '—'} / "
               f"{f['con']['estado'] if f.get('con') else '—'}")
        pct = 100.0 * f["dcombustible_kgh"] / comb0 if comb0 else None
        L.append(f"| {f['nombre']} | {f['estado_base']} | {f['modelo']} | "
                 f"{est} | {_n(f['dcombustible_kgh'], 3)} | "
                 f"{_n(f['dmakeup_kgh'], 3)} | {_n(f['ahorro_usd_a'], 0)} | "
                 f"{_n(pct, 2)} |")
    L += ["", "Ahorro = costo(sin) − costo(con). «presente»: el caso base "
          "ya tiene la medida y la variante «sin» se la quita; «ausente»: "
          "la variante «con» se la pone.", ""]
    for f in comp["medidas"]:
        L.append(f"- **{f['nombre']}** ({f['estado_base']}): {f['detalle']}."
                 f" Fuente: {f['fuente']}.")
    # Detalle de cada variante re-resuelta.
    L += ["", "### Variantes re-resueltas", "",
          "| Medida | Variante | Estado | Vapor (kg/h) | Combustible "
          "(kg/h) | η (%) | Makeup (kg/h) | Retorno (%) | Flash rec. "
          "(kg/h) | Costo del vapor (USD/t) |",
          "|---|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for f in comp["medidas"]:
        for k in ("sin", "con"):
            v = f.get(k)
            if not v or not v.get("ind"):
                continue
            x = v["ind"]
            tag = k + (" (base)" if f.get("base_es") == k else "")
            L.append(f"| {f['nombre']} | {tag} | {v['estado']} | "
                     f"{_n(x['vapor_kgh'], 3)} | "
                     f"{_n(x['combustible_kgh'], 3)} | "
                     f"{_n(100 * x['eta'], 2)} | {_n(x['makeup_kgh'], 3)} | "
                     f"{_n(x['retorno_pct'], 1)} | "
                     f"{_n(x['flash_recuperado_kgh'], 3)} | "
                     f"{_n(x['costo_vapor_usd_t'], 2)} |")
    ais = next((f["aislamiento"] for f in comp["medidas"]
                if f.get("aislamiento")), None)
    if ais:
        L += ["", "### Aislamiento (correlación, no re-resuelto)", "",
              "| Cabezal | P (bar a) | T (°C) | DN | L (m) | Desnudo (kW) | "
              "Aislado (kW) | Condensado evitado (kg/h) |",
              "|---|---:|---:|---:|---:|---:|---:|---:|"]
        for t in ais["tramos"]:
            L.append(f"| {t['cabezal']} | {_n(t['P_bar'], 3)} | "
                     f"{_n(t['T_C'], 1)} | {t['DN']} | {_n(t['L_m'], 0)} | "
                     f"{_n(t['Q_desnudo_kW'], 3)} | "
                     f"{_n(t['Q_aislado_kW'], 3)} | "
                     f"{_n(t['condensado_kgh'], 3)} |")
        L.append(f"| **Total** | | | | | | | **{_n(ais['dvapor_kgh'], 3)}** |")
    return "\n".join(L) + "\n"
