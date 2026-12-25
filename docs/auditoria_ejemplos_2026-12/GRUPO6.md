# Auditoría de ejemplos — Grupo 6: materiales y energía

**Fecha:** 2026-12-25 · **Base:** `main` en eda2553 · **Alcance:** los 7 ejemplos de `docs/ANALISIS_GRUPO6_MATERIALES_ENERGIA.md` (`cement`, `glass`, `air_sep`, `water_treat`, `rankine`, `nuclear`, `desal`) y 5 que ningún documento de grupo cubre (`boiler_ft`, `steam_turbine`, `axial_compressor`, `cw_loop`, `cw_natural`). Solo documenta: no se cambió código ni ejemplos.

## Método

Cada ejemplo se resolvió con `simulate_engine.simulate(..., run_economics=True)`. Los balances de masa, componentes y átomos se rehicieron desde las corrientes, sin usar el veredicto del solver. La energía del agua y el vapor se contrastó con IF97 (`iapws` 1.5, independiente del repo), y la del aire seco y húmedo con CoolProp. Los caudales del repo son toneladas por año de 8 760 h.

**Cómo correr las reproducciones:** desde la raíz del repo, con el entorno del proyecto más `iapws`, `CoolProp` y `thermo`. Los avisos `UserWarning` de costos son normales. Todas se ejecutaron de nuevo, extraídas de este mismo archivo, al cerrar el documento.

**Estados:** «confirmado» = se reproduce y el valor esperado tiene fuente o cálculo independiente. «Leído en resultado de búsqueda» = el buscador mostró el dato textualmente, pero el documento no se abrió.

## Resumen por ejemplo

| Ejemplo | Estado del solver | Qué se revisó y cuadra | Hallazgos |
|---|---|---|---|
| cement | ok | Masa y átomos (CO₂ 430,9 t/año); energía total contra Hess (83,04 y 83,0 kW) | G6-09, G6-14, G6-16, G6-24, G6-25, G6-31 |
| glass | warning (honesto) | Masa y átomos (CO₂ 119,7 t/año) | G6-02, G6-09, G6-17, G6-18, G6-19, G6-31 |
| air_sep | ok | Masa por componente; fases (aire a 90 K bajo su burbuja de 98,6 K; N₂ y O₂ subenfriados); E-102 13,4 kW contra 13,0 de CoolProp | G6-01, G6-14, G6-20, G6-28 |
| water_treat | ok | Masa y componentes | G6-04, G6-21, G6-29 |
| rankine | ok | Caldera, turbina, condensador y título (0,932) contra IF97: menos de 0,2 % | G6-10, G6-11, G6-14, G6-30, G6-07 |
| nuclear | ok | Los mismos cuatro puntos contra IF97 (título 0,801): menos de 0,3 % | G6-10, G6-11, G6-14, G6-30, G6-07 |
| desal | ok | Masa por bloque salvo TK-003 (sal con ±0,1 t/año por redondeo); T_sat de los tres vapores | G6-03, G6-06, G6-12, G6-13, G6-29 |
| boiler_ft | warning (honesto) | Masa | G6-22, G6-07 |
| steam_turbine | ok | Potencia 636,36 kW y descarga 167,61 °C contra IF97: 636,33 kW y 167,61 °C. **Proceso limpio** | G6-01 (solo ingreso) |
| axial_compressor | ok | Descarga 177,5 °C contra 178,4 de CoolProp; duty 3 490 contra 3 478 kW. **Proceso limpio** | G6-01, G6-23 |
| cw_loop | ok | Balance de la torre: 344,8 kW lado agua (IF97), 344,2 lado aire (CoolProp); HR de salida 94 % | G6-05, G6-08, G6-15, G6-26 |
| cw_natural | ok | Balance de la torre: 12,33 y 12,31 MW; HR de salida 80 %; tres intercambiadores sin cruce | G6-08 |

No se halló ningún error de masa ni de átomos en los reactores.

## Índice de hallazgos confirmados

