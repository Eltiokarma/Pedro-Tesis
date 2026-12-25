# Auditoría de ejemplos, grupo 4: alimentos, bioproceso y cuatro sin grupo

## 1. Alcance, base y método

- **Fecha:** 2026-12-25. **Commit base:** `eda2553` (`main`).
- **Ejemplos (11):** `bread`, `beer`, `pasteurizer`, `potato_chips`,
  `penicillin`, `pineapple`, `leche_gloria`, `lazo_vapor_lacteo`,
  `double_effect`, `salt_crystal` y `cooling`.
- **Método:** cada ejemplo se corrió con
  `python simulate_cli.py data/examples/<clave>.json --economics`. Se revisaron
  todas las corrientes, los equipos, los servicios, los `opex_extras` y los
  costos, y se contrastaron con balances rehechos aparte y con CoolProp.
  No se cambió código ni ejemplos.
- **Unidades:** en estos ejemplos «t/año» es 8 760 h/año
  (`SEC_PER_YEAR` = 31 536 000 s). Los USD son los del simulador.

**Fuentes abiertas en esta auditoría**

| Clave | Fuente | Qué se leyó |
|---|---|---|
| [DOE-FB] | U.S. DOE, *Bandwidth Study on Energy Use and Potential Energy Saving Opportunities in U.S. Food and Beverage Manufacturing*, 2017. https://www.energy.gov/sites/prod/files/2017/12/f46/Food_and_beverage_bandwidth_study_2017.pdf | Páginas 41 y 58 impresas (57 y 74 del PDF) |
| [DOE-ST] | U.S. DOE, *Improving Steam System Performance: A Sourcebook for Industry*, 2.ª ed. https://www.energy.gov/sites/prod/files/2014/05/f15/steamsourcebook.pdf | Página 20 impresa, sección «Evaporators» |
| [DOE-CT] | U.S. DOE FEMP, *Best Management Practice #10: Cooling Tower Management*. https://www.energy.gov/cmei/femp/best-management-practice-10-cooling-tower-management | Página web, sección «Overview» |
| [CP] | CoolProp (agua, CO₂, etanol-agua), instalado en el entorno | Cálculo |
| [REPO] | El propio repositorio: contradicción interna | Archivo y línea en cada caso |

Law.cornell.edu (21 CFR), el manual de Tetra Pak, Wikipedia y Google Patents
están bloqueados por la red de la sesión. No se usan como fuente.

**Preámbulo de las reproducciones.** Se pega una vez en Python, desde la raíz
del repo. Todos los fragmentos de la sección 3 lo suponen:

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

## 2. Veredicto por ejemplo

Los 11 salen `ok` en el solver. Esta tabla dice si además son creíbles.

| Ejemplo | Estado | Veredicto |
|---|---|---|
| `bread` | Corregir | Vende el pan a 220 °C con agua líquida; el enfriador no trabaja; el horno se cobra dos veces y se omite la levadura. |
| `beer` | Corregir | El producto tiene cerca de 9,8 % vol. de alcohol; la levadura no llega al costo; un tanque de CO₂ sin salida es el 34 % del ISBL. |
| `pasteurizer` | Corregir | Las temperaturas y el balance están bien; la retención dura unas 44 h y se enfría a 4 °C con agua de torre. |
| `potato_chips` | Corregir | La masa cierra; el tanque de vapor sin salida es el 76 % del ISBL y el calor de freído se declara dos veces. El 60 % de aceite queda como no confirmado. |
| `penicillin` | Corregir | El balance por componente cierra; el solvente no llega al costo y el filtro es el 89 % del ISBL. |
| `pineapple` | Corregir | Sólidos y agua cierran; el vapor sale más caliente que el líquido que hierve y termina en dos tanques sin salida. |
| `leche_gloria` | Corregir | Grasa y sólidos cierran; la leche evaporada se vende a 140 °C, falta la condensación de los vahos y el vapor se cobra dos veces. |
| `lazo_vapor_lacteo` | Bien, con una observación | Agua, energía y estados de vapor coherentes con IF97. La caldera se cobra como vapor comprado (ya en el PR #194). |
| `double_effect` | Corregir | Los duties fijados son 2,2 veces los del balance; todo queda a 25 °C y no hay doble efecto. |
| `salt_crystal` | Corregir | Solubilidad y masa bien; tres de cuatro equipos cuestan 0, no hay precios y se pierde el 92 % de la sal. |
| `cooling` | Corregir | El duty es correcto; la torre no evapora agua y paga su propia agua de enfriamiento. |

Las cifras de `docs/ANALISIS_GRUPO4_ALIMENTARIA_BIOPROCESO.md` ya no
corresponden a `main`: por ejemplo, `bread` da hoy un NPV de +1,22 M USD (el documento dice
+0,68) y `beer` +2,06 M (dice +1,53). Los veredictos viable o inviable de sus
siete ejemplos no cambian.

## 3. Hallazgos confirmados

### Gravedad alta

#### G4-01. Los consumibles declarados no llegan al costo

- **Dónde:** `bread`, `beer`, `penicillin` y `leche_gloria`, filas de
  `opex_extras` con `stream = "Consumables"`. Es una causa transversal:
  `categorize_opex` (`flowsheet_export.py:1282`) solo suma «Raw Materials»,
  «Utilities», «Waste / Byproduct» y «Key Products». La fila se descarta sin
  aviso.
- **Valor actual:** 0 USD/año de consumibles en los cuatro.
- **Valor esperado:** lo que el propio ejemplo declara: 37 500 (`bread`,
  levadura), 25 000 (`beer`, levadura), 75 000 (`penicillin`, acetato de
  butilo) y 8 000 USD/año (`leche_gloria`, CIP). En `penicillin` equivale al
  94 % del costo de materia prima contabilizado.
- **Fuente:** [REPO], contradicción interna. La categoría existe en la interfaz
  (`flowsheet_qt.py:1120`) y en el informe (`flujoflujoclass.py:813`).
- **Reproducir:** se borran esas filas y el resultado económico no se mueve.

```python
for k in ('bread', 'beer', 'penicillin', 'leche_gloria'):
    d = L(k); a = R(d)
    c = [e for e in d['opex_extras'] if e['stream'] == 'Consumables']
    d['opex_extras'] = [e for e in d['opex_extras'] if e['stream'] != 'Consumables']
    print(k, sum(e['flowrate']*e['price_usd_per_unit'] for e in c), 'USD/año;',
          'cambio de NPV al borrarlos:', a['economics']['NPV_usd'] - R(d)['economics']['NPV_usd'])
```

```text
bread 37500.0 USD/año; cambio de NPV al borrarlos: 0.0
beer 25000.0 USD/año; cambio de NPV al borrarlos: 0.0
penicillin 75000.0 USD/año; cambio de NPV al borrarlos: 0.0
leche_gloria 8000.0 USD/año; cambio de NPV al borrarlos: 0.0
```

- **¿Ya documentado?** No se encontró en `docs/` ni en los PR #192, #194 a
  #198. Alcanza a otros ejemplos fuera de este grupo (`hno3`, `talara` y
  `hda_full`, entre otros, tienen filas «Consumables»).

