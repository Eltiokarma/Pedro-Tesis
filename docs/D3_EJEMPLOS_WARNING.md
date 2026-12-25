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

*Actualización 2026-12-25 (D3.1):* `ethanol` y `rxn_flash_col` pasan a
`ok`: Underwood busca θ entre los claves y el FUG trabaja en moles. Quedan
**5** en `warning`. Detalle en la sección «D3.1» al final.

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
   a Karma.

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

## D3.1 — Underwood con θ entre los claves y FUG en base molar (2026-12-25)

**Alcance:** `distillation_fug.py` (Underwood, conversión a moles, latente
de los duties), el reparto de Fenske-Hengstebeck en
`flowsheet_solver.solve_columns`, el balance de energía y el texto de diseño
FUG del inspector (`inspector_evidence.py`) y la purga fijada de `hda`.
Ningún umbral cambió y ningún aviso se silenció.

### Qué estaba mal

1. **Raíz de Underwood fuera de los claves.** `underwood()` buscaba θ por
   bisección en (α_HK, α_max). Con un ligero no clave (CO₂ en `ethanol` y
   `rxn_flash_col`, H₂ en `ethylene_crk`) ese intervalo contiene el polo de
   α_LK y la bisección devolvía la raíz de arriba (θ = 199,8, 165,6 y 7,14).
   La raíz útil es la única que cumple α_HK < θ < α_LK (Underwood 1948;
   Seader, Henley y Roper, *Separation Process Principles*, §9.3, métodos
   aproximados FUG; Wankat, *Separation Process Engineering*, cap. 7; citado
   de memoria, sin página verificada: en esta sesión no hubo acceso a los
   libros). Entre dos polos consecutivos F(θ) = Σαᵢzᵢ/(αᵢ−θ) − (1−q) va de
   −∞ a +∞ y es creciente, así que hay una sola raíz y la bisección acotada
   la encuentra siempre.
2. **Componentes intermedios.** Si hay componentes con α entre los claves
   (distribuyen), hay una raíz por cada subintervalo; la segunda ecuación se
   escribe para todas y queda un sistema lineal en R_min + 1 y en el destilado
   de los intermedios (Underwood «clase 2», misma sección de Seader, Henley y
   Roper). `underwood()` lo resuelve así. Ningún ejemplo del catálogo tiene
   intermedios; lo cubre una prueba.
3. **Fracciones másicas tomadas como molares.** Underwood, la fórmula binaria
   de R_min y Kirkbride recibían las fracciones másicas del solver.
   `design_column` ahora convierte a moles con la M de `thermo_db` (la misma
   fuente que `flowsheet_solver._mass_to_mol`; en `main` no existe
   `thermo_db.molar_mass`), y devuelve caudales y composiciones en masa como
   antes. Fenske no cambia: su cociente es el mismo en las dos bases (las M de
   LK y HK se cancelan entre tope y fondo); se le pasan moles igual. Gilliland
   y los duties usan R = L/D, que con condensador total es el mismo en masa y
   en moles. Fenske-Hengstebeck reparte cada componente por dᵢ/bᵢ, también
   igual en las dos bases, así que sigue en masa.
4. **γ de NRTL con másicas.** `relative_volatility` recibía la composición
   másica de tope y fondo como si fuera molar, y dejaba fuera de γ a un clave
   con x ≤ 0,001 (el etanol en el fondo de `ethanol`): α caía a Raoult (2,2 en
   vez de ≈ 9 a dilución). Ahora recibe moles y los dos claves entran siempre.
5. **Hengstebeck con otros α.** El solver repartía los productos con α
   calculados a T_feed, distintos de los α con que Fenske sacó N_min. Con
   eso el destilado no cumplía la spec de los claves: en `rxn_flash_col`
   etanol/(etanol+agua) = 0,51 contra 0,85; en `ethylene_crk` 0,86 contra
   0,98; en `hda` el fondo salía con 1,95 % de benceno contra 2 %. Ahora usa
   los α de `design_column` (promedio tope-fondo).
6. **Latente de los duties (revisión del cierre de energía).** Q_cond se
   calculaba con el ΔH_vap promediado con la composición del **feed** a
   T_feed (el comentario decía «destilado»), daba ΔH_vap extrapolado de
   Antoine a gases por encima de su Tc (CO₂ a 78 °C: 374 kJ/kg; H₂ a
   −40 °C: 394 kJ/kg) y sumaba el vapor del feed al rehervidor en vez de
   restarlo. Con R corregido (×30 en `ethanol`) esos errores dominaban:
   el condensador de `ethanol` salía en −839 kW con ΔH_vap del agua. Ahora:
   Q_cond = −(R+1)·D·ΔH_vap(destilado, T_tope), con latente 0 para los
   supercríticos, y Q_reb(FUG) = −Q_cond − F·(1−q)·ΔH_vap(feed).

