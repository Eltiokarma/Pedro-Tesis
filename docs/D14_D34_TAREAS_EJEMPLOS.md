# Tareas D14 a D34: hallazgos de los ejemplos

Fecha: 2026-12-26. Karma aprobó agregarlas al roadmap y empezar por D14 a D18. D26, D27 y D28 siguen esperando su decisión.
Sale de `docs/auditoria_ejemplos_2026-12/` (PR #244). Los efectos en dinero se midieron en `main` `f47d5c8` corrigiendo cada cosa por
separado: no se suman, y los PR abiertos los mueven.

## Qué pasa con los 167 hallazgos

| Destino | Hallazgos |
|---|---:|
| Ya corregidos en `main` | 4 |
| Los corrige un PR abierto: basta con mergearlo | 18 |
| Entran en D11.1, tarea que ya propone el #234 | 5 |
| **21 tareas nuevas, D14 a D34** | **140** |

D6 a D13 ya los usan otros PR. En cada tarea, un cambio por PR, prueba que falle antes y pase después, y los valores de referencia
que se muevan, explicados.

## Decisiones pendientes de Karma

Las recomendaciones son de quien escribió la propuesta; ninguna está decidida.

- **D26, precios:** el año base. Se recomienda 2024, el del perfil económico actual.
- **D27, factor 0,40:** se recomienda 1,0 por omisión y 0,40 solo donde el ejemplo lo declare. `reformer_whb` dejaría de ser viable.
- **D28, tamaños fijados:** se recomienda liberarlos. La alternativa es subir la escala de los ejemplos.

## 1. Arrancar ya: no dependen de ningún PR abierto

| Tarea | Qué se hace | Qué mueve | Hallazgos | Altos |
|---|---|---|---|---:|
| **D14** Datos mal escritos en los ejemplos | Corregir el dato, uno por uno: el área de E-103 de `industrial` (es un caudal de vapor), la soda al 32 % cobrada como seca, el aire a 1 USD/t, la electricidad de la celda de `quimpac`, y otros cuatro. | E-103 deja de costar 216 M USD. | TAM-01, PRE-06, PRE-11, PRE-24, COB-09, COB-11, COB-15, ALI-29 | 2 de 8 |
| **D15** Los consumibles declarados llegan al costo | Sumar al costo las filas de consumibles que hoy se declaran y nadie lee. | 26 ejemplos suman 4,72 M USD/año. Ningún veredicto cambia hoy. | PRE-03 | 1 de 1 |
| **D16** Electricidad de máquinas | No descontar dos veces la pérdida del motor; acreditar lo que generan las turbinas; cobrar el agitador; declarar la electricidad en kWh. | 330 552 USD/año en `industrial`. Ningún veredicto cambia. | COB-04, COB-12, COB-13, COB-19 | 1 de 4 |
| **D17** Válvulas de expansión isentálpicas | La válvula deja libre su temperatura de salida en vez de pedir vapor para mantenerla. | `gas_sweet` pasa de −0,18 a +2,80 M USD, si se corrige solo esto. | CAL-03 | 1 de 1 |
| **D18** Constante de equilibrio con ΔCp | K(T) con Cp(T), y aviso cuando una conversión fijada supera el equilibrio. Arregla también `industrial` R-101 (NC-19). | La conversión de CH₄ de `smr_eq` pasa de 48,6 a 75,0 %. Mueve composiciones, calor e ingresos. | QUI-01, QUI-11 | 2 de 2 |

## 2. Motor: conviene esperar a los PR que tocan lo mismo

| Tarea | Qué se hace | Qué mueve | Hallazgos | Altos |
|---|---|---|---|---:|
| **D19** Todo calor externo se cobra o se avisa | Dejar de saltarse recipientes, torres, divisores y flashes al calcular servicios. Donde falte el equipo, avisar. | El regenerador de `gas_sweet` son 1,56 M USD/año: baja a −7,25 M USD. Espera a #216, #226, #232 y #234. | CAL-01, CAL-02, CAL-08, CAL-09, CAL-10, CAL-11, CAL-20, CAL-21, QUI-06 | 3 de 9 |
| **D20** Aeroenfriadores y torres sin agua comprada | El aeroenfriador paga electricidad de ventilador, no agua; no puede generar vapor. Falta una fuente para esa electricidad. | `gas_sweet` pasa de −0,18 a +3,95 M USD, sin contar ventiladores. Espera a #232 y #234. | CAL-04, CAL-13, CAL-14, CAL-22, QUI-34, ALI-24 | 1 de 6 |
| **D21** Servicio elegido por la temperatura de salida: lo que deja #232 | Medir otra vez con #232 dentro y cerrar los casos que queden. | Espera a #232. | CAL-06, CAL-16, CAL-17, CAL-18, CAL-19 | 0 de 5 |
| **D22** Intercambiadores entre dos corrientes con área y costo | Dimensionar también cuando el calor neto del bloque es cero. | `cw_loop` sube cerca de 19 % su ISBL. Conviene después de #220. | PRE-08 | 1 de 1 |
| **D23** Dimensionador: equipo y criterio equivocados | Divisores sin volumen de tanque, columnas como columnas, torre por caudal de agua, calderas por vapor producido, kettle dentro de su rango. | Con otro tipo de rehervidor, `gas_sweet` llega a +11,56 M USD. Espera a #192 y #220. | TAM-05, TAM-09, TAM-15, TAM-17, TAM-18, TAM-20, TAM-26 | 2 de 7 |
| **D24** Material según temperatura y servicio | La sugerencia mira hoy composición y presión; falta temperatura, grado sanitario y cloro seco. | Sube costos. Cada límite necesita fuente con página. | TAM-21, TAM-22, TAM-23, TAM-24, TAM-25 | 0 de 5 |
| **D25** Fases que quedan mal después de #226 | Medir de nuevo gases supercríticos y corrientes con la fase vacía. | La caldera de `methanol` genera hoy 4,4 veces el vapor posible. Espera a #226 y #232. | QUI-10, QUI-12, QUI-13 | 2 de 3 |

## 3. Ejemplos: necesitan criterio de proceso

| Tarea | Qué se hace | Qué mueve | Hallazgos | Altos |
|---|---|---|---|---:|
| **D26** Precios con fuente y fecha | Un precio por producto, con fuente, año y base (seca o solución). | `talara` vende hoy su gasolina a 0; `methanol` cambia de signo en 790 USD/t; `decanter`, si paga su alimentación desde 71 USD/t. | PRE-01, PRE-02, PRE-04, PRE-10, PRE-12, PRE-13, PRE-21, PRE-22, PRE-23, COB-18 | 3 de 10 |
| **D27** Factor de integración 0,40 | Aplicarlo solo donde el ejemplo declare que hay calor que integrar. | `reformer_whb` pasa de +18,84 a −36,74 M USD. Es el único de los 66 que cambia de veredicto. | COB-01, PRE-07, PRE-14 | 2 de 3 |
| **D28** Tamaños fijados a mano | Liberar el tamaño para que lo calcule el motor, un grupo de ejemplos por PR. | `soap` pasa de −0,74 a +0,68 M USD y `hda_full`, de −0,87 a +8,66. Va después de D23. | TAM-02, TAM-04, TAM-06, TAM-07, TAM-08, TAM-10, TAM-11, TAM-12, TAM-13, TAM-14, TAM-16, TAM-27, QUI-30 | 8 de 13 |
| **D29** Separaciones que no respetan el equilibrio | Un ejemplo por PR. Primero `ammonia`, que condensa a 30 °C un amoníaco que no puede condensar. | 1,08 M USD/año de ventas de `ammonia`. Espera a #223, #224, #231 y #233. | QUI-02, QUI-04, QUI-16, QUI-17, QUI-18, QUI-19, QUI-20, QUI-21, QUI-24, QUI-25, QUI-31 | 2 de 11 |
| **D30** Reacciones y balances de química | Corregir el dato con fuente, o declarar la simplificación en las notas del ejemplo. | Efecto acotado. | QUI-23, QUI-26, QUI-27, QUI-28, QUI-29, QUI-32, QUI-33, QUI-35, QUI-36, QUI-37 | 0 de 10 |
| **D31** Alimentos: temperaturas y composición del producto | Pan a 220 °C con agua líquida, leche evaporada a 140 °C, papas con 60 % de aceite. Un ejemplo por PR. | `bread` y `beer` hoy salen viables: pueden cambiar. | ALI-04, ALI-05, ALI-06, ALI-07, ALI-14, ALI-15, ALI-16, ALI-17, ALI-18, ALI-32, ALI-33, ALI-34, ALI-35 | 4 de 13 |
| **D32** Evaporación en varios efectos de verdad | Que el vapor de un efecto caliente al siguiente y el destilado se condense. Sumarlo a la tarea A8, que ya lo pide para `double_effect`. | Los ejemplos por fin muestran lo que dice su nombre. | ALI-02, ALI-03, ALI-09, ALI-10, ALI-11, ALI-12, ALI-13, ALI-31, COB-16 | 2 de 9 |
| **D33** Agua, energía y sólidos | Tanques sin salida, torres sin evaporación ni reposición, bombas sin ΔP, sólidos rotulados como líquido. | Efecto acotado. | ALI-08, ALI-19, ALI-20, ALI-22, ALI-23, ALI-25, ALI-26, ALI-27, ALI-28, ALI-30, ALI-36, ALI-37, COB-17 | 1 de 13 |

## 4. Al final

| Tarea | Qué se hace | Qué mueve | Hallazgos | Altos |
|---|---|---|---|---:|
| **D34** Regenerar los documentos ANALISIS_GRUPO1 a 6 | Sacar las tablas de un script, para que no se vuelvan a quedar viejas. | Va último: cada tarea anterior mueve esos números. | PRE-09, PRE-15, PRE-16, PRE-17, PRE-18, PRE-19 | 0 de 6 |

## Lo que no necesita tarea nueva

- **Se resuelve al mergear:** #192: TAM-19; #216: QUI-22, ALI-01; #220: TAM-03; #223: QUI-03; #225: QUI-08, QUI-15; #226: QUI-07, QUI-09, ALI-21; #228: PRE-05; #231: QUI-05; #232: CAL-07, CAL-12, CAL-15; #233: QUI-14; #234: COB-06, COB-08.
- **D11.1, del #234:** COB-02, COB-03, COB-05, COB-07, COB-10. Son filas de servicios escritas a mano que repiten o exageran lo que calcula el motor. La de `talara` pesa
  446 M USD en su NPV.
- **Ya corregidos:** CAL-05, COB-14, PRE-20, TAM-28.

## Lo que queda fuera

El factor de presión de los hornos (NC-01) y los coeficientes de evaporadores y filtros (NC-02, NC-03) siguen sin confirmar. Hacen falta
las tablas A.1 y A.2 de Turton. Las otras dudas siguen en `NO_CONFIRMADOS.md`.
