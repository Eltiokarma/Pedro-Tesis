#!/usr/bin/env python3
"""
tools/a8_lazo_azucar.py — arma data/examples/lazo_vapor_azucar.json (A8).

El ingenio del ejemplo `sugar` con su lazo de vapor real.  El proceso
(bomba, calentador de jugo, clarificador, cuádruple efecto, tacho, filtro y
secador) es el de `sugar.json`, que no se toca.  Se le agrega:

  caldera (gas natural, supuesto) con purga y economizador → cabezal HP →
  PRV y desobrecalentador → cabezal de escape LP → calandria de EV-101 →
  trampa → mirilla → tanque flash V-201 a la presión de los vahos 1 →
  revaporizado a los vahos 1, condensado al desaireador (95 %) → DA con
  makeup automático → bomba de BFW → economizador → caldera.

Y el múltiple efecto de verdad: los vahos de EV-101 (más el revaporizado)
calientan EV-102, el calentador de jugo R-101 y el tacho EV-105 (sangría
de vahos); los vahos de EV-102 calientan EV-103 y los de EV-103 a EV-104.
Los vahos de EV-104 y del tacho van al condensador, fuera del lazo.

El solver estacionario fija la evaporación de cada efecto con su factor de
concentración, y el vapor de cada calandria por entalpía.  En un múltiple
efecto real la evaporación de cada efecto sale de su balance de calor; aquí
eso se impone eligiendo los factores de EV-101, EV-102 y EV-103 (el de
EV-104 cierra el producto de los cuatro, que queda igual al de `sugar`: la
meladura que llega al tacho no cambia) para que cada efecto produzca
exactamente el vapor que piden sus usuarios.  Es el mismo papel que tenía
el Broyden de A4 antes de #198.  Ver docs/A8_AZUCAR.md §4.

USO:
    python tools/a8_lazo_azucar.py           # escribe el JSON
    python tools/a8_lazo_azucar.py --check   # resuelve e imprime, sin escribir
"""
import json
import os
import sys
from copy import copy

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

import steam_tables as stt                       # noqa: E402
from equipment_costs import EQUIPMENT_DATA       # noqa: E402
from flowsheet_model import Block, Flowsheet, Stream   # noqa: E402

SRC = os.path.join(_ROOT, "data", "examples", "sugar.json")
OUT = os.path.join(_ROOT, "data", "examples", "lazo_vapor_azucar.json")
KGH = 8760.0 / 1000.0          # kg/h → t/año (unidad del simulador)
W = {"water": 1.0}

# ── Datos del lazo (fuente o supuesto en docs/A8_AZUCAR.md §5) ───────────
P_HP = 11.013      # bar a: caldera y cabezal HP, 10 bar g (supuesto, = A4)
P_LP = 2.513       # bar a: vapor de escape a la calandria de EV-101 (sup.)
P_DA = 1.213       # bar a: desaireador, 0,2 bar g (Spirax Sarco, de memoria)
P_ATM = 1.013      # bar a: receptor de condensado vegetal V-202
P_BFW = 13.0       # bar a: descarga de la bomba de alimentación (supuesto)
P_CV = 3.0         # bar a: descarga de P-202, condensado vegetal (supuesto)
F_PURGA = 0.05     # purga / alimentación (supuesto; DOE #9 da 4–8 %)
NO_RETORNO = 0.05  # condensado de vapor vivo que no vuelve (supuesto)
T_MAKEUP = 15.0    # °C, agua tratada de reposición (supuesto)
P_MAKEUP = 3.0     # bar a (supuesto)
DSH_MARGEN = 5.0   # K sobre T_sat del LP (supuesto; A3.4)
DA_VENTEO = 0.005  # venteo / vapor del desaireador (supuesto; A3.3)
PSV_SET = {"PSV-101": 13.013, "PSV-102": 4.513, "PSV-201": 3.013}
PSV_CAP = {"PSV-101": 60000.0, "PSV-102": 60000.0, "PSV-201": 60000.0}

# Gas natural ≈ metano (supuesto); exceso de aire 15 % (supuesto).  Igual
# que A4: el ejemplo `sugar` es de jugo, no de caña, y su auditoría prohíbe
# inventar bagazo sin balance (docs/AUDITORIA_PROCESOS_INDUSTRIALES_2026-11.md).
EXCESO_AIRE = 0.15
LHV_CH4_KJ_KG = 802.31 / 16.043 * 1000.0
T_GAS_IN = 230.0    # °C (supuesto, = A4)
T_GAS_OUT = 150.0   # °C (supuesto, = A4)
P_GAS = 1.05        # bar a (supuesto)

# Efectos del ejemplo sugar: P de operación (bar a) y T (°C) de vahos y
# concentrado; son las de sugar.json, sin cambio.
EFECTOS = {"EV-101": (1.433, 110.0), "EV-102": (0.846, 95.0),
           "EV-103": (0.474, 80.0), "EV-104": (0.25, 65.0),
           "EV-105 (tacho al vacío)": (0.25, 65.0)}
