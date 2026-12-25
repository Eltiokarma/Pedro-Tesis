#!/usr/bin/env python3
"""
tools/capturas_a6_2.py — capturas offscreen de A6.2 (validador del lazo).

Caso: el ejemplo `lazo_vapor_lacteo` sin la PSV del cabezal MP (PSV-102 y
su ramal).  Antes de A6.2 la regla de A3.4 aceptaba cualquier PSV aguas
abajo, y la PSV del tanque flash V-201 (detrás de E-102 y su trampa)
«protegía» a PRV-101: el informe salía limpio.  Con A6.2 la PSV tiene que
estar en el mismo nivel de presión y el informe muestra la tarjeta
«Seguridad del lazo de vapor».

Renderiza con Qt offscreen (widget.grab()), sin estilos nuevos: el
informe del solver y el inspector de PRV-101 (Diagnóstico).

USO (un proceso por tema; «antes» se corre igual sobre origin/main):
    QT_QPA_PLATFORM=offscreen python tools/capturas_a6_2.py claro despues
    QT_QPA_PLATFORM=offscreen python tools/capturas_a6_2.py oscuro despues

Salida: docs/capturas/a6_2_{informe,inspector_prv}_<antes|despues>_<tema>.png
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

OUT = os.environ.get("A6_2_OUT") or os.path.join(_ROOT, "docs", "capturas")


def lazo_sin_psv_mp():
    import examples_registry
    fs = examples_registry.load_example("lazo_vapor_lacteo")
    psv = next(b.id for b in fs.blocks.values() if b.name == "PSV-102")
    for sid in [s.id for s in fs.streams.values() if psv in (s.src, s.dst)]:
        del fs.streams[sid]
    del fs.blocks[psv]
    return fs


def main(tema, fase):
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    try:
        import pfd_fonts
        pfd_fonts.load_all()
    except Exception:
        pass
    import tokens
    import flowsheet_solver as fsv
    import solver_report
    from block_inspector import BlockInspectorPanel
    os.makedirs(OUT, exist_ok=True)
    tokens.apply_preferences(theme="light" if tema == "claro" else "dark")

    fs = lazo_sin_psv_mp()
    result = fsv.solve(fs)
    dlg = solver_report._build_dialog(solver_report.build_report(result),
                                      result.summary())
    dlg.resize(680, 620)
    dlg.show()
    for _ in range(3):
        app.processEvents()
    dlg.grab().save(os.path.join(OUT, f"a6_2_informe_{fase}_{tema}.png"))
    dlg.close()

    b = next(x for x in fs.blocks.values() if x.name == "PRV-101")
    panel = BlockInspectorPanel()
    panel.load_block(b, fs, lambda: None)
    panel.resize(600, 820)
    panel.show()
    panel._switch_section("diagnostico")
    app.processEvents()
    app.processEvents()
    panel.grab().save(os.path.join(OUT, f"a6_2_inspector_prv_{fase}_{tema}.png"))
    panel.close()


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "despues")