### Cierre de energía de cada columna

El solver no usa el Q_reb del FUG: deriva el rehervidor por primera ley,
Q_reb = (H_D + H_B − H_F) − Q_cond (`flowsheet_solver.py`, «Energía por
PRIMERA LEY»). Por construcción el bloque cierra exacto (residuo 0,000 kW en
las 8 columnas; 0,669 kW en `hda`, igual que antes, por la traza de H₂). Lo
que se revisó es que los dos duties sean físicos: Q_cond < 0 y Q_reb > 0 en
las 8, y Q_reb del FUG del mismo orden que el de primera ley.

El canario `max_energy_imbalance` del golden mide |H_out − H_in − duty| con
`duty` = Q_reb solo, así que para una columna vale |Q_cond|. Es una
convención del canario (su docstring lo dice: «incluye convenciones de
modelado»), no un desbalance: por eso sube en `ethanol` (23 → 194 kW) y en
`rxn_flash_col` (22 → 258 kW). La «subida a 1084 kW» que D3 anotó para
`ethanol` era ese mismo |Q_cond| con el latente del agua; con el latente del
destilado queda en 194 kW.

El inspector mostraba el mismo error: su tarjeta «Balance de energía»
comparaba ΔH con Q_reb solo y en `ethanol` pasaba de «cierra» a «err
−88 %». Ahora suma el condensador de la columna (`_Q_cond_kW`, el mismo que
cuenta el aviso W-ENERGY-BLOCK del solver) y lo muestra como «Q cond».

### Antes y después, columna por columna

«Antes» = `main` en eda2553; «después» = esta rama. Q_reb es el del bloque
(primera ley); ΔH = H_D + H_B − H_F. Medido con el guion de
`docs/D3_EJEMPLOS_WARNING.md` (envolviendo `design_column` y `underwood`).

| Ejemplo | θ | R_min | R | N | Q_cond (kW) | Q_reb (kW) | ΔH (kW) | Estado |
|---|---|---|---|---|---|---|---|---|
| `ethanol` | 199,82 → 3,657 | 0 (recortado) → 7,36 | 0 → 11,03 | 34,72 → 10,25 | 0,0 → −193,6 | 17,1 → 220,0 | 17,1 → 26,4 | warning → ok |
| `rxn_flash_col` | 165,59 → 3,357 | 0 (recortado) → 9,45 | 0 → 14,18 | 11,09 → 8,35 | 0,0 → −257,7 | 58,4 → 289,4 | 58,4 → 31,7 | warning → ok |
| `ethylene_crk` | 7,135 → 1,402 | 1,136 → 1,624 | 2,044 → 2,922 | 20,95 → 20,01 | −14,1 → −19,4 | 3,6 → 7,9 | −10,5 → −11,5 | ok → ok |
| `acetic` | — | 5,747 → 3,167 | 8,620 → 4,750 | 12,44 → 12,82 | −10,3 → −10,2 | 2,2 → 2,1 | −8,1 → −8,1 | ok → ok |
| `distillation` | — | 1,252 → 1,160 | 1,878 → 1,740 | 15,87 → 16,02 | −118,7 → −113,1 | 187,7 → 182,2 | 69,1 → 69,1 | ok → ok |
| `hda` | — | 0,709 → 0,701 | 1,063 → 1,051 | 17,28 → 17,31 | −103,3 → −102,5 | 203,1 → 202,1 | 100,5 → 100,3 | ok → ok |
| `hda_full` | — | 1,078 → 1,016 | 1,402 → 1,321 | 24,93 → 25,11 | −993,7 → −967,4 | 1582,6 → 1556,2 | 588,9 → 588,9 | ok → ok |
| `industrial` | — | 0,050 → 0,050 | 0,070 → 0,070 | 18,49 → 18,89 | −127,3 → −124,9 | 231,5 → 229,6 | 104,2 → 104,7 | ok → ok |

«—»: binario con q = 1, sin Underwood (fórmula binaria cerrada). En
`industrial` la fórmula binaria sale negativa (el feed ya tiene 98,8 % de
metanol para una spec de 99 %) y se usa el piso de 0,05 que ya existía.

