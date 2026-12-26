# A7 — Candidatos para el catálogo de equipos de vapor

Estado: **propuesta**. Nada de esto está en `data/equipos_comerciales.json`;
Karma decide qué entra. Consulta y cotejo: 2026-12-25.

Este documento une los dos de la tarea A7:
`docs/A7_CANDIDATOS_EQUIPOS_VAPOR.md` (PR #200) y la primera versión de
`docs/A7_CANDIDATOS_VAPOR.md` (PR #202). Cada ficha dice de cuál viene; la
tabla de equivalencias está en §8.

## 1. Resumen

| Tipo de equipo | Fichas | Qué cubren | Qué falta para cargarlas |
|---|---|---|---|
| Bombas de condensado accionadas por vapor | 9 | 14 modelos de Armstrong y TLV | un `eq_type` propio |
| Monitores inalámbricos de trampas | 6 | Armstrong, TLV y Yokogawa | un catálogo de accesorios: no son trampas |
| Termocompresores (TVR) | 3, dos **parciales**; GEA, **en reserva** | TLV SC, Schutte & Koerting 4F y Kadant | un `eq_type` de eyector |
| Recompresión mecánica (MVR) | 3, todas **parciales** | Howden eMVR; Piller VapoLine y sopladores MVR | potencia por modelo, que nadie publica |
| Recuperadores de purga | 1 | 10 modelos Burnham HR | una entrada de paquete con dos caudales |
| Economizadores de condensación | 0 | — | un PDF con tamaños (§3.6) |

Son 22 fichas y una en reserva (GEA, T-3, cuya fuente falta confirmar). **Ninguna conviene cargarla hoy**: antes hacen falta las
decisiones de §7. **Parcial** significa que el PDF identifica los modelos y da
algún límite o dimensión, pero no una capacidad impresa con la que elegir el
equipo.

## 2. Cómo se verificó

1. Regla de Karma: sin PDF verificado no entra. Un candidato que solo apareció
   en un buscador va a pistas (§5), sin valores técnicos.
2. El 2026-12-25 se volvió a descargar cada PDF de las fichas desde la URL del fabricante y se
   comparó su SHA-256 con el citado en #200 o con la copia de #202, que no
   publicaba hashes. **Todos coinciden, salvo los de GEA**, que no se pudieron
   volver a descargar (ficha T-3).
3. Cada cifra de cada ficha se cotejó con la página citada: el texto extraído y,
   en las tablas y gráficas de lectura dudosa, también la imagen de la página.
4. No se transcriben lecturas de curvas como datos. Si hay una lectura visual, se
   dice y no debe cargarse.
5. Los PDF no se suben al repo por derechos de autor. El SHA-256 permite
   comprobar que se trata del mismo archivo.

**Marcas.** **Tabla**: límite o dimensión impresos. **Punto**: capacidad
impresa, válida solo en las condiciones que se indican. **Aprox.**: el
fabricante lo publica como aproximado. **Gráfica**: solo hay una curva.

**Páginas.** «p.» es la página del PDF, contada desde la primera hoja; entre
paréntesis va el número impreso cuando es distinto.

**Presiones.** «bar g» es manométrica y «bar a», absoluta. En el simulador,
`trap_back_pressure_bar` es absoluta: al comparar hay que sumar la atmosférica.

**Documentos compartidos por varias fichas:**

| Id | Documento | SHA-256 |
|---|---|---|
| IOM | Armstrong, [instalación y mantenimiento de bombas trampa](https://www.armstronginternational.com/wp-content/uploads/IOM_PumpingTrap_100_EN_20090901.pdf), IB-100-G, archivo del 2009-09-01, 16 págs. | `3f809244d89b7570aeedaa00910b2da170ccda5235d593f0cd664e038b8cc976` |
| A2404 | TLV, [folleto GP/GT Series](https://www.tlv.com/sites/default/files/tlv_assets/product_v2/pdf/a-pamphlet-09-hp.pdf), Pamphlet A2404, Rev. 6/2019, 8 págs. | `39c0befcbe56816f4b0bbada5112dc240bec8c67d132c472bf97ea216588e604` |

## 3. Fichas

### 3.1 Bombas de condensado accionadas por vapor

Funcionan sin electricidad: el vapor motriz empuja el condensado.

- **Certeza para el catálogo:** `S_no_publicado: "otra_magnitud"` (publican
  masa de condensado por hora, no kW al eje) y `granularidad: "modelo"`.
- **eq_type:** no hay uno adecuado. `Pump — positive displacement` mide kW al eje
  (1 a 100) y no representa el vapor motriz ni el venteo.
- `Q_max_m3_h` se omite: pasar de masa a volumen exige una densidad, y la
  capacidad depende de la presión motriz y de la contrapresión.
- Las capacidades exigen las válvulas de retención del propio fabricante.

#### B-1. Armstrong PT-400: PT-404, PT-406, PT-408 y PT-412 — PR #202

Fuente: [PT-400 Series Vertical Steel Pump Trap](https://www.armstronginternational.com/wp-content/uploads/Data_SeriesPT400_PumpTrap_EN.pdf),
2 págs. (214 y 215 del catálogo). SHA-256 `620991ff61c255f82dc294ee1c49fbfedc4283c082e26098d3465c105fff3429`.

| Modelo | Entrada × salida | Contrapresión de 5 psig (0,34 bar g) | Contrapresión de 60 psig (4 bar g) |
|---|---|---|---|
| PT-404 | 1 × 1 in | 3 600 lb/h (1 633 kg/h) | 2 400 lb/h (1 088 kg/h) |
| PT-406 | 1½ × 1½ in | 5 500 lb/h (2 495 kg/h) | 3 800 lb/h (1 724 kg/h) |
| PT-408 | 2 × 2 in | 7 400 lb/h (3 357 kg/h) | 4 800 lb/h (2 177 kg/h) |
| PT-412 | 3 × 2 in | 12 200 lb/h (5 534 kg/h) | 6 400 lb/h (2 903 kg/h) |

- Capacidad: p. 2 (215), tabla «PT-400 Pumping Trap Capacities», columna «Steam
  Motive»; vapor motriz a 125 psig (8,5 bar g) y «12" Fill Head» (305 mm).
  **Punto.** La hoja no declara la temperatura del condensado.
- P máx. de operación: 125 psig (9 bar g). «The maximum operating pressure for
  all Armstrong model pumping traps is 125 psig (9 bar)», IOM p. 1. **Tabla.**
- Diseño: 150 psig a 650 °F (10 bar g a 343 °C). «maximum design pressure for
  PT-300/400 models is 150 psig at 650°F (10 bar @ 343°C)», IOM p. 1. **Tabla.**
- Cuerpo: «Fabricated steel 150 psi ASME Sec. VIII design», p. 2.
- **Erratas del PDF:** cuatro celdas en kg/h no son la conversión de su celda en
  lb/h (§4.3). Si se carga la tabla, usar la columna en lb/h.
- **Vigencia:** sin fecha impresa; metadatos de 2013-11 y 2014-03. Confirmarla.

#### B-2. Armstrong PT-3500: PT-3508 y PT-3512 — PR #202

Fuente: [PT-3500 Series Low Profile Pump Trap](https://www.armstronginternational.com/wp-content/uploads/Data_SeriesPT3500_PumpTrap_EN.pdf),
2 págs. (216 y 217 del catálogo). SHA-256 `69dfb2ad0668da97f6c262d2d23e5f6ff1cdf67a4d23aea73e7c9b122332361d`.

| Modelo | Entrada × salida | Contrapresión de 5 psig (0,34 bar g) | Contrapresión de 60 psig (4 bar g) |
|---|---|---|---|
| PT-3508 | 2 × 2 in | 9 900 lb/h (4 491 kg/h) | 5 700 lb/h (2 586 kg/h) |
| PT-3512 | 3 × 2 in | 14 400 lb/h (6 532 kg/h) | 6 900 lb/h (3 130 kg/h) |

- Capacidad: p. 2 (217), columna «Steam»; vapor motriz a 125 psig (8,5 bar g) y
  «Filling Head 12" (305 mm)». **Punto.** Sin temperatura del condensado.
- P máx. de operación: «125 psig (9 bar)», p. 1 (216). **Tabla.**
- Diseño: «Cast iron 150 psig @ 450°F (10 bar @ 232°C)», p. 1. **Tabla.**
- Cuerpo: «Cast iron - ASTM A48 class 30», p. 2.
- **Erratas del PDF:** dos celdas en kg/h (§4.3).
- **Vigencia:** sin fecha impresa; metadatos de 2013-11 y 2017-04. Confirmarla.

#### B-3. Armstrong EPT-300: EPT-308 y EPT-312 — PR #200

Fuente: [EPT-300 Series Pumping Trap](https://www.armstronginternational.com/wp-content/uploads/Data_SeriesEPT300_PumpingTrap_EMEA_EN.pdf),
Armstrong International SA, CRE-236/237, 2 págs. SHA-256 `707909f61cee61f2e70f98f9296ba702ec581ae9ad3db821c767abda635a1d4d`.

| Parámetro | EPT-308 | EPT-312 | Cita | p. | Marca |
|---|---|---|---|---|---|
| Entrada × salida | DN 50 × DN 50 | DN 80 × DN 50 | tabla CRE-237-2 | 2 | Tabla |
| P máx. de operación | 9 bar g | 9 bar g | «Maximum Operating Pressure 9 barg.» | 1 | Tabla |
| Diseño del recipiente | 10 bar g a 250 °C | igual | «10 barg @ 250°C.» | 1 | Tabla |
| Descarga por ciclo | 45 L | 45 L | «Discharge per cycle 45 liters» | 1 | Tabla |
| Capacidad a 7,0 bar motriz y 1,0 bar de contrapresión | 4 945 kg/h | 6 485 kg/h | «4 945» y «6 485», tabla CRE-237-3 | 2 | Punto |
| Capacidad a 8,5 bar motriz y 4,0 bar de contrapresión | 2 995 kg/h | 3 360 kg/h | «2 995» y «3 360», tabla CRE-237-3 | 2 | Punto |

- Condiciones: vapor motriz, carga de llenado de 300 mm y «minimum 93°C
  condensate» (p. 2).
- El encabezado anuncia «up to 9 040 kg/h», pero la tabla llega a 7 530 kg/h con
  vapor. El valor mayor equivale a aplicar el factor 1,20 de una carga de 900 mm:
  7 530 × 1,20 = 9 036. Es una inferencia nuestra; el PDF no lo explica.
- **Vigencia:** sin fecha impresa; metadatos de 2020-04 y 2021-01.

#### B-4. Armstrong PT-516 — PR #200

Fuente: [PT-516 High Capacity Pump Trap](https://www.armstronginternational.com/wp-content/uploads/Data_SeriesPT516_PumpTrap_EN.pdf),
3 págs. (222 a 224 del catálogo). SHA-256 `1bd283c78fbc56b12b944270607e21a64125ebf6a9f54c869155cac2858a5cbd`.

| Parámetro | Valor | Cita | p. | Marca |
|---|---|---|---|---|
| Conexiones | 4 × 4 in | «4 150# ANSI Flg.» | 1 | Tabla |
| P máx. de operación | 150 psig (10 bar g) | «on standard unit: 150 psig (10 bar).» | 1 | Tabla |
| Diseño | 150 psig a 500 °F (10 bar g a 277 °C) | «150 psig @ 500°F (10 bar @ 277°C)» | 1 | Tabla |
| Capacidad a 100 psig (7 bar g) motriz y 15 psig (1 bar g) de contrapresión | 55 675 lb/h (25 254 kg/h) | «55,675 / 25,254» | 2 | Punto |
| Capacidad a 150 psig (10,34 bar g) motriz y 80 psig (5,5 bar g) de contrapresión | 24 570 lb/h (11 145 kg/h) | «24,570 / 11,145» | 2 | Punto |

- Condiciones: vapor motriz, «24" Fill Head» y «minimum 200°F condensate» (p. 2).
- El IOM dice 125 psig para todas sus bombas trampa, pero es de 2009 y no nombra
  esta serie. Rige la hoja del modelo.
- **Erratas del PDF:** dos celdas en kg/h (§4.3), ninguna de las citadas.
- **Vigencia:** sin fecha impresa; metadatos de 2013-11 y 2014-03. Confirmarla.

#### B-5 a B-8. TLV PowerTrap GP10L, GT10L, GP14L y GP14M

| Ficha | Modelo y tipo | Fuente (4 págs. cada una) | SHA-256 | PR |
|---|---|---|---|---|
| B-5 | GP10L, bomba | [SDS M2404-02, Rev. 4/2021](https://www.tlv.com/sites/default/files/tlv_assets/product_v2/pdf/e-gp10l-hp.pdf) | `4ebe25e62762f1ac93293fccc0b08ab1b7f706e29a649bf816ebce9f3ad28c57` | ambos |
| B-6 | GT10L, bomba con trampa | [SDS M2404-06, Rev. 12/2022](https://www.tlv.com/sites/default/files/tlv_assets/product_v2/pdf/e-gt10l-hp.pdf) | `e57edb58caf77d2842870655a476785711c41f8fd1af7fac45aedef87fa8d1f8` | #202 |
| B-7 | GP14L, bomba | [SDS M2404-13, Rev. 4/2021](https://www.tlv.com/sites/default/files/tlv_assets/product_v2/pdf/e-gp14l-hp.pdf) | `f24bae6cab8ef3dd1fc8a4a988a41a7da7be4522197d483618b2165a92b09b29` | #202 |
| B-8 | GP14M, bomba | [SDS M2404-14, Rev. 4/2021](https://www.tlv.com/sites/default/files/tlv_assets/product_v2/pdf/e-gp14m-hp.pdf) | `4876d1e7984c8d3ce12d1a7e87ac599ef5ea584fe8cd952ad07ee637de6339d1` | #200 |

Los límites se leen en la p. 1 de cada hoja, tabla «Specifications», y llevan la
marca **Tabla**. El caudal es del folleto A2404, p. 8.

| Parámetro | B-5 GP10L | B-6 GT10L | B-7 GP14L | B-8 GP14M | Cita |
|---|---|---|---|---|---|
| Entrada × salida (mm) | 25 × 25 o 40 × 25 | 25 × 25 o 40 × 25 | 40 × 25 | 40 × 40 | «Pumped Medium: Inlet × Outlet» |
| P máx. de operación | 1,05 MPa g (10,5 bar g) | 1,05 MPa g (10,5 bar g) | 1,4 MPa g (14 bar g) | 1,4 MPa g (14 bar g) | «Maximum Operating Pressure (MPaG) PMO» |
| T máx. de operación | 185 °C | 185 °C | 220 °C | 220 °C | «Maximum Operating Temperature (°C) TMO» |
| P del vapor motriz | 0,03 a 1,05 MPa g | 0,03 a 1,05 MPa g | 0,03 a 1,4 MPa g | 0,03 a 1,4 MPa g | «Motive Medium Pressure Range (MPaG)» |
| Descarga por ciclo, aprox. | 6,0 L | 6,0 L | 8,0 L | 12,5 L | «Volume of Each Discharge Cycle (l)» |
| Descarga máx. de bombeo (**Aprox.**) | 3 500 lb/h (1 588 kg/h) | 3 000 lb/h (1 361 kg/h) | 4 500 lb/h (2 041 kg/h) | 7 000 lb/h (3 175 kg/h) | «Approx. Max. Pump Discharge Capacity (lb/h)» |

- Contrapresión máxima: «0.05 MPa less than motive medium pressure used» (p. 1).
- Capacidad en la hoja: solo **Gráfica** (p. 2), con vapor saturado, condensado a
  90 °C y 630 mm de carga de llenado.
- El folleto es de 2019 y no declara en qué punto vale su máximo. En la GP14L y la
  GP14M la curva de la hoja empieza más arriba (lectura visual: unos 2 450 y
  4 100 kg/h). No usar el folleto como `Q_max`.
- Consumo de vapor motriz: 1,7 lb por 1 000 lb de condensado a 15 psig de
  contrapresión, A2404 p. 8, «1.7 lb steam» (**Punto**). Con otra contrapresión
  hay curva en la p. 3 de cada hoja.
- **Carga mínima de llenado: no usarla sin consultar a TLV.** Las cuatro hojas
  ponen «min. 300 mm» en la p. 1. En la p. 2 la GP10L da 450 o 400 mm según la
  conexión y la GT10L, 450 o 300 mm; en la GP14M el eje de la curva de corrección
  empieza en 350 mm. El folleto da un mínimo de 14 in (356 mm) para la GP14M.
- Sin electricidad: «No electric power or additional level controls required» (p. 1).

#### B-9. TLV PowerTrap GP10F — PR #202, ampliada aquí

Fuente: [Steel Secondary Pressure Drainers, GP10F](https://www.tlv.com/sites/default/files/tlv_assets/product_v2/pdf/a-gp10f-hp.pdf),
SDS A2404-08, Rev. 2/2026, 6 págs. SHA-256 `72bbacdf2fe29d18412644a7b335f5edae8ab3dd42d14a0386e61efd82d370f3`.

| Parámetro | Valor | Cita | p. | Marca |
|---|---|---|---|---|
| Entrada × salida | 3 × 2 in | «Pumped Medium: Inlet × Outlet 3 × 2» | 1 | Tabla |
| P máx. de operación | 150 psig (10,3 bar g) | «Maximum Operating Pressure (psig) PMO 150» | 1 | Tabla |
| T máx. de operación | 428 °F (220 °C) | «Maximum Operating Temperature (°F) TMO 428» | 1 | Tabla |
| P del medio motriz | 5 a 150 psi | «Motive Medium Pressure Range (psi) 5 – 150» | 1 | Tabla |
| Contrapresión máx. | 7 psi menos que la motriz | «7 psi less than motive medium pressure used» | 1 | Tabla |
| Descarga por ciclo | unos 8 gal (30 L) | «Approximately 8» | 1 | Tabla |
| Capacidad a 150 psig motriz y 15 psig de contrapresión | 17 020 lb/h (7 720 kg/h) | «17020» | 3 | Punto |
| Capacidad a 150 psig motriz y 60 psig de contrapresión | 10 010 lb/h (4 540 kg/h) | «10010» | 3 | Punto |
| Capacidad a 150 psig motriz y 100 psig de contrapresión | 6 640 lb/h (3 012 kg/h) | «6640» | 3 | Punto |

- Las capacidades son con vapor motriz, tubería de entrada de 3 in y carga de
  llenado de 42 in desde el piso (mínimo, 33 in). Los kg/h son conversión nuestra.
  La tabla trae también tuberías de 1, 1½ y 2 in, y presiones motrices desde
  25 psig.
- El folleto A2404 (2019) redondea a 18 000 lb/h. Rige la tabla de 2026.
- **Errata del PDF:** en la columna de 2 in con vapor, a 150/25 psig, imprime
  «1180», menos que a 40 psig (10 370). Falta un dígito; no usar esa celda.
- Consumo de vapor motriz: 2 lb por 1 000 lb a 15 psig, A2404 p. 8. **Punto.**

### 3.2 Monitores inalámbricos de trampas

Son transmisores que se montan en la tubería, junto a la trampa, y dicen si
funciona, está fría o deja pasar vapor. **No descargan condensado.**

- **S:** no aplica. **eq_type:** ninguno. `Steam trap` mide caudal (0,5 a
  100 m³/h) y no los describe.
- **No cargarlos como `Steam trap`.** Sus límites de presión y temperatura son del
  sensor y la ficha los mostraría como límites de la trampa, sin haber comprobado
  el caudal: `datasheet._q_proceso_m3_h` solo lo calcula para bombas, compresores
  y ventiladores.
- El estado «blow-through» corresponde en concepto a `trap_failed_open`. Ningún
  monitor da el orificio de la trampa: `trap_orifice_mm` sigue siendo del usuario.

#### M-1. Armstrong AIM ST6700 (ISA100 Wireless) — ambos PR

Fuente: [AIM ST6700 Series & ISA100 Wireless](https://www.armstronginternational.com/wp-content/uploads/Broch_AIM_ST6700_ISA100_304C_EN_20250320.pdf),
304-C-EN, 04/24, 4 págs. SHA-256 `644fb769dc117749bc3347a82260c2f906ed71b93a9b5bd0e6155022127d1d77`. Todo en p. 3, marca **Tabla**.

| Parámetro | Valor | Cita |
|---|---|---|
| Estados | bien, fría, fuga de vapor | «1=OK, 2=COLD, 3=BLOW-THROUGH» |
| P mín. de operación | 15 psig (1 bar g) | «Min. Operating Pressure 15psig (1barg)» |
| T máx. de proceso | 440 °C (824 °F) | «Max. Process Temperature 824°F (440°C) *» |
| Diámetro de tubería | DN15 a DN300 | «½” to 12” (DN15 to DN300)» |
| T ambiente | −40 a 70 °C | «-40°F to 158°F (-40°C to 70°C)» |
| Protección | IP66 | «Protection Rating IP66» |

La nota de los 440 °C: «See IOM, not derated on ambient temperature using
specific installation kit». Sin ese kit, el límite ambiental se reduce.

#### M-2. Armstrong AIM ST5700 (WirelessHART) — PR #202

Fuente: [AIM & WirelessHART](https://www.armstronginternational.com/china/wp-content/uploads/Broch_AIM_ST5700WirelessHart_303_EN_20220425.pdf),
303-EN, 04/25/2022, 4 págs. SHA-256 `41344950bc69e7263a9d538b0ef5c567f93b8815b7edfe7a2746daa689409068`. Todo en p. 3, marca **Tabla**.

| Parámetro | Valor | Cita |
|---|---|---|
| P mín. de operación | 15 psig (1 bar g) | «Min. Operating Pressure 15psig (1barg)» |
| T máx. de proceso | 440 °C (824 °F), con la misma nota que M-1 | «824°F (440°C) *» |
| Diámetro de tubería | DN15 a DN150 | «½” to 6” (DN15 to DN150)» |
| T ambiente | −40 a 70 °C | «-40°F to 158°F (-40°C to 70°C)» |
| Protección | IP66 | «Protection Rating IP66» |

#### M-3. Armstrong SteamEye, series 4300, 4700 y 4700R — ambos PR

Fuente: [SteamEye, Steam System Monitoring](https://www.armstronginternational.com/wp-content/uploads/Broch_SteamEye_185D_EN_20250430.pdf),
185-D-EN, 04/25, 8 págs. SHA-256 `73b79700557770e8016d347f4b2b2bc5e2d89b6565e6217ef1654dd2677c5e57`. Marca **Tabla**.

| Parámetro | Valor | Cita | p. |
|---|---|---|---|
| Presión de vapor | 0 a 104 bar g (0 a 1 500 psig) | «from 0psig (0barg) to 1,500psig (104barg)» | 3 |
| T máx. de proceso | 315 °C (600 °F) | «Maximum process temperature: 600°F (315°C)» | 3 |
| Radio | propietaria, 902 a 928 MHz | «Proprietary spread spectrum format»; «902-928 MHz» | 3 |
| Monitores por pasarela | hasta 2 000 | «Up to 2,000 wireless monitors per gateway» | 3 |
| Trampas compatibles | cualquier marca, **solo** 4700 y 4700R | «for any make or model of steam trap» | 5 |

Los límites son del sistema, no de cada serie: `granularidad: "familia"`. La
serie 4300 mide por conductividad y se usa sobre todo en baja presión (p. 5).

#### M-4. TLV iT5-ZB-SUN — PR #202

Fuente: [Monitoring Sensor iT5-ZB-SUN](https://www.tlv.com/sites/default/files/tlv_assets/product_v2/pdf/e-i5zbs-hp.pdf),
SDS M0600-00, Rev. 10/2023, 2 págs. SHA-256 `a493039ae8c1e380445dc60464ce724c9e7e86628a7df7a1c5d5e7968f7ef8ce`. Todo en p. 1.

| Parámetro | Valor | Cita | Marca |
|---|---|---|---|
| T máx. medida (en superficie) | 250 °C o 400 °C, según versión | «Maximum Measurement Temperature (°C) 250 / 400» | Tabla |
| Radio | propia, sobre IEEE 802.15.4; 2,4 GHz | «TLV'S IEEE 802.15.4-BASED PROTOCOL» | Tabla |
| Ciclo de medición | 5 min a 24 h | «5 minutes to 24 hours» | Tabla |
| Batería | 10 años con ciclo de 30 min y 25 °C | «10 years for regular operation (30 min measurement cycle)» | Punto |
| Alcance | unos 200 m con vista directa | «Approx. 200 m (with a clear line of sight)» | Aprox. |

El software de diagnóstico de trampas se compra aparte (p. 1).

#### M-5. TLV iT5-IS-SUN — PR #202

Fuente: [Monitoring Sensor iT5-IS-SUN](https://www.tlv.com/sites/default/files/tlv_assets/product_v2/pdf/a-i5iss-hp.pdf),
SDS A0604-00, Rev. 5/2025, 2 págs. SHA-256 `bf5ae698cda8690bba5c7dc955ef3d170540dd4140258e6397e6e6fbc9fca533`. Todo en p. 1.

| Parámetro | Valor | Cita | Marca |
|---|---|---|---|
| T máx. medida (en superficie) | 482 °F (250 °C) o 752 °F (400 °C), según versión | «Maximum Measurement Temperature (°F) 482 / 752» | Tabla |
| Radio | ISA100.11a, 2,4 GHz | «ISA 100.11a, based on IEEE 802.15.4» | Tabla |
| Ciclo de medición | 1 s a 1 h | «1 second to 1 hour» | Tabla |
| Batería | 10 años con ciclo de 60 s y 77 °F (25 °C) | «10 years for regular operation (60 s measurement cycle)» | Punto |
| Alcance | unas 437 yd (400 m) con vista directa | «Approx. 437 yd» | Aprox. |

El software de diagnóstico de trampas se compra aparte (p. 1).

#### M-6. Yokogawa XS822 — PR #200

Fuente: [XS822 Steam Trap Monitoring Module](https://web-material3.yokogawa.com/2/36306/files/GS01W06G01-01EN_005_XS822.pdf),
GS 01W06G01-01EN, 5.ª ed., marzo de 2026, 7 págs. SHA-256 `ede5eef510db0e8e59fbeafb3abd1b8de427a9b707b8f22b6b8f3747fe4599c6`.

| Parámetro | Valor | Cita | p. | Marca |
|---|---|---|---|---|
| T máx. del vapor | 440 °C; según código, M 195 °C, H 255 °C, E 440 °C | «Maximum Steam Temperature: 440°C (824°F)*» | 1 y 4 | Tabla |
| P mín. del vapor | 100 kPa; no dice si es manométrica | «Minimum Steam Pressure: 100 kPa (14.5 psi)» | 1 | Tabla |
| Estados | bien, fría, fuga de vapor | «(Good, Cold, Blow through) every hour» | 2 | Tabla |
| Diámetro de tubería | ½ a 2 in; mayores, consultar | «Pipe Size 1/2” or 3/4”» a «Pipe Size 2”» | 4 | Tabla |
| T ambiente | −40 a 70 °C | «Operating: -40 to 70°C» | 2 | Tabla |
| Batería | 10 años con envío cada hora y 23 ± 2 °C | «Battery life is 10 years under the following conditions» | 1 | Punto |

- **No transmite solo:** «functions as a wireless steam trap monitoring device
  when paired with the “XS110A Wireless Communication Module”» (p. 1).
- El sensor mide de −40 a 200 °C (p. 1). Los 440 °C son del vapor, con
  disipadores, y no de la lectura. Va a 15 cm o menos de la entrada de la trampa
  (p. 3).

### 3.3 Termocompresores (TVR)

Son eyectores: el vapor motriz aspira vapor de baja presión y entrega la mezcla a
una presión intermedia.

- **eq_type:** no existe. `Compressor — …` mide kW al eje y no sirve. Haría falta
  un bloque de dos entradas (motriz y aspiración) y una salida, con su balance de
  masa y energía y la relación de arrastre como dato del fabricante.
- **Cuidado con la relación de arrastre: hay dos definiciones inversas.** TLV usa
  kg de motriz por kg aspirado; S&K, lb aspiradas por lb de motriz.

#### T-1. TLV serie SC, 11 modelos — PR #200

Fuentes:

- [Pamphlet M4802](https://www.tlv.com/sites/default/files/tlv_assets/product_v2/catalog/pdf/e-pamphlet-21-hp.pdf),
  Rev. 3/2025, 2 págs. SHA-256 `b63eb13281f5658db0054bea4c8b6bfe6d4f8f1ccde6206dc72cefcea2b040a5`.
- [SDS M4802-04](https://www.tlv.com/sites/default/files/tlv_assets/product_v2/pdf/e-sc110-hp.pdf),
  Rev. 2/2019, 4 págs. SHA-256 `c6b15175cbd95279d3cc35d1e73c0f5a1e376edd5cac95e125ccc59784d48837`.

Tabla de la p. 2 del folleto. Presiones y temperatura: **Tabla**; succión:
**Punto**.

| Modelo | P máx. de operación (MPa g) | P del vapor motriz (MPa g) | Succión máx. de vapor (kg/h), **solo en el punto indicado** |
|---|---|---|---|
| SC1-1, SC1-2 | 1,6 | 0,6 a 1,6 | 100 |
| SC1-3 | 2,0 | 0,6 a 2,0 | 100 |
| SC2-1 | 1,6 | 0,6 a 1,6 | 360 |
| SC2-2 | 1,0 | 0,6 a 1,0 | 360 |
| SC2-3 | 2,0 | 0,6 a 2,0 | 360 |
| SC7-1 | 1,6 | 0,6 a 1,6 | 770 |
| SC7-3 | 2,0 | 0,6 a 2,0 | 770 |
| SC14, solo eyector | 2,0 | 0,6 a 2,0 | 1 400 |
| SC21, solo eyector | 2,0 | 0,6 a 2,0 | 2 170 |
| SC31, solo eyector | 2,0 | 0,6 a 2,0 | 3 110 |

- Punto de la succión: «0.8 MPaG motive steam pressure; 0.05 MPaG suction steam
  pressure; 0.2 MPaG discharge steam pressure» (folleto, p. 2).
- T máx. de operación: 220 °C, «Max. Operating Temperature (ºC) TMO 220».
- «Entrainment Ratio = Motive Steam Quantity (kg/h) / Suction Steam Quantity
  (kg/h)» (SDS, p. 4).
- Puntos impresos de esa relación, con 0,1 MPa g de succión y 0,3 MPa g de
  descarga: 3,9 a 0,9 MPa g de motriz y 2,8 a 1,2 MPa g; el fabricante interpola
  3,5 a 1,0 MPa g. Con 300 kg/h de succión y 3,9 resultan 1 170 kg/h de motriz y
  1 470 kg/h de descarga (SDS, condiciones en p. 3 y cálculo en p. 4). El propio
  PDF avisa: «only approximations».
- Prescinde de electricidad solo «with COS pressure control valve» (SDS, p. 1).
- La PMA de la válvula CV-COS cambió de 1,6 (SDS 2019) a 2,0 MPa g (folleto
  2025). Aquí no se usa; las presiones de operación coinciden en ambos.
- **Certeza:** `S_no_publicado: "punto_de_operacion"`, `granularidad: "modelo"`.

#### T-2. Schutte & Koerting, boletín 4F, 38 tamaños en 5 tipos (parcial) — ambos PR

Fuentes:

- [Bulletin 4F, edición 2024-10-24](https://www.s-k.com/wp-content/uploads/2024/10/4F_steam_jet_compressors_brochure.pdf),
  8 págs. SHA-256 `7d4fea5b170fd1be5334e107f0cf835370b9538e9ea4c587a43411b248a83fe3`. **Es la vigente.**
- [Bulletin 4F, edición 2023-06-23](https://www.s-k.com/wp-content/uploads/2023/07/4F_steam_jet_compressors_brochure.pdf),
  8 págs., la que citaban ambos PR. SHA-256 `644eca0edc5e2857e4cdc725e01d576f0a4e6c2f7c186821d05193cb6a1f624e`. El texto y las tablas
  son iguales a los de 2024.
- [Performance Data, Bulletin 4F Supp.](https://www.s-k.com/wp-content/uploads/2023/07/4FSUPP_steam_jet_compressors_supplement_brochure.pdf),
  8 págs.; la última imprime «120712», sin decir qué es. SHA-256 `c2073917581ce276fd3a7c5c810d0f78bcbd93e372cea342cde5c8562cfdda40`.

| Tipo | Regulación y conexión | Tamaños (in) | Peso (lb) | p. |
|---|---|---|---|---|
| 420 | tobera fija; motriz roscada, resto con brida de 150 lb | 1; 1½; 2; 2½; 3; 4; 5; 6 | 14 a 450 | 3, tabla 1 |
| 425 | aguja manual, roscado | ¾; 1; 1½; 2; 2½; 3 | 4 a 40 | 4, tabla 2 |
| 427 | aguja manual, con brida | 4; 5; 6; 8; 10; 12; 14; 16; 18 | 85 a 2 600 | 4, tabla 3 |
| 426 | aguja automática, brida de 300 lb | 3; 4; 5; 6; 8; 10; 12; 14; 16 | 206 a 2 350 | 5, tabla 4 |
| 439 | aguja automática, roscado | ¾; 1; 1½; 2; 2½; 3 | 28 a 58 | 5, tabla 5 |

- El tamaño es el de la aspiración en los tipos 425, 427, 426 y 439. En el 420 no:
  la unidad de 5 in aspira por 6 in y descarga por 5 in (p. 3, columnas E y F).
- Conexión motriz: de ¾ a 3 in en el 420 y de 1½ a 10 in en el 426. **Tabla.**
- Presión: solo el 420 la publica, «standard units have 150 psig internal design
  pressure» (10,3 bar g, p. 3). Es de diseño, no de operación. En los demás hay a
  lo sumo una clase de brida.
- El texto del 426 dice «3 thru 24 inch sizes»; la tabla termina en 16.
- **Capacidad, solo Gráfica:** suplemento p. 3, gráfico A, caudal de descarga
  contra presión de descarga por tamaño, con vapor saturado seco. Se basa en la
  velocidad de descarga: 9 000 ft/min de 1 a 3 in, 11 000 en 4 in y 12 000 desde
  5 in (45,7, 55,9 y 61,0 m/s).
- **Relación de arrastre, solo Gráfica:** suplemento pp. 3 a 6, gráficos B a P, de
  100 a 600 psig de vapor motriz, en lb aspiradas por lb de motriz. Los de 600
  psig son con vapor a 600 °F. Sirven para contrastar un modelo de TVR.
- La p. 7 del boletín da una regla económica (1 lb aspirada con 6 lb de motriz).
  No es una prestación del equipo.
- **Certeza:** `S_no_publicado: "punto_de_operacion"`, `granularidad: "familia"`.

#### T-3. GEA Wiegand, «Steam jet compressors» (parcial, EN RESERVA) — PR #202

Fuente: [Product Catalog: Ejectors, jet pumps, mixers, heaters, compressors](https://www.gea.com/assets/170526/),
BTC0011-EN 1225, 31 págs. dobles. SHA-256 `92a3fde495028dca38dab85c4f6f9468bcfbcf5cf2cd534f79034c34849a54e1`.

**Estado de la fuente: en reserva, no cuenta como verificada.** Hoy el sitio responde 403 a la descarga normal, y #200
encontró lo mismo. La copia de #202 se bajó declarando un navegador
(`Mozilla/5.0`) y aquí no se repitió esa vía. Las cifras se cotejaron contra esa
copia; **que el archivo publicado sea el mismo queda sin comprobar.** Antes de
cargar algo, una persona debería bajarlo con su navegador y comparar el SHA-256.

Todo en p. 23 (45), marca **Tabla**:

| Construcción | Tamaño (DN) | Conexión de vapor motriz | Largo total a | Peso aprox. |
|---|---|---|---|---|
| Metálica, versión I / II | 25 | DN 25 | 210 / 300 mm | 6 / 7 kg |
| Metálica, versión I / II | 50 | DN 25 | 440 / 550 mm | 18 / 21 kg |
| Metálica, versión I / II | 80 | DN 40 | 750 / 930 mm | 43 / 46 kg |
| Grafito | 32, 40, 50, 65, 80, 100, 125 | según operación | 320 a 1 270 mm | 5 a 53 kg |
| Grafito, bridas EN 1092 | 25, 50, 80, 100 | según operación | 360 a 1 320 mm | 5 a 40 kg |

- Carcasa metálica: I, fundición; II, acero inoxidable 1.4581. Tobera inoxidable.
- Prestaciones: «Dimensions, connection dimensions and special performance data on
  request» (p. 23).
- **No usar sus gráficas para dimensionar.** La figura 5 (p. 22) tiene «only
  qualitative validity» y la 6 (p. 24) vale para aire aspirado.
- **Certeza:** `S_no_publicado: "configurable"`. No publica ningún límite de la
  envolvente que exige el catálogo: hoy no pasaría
  `tests/test_equipos_comerciales.py`.

#### T-4. Kadant Johnson, «Steam Jet Thermocompressors», 15 versiones (parcial) — PR #202

Fuente: [Thermocompressors](https://fluidhandling.kadant.com/files/64/Thermocompressors/57/Thermocompressor-Brochurepdf?preview=1),
Thermocompressor-3004 (US), 12/2018, 4 págs. SHA-256 `8fc658b429b90423ed3461390896a2d4d0681ad09d56d37a915e3b5aa9e09acf`. Tabla de la p. 4,
marca **Tabla**. Bridas ANSI 300#; aspiración y descarga del mismo diámetro.

| Tamaño (in) | Vapor motriz (in) | Alto total G (mm) | Peso aprox. (kg) |
|---|---|---|---|
| 2 / 2,5 / 3 | 1 / 1 / 1,5 | 1 285 / 1 385 / 1 895 | 64 / 68 / 109 |
| 4 / 5 / 6 / 8 | 2 / 3 / 4 / 5 | 2 174 / 2 458 / 2 741 / 3 200 | 129 / 154 / 218 / 354 |
| 10, dos versiones | 6 / 8 | 4 048 / 4 232 | 596 / 643 |
| 12 / 14 | 8 / 8 | 4 705 / 5 034 | 773 / 818 |
| 16 / 18 | 10 / 10 | 6 195 / 6 741 | 1 100 / 1 194 |
| 20 / 24 | 12 / 14 | 7 329 / 8 436 | 1 491 / 2 042 |

- No publica caudal, presión de operación ni temperatura. «Dimensions shown are
  for standard design»; la versión de alta eficiencia se hace a medida (p. 4).
- La mejora de «up to 25%» en el arrastre (p. 2) es publicitaria: no cargarla.
- **Certeza:** `S_no_publicado: "configurable"`, `granularidad: "familia"`.

### 3.4 Recompresión mecánica (MVR)

- **eq_type:** hay dos cercanos. `Compressor — centrifugal` mide kW al eje (450 a
  3 000) y su contraste con vapor es `steam_expander.steam_compressor`.
  `Fan — centrifugal radial` mide m³/s (1 a 100).
- Ningún fabricante revisado publica kW por modelo.

#### V-1. Howden (Chart) eMVR, 4 modelos (parcial) — ambos PR

Fuente: [eMVR, «Easy» MVR Vapor Compressors](https://files.chartindustries.com/Howden_eMVR.pdf),
© 2024, sin código, 2 págs. SHA-256 `3f84fbf517a0a11d96d89699060c4d2676abdca39f3a136a067b4aa98a0b6965`. Tabla del plano, p. 2, marca
**Tabla**:

| Modelo | Brida A, DIN 2501 PN 6 | Brida B, DIN 2501 PN 16 | Largo total A | Peso |
|---|---|---|---|---|
| EMVR1 | DN 200 | DN 65 | 903 | 319 kg |
| EMVR3 | DN 250 | DN 100 | 933 | 336 kg |
| EMVR5 | DN 300 | DN 125 | 959 | 358 kg |
| EMVR7 | DN 350 | DN 200 | 1 028 | 392 kg |

- El plano no imprime la unidad del largo; por la escala serían mm (inferencia
  nuestra). Tampoco dice qué brida es la aspiración: A es la axial y B, la radial.
- P máx. de operación de la serie: 5,0 bar **absolutos**, «Max. Op. Pressure: 5.0
  bara» (p. 2). Serían unos 4,0 bar g. **Tabla.**
- Rodete: «Cast Titanium, Inconel 625, 2507 Super Duplex». Carcasa: inoxidable
  316, 2507 o titanio (p. 2).
- ΔT contra caudal: solo **Gráfica** (p. 2), vapor saturado a 100 °C y
  101,3 kPa a. Sus líneas son de 1 a 4 etapas, no de modelos.
- «>80% Efficiencies» (p. 1) no dice de qué eficiencia ni en qué punto: no usarlo
  como `eta`.
- La p. 1 dice «Oil Free» y la p. 2, «oil lubrication» en los cojinetes. No
  declararlo libre de aceite sin consultar.
- **Certeza:** `S_no_publicado: "punto_de_operacion"`, `granularidad: "familia"`.

#### V-2. Piller VapoLine: VapoFan, VapoFlex y VapoMaxX (parcial) — PR #202

Fuentes:

- [VapoLine](https://www.piller.de/fileadmin/media/pdf-files/product-sheets/PILLER_VapoLine.pdf),
  0099018101, 2024-03, 2 págs. SHA-256 `72e3895edb1853346c43bf098b60ce9041e6d72766c5abc2a199ea7e0f0f85cb`.
- [VapoFlex](https://www.piller.de/fileadmin/media/pdf-files/product-sheets/PILLER_VapoFlex_en.pdf),
  0099016901A, 2024-05, 2 págs. SHA-256 `11346ce1d314594517ea18a0960c429549e1c99d62f32722b3eb819fab1f810e`.
- [VapoLine, edición anterior](https://www.piller.de/fileadmin/media/pdf-files/product-sheets/blowers-and-compressors-for-vapor-compression.pdf),
  0099014901, 2024-01, 2 págs. SHA-256 `da4d4e79132fc9874d5d0d944071d59b31dbd5760f356c7caed8cbfa952946b3`.

| Serie | Caudal de vapor | ΔT de saturación por etapa | Presión | Documento |
|---|---|---|---|---|
| VapoFan | 200 a 9 000 kg/h | 11 K | no publicada | VapoLine, p. 1: «range of 200 to 9,000 kg/h» |
| VapoFlex | hasta 250 000 kg/h | 11 K | sistema hasta 8 bar g | VapoFlex, p. 1: «system pressures up to 8 bar (g)» |
| VapoMaxX | no publicado | unos 20 K | hasta 20 bar g | VapoLine, p. 1: «Pressures of up to 20 bar (g)» |

- Marca **Tabla**, pero son topes de la serie: cada equipo se hace a pedido.
- Motor del VapoFlex: «up to 6 MW» (VapoFlex, p. 1). Queda fuera del rango de
  `Compressor — centrifugal`.
- **Los folletos no coinciden:** la edición de 2024-01 (p. 1) da a VapoFan un
  máximo de 5 000 kg/h. La de 2024-03 es posterior, pero conviene preguntar a
  Piller antes de cargarlo.
- El proyecto de ejemplo del VapoFlex (p. 2) comprime **vapor de etanol**. No
  sirve para contrastar `steam_expander.steam_compressor`.
- **Certeza:** `S_no_publicado: "configurable"`, `granularidad: "familia"`.

#### V-3. Piller, sopladores MVR, 12 tamaños (parcial) — PR #202

Fuente: [MVR Blowers](https://www.piller.de/fileadmin/media/pdf-files/brochures/Piller-mechanical-vapor-recompression-blowers.pdf),
0099010701C, 2024-05, 8 págs. SHA-256 `28b390d50e6800799e431b8383e1930576263c610175f6347215b8dc755ff225`.

- Tamaños (p. 3): 28790, 32790, 36790, 40770, 40790, 45770, 45790, 50770, 50790,
  56770, 56790 y 63790. Su campo de caudal y ΔT está solo en **Gráfica**, a 60 °C y
  199 mbar, y a 100 °C y 1 014 mbar.
- Topes de toda la gama (p. 4, **Tabla**): presión de sistema de 0,05 a 5 bar, sin
  decir la base; motor «up to 5 MW»; «up to 11 K» por etapa; hasta cuatro en serie.
- No coincide con el VapoFlex (8 bar g y 6 MW). El PDF no dice qué relación hay
  entre las dos gamas: no mezclar sus límites.
- **Certeza:** `S_no_publicado: "configurable"`, `granularidad: "familia"`.

### 3.5 Recuperadores de purga

#### P-1. Burnham Commercial HR, Flash Economizer, 10 modelos — ambos PR

Fuente: [Blowdown Heat Recovery System, Flash Economizer](https://www.burnhamcommercial.com/wp-content/uploads/2019/08/09304_BlowdownHeatRecoverSystem_loresproof.pdf),
PL81465601011-12/12-1Mc, © 2012, 2 págs. SHA-256 `fa56c57b3905c7072c4d7c5393535509d7df84805554e9472f32c75f3c5cdea9`.

Es el recuperador completo: «flash separator mounted above and flanged to a
stainless steel or copper coil» (p. 1). Lleva serpentín, no placas. Tabla de la
p. 2, marca **Tabla**:

| Modelo | Purga, GPM (m³/h) | Reposición, GPM (m³/h) | ΔP del serpentín, psi (bar) |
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

- Los m³/h y los bar son conversión nuestra, con galón de EE. UU.; el folleto solo
  dice «GPM» y no da la temperatura. La ΔP es «Across water coil at maximum flow».
- P admisible del recipiente: 150 psig (10,3 bar g), «MAWP of 150 PSIG»; válvula de
  alivio a 150 y prueba a 225 psig (p. 2). No es la presión de la caldera: el
  separador expande la purga.
- **No publica** temperatura, potencia, área del serpentín, volumen del separador
  ni fracción de calor recuperado.
- Errata del PDF: la p. 1 dice «ASME Section VII» y la p. 2, «Section VIII,
  Division 1». La VIII es la de recipientes a presión.
- **eq_type:** en el simulador son dos bloques (`boiler_blowdown.recovery_chain`),
  `Flash tank — condensate` y un intercambiador. Cargado como tanque flash,
  aprobaría sin revisar el caudal.
- **Certeza:** `S_no_publicado: "otra_magnitud"`, `granularidad: "modelo"`.
- **Vigencia:** folleto de 2012. Confirmar que se siga vendiendo.

### 3.6 Economizadores de condensación: ninguno

Se buscó en Bosch, Viessmann y Cleaver-Brooks.

- **Bosch** se abrió en dos ediciones, 06/2020 y 09/2026 (§4.1). Describe un
  «Stand-alone flue gas heat exchanger with flue gas condensation», de acero
  inoxidable, pero no da modelo, área, potencia, presión ni temperatura.
- Su economizador común (ECO stand-alone) es «used for “dry” operation»: no es de
  condensación, y tampoco trae parámetros.
- **Viessmann y Cleaver-Brooks** quedaron en pistas: sus sitios no estaban
  permitidos o solo se halló la página web.

Aunque aparezca un PDF, el bloque `Heat exch. — economizer` tampoco está listo:
`economizer.py` trata la condensación como un aviso de corrosión, no como calor
latente que se recupera.

## 4. Documentos abiertos que no dan ficha

### 4.1 Lista

| Documento | Qué trae | Por qué no entra | PR |
|---|---|---|---|
| Howden, [ExVel turbo fans](https://files.chartindustries.com/Howden_Exvel_Brochure.pdf), © 2014, 12 págs. SHA-256 `e81b7fa33d9b92b1fcad7b664e70467bb925f83888237dd135a31c470fdb1f0d` | Topes de la gama, p. 7 (5): «up to 6 MW», «up to 10°C in a single stage or 23°C in multiple stages», «over 160 m3/s» | Sin modelos: «bespoke unit», p. 6 (4) | #200 |
| Howden, [Vapor Compressors for MVR](https://files.chartindustries.com/MVR.pdf), © 2025, 2 págs. SHA-256 `6d7f6192dd0927a46ca92ced8d84a6a7c3bfb7abd41695d05d4a23f6a960266b` | Una gráfica de ΔT y caudal por familia (p. 2) | Sin valores impresos por modelo | ambos |
| Bosch, [Boiler and efficiency components](https://www.bosch-industrial.com/africa/media/country_pool/knowledge/catalogues/br_boilerhousecomponents.pdf), 06/2020, 15 págs. SHA-256 `9eb23ae46cd28a94d1fa6b83ed4b9ec82b5690ccd56108bff73cf1a26f3d0771` | Condensador de gases, p. 12 (22); ECO, p. 8 (14); purga EHM, p. 6 (11), y EHB, p. 7 (12) | Sin tamaños ni caudales. Único número: el EHM enfría la purga a «approx. 35 °C» | ambos |
| Bosch, [edición 09/2026](https://www.bosch-industrial.com/ocsmedia/optimized/full/o348968v272_BR_Components-Controls_en.pdf), 15 págs. SHA-256 `f2eb3fe83b6914fb510f66f538e673c74ee3c635a3aa233a02259d845b033d88` | Los mismos módulos | Igual que la anterior | #202 |
| GEA, [meVap Evaporation](https://www.gea.com/assets/171000/), BTC0107-EN1126, 12 págs. SHA-256 `93650cf09c3fe649a98905ee744b9d01a6ce61172a068521f6abb89e8a7babea` | Ejemplo de planta, p. 5: 5 t/h, 65 → 73 °C, 210 kW, COP 17,3 | Tecnología, no una serie | #202 |
| GEA, [meVap Distillation](https://www.gea.com/en/assets/304829/), BTC0110-EN1126, 14 págs. SHA-256 `19a9b664ffc3aaf76eaf59b2389c0e1fab31fe967fa8bf863f4f1ae77d680668` | Ejemplo, p. 5: 10 t/h, 80 → 104 °C, 600 kW, COP 10,2 | Tecnología, no una serie | #202 |
| GEA, [Ejectors and Vacuum Systems](https://www.gea.com/assets/309448/), FTC0003-EN1023, 2 págs. SHA-256 `c48a92d28566d365903ba9d9e35fd230b3d52b03562cdde6a27bbfd494eb3abc` | Rangos de toda la familia (p. 1) | Sin modelos | #202 |
| Kadant, [manual de operación y mantenimiento](https://fluidhandling.kadant.com/files/64/Thermocompressors/659/Thermocompressors-Maintenance-Manual.pdf?preview=1), metadatos de 2023-12, 8 págs. SHA-256 `2543452faad96bf438b9173b2bc830f96a0afba07ddc37cfa395dc78a097419f` | Instalación y mantenimiento | Sin capacidades | #202 |
| TLV, tanque de revaporizado FV, SDS U4800-00, Rev. 9/2022 | Condensado de equipos de vapor, según #200 | No menciona purga de caldera. #200 no anotó la URL y no se pudo reabrir | #200 |

Los dos de Bosch y los tres de GEA se releyeron en la copia de #202. Los de Bosch no
se volvieron a descargar; en los de GEA el sitio responde 403 (T-3). El hash del
Bosch de 2020 coincide con el que citó #200 por su lado.

### 4.2 Material útil para contrastar el motor, no para el catálogo

- Los dos ejemplos de meVap sirven para contrastar
  `steam_expander.steam_compressor`.
- Los folletos de M-1, M-2 y M-3 traen en la p. 2 una tabla de pérdidas de vapor
  por orificio, con fuente declarada «AM0017 by UNFCCC». Es un cálculo general, no
  un dato del equipo; serviría de contraste para la fórmula de Napier de
  `steam_trap.py`.

### 4.3 Erratas de los PDF de Armstrong

Se comparó cada celda en lb/h con su par en kg/h. Estas no se corresponden:

| Serie | P motriz / contrapresión (psig) | Impreso | kg/h que corresponden |
|---|---|---|---|
| PT-404, vapor | 100 / 60 | 2 300 lb/h → 1 233 | 1 043 |
| PT-406, vapor | 125 / 25 | 4 800 lb/h → 2 711 | 2 177 |
| PT-406, vapor | 50 / 40 | 3 300 lb/h → 1 451 | 1 497 |
| PT-408, vapor | 125 / 40 | 6 200 lb/h → 2 612 | 2 812 |
| PT-3508, aire | 25 / 5 | 9 300 lb/h → 4 818 | 4 218 |
| PT-3512, aire | 15 / 5 | 10 300 lb/h → 4 627 | 4 672 |
| PT-516, vapor | 70 / 5 | 53 688 lb/h → 24 138 | 24 352 |
| PT-516, aire | 100 / 40 | 51 828 lb/h → 24 022 | 23 509 |

El PDF no dice cuál de las dos cifras es la correcta. Ninguna está en las fichas.

## 5. Pistas — NO ENTRAN

Salieron de un buscador y ningún PDF se pudo abrir. No llevan valores técnicos y
no deben citarse como fuente.

| Tipo | Fabricante y modelo | Dónde | Qué lo bloquea | PR |
|---|---|---|---|---|
| Monitor | Emerson Rosemount 708 | <https://emerson.com/documents/automation/product-data-sheet-rosemount-708-wireless-acoustic-transmitter-en-88228.pdf> | `www.emerson.com` no está permitido | ambos |
| Monitor | Spirax Sarco STAPS (TI-P014-02) | <https://content.spiraxsarco.com/-/media/spiraxsarco/international/documents/gb/ti/wireless_steam_trap_monitoring_system-ti-p014-02-uk.ashx?rev=7782d839f3684e63bdabe28750ca95a2> | 403 | #202 |
| Bomba | Spirax Sarco MFP14 (TI-P136-02) | <https://content.spiraxsarco.com/-/media/spiraxsarco/international/documents/en/ti/mfp14-ti-p136-02-en.ashx?rev=44f0d9fd24f74cdaaff2e7b498b21bbc> | 403 | ambos |
| TVR | Spirax Sarco SJT (TI-P493-02-US) | <https://content.spiraxsarco.com/-/media/spiraxsarco/international/documents/us/ti/sjt-ti-p493-02-us.ashx?rev=5942d8d80a5849dea59f726d9cad5f98> | 403 | ambos |
| MVR y TVR | GEA, folleto de evaporación, sin modelo | <https://www.gea.com/assets/evaporation-falling-film-forced-circulation-vapor-recompression-gea-170546.pdf> | 403, probado otra vez | #200 |
| Economizador | Viessmann Vitotrans 300 | <https://www.viessmann.co.uk/content/dam/public-brands/gb/products/large-boiler/2023-brochure/Commercial%20Gas%20and%20Oil%20Brochure%202023.pdf/_jcr_content/renditions/original./Commercial%20Gas%20and%20Oil%20Brochure%202023.pdf> | host no permitido | #202 |
| Economizador | Cleaver-Brooks C1X, C2X y C2X-HE | <https://cleaverbrooks.com/Product/c1x>, <https://cleaverbrooks.com/Product/c2x>, <https://cleaverbrooks.com/Product/c2x-he> | host no permitido; falta la URL del PDF | ambos |
| Purga | Cleaver-Brooks Blowdown Heat Recovery (CB-8490G) | <https://cleaverbrooks.com/Product/blowdown-heat-recovery> | igual | ambos |
| Purga | Spirax Sarco M3 / M6, placas (TI-P404-01) | <https://content.spiraxsarco.com/-/media/spiraxsarco/international/documents/en/ti/m3_m6-ti-p404-01-en.ashx?rev=d6037cf964c442c7a08a54641bf43072> | 403 | #202 |
| Purga | Spirax Sarco FV, tanque flash (TI-P404-03) | <https://content.spiraxsarco.com/-/media/spiraxsarco/international/documents/en/ti/fv-ti-p404-03-en.ashx?rev=a439d8f3db6b4350937030d19cf92414> | 403 | #202 |
| Purga | Spirax Sarco BDHR (TI-esd2001-US) | <https://www.spiraxsarco.com/global/en-US/products/boiler-controls-and-systems/blowdown-vessels> | sin URL del PDF; 403 | #202 |
| Purga | Spirax Sarco, guía AI-P404-07, sin modelo | <https://content.spiraxsarco.com/-/media/spiraxsarco/international/documents/en/ai/heat_recovery-ai-p404-07-en.ashx?rev=3487fc6fff89450eb5babb1fa9d70195> | 403 | #200 |

En Spirax Sarco y GEA ampliar los permisos de red no resuelve nada: es el sitio el
que rechaza la descarga automática. Una persona tendría que bajar el PDF con su
navegador. En esta pasada solo se reintentó el de GEA.

**Pistas ya cerradas:** el boletín S&K de 2024, su suplemento de prestaciones y el
folleto de Kadant, que #200 no pudo abrir, son ahora fuentes de T-2 y T-4. Howden
ExVel y Bosch, que #202 tenía como pistas, se abrieron y están en §4.1.

## 6. Diferencias resueltas

Se volvió a la página en cada caso.

| Tema | #200 | #202 | Qué se sostiene |
|---|---|---|---|
| S&K 4F, fecha | 2023-06-23, impresa en la última página | «sin fecha impresa» | **#200.** La p. 8 imprime «2023 06 23». Además hay una edición de 2024-10-24 con el mismo contenido |
| S&K 4F, capacidad y arrastre | no disponibles: el suplemento «se pide al fabricante» | en gráficas del suplemento | **#202.** El suplemento está publicado y se abrió |
| S&K 4F, alcance | solo tipos 420 y 426 | los cinco tipos | **#202** en alcance. **#200** acierta en que solo el 420 publica presión |
| SteamEye, series | 4300, 4700 y 4700R | solo 4700 | **#200.** Los límites son del sistema; «any make or model» vale para 4700 y 4700R |
| GP10L, caudal | solo curva | 3 500 lb/h aprox. | **Ambos.** La hoja solo trae curvas y el folleto A2404 da el aproximado |
| Motivo de S en TVR | `punto_de_operacion` | `configurable` | **Depende del fabricante:** `punto_de_operacion` en TLV y S&K, que publican capacidad; `configurable` en GEA y Kadant |
| ¿Se pueden cargar ya las bombas? | el esquema las admite | ninguna sin decisión previa | **Ambos.** Pasarían las pruebas del catálogo, pero en un tipo que mide kW. No conviene |

ST6700, eMVR y Burnham HR coinciden en todos los valores comunes.

**Errores corregidos de #200:**

1. TLV SC: decía que 3,9 era el único punto impreso de la relación de arrastre. La
   misma página da también 2,8 a 1,2 MPa g e interpola 3,5 a 1,0 MPa g.
2. Daba por inaccesibles el folleto de Kadant y el boletín S&K de 2024. Los dos se
   abren: el primero con otra URL y el segundo, hoy, con la misma.

**Errores corregidos de #202:**

1. GP10F: decía que la hoja da la capacidad solo en gráfico. La p. 3 es una
   **tabla** de 2026, ya incorporada en B-9, y su máximo con vapor es de
   17 020 lb/h, no los 18 000 del folleto de 2019.
2. S&K 420: rotulaba todos los tamaños como diámetro de aspiración. La unidad de
   5 in aspira por 6 in.
3. Piller 0099014901 y el manual de Kadant se citaban sin URL. Se añadieron, y
   ambos se descargaron de nuevo.
4. Erratas de Armstrong: listaba cuatro celdas, «entre ellas». Son seis en esas dos
   series, y otras dos en la PT-516 (§4.3).
5. No publicaba SHA-256. Se añadieron todos.

## 7. Qué falta para cargar el catálogo: decisiones de Karma

El catálogo exige un `eq_type` existente. `_PARAMS_OK` solo admite caudal en m³/h,
*head*, P, T, rpm, U, eta, material, número de placas y notas.

| Tipo | S que correspondería | Qué falta en el esquema |
|---|---|---|
| Bomba a vapor | capacidad de descarga, kg/h | `eq_type` con puertos de vapor motriz y venteo; `m_max_kg_h`, `P_motriz_max_bar`, `contrapresion_max_bar`, `carga_llenado_mm` y consumo de vapor |
| Monitor | ninguna | catálogo de **accesorios** ligado a `Steam trap`: protocolo, `T_max_C`, `P_min_bar`, DN mínimo y máximo, batería |
| TVR | vapor aspirado, kg/h | `eq_type` de tres puertos; `P_motriz_bar`, relación de compresión y relación de arrastre con su definición |
| MVR | kW al eje | el tipo existe; faltan `m_max_kg_h` y `dT_sat_max_K`, y que el fabricante dé la potencia |
| Economizador de condensación | m² | modelo con calor latente del agua del gas; `Q_max_kW` si se publica potencia y no área |
| Recuperador de purga | m³ del flash y m² del intercambiador | una entrada de **paquete** de dos bloques, con caudal de purga y de reposición |

**Decisiones:**

1. **¿Se crean `eq_type` para la bomba a vapor y el termocompresor?** Recomendado:
   empezar por la bomba, que ya tiene capacidades impresas por modelo (B-1 a B-4 y
   B-9). Alternativa: aceptarla en `Pump — positive displacement`, sabiendo que no
   modela el vapor motriz.
2. **¿Los monitores entran como accesorio de la trampa?** Recomendado: sí, en un
   archivo aparte y nunca como `Steam trap`.
3. **¿Cómo se guarda una capacidad que depende del punto?** La PT-412 baja de
   12 200 a 6 400 lb/h cuando la contrapresión sube de 5 a 60 psig: un solo máximo
   aprobaría casi todo. Recomendado: una tabla de presión motriz, contrapresión y
   caudal.
4. **¿`P_max_bar` es absoluta o manométrica?** El catálogo no lo dice, y el eMVR
   publica absoluta mientras los demás publican manométrica.
5. **¿Se agregan campos de página, código, hash y certeza?** Hoy solo caben en
   `notas`. Propuesta: `fuente_pagina`, `fuente_codigo`, `fuente_sha256` y
   `certeza`.
6. **¿Cómo se guarda el paquete de recuperación de purga?**
7. **¿Vale GEA (T-3) con la copia de #202?** Recomendado: dejarla en reserva hasta
   que una persona baje el PDF y compare el SHA-256.
8. **¿Se autorizan más sitios?** `www.emerson.com`, `www.viessmann.co.uk` y
   `cleaverbrooks.com`. Los dos últimos podrían dar el primer economizador de
   condensación.

**Ejemplo de entrada, no cargado.** Así quedaría la GP10L si Karma elige la
alternativa de la decisión 1:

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

En las bombas de Armstrong se omitiría `T_max_C`: la temperatura publicada es la de
diseño del recipiente, no la de operación.

## 8. Equivalencias

| En #200 | En #202 | Ficha nueva |
|---|---|---|
| — | PT-404, PT-406, PT-408, PT-412 | B-1 |
| — | PT-3508, PT-3512 | B-2 |
| EPT-308, EPT-312 | — | B-3 |
| PT-516 | — | B-4 |
| GP10L | GP10L | B-5 |
| — | GT10L | B-6 |
| — | GP14L | B-7 |
| GP14M | — | B-8 |
| — | GP10F | B-9 |
| AIM ST6700 | AIM ST6700 | M-1 |
| — | AIM ST5700 | M-2 |
| SteamEye 4300, 4700 y 4700R | SteamEye 4700 | M-3 |
| — | iT5-ZB-SUN | M-4 |
| — | iT5-IS-SUN | M-5 |
| XS822 | — | M-6 |
| TLV SC, 11 modelos | — | T-1 |
| S&K 4F, tipos 420 y 426 | S&K 4F, tipos 420, 425, 426, 427 y 439 | T-2 |
| — | GEA Wiegand, 3 tamaños metálicos y 11 de grafito | T-3 |
| — | Kadant, 15 versiones | T-4 |
| Howden eMVR, 4 modelos | Howden eMVR, 4 modelos | V-1 |
| — | Piller VapoFan, VapoFlex y VapoMaxX | V-2 |
| — | Piller MVR Blowers, 12 tamaños | V-3 |
| Burnham HR, 10 modelos | Burnham HR, 10 modelos | P-1 |

Repetidos en los dos documentos: GP10L, ST6700, SteamEye, S&K 4F, eMVR y
Burnham HR.