EV4 = ("EV-101", "EV-102", "EV-103", "EV-104")


def tsat_C(p_bar):
    return stt.saturation_temperature_K(p_bar / 10.0) - 273.15


def flue_gas():
    """Composición másica y kg de gas por kg de CH4 (combustión completa,
    aire 21/79 en moles, exceso EXCESO_AIRE).  La misma de A4."""
    o2 = 2.0 * (1.0 + EXCESO_AIRE)
    n2 = o2 * 79.0 / 21.0
    moles = {"carbon dioxide": 1.0, "water": 2.0,
             "oxygen": o2 - 2.0, "nitrogen": n2}
    mw = {"carbon dioxide": 44.0095, "water": 18.01528, "oxygen": 31.9988,
          "nitrogen": 28.0134}
    mass = {k: v * mw[k] for k, v in moles.items()}
    tot = sum(mass.values())
    y_h2o = moles["water"] / sum(moles.values())
    return ({k: round(v / tot, 6) for k, v in mass.items()},
            tot / 16.0425, y_h2o)


def sugar_factors():
    with open(SRC, encoding="utf-8") as f:
        d = json.load(f)
    by = {b["name"]: b for b in d["blocks"].values()}
    return [float(by[n]["concentration_factor"]) for n in EV4]


# Posiciones (esquina superior izquierda, unidades del lienzo).  Fila 1:
# jugo → R-101 → clarificador → cuádruple efecto.  Debajo, entre efectos,
# el cabezal de vahos 1; abajo a la derecha el tacho, el filtro y el
# secador; abajo a la izquierda la caldera, los cabezales y el desaireador.
POS = {
    # proceso (de sugar.json, redistribuido)
    "P-101": (-200, 316), "R-101": (-40, 332), "V-101": (170, 300),
    "EV-101": (580, 300), "EV-102": (1180, 300), "EV-103": (1600, 300),
    "EV-104": (2020, 300), "EV-105 (tacho al vacío)": (2180, 640),
    "FL-101": (2360, 648), "DR-101": (2540, 661),
    # vapor vivo
    "B-101": (-560, 1040), "SP-101": (-400, 1056), "PSV-101": (-260, 920),
    "PRV-101": (-250, 1051), "DSH-101": (-100, 1056), "SP-102": (60, 1056),
    "PSV-102": (300, 1170),
    "ST-101": (700, 662), "FG-101": (790, 676), "V-201": (880, 660),
    "MX-201": (760, 480), "SP-201": (880, 477), "PSV-201": (1000, 380),
    "SP-202": (1000, 810),
    # condensado vegetal (vahos 1)
    "ST-R101": (-220, 470), "FG-R101": (-120, 484),
    "ST-102": (1300, 456), "FG-102": (1400, 470),
    "ST-105": (2300, 780), "FG-105": (2400, 794),
    "V-202": (1520, 640), "P-202": (1600, 920),
    # desaireador y BFW
    "DA-101": (-250, 1360), "P-103": (-100, 1500), "SP-103": (40, 1505),
    "E-108": (-760, 1510), "P-102": (-450, 1361),
}


