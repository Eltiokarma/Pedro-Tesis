# E1 — Componentes de la síntesis de aspirina, con fuente

Tarea E1 del Frente E. Añade a la base de componentes el ácido salicílico y el
ácido acetilsalicílico, y completa la entalpía de formación del líquido del
anhídrido acético. Es solo data: ningún ejemplo usa todavía estos componentes,
así que el barrido físico no puede cambiar.

El diseño del frente está en el documento de la tarea (síntesis de aspirina de
laboratorio y su escalado). Lo que aquí importa es de dónde sale cada número.

## Qué se añadió

| Componente | Estado antes | Estado ahora |
| --- | --- | --- |
| Ácido salicílico (C7H6O3) | No existía | MW, Tm, ΔfH°(s), S°(s), Cp(s), ΔfusH, ΔsubH y curva de solubilidad en las notas |
| Ácido acetilsalicílico (C9H8O4) | No existía | MW, Tm, ΔfH°(s) **derivado**, Cp(s) **estimado**, ΔfusH |
| Anhídrido acético (C4H6O3) | `dH_f_liq_298K = N/A` | −625,0 kJ/mol (NIST) |

También se registraron las fórmulas `C7H6O3`, `C9H8O4`, `C4H6O3` y el alias
`C2H4O2` en `reactions_db.FORMULA_TO_THERMO`, para que el motor de reacciones
pueda resolverlas cuando entre la tarea E3.

## Los números y su fuente

### Ácido salicílico — todo publicado

Del NIST Chemistry WebBook SRD69,
<https://webbook.nist.gov/cgi/cbook.cgi?ID=C69727&Mask=2> y `&Mask=4`:

| Propiedad | Valor | Fuente primaria |
| --- | --- | --- |
| ΔfH°(sólido) | −592,1 ± 1,3 kJ/mol | Sabbah y Le, 1993 |
| S°(sólido) | 172,4 J/mol·K | Rabinovich, Sheiman y col., 1986 |
| Cp(sólido) a 298,15 K | 160,9 J/mol·K | Rabinovich, Sheiman y col., 1986 |
| ΔfusH | 24,6 kJ/mol a 431,8 K | Domalski y Hearing, 1996 |
| Tfus | 432 ± 1 K (promedio de 7 valores) | NIST |
| ΔsubH° | 94 ± 10 kJ/mol | NIST (promedio de 7 valores) |

Colomina y Jiménez (1980) dan ΔfH°(s) = −589,7 ± 1,1 kJ/mol: se tomó el valor
de Sabbah por ser el más preciso de los tres que lista el NIST.

MW 138,122 g/mol, Tm 158,6 °C, densidad 1,443 g/cm3 a 20 °C, pKa 2,97 y la
curva de solubilidad en agua (1,24 g/L a 0 °C hasta 77,79 g/L a 100 °C) vienen
de <https://en.wikipedia.org/wiki/Salicylic_acid>. Esa curva es la que usará la
tarea E2 como patrón de cómo guardar la solubilidad frente a la temperatura.

No tiene punto de ebullición a 1 atm: sublima a 76 °C y se degrada a fenol y
CO2 entre 200 y 230 °C. El NIST solo da 211 °C a 20 mmHg. Por eso la Capa 1 va
como `[NV]`, igual que la glucosa.

### Anhídrido acético — publicado

ΔfH°(líquido) = −625,0 ± 3,4 kJ/mol, Guthrie 1974 (J. Am. Chem. Soc. 96,
3608), compilado por el NIST,
<https://webbook.nist.gov/cgi/cbook.cgi?ID=C108247&Mask=2>. Pedley y Naylor
(1986) lo reanalizan como −628,4 ± 3,3.

