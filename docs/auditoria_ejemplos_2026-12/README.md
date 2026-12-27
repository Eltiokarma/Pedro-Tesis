# Auditoría unida de los 66 ejemplos (diciembre de 2026)

**Fecha:** 2026-12-25 · **Estado medido en:** `main` `f47d5c8` · Solo documentos: no se corrigió código ni ejemplos.

Dos auditorías independientes revisaron los mismos 66 ejemplos el mismo día, sobre `eda2553`: la del PR #208 (166 hallazgos
confirmados) y la del PR #206 (129). Este documento las une: junta los repetidos, vuelve a correr cada caso en el `main`
actual y dice qué PR abierto corrige cada cosa.

## Resultado

Los 295 hallazgos quedan en **167**. De ellos, 94 los vieron las dos auditorías por separado, 48 solo la de #208 y 25
solo la de #206. Los 89 no confirmados quedan en 73 ([NO_CONFIRMADOS.md](NO_CONFIRMADOS.md)).

| Tema | Alta | Media | Baja | Total | Vienen de |
|---|---:|---:|---:|---:|---|
| [Calor que nadie paga y servicios a temperatura imposible](CALOR.md) | 5 | 14 | 3 | 22 | 27 de #208 y 26 de #206 |
| [Servicios cobrados dos veces, factor 0,40 y electricidad](COBROS.md) | 4 | 13 | 2 | 19 | 18 de #208 y 22 de #206 |
| [Tamaños fijados, correlaciones de costo y materiales](TAMANOS.md) | 12 | 15 | 1 | 28 | 26 de #208 y 17 de #206 |
| [Precios, costos en cero y documentos desactualizados](PRECIOS.md) | 8 | 8 | 8 | 24 | 22 de #208 y 18 de #206 |
| [Equilibrio, fases y separaciones en química e hidrocarburos](QUIMICA.md) | 12 | 19 | 6 | 37 | 36 de #208 y 25 de #206 |
| [Balances, fases y temperaturas en alimentos, agua, energía y sólidos](ALIMENTOS_AGUA_ENERGIA.md) | 8 | 18 | 11 | 37 | 37 de #208 y 21 de #206 |
| **Total** | **49** | **87** | **31** | **167** | 166 de #208 y 129 de #206 |

- **En `main`:** 150 vigentes, 13 que siguen con otras cifras y 4 ya corregidos por los PR #194, #195 y #196.
- **En los PR abiertos:** 18 quedarían corregidos y otros 16, corregidos en parte (tabla de abajo).
- Los 66 ejemplos resuelven y sus balances de masa globales cierran. Lo que falla está después: servicios, precios, tamaños
  fijados a mano, y fases o equilibrios que el proceso real no permite. **Hoy no conviene usar los veredictos VIABLE o INVIABLE
  de los ejemplos como resultado económico.**

## Por dónde empezar (propuesta; decide Karma)

1. **Datos sueltos, sin tocar el motor:** la gasolina de `talara` a 0 USD/t (PRE-01), el área de `industrial` E-103, que es un
   caudal de vapor (TAM-01), el vapor de `talara` y de `desal` (COB-02 y COB-03) y la soda de `chloralkali_hcl` (PRE-06).
2. **Defectos del motor que tocan muchos ejemplos y no tienen PR:** los consumibles que no llegan al costo, en 26 ejemplos
   (PRE-03); la K de equilibrio sin ΔCp (QUI-01); los aeroenfriadores que pagan agua (CAL-04); la pérdida del motor descontada
   dos veces (COB-04); y los intercambiadores proceso-proceso sin área ni costo (PRE-08).
3. **Decisiones de criterio:** el factor de integración 0,40 (COB-01) y si los tamaños fijados se llevan a escala o se liberan
   (TAM-04 a TAM-14).
4. **Con un libro en la mano:** el factor de presión de los hornos, tabla A.2 de Turton (NC-01). Sigue sin confirmar y #220 no
   lo toca.

## Antes de mergear los PR abiertos

- **#234 quita un costo que sí corresponde en `dist_eth_az`:** toma como repetido el vapor declarado del rehervidor T-101, pero el
  servicio calculado es el de E-101, el precalentador. El rehervidor, 52,9 kW, queda sin cobrar (QUI-06, COB-10).
