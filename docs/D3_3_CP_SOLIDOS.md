# D3.3 — Cp con fuente para la cal viva (CaO) y el oleato de sodio

**Fecha:** 2026-12-24 · **Tarea:** D3.3 del `docs/ROADMAP.md` · **Base:**
`main` en 520ef6b. Viene de `docs/D3_EJEMPLOS_WARNING.md`, donde `cement` y
`soap` quedaban en `warning` porque el Cp de `quicklime` y de
`sodium_oleate` no tenía fuente.

## Qué había

Los dos componentes existían solo en `components.py`, el catálogo calórico
simple. Su Cp era:

| Componente | Cp antes | De dónde salía |
|---|---|---|
| `quicklime` (CaO) | 0,750 kJ/kg·K constante | sin cita; coincide con el Cp del CaO a 25 °C, pero no sube con T |
| `sodium_oleate` | 2,0 + 0,002·T(°C) kJ/kg·K | «correlación de cribado» sin fuente |

Como no estaban en `thermo_db`, el auditor de consistencia
(`flowsheet_consistency_audit.py`, detector de pseudocomponentes) los
marcaba con el aviso `property_model` («usa propiedades calóricas
aproximadas de components»), de severidad `warning`.

## Qué se hizo

Se siguió el formato que el repo ya usa para un sólido con Cp variable y
fuente, el del carbono (grafito): una entrada mínima en
`data/thermo_db.md` (CAS, fórmula, MW y una nota, sin Antoine ni ΔH_f) y
el Cp en `data/caloric_condensed.json` como suma de potencias de T(K), en
kJ/kg·K, con su rango de validez y su fuente. Las entradas de
`components.py` no se tocaron (quedan como respaldo del catálogo simple).
La MW de las dos entradas nuevas es la de `components.py` (56,08 y 304,44
g/mol), para no mover la estequiometría másica de las reacciones.

### CaO: ecuación de Shomate de NIST

- Fuente: NIST Chemistry WebBook SRD69, fase sólida del óxido de calcio,
  ajuste de Shomate de Chase (1998, NIST-JANAF), 298 a 3200 K:
  <https://webbook.nist.gov/cgi/cbook.cgi?ID=C1305788&Mask=2>.
- Coeficientes (J/mol·K, t = T/1000): A = 49,95403; B = 4,887916;
  C = −0,352056; D = 0,046187; E = −0,825097.
- La forma de Shomate (A + Bt + Ct² + Dt³ + E/t²) se reescribe **exacta**
  en potencias de T (exponentes 0, 1, 2, 3 y −2) dividiendo por la MW. El
  JSON guarda además los coeficientes originales, y la prueba verifica que
  las potencias los reproducen con error relativo < 1e-12.
- Verificación: 42,09 J/mol·K a 298 K y 63,42 a 3200 K, como la tabla de
  la WebBook; 53,71 a 1000 K frente a 53,735 de la tabla JANAF Ca-029
  (diferencia de 0,05 %, propia del ajuste). El CRC Handbook (vía la
  biblioteca `chemicals`) da 42,0 a 298 K.
- La entalpía sensible (integral analítica de las potencias) coincide con
  la forma integrada H − H₂₉₈ de la WebBook con error relativo < 1e-9.

| T | Cp antes | Cp ahora |
|---|---|---|
| 25 °C | 0,750 | 0,751 kJ/kg·K |
| 200 °C | 0,750 | 0,865 |
| 900 °C | 0,750 | 0,975 |

### Oleato de sodio: método de estimación (no hay dato medido)

No se encontró un Cp medido del oleato de sodio anhidro (se buscó en la
literatura de calorimetría de jabones y en las tablas que trae la
biblioteca `chemicals`, sin resultado). Se usa un **método de estimación
publicado**, y el dato se declara como estimado, no como experimental:

- Método: variable de similitud de Laštovka, Fulem, Becerra y Shaw para
  sólidos orgánicos. Coeficientes: V. Laštovka, M. Fulem, M. Becerra,
  J. M. Shaw, *Fluid Phase Equilibria* 268 (2008) 134-141,
  doi:10.1016/j.fluid.2008.03.018; fundamento: V. Laštovka, N. Sallamie,
  J. M. Shaw, *Fluid Phase Equilibria* 268 (2008) 51-60. Se eligió frente
  a Kopp o Hurst-Harrison porque depende de T y lo recomiendan sus autores
  para MW sobre 200 g/mol.
- Variable de similitud: α = 54 átomos / 304,44 g/mol = 0,17737 mol/g.
- El término de Einstein, x²eˣ/(eˣ−1)² con x = θ/T, se desarrolla como
  1 − x²/12 + x⁴/240 − x⁶/6048 (serie de Bernoulli). Sobre 250 K el error
  relativo de truncación es < 1e-6, así que la ecuación cabe en el
  formato de potencias sin ajustar nada. La prueba compara con la
  ecuación cerrada y con `chemicals.heat_capacity.Lastovka_solid`.
