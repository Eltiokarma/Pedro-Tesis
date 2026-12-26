# Hallazgos no confirmados de las dos auditorías

La auditoría de #208 dejó 35 puntos sin confirmar y la de #206, 54. Aquí están los 89, unidos en 73 dudas. Los valores actuales se leyeron de nuevo en `main` (f47d5c8); los que salen de una cuenta sobre ellos (humedad de 19,9 %, eficiencias, 200 h de residencia) son los de los originales. Ninguna duda dejó de aplicar en `main` por los PR #194 a #198.

En la primera columna, **Resuelta** (22) quiere decir que la otra auditoría, un PR abierto o un cálculo propio la contesta, en todo o en parte: la sección siguiente a la lista dice cuánto. **Pista** (8) quiere decir que en esta unión apareció un dato útil que todavía no alcanza para confirmarla. Las otras 43 siguen como estaban.

Las filas sin ID propio en el original se citan por su orden en la tabla «No confirmados» de cada grupo.

## Lista única

### Correlaciones de costo y material

| ID | Ejemplo y equipo | Valor actual (en main) | Qué se sospecha | Qué falta para confirmarlo | Origen |
|---|---|---|---|---|---|
| NC-01 | `hda` F-101, `bypass` F-101; todo horno a presión | F_P de los hornos: 1,00 a 1 atm, 1,364 a 1,02 bar a, 1,769 a 4,013 y 2,894 a 25 bar a. `hda` F-101 cuesta 5,77 M USD (5 000 kW) y el de `cdu`, mayor (8 000 kW), 3,35 M | Signo cambiado en C2 y C3 ausente: de memoria, −0,2368 y 0,1021 en la tabla de Turton, contra +0,2368 y 0 en `equipment_costs.py` | Abrir Turton, apéndice A, tabla A.2. El original pide verificarlo primero: afecta a todo horno a presión | #206 G1-N1 |
| NC-02 **Pista** | `leche_gloria`, `pineapple`, `double_effect`, evaporadores | K = 4,6973; 0,3098; 0,1257. EV-101 de `leche_gloria`: 4,47 M USD | De memoria, tabla A.1: 4,6420; 0,3698; 0,0025, bastante más barato | Abrir la tabla A.1, con edición y página | #208 G4 no confirmado, fila 1 |
| NC-03 **Pista** | `penicillin` F-MICELIO, filtro de banda | K = 5,5670; −0,6092; 0,5413. 4,61 M USD, 89 % del ISBL | De memoria, Turton da 4,8123; 0,2858; 0,0420 | Lo mismo, tabla A.1 | #208 G4 no confirmado, fila 2 |
| NC-04 | `lazo_vapor_lacteo` E-101, E-102 y E-104, de placas | B1, B2 = 1,74 y 1,55, iguales para todos los intercambiadores | De memoria, la tabla A.4 da factores menores para placas | Lo mismo, tabla A.4 | #208 G4 no confirmado, fila 3 |
| NC-05 **Resuelta** | Acero al carbono en caliente: `hda` R-101 (627 °C) y F-101 (600 °C), con H₂ a 25 bar; `smr_eq` (25 bar) y `ethane_pfr` (2 bar), R-101 a 827 °C y F-101 a 600 °C (el original daba 827 °C y 25 bar para los cuatro); `haber_rec` F-101 (400 °C, 200 bar, H₂); `hda_full` R-101 (640 °C); `hno3` E-201 (900 °C a la entrada); `reformer_whb` H-201 (850 °C); `talara` R-SMR (850 °C); `ethylene_crk` R-101 (827 °C) y F-101 (700 °C); `sulfuric` R-101 (497 °C); `cement` R-101 y E-101 (900 °C) | Material CS y F_M = 1,0 en todos | El acero al carbono no admite esas temperaturas (en `ethylene_crk`, de memoria, aleación austenítica); el costo está subestimado | Límite de temperatura con fuente abierta y página (ASME II-D, API 530, API 941) | #206 G1-N3, #206 G2-NC-1, #206 G3 no confirmado, fila 3, #206 G5-NC-4, #208 G5-N2, #208 G6 no confirmado, fila 7 |
| NC-06 | `acetic` R-101 | CS a 185 °C y 35 bar, con ácido acético y yoduro de metilo | Circonio o aleación de níquel (Hastelloy B). Varias patentes los nombran, pero ninguna leída excluye en forma expresa el acero al carbono | Tabla de corrosión a esa temperatura (ASME II-D, NACE o fabricante) | #208 G5-N1, #206 G5-NC-4 |
| NC-07 | `chloralkali_hcl` R-201 | Titanio a 400 °C con Cl₂ y HCl | Material probablemente no apto | Guía de corrosión abierta | #206 G5-NC-4 |
| NC-08 **Resuelta** | `air_sep` E-102 y CB-101 | CS con F_M = 1, entre −183 y −198 °C | Material no apto en frío | Norma o fabricante con temperatura mínima | #206 G6-NC-04 |
| NC-09 **Pista** | `blower` FN-101 | `Fan — centrifugal radial` con relación de presión 1,148 (0,15 bar) y F_P = 1; en `Fans / blowers`, F_P vale 1 siempre bajo 1 barg. CBM 19 211 USD | Podría ser soplador, con otro costo | Límite ventilador/soplador y tabla de F_P del libro | #206 G5-NC-5 |
| NC-10 | `cooling` CT-101 | Torre de 2,03 MW con CBM de 878 957 USD | Parece alta para un equipo de paquete | Cotización o correlación con página | #206 G4-NC-05 |
| NC-11 **Pista** | `cw_loop` S-cwwarm y CT-101 | Retorno a 53,2 °C (rango 25,2 °C). CT-101 con S = 1 MW, mínimo de la correlación, para 0,33 MW | Retorno alto: las guías suelen limitarlo a 45–50 °C por incrustación, y el rango es alto para una torre comercial. Costo de la torre sobrestimado | Guía formal del límite de retorno o del relleno; costo de fabricante | #208 G6 no confirmado, fila 1, #206 G5-NC-9 |
| NC-12 | `cw_natural` CT-301 | Tiro natural para 11,9 MW | De memoria: se usa en cargas mucho mayores | Rango económico con fuente | #208 G6 no confirmado, fila 6 |
| NC-13 | `steam_turbine` TB-101 | η isentrópica 0,80 a 636 kW; 2 918 USD/kW de ISBL | Un extracto de la ficha CHP del DOE da 60–70 % y unos 2 000 USD/kW para 500 kW | Abrir la ficha (betterbuildingssolutioncenter.energy.gov, bloqueado) | #206 G6-NC-03 |
| NC-14 | `haber_rec`, `smr_eq`, `ethane_pfr`, K-101 | Compresores centrífugos de 87, 25 y 2,6 kW (0,03 kg/s) | A ese caudal lo normal sería uno alternativo | Carta de selección con fuente | #208 G2-N2 |
| NC-15 | `soap` R-101 | 30 m³ de níquel para 1 271 t/a: unas 200 h; 1,88 M USD, 89 % del ISBL | Sobredimensionado; decide si el ejemplo es viable | Tiempo de saponificación con fuente | #206 G5-NC-2 |
| NC-16 | `chloralkali_hcl` TK-104 | 200 m³ de titanio para Cl₂ gas húmedo: 4,23 M USD, 63 % del ISBL | Almacenar gas sin secar ni licuar no parece práctica normal | Práctica de almacenamiento con fuente | #206 G5-NC-6 |
| NC-17 | `water_treat` F-101 | 40 m² para 0,11 m³/h: 0,003 m/h | Carga hidráulica muy baja (el sobredimensionado ya está en #206 G6-05) | Carga típica con fuente | #206 G6-NC-06 |

### Reacción, separación y equilibrio

| ID | Ejemplo y equipo | Valor actual (en main) | Qué se sospecha | Qué falta para confirmarlo | Origen |
|---|---|---|---|---|---|
| NC-18 **Resuelta** | `methanol` R-101 | 60 % de conversión por paso, salida a 260 °C y 80 bar | Queda muy cerca del equilibrio, según una K de memoria | Fuente de K y cálculo con fugacidades | #208 G1-N6 |
| NC-19 **Resuelta** | `industrial` R-101 | 79,8 % del CO por paso a 252 °C y 80 bar | Cerca de 68 % en equilibrio de gas ideal (log₁₀K = 5139/T − 12,621, Graaf, de memoria) | Verificar la correlación y añadir fugacidades, que suben la conversión | #208 G3-25 |
| NC-20 **Resuelta** | `ethane_pfr` y `ethylene_crk`, R-101 | Selectividad a etileno de 100 %: solo C₂H₄ + H₂, sin CH₄, C₃ ni coque, y sin vapor de dilución | Selectividad cercana a 80 % con metano (de memoria); R011 dice «>80 %», que no contradice 100 %, y vapor/hidrocarburo de 0,3–0,4. El documento del grupo lo declara demostración de cinética | Rendimientos publicados de un horno de etano | #208 G2-N1, #208 G5-N6, #206 G5-NC-8 |
| NC-21 | `hda` S-3 | H₂/tolueno = 2,01 molar a la entrada del reactor | Contra la coquización lo habitual es 5 (de memoria; también un informe de estudiantes sobre Douglas). US 4436945 prefiere 4 a 6, pero la canadiense 1197830 admite 2:1 a 15:1: no es error demostrado | Abrir Douglas, *Conceptual Design of Chemical Processes*, o Turton | #208 G1-N1, #206 G1-N2 |
| NC-22 | `hda_full` S-3 | H₂/tolueno = 3,77 molar | Alrededor de 5, de memoria (Douglas). Las patentes halladas dan 4–6 y 1–10 | Abrir una fuente de diseño | #208 G3-26 |
| NC-23 **Resuelta** | `ethanol` T-101 | 17,1 kW, R = 0 | El calor real sería varias veces mayor: el pinch con UNIFAC (5,75 % en masa, líquido saturado, x_D = 0,80) da R mínimo de unos 2,8 | Cerrar D3.1 y resolver con equilibrio no ideal | #208 G1-N5 |
| NC-24 **Resuelta** | `biodiesel` R-101 | Metanol/aceite = 3,59 molar con 99 % de conversión | Lo habitual, de memoria, es 6 | Fuente de proceso abierta (el buscador citó una tesis con 6:1) | #206 G1-N4 |
| NC-25 **Resuelta** | `biodiesel` S-biodiesel | 2,20 % de metanol y 0,50 % de glicerina, sin recuperación ni lavado | Fuera de norma | EN 14214 o ASTM D6751 | #206 G1-N5 |
| NC-26 | `sugar` FL-101 | 83 % de la sacarosa cristaliza en una etapa a 60 °C | Menor si la miel no puede quedar tan agotada. El 83 % está declarado como rendimiento | Solubilidad de la sacarosa con glucosa | #208 G3-27 |
| NC-27 | `sugar` S-melaza | 48 % de sacarosa y 73 % de sólidos | Pureza alta para una melaza final | Fuente abierta (epa.gov bloqueado) | #206 G3 no confirmado, fila 10 |
| NC-28 | `quimpac` S-acid-spent | Ácido de secado agotado al 46 % | Muy diluido para secar cloro; viene de no retirar antes el agua condensada en E-301 | Fuente de operación de torres de secado | #206 G3 no confirmado, fila 4 |
| NC-29 | `gas_sweet`, regeneración (T-102) | 12,3 MW para 2,5 Mt/a de solvente | Orden de magnitud razonable | bre.com está bloqueado; solo se vio la regla de vapor por galón en un resumen | #206 G3 no confirmado, fila 5 |
| NC-30 | `cdu` T-101 | 1,013 bar, sin vapor de arrastre ni desalador | Falta parte del servicio de una unidad atmosférica | Fuente de presiones y servicios | #206 G1-N9 |
| NC-31 | `cyclone` CY-101 y CP-101 | S-cleangas lleva 100 t/a de sílice; el compresor recibe el gas con polvo antes del ciclón | Emisión alta y orden de equipos inverso | Límite de emisión y guía de ciclones de la EPA | #206 G1-N7 |
| NC-32 | `cyclone` CP-101 y CY-101 | 0,5 bar para mover el gas; caída en el ciclón, 0 | Del orden de 1 kPa: un ensayo citado por la EPA midió 896 Pa [F8.5-13] | Rango de la ficha EPA-452/F-03-005 | #208 G5-N5 |

### Energía, agua y servicios

| ID | Ejemplo y equipo | Valor actual (en main) | Qué se sospecha | Qué falta para confirmarlo | Origen |
|---|---|---|---|---|---|
| NC-33 **Pista** | `nuclear` S-exp | Título 0,80 (19,9 % de humedad) en una sola expansión, sin separador-recalentador | Demasiado húmedo; las PWR reales lo llevan entre las turbinas de alta y baja presión | Límite numérico de humedad con fuente | #208 G6 no confirmado, fila 2, #206 G6-NC-01 |
| NC-34 | `nuclear`, `rankine` | Eficiencia neta de 24,4 % y 26,1 % (turbina menos bomba, sobre calor) | Baja frente a plantas reales; puede ser correcta: ciclos simples con η = 0,75, sin regeneración | Fuente abierta comparable | #206 G6-NC-02 |
| NC-35 | `rxn_flash_col` R-101 | A 30 °C se enfría con refrigerante a 8 USD/t (26 745 USD/a antes del 0,40) | En planta suele bastar agua de torre. El repo supone agua a 30 °C y exige T > 30 °C, así que su elección es coherente | Temperatura local del agua y práctica de fermentación con fuente | #208 G2-N4, #206 G2-NC-3 |
| NC-36 | `haber_rec` R-101 | −82 kW a 427 °C a agua de torre (12 380 USD/a) | No es imposible; parece antieconómico frente a generar vapor | Criterio de diseño con fuente | #206 G2-NC-7 |
| NC-37 | `industrial` R-101 | 4,45 MW a 252 °C a agua de enfriamiento (668 572 USD/a) | Un reactor de metanol suele generar vapor | Fuente del diseño típico | #206 G3 no confirmado, fila 8 |
| NC-38 | `pasteurizer` E-101 y E-102 | Sin regeneración: 8,2 kW de calor y 8,3 kW de frío | Lo usual es precalentar con el producto caliente | Fuente con el porcentaje típico para jugo | #208 G4 no confirmado, fila 6 |
| NC-39 | `lazo_vapor_lacteo` E-102 | Leche a 72 °C con vapor que entra a 166 °C y condensado a 152 °C, en placas | Se acostumbra un circuito intermedio de agua caliente contra los depósitos | Manual de Tetra Pak (bloqueado) | #206 G4-NC-10 |
| NC-40 | `lazo_vapor_lacteo` P-101 y PSV-101 | La bomba descarga a 13,0 bar a; la PSV abre a 13,013 | La bomba podría no alimentar la caldera con la PSV abierta. `docs/A4_LAZO_LACTEO.md` declara los 13 bar como supuesto | Artículo del código ASME aplicable | #208 G4 no confirmado, fila 7 |
| NC-41 **Resuelta** | `desal` S-brine | 11,7 % de NaCl a 50 °C | Muy concentrada para MED, por incrustación de sulfato de calcio | Límite de concentración con fuente | #208 G6 no confirmado, fila 5 |
| NC-42 **Resuelta** | `desal` EV-101 a EV-103 | GOR = 0,91 (#208 G6-06) | Falta el rendimiento típico (kg de destilado por kg de vapor) de un MED de tres efectos | El documento del DOE define GOR, sin un valor aplicable | #206 G6-NC-07 |
| NC-43 | `water_treat`, alumbre y cloro | 2,0 y 0,5 t/a para 1 000 t/a: 2 000 y 500 mg/L | Excesivas: de memoria, 10–100 y 1–5 mg/L | Manual de operación abierto; epa.gov y cdc.gov bloqueados | #208 G6 no confirmado, fila 3, #206 G6-NC-05 |
| NC-44 | `water_treat` S-retrolavado | 0,022 % del caudal, con 9 % de sólidos | Una guía de estudio secundaria da 2–5 % | Fuente primaria | #208 G6 no confirmado, fila 4 |

### Emisiones y efluentes

| ID | Ejemplo y equipo | Valor actual (en main) | Qué se sospecha | Qué falta para confirmarlo | Origen |
|---|---|---|---|---|---|
| NC-45 **Pista** | `hno3` A15-stack | 695 ppmv de NO + NO₂; 4,4 kg por t de ácido, como NO₂ | Sobre los límites para plantas nuevas. La falta de tratamiento final ya está declarada | Abrir 40 CFR 60, subpartes G y Ga | #206 G3 no confirmado, fila 2 |
| NC-46 **Resuelta** | `sulfuric` S-vent | 56,2 t/a de SO₂ a `Ambient`: 38,9 kg/t de H₂SO₄ | Sobre cualquier límite; falta doble absorción o lavado, y su costo | 40 CFR 60.82 o AP-42 §8.1 | #206 G5-NC-1 |
| NC-47 | `decanter`, `centrifuge`, `ethanol`, `dist_eth_az` (8 758 t/a), `rxn_flash_col` (7 865 t/a) | `cwt` = 0. Comprobado: vale 0 en los 66 ejemplos de `main` | Efluentes con sólidos u orgánicos sin costo de tratamiento | Tarifa de tratamiento con fuente | #206 G1-N8, #206 G2-NC-6 |
| NC-48 | `gas_sweet` S-acid-gas; `talara` S-gas-agrio-a-tratamiento | 30 000 y 11 400 t/a de H₂S salen con costo 0 | Falta el costo de recuperar o tratar el azufre. La unidad omitida ya está declarada en `talara` | Costo de tratamiento con fuente | #206 G3 no confirmado, fila 7 |

### Mano de obra y consumibles

| ID | Ejemplo y equipo | Valor actual (en main) | Qué se sospecha | Qué falta para confirmarlo | Origen |
|---|---|---|---|---|---|
| NC-49 **Pista** | `pineapple`, `double_effect` | Labor de 1 325 000 y 1 300 000 USD/a. Todo evaporador cuenta como etapa de sólidos (P, al cuadrado): 52 operadores para `double_effect` | Un evaporador de jugo no maneja sólidos particulados. Explicaría la «auto-labor» de `pineapple`. Al corregir #206 G4-05, `salt_crystal` también subiría de 700 000 a 1 300 000 | Definición de P en Turton, §8.2 | #206 G4-NC-03 |
| NC-50 **Pista** | Los once del grupo 2 de #206, hasta `hydraulic` (una bomba) | Labor de 300 000 a 350 000 USD/a | Alta aun para una sola bomba | Abrir la correlación de operarios de Turton | #206 G2-NC-4 |
| NC-51 **Resuelta** | `hno3`, `opex_extras` «Catalizador Pt-Rh» | 25 t/a a 85 000 USD/t (85 USD/kg) para 3 531 t/a de HNO₃ al 100 %: 7 kg por t | La reposición real es de gramos por tonelada y el precio por kilo muy superior; los errores se compensan en parte. Hoy la fila no afecta el VPN (#206 G3-17) | Fuentes de pérdida de platino y de precio | #206 G3 no confirmado, fila 1 |
| NC-52 | `smr_eq`, `haber_rec`, catalizadores | 3 t/a a 25 000 USD/t; 5 t/a a 15 000 USD/t | Consumo y precio sin respaldo | Fuente de precio y vida útil | #206 G2-NC-5 |
| NC-53 | `acetic`, «Catalizador Rh» | 0,1 t/a a 40 000 USD/t en un ejemplo titulado Cativa | Bajo por órdenes de magnitud: rodio metálico a 4 534,76 USD/oz (febrero de 2024, [F8.5-11]) son unos 146 M USD/t. Además, Cativa se asocia a iridio | Saber si la tonelada es metal o solución (el ejemplo no lo dice); precio del metal y patente del proceso | #208 G5-N3, #206 G5-NC-7 |

### Precios

| ID | Ejemplo y equipo | Valor actual (en main) | Qué se sospecha | Qué falta para confirmarlo | Origen |
|---|---|---|---|---|---|
| NC-54 **Resuelta** | `methanol` e `industrial` S-MeOH | 1 100 USD/t | Superior al mercado: un resumen de buscador atribuye a Methanex 508 USD/t publicados en 2024 | Serie de precios abierta | #206 G1-N6, #206 G3 no confirmado, fila 9 |
| NC-55 | `ammonia` S-NH3 | 750 USD/t | Tampa se fijó en 445 USD/t en marzo de 2024 [F8.1-11], un solo mes. Bajarlo empeora un caso ya inviable | Promedio anual de una fuente de precios | #208 G1-N2 |
| NC-56 | Todos los que usan agua | 0,30 USD/t (`econ_defaults.py`) | Una tabla de Bioengineering usa 0,05 USD/t [F8.1-12], seis veces menos. Es dato del perfil, no del ejemplo | Tabla de servicios de Turton, o Ulrich y Vasudevan con datos del sitio | #208 G1-N3 |
| NC-57 | `distillation` S-1 | 600 USD/t | El NPV positivo depende de comprar la mezcla 31 % bajo el valor de los productos (875 USD/t). El documento del grupo lo llama «descuento realista», sin fuente | Precio publicado de una mezcla BTX | #208 G1-N4 |
| NC-58 | `ethane_pfr` S-C2H6 y S-product | Etano a 600 y etileno a 900 USD/t | Margen dudoso. [DOE-ALT], PDF 140, usó 0,18 USD/lb (≈ 397 USD/t) en 2007, que no sirve para 2024 | Serie de precios de 2024 | #206 G2-NC-2 |
| NC-59 | Todos: tolueno (700/705), benceno (800/810), hexano (820), NH₃ (750), etileno (900), etanol (900 USD/t); además vidrio, cal, N₂, O₂, metanol, vapor y agua | Los del modelo | Los del primer grupo son del orden que se recuerda, sin verificar; de los demás no se validó ninguno | Precios publicados con fecha | #208 G2-N3, #206 G6-NC-08 |
| NC-60 **Resuelta** | `smr_eq` S-vapor | Vapor de 25 bar comprado a 12 USD/t; el perfil vende el de 11 barg a 25 | El de más presión vale la mitad | Decidir si es un precio interno; el JSON no trae fuente | #208 G2-N5 |
| NC-61 **Resuelta** | `quimpac` S-naoh-50-producto; `hno3` A13b-HNO3-producto | 450 USD/t de solución al 50 % y al 58 % | La soda sale a unos 900 USD/t de NaOH seco: puede confundir base húmeda y seca | Precios de mercado con su base | #208 G3-28, #206 G3 no confirmado, fila 11 |
| NC-62 | `penicillin` S-pen, precio | 50 000 USD/t | No se pudo juzgar; pide revisión | Precio de mercado con fecha y fuente | #208 G4 no confirmado, fila 5, #206 G4-NC-04 |
| NC-63 | `soap` S-glycerin | 800 USD/t para una solución de 43 % de glicerina y 57 % de agua, con álcali (191 740 USD/a) | Se cobra como producto puro. Glicerina cruda al 80 %: 281 USD/t de media en 2024 [F8.5-12], fuente secundaria | Serie de precios primaria | #208 G5-N4, #206 G5-NC-3 |
| NC-64 | `ethylene_crk` S-etileno | 950 USD/t con 81 % en masa de etileno y 46 % molar de H₂ | Se cobra como producto puro | Precio del gas sin purificar | #206 G5-NC-3 |
| NC-65 | `gas_sweet` S-makeup | 2 500 USD/t de solución al 40 %: 6 250 USD/t de MDEA | Alto | Precio con fuente | #206 G3 no confirmado, fila 6 |

### Alimentos y bioproceso

| ID | Ejemplo y equipo | Valor actual (en main) | Qué se sospecha | Qué falta para confirmarlo | Origen |
|---|---|---|---|---|---|
| NC-66 **Resuelta** | `potato_chips` S-chips | 60 % de aceite y 38 % de sólidos: 316 t de aceite para 200 t de sólidos. El aceite es el 72 % de la materia prima en costo | Demasiado aceite; patentes vistas en el buscador hablan de 30 a 42 % | USDA FoodData Central o US 8,808,779 | #206 G4-NC-01 |
| NC-67 **Resuelta** | `bread` S-pan | 45,6 % de agua | Alta para pan horneado | 21 CFR 136.110 | #206 G4-NC-02 |
| NC-68 **Resuelta** | `penicillin` S-caldo-fermentado | 5 g de penicilina por kg de caldo | Título bajo frente a la industria | Fuente abierta de título | #206 G4-NC-04 |
| NC-69 **Resuelta** | `pasteurizer` V-101 | Retención no especificada en segundos (el volumen da unas 44 h) | 72 °C por 15 s es la referencia habitual, y para jugo rige el criterio de 5 log | 21 CFR 1240.61 y guía HACCP de jugos de la FDA | #206 G4-NC-06 |
| NC-70 **Resuelta** | `leche_gloria` S-manteq | 16,37 % de agua | El límite habitual es 16 % | Codex 279 | #206 G4-NC-07 |
| NC-71 **Resuelta** | `leche_gloria` S-evap | 0,12 % de grasa y 26 % de sólidos, a 1 100 USD/t | Es leche evaporada **descremada**; el precio debería corresponder | Codex 281 | #206 G4-NC-08 |
| NC-72 **Resuelta** | `pineapple` S-concentrado | 35 % de sólidos | Suele venderse cerca de 60 °Brix | Fuente comercial o Codex 247 | #206 G4-NC-09 |
| NC-73 | `beer` R-101 | Se fermenta el 95 % del azúcar | El mosto real tiene azúcares no fermentables; la atenuación sería menor | Grado real de fermentación con fuente | #208 G4 no confirmado, fila 4 |

### Fragmentos conservados

Se corren desde la raíz del repo con `QT_QPA_PLATFORM=offscreen`. Los tres dan en `main` la misma salida que en los originales.

Factor de presión de los hornos, NC-01 (#206 G1-N1):

```python
import equipment_costs as ec
for P in (1.013,1.02,4.013,10,25): print(P,'bar a: FP = %.3f' % (ec._fp_log_quadratic(P-1.01325,'Fired heaters')))
print(ec.FP_COEFFS_BY_CAT['Fired heaters'])
```

```text
1.013 bar a: FP = 1.000
1.02 bar a: FP = 1.364
4.013 bar a: FP = 1.769
10 bar a: FP = 2.294
25 bar a: FP = 2.894
((0.1347, 0.2368, 0.0), (1, 200))
```

Relación H₂/tolueno, biodiésel y ciclón: NC-21, NC-24, NC-25 y NC-31 (#206 G1-N2, N4, N5 y N7):

```python
import examples_registry as r, flowsheet_solver as f
def caso(k):
    fs=r.load_example(k); f.solve(fs)
    return {s.name:s for s in fs.streams.values()},{b.name:b for b in fs.blocks.values()},fs
M={'toluene':92.141,'hydrogen':2.016}
c=caso('hda')[0]['S-3'].composition; print('H2/tolueno molar a R-101 = %.2f' % (c['hydrogen']/M['hydrogen']/(c['toluene']/M['toluene'])))
s,_,_=caso('biodiesel'); print('metanol/aceite molar = %.2f' % (s['S-meoh'].mass_flow/32.042/(s['S-oil'].mass_flow/885.43)),'| metanol en S-biodiesel = %.2f %%, glicerina %.2f %%' % tuple(100*s['S-biodiesel'].composition[k] for k in ('methanol','glycerin')))
s,_,_=caso('cyclone'); t=s['S-cleangas']; print('silice en S-cleangas = %.1f t/a' % (t.mass_flow*t.composition['silica']))
```

```text
H2/tolueno molar a R-101 = 2.01
metanol/aceite molar = 3.59 | metanol en S-biodiesel = 2.20 %, glicerina 0.50 %
silice en S-cleangas = 100.0 t/a
```

Emisión de SO₂, tamaños, composición de productos y materiales del grupo 5 de #206: NC-46, NC-15, NC-63, NC-64, NC-05, NC-06, NC-07, NC-09 y NC-16. Los rótulos `NC-1` y `NC-3` de la salida son los del original, no los de esta lista:

```python
import json, simulate_engine as se
R=lambda k:se.simulate(json.load(open(f'data/examples/{k}.json')),run_economics=True)
s=R('sulfuric'); S={x['name']:x for x in s['streams']}; so2=S['S-vent']['mass_flow']*S['S-vent']['composition']['so2']; ac=S['S-H2SO4']['mass_flow']*S['S-H2SO4']['composition']['sulfuric_acid']
print('NC-1 SO2 %.1f t/a, %.1f kg/t'%(so2,1000*so2/ac))
for k,t in (('soap','R-101'),('chloralkali_hcl','TK-104')):
    c=R(k)['costing']; e=[e for e in c['equipment'] if e['Tag']==t][0]; print(k,t,e['Size S'],e['Unit'],e['Material'],'CBM %.0f = %.0f %% del ISBL'%(e['CBM USD (2024)'],100*e['CBM USD (2024)']/c['isbl_usd']))
g=[x for x in R('soap')['streams'] if x['name']=='S-glycerin'][0]; print('NC-3 glicerina',{a:round(b,3) for a,b in g['composition'].items()},round(g['mass_flow']*800),'USD/a')
x=[x for x in R('ethylene_crk')['streams'] if x['name']=='S-etileno'][0]['composition']; n={c:x[c]/M for c,M in (('ethane',30.069),('ethylene',28.053),('hydrogen',2.016))}; print('NC-3 etileno: %.0f %% masa, H2 %.0f %% mol'%(100*x['ethylene'],100*n['hydrogen']/sum(n.values())))
for k,t in (('ethylene_crk','R-101'),('sulfuric','R-101'),('acetic','R-101'),('chloralkali_hcl','R-201'),('blower','FN-101')):
    e=[e for e in R(k)['costing']['equipment'] if e['Tag']==t][0]; print(k,t,e['Material'],round(e['T_op [°C]']),'C FP',e['FP'])
```

```text
NC-1 SO2 56.2 t/a, 38.9 kg/t
soap R-101 30.0 m³ Ni CBM 1884042 = 89 % del ISBL
chloralkali_hcl TK-104 200.0 m³ Titanium CBM 4234415 = 63 % del ISBL
NC-3 glicerina {'sodium_hydroxide': 0.0, 'water': 0.566, 'glycerin': 0.434} 191740 USD/a
NC-3 etileno: 81 % masa, H2 46 % mol
ethylene_crk R-101 CS 827 C FP 1.000002048291312
sulfuric R-101 CS 497 C FP 1.000002048291312
acetic R-101 CS 185 C FP 1.143101245376539
chloralkali_hcl R-201 Titanium 400 C FP 1.000002048291312
blower FN-101 CS 34 C FP 1.0
```

## Dudas que la otra auditoría o un PR ya resuelven

«Extracto» quiere decir que el dato se leyó en el texto de un buscador, sin abrir el documento: vale como respaldo provisional y le falta la página.

### Resueltas del todo o en parte

| Duda | Quién la contesta | Dato que lo prueba | Qué queda |
|---|---|---|---|
| NC-05, acero al carbono en caliente | #208 G1-17, #208 G2-14 y #208 G3-16 | Sobre 427 °C (800 °F) el acero al carbono se degrada con exposición larga ([F8.1-7], [F8.3-5], extractos). Con H₂ a alta presión el límite baja a 210 °C sin tratamiento térmico y 243 °C con él ([F8.2-4], extracto): `haber_rec` F-101 está a 400 °C y 110 bar de H₂ | Todos los equipos de la fila pasan de uno de los dos límites. `smr_eq`, `ethane_pfr`, `ethylene_crk`, `sulfuric`, `cement` y `reformer_whb` no están en ningún hallazgo confirmado por este motivo: hay que sumarlos al de materiales. Falta abrir las fuentes |
| NC-08, `air_sep` en frío | #208 G6-20 | 46 CFR 56.50-105 limita el tubo de acero al carbono grado 1 a −34 °C y el 9 % Ni a −196 °C (extracto). Es una norma naval de tuberías | Resuelta; falta la página |
| NC-18, `methanol` al 60 % | 206, grupo 1, §5, y cálculo propio | El equilibrio con Cp(T) y fugacidades de Peng-Robinson da 66,1 % a 260 °C: el 60 % se puede alcanzar, cerca del equilibrio. **La sospecha no es un error** | Nada |
| NC-19, `industrial` al 79,8 % | Cálculo propio; la causa es la de #206 G2-01 y #208 G2-01 | R-101 está en modo `equilibrium` con gas ideal y la K de R005 sin ΔCp: 3,53·10⁻³ a 252 °C. Con Cp(T) la K es 1,80·10⁻³, la mitad. El equilibrio baja a 71,2 % con gas ideal y a 76,9 % con Peng-Robinson | **Confirmada**, con menos distancia que la sospechada: 79,8 contra 76,9 %. Hay que añadir `industrial` a los ejemplos del hallazgo de la K sin ΔCp |
| NC-20, craqueo sin subproductos ni vapor | #206 G2-18 | [DOE-ALT], PDF 36, corriente 7A: 4 109 lb/h de metano y 269 de acetileno; 0,15 kg de agua por kg de hidrocarburo. `ethane_pfr` y `ethylene_crk` dan la misma mezcla (47,4 % de etileno, 0 % de metano y de agua) | Resuelta en parte: es un caso simulado con membrana de H₂. Falta una tabla de selectividad de un horno real |
| NC-23, calor de `ethanol` T-101 | PR #224 (D3.1) | Corrido: T-101 pasa de 17,1 a 220,0 kW y R_min, de 0 a 7,36 según el PR. La sospecha de «varias veces mayor» era correcta | El propio PR dice que con α constante se pasa: el pinch con NRTL da R_min ≈ 2,8, el mismo valor que la duda. Karma debe decidir si se resuelve con Wang-Henke |
| NC-24, metanol/aceite | #208 G1-13 | Freedman (1984): conversión casi completa en 1 h a 60 °C con 6:1 o más ([F8.1-4], extracto) | En parte: respalda el 6:1 habitual, pero no dice qué conversión da 3,59:1 |
| NC-25, pureza del biodiésel | #208 G1-14 | EN 14214: metanol 0,20 % máximo y glicerina 0,02 % ([F8.1-6], extracto), contra 2,20 y 0,50 % | Resuelta |
| NC-41, salmuera de `desal` | #206 G6-09 | DOE-DES, p. 45 (abierta): recuperación de 33–37,5 % en MED. Con 35 g/kg, la salmuera saldría en 5,2–5,6 %, contra 11,7 % | El valor está fuera de lo habitual. El límite por sulfato de calcio sigue sin fuente |
| NC-42, GOR de `desal` | #208 G6-06 | IF97: con el mismo destilado y vapor reutilizado entre efectos, GOR ≈ 2,1, contra 0,91 | En parte: es lo que daría este modelo, no un valor típico publicado |
| NC-46, SO₂ de `sulfuric` | #208 G5-16 | 40 CFR 60.82: 2 kg/t ([F8.5-7], extracto), contra 38,9. AP-42 da 38,3 para esa conversión ([F8.5-8]) | Resuelta |
| NC-51, malla Pt-Rh de `hno3` | #208 G3-08 | Una patente da pérdidas de 0,15–0,20 g por tonelada de ácido ([F8.3-1], extracto): menos de 1 kg/a, contra 25 t/a | Resuelta la cantidad; el precio sigue sin fuente. No conviene sumar los consumibles al costo antes de corregir esta fila |
| NC-54, precio del metanol | #208 G1-04 | Methanex: 355 USD/t realizados y 508 publicados en 2024 ([F8.1-3], extracto). El NPV de `methanol` cambia de signo cerca de 800 | En parte: el grupo 3 de #208 halló precios publicados de julio de 2026 de 525 a 1 480 USD/t según la región. Hace falta elegir año y región |
| NC-60, vapor de `smr_eq` a 12 USD/t | #206 G2-11 | Solo el combustible para esa tonelada cuesta 16,2 USD con caldera perfecta y 18,9 con el 85,7 % de [DOE-ST15]: 12 no lo cubre | Resuelta: el precio es incoherente con el del gas del repo |
| NC-61, NaOH y HNO₃ a 450 USD/t | #208 G5-06, solo para el NaOH | La soda se cotiza por tonelada seca; 415 USD/t seca FOB USG en febrero de 2026 ([F8.5-3], [F8.5-4], extractos). `quimpac` cobra 450/0,4997 = 900 USD/t seca | El defecto de base húmeda que #208 confirmó en `chloralkali_hcl` alcanza también a `quimpac`. El precio del ácido nítrico sigue sin fuente |
| NC-66, aceite de `potato_chips` | #208 G4-08 | US 4,283,425 y US 4,537,786: 36–40 % y 35–50 % ([F8.4-4], extractos), contra 60 % | Resuelta |
| NC-67, agua de `bread` | #208 G4-19 | 21 CFR 136.110: al menos 62 % de sólidos, es decir, 38 % de agua ([F8.4-7], extracto) | Resuelta |
| NC-68, título de `penicillin` | #208 G4-21 | 40–50 g/L en cosecha industrial ([F8.4-9], extracto), contra 5 g/kg | Resuelto el título; el precio (NC-62) no |
| NC-69, retención de `pasteurizer` | #208 G4-18 | CFIA: 72 °C por 15 s para leche ([F8.4-6], extracto) | En parte: falta la norma propia del jugo |
| NC-70, agua de la mantequilla | #208 G4-26 | CXS 279-1971: 16 % máximo ([F8.4-12], extracto), contra 16,37 % | Resuelta |
| NC-71, `leche_gloria` S-evap | 208, grupo 4, sección 2 | CXS 281-1971: evaporada descremada, 1 % de grasa máximo y 20 % de sólidos mínimo ([F8.4-15], extracto) | Resuelta la categoría: es descremada. Falta comprobar el precio |
| NC-72, `pineapple` | #208 G4-31 | CBI: 60–61 °Brix, y también 65 ([F8.4-14], extracto), contra 35 % | Resuelta: queda bajo el grado comercial, salvo que se declare intermedio |

Cálculo de NC-18 y NC-19. El modelo da 59,5 % en `methanol` porque el 60 % declarado se aplica al H₂, que es el limitante (H₂/CO = 1,985); el fragmento mide el CO:

```python
# Equilibrio CO + 2 H2 = CH3OH a 80 bar: K del repo y K con Cp(T) (chemicals/thermo), gas ideal y Peng-Robinson
import json, math, simulate_engine as se, reactions_db as rdb
from chemicals import Hfg, S0g
from thermo import Chemical
from thermo.eos_mix import PRMIX
C=[Chemical(n) for n in ('carbon monoxide','hydrogen','methanol','methane','water')]; nu=[-1,-2,1,0,0]
ids=('co','hydrogen','methanol','methane','water'); M=(28.010,2.016,32.042,16.043,18.015)
def K(T):
    H=S=0
    for c,v in zip(C,nu):
        if v: g=c.HeatCapacityGas; H+=v*(Hfg(c.CAS)+g.T_dependent_property_integral(298.15,T)); S+=v*(S0g(c.CAS)+g.T_dependent_property_integral_over_T(298.15,T))
    return math.exp(-(H-T*S)/8.314462618/T)
def conv(n0,T,k,ideal,P=80):
    lo,hi=0,min(n0[0],n0[1]/2)*(1-1e-9)
    for _ in range(60):
        x=(lo+hi)/2; n=[a+v*x for a,v in zip(n0,nu)]; y=[a/sum(n) for a in n]; ph=[1]*5
        if not ideal:
            e=PRMIX(Tcs=[c.Tc for c in C],Pcs=[c.Pc for c in C],omegas=[c.omega for c in C],zs=y,T=T,P=P*1e5)
            ph=[math.exp(l) for l in (e.lnphis_g if hasattr(e,'lnphis_g') else e.lnphis_l)]
        f=[a*b*P for a,b in zip(y,ph)]
        if f[2]/(f[0]*f[1]**2)>k: hi=x
        else: lo=x
    return x/n0[0]
for k,ent,sal in (('industrial','S-4','S-5'),('methanol','S-2','S-3')):
    S={s['name']:s for s in se.simulate(json.load(open(f'data/examples/{k}.json')))['streams']}
    m=lambda s:[S[s]['mass_flow']*S[s]['composition'].get(i,0)/w for i,w in zip(ids,M)]
    T=S[sal]['temperature_C']+273.15; a,b=m(ent),m(sal); kr=rdb.get('R005').keq_vant_hoff(T)
    print(k,'%.0f C'%(T-273.15),'modelo %.3f'%(1-b[0]/a[0]),'| K repo %.2e: ideal %.3f'%(kr,conv(a,T,kr,1)),'| K con Cp(T) %.2e: ideal %.3f, PR %.3f'%(K(T),conv(a,T,K(T),1),conv(a,T,K(T),0)))
```

```text
industrial 252 C modelo 0.798 | K repo 3.53e-03: ideal 0.798 | K con Cp(T) 1.80e-03: ideal 0.712, PR 0.769
methanol 260 C modelo 0.595 | K repo 2.57e-03: ideal 0.696 | K con Cp(T) 1.27e-03: ideal 0.607, PR 0.661
```

### Pistas nuevas, sin confirmar

Las de fuente externa salieron de extractos de buscador durante esta unión (2026-12-25); ningún documento se pudo abrir.

- **NC-49, mano de obra con evaporadores.** Unos apuntes de curso (BCcampus, CHBE 220, «Cost of Operating Labour») dan la misma ecuación que el repo, atribuida a Alkhayat y Gerrard. Definen P como las etapas que manejan **sólidos** (transporte, control de tamaño, separación de partículas) y ponen el calentamiento entre las que no. No nombran al evaporador. Si no cuenta en P, el costo baja como muestra el fragmento de abajo. El efecto alcanza también a `sugar` (de 4,45 a 1,33 M USD/a) y a `lazo_vapor_lacteo`, que las auditorías no citaban. El PR #228 sube la labor de `salt_crystal` de 700 000 a 1 300 000 USD/a, como #206 anticipaba.
- **NC-50, labor de una sola bomba.** La misma ecuación explica la cifra: con P = 0 y dos equipos que cuentan, `hydraulic` da 2,6 operadores por turno, 12 en total con el factor 4,5, y 300 000 USD/a. No es un error de cálculo. Quedan sin fuente el factor 4,5 y el salario.
- **NC-02 y NC-03, tabla A.1.** Una copia de la hoja CAPCOST 2008 da K1 = 4,6420 para el evaporador de **tubo largo**. La de 2009 da 4,8123; −0,7142; 0,0420 para el filtro de **disco y tambor** y el de **bandeja**. Esa hoja parece ajustar el costo por unidad de tamaño, así que K2 = 0,2858 − 1 = −0,7142 coincide con lo recordado. Los números de memoria existen, pero en ninguna copia apareció un filtro «de banda»: antes de cambiar los del repo hay que ver a qué tipo corresponden.
- **NC-09, `blower`.** Varias fuentes secundarias (entre ellas la guía del BEE de India, cap. 5) atribuyen a ASME: ventilador hasta 1,11, soplador de 1,11 a 1,20. Con 1,148 sería **soplador**. Falta la norma y la correlación de costo.
- **NC-11, `cw_loop`.** La ficha SPX MX75 da 52 °C como temperatura máxima continua del agua, y otra literatura de Marley, 125 °F (51,7 °C) para relleno de PVC. El retorno de 53,2 °C lo pasa por poco. El límite depende del producto: hay rellenos para más temperatura.
- **NC-33, `nuclear`.** Patentes sobre separadores hablan de 10–12 % de humedad a la salida de la turbina de alta presión y de erosión fuerte con 12 %; una dice que sin separador llegaría al 25 %. El 19,9 % queda alto, pero no hay un límite de diseño.
- **NC-45, `hno3`.** 40 CFR 60.72 (subparte G) limita a 1,5 kg de NOx, como NO₂, por tonelada de ácido al 100 %; 60.72a (subparte Ga, plantas posteriores al 14 de octubre de 2011), a 0,50 lb por tonelada corta, 0,25 kg/t. El modelo da 4,4 kg/t: 2,9 y 17,6 veces. Con abrir el texto quedaría confirmada.

```python
# Mano de obra del motor, y con los evaporadores contados como etapa sin sólidos
import examples_registry as er, equipment_ports as ep, flowsheet_export as fx
def f(fs): r=ep.turton_labor_cost(fs.blocks.values()); return r['P'],r['Nnp'],r['n_total'],round(fx._resolve_labor_usd(fs))
F={k:er.load_example(k) for k in ('double_effect','pineapple','lazo_vapor_lacteo','leche_gloria','desal','sugar','hydraulic')}
a={k:f(x) for k,x in F.items()}
ep.LABOR_CLASSIFICATION['Evaporator — vertical']='non-particulate'
for k,x in F.items(): print(k,'P, Nnp, operadores, USD/a cobrados:',a[k],'->',f(x))
```

```text
double_effect P, Nnp, operadores, USD/a cobrados: (2, 0, 52, 1300000) -> (0, 2, 12, 300000)
pineapple P, Nnp, operadores, USD/a cobrados: (2, 3, 53, 1325000) -> (0, 5, 13, 325000)
lazo_vapor_lacteo P, Nnp, operadores, USD/a cobrados: (2, 22, 53, 1325000) -> (0, 24, 16, 400000)
leche_gloria P, Nnp, operadores, USD/a cobrados: (2, 14, 53, 250000) -> (0, 16, 15, 250000)
desal P, Nnp, operadores, USD/a cobrados: (3, 2, 77, 180000) -> (0, 5, 13, 180000)
sugar P, Nnp, operadores, USD/a cobrados: (7, 2, 178, 4450000) -> (2, 7, 53, 1325000)
hydraulic P, Nnp, operadores, USD/a cobrados: (0, 2, 12, 300000) -> (0, 2, 12, 300000)
```

### PR abiertos que podían aportar y no lo hacen

- **#220 (factor de presión) no resuelve NC-01.** Solo cambia recipientes, torres y reactores. Corrido, `hda` F-101 sigue con F_P = 2,894 y 5 767 845 USD, `bypass` F-101 con 1,769, y los coeficientes de los hornos son los mismos. Además, su ecuación está citada de memoria, sin página.
- **#192 (costo fuera de rango)** no trae tablas de Turton y deja fuera los tamaños fijados: no cambia NC-02, NC-03 ni NC-16. Su regla de seis décimos tampoco tiene página verificada.
- **#223 (ley de Henry)** corrige gases disueltos, tema de hallazgos confirmados. No contesta ninguna duda de esta lista.
- **#232 (servicio factible)** mantiene el refrigerante en `rxn_flash_col` R-101 y el agua en `haber_rec` R-101 e `industrial` R-101, con los mismos importes: NC-35, NC-36 y NC-37 siguen abiertas.

## Ya conocido o supuesto declarado

### Ya conocido

| Tema | Origen | Estado en `main` |
|---|---|---|
| `hda` S-2 y S-8 declaradas vapor a 25 bar | #208 G1 | **Resuelto** (#197): S-2 es líquido y S-8, vapor a 1,013 bar |
| `feed_effluent` y `hen`: tolueno y benceno líquidos bajo su saturación | #208 G2, #206 G3 | **Resuelto** (#197): las líneas suben a 21 y 41 bar |
| `reformer_whb` S-frio como vapor; faltaban 38 MW en E-202 | #208 G2, #206 G3 | **Resuelto** (#197): bifásica, −50,06 MW; NPV de 31,3 a 18,8 M USD |
| Fases de `hda_full` S-9 y S-10, `hno3` A11, `quimpac` S-cl2-cold y `talara` C-syngas-enfriado | #208 G3 | **Resuelto** (#197): S-9 es vapor, S-10 pasa a 1,013 bar y las otras tres son bifásicas |
| Fases de `industrial` y `hno3` A9b | #208 G3 | **Vigente**: siguen como aviso y los dos ejemplos están en `warning` |
| `boiler_ft`, `rankine`, `nuclear`, `lazo_vapor_lacteo` e `industrial` F-301 pagaban vapor en la caldera | #208 G3, #208 G4, #208 G6; #206 G4, #206 G6 | **Resuelto** (#194): `boiler_ft` y el lazo pagan gas; en los otros tres ya no hay fila de vapor en la caldera |
| Hornos que pagan vapor: `bypass`, `feed_effluent`, `haber_rec`, `hen` y `talara` | #208 G2, #208 G3 | **Vigente**: #194 no los cubre; el PR #232 sí |
| Combustible doble en `rankine` e `industrial` | #206 G2 | **Resuelto** (#194): queda solo la fila de `opex_extras` |
| Masa molar y densidad de sólidos en `sugar`, `quimpac` y `talara`; densidad del jarabe de `agitated_blend` | #208 G3, #208 G4; #206 G2 | #195 ya está en `main`: P-102 de `agitated_blend` pasa de 0,20 a 0,15 kW. De los otros tres no se comprobó cada cifra |
| Evaporadores fuera del lazo de `lazo_vapor_lacteo`; alimentación y makeup escritos a mano | #208 G4 | **Resuelto** (#196 y #198): hay EV-101 y EV-102 con sus trampas; la caldera pasa de 83,8 a 510,8 kW y sale S-211 = 1 962 t/a |
| `sidedraw` líquida a 338–366 °C y `nested_recycle` S-mix líquida a 289 °C (D3.7) | #208 G1, #206 G2 | **Vigente**, ahora con `warning`. PR #216 |
| `smr_eq` S-vapor a 200 °C y 25 bar, bajo su saturación (224 °C) | #208 G2, #206 G2 | **Vigente**, ahora con `warning`. Decide Karma |
| `haber_rec`: NH₃ sobresaturado a 40 °C y 72 % de vuelta por el reciclo; [DOE-ALT], PDF 19, da cerca de 10 % (D3.6) | #208 G2, #206 G2 §3.1 | **Vigente**, `warning` |
| Underwood recortado a R_min = 0 en `ethanol` y `rxn_flash_col`; fracciones másicas en `ethylene_crk` T-101 (D3.1) | #208 G1, #208 G2, #208 G5; #206 G2, #206 G5 | **Vigente**. PR #224 |
| `boiler_ft`: fase, presión y calor incompatibles (D3, A2) | #208 G6, #206 G6 | **Vigente**, `warning`. #194 solo cambió el cobro |
| Tamaños recortados o llevados al límite de la correlación: CSTR de `parallel` y `nested_recycle` a 35 m³ (piden 50 y 40); `axial_compressor` a 3 000 kW (pide 3 490); `urea` K-102 a K-104, `ldpe` K-102 y K-103 y `cyclone` CP-101 a 450 kW | #208 G1, #208 G3, #208 G5, #208 G6; #206 G2, #206 G6 | **Vigente**. PR #192 |
| Tamaños fijados muy por encima del balance: F-101 de `smr_eq` (54 veces), `ethane_pfr` (60) y `haber_rec` (22); P-101 (124) y E-101 de `hydraulic` (U = 0,30 W/m²·K) | #208 G2, #206 G2 §3.1 | **Vigente**; declarado como demostración |
| `centrifuge`: torta seca y rotulada líquida (D4.1 y D4.2) | #208 G5, #206 G1 | **Vigente**: S-cake sigue líquida |
| `soap`: Cp estimado del oleato (D3.3) y su aviso (D3.5) | #208 G5, #206 G5 | **Vigente**, `warning` |
| `acetic` T-101: fondo a 35 bar y cabeza a 1 bar | #208 G5, #206 G5 | Aceptado en `AUDITORIA_SIZING_Y_PRESION.md` |
| `ethane_pfr` E-101: aeroenfriador que genera vapor de 40 bar | #208 G2 | Asignado a propósito en `AUDITORIA_HARDCODEO_2026.md`; el tipo no corresponde a una caldera. #206 G2-18 lo cuenta como hallazgo |
| `letdown`: el trabajo de la bomba no sube la temperatura | #208 G3 | Simplificación descrita en #197 |
| CEPCI de 2024 sustituido por el de 2023 | #208 G1 | Declarado en el propio aviso |

### Supuestos declarados que no son error

- **Integración térmica de 0,40**: convención del repo (#208 G1 y #208 G5; #206 G4 no la juzga). **Difieren:** #206 G1-09, #206 G2-05 y #206 G6-10 sí cuentan como error aplicarla donde no hay calor que integrar.
- **Escala y falta de reciclo**: inviabilidad pedagógica de `hda`, `ammonia`, `ethanol` y `biodiesel`, salvo la razón que corrige #208 G1-13 (#208 G1). Tamaños de demostración de los seis del grupo 2 (#208 G2, #206 G2). Falta de reciclo en `urea` y `ldpe` (#208 G5).
- **Mezclas vendidas sin separar** en `ethane_pfr`, `rxn_flash_col` y `smr_eq` (#208 G2, #206 G2).
- **`reformer_whb`** no lleva reacción y su alimentación no tiene precio: #208 G2 lo acepta como tren de calor. **Difieren:** #206 G3-07 lo cuenta como hallazgo alto, por el veredicto VIABLE.
- **Vapor generado desde agua saturada** (`steam_utilities.py`). En `reformer_whb` importa: con agua a 105 °C saldría un 27 % menos de vapor (#208 G2).
- **`talara`**: rendimientos de FCC y Flexicoking, y H₂S como trazador (#208 G3, #206 G3).
- **`gas_sweet`**: recuperaciones de aminas (#208 G3, #206 G3). **`quimpac`**: reparto de la membrana (#208 G3). **`sugar`**: efectos sin acoplar (#208 G3, #206 G3). **`hno3`**: gas de cola sin tratamiento final (#208 G3, #206 G3).
- **`ldpe`**: etapas de compresión agregadas. **`chloralkali_hcl`**: reparto de agua en la celda (#208 G5).
- **`sulfuric`**: absorción y separación declaradas en `_model_notes` (#206 G5).
- **`air_sep`**: la refrigeración criogénica está fuera de alcance; 68 kWh/t contra un mínimo de 219 (#208 G6). **Difieren:** #206 G6-14 lo cuenta como hallazgo medio.
- **`cement`** es calcinación de caliza, no clínker (#208 G6, #206 G6). **`glass`**: rendimientos másicos fijados (#208 G6); química del vidrio y cinética de R029 fuera de alcance (#206 G6).
- **`cw_loop` y `cw_natural`**: temperaturas y aire especificados, sin modelo de Merkel (#208 G6, #206 G5).
- **`rankine` y `nuclear`**: ciclo abierto, con reposición y condensado en el borde (#208 G6).
- **`lazo_vapor_lacteo`**: tamaños mínimos (#208 G4). **`leche_gloria`**: UHT sin retención declarada (#206 G4).
- **`hno3` y `quimpac`**: siguen vigentes las cifras de producción de sus auditorías previas (#208 G3).

## Lo que ninguna de las dos revisó

Son los temas que aparecen en las listas de ambas auditorías.

- **Precios de mercado** de casi todas las materias primas y productos, y **tarifas de servicios**. Solo se miró la coherencia interna, y #208 además unos pocos precios (metanol, NH₃, soda, cal), con extractos.
- **Correlaciones de costo contra Turton o Sinnott**: coeficientes K, factores F_BM, de material y de presión. Nadie abrió los libros. De aquí salen NC-01, NC-02, NC-03 y NC-04.
- **Hidráulica** de tuberías, columnas y recipientes: diámetro, platos y pérdidas de carga.
- **Capacidad real de las torres de enfriamiento**: relleno, tiro y altura.
- **Letalidad** de la pasteurización y del UHT.
- **Propiedades de los pseudocomponentes** de alimentos (almidón, sólidos de papa, piña y leche, aceite).
- **FCC y Flexicoking de `talara`** más allá de la masa y de lo declarado.
- **Interfaz, reportes y modelo transitorio** de los ejemplos.
- **Efecto conjunto** de corregir varios hallazgos a la vez sobre el NPV: #208 no lo analizó ejemplo por ejemplo y #206 cambió una sola cosa por vez.
- **Las ramas de los PR #194 a #198**: ambas trabajaron sobre `eda2553`. Casi todas las comprobaciones se quedaron en leer descripciones; #208 sí corrió los JSON de #197 en `feed_effluent`, `hen` y `reformer_whb`. Esta unión comprobó en `main` lo que indica la tabla anterior.
- **Las fuentes citadas, página por página**: en las dos, la mayoría de los documentos externos no se abrió por bloqueos de red.

Solo #206 declara además sin revisar la mano de obra, γ, el capital de trabajo y los supuestos financieros; la seguridad de los venteos y el tamaño de las PSV; y el NRTL etanol-agua contra datos medidos. #208 no los lista como pendientes, pero tampoco trae hallazgos sobre ellos.
