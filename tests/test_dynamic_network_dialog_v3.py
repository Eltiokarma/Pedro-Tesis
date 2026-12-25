"""Editor Qt de redes con dynamic-network/v3 e importación del lienzo (tarea C3)."""
import copy
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication, QTableWidgetItem, QWidget
import pytest

import dynamic_network_dialog as ui
from dynamic_network import validate_network
from dynamic_network_multifluid_examples import example_cases as multifluid_cases
from dynamic_pfd_network_examples import synthetic_two_fluid_flowsheet

_app = QApplication.instance() or QApplication([])


def wait_until(predicate, timeout_ms=20000):
    if predicate(): return
    loop = QEventLoop()
    poll, deadline = QTimer(), QTimer()
    poll.setInterval(5); poll.timeout.connect(lambda: loop.quit() if predicate() else None)
    deadline.setSingleShot(True); deadline.timeout.connect(loop.quit)
    poll.start(); deadline.start(timeout_ms); loop.exec(); poll.stop(); deadline.stop()
    assert predicate(), "Worker did not finish"


@pytest.fixture
def dialog():
    w = ui.DynamicNetworkDialog()
    yield w
    if w._worker is not None:
        w.cancel_simulation(); wait_until(lambda: w._worker is None)
    w.close(); w.deleteLater(); _app.processEvents()


def _column(table, j):
    return [table.item(i, j).text() for i in range(table.rowCount())]


@pytest.mark.parametrize("name", sorted(multifluid_cases()))
def test_v3_examples_roundtrip_through_form(dialog, name):
    case = multifluid_cases()[name]
    dialog.set_case(case)
    assert dialog.case_from_form() == validate_network(case)
    assert _column(dialog.fluids_table, 0) == ["agua", "aceite"]
    assert "2 fluido(s)" in dialog.fluid_label.text()


def test_v3_example_loads_from_combo_and_simulates(dialog):
    index = next(i for i in range(dialog.examples.count()) if dialog.examples.itemData(i)[1] == "oil_water_recirculation.json")
    dialog.examples.setCurrentIndex(index); dialog._load_example()
    assert _column(dialog.tanks, 5) == ["aceite", "agua"]
    assert _column(dialog.exchangers, 3) == ["aceite"] and _column(dialog.exchangers, 4) == ["agua"]
    assert _column(dialog.links_table, 0) == ["tank_contact"]
    dialog.start_simulation(); wait_until(lambda: dialog._worker is None)
    assert dialog._result["summary"]["success"]
    assert set(dialog._result["audit"]["by_fluid"]) == {"agua", "aceite"}
    assert dialog.profile_table.rowCount() == 6


def test_editing_v3_fluid_properties_updates_exchanger_sides(dialog):
    dialog.set_case(multifluid_cases()["oil_water_feed.json"])
    row = _column(dialog.fluids_table, 0).index("aceite")
    dialog.fluids_table.item(row, 1).setText("2300")
    c = dialog.case_from_form()
    assert c["fluids"]["aceite"]["cp_J_kg_K"] == 2300.
    assert c["heat_exchangers"][0]["hot_fluid"]["cp_J_kg_K"] == 2300.


def test_v3_connection_between_fluids_is_rejected_with_message(dialog):
    dialog.set_case(multifluid_cases()["oil_water_recirculation.json"])
    dialog.tanks.item(1, 5).setText("aceite")      # WaterTank declara aceite: circuito incoherente
    dialog.start_simulation()
    assert dialog._worker is None
    assert "fluido" in dialog.status_label.text()


def test_add_fluid_converts_v2_to_v3_and_new_units_use_first_fluid(dialog):
    dialog._add_fluid()
    c = dialog.case_from_form()
    assert c["schema_version"] == "dynamic-network/v3"
    assert list(c["fluids"]) == ["comun", "fluido2"]
    dialog._add_tank(); dialog._add_exchanger()
    c = dialog.case_from_form()
    assert c["nodes"][-1]["fluid"] == "comun"
    assert c["heat_exchangers"][-1]["fluid"] == {"hot": "comun", "cold": "comun"}


def test_heat_links_are_editable(dialog):
    dialog._add_link()
    row = dialog.links_table.rowCount() - 1
    dialog.links_table.setItem(row, 3, QTableWidgetItem("15"))
    links = dialog.case_from_form()["heat_links"]
    assert links[-1] == {"id": f"contacto{row+1}", "first": "HotTank", "second": "ColdTank", "ua_W_K": 15.}


def test_import_flowsheet_shows_assumptions_and_starts_steady(dialog):
    fs = synthetic_two_fluid_flowsheet()
    before = copy.deepcopy(fs.to_dict())
    assert dialog.import_flowsheet(fs)
    assert fs.to_dict() == before
    c = dialog.case_from_form()
    assert c["schema_version"] == "dynamic-network/v3" and sorted(c["fluids"]) == ["toluene", "water"]
    provenances = set(_column(dialog.assumptions_table, 3))
    assert provenances == {"from_pfd", "assumed_default"}
    assert dialog.tabs.currentWidget() is dialog.assumptions_table
    assert "estacionario" in dialog.status_label.text()
    # El intercambiador distribuido (C3d, 20 celdas) cuesta ~15 veces más que el
    # agrupado: ~4,5 s en local y más de 20 s en el runner de CI con Python 3.11.
    # El plazo solo vigila cuelgues del hilo; las aserciones no cambian.
    dialog.start_simulation(); wait_until(lambda: dialog._worker is None, timeout_ms=120000)
    first, last = dialog._result["series"][0]["nodes"], dialog._result["series"][-1]["nodes"]
    assert max(abs(last[k]["temperature_K"] - first[k]["temperature_K"]) for k in first) < 1e-6
    # Loading another case clears the import assumptions.
    dialog._load_example()
    assert dialog.assumptions_table.rowCount() == 0


def test_import_rejection_keeps_current_case_and_explains(dialog):
    d = synthetic_two_fluid_flowsheet()
    d.blocks[2].eq_type = "Reactor — CSTR (agitado)"
    expected = dialog.case_from_form()
    assert not dialog.import_flowsheet(d)
    assert "reactor" in dialog.status_label.text()
    assert dialog.case_from_form() == expected


def test_import_button_reads_parent_canvas(monkeypatch):
    class Host(QWidget):
        pass
    host = Host(); host.fs = synthetic_two_fluid_flowsheet()
    w = ui.DynamicNetworkDialog(host)
    try:
        w._import_canvas()
        assert w.case_from_form()["schema_version"] == "dynamic-network/v3"
        host.fs.blocks.clear(); w._import_canvas()
        assert "No hay un diagrama" in w.status_label.text()
    finally:
        w.close(); w.deleteLater(); host.deleteLater(); _app.processEvents()
