"""C6: comparación ejecutada contra OpenModelica.

Sin ``omc`` las pruebas que lo ejecutan se omiten (skip); las de traducción de
parámetros, malla común, estado «omitido» y evidencia registrada corren siempre.
"""
import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import comparar_openmodelica as c6  # noqa: E402

EVIDENCE = ROOT / "outputs" / "comparacion_openmodelica.json"


def _spec(case_id):
    return next(s for s in c6.comparison_cases() if s["id"] == case_id)


def test_sin_omc_informa_omitido_y_no_rompe(monkeypatch, capsys):
    monkeypatch.setattr(c6, "find_omc", lambda: None)
    assert c6.main([]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "omitido"
    assert c6.main(["--require-omc"]) == 3


def test_malla_de_salida_contiene_los_muestreos():
    assert c6.output_intervals(269.2, 1.0) == 1346
    assert c6.output_intervals(180.0, 2.0) == 90


def test_modificadores_del_intercambiador_siguen_los_eventos():
    spec = _spec("intercambiador_msl_contracorriente")
    mods = spec["modifiers"](spec["case"])
    assert mods["N"] == 20 and mods["contracorriente"] is True and mods["nEv"] == 3
    assert mods["tEv"] == [20.0, 60.0, 90.0]
    assert mods["Thin_seq"] == [360.0, 340.0, 340.0, 340.0]
    assert mods["wh_seq"] == [0.2, 0.2, 0.0, 0.2]
    assert len(mods["Th0"]) == 20


def test_topologia_distinta_del_modelo_falla():
    spec = _spec("red_recirculacion")
    case = copy.deepcopy(spec["case"])
    case["heat_links"] = []
    with pytest.raises(ValueError, match="no coincide"):
        spec["modifiers"](case)
    spec = _spec("red_cascada")
    case = copy.deepcopy(spec["case"])
    case["edges"][1]["mass_flow_kg_s"] = 0.5
    with pytest.raises(ValueError, match="no coincide"):
        spec["modifiers"](case)


def test_evidencia_registrada_de_la_ejecucion_real():
    report = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    assert report["status"] == "ejecutado" and report["success"] is True
    assert report["comparison_with_external_simulator_executed"] is True
    assert report["classification"] == "comparison_between_simulators"
    assert report["openmodelica"]["omc_version"].startswith("v1.")
    ids = {case["id"] for case in report["cases"]}
    assert {"red_recirculacion", "intercambiador_msl_contracorriente"} <= ids
    for case in report["cases"]:
        assert case["passed"] and all(case["checks"].values())
        for run in case["runs"].values():
            assert run["omc_solver_stats"]["solver"] == run["omc_method"]


@pytest.mark.skipif(c6.find_omc() is None, reason="OpenModelica (omc) no instalado")
def test_omc_reproduce_la_recirculacion_con_eventos(tmp_path):
    report = c6.run_comparison(c6.find_omc(), workdir=tmp_path, only=["red_recirculacion"])
    case = report["cases"][0]
    assert report["success"], case["checks"]
    nominal = case["runs"]["nominal_ida"]
    assert nominal["difference"]["temperature_K"]["max_abs"] < c6.TOLERANCES["nominal_temperature_max_abs_K"]
    assert nominal["omc_solver_stats"]["time_events"] == 2
