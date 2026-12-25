# D3 — Los 10 ejemplos en `warning`: qué dice cada advertencia y qué se decidió

**Fecha:** 2026-12-15 · **Tarea:** D3 del `docs/ROADMAP.md` · **Base:** `main`
en 00b7c94.

Karma pidió revisar uno por uno los 10 ejemplos que el barrido físico deja en
`warning` y documentar la decisión **sin cambiar umbrales**. Aquí no se tocó
ningún umbral, no se silenció ninguna advertencia y ningún caso pasó a `ok`
sin corregir su causa.

## Resumen

| Decisión | Ejemplos |
|---|---|
| **Arreglada** (el ejemplo estaba sobreespecificado) | `feed_effluent`, `hen` |
| **Honesta, se queda** | `talara`, `glass`, `soap`, `cement` |
| **Tarea nueva** (bug real, pero su arreglo mueve otro ejemplo) | `ethanol`, `rxn_flash_col` → D3.1 |
| **Remitida a su tarea** (no se toca aquí) | `centrifuge` → D4, `boiler_ft` → A2 |

Barrido físico después del cambio: **64/64**, con **8** en `warning` (antes 10).

*Actualización 2026-12-24 (D3.3):* `cement` pasa a `ok`: el Cp de
`quicklime` usa ahora la ecuación de Shomate de NIST. El de
`sodium_oleate` usa un método de estimación publicado, con su
incertidumbre; por decisión de Karma `soap` sigue en `warning`, con un
aviso que dice que ese Cp es estimado y probablemente bajo. Quedan **7**
en `warning`. Detalle, fuentes y goldens movidos en
[`docs/D3_3_CP_SOLIDOS.md`](D3_3_CP_SOLIDOS.md).

## De dónde sale el `warning`

`gate_physical_examples.py` imprime `result.overall_status`. El solver lo pone
en `warning` cuando hay algo en `energy_warnings`, `consistency_warnings` o
`hx_warnings` (`flowsheet_solver.py:6831`). Los hallazgos `info` del auditor
(pseudocomponentes alimentarios, cortes de petróleo, sales) **no** mueven el
estado. En `ethanol` y `rxn_flash_col` solo hay hallazgos `info` del auditor:
su `warning` viene de la columna, no de la glucosa, aunque el roadmap lo
atribuía a «pseudocomponentes».

## Tabla por ejemplo

| Ejemplo | Advertencia exacta (lista del solver) | Causa raíz | Decisión | Justificación y fuente |
|---|---|---|---|---|
| `ethanol` | `energy_warnings`: «⚠ Column T-101: ⚠ R=0.000 ≤ R_min=0.000: imposible. Aumentar R_factor (>0.00 requerido).» | `distillation_fug.py:110`: `underwood()` busca θ en (α_HK, α_max). El CO₂ es un ligero no clave con α ≈ 312, mayor que α_LK = 1,61, así que el intervalo cruza el polo en α_LK y la bisección devuelve θ = 199,8 (fuera de los claves). R_min sale negativo, `distillation_fug.py:148` lo recorta a 0 y `gilliland()` (`:173`) rechaza R = 1,5·0 → aviso de `:474`. | **Tarea nueva D3.1** | El aviso es honesto: el R_min calculado está mal. Con θ entre los claves (Underwood 1948; Seader, Henley y Roper, *Separation Process Principles*, 3.ª ed., §9.3) θ = 1,557 y R_min = 15,3. No se arregla aquí porque el mismo bug afecta en silencio a `ethylene_crk` (`ok`): su θ = 7,14 cae entre α_LK = 1,84 y α_H₂ = 7,34; corregido, R_min pasa de 1,14 a 3,12 y su `sum_duty` de 83,7 a 108,3 kW. Además, en `ethanol` el desbalance máximo de energía sube de 23 a 1084 kW con el reflujo corregido: hay que revisar cómo cierra la columna. Eso pide un PR propio. |
| `rxn_flash_col` | La misma línea que `ethanol` para T-101. | El mismo bug: CO₂ con α ≈ 313, θ = 165,6 en vez de estar entre 1 y 3,13. | **Tarea nueva D3.1** | Con θ entre claves, θ = 2,754 y R_min = 5,70. El arreglo lleva `sum_duty` de 149,7 a 480,3 kW. |
| `talara` | `consistency_warnings`: «[model_scope] R-FCC: rendimientos masicos especificados; no predicen cinetica, equilibrio ni calor de cracking.» y la misma para R-FCK. | `flowsheet_consistency_audit.py:818-822`: todo bloque con `lumped_yield_active` lleva este aviso. | **Honesta** | El propio ejemplo lo declara: «rendimientos másicos didácticos declarados 48/14/18/3/7/10 %; no equilibrio, cinética…» (R-FCC) y «modelo agregado didáctico, no rendimiento del licenciante» (R-FCK). Es el límite real del modelo. |
| `glass` | «[model_scope] F-GLASS horno de fusión: rendimientos masicos especificados; no predicen cinetica, equilibrio ni calor de cracking.» | El mismo detector (`flowsheet_consistency_audit.py:818`). | **Honesta** | El ejemplo declara un balance de carga seca con conversión completa y una demanda de fusión de 2200 kJ/kg «parámetro empírico no validado». El aviso es correcto, aunque dice «cracking» en un horno de vidrio: el texto es el del FCC. Cambiar ese texto queda anotado en D3.4. |
| `soap` | «[property_model] S-rxn: 'sodium_oleate' usa propiedades caloricas aproximadas de components; sin modelo VLE completo.» y lo mismo para S-soap. | `flowsheet_consistency_audit.py:617-628`: el componente no está en `thermo_db` y solo tiene el Cp de `components.py:70` (2,0 + 0,002·T kJ/kg·K, «correlación de cribado» sin fuente citada). | **Honesta** | El Cp del oleato de sodio no tiene fuente. El aviso dice exactamente eso. Darle fuente es la tarea D3.3. *D3.3 (2026-12-24): Cp estimado por Laštovka y otros (2008) con incertidumbre declarada. Por decisión de Karma `soap` sigue en `warning`: el aviso ahora dice que el Cp es estimado, sin dato medido y probablemente bajo en 10–25 %. Ver `docs/D3_3_CP_SOLIDOS.md`.* |
| `cement` | «[property_model] S-lime-hot / S-quicklime / S-lime-cooling / S-calciner-out: 'quicklime' usa propiedades caloricas aproximadas de components; sin modelo VLE completo.» | El mismo detector. `components.py:352`: Cp del CaO constante en 0,750 kJ/kg·K. | **Honesta** | 0,750 kJ/kg·K coincide con el Cp del CaO a 25 °C (≈42 J/mol·K, NIST WebBook), pero el Cp del CaO sube con la temperatura y el calcinador opera cerca de 900 °C. El aviso describe un límite real. Pasar a la ecuación de Shomate de NIST es D3.3. **No** se agregó `quicklime` a la lista `material_pseudo_allowed` de `data/pseudo_components.json`: eso bajaría el aviso a `info` sin mejorar el dato. *D3.3 (2026-12-24): resuelto con el Shomate de NIST (298 a 3200 K); `cement` pasa a `ok`. Ver `docs/D3_3_CP_SOLIDOS.md`.* |
| `centrifuge` | «[thermo_missing] S-slurry / S-slurry-p / S-cake / S-centrate: entalpia no disponible; el balance de energia no puede verificarse.» | `flowsheet_consistency_audit.py:768-784`: `stream_enthalpy_kW` devuelve `None` porque el ejemplo usa `'calcium carbonate'` (con espacio), que no existe en `components.py` ni en `thermo_db`. El CaCO₃ del catálogo calórico se llama `limestone` (`components.py:345`). | **Remitida a D4** | Es exactamente D4. Para quien lo tome: además, la torta `S-cake` sale como CaCO₃ puro aunque el bloque tiene `cake_moisture`, y la fase queda declarada `liquid`. |
| `boiler_ft` | `energy_warnings`: «B-101 → S-steam: T calc = 22.2 °C pero T declarada = 155.3 °C (Δ=133 °C). Se respeta la declaración del user (probable cambio de fase parcial).» | `flowsheet_solver.py:1507-1545` (`_try_set`): el balance invertido con el modelo de Cp no reproduce la T declarada. El ejemplo fija a la vez el caudal (90 000 t/a = 2,854 kg/s), el duty (6000 kW) y la T de salida (155,3 °C, vapor), y la bomba deja el vapor a 10,013 bar. | **Remitida a A2** | A2 conecta IF97 al solver y moverá este ejemplo. Datos para A2 (calculados con `steam_tables.py`): a 10,013 bar la Tsat es 179,9 °C, así que vapor a 155,3 °C es imposible (155,3 °C es la Tsat de 5,48 bar). Llevar 2,854 kg/s de agua a 105 °C a vapor saturado pide unos 6,67 MW a 10 bar o 6,60 MW a 5,48 bar, no los 6,0 MW declarados. El ejemplo está sobreespecificado y su estado de salida es inconsistente. |
| `feed_effluent` | `hx_warnings`: «E-101: cross-exchange no cierra energía (>5%) — tratado como HX con utility de trim» | `flowsheet_solver.py:1838-1843` con `_hx_energy_closes` (`:1665-1692`): el lado frío (tolueno 30→150 °C) recibe 366,0 kW y el caliente (250→130 °C) cede 453,1 kW, una diferencia del 19 %. Las dos salidas estaban fijadas con el mismo caudal y el mismo fluido; con Cp(T) variable no pueden cerrar. El solver cargaba −87 kW a un servicio de trim que el diagrama no tiene. | **Arreglada** | Un intercambiador de dos corrientes con entradas y caudales conocidos tiene un solo grado de libertad: fijada la salida fría (objetivo de precalentamiento de 150 °C), la caliente sale del balance. Es el mismo criterio con que `dof_audit` marca como conflicto un bloque con todo fijado que no cierra (`docs/BUGS_ENCONTRADOS_EJEMPLOS.md`, «Sistema sudoku / DOF»). Se liberó la T de `S-product`; el solver la calcula en 155,7 °C y E-101 cierra sin trim (duty 0). |
| `hen` | `hx_warnings`: la misma línea para E-101 y para E-102. | Lo mismo con benceno: E-102 (110→190 °C frío y 260→180 °C caliente) y E-101 (30→110 °C frío y 180→100 °C caliente) tenían las cuatro salidas fijadas. Cerraban mal y cargaban −59,9 y −41,2 kW de trim. | **Arreglada** | Mismo criterio: se mantienen fijas las salidas frías (`S-c2` = 110 °C y `S-c3` = 190 °C, la etapa de precalentamiento que el ejemplo quiere mostrar) y se liberan las calientes. El solver da `S-eff2` = 193,3 °C y `S-prod` = 126,4 °C. Los dos intercambiadores cierran sin trim y no hay cruce de temperaturas (aproximaciones de 70 y 83 K en E-102, 83 y 96 K en E-101). |

