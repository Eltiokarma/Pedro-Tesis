# E9 (primer paso) — un veredicto sin precios no se lee como un juicio

Once de los 68 ejemplos del catálogo **no declaraban precio de producto**. Su VPN
es capex más gastos con signo menos, y aun así el motor devolvía un `VIABLE` o
un `INVIABLE` a secas, igual que en un caso con ingresos de verdad.

Eso hace que la misma palabra signifique cosas distintas según el ejemplo, y
quien lee no tiene cómo saber cuál le tocó. Es peor que no decir nada.

Este PR **no les pone precio a los once**: eso es lo caro y va uno a uno, con
fuente. Lo que hace es lo barato y lo que más rinde, que es avisar.

## El caso que mejor muestra el problema

`reformer_whb` daba **VIABLE con VPN +18,8 M USD y cero ingresos declarados**.

Nadie que lea eso se entera de que no hay ningún producto vendido en el
diagrama. El número sale de que la caldera de recuperación exporta vapor, y ese
vapor entra en la economía como una **utilidad de costo negativo**, −11,3 M
USD/año. Es un flujo de valor real, pero es un **ahorro**, no una venta: el caso
se sostiene como retrofit de una planta que ya existe, no como un proyecto que se
paga solo.

## Lo que hace ahora el motor

El resultado económico trae un campo nuevo, `veredicto_aviso`, y hay **dos
casos**, que no son el mismo:

**Sin ingresos y sin ahorro** (nueve ejemplos). El veredicto no juzga nada, así
que se reemplaza por `SIN JUICIO — el caso no declara precio de producto`, con el
aviso:

> El caso no declara precio de producto ni ahorro de utilidades, así que el VPN
> es capex más gastos con signo menos y el veredicto no juzga el proceso. Para
> juzgarlo hay que ponerle precio con fuente a su producto.

Son `acetanilide`, `agitated_blend`, `aspirin`, `axial_compressor`,
`cw_natural`, `gas_expander`, `lazo_vapor_lacteo`, `nuclear` y `rankine`.

**Sin ingresos pero con ahorro** (dos ejemplos). Alguna utilidad entra con costo
negativo, así que el veredicto **sí** juzga algo y se mantiene. Lo que no puede
quedar implícito es qué juzga:

> El caso no declara precio de producto. Lo que juzga este veredicto es un ahorro
> de utilidades de 11.289.644 USD/año, no la venta de un producto: léelo como un
> retrofit, no como un proyecto que se sostiene solo.

Son `reformer_whb` y `steam_turbine`.

En los 57 ejemplos que sí declaran precios, `veredicto_aviso` es `None` y no
cambia nada. Eso importa: un aviso que sale siempre deja de leerse.

## Dónde se ve

- **En el resultado**, como `economics["veredicto_aviso"]`, para quien use el
  motor por código o exporte el JSON.
- **En el panel de economía**, pegado al veredicto y en ámbar, donde no se puede
  saltear. No en una nota al pie: la idea es que no se pueda leer la palabra sin
  leer la salvedad.

## Lo que no cambia

- Ningún número. El VPN, la TIR, el payback y el ROI son los mismos; `SIN JUICIO`
  reemplaza una etiqueta, no un cálculo.
- `profitability_indicators` sigue devolviendo `VIABLE`/`INVIABLE` como siempre.
  El aviso se arma en `simulate_engine`, que es donde se conoce el desglose de
  opex y se puede distinguir el ahorro.
- El golden no guarda el veredicto, así que `gate_examples.py` da 67/67.

## Los precios, uno a uno

El resto de E9 es trabajo de datos: cada precio necesita una fuente citable, como
los 355 USD/t del metanol que cargó D26.1.

### `salt_crystal` — hecho

El primero, porque tenía la fuente más limpia. La sal es un mineral que el USGS
publica todos los años, gratis y con método:

> U.S. Geological Survey, *Mineral Commodity Summaries*, capítulo «Salt»,
> febrero de 2026. Valor unitario medio f.o.b. **mina y planta**, a granel, en
> perdigones y envasada, columna de **2024**: **sal de evaporación al vacío y de
> paila abierta, 259,69 USD/t**; sal solar, 152,87; sal de roca, 52,95;
> **sal en salmuera, 10,56 USD/t**.