Por qué los números no son los que anticipó D3 (15,3, 5,70 y 3,12): esos se
calcularon con θ acotado pero **con fracciones másicas**. En `ethylene_crk`
el H₂ es 3,4 % en masa pero 34 % molar; en `ethanol` el etanol es 5,75 % en
masa y 2,4 % molar. En `ethanol` y `rxn_flash_col` además cambia α (punto 4
de arriba: 1,61 → 3,87 y 3,13 → 3,58).

**Límite del método, no del código:** para etanol–agua el R_min de
Underwood con α constante (7,36) queda muy por encima del pinch riguroso
con NRTL. Como referencia (comparación ejecutada, no dato publicado): el
pseudobinario de `ethanol` (z = 0,024, x_D = 0,61 molar, q = 1) tiene su
pinch en la alimentación con R_min ≈ 2,8 (máximo de (x_D − y*)/(x_D − x)
sobre la curva de `nrtl.bubble_point`). α varía de 1,6 en el tope a 9,4 en el
fondo y ningún promedio constante lo representa. Para estas columnas el
método riguroso del repo es Wang-Henke (`column_method = "wanghenke"`);
cambiarlo es decisión del ejemplo (pregunta en la §8 del roadmap).

### Cambios de estado

- `ethanol` y `rxn_flash_col` pasan de `warning` a `ok`. Su único aviso era
  «R=0.000 ≤ R_min=0.000: imposible» de su columna (tabla de arriba de este
  documento); con θ entre los claves R_min es positivo, R = 1,5·R_min y
  Gilliland converge. No queda ningún otro aviso en `energy_warnings`,
  `consistency_warnings` ni `hx_warnings`. Barrido físico: 66/66, con **5**
  en `warning` (antes 7): `haber_rec`, `talara`, `soap`, `glass`,
  `boiler_ft`.
- `hda` no cambia de estado, pero lo habría hecho: con la columna cumpliendo
  su spec de fondo el reciclo baja de 2076 a 2013 t/a, se produce menos
  metano y la purga fijada (flujo y composición, sin fuente: calculada para
  el reciclo viejo) dejaba a V-101 con 1,3 % de metano sin cerrar (aviso
  `component_balance_strict` y gate de balance por componente en rojo).
  Se recalculó la purga con el mismo criterio con que se había fijado (purga
  = H₂ + CH₄ de S-5 menos lo disuelto en S-6), por iteración hasta
  ±0,01 t/a: 1828,35 → 1809,28 t/a y x_H₂ 0,1574 → 0,1590
  (`hda.json`, corriente S-purga-H2). Con el valor viejo el error ya era de
  0,6 %. La prueba `test_hda_sigue_pasando` pasa de S-1 = 10 926 a 10 864.

### Goldens

`export_examples.py` regeneró `_golden.json`; cambian **solo** las 8 claves
con columna FUG:

| Ejemplo | Campos que cambian | Justificación |
|---|---|---|
| `ethanol` | `overall_status` warning → ok; `sum_duty` 21,82 → 215,11; `max_energy_imbalance` 23,40 → 193,55; `sum_abs_temperature` 553,30 → 555,96; hashes de composición, caudal y T | R_min deja de estar recortado (θ entre claves, moles, α molar); el destilado cumple etanol/(etanol+agua) = 0,80; el canario sube porque vale \|Q_cond\| |
| `rxn_flash_col` | `overall_status` warning → ok; `sum_duty` 149,60 → 380,63; `max_energy_imbalance` 21,62 → 257,71; hashes de composición y caudal | Igual; el destilado pasa de 0,51 a 0,85 de etanol/(etanol+agua), la spec |
| `ethylene_crk` | `sum_duty` 83,44 → 87,68; `sum_abs_temperature` 2483,71 → 2486,68; hashes de composición, caudal y T | θ entre claves y H₂ en moles; el destilado cumple 0,98 (antes 0,86) |
| `hda` | `sum_duty` 69,14 → 69,02; `sum_abs_mass_flow` 96 448,6 → 95 990,5; `max_energy_imbalance` 114,86 → 114,21; hashes de composición y caudal | Fondo de T-101 en su spec (2 % de benceno), reciclo menor y purga recalculada |
| `industrial` | `sum_duty` −3811,26 → −3813,62; `sum_abs_mass_flow` y `sum_abs_temperature`; hashes de composición, caudal y T | El fondo de T-201 pasa de 13,4 % a 0,51 % de metanol (spec 0,5 %) con los α de Fenske |
| `distillation` | `sum_duty` 129,73 → 124,20; `max_energy_imbalance` 118,66 → 113,12 | R_min en moles (0,50 en masa = 0,54 molar) y latente del destilado |
| `hda_full` | `sum_duty` 624,94 → 598,63; `max_energy_imbalance` 993,69 → 967,39 | Igual que `distillation` |
| `acetic` | `sum_duty` −99,953 → −100,042 | R_min en moles (5,75 → 3,17): metanol 32 y ácido acético 60 g/mol |

