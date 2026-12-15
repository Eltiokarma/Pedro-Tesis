# Piloto de tanque compilado a red conservativa

`dynamic_pilot_network.py` traduce un caso del piloto (`dynamic-tank/v1`, `v2` o
`v3`) a un caso público `dynamic-network/v1`. El resultado es JSON v1 normal: lo
abren `dynamic_network_cli.py` y el editor Qt de redes sin cambios. La traducción
es explícita y determinista; lo que no tiene equivalente exacto se rechaza con
`ValueError`, sin aproximarlo en silencio.

```console
python dynamic_pilot_network_cli.py caso_tanque.json --out red.json [--compare informe.json] [--disable-pi]
python gate_dynamic_pilot_network.py --out outputs/dynamic_pilot_network_gate.json --overwrite
```

API: `compile_pilot_to_network(config, *, disable_controller=False, require_indicated_readings=False)`
devuelve `{"network", "mapping", "equivalent_wall_mass_kg", "rejected_features": []}`;
`compare_pilot_and_network(config)` simula ambos modelos con sus motores de
producción y devuelve las diferencias medidas.

## Mapeo campo a campo

| Piloto | Red v1 | Observación |
|---|---|---|
| `tank.initial_mass_kg`, `min_mass_kg` | nodo `tank`, `inventory_mode=variable` | Mismos límites de masa. |
| `tank.density_kg_m3 · tank.volume_capacity_m3` | `tank.max_mass_kg` | Capacidad del piloto. |
| `tank.initial_temperature_K`, `initial_tracer_mass_fraction` | iguales en `tank` | |
| `tank.cp_J_kg_K`, `tank.density_kg_m3` | `fluid` | Fluido común de toda la red. |
| `inputs.agitator_power_W` | `tank.heat_power_W` | Eventos → `nodes.tank.heat_power_W`. |
| `inputs.feed_flow_kg_s` | arista `feed_to_tank` (fuente `feed` → `tank`) | |
| `inputs.outlet_flow_kg_s` | arista `tank_outlet` (`tank` → `null`) | |
| `inputs.feed_temperature_K`, `feed_tracer_mass_fraction` | fuente `feed` | Eventos → `sources.feed.*`. |
| `wall.heat_capacity_J_K` | nodo `wall`, `fixed`, masa `heat_capacity_J_K/cp` | Masa equivalente (ver abajo). |
| `wall.initial_temperature_K` | `wall.initial_temperature_K` | |
| `wall.ua_tank_W_K` | `heat_links.wall_tank` (`wall`–`tank`) | |
| `wall.ua_jacket_W_K` | `heat_links.wall_jacket` (`wall`–`jacket`) | |
| `wall.ua_ambient_W_K` | `wall.ua_ambient_W_K` | |
| `inputs.ambient_temperature_K` | `ambient_temperature_K` | Sin eventos. |
| `jacket.mass_kg`, `initial_temperature_K` | nodo `jacket`, `fixed` | |
| v1/v2 `inputs.utility_supply_temperature_K` | fuente `utility_supply` | Eventos → `sources.utility_supply.temperature_K`. |
| v1/v2 caudal de servicio | aristas `utility_to_jacket` y `jacket_return` (`jacket` → `null`) | `solve_circuit(pump, circuit, valve_opening, jacket.density)["mass_flow_kg_s"]`. |
| v1/v2 `jacket.pump_heat_fraction · shaft_power_W` | `jacket.heat_power_W` | |
| v3 `utility_loop.mass_kg`, `initial_temperature_K`, `ua_ambient_W_K` | nodo `utility_reservoir`, `fixed` | |
| v3 caudal de servicio | aristas `reservoir_to_jacket` y `jacket_to_reservoir` | `speed_fraction = inputs.pump_speed_fraction`. |
| v3 `heater_power(...)["heater_heat_W"] + pump_heat_to_liquid(...)` | `utility_reservoir.heat_power_W` | Calentador con saturación explícita. |
| `simulation.*` | `simulation.*` | Mismos tiempos, método y tolerancias. |
| `inputs.valve_opening`, `pump_speed_fraction`, `heater_power_request_W` (eventos) | eventos en `edges.*.mass_flow_kg_s` y `nodes.*.heat_power_W` | La hidráulica se recalcula en cada evento. |
| `inputs.temperature_setpoint_K` | — | Sin PI no actúa; el evento se registra en `mapping.dropped_events`. |

Los identificadores (`tank`, `wall`, `jacket`, `utility_reservoir`, `feed`,
`utility_supply` y las aristas anteriores) son estables. Las aristas existen
aunque su caudal sea cero, para que los eventos tengan siempre destino. Cada
evento del piloto se convierte en los cambios de red que difieren del intervalo
anterior; si no cambia nada físico, no se emite.

Los inventarios fijos (`wall`, `jacket`, `utility_reservoir`) llevan límites de
masa 0.5x–2x de su masa inicial solo para cumplir el formato de la red
(`min < inicial < max`): un inventario fijo nunca cambia de masa.

## Pared: masa equivalente

La red v1 tiene un único `cp`. Para mantener el resultado público, sin usar el
campo privado `_materials`, la pared se escribe como un inventario fijo sin
conexiones de materia con masa `m_eq = heat_capacity_J_K / cp`. Su energía sensible,
`m_eq · cp · (T − 273.15 K)`, es idéntica a la del piloto; la identidad se
verifica en `t = 0` en todos los casos del gate (error relativo 0).

Efectos sobre la auditoría de masa:

- `m_eq` es una cantidad contable, no líquido. `equivalent_wall_mass_kg` se
  devuelve aparte y `mapping.liquid_nodes` no incluye `wall`.
- La auditoría de masa de la red suma `m_eq` al total, pero como el nodo es fijo
  y no tiene aristas su contribución es constante y no altera los residuos.
- `volume_m3` del nodo `wall` en la salida de la red (`m_eq/ρ`) no tiene
  significado físico.

## No convertible (rechazos explícitos)

| Característica | Motivo |
|---|---|
| PI habilitado (`controller.enabled`) | La red solo admite entradas prescritas; un PI con muestreo y anti-windup no tiene equivalente. `--disable-pi` lo apaga de forma explícita y lo declara en `provenance.notes`. |
| Actuador de válvula dinámico | El caudal variaría dentro de un intervalo; la red usa caudales constantes por intervalo. |
| Sensores con lecturas indicadas solicitadas (`require_indicated_readings=True`) | La red no calcula estados de sensores. Si no se piden, se ignoran: son no invasivos y no cambian la trayectoria física con el PI deshabilitado. |
| `jacket.cp_J_kg_K` o `jacket.density_kg_m3` distintos de los del tanque | La red v1 tiene un único fluido. |
| Evento que cambia `ambient_temperature_K` | La red tiene una temperatura ambiente única sin eventos. |
| Punto hidráulico con `operating_point_valid=False`, al inicio o tras un evento | El piloto se detiene ahí; no existe un caudal impuesto válido. |
| Casos que la red v1 no admite por tamaño (p. ej. más muestras o pasos que sus límites) | Se informa el error de `validate_network`. |

El caso `data/thermal_loop_examples/energyplus_adiabatic.json` se rechaza tal cual
(camisa 4183.9 J/kg/K, tanque 4180 J/kg/K). El gate lo usa con una adaptación
documentada: `tank.cp_J_kg_K = jacket.cp_J_kg_K`. Con la pared desacoplada
(UA = 0) y sin caudales de proceso, ninguna temperatura del piloto cambia.

## Evidencia: `gate_dynamic_pilot_network.py`

Clasificación: `documented_adaptation` (comparación con el piloto) y
`analytical_limit` (exponencial de matriz). `data_kind =
synthetic_theoretical_verification`; no se ejecutó otro simulador ni hay datos
experimentales. La referencia es `simulate_dynamic_tank`, código independiente
del ensamblador de redes, y una `expm` construida aparte desde capacidades,
conductancias y caudales de `solve_circuit`. Las muestras se emparejan por
tiempo exacto; las rejillas de salida coincidieron en todos los casos.

| Check | Casos | Tolerancia | Error máximo medido |
|---|---|---|---|
| 1 `heating_500kg_pi_disabled` | `heating_500kg` sin PI | T < 2e-4 K | 2.67e-6 K (camisa) |
| 2 `variable_mass_and_tracer_events` | `cooling_feed_step` sin PI | T < 2e-4 K; masa < 1e-6 rel.; trazador < 3e-6 | 2.50e-6 K; masa 0; trazador 0 |
| | `fill_drain_tracer` | ídem | T 0 (equilibrio isotermo); masa 6.0e-16; trazador 1.03e-9 |
| 3 `thermal_loop_reservoir_heater_pump` | `energyplus_adiabatic` (cp adaptado) | T < 2e-4 K; calor y caudal < 1e-9 rel. | T 0; calor 0 |
| | `insufficient_power` | ídem | 1.05e-10 K (depósito); calor 0 |
| | `coupled_disturbances` (tres eventos de calentador y bomba) | ídem | 8.0e-7 K; calor 0; caudal 0 |
| 4 `constant_mass_matrix_exponential` | v1 con alimentación = descarga y calor de bomba; v3 sin eventos; rtol 1e-10 | T < 2e-5 K | piloto 5.35e-8 K; red 6.50e-8 K |
| 5 `conservation_audit_and_total_energy` | todas las corridas | residuo de red < 1e-9; energía total < 1e-8 rel. | residuo ≤ 9.5e-16; energía en t=0: 0; trayectoria (rtol 1e-10) ≤ 5.4e-10 |
| 6 `round_trip_validate_and_stable_sha` | seis casos y los dos ejemplos | SHA idéntico; `validate_network` idempotente | estable en todos |

En el check 5, la igualdad de energía total de la **trayectoria** se evalúa con
rtol = 1e-10. Con las tolerancias propias de cada caso (rtol = 1e-7) la
diferencia entre los dos integradores es de 4.4e-9 (`heating_500kg`) y 1.08e-8
(`cooling_feed_step`), coherente con el error de integración; el gate la informa
en `case_tolerance_total_energy_relative_error` sin usarla como criterio. La
identidad de energía en `t = 0` (error 0) verifica el mapeo de estados.

Las coincidencias de calor del calentador y de la bomba (error 0) muestran que la
red recibe exactamente la potencia que el piloto calcula con las mismas
funciones públicas; no constituyen una verificación independiente de esas
funciones, que se cubre en [el circuito térmico](CIRCUITO_TERMICO_TRANSITORIO.md).

## Límites

- La red no calcula hidráulica: cada intervalo usa el caudal de
  `solve_circuit` para las entradas de ese intervalo.
- Coincidir con el piloto verifica el adaptador y ambos integradores; no
  acredita una instalación ni sustituye la validación experimental.
- `controller`, sensores y `temperature_setpoint_K` no se conservan en la red.
