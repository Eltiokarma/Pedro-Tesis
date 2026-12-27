# D18 — Constante de equilibrio con ΔCp

Resuelve QUI-01, QUI-11 y NC-19 de la
[auditoría de ejemplos](auditoria_ejemplos_2026-12/QUIMICA.md). Medido el
2026-12-26 sobre `main` `3769679`.

## Qué estaba mal

`Reaction.keq_vant_hoff` usaba ln K = A + B/T. Esa recta es exacta a 298 K y
supone ΔCp = 0, pero los reactores la aplicaban a 525–1 100 K. El calor de
reacción sí llevaba ΔCp, así que K y ΔH no concordaban.

## Método

    ln K(T) = A + B/T + (1/R)·[∫ΔCp/T dT − (1/T)·∫ΔCp dT]     (298,15 K → T)

- Los Cp son los de gas de `thermo_db`, los mismos de `dh_rxn_kJ_mol`. Se
  integran de forma exacta (polinomio o Shomate por tramos). Cuando toda la
  reacción es gas, ΔH(T) usa la misma integral y por eso se cumple
  dlnK/dT = ΔH/(R·T²). Una prueba lo comprueba con diferencias finitas en 13
  reacciones y de 350 a 1 900 K (tolerancia relativa 10⁻⁵).
- **Sin doble corrección.** Solo se corrige si B = −ΔH°298/R y A + B/298,15 da
  ΔG°298, con 0,1 kJ/mol de holgura. Todas las reacciones del catálogo que
  tienen A y B cumplen: ninguna está ajustada cerca de su T de trabajo. Una
  recta ajustada a otra temperatura no se toca.
- **Fases.** Si alguna especie no es gas, K queda como estaba: R007, R008,
  R017 a R021 y R026.
- **Cp que falta.** K queda como estaba en R006 (falta SO₃) y R028 (faltan Cl₂
  y HCl).
- **Cp fuera de rango.** Se retiene en el valor del límite, igual que los Cp
  condensados de D3.3. Casi todos llegan a 1 500 K. Antes ΔH(T) extrapolaba el
  polinomio.
- En los tres últimos casos, el reactor que usa esa K emite `[W-KEQ]`.

## K antes y después

Referencia: Shomate de NIST WebBook [F8.2-1] donde la auditoría trae los
coeficientes. En las demás, «TRC» es el cálculo de la auditoría con `Hfg` y
`S0g` de `chemicals` y Cp `TRCIG` de `thermo`.

| Reacción | T (K) | K antes | K ahora | Referencia | Antes/ref. | Ahora/ref. |
|---|---:|---:|---:|---:|---:|---:|
| R003 reformado | 1 100 | 27,35 | 337,6 | 311,5 (NIST) | 0,088 | 1,08 |
| R002 WGS | 1 100 | 0,574 | 0,907 | 0,989 (NIST) | 0,58 | 0,92 |
| R002 WGS | 623,15 | 17,96 | 20,50 | 21,26 (NIST) | 0,84 | 0,96 |
| R004 amoníaco | 700 | 3,22·10⁻⁴ | 8,89·10⁻⁵ | 8,75·10⁻⁵ (NIST) | 3,7 | 1,02 |
| R011 etano | 1 100 | 0,697 | 1,874 | 1,75 (NIST), 1,76 (TRC) | 0,40 | 1,07 |
| R005 metanol | 525,15 | 3,51·10⁻³ | 1,87·10⁻³ | 1,80·10⁻³ (NC-19) | 1,9 | 1,04 |
| R012 propano | 870 | 0,150 | 0,283 | 0,281 (TRC) | 0,53 | 1,01 |
| R013 reformado seco | 1 100 | 47,7 | 372 | 315 (NIST) | 0,15 | 1,18 |
| R014 DME | 550 | 1,91·10⁻⁵ | 6,19·10⁻⁶ | 5,43·10⁻⁶ (TRC) | 3,5 | 1,14 |
| R015 etanol | 550 | 4,71·10⁻³ | 4,02·10⁻³ | 4,32·10⁻³ (TRC) | 1,09 | 0,93 |
| R010 etileno + H₂ | 600 | 3,52·10⁵ | 2,33·10⁵ | 2,43·10⁵ (TRC) | 1,45 | 0,96 |
| R016 etilbenceno | 650 | 62,7 | 66,9 | 73,4 (TRC) | 0,85 | 0,91 |
| R009 combustión de H₂ | 1 500 | 1,59·10¹² | 2,65·10¹¹ | 2,75·10¹¹ (TRC) | 5,8 | 0,96 |
| R001 combustión de CH₄ | 1 500 | 4,83·10²⁷ | 6,41·10²⁷ | 6,90·10²⁷ (TRC) | 0,70 | 0,93 |
| R006 SO₂ (sin corregir) | 770 | 4 010 | 4 010 | 3 786 (TRC) | 1,06 | 1,06 |

**El 8 % que queda en R003 y R002 viene del Cp del CO.** El polinomio del repo
da 35,15 J/(mol·K) a 1 100 K y la tabla de NIST, 33,73. Sumado hasta 1 100 K
cambia ln K en 0,077; todo lo demás junto, menos de 0,01. En R013 pesa doble,
porque forma dos CO. No se cambió ese polinomio: movería la entalpía de todas
las corrientes con CO, que es otra decisión.

## Efecto en los ejemplos

