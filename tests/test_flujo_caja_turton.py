"""
tests/test_flujo_caja_turton.py — flujo de caja de Turton reproducido a mano.

Turton et al., *Analysis, Synthesis and Design of Chemical Processes*
(cap. 8, ec. 8.3, y cap. 10; citado de memoria, sin página verificada):

    COM_d = 0,180·FCI + 2,73·COL + 1,23·(CUT + CWT + CRM)   (sin depreciación)
    CF    = (R − COM_d − d)·(1 − t) + d

El caso es CONSTRUIDO (números redondos elegidos para hacer la cuenta a
mano), no un ejemplo publicado del libro.  Cuenta a mano, en M USD:

    FCI = 10; COL = 0,5; CUT = 1; CRM = 3; CWT = 0,1; R = 10; t = 0,30
    d   = 10 / 10 años = 1,0
    COM_d = 1,8 + 1,365 + 1,23·4,1 (= 5,043) = 8,208
    EBT   = 10 − 8,208 − 1,0 = 0,792;  impuesto = 0,2376
    CF    = 0,792·0,7 + 1,0 = 1,5544
    NPV(10 %, 10 años, WC = 0) = −10 + 1,5544·6,144567 = −0,448885

El código anterior deducía COM_d + (0,305 − 2·0,180)·FCI = 7,658 y daba
CF = 2,6394: 1,085 M (0,1085·FCI) de más por año.
"""
import math

import pytest

import equipment_costs as ec
import flowsheet_export as fexp

M = 1e6
CASO = dict(FCI=10 * M, COL=0.5 * M, CUT=1 * M, CRM=3 * M, CWT=0.1 * M,
            R=10 * M, t=0.30, vida=10)


def _com():
    c = CASO
    return ec.cost_of_manufacture_components(
        FCI_usd=c["FCI"], COL_usd=c["COL"], CUT_usd=c["CUT"],
        CRM_usd=c["CRM"], CWT_usd=c["CWT"],
        depreciable_base_usd=c["FCI"], useful_life_yr=c["vida"],
        alpha_d=0.180, alpha=0.305, beta=2.73, gamma=1.23)


def test_com_d_a_mano():
    com = _com()
    assert com["COM_d"] == pytest.approx(8.208 * M, abs=1.0)
    assert com["Fixed_charges_FCI"] == pytest.approx(1.8 * M, abs=1.0)
    assert com["Depreciation_SL"] == pytest.approx(1.0 * M, abs=1.0)


def test_turton_cash_flow_a_mano():
    taxable, tax, cf = ec.turton_cash_flow(CASO["R"], 8.208 * M, 1.0 * M,
                                           CASO["t"])
    assert taxable == pytest.approx(0.792 * M, abs=1.0)
    assert tax == pytest.approx(0.2376 * M, abs=1.0)
    assert cf == pytest.approx(1.5544 * M, abs=1.0)


def test_profitability_reproduce_el_caso():
    com = _com()
    prof = ec.profitability_indicators(
        revenue_usd_yr=CASO["R"], com_d_usd_yr=com["COM_d"],
        fci_usd=CASO["FCI"], depreciable_base_usd=CASO["FCI"],
        working_capital_usd=0.0, useful_life_yr=10, years_op=10,
        tax_rate=0.30, disc_rate=0.10)
    assert prof["Cash flow"] == pytest.approx(1.5544 * M, abs=1.0)
    anualidad = (1 - 1.1 ** -10) / 0.10          # 6,144567
    assert prof["NPV"] == pytest.approx(-10 * M + 1.5544 * M * anualidad,
                                        abs=1.0)
    assert prof["NPV"] == pytest.approx(-0.448885 * M, abs=5.0)
    assert prof["Payback simple"] == pytest.approx(10 / 1.5544, rel=1e-9)
    assert prof["ROI %"] == pytest.approx(0.792 * 0.7 / 10 * 100, rel=1e-9)
    # el error viejo daba 2,6394 M/año: verificamos que ya no
    assert not math.isclose(prof["Cash flow"], 2.6394 * M, rel_tol=1e-3)


def test_estado_de_resultados_igual_a_profitability():
    com = _com()
    rows = fexp.compute_income_statement(
        revenue_usd_yr=CASO["R"], crm=CASO["CRM"], cut=CASO["CUT"],
        cwt=CASO["CWT"], col=CASO["COL"], fci_usd=CASO["FCI"],
        depreciable_base_usd=CASO["FCI"], working_capital_usd=0.0,
        useful_life_yr=10, years_op=10, tax_rate=0.30)
    r3 = rows[3]
    assert r3["Fixed charges"] == pytest.approx(1.8 * M, abs=1.0)
    assert r3["EBIT"] == pytest.approx(0.792 * M, abs=1.0)
    assert r3["Cash Flow"] == pytest.approx(1.5544 * M, abs=1.0)
    cash = sum(r3[k] for k in ("CRM", "CUT", "CWT", "COL", "Labor OH",
                               "Materials OH", "Fixed charges"))
    assert cash == pytest.approx(com["COM_d"], abs=1.0)


def test_con_perdidas_no_hay_impuesto_negativo():
    # R = 8 M → EBT = 8 − 8,208 − 1 = −1,208 → impuesto 0 → CF = R − COM_d
    taxable, tax, cf = ec.turton_cash_flow(8 * M, 8.208 * M, 1.0 * M, 0.30)
    assert taxable == pytest.approx(-1.208 * M, abs=1.0)
    assert tax == 0.0
    assert cf == pytest.approx(-0.208 * M, abs=1.0)
