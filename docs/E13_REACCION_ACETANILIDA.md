# E13 — La acetilación de la anilina (R037), con el ΔH medido

Tarea E13 del Frente E. Añade **R037** al catálogo de reacciones:

```
C6H7N(l) + C4H6O3(l)  →  C8H9NO(s) + C2H4O2(l)
anilina  + anhídrido      acetanilida + ácido acético
```

Es la segunda mitad del segundo laboratorio de orgánica, después de que E12
cargara los componentes. No toca ningún ejemplo: `gate_examples.py` da 67/67.

## Lo que hace distinta a esta entrada

**El calor de reacción está medido de frente**, no derivado de una resta de
entalpías de formación:

> **ΔH_rxn(298,15 K) = −100,9 ± 0,3 kJ/mol**
> Wadsö (1962), por calorimetría de reacción, vía NIST SRD69,
> https://webbook.nist.gov/cgi/cbook.cgi?ID=C103844&Mask=8

En este repo eso es raro. R036, la acetilación del salicílico, no tiene medición
directa: su ΔH sale por Hess, y ya se vio en E10 lo que cuesta cuando una de las
cuatro entalpías que entran está mal.

Aquí se puede hacer la comprobación al revés. Por Hess con las cuatro entalpías
que carga la base salen **−99,2 kJ/mol**:

| Especie | ΔHf° [kJ/mol] | Fuente |
|---|---:|---|
| C6H7N (l) | 31,3 ± 0,84 | Hatton, Hildenbrand y col. 1962 |
| C4H6O3 (l) | −625,0 ± 3,4 | Guthrie 1974 |
| C2H4O2 (l) | −483,52 ± 0,36 | Steele y Chirico 1997 |
| C8H9NO (s) | −209,4 ± 1,0 | Johnson 1975 |

**1,7 kJ/mol de diferencia** contra el valor medido. La incertidumbre del
anhídrido sola ya pone ±3,4, así que la concordancia es buena. Y funciona en las
dos direcciones: confirma el valor medido, y confirma que las cuatro entalpías de
formación son consistentes entre sí.

**Se carga el medido.** Una medición directa de la reacción es mejor dato que una
resta de cuatro números, y además arrastra menos incertidumbre.

### La etiqueta de fase, que conviene mirar dos veces

El NIST etiqueta esta entrada como «liquid phase». Leído al pie de la letra,
podría querer decir que el producto es acetanilida líquida, y entonces el valor
no sería comparable con un Hess hecho con el sólido.

No es eso, y lo que lo demuestra es la propia concordancia. Si el valor medido
correspondiera a acetanilida líquida, estaría separado del Hess con el sólido por
una entalpía de fusión entera, **21,4 kJ/mol**. La diferencia es de 1,7. La
etiqueta se refiere al medio en que se hizo la calorimetría, no a la fase del
producto.

Esto queda escrito, y escrito como **lectura** y no como dato, porque es
exactamente el tipo de detalle que en E10 costó caro: una etiqueta del NIST que
no decía lo que parecía decir.

## Mucho más exotérmica que R036, y por qué

−100,9 contra −2,8 kJ/mol. Es un factor treinta y seis, y **no es un error**: es
química.

La anilina forma una **amida**; el salicílico forma un **éster de fenol**. El
enlace amida es bastante más estable, así que acilar una amina libera mucho más
que acilar un fenol. Cuando en E10 apareció que R036 quedaba casi termoneutra,
esa diferencia fue justamente lo que hubo que mirar con cuidado antes de aceptar
el número, porque la tentación era «arreglar» la aspirina para que se pareciera a
la acetanilida. Lo que zanjó aquello fue una medición, no la analogía.

**Para el diseño cambia el problema.** El reactor de aspirina hay que calentarlo
(+7,75 kW en el ejemplo `aspirin`). Este hay que **enfriarlo**. Con la corrección
de Kirchhoff, el ΔH va de −100,90 a 298,15 K a −103,68 a 373,15 K.

## Lo que todavía no está

**La curva de solubilidad en agua de la acetanilida**, que es lo único que falta
para montar el diagrama. El laboratorio cristaliza al enfriar y recristaliza en
agua caliente; sin curva no hay cristalizador. Los puntos que se consiguieron no
concuerdan entre sí, y está contado con sus fuentes en
`docs/E12_COMPONENTES_ACETANILIDA.md`. Es la tarea **E14**.

Tampoco está la cinética: R037 queda marcada **irreversible** y hay que usarla
con conversión declarada, igual que R036. La marca no se apoya en un Keq, porque
la Capa 3 no tiene S° de la acetanilida ni del anhídrido; se apoya en que la
reacción inversa sería acilar un ácido carboxílico con una amida, que no ocurre
en estas condiciones.

## Cómo está sujeto

`tests/test_e13_reaccion_acetanilida.py`:

- Que el motor lea R037 con su estequiometría y sus fases.
- Que el valor cargado sea el **medido**, no el de Hess.
- Que el Hess desde la base dé −99,2 y que la diferencia siga siendo 1,7: si
  alguien mueve una de las cuatro entalpías, la prueba lo dice.
- Que la corrección de Kirchhoff opere, o sea que las cuatro especies tengan Cp
  (hizo falta añadir los alias de fórmula `C6H7N` y `C8H9NO`).
- Que siga exotérmica en todo el rango y marcada irreversible.
- Que la lectura de la etiqueta de fase, con su cuenta de 21,4 contra 1,7, siga
  escrita.