- **#220 y #230 mueven casi todas las cifras económicas.** Los veredictos «al corregir» de estos documentos valen para el `main`
  de hoy. Por ejemplo, `hda_full` con la fase de S-5-hot corregida da +7,64 M USD en `main`, +0,02 con #220 y −25,31 con #230.
- **#192 y #229 no se unen limpio con `main`.** #192 se midió dejando los dos bloques de avisos que chocan; #229, con sus propios
  datos del lazo lácteo.

| PR | Corrige | Corrige en parte |
|---|---|---|
| #192 | TAM-19 | — |
| #216 | QUI-22, ALI-01 | CAL-02 |
| #220 | TAM-03 | — |
| #223 | QUI-03 | — |
| #224 | — | QUI-04, QUI-17, QUI-24, QUI-25 |
| #225 | QUI-08, QUI-15 | — |
| #226 | QUI-07, QUI-09, ALI-21 | CAL-09, QUI-10, QUI-13 |
| #228 | PRE-05 | — |
| #231 | QUI-05 | QUI-18 |
| #232 | CAL-07, CAL-12, CAL-15 | CAL-06, CAL-14, CAL-16, CAL-17, COB-05, QUI-10 |
| #233 | QUI-14 | — |
| #234 | COB-06, COB-08 | CAL-13, COB-05, COB-10 |

Los PR #205, #219, #227, #229 y #230 no corrigen ningún hallazgo de esta lista; los que cambian cifras están citados en cada uno.
#212 y #221 no se midieron: el primero es solo documentos y el segundo solo cambia el inspector.

## Índice de hallazgos

«Cambió» quiere decir que el defecto sigue y sus cifras son otras. «—» quiere decir que ningún PR abierto lo corrige.
### Calor que nadie paga y servicios a temperatura imposible

Detalle: [CALOR.md](CALOR.md)

| ID | Gravedad | En `main` | Hallazgo | PR abierto que lo corrige |
|---|---|---|---|---|
| CAL-01 | alta | vigente | El regenerador de `gas_sweet` consume 12,3 MW que nadie paga | — |
| CAL-02 | alta | vigente | El calor de 2 600 kW de la columna de `sidedraw` no se cobra | #216 (en parte) |
| CAL-03 | alta | vigente | Las válvulas de expansión calientan la corriente, y ese calor se cobra como vapor | — |
| CAL-04 | alta | cambió | Los aeroenfriadores pagan agua de enfriamiento | — |
| CAL-05 | alta | corregido | Las calderas y el generador de vapor pagaban el vapor que producen | — |
| CAL-06 | media | cambió | Se enfría con agua por debajo de los 30 °C a los que el agua entra | #232 (en parte) |
| CAL-07 | media | cambió | Se calienta con vapor más frío que la salida del proceso | #232 |
| CAL-08 | media | vigente | El recipiente V-101 de `haber_rec` enfría 277 kW sin intercambiador ni servicio | — |
| CAL-09 | media | vigente | Torres y recipientes que retiran calor y no lo cobran | #226 (en parte) |
| CAL-10 | media | vigente | Flashes, un separador y una columna que cambian calor sin servicio | — |
| CAL-11 | media | vigente | Las columnas no pagan el condensador, y el de `ethylene_crk` necesita refrigeración | — |
| CAL-12 | media | vigente | Hornos de fuego directo que pagan vapor, que no alcanza su temperatura | #232 |
| CAL-13 | media | vigente | El aerocondensador de `rankine` y `nuclear` paga agua, y la paga dos veces | #234 (en parte) |
| CAL-14 | media | vigente | La torre de `cooling` paga su propia agua de enfriamiento | #232 (en parte) |
| CAL-15 | media | vigente | El calor de los interenfriadores de los compresores no se cobra | #232 |
| CAL-16 | media | vigente | El enfriador sale a 30 °C con agua que entra a 30 °C, y el aviso no llega al usuario | #232 (en parte) |
| CAL-17 | media | vigente | El horno de `bread` se cobra dos veces, y una con vapor más frío que él | #232 (en parte) |
| CAL-18 | media | vigente | La caldera de recuperación E-FLEXIGAS genera vapor a 250 °C con gas que sale a 200 °C | — |
| CAL-19 | media | vigente | La freidora de `potato_chips` usa vapor a solo 8 °C por encima del aceite | — |
| CAL-20 | baja | vigente | Mezcladores estáticos que pagan calor o frío | — |
| CAL-21 | baja | vigente | El separador de la celda de `chloralkali_hcl` recibe un calor que ya sobra en la celda | — |
| CAL-22 | baja | vigente | Un filtro de `water_treat` aparece consumiendo vapor LP | — |

