# A2.3 — Diseño: líquido de agua pura (condensado, BFW, agua de enfriamiento) por IF97

**Estado:** documento de diseño para que Karma decida. Al medir no se
cambió ningún archivo del repo. **Fecha:** 2026-12-25. **Base medida:** `main` en eda2553
(66 ejemplos).

**Cómo se midió.** Scripts en `tools/diseno/`, ejecutados desde la raíz de
un checkout de `main` (eda2553) con
`PYTHONPATH=. QT_QPA_PLATFORM=offscreen python tools/diseno/<script> …`.
Los resultados en JSON están en `outputs/diseno_a2_3_static.json` y
`outputs/diseno_a2_3_proto.json` (en el texto, `a23_static.json` y
`a23_proto.json`):

| Script | Qué hace | Resultado |
|---|---|---|
| `a23_static.py` | Resuelve los 66 ejemplos con el solver actual y, **después**, evalúa la h de cada corriente líquida de agua pura con las dos formas: modelo actual (`stream_enthalpy._liquid_enthalpy`) e IF97 región 1 | `a23_static.json`: 106 corrientes en 22 ejemplos |
| `a23_proto.py` | Prototipo **en memoria**: reemplaza en tiempo de ejecución la línea de la rama líquida de `_specific_stream_enthalpy` (no se escribe ningún archivo), resuelve cada ejemplo con y sin el cambio y compara el golden (`export_examples.golden`) | `a23_proto.json`: 20 de 66 ejemplos cambian alguna clave; ningún `overall_status` cambia |
| `a23_pumps.py` | Bombas, válvulas y recipientes con ΔP sobre agua pura líquida: trabajo del solver frente a ṁ·Δh de IF97 | tabla de la §4 |
| `a23_warn.py` | Avisos que aparecen o desaparecen con el prototipo | solo cambia el número del aviso que ya tenía `boiler_ft` |

Fuente de IF97: IAPWS R7-97(2012), región 1, ec. (7), con las Tablas 2 y 3
para h = f(p, T), tal como está implementada en `steam_tables.py`
(verificada 44/44 en `gate_steam_tables.py`). La relación
(∂h/∂p)_T = v·(1 − T·α) es termodinámica general (Smith, Van Ness y Abbott,
7.ª ed., cap. 6; **de memoria**).

---

## 1. Qué falla hoy

`stream_enthalpy._specific_stream_enthalpy` (`stream_enthalpy.py:393`)
evalúa la parte líquida de **toda** corriente, incluida el agua pura, con
`_liquid_enthalpy` (`:414`): Cp(T) integrado desde 25 °C, sin término de
presión. El vapor de agua pura ya va por IF97 (`:396-397`, `:606-634`).
Esto deja tres errores:

**a) El salto de fase no es h_fg de IF97.** Error e = h_f,IF97(T) − H_REF −
h_líquido,modelo(T), medido sobre el líquido saturado:

| T [°C] | 50 | 80 | 105 | 150 | 180 | 233,85 | 250 | 275,6 | 300 | 340 |
|---|---|---|---|---|---|---|---|---|---|---|
| p_sat [bar] | 0,124 | 0,474 | 1,209 | 4,76 | 10,03 | 30,0 | 39,8 | 60,0 | 85,9 | 146 |
| e [kJ/kg] | 0,12 | 0,36 | 0,55 | 1,14 | 1,96 | 4,30 | 5,01 | 5,86 | 6,54 | 14,5 |
| e / Δh sensible | 0,12 % | 0,16 % | 0,16 % | 0,22 % | 0,30 % | 0,48 % | 0,51 % | 0,53 % | 0,53 % | 0,97 % |

A 60 bar coincide con la tabla de `docs/A2_IF97_SOLVER.md` (5,86 kJ/kg,
0,37 % de h_fg). Sus efectos visibles: el β de flash de las trampas queda
debajo del de IF97 (`docs/A3_TRAMPA_FLASH.md`), la purga de la caldera vale
674,5 kJ/kg frente a 676,6 (`docs/A3_PURGA_ECONOMIZADOR.md`), y el Δh de los
servicios de vapor de A2.6 lleva +1,3 a +5,1 kJ/kg.

**b) La presión no entra en la h del líquido.** Comprimir agua a T constante
sube h en v·(1 − T·α)·Δp:

| T [°C] | 5 bar | 10 bar | 30 bar | 60 bar | 100 bar |
|---|---|---|---|---|---|
| 30 | 0,45 | 0,91 | 2,73 | 5,46 | 9,09 kJ/kg |
| 80 | 0,36 | 0,76 | 2,35 | 4,74 | 7,92 |
| 105 | 0,28 | 0,65 | 2,13 | 4,35 | 7,32 |

