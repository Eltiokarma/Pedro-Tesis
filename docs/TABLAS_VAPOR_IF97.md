# Tablas de vapor IAPWS-IF97 (tarea A1)

Estado al 2026-12-15. Módulo `steam_tables.py`, evidencia en
`gate_steam_tables.py` → `outputs/steam_tables_gate.json`, pruebas en
`tests/test_steam_tables.py`. Desde la tarea A2 el solver lo usa para el
vapor de agua pura: ver `docs/A2_IF97_SOLVER.md`.

## Fuente

- IAPWS R7-97(2012), *Revised Release on the IAPWS Industrial Formulation
  1997 for the Thermodynamic Properties of Water and Steam*.
  <https://iapws.org/technical-guidance/release/IF97-Rev>
- PDF descargado el 2026-12-15 desde
  `https://iapws.org/technical-guidance/release/IF97-Rev.download`,
  sha256 `c92f887e989cbf074af1fa982083dc54195d57691eab4fbc950ef6098d4cf1f4`.
- Ecuaciones usadas: Ec. (1) (R = 0.461526 kJ/(kg K)); Ecs. (5) y (6) con
  Tabla 1 (frontera B23); Ec. (7) con Tablas 2 y 3 (región 1); Ecs. (15) a
  (17) con Tablas 10, 11 y 12 (región 2); Ecs. (29) a (31) con Tabla 34
  (región 4).
- Los coeficientes se extrajeron del texto del PDF oficial (los exponentes
  negativos están en fuente Symbol y se recuperaron con PyMuPDF; ver
  «Procedimiento» abajo). No se ajustó ningún coeficiente.

## Dominio

| Región | Temperatura | Presión |
|---|---|---|
| 1 (líquido) | 273.15 K ≤ T ≤ 623.15 K | p_sat(T) ≤ p ≤ 100 MPa |
| 2 (vapor) | 273.15 K ≤ T ≤ 623.15 K | 0 < p ≤ p_sat(T) |
| 2 (vapor) | 623.15 K < T ≤ 863.15 K | 0 < p ≤ p_B23(T) |
| 2 (vapor) | 863.15 K < T ≤ 1073.15 K | 0 < p ≤ 100 MPa |
| 4 (saturación) | 273.15 K ≤ T ≤ 623.15 K | 611.213 Pa ≤ p ≤ 16.529 MPa |

Fuera de esto (regiones 3 y 5, T < 273.15 K, p > 100 MPa, p ≤ 0, NaN, ∞,
booleanos o tipos no numéricos) se lanza `ValueError` con mensaje en
español. No se extrapola. La frontera B23 solo delimita el dominio.

Convención: sobre la línea de saturación exacta, `properties_pT` entrega
líquido (región 1). Los estados bifásicos se piden con `properties_px`,
`properties_ph` o `properties_ps`.

## API (unidades en el nombre)

- `saturation_pressure_MPa(T_K)`, `saturation_temperature_K(p_MPa)`.
- `region(p_MPa, T_K)` → 1 o 2.
- `properties_pT(p_MPa, T_K)` → `v_m3_kg`, `u_kJ_kg`, `h_kJ_kg`,
  `s_kJ_kg_K`, `cp_kJ_kg_K`, `w_m_s`, `region`.
- `saturation_properties(p_MPa=…)` o `(T_K=…)` → `hf/hg/hfg_kJ_kg`,
  `sf/sg_kJ_kg_K`, `vf/vg_m3_kg`, `uf/ug_kJ_kg`, `T_K`, `p_MPa`.
- `properties_px(p_MPa, x)`, `properties_ph(p_MPa, h_kJ_kg)`,
  `properties_ps(p_MPa, s_kJ_kg_K)` → `T_K`, `quality` (título; `None` en
  una sola fase), `region` (1, 2 o 4), `phase` y propiedades.
  `ph` y `ps` invierten las ecuaciones directas con `brentq`; no usan las
  ecuaciones inversas (backward) de IF97.
- `b23_pressure_MPa(T_K)`, `b23_temperature_K(p_MPa)`: solo frontera.

Cero de referencia: el de IF97 (u = s = 0 del líquido saturado en el punto
triple). **No coincide** con el cero de `stream_enthalpy` (líquido a 25 °C);
A2 lo traslada con un desfase constante, H_REF = h_f,IF97(25 °C) =
104,838 kJ/kg (`docs/A2_IF97_SOLVER.md`).

## Comprobaciones y clasificación

Clasificación según `docs/VERIFICACION_SOLVER_TRANSITORIO.md`.

| Comprobación | Clasificación | Criterio | Resultado |
|---|---|---|---|
| Tablas 5 (región 1) y 15 (región 2): v, h, u, s, cp, w en 6 puntos | Reproducción publicada | redondeado a 9 cifras, idéntico | 36/36 |
| Tabla 35 (p_sat) y Tabla 36 (T_sat) | Reproducción publicada | idem | 6/6 |
| Punto de verificación de B23, Ecs. (5) y (6) | Reproducción publicada | idem | 2/2 |
| Paquete `iapws` 1.5.5 (PyPI): 225 puntos región 1, 240 región 2, 200 de saturación | Comparación ejecutada entre dos implementaciones de la misma norma (no entre simuladores) | diferencia relativa ≤ 1e-9 en v, h, s, cp | máx. 7.6e-11 (h región 1 cerca del punto triple, donde h ≈ 0) |
| h = u + p·v | Caso límite analítico (identidad) | relativa ≤ 1e-12 | máx. 4.2e-16 |
| cp frente a ∂h/∂T numérica (diferencia central, 1e-3 K) | Caso límite analítico | relativa ≤ 1e-6 | máx. 1.2e-9 |
| Ida y vuelta T → h → T y T → s → T | Caso límite analítico | relativa ≤ 1e-9 | máx. 1.9e-15 |
| T_sat(p_sat(T)) = T | Caso límite analítico; la norma declara las Ecs. (30) y (31) «completamente consistentes» | relativa ≤ 1e-9 | máx. 5.3e-15 |

