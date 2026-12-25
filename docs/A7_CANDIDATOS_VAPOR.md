# A7 — Candidatos para el catálogo de equipos de vapor

Fecha de consulta: 2026-12-25. Estado: **propuesta**. Nada de esto está en
`data/equipos_comerciales.json`: Karma decide qué entra.

Regla aplicada: «verificado» significa que el PDF se bajó del sitio del
fabricante, se abrió y el dato se leyó en la página indicada; las tablas de las
bombas Armstrong, GEA, Kadant, Howden, Burnham y Schutte & Koerting (salvo la del
tipo 420) y las curvas de TLV se miraron además como imagen. Lo que solo apareció en un
buscador está en la sección 2, sin valores técnicos.

## Resumen por familia

| Familia | Verificados | ¿eq_type en el repo? | Situación |
|---|---|---|---|
| Trampas con monitoreo inalámbrico | 5 monitores | No (el monitor no es una trampa) | Datos completos, pero el esquema no tiene dónde ponerlos |
| Bombas de condensado accionadas por vapor | 10 modelos | No hay uno adecuado | Capacidad publicada en kg/h; falta tipo y campos |
| Termocompresores (TVR) | GEA: 3 tamaños metálicos y 11 de grafito; Kadant: 15; Schutte & Koerting: 38 en 5 tipos | No | Dimensiones por tamaño; solo S&K publica capacidad, y en gráfico |
| Recompresión mecánica (MVR) | Howden eMVR: 4 tamaños; Piller: 3 series y 12 tamaños en gráfico | Sí: `Compressor — centrifugal` o `Fan — centrifugal radial` | Ninguno publica kW por modelo; solo cabrían como familia |
| Economizadores de condensación | 0 | Sí, con reparo: `Heat exch. — economizer` | Bosch se abrió y no publica tamaños; Viessmann y Cleaver-Brooks, sin acceso |
| Recuperadores de purga | Burnham Flash Economizer: 10 modelos | En parte: `Flash tank — condensate` más un intercambiador | Caudales por modelo; no publica m³ ni m² |

**Ningún candidato puede cargarse hoy sin una decisión previa.** Las bombas,
los monitores y los TVR no tienen eq_type propio; los MVR y los recuperadores de
purga sí tienen uno cercano, pero el fabricante no publica la S que ese tipo pide.
Cargarlos así haría que la ficha apruebe algo que no comprobó (§3).

---

## 1. Candidatos verificados

En todas las presiones, «g» es manométrica. «Exacto» = número impreso en tabla
o texto; «gráfico» = solo hay curva y no se transcribe un valor.

### 1.1 Bombas de condensado accionadas por vapor

- **eq_type:** no existe uno adecuado. El más cercano, `Pump — positive
  displacement`, mide S en kW de eje (1–100) y el simulador le calcula consumo
  eléctrico; estas bombas no tienen eje ni electricidad y gastan vapor motriz.
- **S:** no publicado (motivo del esquema: `otra_magnitud`; publican kg/h).
- **Envolvente:** caudal, presión motriz máxima, contrapresión y temperatura.

**Armstrong, series PT-400 y PT-3500.** Capacidad máxima de la columna *Steam
Motive*, a 125 psig (8,5 bar g) de vapor motriz, 5 psig (0,34 bar g) de
elevación o contrapresión y 12 in (305 mm) de carga de llenado:

| Modelo | Conexión ent. × sal. | Capacidad máx. (vapor) | Con 60 psig (4 bar g) de contrapresión | PDF, página |
|---|---|---|---|---|
| PT-404 | 1 × 1 in | 3 600 lb/h (1 633 kg/h) | 2 400 lb/h (1 088 kg/h) | [a], p. 2 (impresa 215) |
| PT-406 | 1½ × 1½ in | 5 500 lb/h (2 495 kg/h) | 3 800 lb/h (1 724 kg/h) | [a], p. 2 |
| PT-408 | 2 × 2 in | 7 400 lb/h (3 357 kg/h) | 4 800 lb/h (2 177 kg/h) | [a], p. 2 |
| PT-412 | 3 × 2 in | 12 200 lb/h (5 534 kg/h) | 6 400 lb/h (2 903 kg/h) | [a], p. 2 |
| PT-3508 | 2 × 2 in | 9 900 lb/h (4 491 kg/h) | 5 700 lb/h (2 586 kg/h) | [b], p. 2 (impresa 217) |
| PT-3512 | 3 × 2 in | 14 400 lb/h (6 532 kg/h) | 6 900 lb/h (3 130 kg/h) | [b], p. 2 |