### Servicios cobrados dos veces, factor 0,40 y electricidad

Detalle: [COBROS.md](COBROS.md)

| ID | Gravedad | En `main` | Hallazgo | PR abierto que lo corrige |
|---|---|---|---|---|
| COB-01 | alta | cambió | El factor de integración térmica 0,40 perdona el 60 % de la energía también donde no hay calor que integrar o donde ese calor ya se vende | — |
| COB-02 | alta | cambió | `talara` paga 4,4 Mt/año de vapor para procesar 0,5 Mt/año de crudo | — |
| COB-03 | alta | vigente | `desal` paga 440 veces el vapor que pide su propio balance, y lo paga dos veces | — |
| COB-04 | alta | vigente | La pérdida del motor se descuenta dos veces en compresores, ventiladores y turbinas | — |
| COB-05 | media | vigente | El combustible del horno se paga dos veces: una fila fija y el servicio calculado | #232 (en parte), #234 (en parte) |
| COB-06 | media | vigente | `urea` paga dos veces la electricidad de sus compresores | #234 |
| COB-07 | media | cambió | `leche_gloria` paga dos veces el vapor de la planta | — |
| COB-08 | media | cambió | `hno3` acredita dos veces el vapor de la caldera de recuperación | #234 |
| COB-09 | media | cambió | `quimpac` cobra la electricidad de la celda 127 veces por debajo de lo que consume | — |
| COB-10 | media | vigente | `dist_eth_az` cobra el agua del condensador dos veces y usa dos precios para el mismo servicio | #234 (en parte) |
| COB-11 | media | vigente | `desal` y `water_treat` cobran más de cien veces la electricidad típica por metro cúbico | — |
| COB-12 | media | vigente | La electricidad que generan las turbinas de `rankine` y `nuclear` no se acredita | — |
| COB-13 | media | cambió | El agitador de `agitated_blend` se compra con 5 kW y consume 0 | — |
| COB-14 | media | corregido | La caldera de `lazo_vapor_lacteo` compraba el vapor que ella misma produce | — |
| COB-15 | media | vigente | `smr_eq` compra vapor de 25 bar a la mitad del precio al que vende vapor de 11 barg | — |
| COB-16 | media | vigente | `sugar` paga vapor vivo en cada uno de sus cinco evaporadores | — |
| COB-17 | media | vigente | Los lodos de `water_treat` salen con 49,8 % de sólidos | — |
| COB-18 | baja | vigente | `agitated_blend` da un veredicto económico sin tener ningún precio | — |
| COB-19 | baja | vigente | La electricidad de `opex_extras` se declara en toneladas | — |

### Tamaños fijados, correlaciones de costo y materiales

Detalle: [TAMANOS.md](TAMANOS.md)

