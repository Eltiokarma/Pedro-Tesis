# D16 · Electricidad de las máquinas

Corrige los hallazgos COB-04, COB-12 y COB-19 de
[`auditoria_ejemplos_2026-12/COBROS.md`](auditoria_ejemplos_2026-12/COBROS.md)
y deja anotado COB-13, que pide una decisión.

## Qué se corrigió

**COB-04 · La pérdida eléctrica se aplicaba dos veces.** El solver usa dos
convenciones para el `duty` de una máquina, y el cobro las trataba igual:

| Familia | `duty` | Antes | Ahora |
|---|---|---|---|
| Compresor, ventilador | eléctrico: trabajo al gas / 0,95 | `duty` / 0,85 | `duty` |
| Turbina, expansor | eléctrico: trabajo del gas × 0,95 | `duty` × 0,92 | `duty` |
| Bomba de circulación `auto_aux` | eléctrico: potencia al eje / 0,95 | `duty` / 0,85 | `duty` |
| Bomba de proceso | potencia al eje: ṁ·ΔP/(ρ·η) | `duty` / 0,85 | sin cambio |

La distinción está en `equipment_ports.duty_ya_es_electrico`. La usan el cobro
de servicios (`flowsheet_export.py`) y el costo del vapor (`steam_savings.py`).
La bomba `auto_aux` no estaba en el hallazgo: tenía el mismo defecto, aunque
ningún ejemplo la trae.

Cuando el modelo del gas no puede resolver un ventilador, el solver usa una
fórmula de respaldo que daba potencia al eje. Ahora también divide por 0,95,
para que el `duty` de un ventilador signifique siempre lo mismo. Ningún
ejemplo termina con esa fórmula.

**COB-12 · `rankine` y `nuclear` no acreditaban su electricidad.** TUR-101
tenía el servicio bloqueado y vacío, herencia de cuando se dibujaba como
intercambiador (`AUDITORIA_HARDCODEO_2026.md`, «WHB / utilities de
generación»). Se quitó el bloqueo en los dos JSON. La auditoría esperaba
21 379 y 16 932 kWh/año con el 0,92; al aplicar además COB-04 son 23 238 y
18 404.

**COB-19 · Electricidad rotulada en toneladas.** La fila eléctrica de
`opex_extras` de ocho ejemplos (`chloralkali_hcl`, `desal`, `leche_gloria`,
`penicillin`, `quimpac`, `talara`, `urea`, `water_treat`) dice ahora `kWh`. El
importe no cambia. El campo solo se muestra (diálogo de OPEX y hoja de
cálculo): ningún cálculo lo lee.

## Antes y después

Cambian 27 ejemplos y **ningún veredicto**. Los otros 39 quedan iguales. La
electricidad neta es lo comprado menos lo vendido, sin las filas fijas de
`opex_extras`; en negativo, es un ingreso.