#### G4-02. `bread`: el pan sale a 220 °C con agua líquida y el enfriador no trabaja

- **Dónde:** corrientes `S-pan-cal` y `S-pan`; equipo E-101 (aeroenfriador,
  80 m²).
- **Valor actual:** `S-pan` a 220 °C, 1,013 bar, líquida, con 45,6 % de agua.
  E-101 tiene duty 0 kW y cuesta 301 626 USD de CBM.
- **Valor esperado:** a 1,013 bar el agua pura hierve a 100 °C. A 220 °C su
  presión de saturación es 23,2 bar, así que un pan con 45,6 % de agua no
  puede estar entero a esa temperatura: 220 °C es la del horno, no la de la
  masa. El producto debe salir de E-101 cerca de la temperatura ambiente. Con
  30 °C, elegidos aquí como ejemplo, E-101 tendría que quitar 13,8 kW desde el
  estado declarado.
- **Fuente:** [CP], saturación del agua. El 220 °C heredado viene de que
  `S-pan` no tiene la temperatura fijada y E-101 no tiene duty. La elevación
  del punto de ebullición por los solutos no cubre un factor de 23.
- **Reproducir:**

```python
ver(R(L('bread')), 'S-pan-cal', 'S-pan')
print('Psat(220 °C) =', round(PropsSI('P', 'T', 493.15, 'Q', 0, 'Water')/1e5, 1), 'bar')
d = L('bread')
for s in d['streams'].values():
    if s['name'] == 'S-pan': s['temperature'] = 30; s['temperature_locked'] = True
print('E-101 con S-pan a 30 °C:', [round(b['duty_kW'], 1) for b in R(d)['blocks'] if b['name'] == 'E-101'], 'kW')
```

```text
S-pan-cal 832.5 t/año 220.0 °C 1.013 bar liquid
S-pan 832.5 t/año 220.0 °C 1.013 bar liquid
Psat(220 °C) = 23.2 bar
E-101 con S-pan a 30 °C: [-13.8] kW
```

- **¿Ya documentado?** No. El detector de fase de D3.2 deja estas corrientes sin
  evaluar por la glucosa y el almidón, y el PR #197 no toca `bread`.

#### G4-03. `leche_gloria`: la leche evaporada se vende a 140 °C

- **Dónde:** `S-evap` (producto) y E-106, que es el enfriador posterior al UHT.
- **Valor actual:** `S-evap` a 140 °C y 4 bar; duty de E-106 = 0 kW, con
  133 422 USD de CBM.
- **Valor esperado:** producto enfriado. Con 20 °C, elegidos aquí como ejemplo,
  E-106 quita 37,8 kW. Al salir de los 4 bar a la presión atmosférica, un
  producto a 140 °C hierve de golpe (la saturación a 1,013 bar es 100 °C).
- **Fuente:** [REPO]: `docs/AUDITORIA_PROCESOS_INDUSTRIALES_2026-11.md`, sección
  «Planta láctea integrada», describe «el calentamiento a 140 °C y enfriamiento
  posterior», y ese enfriamiento no ocurre. Además, [CP].
- **Reproducir:**

```python
o = R(L('leche_gloria')); ver(o, 'S-conc-esterilizada', 'S-evap')
print('E-106:', [b['duty_kW'] for b in o['blocks'] if b['name'] == 'E-106'], 'kW')
d = L('leche_gloria')
for s in d['streams'].values():
    if s['name'] == 'S-evap': s['temperature'] = 20; s['temperature_locked'] = True
print('E-106 con S-evap a 20 °C:', [round(b['duty_kW'], 1) for b in R(d)['blocks'] if b['name'] == 'E-106'], 'kW')
```

```text
S-evap 2807.6 t/año 140.0 °C 4.0 bar liquid
S-conc-esterilizada 2807.6 t/año 140.0 °C 4.0 bar liquid
E-106: [0.0] kW
E-106 con S-evap a 20 °C: [-37.8] kW
```

- **¿Ya documentado?** No; el documento citado afirma lo contrario. La causa es
  la misma que en G4-02.

#### G4-04. `double_effect`: gasta tres veces el vapor necesario y no hay doble efecto

