"""C1b: the calibration workbench loads, fits and exports dynamic-tank/v3 studies.

Uses the repository's synthetic v3 demonstration (verdad sintética por
exponencial matricial; no son mediciones) through the dialog's own worker
threads, and checks that thermal-loop rejections are explained in Spanish.
"""
import json
import os
import shutil
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QEventLoop, QTimer
from PySide6.QtWidgets import QApplication, QFileDialog

from dynamic_calibration_dialog import (
    DynamicCalibrationDialog, _PARAMETER_LABELS, _VARIABLE_LABELS, _rejection_hint,
)
from dynamic_study import OBSERVABLES, PARAMETER_UNITS

_app = QApplication.instance() or QApplication([])
_ROOT = Path(__file__).resolve().parents[1]
_V1 = _ROOT / "data" / "calibration_examples"
_V3 = _V1 / "thermal_loop"
# Synthetic truth of the v3 demonstration (data/calibration_examples/thermal_loop/README.md).
_TRUTH = {"utility_loop.ua_ambient_W_K": 40.0, "utility_loop.heater_efficiency": 0.90}


def _wait_until(predicate, timeout_ms=5000):
    if predicate():
        return
    loop = QEventLoop()
    poll = QTimer()
    poll.setInterval(5)
    poll.timeout.connect(lambda: loop.quit() if predicate() else None)
    deadline = QTimer()
    deadline.setSingleShot(True)
    deadline.timeout.connect(loop.quit)
    poll.start()
    deadline.start(timeout_ms)
    loop.exec()
    poll.stop()
    deadline.stop()
    assert predicate(), "Qt worker did not settle before timeout"


@pytest.fixture
def widget():
    dialog = DynamicCalibrationDialog()
    yield dialog
    if dialog._worker is not None:
        dialog.cancel_calibration()
        _wait_until(lambda: dialog._worker is None, 60000)
    dialog.close()
    dialog.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    _app.processEvents()


def _column(table, column):
    return [table.item(row, column).text() for row in range(table.rowCount())]


def test_every_backend_parameter_and_observable_has_a_spanish_label():
    assert set(PARAMETER_UNITS) <= set(_PARAMETER_LABELS)
    assert set(OBSERVABLES) <= set(_VARIABLE_LABELS)


def test_v3_demo_button_loads_study_with_thermal_loop_scope(widget):
    widget.thermal_loop_example_button.click()
    _wait_until(lambda: widget._worker is None and widget._study is not None)
    assert widget._study_path == (_V3 / "study.json").resolve()
    preview = widget.study_view.toPlainText()
    assert "dynamic-tank/v3" in preview
    assert "Circuito térmico finito (v3)" in preview
    assert "UA depósito de servicio–ambiente" in preview
    assert "Eficiencia térmica del calentador" in preview
    assert "adimensional" in preview and "0.495 1;" not in preview
    assert "depósito de servicio (= suministro)" in preview
    assert "encienden y apagan el calentador" in preview
    assert "sintéticos" in widget.provenance_label.text()
    assert widget.run_button.isEnabled()


def test_v1_demo_still_loads_without_thermal_loop_section(widget):
    widget.example_button.click()
    _wait_until(lambda: widget._worker is None and widget._study is not None)
    preview = widget.study_view.toPlainText()
    assert "dynamic-tank/v1" in preview
    assert "Circuito térmico finito" not in preview


def test_v3_demo_fits_in_worker_shows_results_and_exports_v3_case(widget, monkeypatch, tmp_path):
    widget.set_study(_V3 / "study.json")
    widget.start_calibration()
    assert widget._worker is not None and not widget.thermal_loop_example_button.isEnabled()
    _wait_until(lambda: widget._worker is None, 150000)
    summary = widget._result["summary"]
    assert summary["status"] == "ok" and summary["validation_status"] == "criteria_met"
    assert "Ajuste completado" in widget.status_label.text()
    assert _column(widget.parameter_table, 0) == [
        "UA depósito de servicio–ambiente", "Eficiencia térmica del calentador"]
    assert _column(widget.parameter_table, 1) == ["W/K", "adimensional"]
    for item in widget._result["parameters"]:
        assert abs(item["value"] / _TRUTH[item["path"]] - 1) <= 0.03
    variables = set(_column(widget.metrics_table, 2))
    assert _VARIABLE_LABELS["utility_reservoir_temperature_K"] in variables
    assert "Validación reservada" in _column(widget.metrics_table, 1)
    assert "Circuito térmico v3" in widget.diagnostics_view.toPlainText()
    assert widget.export_case_button.isEnabled() and widget.case_combo.count() == 3

    offered = []
    target = tmp_path / "ajustado.json"

    def save(_parent, _title, default, _filter):
        offered.append(default)
        return str(target), "JSON (*.json)"

    monkeypatch.setattr(QFileDialog, "getSaveFileName", save)
    widget._export_case()
    assert offered == ["circuito_ajustado.json"]
    case = json.loads(target.read_text(encoding="utf-8"))
    assert case["schema_version"] == "dynamic-tank/v3"
    fitted = {item["path"]: item["value"] for item in widget._result["parameters"]}
    assert case["utility_loop"]["ua_ambient_W_K"] == pytest.approx(fitted["utility_loop.ua_ambient_W_K"])
    assert case["utility_loop"]["heater_efficiency"] == pytest.approx(
        fitted["utility_loop.heater_efficiency"])