- Rango declarado: 0 a 100 °C (273,15 a 373,15 K). El tope queda por
  debajo de la primera transición reportada del oleato de sodio anhidro,
  hacia 135 °C (estudios clásicos de los jabones de sodio anhidros, p. ej.
  Vold, *J. Am. Chem. Soc.* 1941). El método no vale pasada una
  transición de fase.
- **Incertidumbre.** El sodio no está entre los elementos con que se
  entrenó el método (C, H, N, O, S). Para medirla se aplicó el mismo
  método a compuestos cercanos con Cp sólido en el CRC Handbook (tabla
  «Standard Thermodynamic Properties of Chemical Substances», vía
  `chemicals`), a 298,15 K:

  | Compuesto | CRC (J/mol·K) | Laštovka | Desvío |
  |---|---|---|---|
  | acetato de sodio | 79,9 | 74,0 | −7 % |
  | ácido esteárico | 501,5 | 450,0 | −10 % |
  | ácido palmítico | 460,7 | 402,9 | −13 % |
  | ácido mirístico | 432,0 | 355,8 | −18 % |
  | ácido láurico | 404,3 | 308,7 | −24 % |

  El método tiende a dar valores bajos en estas moléculas. Hay que leer el
  Cp del oleato como probablemente bajo, en 10 a 25 %. Ese número sale de
  esta comparación propia: no es una incertidumbre publicada del método.

| T | Cp antes (sin fuente) | Cp ahora (estimado) |
|---|---|---|
| 25 °C | 2,050 | 1,468 kJ/kg·K |
| 80 °C | 2,160 | 1,705 |
| 100 °C | 2,200 | 1,792 |

Además, el valor es del jabón anhidro y cristalino. En el ejemplo `soap`
el jabón sale a 80 °C mezclado con agua y glicerina, y la mezcla se trata
como ideal (Cp ponderado por masa, sin Cp de exceso). Ese límite ya
estaba y no cambia.

### Fuera del rango: límite y aviso

Antes, fuera del rango de un sólido de `caloric_condensed.json`,
`thermo_db` devolvía `None` (el solver caía en silencio al Cp de
`components.py`) y la entalpía quedaba sin resolver. Ahora:

- `thermo_db.ComponentThermo.cp_J_mol_K` y `stream_enthalpy._integral_cp`
  usan el **Cp del límite** fuera del rango. La correlación nunca se
  evalúa fuera de su rango y la entalpía sigue continua.
- El auditor agrega un aviso `property_range` (severidad `warning`) en
  cada corriente con un componente fuera de rango, por ejemplo: «S-frio:
  'quicklime' a 10.0 °C está fuera del rango de validez de su Cp (24.9 a
  2926.8 °C); se usa el Cp del límite (24.9 °C), sin extrapolar.»
- La regla vale para todo sólido de ese archivo, incluido el carbono
  (250 a 3000 K). Ningún ejemplo queda fuera de rango, así que ningún
  golden se movió por esto.

### Qué pasa con los avisos

- `quicklime` ya no recibe el aviso `property_model`, porque ahora tiene
  un Cp medido con fuente (NIST). Tampoco recibe un `info`: no se agregó a
  `material_pseudo_allowed` (`data/pseudo_components.json`).
- `sodium_oleate` **conserva** un aviso `property_model` de severidad
  `warning`, por decisión de Karma (ver la sección siguiente): su Cp ya
  tiene fuente, pero es una estimación y probablemente baja.
- `limestone` (CaCO₃) y `soap` siguen exactamente como estaban: `info`
  por estar en `material_pseudo_allowed`. Su Cp no cambió (0,840 kJ/kg·K
  constante para la caliza, sin fuente). **Decidir si deben avisar igual
  que `quicklime` es de Karma** (tarea D3.5 y sección 8 del roadmap).
  No se tocó.
- No cambió ningún umbral.

### Cambio pedido por Karma (2026-12-24): el Cp estimado sigue avisando

La primera versión de este PR dejaba `soap` en `ok`. Karma pidió que el
ejemplo **conserve el aviso**, porque el Cp del oleato es estimado y
probablemente bajo. Se implementó así:

- La entrada de `sodium_oleate` en `data/caloric_condensed.json` lleva
  una marca de calidad del dato, `"data_quality": "estimated"`, y el texto
  del aviso en `"data_quality_warning"`. El CaO y el carbono no la llevan
  (dato medido).
