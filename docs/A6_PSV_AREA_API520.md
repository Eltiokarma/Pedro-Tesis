# A6.1 Área de orificio de la PSV para vapor (API 520 Parte I) y orificio API 526

Fecha: 2026-12-24 · Rama: `claude/zealous-johnson-qqt4r9-a6-psv-area`

Primera parte de A6 (seguridad del lazo). La PSV de A3.7
(`safety_valve.py`, `docs/A3_PSV_MIRILLA.md`) ya tenía presión de ajuste,
capacidad declarada y carga a aliviar. Ahora el inspector calcula, para
vapor de agua, el **área de orificio requerida** y elige el **orificio
normalizado de API 526** que la cubre. El validador del lazo («PRV sin
PSV aguas abajo», «flash sin venteo»…) **no** está aquí: espera al ejemplo
A4.

Es un cálculo de diseño. El solver no lo usa: ningún balance, mensaje del
solver ni golden cambia.

## Ecuación

API 520 Parte I, ecuación de vapor (saturado o sobrecalentado, flujo
crítico), forma SI:

    A = 190,5 · W / (P1 · K_d · K_b · K_c · K_N · K_SH)

| Símbolo | Unidad | Qué es | Valor en el simulador |
|---|---|---|---|
| A | mm² | área efectiva de descarga requerida | resultado |
| W | kg/h | caudal a aliviar | `psv_relief_load_kg_h`; si es 0, todo lo que entra (salida bloqueada, como en A3.7) |
| P1 | kPa a | presión de alivio: ajuste + sobrepresión admisible + atmosférica | `psv_set_pressure_bar` (ya en bar a) + sobrepresión |
| K_d | – | coeficiente de descarga efectivo | 0,975: el valor de API para dimensionamiento preliminar |
| K_b | – | corrección por contrapresión | 1 (válvula convencional en flujo crítico; ver límites) |
| K_c | – | combinación con disco de ruptura | 1 (sin disco) |
| K_N | – | corrección de Napier por presión | 1 si P1 ≤ 10 339 kPa; si no, (0,02764·P1 − 1000)/(0,03324·P1 − 1061), definida hasta 22 057 kPa |
| K_SH | – | corrección por sobrecalentamiento | 1 si saturado; si no, tabla de la 10.ª ed. (`data/api520_ksh_10e.json`) |

**Forma de Napier.** Es la fórmula de Napier para vapor saturado,
W = 51,5 · A · P1 (lb/h, in², psia), con los factores de API. La
constante 190,5 es 51,5 pasada a kg/h, kPa y mm²:
645,16 · 6,894757 / (0,45359237 · 51,5) = 190,4 (API redondea a 190,5;
lo comprueba `test_forma_napier_usc_equivale_a_la_si`).
`capacidad_vapor_api520` es la misma ecuación despejada para W: cuánto
alivia un orificio dado a P1.

**Presión de alivio.** La sobrepresión se declara en % del ajuste
**manométrico** (`psv_overpressure_pct`, 10 por defecto), con un mínimo de
3 psi (20,7 kPa): ASME BPVC VIII-1 UG-125(c). P1 [bar a] = ajuste [bar a]
+ sobrepresión. Para calderas ASME I la sobrepresión admisible es 3 % y
para el caso de fuego en recipientes 21 %: el usuario la cambia en «Modo
especial».

**Saturado o sobrecalentado.** La T es la de la corriente que entra a la
PSV. Si T ≤ T_sat(P1) + 0,5 K (T_sat por IAPWS-IF97, `steam_tables.py`),
K_SH = 1. Si no, interpolación bilineal en la tabla. Bajo la primera
columna (205 °C) se toma K_SH = 1, como hace fluids; bajo 500 kPa se usa
la fila de 500 kPa (supuesto: la tabla no baja más). Sobre 625 °C o
22 000 kPa no se calcula y se avisa.

**Orificio.** La menor letra de API 526 cuya área efectiva cubre A:

| Letra | D | E | F | G | H | J | K | L | M | N | P | Q | R | T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| in² | 0,110 | 0,196 | 0,307 | 0,503 | 0,785 | 1,287 | 1,838 | 2,853 | 3,60 | 4,34 | 6,38 | 11,05 | 16,00 | 26,00 |
| mm² | 71 | 126 | 198 | 325 | 506 | 830 | 1 186 | 1 841 | 2 323 | 2 800 | 4 116 | 7 129 | 10 323 | 16 774 |

(mm² = in² × 645,16, exacto.)

## Fuentes, y qué se leyó de verdad

- **API Std 520 Parte I** («Sizing, Selection, and Installation of
  Pressure-relieving Devices»), sección «Sizing for steam relief» (§3.7
  en la 7.ª ed. de 2000; §5.7 en la 9.ª de 2014 y la 10.ª de 2020): la
  ecuación, K_N, K_d = 0,975, K_c y la tabla de K_SH. **El estándar no se
  leyó directamente** (es de pago y no estaba disponible en la sesión), así
  que no se cita página. La ecuación, la fórmula de K_N, la tabla de K_SH
  de la 10.ª ed. y los dos ejemplos se tomaron de su transcripción en
  **fluids 1.3.1** (Caleb Bell, licencia MIT, PyPI), archivo
  `fluids/safety_valve.py`, funciones `API520_A_steam`, `API520_N`,
  `API520_SH` y las listas `_KSH_Pa_10E`, `_KSH_K_10E`,
  `_KSH_factors_10E`. La tabla se pasó a kPa y °C sin redondear (el JSON
  dice de dónde viene).
- **API Std 526**: áreas efectivas de los orificios D…T. Misma
  transcripción (`API526_A_sq_inch`, `API526_letters`).
