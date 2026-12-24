# Lazo de vapor — piloto lácteo

Karma eligió la industria láctea como piloto del Frente A el 2026-12-11. Este
documento junta lo que se va haciendo para el piloto; el plan está en
`ROADMAP.md` (Frente A) y el avance en `tablero.html`.

## A1 — Tablas de vapor IAPWS-IF97 (hecho, PR #159)

> Nota 2026-12-15: este documento nació en el PR #158, que envolvía la
> librería `iapws` y verificaba 24 valores. Esa versión **no** es la que
> entró a `main`. La de `main` (PR #159) es una implementación propia de las
> regiones 1, 2 y 4, verificada contra 44 valores de IAPWS R7-97(2012) y
> cotejada con `iapws` 1.5.5; está descrita en
> [`TABLAS_VAPOR_IF97.md`](TABLAS_VAPOR_IF97.md), que manda sobre lo que
> diga aquí.

Lo que importa para el piloto, tomado de esa tabla: la temperatura de
saturación del modelo actual (Antoine + Cp) está bien (≤ 0,24 K), pero el
calor latente no. El modelo actual sobrestima h_fg en +2,5 % a 7 bar,
+3,3 % a 10 bar, +5,8 % a 20 bar y +10,7 % a 40 bar, así que **subestima el
vapor que consume cada servicio** en esa proporción. Eso justifica A2
(conectar IF97 al solver para corrientes de agua pura).

## Punto de partida de A4: lo que hoy tiene `leche_gloria`

Corrida headless (`python simulate_cli.py data/examples/leche_gloria.json`,
2026-12-11, repetida sobre `main` el 2026-12-15 con los mismos duties):
estado `ok`, 19 bloques, 0 errores de masa y energía.

Equipos que calientan (duty positivo mayor a 1 kW):

| Equipo | Duty (kW) |
|---|---:|
| EV-101, evaporador | 242,2 |
| EV-102, evaporador | 165,0 |
| E-101, intercambiador | 44,2 |
| E-107, esterilización UHT | 28,5 |
| E-102, intercambiador | 4,3 |
| E-104, intercambiador | 3,9 |
| **Total** | **488,2** |

Hoy **no hay lazo de vapor**: los duties son números, sin corrientes de vapor,
trampas ni retorno de condensado. El vapor aparece solo como un costo fijo en
`opex_extras`: «Vapor de servicio (calderas)», 15 000 t/año a 15 USD/t.

Si todo ese calor lo diera vapor saturado que condensa sin subenfriarse
(Q / h_fg con `steam_tables.saturation_properties`, 8760 h/año), haría
falta:

| Cabezal (bar abs) | Tsat (°C) | Vapor (kg/h) | Vapor (t/año) |
|---:|---:|---:|---:|
| 4 | 143,6 | 824 | 7 217 |
| 7 | 165,0 | 851 | 7 453 |
| 10 | 179,9 | 872 | 7 643 |

O sea, el OPEX declarado es **unas dos veces** el vapor que piden los
balances. La diferencia podría ser legítima (pérdidas en líneas, purgas,
CIP, trampas falladas, horas de arranque), pero hoy no está calculada: es un
número puesto a mano. Cerrar esa brecha con un balance trazable es justamente
lo que tiene que hacer A4, y la comparación «15 000 t/año declaradas contra el
balance» es el primer resultado que el piloto debería mostrar.

Datos que A4 necesita y todavía no están definidos (no inventarlos; anotar la
fuente cuando se fijen): presión del cabezal o cabezales, temperatura de
proceso de cada usuario (fija la presión mínima de vapor), retorno de
condensado esperado, eficiencia y combustible de la caldera.

## Siguiente paso

Por orden del roadmap sigue **A2**, que mueve goldens: en su propio PR, con
la lista de ejemplos afectados y la justificación escrita. A3.1 (trampa de
vapor) no depende de A2.