def _study_copy(tmp_path, source, edit_study=None, edit_case=None):
    for item in source.iterdir():
        if item.suffix in (".json", ".csv"):
            shutil.copy(item, tmp_path)
    study_path = tmp_path / "study.json"
    study = json.loads(study_path.read_text(encoding="utf-8"))
    if edit_study:
        edit_study(study, tmp_path)
    study_path.write_text(json.dumps(study), encoding="utf-8")
    if edit_case:
        first = tmp_path / study["experiments"][0]["case_file"]
        case = json.loads(first.read_text(encoding="utf-8"))
        edit_case(case)
        first.write_text(json.dumps(case), encoding="utf-8")
    return study_path


def _loop_param_on_v1(study, _tmp):
    study["parameters"] = [{"path": "utility_loop.ua_ambient_W_K",
                            "initial": 22.0, "lower": 2.0, "upper": 120.0}]


def _reservoir_on_v1(study, _tmp):
    study["observables"]["utility_reservoir_temperature_K"] = dict(
        study["observables"]["tank_temperature_K"])


def _supply_observable(study, _tmp):
    study["observables"]["utility_supply_temperature_K"] = dict(
        study["observables"]["tank_temperature_K"])


def _fixed_loop_mass(study, _tmp):
    study["parameters"][0] = {"path": "utility_loop.mass_kg",
                              "initial": 50.0, "lower": 10.0, "upper": 100.0}


def _efficiency_above_one(study, _tmp):
    study["parameters"][1]["upper"] = 1.2


def _mixed_schemas(study, tmp):
    shutil.copy(_V1 / "cal_hot.json", tmp / "v1_case.json")
    study["experiments"][1]["case_file"] = "v1_case.json"


def _pi_enabled(case):
    case["controller"]["enabled"] = True
    # A PI case cannot also prescribe valve steps; keep the remaining inputs.
    for event in case["events"]:
        event["changes"].pop("valve_opening", None)
    case["events"] = [event for event in case["events"] if event["changes"]]


@pytest.mark.parametrize("source, edit_study, edit_case, expected", [
    (_V1, _loop_param_on_v1, None, "solo existen en casos dynamic-tank/v3"),
    (_V1, _reservoir_on_v1, None, "solo se observa en casos"),
    (_V3, _supply_observable, None, "utility_supply_temperature_K no se acepta"),
    (_V3, _fixed_loop_mass, None, "entradas declaradas fijas"),
    (_V3, _efficiency_above_one, None, "dentro de (0, 1]"),
    (_V3, _mixed_schemas, None, "no mezcla esquemas"),
    (_V3, None, _pi_enabled, "PI deshabilitado"),
])
def test_v3_rejections_are_explained_and_keep_technical_detail(
        widget, tmp_path, source, edit_study, edit_case, expected):
    widget.set_study(_V3 / "study.json")
    previous = widget._study_path
    path = _study_copy(tmp_path, source, edit_study, edit_case)
    widget._load_path(path)
    _wait_until(lambda: widget._worker is None, 30000)
    assert expected in widget.status_label.text()
    detail = widget.diagnostics_view.toPlainText()
    assert expected in detail and "Detalle técnico: ValueError:" in detail
    # A rejected manifest never replaces the reviewed study.
    assert widget._study_path == previous


def test_unrelated_errors_are_shown_unchanged():
    assert _rejection_hint("ValueError: experiments: two to 12 experiments required") is None
