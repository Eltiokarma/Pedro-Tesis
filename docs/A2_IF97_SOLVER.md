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
- `equipment_sizing.DH_STEAM_KJ_KG = 2100` y el 2200 kJ/kg de
  `flowsheet_export` (dimensionamiento de calderas y servicios) no usan
  IF97. Subtarea A2.6.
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

