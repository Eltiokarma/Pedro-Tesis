# E12 — Componentes de la acetilación de la anilina, con fuente

Tarea E12 del Frente E. Añade la **acetanilida** a la base de componentes y pone
**fuente** a las entalpías de formación de la **anilina**, que estaban cargadas
sin ella. Es el primer paso del segundo laboratorio de química orgánica que
entra al simulador, después del de la aspirina.

No toca ningún ejemplo ni ninguna reacción: `gate_examples.py` da 67/67 antes y
después. La reacción es E13 y el diagrama es E15.

## Por qué este laboratorio

La acetilación de la anilina con anhídrido acético es la pareja clásica de la
síntesis de aspirina en el laboratorio de orgánica, y tiene una ventaja que la
aspirina no tiene: **está mucho mejor medida**. La acetanilida trae dos
determinaciones independientes de su entalpía de formación que concuerdan a
0,1 kJ/mol, y su calor de acetilación está medido directamente, no derivado. Es
un caso donde los números no hay que pelearlos.

Esa diferencia tiene historia dentro de este repo: fue justamente la acetanilida
la que destapó que el ΔfH° de la aspirina estaba mal (ver
`docs/E10_SIGNO_DE_LAS_HIDROLISIS_DEL_NIST.md`).

## Acetanilida (C8H9NO)

| Dato | Valor | De dónde sale |
|---|---|---|
| MW | 135,16 g/mol | fórmula |
| Punto de fusión | 114,85 °C (388 ± 2 K) | NIST, promedio de nueve valores |
| Punto de ebullición | 304,0 °C (577,2 K) | Weast y Grasselli, 1989 |
| ΔfH°(sólido) | **−209,4 ± 1,0 kJ/mol** | **Johnson, 1975**, combustión en bomba |
| ΔfH°(sólido), 2ª | −209,5 ± 1,5 kJ/mol | Sato-Toshima y col., 1983, bomba rotatoria |
| Cp(sólido, 298,15 K) | **179,3 J/mol·K** | **Nilsson y Wadsö, 1986**, medido |
| Cp(sólido), medio 0–100 °C | 191,6 J/mol·K | Satoh y Sogabe, 1941, medido |
| ΔfusH | 21,4 kJ/mol a 386,9 K | Chen, Tang y col., 2005, por DSC |
| ΔfusH, 2ª | 21,67 kJ/mol a 387,5 K | Domalski y Hearing, 1996 |

Todo del NIST WebBook, https://webbook.nist.gov/cgi/cbook.cgi?ID=C103844. El
punto de fusión lo confirma la OCDE por el método TG 102 (113,7 °C) y el CRC
71ª ed. (114,3 °C).

**Dos determinaciones de la ΔfH° que caen a 0,1 kJ/mol una de otra, por métodos
distintos.** Eso es lo que deja el valor fuera de discusión, y es exactamente lo
que le faltaba al de la aspirina.

### El Cp sólido: estimado, pero anclado y comprobado

No hay una curva Cp(T) publicada que se pudiera conseguir, así que se usa la
correlación de Laštovka, Fulem, Becerra y Shaw (2008) por variable de similitud,
la misma que E1 usó para la aspirina. Pero aquí hay con qué sujetarla:

1. **Anclaje.** La correlación cruda da 165,8 J/mol·K a 298,15 K, un **8,1 % por
   debajo** de los 179,3 medidos. Se multiplica toda la curva por **1,081433**
   para que pase por ese punto.
2. **Comprobación independiente, sobre un rango que el anclaje no vio.** La curva
   anclada promedia **193,8 J/mol·K entre 0 y 100 °C**. Satoh y Sogabe (1941)
   midieron **191,6** como valor medio en ese mismo intervalo. **1,1 % de
   diferencia.** El anclaje usó un solo punto a 25 °C; que el promedio sobre
   100 grados caiga tan cerca dice que la *forma* de la curva también sirve.

El 8,1 % que queda baja la correlación es del mismo orden que el 10,2 % que E1
midió sobre el ácido salicílico. Con tres compuestos aromáticos sólidos, el
sesgo del método ya se ve como sesgo y no como accidente.

La entrada sigue marcada `"data_quality": "estimated"` en
`caloric_condensed.json`, y el auditor sigue avisando (`property_model`). Es lo
honesto: la curva está anclada, no medida. Fuera de 273,15–373,15 K el Cp se
mantiene en el límite y el auditor avisa (`property_range`).

## Anilina (C6H7N): lo que se arregló

