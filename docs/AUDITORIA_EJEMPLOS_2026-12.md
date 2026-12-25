# Auditoría de los 66 ejemplos (diciembre de 2026): resumen

**Fecha:** 2026-12-25 · **Commit base:** `eda2553` · Solo documentos: no se
corrigió código ni ejemplos.

Los 66 ejemplos resuelven y sus balances de masa cierran. Lo que falla está
después: precios, servicios, tamaños fijados a mano y separaciones o
equilibrios que el proceso real no permite. **Hoy no conviene usar los
veredictos VIABLE o INVIABLE de los ejemplos como resultado económico.**

## 1. Alcance y conteo

Los seis `ANALISIS_GRUPO*` son de julio y cubren 40 ejemplos. Los otros 26 se
repartieron entre los mismos grupos, 11 ejemplos por grupo.

| Documento | Ejemplos | Alta | Media | Baja | Confirmados | No confirmados |
|---|---:|---:|---:|---:|---:|---:|
| [Grupo 1](AUDITORIA_EJEMPLOS_2026-12_G1.md) | 11 | 6 | 9 | 5 | 20 | 9 |
| [Grupo 2](AUDITORIA_EJEMPLOS_2026-12_G2.md) | 11 | 5 | 8 | 5 | 18 | 7 |
| [Grupo 3](AUDITORIA_EJEMPLOS_2026-12_G3.md) | 11 | 7 | 12 | 4 | 23 | 11 |
| [Grupo 4](AUDITORIA_EJEMPLOS_2026-12_G4.md) | 11 | 6 | 13 | 4 | 23 | 10 |
| [Grupo 5](AUDITORIA_EJEMPLOS_2026-12_G5.md) | 11 | 5 | 13 | 5 | 23 | 9 |
| [Grupo 6](AUDITORIA_EJEMPLOS_2026-12_G6.md) | 11 | 5 | 11 | 6 | 22 | 8 |
| **Total** | **66** | **34** | **66** | **29** | **129** | **54** |

Los 129 no son 129 problemas distintos: la sección 3 agrupa los que comparten
causa. La gravedad la asignó cada grupo por separado, así que un mismo defecto
puede figurar como alta en uno y media en otro.

## 2. Cómo se verificó

- **Segunda corrida.** Aparte de la de cada grupo, los 129 fragmentos de
  reproducción se extrajeron de los documentos y se corrieron en un checkout
  limpio de `eda2553`: 128 dan la salida escrita, y G2-18 difiere solo en el
  orden en que se imprime un diccionario. Son 129 fragmentos y 129 hallazgos
  por coincidencia: algunos hallazgos comparten fragmento y otros fragmentos
  sustentan comprobaciones o dudas.
- **Contraste por otra vía** de algunos de más impacto:
  - G2-01: las constantes de equilibrio, recalculadas con el Cp(T) de la
    biblioteca `thermo`, dan 317 (reformado, 1 100 K), 0,993 (WGS, 1 100 K),
    1,94 (etano, 1 100 K) y 7,7·10⁻⁵ (NH₃, 700 K). El informe da 311, 0,989,
    1,75 y 8,75·10⁻⁵; el motor usa 27,4, 0,574, 0,697 y 3,22·10⁻⁴.
  - G3-01: `git show 0622bc8^:data/examples/talara.json` tiene la gasolina a
    1 100 USD/t y el flexigas a 80; hoy ambos valen 0.
  - G4-01, G3-17 y G6-13: `categorize_opex` no tiene rama para «Consumables».
    Afecta a 26 ejemplos.
  - G3-03 y G4-05: composición de las corrientes y nombres de equipo leídos
    directamente.
- **Límite.** Reproducir la salida prueba el valor actual, no el esperado. Este
  último vale lo que valga la fuente que cita cada hallazgo; los que dependen
  de un supuesto (U de intercambio, L/D) lo dicen.
- **Fuentes externas abiertas:** NIST WebBook y documentos del DOE en
  energy.gov. Turton, Perry y Ullmann no se abrieron y no se usan como fuente.

## 3. Causas compartidas

