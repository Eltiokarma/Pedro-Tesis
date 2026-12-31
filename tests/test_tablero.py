"""El tablero (docs/tablero.html) se rellena leyendo docs/ROADMAP.md.

Estas pruebas corren su parser (docs/tablero_parser.js) con node sobre el
roadmap real: si alguien rompe el formato de la regla 7, falla aquí y no en
silencio en la página.
"""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node no está instalado")


def _parse(roadmap: str, bitacora: str = "") -> dict:
    js = (
        "const p=require(process.argv[1]);let s='';"
        "process.stdin.on('data',d=>s+=d).on('end',()=>{const i=JSON.parse(s);"
        "const r=p.parseRoadmap(i.r);r.bitacora=p.parseBitacora(i.b);"
        "console.log(JSON.stringify(r));});"
    )
    out = subprocess.run(
        [NODE, "-e", js, str(RAIZ / "docs" / "tablero_parser.js")],
        input=json.dumps({"r": roadmap, "b": bitacora}),
        capture_output=True, text=True, check=True, timeout=30,
    )
    return json.loads(out.stdout)


@pytest.fixture(scope="module")
def real():
    return _parse(
        (RAIZ / "docs" / "ROADMAP.md").read_text(encoding="utf-8"),
        (RAIZ / "docs" / "BITACORA.md").read_text(encoding="utf-8"),
    )


def test_roadmap_real_tiene_todos_los_frentes(real):
    assert [f["clave"] for f in real["frentes"]] == ["0", "A", "B", "C", "D", "E"]
    for f in real["frentes"]:
        assert f["total"] > 0, f["nombre"]
        assert 0 <= f["porcentaje"] <= 100


def test_codigos_unicos_y_dependencias_existen(real):
    codigos = [t["codigo"] for t in real["tareas"]]
    assert len(codigos) == len(set(codigos))
    for t in real["tareas"]:
        for r in t["requiere"]:
            assert r == "Karma" or r in codigos, f"{t['codigo']} requiere {r}, que no existe"
            assert r != t["codigo"]


def test_hay_siguiente_tarea_y_bitacora(real):
    assert real["siguiente"]
    assert real["bitacora"], "la bitácora debe tener al menos una entrada"


def test_estados_subtareas_y_porcentaje():
    md = """## 3. Frente A — Prueba (PRIORIDAD 1)

**Objetivo:** algo.

- [x] ✅ 2026-12-01 **A1 Primera.** Hecha en el PR #7.
- [ ] **A2 Padre**, con hijas:
  - [~] A2.1 Hija en curso. *Requiere: A1.*
  - [ ] A2.2 Hija pendiente. *Requiere: A2.1.*
- [ ] A3 Espera. *Requiere: A2.*
"""
    r = _parse(md)
    (f,) = r["frentes"]
    t = {x["codigo"]: x for x in r["tareas"]}
    assert f["nota"] == "PRIORIDAD 1" and f["descripcion"].startswith("Objetivo")
    assert t["A1"]["estado"] == "hecha" and t["A1"]["pr"] == "7"
    assert t["A2"]["hijas"] == ["A2.1", "A2.2"] and t["A2"]["estado"] == "en curso"
    assert t["A2.2"]["faltan"] == ["A2.1"] and not t["A2.2"]["lista"]
    assert t["A3"]["faltan"] == ["A2"]
    # Se cuentan las hojas (A1, A2.1, A2.2, A3), no el padre.
    assert (f["total"], f["hechas"], f["enCurso"], f["porcentaje"]) == (4, 1, 1, 25)
    assert f["siguiente"] == "A2.1"


def test_roadmap_real_subtareas_en_vineta_simple(real):
    """A3.1…A3.8 van sin casilla en el roadmap; igual son subtareas de A3."""
    t = {x["codigo"]: x for x in real["tareas"]}
    assert [c for c in t["A3"]["hijas"]][:8] == [f"A3.{i}" for i in range(1, 9)]
    # A6 se partió en A6.1 (área API 520, hecha) y A6.2 (validador, que
    # esperaba a A4; A4 cerró el 2026-12-24): A6 queda abierta.
    assert t["A6"]["hijas"] == ["A6.1", "A6.2"]
    assert t["A6.1"]["estado"] == "hecha" and "Napier" in t["A6.1"]["texto"]
    assert t["A4"]["estado"] == "hecha"
    assert t["A6.2"]["faltan"] == [] and t["A6"]["estado"] != "hecha"


def test_bitacora_real_campos(real):
    for e in real["bitacora"]:
        assert e["fecha"] and e["tarea"], e
    fechas = [e["fecha"] for e in real["bitacora"]]
    assert fechas == sorted(fechas, reverse=True)


