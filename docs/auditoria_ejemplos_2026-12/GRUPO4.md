# Auditoría de ejemplos, grupo 4: alimentaria, bioproceso y cuatro sin grupo

**Fecha:** 2026-12-25. **Versión auditada:** `main` en `eda2553`.

**Ejemplos (11):** `pasteurizer`, `pineapple`, `potato_chips`, `bread`, `beer`, `penicillin` y `leche_gloria`, que cubre `docs/ANALISIS_GRUPO4_ALIMENTARIA_BIOPROCESO.md`; y `lazo_vapor_lacteo`, `double_effect`, `agitated_blend` y `decanter`, que no están en ningún documento de grupo.

Este documento solo registra hallazgos. No se corrigió código ni ejemplos.

## 1. Resultado

Hay 34 hallazgos confirmados: 8 de gravedad alta, 16 media y 10 baja. De ellos, 25 son nuevos, 6 ya se conocían en parte y 3 ya se conocían. Otros 7 puntos quedan sin confirmar (sección 5).

- Los 11 ejemplos salen `ok`, y la masa cierra en cada bloque que tiene salida. El estado `ok` no detecta ninguno de los hallazgos de gravedad alta.
- El error de energía más grande está en `double_effect`: 2 877 kW entran a los evaporadores y no aparecen en ninguna corriente.
- Tres productos salen a temperaturas que no son de producto: el pan a 220 °C y la leche evaporada a 140 °C, porque sus enfriadores tienen duty 0, y las papas a 170 °C, sin enfriador en el diagrama.
- `lazo_vapor_lacteo` es el más sólido del grupo. Sus vapores, laminados y duty de caldera coinciden con IF97 con diferencias de hasta 0,5 %.

### Método

1. Se resolvió cada ejemplo como lo hace `simulate_engine.simulate` y se volcaron corrientes, equipos, servicios y costos.
2. Se rehicieron los balances por bloque desde las corrientes: masa total, cada componente y entalpía contra duty. En R-101 de `beer` y `bread` se comprobó la estequiometría de la fermentación.
3. Se compararon fase, temperatura y presión con IF97 cuando el componente es agua, y con las fuentes de la sección 7 en lo demás.
4. Se revisó el nivel térmico del servicio que elige el motor, las áreas y las partidas de OPEX.

**Límite del balance de energía.** La entalpía de cada corriente sale de `stream_enthalpy.py`, el mismo módulo que usa el solver. Solo el agua y el vapor se contrastaron con otra fuente (IF97).

**Gravedad.** Alta: cambia el resultado principal o viola una ley física. Media: distorsiona un equipo, un servicio o un costo. Baja: rótulo, documento o diferencia pequeña.

## 2. Resumen por ejemplo

| Ejemplo | Masa por bloque | Energía por bloque | Fases, T y P | Servicios | Costos | Hallazgos |
|---|---|---|---|---|---|---|
| `pasteurizer` | cierra | cierra | 72 °C correcto; retención de 44 h | agua a 30 °C para llegar a 4 °C | áreas unas 146 veces mayores | 06, 10, 15, 18, 20 |
| `pineapple` | cierra; dos tanques ciegos | cierra | vapores bajo saturación | nivel LP suficiente | evaporadores y tanques sobredimensionados | 09, 10, 15, 20, 23, 31 |
| `potato_chips` | cierra a 0,5 t/año; tanque ciego | sobran 5,5 kW en FR-101 | 180 °C de fritura razonable | MP con 8 K de diferencia | un tanque es el 76 % del ISBL | 08, 09, 12, 13, 15, 20 |
| `bread` | cierra; tanque ciego | cierra | pan a 220 °C | vapor más frío que el horno, más gas | 0,30 M USD en un enfriador sin duty | 03, 04, 07, 09, 10, 14, 19, 20 |
| `beer` | cierra; tanque ciego | cierra con el calor de reacción de R007 | CO₂ disuelto en exceso | refrigerante, correcto para 4 °C | sin otro hallazgo | 09, 10, 14, 15, 20, 30 |
| `penicillin` | cierra | 0,13 kW sin origen en P-101 y 0,12 en REC-101 (24 → 25 °C) | sin otro hallazgo | refrigera lo que calentó la bomba | partidas de otro alcance | 10, 15, 20, 21, 27, 28, 29 |
| `leche_gloria` | cierra | cierra, salvo el trabajo de bombas (A2.3) | vacío de los evaporadores correcto; evaporada a 140 °C | agua a 30 °C para 4 y 12 °C | vapor cobrado dos veces | 05, 06, 10, 11, 15, 20, 25, 26, 29 |
| `lazo_vapor_lacteo` | cierra | cierra, salvo 0,08 kW en P-101 (A2.3) | coincide con IF97 | la caldera compra vapor | tamaños mínimos, declarados como supuesto | 24, 34 |
| `double_effect` | cierra | sobran 2 877 kW | todo a 25 °C (D3.7) | sin integración entre efectos | áreas infladas por el duty | 01, 02 |
| `agitated_blend` | cierra | cierra, salvo bombas (A2.3) | correcto | falta el agitador | demostración sin precios | 16, 32 |
| `decanter` | cierra | cierra, salvo la bomba (A2.3) | agua sin benceno | correcto | alimentación gratis | 17, 22 |

Lo que se revisó y está bien, además de lo anterior:

- **Codex, leche evaporada.** S-evap tiene 26 % de sólidos y 0,12 % de grasa: cumple la categoría de leche evaporada **descremada** (mínimo 20 % de sólidos, máximo 1 % de grasa; fuente 15). No sería leche evaporada entera.
- **Vacío de `leche_gloria`.** 0,157 y 0,123 bar corresponden a la saturación a 55 y 50 °C.
- **Purga de `lazo_vapor_lacteo`.** El 5 % declarado «de memoria» queda verificado: el DOE da de 4 a 8 % del agua de alimentación (fuente 16, p. 1).
- **`lazo_vapor_lacteo` contra IF97.** Caldera 83,76 kW contra 83,82; vapor de E-107, E-102, E-101 y E-104: 51,28, 7,31, 72,01 y 6,35 kg/h contra 51,23, 7,31, 71,99 y 6,35; laminado a 165,85 y 155,68 °C, iguales; revaporizado de ST-107, 0,1253 contra 0,1247.

### `lazo_vapor_lacteo`: qué cambian los PR abiertos

- **PR #196** agrega EV-101 y EV-102 como usuarios de vapor y conecta el ramal LP. Cambian los caudales de casi todo el lazo (vapor de caldera de 133 a 812 kg/h) y el ISBL.
- **PR #198** hace que el solver calcule la alimentación de caldera (S-217) y el makeup (S-211), que hoy están escritos en el ejemplo.
- **PR #194** corrige la causa de G4-24.

Por eso no se listan como hallazgos la ausencia de los evaporadores ni los dos caudales declarados.

## 3. Índice de hallazgos confirmados