(h(p, T) − h_f(T) por IF97.) Como la bomba deja T_sal = T_ent
(`flowsheet_solver.py:1772-1776`) y su duty es W = ṁ·Δp/(ρ·η)
(`:3825-3840`), **todo el trabajo de la bomba queda como desbalance de
energía** del bloque. El mismo mecanismo, en líquidos que no son agua, da
los desbalances de 4,9 y 11,7 kW de P-101 en `feed_effluent` y `hen` tras
D3.2 (tolueno y benceno; fuera del alcance de A2.3).

**c) Las válvulas de líquido no calientan.** Una válvula es isentálpica: con
h independiente de p, la T no cambia al estrangular. Con IF97 sube unos
0,24 K por cada 11 bar a 25 °C (efecto Joule-Thomson del agua líquida).

---

## 2. Cuánto cambia h en los ejemplos (medición estática)

106 corrientes líquidas de agua pura en 22 ejemplos (`a23_static.json`).
Δh = h_IF97 − h_modelo en la base del solver; ΔH = (1 − β)·ṁ·Δh.

| Grupo | Ejemplos | Δh típico [kJ/kg] | Σ\|ΔH\| [kW] |
|---|---|---|---|
| Agua de enfriamiento como corriente del diagrama | industrial (S-CW-*), cooling, cw_loop, cw_natural | 0,09–0,51 (casi todo presión) | 228; 24,9; 3,0; 132 |
| BFW y condensado a presión | industrial (BFW 30 bar: 2,71; condensado a 233,8 °C: 4,30), boiler_ft (1,20), lazo_vapor_lacteo (0,51–2,11), rankine y nuclear (S-HP a 60 bar: 5,47), talara, hno3, smr_eq (condensado a 25 bar: 2,26) | 0,5–5,5 | ≤ 5 por ejemplo, salvo industrial |
| Agua de alimentación a 25 °C y 1 atm | quimpac, sulfuric, chloralkali_hcl, agitated_blend, bypass, water_treat, decanter, solvent_rec, hydraulic | 0,091 (cero de IF97 a 1 atm) a 0,37 (4 bar) | < 6 |

La mayor parte de las Σ\|ΔH\| grandes son el desfase constante de la
presión sobre caudales de agua de enfriamiento muy grandes (120 a 178 kg/s).
No cambian ningún duty: entrada y salida del mismo intercambiador se
desplazan casi lo mismo.

---

## 3. Opciones de implementación

### 3.1 Dónde engancharlo

| | Opción | Descripción | Evaluación |
|---|---|---|---|
| **E1** | Rama líquida del agua pura en `_specific_stream_enthalpy` (`stream_enthalpy.py:393`), simétrica a la del vapor (`:396-397`) | Si `pure_water` y la especie es agua: `hl = h_IF97,R1(p_ef,L, T) − H_REF`, con **p_ef,L = max(p, p_sat(T))**. Sin presión: líquido saturado a T. Fuera de 0–350 °C (región 3) o con `delta_h_vap_override`: modelo actual. Función nueva `water_liquid_enthalpy_if97_kJ_kg(T, p)` con `lru_cache`, como `_if97_vapor_h` | Un solo punto. Mismo criterio de agua pura (≤ 1 ppm) y mismo desfase que A2.1. Es lo que mide el prototipo. **Recomendada.** |
| E2 | Corrección aditiva: h_modelo + [h_IF97(p, T) − h_IF97,sat(T)] (solo el término de presión) | Cierra bombas y válvulas, pero no el error e del salto de fase (a) | A medias. No se recomienda. |
| E3 | Corregir solo el salto de fase: anclar el vapor al líquido del modelo | Ya se probó y descartó en A2.1: mete 5,9 kJ/kg (0,5 %) de error en el Δh isentrópico de rankine | Descartada. |

Detalles de E1:

- **p_ef,L = max(p, p_sat(T))** es el espejo de la regla del vapor (p_ef =
  min(p, p_sat(T))). Un líquido rotulado bajo su presión de vapor (S-bfw de
  boiler_ft, 105 °C a 1,013 bar) se evalúa como líquido saturado a T. Así h
  es continua en T y en p al cruzar la saturación, y la mezcla bifásica de
  agua pura queda (1 − β)·h_f + β·h_g, IF97 exacta.
- **Sin presión** (`specific_enthalpy_kJ_kg` sin `pressure_bar`): líquido
  saturado a T. Esto hace que a 25 °C sin presión h = 0 exacto, porque
  H_REF = h_f(25 °C). Así no se mueven las referencias de reacción de
  `reactor_calorics.py:29` (agua líquida a 25 °C sin presión).