| ID | Gravedad | En `main` | Hallazgo | PR abierto que lo corrige |
|---|---|---|---|---|
| TAM-01 | alta | vigente | En `industrial`, E-103 se cuesta con 31 583 m² porque un caudal de vapor quedó escrito como área | — |
| TAM-02 | alta | vigente | En `glass`, el horno de 30 kW no cubre su carga y cuesta más que uno de 1 000 kW | — |
| TAM-03 | alta | vigente | El factor de presión de recipientes y reactores se congela en 1,49 por encima de 140 barg | #220 |
| TAM-04 | alta | vigente | En el grupo 5 los tamaños fijados no siguen la carga, y en `soap` eso decide el veredicto | — |
| TAM-05 | alta | vigente | Los rehervidores kettle se cuestan con una correlación estirada de 100 a 1 000 m², y eso vuelve inviables `gas_sweet` y `hda_full` | — |
| TAM-06 | alta | vigente | Máquinas, hornos y calderas del grupo 3 fijados sin relación con su carga, algunos por debajo de ella | — |
| TAM-07 | alta | vigente | En siete ejemplos del grupo 6 los equipos fijados llegan a 3 154 veces la carga | — |
| TAM-08 | alta | vigente | En `quimpac`, el evaporador y el compresor de cloro son el 79 % del ISBL sin relación con su carga | — |
| TAM-09 | alta | vigente | En `nested_recycle`, un divisor de vapor se cuesta como un tanque de 436 m³ y es el 58 % del ISBL | — |
| TAM-10 | alta | vigente | En `penicillin`, un filtro de 40 m² para 0,11 m³/h es el 89 % del ISBL | — |
| TAM-11 | alta | vigente | En `biodiesel`, el reactor de 30 m³ da 200 h de residencia y sostiene una conclusión falsa del documento | — |
| TAM-12 | alta | vigente | En los siete ejemplos alimentarios, áreas y volúmenes fijados muy por encima del calor que transfieren | — |
| TAM-13 | media | cambió | Los hornos de `hda` y `cdu` se fijan muy por encima de su carga y son el 60 % del ISBL | — |
| TAM-14 | media | cambió | Los intercambiadores del grupo 1 tienen áreas fijadas muy por encima de su carga | — |
| TAM-15 | media | vigente | Cuatro ejemplos usan un rehervidor kettle para enfriar el producto con agua | — |
| TAM-16 | media | vigente | En `ethane_pfr` se cuestan 80 m³ para un reactor que la cinética resuelve con 0,05 m³ | — |
| TAM-17 | media | vigente | Ninguna columna usa `size_tower`: `sidedraw` cuesta una torre de 0,59 m³ | — |
| TAM-18 | media | vigente | La torre de tiro natural de `cw_natural` se dimensiona con el caudal de aire y no con el de agua | — |
| TAM-19 | media | vigente | El compresor axial se cuesta a 3 000 kW cuando pide 3 490 | #192 |
| TAM-20 | media | vigente | Las calderas de recuperación se cuestan con un caudal que no es el vapor que producen | — |
| TAM-21 | media | vigente | Equipos entre 500 y 900 °C se cuestan en acero al carbono | — |
| TAM-22 | media | vigente | En `haber_rec`, el horno con hidrógeno a 200 bar y 400 °C se cuesta en acero al carbono | — |
| TAM-23 | media | vigente | En `air_sep`, la caja fría a −183 °C se cuesta en acero al carbono | — |
| TAM-24 | media | vigente | Los siete ejemplos alimentarios y de bioproceso se cuestan enteros en acero al carbono | — |
| TAM-25 | media | vigente | En `quimpac`, el compresor y el enfriador de cloro seco se cuestan en titanio | — |
| TAM-26 | media | vigente | Gas, vapor a 20 bar y agua a presión se guardan en tanques atmosféricos de techo cónico | — |
| TAM-27 | media | vigente | En `pasteurizer`, la retención «HTST» dura 44 horas | — |
| TAM-28 | baja | corregido | La bomba de jarabe de `agitated_blend` se calculaba con una densidad supuesta de 800 kg/m³ | — |

### Precios, costos en cero y documentos desactualizados

Detalle: [PRECIOS.md](PRECIOS.md)

