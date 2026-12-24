"""Ejecutor sin interfaz del recipiente de agua con cambio de fase; JSON y CSV SI.

Códigos de salida: 0 completado/comprobado, 1 parada numérica o física
(presión, volumen de líquido, dominio IF97, oscilación de fase), 2 error de
entrada o E/S, 130 interrupción.
Los archivos existentes requieren --overwrite; nunca se sobrescribe la entrada.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from dynamic_calibration_cli import _write_json, guard_outputs

EXAMPLES = ("heated_dryout", "heated_fill", "cooled_condensation", "drained_liquid", "vented_drum",
            "astrom_bell_drum")
CSV_FIELDS = ("time_s", "regime", "pressure_Pa", "temperature_K", "quality", "mass_kg", "internal_energy_J",
              "vapor_mass_kg", "liquid_mass_kg", "liquid_volume_m3", "level_m", "net_mass_flow_kg_s",
              "net_energy_rate_W")


def trajectory_rows(result):
    """Una fila por tiempo, con procedencia sintética."""
    case = result["configuration"]
    common = {"case_id": case["case_id"], "data_kind": "synthetic",
              "classification": case["provenance"]["classification"], "source": case["provenance"]["source"],
              "config_sha256": result["metadata"]["config_sha256"]}
    return [{**common, **{k: ("" if point[k] is None else point[k]) for k in CSV_FIELDS}}
            for point in result["series"]]


def main(argv=None):
    parser = argparse.ArgumentParser(description="Recipiente rígido de agua con equilibrio líquido-vapor (IF97).")
    parser.add_argument("case", nargs="?", help="Caso JSON; sin caso se usa el domo de Åström y Bell.")
    parser.add_argument("--example", choices=EXAMPLES)
    parser.add_argument("--write-example", metavar="JSON", help="Crea el ejemplo elegido sin simular.")
    parser.add_argument("--check", action="store_true", help="Valida el caso y calcula el estado inicial.")
    parser.add_argument("--out", help="Resultado JSON con configuración, eventos de fase, balances y procedencia.")
    parser.add_argument("--csv", help="Trayectorias SI: una fila por tiempo.")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.case and (args.example or args.write_example):
            raise ValueError("Elegir un ejemplo y cargar un caso son operaciones distintas.")
        if args.write_example and (args.out or args.csv or args.check):
            raise ValueError("Crear un ejemplo no se combina con ejecutar o comprobar.")
        if args.check and args.csv:
            raise ValueError("--check no genera trayectorias CSV.")
        inputs = [args.case] if args.case else []
        outputs = [p for p in (args.out, args.csv, args.write_example) if p]
        guard_outputs(outputs, inputs, overwrite=args.overwrite)
        from dynamic_phase_vessel import initial_inventory, simulate_phase_vessel, validate_phase_vessel, vessel_state
        from dynamic_phase_vessel_examples import example_cases
        case = (json.loads(Path(args.case).read_text(encoding="utf-8-sig")) if args.case
                else example_cases()[(args.example or "astrom_bell_drum") + ".json"])
        case = validate_phase_vessel(case)
        if args.write_example:
            _write_json(args.write_example, case, overwrite=args.overwrite)
            return 0
        if args.check:
            mass, energy, regime = initial_inventory(case["vessel"], case["initial"])
            state = vessel_state(case["vessel"], mass, energy, regime)
            result = {"schema_version": "dynamic-phase-vessel-preflight/v1", "case_id": case["case_id"],
                      "status": "specification_checked",
                      "initial_state": {"regime": regime, "mass_kg": mass, "internal_energy_J": energy,
                                        "pressure_Pa": state["p_Pa"], "temperature_K": state["T_K"],
                                        "quality": state["x"], "liquid_volume_m3": state["liquid_volume_m3"]},
                      "configuration": case}
        else:
            result = simulate_phase_vessel(case)
        guard_outputs(outputs, inputs, overwrite=args.overwrite)
        if args.csv:
            from dynamic_cli import export_trajectory
            export_trajectory({"series": trajectory_rows(result)}, args.csv)
        if args.out:
            _write_json(args.out, result, overwrite=args.overwrite)
        else:
            print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
        return 0 if args.check or result["summary"]["success"] else 1
    except KeyboardInterrupt:
        print("Simulación interrumpida.", file=sys.stderr)
        return 130
    except (ValueError, TypeError, OSError, ImportError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
