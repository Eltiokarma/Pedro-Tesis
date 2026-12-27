# Del lienzo PFD estacionario a una red transitoria (C3)

`dynamic_pfd_network.py` traduce un diagrama del lienzo, ya resuelto por el
solver estacionario, a un caso público
[`dynamic-network/v3`](REDES_MULTIFLUIDO.md). La condición inicial de la red es
el estacionario del PFD: caudales, temperaturas y composiciones de las
corrientes. El lienzo no tiene volúmenes de líquido retenido ni inventarios, así
que todo lo que hace falta y el PFD no da se declara como supuesto, con su
procedencia. Lo que una red de líquidos con caudales impuestos no puede
representar se rechaza con un motivo por causa; no se aproxima en silencio.

```python
from dynamic_pfd_network import compile_solved_copy, compile_flowsheet_to_network
resultado = compile_solved_copy(fs)            # resuelve una COPIA del lienzo y la traduce
resultado["network"]                           # JSON dynamic-network/v3 válido
resultado["assumptions"]                       # [{target, value, unit, provenance, detail}]
resultado["warnings"], resultado["steady_state"], resultado["mapping"]
resultado["exchangers"]                        # por intercambiador de dos lados: UA ajustado, UA ε-NTU, cierre…
```

```console
python gate_dynamic_pfd_network.py --out outputs/dynamic_pfd_network_gate.json --overwrite
python -m pytest tests/test_dynamic_pfd_network.py tests/test_dynamic_network_dialog_v3.py -q
```

En el editor Qt de redes (menú Simulación → «Red transitoria e
intercambiadores…»), el botón **Importar lienzo** hace lo mismo con el diagrama
abierto: resuelve una copia (el lienzo no cambia), carga la red y abre la
pestaña **Supuestos**, con una fila por valor deducido. Si algo no se traduce,
la línea de estado lista las causas y el caso cargado no cambia. Desde C3d el
intercambiador de dos lados aparece en la pestaña **Intercambiadores** con sus
tramos y orientación, y sus supuestos (`heat_exchangers.<equipo>.*`) en
**Supuestos** (capturas `docs/capturas/C3d_*_{antes,despues}.png`, generadas con
`tools/capturas_c3d.py`). Su perfil inicial no es uniforme: para cambiar el
número de tramos hay que volver a traducir con `options["exchanger_cells"]`
(el editor no interpola perfiles).

## Procedencia de cada número

| Procedencia | Significado | Ejemplos |
|---|---|---|
| `from_pfd` | Leído del lienzo, o deducido de él sin supuestos. | Caudal en kg/s (t/año · 1000 / 8760 h / 3600 s), temperatura en K, volumen S de un recipiente (m³), área S de un intercambiador (m²), Cp y densidad del fluido, potencia que reproduce las temperaturas del PFD, UA (agrupado o ajustado a N celdas) y h que lo da, perfil estacionario inicial de las celdas. |
| `assumed_default` | Valor por defecto del adaptador. | Llenado inicial 0,5 y niveles de parada 0,05–0,95; residencia de 30 s (intercambiador) y 5 s (bomba, válvula, mezclador, divisor); masa mínima 1 kg; UA al ambiente 0; ambiente 298,15 K; trazador 0; duración 3 veces la mayor residencia; intercambiador distribuido con 20 celdas, contracorriente, longitud 2 m, h iguales en ambos lados, pared de 2 mm, 15 W/(m·K), 7800 kg/m³ y 500 J/(kg·K), U = 500 W/(m²·K) solo si falta el área; atol 1e-4 del integrador con intercambiadores distribuidos. |
| `user` | Dado en `options`. | `vessel_fill_fraction`, `volume_m3={"T-101": 30}`, `holdup_kg={"E-101": 50}`, `exchanger_residence_s`, `duration_s`, `exchanger_model="lumped"`, `exchanger_cells`, `exchanger_flow_arrangement` (texto o `{"E-1": "co_current"}`), `exchanger_area_m2={"E-1": 40}`, `exchanger_length_m`, `exchanger_wall_*`, `exchanger_U_W_m2_K`, … |

Los valores `assumed_default` no son datos de planta. La red generada lleva
`provenance.classification = "documented_adaptation"` y una nota que lo dice.

## Traducción por equipo