- `temperature_for_enthalpy` (`:660`) no necesita cambios: h_L(T) a p fija
  es monótona en la región 1. `_if97_superheat_floor_C` (`:637`) solo
  actúa en vapor.

### 3.2 Cómo mantener la referencia H_REF

| | Opción | Efecto |
|---|---|---|
| **R1** | Mantener H_REF = h_f,IF97(25 °C) saturado = 104,838 kJ/kg (A2.1) | El vapor no se mueve: los 16 goldens de A2.1 quedan iguales. El líquido a 25 °C y 1 atm vale +0,091 kJ/kg y no 0, porque la presión sí cuenta ahora. **Recomendada.** |
| R2 | Pasar el cero a h_IF97(25 °C, 1,01325 bar) = 104,929 | El agua de alimentación a 1 atm queda en 0 exacto, pero todo el vapor baja 0,091 kJ/kg: se mueven otra vez los 16 ejemplos de A2.1 sin ganancia física |
| R3 | Desfases distintos para líquido y vapor | Rompe h_fg exacta (0,09 kJ/kg). Descartada. |

### 3.3 Agua de enfriamiento

Con E1, el agua de enfriamiento que es corriente del diagrama (industrial,
cooling, cw_loop, cw_natural) pasa a IF97 como cualquier líquido de agua
pura. Sus duties apenas cambian: el Cp del modelo yerra ≤ 0,16 % entre 25 y
80 °C, y entrada y salida del intercambiador están a casi la misma presión.
Lo que sí cambia son los caudales que el solver despeja por Δh (S-CW de
industrial +0,17 %) y los desbalances de las bombas (§4).

El servicio `cooling_water` de `equipment_ports` (63 kJ/kg = 4,18 × 15 K)
**no** pasa por `stream_enthalpy` y no cambia. Los ejemplos que solo usan
el servicio no se mueven. Por eso el roadmap exagera cuando dice que se
moverían «todos los ejemplos con agua de enfriamiento»: se mueven 20, y
solo 4 por agua de enfriamiento.

Hay que pasar la presión en `cooling_tower.py:34` (`_h(comp, T, phase)` sin
presión). Sin ella, la torre evalúa su agua saturada y la corriente a su
presión, y la diferencia (0,1–0,4 kJ/kg) se ve como un cambio de purga
(−0,06 % en cw_loop en el prototipo).

### 3.4 Mezclas

Sin cambio: con más de 1 ppm de otra especie la corriente sigue con el
modelo de Cp. En el borde aparece un salto del tamaño de e(T) más el
término de presión (0,09 kJ/kg a 25 °C y 1 atm; ~1 kJ/kg a 80 °C y 8 bar).
Un mezclador que junta agua pura con una mezcla lo absorbe como un cambio de
T de salida. Medido en el prototipo: quimpac y chloralkali_hcl +0,0036 K,
talara +0,019 K. Es la misma limitación que A2.4 tiene para el vapor (agua
pura real frente a mezcla ideal), en una escala 100 veces menor.

---

## 4. Máquinas y equipos pasivos

`a23_pumps.py`, bombas y válvulas sobre agua pura líquida (W = duty del
solver; «resto» = W − ṁ·Δh_IF97 con T_sal = T_ent):

| Ejemplo | Bloque | Δp [bar] | W [kW] | ṁ·Δh IF97 [kW] | Resto [kW] | ΔT que cerraría el balance [K] |
|---|---|---|---|---|---|---|
| industrial | P-301 (BFW) | 1 → 30 | 2,589 | 1,444 | 1,145 | 0,44 |
| industrial | P-302 (CW) | 5 → 5,5 | 8,101 | 5,477 | 2,624 | 0,005 |
| industrial | PCV-306 (T fijada a ambos lados) | 30 → 1 | 0 | −1,317 | 1,317 | 0,54 |
| boiler_ft | P-101 | 1 → 10 | 3,753 | 1,858 | 1,895 | 0,16 |
| cooling | P-101 | 1 → 3,5 | 9,768 | 6,237 | 3,531 | 0,030 |
| cw_natural | P-302 | 1 → 3 | 48,52 | 31,22 | 17,31 | 0,023 |
| cw_natural | PSV-301 (T libre) | 12 → 1 | 0 | −0,029 | 0,029 | 0,24 |
| talara | P-102 | 1 → 8 | 0,787 | 0,441 | 0,346 | 0,10 |
| rankine, nuclear | P-101 (T fijada 25 → 30 °C en el JSON) | 1 → 60 | 0,025 | 0,083 | −0,058 | −4,4 |
| hydraulic | P-101 (T fijada 25 → 26 °C) | 1 → 4,8 | 0,081 | 0,718 | −0,638 | −0,96 |

