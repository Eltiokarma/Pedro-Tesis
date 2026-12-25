# A7 — Candidatos para el catálogo de equipos de vapor

Fecha de consulta: 2026-12-25. Son **candidatos**: este documento no modifica
`data/equipos_comerciales.json` ni el código. Cargar el catálogo sigue
pendiente.

Resumen: 12 fichas aceptadas de 6 fabricantes, en 5 de las 6 categorías. Los
**economizadores de condensación siguen en cero**: se abrió el catálogo de Bosch
y no publica ningún parámetro del equipo.

| Categoría | Aceptados |
|---|---|
| Trampas con monitoreo inalámbrico | 3: Armstrong AIM ST6700 y SteamEye; Yokogawa XS822 (son monitores que se montan junto a la trampa, no trampas) |
| Bombas de condensado accionadas por vapor | 5: Armstrong EPT-308, EPT-312 y PT-516; TLV GP10L y GP14M |
| Termocompresores (TVR) | 2 series: TLV SC (11 modelos) y Schutte & Koerting 4F, tipos 420 y 426 (**parcial**: sin capacidad) |
| Recompresión mecánica (MVR) | 1 serie: Howden eMVR, 4 modelos (**parcial**: sin potencia ni caudal por modelo) |
| Economizadores de condensación | 0 |
| Recuperadores de calor de purga | 1 serie: Burnham Commercial HR, 10 modelos |

«Parcial» quiere decir que el PDF identifica los modelos y da algún límite o
dimensión, pero no la capacidad con la que se elige el equipo.

## 1. Método y criterio

1. Las URL se buscaron con un buscador; sus resúmenes no se usaron como dato.
2. Cada PDF se descargó con `curl` del sitio del fabricante. Se extrajo el
   texto y se miró la página renderizada de cada tabla o gráfica citada.
3. Solo entra lo que está escrito en la página. **No se leyeron valores de
   curvas**: donde el dato es una gráfica, se dice.
4. Si el sitio del fabricante rechazó la descarga (403) no se rodeó: sin
   espejos, cachés, distribuidores ni simulación de un navegador.
5. Los PDF no se suben al repo (derechos de autor). El SHA-256 permite
   comprobar que se trata del mismo archivo.

«Pág. PDF» cuenta desde la primera hoja del archivo; «impresa» es el número
que lleva la página.

**Estado de certeza.** El catálogo no tiene un campo con ese nombre. Lo expresa
con `S` o `S_no_publicado` (motivo cerrado) y con `granularidad`
(`docs/BRIEF_CATALOGO_COMERCIAL.md`). Aquí se usan esos términos, y para cada
dato se añade una de estas tres marcas, propias de este documento:

- **Tabla**: valor impreso como límite del modelo.
- **Punto**: valor impreso, válido solo en las condiciones indicadas.
- **Gráfica**: el fabricante solo publica una curva; no se transcribe un valor.

Todas las presiones del fabricante son manométricas, salvo donde se indica.
`trap_back_pressure_bar` del simulador es absoluta: al comparar hay que sumar
la presión atmosférica.

## 2. Aceptados

### 2.1 Documentos abiertos

