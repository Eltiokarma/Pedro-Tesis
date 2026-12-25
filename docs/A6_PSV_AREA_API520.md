# A6.1 Área de orificio de la PSV para vapor (API 520 Parte I) y orificio API 526

Fecha: 2026-12-24 · Rama: `claude/zealous-johnson-qqt4r9-a6-psv-area`

Primera parte de A6 (seguridad del lazo). La PSV de A3.7
(`safety_valve.py`, `docs/A3_PSV_MIRILLA.md`) ya tenía presión de ajuste,
capacidad declarada y carga a aliviar. Ahora el inspector calcula, para
vapor de agua, el **área de orificio requerida** y elige el **orificio
normalizado de API 526** que la cubre. El validador del lazo («PRV sin
PSV aguas abajo», «flash sin venteo»…) es A6.2, al final de este
documento.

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

## A6.2 Validador del lazo de vapor

Fecha: 2026-12-25 · Rama: `claude/zealous-johnson-qqt4r9-a6-2-validador`

Cuatro advertencias de diseño en `steam_loop_audit.py`. Las publica el
auditor unificado (`flowsheet_consistency_audit`) en la categoría
`steam_safety`, con severidad **warning**. El informe del solver las
muestra en su propia tarjeta, «Seguridad del lazo de vapor», y el bloque
afectado se pinta de advertencia en el lienzo. Son advertencias y no
errores: el balance cierra igual, y el estado es una revisión de diseño,
como el aviso de A3.4 que ya era warning. El solver no cambia ningún
número.

**Topología, no nombres.** Cada criterio mira el tipo de equipo, los
puertos, las conexiones y el estado resuelto de las corrientes. El nombre
o el tag de un bloque no cuentan (lo prueba
`test_el_criterio_es_topologico_no_por_nombre`). «Mismo lado de presión»
quiere decir que el recorrido del grafo sólo atraviesa bloques que no
cambian la presión a propósito: divisores, mezcladores estáticos y en
línea, cabezales de servicio, mirillas y desobrecalentadores. Cualquier
otro bloque corta el recorrido: válvulas, trampas, tanques,
intercambiadores y máquinas.

### Criterios

| # | Código | Dispara cuando | Fuente |
|---|---|---|---|
| 1 | `prv_sin_psv` | una PRV activa (con ajuste) no tiene una `Valve — relief` en su mismo lado de presión | API Std 521, alivio por falla de un control automático: la PRV que falla abierta expone el lado de baja a la presión de entrada; ASME BPVC VIII-1 UG-125, todo recipiente lleva protección contra sobrepresión. **De memoria**, sin sección ni página verificadas |
| 2a | `vapor_humedo` | una corriente de agua pura con título 0 < x < 0,999 llega a un elemento de línea de vapor (divisor o cabezal de servicio, PRV o entrada de vapor de un desobrecalentador) y no viene de la descarga de una trampa ni de la salida líquida de un tanque flash | Spirax Sarco, *The Steam and Condensate Loop*, bloque 10 (distribución de vapor): el condensado que corre por una línea de vapor causa golpe de ariete y se drena con pierna de drenaje y trampa. **De memoria**, sin página |
| 2b | `usuario_sin_trampa` | un usuario de vapor (le entra agua pura con x ≥ 0,999 y no es un equipo del propio lazo ni una máquina) descarga agua líquida o bifásica que llega, por el mismo lado de presión, a un tanque flash o a un desaireador sin pasar por una trampa ni por una válvula de control (drenaje por nivel) | U.S. DOE, Steam Tip Sheet #1 (trampas); Spirax Sarco, bloque 11. El vapor vivo que entra al retorno provoca golpe de ariete por condensación. **De memoria** |
| 3 | `flash_sin_alivio` | un `Flash tank — condensate` con entrada no tiene PSV en su espacio de vapor, ni en el mismo lado de presión aguas abajo; o, si está a ≤ 1,113 bar a (1,013 + 0,1), su vapor no sale a un extremo abierto (venteo) | ASME VIII-1 UG-125 y UG-133(c): recipientes unidos por tubería sin válvulas de bloqueo se protegen como una unidad. Ediciones anteriores a 2021; desde 2021 la Div. 1 remite a la Sección XIII. **De memoria** |
| 4 | `contrapresion` | la descarga de una trampa llega a una presión P₂ mayor que la que admite: termodinámica, P₂ > 0,80·P₁; flotador o termostática, P₁ − P₂ < 0,1 bar. También cuando la presión del retorno (tanque flash, desaireador o la entrada del bloque siguiente) supera en más de 0,05 bar a la `trap_back_pressure_bar` declarada: la trampa se calculó contra una presión que no es la real | 80 %: hojas técnicas de trampas termodinámicas de Spirax Sarco (TD52 y similares), **de memoria**. 0,1 bar: **supuesto** (las tablas de capacidad de catálogo empiezan cerca de ese ΔP). 0,05 bar: tolerancia numérica |

Notas sobre cada criterio:

1. **PRV.** Reemplaza el gancho de A3.4. Aquel aceptaba cualquier PSV
   aguas abajo, aunque estuviera detrás de un usuario, una trampa y un
   tanque flash, es decir, en otro nivel de presión. Ahora la PSV tiene
   que estar en el cabezal de baja. El inspector de la PRV sigue mostrando
   «PSV aguas abajo» con la misma búsqueda (`steam_station.psv_downstream`
   delega en `steam_loop_audit`). La advertencia sale una sola vez, por la
   auditoría: ya no llega por `energy_warnings`. No se verifica que el
   ajuste de la PSV quede por debajo de la presión máxima admisible del
   lado de baja, porque el bloque no la tiene.