- **ASME BPVC VIII-1 UG-125(c)**: sobrepresión admisible de 10 % o 3 psi,
  lo que sea mayor. Se cita de memoria del código, no de una copia leída
  en esta sesión.
- Se intentaron los manuales públicos de fabricantes (Emerson,
  *Pressure Relief Valve Engineering Handbook*, TP-V300, cap. 5 «Steam
  sizing»; Spirax Sarco, «Safety valve sizing»), pero sus dominios no
  están permitidos en la red de la sesión. Si Karma los habilita, conviene
  repetir la verificación contra el ejemplo del manual con su página.

## Verificación

Clasificación según `docs/VERIFICACION_SOLVER_TRANSITORIO.md`
(`tests/test_a6_psv_area.py`):

1. **Reproducción publicada, Ejemplo 4 de API 520-I 7.ª ed.** Vapor
   saturado, W = 69 615 kg/h, P1 = 12 236 kPa a (ajuste + 10 % +
   atmosférica), K_d = 0,975, K_b = K_c = 1. Resultado publicado
   (transcripción de fluids, «Example 4 from [1] 7th edition, matches»):
   **1 103 mm², orificio K**.
   - Aquí: K_N = 1,0115 (API redondea 1,01), K_SH = 1 (592,5 K está bajo
     T_sat = 599,3 K a 12 236 kPa), **A = 1 099,0 mm², orificio K**
     (1 186 mm²). Diferencia: −0,4 %.
   - La diferencia es K_SH: para vapor saturado API pone K_SH = 1; fluids
     interpola su tabla de la 7.ª ed. a 592,5 K y obtiene 0,996. Con ese
     K_SH la ecuación de aquí da 1 103,47 mm² (igual a 1e-5). Con K_N
     redondeado a 1,01 como en el estándar sale 1 100,6 mm².
   - Tolerancia del test: 0,5 % sobre 1 103,47 mm² y la misma letra.
2. **Comparación entre simuladores (fluids 1.3.1, ejecutado el
   2026-12-24 en la sesión; no es dependencia del repo).** K_SH de la
   tabla de la 10.ª ed. en cinco puntos (0,8551 a 12 236 kPa y 707 K;
   0,9516; 0,8798; 0,8177; 0,7480) y el área del caso que fluids rotula
   «Example 4 from the 10th edition» (sobrecalentado a 707,04 K):
   **1 285,19 mm²**, orificio L. Coinciden a 1e-9. Como la tabla es la
   misma transcripción, esto prueba la interpolación y la ecuación, no los
   datos.
3. **Casos de prueba (no publicados):** PSV de 9 bar a con 1 500 kg/h de
   vapor saturado → P1 = 9,799 bar a, A = 299 mm², orificio G (325 mm²,
   alivia 1 627 kg/h); capacidad declarada menor que la carga; carga que
   excede el T; sobrecalentado; contrapresión; líquido; balance sin
   cambios; guardado y lectura de los campos nuevos.

## En el simulador

- Campos nuevos del bloque (`flowsheet_model.Block`, «Modo especial»):
  `psv_overpressure_pct` (10, % del ajuste manométrico) y
  `psv_backpressure_bar` (0 = atmosférica, bar a).
- `safety_valve.psv_sizing(block, fs)` devuelve P1, factores, área,
  orificio, su área, lo que alivia a P1 y los avisos.
- Inspector, «Diagnóstico», tarjeta de la PSV: «Área requerida» (con K_N,
  K_SH y P1) y «Orificio API 526» (letra, área, capacidad). La tarjeta
  «Capacidad» se pinta de peligro si la capacidad declarada no cubre la
  carga.
- Avisos: área mayor que el orificio T («repartir la carga entre varias
  PSV»); capacidad declarada menor que la carga (también con la válvula
  cerrada: es de diseño; si está abierta no se repite el «EXCEDE» que ya da
  A3.7); entrada que no es vapor de agua (líquido, mezcla u otro fluido:
  no se calcula); contrapresión sobre la relación crítica; contrapresión
  sobre 10 % del ajuste en una válvula convencional.

Capturas (Qt offscreen, `tools/capturas_a6.py`):
`docs/capturas/a6_inspector_psv_{antes,despues}_{claro,oscuro}.png`,
`a6_inspector_psv_especial_{antes,despues}_{claro,oscuro}.png` y
`a6_inspector_psv_aviso_despues_{claro,oscuro}.png`.

## Supuestos y límites

- **K_b = 1 siempre.** Vale para una válvula convencional en flujo
  crítico. Con contrapresión sobre 10 % del ajuste se avisa: una válvula
  de fuelle balanceado lleva el K_b de la curva del fabricante (API 520-I
  tiene una figura genérica), que no está modelado.
- **Flujo crítico.** La ecuación de vapor supone flujo crítico. Se avisa
  si P2/P1 supera 0,546, la relación crítica de un gas ideal con k = 1,3
  (supuesto, valor habitual para vapor sobrecalentado; con k = 1,135 del
  saturado sería 0,577). Con flujo subcrítico la ecuación sobrestima la
  capacidad.
- **K_d = 0,975** es el valor preliminar. Con la válvula elegida manda el
  K_d certificado del fabricante.
- **Solo vapor de agua** (composición ≥ 99,9 % agua y fase vapor). El
  dimensionamiento de gases, líquidos y dos fases (API 520-I, otras
  secciones y anexo de dos fases) queda fuera.
- No verifica la pérdida del ramal de entrada (regla del 3 %) ni la
  contrapresión desarrollada en la descarga.

## Lo que queda de A6

- Validador del lazo: PRV sin PSV aguas abajo, trampa ausente en un punto
  bajo, flash sin venteo, retorno contra contrapresión excesiva. Espera a
  A4: sin el ejemplo del lazo no hay contra qué probarlo.