### Qué cambió en `feed_effluent` y `hen`

Solo se tocaron dos campos por corriente en el JSON: `temperature_locked`
pasa a `false` y `temperature` (que ahora es solo un valor inicial) toma el
valor calculado, para que el solver no avise `[W-T-OVERRIDE]` de una
«intención de diseño perdida» que ya no existe. El golden se regeneró con
`export_examples.py`, y el diff de `_golden.json` toca **solo** estas dos
claves:

| Ejemplo | Campo | Antes | Después |
|---|---|---|---|
| `feed_effluent` | `overall_status` | warning | ok |
| | `sum_duty` | 299,61 kW | 386,71 kW (desaparece el trim de −87,1 kW de E-101) |
| | `ISBL` | 3 445 035 USD | 3 313 586 USD |
| `hen` | `overall_status` | warning | ok |
| | `sum_duty` | 247,77 kW | 348,88 kW (desaparecen −59,9 y −41,2 kW de trim) |
| | `ISBL` | 3 669 128 USD | 3 406 232 USD |

Los dos ejemplos siguen cumpliendo para lo que se escribieron
(`docs/BUGS_ENCONTRADOS_EJEMPLOS.md`): lazo térmico sin reciclo de masa y
cadena de intercambiadores de 4 puertos en contracorriente. La prueba es
`tests/test_d3_intercambio_sobreespecificado.py`, que falla con los JSON
de `main` y pasa con los nuevos.

#### La otra salida posible (decisión de Karma)

Con un solo grado de libertad se puede liberar cualquiera de las dos
salidas. Este PR libera la caliente y conserva el precalentamiento
declarado. La alternativa es fijar la temperatura del producto y dejar
flotar el precalentamiento, que recupera más calor del efluente. Medido
con el solver de esta rama (revisión del PR, 2026-12-17):

| Ejemplo | Opción | Salidas | Duty de F-101 | Estado |
|---|---|---|---|---|
| `feed_effluent` | este PR | S-prehot 150 °C (fija), S-product 155,7 °C | 385,7 kW | ok |
| | alternativa | S-product 130 °C (fija), S-prehot 174,6 °C | 298,6 kW (−23 %) | warning |
| `hen` | este PR | S-c2 110 y S-c3 190 °C (fijas), S-eff2 193,3, S-prod 126,4 °C | 347,4 kW | ok |
| | alternativa | S-eff2 180 y S-prod 100 °C (fijas), S-c2 120,7, S-c3 211,7 °C | 246,3 kW (−29 %) | warning |

La alternativa queda en `warning` por una razón distinta y honesta: con
esa recuperación el factor F de un intercambiador 1-2 de un casco no es
computable («F no computable … Considerar n_shell=2»). Recuperar más calor
pide dos cascos en serie. Las dos opciones cierran el balance. La de este
PR conserva el diseño de un casco que el ejemplo ya tenía. La alternativa
ahorra combustible a cambio de otro casco, y elegirla es decisión de diseño.

Capturas (Qt offscreen, `widget.grab()`, sin estilos nuevos):

- Informe del solver, antes y después:
  `docs/capturas/d3_feed_effluent_informe_antes.png` /
  `docs/capturas/d3_feed_effluent_informe_despues.png`,
  `docs/capturas/d3_hen_informe_antes.png` /
  `docs/capturas/d3_hen_informe_despues.png`.
- Ventana con el chip de estado y la barra inferior («convergido con
  warnings» → «convergido», «Balance con warnings» → «Balance OK»):
  `docs/capturas/d3_feed_effluent_antes.png` / `_despues.png`,
  `docs/capturas/d3_hen_antes.png` / `_despues.png`.

## Hallazgos colaterales (no son de los 10, pero salieron al revisarlos)

1. **El informe del solver no muestra estas advertencias.** Las capturas
   «antes» dicen «Convergió con advertencias» con el contador
   **Advertencias = 0** y ninguna tarjeta que diga cuál es. `solver_report.py:76`
   (`_n_warn`) no cuenta `hx_warnings` ni `consistency_warnings`, y
   `build_report` no las lista. De los 8 ejemplos que quedan en `warning`,
   pasa en 5 (`talara`, `glass`, `soap`, `cement`, `centrifuge`); en
   `ethanol`, `rxn_flash_col` y `boiler_ft` el aviso sí aparece porque va en
   `energy_warnings`. Tarea D3.4 (interfaz, Frente B).
2. **Fase declarada imposible en `feed_effluent` y `hen`.** El efluente del
   reactor se declara líquido, pero la presión de vapor (Antoine de
   `thermo_db`) supera la de operación: tolueno a 250 °C tiene 16,4 bar
   contra 5 bar; benceno a 260 °C, 40,0 bar, y a 190 °C, 13,5 bar, contra
   6 bar. Ninguna auditoría lo marca. No cambia la decisión sobre el aviso
   de cierre (ese era de sobreespecificación), pero los dos ejemplos siguen
   teniendo un estado físico inconsistente. Tarea D3.2: el detector ya
   existe (sección «D3.2» al final); la corrección de los ejemplos espera
   a Karma. *Actualización 2026-12-25: corregidos, con la presión de la
   bomba (tolueno a 21 bar, benceno a 41 bar); ver «D3.2 — Corrección de
   los ejemplos».*

## Tareas nuevas (anotadas en el roadmap como subtareas de D3)

- **D3.1** Underwood: acotar θ entre α_HK y α_LK cuando hay ligeros no clave
  (`distillation_fug.py:110`). Mueve `ethanol`, `rxn_flash_col` y
  `ethylene_crk`. Requiere regenerar sus goldens con justificación y revisar
  el cierre de energía de la columna, que con el reflujo corregido llega a
  1084 kW de desbalance en `ethanol`. De paso: Fenske y Underwood reciben
  fracciones **másicas** como si fueran molares.
