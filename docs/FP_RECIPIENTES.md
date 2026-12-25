# Factor de presión de recipientes, torres y reactores (Forma 2 de Turton)

Tarea D6 del roadmap. Hallazgo 2 de la auditoría 3 del solver (final del
solver, reciclos y economía): el factor de presión F_P de los recipientes
nunca usaba la fórmula de recipientes de Turton.

## 1. Qué pasaba

`bare_module_cost` llamaba a `bare_module_factor` sin diámetro, así que la
Forma 2 (`_fp_vessel_pressure`) era código muerto. Recipientes, torres y
reactores caían a la Forma 1 (log-cuadrática) con los coeficientes de
**intercambiadores de tubo y coraza**, válidos de 5 a 140 barg y recortados
en esos extremos. Resultado: ningún recipiente pasaba de F_P = 1,49, también
a 200 o a 2000 bar. El V-101 de `ammonia` (18 m³ a 199 barg) llevaba
F_P = 1,49; con la fórmula de recipientes da 43,3.

## 2. La fórmula

Turton et al., *Analysis, Synthesis and Design of Chemical Processes*,
Apéndice A, ec. A.2 (factor de presión de recipientes de proceso):

    F_P,vessel = [ (P+1)·D / (2·(850 − 0,6·(P+1))) + 0,00315 ] / 0,0063

con P en barg y D en m; si da menos de 1, F_P = 1 (la pared no baja del
espesor mínimo t_min = 6,3 mm). Para vacío (P < −0,5 barg), F_P = 1,25.

**Fuente: de memoria, sin página verificada.** No tengo el libro a mano y
la red de la sesión no encontró el texto (búsqueda del 2026-12-25 sin
resultados útiles). Lo que sí se puede verificar es la estructura: es el
espesor de pared de ASME VIII-1, UG-27 (cilindro con presión interna),
t = P·D/(2·S·E − 1,2·P) + CA, dividido por t_min. Con S = 944 bar (acero al
carbono), E = 0,9 y CA = 0,00315 m (1/8 in): 2·S·E = 1699,2 ≈ 2·850 y
1,2·P = 2·0,6·P. Las constantes cierran, pero los valores de S y E también
los cito de memoria. El código del repo ya tenía la misma fórmula y una
prueba con el caso de 10 barg y D = 2 m (`tests/test_equipos_referencia.py`).

Reproducción a mano con D = 2 m (prueba `tests/test_fp_recipientes.py`):

| P (barg) | (P+1)·D / (2·(850 − 0,6·(P+1))) | F_P |
|---:|---:|---:|
| 10 | 22 / 1686,8 = 0,013042 | (0,013042 + 0,00315)/0,0063 = **2,570** |
| 50 | 102 / 1638,8 = 0,062241 | (0,062241 + 0,00315)/0,0063 = **10,380** |
| 200 | 402 / 1458,8 = 0,275569 | (0,275569 + 0,00315)/0,0063 = **44,241** |

### Rango

UG-27 es la fórmula de pared delgada y vale hasta P ≤ 0,385·S·E (de
memoria). Con S·E = 850 bar eso son 327 bar absolutos de diseño, es decir
P ≈ 326 barg. Por encima, el código evalúa la Forma 2 en ese límite y marca
`FP_fuera_rango` (el costo queda subestimado). El único caso en los
ejemplos es el autoclave R-101 de `ldpe`, a 1999 barg. Antes caía al mismo
recorte silencioso de 1,49. El aviso sale en la ficha técnica, en la tabla
de la ficha exportada y en `capex.compute_fci(...)["fp_fuera_rango_blocks"]`
(que `simulate_engine` copia a su salida).

## 3. De dónde sale el diámetro

