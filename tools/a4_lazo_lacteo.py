#!/usr/bin/env python3
"""
tools/a4_lazo_lacteo.py — arma data/examples/lazo_vapor_lacteo.json (A4).

Lazo de vapor completo de la planta láctea piloto: caldera con purga y
economizador → cabezal HP (10 bar g) → PRV a MP (4 bar g) y a LP (1 bar g,
con desobrecalentador) → usuarios de `leche_gloria` (E-101, E-102, E-104,
E-107) y los evaporadores EV-101 y EV-102 → trampas + mirillas → tanque flash V-201 (revaporizado al LP) y
receptor venteado V-202 → retorno → desaireador con makeup → bomba de BFW →
economizador → caldera.  PSV en la caldera, aguas abajo de cada PRV y en el
tanque flash presurizado.  Cada número está en docs/A4_LAZO_LACTEO.md con
su fuente o como supuesto.

Por qué este script existe: el solver estacionario no tiene los dos lazos
de control que cierran un sistema de vapor real (la caldera produce lo que
pide el cabezal; el control de nivel del desaireador repone lo que se
pierde).  El ejemplo declara entonces dos caudales —la alimentación de la
caldera y el makeup— y este script los calcula con el propio solver
(Broyden sobre dos residuos: el balance del cabezal LP y el del divisor de
BFW) hasta que todos los bloques cierran.  El caudal de gases de combustión
sale de un balance de combustión del gas natural (ver el doc) y se itera
con el duty de la caldera.  El JSON resultante es la fuente de verdad del
ejemplo; este script solo documenta cómo se obtuvieron sus números.

USO:
    python tools/a4_lazo_lacteo.py           # escribe el JSON
    python tools/a4_lazo_lacteo.py --check   # resuelve e imprime, sin escribir
"""
import json
import os
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

import steam_tables as stt                       # noqa: E402
from equipment_costs import EQUIPMENT_DATA       # noqa: E402
from flowsheet_model import Block, Flowsheet, Stream   # noqa: E402

OUT = os.path.join(_ROOT, "data", "examples", "lazo_vapor_lacteo.json")
KGH = 8760.0 / 1000.0          # kg/h → t/año (unidad del simulador)
W = {"water": 1.0}

# ── Datos del lazo (fuente o supuesto en docs/A4_LAZO_LACTEO.md) ─────────
P_HP = 11.013      # bar a: caldera y cabezal HP, 10 bar g (supuesto)
P_MP = 5.013       # bar a: cabezal MP, 4 bar g (supuesto)
P_LP = 2.013       # bar a: cabezal LP y tanque flash V-201, 1 bar g (sup.)
P_DA = 1.213       # bar a: desaireador, 0,2 bar g (Spirax Sarco)
P_ATM = 1.013      # bar a: receptor de condensado venteado V-202
P_BFW = 13.0       # bar a: descarga de la bomba de alimentación (supuesto)
P_COND = 2.013     # bar a: descarga de la bomba de condensado (supuesto)
F_PURGA = 0.05     # purga / alimentación (supuesto; DOE #9 da 4–8 %)
NO_RETORNO = 0.20  # fracción del condensado que no vuelve (supuesto)
T_MAKEUP = 15.0    # °C, agua tratada de reposición (supuesto)
P_MAKEUP = 3.0     # bar a (supuesto)
DSH_MARGEN = 5.0   # K sobre T_sat del LP (supuesto; A3.4)
DA_VENTEO = 0.005  # venteo / vapor del desaireador (supuesto; A3.3)
PSV_SET = {"PSV-101": 13.013, "PSV-102": 7.013, "PSV-103": 3.013,
           "PSV-201": 3.013}        # bar a (supuestos: MAWP de cada lado)
PSV_CAP = {"PSV-101": 1000.0, "PSV-102": 200.0, "PSV-103": 1000.0,
           "PSV-201": 100.0}        # kg/h (supuestos, hoja del fabricante;
                                    # la de caldera y la del LP cubren la
                                    # producción con los evaporadores)

# Gas natural ≈ metano (supuesto); exceso de aire 15 % (supuesto).
EXCESO_AIRE = 0.15
LHV_CH4_KJ_KG = 802.31 / 16.043 * 1000.0   # ΔfH° NIST-JANAF, ver el doc
T_GAS_IN = 230.0    # °C: gases a la salida de la caldera (supuesto)
T_GAS_OUT = 150.0   # °C: gases a la salida del economizador (supuesto)
P_GAS = 1.05        # bar a (supuesto)

