# Casos del reactor transitorio

Tres casos autocontenidos `dynamic-reactor/v1`, regenerables con
`dynamic_reactor_examples.example_cases()`. Unidades SI: m³, s, mol/m³, K, W y
J/mol. El factor preexponencial va en unidades SI del orden de reacción
(1/s para orden 1) y la energía de activación como `activation_temperature_K`
= E/R.

- `seborg_cstr.json`: CSTR no isotermo de Seborg, Edgar, Mellichamp y Doyle
  (cap. 2), convertido a SI. Arranca en el nominal publicado (0,5 mol/L,
  350 K), que es un punto de silla: la trayectoria se aleja de él. Clasificación
  `documented_adaptation`; valores transcritos, cotejo con la fuente primaria
  pendiente.
- `isothermal_first_order.json`: ΔH=0, UA=0 y T_in=T_0; tiene solución cerrada.
  Clasificación `analytical_limit`.
- `adiabatic_batch.json`: q=0 y UA=0; T−T_0=(−ΔH)(C_A0−C_A)/(ρCp) y un
  ascenso adiabático de 25 K. Clasificación `analytical_limit`.

Todos producen datos sintéticos; ninguno contiene mediciones ni resultados de
otro simulador.

```bash
python dynamic_reactor_cli.py data/reactor_examples/seborg_cstr.json --out r.json --csv r.csv
```

Ecuaciones, conversión de unidades, criterios y límites en
[la documentación del reactor](../../docs/REACTOR_TRANSITORIO.md).