(24 equipos en total; el resto, en la salida del script.)

| | Opción para la bomba | Efecto |
|---|---|---|
| P1 | Dejar T_sal = T_ent (como hoy) | Con E1 la h ya sube v·(1 − Tα)·Δp. El desbalance de la bomba baja al resto de la tabla, cerca del (1 − η) del trabajo: −34 a −69 % en `max_energy_imbalance` de bypass, agitated_blend, cooling, cw_loop y cw_natural. |
| **P2** | Para agua pura con IF97, T_sal por balance: h_sal = h_ent + W/ṁ (invertir con `temperature_for_enthalpy`) en la rama de bombas (`flowsheet_solver.py:1772-1776`) | Cierre exacto. La T sube 0,005–0,44 K (fricción del rodete). Mueve los hashes de T de cada bomba de agua con T de salida libre. **Recomendada**, porque es lo que pide la tarea («el trabajo de bombas no se traduce en entalpía»). |
| P2′ | P2 para todo líquido | En líquidos con el modelo de Cp sin presión, todo W/ṁ se volvería calor sensible: el ΔT queda sobrestimado (poco). Mueve `feed_effluent`, `hen` y otros fuera del alcance de A2.3. Mejor como tarea aparte. |

**Válvulas y equipos pasivos.** Las válvulas con T de salida libre ya
invierten h: con E1 se calientan como manda la física (PSV-301 de cw_natural
25,00 → 25,24 °C). Si la T de salida está **fijada**, aparece un duty
espurio de −ṁ·v·(1 − Tα)·Δp. Medidos en el prototipo:

- PCV-306 de industrial: −1,32 kW;
- T-101 de hydraulic: −0,004 kW;
- F-101 de water_treat: +0,004 kW;
- SP-103 de lazo_vapor_lacteo: +0,027 kW.

Arreglo: liberar esas T (dato de ejemplo), o aceptarlas como el aviso de
«duty espurio en equipo pasivo» que ya existe.

**Turbina** (`steam_expander.py:49`, `_h_liquid_model` sin presión): con E1
y «sin presión = saturado», el h_f de la salida húmeda pasa a ser h_f de
IF97 exacto. El título de salida se mueve en el sexto decimal (rankine
0,932396 → 0,932399). Hay que actualizar el docstring de `steam_expander`,
que dice que el líquido conserva el modelo de Cp.

**Servicios de vapor (A2.6, `steam_utilities.py:78-79`)** ya pasan la
presión: su Δh pasa a ser h_g − h_f de IF97 exacto, y desaparece el
+1,3/+2,3/+5,1 kJ/kg que A2.6 documentó. Las pruebas de A2.6 comparan con
IF97 al 0,4 % y con la h del solver de forma exacta: siguen pasando. El
OPEX de vapor cambia entre −0,06 y −0,30 %, fuera del golden.

---

## 5. Goldens que se moverían (prototipo E1 + R1 + P1)

20 de 66 ejemplos, **ningún cambio de `overall_status`**. La fórmula de h
del vapor de agua pura y de las mezclas no cambia; sus h solo se mueven
cuando cambia su T o su caudal aguas abajo. Con P2 se agregarían cambios en
`hash_temperature` de los ejemplos con bombas de agua de T libre (industrial,
talara, lazo_vapor_lacteo, boiler_ft, bypass, agitated_blend, cw_loop,
cw_natural), y los `max_energy_imbalance` de bombas bajarían a ~0.