def build(cfs, gas_kgh, acoplado=True):
    """Flowsheet completo.  ``cfs``: factores de EV-101…EV-104.
    ``acoplado=False``: las calandrias de EV-102…105 y R-101 quedan como
    duty (vahos al condensador), solo para medir sus demandas."""
    with open(SRC, encoding="utf-8") as f:
        fs = Flowsheet.from_dict(json.load(f))
    B = {b.name: b for b in fs.blocks.values()}
    S = {s.name: s for s in fs.streams.values()}
    for n, cf in zip(EV4, cfs):
        B[n].concentration_factor = float(cf)
    for n, b in B.items():
        b.x, b.y = POS[n]
    nid = [max(list(fs.blocks) + list(fs.streams)) + 1]
    gas_comp, _, y_h2o = flue_gas()
    T_rocio = tsat_C(y_h2o * P_GAS)

    def blk(name, eq, S_=None, **kw):
        i = nid[0]
        nid[0] += 1
        x, y = POS[name]
        if S_ is None:
            # Tamaño de costeo: el mínimo de Turton (supuesto, como A4).
            S_ = float(EQUIPMENT_DATA[eq]["S_min"])
        b = Block(id=i, name=name, eq_type=eq, x=x, y=y, S=S_, S_locked=True,
                  **kw)
        fs.blocks[i] = b
        return b

    def st(name, src, sp, dst, dp, **kw):
        i = nid[0]
        nid[0] += 1
        d = dict(id=i, name=name, src=src.id if src else 0,
                 dst=dst.id if dst else 0, src_port=sp, dst_port=dp)
        d.update(kw)
        fs.streams[i] = Stream(**d)
        return fs.streams[i]

    def agua(**kw):
        d = dict(composition=dict(W), main_component="water")
        d.update(kw)
        return d

    def fija_p(p):
        return dict(pressure_bar=p, pressure_locked=True,
                    pressure_lock_origin="user")

    def vapor(T, P, **kw):
        return agua(temperature=T, temperature_locked=True, phase="vapor",
                    phase_locked=True, pressure_bar=P, **kw)

    def liquido(T=None, **kw):
        d = dict(phase="liquid", phase_locked=True)
        if T is not None:
            d.update(temperature=T, temperature_locked=True)
        d.update(kw)
        return agua(**d)

    T_HP, T_DA = tsat_C(P_HP), tsat_C(P_DA)
    T_LP_V = tsat_C(P_LP) + DSH_MARGEN
    P1, T1 = EFECTOS["EV-101"]

    # ── generación y cabezales ──
    caldera = blk("B-101", "Boiler — water tube", S_=12.0,
                  boiler_blowdown_fraction=F_PURGA)
    hp = blk("SP-101", "Splitter — flow divider", S_=12.0)
    psv = {n: blk(n, "Valve — relief", psv_set_pressure_bar=PSV_SET[n],
                  psv_capacity_kg_h=PSV_CAP[n]) for n in PSV_SET}
    prv = blk("PRV-101", "Valve — pressure reducing",
              prv_set_pressure_bar=P_LP)
    dsh = blk("DSH-101", "Attemperator — spray", dsh_sat_margin_K=DSH_MARGEN)
    lp = blk("SP-102", "Splitter — flow divider", S_=12.0)
    st("S-101 vapor caldera", caldera, "vapor_out", hp, "alimentacion",
       **vapor(T_HP, P_HP, pressure_locked=True,
               pressure_lock_origin="user"))
    st("S-102 ramal PSV-101", hp, "producto_1", psv["PSV-101"], "entrada",
       **vapor(T_HP, P_HP, mass_flow=0.0, mass_flow_locked=True))
    st("S-103 a PRV-101", hp, "producto_2", prv, "entrada",
       **vapor(T_HP, P_HP))
    st("S-104", prv, "salida", dsh, "entrada",
       **agua(phase="vapor", phase_locked=True))
    st("S-105 cabezal LP (escape)", dsh, "salida", lp, "alimentacion",
       **agua(phase="vapor", phase_locked=True))
    st("S-106 ramal PSV-102", lp, "producto_3", psv["PSV-102"], "entrada",
       **vapor(T_LP_V, P_LP, mass_flow=0.0, mass_flow_locked=True))
    for n in PSV_SET:
        st(f"S-{n} venteo", psv[n], "venteo", None, "",
           **agua(phase="vapor", phase_locked=True, role="waste"))

    # ── EV-101 con vapor vivo; trampa, mirilla y flash a los vahos 1 ──
    ev1 = B["EV-101"]
    st("S-vapor EV-101", lp, "producto_1", ev1, "steam_in",
       **vapor(T_LP_V, P_LP, role="utility"))
    st101 = blk("ST-101", "Steam trap", trap_type="flotador",
                trap_back_pressure_bar=P1)
    fg101 = blk("FG-101", "Sight glass — flow")
    st("S-condensado EV-101", ev1, "cond_out", st101, "entrada",
       **liquido(tsat_C(P_LP), role="utility", pressure_bar=P_LP))
    st("S-descarga ST-101", st101, "descarga", fg101, "entrada", **agua())
    v201 = blk("V-201", "Flash tank — condensate", flash_tank_pressure_bar=P1)
    st("S-mirilla FG-101", fg101, "salida", v201, "entrada", **agua())

    # ── vahos 1: EV-101 + revaporizado → MX-201 → SP-201 (sangría) ──
    vah1 = S["S-vap1-a-condensacion"]
    if acoplado:
        mx = blk("MX-201", "Mixer — static")
        sp1 = blk("SP-201", "Splitter — flow divider", S_=12.0)
        vah1.name = "S-vahos 1"
        vah1.dst, vah1.dst_port, vah1.role = mx.id, "alimentacion_1", "utility"
        st("S-revaporizado V-201", v201, "vapor", mx, "alimentacion_2",
           **vapor(T1, P1))
        st("S-107 cabezal de vahos 1", mx, "producto", sp1, "alimentacion",
           **vapor(T1, P1, role="utility"))
        st("S-108 ramal PSV-201", sp1, "producto_1", psv["PSV-201"],
           "entrada", **vapor(T1, P1, mass_flow=0.0, mass_flow_locked=True))
    else:
        st("S-revaporizado V-201", v201, "vapor", None, "",
           **vapor(T1, P1, role="waste"))
        sp1 = None
    for s in (vah1,):
        s.pressure_bar, s.pressure_locked = P1, True

    # ── usuarios de los vahos 1: EV-102, R-101 y el tacho EV-105 ──
    usuarios1 = [(B["EV-102"], "steam_in", "cond_out", "producto_2", "102"),
                 (B["R-101"], "shell_in", "shell_out", "producto_4", "R101"),
                 (B["EV-105 (tacho al vacío)"], "steam_in", "cond_out",
                  "producto_3", "105")]
    # R-101: el jugo pasa por los tubos.
    S["S-jugo-b"].dst_port = "tube_in"
    S["S-1"].src_port = "tube_out"
    v202 = blk("V-202", "Flash tank — condensate",
               flash_tank_pressure_bar=P_ATM)
    entradas = {"R101": "entrada", "102": "entrada_2", "105": "entrada_3"}
    if acoplado:
        for u, pin, pout, port, tag in usuarios1:
            st(f"S-vahos 1 a {u.name.split(' ')[0]}", sp1, port, u, pin,
               **vapor(T1, P1, role="utility"))
            trampa = blk(f"ST-{tag}", "Steam trap", trap_type="flotador",
                         trap_back_pressure_bar=P_ATM)
            fg = blk(f"FG-{tag}", "Sight glass — flow")
            st(f"S-condensado {u.name.split(' ')[0]}", u, pout, trampa,
               "entrada", **liquido(T1, role="utility", pressure_bar=P1))
            st(f"S-descarga ST-{tag}", trampa, "descarga", fg, "entrada",
               **agua())
            st(f"S-mirilla FG-{tag}", fg, "salida", v202, entradas[tag],
               **agua())
    else:
        # Sin calandria: V-202 recibe un hilo nulo para no quedar suelto.
        pass

    # ── EV-102 → EV-103 → EV-104: vahos al efecto siguiente ──
    for k, (a, b) in enumerate((("EV-102", "EV-103"), ("EV-103", "EV-104")),
                               start=2):
        vah = S[f"S-vap{k}-a-condensacion"]
        Pk, Tk = EFECTOS[a]
        vah.pressure_bar, vah.pressure_locked = Pk, True
        if acoplado:
            vah.name = f"S-vahos {k}"
            vah.dst, vah.dst_port, vah.role = B[b].id, "steam_in", "utility"
            st(f"S-condensado {b}", B[b], "cond_out", None, "",
               **liquido(Tk, role="product", pressure_bar=Pk))
    if acoplado:
        # El condensado de EV-103 y EV-104 sale bajo vacío: va a la
        # extracción de condensado, fuera del lazo (docs/A8_AZUCAR.md §7).
        for n in ("EV-103", "EV-104"):
            s = next(x for x in fs.streams.values()
                     if x.name == f"S-condensado {n}")
            s.role = "utility"
        S["S-vap4-a-condensacion"].name = "S-vahos 4 a condensador"
        S["S-vap-crist-a-condensacion"].name = "S-vahos tacho a condensador"

    # ── condensado vegetal (vahos 1) a proceso ──
    p202 = blk("P-202", "Pump — centrifugal")
    st("S-venteo V-202", v202, "vapor", None, "", **agua(role="waste"))
    st("S-202", v202, "liquido", p202, "succion", **agua())
    st("S-condensado vegetal a proceso", p202, "descarga", None, "",
       **liquido(role="product", **fija_p(P_CV)))

    # ── retorno de vapor vivo, desaireador, BFW y caldera ──
    sp_ret = blk("SP-202", "Splitter — flow divider", splitter_active=True,
                 splitter_fractions=[1 - NO_RETORNO, NO_RETORNO])
    da = blk("DA-101", "Deaerator — tray", da_pressure_bar=P_DA,
             da_vent_fraction=DA_VENTEO)
    p101 = blk("P-103", "Pump — centrifugal")
    sp_bfw = blk("SP-103", "Splitter — flow divider", S_=12.0)
    eco = blk("E-108", "Heat exch. — economizer", econ_gas_out_C=T_GAS_OUT,
              econ_acid_dew_C=round(T_rocio, 1))
    st("S-203 condensado V-201", v201, "liquido", sp_ret, "alimentacion",
       **liquido())
    st("S-204 retorno al DA", sp_ret, "producto_1", da, "retorno",
       **liquido())
    st("S-205 condensado no retornado", sp_ret, "producto_2", None, "",
       **liquido(role="waste"))
    p_mk = blk("P-102", "Pump — centrifugal")
    st("S-211 makeup", None, "", p_mk, "succion",
       **liquido(T_MAKEUP, composition_locked=True, role="feed",
                 **fija_p(P_ATM)))       # caudal: balance del DA (solver)
    st("S-211b makeup al DA", p_mk, "descarga", da, "makeup",
       **liquido(**fija_p(P_MAKEUP)))
    st("S-212 vapor al DA", lp, "producto_2", da, "vapor_calentamiento",
       **vapor(T_LP_V, P_LP))
    st("S-213 venteo DA", da, "venteo", None, "", **agua(role="waste"))
    st("S-214 BFW", da, "salida", p101, "succion", **agua())
    st("S-215", p101, "descarga", sp_bfw, "alimentacion",
       **liquido(**fija_p(P_BFW)))
    st("S-216 agua al DSH", sp_bfw, "producto_1", dsh, "agua_in",
       **liquido(T_DA))
    st("S-217 alimentación caldera", sp_bfw, "producto_2", eco, "tube_in",
       **liquido(T_DA))                  # caudal: demanda de vapor (solver)
    st("S-218 BFW precalentada", eco, "tube_out", caldera, "agua_in",
       **agua())
    st("S-219 purga", caldera, "blowdown", None, "", **agua(role="waste"))
    st("S-220 gases de combustión", None, "", eco, "shell_in",
       composition=dict(gas_comp), composition_locked=True,
       main_component="nitrogen", mass_flow=gas_kgh * KGH,
       mass_flow_locked=True, temperature=T_GAS_IN, temperature_locked=True,
       phase="vapor", phase_locked=True, role="feed", **fija_p(P_GAS))
    st("S-221 gases a chimenea", eco, "shell_out", None, "",
       composition=dict(gas_comp), main_component="nitrogen",
       phase="vapor", phase_locked=True, role="waste")
    if not acoplado:
        # V-202 sin entradas no tiene sentido en el modo de medición.
        for sid in [i for i, s in fs.streams.items()
                    if v202.id in (s.src, s.dst) or p202.id in (s.src, s.dst)]:
            del fs.streams[sid]
        del fs.blocks[v202.id], fs.blocks[p202.id]
    fs._next_id = nid[0]
    return fs


