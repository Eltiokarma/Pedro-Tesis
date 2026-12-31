# D26.1 · Metanol a 355 USD/t

`methanol` e `industrial` vendían metanol a 1100 USD/t (PRE-02 de
`docs/auditoria_ejemplos_2026-12/PRECIOS.md`). Ahora usan **355 USD/t**, el
precio medio realizado por Methanex en 2024, mismo año base de los costos.

> **Antes de citarlo en la tesis hay que abrir el documento original y anotar
> la página.** La red de la sesión bloquea esos sitios: las cifras se leyeron
> el 2026-12-27 en extractos de un buscador, que coinciden entre sí.

| Referencia | USD/t | Dónde se publicó |
|---|---:|---|
| Precio realizado, 2024 (**usado**) | 355 | [Methanex, 4T 2024 (SEC, 6-K)](https://www.sec.gov/Archives/edgar/data/886977/000162828025003055/mdafsnotes_q42024.htm) |
| Precio de lista sin descuento, 2024 | 508 | el mismo documento |
| Precio realizado, 2023 | 333 | el mismo documento |
| Precio realizado, 2025 | 361 | [Methanex, 4T 2025](https://markets.financialcontent.com/concordmonitor/article/gnwcq-2026-3-5-methanex-reports-fourth-quarter-2025-results) |
| Precio realizado, 3T 2026 | 510 | [Methanex, 3T 2026](https://finviz.com/news/412258/methanex-reports-higher-earnings-and-cash-flows-in-third-quarter-2026) |

- **Realizado y no de lista:** el realizado es ingreso entre toneladas vendidas.
  Los contratos llevan descuento sobre la lista.
- **2024 y no 2026:** los costos de equipo están en 2024, y en 2026 el precio
  subió por la falta de suministro de Medio Oriente.

## Efecto

| Ejemplo | VPN a 1100 (M USD) | VPN a 355 (M USD) | Veredicto | Viable desde |
|---|---:|---:|---|---:|
| `methanol` | 9,09 | −21,24 | VIABLE → INVIABLE | 833 USD/t |
| `industrial` | 106,04 | −54,80 | VIABLE → INVIABLE | 579 USD/t |

Con el precio de lista también son INVIABLES. Los umbrales se hallaron por
bisección antes de D19.2, que mueve el VPN menos de 0,05 M USD. Ningún otro
ejemplo cambia.

## Pendiente

- `biodiesel` (480) y `acetic` (500) compran metanol a otro precio, y `letdown`
  usa 350 y 355. Unificarlos no cambia su veredicto.
- El gas de síntesis (S-fresh de `industrial`, 180 USD/t) no tiene fuente.
- El resto de D26: los otros productos.