| Ejemplo | Claves | Lo principal |
|---|---|---|
| industrial | 6 | Caudal de vapor MP y BFW +0,22–0,24 % (el condensado a 233,8 °C sube 4,3 kJ/kg: h_fg efectiva menor); CW +0,17 %; F-301 +1,90 kW, E-304 −5,49, E-306 −1,83, PCV-306 −1,32; sum_duty −0,18 %; ISBL +7 USD |
| lazo_vapor_lacteo | 10 | β de las trampas (sum_abs_vapor_fraction +0,15 %); caudales del cabezal ±0,1 %; B-101 −0,05 kW; **max_mass_imbalance 0 → 3,2e-4 en DSH-101** (ver riesgos); max_energy_imbalance −43 % |
| cw_natural | 8 | E-303 −2,48 kW; S-alivio +0,24 K; caudales −0,003 %; ISBL +0,01 % |
| cw_loop | 5 | T de retorno −0,026 K; purga −0,06 % (por `cooling_tower.py` sin presión) |
| steam_turbine | 5 | S-vapor-LP +0,009 K; TB-101 +0,03 kW |
| talara | 4 | E-DESAL −0,76 kW, V-SYNGAS-AGUA +0,42 kW |
| rankine, nuclear | 4 c/u | Caldera −0,017 kW (el BFW a 60 bar entra 5,47 kJ/kg más arriba); sum_duty −5,8 / −6,4 % (es una suma pequeña de duties con signo); título +3e-6 |
| quimpac, chloralkali_hcl, cooling, agitated_blend | 3 | Mezclador +0,004 K; CT-101 −1,75 kW; ISBL de cooling +0,05 % |
| hydraulic, bypass, boiler_ft | 2 | Desbalance de bombas −10 % a −69 %; ISBL de boiler_ft +0,013 % (S de caldera por Δh de corrientes) |
| smr_eq, hno3, sulfuric, air_sep, water_treat | 1 | sum_duty en el 4.º o 5.º decimal |

El detalle por bloque y corriente está en `a23_proto.json`.

---

## 6. Riesgos

1. **DSH-101 de `lazo_vapor_lacteo` deja un desbalance de masa de 3,2e-4**
   con el prototipo (entra 732,72 y sale 732,49 t/a). Hay que revisar el
   orden del cálculo en `steam_station.solve_desuperheaters`: el agua de
   atemperación se despeja con h de corrientes cuya presión puede llegar
   tarde en la iteración. Antes de mergear: prueba que exija desbalance de
   masa 0 en DSH-101.
2. **Duties espurios en equipos pasivos con T fijada a ambos lados** (§4).
   Cuatro casos, el mayor de −1,32 kW (PCV-306). Decidir si se liberan las T
   en esos JSON.
3. **Sitios que evalúan agua líquida sin presión:** `cooling_tower.py:34`
   (hay que pasar la presión), `steam_expander.py:49` (bien con «saturado»),
   `reactor_calorics.py:29` (bien: 0 exacto a 25 °C) y
   `boiler_blowdown.py:314` (pasa 1,013 bar: el h_ref sube 0,091 kJ/kg).
   Un sitio que se olvide da diferencias de 0,1–5 kJ/kg difíciles de ver.
4. **Pruebas que fijan el modelo actual:** `tests/test_water_if97.py:62-74`
   (el salto de fase es h_fg + e, que ahora debe ser h_fg exacto) y
   `:139-141` (el líquido no cambia). Hay que reescribirlas, no relajarlas.
   También hay números citados en `docs/A3_TRAMPA_FLASH.md` y
   `docs/A3_PURGA_ECONOMIZADOR.md` que cambian.
5. **Borde de dominio:** sobre 350 °C (región 3, no implementada) el
   líquido vuelve al modelo con un salto de hasta ~14 kJ/kg (e a 340 °C).
   Ningún ejemplo tiene agua líquida sobre 234 °C, pero el salto debe quedar
   documentado y con aviso.
6. **Borde de 1 ppm** (§3.4): una traza que cruce el umbral salta e(T, p).
   Es el mismo comportamiento que ya tiene el vapor desde A2.1.
7. **Costo:** una evaluación de región 1 por cada h de agua líquida.
   Mitigación: `lru_cache` como en `_if97_vapor_h`. En el prototipo, el
   barrido de 66 ejemplos ×2 no se notó más lento (no se cronometró aparte).

---

## 7. Recomendación

**E1 + R1 + P2, con `cooling_tower.py` pasando presión, en un PR**:

- rama líquida IF97 del agua pura en `_specific_stream_enthalpy`, con
  p_ef,L = max(p, p_sat(T)) y líquido saturado sin presión;
- H_REF sin cambio;
- bomba de agua pura con T_sal por balance;
- la presión pasada en la torre.

Mueve 20 goldens (§5), todos con una explicación física de una línea, sin
cambiar ningún estado. Cierra el error e (h_vapor − h_líquido = h_fg de
IF97 exacto a toda presión hasta 350 °C) y hace que el trabajo de las
bombas de agua pase a la entalpía.

Condiciones antes de mergear:

1. resolver el desbalance de masa de DSH-101 (riesgo 1);
2. decidir los 4 equipos pasivos con T fijada (riesgo 2);
3. reescribir las pruebas de `test_water_if97.py` contra IF97 puro.

P2′ (bombas de cualquier líquido) y la hidráulica con IF97 (pregunta de
A2.5 en la §8 del roadmap) quedan fuera, como tareas aparte.