def _by_name(fs):
    return {s.name: s for s in fs.streams.values()}


def _kgh(s):
    return s.mass_flow / KGH


def _dh_vapor(Tk, Pk):
    """h(vapor saturado) − h(líquido saturado) a (T, P) por kg, con la misma
    función de entalpía del solver (IF97 para agua pura)."""
    from stream_enthalpy import stream_enthalpy_kW
    a = Stream(id=1, name="a", src=0, dst=0, composition=dict(W), temperature=Tk,
               pressure_bar=Pk, phase="vapor", mass_flow=1.0)
    c = copy(a)
    c.phase = "liquid"
    return stream_enthalpy_kW(a) - stream_enthalpy_kW(c)   # misma escala


def demandas(cfs):
    """Modo de medición: vahos y revaporizado producidos, y el vapor que
    piden los usuarios de cada nivel (kg/h)."""
    import flowsheet_solver as F
    fs = build(cfs, 0.0, acoplado=False)
    F.solve(fs)
    B = {b.name: b for b in fs.blocks.values()}
    S = _by_name(fs)
    P1, T1 = EFECTOS["EV-101"]
    P2, T2 = EFECTOS["EV-102"]
    P3, T3 = EFECTOS["EV-103"]
    # stream_enthalpy_kW devuelve kW para mass_flow en t/año: Δh en kJ/kg
    # = kW / (kg/s de 1 t/año).
    kg_s = 1000.0 / (8760.0 * 3600.0)
    dh1 = _dh_vapor(T1, P1) / kg_s
    dh2 = _dh_vapor(T2, P2) / kg_s
    dh3 = _dh_vapor(T3, P3) / kg_s
    q = {n: float(B[n].duty) for n in B}
    d1 = (q["EV-102"] + q["R-101"] + q["EV-105 (tacho al vacío)"]) / dh1
    d2 = q["EV-103"] / dh2
    d3 = q["EV-104"] / dh3
    prod1 = _kgh(S["S-vap1-a-condensacion"]) + _kgh(S["S-revaporizado V-201"])
    return ([prod1, _kgh(S["S-vap2-a-condensacion"]),
             _kgh(S["S-vap3-a-condensacion"])],
            [d1 * 3600.0, d2 * 3600.0, d3 * 3600.0])