| ID | Gravedad | En `main` | Hallazgo | PR abierto que lo corrige |
|---|---|---|---|---|
| PRE-01 | alta | vigente | `talara` vende a 0 USD/t su producto principal, la gasolina, y también el flexigas | — |
| PRE-02 | alta | vigente | El metanol se vende a 1 100 USD/t, más del doble de lo que se compra en el mismo catálogo y el triple de lo que cobró Methanex en 2024 | — |
| PRE-03 | alta | vigente | Los consumibles declarados no llegan al costo: 26 ejemplos omiten 4,72 M USD/año | — |
| PRE-04 | alta | vigente | `decanter` sale VIABLE porque compra a 0 USD/t una mezcla con 40 % de benceno | — |
| PRE-05 | alta | vigente | `salt_crystal`: tres de cuatro equipos cuestan cero por un guion en el nombre; dos válvulas de `ldpe` y dos de `urea` tampoco están en el catálogo | #228 |
| PRE-06 | alta | vigente | `chloralkali_hcl`: el precio de la soda seca se aplica a la solución al 32 % y casi duplica los ingresos | — |
| PRE-07 | alta | cambió | `reformer_whb`: no hay reacción de reformado, y el veredicto VIABLE sale de recibir el metano gratis y cobrar solo el 40 % de la energía | — |
| PRE-08 | alta | vigente | `feed_effluent`, `hen` y `cw_loop`: los intercambiadores entre dos corrientes de proceso quedan sin área ni costo | — |
| PRE-09 | media | vigente | `ANALISIS_GRUPO3_PLANTAS_INDUSTRIALES.md` da por VIABLES tres ejemplos que hoy son INVIABLES | — |
| PRE-10 | media | vigente | `salt_crystal` no tiene precios, y el 92 % de la sal sale en un desecho sin costo | — |
| PRE-11 | media | vigente | `cw_loop` compra el aire atmosférico a 1 USD/t | — |
| PRE-12 | media | vigente | Cinco ejemplos venden más caro un producto que no transformaron | — |
| PRE-13 | media | vigente | `steam_turbine`: 50 000 t/año de vapor de 40 bar entran gratis y salen sin valor | — |
| PRE-14 | media | vigente | `feed_effluent` y `hen` descuentan dos veces el calor recuperado | — |
| PRE-15 | media | vigente | `ANALISIS_GRUPO1_INTRODUCTORIOS.md`: los números ya no salen, y la explicación de `ethanol` dejó de valer | — |
| PRE-16 | media | vigente | `ANALISIS_GRUPO5_QUIMICA.md`: `soap`, su único ejemplo «viable», hoy es inviable, y dos conclusiones sobre la escala no se sostienen | — |
| PRE-17 | baja | vigente | `ANALISIS_GRUPO2_REACTORES_SOLVER.md` ya no reproduce el ISBL ni el NPV | — |
| PRE-18 | baja | vigente | `ANALISIS_GRUPO4_ALIMENTARIA_BIOPROCESO.md`: números, bloques y alcance de `penicillin` desactualizados | — |
| PRE-19 | baja | vigente | `ANALISIS_GRUPO6_MATERIALES_ENERGIA.md`: números y descripciones que ya no salen | — |
| PRE-20 | baja | corregido | Dos cifras desfasadas en `A4_LAZO_LACTEO.md` | — |
| PRE-21 | baja | vigente | Dos purgas combustibles parecidas se valoran distinto | — |
| PRE-22 | baja | vigente | `cement`: el precio de la cal está por debajo del publicado | — |
| PRE-23 | baja | vigente | `cw_loop`: el recargo de 1,23 sobre el costo variable se aplica al aceite que solo pasa por la planta | — |
| PRE-24 | baja | vigente | `penicillin` paga la aireación de una fermentación que ya no incluye | — |

### Equilibrio, fases y separaciones en química e hidrocarburos

Detalle: [QUIMICA.md](QUIMICA.md)

