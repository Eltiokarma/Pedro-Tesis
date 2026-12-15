"""Compila un caso del piloto (dynamic-tank v1/v2/v3) a una red dynamic-network/v1.

Uso:
    python dynamic_pilot_network_cli.py caso_tanque.json --out red.json [--compare informe.json]

La red escrita es JSON v1 normal: la abren dynamic_network_cli.py y el editor
de redes sin cambios. ``--compare`` simula el piloto y la red con sus motores de
producción y escribe las diferencias medidas.

Códigos de salida: 0 compilado (y comparación con ambas corridas completas),
1 alguna corrida no terminó con éxito, 2 entrada no convertible o error de E/S,
130 interrupción. Los archivos existentes requieren --overwrite.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from dynamic_calibration_cli import _write_json, guard_outputs


def main(argv=None):
    parser = argparse.ArgumentParser(description="Compila un piloto de tanque con camisa a una red conservativa v1.")
    parser.add_argument("case", help="Caso dynamic-tank v1, v2 o v3 (JSON).")
    parser.add_argument("--out", required=True, help="Red dynamic-network/v1 compilada (JSON).")
    parser.add_argument("--compare", metavar="JSON", help="Informe de comparación piloto frente a red.")
    parser.add_argument("--disable-pi", action="store_true",
                        help="Adaptación explícita: deshabilita el PI antes de compilar y lo declara en la procedencia.")
    parser.add_argument("--require-indicated-readings", action="store_true",
                        help="Rechaza casos con sensores en lugar de ignorar sus lecturas indicadas.")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    try:
        outputs = [p for p in (args.out, args.compare) if p]
        guard_outputs(outputs, [args.case], overwrite=args.overwrite)
        from dynamic_pilot_network import compare_pilot_and_network, compile_pilot_to_network
        case = json.loads(Path(args.case).read_text(encoding="utf-8-sig"))
        compiled = compile_pilot_to_network(case, disable_controller=args.disable_pi,
                                            require_indicated_readings=args.require_indicated_readings)
        report = (compare_pilot_and_network(case, disable_controller=args.disable_pi, compiled=compiled)
                  if args.compare else None)
        guard_outputs(outputs, [args.case], overwrite=args.overwrite)
        _write_json(args.out, compiled["network"], overwrite=args.overwrite)
        summary = {"network": args.out, "equivalent_wall_mass_kg": compiled["equivalent_wall_mass_kg"],
                   "events": len(compiled["network"]["events"]),
                   "dropped_events": compiled["mapping"]["dropped_events"],
                   "ignored_features": compiled["mapping"]["ignored_features"]}
        if report is not None:
            _write_json(args.compare, report, overwrite=args.overwrite)
            summary.update(comparison=args.compare,
                           max_abs_temperature_error_K=report["max_abs_temperature_error_K"],
                           pilot_success=report["pilot_summary"]["success"],
                           network_success=report["network_summary"]["success"])
        print(json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False))
        if report is not None and not (report["pilot_summary"]["success"] and report["network_summary"]["success"]):
            return 1
        return 0
    except KeyboardInterrupt:
        print("Compilación interrumpida.", file=sys.stderr)
        return 130
    except (ValueError, TypeError, OSError, ImportError, json.JSONDecodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