2. **Trampa ausente.** El flowsheet no tiene cotas ni longitudes, así que
   «punto bajo» y «final de cabezal» no se pueden leer de él. Tampoco
   modela pérdidas de calor en las líneas: el vapor seco sigue seco. Lo
   que el modelo sí ve es dónde hay condensado. Por eso el criterio 2a
   dispara donde el condensado llega a un cabezal, a una PRV o a un
   desobrecalentador. La corrección es la trampa de pierna de drenaje de
   A3.1: su puerto `vapor` sigue hacia el cabezal y el condensado sale por
   la descarga. El retorno de condensado aguas abajo de una trampa es
   bifásico por diseño y no dispara. El criterio 2b cubre el otro caso de
   trampa ausente, un usuario que descarga directo al sistema de
   condensado. No dispara si el condensado va a una bomba (condensador de
   un ciclo Rankine con bomba de extracción) ni si sale a un extremo
   abierto (un PFD que no dibuja el retorno). Si se debe exigir una pierna
   de drenaje al final de cada cabezal aunque el modelo no tenga
   condensado ahí, lo decide Karma (§8 del ROADMAP).
3. **Flash.** El venteo sólo cuenta como alivio en un receptor
   atmosférico. Un tanque a presión cuyo vapor sale del dibujo hacia un
   cabezal no dibujado dispara, porque el validador no puede ver si ese
   cabezal tiene PSV.
4. **Contrapresión.** P₁ es la presión de la entrada de la trampa. P₂ es
   la mayor entre la contrapresión declarada y la del elemento que recibe
   la descarga, atravesando mirillas, mezcladores y divisores. Si la
   descarga va a una bomba, la bomba fija su succión y no se compara. No
   se suma la columna de elevación del retorno (0,1 bar por metro), porque
   no hay cotas.

### Medición en los 66 ejemplos

Primero se midió, antes de conectar el validador al auditor: se resolvió
cada ejemplo del manifiesto y se corrió `audit_steam_loop` sobre el
estado resuelto. Resultado: **0 advertencias en los 66**, también en
`lazo_vapor_lacteo`. Sólo dos ejemplos tienen equipos del lazo
(`lazo_vapor_lacteo`, y `cw_natural` con una PSV de agua). Ningún ejemplo
cambia de estado: `gate_examples.py` y `gate_physical_examples.py` siguen
66/66 con los mismos 7 en `warning`, y ningún golden se mueve.

`lazo_vapor_lacteo` sale limpio en los cuatro criterios:

- PRV-101 tiene PSV-102 en el divisor SP-102. PRV-102 tiene PSV-103 en
  SP-103, a través de MX-101 y DSH-101, que no cambian la presión.
- Ninguna línea de vapor lleva condensado. El vapor de caldera es
  saturado seco, las PRV lo sobrecalientan y el DSH deja 5 K sobre la
  saturación.
- Los cuatro usuarios descargan por trampa.
- V-201, a 2,013 bar a, tiene PSV-201 en SP-202. V-202 es un receptor
  atmosférico y ventea S-205 a un extremo abierto. La pregunta de la §8
  («¿basta el venteo de V-202 o se pide PSV?») sigue abierta, pero el
  criterio de aquí acepta el venteo.
- Las trampas son de flotador y su contrapresión declarada es la del
  tanque que recibe: 11,013 → 2,013, 5,013 → 2,013 y 2,013 → 1,013 bar a.
  La ΔP más chica es 1,0 bar.

Si se le quita PSV-102 al lazo, dispara una sola advertencia,
`prv_sin_psv` en PRV-101. Con la regla de A3.4 ese caso salía limpio,
porque contaba PSV-201, que está detrás de E-102, ST-102 y V-201.

### Pruebas y capturas

`tests/test_a6_2_validador.py`, 14 tests. Cada advertencia tiene un
flowsheet sintético que la dispara y su versión corregida que no:

- PRV sin PSV, y con PSV en el cabezal; PSV detrás de una válvula de
  control (dispara); nombres cambiados (dispara igual).
- Vapor húmedo en un cabezal, y con pierna de drenaje; descarga bifásica
  de trampa en un divisor (no dispara).
- Usuario sin trampa, y con trampa; condensado a bomba (no dispara).
- Flash a 3 bar a sin PSV, y con PSV; receptor atmosférico venteado (no
  dispara) y sin salida de vapor (dispara).
- Termodinámica a 90 % de P₁, y a 75 %; flotador con 0,05 bar de ΔP, y
  con 0,2; contrapresión declarada menor que la del tanque, y la
  corregida.
- El lazo lácteo limpio, y sin PSV-102.
- La tarjeta del informe y su contador.

`tests/test_a3_estacion_reductora.py` ahora busca el aviso de la PRV en
`consistency_warnings`.

Capturas (`tools/capturas_a6_2.py`, Qt offscreen; «antes» corrido sobre
`origin/main`), con el lazo sin PSV-102:
`docs/capturas/a6_2_informe_{antes,despues}_{claro,oscuro}.png` y
`a6_2_inspector_prv_{antes,despues}_{claro,oscuro}.png`. Antes, el
informe salía «Convergió» y el inspector daba «PSV aguas abajo: PSV-201».
Después, el informe muestra la tarjeta «Seguridad del lazo de vapor» y el
inspector dice «ninguna».

## Lo que queda de A6

- Presión máxima admisible del lado de baja de cada PRV, para exigir la
  PSV sólo cuando hace falta y verificar su ajuste.
- Cotas y longitudes de las líneas, para el drenaje de puntos bajos y
  finales de cabezal, y la columna de elevación del retorno.