| ID | Gravedad | En `main` | Hallazgo | PR abierto que lo corrige |
|---|---|---|---|---|
| QUI-01 | alta | vigente | Los reactores de equilibrio usan una K sin ΔCp y dan conversiones falsas | — |
| QUI-02 | alta | vigente | El separador de `ammonia` condensa amoníaco que a 30 °C no puede condensar | — |
| QUI-03 | alta | vigente | El flash de `ethanol` disuelve unas 25 veces el CO₂ posible y ese CO₂ se vende como etanol | #223 |
| QUI-04 | alta | vigente | La columna de `ethanol` supera el azeótropo etanol-agua | #224 (en parte) |
| QUI-05 | alta | vigente | `solvent_rec` vende agua como hexano y tira el hexano como residuo | #231 |
| QUI-06 | alta | vigente | `dist_eth_az` llega casi al azeótropo sin reflujo ni rehervidor | — |
| QUI-07 | alta | cambió | En `hda_full` la caldera de recuperación E-102 cede 72 kW donde hay 5,4 MW | #226 |
| QUI-08 | alta | vigente | El ciclón de `cyclone` pierde 73 kW: recibe gas a 71 °C y lo entrega a 25 °C sin duty | #225 |
| QUI-09 | alta | vigente | El reactor de `ldpe`, que es exotérmico, consume vapor | #226 |
| QUI-10 | alta | vigente | En `urea` el NH₃ y el CO₂ supercríticos se evalúan como líquidos y falsean el calor del reactor | #226 (en parte), #232 (en parte) |
| QUI-11 | alta | vigente | El convertidor de `sulfuric` supera la conversión de equilibrio | — |
| QUI-12 | alta | vigente | «Líquido» a 180 °C en `acetic` que sería todo vapor | — |
| QUI-13 | media | vigente | Gas a 200 °C con la fase vacía se evalúa como líquido y reparte mal el calor recuperado | #226 (en parte) |
| QUI-14 | media | vigente | Las purgas de H₂, N₂ y CO salen como líquidas a 30–40 °C | #233 |
| QUI-15 | media | vigente | `cyclone` y `decanter` pierden la temperatura declarada de su alimentación | #225 |
| QUI-16 | media | vigente | El absorbedor de `gas_sweet` pide calor en vez de liberarlo | — |
| QUI-17 | media | vigente | La columna de metanol de `industrial` no separa el agua | #224 (en parte) |
| QUI-18 | media | vigente | El decantador de `biodiesel` reparte al revés el aceite y el metanol | #231 (en parte) |
| QUI-19 | media | vigente | La purga de `hda` sale sin benceno a 50 °C | — |
| QUI-20 | media | vigente | El separador entrega el líquido más caliente que su alimentación | — |
| QUI-21 | media | vigente | El horno de `cdu` vaporiza el crudo entero, incluido el residuo | — |
| QUI-22 | media | vigente | La mezcla de `nested_recycle` queda líquida a 289 °C y debería ser bifásica a 78 °C | #216 |
| QUI-23 | media | vigente | Reactores sin reacción en `parallel`, `pfr` y `nested_recycle` | — |
| QUI-24 | media | vigente | El producto de `rxn_flash_col` es «vapor» a 78 °C, unos 14 K por debajo de su punto de rocío | #224 (en parte) |
| QUI-25 | media | vigente | Solo el 57 % del etanol de `rxn_flash_col` llega al producto, y se paga como si fuera puro | #224 (en parte) |
| QUI-26 | media | vigente | El venteo de `sulfuric` emite 19 veces el límite de SO₂ para plantas nuevas | — |
| QUI-27 | media | vigente | Conversión de 30 % por paso en el autoclave de `ldpe`, el doble de lo que admite su balance térmico | — |
| QUI-28 | media | vigente | El calor de reacción de R031 (urea) está 19 kJ/mol por debajo del que dan las entalpías de formación | — |
| QUI-29 | media | vigente | Las salidas de `acetic` están fijadas y no siguen a la alimentación | — |
| QUI-30 | media | vigente | El reactor de `ethylene_crk` da 8 minutos de residencia donde debe ser menos de 1 segundo | — |
| QUI-31 | media | vigente | El agua decantada de `decanter` sale sin benceno disuelto | — |
| QUI-32 | baja | vigente | Composiciones fijadas a mano que no cierran por componente | — |
| QUI-33 | baja | vigente | Los craqueadores de etano no llevan vapor de dilución ni subproductos | — |
| QUI-34 | baja | vigente | Un aerorrefrigerador «genera» vapor de alta presión en `ethane_pfr` | — |
| QUI-35 | baja | vigente | Los hornos de `smr_eq` y `ethane_pfr` ignoran la caída de presión que declaran | — |
| QUI-36 | baja | vigente | El ácido de `biodiesel` neutraliza solo el 15 % de la sosa | — |
| QUI-37 | baja | vigente | `urea` descarga 400 t/a de NH₃ sin reciclar a un bloque `Ambient` | — |

