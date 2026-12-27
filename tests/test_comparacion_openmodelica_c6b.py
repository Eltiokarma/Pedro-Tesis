"""C6b: comparación ejecutada contra OpenModelica de presiones, reactor, gravedad y recipiente.

Sin ``omc`` las pruebas que lo ejecutan se omiten (skip); las de traducción de casos,
estado «omitido» y evidencia registrada corren siempre.
"""
import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import comparar_openmodelica_c6b as c6b  # noqa: E402

EVIDENCE = ROOT / "outputs" / "comparacion_openmodelica_c6b.json"


def _spec(case_id):
    return next(s for s in c6b.comparison_cases() if s["id"] == case_id)


def test_sin_omc_informa_omitido_y_no_rompe(monkeypatch, capsys):
    monkeypatch.setattr(c6b.c6, "find_omc", lambda: None)
    assert c6b.main([]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "omitido"
    assert c6b.main(["--require-omc"]) == 3


def test_cubre_los_cuatro_modulos():
    modules = {s["module"] for s in c6b.comparison_cases()}
    assert modules == {"dynamic-pressure-network/v1", "dynamic-reactor/v1", "dynamic-gravity-network/v1",
                       "dynamic-phase-vessel/v1"}
    assert all((c6b.MODELS / s["file"]).exists() for s in c6b.comparison_cases())


def test_eventos_de_la_planta_de_presiones_por_tramos():
    spec = _spec("presion_planta_eventos")
    mods = spec["modifiers"](spec["case"])
    assert mods["tEv"] == [200.0, 400.0, 600.0]
    assert mods["s_seq"] == [1.0, 1.0, 0.0, 0.0]
    assert mods["a2_seq"] == [0.5, 0.5, 0.5, 0.0] and mods["a3_seq"] == [0.5, 0.5, 0.5, 0.0]
    assert mods["Tsump_seq"] == [293.15, 323.15, 323.15, 323.15]


def test_ciclo_limite_parte_fuera_del_equilibrio_y_cambia_la_camisa():
    spec = _spec("reactor_ciclo_limite")
    mods = spec["modifiers"](spec["case"])
    assert mods["Tc_seq"] == [305.0, 290.0] and mods["tEv"] == [1200.0]
    assert (mods["CA0"], mods["T0"]) == (500.0, 350.0)
    assert c6b.thresholds(spec)["temperature_K"] == (1e-3, 1e-5)


def test_topologia_distinta_del_modelo_falla():
    spec = _spec("presion_dos_tanques")
    case = copy.deepcopy(spec["case"])
    case["elements"][1]["target"] = "Low"
    case["elements"][1]["source"] = "Mid"
    case["tanks"][1]["id"] = "Alto"
    with pytest.raises(ValueError):
        spec["modifiers"](case)
    spec = _spec("gravedad_cuadruple_tanque")
    case = copy.deepcopy(spec["case"])
    case["outlets"][2]["target"] = None
    with pytest.raises(ValueError, match="no coincide"):
        spec["modifiers"](case)


def test_evidencia_registrada_de_la_ejecucion_real():
    report = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    assert report["status"] == "ejecutado" and report["success"] is True
    assert report["classification"] == "comparison_between_simulators"
    assert report["openmodelica"]["omc_version"].startswith("v1.")
    ids = {case["id"] for case in report["cases"]}
    assert {"presion_planta_eventos", "reactor_ciclo_limite", "gravedad_cuadruple_tanque"} <= ids
    for case in report["cases"]:
        assert case["passed"] and all(case["checks"].values())
        for run in case["runs"].values():
            assert run["omc_solver_stats"]["solver"] == run["omc_method"]
        for revision in case["criterion_revisions"]:
            assert revision["original"]["met"] is False and revision["revised"]["met"] is True


@pytest.mark.skipif(c6b.c6.find_omc() is None, reason="OpenModelica (omc) no instalado")
def test_omc_reproduce_la_mezcla_por_gravedad_con_evento(tmp_path):
    report = c6b.run_comparison(c6b.c6.find_omc(), workdir=tmp_path, only=["gravedad_mezcla"])
    case = report["cases"][0]
    assert report["success"], case["checks"]
    assert case["runs"]["nominal_ida"]["omc_solver_stats"]["time_events"] == 1