# Corrientes de proceso: las de leche_gloria resuelto (main 3ce6e0d).
MILK = {'lactose': 0.047, 'milk_ash': 0.007, 'milk_fat': 0.037,
        'milk_protein': 0.033, 'water': 0.876}
STD = {'lactose': 0.047348, 'milk_ash': 0.007052, 'milk_fat': 0.029862,
       'milk_protein': 0.033245, 'water': 0.882493}
CREMA = {'lactose': 0.029283, 'milk_ash': 0.004361, 'milk_fat': 0.4,
         'milk_protein': 0.020561, 'water': 0.545794}
CONC = {'lactose': 0.139829, 'milk_ash': 0.020826, 'milk_fat': 0.001167,
        'milk_protein': 0.098178, 'water': 0.74}
# Leche descremada que entra al primer efecto (S-desc-evap de leche_gloria
# resuelto, main 5a84443) y los dos efectos tal como están allí: factor de
# concentración, presión de operación y T de vahos y concentrado.
DESCREMADA = {'lactose': 0.04878593663316324,
              'milk_ash': 0.0072659905623860144,
              'milk_fat': 0.00040729834603847625,
              'milk_protein': 0.034253955508391214,
              'water': 0.9092868189500212}
M_DESCREMADA = 8047.184726149772        # t/año (918,63 kg/h)
T_DESCREMADA = 40.0                     # °C
P_BOMBA_EV = 2.0                        # bar a, descarga de P-305 (supuesto)
EVAPORADORES = {   # nombre: (factor de concentración, P_op bar a, T °C)
    "EV-101": (1.6, 0.157, 55.0),
    "EV-102": (1.791360396792498, 0.123, 50.0),
}
PROCESO = {   # usuario: (nombre, composición, t/año, T in, T out, P bomba)
    "E-107": ("concentrado", CONC, 2807.6374, 50.0, 140.0, 4.0),
    "E-102": ("leche std.", STD, 1099.9783, 40.0, 72.0, 2.0),
    "E-101": ("leche cruda", MILK, 9980.0, 4.0, 40.0, 2.0),
    "E-104": ("crema", CREMA, 832.837, 40.0, 85.0, 2.0),
}
# Cada alimentación líquida llega de un tanque a presión atmosférica y entra
# por una bomba (convención del repo, tests/test_examples_start.py).  La
# descarga de las bombas de proceso es un supuesto: 4 bar a para el UHT,
# como en leche_gloria, y 2 bar a para vencer la ΔP de las placas.
P_TANQUE = 1.013

# Disposición en el lienzo (esquina superior izquierda, unidades modelo):
# cabezales a la izquierda (HP arriba, MP, LP), usuarios en una columna,
# trampas → mirillas → tanques a la derecha, desaireador y BFW abajo a la
# izquierda.  Los waypoints de layout() fijan los tramos largos.
X_U = 1500                                   # columna de usuarios
Y_U = {"E-107": -20, "E-102": 324, "E-101": 624, "E-104": 884}
POS = {
    "B-101": (40, 80), "SP-101": (220, 90), "PSV-101": (360, -60),
    "PRV-101": (380, 399), "SP-102": (510, 410), "PSV-102": (640, 470),
    "PRV-102": (380, 620), "MX-101": (500, 692), "DSH-101": (620, 692),
    "SP-103": (760, 692), "SP-105": (930, 1450), "PSV-103": (1060, 1500),
    "DA-101": (200, 1050), "P-101": (320, 1190), "SP-104": (450, 1195),
    "E-108": (-500, 1250), "P-102": (40, 1051),
    "V-201": (2040, 75), "SP-202": (2130, -110), "PSV-201": (2280, -210),
    "V-202": (2040, 719), "P-201": (2130, 900), "MX-201": (2340, 926),
    "SP-201": (2470, 926),
}
for _u, _y in Y_U.items():
    _n = _u.split("-")[1]
    POS[_u] = (X_U, _y)
    POS[f"ST-{_n}"] = (1700, _y + 97)
    POS[f"FG-{_n}"] = (1820, _y + 111)
    POS[f"P-3{_n[1:]}"] = (X_U - 200, _y - 16)
# Evaporadores en una fila al pie de los usuarios: la alimentación entra por
# la izquierda (P-305), el vapor también por la izquierda y desde abajo
# (SP-105), y el condensado sale por la derecha a su trampa y su mirilla.
POS.update({
    "P-305": (760, 1316), "EV-101": (1100, 1300), "EV-102": (1480, 1300),
    "ST-EV101": (1215, 1355.552), "FG-EV101": (1320, 1369.76),
    "ST-EV102": (1595, 1355.552), "FG-EV102": (1700, 1369.76),
})


