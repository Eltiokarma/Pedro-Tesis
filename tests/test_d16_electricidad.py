"""D16: la electricidad de las máquinas se cobra o acredita una sola vez.

Hallazgos COB-04, COB-12 y COB-19 de docs/auditoria_ejemplos_2026-12/COBROS.md.
"""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import equipment_ports as ep                       # noqa: E402
import flowsheet_solver as fsv                     # noqa: E402
from flowsheet_export import compute_utilities_from_duties  # noqa: E402
from flowsheet_model import Block, Flowsheet, Stream        # noqa: E402

EJEMPLOS = os.path.join(os.path.dirname(__file__), "..", "data", "examples")


def _resuelto(clave):
    with open(os.path.join(EJEMPLOS, f"{clave}.json"), encoding="utf-8") as f:
        fs = Flowsheet.from_dict(json.load(f))
    fsv.solve(fs)
    _, resumen = compute_utilities_from_duties(fs)
    return ({b.name: b for b in fs.blocks.values()},
            {fila[0]: fila for fila in resumen})


# ── COB-04: una sola pérdida ─────────────────────────────────────────

@pytest.mark.parametrize("clave, tag, servicio", [
    ("axial_compressor", "K-101", "electricity"),
    ("blower", "FN-101", "electricity"),
    ("steam_turbine", "TB-101", "electricity_generated"),
    ("gas_expander", "TB-102", "electricity_generated"),
])
def test_maquina_de_gas_una_sola_perdida(clave, tag, servicio):
    """kWh = duty × 8 760 h, y el duty lleva el 0,95 frente al gas."""
    bloques, filas = _resuelto(clave)
    b, fila = bloques[tag], filas[tag]
    w_gas = abs(b._gas_work_kW)
    esperado = w_gas * 0.95 if b.duty < 0 else w_gas / 0.95
    assert fila[1] == servicio
    assert fila[3] == pytest.approx(esperado * 8760.0, rel=1e-9)


def test_bomba_de_proceso_conserva_su_unica_perdida():
    """Su duty es potencia al eje: el 0,85 del motor se aplica una vez."""
    bloques, filas = _resuelto("letdown")
    assert filas["P-101"][3] == pytest.approx(
        bloques["P-101"].duty * 8760.0 / 0.85, rel=1e-9)


def _un_equipo(eq_type, fase, comp, dp, **kw):
    fs = Flowsheet()
    fs.blocks = {
        1: Block(id=1, name="A", eq_type="Storage tank — cone roof", S=1.0),
        2: Block(id=2, name="M", eq_type=eq_type, S=1.0, efficiency=0.65,
                 delta_p_bar=dp, **kw),
        3: Block(id=3, name="B", eq_type="Storage tank — cone roof", S=1.0),
    }
    fs.streams = {
        i: Stream(id=i, name=f"S-{i}", src=i - 9, dst=i - 8, mass_flow=50000.0,
                  composition=comp, main_component=next(iter(comp)),
                  temperature=30.0, pressure_bar=1.5, phase=fase)
        for i in (10, 11)}
    return fs


def test_bomba_auxiliar_una_sola_perdida():
    """size_aux_circulation_pumps ya convierte a kW eléctricos (0,95)."""
    fs = _un_equipo("Pump — centrifugal", "liquid", {"water": 1.0}, 2.0,
                    auto_aux=True)
    fsv.size_aux_circulation_pumps(fs)
    duty = fs.blocks[2].duty
    assert duty > 0
    _, resumen = compute_utilities_from_duties(fs)
    assert resumen[0][3] == pytest.approx(duty * 8760.0, rel=1e-9)


def test_ventilador_sin_modelo_calorico_tambien_es_electrico():
    """La fórmula de respaldo entrega la misma convención que el modelo."""
    potencia = {}
    for eq in ("Fan — centrifugal radial", "Pump — centrifugal"):
        fs = _un_equipo(eq, "gas", {"nitrogen": 1.0}, 0.05)
        fsv.solve_pressure_propagation(fs)
        potencia[eq[:3]] = fs.blocks[2].duty
    assert potencia["Pum"] > 0
    assert potencia["Fan"] == pytest.approx(potencia["Pum"] / 0.95, rel=1e-6)


# ── COB-12: la turbina acredita lo que genera ────────────────────────

@pytest.mark.parametrize("clave", ["rankine", "nuclear"])
def test_turbina_de_ciclo_acredita_su_electricidad(clave):
    bloques, filas = _resuelto(clave)
    assert "TUR-101" in filas, "la turbina genera y no tiene fila"
    fila = filas["TUR-101"]
    assert fila[1] == "electricity_generated"
    assert fila[3] == pytest.approx(-bloques["TUR-101"].duty * 8760.0)
    assert fila[4] < 0.0      # ingreso


# ── COB-19: la electricidad fija se declara en kWh ───────────────────

def test_filas_electricas_de_opex_extras_en_kwh():
    import examples_registry as reg
    filas = []
    for clave in (e["clave"] for e in reg.list_examples()):
        with open(os.path.join(EJEMPLOS, f"{clave}.json"),
                  encoding="utf-8") as f:
            for ex in json.load(f).get("opex_extras", []):
                if ex["name"].lower().startswith(("energía eléctrica",
                                                  "electricidad")):
                    filas.append((clave, ex["units"]))
    # siete: D11 quitó la de urea, que repetía el servicio del compresor
    assert len(filas) >= 7
    assert {u for _, u in filas} == {ep.UTILITIES["electricity"]["units"]}
