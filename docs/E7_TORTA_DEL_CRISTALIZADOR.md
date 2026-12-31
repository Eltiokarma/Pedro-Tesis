# E7 — El cristalizador descarga una torta

Tarea E7 del Frente E. Arregla un hueco de fondo del motor que apareció armando
E6 y que allí se tapó con un parche.

## El problema

`solve_crystallizers` escribía esto en el puerto de producto:

```python
expected = [(xtal_out, m_xtal, {solute: m_xtal}, "solid"), ...]
```

Cristales puros y secos, con el licor madre por el otro puerto. Una planta real
no hace eso: su cristalizador descarga el magma entero, y es el filtro de aguas
abajo el que lo escurre y lo lava.

Las consecuencias se vieron en E6:

1. **Hizo falta un tanque de magma** (TK-101) entre el cristalizador y el filtro,
   solo para volver a juntar lo que el bloque acababa de separar.
2. **El filtro volvía a decidir el reparto.** Como el motor trata como sólido
   todo lo listado en `solid_components`, esté disuelto o no, con el licor madre
   entero pasando por el filtro había que derivar `solids_recovery` de la curva
   de solubilidad (0,9901227119) para que el filtro no le devolviera al producto
   la aspirina que la curva mandaba al licor. Un número que dependía del punto de
   operación y que había que recalcular si se cambiaba el agua del temple.

Nada de eso era culpa del ejemplo. Era el bloque.

## Qué cambia

Un campo nuevo en `Block`:

```python
crystallizer_cake_moisture: float = 0.0
```

Es la **fracción de licor madre** que sale con los cristales por el puerto de
producto. Cuando vale más de 0, el solver reparte el licor entre los dos puertos
para que la descarga tenga esa fracción, y la corriente de producto pasa a viajar
como `liquid`, que es como el motor lleva una torta húmeda (la misma convención
que el filtro de banda).

**El default es 0,0 y eso es deliberado**: deja el comportamiento de siempre,
cristales puros y secos. Ningún diagrama ya guardado cambia por este PR, y
`gate_examples.py` lo confirma con 67/67 antes de tocar ningún ejemplo.

### Un detalle de semántica que conviene no olvidar

La humedad es la fracción de **licor**, no «todo lo que no es el soluto». El
licor lleva soluto disuelto, y la composición de la corriente lo suma con el de
los cristales. Por eso una torta declarada al 35 % de licor sale con un 34,94 %
de «no aspirina»: la diferencia es la aspirina que venía disuelta en ese licor.
Para leer la fracción de licor desde una corriente resuelta hay que usar el agua
como trazador, como hacen las pruebas.

### Los bordes

- Si no hay licor suficiente para la humedad pedida, la torta se lleva todo el
  que hay y el licor madre sale en cero, en vez de inventar masa.
- Si no cristalizó nada, la humedad no tiene sobre qué actuar.
- Una humedad fuera de `[0, 1)`, o no finita, es un error del bloque, no un valor
  que se corrige en silencio.
- El reparto es proporcional, así que la composición del licor es la misma en los
  dos puertos y el soluto total no cambia al mojar la torta.

## Qué pasó con los ejemplos

Lo que el PR mueve y lo que no:

| | Antes | Después |
|---|---|---|
| `gate_examples.py` solo con el cambio del motor | 67/67 | **67/67, ninguna entrada movida** |
| Entradas del golden que cambian en todo el PR | — | **solo `aspirin`** |
| Veredicto y VPN de los 11 ejemplos con sólidos | — | **10 idénticos** |

La única entrada que se mueve es `aspirin`, y se mueve porque **se reescribió su
diagrama**, no por el cambio del motor: un bloque menos (TK-101) y una corriente
menos. Su VPN pasa de −37,554 a −37,339 M USD, +0,216 M, porque desaparece el
capex del tanque; el veredicto sigue siendo INVIABLE en los dos casos.

Conviene decirlo claro: **el VPN de `aspirin` no juzga el proceso**. El ejemplo no
declara precio ni del producto ni de las materias primas, así que ese número es
capex más utilidades con signo menos. Otros diez ejemplos del catálogo están
igual, entre ellos `salt_crystal`. Antes de citar cualquier cifra económica de
este diagrama hay que ponerle precios con fuente.

El ejemplo quedó más simple y más honesto: ocho bloques en vez de nueve, el licor
madre va directo a residuo, el filtro tiene `solids_recovery` en 1 porque no
inventa ninguna pérdida, y toda la pérdida de producto la explica la curva de
solubilidad. El rendimiento pasa de 94,06 % a **94,15 %** de lo teórico, porque la
aspirina disuelta en el licor que se va con la torta termina en el producto.

## Lo que sigue faltando

El filtrado sale **sin aspirina disuelta**, porque `solve_separators` sigue
tratando como sólido todo lo listado en `solid_components`. Uno saturado de
verdad se llevaría unas 1,3 t/año, un 0,1 % del producto. Arreglarlo es la otra
salida que estaba anotada en E7: que el filtro lea la curva y no cuente como
sólido lo que está en disolución. Mete termodinámica en un bloque que hoy es puro
reparto declarado, así que queda como **E8**, aparte.

## Cómo está sujeto

- 18 pruebas en `tests/test_e7_torta_del_cristalizador.py`. La primera es la que
  más importa: que por defecto la descarga siga siendo cristales secos.
- 24 pruebas en `tests/test_e6_ejemplo_aspirina.py`, adaptadas al tren nuevo.
- `crystallizer_cake_moisture` declarado como campo aditivo en
  `tests/test_component_balance.py`, como se hizo con `wash_efficiency` en E4.
- Barrido completo contra `main`: cero fallos nuevos.