- **Dónde:** EV-101 y EV-102 (duties fijados) y todas las corrientes.
- **Valor actual:** 3 500 + 1 700 = 5 200 kW, que son 82 723 t/año de vapor LP
  para evaporar 30 000 t/año: 0,36 t evaporadas por t de vapor. Todo queda a
  25 °C y 3,013 bar, incluidos los vahos. Los dos efectos usan vapor vivo y los
  vahos van a desecho. El balance no cierra por 1 951 kW en EV-101 y 926 kW en
  EV-102.
- **Valor esperado:** con las temperaturas que el ejemplo declara (60, 95 y
  100 °C) y los duties libres, el solver da 1 616 + 722 = 2 338 kW. Si los vahos
  del primer efecto calentaran el segundo, bastaría el vapor de EV-101:
  25 705 t/año, 1,17 t evaporadas por t de vapor.
- **Fuente:** cálculo con el propio solver. [DOE-ST], p. 20: en múltiple efecto
  el vapor producido en un evaporador calienta el producto en otro de menor
  presión, que es lo que aquí falta.
- **Reproducir:**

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

- **¿Ya documentado?** En parte. El vapor a 25 °C y 3 bar está en
  `docs/A2_IF97_SOLVER.md` y `docs/D3_EJEMPLOS_WARNING.md`, junto con el
  desbalance de 1 951 kW; A8 del ROADMAP pide darle un lazo de vapor. Lo nuevo es
  que los duties fijados son 2,2 veces los del balance y lo que eso hace al
  consumo. El solver lo anota como `[W-ENERGY-BLOCK]` y aun así
  marca `ok`; `simulate_cli.py` no muestra ese aviso. El
  PR #197 no cambia este ejemplo.

#### G4-05. `salt_crystal`: tres de cuatro equipos cuestan cero

- **Dónde:** TK-101, P-101 y EV-101. Su `eq_type` lleva guion simple
  («Evaporator - vertical») y el catálogo usa raya («Evaporator — vertical»).
- **Valor actual:** CBM de 0 USD en los tres; ISBL de 238 523 USD, solo el
  cristalizador. Además la bomba no se reconoce como eléctrica y se le cobra
  vapor LP.
- **Valor esperado:** con los nombres del catálogo, y dejando que el solver
  dimensione esos equipos, el ISBL es 1 036 891 USD (4,3 veces) y la bomba
  consume 88 kWh/año.
- **Fuente:** [REPO]. El motor los lista en `zero_cost_blocks` y sigue en `ok`.
  Es el único de los 66 JSON con guion simple.
- **Reproducir:**

```python
d = L('salt_crystal'); o = R(d)
print(round(o['summary']['ISBL']), [z['name'] for z in o['economics']['capex']['zero_cost_blocks']]); serv(o, 'P-101')
for b in d['blocks'].values(): b['eq_type'] = b['eq_type'].replace(' - ', ' — ')
o = R(d); print(round(o['summary']['ISBL']), o['economics']['capex']['zero_cost_blocks']); serv(o, 'P-101')
```

```text
238523 ['TK-101', 'P-101', 'EV-101']
P-101 steam_LP 0.1 tm 3 USD/año
1036891 []
P-101 electricity 87.7 kWh 7 USD/año
```

- **¿Ya documentado?** No se encontró. `docs/BUGS_ENCONTRADOS_EJEMPLOS.md` trata
  otros casos de costo nulo, por falta de dimensionador.

#### G4-06. Vapores y CO₂ entran a tanques sin salida, y esos tanques dominan el costo

- **Dónde:** `bread` TK-V, `beer` TK-102, `potato_chips` TK-VAP y `pineapple`
  TK-V1 y TK-V2. Cada uno recibe una corriente continua y no tiene ninguna
  corriente de salida.
- **Valor actual:** a la presión del ejemplo se llenarían en 2,3 h (TK-V), 20,7 h
  (TK-102), 0,5 h (TK-VAP), 0,9 h (TK-V1) y 0,3 h (TK-V2). Representan el 33 %,
  34 %, 76 % y 26 % del ISBL de cada ejemplo.
- **Valor esperado:** en estado estacionario lo que entra debe salir. Hace falta
  una salida (venteo, condensador o recuperación), y el equipo no puede ser un
  tanque de 90 a 100 m³ para 70 a 790 t/año de gas.
- **Fuente:** balance de masa y densidad con [CP]. Para el vapor de agua bajo su
  temperatura de saturación (85 y 60 °C) se usa la densidad de vapor saturado a
  esa temperatura. En `bread` la densidad es la del vapor de agua puro.
- **Reproducir:**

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

- **¿Ya documentado?** No se encontró. El barrido físico no lo ve porque
  `gate_physical_examples.py` solo compara masas en bloques que tienen entradas
  y salidas.

### Gravedad media

#### G4-07. Productos a 4, 12 y 22 °C enfriados con agua de torre a 30 °C

- **Dónde:** `pasteurizer` E-102 (72 → 4 °C), `leche_gloria` E-103 (72 → 4 °C) y
  E-105 (85 → 12 °C), y `salt_crystal` R-101 (cristaliza a 21,9 °C).
- **Valor actual:** servicio `cooling_water`, 0,30 USD/t.
- **Valor esperado:** `refrigeration` al menos en el último tramo. El propio
  catálogo supone agua de 30 a 45 °C (`equipment_ports.py:1016-1022`), y el
  calor no pasa de 4 °C a 30 °C. Si todo el duty de E-102 fuera refrigeración,
  costaría 10 443 USD/año en vez de 1 243, antes del factor 0,40: 8,4 veces.
- **Fuente:** segunda ley y [REPO]. `beer` E-101, que también llega a 4 °C, sí
  recibe refrigeración. La causa es que `autoselect_heat_source` decide con la
  temperatura **media** del bloque (`T_avg > 30`, `equipment_ports.py:1204`), no
  con la de salida.
- **Reproducir:**