Los ejemplos declaran el volumen S [m³]. El diámetro no se guarda en
ninguna parte: `auto_size_blocks` solo corre desde el botón de la interfaz,
y `size_tower` calcula un D por Souders-Brown pero no lo guarda. Además,
`Tower (column shell)` es de categoría `Vessels`, así que el autosizer le
aplica `size_vessel` y no `size_tower`. Por eso el diámetro se saca del
volumen (`equipment_costs.vessel_diameter_m`):

- **Torre** (`Tower (column shell)`): D = √(4V/(πH)), con H la misma altura
  que usa `size_tower`. Para dejar una sola fuente, la altura se sacó a
  `equipment_sizing.tower_height_m(block)`: H = N/η·espaciado + cabezal (o
  N·HETP + cabezal si es empacada), con N del FUG (`_column_N`), el N
  declarado o 10, y los defaults de `econ_defaults.COLUMN_DEFAULTS`
  (0,6 m, η = 0,7, cabezal de 3 m). Sin más datos, H = 11,6 m.
- **Recipientes y reactores**: D = (4V/(π·L/D))^(1/3) con **L/D = 3**.
  *Supuesto*: es el óptimo de las heurísticas de tambores de Turton, cap. 11
  (L/D óptimo 3, rango 2,5–5), citado de memoria y sin página.
- Si se conoce el diámetro, `bare_module_cost(..., D_m=...)` lo usa
  (`D_origen = "declarado"`). Hoy ningún bloque lo declara.

La ficha técnica del inspector muestra ahora el F_P, el D y su origen
(fila «FP presión»).

## 4. Qué cambió en el código

- `equipment_costs.py`: `_fp_vessel_detail` (Forma 2 con marca de rango y
  vacío con la presión manométrica real), `vessel_diameter_m`, y
  `bare_module_cost(..., D_m=None, block=None)`, que para Vessels, Towers y
  Reactors siempre pasa un diámetro. El resultado lleva `D_m`, `D_origen` y
  `FP_fuera_rango`. La Forma 1 con coeficientes de intercambiador queda solo
  para un recipiente sin volumen en m³ (hoy ninguno).
- `equipment_sizing.py`: `tower_height_m`, que ahora usa `size_tower`
  (sin cambio numérico).
- `capex.py`, `flowsheet_export.py`, `datasheet.py`, `block_inspector.py`:
  pasan el bloque para que la torre use su N.
- `datasheet.py`, `datasheet_export.py`, `block_inspector.py`: muestran D y
  el aviso de fuera de rango.

## 5. Efecto en los ejemplos

Barrido con `export_examples.py` sobre los 66 ejemplos. Solo cambia la
clave `ISBL` de 29 goldens; **ningún estado cambia** (los mismos `ok` y
`warning`), ni masa, energía, duties ni hashes de corrientes, porque el
costo no entra al solver. Cinco de los 29 (`decanter`, `lazo_vapor_lacteo`,
`sidedraw`, `sugar`, `sulfuric`) se mueven menos de 1 USD: antes la Forma 1
recortaba P a 5 barg y daba F_P = 1,0003; ahora da 1.

La última columna muestra el ISBL si los reactores siguieran con la
Forma 1: así se aísla el efecto de los reactores (ver §6).