- **D3.2** `feed_effluent` y `hen`: presión o fase del efluente coherentes
  con la presión de vapor, y un detector que avise cuando la fase declarada
  es imposible.
- **D3.3** Cp con fuente para `quicklime` (Shomate de NIST para CaO) y
  `sodium_oleate`. Decidir si `limestone` y `soap`, que hoy se tratan como
  `info` en `material_pseudo_allowed`, deben avisar igual que `quicklime`.
  *Hecho el 2026-12-24 (`docs/D3_3_CP_SOLIDOS.md`). La decisión sobre
  `limestone` y `soap` sigue pendiente de Karma (D3.5): siguen en `info`.*
- **D3.4** Informe del solver: contar y listar `hx_warnings` y
  `consistency_warnings` (interfaz, Frente B). Aprovechar para que el texto
  del aviso `model_scope` no diga «cracking» en hornos que no lo son.

## Cómo reproducir el barrido

```bash
# Estado por ejemplo (64/64 deben pasar; el estado puede ser ok o warning)
QT_QPA_PLATFORM=offscreen python gate_physical_examples.py --json /tmp/fis.json

# Las advertencias exactas de los que quedan en warning
python - <<'EOF'
import examples_registry, flowsheet_solver
for key in ["ethanol", "rxn_flash_col", "talara", "soap", "cement", "glass",
            "centrifuge", "boiler_ft", "feed_effluent", "hen"]:
    fs = examples_registry.load_example(key)
    r = flowsheet_solver.solve(fs)
    print("==", key, r.overall_status)
    for lista in ("energy_warnings", "consistency_warnings", "hx_warnings"):
        for w in getattr(r, lista):
            print("  ", lista, "|", w)
EOF

# Goldens y balance por componente
QT_QPA_PLATFORM=offscreen python gate_examples.py
QT_QPA_PLATFORM=offscreen python gate_examples.py --registry
QT_QPA_PLATFORM=offscreen python gate_component_balance.py
```

Para ver el θ de Underwood en `ethanol`, `rxn_flash_col` o `ethylene_crk`,
basta envolver `distillation_fug.underwood` con una función que imprima sus
argumentos y su resultado antes de llamar a `flowsheet_solver.solve`.

## D3.2 — Detector de fase imposible (2026-12-24)

**Alcance:** solo el detector. Por decisión explícita, este PR **no corrige
ningún ejemplo**: cambiar la presión o la fase de `feed_effluent`, `hen` y
los demás casos de abajo queda para Karma (ver §8 del roadmap).
*Actualización 2026-12-25: Karma aprobó corregirlos y subir el detector
a `warning`; resultado en «D3.2 — Corrección de los ejemplos», al final.*

### Qué detecta

`flowsheet_consistency_audit.saturation_phase_check` (categoría
`phase_saturation`, llamada desde `audit_flowsheet`) mira cada corriente con
caudal, composición, T y P, y fase declarada `liquid` o `vapor`/`gas`:

- **Líquido con P < p_burbuja(T):** a esa presión debería haber vapor.
- **Vapor con P > p_rocío(T):** debería condensar.

El modelo es el mismo que usa el solver (`_infer_phase_from_TP` y
`nrtl._Psat_bar`), para no contradecirlo:

| Pieza | Qué usa | Por qué |
|---|---|---|
| Psat de cada componente | Antoine de `thermo_db` dentro de su rango; fuera del rango, Peng-Robinson (`eos.psat_bar`, el mismo camino que el solver usa para componentes puros) | Antoine extrapolado lejos de su rango no es un dato. Ejemplo: tolueno a 250 °C da 16,8 bar con PR y 16,4 bar con Antoine extrapolado (rango 35–112 °C). |
| Componentes por encima de su Tc (H₂, N₂, CH₄, CO, CO₂…) | Se tratan como no condensables y se omiten | No tienen Psat. Omitirlos solo baja p_burbuja y sube p_rocío: el chequeo queda del lado conservador. |
| Vapor | Cota superior del rocío sin coeficientes de actividad: p_rocío ≤ minᵢ Psatᵢ / yᵢ | En un líquido estable la actividad xᵢ·γᵢ ≤ 1, así que yᵢ·P > Psatᵢ obliga a condensar i, sea cual sea γ. |
| Líquido | p_burbuja = Σ xᵢ·γᵢ·Psatᵢ con γ de NRTL (Raoult modificado, como `nrtl.bubble_point`). Un solo condensable, o uno con x ≥ 0,99 (el umbral de «puro» del solver), usa x·Psat. | Si falta un par NRTL la mezcla **no se evalúa**: Raoult ideal yerra por órdenes de magnitud en sistemas como HCl–agua (daría 11,7 bar para HCl al 33 % a 35 °C). Si NRTL predice dos líquidos, tampoco (la burbuja homogénea no aplica). |
| Margen | 5 % en presión (`SATURATION_PRESSURE_MARGIN`) | Supuesto de este detector, no un dato: evita saltar por redondeo y en corrientes saturadas. |
| Sin datos | Un componente sin Antoine ni parámetros EOS (o con Antoine fuera de rango y sin EOS) → la corriente **no se evalúa** | No se inventa una presión de vapor. El motivo queda en el segundo valor que devuelve la función (`sin_datos:<componente>:<razón>`). |

Si el Detector 1 (`check_stream_phase`) ya marcó la corriente como `warning`
o `error`, este no la repite.

### Severidad: `info`

*Actualización 2026-12-25: subió a `warning` después de corregir los
ejemplos (sección siguiente). Lo de abajo es la medición del PR #187.*

Medido antes de decidir: con `warning`, **13 ejemplos que hoy están `ok`**
pasarían a `warning` (`hda`, `smr_eq`, `haber_rec`, `hda_full`,
`industrial`, `quimpac`, `hno3`, `feed_effluent`, `double_effect`,
`nested_recycle`, `hen`, `sidedraw`, `reformer_whb`), con sus goldens. Por
eso este PR usa `info` y deja la pregunta a Karma. Con `info`:

- `overall_status` no cambia en ningún ejemplo (los hallazgos `info` no
  entran en `consistency_warnings`, `flowsheet_solver.py:6317-6323`).
- Ningún golden se mueve: `export_examples.golden()` guarda el estado, los
  conteos de errores de masa y energía y magnitudes de corrientes, **no**
  cuenta hallazgos `info` del auditor.
- No hay cambio visible en la interfaz: el informe del solver
  (`solver_report.py`) y `SolverResult.summary()` solo listan hallazgos
  `warning`/`error`. El hallazgo queda en `result.audit_report` y en el JSON
  de `gate_physical_examples.py --json`. Por eso no hay capturas.

Ningún umbral existente cambió.

### Lo que detecta en los 65 ejemplos

Barrido sobre los 65 ejemplos del manifest (`main` en 7d99026, con el
`axial_compressor` de D2, que no dispara): **34 corrientes en 15 ejemplos**,
21 vapores bajo su rocío y 13 líquidos sobre su burbuja; 19 de las 34 tienen
la fase fijada (`phase_locked`). «PR» = Peng-Robinson. La última columna es
lo que dice el propio modelo del solver (`_infer_phase_from_TP`) para esa
corriente: **en 28 de 34 coincide** (la fase declarada no es la de
equilibrio) y en las 6 restantes no resuelve (devuelve vacío). **Ninguna
contradicción.**