```python
import equipment_ports as ep
for k, t in (('pasteurizer', ['E-102']), ('leche_gloria', ['E-103', 'E-105']), ('salt_crystal', ['R-101']), ('beer', ['E-101'])):
    serv(R(L(k)), *t)
print('E-102 con refrigeración:', round(ep.utility_consumption('refrigeration', 8.279)*8), 'USD/año')
```

```text
E-102 cooling_water 4144.2 tm 1243 USD/año
E-103 cooling_water 4624.5 tm 1387 USD/año
E-105 cooling_water 3152.2 tm 946 USD/año
R-101 cooling_water 43158.2 tm 12947 USD/año
E-101 refrigeration 337.4 tm 2699 USD/año
E-102 con refrigeración: 10443 USD/año
```

- **¿Ya documentado?** No se encontró.

#### G4-08. `pasteurizer`: la retención «HTST» dura unas 44 horas

- **Dónde:** V-101, recipiente de 5 m³ a 72 °C, con 1 000 t/año de jugo
  (0,114 m³/h).
- **Valor actual:** unas 44 h a 72 °C si el recipiente trabaja lleno; 26 min aun
  con solo el 1 % del volumen ocupado.
- **Valor esperado:** segundos. HTST es, por su nombre, alta temperatura y
  **corto** tiempo; un minuto de retención pide 0,002 m³. La cifra legal exacta
  (los 15 s habituales a 72 °C) no se pudo cotejar; ver la sección 4.
- **Fuente:** cálculo V/Q con densidad de 1 000 kg/m³ y [REPO]: el nombre del
  ejemplo en `data/examples/manifest.json` es «Pasteurizador HTST de jugo».
- **Reproducir:**

```python
d = L('pasteurizer'); V = [b['S'] for b in d['blocks'].values() if b['name'] == 'V-101'][0]
Q = 1000/8760  # m³/h con 1 000 kg/m³
print(V, 'm³;', round(V/Q, 1), 'h;', 'volumen para 60 s =', round(Q/60, 5), 'm³')
```

```text
5.0 m³; 43.8 h; volumen para 60 s = 0.0019 m³
```

- **¿Ya documentado?** No.

#### G4-09. `beer`: cerca de 9,8 % de alcohol en volumen

- **Dónde:** `S-cerveza` (y `S-vino`), a la salida de R-101 con conversión de
  0,95 sobre un mosto de 15 % de glucosa.
- **Valor actual:** 7,83 % de etanol en masa, unos 9,8 % vol.
- **Valor esperado:** 4 % vol. como valor típico de cerveza; el mismo estudio da
  12 % para vino. En un mosto real una parte del extracto no fermenta, y aquí
  todo es glucosa fermentada al 95 %.
- **Fuente:** [DOE-FB], p. 58 impresa (74 del PDF): «beer is typically 4%
  ethanol by volume and wine 12%». Hay cervezas fuertes de ese grado, por eso la
  gravedad es media: el ejemplo no dice que lo sea.
- **Reproducir:** densidad etanol-agua de CoolProp a 20 °C, sin contar el 0,8 %
  de glucosa residual.

```python
o = R(L('beer')); w = [s for s in o['streams'] if s['name'] == 'S-cerveza'][0]['composition']['ethanol']
rho = PropsSI('D', 'T', 293.15, 'P', 101325, f'INCOMP::MEA[{w}]')
print(round(100*w, 2), '% en masa;', round(100*w*rho/PropsSI('D', 'T', 293.15, 'P', 101325, 'Ethanol'), 1), '% vol.')
```

```text
7.83 % en masa; 9.8 % vol.
```

- **¿Ya documentado?** No.

#### G4-10. `salt_crystal`: sin precios y con el 92 % de la sal en el desecho

- **Dónde:** `S-brine`, `S-salt` y `S-mother`.
- **Valor actual:** ingreso y materia prima de 0 USD/año. De 2 600 t/año de NaCl
  que entran, 200 salen como producto y 2 400 en el licor madre, marcado como
  desecho y sin costo de disposición. Se gastan 11,3 t de vapor por t de sal,
  antes del factor 0,40.
- **Valor esperado:** un precio de compra y uno de venta mayores que cero, y un
  destino para el licor madre. Si se recirculara, en el límite casi toda la sal
  saldría como producto.
- **Fuente:** balance por componente. La solubilidad que usa es correcta y casi
  no cambia con la temperatura, como dicen sus `_model_notes` (IUPAC, no abierta
  aquí): por eso enfriar recupera poco. Lo que falta es la recirculación.
- **Reproducir:**

```python
o = R(L('salt_crystal')); m = {s['name']: s['mass_flow']*s['composition'].get('sodium_chloride', 0) for s in o['streams']}
print({k: round(m[k], 1) for k in ('S-brine', 'S-salt', 'S-mother')}, 'al desecho:', round(100*m['S-mother']/m['S-brine'], 1), '%')
print('vapor/sal =', round([u[3] for u in o['costing']['utilities_summary'] if u[0] == 'EV-101'][0]/m['S-salt'], 1), 't/t;', o['economics']['opex_usd_yr'])
```

```text
{'S-brine': 2600.0, 'S-salt': 200.2, 'S-mother': 2399.8} al desecho: 92.3 %
vapor/sal = 11.3 t/t; {'revenue': 0.0, 'crm': 0.0, 'cut': 23248.5283198111, 'cwt': 0.0, 'col': 700000.0}
```

- **¿Ya documentado?** Las notas del ejemplo aclaran que no toda la sal
  cristaliza. No mencionan los precios ni la pérdida.

#### G4-11. `cooling`: la torre no evapora agua

- **Dónde:** CT-101. Entran 900 000 t/año a 45 °C y salen 900 000 t/año a 28 °C.
- **Valor actual:** evaporación, purga y reposición de 0 t/año. `S-cold` sale a
  3,513 bar, aunque el agua cae abierta a la atmósfera.
