"""Ejecutor sin interfaz de redes con presiones nodales; JSON y CSV SI.

Códigos de salida: 0 completado/comprobado, 1 parada numérica o física
(nivel, temperatura, presión mínima, envolvente de bomba), 2 error de entrada,
especificación incompatible o E/S, 130 interrupción.
Los archivos existentes requieren --overwrite; nunca se sobrescribe la entrada.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from dynamic_calibration_cli import _write_json, guard_outputs

EXAMPLES = ("pressurized_drain", "two_tanks_pipe", "loop_network", "pump_fill", "events_plant")


def trajectory_rows(result):
    """Formato largo: una fila por nodo (tanque o unión) y tiempo, con procedencia sintética."""
    case = result["configuration"]
    common = {"case_id": case["case_id"], "data_kind": "synthetic",
              "classification": case["provenance"]["classification"], "source": case["provenance"]["source"],
              "config_sha256": result["metadata"]["config_sha256"]}
    rows = []
    for point in result["series"]:
        for identifier, values in point["tanks"].items():
            rows.append({**common, "time_s": point["time_s"], "node_id": identifier, "node_kind": "tank",
                         "level_m": values["level_m"], "head_m": values["head_m"],
                         "pressure_Pa": values["bottom_pressure_Pa"], "temperature_K": values["temperature_K"],
                         "tracer_mass_fraction": values["tracer_mass_fraction"]})
        for identifier, values in point["junctions"].items():
            rows.append({**common, "time_s": point["time_s"], "node_id": identifier, "node_kind": "junction",
                         "level_m": "", "head_m": "" if values["head_m"] is None else values["head_m"],
                         "pressure_Pa": "" if values["pressure_Pa"] is None else values["pressure_Pa"],
                         "temperature_K": "" if values["temperature_K"] is None else values["temperature_K"],
                         "tracer_mass_fraction": "" if values["tracer_mass_fraction"] is None
                         else values["tracer_mass_fraction"]})
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description="Red líquida con presiones nodales y caudales hidráulicos.")
    parser.add_argument("case", nargs="?", help="Caso JSON; sin caso se usa el ejemplo del tanque presurizado.")
    parser.add_argument("--example", choices=EXAMPLES)
    parser.add_argument("--write-example", metavar="JSON", help="Crea el ejemplo elegido sin simular.")
    parser.add_argument("--check", action="store_true",
                        help="Comprueba la especificación (grados de libertad, referencias de presión, eventos).")
    parser.add_argument("--state", action="store_true",
                        help="Presiones y caudales algebraicos con los niveles iniciales (sin integrar).")
    parser.add_argument("--out", help="Resultado JSON con configuración, nodos, elementos, balances y procedencia.")
    parser.add_argument("--csv", help="Trayectorias SI: una fila por nodo y tiempo.")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.case and (args.example or args.write_example):
            raise ValueError("Elegir un ejemplo y cargar un caso son operaciones distintas.")
        if args.write_example and (args.out or args.csv or args.check or args.state):
            raise ValueError("Crear un ejemplo no se combina con ejecutar o comprobar.")
        if args.check and args.state:
            raise ValueError("--check y --state son operaciones distintas.")
        if (args.check or args.state) and args.csv:
            raise ValueError("--check y --state no generan trayectorias CSV.")
        inputs = [args.case] if args.case else []
        outputs = [p for p in (args.out, args.csv, args.write_example) if p]
        guard_outputs(outputs, inputs, overwrite=args.overwrite)
        from dynamic_pressure_network import (network_state, simulate_pressure_network, specification_report,
                                              validate_pressure_network)
        from dynamic_pressure_network_examples import example_cases
        case = (json.loads(Path(args.case).read_text(encoding="utf-8-sig")) if args.case
                else example_cases()[(args.example or "pressurized_drain") + ".json"])
        case = validate_pressure_network(case)
        if args.write_example:
            _write_json(args.write_example, case, overwrite=args.overwrite)
            return 0
        if args.check:
            result = {"schema_version": "dynamic-pressure-network-preflight/v1", "case_id": case["case_id"],
                      "status": "specification_checked", "specification": specification_report(case),
                      "configuration": case}
        elif args.state:
            state = network_state(case)
            state.pop("heads_m")
            result = {"schema_version": "dynamic-pressure-network-state/v1", "case_id": case["case_id"],
                      "note": "Solución algebraica con los niveles iniciales y los ajustes iniciales (sin eventos).",
                      **state}
        else:
            result = simulate_pressure_network(case)
        guard_outputs(outputs, inputs, overwrite=args.overwrite)
        if args.csv:
            from dynamic_cli import export_trajectory
            export_trajectory({"series": trajectory_rows(result)}, args.csv)
        if args.out:
            _write_json(args.out, result, overwrite=args.overwrite)
        else:
            print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
        return 0 if args.check or args.state or result["summary"]["success"] else 1
    except KeyboardInterrupt:
        print("Simulación interrumpida.", file=sys.stderr)
        return 130
    except (ValueError, TypeError, OSError, ImportError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
