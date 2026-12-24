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
  la fuente para meterlo en el rango.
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
