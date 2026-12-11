# Lazo de vapor — piloto lácteo

Karma eligió la industria láctea como piloto del Frente A el 2026-12-11. Este
documento junta lo que se va haciendo para el piloto; el plan está en
`ROADMAP.md` (Frente A) y el avance en `tablero.html`.

## A1 — Tablas de vapor IAPWS-IF97 (hecho en código, 2026-12-11)

- `steam_tables.py` envuelve la librería `iapws` (IAPWS97) en las unidades del
  repo. Funciones: `T_sat_C`, `P_sat_bar`, `liquido_saturado`,
  `vapor_saturado`, `vapor_humedo`, `estado_PT`, `calor_latente`.
- **Verificación:** `gate_steam_tables.py` reproduce los 24 valores oficiales
  de IAPWS R7-97(2012), tablas 5 (región 1), 15 (región 2), 35 y 36 (región
  4), con tolerancia relativa 1e-8. Clasificación: *reproducción publicada*.
- Se eligió la librería y no una implementación propia porque la verificación
  oficial ya la valida y evita transcribir a mano ~80 coeficientes. Si algún
  día se quiere quitar la dependencia, el gate sirve igual para una propia.

### Cuánto se desvía el modelo actual

El agua usa hoy Antoine para la saturación y Cp integrado para la entalpía
(`steam_expander.py`, `stream_enthalpy.py`). Salida del gate:

| P (bar abs) | ΔTsat (K) | h_fg IF97 (kJ/kg) | h_fg actual | Δh_fg |
|---:|---:|---:|---:|---:|
| 1,013 | +0,10 | 2256,5 | 2269,8 | +0,6 % |
| 4 | +0,10 | 2133,3 | 2168,0 | +1,6 % |
| 7 | +0,04 | 2065,6 | 2117,3 | +2,5 % |
| 10 | −0,03 | 2014,4 | 2081,3 | +3,3 % |
| 20 | −0,17 | 1889,8 | 2000,3 | +5,9 % |
| 40 | −0,24 | 1713,5 | 1898,2 | +10,8 % |

La temperatura de saturación está bien (décimas de kelvin). El calor latente
no: el modelo actual lo sobreestima y crece con la presión, así que **subestima
el vapor que consume cada servicio** en la misma proporción. Para cabezales de
7 a 20 bar, que son los típicos, el error está entre 2,5 y 6 %. Eso justifica
A2 (conectar IF97 al solver para corrientes de agua pura).

## Punto de partida de A4: lo que hoy tiene `leche_gloria`

Corrida headless (`python simulate_cli.py data/examples/leche_gloria.json`,
2026-12-11): estado `ok`, 19 bloques, 0 errores de masa y energía.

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
(Q / h_fg con IF97, 8760 h/año), haría falta:

| Cabezal (bar abs) | Tsat (°C) | Vapor (kg/h) | Vapor (t/año) |
|---:|---:|---:|---:|
| 4 | 143,6 | 824 | 7 218 |
| 7 | 165,0 | 851 | 7 455 |
| 10 | 179,9 | 872 | 7 639 |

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

A3.1 (trampa de vapor) no depende de nada y A2 ya tiene su base. Por orden del
roadmap sigue **A2**, que mueve goldens: hacerlo en su propio PR, con la lista
de ejemplos afectados y la justificación escrita.
