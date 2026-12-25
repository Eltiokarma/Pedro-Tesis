"""Tipos de equipo fuera del catálogo (auditoría 3, hallazgo 7).

`salt_crystal` escribía «Pump - centrifugal» (guion ASCII) en vez de
«Pump — centrifugal» (raya): TK-101, P-101 y EV-101 costaban 0 y la bomba
se cobraba como vapor LP, sin que el solver avisara.  Ahora el auditor
marca `unknown_eq_type` (warning) y ningún ejemplo usa un tipo desconocido.
"""
import copy
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import capex  # noqa: E402
import examples_registry as reg  # noqa: E402
import flowsheet_export as fx  # noqa: E402
import flowsheet_solver as fsv  # noqa: E402
from flowsheet_consistency_audit import (  # noqa: E402
    audit_flowsheet, known_eq_types)


def test_ningun_ejemplo_usa_un_tipo_fuera_del_catalogo():
    known = known_eq_types()
    items = reg.list_examples()
    assert len(items) == 66
    unknown = []
    for item in items:
        fs = reg.load_example(item["clave"])
        unknown += [(item["clave"], b.name, b.eq_type)
                    for b in fs.blocks.values() if b.eq_type not in known]
    assert unknown == []


@pytest.fixture(scope="module")
def salt():
    fs = reg.load_example("salt_crystal")
    res = fsv.solve(fs)
    return fs, res


def test_salt_crystal_cuesta_todos_sus_equipos(salt):
    fs, res = salt
    assert res.overall_status == "ok"
    fci = capex.compute_fci(fs)
    assert fci["zero_cost_blocks"] == []
    # golden: 1 036 891 USD (antes 238 523 con tres equipos a costo 0)
    assert fci["sum_cbm"] == pytest.approx(1036891.16, rel=1e-6)
    _rows, summary = fx.compute_utilities_from_duties(fs)
    util = {name: key for name, key, *_ in summary}
    assert util["P-101"] == "electricity"


def test_tipo_desconocido_avisa_y_sugiere_la_raya(salt):
    fs, _res = salt
    fs = copy.deepcopy(fs)
    pump = next(b for b in fs.blocks.values() if b.name == "P-101")
    pump.eq_type = "Pump - centrifugal"
    f = [x for x in audit_flowsheet(fs).findings
         if x.category == "unknown_eq_type"]
    assert len(f) == 1
    assert f[0].severity == "warning" and f[0].target_name == "P-101"
    assert "«Pump — centrifugal»" in f[0].message
    # sin equivalente con raya: avisa sin sugerencia
    pump.eq_type = "Bomba inventada"
    f = [x for x in audit_flowsheet(fs).findings
         if x.category == "unknown_eq_type"]
    assert len(f) == 1 and "Quiso decir" not in f[0].message


def test_tipo_desconocido_deja_el_estado_en_warning():
    fs = reg.load_example("salt_crystal")
    pump = next(b for b in fs.blocks.values() if b.name == "P-101")
    pump.eq_type = "Pump - centrifugal"
    res = fsv.solve(fs)
    assert res.overall_status == "warning"
    assert any("[unknown_eq_type]" in w for w in res.consistency_warnings)


def test_tipos_solo_de_puertos_son_conocidos():
    known = known_eq_types()
    assert {"Ambient", "Utility header", "Valve — control globe"} <= known