- Presión máxima de operación: 125 psig (9 bar g), PT-3500 en [b] p. 1 y todas
  las bombas trampa en [c] p. 1.
- Diseño PT-400: 150 psig a 650 °F (10 bar g a 343 °C), [c] p. 1; cuerpo de acero
  fabricado ASME VIII, [a] p. 2. Diseño PT-3500: 150 psig a 450 °F (10 bar g a
  232 °C), [b] p. 1; cuerpo de hierro fundido ASTM A48 clase 30, [b] p. 2.
- Las capacidades exigen las válvulas de retención de Armstrong.
- **Certeza:** exacto. **Erratas del propio PDF:** algunas celdas en kg/h, entre ellas estas, no son
  la conversión de su celda en lb/h: [a] PT-404 a 100/60 psig (2 300 lb/h →
  impreso 1 233; serían 1 043), PT-406 a 125/25 psig (4 800 → 2 711; serían
  2 177), PT-408 a 125/40 psig (6 200 → 2 612; serían 2 812); [b] PT-3508 con
  aire a 25/5 psig (9 300 → 4 818; serían 4 218). Si se carga alguna, usar la
  columna en lb/h. Los valores de la tabla de arriba sí concuerdan entre sí.
- **Vigencia:** [a] y [b] no llevan fecha ni revisión impresas (los metadatos del
  archivo dicen 2014 y 2017). Confirmar vigencia antes de cargar.

**TLV PowerTrap.**

| Modelo | Tipo | PMO | TMO | Vapor motriz | Ciclo | PDF |
|---|---|---|---|---|---|---|
| GP10L | bomba | 1,05 MPa g (10,5 bar g) | 185 °C | 0,03–1,05 MPa g | ≈ 6,0 l | [d], p. 1 |
| GT10L | bomba con trampa | 1,05 MPa g (10,5 bar g) | 185 °C | 0,03–1,05 MPa g | ≈ 6,0 l | [e], p. 1 |
| GP14L | bomba | 1,4 MPa g (14 bar g) | 220 °C | 0,03–1,4 MPa g | ≈ 8,0 l | [f], p. 1 |
| GP10F | bomba | 150 psig (10,3 bar g) | 428 °F (220 °C) | 5–150 psig | ≈ 8 gal | [g], p. 1 |

- La contrapresión admisible es 0,05 MPa menor que la presión motriz (GP10F: 7
  psi menor); mismas páginas.
- Capacidad: las fichas la dan solo como **gráfico** ([d], [e] y [f] p. 2; [g]
  p. 3), con condensado a 90 °C y 630 mm de carga en las tres primeras. El
  folleto [h], p. 8, imprime máximos *aproximados*: GT10L 3 000 lb/h, GP10L
  3 500 lb/h, GP14L 4 500 lb/h, GP10F 18 000 lb/h.
- El folleto es de 2019 y la ficha de la GP14L de 2021. Su curva empieza en unos
  2 400–2 500 kg/h (lectura visual), más que los 4 500 lb/h ≈ 2 040 kg/h del
  folleto. **Certeza:** exacto en P y T; aproximado en caudal.
- Consumo de vapor motriz: 1,7 lb por 1 000 lb de condensado a 15 psig de
  contrapresión (GP10F: 2 lb), [h] p. 8. Es el dato que el lazo de vapor
  necesitaría; con otra contrapresión hay curva en cada ficha.

