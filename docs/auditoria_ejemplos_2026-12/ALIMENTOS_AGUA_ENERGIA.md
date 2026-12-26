# Balances, fases y temperaturas en alimentos, agua, energía y sólidos

Parte de la [auditoría unida de los 66 ejemplos](README.md). Estado medido en `main` `f47d5c8`, 2026-12-25.

37 hallazgos: 8 de gravedad alta, 18 media y 11 baja. Salen de 58 hallazgos de los PR #208 y #206.
Las claves como `[F8.1-10]` están en [FUENTES.md](FUENTES.md).

## Cómo reproducir

Desde la raíz del repo, con `QT_QPA_PLATFORM=offscreen`. Cada fragmento se guarda en un archivo y se corre con `PYTHONPATH=. python archivo.py`. Si dice «con el preludio X», antes del fragmento va ese bloque.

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

### ALI-01 · Los dos evaporadores de `double_effect` reciben 2,2 veces el calor que absorben
- **Gravedad:** alta (#208 G4-01 alta; #206 G4-04 alta)
- **Estado en main:** vigente. El ejemplo ya sale en `warning`, porque hoy se marca el vapor a 25 °C y 3,013 bar; los duties son los mismos. En el commit auditado salía `ok`.
- **PR abierto:** #216 lo corrige: libera los duties, que pasan a 1629 y 717 kW, y fija la alimentación a 60 °C; los efectos quedan a 1,013 bar y a su ebullición (100,5 y 101,4 °C), el residuo desaparece y el ejemplo vuelve a `ok`. #225 cambia la cifra sin corregir: respeta los 60 °C del jugo y el residuo de EV-101 sube de 1951 a 2122 kW.
- **Ejemplos:** `double_effect`
- **Dónde:** EV-101 y EV-102, con `duty_locked`, y todas las corrientes del ejemplo.
- **Actual:** los duties están fijados en 3500 y 1700 kW, y las corrientes solo absorben 1548,5 y 774,3 kW. Entran 2877 kW que no salen por ninguna corriente: 1951 en EV-101 y 926 en EV-102. El jugo, los concentrados y los vahos quedan a 25 °C y los vahos, a 3,013 bar; el ejemplo declara 60 °C para el jugo, 95 °C para los concentrados y 100 °C para los vahos, y el solver avisa que recalculó esas temperaturas. El solver cuenta 0 errores de energía y solo anota el desfase como `[W-ENERGY-BLOCK]`, un aviso que `simulate_cli.py` no muestra.
- **Esperado:** 1616 y 722 kW (2338 en total) con las temperaturas declaradas y los duties libres. Con las corrientes a 25 °C, tal como quedan hoy, serían 1548,5 y 774,3 kW. **Fuente:** el propio solver para el primer par; para el segundo, IAPWS-IF97 (0,634 kg/s × h_fg a 25 °C) [F8.4-17].
- **Efecto / Nota:** el servicio y el área, que sale de dividir el duty entre 30 kW/m², se inflan en la misma proporción. El vapor LP baja de 55 679 + 27 044 a 25 705 + 11 491 t/año, antes del factor 0,40 de integración térmica, si se liberan los duties. Ya se conocían el desbalance de 1951 kW (tabla de goldens de `docs/A2_IF97_SOLVER.md`) y los 25 °C (tarea D3.7); lo nuevo es que los duties fijados son 2,2 veces los del balance. **Difieren:** en el calor esperado, por la temperatura que supone cada uno; ver «Contradicciones resueltas».

Reproducción de #208 G4-01, con el preludio 8.4:

```python
from iapws import IAPWS97 as W
fs,r,B,S=R('double_effect'); print(r.overall_status,len(r.energy_balance_errors))
hfg=W(T=298.15,x=1).h-W(T=298.15,x=0).h
for e,v in (('EV-101','S-vap1'),('EV-102','S-vap2')):
    print(e,'duty',B[e].duty,'dH corrientes',round(H(fs,B[e]),1),'m*hfg',round(S[v].mass_flow/31536*hfg,1))
```

Salida en `main` `f47d5c8`:

```text
warning 0
EV-101 duty 3500.0 dH corrientes 1548.5 m*hfg 1548.5
EV-102 duty 1700.0 dH corrientes 774.3 m*hfg 774.3
```

Reproducción de #206 G4-04, con el preludio 6.4:

```python
o = R(L('double_effect')); serv(o, 'EV-101', 'EV-102'); ver(o, 'S-vap1', 'S-conc1', 'S-vap2')
import flowsheet_model as fm, flowsheet_solver as fsv
print(*[w[:75] for w in fsv.solve(fm.Flowsheet.from_dict(L('double_effect'))).awareness_warnings if 'ENERGY' in w], sep='\n')
d = L('double_effect')
for b in d['blocks'].values(): b['duty_locked'] = False; b['duty'] = 0
for s in d['streams'].values(): s['temperature_locked'] = True
o = R(d); serv(o, 'EV-101', 'EV-102')
print({b['name']: round(b['duty_kW']) for b in o['blocks']})
```

Salida en `main` `f47d5c8`:

```text
EV-101 steam_LP 55679.0 tm 1113580 USD/año
EV-102 steam_LP 27044.1 tm 540882 USD/año
S-conc1 20000.0 t/año 25.0 °C 3.013 bar liquid
S-vap1 20000.0 t/año 25.0 °C 3.013 bar vapor
S-vap2 10000.0 t/año 25.0 °C 3.013 bar vapor
[W-ENERGY-BLOCK] EV-101: cierre de energía resid=-1951 kW (escala 3500, -56
[W-ENERGY-BLOCK] EV-102: cierre de energía resid=-926 kW (escala 1700, -54%
EV-101 steam_LP 25705.0 tm 514100 USD/año
EV-102 steam_LP 11491.4 tm 229829 USD/año
{'P-101': 0, 'EV-101': 1616, 'EV-102': 722}
```

### ALI-02 · El «doble efecto» no reutiliza el vapor del primer efecto
- **Gravedad:** alta (#208 G4-02 alta; #206 G4-04 alta)
- **Estado en main:** vigente
- **PR abierto:** #216 cambia la cifra sin corregir el defecto: con los duties libres, el vapor baja de 82 723 a 37 316 t/año (14 926 tras el factor) y de 2,76 a 1,24 t por t evaporada. S-vap1 sigue yendo a desecho y los dos efectos quedan a la misma presión, 1,013 bar, así que el primero todavía no puede calentar al segundo. El propio PR se lo pregunta a Karma.
- **Otros PR que cambian la salida del fragmento, sin evaluar el efecto:** #225.
- **Ejemplos:** `double_effect`
- **Dónde:** S-vap1 (de EV-101 a desecho) y EV-102.
- **Actual:** los dos efectos usan vapor vivo y los vahos se desechan. Se gastan 82 723 t/año de vapor LP para evaporar 30 000 t/año: 2,76 t de vapor por t evaporada, o 0,36 t evaporadas por t de vapor. Tras el factor 0,40 de integración quedan 33 089 t/año y 1,10 t por t.
- **Esperado:** que el vaho del primer efecto caliente al segundo, que debe trabajar a menor presión. Con los duties corregidos y ese reuso bastaría el vapor de EV-101: 25 705 t/año, es decir, 1,17 t evaporadas por t de vapor (0,86 t de vapor por t evaporada). **Fuente:** el solver para la cifra; U.S. DOE, *Improving Steam System Performance*, 2.ª ed., p. 20, para el principio. Como orden de magnitud, un solo efecto ronda 1 kg de vapor por kg evaporado [F8.4-1] y los evaporadores lácteos con recompresión térmica usan 0,33 (un efecto) y 0,25 (dos) [F8.4-2].
- **Efecto / Nota:** el consumo de 2,76 junta dos defectos, porque una parte viene de los duties inflados de ALI-01 y el resto, de no reutilizar el vaho. La tarea A8 del roadmap pide darle un lazo de vapor real a este ejemplo.

Reproducción de #208 G4-02, con el preludio 8.4:

```python
fs,r,B,S=R('double_effect'); v=[x for k,x in U('double_effect').items() if 'Steam' in k][0]
ev=S['S-vap1'].mass_flow+S['S-vap2'].mass_flow
print('vapor',v,'sin factor',round(v/.4),'kg/kg',round(v/ev,2),round(v/.4/ev,2),'S-vap1 rol',S['S-vap1'].role,'destino',S['S-vap1'].dst)
```

Salida en `main` `f47d5c8`:

```text
vapor 33089.2 sin factor 82723 kg/kg 1.1 2.76 S-vap1 rol waste destino 0
```

Fragmento de #206 G4-04 omitido aquí: está en ALI-01.

### ALI-03 · La desalinización «multiefecto» calienta los tres efectos con vapor vivo
- **Gravedad:** alta (#208 G6-06 alta; #206 G6-07 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `desal`
- **Dónde:** EV-101, EV-102 y EV-103, y S-dist1, S-dist2 y S-dist3, que van directo a TK-003.
- **Actual:** cada efecto recibe vapor LP fresco (19,3, 17,9 y 14,8 kW) y el precalentador E-101 pide 5,1 kW más. Son 909 t/año de vapor, antes del factor de integración, para 700 t/año de destilado: 0,77 t de destilado por t de vapor. Medido como calor latente del destilado entre calor aportado (GOR), da 0,91, menos de 1, como un solo efecto.
- **Esperado:** el vapor de EV-101 cede 18,5 kW al condensar y EV-102 pide 17,9; el de EV-102 cede 18,7 y EV-103 pide 14,8. Solo EV-101 y el precalentador necesitarían vapor externo: 24,5 kW, con un GOR cercano a 2,1. **Fuente:** h_fg de IAPWS-IF97 a 0,312 y 0,199 bar.
- **Efecto / Nota:** la gravedad es alta porque el ejemplo se presenta como «Desalinización MED multi-efecto» y ese es justo el comportamiento que no muestra. Ninguno de los dos informes halló una fuente abierta con el rendimiento típico de un MED de tres efectos. Los valores 0,77 y 0,91 no se contradicen: el primero divide masas y el segundo, calores.

Reproducción de #208 G6-06:

```python
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/desal.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
from iapws import IAPWS97 as W
fg=lambda p:W(P=p/10,x=1).h-W(P=p/10,x=0).h
ev=[B[n]['duty_kW'] for n in('E-101','EV-101','EV-102','EV-103')];d=[S[n] for n in('S-dist1','S-dist2','S-dist3')]
c=[s['mass_flow']/31536*fg(s['pressure_bar']) for s in d]
print(ev,c,'GOR',sum(c)/sum(ev),'GOR con reuso',sum(c)/(ev[0]+ev[1]),[u[1] for u in r['costing']['utilities_summary']])
```

Salida en `main` `f47d5c8`:

```text
[5.149119973172694, 19.30695421217195, 17.901523596302262, 14.794593239987455] [np.float64(18.495386638600685), np.float64(18.691434844017284), np.float64(15.107663472953657)] GOR 0.9150040273307476 GOR con reuso 2.138302515736938 ['steam_LP', 'steam_LP', 'steam_LP', 'steam_LP']
```

Reproducción de #206 G6-07:

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
r = R("desal"); u = r["costing"]["utilities_summary"]; print(u)
print("t destilado / t vapor:", round(700/sum(x[3] for x in u), 2))
print([(s["name"], s["phase"], s["dst"]) for s in r["streams"] if s["role"] == "product"])
print("calor retirado en algún equipo, kW:", sum(min(b["duty_kW"], 0) for b in r["blocks"]))
```

Salida en `main` `f47d5c8`:

```text
[['E-101', 'steam_LP', 'tm', 81.91370336168733, 1638.2740672337466], ['EV-101', 'steam_LP', 'tm', 307.14066255851276, 6142.813251170255], ['EV-102', 'steam_LP', 'tm', 284.7826621305584, 5695.653242611168], ['EV-103', 'steam_LP', 'tm', 235.3567072298069, 4707.134144596138]]
t destilado / t vapor: 0.77
[('S-dist1', 'vapor', 7), ('S-dist2', 'vapor', 7), ('S-dist3', 'vapor', 7)]
calor retirado en algún equipo, kW: 0.0
```

### ALI-04 · El pan sale del horno a 220 °C con 46 % de agua líquida
- **Gravedad:** alta (#208 G4-03 alta; #206 G4-02 alta)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `bread`
- **Dónde:** S-pan-cal, a la salida de H-101, y S-pan.
- **Actual:** 832,5 t/año de pan a 220 °C y 1,013 bar, con fase `liquid` y 45,6 % de agua. El estado es `ok`.
- **Esperado:** de 93 a 97 °C en la miga al salir del horno; 220 °C es la temperatura del aire del horno, no la de la masa. El agua líquida a 220 °C pide 23,2 bar, y la elevación del punto de ebullición por los solutos no cubre un factor de 23. **Fuente:** American Society of Baking [F8.4-3]; saturación con IAPWS-IF97 y CoolProp, que coinciden.
- **Efecto / Nota:** el detector de fase imposible de D3.2 no evalúa estas corrientes, porque no tiene datos de saturación para la glucosa ni el almidón. El PR #197, que ya está en `main`, no tocó este ejemplo.

Reproducción de #208 G4-03, con el preludio 8.4:

```python
from iapws import IAPWS97 as W
fs,r,B,S=R('bread'); s=S['S-pan-cal']
print(s.temperature,s.pressure_bar,s.phase,round(s.composition['water'],4),'Psat bar',round(W(T=493.15,x=0).P*10,1),r.overall_status)
```

Salida en `main` `f47d5c8`:

```text
220 1.013 liquid 0.4565 Psat bar 23.2 ok
```

Reproducción de #206 G4-02, con el preludio 6.4:

```python
ver(R(L('bread')), 'S-pan-cal', 'S-pan')
print('Psat(220 °C) =', round(PropsSI('P', 'T', 493.15, 'Q', 0, 'Water')/1e5, 1), 'bar')
d = L('bread')
for s in d['streams'].values():
    if s['name'] == 'S-pan': s['temperature'] = 30; s['temperature_locked'] = True
print('E-101 con S-pan a 30 °C:', [round(b['duty_kW'], 1) for b in R(d)['blocks'] if b['name'] == 'E-101'], 'kW')
```

Salida en `main` `f47d5c8`:

```text
S-pan-cal 832.5 t/año 220.0 °C 1.013 bar liquid
S-pan 832.5 t/año 220.0 °C 1.013 bar liquid
Psat(220 °C) = 23.2 bar
E-101 con S-pan a 30 °C: [-13.8] kW
```

### ALI-05 · El enfriador de pan no enfría
- **Gravedad:** alta (#208 G4-04 alta; #206 G4-02 alta)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `bread`
- **Dónde:** E-101, aerorrefrigerador de 80 m², y S-pan.
- **Actual:** el duty es 0 kW y el producto se vende a 220 °C. El equipo cuesta 301 626 USD (CBM).
- **Esperado:** de 32 a 43 °C en la miga al terminar el enfriamiento. **Fuente:** American Society of Baking [F8.4-3]. Con 30 °C, elegidos como ejemplo, E-101 tendría que quitar 13,8 kW desde el estado declarado hoy.
- **Efecto / Nota:** la causa es que S-pan no tiene la temperatura fijada ni E-101 un duty, así que el solver pasa la temperatura de entrada a la salida. Es la misma causa que en `leche_gloria` (ALI-06). Los 13,8 kW parten de 220 °C: al corregir ALI-04 serán bastante menos.

Reproducción de #208 G4-04, con el preludio 8.4:

```python
fs,r,B,S=R('bread'); print(B['E-101'].duty,S['S-pan-cal'].temperature,S['S-pan'].temperature)
print([round(q['CBM USD (2024)']) for q in E('bread')['costing']['equipment'] if q['Tag']=='E-101'])
```

Salida en `main` `f47d5c8`:

```text
0.0 220 220.00000000116415
[301626]
```

Fragmento de #206 G4-02 omitido aquí: está en ALI-04.

### ALI-06 · La leche evaporada se vende a 140 °C
- **Gravedad:** alta (#208 G4-05 alta; #206 G4-03 alta)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `leche_gloria`
- **Dónde:** E-106, el enfriador posterior al UHT, y S-evap.
- **Actual:** E-106 tiene duty 0 kW y cuesta 133 422 USD (CBM). S-evap, 2807,6 t/año de producto, sale a 140 °C y 4 bar.
- **Esperado:** producto enfriado. Llevarlo a 25 °C pide 36,3 kW y llevarlo a 20 °C, 37,8 kW; las dos temperaturas son referencias elegidas, no la de envasado, que no se verificó. **Fuente:** `docs/AUDITORIA_PROCESOS_INDUSTRIALES_2026-11.md`, sección «Planta láctea integrada», describe «el calentamiento a 140 °C y enfriamiento posterior», y ese enfriamiento no ocurre. Los kW salen de la entalpía del solver.
- **Efecto / Nota:** falta esa carga en el servicio de frío. Además, un producto a 140 °C herviría de golpe al pasar de 4 bar a la presión atmosférica. La causa es la de ALI-05: ni la temperatura de salida ni el duty están fijados.

Reproducción de #208 G4-05, con el preludio 8.4:

```python
fs,r,B,S=R('leche_gloria'); s=S['S-evap']; print(B['E-106'].duty,s.temperature,s.pressure_bar,s.role)
h=se.stream_enthalpy_kW(s); s.temperature=25.; print('kW hasta 25 C',round(h-se.stream_enthalpy_kW(s),1))
```

Salida en `main` `f47d5c8`:

```text
0.0 140.0000000023283 4.0 product
kW hasta 25 C 36.3
```

Reproducción de #206 G4-03, con el preludio 6.4:

```python
o = R(L('leche_gloria')); ver(o, 'S-conc-esterilizada', 'S-evap')
print('E-106:', [b['duty_kW'] for b in o['blocks'] if b['name'] == 'E-106'], 'kW')
d = L('leche_gloria')
for s in d['streams'].values():
    if s['name'] == 'S-evap': s['temperature'] = 20; s['temperature_locked'] = True
print('E-106 con S-evap a 20 °C:', [round(b['duty_kW'], 1) for b in R(d)['blocks'] if b['name'] == 'E-106'], 'kW')
```

Salida en `main` `f47d5c8`:

```text
S-evap 2807.6 t/año 140.0 °C 4.0 bar liquid
S-conc-esterilizada 2807.6 t/año 140.0 °C 4.0 bar liquid
E-106: [0.0] kW
E-106 con S-evap a 20 °C: [-37.8] kW
```

### ALI-07 · Las papas fritas llevan 60 % de aceite
- **Gravedad:** alta (#208 G4-08 alta)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `potato_chips`
- **Dónde:** S-chips y S-aceite.
- **Actual:** S-chips son 526 t/año con 60 % de aceite, 38 % de sólidos y 2 % de agua en masa. Son 316 t/año de aceite para 200 t/año de sólidos de papa.
- **Esperado:** de 36 a 40 % en papas convencionales; el rango más amplio hallado es de 35 a 50 %. Con 38 % de aceite, 2 % de agua y los mismos sólidos saldrían 333 t/año de producto con 127 t/año de aceite. **Fuente:** patentes US 4,283,425 y US 4,537,786 [F8.4-4] y balance a mano.
- **Efecto / Nota:** el ingreso depende directamente de la masa de producto. El aceite es, además, el 72 % del costo de la materia prima, según #206. La auditoría #206 vio lo mismo y lo dejó sin confirmar (NC-01, «posible alta»), porque no pudo abrir las patentes que le mostró el buscador, que hablaban de 30 a 42 %. La #208 las leyó en el extracto del buscador, no en el documento completo.

Reproducción de #208 G4-08, con el preludio 8.4:

```python
fs,r,B,S=R('potato_chips'); c=S['S-chips'].composition; print(c,S['S-chips'].mass_flow)
p=200/(1-.38-.02); print('producto con 38 % aceite',round(p,1),'aceite',round(.38*p,1))
```

Salida en `main` `f47d5c8`:

```text
{'potato_solids': 0.38, 'vegetable_oil': 0.6, 'water': 0.02} 526
producto con 38 % aceite 333.3 aceite 126.7
```

### ALI-08 · Vapores y CO₂ entran a tanques sin salida, y esos tanques pesan en el costo
- **Gravedad:** alta (#208 G4-09 media; #206 G4-06 alta). Se toma la mayor, porque un tanque que no puede funcionar es el 76 % del ISBL de `potato_chips` y entre 26 y 34 % en los otros tres.
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `pineapple`, `potato_chips`, `bread`, `beer`
- **Dónde:** TK-V1 y TK-V2 (`pineapple`), TK-VAP (`potato_chips`), TK-V (`bread`) y TK-102 (`beer`).
- **Actual:** cada tanque recibe una corriente continua y no tiene ninguna salida. En `beer` el CO₂ figura como producto vendido, pero termina en el tanque.

  | Ejemplo | Tanque | Entra (t/año) | Se llena en | Calor sin retirar (kW) | % del ISBL | Entra → sale del ejemplo (t/año) |
  |---|---|---|---|---|---|---|
  | `pineapple` | TK-V1 | 344 | 0,9 h | 27,8 | 26 (los dos) | 1000 → 343 |
  | `pineapple` | TK-V2 | 313 | 0,3 h | 24,9 | | |
  | `potato_chips` | TK-VAP | 790 | 0,5 h | 68,4 | 76 | 1316 → 526 |
  | `bread` | TK-V | 167,5 | 2,3 h | 12,0 | 33 | 1000 → 832,5 |
  | `beer` | TK-102 | 69,6 | 20,7 h | 0,5 | 34 | 1000 → 930,4 |

- **Esperado:** en estado estacionario, lo que entra debe salir. Hace falta un venteo, un condensador o una recuperación, como la corriente S-vap-1-a-condensacion de `leche_gloria`, y no un tanque de 90 a 100 m³ para 70 a 790 t/año de gas. **Fuente:** balance de masa global y densidad con IAPWS-IF97 y CoolProp.
- **Efecto / Nota:** `gate_physical_examples.py` no lo ve, porque solo compara masas en bloques que tienen entradas y salidas. En los tiempos de llenado, el vapor de `pineapple`, que está bajo su saturación (ALI-10), se tomó con la densidad del vapor saturado a su temperatura, y el de `bread`, como vapor de agua puro. El TK-003 de `desal` tiene el mismo defecto (ALI-09).

Reproducción de #208 G4-09, con el preludio 8.4:

```python
from iapws import IAPWS97 as W
for k in ('pineapple','potato_chips','bread','beer'):
    fs,r,B,S=R(k); L=list(fs.streams.values()); e=E(k)
    ent=sum(s.mass_flow for s in L if s.src not in fs.blocks); sal=sum(s.mass_flow for s in L if s.dst not in fs.blocks)
    c=[b for b in B.values() if not any(s.src==b.id for s in L)]
    cost=sum(q['CBM USD (2024)'] for q in e['costing']['equipment'] if q['Tag'] in [b.name for b in c])
    print(k,'entra',ent,'sale',sal,[(b.name,round(H(fs,b),1)) for b in c],'% ISBL',round(100*cost/e['summary']['ISBL']))
print('h para llenar TK-VAP',round(100/(790e3/8760*W(T=453.15,P=.1013).v),2))
```

Salida en `main` `f47d5c8`:

```text
pineapple entra 1000 sale 343 [('TK-V1', -27.8), ('TK-V2', -24.9)] % ISBL 26
potato_chips entra 1316 sale 526 [('TK-VAP', -68.4)] % ISBL 76
bread entra 1000 sale 832.5 [('TK-V', -12.0)] % ISBL 33
beer entra 1000 sale 930.4 [('TK-102', -0.5)] % ISBL 34
h para llenar TK-VAP 0.54
```

Reproducción de #206 G4-06, con el preludio 6.4:

```python
casos = {'bread': ['TK-V'], 'beer': ['TK-102'], 'potato_chips': ['TK-VAP'], 'pineapple': ['TK-V1', 'TK-V2']}
for k, tks in casos.items():
    d = L(k); o = R(d); eq = o['costing']['equipment']
    for i, b in d['blocks'].items():
        if b['name'] in tks:
            ent = [s for s in o['streams'] if s['dst'] == int(i)]; sal = [s for s in o['streams'] if s['src'] == int(i)]
            f = 'CO2' if k == 'beer' else 'Water'; T = ent[0]['temperature_C'] + 273.15
            ps = PropsSI('P', 'T', T, 'Q', 1, 'Water')*0.999 if f == 'Water' else 1e9
            rho = PropsSI('D', 'T', T, 'P', min(101325, ps), f)
            print(k, b['name'], 'entran', ent[0]['mass_flow'], 't/año; salidas', len(sal), '; se llena en',
                  round(b['S']*rho/(ent[0]['mass_flow']*1000/8760), 1), 'h')
    print('   % del ISBL:', round(100*sum(e['CBM USD (2024)'] for e in eq if e['Tag'] in tks)/o['costing']['isbl_usd'], 1))
```

Salida en `main` `f47d5c8`:

```text
bread TK-V entran 167.5 t/año; salidas 0 ; se llena en 2.3 h
   % del ISBL: 33.2
beer TK-102 entran 69.6 t/año; salidas 0 ; se llena en 20.7 h
   % del ISBL: 34.3
potato_chips TK-VAP entran 790.0 t/año; salidas 0 ; se llena en 0.5 h
   % del ISBL: 75.7
pineapple TK-V1 entran 344.0 t/año; salidas 0 ; se llena en 0.9 h
pineapple TK-V2 entran 313.0 t/año; salidas 0 ; se llena en 0.3 h
   % del ISBL: 25.6
```

### ALI-09 · El destilado de `desal` nunca se condensa y se acumula en un tanque
- **Gravedad:** media (#208 G6-13 media; #206 G6-07 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `desal`
- **Dónde:** TK-003, S-dist1, S-dist2 y S-dist3.
- **Actual:** entran 700 t/año de vapor a entre 0,12 y 0,31 bar y no sale nada; el duty es 0 y ningún equipo del ejemplo retira calor. Se vende como agua, a 2 USD/t, lo que el modelo deja como vapor al vacío.
- **Esperado:** una corriente líquida de 700 t/año y el calor latente retirado en algún equipo. Con el arreglo de hoy, sin reuso entre efectos, serían los 52 kW de los tres vapores; si cada vapor calentara al efecto siguiente (ALI-03), el condensador final solo tendría que retirar los 15,1 kW del vapor de EV-103. **Fuente:** balance de masa del bloque y h_fg de IAPWS-IF97.
- **Efecto / Nota:** las dos cargas de condensación no se contradicen: responden a dos diseños distintos.

Reproducción de #208 G6-13:

```python
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/desal.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
i=B['TK-003']['id'];print('entra',sum(s['mass_flow'] for s in r['streams'] if s['dst']==i),'sale',sum(s['mass_flow'] for s in r['streams'] if s['src']==i),'duty',B['TK-003']['duty_kW'],[s['phase'] for s in r['streams'] if s['dst']==i])
from iapws import IAPWS97 as W
print(200/31536*(W(P=.0123,x=1).h-W(P=.0123,x=0).h))
```

Salida en `main` `f47d5c8`:

```text
entra 700.0 sale 0 duty 0.0 ['vapor', 'vapor', 'vapor']
15.107663472953657
```

Fragmento de #206 G6-07 omitido aquí: está en ALI-03.

### ALI-10 · En `pineapple` el vapor sale más caliente que su líquido y por debajo de su saturación
- **Gravedad:** media (#208 G4-23 media; #206 G4-18 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `pineapple`
- **Dónde:** EV-101 (S-vap1 y S-2) y EV-102 (S-vap2 y S-concentrado).
- **Actual:** el vapor sale a 85 °C con líquido a 70 °C, y a 60 °C con líquido a 55 °C, todo a 1,013 bar. El estado es `ok`, sin avisos.
- **Esperado:** vapor y líquido a la misma temperatura en cada evaporador. A 1,013 bar el agua hierve a 100 °C; para hervir a 70 y 55 °C hacen falta 0,312 y 0,158 bar absolutos (agua pura), y el ejemplo no declara vacío. **Fuente:** IAPWS-IF97 y CoolProp, que coinciden, y equilibrio térmico entre fases.
- **Efecto / Nota:** la presión imposible ya estaba en `docs/A2_IF97_SOLVER.md`, como decisión pendiente de Karma; la diferencia de temperatura entre vapor y líquido es nueva. El PR #197 ya entró a `main` y no cambió este ejemplo.

Reproducción de #208 G4-23, con el preludio 8.4:

```python
from iapws import IAPWS97 as W
fs,r,B,S=R('pineapple')
for v,l in (('S-vap1','S-2'),('S-vap2','S-concentrado')): print(v,S[v].temperature,S[v].pressure_bar,'liquido',S[l].temperature,'Psat bar',round(W(T=S[l].temperature+273.15,x=0).P*10,3))
```

Salida en `main` `f47d5c8`:

```text
S-vap1 85 1.013 liquido 70 Psat bar 0.312
S-vap2 60 1.013 liquido 55 Psat bar 0.158
```

Reproducción de #206 G4-18, con el preludio 6.4:

```python
ver(R(L('pineapple')), 'S-2', 'S-vap1', 'S-concentrado', 'S-vap2')
print([round(PropsSI('P', 'T', T + 273.15, 'Q', 0, 'Water')/1e5, 3) for T in (70, 55)], 'bar')
```

Salida en `main` `f47d5c8`:

```text
S-2 656.0 t/año 70.0 °C 1.013 bar liquid
S-vap1 344.0 t/año 85.0 °C 1.013 bar vapor
S-concentrado 343.0 t/año 55.0 °C 1.013 bar liquid
S-vap2 313.0 t/año 60.0 °C 1.013 bar vapor
[0.312, 0.158] bar
```

### ALI-11 · En `desal` la salmuera sale más fría y a más presión que su vapor
- **Gravedad:** media (#208 G6-12 media; #206 G6-08 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `desal`
- **Dónde:** EV-101 (S-dist1 y S-mid1), EV-102 (S-dist2 y S-mid2) y EV-103 (S-dist3 y S-brine).
- **Actual:** EV-101 entrega vapor a 70 °C y 0,312 bar y salmuera a 65 °C; EV-102, vapor a 60 °C y 0,199 bar y salmuera a 55 °C. En EV-103 ambas salen a 50 °C. Las tres salmueras están a 1,013 bar: la presión del líquido sube desde 0,12–0,31 bar sin que haya una bomba.
- **Esperado:** vapor y salmuera del mismo efecto a la misma presión, y la salmuera a no menos de la saturación, 70,0 °C a 0,312 bar y 59,95 °C a 0,199 bar, más la elevación ebulloscópica. A 65 °C, el agua pura solo alcanza 0,250 bar. **Fuente:** IAPWS-IF97 y CoolProp, que coinciden.
- **Efecto / Nota:** el detector de fase de D3 no lo marca, porque cada corriente aislada es posible.

Reproducción de #208 G6-12:

```python
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/desal.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
from iapws import IAPWS97 as W
for v,l in(('S-dist1','S-mid1'),('S-dist2','S-mid2'),('S-dist3','S-brine')):
    print(v,S[v]['temperature_C'],S[v]['pressure_bar'],'Tsat',W(P=S[v]['pressure_bar']/10,x=0).T-273.15,'|',l,S[l]['temperature_C'],S[l]['pressure_bar'])
```

Salida en `main` `f47d5c8`:

```text
S-dist1 70.0 0.312 Tsat 69.99952890955205 | S-mid1 65.0 1.013
S-dist2 60.0 0.199 Tsat 59.95033614961278 | S-mid2 55.0 1.013
S-dist3 50.0 0.123 Tsat 49.91620136727204 | S-brine 50.0 1.013
```

Reproducción de #206 G6-08:

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
from CoolProp.CoolProp import PropsSI
r = {s["name"]: s for s in R("desal")["streams"]}
for v, l in (("S-dist1", "S-mid1"), ("S-dist2", "S-mid2"), ("S-dist3", "S-brine")):
    p = r[v]["pressure_bar"]
    print(v, r[v]["temperature_C"], "°C,", p, "bar, Tsat", round(PropsSI("T", "P", p*1e5, "Q", 0, "Water")-273.15, 2), "|", l, r[l]["temperature_C"], "°C, Psat", round(PropsSI("P", "T", r[l]["temperature_C"]+273.15, "Q", 0, "Water")/1e5, 3))
```

Salida en `main` `f47d5c8`:

```text
S-dist1 70.0 °C, 0.312 bar, Tsat 70.0 | S-mid1 65.0 °C, Psat 0.25
S-dist2 60.0 °C, 0.199 bar, Tsat 59.95 | S-mid2 55.0 °C, Psat 0.158
S-dist3 50.0 °C, 0.123 bar, Tsat 49.92 | S-brine 50.0 °C, Psat 0.124
```

### ALI-12 · `desal` recupera el 70 % del agua de mar, el doble de la referencia
- **Gravedad:** media (#206 G6-09 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `desal`
- **Dónde:** S-dist1, S-dist2 y S-dist3 contra la alimentación, y S-brine.
- **Actual:** 700 t de destilado por 1000 t de agua de mar. La salmuera sale con 11,7 % de sal.
- **Esperado:** de 33 a 37,5 % de recuperación en un MED. Con 35 g/kg en la alimentación, la salmuera quedaría entre 5,2 y 5,6 %. **Fuente:** U.S. DOE, *Bandwidth Study… U.S. Seawater Desalination Systems* (2017), p. 45.
- **Efecto / Nota:** la cifra del DOE corresponde a una alimentación de 45 000 ppm, más salada que la del ejemplo; con 35 000 ppm cabe algo más, pero ese documento no lo cuantifica. La auditoría #208 anotó la misma salmuera de 11,7 % a 50 °C como sospechosa de incrustar sulfato de calcio, sin confirmarla por falta de un límite con fuente.

Reproducción de #206 G6-09:

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
r = R("desal")
w = sum(s["mass_flow"] for s in r["streams"] if s["role"] == "product")
b = next(s for s in r["streams"] if s["name"] == "S-brine")
print("recuperación:", w/1000, "| sal en salmuera:", round(b["composition"]["sodium_chloride"], 4))
print("salmuera a 33 y 37,5 %:", round(0.035/(1-0.33), 4), round(0.035/(1-0.375), 4))
```

Salida en `main` `f47d5c8`:

```text
recuperación: 0.7 | sal en salmuera: 0.117
salmuera a 33 y 37,5 %: 0.0522 0.056
```

### ALI-13 · Los vahos de `leche_gloria` salen al vacío sin condensador, y evaporar cuesta once veces la referencia
- **Gravedad:** media (#206 G4-14 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `leche_gloria`
- **Dónde:** S-vap-1-a-condensacion y S-vap-2-a-condensacion; EV-101 y EV-102.
- **Actual:** 5240 t/año de vapor a 0,157 y 0,123 bar salen como desecho, sin condensador, bomba de vacío ni agua de enfriamiento. Los dos evaporadores usan vapor vivo: 4568 kJ por kg de concentrado (1964 Btu/lb).
- **Esperado:** un condensador de unos 395 kW, sin el cual no hay vacío. En energía, 172 Btu/lb de producto para concentrar leche evaporada y en polvo en plantas típicas. **Fuente:** CoolProp para la condensación; U.S. DOE, *Bandwidth Study… Food and Beverage Manufacturing* (2017), tabla A1-1, p. 41 (p. 57 del PDF), fila «Concentration», para la energía. Es una comparación de orden de magnitud, porque la referencia mezcla leche evaporada y en polvo.
- **Efecto / Nota:** la auditoría de noviembre y el PR #196, que ya está en `main`, declaran que el vapor no se integra entre efectos; el condensador que falta y la comparación con el DOE son nuevos. Las presiones sí son coherentes: 0,157 y 0,123 bar son la saturación a 55 y 50 °C.

Reproducción de #206 G4-14, con el preludio 6.4:

```python
o = R(L('leche_gloria')); q = {b['name']: b['duty_kW'] for b in o['blocks']}; m = {s['name']: s['mass_flow'] for s in o['streams']}
lat = lambda T: (PropsSI('H', 'T', T+273.15, 'Q', 1, 'Water') - PropsSI('H', 'T', T+273.15, 'Q', 0, 'Water'))/1e3
print('condensación:', round((m['S-vap-1-a-condensacion']*lat(55) + m['S-vap-2-a-condensacion']*lat(50))*1e3/31536000), 'kW')
e = (q['EV-101'] + q['EV-102'])*31536000/(m['S-evap']*1000); print(round(e), 'kJ/kg =', round(e/2.326), 'Btu/lb')
```

Salida en `main` `f47d5c8`:

```text
condensación: 395 kW
4568 kJ/kg = 1964 Btu/lb
```

### ALI-14 · La freidora declara dos veces el calor de evaporación y su duty no cierra
- **Gravedad:** media (#208 G4-12 media; #206 G4-19 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `potato_chips`
- **Dónde:** FR-101, campos `heat_of_reaction` y `duty`.
- **Actual:** `heat_of_reaction` vale +1354 kJ/kg (56,5 kW sobre 1316 t/año) sin que haya ninguna reacción, y el duty está fijado en 76 kW. Las corrientes absorben 70,5 kW. El solver sí usa ese campo en el cierre del bloque y avisa un residuo de +51 kW (+67 %), pero el estado sigue en `ok`.
- **Esperado:** `heat_of_reaction` = 0 y un duty calculado de 70,5 kW, porque la entalpía de S-vapor-agua ya incluye la vaporización. Si el calor de reacción se sumara al duty harían falta 127 kW. Con el campo en 0 y el duty fijo queda un residuo de −5,5 kW, bajo el umbral de aviso de 10 kW. **Fuente:** balance de entalpía del bloque hecho desde las corrientes.
- **Efecto / Nota:** el servicio se cobra sobre los 76 kW fijados, un 8 % más de lo que piden las corrientes. **Difieren:** #208 titula que nadie usa el calor de reacción; ver «Contradicciones resueltas».

Reproducción de #208 G4-12, con el preludio 8.4:

```python
fs,r,B,S=R('potato_chips'); b=B['FR-101']; m=sum(s.mass_flow for s in fs.streams.values() if s.dst==b.id)/31536
print('duty',b.duty,'dH',round(H(fs,b),2),'HOR kW',round(m*b.heat_of_reaction,1),r.overall_status)
```

Salida en `main` `f47d5c8`:

```text
duty 76.0 dH 70.52 HOR kW 56.5 ok
```

Reproducción de #206 G4-19, con el preludio 6.4:

```python
d = L('potato_chips')
import flowsheet_model as fm, flowsheet_solver as fsv
def avisos(d):
    fs = fm.Flowsheet.from_dict(d); return [w[:75] for w in fsv.solve(fs).awareness_warnings]
print(avisos(d)); print(round(1354*1316e3/31536000, 1), 'kW')
for b in d['blocks'].values(): b['heat_of_reaction'] = 0.0
print(avisos(d))
```

Salida en `main` `f47d5c8`:

```text
['[W-ENERGY-BLOCK] FR-101: cierre de energía resid=+51 kW (escala 76, +67%) —']
56.5 kW
[]
```

### ALI-15 · Todo el CO₂ de la fermentación viaja disuelto en el líquido a 1 atm
- **Gravedad:** media (#208 G4-14 media)
- **Estado en main:** vigente
- **PR abierto:** #226 y #223, mismo tema, no cambian el caso: #226 calcula como gas la entalpía de un componente disuelto por encima de su temperatura crítica, y #223 aplica la ley de Henry solo en los flashes; las dos corrientes siguen declaradas líquidas.
- **Ejemplos:** `beer`, `bread`
- **Dónde:** S-fermented y S-leudada.
- **Actual:** fase `liquid`, con 69,6 g de CO₂ por kg en `beer` (22 °C) y 23,2 g/kg en `bread` (32 °C), a 1,013 bar.
- **Esperado:** dos fases. Con 1,013 bar de CO₂ se disuelven 1,65 g/kg a 22 °C y 1,26 g/kg a 32 °C: hay unas 42 y 18 veces más. En la masa del pan el gas queda atrapado, pero no disuelto. **Fuente:** ley de Henry del NIST WebBook, k_H = 0,034 mol/(kg·bar) y 2400 K [F8.4-5]. Es para agua pura.
- **Efecto / Nota:** la fase la declara el ejemplo, y ninguna de las dos corrientes pasa por un flash que la corrija.

Reproducción de #208 G4-14, con el preludio 8.4:

```python
import math
for k,n in (('beer','S-fermented'),('bread','S-leudada')):
    fs,r,B,S=R(k); s=S[n]; x=s.composition['co2']*1000
    lim=.034*math.exp(2400*(1/(s.temperature+273.15)-1/298.15))*s.pressure_bar*44.01
    print(k,s.phase,s.temperature,s.pressure_bar,'g CO2/kg',round(x,1),'limite',round(lim,2),'veces',round(x/lim),r.overall_status)
```

Salida en `main` `f47d5c8`:

```text
beer liquid 22 1.013 g CO2/kg 69.6 limite 1.65 veces 42 ok
bread liquid 32 1.013 g CO2/kg 23.2 limite 1.26 veces 18 ok
```

### ALI-16 · El pan lleva más agua que la permitida
- **Gravedad:** media (#208 G4-19 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `bread`
- **Dónde:** S-pan.
- **Actual:** 45,6 % de agua y 54,4 % de sólidos.
- **Esperado:** al menos 62 % de sólidos, es decir, 38 % de agua como máximo, según la norma de EE. UU. Sobran 103 t/año de agua. **Fuente:** 21 CFR 136.110 [F8.4-7], leída en extracto.
- **Efecto / Nota:** esa agua se vende como pan, así que infla el ingreso de un ejemplo que hoy sale viable. La auditoría #206 dejó la misma sospecha sin confirmar (NC-02), porque no pudo abrir la norma.

Reproducción de #208 G4-19, con el preludio 8.4:

```python
fs,r,B,S=R('bread'); s=S['S-pan']; w=s.composition['water']; sol=(1-w)*s.mass_flow; print(round(100*w,2),'t/a de agua sobrantes',round(s.mass_flow-sol/.62,1))
```

Salida en `main` `f47d5c8`:

```text
45.65 t/a de agua sobrantes 102.7
```

### ALI-17 · El caldo de penicilina está de 8 a 10 veces más diluido que el industrial
- **Gravedad:** media (#208 G4-21 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `penicillin`
- **Dónde:** S-caldo-fermentado.
- **Actual:** 5 g de penicilina por kg de caldo (0,5 % en masa), que dan 4,64 t/año de producto.
- **Esperado:** de 40 a 50 g/L en una cosecha industrial. Con ese título, el mismo caldo daría de 8 a 10 veces más producto. **Fuente:** revisión en *Applied Microbiology and Biotechnology*, 2003 [F8.4-9], leída en extracto.
- **Efecto / Nota:** el documento del grupo dice que es «escala de demostración», pero no menciona el título. La auditoría #206 tenía la misma sospecha sin fuente (NC-04), junto con el precio de 50 000 USD/t, que ninguna de las dos pudo juzgar.

Reproducción de #208 G4-21, con el preludio 8.4:

```python
fs,r,B,S=R('penicillin'); print(S['S-caldo-fermentado'].composition['penicillin']*1000,'g/kg',round(S['S-pen'].mass_flow,2),'t/a')
```

Salida en `main` `f47d5c8`:

```text
5.0 g/kg 4.64 t/a
```

### ALI-18 · La cerveza sale con cerca de 9,8 % de alcohol en volumen
- **Gravedad:** media (#206 G4-09 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `beer`
- **Dónde:** S-cerveza y S-vino, a la salida de R-101, con conversión de 0,95 sobre un mosto de 15 % de glucosa.
- **Actual:** 7,83 % de etanol en masa, unos 9,8 % en volumen, con la densidad etanol-agua de CoolProp a 20 °C y sin contar el 0,8 % de glucosa residual.
- **Esperado:** 4 % en volumen como valor típico de cerveza; el mismo estudio da 12 % para el vino. **Fuente:** U.S. DOE, *Bandwidth Study… Food and Beverage Manufacturing* (2017), p. 58 (p. 74 del PDF).
- **Efecto / Nota:** en un mosto real una parte del extracto no fermenta, y aquí todo es glucosa que se fermenta al 95 %. Hay cervezas fuertes de ese grado, por eso la gravedad es media: el ejemplo no dice que lo sea. El rendimiento de etanol por gramo de azúcar es otro defecto y se trata en ALI-34. La auditoría #208 dejó la atenuación sin confirmar por falta de fuente.

Reproducción de #206 G4-09, con el preludio 6.4:

```python
o = R(L('beer')); w = [s for s in o['streams'] if s['name'] == 'S-cerveza'][0]['composition']['ethanol']
rho = PropsSI('D', 'T', 293.15, 'P', 101325, f'INCOMP::MEA[{w}]')
print(round(100*w, 2), '% en masa;', round(100*w*rho/PropsSI('D', 'T', 293.15, 'P', 101325, 'Ethanol'), 1), '% vol.')
```

Salida en `main` `f47d5c8`:

```text
7.83 % en masa; 9.8 % vol.
```

### ALI-19 · La torre de `cooling` no evapora agua
- **Gravedad:** media (#208 G5-14 media; #206 G4-11 media)
- **Estado en main:** vigente
- **PR abierto:** #232, mismo tema, no cambia el caso: deja de cobrarle a la torre su propia agua de enfriamiento, pero sigue sin evaporación ni reposición.
- **Ejemplos:** `cooling`
- **Dónde:** CT-101 y S-cold.
- **Actual:** entran 900 000 t/año a 45 °C y salen 900 000 t/año a 28 °C, sin aire, evaporación, purga ni reposición. S-cold sale de una torre abierta a 3,513 bar.
- **Esperado:** hasta unas 26 500 t/año evaporadas (2,9 % del caudal), si los 2025 kW salen todos como calor latente. Es el límite superior, porque el aire también se lleva calor sensible: la regla de la BEE da 23 400 t/año. A eso se suma la purga. La descarga debe estar a presión atmosférica. **Fuente:** balance con CoolProp; BEE India [F8.5-6]; U.S. DOE FEMP, *Best Management Practice #10*, para reposición = evaporación + purga + arrastre.
- **Efecto / Nota:** `cw_loop` ya modela aire húmedo, purga y reposición, y `cw_natural`, aire húmedo y purga; este ejemplo no lo aprovecha. Los dos informes dan 26 548 y 26 490 t/año porque toman el calor latente a 40 y a 36,5 °C. Aparte, la torre paga su propia agua de enfriamiento, 304 166 USD/año antes del factor de integración: ya era conocido y se trata con los cobros.

Reproducción de #208 G5-14:

```python
import examples_registry as er, flowsheet_solver as fsv
from CoolProp.CoolProp import PropsSI as P
fs = er.load_example("cooling"); fsv.solve(fs); S = {s.name: s for s in fs.streams.values()}
b = [b for b in fs.blocks.values() if b.name == "CT-101"][0]
L = (P("H","T",313.15,"Q",1,"Water") - P("H","T",313.15,"Q",0,"Water"))/1e3
print(S["S-warm"].mass_flow, S["S-cold"].mass_flow, "P fria", S["S-cold"].pressure_bar)
print("evaporacion", round(-b.duty/L*31536), "t/ano; BEE", round(0.00085*1.8*900000*17), "t/ano")
```

Salida en `main` `f47d5c8`:

```text
900000 900000 P fria 3.513
evaporacion 26548 t/ano; BEE 23409 t/ano
```

Reproducción de #206 G4-11, con el preludio 6.4:

```python
ver(R(L('cooling')), 'S-warm-p', 'S-cold')
h = lambda T, q: PropsSI('H', 'T', T + 273.15, 'Q', q, 'Water')
print(round(900000*(h(45, 0) - h(28, 0))/(h(36.5, 1) - h(36.5, 0))), 't/año evaporadas como máximo')
```

Salida en `main` `f47d5c8`:

```text
S-warm-p 900000.0 t/año 45.0 °C 3.513 bar liquid
S-cold 900000.0 t/año 28.0 °C 3.513 bar liquid
26490 t/año evaporadas como máximo
```

### ALI-20 · La torre de `cw_natural` pierde agua y no recibe reposición
- **Gravedad:** media (#206 G5-12 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `cw_natural`
- **Dónde:** CT-301, S-retorno-p, S-fria y S-purga.
- **Actual:** entran 5 600 000 t/año de retorno y salen 5 406 559 t/año de agua fría. Se pierden 126 241 t/año por evaporación y 67 200 por purga, y ninguna corriente las repone. La única agua que entra de fuera al sistema son 900 t/año de agua de servicio, después de la torre.
- **Esperado:** una reposición igual a evaporación más purga más arrastre: 193 441 t/año como mínimo, el 3,5 % de la circulación. `cw_loop` sí la tiene. **Fuente:** balance de agua y U.S. DOE FEMP, *Best Management Practice #10: Cooling Tower Management*.
- **Efecto / Nota:** la red recibe menos agua de la que devuelve. Además, todas las corrientes tienen precio 0 y se compran 426 596 t/año de agua de enfriamiento externa (1 066 490 antes del factor 0,40 de integración) en una planta cuya función es producirla, así que el NPV de −18,4 M USD no significa nada. `docs/AUDITORIA_PROCESOS_INDUSTRIALES_2026-11.md` da 5 406 658 t/año de agua fría y declara los servicios externos, pero no señala el faltante. El original remite a un fragmento de otro hallazgo, así que aquí va uno propio.

```python
import json, simulate_engine as se
r = se.simulate(json.load(open("data/examples/cw_natural.json")), run_economics=True); S = {s["name"]: s for s in r["streams"]}
i, o, p, a, h = (S[n] for n in ("S-retorno-p", "S-fria", "S-purga", "S-natural-air", "S-humid-air"))
print("retorno", i["mass_flow"], "fria", round(o["mass_flow"]), "falta", round(i["mass_flow"] - o["mass_flow"]), "purga", p["mass_flow"],
      "evaporacion", round(h["mass_flow"]*h["composition"]["water"] - a["mass_flow"]*a["composition"]["water"]))
print("agua que entra de fuera", S["S-service-water"]["mass_flow"], "| agua de enfriamiento comprada", round(sum(u["flowrate"] for u in r["costing"]["utilities"] if "ooling" in u["name"])), "t/a | NPV", round(r["economics"]["NPV_usd"]))
```

```text
retorno 5600000.0 fria 5406559 falta 193441 purga 67200.0 evaporacion 126241
agua que entra de fuera 900.0 | agua de enfriamiento comprada 426596 t/a | NPV -18375790
```

### ALI-21 · El separador isotermo de `cement` cede 7,7 kW que el calcinador paga
- **Gravedad:** media (#208 G6-16 media; #206 G6-18 baja). Se toma la mayor, porque infla en 11,5 % el combustible del calcinador.
- **Estado en main:** vigente
- **PR abierto:** #226 lo corrige: en las corrientes bifásicas pasa los no condensables enteros al vapor, y quedan 0 kW en V-101 y 59,73 kW en R-101.
- **Ejemplos:** `cement`
- **Dónde:** V-101, R-101 y S-calciner-out.
- **Actual:** V-101 tiene un duty de −7,75 kW aunque todo entra y sale a 900 °C con la misma composición global. R-101 pide 67,48 kW, que incluyen ese exceso. El exceso se paga como combustible y el enfriamiento de V-101 no se acredita.
- **Esperado:** 0 kW en V-101 y 59,73 kW en R-101 (−11,5 %). El total de FH-101, R-101 y V-101 no cambia: 83,04 kW, contra 83,01 kW del balance de Hess hecho a mano. **Fuente:** primera ley, porque es una separación isoterma sin cambio de fase ni reacción; Shomate del CO₂ en NIST [F8.6-4].
- **Efecto / Nota:** la causa, que #206 dejó como probable, queda confirmada con el cálculo de #208. S-calciner-out se evalúa como mezcla bifásica con 43 % de vapor repartido por igual entre todas las especies, y así el CO₂, que es gas puro, se calcula en parte como líquido: 1209,9 kJ/kg, contra 965,5 kJ/kg con los sólidos y el CO₂ gas por separado. El balance de Hess usa 1781 kJ/kg para la reacción, el valor del ejemplo; las entalpías de formación de `chemicals` dan 1791. De 25 a 900 °C, el CaO toma 795,8 kJ/kg y el CO₂, 976,3.

Reproducción de #208 G6-16:

```python
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/cement.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
from stream_enthalpy import specific_enthalpy_kJ_kg as h
m=1000/31536;s=S['S-calciner-out'];a=h(s['composition'],900,'two_phase',.43);z=S['S-lime-hot'];b=h(z['composition'],900,'liquid')*z['mass_flow']/1000+h({'co2':1.0},900,'gas')*S['S-CO2-emit']['mass_flow']/1000
print(B['R-101']['duty_kW'],B['V-101']['duty_kW'],(b-a)*m,B['R-101']['duty_kW']+B['V-101']['duty_kW'])
print('total',sum(B[n]['duty_kW'] for n in('FH-101','R-101','V-101')),'Hess',m*(.98*1781+.02*735+.98*(.56029*795.8+.43971*976.3)))
```

Salida en `main` `f47d5c8`:

```text
67.48252416919196 -7.749401902100445 -7.749419171436065 59.73312226709152
total 83.03981937515849 Hess 83.00812727993403
```

Reproducción de #206 G6-18:

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
r = R("cement")
print([(b["name"], round(b["duty_kW"], 2)) for b in r["blocks"] if b["name"] in ("R-101", "V-101")])
S = {s["name"]: s for s in r["streams"]}
for n in ("S-calciner-out", "S-lime-hot", "S-CO2-emit"): print(n, S[n]["temperature_C"], S[n]["phase"], round(S[n]["mass_flow"], 2), {c: round(x*S[n]["mass_flow"], 2) for c, x in S[n]["composition"].items()})
```

Salida en `main` `f47d5c8`:

```text
[('R-101', 67.48), ('V-101', -7.75)]
S-calciner-out 900.0 two_phase 1000.0 {'limestone': 20.0, 'quicklime': 549.09, 'co2': 430.91}
S-lime-hot 900.0 liquid 569.09 {'limestone': 20.0, 'quicklime': 549.09}
S-CO2-emit 900.0 gas 430.91 {'co2': 430.91}
```

### ALI-22 · Fundir el vidrio pide 1,8 veces el calor teórico
- **Gravedad:** media (#208 G6-17 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `glass`
- **Dónde:** F-GLASS, horno de fusión, con `heat_of_reaction` = 2200 kJ/kg.
- **Actual:** 124,9 kW para 880 t/año, es decir, 4476 kJ de calor útil por kg de vidrio. Como el repo aplica además un rendimiento de 0,85, el combustible sale a 5266 kJ/kg.
- **Esperado:** 2,16 MMBtu/ton, que son 2512 kJ/kg, como mínimo termodinámico de fusión y refinado de vidrio plano. Otra fuente da de 2400 a 2450 kJ/kg para flotado sin casco. El consumo típico real, 6,19 MMBtu/ton o 7199 kJ/kg, incluye las pérdidas del horno. **Fuente:** U.S. DOE, *Bandwidth Study… U.S. Glass Manufacturing* (2017), tabla A1-1, p. 36 (p. 52 del PDF) [F8.6-5]; Deng y otros [F8.6-6], leído en extracto.
- **Efecto / Nota:** los 2200 kJ/kg de carga se suman a la entalpía sensible hasta 1500 °C; por su magnitud, es probable que ya la incluyan. El ejemplo declara ese valor como «parámetro empírico no validado»: es un supuesto declarado, y lo nuevo es su magnitud.

Reproducción de #208 G6-17:

```python
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/glass.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
q=B['F-GLASS horno de fusión']['duty_kW'];m=S['S-melt']['mass_flow'];k=q*31536/m;tm=2.16*1055.056/.90718474;print(k,k/.85,'kJ/kg; teorico',tm,'veces',k/tm)
```

Salida en `main` `f47d5c8`:

```text
4475.82210543551 5265.673065218247 kJ/kg; teorico 2512.080350910665 veces 1.7817193243094158
```

### ALI-23 · La mezcla de `glass` no da un vidrio sodocálcico típico
- **Gravedad:** media (#208 G6-18 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `glass`
- **Dónde:** S-silica, S-soda y S-lime.
- **Actual:** 720, 140 y 140 t/año de SiO₂, Na₂CO₃ y CaCO₃ dan un vidrio con 81,8 % de SiO₂, 9,3 % de Na₂O y 8,9 % de CaO.
- **Esperado:** de 66 a 75 % de SiO₂, de 10 a 20 % de Na₂O y de 5 a 15 % de CaO. Sobra sílice y falta sosa. **Fuente:** estequiometría a mano; rango básico en la patente US7435696B2 [F8.6-7], leído en extracto.
- **Efecto / Nota:** el ejemplo se llama «Vidrio sodocálcico (horno de fusión)».

Reproducción de #208 G6-18:

```python
s=720;n=140*61.979/105.988;c=140*56.077/100.087;t=s+n+c
print(t,[round(100*x/t,1) for x in(s,n,c)])
```

Salida en `main` `f47d5c8`:

```text
880.3078823009066 [81.8, 9.3, 8.9]
```

### ALI-24 · Un aerorrefrigerador de `glass` genera vapor de media presión
- **Gravedad:** media (#208 G6-19 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `glass`
- **Dónde:** E-101.
- **Actual:** es de tipo `air cooler` con `heat_source = bfw_to_steam_MP`. Enfría el vidrio de 1500 a 200 °C y acredita 568,5 t/año de vapor (14 213 USD/año), con el costo de un aerorrefrigerador (CBM de 0,33 M USD).
- **Esperado:** un servicio coherente con el equipo: aire y sin crédito, o un equipo de recuperación con agua de caldera. **Fuente:** contradicción interna entre el tipo de equipo y el servicio.
- **Efecto / Nota:** el crédito y el costo del equipo no pueden ser ciertos a la vez.

Reproducción de #208 G6-19:

```python
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/glass.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
print(Q['E-101']['Type'],Q['E-101']['Heat source'],[u for u in r['costing']['utilities_summary'] if u[0]=='E-101'])
```

Salida en `main` `f47d5c8`:

```text
Heat exch. — air cooler bfw_to_steam_MP [['E-101', 'bfw_to_steam_MP', 'tm', 568.5354875895442, -14213.387189738605]]
```

### ALI-25 · La caldera pirotubular tiene fases, presión y calor incompatibles
- **Gravedad:** media (#208 G6-22 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `boiler_ft`
- **Dónde:** S-bfw, S-steam y B-101.
- **Actual:** S-steam se declara vapor a 155,3 °C y 10,013 bar, cuando a esa presión satura a 179,9 °C. S-bfw se declara líquida a 105 °C y 1,013 bar, donde el agua hierve a 100,0 °C. El duty está fijado en 6000 kW. El ejemplo sale en `warning` por las dos fases.
- **Esperado:** 179,9 °C a esa presión, o 5,48 bar a 155,3 °C, y 6668 kW para vaporizar 90 000 t/año. **Fuente:** IAPWS-IF97.
- **Efecto / Nota:** el duty fijado queda 10 % por debajo del que piden las corrientes. Ya era conocido (D3 y A2) y espera una decisión de Karma. Los PR #194 y #197 ya están en `main` y no lo cambian: el primero solo corrigió qué servicio paga la caldera.

Reproducción de #208 G6-22:

```python
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/boiler_ft.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
from iapws import IAPWS97 as W
print([(s['name'],s['temperature_C'],s['pressure_bar'],s['phase']) for s in r['streams']]);print(W(P=1.0013,x=0).T-273.15,W(T=428.45,x=0).P*10,90000/31536*(W(P=1.0013,x=1).h-W(T=378.15,P=1.0013).h))
```

Salida en `main` `f47d5c8`:

```text
[('S-bfw', 105.0, 1.013, 'liquid'), ('S-bfw-p', 105.0, 10.013, 'liquid'), ('S-steam', 155.3, 10.013, 'vapor')]
179.94209549642278 5.476904697957955 6667.536051879925
```

### ALI-26 · `air_sep` cobra menos electricidad que el mínimo teórico para licuar sus productos
- **Gravedad:** media (#206 G6-14 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `air_sep`
- **Dónde:** K-101, E-102 y CB-101; S-N2-liquido y S-O2-liquido.
- **Actual:** 80 kWh por t de producto, solo de K-101 (79 969 kWh/año para 995 t/año), para vender N₂ y O₂ líquidos. Los 14,2 kW que retiran E-102 y CB-101 no tienen ningún costo asociado.
- **Esperado:** más de unos 207 kWh/t, el mínimo reversible para llevar N₂ y O₂ puros de 25 °C y 1 atm a los estados líquidos del ejemplo (215,5 y 178,2 kWh/t). Con el trabajo mínimo de separar el aire son 219 kWh/t. Un valor real de referencia es de 700 a 800 kWh/ton para oxígeno líquido entregado. **Fuente:** segunda ley con CoolProp; U.S. DOE, *Energy and Environmental Profile of the U.S. Glass Industry* (2002), p. 58.
- **Efecto / Nota:** lo cobrado es el 39 % del mínimo teórico, así que la economía del ejemplo no debe leerse. La auditoría de noviembre y #208 lo tratan como supuesto declarado, porque la refrigeración criogénica está fuera de alcance; aquí se conserva como hallazgo por su magnitud. **Difieren:** #208 da 68 y 219 kWh/t donde #206 da 80 y 207. Los cuatro números son correctos y miden cosas distintas; ver «Contradicciones resueltas».

Reproducción de #206 G6-14:

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
from CoolProp.CoolProp import PropsSI as P
r = R("air_sep"); T0 = 298.15; W = 0
for f, n, T in (("Nitrogen", "S-N2-liquido", 75.0), ("Oxygen", "S-O2-liquido", 87.0)):
    m = next(s["mass_flow"] for s in r["streams"] if s["name"] == n)
    q = lambda x: P(x, "T", T0, "P", 101325, f) - P(x, "T", T, "P", 1.3e5, f)
    w = (T0*q("S") - q("H"))/3.6e6*1000; W += w*m
    print(n, "mínimo kWh/t:", round(w, 1))
e = r["costing"]["utilities_summary"][0][3]
print("mínimo kWh/año:", round(W), "| cobrado kWh/año:", round(e), "| fracción:", round(e/W, 2))
```

Salida en `main` `f47d5c8`:

```text
S-N2-liquido mínimo kWh/t: 215.5
S-O2-liquido mínimo kWh/t: 178.2
mínimo kWh/año: 205741 | cobrado kWh/año: 79969 | fracción: 0.39
```

Comprobación propia de las cuatro cifras:

```python
import json, math, simulate_engine as se
from CoolProp.CoolProp import PropsSI as P
r = se.simulate(json.load(open("data/examples/air_sep.json")), run_economics=True); T0 = 298.15; W = 0; n = []
for f, a, T in (("Nitrogen", "S-N2-liquido", 75.0), ("Oxygen", "S-O2-liquido", 87.0)):
    m = next(s["mass_flow"] for s in r["streams"] if s["name"] == a); q = lambda x: P(x, "T", T0, "P", 101325, f) - P(x, "T", T, "P", 1.3e5, f)
    W += m*(T0*q("S") - q("H"))/3600; n.append(m/P("M", f))
N = sum(n); sep = -8.314462*T0*sum(x/N*math.log(x/N) for x in n)*N/3.6e6; k = next(b["duty_kW"] for b in r["blocks"] if b["name"] == "K-101")*8760
e = r["costing"]["utilities_summary"][0][3]
print("kWh por t de producto: licuar", round(W/995, 1), "+ separar", round(sep/995*1000, 1), "=", round(W/995 + sep/995*1000, 1), "| eje", round(k/995, 1), "| cobrado", round(e/995, 1))
```

```text
kWh por t de producto: licuar 206.8 + separar 12.3 = 219.1 | eje 68.3 | cobrado 80.4
```

### ALI-27 · Veintidós bombas compradas que no bombean
- **Gravedad:** baja (#208 G4-15 media; #208 G1-27 baja; #208 G2-21 baja; #208 G6-29 baja; #206 G1-17 baja; #206 G2-16 baja). Cinco de los seis originales la dan baja, y el consumo que falta es mínimo: 0,013 kW al eje para 1000 t/año a 3 bar.
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `distillation`, `ethanol`, `biodiesel`, `cdu`, `dist_eth_az`, `rxn_flash_col`, `pasteurizer`, `pineapple`, `potato_chips`, `beer`, `penicillin`, `leche_gloria`, `water_treat`, `desal`, `industrial`, `quimpac`, `sulfuric`, `chloralkali_hcl`, `soap`
- **Dónde:** P-101 en todos, salvo `leche_gloria`, `quimpac` y `chloralkali_hcl`, donde es P-102; en `ethanol`, `biodiesel` y `soap` son P-101 y P-102.
- **Actual:** la presión es la misma a la entrada y a la salida, y el duty es 0. En los ejemplos auditados el tamaño está fijado a mano: 5 kW en `dist_eth_az`, 8 en `distillation`, 10 en la mayoría, 15 en P-102 de `ethanol`, `rxn_flash_col` y `leche_gloria`, y 50 en `cdu`. En `desal` y `water_treat` cada bomba cuesta 25 722 USD (CBM). En `cdu` el crudo pasa por la bomba, el precalentador y el horno a 1,013 bar constantes.
- **Esperado:** un ΔP que cubra al menos la caída de presión del circuito, con su potencia, o quitar el equipo. En `parallel` y `pfr` sí hay ΔP y la potencia cuadra con ṁ·ΔP/(ρ·η). **Fuente:** contradicción interna y W = V·ΔP/η.
- **Efecto / Nota:** estas bombas no suman nada a la electricidad; en `water_treat` y `desal` se declara aparte, a mano. Los originales citan 16 bombas de 14 ejemplos; el barrido propio de los 66 añade otras 6 en `industrial`, `quimpac`, `sulfuric`, `chloralkali_hcl` y `soap`.

Reproducción de #208 G1-27, con el preludio 8.1:

```python
for k, L in (('distillation', ['P-101']), ('ethanol', ['P-101', 'P-102']), ('biodiesel', ['P-101', 'P-102']), ('cdu', ['P-101'])):
    r, S, B, U = sim(k); print(k, [(b, B[b]['S'], B[b]['duty_kW']) for b in L], 'P max bar', max(s['pressure_bar'] for s in S.values()))
```

Salida en `main` `f47d5c8`:

```text
distillation [('P-101', 8.0, 0.0)] P max bar 1.013
ethanol [('P-101', 10.0, 0.0), ('P-102', 15.0, 0.0)] P max bar 1.013
biodiesel [('P-101', 10.0, 0.0), ('P-102', 10.0, 0.0)] P max bar 1.013
cdu [('P-101', 50.0, 0.0)] P max bar 1.013
```

Reproducción de #208 G2-21, con el preludio 8.2:

```python
import CoolProp.CoolProp as CP
fs, B, s = L("hydraulic"); m = s["S-feed"].mass_flow/T_A; h = lambda T, p: CP.PropsSI("H","T",T+273.15,"P",p*1e5,"Water")
print("hydraulic P-101 duty", B["P-101"].duty, "kW | calentar", s["S-feed"].temperature, "->", s["S-pumped"].temperature, "C pide", m*(h(26,4.8)-h(25,1.013))/1e3, "kW | T coherente", CP.PropsSI("T","H",h(25,1.013)+B["P-101"].duty*1e3/m,"P",4.8e5,"Water")-273.15)
for k in ("dist_eth_az", "rxn_flash_col"): 
    fs, B, s = L(k); b = B["P-101"]; i = [x for x in s.values() if x.dst == b.id][0]; o = [x for x in s.values() if x.src == b.id][0]
    print(k, "P-101: S", b.S, "kW, duty", b.duty, ", P", i.pressure_bar, "->", o.pressure_bar, ", T", i.temperature, "->", o.temperature)
```

Salida en `main` `f47d5c8`:

```text
hydraulic P-101 duty 0.08058912075519346 kW | calentar 25.0 -> 26 C pide 0.7183314595070021 kW | T coherente 25.037715935368112
dist_eth_az P-101: S 5.0 kW, duty 0.0 , P 1.013 -> 1.013 , T 30 -> 32
rxn_flash_col P-101: S 15.0 kW, duty 0.0 , P 1.013 -> 1.013 , T 30 -> 30
```

Reproducción de #208 G4-15, con el preludio 8.4:

```python
for k in ('pasteurizer','pineapple','potato_chips','beer','penicillin','leche_gloria'):
    fs,r,B,S=R(k); b=B['P-102' if k=='leche_gloria' else 'P-101']; print(k,b.name,'dP',b.delta_p_bar,'duty',b.duty,'S',b.S,b.S_locked)
print('kW a 3 bar',round(1000/31536/1000*3e5/.75/1000,4))
```

Salida en `main` `f47d5c8`:

```text
pasteurizer P-101 dP 0.0 duty 0.0 S 10.0 True
pineapple P-101 dP 0.0 duty 0.0 S 10.0 True
potato_chips P-101 dP 0.0 duty 0.0 S 10.0 True
beer P-101 dP 0.0 duty 0.0 S 10.0 True
penicillin P-101 dP 0.0 duty 0.0 S 10.0 True
leche_gloria P-102 dP 0.0 duty 0.0 S 15.0 True
kW a 3 bar 0.0127
```

Reproducción de #208 G6-29:

```python
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/desal.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
for k,a,b in(('desal','S-seawater','S-seawater-b'),('water_treat','S-cruda','S-cruda-b')):
    r=se.simulate(json.load(open(f'data/examples/{k}.json')),run_economics=True);S={s['name']:s for s in r['streams']};p=[x for x in r['blocks'] if x['name']=='P-101'][0]
    print(k,S[a]['pressure_bar'],S[b]['pressure_bar'],p['duty_kW'],p['S'],[e['CBM USD (2024)'] for e in r['costing']['equipment'] if e['Tag']=='P-101'])
```

Salida en `main` `f47d5c8`:

```text
desal 1.013 1.013 0.0 10.0 [25721.89544202223]
water_treat 1.013 1.013 0.0 10.0 [25721.89544202223]
```

Reproducción de #206 G2-16:

```python
import json, flowsheet_model as fm, flowsheet_solver as fsv
def run(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
from stream_enthalpy import stream_enthalpy_kW as H
for k, a, z in (("dist_eth_az", "S-caldo", "S-pumped"), ("hydraulic", "S-feed", "S-pumped")):
    fs, B, S = run(k); print(k, S[a].temperature, "->", S[z].temperature, "C, dP", round(S[z].pressure_bar-S[a].pressure_bar, 2), "bar, dH", round(H(S[z])-H(S[a]), 2), "kW, duty", round(B["P-101"].duty, 3))
fs, B, S = run("rxn_flash_col"); print("rxn_flash_col P-101 S", B["P-101"].S, "duty", B["P-101"].duty)
```

Salida en `main` `f47d5c8`:

```text
dist_eth_az 30 -> 32 C, dP 0.0 bar, dH 2.52 kW, duty 0.0
hydraulic 25.0 -> 26 C, dP 3.79 bar, dH 0.66 kW, duty 0.081
rxn_flash_col P-101 S 15.0 duty 0.0
```

Fragmento de #206 G1-17 omitido: repite el de #208 G1-27.

Barrido propio de todas las bombas, que sirve también para ALI-28:

```python
import json, flowsheet_model as fm, flowsheet_solver as fsv
from stream_enthalpy import stream_enthalpy_kW as H
M = json.load(open("data/examples/manifest.json")); M = M.get("examples") or M["ejemplos"]
sin, calor = [], []
for k in (m["clave"] for m in M):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs); S = list(fs.streams.values())
    for b in fs.blocks.values():
        i = [s for s in S if s.dst == b.id]; o = [s for s in S if s.src == b.id]
        if "Pump" not in b.eq_type or not i or not o: continue
        dh = sum(map(H, o)) - sum(map(H, i))
        if abs(o[0].pressure_bar - i[0].pressure_bar) < 1e-6: sin.append(f"{k} {b.name}")
        if dh - b.duty > 0.02: calor.append((k, b.name, i[0].temperature, o[0].temperature, "dH", round(dh, 3), "duty", round(b.duty, 3)))
print(len(sin), "bombas en", len({x.split()[0] for x in sin}), "ejemplos:", "; ".join(sin)); print(*calor, sep="\n")
```

```text
22 bombas en 19 ejemplos: distillation P-101; ethanol P-101; ethanol P-102; biodiesel P-101; biodiesel P-102; cdu P-101; dist_eth_az P-101; rxn_flash_col P-101; industrial P-101; quimpac P-102; pasteurizer P-101; pineapple P-101; potato_chips P-101; beer P-101; penicillin P-101; leche_gloria P-102; sulfuric P-101; chloralkali_hcl P-102; soap P-101; soap P-102; water_treat P-101; desal P-101
('dist_eth_az', 'P-101', 30, 32, 'dH', 2.521, 'duty', 0.0)
('hydraulic', 'P-101', 25.0, 26, 'dH', 0.663, 'duty', 0.081)
('gas_sweet', 'P-101', 25.0, 42.0, 'dH', 527.857, 'duty', 467.379)
('penicillin', 'P-101', 24.0, 25, 'dH', 0.126, 'duty', 0.0)
('rankine', 'P-101', 25.0, 30, 'dH', 0.066, 'duty', 0.025)
('nuclear', 'P-101', 25.0, 30, 'dH', 0.066, 'duty', 0.025)
```

### ALI-28 · Bombas que calientan el líquido más de lo que permite su trabajo
- **Gravedad:** baja (#208 G2-21 baja; #208 G4-27 baja; #208 G6-30 baja; #206 G2-16 baja; #206 G6-19 baja)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `hydraulic`, `dist_eth_az`, `penicillin`, `rankine`, `nuclear`, `gas_sweet`
- **Dónde:** P-101 y su corriente de salida (S-pumped, S-medio-b o S-HP).
- **Actual:** la temperatura de salida está fijada a mano y el líquido gana calor que la bomba no aporta. El solver no lo marca.

  | Ejemplo | T entra → sale (°C) | ΔP (bar) | Calor que gana (kW) | Duty de la bomba (kW) |
  |---|---|---|---|---|
  | `dist_eth_az` | 30 → 32 | 0 | 2,52 | 0 |
  | `hydraulic` | 25 → 26 | 3,79 | 0,66 (0,72 con el término de presión) | 0,081 |
  | `penicillin` | 24 → 25 | 0 | 0,126 | 0 |
  | `rankine` y `nuclear` | 25 → 30 | 58,99 | 0,066 (0,083 con el término de presión) | 0,025 |

- **Esperado:** sin ΔP, la temperatura no cambia: 30 °C en `dist_eth_az` y 24 °C en `penicillin`. Con ΔP, la salida adiabática es de +0,04 °C en `hydraulic` y de unos 25,6 °C en `rankine` y `nuclear`. **Fuente:** primera ley con CoolProp y con IAPWS-IF97, que coinciden en 25,59 °C.
- **Efecto / Nota:** en `penicillin`, el intercambiador E-101, de 60 m², solo retira con refrigerante esos 0,126 kW; sin el defecto su duty sería 0. En `rankine` y `nuclear` el agua sube 26,3 kJ/kg y la bomba aporta 7,9, un faltante de 0,058 kW que equivale a 2,3 veces la bomba y a entre 0,6 y 0,7 % del calor del generador de vapor. El barrido de ALI-27 muestra además `gas_sweet`, que ninguno de los dos informes cita aquí: P-101 pasa de 25 a 42 °C y el líquido gana 527,9 kW con un duty de 467,4. **Difieren:** en la subida correcta de `hydraulic`; ver «Contradicciones resueltas».

Reproducción de #208 G4-27, con el preludio 8.4:

```python
fs,r,B,S=R('penicillin'); print(S['S-caldo-fermentado'].temperature,S['S-medio-b'].temperature,S['S-est'].temperature,B['P-101'].duty,round(H(fs,B['P-101']),4),round([b for n,b in B.items() if n.startswith('E-101')][0].duty,4))
```

Salida en `main` `f47d5c8`:

```text
24.0 25 24 0.0 0.1262 -0.1262
```

Reproducción de #208 G6-30:

```python
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/nuclear.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
from iapws import IAPWS97 as W
m=100/31536;a=W(T=298.15,P=.1013);print(m*(W(T=303.15,P=6).h-a.h),B['P-101']['duty_kW'],W(P=6,h=a.h+B['P-101']['duty_kW']/m).T-273.15)
d=json.load(open('data/examples/nuclear.json'))['blocks'];print([b['delta_p_bar'] for b in(d.values() if isinstance(d,dict) else d) if b['name']=='TUR-101'],S['S-exp']['pressure_bar']-S['S-steam']['pressure_bar'])
```

Salida en `main` `f47d5c8`:

```text
0.0833125943285933 0.025105415716855543 25.592400437283402
[-69.9] -59.9
```

Reproducción de #206 G6-19:

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
from CoolProp.CoolProp import PropsSI as P
w = next(b["duty_kW"] for b in R("rankine")["blocks"] if b["name"] == "P-101")/(100e3/31536e3)
h1 = P("H", "T", 298.15, "P", 1.013e5, "Water"); h2 = P("H", "T", 303.15, "P", 60e5, "Water")
print("Δh corrientes kJ/kg:", round((h2-h1)/1e3, 1), "| bomba kJ/kg:", round(w, 1), "| T coherente °C:", round(P("T", "H", h1+w*1e3, "P", 60e5, "Water")-273.15, 2))
```

Salida en `main` `f47d5c8`:

```text
Δh corrientes kJ/kg: 26.3 | bomba kJ/kg: 7.9 | T coherente °C: 25.59
```

Fragmentos de #208 G2-21 y #206 G2-16 omitidos aquí: están en ALI-27.

### ALI-29 · La turbina de `nuclear` declara una caída mayor que su presión de entrada
- **Gravedad:** baja (#208 G6-30 baja; #206 G6-17 baja)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `nuclear`
- **Dónde:** TUR-101, campo `delta_p_bar`.
- **Actual:** declara −69,9 bar con la entrada a 60 bar, lo que daría −9,9 bar absolutos. No se nota porque S-exp está fijada en 0,1 bar.
- **Esperado:** −59,9 bar, la caída real entre S-steam y S-exp y el valor que usa `rankine`. **Fuente:** contradicción interna.
- **Efecto / Nota:** `docs/ANALISIS_GRUPO6` anota el −69,9 sin señalar el error.

Reproducción de #206 G6-17:

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
b = next(x for x in R("nuclear")["costing"]["equipment"] if x["Tag"] == "TUR-101")
s = {x["name"]: x["pressure_bar"] for x in R("nuclear")["streams"]}
print("ΔP:", b["ΔP [bar]"], "| entrada:", s["S-steam"], "| salida:", s["S-exp"], "| entrada+ΔP:", round(s["S-steam"] + b["ΔP [bar]"], 1))
```

Salida en `main` `f47d5c8`:

```text
ΔP: -69.9 | entrada: 60.0 | salida: 0.1 | entrada+ΔP: -9.9
```

Fragmento de #208 G6-30 omitido aquí: está en ALI-28.

### ALI-30 · Productos y materias sólidas declarados como líquido
- **Gravedad:** baja (#208 G3-18 baja; #208 G5-23 baja; #208 G6-31 baja; #206 G4-22 baja; #206 G6-20 baja)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `sugar`, `soap`, `cement`, `glass`, `bread`, `potato_chips`
- **Dónde:** S-azucar, S-az-humedo y S-masa (`sugar`); S-soap (`soap`); S-caliza, S-1, S-lime-hot y S-quicklime (`cement`); S-batch y S-glass (`glass`); S-pan y S-pan-cal (`bread`); S-papa-cruda y S-chips (`potato_chips`).
- **Actual:** todas tienen `phase="liquid"`.
  - `sugar`: S-azucar es 98 % sacarosa y 0,5 % agua a 45 °C.
  - `soap`: S-soap es oleato de sodio puro a 80 °C, aunque la reacción de R-101 lo declara sólido (`phase: s`).
  - `cement`: la caliza entra a 25 °C y la cal viva sale a 60 °C, con las intermedias a 900 °C.
  - `glass`: tres sólidos a 25 °C se mezclan sin calor y S-batch sale «líquida», también a 25 °C; el vidrio terminado sigue líquido a 200 °C.
  - `bread` y `potato_chips`: el pan, la papa cruda y las papas fritas con 2 % de agua.
- **Esperado:** `solid`, como ya usan S-silica, S-soda y S-lime en `glass` y S-manteq en `leche_gloria`. Con 0,5 % de agua no se puede disolver 98 % de sacarosa. El oleato de sodio funde a 232–235 °C [F8.5-9]; un jabón fluido a 80 °C tendría que llevar agua, y aquí toda el agua sale con la glicerina. S-masa es una mezcla de cristales y miel, no un líquido. **Fuente:** contradicción interna, salvo el punto de fusión del oleato.
- **Efecto / Nota:** en `cement` y `glass` no cambia el balance térmico de hoy, porque el repo usa el mismo Cp; sí cambia lo que ve el usuario y cualquier cálculo hidráulico. En `sugar` afecta la hidráulica y la entalpía de cristalización, que no se modela.

Reproducción de #208 G5-23:

```python
import examples_registry as er, flowsheet_solver as fsv
fs = er.load_example("soap"); fsv.solve(fs)
s = [s for s in fs.streams.values() if s.name == "S-soap"][0]; print(s.phase, s.temperature, s.composition)
print([(q["formula"], q["phase"]) for b in fs.blocks.values() for x in (b.custom_reactions or []) for q in x["stoich"]])
```

Salida en `main` `f47d5c8`:

```text
liquid 80 {'sodium_oleate': 1.0}
[('C57H104O6', 'l'), ('NaOH', 'aq'), ('C18H33NaO2', 's'), ('C3H8O3', 'l')]
```

Reproducción de #208 G6-31:

```python
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/glass.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
print([(n,S[n]['temperature_C'],S[n]['phase']) for n in('S-silica','S-batch','S-glass')]);r=se.simulate(json.load(open('data/examples/cement.json')));print([(s['name'],s['temperature_C'],s['phase']) for s in r['streams']])
```

Salida en `main` `f47d5c8`:

```text
[('S-silica', 25.0, 'solid'), ('S-batch', 25.0, 'liquid'), ('S-glass', 200.0, 'liquid')]
[('S-caliza', 25.0, 'liquid'), ('S-1', 900.0, 'liquid'), ('S-lime-hot', 900.0, 'liquid'), ('S-CO2-emit', 900.0, 'gas'), ('S-quicklime', 60.0, 'liquid'), ('S-lime-cooling', 200.0, ''), ('S-calciner-out', 900.0, 'two_phase')]
```

Reproducción de #206 G4-22, con el preludio 6.4:

```python
ver(R(L('bread')), 'S-pan'); ver(R(L('potato_chips')), 'S-papa-cruda', 'S-chips'); ver(R(L('leche_gloria')), 'S-manteq')
```

Salida en `main` `f47d5c8`:

```text
S-pan 832.5 t/año 220.0 °C 1.013 bar liquid
S-papa-cruda 1000.0 t/año 20.0 °C 1.013 bar liquid
S-chips 526.0 t/año 170.0 °C 1.013 bar liquid
S-manteq 401.4 t/año 14.0 °C 1.013 bar solid
```

Fragmento de #206 G6-20 omitido: repite el de #208 G6-31. El de `sugar` está en ALI-31, porque #208 G3-18 no trae uno propio.

### ALI-31 · El azúcar y la melaza salen de la planta a 0,25 bar absolutos
- **Gravedad:** baja (#208 G3-19 baja)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `sugar`
- **Dónde:** S-azucar, S-melaza, FL-101 y DR-101.
- **Actual:** los dos productos cruzan el límite de planta en vacío. FL-101 y DR-101 declaran 1,0 bar con corrientes de 0,25 bar.
- **Esperado:** productos a presión atmosférica, con la bomba o la pierna barométrica que falta a la salida del tacho. **Fuente:** contradicción interna; `talara` sí modela las bombas de su columna de vacío.
- **Efecto / Nota:** la presión del tacho se propaga sin cambio hasta los productos, incluida S-az-humedo.

Reproducción de #208 G3-19, con el preludio 8.3:

```python
fs, s, b = L("sugar"); print([(n, s[n].phase, s[n].temperature, s[n].pressure_bar, s[n].composition["water"]) for n in ("S-masa", "S-az-humedo", "S-azucar", "S-melaza")], b["FL-101"].P_op_bar, b["DR-101"].P_op_bar)
```

Salida en `main` `f47d5c8`:

```text
[('S-masa', 'liquid', 65.0, 0.25, 0.09132212630622456), ('S-az-humedo', 'liquid', 60, 0.25, 0.01566233766233773), ('S-azucar', 'liquid', 45, 0.25, 0.005), ('S-melaza', 'liquid', 60, 0.25, 0.27300494143336973)] 1.0 1.0
```

### ALI-32 · El homogeneizador no calienta la leche
- **Gravedad:** baja (#208 G4-25 baja)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `leche_gloria`
- **Dónde:** P-101 y VLV-HOM; S-homog y S-homog-out.
- **Actual:** la presión baja de 180 a 3 bar y la leche sigue a 72,0 °C.
- **Esperado:** +4,4 °C, a razón de 1 °C por cada 4 MPa. **Fuente:** Tetra Pak, *Dairy Processing Handbook*, cap. 7.3 [F8.4-11], leído en extracto.
- **Efecto / Nota:** la causa es conocida: la entalpía del líquido no tiene término de presión (tarea A2.3).

Reproducción de #208 G4-25, con el preludio 8.4:

```python
fs,r,B,S=R('leche_gloria'); a,b=S['S-homog'],S['S-homog-out']; print(a.temperature,a.pressure_bar,b.temperature,b.pressure_bar,'esperado +',round((a.pressure_bar-b.pressure_bar)/40,1))
```

Salida en `main` `f47d5c8`:

```text
72 180.0 72.00000000128057 3.0 esperado + 4.4
```

### ALI-33 · La mantequilla lleva más agua que la que admite el Codex
- **Gravedad:** baja (#208 G4-26 baja)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `leche_gloria`
- **Dónde:** S-manteq.
- **Actual:** 16,37 % de agua, con 82,0 % de grasa.
- **Esperado:** 16 % como máximo. **Fuente:** CXS 279-1971, sección de composición [F8.4-12], leída en extracto.
- **Efecto / Nota:** la auditoría #206 dejó la misma sospecha sin confirmar (NC-07), porque no abrió la norma.

Reproducción de #208 G4-26, con el preludio 8.4:

```python
fs,r,B,S=R('leche_gloria'); print({k:round(100*v,2) for k,v in S['S-manteq'].composition.items()})
```

Salida en `main` `f47d5c8`:

```text
{'lactose': 0.88, 'milk_ash': 0.13, 'milk_fat': 82.0, 'milk_protein': 0.62, 'water': 16.37}
```

### ALI-34 · La cerveza rinde el máximo teórico de etanol, sin crecimiento de levadura
- **Gravedad:** baja (#208 G4-30 baja)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `beer`
- **Dónde:** R-101.
- **Actual:** 0,511 g de etanol por g de azúcar, el máximo estequiométrico. La cerveza queda en 7,8 % en masa.
- **Esperado:** 0,484 g/g según Balling (2,0665 g de extracto por g de etanol); la misma fuente da 0,46 g/g como valor más realista. **Fuente:** *Brewers Journal*, septiembre-octubre de 2017 [F8.4-13], leído en extracto.
- **Efecto / Nota:** corregir solo el rendimiento baja el alcohol cerca de un 5 %; no alcanza para explicar los 9,8 % en volumen de ALI-18, que vienen del mosto y de la conversión.

Reproducción de #208 G4-30, con el preludio 8.4:

```python
fs,r,B,S=R('beer'); g=.15*1000-S['S-fermented'].composition['glucose']*1000; e=S['S-fermented'].composition['ethanol']*1000
print('g/g',round(e/g,4),'Balling',round(1/2.0665,4),'% masa cerveza',round(100*S['S-cerveza'].composition['ethanol'],2))
```

Salida en `main` `f47d5c8`:

```text
g/g 0.5114 Balling 0.4839 % masa cerveza 7.83
```

### ALI-35 · El concentrado de piña queda por debajo del grado comercial
- **Gravedad:** baja (#208 G4-31 baja)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `pineapple`
- **Dónde:** S-concentrado.
- **Actual:** 35 % de sólidos, vendido a 900 USD/t.
- **Esperado:** de 60 a 61 °Brix, y también 65. **Fuente:** CBI, guía de exportación de jugo de piña a Europa [F8.4-14], leída en extracto.
- **Efecto / Nota:** lo confirmado es la diferencia con el producto comercial; un concentrado intermedio es posible si el ejemplo lo declara. La auditoría #206 dejó la misma sospecha sin fuente (NC-09).

Reproducción de #208 G4-31, con el preludio 8.4:

```python
fs,r,B,S=R('pineapple'); print(S['S-concentrado'].composition,S['S-concentrado'].price_usd_per_tm)
```

Salida en `main` `f47d5c8`:

```text
{'pineapple_solids': 0.35, 'water': 0.65} 900.0
```

### ALI-36 · La salmuera de `salt_crystal` hierve 3 °C más caliente de lo posible
- **Gravedad:** baja (#208 G5-25 baja)
- **Estado en main:** vigente
- **PR abierto:** #228, mismo tema, no cambia el caso: corrige el nombre de los equipos del ejemplo, que hoy cuestan 0, y la temperatura sigue en 111,85 °C.
- **Ejemplos:** `salt_crystal`
- **Dónde:** EV-101 y S-concentrate.
- **Actual:** con 28 % de NaCl, hierve a 111,85 °C y 1,013 bar.
- **Esperado:** no más de 108,7 °C, el máximo de una salmuera en equilibrio a 1 atm, con 28,4 % de sal. **Fuente:** Smith College, sistema hielo-halita [F8.5-10], leído en extracto; el texto dice «KCl», probable errata.
- **Efecto / Nota:** la nota del ejemplo declara la temperatura como aproximación.

Reproducción de #208 G5-25:

```python
import examples_registry as er, flowsheet_solver as fsv
fs = er.load_example("salt_crystal"); fsv.solve(fs)
print([(s.name, round(s.temperature, 2), s.pressure_bar, s.composition) for s in fs.streams.values() if s.name == "S-concentrate"])
```

Salida en `main` `f47d5c8`:

```text
[('S-concentrate', 111.85, 1.013, {'sodium_chloride': 0.28, 'water': 0.72})]
```

### ALI-37 · El Cp de la caliza es constante y se queda corto
- **Gravedad:** baja (#208 G6-25 baja)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `cement`
- **Dónde:** FH-101.
- **Actual:** 0,84 kJ/(kg·K) fijo, que da 735 kJ/kg de 25 a 900 °C y 23,3 kW.
- **Esperado:** 1,11 kJ/(kg·K) de media de 25 a 759 °C, dentro del rango del dato: 816 kJ/kg contra 617 del modelo (+32 %). Extrapolado a 900 °C son 1008 kJ/kg y 32 kW. **Fuente:** correlación de Perry (método PERRY151 de la biblioteca `thermo`, de 273 a 1033 K).
- **Efecto / Nota:** cambia el reparto entre FH-101 y R-101; el total por Hess casi no se mueve, porque la conversión es del 98 %. La tarea D3.3 corrigió el CaO, no el CaCO₃.

Reproducción de #208 G6-25:

```python
from thermo import HeatCapacitySolid;from scipy.integrate import quad
from stream_enthalpy import specific_enthalpy_kJ_kg as h
c=HeatCapacitySolid(CASRN='471-34-1');g=lambda T:c.calculate(T,'PERRY151')/100.087
for t in(759,900):
    q=quad(g,298.15,t+273.15)[0];print(t,h({'limestone':1.0},t,'solid'),q,q*1000/31536)
```

Salida en `main` `f47d5c8`:

```text
759 616.56 815.8555545963392 25.870609925048804
900 735.0 1007.6356914798637 31.951918172243268
```

## Contradicciones resueltas

- **Calor correcto de `double_effect` (ALI-01).** #208 espera 1548,5 y 774,3 kW, y #206, 1616 y 722 kW. Los dos cálculos son correctos y suponen temperaturas distintas: el primero toma las corrientes a 25 °C, como quedan hoy; el segundo fija las que el ejemplo declara (60, 95 y 100 °C). Se sostiene el de #206 como valor esperado, porque los 25 °C son parte del defecto. El PR #216 da 1629 y 717 kW porque usa la ebullición calculada del concentrado (100,5 y 101,4 °C) en lugar de 95 y 100 °C.
- **Estado de `double_effect` (ALI-01).** Los dos informes lo vieron `ok`; hoy sale `warning` por las fases de S-vap1 y S-vap2. El desbalance de energía sigue sin contarse como error.
- **Uso del calor de reacción de la freidora (ALI-14).** #208 dice que nadie lo usa y #206, que abre el balance en +51 kW. Se sostiene #206: `flowsheet_solver.py` lo resta en la comprobación de cierre, y 70,5 + 56,5 − 76 = 51 kW. Lo cierto de #208 es que no entra en el duty, porque está fijado, ni cambia el estado del ejemplo.
- **Subida de temperatura en la bomba de `hydraulic` (ALI-28).** #208 da +0,04 °C y #206, cerca de +0,1 °C. Se sostiene #208. Al recalcularlo salen 0,038 °C; los 0,12 °C resultan de suponer que todo el trabajo se vuelve calor, cuando 0,060 de los 0,081 kW quedan como energía de presión. Por lo mismo, los kW que pide pasar a 26 °C son 0,72 con el término de presión y 0,66 con la entalpía del repo, que no lo tiene.
- **Rendimiento de `desal` (ALI-03).** 0,77 y 0,91 no se contradicen: el primero es t de destilado por t de vapor; el segundo, calor latente del destilado entre calor aportado. El vapor LP del repo cede 1982 kJ/kg y el destilado toma unos 2360, y ese cociente explica la diferencia.
- **Calor por retirar en `desal` (ALI-09).** #206 habla de 52 kW y #208, de 15,1 kW. El primero es lo que habría que condensar con el arreglo de hoy; el segundo, solo el último efecto, si los otros vapores se reutilizan.
- **Electricidad de `air_sep` (ALI-26).** #206 da 80 kWh/t contra un mínimo de 207, y #208, 68 contra 219. Los 68 son la potencia al eje de K-101 y los 80, la electricidad cobrada. Los 207 son solo licuar gases puros y los 219 agregan 12,3 kWh/t por separar el aire. También difieren en el trato: #208 lo pone entre los supuestos declarados y #206, entre los hallazgos. Se conserva como hallazgo, con la salvedad escrita.
- **Causa del calor en el separador de `cement` (ALI-21).** #206 la dejó como probable (referencias de entalpía distintas) y #208 la calcula: es el reparto uniforme del 43 % de vapor entre todas las especies. Ese cálculo reproduce los 7,75 kW, así que se sostiene #208.
- **Evaporación en `cooling` (ALI-19).** 26 548 y 26 490 t/año salen de tomar el calor latente a 40 y a 36,5 °C. Las 23 400 t/año de la regla de la BEE salen de una regla empírica, no de un balance.
- **Aceite de las papas fritas (ALI-07).** #208 lo confirma y #206 lo deja sin confirmar, con rangos parecidos (36–40 % y 30–42 %). No discrepan en el defecto: el 60 % queda fuera de los dos rangos.
