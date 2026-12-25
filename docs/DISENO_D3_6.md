# D3.6 — Diseño: separadores que dejan el gas sobresaturado y vapor bajo su saturación

**Estado:** documento de diseño para que Karma decida. Al medir no se
cambió ningún archivo del repo. **Fecha:** 2026-12-25. La opción D-b del
detector (§0) se implementó aparte, en la rama
`claude/zealous-johnson-qqt4r9-d3-6-detector`; el resto espera la decisión
de Karma (§8 del roadmap).

**Base medida:** rama `claude/zealous-johnson-qqt4r9-d3-2-ejemplos` en
081857b (PR #197, D3.2 con el detector en `warning`). `main` (eda2553) todavía
no tiene D3.2, así que D3.6 tiene que partir de #197 ya mergeado.

**Cómo se midió.** Todas las variantes se aplican al JSON **en memoria** y
se resuelven con el solver de esa rama. Los scripts están en
`tools/diseno/`:

| Script | Qué hace |
|---|---|
| `d36_exp.py` | utilidades: cargar el JSON, modificarlo, resolver, comparar el golden (`export_examples.golden`) |
| `d36_prcheck.py` | flash Peng-Robinson (`eos.flash_TP_eos`, el mismo del solver) de cada corriente marcada, a su T y P |
| `d36_haber.py`, `d36_haber3.py` | `haber_rec` con flash en V-101 (40 y −10 °C) y con más iteraciones |
| `d36_rest.py <clave>` | `industrial`, `hno3`, `smr_eq`, `boiler_ft` y `boiler_ft2` |
| `d36_maincomp.py` | qué marcaría el detector si evaluara las corrientes que solo declaran `main_component` |

Se ejecutan desde la raíz de un checkout de esa rama con
`PYTHONPATH=. QT_QPA_PLATFORM=offscreen python tools/diseno/<script>`.
`d36_haber2.py` es la prueba de `max_iter` (200 y 1000) del lazo con flash.

Las presiones de saturación del agua salen de IF97 (`steam_tables.py`,
verificado 44/44). Las del NH₃ y el metanol salen de Peng-Robinson o de
Antoine, igual que en el detector. Las fuentes bibliográficas sin página
verificada llevan la marca «de memoria».

---

## 0. Hallazgo transversal: la cota del detector deja de valer a alta presión

`flowsheet_consistency_audit.saturation_phase_check` decide que un vapor
está sobresaturado cuando `y_i·P > (1 + 5 %)·Psat_i`
(`flowsheet_consistency_audit.py:464-468`). El comentario de
`:361-364` lo justifica así: en un líquido estable `x_i·γ_i ≤ 1`, de modo que
`y_i·P > Psat_i` obliga a condensar. Ese razonamiento es Raoult modificado:
supone que el vapor es ideal (φ_i = 1) y no cuenta el factor de Poynting del
líquido. El criterio completo es
`y_i·φ_i·P = x_i·γ_i·Psat_i·φ_i^sat·exp[∫v_i^L dP/RT]`
(Smith, Van Ness y Abbott, *Introduction to Chemical Engineering
Thermodynamics*, 7.ª ed., cap. 14, ec. 14.1; **de memoria**). A 80–200 bar,
con un gas rico en H₂, el cociente `y_i·P/Psat_i` en equilibrio (el «factor
de realce») es mayor que 1 (Prausnitz, Lichtenthaler y de Azevedo,
*Molecular Thermodynamics of Fluid-Phase Equilibria*, 3.ª ed., cap. 10;
**de memoria**). Así que la cota del detector puede marcar gases que están
en equilibrio.

Para separar lo real de lo artificial, se hizo un flash PR de cada corriente
marcada a su propia T y P (`d36_prcheck.py`). Es el mismo modelo que usa el
solver cuando un flash lleva supercríticos (`flowsheet_solver.py:2867-2897`,
`_flash_method`; `:2900`, `_solve_flash_eos_block`), con k_ij = 0
(`eos.py:261`).

| Ejemplo | Corriente | T [°C] | P [bar] | y·P/Psat (detector) | Flash PR: V/F másico | Qué condensa según PR |
|---|---|---|---|---|---|---|
| haber_rec | S-gases, S-recycle | 40,0 | 200 | 66,7/15,6 = 4,3 | 0,691 | 60,7 % del NH₃ |
| haber_rec | S-mix | 48,3 | 200 | 52,6/19,5 = 2,7 | 0,875 | 29,3 % del NH₃ |
| industrial | S-2 | 40,0 | 80 | 0,518/0,074 = 7,0 | 0,991 | 81,4 % del agua |
| industrial | S-3 | 40,4 | 80 | 0,367/0,0758 = 4,8 | 0,994 | 73,1 % del agua, 1,7 % del metanol |
| industrial | S-V201-vapor (= S-purge, S-rec-cold) | 40,0 | 79 | 0,575/0,354 = 1,6 | **1,000** | nada |
| industrial | S-recycle | 41,5 | 80 | 0,582/0,379 = 1,5 | **1,000** | nada |
| hno3 | A9b-gas-NOx | 50,0 | 4,5 | 0,277/0,124 = 2,2 | 0,976 | 60,5 % del agua |
| smr_eq | S-mix | 171,9 | 25 | 18,7/8,26 = 2,3 | 0,372 | 81,4 % del agua |

Dos conclusiones:

1. **En `industrial`, cuatro de las seis corrientes marcadas no están
   sobresaturadas según el propio solver.** V-201 ya es un flash PR
   (`flash_active`, 40 °C, 79 bar) y su gas sale en equilibrio PR. El
   detector lo contradice, y eso va contra su propio criterio de diseño
   («el modelo es el mismo que usa el solver, para no contradecirlo»,
   `docs/D3_EJEMPLOS_WARNING.md`, D3.2). El factor de realce de 1,6 que da PR
   con k_ij = 0 para metanol en gas de síntesis a 79 bar es incierto. Una
   estimación con el factor de Poynting (1,13 con v^L = 40,7 cm³/mol) y un
   φ de virial cercano a 0,93 daría alrededor de 1,2 (**de memoria** los
   segundos coeficientes de virial). Ninguna de las dos cifras es un dato
   medido.
2. **En `haber_rec`, `hno3`, `smr_eq` y en el agua de `industrial` la
   sobresaturación es real:** la ve también PR, y por factores (2 a 7) que
   ningún realce explica.

### Opciones para el detector (afecta a `industrial` y a la opción A de `haber_rec`)

| | Opción | Qué movería | Riesgo |
|---|---|---|---|
| D-a | Dejarlo como está | Nada. `industrial` sigue con 6 avisos, cuatro de ellos falsos | El aviso contradice al flash del solver y enseña algo incorrecto. |
| D-b | No evaluar con la cota ideal las salidas vapor de un flash `eos` cuando están a la T y P del flash (o a menos de 1 K y 1 % de esas). Motivo nuevo `flash_eos` en el segundo valor que devuelve la función. | `industrial`: S-V201-vapor, S-purge y S-rec-cold dejan de avisar. S-recycle (41,5 °C, 80 bar, salida del compresor) necesita la regla de la opción D-c o una tolerancia en T. | Mínimo: no cambia el umbral y se limita a donde el solver ya hizo un equilibrio de fugacidades. |
| D-c | Para vapores con no condensables y P > ~10 bar, usar un flash PR (V/F < 0,999 ⇒ aviso) en vez de la cota ideal | `industrial`: las 4 corrientes de V-201 dejan de avisar y S-2/S-3 siguen. Los demás casos de la tabla siguen avisando. | PR con k_ij = 0 da mal la Psat del agua (0,110 frente a 0,1235 bar de IF97 a 50 °C, −11 %). Para el agua habría que seguir con IF97. Es más código y otro umbral (10 bar) que es un supuesto. |

**Recomendación: D-b.** Quita los falsos positivos de V-201 sin agregar
umbrales, con el mismo argumento que ya usa el detector: no contradecir al
solver. Para S-recycle, lo más limpio es aceptar ±2 K y ±2 % alrededor del
estado del flash de origen, siguiendo la corriente por bloques sin cambio de
composición (compresor y válvula). Si eso parece demasiado, que S-recycle
quede marcada y se documente.

---

## 1. `haber_rec`: V-101 deja 49,6 % másico de NH₃ en el gas a 200 bar y 40 °C

**Qué pasa físicamente.** Hoy el gas del separador (S-gases) lleva el 33 %
molar de NH₃, y a 40 °C la Psat del NH₃ es 15,6 bar. En equilibrio con NH₃
líquido el gas tendría 7,8 % molar por Raoult y 16,7 % por PR con k_ij = 0.
Más de la mitad del NH₃ que hoy recircula debería salir como líquido. En las
plantas reales el gas del lazo se enfría con refrigeración por debajo de
0 °C, y el gas del separador queda con unos pocos por ciento molares de NH₃
(Appl, *Ammonia: Principles and Industrial Practice*, Wiley-VCH, 1999;
**de memoria**, sin página).

**Por qué lo produce el modelo.** V-101 no tiene flash ni recuperaciones
(`flash_active = false`, sin `component_recoveries`). Sus salidas están
fijadas en el JSON:

- S-NH₃ con `mass_flow_locked = 950` y NH₃ puro;
- S-gases con `composition_locked` y la composición
  {NH₃ 0,4965; H₂ 0,0875; N₂ 0,416}.

El caudal de S-gases sale por diferencia (`flowsheet_solver.py:849-860`, una
sola salida desconocida). Como la composición del gas está fijada, impone la
del reciclo y la de todo el lazo (S-mix tiene 41,4 % de NH₃ antes del
reactor). El reparto es un dato declarado, no un equilibrio.

**Medido** (`d36_haber.py`, `d36_haber3.py`). Unidades del ejemplo:
t/año.

| Variante | Estado | S-NH₃ | S-gases (NH₃ % másico) | Reciclo | Purga | F-101 [kW] | V-101 [kW] | phase_saturation |
|---|---|---|---|---|---|---|---|---|
| H0 hoy | warning | 950 (fijo) | 5 050 (49,6 %) | 5 000 | 50 | 222,3 | −276,7 | S-mix, S-gases, S-recycle |
| H1 flash PR en V-101 a 40 °C y 200 bar | **error** con `MAX_ITER = 30`; warning con `max_iter = 400` | 986,1 (97,4 % NH₃; 2,3 % N₂ y 0,3 % H₂ disueltos) | 1 403,5 (27,3 %) | 1 389,6 | 13,9 | 89,1 | −128,4 | S-gases, S-recycle (por la cota ideal, §0) |
| H1′ flash PR a −10 °C | igual que H1 | 990,8 | 934,2 (6,8 %) | 925,0 | 9,2 | 70,9 | −119,9 | S-gases, S-recycle |

Con el flash, el error del solver es «composición/caudales no
convergieron»: el lazo necesita entre 100 y 400 iteraciones de composición
(60 y 100 fallan, 400 converge). En los dos casos queda el `energy_warning`
de V-102 → S-purge (la purga se expande a 1 atm con T fijada), que ya existe
hoy. Por eso `haber_rec` sigue en `warning` aunque se arreglara el
separador.

Claves del golden que cambian con H1 (con `max_iter = 400`):
`hash_composition`, `hash_mass_flow`, `sum_abs_mass_flow` (33 050 →
14 962), `sum_duty` (−60,296 → −60,462) y `max_energy_imbalance` (129,98 →
129,01). `ISBL` no cambia porque todos los bloques tienen `S_locked`. Con
H1′ cambian además `hash_temperature` y `sum_abs_temperature`. Sí cambian
la economía (NH₃ vendido 950 → 986 t/a) y la prueba
`test_wegstein_vectorial`, que hoy acepta exactamente los avisos de S-gases,
S-mix y S-recycle y mide la convergencia de este lazo.

**Opciones.**

| | Opción | Qué mueve | A favor | En contra |
|---|---|---|---|---|
| A | V-101 como flash PR (40 °C, 200 bar). Se liberan la composición de S-gases y el caudal de S-NH₃, más el detector D-b (§0) y la convergencia del lazo (subir `max_iter` para este caso o acelerar la composición del reciclo) | Golden de `haber_rec` (5 claves de arriba), economía, `test_wegstein_vectorial` | El separador separa por equilibrio. El reciclo baja a lo que permite la física. Sin D-b los avisos siguen, ahora por la cota ideal. | Toca la convergencia (hoy da `error` con 30 iteraciones). PR con k_ij = 0 para NH₃–H₂–N₂ no tiene fuente: sobrestima el NH₃ del gas frente a los «pocos %» de planta y disuelve 2,6 % de N₂+H₂ en el producto. |
| A′ | Igual que A, pero a −10 °C (separador refrigerado) | Además, T del lazo frío | Más cerca de una planta real. | Exige un enfriador con refrigeración que el diagrama no tiene. Sin él, la T de −10 °C sería una declaración sin equipo detrás. |
| B | Mantener el reparto fijo y declarar en S-gases una composición saturada (Raoult o PR) | Lazo completo | Sin flash. | **No es viable solo con datos.** La composición de S-gases fija la del reciclo, pero la salida del reactor de equilibrio la calcula el solver. Con otro NH₃ en el gas, V-101 deja de cerrar por componente; habría que reespecificar el reactor. |
| C | Aceptar el aviso como límite didáctico y documentarlo en el ejemplo | Nada | Cero riesgo. | El ejemplo enseña un lazo que recircula NH₃ que debería condensar. |

**Recomendación: A a 40 °C, junto con D-b, en un PR propio** que incluya la
convergencia (medida: con 400 iteraciones converge al mismo estado). A
40 °C el lazo enfría con agua y no requiere un equipo nuevo; la cifra de PR
queda declarada como modelo sin k_ij. Si Karma prefiere no tocar la
convergencia ahora, que sea C, con el aviso documentado en el ejemplo.

---

## 2. `industrial`: metanol en el gas de V-201 y agua en el gas fresco

### 2a. V-201 (S-V201-vapor, S-purge, S-rec-cold, S-recycle)

**Qué pasa.** V-201 es un flash PR a 40 °C y 79 bar
(`flowsheet_solver.py:2900-3013`). Su gas sale en equilibrio PR, con 0,73 %
molar de metanol; Raoult daría 0,44 %. La diferencia es el factor de
realce de la §0, no un reparto mal declarado.

**Opciones:** D-a, D-b o D-c de la §0. **Recomendación: D-b.** Sin tocar
el ejemplo, deja de avisar en tres corrientes (S-recycle según la regla que
se elija).

### 2b. Gas fresco: S-2 y S-3 (agua)

**Qué pasa.** El gas fresco (1,1 % másico de agua) se comprime a 80 bar y
se enfría a 40 °C en E-101, sin separador de condensado. A 40 °C condensa el
81 % de esa agua (PR), unos 450 t/a. Una planta real pone un separador de
condensado a la salida del enfriador (Ullmann, «Methanol»; **de memoria**).

**Por qué lo produce el modelo.** El diagrama no tiene separador: S-2 va
de E-101 a M-101 declarada `gas`, con `phase_locked`.

**Medido** (`d36_rest.py industrial`):

| Variante | Resultado |
|---|---|
| I1: separador V-101 (flash PR a 40 °C y 80 bar) entre E-101 y M-101 | Separa 446,6 t/a de agua. El crudo pasa de 1,13 % a 0,21 % de agua. **T-201 falla** («FUG no convergió»: con LK metanol, HK agua y x_D,LK = 0,99, la alimentación ya tiene 99,2 % de metanol). `error`, 1 error de masa y 1 de energía. |
| I2: I1, T-201 con x_D,LK = 0,999 y S-2 bifásica (Dalton e IF97: 14,2 % del agua en el vapor) | La columna vuelve a funcionar: S-MeOH 47 481 t/a al 99,77 %, rehervidor 231,5 → 227,7 kW. Pero **el reciclo no converge** (`recycle_solutions[0].converged = False`, también con `max_iter = 1000`), así que el estado es `error`. ISBL +0,25 % (un recipiente más). Siguen avisando las 4 corrientes de V-201 y S-2g (§0). |
| D3.2 ya probó dejar S-2 bifásica sin separador | M-101 «evapora» el agua en S-3 y la baja de 40,4 a 35,2 °C. |

**Opciones.**

| | Opción | Qué mueve | Comentario |
|---|---|---|---|
| A | Separador de condensado tras E-101, T-201 a x_D,LK = 0,999 y arreglo de la convergencia del reciclo | Casi todo el golden de `industrial` (n_blocks 30 → 31, n_streams 35 → 37, hashes de masa, composición, T, P y calidad, ISBL) | Es lo físicamente correcto, y el metanol AA del mercado exige ≥ 99,85 % (ASTM D1152 / IMPCA; **de memoria**). Pero hoy da `error`: es una tarea de solver, no de datos. |
| B | S-2 bifásica sin separador (patrón D3.2) | T de S-3 y lo que siga | El mezclador revaporiza el condensado: cambia un aviso por un estado artificial. No se recomienda. |
| C | Aceptar el aviso de S-2/S-3 como honesto | Nada | El diagrama simplificado no tiene separador, y el aviso lo dice. |

**Recomendación: D-b ya; para el agua, C ahora y A como tarea nueva**
(«separador de condensado de `industrial` + especificación de T-201 +
convergencia del reciclo»). Con D-b, `industrial` queda en `warning` solo
por S-2 y S-3, que sí son reales.

---

## 3. `hno3`: V-201 deja 4 % másico de agua en el gas a 50 °C y 4,5 bar

**Qué pasa físicamente.** A 50 °C la Psat del agua es 0,1235 bar (IF97). El
gas puede llevar como máximo 2,75 % molar de agua y lleva 6,1 %. En el
enfriador-condensador real además se forma ácido débil (NO₂ + agua), que el
ejemplo no modela (Ullmann, «Nitric Acid»; **de memoria**).

**Por qué lo produce el modelo.** V-201 reparte por recuperaciones
declaradas: `component_recoveries = {liquido_fondo: {water: 0,65}}`
(`component_recovery.py:30`, llamado desde `flowsheet_solver.py:5585`).
Además, A8 (su alimentación) declara `component_vapor_fractions` con el
agua en 0, es decir, toda líquida. El separador recibe toda el agua como
líquido y manda el 35 % al gas: V-201 tiene que **revaporizarla** y carga
+41,8 kW (un recipiente que calienta).

**Medido** (`d36_rest.py hno3`):

| Variante | Estado | A9 condensado | A9b agua | V-201 | E-203 | R-301 | R-401 | Producto |
|---|---|---|---|---|---|---|---|---|
| N0 hoy | warning (A9b) | 1 031 | 3,98 % | +41,8 kW | −200,4 | −203,8 | −136,9 | 6 119,6 t/a, 57,7 % HNO₃ |
| N1 reparto por Dalton e IF97: agua al líquido 0,8492; A8 con agua en vapor 0,1508; A11 recalculada (0,2252) | **ok** | 1 347,5 | 1,75 % | 0 | −182,4 | −177,7 | −137,3 | **sin cambio** |
| N2 V-201 como flash PR | **error** | 1 367,4 | 1,61 % | — | — | — | −0,66 | 1 517,6 t/a de agua: R-401 deja de producir ácido |

En N2, el líquido del flash lleva N₂, O₂ y NO con fracción ~0 en su
composición. El auditor da «[thermo_missing] A9-condensado-agua: entalpía no
disponible», R-401 no conserva H ni O y el producto sale como agua.

Claves del golden que cambian con N1: `overall_status` (warning → ok),
`hash_composition`, `hash_mass_flow`, `hash_temperature`,
`hash_vapor_fraction`, `sum_abs_mass_flow` (253 478,2 → 253 162,1),
`sum_abs_temperature` (+0,02 %), `sum_abs_vapor_fraction` (6,547 → 6,585) y
`sum_duty` (−585,696 → −585,788). `ISBL` no cambia.

El producto no cambia porque el agua de A9 (bombeada) y la de A9b terminan
las dos en R-401: el reparto de V-201 no toca el balance de agua del
absorbedor.

**Opciones:** N1 (patrón D3.2: asignación declarada, no flash); N2 (flash
PR; medido, rompe R-401); N3 (aceptar).

**Recomendación: N1.** Lleva `hno3` a `ok`, no cambia el producto, y
corrige además la revaporización espuria de V-201 (+41,8 kW → 0) y la
incoherencia de A8. Es el mismo criterio con el que D3.2 corrigió A11, con
`test_d3_2_fase_imposible.py` (saturación al 1 %) extendido a A8 y A9b.

---

## 4. `smr_eq`: vapor de proceso a 200 °C y 25 bar (T_sat = 224,0 °C)

**Qué pasa físicamente.** Vapor a 25 bar y 200 °C no existe: es líquido
subenfriado. Además, el vapor saturado (224 °C) mezclado con el metano del
compresor (129,7 °C) **condensa en parte**. La mezcla tiene 75 % molar de
agua, p_agua = 18,75 bar y punto de rocío de 209,1 °C (IF97, Dalton), y la
mezcla adiabática queda debajo. En la práctica se usa vapor sobrecalentado y
la mezcla vapor-gas se precalienta a 450–650 °C antes del reformador
(Rostrup-Nielsen, *Catalytic Steam Reforming*, 1984; **de memoria**).

**Por qué lo produce el modelo.**

- S-vapor tiene `temperature_locked = 200` en el JSON. A2.1 la evalúa como
  vapor saturado a 200 °C (`stream_enthalpy._if97_vapor_h`, p_ef = min(p,
  p_sat(T))).
- S-mix tiene la T fijada en 171,9 °C, el valor de la mezcla adiabática con
  el modelo anterior.
- El detector no ve S-vapor porque no tiene composición, solo
  `main_component` (`flowsheet_consistency_audit.py:431-433`, motivo
  `sin_composicion`). Avisa en S-mix.

**Medido** (`d36_rest.py smr_eq`, con S-mix libre salvo en S2):

| S-vapor [°C] | S-mix [°C] | Rocío de la mezcla (IF97) | phase_saturation | Estado | F-101 [kW] | M-101 [kW] |
|---|---|---|---|---|---|---|
| 200 (hoy, S-mix fijada) | 171,9 | 209,1 | S-mix | warning | 147,3 | −0,83 |
| 224 (saturado) | 177,7 | 209,1 | S-mix | warning | 145,4 | 0 |
| 250 | 203,4 | 209,1 | S-mix | warning | 137,0 | 0 |
| **300** | **245,4** | 209,1 | — | **ok** | 123,2 | 0 |
| 350 | 283,4 | 209,1 | — | ok | 110,7 | 0 |
| S2: 300 con S-mix fijada en 171,9 | 171,9 | 209,1 | S-mix | warning | 147,3 | −24,1 (duty espurio del mezclador) |

Claves del golden que cambian con 300 °C y S-mix libre: `overall_status`
(warning → ok), `hash_temperature`, `sum_abs_temperature` (2 273,6 →
2 447,1) y `sum_duty` (−21,31 → −44,56: F-101 calienta 24 kW menos y M-101
pasa a 0). `ISBL` no cambia.

**Ampliar el detector a corrientes con solo `main_component`**
(`d36_maincomp.py`, 10 corrientes así en los 66 ejemplos) marcaría
smr_eq S-vapor y también **pineapple S-vap1 y S-vap2**: vapor de agua a 85
y 60 °C declarado a 1 atm, el mismo pendiente que A2 dejó a Karma.
`pineapple` pasaría de `ok` a `warning`.

**Opciones.**

| | Opción | Qué mueve |
|---|---|---|
| A | S-vapor a 300 °C (sobrecalentado 76 K) y S-mix libre (la calcula el mezclador) | Las 4 claves de arriba; `smr_eq` pasa a `ok` |
| B | S-vapor saturado (224 °C) y S-mix libre | `smr_eq` sigue en `warning`: la mezcla condensa (177,7 °C < 209,1 °C). Corrige un dato y enseña por qué hace falta sobrecalentar. |
| C | Aceptar | Nada |
| + | Ampliar el detector a `main_component` (aparte) | `pineapple` a `warning`, salvo que se corrija a la vez |

**Recomendación: A** (300 °C es un supuesto de diseño con margen: la mezcla
queda 36 K sobre su rocío). Ampliar el detector en el mismo PR solo si se
corrige también `pineapple`. Si no, anotarlo como tarea aparte.

---

## 5. `boiler_ft`: vapor a 155,3 °C y 10,013 bar (T_sat = 179,9 °C) y BFW a 105 °C y 1 atm

**Qué pasa físicamente.** 155,3 °C es la T_sat de 5,48 bar. A 10 bar ese
estado es líquido. El BFW a 105 °C y 1,013 bar también es imposible como
líquido: su Psat es 1,209 bar, y un desaireador opera a unos 0,2 bar g, a
~105 °C (Spirax Sarco, *The Steam and Condensate Loop*, bloque
«Deaerators»; **de memoria**). El ejemplo fija a la vez el caudal (90 000
t/a = 2,854 kg/s), el duty (6 000 kW) y la T del vapor: está
sobreespecificado.

**Por qué lo produce el modelo.** El duty está fijado (`duty_locked`) y la
T de S-steam también. El balance invertido da 22,5 °C y `_try_set`
(`flowsheet_solver.py:1616-1651`) respeta la declaración y emite el
`energy_warning`.

**Medido** (`d36_rest.py boiler_ft` y `boiler_ft2`):

| Variante | Estado | phase_saturation | B-101 [kW] | Caudal | max_energy_imbalance |
|---|---|---|---|---|---|
| B0 hoy | warning | S-bfw, S-steam | 6 000 (fijo) | 90 000 | 599,5 |
| B1 saturado a 10,013 bar (179,94 °C), duty fijo | warning | S-bfw | 6 000 | 90 000 | 670,9 |
| B2 saturado, duty libre | warning | S-bfw | 6 671,0 | 90 000 | 3,75 (bomba) |
| B3 saturado, duty fijo, caudal libre | **error** (el solver no despeja el caudal: queda en 0) | — | 6 000 | 0 | 6 000 |
| B4 P de 5,48 bar (ΔP de bomba 4,47), duty libre | warning | S-bfw | 6 599,5 | 90 000 | 1,86 |
| **B5′** saturado a 10 bar, duty libre, S-bfw a 1,3 bar (`pressure_lock_origin = user`, ΔP 8,713) | **ok** | — | 6 671,0 | 90 000 | 3,63 |
| **B6** saturado a 10 bar, duty 6 MW fijo, BFW a 1,3 bar, caudal = 6 000/Δh = 80 948 t/a (2,567 kg/s) | warning*, sin phase_saturation | — | 6 000 | 80 948 | 3,27 |

\* En B6 el único aviso es «T calc = 179,9 °C pero declarada 179,94 °C»,
por redondear T_sat a 2 decimales en la prueba. Con T_sat sin redondear
queda en `ok`. Hay que verificarlo en el PR.

Claves del golden: con B5′ cambian `overall_status` (→ ok), `ISBL`
(1 243 963 → 1 274 755, +2,5 %), `hash_pressure_bar`, `hash_temperature`,
`max_energy_imbalance`, `sum_abs_pressure_bar`, `sum_abs_temperature` y
`sum_duty` (6 003,75 → 6 674,58). Con B6 cambian también `hash_mass_flow` y
`sum_abs_mass_flow` (270 000 → 242 844); `ISBL` baja a 1 239 967 (−0,3 %).

**Opciones.**

| | Opción | Dato que se conserva |
|---|---|---|
| A (B5′) | Vapor saturado a 10 bar, BFW a 1,3 bar, duty libre | El caudal de 90 000 t/a; la caldera pasa a 6,67 MW |
| B (B6) | Vapor saturado a 10 bar, BFW a 1,3 bar, duty 6 MW, caudal 2,567 kg/s | Los 6 MW del rótulo del ejemplo |
| C (B4) | Bajar la presión del vapor a 5,48 bar para que 155,3 °C sea saturado, duty libre | La T declarada; además hay que arreglar el BFW |
| D | Aceptar | Nada |

**Recomendación: B.** El manifest rotula el ejemplo «Caldera pirotubular
(BFW → vapor de proceso, **6 MW**)», así que el dato de diseño es el duty.
El caudal que resulta, 2,567 kg/s, es el mismo S que ya calcula A2.6
(`docs/A2_IF97_SOLVER.md`, «Con el dato corregido a vapor saturado a 10 bar
el S sería 2,567 kg/s»). Si Karma considera que el dato es el caudal, A. El
BFW a 1,3 bar es un **supuesto** (desaireador a ~0,2–0,3 bar g, con un 5 %
de margen sobre la Psat de 1,209 bar que exige el detector).

---

## 6. Resumen

| Ejemplo | Causa | Recomendación | Estado medido | Goldens |
|---|---|---|---|---|
| haber_rec | Reparto fijo de V-101 (composición del gas fijada) | Flash PR a 40 °C + D-b + convergencia del lazo (PR propio); si no, aceptar | sigue `warning` por V-102 (ya existente) | 5 claves de haber_rec; `test_wegstein_vectorial` |
| industrial V-201 | **Falso positivo** de la cota ideal a 79 bar | D-b en el detector | — | ninguno (el detector no entra en el golden salvo por `overall_status`) |
| industrial S-2/S-3 | Falta el separador de condensado | Aceptar ahora; tarea nueva para el separador, T-201 y la convergencia | `warning` (real) | — |
| hno3 | Recuperación de agua fija (0,65) y A8 incoherente | N1, Dalton e IF97 | **ok** | 9 claves de hno3 |
| smr_eq | Vapor a 200 °C y 25 bar; S-mix fijada | S-vapor a 300 °C, S-mix libre | **ok** | 4 claves |
| boiler_ft | Vapor bajo saturación, BFW sobre su burbuja, sobreespecificado | B: 6 MW, saturado a 10 bar, 2,567 kg/s, BFW a 1,3 bar | ok (con T_sat sin redondear) | 9 claves |

Orden sugerido: (1) hno3, smr_eq y boiler_ft, que son solo datos y llegan a
`ok`; (2) D-b en el detector; (3) haber_rec con convergencia; (4) separador
de `industrial` como tarea nueva.