Pasar a `Q_max_m3_h` exige una densidad. TLV declara 90 °C (965 kg/m³ con
CoolProp); Armstrong no declara temperatura del condensado en estas hojas, así que ese caudal volumétrico
sería **derivado**, no publicado.

### 1.2 Trampas con monitoreo inalámbrico

Son **transmisores que se montan en la tubería, junto a la trampa**, y dicen si funciona, está
fría o deja pasar vapor. No descargan condensado: `Steam trap` (S = m³/h, 0,5–100)
no los describe, y no existe otro eq_type.

| Marca y modelo | Protocolo | T máx. medida o de proceso | Otros datos | PDF, página |
|---|---|---|---|---|
| Armstrong AIM ST6700 | ISA100 Wireless | 440 °C (824 °F) | P mín. 1 bar g (15 psig); DN15–DN300; IP66; ambiente −40 a 70 °C | [i], p. 3 |
| Armstrong AIM ST5700 | WirelessHART | 440 °C (824 °F) | P mín. 1 bar g (15 psig); DN15–DN150; IP66; ambiente −40 a 70 °C | [j], p. 3 |
| Armstrong SteamEye serie 4700 | propietario, 902–928 MHz | 315 °C (600 °F), dato del sistema SteamEye | vapor 0–104 bar g (0–1 500 psig); hasta 2 000 monitores por pasarela | [k], pp. 3 y 5 |
| TLV iT5-ZB-SUN | propio, sobre IEEE 802.15.4, 2,4 GHz | 250 °C o 400 °C según versión | medición cada 5 min a 24 h; batería 10 años a ciclo de 30 min; ≈ 200 m | [l], p. 1 |
| TLV iT5-IS-SUN | ISA100.11a, 2,4 GHz | 482 °F (250 °C) o 752 °F (400 °C) | medición cada 1 s a 1 h; batería 10 años a ciclo de 60 s | [m], p. 1 |

- **S:** no aplica. **Envolvente:** temperatura, y presión mínima en los AIM.
- **Certeza:** exacto. El 440 °C de los AIM tiene una nota: se logra sin
  reducción por ambiente solo con un kit de instalación. En TLV el software de
  diagnóstico de trampas se compra aparte.

### 1.3 Termocompresores (TVR)

**GEA Wiegand, «Steam jet compressors»**, [n], p. 23 del PDF (impresa 45). El
catálogo los llama *(Thermocompressor)* y *vapor recompressor*.

| Construcción | Tamaños (DN) | Conexión de vapor motriz | Largo total a | Peso aprox. |
|---|---|---|---|---|
| Metálica, versión I / II | 25 | DN 25 | 210 / 300 mm | 6 / 7 kg |
| Metálica, versión I / II | 50 | DN 25 | 440 / 550 mm | 18 / 21 kg |
| Metálica, versión I / II | 80 | DN 40 | 750 / 930 mm | 43 / 46 kg |
| Grafito | 32, 40, 50, 65, 80, 100, 125 | según operación | 320 a 1 270 mm | 5 a 53 kg |
| Grafito, bridas EN 1092 | 25, 50, 80, 100 | según operación | 360 a 1 320 mm | 5 a 40 kg |

- Carcasa metálica: fundición o acero inoxidable 1.4581, tobera de inoxidable.
- **eq_type:** no existe; ninguno del repo mezcla vapor motriz con vapor aspirado y
  entrega presión intermedia.
- **S:** no publicado, `configurable`: el fabricante dice que los datos de
  funcionamiento van a pedido. **Envolvente:** ninguna de las que exige el esquema;
  hoy no pasaría `tests/test_equipos_comerciales.py`.
- **Certeza:** exacto en dimensiones. La figura 5 (PDF p. 22) advierte que solo tiene
  «validez cualitativa» y la figura 6 (PDF p. 24) vale para aire aspirado:
  **no usar ninguna de las dos para dimensionar TVR.**

**Kadant Johnson, «Steam Jet Thermocompressors»**, [q], tabla de la p. 4. Bridas
ANSI 300#; aspiración y descarga del mismo diámetro.

