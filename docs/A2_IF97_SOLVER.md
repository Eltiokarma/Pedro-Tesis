# IF97 conectado al solver para el vapor de agua pura (tarea A2)

Estado al 2026-12-15. Parte de `steam_tables.py` (A1, verificado 44/44
contra IAPWS R7-97(2012); ver `docs/TABLAS_VAPOR_IF97.md`). Código en
`stream_enthalpy.py` (sección «IAPWS-IF97 para el vapor de agua pura»),
`steam_expander.py` y `compressor_thermo.py`; pruebas en
`tests/test_water_if97.py`.

## Qué es «corriente de agua pura»

`stream_enthalpy.pure_water_fraction(composition, main_component)`: la
suma de fracciones másicas (normalizadas) de especies que no son agua es
**≤ 1 ppm** (`PURE_WATER_TOLERANCE = 1e-6`). Agua es lo que
`thermo_db.get(nombre)` resuelve como `water` (`"water"`, `"Water"`). Una
composición vacía decide por `main_component`. Las trazas dentro de la
tolerancia se evalúan con el modelo anterior y se ponderan por su
fracción; por encima de 1 ppm la corriente es una mezcla y no cambia nada.

## Qué cambia y qué no

| Estado de la corriente de agua pura | Modelo |
|---|---|
| Líquido | **Sin cambio**: Cp integrado desde 25 °C. A1 midió ≤ 0,18 % de desvío en Δh sensible a presión constante hasta 250 °C. Así no se mueve ninguna corriente líquida, ni el agua de enfriamiento ni el BFW. |
| Vapor | IF97 a la presión de la corriente: `h = h_IF97(p_ef, T) − H_REF`. |
| Dos fases (título β) | `(1 − β)·h_líquido,modelo(T) + β·h_vapor,IF97` |
| Con ΔH_vap manual (`delta_h_vap_override > 0`), sin presión, o fuera del dominio implementado de IF97 (región 3, T < 0 °C, T > 800 °C, p ≤ 0) | Modelo anterior (gas ideal + desfase por ΔH_f). |
| Mezclas (> 1 ppm de otra especie), incluido el aire húmedo de la torre de enfriamiento y el vapor de proceso con metano | **Sin cambio**. |

`p_ef = min(p, p_sat(T))`: una corriente rotulada vapor por debajo de su
saturación a p se evalúa como vapor saturado a T. Así h es continua en T
al cruzar la saturación y no se lanza un error por un dato de ejemplo
incoherente (ver «Ejemplos con vapor bajo su saturación»).

### Traslado del cero de entalpía

IF97 pone u = s = 0 en el líquido del punto triple; el solver pone h = 0
en el líquido a 25 °C. Desfase **constante**:

    H_REF = h_f,IF97(25 °C) = 104,838 kJ/kg

(líquido saturado, 3,17 kPa; a 1 atm serían 0,1 kJ/kg más). Con desfase
constante toda diferencia vapor–vapor (turbina, compresor, válvula
reductora, desobrecalentamiento) es la de IF97 exacta. A 25 °C el vapor
saturado vale h_fg,IF97 = 2441,7 kJ/kg frente a 2442,4 del modelo
anterior (ΔH_f,gas − ΔH_f,líq del agua): el cero no salta y los balances
que mezclan vapor de agua pura con otras corrientes conservan su base.

Se probó antes un ancla variable (vapor anclado al líquido del modelo en
T_sat(p)); se descartó porque metía el error del líquido del modelo en
las expansiones vapor–vapor: 5,9 kJ/kg (0,5 %) en el Δh isentrópico de
rankine.

Lo que queda de la mezcla de modelos es el salto de fase:
`h_vapor(T_sat) − h_líquido,modelo(T_sat) = h_fg,IF97 + e(T_sat)`, con
`e = h_f,IF97 − H_REF − h_líquido,modelo` (Δh sensible sin término de
presión más v·Δp del líquido saturado):

| p [bar] | 1 | 3 | 10 | 20 | 40 | 60 |
|---|---|---|---|---|---|---|
| e [kJ/kg] | 0,50 | 0,85 | 1,96 | 3,30 | 5,02 | 5,86 |
| e / h_fg [%] | 0,02 | 0,04 | 0,10 | 0,18 | 0,29 | 0,37 |

Frente a la sobrestimación de h_fg del modelo anterior (+0,6 % a 1 bar,
+10,7 % a 40 bar, `docs/TABLAS_VAPOR_IF97.md`) es entre 30 y 37 veces
menor. Llevar el líquido de agua pura a IF97 lo cerraría, pero movería
los goldens de todos los ejemplos con agua de enfriamiento: queda como
subtarea A2.3.

### Máquinas

- `steam_expander.wet_steam_expander` (turbina, rankine, nuclear,
  steam_turbine): entropía de entrada por IF97 con la misma regla p_ef;
  expansión isentrópica a la saturación IF97 de salida o, si queda
  sobrecalentada, con `properties_ps`; el título de salida se calcula en
  la base del solver, de modo que H_sal − H_ent = W_act − Q_mec exacto.
  La T de salida húmeda es la T_sat de IF97 (45,81 °C a 0,1 bar; antes
  45,77 °C por Antoine). Las entropías que devuelve se refieren al
  líquido saturado a 25 °C (mismo cero que antes).
- `steam_expander.steam_compressor` (nuevo; `compressor_thermo` lo usa
  para vapor de agua pura que se comprime): mismas etapas que el
  compresor de gas, cada etapa isentrópica por IF97. El interenfriador
  enfría hasta la T de entrada o, si es menor, hasta T_sat(p) de la etapa:
  no condensa vapor (revisión del PR: enfriar a la T de entrada por debajo
  de T_sat dejaba el vapor evaluado saturado a la presión de entrada, y de
  1 a 20 bar en 3 etapas el trabajo salía 1804 kW frente a 983 kW sin
  interenfriar; ahora 813 kW). Con IF97 h depende de p, así que
  Q_interenfriamiento ya no es (n − 1)·Δh (eso era propiedad del gas
  ideal); el cierre de primera ley se conserva. Ningún ejemplo usa este
  compresor hoy.
- `temperature_for_enthalpy`: h_g(T) tiene un máximo cerca de 235 °C, así
  que sobre ~31 bar la h del vapor no es monótona entre ese máximo y
  T_sat(p). Si el objetivo está en la rama sobrecalentada, la raíz se
  busca desde T_sat(p).
- Inspector de corriente y burbuja: pasan la presión a
  `specific_enthalpy_kJ_kg`, así que muestran la misma h que el solver.

## Goldens movidos (16 de 64)

Se regeneró `data/examples/_golden.json` con `python export_examples.py`.
Se movieron exactamente los 16 ejemplos que tienen alguna corriente de
vapor de agua pura (barrido de todas las corrientes resueltas de los 64
ejemplos); ningún ejemplo sin vapor de agua pura cambió, y ninguna
corriente líquida cambió su h por kg. `sum_duty` es una suma con signo de
duties de bloques distintos: su porcentaje no es una medida física; la
explicación está en la tabla por bloque de más abajo. ISBL de industrial
cambia 220 USD (9e-7 relativo, dentro de la tolerancia del gate).