La entrada ya existía, con `dH_f_gas_298K = 87.0` y `dH_f_liq_298K = 31.0`,
**sin citar fuente**. Después de lo que pasó con la aspirina, un número sin
fuente en Capa 3 es una deuda, no un dato.

Los valores publicados son de Hatton, Hildenbrand y col. (1962), por combustión
en bomba, los dos del mismo trabajo:

- ΔfH°(líquido) = **31,3 ± 0,84 kJ/mol**
- ΔfH°(gas) = **87,03 ± 0,88 kJ/mol**

Se cargan esos, con la cita. Y se comprueban solos de dos maneras:

- **Por combustión.** Los mismos autores midieron ΔcH°(l) = −3393,1 ± 1,0. Con
  C6H7N + 7,75 O2 → 6 CO2 + 3,5 H2O + 0,5 N2 y las referencias del CO₂ (g,
  −393,51) y del agua (l, −285,83), desde 31,3 salen −3392,8. Cae dentro de la
  incertidumbre.
- **Por la diferencia gas-líquido.** 87,03 − 31,3 = 55,7 kJ/mol, que es la
  entalpía de vaporización a 298 K, del orden de lo tabulado.

El cambio de 31,0 a 31,3 **no mueve nada hoy**: ninguna reacción ni ningún
ejemplo del catálogo usa anilina. `gate_examples.py` da 67/67. Se hace ahora
porque E13 va a construir una reacción con ella, y conviene que el número con el
que se construya sea el publicado y no uno redondeado por alguien, alguna vez.

## Lo que falta para poder montar el laboratorio

**La solubilidad de la acetanilida en agua, que es lo que decide la
cristalización.** El laboratorio real recristaliza la acetanilida en agua
caliente, así que sin curva no hay cristalizador. Lo que se consiguió son puntos
sueltos, y **no concuerdan entre sí**:

| T (°C) | Solubilidad | Unidad | Fuente |
|---:|---:|---|---|
| 16 | 0,47 | g/100 g de disolución saturada | Greenish y Smith, 1903 |
| 25 | 0,54 | g/100 g de disolución saturada | Holleman y Antusch, 1894 |
| 30 | 0,69 | g/100 g de disolución saturada | Seidell, 1907 |
| 20 | 4 | g/L | Hoechst AG, hoja de seguridad, 1994 |
| 25 | 5,4 | g/L | HSDB, 2000 |
| 25 | 6,390 | g/L | HSDB, 2000 |

Los tres primeros están compilados en Seidell, *Solubilities of inorganic and
organic compounds*, 2ª ed., Van Nostrand, 1919 (dominio público); los otros, en
el expediente de la OCDE. Hay un cruce que tranquiliza: los 0,54 g/100 g de 1894
y los 5,4 g/L del HSDB son el mismo número con densidad ≈ 1, así que el valor
cerca de 25 °C está razonablemente establecido y los 6,390 quedan aparte.

Lo que no se puede hacer es ajustar una van't Hoff a los tres puntos de Seidell y
presentarla como curva medida. Por tramos da:

- de 16 a 25 °C → ΔH de disolución **+11,05 kJ/mol**
- de 25 a 30 °C → ΔH de disolución **+36,85 kJ/mol**

**Un factor tres entre dos tramos contiguos.** Son tres investigadores distintos
de tres décadas distintas, así que la dispersión incluye diferencias entre
laboratorios, no solo la curvatura real. Es la misma lección de E10: datos
compilados que no se comprueban entre sí no sirven de base.

Existe una medición moderna que cubre 288,15 a 313,15 K (Pawar y Kale,
«Solubility of acetanilide in pure and mixed solvents…»), pero **no se pudo leer
desde el entorno de trabajo**: ni academia.edu, ni Semantic Scholar, ni el PDF de
la revista respondieron. Conseguirla es la tarea **E14**.

## Cómo está sujeto

`tests/test_e12_componentes_acetanilida.py`, agrupado por lo que puede romperse:

- Que los dos componentes estén y los lea el motor.
- Que el Cp pase exactamente por el punto medido a 298,15 K.
- Que la curva anclada promedie 193,8 entre 0 y 100 °C, el contraste contra
  Satoh y Sogabe.
- Que el factor de anclaje sea el que corresponde a los dos números medidos, y no
  uno puesto a mano.
- Que la ΔfH° cargada sea la medida y que la segunda determinación esté escrita.
- Que la anilina cite fuente y cuadre con su calor de combustión.
- Que la entrada siga marcada como estimada, para que el auditor avise.