def test_formatos_que_agregan_los_prs_paralelos():
    """Lo que escriben otros agentes al cerrar tareas no debe romper el parser."""
    md = """## 2. Fase 0 — Higiene

- [ ] **0.3 Rama por defecto (pendiente de Karma).** Falta el ajuste.
  *Requiere: Karma.*
- [x] ✅ 2026-12-15 **0.4 Limpieza.** Hecha (PR #170).

## 3. Frente A — Vapor (PRIORIDAD 1)

- [x] ✅ 2026-12-15 **A2 Conectar IF97 al solver** (PR #171).
- [ ] **A3 Bloques nuevos**, uno por PR:
  - A3.1 Trampa de vapor: descarga condensado.
  - [x] ✅ 2026-12-16 A3.7 Válvula de seguridad (PSV). (PR #172)
  - ✅ 2026-12-16 A3.8 Mirilla/visor de flujo (sin balance propio: paso
    directo) (PR #172). Pendiente de confirmar con Karma.
- [ ] **A4 Ejemplo.** *Requiere: A3.1, A3.7.*
  - Viñeta sin código: es texto de A4.

## 5. Frente C — Transitorio

- [ ] C3 Adaptador. Falta el lienzo.
  - [x] ✅ 2026-12-15 Adaptador del piloto (sin código).
  - [x] ✅ 2026-12-15 C3a Red multifluido.
- [ ] C5 Presión dinámica.
  *Avance 2026-12-15:* caudales por nivel.
"""
    bit = """# Bitácora

- 2026-12-15 · A1 · misma rama · 44/44 · pendiente: A2.
- 2026-12-15 · 0.3 (corrección) · PR #170 · La rama por defecto sigue
  siendo la antigua ·
  pendiente: Karma cambia el ajuste.
- 2026-11-30 · Roadmap inicial · (este PR) · Se creó el roadmap.
"""
    r = _parse(md, bit)
    t = {x["codigo"]: x for x in r["tareas"]}
    assert t["0.3"]["estado"] == "pendiente" and t["0.3"]["faltan"] == ["Karma"]
    assert not t["0.3"]["lista"]
    assert t["0.4"]["pr"] == "170" and t["A2"]["pr"] == "171"
    assert t["A3"]["hijas"] == ["A3.1", "A3.7", "A3.8"]
    assert (t["A3.1"]["estado"], t["A3.7"]["estado"], t["A3.8"]["estado"]) == ("pendiente", "hecha", "hecha")
    assert t["A3.8"]["fecha"] == "2026-12-16" and t["A3.8"]["pr"] == "172"
    assert t["A3.8"]["titulo"] == "Mirilla/visor de flujo"
    assert t["A3"]["estado"] == "en curso"
    assert t["A4"]["faltan"] == ["A3.1"] and "Viñeta sin código" in t["A4"]["texto"]
    assert t["C3"]["hijas"] == ["C3·1", "C3a"] and t["C3·1"]["sinCodigo"]
    # Hijas hechas, madre sin marcar: le falta lo suyo y se cuenta en curso.
    assert t["C3"]["estado"] == "en curso"
    assert t["C5"]["estado"] == "en curso"
    f0, fa, fc = r["frentes"]
    assert (f0["total"], f0["hechas"], f0["esperanKarma"]) == (2, 1, 1)
    assert (fc["total"], fc["hechas"], fc["enCurso"]) == (4, 2, 2)
    assert r["siguiente"] == "A3.1"
    b = r["bitacora"]
    assert [e["tarea"] for e in b] == ["0.3 (corrección)", "A1", "Roadmap inicial"]
    assert b[0]["pr"] == "PR #170" and b[0]["pendiente"] == "Karma cambia el ajuste."
    assert b[0]["codigos"] == ["0.3"] and b[1]["pendiente"] == "A2."


def test_pr_entre_fecha_y_codigo():
    """Así cerraron D3 (#161) y A3.7/A3.8 (#163): «✅ fecha (PR #N) código».

    Antes D3 se perdía del tablero (sus subtareas colgaban de D2) y A4 no
    veía A3.7 como dependencia.
    """
    md = """## 3. Frente A — Vapor

- [ ] **A3 Bloques nuevos**, uno por PR:
  - A3.1 Trampa de vapor.
  - [x] ✅ 2026-12-15 (PR #163) A3.7 Válvula de seguridad (PSV) como
    equipo de proceso: puerto de entrada.
- [ ] **A4 Ejemplo.** *Requiere: A3.1, A3.7.*

## 6. Frente D — Motor

- [ ] D2 Falta un ejemplo del compresor axial.
- [x] ✅ 2026-12-15 (PR #161) **D3** Revisar los 10 ejemplos en `warning` y
  decidir, uno por uno.
  - [ ] D3.1 Underwood: acotar θ.
"""
    bit = """- 2026-12-15 · B1–B8 (Auditoría UI 3 §4.3) · PR #164 · ocho arreglos.
"""
    r = _parse(md, bit)
    t = {x["codigo"]: x for x in r["tareas"]}
    assert t["A3"]["hijas"] == ["A3.1", "A3.7"]
    assert t["A3.7"]["pr"] == "163" and t["A3.7"]["fecha"] == "2026-12-15"
    assert t["A3.7"]["titulo"] == "Válvula de seguridad (PSV) como equipo de proceso"
    assert t["A4"]["faltan"] == ["A3.1"]
    assert t["D3"]["pr"] == "161" and t["D3"]["hijas"] == ["D3.1"]
    assert t["D3"]["titulo"].startswith("Revisar los 10 ejemplos")
    assert not t["D2"]["hijas"]
    assert r["bitacora"][0]["codigos"] == [f"B{i}" for i in range(1, 9)]
    # D3 está marcada hecha: la marca manda aunque D3.1 siga pendiente, y
    # D3 cuenta como tarea hecha además de su hija.
    assert t["D3"]["estado"] == "hecha"
    fd = r["frentes"][1]
    assert (fd["total"], fd["hechas"], fd["pendientes"]) == (3, 1, 2)