- **Valor esperado:** hasta unas 26 500 t/año evaporadas (2,9 % del caudal), si
  todo el calor sale por evaporación, que es el límite superior; la
  parte sensible del aire lo reduce. A eso se suma la purga. Salida a presión
  atmosférica.
- **Fuente:** balance de energía con [CP]. [DOE-CT]: la evaporación es el
  mecanismo principal de la torre y reposición = evaporación + purga + arrastre.
  El ejemplo `cw_loop` del mismo repo sí modela aire, purga y reposición.
- **Reproducir:**

```python
ver(R(L('cooling')), 'S-warm-p', 'S-cold')
h = lambda T, q: PropsSI('H', 'T', T + 273.15, 'Q', q, 'Water')
print(round(900000*(h(45, 0) - h(28, 0))/(h(36.5, 1) - h(36.5, 0))), 't/año evaporadas como máximo')
```

```text
S-warm-p 900000.0 t/año 45.0 °C 3.513 bar liquid
S-cold 900000.0 t/año 28.0 °C 3.513 bar liquid
26490 t/año evaporadas como máximo
```

- **¿Ya documentado?** No para este ejemplo.

#### G4-12. `cooling`: la torre paga su propia agua de enfriamiento

- **Dónde:** CT-101, servicio `cooling_water`; precio de `S-cold`.
- **Valor actual:** 304 166 USD/año de agua de enfriamiento (121 666 tras el
  factor 0,40) cobrados a la torre que la produce. A la vez vende esa agua a
  1,00 USD/t, cuando el catálogo la valora en 0,30.
- **Valor esperado:** 0 USD de servicio de enfriamiento; en su lugar, reposición,
  tratamiento y ventilador. Con 0,30 USD/t el ingreso sería 270 000 USD/año en
  vez de 900 000.
- **Fuente:** [REPO] (`econ_defaults.py:62`).
- **Reproducir:**

```python
o = R(L('cooling')); serv(o, 'CT-101'); print(o['economics']['opex_usd_yr'])
```

```text
CT-101 cooling_water 1013886.6 tm 304166 USD/año
{'revenue': 900000.0, 'crm': 0.0, 'cut': 129719.74101560643, 'cwt': 0.0, 'col': 300000.0}
```

- **¿Ya documentado?** El cobro sí: el PR #194 lo anota al final, «Para Karma (no
  se tocó)», y no lo corrige. El precio de venta es nuevo.

#### G4-13. `leche_gloria`: el vapor y la electricidad se cobran dos veces

- **Dónde:** `opex_extras` «Vapor de servicio (calderas)», 15 000 t/año, y
  «Energía eléctrica (homog + bombas + frío)», más los servicios automáticos.
- **Valor actual:** 225 000 USD/año declarados a mano más 62 060 automáticos de
  vapor (7 758 t/año × 0,40 × 20 USD/t) para los mismos usuarios. En
  electricidad, 72 000 más 764 USD/año.
- **Valor esperado:** una sola de las dos cuentas.
- **Fuente:** [REPO], contradicción interna: el nombre de cada extra describe los
  mismos equipos que los servicios automáticos ya cobran.
- **Reproducir:**

```python
o = R(L('leche_gloria'))
print([(e['name'], e['flowrate']*e['price_usd_per_unit']) for e in L('leche_gloria')['opex_extras'] if e['stream'] == 'Utilities'])
print([(u['name'], round(u['flowrate']), round(u['flowrate']*u['price_usd_per_unit'])) for u in o['costing']['utilities']])
print('cut =', round(o['economics']['opex_usd_yr']['cut']))
```

```text
[('Vapor de servicio (calderas)', 225000.0), ('Energía eléctrica (homog + bombas + frío)', 72000.0)]
[('Steam LP (5 barg) (PFD-util, HI×0.40)', 3103, 62060), ('Cooling water (PFD-util, HI×0.40)', 3111, 933), ('Electricity (PFD-util)', 9550, 764)]
cut = 360757
```

