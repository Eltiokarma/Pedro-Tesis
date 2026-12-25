# Precios, costos en cero y documentos desactualizados

Parte de la [auditoría unida de los 66 ejemplos](README.md). Estado medido en `main` `f47d5c8`, 2026-12-25.

24 hallazgos: 8 de gravedad alta, 8 media y 8 baja. Salen de 40 hallazgos de los PR #208 y #206.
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

### PRE-01 · `talara` vende a 0 USD/t su producto principal, la gasolina, y también el flexigas
- **Gravedad:** alta (#208 G3-02 alta; #206 G3-01 alta)
- **Estado en main:** vigente. El defecto es el mismo; por otros cambios el NPV pasó de −720,9 a −719,2 M USD y el ISBL, de 50,93 a 50,01 M USD.
- **PR abierto:** ninguno repone los precios. Cambian la cifra del NPV (hoy −719,2 M USD): #220 (−822,6), #230 (−799,2), #205 (−722,3), #226 (−719,6) y #232 (−709,3). #192, medido sobre su propia base, da −721,7.
- **Ejemplos:** `talara`
- **Dónde:** corrientes `C-gasolina-mezclada-sin-octano-certificado` y `C17-flexigas`, ambas con papel de producto.
- **Actual:** 134 342 t/año de gasolina y 158 472 t/año de flexigas a 0 USD/t. Los ingresos (235,4 M USD/año) no cubren ni la materia prima (236,0 M USD/año). NPV de −719,2 M USD, INVIABLE.
- **Esperado:** un precio mayor que cero en los dos productos. **Fuente:** la versión anterior del propio ejemplo (`git show 0622bc8^:data/examples/talara.json`) tenía 1 100 USD/t para la gasolina y 80 USD/t para el flexigas. Como contraste interno, `cdu` vende su nafta a 780 USD/t. Ninguna de las dos auditorías verificó el nivel de precio contra el mercado.
- **Efecto / Nota:** el commit `0622bc8` rehízo y renombró las corrientes, y los precios se perdieron. Quitar la etiqueta «97 octanos» está justificado en `docs/TALARA_MODELO_Y_LIMITES.md`; el precio nulo no se menciona allí. `AUDITORIA_TALARA.md` todavía cita ingresos de 346,9 M USD y NPV de −12,6 M USD, que son de la versión anterior (ver PRE-09). **Difieren:** #208 calcula un NPV de +118,7 M USD con los precios anteriores y #206, uno de +173,3. No se contradicen: #208 repone solo la gasolina y #206 repone también el flexigas (12,7 M USD/año más). En `main` dan +120,2 y +174,7 M USD. Estas cifras miden el tamaño del hueco, no proponen un precio, y llevan dentro el cargo de vapor que se discute en #206 G3-02.

Reproducción de #208 G3-02, con el preludio 8.3:

```python
fs, s, b = L("talara")
for n in ("C-gasolina-mezclada-sin-octano-certificado", "C17-flexigas"): print(n, s[n].mass_flow, s[n].role, s[n].price_usd_per_tm)
print(ECO("talara"))
print(ECO("talara", lambda d, B, S: S["C-gasolina-mezclada-sin-octano-certificado"].update(price_usd_per_tm=1100.0)))
```

Salida en `main` `f47d5c8`:

```text
C-gasolina-mezclada-sin-octano-certificado 134342.267787 product 0.0
C17-flexigas 158472.35096276688 product 0.0
{'ISBL': 50.01, 'NPV': -719.17, 'revenue': 235.427, 'crm': 236.004, 'cut': 67.634, 'cwt': 0.0, 'col': 0.525}
{'ISBL': 50.01, 'NPV': 120.15, 'revenue': 383.204, 'crm': 236.004, 'cut': 67.634, 'cwt': 0.0, 'col': 0.525}
```

Reproducción de #206 G3-01, con el preludio 6.3:

```python
d = L("talara"); r, x = R(d); print(x)
for n in ("C-gasolina-mezclada-sin-octano-certificado", "C17-flexigas"):
    print(n, round(st(r, n)["mass_flow"]), "t/a", S(d, n)["price_usd_per_tm"], "USD/t")
S(d, "C-gasolina-mezclada-sin-octano-certificado")["price_usd_per_tm"] = 1100
S(d, "C17-flexigas")["price_usd_per_tm"] = 80
print("con los precios anteriores", R(d)[1])
```

Salida en `main` `f47d5c8`:

```text
{'ISBL': 50.01, 'ingresos': 235.43, 'materias': 236.0, 'CUT': 67.634, 'VPN': -719.17, 'v': 'INVIABLE'}
C-gasolina-mezclada-sin-octano-certificado 134342 t/a 0.0 USD/t
C17-flexigas 158472 t/a 0.0 USD/t
con los precios anteriores {'ISBL': 50.01, 'ingresos': 395.88, 'materias': 236.0, 'CUT': 67.634, 'VPN': 174.68, 'v': 'VIABLE'}
```

### PRE-02 · El metanol se vende a 1 100 USD/t, más del doble de lo que se compra en el mismo catálogo y el triple de lo que cobró Methanex en 2024
- **Gravedad:** alta (#208 G1-04 alta; #206 G1-06 alta; #206 G3-19 media)
- **Estado en main:** vigente. En `methanol` las cifras no cambiaron; en `industrial` el NPV pasó de −285,0 a −283,1 M USD.
- **PR abierto:** ninguno toca el precio. Cambian la cifra de `methanol` a 1 100 USD/t (hoy +10,58 M USD): #220 (+0,23), #230 (+4,75), #232 (+9,03), #226 (+10,26) y #233 (+10,59). Con #220, #230 o #232 ya es INVIABLE a 800 USD/t, y con #220 o #230 también a 900. En `industrial` lo mueven #220 (−315,0), #230 (−673,7), #232 (−286,6), #224 (−283,6) y #205 (centésimas). #192, sobre su propia base, da +10,64 y −293,5.
- **Ejemplos:** `methanol`, `industrial` (vendedores); `biodiesel`, `acetic`, `letdown`, `sidedraw` (contraste); `ammonia`, `hno3`, `urea` (mismo problema con el NH₃)
- **Dónde:** precio de `S-MeOH` en `methanol` y en `industrial`.
- **Actual:** 1 100 USD/t en ambos. `methanol` da un NPV de +10,58 M USD, VIABLE, y `ANALISIS_GRUPO1` lo presenta como «la referencia de cómo debe cerrar» y como flowsheet bien calibrado. `industrial` da −283,1 M USD, INVIABLE.
- **Esperado:** un solo criterio de precio por producto, con año y fuente. Hay dos referencias independientes, y las dos quedan muy por debajo de 1 100:
  - **Interna (#206):** el catálogo compra metanol a 480 (`biodiesel`), 500 (`acetic`) y 350 USD/t (`letdown`). Además `letdown` lo vende a 355 y `sidedraw`, a 320.
  - **De mercado (#208):** precio medio realizado de Methanex, 355 USD/t en 2024 y 361 en 2025; precio publicado sin descuento, 508 y 588 USD/t.
- **Fuente:** contradicción interna del repo y [F8.1-3]. Al unir los documentos se repitió la búsqueda, y el extracto de las tablas de resultados de Methanex muestra los mismos cuatro valores (355, 361, 508 y 588). Los extractos salen de los [resultados del cuarto trimestre de 2024](https://methanex.com/wp-content/uploads/Q4-2024.pdf) y de la [página de precios](https://www.methanex.com/our-business/pricing) (precios de 2026). El sitio de Methanex está bloqueado en la red de la sesión, así que falta abrir el documento y anotar la página.
- **Efecto / Nota:** `methanol` cambia de signo en unos 790 USD/t. Con 588 el NPV es −8,0 M USD; con 508, −11,9; con 500, −12,3; con 480, −13,3; y con 355, −19,4. En `industrial` el veredicto no depende de este precio: con 500 USD/t los ingresos bajan de 52,7 a 24,0 M USD/año y el NPV, a −459,8 M USD, y solo se vuelve positivo por encima de unos 2 350 USD/t. Por eso #206 lo calificó de media en `industrial` y de alta en `methanol`; aquí manda el caso más grave. El precio del gas de síntesis de `methanol` (150 USD/t) no lo verificó nadie.
- **Difieren:** hay tres lecturas del precio esperado.
  1. **355 (#208) contra 350–500 (#206).** No se contradicen. #206 no usó mercado sino los precios de compra del catálogo, y anotó como no confirmado un promedio publicado de 508 USD/t. Ese 508 es el precio **publicado** de 2024 y 355 es el **realizado**, con descuentos: son dos series distintas del mismo año. El título «tres veces» de #208 usa la realizada; contra la publicada, 1 100 es 2,2 veces.
  2. **El grupo 3 de #208 dio el precio de `industrial` por bueno**, porque cabe entre los que publicó Methanex para julio de 2026 (525 USD/t en China y 1 480 en Norteamérica), mientras que #206 lo marca como defecto. Se sostiene el defecto. El perfil activo del repo es `PE_2024`, y para 2024 las dos series dan 355 y 508. Además, 1 100 solo cabe en 2026 gracias al valor de Norteamérica: el extracto da 620 USD/t para Asia-Pacífico y 525 para China. El 1 480 también es dudoso para julio, porque otra copia de la página lo muestra publicado el 27 de mayo para junio.
  3. **Umbral de viabilidad.** #208 dice «cerca de 800» y #206, «entre 700 y 900». La bisección en `main` da 790.
- **Mismo problema con el amoníaco:** `ammonia` vende NH₃ a 750 USD/t, y `hno3` y `urea` lo compran a 420 y 350. #208 anotó, sin confirmarlo, un contrato de Tampa de 445 USD/t en marzo de 2024 [F8.1-11]. Con 445 el NPV de `ammonia` baja de −27,3 a −30,0 M USD: el veredicto no cambia.

Reproducción de #208 G1-04, con el preludio 8.1:

```python
for p in (1100, 800, 700, 588, 508, 355):
    r, S, B, U = sim('methanol', lambda d: val(d, 'streams', 'S-MeOH', 'price_usd_per_tm', p))
    print(p, round(r['economics']['NPV_usd']), r['economics']['veredicto'])
```

Salida en `main` `f47d5c8`:

```text
1100 10578421 VIABLE
800 349929 VIABLE
700 -3059569 INVIABLE
588 -8035068 INVIABLE
508 -11931636 INVIABLE
355 -19383824 INVIABLE
```

Reproducción de #206 G1-06:

```python
import json, simulate_engine as se
for k,n in (('methanol','S-MeOH'),('biodiesel','S-meoh'),('acetic','S-MeOH'),('letdown','S-feed')):
    print(k,n,[s['price_usd_per_tm'] for s in json.load(open(f'data/examples/{k}.json'))['streams'].values() if s['name']==n],'USD/t')
for v in (1100,900,700,500,480):
    d=json.load(open('data/examples/methanol.json'))
    for s in d['streams'].values():
        if s['name']=='S-MeOH': s['price_usd_per_tm']=v
    e=se.simulate(d,run_economics=True)['economics']; print(v,'NPV = %.2f M' % (e['NPV_usd']/1e6),e['veredicto'])
```

Salida en `main` `f47d5c8`:

```text
methanol S-MeOH [1100.0] USD/t
biodiesel S-meoh [480.0] USD/t
acetic S-MeOH [500.0] USD/t
letdown S-feed [350] USD/t
1100 NPV = 10.58 M VIABLE
900 NPV = 3.76 M VIABLE
700 NPV = -3.06 M INVIABLE
500 NPV = -12.32 M INVIABLE
480 NPV = -13.30 M INVIABLE
```

Reproducción de #206 G3-19, con el preludio 6.3:

```python
import glob
for f in sorted(glob.glob("data/examples/[a-z]*.json")):
    for s in (json.load(open(f)).get("streams") or {}).values():
        c = s.get("composition") or {}
        if (c.get("methanol", 0) > .85 or "meoh" in s["name"].lower()) and s.get("price_usd_per_tm"): print(f.split("/")[-1], s["name"], s["role"], s["price_usd_per_tm"])
d = L("industrial"); print(R(d)[1]); S(d, "S-MeOH")["price_usd_per_tm"] = 500; print("a 500", R(d)[1])
```

Salida en `main` `f47d5c8`:

```text
acetic.json S-MeOH feed 500.0
biodiesel.json S-meoh feed 480.0
industrial.json S-MeOH product 1100.0
letdown.json S-feed feed 350
letdown.json S-lp product 355
methanol.json S-MeOH product 1100.0
sidedraw.json S-top product 320
{'ISBL': 244.1, 'ingresos': 52.72, 'materias': 9.0, 'CUT': 2.832, 'VPN': -283.13, 'v': 'INVIABLE'}
a 500 {'ISBL': 244.1, 'ingresos': 23.96, 'materias': 9.0, 'CUT': 2.832, 'VPN': -459.8, 'v': 'INVIABLE'}
```

Barrido añadido al unir (umbral de `methanol` y sensibilidad de `industrial`):

```python
import json, simulate_engine as se
def npv(k, corriente, p):
    d = json.load(open(f"data/examples/{k}.json"))
    for s in d["streams"].values():
        if s["name"] == corriente: s["price_usd_per_tm"] = p
    e = se.simulate(d, run_economics=True)["economics"]; return round(e["NPV_usd"]/1e6, 2), e["veredicto"]
for p in (780, 790, 800): print("methanol", p, npv("methanol", "S-MeOH", p))
for p in (525, 1100, 1480, 2300, 2400): print("industrial", p, npv("industrial", "S-MeOH", p))
```

```text
methanol 780 (-0.33, 'INVIABLE')
methanol 790 (0.01, 'VIABLE')
methanol 800 (0.35, 'VIABLE')
industrial 525 (-452.44, 'INVIABLE')
industrial 1100 (-283.13, 'INVIABLE')
industrial 1480 (-178.63, 'INVIABLE')
industrial 2300 (-9.61, 'INVIABLE')
industrial 2400 (11.01, 'VIABLE')
```

### PRE-03 · Los consumibles declarados no llegan al costo: 26 ejemplos omiten 4,72 M USD/año
- **Gravedad:** alta (#208 G3-08 alta; #208 G6-04 alta; #206 G4-01 alta; #206 G3-17 media; #206 G6-13 media). Se deja en alta porque en `hno3` la fila omitida es cinco veces la materia prima contabilizada.
- **Estado en main:** vigente
- **PR abierto:** ninguno lo corrige. #234 toca el mismo tema (`opex_extras`), pero solo concilia los servicios cobrados dos veces. #229 agrega un ejemplo nuevo, `lazo_vapor_azucar`, con otros 336 000 USD/año de consumibles que se perderían igual.
- **Ejemplos:** los 26 con filas `Consumables`: `acetic`, `ammonia`, `beer`, `biodiesel`, `bread`, `chloralkali_hcl`, `ethanol`, `gas_sweet`, `haber_rec`, `hda`, `hda_full`, `hno3`, `industrial`, `ldpe`, `leche_gloria`, `methanol`, `penicillin`, `quimpac`, `rxn_flash_col`, `smr_eq`, `soap`, `sugar`, `sulfuric`, `talara`, `urea`, `water_treat`
- **Dónde:** filas de `opex_extras` con `stream: "Consumables"`; función `flowsheet_export.categorize_opex`.
- **Actual:** la función solo suma «Raw Materials», «Utilities», «Waste / Byproduct» y «Key Products». Cualquier otra categoría se descarta sin aviso, y borrar esas filas no mueve el NPV. Montos omitidos, en USD/año:

  | Ejemplo | Omitido | Ejemplo | Omitido | Ejemplo | Omitido |
  |---|---:|---|---:|---|---:|
  | `hno3` | 2 125 000 | `haber_rec` | 75 000 | `ammonia` | 18 000 |
  | `talara` | 1 320 000 | `penicillin` (acetato de butilo) | 75 000 | `hda` | 12 500 |
  | `sugar` | 336 000 | `urea` | 40 000 | `leche_gloria` (CIP) | 8 000 |
  | `industrial` | 134 000 | `bread` (levadura) | 37 500 | `rxn_flash_col` | 8 000 |
  | `hda_full` | 125 000 | `ethanol` | 30 000 | `biodiesel` | 7 200 |
  | `smr_eq` | 91 000 | `ldpe` | 30 000 | `sulfuric` | 6 000 |
  | `methanol` | 80 000 | `acetic` | 28 000 | `chloralkali_hcl` | 5 500 |
  | `quimpac` | 79 000 | `beer` (levadura) | 25 000 | `soap` | 1 200 |
  | | | `gas_sweet` | 25 000 | `water_treat` | 800 |

- **Esperado:** que todo costo declarado llegue al costo de manufactura, como materia prima o como partida propia. **Fuente:** contabilidad directa y contradicción interna. La interfaz ofrece la categoría (`flowsheet_qt.py`, línea 1120) y `flujoflujoclass.py` (línea 813) la totaliza aparte, así que dos caminos del repo dan economías distintas.
- **Efecto / Nota:** al contar las filas como materia prima en los 26, ningún veredicto cambia hoy. Los mayores movimientos de NPV son `hno3` (−14,3 → −30,4 M USD), `talara` (−719,2 → −728,1) y `sugar` (−11,8 → −13,4). En los viables, `methanol` baja de +10,58 a +10,16; `beer`, de +2,06 a +1,93; y `bread`, de +1,22 a +1,02. En `penicillin` lo omitido equivale al 94 % de la materia prima contabilizada.
- **Alcance mayor que el descrito:** la interfaz también ofrece «Waste Treatment» y «Other», y la función tampoco las suma. Ningún ejemplo las usa, pero un usuario que las elija pierde el costo de la misma forma.
- **Antes de sumarlos, revisar dos filas:**
  - `hno3` declara 25 t/año de malla Pt-Rh a 85 000 USD/t para 3 531 t/año de HNO₃ puro, es decir, 7 kg por tonelada de ácido. Una patente da pérdidas de 0,15–0,20 g por tonelada [F8.3-1], menos de 1 kg/año. **Difieren:** #208 dice que el precio (85 USD/kg) es imposible para el platino, y #206 anota que los dos errores se compensan en parte. Las dos cosas valen: el consumo está exagerado y el precio, subestimado. Pero la compensación es débil, porque con 0,7 kg/año los 2,125 M USD solo saldrían con el metal a unos 3 millones de USD/kg. Sumar la fila tal cual falsearía el ejemplo.
  - `water_treat` declara 600 USD/año de sulfato de aluminio y 200 de cloro de desinfección, pero `AUDITORIA_PROCESOS_INDUSTRIALES_2026-11.md` define el ejemplo como «sin desinfección».
- **Difieren en el alcance, no en la causa:** #208 G3-08 y #206 G3-17 midieron siete ejemplos, #206 G4-01 otros cuatro y #206 G6-13 uno; #208 G6-04 los barrió todos.

Reproducción de #208 G6-04:

```python
import json,glob
T=0;n=0
for p in sorted(glob.glob('data/examples/*.json')):
    d=json.load(open(p))
    if 'blocks' not in d: continue
    c=sum(x['flowrate']*x['price_usd_per_unit'] for x in d.get('opex_extras',[]) if x.get('stream')=='Consumables')
    if c: n+=1;T+=c;print(p[14:-5],round(c),end='; ')
print('\nejemplos',n,'total USD/año',round(T))
import simulate_engine as se
print(se.simulate(json.load(open('data/examples/water_treat.json')),run_economics=True)['economics']['opex_usd_yr'])
```

Salida en `main` `f47d5c8`:

```text
acetic 28000; ammonia 18000; beer 25000; biodiesel 7200; bread 37500; chloralkali_hcl 5500; ethanol 30000; gas_sweet 25000; haber_rec 75000; hda 12500; hda_full 125000; hno3 2125000; industrial 134000; ldpe 30000; leche_gloria 8000; methanol 80000; penicillin 75000; quimpac 79000; rxn_flash_col 8000; smr_eq 91000; soap 1200; sugar 336000; sulfuric 6000; talara 1320000; urea 40000; water_treat 800;
ejemplos 26 total USD/año 4722700
{'revenue': 497.9024096, 'crm': 0.0, 'cut': 6400.0, 'cwt': 0.0, 'col': 120000.0}
```

Reproducción de #208 G3-08, con el preludio 8.3:

```python
for k in ("hno3", "talara", "sugar", "industrial", "hda_full", "quimpac", "gas_sweet"):
    c = lambda d, B, S: d.update(opex_extras=[x for x in d["opex_extras"] if x["stream"] != "Consumables"])
    print(k, sum(x["flowrate"]*x["price_usd_per_unit"] for x in er.load_example(k).opex_extras if x["stream"] == "Consumables"), "sin cambio al quitarlos:", ECO(k) == ECO(k, c))
```

Salida en `main` `f47d5c8`:

```text
hno3 2125000.0 sin cambio al quitarlos: True
talara 1320000.0 sin cambio al quitarlos: True
sugar 336000.0 sin cambio al quitarlos: True
industrial 134000.0 sin cambio al quitarlos: True
hda_full 125000.0 sin cambio al quitarlos: True
quimpac 79000.0 sin cambio al quitarlos: True
gas_sweet 25000.0 sin cambio al quitarlos: True
```

Reproducción de #206 G4-01, con el preludio 6.4:

```python
for k in ('bread', 'beer', 'penicillin', 'leche_gloria'):
    d = L(k); a = R(d)
    c = [e for e in d['opex_extras'] if e['stream'] == 'Consumables']
    d['opex_extras'] = [e for e in d['opex_extras'] if e['stream'] != 'Consumables']
    print(k, sum(e['flowrate']*e['price_usd_per_unit'] for e in c), 'USD/año;',
          'cambio de NPV al borrarlos:', a['economics']['NPV_usd'] - R(d)['economics']['NPV_usd'])
```

Salida en `main` `f47d5c8`:

```text
bread 37500.0 USD/año; cambio de NPV al borrarlos: 0.0
beer 25000.0 USD/año; cambio de NPV al borrarlos: 0.0
penicillin 75000.0 USD/año; cambio de NPV al borrarlos: 0.0
leche_gloria 8000.0 USD/año; cambio de NPV al borrarlos: 0.0
```

Reproducción de #206 G6-13:

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
d = json.load(open("data/examples/water_treat.json"))
print([(x["name"], x["stream"], x["flowrate"]*x["price_usd_per_unit"]) for x in d["opex_extras"]])
a = R("water_treat")["economics"]["opex_usd_yr"]
d["opex_extras"] = [x for x in d["opex_extras"] if x["stream"] != "Consumables"]
b = se.simulate(d, run_economics=True)["economics"]["opex_usd_yr"]
print("con:", a); print("sin:", b); print("iguales:", a == b)
```

Salida en `main` `f47d5c8`:

```text
[('Sulfato de aluminio (coagulante)', 'Consumables', 600.0), ('Cloro (desinfección)', 'Consumables', 200.0), ('Energía eléctrica (bombas)', 'Utilities', 6400.0)]
con: {'revenue': 497.9024096, 'crm': 0.0, 'cut': 6400.0, 'cwt': 0.0, 'col': 120000.0}
sin: {'revenue': 497.9024096, 'crm': 0.0, 'cut': 6400.0, 'cwt': 0.0, 'col': 120000.0}
iguales: True
```

Fragmento de #206 G3-17 omitido: repite el de #208 G3-08 sobre los mismos siete ejemplos.

Fragmento añadido al unir (efecto de sumar los consumibles, y las otras dos categorías que se pierden):

```python
import json, simulate_engine as se
for k in ("hno3", "talara", "sugar", "hda_full", "gas_sweet", "methanol", "bread", "beer", "penicillin"):
    d = json.load(open(f"data/examples/{k}.json")); a = se.simulate(d, run_economics=True)["economics"]
    for x in d["opex_extras"]:
        if x["stream"] == "Consumables": x["stream"] = "Raw Materials"
    b = se.simulate(d, run_economics=True)["economics"]
    print(k, "crm", round(a["opex_usd_yr"]["crm"]), "->", round(b["opex_usd_yr"]["crm"]), "NPV", round(a["NPV_usd"]/1e6, 2), "->", round(b["NPV_usd"]/1e6, 2), b["veredicto"])
d = json.load(open("data/examples/water_treat.json")); base = se.simulate(d, run_economics=True)["economics"]["opex_usd_yr"]
for cat in ("Waste Treatment", "Other"):
    for x in d["opex_extras"]:
        if "Cloro" in x["name"]: x.update(stream=cat, price_usd_per_unit=1e6)
    print(cat, "se descarta:", se.simulate(d, run_economics=True)["economics"]["opex_usd_yr"] == base)
```

```text
hno3 crm 422299 -> 2547299 NPV -14.32 -> -30.38 INVIABLE
talara crm 236003902 -> 237323902 NPV -719.17 -> -728.1 INVIABLE
sugar crm 10200000 -> 10536000 NPV -11.84 -> -13.43 INVIABLE
hda_full crm 49805155 -> 49930155 NPV -0.87 -> -1.43 INVIABLE
gas_sweet crm 185000000 -> 185025000 NPV -0.18 -> -0.29 INVIABLE
methanol crm 2100000 -> 2180000 NPV 10.58 -> 10.16 VIABLE
bread crm 400000 -> 437500 NPV 1.22 -> 1.02 VIABLE
beer crm 90000 -> 115000 NPV 2.06 -> 1.93 VIABLE
penicillin crm 80000 -> 155000 NPV -15.29 -> -15.85 INVIABLE
Waste Treatment se descarta: True
Other se descarta: True
```

### PRE-04 · `decanter` sale VIABLE porque compra a 0 USD/t una mezcla con 40 % de benceno
- **Gravedad:** alta (#206 G1-05 alta; #208 G4-17 media). Se toma alta porque el precio nulo decide el veredicto.
- **Estado en main:** vigente
- **PR abierto:** ninguno lo corrige. #230 cambia la cifra de los cuatro ejemplos (`decanter`, +7,47 M USD, sigue VIABLE); #232, la de `bypass` (−8,58); y #225, la de `cyclone` (−7,42).
- **Ejemplos:** `decanter`; con el mismo costo nulo de materia prima, `centrifuge`, `bypass` y `cyclone`
- **Dónde:** `S-mix` en `decanter`; `S-slurry`, `S-feed` y `S-fluegas` en los otros tres.
- **Actual:** `S-mix` son 20 000 t/año a 0 USD/t, y `S-oil` (93 % benceno) se vende a 300 USD/t: ingresos de 2,58 M USD/año, materia prima de 0, NPV de +7,51 M USD, VIABLE.
- **Esperado:** un precio de alimentación mayor que cero, o declarar que es un residuo recibido gratis. **Fuente:** contradicción interna: `hda` vende benceno a 1 150 USD/t. Ninguna de las dos auditorías afirma cuál es el precio correcto de `S-mix`.
- **Efecto / Nota:** el veredicto cambia con unos 71 USD/t. A 100, 125 y 150 USD/t el NPV es −4,37, −8,15 y −11,93 M USD. Es el mismo defecto que se corrigió en `haber_rec`, según `ANALISIS_GRUPO4_ALIMENTARIA_BIOPROCESO.md`. En `centrifuge` (NPV −4,19 M USD), `bypass` (−8,75) y `cyclone` (−7,17) la alimentación gratis puede tener sentido (lodo, gases de combustión); conviene declararlo, y ya salen inviables.

Reproducción de #206 G1-05:

```python
import examples_registry as r, flowsheet_solver as f
def caso(k):
    fs=r.load_example(k); f.solve(fs)
    return {s.name:s for s in fs.streams.values()},{b.name:b for b in fs.blocks.values()},fs
import json, simulate_engine as se
for k in ('decanter','centrifuge','bypass','cyclone'):
    e=se.simulate(json.load(open(f'data/examples/{k}.json')),run_economics=True)['economics']
    print(k,'crm =',e['opex_usd_yr']['crm'],'revenue =',round(e['opex_usd_yr']['revenue']),'NPV = %.2f M' % (e['NPV_usd']/1e6),e['veredicto'])
d=json.load(open('data/examples/decanter.json'))
for v in (100,125,150):
    for s in d['streams'].values():
        if s['name']=='S-mix': s['price_usd_per_tm']=v
    e=se.simulate(d,run_economics=True)['economics']; print('S-mix a',v,'USD/t: NPV = %.2f M' % (e['NPV_usd']/1e6),e['veredicto'])
```

Salida en `main` `f47d5c8`:

```text
decanter crm = 0.0 revenue = 2580000 NPV = 7.51 M VIABLE
centrifuge crm = 0.0 revenue = 165600 NPV = -4.19 M INVIABLE
bypass crm = 0.0 revenue = 500000 NPV = -8.75 M INVIABLE
cyclone crm = 0.0 revenue = 13500 NPV = -7.17 M INVIABLE
S-mix a 100 USD/t: NPV = -4.37 M INVIABLE
S-mix a 125 USD/t: NPV = -8.15 M INVIABLE
S-mix a 150 USD/t: NPV = -11.93 M INVIABLE
```

Reproducción de #208 G4-17, con el preludio 8.4:

```python
fs,r,B,S=R('decanter'); e=E('decanter')['economics']; print(S['S-mix'].price_usd_per_tm,S['S-oil'].price_usd_per_tm,e['opex_usd_yr'],round(e['NPV_usd']),e['veredicto'])
```

Salida en `main` `f47d5c8`:

```text
0 300 {'revenue': 2580000.0, 'crm': 0.0, 'cut': 148.21079373253, 'cwt': 0.0, 'col': 300000.0} 7513537 VIABLE
```

### PRE-05 · `salt_crystal`: tres de cuatro equipos cuestan cero por un guion en el nombre; dos válvulas de `ldpe` y dos de `urea` tampoco están en el catálogo
- **Gravedad:** alta (#208 G5-07 alta; #206 G4-05 alta)
- **Estado en main:** vigente. El consumo de la bomba con el nombre corregido pasó de 87,7 a 75,4 kWh/año; lo demás no cambió.
- **PR abierto:** #228 lo corrige: cambia los tres nombres y las cuatro válvulas, y avisa cuando un tipo no está en el catálogo. Con él, `salt_crystal` da un ISBL de 1 036 891 USD, y P-101 paga electricidad. #232 solo cambia el servicio de R-101, de agua de enfriamiento a refrigeración.
- **Ejemplos:** `salt_crystal`; por la misma causa, `ldpe` y `urea`
- **Dónde:** TK-101, P-101 y EV-101 de `salt_crystal`; VLV-101 y VLV-102 de `ldpe` y de `urea`.
- **Actual:** en `salt_crystal` los tres equipos tienen CBM de 0 USD. El ISBL es de 238 523 USD y solo cuenta el cristalizador. La bomba no se reconoce como eléctrica y paga vapor LP (0,1 t/año, 2 USD). El motor los lista en `zero_cost_blocks`, pero el estado sigue en `ok`.
- **Esperado:** con los nombres del catálogo y los tamaños que asigna el propio motor, ISBL de 1 036 891 USD (4,3 veces) y electricidad para P-101. **Fuente:** cálculo del propio motor.
- **Efecto / Nota:** el JSON escribe `Pump - centrifugal`, `Storage tank - cone roof` y `Evaporator - vertical` con guion simple, y el catálogo usa raya (`Pump — centrifugal`). La clave no se encuentra y el costo queda en cero. `BUGS_ENCONTRADOS_EJEMPLOS.md` trata otros costos nulos, por falta de dimensionador. **Matiz a #206:** es cierto que `salt_crystal` es el único JSON con guion simple, pero no el único con un tipo fuera del catálogo: `ldpe` y `urea` usan `Valve — control`, que tampoco existe y cuesta 0. Con `Valve — control globe`, el tipo que elige el PR #228, son unos 707 USD por válvula.

Reproducción de #206 G4-05, con el preludio 6.4:

```python
d = L('salt_crystal'); o = R(d)
print(round(o['summary']['ISBL']), [z['name'] for z in o['economics']['capex']['zero_cost_blocks']]); serv(o, 'P-101')
for b in d['blocks'].values(): b['eq_type'] = b['eq_type'].replace(' - ', ' — ')
o = R(d); print(round(o['summary']['ISBL']), o['economics']['capex']['zero_cost_blocks']); serv(o, 'P-101')
```

Salida en `main` `f47d5c8`:

```text
238523 ['TK-101', 'P-101', 'EV-101']
P-101 steam_LP 0.1 tm 2 USD/año
1036891 []
P-101 electricity 75.4 kWh 6 USD/año
```

Reproducción de #208 G5-07:

```python
import examples_registry as er, flowsheet_solver as fsv, flowsheet_export as fx, capex
for corregir in (False, True):
    fs = er.load_example("salt_crystal")
    if corregir:
        for b in fs.blocks.values(): b.eq_type = b.eq_type.replace(" - ", " \u2014 ")
    r = fsv.solve(fs); c = capex.compute_fci(fs)
    print(corregir, r.overall_status, round(c["sum_cbm"]), [z["name"] for z in c.get("zero_cost_blocks", [])],
          [u[:2] for u in fx.compute_utilities_from_duties(fs)[1]])
```

Salida en `main` `f47d5c8`:

```text
False ok 238523 ['TK-101', 'P-101', 'EV-101'] [('R-101', 'cooling_water'), ('P-101', 'steam_LP'), ('EV-101', 'steam_LP')]
True ok 1036891 [] [('R-101', 'cooling_water'), ('P-101', 'electricity'), ('EV-101', 'steam_LP')]
```

### PRE-06 · `chloralkali_hcl`: el precio de la soda seca se aplica a la solución al 32 % y casi duplica los ingresos
- **Gravedad:** alta (#208 G5-06 alta)
- **Estado en main:** vigente. El NPV solo cambió en decenas de dólares.
- **PR abierto:** ninguno toca el precio. Cambian la cifra del NPV (hoy −11,93 M USD): #230 (−22,64), #220 (−12,78), #205 (−11,95) y #226 (menos de mil dólares).
- **Ejemplos:** `chloralkali_hcl`; contraste con `soap` y `quimpac`
- **Dónde:** precio de `S-NaOH-32`.
- **Actual:** 400 USD/t por 2 146 t/año de **solución** al 31,9 %: 858 511 USD/año, equivalentes a 1 254 USD/t de NaOH seca.
- **Esperado:** la soda se cotiza por tonelada **seca**, y Platts normaliza las ofertas líquidas a esa base [F8.5-3]. A 400 USD/t seca son 273 778 USD/año. El valor de 400 es coherente con el mercado seco: 415 USD/t seca FOB en el Golfo de EE. UU., febrero de 2026 [F8.5-4]. **Fuente:** [F8.5-3] y [F8.5-4], leídas en el extracto del buscador, sin página.
- **Efecto / Nota:** los ingresos bajan de 1,138 a 0,554 M USD/año y el NPV, de −11,9 a −15,5 M USD; el veredicto no cambia. El catálogo no usa una sola base: `soap` compra NaOH al 50 % a 200 USD/t de solución, que son 400 USD/t seca, y `quimpac` vende la solución al 50 % a 450 USD/t, unos 900 USD/t seca. Las dos auditorías dejaron el caso de `quimpac` como no confirmado, por falta de un precio con su base.

Reproducción de #208 G5-06:

```python
import json, simulate_engine as sim
d = json.load(open("data/examples/chloralkali_hcl.json", encoding="utf-8"))
r = sim.simulate(d, run_economics=True)
s = [s for s in r["streams"] if s["name"] == "S-NaOH-32"][0]; w = s["composition"]["sodium_hydroxide"]
print("USD/ano:", round(400*s["mass_flow"]), " base seca:", round(400*w*s["mass_flow"]), " USD/t seca implicito:", round(400/w))
print(r["economics"]["opex_usd_yr"]["revenue"], r["economics"]["NPV_usd"])
for x in d["streams"].values():
    if x["name"] == "S-NaOH-32": x["price_usd_per_tm"] = 400*w
e = sim.simulate(d, run_economics=True)["economics"]; print(e["opex_usd_yr"]["revenue"], e["NPV_usd"])
```

Salida en `main` `f47d5c8`:

```text
USD/ano: 858511  base seca: 273778  USD/t seca implicito: 1254
1138306.0751034936 -11932013.906308917
553573.2727381788 -15524943.849349346
```

### PRE-07 · `reformer_whb`: no hay reacción de reformado, y el veredicto VIABLE sale de recibir el metano gratis y cobrar solo el 40 % de la energía
- **Gravedad:** alta (#206 G3-07 alta)
- **Estado en main:** cambió. El veredicto sigue VIABLE, pero el NPV bajó de +31,3 a +18,8 M USD.
- **PR abierto:** ninguno corrige la falta de reacción ni el precio. #230 cambia el veredicto a INVIABLE (NPV de −5,7 M USD) por corregir el flujo de caja, y su descripción anota que el factor 0,4 no tiene fuente. #192, sobre su propia base, da +31,7.
- **Ejemplos:** `reformer_whb`
- **Dónde:** H-201, `S-mix`, `S-hot` y `S-frio`.
- **Actual:** el gas sale de H-201 a 850 °C con la misma composición de entrada (25 % de CH₄ y 75 % de agua en masa). H-201 absorbe 36,75 MW, todo calor sensible. `S-mix` (225 000 t/año de CH₄ a 380 °C) y `S-frio` valen 0 USD/t. El NPV es +18,8 M USD.
- **Esperado:** a 850 °C y 25 bar el equilibrio convierte cerca del 77 % del CH₄ y pide unos 73 MW más de calor de reacción. **Fuente:** equilibrio de reformado y desplazamiento, calculado con Hf, S° y Cp de la biblioteca `thermo`; precio del metano (180 USD/t) tomado de `gas_sweet` y `talara`.
- **Efecto / Nota:** con el CH₄ a 180 USD/t el NPV es −271,6 M USD (antes −253,8). Con el factor de integración térmica en 1,0 y el metano gratis ya da −36,7 M USD (antes −0,2). Es decir, el veredicto sale de cobrar solo el 40 % de la energía de H-201 mientras se acredita el 100 % del vapor generado.
- **Difieren:** #208 no lo contó como hallazgo. Su grupo 2 lo puso entre los supuestos declarados: «no lleva reacción (se presenta como tren de calor) y su alimentación no tiene precio». Esa razón explica la falta de reacción, si el ejemplo se lee solo como demostración térmica, pero no el veredicto: el JSON no trae `_model_notes` ni una nota que diga que la economía no vale. Se mantiene el hallazgo de #206.

Reproducción de #206 G3-07, con el preludio 6.3:

```python
import math, econ_defaults as ed
from scipy.optimize import fsolve; from thermo import Chemical; from chemicals.reaction import Hfg, S0g
d = L("reformer_whb"); r, x = R(d); print(x, bl(r, "H-201")); print(st(r, "S-mix")["composition"], "->", st(r, "S-hot")["composition"])
T = 1123.15; g = {}
for n in ("methane", "water", "carbon monoxide", "carbon dioxide", "hydrogen"):
    c = Chemical(n); cp = c.HeatCapacityGas; h = Hfg(c.CAS) + cp.T_dependent_property_integral(298.15, T)
    g[n] = (h, h - T*(S0g(c.CAS) + cp.T_dependent_property_integral_over_T(298.15, T)))
def dl(i, s): return sum(v*g[n][i] for n, v in s.items())
r1 = {"carbon monoxide": 1, "hydrogen": 3, "methane": -1, "water": -1}; r2 = {"carbon dioxide": 1, "hydrogen": 1, "carbon monoxide": -1, "water": -1}
K1, K2 = (math.exp(-dl(1, s)/8.314/T) for s in (r1, r2)); m = 9e8/8760/3600; w = (m*.75/.018015)/(m*.25/.016043)
f = lambda z: [math.log((z[0]-z[1])*(3*z[0]+z[1])**3/((1-z[0])*(w-z[0]-z[1]))*(25/(1+w+2*z[0]))**2/K1), math.log(z[1]*(3*z[0]+z[1])/((z[0]-z[1])*(w-z[0]-z[1]))/K2)]
X, Y = fsolve(f, [.77, .28]); print("K1 %.0f K2 %.3f conversion CH4 %.2f, Q reaccion %.0f MW" % (K1, K2, X, m*.25/.016043*(X*dl(0, r1)+Y*dl(0, r2))/1e6))
S(d, "S-mix")["price_usd_per_tm"] = .25*180; print("CH4 a 180 USD/t", R(d)[1])
ed.set_heat_integration_factor(1.0); print("factor 1,0", R(L("reformer_whb"))[1])
```

Salida en `main` `f47d5c8`:

```text
{'ISBL': 21.9, 'ingresos': 0.0, 'materias': 0.0, 'CUT': -11.29, 'VPN': 18.84, 'v': 'VIABLE'} {'H-201': 36754.3}
{'methane': 0.25, 'water': 0.75} -> {'methane': 0.25, 'water': 0.75}
K1 527 K2 0.921 conversion CH4 0.77, Q reaccion 73 MW
CH4 a 180 USD/t {'ISBL': 21.9, 'ingresos': 0.0, 'materias': 40.5, 'CUT': -11.29, 'VPN': -271.64, 'v': 'INVIABLE'}
factor 1,0 {'ISBL': 21.9, 'ingresos': 0.0, 'materias': 0.0, 'CUT': -1.87, 'VPN': -36.74, 'v': 'INVIABLE'}
```

### PRE-08 · `feed_effluent`, `hen` y `cw_loop`: los intercambiadores entre dos corrientes de proceso quedan sin área ni costo
- **Gravedad:** alta (#208 G6-05 alta; #208 G2-09 media; #206 G3-18 media; #206 G5-11 media). Se toma alta porque el equipo que justifica cada ejemplo desaparece del costo, aunque ningún veredicto cambia.
- **Estado en main:** vigente. El ISBL de `feed_effluent` y `hen` subió (3,31 → 4,34 y 3,41 → 4,90 M USD) por otros cambios; los intercambiadores siguen en cero.
- **PR abierto:** ninguno lo corrige: con todos los PR medidos los cuatro equipos siguen en S = 0 y CBM = 0. #220, #230 y #232 cambian el ISBL, el NPV o los servicios de `feed_effluent` y `hen`, y #205, el ISBL de `cw_loop` en 22 USD.
- **Ejemplos:** `feed_effluent`, `hen`, `cw_loop`
- **Dónde:** E-101 de `feed_effluent`; E-101 y E-102 de `hen`; E-101 de `cw_loop`, que es su único intercambiador.
- **Actual:** S = 0 m², duty = 0 kW y CBM = 0 USD en los cuatro. `zero_cost_blocks` los lista, pero el estado no cambia.
- **Esperado:** el área que corresponde al calor que sí cruza cada equipo, y del orden de 0,12–0,13 M USD de CBM por unidad (mínimo de la correlación, 10 m²):

  | Equipo | Calor (kW) | ΔT log. (K) | F | Área con U = 500 (m²) |
  |---|---:|---:|---:|---:|
  | `feed_effluent` E-101 | 366,0 | 112,4 | 0,826 | 7,9 |
  | `hen` E-101 | 284,0 | 89,7 | 0,877 | 7,2 |
  | `hen` E-102 | 332,5 | 76,4 | 0,822 | 10,6 |
  | `cw_loop` E-101 | 333,4 | 47,3 | 0,87 | 16,2 |

- **Fuente:** A = Q/(U·ΔT·F), con Q del balance de cada ejemplo y U = 500 W/m²·K, que es el que elige el dimensionador del repo. #208 comprobó Q con CoolProp en los dos primeros ejemplos (367, 285 y 331 kW), y con IF97 en `cw_loop` (333,3 kW); #206 obtuvo 333,4 kW con CoolProp.
- **Efecto / Nota:** en estos cruces el solver fija `duty = 0` (el neto es adiabático), y `size_heat_exchanger` devuelve `None` si Q ≤ 0, antes de llegar a la rama que calcula el cruce. En `cw_loop` el ISBL (630 336 USD) subiría cerca de 19 %. `AUDITORIA_SIZING_Y_PRESION.md` ya describe el vacío de costo en general, pero no estos equipos.
- **Difieren en el área, por supuestos y no por error.** Para `cw_loop`, #208 da unos 23 m² (U = 300, F = 1) y #206, 16 m² (U = 500, F = 0,87). Para `feed_effluent`, #206 da 11 m² (U = 300, F = 1) y #208, 7,9 m² (U = 500, F = 0,826); con U = 300 y el mismo F serían 13,1. El costo casi no depende de esa elección: en `cw_loop` el CBM es de unos 0,12 M USD con las dos áreas. Los «37 000 USD» de #208 son Cp, sin instalar; multiplicados por F_BM = 3,29 dan esos mismos 0,12 M.
- **Lo que solo dice #206 G3-18:** la recuperación de calor además se descuenta dos veces. Ver PRE-14.

Reproducción de #208 G2-09, con el preludio 8.2:

```python
import equipment_sizing as es, equipment_costs as ec, stream_enthalpy as sh
for k in ("feed_effluent", "hen"):
    fs, B, s = L(k); print(k, "sin costo:", [z["name"] for z in se._economics(fs, None)["capex"]["zero_cost_blocks"]])
    for b in B.values():
        if "Heat exch" in b.eq_type:
            U, dT, F = es._rigorous_lmtd_cross(fs, b, {"warnings": []})
            par = es._pair_by_mass([x for x in fs.streams.values() if x.dst == b.id], [x for x in fs.streams.values() if x.src == b.id])
            Q = max(sh.stream_enthalpy_kW(o)-sh.stream_enthalpy_kW(i) for i, o in par); A = Q*1000/(U*dT*F)
            print("  ", b.name, "S =", b.S, "duty =", b.duty, "| Q", round(Q,1), "kW U", U, "LMTD", round(dT,1), "F", round(F,3), "A", round(A,1), "m2 CBM(2024, min 10 m2)", round(ec.bare_module_cost(b.eq_type, max(A,10), year_target=2024)["CBM"]))
```

Salida en `main` `f47d5c8`:

```text
feed_effluent sin costo: ['E-101']
   E-101 S = 0.0 duty = 0.0 | Q 366.0 kW U 500 LMTD 112.4 F 0.826 A 7.9 m2 CBM(2024, min 10 m2) 131448
hen sin costo: ['E-101', 'E-102']
   E-101 S = 0.0 duty = 0.0 | Q 284.0 kW U 500 LMTD 89.7 F 0.877 A 7.2 m2 CBM(2024, min 10 m2) 131448
   E-102 S = 0.0 duty = 0.0 | Q 332.5 kW U 500 LMTD 76.4 F 0.822 A 10.6 m2 CBM(2024, min 10 m2) 129943
```

Reproducción de #208 G6-05:

```python
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/cw_loop.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
import math;from iapws import IAPWS97 as W
h=lambda t:W(T=t+273.15,P=.4).h
t=S['S-cwwarm']['temperature_C'];q=S['S-cw-p']['mass_flow']/31536*(h(t)-h(28));a,b=120-t,60-28;lm=(a-b)/math.log(a/b)
print(B['E-101']['S'],Q['E-101']['CBM USD (2024)'],r['economics']['capex']['zero_cost_blocks']);print('Q',q,'LMTD',lm,'A',q*1000/300/lm)
```

Salida en `main` `f47d5c8`:

```text
0.0 0.0 [{'name': 'E-101', 'eq_type': 'Heat exch. — floating head', 'S': 0.0, 'reason': 'S≤0 (sin dimensionar)'}]
Q 333.302717221881 LMTD 47.30244500230552 A 23.48734948800468
```

Reproducción de #206 G5-11:

```python
import examples_registry as er, flowsheet_solver as fz, equipment_sizing as es, equipment_costs as ec, CoolProp.CoolProp as CP
fs=er.load_example('cw_loop'); fz.solve(fs); b=[b for b in fs.blocks.values() if b.name=='E-101'][0]
import json, simulate_engine as se
c=se.simulate(json.load(open('data/examples/cw_loop.json')),run_economics=True)['costing']
print('motor: duty =',b.duty,'S y CBM =',[(e['Size S'],e['CBM USD (2024)']) for e in c['equipment'] if e['Tag']=='E-101'],'ISBL %.0f'%c['isbl_usd'])
S={s.name:s for s in fs.streams.values()}; h=lambda s:CP.PropsSI('H','T',s.temperature+273.15,'P',s.pressure_bar*1e5,'Water')/1e3
q=1e5/31536*(h(S['S-cwwarm'])-h(S['S-cw-p'])); print('calor al agua %.1f kW'%q)
b.duty=q; A,d=es.size_heat_exchanger(b,fs); print('A = %.1f m2'%A,'U',d['U_used'],'LMTD %.1f F %.2f'%(d['dTlm'],d['F']))
print('CBM = %.0f USD'%ec.bare_module_cost(b.eq_type,A,year_target=2024)['CBM'])
```

Salida en `main` `f47d5c8`:

```text
motor: duty = 0 S y CBM = [(0.0, 0.0)] ISBL 630336
calor al agua 333.4 kW
A = 16.2 m2 U 500 LMTD 47.3 F 0.87
CBM = 122474 USD
```

Reproducción de #206 G3-18, con el preludio 6.3:

```python
import math, econ_defaults as ed
for k in ("feed_effluent", "hen"): r, x = R(L(k)); print(k, x, [z["name"] for z in r["economics"]["capex"]["zero_cost_blocks"]], ut(r, "F-101"), [round(u["flowrate"]) for u in r["costing"]["utilities"] if "Steam" in u["name"]])
a, b = 250-150, 155.7-30; dt = (a-b)/math.log(a/b); print("LMTD", round(dt), " A(U=300)", round(366e3/300/dt, 1))
ed.set_heat_integration_factor(1.0); print("factor 1,0:", {k: R(L(k))[1]["CUT"] for k in ("feed_effluent", "hen")})
```

Salida en `main` `f47d5c8`:

```text
feed_effluent {'ISBL': 4.34, 'ingresos': 35.25, 'materias': 35.0, 'CUT': 0.088, 'VPN': -62.7, 'v': 'INVIABLE'} ['E-101'] [('F-101', 'steam_HP', 7485, 209568)] [2994]
hen {'ISBL': 4.9, 'ingresos': 48.6, 'materias': 48.0, 'CUT': 0.085, 'VPN': -80.5, 'v': 'INVIABLE'} ['E-101', 'E-102'] [('F-101', 'steam_HP', 6741, 188753)] [2696]
LMTD 112  A(U=300) 10.9
factor 1,0: {'feed_effluent': 0.214, 'hen': 0.198}
```

Comparación de supuestos añadida al unir. Las dos últimas líneas sirven a PRE-05:

```python
import json, equipment_costs as ec, simulate_engine as se
for A in (16.2, 23.5): print("cw_loop E-101", A, "m2 -> CBM", round(ec.bare_module_cost("Heat exch. — floating head", A, year_target=2024)["CBM"]))
for U, F in ((500, 0.826), (300, 1.0), (300, 0.826)): print("feed_effluent E-101 U", U, "F", F, "A", round(366.0e3/(U*112.4*F), 1), "m2")
for k in ("ldpe", "urea"):
    e = se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)["economics"]
    print(k, [(z["name"], z["eq_type"]) for z in e["capex"]["zero_cost_blocks"]])
```

```text
cw_loop E-101 16.2 m2 -> CBM 122465
cw_loop E-101 23.5 m2 -> CBM 121175
feed_effluent E-101 U 500 F 0.826 A 7.9 m2
feed_effluent E-101 U 300 F 1.0 A 10.9 m2
feed_effluent E-101 U 300 F 0.826 A 13.1 m2
ldpe [('VLV-101', 'Valve — control'), ('VLV-102', 'Valve — control')]
urea [('VLV-101', 'Valve — control'), ('VLV-102', 'Valve — control')]
```

### PRE-09 · `ANALISIS_GRUPO3_PLANTAS_INDUSTRIALES.md` da por VIABLES tres ejemplos que hoy son INVIABLES
- **Gravedad:** media (#208 G3-17 media)
- **Estado en main:** vigente. Los números de hoy se movieron un poco más desde la auditoría.
- **PR abierto:** ninguno actualiza el documento. Casi todos mueven las cifras, y dos cambian veredictos: con #226, `hda_full` (+7,26 M USD) y `gas_sweet` (+0,54) vuelven a ser VIABLES; con #230 caen a −37,5 y −17,2, y con #220, a −8,5 y −25,2. También cambian cifras #205, #224, #232 y #234 (`hno3`), y #192 sobre su propia base.
- **Ejemplos:** `industrial`, `hda_full`, `gas_sweet`, `talara`, `sugar`, `hno3`, `quimpac`
- **Dónde:** tabla de resultados de `docs/ANALISIS_GRUPO3_PLANTAS_INDUSTRIALES.md` (julio) y `docs/AUDITORIA_TALARA.md`.
- **Actual y esperado (documento → `main`):**

  | Ejemplo | ISBL (M USD) | NPV (M USD) | Veredicto |
  |---|---|---|---|
  | `industrial` | 27,7 → 244,1 | +7,78 → −283,13 | VIABLE → INVIABLE |
  | `hda_full` | 31,2 → 28,8 | +7,67 → −0,87 | VIABLE → INVIABLE |
  | `gas_sweet` | 12,8 → 13,5 | +1,50 → −0,18 | VIABLE → INVIABLE |
  | `talara` | 42,4 → 50,0 | −14,84 → −719,17 | INVIABLE (ya no «marginal») |
  | `sugar` | 56,9 → 53,8 | −17,62 → −11,84 | INVIABLE |
  | `hno3` | 11,0 → 10,6 | −21,3 en la tabla, −13,5 en la nota → −14,32 | INVIABLE |
  | `quimpac` | 51,3 → 48,3 | −102,56 → −99,34 | INVIABLE |

- **Fuente:** corrida de `main`. En la auditoría, los NPV eran −284,97 (`industrial`), −0,53 (`hda_full`), −720,89 (`talara`) y −14,46 (`hno3`).
- **Efecto / Nota:** `AUDITORIA_TALARA.md` cita 38 bloques, ingresos de 346,9 M USD y NPV de −12,6 M USD; hoy son 72 bloques, 235,4 y −719,2 M USD. Las causas de las filas de `industrial` y `talara` están en #208 G3-01, #208 G3-02 y #208 G3-03; las demás no se rastrearon. `hda_full` y `gas_sweet` quedan tan cerca de cero que varios PR abiertos les cambian el veredicto. Conviene fechar la tabla como histórica después de esos merges, y no copiar números nuevos ahora. #206 señala lo mismo en la introducción de su grupo 3.

Reproducción de #208 G3-17, con el preludio 8.3:

```python
for k in "industrial hda_full gas_sweet talara sugar hno3 quimpac".split(): print(k, ECO(k))
```

Salida en `main` `f47d5c8`:

```text
industrial {'ISBL': 244.1, 'NPV': -283.13, 'revenue': 52.715, 'crm': 9.003, 'cut': 2.832, 'cwt': 0.0, 'col': 0.4}
hda_full {'ISBL': 28.83, 'NPV': -0.87, 'revenue': 66.588, 'crm': 49.805, 'cut': 1.873, 'cwt': 0.0, 'col': 0.4}
gas_sweet {'ISBL': 13.5, 'NPV': -0.18, 'revenue': 202.573, 'crm': 185.0, 'cut': 1.958, 'cwt': 0.0, 'col': 0.35}
talara {'ISBL': 50.01, 'NPV': -719.17, 'revenue': 235.427, 'crm': 236.004, 'cut': 67.634, 'cwt': 0.0, 'col': 0.525}
sugar {'ISBL': 53.81, 'NPV': -11.84, 'revenue': 48.198, 'crm': 10.2, 'cut': 5.673, 'cwt': 0.0, 'col': 4.45}
hno3 {'ISBL': 10.57, 'NPV': -14.32, 'revenue': 2.754, 'crm': 0.422, 'cut': -0.048, 'cwt': 0.0, 'col': 0.375}
quimpac {'ISBL': 48.3, 'NPV': -99.34, 'revenue': 0.956, 'crm': 0.088, 'cut': 0.015, 'cwt': 0.0, 'col': 0.2}
```

### PRE-10 · `salt_crystal` no tiene precios, y el 92 % de la sal sale en un desecho sin costo
- **Gravedad:** media (#208 G5-15 media; #206 G4-10 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno pone precios ni recircula el licor madre. Cambian la cifra: #228 sube la mano de obra de 0,7 a 1,3 M USD/año, porque reconoce los otros tres equipos; #232 sube los servicios de 23 249 a 61 573 USD/año.
- **Ejemplos:** `salt_crystal`
- **Dónde:** `S-brine`, `S-salt` y `S-mother`.
- **Actual:** la salmuera y la sal, único producto, están a 0 USD/t: ingresos y materia prima de 0 USD/año. De 2 600 t/año de NaCl que entran, 200 salen como producto y 2 400 en el licor madre (92,3 %), marcado como desecho y sin costo de disposición. Se gastan 11,3 t de vapor por tonelada de sal, antes del factor 0,40.
- **Esperado:** precios de compra y de venta mayores que cero, o declarar en `_model_notes` que el ejemplo no tiene economía; y un destino para el licor madre. **Fuente:** balance por componente y contradicción interna: `chloralkali_hcl` compra NaCl a 80 USD/t, con lo que 200 t/año serían unos 16 000 USD/año.
- **Efecto / Nota:** a ese precio el ingreso no cubre ni los servicios (23 249 USD/año), así que el ejemplo seguiría inviable. La solubilidad usada es correcta y casi no cambia con la temperatura, como dicen sus notas (IUPAC, no abierta en la auditoría): por eso enfriar recupera poco. Lo que falta es la recirculación; en el límite, casi toda la sal saldría como producto. Las notas aclaran que no toda la sal cristaliza, pero no mencionan ni los precios ni la pérdida.

Reproducción de #208 G5-15:

```python
import json, simulate_engine as sim
d = json.load(open("data/examples/salt_crystal.json", encoding="utf-8"))
print([(s["name"], s["role"], s.get("price_usd_per_tm")) for s in d["streams"].values() if s["role"] in ("feed", "product")])
print(sim.simulate(d, run_economics=True)["economics"]["opex_usd_yr"])
```

Salida en `main` `f47d5c8`:

```text
[('S-brine', 'feed', 0.0), ('S-salt', 'product', 0.0)]
{'revenue': 0.0, 'crm': 0.0, 'cut': 23248.528319928486, 'cwt': 0.0, 'col': 700000.0}
```

Reproducción de #206 G4-10, con el preludio 6.4:

```python
o = R(L('salt_crystal')); m = {s['name']: s['mass_flow']*s['composition'].get('sodium_chloride', 0) for s in o['streams']}
print({k: round(m[k], 1) for k in ('S-brine', 'S-salt', 'S-mother')}, 'al desecho:', round(100*m['S-mother']/m['S-brine'], 1), '%')
print('vapor/sal =', round([u[3] for u in o['costing']['utilities_summary'] if u[0] == 'EV-101'][0]/m['S-salt'], 1), 't/t;', o['economics']['opex_usd_yr'])
```

Salida en `main` `f47d5c8`:

```text
{'S-brine': 2600.0, 'S-salt': 200.2, 'S-mother': 2399.8} al desecho: 92.3 %
vapor/sal = 11.3 t/t; {'revenue': 0.0, 'crm': 0.0, 'cut': 23248.528319928486, 'cwt': 0.0, 'col': 700000.0}
```

### PRE-11 · `cw_loop` compra el aire atmosférico a 1 USD/t
- **Gravedad:** media (#208 G6-15 media; #206 G5-17 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `cw_loop`
- **Dónde:** `S-air`.
- **Actual:** 200 000 t/año a 1 USD/t son 200 000 USD/año de materia prima, la mitad del margen del aceite (400 000 USD/año).
- **Esperado:** 0 USD/año. El aire lo mueve FN-101, cuya electricidad ya se cobra (1 251 USD/año según #206). **Fuente:** coherencia interna: `cw_natural`, `sulfuric`, `blower`, `gas_expander` y `air_sep` valoran el aire en 0, y los análisis de los grupos 3, 5 y 6 dicen que eso es lo correcto.
- **Efecto / Nota:** con el aire a 0 el NPV pasa de −73,3 a −71,8 M USD; sigue inviable.

Reproducción de #208 G6-15:

```python
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/cw_loop.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
fs=json.load(open('data/examples/cw_loop.json'));st=fs['streams'];st=st.values() if isinstance(st,dict) else st
print([(s['name'],s['mass_flow'],s['price_usd_per_tm'],s['mass_flow']*s['price_usd_per_tm']) for s in st if s['name']=='S-air'],r['economics']['opex_usd_yr'])
```

Salida en `main` `f47d5c8`:

```text
[('S-air', 200000, 1.0, 200000.0)] {'revenue': 48400000.0, 'crm': 48206000.0, 'cut': 3034.468334628233, 'cwt': 0.0, 'col': 300000.0}
```

Reproducción de #206 G5-17:

```python
import examples_registry as er
for k in ('cw_loop','cw_natural','sulfuric','blower','gas_expander'):
    for s in er.load_example(k).streams.values():
        if s.src==0 and 'nitrogen' in (s.composition or {}): print(k,s.name,s.mass_flow,'t/a x',s.price_usd_per_tm,'=',s.mass_flow*s.price_usd_per_tm,'USD/a')
```

Salida en `main` `f47d5c8`:

```text
cw_loop S-air 200000 t/a x 1.0 = 200000.0 USD/a
cw_natural S-natural-air 8000000 t/a x 0.0 = 0.0 USD/a
sulfuric S-aire 1065 t/a x 0.0 = 0.0 USD/a
blower S-air 120000 t/a x 0 = 0 USD/a
gas_expander S-aire 120000.0 t/a x 0.0 = 0.0 USD/a
```

### PRE-12 · Cinco ejemplos venden más caro un producto que no transformaron
- **Gravedad:** media (#206 G2-12 media; #206 G6-21 baja). Es la misma causa en los cinco; `letdown` por sí solo sería baja.
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `parallel`, `pfr`, `hydraulic`, `nested_recycle`, `letdown`
- **Dónde:** precios de la alimentación y del producto.
- **Actual:**

  | Ejemplo | Alimentación → producto | Sobreprecio |
  |---|---|---|
  | `parallel` | etanol puro a 25 °C, 400 → 450 USD/t, tras dos CSTR sin reacción | 4 000 000 USD/año |
  | `pfr` | etilenglicol puro a 25 °C, 500 → 520 USD/t, tras un PFR sin reacción | 1 200 000 USD/año |
  | `hydraulic` | agua, 80 → 120 USD/t, por calentarla de 25 a 40 °C | 200 000 USD/año |
  | `letdown` | metanol puro a 30 °C, 350 → 355 USD/t, tras bombearlo a 29 bar y estrangularlo a 4 bar (40 000 t/año) | 200 000 USD/año |
  | `nested_recycle` | metanol al 50 % a 300 USD/t → al 45,6 % a 380 USD/t, tras un CSTR sin reacción | producto más diluido y 27 % más caro |

- **Esperado:** sin transformación no hay valor añadido: el mismo precio, o un reactor con reacción. **Fuente:** contradicción interna entre las composiciones de entrada y de salida.
- **Efecto / Nota:** los cinco ya son inviables, y quitar el sobreprecio solo los empeora (tabla del fragmento añadido). En `nested_recycle` la purga se lleva 2 108 de las 10 000 t/año de metanol sin ingreso ni costo. Solo `hydraulic` estaba advertido («no es un caso económico», análisis de julio).

Reproducción de #206 G2-12:

```python
import json, flowsheet_model as fm, flowsheet_solver as fsv
def run(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
for k, a, z in (("parallel", "S-feed", "S-out"), ("pfr", "S-feed", "S-out"), ("hydraulic", "S-feed", "S-product"), ("nested_recycle", "S-fresh", "S-prod")):
    fs, B, S = run(k); f = lambda s: (round(s.mass_flow), {c: round(w, 3) for c, w in s.composition.items()}, s.price_usd_per_tm)
    print(k, f(S[a]), "->", f(S[z]), "reacciones:", [b.reactions for b in B.values() if "Reactor" in b.eq_type])
p = S["S-purge"]; print("metanol en purga", round(p.mass_flow*p.composition["methanol"]), "t/a de", S["S-fresh"].mass_flow*.5)
```

Salida en `main` `f47d5c8`:

```text
parallel (80000, {'ethanol': 1.0}, 400) -> (80000, {'ethanol': 1.0}, 450) reacciones: [[], []]
pfr (60000, {'ethylene glycol': 1.0}, 500) -> (60000, {'ethylene glycol': 1.0}, 520) reacciones: [[]]
hydraulic (5000, {'water': 1.0}, 80.0) -> (5000, {'water': 1.0}, 120.0) reacciones: []
nested_recycle (20000, {'methanol': 0.5, 'water': 0.5}, 300) -> (17293, {'methanol': 0.456, 'water': 0.544}, 380) reacciones: [[]]
metanol en purga 2108 t/a de 10000.0
```

Reproducción de #206 G6-21:

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
r = R("letdown")
print([(s["name"], round(s["temperature_C"], 1), s["pressure_bar"], s["composition"]) for s in r["streams"]])
o = r["economics"]["opex_usd_yr"]; print("ingreso - materia prima:", o["revenue"] - o["crm"])
```

Salida en `main` `f47d5c8`:

```text
[('S-feed', 30.0, 1.013, {'methanol': 1.0}), ('S-hp', 30.0, 29.012999999999998, {'methanol': 1.0}), ('S-lp', 30.0, 4.012999999999998, {'methanol': 1.0})]
ingreso - materia prima: 200000.0
```

Fragmento añadido al unir (NPV en M USD sin el sobreprecio). Las dos primeras líneas sirven a PRE-04, y la tercera, a PRE-13:

```python
import json, simulate_engine as se
def npv(k, precios):
    d = json.load(open(f"data/examples/{k}.json"))
    for s in d["streams"].values():
        if s["name"] in precios: s["price_usd_per_tm"] = precios[s["name"]]
    e = se.simulate(d, run_economics=True)["economics"]; return round(e["NPV_usd"]/1e6, 2), e["veredicto"]
for p in (70, 72): print("decanter S-mix", p, npv("decanter", {"S-mix": p}))
print("steam_turbine", npv("steam_turbine", {}), "con vapor a 28 y 20 USD/t", npv("steam_turbine", {"S-vapor-HP": 28, "S-vapor-LP": 20}))
for k, c, p in (("parallel", "S-out", 400), ("pfr", "S-out", 500), ("hydraulic", "S-product", 80), ("nested_recycle", "S-prod", 300), ("letdown", "S-lp", 350)):
    print(k, npv(k, {}), "sin sobreprecio", npv(k, {c: p}))
```

```text
decanter S-mix 70 (0.11, 'VIABLE')
decanter S-mix 72 (-0.14, 'INVIABLE')
steam_turbine (-5.82, 'INVIABLE') con vapor a 28 y 20 USD/t (-10.25, 'INVIABLE')
parallel (-29.03, 'INVIABLE') sin sobreprecio (-53.61, 'INVIABLE')
pfr (-40.43, 'INVIABLE') sin sobreprecio (-47.8, 'INVIABLE')
hydraulic (-5.6, 'INVIABLE') sin sobreprecio (-6.82, 'INVIABLE')
nested_recycle (-18.92, 'INVIABLE') sin sobreprecio (-27.42, 'INVIABLE')
letdown (-23.7, 'INVIABLE') sin sobreprecio (-24.93, 'INVIABLE')
```

### PRE-13 · `steam_turbine`: 50 000 t/año de vapor de 40 bar entran gratis y salen sin valor
- **Gravedad:** media (#206 G6-16 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `steam_turbine`
- **Dónde:** `S-vapor-HP` y `S-vapor-LP`, sin precio.
- **Actual:** materia prima e ingresos de 0; el ejemplo solo ve 410 286 USD/año de electricidad generada.
- **Esperado:** valorar los dos extremos. Con los precios del propio simulador (HP a 28 y LP a 20 USD/t), el vapor pierde 400 000 USD/año, casi todo lo que gana la electricidad: queda un margen de 10 286 USD/año. **Fuente:** contradicción interna (`equipment_ports.UTILITIES`).
- **Efecto / Nota:** los niveles no coinciden exactamente (HP a 40 barg y LP a 5 barg, frente a 4 bar absolutos), así que la cifra es orientativa. Con esos precios el NPV pasa de −5,8 a −10,3 M USD; ya era inviable. `ANALISIS_GRUPO3` acepta el vapor sin precio cuando es un servicio de proceso, pero aquí el vapor es lo que mueve la economía del ejemplo.

Reproducción de #206 G6-16:

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
import equipment_ports as ep
r = R("steam_turbine"); print(r["economics"]["opex_usd_yr"])
dv = 50000*(ep.UTILITIES["steam_HP"]["price"] - ep.UTILITIES["steam_LP"]["price"])
print("valor perdido por el vapor:", dv, "| neto:", round(-r["economics"]["opex_usd_yr"]["cut"] - dv))
```

Salida en `main` `f47d5c8`:

```text
{'revenue': 0.0, 'crm': 0.0, 'cut': -410286.01317319955, 'cwt': 0.0, 'col': 300000.0}
valor perdido por el vapor: 400000.0 | neto: 10286
```

### PRE-14 · `feed_effluent` y `hen` descuentan dos veces el calor recuperado
- **Gravedad:** media (#206 G3-18 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno lo corrige. #232 cambia la cifra: F-101 pasa a quemar gas, y el costo de servicios queda en 0,038 M USD/año en `feed_effluent` y 0,041 en `hen`, frente a 0,090 y 0,087 con factor 1,0. #230 menciona que el factor 0,4 no tiene fuente, sin cambiarlo.
- **Otros PR que cambian la salida del fragmento, sin evaluar el efecto:** #220.
- **Ejemplos:** `feed_effluent`, `hen`
- **Dónde:** servicio de F-101 y factor de integración térmica de `econ_defaults.py` (0,40).
- **Actual:** F-101 ya está reducido por el cruce de calor dibujado, y su servicio se vuelve a multiplicar por 0,40: 7 485 t/año de vapor HP pasan a 2 994 en `feed_effluent`, y 6 741 pasan a 2 696 en `hen`.
- **Esperado:** factor 1,0 en un ejemplo que ya dibuja su integración. El costo de servicios subiría de 0,088 a 0,214 M USD/año en `feed_effluent` y de 0,085 a 0,198 en `hen`. **Fuente:** el comentario de `econ_defaults.py`, que define el factor como el ahorro por cruce de corrientes.
- **Efecto / Nota:** el NPV baja alrededor de 1 M USD en cada uno (−62,7 → −63,7 y −80,5 → −81,4), sin cambio de veredicto. #208 no revisó este factor: lo dejó como convención del repo. Es una parte de #206 G3-18, separada de PRE-08 porque la causa y el arreglo son otros.

Fragmento de #206 G3-18 omitido aquí: ya está en PRE-08, y su última línea muestra el servicio con factor 1,0.

### PRE-15 · `ANALISIS_GRUPO1_INTRODUCTORIOS.md`: los números ya no salen, y la explicación de `ethanol` dejó de valer
- **Gravedad:** media (#208 G1-25 media)
- **Estado en main:** vigente. Solo se movió `hda` desde la auditoría (−20,98 → −20,80 M USD).
- **PR abierto:** ninguno actualiza el documento. Cambian las cifras #220 (`ammonia`, −83,1 M USD), #230 (los siete ejemplos), #232, #226, #223, #224, #231 (`biodiesel`) y #233 (`methanol` pasa a `warning`). Con #224 desaparece el aviso R = R_min = 0 de `ethanol`, y su columna pasa de 17,1 a 220 kW. #192, sobre su propia base, mueve centésimas.
- **Ejemplos:** `methanol`, `distillation`, `cdu`, `hda`, `ammonia`, `ethanol`, `biodiesel`
- **Dónde:** `docs/ANALISIS_GRUPO1_INTRODUCTORIOS.md`.
- **Actual y esperado:**

  | Ejemplo | NPV del documento (M USD) | NPV en `main` (M USD) |
  |---|---:|---:|
  | `methanol` | +11,86 | +10,58 |
  | `distillation` | +2,72 | +3,46 |
  | `cdu` | +11,16 | +13,14 |
  | `hda` | −21,78 | −20,80 |
  | `ammonia` | −24,92 | −27,28 |
  | `ethanol` | −16,51 | −12,37 |
  | `biodiesel` | −7,07 | −5,96 |

- **Fuente:** corrida de `main`.
- **Efecto / Nota:** los veredictos no cambian, pero el argumento de `ethanol` sí. El documento atribuye su inviabilidad a un rehervidor de 1 581 kW y su aviso a E-101 (99 contra 92 °C); hoy la columna usa 17,1 kW y el aviso es R = R_min = 0 en T-101. Conviene fecharlo como histórico o volver a generarlo. #206 anota también que los siete están desactualizados.

Reproducción de #208 G1-25, con el preludio 8.1:

```python
for k in ('methanol', 'distillation', 'cdu', 'hda', 'ammonia', 'ethanol', 'biodiesel'):
    r, S, B, U = sim(k); print(k, r['solver']['overall_status'], round(r['economics']['NPV_usd'] / 1e6, 2), r['economics']['veredicto'], round(B['T-101']['duty_kW'], 1) if k == 'ethanol' else '')
print(sim('ethanol')[0]['solver']['energy_warnings'])
```

Salida en `main` `f47d5c8`:

```text
methanol ok 10.58 VIABLE
distillation ok 3.46 VIABLE
cdu ok 13.14 VIABLE
hda ok -20.8 INVIABLE
ammonia ok -27.28 INVIABLE
ethanol warning -12.37 INVIABLE 17.1
biodiesel ok -5.96 INVIABLE
['⚠ Column T-101: ⚠ R=0.000 ≤ R_min=0.000: imposible.  Aumentar R_factor (>0.00 requerido).']
```

### PRE-16 · `ANALISIS_GRUPO5_QUIMICA.md`: `soap`, su único ejemplo «viable», hoy es inviable, y dos conclusiones sobre la escala no se sostienen
- **Gravedad:** media (#208 G5-20 media; #206 G5-23 baja). Se toma media porque cambian un veredicto y dos conclusiones.
- **Estado en main:** vigente
- **PR abierto:** ninguno actualiza el documento. Cambian las cifras #220 (`ldpe`, −90,2 M USD), #230 (`soap`, −3,73), #232, #234, #226, #223, #224, #228 y #205. `urea` a ×100 pasa a INVIABLE con #220, #230 o #232, y sube a +4,8 M USD con #226. #192, sobre su propia base, la deja en +1,4.
- **Ejemplos:** `soap`, `sulfuric`, `ldpe`, `acetic`, `urea`, `chloralkali_hcl`, `ethylene_crk`
- **Dónde:** `docs/ANALISIS_GRUPO5_QUIMICA.md`, del 18 de julio de 2026. Los modelos se rehicieron en noviembre.
- **Actual y esperado (documento → `main`):**

  | Ejemplo | ISBL (M USD) | NPV (M USD) |
  |---|---|---|
  | `soap` | 1,39 → 2,13 | **+0,05 → −0,74 (ya no es viable)** |
  | `sulfuric` | 1,18 → 0,98 | −8,05 → −8,02 |
  | `ldpe` | 2,45 → 4,36 | −9,99 → −14,07 |
  | `acetic` | 3,52 → 2,93 | −10,77 → −9,55 |
  | `urea` | 5,13 → 6,31 | −12,22 → −16,64 |
  | `chloralkali_hcl` | 7,07 → 6,69 | −16,34 → −11,93 |
  | `ethylene_crk` | 6,76 → 6,48 | −18,12 → −17,36 |

- **Fuente:** corrida de `main`; las dos auditorías dan los mismos valores.
- **Efecto / Nota:** el documento dice que en `sulfuric` los ingresos no crecen con la alimentación, y sí crecen: de 0,206 a 2,065 M USD/año al multiplicarla por 10. Dice que `urea` a ×100 da +13,8 M USD, y hoy da +2,0. La tabla acumulada del documento también cambia, y la frase «`soap` → VIABLE» debería decir que es histórica.

Reproducción de #208 G5-20:

```python
import json, simulate_engine as sim
def corre(k, f=1):
    d = json.load(open(f"data/examples/{k}.json", encoding="utf-8"))
    for s in d["streams"].values():
        if s["role"] == "feed": s["mass_flow"] *= f
    r = sim.simulate(d, run_economics=True); e = r["economics"]
    print(k, f, r["summary"]["overall_status"], round(r["costing"]["isbl_usd"]), round(e["NPV_usd"]), e["veredicto"], round(e["opex_usd_yr"]["revenue"]))
for k in ("soap", "sulfuric", "ldpe", "acetic", "urea", "chloralkali_hcl", "ethylene_crk"): corre(k)
corre("sulfuric", 10); corre("urea", 100)
```

Salida en `main` `f47d5c8`:

```text
soap 1 warning 2125567 -741805 INVIABLE 2048485
sulfuric 1 ok 979147 -8022348 INVIABLE 206458
ldpe 1 ok 4361120 -14071637 INVIABLE 840000
acetic 1 ok 2926338 -9551348 INVIABLE 1058496
urea 1 ok 6311900 -16635042 INVIABLE 581827
chloralkali_hcl 1 ok 6692230 -11932014 INVIABLE 1138306
ethylene_crk 1 ok 6481021 -17357515 INVIABLE 670527
sulfuric 10 ok 979147 -8939829 INVIABLE 2064576
urea 100 ok 6358545 2028688 VIABLE 58182680
```

Fragmento de #206 G5-23 omitido: repite la primera parte del de #208 G5-20, con los mismos siete ejemplos.

### PRE-17 · `ANALISIS_GRUPO2_REACTORES_SOLVER.md` ya no reproduce el ISBL ni el NPV
- **Gravedad:** baja (#208 G2-23 baja)
- **Estado en main:** vigente
- **PR abierto:** ninguno actualiza el documento. Cambian las cifras #220 (`haber_rec`, ISBL de 123,7 M USD y NPV de −262,7), #230 (los seis), #232 (`smr_eq`, `haber_rec`), #234 (`ethane_pfr`, `dist_eth_az`), #226, y en `rxn_flash_col` #223 y #224. #192, sobre su propia base, mueve centésimas.
- **Ejemplos:** `smr_eq`, `ethane_pfr`, `haber_rec`, `dist_eth_az`, `rxn_flash_col`, `hydraulic`
- **Dónde:** tabla de resultados del documento.
- **Actual y esperado (documento → `main`):**

  | Ejemplo | ISBL (M USD) | NPV (M USD) |
  |---|---|---|
  | `smr_eq` | 10,2 → 9,56 | −25,98 → −24,44 |
  | `ethane_pfr` | 6,4 → 6,22 | −17,99 → −17,68 |
  | `haber_rec` | 13,9 → 13,48 | −32,51 → −32,01 |
  | `dist_eth_az` | 2,1 → 1,53 | −9,65 → −8,43 |
  | `rxn_flash_col` | 3,5 → 3,06 | −14,26 → −12,84 |
  | `hydraulic` | 1,0 → 0,58 | −6,42 → −5,60 |

- **Fuente:** corrida de `main`.
- **Efecto / Nota:** el veredicto (INVIABLE) no cambia en ninguno.

Reproducción de #208 G2-23, con el preludio 8.2:

```python
doc = dict(smr_eq=(10.2,-25981757), ethane_pfr=(6.4,-17989311), haber_rec=(13.9,-32512000), dist_eth_az=(2.1,-9653699), rxn_flash_col=(3.5,-14257603), hydraulic=(1.0,-6417282))
for k, (i, v) in doc.items():
    fs, B, s = L(k); e = se._economics(fs, None); print(k, "ISBL doc", i, "hoy", round(e["capex"]["isbl_usd"]/1e6,2), "M | NPV doc", v, "hoy", round(e["NPV_usd"]))
```

Salida en `main` `f47d5c8`:

```text
smr_eq ISBL doc 10.2 hoy 9.56 M | NPV doc -25981757 hoy -24444054
ethane_pfr ISBL doc 6.4 hoy 6.22 M | NPV doc -17989311 hoy -17678504
haber_rec ISBL doc 13.9 hoy 13.48 M | NPV doc -32512000 hoy -32013268
dist_eth_az ISBL doc 2.1 hoy 1.53 M | NPV doc -9653699 hoy -8427207
rxn_flash_col ISBL doc 3.5 hoy 3.06 M | NPV doc -14257603 hoy -12841346
hydraulic ISBL doc 1.0 hoy 0.58 M | NPV doc -6417282 hoy -5595937
```

### PRE-18 · `ANALISIS_GRUPO4_ALIMENTARIA_BIOPROCESO.md`: números, bloques y alcance de `penicillin` desactualizados
- **Gravedad:** baja (#208 G4-33 baja)
- **Estado en main:** vigente
- **PR abierto:** ninguno actualiza el documento. #230 cambia las siete cifras y el veredicto de `bread` (NPV de −0,62 M USD, INVIABLE). #232 y #226 mueven algunas por poco; #192, sobre su propia base, también.
- **Ejemplos:** `bread`, `beer`, `pasteurizer`, `potato_chips`, `penicillin`, `pineapple`, `leche_gloria`
- **Dónde:** `docs/ANALISIS_GRUPO4_ALIMENTARIA_BIOPROCESO.md`, del 18 de julio de 2026.
- **Actual y esperado (documento → `main`):**

  | Ejemplo | ISBL (M USD) | NPV (USD) | TIR (%) | Bloques |
  |---|---|---|---|---|
  | `bread` | 1,96 → 1,64 | +682 403 → +1 216 462 | 13,9 → 18,0 | sin dato → 5 |
  | `beer` | 1,76 → 1,45 | +1 530 000 → +2 060 667 | 19,3 → 24,8 | sin dato → 5 |
  | `pasteurizer` | 0,67 → 0,37 | −3 662 518 → −3 028 323 | no existe | 6 → 4 |
  | `potato_chips` | 1,17 → 0,72 | −3 486 716 → −2 556 723 | no existe | sin dato → 3 |
  | `penicillin` | 4,53 → 5,18 | −13 811 624 → −15 285 508 | no existe | sin dato → 5 |
  | `pineapple` | 4,35 → 4,07 | −30 992 999 → −30 413 277 | no existe | 8 → 6 |
  | `leche_gloria` | 12,2 → 10,27 | −40 030 000 → −37 074 010 | no existe | 21 → 19 |

- **Fuente:** corrida de `main`. #206 anota el mismo desfase en `bread` y `beer`.
- **Efecto / Nota:** ningún veredicto cambia. El documento describe `penicillin` como fermentación, y hoy es solo recuperación. La viabilidad de `bread` depende además de vender un pan con 46 % de agua, según #208.

Reproducción de #208 G4-33, con el preludio 8.4:

```python
for k in ('bread','beer','pasteurizer','potato_chips','penicillin','pineapple','leche_gloria'):
    e=E(k); x=e['economics']; print(k,'ISBL',round(e['summary']['ISBL']/1e6,2),'NPV',round(x['NPV_usd']),'IRR',x['IRR_str'],x['veredicto'],'bloques',e['summary']['n_blocks'],'ingreso',round(x['opex_usd_yr']['revenue']))
```

Salida en `main` `f47d5c8`:

```text
bread ISBL 1.64 NPV 1216462 IRR 18.0 VIABLE bloques 5 ingreso 1831500
beer ISBL 1.45 NPV 2060667 IRR 24.8 VIABLE bloques 5 ingreso 2055232
pasteurizer ISBL 0.37 NPV -3028323 IRR no existe (flujos negativos) INVIABLE bloques 4 ingreso 600000
potato_chips ISBL 0.72 NPV -2556723 IRR no existe (flujos negativos) INVIABLE bloques 3 ingreso 1315000
penicillin ISBL 5.18 NPV -15285508 IRR no existe (flujos negativos) INVIABLE bloques 5 ingreso 231762
pineapple ISBL 4.07 NPV -30413277 IRR no existe (flujos negativos) INVIABLE bloques 6 ingreso 308700
leche_gloria ISBL 10.27 NPV -37074010 IRR no existe (flujos negativos) INVIABLE bloques 19 ingreso 5970912
```

### PRE-19 · `ANALISIS_GRUPO6_MATERIALES_ENERGIA.md`: números y descripciones que ya no salen
- **Gravedad:** baja (#208 G6-27 baja)
- **Estado en main:** vigente. Desde la auditoría solo se movieron `nuclear` (−9,34 → −9,32 M USD) y `rankine` (−19,83 → −19,81).
- **PR abierto:** ninguno actualiza el documento. Cambian las cifras #230 (los siete), #232 (`air_sep`, `cement`), #234 (`glass`, `nuclear`), #220 (`air_sep`) y #226 (`cement`).
- **Ejemplos:** `glass`, `air_sep`, `cement`, `water_treat`, `desal`, `nuclear`, `rankine`
- **Dónde:** tabla de resultados del documento y sus notas sobre `glass` y `cement`.
- **Actual y esperado (documento → `main`):**

  | Ejemplo | ISBL (M USD) | NPV (M USD) |
  |---|---|---|
  | `glass` | 1,15 → 5,44 | −3,6 → −12,5 |
  | `air_sep` | 2,86 → 2,27 | −8,2 → −6,7 |
  | `cement` | 4,18 → 3,96 | −11,7 → −11,3 |
  | `water_treat` | 6,06 → 5,34 | −14,7 → −13,2 |
  | `desal` | 7,87 → 7,57 | −65,0 → −64,3 |
  | `nuclear` | 1,69 → 2,02 | −8,6 → −9,3 |
  | `rankine` | 271,9 (6,69 tras su corrección) → 7,04 | −574 → −19,8 |

- **Fuente:** corrida de `main`.
- **Efecto / Nota:** los siete siguen INVIABLES. «`glass` ×100 da +110,7 M» sale hoy +103,4 M USD, con el horno aún en 30 kW para una carga de 12,5 MW y el combustible manual sin escalar: no prueba viabilidad a escala industrial. También quedó viejo «`cement`: 560 tm/yr clínker»: el ejemplo declara que es cal.

Reproducción de #208 G6-27:

```python
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/glass.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
for k in 'glass air_sep cement water_treat desal nuclear rankine'.split():
    r=se.simulate(json.load(open(f'data/examples/{k}.json')),run_economics=True);print(k,r['summary']['ISBL'],round(r['economics']['NPV_usd']),r['economics']['veredicto'])
d=json.load(open('data/examples/glass.json'))
for s in d['streams'].values():
    if s.get('mass_flow_locked'):s['mass_flow']*=100
r=se.simulate(d,run_economics=True);print('x100',r['economics']['NPV_usd'],r['summary']['ISBL'],[(b['S'],b['duty_kW']) for b in r['blocks'] if 'GLASS' in b['name']])
```

Salida en `main` `f47d5c8`:

```text
glass 5440799.27 -12510664 INVIABLE
air_sep 2269553.86 -6664493 INVIABLE
cement 3963729.83 -11308806 INVIABLE
water_treat 5344011.21 -13242832 INVIABLE
desal 7570989.39 -64330707 INVIABLE
nuclear 2022996.41 -9324859 INVIABLE
rankine 7039875.0 -19811608 INVIABLE
x100 103414064.23029773 5440799.27 [(30.0, 12494.022138720262)]
```

### PRE-20 · Dos cifras desfasadas en `A4_LAZO_LACTEO.md`
- **Gravedad:** baja (#208 G4-34 baja)
- **Estado en main:** corregido. El PR #196, ya en `main`, cambió el ejemplo y el documento.
- **PR abierto:** ninguno que reabra el defecto. #229 reescribe este documento y el ejemplo; medido sobre su propia base, conserva 126,35 °C y el mismo ISBL.
- **Otros PR que cambian la salida del fragmento, sin evaluar el efecto:** #192, #220.
- **Ejemplos:** `lazo_vapor_lacteo`
- **Dónde:** `docs/A4_LAZO_LACTEO.md`, §2 y §5 en la versión auditada.
- **Actual:** el documento y el ejemplo coinciden: S-218 a 126,35 °C e ISBL de 3,45 M USD.
- **Esperado:** lo mismo. En la base auditada el documento decía 126,32 °C y 2,02 M USD, y el ejemplo daba 126,35 °C y 2,10 M USD. **Fuente:** corrida de `main` y lectura del documento actual.
- **Efecto / Nota:** el ISBL subió de 2,10 a 3,45 M USD porque el ejemplo ahora incluye los evaporadores, y el documento lo explica.

Reproducción de #208 G4-34, con el preludio 8.4:

```python
fs,r,B,S=R('lazo_vapor_lacteo'); print([round(s.temperature,2) for n,s in S.items() if n.startswith('S-218')],E('lazo_vapor_lacteo')['summary']['ISBL'])
```

Salida en `main` `f47d5c8`:

```text
[126.35] 3453350.5
```

### PRE-21 · Dos purgas combustibles parecidas se valoran distinto
- **Gravedad:** baja (#208 G1-28 baja)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `methanol`, `ammonia`
- **Dónde:** `S-purge` de `methanol` y `S-purga` de `ammonia`.
- **Actual:** la purga de `methanol` (6 073 t/año de CO y H₂) vale 0 USD/t; la de `ammonia` (H₂ y N₂), 120 USD/t.
- **Esperado:** un mismo criterio. El poder calorífico inferior de `S-purge` es de unos 23,5 MJ/kg; a 6 USD/GJ, el gas natural del repo (300 USD/t entre 50 MJ/kg), vale unos 141 USD/t, es decir, cerca de 0,86 M USD/año. **Fuente:** cálculo con entalpías de formación usuales, puestas de memoria en #208, y el precio del gas del repo.
- **Efecto / Nota:** la purga es el 43 % de la masa alimentada. Valorarla subiría el NPV de `methanol` de +10,58 a +14,26 M USD: compensa solo una parte del efecto del precio del metanol (PRE-02).

Reproducción de #208 G1-28, con el preludio 8.1:

```python
r, S, B, U = sim('methanol'); s = S['S-purge']; c = s['composition']
hf = dict(CO2=-393.51, H2O=-241.83, CO=-110.53, MeOH=-200.9)   # kJ/mol, gas
pci = c['co'] / 28.01 * (hf['CO'] - hf['CO2']) + c['hydrogen'] / 2.016 * -hf['H2O'] + c['methanol'] / 32.04 * (hf['MeOH'] - hf['CO2'] - 2 * hf['H2O'])
print('PCI MJ/kg', pci, 'USD/t', pci * 6, 'USD/a', pci * 6 * s['mass_flow'], 'fraccion de la alimentacion', s['mass_flow'] / S['S-feed']['mass_flow'])
```

Salida en `main` `f47d5c8`:

```text
PCI MJ/kg 23.52101940895894 USD/t 141.12611645375364 USD/a 857079.0300945254 fraccion de la alimentacion 0.4337959001450947
```

### PRE-22 · `cement`: el precio de la cal está por debajo del publicado
- **Gravedad:** baja (#208 G6-24 baja)
- **Estado en main:** vigente
- **PR abierto:** ninguno toca el precio. #230, #232 y #226 cambian la cifra del NPV de `cement`.
- **Ejemplos:** `cement`
- **Dónde:** `S-quicklime`.
- **Actual:** 85 USD/t; ingresos de 48 373 USD/año.
- **Esperado:** 131–190 USD/t en la edición 2025 del USGS (columnas 2020–2024) y hasta unos 260 en la de 2026. **Fuente:** USGS, *Mineral Commodity Summaries*, Lime, fila «quicklime, at plant» [F8.6-11, F8.6-12], leída en resultados de búsqueda sin encabezados de año: la asignación se hizo por el orden de las columnas y hay que confirmarla.
- **Efecto / Nota:** con 190 USD/t el ingreso sube a 108 127 USD/año y el NPV, de −11,3 a −10,9 M USD; con 260, a −10,7. Sigue inviable. #206 no validó ningún precio de este grupo.

Reproducción de #208 G6-24:

```python
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/cement.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
m=S['S-quicklime']['mass_flow'];print(m*85,m*190,r['economics']['opex_usd_yr']['revenue'])
```

Salida en `main` `f47d5c8`:

```text
48372.63462883404 108127.06564092315 48372.63462883404
```

### PRE-23 · `cw_loop`: el recargo de 1,23 sobre el costo variable se aplica al aceite que solo pasa por la planta
- **Gravedad:** baja (#208 G6-26 baja)
- **Estado en main:** vigente
- **PR abierto:** ninguno lo corrige. #230 cambia la cifra del NPV a −74,3 M USD.
- **Otros PR que cambian la salida del fragmento, sin evaluar el efecto:** #205.
- **Ejemplos:** `cw_loop`
- **Dónde:** `econ_overrides`, vacío.
- **Actual:** NPV de −73,3 M USD. El recargo del 23 % cae sobre 48,2 M USD/año de materias primas, de los que 48,0 son gasóleo que solo se enfría: 11,1 M USD/año.
- **Esperado:** el γ sectorial (1,05–1,10, el rango que ya usa el repo) o contabilizar solo el servicio de enfriamiento. **Fuente:** 0,23 × materia prima. Es la categoría 1 de `ANALISIS_GRUPO6` («γ sectorial mal aplicado»), documento que no cubre `cw_loop`.
- **Efecto / Nota:** con γ = 1,10 el NPV sube a −34,8 M USD; sigue inviable.

Reproducción de #208 G6-26:

```python
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/cw_loop.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
import econ_defaults as ed
e=r['economics'];print(ed.get_com_coeffs().get('gamma_variable'),.23*e['opex_usd_yr']['crm'],e['com']['COM_d_usd_yr'],e['NPV_usd'],e['inputs']['com_gamma'])
```

Salida en `main` `f47d5c8`:

```text
1.23 11087380.0 60306725.87245686 -73309677.54821873 None
```

### PRE-24 · `penicillin` paga la aireación de una fermentación que ya no incluye
- **Gravedad:** baja (#208 G4-28 baja; #206 G4-21 baja)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `penicillin`
- **Dónde:** fila «Aireación estéril (oxígeno + filtrado)» de `opex_extras`.
- **Actual:** 14 400 USD/año (120 t/año a 120 USD/t).
- **Esperado:** 0, porque el caldo se compra ya fermentado y el ejemplo cubre solo la recuperación. **Fuente:** `docs/AUDITORIA_PROCESOS_INDUSTRIALES_2026-11.md`, «Recuperación de penicilina».
- **Efecto / Nota:** quitar la fila sube el NPV de −15,29 a −15,18 M USD. El rótulo de la electricidad («agitación + frío», 16 000 USD/año) puede venir del mismo alcance anterior.

Reproducción de #206 G4-21, con el preludio 6.4:

```python
print([(e['name'], e['flowrate']*e['price_usd_per_unit']) for e in L('penicillin')['opex_extras']], [b['name'] for b in L('penicillin')['blocks'].values()])
```

Salida en `main` `f47d5c8`:

```text
[('Aireación estéril (oxígeno + filtrado)', 14400.0), ('Solventes de extracción (acetato de butilo)', 75000.0), ('Energía eléctrica (agitación + frío)', 16000.0)] ['E-101 enfriamiento de caldo', 'TK-caldo', 'F-MICELIO', 'REC-101 tren extracción/cristalización', 'P-101']
```

Fragmento de #208 G4-28 omitido: repite el de #206 G4-21, que muestra las mismas tres filas.

## Contradicciones resueltas

- **Precio esperado del metanol (PRE-02).** #208 usa 355 USD/t (Methanex, precio realizado de 2024) y #206, 350–500 (precios de compra del catálogo). Son referencias distintas y compatibles. El 508 que #206 dejó sin confirmar es el precio publicado de 2024, no el realizado.
- **¿Vale el precio de 1 100 USD/t en `industrial`? (PRE-02).** El grupo 3 de #208 lo aceptó porque cabe en los precios de julio de 2026 (525–1 480); #206 lo marca como defecto. Se sostiene el defecto: el perfil del repo es de 2024, y en 2026 solo lo admite el valor de Norteamérica, cuya fecha además es dudosa. En `industrial` no decide el veredicto; en `methanol`, sí.
- **Umbral de `methanol` (PRE-02).** «Cerca de 800» y «entre 700 y 900» se precisan en 790 USD/t.
- **`talara` con los precios anteriores (PRE-01).** +118,7 M USD (#208) repone solo la gasolina; +173,3 (#206) repone también el flexigas. En `main` son +120,2 y +174,7.
- **Malla Pt-Rh de `hno3` (PRE-03).** #208 habla de precio imposible y #206, de errores que se compensan en parte. La compensación existe, pero es débil: la fila sigue muy exagerada y no debe sumarse sin corregirla.
- **Tipos fuera del catálogo (PRE-05).** #206 dice que `salt_crystal` es el único JSON con guion simple. Es cierto, pero `ldpe` y `urea` también tienen válvulas con un tipo inexistente y costo cero.
- **`reformer_whb` (PRE-07).** #208 lo dio por supuesto declarado y #206, por hallazgo alto. Se sostiene el hallazgo: el rótulo de tren de calor no justifica un veredicto VIABLE con metano gratis.
- **Área y costo de los intercambiadores en cero (PRE-08).** 23 contra 16 m² en `cw_loop`, y 11 contra 7,9 m² en `feed_effluent`, salen de U y F distintos. Los 37 000 USD y los 0,12 M USD son Cp y CBM del mismo equipo.
- **Gravedades distintas.** Se resolvieron en cada hallazgo: consumibles, `decanter`, intercambiadores en cero, `industrial`, `letdown` y el documento del grupo 5.