| Tamaño (in) | Vapor motriz (in) | Alto total G (mm) | Peso aprox. (kg) |
|---|---|---|---|
| 2 / 2,5 / 3 | 1 / 1 / 1,5 | 1 285 / 1 385 / 1 895 | 64 / 68 / 109 |
| 4 / 5 / 6 / 8 | 2 / 3 / 4 / 5 | 2 174 / 2 458 / 2 741 / 3 200 | 129 / 154 / 218 / 354 |
| 10 (dos versiones) | 6 / 8 | 4 048 / 4 232 | 596 / 643 |
| 12 / 14 | 8 / 8 | 4 705 / 5 034 | 773 / 818 |
| 16 / 18 | 10 / 10 | 6 195 / 6 741 | 1 100 / 1 194 |
| 20 / 24 | 12 / 14 | 7 329 / 8 436 | 1 491 / 2 042 |

No publica caudales. Las cotas son del diseño normal; la versión de alta
eficiencia se hace a medida.

**Schutte & Koerting, «Jet Compressors»**, Bulletin 4F [r], tablas de las pp. 3 a 5:

| Tipo | Regulación y conexión | Tamaños tabulados (in, aspiración) | Página |
|---|---|---|---|
| 420 | tobera fija; motriz roscada, resto con brida 150 lb; 150 psig de diseño (10,3 bar g) en la unidad normal | 1; 1½; 2; 2½; 3; 4; 5; 6 | 3, tabla 1 |
| 425 | aguja manual, roscado | ¾; 1; 1½; 2; 2½; 3 | 4, tabla 2 |
| 427 | aguja manual, con brida | 4; 5; 6; 8; 10; 12; 14; 16; 18 | 4, tabla 3 |
| 426 | aguja automática, brida 300 lb | 3; 4; 5; 6; 8; 10; 12; 14; 16 (el texto dice hasta 24) | 5, tabla 4 |
| 439 | aguja automática, roscado | ¾; 1; 1½; 2; 2½; 3 | 5, tabla 5 |

- Las tablas dan conexiones, largo, ancho y peso de cada tamaño.
- **Capacidad:** suplemento [s], p. 3, gráfico A: caudal de descarga contra presión de
  descarga, por tamaño, para vapor saturado seco. Se basa en la velocidad de descarga:
  9 000 ft/min de 1 a 3 in, 11 000 en 4 in y 12 000 desde 5 in (45,7, 55,9 y 61,0 m/s).
- **Razón de arrastre** (lb aspiradas por lb motriz): gráficos B a P, [s] pp. 3 a 6,
  de 100 a 600 psig de vapor motriz. Sirve para contrastar un modelo de TVR.
- **Certeza:** exacto en tablas y velocidades; capacidad y arrastre solo en gráfico.
- **S y envolvente** de Kadant y S&K: como GEA, sin S publicada. Solo el tipo 420 da
  una presión de diseño impresa; las demás son clases de brida.

### 1.4 Recompresión mecánica (MVR)

**Howden (Chart) eMVR**, [t], p. 2:

| Modelo | Brida A (DN, PN 6) | Brida B (DN, PN 16) | Cota A (sin unidad impresa) | Peso (kg) |
|---|---|---|---|---|
| EMVR1 | 200 | 65 | 903 | 319 |
| EMVR3 | 250 | 100 | 933 | 336 |
| EMVR5 | 300 | 125 | 959 | 358 |
| EMVR7 | 350 | 200 | 1 028 | 392 |

- Presión máxima de operación: 5,0 bar a. Rodete de titanio, Inconel 625 o 2507;
  carcasa de 316 SS, 2507 o titanio.
- **S:** no publicada: no da kW de motor. El gráfico de caudal y ΔT (vapor saturado
  a 100 °C) es de toda la familia y no separa modelos.
- **Envolvente:** `P_max_bar`; el folleto la da **absoluta** y habría que
  convertirla si el catálogo usa manométrica. Granularidad `familia`.

**Piller**, series a pedido:

| Serie | Caudal de vapor | ΔT de saturación por etapa | Presión | Documento |
|---|---|---|---|---|
| VapoFan | 200 a 9 000 kg/h | 11 K | no indicada aquí | [u] p. 1 |
| VapoFlex | hasta 250 000 kg/h | 11 K | sistema hasta 8 bar g; motor hasta 6 MW | [u] p. 1 y [v] p. 1 |
| VapoMaxX | no indicado aquí | cerca de 20 K | hasta 20 bar g | [u] p. 1 |

- El folleto [w], p. 3, tiene 12 tamaños (28790, 32790, 36790, 40770, 40790, 45770,
  45790, 50770, 50790, 56770, 56790 y 63790) con su campo de caudal y ΔT a 60 y
  100 °C, **solo en gráfico**. No se transcriben valores.
- **Los folletos no coinciden:** la hoja 0099014901 (2024-01), p. 1, da a VapoFan un
  máximo de 5 000 kg/h, no 9 000; y [w] p. 4 da motor hasta 5 MW, no 6. Antes de
  cargar algo hay que preguntar a Piller qué valor rige.
- **S:** `configurable`; granularidad `familia`. El motor de 6 MW queda fuera del rango
  de `Compressor — centrifugal` (450 a 3 000 kW).
- El proyecto de ejemplo de [v] p. 2 comprime **vapor de etanol**, no de agua: no sirve
  para contrastar `steam_expander.steam_compressor`.

### 1.5 Recuperador de purga

**Burnham Commercial, Flash Economizer**, [x], p. 2. Tanque separador de flash con
**serpentín** interior de inoxidable o cobre, no de placas.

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

- Conversión propia, con galón de EE. UU. El folleto no dice a qué temperatura mide.
- Presión máxima admisible: 150 psig (10,3 bar g), ASME VIII Div. 1.
- **eq_type:** `Flash tank — condensate` cubre el tanque, no el serpentín.
- **S:** no publicada (`otra_magnitud`): ni m³ del tanque ni m² del serpentín.
- **Envolvente:** `Q_max_m3_h` y `P_max_bar`. Son dos caudales, purga y reposición,
  y el esquema admite uno; la ficha tampoco lo comprobaría en este tipo.
- **Certeza:** exacto. El folleto es de 2012: confirmar que siga vigente.

### 1.6 Documentos abiertos que no dan un candidato

- **GEA meVap® (MVR)**, evaporación [o] y destilación [p]: describen la
  tecnología, no una serie. Traen un ejemplo de planta en cada uno ([o] p. 5:
  5 t/h, 65 → 73 °C, 210 kW, COP 17,3; [p] p. 5: 10 t/h, 80 → 104 °C, 600 kW,
  COP 10,2). Sirven para contrastar `steam_expander.steam_compressor`, no para el catálogo.
- **GEA «Ejectors and Vacuum Systems»**, código FTC0003-EN1023,
  <https://www.gea.com/assets/309448/>, p. 1: solo rangos de toda la familia.

- **Howden MVR**, <https://files.chartindustries.com/MVR.pdf> (2025, 2 pp.): describe
  aplicaciones, sin datos por modelo ni por serie.
- **Bosch, componentes de caldera**, edición 09/2026 (15 pp.),
  <https://www.bosch-industrial.com/ocsmedia/optimized/full/o348968v272_BR_Components-Controls_en.pdf>,
  y una anterior: describen los módulos EHB, EHM y el economizador con
  condensación, pero solo tabulan calderas (p. 2 del PDF).
- **Kadant, manual de operación y mantenimiento** (2024, 8 pp.): sin capacidades.

### 1.7 Documentos