| Ejemplo (estado hoy) | Corriente | Fase declarada (fijada) | T (°C) | P (bar) | Chequeo | p_sat (bar) | Psat de | No condensables omitidos | Solver (`_infer_phase_from_TP`) |
|---|---|---|---|---|---|---|---|---|---|
| `hda` (ok) | S-2 | vapor (sí) | 200,0 | 25,000 | P > p_rocío | ≤ 7,49 (toluene) | toluene PR | — | líquido |
| `hda` (ok) | S-8 | vapor (sí) | 85,0 | 25,000 | P > p_rocío | ≤ 1,21 (benzene) | toluene Antoine, benzene PR | hydrogen | líquido |
| `smr_eq` (ok) | S-mix | vapor (sí) | 171,9 | 25,000 | P > p_rocío | ≤ 11 (water) | water PR | methane | bifásica, V=0,338 |
| `haber_rec` (ok) | S-mix | gas (sí) | 48,3 | 200,000 | P > p_rocío | ≤ 74 (ammonia) | ammonia PR | hydrogen, nitrogen | no resuelve |
| `haber_rec` (ok) | S-gases | gas (sí) | 40,0 | 200,000 | P > p_rocío | ≤ 46,7 (ammonia) | ammonia PR | hydrogen, nitrogen | no resuelve |
| `haber_rec` (ok) | S-recycle | gas (sí) | 40,0 | 200,000 | P > p_rocío | ≤ 46,7 (ammonia) | ammonia PR | hydrogen, nitrogen | no resuelve |
| `hda_full` (ok) | S-9 | liquid (sí) | 115,0 | 1,300 | p < p_burbuja | 2,12 | toluene PR, benzene PR | — | vapor |
| `hda_full` (ok) | S-10 | vapor (sí) | 82,0 | 1,300 | P > p_rocío | ≤ 1,08 (benzene) | benzene PR, toluene Antoine | — | líquido |
| `industrial` (ok) | S-2 | gas (sí) | 40,0 | 80,000 | P > p_rocío | ≤ 11,4 (water) | water Antoine | co, hydrogen, methane | bifásica, V=0,983 |
| `industrial` (ok) | S-3 | gas (sí) | 40,4 | 80,000 | P > p_rocío | ≤ 16,5 (water) | water Antoine, methanol Antoine | co, hydrogen, methane | bifásica, V=0,979 |
| `industrial` (ok) | S-V201-vapor | vapor (sí) | 40,0 | 79,000 | P > p_rocío | ≤ 48,7 (methanol) | water Antoine, methanol Antoine | co, hydrogen, methane | bifásica, V=0,965 |
| `industrial` (ok) | S-purge | gas (sí) | 40,0 | 79,000 | P > p_rocío | ≤ 48,7 (methanol) | water Antoine, methanol Antoine | co, hydrogen, methane | bifásica, V=0,965 |
| `industrial` (ok) | S-rec-cold | gas (sí) | 40,0 | 79,000 | P > p_rocío | ≤ 48,7 (methanol) | water Antoine, methanol Antoine | co, hydrogen, methane | bifásica, V=0,965 |
| `industrial` (ok) | S-recycle | gas (sí) | 41,5 | 80,000 | P > p_rocío | ≤ 52,1 (methanol) | water Antoine, methanol Antoine | co, hydrogen, methane | bifásica, V=0,964 |
| `quimpac` (ok) | S-cl2-cold | gas (sí) | 15,0 | 1,500 | P > p_rocío | ≤ 0,112 (water) | water Antoine, chlorine PR | — | bifásica, V=0,903 |
| `hno3` (ok) | A9b-gas-NOx | gas (sí) | 50,0 | 4,500 | P > p_rocío | ≤ 2,01 (water) | water Antoine | nitrogen, oxygen, nitric_oxide | no resuelve |
| `hno3` (ok) | A11-NOx-ox | gas (sí) | 40,0 | 11,000 | P > p_rocío | ≤ 1,14 (water) | water Antoine, nitrogen_dioxide PR | nitrogen, oxygen, nitric_oxide | no resuelve |
| `talara` (warning) | C-syngas-enfriado | gas (sí) | 40,0 | 20,000 | P > p_rocío | ≤ 0,353 (water) | water Antoine | methane, co, hydrogen, co2 | no resuelve |
| `boiler_ft` (warning) | S-bfw | liquid (no) | 105,0 | 1,013 | p < p_burbuja | 1,16 | water PR | — | vapor |
| `boiler_ft` (warning) | S-steam | vapor (no) | 155,3 | 10,013 | P > p_rocío | ≤ 5,42 (water) | water PR | — | líquido |
| `feed_effluent` (ok) | S-hot | liquid (no) | 250,0 | 5,013 | p < p_burbuja | 16,8 | toluene PR | — | vapor |
| `feed_effluent` (ok) | S-effluent | liquid (no) | 250,0 | 5,013 | p < p_burbuja | 16,8 | toluene PR | — | vapor |
| `double_effect` (ok) | S-vap1 | vapor (no) | 25,0 | 3,013 | P > p_rocío | ≤ 0,0318 (water) | water Antoine | — | líquido |
| `double_effect` (ok) | S-vap2 | vapor (no) | 25,0 | 3,013 | P > p_rocío | ≤ 0,0318 (water) | water Antoine | — | líquido |
| `nested_recycle` (ok) | S-mix | liquid (no) | 289,9 | 1,013 | p < p_burbuja | 33,8 | water PR | methanol | vapor |
| `nested_recycle` (ok) | S-rxout | liquid (no) | 289,9 | 1,013 | p < p_burbuja | 33,8 | water PR | methanol | vapor |
| `hen` (ok) | S-c3 | liquid (no) | 190,0 | 6,013 | p < p_burbuja | 12,1 | benzene PR | — | vapor |
| `hen` (ok) | S-hot | liquid (no) | 260,0 | 6,013 | p < p_burbuja | 34,1 | benzene PR | — | vapor |
| `hen` (ok) | S-eff | liquid (no) | 260,0 | 6,013 | p < p_burbuja | 34,1 | benzene PR | — | vapor |
| `hen` (ok) | S-eff2 | liquid (no) | 193,3 | 6,013 | p < p_burbuja | 12,8 | benzene PR | — | vapor |
| `sidedraw` (ok) | S-top | liquid (no) | 366,0 | 4,013 | p < p_burbuja | 7,24 | water PR | methanol, ethanol | vapor |
| `sidedraw` (ok) | S-side | liquid (no) | 338,2 | 4,013 | p < p_burbuja | 11,7 | water PR | methanol, ethanol | vapor |
| `sidedraw` (ok) | S-bot | liquid (no) | 361,5 | 4,013 | p < p_burbuja | 187 | water PR | methanol, ethanol | vapor |
| `reformer_whb` (ok) | S-frio | vapor (sí) | 160,0 | 25,000 | P > p_rocío | ≤ 8,42 (water) | water PR | methane | bifásica, V=0,323 |

De las 721 corrientes de los 65 ejemplos, por qué no se evaluaron las demás:

| Motivo | Corrientes |
|---|---|
| Evaluada y consistente | 287 |
| Evaluada y contradice (tabla de arriba) | 34 |
| Todos sus componentes por encima de Tc (gas permanente) | 112 |
| Algún componente sin presión de vapor (ver abajo) | 172 |
| Fase `two_phase`, `solid` u otra (no aplica) | 70 |
| Mezcla líquida con un par sin NRTL | 30 |
| NRTL predice dos líquidos | 3 |
| Sin composición | 10 |
| Sin caudal | 3 |

Componentes sin presión de vapor que dejan corrientes sin evaluar: glucosa
(39), lactosa (24), cloruro de sodio (23), sacarosa (12), crudo (13),
residuo atmosférico (7), hidróxido de sodio (9), trioleína (8, Antoine fuera
de rango y sin EOS), sólidos del agua cruda (8), urea (5), sólidos de piña
(5), caliza (8), sílice (4), polietileno (2),
vidrio (2), sólidos de papa (2), oleato de sodio (1). Son sales, sólidos,
azúcares y pseudocomponentes sin volatilidad en `thermo_db`.

### Qué se ve en la tabla

- **Los casos conocidos aparecen:** `feed_effluent` (tolueno líquido a
  250 °C y 5 bar, Psat 16,8 bar) y `hen` (benceno a 260 °C y 6 bar, 34,1
  bar; y también la salida fría fijada `S-c3` a 190 °C, 12,1 bar),
  `reformer_whb` S-frio, `hda` S-2/S-8 y `haber_rec` (NH₃ a 200 bar sobre
  su rocío).
- **El Detector 1 ya los veía, pero los llamaba «no confiables».** En las
  seis corrientes con fase fijada de `hda`, `hda_full`, `smr_eq` y
  `reformer_whb`, `check_stream_phase` emite un `info` «verificación de fase
  no confiable (T fuera del rango Antoine)». Con Psat de Peng-Robinson fuera
  del rango, el chequeo sí es concluyente.