| ID | Ejemplo | Corriente o equipo | Hallazgo | Gravedad | Novedad |
|---|---|---|---|---|---|
| G4-01 | double_effect | EV-101 y EV-102 | El calor impuesto a los evaporadores es más del doble del que absorben | alta | parcialmente conocido |
| G4-02 | double_effect | S-vap1 (EV-101 → residuo) y EV-102 | El «doble efecto» no reutiliza el vapor del primer efecto | alta | parcialmente conocido |
| G4-03 | bread | S-pan-cal (salida de H-101) | El pan sale del horno a 220 °C con 46 % de agua líquida a 1 atm | alta | nuevo |
| G4-04 | bread | E-101 (aerorrefrigerador) y S-pan | El enfriador de pan no enfría | alta | nuevo |
| G4-05 | leche_gloria | E-106 y S-evap | La leche evaporada se entrega a 140 °C | alta | nuevo |
| G4-06 | pasteurizer, leche_gloria | E-102 (72 → 4 °C); E-103 (72 → 4 °C) y E-105 (85 → 12 °C) | Agua de enfriamiento de 30 °C para llegar a 4 y 12 °C | alta | nuevo |
| G4-07 | bread | H-101 | El horno se calienta con vapor más frío que el horno y además paga gas | alta | nuevo |
| G4-08 | potato_chips | S-chips y S-aceite | Papas fritas con 60 % de aceite | alta | nuevo |
| G4-09 | pineapple, potato_chips, bread, beer | TK-V1 y TK-V2; TK-VAP; TK-V; TK-102 | Tanques ciegos: el vapor y el CO₂ entran y no salen | media | nuevo |
| G4-10 | leche_gloria, pineapple, pasteurizer, bread, beer, penicillin | EV-101, EV-102, E-101 y otros | Áreas fijadas a mano muy por encima del calor que transfieren | media | parcialmente conocido |
| G4-11 | leche_gloria | `opex_extras` «Vapor de servicio (calderas)» | El vapor de la planta se cobra dos veces | media | parcialmente conocido |
| G4-12 | potato_chips | FR-101 | La freidora declara un calor de reacción que nadie usa y un duty que no cierra | media | nuevo |
| G4-13 | potato_chips | FR-101 (servicio) | Vapor MP con 8 K de diferencia sobre el aceite | media | nuevo |
| G4-14 | beer, bread | S-fermented; S-leudada | Todo el CO₂ de la fermentación viaja como líquido a 1 atm | media | nuevo |
| G4-15 | pasteurizer, pineapple, potato_chips, beer, penicillin, leche_gloria | P-101 en los cinco primeros; P-102 en `leche_gloria` | Bombas que no suben la presión ni consumen energía | media | nuevo |
| G4-16 | agitated_blend | MX-101 (Mixer — impeller, 5 kW) | El agitador no consume electricidad | media | nuevo |
| G4-17 | decanter | S-mix | Viable porque la materia prima no tiene precio | media | nuevo |
| G4-18 | pasteurizer | V-101 | Retención de 44 horas en un pasteurizador HTST | media | nuevo |
| G4-19 | bread | S-pan | Pan con más agua que la permitida | media | nuevo |
| G4-20 | los 7 alimentarios y de bioproceso | todos los equipos | Equipos en contacto con alimentos costeados en acero al carbono | media | nuevo |
| G4-21 | penicillin | S-caldo-fermentado | Caldo de penicilina muy diluido | media | nuevo |
| G4-22 | decanter | S-water | El agua decantada sale sin benceno | media | nuevo |
| G4-23 | pineapple | S-vap1, S-vap2; EV-101 y EV-102 | Vapores por debajo de su saturación y más calientes que su líquido | media | ya conocido |
| G4-24 | lazo_vapor_lacteo | B-101 | La caldera del lazo compra vapor en vez de combustible | media | ya conocido |
| G4-25 | leche_gloria | P-101 → VLV-HOM | El homogeneizador no calienta la leche | baja | parcialmente conocido |
| G4-26 | leche_gloria | S-manteq | Mantequilla con agua por encima del Codex | baja | nuevo |
| G4-27 | penicillin | S-medio-b (P-101 → E-101) | La bomba calienta 1 °C sin trabajo y el enfriador lo deshace | baja | nuevo |
| G4-28 | penicillin | `opex_extras` «Aireación estéril (oxígeno + filtrado)» | Costos de una fermentación que ya no está | baja | nuevo |
| G4-29 | penicillin, leche_gloria | `opex_extras` «Energía eléctrica…» | Electricidad rotulada en toneladas | baja | nuevo |
| G4-30 | beer | R-101 | Rendimiento de etanol sin crecimiento de levadura | baja | nuevo |
| G4-31 | pineapple | S-concentrado | Concentrado de piña por debajo del grado comercial | baja | nuevo |
| G4-32 | agitated_blend | P-102 (jarabe) | Potencia de bombas con densidad supuesta de 800 kg/m³ | baja | ya conocido |
| G4-33 | los 7 del grupo 4 | `docs/ANALISIS_GRUPO4_ALIMENTARIA_BIOPROCESO.md` | Números del análisis del grupo que ya no salen | baja | nuevo |
| G4-34 | lazo_vapor_lacteo | `docs/A4_LAZO_LACTEO.md` §2 y §5 | Dos cifras desfasadas en el documento del lazo | baja | parcialmente conocido |

## 4. Hallazgos confirmados

Cada fragmento necesita antes este preámbulo. Para reproducir un hallazgo, guarda el preámbulo y el fragmento en un mismo archivo dentro de la raíz del repo, o pégalos en `python`. Las salidas son las obtenidas al ejecutarlos en un proceso nuevo sobre `eda2553`.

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

### Gravedad alta

#### G4-01 — El calor impuesto a los evaporadores es más del doble del que absorben