def factores(verbose=True):
    """f1, f2, f3 tales que cada efecto produce lo que piden sus usuarios;
    f4 = Π/(f1·f2·f3) con Π el producto de los factores de sugar."""
    import numpy as np
    from scipy.optimize import fsolve
    f0 = sugar_factors()
    PI = float(np.prod(f0))

    def cf(x):
        return [x[0], x[1], x[2], PI / (x[0] * x[1] * x[2])]

    def r(x):
        prod, dem = demandas(cf(x))
        res = [p - d for p, d in zip(prod, dem)]
        if verbose:
            print("  f =", [round(v, 6) for v in cf(x)], "r =",
                  [round(v, 4) for v in res])
        return res
    x = fsolve(r, f0[:3], xtol=1e-12)
    return cf(x), PI


def gas_requerido(fs):
    """kg/h de gases (combustión del gas natural, base PCI), como A4."""
    from stream_enthalpy import specific_enthalpy_kJ_kg, stream_enthalpy_kW
    gas_comp, gas_por_kg, _ = flue_gas()
    b = next(x for x in fs.blocks.values() if x.name == "B-101")
    S = _by_name(fs)
    q_eco = (stream_enthalpy_kW(S["S-218 BFW precalentada"])
             - stream_enthalpy_kW(S["S-217 alimentación caldera"]))
    h_out = specific_enthalpy_kJ_kg(gas_comp, T_GAS_OUT, "vapor")
    h_25 = specific_enthalpy_kJ_kg(gas_comp, 25.0, "vapor")
    q_agua = float(b.duty) + q_eco
    m_f = q_agua / (LHV_CH4_KJ_KG - gas_por_kg * (h_out - h_25))
    return m_f * gas_por_kg * 3600.0, m_f * 3600.0, q_agua, q_eco