| Equipo del lienzo | En la red | Deducción |
|---|---|---|
| `Vessel — *`, `Storage tank — *` | Un inventario `variable`. | Masa = ρ · S · llenado; límites ρ · S · (0,05; 0,95). Sin S se rechaza salvo `options["volume_m3"]`. |
| Intercambiador con un solo lado de proceso (el otro es un servicio): carcasa y tubos, tubo doble, placas, espiral, aerorrefrigerante | Un inventario `fixed`. | Masa = caudal · 30 s. `heat_power_W` = Cp · Σ ṁ · (T_salida − T_entrada): la potencia que reproduce las temperaturas del PFD con el Cp constante del fluido. Si difiere del duty declarado se avisa (ver abajo). |
| Intercambiador con dos lados de proceso (puertos `tube_*` y `shell_*`) | Por defecto, un componente distribuido [`dynamic-heat-exchanger/v1`](REDES_CON_INTERCAMBIADOR.md) con id `<equipo>`: el lado de entrada más caliente va a `hot_in`/`hot_out`, el otro a `cold_*`. | Ver «Intercambiador distribuido» abajo. |
| Ídem con `options["exchanger_model"] = "lumped"` | Dos inventarios `fixed` (`<equipo>_tubos`, `<equipo>_coraza`) y un `heat_link`. | UA = Q_frío / (T_salida caliente − T_salida fría). Es un modelo **agrupado** (una celda por lado): ese UA reproduce el estacionario, no es el UA de diseño del equipo. El cierre entre los dos Cp constantes va como potencia del lado caliente y se informa. Queda para comparar. |
| `Pump — *`, `Valve — control*`, `Valve — 3-way`, `Mixer — static/inline/impeller`, `Splitter — *` | Un inventario `fixed`. | Masa = caudal · 5 s (mínimo 1 kg); potencia que reproduce su salida (p. ej. el calentamiento de la bomba). |
| Corriente de alimentación (sin equipo de origen) | Frontera en `sources`, id `<corriente>_alim`. | T y fluido de la corriente; trazador 0. |
| Corriente de producto (sin equipo de destino) | Arista con destino `null`. | |

Cada circuito hidráulico (componente conexa por materia) recibe un fluido. Su
Cp es la **secante** de la entalpía del solver estacionario
(`stream_enthalpy.specific_enthalpy_kJ_kg`) entre la menor y la mayor
temperatura de las corrientes de esa composición; su densidad, la de mezcla de
`thermo_db` (Rackett) a la temperatura media. Circuitos con la misma composición
comparten fluido.

Con el Cp constante de la red, la potencia que reproduce exactamente las
temperaturas del PFD no siempre coincide con el duty que el PFD declara. Cuando
difieren más de 0,1 % (o 1 W), `warnings` lo dice con ambos números. En el
ejemplo `hydraulic`, la bomba P-101 declara 80,6 W, pero sus temperaturas
(25 → 26 °C) piden 662 W: la red usa 662 W y lo avisa. No se corrige el PFD.

Si se declaran pérdidas al ambiente (`options["ua_ambient_W_K"] > 0`), la potencia
de cada inventario suma UA · (T − T_amb) para que la red siga arrancando en el
estacionario; cada compensación queda en `assumptions` como
`nodes.<id>.ambient_loss_compensation_W` (revisión C7a, hallazgo H1).

## Intercambiador distribuido (C3d)

El componente tiene N celdas por lado (`exchanger_cells`, 20 por defecto) y una
pared sólida por celda. Lo que el lienzo da y lo que se supone:

- **Disposición**: la de `options["exchanger_flow_arrangement"]`; si no, el
  atributo `flow_arrangement` del bloque si existiera (hoy el bloque del lienzo
  no lo tiene); si no, contracorriente (`assumed_default`), la misma que supone
  el solver estacionario al revisar LMTD y cruce de temperaturas.
- **Área**: el tamaño S del bloque (m², área de transferencia del catálogo) ×
  unidades en paralelo; o `exchanger_area_m2`; si falta, UA_ε-NTU / U con un U
  supuesto. Ambos lados usan la misma área.
- **Masas**: las del modelo agrupado (caudal · 30 s por lado, u `holdup_kg`/2);
  área de paso = masa / (ρ·L) con L supuesta, que no cambia ni el estacionario
  ni las capacidades.
- **UA**: se ajusta (bisección) para que el estacionario **de las N celdas**
  dé exactamente la salida fría del PFD; con Q del lado frío, la caliente sale
  sola. Ese estacionario es lineal y se resuelve exacto. h (igual en los dos
  lados, supuesto) sale de 1/UA = 2/(h·A) + e/(k·A).
- **Condición inicial**: los perfiles de fluido caliente, frío y pared son el
  estacionario de las celdas con las entradas del PFD, de modo que la red
  arranca en reposo.