En total se cotejaron 44 valores publicados contra la fuente primaria
accesible; los 44 coinciden en las 9 cifras publicadas. El cotejo con
`iapws` solo corre si el paquete está instalado (no está en
`requirements.txt`, y CI no lo instala); el JSON registra
`comparison_with_iapws_package_executed`. Sin él, el gate sigue exigiendo
las tablas oficiales y las identidades.

Prueba adicional: fracción de revaporizado de condensado saturado a 1 MPa
que se expande a 0.1 MPa, por balance de entalpía,
f = (762.683 − 417.436) / 2257.51 = 0.15293, coincide con el título que
devuelve `properties_ph(0.1, hf(1 MPa))`.

## Desvío del modelo actual frente a IF97 (informativo, sin umbral)

Modelo actual del solver: `thermo_db.vapor_pressure_bar("water", T_C)`
(Antoine), `steam_expander.saturation_temperature_C(p_bar)` (inversión de
esa curva) y `stream_enthalpy.specific_enthalpy_kJ_kg` (Cp del líquido,
Cp de gas ideal y desfase de referencia por entalpías de formación). Se
comparan diferencias, no entalpías absolutas: h_fg y Δh sensible del
líquido de 25 °C a T_sat, ambas evaluadas a la T_sat de IF97.

| p [bar] | T_sat IF97 [°C] | Δp_sat [%] | ΔT_sat [K] | h_fg IF97 [kJ/kg] | h_fg modelo [kJ/kg] | Δh_fg [%] | Δh líquido [%] |
|---|---|---|---|---|---|---|---|
| 1 | 99.61 | -0.36 | +0.102 | 2257.5 | 2270.9 | +0.59 | -0.13 |
| 2 | 120.21 | -0.38 | +0.122 | 2201.6 | 2223.1 | +0.98 | -0.13 |
| 3 | 133.53 | -0.33 | +0.114 | 2163.4 | 2191.9 | +1.32 | -0.13 |
| 5 | 151.84 | -0.21 | +0.077 | 2107.9 | 2148.7 | +1.93 | -0.13 |
| 7 | 164.95 | -0.09 | +0.035 | 2065.6 | 2117.4 | +2.51 | -0.14 |
| 10 | 179.89 | +0.06 | -0.025 | 2014.4 | 2081.2 | +3.31 | -0.16 |
| 15 | 198.30 | +0.23 | -0.107 | 1946.3 | 2035.7 | +4.59 | -0.17 |
| 20 | 212.38 | +0.33 | -0.167 | 1889.8 | 1999.9 | +5.83 | -0.18 |
| 25 | 223.96 | +0.39 | -0.207 | 1840.1 | 1969.8 | +7.05 | -0.18 |
| 30 | 233.86 | +0.42 | -0.231 | 1794.9 | 1943.3 | +8.27 | -0.17 |
| 35 | 242.56 | +0.42 | -0.240 | 1753.0 | 1919.5 | +9.50 | -0.15 |
| 40 | 250.36 | +0.40 | -0.238 | 1713.5 | 1897.5 | +10.74 | -0.14 |

Lectura: la curva de saturación (Antoine) y el calor sensible del líquido
son buenos (≤ 0.42 % en presión, ≤ 0.24 K, ≤ 0.18 % en Δh). El calor
latente es el problema: el modelo trata el vapor como gas ideal, sin
desviación por presión, y sobrestima h_fg desde +0.6 % a 1 bar hasta
+10.7 % a 40 bar. Para lazos de vapor de planta (5 a 40 bar) eso pesa en
calderas, condensadores, trampas y revaporizado: es la razón concreta de A2.

## Procedimiento de transcripción

`pdftotext` pierde los exponentes negativos (fuente Symbol, caracteres de
uso privado U+F02D, U+F030…). Se extrajeron las palabras con PyMuPDF,
mapeando U+F0xx → ASCII y asignando cada exponente a la fila de su altura;
los coeficientes resultantes reproducen las 44 cifras publicadas sin
ajuste. PyMuPDF solo se usó como herramienta de extracción fuera del
repositorio; no es dependencia.

Nota de independencia: el encargo pedía que la referencia (gate y pruebas)
la transcribiera un agente distinto del implementador. En esta sesión no
había herramienta para lanzar subagentes, de modo que un solo agente hizo
ambos papeles. La independencia que queda es la de los datos: los valores
esperados se copiaron de las tablas de verificación (5, 15, 35, 36 y B23),
que son distintas de las tablas de coeficientes (1, 2, 10, 11, 34), y el
cotejo con `iapws` es una segunda implementación escrita por terceros.

## Qué falta

- Región 3 (líquido y vapor densos cerca del punto crítico, T entre 623.15
  y 863.15 K por encima de B23) y la saturación de 623.15 K a 647.096 K.
- Región 5 (1073.15 K a 2273.15 K, p ≤ 50 MPa).
- Ecuaciones inversas oficiales de IF97 (se usa inversión numérica).
- Propiedades de transporte (viscosidad, conductividad: otras normas IAPWS).
- Conexión al solver: hecha para el vapor de agua pura en A2
  (`docs/A2_IF97_SOLVER.md`); el líquido de agua pura sigue por Cp.
