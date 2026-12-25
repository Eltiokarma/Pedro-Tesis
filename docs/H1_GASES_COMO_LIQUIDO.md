# H1 — Gases permanentes calculados como líquido

**Fecha:** 2026-12-25 · **Tarea:** D10 del `docs/ROADMAP.md` (hallazgo H1 y B2
de la auditoría de errores silenciosos de `flowsheet_solver.py`, líneas
1–2300) · **Base:** `main` en `eda2553`.
Código en `stream_enthalpy.py` (sección «Fase vacía y especies
supercríticas», `_liquid_enthalpy` y `species_qualities`),
`flowsheet_solver._boiling_point_K` (B2) y el aviso `[W-FASE-VACIA]` de
`flowsheet_solver._compute_awareness_warnings`. El inspector de corrientes
usa la misma fase inferida (`stream_inspector.py`, sección «Propiedades»).
Pruebas en `tests/test_h1_gases_como_liquido.py`; capturas con
`tools/capturas_gases_liquido.py`.

No se tocó el flash. La ley de Henry para los gases disueltos la agrega
otro trabajo en paralelo (rama `claude/zealous-johnson-qqt4r9-henry-gases`);
la convención de entalpía de abajo es la que corresponde a su estado de
referencia.

## 1. El problema

`stream_enthalpy.py` tenía tres atajos que juntos calculaban los gases
permanentes como líquido:

1. `phase=''` (corriente sin rotular) se evaluaba como líquido, sin aviso.
2. `_liquid_enthalpy` integraba el Cp **líquido** desde Tb hasta T aunque T
   estuviera muy por encima de Tc. Fuera del rango del polinomio caía a
   otra fuente de Cp y h quedaba discontinua.
3. En una bifásica, la misma calidad másica valía para todas las especies:
   el H₂ y el CH₄ quedaban en (1 − β) «líquido».

Sobre la Tc no existe líquido, y un líquido no puede tener más entalpía que
su vapor a la misma T (h_g − h_l = λ ≥ 0). Medido con
`specific_enthalpy_kJ_kg` (kJ/kg, cero en el líquido a 25 °C o en el gas a
25 °C para los gases permanentes):

| especie | T | h «líquido» antes | h «líquido» ahora | h gas ideal |
|---|---|---|---|---|
| metano | 45 °C | **+2672,8** | 45,0 | 45,0 |
| H₂ | 45 °C | −1368 | 286,8 | 286,8 |
| N₂ | 0 °C | 2505 | −25,9 | −25,9 |
| N₂ | 25 °C | **4542,5** | 0,0 | 0,0 |
| N₂ | 30 °C | **38,5** | 5,2 | 5,2 |

En `hda_full` (estado `ok`) la salida del WHB, `S-5-hot` (200 °C, 28,5 bar,
41 % CH₄ y 4 % H₂ en masa), no tenía fase: el WHB E-102 cedía 71,8 kW y el
tambor V-101, que solo separa a 45 °C, «enfriaba» 5241,8 kW.

## 2. Qué cambia

### 2.1 Fase vacía: se infiere, nunca líquido mudo

`resolved_vapor_fraction` ya no toma `''` como líquido. Llama a
`empty_phase_resolution(s)`, que usa, en este orden:

1. Si todas las especies están sobre su Tc: vapor (origen `supercritica`).
2. `flowsheet_solver._infer_phase_from_TP` a la T y P de la corriente: la
   misma función del solver (NRTL + Antoine; EOS para un compuesto puro sin
   Antoine). Origen `inferida`.
3. Si NRTL no resuelve una mezcla, el flash φ-φ de Peng-Robinson
   (`eos.flash_TP_eos`), que es el respaldo que ya usaba la función para un
   compuesto puro. Origen `inferida_eos`.
4. Si nada resuelve (sin presión, o con especies sin Antoine ni constantes
   críticas: sales, azúcares, sólidos, pseudocomponentes de petróleo):
   líquido, origen `sin_inferir`, y el solver avisa
   `[W-FASE-VACIA] <corriente>: … Declare la fase.` por el canal de
   conciencia física (no cambia el estado).

El resultado se guarda en una caché por (composición, T, P). La corriente
conserva `phase=''`: la fase inferida solo decide cómo se calcula su
entalpía (y, en el inspector, ρ, μ y h).

