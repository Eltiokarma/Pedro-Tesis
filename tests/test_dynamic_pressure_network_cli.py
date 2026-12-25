import csv
import json

import pytest

from dynamic_pressure_network_cli import main
from dynamic_pressure_network_examples import example_cases


def test_example_check_state_and_simulation_exports(tmp_path):
    case, checked, state, result, trajectory = [tmp_path / n for n in
                                                ("case.json", "check.json", "state.json", "run.json", "run.csv")]
    assert main(["--example", "events_plant", "--write-example", str(case)]) == 0
    original = case.read_bytes()
    assert main([str(case), "--check", "--out", str(checked)]) == 0
    report = json.loads(checked.read_text(encoding="utf-8"))
    assert report["status"] == "specification_checked"
    assert report["specification"]["status"] == "well_posed"
    assert main([str(case), "--state", "--out", str(state)]) == 0
    snapshot = json.loads(state.read_text(encoding="utf-8"))
    assert snapshot["converged"] and snapshot["flows_m3_s"]["P1"] > 0
    assert main([str(case), "--out", str(result), "--csv", str(trajectory)]) == 0
    payload = json.loads(result.read_text(encoding="utf-8"))
    assert payload["summary"]["success"]
    with trajectory.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 5 * len(payload["series"])
    assert {row["node_kind"] for row in rows} == {"tank", "junction"}
    assert all(row["data_kind"] == "synthetic" for row in rows)
    assert case.read_bytes() == original


def test_terminal_limit_has_failure_exit_code_but_keeps_evidence(tmp_path):
    output = tmp_path / "out.json"
    assert main(["--example", "pressurized_drain", "--out", str(output)]) == 1
    assert json.loads(output.read_text(encoding="utf-8"))["summary"]["stop_reason"] == "Vessel.minimum_level"


def test_incompatible_specification_is_input_error(tmp_path, capsys):
    case = example_cases()["pressurized_drain.json"]
    case["junctions"].append({"id": "Lonely", "elevation_m": 0.0})
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(case), encoding="utf-8")
    assert main([str(path), "--check"]) == 2
    assert "Subdeterminado" in capsys.readouterr().err


@pytest.mark.parametrize("overwrite", [False, True])
def test_output_cannot_replace_input(tmp_path, overwrite):
    path = tmp_path / "case.json"
    path.write_text(json.dumps(example_cases()["loop_network.json"]), encoding="utf-8")
    before = path.read_bytes()
    args = [str(path), "--state", "--out", str(path)] + (["--overwrite"] if overwrite else [])
    assert main(args) == 2
    assert path.read_bytes() == before