| ID | Ejemplo | Hallazgo | Gravedad | Estado |
|---|---|---|---|---|
| G6-01 | axial_compressor, steam_turbine, air_sep (y todo ejemplo con compresor o turbina) | La pérdida del motor se descuenta dos veces en compresores y turbinas | alta | confirmado |
| G6-02 | glass | El horno de vidrio se cuesta con una extrapolación que sube al achicar el equipo | alta | confirmado |
| G6-03 | desal | Vapor de proceso de `desal` unas 440 veces mayor que el que pide el modelo | alta | confirmado |
| G6-04 | water_treat (y otros 25 ejemplos con `stream: Consumables`) | Los consumibles no entran al costo de manufactura | alta | confirmado |
| G6-05 | cw_loop | El único intercambiador de `cw_loop` queda sin área ni costo | alta | confirmado |
| G6-06 | desal | El «multiefecto» no aprovecha el calor entre efectos | alta | confirmado |
| G6-07 | boiler_ft, rankine, nuclear | Generadores de vapor que pagan vapor | alta | confirmado; ya conocido, lo resuelve el PR #194 |
| G6-08 | cw_natural (y `cw_loop`) | La torre de tiro natural se dimensiona con el caudal de aire, no con el de agua | media | confirmado |
| G6-09 | cement, glass | El horno paga el combustible dos veces | media | confirmado |
| G6-10 | rankine, nuclear | La electricidad de las turbinas de `rankine` y `nuclear` no se acredita | media | confirmado |
| G6-11 | rankine, nuclear | Condensador «air cooler» que paga agua de enfriamiento, y la paga dos veces | media | confirmado |
| G6-12 | desal | Líquidos más fríos que el vapor con el que salen, y a más presión | media | confirmado |
| G6-13 | desal | El destilado nunca se condensa y el tanque acumula | media | confirmado |
| G6-14 | cement, air_sep, rankine, nuclear, water_treat, desal | Equipos con capacidad fijada muy por encima de la carga calculada | media | confirmado; ya conocido en parte (ANALISIS_GRUPO6) |
| G6-15 | cw_loop | El aire atmosférico se compra a 1 USD/t | media | confirmado |
| G6-16 | cement | El separador isotermo de `cement` cede 7,7 kW que el calcinador paga | media | confirmado |
| G6-17 | glass | Calor de fusión del vidrio 1,8 veces el teórico | media | confirmado; supuesto declarado (D3, AUDITORIA_PROCESOS) |
| G6-18 | glass | La mezcla no da un vidrio sodocálcico típico | media | confirmado |
| G6-19 | glass | Un aerorrefrigerador que genera vapor de media presión | media | confirmado |
| G6-20 | air_sep | Acero al carbono a −183 °C | media | confirmado |
| G6-21 | water_treat | Electricidad y concentración de lodos fuera de orden | media | confirmado |
| G6-22 | boiler_ft | Caldera pirotubular: fase, presión y calor incompatibles | media | confirmado; ya conocido (D3, A2, PR #197: decisión pendiente de Karma) |
| G6-23 | axial_compressor | Compresor axial costeado a 3 000 kW cuando pide 3 490 | media | confirmado; ya conocido, lo resuelve el PR #192 |
| G6-24 | cement | Precio de la cal bajo | baja | confirmado |
| G6-25 | cement | Cp de la caliza constante | baja | confirmado |
| G6-26 | cw_loop | El γ de 1,23 se aplica al aceite que solo pasa por la planta | baja | confirmado |
| G6-27 | los 7 de ANALISIS_GRUPO6 | Números y descripciones de ANALISIS_GRUPO6 que ya no salen | baja | confirmado |
| G6-28 | air_sep | El calor del interenfriador no tiene servicio | baja | confirmado |
| G6-29 | water_treat, desal | Bombas sin salto de presión | baja | confirmado |
| G6-30 | rankine, nuclear | Salida de la bomba y ΔP inconsistentes en los ciclos | baja | confirmado |
| G6-31 | cement, glass | Sólidos declarados líquidos | baja | confirmado |


## Hallazgos confirmados: gravedad alta

### G6-01 La pérdida del motor se descuenta dos veces en compresores y turbinas

- **Ejemplo:** axial_compressor, steam_turbine, air_sep (y todo ejemplo con compresor o turbina)
- **Corriente o equipo:** K-101 / TB-101 / K-101, fila «Electricity»
- **Valor actual:** axial: 35 964 439 kWh/año (2 877 155 USD/año). El `duty` de 3 489,7 kW ya es eléctrico (incluye η 0,95; `flowsheet_solver.py`, máquina de gas: «Duty is electrical work») y `equipment_ports.utility_consumption` lo divide otra vez por 0,85 suponiendo que es «potencia al eje». En la turbina se multiplica por 0,95 y luego por 0,92.
- **Valor esperado:** axial: 3 489,7 kW × 8 760 h = 30 569 773 kWh/año (2 445 582 USD/año): sobran 431 573 USD/año. steam_turbine: 5 574 538 kWh/año, 35 677 USD/año más de ingreso. Si se decide que el 0,95 es solo pérdida mecánica hay que cambiar la convención escrita del solver, y aun así 0,85 queda bajo para un motor de varios MW.
- **Fuente:** Cálculo independiente y contradicción interna entre los dos módulos. Contraste: catálogos de motores de media tensión de 1 000 a 9 000 hp, 95,8–96,9 % [F1, F2].
- **Gravedad:** alta · **Estado:** confirmado
- **Reproducción:**

```bash
python -W ignore - <<'E'
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/axial_compressor.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
d=B['K-101']['duty_kW'];u=r['costing']['utilities'][0]
print(d,u['flowrate'],d*8760,u['flowrate']*.08-d*8760*.08)
r=se.simulate(json.load(open('data/examples/steam_turbine.json')),run_economics=True)
d=-r['blocks'][0]['duty_kW'];u=r['costing']['utilities'][0];print(d,u['flowrate'],d*8760,(d*8760-u['flowrate'])*.08)
E
```

### G6-02 El horno de vidrio se cuesta con una extrapolación que sube al achicar el equipo

- **Ejemplo:** glass
- **Corriente o equipo:** F-GLASS horno de fusión
- **Valor actual:** S fijado = 30 kW, con duty calculado de 124,9 kW. Cp = 2,35 M USD y CBM = 5,10 M USD: el 94 % del ISBL (5,44 M). La correlación vale de 1 000 a 100 000 kW; por debajo del mínimo la parábola sube, y un horno de 30 kW sale 2,5 veces más caro que uno de 1 000 kW.
- **Valor esperado:** Como máximo, el costo en S_min = 1 000 kW: Cp 0,95 M y CBM 2,06 M USD (cota superior). Además S ≥ 125 kW para cubrir el duty.
- **Fuente:** Cálculo con la misma correlación del repo: el costo no puede bajar al crecer la capacidad. El aviso de `equipment_costs.py` ya dice «costo NO confiable». El PR #192 no lo cubre: deja igual los S fijados.
- **Gravedad:** alta · **Estado:** confirmado
- **Reproducción:**

```bash
python -W ignore - <<'E'
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/glass.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
import equipment_costs as ec
n='F-GLASS horno de fusión';print(B[n]['S'],B[n]['duty_kW'],Q[n]['CBM USD (2024)'],r['summary']['ISBL'])
for s in(30,125,1000):print(s,ec.purchased_cost('Fired heater — non-reformer',s,year_target=2023)['Cp_target'])
E
```

### G6-03 Vapor de proceso de `desal` unas 440 veces mayor que el que pide el modelo

- **Ejemplo:** desal
- **Corriente o equipo:** opex_extras «Vapor proceso (calderas + economía multi-efecto)» y «Electricidad»
- **Valor actual:** 400 000 t/año de vapor (6,0 M USD/año) y 120 000 kWh/año para 700 t/año de destilado: 571 t de vapor y 171 kWh por tonelada de agua. El vapor es el 99,7 % del CUT y explica casi todo el NPV de −64,3 M USD. Además se suma el vapor LP automático de los mismos equipos.
- **Valor esperado:** El propio modelo pide 57,2 kW, que son 909 t/año de vapor LP. Electricidad de MED: 1,5–2 kWh/m³, unos 1 400 kWh/año. ANALISIS_GRUPO6 atribuye el CUT a que «la desalinización es intensiva en energía»; es un error de escala.
- **Fuente:** Balance propio (duty/h_fg) y tabla de energía eléctrica de MED en [F3].
- **Gravedad:** alta · **Estado:** confirmado
- **Reproducción:**

```bash
python -W ignore - <<'E'
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/desal.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
q=sum(b['duty_kW'] for b in r['blocks']);w=S['S-dist1']['mass_flow']+S['S-dist2']['mass_flow']+S['S-dist3']['mass_flow']
lp=sum(u[3] for u in r['costing']['utilities_summary'])
print(q,'kW',lp,'t/a LP',400000/lp,400000/w,120000/w,r['economics']['opex_usd_yr']['cut'],r['economics']['NPV_usd'])
E
```

### G6-04 Los consumibles no entran al costo de manufactura

- **Ejemplo:** water_treat (y otros 25 ejemplos con `stream: Consumables`)
- **Corriente o equipo:** opex_extras sulfato de aluminio y cloro
- **Valor actual:** Declarados 600 + 200 = 800 USD/año; `opex_usd_yr` da crm = 0, cut = 6 400, cwt = 0. `flowsheet_export.categorize_opex` no tiene rama para «Consumables» y descarta la fila sin aviso. En los 26 ejemplos juntos se omiten 4 722 700 (hno3, 2 125 000; talara, 1 320 000) USD/año.
- **Valor esperado:** 800 USD/año dentro del COM (materias primas o partida propia).
- **Fuente:** Contabilidad directa; `flowsheet_qt.py` ofrece «Consumables» como categoría válida al usuario.
- **Gravedad:** alta · **Estado:** confirmado
- **Reproducción:**

```bash
python -W ignore - <<'E'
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
E
```

### G6-05 El único intercambiador de `cw_loop` queda sin área ni costo

- **Ejemplo:** cw_loop
- **Corriente o equipo:** E-101
- **Valor actual:** S = 0 m², CBM = 0 USD, duty = 0 kW. Se transfieren 333 kW entre el aceite y el agua, pero el bloque fija `duty = 0` («adiabatic exchanger total duty») y el dimensionador lo lee como carga nula. El motor lo lista en `zero_cost_blocks`, pero el estado sigue en `ok`.
- **Valor esperado:** Q = 333 kW; con U = 300 W/m²·K (supuesto) y ΔT_ml = 47,3 K, A ≈ 23 m² y Cp ≈ 37 000 USD.
- **Fuente:** Balance del lado agua con IF97 (`iapws`) y ΔT_ml a mano. U es un supuesto: solo fija el orden de magnitud.
- **Gravedad:** alta · **Estado:** confirmado
- **Reproducción:**

```bash
python -W ignore - <<'E'
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/cw_loop.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
import math;from iapws import IAPWS97 as W
h=lambda t:W(T=t+273.15,P=.4).h
t=S['S-cwwarm']['temperature_C'];q=S['S-cw-p']['mass_flow']/31536*(h(t)-h(28));a,b=120-t,60-28;lm=(a-b)/math.log(a/b)
print(B['E-101']['S'],Q['E-101']['CBM USD (2024)'],r['economics']['capex']['zero_cost_blocks']);print('Q',q,'LMTD',lm,'A',q*1000/300/lm)
E
```

### G6-06 El «multiefecto» no aprovecha el calor entre efectos

- **Ejemplo:** desal
- **Corriente o equipo:** EV-101, EV-102, EV-103
- **Valor actual:** Cada efecto se calienta con vapor vivo LP (19,3 + 17,9 + 14,8 kW) más 5,1 kW del precalentador. GOR = 0,91 (calor latente del destilado / calor aportado): menos de 1, como un solo efecto.
- **Valor esperado:** El vapor de EV-101 cede 18,5 kW al condensar y EV-102 pide 17,9; el de EV-102 cede 18,7 y EV-103 pide 14,8. Solo EV-101 y el precalentador necesitan vapor externo: 24,5 kW, GOR ≈ 2,1.
- **Fuente:** h_fg de IF97 (`iapws`) a 0,312 y 0,199 bar. El ejemplo se presenta como MED multiefecto.
- **Gravedad:** alta · **Estado:** confirmado
- **Reproducción:**

```bash
python -W ignore - <<'E'
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/desal.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
from iapws import IAPWS97 as W
fg=lambda p:W(P=p/10,x=1).h-W(P=p/10,x=0).h
ev=[B[n]['duty_kW'] for n in('E-101','EV-101','EV-102','EV-103')];d=[S[n] for n in('S-dist1','S-dist2','S-dist3')]
c=[s['mass_flow']/31536*fg(s['pressure_bar']) for s in d]
print(ev,c,'GOR',sum(c)/sum(ev),'GOR con reuso',sum(c)/(ev[0]+ev[1]),[u[1] for u in r['costing']['utilities_summary']])
E
```

### G6-07 Generadores de vapor que pagan vapor

- **Ejemplo:** boiler_ft, rankine, nuclear
- **Corriente o equipo:** B-101, B-101, GV-101
- **Valor actual:** steam_MP por 1 002 216 USD/año en boiler_ft; steam_HP en rankine; steam_MP en nuclear, que a 12 bar condensa a 188 °C, para generar vapor a 280 °C.
- **Valor esperado:** Combustible, o ningún servicio si ya se declara aparte.
- **Fuente:** Imposible por nivel térmico (nuclear) y contradictorio por definición (los demás).
- **Gravedad:** alta · **Estado:** confirmado; ya conocido, lo resuelve el PR #194
- **Reproducción:**

```bash
python -W ignore - <<'E'
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/boiler_ft.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
print([(u['name'],u['flowrate']*u['price_usd_per_unit']) for u in r['costing']['utilities']])
for k in('boiler_ft','rankine','nuclear'):print(k,[(u[0],u[1],round(u[3],1)) for u in se.simulate(json.load(open(f'data/examples/{k}.json')),run_economics=True)['costing']['utilities_summary'] if 'steam' in u[1]])
E
```

## Hallazgos confirmados: gravedad media

### G6-08 La torre de tiro natural se dimensiona con el caudal de aire, no con el de agua

- **Ejemplo:** cw_natural (y `cw_loop`)
- **Corriente o equipo:** CT-301, CT-101
- **Valor actual:** `size_cooling_tower` toma la entrada de mayor caudal, que es el aire (8,0 Mt/año, 25 → 33 °C), y le aplica el Cp del agua: 8,48 MW, que sube a S_min = 10 MW. En `cw_loop` pasa lo mismo, oculto por el piso de 1 MW.
- **Valor esperado:** Carga del agua: 5,6 Mt/año de 43 a 27 °C = 11,9 MW. El Cp pasa de 1,29 a 1,47 M USD (+13 %) y el CBM de 4,53 a 5,14 M USD.
- **Fuente:** m·Cp·ΔT del agua a mano. Aparte, el balance global de la torre cierra: 12,33 MW lado agua (IF97) contra 12,31 MW lado aire húmedo (CoolProp).
- **Gravedad:** media · **Estado:** confirmado
- **Reproducción:**

```bash
python -W ignore - <<'E'
import examples_registry as er,flowsheet_solver as F,equipment_sizing as es,equipment_costs as ec
fs=er.load_example('cw_natural');F.solve(fs)
b=next(b for b in fs.blocks.values() if b.name=='CT-301');q=5.6e6/31536*4.18*(43-27)/1000
print(b.S,es.size_cooling_tower(b,fs),q)
print([ec.purchased_cost(b.eq_type,s,year_target=2023)['Cp_target'] for s in(10,q)])
E
```

### G6-09 El horno paga el combustible dos veces

- **Ejemplo:** cement, glass
- **Corriente o equipo:** FH-101 y R-101; F-GLASS
- **Valor actual:** cement: 120 t de coque + biomasa en `opex_extras` (19 200 USD/año) más 26,9 t de fuel gas automático (8 084). glass: 180 t de gas natural (32 400) más 37,1 t de fuel gas automático (11 125), con dos precios distintos del gas (180 y 300 USD/t).
- **Valor esperado:** Un solo cobro. El CUT baja 8 084 USD/año (34 %) en cement y 11 125 en glass.
- **Fuente:** Balance: 120 t de coque a 29 GJ/t (supuesto) son 3 480 GJ y el modelo pide 2 860 GJ/año de calor: el combustible manual ya cubre la carga. Mismo defecto que el PR #194 corrige en rankine e industrial, pero **ese PR no toca cement ni glass**.
- **Gravedad:** media · **Estado:** confirmado
- **Reproducción:**

```bash
python -W ignore - <<'E'
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/cement.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
for k in('cement','glass'):
    d=json.load(open(f'data/examples/{k}.json'));r=se.simulate(d,run_economics=True)
    print(k,[(x['name'],x['flowrate']*x['price_usd_per_unit']) for x in d['opex_extras']],[(u['name'],u['flowrate']*u['price_usd_per_unit']) for u in r['costing']['utilities']],r['economics']['opex_usd_yr']['cut'])
E
```

### G6-10 La electricidad de las turbinas de `rankine` y `nuclear` no se acredita

- **Ejemplo:** rankine, nuclear
- **Corriente o equipo:** TUR-101
- **Valor actual:** Potencia calculada: 2,653 y 2,101 kW, correcta contra IF97, pero no hay fila de electricidad generada y el ingreso es 0. `heat_source_locked = true` con `heat_source` vacío anula el servicio. En `steam_turbine`, con el mismo tipo de equipo, sí aparece.
- **Valor esperado:** 21 379 y 16 931 kWh/año (1 710 y 1 354 USD/año, con el η de generador 0,92 del repo).
- **Fuente:** `iapws`: w = 0,75·Δh_s·0,95. ANALISIS_GRUPO6 dice que la turbina es un «floating head» y que «no computa potencia de eje»: ya no es cierto.
- **Gravedad:** media · **Estado:** confirmado
- **Reproducción:**

```bash
python -W ignore - <<'E'
import json,simulate_engine as se;from iapws import IAPWS97 as W
for k,T in(('rankine',723.15),('nuclear',553.15)):
    r=se.simulate(json.load(open(f'data/examples/{k}.json')),run_economics=True)
    a=W(T=T,P=6);w=100/31536*.75*.95*(a.h-W(P=.01,s=a.s).h);d=[b['duty_kW'] for b in r['blocks'] if b['name']=='TUR-101'][0]
    print(k,d,w,-d*.92*8760,r['economics']['opex_usd_yr']['revenue'],[u['name'] for u in r['costing']['utilities']])
E
```

### G6-11 Condensador «air cooler» que paga agua de enfriamiento, y la paga dos veces

- **Ejemplo:** rankine, nuclear
- **Corriente o equipo:** CON-101
- **Valor actual:** Tipo `Heat exch. — air cooler`, pero lleva 50 000 t/año de agua manual (2 500 USD) más 1 432 / 1 232 t/año automáticas (429 / 370 USD). El caudal manual da ΔT = 1,1 K en rankine.
- **Valor esperado:** Un aerocondensador no usa agua. Si es condensador de superficie, 7,15 kW con ΔT = 15 K piden 3 596 t/año, no 50 000.
- **Fuente:** Balance Q = m·Cp·ΔT; duty comprobado con IF97 (7,149 kW). El PR #194 deja este doble cobro (su CUT de 5 950 aún incluye 2 500 + 429).
- **Gravedad:** media · **Estado:** confirmado
- **Reproducción:**

```bash
python -W ignore - <<'E'
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/rankine.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
q=-B['CON-101']['duty_kW'];print(Q['CON-101']['Type'],q,'t/a a 15 K',q*31536/4.18/15,'dT con 50000 t',q*31536/50000/4.18)
print([u for u in r['costing']['utilities'] if 'Cooling' in u['name']])
E
```

### G6-12 Líquidos más fríos que el vapor con el que salen, y a más presión

- **Ejemplo:** desal
- **Corriente o equipo:** S-mid1, S-mid2 (contra S-dist1, S-dist2) y S-brine
- **Valor actual:** EV-101 entrega vapor a 70 °C y 0,312 bar y líquido a 65 °C y 1,013 bar; EV-102, 60 °C y 55 °C. La presión del líquido sube de 0,12–0,31 a 1,013 bar sin bomba.
- **Valor esperado:** Líquido y vapor del mismo efecto salen a la misma presión, y la salmuera a T ≥ T_sat (70,0 y 60,0 °C más la elevación ebulloscópica).
- **Fuente:** T_sat de IF97: 70,00 °C a 0,312 bar y 59,95 °C a 0,199 bar.
- **Gravedad:** media · **Estado:** confirmado
- **Reproducción:**

```bash
python -W ignore - <<'E'
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/desal.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
from iapws import IAPWS97 as W
for v,l in(('S-dist1','S-mid1'),('S-dist2','S-mid2'),('S-dist3','S-brine')):
    print(v,S[v]['temperature_C'],S[v]['pressure_bar'],'Tsat',W(P=S[v]['pressure_bar']/10,x=0).T-273.15,'|',l,S[l]['temperature_C'],S[l]['pressure_bar'])
E
```

### G6-13 El destilado nunca se condensa y el tanque acumula

- **Ejemplo:** desal
- **Corriente o equipo:** TK-003
- **Valor actual:** Entran 700 t/año de vapor a 0,12–0,31 bar y no sale nada; duty = 0. Se vende como agua lo que el modelo deja como vapor al vacío.
- **Valor esperado:** Condensación del último efecto (15,1 kW para el vapor de EV-103) y una corriente líquida de salida de 700 t/año.
- **Fuente:** Balance de masa del bloque y h_fg de IF97.
- **Gravedad:** media · **Estado:** confirmado
- **Reproducción:**

```bash
python -W ignore - <<'E'
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/desal.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
i=B['TK-003']['id'];print('entra',sum(s['mass_flow'] for s in r['streams'] if s['dst']==i),'sale',sum(s['mass_flow'] for s in r['streams'] if s['src']==i),'duty',B['TK-003']['duty_kW'],[s['phase'] for s in r['streams'] if s['dst']==i])
from iapws import IAPWS97 as W
print(200/31536*(W(P=.0123,x=1).h-W(P=.0123,x=0).h))
E
```

### G6-14 Equipos con capacidad fijada muy por encima de la carga calculada

- **Ejemplo:** cement, air_sep, rankine, nuclear, water_treat, desal
- **Corriente o equipo:** FH-101, K-101, B-101, TUR-101, P-101
- **Valor actual:** FH-101: 8 000 kW para 23,3 kW (343×). K-101: 800 kW para 7,8 kW (103×). B-101: 10 kg/s para 0,00317 kg/s (3 154×). TUR-101: 150 kW para 2,65 kW (57×) y 2,10 kW (71×). El ISBL no corresponde al caudal del ejemplo.
- **Valor esperado:** S coherente con la carga (con el mínimo de su correlación), o caudal de la escala que sugiere el equipo.
- **Fuente:** Cociente S/carga. ANALISIS_GRUPO6 ya admite «sub-escala» en cement y air_sep; no lo dice de rankine ni nuclear, y llama «honesto» al ISBL de rankine.
- **Gravedad:** media · **Estado:** confirmado; ya conocido en parte (ANALISIS_GRUPO6)
- **Reproducción:**

```bash
python -W ignore - <<'E'
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/cement.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
for k,n in(('cement','FH-101'),('air_sep','K-101'),('rankine','TUR-101'),('nuclear','TUR-101')):
    r=se.simulate(json.load(open(f'data/examples/{k}.json')));b=next(b for b in r['blocks'] if b['name']==n);print(k,n,b['S'],b['duty_kW'],b['S']/abs(b['duty_kW']))
print('rankine B-101',10/(100/31536))
E
```

### G6-15 El aire atmosférico se compra a 1 USD/t

- **Ejemplo:** cw_loop
- **Corriente o equipo:** S-air
- **Valor actual:** 200 000 t/año × 1 USD/t = 200 000 USD/año en materias primas: la mitad del margen bruto del aceite (400 000 USD/año).
- **Valor esperado:** 0 USD, como en `cw_natural` (S-natural-air) y `air_sep` (S-aire). El ventilador ya paga su electricidad.
- **Fuente:** Coherencia interna: ANALISIS_GRUPO6 dice «el aire es feed gratis (correcto)».
- **Gravedad:** media · **Estado:** confirmado
- **Reproducción:**

```bash
python -W ignore - <<'E'
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/cw_loop.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
fs=json.load(open('data/examples/cw_loop.json'));st=fs['streams'];st=st.values() if isinstance(st,dict) else st
print([(s['name'],s['mass_flow'],s['price_usd_per_tm'],s['mass_flow']*s['price_usd_per_tm']) for s in st if s['name']=='S-air'],r['economics']['opex_usd_yr'])
E
```

### G6-16 El separador isotermo de `cement` cede 7,7 kW que el calcinador paga

- **Ejemplo:** cement
- **Corriente o equipo:** R-101 y V-101 (S-calciner-out)
- **Valor actual:** V-101 tiene duty −7,75 kW aunque todo entra y sale a 900 °C. La mezcla bifásica se evalúa con 43 % de «vapor» repartido entre todas las especies, lo que cambia la entalpía del CO₂: R-101 = 67,48 kW.
- **Valor esperado:** V-101 = 0 y R-101 = 59,73 kW (−11,5 %, también en su fuel gas). El total FH + R + V no cambia (83,04 kW) y coincide con el balance de Hess hecho a mano (83,0 kW).
- **Fuente:** Entalpía por especie del propio repo: 1 209,9 kJ/kg como mezcla bifásica contra 965,5 kJ/kg con sólido y CO₂ gas. Hess: ΔH_r 1 781 kJ/kg (el del ejemplo; las entalpías de formación de `chemicals` dan 1 791), CaO 795,8 kJ/kg y CO₂ 976,3 kJ/kg de 25 a 900 °C, Shomate de NIST [F4].
- **Gravedad:** media · **Estado:** confirmado
- **Reproducción:**

```bash
python -W ignore - <<'E'
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/cement.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
from stream_enthalpy import specific_enthalpy_kJ_kg as h
m=1000/31536;s=S['S-calciner-out'];a=h(s['composition'],900,'two_phase',.43);z=S['S-lime-hot'];b=h(z['composition'],900,'liquid')*z['mass_flow']/1000+h({'co2':1.0},900,'gas')*S['S-CO2-emit']['mass_flow']/1000
print(B['R-101']['duty_kW'],B['V-101']['duty_kW'],(b-a)*m,B['R-101']['duty_kW']+B['V-101']['duty_kW'])
print('total',sum(B[n]['duty_kW'] for n in('FH-101','R-101','V-101')),'Hess',m*(.98*1781+.02*735+.98*(.56029*795.8+.43971*976.3)))
E
```

### G6-17 Calor de fusión del vidrio 1,8 veces el teórico

- **Ejemplo:** glass
- **Corriente o equipo:** F-GLASS horno de fusión (heat_of_reaction = 2 200 kJ/kg)
- **Valor actual:** 124,9 kW para 880 t/año = 4 476 kJ/kg de vidrio de calor útil. Los 2 200 kJ/kg de carga se suman a la entalpía sensible hasta 1 500 °C; por su magnitud, es probable que ya la incluyan. Como el repo aplica además η = 0,85, el combustible sale a 5 266 kJ/kg.
- **Valor esperado:** 2,16 MMBtu/ton = 2 512 kJ/kg de vidrio plano (mínimo termodinámico de fusión y refinado). Otra fuente: 2 400–2 450 kJ/kg para flotado sin casco. El consumo típico real, 6,19 MMBtu/ton = 7 199 kJ/kg, incluye las pérdidas del horno.
- **Fuente:** DOE, *Bandwidth Study… U.S. Glass Manufacturing* (2017), tabla A1-1, p. 36 (PDF p. 52), documento abierto [F5]; Deng et al. [F6], leído en resultado de búsqueda. El ejemplo declara el 2 200 «parámetro empírico no validado»: es un supuesto declarado, aquí con su magnitud.
- **Gravedad:** media · **Estado:** confirmado; supuesto declarado (D3, AUDITORIA_PROCESOS)
- **Reproducción:**

```bash
python -W ignore - <<'E'
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/glass.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
q=B['F-GLASS horno de fusión']['duty_kW'];m=S['S-melt']['mass_flow'];k=q*31536/m;tm=2.16*1055.056/.90718474;print(k,k/.85,'kJ/kg; teorico',tm,'veces',k/tm)
E
```

### G6-18 La mezcla no da un vidrio sodocálcico típico

- **Ejemplo:** glass
- **Corriente o equipo:** S-silica, S-soda, S-lime
- **Valor actual:** 720/140/140 t de SiO₂/Na₂CO₃/CaCO₃ dan 81,8 % SiO₂, 9,3 % Na₂O y 8,9 % CaO.
- **Valor esperado:** 66–75 % SiO₂, 10–20 % Na₂O y 5–15 % CaO: sobra sílice y falta sosa.
- **Fuente:** Estequiometría a mano; rango básico en la patente US7435696B2 [F7], leído en resultado de búsqueda.
- **Gravedad:** media · **Estado:** confirmado
- **Reproducción:**

```bash
python - <<'E'
s=720;n=140*61.979/105.988;c=140*56.077/100.087;t=s+n+c
print(t,[round(100*x/t,1) for x in(s,n,c)])
E
```

### G6-19 Un aerorrefrigerador que genera vapor de media presión

- **Ejemplo:** glass
- **Corriente o equipo:** E-101
- **Valor actual:** Tipo `air cooler` con `heat_source = bfw_to_steam_MP`: enfría vidrio de 1 500 a 200 °C y acredita 568,5 t/año de vapor (14 213 USD/año), a costo de aerorrefrigerador (CBM 0,33 M).
- **Valor esperado:** Servicio coherente con el equipo: aire y sin crédito, o un equipo de recuperación con agua de caldera.
- **Fuente:** Contradicción interna entre tipo de equipo y servicio.
- **Gravedad:** media · **Estado:** confirmado
- **Reproducción:**

```bash
python -W ignore - <<'E'
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/glass.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
print(Q['E-101']['Type'],Q['E-101']['Heat source'],[u for u in r['costing']['utilities_summary'] if u[0]=='E-101'])
E
```

### G6-20 Acero al carbono a −183 °C

- **Ejemplo:** air_sep
- **Corriente o equipo:** E-102 licuefacción externa, CB-101 doble columna agregada
- **Valor actual:** Material CS (por defecto) y F_M = 1,0 con corrientes de −183 a −198 °C.
- **Valor esperado:** Acero inoxidable austenítico, con F_M > 1. La tabla citada limita el tubo de acero al carbono grado 1 a −30 °F (−34 °C) y el 9 % Ni a −320 °F (−196 °C), así que S-N2-liquido, a −198 °C, queda fuera de ambos.
- **Fuente:** 46 CFR 56.50-105, tabla 2 [F8], leído en resultado de búsqueda. Es una norma naval de tuberías: sirve como límite de material, no como código de la planta.
- **Gravedad:** media · **Estado:** confirmado
- **Reproducción:**

```bash
python -W ignore - <<'E'
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/air_sep.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
print([(n,Q[n]['Material'],Q[n]['FM'],Q[n]['T_op [°C]']) for n in Q if 'E-102' in n or 'CB-101' in n],[(n,S[n]['temperature_C']) for n in('S-cryo','S-N2-liquido','S-O2-liquido')])
E
```

### G6-21 Electricidad y concentración de lodos fuera de orden

- **Ejemplo:** water_treat
- **Corriente o equipo:** opex_extras «Energía eléctrica»; S-lodos
- **Valor actual:** 80 000 kWh para 1 000 t/año = 80 kWh/m³ (cantidad rotulada en «tm»; en desal pasa igual). S-lodos con 49,8 % de sólidos.
- **Valor esperado:** 0,25–0,7 kWh/m³, más de 100 veces menos. Lodos de decantador: 0,1–4 % de sólidos.
- **Fuente:** Energía: *Energies* 18(5):1086 [F9]. Lodos: Virginia Tech, Bulletin 77 (1975) [F10]. Ambos leídos en resultados de búsqueda.
- **Gravedad:** media · **Estado:** confirmado
- **Reproducción:**

```bash
python -W ignore - <<'E'
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/water_treat.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
x=json.load(open('data/examples/water_treat.json'))['opex_extras'];v=S['S-cruda']['mass_flow']
for e in x:print(e['name'],e['units'],e['flowrate']/v,'por t')
print(S['S-lodos']['mass_flow'],S['S-lodos']['composition'])
E
```

### G6-22 Caldera pirotubular: fase, presión y calor incompatibles

- **Ejemplo:** boiler_ft
- **Corriente o equipo:** S-bfw, S-steam, B-101
- **Valor actual:** S-steam «vapor» a 155,3 °C y 10,013 bar (T_sat 179,9 °C); S-bfw líquida a 105 °C y 1,013 bar (hierve a 100,0 °C); duty fijado en 6 000 kW.
- **Valor esperado:** 179,9 °C a esa presión (o 5,48 bar a 155,3 °C) y 6 668 kW para vaporizar 90 000 t/año.
- **Fuente:** IF97 (`iapws`).
- **Gravedad:** media · **Estado:** confirmado; ya conocido (D3, A2, PR #197: decisión pendiente de Karma)
- **Reproducción:**

```bash
python -W ignore - <<'E'
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/boiler_ft.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
from iapws import IAPWS97 as W
print([(s['name'],s['temperature_C'],s['pressure_bar'],s['phase']) for s in r['streams']]);print(W(P=1.0013,x=0).T-273.15,W(T=428.45,x=0).P*10,90000/31536*(W(P=1.0013,x=1).h-W(T=378.15,P=1.0013).h))
E
```

### G6-23 Compresor axial costeado a 3 000 kW cuando pide 3 490

- **Ejemplo:** axial_compressor
- **Corriente o equipo:** K-101
- **Valor actual:** S = 3 000 kW (tope de la correlación), CBM 3,26 M USD.
- **Valor esperado:** S = 3 490 kW; con la regla de 0,6 que propone el PR, CBM ≈ 3,57 M USD.
- **Fuente:** Cálculo propio de la regla de 0,6.
- **Gravedad:** media · **Estado:** confirmado; ya conocido, lo resuelve el PR #192
- **Reproducción:**

```bash
python -W ignore - <<'E'
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/axial_compressor.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
print(B['K-101']['S'],B['K-101']['duty_kW'],Q['K-101']['CBM USD (2024)'],Q['K-101']['CBM USD (2024)']*(B['K-101']['duty_kW']/3000)**.6)
E
```

## Hallazgos confirmados: gravedad baja

### G6-24 Precio de la cal bajo

- **Ejemplo:** cement
- **Corriente o equipo:** S-quicklime
- **Valor actual:** 85 USD/t.
- **Valor esperado:** 131–190 USD/t en la edición 2025 del USGS (columnas 2020–2024) y hasta ≈260 en la de 2026. Con 190, el ingreso pasa de 48 373 a 108 127 USD/año; sigue inviable.
- **Fuente:** USGS Mineral Commodity Summaries, Lime, fila «quicklime, at plant» [F11, F12], leída en resultados de búsqueda sin encabezados de año: la asignación es por orden de columnas.
- **Gravedad:** baja · **Estado:** confirmado
- **Reproducción:**

```bash
python -W ignore - <<'E'
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/cement.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
m=S['S-quicklime']['mass_flow'];print(m*85,m*190,r['economics']['opex_usd_yr']['revenue'])
E
```

### G6-25 Cp de la caliza constante

- **Ejemplo:** cement
- **Corriente o equipo:** FH-101
- **Valor actual:** 0,84 kJ/kg·K fijo: 735 kJ/kg de 25 a 900 °C, 23,3 kW.
- **Valor esperado:** 1,11 kJ/kg·K de media de 25 a 759 °C, dentro del rango del dato: 816 kJ/kg contra 617 del modelo (+32 %). Extrapolado a 900 °C: 1 008 kJ/kg y 32 kW. Afecta el reparto entre FH-101 y R-101; el total por Hess casi no cambia, porque la conversión es del 98 %.
- **Fuente:** Correlación de Perry (método PERRY151 de la biblioteca `thermo`, 273–1 033 K). D3.3 corrigió CaO, no CaCO₃.
- **Gravedad:** baja · **Estado:** confirmado
- **Reproducción:**

```bash
python -W ignore - <<'E'
from thermo import HeatCapacitySolid;from scipy.integrate import quad
from stream_enthalpy import specific_enthalpy_kJ_kg as h
c=HeatCapacitySolid(CASRN='471-34-1');g=lambda T:c.calculate(T,'PERRY151')/100.087
for t in(759,900):
    q=quad(g,298.15,t+273.15)[0];print(t,h({'limestone':1.0},t,'solid'),q,q*1000/31536)
E
```

### G6-26 El γ de 1,23 se aplica al aceite que solo pasa por la planta

- **Ejemplo:** cw_loop
- **Corriente o equipo:** econ_overrides (vacío)
- **Valor actual:** NPV −73,3 M USD. El recargo del 23 % cae sobre 48,2 M USD/año de materias primas, de los que 48,0 M son gasóleo que solo se enfría: 11,1 M USD/año.
- **Valor esperado:** γ sectorial (1,05–1,10, el rango que ya usa el repo) o contabilizar solo el servicio de enfriamiento.
- **Fuente:** 0,23 × CRM. Es la categoría 1 de la taxonomía de ANALISIS_GRUPO6 («γ sectorial mal aplicado»), documento que no cubre cw_loop.
- **Gravedad:** baja · **Estado:** confirmado
- **Reproducción:**

```bash
python -W ignore - <<'E'
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/cw_loop.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
import econ_defaults as ed
e=r['economics'];print(ed.get_com_coeffs().get('gamma_variable'),.23*e['opex_usd_yr']['crm'],e['com']['COM_d_usd_yr'],e['NPV_usd'],e['inputs']['com_gamma'])
E
```

### G6-27 Números y descripciones de ANALISIS_GRUPO6 que ya no salen

- **Ejemplo:** los 7 de ANALISIS_GRUPO6
- **Corriente o equipo:** tabla de resultados
- **Valor actual:** ISBL de hoy (M USD): glass 5,44; air_sep 2,27; cement 3,96; water_treat 5,34; desal 7,57; nuclear 2,02; rankine 7,04. NPV: glass −12,5; rankine −19,8.
- **Valor esperado:** El documento dice 1,15; 2,86; 4,18; 6,06; 7,87; 1,69; 271,9 (6,69 tras su corrección), con NPV de −3,6 y −574. «glass ×100 da +110,7 M» sale hoy +103,4 M, con el horno aún en 30 kW para 12,5 MW y el combustible manual sin escalar: no prueba viabilidad a escala industrial.
- **Fuente:** Ejecución de main en eda2553. Los 7 veredictos (INVIABLE) no cambian. También quedó viejo «cement: 560 tm/yr clínker»: el ejemplo declara que es cal, no clínker.
- **Gravedad:** baja · **Estado:** confirmado
- **Reproducción:**

```bash
python -W ignore - <<'E'
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/glass.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
for k in 'glass air_sep cement water_treat desal nuclear rankine'.split():
    r=se.simulate(json.load(open(f'data/examples/{k}.json')),run_economics=True);print(k,r['summary']['ISBL'],round(r['economics']['NPV_usd']),r['economics']['veredicto'])
d=json.load(open('data/examples/glass.json'))
for s in d['streams'].values():
    if s.get('mass_flow_locked'):s['mass_flow']*=100
r=se.simulate(d,run_economics=True);print('x100',r['economics']['NPV_usd'],r['summary']['ISBL'],[(b['S'],b['duty_kW']) for b in r['blocks'] if 'GLASS' in b['name']])
E
```

### G6-28 El calor del interenfriador no tiene servicio

- **Ejemplo:** air_sep
- **Corriente o equipo:** K-101
- **Valor actual:** Consume 7,76 kW y el aire solo gana 3,63 kW (dos etapas con interenfriado). El calor del interenfriador no aparece en la tabla de servicios.
- **Valor esperado:** ≈3,7 kW de agua de enfriamiento. La T de descarga, 138,8 °C, es coherente con dos etapas; una sola daría 284 °C.
- **Fuente:** Primera ley con entalpías de CoolProp. El solver ya calcula ese calor (`_q_intercool_kW`); solo falta cobrarlo.
- **Gravedad:** baja · **Estado:** confirmado
- **Reproducción:**

```bash
python -W ignore - <<'E'
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/air_sep.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
from CoolProp.CoolProp import PropsSI as P
m=1000/31536;w=B['K-101']['duty_kW'];g=m*(P('H','T',S['S-HP']['temperature_C']+273.15,'P',6e5,'Air')-P('H','T',298.15,'P',101300,'Air'))/1e3
print(w,g,'interenfriador',w*.95-g);print([u[:2] for u in r['costing']['utilities_summary']])
E
```

### G6-29 Bombas sin salto de presión

- **Ejemplo:** water_treat, desal
- **Corriente o equipo:** P-101
- **Valor actual:** ΔP = 0 y duty = 0, con S = 10 kW y costo de 25 722 USD; la electricidad se declara aparte a mano.
- **Valor esperado:** ΔP que cubra la planta, o quitar el bloque.
- **Fuente:** Lectura directa de las corrientes.
- **Gravedad:** baja · **Estado:** confirmado
- **Reproducción:**

```bash
python -W ignore - <<'E'
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/desal.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
for k,a,b in(('desal','S-seawater','S-seawater-b'),('water_treat','S-cruda','S-cruda-b')):
    r=se.simulate(json.load(open(f'data/examples/{k}.json')),run_economics=True);S={s['name']:s for s in r['streams']};p=[x for x in r['blocks'] if x['name']=='P-101'][0]
    print(k,S[a]['pressure_bar'],S[b]['pressure_bar'],p['duty_kW'],p['S'],[e['CBM USD (2024)'] for e in r['costing']['equipment'] if e['Tag']=='P-101'])
E
```

### G6-30 Salida de la bomba y ΔP inconsistentes en los ciclos

- **Ejemplo:** rankine, nuclear
- **Corriente o equipo:** P-101 (S-HP), TUR-101
- **Valor actual:** S-HP fijada a 30 °C: el agua gana 0,083 kW, pero la bomba aporta 0,025 kW. En nuclear, `delta_p_bar` = −69,9 con caída real de −59,9 bar.
- **Valor esperado:** T de salida adiabática ≈25,6 °C; ΔP = −59,9. Efecto: 0,6–0,7 % del calor del generador de vapor.
- **Fuente:** IF97 (`iapws`).
- **Gravedad:** baja · **Estado:** confirmado
- **Reproducción:**

```bash
python -W ignore - <<'E'
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/nuclear.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
from iapws import IAPWS97 as W
m=100/31536;a=W(T=298.15,P=.1013);print(m*(W(T=303.15,P=6).h-a.h),B['P-101']['duty_kW'],W(P=6,h=a.h+B['P-101']['duty_kW']/m).T-273.15)
d=json.load(open('data/examples/nuclear.json'))['blocks'];print([b['delta_p_bar'] for b in(d.values() if isinstance(d,dict) else d) if b['name']=='TUR-101'],S['S-exp']['pressure_bar']-S['S-steam']['pressure_bar'])
E
```

### G6-31 Sólidos declarados líquidos

- **Ejemplo:** cement, glass
- **Corriente o equipo:** S-caliza, S-1, S-lime-hot, S-quicklime; S-batch, S-glass
- **Valor actual:** Caliza y cal (25 a 900 °C), mezcla cruda (25 °C) y vidrio a 200 °C con fase `liquid`.
- **Valor esperado:** `solid`, como ya usan S-silica, S-soda y S-lime. No cambia las entalpías de hoy (el repo usa el mismo Cp), sí el informe y cualquier cálculo hidráulico.
- **Fuente:** Contradicción interna: tres corrientes sólidas a 25 °C se mezclan sin calor y salen «líquidas» a 25 °C.
- **Gravedad:** baja · **Estado:** confirmado
- **Reproducción:**

```bash
python -W ignore - <<'E'
import json,simulate_engine as se
r=se.simulate(json.load(open('data/examples/glass.json')),run_economics=True)
S={s['name']:s for s in r['streams']};B={b['name']:b for b in r['blocks']};Q={e['Tag']:e for e in r['costing']['equipment']}
print([(n,S[n]['temperature_C'],S[n]['phase']) for n in('S-silica','S-batch','S-glass')]);r=se.simulate(json.load(open('data/examples/cement.json')));print([(s['name'],s['temperature_C'],s['phase']) for s in r['streams']])
E
```

## No confirmados

| Ejemplo | Corriente o equipo | Valor actual | Por qué llama la atención | Qué falta |
|---|---|---|---|---|
| cw_loop | S-cwwarm | 53,2 °C de retorno | Las guías suelen limitar el retorno a 45–50 °C por incrustación | Solo se hallaron foros de ingeniería; falta una guía formal |
| nuclear | S-exp | Título 0,801 (19,9 % de humedad) en una sola expansión, sin separador-recalentador | Las plantas PWR reales lo llevan entre las turbinas de alta y baja presión | Un límite numérico de humedad con fuente. El buscador solo dio patentes sin límite de diseño |
| water_treat | Alumbre y cloro | 2 000 mg/L y 500 mg/L (G6-21 muestra las cantidades) | De memoria, sin verificar: 10–100 mg/L y 1–5 mg/L | Un manual de operación abierto con el rango |
| water_treat | S-retrolavado | 0,022 % del caudal, con 9 % de sólidos | Una guía de estudio secundaria da 2–5 % del caudal | Fuente primaria |
| desal | S-brine | 11,7 % de NaCl a 50 °C | Muy concentrada para MED por incrustación de sulfato de calcio | Límite de concentración con fuente |
| cw_natural | CT-301 | Tiro natural para 11,9 MW | De memoria, sin verificar: se usa en cargas mucho mayores | Rango económico con fuente |
| cement | R-101, E-101 | Material CS a 900 °C con F_M = 1,0 | Muy por encima del uso del acero al carbono | Límite de temperatura con fuente abierta |

## Supuestos declarados (no son errores)

- `air_sep`: la refrigeración criogénica está fuera de alcance y no se cobra. La electricidad del modelo (68 kWh/t de producto, solo compresión de aire) queda bajo el mínimo termodinámico de estos productos líquidos, 219 kWh/t (exergía con CoolProp; aire como N₂ y O₂, 25 °C). El costo no se puede leer como el de una planta real.
- `cement`: es calcinación de caliza, no clínker. `glass`: rendimientos másicos fijados. `cw_loop` y `cw_natural`: temperaturas de salida y caudal de aire especificados, sin modelo de Merkel.
- `rankine` y `nuclear`: ciclo abierto, con agua de reposición y salida de condensado en el borde.

## Fuentes

Documentos abiertos:

- [F4] NIST Chemistry WebBook, CO₂, fase gas, ecuación de Shomate (Chase 1998, 298–1 200 K): <https://webbook.nist.gov/cgi/cbook.cgi?ID=C124389&Mask=1>
- [F5] US DOE, *Bandwidth Study on Energy Use and Potential Energy Saving Opportunities in U.S. Glass Manufacturing* (2017), tabla A1-1, p. 36 (PDF p. 52): <https://www.energy.gov/sites/prod/files/2017/12/f46/Glass_bandwidth_study_2017.pdf>

Leídas solo en resultados de búsqueda (documento sin abrir, página no comprobada):

- [F1] GE Vernova, motores de inducción de media tensión: <https://www.gevernova.com/power-conversion/sites/default/files/2026-03/GEA34827_C7_BCH_MV-Induction-Vertical-and-Horizontal-Motors_EN_20260325_Rev2%20WEB.pdf>
- [F2] ABB, *Large AC GPM*: <https://library.e.abb.com/public/82a7807764fd4756a74a69c5431be17d/9AKK106719_LAC_GPM_EN_LAM_1115_WEB.pdf>
- [F3] Tabla térmica y eléctrica de MSF y MED: <https://pmc.ncbi.nlm.nih.gov/articles/PMC7600958/>
- [F6] Deng, Wakelin, Kilinc y Bingham, *Int. J. Applied Glass Science*, doi 10.1111/ijag.16691: <https://shura.shu.ac.uk/34285/1/ijag.16691.pdf>
- [F7] Patente US7435696B2: <https://patents.google.com/patent/US7435696B2/en>
- [F8] 46 CFR 56.50-105: <https://www.ecfr.gov/current/title-46/chapter-I/subchapter-F/part-56/subpart-56.50/section-56.50-105>
- [F9] *Energies* 18(5):1086: <https://www.mdpi.com/1996-1073/18/5/1086>
- [F10] Virginia Water Resources Research Center, Bulletin 77 (1975): <https://vtechworks.lib.vt.edu/server/api/core/bitstreams/9b9e2737-2f41-401e-afb2-33f30471db89/content>
- [F11] USGS, Lime, MCS 2025: <https://pubs.usgs.gov/periodicals/mcs2025/mcs2025-lime.pdf>
- [F12] USGS, Lime, MCS 2026: <https://pubs.usgs.gov/periodicals/mcs2026/mcs2026-lime.pdf>

Cálculo: IF97 con `iapws`, CoolProp, `thermo` y `chemicals`.

## Lo que no se revisó

- Precios de productos y materias primas distintos de la cal, y tarifas de servicios (agua, vapor, electricidad), contra mercado.
- Coeficientes de costo de las correlaciones contra el libro de Turton o Sinnott: solo rango de validez y coherencia.
- Hidráulica de tuberías, control e hidrodinámica de torres y evaporadores.
- Propiedades del gasóleo y el queroseno contra un dato medido.
- El efecto de los hallazgos G6-01 y G6-04 en ejemplos de otros grupos se listó o se sumó, pero no se analizó caso por caso.