def tsat_C(p_bar):
    return stt.saturation_temperature_K(p_bar / 10.0) - 273.15


def flue_gas():
    """Composición másica y kg de gas por kg de CH4 (combustión completa,
    aire 21/79 en moles, exceso EXCESO_AIRE)."""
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


def build(feed_kgh, makeup_kgh, gas_kgh):
    fs = Flowsheet()
    nid = [1]
    gas_comp, _, y_h2o = flue_gas()
    T_rocio = tsat_C(y_h2o * P_GAS)

    def blk(name, eq, **kw):
        i = nid[0]
        nid[0] += 1
        x, y = POS[name]
        # Tamaño de costeo: el mínimo de la correlación de Turton (supuesto).
        # La planta piloto queda por debajo de todos los rangos; el costo es
        # entonces una cota superior y no se extrapola (ver el doc, §5).
        S = float(EQUIPMENT_DATA[eq]["S_min"])
        b = Block(id=i, name=name, eq_type=eq, x=x, y=y, S=S, **kw)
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

    T_HP, T_LP, T_DA = tsat_C(P_HP), tsat_C(P_LP), tsat_C(P_DA)
    hg_hp = stt.saturation_properties(P_HP / 10.0)["hg_kJ_kg"]
    T_MP = stt.properties_ph(P_MP / 10.0, hg_hp)["T_K"] - 273.15  # PRV-101
    T_LP_V = T_LP + DSH_MARGEN

    # ── bloques ──
    caldera = blk("B-101", "Boiler — fire tube",
                  boiler_blowdown_fraction=F_PURGA)
    hp = blk("SP-101", "Splitter — flow divider")
    psv = {n: blk(n, "Valve — relief", psv_set_pressure_bar=PSV_SET[n],
                  psv_capacity_kg_h=PSV_CAP[n])
           for n in ("PSV-101", "PSV-102")}
    prv1 = blk("PRV-101", "Valve — pressure reducing",
               prv_set_pressure_bar=P_MP)
    mp = blk("SP-102", "Splitter — flow divider")
    prv2 = blk("PRV-102", "Valve — pressure reducing",
               prv_set_pressure_bar=P_LP)
    mx_lp = blk("MX-101", "Mixer — static")
    dsh = blk("DSH-101", "Attemperator — spray", dsh_sat_margin_K=DSH_MARGEN)
    lp = blk("SP-103", "Splitter — flow divider")
    lp_ev = blk("SP-105", "Splitter — flow divider")
    e107 = blk("E-107", "Heat exch. — double pipe")
    e102 = blk("E-102", "Heat exch. — flat plate")
    e101 = blk("E-101", "Heat exch. — flat plate")
    e104 = blk("E-104", "Heat exch. — flat plate")
    psv["PSV-103"] = blk("PSV-103", "Valve — relief",
                         psv_set_pressure_bar=PSV_SET["PSV-103"],
                         psv_capacity_kg_h=PSV_CAP["PSV-103"])
    evap = {}
    for n, (cf, p_op, _t) in EVAPORADORES.items():
        evap[n] = blk(n, "Evaporator — vertical", evaporator_active=True,
                      concentration_factor=cf, P_op_bar=p_op,
                      volatile_component="water")
    v201 = blk("V-201", "Flash tank — condensate",
               flash_tank_pressure_bar=P_LP)
    sp_fl = blk("SP-202", "Splitter — flow divider")
    psv["PSV-201"] = blk("PSV-201", "Valve — relief",
                         psv_set_pressure_bar=PSV_SET["PSV-201"],
                         psv_capacity_kg_h=PSV_CAP["PSV-201"])
    v202 = blk("V-202", "Flash tank — condensate",
               flash_tank_pressure_bar=P_ATM)
    p201 = blk("P-201", "Pump — centrifugal")
    mx_ret = blk("MX-201", "Mixer — static")
    sp_ret = blk("SP-201", "Splitter — flow divider", splitter_active=True,
                 splitter_fractions=[1 - NO_RETORNO, NO_RETORNO])
    da = blk("DA-101", "Deaerator — tray", da_pressure_bar=P_DA,
             da_vent_fraction=DA_VENTEO)
    p101 = blk("P-101", "Pump — centrifugal")
    sp_bfw = blk("SP-104", "Splitter — flow divider")
    eco = blk("E-108", "Heat exch. — economizer", econ_gas_out_C=T_GAS_OUT,
              econ_acid_dew_C=round(T_rocio, 1))

    # ── generación y cabezales ──
    st("S-101 vapor caldera", caldera, "vapor_out", hp, "alimentacion",
       **vapor(T_HP, P_HP, pressure_locked=True,
               pressure_lock_origin="user"))
    st("S-102 ramal PSV-101", hp, "producto_1", psv["PSV-101"], "entrada",
       **vapor(T_HP, P_HP, mass_flow=0.0, mass_flow_locked=True))
    st("S-103 a PRV-101", hp, "producto_3", prv1, "entrada",
       **vapor(T_HP, P_HP))
    st("S-104 a PRV-102", hp, "producto_4", prv2, "entrada",
       **vapor(T_HP, P_HP))
    st("S-105 cabezal MP", prv1, "salida", mp, "alimentacion",
       **agua(phase="vapor", phase_locked=True))
    st("S-106 ramal PSV-102", mp, "producto_2", psv["PSV-102"], "entrada",
       **vapor(T_MP, P_MP, mass_flow=0.0, mass_flow_locked=True))
    st("S-107", prv2, "salida", mx_lp, "alimentacion_1",
       **agua(phase="vapor", phase_locked=True))
    st("S-108", mx_lp, "producto", dsh, "entrada",
       **agua(phase="vapor", phase_locked=True))
    st("S-109 cabezal LP", dsh, "salida", lp, "alimentacion",
       **agua(phase="vapor", phase_locked=True))
    st("S-111 LP a evaporadores", lp, "producto_3", lp_ev, "alimentacion",
       **vapor(T_LP_V, P_LP))
    st("S-110 ramal PSV-103", lp_ev, "producto_3", psv["PSV-103"], "entrada",
       **vapor(T_LP_V, P_LP, mass_flow=0.0, mass_flow_locked=True))
    for n in ("PSV-101", "PSV-102", "PSV-103", "PSV-201"):
        st(f"S-{n} venteo", psv[n], "venteo", None, "",
           **agua(phase="vapor", phase_locked=True, role="waste"))

    # ── usuarios, trampas y mirillas ──
    usuarios = [  # bloque, P vapor, T vapor, cabezal, puerto, contrapresión
        (e107, P_HP, T_HP, hp, "producto_2", P_LP),
        (e102, P_MP, T_MP, mp, "producto_1", P_LP),
        (e101, P_LP, T_LP_V, lp, "producto_1", P_ATM),
        (e104, P_LP, T_LP_V, lp, "producto_2", P_ATM),
    ]
    mirilla = {}
    for u, P, T_v, cab, puerto, p_back in usuarios:
        n = u.name.split("-")[1]
        nombre, comp, m, t_in, t_out, p_proc = PROCESO[u.name]
        bomba = blk(f"P-3{n[1:]}", "Pump — centrifugal")
        st(f"S-{nombre}", None, "", bomba, "succion",
           composition=dict(comp), composition_locked=True,
           main_component="water", mass_flow=m, mass_flow_locked=True,
           temperature=t_in, temperature_locked=True, phase="liquid",
           phase_locked=True, role="feed", **fija_p(P_TANQUE))
        # T fija a la salida de la bomba (= T del tanque): el calentamiento
        # por el trabajo de bombeo es < 0,01 K y el modelo de líquido no lo
        # ve (A2.3).  Con la T libre, el duty del usuario se conocía tarde y
        # los ramales HP/MP quedaban con el caudal de la primera pasada.
        st(f"S-{nombre} a {u.name}", bomba, "descarga", u, "tube_in",
           composition=dict(comp), main_component="water", phase="liquid",
           phase_locked=True, temperature=t_in, temperature_locked=True,
           **fija_p(p_proc))
        st(f"S-{nombre} {t_out:.0f} °C", u, "tube_out", None, "",
           composition=dict(comp), main_component="water",
           temperature=t_out, temperature_locked=True, pressure_bar=p_proc,
           phase="liquid", phase_locked=True, role="product")
        st(f"S-vapor {u.name}", cab, puerto, u, "shell_in",
           **vapor(T_v, P, role="utility"))
        trampa = blk(f"ST-{n}", "Steam trap", trap_type="flotador",
                     trap_back_pressure_bar=p_back)
        mirilla[u.name] = blk(f"FG-{n}", "Sight glass — flow")
        st(f"S-condensado {u.name}", u, "shell_out", trampa, "entrada",
           **liquido(tsat_C(P), role="utility", pressure_bar=P))
        st(f"S-descarga {trampa.name}", trampa, "descarga",
           mirilla[u.name], "entrada", **agua())
    st("S-mirilla FG-107", mirilla["E-107"], "salida", v201, "entrada",
       **agua())
    st("S-mirilla FG-102", mirilla["E-102"], "salida", v201, "entrada_2",
       **agua())
    st("S-mirilla FG-101", mirilla["E-101"], "salida", v202, "entrada",
       **agua())
    st("S-mirilla FG-104", mirilla["E-104"], "salida", v202, "entrada_2",
       **agua())

    # ── evaporadores (dos efectos de leche_gloria, vapor LP) ──
    # La leche descremada llega del tanque por P-305; el concentrado de
    # EV-101 alimenta a EV-102.  Vahos y concentrado salen a la T y la P
    # de operación de cada efecto, como en leche_gloria.  El vapor de
    # calefacción entra por steam_in (T del cabezal LP) y el condensado
    # sale por cond_out como líquido saturado: su caudal lo fija el balance
    # de entalpía del evaporador (IF97), igual que en los intercambiadores.
    p305 = blk("P-305", "Pump — centrifugal")
    st("S-leche descremada", None, "", p305, "succion",
       composition=dict(DESCREMADA), composition_locked=True,
       main_component="water", mass_flow=M_DESCREMADA,
       mass_flow_locked=True, temperature=T_DESCREMADA,
       temperature_locked=True, phase="liquid", phase_locked=True,
       role="feed", **fija_p(P_TANQUE))
    st("S-leche descremada a EV-101", p305, "descarga", evap["EV-101"],
       "alimentacion", composition=dict(DESCREMADA), main_component="water",
       phase="liquid", phase_locked=True, temperature=T_DESCREMADA,
       temperature_locked=True, **fija_p(P_BOMBA_EV))
    for n, (_cf, p_op, t_op) in EVAPORADORES.items():
        ev = evap[n]
        st(f"S-vahos {n}", ev, "venteo", None, "",
           composition={"water": 1.0}, main_component="water",
           temperature=t_op, temperature_locked=True, phase="vapor",
           phase_locked=True, role="waste", **fija_p(p_op))
    t1, p1 = EVAPORADORES["EV-101"][2], EVAPORADORES["EV-101"][1]
    t2, p2 = EVAPORADORES["EV-102"][2], EVAPORADORES["EV-102"][1]
    st("S-concentrado intermedio", evap["EV-101"], "producto",
       evap["EV-102"], "alimentacion", main_component="water",
       temperature=t1, temperature_locked=True, phase="liquid",
       phase_locked=True, **fija_p(p1))
    st("S-concentrado 50 °C", evap["EV-102"], "producto", None, "",
       main_component="water", temperature=t2, temperature_locked=True,
       phase="liquid", phase_locked=True, role="product", **fija_p(p2))
    for n, puerto, entrada in (("EV-101", "producto_1", "entrada_4"),
                               ("EV-102", "producto_2", "entrada_3")):
        ev = evap[n]
        st(f"S-vapor {n}", lp_ev, puerto, ev, "steam_in",
           **vapor(T_LP_V, P_LP, role="utility"))
        trampa = blk(f"ST-{n.replace('-', '')}", "Steam trap",
                     trap_type="flotador", trap_back_pressure_bar=P_ATM)
        fg = blk(f"FG-{n.replace('-', '')}", "Sight glass — flow")
        st(f"S-condensado {n}", ev, "cond_out", trampa, "entrada",
           **liquido(tsat_C(P_LP), role="utility", pressure_bar=P_LP))
        st(f"S-descarga {trampa.name}", trampa, "descarga", fg, "entrada",
           **agua())
        st(f"S-mirilla {fg.name}", fg, "salida", v202, entrada, **agua())

    # ── condensado ──
    st("S-201 revaporizado", v201, "vapor", sp_fl, "alimentacion",
       **agua(phase="vapor", phase_locked=True))
    st("S-202 revaporizado al LP", sp_fl, "producto_1", mx_lp,
       "alimentacion_2", **vapor(T_LP, P_LP))
    st("S-203 ramal PSV-201", sp_fl, "producto_2", psv["PSV-201"],
       "entrada", **vapor(T_LP, P_LP, mass_flow=0.0, mass_flow_locked=True))
    st("S-204 condensado V-201", v201, "liquido", mx_ret, "alimentacion_1",
       **agua())
    st("S-205 venteo V-202", v202, "vapor", None, "",
       **agua(role="waste"))
    st("S-206", v202, "liquido", p201, "succion", **agua())
    st("S-207", p201, "descarga", mx_ret, "alimentacion_2",
       **liquido(**fija_p(P_COND)))
    st("S-208 retorno", mx_ret, "producto", sp_ret, "alimentacion",
       **liquido())
    st("S-209 retorno al DA", sp_ret, "producto_1", da, "retorno",
       **liquido())
    st("S-210 condensado no retornado", sp_ret, "producto_2", None, "",
       **liquido(role="waste"))

    # ── desaireador, BFW y caldera ──
    p_mk = blk("P-102", "Pump — centrifugal")
    st("S-211 makeup", None, "", p_mk, "succion",
       **liquido(T_MAKEUP, mass_flow=makeup_kgh * KGH, mass_flow_locked=True,
                 composition_locked=True, role="feed", **fija_p(P_TANQUE)))
    st("S-211b makeup al DA", p_mk, "descarga", da, "makeup",
       **liquido(**fija_p(P_MAKEUP)))
    st("S-212 vapor al DA", lp, "producto_4", da, "vapor_calentamiento",
       **vapor(T_LP_V, P_LP))
    st("S-213 venteo DA", da, "venteo", None, "", **agua(role="waste"))
    st("S-214 BFW", da, "salida", p101, "succion", **agua())
    st("S-215", p101, "descarga", sp_bfw, "alimentacion",
       **liquido(**fija_p(P_BFW)))
    st("S-216 agua al DSH", sp_bfw, "producto_1", dsh, "agua_in",
       **liquido(T_DA))
    st("S-217 alimentación caldera", sp_bfw, "producto_2", eco, "tube_in",
       **liquido(T_DA, mass_flow=feed_kgh * KGH, mass_flow_locked=True))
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
    fs._next_id = nid[0]
    return fs


