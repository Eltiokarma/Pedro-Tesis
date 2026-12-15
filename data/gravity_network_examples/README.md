# Casos de tanques con descarga por gravedad

Todos producen datos teóricos/sintéticos; no contienen mediciones de planta.
Unidades SI: niveles en m, áreas en m², caudales volumétricos en m³/s,
resistencias lineales en s/m², temperaturas en K.

| Archivo | Topología | Referencia | Clasificación |
|---|---|---|---|
| `torricelli.json` | Un tanque de 1 m² que drena por un orificio libre de 1e-3 m² desde 2 m hasta el 5 % | Ley de Torricelli cerrada y tiempo de parada analítico | `analytical_limit` |
| `quadruple_tank_minimum_phase.json` | Cuádruple tanque de Johansson (2000), punto P−, desde niveles alejados | Estacionario algebraico cerrado y valores publicados | `documented_adaptation` |
| `linear_cascade.json` | Bomba a dos tanques en serie con descargas lineales q = h/R | Exponencial matricial | `analytical_limit` |

Los valores del cuádruple tanque están transcritos del artículo y su cotejo con
la fuente primaria está pendiente; h3 publicado (1,8 cm) difiere del calculado
(1,63 cm) y se registra como discrepancia conocida.

```console
python dynamic_gravity_network_cli.py data/gravity_network_examples/torricelli.json --check
python dynamic_gravity_network_cli.py data/gravity_network_examples/quadruple_tank_minimum_phase.json --steady
python dynamic_gravity_network_cli.py data/gravity_network_examples/linear_cascade.json --out corrida.json --csv niveles.csv
python gate_dynamic_gravity_network.py --out outputs/dynamic_gravity_network_gate.json --overwrite
```

Los archivos se regeneran desde `dynamic_gravity_network_examples.example_cases()`
y una prueba exige que coincidan. Si se modifican parámetros, las referencias del
gate dejan de aplicarse a esa variante y la procedencia debe explicarlo.

[Modelo, ecuaciones, criterios y límites](../../docs/REDES_POR_GRAVEDAD.md).