Arreglar una de estas corrige varios ejemplos a la vez.

| Causa | Dónde | Hallazgos |
|---|---|---|
| Los `opex_extras` «Consumables» se descartan sin aviso | `flowsheet_export.categorize_opex` | G3-17, G4-01, G6-13 |
| Calor retirado o aportado que nadie paga: columnas, recipientes e interenfriadores | `compute_utilities_from_duties` | G1-04, G2-02, G2-03, G2-15, G3-05, G3-21, G3-22, G5-08, G5-14 |
| El servicio se elige por la temperatura media, no por la de salida: vapor más frío que el proceso y hornos cobrados como vapor | `autoselect_heat_source` | G1-07, G2-06, G3-11, G3-12, G5-09 |
| El factor de integración 0,40 descuenta el 60 % del servicio aunque no haya calor que integrar | `econ_defaults.py`, `compute_utilities_from_duties` | G1-09, G2-05, G6-10; ver también G3-18 |
| Los aerorrefrigerantes pagan agua de enfriamiento | servicios de `Heat exch. — air cooler` | G1-10, G3-15, G5-19, G6-12 |
| Servicio cobrado dos veces: por `opex_extras` y por el duty | datos de los ejemplos | G2-11, G3-16, G4-13, G4-15, G5-06, G5-07, G6-01, G6-06, G6-12 |
| Tamaños fijados (`S_locked`) sin relación con la carga | datos de los ejemplos | G1-11, G3-04, G3-10, G3-14, G4-16, G4-17, G5-18, G6-02, G6-05 |
| Equipos con costo cero | sizer proceso-proceso (G3-18, G5-11); `eq_type` con guion en vez de raya (G4-05) | G3-18, G4-05, G5-11 |
| Precio cero o incoherente entre ejemplos | datos de los ejemplos | G1-05, G1-06, G2-14, G3-01, G3-07, G3-19, G4-10, G6-16 |
| La K de equilibrio supone ΔCp = 0 | `reactions_db.keq_vant_hoff` | G2-01 |
| El factor de presión se congela en 140 barg | `equipment_costs.bare_module_cost` | G5-04 |
| Fluidos supercríticos evaluados como líquido | entalpía de corrientes | G5-01, G5-02 |

G1-06 y G3-19 son el mismo hallazgo: el precio del metanol. Lo demás son
defectos propios de cada ejemplo.

## 4. Por dónde empezar (propuesta, decide Karma)

1. **Consumibles** (G4-01): es una rama que falta en una función y mueve 26
   ejemplos. Antes conviene revisar el dato de `hno3`: declara 2,1 de los
   3,9 M USD/a de consumibles de todo el catálogo, por un consumo de
   catalizador Pt-Rh que figura como dudoso entre los no confirmados del grupo 3.
2. **Datos sueltos y claros:** precios de `talara` (G3-01), salidas cruzadas de
   `solvent_rec` (G3-03), guiones de `salt_crystal` (G4-05) y vapor de `desal`
   (G6-01).
3. **K de equilibrio** (G2-01): mueve composiciones, reciclos y duties de
   `smr_eq`, `ethane_pfr` y `haber_rec`.
4. **Servicios:** temperatura de salida, calor sin cobrar y factor 0,40. Van
   después del PR #194, que toca la misma función.
5. **Tamaños fijados:** requieren decidir si los ejemplos se llevan a escala
   real o si se libera S. El PR #192 los excluye a propósito.

**Lo primero por verificar con el libro en la mano:** el factor de presión de
los hornos (N1 del grupo 1). Salta de 1,00 a 1,36 apenas se pasa de 1 atm. Si
los coeficientes están mal copiados de Turton, tabla A.2, cambia el costo de
todo horno a presión.

## 5. Lo que no se revisó

Precios contra el mercado, correlaciones de costo contra Turton y Sinnott, mano
de obra, hidráulica de columnas, tiempos de residencia en general y el efecto
conjunto de los PR #192, #194, #195 y #197. Cada documento detalla lo suyo. Los
VPN «corregidos» que aparecen cambian una sola cosa por vez y no se suman.
