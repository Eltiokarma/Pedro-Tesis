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
   teniendo un estado físico inconsistente. Tarea D3.2.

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