| Ejemplo | Estado | ISBL antes (USD) | ISBL después (USD) | Cambio | Sin tocar reactores |
|---|---|---:|---:|---:|---:|
| `acetic` | ok | 2 926 338 | 6 570 053 | +124,5 % | +44,6 % |
| `air_sep` | ok | 2 269 554 | 2 453 908 | +8,1 % | +8,1 % |
| `ammonia` | ok | 7 381 938 | 34 060 416 | +361,4 % | +87,9 % |
| `chloralkali_hcl` | ok | 6 692 230 | 7 098 310 | +6,1 % | +6,1 % |
| `ethane_pfr` | ok | 6 219 934 | 6 715 688 | +8,0 % | +7,7 % |
| `ethylene_crk` | ok | 6 481 021 | 8 629 846 | +33,2 % | +33,2 % |
| `feed_effluent` | ok | 3 313 586 | 3 369 797 | +1,7 % | 0,0 % |
| `gas_sweet` | ok | 13 497 458 | 27 655 013 | +104,9 % | +104,9 % |
| `haber_rec` | warning | 13 483 210 | 123 707 357 | +817,5 % | +202,8 % |
| `hda` | ok | 9 704 815 | 12 706 093 | +30,9 % | +27,0 % |
| `hda_full` | ok | 28 833 102 | 33 299 407 | +15,5 % | +6,7 % |
| `hen` | ok | 3 406 232 | 3 467 377 | +1,8 % | 0,0 % |
| `hno3` | ok | 10 637 955 | 12 072 388 | +13,5 % | +10,9 % |
| `hydraulic` | ok | 581 835 | 653 266 | +12,3 % | +12,3 % |
| `industrial` | ok | 244 101 850 | 259 315 406 | +6,2 % | +4,2 % |
| `ldpe` | ok | 4 361 120 | 40 733 010 | +834,0 % | +739,7 % |
| `methanol` | ok | 5 206 942 | 11 275 327 | +116,5 % | +36,3 % |
| `nested_recycle` | ok | 3 762 378 | 3 793 986 | +0,8 % | +0,8 % |
| `parallel` | ok | 1 398 424 | 1 515 484 | +8,4 % | 0,0 % |
| `pfr` | ok | 174 463 | 220 298 | +26,3 % | 0,0 % |
| `quimpac` | ok | 48 298 170 | 48 348 927 | +0,1 % | +0,1 % |
| `smr_eq` | ok | 9 564 628 | 18 432 880 | +92,7 % | +84,2 % |
| `talara` | warning | 50 934 366 | 103 382 631 | +103,0 % | +93,4 % |
| `urea` | ok | 6 311 900 | 11 291 654 | +78,9 % | +7,8 % |

### Los 40 equipos sobre 10 barg (13 ejemplos)

CBM a USD de 2024, con el material que detecta el programa.

