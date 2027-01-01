# E2 — La solubilidad como curva de temperatura

Tarea E2 del Frente E. Hasta ahora el cristalizador tomaba
`crystallizer_solubility_kg_per_kg_solvent`, un escalar a una sola temperatura.
Para el caso de la aspirina hace falta otra cosa: el laboratorio enfría con
hielo y la planta baja de 90 a 0 °C, y el rendimiento de la cristalización
depende de esa bajada. Un escalar no la puede representar.

## Qué cambia

Si el bloque **no** declara el escalar, el solver busca ahora la curva S(T) del
par soluto/disolvente en `data/solubility_aqueous.json` y la evalúa a `T_op_K`.
Con la curva en mano, el resto del modelo es el de siempre: el rendimiento se
aplica solo a la sobresaturación disponible.

El orden de precedencia es deliberado:

1. **El escalar que declara el bloque gana siempre.** Es lo que afirmó el
   usuario; el motor no lo discute.
2. Si no hay escalar, **la curva declarada del componente**.
3. Si tampoco hay curva, **el modelo empírico de rendimiento total** de antes.

Una curva es una inferencia del motor, no una declaración del usuario, y eso
decide cómo se comporta cuando algo no cuadra. Si el disolvente de la curva no
está en la alimentación, o no hay `T_op_K`, la curva se ignora y se vuelve al
camino viejo, **sin dar error**: un diagrama que funcionaba ayer tiene que
seguir funcionando. Un escalar declarado en las mismas condiciones sí da error,
porque ahí el usuario afirmó algo que no se cumple.

Ningún ejemplo del catálogo cambia. Los dos que cristalizan, `salt_crystal` y
`sugar`, tienen como soluto cloruro de sodio y sacarosa, que no tienen curva
declarada, así que siguen por donde iban. Una prueba de regresión lo fija.

## Fuera de rango no se extrapola

Fuera de `range_K` el valor se mantiene en el del límite y el solver lo dice en
su mensaje. Es la misma decisión que ya tomaba el Cp condensado, y aquí importa
más: extrapolar una solubilidad hacia abajo inventaría cristales que no
existen, y hacia arriba los haría desaparecer.

## Las dos curvas declaradas

Las dos van en `ln(S) = A − B/T`, con S en kg de soluto por kg de disolvente y
T en kelvin. Es la forma de van't Hoff, cuya pendiente es la entalpía aparente
de disolución dividida por R.

### Ácido salicílico en agua — ajuste propio, 0 a 40 °C

Hay cinco puntos publicados: 1,24 g/L a 0 °C, 2,48 a 25, 4,14 a 40, 17,41 a 75
y 77,79 a 100. El ajuste declarado usa **solo los tres primeros** y da 6,6 % de
error en el peor punto, con ΔH_sol = 21,1 kJ/mol.

El rango se cortó en 40 °C a propósito, y conviene decir por qué. Con los cinco
puntos, el mismo van't Hoff de dos parámetros llega a **43 % de error**: la
entalpía de disolución no es constante en 100 K. Un Apelblat de tres parámetros
sobre los cinco puntos baja el peor error a 11,7 %, pero su entalpía aparente
va de 10 a 64 kJ/mol entre 0 y 100 °C, lo que hace sospechar que los cinco
puntos son una compilación de medidas distintas y no una serie limpia. Entre un
ajuste ancho y flojo y uno estrecho y firme, se eligió el estrecho, que además
es justo el tramo donde trabaja el caso de la aspirina.

Hay una segunda razón para el corte. Los puntos vienen en gramos por litro de
disolución y se tomaron como gramos por kilo de agua, que es lo que pide el
motor. A 40 °C esa aproximación vale un 2,6 %, dentro del error del ajuste; a
100 °C valdría un 19 %.

### Aspirina en agua — un punto medido y una pendiente publicada

