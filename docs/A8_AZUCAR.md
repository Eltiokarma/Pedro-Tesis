# A8 — Lazo de vapor del ingenio azucarero

Ejemplo nuevo `lazo_vapor_azucar` (`data/examples/lazo_vapor_azucar.json`,
en el menú dentro de «Plantas industriales completas», junto a `sugar`). Es
el ingenio de `sugar` con su lazo de vapor real: caldera con purga y
economizador, cabezales HP y de escape (LP), calandria del primer efecto,
múltiple efecto de verdad (los vahos de cada efecto calientan el siguiente),
sangría de vahos al calentador de jugo y al tacho, trampas con mirillas,
tanque flash, retorno, desaireador con makeup automático, bomba de
alimentación y vuelta a la caldera. Sale `ok`, sin advertencias.

**Por qué un ejemplo nuevo y no tocar `sugar`.** `sugar` es el caso de
referencia de una estación de concentración: su golden, su análisis
económico (`docs/ANALISIS_GRUPO3_PLANTAS_INDUSTRIALES.md`) y la tabla de
A2 (`docs/A2_IF97_SOLVER.md`) citan sus números. El lazo cambia los
factores de concentración de cada efecto (§4) y le agrega 27 bloques; si se
hiciera sobre `sugar`, movería todo eso. Con un ejemplo nuevo el golden de
`sugar` no se mueve y los dos se pueden comparar: el proceso es el mismo y
los productos salen idénticos (§2).

**Clase** (`docs/VERIFICACION_SOLVER_TRANSITORIO.md`): **adaptación
documentada**. El proceso viene de `sugar` resuelto. Las presiones, las
fracciones y las temperaturas del lazo son supuestos declarados (§5). No
hay una planta publicada que se reproduzca número por número.

El JSON es la fuente de verdad. `tools/a8_lazo_azucar.py` lo arma a partir
de `sugar.json` y deja escrito cómo salieron sus números: los tres
factores de concentración que cierran el múltiple efecto (§4) y el caudal
de humos (balance de combustión, como en A4).

