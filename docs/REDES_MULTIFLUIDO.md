# Redes transitorias con varios fluidos (`dynamic-network/v3`)

`dynamic-network/v3` admite circuitos hidráulicamente separados con fluidos
distintos, por ejemplo un circuito de proceso con agua y un circuito de servicio
con aceite térmico. Cada fluido tiene Cp y densidad constantes propios. Los
circuitos solo intercambian calor, nunca masa: a través de la pared de un
intercambiador o de un contacto térmico (`heat_links`). Es la base que necesitan
el adaptador del lienzo PFD (tarea C3 del roadmap) y el piloto con un servicio
distinto del proceso.

Los casos [`dynamic-network/v1`](REDES_TRANSITORIAS.md) y
[`dynamic-network/v2`](REDES_CON_INTERCAMBIADOR.md) no cambian: dan los mismos
resultados y los mismos SHA-256 que antes de esta versión.

## Contrato

v3 conserva los campos de v2 con tres cambios:

1. El campo común `fluid` se reemplaza por el mapa `fluids`:
   `{"agua": {"cp_J_kg_K": 4180, "density_kg_m3": 998}, ...}`. Se admiten de 1 a 8
   fluidos con identificadores ASCII.
2. Cada nodo (`nodes`) y cada frontera (`sources`) declara su `fluid`.
3. Cada intercambiador declara `"fluid": {"hot": id, "cold": id}`. Sus bloques
   `hot_fluid` y `cold_fluid` deben coincidir exactamente con las propiedades
   del fluido declarado para ese lado.

`heat_exchangers` es opcional en v3: dos circuitos pueden acoplarse solo por un
`heat_link` entre tanques. Se rechazan los campos desconocidos, incluido el
campo `fluid` común de v1/v2 dentro de un caso v3.

## Validación

- Toda conexión de materia une extremos del mismo fluido. El error, en español,
  nombra la conexión, ambos extremos y sus fluidos, por ejemplo:
  `water_return: la conexion une HX1.cold_out (fluido agua) con OilTank (fluido aceite)`.
- Un nodo, frontera o lado de intercambiador con un fluido no declarado se rechaza.
- Un lado de intercambiador cuyas propiedades no coinciden con su fluido
  declarado se rechaza. Si el lado declara bien su fluido pero se conecta al
  circuito de otro, la regla de conexiones lo rechaza.
- Los `heat_links` pueden unir tanques de fluidos distintos: transfieren solo calor.
- El trazador no cruza la pared ni los `heat_links`; queda en su circuito.

## Modelo

El ensamblaje es el mismo de v2 (volúmenes finitos simultáneos con BDF/Radau).
Cambian dos cosas:

- La energía de cada puerto se calcula con el Cp del donante:
  ṁ·Cp_donante·(T_donante − 273,15 K). Como toda conexión une un mismo fluido,
  donante y receptor comparten Cp.
- Cada inventario usa el Cp y la densidad de su fluido para temperatura y
  volumen. Las celdas de cada lado del intercambiador usan el fluido de ese lado;
  la pared conserva sus propiedades sólidas.

Internamente, el primer fluido declarado ocupa el lugar del fluido común del
núcleo. Solo los identificadores con propiedades distintas reciben un material
propio. Por eso, un caso v3 con un solo fluido es idéntico al caso v1/v2
equivalente, incluso en los ajustes del integrador.

## Auditoría

- Masa, energía y trazador globales: la contabilidad integrada del núcleo
  (tanques, celdas de fluido y paredes; solo las fronteras externas cuentan).
- Masa por fluido (`audit.by_fluid`): inventario de cada circuito contra la
  integral de sus caudales de frontera. Los caudales impuestos son constantes
  por tramos y cada evento es una muestra, de modo que esa integral es exacta.
  Si el residuo relativo supera max(100·rtol, 10⁻⁷), la corrida termina con
  `fluid_balance_audit_failed`.

La energía no se audita por fluido porque cruza la pared de forma legítima.

## Uso