| Ref. | Título | Código / revisión | URL |
|---|---|---|---|
| a | PT-400 Series Vertical Steel Pump Trap | sin código impreso; pp. 214–215 del catálogo | <https://www.armstronginternational.com/wp-content/uploads/Data_SeriesPT400_PumpTrap_EN.pdf> |
| b | PT-3500 Series Low Profile Pump Trap | sin código impreso; pp. 216–217 del catálogo | <https://www.armstronginternational.com/wp-content/uploads/Data_SeriesPT3500_PumpTrap_EN.pdf> |
| c | Instalación y mantenimiento de bombas trampa | IB-100-G, 9/09 | <https://www.armstronginternational.com/wp-content/uploads/IOM_PumpingTrap_100_EN_20090901.pdf> |
| d | GP10L, Compact Mechanical Pump | SDS M2404-02, Rev. 4/2021 | <https://www.tlv.com/sites/default/files/tlv_assets/product_v2/pdf/e-gp10l-hp.pdf> |
| e | GT10L, Compact Mechanical Pump with Steam Trap | SDS M2404-06, Rev. 12/2022 | <https://www.tlv.com/sites/default/files/tlv_assets/product_v2/pdf/e-gt10l-hp.pdf> |
| f | GP14L, Compact Mechanical Pump | SDS M2404-13, Rev. 4/2021 | <https://www.tlv.com/sites/default/files/tlv_assets/product_v2/pdf/e-gp14l-hp.pdf> |
| g | GP10F, Steel Secondary Pressure Drainers | SDS A2404-08, Rev. 2/2026 | <https://www.tlv.com/sites/default/files/tlv_assets/product_v2/pdf/a-gp10f-hp.pdf> |
| h | Mechanical Pump & Pump/Trap, GP/GT Series | Pamphlet A2404, Rev. 6/2019 | <https://www.tlv.com/sites/default/files/tlv_assets/product_v2/pdf/a-pamphlet-09-hp.pdf> |
| i | Steam Trap Monitoring, AIM ST6700 & ISA100 Wireless | 304-C-EN, 04/24 | <https://www.armstronginternational.com/wp-content/uploads/Broch_AIM_ST6700_ISA100_304C_EN_20250320.pdf> |
| j | Steam Trap Monitoring, AIM & WirelessHART | 303-EN, 04/25/2022 | <https://www.armstronginternational.com/china/wp-content/uploads/Broch_AIM_ST5700WirelessHart_303_EN_20220425.pdf> |
| k | SteamEye, Steam System Monitoring | 185-D-EN, 04/25 | <https://www.armstronginternational.com/wp-content/uploads/Broch_SteamEye_185D_EN_20250430.pdf> |
| l | Monitoring Sensor iT5-ZB-SUN | SDS M0600-00, Rev. 10/2023 | <https://www.tlv.com/sites/default/files/tlv_assets/product_v2/pdf/e-i5zbs-hp.pdf> |
| m | Monitoring Sensor iT5-IS-SUN | SDS A0604-00, Rev. 5/2025 | <https://www.tlv.com/sites/default/files/tlv_assets/product_v2/pdf/a-i5iss-hp.pdf> |
| n | Product Catalog: Ejectors, jet pumps, mixers, heaters, compressors | BTC0011-EN 1225 | <https://www.gea.com/assets/170526/> |
| o | meVap® Evaporation (MVR) | BTC0107-EN1126 | <https://www.gea.com/assets/171000/> |
| p | meVap® Distillation (MVR) | BTC0110-EN1126 | <https://www.gea.com/en/assets/304829/> |
| q | Thermocompressors | Thermocompressor-3004 (US), 12/2018 | <https://fluidhandling.kadant.com/files/64/Thermocompressors/57/Thermocompressor-Brochurepdf?preview=1> |
| r | Jet Compressors | Bulletin 4F, sin fecha impresa | <https://www.s-k.com/wp-content/uploads/2023/07/4F_steam_jet_compressors_brochure.pdf> |
| s | Performance Data on Jet Compressors | Bulletin 4F Supp., sin fecha impresa | <https://www.s-k.com/wp-content/uploads/2023/07/4FSUPP_steam_jet_compressors_supplement_brochure.pdf> |
| t | Howden eMVR | sin código; © 2024 | <https://files.chartindustries.com/Howden_eMVR.pdf> |
| u | Piller VapoLine | 0099018101, 2024-03 | <https://www.piller.de/fileadmin/media/pdf-files/product-sheets/PILLER_VapoLine.pdf> |
| v | Piller VapoFlex | 0099016901A, 2024-05 | <https://www.piller.de/fileadmin/media/pdf-files/product-sheets/PILLER_VapoFlex_en.pdf> |
| w | Piller MVR Blowers | 0099010701C, 2024-05 | <https://www.piller.de/fileadmin/media/pdf-files/brochures/Piller-mechanical-vapor-recompression-blowers.pdf> |
| x | Blowdown Heat Recovery System, Flash Economizer | PL81465601011-12/12-1Mc, 2012 | <https://www.burnhamcommercial.com/wp-content/uploads/2019/08/09304_BlowdownHeatRecoverSystem_loresproof.pdf> |

