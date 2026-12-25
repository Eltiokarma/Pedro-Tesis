# Auditoría de los 66 ejemplos (diciembre de 2026)

Fecha: 2026-12-25. Base: `main` en `eda2553`. No se corrigió código ni ejemplos.

Los seis documentos `docs/ANALISIS_GRUPO1` a `GRUPO6` cubren 41 ejemplos. Los otros 25 no
estaban en ningún grupo y se repartieron entre los seis auditores.

| Documento | Ejemplos | Confirmados (alta / media / baja) | No confirmados |
|---|---:|---|---:|
| [GRUPO1](GRUPO1.md) | 11 | 28 (8 / 17 / 3) | 6 |
| [GRUPO2](GRUPO2.md) | 11 | 23 (6 / 11 / 6) | 5 |
| [GRUPO3](GRUPO3.md) | 10 | 24 (8 / 13 / 3) | 4 |
| [GRUPO4](GRUPO4.md) | 11 | 34 (8 / 16 / 10) | 7 |
| [GRUPO5](GRUPO5.md) | 11 | 26 (9 / 13 / 4) | 6 |
| [GRUPO6](GRUPO6.md) | 12 | 31 (7 / 16 / 8) | 7 |
| **Total** | **66** | **166 (46 / 86 / 34)** | **35** |

El total cuenta hallazgos por documento, no defectos distintos: varios grupos encontraron la misma
causa por separado (tabla siguiente). También incluye los que ya se conocían, marcados como tales.

La masa cierra salvo en tanques sin salida que acumulan (G4-09, G6-13). El problema dominante es otro: el estado `ok` del
solver no detecta casi ninguno de los hallazgos de gravedad alta.

## Causas que se repiten

Corregir estas causas resuelve más que ir ejemplo por ejemplo.

| Causa | Dónde está | Hallazgos |
|---|---|---|
| Una corriente caliente sin fase declarada se evalúa como líquido y falsea duties y vapor recuperado | datos de los ejemplos; el solver no avisa | G1-05, G2-07, G3-05, G5-02, G5-03, G5-10 |
| Las filas «Consumables» no entran al costo: 26 ejemplos, 4,72 M USD/año | `flowsheet_export.categorize_opex` | G3-08, G6-04 |
| La pérdida del motor se descuenta dos veces en compresores y turbinas | `flowsheet_solver.py` (0,95) y `equipment_ports.utility_consumption` (0,85) | G6-01 |
| Calor de columnas, flashes y recipientes que no llega a la tabla de servicios | `compute_utilities_from_duties` | G1-06, G1-09, G3-06 |
| Servicio elegido por temperatura media: agua a 30 °C para enfriar a 4 °C, o vapor más frío que el proceso | `equipment_ports.autoselect_heat_source` | G1-07, G4-06, G4-07, G5-11 |
| Constantes de equilibrio extrapoladas con ΔCp = 0 desde 298 K | `reactions_db.keq_vant_hoff` | G2-01, G2-02, G2-03 |
| Tamaños fijados a mano sin relación con la carga | `S` de los ejemplos | G1-22, G3-01, G4-10, G5-21, G6-14 |
| Energía cobrada dos veces: línea manual más servicio calculado | `opex_extras` de los ejemplos | G4-11, G5-12, G6-09, G6-11 |
| Los números de `ANALISIS_GRUPO1` a `GRUPO6` ya no se reproducen; cambian veredictos en los grupos 3 y 5 | `docs/` | G1-25, G2-23, G3-17, G4-33, G5-20, G6-27 |

## Qué significa «confirmado», y su límite

En los 166, el valor actual se reproduce con el fragmento del documento. En 27 de ellos el valor
**esperado** depende de una fuente leída solo en el extracto que mostró el buscador: nadie abrió el
documento y no hay página. Antes de corregir un ejemplo por uno de estos, hay que abrir la fuente:

G1-04, G1-17, G2-14, G3-11, G3-14, G3-16, G4-04, G4-08, G4-18, G4-19, G4-20, G4-21, G4-22, G4-25,
G4-26, G4-30, G4-31, G5-06, G5-09, G5-16, G5-18, G5-23, G5-25, G6-18, G6-20, G6-21 y G6-24.

Los demás se apoyan en cálculo independiente (balances, IF97, CoolProp, `thermo`), en datos de NIST o
del DOE abiertos en la sesión, o en una contradicción interna del repo. Algunos citan además extractos
como apoyo. Cada documento detalla sus fuentes.

**Precio del metanol.** G1-04 compara los 1 100 USD/t con el precio medio realizado de Methanex en 2024
(355 USD/t). El grupo 3 vio precios publicados para julio de 2026 de entre 525 y 1 480 USD/t según la
región, y ahí 1 100 cabe. Las dos cosas pueden ser ciertas: el resultado depende del año base, y
el perfil del repo es `PE_2024`. Falta decidir el año y abrir la fuente.

## Verificación de la auditoría

La sesión principal extrajo los fragmentos de los seis documentos y los volvió a ejecutar en
procesos nuevos: ninguno falló. En los grupos 2 y 4 comparó además la salida con la escrita, y
coincide. No se volvieron a abrir las fuentes externas.

## Orden sugerido

1. Los defectos de código que afectan a muchos ejemplos: consumibles, motor doble y calor sin
   servicio. Mueven goldens económicos.
2. Un aviso del solver para corrientes sin fase cuya temperatura no corresponde a un líquido, y
   después los datos de esos ejemplos.
3. Los datos que distorsionan un solo ejemplo: el área de E-103 en `industrial` (215,9 de 244,1 M USD
   de ISBL), la gasolina a 0 USD/t de `talara` y las salidas cruzadas de `solvent_rec`.
4. Las constantes de equilibrio, con fuente.

El solver y los ejemplos los tocan hoy otras sesiones (PR #192, #194 a #198). Conviene mergear eso
primero y volver a correr los fragmentos antes de corregir.
