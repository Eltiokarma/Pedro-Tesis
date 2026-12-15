"""tests/test_auditoria_ui3_menores.py — auditoría UI 3, §4.3 «Menores».

Un test (o un grupo chico) por ítem del Frente B del roadmap (B1–B8).
Como en `tests/test_auditoria_ui3_superficies.py`, lo de layout se
prueba MIDIENDO y lo de comportamiento ejerciendo el widget real.
Capturas antes/después: `tools/capturas_frente_b.py`.
"""
import os
import sys

import pytest

_PARENT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PARENT not in sys.path:
    sys.path.insert(0, _PARENT)

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

pytest.importorskip("PySide6")

import tokens

# Ancho que recibe una tarjeta del Diagnóstico con el inspector a su
# ancho por defecto (mismo valor que test_auditoria_ui3_superficies).
_ANCHO_TARJETA = 280


@pytest.fixture(scope="module")
def app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.fixture
def tema_restaurado():
    previo = tokens._PREFS["theme"]
    yield
    tokens.apply_preferences(theme=previo)
    tokens._PrefsBus.emit()


@pytest.fixture(scope="module")
def spec_atomos(app):
    import examples_registry as reg
    import flowsheet_solver as fsv
    import inspector_evidence as ev
    fs = reg.load_example("sulfuric")
    fsv.solve(fs)
    r = next(b for b in fs.blocks.values() if b.name == "R-101")
    return ev.atom_balance_book_spec(r, fs)


# ─────────────── B1 · IN/OUT del balance de átomos se apilan ───────────────

def test_b1_balance_de_atomos_cabe_en_la_tarjeta(app, spec_atomos):
    """Las cajas IN/OUT lado a lado pedían 300-337 px contra los 280 de
    la tarjeta: el Diagnóstico scrolleaba de costado.  Bajo ~360 px se
    apilan; con espacio vuelven a ir lado a lado.

    Lo que queda —la fila de totales, ~296 px por la grilla del bundle
    (1.05 · .8 · .8 · .62 · 40 px)— no es de B1 y está anotado en el
    roadmap: acá se exige que la procedencia ya no sea la que manda."""
    from PySide6.QtWidgets import QBoxLayout
    from book_table import AtomBalanceCard
    w = AtomBalanceCard(spec_atomos)
    bloques = [w.layout().itemAt(i).widget()
               for i in range(w.layout().count())]
    provs = [b.layout().itemAt(1).widget() for b in bloques
             if b.layout() is not None and b.layout().count() == 2
             and b.layout().itemAt(1).widget().layout() in w._prov_lays]
    assert provs, "no se encontraron las cajas de procedencia"
    for prov in provs:
        assert prov.minimumSizeHint().width() <= _ANCHO_TARJETA, \
            f"IN/OUT exigen {prov.minimumSizeHint().width()} px"
    totales = max(b.layout().itemAt(0).widget().minimumSizeHint().width()
                  for b in bloques if b.layout() is not None
                  and b.layout().count() == 2
                  and b.layout().itemAt(1).widget() in provs)
    assert w.minimumSizeHint().width() <= max(totales, _ANCHO_TARJETA) + 2
    w.resize(_ANCHO_TARJETA, w.sizeHint().height())
    w.show()
    app.processEvents()
    assert w._prov_lays
    assert all(pg.direction() == QBoxLayout.TopToBottom
               for pg in w._prov_lays)
    w.resize(480, w.sizeHint().height())
    app.processEvents()
    assert all(pg.direction() == QBoxLayout.LeftToRight
               for pg in w._prov_lays)
    w.close()


# ─────────────── B2 · la nota de Wang-Henke no muestra internos ───────────────

def test_b2_nota_wang_henke_sin_nombre_interno():
    """La nota decía «misma fuente de datos: _wh_result»: un atributo
    privado de Python impreso para el estudiante."""
    import types
    import distillation_wanghenke as wh
    import inspector_evidence as ev
    comps = ["benzene", "toluene"]
    r = wh.wang_henke(comps, [0.5, 0.5], F=10.0 / 3600.0, T_feed_K=380.0,
                      P_bar=1.013, N=8, feed_stage=4, D_over_F=0.5,
                      R=1.8, max_iter=80)
    r.update(feed_stage=4, _comps=comps)
    b = types.SimpleNamespace(_wh_result=r, column_LK="benzene",
                              column_HK="toluene", column_active=True)
    spec = ev.wh_stage_book_spec(b, None)
    visibles = [spec["note"], spec["source"], spec["kicker"]] + \
        [str(v) for _k, v in spec["context"]]
    assert not any("_wh_result" in t for t in visibles), visibles
    assert "Wang-Henke" in spec["note"]