- **Ejemplo:** double_effect
- **Corriente o equipo:** EV-101 y EV-102
- **Valor actual:** 3 500 y 1 700 kW (`duty_locked`); estado `ok`, 0 errores de energía
- **Valor esperado:** 1 548,5 y 774,3 kW con las corrientes del propio ejemplo: evaporar 20 000 y 10 000 t/año a 25 °C. Hay 2 877 kW que entran y no salen por ninguna corriente. El servicio y el área (duty entre 30 kW/m²) salen inflados en la misma proporción
- **Fuente:** cálculo independiente con IAPWS-IF97 (paquete `iapws`): 0,634 kg/s × h_fg(25 °C)
- **Estado:** confirmado, parcialmente conocido. Los 1 951 kW de desbalance figuran en la tabla de goldens de `docs/A2_IF97_SOLVER.md`, pero ningún documento los señala como error. La temperatura de 25 °C ya es conocida (PR #197, tarea D3.7).

```python
from iapws import IAPWS97 as W
fs,r,B,S=R('double_effect'); print(r.overall_status,len(r.energy_balance_errors))
hfg=W(T=298.15,x=1).h-W(T=298.15,x=0).h
for e,v in (('EV-101','S-vap1'),('EV-102','S-vap2')):
    print(e,'duty',B[e].duty,'dH corrientes',round(H(fs,B[e]),1),'m*hfg',round(S[v].mass_flow/31536*hfg,1))
```

Salida:

```text
ok 0
EV-101 duty 3500.0 dH corrientes 1548.5 m*hfg 1548.5
EV-102 duty 1700.0 dH corrientes 774.3 m*hfg 774.3
```

#### G4-02 — El «doble efecto» no reutiliza el vapor del primer efecto

- **Ejemplo:** double_effect
- **Corriente o equipo:** S-vap1 (EV-101 → residuo) y EV-102
- **Valor actual:** 82 723 t/año de vapor vivo (33 089 tras el factor 0,40 de integración) para evaporar 30 000 t/año: 2,76 kg/kg, y 1,10 kg/kg aun con el factor
- **Valor esperado:** El vapor del primer efecto debe calentar al segundo. Un solo efecto ya ronda 1 kg/kg, así que un doble efecto tiene que quedar claramente por debajo. Con recompresión térmica, los valores lácteos típicos son 0,33 (un efecto) y 0,25 (dos)
- **Fuente:** ONUDI 1969 y Tetra Pak, cap. 7.6 (fuentes 1 y 2)
- **Estado:** confirmado, parcialmente conocido. A8 del roadmap pide darle un lazo real, y el PR #196 declara que no modela el múltiple efecto.

```python
fs,r,B,S=R('double_effect'); v=[x for k,x in U('double_effect').items() if 'Steam' in k][0]
ev=S['S-vap1'].mass_flow+S['S-vap2'].mass_flow
print('vapor',v,'sin factor',round(v/.4),'kg/kg',round(v/ev,2),round(v/.4/ev,2),'S-vap1 rol',S['S-vap1'].role,'destino',S['S-vap1'].dst)
```

Salida:

```text
vapor 33089.2 sin factor 82723 kg/kg 1.1 2.76 S-vap1 rol waste destino 0
```

#### G4-03 — El pan sale del horno a 220 °C con 46 % de agua líquida a 1 atm

- **Ejemplo:** bread
- **Corriente o equipo:** S-pan-cal (salida de H-101)
- **Valor actual:** 220 °C, 1,013 bar, `liquid`, 45,6 % de agua
- **Valor esperado:** Miga a 93–97 °C al salir del horno; una T de 220 °C es propia del aire del horno. Agua líquida a 220 °C pide 23,2 bar
- **Fuente:** American Society of Baking (fuente 3) e cálculo independiente con IAPWS-IF97 (paquete `iapws`)
- **Estado:** confirmado

```python
from iapws import IAPWS97 as W
fs,r,B,S=R('bread'); s=S['S-pan-cal']
print(s.temperature,s.pressure_bar,s.phase,round(s.composition['water'],4),'Psat bar',round(W(T=493.15,x=0).P*10,1),r.overall_status)
```

Salida:

```text
220 1.013 liquid 0.4565 Psat bar 23.2 ok
```

#### G4-04 — El enfriador de pan no enfría

- **Ejemplo:** bread
- **Corriente o equipo:** E-101 (aerorrefrigerador) y S-pan
- **Valor actual:** Duty 0 kW; el producto final sale a 220 °C. El equipo cuesta 0,30 M USD
- **Valor esperado:** 32–43 °C de miga al terminar el enfriamiento
- **Fuente:** American Society of Baking (fuente 3)
- **Estado:** confirmado

```python
fs,r,B,S=R('bread'); print(B['E-101'].duty,S['S-pan-cal'].temperature,S['S-pan'].temperature)
print([round(q['CBM USD (2024)']) for q in E('bread')['costing']['equipment'] if q['Tag']=='E-101'])
```

Salida:

```text
0.0 220 220.00000000116415
[301626]
```

#### G4-05 — La leche evaporada se entrega a 140 °C

- **Ejemplo:** leche_gloria
- **Corriente o equipo:** E-106 y S-evap
- **Valor actual:** Duty 0 kW; S-evap sale como producto a 140 °C y 4 bar
- **Valor esperado:** `docs/AUDITORIA_PROCESOS_INDUSTRIALES_2026-11.md` dice que hay «calentamiento a 140 °C y enfriamiento posterior»; el ejemplo no enfría. Llevarla a 25 °C son 36,3 kW que faltan en el servicio de frío
- **Fuente:** incoherencia con el documento del propio repo; los kW salen de la entalpía del solver. La temperatura de envasado no se verificó (25 °C es solo una referencia)
- **Estado:** confirmado

```python
fs,r,B,S=R('leche_gloria'); s=S['S-evap']; print(B['E-106'].duty,s.temperature,s.pressure_bar,s.role)
h=se.stream_enthalpy_kW(s); s.temperature=25.; print('kW hasta 25 C',round(h-se.stream_enthalpy_kW(s),1))
```

Salida:

```text
0.0 140.0000000023283 4.0 product
kW hasta 25 C 36.3
```

#### G4-06 — Agua de enfriamiento de 30 °C para llegar a 4 y 12 °C

- **Ejemplo:** pasteurizer, leche_gloria
- **Corriente o equipo:** E-102 (72 → 4 °C); E-103 (72 → 4 °C) y E-105 (85 → 12 °C)
- **Valor actual:** Servicio `cooling_water` en los tres
- **Valor esperado:** Refrigeración para el tramo final: el agua entra a 30 °C (`UTILITIES['cooling_water']['T_range']`) y no puede enfriar nada por debajo de eso. La causa es que `autoselect_heat_source` mira solo la temperatura media del proceso (38 y 48,5 °C)
- **Fuente:** segunda ley y la temperatura de suministro declarada en `equipment_ports.py`
- **Estado:** confirmado

```python
import equipment_ports as ep, flowsheet_export as fe
print('suministro CW',ep.UTILITIES['cooling_water']['T_range'][0])
for k,L in (('pasteurizer',['E-102']),('leche_gloria',['E-103','E-105'])):
    fs,r,B,S=R(k)
    for n in L:
        b=B[n]; t=fe.block_avg_temperature(fs,b.id); o=[s for s in fs.streams.values() if s.src==b.id][0]
        print(k,n,'T media',t,'salida',o.temperature,ep.resolve_heat_source(b,t),round(b.duty,2),'kW')
```

Salida:

```text
suministro CW 30
pasteurizer E-102 T media 38.0 salida 4 cooling_water -8.28 kW
leche_gloria E-103 T media 38.000000000640284 salida 4 cooling_water -9.24 kW
leche_gloria E-105 T media 48.5 salida 12 cooling_water -6.3 kW
```

#### G4-07 — El horno se calienta con vapor más frío que el horno y además paga gas

- **Ejemplo:** bread
- **Corriente o equipo:** H-101
- **Valor actual:** 170 t/año de `Steam MP (11 barg)`, que satura a 188 °C, para llevar la corriente a 220 °C. Aparte, 80 t/año de «Gas natural (horno H-101)» en `opex_extras`
- **Valor esperado:** Un solo servicio, el gas. El vapor suma 4 250 USD/año de más
- **Fuente:** cálculo independiente con IAPWS-IF97 (paquete `iapws`)
- **Estado:** confirmado

```python
from iapws import IAPWS97 as W
print('Tsat MP',round(W(P=1.2013,x=0).T-273.15,1)); fs,r,B,S=R('bread')
print(S['S-pan-cal'].temperature,round(B['H-101'].duty,2),U('bread')); print([o for o in fs.opex_extras if 'Gas' in o['name']])
```

Salida:

```text
Tsat MP 188.0
220 25.44 {'Steam LP (5 barg) (PFD-util, HI×0.40)': 0.4, 'Steam MP (11 barg) (PFD-util, HI×0.40)': 170.0}
[{'flowrate': 80.0, 'name': 'Gas natural (horno H-101)', 'price_usd_per_unit': 180.0, 'stream': 'Utilities', 'time_basis': 'year', 'units': 'tm'}]
```

#### G4-08 — Papas fritas con 60 % de aceite

- **Ejemplo:** potato_chips
- **Corriente o equipo:** S-chips y S-aceite
- **Valor actual:** 60 % de aceite en masa (316 t/año para 200 t/año de sólidos)
- **Valor esperado:** 36–40 % en papas convencionales; el rango más amplio hallado es 35–50 %. Con 38 % de aceite, 2 % de agua y los mismos sólidos saldrían 333 t/año de producto con 127 t/año de aceite, no 526 y 316. El ingreso depende directamente de esto
- **Fuente:** patentes US 4,283,425 y US 4,537,786 (fuente 4) y balance a mano
- **Estado:** confirmado

```python
fs,r,B,S=R('potato_chips'); c=S['S-chips'].composition; print(c,S['S-chips'].mass_flow)
p=200/(1-.38-.02); print('producto con 38 % aceite',round(p,1),'aceite',round(.38*p,1))
```

Salida:

```text
{'potato_solids': 0.38, 'vegetable_oil': 0.6, 'water': 0.02} 526
producto con 38 % aceite 333.3 aceite 126.7
```

### Gravedad media

#### G4-09 — Tanques ciegos: el vapor y el CO₂ entran y no salen

- **Ejemplo:** pineapple, potato_chips, bread, beer
- **Corriente o equipo:** TK-V1 y TK-V2; TK-VAP; TK-V; TK-102
- **Valor actual:** Ninguno tiene corriente de salida (en `beer` el CO₂ figura como producto vendido, pero termina en TK-102). De las 1 000 t/año que entran a `pineapple` salen 343. El calor latente tampoco se retira: 27,8 y 24,9 kW en `pineapple`, 68,4 kW en `potato_chips`
- **Valor esperado:** Un condensador o una corriente que salga del sistema, como «S-vap-1-a-condensacion» en `leche_gloria`. El TK-VAP de 100 m³ se llenaría en 0,5 h. El costo de estos tanques es el 26, 76, 33 y 34 % del ISBL de cada ejemplo
- **Fuente:** balance de masa global a mano y volumen con IF97
- **Estado:** confirmado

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

Salida:

```text
pineapple entra 1000 sale 343 [('TK-V1', -27.8), ('TK-V2', -24.9)] % ISBL 26
potato_chips entra 1316 sale 526 [('TK-VAP', -68.4)] % ISBL 76
bread entra 1000 sale 832.5 [('TK-V', -12.0)] % ISBL 33
beer entra 1000 sale 930.4 [('TK-102', -0.5)] % ISBL 34
h para llenar TK-VAP 0.54
```

#### G4-10 — Áreas fijadas a mano muy por encima del calor que transfieren

- **Ejemplo:** leche_gloria, pineapple, pasteurizer, bread, beer, penicillin
- **Corriente o equipo:** EV-101, EV-102, E-101 y otros
- **Valor actual:** EV-101 de `leche_gloria`: 150 m² para 241,9 kW; sus dos evaporadores son el 80 % del ISBL. EV-101 de `pineapple`: 40 m² para 24,5 kW. E-101 de `pasteurizer`: 60 m² para 8,2 kW
- **Valor esperado:** Con los U y ΔT típicos de `equipment_sizing.py` (evaporador 1 500 W/m²K × 20 K; cabezal flotante 500 × 40): 8,1, 0,8 y 0,4 m². El ISBL mide el tamaño escrito, no el proceso
- **Fuente:** A = Q/(U·ΔT) con las constantes del repo; no es una fuente externa
- **Estado:** confirmado, parcialmente conocido. `docs/AUDITORIA_SIZING_Y_PRESION.md` ya explica por qué los S están fijados; no mide esta desproporción.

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

Salida:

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

#### G4-11 — El vapor de la planta se cobra dos veces

- **Ejemplo:** leche_gloria
- **Corriente o equipo:** `opex_extras` «Vapor de servicio (calderas)»
- **Valor actual:** 15 000 t/año × 15 USD (225 000 USD/año) más 3 103 t/año de `Steam LP` × 20 USD (62 060 USD/año), calculadas de los mismos equipos
- **Valor esperado:** Una sola de las dos partidas
- **Fuente:** coherencia interna: el CUT suma los extras y los servicios calculados
- **Estado:** confirmado, parcialmente conocido. Que las 15 000 t/año no concilian con la demanda ya es conocido (ROADMAP §8, PR #196). La doble partida no estaba anotada.

```python
fs,r,B,S=R('leche_gloria'); print([(o['name'],o['flowrate']*o['price_usd_per_unit']) for o in fs.opex_extras])
e=E('leche_gloria'); print([(u['name'],round(u['flowrate']*u['price_usd_per_unit'])) for u in e['costing']['utilities']]); print('CUT',round(e['economics']['opex_usd_yr']['cut']))
```

Salida:

```text
[('Vapor de servicio (calderas)', 225000.0), ('Energía eléctrica (homog + bombas + frío)', 72000.0), ('Soluciones de limpieza CIP', 8000.0)]
[('Steam LP (5 barg) (PFD-util, HI×0.40)', 62060), ('Cooling water (PFD-util, HI×0.40)', 933), ('Electricity (PFD-util)', 764)]
CUT 360757
```

#### G4-12 — La freidora declara un calor de reacción que nadie usa y un duty que no cierra

- **Ejemplo:** potato_chips
- **Corriente o equipo:** FR-101
- **Valor actual:** `heat_of_reaction` = +1 354 kJ/kg (56,5 kW) y `duty` fijo de 76 kW
- **Valor esperado:** 70,5 kW: la entalpía de las corrientes ya incluye la vaporización del agua. Si se sumara el calor de reacción harían falta 127 kW. El campo debería ser 0 y el duty, calculado
- **Fuente:** balance de entalpía del bloque hecho desde las corrientes
- **Estado:** confirmado

```python
fs,r,B,S=R('potato_chips'); b=B['FR-101']; m=sum(s.mass_flow for s in fs.streams.values() if s.dst==b.id)/31536
print('duty',b.duty,'dH',round(H(fs,b),2),'HOR kW',round(m*b.heat_of_reaction,1),r.overall_status)
```

Salida:

```text
duty 76.0 dH 70.52 HOR kW 56.5 ok
```

#### G4-13 — Vapor MP con 8 K de diferencia sobre el aceite

- **Ejemplo:** potato_chips
- **Corriente o equipo:** FR-101 (servicio)
- **Valor actual:** `Steam MP (11 barg)`, 188 °C, para mantener el aceite a 180 °C
- **Valor esperado:** Un nivel con al menos 20 K de diferencia, el mínimo que declara el comentario de `autoselect_heat_source`: vapor HP o gas. La temperatura media que usa incluye la papa a 20 °C
- **Fuente:** cálculo independiente con IAPWS-IF97 (paquete `iapws`) y el criterio escrito en `equipment_ports.py`
- **Estado:** confirmado

```python
from iapws import IAPWS97 as W
print(U('potato_chips'),'Tsat',round(W(P=1.2013,x=0).T-273.15,1)); fs,r,B,S=R('potato_chips'); print(S['S-aceite'].temperature,S['S-vapor-agua'].temperature)
```

Salida:

```text
{'Steam MP (11 barg) (PFD-util, HI×0.40)': 507.8} Tsat 188.0
180 180
```

#### G4-14 — Todo el CO₂ de la fermentación viaja como líquido a 1 atm

- **Ejemplo:** beer, bread
- **Corriente o equipo:** S-fermented; S-leudada
- **Valor actual:** `liquid` con 69,6 y 23,2 g de CO₂ por kg a 1,013 bar
- **Valor esperado:** Dos fases. A 22 °C y 1,013 bar de CO₂ se disuelven 1,65 g/kg en agua (constante de Henry): en `beer` hay unas 42 veces más. En la masa del pan el gas queda atrapado, pero no disuelto
- **Fuente:** NIST WebBook, ley de Henry del CO₂: k_H = 0,034 mol/(kg·bar), 2 400 K (fuente 5). Es para agua pura
- **Estado:** confirmado

```python
import math
for k,n in (('beer','S-fermented'),('bread','S-leudada')):
    fs,r,B,S=R(k); s=S[n]; x=s.composition['co2']*1000
    lim=.034*math.exp(2400*(1/(s.temperature+273.15)-1/298.15))*s.pressure_bar*44.01
    print(k,s.phase,s.temperature,s.pressure_bar,'g CO2/kg',round(x,1),'limite',round(lim,2),'veces',round(x/lim),r.overall_status)
```

Salida:

```text
beer liquid 22 1.013 g CO2/kg 69.6 limite 1.65 veces 42 ok
bread liquid 32 1.013 g CO2/kg 23.2 limite 1.26 veces 18 ok
```

#### G4-15 — Bombas que no suben la presión ni consumen energía

- **Ejemplo:** pasteurizer, pineapple, potato_chips, beer, penicillin, leche_gloria
- **Corriente o equipo:** P-101 en los cinco primeros; P-102 en `leche_gloria`
- **Valor actual:** ΔP = 0 y duty = 0 kW, con tamaño fijo de 10 kW (15 kW en `leche_gloria`)
- **Valor esperado:** ΔP positivo. Aun con 3 bar, mover 1 000 t/año pide 0,013 kW al eje. El bombeo no aparece en la electricidad
- **Fuente:** W = V·ΔP/η, a mano
- **Estado:** confirmado

```python
for k in ('pasteurizer','pineapple','potato_chips','beer','penicillin','leche_gloria'):
    fs,r,B,S=R(k); b=B['P-102' if k=='leche_gloria' else 'P-101']; print(k,b.name,'dP',b.delta_p_bar,'duty',b.duty,'S',b.S,b.S_locked)
print('kW a 3 bar',round(1000/31536/1000*3e5/.75/1000,4))
```

Salida:

```text
pasteurizer P-101 dP 0.0 duty 0.0 S 10.0 True
pineapple P-101 dP 0.0 duty 0.0 S 10.0 True
potato_chips P-101 dP 0.0 duty 0.0 S 10.0 True
beer P-101 dP 0.0 duty 0.0 S 10.0 True
penicillin P-101 dP 0.0 duty 0.0 S 10.0 True
leche_gloria P-102 dP 0.0 duty 0.0 S 15.0 True
kW a 3 bar 0.0127
```

#### G4-16 — El agitador no consume electricidad

- **Ejemplo:** agitated_blend
- **Corriente o equipo:** MX-101 (Mixer — impeller, 5 kW)
- **Valor actual:** 9 581 kWh/año, solo de las dos bombas; duty de MX-101 = 0
- **Valor esperado:** 43 800 kWh/año más (5 kW × 8 760 h): el ejemplo costea el motor y no paga su energía
- **Fuente:** 5 kW × 8 760 h, con el tamaño del propio ejemplo
- **Estado:** confirmado

```python
fs,r,B,S=R('agitated_blend'); print(U('agitated_blend')); print({n:(b.S,round(b.duty,3)) for n,b in B.items()}); print('agitador kWh/a',B['MX-101'].S*8760)
```

Salida:

```text
{'Electricity (PFD-util)': 9580.9}
{'P-101': (1, 0.73), 'P-102': (1, 0.2), 'MX-101': (5, 0.0)}
agitador kWh/a 43800
```

#### G4-17 — Viable porque la materia prima no tiene precio

- **Ejemplo:** decanter
- **Corriente o equipo:** S-mix
- **Valor actual:** Alimentación a 0 USD/t y producto a 300 USD/t: NPV de +7,5 M USD, veredicto VIABLE
- **Valor esperado:** Un precio de alimentación, o declarar que es un residuo recibido gratis
- **Fuente:** coherencia interna; `docs/ANALISIS_GRUPO4_ALIMENTARIA_BIOPROCESO.md` cuenta el mismo defecto como error corregido en `haber_rec`
- **Estado:** confirmado

```python
fs,r,B,S=R('decanter'); e=E('decanter')['economics']; print(S['S-mix'].price_usd_per_tm,S['S-oil'].price_usd_per_tm,e['opex_usd_yr'],round(e['NPV_usd']),e['veredicto'])
```

Salida:

```text
0 300 {'revenue': 2580000.0, 'crm': 0.0, 'cut': 148.21079373253, 'cwt': 0.0, 'col': 300000.0} 7513537 VIABLE
```

#### G4-18 — Retención de 44 horas en un pasteurizador HTST

- **Ejemplo:** pasteurizer
- **Corriente o equipo:** V-101
- **Valor actual:** 5 m³ para 0,114 m³/h: 43,8 h a 72 °C
- **Valor esperado:** Del orden de 15 s a 72 °C, que piden medio litro
- **Fuente:** CFIA, sistemas HTST para leche: 72 °C por 15 s (fuente 6). No se verificó una norma propia para jugo
- **Estado:** confirmado

```python
fs,r,B,S=R('pasteurizer'); q=S['S-1'].mass_flow/8760; print('m3/h (rho 1000)',round(q,4),'h',round(B['V-101'].S/q,1),'litros para 15 s',round(q*15/3.6,2))
```

Salida:

```text
m3/h (rho 1000) 0.1142 h 43.8 litros para 15 s 0.48
```

#### G4-19 — Pan con más agua que la permitida

- **Ejemplo:** bread
- **Corriente o equipo:** S-pan
- **Valor actual:** 45,6 % de agua, 54,4 % de sólidos
- **Valor esperado:** Al menos 62 % de sólidos, es decir, 38 % de agua como máximo (norma de EE. UU.). Sobran 103 t/año de agua
- **Fuente:** 21 CFR 136.110 (fuente 7)
- **Estado:** confirmado

```python
fs,r,B,S=R('bread'); s=S['S-pan']; w=s.composition['water']; sol=(1-w)*s.mass_flow; print(round(100*w,2),'t/a de agua sobrantes',round(s.mass_flow-sol/.62,1))
```

Salida:

```text
45.65 t/a de agua sobrantes 102.7
```

#### G4-20 — Equipos en contacto con alimentos costeados en acero al carbono

- **Ejemplo:** los 7 alimentarios y de bioproceso
- **Corriente o equipo:** todos los equipos
- **Valor actual:** Material CS, F_M = 1
- **Valor esperado:** Acero inoxidable serie 300 (304 o 316) en las superficies de contacto. El costo subiría con F_M
- **Fuente:** normas 3-A, según *11.1 Construction Materials* (fuente 8). Es una fuente secundaria: la PMO no se pudo leer
- **Estado:** confirmado

```python
for k in ('pasteurizer','pineapple','potato_chips','bread','beer','penicillin','leche_gloria'): print(k,{(q['Material'],q['FM']) for q in E(k)['costing']['equipment']})
```

Salida:

```text
pasteurizer {('CS', 1.0)}
pineapple {('CS', 1.0)}
potato_chips {('CS', 1.0)}
bread {('CS', 1.0)}
beer {('CS', 1.0)}
penicillin {('CS', 1.0)}
leche_gloria {('CS', 1.0)}
```

#### G4-21 — Caldo de penicilina muy diluido

- **Ejemplo:** penicillin
- **Corriente o equipo:** S-caldo-fermentado
- **Valor actual:** 5 g/kg (0,5 % en masa)
- **Valor esperado:** 40–50 g/L en cosecha industrial. Con ese título el mismo caldo daría 8 a 10 veces más producto
- **Fuente:** revisión en *Appl. Microbiol. Biotechnol.*, 2003 (fuente 9)
- **Estado:** confirmado. El documento del grupo ya dice que es «escala de demostración», pero no menciona el título.

```python
fs,r,B,S=R('penicillin'); print(S['S-caldo-fermentado'].composition['penicillin']*1000,'g/kg',round(S['S-pen'].mass_flow,2),'t/a')
```

Salida:

```text
5.0 g/kg 4.64 t/a
```

#### G4-22 — El agua decantada sale sin benceno

- **Ejemplo:** decanter
- **Corriente o equipo:** S-water
- **Valor actual:** 0 % de benceno en 11 400 t/año de agua
- **Valor esperado:** 1,79 g/L a 25 °C: unas 20 t/año de benceno en ese efluente. El arrastre de agua en el aceite sí está cubierto por `mech_sep_efficiency` = 0,95
- **Fuente:** ATSDR, perfil toxicológico del benceno, cap. 4 (fuente 10)
- **Estado:** confirmado

```python
fs,r,B,S=R('decanter'); s=S['S-water']; print(s.composition,s.mass_flow,'t/a benceno esperadas',round(s.mass_flow*1.79/997,1))
```

Salida:

```text
{'water': 1.0} 11400.0 t/a benceno esperadas 20.5
```

#### G4-23 — Vapores por debajo de su saturación y más calientes que su líquido

- **Ejemplo:** pineapple
- **Corriente o equipo:** S-vap1, S-vap2; EV-101 y EV-102
- **Valor actual:** Vapor a 85 y 60 °C a 1,013 bar; líquidos a 70 y 55 °C
- **Valor esperado:** A 1,013 bar el agua hierve a 100 °C. Para hervir a 70 y 55 °C hace falta vacío (0,31 y 0,16 bar), con el vapor a la temperatura del líquido
- **Fuente:** cálculo independiente con IAPWS-IF97 (paquete `iapws`)
- **Estado:** confirmado, ya conocido. ROADMAP, pendiente de A2.6 («revisar ejemplos con vapor bajo su saturación»). El PR #197 no incluye este ejemplo en sus tablas.

```python
from iapws import IAPWS97 as W
fs,r,B,S=R('pineapple')
for v,l in (('S-vap1','S-2'),('S-vap2','S-concentrado')): print(v,S[v].temperature,S[v].pressure_bar,'liquido',S[l].temperature,'Psat bar',round(W(T=S[l].temperature+273.15,x=0).P*10,3))
```

Salida:

```text
S-vap1 85 1.013 liquido 70 Psat bar 0.312
S-vap2 60 1.013 liquido 55 Psat bar 0.158
```

#### G4-24 — La caldera del lazo compra vapor en vez de combustible

- **Ejemplo:** lazo_vapor_lacteo
- **Corriente o equipo:** B-101
- **Valor actual:** 560 t/año de `Steam MP`, 14 000 USD/año, por el vapor que ella misma genera
- **Valor esperado:** Combustible: los 6,670 kg/h de metano de `docs/A4_LAZO_LACTEO.md` §4 son 58,4 t/año, 17 529 USD/año a 300 USD/t
- **Fuente:** balance de combustión del documento y precio de `UTILITIES['fuel_gas']`
- **Estado:** confirmado, ya conocido. La causa la corrige el PR #194. Ese PR midió 65 ejemplos y no lista este: conviene comprobarlo al mergear.

```python
fs,r,B,S=R('lazo_vapor_lacteo'); print(round(B['B-101'].duty,3),U('lazo_vapor_lacteo')); print(round(6.670*8.76,1),'t/a',round(6.670*8.76*300))
```

Salida:

```text
83.815 {'Steam MP (11 barg) (PFD-util, HI×0.40)': 560.0, 'Cooling water (PFD-util, HI×0.40)': 0.0, 'Electricity (PFD-util)': 1762.5, 'Steam LP (5 barg) (PFD-util, HI×0.40)': 0.0}
58.4 t/a 17529
```

### Gravedad baja

#### G4-25 — El homogeneizador no calienta la leche

- **Ejemplo:** leche_gloria
- **Corriente o equipo:** P-101 → VLV-HOM
- **Valor actual:** 180 → 3 bar y la leche sigue a 72,0 °C
- **Valor esperado:** +4,4 °C, a razón de 1 °C por cada 4 MPa
- **Fuente:** Tetra Pak, *Dairy Processing Handbook*, cap. 7.3 (fuente 11)
- **Estado:** confirmado, parcialmente conocido. La causa es conocida: la entalpía del líquido no tiene término de presión (tarea A2.3).

```python
fs,r,B,S=R('leche_gloria'); a,b=S['S-homog'],S['S-homog-out']; print(a.temperature,a.pressure_bar,b.temperature,b.pressure_bar,'esperado +',round((a.pressure_bar-b.pressure_bar)/40,1))
```

Salida:

```text
72 180.0 72.00000000128057 3.0 esperado + 4.4
```

#### G4-26 — Mantequilla con agua por encima del Codex

- **Ejemplo:** leche_gloria
- **Corriente o equipo:** S-manteq
- **Valor actual:** 16,37 % de agua
- **Valor esperado:** 16 % como máximo
- **Fuente:** CXS 279-1971, sección de composición (fuente 12)
- **Estado:** confirmado

```python
fs,r,B,S=R('leche_gloria'); print({k:round(100*v,2) for k,v in S['S-manteq'].composition.items()})
```

Salida:

```text
{'lactose': 0.88, 'milk_ash': 0.13, 'milk_fat': 82.0, 'milk_protein': 0.62, 'water': 16.37}
```

#### G4-27 — La bomba calienta 1 °C sin trabajo y el enfriador lo deshace

- **Ejemplo:** penicillin
- **Corriente o equipo:** S-medio-b (P-101 → E-101)
- **Valor actual:** 24 → 25 °C con ΔP = 0 y duty = 0; E-101 retira esos 0,126 kW con refrigerante
- **Valor esperado:** 24 °C a la salida de la bomba y duty 0 en E-101. El intercambiador de 60 m² no hace otra cosa
- **Fuente:** balance de energía de P-101
- **Estado:** confirmado

```python
fs,r,B,S=R('penicillin'); print(S['S-caldo-fermentado'].temperature,S['S-medio-b'].temperature,S['S-est'].temperature,B['P-101'].duty,round(H(fs,B['P-101']),4),round([b for n,b in B.items() if n.startswith('E-101')][0].duty,4))
```

Salida:

```text
24.0 25 24 0.0 0.1262 -0.1262
```

#### G4-28 — Costos de una fermentación que ya no está

- **Ejemplo:** penicillin
- **Corriente o equipo:** `opex_extras` «Aireación estéril (oxígeno + filtrado)»
- **Valor actual:** 14 400 USD/año
- **Valor esperado:** 0: el ejemplo cubre solo la recuperación, y la fermentación queda fuera. El rótulo de la electricidad («agitación + frío», 16 000 USD/año) puede venir del mismo alcance anterior
- **Fuente:** `docs/AUDITORIA_PROCESOS_INDUSTRIALES_2026-11.md`, sección «Recuperación de penicilina»
- **Estado:** confirmado

```python
fs,r,B,S=R('penicillin'); print([(o['name'],o['flowrate']*o['price_usd_per_unit']) for o in fs.opex_extras]); print(er.get_metadata('penicillin')['nombre'])
```

Salida:

```text
[('Aireación estéril (oxígeno + filtrado)', 14400.0), ('Solventes de extracción (acetato de butilo)', 75000.0), ('Energía eléctrica (agitación + frío)', 16000.0)]
Penicilina — recuperación downstream con desempeños especificados
```

#### G4-29 — Electricidad rotulada en toneladas

- **Ejemplo:** penicillin, leche_gloria
- **Corriente o equipo:** `opex_extras` «Energía eléctrica…»
- **Valor actual:** `units: 'tm'`, con 200 000 y 900 000 a 0,08 USD
- **Valor esperado:** `kWh`. El monto no cambia, solo el rótulo
- **Fuente:** coherencia de unidades con `UTILITIES['electricity']`
- **Estado:** confirmado

```python
import equipment_ports as ep
print(ep.UTILITIES['electricity']['units'])
for k in ('penicillin','leche_gloria'): print(k,[o for o in R(k)[0].opex_extras if 'elé' in o['name']])
```

Salida:

```text
kWh
penicillin [{'flowrate': 200000.0, 'name': 'Energía eléctrica (agitación + frío)', 'price_usd_per_unit': 0.08, 'stream': 'Utilities', 'time_basis': 'year', 'units': 'tm'}]
leche_gloria [{'flowrate': 900000.0, 'name': 'Energía eléctrica (homog + bombas + frío)', 'price_usd_per_unit': 0.08, 'stream': 'Utilities', 'time_basis': 'year', 'units': 'tm'}]
```

#### G4-30 — Rendimiento de etanol sin crecimiento de levadura

- **Ejemplo:** beer
- **Corriente o equipo:** R-101
- **Valor actual:** 0,511 g de etanol por g de azúcar, el máximo estequiométrico. La cerveza queda en 7,8 % en masa
- **Valor esperado:** 0,484 g/g según Balling (2,0665 g de extracto por g de etanol); 0,46 g/g como valor más realista en la misma fuente
- **Fuente:** *Brewers Journal*, sep-oct 2017 (fuente 13)
- **Estado:** confirmado

```python
fs,r,B,S=R('beer'); g=.15*1000-S['S-fermented'].composition['glucose']*1000; e=S['S-fermented'].composition['ethanol']*1000
print('g/g',round(e/g,4),'Balling',round(1/2.0665,4),'% masa cerveza',round(100*S['S-cerveza'].composition['ethanol'],2))
```

Salida:

```text
g/g 0.5114 Balling 0.4839 % masa cerveza 7.83
```

#### G4-31 — Concentrado de piña por debajo del grado comercial

- **Ejemplo:** pineapple
- **Corriente o equipo:** S-concentrado
- **Valor actual:** 35 % de sólidos
- **Valor esperado:** 60–61 °Brix, y también 65
- **Fuente:** CBI, guía de exportación de jugo de piña a Europa (fuente 14)
- **Estado:** confirmado. Lo confirmado es la diferencia con el producto comercial; un concentrado intermedio es posible si se declara.

```python
fs,r,B,S=R('pineapple'); print(S['S-concentrado'].composition,S['S-concentrado'].price_usd_per_tm)
```

Salida:

```text
{'pineapple_solids': 0.35, 'water': 0.65} 900.0
```

#### G4-32 — Potencia de bombas con densidad supuesta de 800 kg/m³

- **Ejemplo:** agitated_blend
- **Corriente o equipo:** P-102 (jarabe)
- **Valor actual:** 0,200 kW: la sacarosa entra a la mezcla con 800 kg/m³
- **Valor esperado:** 0,155 kW, el valor que se deduce de la tabla del PR #195 (`sum_duty` de 0,929658 a 0,884605). A mano, 0,154 kW con 1 176 kg/m³ (densidad de memoria)
- **Fuente:** W = m·ΔP/(ρ·η), a mano, y PR #195
- **Estado:** confirmado, ya conocido. PR #195.

```python
fs,r,B,S=R('agitated_blend'); print(round(B['P-102'].duty,4)); m=20000/31.536/1000
for rho in (800,1176): print(rho,round(m*2e5/rho/.7/1000,3))
```

Salida:

```text
0.2
800 0.226
1176 0.154
```

#### G4-33 — Números del análisis del grupo que ya no salen

- **Ejemplo:** los 7 del grupo 4
- **Corriente o equipo:** `docs/ANALISIS_GRUPO4_ALIMENTARIA_BIOPROCESO.md`
- **Valor actual:** Ver la sección 6. Ningún veredicto cambia
- **Valor esperado:** Los números actuales, o la versión de la que salieron
- **Fuente:** reejecución
- **Estado:** confirmado

```python
for k in ('bread','beer','pasteurizer','potato_chips','penicillin','pineapple','leche_gloria'):
    e=E(k); x=e['economics']; print(k,'ISBL',round(e['summary']['ISBL']/1e6,2),'NPV',round(x['NPV_usd']),'IRR',x['IRR_str'],x['veredicto'],'bloques',e['summary']['n_blocks'],'ingreso',round(x['opex_usd_yr']['revenue']))
```

Salida:

```text
bread ISBL 1.64 NPV 1216462 IRR 18.0 VIABLE bloques 5 ingreso 1831500
beer ISBL 1.45 NPV 2060667 IRR 24.8 VIABLE bloques 5 ingreso 2055232
pasteurizer ISBL 0.37 NPV -3028323 IRR no existe (flujos negativos) INVIABLE bloques 4 ingreso 600000
potato_chips ISBL 0.72 NPV -2556723 IRR no existe (flujos negativos) INVIABLE bloques 3 ingreso 1315000
penicillin ISBL 5.18 NPV -15285508 IRR no existe (flujos negativos) INVIABLE bloques 5 ingreso 231762
pineapple ISBL 4.07 NPV -30413277 IRR no existe (flujos negativos) INVIABLE bloques 6 ingreso 308700
leche_gloria ISBL 10.27 NPV -37074204 IRR no existe (flujos negativos) INVIABLE bloques 19 ingreso 5970912
```

#### G4-34 — Dos cifras desfasadas en el documento del lazo

- **Ejemplo:** lazo_vapor_lacteo
- **Corriente o equipo:** `docs/A4_LAZO_LACTEO.md` §2 y §5
- **Valor actual:** El documento dice S-218 a 126,32 °C e ISBL de 2,02 M USD
- **Valor esperado:** El ejemplo da 126,35 °C y 2,10 M USD
- **Fuente:** reejecución
- **Estado:** confirmado, parcialmente conocido. El PR #196 cambia el ISBL del ejemplo y edita el documento.

```python
fs,r,B,S=R('lazo_vapor_lacteo'); print([round(s.temperature,2) for n,s in S.items() if n.startswith('S-218')],E('lazo_vapor_lacteo')['summary']['ISBL'])
```

Salida:

```text
[126.35] 2095404.64
```

## 5. No confirmados

| Tema | Ejemplo y equipo | Valor actual | Qué se sospecha | Qué falta |
|---|---|---|---|---|
| Curva de costo del evaporador | `leche_gloria`, `pineapple`, `double_effect` | K = 4,6973; 0,3098; 0,1257. EV-101 de `leche_gloria` cuesta 4,47 M USD | De memoria, Turton tabla A.1 da 4,6420; 0,3698; 0,0025, que saldría bastante más barato | Abrir la tabla A.1 de Turton, con edición y página |
| Curva de costo del filtro de banda | `penicillin`, F-MICELIO | K = 5,5670; −0,6092; 0,5413. 4,61 M USD, el 89 % del ISBL | De memoria, Turton da 4,8123; 0,2858; 0,0420 | Lo mismo |
| Factores de módulo por categoría | `lazo_vapor_lacteo`, E-101, E-102 y E-104 de placas | B1, B2 = 1,74, 1,55 para todos los intercambiadores | De memoria, Turton tabla A.4 da factores menores para placas | Lo mismo, tabla A.4 |
| Atenuación de la cerveza | `beer`, R-101 | Se fermenta el 95 % del azúcar | El mosto real tiene azúcares no fermentables; la atenuación real sería menor | Una fuente de grado real de fermentación. Las halladas no lo dan |
| Precio de la penicilina | `penicillin`, S-pen | 50 000 USD/t | No se pudo juzgar | Precio de mercado con fecha y fuente |
| Recuperación de calor del pasteurizador | `pasteurizer`, E-101 y E-102 | Sin regeneración: 8,2 kW de calor y 8,3 kW de frío | Lo usual es precalentar con el producto caliente | Una fuente con el porcentaje típico para jugo |
| Exceso de presión de la bomba de alimentación | `lazo_vapor_lacteo`, P-101 | Descarga a 13,0 bar a; PSV-101 abre a 13,013 | La bomba podría no alimentar la caldera con la PSV abierta | El artículo del código ASME aplicable |

## 6. Documento del grupo contra los resultados de hoy

`docs/ANALISIS_GRUPO4_ALIMENTARIA_BIOPROCESO.md` es del 2026-07-18. Es el detalle de G4-33.

| Ejemplo | ISBL doc → hoy (M USD) | NPV doc → hoy (USD) | IRR doc → hoy | Bloques doc → hoy |
|---|---|---|---|---|
| `bread` | 1,96 → 1,64 | +682 403 → +1 216 462 | 13,9 → 18,0 % | — → 5 |
| `beer` | 1,76 → 1,45 | +1 530 000 → +2 060 667 | 19,3 → 24,8 % | — → 5 |
| `pasteurizer` | 0,67 → 0,37 | −3 662 518 → −3 028 323 | — | 6 → 4 |
| `potato_chips` | 1,17 → 0,72 | −3 486 716 → −2 556 723 | — | — → 3 |
| `penicillin` | 4,53 → 5,18 | −13 811 624 → −15 285 508 | — | — → 5 |
| `pineapple` | 4,35 → 4,07 | −30 992 999 → −30 413 277 | — | 8 → 6 |
| `leche_gloria` | 12,2 → 10,27 | −40 030 000 → −37 074 204 | — | 21 → 19 |

También cambió el alcance de `penicillin`: el documento la describe como fermentación, y hoy es solo recuperación. Los veredictos se mantienen, pero algunos dependen de hallazgos de este informe: `bread` es viable vendiendo un pan con 46 % de agua, y `decanter`, que no está en el documento, lo es con alimentación gratis.

## 7. Fuentes

«Extracto» significa que el buscador mostró el texto con el dato, sin abrir el documento completo. En esos casos no se da página.

1. ONUDI, estudio de 1969 sobre evaporación, «as much as one kilogram of heating steam…». Extracto. <https://downloads.unido.org/ot/46/88/4688520/00001-10000_05076.pdf>
2. Tetra Pak, *Dairy Processing Handbook*, cap. 7.6, consumos típicos de evaporadores tubulares con recompresión térmica. Extracto; el host está bloqueado. <https://dairyprocessinghandbook.tetrapak.com/chapter/evaporators>
3. American Society of Baking, *Bread Cooling*. Extracto. <https://asbe.org/?p=12079>
4. Patentes de papas fritas US 4,283,425 y US 4,537,786. Una da 36–40 % de aceite y la otra 35–50 %. Extracto. <https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/4283425> y <https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/4537786>
5. NIST Chemistry WebBook, dióxido de carbono, «Henry's Law data» (compilación de R. Sander). Página abierta. <https://webbook.nist.gov/cgi/cbook.cgi?ID=C124389&Mask=10>
6. Agencia Canadiense de Inspección de Alimentos (CFIA), sistemas HTST. Extracto. <https://inspection.canada.ca/en/preventive-controls/dairy-products/htst>
7. 21 CFR 136.110. Extracto. <https://www.ecfr.gov/current/title-21/chapter-I/subchapter-B/part-136/subpart-B/section-136.110>
8. LOUIS Pressbooks, *11.1 Construction Materials*. Extracto, fuente secundaria sobre las normas 3-A. <https://louis.pressbooks.pub/foodsafety/chapter/11-1-construction-materials/>
9. Revisión sobre fermentación de betalactámicos, *Applied Microbiology and Biotechnology*, 2003. Extracto. <https://link.springer.com/doi/10.1007/s00253-003-1274-y>
10. ATSDR, perfil toxicológico del benceno, cap. 4. Extracto. <https://www.atsdr.cdc.gov/ToxProfiles/tp3-c4.pdf>
11. Tetra Pak, *Dairy Processing Handbook*, cap. 7.3. Extracto. <https://dairyprocessinghandbook.tetrapak.com/chapter/homogenizers>
12. Codex, CXS 279-1971, mantequilla. Extracto de una copia oficial argentina. <https://alimentosargentinos.magyp.gob.ar/contenido/marco/Codex_Alimentarius/normativa/codex/stan/CODEX_STAN%20_A_1.htm>
13. *Brewers Journal*, septiembre-octubre de 2017. Extracto. <https://issuu.com/meatpacking/docs/0305_sep_oct_2017_digital_edition/76>
14. CBI, exportación de jugo de piña a Europa. Extracto. <https://www.cbi.eu/node/15475>
15. Codex, CXS 281-1971, leches evaporadas. Extracto de la copia de BSTI. <https://bsti.portal.gov.bd/sites/default/files/files/bsti.portal.gov.bd/notices/cea2a2df_9c32_4ddc_bb3b_f10024e7f0ac/2023-01-19-08-38-de0c1d7eae2181c9e5720a719959631e.pdf>
16. U.S. DOE, *Steam Tip Sheet #9: Minimize Boiler Blowdown*, DOE/GO-102012-3406, enero de 2012, p. 1. PDF abierto. <https://www.energy.gov/sites/prod/files/2014/05/f16/steam9_blowdown.pdf>
17. IAPWS-IF97, con el paquete de Python `iapws`. Cálculo propio.

## 8. Lo que no se revisó

- **Precios de mercado** de materias primas y productos. Solo se revisó su coherencia interna.
- **Letalidad de la pasteurización y del UHT**, reología y ensuciamiento. Los ejemplos no los modelan.
- **Propiedades de los pseudocomponentes** (sólidos de papa, de piña y lácteos): se usaron las del repo.
- **Las ramas de los PR #194 a #198.** Se leyeron sus descripciones; no se ejecutaron.
- **La interfaz** de estos ejemplos.