**Aviso que queda escrito en la entrada.** El valor del gas que ya estaba
(−572,5 kJ/mol) es de Perry y el del líquido es del NIST. `stream_enthalpy`
deriva el calor latente de la diferencia entre ambos cuando los dos están, y
esa diferencia da 514 kJ/kg, mientras que el NIST mide ΔvapH = 43,3 kJ/mol
(424 kJ/kg) a 364 K (Ambrose y Ghiassee, 1987). Son un 21 % de diferencia. En
el caso de la aspirina el anhídrido no se vaporiza, así que ese camino no se
ejercita; un PR que lo vaporice tiene que arreglar antes el par.

### Ácido acetilsalicílico — un dato derivado y uno estimado

Publicados: MW 180,157 g/mol, Tm 135 °C, descomposición hacia 140 °C, densidad
1,40 g/cm3, pKa 3,49
(<https://www.sciencemadness.org/smwiki/index.php/Acetylsalicylic_acid>);
ΔfusH = 29,17 kJ/mol a 409,2 K (Xu y Sun, 2004) y Tfus = 405 ± 10 K, promedio
de 103 de 110 valores
(<https://webbook.nist.gov/cgi/cbook.cgi?ID=C50782&Mask=4>).

**ΔfH°(sólido) = −762,6 kJ/mol es DERIVADO, no publicado.** El NIST publica el
calor de hidrólisis medido por Nelander (Acta Chem. Scand. 18 (1964) 973-984),
<https://webbook.nist.gov/cgi/cbook.cgi?ID=C50782&Mask=8>:

```latex
\mathrm{C_9H_8O_4(s) + H_2O(l) \rightarrow C_2H_4O_2(l) + C_7H_6O_3(s)}
\qquad \Delta_r H^\circ = -27{,}2 \pm 0{,}3\ \mathrm{kJ/mol}
```

De ahí, con ΔfH° del ácido acético líquido (−483,52 ± 0,36 kJ/mol, Steele y
Chirico 1997 — la base ya traía −483,5), del ácido salicílico sólido (−592,1) y
del agua líquida (−285,83, ya en la base):

```latex
\Delta_f H^\circ(\mathrm{ASA,s}) = -483{,}52 + (-592{,}10) - (-285{,}83) - (-27{,}20) = -762{,}59\ \mathrm{kJ/mol}
```

Incertidumbre combinada ±1,4 kJ/mol.

> ⚠️ **El signo de esa entrada de hidrólisis está en duda, y con él este valor.**
>
> En una entrada del mismo tipo y del mismo autor, el signo que el NIST tabula es
> el de la reacción **inversa** a como está escrita la ecuación. Para la
> acetanilida, el NIST da
> `acetanilida(s) + H₂O(l) → anilina(l) + AcOH(l)` en **−42,0 ± 0,3** kJ/mol
> (Wadsö 1965), y por Hess con las ΔfH° publicadas de las cuatro especies sale
> **+42,73**: misma magnitud, signo contrario. Ahí sí hay árbitro, porque el NIST
> da también la acetilación **medida por calorimetría**, −100,9 ± 0,3 (Wadsö
> 1962), que coincide con el ciclo de Hess (−98,9). O sea: el juego de ΔfH° es
> bueno y la entrada de hidrólisis es la que lleva el signo cambiado.
>
> Para la aspirina **no hay medición independiente que arbitre**, así que quedan
> abiertas las dos lecturas:
>
> | Lectura | ΔfH°(ASA, s) | ΔH_rxn de R036 |
> |---|---:|---:|
> | El signo tal cual, que es lo que está cargado | −762,6 kJ/mol | **−29,0 kJ/mol** |
> | El signo invertido, como en la acetanilida | −817,0 kJ/mol | **−83,4 kJ/mol** |
>
> Los −83,4 son los que se parecen a los −100,9 medidos de la acetanilida, que es
> la misma química, y −29,0 es anormalmente chico para una acilación con
> anhídrido. Pero una analogía no fija un valor: **el número no se movió.**
>
> La reacción es exotérmica en las dos lecturas, y el ejemplo `aspirin` resuelve
> por conversión declarada, así que esto **no toca su rendimiento**: solo el
> balance de energía y el duty del reactor.

Existe un valor medido publicado («Low-temperature heat capacities and standard
molar enthalpy of formation of aspirin», *J. Therm. Anal. Calorim.*, DOI
10.1023/B:JTAN.0000028027.37960.8A) que no se pudo consultar. **Cuando se
consiga, hay que reemplazar este valor derivado, rehacer la comprobación y
cerrar la tarea E10.** Ese mismo trabajo mide el Cp sólido, que aquí está
estimado, así que cerraría las dos cosas de una vez.

Con las cuatro entalpías, el calor de la acetilación sale exotérmico, que es lo
que necesita la tarea E3:

```latex
\mathrm{C_7H_6O_3(s) + C_4H_6O_3(l) \rightarrow C_9H_8O_4(s) + C_2H_4O_2(l)}
\qquad \Delta_r H^\circ = -29{,}0\ \mathrm{kJ/mol}
```

El signo coincide con la restricción industrial de no pasar de 90 °C en el
reactor, que es la única evidencia independiente de la exotermia que se pudo
encontrar.

## El Cp sólido de los dos

Ninguno de los dos tenía Cp sólido en `data/caloric_condensed.json`, que antes
de E1 solo traía carbono, cal viva y oleato de sodio. Los dos nuevos siguen el
mismo patrón que el oleato (tarea D3.3): potencias de T, rango declarado, y la
marca `"data_quality": "estimated"` que hace que la auditoría de consistencia
avise siempre con `property_model`.

La forma de la curva es la correlación de variable de similitud de Laštovka,
Fulem, Becerra y Shaw, Fluid Phase Equilibria 268 (2008) 134-141,
doi:10.1016/j.fluid.2008.03.018, la misma del oleato, con la función de
Einstein desarrollada en serie igual que allí. La expansión se comprobó
reproduciendo exactamente los seis coeficientes que ya tenía el oleato.

**Ácido salicílico: un punto medido y una forma estimada.** La correlación sin
anclar da 144,5 J/mol·K a 298,15 K, un 10,2 % por debajo de los 160,9 que midió
Rabinovich. La curva declarada es la correlación multiplicada por 1,113643, de
modo que pasa exactamente por el punto medido. El factor no es un ajuste libre:
es el cociente entre el dato y la correlación, y la prueba lo verifica. La
dependencia con T sigue sin verificar, por eso la entrada va marcada como
estimada: la correlación sube un 37 % entre 273 y 373 K, y ese tramo es
justamente el que recorre la cristalización.

**Aspirina: estimada entera.** No se encontró Cp medido. La correlación da
189,4 J/mol·K a 298,15 K. Como sobre su hermana el mismo método queda 10,2 %
bajo, el valor real es probablemente un 10 % mayor, cerca de 209 J/mol·K; eso
dice el aviso de la entrada. El rango llega hasta 373,15 K, por debajo de los
135 °C a los que funde. Fuera del rango el Cp se mantiene en el límite, sin
extrapolar, y el auditor avisa con `property_range`.

Tener Cp condensado tiene además un efecto que conviene saber:
`stream_enthalpy._gas_reference_offset` devuelve 0 para un componente con
`cp_condensed_powers`, así que las entalpías de formación de estos dos sólidos
nunca se leen como calor latente. Es lo que hace que E1 sea inerte.

## Lo que queda abierto

- Reemplazar la ΔfH° derivada de la aspirina por el valor medido, cuando se
  consiga el artículo.
- Buscar un Cp medido de la aspirina; mientras no aparezca, el aviso se queda.
- Arreglar el par gas/líquido del anhídrido acético antes de cualquier PR que
  lo vaporice.
- El ácido acético tiene dos entradas en `data/thermo_db.md`: la de la sección
  NIST (completa, MW 60,05) y otra en la sección alfabética con casi todo en
  N/A. Gana la primera. No se tocó aquí, pero conviene unificarlas.
- La curva de solubilidad del ácido salicílico está escrita en las notas de su
  entrada, pero el modelo de componente todavía no sabe guardarla: eso es E2.