Se toma 2024 y no 2025 por dos razones. La ficha marca 2025 con una «e» de
estimado y deja 2024 sin marcar, o sea medido. Y 2024 es además el año base con
el que el motor escala los costos de capital, así que precio e inversión quedan
en el mismo año.

Este diagrama evapora salmuera y cristaliza, o sea que su producto es
inequívocamente **sal de evaporación al vacío**: 259,69 USD/t. Usar los 152,87 de
la sal solar o los 52,95 de la de roca sería barato y estaría mal, porque son
otros procesos; hay una prueba que lo vigila.

#### La base de la salmuera, que casi se me pasa

Los 10,56 USD/t de la salmuera **no son por tonelada de salmuera**. El
*Minerals Yearbook* del USGS lo dice así:

> «Data for brine production and consumption represent anhydrous salt content
> only and not the weight of the water.»

Y la comprobación cuadra: en 2019 el propio capítulo da 135 millones de dólares
entre 17,9 millones de toneladas, o sea 7,54 USD/t, contra los 7,56 de su tabla
de valor unitario. Misma base.

Así que el precio es por tonelada de **sal contenida**. Esta corriente lleva
salmuera al 26 % de NaCl, así que lo que corresponde cargarle por tonelada de
salmuera es 10,56 × 0,26 = **2,7456 USD/t**. Ponerle 10,56 cobraría también el
agua, que son casi tres cuartas partes de la corriente: 105 600 USD/año en vez de
27 456. Hay una prueba que vigila que nadie lo «corrija» de vuelta.

#### Y el veredicto dice algo distinto de lo que dije primero

Con el agua cobrada de más yo había afirmado que el diagrama no podía pagar ni su
propia materia prima. **Era falso, y era mi error.** Con la base buena:

| | USD/año |
|---|---|
| Ingresos, 200,24 t de sal | 52 000 |
| Salmuera, 2 600 t de sal contenida | 27 456 |
| Utilidades | 61 573 |
| **Mano de obra** | **700 000** |

O sea que **sí paga su materia prima**, y casi la paga dos veces. Lo que lo
hunde es la mano de obra: un diagrama que vende 52 000 USD/año de sal paga
700 000 de operadores, catorce veces sus ingresos, con una inversión de apenas
400 719 USD.

El problema de fondo sigue siendo el mismo, y es de diseño, sólo que ahora se ve
por dónde: el diagrama es de **un solo paso** y tira el licor madre con el 26,4 %
de sal, así que recupera el 7,7 % del cloruro que entra. Es demasiado chico para
el personal que necesita. Una planta real recircula ese licor, y con eso sube los
ingresos sin subir la mano de obra. El veredicto señala el diseño, que es justo
para lo que sirve un veredicto.

Ningún número físico se movió: un precio no es una magnitud, y el golden no
cambia. El VPN sí, en dos pasos: de −13 218 293 a −13 185 420 USD al pasar a la
columna de 2024, y de ahí a **−12 594 822** al cobrar sólo la sal contenida.
Los dos lo mejoran, y el primero lo hace aunque el precio del producto baje,
porque la salmuera que entra pesa mucho más que la sal que sale. El veredicto no
se mueve en ninguno de los dos: sigue INVIABLE, por la mano de obra.

### Lo que sigue

Quedan diez. Dos de ellos, `reformer_whb` y `steam_turbine`, **no necesitan
precio de producto**: viven de un ahorro de utilidades y el aviso ya lo explica.
De los otros ocho, varios no son plantas de producto sino equipos de servicio
(`axial_compressor`, `gas_expander`, `cw_natural`, `rankine`, `nuclear`), así que
lo que habría que ponerles es un precio de electricidad o de agua de
enfriamiento, no de producto. Los que sí tienen producto de mercado son
`aspirin` y `agitated_blend`.

## Cómo está sujeto

`tests/test_e9_aviso_sin_precios.py`, 21 pruebas:

- Los nueve sin nada pierden el veredicto y traen el porqué.
- Los dos de ahorro lo conservan y lo explican.
- `reformer_whb` sigue dando VIABLE con cero ingresos, que es el caso que hay que
  no perder de vista.
- **El aviso no sale en los que declaran precios**, comprobado recorriendo el
  catálogo entero.
- La función sola: sin ingresos, con ahorro, con ingresos, un ahorro de redondeo
  que no cuenta, y valores que no son números.
