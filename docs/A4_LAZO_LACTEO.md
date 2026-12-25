# A4 — Lazo de vapor de la planta láctea piloto

Ejemplo `lazo_vapor_lacteo` (`data/examples/lazo_vapor_lacteo.json`, en el
menú dentro de «Alimentaria y bioproceso»). Es el lazo de vapor completo que
alimenta a los seis usuarios de calor de `leche_gloria`: cuatro
intercambiadores y, desde el PR #196 (§9), los dos evaporadores
EV-101 y EV-102. Vapor y condensado cierran entre sí: caldera con purga y
economizador, cabezales HP, MP y LP, usuarios, trampas con mirillas, tanque
flash, retorno, desaireador con makeup, bomba de alimentación y vuelta a la
caldera. El ejemplo no tiene errores ni advertencias propias del lazo;
sale `warning` solo por el aviso de fase de «S-concentrado intermedio»
(55 °C, 0,157 bar, +0,10 K de la saturación), que hereda de `leche_gloria`
desde el PR #195 (masa molar de los sólidos, `docs/MASA_MOLAR_SOLIDOS.md`).
Qué hacer con S-mid y esta corriente es la pregunta pendiente de la §8 del
ROADMAP sobre propiedades incompletas (propuesta del PR #195): se decide
para los dos ejemplos a la vez.

**Clase** (`docs/VERIFICACION_SOLVER_TRANSITORIO.md`): **adaptación
documentada**. Las cargas térmicas vienen del ejemplo `leche_gloria`
resuelto. Las presiones, fracciones y temperaturas del lazo son supuestos
declarados (§5). No hay una planta publicada que se reproduzca número por
número.

El JSON es la fuente de verdad. `tools/a4_lazo_lacteo.py` lo genera y deja
escrito cómo salieron sus números. Ese script calcula dos caudales con el
propio solver: la alimentación de la caldera y el makeup (§4). Calcula
también el caudal de humos, con un balance de combustión.

## 1. Diagrama

```
GENERACIÓN
  S-217 BFW ─→ E-108 economizador (humos 230 → 150 °C) ─→ B-101 caldera
  B-101 ─→ S-219 purga (5 %)
  B-101 ─→ SP-101 cabezal HP, 11,013 bar a, 184,1 °C
             ├─→ PSV-101 (ajuste 13,0 bar a)
             ├─→ E-107 UHT
             ├─→ PRV-101 ─→ SP-102 cabezal MP, 5,013 bar a
             │                ├─→ E-102 leche estandarizada
             │                └─→ PSV-102 (7,0 bar a)
             └─→ PRV-102 ─→ MX-101 ←── revaporizado de V-201 (SP-202)
                              └─→ DSH-101 ←── agua de SP-104
                                    └─→ SP-103 cabezal LP, 2,013 bar a, 125,4 °C
                                          ├─→ E-101 leche cruda
                                          ├─→ E-104 crema
                                          ├─→ SP-105 ramal de evaporadores
                                          │     ├─→ EV-101 (steam_in)
                                          │     ├─→ EV-102 (steam_in)
                                          │     └─→ PSV-103 (3,0 bar a)
                                          └─→ DA-101 (vapor de calentamiento)
CONDENSADO
  E-107 ─→ ST-107 ─→ FG-107 ─┐
  E-102 ─→ ST-102 ─→ FG-102 ─┴─→ V-201 flash, 2,013 bar a
                                   ├─ vapor ─→ SP-202 ─→ MX-101 (LP)
                                   │                └─→ PSV-201 (3,0 bar a)
                                   └─ líquido ─→ MX-201
  E-101  ─→ ST-101   ─→ FG-101   ─┐
  E-104  ─→ ST-104   ─→ FG-104   ─┤
  EV-101 ─→ ST-EV101 ─→ FG-EV101 ─┤  (cond_out)
  EV-102 ─→ ST-EV102 ─→ FG-EV102 ─┴─→ V-202 receptor venteado, 1,013 bar a
                                   ├─ vapor ─→ S-205 venteo
                                   └─ líquido ─→ P-201 ─→ MX-201
  MX-201 ─→ SP-201 ─┬─ 80 % ─→ DA-101
                    └─ 20 % ─→ S-210 no retornado
AGUA DE ALIMENTACIÓN
  makeup 15 °C ─→ P-102 ─→ DA-101 (1,213 bar a) ─→ S-213 venteo
  DA-101 ─→ P-101 (13 bar a) ─→ SP-104 ─┬─→ agua al DSH-101
                                         └─→ S-217 ─→ E-108 ─→ B-101
PROCESO DE LOS EVAPORADORES (fuera del lazo de agua)
  leche descremada 40 °C ─→ P-305 ─→ EV-101 (0,157 bar a) ─→ vahos 55 °C
                                       └─→ EV-102 (0,123 bar a) ─→ vahos 50 °C
                                             └─→ concentrado 50 °C
```

En el lienzo (`docs/capturas/a4_lienzo_*.png`) los cabezales quedan a la
izquierda: HP arriba, MP al medio y LP abajo. Los usuarios forman una
columna. A su derecha van las trampas, las mirillas y los tanques, y abajo
el desaireador con el BFW. El vapor entra a cada usuario por la carcasa, por
la derecha, que es la convención de servicio del simulador. El condensado
sale por la izquierda. Por eso cada ramal de condensado cruza una vez el
ramal de vapor de su propio usuario. Hay otros cinco cruces, todos forzados
por la posición fija de los puertos: el revaporizado con el BFW; el agua del
DSH con el vapor al DA y con la línea MX-101 → DSH; y el retorno con el
makeup y con el BFW que va al economizador. Los tramos largos llevan waypoints. El resto lo rutea el lienzo.

Los evaporadores van en una fila al pie de los usuarios
(`docs/capturas/a4_evap_lienzo_*.png`). La alimentación entra por la
izquierda desde P-305. El vapor también entra por la izquierda, desde abajo,
por el ramal SP-105. El condensado sale por la derecha, recto a su trampa y
su mirilla. El concentrado de EV-101 pasa por encima de esa trampa hasta
EV-102. La fila agrega dos cruces: la línea de P-305 con la bajada de
SP-103 a SP-105, y el vapor de EV-102 con el retorno de la mirilla de
EV-101, que va por debajo de la fila hasta el receptor.

## 2. Corrientes (kg/h; el simulador muestra t/año = kg/h × 8,76)

| Corriente | kg/h | T (°C) | P (bar a) | Estado |
|---|---:|---:|---:|---|
| S-101 vapor de caldera | 812,326 | 184,12 | 11,013 | vapor saturado |
| S-219 purga | 42,754 | 184,12 | 11,013 | líquido saturado |
| S-103 a PRV-101 → S-105 cabezal MP | 7,306 | 165,85 | 5,013 | vapor (laminado isoentálpico) |
| S-104 a PRV-102 → S-107 | 753,791 | 155,68 | 2,013 | vapor |
| S-202 revaporizado al LP | 6,833 | 120,42 | 2,013 | vapor saturado |
| S-108 (PRV-102 + revaporizado) | 760,623 | 155,36 | 2,013 | vapor |
| S-216 agua al DSH | 20,943 | 105,09 | 13,0 | líquido |
| S-109 cabezal LP | 781,566 | 125,42 | 2,013 | vapor (T_sat + 5 K) |
| S-111 ramal de evaporadores (SP-105) | 661,705 | 125,42 | 2,013 | vapor |
| S-vapor E-107 (HP) | 51,229 | 184,12 | 11,013 | vapor |
| S-vapor E-102 (MP) | 7,306 | 165,85 | 5,013 | vapor |
| S-vapor E-101 (LP) | 71,991 | 125,42 | 2,013 | vapor |
| S-vapor E-104 (LP) | 6,350 | 125,42 | 2,013 | vapor |
| S-vapor EV-101 (LP) | 393,553 | 125,42 | 2,013 | vapor |
| S-vapor EV-102 (LP) | 268,152 | 125,42 | 2,013 | vapor |
| S-212 vapor al DA | 41,521 | 125,42 | 2,013 | vapor |
| S-descarga ST-107 = S-mirilla FG-107 | 51,229 | 120,42 | 2,013 | bifásica, x = 0,1247 |
| S-descarga ST-102 = S-mirilla FG-102 | 7,306 | 120,42 | 2,013 | bifásica, x = 0,0611 |
| S-descarga ST-101 = S-mirilla FG-101 | 71,991 | 99,97 | 1,013 | bifásica, x = 0,0383 |
| S-descarga ST-104 = S-mirilla FG-104 | 6,350 | 99,97 | 1,013 | bifásica, x = 0,0383 |
| S-descarga ST-EV101 = S-mirilla FG-EV101 | 393,553 | 99,97 | 1,013 | bifásica, x = 0,0383 |
| S-descarga ST-EV102 = S-mirilla FG-EV102 | 268,152 | 99,97 | 1,013 | bifásica, x = 0,0383 |
| S-204 líquido de V-201 | 51,703 | 120,42 | 2,013 | líquido |
| S-205 venteo de V-202 | 28,332 | 99,97 | 1,013 | vapor |
| S-206/S-207 líquido de V-202 (P-201) | 711,714 | 99,97 | 1,013 → 2,013 | líquido |
| S-208 retorno | 763,416 | 101,36 | 2,013 | líquido |
| S-209 retorno al DA (80 %) | 610,733 | 101,36 | 2,013 | líquido |
| S-210 condensado no retornado (20 %) | 152,683 | 101,36 | 2,013 | líquido |
| S-211 makeup → P-102 → S-211b al DA | 223,977 | 15,00 | 1,013 → 3,0 | líquido |
| S-213 venteo del DA | 0,208 | 105,09 | 1,213 | vapor |
| S-214 BFW | 876,023 | 105,09 | 1,213 | líquido saturado |
| S-217 alimentación de caldera | 855,080 | 105,09 | 13,0 | líquido |
| S-218 BFW precalentada | 855,080 | 126,35 | 13,0 | líquido |
| S-220 → S-221 humos | 841,380 | 230 → 150 | 1,05 | gas |
| Ramales y venteos de las 4 PSV | 0 | — | — | sin descarga en operación |

Lado de proceso (de `leche_gloria`):

| Usuario | Cabezal | Producto | kg/h | T (°C) | Duty (kW) |
|---|---|---|---:|---|---:|
| E-107 UHT (doble tubo) | HP | concentrado, 4 bar a | 320,51 | 50 → 140 | 28,480 |
| E-102 (placas) | MP | leche estandarizada | 125,57 | 40 → 72 | 4,346 |
| E-101 (placas) | LP | leche cruda | 1 139,27 | 4 → 40 | 44,244 |
| E-104 (placas) | LP | crema | 95,07 | 40 → 85 | 3,903 |
| EV-101 (1.er efecto) | LP | leche descremada → concentrado intermedio | 918,63 → 574,14 | 40 → 55, 0,157 bar a | 241,868 |
| EV-102 (2.º efecto) | LP | concentrado intermedio → concentrado | 574,14 → 320,51 | 55 → 50, 0,123 bar a | 164,800 |

Los evaporadores son los de `leche_gloria` tal cual: factor de
concentración 1,6 y 1,79136, presión de operación 0,157 y 0,123 bar a, y
vahos y concentrado a 55 y 50 °C. La alimentación es la leche descremada
que en `leche_gloria` va a EV-101 (S-desc-evap: 918,63 kg/h a 40 °C, con su
composición). Los vahos (344,49 y 253,64 kg/h) son agua de la leche y salen
del lazo hacia condensación, como en `leche_gloria`: no entran al balance de
agua del lazo. El concentrado de EV-102 sale como producto. Es el mismo
caudal y la misma composición con que el tanque de E-107 alimenta al UHT
(320,51 kg/h, agua 0,74). No se conectan en el lienzo para no cruzar la
planta de arriba abajo.

El calor de cada efecto es el que pide su balance de entalpía (vahos +
concentrado − alimentación). Coincide con el duty de `leche_gloria` al
kilovatio. Cada efecto toma vapor vivo del LP. Que los vahos de EV-101
calienten EV-102 (doble efecto) no está modelado: `leche_gloria` los manda
a condensación por separado, y la economía de vapor sale 0,88 y 0,95 kg de
vahos por kg de vapor, la de un efecto simple.

Cada producto y el makeup llegan de un tanque a 1,013 bar a y entran por
una bomba, que es la convención del repo (`tests/test_examples_start.py`).
Son P-307 (a 4 bar a, como en `leche_gloria`), P-302, P-301, P-304 y P-305
(a 2 bar a), y P-102 para el makeup (a 3 bar a). La T a la salida de cada bomba es la
del tanque: el bombeo calienta menos de 0,01 K y el modelo de líquido no lo
ve.

Cada usuario recibe el vapor que su duty pide: el par de servicio declarado
se dimensiona por energía. El vapor entra a la T del cabezal y sale como
líquido saturado a la P del cabezal. En los evaporadores es igual: el vapor
entra por `steam_in` y el condensado sale por `cond_out` (§9), con
m = Q / Δh. En el LP, Δh = 2 212,5 kJ/kg con las h del solver. IF97 puro da
2 211,8 kJ/kg; la diferencia está casi toda en la h del condensado, que el
solver toma del modelo de Cp del líquido (A2.3).

## 3. Balance de agua

makeup = purga + venteos + condensado no retornado

| Término | antes (4 usuarios) | ahora (6 usuarios) |
|---|---:|---:|
| Purga de caldera (S-219) | 7,015 | 42,754 |
| Venteo del receptor V-202 (S-205) | 2,999 | 28,332 |
| Venteo del desaireador (S-213) | 0,026 | 0,208 |
| Condensado no retornado (S-210) | 25,409 | 152,683 |
| Descarga de las PSV | 0 | 0 |
| **Pérdidas** | **35,449** | **223,977** |
| **Makeup (S-211)** | **35,450** | **223,977** |

(kg/h.) El cierre es de 1e-3 kg/h y lo pide `tests/test_a4_lazo_lacteo.py`;
los vahos de los evaporadores no cuentan, porque son agua de la leche. El
venteo de V-202 crece casi diez veces: los evaporadores mandan 661,7 kg/h de
condensado del LP al receptor atmosférico, y el 3,83 % revaporiza. Las PSV
no descargan: la presión de cada cabezal queda por debajo de su ajuste.
Todos los bloques cierran masa (`max_mass_imbalance` = 0 en el golden).

## 4. Balance de energía

| Entrada | kW | Salida | kW |
|---|---:|---|---:|
| Caldera B-101 (duty) | 510,816 | Calor a proceso (6 usuarios) | 487,641 |
| Economizador E-108 (humos → BFW) | 21,370 | (EV-101 241,868 + EV-102 164,800) | |
| Bombas del lazo P-101, P-201 y P-102 | 0,518 | Purga | 8,010 |
| | | Condensado no retornado | 13,549 |
| | | Venteo de V-202 | 20,231 |
| | | Venteo del DA | 0,149 |
| | | − makeup a 15 °C (H < 0 respecto de 25 °C) | 2,605 |
| **Total** | **532,704** | **Total** | **532,185** |

Antes de los evaporadores (4 usuarios): caldera 83,820 + economizador 3,502
+ bombas 0,085 = 87,407 kW de entrada y 87,322 kW de salida.

Las entalpías son las del solver (referencia 25 °C; vapor de agua pura por
IF97). La diferencia de 0,519 kW es el trabajo de las bombas del lazo. Ese
trabajo no sube la entalpía del líquido, porque el modelo de líquido es de
Cp y no tiene término de presión (A2.3, pendiente). Es el
`max_energy_imbalance` = 0,474 kW del golden, en P-101 (antes 0,080). Las
bombas de proceso (P-301, P-302, P-304 y P-307, 0,086 kW, y P-305, 0,034
kW) quedan del lado del producto y no entran a esta tabla. Cada bloque que
no es bomba cierra H_sal − H_ent − duty dentro de 0,1 kW; en las bombas la
h no cambia y el trabajo queda bajo 1 kW (test).

El calor que entrega el combustible es 510,82 + 21,37 = 532,19 kW. Por PCI
la caldera tiene η = 532,19 / (40,653 kg/h × 50,01 MJ/kg) = 94,2 % (igual
que antes: el exceso de aire y las T de humos no cambiaron). Es una
cota superior: no se modelan las pérdidas por la envolvente (§5). Este duty
lo calcula la caldera. Si A2.6 lo mueve, el script recalcula el caudal de
humos. Los tests no fijan el duty, solo exigen que cierre el balance.

### Por qué se declaran dos caudales

El solver estacionario no tiene los dos controles que cierran un sistema de
vapor real. El control de presión de la caldera fija su producción a lo que
pide el cabezal, y el control de nivel del desaireador repone lo que se
pierde. Por eso el ejemplo declara la alimentación de la caldera (S-217,
855,079603 kg/h; antes 140,302518) y el makeup (S-211, 223,976915 kg/h;
antes 35,449699). El script los calcula con Broyden sobre dos residuos,
resolviendo el flowsheet entero en cada paso:

1. Cabezal LP: S-109 = vapor a E-101 + vapor a E-104 + vapor a EV-101 +
   vapor a EV-102 + vapor al DA.
2. BFW: S-214 = agua que pide el DSH + alimentación.

Los dos residuos quedan en 1e-7 kg/h con los valores redondeados a 6
decimales. Si alguien cambia un usuario, tiene que volver a correr
`python tools/a4_lazo_lacteo.py`. Si no, el ejemplo sale en `error` por
desbalance de masa. Ese error es a propósito: no se tapa. Pregunta en la §8
del ROADMAP. (Otro frente trabaja en que el solver calcule estos dos
caudales solo; este PR no toca esa lógica y volvió a correr el script.)

## 5. Supuestos y fuentes

La red de la sesión no alcanza energy.gov, nrel.gov, spiraxsarco.com,
tlv.com ni iapws.org. Lo que se cita del U.S. DOE o de Spirax Sarco se cita
**de memoria, sin página**, y queda para cotejar con el PDF.

| Parámetro | Valor | Fuente o supuesto |
|---|---|---|
| Cargas de los usuarios (caudal, T, composición) | tabla §2 | `leche_gloria` resuelto (main 3ce6e0d; evaporadores y leche descremada, main 5a84443) |
| Evaporadores EV-101 / EV-102 | CF 1,6 / 1,79136; 0,157 / 0,123 bar a; vahos y concentrado a 55 / 50 °C | `leche_gloria` (los mismos bloques) |
| Vapor de los evaporadores | LP, T_sat + 5 K; condensado saturado a 2,013 bar a | supuesto: el cabezal más bajo alcanza (vahos a 55 °C); el vapor vivo en cada efecto no es doble efecto (§2) |
| Presión de caldera / cabezal HP | 10 bar g (11,013 bar a) | supuesto; mismo caso tipo de `docs/A3_PURGA_ECONOMIZADOR.md` |
| Cabezal MP | 4 bar g (151,9 °C sat.) | supuesto: E-102 calienta hasta 72 °C |
| Cabezal LP | 1 bar g (120,4 °C sat.) | supuesto: E-101 y E-104 calientan hasta 40 y 85 °C |
| E-107 en HP | 184,1 °C para llevar el producto a 140 °C | supuesto (el UHT necesita vapor sobre 140 °C) |
| Sobrecalentamiento del LP tras el DSH | T_sat + 5 K | supuesto, igual que A3.4 (`docs/A3_4_ESTACION_REDUCTORA.md`) |
| Laminado en las PRV | isoentálpico (IF97) | A3.4 |
| Purga de caldera | 5 % de la alimentación | supuesto dentro del 4–8 % típico (DOE, Steam Tip Sheet #9, **de memoria**) |
| Condensado no retornado | 20 % del retorno | supuesto (A5 lo convierte en escenario) |
| Makeup | 15 °C, desde tanque atmosférico | supuesto, igual que A3.5 |
| Desaireador | 0,2 bar g (1,213 bar a) | diseño típico según Spirax Sarco, como en A3.3 (**de memoria**) |
| Venteo del desaireador | 0,5 % del vapor | supuesto de A3.3 |
| Trampas | flotador; contrapresión = P del tanque que recibe | A3.1; tipo supuesto |
| Tanque flash V-201 | 2,013 bar a: revaporizado al LP | A3.2; P = cabezal LP |
| Receptor V-202 | atmosférico y venteado | supuesto: el condensado LP no tiene a dónde revaporizar |
| Bomba de condensado P-201 | descarga a 2,013 bar a | supuesto |
| Bombas de producto P-301/302/304/305/307 | 2 / 2 / 2 / 2 / 4 bar a | supuesto (4 bar a del UHT, de `leche_gloria`) |
| Bomba de makeup P-102 | de 1,013 a 3,0 bar a | supuesto |
| Bomba de BFW P-101 | descarga a 13 bar a | supuesto: 2 bar sobre la caldera para economizador y válvula |
| Ajuste de las PSV | 13,0 / 7,0 / 3,0 / 3,0 bar a | supuesto: 2 bar sobre la operación de cada lado |
| Capacidad de las PSV | 1000 / 200 / 1000 / 100 kg/h (antes 500 / 200 / 200 / 100) | supuesto (hoja del fabricante pendiente); la de caldera y la del LP se subieron para cubrir la producción con los evaporadores (812 y 782 kg/h) |
| Combustible | gas natural ≈ metano | supuesto |
| PCI del metano | 50,01 MJ/kg (802,3 kJ/mol / 16,043 g/mol) | ΔcH° del metano (NIST, **de memoria**) |
| Exceso de aire | 15 % | supuesto |
| Humos (combustión completa, aire 21/79 molar) | 73,0 % N₂, 13,3 % CO₂, 10,9 % H₂O, 2,9 % O₂ en masa; 20,70 kg/kg CH₄ | calculado en el script |
| Rocío de los humos | 57,3 °C = T_sat(y_H₂O·P) = T_sat(0,1673 × 1,05 bar) | calculado con IF97; sin azufre el rocío ácido es el del agua |
| Humos a la salida de la caldera / del economizador | 230 / 150 °C | supuesto (orden de DOE Tip Sheet #3, **de memoria**) |
| Caudal de humos | 841,38 kg/h (antes 138,05) | calculado: m_comb·PCI = Q_agua + m_comb·g·(h_gas(150 °C) − h_gas(25 °C)) |
| Pérdidas por envolvente de la caldera | no modeladas | supuesto: η 94,2 % es cota superior |
| Tamaño de costeo de cada equipo | el mínimo de la correlación de Turton | supuesto: la planta piloto queda por debajo de todos los rangos; el costo es una cota superior y no se extrapola (ISBL 3,45 M USD con los evaporadores, antes 2,10; sin significado de planta piloto) |

## 6. Ajustes del solver que trajo A4

Los tres primeros llevan test en `tests/test_a4_lazo_lacteo.py` y el cuarto
en `tests/test_a4_evaporador.py`. Ningún golden existente se movió (gate
66/66), salvo el de este ejemplo cuando entraron los evaporadores.

1. **Mirilla.** Faltaba el paso directo en energía (`_solve_energy_iteration`).
   La descarga bifásica de la trampa se invertía como líquido, y la mirilla
   mostraba agua a 184 °C y 2 bar. Ahora la salida copia T, fase y título
   de la entrada, como dice A3.8 (ΔP despreciable).
2. **Splitter activo en el lazo térmico final.** El retorno (SP-201, 80/20)
   depende del revaporizado, que se calcula tarde. La iteración de masa solo
   llena ceros y dejaba el splitter desbalanceado entre 5 y 7 %. Ahora, si
   un splitter activo queda con Σsal ≠ Σent por encima de la tolerancia de
   masa (≥ 0,5 %), se re-reparte. Bajo la tolerancia no se toca nada: por
   eso `hda_full`, `industrial` y `nested_recycle` no cambian.
3. **El lazo de vapor queda fuera de Wegstein.** Hay un SCC de agua pura que
   pasa por un desaireador activo: SP-104 → P-101 → DA-101 → SP-103 → DSH →
   MX-101 → PRV-102 → SP-101 → B-101 → E-108. Su caudal no sale de un tear.
   Lo fijan la demanda de los usuarios (`size_declared_hx_utilities`), el
   desaireador y el DSH, y las tres cosas se resuelven después del tearing.
   Wegstein colapsaba la semilla a 2e-6 y dejaba el ciclo «no convergido».
   Cuando convergía, lo hacía a caudales que la propagación posterior ya no
   corregía, porque solo llena ceros. El ciclo se exime como los lazos puros
   de servicio y el informe lo lista como «Lazo de vapor y condensado».
   El criterio es estrecho: el ciclo tiene que tener un desaireador activo y
   solo agua pura en sus corrientes internas. Si al final queda una
   corriente sin resolver o un bloque sin cerrar, lo reportan los chequeos
   de siempre.

4. **Ramal de cabezal pasivo** (PR #196, §9). SP-105 reparte
   el LP entre los dos evaporadores y la PSV-103. Sus salidas son todas
   demandas por entalpía o caudales fijados, y su entrada quedaba con el
   valor de la primera pasada (la iteración de masa solo llena ceros): el
   ejemplo salía en `error` con SP-103 y SP-105 desbalanceados 4,6 y
   5,4 %. Ahora `size_declared_hx_utilities`, que ya propagaba la demanda
   aguas arriba por bloques 1-1, la propaga también por un divisor pasivo
   (no `splitter_active`) cuyas salidas son todas demandas o fijadas: la
   entrada es la suma. Ningún otro golden se movió.

## 7. Qué no entra

- **El doble efecto.** Cada evaporador toma vapor vivo del LP; los vahos de
  EV-101 no calientan EV-102 (§2, §9).
- **La trampa fallada abierta** no se modela en el caso base. Otro frente
  trabaja en que esa fuga saque vapor del cabezal (§8, A3.1).
- **El `opex_extras` de `leche_gloria`** declara 15 000 t/año de vapor, sin
  fuente. Con los seis usuarios de calor de la planta, este lazo produce
  812,3 kg/h = **7 116 t/año** (antes 1 168 t/año sin los evaporadores): el
  47 % de lo declarado. Los evaporadores piden 661,7 kg/h = 5 797 t/año.
  El orden coincide con la estimación de `docs/LAZO_VAPOR_PILOTO_LACTEO.md`
  (7 217 a 7 643 t/año con Q / h_fg), que no tenía purga, venteos ni
  retorno. Los 7 884 t/año que faltan no tienen usuario en `leche_gloria`
  (CIP, pérdidas por las líneas y la envolvente, trampas falladas,
  arranques; nada de eso está modelado). Con doble efecto los evaporadores
  pedirían menos vapor, no más. No se toca `leche_gloria`: conciliarlo es
  pregunta de la §8 del ROADMAP.
- **V-202 no tiene PSV.** Es un receptor atmosférico venteado, y el venteo
  es su camino de alivio. Pregunta en la §8.

## 8. Pruebas

- `tests/test_a4_lazo_lacteo.py`, 9 tests:
  - estado `ok`, sin avisos y con 0 advertencias en el informe, salvo el
    aviso de fase de «S-concentrado intermedio» que el lazo hereda de
    `leche_gloria` con las masas molares de los sólidos (PR #195): con él
    sale `warning` y 1 advertencia, y el test no admite ninguna otra;
  - identidad del balance de agua (sin los vahos);
  - balance de energía de la caldera y de cada bloque (en las bombas, h
    sin cambio y trabajo bajo 1 kW);
  - topología de las PSV y las mirillas (seis trampas);
  - mirilla bifásica;
  - re-reparto de SP-201;
  - exención del tearing y sus dos casos negativos.
- `tests/test_ciclo4.py`: PRV, DSH, desaireador, mirilla, trampa, tanque
  flash y economizador salieron de la lista de equipos sin ejemplo.
- Gates:
  - `gate_examples.py` y `gate_examples.py --registry`: 66/66;
  - `gate_physical_examples.py`: 66/66;
  - `gate_component_balance.py` y `gate_steam_tables.py`.
- `tests/test_a4_evaporador.py`, 8 tests (§9).
- Capturas en `docs/capturas/a4_*.png`, en claro y oscuro: lienzo, informe
  e inspector de DA-101, ST-107 y FG-107. Las arma
  `tools/capturas_a4.py`. La pantalla offscreen mide 800×600, así que el
  lienzo se toma del mismo `QGraphicsView`, suelto, a 2000×1250. Son del
  PR #193, sin evaporadores; las de los evaporadores son las de la §9.

## 9. Evaporadores en el lazo

`Evaporator — vertical` tenía los puertos de sólidos (alimentación,
producto, venteo, `util_in`/`util_out` arriba, drenaje) y ningún solver
leía los de servicio. Concentraba con el factor declarado
(`solve_evaporators`) y su calor salía del balance de energía del bloque
como duty, sin corriente de vapor. Por eso EV-101 y EV-102 habían quedado
fuera.

Qué cambia (`evaporator_steam.py`, `equipment_ports.py`,
`flowsheet_solver.py`):

- **Puertos.** El evaporador suma `steam_in` (izquierda, 0,88 de la altura)
  y `cond_out` (derecha, 0,88), los nombres del rehervidor kettle. Ya
  estaban clasificados como servicio, así que el lienzo los dibuja con el
  glifo de puerto de servicio de los intercambiadores. Los demás equipos de
  sólidos no cambian. El receptor de condensado (`Flash tank —
  condensate`) suma `entrada_3` y `entrada_4`: V-202 recibe ahora cuatro
  trampas, y `flash_tank.py` ya mezclaba todas las entradas.
- **Demanda de vapor.** Con los dos puertos conectados, el evaporador entra
  a los HX de cuatro puertos (`_four_port_hx_ids`). Así su lado de
  calefacción conserva su masa por separado y no se mezcla con el proceso,
  y `size_declared_hx_utilities` calcula el vapor como en los
  intercambiadores: m = (H_concentrado + H_vahos − H_alimentación) /
  (h_vapor − h_condensado). Las h son las del solver: IF97 para el vapor de
  agua pura (A2.6) y el modelo de Cp para el condensado (A2.3). El par de
  calefacción tiene que declarar T y fase en los dos extremos, con caudal
  libre y role `utility`, igual que el servicio de un intercambiador. Con
  eso el duty del bloque queda en 0, porque el calor lo trae el vapor, como
  en E-101.
- **Modelo de proceso.** `solve_evaporators` no toma el vapor como
  alimentación ni el condensado como producto (`skip_ports`).
- **Compatibilidad.** Un evaporador sin esos dos puertos conectados queda
  como antes: fuera de los HX de cuatro puertos y con el calor como duty.
  Ningún golden se movió salvo `lazo_vapor_lacteo` (gate 66/66).
- **Inspector** (`inspector_evidence.py`). La tarjeta «Evaporador» suma
  vapor de calefacción (kg/h y Δh), calor (kW) y economía (kg de vahos por
  kg de vapor). Además, ahora elige concentrado y vahos por el puerto del
  evaporador. Antes miraba el puerto del equipo siguiente, y en
  `leche_gloria` mostraba los vahos de EV-101 como concentrado (3 018 en vez
  de 5 029 t/año, sólidos 24,2 % en vez de 14,5 %; se ve en la captura
  «antes»).
- **Lienzo.** El color de una línea de servicio (naranja si calienta,
  celeste si enfría) salía del signo del duty del bloque vecino. En un
  divisor ese duty es ruido numérico (±2e-8 kW en SP-103), y al moverse el
  lazo E-101 y E-104 salían celestes. Bajo 1 mW ahora decide la T, como ya
  hacía sin duty (`flowsheet_qt.py`).
- **Múltiple efecto.** Cada evaporador toma el calor del vapor que se le
  conecte. `leche_gloria` manda los vahos de cada efecto a condensación, así
  que el vapor de un efecto no calienta el siguiente. Conectar unos vahos
  al `steam_in` del efecto siguiente no se probó y no se promete.

Pruebas (`tests/test_a4_evaporador.py`):

- puertos;
- vapor = Q / Δh: exacto con la Δh del solver y a 0,05 % de IF97 puro;
- balance de masa por lado y de energía del bloque;
- sin vapor, igual que antes: duty = Q, fuera de los HX de cuatro puertos y
  las mismas salidas;
- ramal pasivo con dos evaporadores;
- inspector con vapor y sin vapor (`leche_gloria`);
- los dos efectos del lazo, con su trampa y su mirilla hasta V-202.

Capturas (`tools/capturas_a4_evap.py`, offscreen; «antes» es main sin este
cambio):

- `docs/capturas/a4_evap_lienzo_{antes,despues}_{claro,oscuro}.png`;
- `docs/capturas/a4_evap_inspector_{antes,despues}_{claro,oscuro}.png`
  (antes, EV-101 de `leche_gloria`; después, EV-101 del lazo).
