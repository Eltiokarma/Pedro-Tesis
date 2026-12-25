"""D3.2 — detector de fase imposible por presión de saturación.

`flowsheet_consistency_audit.saturation_phase_check` avisa (categoría
`phase_saturation`, severidad `info`) cuando una corriente se declara
líquida por debajo de su presión de burbuja o vapor por encima de su
presión de rocío, a su propia temperatura.  Ver docs/D3_EJEMPLOS_WARNING.md
(sección D3.2).  Este PR no corrige ningún ejemplo: solo detecta.
"""
import examples_registry
import flowsheet_solver as F
from flowsheet_consistency_audit import (SATURATION_PRESSURE_MARGIN,
                                         SATURATION_SEVERITY,
                                         saturation_phase_check)
from flowsheet_model import Stream


def _stream(composition, T_C, P_bar, phase):
    s = Stream(id=1, name="S-prueba", src=1, dst=2, mass_flow=1000.0,
               composition=dict(composition),
               main_component=max(composition, key=composition.get),
               temperature=T_C)
    s.pressure_bar = P_bar
    s.phase = phase
    return s


def _findings(key):
    fs = examples_registry.load_example(key)
    result = F.solve(fs)
    return result, {f.target_name: f
                    for f in result.audit_report.by_category("phase_saturation")}


def test_feed_effluent_tolueno_liquido_a_250C_y_5bar_dispara():
    result, found = _findings("feed_effluent")
    f = found["S-effluent"]
    assert f.severity == SATURATION_SEVERITY == "info"
    assert f.data["reason"] == "liquid_below_bubble_pressure"
    assert abs(f.data["T_C"] - 250.0) < 0.5
    assert abs(f.data["P_bar"] - 5.013) < 1e-6
    # Psat del tolueno a 250 °C: 16,8 bar (Peng-Robinson; fuera del rango
    # Antoine de thermo_db, 35–112 °C).  Antoine extrapolado da 16,4 bar.
    assert 16.0 < f.data["p_bubble_bar"] < 17.5
    assert f.data["psat_source"] == {"toluene": "peng_robinson"}
    assert "S-hot" in found
    # Severidad info: no mueve el estado ni entra en consistency_warnings.
    assert result.overall_status == "ok"
    assert not any("phase_saturation" in w for w in result.consistency_warnings)


def test_hen_benceno_liquido_a_260C_y_6bar_dispara():
    result, found = _findings("hen")
    f = found["S-eff"]
    assert f.data["reason"] == "liquid_below_bubble_pressure"
    assert 30.0 < f.data["p_bubble_bar"] < 40.0
    assert {"S-hot", "S-eff", "S-eff2", "S-c3"} <= set(found)
    assert result.overall_status == "ok"


def test_vapor_bajo_su_rocio_dispara():
    # Tolueno vapor a 200 °C y 25 bar (hda S-2): Psat ≈ 7,5 bar.
    f, why = saturation_phase_check(_stream({"toluene": 1.0}, 200.0, 25.0, "vapor"))
    assert why == "contradice" and f is not None
    assert f.data["reason"] == "vapor_above_dew_pressure"
    assert 7.0 < f.data["p_dew_bar"] < 8.0


def test_corrientes_correctas_no_disparan():
    casos = [
        ({"toluene": 1.0}, 30.0, 5.0, "liquid"),     # líquido subenfriado
        ({"toluene": 1.0}, 250.0, 5.0, "vapor"),     # vapor sobrecalentado
        ({"water": 1.0}, 25.0, 1.013, "liquid"),
        ({"water": 1.0}, 150.0, 1.013, "vapor"),
        # H₂ (no condensable) con 2 % másico de tolueno a 40 °C y 20 bar:
        # y·P del tolueno ≈ 0,02 bar, bajo su Psat ≈ 0,08 bar.
        ({"hydrogen": 0.98, "toluene": 0.02}, 40.0, 20.0, "vapor"),
    ]
    for comp, T, P, ph in casos:
        f, why = saturation_phase_check(_stream(comp, T, P, ph))
        assert f is None and why == "ok", (comp, T, P, ph, why)


def test_saturado_dentro_del_margen_no_dispara():
    import thermo_db
    psat = thermo_db.vapor_pressure_bar("water", 90.0)   # dentro del rango Antoine
    for factor in (1.0, 1.0 + 0.8 * SATURATION_PRESSURE_MARGIN,
                   1.0 - 0.8 * SATURATION_PRESSURE_MARGIN):
        for ph in ("liquid", "vapor"):
            f, _ = saturation_phase_check(_stream({"water": 1.0}, 90.0,
                                                  psat * factor, ph))
            assert f is None, (factor, ph)


def test_componente_sin_presion_de_vapor_no_dispara():
    # Agua sola a 150 °C y 1 atm declarada líquida: dispara (control).
    f, why = saturation_phase_check(_stream({"water": 1.0}, 150.0, 1.013, "liquid"))
    assert f is not None and why == "contradice"
    # Con glucosa (sin Antoine ni datos EOS en thermo_db) no se evalúa:
    # no se inventa su presión de vapor.
    f, why = saturation_phase_check(_stream({"water": 0.8, "glucose": 0.2},
                                            150.0, 1.013, "liquid"))
    assert f is None
    assert why == "sin_datos:glucose:sin_presion_de_vapor"


def test_solo_no_condensables_no_dispara():
    f, why = saturation_phase_check(_stream({"hydrogen": 0.3, "nitrogen": 0.7},
                                            40.0, 200.0, "gas"))
    assert f is None and why == "todo_supercritico"


def test_mezcla_sin_parametros_nrtl_no_se_evalua():
    # HCl–agua: sin par NRTL, Raoult ideal daría ~12 bar a 35 °C para HCl al
    # 33 % (el real es del orden de 0,1 bar).  El detector no la evalúa.
    f, why = saturation_phase_check(_stream({"water": 0.67, "hydrogen_chloride": 0.33},
                                            35.0, 1.1, "liquid"))
    assert f is None and why == "sin_nrtl"
