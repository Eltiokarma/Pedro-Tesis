# A5 — Indicadores del lazo de vapor y comparador de medidas de ahorro

Módulo `steam_savings.py`, informe `tools/a5_ahorro_vapor.py`, pruebas
`tests/test_a5_ahorro_vapor.py`. Calcula los indicadores de cualquier
flowsheet con un lazo de vapor y compara seis medidas de ahorro. El ejemplo
de prueba es `lazo_vapor_lacteo` (A4).

```
python tools/a5_ahorro_vapor.py                    # lazo_vapor_lacteo
python tools/a5_ahorro_vapor.py boiler_ft          # otro flowsheet
python tools/a5_ahorro_vapor.py --salida informe.md
```

La interfaz no cambia en este PR: el panel queda como subtarea A5.2 del
roadmap.

**Clase** (`docs/VERIFICACION_SOLVER_TRANSITORIO.md`): los indicadores son
**límites analíticos** del balance del solver (se verifican contra cálculos
a mano con las corrientes del ejemplo). Las medidas son **adaptaciones
documentadas**: cada una es una modificación del flowsheet con parámetros
supuestos (§5). La pérdida de tubería desnuda es una **comparación
ejecutada** contra la tabla del DOE, citada de memoria.

## 1. Cómo funciona

1. **Detección del lazo** (`detectar_lazo`). Un lazo es una caldera
   (`Boiler — fire/water tube`) con salida de vapor de agua pura. Se buscan
   por tipo y por topología, sin nombres: el economizador cuya agua llega a
   la caldera, los desaireadores, los tanques flash, las trampas, el makeup
   (el agua que entra al puerto «makeup» de un desaireador), las pérdidas de
   agua (corrientes de agua pura que salen del flowsheet) y las bombas de
   agua.
2. **Indicadores** (`indicadores`), sobre el flowsheet ya resuelto (§2).
3. **Medidas** (`MEDIDAS`). Cada medida sabe si el caso base la tiene
   («presente»), si le falta («ausente») o si no aplica. La medida se
   aplica sobre una **copia** del flowsheet, que se vuelve a resolver: se
   agregan bloques y corrientes, se cortan o se cambia una fracción. Si el
   base ya tiene la medida, la variante «sin» se la quita. Si le falta, la
   variante «con» se la pone. El ahorro es siempre costo(sin) − costo(con).
4. **Cierre del lazo** (`resolver_lazo`). Cambiar el lazo cambia tres
   caudales que en planta fijan los controles:
   - **Alimentación de la caldera y makeup.** Desde el PR #198, el solver
     los calcula solo y el ejemplo ya no los fija. Si un flowsheet los
     trae fijados, como el ejemplo del PR #193, el módulo los ajusta por
     Gauss-Newton sobre el desbalance de masa de todos los bloques. En
     cada paso resuelve el flowsheet entero, como hacía
     `tools/a4_lazo_lacteo.py` con Broyden.
   - **Humos.** El caudal de humos declarado se reemplaza por el que pide
     el combustible: m_comb·PCI = Q_agua + m_comb·g·(h_gas(T_chim) −
     h_gas(25 °C)), con Q_agua el calor al agua en caldera y economizador.
     Q_agua no depende del economizador (es H del vapor y la purga menos H
     de la alimentación antes del economizador), así que basta una vuelta.
5. **Aislamiento.** El solver no tiene pérdidas de calor en tuberías, así
   que esta medida no se puede armar con bloques. Va por una correlación
   (§4) y queda marcada «correlación, no re-resuelto».

`comparar(fs)` no modifica el flowsheet que recibe
(`test_comparar_no_modifica_el_flowsheet`). Sobre `main`, el comparador
tardaba de 40 a 80 s por los Gauss-Newton; con #198 (el `main` actual) tarda
unos 10 a 35 s.

## 2. Indicadores

