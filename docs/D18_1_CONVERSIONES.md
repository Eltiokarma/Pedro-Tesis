# D18.1 · Conversiones de `sulfuric` y `talara` en el equilibrio

Tres reactores declaraban más conversión de la que permite el equilibrio en un paso isotérmico. Karma aprobó bajarlas el 2026-12-27.

| Reactor | Reactivo limitante | Antes | Ahora |
|---|---|---:|---:|
| `sulfuric` R-101, 770 K y 1,2 bar | O₂ | 95 % | 90,4 % |
| `talara` R-SMR, 1 123 K y 20 bar | CH₄ | 90 % | 85,4 % |
| `talara` R-WGS, 623 K y 20 bar | CO | 98 % | 88,4 % |

Los límites salen de `D18_EQUILIBRIO_DCP.md`: gas ideal, contando una reacción por reactor. En R-101 la constante va sin corregir por ΔCp, porque
falta el Cp del SO₃.

## Efecto

| Ejemplo | Magnitud | Antes | Ahora |
|---|---|---:|---:|
| `sulfuric` | Ácido vendido (t/año) | 1 474,7 | 1 417,6 |
| `sulfuric` | Pureza del ácido (% en masa) | 98,0 | 97,0 |
| `sulfuric` | NPV (M USD) | −8,02 | −8,07 |
| `talara` | H₂ puro (t/año) | 2 175 | 2 014 |
| `talara` | Vapor de proceso condensado (t/año) | 7 334 | 8 376 |
| `talara` | NPV (M USD) | −719,18 | −718,96 |

Los dos siguen INVIABLES, con los balances cerrados y sin avisos `[W-XEQ]`.

## Lo que hay que saber

- **El ácido de `sulfuric` baja de 98 a 97 %.** El agua de absorción está fijada en 295,1 t/año y ahora hay menos SO₃. No la toqué: ajustarla es
  otra decisión.
- **Una planta real de ácido convierte más** porque usa varios lechos con enfriamiento y absorción intermedia. El ejemplo tiene un solo lecho.
- **Se rehízo un dato fijado en `talara`.** En C-syngas-enfriado, la fracción del agua que va en el vapor pasa de 0,0139 a 0,0115. Sale de la
  presión de saturación a 40 °C (IF97) y del gas que hay ahora; con el valor viejo el vapor quedaba 21 % sobre la saturación.
- **El NPV de `talara` mejora un poco** porque hay menos hidrógeno que comprimir y enfriar. Los hidrotratadores no pierden producto porque el
  ejemplo no calcula cuánto H₂ consumen (`TALARA_MODELO_Y_LIMITES.md`).

Pruebas: `tests/test_d18_1_conversiones.py`, cinco; fallan sin el cambio.
