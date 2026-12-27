"""Coma decimal en los inspectores (UI 4): «1,5» se guardaba como 15."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication, QLineEdit, QMessageBox


import flowsheet_units as funits
from block_inspector import BlockInspectorPanel
from flowsheet_model import Block, Flowsheet, Stream
from stream_inspector import StreamInspectorPanel


@pytest.mark.parametrize("texto,valor", [
    ("1,5", 1.5), ("1.5", 1.5), ("-0,25", -0.25), ("1,234", 1.234),
    ("1.234,5", 1234.5), ("1,234.5", 1234.5), ("1 234,5", 1234.5),
    ("1\u202f234\u00a0567", 1234567.0), ("1.234.567", 1234567.0),
    ("1,234,567", 1234567.0), ("1.234.567,8", 1234567.8), ("1e3", 1000.0),
    ("12000", 12000.0),
])
def test_numero_valido(texto, valor):
    assert float(funits.normalizar_numero(texto)) == valor
    # los dos inspectores leen igual
    assert float(BlockInspectorPanel._parse_num(texto)) == valor
    assert float(StreamInspectorPanel._parse_num(texto)) == valor


@pytest.mark.parametrize("texto", ["1,2,3", "1.2.3", "12,34.5", "1,5.3,2",
                                   "abc", "1234,567,890"])
def test_texto_ambiguo_no_se_convierte_en_otro_numero(texto):
    with pytest.raises(ValueError):
        float(funits.normalizar_numero(texto))


def test_vacio():
    assert funits.normalizar_numero("") == ""
    assert funits.normalizar_numero(None) == ""


def test_guardar_bloque_y_corriente_con_coma():
    QApplication.instance() or QApplication([])
    fs = Flowsheet()
    fs.blocks[1] = Block(id=1, name="P-1", eq_type="Pump — centrifugal",
                         S=10.0)
    fs.blocks[2] = Block(id=2, name="P-2", eq_type="Pump — centrifugal",
                         S=10.0)
    p = BlockInspectorPanel()
    p.load_block(fs.blocks[1], fs, lambda: None)
    p._fields["S"].setValue("1,5")
    p._apply_to_block()
    assert p.block.S == 1.5
    p._fields["S"].setValue("1,2,3")      # ilegible: conserva el dato
    p._apply_to_block()
    assert p.block.S == 1.5

    s = fs.streams[3] = Stream(id=3, name="S-1", src=1, dst=2)
    q = StreamInspectorPanel()
    q.load_stream(s, fs)
    q._switch_section("termo")
    q._fields["temperature"].setValue("60,5")
    q._apply_to_stream()
    assert s.temperature == 60.5