- **Hallazgos colaterales (no son de datos declarados).** En `sidedraw`,
  `nested_recycle` y `double_effect` la temperatura que dispara **la
  calculó el solver**, y el propio solver avisa `[W-T-OVERRIDE]`: `sidedraw`
  pasa las salidas de la columna de 66/79/100 °C a 366/338/362 °C (¿kelvin
  tomados como °C?), `nested_recycle` lleva `S-mix` y `S-rxout` de 40 y
  77 °C a 289,9 °C, y `double_effect` deja todo a 25 °C (vapores de agua a
  25 °C y 3 bar). No se tocan aquí; quedan anotados para quien revise esos
  ejemplos.

### Pruebas

`tests/test_d3_2_fase_imposible.py`: `feed_effluent` y `hen` disparan con
los números de arriba y siguen en `ok`; tolueno vapor a 200 °C y 25 bar
dispara; corrientes correctas (subenfriadas, sobrecalentadas, H₂ con trazas
de tolueno) no disparan; agua saturada a 90 °C con ±4 % de presión no
dispara; agua líquida a 150 °C y 1 atm dispara, pero con glucosa (sin
presión de vapor) no se evalúa; gas permanente y HCl–agua sin NRTL no se
evalúan.

### Cómo reproducir la tabla

```bash
python - <<'PY'
import json, examples_registry, flowsheet_solver
keys = [e["clave"] for e in json.load(open("data/examples/manifest.json"))["examples"]]
for key in keys:
    fs = examples_registry.load_example(key)
    r = flowsheet_solver.solve(fs)
    for f in r.audit_report.by_category("phase_saturation"):
        print(key, r.overall_status, "|", f.message)
PY
```

## D3.2 — Corrección de los ejemplos y detector en `warning` (2026-12-25)

**Alcance:** aprobado por Karma: corregir, ejemplo por ejemplo, las
corrientes con fase imposible y, al final, subir `phase_saturation` de
`info` a `warning`. El margen del 5 % y los demás umbrales no cambiaron, y
no se silenció ningún aviso. **Base:** `main` en 5a84443.

### Medición sobre `main` antes de tocar nada

Con `main` en 5a84443 (66 ejemplos; `lazo_vapor_lacteo` no dispara) la
tabla de la sección anterior sigue igual: **34 corrientes en 15 ejemplos**.
Lo único que se movió es `nested_recycle`, de 289,9 a 289,3 °C, por D1.

### Criterio

Para cada corriente se eligió entre dos arreglos:

- **Subir la presión.** Cuando el proceso del ejemplo necesita líquido a
  esa temperatura (un lazo líquido de precalentamiento y reactor).
- **Cambiar la fase.** Cuando, a la presión del proceso, el estado real
  es vapor o bifásico (el enfriador que condensa agua del gas de proceso,
  la columna de baja presión).

Siempre se partió de lo que el ejemplo ya fija: la bomba aguas arriba,
la presión declarada del reactor o la columna, las temperaturas bloqueadas.
No se tocó ninguna temperatura.

Hay dos casos en que no hay arreglo de presión ni de fase:

- **La temperatura mala la calcula el solver.**
- **Es un separador cuyo reparto declarado deja el gas sobresaturado.** Ahí
  rotular el gas «bifásico» diría que el separador no separa, y el arreglo
  real cambia el balance de masa.

Esos casos quedan documentados abajo como pendientes.

Las presiones de vapor salen del mismo modelo que el detector: Antoine de
`thermo_db` dentro de su rango y, fuera de él, Peng-Robinson
(`eos.psat_bar`). Las del agua salen de IF97 (`steam_tables`). El reparto
de las corrientes que pasan a bifásicas sigue el patrón que ya usa `hno3`:
`component_vapor_fractions`, la fracción másica de cada especie que va en
el vapor (`docs/AUDITORIA_TERMODINAMICA_2026-11-15.md`). Los no
condensables van enteros al vapor. El agua condensa hasta que su presión
parcial iguala la Psat de IF97 a la T de la corriente (Dalton, condensado
de agua pura, sin solubilidad de gases). Es una asignación declarada, no
un flash. `tests/test_d3_2_fase_imposible.py` comprueba que el vapor queda
saturado al 1 %.

### Corrientes corregidas

| Ejemplo | Corriente | T (°C) | Antes → después | Por qué | Fuente |
|---|---|---|---|---|---|
| `feed_effluent` | S-hot, S-effluent (y todo el lazo tras P-101) | 250 | P 5,013 → 21,013 bar (ΔP de P-101: 4 → 20 bar) | Tolueno puro líquido en un lazo de precalentamiento y reactor. La Psat a 250 °C es 16,8 bar (Tc 318,6 °C); a 5 bar sería vapor. Con 21 bar queda 1,25 veces sobre la Psat. Cambiar la fase rompería lo que el ejemplo enseña: un intercambiador líquido-líquido sin cambio de fase. | Psat: Peng-Robinson con Tc, Pc y ω de `thermo_db`. El margen del 25 % es un **supuesto** (el ejemplo no documenta la presión del reactor). |
| `hen` | S-c3 (190), S-hot y S-eff (260), S-eff2 (193,3) | 190–260 | P 6,013 → 41,013 bar (ΔP de P-101: 5 → 40 bar) | El mismo lazo, con benceno. La Psat a 260 °C es 34,1 bar (Tc 289 °C, Pc 48,9 bar). Como contraste, Lee-Kesler con ω = 0,21 da 34,0 bar; el Antoine extrapolado (40,0 bar) sobrestima. 41 bar es 1,2 veces la Psat. | Peng-Robinson; margen del 20 %: **supuesto**. |
| `hda` | S-2 | 200 | fase vapor → líquido | Tolueno puro a 25 bar, la presión de R-101 que fija el ejemplo. Su Tsat a 25 bar es 279 °C, así que a 200 °C es líquido subenfriado. La vaporización pasa al horno F-101, donde entra el H₂. E-101 pasa de 220,0 a 111,4 kW y F-101 de 406,9 a 515,5 kW: se mueve el latente, la suma no cambia. Con esto desaparece el aviso [W-EOS-RESIDUAL] de S-2. | Peng-Robinson. |
| `hda` | S-8 (y S-7) | 85 | P 25 → 1,013 bar (`pressure_locked` en S-7 y S-8, las salidas de T-101) | Las temperaturas fijadas de la columna (85 °C arriba, 110 °C abajo) son las de 1 atm: el rocío de S-8 es 80,7 °C a 1,013 bar y 228 °C a 25 bar. Los 25 bar llegaban por propagación desde el reactor, sin válvula; el JSON ya traía 1,013 bar como valor inicial. La alimentación S-6 sigue a 25 bar; la válvula de entrada a la columna queda implícita. No se fijó S-6 a 1 atm porque ahí el H₂ disuelto se separa (V = 0,07) y el Detector 1 avisa. | NRTL (`nrtl.dew_point`). Columna a 1 atm: **supuesto**, coherente con las T del ejemplo. |
| `hda_full` | S-9 | 115 | fase líquido → vapor | Alimentación de T-102 a 1,3 bar, la presión que fija el ejemplo (P_op y P bloqueada). La mezcla 62/38 benceno-tolueno tiene burbuja a 96,4 °C y rocío a 102,5 °C a 1,3 bar, así que a 115 °C es vapor sobrecalentado. Subir la presión exigiría más de 2,2 bar en la entrada de una columna que opera a 1,3. E-105 pasa de 29 a 1097 kW (vaporiza la alimentación) y el rehervidor de T-102 de 1583 a 1094 kW. | NRTL. |
| `hda_full` | S-10 (y S-benceno) | 82 | P 1,3 → 1,013 bar | Benceno al 99,5 %: su rocío es 88,6 °C a 1,3 bar y 80,3 °C a 1,013 bar. Con la T del tope fijada en 82 °C, el tope opera a 1 atm y el fondo a 1,3 bar. El fondo S-11 (115 °C, tolueno al 99,5 %) sigue líquido. | NRTL. ΔP de la columna de 0,29 bar: **supuesto**. |
| `reformer_whb` | S-frio | 160 | fase vapor → bifásica (CH₄ 1; agua 0,123; calidad másica 0,342) | Gas de reformado a 25 bar con 73 % molar de agua. Su presión parcial (18,8 bar) supera la Psat de 6,18 bar, así que condensa casi el 88 % del agua. La presión es la del ejemplo, y bajarla a menos de 8,5 bar no tiene sentido en un reformador. E-202 pasa de −11 617 a −50 056 kW: el latente que faltaba. | IF97 y Dalton. |
| `talara` | C-syngas-enfriado | 40 | fase gas → bifásica (agua 0,0139; resto 1; calidad 0,691) | Salida del enfriador E-SYNGAS hacia el separador de condensado V-SYNGAS-AGUA. La presión parcial del agua (4,2 bar) es mucho mayor que su Psat (0,074 bar). Antes, el separador cargaba −547 kW, la condensación escondida en un recipiente. Ahora la carga el enfriador (−640 → −1179 kW) y el recipiente queda casi adiabático (−7,1 kW). | IF97 y Dalton. |
| `quimpac` | S-cl2-cold | 15 | fase gas → bifásica (agua 0,0635; cloro 1; calidad 0,959) | Cloro húmedo enfriado antes de la torre de secado T-301. El agua (0,23 bar contra 0,017 bar de Psat) condensa en E-301. El cloro sigue vapor: su y·P es 1,48 bar, bajo su Psat de 5,91 bar. E-301 pasa de −0,8 a −2,8 kW y T-301 de −2,2 a −0,1 kW. | IF97, Dalton y Peng-Robinson para el cloro. |
| `hno3` | A11-NOx-ox | 40 | fase gas → bifásica (agua 0,0965; resto 1; calidad 0,964) | Salida de R-301 a 40 °C y 11 bar hacia la absorción R-401. El agua (0,716 bar contra 0,074 bar) condensa. El NO₂ (y·P 1,39 bar, Psat 2,70 bar por Peng-Robinson, sin la dimerización a N₂O₄) sigue vapor, como en las otras corrientes bifásicas del ejemplo. No se modela la formación de ácido débil. R-301 pasa de −166,1 a −203,8 kW y R-401 de −174,6 a −136,9 kW. | IF97 y Dalton; Peng-Robinson para el NO₂. |