- **¿Ya documentado?** En parte. `docs/LAZO_VAPOR_PILOTO_LACTEO.md`, el §8 del
  ROADMAP y el PR #196 ya señalan que las 15 000 t/año no se concilian con los
  balances (7 116 t/año en el PR #196). Lo nuevo es que ambas cuentas se suman.

#### G4-14. `leche_gloria`: falta condensar los vahos, y la evaporación gasta once veces la referencia

- **Dónde:** `S-vap-1-a-condensacion` y `S-vap-2-a-condensacion`; EV-101 y
  EV-102.
- **Valor actual:** 5 240 t/año de vapor a 0,157 y 0,123 bar salen como desecho,
  sin condensador, bomba de vacío ni agua de enfriamiento. Los dos evaporadores
  usan vapor vivo: 4 568 kJ por kg de concentrado (1 964 Btu/lb).
- **Valor esperado:** un condensador de unos 395 kW, sin el cual no hay vacío. En
  energía, 172 Btu/lb de producto para la concentración de leche evaporada y en
  polvo en plantas típicas.
- **Fuente:** condensación con [CP]; energía de [DOE-FB], tabla A1-1, p. 41
  impresa (57 del PDF), fila «Concentration», columna CT. Es una comparación de
  orden de magnitud: la referencia mezcla leche evaporada y en polvo.
- **Reproducir:**

```python
o = R(L('leche_gloria')); q = {b['name']: b['duty_kW'] for b in o['blocks']}; m = {s['name']: s['mass_flow'] for s in o['streams']}
lat = lambda T: (PropsSI('H', 'T', T+273.15, 'Q', 1, 'Water') - PropsSI('H', 'T', T+273.15, 'Q', 0, 'Water'))/1e3
print('condensación:', round((m['S-vap-1-a-condensacion']*lat(55) + m['S-vap-2-a-condensacion']*lat(50))*1e3/31536000), 'kW')
e = (q['EV-101'] + q['EV-102'])*31536000/(m['S-evap']*1000); print(round(e), 'kJ/kg =', round(e/2.326), 'Btu/lb')
```

```text
condensación: 395 kW
4568 kJ/kg = 1964 Btu/lb
```

- **¿Ya documentado?** En parte: la auditoría de noviembre y el PR #196 declaran
  que no se integra el vapor entre efectos. El condensador que falta y la
  comparación con el DOE son nuevos.

#### G4-15. `bread`: el horno se cobra dos veces, y una con vapor más frío que él

- **Dónde:** H-101 y el extra «Gas natural (horno H-101)».
- **Valor actual:** 80 t/año de gas (14 400 USD/año) más 425 t/año de vapor MP
  (4 250 USD/año tras el factor 0,40). El vapor de 11 barg satura a 188 °C y el
  producto sale a 220 °C.
- **Valor esperado:** solo el gas. Con el poder calorífico del catálogo
  (50 000 kJ/kg), las 80 t/año son 127 kW para un duty de 25,4 kW: un horno al
  20 %.
- **Fuente:** [CP] y [REPO]. `autoselect_heat_source` elige con la temperatura
  media (126 °C), como en G4-07.
- **Reproducir:**

```python
o = R(L('bread')); serv(o, 'H-101'); print('Tsat 11 barg =', round(PropsSI('T', 'P', 12.013e5, 'Q', 0, 'Water') - 273.15, 1), '°C')
print([e['name'] + f": {e['flowrate']*e['price_usd_per_unit']}" for e in L('bread')['opex_extras']], round(80e3*50000/31536000, 1), 'kW de gas')
```

```text
H-101 steam_MP 425.0 tm 10624 USD/año
Tsat 11 barg = 188.0 °C
['Levadura (S. cerevisiae): 37500.0', 'Gas natural (horno H-101): 14400.0'] 126.8 kW de gas
```

- **¿Ya documentado?** El PR #194 corrige el cobro doble en calderas, no en
  H-101, que aquí es un intercambiador de cabezal flotante.

#### G4-16. `penicillin`: el filtro es el 89 % del ISBL

- **Dónde:** F-MICELIO, 40 m² para 1 000 t/año de caldo.
- **Valor actual:** 0,003 m³ de caldo por m² y hora; CBM de 4 609 914 USD sobre
  un ISBL de 5 180 489.
- **Valor esperado:** con el flujo de diseño del propio repo, 1,5 m³/(m²·h), hacen
  falta 0,08 m². Con el mínimo de la correlación, 10 m², el CBM baja a
  1 522 191 USD: para esta escala el filtro de banda continuo no es el equipo
  adecuado.
- **Fuente:** [REPO] (`FILTER_BELT_FLUX_M3_M2_H`, `equipment_sizing.py:108`).
- **Reproducir:**

```python
d = L('penicillin'); o = R(d); q = 1000/8760
c = lambda o: [round(e['CBM USD (2024)']) for e in o['costing']['equipment'] if e['Tag'] == 'F-MICELIO'][0]
print('flujo', round(q/40, 4), 'm³/m²·h; área con 1,5:', round(q/1.5, 3), 'm²;', c(o), round(o['costing']['isbl_usd']))
for b in d['blocks'].values():
    if b['name'] == 'F-MICELIO': b['S'] = 10
print('con 10 m²:', c(R(d)))
```

```text
flujo 0.0029 m³/m²·h; área con 1,5: 0.076 m²; 4609914 5180489
con 10 m²: 1522191
```

- **¿Ya documentado?** El grupo 4 de julio habla de escala chica, no del filtro.
  El PR #192 deja como están los tamaños fijados por el usuario.

#### G4-17. Tamaños fijados muy por encima del duty

- **Dónde:** `bread`, `beer`, `pasteurizer`, `potato_chips`, `penicillin`,
  `pineapple` y `leche_gloria`.
- **Valor actual y esperado:** la tabla de abajo compara el ISBL actual con el que
  dan los dimensionadores del propio repo, con piso en el mínimo de cada
  correlación. Ejemplos: 60 m² para 8,2 kW en `pasteurizer`, y 150 y 120 m² para
  242 y 165 kW en `leche_gloria`. En esta última el ISBL cae a 2,40 M USD desde
  10,27.
- **Fuente:** [REPO], `equipment_sizing.auto_size_blocks`. Son estimaciones
  gruesas y no sirven como tamaño final: algunos volúmenes son inventario
  legítimo, como los 35 m³ del fermentador de `beer`, que dan unos 13 días.
- **Reproducir:**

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

```text
bread 1.64 -> 0.5 M USD; VIABLE -> VIABLE
beer 1.45 -> 0.22 M USD; VIABLE -> VIABLE
pasteurizer 0.37 -> 0.3 M USD; INVIABLE -> INVIABLE
potato_chips 0.72 -> 0.13 M USD; INVIABLE -> INVIABLE
penicillin 5.18 -> 1.71 M USD; INVIABLE -> INVIABLE
pineapple 4.07 -> 1.57 M USD; INVIABLE -> INVIABLE
leche_gloria 10.27 -> 2.4 M USD; INVIABLE -> INVIABLE
```

- **¿Ya documentado?** Sí como decisión: `docs/AUDITORIA_SIZING_Y_PRESION.md`
  explica que los tamaños van fijados a propósito. Aquí se mide el efecto en
  estos siete. Ningún veredicto cambia.

#### G4-18. `pineapple`: el vapor sale más caliente que el líquido que hierve

- **Dónde:** EV-101 (`S-vap1` y `S-2`) y EV-102 (`S-vap2` y `S-concentrado`).
- **Valor actual:** vapor a 85 °C con líquido a 70 °C, y vapor a 60 °C con líquido
  a 55 °C, todo a 1,013 bar.
- **Valor esperado:** el vapor no puede salir más caliente que el líquido del que
  se separa sin otra fuente de calor; salen a la misma temperatura. Para hervir a
  70 y 55 °C hacen falta 0,31 y 0,16 bar absolutos (agua pura), y el ejemplo no
  declara vacío.
- **Fuente:** [CP] y equilibrio térmico entre fases.
- **Reproducir:**

```python
ver(R(L('pineapple')), 'S-2', 'S-vap1', 'S-concentrado', 'S-vap2')
print([round(PropsSI('P', 'T', T + 273.15, 'Q', 0, 'Water')/1e5, 3) for T in (70, 55)], 'bar')
```

```text
S-2 656.0 t/año 70.0 °C 1.013 bar liquid
S-vap1 344.0 t/año 85.0 °C 1.013 bar vapor
S-concentrado 343.0 t/año 55.0 °C 1.013 bar liquid
S-vap2 313.0 t/año 60.0 °C 1.013 bar vapor
[0.312, 0.158] bar
```

- **¿Ya documentado?** La presión imposible sí (`docs/A2_IF97_SOLVER.md`,
  pendiente de Karma). La diferencia entre líquido y vapor es nueva. El PR #197
  no cambia `pineapple`.

#### G4-19. `potato_chips`: el calor de evaporación se declara dos veces

- **Dónde:** FR-101, campo `heat_of_reaction` = 1 354 kJ/kg, sin ninguna reacción.
- **Valor actual:** el balance del bloque queda abierto en +51 kW sobre un duty
  fijado de 76 kW.
- **Valor esperado:** `heat_of_reaction` = 0. La evaporación ya está en la
  entalpía de `S-vapor-agua`, y sin ese campo el residuo queda bajo el umbral de
  aviso de 10 kW (−5,5 kW).
- **Fuente:** [REPO]: 1 354 kJ/kg × 1 316 t/año son 56,5 kW, justo la diferencia.
- **Reproducir:**

```python
d = L('potato_chips')
import flowsheet_model as fm, flowsheet_solver as fsv
def avisos(d):
    fs = fm.Flowsheet.from_dict(d); return [w[:75] for w in fsv.solve(fs).awareness_warnings]
print(avisos(d)); print(round(1354*1316e3/31536000, 1), 'kW')
for b in d['blocks'].values(): b['heat_of_reaction'] = 0.0
print(avisos(d))
```

```text
['[W-ENERGY-BLOCK] FR-101: cierre de energía resid=+51 kW (escala 76, +67%) —']
56.5 kW
[]
```

- **¿Ya documentado?** No. `docs/A2_IF97_SOLVER.md` solo menciona que el ejemplo
  tiene un desbalance previo.

### Gravedad baja

#### G4-20. Electricidad declarada en toneladas

- **Dónde:** `penicillin` y `leche_gloria`, extras «Energía eléctrica (…)».
- **Valor actual:** 200 000 y 900 000 **tm**/año a 0,08 USD por unidad.
- **Valor esperado:** los mismos números en **kWh**: 0,08 USD/kWh es el precio
  eléctrico que usan los servicios automáticos. El costo no cambia; el informe
  muestra una unidad falsa.
- **Fuente:** [REPO].
- **Reproducir:**

```python
for k in ('penicillin', 'leche_gloria'):
    print([(e['name'], e['flowrate'], e['units'], e['price_usd_per_unit']) for e in L(k)['opex_extras'] if 'elé' in e['name']])
```

```text
[('Energía eléctrica (agitación + frío)', 200000.0, 'tm', 0.08)]
[('Energía eléctrica (homog + bombas + frío)', 900000.0, 'tm', 0.08)]
```

- **¿Ya documentado?** No se encontró.

#### G4-21. `penicillin`: paga la aireación de una fermentación que no incluye

- **Dónde:** extra «Aireación estéril (oxígeno + filtrado)».
- **Valor actual:** 14 400 USD/año (120 t/año × 120 USD/t), y parte de la
  electricidad se llama «agitación».
- **Valor esperado:** 0, porque el caldo se compra ya fermentado.
- **Fuente:** [REPO]: `docs/AUDITORIA_PROCESOS_INDUSTRIALES_2026-11.md`,
  «Recuperación de penicilina», dice que la fermentación queda fuera.
- **Reproducir:**

```python
print([(e['name'], e['flowrate']*e['price_usd_per_unit']) for e in L('penicillin')['opex_extras']], [b['name'] for b in L('penicillin')['blocks'].values()])
```

```text
[('Aireación estéril (oxígeno + filtrado)', 14400.0), ('Solventes de extracción (acetato de butilo)', 75000.0), ('Energía eléctrica (agitación + frío)', 16000.0)] ['E-101 enfriamiento de caldo', 'TK-caldo', 'F-MICELIO', 'REC-101 tren extracción/cristalización', 'P-101']
```

- **¿Ya documentado?** No: quedó de la versión anterior del ejemplo.

#### G4-22. Pan y papas fritas declarados como líquido

- **Dónde:** `bread` `S-pan` y `S-pan-cal`; `potato_chips` `S-papa-cruda` y
  `S-chips`.
- **Valor actual:** fase `liquid`, incluso las papas con 2 % de agua.
- **Valor esperado:** `solid`, como ya hace `leche_gloria` con la mantequilla.
- **Fuente:** [REPO], por comparación entre ejemplos.
- **Reproducir:**

```python
ver(R(L('bread')), 'S-pan'); ver(R(L('potato_chips')), 'S-papa-cruda', 'S-chips'); ver(R(L('leche_gloria')), 'S-manteq')
```

```text
S-pan 832.5 t/año 220.0 °C 1.013 bar liquid
S-papa-cruda 1000.0 t/año 20.0 °C 1.013 bar liquid
S-chips 526.0 t/año 170.0 °C 1.013 bar liquid
S-manteq 401.4 t/año 14.0 °C 1.013 bar solid
```

- **¿Ya documentado?** No se encontró para estos dos.

#### G4-23. `lazo_vapor_lacteo`: la caldera se cobra como vapor comprado

- **Dónde:** B-101, 83,8 kW.
- **Valor actual:** 1 400 t/año de vapor MP comprado (35 000 USD/año; 14 000 tras el
  factor 0,40) para producir 1 168 t/año de vapor. El gas natural no aparece.
- **Valor esperado:** combustible: 6,67 kg/h de metano según
  `docs/A4_LAZO_LACTEO.md`, unas 58 t/año, que a 300 USD/t son unos 17 500 USD/año.
- **Fuente:** [REPO].
- **Reproducir:**

```python
serv(R(L('lazo_vapor_lacteo')), 'B-101'); print(round(6.670*8.76, 1), 't/año;', round(6.670*8.76*300), 'USD/año')
```

```text
B-101 steam_MP 1400.0 tm 35000 USD/año
58.4 t/año; 17529 USD/año
```

- **¿Ya documentado?** Es el error que corrige el PR #194 en la selección de
  servicio de las calderas. Su barrido cubre 65 ejemplos y no nombra este; habrá
  que comprobarlo al integrarlo. Los PR #196 y #198 cambian los caudales del lazo
  (el #196 sube la caldera a 511 kW), no este cobro.

## 4. No confirmados

Aquí el valor actual se reproduce con el comando de la sección 1, pero el valor
esperado no tiene una fuente abierta. Falta esa fuente.

| ID | Ejemplo | Valor actual | Sospecha | Qué falta |
|---|---|---|---|---|
| NC-01 (posible alta) | `potato_chips` | `S-chips` con 60 % de aceite y 38 % de sólidos; 316 t de aceite para 200 t de sólidos de papa. El aceite es el 72 % de la materia prima en costo. | Demasiado aceite. El buscador mostró patentes de EE. UU. que hablan de 30 a 42 % para papas convencionales, pero no se pudieron abrir. | Abrir una fuente (USDA FoodData Central o la patente US 8,808,779). |
| NC-02 (posible media) | `bread` | 45,6 % de agua en el pan. | Alta para pan horneado. | Abrir 21 CFR 136.110 (sólidos totales mínimos). |
| NC-03 (posible media) | `pineapple`, `double_effect` | Labor de 1 325 000 y 1 300 000 USD/año. `equipment_ports.py` cuenta todo evaporador como etapa de sólidos (P), y P entra al cuadrado: `double_effect` pide 52 operadores para tres equipos. | Un evaporador de jugo no maneja sólidos particulados. Explicaría la «auto-labor» de `pineapple` del documento de julio. Al corregir G4-05, `salt_crystal` también subiría, de 700 000 a 1 300 000 USD/año. | Leer la definición de P en Turton, §8.2. |
| NC-04 (posible media) | `penicillin` | 5 g de penicilina por kg de caldo, a 50 000 USD/t de producto. | Título bajo frente a la industria; el precio también pide revisión. | Fuente abierta de título y de precio. |
| NC-05 (posible media) | `cooling` | Torre de 2 MW con CBM de 878 957 USD. | Parece alta para un equipo de paquete. | Cotización o correlación con página. |
| NC-06 (posible baja) | `pasteurizer` | Retención no especificada. | 72 °C durante 15 s es la referencia habitual, y para jugo rige el criterio de 5 log. | Abrir 21 CFR 1240.61 y la guía HACCP de jugos de la FDA. |
| NC-07 (posible baja) | `leche_gloria` | `S-manteq` con 16,37 % de agua. | El límite habitual es 16 %. | Abrir la norma Codex 279. |
| NC-08 (posible baja) | `leche_gloria` | `S-evap` con 0,12 % de grasa y 26 % de sólidos. | Sería leche evaporada **descremada**, no entera; el precio (1 100 USD/t) debería corresponder. | Abrir la norma Codex 281. |
| NC-09 (posible baja) | `pineapple` | Concentrado de 35 % de sólidos. | Suele venderse más concentrado, cerca de 60 °Brix. | Fuente comercial o Codex 247. |
| NC-10 (posible baja) | `lazo_vapor_lacteo` | Leche a 72 °C calentada con vapor de 152 a 166 °C en placas (E-102). | Se acostumbra un circuito intermedio de agua caliente para evitar depósitos. | Abrir el manual de Tetra Pak, bloqueado. |

## 5. Lo que no se revisó

- **Precios de venta y de materias primas** contra mercado: no hubo fuente
  abierta. Solo se señalan los que se contradicen dentro del repo.
- **Correlaciones de costo** (constantes de Turton, CEPCI, factores de material):
  se tomaron como están. Los siete ejemplos de alimentos cuestan sus equipos en
  acero al carbono; no se auditó si corresponde inoxidable.
- **El factor 0,40 de integración térmica** que se aplica a todo servicio de
  calor o frío (`econ_defaults.py`). Afecta a los 11, es una decisión global y
  no se juzga aquí.
- **Letalidad, F₀ o reducción logarítmica** de los tratamientos térmicos; el UHT
  de `leche_gloria` no declara retención, y su documentación ya lo advierte.
- **Los modelos de Cp** de los pseudocomponentes (almidón, sólidos de papa y de
  piña, aceite vegetal).
- **El contenido de los PR #196 y #198** en `lazo_vapor_lacteo`: se leyeron su
  descripción y su lista de archivos, sin correr esas ramas.
- **Interfaz, transitorio y dimensionamiento de las PSV** del lazo.