Ningún `ISBL` cambia (el dimensionado de las columnas no depende de R).

### Inspector

El texto «Columna — Diseño FUG / MESH» adivinaba LK y HK por el componente
mayoritario de cada salida; en `ethanol` (feed 90 % agua) salían al revés
(«LK / HK water / ethanol», α = 0,29 y el aviso «separación NO factible»).
Si la columna declara sus claves (`column_LK`, `column_HK`, la spec del
solver) ahora usa esas, con la presión del feed y el `column_R_factor` del
bloque, y muestra θ. La tarjeta de balance de energía suma el condensador
(arriba). Capturas (Qt offscreen, `widget.grab()`, sin estilos nuevos),
sección «Diagnóstico» de T-101:

- `docs/capturas/d3_1_ethanol_antes_claro.png` /
  `d3_1_ethanol_despues_claro.png` (y `_oscuro`): R = 6,07 de McCabe pero
  Q_cond = −0,0 y R_min «0» en el FUG; después θ = 3,657, R_min 7,36,
  Q_cond −193,6 kW y el balance de energía «cierra» con Q cond.
- `docs/capturas/d3_1_ethylene_crk_antes_claro.png` /
  `d3_1_ethylene_crk_despues_claro.png` (y `_oscuro`).

Queda igual (no es de esta tarea): el chip «N = 10.254846842253706» sin
formato de «Columna — Cargas térmicas» y la tarjeta McCabe, que calcula su
propio R con otro método.

### Pruebas

`tests/test_d3_1_underwood.py`: la raíz cae en (α_HK, α_LK) en 40 casos
aleatorios con ligeros y pesados no clave y q entre 0 y 1, y en el caso de
`ethanol` con CO₂ (α = 312); el binario con q = 1 coincide con la fórmula
cerrada (límite analítico); el ejemplo 7-2 de Wankat (benceno, tolueno,
cumeno; datos de memoria, ver abajo); un intermedio que distribuye (dos
raíces y el sistema lineal); `design_column` con etanol/agua (M 46 y 18)
usa las fracciones molares y su R_min difiere en más de 20 % del que daría
con las másicas; Fenske igual en las dos bases con H₂/etano; el latente no
cuenta a los supercríticos; y los tres ejemplos con ligero no clave tienen
R > 0, cumplen la spec de los claves y cierran por primera ley.

**Ejemplo publicado, clasificación.** Wankat, *Separation Process
Engineering*, 3.ª ed., ejemplos 7-1 y 7-2: 100 kmol/h de líquido saturado,
benceno/tolueno/cumeno 0,40/0,30/0,30, α 2,25/1,0/0,21 respecto al tolueno,
95 % de recuperación de los claves. Los datos se citan **de memoria** y la
página no está verificada; el control es que Fenske da N_min = 3,77, el
valor del ejemplo 7-1. El θ (0,2820) y el R_min (0,158) se comparan con una
bisección propia de la prueba, **no** con el valor impreso, que no se pudo
cotejar. Es una reproducción con datos publicados pendiente de verificar
contra el libro; el límite analítico binario sí es exacto.

Pruebas de antes que cambian, con su razón: `test_distillation_p1.py` A
(cota inferior de R_min 0,35 → 0,30: 0,5 en masa es 0,28 molar) y B (x_D
0,95 → 0,97 en masa: 0,95 en masa es 0,88 molar y no pasa el azeótropo de
0,89 molar; antes avisaba solo por tomar 0,95 como molar);
`test_example_locks.py` (S-1 de `hda`).

### Cómo reproducir

```bash
python - <<'EOF'
import examples_registry, flowsheet_solver, distillation_fug as fug
orig = fug.underwood
def uw(*a, **k):
    r = orig(*a, **k); print("  θ, R_min =", r); return r
fug.underwood = uw
for key in ["ethanol", "rxn_flash_col", "ethylene_crk"]:
    fs = examples_registry.load_example(key)
    r = flowsheet_solver.solve(fs)
    col = next(b for b in fs.blocks.values() if getattr(b, "column_active", False))
    print(key, r.overall_status, "R =", col._column_R, "N =", col._column_N,
          "Q_reb =", col.duty, "Q_cond =", col._Q_cond_kW)
EOF
QT_QPA_PLATFORM=offscreen python tools/capturas_d3_1.py despues claro
```