def resolver(cfs, gas0=60000.0, verbose=True):
    import flowsheet_solver as F
    gas = gas0
    for vuelta in range(30):
        fs = build(cfs, gas)
        res = F.solve(fs)
        gas_n = gas_requerido(fs)[0]
        if verbose:
            print(f"vuelta {vuelta}: gas={gas:.6f}→{gas_n:.6f} kg/h, "
                  f"{res.overall_status}")
        if abs(gas_n - gas) < 1e-6:
            break
        gas = gas_n
    return gas, fs, res


def main(write=True):
    cfs, PI = factores()
    cfs = [round(float(c), 12) for c in cfs]
    print("factores:", cfs, "producto", PI)
    gas, fs, res = resolver(cfs)
    gas = round(gas, 6)
    import flowsheet_solver as F
    fs = build(cfs, gas)
    res = F.solve(fs)
    S = _by_name(fs)
    print("estado:", res.overall_status)
    print(f"alimentación {_kgh(S['S-217 alimentación caldera']):.6f} kg/h, "
          f"makeup {_kgh(S['S-211 makeup']):.6f} kg/h")
    if res.overall_status != "ok":
        print(res.mass_balance_errors, res.energy_balance_errors)
        raise SystemExit("el lazo no cierra")
    agua, ent, sal, q_user, ind = indicadores(fs)
    for titulo, dd in (("agua", agua), ("entradas", ent), ("salidas", sal),
                       ("usuarios", q_user), ("indicadores", ind)):
        print(titulo)
        for k, v in dd.items():
            print(f"    {k:32s} {v:14.6f}")
    print(f"    Σ pérdidas de agua {sum(agua.values()):.6f}, "
          f"Σ entradas {sum(ent.values()):.6f}, Σ salidas {sum(sal.values()):.6f}")
    if write:
        fs2 = layout(build(cfs, gas))
        with open(OUT, "w", encoding="utf-8", newline="\n") as f:
            json.dump(fs2.to_dict(), f, ensure_ascii=False, indent=1,
                      sort_keys=True)
            f.write("\n")
        print("escrito", OUT)
    return fs, res


def indicadores(fs):
    """Balance de agua y de energía del lazo de vapor vivo e indicadores de
    ahorro (docs/A8_AZUCAR.md §3, §4 y §6).  kg/h y kW; entalpías del
    solver (referencia 25 °C, IF97 para el agua)."""
    from stream_enthalpy import stream_enthalpy_kW as H
    S = _by_name(fs)
    B = {b.name: b for b in fs.blocks.values()}
    m = {n: _kgh(s) for n, s in S.items()}
    gas, m_f, q_agua, q_eco = gas_requerido(fs)
    agua = {
        "purga": m["S-219 purga"],
        "venteo DA": m["S-213 venteo DA"],
        "no retornado": m["S-205 condensado no retornado"],
        "revaporizado a vahos 1": m["S-revaporizado V-201"],
        "PSV": sum(m[f"S-{n} venteo"] for n in PSV_SET),
    }
    q_ev1 = H(S["S-vapor EV-101"]) - H(S["S-condensado EV-101"])
    bombas = {n: float(B[n].duty) for n in ("P-103", "P-102")}
    ent = {"caldera": float(B["B-101"].duty), "economizador": q_eco,
           **{f"bomba {n}": v for n, v in bombas.items()}}
    sal = {"calor a EV-101": q_ev1,
           "purga": H(S["S-219 purga"]),
           "no retornado": H(S["S-205 condensado no retornado"]),
           "revaporizado a vahos 1": H(S["S-revaporizado V-201"]),
           "venteo DA": H(S["S-213 venteo DA"]),
           "− makeup": -H(S["S-211 makeup"])}
    # Usuarios de los vahos y calor de proceso de cada uno (kW).
    q_user = {}
    for u, si, so in (("EV-102", "S-vahos 1 a EV-102", "S-condensado EV-102"),
                      ("R-101", "S-vahos 1 a R-101", "S-condensado R-101"),
                      ("EV-105", "S-vahos 1 a EV-105", "S-condensado EV-105"),
                      ("EV-103", "S-vahos 2", "S-condensado EV-103"),
                      ("EV-104", "S-vahos 3", "S-condensado EV-104")):
        q_user[u] = H(S[si]) - H(S[so])
    q_user["EV-101"] = q_ev1
    # Caso sin integración: cada carga con vapor vivo del cabezal LP.
    T_LP_V = tsat_C(P_LP) + DSH_MARGEN
    a = Stream(id=1, name="a", src=0, dst=0, composition=dict(W),
               temperature=T_LP_V, pressure_bar=P_LP, phase="vapor",
               mass_flow=1.0)
    c = copy(a)
    c.temperature, c.phase = tsat_C(P_LP), "liquid"
    kg_s = 1000.0 / (8760.0 * 3600.0)
    dh_lp = (H(a) - H(c)) / kg_s
    q_total = sum(q_user.values())
    vapor_base = q_total / dh_lp * 3600.0
    evap4 = sum(m[n] for n in ("S-vahos 1", "S-vahos 2", "S-vahos 3",
                               "S-vahos 4 a condensador"))
    evap_tacho = m["S-vahos tacho a condensador"]
    ind = {
        "vapor de caldera": m["S-101 vapor caldera"],
        "vapor vivo a EV-101": m["S-vapor EV-101"],
        "combustible (CH4)": m_f,
        "gases": gas,
        "eta PCI": q_agua / (m_f / 3600.0 * LHV_CH4_KJ_KG),
        "evaporación 4 efectos": evap4,
        "evaporación tacho": evap_tacho,
        "economía 4 efectos": evap4 / m["S-vapor EV-101"],
        "economía con tacho": (evap4 + evap_tacho) / m["S-vapor EV-101"],
        "retorno de condensado": m["S-204 retorno al DA"] / m["S-vapor EV-101"],
        "vapor / t de jugo": m["S-101 vapor caldera"] / m["S-jugo"],
        "vapor / t de azúcar": m["S-101 vapor caldera"] / m["S-azucar"],
        "calor de proceso (6 cargas)": q_total,
        "Δh del vapor LP": dh_lp,
        "vapor vivo sin integración": vapor_base,
        "ahorro de vapor vivo": 1.0 - m["S-vapor EV-101"] / vapor_base,
    }
    return agua, ent, sal, q_user, ind