def _port(fs, name, port):
    """Coordenada absoluta de un puerto, con las dimensiones VISUALES con
    que el lienzo dibuja el bloque (glifo ISA × 1,6)."""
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


def layout(fs):
    """Waypoints de los tramos largos o que el ruteo automático cruzaría.
    Solo dibujo: no cambia el modelo."""
    P = lambda n, p: _port(fs, n, p)              # noqa: E731
    wp = {}
    x, y = P("SP-101", "producto_1")
    wp["S-102 ramal PSV-101"] = [(x + 25, y), (x + 25, P("PSV-101", "entrada")[1])]
    x, y = P("SP-101", "producto_3")
    wp["S-103 a PRV-101"] = [(x + 50, y), (x + 50, P("PRV-101", "entrada")[1])]
    x, y = P("SP-101", "producto_4")
    wp["S-104 a PRV-102"] = [(x + 35, y), (x + 35, P("PRV-102", "entrada")[1])]
    x, y = P("SP-102", "producto_2")
    wp["S-106 ramal PSV-102"] = [(x + 20, y), (x + 20, P("PSV-102", "entrada")[1])]
    # Cabezal LP: E-101 (producto_1), E-104 (producto_2), ramal de los
    # evaporadores SP-105 (producto_3) y vapor al DA (producto_4).  Cada
    # salida más baja baja antes (x menor) para que no se crucen.
    x, y = P("SP-103", "producto_3")
    xe, ye = P("SP-105", "alimentacion")
    wp["S-111 LP a evaporadores"] = [(x + 30, y), (x + 30, ye)]
    x, y = P("SP-103", "producto_4")
    wp["S-212 vapor al DA"] = [(x + 15, y), (x + 15, P("DA-101", "vapor_calentamiento")[1])]
    # Vapor por carcasa (convención de servicio): entra por la derecha del
    # usuario.  Cada ramal corre 100 por debajo del borde superior del
    # usuario, lo pasa por debajo y sube a la entrada de carcasa.  El
    # condensado sale por la izquierda, baja (cruzando el ramal de vapor:
    # el único cruce por usuario) y va por debajo a la trampa.
    origen = {"E-107": ("SP-101", "producto_2", 70),
              "E-102": ("SP-102", "producto_1", None),
              "E-101": ("SP-103", "producto_1", 60),
              "E-104": ("SP-103", "producto_2", 40)}
    for u, (sp, port, dx) in origen.items():
        n = u.split("-")[1]
        x0, y0 = P(sp, port)
        xs, ys = P(u, "shell_in")
        yv = Y_U[u] + 100
        pts = [] if dx is None else [(x0 + dx, y0), (x0 + dx, yv)]
        wp[f"S-vapor {u}"] = pts + [(xs + 30, yv), (xs + 30, ys)]
        x, y = P(u, "shell_out")
        ye = P(f"ST-{n}", "entrada")[1]
        wp[f"S-condensado {u}"] = [(x - 25, y), (x - 25, ye)]
    # Evaporadores: vapor desde abajo por la izquierda (SP-105), condensado
    # recto a la trampa por la derecha; el concentrado de EV-101 pasa por
    # encima de la trampa y la mirilla de EV-101 hasta EV-102.
    x, y = P("SP-105", "producto_1")
    xs, ys = P("EV-101", "steam_in")
    wp["S-vapor EV-101"] = [(xs - 20, y), (xs - 20, ys)]
    x, y = P("SP-105", "producto_2")
    xs, ys = P("EV-102", "steam_in")
    wp["S-vapor EV-102"] = [(xs - 30, y), (xs - 30, ys)]
    x, y = P("SP-105", "producto_3")
    wp["S-110 ramal PSV-103"] = [(x + 15, y), (x + 15, P("PSV-103", "entrada")[1])]
    x, y = P("EV-101", "producto")
    xa, ya = P("EV-102", "alimentacion")
    wp["S-concentrado intermedio"] = [(xa - 15, y), (xa - 15, ya)]
    # Mirillas de los evaporadores al receptor V-202: la de EV-101 por
    # debajo de la fila y entra por abajo; la de EV-102 sube por la
    # izquierda del receptor.
    x, y = P("FG-EV101", "salida")
    xt, yt = P("V-202", "entrada_4")
    wp["S-mirilla FG-EV101"] = [(x + 20, y), (x + 20, y + 57), (xt, y + 57)]
    x, y = P("FG-EV102", "salida")
    xt, yt = P("V-202", "entrada_3")
    wp["S-mirilla FG-EV102"] = [(xt - 15, y), (xt - 15, yt)]
    for fg, tq, port in (("FG-102", "V-201", "entrada_2"),
                         ("FG-104", "V-202", "entrada_2")):
        x, y = P(fg, "salida")
        xt, yt = P(tq, port)
        wp[f"S-mirilla {fg}"] = [(xt - 40, y), (xt - 40, yt)]
    # Revaporizado: por arriba de todo y por la izquierda, entra al
    # mezclador LP por debajo de PRV-102.
    x, y = P("SP-202", "producto_1")
    xm, ym = P("MX-101", "alimentacion_2")
    wp["S-202 revaporizado al LP"] = [(x + 15, y), (x + 15, -320),
                                      (-100, -320), (-100, ym)]
    x, y = P("SP-202", "producto_2")
    wp["S-203 ramal PSV-201"] = [(x + 30, y), (x + 30, P("PSV-201", "entrada")[1])]
    x, y = P("V-201", "liquido")
    xm, ym = P("MX-201", "alimentacion_1")
    wp["S-204 condensado V-201"] = [(x, y + 43), (xm - 30, y + 43), (xm - 30, ym)]
    x, y = P("P-201", "descarga")
    xm, ym = P("MX-201", "alimentacion_2")
    wp["S-207"] = [(xm - 60, y), (xm - 60, ym)]
    x, y = P("V-202", "liquido")
    wp["S-206"] = [(x, P("P-201", "succion")[1])]
    # Retorno al desaireador: por debajo de todo, entra por la izquierda.
    x, y = P("SP-201", "producto_1")
    xd, yd = P("DA-101", "retorno")
    wp["S-209 retorno al DA"] = [(x + 20, y), (x + 20, 1660), (xd - 50, 1660),
                                 (xd - 50, yd)]
    x, y = P("DA-101", "salida")
    wp["S-214 BFW"] = [(x, P("P-101", "succion")[1])]
    # Agua al desobrecalentador: sube entre el mezclador y el DSH.
    x, y = P("SP-104", "producto_1")
    xw, yw = P("DSH-101", "agua_in")
    wp["S-216 agua al DSH"] = [(605, y), (605, yw - 32), (xw, yw - 32)]
    x, y = P("SP-104", "producto_2")
    xe, ye = P("E-108", "tube_in")
    wp["S-217 alimentación caldera"] = [(x + 20, y), (x + 20, 1320),
                                        (xe + 30, 1320), (xe + 30, ye)]
    x, y = P("E-108", "tube_out")
    xb, yb = P("B-101", "agua_in")
    wp["S-218 BFW precalentada"] = [(x - 30, y), (x - 30, yb)]
    # Todo a coordenadas positivas (el papel del lienzo empieza en 0,0).
    OX, OY = 600, 400
    for b in fs.blocks.values():
        b.x, b.y = b.x + OX, b.y + OY
    for s in fs.streams.values():
        if s.name in wp:
            s.waypoints = [[float(a + OX), float(c + OY)]
                           for a, c in wp.pop(s.name)]
    assert not wp, f"waypoints sin corriente: {sorted(wp)}"
    return fs


