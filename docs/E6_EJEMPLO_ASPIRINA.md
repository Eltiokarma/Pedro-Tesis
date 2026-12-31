# E6 — El ejemplo de la aspirina, de punta a punta

Tarea E6 del Frente E, y la prueba de que el frente sirve para algo: un diagrama
que corre entero con los datos que cargaron E1 a E5. Es el laboratorio de química
orgánica de la aspirina, escalado a 1000 kg/h de ácido salicílico.

Clave del ejemplo: `aspirin`. Archivo: `data/examples/aspirin.json`.

## El tren, bloque por bloque

Seis bloques de proceso y tres bombas de alimentación. Las bombas no son
decoración: el repo exige que todo feed líquido entre al proceso por un impulsor
(`tests/test_examples_start.py`, «nada fluye sin bomba»). El ácido salicílico
entra sólido, por faja, y queda exento; por eso son tres y no cuatro.

| Bloque | Equipo | Qué hace | Qué de E1–E5 ejercita |
|---|---|---|---|
| R-101 | Reactor — jacketed agitated | Acetilación a 90 °C, modo `stoich`, conversión 0,95 | **E3**: la reacción R036 |
| MX-101 | Mixer — inline | Temple con 6000 kg/h de agua a 5 °C | — |
| CR-101 | Crystallizer | Cristalización por enfriamiento a 5 °C | **E2**: la curva S(T), **E1**: el Cp sólido |
| TK-101 | Mixer — impeller | Tanque de magma: junta cristales y licor madre | — |
| FL-101 | Filter — belt | Filtrado con lavado de torta, 300 kg/h de agua | **E4**: el desplazamiento de licor |
| DR-101 | Dryer — drum | Secado a 60 °C hasta 0,5 % de humedad | **E5**: el tope contra la fusión |
| P-101 a P-103 | Pump — centrifugal | Impulsan el anhídrido, el agua del temple y el agua de lavado | — |

### Por qué está TK-101

El bloque `Crystallizer` del motor descarga los cristales por un puerto y el
licor madre por otro, ya separados. Una planta real no hace eso: su cristalizador
manda el magma entero al filtro, y es el filtro el que separa. TK-101 los vuelve
a juntar, que es exactamente el tanque agitado que hay aguas abajo de un
cristalizador de verdad. Sin él, el filtro y el secador no tendrían nada que
hacer, porque los cristales ya habrían salido puros y secos.

Que el cristalizador no pueda descargar una torta es un hueco de fondo del motor,
no un capricho de este ejemplo. Queda anotado como tarea **E7** del roadmap, con
las dos salidas posibles y lo que cuesta cada una.

## El número que hay que cuidar

`solids_recovery` del filtro **no es un número redondo puesto a ojo**: vale
0,9901227119, que es 1 menos la fracción de aspirina que la curva de E2 deja
disuelta a 5 °C en el agua del temple (12,239237 de 1239,129336 kg/h).

La razón es una limitación real del motor: trata como sólido **todo** el
componente listado en `solid_components`, esté disuelto o no. Con una
recuperación inventada, por ejemplo 0,98, el filtro devolvería al producto la
aspirina que la curva manda al licor madre, y el rendimiento dejaría de depender
de la solubilidad. Derivándola de la curva, el filtro reproduce el reparto que
calculó el cristalizador en vez de pisarlo.

Dos consecuencias que hay que tener presentes:

- El valor **depende del punto de operación**. Si se cambia el agua del temple o
  la temperatura del cristalizador, hay que recalcularlo.
- Las **pérdidas por finos no están modeladas**. En el ejemplo, la única aspirina
  que se va con el filtrado es la que estaba disuelta.

`tests/test_e6_ejemplo_aspirina.py` vigila esa igualdad. Si alguien redondea la
recuperación, la prueba se cae antes de que el rendimiento suba en silencio.

## Lo que sale

Con 1000 kg/h de ácido salicílico y 1515,2 kg/h de anhídrido acético (2,05:1
molar, la receta del manual escalada):

- **Producto**: 1236,0 kg/h al 99,26 % de aspirina, 0,50 % de humedad.
- **Rendimiento**: 94,06 % de lo teórico (1304,3 kg/h), que es 95 % de conversión
  por 99,01 % de cristalización.
- **Duties**: reactor +2,04 kW, cristalizador −10,66 kW, secador +15,34 kW. El
  reactor queda casi en cero porque la exotermia de la acetilación cubre casi
  todo el calentamiento de 25 a 90 °C.