### Balances, fases y temperaturas en alimentos, agua, energía y sólidos

Detalle: [ALIMENTOS_AGUA_ENERGIA.md](ALIMENTOS_AGUA_ENERGIA.md)

| ID | Gravedad | En `main` | Hallazgo | PR abierto que lo corrige |
|---|---|---|---|---|
| ALI-01 | alta | vigente | Los dos evaporadores de `double_effect` reciben 2,2 veces el calor que absorben | #216 |
| ALI-02 | alta | vigente | El «doble efecto» no reutiliza el vapor del primer efecto | — |
| ALI-03 | alta | vigente | La desalinización «multiefecto» calienta los tres efectos con vapor vivo | — |
| ALI-04 | alta | vigente | El pan sale del horno a 220 °C con 46 % de agua líquida | — |
| ALI-05 | alta | vigente | El enfriador de pan no enfría | — |
| ALI-06 | alta | vigente | La leche evaporada se vende a 140 °C | — |
| ALI-07 | alta | vigente | Las papas fritas llevan 60 % de aceite | — |
| ALI-08 | alta | vigente | Vapores y CO₂ entran a tanques sin salida, y esos tanques pesan en el costo | — |
| ALI-09 | media | vigente | El destilado de `desal` nunca se condensa y se acumula en un tanque | — |
| ALI-10 | media | vigente | En `pineapple` el vapor sale más caliente que su líquido y por debajo de su saturación | — |
| ALI-11 | media | vigente | En `desal` la salmuera sale más fría y a más presión que su vapor | — |
| ALI-12 | media | vigente | `desal` recupera el 70 % del agua de mar, el doble de la referencia | — |
| ALI-13 | media | vigente | Los vahos de `leche_gloria` salen al vacío sin condensador, y evaporar cuesta once veces la referencia | — |
| ALI-14 | media | vigente | La freidora declara dos veces el calor de evaporación y su duty no cierra | — |
| ALI-15 | media | vigente | Todo el CO₂ de la fermentación viaja disuelto en el líquido a 1 atm | — |
| ALI-16 | media | vigente | El pan lleva más agua que la permitida | — |
| ALI-17 | media | vigente | El caldo de penicilina está de 8 a 10 veces más diluido que el industrial | — |
| ALI-18 | media | vigente | La cerveza sale con cerca de 9,8 % de alcohol en volumen | — |
| ALI-19 | media | vigente | La torre de `cooling` no evapora agua | — |
| ALI-20 | media | vigente | La torre de `cw_natural` pierde agua y no recibe reposición | — |
| ALI-21 | media | vigente | El separador isotermo de `cement` cede 7,7 kW que el calcinador paga | #226 |
| ALI-22 | media | vigente | Fundir el vidrio pide 1,8 veces el calor teórico | — |
| ALI-23 | media | vigente | La mezcla de `glass` no da un vidrio sodocálcico típico | — |
| ALI-24 | media | vigente | Un aerorrefrigerador de `glass` genera vapor de media presión | — |
| ALI-25 | media | vigente | La caldera pirotubular tiene fases, presión y calor incompatibles | — |
| ALI-26 | media | vigente | `air_sep` cobra menos electricidad que el mínimo teórico para licuar sus productos | — |
| ALI-27 | baja | vigente | Veintidós bombas compradas que no bombean | — |
| ALI-28 | baja | vigente | Bombas que calientan el líquido más de lo que permite su trabajo | — |
| ALI-29 | baja | vigente | La turbina de `nuclear` declara una caída mayor que su presión de entrada | — |
| ALI-30 | baja | vigente | Productos y materias sólidas declarados como líquido | — |
| ALI-31 | baja | vigente | El azúcar y la melaza salen de la planta a 0,25 bar absolutos | — |
| ALI-32 | baja | vigente | El homogeneizador no calienta la leche | — |
| ALI-33 | baja | vigente | La mantequilla lleva más agua que la que admite el Codex | — |
| ALI-34 | baja | vigente | La cerveza rinde el máximo teórico de etanol, sin crecimiento de levadura | — |
| ALI-35 | baja | vigente | El concentrado de piña queda por debajo del grado comercial | — |
| ALI-36 | baja | vigente | La salmuera de `salt_crystal` hierve 3 °C más caliente de lo posible | — |
| ALI-37 | baja | vigente | El Cp de la caliza es constante y se queda corto | — |

