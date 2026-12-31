# E15 — El laboratorio de la acetanilida, de punta a punta

Tarea E15 del Frente E. Añade `acetanilide` al catálogo: la acetilación de la
anilina con anhídrido acético por el método de Lumière-Barbier, escalada a
1000 t/año de anilina (114 kg/h).

Encadena cinco tareas anteriores: **E12** (los componentes), **E13** (la reacción
R037), **E7** (la torta del cristalizador), **E4** (el lavado) y **E5** (el tope
de temperatura del secador).

**Las unidades de caudal son t/año**, que es lo que guarda `mass_flow` en el
motor (8760 h de operación al año). 1000 t/año son 114 kg/h: es una planta chica,
del tamaño de un piloto grande, y por eso casi todos los equipos quedan en el
piso de su correlación de costo.

## La decisión de diseño: precipitación por dilución, no por enfriamiento

Este ejemplo podría no existir. La curva de solubilidad de la acetanilida en agua
**no se consiguió** (tarea E14), y un laboratorio que recristaliza en agua
caliente parece pedir una cristalización por enfriamiento, o sea la curva.

No la pide, y conviene entender por qué.

**La acetanilida apenas se disuelve en agua**: 0,005429 kg por kg a 25 °C. La
reacción fabrica 1379 t/año en 2500 t/año de agua, o sea unas **100 veces más de
la que el medio puede sostener**. La sobresaturación la crea la propia reacción,
no el enfriamiento. El sólido precipita porque no cabe disuelto, y la temperatura
solo decide cuánto se queda en el licor.

Por eso el bloque declara la solubilidad como **escalar a su temperatura de
operación**, que es como el motor trabajaba antes de que E2 añadiera las curvas,
y el ejemplo no necesita S(T). Lo que queda pendiente de E14 es modelar la
recristalización en agua caliente del procedimiento real, que sí es un
enfriamiento y sí necesita la curva.

### El escalar, y de dónde sale exactamente

> **0,005429 kg de acetanilida por kg de agua a 25 °C**

Sale de **0,54 g por 100 g de disolución saturada** (Holleman y Antusch, 1894,
compilado en Seidell, *Solubilities of inorganic and organic compounds*, 2ª ed.,
Van Nostrand, 1919, de dominio público). La conversión importa: son gramos por
100 g de **disolución**, no de agua, así que el escalar es 0,54/(100 − 0,54) y no
0,0054. La diferencia es medio por ciento, pequeña pero gratuita de evitar.

Lo confirman dos fuentes independientes:

| Fuente | Valor a 25 °C | Equivalente |
|---|---|---|
| Holleman y Antusch 1894, vía Seidell 1919 | 0,54 g/100 g disol. | 5,4 g/L |
| HSDB 2000, vía el expediente de la OCDE | 5,4 g/L | — |
| Rytting 2005, vía Chemeo | log₁₀ WS = −1,40 | 5,38 g/L |

**Tres fuentes independientes en el mismo número.** Eso es lo que falta para la
curva: hay un punto firme, pero no una pendiente.

## El diagrama

| Bloque | Equipo | Qué hace | Qué ejercita |
|---|---|---|---|
| R-101 | Reactor — jacketed agitated | Acetilación a 60 °C en agua, modo `stoich`, conversión 0,95 | **E13**: la reacción R037 |
| CR-101 | Crystallizer | Precipitación a 25 °C con el escalar; descarga una torta con 35 % de licor | **E12**: el Cp sólido, **E7**: la torta |
| FL-101 | Filter — belt | Escurre la torta al 12 % y la lava con 300 t/año de agua | **E4**: el desplazamiento de licor |
| DR-101 | Dryer — drum | Secado a 60 °C hasta 0,5 % de humedad | **E5**: el tope contra la fusión |
| P-101 a P-104 | Pump — centrifugal | Impulsan la anilina, el anhídrido, el agua de proceso y la de lavado | — |

Cuatro bombas, una por cada alimentación, porque **los cuatro feeds son
líquidos**: la anilina funde a −6 °C, así que ninguno entra por faja. En el
ejemplo de la aspirina el ácido salicílico es sólido y va exento, por eso allí son
tres.