El ancla es 2,20 ± 0,28 ×10⁻² mol/dm³ a 298,15 K, o sea 3,96 g/L, y la
pendiente es la entalpía aparente de van't Hoff de 22,9 kJ/mol que ese mismo
trabajo atribuye a Apelblat y colaboradores. A 20 °C la curva da 3,39 g/L
frente a los 3,0 g/L que citan Sigma-Aldrich y la monografía Biowaiver de la
FIP: un 13 % de diferencia, dentro de la incertidumbre del ancla. Ese cotejo
con una fuente independiente es toda la validación que tiene.

**Por qué la pendiente es la de van't Hoff y no la calorimétrica.** Hay que
decirlo, porque el mismo trabajo del que sale el ancla **mide** una entalpía de
disolución de 11,1 ± 0,6 kJ/mol por calorimetría, menos de la mitad de los 22,9,
y sus autores escriben que las dos «differ significantly». Se carga la de van't
Hoff **a propósito**, y no por descuido ni por preferir el número grande: son dos
magnitudes distintas. La de van't Hoff es, por definición, la pendiente de
ln(S) frente a 1/T, que es exactamente lo que esta curva tiene que reproducir;
la calorimétrica es el calor de disolución a dilución infinita, que no lleva
dentro cómo cambian con la temperatura los coeficientes de actividad de una
disolución saturada. Para alimentar un cristalizador hace falta la primera.
**Karma lo zanjó el 2027-01-01**, preguntado entre las dos: se queda van't Hoff.
Queda escrito para que nadie vuelva a recorrer el camino al abrir la fuente y
encontrarse el otro número.

Lo que cuesta la elección, medido sobre el ejemplo `aspirin`, por si alguien
quiere rehacerlo con la otra: con 22,9 la curva da 2,040 g/L a 5 °C, se van 12,24
t/año disueltas y el rendimiento sale 94,15 %; con 11,1, anclada en el mismo
punto, daría 2,872 g/L, se irían 17,23 t/año y el rendimiento sería 93,80 %. O
sea **0,35 puntos de rendimiento**, y ningún veredicto se mueve. La elección está
hecha por el argumento de arriba, no por el tamaño del efecto.

**Y aquí está el hallazgo que conviene no perder de vista.** La solubilidad
acuosa de la aspirina está mal establecida en la literatura: va de 3 a 4,6 g/L
cerca de 25 °C según la fuente. La monografía de la FIP da la causa, y es
física, no descuido: **la aspirina se hidroliza a ácido salicílico mientras se
mide**. Los autores dicen que las medidas de equilibrio «a menudo de 24 h o más
a 37 °C» son la razón probable de la discrepancia, y ellos mismos eligieron
tiempos de agitación de 15 a 45 minutos para que no se hidrolizara más del 2 %.

Consecuencia para el simulador: esta curva sirve para el orden de magnitud del
rendimiento, no para afinarlo. Hay que decirlo en el documento del ejemplo E6.
Es, además, la misma química que obliga a lavar la torta en frío y a secar por
debajo de 60 °C, así que no es un detalle de la medición: es una propiedad del
producto que el caso tiene que mostrar.

## Lo que queda abierto

- La curva de la aspirina mejoraría mucho con una serie medida con corrección
  por hidrólisis. Si aparece, reemplaza al ancla más pendiente.
- Falta la solubilidad en la mezcla etanol-agua de la recristalización. El
  cristalizador declara un solo componente disolvente, así que E6 tendrá que
  entrar una solubilidad efectiva y decir que es una aproximación.
- Extender el rango del salicílico por encima de 40 °C necesita densidad de la
  disolución, no solo del agua, y probablemente una serie medida propia.
- **Hallazgo lateral, no es de E2.** La densidad del agua que da el motor por
  Spencer-Danner-Rackett sale 1017 kg/m³ a 0 °C, frente a los 999,8 reales: la
  correlación no captura el máximo de densidad del agua a 4 °C y extrapola mal
  por debajo de unos 10 °C. Por eso la conversión de unidades de este documento
  no la usa. Merece su propia tarea.