| Ejemplo | Equipo | Tipo | P (barg) | V (m³) | D (m) | FP antes | FP después | CBM antes (M USD) | CBM después (M USD) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| `acetic` | R-101 | Reactor — jacketed agitated | 34 | 35 | 2,46 | 1,14 | 8,73 | 0,733 | 3,072 |
| `acetic` | V-101 | Vessel — vertical | 34 | 25 | 2,20 | 1,14 | 7,86 | 0,188 | 0,718 |
| `acetic` | T-101 | Tower (column shell) | 34 | 45 | 2,05 | 1,14 | 7,36 | 0,297 | 1,071 |
| `ammonia` | R-101 | Reactor — jacketed non-agit. | 199 | 50 | 2,77 | 1,49 | 60,69 | 0,677 | 20,866 |
| `ammonia` | V-101 | Vessel — vertical | 199 | 18 | 1,97 | 1,49 | 43,32 | 0,308 | 6,799 |
| `ethylene_crk` | T-101 | Tower (column shell) | 11 | 35 | 1,46 | 1,02 | 2,15 | 0,231 | 0,345 |
| `ethylene_crk` | TK-102 | Vessel — vertical | 11 | 200 | 4,39 | 1,02 | 5,46 | 1,036 | 3,070 |
| `gas_sweet` | T-101 | Tower (column shell) | 49 | 200 | 4,69 | 1,21 | 23,20 | 1,121 | 11,201 |
| `gas_sweet` | TK-102 | Vessel — vertical | 49 | 100 | 3,49 | 1,21 | 17,38 | 0,596 | 4,540 |
| `haber_rec` | R-101 | Reactor — jacketed agitated | 199 | 80 | 3,24 | 1,49 | 70,90 | 2,372 | 85,249 |
| `haber_rec` | V-101 | Vessel — vertical | 199 | 50 | 2,77 | 1,49 | 60,69 | 0,674 | 20,761 |
| `haber_rec` | V-102 | Vessel — vertical | 199 | 20 | 2,04 | 1,49 | 44,85 | 0,333 | 7,593 |
| `hda` | R-101 | Reactor — jacketed non-agit. | 24 | 25 | 2,20 | 1,09 | 5,72 | 0,194 | 0,578 |
| `hda` | V-101 | Vessel — vertical | 24 | 20 | 2,04 | 1,09 | 5,34 | 0,156 | 0,441 |
| `hda` | T-101 | Tower (column shell) | 24 | 45 | 1,79 | 1,09 | 4,76 | 0,290 | 0,747 |
| `hda` | TK-102 | Vessel — vertical | 24 | 100 | 3,49 | 1,09 | 8,78 | 0,568 | 2,444 |
| `hda_full` | R-101 | Reactor — jacketed non-agit. | 29 | 120 | 3,71 | 1,12 | 11,10 | 0,600 | 3,145 |
| `hda_full` | V-101 | Vessel — vertical | 27 | 50 | 2,77 | 1,11 | 7,88 | 0,318 | 1,237 |
| `hda_full` | TK-102 | Vessel — vertical | 29 | 50 | 2,77 | 1,12 | 8,42 | 0,320 | 1,310 |
| `industrial` | V-203 | Vessel — vertical | 78 | 25 | 2,20 | 1,31 | 17,66 | 0,357 | 3,585 |
| `industrial` | R-101 | Reactor — jacketed non-agit. | 79 | 35 | 2,46 | 1,32 | 19,96 | 0,479 | 5,404 |
| `industrial` | V-201 | Vessel — vertical | 78 | 50 | 2,77 | 1,31 | 22,12 | 0,613 | 7,674 |
| `ldpe` | R-101 | Reactor — autoclave | 1999 | 5 | 1,29 | 1,49 | 51,56 (fuera de rango) | 0,224 | 4,337 |
| `ldpe` | V-101 | Vessel — vertical | 199 | 15 | 1,85 | 1,49 | 40,80 | 0,149 | 2,292 |
| `ldpe` | TK-103 | Vessel — vertical | 199 | 150 | 3,99 | 1,49 | 87,32 | 0,957 | 31,073 |
| `methanol` | R-101 | Reactor — jacketed non-agit. | 79 | 30 | 2,34 | 1,32 | 18,98 | 0,429 | 4,608 |
| `methanol` | V-101 | Vessel — vertical | 79 | 15 | 1,85 | 1,32 | 15,17 | 0,247 | 2,136 |
| `smr_eq` | R-101 | Reactor — jacketed non-agit. | 24 | 50 | 2,77 | 1,09 | 7,08 | 0,318 | 1,134 |
| `smr_eq` | V-101 | Vessel — vertical | 24 | 25 | 2,20 | 1,09 | 5,72 | 0,184 | 0,549 |
| `smr_eq` | TK-103 | Vessel — vertical | 24 | 300 | 5,03 | 1,09 | 12,45 | 1,578 | 9,265 |
| `talara` | R-HTN | Reactor — autoclave | 49 | 12 | 1,72 | 1,21 | 8,82 | 0,294 | 1,612 |
| `talara` | R-HTD | Reactor — autoclave | 79 | 14 | 1,81 | 1,32 | 14,84 | 0,306 | 2,589 |
| `talara` | R-HTF | Reactor — autoclave | 39 | 10 | 1,62 | 1,17 | 6,72 | 0,171 | 0,568 |
| `talara` | R-SMR | Reactor — autoclave | 19 | 14 | 1,81 | 1,07 | 3,93 | 0,156 | 0,349 |
| `talara` | TK-214 | Vessel — vertical | 84 | 200 | 4,39 | 1,33 | 37,60 | 2,095 | 43,661 |
| `talara` | R-WGS | Reactor — autoclave | 19 | 15 | 1,85 | 1,07 | 4,01 | 0,154 | 0,351 |
| `talara` | V-SYNGAS-AGUA | Vessel — vertical | 19 | 177 | 4,22 | 1,07 | 8,49 | 0,944 | 3,984 |
| `talara` | PSA-H2 | Vessel — vertical | 19 | 103 | 3,52 | 1,07 | 7,16 | 0,574 | 2,093 |
| `urea` | R-101 | Reactor — autoclave | 149 | 12 | 1,72 | 1,49 | 27,45 | 0,344 | 4,833 |
| `urea` | V-101 | Vessel — vertical | 19 | 18 | 1,97 | 1,07 | 4,23 | 0,242 | 0,733 |


