"""Casos mínimos de la revisión independiente C7a (docs/REVISION_TRANSITORIO_C7.md).

Cada prueba reproduce un hallazgo: falla sobre la base anterior al arreglo y
pasa con él. Los números se calculan aquí con balances directos.
"""
import copy

import pytest

from dynamic_network import simulate_dynamic_network
from dynamic_pfd_network import PFDTranslationError, compile_flowsheet_to_network
from dynamic_pfd_network_examples import synthetic_two_fluid_flowsheet
from flowsheet_model import Flowsheet


def _flowsheet(mutate=None):
    d = copy.deepcopy(synthetic_two_fluid_flowsheet().to_dict())
    d["streams"] = {int(k): v for k, v in d["streams"].items()}
    d["blocks"] = {int(k): v for k, v in d["blocks"].items()}
    if mutate:
        mutate(d)
    return Flowsheet.from_dict(d)


# H1: con pérdidas al ambiente declaradas, la red debe seguir arrancando en el
# estacionario del PFD (lo que promete su procedencia); la potencia de cada
# inventario compensa UA·(T − T_amb).
def test_h1_pfd_ambient_losses_keep_initial_steady_state():
    ua, ambient = 5.0, 290.0
    compiled = compile_flowsheet_to_network(_flowsheet(), options={"ua_ambient_W_K": ua,
                                                                   "ambient_temperature_K": ambient})
    assert compiled["steady_state"]["max_abs_dT_dt_K_s"] < 1e-12
    plain = {n["id"]: n for n in compile_flowsheet_to_network(_flowsheet())["network"]["nodes"]}
    for node in compiled["network"]["nodes"]:
        loss = ua * (node["initial_temperature_K"] - ambient)
        assert node["heat_power_W"] == pytest.approx(plain[node["id"]]["heat_power_W"] + loss, rel=1e-12, abs=1e-9)
    network = copy.deepcopy(compiled["network"])
    network["simulation"]["duration_s"] = 200.0
    network["simulation"]["output_interval_s"] = network["simulation"]["max_step_s"] = 10.0
    result = simulate_dynamic_network(network)
    first, last = result["series"][0]["nodes"], result["series"][-1]["nodes"]
    assert max(abs(last[k]["temperature_K"] - first[k]["temperature_K"]) for k in first) < 1e-8


# H2: las opciones del adaptador se validan; antes una residencia negativa se
# sustituía en silencio por la masa mínima, samples=0 lanzaba ZeroDivisionError
# y samples=2.7 se truncaba a 2.
@pytest.mark.parametrize("options", [
    {"exchanger_residence_s": -30.0}, {"pass_through_residence_s": 0.0}, {"minimum_holdup_kg": -1.0},
    {"samples": 0}, {"samples": 2.7}, {"samples": True}, {"duration_s": float("nan")},
    {"vessel_fill_fraction": 0.99}, {"vessel_min_fraction": 0.6}, {"ua_ambient_W_K": -1.0},
    {"holdup_kg": {"P-1": -4.0}}, {"volume_m3": []},
])
def test_h2_pfd_invalid_options_are_rejected(options):
    with pytest.raises(ValueError, match="options"):
        compile_flowsheet_to_network(_flowsheet(), options=options)


# H3: el balance de masa se comprueba por inventario. Antes solo se sumaba el
# bloque: un intercambiador con +1 % en un lado y −1 % en el otro pasaba el
# adaptador y la red lo rechazaba con un ValueError interno; y un desbalance de
# 1e-10 en un inventario fijo pasaba la tolerancia 1e-9 del adaptador y caía en
# la de 1e-12 de la red, con el mismo mensaje interno.
def _shift_sides(d):
    x = 0.01 * d["streams"][13]["mass_flow"]
    d["streams"][13]["mass_flow"] += x
    d["streams"][15]["mass_flow"] -= x


def _tiny_imbalance(d):
    d["streams"][13]["mass_flow"] *= 1 + 1e-10


@pytest.mark.parametrize("mutate", [_shift_sides, _tiny_imbalance])
def test_h3_pfd_mass_balance_is_checked_per_inventory(mutate):
    with pytest.raises(PFDTranslationError) as info:
        compile_flowsheet_to_network(_flowsheet(mutate))
    assert any("E-1" in reason and "resuelva el balance" in reason for reason in info.value.reasons), info.value.reasons


# H4: el caso v3 también tiene instrumentation.tracking_time_s (solo afecta al
# PI); el compilador del piloto lo declaraba ignorado solo en v2.
def test_h4_pilot_v3_declares_ignored_tracking_time():
    from dynamic_pilot_network import compile_pilot_to_network
    from dynamic_tank import default_thermal_loop_case
    case = default_thermal_loop_case()
    case["controller"]["enabled"] = False
    case["instrumentation"]["valve_actuator"]["enabled"] = False
    fields = {item["field"] for item in compile_pilot_to_network(case)["mapping"]["ignored_features"]}
    assert "instrumentation.tracking_time_s" in fields
