# Calor que nadie paga y servicios a temperatura imposible

Parte de la [auditoría unida de los 66 ejemplos](README.md). Estado medido en `main` `f47d5c8`, 2026-12-25.

22 hallazgos: 5 de gravedad alta, 14 media y 3 baja. Salen de 53 hallazgos de los PR #208 y #206.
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

## Hallazgos

### CAL-01 · El regenerador de `gas_sweet` consume 12,3 MW que nadie paga
- **Gravedad:** alta (#208 G3-06 alta; #206 G3-05 alta)
- **Estado en main:** vigente
- **PR abierto:** #226 cambia la cifra sin corregir: T-102 pasa a 15 390 kW, T-101 a 3 520 kW y el vapor sin cobrar a 1,96 M USD/a con el factor; el VPN de partida sube a +0,54 M USD (VIABLE), y al cobrar esos 15 390 kW baja a −8,31. #192, #220 y #230 mueven el VPN por el costo de equipos o el flujo de caja, no por el vapor
- **Ejemplos:** `gas_sweet`
- **Dónde:** T-102 (regenerador), E-103 (rehervidor) y T-101 (absorbedor).
- **Actual:** T-102 pide 12 293 kW y no tiene fila en la tabla de servicios. El rehervidor E-103, que debería aportar ese calor, está dibujado y cuesta 7,4 M USD, pero su carga es 0 kW porque entra y sale a 125 °C. T-101 pide además 3 584 kW que tampoco se pagan.
- **Esperado:** Los 12 293 kW equivalen a unas 195 560 t/a de vapor LP: 3,91 M USD/a, o 1,56 M USD/a con el factor de integración térmica 0,40 del repo. **Fuente:** balance de energía del propio ejemplo; precio y Δh de `equipment_ports.UTILITIES`.
- **Efecto / Nota:** con ese cargo el CUT pasa de 1,958 a 3,523 M USD/a y el VPN de −0,18 a −7,25 M USD; el veredicto sigue en INVIABLE. La causa está en `compute_utilities_from_duties` (`flowsheet_export.py`): omite recipientes, torres sin columna activa, divisores y flashes porque supone que son adiabáticos y que el calor va en un intercambiador explícito. Es la misma causa de CAL-02, CAL-08, CAL-09, CAL-10 y CAL-21. En T-101 el signo también es sospechoso, porque absorber H₂S y CO₂ libera calor; ese defecto es el de #208 G3-10. `AUDITORIA_PROCESOS_INDUSTRIALES_2026-11.md` ya advierte que las cargas son aproximadas y que falta el calor de absorción, pero no que el vapor quede sin cobrar.

Reproducción de #208 G3-06, con el preludio 8.3:

```python
for k in ("gas_sweet", "hda_full", "talara"):
    fs, s, b = L(k); u = U(fs); print(k, [(x.name, round(x.duty)) for x in b.values() if abs(x.duty) > 100 and x.name not in u])
q = ep.utility_consumption("steam_LP", L("gas_sweet")[2]["T-102"].duty); print(q, q*20*.4)
print(ECO("gas_sweet"), ECO("gas_sweet", lambda d, B, S: d["opex_extras"].append(dict(name="T-102", flowrate=q*.4, units="tm", time_basis="year", price_usd_per_unit=20.0, stream="Utilities"))))
```

Salida en `main` `f47d5c8`:

```text
gas_sweet [('T-101', 3584), ('T-102', 12293), ('V-102', -1625)]
hda_full [('V-101', -5242)]
talara [('T-201', -193), ('T-101', -5236)]
195563.235033054 1564505.8802644322
{'ISBL': 13.5, 'NPV': -0.18, 'revenue': 202.573, 'crm': 185.0, 'cut': 1.958, 'cwt': 0.0, 'col': 0.35} {'ISBL': 13.5, 'NPV': -7.25, 'revenue': 202.573, 'crm': 185.0, 'cut': 3.523, 'cwt': 0.0, 'col': 0.35}
```

Reproducción de #206 G3-05, con el preludio 6.3:

```python
d = L("gas_sweet"); r, x = R(d); print(x); print("kW", bl(r, "T-101", "T-102", "E-103"), " servicios:", ut(r, "T-101", "T-102", "E-103"))
c = ep.utility_consumption("steam_LP", 12293.2); print("vapor LP t/a", round(c), " USD/a", round(20*c))
d["opex_extras"].append(dict(name="rehervidor", flowrate=0.4*c, price_usd_per_unit=20.0, units="tm", time_basis="year", stream="Utilities"))
print("con el vapor (x0,40)", R(d)[1])
```

Salida en `main` `f47d5c8`:

```text
{'ISBL': 13.5, 'ingresos': 202.57, 'materias': 185.0, 'CUT': 1.958, 'VPN': -0.18, 'v': 'INVIABLE'}
kW {'T-101': 3584.0, 'T-102': 12293.2, 'E-103': 0.0}  servicios: []
vapor LP t/a 195564  USD/a 3911276
con el vapor (x0,40) {'ISBL': 13.5, 'ingresos': 202.57, 'materias': 185.0, 'CUT': 3.523, 'VPN': -7.25, 'v': 'INVIABLE'}
```

### CAL-02 · El calor de 2 600 kW de la columna de `sidedraw` no se cobra
- **Gravedad:** alta (#208 G1-06 alta; #206 G2-02 alta)
- **Estado en main:** vigente
- **PR abierto:** #216 lo corrige en parte: quita los 2 600 kW fijos y el duty queda en 77,0 kW, que siguen sin cobrarse (24 510 USD/a de vapor LP, 9 804 con el factor). #225 solo mueve la electricidad de la bomba, de 603 a 642 USD/a
- **Ejemplos:** `sidedraw`
- **Dónde:** T-101, con `duty` fijado en 2 600 kW.
- **Actual:** El único servicio del ejemplo es la electricidad de la bomba P-101, y el CUT es de 603 USD/a.
- **Esperado:** 2 600 kW con vapor LP del repo (Δh = 2 086,7 kJ/kg, rendimiento 0,95, 20 USD/t) son 41 362 t/a: 827 231 USD/a, o 330 892 USD/a con el factor 0,40. **Fuente:** contradicción interna entre el duty y las tarifas del propio ejemplo.
- **Efecto / Nota:** el margen de materiales del ejemplo es de 1 860 000 USD/a. El bloque tampoco tiene condensador que retire ese calor. `compute_utilities_from_duties` salta todo bloque con `splitter_active` antes de mirar `duty_locked`, aunque un comentario del código dice que el calor fijado por el usuario se respeta. Las salidas a 338–366 °C que provoca este duty son otro defecto, ya conocido (D3.7, PR #197).

Reproducción de #208 G1-06, con el preludio 8.1:

```python
import equipment_ports as ep
r, S, B, U = sim('sidedraw')
print(B['T-101']['duty_kW'], U, r['economics']['opex_usd_yr'])
q = ep.utility_consumption('steam_LP', 2600); print('vapor LP t/a', q, 'USD/a', q * ep.UTILITIES['steam_LP']['price'])
```

Salida en `main` `f47d5c8`:

```text
2600.0 {'P-101': ['P-101', 'electricity', 'kWh', 7540.457822003244, 603.2366257602595]} {'revenue': 9360000.0, 'crm': 7500000.0, 'cut': 603.2366257602595, 'cwt': 0.0, 'col': 300000.0}
vapor LP t/a 41361.558839181496 USD/a 827231.1767836299
```

Reproducción de #206 G2-02:

```python
import json, flowsheet_model as fm, flowsheet_solver as fsv
def run(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
import flowsheet_export as fe, equipment_ports as ep
fs, B, S = run("sidedraw"); rows, summ = fe.compute_utilities_from_duties(fs)
print("T-101 duty", B["T-101"].duty, "kW | servicios cobrados:", [(s[0], s[1], round(s[4])) for s in summ])
t = ep.utility_consumption("steam_LP", B["T-101"].duty); print(f"vapor LP {t:.0f} t/a, {20*t:.0f} USD/a; con x0,40: {8*t:.0f}")
```

Salida en `main` `f47d5c8`:

```text
T-101 duty 2600.0 kW | servicios cobrados: [('P-101', 'electricity', 603)]
vapor LP 41362 t/a, 827231 USD/a; con x0,40: 330892
```

### CAL-03 · Las válvulas de expansión calientan la corriente, y ese calor se cobra como vapor
- **Gravedad:** alta (#208 G3-04 alta; #206 G3-13 media). Se toma alta porque quitar solo ese vapor cambia el veredicto de `gas_sweet`
- **Estado en main:** vigente
- **PR abierto:** #226 cambia la cifra sin corregir: VLV-102 pasa a 2 957 kW (940 752 USD/a antes del factor) y VLV-HDA a 49,8 kW. #224 no cambia el caso
- **Ejemplos:** `gas_sweet`, `hda_full`, `industrial`
- **Dónde:** VLV-102 (`gas_sweet`, de 5 a 2 bar), VLV-HDA (`hda_full`, de 28 a 2 bar) y PCV-203 (`industrial`, de 79 a 1,013 bar).
- **Actual:** VLV-102 absorbe 5 179 kW y se le cobran 82 395 t/a de vapor LP: 1,65 M USD/a antes del factor 0,40 y 0,66 M USD/a después. VLV-HDA absorbe 56,5 kW (899 t/a, 17 978 USD/a) y PCV-203, 1,0 kW (330 USD/a).
- **Esperado:** 0 kW. Una válvula de expansión es isentálpica: si parte del líquido se evapora, la corriente se enfría. **Fuente:** primera ley en una estrangulación adiabática; el propio repo la cumple en `talara` (V-DP-LET, 0 kW).
- **Efecto / Nota:** en los tres casos la salida está a la misma temperatura que la entrada (88, 45 y 40 °C). En `gas_sweet`, `S-rich-hot-out` declara además 4,2 % de vapor, y el solver cierra la diferencia como calor externo. Sin el vapor de VLV-102, y sin tocar nada más, el VPN de `gas_sweet` pasa de −0,18 a +2,80 M USD (fragmento de CAL-04). Ese resultado no debe leerse solo: al corregir la válvula, los 5,2 MW pasan a ser carga del regenerador, que hoy no se cobra (CAL-01). `D1_ENTALPIA_RESIDUAL.md` lista estos duties, pero no los trata como error.

Reproducción de #208 G3-04, con el preludio 8.3:

```python
for k, v in (("gas_sweet", "VLV-102"), ("hda_full", "VLV-HDA"), ("industrial", "PCV-203")):
    fs, s, b = L(k); print(k, v, b[v].duty, U(fs)[v], [(x.name, x.temperature, x.pressure_bar) for x in s.values() if b[v].id in (x.src, x.dst)])
```

Salida en `main` `f47d5c8`:

```text
gas_sweet VLV-102 5179.354880735809 ('steam_LP', 82394.7, 1647894) [('S-rich-hot', 88.0, 5.0), ('S-rich-hot-out', 88.0, 2.0)]
hda_full VLV-HDA 56.506257573500534 ('steam_LP', 898.9, 17978) [('S-liq', 45, 28.0), ('S-liq-out', 45.0, 2.0)]
industrial PCV-203 1.0360029632899228 ('steam_LP', 16.5, 330) [('S-purge', 40, 79), ('S-purge-FG', 40, 1.013)]
```

Reproducción de #206 G3-13, con el preludio 6.3:

```python
for k, n, a, b in (("gas_sweet", "VLV-102", "S-rich-hot", "S-rich-hot-out"), ("hda_full", "VLV-HDA", "S-liq", "S-liq-out")):
    r, x = R(L(k)); print(k, bl(r, n), ut(r, n), [(st(r, s)["temperature_C"], st(r, s)["pressure_bar"], st(r, s)["phase"]) for s in (a, b)])
r, x = R(L("talara")); print("talara", bl(r, "V-DP-LET"))
```

Salida en `main` `f47d5c8`:

```text
gas_sweet {'VLV-102': 5179.4} [('VLV-102', 'steam_LP', 82395, 1647894)] [(88.0, 5.0, 'liquid'), (88.0, 2.0, 'two_phase')]
hda_full {'VLV-HDA': 56.5} [('VLV-HDA', 'steam_LP', 899, 17978)] [(45.0, 28.0, 'liquid'), (45.0, 2.0, 'two_phase')]
talara {'V-DP-LET': 0.0}
```

### CAL-04 · Los aeroenfriadores pagan agua de enfriamiento
- **Gravedad:** alta (#208 G1-23 media; #208 G3-15 media; #206 G1-10 media; #206 G3-15 media; #206 G5-19 baja). Se sube a alta porque en `gas_sweet` esa agua es el 47 % del CUT y quitarla cambia el veredicto
- **Estado en main:** vigente (cambió la cifra de `quimpac`)
- **PR abierto:** #232 no lo corrige: los aeroenfriadores siguen pagando agua, y E-301 de `quimpac` pasa a refrigeración (3 546 USD/a). #226 y #224 cambian cifras; con #226, `gas_sweet` E-102 y E-104 suben a 1,83 y 6,81 Mt/a y `hda` E-102 a 320 288 t/a
- **Ejemplos:** `gas_sweet`, `hda`, `cdu`, `industrial`, `hda_full`, `hno3`, `quimpac`, `solvent_rec`, `ethylene_crk`, `dist_eth_az`
- **Dónde:** todos los equipos `Heat exch. — air cooler` con duty que se cobran con `cooling_water`. `rankine` y `nuclear` se tratan en CAL-13, porque además pagan dos veces.
- **Actual:** antes del factor 0,40:

| Ejemplo | Equipo | Agua (t/a) | USD/a |
|---|---|---:|---:|
| `gas_sweet` | E-104 | 6 369 801 | 1 910 940 |
| `gas_sweet` | E-102 | 1 242 981 | 372 894 |
| `industrial` | E-101 | 293 372 | 88 012 |
| `hda` | E-102 | 264 114 | 79 234 |
| `cdu` | E-103 | 170 587 | 51 176 |
| `hno3` | E-203 | 100 323 | 30 097 |
| `industrial` | E-201 | 52 156 | 15 647 |
| `solvent_rec` | E-101 | 42 605 | 12 781 |
| `dist_eth_az` | E-102 | 20 290 | 6 086 |
| `ethylene_crk` | E-103 | 2 795 | 838 |
| `hda_full` | E-109 purga | 1 455 | 437 |
| `quimpac` | E-301 | 1 407 (antes 390) | 422 (antes 117) |
| `industrial` | E-202 | 10 | 3 |

  En `gas_sweet` son 2,28 M USD/a, o 0,91 M USD/a después del factor. La fila de `dist_eth_az` no estaba en los originales: salió de repetir la búsqueda en los 66 ejemplos.
- **Esperado:** 0 t/a de agua. El servicio de estos equipos es el aire y la electricidad del ventilador. **Fuente:** contradicción interna: `flowsheet_solver.py` (`AIR_COOLERS`) sí calcula el aire de estos equipos, pero `autoselect_heat_source` no los distingue y manda a agua todo enfriador que no sea caldera de recuperación.
- **Efecto / Nota:** sin esa agua, el VPN de `gas_sweet` pasa de −0,18 a +3,95 M USD y el veredicto a VIABLE. Es un resultado parcial: falta sumar la electricidad de los ventiladores, que ningún original estima por falta de una fuente abierta, y el vapor del regenerador (CAL-01), que lo devuelve a −3,12 M USD. En `cdu`, `hda` e `industrial` el veredicto no cambia. Además, E-104 de `gas_sweet` rechaza 12,7 MW con 300 m²: con aire de 30 a 45 °C (ΔT logarítmico de 22,8 °C) la U sería de unos 1 860 W/m²·K, que no es propia de un enfriador limitado por el lado del aire; el rango típico no se pudo comprobar en una fuente abierta. En `quimpac` E-301 el aire tampoco podría llegar a los 15 °C de salida (CAL-06). E-103 de `ethylene_crk` se reproduce en el fragmento de CAL-20.

Reproducción de #208 G1-23, con el preludio 8.1:

```python
for k, b in (('hda', 'E-102'), ('cdu', 'E-103')):
    r, S, B, U = sim(k); print(k, B[b]['eq_type'], U[b])
```

Salida en `main` `f47d5c8`:

```text
hda Heat exch. — air cooler ['E-102', 'cooling_water', 'tm', 264114.3270191752, 79234.29810575256]
cdu Heat exch. — air cooler ['E-103', 'cooling_water', 'tm', 170586.69323339063, 51176.007970017185]
```

Reproducción de #208 G3-15, con el preludio 8.3:

```python
for k in ("gas_sweet", "hno3", "quimpac", "industrial"):
    fs, s, b = L(k); print(k, {n: u for n, u in U(fs).items() if "air cooler" in b[n].eq_type and u[0] == "cooling_water"})
```

Salida en `main` `f47d5c8`:

```text
gas_sweet {'E-102': ('cooling_water', 1242980.8, 372894), 'E-104': ('cooling_water', 6369800.6, 1910940)}
hno3 {'E-203': ('cooling_water', 100323.2, 30097)}
quimpac {'E-301': ('cooling_water', 1407.3, 422)}
industrial {'E-201': ('cooling_water', 52155.5, 15647), 'E-202': ('cooling_water', 9.6, 3), 'E-101': ('cooling_water', 293371.9, 88012)}
```

Reproducción de #206 G3-15, con el preludio 6.3:

```python
import math
for k in ("gas_sweet", "industrial", "hda_full", "hno3", "quimpac", "solvent_rec"):
    r, x = R(L(k)); print(k, ut(r, *[b["name"] for b in r["blocks"] if "air" in b["eq_type"]]))
r, x = R(L("gas_sweet")); a, b = st(r, "S-lean-warm")["temperature_C"]-45, 40-30; dt = (a-b)/math.log(a/b); print("E-104 U implicita", round(-bl(r, "E-104")["E-104"]*1e3/300/dt), "W/m2K, LMTD", round(dt, 1))
```

Salida en `main` `f47d5c8`:

```text
gas_sweet [('E-102', 'cooling_water', 1242981, 372894), ('E-104', 'cooling_water', 6369801, 1910940)]
industrial [('E-201', 'cooling_water', 52156, 15647), ('E-202', 'cooling_water', 10, 3), ('E-306', '(closed loop)', 0, 0), ('E-304', '(closed loop)', 0, 0), ('E-101', 'cooling_water', 293372, 88012)]
hda_full [('E-109 purga', 'cooling_water', 1455, 437)]
hno3 [('E-203', 'cooling_water', 100323, 30097)]
quimpac [('E-301', 'cooling_water', 1407, 422)]
solvent_rec [('E-101', 'cooling_water', 42605, 12781)]
E-104 U implicita 1863 W/m2K, LMTD 22.8
```

Fragmento de #206 G1-10 omitido: repite el de #208 G1-23, con los mismos equipos y las mismas cifras. #206 G5-19 no traía fragmento.

Efecto combinado en `gas_sweet` de CAL-01, CAL-03 y este hallazgo (CUT y VPN en millones de USD):

```python
import json, simulate_engine as se, equipment_ports as ep
def van(agua=True, valvula=True, regenerador=False):
    d = json.load(open("data/examples/gas_sweet.json"))
    for b in d["blocks"].values():
        if (not agua and "air cooler" in b["eq_type"]) or (not valvula and b["name"] == "VLV-102"):
            b["heat_source"], b["heat_source_locked"] = "", True
    if regenerador:
        t = 0.4 * ep.utility_consumption("steam_LP", 12293.2)
        d["opex_extras"].append(dict(name="rehervidor", flowrate=t, price_usd_per_unit=20.0, units="tm", time_basis="year", stream="Utilities"))
    e = se.simulate(d, run_economics=True)["economics"]
    return round(e["opex_usd_yr"]["cut"]/1e6, 3), round(e["NPV_usd"]/1e6, 2), e["veredicto"]
print("hoy                                 ", van())
print("solo sin agua en E-102 y E-104      ", van(agua=False))
print("solo sin vapor en VLV-102           ", van(valvula=False))
print("solo con el vapor de T-102          ", van(regenerador=True))
print("sin agua y con el vapor de T-102    ", van(agua=False, regenerador=True))
```

```text
hoy                                  (1.958, -0.18, 'INVIABLE')
solo sin agua en E-102 y E-104       (1.044, 3.95, 'VIABLE')
solo sin vapor en VLV-102            (1.299, 2.8, 'VIABLE')
solo con el vapor de T-102           (3.523, -7.25, 'INVIABLE')
sin agua y con el vapor de T-102     (2.609, -3.12, 'INVIABLE')
```

### CAL-05 · Las calderas y el generador de vapor pagaban el vapor que producen
- **Gravedad:** alta (#208 G6-07 alta)
- **Estado en main:** corregido. Lo resolvió el PR #194, ya fusionado
- **PR abierto:** ninguno
- **Ejemplos:** `boiler_ft`, `rankine`, `nuclear`
- **Dónde:** B-101 de `boiler_ft` y de `rankine`, y GV-101 de `nuclear`.
- **Actual:** `boiler_ft` B-101 paga `fuel_gas`: 534 257 USD/a con el factor 0,40. Antes pagaba 1 002 216 USD/a de vapor MP. `rankine` B-101 y `nuclear` GV-101 ya no pagan vapor; antes se les cobraban 195,5 t/a de vapor HP y 141,9 t/a de vapor MP. El calor de ambos queda declarado en `opex_extras`.
- **Esperado:** combustible, o ningún servicio si el calor ya se declara aparte. **Fuente:** el cobro era contradictorio por definición y, en `nuclear`, imposible por nivel térmico: el vapor de 12 bar condensa a 188 °C y se usaba para generar vapor a 280 °C.
- **Efecto / Nota:** `main` cumple lo esperado. El CUT queda en 537 351 USD/a (`boiler_ft`), 5 950 (`rankine`) y 7 690 (`nuclear`). Sigue abierto si el factor 0,40 debe rebajar el combustible de una caldera; el PR #194 lo dejó como pregunta.

Reproducción de #208 G6-07:

```python
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/boiler_ft.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
print([(u['name'],u['flowrate']*u['price_usd_per_unit']) for u in r['costing']['utilities']])
for k in('boiler_ft','rankine','nuclear'):print(k,[(u[0],u[1],round(u[3],1)) for u in se.simulate(json.load(open(f'data/examples/{k}.json')),run_economics=True)['costing']['utilities_summary'] if 'steam' in u[1]])
```

Salida en `main` `f47d5c8`:

```text
[('Electricity (PFD-util)', 3094.410392492723), ('Fuel gas (natural) (PFD-util, HI×0.40)', 534256.9411764706)]
boiler_ft []
rankine []
nuclear []
```

```python
import json, simulate_engine as se
for k in ("boiler_ft", "rankine", "nuclear"):
    r = se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
    print(k, [(u[0], u[1], round(u[4])) for u in r["costing"]["utilities_summary"]], "CUT", round(r["economics"]["opex_usd_yr"]["cut"]))
```

```text
boiler_ft [('P-101', 'electricity', 3094), ('B-101', 'fuel_gas', 1335642)] CUT 537351
rankine [('P-101', 'electricity', 21), ('CON-101', 'cooling_water', 1074)] CUT 5950
nuclear [('P-101', 'electricity', 21), ('GV-101', '(genera vapor)', 0), ('CON-101', 'cooling_water', 924)] CUT 7690
```

### CAL-06 · Se enfría con agua por debajo de los 30 °C a los que el agua entra
- **Gravedad:** media (#208 G4-06 alta; #208 G5-11 media; #208 G3-23 media; #206 G4-07 media; #206 G5-10 media; #206 G3-12 media). Es imposible por segunda ley, pero al cambiar el servicio ningún veredicto cambia
- **Estado en main:** vigente (cambió la cifra de `quimpac` E-301)
- **PR abierto:** #232 lo corrige en parte: los 12 equipos pasan a `refrigeration`, pero se cobra todo el duty con ese servicio y no solo el último tramo. Ejemplos: `pasteurizer` E-102, 10 443 USD/a; `salt_crystal` R-101, 108 759 USD/a; `quimpac` E-302, 7 216 USD/a. `quimpac` E-301 sigue siendo un aeroenfriador (CAL-04)
- **Otros PR que cambian la salida del fragmento, sin evaluar el efecto:** #226.
- **Ejemplos:** `pasteurizer`, `leche_gloria`, `salt_crystal`, `urea`, `ldpe`, `quimpac`
- **Dónde:** equipos que se cobran con `cooling_water` y cuya salida queda bajo el suministro. Costos antes del factor 0,40:

| Ejemplo | Equipo | Salida (°C) | Duty (kW) | Agua (USD/a) |
|---|---|---:|---:|---:|
| `pasteurizer` | E-102, entra a 72 °C | 4 | −8,28 | 1 243 |
| `leche_gloria` | E-103, entra a 72 °C | 4 | −9,24 | 1 387 |
| `leche_gloria` | E-105, entra a 85 °C | 12 | −6,30 | 946 |
| `quimpac` | E-301 | 15 | −2,8 | 422 (antes 117) |
| `quimpac` | E-302, licúa Cl₂ | 20 | −5,7 | 859 |
| `salt_crystal` | R-101 | 21,85 | −86,2 | 12 947 |
| `urea` | E-CO2-1 a E-CO2-4 | 25 | −4,5, −4,7, −5,7 y −10,0 | 674, 703, 853 y 1 507 |
| `ldpe` | E-COMP-1 y E-COMP-2 | 25 | −5,7 y −10,5 | 852 y 1 580 |

- **Actual:** los 12 equipos reciben `cooling_water` (0,30 USD/t) y el solver no avisa del cruce de temperaturas: `hx_warnings` sale vacío en los seis ejemplos.
- **Esperado:** refrigeración o agua helada, al menos en el último tramo. El catálogo supone agua de 30 a 45 °C y el calor no pasa de un producto a 4 °C a un agua a 30 °C. Si todo el duty de E-102 de `pasteurizer` fuera refrigeración, costaría 10 443 USD/a en vez de 1 243: 8,4 veces más. **Fuente:** segunda ley y suministro declarado en `equipment_ports.UTILITIES`; Psat del cloro con CoolProp y `thermo`.
- **Efecto / Nota:** `autoselect_heat_source` decide con la temperatura media del bloque (38 °C en `pasteurizer` E-102, 48,5 °C en `leche_gloria` E-105) y elige agua si pasa de 30 °C. `beer` E-101, que también llega a 4 °C, sí recibe refrigeración. En `quimpac` el cloro está a 7 bar y a esa presión condensa a unos 21 °C; a 30 °C necesitaría 8,9 bar y a 40 °C, 11,4 bar, así que otra salida es licuar a más presión. En `urea` E-CO2-4 el servicio decide el estado: `S-CO2-hp-liquid` se declara líquida y sobre 31,0 °C, el punto crítico del CO₂, esa fase no existe.

Reproducción de #208 G4-06, con el preludio 8.4:

```python
import equipment_ports as ep, flowsheet_export as fe
print('suministro CW',ep.UTILITIES['cooling_water']['T_range'][0])
for k,L in (('pasteurizer',['E-102']),('leche_gloria',['E-103','E-105'])):
    fs,r,B,S=R(k)
    for n in L:
        b=B[n]; t=fe.block_avg_temperature(fs,b.id); o=[s for s in fs.streams.values() if s.src==b.id][0]
        print(k,n,'T media',t,'salida',o.temperature,ep.resolve_heat_source(b,t),round(b.duty,2),'kW')
```

Salida en `main` `f47d5c8`:

```text
suministro CW 30
pasteurizer E-102 T media 38.0 salida 4 cooling_water -8.28 kW
leche_gloria E-103 T media 38.000000000640284 salida 4 cooling_water -9.24 kW
leche_gloria E-105 T media 48.5 salida 12 cooling_water -6.3 kW
```

Reproducción de #208 G5-11:

```python
import examples_registry as er, flowsheet_solver as fsv, flowsheet_export as fx, equipment_ports as ep
print("suministro", ep.UTILITIES["cooling_water"]["T_range"][0], "C")
for k in ("urea", "ldpe", "salt_crystal"):
    fs = er.load_example(k); r = fsv.solve(fs); B = {b.name: b for b in fs.blocks.values()}
    for u in fx.compute_utilities_from_duties(fs)[1]:
        t = min(s.temperature for s in fs.streams.values() if s.src == B[u[0]].id)
        if u[1] == "cooling_water" and t < 30: print(k, u[0], "sale a", t, "C", r.hx_warnings)
```

Salida en `main` `f47d5c8`:

```text
suministro 30 C
urea E-CO2-1 sale a 25 C []
urea E-CO2-2 sale a 25 C []
urea E-CO2-3 sale a 25 C []
urea E-CO2-4 sale a 25 C []
ldpe E-COMP-1 sale a 25 C []
ldpe E-COMP-2 sale a 25 C []
salt_crystal R-101 sale a 21.850000000000023 C []
```

Reproducción de #208 G3-23, con el preludio 8.3:

```python
import CoolProp.CoolProp as CP
fs, s, b = L("quimpac"); print({n: U(fs)[n] for n in ("E-301", "E-302")}, s["S-cl2-cold"].temperature, s["S-cl2-liq"].temperature, ep.UTILITIES["cooling_water"]["T_range"])
print("Psat Cl2 a 20 y 30 °C, bar:", [CP.PropsSI("P", "T", t, "Q", 0, "Chlorine")/1e5 for t in (293.15, 303.15)])
```

Salida en `main` `f47d5c8`:

```text
{'E-301': ('cooling_water', 1407.3, 422), 'E-302': ('cooling_water', 2863.5, 859)} 15 20 (30, 200)
Psat Cl2 a 20 y 30 °C, bar: [6.756968069171926, 8.863135630109731]
```

Reproducción de #206 G4-07, con el preludio 6.4:

```python
import equipment_ports as ep
for k, t in (('pasteurizer', ['E-102']), ('leche_gloria', ['E-103', 'E-105']), ('salt_crystal', ['R-101']), ('beer', ['E-101'])):
    serv(R(L(k)), *t)
print('E-102 con refrigeración:', round(ep.utility_consumption('refrigeration', 8.279)*8), 'USD/año')
```

Salida en `main` `f47d5c8`:

```text
E-102 cooling_water 4144.2 tm 1243 USD/año
E-103 cooling_water 4624.5 tm 1387 USD/año
E-105 cooling_water 3152.2 tm 946 USD/año
R-101 cooling_water 43158.2 tm 12947 USD/año
E-101 refrigeration 337.4 tm 2699 USD/año
E-102 con refrigeración: 10443 USD/año
```

Reproducción de #206 G5-10:

```python
import examples_registry as er, flowsheet_solver as fz, flowsheet_export as fx, equipment_ports as ep
print('suministro de agua:',ep.UTILITIES['cooling_water']['T_range'][0],'C')
for k in ('soap','sulfuric','ldpe','acetic','urea','chloralkali_hcl','ethylene_crk'):
    fs=er.load_example(k); fz.solve(fs); u={s[0]:s[1] for s in fx.compute_utilities_from_duties(fs)[1]}
    for b in fs.blocks.values():
        T=[s.temperature for s in fs.streams.values() if s.src==b.id]
        if u.get(b.name)=='cooling_water' and min(T)<30: print(k,b.name,'sale a',min(T),'C  Q=%.1f kW'%b.duty)
```

Salida en `main` `f47d5c8`:

```text
suministro de agua: 30 C
ldpe E-COMP-1 sale a 25 C  Q=-5.7 kW
ldpe E-COMP-2 sale a 25 C  Q=-10.5 kW
urea E-CO2-1 sale a 25 C  Q=-4.5 kW
urea E-CO2-2 sale a 25 C  Q=-4.7 kW
urea E-CO2-3 sale a 25 C  Q=-5.7 kW
urea E-CO2-4 sale a 25 C  Q=-10.0 kW
```

Fragmento de #206 G3-12 omitido aquí: está en CAL-07 y cubre los dos equipos de `quimpac`.

### CAL-07 · Se calienta con vapor más frío que la salida del proceso
- **Gravedad:** media (#208 G1-07 alta; #208 G5-05 alta; #208 G3-12 media; #206 G1-07 media; #206 G3-12 media; #206 G5-09 media). Es imposible por segunda ley, pero al cambiar el servicio ningún veredicto cambia
- **Estado en main:** vigente (cambió la carga de `hda` E-101)
- **PR abierto:** #232 lo corrige: el servicio se elige por la temperatura de salida más 10 °C. `hda`, `methanol`, `cdu` y `urea` pasan a vapor HP; `hno3` E-501, `talara` R-HTF y `ethylene_crk` E-101 pasan a `fuel_gas` (32 326, 19 306 y 6 135 USD/a). El CUT de `cdu` sube de 183 496 a 281 660 USD/a. #226 cambia apenas la cifra de R-HTF
- **Ejemplos:** `hda`, `methanol`, `cdu`, `ethylene_crk`, `urea`, `hno3`, `talara`
- **Dónde:** intercambiadores y reactores que no son hornos de fuego directo (los hornos están en CAL-12):

| Ejemplo | Equipo | Salida (°C) | Duty (kW) | Vapor cobrado | Condensa a (°C) |
|---|---|---:|---:|---|---:|
| `cdu` | E-101 | 180 | 1 090 | LP | 158,9 |
| `hda` | E-101 | 200 | 111 (antes 220) | MP | 188,0 |
| `methanol` | E-101 | 230 | 76 | MP | 188,0 |
| `urea` | R-101 | 185 | 55 | LP | 158,9 |
| `hno3` | E-501 | 350, entra a 35 | 145 | MP | 188,0 |
| `talara` | R-HTF | 320 | 87 | HP | 251,8 |
| `ethylene_crk` | E-101 | 400, entra a 67,9 | 27,6 | HP | 251,8 |

- **Actual:** el motor asigna a los siete un vapor que condensa por debajo de la temperatura de salida, y el modelo solo usa su calor latente (`steam_utilities.py`).
- **Esperado:** un servicio más caliente que la salida: vapor HP (40 bar g, 251,8 °C) en `hda`, `methanol`, `cdu` y `urea`; combustible, la convección de un horno o el intercambio con un gas más caliente en `hno3`, `talara` y `ethylene_crk`. **Fuente:** segunda ley y saturación del agua (CoolProp e IAPWS-IF97) a la presión de `equipment_ports.UTILITIES`.
- **Efecto / Nota:** `autoselect_heat_source` compara la temperatura media del bloque, no la de salida: 234 °C en `ethylene_crk` E-101 y 105 °C en `urea` R-101. En `cdu` lo natural es precalentar con los productos, que hoy ceden parte de su calor al agua; en `methanol` y `cdu` hay efluentes a 260–350 °C, y en `ethylene_crk` está S-cracked. El efecto en dinero es mayor en `cdu`: el vapor de E-101 cuesta 346 810 USD/a antes del factor (138 724 después, el 76 % del CUT). `AUDITORIA_PROCESOS_INDUSTRIALES_2026-11.md` dice que el calor de `hno3` E-501 es «servicio externo», sin notar que el vapor MP no llega.

Reproducción de #208 G1-07, con el preludio 8.1:

```python
from CoolProp.CoolProp import PropsSI
pg = dict(steam_LP=5.0, steam_MP=11.0, steam_HP=40.0)
for k in ('hda', 'methanol', 'cdu'):
    r, S, B, U = sim(k); u = U['E-101'][1]
    ts = PropsSI('T', 'P', (pg[u] + 1.013) * 1e5, 'Q', 0, 'Water') - 273.15
    print(k, 'E-101', u, 'Tsat %.1f' % ts, 'salida S-2', S['S-2']['temperature_C'])
```

Salida en `main` `f47d5c8`:

```text
hda E-101 steam_MP Tsat 188.0 salida S-2 200.0
methanol E-101 steam_MP Tsat 188.0 salida S-2 230.0
cdu E-101 steam_LP Tsat 158.9 salida S-2 180.0
```

Reproducción de #208 G3-12, con el preludio 8.3:

```python
for k, n in (("hno3", "E-501"), ("talara", "R-HTF")):
    fs, s, b = L(k); print(n, U(fs)[n], "T salida", [x.temperature for x in s.values() if x.src == b[n].id])
from iapws import IAPWS97 as I; print("Tsat MP y HP", I(P=1.2013, x=1).T-273.15, I(P=4.1013, x=1).T-273.15)
```

Salida en `main` `f47d5c8`:

```text
E-501 ('steam_MP', 2425.6, 60641) T salida [350]
R-HTF ('steam_HP', 1682.8, 47119) T salida [320, 320]
Tsat MP y HP 188.01357025027903 251.8449135745974
```

Reproducción de #208 G5-05:

```python
import examples_registry as er, flowsheet_solver as fsv, flowsheet_export as fx
from CoolProp.CoolProp import PropsSI as P
fs = er.load_example("ethylene_crk"); fsv.solve(fs)
print([(s.name, round(s.temperature, 1)) for s in fs.streams.values() if s.name in ("S-etano-k", "S-precal")])
print([u for u in fx.compute_utilities_from_duties(fs)[1] if u[0] == "E-101"])
print("Tsat 41,013 bar:", round(P("T","P",41.013e5,"Q",0,"Water") - 273.15, 1), "C")
```

Salida en `main` `f47d5c8`:

```text
[('S-precal', 400), ('S-etano-k', 67.9)]
[('E-101', 'steam_HP', 'tm', 534.7991478907824, 14974.376140941906)]
Tsat 41,013 bar: 251.8 C
```

Reproducción de #206 G1-07:

```python
import examples_registry as r, flowsheet_solver as f
def caso(k):
    fs=r.load_example(k); f.solve(fs)
    return {s.name:s for s in fs.streams.values()},{b.name:b for b in fs.blocks.values()},fs
import flowsheet_export as x, equipment_ports as ep, steam_tables as st
for k in ('hda','methanol','cdu'):
    s,b,fs=caso(k)
    q=[q for q in x.compute_utilities_from_duties(fs)[1] if q[0]=='E-101'][0]
    p=ep.UTILITIES[q[1]]['p_bar_g']+1.013
    To=[t.temperature for t in fs.streams.values() if t.src==b['E-101'].id][0]
    print(k,'E-101 %.0f kW, salida %.0f C, servicio' % (b['E-101'].duty,To),q[1],'Tsat = %.1f C' % (st.saturation_temperature_K(p/10)-273.15))
```

Salida en `main` `f47d5c8`:

```text
hda E-101 111 kW, salida 200 C, servicio steam_MP Tsat = 188.0 C
methanol E-101 76 kW, salida 230 C, servicio steam_MP Tsat = 188.0 C
cdu E-101 1090 kW, salida 180 C, servicio steam_LP Tsat = 158.9 C
```

Reproducción de #206 G3-12, con el preludio 6.3:

```python
from thermo import Chemical
for k, ns in (("hno3", ("E-501",)), ("talara", ("E-FLEXIGAS", "R-HTF")), ("quimpac", ("E-301", "E-302"))):
    r, x = R(L(k))
    for n in ns:
        i = next(b["id"] for b in r["blocks"] if b["name"] == n)
        print(k, n, "sale a", [s["temperature_C"] for s in r["streams"] if s["src"] == i], "C", ut(r, n)[0][1:])
print("Tsat 12,013 bar", round(P("T", "P", 12.013e5, "Q", 0, "Water")-273.15, 1)); print("Psat Cl2 bar a 20/30/40 C", [round(Chemical("chlorine", T=t+273.15).Psat/1e5, 1) for t in (20, 30, 40)])
```

Salida en `main` `f47d5c8`:

```text
hno3 E-501 sale a [350.0] C ('steam_MP', 2426, 60641)
talara E-FLEXIGAS sale a [200.0] C ('bfw_to_steam_HP', 78337, -2193432)
talara R-HTF sale a [320.0, 320.0] C ('steam_HP', 1683, 47119)
quimpac E-301 sale a [15.0] C ('cooling_water', 1407, 422)
quimpac E-302 sale a [20.0] C ('cooling_water', 2864, 859)
Tsat 12,013 bar 188.0
Psat Cl2 bar a 20/30/40 C [6.8, 8.9, 11.4]
```

Reproducción de #206 G5-09:

```python
import examples_registry as er, flowsheet_solver as fz, flowsheet_export as fx, equipment_ports as ep, CoolProp.CoolProp as CP
for k,n in (('ethylene_crk','E-101'),('urea','R-101')):
    fs=er.load_example(k); fz.solve(fs); b=[b for b in fs.blocks.values() if b.name==n][0]
    u=[s[1] for s in fx.compute_utilities_from_duties(fs)[1] if s[0]==n][0]
    T=max(s.temperature for s in fs.streams.values() if s.src==b.id)
    print(k,n,u,'Tsat %.1f C'%(CP.PropsSI('T','P',(ep.UTILITIES[u]['p_bar_g']+1.01325)*1e5,'Q',1,'Water')-273.15),
          '| salida %.0f C | T media usada %.0f C'%(T,fx.block_avg_temperature(fs,b.id)))
```

Salida en `main` `f47d5c8`:

```text
ethylene_crk E-101 steam_HP Tsat 251.8 C | salida 400 C | T media usada 234 C
urea R-101 steam_LP Tsat 158.9 C | salida 185 C | T media usada 105 C
```

### CAL-08 · El recipiente V-101 de `haber_rec` enfría 277 kW sin intercambiador ni servicio
- **Gravedad:** media (#208 G2-11 media; #206 G2-03 alta). Cobrarlo añadiría unos 16 600 USD/a con el factor, el 13 % del CUT, y el veredicto no cambia
- **Estado en main:** vigente
- **PR abierto:** mismo tema en #232, que no cambia el caso: V-101 sigue sin servicio, y el total de servicios del ejemplo baja a 99 647 USD/a por el horno F-101 (CAL-12) y los interenfriadores (CAL-15). #226 mueve ese total a 125 941
- **Otros PR que cambian la salida del fragmento, sin evaluar el efecto:** #223.
- **Ejemplos:** `haber_rec`
- **Dónde:** V-101 (`Vessel — vertical`), entre S-rx-out (427 °C) y S-gases y S-NH3 (40 °C).
- **Actual:** cede 276,7 kW, la mayor carga del ejemplo, a 0 USD/a y sin ningún intercambiador en el costo.
- **Esperado:** un enfriador explícito, o el calor cobrado: unas 138 530 t/a de agua, 41 560 USD/a antes del factor 0,40. Todos los servicios netos del ejemplo suman hoy 124 443 USD/a. **Fuente:** balance de energía del solver contra su tabla de servicios, con 63 kJ/kg y 0,30 USD/t de agua, valores del repo.
- **Efecto / Nota:** `compute_utilities_from_duties` salta los recipientes a propósito y supone que el enfriamiento está en un intercambiador aguas arriba, que aquí no existe. Una planta real recupera ese calor: F-101 pide 222 kW para precalentar de 48 a 400 °C mientras V-101 tira 277 kW. Además, enfriar a 40 °C con agua no basta para bajar el NH₃ del reciclo (tema ya conocido: D3.6 y PR #197).

Reproducción de #208 G2-11, con el preludio 8.2:

```python
fs, B, s = L("haber_rec"); v = B["V-101"]
print("V-101", v.eq_type, "entra a", s["S-rx-out"].temperature, "sale a", s["S-gases"].temperature, "C, duty", v.duty, "kW")
print("servicios cobrados:", [u[0] for u in se._costing(fs)["utilities_summary"]])
t = abs(v.duty)*8760*3600/63/1000; print("agua que faltaria", round(t), "t/a =", round(t*.3), "USD/a (sin factor 0,40)")
```

Salida en `main` `f47d5c8`:

```text
V-101 Vessel — vertical entra a 427 sale a 40 C, duty -276.74664603032386 kW
servicios cobrados: ['K-101', 'E-102', 'M-101', 'F-101', 'R-101', 'E-102T']
agua que faltaria 138531 t/a = 41559 USD/a (sin factor 0,40)
```

Reproducción de #206 G2-03:

```python
import json, flowsheet_model as fm, flowsheet_solver as fsv
def run(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
import flowsheet_export as fe, equipment_ports as ep
for k in ("haber_rec", "nested_recycle", "dist_eth_az", "rxn_flash_col", "smr_eq"):
    fs, B, S = run(k); rows, summ = fe.compute_utilities_from_duties(fs); cob = {s[0] for s in summ}
    print(k, [(b.name, round(b.duty, 1)) for b in B.values() if abs(b.duty) > 1 and b.name not in cob])
    if k == "haber_rec": print("  servicios netos", round(sum(r["flowrate"]*r["price_usd_per_unit"] for r in rows)), "USD/a")
t = ep.utility_consumption("cooling_water", 276.75); print(f"V-101 haber: {t:.0f} t/a de agua, {0.3*t:.0f} USD/a")
```

Salida en `main` `f47d5c8`:

```text
haber_rec [('V-101', -276.7)]
  servicios netos 124443 USD/a
nested_recycle [('V-101', 137.4)]
dist_eth_az [('T-101', 52.9)]
rxn_flash_col [('V-101', 31.2)]
smr_eq [('V-101', -30.3)]
V-101 haber: 138533 t/a de agua, 41560 USD/a
```

### CAL-09 · Torres y recipientes que retiran calor y no lo cobran
- **Gravedad:** media (#208 G1-09 media; #206 G1-04 alta; #208 G3-06 alta; #206 G3-22 baja). Cobrar esa agua no cambia el veredicto de ninguno de los cinco
- **Estado en main:** vigente. `talara` V-SYNGAS-AGUA quedó corregido
- **PR abierto:** #226 corrige en parte: `hda_full` V-101 pasa de −5 242 a +98,4 kW y `gas_sweet` V-102 a −444 kW, pero lo que queda sigue sin cobrarse; `hda` V-101 pasa a +16,0 kW y `talara` T-101 a −5 172 kW. Con ese PR aparecen además sin cobrar `ammonia` V-101 (55,7 kW) y `hda_full` T-101 (109 kW). #224 cambia la cifra de `hda` V-101 a −95,6 kW
- **Otros PR que cambian la salida del fragmento, sin evaluar el efecto:** #192, #220, #230, #232, #233.
- **Ejemplos:** `talara`, `hda_full`, `gas_sweet`, `cdu`, `hda`
- **Dónde:** bloques con duty negativo y sin fila de servicio. Agua antes del factor 0,40:

| Ejemplo | Bloque | Duty (kW) | Agua que falta |
|---|---|---:|---|
| `hda_full` | V-101 | −5 242 | 2,62 Mt/a, 787 169 USD/a |
| `talara` | T-101 | −5 236 | 2,62 Mt/a, 786 238 USD/a |
| `talara` | T-201 | −193 | unos 29 000 USD/a, calculado aquí |
| `gas_sweet` | V-102 | −1 625 | 813 629 t/a, 244 089 USD/a |
| `cdu` | T-101 | −1 106,8 | unos 166 000 USD/a |
| `hda` | V-101 | −96,4 | unos 14 500 USD/a |

- **Actual:** ninguno de esos duties aparece en la tabla de servicios y tampoco hay equipo que los retire.
- **Esperado:** todo calor distinto de cero necesita un servicio o un intercambio declarado; si el bloque es adiabático, su duty debe ser cero. **Fuente:** primera ley, con los duties del propio solver y `equipment_ports.utility_consumption`.
- **Efecto / Nota:** la causa es la regla de CAL-01. En `cdu`, los 1 106,8 kW son el 51 % de lo que da el horno F-101, sin condensador ni recirculaciones dibujadas. El duty de `hda_full` V-101 es consecuencia de evaluar el efluente S-5-hot como líquido (#208 G3-05 y #206 G3-06): al corregir la fase, casi desaparece. En `talara`, V-SYNGAS-AGUA tenía antes −547 kW; hoy ese bloque tiene −7,1 kW, porque el PR #197, ya fusionado, pasó la carga al enfriador.

Reproducción de #208 G1-09, con el preludio 8.1:

```python
for k, b in (('cdu', 'T-101'), ('hda', 'V-101'), ('nested_recycle', 'V-101')):
    r, S, B, U = sim(k); print(k, b, round(B[b]['duty_kW'], 1), 'kW; servicio:', U.get(b))
```

Salida en `main` `f47d5c8`:

```text
cdu T-101 -1106.8 kW; servicio: None
hda V-101 -96.4 kW; servicio: None
nested_recycle V-101 137.4 kW; servicio: None
```

Reproducción de #206 G1-04:

```python
import examples_registry as r, flowsheet_solver as f
def caso(k):
    fs=r.load_example(k); f.solve(fs)
    return {s.name:s for s in fs.streams.values()},{b.name:b for b in fs.blocks.values()},fs
import flowsheet_export as x
for k in ('distillation','hda','methanol','ammonia','cdu'):
    s,b,fs=caso(k); cob={q[0]:q for q in x.compute_utilities_from_duties(fs)[1]}
    cw=sum(abs(b[n].duty) for n,q in cob.items() if q[1]=='cooling_water')
    omit=[(n,'condensador',-o._Q_cond_kW) for n,o in b.items() if getattr(o,'_Q_cond_kW',0)]
    omit+=[(n,'interenfriado',o._q_intercool_kW) for n,o in b.items() if getattr(o,'_q_intercool_kW',0)]
    omit+=[(n,'duty',-o.duty) for n,o in b.items() if o.duty<-1 and n not in cob]
    print(k,'agua cobrada a %.0f kW; sin cobrar:' % cw,[(n,m,round(q,1)) for n,m,q in omit])
```

Salida en `main` `f47d5c8`:

```text
distillation agua cobrada a 92 kW; sin cobrar: [('T-101', 'condensador', 118.7)]
hda agua cobrada a 764 kW; sin cobrar: [('T-101', 'condensador', 103.3), ('K-101', 'interenfriado', 62.7), ('V-101', 'duty', 96.4)]
methanol agua cobrada a 1045 kW; sin cobrar: [('K-101', 'interenfriado', 529.4)]
ammonia agua cobrada a 731 kW; sin cobrar: [('K-101', 'interenfriado', 594.5)]
cdu agua cobrada a 1247 kW; sin cobrar: [('T-101', 'duty', 1106.8)]
```

Reproducción de #206 G3-22, con el preludio 6.3:

```python
for k, n in (("hda_full", "V-101"), ("talara", "T-101"), ("gas_sweet", "V-102")):
    r, x = R(L(k)); q = -bl(r, n)[n]; c = ep.utility_consumption("cooling_water", q); print(k, n, q, "kW; cobrado:", ut(r, n), "; agua", round(c), "t/a", round(.3*c), "USD/a")
```

Salida en `main` `f47d5c8`:

```text
hda_full V-101 5241.8 kW; cobrado: [] ; agua 2623895 t/a 787169 USD/a
talara T-101 5235.6 kW; cobrado: [] ; agua 2620792 t/a 786238 USD/a
gas_sweet V-102 1625.4 kW; cobrado: [] ; agua 813629 t/a 244089 USD/a
```

Fragmento de #208 G3-06 omitido aquí: está en CAL-01.

### CAL-10 · Flashes, un separador y una columna que cambian calor sin servicio
- **Gravedad:** media (#208 G1-09 media; #206 G2-03 alta; #208 G2-18 baja). El original alto de #206 lo era por `haber_rec` (CAL-08)
- **Estado en main:** vigente
- **PR abierto:** #226 cambia la cifra: `smr_eq` V-101 deja de tener duty apreciable y `rxn_flash_col` V-101 sube a 39,4 kW. #223 lo lleva a 32,8 kW. #234 quita de `dist_eth_az` el vapor declarado a mano, con lo que T-101 queda sin ningún cobro
- **Otros PR que cambian la salida del fragmento, sin evaluar el efecto:** #224, #232.
- **Ejemplos:** `nested_recycle`, `rxn_flash_col`, `dist_eth_az`, `smr_eq`
- **Dónde:** V-101 de `nested_recycle` y de `rxn_flash_col` (flash), T-101 de `dist_eth_az` y V-101 de `smr_eq`.
- **Actual:** `nested_recycle` V-101 recibe 137,4 kW con flash a 350 K; `dist_eth_az` T-101, 52,9 kW; `rxn_flash_col` V-101, 31,2 kW a T fija de 360 K; `smr_eq` V-101 cede 30,3 kW. Ninguno tiene fila automática.
- **Esperado:** el calor cobrado o un calentador previo. **Fuente:** balance de energía del solver contra la tabla de servicios. En `rxn_flash_col`, el latente del agua y el etanol evaporados es de 39,2 kW con CoolProp.
- **Efecto / Nota:** los 39,2 kW no contradicen los 31,2 kW: el primero es solo el latente a 360 K y el segundo es el balance completo del bloque. El código llama «adiabático» a un flash que fija la temperatura y por eso necesita calor. En `nested_recycle` parte del duty viene de la entrada a 289 °C, ya conocida (#208 G1-21). En `dist_eth_az` el costo existe a mano: `opex_extras` declara 5 000 t/a de vapor MP para el rehervidor (#206 G2-04).

Reproducción de #208 G2-18, con el preludio 8.2:

```python
fs, B, s = L("rxn_flash_col"); print("V-101 duty", B["V-101"].duty, "kW | servicios:", [u[0] for u in se._costing(fs)["utilities_summary"]])
import CoolProp.CoolProp as CP
v = s["S-CO2-vapor"]; q = sum(v.mass_flow*v.composition[c]/T_A*(CP.PropsSI("H","T",360.15,"Q",1,f)-CP.PropsSI("H","T",360.15,"Q",0,f))/1e3 for c, f in (("water","Water"),("ethanol","Ethanol")))
print("latente del agua y etanol evaporados [kW]", q)
```

Salida en `main` `f47d5c8`:

```text
V-101 duty 31.177729469949313 kW | servicios: ['R-101', 'E-101', 'T-101']
latente del agua y etanol evaporados [kW] 39.21108710619108
```

Fragmento de #208 G1-09 omitido aquí: está en CAL-09. Fragmento de #206 G2-03 omitido aquí: está en CAL-08; los dos cubren estos bloques.

### CAL-11 · Las columnas no pagan el condensador, y el de `ethylene_crk` necesita refrigeración
- **Gravedad:** media (#208 G1-10 media; #206 G1-04 alta; #208 G5-09 alta; #206 G5-14 media). Ningún veredicto depende de ello; en `ethylene_crk` serían 7 125 USD/a con el factor
- **Estado en main:** vigente
- **PR abierto:** ninguno lo corrige. #224 cambia la cifra: `distillation` 113,1 kW, `hda` 102,7 kW, `ethylene_crk` 19,4 kW (24 435 USD/a) y `acetic` 10,2 kW. #223 deja `ethylene_crk` en 13,5 kW con el tope a −59,7 °C
- **Otros PR que cambian la salida del fragmento, sin evaluar el efecto:** #226, #232, #233.
- **Ejemplos:** `distillation`, `hda`, `ethylene_crk`, `acetic`, `hda_full`, `industrial`
- **Dónde:** columnas activas; el `duty` del bloque es solo el del rehervidor. Costos antes del factor 0,40:

| Ejemplo | Columna | Q_cond (kW) | Tope (°C) | Servicio que falta |
|---|---|---:|---:|---|
| `distillation` | T-101 | −118,7 | 81 | agua, unos 17 800 USD/a |
| `hda` | T-101 | −103,3 | 85 | agua, unos 15 500 USD/a |
| `ethylene_crk` | T-101 | −14,1 | −42,7 | refrigeración, 2 226 t/a y 17 812 USD/a |
| `acetic` | T-101 | −10,3 | 65 | agua, 5 161 t/a y 1 548 USD/a |
| `hda_full` | T-102 | −1 571,1 | 82 | agua, unos 235 900 USD/a |
| `industrial` | T-201 | −127,3 | 65 | agua, unos 19 100 USD/a |

  Las dos últimas salen del fragmento propio; el efecto en `hda_full` T-102 ya lo señalaba el PR #197, sin el costo.
- **Actual:** cada columna paga el vapor de su rehervidor y nada por el calor que retira el condensador. En `ethylene_crk` paga 1 159 USD/a de vapor LP por 3,64 kW y no aparece la refrigeración.
- **Esperado:** el condensador debe retirar (R + 1)·D·λ más el subenfriamiento del destilado, con un servicio más frío que el tope. En `ethylene_crk` hace falta refrigeración por debajo de −43 °C: como referencia, el etileno puro satura a unos −37 °C a la presión de una columna C2 de patente [F8.5-5]. **Fuente:** primera ley con `_Q_cond_kW`, calculado por el propio solver, y `equipment_ports.UTILITIES`.
- **Efecto / Nota:** en `distillation`, T-101 recibe 187,7 kW y E-102 retira 73,2 kW: solo condensa el destilado (D·λ = 62,3 kW), no el reflujo. La suma de calores es 129,7 kW y las corrientes externas solo ganan 11,1 kW; sobran 118,6 kW. El valor está en `_golden.json` como `max_energy_imbalance`, sin aviso en el estado. `AUDITORIA_HARDCODEO_2026.md` separó Q_reb y Q_cond para el balance, no para el cobro. El Q_cond de `ethylene_crk` cambiará cuando se corrija D3.1.

  **Difieren:** #208 G1-10 da para `hda` un desbalance de 114,9 kW por el condensador; #206 G1-04 da 103,3 kW. Se sostiene 103,3 kW. El `max_energy_imbalance` de `hda` (114,86 kW) es el residuo de R-101, el calor de reacción, y no el de la columna; el fragmento lo separa por bloque.

Reproducción de #208 G1-10, con el preludio 8.1:

```python
from CoolProp.CoolProp import PropsSI
import json
r, S, B, U = sim('distillation')
h = lambda x, T: PropsSI('H', 'T', T, 'P', 101300, x) / 1000
f = 10000e3 / (8760*3600); dH = f * .5 * sum(h(x, 318.15) - h(x, 298.15) for x in ('Benzene', 'Toluene'))
Q = sum(b['duty_kW'] for b in B.values()); print({k: round(b['duty_kW'], 1) for k, b in B.items()})
print('suma calores', Q, 'dH externo', dH, 'sobra', Q - dH)
g = json.load(open('data/examples/_golden.json')); print({k: g[k]['max_energy_imbalance'] for k in ('distillation', 'hda')})
```

Salida en `main` `f47d5c8`:

```text
{'P-101': 0.0, 'E-101': 34.4, 'T-101': 187.7, 'E-102': -73.2, 'E-103': -19.1}
suma calores 129.73429654445295 dH externo 11.087727323921854 sobra 118.64656922053109
{'distillation': 118.658654, 'hda': 114.862977}
```

```python
import examples_registry as er, flowsheet_solver as fsv
from stream_enthalpy import stream_enthalpy_kW as H
fs = er.load_example("hda"); fsv.solve(fs)
for b in fs.blocks.values():
    i = [s for s in fs.streams.values() if s.dst == b.id]; o = [s for s in fs.streams.values() if s.src == b.id]
    if i and o:
        r = sum(map(H, o)) - sum(map(H, i)) - b.duty
        if abs(r) > 1: print(b.name, "residuo", round(r, 2), "kW | Q_cond", round(b._Q_cond_kW or 0, 2) if b.column_active else "-")
```

```text
R-101 residuo 114.86 kW | Q_cond -
T-101 residuo -103.26 kW | Q_cond -103.26
K-101 residuo -67.63 kW | Q_cond -
```

Reproducción de #208 G5-09:

```python
import examples_registry as er, flowsheet_solver as fsv, flowsheet_export as fx, equipment_ports as ep
for k in ("ethylene_crk", "acetic"):
    fs = er.load_example(k); fsv.solve(fs)
    b = [b for b in fs.blocks.values() if b.name == "T-101"][0]
    print(k, "Q_reb", round(b._Q_reb_kW, 2), "Q_cond", round(b._Q_cond_kW, 2), [u for u in fx.compute_utilities_from_duties(fs)[1] if u[0] == "T-101"])
    if k == "ethylene_crk":
        c = ep.utility_consumption("refrigeration", b._Q_cond_kW)
        print([(s.name, round(s.temperature, 1)) for s in fs.streams.values() if s.src == b.id], round(c), "t/ano", round(c*8), "USD/ano")
```

Salida en `main` `f47d5c8`:

```text
ethylene_crk Q_reb 3.64 Q_cond -14.12 [('T-101', 'steam_LP', 'tm', 57.97098914502677, 1159.4197829005354)]
[('S-etileno', -42.7), ('S-offgas', -26.4)] 2226 t/ano 17812 USD/ano
acetic Q_reb 2.18 Q_cond -10.31 [('T-101', 'steam_MP', 'tm', 36.39397188230367, 909.8492970575917)]
```

Reproducción de #206 G5-14:

```python
import examples_registry as er, flowsheet_solver as fz, flowsheet_export as fx, equipment_ports as ep
for k in ('ethylene_crk','acetic'):
    fs=er.load_example(k); fz.solve(fs); b=[b for b in fs.blocks.values() if b.name=='T-101'][0]
    T=min(s.temperature for s in fs.streams.values() if s.src==b.id); u='refrigeration' if T<30 else 'cooling_water'
    c=ep.utility_consumption(u,b._Q_cond_kW)
    print(k,'Qreb %.1f Qcond %.1f kW, tope %.1f C'%(b._Q_reb_kW,b._Q_cond_kW,T),'| cobrado:',[(s[1],round(s[4])) for s in fx.compute_utilities_from_duties(fs)[1] if s[0]=='T-101'],
          '| falta: %s %.0f t/a, %.0f USD/a'%(u,c,c*ep.UTILITIES[u]['price']))
```

Salida en `main` `f47d5c8`:

```text
ethylene_crk Qreb 3.6 Qcond -14.1 kW, tope -42.7 C | cobrado: [('steam_LP', 1159)] | falta: refrigeration 2226 t/a, 17812 USD/a
acetic Qreb 2.2 Qcond -10.3 kW, tope 65.0 C | cobrado: [('steam_MP', 910)] | falta: cooling_water 5161 t/a, 1548 USD/a
```

```python
import examples_registry as er, flowsheet_solver as fsv, flowsheet_export as fx, equipment_ports as ep
for k, n in (("distillation", "T-101"), ("hda", "T-101"), ("hda_full", "T-102"), ("industrial", "T-201")):
    fs = er.load_example(k); fsv.solve(fs); b = next(b for b in fs.blocks.values() if b.name == n)
    T = min(s.temperature for s in fs.streams.values() if s.src == b.id); c = ep.utility_consumption("cooling_water", b._Q_cond_kW)
    print(k, n, "Q_cond", round(b._Q_cond_kW, 1), "kW, tope", round(T, 1), "C, cobrado", [u[1] for u in fx.compute_utilities_from_duties(fs)[1] if u[0] == n], "| agua que falta", round(c), "t/a", round(.3*c), "USD/a")
```

```text
distillation T-101 Q_cond -118.7 kW, tope 81.0 C, cobrado ['steam_LP'] | agua que falta 59397 t/a 17819 USD/a
hda T-101 Q_cond -103.3 kW, tope 85 C, cobrado ['steam_LP'] | agua que falta 51689 t/a 15507 USD/a
hda_full T-102 Q_cond -1571.1 kW, tope 82 C, cobrado ['steam_LP'] | agua que falta 786467 t/a 235940 USD/a
industrial T-201 Q_cond -127.3 kW, tope 65 C, cobrado ['steam_LP'] | agua que falta 63721 t/a 19116 USD/a
```

Fragmento de #206 G1-04 omitido aquí: está en CAL-09.

### CAL-12 · Hornos de fuego directo que pagan vapor, que no alcanza su temperatura
- **Gravedad:** media (#206 G2-06 media; #206 G3-11 media)
- **Estado en main:** vigente
- **PR abierto:** #232 lo corrige: los siete hornos pasan a `fuel_gas`. #226 cambia la cifra de los tres de `talara` (10 282, 2 328 y 1 090 kW), sin corregir
- **Ejemplos:** `talara`, `haber_rec`, `feed_effluent`, `hen`, `bypass`
- **Dónde:** equipos `Fired heater — non-reformer`. Costos antes del factor 0,40; el vapor HP condensa a 251,8 °C:

| Ejemplo | Horno | Salida (°C) | Duty (kW) | Vapor cobrado | USD/a | Con `fuel_gas` |
|---|---|---:|---:|---|---:|---:|
| `talara` | F-101 | 360 | 10 052 | HP | 5 461 125 | 2 237 579 |
| `talara` | F-HTN | 340 | 2 014 | HP | 1 094 342 | 448 375 |
| `talara` | F-HTF | 310 | 895 | HP | 486 031 | 199 144 |
| `feed_effluent` | F-101 | 250 | 386 | HP | 209 568 | 85 860 |
| `hen` | F-101 | 260 | 347 | HP | 188 753 | 77 334 |
| `haber_rec` | F-101 | 400, entra a 48,3 | 222 | HP | 120 770 | 49 483 |
| `bypass` | F-101 | 90 | 603 | LP | 191 882 | 134 252 |

  `bypass` no estaba en los originales; lo nombran los PR #194 y #232 y se comprobó con el fragmento propio. Ahí el vapor sí alcanza la temperatura: el defecto es solo cobrar vapor a un horno.
- **Actual:** los siete hornos se cobran con vapor. En `talara` suman 7,04 M USD/a. En `feed_effluent` la diferencia con la salida es de 1,8 °C.
- **Esperado:** combustible, como ya se cobra en los hornos de `smr_eq` y `ethane_pfr`. Los tres de `talara` costarían 2,89 M USD/a, 2,4 veces menos; el de `haber_rec`, 164,9 t/a de gas. **Fuente:** segunda ley, saturación del agua (IF97 y CoolProp) y precios de `equipment_ports.UTILITIES`.
- **Efecto / Nota:** `autoselect_heat_source` decide con la temperatura media (224 °C en `haber_rec`, por debajo del umbral de 260 °C), no con la de salida ni con el tipo de equipo.

  **Difieren:** #206 G3-11 dice que el caso no era conocido, y #208 G3-12 dice que sí. Se sostiene lo segundo: el PR #194 no los corrige, pero en «Para Karma» nombra `bypass` F-101, `feed_effluent`, `haber_rec` y `hen` F-101, y `talara` F-HTN, F-HTF y F-101. También constan en `docs/A2_IF97_SOLVER.md`.

Reproducción de #206 G2-06:

```python
import json, flowsheet_model as fm, flowsheet_solver as fsv
def run(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
import flowsheet_export as fe, equipment_ports as ep, steam_tables as st
fs, B, S = run("haber_rec"); b = B["F-101"]
print([s for s in fe.compute_utilities_from_duties(fs)[1] if s[0] == "F-101"], "T media", fe.block_avg_temperature(fs, b.id), "T salida", S["S-precal"].temperature)
print("Tsat a 41,013 bar:", round(st._tsat(4.1013)-273.15, 1), "C"); t = ep.utility_consumption("fuel_gas", b.duty)
print(f"con gas: {t:.1f} t/a, {300*t:.0f} USD/a")
```

Salida en `main` `f47d5c8`:

```text
[('F-101', 'steam_HP', 'tm', 4313.232100080489, 120770.49880225369)] T media 224.15 T salida 400
Tsat a 41,013 bar: 251.8 C
con gas: 164.9 t/a, 49483 USD/a
```

Reproducción de #206 G3-11, con el preludio 6.3:

```python
print("Tsat 41,013 bar:", round(P("T", "P", 41.013e5, "Q", 0, "Water")-273.15, 1), "C")
for k, ns in (("talara", ("F-101", "F-HTN", "F-HTF")), ("feed_effluent", ("F-101",)), ("hen", ("F-101",))):
    r, x = R(L(k))
    for n in ns:
        i = next(b["id"] for b in r["blocks"] if b["name"] == n); q = bl(r, n)[n]; c = ep.utility_consumption("fuel_gas", q)
        print(k, n, "sale a", next(s["temperature_C"] for s in r["streams"] if s["src"] == i), "C", round(q), "kW", ut(r, n)[0][1:], "| fuel_gas", round(300*c), "USD/a")
```

Salida en `main` `f47d5c8`:

```text
Tsat 41,013 bar: 251.8 C
talara F-101 sale a 360.0 C 10052 kW ('steam_HP', 195040, 5461125) | fuel_gas 2237579 USD/a
talara F-HTN sale a 340.0 C 2014 kW ('steam_HP', 39084, 1094342) | fuel_gas 448375 USD/a
talara F-HTF sale a 310.0 C 895 kW ('steam_HP', 17358, 486031) | fuel_gas 199144 USD/a
feed_effluent F-101 sale a 250.0 C 386 kW ('steam_HP', 7485, 209568) | fuel_gas 85860 USD/a
hen F-101 sale a 260.0 C 347 kW ('steam_HP', 6741, 188753) | fuel_gas 77334 USD/a
```

```python
import examples_registry as er, flowsheet_solver as fsv, flowsheet_export as fx, equipment_ports as ep
fs = er.load_example("bypass"); fsv.solve(fs); b = next(b for b in fs.blocks.values() if b.name == "F-101")
u = next(u for u in fx.compute_utilities_from_duties(fs)[1] if u[0] == "F-101")
print("bypass F-101", b.eq_type, round(b.duty, 1), "kW, sale a", [round(s.temperature, 1) for s in fs.streams.values() if s.src == b.id], "C,", u[1], round(u[4]), "USD/a | con fuel_gas", round(300*ep.utility_consumption("fuel_gas", b.duty)))
```

```text
bypass F-101 Fired heater — non-reformer 603.1 kW, sale a [90] C, steam_LP 191882 USD/a | con fuel_gas 134252
```

### CAL-13 · El aerocondensador de `rankine` y `nuclear` paga agua, y la paga dos veces
- **Gravedad:** media (#208 G6-11 media; #206 G6-12 media)
- **Estado en main:** vigente
- **PR abierto:** #234 lo corrige en parte: en `nuclear` quita las 50 000 t/a declaradas y deja solo el agua automática, que un aerocondensador tampoco debe pagar. `rankine` no cambia. #232 no cambia el caso
- **Ejemplos:** `rankine`, `nuclear`
- **Dónde:** CON-101 (`Heat exch. — air cooler`) y la fila de `opex_extras` «Agua de enfriamiento (condensador)».
- **Actual:** 50 000 t/a declaradas a 0,05 USD/t (2 500 USD/a), más el agua automática a 0,30 USD/t: 3 579 t/a en `rankine` y 3 080 t/a en `nuclear`, 1 074 y 924 USD/a. Con el factor 0,40 quedan 1 432 y 1 232 t/a, 429 y 370 USD/a.
- **Esperado:** un solo cobro, según el equipo: electricidad de ventiladores si es aerocondensador, o agua si es un condensador de superficie. En ese caso, los 7,15 kW de `rankine` con 15 °C de salto piden unos 3 600 t/a, no 50 000. **Fuente:** Q = m·Cp·ΔT; el duty se comprobó con IF97 (7,149 kW).
- **Efecto / Nota:** con el caudal declarado el agua se calentaría apenas 1,1 °C en `rankine` y 0,9 °C en `nuclear`. El PR #194 corrigió el vapor de estos ejemplos, no el agua. Las cifras de los dos originales difieren solo porque #208 G6-11 da el agua automática después del factor 0,40 y #206 G6-12 la da antes.

Reproducción de #208 G6-11:

```python
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/rankine.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
q=-B['CON-101']['duty_kW'];print(Q['CON-101']['Type'],q,'t/a a 15 K',q*31536/4.18/15,'dT con 50000 t',q*31536/50000/4.18)
print([u for u in r['costing']['utilities'] if 'Cooling' in u['name']])
```

Salida en `main` `f47d5c8`:

```text
Heat exch. — air cooler 7.149540020208608 t/a a 15 K 3595.9791718867414 dT con 50000 t 1.0787937515660224
[{'name': 'Cooling water (PFD-util, HI×0.40)', 'units': 'tm', 'time_basis': 'year', 'flowrate': 1431.5421846177694, 'price_usd_per_unit': 0.3, 'stream': 'Utilities'}]
```

Reproducción de #206 G6-12:

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
for k in ("rankine", "nuclear"):
    r = R(k); d = json.load(open(f"data/examples/{k}.json"))
    c = next(b for b in r["blocks"] if b["name"] == "CON-101"); x = d["opex_extras"][1]
    print(k, c["eq_type"], "|", [u for u in r["costing"]["utilities_summary"] if u[0] == "CON-101"], "| extra t:", x["flowrate"], "| ΔT °C:", round(-c["duty_kW"]*31536e3/(x["flowrate"]*1e3*4.18), 2))
```

Salida en `main` `f47d5c8`:

```text
rankine Heat exch. — air cooler | [['CON-101', 'cooling_water', 'tm', 3578.855461544423, 1073.656638463327]] | extra t: 50000.0 | ΔT °C: 1.08
nuclear Heat exch. — air cooler | [['CON-101', 'cooling_water', 'tm', 3079.919414965778, 923.9758244897333]] | extra t: 50000.0 | ΔT °C: 0.93
```

### CAL-14 · La torre de `cooling` paga su propia agua de enfriamiento
- **Gravedad:** media (#206 G4-12 media)
- **Estado en main:** vigente
- **PR abierto:** #232 lo corrige en parte: la torre deja de pagar su agua y el CUT baja a 8 053 USD/a. Quedan sin cobrar el ventilador y la reposición, y el precio de venta no cambia
- **Ejemplos:** `cooling`
- **Dónde:** CT-101 y el precio de `S-cold`.
- **Actual:** se cobran 1 013 887 t/a de agua de enfriamiento, 304 166 USD/a (121 666 con el factor 0,40), a la torre que la produce. Es el 94 % del CUT, que vale 129 720 USD/a. A la vez, el ejemplo vende esa agua a 1,00 USD/t, cuando el catálogo la valora en 0,30.
- **Esperado:** 0 USD de agua de enfriamiento; en su lugar, reposición, tratamiento y ventilador. Con 0,30 USD/t el ingreso sería de 270 000 USD/a en vez de 900 000. **Fuente:** contradicción interna con `econ_defaults.py`.
- **Efecto / Nota:** el cobro ya estaba anotado en el PR #194, «Para Karma», sin corregir. El precio de venta es nuevo.

Reproducción de #206 G4-12, con el preludio 6.4:

```python
o = R(L('cooling')); serv(o, 'CT-101'); print(o['economics']['opex_usd_yr'])
```

Salida en `main` `f47d5c8`:

```text
CT-101 cooling_water 1013886.6 tm 304166 USD/año
{'revenue': 900000.0, 'crm': 0.0, 'cut': 129719.74101560643, 'cwt': 0.0, 'col': 300000.0}
```

### CAL-15 · El calor de los interenfriadores de los compresores no se cobra
- **Gravedad:** media (#208 G1-11 media; #208 G3-07 media; #208 G6-28 baja; #206 G1-04 alta; #206 G2-15 baja; #206 G3-21 baja; #206 G5-08 media)
- **Estado en main:** vigente
- **PR abierto:** #232 lo corrige: cobra agua de enfriamiento y costea los interenfriadores. En `methanol` el CUT sube a 624 923 USD/a y el VPN baja de 10,6 a 9,0 M USD. El propio PR pregunta si esa agua, que entra a 30 °C, puede enfriar el gas hasta los 25 °C que supone el solver
- **Otros PR que cambian la salida del fragmento, sin evaluar el efecto:** #224, #226, #233.
- **Ejemplos:** `industrial`, `ammonia`, `gas_expander`, `methanol`, `hda_full`, `talara`, `hda`, `haber_rec`, `hno3`, `ldpe`, `smr_eq`, `acetic`, `ethylene_crk`, `air_sep`
- **Dónde:** compresores que el solver calcula en varias etapas. Agua antes del factor 0,40:

| Ejemplo | Compresor | Etapas | Calor retirado (kW) | Agua que falta |
|---|---|---:|---:|---|
| `industrial` | K-101 | 4 | 1 906,6 | 954 376 t/a |
| `ammonia` | K-101 | 4 | 594,5 | 89 271 USD/a |
| `gas_expander` | K-101 | 2 | 571,5 | 286 094 t/a, 85 828 USD/a |
| `methanol` | K-101 | 4 | 529,4 | 79 496 USD/a |
| `hda_full` | K-102 | 3 | 354,9 | 177 632 t/a |
| `talara` | K-H2-BOOST y K-101 | 2 y 3 | 96,5 y 79,1 | 48 284 y 39 598 t/a |
| `hda` | K-101 | 3 | 62,7 | 9 413 USD/a |
| `haber_rec` | K-101 | 4 | 61,9 | 30 991 t/a, 9 297 USD/a |
| `hno3` | K-101 | 2 | 42,4 | 21 214 t/a |
| `ldpe` | K-101, K-102 y K-103 | 2 cada uno | 16,6 en total | 8 330 t/a, 2 499 USD/a |
| `smr_eq` | K-101 | 3 | 16,0 | 8 005 t/a, 2 401 USD/a |
| `acetic` | K-101 | 3 | 9,1 | 4 571 t/a, 1 371 USD/a |
| `ethylene_crk` | K-101 | 2 | 5,5 | 2 736 t/a, 821 USD/a |
| `air_sep` | K-101 | 2 | 3,7 | sin cifra en el original |

- **Actual:** el solver retira ese calor (`_q_intercool_kW`) y lo muestra como diagnóstico, pero a esos compresores solo se les cobra electricidad. Tampoco se costea el área de los interenfriadores.
- **Esperado:** agua de enfriamiento para ese calor, a unos 150 USD/(kW·a) con la tabla del repo, y el costo de los equipos. **Fuente:** primera ley y `equipment_ports.UTILITIES`; en `air_sep` se comprobó con entalpías de CoolProp.
- **Efecto / Nota:** en `ammonia` son 594,5 kW frente a los 635,7 kW de todo el E-102. En `industrial`, las 954 000 t/a se suman a 2,57 Mt/a que ya se cobran. En `gas_expander` el compresor sale a 171 °C con dos etapas; sin interenfriar saldría a unos 378 °C (γ = 1,4), lo que cambia la lección del ejemplo, y el nombre del bloque no avisa. En `air_sep` la descarga de 138,8 °C es coherente con dos etapas; una sola daría 284 °C. El interenfriado implícito está declarado en `AUDITORIA_HARDCODEO_2026.md` y en `AUDITORIA_MOTOR_2026-11.md`; que no se cobre, no.

  **Difieren:** #208 G3-07 da 1 907 kW en `industrial` y 355 kW en `hda_full`; #206 G3-21 da 2 035 kW (305 555 USD/a) y 383 kW (57 580 USD/a). Se sostiene la primera cifra como calor de los interenfriadores. La segunda resta la entalpía ganada por el gas a toda la potencia del eje, e incluye la pérdida mecánica del 5 % (133,5 y 28,0 kW), que no sale por el interenfriador. El resto, menos de 6 kW, es redondeo del balance por entalpías.

Reproducción de #208 G1-11, con el preludio 8.1:

```python
import flowsheet_solver as fsv, equipment_ports as ep
u = ep.utility_consumption('cooling_water', 1.0) * ep.UTILITIES['cooling_water']['price']
for k in ('ammonia', 'methanol', 'hda'):
    fs = er.load_example(k); fsv.solve(fs); b = [x for x in fs.blocks.values() if x.name == 'K-101'][0]
    print(k, b._n_stages, 'etapas', round(b._q_intercool_kW, 1), 'kW', round(b._q_intercool_kW * u), 'USD/a; servicios:', [x[0:2] for x in sim(k)[0]['costing']['utilities_summary'] if x[0] == 'K-101'])
```

Salida en `main` `f47d5c8`:

```text
ammonia 4 etapas 594.5 kW 89271 USD/a; servicios: [['K-101', 'electricity']]
methanol 4 etapas 529.4 kW 79496 USD/a; servicios: [['K-101', 'electricity']]
hda 3 etapas 62.7 kW 9413 USD/a; servicios: [['K-101', 'electricity']]
```

Reproducción de #208 G3-07, con el preludio 8.3:

```python
for k in ("industrial", "gas_expander", "hda_full", "talara", "hno3"):
    fs, s, b = L(k); u = U(fs)
    for x in b.values():
        q = getattr(x, "_q_intercool_kW", 0) or 0
        if q > 20: print(k, x.name, round(q, 1), "etapas", x._n_stages, "cobrado:", u[x.name][0], "| agua t/a", round(ep.utility_consumption("cooling_water", q)))
print("una etapa, γ=1.4:", 298.15*(1+((10.013/1.013)**(0.4/1.4)-1)/.78)-273.15)
```

Salida en `main` `f47d5c8`:

```text
industrial K-101 1906.6 etapas 4 cobrado: electricity | agua t/a 954376
gas_expander K-101 571.5 etapas 2 cobrado: electricity | agua t/a 286094
hda_full K-102 354.9 etapas 3 cobrado: electricity | agua t/a 177632
talara K-101 79.1 etapas 3 cobrado: electricity | agua t/a 39598
talara K-H2-BOOST 96.5 etapas 2 cobrado: electricity | agua t/a 48284
hno3 K-101 42.4 etapas 2 cobrado: electricity | agua t/a 21214
una etapa, γ=1.4: 378.30776998678004
```

Reproducción de #208 G6-28:

```python
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/air_sep.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
from CoolProp.CoolProp import PropsSI as P
m=1000/31536;w=B['K-101']['duty_kW'];g=m*(P('H','T',S['S-HP']['temperature_C']+273.15,'P',6e5,'Air')-P('H','T',298.15,'P',101300,'Air'))/1e3
print(w,g,'interenfriador',w*.95-g);print([u[:2] for u in r['costing']['utilities_summary']])
```

Salida en `main` `f47d5c8`:

```text
7.7595365479179295 3.6297765175197934 interenfriador 3.7417832030022393
[['K-101', 'electricity'], ['E-101 posenfriador', 'cooling_water']]
```

Reproducción de #206 G2-15:

```python
import json, flowsheet_model as fm, flowsheet_solver as fsv
def run(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
import equipment_ports as ep
for k in ("smr_eq", "haber_rec"):
    b = run(k)[1]["K-101"]; t = ep.utility_consumption("cooling_water", b._q_intercool_kW)
    print(k, "W", round(b.duty, 1), "kW, etapas", b._n_stages, ", Q interenfriado", round(b._q_intercool_kW, 1), f"kW -> {t:.0f} t/a, {.3*t:.0f} USD/a")
```

Salida en `main` `f47d5c8`:

```text
smr_eq W 24.7 kW, etapas 3 , Q interenfriado 16.0 kW -> 8005 t/a, 2401 USD/a
haber_rec W 87.3 kW, etapas 4 , Q interenfriado 61.9 kW -> 30991 t/a, 9297 USD/a
```

Reproducción de #206 G3-21, con el preludio 6.3:

```python
import stream_enthalpy as sh
for k, n, a, b in (("industrial", "K-101", "S-fresh", "S-1"), ("hda_full", "K-102", "S-H2-makeup", "S-H2-makeup-k")):
    r, x = R(L(k)); h = lambda s: sh.specific_enthalpy_kJ_kg(s["composition"], s["temperature_C"], s["phase"]); s1, s2 = st(r, a), st(r, b)
    q = bl(r, n)[n] - s1["mass_flow"]*1e3/8760/3600*(h(s2)-h(s1)); c = ep.utility_consumption("cooling_water", q); print(k, n, bl(r, n)[n], "kW; al agua", round(q), "kW ->", round(c), "t/a", round(.3*c), "USD/a")
```

Salida en `main` `f47d5c8`:

```text
industrial K-101 2669.9 kW; al agua 2035 kW -> 1018515 t/a 305555 USD/a
hda_full K-102 561.0 kW; al agua 383 kW -> 191933 t/a 57580 USD/a
```

```python
import examples_registry as er, flowsheet_solver as fsv
for k, n in (("industrial", "K-101"), ("hda_full", "K-102")):
    fs = er.load_example(k); fsv.solve(fs); b = next(b for b in fs.blocks.values() if b.name == n)
    q, m = b._q_intercool_kW, b._q_mechanical_loss_kW
    print(k, n, "interenfriado", round(q, 1), "+ pérdida mecánica", round(m, 1), "=", round(q + m, 1), "kW")
```

```text
industrial K-101 interenfriado 1906.6 + pérdida mecánica 133.5 = 2040.1 kW
hda_full K-102 interenfriado 354.9 + pérdida mecánica 28.0 = 382.9 kW
```

Reproducción de #206 G5-08:

```python
import examples_registry as er, flowsheet_solver as fz, equipment_ports as ep, flowsheet_export as fx
for k in ('gas_expander','ldpe','acetic','ethylene_crk'):
    fs=er.load_example(k); fz.solve(fs); rows,summ=fx.compute_utilities_from_duties(fs)
    q=sum(getattr(b,'_q_intercool_kW',0) or 0 for b in fs.blocks.values())
    t=ep.utility_consumption('cooling_water',q)
    comp=[b.name for b in fs.blocks.values() if (getattr(b,'_q_intercool_kW',0) or 0)>0]
    print(k,'%.1f kW -> %.0f t/a, %.0f USD/a'%(q,t,t*.3),'| servicios de',comp,':',sorted({u[1] for u in summ if u[0] in comp}))
```

Salida en `main` `f47d5c8`:

```text
gas_expander 571.5 kW -> 286094 t/a, 85828 USD/a | servicios de ['K-101'] : ['electricity']
ldpe 16.6 kW -> 8330 t/a, 2499 USD/a | servicios de ['K-101', 'K-102', 'K-103'] : ['electricity']
acetic 9.1 kW -> 4571 t/a, 1371 USD/a | servicios de ['K-101'] : ['electricity']
ethylene_crk 5.5 kW -> 2736 t/a, 821 USD/a | servicios de ['K-101'] : ['electricity']
```

Fragmento de #206 G1-04 omitido aquí: está en CAL-09 y cubre `ammonia`, `methanol` y `hda` con las mismas cifras.

### CAL-16 · El enfriador sale a 30 °C con agua que entra a 30 °C, y el aviso no llega al usuario
- **Gravedad:** media (#208 G2-08 media; #206 G1-14 media)
- **Estado en main:** vigente
- **PR abierto:** #232 lo corrige en parte: los dos pasan a `refrigeration` y un cruce térmico llega a `hx_warnings`, pero se cobra todo el duty como refrigeración, aunque el proceso entra a 85 °C en `solvent_rec` y a 500 °C en `ammonia`. El CUT de `solvent_rec` sube de 114 301 a 555 217 USD/a y su VPN baja de −0,36 a −3,35 M USD. #226 y #233 solo cambian el área de `ammonia` (25,6 y 28,5 m²)
- **Ejemplos:** `solvent_rec`, `ammonia`
- **Dónde:** E-102 de `solvent_rec` (S-cond) y E-102 de `ammonia` (S-4).
- **Actual:** la salida del proceso y la entrada del agua están a 30 °C, con un acercamiento de 0 °C. `solvent_rec` E-102 usa un ΔT de tabla de 15 °C y queda en 66,1 m². En `ammonia` el dimensionador usaría un ΔT de tabla de 40 °C y daría 31,8 m² si el área no estuviera fijada.
- **Esperado:** salida por encima de 30 °C: con ΔT = 0 en un extremo el área necesaria es infinita. **Fuente:** segunda ley y contradicción interna entre `equipment_ports.UTILITIES` y `dT_min` de `equipment_sizing.py`, que es de 10 °C. #208 G2-08 cita además la regla usual de 10 °F (5,6 °C) [F8.2-3], una fuente débil de la que el hallazgo no depende.
- **Efecto / Nota:** el dimensionador detecta el cruce térmico y lo anota en `_hx_diagnostics`, pero no llega a `hx_warnings`: los dos ejemplos salen `ok`. Los dos criterios de acercamiento, 10 °C y 5,6 °C, llevan a la misma conclusión.

Reproducción de #208 G2-08, con el preludio 8.2:

```python
fs, B, s = L("solvent_rec"); d = B["E-102"]._hx_diagnostics
import equipment_ports as ep
print("S-cond", s["S-cond"].temperature, "C | agua de enfriamiento entra a", ep.UTILITIES["cooling_water"]["T_range"][0], "C | S", B["E-102"].S, "| dTlm usado", d["dTlm"], d["data_source"], d["warnings"])
print("avisos visibles del solver sobre E-102:", [w for w in fsv.solve(fs).hx_warnings if "E-102" in w])
```

Salida en `main` `f47d5c8`:

```text
S-cond 30 C | agua de enfriamiento entra a 30 C | S 66.1279928278798 | dTlm usado 15.0 hardcoded_fallback ["cruce térmico: ΔT1=40.2, ΔT2=0.0 (ΔT_lm indefinido para flujo 'counter')", 'fallback: U/ΔT_lm de tabla (datos insuficientes para cálculo riguroso)']
avisos visibles del solver sobre E-102: []
```

Reproducción de #206 G1-14:

```python
import examples_registry as r, flowsheet_solver as f
def caso(k):
    fs=r.load_example(k); f.solve(fs)
    return {s.name:s for s in fs.streams.values()},{b.name:b for b in fs.blocks.values()},fs
import equipment_sizing as es, equipment_ports as ep
s,b,fs=caso('ammonia'); print('S-4',s['S-4'].temperature,'C; suministro de agua',ep.UTILITIES['cooling_water']['T_range'][0],'C')
b['E-102'].S_locked=False; S,d=es.size_heat_exchanger(b['E-102'],fs); print(round(S,1),'m2',d['warnings'])
```

Salida en `main` `f47d5c8`:

```text
S-4 30 C; suministro de agua 30 C
31.8 m2 ["cruce térmico: ΔT1=455.0, ΔT2=0.0 (ΔT_lm indefinido para flujo 'counter')", 'fallback: U/ΔT_lm de tabla (datos insuficientes para cálculo riguroso)']
```

### CAL-17 · El horno de `bread` se cobra dos veces, y una con vapor más frío que él
- **Gravedad:** media (#208 G4-07 alta; #206 G4-15 media). El vapor de más son 4 250 USD/a sobre un CUT de 18 657, y el veredicto no cambia
- **Estado en main:** vigente
- **PR abierto:** #232 lo corrige en parte: H-101 pasa a vapor HP, que sí alcanza los 220 °C, pero el doble cobro sigue y sube a 197,5 t/a (5 529 USD/a con el factor). #226 cambia apenas la cifra
- **Ejemplos:** `bread`
- **Dónde:** H-101 (`Heat exch. — floating head`) y la fila de `opex_extras` «Gas natural (horno H-101)».
- **Actual:** 80 t/a de gas (14 400 USD/a) más 425 t/a de vapor MP, 10 624 USD/a. Con el factor 0,40 son 170 t/a y 4 250 USD/a. El vapor de 11 bar g satura a 188 °C y el producto sale a 220 °C.
- **Esperado:** un solo servicio, el gas. **Fuente:** saturación del agua con IAPWS-IF97 y CoolProp; poder calorífico de 50 000 kJ/kg del catálogo.
- **Efecto / Nota:** las 80 t/a de gas equivalen a 127 kW para un duty de 25,4 kW: un horno al 20 %. El motor elige el vapor con la temperatura media, 126 °C. El PR #194 corrigió el cobro doble en calderas, no aquí, donde el equipo es un intercambiador de cabezal flotante.

Reproducción de #208 G4-07, con el preludio 8.4:

```python
from iapws import IAPWS97 as W
print('Tsat MP',round(W(P=1.2013,x=0).T-273.15,1)); fs,r,B,S=R('bread')
print(S['S-pan-cal'].temperature,round(B['H-101'].duty,2),U('bread')); print([o for o in fs.opex_extras if 'Gas' in o['name']])
```

Salida en `main` `f47d5c8`:

```text
Tsat MP 188.0
220 25.44 {'Steam LP (5 barg) (PFD-util, HI×0.40)': 0.4, 'Steam MP (11 barg) (PFD-util, HI×0.40)': 170.0}
[{'flowrate': 80.0, 'name': 'Gas natural (horno H-101)', 'price_usd_per_unit': 180.0, 'stream': 'Utilities', 'time_basis': 'year', 'units': 'tm'}]
```

Reproducción de #206 G4-15, con el preludio 6.4:

```python
o = R(L('bread')); serv(o, 'H-101'); print('Tsat 11 barg =', round(PropsSI('T', 'P', 12.013e5, 'Q', 0, 'Water') - 273.15, 1), '°C')
print([e['name'] + f": {e['flowrate']*e['price_usd_per_unit']}" for e in L('bread')['opex_extras']], round(80e3*50000/31536000, 1), 'kW de gas')
```

Salida en `main` `f47d5c8`:

```text
H-101 steam_MP 425.0 tm 10624 USD/año
Tsat 11 barg = 188.0 °C
['Levadura (S. cerevisiae): 37500.0', 'Gas natural (horno H-101): 14400.0'] 126.8 kW de gas
```

### CAL-18 · La caldera de recuperación E-FLEXIGAS genera vapor a 250 °C con gas que sale a 200 °C
- **Gravedad:** media (#206 G3-12 media)
- **Estado en main:** vigente
- **PR abierto:** #232 no lo corrige, pero lo avisa: el cruce térmico de E-FLEXIGAS llega a `hx_warnings`
- **Otros PR que cambian la salida del fragmento, sin evaluar el efecto:** #226.
- **Ejemplos:** `talara`
- **Dónde:** E-FLEXIGAS, servicio `bfw_to_steam_HP`.
- **Actual:** enfría el gas hasta 200 °C generando 78 337 t/a de vapor HP a 250 °C, con un crédito de 2 193 432 USD/a.
- **Esperado:** el gas no puede bajar de 250 °C mientras hierve agua a 250 °C: hace falta generar vapor MP o dejar la salida más caliente. **Fuente:** segunda ley, con la T_sat declarada en `equipment_ports.UTILITIES`.
- **Efecto / Nota:** `autoselect_heat_source` elige el nivel de generación con la temperatura media (más de 220 °C da vapor HP). Es la misma falta de comprobación de CAL-07, en el sentido de la recuperación. El factor 0,40 no se aplica a la generación, así que el crédito entra completo en el CUT.

Fragmento de #206 G3-12 omitido aquí: está en CAL-07 y su segunda línea de salida es este equipo.

### CAL-19 · La freidora de `potato_chips` usa vapor a solo 8 °C por encima del aceite
- **Gravedad:** media (#208 G4-13 media)
- **Estado en main:** vigente
- **PR abierto:** #232 no cambia el caso: exige 10 °C sobre las salidas de proceso y toma los 170 °C de S-chips, no los 180 °C del aceite, así que FR-101 sigue con vapor MP
- **Ejemplos:** `potato_chips`
- **Dónde:** FR-101.
- **Actual:** vapor MP (11 bar g), que condensa a 188 °C, para mantener el aceite a 180 °C. Son 507,8 t/a con el factor 0,40.
- **Esperado:** un nivel con al menos 20 °C de diferencia, el mínimo que declara el comentario de `autoselect_heat_source`: vapor HP o gas. **Fuente:** IAPWS-IF97 y el criterio escrito en `equipment_ports.py`.
- **Efecto / Nota:** no es un cruce de temperaturas, como en CAL-07, sino una diferencia por debajo del mínimo del propio repo. La temperatura media que usa el motor incluye la papa a 20 °C. Al repetir la búsqueda en los 66 ejemplos aparecen otros cuatro equipos con menos de 20 °C, que los originales no citan: `ldpe` R-101 (vapor HP, salida a 250 °C), `acetic` E-101 (MP, 180 °C), `quimpac` E-501 (LP, 143 °C) y `leche_gloria` E-107 (LP, 140 °C).

Reproducción de #208 G4-13, con el preludio 8.4:

```python
from iapws import IAPWS97 as W
print(U('potato_chips'),'Tsat',round(W(P=1.2013,x=0).T-273.15,1)); fs,r,B,S=R('potato_chips'); print(S['S-aceite'].temperature,S['S-vapor-agua'].temperature)
```

Salida en `main` `f47d5c8`:

```text
{'Steam MP (11 barg) (PFD-util, HI×0.40)': 507.8} Tsat 188.0
180 180
```

### CAL-20 · Mezcladores estáticos que pagan calor o frío
- **Gravedad:** baja (#208 G2-22 baja; #208 G5-24 baja; #206 G5-20 baja)
- **Estado en main:** vigente
- **PR abierto:** ninguno lo corrige. #226 cambia la cifra de `acetic`: M-101 baja a 5,8 kW y la mezcla sin calor externo quedaría a 65,3 °C
- **Ejemplos:** `acetic`, `haber_rec`, `soap`, `smr_eq`, `bypass`
- **Dónde:** M-101 (`Mixer — static`) en los cinco ejemplos.
- **Actual:** cobros antes del factor 0,40: `acetic`, 8,9 kW de vapor LP (2 829 USD/a); `haber_rec`, 4,39 kW de vapor LP (1 397 USD/a); `soap`, 4,1 kW de vapor LP (1 313 USD/a); `smr_eq`, −0,83 kW de agua (125 USD/a), y `bypass`, −0,63 kW de agua (95 USD/a).
- **Esperado:** duty 0 y temperatura de mezcla calculada, porque un mezclador estático no tiene superficie de calentamiento. En `acetic` la mezcla quedaría a 53,8 °C y el calentamiento pasaría entero a E-101 (21,1 kW en vez de 12,2). En `soap` falta un calentador. **Fuente:** primera ley y tipo de equipo.
- **Efecto / Nota:** la causa es fijar la temperatura de salida del mezclador: 111,3 °C en `acetic` y 70 °C en `soap`, con entradas a 25 °C. En `acetic` la temperatura libre depende también de la fase de la mezcla (#208 G5-08). El duty residual ya se comenta en A2.4, D1 y `AUDITORIA_HARDCODEO_2026.md`, y en `acetic` el solver lo avisa como `[W-MIXER-DUTY]`; el cobro no estaba señalado.

Reproducción de #208 G2-22, con el preludio 8.2:

```python
for k in ("smr_eq", "haber_rec", "bypass"):
    fs, B, s = L(k); print(k, B["M-101"].eq_type, "duty", round(B["M-101"].duty,2), "kW", [u for u in se._costing(fs)["utilities_summary"] if u[0] == "M-101"])
```

Salida en `main` `f47d5c8`:

```text
smr_eq Mixer — static duty -0.83 kW [['M-101', 'cooling_water', 'tm', 416.56839920240077, 124.97051976072022]]
haber_rec Mixer — static duty 4.39 kW [['M-101', 'steam_LP', 'tm', 69.85857803181153, 1397.1715606362307]]
bypass Mixer — static duty -0.63 kW [['M-101', 'cooling_water', 'tm', 315.09970756360883, 94.52991226908264]]
```

Reproducción de #208 G5-24:

```python
import examples_registry as er, flowsheet_solver as fsv
for libre in (False, True):
    fs = er.load_example("acetic"); s = [s for s in fs.streams.values() if s.name == "S-1"][0]
    if libre: s.temperature_locked = False
    fsv.solve(fs); print(libre, round(s.temperature, 1), [(b.name, round(b.duty, 1)) for b in fs.blocks.values() if b.name in ("M-101", "E-101")])
```

Salida en `main` `f47d5c8`:

```text
False 111.3 [('M-101', 8.9), ('E-101', 12.2)]
True 53.8 [('M-101', 0.0), ('E-101', 21.1)]
```

```python
import examples_registry as er, flowsheet_solver as fsv, flowsheet_export as fx
for k, n in (("soap", "M-101"), ("acetic", "M-101"), ("ethylene_crk", "E-103")):
    fs = er.load_example(k); fsv.solve(fs); b = next(b for b in fs.blocks.values() if b.name == n)
    print(k, n, b.eq_type, round(b.duty, 2), "kW", [(u[1], round(u[3]), round(u[4])) for u in fx.compute_utilities_from_duties(fs)[1] if u[0] == n])
```

```text
soap M-101 Mixer — static 4.13 kW [('steam_LP', 66, 1313)]
acetic M-101 Mixer — static 8.89 kW [('steam_LP', 141, 2829)]
ethylene_crk E-103 Heat exch. — air cooler -5.58 kW [('cooling_water', 2795, 838)]
```

#206 G5-20 no traía fragmento; el último reproduce sus dos casos y el de #206 G5-19 (CAL-04).

### CAL-21 · El separador de la celda de `chloralkali_hcl` recibe un calor que ya sobra en la celda
- **Gravedad:** baja (#208 G5-26 baja)
- **Estado en main:** vigente
- **PR abierto:** #226 cambia la cifra sin corregir: 6,7 kW en V-101-MEM y −43,0 kW en R-101
- **Ejemplos:** `chloralkali_hcl`
- **Dónde:** V-101-MEM y R-101.
- **Actual:** V-101-MEM necesita +7,7 kW, por el agua que pasa a vapor con el Cl₂ y el H₂, y ningún servicio los aporta. La celda R-101, aguas arriba, tira 44,0 kW a agua de enfriamiento.
- **Esperado:** `duty` = 0 en V-101-MEM. Si el agua se vaporiza dentro de la celda, la refrigeración de R-101 baja a 36,3 kW (−44,0 + 7,7). **Fuente:** balance de energía del propio ejemplo.
- **Efecto / Nota:** el motor omite por regla el duty de los recipientes (CAL-01) y por eso no se ve.

Reproducción de #208 G5-26:

```python
import examples_registry as er, flowsheet_solver as fsv, flowsheet_export as fx
fs = er.load_example("chloralkali_hcl"); fsv.solve(fs)
print([(b.name, round(b.duty, 1)) for b in fs.blocks.values() if b.name in ("R-101", "V-101-MEM")])
print([u[0] for u in fx.compute_utilities_from_duties(fs)[1]])
```

Salida en `main` `f47d5c8`:

```text
[('R-101', -44.0), ('V-101-MEM', 7.7)]
['R-101', 'R-201', 'P-101', 'P-103', 'VLV-Cl2', 'VLV-H2', 'R-202-ABS']
```

### CAL-22 · Un filtro de `water_treat` aparece consumiendo vapor LP
- **Gravedad:** baja (#206 G6-22 baja)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `water_treat`
- **Dónde:** F-101.
- **Actual:** la tabla de servicios lista `steam_LP` con 3,5·10⁻¹⁵ t/a, por un residuo numérico del duty que pasa la comparación `duty == 0`.
- **Esperado:** ningún renglón. **Fuente:** contradicción interna.
- **Efecto / Nota:** el efecto es solo visual.

Reproducción de #206 G6-22:

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
print(R("water_treat")["costing"]["utilities_summary"])
```

Salida en `main` `f47d5c8`:

```text
[['F-101', 'steam_LP', 'tm', 3.5323503813574973e-15, 7.064700762714994e-14]]
```

## Contradicciones resueltas

- **Condensador de `hda` (CAL-11).** #208 G1-10 da 114,9 kW y #206 G1-04 da 103,3 kW. Se sostiene 103,3 kW, el `_Q_cond_kW` de T-101. Los 114,9 kW son el `max_energy_imbalance` del ejemplo, que corresponde al calor de reacción de R-101. En `distillation` los dos coinciden en 118,7 kW, porque ahí el máximo sí es la columna.
- **Calor de interenfriado de `industrial` K-101 y `hda_full` K-102 (CAL-15).** #208 G3-07 da 1 907 y 355 kW; #206 G3-21, 2 035 y 383 kW. Se sostienen 1 907 y 355 kW. La diferencia es la pérdida mecánica del compresor, 133,5 y 28,0 kW, que 206 suma al calor del agua.
- **Hornos que pagan vapor (CAL-12).** #206 G3-11 los da por no conocidos y #208 G3-12 por conocidos. Se sostiene que eran conocidos: están en «Para Karma» del PR #194.
- **Agua automática de `rankine` y `nuclear` (CAL-13).** 1 432 y 1 232 t/a en #208 G6-11, 3 579 y 3 080 t/a en #206 G6-12. Las dos son correctas: la primera lleva el factor 0,40 y la segunda no. Lo mismo ocurre con el vapor de `bread` (CAL-17): 170 y 425 t/a.