| Id | Título y edición | URL | SHA-256 |
|---|---|---|---|
| D1 | Armstrong, *Steam Trap Monitoring — AIM ST6700 Series & ISA100 Wireless*, 304-C-EN, 04/24 (archivo del 2025-03-20), 4 págs. | <https://www.armstronginternational.com/wp-content/uploads/Broch_AIM_ST6700_ISA100_304C_EN_20250320.pdf> | `644fb769dc117749bc3347a82260c2f906ed71b93a9b5bd0e6155022127d1d77` |
| D2 | Armstrong, *SteamEye – Steam System Monitoring*, 185-D-EN, 04/25, 8 págs. | <https://www.armstronginternational.com/wp-content/uploads/Broch_SteamEye_185D_EN_20250430.pdf> | `73b79700557770e8016d347f4b2b2bc5e2d89b6565e6217ef1654dd2677c5e57` |
| D3 | Armstrong International SA, *EPT-300 Series Pumping Trap*, CRE-236/237, sin fecha impresa (metadatos: 2020-04, modificado 2021-01), 2 págs. | <https://www.armstronginternational.com/wp-content/uploads/Data_SeriesEPT300_PumpingTrap_EMEA_EN.pdf> | `707909f61cee61f2e70f98f9296ba702ec581ae9ad3db821c767abda635a1d4d` |
| D4 | Armstrong, *PT-516 High Capacity Pump Trap*, págs. 222-224 del catálogo, sin fecha impresa (metadatos: 2013-11, modificado 2014-03), 3 págs. | <https://www.armstronginternational.com/wp-content/uploads/Data_SeriesPT516_PumpTrap_EN.pdf> | `1bd283c78fbc56b12b944270607e21a64125ebf6a9f54c869155cac2858a5cbd` |
| D5 | TLV, *Compact Mechanical Pump… Model GP10L*, SDS M2404-02, Rev. 4/2021, 4 págs. | <https://www.tlv.com/sites/default/files/tlv_assets/product_v2/pdf/e-gp10l-hp.pdf> | `4ebe25e62762f1ac93293fccc0b08ab1b7f706e29a649bf816ebce9f3ad28c57` |
| D6 | TLV, *Compact Mechanical Pump… Model GP14M*, SDS M2404-14, Rev. 4/2021, 4 págs. | <https://www.tlv.com/sites/default/files/tlv_assets/product_v2/pdf/e-gp14m-hp.pdf> | `4876d1e7984c8d3ce12d1a7e87ac599ef5ea584fe8cd952ad07ee637de6339d1` |
| D7 | TLV, *Steam Compressor Unit / System — SC Series*, Pamphlet M4802, Rev. 3/2025, 2 págs. | <https://www.tlv.com/sites/default/files/tlv_assets/product_v2/catalog/pdf/e-pamphlet-21-hp.pdf> | `b63eb13281f5658db0054bea4c8b6bfe6d4f8f1ccde6206dc72cefcea2b040a5` |
| D8 | TLV, *Steam Compressor — Model SC*, SDS M4802-04, Rev. 2/2019, 4 págs. | <https://www.tlv.com/sites/default/files/tlv_assets/product_v2/pdf/e-sc110-hp.pdf> | `c6b15175cbd95279d3cc35d1e73c0f5a1e376edd5cac95e125ccc59784d48837` |
| D9 | Howden (Chart Industries), *eMVR — 'Easy' MVR Vapor Compressors*, © 2024, sin código (metadatos: 2024-05-30), 2 págs. sin número impreso | <https://files.chartindustries.com/Howden_eMVR.pdf> | `3f84fbf517a0a11d96d89699060c4d2676abdca39f3a136a067b4aa98a0b6965` |
| D10 | Burnham Commercial, *Blowdown Heat Recovery System — Flash Economizer*, Form No. PL81465601011-12/12-1Mc, © 2012, 2 págs. sin número impreso | <https://www.burnhamcommercial.com/wp-content/uploads/2019/08/09304_BlowdownHeatRecoverSystem_loresproof.pdf> | `fa56c57b3905c7072c4d7c5393535509d7df84805554e9472f32c75f3c5cdea9` |
| D11 | Schutte & Koerting, *Jet Compressors*, Bulletin 4F, 2023-06-23 (impreso en la última página), 8 págs. | <https://www.s-k.com/wp-content/uploads/2023/07/4F_steam_jet_compressors_brochure.pdf> | `644eca0edc5e2857e4cdc725e01d576f0a4e6c2f7c186821d05193cb6a1f624e` |
| D12 | Yokogawa, *XS822 Steam Trap Monitoring Module*, GS 01W06G01-01EN, 5.ª ed., marzo de 2026, 7 págs. | <https://web-material3.yokogawa.com/2/36306/files/GS01W06G01-01EN_005_XS822.pdf> | `ede5eef510db0e8e59fbeafb3abd1b8de427a9b707b8f22b6b8f3747fe4599c6` |

### 2.2 Trampas con monitoreo inalámbrico

**Armstrong AIM ST6700** (D1). Transmisor acústico y de temperatura ISA100
Wireless que se sujeta a la tubería antes de la trampa.

| Parámetro | Valor | Cita | Pág. PDF / impresa | Marca |
|---|---|---|---|---|
| Estados que informa | bien, fría, fuga de vapor | «Steam Trap Condition: 1=OK, 2=COLD, 3=BLOW-THROUGH» | 3 / 3 | Tabla |
| Presión mínima de operación | 1 barg | «Min. Operating Pressure — 15psig (1barg)» | 3 / 3 | Tabla |
| T máxima de proceso | 440 °C | «Max. Process Temperature — 824°F (440°C) *»; la nota dice «See IOM, not derated on ambient temperature using specific installation kit»: 440 °C sin reducir el límite ambiental exige ese kit | 3 / 3 | Tabla |
| Diámetro de tubería | DN15 a DN300 | «½” to 12” (DN15 to DN300)» | 3 / 3 | Tabla |
| T ambiente | −40 a 70 °C | «-40°F to 158°F (-40°C to 70°C)» | 3 / 3 | Tabla |

**Armstrong SteamEye**, monitores series 4300, 4700 y 4700R (D2).

| Parámetro | Valor | Cita | Pág. PDF / impresa | Marca |
|---|---|---|---|---|
| Presión de vapor | 0 a 104 barg | «Steam pressure from 0psig (0barg) to 1,500psig (104barg)» | 3 / 3 | Tabla |
| T máxima de proceso | 315 °C | «Maximum process temperature: 600°F (315°C)» | 3 / 3 | Tabla |
| Monitores por puerta de enlace | hasta 2000 | «Up to 2,000 wireless monitors per gateway» | 3 / 3 | Tabla |
| Radio | 902–928 MHz | «Operating Frequency — 902-928 MHz» | 3 / 3 | Tabla |
| Trampas compatibles (4700 y 4700R) | cualquier marca | «for any make or model of steam trap» | 5 / 5 | Tabla |