### Las que siguen disparando (ahora `warning`)

| Ejemplo | Corrientes | Por qué no se corrigió | Qué haría falta |
|---|---|---|---|
| `haber_rec` (ya `warning` por D1) | S-gases, S-recycle (40 °C), S-mix (48,3 °C), a 200 bar | V-101 separa el NH₃ líquido, pero el gas que sale declarado lleva 49,6 % másico de NH₃: y·P = 66,7 bar contra una Psat de 15,6 bar. Subir la presión empeora el problema, y pasar el gas a bifásico diría que el separador no separa. | Cambiar el reparto de V-101 (o su temperatura), lo que mueve el reciclo y el balance de masa. Pregunta en la §8. |
| `industrial` (ok → `warning`) | S-2, S-3 (agua); S-V201-vapor, S-purge, S-rec-cold, S-recycle (metanol) | El gas fresco, con 1,1 % de agua, se enfría a 40 °C y 80 bar sin separador de condensado, y V-201 deja 2,8 % de metanol en el gas. Se probó pasar solo S-2 a bifásica: M-101 «evapora» ese agua en S-3 y la baja de 40,4 a 35,2 °C, y S-3 pediría un reparto agua-metanol que viene del reciclo sobresaturado. | Un separador de condensado tras E-101 y el reparto de V-201. Pregunta en la §8. |
| `hno3` (ok → `warning`) | A9b-gas-NOx | Es la salida gaseosa del separador V-201 y lleva 4 % de agua (y·P 0,277 bar contra 0,124 bar). Su alimentación A8 declara toda el agua líquida, pero V-201 manda al condensado solo 1031 de las 1590 unidades de agua. | El reparto de V-201. Pregunta en la §8. |
| `smr_eq` (ok → `warning`) | S-mix | La causa es el vapor de alimentación S-vapor, a 200 °C y 25 bar con Tsat IF97 de 224 °C: vapor bajo su saturación, la misma decisión pendiente de Karma que `boiler_ft`. El detector no ve S-vapor porque no tiene composición, solo `main_component`; es un límite del detector, que no se cambió aquí. | La T del vapor de proceso (decisión de Karma). |
| `boiler_ft` (ya `warning`) | S-bfw, S-steam | Decisión pendiente de Karma (A2), no se tocó. | — |
| `sidedraw` (ok → `warning`) | S-top, S-side, S-bot | La T la calcula el solver, que ya avisa [W-T-OVERRIDE]. La columna es un splitter con duty fijo de 2600 kW, sin condensador, y todas las salidas son líquidas: los 2600 kW se van en calor sensible y las salidas quedan a 338–366 °C. Además, la T de alimentación (70 °C) no está bloqueada y el solver la lleva a 25 °C. No son kelvin tomados como °C, como sugería la sección anterior. | Revisar el ejemplo o el modelo de columna-splitter (D3.7). |
| `nested_recycle` (ok → `warning`) | S-mix, S-rxout (289,3 °C) | La T la calcula el solver ([W-T-OVERRIDE]). M-101 mezcla el reciclo en vapor (S-rec-vap2, 113,6 °C) con líquido y declara la salida líquida, sin flash: el latente del vapor calienta el líquido hasta 289 °C. | Un mezclador que resuelva la fase de su salida (D3.7). |
| `double_effect` (ok → `warning`) | S-vap1, S-vap2 | La T la calcula el solver ([W-T-OVERRIDE]): los vapores de los efectos quedan en 25 °C, la T de referencia. Otro frente trabaja hoy en los puertos de vapor del evaporador; no se tocó. | Resolver la T de los efectos del evaporador (D3.7). |

### Estado del barrido

`gate_physical_examples.py`: 66/66, con **13 en `warning`**: los 7 de
antes (`ethanol`, `haber_rec`, `rxn_flash_col`, `talara`, `soap`,
`glass`, `boiler_ft`) más 6 que pasan de `ok` a `warning` por una fase
imposible pendiente (`smr_eq`, `industrial`, `hno3`, `sidedraw`,
`nested_recycle`, `double_effect`). De los 13 ejemplos que el PR #187
calculaba que pasarían a `warning`, 7 ya no lo hacen: `hda`, `hda_full`,
`quimpac`, `feed_effluent`, `hen` y `reformer_whb` siguen `ok`, y
`haber_rec` ya estaba en `warning`.

### Goldens

Se regeneraron con `export_examples.py` solo las claves que cambian (las
otras 53 dan el mismo golden byte a byte):

| Ejemplo | Campo | Antes | Después | Por qué |
|---|---|---|---|---|
| `feed_effluent` | `sum_duty` | 386,71 kW | 390,66 kW | La bomba con ΔP de 20 bar consume 3,9 kW más |
| | `ISBL` | 3 313 586 USD | 4 337 041 USD | Equipos a 21 bar |
| | `max_energy_imbalance` | 0,99 kW | 4,93 kW | Es P-101: el solver no sube la T por el trabajo de la bomba (simplificación previa); crece con el ΔP |
| | `sum_abs_pressure_bar` | 26,078 | 106,078 | Presión del lazo |
| `hen` | `sum_duty` | 348,88 kW | 359,13 kW | Bomba con ΔP de 40 bar |
| | `ISBL` | 3 406 232 USD | 4 898 768 USD | Equipos a 41 bar |
| | `max_energy_imbalance` | 1,46 kW | 11,71 kW | P-101, como arriba |
| | `sum_abs_pressure_bar` | 43,104 | 288,104 | Presión del lazo |
| `hda` | `sum_duty` | 69,139 | 69,808 | E-103 con S-8 a 1 atm (residual del vapor) |
| | `ISBL` | 9 704 815 USD | 9 650 113 USD | E-101/F-101 se reparten el latente; columna a 1 atm |
| | `sum_abs_pressure_bar` | 278,039 | 206,078 | T-101 a 1,013 bar |
| `hda_full` | `sum_duty` | 624,94 | 1202,39 | E-105 vaporiza la alimentación de T-102 |
| | `max_energy_imbalance` | 993,69 kW | 1571,14 kW | Es T-102: el canario resta solo el rehervidor, así que lo que mide es el condensador, mayor con alimentación vapor |
| | `ISBL` | 28 833 101,91 | 28 833 101,45 | — |
| | `sum_abs_pressure_bar` | 410,252 | 409,678 | S-10 y S-benceno a 1,013 bar |
| `reformer_whb` | `sum_duty` | −15 132,3 kW | −53 571,6 kW | Latente del agua que condensa en E-202 |
| | `ISBL` | 21 733 107 USD | 21 903 541 USD | E-202 más grande |
| | `sum_abs_vapor_fraction` | 0 | 0,342 | S-frio bifásica |
| `talara` | `ISBL` | 50 934 366 USD | 50 010 299 USD | El separador ya no carga −547 kW |
| | `sum_abs_vapor_fraction` | 4,861 | 5,552 | C-syngas-enfriado bifásica |
| `quimpac` | `sum_abs_vapor_fraction` | 1,0 | 1,959 | S-cl2-cold bifásica |
| `hno3` | `overall_status` | ok | warning | A9b pendiente |
| | `ISBL` | 10 637 955 USD | 10 568 549 USD | Reparto de duty R-301 / R-401 |
| | `sum_abs_vapor_fraction` | 5,583 | 6,547 | A11 bifásica |
| `smr_eq`, `industrial`, `sidedraw`, `nested_recycle`, `double_effect` | `overall_status` | ok | warning | Solo el estado: la fase imposible pendiente pasa a `warning` |