- `thermo_db` carga la marca en `ComponentThermo.cp_condensed_quality` (y
  el texto en `cp_condensed_quality_warning`).
- El auditor (`_audit_condensed_cp_quality`, dentro del detector de
  pseudocomponentes) emite `property_model` / `warning` en cada corriente
  con un sólido cuyo Cp esté marcado como no medido. Es la misma
  categoría y severidad que tenía el aviso de Cp sin fuente. El código no
  nombra ningún componente: cualquier dato estimado que se agregue al
  archivo con esa marca avisará igual.
- El aviso, en `S-rxn` y en `S-soap`: «'sodium_oleate': Cp estimado, sin
  dato medido: correlación de Laštovka et al. (2008), por contribución de
  los átomos de la molécula (variable de similitud); el sodio está fuera
  de su set de entrenamiento y el valor es probablemente bajo en
  10–25 %.» El método reparte el Cp según los átomos (su variable de
  similitud es átomos por gramo), no por grupos funcionales, y el aviso lo
  dice así.
- El Cp numérico no cambia: el solver sigue usando el estimado de
  Laštovka.

## Goldens movidos

`export_examples.py` regeneró `_golden.json`. Con el código nuevo, el
archivo difiere del anterior **solo** en las claves `cement` y `soap`:

| Ejemplo | Campo | Antes | Después | Por qué |
|---|---|---|---|---|
| `cement` | `overall_status` | warning | **ok** | desaparecen los cuatro `property_model` de `quicklime`; era su única causa de `warning` |
| | `sum_duty` | 69,194 kW | 69,206 kW | el Cp del CaO sube con T: R-101 pasa de 65,05 a 67,48 kW, E-101 de −9,51 a −11,73 kW y E-101T de −1,90 a −2,10 kW |
| `soap` | `overall_status` | warning | warning | los dos `property_model` de `sodium_oleate` siguen, ahora con el texto del Cp estimado (cambio pedido por Karma) |
| | `sum_duty` | 3,072 kW | 2,139 kW | el Cp estimado es ~21 % menor a 80 °C: R-101 pasa de −1,06 a −1,99 kW |

Con el cambio pedido por Karma, el golden difiere de la primera versión
del PR solo en `soap.overall_status` (ok → warning); `sum_duty` y el resto
quedan igual.

Masas, composiciones, temperaturas, presiones e ISBL de los dos ejemplos
no cambian (los hashes del golden son los mismos). El barrido físico queda
en 64/64 con **7** ejemplos en `warning` (antes 8): `ethanol` y
`rxn_flash_col` (D3.1), `talara`, `glass` y `soap` (honestos),
`centrifuge` (D4) y `boiler_ft` (A2).

## Capturas

Informe del solver (`solver_report._build_dialog`, Qt offscreen,
`widget.grab()`), generadas con `tools/capturas_d3_3.py`. Para el «antes»
se usó `--raiz` sobre un checkout de `main`:

- `docs/capturas/d3_3_cement_informe_{light,dark}_{antes,despues}.png`
- `docs/capturas/d3_3_soap_informe_{light,dark}_{antes,despues}.png`

En `cement`, «Convergió con advertencias» pasa a «Convergió». En `soap`
el informe sigue diciendo «Convergió con advertencias» (el aviso del Cp
estimado se conserva), así que el antes y el después se ven iguales. El
contador de advertencias marca 0 en todas porque `_n_warn` no cuenta las
`consistency_warnings`, y por eso el texto del aviso no aparece en el
diálogo (es D3.4).

Hallazgo colateral: en tema oscuro, el cuerpo del informe se ve gris
claro, en el antes y en el después. El `QScrollArea` del cuerpo es
transparente y la aplicación no fija paleta global, así que asoma la
paleta por defecto de Qt. No se tocó aquí. Queda anotado para D3.4, que
ya trabaja ese diálogo.

## Pruebas

`tests/test_d3_3_cp_solidos.py`:

- Cp del CaO contra la WebBook a 298 K, 298,15 K y 3200 K (tolerancia del
  redondeo a 4 cifras), y contra JANAF a 1000 K (0,1 %).
- Las potencias reproducen los coeficientes de Shomate, y la entalpía
  coincide con la forma integrada de NIST.
- Cp del oleato contra la ecuación publicada de Laštovka y otros, y contra
  `chemicals` si está instalada.
- Fuera de rango: Cp del límite, entalpía continua, aviso
  `property_range` solo donde corresponde.
- No queda `property_model` para el CaO; el oleato conserva uno, de
  severidad `warning`, con el texto del Cp estimado.
- El aviso depende de la marca `data_quality` y no del nombre: sin la
  marca el oleato no avisa, y con ella avisa cualquier sólido.
- `limestone` y `soap` siguen en `info`.