Los tres reactivos entran directo al reactor, por sus tres puertos de
alimentación: así es el procedimiento, la anilina en agua y el anhídrido encima.

## Lo que sale

Con 1000 t/año de anilina y 1151,0 t/año de anhídrido acético (1,05:1 molar, el
ligero exceso del manual):

- **Producto**: 1379,5 t/año (157 kg/h) al **99,18 % de acetanilida**, 0,50 % de
  humedad, 0,25 % de ácido acético.
- **Rendimiento**: **94,28 %** del máximo teórico sobre la anilina (1451,3
  t/año), que es 95 % de conversión por 99,24 % de recuperación.
- **Duties**: reactor **−17,13 kW**, cristalizador −15,51 kW, secador +16,09 kW.
- **La pérdida**: 10,5 t/año de acetanilida disuelta se van con el licor madre, y
  es exactamente lo que el escalar dice que cabe en esa agua.

**Al reactor hay que enfriarlo**, y ésa es la diferencia de diseño con la
aspirina. R037 libera 100,9 kJ/mol; R036, 2,8. Donde el reactor de aspirina pide
+7,75 kW de calefacción, éste pide 17,13 kW de refrigeración.

El lavado de E4 se ve trabajando: el ácido acético cae de 6,53 % en la torta que
sale del cristalizador a 0,22 % en la escurrida y lavada, mientras que en el licor
madre queda al 18,64 %.

## Qué está estimado y qué no se modela

1. **El exceso de anhídrido sale como anhídrido sin reaccionar.** En el medio
   acuoso real se hidroliza a ácido acético casi de inmediato. Los dos se van con
   el licor madre, así que **el producto no cambia**, pero la composición del
   licor sí: donde el diagrama dice 3,34 % de anhídrido, en la práctica habría
   ácido acético. Modelarlo pide una segunda reacción en el mismo bloque.
2. **No están el acetato de sodio ni el ácido clorhídrico** del procedimiento
   real, que son los que mantienen la anilina en disolución al principio. El
   diagrama los omite y arranca con la anilina ya dispersa en el agua.
3. **El Cp sólido de la acetanilida es estimado y anclado** (E12), con
   `data_quality: estimated`, así que el auditor marca `property_model` en las
   corrientes que la llevan. El aviso es correcto y tiene que quedarse.
4. **La recristalización en agua caliente no está en el diagrama.** Es la parte
   que sí necesita la curva S(T) de E14.
5. **Las pérdidas por finos no están modeladas**, y el filtrado sale sin
   acetanilida disuelta, porque el motor trata como sólido todo lo listado en
   `solid_components`.
6. **Cinco de los ocho equipos quedan en el piso de su correlación de costo.** A
   114 kg/h la planta es chica: el cristalizador (1 m³), el filtro de banda
   (10 m²) y las tres bombas están por debajo del tamaño más chico que cubre
   Turton. Su costo de compra es el del piso y no debe leerse como una cotización.
7. **El ejemplo no declara precio de producto ni de materias primas**, así que su
   VPN y su veredicto no juzgan el proceso. Con E9 el motor lo avisa en vez de
   dar un `INVIABLE` a secas.

## Cómo está sujeto

`tests/test_e15_ejemplo_acetanilida.py`, agrupado por lo que puede romperse:

- Que el registry lo cargue, que resuelva sin error de masa y que no deje avisos
  del auditor más allá del `property_model` honesto.
- **Que el escalar sea el del dato publicado**, con la conversión desde gramos por
  100 g de disolución, y no un número puesto a mano.
- Que la sobresaturación venga de la reacción: en el crudo hay más de cincuenta
  veces la acetanilida que el agua puede sostener.
- Que la pérdida del licor madre sea la que manda el escalar.
- El rendimiento, la pureza, el lavado de E4 trabajando, el duty negativo del
  reactor y la distancia del secador al punto de fusión.
- Que los cuatro feeds líquidos entren por bomba.
- Que el documento siga diciendo lo que no se modela.