Los hashes de presión o de calidad cambian en las mismas claves. Las
unidades de caudal son las de cada ejemplo (t/año en `hda`).

### Interfaz

Con `warning`, el informe del solver lista el aviso en «Advertencias de
consistencia» (D3.4). Capturas (`tools/capturas_d3_2_fix.py`, Qt
offscreen, `widget.grab()`, estilo actual, claro y oscuro):

- `hda`, corregido: desaparecen los dos avisos [W-EOS-RESIDUAL] de
  «Conciencia física» (el contador baja de 2 a 0):
  `docs/capturas/d3_2_fix_hda_{claro,oscuro}_{antes,despues}.png`.
- `smr_eq`, pendiente: «Convergió» → «Convergió con advertencias», con el
  aviso `phase_saturation` de S-mix:
  `docs/capturas/d3_2_fix_smr_eq_{claro,oscuro}_{antes,despues}.png`.

En tema oscuro el cuerpo del informe sigue gris claro. Es lo que ya anotó
D3.4 y no cambia aquí.

### Pruebas

`tests/test_d3_2_fase_imposible.py`:

- Los ejemplos corregidos ya no disparan y mantienen su estado.
- `hno3` solo dispara en A9b.
- `feed_effluent` con la bomba vieja (5 bar) vuelve a disparar, ahora como
  `warning`, y mueve el estado.
- Una corriente sintética de benceno líquido a 260 °C y 6 bar da `warning`.
- El reparto declarado de las cuatro corrientes bifásicas deja el agua del
  vapor saturada al 1 % según IF97.

En `tests/test_d1_residual_enthalpy.py`, `hda` ya no avisa
[W-EOS-RESIDUAL] y el aviso vuelve si S-2 se rotula vapor otra vez.

Tres pruebas que exigían `ok` ahora aceptan exactamente los avisos
`phase_saturation` pendientes, con nombre de corriente:

- `test_multitear_broyden` (`nested_recycle`: S-mix y S-rxout, D3.7).
- `test_wegstein_vectorial` (`haber_rec`: S-gases, S-mix y S-recycle,
  D3.6).
- `test_multitear_s2c`, un flowsheet sintético. Hallazgo colateral: el
  flash que activa S2-C deja el benceno del vapor un 10 % sobre su
  saturación (y·P 0,147 bar contra una Psat Antoine de 0,134 bar a 25 °C
  y 10 bar). No se tocó: queda anotado para quien revise S2-C.

## D3.7 — Temperaturas que calculaba el solver (2026-12-25)

