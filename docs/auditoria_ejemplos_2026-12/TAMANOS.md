# Tamaños fijados, correlaciones de costo y materiales

Parte de la [auditoría unida de los 66 ejemplos](README.md). Estado medido en `main` `f47d5c8`, 2026-12-25.

28 hallazgos: 12 de gravedad alta, 15 media y 1 baja. Salen de 43 hallazgos de los PR #208 y #206.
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

**Preludio 8.1** (fragmentos de #208, grupo 1):

```python
import warnings; warnings.simplefilter('ignore')
import examples_registry as er, simulate_engine as se
def sim(k, mod=None):
    d = er.load_example(k).to_dict()
    if mod: mod(d)
    r = se.simulate(d, run_economics=True)
    return r, {s['name']: s for s in r['streams']}, {b['name']: b for b in r['blocks']}, {u[0]: u for u in r['costing']['utilities_summary']}
def val(d, lista, nombre, campo, v):
    L = d[lista]; L = L.values() if isinstance(L, dict) else L
    for x in L:
        if x['name'] == nombre: x[campo] = v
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

## Criterio de gravedad en este paquete

Un tamaño mal fijado se califica como **alta** cuando corregirlo cambia el veredicto o deja el ISBL del ejemplo en la
mitad o menos. Por eso suben a alta algunos hallazgos que las dos auditorías daban como media. En casi todos los casos
el S está fijado a mano (`S_locked`) a propósito, como explica `docs/AUDITORIA_SIZING_Y_PRESION.md`. Lo que falla no es
fijarlo, sino que el valor no corresponde a la carga y nada lo avisa.

Varias tablas comparan el ISBL actual con el que da el dimensionador del repo. Ese ISBL «libre» **mide el problema y no
es una propuesta de diseño**: deja reactores casi sin residencia y muchos equipos en el mínimo de su correlación.

Los PR abiertos se midieron encima de `main`, salvo #192 y #229, que no se unen limpio (conflictos en código o en ejemplos) y se midieron en su propia
rama. Dos de ellos cambian qué hallazgos deciden un veredicto: #230 baja casi todos los NPV y #220 encarece los recipientes a
presión. Los veredictos «al corregir» de TAM-04, TAM-05 y TAM-06 valen para `main` actual y hay que repetirlos si esos PR se
fusionan.

## Hallazgos

### TAM-01 · En `industrial`, E-103 se cuesta con 31 583 m² porque un caudal de vapor quedó escrito como área
- **Gravedad:** alta (#208 G3-01 alta; #206 G3-04 alta)
- **Estado en main:** vigente
- **PR abierto:** ninguno lo corrige; cambian la cifra: #226 (calor de 2 687 kW y 133 m² con U = 300), #230 (NPV de −673,7 M USD hoy y +80,1 M
  con 125 m²), #220 (ISBL de 259,3 M; con 125 m², 43,3 M y NPV de +85,6 M), #232 (ISBL de 245,3 M), #224 (NPV de −283,6 M) y
  #192 (ISBL de 248,3 M, medido en su rama)
- **Otros PR que cambian la salida del fragmento, sin evaluar el efecto:** #205.
- **Ejemplos:** `industrial`
- **Dónde:** E-103, cabezal flotante con S fijado.
- **Actual:** S = 31 583 m² y CBM de 216,2 M USD, el 89 % de un ISBL de 244,1 M USD. El NPV es −283,1 M USD
  (−285,0 M en las auditorías; cambió el cobro de servicios) y el veredicto, INVIABLE. Con 2,51 MW y un ΔT logarítmico
  de 67,2 K, la U implícita es 1,2 W/m²·K. La correlación admite hasta 1 000 m² (`equipment_costs.py`).
- **Esperado:** unos 125 m² con U = 300 W/m²·K, que es un supuesto de ambas auditorías; aun con U = 30 bastarían
  1 250 m². Si se usara el extremo frío de 10 K como única diferencia, serían 836 m². Con 125 m² el ISBL baja a
  28,1 M USD y el NPV sube a +111,5 M USD; con 250 m², a 28,2 M y +111,3 M. En los dos casos el veredicto pasa a VIABLE.
  **Fuente:** A = Q/(U·ΔTlm), con el calor del agua de 30 a 35 °C (CoolProp) y el gas de 251,9 a 40 °C.
- **Efecto / Nota:** `docs/sinnott_whb_addition_2026-05.md` fijó 31 583 **kg/h** de vapor cuando E-103 era `WHB
  packaged`. El commit `0622bc8` cambió el tipo a `floating head`, cuyo S es un área, y dejó el número. Eso explica que
  `ANALISIS_GRUPO3` todavía hable de un ISBL de 27,7 M USD. El equipo ya sale marcado «fuera de rango», pero ningún
  documento lo reconoce como error. #192 deja igual los S fijados.
  **Difieren:** el CBM es 215,9 M en el fragmento de #208 G3-01, que supone 79 bar, y 216,2 M en #206 G3-04, que lee el
  costo del motor. Vale el segundo.
Reproducción de #208 G3-01, con el preludio 8.3:

```python
fs, s, b = L("industrial"); print(b["E-103"].eq_type, b["E-103"].S, U(fs).get("E-103"))
print("Q kW", se.stream_enthalpy_kW(s["S-5"]) - se.stream_enthalpy_kW(s["S-6"]))
print(ec.bare_module_cost("Heat exch. — floating head", 31583, 79, 2024)["CBM"])
print(ECO("industrial")); print(ECO("industrial", lambda d, B, S: B["E-103"].update(S=125.0)))
```

Salida en `main` `f47d5c8`:

```text
Heat exch. — floating head 31583.0 None
Q kW 2508.4418912956116
215936541.2117938
{'ISBL': 244.1, 'NPV': -283.13, 'revenue': 52.715, 'crm': 9.003, 'cut': 2.832, 'cwt': 0.0, 'col': 0.4}
{'ISBL': 28.09, 'NPV': 111.52, 'revenue': 52.715, 'crm': 9.003, 'cut': 2.832, 'cwt': 0.0, 'col': 0.4}
```

Reproducción de #206 G3-04, con el preludio 6.3:

```python
import math
d = L("industrial"); r, x = R(d); print(x, cbm(r, "E-103"))
m = st(r, "S-CW-supply")["mass_flow"]*1000/8760/3600
Q = m*(P("H","T",308.15,"P",5e5,"Water") - P("H","T",303.15,"P",5e5,"Water"))
a, b = 251.85-35, 40-30; dt = (a-b)/math.log(a/b)
print("Q kW", round(Q/1e3), " LMTD K", round(dt, 1), " U implicita", round(Q/31583/dt, 2), " A con U=300:", round(Q/300/dt), "m2")
B(d, "E-103")["S"] = 250; print("E-103 = 250 m2", R(d)[1])
```

Salida en `main` `f47d5c8`:

```text
{'ISBL': 244.1, 'ingresos': 52.72, 'materias': 9.0, 'CUT': 2.832, 'VPN': -283.13, 'v': 'INVIABLE'} {'E-103': (31583.0, 216229728)}
Q kW 2510  LMTD K 67.2  U implicita 1.18  A con U=300: 124 m2
E-103 = 250 m2 {'ISBL': 28.19, 'ingresos': 52.72, 'materias': 9.0, 'CUT': 2.832, 'VPN': 111.34, 'v': 'VIABLE'}
```

### TAM-02 · En `glass`, el horno de 30 kW no cubre su carga y cuesta más que uno de 1 000 kW
- **Gravedad:** alta (#208 G6-02 alta; #206 G6-02 alta)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `glass`
- **Dónde:** `F-GLASS horno de fusión` (`Fired heater — non-reformer`), S fijado.
- **Actual:** S = 30 kW frente a un duty de 124,9 kW. Cp = 2,35 M USD y CBM = 5,10 M USD, el 94 % del ISBL (5,44 M).
  La correlación vale de 1 000 a 100 000 kW. Por debajo del mínimo la parábola se invierte y el costo **crece al achicar
  el equipo**: el Cp° de base 2001 es 1 169 707 USD a 30 kW, 622 677 a 125 kW, 472 280 a 1 000 kW y 555 032 a 3 000 kW.
- **Esperado:** S ≥ 125 kW para cubrir la carga y, como cota superior, el costo de 1 000 kW: Cp = 0,95 M y
  CBM = 2,06 M USD, 2,5 veces menos. Con ese tope el ISBL queda en 2,40 M USD y el veredicto sigue INVIABLE.
  **Fuente:** la misma correlación del repo; el costo no puede bajar cuando la capacidad crece.
- **Efecto / Nota:** el equipo sale marcado «costo NO confiable», pero ningún documento mide el efecto. #192 no toca los S
  fijados.
Reproducción de #208 G6-02:

```python
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/glass.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
import equipment_costs as ec
n='F-GLASS horno de fusión';print(B[n]['S'],B[n]['duty_kW'],Q[n]['CBM USD (2024)'],r['summary']['ISBL'])
for s in(30,125,1000):print(s,ec.purchased_cost('Fired heater — non-reformer',s,year_target=2023)['Cp_target'])
```

Salida en `main` `f47d5c8`:

```text
30.0 124.94022138720263 5101463.230880237 5440799.27
30 2350904.7146913535
125 1251470.8728657628
1000 949200.4999913371
```

Reproducción de #206 G6-02:

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
import equipment_costs as ec
r = R("glass")
b = next(x for x in r["blocks"] if x["name"].startswith("F-GLASS"))
e = next(x for x in r["costing"]["equipment"] if x["Tag"].startswith("F-GLASS"))
print("S kW:", b["S"], "| duty kW:", round(b["duty_kW"], 1), "| CBM:", round(e["CBM USD (2024)"]), "| ISBL:", round(r["costing"]["isbl_usd"]))
for S in (30, 125, 1000, 3000):
    print(S, "kW -> Cp° (base 2001):", round(ec.purchased_cost("Fired heater — non-reformer", S)["Cp_base"]))
```

Salida en `main` `f47d5c8`:

```text
S kW: 30.0 | duty kW: 124.9 | CBM: 5101463 | ISBL: 5440799
30 kW -> Cp° (base 2001): 1169707
125 kW -> Cp° (base 2001): 622677
1000 kW -> Cp° (base 2001): 472280
3000 kW -> Cp° (base 2001): 555032
```

### TAM-03 · El factor de presión de recipientes y reactores se congela en 1,49 por encima de 140 barg
- **Gravedad:** alta (#206 G5-04 alta)
- **Estado en main:** vigente
- **PR abierto:** #220 lo corrige: usa la Forma 2 con L/D = 3. El ISBL de `ldpe` pasa de 4,36 a 40,73 M USD y el de `urea`, de 6,31 a
  11,29 M. `ldpe` R-101, a 2 000 bar, se evalúa en el límite de validez (FP = 51,6; CBM de 4,34 M) y queda marcado fuera de
  rango. El PR deja abierto si los reactores deben llevar este factor y con qué correlación se cuesta R-101
- **Ejemplos:** `ldpe`, `urea`
- **Dónde:** `ldpe` R-101, V-101 y TK-103; `urea` R-101. La causa es general: alcanza a todo recipiente, torre, reactor o
  intercambiador sobre 140 barg.
- **Actual:** FP = 1,492, igual a 150 que a 2 000 bar y sin aviso. El CBM es de 224 129 USD en `ldpe` R-101 (autoclave a
  2 000 bar), 148 786 USD en `ldpe` V-101 (200 bar) y 343 611 USD en `urea` R-101 (150 bar).
- **Esperado:** la función del propio repo para recipientes, `_fp_vessel_pressure` (Forma 2), da FP = 27 en `urea` R-101 y
  41 en `ldpe` V-101 con L/D = 3. El CBM pasaría a unos 4,8 M y 2,3 M USD. A 2 000 bar la función devuelve `None`, así
  que `ldpe` R-101 **no tiene costo válido**. **Fuente:** contradicción interna. El docstring atribuye la fórmula a Turton;
  el libro no se abrió. L/D = 3 es un supuesto de la auditoría.
- **Efecto / Nota:** `bare_module_cost` nunca pasa el diámetro, y sin él `bare_module_factor` usa los coeficientes de
  intercambiadores, recortados a 140 barg. Al unir se comprobó que `ldpe` TK-103 (150 m³, costeado a 200 bar, 957 385 USD)
  tiene el mismo FP = 1,492; con L/D = 3 la Forma 2 daría 87. Su volumen también está fijado sin relación con la carga
  (TAM-04).
Reproducción de #206 G5-04:

```python
import math, examples_registry as er, equipment_costs as ec
print('FP usado:',{p:round(ec.bare_module_factor('Reactor — autoclave',p)[2],3) for p in (141.013,150,200,2000)})
for k,n,P in (('urea','R-101',150),('ldpe','V-101',200),('ldpe','R-101',2000)):
    b=[b for b in er.load_example(k).blocks.values() if b.name==n][0]
    D=(4*b.S/math.pi/3)**(1/3); mat='SS304' if k=='urea' else 'CS'
    cp=ec.purchased_cost(b.eq_type,b.S,year_target=2024)['Cp_target']
    f2=ec._fp_vessel_pressure(P-1.01325,D)
    now=cp*ec.bare_module_factor(b.eq_type,P,mat)[0]
    print(k,n,'%d bar V=%g m3 D=%.2f m CBM %.0f'%(P,b.S,D,now),'FP Forma 2 =',f2 and round(f2,1),
          'CBM =',f2 and round(cp*ec.bare_module_factor(b.eq_type,P,mat,D_m=D)[0]))
```

Salida en `main` `f47d5c8`:

```text
FP usado: {141.013: 1.492, 150: 1.492, 200: 1.492, 2000: 1.492}
urea R-101 150 bar V=12 m3 D=1.72 m CBM 343611 FP Forma 2 = 27.4 CBM = 4832999
ldpe V-101 200 bar V=15 m3 D=1.85 m CBM 148786 FP Forma 2 = 40.8 CBM = 2292160
ldpe R-101 2000 bar V=5 m3 D=1.29 m CBM 224129 FP Forma 2 = None CBM = None
```

### TAM-04 · En el grupo 5 los tamaños fijados no siguen la carga, y en `soap` eso decide el veredicto
- **Gravedad:** alta (#208 G5-21 media; #206 G5-18 media). Sube porque con un reactor de 10 m³ `soap` pasa a VIABLE.
- **Estado en main:** vigente
- **PR abierto:** ninguno lo corrige; cambian la cifra: #230 (`soap` pasa a un NPV de −3,73 M USD, y ya no basta R-101 de 10 m³, −0,77 M; con
  1 m³ da +1,33 M, VIABLE), #220 (ISBL de `ldpe` 40,73 M, `urea` 11,29 M, `ethylene_crk` 8,63 M, `acetic` 6,57 M y
  `chloralkali_hcl` 7,10 M) y #232 (`acetic` 3,21 M, `ethylene_crk` 6,61 M y `ldpe` 4,82 M). #205, #223, #224 y #228 mueven
  el ISBL menos de 0,05 M
- **Ejemplos:** `soap`, `chloralkali_hcl`, `acetic`, `ethylene_crk`, `urea`, `ldpe`, `sulfuric`
- **Dónde:** equipos con `S_locked` y compresores recortados al mínimo de su correlación.
- **Actual y esperado:** ISBL actual y el que resulta con `S_locked = False`:

| Ejemplo | ISBL fijado → dimensionado (M USD) | Caso más claro |
|---|---|---|
| `soap` | 2,13 → 0,18 | R-101 de 30 m³ en níquel, 1,88 M USD (89 % del ISBL); a ~1 t/m³ son unas 200 h de residencia |
| `chloralkali_hcl` | 6,69 → 1,65 | TK-104 de 200 m³ en titanio: 4,23 M USD |
| `acetic` | 2,93 → 1,33 | R-101 de 35 m³; K-101 de 450 kW para 14,3 kW (28 % del ISBL) |
| `ethylene_crk` | 6,48 → 5,17 | F-101 de 4 000 kW para 34,7 kW (115 veces): 3,15 M USD, 49 % del ISBL; K-101 de 600 kW para 11,2 kW |
| `urea` | 6,31 → 5,53 | K-101 de 600 kW para 4,6 kW; los cuatro compresores suman 3,47 M USD (55 % del ISBL) para 17 kW |
| `ldpe` | 4,36 → 3,50 | TK-103 de 150 m³ a 200 bar; tres compresores de 450 kW para 11,0, 8,9 y 15,1 kW (56 % del ISBL) |
| `sulfuric` | 0,98 → **2,39 (sube)** | S fijados fuera del rango: K-101 y K-102 a 5 kW, WHB E-101 a 80 kg/h |

- **Fuente:** contradicción interna entre S y la carga de cada equipo, y los dimensionadores del repo.
- **Efecto / Nota:** en `soap` basta bajar R-101 de 30 a 10 m³ (unas 67 h) para que el NPV pase de −0,74 a +0,68 M USD.
  206 dejó ese reactor como no confirmado (NC-2) porque falta un tiempo de saponificación con fuente; sigue faltando, así
  que el veredicto VIABLE es una sensibilidad, no un resultado. De los siete compresores
  de `ldpe` y `urea`, dos tienen el S fijado y cinco están recortados al mínimo de 450 kW: el costo a esa escala queda fuera de las correlaciones y no
  se propone un valor. `ANALISIS_GRUPO5_QUIMICA` atribuye la inviabilidad a la escala sin medir esto. La mayoría de los
  tamaños está **dentro** del rango de su correlación, por lo que #192 no los cubre y nada los avisa.
Reproducción de #208 G5-21:

```python
import json, simulate_engine as sim
for k in ("soap", "chloralkali_hcl", "acetic", "ethylene_crk", "urea", "ldpe", "sulfuric"):
    d = json.load(open(f"data/examples/{k}.json", encoding="utf-8")); a = sim.simulate(d)
    for b in d["blocks"].values(): b["S_locked"] = False
    u = sim.simulate(d); S = {b["name"]: b["S"] for b in u["blocks"]}
    print(k, round(a["costing"]["isbl_usd"]/1e6, 2), "->", round(u["costing"]["isbl_usd"]/1e6, 2),
          [(b["name"], b["S"], round(S[b["name"]], 1)) for b in a["blocks"] if b["S"] > 3*S[b["name"]]])
```

Salida en `main` `f47d5c8`:

```text
soap 2.13 -> 0.18 [('M-101', 2.0, 0.1), ('R-101', 30.0, 0.1), ('V-101', 15.0, 0.5), ('P-101', 10.0, 1.0), ('P-102', 10.0, 1.0)]
chloralkali_hcl 6.69 -> 1.65 [('R-101', 12.0, 1.0), ('TK-104', 200.0, 1.4), ('TK-105', 100.0, 0.8), ('R-201', 20.0, 0.3), ('ABS-201', 18.0, 0.5), ('P-103', 10.0, 1.0)]
acetic 2.93 -> 1.33 [('P-101', 10.0, 1.0), ('M-101', 2.0, 0.1), ('E-101', 80.0, 10.0), ('R-101', 35.0, 0.1), ('V-101', 25.0, 0.5), ('T-101', 45.0, 0.5), ('E-102', 60.0, 10.0), ('E-103', 80.0, 10.0)]
ethylene_crk 6.48 -> 5.17 [('E-101', 100.0, 10.0), ('F-101', 4000.0, 1000.0), ('R-101', 35.0, 2.9), ('E-103', 90.0, 10.0), ('T-101', 35.0, 8.3), ('TK-102', 200.0, 4.9), ('E-102T', 200.0, 10.0)]
urea 6.31 -> 5.53 [('M-101', 2.0, 0.1), ('R-101', 12.0, 1.0), ('V-101', 18.0, 0.5), ('P-101', 10.0, 1.2)]
ldpe 4.36 -> 3.5 [('R-101', 5.0, 1.0), ('V-101', 15.0, 0.5), ('TK-103', 150.0, 5.8)]
sulfuric 0.98 -> 2.39 [('R-101', 35.0, 4.6), ('ABS-101', 20.0, 0.5), ('P-101', 10.0, 1.0), ('E-101T', 80.0, 10.0), ('R-102', 20.0, 2.2)]
```

Reproducción de #206 G5-18:

```python
import json, simulate_engine as se
for k in ('ldpe','acetic','urea','ethylene_crk'):
    d=json.load(open(f'data/examples/{k}.json')); r=se.simulate(d,run_economics=True)
    lk={b['name']:b['S_locked'] for b in d['blocks'].values()}; tot=r['costing']['isbl_usd']; ac=0
    for e in r['costing']['equipment']:
        if e['Unit']=='kW' and e['Duty [kW]']>0 and e['Size S']>10*e['Duty [kW]'] and e['CBM USD (2024)']>5e5:
            ac+=e['CBM USD (2024)']; print(k,e['Tag'],'S=%g kW'%e['Size S'],'fijado' if lk[e['Tag']] else 'minimo','duty %.1f kW'%e['Duty [kW]'],'CBM %.0f'%e['CBM USD (2024)'])
    if ac: print('   -> %.0f %% del ISBL de %.0f'%(100*ac/tot,tot))
```

Salida en `main` `f47d5c8`:

```text
ldpe K-101 S=450 kW fijado duty 11.0 kW CBM 814126
ldpe K-102 S=450 kW minimo duty 8.9 kW CBM 814126
ldpe K-103 S=450 kW minimo duty 15.1 kW CBM 814126
   -> 56 % del ISBL de 4361120
acetic K-101 S=450 kW fijado duty 14.3 kW CBM 814126
   -> 28 % del ISBL de 2926338
urea K-101 S=600 kW fijado duty 4.6 kW CBM 1025575
urea K-102 S=450 kW minimo duty 4.6 kW CBM 814126
urea K-103 S=450 kW minimo duty 4.3 kW CBM 814126
urea K-104 S=450 kW minimo duty 3.5 kW CBM 814126
   -> 55 % del ISBL de 6311900
ethylene_crk F-101 S=4000 kW fijado duty 34.7 kW CBM 3145813
ethylene_crk K-101 S=600 kW fijado duty 11.2 kW CBM 1025575
   -> 64 % del ISBL de 6481021
```

Comprobación al unir:

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
def caso(k, S={}, tipo={}):
    d = json.load(open(f"data/examples/{k}.json"))
    for b in d["blocks"].values():
        if b["name"] in S: b["S"] = S[b["name"]]; b["S_locked"] = True
        if b["name"] in tipo: b["eq_type"] = tipo[b["name"]]
    r = se.simulate(d, run_economics=True); e = r["economics"]
    print(k, S, list(tipo), "ISBL %.2f M  NPV %.2f M" % (r["costing"]["isbl_usd"]/1e6, e["NPV_usd"]/1e6), e["veredicto"])
for S in ({}, {"R-101": 10}, {"R-101": 1}): caso("soap", S)
```

Salida en `main`:

```text
soap {} [] ISBL 2.13 M  NPV -0.74 M INVIABLE
soap {'R-101': 10} [] ISBL 1.29 M  NPV 0.68 M VIABLE
soap {'R-101': 1} [] ISBL 0.55 M  NPV 1.94 M VIABLE
```

### TAM-05 · Los rehervidores kettle se cuestan con una correlación estirada de 100 a 1 000 m², y eso vuelve inviables `gas_sweet` y `hda_full`
- **Gravedad:** alta (#208 G3-22 media). Sube porque, con el costo de un cabezal flotante de la misma área, los dos ejemplos
  pasan de INVIABLE a VIABLE.
- **Estado en main:** vigente
- **PR abierto:** ninguno lo corrige; cambian la cifra y el efecto sobre el veredicto: #220 (`gas_sweet` sube a 27,66 M USD de ISBL y sigue
  INVIABLE aun con cabezal flotante, NPV de −12,6 M; `hda_full` todavía pasa a VIABLE, +1,3 M) y #230 (al revés: `gas_sweet`
  pasa a VIABLE, +4,1 M, y `hda_full` no, −17,0 M). #232 sube el ISBL de `hda_full` a 29,10 M, y #192, el de `gas_sweet` a
  14,06 M
- **Ejemplos:** `gas_sweet`, `hda_full`
- **Dónde:** `gas_sweet` E-103 (600 m²); `hda_full` E-105 y E-107 (300 y 400 m²).
- **Actual:** E-103 de `gas_sweet` cuesta 7,44 M USD, el 55 % del ISBL, y su duty es 0. En `hda_full`, E-105 y E-107 suman
  6,43 M USD, el 22 % del ISBL. Un cabezal flotante de 600 m² cuesta 0,56 M USD, 13 veces menos.
- **Esperado:** un aviso de fuera de rango. **Fuente:** el comentario de `equipment_costs.py` reconoce que el rango de
  Turton es de 10 a 100 m² y que `S_max` se subió a 1 000 para evitar el aviso. La relación de costo entre los dos tipos
  es 3,9 a 100 m², 8,1 a 300, 9,9 a 400 y 13,3 a 600: se dispara por el término cuadrático (K3 = 0,3955).
- **Efecto / Nota:** con el costo del cabezal flotante, el NPV pasa de −0,18 a +11,56 M USD en `gas_sweet` y de −0,87 a
  +8,89 M USD en `hda_full`. Es una sensibilidad: un kettle sí cuesta más que un cabezal flotante, y el valor correcto por
  encima de 100 m² necesita otra correlación. #192 no lo detecta porque usa ese mismo `S_max` de 1 000. Las áreas de 85,
  100 y 110 m² de TAM-15 están en el borde del rango original.
Reproducción de #208 G3-22, con el preludio 8.3:

```python
for A in (100, 300, 400, 600):
    k, f = (ec.bare_module_cost(f"Heat exch. — {t}", A, 2.0, 2024) for t in ("kettle reboiler", "floating head")); print(A, round(k["CBM"]), round(f["CBM"]), round(k["CBM"]/f["CBM"], 1), "fuera de rango:", k["fuera_rango"])
print(L("gas_sweet")[2]["E-103"].duty, ECO("gas_sweet")["ISBL"], ECO("hda_full")["ISBL"])
```

Salida en `main` `f47d5c8`:

```text
100 647969 167477 3.9 fuera de rango: False
300 2538731 315324 8.1 fuera de rango: False
400 3887456 393268 9.9 fuera de rango: False
600 7437758 558202 13.3 fuera de rango: False
0.0 13.5 28.83
```

Comprobación al unir:

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
def caso(k, S={}, tipo={}):
    d = json.load(open(f"data/examples/{k}.json"))
    for b in d["blocks"].values():
        if b["name"] in S: b["S"] = S[b["name"]]; b["S_locked"] = True
        if b["name"] in tipo: b["eq_type"] = tipo[b["name"]]
    r = se.simulate(d, run_economics=True); e = r["economics"]
    print(k, S, list(tipo), "ISBL %.2f M  NPV %.2f M" % (r["costing"]["isbl_usd"]/1e6, e["NPV_usd"]/1e6), e["veredicto"])
fh = "Heat exch. — floating head"
for k, L in (("gas_sweet", ["E-103"]), ("hda_full", ["E-105", "E-107"])):
    caso(k); caso(k, tipo={t: fh for t in L})
```

Salida en `main`:

```text
gas_sweet {} [] ISBL 13.50 M  NPV -0.18 M INVIABLE
gas_sweet {} ['E-103'] ISBL 6.62 M  NPV 11.56 M VIABLE
hda_full {} [] ISBL 28.83 M  NPV -0.87 M INVIABLE
hda_full {} ['E-105', 'E-107'] ISBL 23.12 M  NPV 8.89 M VIABLE
```

### TAM-06 · Máquinas, hornos y calderas del grupo 3 fijados sin relación con su carga, algunos por debajo de ella
- **Gravedad:** alta (#208 G3-13 media; #206 G3-14 media). Sube porque con F-101 a su carga `hda_full` pasa a VIABLE.
- **Estado en main:** vigente
- **PR abierto:** ninguno lo corrige; cambian la cifra: #230 (`hda_full` queda INVIABLE aun con F-101 a su carga, NPV de −17,4 M USD), #220
  (`hda_full` todavía pasa a VIABLE, +1,0 M), #226 (E-HTF de `talara` genera 1 187 kg/h), y #232 y #192 (ISBL de los ejemplos).
  #192 es el mismo tema, pero no toca los S fijados
- **Otros PR que cambian la salida del fragmento, sin evaluar el efecto:** #205.
- **Ejemplos:** `hda_full`, `industrial`, `hno3`, `gas_sweet`, `talara`
- **Dónde y actual:**

| Ejemplo · equipo | S fijado | Carga calculada | CBM (M USD) |
|---|---:|---:|---|
| `hda_full` F-101 | 25 000 kW | 8 454 kW | 12,9 (45 % del ISBL) |
| `industrial` F-301 | 12 000 kW | 1 460 kW | 8,56 |
| `industrial` K-202 | 800 kW | 2,9 kW | 3,21 |
| `hno3` K-101 | 1 500 kW | 89 kW | 2,04 |
| `hno3` TB-501 | 1 000 kW | 99 kW | 2,68 |
| **`gas_sweet` P-101** | 40 kW | **467 kW** | 0,07 (falta 12 veces) |
| **`industrial` K-101** | 2 000 kW | **2 670 kW** | 6,22 (falta) |
| **`talara` E-HTD, E-HTF, E-RCA** | 250, 200 y 250 kg/h | **3 156, 866 y 4 820 kg/h** de vapor | 0,22 en total (falta) |

- **Esperado:** S ≥ carga en las máquinas y del mismo orden. P-101 a 492 kW cuesta 0,39 M USD. Las tres calderas de
  `talara` suman 0,95 M USD a su caudal. **Fuente:** contradicción interna entre el tamaño costeado y la carga que
  resuelve el mismo ejemplo.
- **Efecto / Nota:** con F-101 a 8 454 kW, el NPV de `hda_full` pasa de −0,87 a +8,66 M USD. K-101 y TB-501 de `hno3`
  suman 4,7 de 10,57 M USD de ISBL (10,64 en las auditorías). En `industrial`, llevar los tres equipos a su carga (K-202 al
  mínimo de 450 kW) quita otros 3,9 M USD una vez corregido E-103 (TAM-01). `ANALISIS_GRUPO3` ya dice que `hno3` tiene
  equipo de tamaño real y caudal de laboratorio, pero no menciona los subdimensionados. #192 solo cubre los tamaños que
  calcula el solver. `quimpac`, que #208 G3-13 incluye en su tabla, va en TAM-08.
Reproducción de #208 G3-13, con el preludio 8.3:

```python
for k, ns in (("gas_sweet", ["P-101"]), ("industrial", ["K-101", "K-202"]), ("hno3", ["K-101", "TB-501"]), ("quimpac", ["K-301", "E-501"])):
    fs, s, b = L(k); c = {r["Tag"]: r["CBM USD (2024)"] for r in fx.collect_equipment_rows(fs)}
    for n in ns: print(k, n, b[n].S, round(b[n].duty, 1), round(c[n]), ECO(k)["ISBL"])
```

Salida en `main` `f47d5c8`:

```text
gas_sweet P-101 40.0 467.4 65482 13.5
industrial K-101 2000.0 2669.9 6219875 244.1
industrial K-202 800.0 2.9 3206098 244.1
hno3 K-101 1500.0 88.9 2036968 10.57
hno3 TB-501 1000.0 -99.2 2680575 10.57
quimpac K-301 500.0 1.6 7093795 48.3
quimpac E-501 400.0 66.5 30914632 48.3
```

Reproducción de #206 G3-14, con el preludio 6.3:

```python
for k, ns in (("industrial", ("K-202", "F-301", "K-101")), ("hda_full", ("F-101",)), ("hno3", ("K-101", "TB-501")), ("gas_sweet", ("P-101",))):
    r, x = R(L(k)); print(k, "carga kW", bl(r, *ns), "(S, CBM)", cbm(r, *ns))
d = L("talara"); w = ("E-HTD", "E-HTF", "E-RCA"); r, x = R(d); print("talara kg/h", {u[0]: round(u[2]*1000/8760) for u in ut(r, *w)}, cbm(r, *w))
for n, s in zip(w, (3156, 866, 4820)): B(d, n)["S"] = s
print("talara corregido", cbm(R(d)[0], *w)); d = L("gas_sweet"); B(d, "P-101")["S"] = 492; print("P-101 corregido", cbm(R(d)[0], "P-101"))
```

Salida en `main` `f47d5c8`:

```text
industrial carga kW {'K-101': 2669.9, 'F-301': 1459.8, 'K-202': 2.9} (S, CBM) {'F-301': (12000.0, 8561755), 'K-101': (2000.0, 6219875), 'K-202': (800.0, 3206098)}
hda_full carga kW {'F-101': 8453.9} (S, CBM) {'F-101': (25000.0, 12925938)}
hno3 carga kW {'TB-501': -99.2, 'K-101': 88.9} (S, CBM) {'K-101': (1500.0, 2036968), 'TB-501': (1000.0, 2680575)}
gas_sweet carga kW {'P-101': 467.4} (S, CBM) {'P-101': (40.0, 65482)}
talara kg/h {'E-HTD': 3156, 'E-HTF': 866, 'E-RCA': 4820} {'E-HTD': (250.0, 76317), 'E-HTF': (200.0, 69734), 'E-RCA': (250.0, 76317)}
talara corregido {'E-HTD': (3156.0, 342162), 'E-HTF': (866.0, 144841), 'E-RCA': (4820.0, 465594)}
P-101 corregido {'P-101': (492.0, 392949)}
```

Comprobación al unir:

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
def caso(k, S={}, tipo={}):
    d = json.load(open(f"data/examples/{k}.json"))
    for b in d["blocks"].values():
        if b["name"] in S: b["S"] = S[b["name"]]; b["S_locked"] = True
        if b["name"] in tipo: b["eq_type"] = tipo[b["name"]]
    r = se.simulate(d, run_economics=True); e = r["economics"]
    print(k, S, list(tipo), "ISBL %.2f M  NPV %.2f M" % (r["costing"]["isbl_usd"]/1e6, e["NPV_usd"]/1e6), e["veredicto"])
caso("hda_full"); caso("hda_full", {"F-101": 8454})
caso("hno3"); caso("hno3", {"K-101": 450, "TB-501": 100})
caso("industrial", {"E-103": 125}); caso("industrial", {"E-103": 125, "K-101": 2670, "K-202": 450, "F-301": 1460})
```

Salida en `main`:

```text
hda_full {} [] ISBL 28.83 M  NPV -0.87 M INVIABLE
hda_full {'F-101': 8454} [] ISBL 23.25 M  NPV 8.66 M VIABLE
hno3 {} [] ISBL 10.57 M  NPV -14.32 M INVIABLE
hno3 {'K-101': 450, 'TB-501': 100} [] ISBL 7.42 M  NPV -7.72 M INVIABLE
industrial {'E-103': 125} [] ISBL 28.09 M  NPV 111.52 M VIABLE
industrial {'E-103': 125, 'K-101': 2670, 'K-202': 450, 'F-301': 1460} [] ISBL 24.21 M  NPV 118.14 M VIABLE
```

### TAM-07 · En siete ejemplos del grupo 6 los equipos fijados llegan a 3 154 veces la carga
- **Gravedad:** alta (#208 G6-14 media; #206 G6-05 alta)
- **Estado en main:** vigente
- **PR abierto:** ninguno lo corrige; cambian la cifra: #232 (ISBL de `air_sep` de 2,40 M USD; 1,31 M liberado) y #220 (2,45 M; 1,19 M
  liberado). #226 solo cambia el duty de R-101 de `cement`
- **Ejemplos:** `rankine`, `cement`, `air_sep`, `nuclear`, `water_treat`, `desal`, `glass`
- **Dónde y actual:**

| Ejemplo | Equipo | S fijado | Lo que pide la simulación | Razón | Parte del ISBL |
|---|---|---:|---:|---:|---:|
| `rankine` | B-101 | 10 kg/s de vapor | 0,00317 kg/s (100 t/año) | 3 154 | 82 % |
| `cement` | FH-101 | 8 000 kW | 23,3 kW | 343 | 84 % |
| `air_sep` | K-101 | 800 kW | 7,76 kW | 103 | 57 % |
| `nuclear` | TUR-101 | 150 kW | 2,10 kW | 71 | 41 % |
| `rankine` | TUR-101 | 150 kW | 2,65 kW | 57 | 12 % |

- **Esperado:** S coherente con la carga, con el mínimo de su correlación como piso, o un caudal de la escala que sugiere el
  equipo. **Fuente:** contradicción interna entre S y el duty o el caudal de cada bloque.
- **Efecto / Nota:** al liberar todos los S, el ISBL baja así, en M USD: `glass` 5,44 → 2,20; `air_sep` 2,27 → 1,18;
  `cement` 3,96 → 2,69; `water_treat` 5,34 → 1,68; `desal` 7,57 → 2,20; `nuclear` 2,02 → 0,80; `rankine` 7,04 → 2,91. Son
  razones de 1,5 a 3,4. Aun así casi todos los equipos quedan en el mínimo de su correlación, de modo que tampoco describe
  una planta de ese tamaño. Los siete siguen INVIABLES. `ANALISIS_GRUPO6` admite «sub-escala» en `cement` y `air_sep`, sin
  cifras; no lo dice de `rankine` ni de `nuclear`, y llama «honesto» al ISBL de `rankine`, que no lo es para 100 t/año.
  Al unir se vio que en `water_treat` pesa sobre todo el filtro de banda F-101 (40 m², 86 % del ISBL), el mismo caso de
  TAM-10. El horno de `glass` está en TAM-02.
Reproducción de #208 G6-14:

```python
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/cement.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
for k,n in(('cement','FH-101'),('air_sep','K-101'),('rankine','TUR-101'),('nuclear','TUR-101')):
    r=se.simulate(json.load(open(f'data/examples/{k}.json')));b=next(b for b in r['blocks'] if b['name']==n);print(k,n,b['S'],b['duty_kW'],b['S']/abs(b['duty_kW']))
print('rankine B-101',10/(100/31536))
```

Salida en `main` `f47d5c8`:

```text
cement FH-101 8000.0 23.30669710806697 343.24897959183676
air_sep K-101 800.0 7.7595365479179295 103.0989409044873
rankine TUR-101 150.0 -2.652734929070652 56.545415961537614
nuclear TUR-101 150.0 -2.1008973617371187 71.39806195766417
rankine B-101 3153.6000000000004
```

Reproducción de #206 G6-05:

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
for k in "glass air_sep cement water_treat desal nuclear rankine".split():
    d = json.load(open(f"data/examples/{k}.json")); a = se.simulate(d)["costing"]["isbl_usd"]
    for b in d["blocks"].values(): b["S_locked"] = False
    n = se.simulate(d)["costing"]["isbl_usd"]
    print(f"{k:12s} ISBL actual {a:>10,.0f}  con S liberado {n:>10,.0f}  razón {a/n:.1f}")
for k in ("rankine", "nuclear", "cement", "air_sep"):
    print(k, [(b["name"], b["S"], round(b["duty_kW"], 2)) for b in R(k)["blocks"]][:4])
print("vapor rankine kg/s:", round(100e3/31536e3, 5))
```

Salida en `main` `f47d5c8`:

```text
glass        ISBL actual  5,440,799  con S liberado  2,199,216  razón 2.5
air_sep      ISBL actual  2,269,554  con S liberado  1,176,613  razón 1.9
cement       ISBL actual  3,963,730  con S liberado  2,692,301  razón 1.5
water_treat  ISBL actual  5,344,011  con S liberado  1,681,905  razón 3.2
desal        ISBL actual  7,570,989  con S liberado  2,198,643  razón 3.4
nuclear      ISBL actual  2,022,996  con S liberado    797,191  razón 2.5
rankine      ISBL actual  7,039,875  con S liberado  2,911,092  razón 2.4
rankine [('P-101', 10.0, 0.03), ('B-101', 10.0, 10.07), ('TUR-101', 150.0, -2.65), ('CON-101', 180.0, -7.15)]
nuclear [('P-101', 10.0, 0.03), ('GV-101', 100.0, 8.5), ('TUR-101', 150.0, -2.1), ('CON-101', 180.0, -6.15)]
cement [('FH-101', 8000.0, 23.31), ('R-101', 25.0, 67.48), ('E-101', 200.0, -11.73), ('TK-103', 100.0, 0.0)]
air_sep [('K-101', 800.0, 7.76), ('E-101 posenfriador', 150.0, -3.39), ('PPU-101 prepurificación agregada', 30.0, -0.38), ('E-102 licuefacción externa', 250.0, -13.41)]
vapor rankine kg/s: 0.00317
```

### TAM-08 · En `quimpac`, el evaporador y el compresor de cloro son el 79 % del ISBL sin relación con su carga
- **Gravedad:** alta (#206 G3-10 media; #208 G3-13 media). Sube porque corregir solo E-501 deja el ISBL en menos de la mitad.
- **Estado en main:** vigente
- **PR abierto:** ninguno lo corrige; cambian la cifra: #230 (NPV de −176,6 M USD hoy y −69,3 M con 10 m²), #232 (ISBL de 48,86 M) y #220
  (48,35 M)
- **Otros PR que cambian la salida del fragmento, sin evaluar el efecto:** #192, #205.
- **Ejemplos:** `quimpac`
- **Dónde:** E-501 (evaporador de níquel) y K-301 (compresor de Cl₂ costeado en titanio).
- **Actual:** E-501 tiene 400 m² para 66,5 kW y cuesta 30,9 M USD, con una U implícita de 10 W/m²·K. K-301 tiene 500 kW
  para 1,6 kW y cuesta 7,1 M USD. El ISBL es de 48,3 M USD.
- **Esperado:** en E-501 bastan unos 4 m² con U = 1 000 W/m²·K, supuesto de las dos auditorías; el mínimo de la correlación
  es 10 m². Con 10 m² el ISBL cae a 19,2 M USD y el NPV pasa de −99,3 a −38,5 M USD, todavía INVIABLE.
  **Fuente:** A = Q/(U·ΔT) con vapor LP a 158,9 °C (CoolProp) y licor a 143 °C.
- **Efecto / Nota:** `ANALISIS_GRUPO3` ya dice que el equipo es de planta real y el caudal de laboratorio; aquí se
  identifican los dos equipos que lo explican. El material de K-301 es otro problema (TAM-25). El fragmento de #208 G3-13
  incluye estos dos equipos y está en TAM-06: aquí queda omitido.
Reproducción de #206 G3-10, con el preludio 6.3:

```python
d = L("quimpac"); r, x = R(d); print(x, cbm(r, "E-501", "K-301"), bl(r, "E-501", "K-301"))
dT = P("T", "P", 6.013e5, "Q", 0, "Water")-273.15-143; q = bl(r, "E-501")["E-501"]*1e3
print("dT", round(dT, 1), " U implicita", round(q/400/dT, 1), " A con U=1000", round(q/1000/dT, 1)); B(d, "E-501")["S"] = 10; print("E-501 = 10 m2", R(d)[1])
```

Salida en `main` `f47d5c8`:

```text
{'ISBL': 48.3, 'ingresos': 0.96, 'materias': 0.09, 'CUT': 0.015, 'VPN': -99.34, 'v': 'INVIABLE'} {'E-501': (400.0, 30914632), 'K-301': (500.0, 7093795)} {'K-301': 1.6, 'E-501': 66.5}
dT 15.9  U implicita 10.4  A con U=1000 4.2
E-501 = 10 m2 {'ISBL': 19.24, 'ingresos': 0.96, 'materias': 0.09, 'CUT': 0.015, 'VPN': -38.52, 'v': 'INVIABLE'}
```

### TAM-09 · En `nested_recycle`, un divisor de vapor se cuesta como un tanque de 436 m³ y es el 58 % del ISBL
- **Gravedad:** alta (#208 G1-20 media; #206 G2-10 media). Sube porque sin ese recipiente el ISBL baja a menos de la mitad.
- **Estado en main:** vigente
- **PR abierto:** ninguno lo corrige; cambian la cifra: #205 corrige la masa molar media y V-102 **sube** a 461,2 m³ y 2,33 M USD; #220 sube
  su CBM a 2,23 M. #192 toca R-101 de este ejemplo, no V-102
- **Ejemplos:** `nested_recycle`
- **Dónde:** V-102 (`splitter_active`), que solo reparte 54 150 t/año de `S-vap` (1,72 kg/s) entre purga y reciclo. Su S lo
  calcula el solver; no está fijado.
- **Actual:** S = 435,7 m³ y CBM de 2 197 116 USD, de un ISBL de 3 762 378 USD.
- **Esperado:** una te de tubería o, a lo más, un recipiente de pocos m³. V-101, que separa ese mismo vapor, mide 0,90 m³.
  El equipo del catálogo para repartir, `Splitter — flow divider`, costaría 1 808 USD con este caudal (en `parallel`
  cuesta 2 099 USD con 2,54 kg/s). **Fuente:** contradicción interna.
- **Efecto / Nota:** `size_vessel` da 5 minutos de residencia al caudal total, un criterio pensado para líquido, también
  cuando es gas. Con V-102 del tamaño de V-101 el ISBL bajaría a 1,59 M USD y el veredicto seguiría INVIABLE.
  **Difieren:** 208 mide casi 4 minutos (240 s) y 206 cita 5. Los dos son correctos: el dimensionador apunta a 300 s, pero
  usa ρ = 1,18 kg/m³, que sale de 25 °C (el `flash_T_K` por defecto) y de una masa molar de 28,9 g/mol promediada con
  fracciones másicas. A los 350 K reales y con M = 27,2 g/mol la densidad es 0,95 y el tiempo queda en 240 s.
Reproducción de #208 G1-20, con el preludio 8.1:

```python
r, S, B, U = sim('nested_recycle')
rho = 101300 * 0.0272 / (8.314 * 350); q = S['S-vap']['mass_flow'] * 1000 / (8760*3600) / rho   # M media 27,2 g/mol
e = {x['Tag']: x['CBM USD (2024)'] for x in r['costing']['equipment']}
print('V-101', B['V-101']['S'], 'V-102', B['V-102']['S'], 'm3; residencia s', B['V-102']['S'] / q, 'CBM', e['V-102'], 'de', r['costing']['isbl_usd'])
```

Salida en `main` `f47d5c8`:

```text
V-101 0.900938207047955 V-102 435.651133741914 m3; residencia s 240.24262230398205 CBM 2197115.692240925 de 3762378.3543432555
```

Reproducción de #206 G2-10:

```python
import json, flowsheet_model as fm, flowsheet_solver as fsv
def run(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
import equipment_costs as eq
fs, B, S = run("nested_recycle"); b = B["V-102"]; q = S["S-vap"].mass_flow*1000/31.536e6
print(f"V-102 S {b.S:.1f} m3, {q:.2f} kg/s de vapor, splitter_active {b.splitter_active}")
f = lambda *a: eq.bare_module_cost(*a, year_target=2024)["CBM"]
print(f"CBM recipiente {f(b.eq_type, b.S):.0f}; divisor {f('Splitter — flow divider', q):.0f}")
```

Salida en `main` `f47d5c8`:

```text
V-102 S 435.7 m3, 1.72 kg/s de vapor, splitter_active True
CBM recipiente 2197116; divisor 1808
```

### TAM-10 · En `penicillin`, un filtro de 40 m² para 0,11 m³/h es el 89 % del ISBL
- **Gravedad:** alta (#206 G4-16 media). Sube porque con el filtro mínimo el ISBL baja a menos de la mitad.
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `penicillin`; el mismo caso en `water_treat`, visto al unir
- **Dónde:** `penicillin` F-MICELIO, 40 m² para 1 000 t/año de caldo.
- **Actual:** pasan 0,003 m³ de caldo por m² y hora. El CBM es de 4 609 914 USD sobre un ISBL de 5 180 489.
- **Esperado:** con el flujo de diseño del propio repo, 1,5 m³/(m²·h), hacen falta 0,08 m². Con el mínimo de la
  correlación, 10 m², el CBM baja a 1 522 191 USD y el ISBL a 2,09 M USD: a esta escala el filtro de banda continuo no es
  el equipo adecuado. **Fuente:** `FILTER_BELT_FLUX_M3_M2_H`, `equipment_sizing.py`.
- **Efecto / Nota:** el veredicto sigue INVIABLE. `water_treat` F-101 tiene el mismo tipo, los mismos 40 m² y el mismo
  costo: el 86 % de su ISBL; con 10 m² bajaría de 5,34 a 2,26 M USD. 206 lo había dejado como no confirmado (NC-06) por
  falta de una carga hidráulica con fuente. El análisis del grupo 4 habla de escala chica, no del filtro, y #192 deja como
  están los S fijados.
Reproducción de #206 G4-16, con el preludio 6.4:

```python
d = L('penicillin'); o = R(d); q = 1000/8760
c = lambda o: [round(e['CBM USD (2024)']) for e in o['costing']['equipment'] if e['Tag'] == 'F-MICELIO'][0]
print('flujo', round(q/40, 4), 'm³/m²·h; área con 1,5:', round(q/1.5, 3), 'm²;', c(o), round(o['costing']['isbl_usd']))
for b in d['blocks'].values():
    if b['name'] == 'F-MICELIO': b['S'] = 10
print('con 10 m²:', c(R(d)))
```

Salida en `main` `f47d5c8`:

```text
flujo 0.0029 m³/m²·h; área con 1,5: 0.076 m²; 4609914 5180489
con 10 m²: 1522191
```

### TAM-11 · En `biodiesel`, el reactor de 30 m³ da 200 h de residencia y sostiene una conclusión falsa del documento
- **Gravedad:** alta (#208 G1-13 media; #206 G1-11 media). Sube porque el reactor es el 67 % del ISBL e invierte lo que el
  documento concluye sobre la viabilidad.
- **Estado en main:** vigente
- **PR abierto:** ninguno lo corrige; cambian la cifra: #230 (NPV de −7,48 M USD hoy y +1,20 M a escala ×10, todavía VIABLE) y #231 (−5,90 M
  y +2,67 M)
- **Otros PR que cambian la salida del fragmento, sin evaluar el efecto:** #220, #223, #224, #226, #232, #233.
- **Ejemplos:** `biodiesel`
- **Dónde:** R-101 y `docs/ANALISIS_GRUPO1_INTRODUCTORIOS.md`.
- **Actual:** R-101 (30 m³) recibe 1 130 t/año, unas 200 h de residencia, y cuesta 0,63 de 0,95 M USD de ISBL. El documento
  dice que «su reactor ya está en el techo del rango a escala piloto: no hay escala que sea a la vez viable y dentro de la
  envolvente validada», porque al multiplicar la producción por 10 escaló también el reactor a 300 m³.
- **Esperado:** la transesterificación alcalina se completa en cerca de 1 h a 60 °C con relación molar 6:1. Con 10 veces la
  producción, el mismo reactor de 30 m³ todavía da 20 h de residencia, y el NPV sale +2,26 M USD, VIABLE, sin salir del
  rango de costo del reactor. **Fuente:** Freedman y otros (1984), resumen [F8.1-4].
- **Efecto / Nota:** a la escala actual sigue INVIABLE (NPV −5,96 M USD) aunque se corrija el reactor: con 1 m³ el ISBL es
  0,42 M y el NPV −4,85 M. La inviabilidad viene de la escala, no del reactor. El caso ×10 mantiene iguales la mano de obra
  y los demás equipos, y la densidad de 870 kg/m³ es un supuesto. 206 llega al mismo reactor por otro camino: al liberar los
  S, el ISBL baja de 0,95 a 0,21 M USD y la baja viene sobre todo de R-101. El fragmento de #206 G1-11 está en TAM-14: aquí
  queda omitido.
Reproducción de #208 G1-13, con el preludio 8.1:

```python
def x10(d):
    L = d['streams']; L = L.values() if isinstance(L, dict) else L
    for s in L: s['mass_flow'] *= 10
    for o in d['opex_extras']: o['flowrate'] *= 10
for m in (None, x10):
    r, S, B, U = sim('biodiesel', m); q = S['S-1']['mass_flow'] * 1000 / 8760 / 870   # 870 kg/m3 supuesto
    print('R-101', B['R-101']['S'], 'm3; residencia h', round(30 / q), 'ISBL', round(r['costing']['isbl_usd']), 'NPV', round(r['economics']['NPV_usd']), r['economics']['veredicto'])
```

Salida en `main` `f47d5c8`:

```text
R-101 30.0 m3; residencia h 202 ISBL 948101 NPV -5959154 INVIABLE
R-101 30.0 m3; residencia h 20 ISBL 948101 NPV 2262830 VIABLE
```

### TAM-12 · En los siete ejemplos alimentarios, áreas y volúmenes fijados muy por encima del calor que transfieren
- **Gravedad:** alta (#208 G4-10 media; #206 G4-17 media). Sube porque en seis de los siete el ISBL mide el tamaño escrito y no
  el proceso: dimensionado, baja a menos de la mitad.
- **Estado en main:** vigente
- **PR abierto:** ninguno lo corrige; cambia la cifra #230: `bread` pasa a INVIABLE con sus tamaños actuales y a VIABLE con los dimensionados,
  así que con ese PR el tamaño sí decide un veredicto
- **Ejemplos:** `leche_gloria`, `pineapple`, `pasteurizer`, `bread`, `beer`, `penicillin`, `potato_chips`
- **Dónde:** intercambiadores, evaporadores, reactores y tanques con `S_locked`.
- **Actual y esperado:** áreas con los U y ΔT típicos de `equipment_sizing.py` (evaporador, 1 500 W/m²·K y 20 K; cabezal
  flotante, 500 W/m²·K y 40 K), e ISBL con los dimensionadores del repo:

| Ejemplo | Equipo: S fijado → área calculada | ISBL (M USD) |
|---|---|---|
| `leche_gloria` | EV-101: 150 → 8,1 m² (241,9 kW); EV-102: 120 → 5,5 m² (164,8 kW) | 10,27 → 2,40 |
| `pineapple` | EV-101: 40 → 0,8 m² (24,5 kW); EV-102: 30 → 0,75 m² | 4,07 → 1,57 |
| `pasteurizer` | E-101 y E-102: 60 → 0,4 m² (8,2 kW) | 0,37 → 0,30 |
| `bread` | H-101: 80 → 1,3 m²; E-101: 80 m² con duty 0 | 1,64 → 0,50 |
| `beer` | E-101: 50 → 0,1 m² | 1,45 → 0,22 |
| `penicillin` | E-101: 60 → 0,01 m² | 5,18 → 1,71 |
| `potato_chips` | sin intercambiador con S fijado en la medición; pesa TK-VAP, de 100 m³ | 0,72 → 0,13 |

- **Fuente:** A = Q/(U·ΔT) con constantes del repo y `equipment_sizing.auto_size_blocks`. No es una fuente externa.
- **Efecto / Nota:** los dos evaporadores de `leche_gloria` son el 80 % de su ISBL. Ningún veredicto cambia. Son
  estimaciones gruesas y no sirven como tamaño final: algunos volúmenes son inventario legítimo, como los 35 m³ del
  fermentador de `beer`, que dan unos 13 días. La decisión de fijar los S está documentada en
  `docs/AUDITORIA_SIZING_Y_PRESION.md`; esta desproporción no. El filtro que domina `penicillin` está en TAM-10.
Reproducción de #208 G4-10, con el preludio 8.4:

```python
import equipment_sizing as es
for k in ('leche_gloria','pineapple','pasteurizer','bread','beer','penicillin'):
    fs,r,B,S=R(k)
    for b in B.values():
        if b.S_locked and (b.eq_type.startswith('Heat') or 'Evap' in b.eq_type):
            a=abs(b.duty)*1e3/es.U_TYPICAL[b.eq_type]/es.DTLM_TYPICAL[b.eq_type]
            print(k,b.name,'S fijo',b.S,'A calc',round(a,2),'razon',round(b.S/a) if a else 'duty 0')
e=E('leche_gloria'); print('EV / ISBL',round(sum(q['CBM USD (2024)'] for q in e['costing']['equipment'] if q['Tag'].startswith('EV'))/e['summary']['ISBL'],2))
```

Salida en `main` `f47d5c8`:

```text
leche_gloria E-101 S fijo 80.0 A calc 2.21 razon 36
leche_gloria E-102 S fijo 60.0 A calc 0.22 razon 276
leche_gloria E-103 S fijo 60.0 A calc 0.46 razon 130
leche_gloria E-104 S fijo 30.0 A calc 0.2 razon 154
leche_gloria E-105 S fijo 30.0 A calc 0.31 razon 95
leche_gloria EV-101 S fijo 150.0 A calc 8.06 razon 19
leche_gloria EV-102 S fijo 120.0 A calc 5.49 razon 22
leche_gloria E-106 S fijo 50.0 A calc 0.0 razon duty 0
pineapple E-101 S fijo 30.0 A calc 0.37 razon 82
pineapple EV-101 S fijo 40.0 A calc 0.82 razon 49
pineapple EV-102 S fijo 30.0 A calc 0.75 razon 40
pasteurizer E-101 S fijo 60.0 A calc 0.41 razon 147
pasteurizer E-102 S fijo 60.0 A calc 0.41 razon 145
bread H-101 S fijo 80.0 A calc 1.27 razon 63
bread E-101 S fijo 80.0 A calc 0.0 razon duty 0
beer E-101 S fijo 50.0 A calc 0.11 razon 467
penicillin E-101 enfriamiento de caldo S fijo 60.0 A calc 0.01 razon 9511
EV / ISBL 0.8
```

Reproducción de #206 G4-17, con el preludio 6.4:

```python
import copy, equipment_sizing as es, flowsheet_model as fm, flowsheet_solver as fsv
for k in ('bread', 'beer', 'pasteurizer', 'potato_chips', 'penicillin', 'pineapple', 'leche_gloria'):
    d = L(k); fs = fm.Flowsheet.from_dict(d); fsv.solve(fs)
    for b in fs.blocks.values(): b.S_locked = False
    es.auto_size_blocks(fs); d2 = copy.deepcopy(d)
    for i, b in d2['blocks'].items(): b['S'] = fs.blocks[int(i)].S
    a, c = R(d), R(d2)
    print(k, round(a['costing']['isbl_usd']/1e6, 2), '->', round(c['costing']['isbl_usd']/1e6, 2), 'M USD;', a['economics']['veredicto'], '->', c['economics']['veredicto'])
```

Salida en `main` `f47d5c8`:

```text
bread 1.64 -> 0.5 M USD; VIABLE -> VIABLE
beer 1.45 -> 0.22 M USD; VIABLE -> VIABLE
pasteurizer 0.37 -> 0.3 M USD; INVIABLE -> INVIABLE
potato_chips 0.72 -> 0.13 M USD; INVIABLE -> INVIABLE
penicillin 5.18 -> 1.71 M USD; INVIABLE -> INVIABLE
pineapple 4.07 -> 1.57 M USD; INVIABLE -> INVIABLE
leche_gloria 10.27 -> 2.4 M USD; INVIABLE -> INVIABLE
```

### TAM-13 · Los hornos de `hda` y `cdu` se fijan muy por encima de su carga y son el 60 % del ISBL
- **Gravedad:** media (#208 G1-12 media; #206 G1-11 media)
- **Estado en main:** cambió: en `hda` la carga de F-101 pasó de 406,9 a 515,5 kW y el ISBL de 9,70 a 9,65 M USD con la
  corrección de fases de #197. El defecto sigue.
- **PR abierto:** ninguno lo corrige; cambian la cifra: #230 (NPV de `hda` −36,2 M USD hoy y −30,6 M corregido; `cdu` +6,9 M y +10,0 M), #220
  (ISBL de `hda` 12,65 M), #232 (9,92 M), #224 (carga de `hda` F-101 de 513,1 kW) y #226 (NPV de `hda` −20,8 M)
- **Otros PR que cambian la salida del fragmento, sin evaluar el efecto:** #223, #233.
- **Ejemplos:** `hda`, `cdu`
- **Dónde:** F-101 en los dos.
- **Actual:** `hda` F-101 tiene S = 5 000 kW para 515,5 kW (9,7 veces; antes 12,3) y cuesta 5,77 de 9,65 M USD de ISBL.
  `cdu` F-101 tiene S = 8 000 kW para 2 167,7 kW (3,7 veces) y cuesta 3,35 de 5,59 M USD.
- **Esperado:** un horno se dimensiona por su calor absorbido con un margen moderado. En `hda`, con S = 1 000 kW, que es el
  mínimo de la correlación y todavía 1,9 veces la carga, el ISBL baja a 8,12 M USD y el NPV sube 3,2 M USD, de −20,8 a
  −17,6 (sigue INVIABLE). En `cdu`, con S = 2 168 kW, el ISBL baja a 4,50 M USD y el NPV sube 1,86 M USD, de 13,1 a 15,0.
  **Fuente:** contradicción interna, `equipment_sizing.py` sobre los mismos duties.
- **Efecto / Nota:** `ANALISIS_GRUPO1` habla de escala, no de sobredimensionado. El mismo patrón, ya declarado en general por
  `ANALISIS_GRUPO2`, aparece en F-101 de `smr_eq` (8 000 kW para 147), `ethane_pfr` (3 000 para 49,8) y `haber_rec` (5 000
  para 222), según la comprobación de 206. El fragmento de #206 G1-11 está en TAM-14: aquí queda omitido.
Reproducción de #208 G1-12, con el preludio 8.1:

```python
for k, S1 in (('hda', 1000.0), ('cdu', 2168.0)):
    for m in (None, lambda d: val(d, 'blocks', 'F-101', 'S', S1)):
        r, S, B, U = sim(k, m); print(k, B['F-101']['S'], round(B['F-101']['duty_kW'], 1), round(r['costing']['isbl_usd']), round(r['economics']['NPV_usd']))
```

Salida en `main` `f47d5c8`:

```text
hda 5000.0 515.5 9650113 -20797586
hda 1000.0 515.5 8117191 -17589310
cdu 8000.0 2167.7 5589429 13140686
cdu 2168.0 2167.7 4500548 14998107
```

### TAM-14 · Los intercambiadores del grupo 1 tienen áreas fijadas muy por encima de su carga
- **Gravedad:** media (#208 G1-22 media; #206 G1-11 media)
- **Estado en main:** cambió: solo en `hda`, donde E-101 pasó de 220,0 a 111,4 kW; el defecto sigue en todos.
- **PR abierto:** ninguno lo corrige; cambian la cifra: #226 (cargas de `hda` E-102, `ammonia` E-102 y `ethanol`), #233 (`ammonia` E-102 a
  570,7 kW), #223 (`ethanol`), #224 (`ethanol` E-102 necesita 12,3 m² con U = 100, no 7,8), #232 (`ammonia` E-102 y `cdu` E-101
  se dimensionan en 10 m²) y #220 (ISBL de `hda` 12,65 M USD y `ammonia` 34,06 M)
- **Ejemplos:** `hda`, `distillation`, `ammonia`, `ethanol`, `cdu`, `methanol`, `biodiesel`
- **Dónde y actual:** área fijada, área con un U bajo a propósito (100 W/m²·K, supuesto de 208) y área del dimensionador del
  repo, que nunca baja de 10 m², el mínimo de la correlación:

| Ejemplo · equipo | Carga (kW) | S fijado (m²) | Con U = 100 (m²) | Dimensionador (m²) |
|---|---:|---:|---:|---:|
| `distillation` E-101 | 34,4 | 120 | 3,4 | 10 |
| `distillation` E-102 | 73,2 | 90 | 30,5 | 10 |
| `distillation` E-103 | 19,1 | 85 | — | 10 |
| `methanol` E-103 | — | 140 | 6,9 | — |
| `ethanol` E-101 | 82,1 | 160 | — | 10 |
| `ethanol` E-102 | 17,9 | 120 | 7,8 | 10 |
| `ethanol` E-103 | 47,0 | 100 | — | 10 |
| `biodiesel` E-101 | 0,7 | 60 | 0,4 | — |
| `hda` E-101, E-102 y E-103 | 111,4, 527,6 y 111,3 | 250, 180 y 160 | — | 10, 10 y 10 |
| `ammonia` E-101 y E-102 | 268,3 y 635,7 | 220 y 300 | — | 10 y 31,8 |
| `cdu` E-101, E-102 y E-103 | 1 090,0, 277,2 y 340,8 | 400, 250 y 180 | — | 54,5, 13,7 y 17,2 |
| `cdu` E-104T y E-105T | 305,1 y 324,3 | 220 y 200 | — | 10 y 10 |

- **Esperado:** A = Q/(U·ΔTlm) del orden de la tabla. **Fuente:** cálculo de 208 con sus temperaturas (vapor a 159 °C o agua
  de 30 a 45 °C) y `equipment_sizing.py` en 206.
- **Efecto / Nota:** al liberar todos los S, no solo los de los intercambiadores, el ISBL baja así, en M USD: `hda`
  9,65 → 5,75; `distillation` 1,06 → 0,44; `ammonia` 7,38 → 3,96; `ethanol` 2,77 → 0,55; `cdu` 5,59 → 4,43; `biodiesel`
  0,95 → 0,21. Ese total deja reactores casi sin residencia, pone a cero E-104 y TK-104 de `hda` y sube K-101 a su mínimo
  de 450 kW. Con otra forma de liberarlos, `S_locked = False` sin borrar el S, `hda` baja solo a 7,08 M USD: los equipos
  sin dimensionador o sin carga conservan su tamaño.
  **Difieren:** en `distillation` E-102, 208 pide 30,5 m² y 206, 10 m². Es la U: 100 W/m²·K contra la típica del repo, y no
  un error. 206 dice que en `biodiesel` ningún intercambiador pasa su filtro, y 208 señala E-101. También es compatible: el
  filtro compara con el mínimo de 10 m² (60/10 = 6, menos que 7) y no con el área necesaria de 0,4 m².
Reproducción de #208 G1-22, con el preludio 8.1:

```python
from math import log
def A(q, a, b): return q * 1000 / 100 / ((a - b) / log(a / b) if abs(a - b) > 1e-6 else a)
# T caliente (entrada, salida) y T fria (entrada, salida): vapor LP 159 C o agua 30-45 C; U = 100 W/m2K
for k, b, h1, h2, c1, c2 in (('distillation','E-101',159,159,25,85), ('distillation','E-102',81,45,30,45), ('methanol','E-103',60,45,30,45), ('ethanol','E-102',78.3,45,30,45), ('biodiesel','E-101',60,50,30,45)):
    r, S, B, U = sim(k); print(k, b, 'S', B[b]['S'], 'm2; necesita', round(A(abs(B[b]['duty_kW']), h1 - c2, h2 - c1), 2))
r, S, B, U = sim('distillation'); print([(e['Tag'], e['Type'], round(e['CBM USD (2024)'])) for e in r['costing']['equipment'] if e['Tag'] == 'E-103'], B['E-103']['duty_kW'], r['costing']['isbl_usd'])
```

Salida en `main` `f47d5c8`:

```text
distillation E-101 S 120.0 m2; necesita 3.4
distillation E-102 S 90.0 m2; necesita 30.53
methanol E-103 S 140.0 m2; necesita 6.85
ethanol E-102 S 120.0 m2; necesita 7.82
biodiesel E-101 S 60.0 m2; necesita 0.41
[('E-103', 'Heat exch. — kettle reboiler', 548416)] -19.122689044563845 1064182.2936537256
```

Reproducción de #206 G1-11:

```python
import json, simulate_engine as se
def costos(k,libre):
    d=json.load(open(f'data/examples/{k}.json'))
    if libre:
        for b in d['blocks'].values(): b['S_locked']=False; b['S']=0.0
    c=se.simulate(d,run_economics=True)['costing']
    return c['isbl_usd']/1e6,{q['Tag']:q for q in c['equipment']}
for k in ('hda','distillation','ammonia','ethanol','cdu','biodiesel'):
    (i,a),(j,l)=costos(k,0),costos(k,1)
    print(k,'ISBL %.2f -> %.2f M' % (i,j),[(t,round(abs(q['Duty [kW]']),1),'kW',q['Size S'],'->',round(l[t]['Size S'],1),q['Unit']) for t,q in a.items() if ('Heat' in q['Type'] or 'heater' in q['Type']) and 'WHB' not in q['Type'] and l[t]['Size S'] and q['Size S']>7*l[t]['Size S'] or t=='F-101'])
```

Salida en `main` `f47d5c8`:

```text
hda ISBL 9.65 -> 5.75 M [('E-101', 111.4, 'kW', 250.0, '->', 10.0, 'm²'), ('E-102', 527.6, 'kW', 180.0, '->', 10.0, 'm²'), ('E-103', 111.3, 'kW', 160.0, '->', 10.0, 'm²'), ('F-101', 515.5, 'kW', 5000.0, '->', 1000.0, 'kW')]
distillation ISBL 1.06 -> 0.44 M [('E-101', 34.4, 'kW', 120.0, '->', 10.0, 'm²'), ('E-102', 73.2, 'kW', 90.0, '->', 10.0, 'm²'), ('E-103', 19.1, 'kW', 85.0, '->', 10.0, 'm²')]
ammonia ISBL 7.38 -> 3.96 M [('E-101', 268.3, 'kW', 220.0, '->', 10.0, 'm²'), ('E-102', 635.7, 'kW', 300.0, '->', 31.8, 'm²')]
ethanol ISBL 2.77 -> 0.55 M [('E-101', 82.1, 'kW', 160.0, '->', 10.0, 'm²'), ('E-102', 17.9, 'kW', 120.0, '->', 10.0, 'm²'), ('E-103', 47.0, 'kW', 100.0, '->', 10.0, 'm²')]
cdu ISBL 5.59 -> 4.43 M [('E-101', 1090.0, 'kW', 400.0, '->', 54.5, 'm²'), ('E-102', 277.2, 'kW', 250.0, '->', 13.7, 'm²'), ('E-103', 340.8, 'kW', 180.0, '->', 17.2, 'm²'), ('E-104T', 305.1, 'kW', 220.0, '->', 10.0, 'm²'), ('E-105T', 324.3, 'kW', 200.0, '->', 10.0, 'm²'), ('F-101', 2167.7, 'kW', 8000.0, '->', 2167.7, 'kW')]
biodiesel ISBL 0.95 -> 0.21 M []
```

### TAM-15 · Cuatro ejemplos usan un rehervidor kettle para enfriar el producto con agua
- **Gravedad:** media (#208 G1-22 media; #208 G2-16 media; #208 G5-13 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno lo corrige; cambian la cifra #232 (ISBL de `acetic` 3,21 M USD) y #220 (6,57 M). El ahorro de 387 597 USD en
  `acetic` es el mismo
- **Otros PR que cambian la salida del fragmento, sin evaluar el efecto:** #223, #224, #226.
- **Ejemplos:** `distillation`, `dist_eth_az`, `acetic`; al unir se encontró también `ethanol`
- **Dónde y actual:** E-103 en los cuatro, del tipo `Heat exch. — kettle reboiler`:

| Ejemplo | Servicio | Área (m²) | CBM kettle (USD) | CBM cabezal flotante (USD) | ISBL (M USD) |
|---|---|---:|---:|---:|---|
| `distillation` | fondo de 109 a 45 °C, 19,1 kW | 85 | 548 416 (52 %) | 156 900 | 1,06 → 0,67 |
| `dist_eth_az` | fondo de 100 a 45 °C, 63,9 kW | 110 | 717 582 (47 %) | 174 601 | 1,53 → 0,99 |
| `acetic` | producto de 118 a 60 °C, 7,6 kW | 80 | 551 354 (19 %) | 163 758 | 2,93 → 2,54 |
| `ethanol` | enfriamiento, 47,0 kW | 100 | 647 968 (23 %) | 167 476 | 2,77 → 2,29 |

- **Esperado:** un enfriador líquido-líquido. La tabla da su costo con la misma área y la correlación del repo; con el área
  que la carga necesita bajaría más (TAM-14). **Fuente:** correlaciones de costo del repo.
- **Efecto / Nota:** ningún veredicto cambia. En `dist_eth_az` el nombre sugiere que E-103 quiso ser el rehervidor de T-101,
  que falta; ese faltante es el hallazgo #208 G2-06, de otro paquete. `hno3` E-201 también es un kettle que enfría, pero
  hace de caldera de recuperación (gas de 900 a 400 °C) y `docs/sinnott_whb_addition_2026-05.md` lo declara.
  El fragmento de #208 G1-22 está en TAM-14: aquí queda omitido.
Reproducción de #208 G2-16, con el preludio 8.2:

```python
import equipment_costs as ec
fs, B, s = L("dist_eth_az"); b = B["E-103"]; c = se._costing(fs); u = [x for x in c["utilities_summary"] if x[0] == "E-103"]
cb = [e["CBM USD (2024)"] for e in c["equipment"] if e["Tag"] == "E-103"][0]
print(b.eq_type, "enfria", s["S-fondo-liq"].temperature, "->", s["S-bottom"].temperature, "C, duty", b.duty, u, "CBM", round(cb), "=", round(100*cb/c["isbl_usd"]), "% del ISBL")
print("floating head de la misma area:", round(ec.bare_module_cost("Heat exch. — floating head", b.S, year_target=2024)["CBM"]))
```

Salida en `main` `f47d5c8`:

```text
Heat exch. — kettle reboiler enfria 100 -> 45 C, duty -63.903157346773966 [['E-103', 'cooling_water', 'tm', 31988.094763299425, 9596.428428989828]] CBM 717582 = 47 % del ISBL
floating head de la misma area: 174601
```

Reproducción de #208 G5-13:

```python
import examples_registry as er, flowsheet_solver as fsv, capex
for t in (None, "Heat exch. \u2014 floating head"):
    fs = er.load_example("acetic"); b = [b for b in fs.blocks.values() if b.name == "E-103"][0]
    if t: b.eq_type = t
    fsv.solve(fs); print(b.eq_type, round(b.duty, 1), "kW; ISBL", round(capex.compute_fci(fs)["sum_cbm"]))
```

Salida en `main` `f47d5c8`:

```text
Heat exch. — kettle reboiler -7.6 kW; ISBL 2926338
Heat exch. — floating head -7.6 kW; ISBL 2538741
```

### TAM-16 · En `ethane_pfr` se cuestan 80 m³ para un reactor que la cinética resuelve con 0,05 m³
- **Gravedad:** media (#208 G2-13 media; #206 G2-07 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `ethane_pfr`
- **Dónde:** R-101, con S = 80 m³ fijado y `reactor_volume_L` = 50 L en el mismo bloque.
- **Actual:** la razón entre los dos volúmenes es 1 600. El CBM es de 426 760 USD para un recipiente enchaquetado de 80 m³,
  que además está fuera del rango de la correlación (0,1 a 35 m³). Con 80 m³ el gas estaría unos 18 minutos a 827 °C.
- **Esperado:** el mismo volumen en costo y en cinética: 0,05 m³, que dan 0,69 s. En el mínimo de la correlación, 0,1 m³, el
  CBM es de unos 3 400 USD. **Fuente:** contradicción interna del bloque.
- **Efecto / Nota:** es el 7 % del ISBL (6,22 → 5,80 M USD). El análisis de julio dice en general que los S son «de
  demostración», pero no señala los dos volúmenes. #192 trata el rango, no esto.
Reproducción de #208 G2-13, con el preludio 8.2:

```python
import equipment_costs as ec
fs, B, s = L("ethane_pfr"); b = B["R-101"]
print("volumen de la cinetica", b.reactor_volume_L/1000, "m3 | S costeado", b.S, "m3 | razon", b.S*1000/b.reactor_volume_L)
print("CBM con S = 80:", round(ec.bare_module_cost(b.eq_type, b.S, year_target=2024)["CBM"]), "| con el minimo de la correlacion 0,1 m3:", round(ec.bare_module_cost(b.eq_type, .1, year_target=2024)["CBM"]))
```

Salida en `main` `f47d5c8`:

```text
volumen de la cinetica 0.05 m3 | S costeado 80.0 m3 | razon 1600.0
CBM con S = 80: 426760 | con el minimo de la correlacion 0,1 m3: 3438
```

Reproducción de #206 G2-07:

```python
import json, flowsheet_model as fm, flowsheet_solver as fsv
def run(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
fs, B, S = run("ethane_pfr"); b = B["R-101"]; s = S["S-cracked"]
M = dict(ethane=30.07, ethylene=28.054, hydrogen=2.016)
n = s.mass_flow*1e6/31.536e6*sum(w/M[c] for c, w in s.composition.items()); q = n*8.314*1100/(s.pressure_bar*1e5)
print("S", b.S, "m3; reactor_volume_L", b.reactor_volume_L, "->", b.S*1000/b.reactor_volume_L, "veces")
print(f"caudal de salida {q:.4f} m3/s; residencia {b.reactor_volume_L/1000/q:.2f} s contra {b.S/q/60:.1f} min")
```

Salida en `main` `f47d5c8`:

```text
S 80.0 m3; reactor_volume_L 50.0 -> 1600.0 veces
caudal de salida 0.0727 m3/s; residencia 0.69 s contra 18.3 min
```

### TAM-17 · Ninguna columna usa `size_tower`: `sidedraw` cuesta una torre de 0,59 m³
- **Gravedad:** media (#206 G2-13 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno lo corrige; #216 y #225 cambian la cifra: `size_tower` daría 5,34 m³, pero la columna sigue sin usarlo. #220 mueve
  la altura de la torre a una función aparte sin cambiar qué dimensionador se llama
- **Ejemplos:** `sidedraw`; la causa alcanza a toda columna sin S fijado
- **Dónde:** T-101 de `sidedraw`, 50 000 t/año de metanol, etanol y agua en tres cortes.
- **Actual:** S = 0,595 m³ y CBM de 20 623 USD, que equivalen a 5 minutos de alimentación líquida.
- **Esperado:** el dimensionador de columnas del repo da 4,98 m³, 8,4 veces más, y aun así es corto porque toma la
  alimentación líquida como si fuera el vapor de la columna. **Fuente:** contradicción interna del repo.
- **Efecto / Nota:** `Tower (column shell)` tiene la categoría `Vessels`, así que `SIZER_BY_CAT` llama a `size_vessel`. Ningún
  equipo del catálogo llega a `size_tower`. Con 4,98 m³ el CBM sube a 59 576 USD y el ISBL del ejemplo se duplica, de 0,037 a
  0,076 M USD; el NPV apenas se mueve, de −4,28 a −4,37 M USD, y por eso queda en media.
Reproducción de #206 G2-13:

```python
import json, flowsheet_model as fm, flowsheet_solver as fsv
def run(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
import equipment_sizing as es, equipment_costs as eq
fs, B, S = run("sidedraw"); b = B["T-101"]
print("categoria", eq.EQUIPMENT_DATA[b.eq_type]["categoria"], "| S", round(b.S, 3), "| size_vessel", round(es.size_vessel(b, fs), 3), "| size_tower", round(es.size_tower(b, fs), 2))
print("equipos con categoria Towers:", [n for n, d in eq.EQUIPMENT_DATA.items() if d["categoria"] == "Towers"], "| por eq_type:", [n for n, f in es.SIZER_BY_EQTYPE.items() if f is es.size_tower])
```

Salida en `main` `f47d5c8`:

```text
categoria Vessels | S 0.595 | size_vessel 0.595 | size_tower 4.98
equipos con categoria Towers: [] | por eq_type: []
```

### TAM-18 · La torre de tiro natural de `cw_natural` se dimensiona con el caudal de aire y no con el de agua
- **Gravedad:** media (#208 G6-08 media; #206 G5-13 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno. #192 toca SP-301 de este ejemplo, no la torre
- **Ejemplos:** `cw_natural`, `cw_loop`
- **Dónde:** CT-301 y CT-101.
- **Actual:** CT-301 tiene S = 10 MW, el mínimo de la correlación. `size_cooling_tower` toma la entrada de mayor caudal, que es
  el aire (8,0 Mt/año, de 25 a 33 °C), le aplica el Cp del agua, obtiene 8,48 MW y lo sube al mínimo.
- **Esperado:** 11,9 MW, el calor que pierden 5,6 Mt/año de agua entre 43 y 27 °C. El Cp pasa de 1,29 a 1,47 M USD y el CBM de
  4,53 a 5,13 M USD (+13 %). **Fuente:** m·Cp·ΔT a mano (11,88 MW) y CoolProp (11,87 MW). El balance global de la torre
  cierra: 12,33 MW del lado del agua (IF97) contra 12,31 MW del lado del aire húmedo (CoolProp).
- **Efecto / Nota:** en `cw_loop` el error queda oculto por el piso de 1 MW: su agua (100 000 t/año, de 53 a 28 °C) entrega
  unos 0,33 MW, así que el costo no cambia.
  **Difieren:** en la causa. 206 dice que el dimensionador suma los usuarios que compran agua externa (E-301 a E-303,
  2,1 MW); 208, que toma el aire. Se sostiene 208: el código elige `max(ins)` por caudal, y al llamarlo sobre el caso
  resuelto devuelve 8,483 MW. Los 2,1 MW son la suma real de esos usuarios, pero la función no los usa.
Reproducción de #208 G6-08:

```python
import examples_registry as er,flowsheet_solver as F,equipment_sizing as es,equipment_costs as ec
fs=er.load_example('cw_natural');F.solve(fs)
b=next(b for b in fs.blocks.values() if b.name=='CT-301');q=5.6e6/31536*4.18*(43-27)/1000
print(b.S,es.size_cooling_tower(b,fs),q)
print([ec.purchased_cost(b.eq_type,s,year_target=2023)['Cp_target'] for s in(10,q)])
```

Salida en `main` `f47d5c8`:

```text
10 8.483003551496703 11.876204972095382
[1294666.6422029221, 1467210.0265744468]
```

Reproducción de #206 G5-13:

```python
import examples_registry as er, flowsheet_solver as fz, equipment_costs as ec, CoolProp.CoolProp as CP
fs=er.load_example('cw_natural'); fz.solve(fs); S={s.name:s for s in fs.streams.values()}
ct=[b for b in fs.blocks.values() if b.name=='CT-301'][0]
print('entradas a CT-301:',[(s.name,round(s.mass_flow)) for s in fs.streams.values() if s.dst==ct.id])
ev=S['S-humid-air'].mass_flow-S['S-natural-air'].mass_flow; pu=S['S-purga'].mass_flow
print('agua fria %.0f  evaporacion %.0f  purga %.0f  reposicion faltante %.0f t/a'%(S['S-fria'].mass_flow,ev,pu,ev+pu))
h=lambda t:CP.PropsSI('H','T',t+273.15,'P',1.1e5,'Water')/1e3
q=5.6e6/31536*(h(43)-h(27))/1e3; c=lambda s:ec.bare_module_cost(ct.eq_type,s,year_target=2024)['CBM']
print('S motor %g MW, carga %.2f MW; CBM %.0f -> %.0f USD'%(ct.S,q,c(ct.S),c(q)))
```

Salida en `main` `f47d5c8`:

```text
entradas a CT-301: [('S-retorno-p', 5600000), ('S-natural-air', 8000000)]
agua fria 5406559  evaporacion 126241  purga 67200  reposicion faltante 193441 t/a
S motor 10 MW, carga 11.87 MW; CBM 4531333 -> 5134825 USD
```

### TAM-19 · El compresor axial se cuesta a 3 000 kW cuando pide 3 490
- **Gravedad:** media (#208 G6-23 media)
- **Estado en main:** vigente
- **PR abierto:** #192 lo corrige: S = 3 489 kW y CBM de 3 566 080 USD. No se une limpio con `main` (conflicto en `flowsheet_solver.py`), así
  que se midió en su propia rama. #227 cambia la cifra: con el Cp del argón corregido la potencia es de 3 478 kW
- **Ejemplos:** `axial_compressor`
- **Dónde:** K-101, el único equipo con costo del ejemplo.
- **Actual:** S = 3 000 kW, el tope de la correlación, y CBM de 3,26 M USD, para una potencia de 3 489,7 kW. El recorte es
  silencioso.
- **Esperado:** S = 3 490 kW. Con la regla de los seis décimos que propone #192, el CBM es de unos 3,57 M USD (+9,5 %).
  **Fuente:** cálculo propio de 208 con esa regla.
- **Efecto / Nota:** ya conocido: es el caso que motivó #192.
Reproducción de #208 G6-23:

```python
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/axial_compressor.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
print(B['K-101']['S'],B['K-101']['duty_kW'],Q['K-101']['CBM USD (2024)'],Q['K-101']['CBM USD (2024)']*(B['K-101']['duty_kW']/3000)**.6)
```

Salida en `main` `f47d5c8`:

```text
3000.0 3489.700140295368 3256988.6894565304 3566287.604721717
```

### TAM-20 · Las calderas de recuperación se cuestan con un caudal que no es el vapor que producen
- **Gravedad:** media (#208 G1-19 media; #206 G1-18 baja; #206 G3-14 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno lo corrige; #226 cambia la cifra: `methanol` E-102 genera 206 kg/h, casi los 200 fijados, y `talara` E-HTF, 1 187.
  La coincidencia de `methanol` es casual: el S sigue escrito a mano
- **Ejemplos:** `cdu`, `methanol`, `talara`
- **Dónde y actual:** S fijado en kg/h de vapor, contra el vapor que el propio ejemplo exporta:

| Ejemplo · equipo | S (kg/h) | Vapor generado (kg/h) |
|---|---:|---:|
| `cdu` E-104 | 220 | 307 |
| `cdu` E-105 | 200 | 712 |
| `methanol` E-102 | 200 | 446 |
| `talara` E-HTD | 250 | 3 156 |
| `talara` E-HTF | 200 | 866 |
| `talara` E-RCA | 250 | 4 820 |

- **Esperado:** S igual al vapor generado. **Fuente:** contradicción interna.
- **Efecto / Nota:** en `cdu` y `methanol`, 220, 200 y 200 coinciden con las áreas en m² de E-104T, E-105T y E-102T. Las dos
  auditorías infieren que un área se leyó como caudal al cambiar el tipo de equipo. Todos los S están por debajo del mínimo
  de la correlación de Sinnott (5 000 kg/h), lo que `ANALISIS_GRUPO1` ya anota; lo nuevo es que S contradice al vapor. Los
  446 kg/h de `methanol` están inflados por #208 G1-05, de otro paquete. En `talara`, usar el caudal real sube las tres
  calderas de 0,22 a 0,95 M USD. Al unir se midieron las demás: `ethane_pfr` E-102 (200 contra 16 kg/h), `ethylene_crk`
  E-102 (200 contra 96), `cement` E-101 (200 contra 18), `sulfuric` E-101 (80 contra 23), `haber_rec` E-102 (50 contra 9),
  `hda_full` E-102 (900 contra 110) y `smr_eq` E-101 (400 contra 457). Solo coinciden `reformer_whb` E-201 y `talara`
  E-FLEXIGAS. Queda en media por los casos de `talara`. El fragmento de #206 G3-14 está en TAM-06: aquí queda omitido.
Reproducción de #208 G1-19, con el preludio 8.1:

```python
for k, L in (('cdu', ('E-104', 'E-105')), ('methanol', ('E-102',))):
    r, S, B, U = sim(k)
    for b in L: print(k, b, 'S =', B[b]['S'], 'kg/h; genera', round(U[b][3] * 1000 / 8760), 'kg/h;', b + 'T' , 'S =', B[b + 'T']['S'], 'm2')
```

Salida en `main` `f47d5c8`:

```text
cdu E-104 S = 220.0 kg/h; genera 307 kg/h; E-104T S = 220.0 m2
cdu E-105 S = 200.0 kg/h; genera 712 kg/h; E-105T S = 200.0 m2
methanol E-102 S = 200.0 kg/h; genera 446 kg/h; E-102T S = 200.0 m2
```

Reproducción de #206 G1-18:

```python
import examples_registry as r, flowsheet_solver as f
def caso(k):
    fs=r.load_example(k); f.solve(fs)
    return {s.name:s for s in fs.streams.values()},{b.name:b for b in fs.blocks.values()},fs
import flowsheet_export as x
for k,L in (('methanol',['E-102']),('cdu',['E-104','E-105'])):
    s,b,fs=caso(k)
    for q in x.compute_utilities_from_duties(fs)[1]:
        if q[0] in L: print(k,q[0],'S costeado =',b[q[0]].S,'kg/h; vapor exportado = %.0f kg/h' % (q[3]*1000/8760))
```

Salida en `main` `f47d5c8`:

```text
methanol E-102 S costeado = 200.0 kg/h; vapor exportado = 446 kg/h
cdu E-104 S costeado = 220.0 kg/h; vapor exportado = 307 kg/h
cdu E-105 S costeado = 200.0 kg/h; vapor exportado = 712 kg/h
```

### TAM-21 · Equipos entre 500 y 900 °C se cuestan en acero al carbono
- **Gravedad:** media (#208 G1-17 media; #208 G3-16 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `hda`, `hda_full`, `hno3`, `talara`; al unir, también `cement`, `ethane_pfr`, `ethylene_crk`, `glass`,
  `rankine`, `reformer_whb`, `smr_eq` y `sulfuric`
- **Dónde:** `hda` R-101 (626,85 °C, 25 bar, con H₂), F-101 (salida a 600 °C) y E-102 (entrada a 620 °C); `hda_full` R-101
  (640 °C, 30 bar, H₂), E-101 y F-101; `hno3` R-202 y E-201 (900 °C; R-201, a la misma temperatura, sí es SS304); `talara`
  R-SMR y R-WGS (entrada a 850 °C), R-GAS-FCK y E-FLEXIGAS (900 °C), R-FCC, R-FCK y TK-209 (600 °C).
- **Actual:** todos salen en CS con F_M = 1.
- **Esperado:** acero aleado o inoxidable, o un revestimiento refractario declarado, con su factor de material. `methanol` y
  `ammonia` ya usan SS304. **Fuente:** sobre 427 °C (800 °F) el acero al carbono puede grafitizarse con exposición
  prolongada [F8.1-7] [F8.3-5]. Con hidrógeno hay además un límite por ataque (curvas de Nelson, API 941), que ninguna
  auditoría pudo abrir.
- **Efecto / Nota:** la heurística `suggested_material` mira la composición y la presión, nunca la temperatura, y sin una
  especie corrosiva devuelve CS. El ISBL de estos equipos queda subestimado; no se calculó cuánto. Para los **hornos** el CS
  es deliberado: el código explica que la aleación solo va en los tubos y queda implícita en el F_BM. El defecto claro son
  los reactores e intercambiadores. El modelo de bloque no tiene un campo `material`, así que un material escrito en el JSON
  se ignora. La lista de abajo es un barrido de los 66 ejemplos con el umbral de 427 °C: son candidatos a revisar, porque
  en calderas y equipos de sólidos el refractario puede justificar la carcasa de CS. 206 había dejado como no confirmados
  varios de ellos (N3 en `hda`, NC-1 en `smr_eq` y `ethane_pfr`, NC-4 en `ethylene_crk` y `sulfuric`, entre otros) por falta
  de una fuente de temperatura máxima, que aquí aporta 208.
Reproducción de #208 G1-17, con el preludio 8.1:

```python
r, S, B, U = sim('hda')
for e in r['costing']['equipment']:
    if e['Tag'] in ('R-101', 'F-101', 'E-102'): print(e['Tag'], e['Material'], 'FM', e['FM'], 'T_op', e['T_op [°C]'], 'P', e['P_op [bar]'])
print('S-3', S['S-3']['temperature_C'], 'S-4', S['S-4']['temperature_C'])
```

Salida en `main` `f47d5c8`:

```text
E-102 CS FM 1.0 T_op 335.0 P 25.0
F-101 CS FM 1.0 T_op 322.5155002161971 P 25.0
R-101 CS FM 1.0 T_op 626.85 P 25.0
S-3 600.0 S-4 620.0
```

Reproducción de #208 G3-16, con el preludio 8.3:

```python
for k in ("hda_full", "hno3", "talara"):
    fs, s, b = L(k); m = {r["Tag"]: r["Material"] for r in fx.collect_equipment_rows(fs)}
    print(k, [(x.name, round(max(t))) for x in b.values() if (t := [y.temperature for y in s.values() if x.id in (y.src, y.dst)]) and max(t) >= 540 and m.get(x.name) == "CS"])
```

Salida en `main` `f47d5c8`:

```text
hda_full [('E-101', 640), ('F-101', 620), ('R-101', 640)]
hno3 [('E-201', 900), ('R-202', 900)]
talara [('R-FCC', 600), ('TK-209', 600), ('R-FCK', 600), ('R-SMR', 850), ('R-GAS-FCK', 900), ('E-FLEXIGAS', 900), ('R-WGS', 850)]
```

Comprobación al unir (T máxima o mínima, en °C, de las corrientes de cada equipo costeado en CS):

```python
import json, os, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
for k in sorted(json.load(open("data/examples/_golden.json"))):
    d = json.load(open(f"data/examples/{k}.json")); r = se.simulate(d, run_economics=True)
    ids = {b["id"]: b["name"] for b in d["blocks"].values()}
    T = {}
    L = d["streams"]; L = L.values() if isinstance(L, dict) else L
    res = {s["name"]: s["temperature_C"] for s in r["streams"]}
    for s in L:
        for q in (s["src"], s["dst"]):
            if q in ids: T.setdefault(ids[q], []).append(res[s["name"]])
    cs = [e["Tag"] for e in r["costing"]["equipment"] if e["Material"] == "CS" and e["CBM USD (2024)"] > 0 and e["Tag"] in T]
    a = [(t, round(max(T[t]))) for t in cs if max(T[t]) > 427]; f = [(t, round(min(T[t]))) for t in cs if min(T[t]) < -34]
    if a or f: print(k, *(["CALIENTE", a] if a else []), *(["FRIO", f] if f else []))
```

Salida en `main`:

```text
air_sep FRIO [('CB-101 doble columna agregada', -198), ('E-102 licuefacción externa', -183)]
cement CALIENTE [('E-101', 900), ('FH-101', 900), ('R-101', 900), ('V-101', 900)]
ethane_pfr CALIENTE [('E-101', 827), ('F-101', 600), ('R-101', 827)]
ethylene_crk CALIENTE [('E-102', 827), ('F-101', 700), ('R-101', 827)] FRIO [('T-101', -43), ('TK-102', -43)]
glass CALIENTE [('E-101', 1500), ('F-GLASS horno de fusión', 1500)]
hda CALIENTE [('E-102', 620), ('F-101', 600), ('R-101', 620)]
hda_full CALIENTE [('E-101', 640), ('E-102', 504), ('F-101', 620), ('R-101', 640)]
hno3 CALIENTE [('E-201', 900), ('R-202', 900)]
rankine CALIENTE [('B-101', 450), ('TUR-101', 450)]
reformer_whb CALIENTE [('E-201', 850), ('H-201', 850)]
smr_eq CALIENTE [('E-101', 827), ('F-101', 600), ('R-101', 827)]
sulfuric CALIENTE [('E-101', 500), ('R-101', 500)]
talara CALIENTE [('E-FLEXIGAS', 900), ('E-RCA', 520), ('F-RCA', 510), ('R-FCC', 600), ('R-FCK', 600), ('R-GAS-FCK', 900), ('R-RCA', 520), ('R-SMR', 850), ('R-WGS', 850), ('TK-209', 600)]
```

### TAM-22 · En `haber_rec`, el horno con hidrógeno a 200 bar y 400 °C se cuesta en acero al carbono
- **Gravedad:** media (#208 G2-14 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno lo corrige; #220 cambia el contexto: R-101 y V-101 suben a 85,2 y 20,8 M USD, y el horno deja de dominar el ISBL
- **Ejemplos:** `haber_rec`
- **Dónde:** F-101, 8,7 M USD, el 65 % del ISBL.
- **Actual:** CS a 400 °C y 200 bar, con 110 bar de H₂. R-101 y V-101, vecinos, salen en SS304 por la regla «H2 a alta P».
- **Esperado:** acero aleado en lo que toca al gas. El límite del acero al carbono es de 210 °C sin tratamiento térmico y
  243 °C con él. **Fuente:** API RP 941 reproducida por AIChE [F8.2-4], leída en el resultado de búsqueda; falta abrir la
  figura para ver cómo depende de la presión.
- **Efecto / Nota:** no es un olvido de la heurística: `suggested_material` excluye a propósito los `Fired heater`, porque la
  aleación solo va en los tubos y la da por incluida en el F_BM. El hallazgo queda como una simplificación sin sustento
  numérico, aplicada al equipo que domina el costo. Además, su S está fijado en 5 000 kW para una carga de 222 kW (TAM-13).
Reproducción de #208 G2-14, con el preludio 8.2:

```python
fs, B, s = L("haber_rec")
for e in se._costing(fs)["equipment"]: 
    if e["Tag"] in ("F-101","R-101","V-101"): print(e["Tag"], e["Material"], e["Material (origen)"], "FM", e["FM"], "P", e["P_op [bar]"], "CBM", round(e["CBM USD (2024)"]))
w = s["S-precal"].composition; h = w["hydrogen"]/2.016; print("S-precal", s["S-precal"].temperature, "C, pH2 =", 200*h/(h+w["nitrogen"]/28.014+w["ammonia"]/17.031), "bar")
```

Salida en `main` `f47d5c8`:

```text
F-101 CS default (CS) FM 1.0 P 200.0 CBM 8711973
R-101 SS304 heurística: H2 a alta P (≥50 bar) FM 2.5 P 200.0 CBM 2371990
V-101 SS304 heurística: H2 a alta P (≥50 bar) FM 2.5 P 200.0 CBM 674028
S-precal 400 C, pH2 = 109.93251557829231 bar
```

### TAM-23 · En `air_sep`, la caja fría a −183 °C se cuesta en acero al carbono
- **Gravedad:** media (#208 G6-20 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `air_sep`
- **Dónde:** `E-102 licuefacción externa` y `CB-101 doble columna agregada`.
- **Actual:** CS por defecto con F_M = 1,0 y corrientes entre −183 y −198 °C.
- **Esperado:** acero inoxidable austenítico, con F_M > 1. La tabla citada limita el tubo de acero al carbono grado 1 a −30 °F
  (−34 °C) y el de 9 % Ni a −320 °F (−196 °C), así que `S-N2-liquido`, a −198 °C, queda fuera de ambos. **Fuente:** 46 CFR
  56.50-105, tabla 2 [F8.6-8], leída en el resultado de búsqueda. Es una norma naval de tuberías: sirve como límite de
  material, no como código de la planta.
- **Efecto / Nota:** misma causa que TAM-21: la heurística no mira la temperatura. Los dos equipos suman 0,58 de 2,27 M USD de
  ISBL. 206 vio lo mismo y lo dejó como no confirmado (NC-04) por falta de una norma. El barrido de TAM-21 encuentra otro
  caso bajo −34 °C: `ethylene_crk` T-101 y TK-102, a −43 °C.
Reproducción de #208 G6-20:

```python
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/air_sep.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
print([(n,Q[n]['Material'],Q[n]['FM'],Q[n]['T_op [°C]']) for n in Q if 'E-102' in n or 'CB-101' in n],[(n,S[n]['temperature_C']) for n in('S-cryo','S-N2-liquido','S-O2-liquido')])
```

Salida en `main` `f47d5c8`:

```text
[('CB-101 doble columna agregada', 'CS', 1.0, -189.14999999999998), ('E-102 licuefacción externa', 'CS', 1.0, -74.07499999999999)] [('S-cryo', -183.14999999999998), ('S-N2-liquido', -198.14999999999998), ('S-O2-liquido', -186.14999999999998)]
```

### TAM-24 · Los siete ejemplos alimentarios y de bioproceso se cuestan enteros en acero al carbono
- **Gravedad:** media (#208 G4-20 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `pasteurizer`, `pineapple`, `potato_chips`, `bread`, `beer`, `penicillin`, `leche_gloria`
- **Dónde:** todos los equipos.
- **Actual:** material CS y F_M = 1.
- **Esperado:** acero inoxidable de la serie 300 (304 o 316) en las superficies de contacto; el costo subiría con F_M.
  **Fuente:** normas 3-A, según *11.1 Construction Materials* [F8.4-8]. Es una fuente secundaria: la PMO no se pudo leer.
- **Efecto / Nota:** la heurística solo reconoce especies corrosivas e hidrógeno, y no tiene una regla sanitaria. 206 anotó
  el mismo hecho sin auditar si corresponde inoxidable. El efecto va en sentido contrario al de TAM-12: los tamaños inflan
  el ISBL y el material lo reduce.
Reproducción de #208 G4-20, con el preludio 8.4:

```python
for k in ('pasteurizer','pineapple','potato_chips','bread','beer','penicillin','leche_gloria'): print(k,{(q['Material'],q['FM']) for q in E(k)['costing']['equipment']})
```

Salida en `main` `f47d5c8`:

```text
pasteurizer {('CS', 1.0)}
pineapple {('CS', 1.0)}
potato_chips {('CS', 1.0)}
bread {('CS', 1.0)}
beer {('CS', 1.0)}
penicillin {('CS', 1.0)}
leche_gloria {('CS', 1.0)}
```

### TAM-25 · En `quimpac`, el compresor y el enfriador de cloro seco se cuestan en titanio
- **Gravedad:** media (#208 G3-11 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `quimpac`
- **Dónde:** K-301 y E-302, que manejan `S-cl2-dry` y `S-cl2-hp`.
- **Actual:** los dos salen en titanio (F_M = 8) con 4,7 ppm de agua. K-301 cuesta 7,1 M USD y E-302, 0,78 M USD.
- **Esperado:** otro material. El cloro seco ataca rápido al titanio y puede encenderlo; hace falta del orden de 1 % de agua
  para pasivarlo a temperatura ambiente [F8.3-2], y un informe de OSTI pone el cloro seco entre los medios donde no debe
  usarse [F8.3-3]. **Fuente:** las dos se leyeron en el resultado de búsqueda. El titanio sí corresponde a la parte húmeda:
  R-201, V-201 y E-301.
- **Efecto / Nota:** la tabla `CORROSIVE_SPECIES` asigna titanio a todo «chlorine», aunque su propio comentario en
  `MATERIAL_FACTORS` dice «Cl2 húmedo». El tamaño de K-301 es otro problema (TAM-08).
Reproducción de #208 G3-11, con el preludio 8.3:

```python
fs, s, b = L("quimpac"); m = {r["Tag"]: (r["Material"], round(r["CBM USD (2024)"])) for r in fx.collect_equipment_rows(fs)}
print(m["K-301"], m["E-302"], s["S-cl2-dry"].composition)
```

Salida en `main` `f47d5c8`:

```text
('Titanium', 7093795) ('Titanium', 782213) {'water': 4.6723293988646346e-06, 'chlorine': 0.9999953276706012}
```

### TAM-26 · Gas, vapor a 20 bar y agua a presión se guardan en tanques atmosféricos de techo cónico
- **Gravedad:** media (#208 G3-14 media; #206 G3-23 baja)
- **Estado en main:** vigente
- **PR abierto:** ninguno lo corrige; #192 cambia la cifra: TK-100 deja de recortarse y sube a 136 761 m³ y 6,97 M USD, con lo que pesa más un
  tanque que no debería existir (medido en su rama)
- **Otros PR que cambian la salida del fragmento, sin evaluar el efecto:** #205.
- **Ejemplos:** `talara`, `industrial`
- **Dónde y actual:** todos son `Storage tank — cone roof`:

| Ejemplo · equipo | Volumen (m³) | Contenido | CBM (M USD) |
|---|---:|---|---:|
| `talara` HEADER-VAPOR-SMR | 6 554 | vapor a 20 bar y 300 °C | 0,83 |
| `talara` TK-GAS-NATURAL | 22 434 | metano a 1 atm | 2,17 |
| `industrial` TK-100 | 30 000 | gas de síntesis CO/H₂ a 1 atm | 2,80 |
| `industrial` TK-303 | 500 | agua; entrega a 5 bar | 0,20 |

- **Esperado:** un cabezal o una entrada de borde sin equipo: el vapor de red y el gas de tubería son límites de batería.
  **Fuente:** API 650 limita la presión interna a 17,2–18 kPa manométricos [F8.3-4], así que no cubre 5 ni 20 bar. La
  objeción para los gases a presión atmosférica es de tipo de equipo y no tiene fuente abierta.
- **Efecto / Nota:** los dos tanques de `talara` suman el 6 % de su ISBL; TK-100 es cerca del 10 % del de `industrial` una vez
  corregido E-103. De HEADER-VAPOR-SMR, que declara `P_op_bar` = 1,013, sale vapor a 20 bar sin máquina que lo comprima.
  Al unir se
  vio además `talara` TK-301, del mismo tipo (150 m³, 0,14 M USD), costeado a 2,5 bar. El recorte de TK-100 a 30 000 m³ es
  tema de #192. Se toma media, como 208, por el caso a 20 bar.
  **Difieren:** 208 dice que HEADER-VAPOR-SMR se cuesta a 1,013 bar. En `main` el campo del bloque vale 1,013, pero la fila de
  costo usa 20 bar y da FP = 1,0, porque la categoría de almacenamiento no tiene factor de presión. El costo es el mismo;
  cambia la causa: aunque el bloque declarara 20 bar, el costo no subiría.
Reproducción de #208 G3-14, con el preludio 8.3:

```python
for k, ns in (("talara", ["HEADER-VAPOR-SMR", "TK-GAS-NATURAL"]), ("industrial", ["TK-100", "TK-303"])):
    fs, s, b = L(k); c = {r["Tag"]: r["CBM USD (2024)"] for r in fx.collect_equipment_rows(fs)}
    for n in ns: print(n, b[n].eq_type, round(b[n].S), "P bloque", b[n].P_op_bar, round(c[n]), [(x.name, x.phase, x.temperature, x.pressure_bar) for x in s.values() if x.src == b[n].id])
```

Salida en `main` `f47d5c8`:

```text
HEADER-VAPOR-SMR Storage tank — cone roof 6554 P bloque 1.01325 829052 [('C21-steam', 'vapor', 300, 20.0)]
TK-GAS-NATURAL Storage tank — cone roof 22434 P bloque 1.01325 2172619 [('C20-CH4', 'gas', 25.0, 1.01325)]
TK-100 Storage tank — cone roof 30000 P bloque 1.0 2804373 [('S-fresh', 'gas', 25, 1.013)]
TK-303 Storage tank — cone roof 500 P bloque 1.0 204385 [('S-CW-feed', 'liquid', 30, 5)]
```

Reproducción de #206 G3-23, con el preludio 6.3:

```python
for k, ns, s in (("talara", ("HEADER-VAPOR-SMR", "TK-GAS-NATURAL"), "C21-steam"), ("industrial", ("TK-100",), "S-fresh")):
    d = L(k); r, x = R(d); q = st(r, s); print(k, cbm(r, *ns), {n: (B(d, n)["eq_type"], B(d, n)["P_op_bar"]) for n in ns}, s, q["phase"], q["temperature_C"], "C", q["pressure_bar"], "bar")
```

Salida en `main` `f47d5c8`:

```text
talara {'HEADER-VAPOR-SMR': (6553.649229992388, 829052), 'TK-GAS-NATURAL': (22434.495515282008, 2172619)} {'HEADER-VAPOR-SMR': ('Storage tank — cone roof', 1.01325), 'TK-GAS-NATURAL': ('Storage tank — cone roof', 1.01325)} C21-steam vapor 300.0 C 20.0 bar
industrial {'TK-100': (30000.0, 2804373)} {'TK-100': ('Storage tank — cone roof', 1.0)} S-fresh gas 25.0 C 1.013 bar
```

### TAM-27 · En `pasteurizer`, la retención «HTST» dura 44 horas
- **Gravedad:** media (#208 G4-18 media; #206 G4-08 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `pasteurizer`
- **Dónde:** V-101, recipiente de 5 m³ a 72 °C para 1 000 t/año de jugo (0,114 m³/h).
- **Actual:** 43,8 h a 72 °C si trabaja lleno, y 26 min aun con solo el 1 % del volumen ocupado.
- **Esperado:** del orden de 15 s a 72 °C, que piden 0,48 litros; un minuto entero pide 0,0019 m³. **Fuente:** CFIA, sistemas
  HTST para leche, 72 °C por 15 s [F8.4-6]; no se verificó una norma propia para jugo. El nombre del ejemplo en
  `data/examples/manifest.json` es «Pasteurizador HTST de jugo».
- **Efecto / Nota:** V-101 es el 16 % del ISBL (0,06 de 0,37 M USD). 206 no pudo cotejar la cifra legal de 15 s; la aporta 208,
  con la reserva de que es para leche. La densidad de 1 000 kg/m³ es un supuesto de ambas.
Reproducción de #208 G4-18, con el preludio 8.4:

```python
fs,r,B,S=R('pasteurizer'); q=S['S-1'].mass_flow/8760; print('m3/h (rho 1000)',round(q,4),'h',round(B['V-101'].S/q,1),'litros para 15 s',round(q*15/3.6,2))
```

Salida en `main` `f47d5c8`:

```text
m3/h (rho 1000) 0.1142 h 43.8 litros para 15 s 0.48
```

Reproducción de #206 G4-08, con el preludio 6.4:

```python
d = L('pasteurizer'); V = [b['S'] for b in d['blocks'].values() if b['name'] == 'V-101'][0]
Q = 1000/8760  # m³/h con 1 000 kg/m³
print(V, 'm³;', round(V/Q, 1), 'h;', 'volumen para 60 s =', round(Q/60, 5), 'm³')
```

Salida en `main` `f47d5c8`:

```text
5.0 m³; 43.8 h; volumen para 60 s = 0.0019 m³
```

### TAM-28 · La bomba de jarabe de `agitated_blend` se calculaba con una densidad supuesta de 800 kg/m³
- **Gravedad:** baja (#208 G4-32 baja)
- **Estado en main:** corregido: lo hizo #195, ya fusionado
- **PR abierto:** ninguno; ya está en `main`
- **Ejemplos:** `agitated_blend`
- **Dónde:** P-102 (jarabe).
- **Actual:** 0,155 kW. En el commit de las auditorías eran 0,200 kW, porque la sacarosa entraba a la mezcla con 800 kg/m³.
- **Esperado:** 0,155 kW, el valor que 208 dedujo de la tabla de #195 (`sum_duty` de 0,929658 a 0,884605). A mano salen
  0,154 kW con 1 176 kg/m³, una densidad citada de memoria. **Fuente:** W = m·ΔP/(ρ·η) y #195.
- **Efecto / Nota:** no queda nada por hacer. Los 0,226 kW que imprime el fragmento son el cálculo a mano con 800 kg/m³ para el
  jarabe entero, no una salida del simulador.
Reproducción de #208 G4-32, con el preludio 8.4:

```python
fs,r,B,S=R('agitated_blend'); print(round(B['P-102'].duty,4)); m=20000/31.536/1000
for rho in (800,1176): print(rho,round(m*2e5/rho/.7/1000,3))
```

Salida en `main` `f47d5c8`:

```text
0.155
800 0.226
1176 0.154
```

## Contradicciones resueltas

- **TAM-18, causa del tamaño de CT-301.** 206 decía que el dimensionador suma los 2,1 MW de los usuarios de agua externa;
  208, que toma el caudal de aire. Se sostiene 208: `size_cooling_tower` elige la entrada de mayor caudal y devuelve
  8,483 MW sobre el caso resuelto. Las dos coinciden en el valor esperado, 11,9 MW.
- **TAM-26, presión con que se cuesta HEADER-VAPOR-SMR.** 208 decía 1,013 bar. El motor usa 20 bar, pero la categoría de
  almacenamiento no tiene factor de presión y el costo no cambia. La gravedad (media y baja) queda en media.
- **TAM-09, residencia en V-102.** Casi 4 minutos en 208 y 5 en 206: el dimensionador apunta a 300 s con una densidad de
  1,18 kg/m³, y con la densidad real del vapor quedan 240 s.
- **TAM-14, área de `distillation` E-102.** 30,5 m² en 208 y 10 m² en 206. Es por la U supuesta, no por un error.
- **TAM-14, intercambiadores de `biodiesel`.** 208 señala E-101 y 206 dice que ninguno pasa su filtro. Son compatibles: el
  filtro compara con el mínimo de 10 m² de la correlación y no con el área necesaria.
- **TAM-14, ISBL «libre» de `hda`.** 206 obtiene 5,75 M USD porque pone S = 0; liberar solo `S_locked`, como hace 208 en
  otros ejemplos, da 7,08 M USD. Cambia el método, no el motor.
- **TAM-01, costo de E-103.** 215,9 M USD en 208, con 79 bar supuestos, y 216,2 M en 206, leído del motor. Vale 216,2 M.
- **TAM-22, material del horno de `haber_rec`.** 208 lo presenta como un hueco de la heurística. El código lo excluye a
  propósito y explica por qué; el hallazgo queda como una simplificación sin sustento numérico.
- **TAM-20, gravedad de las calderas de recuperación.** Media en 208 y baja en 206. Se toma media por los casos de `talara`
  que trae #206 G3-14, donde falta hasta 19 veces el tamaño.
