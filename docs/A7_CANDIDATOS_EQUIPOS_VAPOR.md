# A7 — Candidatos para el catálogo de equipos de vapor

Fecha de consulta: 2026-12-25. Son **candidatos**: este documento no modifica
`data/equipos_comerciales.json` ni el código. Cargar el catálogo sigue
pendiente.

Resumen: 8 fichas aceptadas de 2 fabricantes (Armstrong y TLV), en 3 de las 6
categorías. Las otras 3 (MVR, economizador de condensación y recuperador de
purga) quedan **sin ningún candidato**, porque no se pudo abrir ningún PDF.

| Categoría | Aceptados |
|---|---|
| Trampas con monitoreo inalámbrico | 2: Armstrong AIM ST6700 y SteamEye (son monitores que se montan en la trampa, no trampas) |
| Bombas de condensado accionadas por vapor | 5: Armstrong EPT-308, EPT-312 y PT-516; TLV GP10L y GP14M |
| Termocompresores (TVR) | 1 serie: TLV SC, con 11 modelos en 6 tamaños |
| Recompresión mecánica (MVR) | 0 |
| Economizadores de condensación | 0 |
| Recuperadores de calor de purga | 0 |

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

### 2.2 Trampas con monitoreo inalámbrico

**Armstrong AIM ST6700** (D1). Transmisor acústico y de temperatura ISA100
Wireless que se sujeta a la tubería antes de la trampa.

| Parámetro | Valor | Cita | Pág. PDF / impresa | Marca |
|---|---|---|---|---|
| Estados que informa | bien, fría, fuga de vapor | «Steam Trap Condition: 1=OK, 2=COLD, 3=BLOW-THROUGH» | 3 / 3 | Tabla |
| Presión mínima de operación | 1 barg | «Min. Operating Pressure — 15psig (1barg)» | 3 / 3 | Tabla |
| T máxima de proceso | 440 °C | «Max. Process Temperature — 824°F (440°C) *»; el asterisco remite al manual y a un kit de instalación específico | 3 / 3 | Tabla |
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

- **Certeza:** `granularidad: "familia"` en SteamEye (los límites son del
  sistema, no de cada serie de monitor) y `"modelo"` en ST6700. No hay `S`.
- **Uso en el simulador:** el bloque `Steam trap`. El estado «blow-through»
  corresponde conceptualmente a `trap_failed_open`; ninguno de los dos
  monitores da el orificio de la trampa, así que `trap_orifice_mm` sigue siendo
  dato del usuario.
- **No cargar hoy como `Steam trap`.** Sus límites de presión y temperatura son
  del sensor; en esa entrada pasarían por límites de la trampa. Hace falta una
  clase de accesorio.
- La página 2 de ambos folletos trae pérdidas de vapor por orificio con fuente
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

### 2.4 Termocompresores (TVR): serie TLV SC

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

### 2.5 Cómo quedaría una entrada

El esquema admite las bombas. Ejemplo **propuesto, no cargado**:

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
   ST6700 y SteamEye no caben en el esquema.
3. Campos para página, edición y hash del PDF: hoy solo caben en `notas`.

## 3. Pistas sin verificar — NO ENTRA

Halladas por buscador. No se abrió ningún PDF, así que no se da ningún valor
técnico y no deben citarse como fuente.

| Categoría | Fabricante y modelo | URL | Qué bloqueó la verificación |
|---|---|---|---|
| MVR | Howden (Chart) eMVR | <https://files.chartindustries.com/Howden_eMVR.pdf> | Host no permitido en la sesión |
| MVR | Howden (Chart) ExVel | <https://files.chartindustries.com/Howden_Exvel_Brochure.pdf> | Host no permitido |
| MVR y TVR | GEA, folleto de evaporación (sin modelo) | <https://www.gea.com/assets/evaporation-falling-film-forced-circulation-vapor-recompression-gea-170546.pdf> | El sitio responde 403 |
| Economizador de condensación | Bosch ECO (catálogo de componentes) | <https://www.bosch-industrial.com/africa/media/country_pool/knowledge/catalogues/br_boilerhousecomponents.pdf> | Host no permitido |
| Economizador de condensación | Cleaver-Brooks C1X y C2X | <https://cleaverbrooks.com/Product/c1x>, <https://cleaverbrooks.com/Product/c2x> | Solo se halló la página HTML; falta la URL del PDF |
| Recuperador de purga | Burnham Commercial, serie HR | <https://www.burnhamcommercial.com/wp-content/uploads/2019/08/09304_BlowdownHeatRecoverSystem_loresproof.pdf> | Host no permitido |
| Recuperador de purga | Spirax Sarco, guía AI-P404-07 (sin modelo) | <https://content.spiraxsarco.com/-/media/spiraxsarco/international/documents/en/ai/heat_recovery-ai-p404-07-en.ashx?rev=3487fc6fff89450eb5babb1fa9d70195> | El sitio responde 403 |
| Recuperador de purga | Cleaver-Brooks CB-8490G | <https://cleaverbrooks.com/Product/blowdown-heat-recovery> | Solo página HTML |
| TVR | Schutte & Koerting, boletín 4F | <https://www.s-k.com/wp-content/uploads/2023/07/4F_steam_jet_compressors_brochure.pdf> | Host no permitido |
| TVR | Kadant, folleto de termocompresores | <https://fluidhandling.kadant.com/files/19/Jet-Devices-Steam-and-Water/57/Thermocompressor-Brochure.pdf> | Host no permitido |
| TVR | Spirax Sarco SJT | <https://www.spiraxsarco.com/global/en-US/products/heat-transfer-solutions/thermocompressors> | Solo página HTML; el sitio responde 403 |
| Trampa inalámbrica | Emerson Rosemount 708 | <https://emerson.com/documents/automation/product-data-sheet-rosemount-708-wireless-acoustic-transmitter-en-88228.pdf> | Host no permitido |
| Trampa inalámbrica | Yokogawa Sushi Sensor XS822 | <https://web-material3.yokogawa.com/2/36306/files/GS01W06G01-01EN_005_XS822.pdf> | Host no permitido |
| Bomba de condensado | Spirax Sarco MFP14 | <https://content.spiraxsarco.com/-/media/spiraxsarco/international/documents/en/ti/mfp14-ti-p136-02-en.ashx?rev=44f0d9fd24f74cdaaff2e7b498b21bbc> | El sitio responde 403 |

**Hosts que faltan en la lista de la sesión:** `files.chartindustries.com`,
`www.bosch-industrial.com`, `www.burnhamcommercial.com`, `www.s-k.com`,
`fluidhandling.kadant.com`, `emerson.com` y `web-material3.yokogawa.com`.

**Hosts permitidos cuyo sitio rechaza la descarga automática:**
`www.spiraxsarco.com`, `content.spiraxsarco.com` y `www.gea.com`. Ampliar la red
no los resuelve: una persona tendría que bajar el PDF con su navegador.
`www.tlv.com` rechaza la portada, pero sirve sus PDF.

## 4. Categorías sin candidato

- **Recompresión mecánica (MVR):** ninguno.
- **Economizadores de condensación:** ninguno.
- **Recuperadores de calor de purga:** ninguno. Se abrió la hoja del tanque de
  revaporizado TLV FV (SDS U4800-00, Rev. 9/2022), pero describe condensado de
  equipos de vapor y no menciona purga de caldera; no se cuenta.

Las tres pueden avanzar si se habilitan los hosts de la sección 3 o si alguien
aporta los PDF.