Equipos bajo 10 barg también cambian si son grandes: la Forma 2 da F_P > 1
desde que la pared pasa de 6,3 mm. Por ejemplo, los tanques de 100–200 m³
de `talara` a 1,5 barg pasan de 1,00 a 1,31–1,52.

### Por qué los números son tan grandes

Para el V-101 de `ammonia` la fórmula da una pared de
t = 0,0063·43,3 = 0,27 m en un recipiente de 1,97 m. Un recipiente de
amoníaco a 200 bar tiene paredes de ese orden, así que el costo
proporcional al peso de pared es coherente. La mayor fuente de
incertidumbre es D. Si L/D fuera 5 en vez de 3, D bajaría un 16 % y F_P
casi lo mismo. Si el recipiente fuera más esbelto todavía, como un reactor
tubular, F_P bajaría mucho más.

## 6. Supuestos y preguntas abiertas

- **Reactores.** La tarea pidió aplicar la Forma 2 a recipientes, torres y
  reactores, y el código ya ponía a los reactores en esa rama. Pero no
  verifiqué si Turton les da F_P de recipiente o un F_BM fijo (recuerdo,
  sin poder confirmarlo, un F_BM tabulado para reactores en el
  Apéndice A). Los reactores explican la mayor parte del cambio en
  `ammonia`, `haber_rec`, `methanol`, `acetic` y `urea` (columna «Sin
  tocar reactores»). *Requiere: Karma* (sección 8).
- **Reactor tubular.** `Reactor — PFR (tubular)` también usa L/D = 3, que
  no representa un haz de tubos. Solo `pfr` (5 barg, +26 %) lo usa con F_P > 1.
- **L/D = 3** para recipientes y reactores sin diámetro (supuesto, Turton
  cap. 11 de memoria).
- **LDPE a 2000 bar**: queda fuera del rango de la Forma 2, con F_P
  evaluado en ≈ 326 barg y marcado. Un autoclave de LDPE es un equipo
  forjado especial. ¿Se costea con otra correlación? *Requiere: Karma.*
- **Fuera del alcance** (vistos al pasar, sin tocar): Turton da B1/B2
  distintos para recipientes horizontales (1,49/1,52) y verticales
  (2,25/1,82), de memoria; el código usa los de verticales para todos. El
  pie del inspector (CAPEX del bloque) costea con la P declarada del
  bloque y sin material, y la ficha con material. En V-101 de `ammonia` da
  1,38 M frente a 3,38 M USD (SS304). Esta diferencia ya existía y no la
  introduce este cambio.

## 7. Capturas

Ficha técnica del V-101 de `ammonia`, antes y después
(`tools/capturas_fp.py`):

- `docs/capturas/fp_ficha_v101_antes_claro.png`,
  `fp_ficha_v101_despues_claro.png`
- `docs/capturas/fp_ficha_v101_antes_oscuro.png`,
  `fp_ficha_v101_despues_oscuro.png`

Antes: CBM 153 371 USD, F_BM 9,04 y sin F_P a la vista. Después: CBM
3 382 674 USD, F_BM 199,4 y la fila «FP presión 43,321 · D 1,97 m · V con
L/D = 3 (supuesto)». Los dos valores son en USD de 2001, la base de la
ficha.
