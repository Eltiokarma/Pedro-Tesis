# Casos del intercambiador de dos corrientes con pared dominante

Tres casos autocontenidos `dynamic-heat-exchanger/v1`, regenerables con
`dynamic_heat_exchanger_two_stream.example_cases()` (la prueba
`tests/test_dynamic_heat_exchanger_two_stream.py` exige que el disco coincida
byte a byte con el generador). Se ejecutan con el intercambiador distribuido
de producción sin ningún cambio.

- `counter_balanced.json`: contracorriente, W_h = W_c = 50 W/K,
  NTU_h = NTU_c = 2 (NTU global 1), escalón de la entrada caliente 300 → 360 K.
- `counter_unbalanced_cold_step.json`: contracorriente, W_h = 50 W/K y
  W_c = 100 W/K (C_r = 0,5), NTU_h = 3 y NTU_c = 1, estado inicial 340 K y
  escalón de la entrada fría a 300 K.
- `co_current_balanced.json`: cocorriente con los parámetros del primero.

Comunes: gas de 0,1 kg/m³ y 1000 J/(kg K) en 0,01 m² de sección y 1 m de
largo (C_f = 1 J/K por lado, residencia 0,01–0,02 s) frente a una pared de
C_w = 10⁴ J/K (C_f/C_w = 10⁻⁴; t_w = C_w/W_min = 200 s); estado inicial
uniforme; 32 celdas. Es el régimen gas–gas dominado por la pared que la
literatura resuelve por Laplace (Romie 1984; descripción transcrita, cotejo
con la fuente primaria pendiente). Los valores numéricos son propios: el
caso es `analytical_limit`, no una reproducción publicada completa. No
contienen mediciones.

```bash
python dynamic_heat_exchanger_cli.py data/two_stream_examples/counter_balanced.json --out counter.json
python gate_dynamic_heat_exchanger_two_stream.py --out outputs/dynamic_heat_exchanger_two_stream_gate.json --overwrite
```

Derivación, referencia y resultados en
[la documentación del caso de dos corrientes](../../docs/INTERCAMBIADOR_DOS_CORRIENTES.md).
