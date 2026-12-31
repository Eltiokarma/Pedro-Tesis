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
> febrero de 2026. Valor unitario medio f.o.b. planta, 2025 (estimado):
> **sal de evaporación al vacío y de paila abierta, 260 USD/t**; sal solar,
> 150; sal de roca, 54; **sal en salmuera, 11 USD/t**.

Este diagrama evapora salmuera y cristaliza, o sea que su producto es
inequívocamente **sal de evaporación al vacío**: 260 USD/t. Y su alimentación es
salmuera: 11 USD/t. Usar los 150 de la sal solar o los 54 de la de roca sería
barato y estaría mal, porque son otros procesos; hay una prueba que lo vigila.

**Y con el precio bueno el veredicto dice algo que vale la pena saber.** Los
ingresos son 52 062 USD/año y la salmuera cuesta 110 000: **el diagrama no paga
ni su propia materia prima**, antes de contar utilidades ni mano de obra. No es
el precio de la sal: es que el diagrama es de **un solo paso** y tira el licor
madre con el 26,4 % de sal, así que recupera el 7,7 % del cloruro que entra. Una
planta real recircula ese licor. El veredicto ahora señala el diseño, que es
justo para lo que sirve un veredicto.

Ningún número físico se movió: un precio no es una magnitud, y el golden no
cambia.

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