**Alcance:** los tres ejemplos que el detector de fase imposible marcaba
con una T calculada por el solver (`sidedraw`, `nested_recycle`,
`double_effect`). Dos causas estaban en el solver y se corrigieron con
pruebas de caso mínimo. La tercera estaba en el modelado del ejemplo y se
corrigió en el JSON. No se tocaron umbrales ni avisos. **Base:** rama de
D3.2 (PR #197) en 081857b.

### Causas

| Ejemplo | Causa | Dónde | Caso mínimo |
|---|---|---|---|
| `nested_recycle` | La salida única de un bloque se invertía con su fase declarada (`stream_enthalpy.temperature_for_enthalpy` deja la fase fija «a propósito»). M-101 recibe el reciclo vapor (S-rec-vap2, 113,6 °C) y declara S-mix líquida: el latente del vapor se gastaba como calor sensible del líquido, que llegaba a 289 °C a 1 atm. R-101 (sin reacción) pasaba el mismo estado a S-rxout. | `flowsheet_solver._solve_energy_iteration`, rama de salida única (antes de este PR, líneas 1808-1822) | `tests/test_d3_7_temperaturas_solver.py::_mixer_fs`: metanol-agua líquido a 30 °C + vapor a 113,6 °C a 1,013 bar, salida declarada líquida. Antes: líquido a más de 200 °C. |
| `double_effect` | Ningún paso fijaba la T de las salidas de un evaporador activo. `solve_evaporators` escribe masa, composición y fase, pero no T. `_reset_propagated_values` deja en T_REF = 25 °C toda salida sin bloquear, y la iteración de energía no propaga T en bloques de dos salidas que no son splitter. El vapor quedaba a 25 °C y 3 bar, cuando su Tsat es 133,7 °C, con −1951 kW de residuo. Además, la alimentación declarada a 60 °C no estaba bloqueada y pasaba a 25 °C (reinicio de alimentaciones). | `flowsheet_solver.solve_evaporators` (4609) y `_solve_energy_iteration` | `_evap_fs`: sacarosa al 12 % a 60 °C, CF = 2, salidas libres a 1,013 y 0,5 bar. |
| `sidedraw` | El ejemplo modela la columna con un splitter: duty fijo de 2600 kW (el del rehervidor), sin condensador y con las tres salidas líquidas. La regla del splitter reparte la entalpía por igual entalpía específica, así que los 2600 kW se iban en calor sensible (366, 338 y 361 °C). Además, la alimentación (70 °C) no estaba bloqueada y pasaba a 25 °C, y la columna quedaba a 4,013 bar por la bomba, aunque sus T declaradas son las de 1 atm. | Modelado del ejemplo; la regla del splitter está en `_solve_energy_iteration` (rama `splitter_active`) | El propio ejemplo (`test_splitter_con_T_fijadas_y_duty_libre_no_avisa_cambio_de_fase`). |

### Qué cambió en el solver

1. **La fase de una salida única libre sale del balance** (`_ph_outlet_state`).
   Solo actúa si la fase de la salida no está bloqueada y la T de la
   inversión de siempre contradice la fase declarada (líquido sobre su
   burbuja o vapor bajo su rocío). En ese caso resuelve la fase con el
   mismo modelo que `_infer_phase_from_TP`: líquido si h ≤ h_L(T_burbuja),
   vapor si h ≥ h_V(T_rocío) y bifásica entre las dos. En el caso
   bifásico, la T sale por bisección con el título del flash NRTL y el
   título final se despeja de la entalpía, así que el balance cierra
   exacto. No cambia nada con la fase bloqueada, con asignación por
   componente (`component_vapor_fractions`) o si no se pueden calcular la
   burbuja y el rocío (no condensables, sin Antoine). Las burbujas y
   rocíos se cachean por composición y P (`_bubble_dew_K`).
2. **El evaporador fija la T de sus salidas libres**
   (`_evaporator_boiling_outlets`). El concentrado y el vapor salen a la
   ebullición del concentrado a la P de su salida: la burbuja NRTL de su
   composición (el soluto no volátil la sube, Raoult con γ) o, si el
   concentrado es el volátil puro, su Tsat (IF97 para el agua). El duty,
   si no está fijado, lo infiere el balance de siempre: el evaporador
   cuenta como bloque con estado especificado en
   `auto_set_duties_from_thermo`, y en `dof_audit` como bloque con T de
   salida especificada. Los evaporadores de `sugar`, `leche_gloria`,
   `salt_crystal` y `quimpac` tienen sus T bloqueadas y no cambian.
   *Límite:* la P de ebullición es la de la corriente de salida. El
   `P_op_bar` del bloque no se usa para fijar la presión, porque vale
   1,0 por omisión en todos los bloques y no se distingue de «sin
   declarar». Para operar al vacío hay que bloquear la P de las salidas,
   como en `sugar`.
3. **Splitter que separa por componentes, con todas las T de salida
   fijadas y duty libre:** el estado ya está especificado y el duty lo
   infiere el balance. La regla de reparto por igual entalpía específica
   solo vale para un split físico, con la misma composición en todas las
   ramas. Entre productos distintos avisaba un «cambio de fase parcial»
   que no existe. En un split físico la regla y su aviso se mantienen:
   así sigue el aviso de D1 por la purga estrangulada de `haber_rec`
   (V-102, Joule-Thomson). Una primera versión sin la condición de
   composición lo silenciaba, y `test_wegstein_vectorial` lo detectó.

### Qué cambió en los ejemplos

| Ejemplo | Cambio | Por qué | Fuente |
|---|---|---|---|
| `sidedraw` | S-feed: T bloqueada en 70 °C (el valor del JSON) | Sin bloquear, el reinicio la llevaba a 25 °C ([W-T-OVERRIDE]). | La T del JSON. |
| | T-101: duty 2600 kW fijo → libre (lo infiere el balance: 77,8 kW netos) | Un casco de columna sin condensador no puede recibir el calor del rehervidor y dar productos líquidos. El neto rehervidor − condensador es la diferencia de entalpía entre productos y alimentación. El reparto de 2600 kW entre los dos equipos pide un modelo de columna (pregunta en la §8). | Balance del solver. |
| | S-top, S-side, S-bot: P bloqueada en 1,013 bar; T 66/79/100 → 65,7/75,9/95,3 °C, bloqueadas | Las T del ejemplo eran las de ebullición normal de los componentes puros. Los productos se extraen como líquido saturado, a su burbuja a la P de la columna. Las burbujas NRTL a 1,013 bar son 65,76, 75,96 y 95,31 °C, redondeadas hacia abajo a 0,1 °C. A 4,013 bar serían 105, 115 y 139 °C. La válvula de entrada a la columna queda implícita, como en `hda`. | NRTL (`nrtl.bubble_point`). Columna a 1 atm: **supuesto**, coherente con las T del ejemplo. |
| `double_effect` | S-juice: T bloqueada en 60 °C (el valor del JSON) | Igual que en `sidedraw`. | La T del JSON. |
| | EV-101, EV-102: duty 3500 y 1700 kW fijos → libres (1629 y 717 kW) | Con CF = 2 fijo y la T de ebullición, el duty queda determinado. Los valores fijos no tenían fuente y el balance no cerraba: con 3500 kW y CF = 2 sobraban 1871 kW en EV-101. Cálculo a mano: 0,634 kg/s × 2257 kJ/kg ≈ 1431 kW de latente, más 1,27 kg/s × 3,8 kJ/kg·K × 40,5 K ≈ 195 kW de sensible, ≈ 1626 kW. | Balance del solver. El calor latente del agua (2257 kJ/kg a 100 °C) es **de memoria** (tablas de vapor). |
| | S-conc1, S-vap1, S-conc2, S-vap2: P bloqueada en 1,013 bar | Las T declaradas (95–100 °C) son las de 1 atm. Sin bloquear, los efectos quedaban a 3,013 bar por la bomba (Tsat 133,7 °C). Con 1 atm, el concentrado sale a 100,53 °C (24 % de sacarosa) y 101,41 °C (48 %). La elevación del punto de ebullición, 0,56 y 1,44 K sobre la Tsat IF97 de 99,97 °C, es la de Raoult con γ de NRTL. | NRTL e IF97. Efectos a 1 atm: **supuesto**. |

El ejemplo sigue sin ser un doble efecto de verdad: cada efecto tiene su
calor propio y los dos vapores se ventean. Acoplarlo (S-vap1 calienta
EV-102 a menor presión) necesita los puertos de vapor del evaporador
(PR #196) y es una decisión de alcance: pregunta en la §8.

### Estado del barrido

`gate_physical_examples.py`: 66/66, con **10 en `warning`** (antes 13).
`sidedraw`, `nested_recycle` y `double_effect` pasan a `ok`, sin
`phase_saturation`. Siguen en `warning` `ethanol`, `haber_rec`,
`rxn_flash_col`, `talara`, `soap`, `glass`, `boiler_ft`, `smr_eq`,
`industrial` y `hno3`.

### Goldens

Con el cambio de solver solo, `gate_examples.py` mueve **solo**
`nested_recycle` y `double_effect`; los otros 64 dan el mismo golden. Con
los dos JSON corregidos se mueve además `sidedraw`. Regenerado con
`export_examples.py`; cambian solo estas tres claves:

| Ejemplo | Campo | Antes | Después | Por qué |
|---|---|---|---|---|
| `nested_recycle` | `overall_status` | warning | ok | Sin fase imposible |
| | `sum_abs_temperature` | 1203,34 | 776,67 | S-mix y S-rxout: 289,3 → 76,0 °C |
| | `sum_abs_vapor_fraction` | 1,0 | 2,251 | S-mix y S-rxout bifásicas (título 0,625) |
| | hashes de T y de título | — | — | Mismas corrientes. Caudales, duties (V-101 137,45 kW), ISBL y presiones no cambian: el mezclador es adiabático, así que la entalpía que entra al flash es la misma. |
| `double_effect` | `overall_status` | warning | ok | Sin fase imposible |
| | `sum_duty` | 5200,35 kW | 2346,04 kW | Duties inferidos (1629 + 717 + bomba 0,36) |
| | `max_energy_imbalance` | 1951,48 kW | 0,36 kW | Cierra; el resto es la bomba (simplificación previa, ver `feed_effluent`) |
| | `ISBL` | 5 673 349 USD | 3 107 536 USD | Evaporadores dimensionados con el duty real |
| | `sum_abs_temperature` | 150,0 | 523,88 | Salidas a 100,5 y 101,4 °C; alimentación a 60 °C |
| | `sum_abs_pressure_bar` | 16,078 | 8,078 | Efectos a 1,013 bar |
| `sidedraw` | `overall_status` | warning | ok | Sin fase imposible |
| | `sum_duty` | 2600,73 kW | 77,81 kW | T-101 neto inferido (77,03) + bomba (0,78) |
| | `max_energy_imbalance` | 0,73 kW | 0,78 kW | Es la bomba |
| | `sum_abs_temperature` | 1115,81 | 376,9 | Productos a su burbuja; alimentación a 70 °C |
| | `sum_abs_pressure_bar` | 17,065 | 8,065 | Productos a 1,013 bar |

El ISBL de `sidedraw` no cambia: el costo de la torre no depende del duty.

### Interfaz

Capturas del informe del solver (`tools/capturas_d3_7.py`, Qt offscreen,
`widget.grab()`, estilo actual, claro y oscuro):

- `nested_recycle`: «Convergió con advertencias» → «Convergió».
  Desaparecen los dos avisos `phase_saturation` y el [W-T-OVERRIDE] de
  S-rxout (Conciencia física: 3 → 2).
  `docs/capturas/d3_7_nested_recycle_{claro,oscuro}_{antes,despues}.png`.
- `double_effect`: igual, sin avisos de fase y sin [W-T-OVERRIDE].
  `docs/capturas/d3_7_double_effect_{claro,oscuro}_{antes,despues}.png`.

Quedan en `nested_recycle` dos [W-T-OVERRIDE] advisorios (S-mix 40 → 76 °C
y S-rec-vap2 80 → 114 °C). Son valores iniciales viejos de corrientes
internas: el JSON de ese ejemplo no se tocó. Hallazgo colateral, no
tocado: la cabecera dice «sin advertencias» mientras el contador muestra
2 (las de Conciencia física, que por diseño no mueven el estado).

### Pruebas

`tests/test_d3_7_temperaturas_solver.py` (11 pruebas):

- Mezclador con vapor: sale bifásico entre su burbuja y su rocío y la
  entalpía se conserva a 1e-7.
- Mezclador con fase bloqueada: se respeta la fase y el detector avisa.
- Mezcla que queda líquida, o que se vaporiza entera: fase y T correctas.
- Evaporador a 1,013 y 0,5 bar: sale a la burbuja NRTL, entre 0 y 2 K
  sobre la Tsat IF97, y el duty inferido cierra el balance.
- Evaporador con T bloqueadas: no se toca.
- Splitter por componentes con T fijadas y duty libre: sin aviso de
  «cambio de fase». El split físico de `haber_rec` conserva su aviso
  (`test_wegstein_vectorial`).
- Los tres ejemplos: `ok` y sin `phase_saturation`.

`test_multitear_broyden` (`nested_recycle`) vuelve a exigir `ok` sin
avisos de consistencia.