- **Torta**: 88 % de aspirina, 11,79 % de líquido, con el salicílico sin
  reaccionar en 0,01 % y el acético en 0,07 %. En el licor madre están diez veces
  más concentrados: eso es el lavado de E4 haciendo su trabajo.

## Qué está estimado y qué es una aproximación

Esto es lo que el ejemplo **no** puede afirmar, y conviene leerlo antes de usar
sus números para nada serio.

1. **La entalpía de formación de la aspirina es derivada, no publicada, y su
   magnitud está en duda.** Sale del calor de hidrólisis de Nelander (1964) por un
   ciclo de Hess, y **el signo de esa entrada del NIST está en cuestión**: en una
   entrada del mismo tipo y autor, la de la acetanilida, el signo tabulado es el
   de la reacción inversa a como está escrita la ecuación, y ahí hay una medición
   que lo demuestra. Las dos lecturas abiertas:

   | Lectura | ΔfH°(ASA, s) | ΔH_rxn de R036 |
   |---|---:|---:|
   | El signo tal cual, que es lo que está cargado | −762,6 kJ/mol | **−29,0 kJ/mol** |
   | El signo invertido, como en la acetanilida | −817,0 kJ/mol | **−83,4 kJ/mol** |

   **Esto no toca el rendimiento de este ejemplo.** La reacción es exotérmica en
   las dos lecturas y R-101 resuelve por conversión declarada, así que lo que
   cambiaría es el duty del reactor, no cuánta aspirina sale. El detalle y cómo
   se zanja están en `docs/E1_COMPONENTES_ASPIRINA.md` y en la entrada R036; es
   la tarea E10 del roadmap.
2. **El Cp sólido de la aspirina es estimado**, por la correlación de Laštovka et
   al. (2008). Sobre el ácido salicílico, que sí tiene Cp medido, el mismo método
   queda 10,2 % bajo, así que el valor real es probablemente ~10 % mayor. Los
   duties del reactor y del secador arrastran esa incertidumbre. El auditor marca
   `property_model` en las corrientes que llevan aspirina, y **ese aviso debe
   quedarse**: un ejemplo de la aspirina sin él estaría mintiendo.
3. **La curva de solubilidad acuosa de la aspirina vale para el orden de
   magnitud, no para afinar.** La literatura da de 3 a 4,6 g/L cerca de 25 °C
   porque la aspirina se hidroliza a salicílico mientras se mide; la monografía
   Biowaiver de la FIP lo da como la causa probable de la dispersión.
4. **El rendimiento es optimista frente al laboratorio real** (60 a 75 %). El
   lavado desplaza licor madre pero no disuelve producto, y no se modela la
   hidrólisis de la aspirina en el agua del temple, que en el laboratorio se lleva
   una parte.
5. **La recristalización en etanol-agua no está en el diagrama.** El cristalizador
   declara un solo componente disolvente, así que la mezcla tendría que entrar
   como una solubilidad efectiva. Es la tarea E2.1.
6. **Seis de los nueve equipos quedan en el piso de su correlación de costo.** A
   1000 kg/h la planta es chica: el mezclador en línea (0,1 m³), el tanque de
   magma (5 kW), el filtro de banda (10 m²) y las tres bombas (1 kW cada una,
   cuando la potencia al eje real va de 0,02 a 0,44 kW) están por debajo del
   tamaño más chico que cubre Turton. Su costo de compra es el del piso de la
   correlación y no debe leerse como una cotización. El ISBL hereda eso.
7. **El motor lleva la torta y el producto seco como fase `liquid`.** Es la
   convención del separador y del secador del motor, la misma que usa `sugar`, no
   una afirmación física sobre un polvo seco.

## Cómo está sujeto

- 21 pruebas en `tests/test_e6_ejemplo_aspirina.py`, agrupadas por lo que puede
  romperse en silencio: que el reparto lo mande la curva y el filtro no lo pise,
  que el lavado siga bajando la impureza, y que los avisos de dato estimado de E1
  sigan saliendo.
- `aspirin` entra en `CLEAN_EXAMPLES` de `tests/test_examples_clean.py`: cero
  hallazgos de balance de componentes, de fase, de pseudo-componentes y de locks
  redundantes.
- Golden congelado en `data/examples/_golden.json`. `gate_examples.py` da 67/67
  verde, y ninguna de las 66 entradas anteriores se movió al añadir ésta.