def _by_name(fs):
    return {s.name: s for s in fs.streams.values()}


def residuos(fs):
    S = _by_name(fs)

    def m(n):
        return S[n].mass_flow / KGH
    import steam_station as ss
    dsh = next(b for b in fs.blocks.values() if b.name == "DSH-101")
    agua_dsh = ss.dsh_state(dsh, fs)["m_req_kgh"]
    # BFW que entrega el desaireador = agua que pide el desobrecalentador +
    # alimentación de la caldera (no se lee S-216: cerca de la solución el
    # divisor la re-deriva como remanente).
    r_bfw = m("S-214 BFW") - agua_dsh - m("S-217 alimentación caldera")
    r_lp = m("S-109 cabezal LP") - (m("S-vapor E-101") + m("S-vapor E-104")
                                    + m("S-vapor EV-101")
                                    + m("S-vapor EV-102")
                                    + m("S-212 vapor al DA"))
    return [r_bfw, r_lp]


def gas_requerido(fs):
    """kg/h de gases para que el combustible cubra el calor al agua
    (caldera + economizador) y la pérdida por chimenea a la salida del
    economizador, base PCI; pérdidas por carcasa no modeladas."""
    from stream_enthalpy import specific_enthalpy_kJ_kg
    gas_comp, gas_por_kg, _ = flue_gas()
    b = next(x for x in fs.blocks.values() if x.name == "B-101")
    S = _by_name(fs)
    from stream_enthalpy import stream_enthalpy_kW
    q_eco = (stream_enthalpy_kW(S["S-218 BFW precalentada"])
             - stream_enthalpy_kW(S["S-217 alimentación caldera"]))
    h_out = specific_enthalpy_kJ_kg(gas_comp, T_GAS_OUT, "vapor")
    h_25 = specific_enthalpy_kJ_kg(gas_comp, 25.0, "vapor")
    q_agua = float(b.duty) + q_eco                    # kW
    # m_f·PCI = q_agua + m_f·g·(h_out − h_25)
    m_f = q_agua / (LHV_CH4_KJ_KG - gas_por_kg * (h_out - h_25))  # kg/s
    return m_f * gas_por_kg * 3600.0, m_f * 3600.0, q_agua, q_eco