| Ejemplo | Magnitud | Antes | Ahora | Referencia |
|---|---|---:|---:|---:|
| `smr_eq` | Conversión de CH₄ | 48,6 % | 75,7 % | 75,0 % |
| `smr_eq` | CH₄ en gas seco | 19,2 % molar | 6,8 % molar | 7,0 % |
| `smr_eq` | H₂ | 210 t/a | 324 t/a | 323 t/a |
| `haber_rec` | NH₃ a la salida del reactor | 40,8 % molar | 29,6 % molar | ver nota |
| `ethane_pfr` | Conversión de etano | 50,8 % | 69,3 % | 68,2 % |
| `ethylene_crk` | Conversión de etano | 50,8 % | 69,5 % | 68,3–68,4 % |
| `industrial` | Conversión de CO por paso | 79,8 % | 71,4 % | 71,2 % (gas ideal) |

Nota: el 29,9 % de la auditoría corresponde a la entrada vieja. Con el reciclo
nuevo, la composición de salida reproduce la K de NIST con un 2 % de
diferencia.

| Ejemplo | Duty de R-101 (kW) | ISBL (M USD) | NPV (M USD) | Veredicto | Estado |
|---|---:|---:|---:|---|---|
| `smr_eq` | 292,7 → 408,1 | 9,56 | −24,44 → −24,12 | INVIABLE | warning |
| `haber_rec` | −82,4 → −82,4 | 13,48 | −32,01 → −31,98 | INVIABLE | warning |
| `ethane_pfr` | 106,2 → 134,1 | 6,22 | −17,68 → −17,72 | INVIABLE | ok |
| `ethylene_crk` | 93,8 → 122,1 | 6,48 | −17,36 → −16,60 | INVIABLE | ok |
| `industrial` | −4 452 → −4 343 | 244,1 → 419,2 | −283,1 → −653,9 | INVIABLE | warning |

Ningún ejemplo cambia de veredicto ni de estado. Los otros 61 no mueven ni un
caudal, duty o costo.

**El salto de `industrial` no es químico.** Con más gas sin convertir, el H₂ a
la salida del reactor pasa de 4,8 a 5,5 % en masa y cruza el umbral de 5 % de
`suggested_material`, que a más de 50 bar pasa de acero al carbono a SS304. El
cambio cae sobre E-103, que se cuesta con 31 583 m² por el error de datos TAM-01.
Con E-103 en 125 m² (la corrección que propone la auditoría), el NPV pasa de
111,5 a 108,2 M USD y el veredicto sigue VIABLE.

### Datos rehechos

- **`smr_eq`, S-syngas.** Masa y composición estaban fijadas con la K vieja y
  V-101 dejaba de cerrar (hasta 53 % en CH₄). Ahora son las de S-syngas-hot sin
  el agua: de 1 783 a 2 195,5 t/a. El condensado baja de 2 587 a 2 174,5 t/a.
- **`haber_rec`, S-gases.** La composición estaba fijada y V-101 no cerraba
  (hasta 22 %). Se resolvió el estado estacionario: H y N del gas fresco iguales
  a los del producto más la purga, con el reactor en equilibrio. NH₃ pasa de
  49,6 a 29,9 % en masa. No se tocó ningún caudal: las 950 t/a de NH₃ siguen
  siendo alcanzables porque el reciclo entra con menos NH₃.

## Aviso de conversión sobre el equilibrio (QUI-11)

En modo `stoich` el motor compara la conversión declarada con la de equilibrio y
emite `[W-XEQ]` si la pasa en más de un punto. No cambia la conversión ni el
estado: va en `awareness_warnings`, el canal de los avisos de conciencia.

Solo juzga si los datos valen: reacción reversible con K, toda en gas, T dentro
del rango del catálogo y presión hasta 30 bar, el límite de gas ideal que declara
`data/reactions_db.md`. Si K va sin ΔCp, solo acepta la del catálogo y lo dice.

| Ejemplo | Reactor | Declarada | Equilibrio |
|---|---|---:|---:|
| `sulfuric` | R-101, R006 a 770 K y 1,2 bar | 95 % del O₂ (94,4 % del SO₂) | 90,4 % |
| `talara` | R-SMR, R003 a 1 123 K y 20 bar | 90 % del CH₄ | 85,4 % |
| `talara` | R-WGS, R002 a 623 K y 20 bar | 98 % del CO | 88,4 % |

Los dos de `talara` no estaban en la auditoría. En R-SMR se comprobó que resolver
R003 y R002 juntas tampoco llega: 85,0 %. Los demás ejemplos en modo `stoich` no
avisan.

## Pendiente

1. ~~Cp del CO según NIST~~: hecho en D18.2 (`D18_2_CP_CO.md`). Las cifras de este
   documento son las de antes de ese cambio.
2. Cp de gas de SO₃, Cl₂ y HCl para corregir R006 y R028.
3. Fugacidades: K es de gas ideal. A 200 bar la auditoría da 32,3 % de NH₃ con
   Peng-Robinson contra 29,9 % ideal, y en `industrial` 76,9 contra 71,2 %. Por
   eso `[W-XEQ]` no juzga `ammonia`, `methanol` ni otros sobre 30 bar.
4. V-101 de `haber_rec` sigue con NH₃ sobresaturado en el gas (D3.6).
5. `sulfuric` y `talara` declaran conversiones que un paso isotérmico no alcanza.
   Cambiarlas es decisión de Karma.
6. `ANALISIS_GRUPO2_REACTORES_SOLVER.md` conserva el «49 % de etano sin
   convertir», calculado con la K vieja; ahora queda 31 %.
7. La columna «Keq lit» de R003 a 800 K en `data/reactions_db.md` dice 1,36 y
   Shomate da 0,031. No la usa ningún cálculo.