- **UA continuo**: el UA de la relación efectividad–NTU de la disposición
  (contracorriente o paralelo, sin mezcla transversal; fórmulas de texto,
  transcritas, cotejo pendiente) se informa junto al ajustado en
  `exchangers[...]` y en el detalle del supuesto. Con N finito el modelo de
  celdas mezcladas en serie transfiere menos que el continuo con el mismo UA,
  así que el UA ajustado es mayor: en el caso sintético, +6,5 % con 8 celdas,
  +2,5 % con 20 y +0,38 % con 128 (primer orden en 1/N). Con N = 1 coincide con
  el UA del modelo agrupado.
- **Cierre**: con Cp constantes por fluido, el calor que cede el lado caliente y
  el que recibe el frío pueden diferir. Si la diferencia supera
  max(10⁻⁹·Q; 10⁻⁶ W), un inventario fijo `<equipo>_cierre` (residencia de
  5 s) en la salida caliente aplica esa potencia y la salida vuelve a la del
  PFD; si supera 0,1 % (o 1 W) se avisa en `warnings`.
- Si la disposición no alcanza la efectividad del PFD (cruce de temperaturas),
  o las N celdas no la alcanzan con el área y la pared, se rechaza con el motivo.
- La tolerancia absoluta del integrador es 10⁻⁹ también con intercambiadores
  distribuidos (C3e). Hasta C3d se subía a 10⁻⁴: el libro externo de energía
  del núcleo parte de 0 J y en un estacionario exacto su tasa es ruido de
  redondeo, y con un atol escalar de 10⁻⁹ ese ruido gobernaba el paso (BDF
  126 832 evaluaciones en la corrida sintética de 464 s; Radau agotaba el
  presupuesto de 2×10⁵). Ahora el núcleo da a sus seis libros de auditoría un
  atol propio, rtol × escala inicial de cada magnitud (ver
  `docs/REDES_TRANSITORIAS.md`), y la misma corrida usa 502 evaluaciones con
  BDF y 1 434 con Radau.

## Rechazos (todos se listan juntos)

| Causa | Motivo |
|---|---|
| Reactor | La red no tiene reacción química. |
| Columna, rehervidor, condensador, evaporador, caldera, caldera de recuperación, secador, cristalizador | Equilibrio de fases o cambio de fase. |
| Horno | Sin modelo transitorio de combustión ni de su serpentín. |
| Compresor, turbina, ventilador, soplador | Gas compresible. |
| Decantador, centrífuga, filtro, ciclón | Reparten composiciones. |
| Torre de enfriamiento | Contacto con aire y evaporación. |
| Válvula de alivio | Abre por presión y la red no tiene presiones. |
| Corriente con vapor, gas o sólido | La red solo admite líquido incompresible. |
| Corriente de energía | La red solo transporta materia. |
| Composiciones distintas en un mismo circuito | La red no mezcla fluidos distintos. |
| Salidas de un bloque a temperaturas distintas | No es un inventario mezclado. |
| Bloque que no conserva masa (desvío > 10⁻⁹ relativo) | El PFD no está convergido: resuelva el balance (F5). |
| Intercambiador con varias entradas sin puertos `tube_*`/`shell_*` | No se puede emparejar cada entrada con su salida. |
| Dos lados con calor no positivo o salida caliente por debajo de la fría | El modelo agrupado no lo representa (cruce de temperaturas). |
| Efectividad del PFD inalcanzable con la disposición, o con N celdas, el área y la pared | El intercambiador distribuido no la reproduce; más celdas, más área o `exchanger_model = "lumped"`. |
| Solver estacionario en `error` | La condición inicial no sería un estacionario. |

De los ejemplos del repo, `hydraulic` (bomba → intercambiador → recipiente) y
`pasteurizer` (bomba → calentador → recipiente → enfriador) se traducen;
`feed_effluent` (horno, reactor), `distillation` (columna, rehervidor, vapor),
`cw_natural` (torre de enfriamiento, alivio, aire) y `leche_gloria`
(centrífuga, evaporadores, vapor, sólido) se rechazan con sus motivos.

## Verificación

Clasificación: `documented_adaptation` (la red reproduce el estacionario del PFD
con supuestos declarados) más `analytical_limit` (exponencial matricial armada
desde el JSON público en `dynamic_pfd_network_examples.linear_reference`, sin
importar el ensamblador, el RHS ni el integrador de la red; las celdas del
intercambiador distribuido se arman desde su geometría con
`dynamic_network_multifluid_examples._exchanger_terms`, como en el gate de redes
multifluido; y efectividad–NTU continua con resistencia de pared). No se
ejecutó otro simulador ni hay datos experimentales. Evidencia:
[`outputs/dynamic_pfd_network_gate.json`](../outputs/dynamic_pfd_network_gate.json).

