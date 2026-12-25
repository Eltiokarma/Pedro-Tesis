# D2 — Ejemplo dedicado al compresor axial (`axial_compressor`)

**Fecha:** 2026-12-24 · **Tarea:** D2 del `docs/ROADMAP.md` · **Base:** la
rama de D4 (`claude/zealous-johnson-qqt4r9-d4-centrifuga`, PR #167), porque
las dos tocan `data/examples/_golden.json`.

`docs/AUDITORIA_MOTOR_2026-11.md` dejó anotado que ningún ejemplo usaba el
bloque «Compressor — axial»: los casos que parecían cubrirlo eran turbinas
de vapor mal identificadas. `tests/test_ciclo4.py` lo tenía como excepción
declarada. Este PR agrega el ejemplo y quita la excepción.

## El caso: compresor de una turbina de gas simple

**Clasificación** (`docs/VERIFICACION_SOLVER_TRANSITORIO.md`): **adaptación
documentada**. El punto de diseño es el del ejemplo de diseño de compresor
axial de Saravanamuttoo, Rogers, Cohen y Straznicky, *Gas Turbine Theory*,
cap. 5 («Axial flow compressors», diseño de un compresor para una turbina
de gas simple a nivel del mar, en condición estática). No es un equipo
comercial con nombre: es el caso de texto con que se enseña el diseño de
este equipo, y por eso trae todos los datos que pide el bloque.

| Parámetro | Valor en el ejemplo | Fuente o derivación |
|---|---|---|
| Caudal de aire | 20 kg/s = 630 720 t/a | Fuente (20 kg/s). t/a con 8760 h/a, `SEC_PER_YEAR` del repo. |
| Condición de entrada | 1,01 bar y 288 K (14,85 °C) | Fuente (atmósfera estándar a nivel del mar). |
| Relación de presión | 4,15, salida 4,1915 bar (ΔP = 3,1815 bar) | Fuente (r = 4,15). La salida es 4,15 × 1,01. |
| Rendimiento politrópico | η∞ = 0,90 | Fuente. |
| Rendimiento isentrópico (el que lee el bloque) | **0,8785** | **Derivado**: η_c = (r^((γ−1)/γ) − 1) / (r^((γ−1)/(γ·η∞)) − 1) con γ = 1,4, que es el γ de la fuente. Da T02 = 452,48 K, igual que la fuente. |
| Eficiencia mecánica | 0,95 | **Supuesto del modelo**: es el valor fijo de `compressor_thermo.gas_machine_for_stream` y el bloque no lo expone. La fuente no la da. |
| Composición del aire | N₂ 0,7556, O₂ 0,2315, Ar 0,0129 (masa) | Aire seco de la *U.S. Standard Atmosphere 1976* (molar: N₂ 78,084 %, O₂ 20,9476 %, Ar 0,934 %, CO₂ 0,0314 %), pasado a masa con las M del catálogo y redondeado a 4 cifras. **Supuesto declarado:** el CO₂ se suma al N₂ y los gases nobles menores (0,003 %) se reparten al normalizar. Masa molar 28,96 kg/kmol. Hasta D2.1 el argón también iba sumado al N₂ (N₂ 0,7686, O₂ 0,2314; 28,84 kg/kmol) porque `thermo_db` no tenía su Cp de gas. |

La fuente usa aire como gas ideal con cp = 1,005 kJ/(kg·K) y γ = 1,4
constantes. El solver usa el Cp(T) de N₂, O₂ y Ar del catálogo, así que no se
espera la misma T al décimo de grado. (Valores con el aire de D2.1;
los de D2, sin argón, están en la sección de D2.1.)

## Resultado contra la fuente

| Magnitud | Fuente | Solver | Diferencia |
|---|---|---|---|
| T de salida | 452,5 K | 451,1 K (178,00 °C) | −1,4 K |
| Aumento de T | 164,5 K | 163,1 K | −0,8 % |
| Trabajo sobre el gas | 20 × 1,005 × 164,5 = 3306 kW | 3304 kW | −0,06 % |
| Potencia al eje (con η_m = 0,95) | — | 3478 kW | — |
| Etapas enfriadas | ninguna (una carcasa adiabática de 7 escalonamientos) | 1 sección, Q interenfriado = 0 | — |

Estado del solver: **`ok`**, sin avisos.
`tests/test_d2_compresor_axial.py` fija estas comparaciones.

## Lo que hubo que corregir en el solver para que el ejemplo sea honesto

`compressor_thermo.gas_machine_for_stream` reparte toda compresión de
relación mayor que 4 en «etapas» con interenfriado hasta la T de succión.
Eso vale para un centrífugo o un alternativo de varias etapas, pero un
compresor axial comprime en una sola carcasa adiabática y no lleva
interenfriadores. Con la regla anterior, este mismo ejemplo daba:

| | Regla anterior (máx. 4 por etapa) | Con D2 (axial sin enfriar) | Fuente |
|---|---|---|---|
| Secciones | 2 | 1 | 1 |
| T de salida | 88,4 °C | 177,3 °C | 179,3 °C |
| Q de interenfriado | 1491 kW | 0 | 0 |
| Potencia al eje | 3139 kW | 3489 kW | — |

Es decir, se inventaba un interenfriador de 1,5 MW y la descarga salía
89 K más fría, y el estado habría seguido en `ok`. El cambio
(`compressor_thermo.max_ratio_per_stage_for`) pone sin límite la relación
por sección solo para «Compressor — axial». `flowsheet_solver` (cálculo de
T y duty) y `equipment_design` (dimensionamiento y diagnóstico del
inspector) lo usan igual. Los demás tipos siguen con 4. Ningún ejemplo
existente usaba el axial, así que **ningún golden se movió**; el diff de
`_golden.json` solo agrega la clave `axial_compressor`.

## Lo que el ejemplo no resuelve (subtareas)

- **D2.1 Argón sin Cp de gas** (*hecho el 2026-12-25, ver la sección
  D2.1*). `data/thermo_db.md` tenía el argón con Cp
  de líquido DIPPR pero sin Cp de gas, así que una corriente de aire con
  Ar no tiene entalpía. Para un gas monoatómico ideal, Cp = 5/2·R = 20,786
  J/(mol·K) (es el término A de la Shomate de NIST para el Ar, con los
  demás en 0). Agregarlo es un cambio del catálogo y deja el aire de
  `axial_compressor` con su composición completa.
- **D2.2 Costo fuera del rango de la correlación.** La correlación de
  Turton para «Compressor — axial» vale entre 450 y 3000 kW
  (`equipment_costs.py`). La máquina pide 3489 kW, así que el sizer
  recorta S a 3000 kW (`equipment_sizing.py`, «clamped al S_max») y el
  ISBL del golden (3,26 M USD) corresponde a una máquina de 3000 kW. El
  recorte no se avisa en el estado del solver. No se cambió el caudal de
  la fuente para meterlo en el rango.
- El modelo no resuelve los escalonamientos (triángulos de velocidad,
  grado de reacción, número de etapas): el bloque es un balance de una
  sola sección con η isentrópica. La fuente diseña siete escalonamientos;
  eso queda fuera del alcance del bloque.

## D2.1 — Cp de gas del argón y aire con Ar (2026-12-25)

**Dato.** `data/thermo_db.md`, entrada «Argon (Ar)», nueva Capa 2a:
Cp_gas = 20 786 J/(kmol·K) constante (C2…C5 = 0). Es el término A de la
Shomate de fase gas del argón en el NIST Chemistry WebBook (SRD 69),
298–6000 K, A = 20,78600 J/(mol·K); B, C, D y E figuran en la tabla con
valores del orden de 1e-7 a 1e-8 (aportan menos de 1e-5 J/(mol·K) en todo
el rango) y se toman como 0. Referencia que cita el WebBook: Chase, M. W.,
Jr., *NIST-JANAF Thermochemical Tables*, 4.ª ed., J. Phys. Chem. Ref.
Data, Monograph 9, 1998, 1-1951
(<https://webbook.nist.gov/cgi/cbook.cgi?ID=C7440371&Mask=1>).
**El WebBook no se pudo abrir desde la sesión** (el host no está en la
red permitida): los coeficientes y la referencia se citan de memoria y
falta cotejarlos con la página. El valor no depende de esa memoria:
20,786 es 5/2·R (= 20,78616 con R de CODATA), el Cp del gas ideal
monoatómico, sin modos de rotación ni vibración; por eso vale también por
debajo de 298 K, donde entra el aire a 288 K. Se guarda como DIPPR-100 y
no en `caloric_shomate.json` porque el lector de Shomate devuelve `None`
fuera de 298–6000 K y el aire del ejemplo entra a 288 K.

**Ejemplo.** El aire de `axial_compressor` (S-aire y S-aire-comb) lleva
ahora Ar con 0,934 % molar (*U.S. Standard Atmosphere 1976*), ver la tabla
de parámetros. El CO₂ (0,0314 %) sigue sumado al N₂.

**Qué movió.** Solo agregar el Cp del argón no mueve ningún golden
(`gate_examples.py` 66/66 idéntico: ningún otro ejemplo tiene argón). El
cambio de composición mueve solo claves de `axial_compressor`
(`export_examples.py` sobre todo el catálogo; diff de `_golden.json`
limitado a esa entrada):

| Clave de `_golden.json` | Antes (D2, sin Ar) | Después (D2.1) | Por qué |
|---|---|---|---|
| `sum_duty` (potencia al eje) | 3489,70 kW | 3477,77 kW (−0,34 %) | El aire con Ar tiene M = 28,96 (antes 28,84): 0,4 % menos moles por kg y menos trabajo por kg a igual r y η. |
| `max_energy_imbalance` | 174,49 kW | 173,89 kW | Es la pérdida mecánica (5 % del eje con η_m = 0,95), que baja con la potencia. |
| `sum_abs_temperature` | 192,3245 | 192,8457 | La T de salida sube 0,52 K (450,63 → 451,15 K): γ del Ar es 5/3, mayor que la del aire. |
| `hash_temperature`, `hash_composition` | `c53e2c1c…`, `2f37bb80…` | `2b81f40a…`, `afe45254…` | Composición nueva y T de salida nueva. |
| `ISBL`, `overall_status` | sin cambio | sin cambio | El ISBL sigue recortado a 3000 kW (D2.2); el estado sigue `ok`. |

Contra la fuente el ejemplo se acerca: T de salida −1,4 K (antes −2,0 K) y
trabajo sobre el gas −0,06 % (antes +0,3 %).
`tests/test_d2_1_argon.py` fija el Cp del Ar en 20,786 J/(mol·K) de 100 a
6000 K, su igualdad con 5/2·R, la entalpía sensible de una corriente de Ar
puro (antes `None`) y la fracción molar de Ar del aire del ejemplo.

## Archivos

- `data/examples/axial_compressor.json` (nuevo) y su entrada en
  `data/examples/manifest.json` («Compresor axial de turbina de gas»,
  categoría «Física», código PFD-K-001).
- `data/examples/_golden.json`: solo se agrega `axial_compressor`.
- `compressor_thermo.py`, `flowsheet_solver.py`, `equipment_design.py`:
  axial sin interenfriado.
- `tests/test_d2_compresor_axial.py` (nuevo); `tests/test_ciclo4.py`: el
  axial deja de ser excepción de cobertura. D2.1: `data/thermo_db.md`
  (Cp de gas del Ar) y `tests/test_d2_1_argon.py`.
- Capturas con `tools/capturas_d2.py` (Qt offscreen, `widget.grab()`, sin
  estilos nuevos): `docs/capturas/d2_lienzo_{claro,oscuro}.png`,
  `d2_inspector_termo_*`, `d2_inspector_sizing_*` y
  `d2_inspector_diagnostico_*`. El diagrama de compresión del inspector
  dice «r=4.15, 1 etapa(s)» y la tarjeta de diagnóstico, «Etapas rec. 1».
