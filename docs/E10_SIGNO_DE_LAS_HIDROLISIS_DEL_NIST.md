# E10 — El signo de las entradas de «heat of hydrolysis» del NIST

Hallazgo lateral, aparecido mientras se reunían los datos de la acetanilida para
el segundo laboratorio del Frente E. Vale por sí solo, más allá de la aspirina:
afecta a cualquier número que se derive de esas entradas.

## Qué pasa

En la tabla de *reaction thermochemistry* del NIST Chemistry WebBook, varias
entradas marcadas «Heat of hydrolysis» con el comentario `*ALS*` **tabulan el
signo de la reacción inversa a como está escrita la ecuación**.

El caso que lo demuestra es la acetanilida, porque ahí hay un árbitro.

### El árbitro: la acetilación, medida

El NIST da, de Wadsö 1962, medida por calorimetría de reacción:

```
anhídrido acético(l) + anilina(l)  →  acetanilida(s) + ácido acético(l)
ΔrH° = -100,9 ± 0,3 kJ/mol
```

Y por Hess, con las ΔfH° publicadas de las cuatro especies:

| Especie | ΔfH° [kJ/mol] | Fuente |
|---|---:|---|
| anhídrido acético (l) | −625,0 ± 3,4 | Guthrie 1974 |
| anilina (l) | 31,0 | ya en `thermo_db.md`; el NIST tabula ~31,3 |
| acetanilida (s) | −209,4 ± 1,0 | Johnson 1975 |
| ácido acético (l) | −483,5 | Steele y Chirico 1997 |

sale **−98,90 kJ/mol**. Coincide con la medición dentro de 2 kJ/mol. **El juego
de entalpías de formación es bueno.**

### La contradicción: la hidrólisis, tabulada

Con ese mismo juego de entalpías, y la del agua líquida (−285,83):

```
acetanilida(s) + H2O(l)  →  anilina(l) + ácido acético(l)
por Hess:        ΔrH° = +42,73 kJ/mol   (endotérmica)
NIST tabula:     ΔrH° = -42,0 ± 0,3     (Wadsö 1965, exotérmica)
```

**Misma magnitud, signo contrario.** Y como la acetilación medida valida el juego
de ΔfH°, la que lleva el signo cambiado es la entrada de hidrólisis.

La explicación más probable es la de siempre en calorimetría vieja: lo que se
mide es el calor que se desprende al acilar, y el «heat of hydrolysis» se reporta
con ese signo aunque la ecuación esté escrita en el sentido de la hidrólisis.

## A qué afecta en este repo, y cómo se zanjó

A una sola cosa: **la ΔfH°(s) de la aspirina**, que E1 derivó justo de una entrada
de ese tipo (Nelander 1964, `aspirina + agua = ácido acético + salicílico`,
−27,2 ± 0,3). Lo primero que se hizo fue marcarla como dudosa con las dos
lecturas posibles. Después apareció el trabajo que la mide:

> Xu, Sun, Tan, Liang, Di, Tian y Zhang, «Low-temperature heat capacities and
> standard molar enthalpy of formation of aspirin», *Journal of Thermal Analysis
> and Calorimetry* **76** (2004) 481-489, DOI
> `10.1023/B:JTAN.0000028027.37960.8A`.
>
> **ΔfH°(ASA, s) = −(736,41 ± 1,30) kJ/mol**, por bomba calorimétrica estática.
> **ΔcH°(ASA, s) = −(3945,26 ± 2,63) kJ/mol**. Cp medido de 78 a 383 K, sin
> transición de fase en ese rango.

**Y ninguna de las dos lecturas derivadas era la buena.** Lo que decide es que
esos autores midieron también el calor de combustión, así que el par se comprueba
solo. Con `C9H8O4 + 9 O2 → 9 CO2 + 4 H2O` y las ΔfH° de referencia del CO₂ (g,
−393,51) y del agua (l, −285,83):

| ΔfH°(ASA, s) | De dónde sale | ΔcH° que implica | Contra el medido | ΔH_rxn de R036 |
|---:|---|---:|---:|---:|
| **−736,41** | **medido, Xu y col. 2004** | **−3948,50** | **3,2** | **−2,8** |
| −762,6 | derivado, Nelander tal cual | −3922,34 | 23 fuera | −29,0 |
| −817,0 | derivado, Nelander con el signo invertido | −3867,94 | 77 fuera | −83,4 |

Los 3,2 kJ/mol del valor medido caben en la elección de las referencias del CO₂ y
del agua. Los otros dos no caben en nada.

**La hipótesis del signo invertido era falsa**, y conviene dejarlo escrito: el
valor medido está del otro lado, no del lado al que apuntaba la analogía con la
acetanilida. Para cuadrar con el medido, la hidrólisis de Nelander tendría que
valer **−53,4** kJ/mol, ni +27,2 ni −27,2. Dónde está el problema del camino
derivado (en Nelander, en el salicílico de Sabbah y Le, o en otro sitio) queda sin
resolver, y no hace falta resolverlo para cargar el valor medido.

