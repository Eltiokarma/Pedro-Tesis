#!/usr/bin/env python3
"""
tools/d1_impacto_residual.py — medición de la tarea D1 (entalpía residual).

Resuelve cada ejemplo SIN la entalpía residual (modelo de gas ideal de
antes de D1) y, sobre ese estado, evalúa H^R(T, p) de Peng-Robinson en la
fase vapor de cada corriente que no es agua pura, con peso 1 a cualquier
presión. Informa:
  · por ejemplo: presión máxima de vapor, |H^R| máximo por kg y el bloque
    con mayor |Σ_sal ṁ·H^R − Σ_ent ṁ·H^R| (kW y % de su duty);
  · las corrientes sin constantes de PR o sin raíz de vapor.
Es una estimación estática (no re-resuelve): dice dónde importa. El
cambio real tras resolver con D1 está en docs/D1_ENTALPIA_RESIDUAL.md.

USO:  python tools/d1_impacto_residual.py [clave ...]   (todas si no hay)
"""
import os
import sys
import warnings

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)


def main(keys):
    from export_examples import _headless_mocks
    _headless_mocks()
    warnings.filterwarnings("ignore")
    import examples_registry as reg
    import flowsheet_solver as fsv
    import stream_enthalpy as se
    from flowsheet_model import SEC_PER_YEAR, TM_TO_KG

    ramp = se.RESIDUAL_RAMP_BAR
    keys = keys or [e["clave"] for e in reg.list_examples()]
    print("| Ejemplo | p máx. vapor [bar] | H^R máx. [kJ/kg] (corriente) "
          "| Bloque con mayor ΔH^R | ΔH^R [kW] | duty [kW] | % duty |")
    print("|---|---|---|---|---|---|---|")
    avisos, filas = [], []
    for k in keys:
        se.RESIDUAL_RAMP_BAR = (1e9, 2e9)          # estado sin D1
        se._vapor_residual_cached.cache_clear()
        fs = reg.load_example(k)
        fsv.solve(fs)
        se.RESIDUAL_RAMP_BAR = (0.0, 1e-9)         # peso 1 a toda presión
        se._vapor_residual_cached.cache_clear()
        hr, pmax, worst_h = {}, 0.0, (0.0, "")
        for s in fs.streams.values():
            r = se.vapor_residual(s)
            if r is None:
                continue
            if r["status"] != "aplicado":
                avisos.append((k, s.name, s.pressure_bar, r["status"], r["faltan"]))
                continue
            pmax = max(pmax, s.pressure_bar)
            hr[s.id] = s.mass_flow * TM_TO_KG / SEC_PER_YEAR * r["h_kJ_kg"]
            if abs(r["h_kJ_kg"]) > abs(worst_h[0]):
                worst_h = (r["h_kJ_kg"], s.name)
        if not hr:
            continue
        best = None
        for b in fs.blocks.values():
            ins = [s for s in fs.streams.values() if s.dst == b.id]
            outs = [s for s in fs.streams.values() if s.src == b.id]
            if not ins or not outs:             # fuentes y sumideros
                continue
            d = sum(hr.get(s.id, 0.0) for s in outs) - sum(hr.get(s.id, 0.0) for s in ins)
            if best is None or abs(d) > abs(best[1]):
                best = (b, d)
        if best is None:
            continue
        filas.append((pmax, k, worst_h, best))
    for pmax, k, worst_h, (b, d) in sorted(filas, key=lambda f: (-f[0], f[1])):
        duty = float(b.duty or 0.0)
        pct = f"{100 * d / duty:+.2f}" if abs(duty) > 1e-9 else "—"
        print(f"| {k} | {pmax:.2f} | {worst_h[0]:.2f} ({worst_h[1]}) | {b.name} "
              f"| {d:+.3f} | {duty:.3f} | {pct} |")
    se.RESIDUAL_RAMP_BAR = ramp
    se._vapor_residual_cached.cache_clear()
    print("\nCorrientes sin residual (con peso 1 a toda presión):")
    for k, n, p, st, faltan in avisos:
        print(f"  {k} {n} {p:.2f} bar: {st} {', '.join(faltan)}")


if __name__ == "__main__":
    main(sys.argv[1:])
