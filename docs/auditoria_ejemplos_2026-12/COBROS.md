# Servicios cobrados dos veces, factor 0,40 y electricidad

Parte de la [auditoría unida de los 66 ejemplos](README.md). Estado medido en `main` `f47d5c8`, 2026-12-25.

19 hallazgos: 4 de gravedad alta, 13 media y 2 baja. Salen de 40 hallazgos de los PR #208 y #206.
Las claves como `[F8.1-10]` están en [FUENTES.md](FUENTES.md).

## Cómo reproducir

Desde la raíz del repo, con `QT_QPA_PLATFORM=offscreen`. Cada fragmento se guarda en un archivo y se corre con `PYTHONPATH=. python archivo.py`. Si dice «con el preludio X», antes del fragmento va ese bloque.

**Preludio 6.3** (fragmentos de #206, grupo 3):

```python
import json, copy, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se, equipment_ports as ep
from CoolProp.CoolProp import PropsSI as P
def L(k): return json.load(open(f"data/examples/{k}.json"))
def B(d, n): return next(b for b in d["blocks"].values() if b["name"] == n)
def S(d, n): return next(s for s in d["streams"].values() if s["name"] == n)
def R(d):
    r = se.simulate(copy.deepcopy(d), run_economics=True); e = r["economics"]; o = e["opex_usd_yr"]
    return r, {"ISBL": round(r["costing"]["isbl_usd"]/1e6, 2), "ingresos": round(o["revenue"]/1e6, 2),
               "materias": round(o["crm"]/1e6, 2), "CUT": round(o["cut"]/1e6, 3),
               "VPN": round(e["NPV_usd"]/1e6, 2), "v": e["veredicto"]}   # millones de USD
def bl(r, *n): return {b["name"]: round(b["duty_kW"], 1) for b in r["blocks"] if b["name"] in n}
def st(r, n): return next(s for s in r["streams"] if s["name"] == n)
def ut(r, *n): return [(u[0], u[1], round(u[3]), round(u[4])) for u in r["costing"]["utilities_summary"] if u[0] in n]
def cbm(r, *n): return {e["Tag"]: (e["Size S"], round(e["CBM USD (2024)"])) for e in r["costing"]["equipment"] if e["Tag"] in n}
```

**Preludio 6.4** (fragmentos de #206, grupo 4):

```python
import sys; sys.path.insert(0, '.')
import json, warnings; warnings.filterwarnings('ignore')
import simulate_engine as se
from CoolProp.CoolProp import PropsSI
L = lambda k: json.load(open(f'data/examples/{k}.json', encoding='utf-8'))
R = lambda d: se.simulate(d, run_economics=True)
def ver(o, *nombres):
    for s in o['streams']:
        if s['name'] in nombres:
            print(s['name'], round(s['mass_flow'], 1), 't/año', round(s['temperature_C'], 1), '°C',
                  s['pressure_bar'], 'bar', s['phase'])
def serv(o, *tags):
    for u in o['costing']['utilities_summary']:
        if u[0] in tags: print(u[0], u[1], round(u[3], 1), u[2], round(u[4]), 'USD/año')
```

**Preludio 8.2** (fragmentos de #208, grupo 2):

```python
import sys, json, math, warnings; sys.path.insert(0, "."); warnings.simplefilter("ignore")
import flowsheet_model as fm, flowsheet_solver as fsv, simulate_engine as se
def L(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
T_A = 31536.0  # t/año por kg/s

# NIST WebBook, Shomate (Chase 1998): A..G en el rango que incluye T
S = {"CH4": (-0.703029,108.4773,-42.52157,5.862788,0.678565,-76.84376,158.7163),
     "H2O": (30.09200,6.832514,6.793435,-2.534480,0.082139,-250.8810,223.3967),
     "CO": (25.56759,6.096130,4.054656,-2.671301,0.131021,-118.0089,227.3665),
     "H2lo": (33.066178,-11.363417,11.432816,-2.772874,-0.158558,-9.980797,172.707974),
     "H2": (18.563083,12.257357,-2.859786,0.268238,1.977990,-1.147438,156.288133),
     "CO2": (24.99735,55.18696,-33.69137,7.948387,-0.136638,-403.6075,228.2431),
     "NH3": (19.99563,49.77119,-15.37599,1.921168,0.189174,-53.30667,203.8591),
     "N2": (19.50583,19.88705,-8.598535,1.369784,0.527601,-4.935202,212.3900)}
def G(c, T):
    A,B,C,D,E,F,g = S[c]; t = T/1000
    H = A*t+B*t*t/2+C*t**3/3+D*t**4/4-E/t+F
    s = A*math.log(t)+B*t+C*t*t/2+D*t**3/3-E/(2*t*t)+g
    return H*1000-T*s
def K(nu, T): return math.exp(-sum(n*G(c, T) for c, n in nu.items())/8.314462618/T)
```

**Preludio 8.3** (fragmentos de #208, grupo 3):

```python
import warnings; warnings.filterwarnings("ignore")
import examples_registry as er, simulate_engine as si, flowsheet_solver as fsv
import flowsheet_export as fx, equipment_ports as ep, equipment_costs as ec, stream_enthalpy as se
def L(k):                       # resuelve; devuelve flowsheet, corrientes y bloques por nombre
    fs = er.load_example(k); fsv.solve(fs)
    return fs, {s.name: s for s in fs.streams.values()}, {b.name: b for b in fs.blocks.values()}
def U(fs):                      # servicios cobrados: nombre -> (servicio, consumo/año, USD/año sin HI)
    return {x[0]: (x[1], round(x[3], 1), round(x[4])) for x in fx.compute_utilities_from_duties(fs)[1]}
def ECO(k, f=None):             # economía, con un cambio opcional: f(dict, bloques, corrientes)
    d = er.load_example(k).to_dict()
    if f: f(d, {b["name"]: b for b in d["blocks"].values()}, {s["name"]: s for s in d["streams"].values()})
    r = si.simulate(d, run_economics=True); e = r["economics"]
    return dict(ISBL=round(r["summary"]["ISBL"]/1e6, 2), NPV=round(e["NPV_usd"]/1e6, 2),
                **{a: round(v/1e6, 3) for a, v in e["opex_usd_yr"].items()})
```

**Preludio 8.4** (fragmentos de #208, grupo 4):

```python
import examples_registry as er, flowsheet_solver as fsv, stream_enthalpy as se, simulate_engine as sim
def R(k):
    fs=er.load_example(k); r=fsv.solve(fs)
    return fs,r,{b.name:b for b in fs.blocks.values()},{s.name:s for s in fs.streams.values()}
def H(fs,b):
    h=se.stream_enthalpy_kW
    return sum(h(s) for s in fs.streams.values() if s.src==b.id)-sum(h(s) for s in fs.streams.values() if s.dst==b.id)
def E(k): return sim.simulate(er.load_example(k).to_dict(),run_economics=True)
def U(k): return {u['name']:round(u['flowrate'],1) for u in E(k)['costing']['utilities']}
```

## Hallazgos

### COB-01 · El factor de integración térmica 0,40 perdona el 60 % de la energía también donde no hay calor que integrar o donde ese calor ya se vende
- **Gravedad:** alta (#208 G2-05 alta; #208 G2-10 media; #206 G1-09 media; #206 G2-05 alta; #206 G5-16 media; #206 G6-10 media)
- **Estado en main:** cambió. El defecto sigue igual; en `reformer_whb` las cifras son otras porque el PR #197, ya integrado, corrigió su condensador.
- **PR abierto:** #230 cambia la cifra que decide el veredicto: con su flujo de caja `reformer_whb` da −5,69 M USD con el factor en 0,40 y −71,79 con 1,0, INVIABLE en los dos casos; el doble descuento sigue. #232 cambia la cifra: `bypass`, `feed_effluent` y `hen` pasan de vapor a gas (CUT de `bypass`, 54 791 USD/año), `ethylene_crk` cobra 46,3 t/año de gas y `cement` 20,0; conserva el factor y le pregunta a Karma si debe aplicarse al combustible. #223, #224 y #226 cambian un poco los duties de `distillation`, `ethylene_crk`, `smr_eq`, `ethane_pfr` y `cement`. Ninguno lo corrige.
- **Ejemplos:** `reformer_whb`, `smr_eq`, `ethane_pfr`, `ethylene_crk`, `glass`, `cement`, `feed_effluent`, `hen`, `bypass`, `hydraulic`, `distillation`
- **Dónde:** `flowsheet_export.compute_utilities_from_duties` multiplica por 0,40 todo servicio de calor y de frío, incluido el gas de los hornos. El valor está en `econ_defaults.HEAT_INTEGRATION`. La generación de vapor queda fuera del factor y se acredita al 100 %.
- **Actual y esperado:**

  | Ejemplo | Qué se cobra hoy | Por qué el factor no corresponde | Qué debería cobrarse |
  |---|---|---|---|
  | `reformer_whb` | Gas para 14 702 kW útiles en H-201 | H-201 entrega 36 754 kW (36 872 kW con CoolProp) y no recibe calor de ninguna corriente. El calor recuperado en E-201 ya se vende entero: 17,6 M USD/año de vapor HP | Gas para 36 754 kW: 27 273 t/año |
  | `smr_eq` | 130,6 t/año de gas, 176 kW útiles; servicios −31 016 USD/año | F-101 y R-101 piden 440 kW. El syngas de 827 a 200 °C, única corriente capaz de cubrir el resto, ya se vende como vapor MP (99 995 USD/año) | 326,5 t/año; servicios +41 904 USD/año |
  | `ethane_pfr` | 46,3 t/año de gas | Todo el calor de E-101 y E-102 ya se exporta como vapor | 115,8 t/año |
  | `ethylene_crk` | 38,1 t/año de gas | El factor borra 95,8 kW. E-102 exporta 62,7 kW como vapor MP (crédito de 20 985 USD/año) y solo quedan 32,8 kW, todos bajo 200 °C, que no sirven para F-101 ni R-101 (700–827 °C) | 95,3 t/año: faltan 17 158 USD/año |
  | `glass` | 37,1 t/año de gas | Se descuentan 75,0 kW. El único calor cedido son 42,5 kW en E-101, ya acreditados como vapor MP; el CO₂ caliente suma 6,7 kW | 92,7 t/año |
  | `cement` | 26,9 t/año de gas | Se descuentan 54,5 kW. E-101 y E-101T ceden 13,8 kW y el CO₂ hasta 25 °C daría 13,4 kW | 67,4 t/año |
  | `feed_effluent`, `hen` | Vapor HP para 154 y 139 kW útiles en F-101 | El diagrama ya dibuja la recuperación; F-101 es el calor que falta después de ella | 386 y 347 kW (379 y 349 kW con CoolProp) |
  | `bypass` | 40 % de los 603,1 kW de F-101; CUT 77 843 USD/año | No hay corriente que enfriar, salvo 0,6 kW de redondeo | Factor 1,0: CUT 193 029 USD/año |
  | `hydraulic` | 59,0 t/año de vapor LP | Un solo calentador (9,27 kW) y ninguna corriente caliente | 147,5 t/año |
  | `distillation` | 40 % de 222,1 kW; CUT 33 811 USD/año | El rehervidor (187,7 kW a 109,5 °C) no puede recibir calor de fuentes a 109,5 °C o menos | Al menos el 85 % del calor es externo: CUT de 71 426 USD/año con 0,845 y 84 528 con 1,0 |

- **Fuente:** primera y segunda ley sobre las corrientes de cada ejemplo, con la carga de los hornos comprobada con CoolProp. El 0,40 es un supuesto declarado («planta moderna con Pinch razonable»), sin fuente.
- **Efecto:** en `reformer_whb` el veredicto depende del factor: NPV de +18,84 M USD (VIABLE) con 0,40 y de −36,74 M USD (INVIABLE) con 1,0. Antes, en `eda2553`, eran +31,35 y −0,16. Basta con pagar todo el gas, sin tocar el descuento del agua de enfriamiento, para que sea INVIABLE (−7,13 M USD). Al volver a correr los 66 ejemplos con 0,40 y con 1,0, es el único que cambia de veredicto.
- **Nota:** lo erróneo no es que exista un supuesto configurable, sino aplicarlo sin comprobar si hay calor disponible, y además del crédito por el mismo calor exportado. En `glass`, `cement`, `ethane_pfr` y `ethylene_crk` este descuento se compensa en parte con el combustible duplicado de COB-05: conviene corregir los dos a la vez. La caldera de `lazo_vapor_lacteo` también paga solo el 40 % de su gas (COB-14). Que los hornos de `bypass`, `feed_effluent` y `hen` paguen vapor en vez de gas es otro defecto, que ya trata el PR #232.
- **Difieren:** en el valor esperado de `bypass` y `distillation` los originales usan 1,0, pero para `distillation` el propio texto habla de «al menos el 85 %»; por eso se dan las dos cifras. #208 y #206 también declaran en otros grupos que el factor es una convención y no un error; ver la sección final.

Reproducción de #208 G2-05, con el preludio 8.2:

```python
import econ_defaults as ed
fs, B, s = L("reformer_whb"); u = [x for x in se._costing(fs)["utilities"] if "Fuel" in x["name"]][0]
print("calor de H-201 [kW]", B["H-201"].duty, "| util del gas pagado (LHV 50 GJ/t, eta 0,85) [kW]", u["flowrate"]*50e6*.85/8760/3600)
import CoolProp.CoolProp as CP
h = lambda f, T, p: CP.PropsSI("H", "T", T+273.15, "P", p*1e5, f)/1e3
print("H-201 con CoolProp [kW]", 9e5/T_A*(.25*(h("Methane",850,6.8)-h("Methane",380,6.8))+.75*(h("Water",850,18.2)-h("Water",380,18.2))))
for f in (0.4, 1.0):
    ed.set_heat_integration_factor(f); fs, B, s = L("reformer_whb"); e = se._economics(fs, None); print("factor", f, "CUT", round(e["opex_usd_yr"]["cut"]), "NPV", round(e["NPV_usd"]), e["veredicto"])
```

Salida en `main` `f47d5c8`:

```text
calor de H-201 [kW] 36754.25413955991 | util del gas pagado (LHV 50 GJ/t, eta 0,85) [kW] 14701.701655823965
H-201 con CoolProp [kW] 36871.90494127932
factor 0.4 CUT -11289567 NPV 18841243 VIABLE
factor 1.0 CUT -1870304 NPV -36739232 INVIABLE
```

Reproducción de #208 G2-10, con el preludio 8.2:

```python
for k in ("feed_effluent", "hen"):
    fs, B, s = L(k); u = se._costing(fs)["utilities"][-1]
    print(k, u["name"], round(u["flowrate"]), "t/a =>", round(u["flowrate"]*1710.79*.95/8760/3.6), "kW utiles | F-101 pide", round(B["F-101"].duty,1), "kW")
```

Salida en `main` `f47d5c8`:

```text
feed_effluent Steam HP (40 barg) (PFD-util, HI×0.40) 2994 t/a => 154 kW utiles | F-101 pide 385.7 kW
hen Steam HP (40 barg) (PFD-util, HI×0.40) 2696 t/a => 139 kW utiles | F-101 pide 347.4 kW
```

Reproducción de #206 G1-09:

```python
import examples_registry as r, flowsheet_solver as f
def caso(k):
    fs=r.load_example(k); f.solve(fs)
    return {s.name:s for s in fs.streams.values()},{b.name:b for b in fs.blocks.values()},fs
import json, econ_defaults as ed, flowsheet_export as x, simulate_engine as se
for k in ('bypass','distillation'):
    s,b,fs=caso(k)
    print(k,'calienta:',[(n,round(o.duty,1)) for n,o in b.items() if o.duty>2 and 'Pump' not in o.eq_type],'enfria:',[(n,round(o.duty,1)) for n,o in b.items() if o.duty<-2])
    for h in (0.4,1.0):
        ed.set_heat_integration_factor(h)
        e=se.simulate(json.load(open(f'data/examples/{k}.json')),run_economics=True)['economics']
        print('  factor',h,'CUT = %.0f USD/a' % e['opex_usd_yr']['cut'],'NPV = %.2f M' % (e['NPV_usd']/1e6))
```

Salida en `main` `f47d5c8`:

```text
bypass calienta: [('F-101', 603.1)] enfria: []
  factor 0.4 CUT = 77843 USD/a NPV = -8.75 M
  factor 1.0 CUT = 193029 USD/a NPV = -9.62 M
distillation calienta: [('E-101', 34.4), ('T-101', 187.7)] enfria: [('E-102', -73.2), ('E-103', -19.1)]
  factor 0.4 CUT = 33811 USD/a NPV = 3.46 M
  factor 1.0 CUT = 84528 USD/a NPV = 3.22 M
```

Reproducción de #206 G2-05:

```python
import json, flowsheet_model as fm, flowsheet_solver as fsv
def run(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
import flowsheet_export as fe
for k in ("hydraulic", "smr_eq", "ethane_pfr"):
    fs, B, S = run(k); rows, summ = fe.compute_utilities_from_duties(fs)
    for r in rows:
        if "HI" in r["name"]: print(k, r["name"], f"cobrado {r['flowrate']:.1f} t/a, sin factor {r['flowrate']/0.4:.1f}")
    if k == "smr_eq":
        g = next(r["flowrate"] for r in rows if "Fuel" in r["name"])
        print(f"  gas comprado = {g*50e6*.85/31.536e6:.0f} kW utiles; demanda F-101 + R-101 = {B['F-101'].duty+B['R-101'].duty:.0f} kW")
        c = sum(r["flowrate"]*r["price_usd_per_unit"] for r in rows)
        print(f"  servicios {c:.0f} USD/a; sin factor {sum(r['flowrate']*r['price_usd_per_unit']/(0.4 if 'HI' in r['name'] else 1) for r in rows):.0f}")
```

Salida en `main` `f47d5c8`:

```text
hydraulic Steam LP (5 barg) (PFD-util, HI×0.40) cobrado 59.0 t/a, sin factor 147.5
smr_eq Cooling water (PFD-util, HI×0.40) cobrado 31444.1 t/a, sin factor 78610.2
smr_eq Fuel gas (natural) (PFD-util, HI×0.40) cobrado 130.6 t/a, sin factor 326.5
  gas comprado = 176 kW utiles; demanda F-101 + R-101 = 440 kW
  servicios -31016 USD/a; sin factor 41904
ethane_pfr Fuel gas (natural) (PFD-util, HI×0.40) cobrado 46.3 t/a, sin factor 115.8
ethane_pfr Cooling water (PFD-util, HI×0.40) cobrado 4360.3 t/a, sin factor 10900.8
```

Reproducción de #206 G5-16:

```python
import examples_registry as er, flowsheet_solver as fz, flowsheet_export as fx
fs=er.load_example('ethylene_crk'); fz.solve(fs); r,s=fx.compute_utilities_from_duties(fs)
B={b.name:b for b in fs.blocks.values()}; u={x[0]:x for x in s}
hot=sum(B[n].duty for n in ('E-101','F-101','R-101','T-101')); exp=-B['E-102'].duty
cold=-B['E-102T'].duty-B['E-103'].duty+B['K-101']._q_intercool_kW
print('demanda caliente %.1f kW; HI 0.40 borra %.1f; exportado %.1f; queda %.1f kW'%(hot,.6*hot,exp,cold))
f=u['F-101'][3]+u['R-101'][3]; print('fuel gas requerido %.1f t/a, cobrado %.1f, diferencia %.0f USD/a'%(f,.4*f,.6*f*300))
```

Salida en `main` `f47d5c8`:

```text
demanda caliente 159.7 kW; HI 0.40 borra 95.8; exportado 62.7; queda 32.8 kW
fuel gas requerido 95.3 t/a, cobrado 38.1, diferencia 17158 USD/a
```

Reproducción de #206 G6-10:

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
from CoolProp.CoolProp import PropsSI as P
for k, g in (("glass", "S-CO2"), ("cement", "S-CO2-emit")):
    r = R(k); x = next(s for s in r["streams"] if s["name"] == g)
    q = x["mass_flow"]*1e3/31536e3*(P("H", "T", x["temperature_C"]+273.15, "P", 101325, "CO2") - P("H", "T", 298.15, "P", 101325, "CO2"))/1e3
    f = sum(b["duty_kW"] for b in r["blocks"] if b["duty_kW"] > 0)
    c = -sum(b["duty_kW"] for b in r["blocks"] if b["duty_kW"] < 0 and b["name"].startswith("E-"))
    print(k, "| calor de horno kW:", round(f, 1), "| descontado (60 %):", round(0.6*f, 1), "| cedido en E-*:", round(c, 1), "| CO2 hasta 25 °C:", round(q, 1))
    print("  ", [(x["name"], round(x["flowrate"], 1)) for x in r["costing"]["utilities"]])
```

Salida en `main` `f47d5c8`:

```text
glass | calor de horno kW: 124.9 | descontado (60 %): 75.0 | cedido en E-*: 42.5 | CO2 hasta 25 °C: 6.7
   [('Fuel gas (natural) (PFD-util, HI×0.40)', 37.1), ('Steam MP (BFW→export) — exportado (revenue)', 568.5)]
cement | calor de horno kW: 90.8 | descontado (60 %): 54.5 | cedido en E-*: 13.8 | CO2 hasta 25 °C: 13.4
   [('Fuel gas (natural) (PFD-util, HI×0.40)', 26.9), ('Steam MP (BFW→export) — exportado (revenue)', 157.1), ('Cooling water (PFD-util, HI×0.40)', 420.8)]
```

Barrido propio de los 66 ejemplos (tarda cerca de un minuto). Imprime los que cambian de veredicto y los de la tabla que no tenían NPV:

```python
import json, glob, os, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se, econ_defaults as ed
for f in sorted(glob.glob("data/examples/[a-z]*.json")):
    k = os.path.basename(f)[:-5]; o = {}
    if k == "manifest": continue
    for h in (0.4, 1.0):
        ed.set_heat_integration_factor(h); e = se.simulate(json.load(open(f)), run_economics=True)["economics"]
        o[h] = (round(e["opex_usd_yr"]["cut"]), round(e["NPV_usd"]/1e6, 2), e["veredicto"])
    if o[0.4][2] != o[1.0][2] or k in ("smr_eq", "ethane_pfr", "ethylene_crk", "glass", "cement", "feed_effluent", "hen", "hydraulic"): print(k, o[0.4], "->", o[1.0])
ed.set_heat_integration_factor(0.845); e = se.simulate(json.load(open("data/examples/distillation.json")), run_economics=True)["economics"]
print("distillation a 0,845:", round(e["opex_usd_yr"]["cut"]), round(e["NPV_usd"]/1e6, 2))
```

```text
cement (23483, -11.31, 'INVIABLE') -> (35798, -11.4, 'INVIABLE')
ethane_pfr (27040, -17.68, 'INVIABLE') -> (49840, -17.85, 'INVIABLE')
ethylene_crk (53145, -17.36, 'INVIABLE') -> (82448, -17.58, 'INVIABLE')
feed_effluent (87891, -62.7, 'INVIABLE') -> (213632, -63.65, 'INVIABLE')
glass (29312, -12.51, 'INVIABLE') -> (45999, -12.64, 'INVIABLE')
hen (85156, -80.5, 'INVIABLE') -> (198408, -81.35, 'INVIABLE')
hydraulic (1246, -5.6, 'INVIABLE') -> (3016, -5.61, 'INVIABLE')
reformer_whb (-11289567, 18.84, 'VIABLE') -> (-1870304, -36.74, 'INVIABLE')
smr_eq (-31016, -24.44, 'INVIABLE') -> (41904, -25.0, 'INVIABLE')
distillation a 0,845: 71426 3.28
```

El mismo ejemplo pagando todo el gas y dejando el agua de enfriamiento con el descuento:

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se, equipment_ports as ep
for m in (1, 2.5):   # 2,5 = 1/0,40: paga todo el gas y deja el agua con descuento
    ep.UTILITIES["fuel_gas"]["price"] = 300*m
    e = se.simulate(json.load(open("data/examples/reformer_whb.json")), run_economics=True)["economics"]; print("gas al", f"{40*m:.0f} %", "| CUT", round(e["opex_usd_yr"]["cut"]), "| NPV", round(e["NPV_usd"]/1e6, 2), e["veredicto"])
```

```text
gas al 40 % | CUT -11289567 | NPV 18.84 VIABLE
gas al 100 % | CUT -6380513 | NPV -7.13 INVIABLE
```

### COB-02 · `talara` paga 4,4 Mt/año de vapor para procesar 0,5 Mt/año de crudo
- **Gravedad:** alta (#208 G3-03 alta; #206 G3-02 alta)
- **Estado en main:** cambió. El defecto sigue igual. Cambian un poco los totales: CUT 67,634 M USD/año (antes 67,602) y NPV sin la fila −273,1 M USD (antes −274,8).
- **PR abierto:** #234 mismo tema, no cambia el caso: conserva la fila y solo agrega un aviso informativo de posible doble cobro. #232 cambia la cifra (CUT 65,97 M USD/año, porque sus hornos pasan de vapor a gas). #230 (NPV sin la fila, −353,1 M USD), #192, #205 y #226 mueven los totales sin tocar la fila. #220 también: ISBL 99,4 M USD y NPV sin la fila −376,5.
- **Ejemplos:** `talara`
- **Dónde:** `opex_extras`, fila «Vapor proceso (cogen 606 t/h)».
- **Actual:** 4 400 000 t/año × 15 USD/t = 66,0 M USD/año, el 98 % del CUT. Son 8,8 t de vapor por tonelada de crudo, unos 2,26 millones de Btu/bbl. Además se suma al calor que el modelo ya cobra por separado para sus equipos (30,1 MW).
- **Esperado:** una cantidad acorde con 500 000 t/año de crudo. Con el consumo medio de vapor de las refinerías de EE. UU. en 2010 (748 TBtu para 5 540 millones de bbl, 0,14 millones de Btu/bbl) serían unas 0,26 Mt/año: la fila carga unas 17 veces más. También supera unas 4 veces toda la energía en planta de una refinería media (3 176 TBtu, 0,57 millones de Btu/bbl). El calor que piden los equipos del modelo equivale a unas 0,45 Mt/año de vapor a 6 bar.
- **Fuente:** DOE, *Bandwidth Study on Energy Use and Potential Energy Saving Opportunities in U.S. Petroleum Refining* (2015), <https://www.energy.gov/sites/default/files/2015/08/f26/petroleum_refining_bandwidth_report.pdf>, abierto: tabla 2-3 (p. 11 impresa, 25 del PDF), texto de la figura 2-4 (p. 16 impresa, 30 del PDF) y tabla 4-2 (p. 22 impresa, 36 del PDF). Balance propio con IF97 y CoolProp. Supuestos de los originales: 7,33 bbl/t de crudo y 42 MJ/kg de poder calorífico.
- **Efecto:** sin la fila el NPV sube de −719,2 a −273,1 M USD; con 0,26 Mt/año sería de −299,4 M USD. En los tres casos `talara` sigue INVIABLE.
- **Nota:** el nombre tampoco cuadra con la cantidad: 4,4 Mt/año son 502 t/h, y 606 t/h serían 5,31 Mt/año. Solo el calor latente a 6 bar (291 MW) equivale al 44 % del poder calorífico del crudo (666 MW). Parece el consumo de una planta real dejado en una base unas 9 veces menor. `AUDITORIA_TALARA.md` §C.1 atribuye los 66 M USD a hornos y rehervidores («la refinería es energía»); en realidad salen de esta fila fija.
- **Difieren:** #208 mide el latente a 6 bar (291 MW) y #206 a 12 bar (277 MW). Es una diferencia de presión supuesta, del 5 %, y no altera la conclusión.

Reproducción de #208 G3-03, con el preludio 8.3:

```python
fs, s, b = L("talara"); print([(x["name"], x["flowrate"]*x["price_usd_per_unit"]) for x in fs.opex_extras if x["stream"]=="Utilities"])
print("t/h", 4.4e6/8760, "kW que piden los equipos", sum(x.duty for x in b.values() if x.duty > 0 and not ep.is_electrical_equipment(x.eq_type)))
from iapws import IAPWS97 as I
print("MW latentes", 4.4e9/8760/3600*(I(P=.6013, x=1).h - I(P=.6013, x=0).h)/1e3, "MW crudo", 5e8/8760/3600*42)
print(ECO("talara", lambda d, B, S: d.update(opex_extras=[x for x in d["opex_extras"] if "Vapor" not in x["name"]])))
```

Salida en `main` `f47d5c8`:

```text
[('Energía eléctrica (cogen + red)', 57600.0), ('Vapor proceso (cogen 606 t/h)', 66000000.0)]
t/h 502.283105022831 kW que piden los equipos 30087.019513072828
MW latentes 290.95645341361666 MW crudo 665.9056316590563
{'ISBL': 50.01, 'NPV': -273.08, 'revenue': 235.427, 'crm': 236.004, 'cut': 1.634, 'cwt': 0.0, 'col': 0.525}
```

Reproducción de #206 G3-02, con el preludio 6.3:

```python
d = L("talara"); r, x = R(d)
v = next(e for e in d["opex_extras"] if "Vapor" in e["name"]); print(v["name"], v["flowrate"], "t/a", v["price_usd_per_unit"], "USD/t")
print("costo M USD/a", v["flowrate"]*v["price_usd_per_unit"]/1e6, " CUT", x["CUT"], " t/t crudo", v["flowrate"]/5e5)
lat = (P("H","P",12.013e5,"Q",1,"Water") - P("H","P",12.013e5,"Q",0,"Water"))      # J/kg
btu = v["flowrate"]*1e3*lat/1055.06/(5e5*7.33)
print("Btu/bbl de vapor", round(btu), " DOE vapor", round(748e12/5540e6), " DOE total", round(3176e12/5540e6), " razon", round(btu/(748e12/5540e6), 1))
d["opex_extras"].remove(v); print("sin esa fila", R(d)[1])
```

Salida en `main` `f47d5c8`:

```text
Vapor proceso (cogen 606 t/h) 4400000.0 t/a 15.0 USD/t
costo M USD/a 66.0  CUT 67.634  t/t crudo 8.8
Btu/bbl de vapor 2258983  DOE vapor 135018  DOE total 573285  razon 16.7
sin esa fila {'ISBL': 50.01, 'ingresos': 235.43, 'materias': 236.0, 'CUT': 1.634, 'VPN': -273.08, 'v': 'INVIABLE'}
```

Comprobación propia de los dos esperados y de las dos presiones:

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
from CoolProp.CoolProp import PropsSI as P
def R(t):
    d = json.load(open("data/examples/talara.json"))
    for x in d["opex_extras"]:
        if "Vapor" in x["name"]: x["flowrate"] = t
    return se.simulate(d, run_economics=True)
for t in (4.4e6, 0.26e6, 0):
    e = R(t)["economics"]; print(f"{t/1e6} Mt/a: CUT {e['opex_usd_yr']['cut']/1e6:.2f} M, NPV {e['NPV_usd']/1e6:.1f} M")
for p in (6.013, 12.013):
    h = P("H", "P", p*1e5, "Q", 1, "Water") - P("H", "P", p*1e5, "Q", 0, "Water"); print(p, "bar: 4,4 Mt/a =", round(4.4e9*h/31536e3/1e6), "MW; 30 087 kW =", round(30087e3*31536/h), "t/a")
```

```text
4.4 Mt/a: CUT 67.63 M, NPV -719.2 M
0.26 Mt/a: CUT 5.53 M, NPV -299.4 M
0.0 Mt/a: CUT 1.63 M, NPV -273.1 M
6.013 bar: 4,4 Mt/a = 291 MW; 30 087 kW = 454964 t/a
12.013 bar: 4,4 Mt/a = 277 MW; 30 087 kW = 477941 t/a
```

### COB-03 · `desal` paga 440 veces el vapor que pide su propio balance, y lo paga dos veces
- **Gravedad:** alta (#208 G6-03 alta; #206 G6-01 alta)
- **Estado en main:** vigente
- **PR abierto:** #234 mismo tema, no cambia el caso: conserva la fila y solo agrega un aviso informativo. #230 cambia la cifra (NPV −76,4 M USD con la fila y −31,1 sin ella).
- **Ejemplos:** `desal`
- **Dónde:** `opex_extras`, fila «Vapor proceso (calderas + economía multi-efecto)».
- **Actual:** 400 000 t/año a 15 USD/t = 6,0 M USD/año para 700 t/año de destilado: 571 t de vapor por tonelada de agua. Es el 99,7 % del CUT (6 016 874 USD/año).
- **Esperado:** como máximo unas 909 t/año de vapor LP, lo que el simulador calcula para los 57,2 kW de precalentar y evaporar sin ninguna economía entre efectos; con varios efectos, menos. Y una sola partida: el servicio automático ya cobra ese vapor (al 40 % por el factor de COB-01, 7 274 USD/año).
- **Fuente:** balance de energía del ejemplo (duty entre calor latente); contradicción interna.
- **Efecto:** sin la fila, el NPV pasa de −64,3 a −19,0 M USD. Sigue INVIABLE, pero por otras causas.
- **Nota:** `ANALISIS_GRUPO6` explica el «cut = 6 M» diciendo que «la desalinización es intensiva en energía». Es un error de escala del dato. La electricidad del mismo ejemplo está en COB-11.

Reproducción de #208 G6-03:

```python
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/desal.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
q=sum(b['duty_kW'] for b in r['blocks']);w=S['S-dist1']['mass_flow']+S['S-dist2']['mass_flow']+S['S-dist3']['mass_flow']
lp=sum(u[3] for u in r['costing']['utilities_summary'])
print(q,'kW',lp,'t/a LP',400000/lp,400000/w,120000/w,r['economics']['opex_usd_yr']['cut'],r['economics']['NPV_usd'])
```

Salida en `main` `f47d5c8`:

```text
57.15219102163436 kW 909.1937352805653 t/a LP 439.9502377527549 571.4285714285714 171.42857142857142 6016873.549882244 -64330706.9148695
```

Reproducción de #206 G6-01:

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
r = R("desal")
auto = sum(u[3] for u in r["costing"]["utilities_summary"])
d = json.load(open("data/examples/desal.json"))["opex_extras"][0]
print("extra t/año:", d["flowrate"], "| calculado t/año:", round(auto, 1), "| razón:", round(d["flowrate"]/auto))
print("extra USD/año:", d["flowrate"]*d["price_usd_per_unit"], "| CUT:", round(r["economics"]["opex_usd_yr"]["cut"]))
d2 = json.load(open("data/examples/desal.json")); d2["opex_extras"].pop(0)
print("VAN MUSD con y sin el extra:", round(r["economics"]["NPV_usd"]/1e6, 1), round(se.simulate(d2, run_economics=True)["economics"]["NPV_usd"]/1e6, 1))
```

Salida en `main` `f47d5c8`:

```text
extra t/año: 400000.0 | calculado t/año: 909.2 | razón: 440
extra USD/año: 6000000.0 | CUT: 6016874
VAN MUSD con y sin el extra: -64.3 -19.0
```

### COB-04 · La pérdida del motor se descuenta dos veces en compresores, ventiladores y turbinas
- **Gravedad:** alta (#208 G6-01 alta; #208 G3-20 baja; #206 G6-15 media). Se deja en alta porque en `axial_compressor` la electricidad es el costo dominante y el NPV cambia un 10 %; en los demás ejemplos el efecto es menor.
- **Estado en main:** vigente
- **PR abierto:** #227 cambia la cifra: al declarar el argón en `axial_compressor` el duty baja a 3 477,8 kW, y sobran 430 097 USD/año en vez de 431 573. Ninguno lo corrige.
- **Ejemplos:** `axial_compressor`, `steam_turbine`, `air_sep`, `blower` y los otros 21 ejemplos con máquinas de gas o turbinas que cobran o acreditan electricidad (lista en la última salida).
- **Dónde:** filas «Electricity» y «Electricity (generada/exportada)»; `equipment_ports.UTILITIES` (`efficiency` 0,85 y 0,92) y `equipment_ports.utility_consumption`.
- **Actual:** el `duty` de estas máquinas ya incluye un rendimiento de 0,95 (`compressor_thermo.py`) y `utility_consumption` lo divide otra vez por 0,85, igual para cualquier tamaño. En las turbinas se multiplica por 0,95 y luego por 0,92.
  - `axial_compressor`: duty de 3 489,7 kW, 35 964 439 kWh/año y 2 877 155 USD/año.
  - `steam_turbine`: 636,4 kW, 5 128 575 kWh/año acreditados.
  - `blower` FN-101: 65,9 kW al gas, 69,4 kW de duty y 81,7 kW cobrados.
- **Esperado:** aplicar una sola vez la pérdida eléctrica. Según la convención escrita del solver (el duty ya es eléctrico), `axial_compressor` consume 30 569 773 kWh/año, 431 573 USD/año menos (−15 %), y `steam_turbine` entrega 5 574 538 kWh/año, 35 677 USD/año más de ingreso.
- **Fuente:** contradicción interna. `flowsheet_solver.py` dice de la máquina de gas «Duty is electrical work» y `compressor_thermo.py` dice «Positive W_act is electricity consumed»; `utility_consumption` supone que el duty es «potencia al eje». Contraste externo del rendimiento: motores de media tensión de 1 000 a 9 000 hp, 95,8–96,9 % [F8.6-1, F8.6-2] (leído en resultados de búsqueda); motores de 450–500 hp a 1 800 y 3 600 rpm, 95,4–95,8 %, en DOE, *Premium Efficiency Motor Selection and Application Guide*, p. 26 del PDF, tabla 2-1, <https://www.energy.gov/sites/prod/files/2014/04/f15/amo_motors_handbook_web.pdf> (abierto). La tabla del DOE termina en 500 hp: llevarla a 3,5 MW es una extrapolación.
- **Efecto:** con el duty tomado como eléctrico, el NPV de `axial_compressor` pasa de −33,59 a −30,33 M USD y el de `steam_turbine` de −5,82 a −5,55; ninguno cambia de veredicto. En dinero siguen `industrial` (330 552 USD/año) y `gas_expander` (182 624).
- **Nota:** las bombas de proceso no llevan el 0,95 (P-101 de `letdown`: 6,07 kW cobrados como 7,14), así que en ellas el 0,85 se aplica una sola vez y las dos familias usan criterios distintos. `A2_IF97_SOLVER.md` advierte que los rendimientos de los servicios térmicos no tienen fuente; no menciona el eléctrico.
- **Difieren:** los originales dan tres valores esperados para la misma doble cuenta. En `axial_compressor` son 30,57 GWh/año (#208 G6-01, el duty ya es eléctrico), 32,04 GWh/año (#206 G6-15, el 0,95 es solo mecánico y falta un motor de 95,4 %; 313 652 USD/año menos, −11 %) y 34,17 GWh/año (#208 G3-20, quitar el 0,95 y dejar el 0,85; −5 %). Con el código tal como está escrito se sostiene el primero. El segundo sería el correcto solo si se redefine el duty como potencia al eje. El tercero no basta: conserva un 0,85 que ninguna fuente respalda para motores de este tamaño.

Reproducción de #208 G6-01:

```python
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/axial_compressor.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
d=B['K-101']['duty_kW'];u=r['costing']['utilities'][0]
print(d,u['flowrate'],d*8760,u['flowrate']*.08-d*8760*.08)
r=se.simulate(json.load(open('data/examples/steam_turbine.json')),run_economics=True)
d=-r['blocks'][0]['duty_kW'];u=r['costing']['utilities'][0];print(d,u['flowrate'],d*8760,(d*8760-u['flowrate'])*.08)
```

Salida en `main` `f47d5c8`:

```text
3489.700140295368 35964439.09292638 30569773.22898742 431573.2691151169
636.3628107833276 5128575.164664994 5574538.22246195 35677.04462375648
```

Reproducción de #208 G3-20, con el preludio 8.3:

```python
fs, s, b = L("blower"); print(b["FN-101"].duty, b["FN-101"].duty*.95, U(fs)["FN-101"][1]/8760)
fs, s, b = L("letdown"); print(b["P-101"].duty, b["P-101"].S, U(fs)["P-101"][1]/8760)
```

Salida en `main` `f47d5c8`:

```text
69.41965667934035 65.94867384537334 81.67018264840183
6.070478191234011 6.389977043404224 7.141735159817351
```

Reproducción de #206 G6-15:

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
r = R("axial_compressor"); u = r["costing"]["utilities_summary"][0]
kw = r["blocks"][0]["duty_kW"]; n = kw*8760/0.954
print("kW:", round(kw, 1), "| actual kWh:", round(u[3]), "| con 95,4 %:", round(n), "| ahorro USD/año:", round((u[3]-n)*0.08))
```

Salida en `main` `f47d5c8`:

```text
kW: 3489.7 | actual kWh: 35964439 | con 95,4 %: 32043787 | ahorro USD/año: 313652
```

Alcance en todos los ejemplos y comparación de los tres valores:

```python
import json, glob, os, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se, equipment_ports as ep
def npv(k): return round(se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)["economics"]["NPV_usd"]/1e6, 2)
n = []
for f in sorted(glob.glob("data/examples/[a-z]*.json")):
    d = json.load(open(f)); k = os.path.basename(f)[:-5]
    if k == "manifest": continue
    r = se.simulate(d); T = {b["name"]: b["eq_type"] for b in d["blocks"].values()}
    x = sum(abs(u[4])*(.15 if u[1] == "electricity" else .08/.92) for u in r["costing"]["utilities_summary"]
            if u[1].startswith("electricity") and any(w in T.get(u[0], "") for w in ("Compressor", "Turbine", "Fan")))
    if x: n.append((k, round(x)))
print(len(n), "ejemplos, USD/a de diferencia:", sorted(n, key=lambda t: -t[1]))
kw = 3489.7; print("axial kWh/a: hoy %.0f | duty electrico %.0f | motor 95,4 %% %.0f | solo quitar el 0,95 %.0f" % tuple(kw*8760*a for a in (1/.85, 1, 1/.954, .95/.85)))
for k in ("axial_compressor", "steam_turbine"):
    a = npv(k); u = ep.UTILITIES; v = u["electricity"]["efficiency"], u["electricity_generated"]["efficiency"]
    u["electricity"]["efficiency"] = u["electricity_generated"]["efficiency"] = 1.0; print(k, "NPV hoy", a, "| duty electrico", npv(k))
    u["electricity"]["efficiency"], u["electricity_generated"]["efficiency"] = v
```

```text
25 ejemplos, USD/a de diferencia: [('axial_compressor', 431573), ('industrial', 330552), ('gas_expander', 182624), ('ammonia', 103603), ('methanol', 91741), ('talara', 86972), ('hda_full', 77480), ('steam_turbine', 35677), ('hno3', 28479), ('nested_recycle', 12379), ('hda', 12251), ('haber_rec', 10792), ('cyclone', 9543), ('blower', 8585), ('solvent_rec', 5754), ('ldpe', 4318), ('smr_eq', 3056), ('urea', 2099), ('acetic', 1768), ('ethylene_crk', 1709), ('air_sep', 960), ('ethane_pfr', 322), ('quimpac', 198), ('cw_loop', 188), ('sulfuric', 135)]
axial kWh/a: hoy 35964438 | duty electrico 30569772 | motor 95,4 % 32043786 | solo quitar el 0,95 34166216
axial_compressor NPV hoy -33.59 | duty electrico -30.33
steam_turbine NPV hoy -5.82 | duty electrico -5.55
```

### COB-05 · El combustible del horno se paga dos veces: una fila fija y el servicio calculado
- **Gravedad:** media (#208 G2-12 media; #208 G5-12 media; #208 G6-09 media; #206 G2-11 media; #206 G5-07 media; #206 G6-06 media)
- **Estado en main:** vigente. El PR #194, ya integrado, evitó este mismo doble cobro en `rankine` e `industrial`, no en estos cuatro.
- **PR abierto:** #234 lo corrige en parte: quita la fila fija en `ethane_pfr`, `ethylene_crk` y `glass` (CUT −8 960, 9 945 y −3 088 USD/año), pero el gas calculado sigue al 40 %, y en `cement` solo avisa. #232 lo corrige en parte en `cement`: FH-101 deja de pagar gas automático y el de R-101 sigue (20,0 t/año, CUT 21 407); en `ethylene_crk` cambia la cifra (CUT 49 937). #226 cambia la cifra (`ethane_pfr` 23 383, `ethylene_crk` 49 474, `cement` 22 793); #223 y #224 mueven `ethylene_crk` en menos de 600 USD/año.
- **Otros PR que cambian la salida del fragmento, sin evaluar el efecto:** #230.
- **Ejemplos:** `ethane_pfr`, `ethylene_crk`, `glass`, `cement`
- **Dónde:** `opex_extras` frente al `fuel_gas` automático de los hornos y reactores.
- **Actual y esperado:** las toneladas necesarias salen del duty con 50 GJ/t y η = 0,85, los valores del repo.

  | Ejemplo | Fila fija | Gas automático cobrado (con el 0,40) | Gas que piden los equipos | CUT hoy | CUT sin la fila | CUT sin la fila y con factor 1,0 |
  |---|---|---|---|---|---|---|
  | `ethane_pfr` | Gas natural (F-101 horno): 200 t a 180 USD/t = 36 000 | 46,3 t | 115,8 t (F-101 37,0; R-101 78,8) | 27 040 | −8 960 | 13 840 |
  | `ethylene_crk` | Gas natural (horno F-101): 240 t a 180 USD/t = 43 200 | 38,1 t | 95,3 t (F-101 25,7; R-101 69,6) | 53 145 | 9 945 | 39 248 |
  | `glass` | Gas natural (horno): 180 t a 180 USD/t = 32 400 | 37,1 t (11 125 USD) | 92,7 t (F-GLASS) | 29 312 | −3 088 | 13 599 |
  | `cement` | Combustible horno (coque + biomasa): 120 t a 160 USD/t = 19 200 | 26,9 t (8 084 USD) | 67,4 t (FH-101 17,3; R-101 50,1) | 23 483 | 4 283 | 16 598 |

  CUT en USD/año. Lo correcto es un solo cobro por el combustible que pide el balance.
- **Fuente:** balance de energía de cada horno y contradicción interna. El consumo calculado es razonable: 5,27 GJ/t de vidrio frente a 5,55 MMBtu/ton de envase y 6,19 de plano (6,5–7,2 GJ/t; DOE, *Bandwidth Study… U.S. Glass Manufacturing*, 2017, p. 26 del PDF, <https://www.energy.gov/sites/prod/files/2017/12/f46/Glass_bandwidth_study_2017.pdf>) y 5,9 GJ/t de cal frente a 6–7 de los hornos modernos y 3,2 teóricos (DOE, *Pulp and Paper Industry Energy Bandwidth Study*, p. 48 del PDF, <https://www.energy.gov/sites/prod/files/2013/11/f4/doe_bandwidth.pdf>). Sumando los dos consumos, el vidrio sube a 15,5 GJ/t (12,3 si se cuenta solo el 40 % automático).
- **Efecto:** la fila fija pesa el 81 % del CUT en `ethylene_crk`; en `ethane_pfr` lo hace pasar de ingreso a costo. En `cement` el gas automático es el 34 % del CUT. Ningún veredicto cambia.
- **Nota:** el mismo gas tiene además dos precios, 180 USD/t en las filas fijas y 300 en el perfil. El gas fijado en `ethylene_crk` equivale a 381 kW de combustible frente a 128 kW útiles de F-101 y R-101. Quitar la fila sin revisar el factor de COB-01 deja el combustible cobrado al 40 %, y por eso `ethane_pfr` y `glass` terminan con un CUT negativo.
- **Difieren:** (1) En `ethane_pfr`, #208 espera 116 t/año y #206 espera 37: la primera suma F-101 y R-101 y la segunda es solo F-101, que es el equipo que nombra la fila. Ambas son correctas; el ejemplo necesita las 116. En `ethylene_crk` pasa lo mismo: la fila es 9,3 veces lo que pide F-101 y 2,5 veces lo que piden los dos equipos. (2) En `glass` y `cement` #208 propone quitar el gas automático porque «el combustible manual ya cubre la carga», y #206 quitar la fila fija. En `glass` se sostiene #206: las 180 t entregan 7 650 GJ útiles para una carga de 3 939, casi el doble. En `cement` valen los dos: 120 t de coque a 29 GJ/t (supuesto) dan 2 958 GJ útiles para 2 864, y el costo es casi igual (19 200 USD/año fijos, 20 210 calculados). Queda por decidir qué combustible representa el ejemplo.

Reproducción de #208 G2-12, con el preludio 8.2:

```python
fs, B, s = L("ethane_pfr"); print("extra:", [(x["name"], x["flowrate"], x["price_usd_per_unit"]) for x in fs.opex_extras])
print("automatico:", [u for u in se._costing(fs)["utilities_summary"] if u[1] == "fuel_gas"]); print("CUT", se._economics(fs, None)["opex_usd_yr"]["cut"])
print("gas necesario F-101 + R-101 [t/a]", (B["F-101"].duty+B["R-101"].duty)*8760*3600/.85/50e6)
```

Salida en `main` `f47d5c8`:

```text
extra: [('Gas natural (F-101 horno)', 200.0, 180.0)]
automatico: [['F-101', 'fuel_gas', 'tm', 36.97206021451171, 11091.618064353512], ['R-101', 'fuel_gas', 'tm', 78.79357670730279, 23638.07301219084]]
CUT 27040.146278968816
gas necesario F-101 + R-101 [t/a] 115.76563692181448
```

Reproducción de #208 G5-12:

```python
import json, simulate_engine as sim
for k, clave in (("urea", "compresores"), ("ethylene_crk", "Gas natural")):
    d = json.load(open(f"data/examples/{k}.json", encoding="utf-8"))
    x = [e for e in d["opex_extras"] if clave in e["name"]][0]
    r = sim.simulate(d, run_economics=True)
    print(k, x["name"], x["flowrate"]*x["price_usd_per_unit"], "USD/ano; CUT", round(r["economics"]["opex_usd_yr"]["cut"]))
    print([(u["name"], round(u["flowrate"])) for u in r["costing"]["utilities"] if "Elec" in u["name"] or "Fuel" in u["name"]])
```

Salida en `main` `f47d5c8`:

```text
urea Energía eléctrica (compresores) 38400.0 USD/ano; CUT 67670
[('Electricity (PFD-util)', 186445)]
ethylene_crk Gas natural (horno F-101) 43200.0 USD/ano; CUT 53145
[('Fuel gas (natural) (PFD-util, HI×0.40)', 38), ('Electricity (PFD-util)', 142423)]
```

Reproducción de #208 G6-09:

```python
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/cement.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
for k in('cement','glass'):
    d=json.load(open(f'data/examples/{k}.json'));r=se.simulate(d,run_economics=True)
    print(k,[(x['name'],x['flowrate']*x['price_usd_per_unit']) for x in d['opex_extras']],[(u['name'],u['flowrate']*u['price_usd_per_unit']) for u in r['costing']['utilities']],r['economics']['opex_usd_yr']['cut'])
```

Salida en `main` `f47d5c8`:

```text
cement [('Combustible horno (coque + biomasa)', 19200.0)] [('Fuel gas (natural) (PFD-util, HI×0.40)', 8084.128608563682), ('Steam MP (BFW→export) — exportado (revenue)', -3927.6601941959916), ('Cooling water (PFD-util, HI×0.40)', 126.24457874275862)] 23482.712993110446
glass [('Gas natural (horno)', 32400.0)] [('Fuel gas (natural) (PFD-util, HI×0.40)', 11125.030084706319), ('Steam MP (BFW→export) — exportado (revenue)', -14213.387189738605)] 29311.642894967714
```

Reproducción de #206 G2-11:

```python
import json, flowsheet_model as fm, flowsheet_solver as fsv
def run(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
import flowsheet_export as fe, steam_tables as st
for k in ("ethane_pfr", "dist_eth_az", "smr_eq"):
    d = json.load(open(f"data/examples/{k}.json")); print(k, [(o["name"], o["flowrate"], o["price_usd_per_unit"]) for o in d["opex_extras"] if o["stream"] == "Utilities"])
    fs, B, S = run(k); print("   auto:", [(s[0], s[1], round(s[3], 1), round(s[4])) for s in fe.compute_utilities_from_duties(fs)[1] if s[0] in ("F-101", "E-102", "E-101")])
print("S-vapor", S["S-vapor"].price_usd_per_tm, "USD/t a", S["S-vapor"].pressure_bar, "bar,", S["S-vapor"].mass_flow, "t/a")
from CoolProp.CoolProp import PropsSI
dh = (PropsSI("H","P",25e5,"Q",1,"Water")-PropsSI("H","T",298.15,"P",25e5,"Water"))/1e6
print(f"combustible por t de vapor: {dh:.3f} GJ; {dh*300/50:.1f} USD (eta 1); {dh*300/50/.857:.1f} USD (eta 0,857)")
```

Salida en `main` `f47d5c8`:

```text
ethane_pfr [('Gas natural (F-101 horno)', 200.0, 180.0)]
   auto: [('F-101', 'fuel_gas', 37.0, 11092), ('E-101', 'bfw_to_steam_HP', 816.9, -22873), ('E-102', 'bfw_to_steam_MP', 137.4, -3435)]
dist_eth_az [('Vapor MP (reboiler)', 5000.0, 12.0), ('Agua de enfriamiento (condensador)', 80000.0, 0.05)]
   auto: [('E-101', 'steam_LP', 1072.1, 21442), ('E-102', 'cooling_water', 20285.7, 6086)]
smr_eq []
   auto: [('F-101', 'fuel_gas', 109.3, 32794), ('E-101', 'bfw_to_steam_MP', 4000.0, -100000)]
S-vapor 12.0 USD/t a 25.0 bar, 3370 t/a
combustible por t de vapor: 2.695 GJ; 16.2 USD (eta 1); 18.9 USD (eta 0,857)
```

Reproducción de #206 G5-07:

```python
import json, simulate_engine as se
for k in ('urea','ethylene_crk'):
    d=json.load(open(f'data/examples/{k}.json')); r=se.simulate(d,run_economics=True)
    print(k,'CUT %.0f USD/a'%r['economics']['opex_usd_yr']['cut'])
    for e in d['opex_extras']:
        if e['stream']=='Utilities': print('  extra  ',e['name'],e['flowrate'],e['units'],'x',e['price_usd_per_unit'],'=',e['flowrate']*e['price_usd_per_unit'])
    for u in r['costing']['utilities']:
        if 'lectr' in u['name'] or 'Fuel' in u['name']: print('  solver ',u['name'],round(u['flowrate'],1),u['units'],'x',u['price_usd_per_unit'])
    for u in r['costing']['utilities_summary']:
        if u[0]=='F-101': print('  F-101 solo:',round(u[3],1),u[2])
```

Salida en `main` `f47d5c8`:

```text
urea CUT 67670 USD/a
  extra   Energía eléctrica (compresores) 480000.0 tm x 0.08 = 38400.0
  solver  Electricity (PFD-util) 186445.1 kWh x 0.08
ethylene_crk CUT 53145 USD/a
  extra   Gas natural (horno F-101) 240.0 tm x 180.0 = 43200.0
  solver  Fuel gas (natural) (PFD-util, HI×0.40) 38.1 tm x 300.0
  solver  Electricity (PFD-util) 142423.0 kWh x 0.08
  F-101 solo: 25.7 tm
```

Reproducción de #206 G6-06:

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
for k, prod in (("glass", "S-glass"), ("cement", "S-quicklime")):
    r = R(k); d = json.load(open(f"data/examples/{k}.json"))
    m = next(s["mass_flow"] for s in r["streams"] if s["name"] == prod)
    f = sum(u[3] for u in r["costing"]["utilities_summary"] if u[1] == "fuel_gas")
    x = d["opex_extras"][0]
    print(k, "| auto t:", round(f, 1), "->", round(f*50/m, 2), "GJ/t | extra t:", x["flowrate"], x["name"], "a", x["price_usd_per_unit"])
    if k == "glass": print("   suma:", round((f + x["flowrate"])*50/m, 1), "GJ/t")
```

Salida en `main` `f47d5c8`:

```text
glass | auto t: 92.7 -> 5.27 GJ/t | extra t: 180.0 Gas natural (horno) a 180.0
   suma: 15.5 GJ/t
cement | auto t: 67.4 -> 5.92 GJ/t | extra t: 120.0 Combustible horno (coque + biomasa) a 160.0
```

CUT de las tres opciones:

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se, econ_defaults as ed
for k, w in (("ethane_pfr", "Gas natural"), ("ethylene_crk", "Gas natural"), ("glass", "Gas natural"), ("cement", "Combustible")):
    o = []
    for h, quita in ((0.4, False), (0.4, True), (1.0, True)):
        ed.set_heat_integration_factor(h); d = json.load(open(f"data/examples/{k}.json"))
        if quita: d["opex_extras"] = [x for x in d["opex_extras"] if w not in x["name"]]
        r = se.simulate(d, run_economics=True); o.append(round(r["economics"]["opex_usd_yr"]["cut"]))
    f = [(u[0], round(u[3], 1)) for u in r["costing"]["utilities_summary"] if u[1] == "fuel_gas"]
    print(k, "CUT hoy", o[0], "| sin extra", o[1], "| sin extra y factor 1,0", o[2], "| gas calculado t/a", f)
```

```text
ethane_pfr CUT hoy 27040 | sin extra -8960 | sin extra y factor 1,0 13840 | gas calculado t/a [('F-101', 37.0), ('R-101', 78.8)]
ethylene_crk CUT hoy 53145 | sin extra 9945 | sin extra y factor 1,0 39248 | gas calculado t/a [('F-101', 25.7), ('R-101', 69.6)]
glass CUT hoy 29312 | sin extra -3088 | sin extra y factor 1,0 13599 | gas calculado t/a [('F-GLASS horno de fusión', 92.7)]
cement CUT hoy 23483 | sin extra 4283 | sin extra y factor 1,0 16598 | gas calculado t/a [('FH-101', 17.3), ('R-101', 50.1)]
```

### COB-06 · `urea` paga dos veces la electricidad de sus compresores
- **Gravedad:** media (#208 G5-12 media; #206 G5-06 media)
- **Estado en main:** vigente
- **PR abierto:** #234 lo corrige: quita la fila y el CUT queda en 29 270 USD/año. #232 cambia la cifra (CUT 83 681, por el agua de los interenfriadores) y #226 también (62 527), sin quitar el doble cobro.
- **Otros PR que cambian la salida del fragmento, sin evaluar el efecto:** #223, #224.
- **Ejemplos:** `urea`
- **Dónde:** `opex_extras` «Energía eléctrica (compresores)» y servicio eléctrico automático de K-101 a K-104 y P-101.
- **Actual:** 480 000 kWh/año fijos (38 400 USD/año) más 186 445 kWh/año calculados (14 916 USD/año) para las mismas máquinas.
- **Esperado:** solo los 186 445 kWh/año. Los cuatro compresores y la bomba suman 18,1 kW.
- **Fuente:** contradicción interna. El mismo patrón está descrito en `docs/fix_utility_autoselect_2026-05.md` para HNO₃ y lo corrigió el PR #194 en `rankine` e `industrial`.
- **Efecto:** la fila es el 57 % del CUT (67 670 USD/año); sin ella queda en 29 270. El NPV pasa de −16,64 a −16,35 M USD.
- **Nota:** los 186 445 kWh/año llevan además el doble rendimiento de COB-04. #206 G5-06 no trae fragmento propio: remite al de #206 G5-07, que está en COB-05 junto con el de #208 G5-12.

Fragmento de #208 G5-12 omitido: ya está en COB-05 y cubre los dos ejemplos.

### COB-07 · `leche_gloria` paga dos veces el vapor de la planta
- **Gravedad:** media (#208 G4-11 media; #206 G4-13 media)
- **Estado en main:** cambió. El defecto sigue igual. La electricidad automática baja a 738 USD/año (antes 764) y el CUT a 360 732 (antes 360 757).
- **PR abierto:** #234 mismo tema, no cambia el caso: conserva las filas y solo avisa. #232 cambia la cifra: el CUT sube a 367 637 USD/año, porque los enfriadores de la leche pasan de agua a refrigerante.
- **Ejemplos:** `leche_gloria`
- **Dónde:** `opex_extras` «Vapor de servicio (calderas)» y «Energía eléctrica (homog + bombas + frío)», frente a los servicios automáticos.
- **Actual:** 15 000 t/año × 15 USD/t = 225 000 USD/año fijos, más 62 060 USD/año de vapor LP automático para los mismos usuarios (3 103 t/año, el 40 % de las 7 758 calculadas, a 20 USD/t). En electricidad, 72 000 USD/año fijos más 738 automáticos.
- **Esperado:** una sola de las dos cuentas de vapor. Sin la fila fija el CUT es de 135 732 USD/año, o de 230 222 con el factor en 1,0.
- **Fuente:** coherencia interna: el CUT suma los extras y los servicios calculados.
- **Nota:** que las 15 000 t/año no concilian con la demanda ya estaba documentado (`docs/LAZO_VAPOR_PILOTO_LACTEO.md`, §8 del ROADMAP y PR #196, que calcula 7 116 t/año). Lo nuevo es que las dos cuentas se suman.
- **Difieren:** solo #206 incluye la electricidad. Ahí la duplicación es menor de lo que sugiere: el servicio automático cobra únicamente las bombas P-101 y P-103 (9 230 kWh/año), mientras que los 900 000 kWh/año fijos nombran también el homogeneizador y el frío, que no tienen consumo eléctrico en el modelo. Lo repetido son como mucho los 738 USD/año.

Reproducción de #208 G4-11, con el preludio 8.4:

```python
fs,r,B,S=R('leche_gloria'); print([(o['name'],o['flowrate']*o['price_usd_per_unit']) for o in fs.opex_extras])
e=E('leche_gloria'); print([(u['name'],round(u['flowrate']*u['price_usd_per_unit'])) for u in e['costing']['utilities']]); print('CUT',round(e['economics']['opex_usd_yr']['cut']))
```

Salida en `main` `f47d5c8`:

```text
[('Vapor de servicio (calderas)', 225000.0), ('Energía eléctrica (homog + bombas + frío)', 72000.0), ('Soluciones de limpieza CIP', 8000.0)]
[('Steam LP (5 barg) (PFD-util, HI×0.40)', 62060), ('Cooling water (PFD-util, HI×0.40)', 933), ('Electricity (PFD-util)', 738)]
CUT 360732
```

Reproducción de #206 G4-13, con el preludio 6.4:

```python
o = R(L('leche_gloria'))
print([(e['name'], e['flowrate']*e['price_usd_per_unit']) for e in L('leche_gloria')['opex_extras'] if e['stream'] == 'Utilities'])
print([(u['name'], round(u['flowrate']), round(u['flowrate']*u['price_usd_per_unit'])) for u in o['costing']['utilities']])
print('cut =', round(o['economics']['opex_usd_yr']['cut']))
```

Salida en `main` `f47d5c8`:

```text
[('Vapor de servicio (calderas)', 225000.0), ('Energía eléctrica (homog + bombas + frío)', 72000.0)]
[('Steam LP (5 barg) (PFD-util, HI×0.40)', 3103, 62060), ('Cooling water (PFD-util, HI×0.40)', 3111, 933), ('Electricity (PFD-util)', 9230, 738)]
cut = 360732
```

### COB-08 · `hno3` acredita dos veces el vapor de la caldera de recuperación
- **Gravedad:** media (#208 G3-24 media; #206 G3-16 media)
- **Estado en main:** cambió. El defecto sigue igual. El CUT es el mismo; el NPV es −14,32 M USD (antes −14,46) y sin la fila −15,07 (antes −15,22).
- **PR abierto:** #234 lo corrige: quita la fila fija y el CUT queda en +52 123 USD/año. #232 (CUT −56 000 USD/año aproximados; +44 000 sin la fila), #192 y #230 cambian la cifra sin corregir. #220 lo mismo (NPV −17,26 M USD).
- **Ejemplos:** `hno3`
- **Dónde:** `opex_extras` «Vapor AP recuperado (crédito WHB)» y servicios de E-201 y E-202.
- **Actual:** la fila fija acredita 100 000 USD/año (4 000 t a −25 USD/t) y los equipos ya acreditan 167 546 USD/año (E-201: 4 655 t HP, 130 338 USD; E-202: 1 488 t MP, 37 209 USD). El CUT queda en −47 877 USD/año.
- **Esperado:** un solo crédito. Sin la fila fija el CUT es de +52 123 USD/año: la planta deja de «ganar» con sus servicios.
- **Fuente:** contradicción interna; los dos créditos describen el mismo vapor.

Reproducción de #208 G3-24, con el preludio 8.3:

```python
fs, s, b = L("hno3"); print([x for x in fs.opex_extras if "Vapor" in x["name"]], U(fs)["E-201"], U(fs)["E-202"])
print(ECO("hno3")["cut"], ECO("hno3", lambda d, B, S: d.update(opex_extras=[x for x in d["opex_extras"] if "Vapor" not in x["name"]]))["cut"])
```

Salida en `main` `f47d5c8`:

```text
[{'flowrate': 4000.0, 'name': 'Vapor AP recuperado (crédito WHB)', 'price_usd_per_unit': -25.0, 'stream': 'Utilities', 'time_basis': 'year', 'units': 'tm'}] ('bfw_to_steam_HP', 4654.9, -130338) ('bfw_to_steam_MP', 1488.4, -37209)
-0.048 0.052
```

Reproducción de #206 G3-16, con el preludio 6.3:

```python
d = L("hno3"); r, x = R(d); print(x, ut(r, "E-201", "E-202")); e = next(e for e in d["opex_extras"] if "WHB" in e["name"]); print(e["name"], e["flowrate"], e["price_usd_per_unit"])
d["opex_extras"].remove(e); print("sin la fila manual", R(d)[1])
```

Salida en `main` `f47d5c8`:

```text
{'ISBL': 10.57, 'ingresos': 2.75, 'materias': 0.42, 'CUT': -0.048, 'VPN': -14.32, 'v': 'INVIABLE'} [('E-201', 'bfw_to_steam_HP', 4655, -130338), ('E-202', 'bfw_to_steam_MP', 1488, -37209)]
Vapor AP recuperado (crédito WHB) 4000.0 -25.0
sin la fila manual {'ISBL': 10.57, 'ingresos': 2.75, 'materias': 0.42, 'CUT': 0.052, 'VPN': -15.07, 'v': 'INVIABLE'}
```

### COB-09 · `quimpac` cobra la electricidad de la celda 127 veces por debajo de lo que consume
- **Gravedad:** media (#208 G3-09 alta; #206 G3-09 media). Se toma media porque el costo de servicios se multiplica por nueve, pero el NPV cambia menos del 1 % y el veredicto es el mismo.
- **Estado en main:** cambió. El defecto sigue igual. El CUT es 14 609 USD/año (antes 14 490, según #208) y la electricidad automática 16 731 kWh/año (antes 16 772).
- **PR abierto:** #234 mismo tema, no cambia el caso: marca la fila como complemento legítimo de los duties, pero conserva los 960 USD/año. #232 cambia el CUT a unos 18 000 USD/año por el agua de los interenfriadores. Ninguno lo corrige.
- **Ejemplos:** `quimpac`
- **Dónde:** R-201, corriente E-DC-electrolisis y `opex_extras` «Energía eléctrica celda (kWh/t Cl2)».
- **Actual:** la celda consume 174,5 kW, pero la fila cobra 12 000 «tm» × 0,08 = 960 USD/año. La electricidad automática (16 731 kWh/año, unos 1 340 USD/año) no incluye la celda.
- **Esperado:** 174,5 kW × 8 760 h = 1,529 GWh/año, 122 295 USD/año a 0,08 USD/kWh. Es el 13 % de los ingresos (0,96 M USD/año) y unas 8 veces todo el costo de servicios actual.
- **Fuente:** balance; los 174,5 kW coinciden con Faraday a 3,2 V y 96 % (2,52 MWh/t Cl₂). El precio es el del repo.
- **Efecto:** con el consumo real el CUT pasa de 14 609 a 135 944 USD/año y el NPV de −99,34 a −100,26 M USD. El costo escala con el caudal, así que pesará más si el caso se lleva a tamaño real.
- **Nota:** la causa es que el campo mezcla un consumo específico (kWh/t) con un total anual. La física de la celda está en `AUDITORIA_HNO3_CLORALCALI_2026-11.md`; el cobro, no.

Reproducción de #208 G3-09, con el preludio 8.3:

```python
fs, s, b = L("quimpac"); e = s["E-DC-electrolisis"].energy_kW
print(e, e*8760*.08, [(x["name"], x["flowrate"], x["units"], x["flowrate"]*x["price_usd_per_unit"]) for x in fs.opex_extras])
print("Faraday kW", s["S-cl2-dry"].mass_flow*1e6/8760/3600/70.90*2*96485*3.2/.96/1000, ECO("quimpac")["cut"], {n: u for n, u in U(fs).items() if u[0] == "electricity"})
```

Salida en `main` `f47d5c8`:

```text
174.50813399341015 122295.30030258185 [('Membrana celda electrolítica (reposición)', 3.0, 'tm', 54000.0), ('Energía eléctrica celda (kWh/t Cl2)', 12000.0, 'tm', 960.0), ('Anodos DSA (reposición)', 1.0, 'tm', 25000.0)]
Faraday kW 174.52180073821464 0.015 {'K-301': ('electricity', 16470.8, 1318), 'P-201': ('electricity', 259.5, 21), 'P-101': ('electricity', 0.6, 0)}
```

Reproducción de #206 G3-09, con el preludio 6.3:

```python
d = L("quimpac"); r, x = R(d); kw = st(r, "E-DC-electrolisis")["energy_kW"]
e = next(e for e in d["opex_extras"] if "celda (" in e["name"]); print(e["name"], e["flowrate"], e["units"], "->", e["flowrate"]*e["price_usd_per_unit"], "USD/a")
print("celda kW", round(kw, 1), "->", round(kw*8760), "kWh/a ->", round(kw*8760*0.08), "USD/a; razon", round(kw*8760*0.08/960, 1)); print("electricidad cobrada:", [u for u in r["costing"]["utilities"] if "Elec" in u["name"]][0]["flowrate"], "kWh/a")
```

Salida en `main` `f47d5c8`:

```text
Energía eléctrica celda (kWh/t Cl2) 12000.0 tm -> 960.0 USD/a
celda kW 174.5 -> 1528691 kWh/a -> 122295 USD/a; razon 127.4
electricidad cobrada: 16730.90870966613 kWh/a
```

Efecto en la economía:

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
d = json.load(open("data/examples/quimpac.json"))
for kwh in (12000, 174.508*8760):
    next(x for x in d["opex_extras"] if "celda (" in x["name"])["flowrate"] = kwh
    e = se.simulate(d, run_economics=True)["economics"]; print(round(kwh), "kWh/a | CUT", round(e["opex_usd_yr"]["cut"]), "| NPV", round(e["NPV_usd"]/1e6, 2))
```

```text
12000 kWh/a | CUT 14609 | NPV -99.34
1528690 kWh/a | CUT 135944 | NPV -100.26
```

### COB-10 · `dist_eth_az` cobra el agua del condensador dos veces y usa dos precios para el mismo servicio
- **Gravedad:** media (#208 G2-17 media; #206 G2-11 media)
- **Estado en main:** vigente
- **PR abierto:** #234 lo corrige en parte: quita las dos filas (CUT 14 850 USD/año) y así elimina el agua repetida y los precios dobles. Su documento toma el vapor como repetido de E-101, así que el calor de T-101 queda sin cobrar (ver «Difieren»).
- **Otros PR que cambian la salida del fragmento, sin evaluar el efecto:** #226.
- **Ejemplos:** `dist_eth_az`
- **Dónde:** `opex_extras` «Vapor MP (reboiler)» y «Agua de enfriamiento (condensador)»; E-101, E-102 y T-101.
- **Actual:** la fila fija cobra 80 000 t/año de agua a 0,05 USD/t (4 000 USD/año), y E-102, el condensador, ya paga 20 286 t/año a 0,30 USD/t (6 086 USD/año, antes del factor). El vapor MP fijo son 5 000 t/año a 12 USD/t (60 000 USD/año); el perfil PE_2024 del repo lo pone a 25.
- **Esperado:** el agua, una sola vez y a un solo precio. El vapor, a un solo precio y por la cantidad que pide la columna: T-101 necesita 52,9 kW, unas 884 t/año de vapor MP, no 5 000.
- **Fuente:** contradicción interna; `econ_defaults.UTILITY_PRICES` y balance del ejemplo.
- **Efecto:** el CUT actual es de 78 850 USD/año. Llevar las dos filas al precio del perfil sin cambiar cantidades sumaría 85 000 USD/año; quitarlas lo deja en 14 850.
- **Difieren:** los originales apuntan en sentidos opuestos: #208 encarece las filas y #206 elimina la del agua. Para el agua se sostiene #206, porque la fila repite E-102 y cambiarle el precio agrandaría el doble cobro. Para el vapor los dos señalan el precio, pero falta un dato: la fila no repite ningún servicio automático. El vapor LP que cobra el modelo es de E-101, el precalentador. El calor de T-101 queda sin cobrar porque el código omite las torres sin `column_active` ni `duty_locked`. Si se quita la fila sin más, el rehervidor queda gratis: faltarían unos 22 100 USD/año a 25 USD/t.

Reproducción de #208 G2-17, con el preludio 8.2:

```python
import econ_defaults as ed
fs, B, s = L("dist_eth_az"); p = ed.get_utility_prices(); print("perfil: vapor MP", p["steam_MP"]["price"], "agua", p["cooling_water"]["price"])
d = 0
for x in fs.opex_extras:
    q = p["steam_MP" if "Vapor" in x["name"] else "cooling_water"]["price"]; d += x["flowrate"]*(q-x["price_usd_per_unit"]); print(x["name"], x["flowrate"], x["price_usd_per_unit"])
print("diferencia USD/a", d, "| CUT actual", se._economics(fs, None)["opex_usd_yr"]["cut"])
```

Salida en `main` `f47d5c8`:

```text
perfil: vapor MP 25.0 agua 0.3
Vapor MP (reboiler) 5000.0 12.0
Agua de enfriamiento (condensador) 80000.0 0.05
diferencia USD/a 85000.0 | CUT actual 78849.71050706405
```

Fragmento de #206 G2-11 omitido: ya está en COB-05 y cubre también este ejemplo.

Qué equipos tienen servicio cobrado y cuánto vapor pide T-101:

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se, equipment_ports as ep
d = json.load(open("data/examples/dist_eth_az.json")); r = se.simulate(d, run_economics=True)
print("duty kW", {b["name"]: round(b["duty_kW"], 1) for b in r["blocks"]})
print("con servicio", [u[0] for u in r["costing"]["utilities_summary"]], "| CUT", round(r["economics"]["opex_usd_yr"]["cut"]))
t = [b["duty_kW"] for b in r["blocks"] if b["name"] == "T-101"][0]; q = ep.utility_consumption("steam_MP", t)
print("vapor MP para T-101 t/a", round(q), "| USD/a a 25:", round(q*25))
```

```text
duty kW {'P-101': 0.0, 'E-101': 67.4, 'T-101': 52.9, 'E-102': -40.5, 'E-103': -63.9}
con servicio ['E-101', 'E-102', 'E-103'] | CUT 78850
vapor MP para T-101 t/a 884 | USD/a a 25: 22096
```

### COB-11 · `desal` y `water_treat` cobran más de cien veces la electricidad típica por metro cúbico
- **Gravedad:** media (#208 G6-03 alta; #208 G6-21 media; #206 G6-03 alta; #206 G6-04 alta). Se baja a media porque el efecto en el NPV es menor del 1 % en los dos ejemplos y no cambia el veredicto; #208 G6-03 es alta por el vapor, que va en COB-03.
- **Estado en main:** vigente
- **PR abierto:** #234 mismo tema, no cambia el caso: conserva las dos filas. Ninguno lo corrige.
- **Otros PR que cambian la salida del fragmento, sin evaluar el efecto:** #230.
- **Ejemplos:** `desal`, `water_treat`
- **Dónde:** `opex_extras` «Electricidad (bombas alta P + vacío)» y «Energía eléctrica (bombas)».
- **Actual:**
  - `desal`: 120 000 kWh/año (9 600 USD/año) para 700 t/año de destilado, 171 kWh/m³.
  - `water_treat`: 80 000 kWh/año (6 400 USD/año): 80 kWh por tonelada de agua cruda (1 000 t/año) y 80,3 por tonelada filtrada (996 t/año). Equivale a elevar el agua unos 22 km con un rendimiento de 0,75. Es el 100 % del CUT y 13 veces el ingreso por agua (498 USD/año).
- **Esperado:**
  - `desal`: entre 1 y 2 kWh/m³, es decir, de 700 a 1 400 kWh/año.
  - `water_treat`: 0,25–0,7 kWh/m³, entre 120 y 300 veces menos.
- **Fuente:** para `desal`, 1,00 kWh/m³ para MED-TVC más 0,2 por toma, pretratamiento y postratamiento (DOE, *Bandwidth Study… U.S. Seawater Desalination Systems*, 2017, p. 45 del PDF, tabla 4-3, abierto: <https://www.energy.gov/sites/prod/files/2017/12/f46/Seawater_desalination_bandwidth_study_2017.pdf>) y 1,5–2 kWh/m³ para MED [F8.6-3]. Para `water_treat`, 0,26–0,66 kWh/m³, es decir, 1 000–2 500 kWh por millón de galones con bombeo (presentación del DOE, p. 7 del PDF, abierta: <https://www.energy.gov/sites/prod/files/2014/05/f15/energy_water_nexus_roles_effic_water_wastewater_treat_plants.pdf>) y 0,25–0,7 [F8.6-9]. Las dos fuentes de #208 se leyeron en resultados de búsqueda.
- **Efecto:** sin la fila, el NPV de `water_treat` pasa de −13,24 a −13,19 M USD. En `desal` la fila son 9 600 USD/año y mueve el NPV unos 0,07 M USD.
- **Nota:** en los dos ejemplos la bomba P-101 tiene ΔP = 0 y consume 0 kW, así que nada en el diagrama justifica la cantidad. La unidad declarada es `tm` (COB-19).
- **Difieren:** en `desal`, 1,2 y 1,5–2 kWh/m³ salen de fuentes y configuraciones distintas (con y sin termocompresión). El defecto es de dos órdenes de magnitud con cualquiera de las dos.

Reproducción de #206 G6-03:

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
d = json.load(open("data/examples/desal.json"))["opex_extras"][1]
r = R("desal"); w = sum(s["mass_flow"] for s in r["streams"] if s["role"] == "product")
print(d["name"], d["flowrate"], d["units"], "| destilado t/año:", w, "| kWh/m3 (1 t = 1 m3):", round(d["flowrate"]/w, 1))
print("P-101 kW:", next(b["duty_kW"] for b in r["blocks"] if b["name"] == "P-101"))
```

Salida en `main` `f47d5c8`:

```text
Electricidad (bombas alta P + vacío) 120000.0 tm | destilado t/año: 700.0 | kWh/m3 (1 t = 1 m3): 171.4
P-101 kW: 0.0
```

Reproducción de #208 G6-21:

```python
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/water_treat.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
x=json.load(open('data/examples/water_treat.json'))['opex_extras'];v=S['S-cruda']['mass_flow']
for e in x:print(e['name'],e['units'],e['flowrate']/v,'por t')
print(S['S-lodos']['mass_flow'],S['S-lodos']['composition'])
```

Salida en `main` `f47d5c8`:

```text
Sulfato de aluminio (coagulante) tm 0.002 por t
Cloro (desinfección) tm 0.0005 por t
Energía eléctrica (bombas) tm 80.0 por t
3.976 {'raw_water_solids': 0.49798792756539234, 'water': 0.5020120724346077}
```

Reproducción de #206 G6-04:

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
d = json.load(open("data/examples/water_treat.json"))["opex_extras"][2]
r = R("water_treat"); w = next(s["mass_flow"] for s in r["streams"] if s["name"] == "S-agua-filtrada")
k = d["flowrate"]/w
print("kWh/m3:", round(k, 1), "| altura equivalente km:", round(k*3.6e6*0.75/9810/1000, 1))
print("DOE kWh/m3:", round(1000/3785.41, 2), "a", round(2500/3785.41, 2))
print(r["economics"]["opex_usd_yr"])
```

Salida en `main` `f47d5c8`:

```text
kWh/m3: 80.3 | altura equivalente km: 22.1
DOE kWh/m3: 0.26 a 0.66
{'revenue': 497.9024096, 'crm': 0.0, 'cut': 6400.0, 'cwt': 0.0, 'col': 120000.0}
```

Fragmento de #208 G6-03 omitido: ya está en COB-03 e imprime también los kWh por tonelada de `desal`.

### COB-12 · La electricidad que generan las turbinas de `rankine` y `nuclear` no se acredita
- **Gravedad:** media (#208 G6-10 media; #206 G6-11 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno. #234 toca `nuclear`, pero solo quita el agua de enfriamiento repetida.
- **Ejemplos:** `rankine`, `nuclear`
- **Dónde:** TUR-101, con `heat_source_locked: true` y `heat_source` vacío.
- **Actual:** la turbina entrega 2,653 y 2,101 kW, valores que coinciden con IF97, pero no hay fila de electricidad generada y el ingreso es 0. En `steam_turbine` sí aparece.
- **Esperado:** 21 379 y 16 932 kWh/año (1 710 y 1 355 USD/año), con el rendimiento de generador de 0,92 del repo. Es lo que calcula el propio código al quitar el bloqueo.
- **Fuente:** `iapws` (w = 0,75·Δh_s·0,95) y contradicción interna con `steam_turbine`.
- **Efecto:** pequeño en dinero: el CUT de `rankine` bajaría de 5 950 a 4 240 USD/año y el de `nuclear` de 7 690 a 6 336. Pero el ciclo de potencia queda sin su único producto.
- **Nota:** el 0,92 se aplica sobre un duty que ya incluye 0,95 (COB-04).
- **Difieren:** en lo que atribuyen a `ANALISIS_GRUPO6`. #208 cita que la turbina es un «floating head» y «no computa potencia de eje»; #206, que «la acredita como electricidad… ~1,6 k USD/año». Los dos citan bien: el documento se contradice a sí mismo. La primera frase es de su §1 y la segunda, de la «Segunda corrección (2026-07)». Ninguna describe el estado actual: la potencia se calcula y el crédito no existe.

Reproducción de #208 G6-10:

```python
import json,simulate_engine as se;from iapws import IAPWS97 as W
for k,T in(('rankine',723.15),('nuclear',553.15)):
    r=se.simulate(json.load(open(f'data/examples/{k}.json')),run_economics=True)
    a=W(T=T,P=6);w=100/31536*.75*.95*(a.h-W(P=.01,s=a.s).h);d=[b['duty_kW'] for b in r['blocks'] if b['name']=='TUR-101'][0]
    print(k,d,w,-d*.92*8760,r['economics']['opex_usd_yr']['revenue'],[u['name'] for u in r['costing']['utilities']])
```

Salida en `main` `f47d5c8`:

```text
rankine -2.652734929070652 2.6526959433503268 21378.9213403662 0.0 ['Electricity (PFD-util)', 'Cooling water (PFD-util, HI×0.40)']
nuclear -2.1008973617371187 2.1008366873311903 16931.552017711787 0.0 ['Electricity (PFD-util)', 'Cooling water (PFD-util, HI×0.40)']
```

Reproducción de #206 G6-11:

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
for k in ("rankine", "nuclear"):
    d = json.load(open(f"data/examples/{k}.json"))
    f = lambda: [u for u in se.simulate(d)["costing"]["utilities_summary"] if u[0] == "TUR-101"]
    a = f()
    for b in d["blocks"].values():
        if b["name"] == "TUR-101": b["heat_source_locked"] = False
    print(k, "actual:", a, "| sin bloqueo:", f())
```

Salida en `main` `f47d5c8`:

```text
rankine actual: [] | sin bloqueo: [['TUR-101', 'electricity_generated', 'kWh', 21378.9213403662, -1710.313707229296]]
nuclear actual: [] | sin bloqueo: [['TUR-101', 'electricity_generated', 'kWh', 16931.552017711787, -1354.524161416943]]
```

### COB-13 · El agitador de `agitated_blend` se compra con 5 kW y consume 0
- **Gravedad:** media (#208 G4-16 media; #206 G2-14 baja). Se toma media porque el agitador es el objeto del ejemplo y su consumo sería unas cinco veces el de las bombas.
- **Estado en main:** cambió. El defecto sigue igual. P-102 baja de 0,200 a 0,155 kW y las dos bombas consumen 9 117 kWh/año (antes 9 581), unos 729 USD/año (antes 766).
- **PR abierto:** ninguno
- **Otros PR que cambian la salida del fragmento, sin evaluar el efecto:** #230.
- **Ejemplos:** `agitated_blend`
- **Dónde:** MX-101 (Mixer — impeller).
- **Actual:** S = 5 kW, `duty` = 0; no aparece en los servicios.
- **Esperado:** si gira con 5 kW en marcha continua, 43 800 kWh/año en el eje, o 51 529 kWh/año (4 122 USD/año) en la red con el rendimiento de 0,85 del repo.
- **Fuente:** 5 kW × 8 760 h con el tamaño del propio ejemplo; contradicción interna.
- **Nota:** 5 kW es el mínimo de la correlación de costo, y puede no ser la potencia real: el dimensionador pide 0,12 kW, que serían unos 1 225 kWh/año y 98 USD/año. *Corrección 2026-12-26 (D16):* ese 0,12 es un volumen en m³, del dimensionador de mezcladores en línea; el del agitador (`size_agitator`) da 1,19 kW antes del mínimo de 5, unos 12 255 kWh/año y 980 USD/año. Hay que decidir cuál es la potencia; lo que no puede sostenerse es costear 5 kW y consumir 0.
- **Difieren:** 43 800 y 51 529 kWh/año son la misma potencia, sin y con el rendimiento del motor. Para compararla con las bombas, que se cobran con ese rendimiento, corresponde 51 529.

Reproducción de #208 G4-16, con el preludio 8.4:

```python
fs,r,B,S=R('agitated_blend'); print(U('agitated_blend')); print({n:(b.S,round(b.duty,3)) for n,b in B.items()}); print('agitador kWh/a',B['MX-101'].S*8760)
```

Salida en `main` `f47d5c8`:

```text
{'Electricity (PFD-util)': 9116.6}
{'P-101': (1, 0.73), 'P-102': (1, 0.155), 'MX-101': (5, 0.0)}
agitador kWh/a 43800
```

Reproducción de #206 G2-14:

```python
import json, flowsheet_model as fm, flowsheet_solver as fsv
def run(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
import flowsheet_export as fe, equipment_ports as ep, equipment_sizing as es, equipment_costs as eq
fs, B, S = run("agitated_blend"); b = B["MX-101"]; print("precios", [s.price_usd_per_tm for s in S.values()], "| MX-101 S", b.S, "duty", b.duty)
rows, summ = fe.compute_utilities_from_duties(fs); print([(s[0], round(s[4])) for s in summ])
t = ep.utility_consumption("electricity", b.S); print(f"5 kW: {t:.0f} kWh/a, {.08*t:.0f} USD/a; sizer sin minimo: {es.SIZER_BY_CAT[eq.EQUIPMENT_DATA[b.eq_type]['categoria']](b, fs):.2f} kW")
import simulate_engine as se; e = se.simulate(json.load(open("data/examples/agitated_blend.json")), run_economics=True)["economics"]; print(e["opex_usd_yr"]["revenue"], round(e["NPV_usd"]), e["veredicto"])
```

Salida en `main` `f47d5c8`:

```text
precios [0.0, 0.0, 0.0, 0.0, 0.0] | MX-101 S 5 duty 0.0
[('P-101', 602), ('P-102', 128)]
5 kW: 51529 kWh/a, 4122 USD/a; sizer sin minimo: 0.12 kW
0.0 -5320466 INVIABLE
```

### COB-14 · La caldera de `lazo_vapor_lacteo` compraba el vapor que ella misma produce
- **Gravedad:** media (#208 G4-24 media; #206 G4-23 baja). Se conserva la de #208: el servicio era el equivocado, aunque el importe se parecía por casualidad.
- **Estado en main:** corregido por el PR #194, ya integrado. B-101 paga `fuel_gas`.
- **PR abierto:** ninguno. #229 incluye una versión nueva del ejemplo, pero el cobro de B-101 es el mismo.
- **Ejemplos:** `lazo_vapor_lacteo`
- **Dónde:** B-101.
- **Actual:** 510,8 kW y 379,0 t/año de gas (113 711 USD/año); tras el factor 0,40 se cobran 151,6 t/año. En `eda2553` B-101 daba 83,8 kW y compraba 1 400 t/año de vapor MP (35 000 USD/año; 560 t y 14 000 USD tras el factor) para producir 1 168 t/año.
- **Esperado:** combustible, como ahora. Los 6,670 kg/h de metano (58,4 t/año, 17 529 USD/año) que citan los originales eran los del lazo antes de los PR #196 y #198. `docs/A4_LAZO_LACTEO.md` da hoy 40,653 kg/h, unas 356 t/año. Las 379 del cobro son coherentes: usan η = 0,85 en vez del 94,2 % del documento, y no cuentan los 21,4 kW del economizador.
- **Fuente:** balance de combustión del documento y precio de `UTILITIES['fuel_gas']`.
- **Nota:** los dos originales pedían comprobar este ejemplo al integrar el PR #194, porque su barrido de 65 ejemplos no lo nombraba. Comprobado: el cobro es correcto. Queda abierto el descuento del 60 % sobre el combustible de la caldera, que es COB-01 y una pregunta del §8 del ROADMAP.

Reproducción de #208 G4-24, con el preludio 8.4:

```python
fs,r,B,S=R('lazo_vapor_lacteo'); print(round(B['B-101'].duty,3),U('lazo_vapor_lacteo')); print(round(6.670*8.76,1),'t/a',round(6.670*8.76*300))
```

Salida en `main` `f47d5c8`:

```text
510.816 {'Fuel gas (natural) (PFD-util, HI×0.40)': 151.6, 'Steam MP (11 barg) (PFD-util, HI×0.40)': 0.0, 'Cooling water (PFD-util, HI×0.40)': 0.0, 'Electricity (PFD-util)': 6420.3}
58.4 t/a 17529
```

Reproducción de #206 G4-23, con el preludio 6.4:

```python
serv(R(L('lazo_vapor_lacteo')), 'B-101'); print(round(6.670*8.76, 1), 't/año;', round(6.670*8.76*300), 'USD/año')
```

Salida en `main` `f47d5c8`:

```text
B-101 fuel_gas 379.0 tm 113711 USD/año
58.4 t/año; 17529 USD/año
```

### COB-15 · `smr_eq` compra vapor de 25 bar a la mitad del precio al que vende vapor de 11 barg
- **Gravedad:** media (#206 G2-11 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno. #226 cambia la cifra del vapor vendido por E-101 (3 203 t/año en vez de 4 000), no los precios.
- **Otros PR que cambian la salida del fragmento, sin evaluar el efecto:** #234.
- **Ejemplos:** `smr_eq`
- **Dónde:** corriente S-vapor (3 370 t/año) y crédito de E-101 (vapor MP).
- **Actual:** S-vapor cuesta 12 USD/t a 25 bar; el vapor de 11 barg se acredita a 25 USD/t.
- **Esperado:** el vapor comprado, de más presión, no puede valer la mitad que el vendido. Solo el combustible para hacer 1 t de vapor saturado a 25 bar desde agua a 25 °C cuesta 16,2 USD con el gas a 300 USD/t y una caldera perfecta, y 18,9 USD con un 85,7 % de rendimiento.
- **Fuente:** contradicción interna, entalpías del agua y método y eficiencia del DOE, *Steam Tip Sheet #15*, págs. 1 y 2, <https://www.energy.gov/sites/prod/files/2014/05/f16/steam15_benchmark.pdf>.
- **Efecto:** al precio MP del repo S-vapor costaría 84 250 USD/año en vez de 40 440, y el NPV pasaría de −24,44 a −24,78 M USD.
- **Difieren:** #208 anotó el mismo dato como no confirmado (G2-N5), a falta de saber si los 12 USD/t son un precio interno. La cuenta del combustible de #206 lo resuelve: con el gas del propio repo ese precio queda por debajo del costo de producir el vapor.

Fragmento de #206 G2-11 omitido: ya está en COB-05 e imprime el precio de S-vapor y el costo del combustible.

Efecto en la economía:

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
for p in (12.0, 25.0):
    d = json.load(open("data/examples/smr_eq.json"))
    for s in d["streams"].values():
        if s["name"] == "S-vapor": s["price_usd_per_tm"] = p
    e = se.simulate(d, run_economics=True)["economics"]; print("S-vapor a", p, "| materias primas", round(e["opex_usd_yr"]["crm"]), "| NPV", round(e["NPV_usd"]/1e6, 2))
```

```text
S-vapor a 12.0 | materias primas 160440 | NPV -24.44
S-vapor a 25.0 | materias primas 204250 | NPV -24.78
```

### COB-16 · `sugar` paga vapor vivo en cada uno de sus cinco evaporadores
- **Gravedad:** media (#206 G3-20 baja). Se sube a media porque el vapor de estos equipos es el 93 % del CUT, aunque el alcance esté declarado y el factor 0,40 lo compense en parte.
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `sugar`
- **Dónde:** EV-101 a EV-105.
- **Actual:** los cinco evaporadores piden 657 364 t/año de vapor LP para evaporar 549 950 t/año, 0,84 t de agua por tonelada de vapor. Tras el factor 0,40 se cobran unas 262 900 t (5,26 M USD de un CUT de 5,67). Mientras, sus vapores a 110, 95, 80 y 65 °C salen como residuo.
- **Esperado:** las temperaturas son las de un múltiple efecto, donde el vapor de un cuerpo calienta el siguiente. Condensar el de EV-101 (200 000 t/año) libera unos 14,1 MW, más que los 11,4 MW que pide EV-102 a 95 °C.
- **Fuente:** balance de energía con el calor latente a 110 °C (CoolProp).
- **Nota:** `AUDITORIA_PROCESOS_INDUSTRIALES_2026-11.md` ya advierte que «no se debe interpretar cada carga como vapor vivo». Lo nuevo es que la economía sí las cobra así. Con el factor en 1,0 el NPV pasaría de −11,84 a −55,91 M USD: el resultado depende de un descuento genérico que hace el papel del múltiple efecto.

Reproducción de #206 G3-20, con el preludio 6.3:

```python
r, x = R(L("sugar")); n = [b["name"] for b in r["blocks"] if b["name"].startswith("EV-")]
va = sum(s["mass_flow"] for s in r["streams"] if s["name"].startswith("S-vap") and "dry" not in s["name"]); t = sum(u[2] for u in ut(r, *n))
print("vapor LP", t, "agua evaporada", round(va), "economia", round(va/t, 2)); lat = P("H","T",383.15,"Q",1,"Water")-P("H","T",383.15,"Q",0,"Water")
print("latente EV-101 MW", round(2e8/8760/3600*lat/1e6, 1), " EV-102 kW", bl(r, "EV-102"))
```

Salida en `main` `f47d5c8`:

```text
vapor LP 657364 agua evaporada 549950 economia 0.84
latente EV-101 MW 14.1  EV-102 kW {'EV-102': 11446.2}
```

### COB-17 · Los lodos de `water_treat` salen con 49,8 % de sólidos
- **Gravedad:** media (#208 G6-21 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `water_treat`
- **Dónde:** corriente S-lodos (3,976 t/año).
- **Actual:** 49,8 % de sólidos y 50,2 % de agua.
- **Esperado:** 0,1–4 % de sólidos en lodos de decantador.
- **Fuente:** Virginia Water Resources Research Center, Bulletin 77 (1975) [F8.6-10], leído en un resultado de búsqueda.
- **Nota:** no es un problema de cobro; viaja en este paquete porque el original lo une a la electricidad (COB-11). Con menos sólidos, el mismo decantador perdería más agua en los lodos.

Fragmento de #208 G6-21 omitido: ya está en COB-11 e imprime la composición de S-lodos.

### COB-18 · `agitated_blend` da un veredicto económico sin tener ningún precio
- **Gravedad:** baja (#206 G2-14 baja)
- **Estado en main:** vigente
- **PR abierto:** #230 cambia la cifra (NPV −5,54 M USD), no el veredicto sin precios.
- **Ejemplos:** `agitated_blend`
- **Dónde:** precios de las cinco corrientes y resultado económico.
- **Actual:** ninguna corriente tiene precio, los ingresos y la materia prima son 0, y aun así se informa NPV = −5,32 M USD, «INVIABLE».
- **Esperado:** un veredicto del tipo «sin precios», no «inviable».
- **Fuente:** contradicción interna.

Fragmento de #206 G2-14 omitido: ya está en COB-13 e imprime los precios y el veredicto.

### COB-19 · La electricidad de `opex_extras` se declara en toneladas
- **Gravedad:** baja (#208 G4-29 baja; #208 G6-21 media; #206 G4-20 baja; #206 G5-21 baja; #206 G6-03 alta; #206 G6-04 alta). Es solo el rótulo; los originales con más gravedad la tienen por la cantidad, que está en COB-11.
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `penicillin`, `leche_gloria`, `urea`, `chloralkali_hcl`, `desal`, `water_treat`, `talara`, `quimpac`
- **Dónde:** campo `units` de las filas eléctricas.
- **Actual:** `units: "tm"` con precio de 0,08 USD: 200 000 en `penicillin`, 900 000 en `leche_gloria`, 480 000 en `urea`, 1 520 000 en `chloralkali_hcl`, 120 000 en `desal` y 80 000 en `water_treat`. Al listar todos los ejemplos aparecen dos más que los originales no nombran en este punto: `talara` (720 000) y `quimpac` (12 000; ahí el número es además un consumo por tonelada, COB-09).
- **Esperado:** `kWh`. El importe no cambia, porque 0,08 USD/kWh es el precio eléctrico del repo; el informe muestra una unidad falsa.
- **Fuente:** coherencia con `UTILITIES['electricity']` y con el nombre y el precio de cada fila.

Reproducción de #208 G4-29, con el preludio 8.4:

```python
import equipment_ports as ep
print(ep.UTILITIES['electricity']['units'])
for k in ('penicillin','leche_gloria'): print(k,[o for o in R(k)[0].opex_extras if 'elé' in o['name']])
```

Salida en `main` `f47d5c8`:

```text
kWh
penicillin [{'flowrate': 200000.0, 'name': 'Energía eléctrica (agitación + frío)', 'price_usd_per_unit': 0.08, 'stream': 'Utilities', 'time_basis': 'year', 'units': 'tm'}]
leche_gloria [{'flowrate': 900000.0, 'name': 'Energía eléctrica (homog + bombas + frío)', 'price_usd_per_unit': 0.08, 'stream': 'Utilities', 'time_basis': 'year', 'units': 'tm'}]
```

Fragmento de #206 G4-20 omitido: repite el de #208 G4-29. Los de #208 G6-21, #206 G6-03 y #206 G6-04 también, porque ya están en COB-11; #206 G5-21 no trae fragmento.

Lista completa:

```python
import json, glob, os
for f in sorted(glob.glob("data/examples/[a-z]*.json")):
    for x in json.load(open(f)).get("opex_extras", []) if "manifest" not in f else []:
        if x["price_usd_per_unit"] == 0.08: print(os.path.basename(f)[:-5], "|", x["name"], x["flowrate"], x["units"])
```

```text
chloralkali_hcl | Energía eléctrica celda (2.5 kWh/kg Cl₂) 1520000.0 tm
desal | Electricidad (bombas alta P + vacío) 120000.0 tm
leche_gloria | Energía eléctrica (homog + bombas + frío) 900000.0 tm
penicillin | Energía eléctrica (agitación + frío) 200000.0 tm
quimpac | Energía eléctrica celda (kWh/t Cl2) 12000.0 tm
talara | Energía eléctrica (cogen + red) 720000.0 tm
urea | Energía eléctrica (compresores) 480000.0 tm
water_treat | Energía eléctrica (bombas) 80000.0 tm
```

## Contradicciones resueltas

- **Rendimiento eléctrico (COB-04).** #208 G6-01, #206 G6-15 y #208 G3-20 dan tres consumos esperados para `axial_compressor`: 30,57, 32,04 y 34,17 GWh/año. Se sostiene 30,57, porque el solver define el duty como electricidad. 32,04 valdría solo si el duty se redefine como potencia al eje; 34,17 deja un 0,85 sin respaldo.
- **Qué combustible quitar (COB-05).** #208 da por bueno el fijo y #206 el calculado. En `glass` se sostiene el calculado, porque el fijo es casi el doble de la carga; en `cement` los dos cubren la carga y cuestan casi lo mismo.
- **Gas de `ethane_pfr` (COB-05).** 116 y 37 t/año no se contradicen: una incluye R-101 y la otra es solo F-101. El CUT de −8 960 USD/año que da #208 no corresponde a pagar las 116 t, sino el 40 %; con las 116 t y sin factor es de +13 840.
- **Servicios de `dist_eth_az` (COB-10).** #208 encarece las filas fijas y #206 elimina la del agua. El agua sí está repetida. El vapor no: es el único cobro que cubre el rehervidor de T-101.
- **Factor 0,40 (COB-01).** El grupo 1 de #208 lo trata como supuesto declarado y no como error; el grupo 2 de #208 y los grupos 1, 2, 5 y 6 de #206 lo dan como defecto. Las dos cosas son compatibles: el supuesto es legítimo, pero su aplicación a ejemplos sin calor disponible, o que ya venden ese calor, contradice su propio balance.
- **Agitador (COB-13).** 43 800 y 51 529 kWh/año difieren en el rendimiento de 0,85. Se usa 51 529 para compararlo con las bombas.
- **Electricidad de `leche_gloria` (COB-07).** #206 la da por duplicada y #208 no la menciona. Solo se repiten las bombas, 738 USD/año.
- **Precio del vapor de `smr_eq` (COB-15).** #208 lo dejó sin confirmar y #206 lo confirma. Se sostiene #206, porque 12 USD/t no paga ni el combustible.
- **`ANALISIS_GRUPO6` sobre las turbinas (COB-12).** Los originales le atribuyen afirmaciones opuestas; el documento contiene las dos.
- **Gravedad.** Se elige media donde los originales difieren en `quimpac` (COB-09) y en la electricidad de `water_treat` y `desal` (COB-11), con el mismo criterio: menos del 1 % del NPV.