| Ejemplo | Campo | Golden anterior | Golden nuevo | Cambio |
|---|---|---|---|---|
| boiler_ft | max_energy_imbalance | 720,106501 | 599,53876 | −16,74 % |
| desal | sum_duty | 57,246372 | 57,152191 | −0,16 % |
| double_effect | max_energy_imbalance | 1 951,034308 | 1 951,480421 | +0,02 % |
| industrial | ISBL | 244 101 548,95 | 244 101 768,95 | +0,00 % |
| industrial | hash_mass_flow | `d7d696693e760946` | `c6cdb7fd72e9c020` | — |
| industrial | hash_temperature | `b20a27ac30ec7848` | `99660ffe0c6fdf9a` | — |
| industrial | sum_abs_mass_flow | 16 925 668,49 | 16 934 897,55 | +0,05 % |
| industrial | sum_abs_temperature | 2 853,664441 | 2 854,347933 | +0,02 % |
| industrial | sum_duty | −3 824,66317 | −3 824,485019 | +0,00 % |
| leche_gloria | sum_duty | 473,717536 | 473,202293 | −0,11 % |
| nuclear | hash_temperature | `18c5c4b8ead42356` | `5bd533bb35451e76` | — |
| nuclear | hash_vapor_fraction | `ee30792d42586e46` | `aee87dfcd3638022` | — |
| nuclear | max_energy_imbalance | 0,121719 | 0,110574 | −9,16 % |
| nuclear | sum_abs_temperature | 420,767923 | 420,807548 | +0,01 % |
| nuclear | sum_abs_vapor_fraction | 0,868439 | 0,800996 | −7,77 % |
| nuclear | sum_duty | 0,279216 | 0,268071 | −3,99 % |
| pineapple | sum_duty | 54,418491 | 54,282655 | −0,25 % |
| potato_chips | max_energy_imbalance | 5,324993 | 5,481595 | +2,94 % |
| quimpac | sum_duty | 11,836948 | 11,636201 | −1,70 % |
| rankine | hash_temperature | `76c863567963f1ad` | `803ed0b7c3a3ca34` | — |
| rankine | hash_vapor_fraction | `7fbb5008f217ff9c` | `cc7f9e4496510f61` | — |
| rankine | max_energy_imbalance | 0,1423 | 0,139618 | −1,88 % |
| rankine | sum_abs_temperature | 590,767923 | 590,807548 | +0,01 % |
| rankine | sum_abs_vapor_fraction | 0,959419 | 0,932396 | −2,82 % |
| rankine | sum_duty | 0,299797 | 0,297115 | −0,89 % |
| salt_crystal | sum_duty | 56,017222 | 55,764164 | −0,45 % |
| smr_eq | sum_duty | −30,480352 | −20,970836 | +31,20 % |
| steam_turbine | ISBL | 1 859 622,99 | 1 856 654,29 | −0,16 % |
| steam_turbine | hash_temperature | `0e15b785d27d858f` | `42d78a7e408c2b3a` | — |
| steam_turbine | max_energy_imbalance | 33,613612 | 33,49278 | −0,36 % |
| steam_turbine | sum_abs_temperature | 588,34635 | 567,605053 | −3,53 % |
| steam_turbine | sum_duty | −638,658632 | −636,362811 | +0,36 % |
| sugar | sum_duty | 44 729,09232 | 44 527,182443 | −0,45 % |
| talara | sum_duty | 6 195,205824 | 6 235,624528 | +0,65 % |
| urea | sum_duty | 28,683777 | 28,568839 | −0,40 % |

### Corrientes de vapor de agua pura (h por kg, base del solver)

| Ejemplo | Corriente | T [°C] | p [bar] | T_sat IF97 [°C] | Estado | h anterior [kJ/kg] | h IF97 [kJ/kg] | Cambio |
|---|---|---|---|---|---|---|---|---|
| boiler_ft | S-steam | 155,3 | 10,013 | 179,9 | bajo T_sat(p): saturado a T | 2 689,6 | 2 647,3 | −1,57 % |
| desal | S-dist1 | 70,0 | 0,312 | 70,0 | saturado | 2 526,9 | 2 521,3 | −0,22 % |
| desal | S-dist2 | 60,0 | 0,199 | 60,0 | saturado | 2 508,1 | 2 504,0 | −0,16 % |
| desal | S-dist3 | 50,0 | 0,123 | 49,9 | saturado | 2 489,2 | 2 486,5 | −0,11 % |
| double_effect | S-vap1, S-vap2 | 25,0 | 3,013 | 133,7 | bajo T_sat(p): saturado a T | 2 442,4 | 2 441,7 | −0,03 % |
| industrial | S-MP-steam, S-MP-supply | 233,8 | 30,0 | 233,9 | saturado | 2 842,5 | 2 698,4 | −5,07 % |
| leche_gloria | S-vap-1-a-condensacion | 55,0 | 0,157 | 54,9 | saturado | 2 498,6 | 2 495,3 | −0,13 % |
| leche_gloria | S-vap-2-a-condensacion | 50,0 | 0,123 | 49,9 | saturado | 2 489,2 | 2 486,5 | −0,11 % |
| nuclear | S-steam | 280,0 | 60,0 | 275,6 | sobrecalentado | 2 934,0 | 2 700,4 | −7,96 % |
| nuclear | S-exp | 45,8 | 0,1 | 45,8 | mezcla (x 0,868 → 0,801) | 2 166,3 | 2 003,0 | −7,54 % |
| pineapple | S-vap1 | 85,0 | 1,013 | 100,0 | bajo T_sat(p): saturado a T | 2 555,3 | 2 546,5 | −0,34 % |
| pineapple | S-vap2 | 60,0 | 1,013 | 100,0 | bajo T_sat(p): saturado a T | 2 508,1 | 2 504,0 | −0,16 % |
| potato_chips | S-vapor-agua | 180,0 | 1,013 | 100,0 | sobrecalentado | 2 737,3 | 2 731,1 | −0,23 % |
| quimpac | S-vapor-evap | 143,0 | 1,013 | 100,0 | sobrecalentado | 2 665,9 | 2 657,7 | −0,31 % |
| rankine | S-steam | 450,0 | 60,0 | 275,6 | sobrecalentado | 3 281,6 | 3 197,9 | −2,55 % |
| rankine | S-exp | 45,8 | 0,1 | 45,8 | mezcla (x 0,959 → 0,932) | 2 384,1 | 2 317,3 | −2,80 % |
| salt_crystal | S-evap-water | 111,8 | 1,013 | 100,0 | sobrecalentado | 2 606,3 | 2 595,1 | −0,43 % |
| smr_eq | S-vapor | 200,0 | 25,0 | 224,0 | bajo T_sat(p): saturado a T | 2 776,2 | 2 687,2 | −3,21 % |
| steam_turbine | S-vapor-HP | 400,0 | 40,0 | 250,4 | sobrecalentado | 3 177,5 | 3 109,5 | −2,14 % |
| steam_turbine | S-vapor-LP | 188,3 → 167,6 | 4,0 | 143,6 | sobrecalentado | 2 753,5 | 2 687,0 | −2,41 % |
| sugar | S-vap1-a-condensacion | 110,0 | 1,433 | 110,0 | saturado | 2 602,7 | 2 586,2 | −0,63 % |
| sugar | S-vap2-a-condensacion | 95,0 | 0,846 | 95,0 | saturado | 2 574,2 | 2 562,8 | −0,44 % |
| sugar | S-vap3-a-condensacion | 80,0 | 0,474 | 80,0 | saturado | 2 545,8 | 2 538,2 | −0,30 % |
| sugar | S-vap4-, S-vap-crist-a-condensacion | 65,0 | 0,250 | 65,0 | saturado | 2 517,5 | 2 512,7 | −0,19 % |
| sugar | S-vap-dry-a-condensacion | 80,0 | 0,250 | 65,0 | sobrecalentado | 2 545,8 | 2 542,0 | −0,15 % |
| talara | C21-steam | 300,0 | 20,0 | 212,4 | sobrecalentado | 2 974,0 | 2 919,4 | −1,83 % |
| talara | Vapor-gasificador | 250,0 | 2,5 | 127,4 | sobrecalentado | 2 874,4 | 2 864,8 | −0,34 % |
| urea | S-H2O | 110,0 | 1,013 | 100,0 | sobrecalentado | 2 602,7 | 2 591,3 | −0,44 % |

Todas las h del vapor bajan, y más cuanto mayor es la presión: es la
sobrestimación de h_fg del gas ideal documentada en A1 (+0,6 % a 1 bar,
+3,3 % a 10 bar, +8,3 % a 30 bar, +10,7 % a 40 bar). En vapor
sobrecalentado la diferencia se achica al alejarse de la saturación
(el vapor se acerca al gas ideal).

### Duties de bloque que cambiaron (kW)

