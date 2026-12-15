"""Reactor agitado transitorio A→B: casos JSON, trayectorias y estacionarios.

Códigos de salida: 0 éxito, 1 simulación incompleta (límite, cancelación o
fallo numérico), 2 error de entrada o de E/S, 130 interrupción. Las salidas
existentes requieren --overwrite.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from dynamic_calibration_cli import _write_json, guard_outputs

EXAMPLES = ("seborg_cstr", "isothermal_first_order", "adiabatic_batch")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", nargs="?", help="Caso JSON dynamic-reactor/v1.")
    parser.add_argument("--example", choices=EXAMPLES)
    parser.add_argument("--steady-states", action="store_true",
                        help="Solo enumera estacionarios algebraicos entre los límites de temperatura.")
    parser.add_argument("--out", help="Resultado JSON con trayectoria, auditoría y procedencia.")
    parser.add_argument("--csv", help="Una fila por instante registrado, unidades SI.")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.case and args.example:
            raise ValueError("Elegir un ejemplo y cargar un caso son operaciones distintas.")
        if args.steady_states and args.csv:
            raise ValueError("--steady-states no genera trayectorias CSV.")
        inputs = [args.case] if args.case else []
        outputs = [p for p in (args.out, args.csv) if p]
        guard_outputs(outputs, inputs, overwrite=args.overwrite)
        from dynamic_reactor import simulate_dynamic_reactor, steady_states, validate_reactor
        from dynamic_reactor_examples import example_cases
        case = (json.loads(Path(args.case).read_text(encoding="utf-8-sig")) if args.case else
                example_cases()[(args.example or "seborg_cstr") + ".json"])
        case = validate_reactor(case)
        result = steady_states(case) if args.steady_states else simulate_dynamic_reactor(case)
        guard_outputs(outputs, inputs, overwrite=args.overwrite)
        if args.csv:
            from dynamic_cli import export_trajectory
            meta = {"case_id": case["case_id"], "data_kind": "synthetic",
                    "classification": case["provenance"]["classification"], "source": case["provenance"]["source"],
                    "provenance_notes": case["provenance"]["notes"], "config_sha256": result["metadata"]["config_sha256"]}
            export_trajectory({"series": [{**meta, **row} for row in result["series"]]}, args.csv)
        if args.out: _write_json(args.out, result, overwrite=args.overwrite)
        else: print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
        return 0 if args.steady_states or result["summary"]["success"] else 1
    except KeyboardInterrupt:
        print("Simulación interrumpida.", file=sys.stderr)
        return 130
    except (ValueError, TypeError, OSError, ImportError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
