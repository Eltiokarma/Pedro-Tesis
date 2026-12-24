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
| Composición del aire | N₂ 0,7686, O₂ 0,2314 (masa) | **Supuesto declarado.** El O₂ es la fracción másica del aire seco (20,946 % molar, *U.S. Standard Atmosphere 1976*). El argón (1,29 %) y el CO₂ (0,06 %) se suman al N₂ porque `thermo_db` no tiene Cp de gas para el argón (ver D2.1). La masa molar queda en 28,84 en vez de 28,96 kg/kmol. |

La fuente usa aire como gas ideal con cp = 1,005 kJ/(kg·K) y γ = 1,4
constantes. El solver usa el Cp(T) de N₂ y O₂ del catálogo, así que no se
espera la misma T al décimo de grado.

## Resultado contra la fuente

| Magnitud | Fuente | Solver | Diferencia |
|---|---|---|---|
| T de salida | 452,5 K | 450,5 K (177,35 °C) | −2,0 K |
| Aumento de T | 164,5 K | 162,5 K | −1,2 % |
| Trabajo sobre el gas | 20 × 1,005 × 164,5 = 3306 kW | 3315 kW | +0,3 % |
| Potencia al eje (con η_m = 0,95) | — | 3489 kW | — |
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

- **D2.1 Argón sin Cp de gas.** `data/thermo_db.md` tiene el argón con Cp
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
  la fuente para meterlo en el rango. *Propuesta en la sección D2.2 de
  abajo (pendiente de Karma).*
- El modelo no resuelve los escalonamientos (triángulos de velocidad,
  grado de reacción, número de etapas): el bloque es un balance de una
  sola sección con η isentrópica. La fuente diseña siete escalonamientos;
  eso queda fuera del alcance del bloque.

## Archivos

- `data/examples/axial_compressor.json` (nuevo) y su entrada en
  `data/examples/manifest.json` («Compresor axial de turbina de gas»,
  categoría «Física», código PFD-K-001).
- `data/examples/_golden.json`: solo se agrega `axial_compressor`.
- `compressor_thermo.py`, `flowsheet_solver.py`, `equipment_design.py`:
  axial sin interenfriado.
- `tests/test_d2_compresor_axial.py` (nuevo); `tests/test_ciclo4.py`: el
  axial deja de ser excepción de cobertura.
- Capturas con `tools/capturas_d2.py` (Qt offscreen, `widget.grab()`, sin
  estilos nuevos): `docs/capturas/d2_lienzo_{claro,oscuro}.png`,
  `d2_inspector_termo_*`, `d2_inspector_sizing_*` y
  `d2_inspector_diagnostico_*`. El diagrama de compresión del inspector
  dice «r=4.15, 1 etapa(s)» y la tarjeta de diagnóstico, «Etapas rec. 1».

## D2.2 (propuesta, pendiente de Karma): costo fuera del rango de la correlación

Rama `claude/zealous-johnson-qqt4r9-d2-2-rango`. **Propuesta para que
Karma decida; no se adopta sin su aprobación.**

### Problema

El solver dimensiona los equipos sin `S_locked`
(`flowsheet_solver._size_process_equipment` y `_size_heat_exchangers`) y
recortaba el S calculado al rango de la correlación de costo **sin
avisar**: el axial pide 3489 kW y se costeaba uno de 3000 kW; un
compresor de 77 kW se costeaba como uno de 450 kW. El mismo recorte hacía
el botón de auto-dimensionado (`equipment_sizing.auto_size_blocks`).

### Medición en los 65 ejemplos

`medir_rango.py` (script de la sesión: resuelve cada JSON y vuelve a
llamar al sizer de cada bloque sin `S_locked`) encontró **42 equipos
dimensionados por el solver fuera del rango**: 12 sobre el máximo, en 8
ejemplos, y 30 bajo el mínimo. Aparte hay 42 equipos con S **fijado** por
el usuario fuera de rango (WHB de 80–900 kg/h, compresores de 5–350 kW,
mezcladores estáticos de 5–800 m³…): esos ya se extrapolaban con la
regresión y `purchased_cost` lo avisa con `UserWarning`; esta propuesta no
los toca.

Sobre el máximo (los que mueven el ISBL):

| Ejemplo | Bloque | Tipo | S del sizer | Rango |
|---|---|---|---|---|
| axial_compressor | K-101 | Compressor — axial | 3 489 kW | 450–3 000 |
| cw_natural | SP-301 | Splitter — flow divider | 171,4 kg/s | 0,1–50 |
| gas_sweet | SPL-101 | Splitter — flow divider | 79,3 kg/s | 0,1–50 |
| gas_sweet | VLV-101 / VLV-102 | Valve — control globe | 368 m³/h | 0,1–200 |
| hno3 | R-202 | Reactor — autoclave | 675,9 m³ | 1–15 |
| industrial | TK-100 | Storage tank — cone roof | 136 761 m³ | 90–30 000 |
| nested_recycle | R-101 | Reactor — CSTR (agitado) | 40 m³ | 0,1–35 |
| parallel | R-101 / R-102 | Reactor — CSTR (agitado) | 50 m³ | 0,1–35 |
| talara | M-GAS-AGRIO | Mixer — static | 19,8 m³ | 0,05–2 |
| talara | R-WGS | Reactor — autoclave | 170,7 m³ | 1–15 |

Bajo el mínimo (30; el costo no cambia): cw_natural CT-301; cyclone
CP-101; hno3 K-301, K-401; industrial TK-300; ldpe E-COMP-1/2/3, K-102,
K-103, E-PE; leche_gloria E-107; nested_recycle C-101; quimpac E-502;
solvent_rec E-101, E-103; talara TK-AGUA-LAV, K-VAC, K-AIRE-FCK,
K-H2-BOOST, E-H2-HEADER, E-GASOLEO; urea E-CO2-1/2/3/4, K-102/103/104,
E-R101.

