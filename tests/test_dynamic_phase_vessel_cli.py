import csv
import json

import pytest

from dynamic_phase_vessel_cli import main
from dynamic_phase_vessel_examples import example_cases


def test_example_check_and_simulation_exports(tmp_path):
    case, checked, result, trajectory = [tmp_path / n for n in ("case.json", "check.json", "run.json", "run.csv")]
    assert main(["--example", "cooled_condensation", "--write-example", str(case)]) == 0
    original = case.read_bytes()
    assert main([str(case), "--check", "--out", str(checked)]) == 0
    report = json.loads(checked.read_text(encoding="utf-8"))
    assert report["initial_state"]["regime"] == "vapor"
    assert main([str(case), "--out", str(result), "--csv", str(trajectory)]) == 0
    payload = json.loads(result.read_text(encoding="utf-8"))
    assert payload["summary"]["success"] and payload["summary"]["phase_changes"] == 1
    with trajectory.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == len(payload["series"])
    assert {row["regime"] for row in rows} == {"vapor", "two_phase"}
    assert all(row["data_kind"] == "synthetic" for row in rows)
    assert case.read_bytes() == original


def test_terminal_limit_has_failure_exit_code_but_keeps_evidence(tmp_path):
    output = tmp_path / "out.json"
    assert main(["--example", "vented_drum", "--out", str(output)]) == 1
    assert json.loads(output.read_text(encoding="utf-8"))["summary"]["stop_reason"] == "minimum_pressure"


def test_invalid_case_is_input_error(tmp_path, capsys):
    case = example_cases()["astrom_bell_drum.json"]
    case["inputs"]["feed_pressure_Pa"] = 1e6
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(case), encoding="utf-8")
    assert main([str(path), "--check"]) == 2
    assert "subenfriada" in capsys.readouterr().err


@pytest.mark.parametrize("overwrite", [False, True])
def test_output_cannot_replace_input(tmp_path, overwrite):
    path = tmp_path / "case.json"
    path.write_text(json.dumps(example_cases()["heated_fill.json"]), encoding="utf-8")
    before = path.read_bytes()
    args = [str(path), "--check", "--out", str(path)] + (["--overwrite"] if overwrite else [])
    assert main(args) == 2
    assert path.read_bytes() == before