def resolver(x0=(140.3, 35.45), gas0=200.0, verbose=True):
    import numpy as np
    import flowsheet_solver as F

    def run(x, gas):
        fs = build(x[0], x[1], gas)
        res = F.solve(fs)
        return np.array(residuos(fs)), fs, res

    x = np.array(x0, dtype=float)
    gas = gas0
    for vuelta in range(6):
        f, fs, res = run(x, gas)
        J = np.zeros((2, 2))
        for i in range(2):
            d = np.zeros(2)
            d[i] = 0.25
            fi, _, _ = run(x + d, gas)
            J[:, i] = (fi - f) / 0.25
        for _ in range(10):
            if np.max(np.abs(f)) < 1e-9:
                break
            dx = np.linalg.solve(J, -f)
            xn = x + dx
            fn, fs, res = run(xn, gas)
            J += np.outer((fn - f) - J @ dx, dx) / (dx @ dx)
            x, f = xn, fn
        gas_n, m_f, q_agua, q_eco = gas_requerido(fs)
        if verbose:
            print(f"vuelta {vuelta}: F={x[0]:.6f} M={x[1]:.6f} kg/h, "
                  f"gas={gas:.4f}→{gas_n:.4f} kg/h, residuos={f}, "
                  f"{res.overall_status}")
        if abs(gas_n - gas) < 1e-6:
            break
        gas = gas_n
    return x, gas, fs, res


