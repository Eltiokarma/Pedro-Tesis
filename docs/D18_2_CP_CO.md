# D18.2 · Calor específico del CO según NIST

El polinomio del repo daba 35,15 J/(mol·K) a 1 100 K. La ecuación de Shomate de NIST da 33,73. Aprobado por Karma el 2026-12-27.

- **Dato:** NIST Chemistry WebBook SRD 69, ficha del CO (CAS 630-08-0), Chase 1998, dos tramos: 298–1 300 y 1 300–6 000 K. Está en
  `data/caloric_shomate.json`, junto a los de NO y NO₂.
- **Fuera de la tabla el Cp se retiene en el límite**, igual que en D3.3 y D18. Antes la entalpía quedaba sin valor bajo 298 K, y con el CO
  así el solver fallaba en `acetic`, `methanol`, `smr_eq` e `industrial`. La regla alcanza también a NO y NO₂; ningún ejemplo suyo cambia.

## Constantes de equilibrio

| Reacción | T (K) | Antes | Ahora | NIST | Error antes | Error ahora |
|---|---:|---:|---:|---:|---:|---:|
| R003 reformado | 1 100 | 337,6 | 312,5 | 311,5 | 8 % | 0,3 % |
| R002 desplazamiento | 1 100 | 0,907 | 0,979 | 0,989 | −8 % | −1,0 % |
| R002 desplazamiento | 623,15 | 20,50 | 21,07 | 21,26 | −4 % | −0,9 % |
| R013 reformado seco | 1 100 | 372 | 319 | 315 | 18 % | 1,3 % |

## Ejemplos

Cambian cinco. Ningún veredicto ni estado cambia.

| Ejemplo | Qué cambia | NPV antes (M USD) | NPV ahora (M USD) |
|---|---|---:|---:|
| `acetic` | CO comprimido: 177,7 → 183,8 °C | −9,551 | −9,552 |
| `methanol` | S-1: 169,7 → 171,6 °C | 10,578 | 10,554 |
| `smr_eq` | Reactor: 408,1 → 403,2 kW | −24,120 | −24,127 |
| `industrial` | Reciclo: 22 840 → 22 635 t/año | −653,878 | −653,766 |
| `talara` | R-GAS-FCK: 5 550 → 5 457 kW | −719,175 | −719,319 |

- En `smr_eq` se rehízo S-syngas, que está fijada: 2 195,5 → 2 200,1 t/año. Es el efluente del reactor sin el agua.
- El NPV de `industrial` lleva el área errónea de E-103, que corrige D14.

Con este Cp, los equilibrios de `talara` pasan a 84,7 % (R-SMR) y 88,7 % (R-WGS), medidos con las conversiones de antes de D18.1.

Pruebas: `tests/test_d18_2_cp_co.py`.
