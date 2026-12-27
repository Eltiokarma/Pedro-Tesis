# Casos del reactor transitorio v2

Seis casos autocontenidos `dynamic-reactor/v2`, regenerables con
`dynamic_reactor_v2_examples.example_cases()`. Unidades SI: m³, s, mol/m³, K,
W, kg/s y J/mol. El factor preexponencial de cada reacción va en unidades SI de
su orden total y la energía de activación como `activation_temperature_K` = E/R.

- `van_de_vusse_klatt_engell.json`: CSTR de Van de Vusse
  (A → B → C, 2A → D) con camisa dinámica, parámetros de Klatt y Engell (1998)
  convertidos a SI. Agrega C, D y el agua para cerrar los balances de
  elementos. Clasificación `documented_adaptation`; transcrito, cotejo con la
  fuente primaria pendiente.
- `series_jacketed_cstr.json`: `default_case()`, serie A→B→C exotérmica con
  camisa dinámica y caudal de servicio. Parámetros sintéticos.
- `series_batch.json`: serie isoterma en lote con solución de Bateman.
  `analytical_limit`.
- `parallel_batch.json`: paralelas A→B (orden 1) y A→C (orden 2) isotermas
  en lote, con solución cerrada. `analytical_limit`.
- `adiabatic_series_batch.json`: serie exotérmica en lote adiabático;
  T − T0 = Σ(−ΔH_j)ξ_j/(ρCp), ascenso de 20 K. `analytical_limit`.
- `jacket_linear.json`: sin reacción (k0 = 0); líquido y camisa forman un
  sistema lineal 2×2 con un escalón en la entrada de servicio.
  `analytical_limit`.

Todos producen datos sintéticos; ninguno contiene mediciones ni resultados de
otro simulador. Ecuaciones, criterios y límites en
[la documentación del reactor](../../docs/REACTOR_TRANSITORIO.md#red-de-reacciones-y-camisa-dinámica-dynamic-reactorv2).
