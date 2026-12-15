import csv
import json

import pytest

from dynamic_gravity_network_cli import main
from dynamic_gravity_network_examples import example_cases


def test_example_check_steady_and_simulation_exports(tmp_path):
    case, checked, steady, result, trajectory = [tmp_path / n for n in
                                                 ("case.json", "check.json", "steady.json", "run.json", "run.csv")]
    assert main(["--example", "quadruple_tank_minimum_phase", "--write-example", str(case)]) == 0
    original = case.read_bytes()
    assert main([str(case), "--check", "--out", str(checked)]) == 0
    assert json.loads(checked.read_text(encoding="utf-8"))["status"] == "topology_splits_and_events_checked"
    assert main([str(case), "--steady", "--out", str(steady)]) == 0
    assert json.loads(steady.read_text(encoding="utf-8"))["levels_m"]["Tank3"] == pytest.approx(0.01634, rel=1e-3)
    assert main([str(case), "--out", str(result), "--csv", str(trajectory)]) == 0
    payload = json.loads(result.read_text(encoding="utf-8"))
    assert payload["summary"]["success"]
    with trajectory.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 4 * len(payload["series"])
    assert {row["tank_id"] for row in rows} == {"Tank1", "Tank2", "Tank3", "Tank4"}
    assert all(row["data_kind"] == "synthetic" and row["classification"] == "documented_adaptation" for row in rows)
    assert case.read_bytes() == original


def test_terminal_limit_has_failure_exit_code_but_keeps_evidence(tmp_path):
    output = tmp_path / "out.json"
    assert main(["--example", "torricelli", "--out", str(output)]) == 1
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["summary"]["stop_reason"] == "Drum.minimum_level"


@pytest.mark.parametrize("overwrite", [False, True])
def test_output_cannot_replace_input(tmp_path, overwrite):
    path = tmp_path / "case.json"
    path.write_text(json.dumps(example_cases()["linear_cascade.json"]), encoding="utf-8")
    original = path.read_bytes()
    assert main([str(path), "--out", str(path)] + (["--overwrite"] if overwrite else [])) == 2
    assert path.read_bytes() == original


def test_existing_output_requires_overwrite(tmp_path):
    path = tmp_path / "run.json"
    path.write_text("keep", encoding="utf-8")
    assert main(["--check", "--out", str(path)]) == 2
    assert path.read_text(encoding="utf-8") == "keep"
    assert main(["--check", "--out", str(path), "--overwrite"]) == 0


@pytest.mark.parametrize("options", [
    ["--check", "--csv", "x.csv"],
    ["--steady", "--check"],
    ["--write-example", "x.json", "--out", "y.json"],
    ["input.json", "--example", "torricelli"],
    ["--out", "same.json", "--csv", "same.json"],
    ["--example", "unknown"],
])
def test_conflicting_arguments_are_rejected(options):
    with pytest.raises(SystemExit) if "unknown" in options else _nullcontext():
        assert main(options) == 2


def test_invalid_case_is_input_error(tmp_path):
    case = example_cases()["quadruple_tank_minimum_phase.json"]
    case["pumps"][0]["split"]["Tank1"] = 0.5
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(case), encoding="utf-8")
    assert main([str(path), "--check"]) == 2


class _nullcontext:
    def __enter__(self): return self
    def __exit__(self, *exc): return False