**Yokogawa XS822** (D12, impresas = págs. PDF). Módulo de temperatura y
ultrasonido. **No transmite solo**: «functions as a wireless steam trap
monitoring device when paired with the “XS110A Wireless Communication Module”»
(pág. 1).

| Parámetro | Valor | Cita | Pág. PDF / impresa | Marca |
|---|---|---|---|---|
| T máxima del vapor | 440 °C; según código, M 195 °C, H 255 °C, E 440 °C | «Maximum Steam Temperature: 440°C (824°F)*»; «Up to 195°C», «Up to 255°C», «Up to 440°C» | 1 y 4 / 1 y 4 | Tabla |
| P mínima del vapor | 100 kPa (14,5 psi); el PDF no dice si es manométrica | «Minimum Steam Pressure: 100 kPa (14.5 psi)» | 1 / 1 | Tabla |
| Estados que informa | bien, fría, fuga de vapor | «Detects the conditions of steam traps (Good, Cold, Blow through) every hour» | 2 / 2 | Tabla |
| Diámetro de tubería | ½ a 2 in; mayores, consultar | «Pipe Size 1/2” or 3/4”» a «Pipe Size 2”» | 4 / 4 | Tabla |
| T ambiente | −40 a 70 °C | «Operating: -40 to 70°C» | 2 / 2 | Tabla |
| Batería | 10 años con envío cada hora y 23 ± 2 °C | «Battery life is 10 years under the following conditions» | 1 / 1 | Punto |

El sensor de temperatura mide de −40 a 200 °C (pág. 1): el límite de 440 °C es
del vapor, con disipadores, y no de la lectura. Va a 15 cm o menos de la
entrada de la trampa (pág. 3).

- **Certeza:** `granularidad: "familia"` en SteamEye (los límites son del
  sistema, no de cada serie de monitor) y `"modelo"` en ST6700 y XS822. No hay
  `S`.
- **Uso en el simulador:** el bloque `Steam trap`. El estado «blow-through»
  corresponde conceptualmente a `trap_failed_open`; ninguno de los tres
  monitores da el orificio de la trampa, así que `trap_orifice_mm` sigue siendo
  dato del usuario.
- **No cargar hoy como `Steam trap`.** Sus límites de presión y temperatura son
  del sensor; en esa entrada pasarían por límites de la trampa. Hace falta una
  clase de accesorio.
- La página 2 de los dos folletos de Armstrong trae pérdidas de vapor por orificio con fuente
  declarada «AM0017 by UNFCCC». No se propone cargarlas: son un cálculo general,
  no un dato del equipo, y servirían como mucho de contraste para la fórmula de
  Napier de `steam_trap.py`.

### 2.3 Bombas de condensado accionadas por vapor (sin electricidad)

**Armstrong EPT-308 y EPT-312** (D3). Cita del accionamiento: «Non-electric –
Uses inexpensive steam, air or gas to operate the pump trap» (pág. 1 / CRE-236).

| Parámetro | EPT-308 | EPT-312 | Cita o tabla | Pág. PDF / impresa | Marca |
|---|---|---|---|---|---|
| P máxima de operación | 9 barg | 9 barg | «Maximum Operating Pressure 9 barg.» | 1 / CRE-236 | Tabla |
| P y T de diseño del recipiente | 10 barg a 250 °C | igual | «Maximum Allowable Pressure (Vessel Design) 10 barg @ 250°C.» | 1 / CRE-236 | Tabla |
| Descarga por ciclo | 45 L | 45 L | «Discharge per cycle 45 liters» | 1 / CRE-236 | Tabla |
| Entrada × salida | DN 50 × DN 50 | DN 80 × DN 50 | Tabla CRE-237-3 | 2 / CRE-237 | Tabla |
| Capacidad, vapor motriz a 7,0 bar y contrapresión de 1,0 bar | 4945 kg/h | 6485 kg/h | «4 945» y «6 485», tabla CRE-237-3 | 2 / CRE-237 | Punto |
| Capacidad, vapor motriz a 8,5 bar y contrapresión de 4,0 bar | 2995 kg/h | 3360 kg/h | «2 995» y «3 360», tabla CRE-237-3 | 2 / CRE-237 | Punto |

Condiciones de la tabla: carga de llenado de 300 mm, condensado a 93 °C como
mínimo y válvulas de retención externas de Armstrong. El encabezado anuncia
«up to 9 040 kg/h», pero la tabla llega a 7530 kg/h con vapor. El valor mayor
coincide con multiplicar por el factor 1,20 de 900 mm de carga (7530 × 1,20 =
9036; inferencia nuestra, el PDF no lo dice).

**Armstrong PT-516** (D4). Cita: «low maintenance, non-electric solution»
(pág. 1 / 222).

