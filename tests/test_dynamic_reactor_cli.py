import csv
import json

import pytest

import dynamic_reactor as dr
from dynamic_reactor_cli import main


def test_example_run_exports_json_and_csv_with_provenance(tmp_path):
    output, table = tmp_path / "r.json", tmp_path / "r.csv"
    assert main(["--example", "seborg_cstr", "--out", str(output), "--csv", str(table)]) == 0
    result = json.loads(output.read_text(encoding="utf-8"))
    assert result["summary"]["success"]
    with table.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == len(result["series"])
    assert all(r["classification"] == "documented_adaptation" and r["data_kind"] == "synthetic" for r in rows)
    assert all("cotejo con la fuente primaria pendiente" in r["provenance_notes"] for r in rows)
    assert rows[0]["config_sha256"] == result["metadata"]["config_sha256"]
    assert float(rows[-1]["temperature_K"]) == result["series"][-1]["temperature_K"]


@pytest.mark.parametrize("name", ["isothermal_first_order", "adiabatic_batch"])
def test_other_examples_succeed(tmp_path, name):
    assert main(["--example", name, "--out", str(tmp_path / "o.json")]) == 0


def test_case_file_and_steady_states(tmp_path):
    case = tmp_path / "case.json"
    case.write_text(json.dumps(dr.default_case()), encoding="utf-8")
    before = case.read_bytes()
    out = tmp_path / "ss.json"
    assert main([str(case), "--steady-states", "--out", str(out)]) == 0
    assert len(json.loads(out.read_text(encoding="utf-8"))["steady_states"]) == 1
    assert case.read_bytes() == before


def test_existing_output_requires_overwrite(tmp_path):
    path = tmp_path / "r.json"
    path.write_text("keep", encoding="utf-8")
    assert main(["--example", "isothermal_first_order", "--out", str(path)]) == 2
    assert path.read_text(encoding="utf-8") == "keep"
    assert main(["--example", "isothermal_first_order", "--out", str(path), "--overwrite"]) == 0
    assert json.loads(path.read_text(encoding="utf-8"))["summary"]["success"]


@pytest.mark.parametrize("flag", ["--out", "--csv"])
@pytest.mark.parametrize("overwrite", [False, True])
def test_output_cannot_replace_input(tmp_path, flag, overwrite):
    path = tmp_path / "case.json"
    path.write_text(json.dumps(dr.default_case()), encoding="utf-8")
    before = path.read_bytes()
    assert main([str(path), flag, str(path)] + (["--overwrite"] if overwrite else [])) == 2
    assert path.read_bytes() == before


@pytest.mark.parametrize("args", [
    ["case.json", "--example", "seborg_cstr"],
    ["--steady-states", "--csv", "x.csv"],
    ["--out", "same.json", "--csv", "same.json"],
])
def test_incompatible_arguments_are_rejected(args):
    assert main(args) == 2


def test_unknown_example_is_rejected_by_argparse():
    with pytest.raises(SystemExit) as exc:
        main(["--example", "unknown"])
    assert exc.value.code == 2


def test_invalid_case_is_input_error(tmp_path):
    path = tmp_path / "bad.json"
    config = dr.default_case()
    config["reactor"]["volume_m3"] = -1.
    path.write_text(json.dumps(config), encoding="utf-8")
    assert main([str(path)]) == 2
    path.write_text("{no es json", encoding="utf-8")
    assert main([str(path)]) == 2


def test_temperature_limit_exits_one_and_keeps_partial_evidence(tmp_path):
    path, out = tmp_path / "case.json", tmp_path / "out.json"
    config = json.loads(json.dumps(dr.default_case()))
    config["inputs"]["external_heat_W"] = -2e5
    config["simulation"]["min_temperature_K"] = 280.
    path.write_text(json.dumps(config), encoding="utf-8")
    assert main([str(path), "--out", str(out)]) == 1
    result = json.loads(out.read_text(encoding="utf-8"))
    assert result["summary"]["stop_reason"] == "temperature_low" and result["diagnostics"]