def _port(fs, name, port):
    """Coordenada absoluta de un puerto, con las dimensiones visuales con
    que el lienzo dibuja el bloque (como tools/a4_lazo_lacteo.py)."""
    import pfd_symbols as pfd
    from editor_chrome import BLOCK_DIMS, isa_type_for_eq
    b = next(x for x in fs.blocks.values() if x.name == name)
    isa = isa_type_for_eq(b.eq_type)
    if isa in BLOCK_DIMS:
        w, h = BLOCK_DIMS[isa][0] * 1.6, BLOCK_DIMS[isa][1] * 1.6
    else:
        w, h = pfd.block_dims(b.eq_type)
    px, py = pfd.port_coords(b.eq_type, w, h, block=b)[port]
    return b.x + px, b.y + py


def waypoints(fs):
    """Waypoints de los tramos largos o que el ruteo automático cruzaría.
    Solo dibujo: no cambia el modelo."""
    P = lambda n, p: _port(fs, n, p)              # noqa: E731
    wp, ends = {}, {}
    TACHO = "EV-105 (tacho al vacío)"
    # Vahos de cada efecto al siguiente: suben, pasan por arriba y bajan a
    # la calandria (steam_in, abajo a la izquierda).  Cruzan una vez el
    # concentrado que entra al mismo efecto: los dos puertos están del
    # mismo lado.
    x, y = P("EV-101", "venteo")
    xm, ym = P("MX-201", "alimentacion_1")
    wp["S-vahos 1"] = [(x, 230), (xm - 40, 230), (xm - 40, ym)]
    for k, (a, b) in ((2, ("EV-102", "EV-103")), (3, ("EV-103", "EV-104"))):
        x, y = P(a, "venteo")
        xs, ys = P(b, "steam_in")
        wp[f"S-vahos {k}"] = [(x, 230 - 15 * k), (xs - 30, 230 - 15 * k),
                              (xs - 30, ys)]
    # Concentrados: recto por la altura del producto y baja a la entrada.
    for s_, a, b in (("S-ev1", "EV-101", "EV-102"), ("S-ev2", "EV-102", "EV-103"),
                     ("S-ev3", "EV-103", "EV-104")):
        x, y = P(a, "producto")
        xa, ya = P(b, "alimentacion")
        wp[s_] = [(xa - 50, y), (xa - 50, ya)]
    x, y = P("EV-104", "producto")
    xa, ya = P(TACHO, "alimentacion")
    wp["S-miel-madre"] = [(x + 30, y), (x + 30, ya - 0)] if False else \
        [(xa - 40, y), (xa - 40, ya)]
    # EV-101: condensado a la trampa por debajo; mirilla → V-201.
    x, y = P("EV-101", "cond_out")
    xt, yt = P("ST-101", "entrada")
    wp["S-condensado EV-101"] = [(x + 15, y), (x + 15, yt)]
    # Revaporizado: sube y entra al mezclador de vahos 1 por la izquierda.
    x, y = P("V-201", "vapor")
    xm, ym = P("MX-201", "alimentacion_2")
    wp["S-revaporizado V-201"] = [(x, 580), (xm - 20, 580), (xm - 20, ym)]
    # Cabezal de vahos 1 (SP-201): PSV arriba, EV-102, R-101 y tacho.
    x, y = P("SP-201", "producto_1")
    wp["S-108 ramal PSV-201"] = [(x + 15, y), (x + 15, P("PSV-201", "entrada")[1])]
    x, y = P("SP-201", "producto_2")
    xs, ys = P("EV-102", "steam_in")
    wp["S-vahos 1 a EV-102"] = [(xs - 30, y), (xs - 30, ys)]
    x, y = P("SP-201", "producto_4")
    xs, ys = P("R-101", "shell_in")
    wp["S-vahos 1 a R-101"] = [(x + 15, y), (x + 15, 790), (xs + 30, 790),
                               (xs + 30, ys)]
    x, y = P("SP-201", "producto_3")
    xs, ys = P(TACHO, "steam_in")
    wp["S-vahos 1 a EV-105"] = [(x + 35, y), (x + 35, 760), (xs - 30, 760),
                                (xs - 30, ys)]
    # Condensado de los usuarios de vahos 1 → trampa → mirilla → V-202.
    x, y = P("R-101", "shell_out")
    xt, yt = P("ST-R101", "entrada")
    wp["S-condensado R-101"] = [(x - 15, y), (x - 15, 440), (xt - 15, 440),
                                (xt - 15, yt)]
    x, y = P("FG-R101", "salida")
    xv, yv = P("V-202", "entrada")
    wp["S-mirilla FG-R101"] = [(x + 20, y), (x + 20, 900), (xv - 40, 900),
                               (xv - 40, yv)]
    x, y = P("EV-102", "cond_out")
    xt, yt = P("ST-102", "entrada")
    wp["S-condensado EV-102"] = [(x + 15, y), (x + 15, yt)]
    x, y = P("FG-102", "salida")
    xv, yv = P("V-202", "entrada_2")
    wp["S-mirilla FG-102"] = [(xv - 15, y), (xv - 15, yv)]
    x, y = P(TACHO, "cond_out")
    xt, yt = P("ST-105", "entrada")
    wp["S-condensado EV-105"] = [(x + 15, y), (x + 15, yt)]
    x, y = P("FG-105", "salida")
    xv, yv = P("V-202", "entrada_4")
    wp["S-mirilla FG-105"] = [(x + 20, y), (x + 20, 1030), (xv, 1030)]
    x, y = P("V-202", "liquido")
    wp["S-202"] = [(x, P("P-202", "succion")[1])]
    # Vapor vivo: LP → calandria de EV-101 por la izquierda y abajo.
    x, y = P("SP-102", "producto_1")
    xs, ys = P("EV-101", "steam_in")
    wp["S-vapor EV-101"] = [(xs - 40, y), (xs - 40, ys)]
    x, y = P("SP-102", "producto_3")
    wp["S-106 ramal PSV-102"] = [(x + 20, y), (x + 20, P("PSV-102", "entrada")[1])]
    x, y = P("SP-101", "producto_1")
    wp["S-102 ramal PSV-101"] = [(x + 20, y), (x + 20, P("PSV-101", "entrada")[1])]
    x, y = P("SP-102", "producto_2")
    xd, yd = P("DA-101", "vapor_calentamiento")
    wp["S-212 vapor al DA"] = [(x + 35, y), (x + 35, yd)]
    # Retorno: V-201 → SP-202 → DA por debajo de todo.
    x, y = P("V-201", "liquido")
    xs, ys = P("SP-202", "alimentacion")
    wp["S-203 condensado V-201"] = [(x, ys)]
    x, y = P("SP-202", "producto_1")
    xd, yd = P("DA-101", "retorno")
    wp["S-204 retorno al DA"] = [(x + 20, y), (x + 20, 1680), (xd - 40, 1680),
                                 (xd - 40, yd)]
    x, y = P("DA-101", "salida")
    wp["S-214 BFW"] = [(x, P("P-103", "succion")[1])]
    x, y = P("SP-103", "producto_1")
    xw, yw = P("DSH-101", "agua_in")
    wp["S-216 agua al DSH"] = [(x + 20, y), (230, y), (230, 1010),
                               (xw, 1010)]
    x, y = P("SP-103", "producto_2")
    xe, ye = P("E-108", "tube_in")
    wp["S-217 alimentación caldera"] = [(x + 35, y), (x + 35, 1640),
                                        (xe + 30, 1640), (xe + 30, ye)]
    x, y = P("E-108", "tube_out")
    xb, yb = P("B-101", "agua_in")
    wp["S-218 BFW precalentada"] = [(x - 30, y), (x - 30, yb)]
    return wp, ends


def layout(fs):
    """Solo dibujo: waypoints y desplazamiento a coordenadas positivas."""
    wp, ends = waypoints(fs)
    OX, OY = 820, 0
    for b in fs.blocks.values():
        b.x, b.y = b.x + OX, b.y + OY
    for s in fs.streams.values():
        s.waypoints = []
        if s.name in wp:
            s.waypoints = [[float(a + OX), float(c + OY)]
                           for a, c in wp.pop(s.name)]
        if s.name in ends:
            a, c = ends.pop(s.name)
            s.end_xy = [float(a + OX), float(c + OY)]
    assert not wp, f"waypoints sin corriente: {sorted(wp)}"
    assert not ends, f"extremos sin corriente: {sorted(ends)}"
    return fs


if __name__ == "__main__":
    main(write="--check" not in sys.argv)