| Parámetro | Valor | Cita o tabla | Pág. PDF / impresa | Marca |
|---|---|---|---|---|
| P máxima de operación | 10 bar (150 psig) | «Maximum Operating Pressure on standard unit: 150 psig (10 bar).» | 1 / 222 | Tabla |
| P y T de diseño | 10 bar a 277 °C (150 psig a 500 °F) | «150 psig @ 500°F (10 bar @ 277°C)» | 1 / 222 | Tabla |
| Capacidad, vapor motriz a 100 psig (7 bar) y contrapresión de 15 psig (1 bar) | 25 254 kg/h | «55,675 / 25,254», tabla de capacidades | 2 / 223 | Punto |
| Capacidad, vapor motriz a 150 psig (10,34 bar) y contrapresión de 80 psig (5,5 bar) | 11 145 kg/h | «24,570 / 11,145», tabla de capacidades | 2 / 223 | Punto |

Condiciones: carga de llenado de 24 in, condensado a 200 °F como mínimo y
válvulas de retención externas de Armstrong. **Aviso de vigencia:** el PDF no
lleva fecha y sus metadatos son de 2013-2014. Está publicado en el sitio actual,
pero conviene confirmar que el modelo se siga vendiendo antes de cargarlo.

**TLV PowerTrap GP10L** (D5) y **GP14M** (D6). Cita común: «No electric power or
additional level controls required» (pág. 1 de cada hoja; sin número impreso).

| Parámetro | GP10L | GP14M | Cita | Pág. PDF | Marca |
|---|---|---|---|---|---|
| P máxima de operación (PMO) | 1,05 MPaG = 10,5 barg | 1,4 MPaG = 14 barg | «Maximum Operating Pressure (MPaG) PMO 1.05» / «1.4» | 1 | Tabla |
| T máxima de operación (TMO) | 185 °C | 220 °C | «Maximum Operating Temperature (°C) TMO 185» / «220» | 1 | Tabla |
| P del medio motriz | 0,03 a 1,05 MPaG | 0,03 a 1,4 MPaG | «Motive Medium Pressure Range (MPaG) 0.03 to 1.05» / «0.03 to 1.4» | 1 | Tabla |
| Contrapresión máxima | 0,05 MPa menos que la motriz | igual | «0.05 MPa less than motive medium pressure used» | 1 | Tabla |
| Descarga por ciclo | 6,0 L aprox. | 12,5 L aprox. | «Approx. 6.0» / «Approx. 12.5» | 1 | Tabla |
| Capacidad de descarga | curvas | curvas | «Discharge Capacity», condensado a 90 °C y carga de 630 mm | 2 | Gráfica |
| Consumo de vapor motriz | curva | curva | «Steam Consumption (kg) (per 1 tonne condensate)» en la hoja del GP10L | 3 | Gráfica |

Incoherencia de las propias hojas: la pág. 1 del GP10L da una carga mínima de
300 mm y la pág. 2 da 450 o 400 mm según la conexión. En el GP14M el texto dice
300 mm, y el eje de la curva de corrección empieza en 350 mm. No usar ese mínimo
sin consultar a TLV.

- **Certeza de las cinco:** `S_no_publicado: "otra_magnitud"` (publican kg/h de
  condensado, no kW al eje) y `granularidad: "modelo"`.
- **Uso en el simulador:** no hay un bloque de bomba movida por vapor. Con
  `Pump — positive displacement` se puede verificar presión y temperatura, pero
  ese bloque mide su tamaño en kW: no representa el vapor motriz ni su retorno.
  Hace falta un bloque o modo propio con vapor motriz, contrapresión y carga de
  llenado. `Q_max_m3_h` se omite: pasar de kg/h a m³/h exige elegir una densidad
  y la capacidad depende del punto.

### 2.4 Termocompresores (TVR)

#### Serie TLV SC

Es un eyector que comprime vapor de baja presión con vapor motriz. Citas:
«Steam compressor that recovers low pressure steam at higher pressure for reuse»
(D8, pág. 1) y «No electricity required, so suitable for explosion-proof areas
(with COS pressure control valve)» (D8, pág. 1). Solo la versión con válvula COS
prescinde de electricidad según esa frase.

Tabla de D7, pág. PDF 2 (sin número impreso):

| Modelo | P máx. de operación (MPaG) | P del vapor motriz (MPaG) | Succión máx. de vapor (kg/h), **solo en el punto indicado** |
|---|---|---|---|
| SC1-1, SC1-2 | 1,6 | 0,6 a 1,6 | 100 |
| SC1-3 | 2,0 | 0,6 a 2,0 | 100 |
| SC2-1 | 1,6 | 0,6 a 1,6 | 360 |
| SC2-2 | 1,0 | 0,6 a 1,0 | 360 |
| SC2-3 | 2,0 | 0,6 a 2,0 | 360 |
| SC7-1 | 1,6 | 0,6 a 1,6 | 770 |
| SC7-3 | 2,0 | 0,6 a 2,0 | 770 |
| SC14 (solo eyector) | 2,0 | 0,6 a 2,0 | 1400 |
| SC21 (solo eyector) | 2,0 | 0,6 a 2,0 | 2170 |
| SC31 (solo eyector) | 2,0 | 0,6 a 2,0 | 3110 |