| Ejemplo | Bloque | Anterior | Nuevo | Cambio | Explicación física |
|---|---|---|---|---|---|
| desal | EV-101 / 102 / 103 | 19,352 / 17,934 / 14,812 | 19,307 / 17,902 / 14,795 | −0,23 / −0,18 / −0,12 % | Evaporan agua a 0,12–0,31 bar: h_fg IF97 menor que la del modelo, en la proporción de la tabla de A1 a baja presión. |
| industrial | F-301 (horno) | 1 395,65 | 1 422,76 | +1,94 % | El vapor de media (30 bar) condensa con h_fg = 1 794,9 + e(233,9 °C) = 1 799,2 kJ/kg en vez de 1 943,3: hace falta 8,01 % más vapor (16 461 → 17 780 t/a; 1 943,3/1 799,2 = 1,0801) para la misma carga de proceso, y el horno calienta más BFW. |
| industrial | E-306 (aeroenfriador del retorno) | −338,49 | −365,60 | −8,01 % | Enfría el 8,01 % más de condensado. |
| industrial | P-301 (bomba de BFW) | 2,409 | 2,588 | +7,39 % | Bombea 7,34 % más BFW (17 961 → 19 280 t/a); el resto del cambio sigue a la T de mezcla del BFW (80,005 → 80,347 °C). |
| leche_gloria | EV-101 / EV-102 | 242,19 / 164,99 | 241,87 / 164,80 | −0,13 / −0,12 % | Evaporadores a 0,12–0,16 bar: h_fg IF97 menor. |
| nuclear | GV-101 (generador de vapor) | 9,237 | 8,497 | −8,02 % | Genera vapor a 60 bar, 280 °C (4,4 K de sobrecalentamiento): el gas ideal sobrestima h_fg a 60 bar más que el +10,7 % de 40 bar. |
| nuclear | TUR-101 | −2,313 | −2,101 | +9,16 % (menos trabajo) | Vapor casi saturado a 60 bar: con IF97 el Δh isentrópico a 0,1 bar es 929,9 kJ/kg (título isentrópico 0,704) y el título real de salida baja de 0,868 a 0,801. |
| nuclear | CON-101 | −6,671 | −6,153 | −7,76 % | Condensa vapor con título menor. |
| pineapple | EV-101 / EV-102 | 24,600 / 22,504 | 24,505 / 22,463 | −0,39 / −0,18 % | Vapor de evaporación a 85 y 60 °C (1 atm declarada): h_g IF97 a esa T. |
| quimpac | E-501 | 66,689 | 66,488 | −0,30 % | Vapor de evaporación a 1 atm, 143 °C. |
| rankine | B-101 (caldera) | 10,340 | 10,074 | −2,57 % | Vapor a 60 bar, 450 °C: h IF97 3 302,8 − 104,8 = 3 197,9 kJ/kg frente a 3 281,6. |
| rankine | TUR-101 | −2,704 | −2,653 | +1,89 % (menos trabajo) | Δh isentrópico IF97 1 174,1 kJ/kg (con las tablas impresas a mano, 1 174,5; diferencia de redondeo); η = 0,75, η_m = 0,95. Título de salida 0,959 → 0,932. |
| rankine | CON-101 | −7,361 | −7,150 | −2,88 % | Cierra el ciclo con la caldera y la turbina. |
| salt_crystal | EV-101 | 142,23 | 141,97 | −0,18 % | Vapor a 1 atm, 111,8 °C. |
| smr_eq | M-101 (mezclador) | −2,221 | 7,288 | +9,51 kW | El vapor (S-vapor) baja 89 kJ/kg; la mezcla de salida (vapor + metano) sigue con el modelo de gas ideal y T fijada, así que el «duty» del mezclador absorbe la diferencia. Es la limitación de mezclar un modelo real con uno ideal (ver más abajo) y además el dato del ejemplo es incoherente: vapor a 200 °C y 25 bar está bajo su saturación (224 °C). |
| steam_turbine | TB-101 | −638,66 | −636,36 | +0,36 % (menos trabajo) | 40 bar, 400 °C → 4 bar: los Δh vapor–vapor del gas ideal y de IF97 casi coinciden (los dos extremos están sobrecalentados), pero la T de salida baja de 188,3 a 167,6 °C: cerca de la saturación el cp real del vapor es mayor que el de gas ideal y el mismo Δh deja el vapor más frío (Δh_s IF97 = 528,1 kJ/kg, η = 0,80). |
| sugar | EV-101…105, DR-101 | 17 414 / 11 508 / 6 163 / 3 089 / 3 350; 13,30 | 17 310 / 11 446 / 6 141 / 3 082 / 3 343; 13,20 | −0,60 / −0,54 / −0,35 / −0,22 / −0,20; −0,75 % | Quíntuple efecto de 1,43 a 0,25 bar: el cambio crece con la presión del efecto, como la sobrestimación de h_fg. |
| talara | R-SMR | 3 324,33 | 3 355,62 | +0,94 % | Vapor de proceso a 20 bar, 300 °C: entra 54,6 kJ/kg más bajo; los productos (mezcla) siguen con gas ideal, así que el reactor pide más calor. |
| talara | R-GAS-FCK | 5 539,01 | 5 548,14 | +0,16 % | Vapor de gasificación a 2,5 bar, 250 °C (−0,34 %). |
| urea | EV-101 | 24,591 | 24,476 | −0,47 % | Vapor de evaporación a 1 atm, 110 °C. |

boiler_ft, double_effect y potato_chips solo cambian `max_energy_imbalance`
(desbalances que ya existían en esos ejemplos, en bloques que reciben el
vapor de agua pura); boiler_ft sigue en warning por la misma razón que
antes (está en el frente D3).