### 2.2 Especie sobre su Tc en un líquido: gas disuelto

En `_liquid_enthalpy`, una especie con T ≥ Tc vale como **gas ideal a T**:

    h_i = salto de referencia del gas + ∫Cp_gi dT   (T ≥ Tc_i)

**Por qué.** Es el estado de referencia de la ley de Henry: el soluto a
dilución infinita se refiere a su gas ideal a la misma T, y la entalpía
parcial molar del soluto disuelto es h_i^gi(T) + ΔH_sol,i. Aquí se desprecia
ΔH_sol. Así, cuando el flash con Henry pase una fracción del H₂ o del CH₄ al
líquido, esa fracción lleva la entalpía de su gas y no la de un líquido que
no existe. La fase vapor sigue llevando la residual de Peng-Robinson (D1);
lo disuelto no la lleva (la residual es de la fase gas).

**Lo que se desprecia** (valores de memoria, sin página verificada; marcados
«supuesto»): ΔH_sol de H₂, N₂ y CH₄ en hidrocarburos es del orden de unos
pocos kJ/mol; la del CO₂ en agua, cerca de −20 kJ/mol (pendiente de
d ln k_H/d(1/T) ≈ 2400 K en la compilación de Sander); la absorción química
del CO₂ en aminas, del orden de −80 kJ/mol. Este último caso (`gas_sweet`)
queda fuera del modelo de entalpía física, como antes.

El Cp de `_resolve_cp` sigue la misma regla (Cp de gas para la especie
supercrítica «líquida»).

### 2.3 Banda de empalme bajo la Tc

El modelo de Cp líquido no lleva el calor latente a cero en el punto crítico,
así que pasar de «líquido» a «gas» en Tc introduce un salto. Para que h(T)
sea continua, entre T₁ = 0,98·Tc (en K) y Tc la h del líquido pasa
linealmente del modelo de Cp líquido al gas ideal
(`CRITICAL_BLEND_TR = 0.98`, **supuesto**: banda angosta para no tocar
líquidos reales). Ancho de la banda y subida de h en ella:

| especie | Tc (°C) | T₁ (°C) | h(T₁) → h(Tc) (kJ/kg) |
|---|---|---|---|
| agua | 373,9 | 361,0 | 1621,3 → 3123,8 |
| metanol | 239,4 | 229,2 | 728,5 → 1543,5 |
| amoníaco | 132,4 | 124,3 | 465,3 → 1757,3 |
| benceno | 289,0 | 277,8 | 567,0 → 842,4 |
| CO₂ | 31,0 | 24,9 | −0,4 → 219,9 |

En la banda dh/dT es alto, como el Cp real cerca del punto crítico, pero no
sale de una ecuación de estado. Ningún ejemplo tiene una corriente de
proceso real dentro de la banda; caen en ella dos artefactos de fase fija
(§4).

### 2.4 Bifásicas: los no condensables, enteros al vapor

`species_qualities(s)` da la calidad por especie con que se evalúa la
corriente:

- con `component_vapor_fractions` explícito (lo que el flash con Henry
  podrá llenar), esa asignación; lo que quede disuelto de una especie
  supercrítica vale como gas (§2.2);
- sin asignación, en una bifásica con calidad global β y fracción másica
  w_nc de especies sobre su Tc: las supercríticas van enteras al vapor y
  las condensables se quedan con el resto,
  β_c = max(0, (β − w_nc)/(1 − w_nc)). Si β ≥ w_nc la masa de vapor se
  conserva; si β < w_nc (como `S-5` de `hda_full`: β = 0,088 con
  w_nc = 0,448) la calidad declarada por el flash es inconsistente y las
  condensables quedan todas líquidas;
- en líquido y en vapor, calidad uniforme (0 o 1).

La misma asignación alimenta la composición del vapor de la residual de
Peng-Robinson (`_vapor_moles`).

### 2.5 B2: T_sat del agua pura por IF97