## Contradicciones entre las dos auditorías

Cada documento termina con las suyas. Las que cambian una conclusión:

| Tema | Qué decía cada una | Qué se sostiene |
|---|---|---|
| Metanol a 1 100 USD/t en `industrial` (PRE-02) | #208, grupo 3: precio dentro de lo publicado en 2026. #206: más del doble de lo que se compra en el catálogo | #206. El perfil económico es de 2024: el precio realizado ese año fue de 355 USD/t (dato leído solo en extracto) |
| `reformer_whb` sin reacción (PRE-07) | #208: supuesto declarado. #206: su VIABLE es un artefacto | #206: el veredicto depende de recibir el metano gratis y de pagar el 40 % de la energía |
| Factor de integración 0,40 (COB-01) | En algunos grupos, supuesto declarado; en otros, hallazgo | Las dos cosas: es legítimo como supuesto y erróneo donde no hay calor que integrar o donde ese calor ya se vende |
| Electricidad de `air_sep` (ALI-26) | #208: supuesto declarado. #206: hallazgo | Se deja como hallazgo medio, con la salvedad escrita |
| K del craqueo de etano (QUI-01) | #208: 1,75 en un grupo y 1,94 en otro. #206: 1,75 | 1,75. El otro valor usa un Cp fuera de su rango |
| Calor de los evaporadores de `double_effect` (ALI-01) | #208: 2 323 kW. #206: 2 338 kW | #206, porque usa las temperaturas declaradas y no los 25 °C, que son parte del defecto |
| Calor de reacción de la freidora (ALI-14) | #208: nadie lo usa. #206: abre el balance en 51 kW | #206. No entra en el duty, pero sí en la comprobación de cierre |
| Causa del calor en el separador de `cement` (ALI-21) | #206: probable. #208: reparto uniforme del vapor entre las especies | #208, que la calcula y reproduce los 7,75 kW |
| Tamaño de la torre de `cw_natural` (TAM-18) | Causas distintas | #208: se dimensiona con el caudal de aire |
| Condensador de `hda` (CAL-11) | 114,9 y 103,3 kW | 103,3 kW. La otra cifra es el calor de R-101 |

## Cómo se verificó

- **Los 289 originales que traen fragmento** se corrieron en `eda2553` y en `main`: ninguno falla. En `eda2553` los que traían la salida
  escrita la reproducen; las dos diferencias son el último decimal de uno y el orden de un diccionario en otro.
- **Los fragmentos de estos documentos** se extrajeron de los archivos finales y se volvieron a correr en `main`: los 314 corren sin fallo y dan la salida escrita; uno (COB-05) difiere en el último decimal de una cifra.
- **Los PR abiertos** se midieron uno por uno encima de `main`. Los que solo tocan algunos ejemplos se midieron con los hallazgos de
  esos ejemplos; #192, #220, #226, #230, #232 y #234, con todos.
- **La gravedad** se unificó: alta si cambia el veredicto, el costo dominante o un resultado físico principal; media si el efecto es
  acotado; baja si es un rótulo, un dato secundario o un documento. Cada hallazgo conserva la que le dio cada auditoría.

**Límites.** Reproducir la salida prueba el valor actual, no el esperado: este vale lo que valga su fuente. Muchas fuentes externas de
#208 se leyeron solo en el extracto del buscador, sin abrir el documento ni anotar página; [FUENTES.md](FUENTES.md) dice cuáles.
Turton, Perry y Ullmann no se abrieron. Los casos agregados al unir están marcados como tales en cada hallazgo.

## Archivos

- Un documento por tema, enlazado en la tabla de resultado.
- [NO_CONFIRMADOS.md](NO_CONFIRMADOS.md): dudas sin confirmar, supuestos declarados y lo que nadie revisó.
- [EQUIVALENCIAS.md](EQUIVALENCIAS.md): dónde quedó cada hallazgo original.
- [FUENTES.md](FUENTES.md): fuentes citadas por clave.