### Qué propone

- **Sobre el máximo:** S ya no se recorta (queda el que pide el sizer, a
  la vista en el inspector) y el costo se **escala desde el máximo con la
  regla de los seis décimos**, `Cp(S) = Cp(S_max)·(S/S_max)^0,6`, con el
  mismo F_BM (`equipment_costs.bare_module_cost(scale_above_max=True)`).
  Es continuo en S_max y no usa la regresión log-cuadrática fuera de su
  rango. El aviso sugiere además la alternativa de N = ⌈S/S_max⌉ unidades
  en paralelo.
- **Bajo el mínimo:** se sigue costeando S_min (la unidad más chica de la
  correlación, conservador), ahora con aviso.
- **Aviso** `[W-SIZE-RANGE]` en el canal advisory `awareness_warnings`:
  se ve en «Resultado del solver» y **no cambia `overall_status`** (ningún
  umbral de estado cambia). En el inspector, bajo «Rango válido Turton»,
  una línea ámbar lo repite.
- Los S fijados por el usuario (`S_locked`) siguen exactamente como antes.
- Callers que pasan `scale_above_max = not S_locked`: `capex.compute_fci`,
  `flowsheet_export` (tabla de equipos y CBM), el pie de CAPEX del
  inspector, la ficha técnica y la fila de correlación del inspector de HX.

Fuente de la regla: Turton et al., *Analysis, Synthesis and Design of
Chemical Processes*, cap. 7, relación costo-capacidad
`C_a/C_b = (A_a/A_b)^n` con n ≈ 0,6 como exponente genérico (la tabla del
capítulo da n por equipo). **Página no verificada en esta sesión** (no hay
copia del libro a la mano); el exponente 0,6 es el genérico, no el de cada
equipo.

### Alternativas consideradas

| | Sobre el máximo | Contra |
|---|---|---|
| Antes | recorta a S_max, sin aviso | subestima en silencio |
| Extrapolar la regresión | log-cuadrática fuera de rango | Turton dice que no es válida; puede dar costos absurdos |
| **(a) seis décimos (propuesta)** | Cp(S_max)·(S/S_max)^0,6 | exponente genérico; sigue siendo una extrapolación |
| (b) N unidades en paralelo | N·Cp(S/N), N = ⌈S/S_max⌉ | salta en cada múltiplo de S_max y cambia el diseño (46 autoclaves en hno3, 5 tanques en industrial); un axial de 3,5 MW existe como una sola máquina |

Se eligió (a) porque mantiene una máquina (lo que dibuja el flowsheet),
es continua y mueve menos el ISBL; (b) queda como sugerencia en el aviso.

### Goldens movidos (solo la clave `ISBL`)

Regenerados con el mismo `export_examples.golden`, verificando que en
cada ejemplo **solo** difiere `ISBL` (estado, hashes y sumas iguales):

| Ejemplo | ISBL antes (USD) | ISBL (a) propuesta | Δ | ISBL con (b), referencia |
|---|---|---|---|---|
| axial_compressor | 3 256 988,69 | 3 566 080,44 | +9,49 % | 4 529 355,39 |
| cw_natural | 5 553 210,33 | 5 562 134,65 | +0,16 % | 5 575 175,70 |
| gas_sweet | 13 497 457,85 | 14 062 374,84 | +4,19 % | 14 518 224,82 |
| hno3 | 10 637 955,30 | 11 957 697,96 | +12,41 % | 17 388 877,05 |
| industrial | 244 101 768,95 | 248 265 904,92 | +1,71 % | 254 211 329,07 |
| nested_recycle | 3 762 378,35 | 3 819 849,90 | +1,53 % | 4 097 364,05 |
| parallel | 1 398 423,58 | 1 727 243,22 | +23,51 % | 2 325 834,19 |
| talara | 50 957 046,24 | 51 487 845,55 | +1,04 % | 52 733 252,79 |

Justificación: con el recorte, el ISBL de esos ocho correspondía a
equipos más chicos que los que el sizer pide; todos suben. Si Karma
prefiere (b), las cifras de la última columna son las que quedarían.

### Pruebas (`tests/test_d2_2_rango.py`)

Identidad de la regla (CBM escalado = CBM(S_max)·(S/S_max)^0,6 a 1e-12),
continuidad en S_max, sin cambio dentro del rango, N de la alternativa,
el axial con S = 3489,36 kW, aviso y estado `ok`, la diferencia de ISBL
igual a la del K-101, bajo el mínimo (cyclone CP-101 a 450 kW con aviso)
y S fijado sin escalado (hda_full E-101).

### Capturas

`tools/capturas_d2_2.py` (Qt offscreen): inspector de K-101 (Identidad:
S 3000 → 3489,362 kW, línea ámbar, CAPEX del pie 1,62 → 1,77 M USD) y
«Resultado del solver» con la tarjeta de conciencia física abierta:
`docs/capturas/d2_2_{inspector,informe}_{antes,despues}_{claro,oscuro}.png`.
El fondo claro del cuerpo del informe en tema oscuro es previo (pendiente
del Frente B, ver D3.4).

### Queda para Karma

- ¿(a) seis décimos, (b) N en paralelo, u otra correlación que cubra el
  rango (p. ej. Sinnott o un catálogo, A7)?
- ¿Aplicar lo mismo a los S **fijados** fuera de rango (42 equipos que hoy
  se extrapolan con la regresión)? Movería más goldens.
- El exponente por equipo (tabla del cap. 7 de Turton) en vez del 0,6
  genérico, con página.