Caso base `lazo_vapor_lacteo` en `main` (5d683a5). Este `main` ya trae los
evaporadores EV-101/EV-102 como usuarios de vapor (#196) y el makeup y la
alimentación automáticos (#198). El caso se re-resuelve con el lazo
cerrado, y el cierre lo hace el solver, sin Gauss-Newton. Los precios son
los del perfil `PE_2024` de `econ_defaults.py`: gas natural a 300 USD/t y
electricidad a 0,08 USD/kWh. El agua de reposición cuesta 1 USD/t
(supuesto, §5). El ejemplo sale en `warning`, igual que su golden, por un
aviso de fase de D3.2 en «S-concentrado intermedio», la corriente de los
evaporadores. Ese aviso no es de A5.

| Indicador | Definición | Valor en `main` | Lazo sin evaporadores (eda2553) |
|---|---|---:|---:|
| Vapor generado | salida `vapor_out` de la caldera | 812,326 kg/h | 133,287 kg/h |
| Calor al agua | duty de la caldera + ΔH del agua en el economizador | 532,186 kW | 87,322 kW |
| η de caldera, PCI, por chimenea | 1 − g·(h_gas(T_chim) − h_gas(25 °C))/PCI | 94,23 % | 94,23 % |
| η de caldera, PCI, directa | Q_agua/(m_comb·PCI), m_comb por el carbono de los humos | 94,23 % | 94,23 % |
| Combustible | Q_agua/(η·PCI) | 40,653 kg/h | 6,670 kg/h |
| % de retorno de condensado | líquido que vuelve al desaireador / vapor generado | 75,2 % | 76,3 % |
| % de makeup | makeup / alimentación de caldera | 26,2 % (223,977 kg/h) | 25,3 % (35,450 kg/h) |
| % de purga | purga / alimentación | 5,0 % | 5,0 % |
| Vapor flash recuperado | vapor de tanques flash que llega a un mezclador o usuario | 6,833 kg/h | 6,833 kg/h |
| Vapor flash venteado | vapor de tanques flash que sale del flowsheet | 28,332 kg/h | 2,999 kg/h |
| Costo del vapor | (combustible + electricidad de bombas + agua) / vapor | **15,35 USD/t** | 15,34 USD/t |
| — combustible | kg/h × 8,76 × 300 USD/t | 106 837 USD/año | 17 530 USD/año |
| — electricidad | bombas del lazo / 0,85 × 8 760 h × 0,08 USD/kWh | 420 USD/año | 70 USD/año |
| — agua de reposición | makeup × 8,76 × 1 USD/t | 1 962 USD/año | 311 USD/año |

Cada indicador se compara en un test con un cálculo a mano hecho con las
corrientes del ejemplo:

- η directa: H(S-101) + H(S-219) − H(S-217), dividido por m_CH4·PCI, con
  m_CH4 tomado del CO₂ de S-220. En el lazo sin evaporadores eso es
  87,32/(6,670 kg/h·50,01 MJ/kg) (A4 §4).
- η por chimenea: g = M_CO2/(M_CH4·w_CO2) = 20,70.
- Retorno: S-209/S-101.
- Makeup: S-211/S-217.
- Flash recuperado: S-201.
- Costo del vapor: la suma de precios de `econ_defaults` (con la η del
  motor de `equipment_ports.UTILITIES["electricity"]`).

Las dos η coinciden porque el caudal de humos del ejemplo salió del mismo
balance (A4 §5). Son una **cota superior**, porque no se modelan las
pérdidas por la envolvente de la caldera. Si el flowsheet no tiene humos,
η vale 0,85, la «efficiency» del servicio `fuel_gas` del repo, que no
tiene fuente. El indicador lo marca como supuesto y avisa; pasa en
`boiler_ft` y `rankine`.

El combustible pesa el 98 % del costo. Por eso el vapor cuesta ≈ precio
del gas / (t de vapor por t de gas) = 300/20,0 ≈ 15 USD/t.

## 3. Comparador

### 3.1 En `main` (con evaporadores)

| Medida | En el base | Cómo se aplica | Estado sin / con | Δ combustible (kg/h) | Δ makeup (kg/h) | Ahorro (USD/año) | % del combustible |
|---|---|---|---|---:|---:|---:|---:|
| Recuperar el revaporizado | presente | «sin»: el vapor de V-201 (S-202) se ventea en vez de ir a MX-101 | warning / warning | 0,390 | 7,249 | 1 088 | 0,96 |
| Retornar condensado | ausente (80 %) | «con»: SP-201 devuelve el 95 % | warning / warning | 0,897 | 115,548 | 3 378 | 2,21 |
| Reparar trampas | presente (sanas) | «sin»: pierna de drenaje tras la caldera con una trampa fallada abierta de 1/16 in a la atmósfera | warning / warning | 0,402 | 7,291 | 1 125 | 0,99 |
| Economizador | presente | «sin»: se saca E-108; humos a 230 °C | warning / warning | 1,698 | 0 | 4 464 | 4,18 |
| Recuperar purga | ausente | «con»: purga → flash a 2,013 bar a (vapor a MX-101) → placas que precalientan el makeup (drenaje a 35 °C) | warning / warning | 0,586 | 5,903 | 1 596 | 1,44 |
| Aislar líneas | presente (el solver no pierde calor) | «sin»: 10 m desnudos por cabezal; correlación | — / warning | 1,334 | 0 | 3 506 | 3,28 |

Todas las variantes tienen el `warning` del base (el aviso de fase de los
evaporadores) y ningún desbalance de masa. La «trampa fallada» suma el aviso
«TRAMPA FALLADA ABIERTA» de A3.1. El revaporizado y la trampa ahorran lo
mismo en kg/h que en el lazo sin evaporadores, porque no dependen de la
carga: V-201 recibe lo mismo y la fuga es la del orificio. Su % baja porque
el lazo es seis veces mayor. El economizador y la purga escalan con el lazo
y mantienen su %.

Variantes re-resueltas:

| Medida | Variante | Vapor (kg/h) | Combustible (kg/h) | η (%) | Makeup (kg/h) | Retorno (%) | Flash rec. (kg/h) | USD/t |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Revaporizado | sin | 820,115 | 41,043 | 94,23 | 231,225 | 74,5 | 0 | 15,35 |
| Retorno | con | 794,392 | 39,756 | 94,23 | 108,428 | 91,3 | 6,833 | 15,21 |
| Trampas | sin | 820,368 | 41,056 | 94,23 | 231,268 | 74,4 | 6,833 | 15,35 |
| Economizador | sin | 812,326 | 42,352 | 90,46 | 223,977 | 75,2 | 6,833 | 15,98 |
| Purga | con | 800,610 | 40,067 | 94,23 | 218,074 | 76,3 | 12,085 | 15,35 |
| (base) | — | 812,326 | 40,653 | 94,23 | 223,977 | 75,2 | 6,833 | 15,35 |

Aislamiento (correlación, no re-resuelto). El DN sale de una velocidad de
diseño de 25 m/s, y la pared se toma a la T del vapor:

| Tramo (divisor) | P (bar a) | T (°C) | DN | L (m) | Desnudo (kW) | Aislado (kW) | Condensado evitado (kg/h) |
|---|---:|---:|---:|---:|---:|---:|---:|
| SP-101 (HP) | 11,013 | 184,1 | 50 | 10 | 5,498 | 0,371 | 9,232 |
| SP-102 (MP) | 5,013 | 165,9 | 15 | 10 | 1,792 | 0,189 | 2,738 |
| SP-103 (LP) | 2,013 | 125,4 | 100 | 10 | 5,257 | 0,356 | 8,017 |
| SP-105 (LP) | 2,013 | 125,4 | 100 | 10 | 5,257 | 0,356 | 8,017 |
| SP-202 (revaporizado) | 2,013 | 120,4 | 15 | 10 | 1,058 | 0,127 | 1,522 |
| **Total** | | | | | **18,862** | **1,399** | **29,526** |

El ahorro se pasa a combustible con la η del caso base:
17,46 kW / (0,9423 × 50,01 MJ/kg) = 1,334 kg/h.

### 3.2 Lazo sin evaporadores (`main` eda2553, antes de #196 y #198)

Es el primer `main` donde se probó el módulo. El ejemplo declaraba la
alimentación y el makeup, y los cerraba Gauss-Newton, con residuo menor
que 4e-7 t/año. Todas las variantes salen `ok`, salvo la trampa fallada,
que sale en `warning`.

| Medida | Estado sin / con | Δ combustible (kg/h) | Δ makeup (kg/h) | Ahorro (USD/año) | % del combustible |
|---|---|---:|---:|---:|---:|
| Revaporizado | ok / ok | 0,390 | 7,249 | 1 092 | 5,84 |
| Retorno al 95 % | ok / ok | 0,161 | 19,243 | 594 | 2,42 |
| Trampa fallada 1/16 in | warning / ok | 0,402 | 7,291 | 1 125 | 6,03 |
| Economizador | ok / ok | 0,279 | 0 | 732 | 4,18 |
| Recuperar purga | ok / ok | 0,096 | 0,969 | 262 | 1,44 |
| Aislar (correlación) | — / ok | 0,519 | 0 | 1 365 | 7,79 |

### 3.3 Verificación a mano de cada medida (tests)

Números del lazo sin evaporadores. Los tests usan las fórmulas, así que
valen en los dos lazos.

| Medida | Cálculo a mano | Simulador | Test |
|---|---|---|---|
| Revaporizado | 6,833 kg/h × (h_g(2,013 bar a) − h_l(15 °C))/(η·PCI) = 0,383 kg/h | 0,390 | ±15 % |
| Retorno | 0,15 × 127,044 × (h_l(108,3 °C) − h_l(15 °C))/(η·PCI) = 0,158 kg/h | 0,161 | ±15 % |
| Retorno (agua) | Δmakeup = 0,15·S-208 + Δpurga = 19,057 + 0,17 | 19,243 | ±0,2 % |
| Trampas | W = 24,24·P[psia]·D²[in] = 6,86 kg/h; 6,86 × (h_g(11,013) − h_l(15))/(η·PCI) | 0,402 | ±15 %; Δmakeup = W + Δpurga ±1 % |
| Economizador | combustible sin = Q_agua/(η₂₃₀·PCI), η₂₃₀ = 90,46 % | 6,949 kg/h | 1e-4 |
| Purga | m_purga·(h_f(11,013) − h_l(35 °C))/(η·PCI) = 0,094 kg/h | 0,096 | ±10 % |
| Aislamiento | aislado < 15 % del desnudo en cada tramo | 7–12 % | — |

## 4. Correlación de pérdidas de tubería

- **Desnuda.** La pared está a la T del vapor (supuesto: sin resistencia
  de condensación ni de pared). La pérdida es convección natural en un
  cilindro horizontal, por Churchill y Chu (1975): Nu = {0,60 +
  0,387·Ra^(1/6)/[1 + (0,559/Pr)^(9/16)]^(8/27)}². Se suma radiación con
  ε = 0,80 (acero oxidado, supuesto). Las propiedades del aire salen de
  Incropera y DeWitt, Tabla A.4, citada de memoria. El ambiente está a
  23,9 °C (75 °F), el de la tabla del DOE.
- **Aislada.** Lana mineral de 50 mm con k = 0,040 W/m·K y forro de aluminio
  con ε = 0,10 (los tres, supuestos). La T del forro sale por bisección:
  conducción radial = convección + radiación.

Comparación con la tabla del U.S. DOE, Steam Tip Sheet #2 (pérdida por
100 ft de tubería desnuda, 75 °F, sin viento, 8 760 h/año; **citada de
memoria, sin página**). Valores en W/m, tabla / correlación:

| DN (in) | 15 psig | 150 psig | 300 psig | 600 psig |
|---|---|---|---|---|
| 25 (1) | 154 / 159 (+3 %) | 313 / 323 (+3 %) | 412 / 421 (+2 %) | 543 / 557 (+2 %) |
| 50 (2) | 258 / 272 (+5 %) | 527 / 557 (+6 %) | 692 / 727 (+5 %) | 922 / 965 (+5 %) |
| 100 (4) | 456 / 495 (+9 %) | 933 / 1 017 (+9 %) | 1 229 / 1 331 (+8 %) | 1 646 / 1 770 (+8 %) |
| 200 (8) | 812 / 920 (+13 %) | 1 690 / 1 897 (+12 %) | 2 228 / 2 488 (+12 %) | 2 991 / 3 313 (+11 %) |
| 300 (12) | 1 158 / 1 340 (+16 %) | 2 415 / 2 769 (+15 %) | 3 194 / 3 634 (+14 %) | 4 303 / 4 844 (+13 %) |

La correlación queda entre +2 y +16 % sobre la tabla. El aislante deja
entre el 4 y el 10 % de la pérdida desnuda, que es el «~90 % de reducción»
que da el mismo Tip Sheet (de memoria). El test pide ±20 % en seis puntos.
Es una comparación de consistencia, no una verificación, mientras la tabla
no se coteje con el PDF.

## 5. Supuestos y fuentes

La red de la sesión rechaza energy.gov, osti.gov, spiraxsarco.com,
web.archive.org y wikipedia.org (proxy, HTTP 403). Todo lo del U.S. DOE y
de los fabricantes se cita **de memoria, sin página**, y queda para cotejar.

| Parámetro | Valor | Fuente o supuesto |
|---|---|---|
| Combustible | gas natural ≈ metano | supuesto, como A4 |
| PCI del metano | 50,01 MJ/kg | ΔcH° de NIST (de memoria), el mismo de A4 |
| g (humos/combustible) | M_CO2/(M_CH4·w_CO2) | balance de carbono de los humos declarados |
| η sin humos | 0,85 | `equipment_ports.UTILITIES["fuel_gas"]`, sin fuente |
| Pérdidas por envolvente de la caldera | no modeladas | supuesto: η es cota superior |
| Precios de gas y electricidad | 300 USD/t, 0,08 USD/kWh | `econ_defaults.py`, perfil activo |
| Precio del agua de reposición tratada | 1 USD/t | **supuesto** (constante en `steam_savings.py`; si un perfil de `econ_defaults` trae `makeup_water`, manda él) |
| η del motor de las bombas | 0,85 | `equipment_ports.UTILITIES["electricity"]`, como el panel económico |
| Horas de operación | 8 760 h/año | convención del simulador (t/año = kg/h × 8,76) |
| Estructura del costo del vapor | combustible + electricidad + agua | Steam System Assessment Tool del U.S. DOE (de memoria) |
| % de retorno | sobre el vapor generado | definición de este módulo |
| Retorno con la medida | 95 % del condensado recogido | supuesto: siempre se pierde algo en drenajes y fugas |
| Retorno sin la medida (si el base retorna todo) | 80 % | el 20 % del ejemplo A4 |
| Trampa fallada | 1/16 in (1,59 mm), C = 0,60, a la atmósfera, en la línea principal tras la caldera | DOE Steam Tip Sheet #1 (de memoria): W = 24,24·P·D², que es Napier con C = 0,60 (`steam_trap.py`); orificio y ubicación, supuestos |
| Economizador | humos 230 → 150 °C | los de A4 (DOE Tip Sheet #3, de memoria) |
| Flash de la purga | a la P del mezclador de vapor de menor presión con puerto libre (MX-101, 2,013 bar a) | cadena de A3.5; DOE Tip Sheet #10 (de memoria) |
| Drenaje de las placas de purga | makeup + 20 K (35 °C) | supuesto; con 10 K el chequeo de F de carcasa y tubos del solver avisa cruce en unas placas |
| Tramo desnudo por cabezal | 10 m | supuesto |
| DN del tramo | el menor con v ≤ 25 m/s | velocidad de diseño de vapor saturado de Spirax Sarco (de memoria) |
| OD por DN | cédula 40 | ASME B36.10M (de memoria) |
| ε del acero desnudo / del forro | 0,80 / 0,10 | supuestos |
| Aislante | lana mineral, 50 mm, k = 0,040 W/m·K | supuestos |
| Aire | ν, k, Pr de 250 a 550 K | Incropera y DeWitt, Tabla A.4 (de memoria) |

## 6. Cambio en el solver

`steam_station.propagate_demand_upstream` lleva aguas arriba un caudal
fijado por demanda: el vapor del desaireador, el agua del DSH y, con #198,
el makeup. Antes solo cruzaba bloques de 1 entrada y 1 salida. Ahora cruza
también el mismo lado de un equipo de 4 puertos (`shell_out` → `shell_in`,
`tube_out` → `tube_in`). Sin eso, con #198, las placas de la purga cortaban
la propagación del makeup: la variante «con purga» salía en `error` (734 kg/h
de makeup en vez de 218). Ningún ejemplo tiene un intercambiador en esos
caminos, así que nada cambia en `main` (test
`test_demanda_cruza_el_mismo_lado_de_un_intercambiador`). Goldens sin
cambio.

## 7. Qué no entra y pendientes

- **Panel en la interfaz** (A5.2). El módulo devuelve todo lo que el panel
  mostraría (`comparar` → filas con las dos variantes); falta la vista.
- **Retorno al 100 %.** Con fracción 0 en la salida de un divisor activo,
  el solver deja las dos salidas a 25 °C (la del retorno también), y el
  desaireador pide más vapor. La medida usa 95 %. No se tocó el solver: es
  otro PR.
- **Chequeo de F en las placas.** `hx_warnings` aplica a las placas
  (`Heat exch. — flat plate`) el criterio F ≥ 0,75 de carcasa y tubos. Las
  placas son en contracorriente: no corresponde. Por eso el drenaje de la
  purga se dejó en makeup + 20 K.
- **Economizador ausente.** Agregarlo pide los humos de la caldera, y
  ningún ejemplo sin economizador los tiene: la medida dice «no aplica».
- **Pérdidas por envolvente.** No se modelan (radiación de la caldera,
  típicamente 1–2 % según el DOE, de memoria). η es una cota superior.
- **Fuentes.** Cotejar con los PDF del DOE (Tip Sheets #1, #2, #3, #8,
  #10 y #12, SSAT) y de Spirax Sarco, con página, cuando la red lo permita.

## 8. Pruebas

`tests/test_a5_ahorro_vapor.py`, 38 casos:

- Indicadores contra cálculo a mano con las corrientes del ejemplo: η directa
  y por chimenea, retorno, makeup, purga, flash y costo del vapor; η supuesta
  sin humos (`boiler_ft`); sin lazo no hay indicadores (`pasteurizer`).
- Comparador: no modifica el flowsheet; base re-resuelto con el mismo estado
  que el ejemplo; seis medidas con su estado; variantes sin error y con la
  masa cerrada; cada medida ahorra (signo); orden de magnitud en % del
  combustible para las que escalan con el lazo; cálculo a mano de cada una
  (§3.3).
- Correlación: Churchill y Chu a mano, seis puntos de la tabla del DOE ±20 %,
  aislado entre el 3 y el 12 % del desnudo.
- La propagación de demanda cruza el mismo lado de unas placas y se detiene
  en un caudal fijado.

Las 38 pasan en `main` 5d683a5 y pasaban en eda2553, antes de #196 y #198.
