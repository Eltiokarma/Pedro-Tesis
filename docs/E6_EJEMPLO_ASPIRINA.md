# E6 — El ejemplo de la aspirina, de punta a punta

Tarea E6 del Frente E, y la prueba de que el frente sirve para algo: un diagrama
que corre entero con los datos que cargaron E1 a E5. Es el laboratorio de química
orgánica de la aspirina, escalado a 1000 t/año de ácido salicílico.

**Las unidades de caudal son t/año**, que es lo que guarda `mass_flow` en el
motor (`flowsheet_model.py`, con 8760 h de operación al año). 1000 t/año son
114 kg/h: es una planta chica, del tamaño de un piloto grande, y por eso casi
todos los equipos quedan en el piso de su correlación de costo. Donde ayuda a
leer, el equivalente en kg/h va entre paréntesis.

Clave del ejemplo: `aspirin`. Archivo: `data/examples/aspirin.json`.

## El tren, bloque por bloque

Seis bloques de proceso y tres bombas de alimentación. Las bombas no son
decoración: el repo exige que todo feed líquido entre al proceso por un impulsor
(`tests/test_examples_start.py`, «nada fluye sin bomba»). El ácido salicílico
entra sólido, por faja, y queda exento; por eso son tres y no cuatro.

| Bloque | Equipo | Qué hace | Qué de E1–E5 ejercita |
|---|---|---|---|
| R-101 | Reactor — jacketed agitated | Acetilación a 90 °C, modo `stoich`, conversión 0,95 | **E3**: la reacción R036 |
| MX-101 | Mixer — inline | Temple con 6000 t/año de agua a 5 °C | — |
| CR-101 | Crystallizer | Cristalización por enfriamiento a 5 °C | **E2**: la curva S(T), **E1**: el Cp sólido |
| TK-101 | Mixer — impeller | Tanque de magma: junta cristales y licor madre | — |
| FL-101 | Filter — belt | Filtrado con lavado de torta, 300 t/año de agua | **E4**: el desplazamiento de licor |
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
disuelta a 5 °C en el agua del temple (12,239237 de 1239,129336 t/año).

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

Con 1000 t/año de ácido salicílico y 1515,2 t/año de anhídrido acético (2,05:1
molar, la receta del manual escalada):

- **Producto**: 1236,0 t/año (141 kg/h) al 99,26 % de aspirina, 0,50 % de humedad.
- **Rendimiento**: 94,06 % de lo teórico (1304,3 t/año), que es 95 % de conversión
  por 99,01 % de cristalización.
- **Duties**: reactor +7,75 kW, cristalizador −10,66 kW, secador +15,34 kW. Hay
  que meterle calor al reactor: con el ΔH medido que cargó E10, la acetilación es
  casi termoneutra (−2,8 kJ/mol) y apenas aporta al calentamiento de 25 a 90 °C.
  Con el valor derivado de E1 este duty daba +2,04 kW.
- **Torta**: 88 % de aspirina, 11,79 % de líquido, con el salicílico sin
  reaccionar en 0,01 % y el acético en 0,07 %. En el licor madre están diez veces
  más concentrados: eso es el lavado de E4 haciendo su trabajo.

## Qué está estimado y qué es una aproximación

Esto es lo que el ejemplo **no** puede afirmar, y conviene leerlo antes de usar
sus números para nada serio.

1. **La entalpía de formación de la aspirina está medida, y cambió en E10.** Hasta
   entonces era un valor **derivado** de un calor de hidrólisis del NIST, −762,6,
   y estaba 26,2 kJ/mol fuera del medido por Xu y col. (2004), −736,41 ± 1,30
   kJ/mol (DOI `10.1023/B:JTAN.0000028027.37960.8A`). Lo que lo decide es que esos
   autores midieron también el calor de combustión, −3945,26 ± 2,63, y solo el
   valor medido lo reproduce: desde −736,41 salen −3948,50, mientras que desde
   −762,6 saldrían −3922,34. **R036 pasó de −29,0 a −2,8 kJ/mol**: la
   acetilación queda casi termoneutra, lo que sorprende frente a los −100,9
   medidos de la acetilación de la anilina, pero son enlaces distintos (una amida
   contra un éster de fenol). **Esto no toca el rendimiento de este ejemplo**:
   R-101 resuelve por conversión declarada, así que lo que cambió es el duty del
   reactor, que ahora es bastante mayor porque la exotermia ya no cubre el
   calentamiento de la carga. El detalle está en
   `docs/E10_SIGNO_DE_LAS_HIDROLISIS_DEL_NIST.md`.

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
   1000 t/año, o sea 114 kg/h, la planta es chica: el mezclador en línea (0,1 m³), el tanque de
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