El caso sintético `synthetic_two_fluid_flowsheet()` tiene tolueno (2 kg/s,
80 → 50 °C) pasando por un tanque de 2 m³ y una bomba hacia los tubos de E-1,
y agua (3 kg/s, 20 °C) por la coraza; la salida del agua (28,72 °C) cierra Q con
las entalpías del solver, y el solver estacionario la reproduce. Es un caso
propio, no una planta ni un caso publicado.

| Check | Casos | Umbral | Medido |
|---|---|---|---|
| 1. El estacionario del PFD es estacionario de la red | `hydraulic`, `pasteurizer`; sintético con intercambiador distribuido (contracorriente, cocorriente, resuelto, con inventario de cierre) y agrupado | \|dT/dt\| en t = 0 < 10⁻⁹ K/s (celdas incluidas); deriva en la corrida < 10⁻⁶ K; residuo < 10⁻⁹ | distribuido: dT/dt ≤ 2,2×10⁻¹³ K/s, deriva ≤ 6,3×10⁻¹³ K, residuo ≤ 7,1×10⁻¹⁶; agrupado y ejemplos: dT/dt ≤ 1,3×10⁻¹⁶ K/s, deriva 0 K |
| 2. Escalón de temperatura de alimentación frente a exponencial matricial | sintético distribuido y agrupado (+10 K, dos fluidos) y `pasteurizer` (+5 K), BDF y Radau | < 2×10⁻⁴ K en inventarios y celdas; residuo < 10⁻⁹ | distribuido: inventarios 1,2×10⁻⁶ K y celdas 5,8×10⁻⁶ K (BDF), 8,4×10⁻⁸ y 3,2×10⁻⁷ K (Radau); agrupado 3,3×10⁻⁶ K (BDF), 1,7×10⁻⁷ K (Radau); `pasteurizer` 5,7×10⁻⁸ K (BDF), 4,6×10⁻¹⁰ K (Radau); masa por fluido 0 |
| 3. Rechazos con motivo | 4 ejemplos y 6 defectos sintéticos (vapor, composición mezclada, salidas a T distintas, masa sin cerrar, reactor, corriente de energía) | todos rechazados | 10/10 |
| 4. Procedencia | todos los casos y `options` del usuario | toda entrada en {from_pfd, assumed_default, user}; `options` marca `user` | sí |
| 5. Ida y vuelta | todos los casos | SHA-256 estable; `validate_network` idempotente | sí |
| 6. Distribuido frente a ε-NTU continuo al refinar N | sintético, N = 8…128, contracorriente y cocorriente | salidas de las celdas = PFD (< 10⁻⁹ K); ε-NTU con el UA ajustado: error decreciente, < 0,2 K con 128 celdas, último orden en (0,8; 1,2); UA de 1 celda = UA agrupado (10⁻⁹ relativo) | celdas − PFD ≤ 9,3×10⁻¹² K; ε-NTU − PFD: 1,22 → 0,074 K (contra), 1,12 → 0,069 K (co); órdenes 1,023 → 1,003 y 1,006 → 1,001; UA ajustado / UA_ε-NTU − 1: 6,5 % → 0,38 % (contra); 1 celda − agrupado 2×10⁻¹⁵ |

El check 1 usa el ensamblador de producción para las derivadas en t = 0; la
deriva nula durante toda la corrida y el check 2 (referencia independiente) son
los que verifican la trayectoria.

## Límites

- El intercambiador de dos lados es distribuido desde C3d (antes, agrupado). Su
  UA y su h reproducen el estacionario del PFD con las N celdas elegidas; no son
  el UA ni los coeficientes de película de diseño, y el reparto h caliente =
  h frío, la pared y la longitud son supuestos: fijan la dinámica (inercia de la
  pared, retardo de transporte), no el estacionario. Sin mezcla transversal ni
  pasos múltiples de tubos (solo contracorriente o cocorriente puros).
- Las residencias y llenados por defecto fijan las constantes de tiempo; con
  ellos, la dinámica es ilustrativa. Para una instalación concreta hay que dar
  volúmenes y masas reales en `options` o en el editor.
- Cp y densidad constantes por fluido; sin presión, sin cambio de fase, sin
  composición transportada (solo el trazador pasivo).
- Los recipientes son inventarios mezclados con caudales impuestos: el nivel
  cambia solo si el usuario cambia caudales con eventos.
- El lienzo no guarda el resultado del adaptador: la red se edita y se guarda
  aparte como JSON v3.