Lo que sí queda en pie de la acetanilida es el hallazgo de arriba, que vale por sí
solo: **en esa entrada, el signo que el NIST tabula contradice a sus propias
entalpías de formación.** Lo que no se puede hacer es extrapolarlo a otra entrada
sin un árbitro.

### Lo que cambió al cargar el valor medido

R036 pasó de −29,0 a **−2,8 kJ/mol**: la acetilación queda **casi termoneutra**.
Con la corrección de Kirchhoff, de −2,80 a 298 K a −5,97 a 373 K.

Eso sorprende, porque la acetilación análoga de la anilina está **medida** en
−100,9 kJ/mol. Pero son enlaces distintos: la anilina forma una amida y el fenol
del salicílico forma un éster, y la amida es bastante más estable, así que una
diferencia grande no es absurda. Lo que no se puede hacer es preferir el número
que «suena» mejor a la medición que se comprueba sola.

### Qué NO cambió

- **La marca de irreversible.** Se sostiene, pero conviene decir en qué se apoya,
  porque aquí antes decía «el signo sigue exotérmico en todo el rango» y eso no se
  puede afirmar: con −2,8 ± 3,9 kJ/mol el cero cae dentro de una sigma, así que
  **el signo de R036 no está establecido**. La marca nunca se apoyó en el signo —
  la propia entrada dice que se apoya en la química y en la práctica industrial, no
  en un número, porque la Capa 3 no tiene S° de la aspirina ni del anhídrido y no
  hay Keq que calcular.
- **La conclusión de diseño, que no depende del signo.** El duty del reactor se
  mueve 0,2181 kW por kJ/mol (la extensión de reacción del ejemplo). En todo el
  intervalo de la incertidumbre la reacción aporta entre 1,5 kW cedidos y 0,2
  absorbidos, contra los +7,75 kW que hace falta meter: **hay que calentar el
  reactor en los dos extremos**.
- **La corrección de Kirchhoff, en cambio, está sesgada.** Los −5,97 kJ/mol a
  373 K de arriba salen de un ΔCp con los dos sólidos tratados distinto: el Cp del
  salicílico está anclado a su valor medido y el de la aspirina no. Con la
  aspirina anclada, ΔH(373) quedaría entre −4,19 y −3,59 en vez de −5,97. Es el
  hueco de la tarea E11, y lo que E11 no decía es que el sesgo no se cancela entre
  reactivo y producto. La tabla está en la entrada R036 de `data/reactions_db.md`.
- **El rendimiento del ejemplo `aspirin`.** R-101 resuelve por **conversión
  declarada**: el ΔH entra en el balance de energía y en el duty del reactor, no
  en cuánta aspirina sale. Lo que cambió es cuánto calor hay que meter, y ahora
  hay que meter bastante más, porque la exotermia ya no cubre el calentamiento de
  la carga.
- **El tope de 90 °C del manual de laboratorio.** Se apoya en la práctica
  industrial y en que el producto se descompone, no en esta exotermia. E1 lo citó
  como evidencia independiente del signo, y como evidencia de la *magnitud* ya no
  vale.
- **Los componentes de E1 ni la curva de E2.** La ΔfH° es un dato de Capa 3 que el
  parser de `thermo_db.md` ni siquiera lee (`dH_f_solid_298K` es documentación);
  lo que usa el motor es el Cp sólido y la curva de solubilidad.

## Lo que queda abierto

- **El Cp sólido sigue estimado.** El mismo trabajo lo mide de 78 a 383 K, pero
  desde el entorno de trabajo solo se pudo leer el resumen, no la tabla ni los
  coeficientes del ajuste. Evaluando el polinomio que cita el resumen sale del
  orden de 218 J/(mol·K) a 298,15 K, frente a los 189,4 estimados; va en la
  dirección que E1 ya avisaba (la correlación de Laštovka queda ~10 % baja), pero
  **ese número no se cargó**, porque es una cuenta hecha sobre un resumen y no el
  valor que reporta el trabajo. Queda como tarea E11.
- **Por qué falla el camino derivado.** Nelander, el salicílico de Sabbah y Le, o
  algo más. No hace falta para el valor, pero es una inconsistencia real entre
  datos publicados.

## Regla que queda para el futuro

**Ninguna entrada de «heat of hydrolysis» del NIST se usa sin un árbitro.** O hay
una medición independiente de la misma reacción, o hay una ΔfH° publicada de la
especie que se quiere derivar, o el número se carga marcado como en duda con las
lecturas posibles escritas.

Y una segunda, que es la lección de verdad de este episodio: **un valor derivado
se cambia por uno medido, no por otro derivado ni por una analogía.** La analogía
con la acetanilida sirvió para desconfiar del número, que era su trabajo, y se
equivocó al señalar hacia dónde. Lo que zanjó el asunto fue una medición que trae
consigo con qué comprobarse.