- Punto de la succión: «0.8 MPaG motive steam pressure; 0.05 MPaG suction steam
  pressure; 0.2 MPaG discharge steam pressure» (D7, pág. 2). Marca: **Punto**.
- T máxima de operación: 220 °C, «Max. Operating Temperature (ºC) TMO 220»
  (D7, pág. 2). Presiones y temperatura: **Tabla**.
- Definición de la relación de arrastre: «Entrainment Ratio = Motive Steam
  Quantity (kg/h) / Suction Steam Quantity (kg/h)» (D8, pág. 4). **Es motriz
  sobre succión**, la inversa de la que usan otros textos.
- Único punto impreso con número: relación 3,9 a 0,9 MPaG motriz, 0,1 MPaG de
  succión y 0,3 MPaG de descarga; con 300 kg/h de succión salen 1170 kg/h de
  motriz y 1470 kg/h de descarga (D8, condiciones en pág. 3 y cálculo en
  pág. 4). El resto son curvas y el fabricante avisa: «only approximations».
- Discrepancia entre ediciones: para la válvula CV-COS, D8 (2019) da una presión
  admisible PMA de 1,6 MPaG y D7 (2025) da 2,0 MPaG para CV-COS-16. No se usa
  PMA; las presiones de operación coinciden en ambas.
- **Certeza:** `S_no_publicado: "punto_de_operacion"`, `granularidad: "modelo"`.
- **Uso en el simulador:** ninguno hoy. No hay `eq_type` de eyector y
  `Compressor — …` no sirve, porque mide kW al eje. Un bloque nuevo tendría dos
  entradas (motriz y succión) y una salida, balance de masa y energía propio y
  la relación de arrastre como dato del fabricante.

#### Schutte & Koerting, boletín 4F: tipos 420 y 426 (parcial)

Los tipos 425, 427 y 439 (págs. 4 y 5) tienen también tabla de dimensiones, pero
el boletín no les da presión ni clase de brida. «When both motive and suction
gases are steam, the compressor is generally referred to as a
"thermocompressor"» (D11, pág. 1; impresas = págs. PDF). Las figuras 9 a 11
(págs. 6 y 7) usan el **tipo 426** con vapor; el 420 es de tobera fija y el 426,
de aguja automática.

| Parámetro | Tipo 420 | Tipo 426 | Cita | Pág. | Marca |
|---|---|---|---|---|---|
| P de diseño interna, unidades estándar | 150 psig (10,3 bar g) | no publicada | «standard units have 150 psig internal design pressure» | 3 | Tabla |
| Clase de bridas | 150 lb | 300 lb | «Flange ratings are 150 lb.» / «Standard flange ratings are 300 lb.» | 3 / 5 | Tabla |
| Tamaños en tabla | 1, 1½, 2, 2½, 3, 4, 5 y 6 in | 3, 4, 5, 6, 8, 10, 12, 14 y 16 in | tablas 1 y 4 | 3 / 5 | Tabla |
| Conexión motriz, del menor al mayor | ¾ a 3 in | 1½ a 10 in | columnas «G» y «Pressure Inlet» | 3 / 5 | Tabla |
| Peso, del menor al mayor | 14 a 450 lb (6 a 204 kg) | 206 a 2350 lb (93 a 1066 kg) | «Net Weight (Lbs.)» / «Weight (Lbs)» | 3 / 5 | Tabla |
| Material estándar | cuerpo y difusor de hierro dúctil, tobera inoxidable | cuerpo y difusor de acero, tobera y aguja inoxidables | «Standard materials are…» | 3 / 5 | Tabla |

- **Sin capacidad ni relación de arrastre.** El boletín remite a otro documento:
  «Request "Performance Data Supplement to Bulletin 4F."» (pág. 2). Sin él no se
  puede seleccionar un tamaño.
- El texto del 426 anuncia «3 thru 24 inch sizes», pero la tabla 4 termina en 16.
- La pág. 7 trae una regla económica, no una prestación: conviene si 1 lb de
  vapor de baja se arrastra con 6 lb de motriz. No usarla como dato del equipo.
- **Certeza:** `S_no_publicado: "punto_de_operacion"`, `granularidad: "familia"`.
  Los 10,3 bar g son de diseño del 420, no de operación. **Uso:** el mismo bloque
  de eyector que falta para TLV SC.

### 2.5 Recompresión mecánica (MVR): serie Howden eMVR (parcial)

Turboventilador con motor integrado «for low mass flow applications» (D9, pág.
PDF 1). La pág. 1 nombra cuatro modelos y la tabla de la pág. 2 los llama EMVR1,
EMVR3, EMVR5 y EMVR7.

| Modelo | Brida A, DIN 2501 PN 6 | Brida B, DIN 2501 PN 16 | Largo total A | Peso |
|---|---|---|---|---|
| eMVR-1 | DN 200 | DN 65 | 903 | 319 kg |
| eMVR-3 | DN 250 | DN 100 | 933 | 336 kg |
| eMVR-5 | DN 300 | DN 125 | 959 | 358 kg |
| eMVR-7 | DN 350 | DN 200 | 1028 | 392 kg |

