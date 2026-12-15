import json
from pathlib import Path

import pytest

from dynamic_network_cli import main as network_main
from dynamic_pilot_network_cli import main

ROOT = Path(__file__).resolve().parents[1]
HEATING = ROOT / "data" / "dynamic_examples" / "heating_500kg.json"
FILL = ROOT / "data" / "dynamic_examples" / "fill_drain_tracer.json"


def test_compile_compare_and_open_with_network_cli(tmp_path):
    network, report, run = tmp_path / "red.json", tmp_path / "informe.json", tmp_path / "run.json"
    assert main([str(FILL), "--out", str(network), "--compare", str(report)]) == 0
    payload = json.loads(report.read_text(encoding="utf-8"))
    assert payload["data_kind"] == "synthetic_theoretical_verification"
    assert payload["max_abs_tracer_mass_fraction_error"] < 3e-6
    assert network_main([str(network), "--out", str(run)]) == 0
    assert json.loads(run.read_text(encoding="utf-8"))["summary"]["success"]


def test_pi_case_needs_explicit_flag(tmp_path, capsys):
    out = tmp_path / "red.json"
    assert main([str(HEATING), "--out", str(out)]) == 2
    assert "PI" in capsys.readouterr().err
    assert not out.exists()
    assert main([str(HEATING), "--out", str(out), "--disable-pi"]) == 0
    assert json.loads(out.read_text(encoding="utf-8"))["schema_version"] == "dynamic-network/v1"


def test_existing_output_requires_overwrite_and_input_is_protected(tmp_path):
    out = tmp_path / "red.json"
    out.write_text("{}", encoding="utf-8")
    assert main([str(FILL), "--out", str(out)]) == 2
    assert out.read_text(encoding="utf-8") == "{}"
    assert main([str(FILL), "--out", str(out), "--overwrite"]) == 0
    case = tmp_path / "case.json"
    case.write_bytes(FILL.read_bytes())
    assert main([str(case), "--out", str(case), "--overwrite"]) == 2
    assert case.read_bytes() == FILL.read_bytes()


@pytest.mark.parametrize("payload", ["no es json", json.dumps({"schema_version": "dynamic-tank/v9"})])
def test_invalid_input_exit_code(tmp_path, payload):
    case = tmp_path / "case.json"
    case.write_text(payload, encoding="utf-8")
    assert main([str(case), "--out", str(tmp_path / "red.json")]) == 2