**Depende de #196 y #198**, que al abrir este PR no estaban en `main`: los
puertos `steam_in`/`cond_out` del evaporador (#196) y el makeup y la
alimentación de caldera automáticos (#198). La rama parte de un merge local
de las dos.

## 1. Diagrama

```
GENERACIÓN (gas natural, supuesto)
  S-217 BFW ─→ E-108 economizador (humos 230 → 150 °C) ─→ B-101 caldera
  B-101 ─→ S-219 purga (5 %)
  B-101 ─→ SP-101 cabezal HP, 11,013 bar a, 184,1 °C
             ├─→ PSV-101 (13,0 bar a)
             └─→ PRV-101 ─→ DSH-101 ←── agua de SP-103
                              └─→ SP-102 cabezal de escape, 2,513 bar a, 132,6 °C
                                    ├─→ EV-101 calandria (vapor vivo)
                                    ├─→ DA-101 (vapor de calentamiento)
                                    └─→ PSV-102 (4,5 bar a)
MÚLTIPLE EFECTO
  jugo ─→ P-101 ─→ R-101 (30 → 70 °C) ─→ V-101 clarificador ─→ cachaza
  V-101 ─→ EV-101 (110 °C) ─→ EV-102 (95 °C) ─→ EV-103 (80 °C) ─→ EV-104 (65 °C)
          ─→ meladura ─→ EV-105 tacho (65 °C) ─→ FL-101 ─→ DR-101 ─→ azúcar
  EV-101 vahos 1 ─→ MX-201 ←── revaporizado de V-201
                      └─→ SP-201 cabezal de vahos 1, 1,433 bar a
                            ├─→ PSV-201 (3,0 bar a)
                            ├─→ EV-102 calandria
                            ├─→ EV-105 calandria (tacho)
                            └─→ R-101 carcasa (calentador de jugo)
  EV-102 vahos 2 ─→ EV-103 calandria
  EV-103 vahos 3 ─→ EV-104 calandria
  EV-104 vahos 4 y tacho ─→ condensador (fuera del lazo)
CONDENSADO DE VAPOR VIVO
  EV-101 ─→ ST-101 ─→ FG-101 ─→ V-201 flash, 1,433 bar a
                                  ├─ vapor ─→ MX-201 (a los vahos 1)
                                  └─ líquido ─→ SP-202 ─┬─ 95 % ─→ DA-101
                                                        └─ 5 % ─→ no retornado
CONDENSADO VEGETAL (vahos)
  EV-102, R-101, EV-105 ─→ ST + FG ─→ V-202 receptor venteado ─→ P-202 ─→ a proceso
  EV-103, EV-104 (bajo vacío) ─→ a la extracción de condensado
AGUA DE ALIMENTACIÓN
  makeup 15 °C ─→ P-102 ─→ DA-101 (1,213 bar a) ─→ S-213 venteo
  DA-101 ─→ P-103 (13 bar a) ─→ SP-103 ─┬─→ agua al DSH-101
                                         └─→ S-217 ─→ E-108 ─→ B-101
```

En el lienzo (`docs/capturas/a8_sugar_lienzo_despues_*.png`) el proceso
queda arriba, de izquierda a derecha como en `sugar`. Los vahos de cada
efecto suben, pasan por arriba y bajan a la calandria del siguiente; cruzan
una vez el concentrado que entra al mismo efecto, porque la alimentación y
`steam_in` están del mismo lado del evaporador. Debajo del primer efecto
están la trampa, la mirilla y el flash de EV-101, y el cabezal de vahos 1
(MX-201 y SP-201). Abajo a la derecha, el tacho, el filtro, el secador y el
receptor de condensado vegetal. Abajo a la izquierda, la caldera, los
cabezales y el desaireador. El vapor LP a EV-101, el agua al DSH y el ramal
de vahos 1 al calentador cruzan las líneas largas de condensado; el lienzo
los dibuja con salto.

## 2. Corrientes (kg/h; el simulador muestra t/año = kg/h × 8,76)

Proceso (los productos son los de `sugar`; cambian los intermedios del
múltiple efecto, §4):

| Corriente | kg/h | T (°C) | P (bar a) | Sólidos disueltos (sacarosa + glucosa) |
|---|---:|---:|---:|---:|
| S-2 jugo clarificado a EV-101 | 75 342,466 | 70 | 1,433 | 15,15 % |
| S-ev1 | 54 981,944 | 110 | 1,433 | 20,76 % (`sugar`: 21,74 %) |
| S-ev2 | 43 209,921 | 95 | 0,846 | 26,42 % (`sugar`: 34,48 %) |
| S-ev3 | 30 660,680 | 80 | 0,474 | 37,23 % (`sugar`: 50,00 %) |
| S-miel-madre (meladura) | 17 694,064 | 65 | 0,25 | 64,52 % (igual) |
| S-azucar | 8 774,232 | 45 | 0,25 | 99,50 % (igual) |
| S-melaza | 3 693,511 | 60 | 0,25 | igual |
| S-cachaza | 2 283,105 | 70 | 1,6 | igual |

Vapor y condensado:

| Corriente | kg/h | T (°C) | P (bar a) | Estado |
|---|---:|---:|---:|---|
| S-101 vapor de caldera | 25 674,556 | 184,12 | 11,013 | vapor saturado |
| S-219 purga | 1 351,292 | 184,12 | 11,013 | líquido saturado |
| S-104 tras PRV-101 | 25 674,556 | 157,43 | 2,513 | vapor (laminado isoentálpico) |
| S-216 agua al DSH | 594,399 | 105,09 | 13,0 | líquido |
| S-105 cabezal de escape | 26 268,955 | 132,58 | 2,513 | vapor (T_sat + 5 K) |
| S-vapor EV-101 | 25 909,539 | 132,58 | 2,513 | vapor |
| S-212 vapor al DA | 359,416 | 132,58 | 2,513 | vapor |
| S-descarga ST-101 = S-mirilla FG-101 | 25 909,539 | 109,98 | 1,433 | bifásica, x = 0,0334 |
| S-revaporizado V-201 | 866,605 | 110,00 | 1,433 | vapor saturado |
| S-vahos 1 (EV-101) | 20 360,522 | 110 | 1,433 | vapor |
| S-107 cabezal de vahos 1 | 21 227,127 | 110 | 1,433 | vapor |
| S-vahos 1 a EV-102 | 10 635,177 | 110 | 1,433 | vapor |
| S-vahos 1 a EV-105 (tacho) | 5 396,730 | 110 | 1,433 | vapor |
| S-vahos 1 a R-101 | 5 195,220 | 110 | 1,433 | vapor |
| S-vahos 2 (EV-102 → calandria de EV-103) | 11 772,023 | 95 | 0,846 | vapor |
| S-vahos 3 (EV-103 → calandria de EV-104) | 12 549,241 | 80 | 0,474 | vapor |
| S-vahos 4 a condensador | 12 966,616 | 65 | 0,25 | vapor |
| S-vahos tacho a condensador | 5 131,279 | 65 | 0,25 | vapor |
| Descargas de ST-102, ST-R101, ST-105 | 21 227,127 | 99,97 | 1,013 | bifásica, x = 0,0187 |
| S-venteo V-202 | 398,000 | 99,97 | 1,013 | vapor |
| S-condensado vegetal a proceso | 20 829,127 | 99,97 | 3,0 | líquido |
| S-condensado EV-103 / EV-104 (a extracción) | 11 772,023 / 12 549,241 | 95 / 80 | 0,846 / 0,474 | líquido saturado |
| S-203 líquido de V-201 | 25 042,933 | 109,98 | 1,433 | líquido |
| S-204 retorno al DA (95 %) | 23 790,787 | 109,98 | 1,433 | líquido |
| S-205 condensado no retornado (5 %) | 1 252,147 | 109,98 | 1,433 | líquido |
| S-211 makeup → P-102 → DA | 3 471,842 | 15,00 | 1,013 → 3,0 | líquido |
| S-213 venteo del DA | 1,797 | 105,09 | 1,213 | vapor |
| S-214 BFW | 27 620,248 | 105,09 | 1,213 | líquido saturado |
| S-217 alimentación de caldera | 27 025,848 | 105,09 | 13,0 | líquido |
| S-218 BFW precalentada | 27 025,848 | 126,35 | 13,0 | líquido |
| S-220 → S-221 humos | 26 592,852 | 230 → 150 | 1,05 | gas |
| Ramales y venteos de las 3 PSV | 0 | — | — | sin descarga en operación |

Cada calandria recibe el vapor que su balance de entalpía pide: el par
`steam_in`/`cond_out` (#196) se dimensiona por energía, con IF97 para el
agua. El vapor entra a la T de su cabezal y sale como líquido saturado a la
P del cabezal. En R-101 el vapor va por la carcasa y el jugo por los tubos.

## 3. Balance de agua

**Lazo de vapor vivo** (caldera → escape → EV-101 → retorno → DA):

makeup = purga + venteo del DA + condensado no retornado + revaporizado
cedido a los vahos + descarga de PSV

| Término | kg/h |
|---|---:|
| Purga de caldera (S-219) | 1 351,292 |
| Venteo del desaireador (S-213) | 1,797 |
| Condensado no retornado (S-205) | 1 252,147 |
| Revaporizado de V-201 que pasa a los vahos 1 | 866,605 |
| Descarga de las PSV | 0 |
| **Pérdidas del lazo vivo** | **3 471,842** |
| **Makeup (S-211, lo calcula el solver)** | **3 471,842** |

El revaporizado no se pierde: se condensa en las calandrias de EV-102,
R-101 y el tacho y sale como condensado vegetal. Pero sale del lazo de
vapor vivo, y el desaireador lo repone con makeup. El cierre es de 1e-3
kg/h y lo pide `tests/test_a8_lazo_azucar.py`. Todos los bloques cierran
masa (`max_mass_imbalance` = 0 en el golden).

**Condensado vegetal (vahos 1):** 10 635,177 + 5 195,220 + 5 396,730 =
21 227,127 kg/h entran a V-202; salen 398,000 de venteo y 20 829,127 a
proceso. Los condensados de EV-103 y EV-104 (24 321,264 kg/h, bajo vacío)
salen por la extracción de condensado. Ninguno vuelve a la caldera (§7).

## 4. Balance de energía y cierre del múltiple efecto

**Lazo de vapor vivo:**

| Entrada | kW | Salida | kW |
|---|---:|---|---:|
| Caldera B-101 (duty) | 16 144,957 | Calor a la calandria de EV-101 | 15 779,200 |
| Economizador E-108 (humos → BFW) | 675,427 | Revaporizado a los vahos 1 | 622,569 |
| Bombas P-103 y P-102 | 15,302 | Purga | 253,172 |
| | | Condensado no retornado | 123,778 |
| | | Venteo del DA | 1,287 |
| | | − makeup a 15 °C (H < 0 respecto de 25 °C) | 40,386 |
| **Total** | **16 835,687** | **Total** | **16 820,393** |

Las entalpías son las del solver (referencia 25 °C; agua pura por IF97).
La diferencia de 15,30 kW es el trabajo de las bombas, que no sube la
entalpía del líquido porque el modelo de líquido es de Cp sin término de
presión (A2.3, pendiente). Es el `max_energy_imbalance` = 15,09 kW del
golden, en P-103, igual que en A4. Cada bloque cierra H_sal − H_ent − duty
dentro de 0,1 kW, salvo las bombas por su trabajo.

**Calor de proceso de las seis calandrias** (kW, m·Δh del lado de vapor):

| Usuario | Calienta con | kW |
|---|---|---:|
| EV-101 | vapor vivo (escape) | 15 779,200 |
| EV-102 | vahos 1 | 6 588,795 |
| EV-103 | vahos 2 | 7 423,126 |
| EV-104 | vahos 3 | 8 046,937 |
| EV-105 tacho | vahos 1 | 3 343,428 |
| R-101 calentador de jugo | vahos 1 | 3 218,586 |
| **Total** | | **44 400,070** |

En `sugar` las seis cargas suman 44 540,67 kW. La diferencia (−0,3 %)
viene del reparto distinto de la evaporación entre efectos: cambia el calor
sensible de cada concentrado.

### Por qué cambian los factores de concentración

`Evaporator — vertical` evapora lo que dice su factor de concentración. El
vapor de su calandria sale después, por entalpía. En un múltiple efecto real
es al revés: el vapor que entra a la calandria fija cuánto evapora el
efecto, y ese vapor son los vahos del efecto anterior. El solver no tiene
esa ecuación. Si se conectan los vahos de un efecto a la calandria del
siguiente con los factores de `sugar`, los dos números chocan: EV-101
produce 23 782 kg/h de vahos más revaporizado y sus usuarios piden 29 068;
EV-102 produce 19 406 y EV-103 pide 9 739.

El script impone el acople eligiendo los factores. Las incógnitas son los
factores de EV-101, EV-102 y EV-103. El de EV-104 cierra el producto de los
cuatro, que queda igual al de `sugar` (Π = 4,258065), así que la meladura
que llega al tacho no cambia. Los tres residuos son:

1. vahos 1 + revaporizado de V-201 = vapor que piden EV-102, R-101 y el tacho;
2. vahos 2 = vapor que pide EV-103;
3. vahos 3 = vapor que pide EV-104.

`scipy.optimize.fsolve` los lleva por debajo de 1e-3 kg/h. Cada demanda se mide con el
mismo cálculo del solver: el duty del evaporador sin calandria entre el Δh
del vapor saturado al líquido saturado a la T y P del efecto anterior.

| Efecto | Factor en `sugar` | Factor en el lazo | Evapora (kg/h) |
|---|---:|---:|---:|
| EV-101 | 1,434783 | 1,370312879275 | 20 360,522 |
| EV-102 | 1,586207 | 1,272437971304 | 11 772,023 |
| EV-103 | 1,450000 | 1,409294273577 | 12 549,241 |
| EV-104 | 1,290323 | 1,732822944890 | 12 966,616 |

El perfil de sólidos que sale (15 → 21 → 26 → 37 → 65 %) es el de un
cuádruple efecto con sangría: el primer efecto evapora más porque cede
vahos al calentador y al tacho. El último efecto concentra más.

Si alguien cambia una carga de forma no proporcional, tiene que volver a
correr `python tools/a8_lazo_azucar.py`. Si no, el cabezal de vahos 1 queda
descuadrado y el ejemplo sale en `error` por desbalance de masa en MX-201
(con el jugo a 45 °C, R-101 pide 3 249 kg/h en vez de 5 195). Ese error es
a propósito: no se tapa, y lo pide un test. Un cambio proporcional (más
jugo, misma T) sigue `ok`, porque evaporaciones y demandas escalan juntas.

## 5. Supuestos y fuentes

La red de la sesión no alcanza energy.gov, spiraxsarco.com ni los
editores de los manuales azucareros. Lo que se cita del U.S. DOE, de
Spirax Sarco, de Hugot o de Rein se cita **de memoria, sin página**, y
queda para cotejar con el libro.

| Parámetro | Valor | Fuente o supuesto |
|---|---|---|
| Proceso (jugo, clarificador, efectos, tacho, filtro, secador) | §2 | `sugar.json` sin cambios, salvo los factores de EV-101…104 (§4) |
| T y P de cada efecto | 110/95/80/65/65 °C; 1,433/0,846/0,474/0,25/0,25 bar a | `sugar.json` (saturación aproximada, `docs/AUDITORIA_PROCESOS_INDUSTRIALES_2026-11.md`) |
| Múltiple efecto: vahos de cada efecto a la calandria del siguiente; sangría de vahos 1 a calentadores y tachos | topología | principio de Rillieux; Hugot, *Handbook of Cane Sugar Engineering*, y Rein, *Cane Sugar Engineering* (**de memoria, sin página**) |
| Revaporizado del condensado del primer efecto a la calandria siguiente | V-201 a 1,433 bar a | práctica descrita por Hugot y Rein (**de memoria**) |
| Combustible | **gas natural ≈ metano (supuesto)** | ver abajo «Por qué no bagazo» |
| PCI del metano, exceso de aire, T de humos 230/150 °C | 50,01 MJ/kg; 15 %; 230/150 °C | igual que A4 (`docs/A4_LAZO_LACTEO.md` §5) |
| Caldera / cabezal HP | 10 bar g (11,013 bar a), acuotubular | supuesto: sin turbinas no hace falta más presión (§7) |
| Cabezal de escape (LP) | 1,5 bar g (2,513 bar a, 127,4 °C sat.) | supuesto: 17 K sobre el primer efecto a 110 °C |
| Sobrecalentamiento tras el DSH | T_sat + 5 K | supuesto, igual que A3.4 |
| Purga de caldera | 5 % de la alimentación | supuesto dentro del 4–8 % típico (DOE, Steam Tip Sheet #9, **de memoria**) |
| Condensado de vapor vivo no retornado | 5 % | supuesto: el condensado del primer efecto es limpio y vuelve casi entero |
| Makeup | 15 °C, desde tanque atmosférico | supuesto, igual que A4 |
| Desaireador | 0,2 bar g (1,213 bar a); venteo 0,5 % del vapor | igual que A4 (Spirax Sarco, **de memoria**; A3.3) |
| Trampas | flotador; contrapresión = P del tanque que recibe | A3.1; tipo supuesto |
| Receptor de condensado vegetal V-202 | atmosférico y venteado | supuesto |
| Condensado de EV-103 y EV-104 | sale bajo vacío a la extracción | supuesto (§7) |
| Bombas | P-103 a 13 bar a; P-102 de 1,013 a 3,0 bar a; P-202 a 3,0 bar a | supuesto |
| Ajuste de las PSV | 13,0 / 4,5 / 3,0 bar a | supuesto: 2 bar sobre la operación de la caldera y del escape, 1,6 bar sobre los vahos 1 |
| Capacidad de las PSV | 60 000 kg/h cada una | supuesto: cubre la producción entera de la caldera (hoja del fabricante pendiente) |
| Tamaño de costeo | caldera y divisores de vapor a 12 kg/s; el resto, el mínimo de Turton | supuesto (cota; ISBL 60,57 M USD con el proceso de `sugar`) |

**Por qué no bagazo.** Un ingenio real quema su bagazo, y el U.S. EPA
(AP-42 9.10.1.1, *Sugarcane Processing*, la referencia del ejemplo) lo
describe. Pero `sugar` parte del **jugo**, no de la caña. Su auditoría
(`docs/AUDITORIA_PROCESOS_INDUSTRIALES_2026-11.md`, sección «Azúcar») dice:
«No se inventan bagazo, molienda o electricidad de cogeneración que no
tienen balance en el alcance». Sin molienda no hay caudal ni composición de
bagazo con fuente. Por eso la caldera quema gas natural, y queda marcado
como supuesto. Pasar a bagazo pide primero modelar la molienda: pregunta en
la §8 del ROADMAP.

## 6. Reporte de ahorro (indicadores básicos, a mano)

El módulo A5 (indicadores y escenarios de ahorro) todavía no está en
`main`. Estos indicadores se calcularon a mano con los números del solver
(la función `indicadores()` de `tools/a8_lazo_azucar.py` los imprime); A5
los automatizará.

| Indicador | Valor | Cálculo |
|---|---:|---|
| Vapor de caldera | 25 674,6 kg/h | S-101 |
| Vapor vivo a la estación de evaporación | 25 909,5 kg/h | S-vapor EV-101 (incluye el agua del DSH) |
| Evaporación de los 4 efectos | 57 648,4 kg/h | vahos 1 + 2 + 3 + 4 |
| Economía del cuádruple efecto | 2,22 kg/kg | 57 648,4 / 25 909,5 |
| Economía contando el tacho | 2,42 kg/kg | (57 648,4 + 5 131,3) / 25 909,5 |
| Retorno de condensado de vapor vivo | 91,8 % | 23 790,8 / 25 909,5 (el 3,3 % revaporiza a los vahos, el 4,8 % no vuelve) |
| Revaporizado recuperado | 866,6 kg/h | S-revaporizado V-201 → calandria de EV-102, R-101 y tacho |
| Vapor por tonelada de jugo | 0,331 t/t | 25 674,6 / 77 625,6 |
| Vapor por tonelada de azúcar | 2,93 t/t | 25 674,6 / 8 774,2 |
| Combustible | 1 284,9 kg/h de CH₄ = 11 256 t/año | balance de combustión (§5) |
| Eficiencia de caldera + economizador (PCI) | 94,2 % | (16 145,0 + 675,4) / (1 284,9/3600 × 50 010); cota superior: sin pérdidas por envolvente |
| Costo de combustible del vapor | 15,0 USD/t | 50,05 kg CH₄/t × 300 USD/t (`econ_defaults.UTILITY_PRICES["fuel_gas"]`, «mercado Perú 2024 estimado»); sin agua, químicos ni electricidad |

**Caso sin integración.** Si cada una de las seis cargas tomara vapor vivo
del cabezal de escape, haría falta 44 400,1 kW / 2 192,44 kJ/kg = **72 905
kg/h** de vapor vivo (Δh del vapor a 132,6 °C y 2,513 bar al líquido
saturado, IF97). Es el caso que `sugar` cobra hoy: cada carga como vapor
independiente. El múltiple efecto con sangría pide **25 910 kg/h**: un
**64,5 % menos** de vapor vivo.

Escalando el combustible con el vapor vivo (supone que purga, venteo y DSH
crecen en la misma proporción), el caso sin integración quemaría
1 284,9 × 72 905 / 25 910 = 3 615,5 kg/h de CH₄. El ahorro es de 2 330,6
kg/h = 20 416 t/año, unos **6,1 M USD/año** a 300 USD/t. Es una
estimación de orden de magnitud: el precio es el de `econ_defaults`, no una
cotización.

## 7. Qué no entra

- **El acople térmico entre efectos no lo resuelve el solver.** El
  evaporador sigue evaporando por factor de concentración; el acople se
  impone con los factores que calcula el script (§4). Lo que falta para que
  el solver lo haga solo es un modo de evaporador «por calor»: la
  evaporación sale del vapor que entra a la calandria (vahos del efecto
  anterior) y no de un factor. Con eso los vahos sobrantes irían al
  condensador por control de presión y un cambio de carga no rompería el
  balance. Queda como propuesta (§8 del ROADMAP); no se hizo aquí porque
  movería el modelo de todos los evaporadores.
- **Elevación del punto de ebullición.** Los vahos salen a la T del
  concentrado. En un jugo de 65 % de sólidos la elevación es de varios
  kelvin (Hugot, **de memoria**), así que los vahos reales están más fríos
  y el ΔT útil de cada calandria es menor. `sugar` ya lo declaraba fuera.
- **Turbinas y cogeneración.** Un ingenio real expande el vapor de alta en
  turbinas de molinos y turbogeneradores y usa el escape en el primer
  efecto. Aquí una PRV hace ese papel: sin molienda ni balance eléctrico no
  hay a qué conectar una turbina. Es lo que el análisis del grupo 3 señala
  como la razón de que `sugar` salga inviable.
- **Condensado vegetal a la caldera.** En la práctica el condensado de los
  vahos 1 suele alimentar la caldera y el makeup baja casi a cero. Aquí sale
  a proceso, para que el lazo vivo tenga un balance de agua limpio. Es un
  escenario natural de A5.
- **Extracción de condensado bajo vacío.** El condensado de EV-103 y EV-104
  sale a 0,846 y 0,474 bar a. No se modelan las ollas de revaporizado en
  cascada ni las bombas de extracción.
- **El secador DR-101 (13,2 kW) y el filtro FL-101 (−28,5 kW)** siguen con
  su duty, como en `sugar`.
- **V-202 no tiene PSV.** Es atmosférico y venteado, igual que V-202 en A4.

## 8. Ajuste del inspector

En un múltiple efecto los vahos de un efecto salen con role `utility`,
porque son el vapor de la calandria siguiente (el solver dimensiona ese par
por entalpía solo si los dos extremos son `utility`). El inspector armaba
el balance del bloque con las corrientes que no son `utility`, así que en
EV-102 dejaba fuera los vahos que produce y marcaba «err −21,41 %» de masa.
Además no sumaba el calor de los servicios declarados: en un usuario de
vapor por entalpía el duty queda en 0 y el calor llega por las corrientes,
y el balance de energía salía en error. Pasaba también en `lazo_vapor_lacteo`
(E-101 «err +171,2 %»).

`inspector_evidence._balance_sides` reconoce ahora el lado de calefacción
del evaporador por puerto (`steam_in`/`cond_out`) y devuelve aparte los
servicios declarados (role `utility`, no auto_aux). Su calor entra como «Q
servicio» en el balance de energía: H_sal − H_ent = Q + W + Q_servicio. Sobre
los 67 ejemplos, 39 tarjetas pasan de error a «cierra» (en
`lazo_vapor_azucar`, `lazo_vapor_lacteo`, `industrial`, `quimpac`,
`pineapple` y `bread`) y ninguna pasa de «cierra» a error. Capturas
`a8_sugar_inspector_ev102_{antes,despues}_*.png`.

### PSV sin caudal

Las PSV de los cabezales cuelgan de una rama sin caudal (la válvula
protege, no alivia). `safety_valve.psv_state` devuelve None sin caudal de
entrada, así que el inspector no mostraba nada. Además, la matriz del
Frente 1 (`tests/test_evidencia_tipos_mudos.py`) toma las primeras cinco
instancias de cada tipo y con las PSV de este ejemplo «Valve — relief»
quedaba mudo. Ahora `psv_text`/`psv_metrics` muestran la válvula cerrada:
presión de la rama frente al ajuste, capacidad declarada y descarga 0.
Capturas `a8_sugar_inspector_psv102_{antes,despues}_*.png`.

### Auditoría de grados de libertad

`dof_audit` (el «sudoku» que pide `tests/test_dof_audit_sudoku.py` en todos
los ejemplos) veía 28 grados de libertad en el ejemplo nuevo. No sabía dos
cosas que el solver sí hace:

1. El par de servicio declarado de un intercambiador o de un evaporador
   calentado lo fija el balance de entalpía, una vez conocido el lado de
   proceso. En `lazo_vapor_lacteo` eso no se notaba porque esos pares están
   dentro del lazo de vapor y cuentan como reciclo. Aquí los vahos vienen
   del proceso.
2. El tanque flash de condensado reparte vapor y líquido por entalpía,
   como un flash.

Con las dos reglas, el ejemplo queda exactamente determinado (0, 0, 0). Los
otros 66 ejemplos siguen igual (el test pasa en los 67).

## 9. Pruebas

- `tests/test_a8_lazo_azucar.py`, 9 tests:
  - estado `ok`, sin avisos y con 0 advertencias en el informe;
  - productos iguales a los de `sugar` (meladura, masa, azúcar, melaza y
    cachaza);
  - cierre del múltiple efecto (vahos 1 + revaporizado = usuarios; vahos 2
    y 3 = vapor de la calandria siguiente);
  - balance de agua del lazo vivo y del condensado vegetal;
  - balance de energía por bloque y del lazo vivo (salvo el trabajo de
    bombas), y η entre 90 y 100 %;
  - indicadores de ahorro (economía > 2 y ahorro de vapor vivo);
  - un cambio no proporcional (jugo a 45 °C) sale en `error`, no se tapa;
  - los factores guardados cierran los residuos del script;
  - el inspector muestra «cierra» en EV-101…104 y R-101 (§8).
- `tests/test_dof_audit_sudoku.py`: el ejemplo nuevo queda exactamente
  determinado.
- Gates:
  - `gate_examples.py` y `gate_examples.py --registry`: 67/67;
  - `gate_physical_examples.py`, `gate_component_balance.py` y
    `gate_steam_tables.py`.
- Capturas en `docs/capturas/a8_sugar_*.png`, en claro y oscuro: lienzo de
  `sugar` (antes) y de `lazo_vapor_azucar` (después), informe del solver,
  inspector de EV-102 y de PSV-102 antes y después de los ajustes del §8
  e inspector de DA-101. Las arma `tools/capturas_a8.py`. El
  lienzo se toma del `QGraphicsView`, suelto, a 2000×1250, como en A4.