Tabla del plano, D9, pág. PDF 2; marca **Tabla**. El plano no imprime la unidad
de las longitudes (por la escala, mm: inferencia nuestra) ni dice cuál brida es
la aspiración; en el dibujo, A es la axial y B la radial.

| Parámetro de toda la serie | Valor | Cita | Pág. PDF | Marca |
|---|---|---|---|---|
| P máxima de operación | 5,0 bar **absolutos** | «Max. Op. Pressure: 5.0 bara» | 2 | Tabla |
| Eficiencia | más de 80 %, sin decir de qué tipo ni en qué punto | «>80% Efficiencies.» | 1 | publicitario: no usar como `eta` |
| Impulsor | titanio fundido, Inconel 625 o súper dúplex 2507 | «Cast Titanium, Inconel 625, 2507 Super Duplex» | 2 | Tabla |
| ΔT frente a caudal, de 1 a 4 etapas | solo curva | «eMVR Performance Range», vapor saturado a 100 °C y 101,3 kPa(a) | 2 | Gráfica |

- **La curva es de la serie, no de un modelo**: sus líneas se distinguen por el
  número de etapas. No hay potencia, rpm, caudal ni ΔT por modelo.
- La pág. 1 dice «Oil Free» y la pág. 2, «oil lubrication» para los cojinetes.
  El PDF no lo aclara: no declararlo libre de aceite sin consultar.
- **Certeza:** `S_no_publicado: "punto_de_operacion"`, `granularidad: "familia"`.
- **Uso en el simulador:** `Compressor — centrifugal` (S en kW de eje, 450 a
  3000), cuyo contraste con vapor es `steam_expander.steam_compressor`, o
  `Fan — centrifugal radial` (S en m³/s, 1 a 100). Solo se podría verificar la presión.
  **Ojo con la base:** 5,0 bar es absoluta, y las presiones de operación de
  las bombas y de TLV SC son manométricas; el catálogo no distingue. En bar g serían unos 4,0.

### 2.6 Recuperadores de calor de purga: serie Burnham Commercial HR

Es el **recuperador completo**, no solo el tanque flash: «Complete system
configured to include: flash separator mounted above and flanged to a stainless
steel or copper coil» y «Recovers heat from surface blowdown to heat boiler feed
or make-up water» (D10, pág. PDF 1). Tabla de la pág. PDF 2; marca **Tabla**:

| Modelo | Purga, GPM (m³/h) | Reposición, GPM (m³/h) | Caída de presión del serpentín, psi (bar) |
|---|---|---|---|
| HR-39 | 3 (0,68) | 9 (2,04) | 9 (0,62) |
| HR-315 | 3 (0,68) | 15 (3,41) | 9 (0,62) |
| HR-612 | 6 (1,36) | 12 (2,73) | 8 (0,55) |
| HR-630 | 6 (1,36) | 30 (6,81) | 10 (0,69) |
| HR-1020 | 10 (2,27) | 20 (4,54) | 13 (0,90) |
| HR-1050 | 10 (2,27) | 50 (11,36) | 10 (0,69) |
| HR-2040 | 20 (4,54) | 40 (9,08) | 18 (1,24) |
| HR-20100 | 20 (4,54) | 100 (22,71) | 10 (0,69) |
| HR-3060 | 30 (6,81) | 60 (13,63) | 15 (1,03) |
| HR-30150 | 30 (6,81) | 150 (34,07) | 18 (1,24) |

- Los m³/h y bar son conversión nuestra, con galón de EE. UU. (el PDF solo dice
  «GPM»). La caída es «Across water coil at maximum flow.» (pág. 2).
- Presión: «MAWP of 150 PSIG», «Safety Relief Valve set at 150 PSIG» y prueba a
  225 psig (pág. 2). 150 psig = 10,3 bar g; es presión **admisible del
  recipiente**, no la de la caldera, porque el separador expande la purga.
- **No publica** temperatura, potencia, área del serpentín, volumen del
  separador ni fracción de calor recuperado.
- Errata del PDF: la pág. 1 dice «ASME Section VII» y la 2, «Section VIII,
  Division 1». La VIII es la de recipientes a presión.
- **Vigencia:** el folleto es de diciembre de 2012. Confirmar que se siga
  vendiendo.
- **Certeza:** `S_no_publicado: "otra_magnitud"` (publica caudal, no m³ ni m²) y
  `granularidad: "modelo"`.
- **Uso en el simulador:** la cadena de `boiler_blowdown.recovery_chain`, que son
  dos bloques: `Flash tank — condensate` (S en m³) y un intercambiador (S en m²).
  Aquí es un solo paquete con serpentín, no con placas. Falta un campo o bloque
  de paquete con caudal de purga y de reposición. Cargado hoy como tanque flash
  aprobaría sin revisar el caudal, que `datasheet.py` solo calcula para bombas,
  compresores y ventiladores.

