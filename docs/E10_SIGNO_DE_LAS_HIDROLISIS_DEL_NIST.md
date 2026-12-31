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

## A qué afecta en este repo

A una sola cosa, pero importante: **la ΔfH°(s) de la aspirina**, que E1 derivó
justo de una entrada de ese tipo (Nelander 1964, `aspirina + agua = ácido
acético + salicílico`, −27,2 ± 0,3). Para la aspirina **no hay medición
independiente que arbitre**, así que quedan abiertas dos lecturas:

| Lectura | ΔfH°(ASA, s) | ΔH_rxn de R036 |
|---|---:|---:|
| El signo tal cual, que es lo que está cargado hoy | −762,6 kJ/mol | **−29,0 kJ/mol** |
| El signo invertido, como en la acetanilida | −817,0 kJ/mol | **−83,4 kJ/mol** |

Los −83,4 son los que se parecen a los −100,9 medidos de la acetanilida, que es
la misma química, y −29,0 es anormalmente chico para una acilación con anhídrido.
**Aun así el número no se movió.** Una analogía, por buena que sea, es evidencia
de que hay un problema de signo; no es evidencia de cuál es el valor. Mover un
número termoquímico un factor tres por analogía no se hace, y menos uno que puede
acabar citado.

### Qué NO está en duda

- **El signo de R036.** La reacción es exotérmica en las dos lecturas, así que la
  marca de irreversible y el criterio industrial de no pasar de 90 °C se sostienen.
- **El rendimiento del ejemplo `aspirin`.** R-101 resuelve por conversión
  declarada: el ΔH entra en el balance de energía y en el duty del reactor, no en
  cuánta aspirina sale. Lo que está en duda es cuánto calor hay que sacar.
- **Los componentes de E1 ni la curva de E2.** La ΔfH° es un dato de Capa 3 que
  el parser de `thermo_db.md` ni siquiera lee (`dH_f_solid_298K` es documentación);
  lo que usa el motor es el Cp sólido y la curva de solubilidad.

## Cómo se zanja

Con un ΔfH° o un calor de combustión **medidos** de la aspirina. Existe:

> «Low-temperature heat capacities and standard molar enthalpy of formation of
> aspirin», *Journal of Thermal Analysis and Calorimetry*, DOI
> `10.1023/B:JTAN.0000028027.37960.8A`.

Mide las dos cosas que aquí están flojas: la entalpía de formación y el Cp sólido
a baja temperatura, que hoy está estimado por la correlación de Laštovka. Desde
el entorno de trabajo no se pudo leer (ResearchGate y Peeref devuelven error, y el
NIST no tiene ΔfH° de la aspirina). Es la tarea **E10** del roadmap.

## Regla que queda para el futuro

**Ninguna entrada de «heat of hydrolysis» del NIST se usa sin un árbitro.** O hay
una medición independiente de la misma reacción, o hay una ΔfH° publicada de la
especie que se quiere derivar, o el número se carga marcado como en duda con las
dos lecturas escritas, como está ahora el de la aspirina.
