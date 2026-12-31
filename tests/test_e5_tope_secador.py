"""E5 — El secador avisa cuando la temperatura toca el punto de fusión.

El secador ya resolvía a humedad final, pero no sabía que un producto tiene un
techo. Para la aspirina son 135 °C, y se descompone hacia 140: secar más
caliente no es secar mejor, es destruir el producto. Por eso el laboratorio la
deja al aire y la planta seca al vacío por debajo de unos 60 °C.

Para que el motor pudiera verlo hacía falta antes el punto de fusión. `Tm:` ya
estaba escrito en el markdown (glucosa, sacarosa, maltosa, y los dos ácidos que
cargó E1) pero el parser no lo leía: era documentación. Ahora
`ComponentThermo.tm_c` lo expone.
"""
import pytest

import flowsheet_model as fm
import flowsheet_solver as solver
import thermo_db as td


# ── El punto de fusión ya es legible para el motor ───────────────────

@pytest.mark.parametrize("name, tm", [
    ("acetylsalicylic_acid", 135.0),
    ("salicylic_acid", 158.6),
    ("glucose", 146.0),
    ("sucrose", 186.0),
    ("maltose", 160.0),
])
def test_el_punto_de_fusion_se_parsea_del_markdown(name, tm):
    assert td.get(name).tm_c == pytest.approx(tm, abs=0.05)


def test_un_componente_sin_tm_declarado_da_cero():
    """0.0 es el centinela de «sin dato», no un punto de fusión real."""
    assert td.get("acetic_acid").tm_c == 0.0
    assert td.get("benzene").tm_c == 0.0


# ── El aviso del secador ─────────────────────────────────────────────

def secador(T_op_K, solido="acetylsalicylic_acid", humedad_feed=0.30):
    fs = fm.Flowsheet()
    fs.blocks[1] = fm.Block(id=1, name="DR-101", eq_type="Dryer — drum", S=1,
                            dryer_active=True, final_moisture=0.005,
                            moisture_component="water", T_op_K=T_op_K)
    fs.streams = {
        2: fm.Stream(id=2, name="S-torta", src=0, dst=1, role="feed",
                     mass_flow=100.0, dst_port="alimentacion",
                     composition={solido: 1 - humedad_feed, "water": humedad_feed}),
        3: fm.Stream(id=3, name="S-seco", src=1, dst=0, src_port="producto"),
        4: fm.Stream(id=4, name="S-vapor", src=1, dst=0, src_port="venteo"),
    }
    return fs, solver.solve_dryers(fs)


def avisos(msgs):
    return [m for m in msgs if m.startswith("⚠")]


def test_a_sesenta_grados_no_avisa():
    """Es la temperatura a la que se seca la aspirina de verdad."""
    _, msgs = secador(333.15)
    assert avisos(msgs) == []
    assert msgs[0].startswith("✓ Dryer")


def test_por_encima_de_la_fusion_avisa_que_el_producto_funde():
    _, msgs = secador(413.15)          # 140 °C
    assert len(avisos(msgs)) == 1
    aviso = avisos(msgs)[0]
    assert "el producto funde" in aviso
    assert "135" in aviso and "140" in aviso


def test_justo_en_la_fusion_ya_avisa_que_funde():
    _, msgs = secador(135.0 + 273.15)
    assert "el producto funde" in avisos(msgs)[0]


def test_cerca_de_la_fusion_avisa_del_margen():
    """A menos de 10 K del punto de fusión, antes de llegar a él."""
    _, msgs = secador(403.15)          # 130 °C, 5 K por debajo
    aviso = avisos(msgs)[0]
    assert "a menos de 10 K" in aviso
    assert "el producto funde" not in aviso


def test_el_margen_empieza_exactamente_a_diez_grados():
    sin, _ = None, None
    _, msgs_fuera = secador(124.9 + 273.15)    # 10,1 K por debajo
    _, msgs_dentro = secador(125.1 + 273.15)   # 9,9 K por debajo
    assert avisos(msgs_fuera) == []
    assert len(avisos(msgs_dentro)) == 1


# ── Lo que NO dispara el aviso ───────────────────────────────────────

def test_sin_temperatura_declarada_no_avisa():
    """Es lo que hace el cambio inerte: el único ejemplo del catálogo con
    secador, `sugar`, tiene T_op_K = 0."""
    _, msgs = secador(0.0)
    assert avisos(msgs) == []


def test_un_producto_que_aguanta_no_avisa():
    """La sacarosa funde a 186 °C: a 130 no hay nada que decir."""
    _, msgs = secador(403.15, solido="sucrose")
    assert avisos(msgs) == []


def test_un_componente_sin_tm_no_avisa_nunca():
    """Sin dato no se inventa un techo, por caliente que opere."""
    _, msgs = secador(573.15, solido="sodium_chloride")
    assert avisos(msgs) == []


def test_el_agua_no_cuenta_como_producto():
    """El agua tiene Tm real de 0 °C y es el componente de humedad: si contara
    como sólido seco, cualquier secador avisaría siempre."""
    _, msgs = secador(333.15, solido="sucrose")
    assert avisos(msgs) == []


# ── El aviso no cambia el balance ────────────────────────────────────

@pytest.mark.parametrize("T_op_K", [0.0, 333.15, 403.15, 413.15])
def test_el_aviso_no_toca_el_balance_de_masa(T_op_K):
    fs, msgs = secador(T_op_K)
    seco, vapor = fs.streams[3], fs.streams[4]
    assert seco.mass_flow + vapor.mass_flow == pytest.approx(100.0, rel=1e-9)
    assert seco.composition.get("water", 0.0) == pytest.approx(0.005, abs=1e-6)


def test_con_varios_solidos_avisa_por_el_que_funde_antes():
    """La aspirina (135) funde antes que el salicílico (158,6): manda ella."""
    fs = fm.Flowsheet()
    fs.blocks[1] = fm.Block(id=1, name="DR-101", eq_type="Dryer — drum", S=1,
                            dryer_active=True, final_moisture=0.005,
                            moisture_component="water", T_op_K=413.15)
    fs.streams = {
        2: fm.Stream(id=2, name="S-torta", src=0, dst=1, role="feed",
                     mass_flow=100.0, dst_port="alimentacion",
                     composition={"acetylsalicylic_acid": 0.60,
                                  "salicylic_acid": 0.10, "water": 0.30}),
        3: fm.Stream(id=3, name="S-seco", src=1, dst=0, src_port="producto"),
        4: fm.Stream(id=4, name="S-vapor", src=1, dst=0, src_port="venteo"),
    }
    aviso = avisos(solver.solve_dryers(fs))[0]
    assert "acetylsalicylic_acid" in aviso
    # el Tm que cita es el de la aspirina, no el del salicílico
    assert "135" in aviso and "158" not in aviso