---

## 2. Pistas por verificar

De esta sección solo se abrieron los tres documentos que lo dicen en la última columna.
Las demás URL y modelos salen de un buscador. No se escriben valores técnicos a propósito.

| Familia | Marca y modelo | URL | Dato que se buscaría |
|---|---|---|---|
| Monitoreo | Emerson Rosemount 708 | <https://emerson.com/documents/automation/product-data-sheet-rosemount-708-wireless-acoustic-transmitter-en-88228.pdf> | T de proceso, diámetro de tubería, batería |
| Monitoreo | Spirax Sarco STAPS (TI-P014-02) | <https://content.spiraxsarco.com/-/media/spiraxsarco/international/documents/gb/ti/wireless_steam_trap_monitoring_system-ti-p014-02-uk.ashx?rev=7782d839f3684e63bdabe28750ca95a2> | T máx. de tubería, DN, batería |
| Bomba a vapor | Spirax Sarco MFP14 (TI-P136-02) | <https://content.spiraxsarco.com/-/media/spiraxsarco/international/documents/fr/ti/mfp14-ti-p136-02-fr.ashx?rev=9c28ba5e0b6045d493ab40eb0a2613c8> | kg/h por DN y contrapresión, consumo de vapor, P/T |
| TVR | Spirax Sarco SJT (TI-P493-02-US) | <https://content.spiraxsarco.com/-/media/spiraxsarco/international/documents/us/ti/sjt-ti-p493-02-us.ashx?rev=5942d8d80a5849dea59f726d9cad5f98> | caudal aspirado por tamaño, razón de compresión, P/T |
| MVR | Howden ExVel y compresores de vapor | <https://files.chartindustries.com/MVR.pdf> | kW, caudal y ΔT por serie (**abierto: no lo trae**, §1.6; pedirlo al fabricante) |
| Economizador | Bosch, módulo de condensación para calderas | <https://www.bosch-industrial.com/africa/media/country_pool/knowledge/catalogues/br_boilerhousecomponents.pdf> | m² o kW por tamaño, P/T (**abierto: no lo trae**, §1.6; pedirlo al fabricante) |
| Economizador | Viessmann Vitotrans 300 | <https://www.viessmann.co.uk/content/dam/public-brands/gb/products/large-boiler/2023-brochure/Commercial%20Gas%20and%20Oil%20Brochure%202023.pdf/_jcr_content/renditions/original./Commercial%20Gas%20and%20Oil%20Brochure%202023.pdf> | m² o kW por tamaño, P/T |
| Economizador | Cleaver-Brooks C2X y C2X-HE | página, el PDF está enlazado allí: <https://cleaverbrooks.com/Product/c2x-he> | m² por modelo, P/T |
| Purga | Spirax Sarco M3 / M6, placas (TI-P404-01) | <https://content.spiraxsarco.com/-/media/spiraxsarco/international/documents/en/ti/m3_m6-ti-p404-01-en.ashx?rev=d6037cf964c442c7a08a54641bf43072> | kg/h de purga por modelo, P/T |
| Purga | Spirax Sarco FV, tanque flash (TI-P404-03) | <https://content.spiraxsarco.com/-/media/spiraxsarco/international/documents/en/ti/fv-ti-p404-03-en.ashx?rev=a439d8f3db6b4350937030d19cf92414> | volumen por tamaño (S en m³), P/T |
| Purga | Spirax Sarco BDHR (TI-esd2001-US) | URL directa no encontrada; listado en <https://www.spiraxsarco.com/global/en-US/products/boiler-controls-and-systems/blowdown-vessels> | kg/h de purga por modelo |
| Purga | Cleaver-Brooks Blowdown Heat Recovery | página, el PDF está enlazado allí: <https://cleaverbrooks.com/Product/blowdown-heat-recovery> | caudales por modelo, m² |
| Purga | Bosch EHB / EHM | página: <https://www.bosch-industrial.com/global/en/ocs/commercial-industrial/expansion-heat-recovery-and-blow-down-module-ehb-669550-p/> | kg/h y presión por tamaño (**abierto: no lo trae**, §1.6; pedirlo al fabricante) |