`_boiling_point_K('water', P)` usa `steam_tables.saturation_temperature_K`
(IAPWS-IF97 región 4, 611 Pa a 16,5 MPa). Antes el rango de Antoine del agua
terminaba en 100,0 °C y a 1 atm la frontera caía a Peng-Robinson: +1,34 K
a 1,013 bar, +0,45 K a 5 bar y −0,77 K a 40 bar (medido en la auditoría).
Ahora a 1,01325 bar da 373,124 K. Sobre 16,5 MPa sigue el camino anterior
(la región 3 no está implementada). Este cambio no movió ningún golden.

## 3. Medición: qué se mueve

Barrido de los 66 ejemplos antes (`main` en `eda2553`) y después, con
`export_examples.golden` más los duties por bloque y la T y fase de cada
corriente. **Ningún ejemplo cambia de estado.** Corrientes con `phase=''` y
caudal: 27 en 16 ejemplos. De ellas, 13 se infieren con NRTL, 2 con
Peng-Robinson (`ammonia` S-4 y `sulfuric` S-cool-hot, las dos vapor), 3 son
todo supercríticas (vapor) y 9, de 5 ejemplos, no se pueden inferir y ahora
avisan (§3.3).

### 3.1 WHB y vapor exportado (no son claves del golden)

La suma de duties de un flowsheet solo depende de las corrientes de
frontera, así que repartir mal el calor entre el WHB, su enfriador de
recorte y el tambor no movía `sum_duty`: el golden de `hda_full` **no
cambia** aunque su WHB pase de −71,8 a −5448,5 kW. El vapor generado
(t/a, servicio que elige `compute_utilities_from_duties`):

| ejemplo | bloque | duty antes → ahora (kW) | vapor antes → ahora | causa |
|---|---|---|---|---|
| `hda_full` | E-102 (WHB) | −71,8 → **−5448,5** | MP 961 → **72 959** (×76) | `S-5-hot` sin fase, inferida vapor |
| `hda_full` | E-102T (recorte) | −3376,4 → −3408,9 | — | |
| `hda_full` | V-101 (tambor) | −5241,8 → +98,4 | — | CH₄ y H₂ de `S-5` al vapor |
| `ethane_pfr` | E-102 | −10,3 → −19,5 | MP 137 → 261 | salida sin fase, supercrítica |
| `ethylene_crk` | E-102 | −62,7 → −71,9 | MP 839 → 963 | ídem |
| `haber_rec` | E-102 | −5,7 → −1,9 | MP 76 → 25 | ídem, a 200 bar con residual |
| `methanol` | E-102 | −291,9 → −134,7 | MP 3908 → 1803 | `S-4-hot` inferida bifásica (§4) |
| `smr_eq` | E-101 | −298,7 → −239,2 | MP 4000 → 3203 | `S-syngas-cool-hot` inferida vapor |
| `sulfuric` | E-101 | −15,0 → −18,3 | MP 201 → 245 | `S-cool-hot` vapor por Peng-Robinson |
| `talara` | E-HTF | −566,8 → −776,8 | MP 7590 → 10 402 | H₂ en la carga del hidrotratador |

En `hda_full` el valor coincide con la reproducción de la auditoría
(−5448,5 kW; 84 897 t/a si se cobra como vapor HP).

### 3.2 Goldens movidos (10 de 66)

Regenerados con `python export_examples.py`; solo cambian estas claves:

| ejemplo | estado | claves (antes → ahora) | por qué |
|---|---|---|---|
| `ammonia` | ok → ok | sum_duty 375,3 → 443,1 | `S-4` (30 °C, 200 bar, N₂/H₂/NH₃) sin fase: Peng-Robinson la da vapor; antes N₂ y H₂ «líquidos». E-102 −635,7 → −512,2 kW |
| `ethanol` | warning → warning | sum_duty 21,8 → 25,3 | CO₂ disuelto en el mosto a 32 °C (> Tc = 31 °C) como gas; R-101 −14,2 → −11,1 kW |
| `ethylene_crk` | ok → ok | sum_duty 83,4 → 83,3 | WHB (§3.1) y su recorte |
| `gas_sweet` | ok → ok | Σ\|T\| 1246,4 → 1249,8 (hash T) | CO₂ (y CH₄) de la amina como gas disuelto y al vapor en las bifásicas: V-101 −68,6 → 0,2 kW y V-102 −1625,4 → −443,5 kW (tambores a T constante, deben tender a 0); `S-lean-warm` 88,4 → 91,8 °C |
| `hda` | ok → ok | sum_duty 69,1 → 69,3 | V-101 −96,4 → +16,0 kW (CH₄/H₂ al vapor); E-102 −527,6 → −639,8 kW |
| `industrial` | ok → ok | sum_duty −3811,3 → −3811,4; Σ\|ṁ\| y hash ṁ | E-304 −2508,4 → −2685,2 kW: el lazo de agua de enfriamiento crece de 3 788 374 a 4 055 316 t/a (4 corrientes) |
| `methanol` | ok → ok | sum_duty −506,0 → −475,1 | WHB (§3.1); V-101 13,6 → 15,8 kW |
| `nested_recycle` | ok → ok | Σ\|T\| 1203,3 → 1094,4 (hash T) | `S-mix`/`S-rxout` 289,3 → 234,8 °C: artefacto de fase fija (§4) |
| `sidedraw` | ok → ok | Σ\|T\| 1115,8 → 1079,4 (hash T) | Torre como splitter (hallazgo H2): S-top 366,0 → 302,0, S-side 338,2 → 366,2, S-bot 361,5 → 361,1 °C |
| `talara` | warning → warning | sum_duty 6218,9 → 6584,0; ISBL 50 934 366 → 50 936 121; Σ\|T\| (hash T) | H₂ de los hidrotratadores como gas: F-HTN 2014 → 2328 kW, F-RCA 1829 → 1466 kW, E-HTF (§3.1) |

Otros ejemplos cambian duties por bloque sin mover ninguna clave del golden
(la suma no cambia y las T son fijas): `acetic`, `cement`,
`chloralkali_hcl`, `haber_rec`, `ldpe`, `quimpac`, `rxn_flash_col`,
`smr_eq`, `sulfuric`, `urea`. Los de signo o magnitud notable: `ldpe` R-101
+32,6 → −19,7 kW (el reactor de polimerización pasa de pedir vapor HP a
pedir agua de enfriamiento: el etileno, Tc 9,2 °C, ya no es «líquido»);
`urea` R-101 55,0 → 22,6 kW (NH₃ y CO₂ sobre su Tc en el fundido).

### 3.3 Avisos nuevos `[W-FASE-VACIA]` (sin cambio de estado)

| ejemplo | corriente | composición |
|---|---|---|
| `cdu` | S-diesel-hot, S-residuo-hot | pseudocomponentes sin Tc/Pc/ω |
| `cement` | S-lime-cooling | caliza y cal viva (sólidos) |
| `ethanol` | S-1, S-3, S-4 | glucosa (sin Antoine ni Tc) |
| `quimpac` | S-cell-pumped | NaCl en agua |
| `rxn_flash_col` | S-fermentado, S-cooled | glucosa |

En todas el cálculo sigue como líquido (las especies sobre su Tc, como gas
disuelto). Rotular la fase en los JSON es un cambio de datos de ejemplo
(pregunta en la §8 del roadmap).

### 3.4 Otros avisos que cambian (canal de conciencia física, sin cambio de estado)

| ejemplo | aviso | por qué |
|---|---|---|
| `talara` | nuevo `[W-DUTY-S] F-HTN` | el horno del hidrotratador de nafta pide 2327,9 kW con S = 2000 kW declarado (antes 2014,2 kW, dentro del 2 % de tolerancia). Es honesto: el H₂ de la carga ya no es «líquido». Redimensionar el ejemplo es de Karma (D10.3). `tests/test_solver_awareness.py::test_duty_s_talara_fhtn` ahora exige el aviso en F-HTN y prueba el detector con F-HTF |
| `talara` | nuevo `[W-ENERGY-BLOCK] P-101` | la bomba de crudo declara 18 kW y su salida queda a la misma T (ΔH = 0, problema anterior: T por defecto, hallazgo H3). Antes lo tapaba la escala: el crudo «valía» 358,2 kW a 25 °C por sus ligeros (Tc < 25 °C) calculados como líquido; ahora vale 0 |
| `gas_sweet` | nuevo `[W-T-OVERRIDE] S-lean-warm` | la T calculada pasa de 88,4 a 91,8 °C (declarada 80 °C) |
| `ethanol` | nuevo `[W-EOS-RESIDUAL] S-EtOH` | la corriente sin fase se infiere bifásica (β = 0,458) y la glucosa, sin Tc, queda en la parte vapor con la calidad de las condensables |
| `cement` | se va `[W-EOS-RESIDUAL] S-calciner-out` | en la bifásica el CO₂ (sobre su Tc) va entero al vapor y la caliza queda en el sólido: ya no hay especie sin constantes en el vapor |

