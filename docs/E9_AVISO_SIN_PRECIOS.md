# E9 (primer paso) — un veredicto sin precios no se lee como un juicio

Once de los 67 ejemplos del catálogo **no declaran precio de producto**. Su VPN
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

Son `agitated_blend`, `aspirin`, `axial_compressor`, `cw_natural`,
`gas_expander`, `lazo_vapor_lacteo`, `nuclear`, `rankine` y `salt_crystal`.

**Sin ingresos pero con ahorro** (dos ejemplos). Alguna utilidad entra con costo
negativo, así que el veredicto **sí** juzga algo y se mantiene. Lo que no puede
quedar implícito es qué juzga:

> El caso no declara precio de producto. Lo que juzga este veredicto es un ahorro
> de utilidades de 11.289.644 USD/año, no la venta de un producto: léelo como un
> retrofit, no como un proyecto que se sostiene solo.

Son `reformer_whb` y `steam_turbine`.

En los 56 ejemplos que sí declaran precios, `veredicto_aviso` es `None` y no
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

## Lo que falta

**Ponerle precio con fuente a los once**, uno a uno. Eso es el resto de E9, y es
trabajo de datos, no de código: cada precio necesita una fuente citable, como
los 355 USD/t del metanol que cargó D26.1. Hasta entonces el aviso dice la verdad
y el veredicto no miente.

## Cómo está sujeto

`tests/test_e9_aviso_sin_precios.py`, 21 pruebas:

- Los nueve sin nada pierden el veredicto y traen el porqué.
- Los dos de ahorro lo conservan y lo explican.
- `reformer_whb` sigue dando VIABLE con cero ingresos, que es el caso que hay que
  no perder de vista.
- **El aviso no sale en los 56 que declaran precios**, comprobado recorriendo el
  catálogo entero.
- La función sola: sin ingresos, con ahorro, con ingresos, un ahorro de redondeo
  que no cuenta, y valores que no son números.
