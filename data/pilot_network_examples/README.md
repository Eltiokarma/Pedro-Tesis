# Pilotos compilados a red `dynamic-network/v1`

Estos JSON los genera `dynamic_pilot_network.py` a partir de casos del piloto de
tanque con camisa. No se editan a mano: `tests/test_dynamic_pilot_network.py`
comprueba que son idénticos a la salida del compilador. Son datos teóricos y
sintéticos; no contienen mediciones de planta.

| Archivo | Caso piloto de origen | Adaptación |
|---|---|---|
| `heating_500kg_network.json` | `data/dynamic_examples/heating_500kg.json` (v1) | PI deshabilitado de forma explícita (`--disable-pi`); válvula fija en 0.5. |
| `thermal_loop_network.json` | `data/thermal_loop_examples/coupled_disturbances.json` (v3) | Ninguna: PI y actuador ya deshabilitados; sensores ideales ignorados. |

La pared aparece como inventario fijo `wall` con **masa equivalente**
`heat_capacity_J_K / cp` (10.7656 kg para 45 000 J/K y 4180 J/kg/K). No es
líquido: su masa no debe sumarse a la masa de líquido del sistema.

Regenerar (requiere `--overwrite` si existen):

```console
python dynamic_pilot_network_cli.py data/dynamic_examples/heating_500kg.json --disable-pi --out data/pilot_network_examples/heating_500kg_network.json --overwrite
python dynamic_pilot_network_cli.py data/thermal_loop_examples/coupled_disturbances.json --out data/pilot_network_examples/thermal_loop_network.json --overwrite
python dynamic_network_cli.py data/pilot_network_examples/heating_500kg_network.json --out corrida.json
```

Detalles del mapeo y errores medidos: [docs/PILOTO_EN_RED.md](../../docs/PILOTO_EN_RED.md).