## 4. Limitaciones

- **`methanol` S-4-hot.** NRTL pone el rocío de la mezcla (60 % metanol,
  CO, H₂ a 80 bar) en 208,8 °C y la infiere bifásica a 200 °C (β = 0,79);
  Peng-Robinson la da vapor. Con vapor el WHB daría −65,7 kW (879 t/a). Se
  usa la función del solver, como pide la tarea; el NRTL con gases
  supercríticos es justo lo que corrige el trabajo de Henry.
- **Calidades inconsistentes del flash.** `S-5` de `hda_full` declara
  β = 0,088 con 44,8 % en masa de CH₄ + H₂: con la regla de §2.4 la masa de
  vapor evaluada (0,448) no coincide con la `vapor_fraction` mostrada. Se
  corrige en el flash, no aquí.
- **Artefactos de fase fija que caen en la banda.** `nested_recycle`
  (mezclador con salida rotulada líquido que recibe vapor) y `sidedraw`
  (hallazgo H2) invierten T(h) con fase fija y aterrizan dentro de la
  banda de empalme del metanol y del agua. Sus T eran y siguen siendo
  irreales; ahora al menos no extrapolan un líquido sobre Tc.
- **Líquido criogénico.** El modelo de Cp del metano líquido no es
  monótono cerca de su Tc (h_l a −91 °C = 381,5 kJ/kg, mayor que el gas en
  Tc): la banda no lo arregla. No hay corrientes de metano líquido en los
  ejemplos.
- **Paso disuelto ↔ vapor.** Una especie que pasa del vapor al líquido
  pierde su residual de Peng-Robinson (pequeña a presiones moderadas).
- **Fase en la ficha.** La pestaña Termodinámica del inspector sigue
  marcando «Líquido» en una corriente sin fase (es el valor por omisión del
  selector, que edita la corriente); no se tocó.
- **Inversión T(h) sin fase.** Para una corriente sin fase la fase se
  infiere a cada T de prueba, así que `temperature_for_enthalpy` resuelve
  algo parecido a un flash T-h (con el salto de un compuesto puro en
  Tb ± 0,5 K que ya tenía `_infer_phase_from_TP`). Las corrientes rotuladas
  siguen con fase fija.
- **Costo.** La inferencia llama a NRTL; se guarda en caché y el barrido de
  los 66 ejemplos no cambió de forma apreciable (máquina compartida).

## 5. Verificación

`tests/test_h1_gases_como_liquido.py` (38 pruebas): h de CH₄, N₂ y H₂
«líquidos» igual al gas ideal de −30 a 200 °C; gas disuelto sin residual y
vapor con residual; `phase=''` a 200 °C y 28 bar con H₂/CH₄ → vapor e igual
h que la corriente rotulada vapor; la fase vacía coincide con
`_infer_phase_from_TP`; h(T) continua en pasos de 1 K para los gases
permanentes y continua y creciente en la Tc de agua, metanol, CO₂,
amoníaco y benceno; regla de bifásicas; asignación explícita respetada;
T_sat del agua igual a IF97; `[W-FASE-VACIA]` solo si no se infiere; WHB de
`hda_full` en −5448,5 kW.

## 6. Capturas

Inspector de `S-5-hot` (`hda_full`), sección Propiedades: ρ 662,9 → 14,0
kg/m³ y h 1578,4 → 637,1 kJ/kg (la del solver: 3638,8 kW / 5,7119 kg/s).

- `docs/capturas/gases_liquido_corriente_{antes,despues}_{claro,oscuro}.png`
- `docs/capturas/gases_liquido_informe_{antes,despues}_{claro,oscuro}.png`
  (informe de `cdu` con los avisos `[W-FASE-VACIA]`)
