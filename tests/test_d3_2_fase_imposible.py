"""D3.2 — detector de fase imposible por presión de saturación.

`flowsheet_consistency_audit.saturation_phase_check` avisa (categoría
`phase_saturation`, severidad `warning` desde la corrección de los
ejemplos) cuando una corriente se declara líquida por debajo de su presión
de burbuja o vapor por encima de su presión de rocío, a su propia
temperatura.  Ver docs/D3_EJEMPLOS_WARNING.md (secciones «D3.2 — Detector»
y «D3.2 — Corrección de los ejemplos»).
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


def _solve_fs(fs):
    result = F.solve(fs)
    return result, {f.target_name: f
                    for f in result.audit_report.by_category("phase_saturation")}


# Ejemplos corregidos en D3.2 (presión o fase): ya no disparan.  Tabla y
# justificación por corriente en docs/D3_EJEMPLOS_WARNING.md.
CORREGIDOS = {
    "feed_effluent": "ok",   # P-101 4 → 20 bar: tolueno líquido a 250 °C y 21 bar
    "hen": "ok",             # P-101 5 → 40 bar: benceno líquido a 260 °C y 41 bar
    "hda": "ok",             # S-2 líquido; T-101 a 1,013 bar (S-7, S-8)
    "hda_full": "ok",        # S-9 vapor; tope de T-102 (S-10) a 1,013 bar
    "reformer_whb": "ok",    # S-frio bifásico (condensa agua)
    "quimpac": "ok",         # S-cl2-cold bifásico (condensa agua)
    "talara": "warning",     # C-syngas-enfriado bifásico; el warning es model_scope
}


def test_ejemplos_corregidos_ya_no_disparan():
    for key, status in CORREGIDOS.items():
        result, found = _findings(key)
        assert found == {}, (key, sorted(found))
        assert result.overall_status == status, (key, result.overall_status)
        assert not any(w.startswith("[phase_saturation]")
                       for w in result.consistency_warnings), key


def test_hno3_A11_corregido_y_A9b_queda_pendiente():
    # A11-NOx-ox (salida de R-301 a 40 °C) pasa a bifásica.  A9b-gas-NOx es
    # la salida gaseosa del separador V-201: su corrección pide cambiar el
    # reparto del separador (pendiente, §8 del roadmap).
    result, found = _findings("hno3")
    assert set(found) == {"A9b-gas-NOx"}
    assert found["A9b-gas-NOx"].severity == "warning"
    assert result.overall_status == "warning"


def test_feed_effluent_con_la_presion_vieja_dispara_warning():
    # La corriente imposible de antes (tolueno líquido a 250 °C y 5 bar),
    # reconstruida sobre el ejemplo corregido: ahora es warning y mueve el
    # estado.
    fs = examples_registry.load_example("feed_effluent")
    pump = next(b for b in fs.blocks.values() if b.name == "P-101")
    pump.delta_p_bar = 4.0
    result, found = _solve_fs(fs)
    f = found["S-effluent"]
    assert f.severity == SATURATION_SEVERITY == "warning"
    assert f.data["reason"] == "liquid_below_bubble_pressure"
    assert abs(f.data["T_C"] - 250.0) < 0.5
    assert abs(f.data["P_bar"] - 5.013) < 1e-6
    # Psat del tolueno a 250 °C: 16,8 bar (Peng-Robinson; fuera del rango
    # Antoine de thermo_db, 35–112 °C).  Antoine extrapolado da 16,4 bar.
    assert 16.0 < f.data["p_bubble_bar"] < 17.5
    assert f.data["psat_source"] == {"toluene": "peng_robinson"}
    assert "S-hot" in found
    assert result.overall_status == "warning"
    assert any(w.startswith("[phase_saturation] S-effluent")
               for w in result.consistency_warnings)


def test_corriente_sintetica_imposible_es_warning():
    # Benceno líquido a 260 °C y 6 bar (el hen de antes): Psat 34 bar.
    f, why = saturation_phase_check(_stream({"benzene": 1.0}, 260.0, 6.013, "liquid"))
    assert why == "contradice"
    assert f.severity == "warning"
    assert 30.0 < f.data["p_bubble_bar"] < 40.0


def test_reparto_bifasico_declarado_satura_el_vapor():
    # Las corrientes que pasaron a bifásicas declaran qué fracción de cada
    # especie va en el vapor.  El agua del vapor debe quedar a su presión de
    # saturación (IF97) con los no condensables (Dalton): ni sobresaturada
    # (eso sería esconder la fase imposible) ni seca.
    import steam_tables
    casos = [("reformer_whb", "S-frio"), ("talara", "C-syngas-enfriado"),
             ("quimpac", "S-cl2-cold"), ("hno3", "A11-NOx-ox")]
    for key, name in casos:
        fs = examples_registry.load_example(key)
        F.solve(fs)
        s = next(x for x in fs.streams.values() if x.name == name)
        assert s.phase == "two_phase" and s.phase_locked, (key, name)
        q = s.component_vapor_fractions
        x = F._mass_to_mol(s.composition)
        n_vap = {c: x[c] * q[c] for c in x}
        y_w = n_vap["water"] / sum(n_vap.values())
        psat = steam_tables.saturation_pressure_MPa(s.temperature + 273.15) * 10.0
        assert abs(y_w * s.pressure_bar / psat - 1.0) < 0.01, (key, name, y_w)
        assert all(q[c] == 1.0 for c in x if c != "water"), (key, name)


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