### 2.7 Abiertos y no aceptados

| Documento | Qué trae | Por qué no entra |
|---|---|---|
| Howden, *ExVel turbo fans*, © 2014, 12 págs. <https://files.chartindustries.com/Howden_Exvel_Brochure.pdf>, SHA-256 `e81b7fa33d9b92b1fcad7b664e70467bb925f83888237dd135a31c470fdb1f0d` | Topes de toda la gama en la pág. PDF 7 (impresa 5): «Motor powers up to 6 MW», «ΔT increase up to 10°C in a single stage or 23°C in multiple stages», «Volume flow of over 160 m3/s» | Sin modelos ni tamaños: «a highly evolved, bespoke unit» (pág. PDF 6, impresa 4). Esos topes no son límites de un equipo que se pueda pedir |
| Howden, *Vapor Compressors for MVR*, © 2025, 2 págs. <https://files.chartindustries.com/MVR.pdf>, SHA-256 `6d7f6192dd0927a46ca92ced8d84a6a7c3bfb7abd41695d05d4a23f6a960266b` | Presenta eMVR, ExVel, centrífugos y de tornillo | Publicitario: solo una gráfica de rango por familia (pág. 2), sin valores impresos por modelo |
| Bosch, *Boiler and efficiency components*, 06/2020 (pág. PDF 15), 15 págs. PDF en doble página. <https://www.bosch-industrial.com/africa/media/country_pool/knowledge/catalogues/br_boilerhousecomponents.pdf>, SHA-256 `9eb23ae46cd28a94d1fa6b83ed4b9ec82b5690ccd56108bff73cf1a26f3d0771` | **Condensación:** «Stand-alone flue gas heat exchanger with flue gas condensation», acero inoxidable (pág. PDF 12, impresa 22) | Describe el equipo sin modelo, área, kW, presión ni temperatura |
| El mismo de Bosch | **Economizador común:** ECO stand-alone (pág. PDF 8, impresa 14), «used for “dry” operation for heating up feed water» | No es de condensación: esta ocurre «in an additional downstream flue gas heat exchanger module». Tampoco trae parámetros |
| El mismo de Bosch | **Purga:** EHM (pág. PDF 6, impresa 11) y EHB (pág. PDF 7, impresa 12), con tanque de expansión e intercambiador. BEM (impresa 11) solo expande y enfría: no recupera calor | Sin tamaños ni caudales. Único número: el EHM enfría a «approx. 35 °C» |

### 2.8 Cómo quedaría una entrada

El esquema admite las cinco bombas. Ejemplo **propuesto, no cargado**:

```json
{
  "marca": "TLV",
  "modelo": "PowerTrap GP10L",
  "eq_type": "Pump — positive displacement",
  "S_no_publicado": "otra_magnitud",
  "granularidad": "modelo",
  "params": {
    "P_max_bar": 10.5,
    "T_max_C": 185,
    "notas": "Bomba de condensado accionada por vapor, sin electricidad. PMO 1,05 MPaG (bar manométricos) y TMO 185 °C: SDS M2404-02 Rev. 4/2021, pág. 1. Capacidad solo en curvas (pág. 2). El bloque no modela el vapor motriz. SHA-256 del PDF: 4ebe25e6…8c57."
  },
  "fuente": "https://www.tlv.com/sites/default/files/tlv_assets/product_v2/pdf/e-gp10l-hp.pdf",
  "fecha_consulta": "2026-12-25"
}
```

Las otras cuatro cambian marca, modelo, URL y envolvente: GP14M 14 bar y
220 °C; EPT-308 y EPT-312 9 bar; PT-516 10 bar. En las tres de Armstrong
`T_max_C` se omite, porque la temperatura publicada es la de diseño del
recipiente y no la de operación.

Antes de cargarlas hay que decidir tres cosas:

1. Si se acepta una bomba de vapor bajo un `eq_type` que mide kW, o se crea
   antes un bloque propio (recomendado).
2. Un `eq_type` de termocompresor y otro de accesorio de trampa. Sin ellos, SC,
   S&K 4F y los tres monitores no caben en el esquema.
3. Campos para página, edición y hash del PDF: hoy solo caben en `notas`.
4. Cómo guardar el paquete de recuperación de purga y qué base de presión usa
   `P_max_bar` (absoluta o manométrica): hoy el catálogo no lo dice.

## 3. Pistas sin verificar — NO ENTRA

Halladas por buscador. No se abrió ningún PDF, así que no se da ningún valor
técnico y no deben citarse como fuente.

