# A3.3 Desaireador

Fecha: 2026-12-24 · Rama: `claude/zealous-johnson-qqt4r9-a3-3-desaireador`
(apilada sobre A3.4, `claude/zealous-johnson-qqt4r9-a3-4-prv`, PR #168).

Bloque nuevo del lazo de vapor (roadmap, Frente A). No se agregó a los
ejemplos existentes: eso es A4. Modelo en `deaerator.py`; pruebas en
`tests/test_a3_desaireador.py`.

## Qué es en el simulador

Eq_type nuevo `"Deaerator — tray"`, tag de equipo `DA` (ISA 5.1 no lo cubre):
desaireador térmico presurizado de bandejas. El domo de bandejas va sobre el
tanque de almacenamiento.

| Puerto                | Lado / posición | Clase       | Para qué                                  |
|-----------------------|-----------------|-------------|-------------------------------------------|
| `retorno`             | izquierda, 0,22 | proceso in  | retorno de condensado (al domo)           |
| `makeup`              | izquierda, 0,40 | proceso in  | agua de reposición tratada (al domo)      |
| `vapor_calentamiento` | derecha, 0,70   | proceso in  | vapor de calentamiento (al tanque)        |
| `venteo`              | arriba, 0,38    | venteo      | no condensables + vapor arrastrado        |
| `salida`              | abajo, 0,70     | proceso out | BFW saturado a la bomba de alimentación   |

Se aceptan más entradas líquidas que las dos con nombre: todas las que no son
el vapor cuentan como líquidos.

Datos del bloque (Modo especial del inspector):

| Campo               | Unidad | Default | Significado                                         |
|---------------------|--------|---------|-----------------------------------------------------|
| `da_pressure_bar`   | bar a  | 0       | presión del tanque; 0 = modelo inactivo             |
| `da_vent_fraction`  | —      | 0       | venteo / vapor de calentamiento (**supuesto**)      |
| `da_steam_max_kg_h` | kg/h   | 0       | vapor disponible; 0 = sin límite                    |

Ningún default es un dato publicado: 0 significa «no declarado».

## Modelo

El BFW sale como **líquido saturado a la presión del tanque**. El vapor de
calentamiento sale del balance. El venteo es una fracción declarada f del
vapor:

    B = ΣL + S − V,   V = f·S
    Σ L_i·h_i + S·h_s = B·h_f(P) + V·h_g(P)
    ⇒ S = (ΣL·h_f − Σ L_i·h_i) / (h_s − (1 − f)·h_f − f·h_g)

Todas las h salen de la función de entalpía del solver (`stream_enthalpy`):
h_f es la del líquido a T_sat(P) y h_g la del vapor saturado a P (IF97). Así
el balance que verifica el solver cierra exacto. T_sat(P) se toma de IF97
(`steam_tables`).

Es la definición del DOE (Steam Tip Sheet #18): el consumo de vapor es el
necesario para llevar el agua entrante a la saturación, más lo que se ventea,
menos el revaporizado de los retornos.

El bloque fija las T, P y fases de sus dos salidas (BFW y venteo a P_tanque,
lock de origen `solver`), como hace la torre de enfriamiento. El balance de
energía genérico del solver no lo toca. El cálculo se repite en el lazo
térmico porque depende de las T de entrada. El vapor calculado se lleva aguas
arriba por los bloques de paso 1-entrada/1-salida (p. ej. la PRV que lo
alimenta), porque la regla de masa del solver solo re-deriva salidas.
`steam_station.propagate_demand_upstream` hace eso, y el agua del
desobrecalentador (A3.4) la usa también.

### Cuando no cierra

- **Sobra vapor.** Los líquidos ya traen más energía que la saturación (un
  retorno de condensado caliente que revaporiza al entrar). En ese caso no se
  usa vapor de calentamiento y el excedente sale por el venteo como
  revaporizado saturado. Lo mismo pasa si el usuario fijó un caudal de vapor
  mayor que el requerido. El aviso lo marca como medida de ahorro (el DOE
  menciona condensar el revaporizado sobrante cuando el retorno viene a alta
  presión).
- **Falta vapor.** El vapor disponible (el máximo declarado o el caudal fijado
  por el usuario) no alcanza. El BFW sale subenfriado y no queda desaireado.
  Su T sale del balance de energía, invirtiendo la misma función de entalpía.
- Una entrada que llega a menos presión que el tanque no puede entrar a un
  desaireador presurizado sin bomba: el solver lo advierte.
- También advierte si falta la corriente de vapor o la de venteo.

## Supuestos

- **Fracción de venteo.** La declara el usuario. El DOE dice que el venteo
  depende del tipo y tamaño del desaireador y de la proporción de makeup, y no
  da un valor. Las pruebas y las capturas usan 0,5 % del vapor como supuesto,
  no como dato.
- Desaireación perfecta: no se modela el O₂ residual ni los no condensables
  como especie. El venteo se trata como vapor de agua saturado.
- ΔP interno despreciable; las dos salidas quedan a la presión del tanque.
- El líquido usa el modelo de Cp (A2.3 pendiente). A 105,1 °C su h queda
  0,54 kJ/kg (−0,12 %) bajo IF97, y a 80 °C 0,56 kJ/kg. El efecto sobre el
  vapor calculado se mide abajo.
- **Costo: supuesto.** Turton (Apéndice A) no trae desaireadores. Se reusa la
  curva de `"Vessel — horizontal"` con S = volumen del tanque: el tanque
  domina el costo, y el domo de bandejas no se cuenta. La fuente queda
  rotulada `supuesto_A3.3_curva_recipiente_horizontal`.

## Verificación

**Límite analítico** (IAPWS-IF97 en las cinco h; clasificación de
`docs/VERIFICACION_SOLVER_TRANSITORIO.md`). El caso:

- 5 000 kg/h de retorno a 80 °C y 5 000 kg/h de makeup a 15 °C, ambos a
  3 bar a;
- vapor saturado de 3 bar a;
- tanque a 0,2 bar g = 1,213 bar a (T_sat = 105,09 °C), el punto de diseño
  típico de un desaireador presurizado según Spirax Sarco, «Pressurised
  deaerators» (*The Steam and Condensate Loop*);
- venteo de 0,5 % del vapor (supuesto).

Resultados:

| Magnitud       | IF97 puro   | Simulador     | Diferencia |
|----------------|-------------|---------------|------------|
| Vapor          | 1 062,0 kg/h | 1 061,3 kg/h | −0,07 %    |
| BFW            | —           | 11 056,0 kg/h a 105,095 °C | — |
| Venteo         | —           | 5,31 kg/h     | —          |

Balance de masa y de energía del bloque: 0 a 1e-6. La diferencia es el efecto
del modelo de Cp del líquido.

No se encontró un ejemplo resuelto publicado de desaireador accesible en esta
sesión: la red no llega a spiraxsarco.com ni a energy.gov, y los resultados
del buscador no traían los números del ejemplo de Spirax. Por eso el caso
queda como límite analítico. Cuando se tenga el PDF del DOE #18 o el módulo
de Spirax, conviene reproducir su ejemplo con página.

## Glifo, paleta e inspector

- Glifo `desaireador` en `glyph_specs.py`: domo vertical con bandejas sobre
  el tanque horizontal, con los tramos de los cinco puertos. Usa las mismas
  primitivas y roles de trazo que los demás. Ícono propio en `icons.py`;
  `pfd_symbols` reusa `vessel-horizontal`.
- Cuelga del botón de paleta de separadores y recipientes.
- Tarjeta «Desaireador» en el diagnóstico del inspector (P y T_sat,
  líquidos, vapor, venteo con su supuesto, BFW y fuente) y sus tres campos en
  Modo especial.

Capturas (antes en la rama de A3.4 `56bfa72`, donde el desaireador no existe
y la misma planta se arma con un recipiente horizontal; después en esta rama;
`tools/capturas_a3_3.py`):

- Lienzo: `docs/capturas/a3_3_lienzo_{antes,despues}_{claro,oscuro}.png`
- Glifos del grupo: `docs/capturas/a3_3_glifos_{antes,despues}_{claro,oscuro}.png`
- Paleta: `docs/capturas/a3_3_paleta_{antes,despues}_{claro,oscuro}.png`
- Inspector: `docs/capturas/a3_3_inspector_da_{antes,despues}_{claro,oscuro}.png`
  y `a3_3_inspector_da_especial_despues_{claro,oscuro}.png`

La planta de las capturas es de demostración: el vapor llega de la caldera
por la PRV de A3.4 a 3 bar a, sobrecalentado a 157,4 °C, y por eso pide
1 037 kg/h.