def main(write=True):
    x, gas, fs, res = resolver()
    # Redondeo de los valores declarados (el cierre se verifica después).
    feed, makeup, gas = round(x[0], 6), round(x[1], 6), round(gas, 6)
    fs = build(feed, makeup, gas)
    import flowsheet_solver as F
    res = F.solve(fs)
    print("estado:", res.overall_status, "residuos:", residuos(fs))
    if (res.overall_status == "error" or res.mass_balance_errors
            or res.energy_balance_errors):
        # Los dos residuos no cubren todos los cabezales: si otro bloque no
        # cierra, no se escribe un ejemplo roto.  Un `warning` no lo impide:
        # desde el PR #195 el lazo hereda de leche_gloria el aviso de fase
        # de S-concentrado intermedio (docs/A4_LAZO_LACTEO.md).
        raise SystemExit(f"el lazo no cierra: {res.mass_balance_errors}")
    if write:
        fs2 = layout(build(feed, makeup, gas))   # sin resolver
        with open(OUT, "w", encoding="utf-8", newline="\n") as f:
            json.dump(fs2.to_dict(), f, ensure_ascii=False, indent=1,
                      sort_keys=True)
            f.write("\n")
        print("escrito", OUT)
    return fs, res


if __name__ == "__main__":
    main(write="--check" not in sys.argv)