**boiler_ft y el frente D3 (PR #161, `docs/D3_EJEMPLOS_WARNING.md`).** D3
remitió a A2 que el vapor de la caldera sale a 155,3 °C y 10 bar, estado
imposible (T_sat = 179,9 °C), y que con IF97 el duty fijo de 6,0 MW no
alcanza (harían falta unos 6,67 MW). Este PR no corrige el ejemplo: con
`p_ef = min(p, p_sat(T))` evalúa ese vapor como saturado a 155,3 °C
(2 647,3 kJ/kg, −1,57 %), y por eso el desbalance máximo baja de 720,1 a
599,5 kW, pero sigue en warning. Arreglarlo exige cambiar el dato del
ejemplo (T de salida o presión, o el duty fijado), decisión que queda para
Karma. Este PR no toca las claves `feed_effluent` ni `hen` del golden,
que regenera #161.

## Barrido físico

`python gate_physical_examples.py`: 64/64 antes y después, con los mismos
10 ejemplos en warning (ethanol, rxn_flash_col, talara, soap, cement,
glass, centrifuge, boiler_ft, feed_effluent, hen) y exactamente los mismos
hallazgos de auditoría en los 64 ejemplos (comparados uno a uno).

## Limitaciones y pendientes

- **Mezcla de modelos en los equipos que juntan vapor de agua pura con
  otras especies** (smr_eq M-101, talara R-SMR): el vapor puro lleva la
  desviación de gas real de IF97 y la mezcla de salida no. El desfase
  constante garantiza que el cero coincide en el límite de gas ideal; la
  diferencia que queda es la desviación real del vapor (−89 kJ/kg en
  smr_eq a 200 °C saturado, −55 kJ/kg en talara a 20 bar, 300 °C), es
  decir, el mismo error que antes tenían ambos lados y que ahora queda
  solo en el lado de la mezcla. Subtarea A2.4.
- **Ejemplos con vapor bajo su saturación** (smr_eq S-vapor 200 °C a
  25 bar; boiler_ft S-steam 155,3 °C a 10 bar; double_effect S-vap1/2 a
  25 °C y 3 bar; pineapple S-vap1/2 a 85 y 60 °C y 1 atm): se evalúan
  como vapor saturado a su T. Son datos de ejemplo que conviene revisar
  (presión o temperatura); **pendiente de Karma**, no se tocaron aquí.
- Líquido de agua pura todavía por Cp (error e de la tabla de arriba en
  el salto de fase). Subtarea A2.3.
- ~~ρ, Cp y viscosidad del inspector de gas ideal~~: resuelto en A2.5
  (sección siguiente).
- ~~`equipment_sizing.DH_STEAM_KJ_KG = 2100` y el 2200 kJ/kg de
  `flowsheet_export`~~: resuelto en A2.6 (última sección).
- Región 3 (cerca del punto crítico) y región 5 siguen fuera: ahí se usa el
  modelo anterior.

## A2.5: ρ, Cp y μ del agua pura en el inspector (2026-12-24)

Solo visualización: ni el solver, ni la hidráulica (`pressure_drop`), ni
ningún golden cambian. Código en `water_transport.py`; la sección
«Propiedades» de `stream_inspector.py` lo llama; pruebas en
`tests/test_water_transport.py` y `tests/test_stream_inspector_if97.py`.

| Corriente | ρ | Cp | μ | h |
|---|---|---|---|---|
| Vapor de agua pura | IF97 región 2 a p_ef = min(p, p_sat(T)) | IF97 región 2 | IAPWS 2008 | IF97 (A2.1) |
| Líquido de agua pura | IF97 región 1 a max(p, p_sat(T)) | IF97 región 1 | IAPWS 2008 | modelo (A2.3 pendiente) |
| Bifásica, mezcla (> 1 ppm), sin presión o fuera de dominio | modelo | modelo | modelo | modelo o IF97 + modelo |

Cada fila lleva su fuente a la derecha («IF97», «IAPWS 2008», «modelo»)
con la referencia completa en el tooltip; en agua pura una nota al pie
dice que solo se muestra.

Fuentes:

- Densidad y Cp: IAPWS R7-97(2012), las mismas ecuaciones de A1
  (`steam_tables.py`); v y cp ya están verificados contra las Tablas 5 y 15
  (`gate_steam_tables.py`, 44/44).
- Viscosidad: IAPWS R12-08, *Release on the IAPWS Formulation 2008 for the
  Viscosity of Ordinary Water Substance*,
  <https://iapws.org/technical-guidance/release/viscosity>. Ecs. (2), (11)
  y (12) con las Tablas 1 y 2; μ̄2 = 1, como recomienda la norma para uso
  industrial con la densidad de IF97 (el realce crítico solo pesa muy cerca
  del punto crítico, dentro de la región 3, que no está implementada).
  Verificación: los 11 puntos de la Tabla 4 (μ̄2 = 1) idénticos a los
  6 decimales publicados (reproducción publicada) y cotejo con el paquete
  `iapws` 1.5.5 ≤ 1e-9 relativo en ρ, Cp y μ en 7 estados (comparación
  ejecutada, misma norma). El PDF no se pudo descargar desde el entorno de
  trabajo (iapws.org bloqueado por la red); los coeficientes y la Tabla 4
  se transcribieron y su coincidencia exacta con `iapws`, que es una
  transcripción independiente, es la evidencia de que no hay error de copia.
- Conductividad térmica (IAPWS R15-11): **no implementada**. Su término de
  realce crítico pide (∂ρ/∂p)_T a T_R = 1,5·T* con la misma densidad, que
  IF97 (formulación en p y T) no da directamente, y el inspector no muestra
  conductividad. Queda para cuando un bloque la necesite (p. ej. el
  coeficiente de película de A2.6).

Cuánto cambia lo mostrado (capturas `docs/capturas/a2_5_inspector_*`):

| Estado | ρ antes → IF97 [kg/m³] | Cp antes → IF97 [kJ/(kg·K)] | μ antes → IAPWS 2008 [Pa·s] |
|---|---|---|---|
| Vapor 60 bar, 450 °C | 17,978 → 19,169 (+6,6 %) | 2,098 → 2,436 | 1,800e-05 → 2,661e-05 |
| Líquido 60 bar, 120 °C | 896,3 → 946,0 (+5,5 %) | 4,240 → 4,232 | 2,545e-04 → 2,336e-04 |
| Mezcla 75 % agua + 25 % metano, 25 bar, 400 °C | sin cambio | sin cambio | sin cambio |

La hidráulica sigue usando la ρ y la μ del modelo; ver la pregunta de la
sección 8 del roadmap.

## A2.6: calderas y servicios de vapor con IF97 (2026-12-24)

Código en `steam_utilities.py` (nuevo); lo usan `equipment_ports`,
`equipment_sizing`, `flowsheet_export`, `flowsheet_solver` e
`inspector_evidence`. Pruebas en `tests/test_steam_utilities_if97.py`
(17 casos, cada sitio contra IF97 puro). Capturas
`docs/capturas/a2_6_inspector_kettle_*`, hechas con
`tools/capturas_a2_6.py`.

### Qué se midió: los latentes y las h fijas del vapor

Barrido de todo el código (sin `tests/`) por 2257, 2200, 2100, 2000,
1700, `delta_h`, `h_fg`, «latente» y Cp fijos de vapor, y de los 65
ejemplos resueltos (qué bloque cae en cada servicio). Antes de A2.6:

| # | Sitio | Valor fijo | Qué calcula | Ejemplos que lo usan | IF97 a su P/T (h del solver) | Cambio |
|---|---|---|---|---|---|---|
| 1 | `equipment_ports.py:962` `steam_LP` | 2200 kJ/kg | consumo de vapor de calefacción (`utility_consumption`: OPEX, caudal de las corrientes auxiliares) | 30 ejemplos (sugar, gas_sweet, double_effect, talara, hda_full, cdu, leche_gloria…) | 5 barg = 6,013 bar a, T_sat 158,92 °C: 2 086,70 (h_fg IF97 2 085,36) | consumo +5,43 % |
| 2 | `equipment_ports.py:971` `steam_MP` | 2000 | ídem | 11 (industrial, boiler_ft, hno3, hda, methanol, potato_chips, nuclear…) | 11 barg = 12,013 bar a, 188,01 °C: 1 987,34 (1 985,09) | +0,64 % |
| 3 | `equipment_ports.py:980` `steam_HP` | 1700 | ídem | 7 (talara, haber_rec, feed_effluent, hen, ldpe, ethylene_crk, rankine) | 40 barg = 41,013 bar a, 251,85 °C: 1 710,79 (1 705,71) | −0,63 % |
| 4 | `equipment_ports.py:1022` `bfw_to_steam_HP` | 1700 | vapor exportado por un WHB (revenue) y S del WHB (`size_whb`) | ethane_pfr, hno3, talara, reformer_whb | T_sat 250 °C → 39,76 bar a: 1 720,33 (1 715,33) | vapor −1,18 % |
| 5 | `equipment_ports.py:1032` `bfw_to_steam_MP` | 2000 | ídem | 12 (cdu, methanol, smr_eq, talara, hda_full, glass, cement, sulfuric…) | 184 °C → 10,98 bar a: 2 001,83 (1 999,72) | −0,09 % |
| 6 | `equipment_ports.py:1042` `bfw_to_steam_LP` | 2200 | ídem | ninguno | 152 °C → 5,02 bar a: 2 108,59 (2 107,41) | +4,34 % |
| 7 | `equipment_sizing.py:803` `DH_STEAM_KJ_KG` | 2100 | S [kg/s] de `Boiler — fire/water tube` = \|duty\|/2100 | boiler_ft (rankine tiene S fijado) | Δh de las corrientes reales: boiler_ft 2 312,48 kJ/kg | S −9,19 % |
| 8 | `flowsheet_export.py:823` | 2200 | S de la caldera desde la demanda total (`auto_size_utility_blocks`) | ninguno: la función no tiene llamadas | Σ kW/Δh de cada nivel | — |
| 9 | `flowsheet_solver.py` `size_utility_streams` | suministro 150 °C y retorno 50 °C (LP) | estado de las corrientes auxiliares del lazo de vapor | ninguno: ningún ejemplo tiene lazo auxiliar | vapor y condensado saturados a la P del servicio | — |
| 10 | `equipment_sizing.py` `size_hx_simple` | vapor a la T alta del rango (150/220/280 °C) | ΔT_lm del HX calentado con vapor | talara E-DESAL (los demás tienen S fijado o en el piso) | T_sat(P) del servicio | área −16,6 % |

Los 2 200/2 000/1 700 eran h_fg redondeadas: el LP sobrestimaba el calor
por kg (consumo subestimado 5,2 %), el HP lo subestimaba. Los de
generación copiaban los de calefacción, aunque sus T_sat son de otra
presión (152, 184 y 250 °C son T_sat a 5, 11 y 40 bar **absolutos**).

Lo que **no** se reemplazó, y por qué:

- `components.py:121`, `dh_vap = 2257` del agua: es el modelo
  termodinámico del proceso (líquido y mezclas); el vapor de agua pura ya
  va por IF97 desde A2.1. El líquido es A2.3 y las mezclas A2.4.
- `components.py:516`, 2200 de `sodium_carbonate_sol`: propiedad de una
  solución, no un servicio.
- `cooling_water` (63 kJ/kg = 4,18 × 15 K) y `refrigeration` (200): no son
  vapor. El agua de enfriamiento es líquido (A2.3).
- `T_range` de cada servicio sigue igual como rango de aplicabilidad (la
  autoselección por T y el aviso «fuera de rango» lo usan).

### Qué hace ahora

`steam_utilities.py`:

- **Vapor de calefacción** (`steam_LP/MP/HP`): cada uno declara
  `p_bar_g` (5, 11, 40, los del nombre); bar a = barg + 1,01325. Entra
  vapor saturado y sale condensado saturado a esa presión (la trampa
  descarga a T_sat; el revaporizado es del sistema de condensado):
  `Δh = h_vapor(T_sat, P) − h_líquido(T_sat, P)`.
- **Generación** (`bfw_to_steam_*`): cada uno declara `T_sat`;
  P = p_sat(T_sat) por IF97. **Supuesto explícito:** el BFW llega
  saturado al WHB (el precalentamiento es de un economizador, otro
  bloque), así que el WHB entrega el mismo Δh latente. Si el BFW llega
  subenfriado el vapor real es menor: a 11 bar a con BFW a 105 °C,
  −15 %.
- **Caldera**: S = \|duty\| / (h_vapor − h_alimentación) con las
  corrientes reales del bloque (salida de vapor de agua pura con
  presión, entradas de agua pura, promedio másico). Sin agua de
  alimentación: agua saturada a la P del vapor; sin vapor con presión:
  vapor saturado del servicio que resuelve el bloque (si no es de vapor,
  `steam_HP`) desde agua saturada. Los dos supuestos emiten un
  `UserWarning` y quedan escritos en `block._boiler_steam_diagnostics`.
- **`auto_size_utility_blocks`**: kg/s = Σ kW/Δh de cada nivel. El fuel
  gas ya no se suma a la demanda de vapor (un horno no le pide vapor a
  la caldera; la propia docstring decía «steam_LP + MP + HP»).
- **Lazo auxiliar** (`size_utility_streams`): con vapor de calefacción,
  suministro y retorno a T_sat(P) y, en los tramos que tocan el HX, a la
  P del servicio (la bomba de condensado fija la de su descarga). Así
  ṁ·(h_sum − h_ret) = Q/η exacto con la h del solver.
- **ΔT_lm** de un HX calentado con vapor: el vapor condensa a T_sat(P),
  no a la T alta del rango.

Ningún servicio sin presión cae a un número: los de vapor declaran P o
T_sat; los demás (CW, combustible, electricidad) no usan esta vía. Si
IF97 fallara al importar `equipment_ports`, el error sube: no hay
respaldo numérico.

Misma convención de referencia que el solver: h de
`stream_enthalpy.specific_enthalpy_kJ_kg` (vapor IF97 − H_REF, líquido
por Cp). Frente a h_fg de tablas puras la diferencia es el error e
(sección de arriba): +1,34 kJ/kg (0,06 %) a 6 bar a, +2,25 (0,11 %) a
12 bar a, +5,08 (0,30 %) a 41 bar a. A2.3 la cerraría. Las pruebas
comparan con IF97 puro con 0,4 % de tolerancia y con la h del solver de
forma exacta.

### Goldens movidos (3 claves de 65 ejemplos)

`python export_examples.py`: solo cambian tres `ISBL`. Ninguna corriente,
duty, desbalance ni estado cambió (los servicios no son corrientes del
flowsheet salvo en el lazo auxiliar, que ningún ejemplo tiene). El OPEX
de vapor sí cambia (tabla de sitios), pero no está en el golden.

| Ejemplo | Clave | Antes | Después | Cambio | Por qué |
|---|---|---|---|---|---|
| boiler_ft | ISBL | 1 275 284,09 | 1 243 962,93 | −2,46 % | B-101: S = 6 000/2 100 = 2,857 → 6 000/2 312,48 = 2,595 kg/s. Δh = h(S-steam) − h(BFW a 105 °C) = 2 647,31 − 334,83 kJ/kg. |
| reformer_whb | ISBL | 21 515 967,35 | 21 455 897,73 | −0,28 % | E-201 (WHB HP, 39 543 kW): 71 177 → 70 336 kg/h; 1 720,33 kJ/kg en vez de 1 700. |
| talara | ISBL | 50 957 046,24 | 50 934 360,52 | −0,045 % | E-FLEXIGAS (WHB HP, 5 025 kW): 9 045 → 8 938 kg/h (−1,18 %). E-DESAL (vapor LP, 4 162 kW, crudo 29,6 → 130 °C): el vapor condensa a 158,9 °C y no a 150 °C; ΔT_lm 55,9 → 67,0 K y área 82,67 → 68,98 m². |

Los demás WHB con `bfw_to_steam_MP` (−0,09 %) tienen S fijado o quedan
en el piso S_min de la correlación (aviso de sub-escala de siempre), y
la caldera de rankine tiene S fijado: no se mueven.

**boiler_ft sigue en warning** por lo mismo que antes (D3 y A2.1): su
vapor está bajo saturación (155,3 °C a 10 bar; T_sat 179,9 °C) y se evalúa
saturado a 155,3 °C. Es decisión de Karma y no se tocó. Con el dato
corregido a vapor saturado a 10 bar (179,9 °C) el S sería 2,567 kg/s. El caudal
declarado de vapor (2,854 kg/s) no coincide con el que da el duty fijado
(2,595) por ese mismo desbalance de 600 kW; el S sigue el duty, como
antes.

### Pantalla

Inspector de un rehervidor kettle con 1 000 kW de vapor LP (diagnóstico,
tarjeta «HX — Utility / lazo cerrado»): ṁ 1 722 → 1 816 kg/h; T del lazo
150 → 50 °C pasa a 158,9 → 158,9 °C (vapor y condensado saturados a
6,01 bar a); nueva métrica «Δh vapor 2 087 kJ/kg, h_g − h_f a 6,01 bar a ·
IF97». Como el vapor ya no se supone a 150 °C, desaparece el falso
«cruce térmico» con el etanol que sale a 151,9 °C: ΔT_lm 34,7 K, área
32 m² (antes 50 m² por respaldo de tabla).

### Hallazgos que no se tocaron

- ~~`compute_utilities_from_duties` le cobra a la **caldera** de boiler_ft
  y de rankine el vapor que produce como si lo consumiera~~: corregido
  aparte (sección siguiente, PR #194).
- La tarjeta «Caldera» del diagnóstico aparece también en el rehervidor
  kettle de las capturas y toma el etanol como vapor («315 kJ/kg vapor»).
  Viene de antes; no es de este cambio.
- El rendimiento de 0,95 (calefacción) y 0,85 (generación) de cada
  servicio sigue sin fuente.

## Cobro de vapor de los bloques que lo generan (2026-12-24)

PR propio (#194), aprobado por Karma; lo encontró el agente de A2.6.
Pruebas en `tests/test_cobro_vapor_generadores.py`; capturas
`docs/capturas/vapor_cobro_opex_*`, hechas con
`tools/capturas_vapor_cobro.py`.

### Causa

`flowsheet_export.compute_utilities_from_duties` (`flowsheet_export.py:629`
en la base, rama de #189) elige el servicio de cada bloque con duty en la
línea 702 con `equipment_ports.resolve_heat_source` →
`autoselect_heat_source(eq_type, duty, T_media)` y lo cobra en la 706
(`utility_consumption`). Con duty > 0 esa función solo mira la T media de
las corrientes (`equipment_ports.py:1179-1188`: < 120 °C → `steam_LP`,
< 200 → `steam_MP`, < 260 → `steam_HP`, si no `fuel_gas`) y no el tipo de
equipo. Una caldera recibe
calor (duty > 0) y su T media cae casi siempre bajo 260 °C (el agua de
alimentación entra fría), así que se le cobraba **vapor de calefacción**
por el calor con que **genera** vapor. `aggregate_utility_demand` sí
excluye la categoría «Utilities» (`flowsheet_export.py:789`), pero
`compute_utilities_from_duties` no.

### Barrido de los 65 ejemplos

Script de medición: cada ejemplo resuelto, cada fila del resumen de
`compute_utilities_from_duties` de calderas, hornos, WHB, kettles y
economizadores, y un criterio de corrientes (todas las entradas agua pura
líquida y alguna salida agua pura vapor). Bloques que generan vapor y
cómo se cobraban antes:

| Ejemplo | Bloque | Tipo | Duty kW | Se cobraba | t/año (kg/h) | USD/año con HI×0,40 | Combustible ya declarado |
|---|---|---|---|---|---|---|---|
| boiler_ft | B-101 | Boiler — fire tube | 6 000 | `steam_MP` | 100 221,6 (11 441) | 1 002 216 | no |
| industrial | F-301 | Fired heater — non-reformer (caldera BFW → vapor MP + purga) | 1 422,8 | `steam_MP` | 23 765,2 (2 713) | 237 652 | sí: opex_extras «Fuel gas (combustible boiler)», 1 500 t × 150 |
| rankine | B-101 | Boiler — water tube | 10,1 | `steam_HP` | 195,5 (22,3) | 2 189 | sí: opex_extras «Combustible abstraído (carbón/gas/nuclear)», 15 t × 200 |
| nuclear | GV-101 | Heat exch. — kettle reboiler (generador de vapor; el primario no está dibujado) | 8,5 | `steam_MP` | 141,9 (16,2) | 1 419 | sí: opex_extras «Calor reactor nuclear (abstraído)», 12 t × 400 |

USD/año con HI: la fila agregada aplica el factor de integración térmica
0,40 de `econ_defaults` (el resumen por bloque, sin él, daba 2 505 540
USD/año para boiler_ft). Los WHB (`bfw_to_steam_*`: cdu, cement,
ethane_pfr, ethylene_crk, haber_rec, hno3, methanol, reformer_whb,
smr_eq, sulfuric, talara) ya se cobraban bien: duty < 0 y **crédito** por
vapor exportado, sin HI. No hay economizadores con duty en los ejemplos.

### Convención elegida

Un bloque que genera vapor no consume servicio de vapor:

- **Caldera** (`BOILER_EQ_TYPES`: fire tube y water tube) con duty > 0:
  `autoselect_heat_source` devuelve `fuel_gas`. Es lo que ya hacía la
  rama de alta T; se usa el precio, el LHV (50 000 kJ/kg) y el
  rendimiento (0,85) que ese servicio ya tenía. Ningún precio nuevo.
- **Horno que genera vapor** (`FIRED_EQ_TYPES`, por el criterio de
  corrientes): `fuel_gas` (`steam_utilities.steam_generator_utility`).
- **Generador de vapor sin combustión** (GV-101): ningún servicio, fila
  «(genera vapor)» con costo 0; su fuente de calor no está dibujada y va
  en `opex_extras`.
- **WHB de recuperación**: sin cambio (crédito por vapor exportado).
- Si el usuario fijó el servicio (`heat_source` o `heat_source_locked`)
  se respeta. Así se evita el **doble cobro de combustible**: rankine
  B-101 e industrial F-301 ya declaran su combustible en `opex_extras`,
  y en sus JSON pasan a `heat_source_locked: true` con `heat_source: ""`
  (único cambio en `data/examples/`). boiler_ft no declara combustible y
  pasa a pagarlo.
- `aggregate_utility_demand` tampoco cuenta como demanda de vapor a un
  bloque que lo genera.
- El tamaño de la caldera sin corrientes de vapor (`size_boiler_steam`)
  sigue suponiendo el nivel de vapor por T media, como en A2.6.

Por qué combustible y no «ninguno» para las calderas: el vapor de
boiler_ft es su producto y el calor sale de quemar combustible; sin ese
cobro su OPEX quedaría sin el costo principal. Por qué no se buscan
filas de combustible en `opex_extras` por nombre: sería adivinar; el
bloque lo declara con el bloqueo de servicio, que ya existe.

### Antes y después (OPEX, USD/año)

| Ejemplo | Fila | Antes | Después | CUT antes → después |
|---|---|---|---|---|
| boiler_ft | Steam MP (PFD-util, HI×0,40) | 40 088,6 t × 25 = 1 002 216 | — | 1 005 310 → 537 351 |
| boiler_ft | Fuel gas (PFD-util, HI×0,40) | — | 1 780,9 t × 300 = 534 257 (4 452,1 t/año sin HI, 508 kg/h) | |
| industrial | Steam MP (PFD-util, HI×0,40) | 9 506,1 t × 25 = 237 652 | — | 3 049 188 → 2 811 536 |
| rankine | Steam HP (PFD-util, HI×0,40) | 78,2 t × 28 = 2 189 | — | 8 140 → 5 950 |
| nuclear | Steam MP (PFD-util, HI×0,40) | 56,8 t × 25 = 1 419 | — | 9 110 → 7 690 |

Ningún otro ejemplo cambia de filas (comparadas las 65). En el panel
económico de boiler_ft (capturas): CUT 1,01 → 0,54 M USD/año, NPV −6,6 →
−3,1 M USD, ROI −43,9 → −16,4 %; sigue «No viable».

**Goldens:** ninguno se mueve. El OPEX no está en `_golden.json` y el
ISBL de las calderas no cambia (el S sale de sus corrientes).
`gate_examples.py`: 65/65 idénticos. Ningún ejemplo cambia de estado.

### Lo que queda para Karma (no se tocó)

- **Hornos de proceso con vapor**: la misma regla por T le cobra vapor a
  hornos que calientan proceso bajo 260 °C de T media (bypass F-101
  `steam_LP`; feed_effluent, haber_rec, hen F-101 y talara F-HTN, F-HTF y
  F-101 `steam_HP`; industrial no, F-301 ya está arriba). No generan
  vapor, pero un horno quema combustible. talara F-101 sola: 195 040 t/año
  de vapor HP en el resumen. ¿Se cobra `fuel_gas` a todo `Fired heater`?
- **Torre de enfriamiento** (cooling CT-101): por la misma causa se le
  cobra agua de enfriamiento por su propio duty (1 013 887 t/año, 304 166
  USD/año sin HI).
- **Integración térmica sobre el combustible de una caldera**: el factor
  0,40 se aplica a toda fila de calefacción, también al combustible de
  boiler_ft. Es la convención de siempre para hornos; no se cambió.
- hda_full E-102 (WHB fijado a `bfw_to_steam_MP`) tiene duty +99,7 kW
  aunque el gas se enfría de 494 a 200 °C, y recibe crédito de vapor con
  duty positivo. Es del signo del duty, no del cobro.


## Hornos de proceso: combustible (2026-12-25)

PR #232, sobre #194 (pregunta de su «Lo que queda para Karma»). Pruebas
en `tests/test_hornos_combustible.py`; capturas
`docs/capturas/hornos_opex_*`, hechas con `tools/capturas_hornos.py`
(panel económico de talara, pane OPEX). Tres commits separables: hornos,
doble cobro previo de combustible, torre de enfriamiento.

### Hornos: causa y cambio

La misma regla por T media de `autoselect_heat_source` que le cobraba
vapor a las calderas se lo cobraba a los hornos de proceso cuya T media
queda bajo 260 °C (calientan un proceso frío). Desde este PR
`FIRED_EQ_TYPES` (calderas de #194 y «Fired heater — reformer» y
«— non-reformer») con duty > 0 devuelve `fuel_gas` a cualquier T. Es el
mismo servicio que ya declara la corriente auxiliar «combustible» de esos
equipos (`equipment_auxiliaries._furnace`, `_boiler`). El catálogo
(`equipment_costs.EQUIPMENT_DATA`, 67 tipos) no tiene otros equipos de fuego
directo. «Dryer — drum» (sugar DR-101, `steam_LP`) no se tocó: un secador de
tambor suele calentarse con vapor y el tipo no dice si es de fuego directo.
Los reactores que pasan de 260 °C ya pagaban `fuel_gas` por T, como antes.

Precio, LHV y rendimiento: los de `UTILITIES["fuel_gas"]` (300 USD/t,
50 000 kJ/kg, η 0,85). El repo no distingue el rendimiento de una caldera
del de un horno: hay un único η 0,85 comentado «horno típico ~85%», sin
fuente en el repo. **Supuesto.** Ningún precio nuevo. El servicio fijado
por el usuario (`heat_source` o `heat_source_locked`) se respeta
(`resolve_heat_source`, sin cambio).

Doble cobro: ninguno de los siete hornos que pagaban vapor declara
combustible en `opex_extras` (talara declara «Vapor proceso (cogen 606
t/h)» y «Energía eléctrica (cogen + red)», que no son el combustible de
sus hornos). Al revisar, cuatro hornos que ya pagaban `fuel_gas` por su T
**sí** lo declaraban además en `opex_extras`: un doble cobro previo a este
PR. Se corrige con el patrón de #194 (`heat_source_locked: true`,
`heat_source: ""`; se conserva la fila de `opex_extras`), en commit aparte:

| Ejemplo | Horno | Fila en opex_extras | Fila automática que se quita |
|---|---|---|---|
| ethane_pfr | F-101 | «Gas natural (F-101 horno)», 200 t × 180 | 37,0 t/año × 300 sin HI |
| ethylene_crk | F-101 | «Gas natural (horno F-101)», 240 t × 180 | 25,7 t/año × 300 sin HI |
| glass | F-GLASS horno de fusión | «Gas natural (horno)», 180 t × 180 | 92,7 t/año × 300 sin HI |
| cement | FH-101 | «Combustible horno (coque + biomasa)», 120 t × 160 | 17,3 t/año × 300 sin HI |

En cement la fila dice «horno» y FH-101 es el único horno; el calcinador
R-101 (reactor encamisado, 900 °C) sigue pagando `fuel_gas` por su T.
Si esa fila era del calcinador y no de FH-101, el bloqueo va en R-101:
queda como pregunta.

**Decisión de Karma (2026-12-25): gana D11 (#234).** En ethane_pfr,
ethylene_crk y glass se revierte el bloqueo: el horno vuelve a pagar
`fuel_gas` desde su duty, como el resto, y la fila de `opex_extras` la
quita #234. Mientras #234 no entre a `main`, esos tres ejemplos siguen con
doble cobro (la fila automática más la de `opex_extras`); se resuelve al
mergear #234. cement conserva el bloqueo porque su pregunta sigue abierta.
En la tabla de abajo, las filas de ethane_pfr, ethylene_crk y glass
muestran lo que hacía el commit `e917d08` antes de la decisión.

### Torre de enfriamiento (commit aparte)

La torre CT-101 de `cooling` (duty −2 025,5 kW, T media 36,5 °C) caía en
la rama de enfriamiento y pagaba agua de enfriamiento por su propio duty.
Ahora `COOLING_TOWER_EQ_TYPES` con duty < 0 no tiene servicio automático
y el resumen la muestra como «(suministra agua de enfriamiento)», costo 0.
`aggregate_utility_demand` ya la excluía (categoría «Utilities»). Lo que
cuesta operar la torre (ventiladores, reposición, químicos) está dentro
del precio del agua de enfriamiento que pagan sus consumidores (así arma
Turton el costo del agua de enfriamiento en su capítulo de servicios;
citado de memoria, sin página verificada); en el
ejemplo no hay consumidores dibujados, así que su OPEX de servicios queda
solo con la bomba P-101.

### Antes y después (servicios PFD-util, USD/año)

Base: `origin/main` del 2026-12-25 fusionado con #194 (después: esta rama, ya fusionada con ese main). Total = suma de las filas «PFD-util» de
`compute_utilities_from_duties` (las de calefacción y enfriamiento con
HI×0,40; las de exportación restan). `opex_extras` no cambia. Ningún otro
ejemplo de los 66 cambia de filas.

| Ejemplo | Bloque | Antes | Después | Total antes → después |
|---|---|---|---|---|
| bypass | F-101 | `steam_LP` 9 594,1 t/año, 191 882 sin HI | `fuel_gas` 447,5 t/año, 134 252 sin HI | 77 843 → 54 791 |
| feed_effluent | F-101 | `steam_HP` 7 484,6 t/año, 209 568 | `fuel_gas` 286,2 t/año, 85 866 | 84 640 → 35 159 |
| haber_rec | F-101 | `steam_HP` 4 313,2 t/año, 120 770 | `fuel_gas` 164,9 t/año, 49 483 | 128 247 → 99 732 |
| hen | F-101 | `steam_HP` 6 741,2 t/año, 188 753 | `fuel_gas` 257,8 t/año, 77 337 | 76 708 → 32 142 |
| talara | F-HTN | `steam_HP` 39 083,7 t/año, 1 094 342 | `fuel_gas` 1 494,6 t/año, 448 381 | 9 804 205 → 8 141 642 |
| talara | F-HTF | `steam_HP` 17 358,2 t/año, 486 031 | `fuel_gas` 663,8 t/año, 199 140 | (mismo total) |
| talara | F-101 | `steam_HP` 195 040,2 t/año, 5 461 125 | `fuel_gas` 7 458,6 t/año, 2 237 569 | (mismo total) |
| ethane_pfr | F-101 | `fuel_gas` 37,0 t/año (doble) | en opex_extras | 43 656 → 39 219 |
| ethylene_crk | F-101 | `fuel_gas` 25,7 t/año (doble) | en opex_extras | 51 914 → 48 828 |
| cement | FH-101 | `fuel_gas` 17,3 t/año (doble) | en opex_extras | 12 138 → 10 063 |
| glass | F-GLASS | `fuel_gas` 92,7 t/año (doble) | en opex_extras | 25 338 → 14 213 |
| cooling | CT-101 | `cooling_water` 1 013 886,6 t/año, 304 166 | sin servicio | 129 720 → 8 053 |

Los consumos por bloque son sin HI (`utility_consumption`): para el horno,
Q·3 600·8 760 / (50 000·0,85) / 1 000 t/año. En el panel económico de
talara (capturas): CUT 67,60 → 65,94 M USD/año, NPV −720,9 → −709,7 M USD,
ROI −129,3 → −127,2 %; sigue «No viable». En talara queda una fila de
vapor HP de 673,1 t/año (HI×0,40) de bloques que no son hornos.

**Goldens:** ninguno se mueve (`gate_examples.py` 66/66 idénticos). El OPEX
no está en `_golden.json`, el S de un horno es su duty y los cuatro JSON
bloqueados solo cambian `heat_source_locked`. Ningún ejemplo cambia de
estado.

### Lo que queda para Karma

- **Integración térmica sobre el combustible**: el ×0,40 de
  `econ_defaults.HEAT_INTEGRATION` se aplica a toda fila de tipo
  «heating», también al `fuel_gas` de calderas y hornos. A favor de
  aplicarlo: la integración (precalentar la carga del horno con el efluente)
  sí reduce el duty de fuego. En contra: el duty del horno ya es el que
  queda después de los intercambios dibujados, y una caldera no se
  integra con el proceso. No encontré fuente en el repo para ninguna de
  las dos; no se cambió. ¿Se excluye el combustible de calderas, de hornos,
  o de ambos?
- cement: ¿la fila «Combustible horno (coque + biomasa)» es de FH-101 o
  del calcinador R-101?
- Rendimiento de horno frente a caldera: hoy un único η 0,85 sin fuente.
  ¿Se separa con una fuente (p. ej. API 560 para hornos de proceso) o se
  deja como supuesto?
- Torre de enfriamiento sola (ejemplo `cooling`): su costo de operación
  no queda en ninguna parte porque no hay consumidores dibujados. ¿Se le
  cobra ventilador y reposición aparte?

## Servicio factible (2026-12-25)

Mismo PR que «Hornos de proceso: combustible», commit aparte; lo encontró
la auditoría 3 del solver (hallazgo 4). Pruebas en
`tests/test_servicio_factible.py`.

### Causa

`autoselect_heat_source` elegía el vapor comparando la T **media** del
proceso con 120, 200 y 260 °C. Las T_sat IF97 de los servicios a su
presión declarada son 158,8 (LP, 5 barg), 187,9 (MP, 11 barg) y 251,8 °C
(HP, 40 barg), así que un bloque podía recibir un vapor más frío que su
salida: hno3 E-501 calienta gas de cola hasta 350 °C con vapor MP. El
comentario del código prometía «ΔT mínimo de 20 °C», que los umbrales no
cumplían. En enfriamiento, elegía agua de enfriamiento con T media
> 30 °C aunque la salida quedara bajo su suministro de 30 °C
(leche_gloria E-103 y pasteurizer E-102 enfrían leche a 4 °C con CW). El
intercambiador se dimensionaba igual: ante el cruce, `size_heat_exchanger`
caía a la tabla con ΔT_lm = 40 K, y `_check_heat_exchangers` solo auditaba
los intercambios proceso-proceso, así que el estado quedaba `ok`.

### Cambio

- La elección mira las **salidas** de proceso del bloque
  (`process_temperature_range`; la entrada fría de un mezclador o de un
  absorbedor no limita).
- Calentamiento: el vapor más bajo con T_sat ≥ T_salida máx. +
  `MIN_APPROACH_K` (10 K); si ninguno alcanza, `fuel_gas`.
- Enfriamiento: CW si T_salida mín. ≥ 30 °C + `MIN_APPROACH_CW_K` (5 K);
  si no, refrigeración. No hay servicio de agua helada en `UTILITIES` y no
  se agregaron precios.
- Los dos acercamientos son **supuestos**: 10 K es la heurística habitual
  de approach mínimo para fluidos (Turton, tabla de heurísticas de
  intercambiadores, citada de memoria y sin página); 5 K para CW deja con
  agua una salida a 35 °C y no una a 30 °C.
- `resolve_heat_source` recibe `fs` en todos sus usos (cobro, demanda de
  la torre, corrientes auxiliares, dimensionamiento, inspector), para que
  el servicio cobrado y el dimensionado sean el mismo.
- Un cruce térmico con el servicio ya no se dimensiona: `size_heat_exchanger`
  devuelve `None` con `data_source = "thermal_cross"` y
  `_check_heat_exchangers` lo agrega a `hx_warnings` («E-1 (servicio):
  cruce térmico…»), lo que pasa el estado a `warning`. Con la elección
  nueva ningún servicio automático cruza en los 66 ejemplos; el único
  aviso nuevo es el WHB E-FLEXIGAS de talara (gas a 200 °C bajo la T_sat
  del vapor HP que genera), que ya estaba en `warning`.
- `steam_generator_utility` trata también `fuel_gas`: nuclear GV-101 saca
  vapor a 280 °C, la factibilidad le da combustible y, como no quema, sigue
  sin servicio (#194).

Bloques que cambian de servicio (66 ejemplos comparados):

| Ejemplo | Bloque | Salida | Antes | Ahora |
|---|---|---|---|---|
| hno3 | E-501 | 350 °C | `steam_MP` | `fuel_gas` |
| ethylene_crk | E-101 | 400 °C | `steam_HP` | `fuel_gas` |
| talara | R-HTF | 320 °C | `steam_HP` | `fuel_gas` |
| ldpe | R-101 | 250 °C | `steam_HP` | `fuel_gas` |
| hda | E-101 | 200 °C | `steam_MP` | `steam_HP` |
| methanol | E-101 | 230 °C | `steam_MP` | `steam_HP` |
| cdu | E-101 | 180 °C | `steam_LP` | `steam_HP` |
| bread | H-101 | 220 °C | `steam_MP` | `steam_HP` |
| urea | R-101 | 185 °C | `steam_LP` | `steam_HP` |
| acetic | E-101 / T-101 | — | `steam_MP` / `steam_MP` | `steam_HP` / `steam_LP` |
| leche_gloria | E-103 / E-105 | 4 / 12 °C | `cooling_water` | `refrigeration` |
| pasteurizer | E-102 | 4 °C | `cooling_water` | `refrigeration` |
| urea | E-CO2-1…4 | 25 °C | `cooling_water` | `refrigeration` |
| ldpe | E-COMP-1/2 | 25 °C | `cooling_water` | `refrigeration` |
| quimpac | E-301 / E-302 | 15 / 20 °C | `cooling_water` | `refrigeration` |
| salt_crystal | R-101 | 21,9 °C | `cooling_water` | `refrigeration` |
| ammonia | E-102 | 30 °C | `cooling_water` | `refrigeration` |
| solvent_rec | E-102 (condensador) | 30 °C | `cooling_water` | `refrigeration` |

acetic T-101 baja de MP a LP: su salida queda bajo 148,8 °C y la T media la
ponía en MP.

## Interenfriadores (2026-12-25)

Mismo PR, commit aparte (auditoría 3, hallazgo 10). Pruebas en
`tests/test_interenfriadores.py`.

El solver comprime por etapas y enfría el gas entre ellas hasta la T de
succión (`compressor_thermo`, `Q_intercool`); ese calor entraba en el
balance del compresor pero no se cobraba ni los interenfriadores tenían
CAPEX. Ahora `equipment_sizing.intercooler_units` los describe (n = etapas
− 1, cada uno con Q/n), `compute_utilities_from_duties` cobra su agua
(fila «K-101 (interenfriadores ×3)»), `aggregate_utility_demand` la suma a
la demanda de la torre y `capex.intercooler_cost` los costea (en
`compute_fci` y como columnas «Intercoolers …» al final de la fila del
compresor en `collect_equipment_rows`, que sigue con una fila por bloque).

Supuestos (sin fuente verificada en el repo):

- Servicio: agua de enfriamiento. El solver enfría hasta la T de succión,
  25 °C en casi todos los ejemplos, bajo el suministro de 30 °C: con la
  regla de factibilidad sería refrigeración, que no es lo habitual en un
  interenfriador. Queda como pregunta.
- Área: gas de la T de descarga a max(T_succión, 35 °C) contra agua de
  30 a 45 °C, U = 120 W/(m²·K) (gas sensible contra líquido,
  `u_typical_by_service`).
- Costo: «Heat exch. — floating head» con la presión y el material del
  compresor; bajo S_min = 10 m² se costea en el mínimo (cota superior),
  porque la cuadrática en log de Turton extrapolada hacia áreas chicas
  sube el costo (smr_eq: 2,4 m² salía más caro que 38 m²).

| Ejemplo | Compresor | Etapas − 1 | Q total kW | T descarga °C | Área c/u m² | CBM total USD |
|---|---|---|---|---|---|---|
| methanol | K-101 | 3 | 529,4 | 169,6 | 39,5 | 794 847 |
| industrial | K-101 | 3 | 1 906,6 | 169,0 | 142,9 | 1 237 341 |
| ammonia | K-101 | 3 | 594,5 | 209,3 | 36,2 | 861 395 |
| gas_expander | K-101 | 1 | 571,5 | 171,4 | 126,7 | 187 758 |
| hda_full | K-102 | 2 | 354,9 | 177,0 | 38,1 | 267 337 |
| haber_rec | K-101 | 3 | 61,9 | 216,9 | 3,6 (→ 10) | 901 581 |
| hda | K-101 | 2 | 62,7 | 167,5 | 7,1 (→ 10) | 274 561 |
| smr_eq | K-101 | 2 | 16,0 | 129,7 | 2,4 (→ 10) | 274 561 |
| talara | K-101, K-VAC, K-H2-BOOST | 2, 1, 1 | 79,1; 0,6; 96,5 | 122–221 | 12,5; 0,5; 21,8 | 645 961 |
| hno3 | K-101, K-401 | 1, 1 | 42,4; 16,9 | 119; 192 | 13,8; 3,4 | 257 035 |
| ldpe | K-101…K-103 | 1 c/u | 5,4; 7,2; 4,0 | 105–127 | < 10 | 456 995 |
| quimpac | K-301 | 1 | 0,8 | 99,2 | 0,5 (→ 10, titanio) | 565 669 |
| acetic | K-101 | 2 | 9,1 | 177,7 | 1,0 (→ 10) | 280 620 |
| ethylene_crk | K-101 | 1 | 5,5 | 114,7 | 1,5 (→ 10) | 132 911 |
| air_sep | K-101 | 1 | 3,7 | 138,8 | 1,0 (→ 10) | 131 448 |

methanol: 264 988 t/año de agua sin HI (105 995 t con HI×0,40, 31 799
USD/año), como estimó la auditoría.

### Antes y después (servicios PFD-util, USD/año)

Base: esta rama con los hornos ya a combustible (sobre main). Columnas:
antes, con servicio factible, y con interenfriadores.

| Ejemplo | Antes | Factible | + interenfriadores |
|---|---|---|---|
| hda | 227 496 | 238 558 | 242 323 |
| methanol | 784 731 | 788 534 | 820 333 |
| ammonia | 758 470 | 1 041 040 | 1 076 748 |
| cdu | 629 851 | 728 015 | 728 015 |
| smr_eq | 168 984 | 168 984 | 169 944 |
| haber_rec | 99 732 | 99 732 | 103 451 |
| hda_full | 1 847 500 | 1 847 500 | 1 868 816 |
| industrial | 2 550 984 | 2 550 984 | 2 665 509 |
| quimpac | 13 530 | 16 420 | 16 468 |
| hno3 | 455 121 | 443 795 | 447 359 |
| talara | 8 141 642 | 8 130 517 | 8 141 099 |
| pasteurizer | 1 535 | 5 215 | 5 215 |
| bread | 4 257 | 5 536 | 5 536 |
| leche_gloria | 63 757 | 70 663 | 70 663 |
| acetic | 23 671 | 24 198 | 24 746 |
| ldpe | 37 596 | 40 618 | 41 618 |
| urea | 29 270 | 45 281 | 45 281 |
| ethylene_crk | 48 828 | 45 292 | 45 621 |
| air_sep | 6 601 | 6 601 | 6 824 |
| salt_crystal | 23 249 | 61 573 | 61 573 |
| gas_expander | 1 383 828 | 1 383 828 | 1 418 160 |
| solvent_rec | 114 301 | 555 217 | 555 217 |

Capturas `docs/capturas/hornos_factible_{capex,opex}_{antes,despues}_*`
(methanol: vapor HP en E-101, agua de los interenfriadores y su CAPEX):
intercambiadores 4 → 7, ISBL 5,21 → 6,00 M USD, NPV 10,6 → 9,0 M USD,
TIR 30,6 → 25,6 %; sigue «Viable».

### Goldens

Solo cambia `ISBL`, en 16 ejemplos; ningún estado, duty ni balance.
Regenerado con `export_examples.py` sobre `main` con #194–#198 (hda, hda_full, hno3 y talara parten del ISBL de ese main).

| Ejemplo | ISBL antes | ISBL después | Por qué |
|---|---|---|---|
| acetic | 2 926 337,82 | 3 206 957,80 | interenfriadores |
| air_sep | 2 269 553,86 | 2 401 001,95 | interenfriadores |
| ammonia | 7 381 938,38 | 8 243 333,13 | interenfriadores |
| ethylene_crk | 6 481 020,91 | 6 613 931,59 | interenfriadores |
| gas_expander | 4 176 845,51 | 4 364 603,48 | interenfriadores |
| haber_rec | 13 483 209,59 | 14 384 790,88 | interenfriadores |
| hda | 9 650 113,32 | 9 924 674,53 | interenfriadores |
| hda_full | 28 833 101,45 | 29 100 438,72 | interenfriadores |
| hno3 | 10 568 549,12 | 10 825 584,88 | interenfriadores |
| industrial | 244 101 849,71 | 245 339 190,48 | interenfriadores |
| ldpe | 4 361 120,48 | 4 818 114,47 | interenfriadores |
| methanol | 5 206 941,66 | 6 001 788,92 | interenfriadores |
| quimpac | 48 298 169,66 | 48 863 838,24 | interenfriadores |
| smr_eq | 9 564 627,81 | 9 839 189,01 | interenfriadores |
| solvent_rec | 1 230 604,84 | 1 195 777,97 | E-102 pasa a refrigerante (servicio factible) |
| talara | 50 010 299,05 | 50 656 260,05 | interenfriadores |

### Lo que queda para Karma

- Acercamientos mínimos (10 K vapor, 5 K agua): supuestos; ¿se adopta una
  fuente con página?
- Un enfriador que baja de 500 a 30 °C (ammonia E-102) o un condensador a
  30 °C (solvent_rec E-102) paga **todo** su duty como refrigeración,
  aunque solo el tramo bajo 35 °C lo necesite. ¿Se parte el cobro (CW
  hasta 35 °C y refrigeración el resto) o se pide al ejemplo dos equipos?
- Agua helada: no existe en `UTILITIES`; leche_gloria y pasteurizer enfrían
  a 4 °C con el refrigerante genérico (8 USD/t). ¿Se agrega un servicio de
  agua helada con precio y fuente?
- Interenfriadores: ¿agua de enfriamiento aunque el solver enfríe a 25 °C,
  o se cambia el solver para enfriar a 35–40 °C entre etapas?
