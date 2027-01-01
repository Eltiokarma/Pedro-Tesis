# Los siete precios de utilidades: la base, el hueco y el encargo

`econ_defaults.UTILITY_PRICES` tiene siete precios, y **ninguno tiene fuente**.
Este documento no los cambia: fija en qué base hay que ponerlos, deja escrito lo
que sí se pudo comprobar sin fuente externa, y anota exactamente qué hay que
conseguir. Ningún número del catálogo se mueve.

| utilidad | valor | unidad | fuente |
|---|---|---|---|
| `steam_LP` | 20 | USD/t | ninguna |
| `steam_MP` | 25 | USD/t | ninguna |
| `steam_HP` | 28 | USD/t | ninguna |
| `fuel_gas` | 300 | USD/t | ninguna |
| `cooling_water` | 0,30 | USD/t | ninguna |
| `refrigeration` | 8 | USD/t | ninguna |
| `electricity` | 0,08 | USD/kWh | ninguna, y el comentario dice «tarifa industrial PE» |

## La base, que es lo primero que hay que fijar

**Costo entregado a la planta, con el capital dentro, cuando la utilidad se
compra de fuera.** No el costo de generarla.

Importa porque un mismo servicio tiene dos precios muy distintos según lo que se
cuente, y mezclarlos lleva a conclusiones al revés. Pasó mientras se escribía
este documento: se comparó el costo de **operación** de una torre contra un
default que resultó ser un costo **completo**, y la primera conclusión salió
invertida. Está contada abajo, porque el error es más útil que el número.

## El agua de enfriamiento: el único contraste que no necesita fuente externa

`cw_natural` **es** una torre de tiro natural, así que el propio motor dice lo
que cuesta el agua que entrega. Es la única de las siete que se puede contrastar
sin salir del modelo.

El agua entregada son tres corrientes, no seis:

| corriente | t/año | |
|---|---|---|
| `S-red` | 5 028 100 | agua a la red |
| `S-lavador` | 227 615 | agua al lavador |
| `S-sellos` | 151 744 | agua a sellos |
| **suma** | **5 407 459** | **agua de enfriamiento entregada** |
| `S-kero-f`, `S-tol-f`, `S-agua-f` | 430 000 | queroseno, tolueno y agua de proceso **que se enfrían**, no servicio |

Es agua circulante, que es la base que debe medir el 0,30: la alimentación de
retorno `S-retorno` trae 5 600 000 t/año.

El capital tampoco es todo de la torre. Por bloque:

| parte | Cp USD | |
|---|---|---|
| `CT-301`, torre | 1 294 667 | servicio |
| bombas de circulación y válvulas | 44 921 | servicio |
| **servicio** | **1 339 588** | **83,2 %** |
| `E-301`, `E-302`, `E-303` y sus bombas | 271 167 | de los usuarios, 16,8 % |

Como el FCI escala lineal con el Cp por el factor de Lang, al servicio le toca
7 758 811 de los 9 329 393 USD de FCI.

Con eso, y anualizando con los propios defaults financieros del motor:

| | USD/t de agua circulante |
|---|---|
| Solo operación | 0,0920 |
| Operación más capital, 10 % y 10 años | **0,3255** |
| Operación más capital, 10 % y 20 años | **0,2605** |
| Default `cooling_water` | 0,3000 |

**El costo propio de la torre horquilla el default**, entre 0,26 y 0,33 según el
plazo. Eso es **compatible** con el 0,30, y nada más: un ejemplo no valida un
default, y no dice nada de los otros seis. A diez años, que es el plazo del
motor, queda un 9 % por encima.

Queda un resto sin ajustar: los 497 223 USD/año de operación incluyen la
electricidad de las tres bombas de los usuarios. Son bombas chicas, de 4 924,
5 049 y 5 869 USD de Cp, así que pesan menos que la incertidumbre del plazo, pero
quien rehaga la cuenta debe saberlo.

### El error, que vale más que el número

La primera versión de esta cuenta dio **0,0852 USD/t** y concluyó que la torre
entregaba agua a un tercio de lo que el motor cobra. Estaba mal por dos lados: el
denominador sumaba las seis corrientes producto, metiendo 430 000 t/año de
corrientes de proceso que no son servicio, y no contaba capital, que resulta ser
tres veces la operación. Corregidas las dos cosas, la conclusión es la contraria.

La moraleja es la base: comparar un costo de operación con un costo completo da
un factor de cuatro, y el factor no se ve si no se pregunta qué incluye cada
número.

## El doble cobro: se buscó y no hay

Si un diagrama trae su propia torre o caldera y además paga esa utilidad al
precio del default, pagaría el capital dos veces: una por el bloque y otra dentro
del precio. Se buscó en los 68.

Veintiséis ejemplos tienen algún equipo que podría generar una utilidad y además
pagan `cut`, pero casi todos son falsos positivos: **un compresor consume
electricidad, no la genera**. Los candidatos de verdad son seis, y ninguno paga
dos veces:

- **`cw_natural`, `cooling`, `cw_loop`, `lazo_vapor_lacteo`:** cero filas de
  compra de utilidad. Su `cut` entero es electricidad de ventiladores y bombas.
  **No compran el agua que fabrican**: pagan la electricidad de moverla.
- **`boiler_ft`:** compra 1 780,9 t/año de `fuel_gas` a 300 USD/t. Tiene una
  caldera pirotubular y **compra combustible para quemarlo**, que es lo que hace
  una caldera, y vende vapor a 18 USD/t.
- **`rankine`:** 15 t/año a 200 USD/t, un precio declarado en el propio ejemplo
  y no del default. Despreciable.

Resultado negativo, escrito para que nadie lo vuelva a buscar: **los siete
precios se pueden reemplazar sin desenredar nada primero.**

## El encargo

Osinergmin está fuera de alcance desde el entorno de trabajo, así que los
precios peruanos no se pueden traer desde acá. Lo que hace falta está en
`docs/TRABAJOS_SIN_ACCESO.md`. En resumen, dos fuentes, y de ellas se derivan las
otras cinco:

- **Electricidad**, dos precios y no uno, porque la que se compra y la que se
  vende no valen lo mismo. Y hay que mirar qué cubre cada uno: un precio de solo
  energía deja fuera potencia, transmisión y peajes, y no es comparable con lo
  que paga una planta.
- **Gas natural**, que tampoco es un solo número: boca de pozo, transporte y
  distribución.

Con esos dos, el vapor de los tres niveles y la refrigeración se derivan, y se
marcan como derivados.