**Spirax Sarco:** sus dos sitios ya están permitidos en el entorno, pero el propio
sitio responde 403 (página de bloqueo de Cloudflare) a la descarga automática. No es un
permiso que falte: hace falta que una persona baje esos PDF desde su navegador.

---

## 3. Lo que falta en el esquema

El catálogo exige un `eq_type` existente, y `_PARAMS_OK` solo admite caudal en
m³/h, *head*, P, T, rpm, U, eta, material y número de placas.

| Familia | S y S_unit que correspondería | Qué falta |
|---|---|---|
| Bomba a vapor | capacidad de descarga, kg/h o m³/h de condensado | eq_type propio (con puertos de vapor motriz y venteo); campos `m_max_kg_h`, `P_motriz_max_bar`, `contrapresion_max_bar`, `carga_llenado_mm`, consumo específico de vapor |
| Monitor de trampa | ninguno | un catálogo de **accesorios** ligado a `Steam trap`, con protocolo, `T_max_C`, `P_min_bar`, DN mínimo y máximo, batería |
| TVR | caudal de vapor aspirado, kg/h | eq_type propio de 3 puertos (motriz, aspiración, descarga); campos `P_motriz_bar`, razón de compresión, razón de arrastre |
| MVR | kW de eje | el tipo existe, pero parte de 450 kW y ningún fabricante revisado publica kW por modelo; faltan `m_max_kg_h` y `dT_sat_max_K` |
| Economizador de condensación | área, m² (10–10 000) | el tipo existe, pero `economizer.py` avisa del rocío ácido como problema y no modela la condensación del agua del gas; falta `Q_max_kW`, si el fabricante publica potencia y no área |
| Recuperador de purga | m³ del flash y m² del intercambiador (serpentín en Burnham, placas en otros) | una entrada para el **paquete**, que ocupa dos bloques; faltan dos caudales máximos, purga y reposición |

Dos huecos afectan a cualquier entrada nueva:

1. **La capacidad depende del punto de operación.** La PT-412 baja de 12 200 a
   6 400 lb/h cuando la contrapresión sube de 5 a 60 psig. Un solo máximo
   aprobaría casi todo. Harían falta tablas (P motriz, contrapresión, caudal).
2. **La página no tiene campo.** A7 pide PDF, página y certeza; hoy irían en
   `notas`. Convendría `fuente_pagina`, `fuente_codigo` y `certeza`.

**Riesgo a evitar.** Un monitor cargado en `Steam trap` con `otra_magnitud` y
`T_max_C` pasaría las pruebas del catálogo, y la ficha lo mostraría como trampa
apta sin haber comprobado el caudal: `datasheet._q_proceso_m3_h` solo lo
calcula para bombas, compresores y ventiladores.

## 4. Decisiones para Karma

1. ¿Se crean eq_type para la bomba a vapor y el termocompresor? Recomendación:
   empezar por la bomba, que ya tiene capacidades publicadas por modelo.
2. ¿Los monitores entran como accesorio de la trampa? Recomendación: sí, en un
   archivo aparte, y nunca como `Steam trap`.
3. ¿Se autorizan los sitios que faltan? Son `emerson.com` y `www.emerson.com`,
   `www.viessmann.co.uk` y `cleaverbrooks.com`. Los dos últimos son los que podrían
   dar el primer economizador de condensación.