```bash
python dynamic_network_cli.py --example oil_water_recirculation --out corrida.json --csv curva.csv
python dynamic_network_cli.py data/network_multifluid_examples/oil_water_feed.json --check
python gate_dynamic_network_multifluid.py --out outputs/dynamic_network_multifluid_gate.json --overwrite
python -m pytest tests/test_dynamic_network_multifluid*.py -q
```

`validate_network` y `simulate_dynamic_network` despachan v3 igual que v2. En el
CSV, las filas de tanques añaden `fluid_id`, y las celdas de intercambiador
`hot_fluid_id` y `cold_fluid_id`; v1/v2 no cambian sus columnas. El resultado
añade `metadata.fluids` y el fluido de cada lado en `metadata.heat_exchangers`.

Las propiedades de agua (Cp 4180 J/kg/K, ρ 998 kg/m³) y aceite térmico
(Cp 2100 J/kg/K, ρ 870 kg/m³) de los ejemplos son **valores propios
ilustrativos** del orden de esos líquidos. No tienen fuente tabulada ni
describen un producto comercial.

## Verificación

Clasificación: caso límite analítico más comparación interna contra un componente
verificado. No es una comparación entre simuladores ni una validación experimental.
Evidencia: [`outputs/dynamic_network_multifluid_gate.json`](../outputs/dynamic_network_multifluid_gate.json).

| Criterio | Referencia | Umbral | Medido |
|---|---|---|---|
| 1. Dos circuitos (aceite, agua) con recirculación, contacto térmico, parada y reinicio simultáneos y cambio solo del agua | Exponencial matricial independiente; no importa el ensamblador, el RHS ni el constructor de coeficientes | perfiles < 2×10⁻⁴ K; refinado < error BDF/5; residuo < 10⁻⁹ | BDF 4,5×10⁻⁶ K (co), 3,9×10⁻⁶ K (contra); Radau ≤ 2,2×10⁻⁷ K; refinado ≤ 1,1×10⁻⁷ K |
| 2. Estacionario con Cr = 0,754 (contracorriente) | Efectividad–NTU continua con resistencia de pared | salida más fina < 0,2 K; último orden en [0,8; 1,2]; deriva < 10⁻⁵ K | N = 128: 0,110 K; órdenes 0,966 → 0,996 |
| 3. Intercambiador de la red frente al aislado | `dynamic_heat_exchanger` con fluidos distintos por lado y las mismas fronteras y eventos | perfiles < 2×10⁻⁴ K | 1,2×10⁻⁵ K (co), 1,2×10⁻⁵ K (contra) |
| 4. Un solo fluido en v3 | Casos v1 y v2 equivalentes | diferencia relativa ≤ 10⁻¹² | 0 (idénticos bit a bit) |
| 5. BDF frente a Radau, refinamiento y balance global | Criterio 1 | residuo relativo < 10⁻⁹ | energía ≤ 1,3×10⁻¹⁵; masa por fluido 0 |

Las pruebas cubren además el rechazo de conexiones entre fluidos, fluidos no
declarados, lados incompatibles y campos desconocidos; caudal cero con evento
simultáneo en ambos circuitos; límite térmico en un solo circuito; auditoría de
masa por fluido con inventarios variables; y la CLI.

## Límites

- Cp y densidad constantes por fluido. No hay Cp(T), mezcla de fluidos distintos,
  presión ni determinación de caudales.
- Desde el 24 de diciembre de 2026 el editor Qt de redes carga, edita, valida y
  simula casos v3: pestaña «Fluidos» (Cp y densidad por fluido), columna de fluido
  en tanques, alimentaciones y lados de intercambiador, contactos térmicos
  editables y los dos ejemplos de este documento en la lista de ejemplos. Agregar
  un fluido a un caso v1/v2 lo convierte en v3 con su fluido común como primero.
- El [adaptador del lienzo PFD](PFD_A_RED_TRANSITORIA.md) (C3) produce v3: un
  fluido por circuito hidráulico, con su procedencia.