| Categoría | Fabricante y modelo | URL | Qué bloqueó la verificación |
|---|---|---|---|
| MVR y TVR | GEA, folleto de evaporación (sin modelo) | <https://www.gea.com/assets/evaporation-falling-film-forced-circulation-vapor-recompression-gea-170546.pdf> | El sitio responde 403 |
| Economizador de condensación | Cleaver-Brooks C1X y C2X | <https://cleaverbrooks.com/Product/c1x>, <https://cleaverbrooks.com/Product/c2x> | Solo se halló la página HTML; falta la URL del PDF |
| Recuperador de purga | Spirax Sarco, guía AI-P404-07 (sin modelo) | <https://content.spiraxsarco.com/-/media/spiraxsarco/international/documents/en/ai/heat_recovery-ai-p404-07-en.ashx?rev=3487fc6fff89450eb5babb1fa9d70195> | El sitio responde 403 |
| Recuperador de purga | Cleaver-Brooks CB-8490G | <https://cleaverbrooks.com/Product/blowdown-heat-recovery> | Solo página HTML |
| TVR | Schutte & Koerting, boletín 4F, URL de 2024/10 | <https://www.s-k.com/wp-content/uploads/2024/10/4F_steam_jet_compressors_brochure.pdf> | Devolvió una página de espera en HTML. Puede ser una edición posterior a D11: compararla antes de cargar |
| TVR | Schutte & Koerting, *Performance Data Supplement to Bulletin 4F* | sin URL; lo cita D11, pág. 2 | Se pide al fabricante. Es la capacidad que falta |
| TVR | Kadant, folleto de termocompresores | <https://fluidhandling.kadant.com/files/19/Jet-Devices-Steam-and-Water/57/Thermocompressor-Brochure.pdf> | La descarga devolvió HTML en vez de un PDF |
| TVR | Spirax Sarco SJT | <https://www.spiraxsarco.com/global/en-US/products/heat-transfer-solutions/thermocompressors> | Solo página HTML; el sitio responde 403 |
| Trampa inalámbrica | Emerson Rosemount 708 | <https://emerson.com/documents/automation/product-data-sheet-rosemount-708-wireless-acoustic-transmitter-en-88228.pdf> | Redirige a `www.emerson.com`, host no permitido |
| Bomba de condensado | Spirax Sarco MFP14 | <https://content.spiraxsarco.com/-/media/spiraxsarco/international/documents/en/ti/mfp14-ti-p136-02-en.ashx?rev=44f0d9fd24f74cdaaff2e7b498b21bbc> | El sitio responde 403 |

**Host que falta en la lista de la sesión:** `www.emerson.com`.

**Hosts permitidos cuyo sitio rechaza la descarga automática:**
`www.spiraxsarco.com`, `content.spiraxsarco.com` y `www.gea.com`. Ampliar la red
no los resuelve: una persona tendría que bajar el PDF con su navegador.
`www.tlv.com` rechaza la portada, pero sirve sus PDF.

## 4. Categorías sin candidato o incompletas

- **Economizadores de condensación:** ninguno. Bosch describe el equipo sin
  parámetros (§2.7). Quedan las pistas de Cleaver-Brooks.
- **Recompresión mecánica (MVR):** una serie parcial. Falta un PDF con potencia y
  caudal por modelo.
- **Recuperadores de calor de purga:** una serie completa en caudales, sin datos
  térmicos y de 2012. Aparte, se abrió la hoja del tanque de revaporizado TLV FV
  (SDS U4800-00, Rev. 9/2022): describe condensado de equipos de vapor y no
  menciona purga de caldera; no se cuenta.

## 5. Relación con el PR #202

El PR #202 hace la misma tarea en `docs/A7_CANDIDATOS_VAPOR.md`. Se leyó el
2026-12-25, sin modificarlo.

- **En los dos:** Armstrong AIM ST6700 y SteamEye, y TLV GP10L. Coinciden en los
  mismos PDF y en los valores comunes.
- **Solo aquí:** Yokogawa XS822; bombas EPT-308, EPT-312, PT-516 y GP14M;
  termocompresores TLV SC y S&K 4F; MVR Howden eMVR; recuperador Burnham HR; y
  SHA-256 de cada PDF.
- **Solo en #202:** monitores Armstrong ST5700, TLV iT5-ZB-SUN e iT5-IS-SUN;
  bombas PT-404, 406, 408, 412, 3508 y 3512, GT10L, GP14L y GP10F; y
  dimensiones de termocompresores GEA.

**Discrepancias de datos en un mismo modelo: ninguna.** Se revisaron de nuevo los
PDF de los tres modelos comunes. Hay tres diferencias que no son contradicción:

1. ST6700, 440 °C: este documento resumía mal la nota al pie; ya está citada y
   concuerda con #202.
2. SteamEye: #202 pone solo la serie 4700. Los límites de 0 a 104 bar g y 315 °C
   son del sistema (D2, pág. 3), y «any make or model» vale para 4700 y 4700R
   (pág. 5), no para la 4300.
3. GP10L: #202 da un caudal máximo y un consumo de vapor aproximados, tomados del
   folleto A2404 de TLV; la hoja D5 solo tiene curvas. Ese folleto no se abrió
   aquí.

Además, #202 dejó como pistas sin abrir los PDF de Howden, Bosch, Burnham y
S&K: §2 y §2.7 los actualizan. Conviene fusionar ambos documentos en uno antes
de cargar el catálogo; no hay que contar dos veces los tres modelos comunes.