| Ejemplo | Comprada, kWh/año | Generada, kWh/año | Neto, USD/año | NPV, millones de USD | Veredicto |
|---|---|---|---|---|---|
| `axial_compressor` | 35 964 439 → 30 569 773 | — | 2 877 155 → 2 445 582 | −33,594 → −30,332 | INVIABLE |
| `industrial` | 27 656 195 → 23 524 291 | — | 2 212 496 → 1 881 943 | −283,125 → −280,627 | INVIABLE |
| `gas_expander` | 12 350 789 → 10 498 171 | 4 947 066 → 5 377 245 | 592 298 → 409 674 | −18,251 → −16,870 | INVIABLE |
| `ammonia` | 8 633 566 → 7 338 531 | — | 690 685 → 587 082 | −27,282 → −26,499 | INVIABLE |
| `methanol` | 7 645 075 → 6 498 314 | — | 611 606 → 519 865 | 10,578 → 11,064 | VIABLE |
| `talara` | 8 590 665 → 7 503 512 | — | 687 253 → 600 281 | −719,175 → −718,587 | INVIABLE |
| `hda_full` | 6 617 789 → 5 649 285 | — | 529 423 → 451 943 | −0,865 → −0,515 | INVIABLE |
| `steam_turbine` | — | 5 128 575 → 5 574 538 | −410 286 → −445 963 | −5,817 → −5,548 | INVIABLE |
| `hno3` | 1 911 072 → 1 624 597 | 799 398 → 868 911 | 88 934 → 60 455 | −14,318 → −14,103 | INVIABLE |
| `nested_recycle` | 1 032 078 → 877 341 | — | 82 566 → 70 187 | −18,920 → −18,827 | INVIABLE |
| `hda` | 1 034 156 → 881 019 | — | 82 732 → 70 482 | −20,798 → −20,705 | INVIABLE |
| `haber_rec` | 899 330 → 764 430 | — | 71 946 → 61 154 | −32,013 → −31,932 | INVIABLE |
| `cyclone` | 795 216 → 675 933 | — | 63 617 → 54 075 | −7,169 → −7,097 | INVIABLE |
| `blower` | 715 431 → 608 116 | — | 57 234 → 48 649 | −5,137 → −5,072 | INVIABLE |
| `solvent_rec` | 479 467 → 407 547 | — | 38 357 → 32 604 | −0,362 → −0,332 | INVIABLE |
| `ldpe` | 359 810 → 305 839 | — | 28 785 → 24 467 | −14,072 → −14,039 | INVIABLE |
| `smr_eq` | 254 633 → 216 438 | — | 20 371 → 17 315 | −24,444 → −24,421 | INVIABLE |
| `urea` | 186 445 → 160 209 | — | 14 916 → 12 817 | −16,635 → −16,619 | INVIABLE |
| `rankine` | 259 → 259 | 0 → 23 238 | 21 → −1 838 | −19,812 → −19,798 | INVIABLE |
| `acetic` | 149 182 → 127 088 | — | 11 935 → 10 167 | −9,551 → −9,538 | INVIABLE |
| `ethylene_crk` | 142 423 → 121 060 | — | 11 394 → 9 685 | −17,358 → −17,345 | INVIABLE |
| `nuclear` | 259 → 259 | 0 → 18 404 | 21 → −1 452 | −9,325 → −9,314 | INVIABLE |
| `air_sep` | 79 969 → 67 974 | — | 6 398 → 5 438 | −6,664 → −6,657 | INVIABLE |
| `ethane_pfr` | 26 849 → 22 822 | — | 2 148 → 1 826 | −17,679 → −17,676 | INVIABLE |
| `quimpac` | 16 731 → 14 260 | — | 1 338 → 1 141 | −99,340 → −99,339 | INVIABLE |
| `cw_loop` | 37 931 → 35 585 | — | 3 034 → 2 847 | −73,310 → −73,308 | INVIABLE |
| `sulfuric` | 11 285 → 9 592 | — | 903 → 767 | −8,022 → −8,021 | INVIABLE |

Los valores de `_golden.json` no se mueven: guardan `duty`, ISBL y corrientes,
y nada de eso cambió.

## Pendiente

- **COB-13 quedó decidido en D16.1** (Karma, 2026-12-27): MX-101 consume los
  1,19 kW del dimensionador, 12 264 kWh y 981 USD al año, y se sigue comprando
  con 5 kW. La potencia va como `duty` fijado en el ejemplo: entra al balance y
  calienta la mezcla 0,09 °C. Está fijada, así que no sigue al caudal si
  alguien lo cambia. Lo que sigue es el análisis de antes de decidir.
- **COB-13 · Potencia del agitador de `agitated_blend` (decisión de Karma).**
  MX-101 sigue comprado con 5 kW y consumo 0. Los 0,12 «kW» que la auditoría
  atribuye al dimensionador no son una potencia: salen de
  `SIZER_BY_CAT`, que para esta categoría devuelve el volumen de un mezclador
  en línea (0,12 m³). El dimensionador del agitador es `size_agitator` y pide
  **1,19 kW** antes de subir al mínimo de 5 kW de la correlación de costo.

  | Opción | kW | kWh/año (/ 0,85) | USD/año |
  |---|---|---|---|
  | Potencia que pide el dimensionador | 1,19 | 12 255 | 980 |
  | Potencia comprada | 5 | 51 529 | 4 122 |

  No se eligió ninguna. La primera depende de tres valores genéricos del
  código (0,5 kW/m³, 10 minutos de residencia y 800 kg/m³), no de datos del
  ejemplo; la segunda supone que el motor trabaja siempre a plena carga. La
  regla alcanzaría también al floculador de `water_treat`, comprado con 30 kW
  y sin consumo: a plena carga serían 309 176 kWh/año. Además, el `duty` de un
  mezclador es hoy calor del balance, así que cobrar su potencia exige un
  campo aparte y decidir si ese trabajo calienta el fluido.
- **El 0,85 de las bombas y el 0,95 de las máquinas de gas no tienen fuente.**
  Tampoco dependen del tamaño. COB-04 cita rendimientos de motores del DOE,
  por si se quiere sustituirlos.
- **El inspector de bombas muestra otra potencia eléctrica.** Usa un
  rendimiento de motor de 0,95 y el cobro usa 0,85.
- **P-101 de `salt_crystal` no se cobra como bomba.** Su tipo está escrito
  `Pump - centrifugal`, con guion corto, y el catálogo usa raya. El cobro
  la toma por un calentador y le carga vapor de baja: 2 USD/año.
