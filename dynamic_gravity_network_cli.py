"""Ejecutor sin interfaz de tanques con descarga por gravedad; JSON y CSV SI.

Códigos de salida: 0 completado/comprobado, 1 parada numérica o física
(vaciado, rebose, temperatura), 2 error de entrada/E-S, 130 interrupción.
Los archivos existentes requieren --overwrite; nunca se sobrescribe la entrada.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from dynamic_calibration_cli import _write_json, guard_outputs

EXAMPLES = ("torricelli", "quadruple_tank_minimum_phase", "linear_cascade")


def trajectory_rows(result):
    """Formato largo: una fila por tanque y tiempo, con procedencia sintética."""
    case = result["configuration"]
    common = {"case_id": case["case_id"], "data_kind": "synthetic",
              "classification": case["provenance"]["classification"], "source": case["provenance"]["source"],
              "config_sha256": result["metadata"]["config_sha256"]}
    return [{**common, "time_s": point["time_s"], "tank_id": identifier, **values}
            for point in result["series"] for identifier, values in point["tanks"].items()]


def main(argv=None):
    parser = argparse.ArgumentParser(description="Red de tanques atmosféricos con descarga por gravedad.")
    parser.add_argument("case", nargs="?", help="Caso JSON; sin caso se usa el ejemplo de Torricelli.")
    parser.add_argument("--example", choices=EXAMPLES)
    parser.add_argument("--write-example", metavar="JSON", help="Crea el ejemplo elegido sin simular.")
    parser.add_argument("--check", action="store_true", help="Comprueba topología, repartos y eventos.")
    parser.add_argument("--steady", action="store_true", help="Niveles estacionarios cerrados (sin integrar).")
    parser.add_argument("--out", help="Resultado JSON con configuración, puertos, balances y procedencia.")
    parser.add_argument("--csv", help="Trayectorias SI: una fila por tanque y tiempo.")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.case and (args.example or args.write_example):
            raise ValueError("Elegir un ejemplo y cargar un caso son operaciones distintas.")
        if args.write_example and (args.out or args.csv or args.check or args.steady):
            raise ValueError("Crear un ejemplo no se combina con ejecutar o comprobar.")
        if args.check and args.steady:
            raise ValueError("--check y --steady son operaciones distintas.")
        if (args.check or args.steady) and args.csv:
            raise ValueError("--check y --steady no generan trayectorias CSV.")
        inputs = [args.case] if args.case else []
        outputs = [p for p in (args.out, args.csv, args.write_example) if p]
        guard_outputs(outputs, inputs, overwrite=args.overwrite)
        from dynamic_gravity_network import simulate_gravity_network, steady_levels, validate_gravity_network
        from dynamic_gravity_network_examples import example_cases
        case = (json.loads(Path(args.case).read_text(encoding="utf-8-sig")) if args.case
                else example_cases()[(args.example or "torricelli") + ".json"])
        case = validate_gravity_network(case)
        if args.write_example:
            _write_json(args.write_example, case, overwrite=args.overwrite)
            return 0
        if args.check:
            result = {"schema_version": "dynamic-gravity-network-preflight/v1", "case_id": case["case_id"],
                      "status": "topology_splits_and_events_checked", "configuration": case}
        elif args.steady:
            result = {"schema_version": "dynamic-gravity-network-steady/v1", "case_id": case["case_id"],
                      "levels_m": steady_levels(case), "pumps": "ajustes iniciales (sin eventos)",
                      "note": "Solución algebraica cerrada; no se aplican los límites de nivel declarados."}
        else:
            result = simulate_gravity_network(case)
        guard_outputs(outputs, inputs, overwrite=args.overwrite)
        if args.csv:
            from dynamic_cli import export_trajectory
            export_trajectory({"series": trajectory_rows(result)}, args.csv)
        if args.out:
            _write_json(args.out, result, overwrite=args.overwrite)
        else:
            print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
        return 0 if args.check or args.steady or result["summary"]["success"] else 1
    except KeyboardInterrupt:
        print("Simulación interrumpida.", file=sys.stderr)
        return 130
    except (ValueError, TypeError, OSError, ImportError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
