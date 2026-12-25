"""inspector_evidence.py — generadores de evidencia textual + figuras
matplotlib del BlockInspector.  Single source of truth para el bloque
'Diagnóstico' del Inspector y (eventualmente) para el dock legacy.

Cada función `*_text(...)` devuelve un str con la evidencia textual del
solver para ese tipo de equipo (None si no aplica).  Las funciones
`*_figure(...)` devuelven una matplotlib.figure.Figure embebible, o None.

Política:
  · NO importar Qt acá — sólo strings y figures.  Eso permite re-usar
    desde cualquier widget Qt y desde tests sin pantalla.
  · Defensivo: cada función ya es try/except amistosa; si un atributo
    falta devuelve None y el caller no muestra esa sub-sección.
"""
from __future__ import annotations

from typing import Optional

# Qt-free igual que el resto del módulo.  Las CONDICIONES DE OPERACIÓN
# (T_op, P_op) son el mismo dato que muestran la ficha y las burbujas, así
# que se pintan en la unidad que el usuario eligió — si no, el inspector
# vuelve a contradecirse a sí mismo entre secciones (auditoría UI 3 §2.1).
# La memoria de CÁLCULO que sigue más abajo (LMTD, approach, perfiles) se
# queda en las unidades del cálculo a propósito: es la reproducción de
# cómo se resolvió, no un dato de lectura.
import flowsheet_units as funits


# ─────────────────────────────────────────────────────────────────────
#  EVIDENCIA TEXTUAL POR TIPO DE EQUIPO
# ─────────────────────────────────────────────────────────────────────

def reactor_text(block) -> Optional[str]:
    """Modo del solver, reacciones, conversión, T_op/P_op, calor de reacción."""
    try:
        rxs = list(getattr(block, "reactions", None) or [])
        cust = list(getattr(block, "custom_reactions", None) or [])
        mode = getattr(block, "reactor_mode", "") or ""
        # 'equilibrium' cuenta como modo declarado SOLO en eq_types de
        # reactor: es el default del dataclass en TODOS los bloques
        # (bombas incluidas), pero un reactor de equilibrio sin lista
        # de reacciones (patrón sancionado, composiciones lockeadas)
        # no mostraba NADA en la sección de reactividad.
        es_reactor = "reactor" in (getattr(block, "eq_type", "") or "").lower()
        if not (rxs or cust
                or mode in ("pfr", "cstr", "batch", "stoich")
                or (mode == "equilibrium" and es_reactor)):
            return None
        lines = []
        if mode:
            lines.append(f"Modo        {mode}")
        if rxs:
            lines.append(f"Reacciones  {', '.join(rxs)}")
        if cust:
            # C.3 ciclo 4: los dicts custom persisten `origin` — separar
            # las que nacieron del predictor de las escritas a mano.
            n_pred = sum(1 for c in cust if isinstance(c, dict)
                         and c.get("origin") in ("predicted", "auto"))
            det = f" ({n_pred} del predictor)" if n_pred else ""
            lines.append(f"Custom      {len(cust)} reacción(es) "
                         f"ad-hoc{det}")
        if (mode == "stoich"
                and getattr(block, "reactor_conversion", None) is not None):
            lines.append(f"Conversión  "
                         f"{block.reactor_conversion * 100:.1f} % del "
                         f"reactivo limitante (declarado)")
        if getattr(block, "T_op_K", 0) and block.T_op_K > 0:
            lines.append("T_op        " + funits.fmt_canonica(
                block.T_op_K - 273.15, "°C"))
        if getattr(block, "P_op_bar", 0) and block.P_op_bar > 0:
            lines.append("P_op        " + funits.fmt_canonica(
                block.P_op_bar, "bar"))
        if mode in ("pfr", "cstr", "batch") and \
                getattr(block, "reactor_volume_L", 0) > 0:
            lines.append(f"Volumen     {block.reactor_volume_L:.1f} L")
        if mode == "batch" and getattr(block, "batch_time_s", 0) > 0:
            lines.append(f"t_batch     {block.batch_time_s:.0f} s")
        hor = getattr(block, "heat_of_reaction", None)
        if hor is not None and abs(hor) > 1e-9:
            sign = "exotérmica" if hor < 0 else "endotérmica"
            lines.append(f"Calor rx    {hor:+.2f} kJ/kg input ({sign})")
        return "\n".join(lines) if lines else None
    except Exception:
        return None


def stoich_table(block, fs) -> Optional[dict]:
    """Tabla estequiométrica de Fogler (Elements of CRE, §3.4, tablas
    3-3/3-5) para la PRIMERA reacción activa del reactor — la
    herramienta didáctica canónica para plantear el balance molar.

    Base: 1 mol del reactivo limitante A (ν normalizado por |ν_A|).
    Para cada especie del sistema (feed + productos + inertes):

        F_i(X) = F_i0 + (ν_i/|ν_A|)·F_A0·X   [kmol/h]
        θ_i    = F_i0 / F_A0
        δ      = Σ ν_i/|ν_A|      (cambio de moles por mol de A)
        ε      = y_A0 · δ          (factor de expansión, gas)

    X: la conversión declarada (modo stoich) o la alcanzada por el
    solver (1 − w_A,out/w_A,in — exacta porque la masa total del
    reactor se conserva).  Devuelve dict con rows/δ/ε/X/procedencia o
    None si el bloque no es un reactor con reacción y feed resolubles.
    """
    try:
        import reactions_db as _rdb

        es_reactor = "reactor" in (getattr(block, "eq_type", "") or "").lower()
        if not es_reactor:
            return None

        # ── 1. estequiometría de la primera reacción activa ──
        stoich = []          # [(formula, nu_entero)]
        rxn_label = None
        n_rxns = 0
        for rid in (getattr(block, "reactions", None) or []):
            r = _rdb.get(rid)
            if r is not None and r.stoich:
                n_rxns += 1
                if rxn_label is None:
                    stoich = [(e.formula, e.nu) for e in r.stoich]
                    rxn_label = f"{r.id} — {r.name}"
        for d in (getattr(block, "custom_reactions", None) or []):
            entries = d.get("stoich") or []
            if entries:
                n_rxns += 1
                if rxn_label is None:
                    stoich = [(str(e.get("formula")), int(e.get("nu", 0)))
                              for e in entries]
                    rxn_label = str(d.get("name") or d.get("id") or "custom")
        if not stoich:
            return None

        # ── 2. feed molar (kmol/h) desde los inlets de proceso ──
        ins = [s for s in fs.streams.values()
               if s.dst == block.id and (s.role or "") != "utility"
               and not getattr(s, "auto_aux", False)]
        m_tot = sum(s.mass_flow or 0.0 for s in ins)
        if not ins or m_tot <= 0:
            return None
        inlet_w = {}
        for s in ins:
            mf = (s.mass_flow or 0.0) / m_tot
            comp = s.composition or (
                {s.main_component: 1.0} if s.main_component else {})
            for c, w in comp.items():
                inlet_w[c] = inlet_w.get(c, 0.0) + w * mf
        if not inlet_w:
            return None
        from flowsheet_model import SEC_PER_YEAR, TM_TO_KG
        kg_h = m_tot * TM_TO_KG / SEC_PER_YEAR * 3600.0
        F0 = {}                       # thermo_name -> kmol/h
        sin_mw = []
        for name, w in inlet_w.items():
            # Match the reactor's stoichiometric basis. In R027 polyethylene
            # is counted as C2H4 repeat units, while its property record keeps
            # the chain-average molecular weight used outside reactions.
            c = _rdb.component_for_mass(name)
            if c is None or c.mw <= 0:
                sin_mw.append(name)
                continue
            F0[name] = w * kg_h / c.mw
        if not F0:
            return None

        # ── 3. reactivo limitante A y ν normalizado por |ν_A| ──
        rxn_names = {}                # thermo_name -> nu entero
        for f, nu in stoich:
            tn = _rdb.thermo_name(f) or f.lower()
            rxn_names[tn] = rxn_names.get(tn, 0) + nu
        molar_basis_note = None
        if "polyethylene" in rxn_names:
            unit_mw = _rdb.component_for_mass("polyethylene").mw
            molar_basis_note = (
                "Polietileno: kmol de unidades repetitivas C2H4 "
                f"(M = {unit_mw:g} kg/kmol). Los factores d/e no predicen "
                "el volumen del sistema gas-polímero.")
        cands = [(F0[n] / abs(nu), n) for n, nu in rxn_names.items()
                 if nu < 0 and F0.get(n, 0.0) > 0]
        if not cands:
            return None
        _, lim = min(cands)
        nu_A = abs(rxn_names[lim])
        F_A0 = F0[lim]
        F_tot0 = sum(F0.values())
        y_A0 = F_A0 / F_tot0 if F_tot0 > 0 else 0.0
        delta = sum(nu for nu in rxn_names.values()) / nu_A
        epsilon = y_A0 * delta

        # ── 4. conversión X y su procedencia ──
        mode = (getattr(block, "reactor_mode", "") or "").lower()
        X, X_origin = None, ""
        if mode == "stoich" and getattr(block, "reactor_conversion",
                                        None) is not None:
            X = float(block.reactor_conversion)
            X_origin = "declarada"
        else:
            outs = [s for s in fs.streams.values()
                    if s.src == block.id and (s.role or "") != "utility"
                    and not getattr(s, "auto_aux", False)]
            m_out = sum(s.mass_flow or 0.0 for s in outs)
            if m_out > 0 and inlet_w.get(lim, 0.0) > 0:
                w_out = sum((s.composition or {}).get(lim, 0.0)
                            * (s.mass_flow or 0.0) for s in outs) / m_out
                X = max(0.0, min(1.0, 1.0 - w_out / inlet_w[lim]))
                X_origin = "alcanzada (solver)"

        # ── 5. filas: feed + productos + inertes ──
        orden = list(F0.keys()) + [n for n in rxn_names if n not in F0]
        rows = []
        for n in orden:
            nu_norm = rxn_names.get(n, 0) / nu_A
            f_i0 = F0.get(n, 0.0)
            cambio = (nu_norm * F_A0 * X) if X is not None else None
            f_x = max(0.0, f_i0 + cambio) if cambio is not None else None
            rows.append({
                "name": n,
                "formula": _rdb.formula_for(n) or n,
                "nu_norm": nu_norm,
                "F0_kmol_h": f_i0,
                "theta": (f_i0 / F_A0) if F_A0 > 0 else None,
                "cambio_kmol_h": cambio,
                "F_X_kmol_h": f_x,
                "es_limitante": n == lim,
                "es_inerte": n not in rxn_names,
            })
        return {"rxn_label": rxn_label, "n_rxns": n_rxns,
                "limitante": lim,
                "limitante_formula": _rdb.formula_for(lim) or lim,
                "F_A0_kmol_h": F_A0, "y_A0": y_A0,
                "delta": delta, "epsilon": epsilon,
                "X": X, "X_origin": X_origin,
                "molar_basis_note": molar_basis_note,
                "sin_mw": sin_mw, "rows": rows}
    except Exception:
        return None


def stoich_table_text(block, fs) -> Optional[str]:
    """Render monoespaciado de stoich_table() — el formato tabular del
    libro (Fogler 4ª ed., tabla 3-5), con δ, ε y la procedencia de X."""
    d = stoich_table(block, fs)
    if d is None:
        return None
    L = [f"Reacción    {d['rxn_label']}"]
    if d["n_rxns"] > 1:
        L.append(f"            (primera de {d['n_rxns']} activas — la "
                 f"tabla es por reacción)")
    L.append(f"Base        1 mol de {d['limitante_formula']} (limitante)"
             f"  ·  F_A0 = {d['F_A0_kmol_h']:.3g} kmol/h")
    if d.get("molar_basis_note"):
        L.append(d["molar_basis_note"])
    L.append("")
    con_x = d["X"] is not None
    hdr = f"{'Especie':<12}{'ν/|νA|':>8}{'F_i0':>10}{'θ_i':>8}"
    if con_x:
        hdr += f"{'Cambio':>10}{'F_i(X)':>10}"
    L.append(hdr)
    for r in d["rows"]:
        tag = " (A)" if r["es_limitante"] else \
              " (I)" if r["es_inerte"] else ""
        line = (f"{(r['formula'] + tag):<12}"
                f"{r['nu_norm']:>+8.2f}"
                f"{r['F0_kmol_h']:>10.3g}"
                f"{(r['theta'] if r['theta'] is not None else 0):>8.3f}")
        if con_x:
            line += (f"{r['cambio_kmol_h']:>+10.3g}"
                     f"{r['F_X_kmol_h']:>10.3g}")
        L.append(line)
    L.append("")
    L.append(f"δ = Σν/|ν_A| = {d['delta']:+.3f}   "
             f"ε = y_A0·δ = {d['epsilon']:+.4f}   "
             f"(y_A0 = {d['y_A0']:.3f})")
    if con_x:
        L.append(f"X = {d['X']:.3f}  [{d['X_origin']}]")
    else:
        L.append("X sin resolver — F_i(X) = F_i0 + (ν_i/|ν_A|)·F_A0·X")
    if d["sin_mw"]:
        L.append(f"⚠ sin MW en thermo_db (excluidos): "
                 f"{', '.join(d['sin_mw'])}")
    L.append("Fuente: Fogler, Elements of CRE 4ª ed., §3.4 "
             "(tablas 3-3/3-5)")
    return "\n".join(L)


def stoich_book_spec(block, fs) -> Optional[dict]:
    """Spec de «tabla de libro» (Design ciclo 4, 4a) para la tabla
    estequiométrica — misma fuente que stoich_table(), estructurada
    para book_table.BookTable.  Decisiones del bundle: (A) limitante =
    pill accent + ribbon de fila · (I) inerte = pill neutral + especie
    en ink_mute · «Cambio» negativo = tinta neutra + ↓ (consumo, no
    error) · procedencia de X = vocabulario sudoku ▪/◦."""
    d = stoich_table(block, fs)
    if d is None:
        return None
    con_x = d["X"] is not None
    columns = [
        {"label": "Especie", "align": "left"},
        {"label": "ν/|ν_A|", "align": "right"},
        {"label": "F_i0", "align": "right"},
        {"label": "θ_i", "align": "right"},
    ]
    if con_x:
        columns += [{"label": "Cambio", "align": "right"},
                    {"label": "F_i(X)", "align": "right"}]
    rows = []
    for r in d["rows"]:
        badge = None
        ribbon = None
        muted = False
        if r["es_limitante"]:
            badge = {"text": "A", "kind": "accent"}
            ribbon = "accent"
        elif r["es_inerte"]:
            badge = {"text": "I", "kind": "neutral"}
            muted = True
        cells = [
            {"t": r["formula"], "badge": badge},
            {"t": f"{r['nu_norm']:+.2f}"},
            {"t": f"{r['F0_kmol_h']:.4g}"},
            {"t": f"{(r['theta'] if r['theta'] is not None else 0):.3f}"},
        ]
        if con_x:
            c = r["cambio_kmol_h"]
            cells.append({"t": f"{c:+.4g}",
                          "dir": ("down" if c < 0 else
                                  "up" if c > 0 else None),
                          "neutral": c == 0})
            cells.append({"t": f"{r['F_X_kmol_h']:.4g}"})
        rows.append({"cells": cells, "ribbon": ribbon, "muted": muted})
    chips = [
        {"label": "δ = Σν/|ν_A|", "value": f"{d['delta']:+.3f}",
         "kind": "neutral"},
        {"label": "ε = y_A0·δ", "value": f"{d['epsilon']:+.4f}",
         "kind": "neutral"},
        {"label": "y_A0", "value": f"{d['y_A0']:.3f}", "kind": "neutral"},
    ]
    provenance = None
    note = None
    if con_x:
        declarada = d["X_origin"] == "declarada"
        provenance = {
            "pre": f"Conversión X = {d['X']:.3f}",
            "glyph": "▪" if declarada else "◦",
            "label": "declarada" if declarada else "alcanzada (solver)",
            "kind": "spec" if declarada else "neutral",
        }
    else:
        note = "X sin resolver — F_i(X) = F_i0 + (ν_i/|ν_A|)·F_A0·X"
    ctx = [("Reacción", d["rxn_label"]),
           ("Base", f"1 mol {d['limitante_formula']} (limitante)"),
           ("F_A0", f"{d['F_A0_kmol_h']:.4g} kmol/h")]
    if d["n_rxns"] > 1:
        note = ((note + "   ·   ") if note else "") + \
            f"primera de {d['n_rxns']} reacciones activas (tabla por reacción)"
    if d.get("molar_basis_note"):
        note = ((note + "   ·   ") if note else "") + d["molar_basis_note"]
    return {
        "kicker": "Tabla estequiométrica · Fogler §3.4",
        "context": ctx,
        "columns": columns,
        "rows": rows,
        "chips": chips,
        "provenance": provenance,
        "note": note,
        "warn": (f"sin MW en thermo_db (excluidos): {', '.join(d['sin_mw'])}"
                 if d["sin_mw"] else None),
        "source": "Fogler, Elements of CRE 4ª ed., §3.4 (tablas 3-3/3-5)",
    }


def flash_split_table(block) -> Optional[dict]:
    """Reparto por componente del flash TP — la tabla que imprime
    ChemSep (equilibrium-stage): z_i, x_i, y_i, K_i y V/F molares,
    leída del diagnóstico que persiste el solver (_flash_diagnostics,
    Rachford-Rice C-componente con γ NRTL).  None sin flash resuelto."""
    d = getattr(block, "_flash_diagnostics", None)
    if not (d and isinstance(d, dict) and d.get("names")):
        return None
    return d


def flash_split_table_text(block) -> Optional[str]:
    """Render monoespaciado estilo ChemSep del reparto del flash."""
    d = flash_split_table(block)
    if d is None:
        return None
    L = [f"Flash TP    T = {d['T_K'] - 273.15:.1f} °C · "
         f"P = {d['P_bar']:.3f} bar · V/F = {d['V_frac']:.4f} (molar)"]
    L.append("")
    L.append(f"{'Comp.':<14}{'z_i':>8}{'x_i':>8}{'y_i':>8}{'K_i':>11}")
    orden = sorted(range(len(d["names"])),
                   key=lambda i: -d["K"][i])          # volátil primero
    for i in orden:
        L.append(f"{d['names'][i]:<14}"
                 f"{d['z'][i]:>8.4f}{d['x'][i]:>8.4f}"
                 f"{d['y'][i]:>8.4f}{d['K'][i]:>11.4g}")
    L.append(f"{'Σ':<14}{sum(d['z']):>8.4f}{sum(d['x']):>8.4f}"
             f"{sum(d['y']):>8.4f}")
    if d.get("nonvolatiles"):
        L.append("")
        L.append(f"No-volátiles (100 % al líquido): "
                 f"{', '.join(d['nonvolatiles'])}")
    L.append("")
    L.append("K_i = γ_i(NRTL)·P_sat,i/P · Rachford-Rice C-componente")
    L.append("Fuente: Seader/Henley, Sep. Process Principles §4 · "
             "Smith-Van Ness-Abbott §12")
    return "\n".join(L)


def flash_book_spec(block) -> Optional[dict]:
    """Spec de «tabla de libro» del reparto del flash (Design ciclo 4,
    4a) — misma fuente que flash_split_table().  K_i codificado en el
    eje frío/cálido (K>1 ↑ vapor · K<1 ↓ líquido, solo tinta + glifo);
    la fila Σ es footer visual."""
    d = flash_split_table(block)
    if d is None:
        return None
    columns = [
        {"label": "Comp.", "align": "left"},
        {"label": "z_i", "align": "right"},
        {"label": "x_i", "align": "right"},
        {"label": "y_i", "align": "right"},
        {"label": "K_i", "align": "right"},
    ]
    orden = sorted(range(len(d["names"])),
                   key=lambda i: -d["K"][i])          # volátil primero
    rows = []
    for i in orden:
        rows.append({"cells": [
            {"t": d["names"][i]},
            {"t": f"{d['z'][i]:.4f}"},
            {"t": f"{d['x'][i]:.4f}"},
            {"t": f"{d['y'][i]:.4f}"},
            {"t": f"{d['K'][i]:.4g}",
             "K": "up" if d["K"][i] >= 1.0 else "down"},
        ]})
    rows.append({"sigma": True, "cells": [
        {"t": "Σ"},
        {"t": f"{sum(d['z']):.4f}"},
        {"t": f"{sum(d['x']):.4f}"},
        {"t": f"{sum(d['y']):.4f}"},
        {"t": "—", "neutral": True},
    ]})
    chips = [{"label": "V/F", "value": f"{d['V_frac']:.4f}", "kind": "cool"}]
    if d.get("nonvolatiles"):
        chips.append({"label": "no-volátil → líq.",
                      "value": ", ".join(d["nonvolatiles"]),
                      "kind": "neutral"})
    return {
        "kicker": "Reparto del flash · estilo ChemSep",
        # T y P del flash son las MISMAS condiciones que los campos
        # T_flash/P_flash del inspector (que ya respetan el sistema de
        # unidades): dato de operación, no memoria de cálculo.
        "context": [("Flash TP · T",
                     funits.fmt_canonica(funits.de_kelvin(d["T_K"]), "°C")),
                    ("P", funits.fmt_canonica(d["P_bar"], "bar")),
                    ("V/F", f"{d['V_frac']:.4f} molar")],
        "columns": columns,
        "rows": rows,
        "chips": chips,
        "provenance": None,
        "note": ("K_i = γ_i(NRTL)·P_sat,i/P · Rachford-Rice C-componente"
                 "   ·   K>1 ↑ vapor · K<1 ↓ líquido"),
        "warn": None,
        "source": ("Seader/Henley, Sep. Process Principles §4 · "
                   "Smith-Van Ness-Abbott §12"),
    }


def wh_stage_book_spec(block, fs) -> Optional[dict]:
    """Spec de «tabla de libro» de las etapas Wang-Henke (Design ciclo
    4, 4a — estreno): etapa | T | x_LK | y_LK | L | V, con feed stage
    marcado (FEED · accent) y condensador/reboiler diferenciados
    (COND · cool / REB · warm).  Misma fuente que el perfil
    tray-by-tray graficado (block._wh_result) — el toggle tabla ↔
    figura del inspector no recomputa nada.

    Solo para columnas con Wang-Henke convergido: NUNCA etiquetamos
    McCabe como WH (el fallback binario no tiene L/V por etapa)."""
    try:
        wh = getattr(block, "_wh_result", None)
        if not (wh and isinstance(wh, dict) and wh.get("converged")):
            return None
        T_K = wh.get("T_profile") or []
        x_prof = wh.get("x_profile") or []
        y_prof = wh.get("y_profile") or []
        L_prof = wh.get("L_profile") or []
        V_prof = wh.get("V_profile") or []
        if not T_K or not x_prof or len(T_K) != len(x_prof):
            return None
        import tray_profile as _tp
        comps = _tp._wh_comps(block, fs)
        LK = getattr(block, "column_LK", "") or "LK"
        lk = comps.index(LK) if (comps and LK in comps) else None
        if lk is None:
            return None
        N = len(T_K)
        n_feed = int(wh.get("feed_stage") or max(1, N // 2))
        # L/V del solver vienen en las unidades molares de F (kmol/s
        # desde solve_columns) → kmol/h para el libro.
        KMOL_S_TO_H = 3600.0

        def _lv(prof, k):
            try:
                v = float(prof[k]) * KMOL_S_TO_H
            except (IndexError, TypeError, ValueError):
                return None
            return v

        rows = []
        for k in range(N):
            stage = k + 1
            badge = None
            ribbon = None
            if stage == 1:
                badge = {"text": "COND", "kind": "cool"}
                ribbon = "cool"
            elif stage == N:
                badge = {"text": "REB", "kind": "warm"}
                ribbon = "warm"
            elif stage == n_feed:
                badge = {"text": "FEED", "kind": "accent"}
                ribbon = "accent"
            x_lk = float(x_prof[k][lk]) if lk < len(x_prof[k]) else 0.0
            y_lk = (float(y_prof[k][lk])
                    if (k < len(y_prof) and lk < len(y_prof[k])) else None)
            L = _lv(L_prof, k)
            V = _lv(V_prof, k)
            cells = [
                {"t": str(stage), "badge": badge},
                {"t": f"{float(T_K[k]) - 273.15:.1f}"},
                {"t": f"{x_lk:.3f}"},
                {"t": f"{y_lk:.3f}" if y_lk is not None
                 else "—", "neutral": y_lk is None},
                {"t": f"{L:.1f}" if (L is not None and L > 1e-9)
                 else "—", "neutral": not (L and L > 1e-9)},
                {"t": f"{V:.1f}" if (V is not None and V > 1e-9)
                 else "—", "neutral": not (V and V > 1e-9)},
            ]
            rows.append({"cells": cells, "ribbon": ribbon})
        ctx = [("LK", LK), ("N", str(N)), ("Feed", f"etapa {n_feed}")]
        def _q(x):
            # duties de condensador/rehervidor: el mismo dato que las
            # tarjetas Q_cond/Q_reb → sistema de unidades, con signo
            txt = funits.fmt_canonica(x, "kW")
            return ("+" + txt) if x > 0 else txt
        q_c = wh.get("Q_cond_kW")
        q_r = wh.get("Q_reb_kW")
        if q_c is not None:
            ctx.append(("Q_cond", _q(q_c)))
        if q_r is not None:
            ctx.append(("Q_reb", _q(q_r)))
        return {
            "kicker": "Etapas de columna · Wang-Henke (MESH)",
            "context": ctx,
            "columns": [
                {"label": "Etapa", "align": "left"},
                {"label": "T [°C]", "align": "right"},
                {"label": "x_LK", "align": "right"},
                {"label": "y_LK", "align": "right"},
                {"label": "L [kmol/h]", "align": "right"},
                {"label": "V [kmol/h]", "align": "right"},
            ],
            "rows": rows,
            "chips": [],
            "provenance": None,
            "note": ("Tabla ↔ figura comparten el perfil etapa por "
                     "etapa: es el mismo resultado de Wang-Henke y "
                     "alternar no recalcula nada."),
            "warn": None,
            "source": "Seader/Henley §10 (Wang-Henke MESH) · "
                      "perfil tray-by-tray",
        }
    except Exception:
        return None


def hx_text(block) -> Optional[str]:
    """T_h, T_c, ΔT_LMTD, approach, U, F, servicio, warnings desde
    `_hx_diagnostics` que pinta solve_heat_exchangers."""
    try:
        hxd = getattr(block, "_hx_diagnostics", None)
        if not (hxd and isinstance(hxd, dict)):
            # Fired heater sin diagnostics → al menos duty
            eq = (block.eq_type or "").lower()
            if "fired" in eq and abs(block.duty) > 1e-9:
                return (f"Duty        {block.duty:+.1f} kW (calor al proceso)\n"
                        f"T_proceso   ver streams in/out")
            return None
        lines = []
        Th_i = hxd.get("T_h_in"); Th_o = hxd.get("T_h_out")
        Tc_i = hxd.get("T_c_in"); Tc_o = hxd.get("T_c_out")
        if Th_i is not None and Th_o is not None:
            lines.append(f"Caliente    {Th_i:.1f} → {Th_o:.1f} °C")
        if Tc_i is not None and Tc_o is not None:
            lines.append(f"Frío        {Tc_i:.1f} → {Tc_o:.1f} °C")
        if hxd.get("dTlm") is not None:
            lines.append(f"ΔT_LMTD     {hxd['dTlm']:.1f} °C")
        if hxd.get("approach") is not None:
            lines.append(f"Approach    {hxd['approach']:.1f} °C"
                         f"  (ΔT_min={hxd.get('dT_min', 0):.0f} °C)")
        if hxd.get("U_used"):
            lines.append(f"U usado     {hxd['U_used']:.0f} W/m²·K")
        if hxd.get("F") is not None:
            lines.append(f"F correc.   {hxd['F']:.2f}")
        if hxd.get("service"):
            lines.append(f"Servicio    {hxd['service']}")
        elif hxd.get("cross_check"):
            lines.append(f"Servicio    {hxd['cross_check']}")
        for w in (hxd.get("warnings") or [])[:3]:
            lines.append(f"⚠ {w}")
        return "\n".join(lines) if lines else None
    except Exception:
        return None


def flash_text(block) -> Optional[str]:
    try:
        if not getattr(block, "flash_active", False):
            return None
        lines = []
        if block.flash_T_K > 0:
            lines.append("T_op        " + funits.fmt_canonica(
                block.flash_T_K - 273.15, "°C"))
        if block.flash_P_bar > 0:
            lines.append("P_op        " + funits.fmt_canonica(
                block.flash_P_bar, "bar"))
        lines.append("Divide la corriente de entrada en vapor (volátiles) y "
                     "líquido por VLE isotérmico NRTL.")
        return "\n".join(lines)
    except Exception:
        return None


def mech_sep_text(block) -> Optional[str]:
    """Tipo (decanter/ciclón/centrífuga/filtro), fase objetivo, η, T_op, P_op."""
    try:
        if not getattr(block, "mech_sep_active", False):
            return None
        eq_lower = (block.eq_type or "").lower()
        is_decanter = "decanter" in eq_lower
        if is_decanter:
            tipo = "Decanter L-L por densidad"
        elif "cyclone" in eq_lower:
            tipo = "Ciclón"
        elif "centrifuge" in eq_lower:
            tipo = "Centrífuga"
        else:
            tipo = "Filtro / knockout genérico"
        lines = [f"Tipo        {tipo}"]
        # 'Fase obj.' sólo aplica a separadores por fase, no a decanters L-L.
        if not is_decanter:
            tgt = getattr(block, "mech_sep_target_phase", "solid") or "solid"
            lines.append(f"Fase obj.   {tgt}")
        eff = getattr(block, "mech_sep_efficiency", None)
        if eff is not None:
            lines.append(f"η recup.    {eff * 100:.1f} %")
        if block.T_op_K > 0:
            lines.append("T_op        " + funits.fmt_canonica(
                block.T_op_K - 273.15, "°C"))
        if block.P_op_bar > 0:
            lines.append("P_op        " + funits.fmt_canonica(
                block.P_op_bar, "bar"))
        return "\n".join(lines)
    except Exception:
        return None


def _splitter_pairs(block, fs):
    """[(etiqueta, fracción)] efectivos del splitter.  Con fs usa la fuente
    única del solver (effective_split_fractions: keyed por salida si TODAS
    la traen, si no posicional) y etiqueta con el NOMBRE del stream — así el
    inspector muestra QUÉ salida lleva QUÉ fracción, no una posición.  Sin
    fs cae al display posicional legacy ("Salida N")."""
    if fs is not None:
        try:
            import flowsheet_solver as _fsv
            pairs = _fsv.effective_split_fractions(fs, block)
            if pairs:
                return [(s.name, f) for s, f in pairs]
        except Exception:
            pass
    fracs = list(getattr(block, "splitter_fractions", []) or [])
    return [(f"Salida {i+1}", f) for i, f in enumerate(fracs)]


def splitter_text(block, fs=None) -> Optional[str]:
    try:
        if not getattr(block, "splitter_active", False):
            return None
        pairs = _splitter_pairs(block, fs)
        if not pairs:
            return None
        w = max(len(lbl) for lbl, _ in pairs)
        lines = [f"{lbl:<{w}}    {f * 100:.1f} %" for lbl, f in pairs]
        s = sum(f for _, f in pairs)
        if abs(s - 1.0) > 1e-3:
            lines.append(f"⚠ fracciones suman {s:.3f} (≠ 1)")
        return "\n".join(lines)
    except Exception:
        return None


def tank_text(block, fs) -> Optional[str]:
    try:
        eq = (block.eq_type or "").lower()
        if not ("tank" in eq or "storage" in eq):
            return None
        if block.S <= 0:
            return None
        lines = [f"Capacidad   {block.S:.1f} m³"]
        if fs is not None:
            ins = [s for s in fs.streams.values()
                   if s.dst == block.id and s.mass_flow > 0]
            outs = [s for s in fs.streams.values()
                    if s.src == block.id and s.mass_flow > 0]
            flow = max([s.mass_flow for s in (ins or outs)], default=0)
            if flow > 0:
                m3_h = (flow * 1000.0 / 1000.0) / 8760.0   # tm/año ρ=1000 → m³/h
                if m3_h > 0:
                    tau_h = block.S / m3_h
                    if tau_h >= 48:
                        lines.append(f"Residencia  ≈ {tau_h/24:.1f} días "
                                     f"(tanque sobredim. p/ flujo actual)")
                    else:
                        lines.append(f"Residencia  ≈ {tau_h:.1f} h "
                                     f"(estim. con ρ=1000)")
        return "\n".join(lines)
    except Exception:
        return None


# ── Helpers de topología para los modos especiales (mismo convenio de
#    puertos que flowsheet_solver: producto / venteo-vapor-liquido) ──
def _io_streams(block, fs):
    ins = [s for s in fs.streams.values() if s.dst == block.id]
    outs = [s for s in fs.streams.values() if s.src == block.id]
    return ins, outs


def _feed_of(block, fs):
    ins, _ = _io_streams(block, fs)
    return next((s for s in ins if s.mass_flow > 0), None)


def _out_by_port(block, fs, prefixes):
    _, outs = _io_streams(block, fs)
    for s in outs:
        p = (getattr(s, "dst_port", "") or getattr(s, "src_port", "") or "")
        if any(p.startswith(px) for px in prefixes):
            return s
    return None


def _special_outs(block, fs):
    """(producto, venteo) por convenio de puertos del solver; caen a
    (primera, segunda) salida con masa si los puertos no están tagueados."""
    prod = _out_by_port(block, fs, ("producto",))
    vent = _out_by_port(block, fs, ("venteo", "vapor", "liquido"))
    if prod is None or vent is None:
        _, outs = _io_streams(block, fs)
        outs = [s for s in outs if s.mass_flow > 0]
        if len(outs) >= 2:
            prod = prod or outs[0]
            vent = vent or (outs[1] if outs[1] is not prod else outs[0])
    return prod, vent


def _evaporator_streams(block, fs):
    """(alimentación, concentrado, vahos) del evaporador, por el puerto del
    evaporador (src_port de cada salida).  El vapor de calefacción y el
    condensado (A4) no son proceso.  Si las salidas no tienen puerto, el
    convenio de siempre (_special_outs).

    _special_outs mira primero el dst_port, que en una salida es el puerto
    del equipo siguiente: con dos efectos en serie (leche_gloria) tomaba
    los vahos de EV-101 como concentrado."""
    import evaporator_steam as _evs
    feed = next((s for s in _evs.process_inlets(block, fs)
                 if s.mass_flow > 0), None)
    outs = _evs.process_outlets(block, fs)
    conc = next((s for s in outs
                 if (s.src_port or "").startswith("producto")), None)
    vap = next((s for s in outs
                if (s.src_port or "") in ("venteo", "vapor")), None)
    if conc is None or vap is None:
        return (feed or _feed_of(block, fs)), *_special_outs(block, fs)
    return feed, conc, vap


def _evaporator_steam_lines(block, fs):
    """Líneas de texto del vapor de calefacción (A4), o []."""
    import evaporator_steam as _evs
    st = _evs.steam_state(block, fs)
    if st is None:
        return []
    lines = [
        f"Vapor:         {st['m_steam_kg_h']:,.1f} kg/h a "
        f"{st['steam'].pressure_bar:.3f} bar a, {st['steam'].temperature:.1f} °C",
        f"Δh vapor→cond: {st['dh_kJ_kg']:,.1f} kJ/kg (IF97)",
        f"Calor:         {st['Q_kW']:,.1f} kW",
    ]
    if st["economia"] is not None:
        lines.append(f"Economía:      {st['economia']:.2f} kg vahos/kg vapor")
    return lines


def _evaporator_steam_metrics(block, fs):
    """Métricas del vapor de calefacción (A4), o []."""
    import evaporator_steam as _evs
    st = _evs.steam_state(block, fs)
    if st is None:
        return []
    metrics = [
        {"key": "vapor", "label": "Vapor calef.",
         "value": f"{st['m_steam_kg_h']:,.1f}", "unit": "kg/h",
         "state": "auto",
         "sub": f"Δh {st['dh_kJ_kg']:,.0f} kJ/kg"},
        {"key": "Q", "label": "Calor",
         "value": f"{st['Q_kW']:,.1f}", "unit": "kW", "state": "orange"},
    ]
    if st["economia"] is not None:
        metrics.append({"key": "economia", "label": "Economía",
                        "value": f"{st['economia']:.2f}",
                        "unit": "kg/kg", "state": "info",
                        "sub": "vahos / vapor"})
    return metrics


def component_recovery_metrics(block, fs) -> Optional[dict]:
    """Specified component recoveries and actual outlet flow evidence."""
    if not (getattr(block, "component_recovery_active", False)
            or getattr(block, "lumped_yield_active", False)):
        return None
    ins, outs = _io_streams(block, fs)
    metrics = [{"key": "feed", "label": "Alimentación",
                "value": f"{sum(s.mass_flow for s in ins):,.3f}",
                "unit": "tm/a", "state": "auto"}]
    for s in outs:
        metrics.append({"key": f"out_{s.id}", "label": s.src_port or s.name,
                        "value": f"{s.mass_flow:,.3f}", "unit": "tm/a",
                        "state": "auto"})
    return {"status": [{"text": "Recuperaciones especificadas", "kind": "spec"}],
            "metrics": metrics, "figure": None,
            "warnings": ["La recuperación es una especificación; no predice equilibrio de fases."]}


def component_recovery_text(block, fs) -> Optional[str]:
    data = component_recovery_metrics(block, fs)
    if data is None:
        return None
    lines = ["Recuperaciones especificadas por componente (base másica)."]
    if getattr(block, "lumped_yield_active", False):
        lines.append(getattr(block, "lumped_yield_basis", ""))
    for port, composition in (getattr(block, "component_recoveries", {}) or {}).items():
        amounts = ", ".join(f"{name}: {float(fraction) * 100:g} %"
                            for name, fraction in composition.items())
        lines.append(f"{port}: {amounts or 'sin recuperaciones explícitas'}")
    lines.append("Remanente → " + getattr(block, "component_recovery_default_port", ""))
    lines += [f"{m['label']}: {m['value']} {m['unit']}" for m in data["metrics"]]
    lines += data["warnings"]
    return "\n".join(lines)


def cooling_tower_metrics(block, fs) -> Optional[dict]:
    """Measured operating point: air/water balances, not a Merkel prediction."""
    if not getattr(block, "cooling_tower_active", False):
        return None
    ins, outs = _io_streams(block, fs)
    cold = next((s for s in outs if s.src_port == "agua_fria"), None)
    gas = next((s for s in outs if s.src_port == "vapor_loss"), None)
    purge = next((s for s in outs if s.src_port == "blowdown"), None)
    air = [s for s in ins if s.phase in ("gas", "vapor")]
    if cold is None or gas is None or purge is None or not air or gas.mass_flow <= 0:
        return None
    from cooling_tower import water_relative_humidity
    from stream_enthalpy import block_delta_h_kW
    water_in_air = sum(s.mass_flow * (s.composition or {}).get("water", 0) for s in air)
    dry_air = sum(s.mass_flow for s in air) - water_in_air
    evaporated = gas.mass_flow * (gas.composition or {}).get("water", 0) - water_in_air
    rh = water_relative_humidity(gas.composition, gas.temperature, gas.pressure_bar)
    delta_h = block_delta_h_kW(ins, outs)
    metrics = [
        {"key": "cold", "label": "Agua fría", "value": f"{cold.mass_flow:,.3f}", "unit": "tm/a", "state": "auto"},
        {"key": "air", "label": "Aire seco", "value": f"{dry_air:,.3f}", "unit": "tm/a", "state": "spec"},
        {"key": "evap", "label": "Agua evaporada", "value": f"{evaporated:,.3f}", "unit": "tm/a", "state": "auto"},
        {"key": "purge", "label": "Purga", "value": f"{purge.mass_flow:,.3f}", "unit": "tm/a", "state": "auto"},
        {"key": "rh", "label": "Humedad relativa de salida", "value": f"{rh * 100:.2f}", "unit": "%", "state": "auto"},
        {"key": "tcold", "label": "T agua fría", "value": f"{cold.temperature:.2f}", "unit": "°C", "state": "spec"},
        {"key": "tair", "label": "T aire de salida", "value": f"{gas.temperature:.2f}", "unit": "°C", "state": "spec"},
    ]
    if delta_h is not None:
        metrics.append({"key": "closure", "label": "H salida − H entrada",
                        "value": f"{delta_h:.5g}", "unit": "kW", "state": "auto"})
    return {"status": [{"text": "Balance de agua y aire húmedo", "kind": "neutral"}],
            "metrics": metrics, "figure": None,
            "warnings": ["Temperaturas de salida y aire especificados; no calcula capacidad por Merkel."]}


def cooling_tower_text(block, fs) -> Optional[str]:
    data = cooling_tower_metrics(block, fs)
    if data is None:
        return None
    return "\n".join(["Torre de enfriamiento: balance de agua y aire húmedo."]
                     + [f"{m['label']}: {m['value']} {m['unit']}" for m in data["metrics"]]
                     + data["warnings"])


def dryer_text(block, fs) -> Optional[str]:
    """Secador: humedad in→out, agua evaporada (evidencia post-solve —
    antes el tipo solo tenía editor de specs y ninguna evidencia)."""
    try:
        eq = (block.eq_type or "").lower()
        active = getattr(block, "dryer_active", False)
        if not active and "dryer" not in eq:
            return None
        feed = _feed_of(block, fs)
        dry, vent = _special_outs(block, fs)
        if feed is None or dry is None or vent is None:
            return None
        moist_c = getattr(block, "moisture_component", "") or "water"
        comp_in = {c: feed.mass_flow * w
                   for c, w in (feed.composition or {}).items()}
        m_moist_in = comp_in.get(moist_c, 0.0)
        x_in = m_moist_in / feed.mass_flow if feed.mass_flow > 0 else 0.0
        if active:
            x_out = float(getattr(block, "final_moisture", 0.0) or 0.0)
            hum_line = f"Humedad final:  {x_out * 100:.1f} %  (declarada)"
        else:
            if dry.mass_flow <= 0 and vent.mass_flow <= 0:
                return None
            hum_line = ("Corrientes lockeadas (modo automático inactivo)")
        lines = [
            f"Humedad in:     {x_in * 100:.1f} %  ({moist_c})",
            hum_line,
            f"Evaporado:      {vent.mass_flow:,.0f} tm/a → venteo",
            f"Producto seco:  {dry.mass_flow:,.0f} tm/a",
        ]
        return "\n".join(lines)
    except Exception:
        return None


def crystallizer_text(block, fs) -> Optional[str]:
    """Cristalizador: soluto, yield, cristales vs licor madre.

    Con el modo automático INACTIVO y corrientes especificadas,
    la evidencia sale de las corrientes y
    lo dice — no muestra specs que el solver no aplicó."""
    try:
        eq = (block.eq_type or "").lower()
        active = getattr(block, "crystallizer_active", False)
        if not active and "crystallizer" not in eq:
            return None
        feed = _feed_of(block, fs)
        prod, vent = _special_outs(block, fs)
        if feed is None or prod is None or vent is None:
            return None
        if active:
            solute = (getattr(block, "solute_component", "")
                      or feed.main_component or "?")
            yield_ = float(getattr(block, "crystal_yield", 0.0) or 0.0)
            comp_in = {c: feed.mass_flow * w
                       for c, w in (feed.composition or {}).items()}
            m_solute_in = comp_in.get(solute, 0.0)
            lines = [
                f"Soluto:        {solute}  ({m_solute_in:,.0f} tm/a en feed)",
                f"Yield:         {yield_ * 100:.1f} %  (declarado)",
                f"Cristales:     {prod.mass_flow:,.0f} tm/a  (soluto puro, "
                f"modelo simple)",
                f"Licor madre:   {vent.mass_flow:,.0f} tm/a",
            ]
            solubility = getattr(block, "crystallizer_solubility_kg_per_kg_solvent", None)
            if solubility is not None:
                solvent = getattr(block, "crystallizer_solvent_component", "water")
                lines += [f"Solubilidad:   {solubility:g} kg de soluto/kg de {solvent}",
                          "Base del yield: exceso de soluto sobre la capacidad de disolución.",
                          f"T de la especificación: {block.T_op_K - 273.15:g} °C"]
        else:
            if prod.mass_flow <= 0 and vent.mass_flow <= 0:
                return None
            split = (prod.mass_flow / feed.mass_flow * 100.0
                     if feed.mass_flow > 0 else 0.0)
            lines = [
                "Corrientes lockeadas (modo automático inactivo)",
                f"Feed:          {feed.mass_flow:,.0f} tm/a",
                f"Producto:      {prod.mass_flow:,.0f} tm/a  "
                f"({split:.1f} % del feed)",
                f"Venteo:        {vent.mass_flow:,.0f} tm/a",
            ]
        return "\n".join(lines)
    except Exception:
        return None


def evaporator_text(block, fs) -> Optional[str]:
    """Evaporador: factor de concentración, vapor retirado, sólidos.

    Con el modo automático INACTIVO y corrientes especificadas,
    el CF se calcula EFECTIVO desde las corrientes y la
    procedencia queda dicha."""
    try:
        eq = (block.eq_type or "").lower()
        active = getattr(block, "evaporator_active", False)
        if not active and "evaporator" not in eq:
            return None
        feed, conc, vap = _evaporator_streams(block, fs)
        if feed is None or conc is None or vap is None:
            return None
        vol_c = getattr(block, "volatile_component", "") or "water"
        comp_in = {c: feed.mass_flow * w
                   for c, w in (feed.composition or {}).items()}
        m_nonvol = sum(m for c, m in comp_in.items() if c != vol_c)
        x_in = m_nonvol / feed.mass_flow if feed.mass_flow > 0 else 0.0
        x_out = (m_nonvol / conc.mass_flow) if conc.mass_flow > 0 else 0.0
        if active:
            cf = float(getattr(block, "concentration_factor", 0.0) or 0.0)
            cf_line = f"Factor conc.:  ×{cf:.2f}  (declarado)"
        else:
            if conc.mass_flow <= 0:
                return None
            cf_ef = feed.mass_flow / conc.mass_flow
            cf_line = (f"Factor conc.:  ×{cf_ef:.2f}  (efectivo, de "
                       f"corrientes lockeadas — modo automático inactivo)")
        lines = [
            cf_line,
            f"Sólidos:       {x_in * 100:.1f} % → {x_out * 100:.1f} %",
            f"Evaporado:     {vap.mass_flow:,.0f} tm/a de {vol_c}",
            f"Concentrado:   {conc.mass_flow:,.0f} tm/a",
        ]
        lines += _evaporator_steam_lines(block, fs)
        return "\n".join(lines)
    except Exception:
        return None


def boiler_text(block, fs) -> Optional[str]:
    """Caldera: BFW → vapor, duty, energía específica vs ΔH agua."""
    try:
        eq = (block.eq_type or "").lower()
        if "boiler" not in eq:
            return None
        ins, outs = _io_streams(block, fs)
        feed = next((s for s in ins if s.mass_flow > 0), None)
        # A3.5: con purga, el vapor es el del puerto «vapor_out»
        steam = next((s for s in outs if s.mass_flow > 0
                      and (s.src_port or "") == "vapor_out"), None) \
            or next((s for s in outs if s.mass_flow > 0
                     and (s.src_port or "") != "blowdown"), None)
        if feed is None or steam is None:
            return None
        duty = float(getattr(block, "duty", 0.0) or 0.0)
        eta = float(getattr(block, "efficiency", 0.0) or 0.0)
        from flowsheet_model import SEC_PER_YEAR, TM_TO_KG
        m_kg_s = steam.mass_flow * TM_TO_KG / SEC_PER_YEAR
        lines = [
            f"Vapor:        {steam.mass_flow:,.0f} tm/a "
            f"({m_kg_s * 3.6:,.1f} t/h) a {steam.pressure_bar:.1f} bar",
            f"BFW:          {feed.temperature:.0f} °C → "
            f"{steam.temperature:.0f} °C ({steam.phase})",
            f"Duty:         {duty:,.0f} kW",
        ]
        if m_kg_s > 0 and duty > 0:
            lines.append(f"Específica:   {duty / m_kg_s:,.0f} kJ/kg vapor "
                         f"(sensible + latente)")
        if eta > 0:
            lines.append(f"η caldera:    {eta:.2f}")
        return "\n".join(lines)
    except Exception:
        return None


# ── A3.4 Estación reductora: PRV y desobrecalentador ────────────────
# Misma fuente que el solver (steam_station.prv_state / dsh_state).
_PRV_FUENTE = ("estrangulamiento isoentálpico · h por IAPWS-IF97 (vapor) · "
               "tag ISA 5.1 PCV")
_DSH_FUENTE = ("balance de entalpía (Spirax Sarco, The Steam and Condensate "
               "Loop, mód. 15.1) · h del solver: vapor IF97, agua Cp")


def prv_text(block, fs) -> Optional[str]:
    """Válvula reductora (A3.4): presión de ajuste aguas abajo,
    estrangulamiento isoentálpico y sobrecalentamiento a la salida."""
    try:
        import steam_station as _ss
        if not _ss.is_prv(block):
            return None
        if not _ss.is_active_prv(block):
            return ("Presión de ajuste no declarada: el solver trata la "
                    "válvula como paso directo.\nDeclarar la presión de "
                    "ajuste aguas abajo en «Modo especial».")
        st = _ss.prv_state(block, fs)
        if st is None:
            return None
        lines = [
            f"Estado:       {'regula' if st['regula'] else 'abierta del todo (no regula)'}",
            f"P:            {st['P_in']:.2f} → {st['P_out']:.2f} bar a  "
            f"(ajuste {st['P_set']:.2f} bar a = "
            f"{st['P_set'] - _ss.P_ATM_BAR:.2f} bar g)",
            f"T:            {st['T_in']:.1f} → {st['T_out']:.1f} °C",
        ]
        if st["h_in"] is not None:
            lines.append(f"h:            {st['h_in']:.1f} kJ/kg = constante "
                         f"(isoentálpica)")
        if st["sobrecalentamiento_out"] is not None:
            lines.append(f"Salida:       {st['sobrecalentamiento_out']:+.1f} K "
                         f"sobre T_sat = {st['Tsat_out']:.1f} °C "
                         f"(vapor sobrecalentado)")
        lines.append(f"Caudal:       {st['m_kgh']:,.0f} kg/h")
        lines.append("PSV aguas abajo: " + (st["psv_aguas_abajo"] or "ninguna"))
        lines.append(f"Fuente: {_PRV_FUENTE}")
        lines += [f"⚠ {a}" for a in st["avisos"]]
        return "\n".join(lines)
    except Exception:
        return None


def prv_metrics(block, fs) -> Optional[dict]:
    """Estructurado de prv_text(). Misma fuente."""
    try:
        import steam_station as _ss
        if not _ss.is_prv(block):
            return None
        if not _ss.is_active_prv(block):
            return {"status": [{"text": "Sin presión de ajuste",
                                "kind": "warn"}],
                    "metrics": [], "figure": None,
                    "warnings": ["Presión de ajuste no declarada: se trata "
                                 "como válvula de paso. Declararla en "
                                 "«Modo especial»."]}
        st = _ss.prv_state(block, fs)
        if st is None:
            return None
        sh = st["sobrecalentamiento_out"]
        metrics = [
            {"key": "P", "label": "P",
             "value": f"{st['P_in']:.2f} → {st['P_out']:.2f}",
             "unit": "bar a", "state": "auto",
             "sub": f"ajuste {st['P_set']:.2f} bar a"},
            {"key": "T", "label": "T",
             "value": f"{st['T_in']:.1f} → {st['T_out']:.1f}",
             "unit": "°C", "state": "auto", "sub": "isoentálpica"},
            {"key": "sh", "label": "Sobrecal.",
             "value": f"{sh:+.1f}" if sh is not None else "—", "unit": "K",
             "state": "info",
             "sub": (f"T_sat {st['Tsat_out']:.1f} °C"
                     if st["Tsat_out"] is not None else "")},
            {"key": "h", "label": "h",
             "value": f"{st['h_in']:.1f}" if st["h_in"] is not None else "—",
             "unit": "kJ/kg", "state": "info",
             "sub": "se conserva (cero: líq. 25 °C)"},
            {"key": "m", "label": "Caudal",
             "value": f"{st['m_kgh']:,.0f}", "unit": "kg/h",
             "state": "auto", "sub": "entra = sale"},
            {"key": "psv", "label": "PSV",
             "value": st["psv_aguas_abajo"] or "ninguna",
             "state": "auto" if st["psv_aguas_abajo"] else "danger",
             "sub": "aguas abajo (A6)"},
            {"key": "src", "label": "Fuente", "value": "IF97",
             "state": "info", "span": 3, "sub": _PRV_FUENTE},
        ]
        status = [{"text": "Regula" if st["regula"] else "No regula",
                   "kind": "accent" if st["regula"] else "warn"}]
        return {"status": status, "metrics": metrics, "figure": None,
                "warnings": list(st["avisos"])}
    except Exception:
        return None


def desuperheater_text(block, fs) -> Optional[str]:
    """Desobrecalentador (A3.4): agua de inyección por balance de
    entalpía hacia la T objetivo."""
    try:
        import steam_station as _ss
        if not _ss.is_dsh(block):
            return None
        if not _ss.is_active_dsh(block):
            return ("Sin T objetivo ni margen sobre saturación: el solver "
                    "no calcula el agua de inyección.\nDeclararlos en "
                    "«Modo especial».")
        st = _ss.dsh_state(block, fs)
        if st is None or st["T_obj"] is None:
            return None
        lines = [
            f"Objetivo:     {st['T_obj']:.1f} °C ({st['origen_obj']}) a "
            f"{st['P_out']:.2f} bar a; T_sat = {st['Tsat']:.1f} °C",
            f"Vapor:        {st['m_s_kgh']:,.0f} kg/h a {st['T_in']:.1f} °C",
            f"Agua:         {st['m_w_kgh']:,.0f} kg/h"
            + (f"  (requerida {st['m_req_kgh']:,.0f})"
               if abs(st['m_w_kgh'] - st['m_req_kgh']) > 0.5 else ""),
            f"Salida:       {st['m_out_kgh']:,.0f} kg/h",
        ]
        if st["calculable"]:
            lines.append(
                f"Balance:      m_agua = m_vap·(h_vap − h_obj)/(h_obj − h_agua)"
                f" = ({st['h_s']:.1f} − {st['h_obj']:.1f})/"
                f"({st['h_obj']:.1f} − {st['h_w']:.1f})·m_vap")
        lines.append(f"Fuente: {_DSH_FUENTE}")
        lines += [f"⚠ {a}" for a in st["avisos"]]
        return "\n".join(lines)
    except Exception:
        return None


def desuperheater_metrics(block, fs) -> Optional[dict]:
    """Estructurado de desuperheater_text(). Misma fuente."""
    try:
        import steam_station as _ss
        if not _ss.is_dsh(block):
            return None
        if not _ss.is_active_dsh(block):
            return {"status": [{"text": "Sin objetivo", "kind": "warn"}],
                    "metrics": [], "figure": None,
                    "warnings": ["Sin T objetivo ni margen sobre saturación: "
                                 "declararlos en «Modo especial»."]}
        st = _ss.dsh_state(block, fs)
        if st is None or st["T_obj"] is None:
            return None
        problema = st["no_alcanza"] or st["sobra"] or st["bajo_saturacion"]
        metrics = [
            {"key": "Tobj", "label": "T obj.",
             "value": f"{st['T_obj']:.1f}", "unit": "°C", "state": "spec",
             "sub": st["origen_obj"]},
            {"key": "Tsat", "label": "T sat",
             "value": f"{st['Tsat']:.1f}", "unit": "°C", "state": "info",
             "sub": f"{st['P_out']:.2f} bar a"},
            {"key": "Tin", "label": "T vapor",
             "value": f"{st['T_in']:.1f}", "unit": "°C", "state": "auto",
             "sub": f"{st['m_s_kgh']:,.0f} kg/h"},
            {"key": "agua", "label": "Agua",
             "value": f"{st['m_w_kgh']:,.0f}", "unit": "kg/h",
             "state": "danger" if st["no_alcanza"] else "auto",
             "sub": (f"requerida {st['m_req_kgh']:,.0f}"
                     if st["no_alcanza"] or st["sobra"]
                     else "por balance")},
            {"key": "out", "label": "Salida",
             "value": f"{st['m_out_kgh']:,.0f}", "unit": "kg/h",
             "state": "auto", "sub": "vapor + agua"},
            {"key": "src", "label": "Fuente", "value": "Spirax 15.1",
             "state": "info", "span": 3, "sub": _DSH_FUENTE},
        ]
        status = [{"text": "Revisar" if problema else "Desobrecalienta",
                   "kind": "warn" if problema else "accent"}]
        return {"status": status, "metrics": metrics, "figure": None,
                "warnings": list(st["avisos"])}
    except Exception:
        return None


# ── A3.3 Desaireador ─────────────────────────────────────────────────
# Misma fuente que el solver (deaerator.deaerator_state).
_DA_FUENTE = ("balance de entalpía · DOE Steam Tip Sheet #18 · saturación "
              "IAPWS-IF97")
_DA_VENTEO_SUPUESTO = ("venteo = fracción declarada del vapor (supuesto: el "
                       "DOE no da un valor; depende del tipo, tamaño y makeup)")


# A4: cómo se fija el makeup (deaerator.makeup_mode).
_DA_MAKEUP_TXT = {
    "balance": "por balance: repone purga, venteos y condensado no "
               "retornado (control de nivel)",
    "fijado": "(fijado por el usuario)",
    "vapor_fijado": "(vapor fijado: el makeup no se calcula)",
    "sin_demanda": "(el BFW no tiene demanda conocida aguas abajo)",
}
_DA_MAKEUP_SUB = {
    "balance": "por balance · control de nivel",
    "fijado": "fijado por el usuario",
    "vapor_fijado": "vapor fijado",
    "sin_demanda": "sin demanda aguas abajo",
}


def deaerator_text(block, fs) -> Optional[str]:
    """Desaireador (A3.3): BFW saturado a la P del tanque, vapor de
    calentamiento por balance, venteo como fracción declarada."""
    try:
        import deaerator as _da
        if not _da.is_deaerator(block):
            return None
        if not _da.is_active_deaerator(block):
            return ("Presión del tanque no declarada: el solver no aplica el "
                    "modelo del desaireador.\nDeclararla en «Modo especial».")
        st = _da.deaerator_state(block, fs)
        if st is None:
            return None
        T_bfw = st["T_bfw"]
        lines = [
            f"Tanque:       {st['P']:.3f} bar a "
            f"({st['P'] - _da.P_ATM_BAR:.2f} bar g), T_sat = {st['Tsat']:.1f} °C",
            f"Líquidos:     {st['L_kgh']:,.0f} kg/h (retorno + makeup)",
            f"Vapor:        {st['S_kgh']:,.0f} kg/h"
            + (f"  (requerido {st['S_req_kgh']:,.0f})"
               if st["S_req_kgh"] is not None
               and abs(st["S_req_kgh"] - st["S_kgh"]) > 0.5 else ""),
            f"Venteo:       {st['V_kgh']:,.1f} kg/h "
            f"(fracción {st['f_venteo']:.3f} del vapor)",
            f"BFW:          {st['B_kgh']:,.0f} kg/h a "
            + (f"{T_bfw:.1f} °C" if T_bfw is not None else "—")
            + (" (saturado)" if st["caso"] != "falta" else " (subenfriado)"),
        ]
        mm = _da.makeup_mode(block, fs)
        if mm is not None:
            lines.append(f"Makeup:       {mm['M_kgh']:,.1f} kg/h "
                         + _DA_MAKEUP_TXT.get(mm["modo"], ""))
        lines += [
            "Balance:      Σ L·h + S·h_s = B·h_f(P) + V·h_g(P)",
            f"Fuente: {_DA_FUENTE}",
            f"Supuesto: {_DA_VENTEO_SUPUESTO}",
        ]
        lines += [f"⚠ {a}" for a in st["avisos"]]
        return "\n".join(lines)
    except Exception:
        return None


def deaerator_metrics(block, fs) -> Optional[dict]:
    """Estructurado de deaerator_text(). Misma fuente."""
    try:
        import deaerator as _da
        if not _da.is_deaerator(block):
            return None
        if not _da.is_active_deaerator(block):
            return {"status": [{"text": "Sin presión", "kind": "warn"}],
                    "metrics": [], "figure": None,
                    "warnings": ["Presión del tanque no declarada: "
                                 "declararla en «Modo especial»."]}
        st = _da.deaerator_state(block, fs)
        if st is None:
            return None
        ok = st["caso"] == "cierra"
        T_bfw = st["T_bfw"]
        metrics = [
            {"key": "P", "label": "P tanque",
             "value": f"{st['P']:.3f}", "unit": "bar a", "state": "spec",
             "sub": f"T_sat {st['Tsat']:.1f} °C"},
            {"key": "L", "label": "Líquidos",
             "value": f"{st['L_kgh']:,.0f}", "unit": "kg/h",
             "state": "auto", "sub": "retorno + makeup"},
            {"key": "S", "label": "Vapor",
             "value": f"{st['S_kgh']:,.0f}", "unit": "kg/h",
             "state": "danger" if st["caso"] == "falta" else "auto",
             "sub": "por balance" if ok else (
                 "falta" if st["caso"] == "falta" else "sobra")},
            {"key": "V", "label": "Venteo",
             "value": f"{st['V_kgh']:,.1f}", "unit": "kg/h",
             "state": "orange" if st["caso"] == "sobra" else "spec",
             "sub": f"f = {st['f_venteo']:.3f} (supuesto)"},
            {"key": "B", "label": "BFW",
             "value": f"{st['B_kgh']:,.0f}", "unit": "kg/h",
             "state": "auto",
             "sub": (f"{T_bfw:.1f} °C" if T_bfw is not None else "—")
             + (" saturado" if st["caso"] != "falta" else " subenfriado")},
        ]
        mm = _da.makeup_mode(block, fs)
        if mm is not None:
            metrics.append(
                {"key": "M", "label": "Makeup",
                 "value": f"{mm['M_kgh']:,.1f}", "unit": "kg/h",
                 "state": "auto" if mm["modo"] == "balance" else "spec",
                 "sub": _DA_MAKEUP_SUB.get(mm["modo"], "")})
        metrics.append({"key": "src", "label": "Fuente", "value": "DOE #18",
                        "state": "info", "span": 3, "sub": _DA_FUENTE})
        status = [{"text": "Cierra" if ok else (
            "Falta vapor" if st["caso"] == "falta" else "Sobra vapor"),
            "kind": "accent" if ok else "warn"}]
        return {"status": status, "metrics": metrics, "figure": None,
                "warnings": list(st["avisos"])}
    except Exception:
        return None


_PSV_FUENTE = ("ASME BPVC I PG-67/VIII UG-125 · API 520-I / 526 / 521")


_PSV_AREA_FUENTE = ("API 520-I ec. de vapor (Napier) · K_SH tabla 10.ª ed. "
                    "· orificios API 526")


def _psv_sizing_lines(dim) -> list:
    """Líneas de texto del dimensionamiento API 520-I (A6.1)."""
    if dim is None:
        return []
    lines = [
        "— Dimensionamiento (API 520-I, vapor) —",
        f"Carga W:      {dim['W_kgh']:,.0f} kg/h"
        + ("  (declarada)" if dim["carga_declarada"]
           else "  (todo lo que entra)"),
        f"P1 alivio:    {dim['P1_bar']:.2f} bar a = ajuste + "
        f"{dim['sobrepresion_bar']:.2f} bar "
        + ("(mínimo 3 psi)" if dim["minimo_3psi"]
           else f"({dim['sobrepresion_pct']:g} % sobrepresión)"),
    ]
    if dim["area_mm2"] is None:
        return lines + ["Área requerida: no calculada (ver aviso)"]
    lines += [
        f"Factores:     K_d {dim['K_d']:.3f} · K_b {dim['K_b']:.2f} · "
        f"K_c {dim['K_c']:.2f} · K_N {dim['K_N']:.4f} · "
        f"K_SH {dim['K_SH']:.3f}"
        + (f"  (T {dim['T_in_C']:.1f} °C, sobrecalentado)"
           if dim["sobrecalentado"] else "  (saturado)"),
        f"Área requerida: {dim['area_mm2']:,.0f} mm²  "
        f"({dim['area_mm2'] / _IN2_MM2:.3f} in²)",
    ]
    if dim["orificio"]:
        lines.append(
            f"Orificio API 526: {dim['orificio']}  "
            f"({dim['area_orificio_mm2']:,.0f} mm², alivia "
            f"{dim['capacidad_orificio_kgh']:,.0f} kg/h a P1)")
    else:
        lines.append("Orificio API 526: ninguno (excede el T)")
    lines.append(f"Fuente: {_PSV_AREA_FUENTE}")
    return lines


_IN2_MM2 = 645.16


def _psv_sizing_warnings(st, dim) -> list:
    """Avisos del dimensionamiento sin repetir el «EXCEDE la capacidad»
    que psv_state ya da cuando la válvula está abierta."""
    if dim is None:
        return []
    out = []
    for a in dim["avisos"]:
        if (st is not None and st.get("excede_capacidad")
                and a.startswith("capacidad declarada")):
            continue
        out.append(a)
    return out


def _psv_standby(block, fs):
    """PSV activa sin caudal de entrada (rama de protección de un cabezal
    que no alivia): presión de la rama, ajuste y capacidad, sin descarga.
    psv_state devuelve None en ese caso porque no hay operación que
    calcular; el inspector igual muestra que la válvula está cerrada."""
    import safety_valve as _sv
    ins, _paso, vent = _sv.identify_streams(fs, block)
    if not ins:
        return None
    if sum(float(s.mass_flow or 0.0) for s in ins) > 0:
        return None
    p_in = max(float(s.pressure_bar or 0.0) for s in ins)
    p_set = float(block.psv_set_pressure_bar)
    cap = float(getattr(block, "psv_capacity_kg_h", 0.0) or 0.0)
    return {"P_in": p_in, "P_set": p_set, "capacidad_kgh": cap,
            "venteo": vent is not None}


def psv_text(block, fs) -> Optional[str]:
    """Válvula de seguridad (A3.7): apertura frente a la presión de
    ajuste, descarga hasta la capacidad declarada.  Misma fuente que el
    solver (safety_valve.psv_state)."""
    try:
        import safety_valve as _sv
        if not _sv.is_psv(block):
            return None
        if not _sv.is_active_psv(block):
            return ("Presión de ajuste no declarada: el solver trata la "
                    "válvula como paso directo (comportamiento previo a "
                    "A3.7).\nDeclarar P de ajuste y capacidad en «Modo "
                    "especial» para modelarla como PSV.")
        st = _sv.psv_state(block, fs)
        if st is None:
            sb = _psv_standby(block, fs)
            if sb is None:
                return None
            return "\n".join([
                "Estado:       cerrada (sin caudal: protege la rama)",
                f"P rama:       {sb['P_in']:.2f} bar a  ·  ajuste "
                f"{sb['P_set']:.2f} bar a ({sb['P_set'] - _sv.P_ATM_BAR:.2f} "
                f"bar g)",
                "Entra:        0 kg/h",
                "Caudal a aliviar: 0 kg/h",
                f"Capacidad:    {sb['capacidad_kgh']:,.0f} kg/h"
                if sb["capacidad_kgh"] > 0 else "Capacidad:    no declarada",
                "Descarga:     0 kg/h → venteo",
                f"Fuente: {_PSV_FUENTE}",
            ])
        estado = "ABIERTA (alivia)" if st["abierta"] else "cerrada"
        lines = [
            f"Estado:       {estado}",
            f"P entrada:    {st['P_in']:.2f} bar a  ·  ajuste "
            f"{st['P_set']:.2f} bar a ({st['P_set'] - _sv.P_ATM_BAR:.2f} "
            f"bar g)",
            f"Entra:        {st['m_in_kgh']:,.0f} kg/h",
            f"Caudal a aliviar: {st['demanda_kgh']:,.0f} kg/h"
            + ("  (carga declarada)" if st["carga_declarada_kgh"] > 0
               else "  (todo lo que entra: salida bloqueada)")
            if st["abierta"] else "Caudal a aliviar: 0 kg/h",
            f"Capacidad:    {st['capacidad_kgh']:,.0f} kg/h"
            if st["capacidad_kgh"] > 0 else "Capacidad:    no declarada",
            f"Descarga:     {st['descarga_kgh']:,.0f} kg/h → venteo",
            f"Paso:         {st['paso_kgh']:,.0f} kg/h → salida",
            "Balance: masa Σin = Σout; isoentálpica, sin calor ni trabajo",
            f"Fuente: {_PSV_FUENTE}",
        ]
        dim = _sv.psv_sizing(block, fs)
        lines += _psv_sizing_lines(dim)
        lines += [f"⚠ {a}" for a in st["avisos"]]
        lines += [f"⚠ {a}" for a in _psv_sizing_warnings(st, dim)]
        return "\n".join(lines)
    except Exception:
        return None


def psv_metrics(block, fs) -> Optional[dict]:
    """Estructurado de psv_text(). Misma fuente."""
    try:
        import safety_valve as _sv
        if not _sv.is_psv(block):
            return None
        if not _sv.is_active_psv(block):
            return {"status": [{"text": "Sin presión de ajuste",
                                "kind": "warn"}],
                    "metrics": [], "figure": None,
                    "warnings": ["Presión de ajuste no declarada: se trata "
                                 "como válvula de paso (previo a A3.7). "
                                 "Declararla en «Modo especial»."]}
        st = _sv.psv_state(block, fs)
        if st is None:
            sb = _psv_standby(block, fs)
            if sb is None:
                return None
            return {"status": [{"text": "Cerrada", "kind": "accent"}],
                    "metrics": [
                        {"key": "P", "label": "P / ajuste",
                         "value": f"{sb['P_in']:.2f} / {sb['P_set']:.2f}",
                         "unit": "bar a", "state": "info",
                         "sub": f"ajuste {sb['P_set'] - _sv.P_ATM_BAR:.2f} "
                                f"bar g"},
                        {"key": "cap", "label": "Capacidad",
                         "value": (f"{sb['capacidad_kgh']:,.0f}"
                                   if sb["capacidad_kgh"] > 0 else "—"),
                         "unit": "kg/h", "state": "spec",
                         "sub": "declarada (API 526)"},
                        {"key": "desc", "label": "Descarga",
                         "value": "0", "unit": "kg/h", "state": "auto",
                         "sub": "sin caudal en la rama"},
                    ],
                    "figure": None, "warnings": []}
        status = [{"text": "Abierta — alivia" if st["abierta"]
                   else "Cerrada", "kind": "warn" if st["abierta"]
                   else "accent"}]
        metrics = [
            {"key": "P", "label": "P / ajuste",
             "value": f"{st['P_in']:.2f} / {st['P_set']:.2f}",
             "unit": "bar a", "state": "info",
             "sub": f"ajuste {st['P_set'] - _sv.P_ATM_BAR:.2f} bar g"},
            {"key": "dem", "label": "A aliviar",
             "value": f"{st['demanda_kgh']:,.0f}", "unit": "kg/h",
             "state": "spec" if st["carga_declarada_kgh"] > 0 else "auto",
             "sub": ("carga declarada" if st["carga_declarada_kgh"] > 0
                     else "todo lo que entra")},
            {"key": "cap", "label": "Capacidad",
             "value": (f"{st['capacidad_kgh']:,.0f}"
                       if st["capacidad_kgh"] > 0 else "—"),
             "unit": "kg/h",
             "state": "danger" if st["excede_capacidad"] else "spec",
             "sub": "declarada (API 526)"},
            {"key": "desc", "label": "Descarga",
             "value": f"{st['descarga_kgh']:,.0f}", "unit": "kg/h",
             "state": "orange" if st["descarga_kgh"] > 0 else "auto",
             "sub": "→ venteo"},
            {"key": "paso", "label": "Paso",
             "value": f"{st['paso_kgh']:,.0f}", "unit": "kg/h",
             "state": "auto", "sub": "→ salida"},
        ]
        dim = _sv.psv_sizing(block, fs)
        if dim is not None:
            calc = dim["area_mm2"] is not None
            metrics += [
                {"key": "areq", "label": "Área requerida",
                 "value": f"{dim['area_mm2']:,.0f}" if calc else "—",
                 "unit": "mm²", "state": "info" if calc else "alert",
                 "sub": (f"K_N {dim['K_N']:.3f} · K_SH {dim['K_SH']:.3f} · "
                         f"P1 {dim['P1_bar']:.2f} bar a" if calc
                         else "no calculada (ver aviso)")},
                {"key": "orif", "label": "Orificio API 526",
                 "value": (dim["orificio"] or ("> T" if dim["excede_T"]
                                               else "—")),
                 "state": ("danger" if dim["excede_T"]
                           else "info" if dim["orificio"] else "alert"),
                 "sub": (f"{dim['area_orificio_mm2']:,.0f} mm² · alivia "
                         f"{dim['capacidad_orificio_kgh']:,.0f} kg/h"
                         if dim["orificio"] else
                         "carga sobre el orificio más grande"
                         if dim["excede_T"] else "sin área")},
            ]
            if dim["capacidad_insuficiente"]:
                for m in metrics:
                    if m["key"] == "cap":
                        m["state"] = "danger"
        metrics.append(
            {"key": "src", "label": "Fuente",
             "value": "ASME / API", "state": "info", "span": 3,
             "sub": (f"{_PSV_FUENTE} · K_SH: tabla 10.ª ed."
                     if dim is not None else _PSV_FUENTE)})
        return {"status": status, "metrics": metrics, "figure": None,
                "warnings": list(st["avisos"])
                + _psv_sizing_warnings(st, dim)}
    except Exception:
        return None


SIGHT_GLASS_EQ_TYPE = "Sight glass — flow"
_MIRILLA_FUENTE = "símbolo ISO 10628-2 · tag ISA 5.1 (F + G = visor)"


def _sight_glass_case(block, fs):
    if (block.eq_type or "") != SIGHT_GLASS_EQ_TYPE:
        return None
    ins, outs = _io_streams(block, fs)
    feed = next((s for s in ins if s.mass_flow > 0), None)
    out = next((s for s in outs if s.mass_flow > 0), None)
    if feed is None or out is None:
        return None
    vf = float(getattr(out, "vapor_fraction", 0.0) or 0.0)
    phase = (out.phase or feed.phase or "").lower()
    if phase in ("vapor", "gas") or vf >= 0.999:
        visto = "vapor: si está aguas abajo de una trampa, la trampa deja pasar vapor"
    elif vf > 0.0 or phase == "two_phase":
        visto = "mezcla líquido + vapor (revaporizado o vapor vivo)"
    else:
        visto = "líquido (condensado)"
    return feed, out, vf, visto


def sight_glass_text(block, fs) -> Optional[str]:
    """Mirilla / visor de flujo (A3.8): paso directo sin balance propio.

    El solver no le da modelo: masa, composición y entalpía pasan iguales
    (pass-through por tipo) y su ΔP es despreciable (supuesto: el paso de
    una mirilla en línea es del diámetro de la cañería).  Va aguas abajo de
    las trampas para ver si descargan condensado o dejan pasar vapor.

    Los «ojos de seguridad» del pedido son estas mirillas (confirmado por
    Karma el 2026-12-24, ROADMAP §8)."""
    try:
        case = _sight_glass_case(block, fs)
        if case is None:
            return None
        feed, out, vf, visto = case
        lines = [
            "Paso directo: sin balance propio (masa, composición y "
            "entalpía pasan iguales)",
            f"Caudal:       {feed.mass_flow:,.0f} → {out.mass_flow:,.0f} t/a",
            f"T:            {feed.temperature:.1f} → {out.temperature:.1f} °C",
            f"P:            {feed.pressure_bar:.2f} → {out.pressure_bar:.2f} "
            f"bar  (ΔP despreciable: supuesto)",
            f"En la ventana: {visto}",
            f"Fuente: {_MIRILLA_FUENTE}",
        ]
        return "\n".join(lines)
    except Exception:
        return None


def sight_glass_metrics(block, fs) -> Optional[dict]:
    """Estructurado de sight_glass_text(). Misma fuente."""
    try:
        case = _sight_glass_case(block, fs)
        if case is None:
            return None
        feed, out, vf, visto = case
        metrics = [
            {"key": "m", "label": "Caudal",
             "value": f"{out.mass_flow:,.0f}", "unit": "t/a",
             "state": "auto", "sub": "entra = sale"},
            {"key": "dP", "label": "ΔP",
             "value": f"{out.pressure_bar - feed.pressure_bar:+.2f}",
             "unit": "bar", "state": "info",
             "sub": "despreciable (supuesto)"},
            {"key": "fase", "label": "Fase",
             "value": out.phase or feed.phase or "—", "state": "info",
             "sub": f"VF = {vf:.2f}" if 0.0 < vf < 1.0 else ""},
            {"key": "visto", "label": "En la ventana",
             "value": visto.split(":")[0], "state": "info", "span": 3,
             "sub": f"{visto} · {_MIRILLA_FUENTE}"},
        ]
        return {"status": [{"text": "Paso directo", "kind": "accent"}],
                "metrics": metrics, "figure": None,
                "warnings": []}
    except Exception:
        return None


# ── A3.1 trampa de vapor ─────────────────────────────────────────────
def _trap_state(block, fs):
    import steam_trap as _trap
    if not _trap.is_trap(block):
        return None, None
    return _trap, _trap.trap_state(block, fs)


def _trap_fase(d):
    if d is None:
        return "—"
    if d["phase"] == "two_phase":
        return f"mezcla, VF = {d['beta']:.3f}"
    return "líquido" if d["phase"] == "liquid" else "vapor"


def steam_trap_text(block, fs) -> Optional[str]:
    """Trampa de vapor (A3.1): condensado a la contrapresión, vapor
    retenido y, fallada abierta, pérdida de Napier.  Misma fuente que el
    solver (steam_trap.trap_state)."""
    try:
        _trap, st = _trap_state(block, fs)
        if st is None:
            return None
        tipo = _trap.TRAP_TYPES.get(st["trap_type"], st["trap_type"])
        lines = [f"Tipo:         {tipo}",
                 f"Estado:       "
                 f"{'FALLADA ABIERTA' if st['fallada'] else 'operación normal'}"]
        if st["modelo"]:
            d = st["desc"]
            lines += [
                f"P entrada:    {st['P_in']:.2f} bar a  (T_sat "
                f"{st['T_sat_in']:.1f} °C, IF97)",
                f"Entra:        {st['m_in_kgh']:,.0f} kg/h  (vapor "
                f"{st['m_vap_in_kgh']:,.1f} kg/h)",
                f"Descarga:     {st['m_desc_kgh']:,.0f} kg/h a "
                f"{st['P_back']:.2f} bar a, {d['T']:.1f} °C, {_trap_fase(d)}"
                if d is not None else "Descarga:     0 kg/h",
                f"Vapor retenido: {st['retenido_kgh']:,.1f} kg/h → «vapor»",
                f"Vapor perdido:  {st['perdida_kgh']:,.1f} kg/h → descarga",
            ]
            if st["fallada"]:
                lines.append(
                    f"Napier:       W = 51,45·C·A·P₁ = {st['napier_kgh']:,.1f} "
                    f"kg/h  (d = {st['d_mm']:g} mm, C = {st['coef']:g}: "
                    f"supuestos)")
            if st.get("demanda"):
                lines.append("Demanda:      la fuga se toma del cabezal "
                             "aguas arriba (entrada = W)")
            lines.append("Balance: masa Σin = Σout; Σ(ṁ·h) conservada "
                         "(isoentálpica, misma h del solver)")
        lines.append(f"Fuente: {_trap._FUENTE}")
        lines += [f"⚠ {a}" for a in st["avisos"]]
        return "\n".join(lines)
    except Exception:
        return None


def steam_trap_metrics(block, fs) -> Optional[dict]:
    """Estructurado de steam_trap_text(). Misma fuente."""
    try:
        _trap, st = _trap_state(block, fs)
        if st is None:
            return None
        status = [{"text": "Fallada abierta" if st["fallada"]
                   else "Operación normal",
                   "kind": "danger" if st["fallada"] else "accent"}]
        if not st["modelo"]:
            return {"status": status, "metrics": [], "figure": None,
                    "warnings": list(st["avisos"])}
        d = st["desc"]
        metrics = [
            {"key": "P", "label": "P₁ → P₂",
             "value": f"{st['P_in']:.2f} → {st['P_back']:.2f}",
             "unit": "bar a", "state": "info",
             "sub": f"T_sat₁ {st['T_sat_in']:.1f} °C (IF97)"},
            {"key": "desc", "label": "Descarga",
             "value": f"{st['m_desc_kgh']:,.0f}", "unit": "kg/h",
             "state": "auto", "sub": _trap_fase(d)},
            {"key": "ret", "label": "Vapor retenido",
             "value": f"{st['retenido_kgh']:,.1f}", "unit": "kg/h",
             "state": "auto", "sub": "→ «vapor»"},
            {"key": "loss", "label": "Vapor perdido",
             "value": f"{st['perdida_kgh']:,.1f}", "unit": "kg/h",
             "state": "danger" if st["perdida_kgh"] > 0 else "auto",
             "sub": ("tomado del cabezal" if st.get("demanda")
                     else "en el balance")},
            {"key": "napier", "label": "Napier",
             "value": (f"{st['napier_kgh']:,.1f}" if st["fallada"]
                       and st["napier_kgh"] > 0 else "—"),
             "unit": "kg/h", "state": "spec" if st["fallada"] else "auto",
             "sub": (f"d {st['d_mm']:g} mm · C {st['coef']:g} (supuestos)"
                     if st["fallada"] else "solo fallada abierta")},
            {"key": "src", "label": "Fuente",
             "value": "Napier / DOE", "state": "info", "span": 3,
             "sub": _trap._FUENTE},
        ]
        return {"status": status, "metrics": metrics, "figure": None,
                "warnings": list(st["avisos"])}
    except Exception:
        return None


# ── A3.2 tanque flash de revaporizado ────────────────────────────────
def _flash_tank_state(block, fs):
    import flash_tank as _ft
    if not _ft.is_flash_tank(block):
        return None, None
    return _ft, _ft.flash_state(block, fs)


def flash_tank_text(block, fs) -> Optional[str]:
    """Tanque flash (A3.2): vapor flash y condensado saturados a la P del
    tanque, fracción por balance de entalpía.  Misma fuente que el solver
    (flash_tank.flash_state)."""
    try:
        _ft, st = _flash_tank_state(block, fs)
        if st is None:
            return None
        lines = [f"P tanque:     {st['P_t']:.2f} bar a",
                 f"Entra:        {st['m_in_kgh']:,.0f} kg/h"]
        if st["modelo"]:
            lines += [
                f"T_sat:        {st['T_sat']:.1f} °C (IF97)",
                f"h entrada:    {st['h_m']:.1f} kJ/kg  (h_l {st['h_l']:.1f}, "
                f"h_g {st['h_g']:.1f})",
                f"Fracción de flash: x = (h − h_l)/(h_g − h_l) = "
                f"{st['x']:.4f}",
                f"Vapor flash:  {st['m_vapor_kgh']:,.0f} kg/h → «vapor»",
                f"Condensado:   {st['m_liquido_kgh']:,.0f} kg/h → «liquido»",
            ]
            if st["x_if97"] is not None:
                lines.append(
                    f"IF97 puro:    x = {st['x_if97']:.4f}  (Δ "
                    f"{(st['x'] - st['x_if97']) * 100:+.3f} puntos; líquido "
                    f"del solver por Cp, A2.3)")
            lines.append("Balance: masa Σin = Σout; Σ(ṁ·h) conservada "
                         "(adiabático, misma h del solver)")
        lines.append(f"Fuente: {_ft._FUENTE}")
        lines += [f"⚠ {a}" for a in st["avisos"]]
        return "\n".join(lines)
    except Exception:
        return None


def flash_tank_metrics(block, fs) -> Optional[dict]:
    """Estructurado de flash_tank_text(). Misma fuente."""
    try:
        _ft, st = _flash_tank_state(block, fs)
        if st is None:
            return None
        if not st["modelo"]:
            return {"status": [{"text": "Sin modelo", "kind": "warn"}],
                    "metrics": [], "figure": None,
                    "warnings": list(st["avisos"])}
        hay = st["phase"] == "two_phase"
        status = [{"text": "Revaporiza" if hay else "Sin flash",
                   "kind": "accent" if hay else "warn"}]
        metrics = [
            {"key": "P", "label": "P tanque",
             "value": f"{st['P_t']:.2f}", "unit": "bar a", "state": "spec",
             "sub": f"T_sat {st['T_sat']:.1f} °C (IF97)"},
            {"key": "x", "label": "Fracción flash",
             "value": f"{st['x'] * 100:.2f}", "unit": "%", "state": "auto",
             "sub": "balance de entalpía"},
            {"key": "if97", "label": "IF97 puro",
             "value": (f"{st['x_if97'] * 100:.2f}"
                       if st["x_if97"] is not None else "—"),
             "unit": "%", "state": "info",
             "sub": "(h₁ − h_f)/h_fg de tablas"},
            {"key": "vap", "label": "Vapor flash",
             "value": f"{st['m_vapor_kgh']:,.0f}", "unit": "kg/h",
             "state": "auto", "sub": "→ «vapor»"},
            {"key": "liq", "label": "Condensado",
             "value": f"{st['m_liquido_kgh']:,.0f}", "unit": "kg/h",
             "state": "auto", "sub": "→ «liquido»"},
            {"key": "src", "label": "Fuente",
             "value": "Balance + IF97", "state": "info", "span": 3,
             "sub": _ft._FUENTE},
        ]
        return {"status": status, "metrics": metrics, "figure": None,
                "warnings": list(st["avisos"])}
    except Exception:
        return None


# ── A3.5 purga de caldera y su recuperación ─────────────────────────
def _boiler_blowdown_state(block, fs):
    import boiler_blowdown as _bd
    if not _bd.is_boiler(block):
        return None, None, None
    st = _bd.blowdown_state(block, fs)
    rc = _bd.recovery_chain(block, fs, st) if st is not None else None
    return _bd, st, rc


def _feed_by_demand(block, fs) -> bool:
    """A4: alimentación de la caldera por demanda de vapor (deaerator)."""
    try:
        import deaerator as _da
        return _da.feed_by_demand(block, fs)
    except Exception:
        return False


def boiler_blowdown_text(block, fs) -> Optional[str]:
    """Purga de caldera (A3.5): reparto vapor/purga por la fracción
    declarada o por TDS, y lo que recuperan el flash y el intercambiador
    aguas abajo.  Misma fuente que el solver (boiler_blowdown)."""
    try:
        _bd, st, rc = _boiler_blowdown_state(block, fs)
        if st is None:
            return None
        lines = []
        if st["f"] is not None:
            if st["origen"] == "tds":
                lines.append(
                    f"Fracción:     f = TDS_F/TDS_B = {st['tds_feed']:g}/"
                    f"{st['tds_max']:g} = {st['f'] * 100:.2f} % de la "
                    f"alimentación")
            else:
                lines.append(f"Fracción:     {st['f'] * 100:.2f} % de la "
                             f"alimentación (declarada)")
        if st["modelo"]:
            lines += [
                f"Alimentación: {st['m_F_kgh']:,.0f} kg/h"
                + ("  (por demanda de vapor aguas abajo)"
                   if _feed_by_demand(block, fs) else ""),
                f"Vapor:        {st['m_vapor_kgh']:,.0f} kg/h",
                f"Purga:        {st['m_purga_kgh']:,.0f} kg/h saturada a "
                f"{st['P_domo']:.2f} bar a, {st['T_sat']:.1f} °C (IF97)",
                f"h purga:      {st['h_purga']:.1f} kJ/kg sobre 25 °C"
                + (f"  (IF97 puro {st['h_purga_if97']:.1f})"
                   if st["h_purga_if97"] is not None else ""),
            ]
            if st["origen"] == "tds" and st["m_vapor"] > 0:
                F, B = st["tds_feed"], st["tds_max"]
                lines.append(f"Spirax:       ṁ_purga = F·ṁ_vapor/(B − F) = "
                             f"{F * st['m_vapor_kgh'] / (B - F):,.0f} kg/h")
        if rc is not None:
            lines.append(f"Recuperación (sobre {rc['T_ref']:.1f} °C, agua "
                         f"de reposición):")
            lines.append(f"  Energía de la purga  {rc['E_purga']:,.1f} kW")
            for p in rc["pasos"]:
                if p["tipo"] == "flash":
                    lines.append(f"  Vapor flash {p['bloque']}  "
                                 f"{p['kW']:,.1f} kW ({p['m_kgh']:,.0f} kg/h "
                                 f"→ {p['stream']})")
                else:
                    lines.append(f"  Intercambiador {p['bloque']}  "
                                 f"{p['kW']:,.1f} kW → {p['stream']}")
            lines.append(f"  Drenaje              {rc['E_drenaje']:,.1f} kW")
            lines.append(f"  Recuperado           {rc['recuperado'] * 100:.1f} %"
                         f"  (cierre {rc['cierre']:.1e})")
        lines.append(f"Fuente: {_bd._FUENTE}")
        lines += [f"⚠ {a}" for a in st["avisos"]
                  + (rc["avisos"] if rc is not None else [])]
        return "\n".join(lines)
    except Exception:
        return None


def boiler_blowdown_metrics(block, fs) -> Optional[dict]:
    """Estructurado de boiler_blowdown_text(). Misma fuente."""
    try:
        _bd, st, rc = _boiler_blowdown_state(block, fs)
        if st is None:
            return None
        if not st["modelo"]:
            return {"status": [{"text": "Sin modelo", "kind": "warn"}],
                    "metrics": [], "figure": None,
                    "warnings": list(st["avisos"])}
        origen = ("TDS F/B" if st["origen"] == "tds" else "declarada")
        status = [{"text": "Recupera" if rc is not None else "Purga al "
                   "drenaje", "kind": "accent" if rc is not None
                   else "warn"}]
        metrics = [
            {"key": "f", "label": "Fracción purga",
             "value": f"{st['f'] * 100:.2f}", "unit": "%", "state": "spec",
             "sub": f"de la alimentación · {origen}"},
            {"key": "bd", "label": "Purga",
             "value": f"{st['m_purga_kgh']:,.0f}", "unit": "kg/h",
             "state": "auto",
             "sub": f"saturada {st['T_sat']:.1f} °C a {st['P_domo']:.2f} "
                    f"bar a"},
            {"key": "vap", "label": "Vapor",
             "value": f"{st['m_vapor_kgh']:,.0f}", "unit": "kg/h",
             "state": "auto",
             "sub": ("pedido aguas abajo" if _feed_by_demand(block, fs)
                     else "→ «vapor_out»")},
        ]
        if rc is not None:
            metrics += [
                {"key": "E", "label": "Energía purga",
                 "value": f"{rc['E_purga']:,.1f}", "unit": "kW",
                 "state": "info", "sub": f"sobre {rc['T_ref']:.1f} °C"},
                {"key": "fl", "label": "Vapor flash",
                 "value": f"{rc['E_flash']:,.1f}", "unit": "kW",
                 "state": "auto", "sub": "al desaireador"},
                {"key": "hx", "label": "Intercambiador",
                 "value": f"{rc['Q_hx']:,.1f}", "unit": "kW",
                 "state": "auto", "sub": "al agua de reposición"},
                {"key": "rec", "label": "Recuperado",
                 "value": f"{rc['recuperado'] * 100:.1f}", "unit": "%",
                 "state": "ok",
                 "sub": f"drenaje {rc['E_drenaje']:,.1f} kW"},
            ]
        metrics.append({"key": "src", "label": "Fuente",
                        "value": "Balance + IF97", "state": "info",
                        "span": 3, "sub": _bd._FUENTE})
        return {"status": status, "metrics": metrics, "figure": None,
                "warnings": list(st["avisos"])
                + (list(rc["avisos"]) if rc is not None else [])}
    except Exception:
        return None


# ── A3.6 economizador de gases de chimenea ──────────────────────────
def _economizer_state(block, fs):
    import economizer as _eco
    if not _eco.is_economizer(block):
        return None, None
    return _eco, _eco.econ_state(block, fs)


def economizer_text(block, fs) -> Optional[str]:
    """Economizador (A3.6): gas → agua de alimentación, avisos de rocío
    ácido y de ebullición.  Misma fuente que el solver (economizer)."""
    try:
        _eco, st = _economizer_state(block, fs)
        if st is None:
            return None
        lines = []
        if "Q_kW" in st:
            origen = {"declarada": "dato del bloque",
                      "corriente": "T fijada en la corriente"}.get(
                          st["spec"], "resuelta por el intercambiador")
            fase = (f"mezcla, título {st['beta_agua']:.3f}"
                    if st["fase_agua"] == "two_phase" else st["fase_agua"])
            lines += [
                f"Gas:          {st['T_gas_in']:.1f} → {st['T_gas_out']:.1f} °C "
                f"({origen}), {st['m_gas_kgh']:,.0f} kg/h",
                f"Agua:         {st['T_agua_in']:.1f} → {st['T_agua_out']:.1f} °C "
                f"({fase}), {st['m_agua_kgh']:,.0f} kg/h a "
                f"{st['P_agua']:.2f} bar a",
                f"Calor:        Q = H_gas,in − H_gas,out = {st['Q_kW']:,.1f} kW",
                f"h agua:       {st['h_agua_in']:.1f} → {st['h_agua_out']:.1f} "
                f"kJ/kg  (h_l a T_sat {st['T_sat']:.1f} °C: {st['h_l']:.1f})",
                f"Aproximación: T_sat − T_agua,out = {st['approach']:.1f} K",
                ("Rocío agua:   " if st["dew_info"]["origen"] == "agua"
                 else "Rocío ácido:  ")
                + f"{st['dew']:.1f} °C — "
                f"{st['dew_info']['detalle']}",
                "Balance: Σ(ṁ·h) conservada (sin pérdidas, misma h del "
                "solver)",
            ]
        lines.append(f"Fuente: {_eco._FUENTE}")
        lines += [f"⚠ {a}" for a in st["avisos"]]
        return "\n".join(lines)
    except Exception:
        return None


def _dew_sub(st) -> str:
    """Rótulo corto del límite de rocío y su origen."""
    o = st["dew_info"]["origen"]
    nombre = {"agua": "rocío del agua", "acido": "rocío H₂SO₄",
              "declarado": "rocío declarado"}.get(o, "rocío supuesto")
    return f"{nombre} {st['dew']:.0f} °C (límite)"


def economizer_metrics(block, fs) -> Optional[dict]:
    """Estructurado de economizer_text(). Misma fuente."""
    try:
        _eco, st = _economizer_state(block, fs)
        if st is None:
            return None
        if "Q_kW" not in st:
            return {"status": [{"text": "Sin modelo", "kind": "warn"}],
                    "metrics": [], "figure": None,
                    "warnings": list(st["avisos"])}
        hierve = st["fase_agua"] != "liquid"
        acido = st["T_gas_out"] < st["dew"]
        status = [{"text": "Vaporizante" if hierve else "Sin ebullición",
                   "kind": "warn" if hierve else "accent"}]
        if acido:
            status.append({"text": ("Bajo rocío del agua"
                                    if st["dew_info"]["origen"] == "agua"
                                    else "Bajo rocío ácido"),
                           "kind": "warn"})
        if st["dew_info"]["supuesto"]:
            status.append({"text": "Rocío supuesto", "kind": "warn"})
        metrics = [
            {"key": "Q", "label": "Calor recuperado",
             "value": f"{st['Q_kW']:,.1f}", "unit": "kW", "state": "auto",
             "sub": "H_gas,in − H_gas,out"},
            {"key": "gas", "label": "Gas",
             "value": f"{st['T_gas_in']:.0f} → {st['T_gas_out']:.0f}",
             "unit": "°C", "state": "alert" if acido else "spec",
             "sub": _dew_sub(st)},
            {"key": "agua", "label": "Agua",
             "value": f"{st['T_agua_in']:.0f} → {st['T_agua_out']:.1f}",
             "unit": "°C", "state": "alert" if hierve else "auto",
             "sub": (f"título {st['beta_agua']:.3f}" if hierve
                     else f"a {st['P_agua']:.2f} bar a")},
            {"key": "app", "label": "Aproximación",
             "value": f"{st['approach']:.1f}", "unit": "K",
             "state": "alert" if hierve else "info",
             "sub": f"a T_sat {st['T_sat']:.1f} °C (IF97)"},
            {"key": "src", "label": "Fuente",
             "value": "Balance + IF97", "state": "info", "span": 3,
             "sub": _eco._FUENTE},
        ]
        return {"status": status, "metrics": metrics, "figure": None,
                "warnings": list(st["avisos"])}
    except Exception:
        return None


def valve_text(block, fs) -> Optional[str]:
    """Válvula: letdown isoentálpico P_in → P_out; alerta si flashea."""
    try:
        eq = (block.eq_type or "").lower()
        if "valve" not in eq:
            return None
        import safety_valve as _sv
        if _sv.is_active_psv(block):
            return None          # la PSV activa tiene su propia evidencia
        import steam_station as _ss
        if _ss.is_active_prv(block):
            return None          # la PRV activa tiene su propia evidencia (A3.4)
        ins, outs = _io_streams(block, fs)
        feed = next((s for s in ins if s.mass_flow > 0), None)
        out = next((s for s in outs if s.mass_flow > 0), None)
        if feed is None or out is None:
            return None
        P_in = float(feed.pressure_bar or 0.0)
        P_out = float(out.pressure_bar or 0.0)
        if P_in <= 0 or P_out <= 0:
            return None
        vf = float(getattr(out, "vapor_fraction", 0.0) or 0.0)
        lines = [
            "Expansión isoentálpica (sin trabajo, sin calor)",
            f"P:            {P_in:.2f} → {P_out:.2f} bar  "
            f"(ΔP = {P_out - P_in:+.2f})",
            f"T:            {feed.temperature:.1f} → {out.temperature:.1f} °C",
            f"Fase salida:  {out.phase}  (VF={vf:.2f})",
        ]
        cv = _valve_cv_liquid(feed, P_in, P_out)
        if cv is not None:
            lines.append(f"C_v (líq.)    {cv:.1f} gpm/√psi   "
                         f"— Crane TP-410: C_v = Q[gpm]·√(SG/ΔP[psi])")
        if vf > 0.0:
            lines.append("⚠ La expansión genera flasheo (VF > 0): "
                         "considerar un tanque flash aguas abajo")
        return "\n".join(lines)
    except Exception:
        return None


def _valve_cv_liquid(feed, P_in_bar: float, P_out_bar: float):
    """Coeficiente de caudal C_v de Crane (TP-410, ec. 3-16) para
    servicio LÍQUIDO:  C_v = Q[gpm]·√(SG/ΔP[psi]).

    Es la identidad de selección de válvulas de control del libro —
    por definición, 1 gpm de agua (SG=1) con 1 psi de caída ⇒ C_v = 1.
    None si la válvula no cae presión, el servicio no es líquido o la
    densidad no es computable (composición sin datos)."""
    try:
        dp_psi = (P_in_bar - P_out_bar) * 14.5038
        if dp_psi <= 1e-6:
            return None
        if (feed.phase or "liquid").lower() != "liquid":
            return None
        import pressure_drop as _pd
        comp = feed.composition or (
            {feed.main_component: 1.0} if feed.main_component else {})
        rho = _pd._density_kg_m3(comp, feed.temperature + 273.15, "liquid")
        if rho is None or rho <= 0 or feed.mass_flow <= 0:
            return None
        from flowsheet_model import SEC_PER_YEAR, TM_TO_KG
        m_kg_s = feed.mass_flow * TM_TO_KG / SEC_PER_YEAR
        Q_gpm = (m_kg_s / rho) * 3600.0 * 4.40287
        SG = rho / 999.0                      # agua a 15.6 °C (Crane)
        return Q_gpm * (SG / dp_psi) ** 0.5
    except Exception:
        return None


def mixer_text(block, fs) -> Optional[str]:
    """Mixer: entradas con masa/T, salida mezclada, cierre de masa."""
    try:
        eq = (block.eq_type or "").lower()
        if "mixer" not in eq:
            return None
        ins, outs = _io_streams(block, fs)
        ins = [s for s in ins if s.mass_flow > 0]
        out = next((s for s in outs if s.mass_flow > 0), None)
        if len(ins) < 2 or out is None:
            return None
        lines = []
        for s in ins:
            lines.append(f"⊕ {s.name:14s} {s.mass_flow:>10,.0f} tm/a  "
                         f"{s.temperature:>6.1f} °C")
        lines.append(f"= {out.name:14s} {out.mass_flow:>10,.0f} tm/a  "
                     f"{out.temperature:>6.1f} °C (mezcla)")
        sum_in = sum(s.mass_flow for s in ins)
        err = abs(sum_in - out.mass_flow)
        rel = err / sum_in if sum_in > 0 else 0.0
        if rel > 1e-3:
            lines.append(f"⚠ Balance: Σin − out = {sum_in - out.mass_flow:+,.0f} tm/a")
        else:
            lines.append("Balance:      Σin = out ✓")
        return "\n".join(lines)
    except Exception:
        return None


# ─────────────────────────────────────────────────────────────────────
#  EVIDENCIA DE COLUMNAS BINARIAS — McCabe + Profile (texto)
# ─────────────────────────────────────────────────────────────────────

def mccabe_text(block, fs) -> Optional[str]:
    """Caption McCabe + sizing + relleno + azeo."""
    try:
        if not getattr(block, "column_active", False):
            return None
        import mccabe_thiele as _mt
        d = _mt.design_from_block(block, fs)
        if d is None:
            return None
        if not d.get("feasible", True):
            return "⚠ " + (d.get("message") or "Specs no escalonables.")
        rmin = d["R_min"]
        cap = (
            f"McCabe-Thiele {d['LK']}/{d['HK']} — recomendado del modelo:\n"
            f"N = {d['N_stages']} etapas teóricas (feed en {d['feed_stage']}), "
            f"R = {d['R']:.2f}"
            + (f"  (R_min {rmin:.2f})" if rmin else "")
            + f"\nz_F={d['z_F']:.2f} → x_D={d['x_D']:.2f} / x_B={d['x_B']:.2f}")
        sz = d.get("sizing") or {}
        if sz.get("N_real"):
            cap += (f"\nEtapas reales ≈ {sz['N_real']} "
                    f"(E_o={sz['E_o']:.2f} O'Connell, α={sz['alpha_avg']:.2f})")
        if sz.get("diameter_m"):
            cap += (f"\nØ columna ≈ {sz['diameter_m']:.2f} m "
                    f"(Souders-Brown, 70 % inundación)")
        pk = d.get("packing") or {}
        if pk.get("Z_packed_m"):
            cap += (f"\nAlternativa relleno (Pall): NTU ≈ {pk['NTU']:.1f}, "
                    f"altura ≈ {pk['Z_packed_m']:.1f} m "
                    f"(N·HETP, HETP={pk['HETP_m']:.2f} m)")
        return cap
    except Exception:
        return None


def profile_text(block, fs) -> Optional[str]:
    """Caption del perfil tray-by-tray."""
    try:
        if not getattr(block, "column_active", False):
            return None
        import tray_profile as _tp
        p = _tp.build_stage_profile(block, fs)
        if p is None:
            return None
        stages = p["stages"]
        if not stages:
            return "⚠ " + (p.get("message") or "perfil truncado")
        top = stages[0]
        bot = stages[-1]
        n_feed = int(p.get("n_feed") or 0)
        fs_stage = stages[n_feed - 1] if 1 <= n_feed <= len(stages) else None
        out = (f"Perfil — {p['badge']}:\n"
               f"N = {p['n_stages']}, feed = {p['n_feed']}, "
               f"{p['LK']}/{p['HK']}\n"
               f"tope (etapa 1): x_{p['LK']}={top['x_LK']:.3f}, "
               f"T={top['T_C']:.1f}°C\n"
               f"fondo (etapa {p['n_stages']}): x_{p['LK']}={bot['x_LK']:.3f}, "
               f"T={bot['T_C']:.1f}°C")
        if fs_stage:
            out += (f"\nfeed (etapa {p['n_feed']}): "
                    f"x_{p['LK']}={fs_stage['x_LK']:.3f}, "
                    f"T={fs_stage['T_C']:.1f}°C")
        if p["source"] == "mccabe":
            out += ("\nT por etapa = bubble point del binario (CMO).  "
                    "Multicomp riguroso requiere column_method='wanghenke'.")
        return out
    except Exception:
        return None


# ─────────────────────────────────────────────────────────────────────
#  BOMBAS Y COMPRESORES (reusa equipment_design + tracing hidráulico)
# ─────────────────────────────────────────────────────────────────────

def pump_text(block, fs) -> Optional[str]:
    try:
        eq = (block.eq_type or "").lower()
        if not ("pump" in eq or "bomba" in eq):
            return None
        import equipment_design as _ed
        ps = _ed.design_pump_for_block(block, fs)
        if ps is None:
            return None
        lines = [
            f"Q           {ps['Q_m3_h']:.2f} m³/h",
            f"Head        {ps['head_m']:.1f} m",
            f"W_hyd       {ps['W_hyd_kW']:.2f} kW",
            f"W_shaft     {ps['W_shaft_kW']:.2f} kW  (η_h={block.efficiency:.2f})",
            f"W_elec      {ps['W_elec_kW']:.2f} kW  (η_motor=0.95)",
            f"NPSHa       {ps['NPSHa_m']:.2f} m",
            f"NPSHr est.  {ps['NPSHr_m_est']:.2f} m",
        ]
        margin = ps.get("cavitation_margin_m")
        if margin is not None:
            if margin < 1.0:
                lines.append(f"⚠ Margen cavitación: {margin:.2f} m (<1 m, riesgo)")
            else:
                lines.append(f"Margen cav. {margin:.2f} m  ✓")
        # Velocidad específica + geometría del rodete (Frente E, libros):
        # N_s = N·√Q[gpm]/H[ft]^0.75 — Perry 8ª fig. 10-32 / Karassik §2.
        ns = ps.get("Ns_us")
        if ns is not None:
            lines.append(f"N_s (US)    {ns:.0f}  @ {ps.get('N_rpm', 3550):.0f} rpm"
                         f"  →  rodete {ps.get('impeller_type', '?')}")
            lines.append("            (Perry 8ª fig. 10-32: <4000 radial · "
                         "4000-9000 mixto · >9000 axial)")
        return "\n".join(lines)
    except Exception:
        return None


def pump_figure(block, fs):
    """TF §11 — curva característica H-Q de bomba centrífuga.

    DECISIÓN DE HONESTIDAD: el repo no tiene curvas de fabricante, así que
    se dibuja la curva ADIMENSIONAL TÍPICA de una centrífuga radial
    (H/H_BEP = 1.25 − 0.25·(Q/Q_BEP)², shutoff ≈125% del head de BEP;
    η(q) = η_BEP·(2q − q²), parábola con pico en el BEP — Karassik,
    Pump Handbook) ANCLADA al punto de operación que calcula
    equipment_design.design_pump_for_block, asumiendo operación EN el BEP.
    El rótulo lo dice explícitamente: es una curva típica, no del
    fabricante — sirve para enseñar la forma de la curva y el concepto de
    BEP, no para rating.

    Devuelve (Figure, dict) o (None, {"reason": str}).
    """
    try:
        import matplotlib
        matplotlib.use("Agg")
        from matplotlib.figure import Figure
    except Exception:
        return _no_fig(_MPL_REASON)
    try:
        eq = (block.eq_type or "").lower()
        if not ("pump" in eq or "bomba" in eq):
            return _no_fig("el bloque no es una bomba")
        import equipment_design as _ed
        ps = _ed.design_pump_for_block(block, fs)
        if ps is None:
            return _no_fig("el dimensionado de la bomba no es computable "
                           "— conectá succión/descarga y ejecutá el solver")
        Q_op = float(ps.get("Q_m3_h") or 0.0)
        H_op = float(ps.get("head_m") or 0.0)
        if Q_op <= 0 or H_op <= 0:
            return _no_fig("la bomba no tiene caudal/head resueltos — "
                           "ejecutá el solver primero")
        eta_bep = float(getattr(block, "efficiency", 0.75) or 0.75)

        # Curva típica adimensional anclada en el punto de operación (BEP)
        import numpy as _np
        q = _np.linspace(0.0, 1.5, 121)          # Q/Q_BEP
        H = H_op * (1.25 - 0.25 * q ** 2)        # H/H_BEP típica radial
        eta = _np.clip(eta_bep * (2 * q - q ** 2), 0.0, 1.0)

        fig = Figure(figsize=(4.6, 3.2), dpi=100)
        ax = fig.add_subplot(111)
        _style_fig(fig, ax)
        ax.plot(q * Q_op, H, lw=2.0, color=_tok("spec"), label="H–Q típica")
        ax.plot(Q_op, H_op, "o", ms=8, color=_tok("amber"), zorder=5,
                label="punto de operación (≈BEP)")
        ax2 = ax.twinx()
        ax2.plot(q * Q_op, eta * 100, lw=1.4, ls="--", color=_tok("green"),
                 label="η típica")
        ax2.set_ylabel("η [%]", fontsize=8, color=_tok("green"))
        ax2.tick_params(colors=_tok("ink_soft"))
        ax2.set_ylim(0, 100)
        ax.set_xlabel("Q [m³/h]", fontsize=8)
        ax.set_ylabel("Head [m]", fontsize=8)
        ax.set_title(f"{block.name}: curva característica", fontsize=9)
        ax.grid(alpha=0.25)
        ax.annotate(f"Q={Q_op:.1f} m³/h\nH={H_op:.1f} m\nη_BEP≈{eta_bep:.2f}",
                    xy=(Q_op, H_op), xytext=(8, -10),
                    textcoords="offset points", fontsize=7.5,
                    color=_tok("ink"))
        fig.text(0.5, 0.005,
                 "curva TÍPICA de centrífuga radial (no de fabricante), "
                 "anclada al punto de operación calculado",
                 ha="center", fontsize=6.6, style="italic",
                 color=_tok("ink_soft"))
        h1, l1 = ax.get_legend_handles_labels()
        h2, l2 = ax2.get_legend_handles_labels()
        _legend(ax, h1 + h2, l1 + l2, fontsize=7, loc="lower left")
        fig.tight_layout(rect=(0, 0.03, 1, 1))
        return fig, {"Q_m3_h": Q_op, "head_m": H_op, "eta_bep": eta_bep,
                     "typical_curve": True}
    except Exception as e:
        return _no_fig(f"{type(e).__name__}: {e}")


def _expander_case(block, fs) -> Optional[dict]:
    """Datos de un expansor/turbina desde el estado RESUELTO.

    Convención del proyecto: no hay tipo 'Turbine' — un compresor con
    P_out < P_in es turbina/expansor (genera W, duty < 0). La física
    vive en el solver; acá solo se lee para la evidencia — antes el
    inspector mostraba NADA para estos bloques (design_compressor
    devuelve None con ΔP negativo)."""
    ins = [s for s in fs.streams.values() if s.dst == block.id]
    outs = [s for s in fs.streams.values() if s.src == block.id]
    if len(ins) != 1 or len(outs) != 1:
        return None
    feed, out = ins[0], outs[0]
    P_in = float(feed.pressure_bar or 0.0)
    P_out = float(out.pressure_bar or 0.0)
    if feed.mass_flow <= 0 or P_out <= 0 or P_in <= P_out:
        return None
    duty = float(getattr(block, "duty", 0.0) or 0.0)
    return {
        "ratio_exp": P_in / P_out,
        "T_in_C": float(feed.temperature),
        "T_out_C": float(out.temperature),
        "W_gen_kW": (-duty) if duty < 0 else 0.0,
        "eta": float(getattr(block, "efficiency", 0.0) or 0.85),
    }


def compressor_text(block, fs) -> Optional[str]:
    try:
        eq = (block.eq_type or "").lower()
        if not ("compressor" in eq or "fan" in eq or "turbin" in eq):
            return None
        import equipment_design as _ed
        cs = _ed.design_compressor_for_block(block, fs)
        if cs is None:
            ex = _expander_case(block, fs)
            if ex is None:
                return None
            lines = [
                "Turbina / expansor (P_out < P_in → genera trabajo)",
                f"Ratio P_in/P_out: {ex['ratio_exp']:.2f}",
                f"T entrada:        {ex['T_in_C']:.1f} °C",
                f"T descarga:       {ex['T_out_C']:.1f} °C",
            ]
            if ex["W_gen_kW"] > 0:
                lines.append(f"W generada:       {ex['W_gen_kW']:,.1f} kW  "
                             f"(η={ex['eta']:.2f})")
            return "\n".join(lines)
        lines = [
            f"Ratio P_out/P_in: {cs['ratio']:.2f}",
            f"Etapas rec.:      {cs['n_stages_rec']}",
            f"Q_in (succión):   {cs['Q_in_m3_h']:.1f} m³/h",
            f"Head específico:  {cs['head_kJ_kg']:.1f} kJ/kg",
            f"T descarga:       {cs['T_out_C']:.1f} °C",
            f"W_isen:           {cs['W_isen_kW']:.1f} kW",
            f"W_actual:         {cs['W_act_kW']:.1f} kW  (η={cs['eta_total']:.2f})",
        ]
        if cs['n_stages_rec'] > 1:
            # Q_intercool: mismo dato que el panel de métricas (compressor_metrics
            # key 'qic') — sin esta línea texto y métricas divergían.
            lines.append(f"Q intercool:      "
                         f"{cs.get('Q_intercool_kW', 0.0):,.1f} kW "
                         f"(entre {cs['n_stages_rec']} etapas)")
            lines.append(f"⚠ Ratio {cs['ratio']:.1f} > 4: recomendar "
                         f"{cs['n_stages_rec']} etapas + intercoolers")
        if cs['T_out_C'] > 200:
            lines.append(f"⚠ T descarga {cs['T_out_C']:.0f}°C > 200°C: "
                         f"necesita enfriamiento intermedio")
        return "\n".join(lines)
    except Exception:
        return None


def hydraulic_breakdown_text(block, fs) -> Optional[str]:
    """Desglose itemizado de la ΔP que la bomba/compresor está entregando."""
    try:
        eq = (block.eq_type or "").lower()
        if not ("pump" in eq or "compressor" in eq or "fan" in eq
                or "bomba" in eq):
            return None
        import flowsheet_solver as _fsv
        bd = _fsv._trace_downstream_itemized(fs, block.id)
        if bd is None or not bd.get("items"):
            return None
        total = bd["total_dp_bar"]
        lines = [
            f"Origen:  {bd['origin_stream_name']} @ "
            f"{bd['origin_P_bar']:.3f} bar 🔒",
            f"Destino: {bd['target_stream_name']} @ "
            f"{bd['target_P_bar']:.3f} bar 🔒",
            f"ΔP total: {total:.3f} bar",
            "",
            "Aporte por elemento:",
        ]
        for it in sorted(bd["items"], key=lambda x: -x["dp_bar"]):
            pct = (100 * it["dp_bar"] / total) if total > 0 else 0
            bar_len = (max(1, int(28 * it["dp_bar"] / total))
                       if (total > 0 and it["dp_bar"] > 0) else 0)
            bar = "█" * bar_len + "·" * (28 - bar_len)
            lines.append(f"  {bar} {it['dp_bar']:6.3f} bar "
                         f"({pct:5.1f}%) {it['detail'][:36]}")
        lines.append(f"  Suma: {total:.3f} bar  ✓ cierra")
        return "\n".join(lines)
    except Exception:
        return None


# ─────────────────────────────────────────────────────────────────────
#  BALANCE DE MASA — IN/OUT por corriente con error de cierre
# ─────────────────────────────────────────────────────────────────────

def _stream_label(s) -> str:
    name = (getattr(s, "name", "") or "")[:14]
    comp = getattr(s, "composition", None) or {}
    if comp:
        main = max(comp, key=comp.get)
        return f"{name:14s} {main[:10]:10s}"
    phase = (getattr(s, "phase", "") or "")[:10]
    return f"{name:14s} {phase:10s}"


def _is_proc(s) -> bool:
    """Process stream: excluye auxiliares automáticas (utility/ambient)."""
    return (not getattr(s, "auto_aux", False)
            and (getattr(s, "role", "") or "") not in ("utility", "ambient"))


def _balance_sides(block, fs):
    """(entradas, salidas, servicio_in, servicio_out) del lado de proceso.

    Lo normal: proceso = todo lo que no es utility/ambient.  Excepción
    (A8): en un evaporador calentado por vapor (``steam_in``/``cond_out``)
    el lado de calefacción se reconoce por puerto, no por role: en un
    múltiple efecto los vahos de un efecto salen con role ``utility``
    porque son el vapor de la calandria siguiente, pero para este bloque
    son proceso.  Los servicios declarados (role utility, no auto_aux)
    vuelven aparte: su calor entra al balance de energía como Q de
    servicio (el duty del bloque queda en 0 cuando el servicio se
    dimensiona por entalpía)."""
    try:
        import evaporator_steam as _evs
        heated = _evs.is_steam_heated(block, fs)
    except Exception:
        heated = False
    ins_all = [s for s in fs.streams.values()
               if s.dst == block.id and s.mass_flow > 0]
    outs_all = [s for s in fs.streams.values()
                if s.src == block.id and s.mass_flow > 0]
    if heated:
        hp = set(_evs.HEATING_PORTS)
        ins = [s for s in ins_all if (s.dst_port or "") not in hp]
        outs = [s for s in outs_all if (s.src_port or "") not in hp]
        u_in = [s for s in ins_all if (s.dst_port or "") in hp]
        u_out = [s for s in outs_all if (s.src_port or "") in hp]
        return ins, outs, u_in, u_out

    def _declared(s):
        return (not getattr(s, "auto_aux", False)
                and (getattr(s, "role", "") or "") == "utility")
    return ([s for s in ins_all if _is_proc(s)],
            [s for s in outs_all if _is_proc(s)],
            [s for s in ins_all if _declared(s)],
            [s for s in outs_all if _declared(s)])


def _service_heat_kW(u_in, u_out):
    """Calor que cede un servicio declarado al proceso (kW), o 0."""
    if not u_in and not u_out:
        return 0.0
    import flowsheet_solver as _fsv
    hs_in = [_fsv._stream_enthalpy_kW(s) for s in u_in]
    hs_out = [_fsv._stream_enthalpy_kW(s) for s in u_out]
    if any(h is None for h in hs_in + hs_out):
        return 0.0
    return sum(hs_in) - sum(hs_out)


def mass_balance_text(block, fs) -> Optional[str]:
    """Tabla IN/OUT del bloque con flujo, comp. principal, fase y T.
    Evidencia clara de que el solver cerró el balance global de masa.

    Sólo cuenta corrientes de PROCESO (excluye CW/steam/aire auto_aux,
    que están en su propia tarjeta y no entran al balance del lado
    proceso — su energía ya va en el duty)."""
    try:
        if fs is None:
            return None
        ins, outs, u_in, u_out = _balance_sides(block, fs)
        aux_n = sum(1 for s in fs.streams.values()
                    if (s.src == block.id or s.dst == block.id)
                    and not _is_proc(s) and s.mass_flow > 0)
        if not ins and not outs:
            return None
        lines = ["IN  (tm/año)"]
        m_in = 0.0
        for s in ins:
            lines.append(f"  {_stream_label(s)}  {s.mass_flow:10.1f}  "
                         f"T={s.temperature:5.1f}°C")
            m_in += s.mass_flow
        lines.append(f"  Σ IN  = {m_in:10.1f} tm/año")
        lines.append("")
        lines.append("OUT (tm/año)")
        m_out = 0.0
        for s in outs:
            lines.append(f"  {_stream_label(s)}  {s.mass_flow:10.1f}  "
                         f"T={s.temperature:5.1f}°C")
            m_out += s.mass_flow
        lines.append(f"  Σ OUT = {m_out:10.1f} tm/año")
        if m_in > 0:
            err = (m_out - m_in) / m_in * 100.0
            tag = "✓ cierra" if abs(err) < 0.5 else f"⚠ err {err:+.2f}%"
            lines.append(f"  ΔM    = {m_out - m_in:+10.1f}     ({tag})")
        if aux_n:
            lines.append("")
            lines.append(f"(+ {aux_n} auxiliar(es) utility/ambient — ver "
                         f"'HX — Utility / lazo cerrado')")
        return "\n".join(lines)
    except Exception:
        return None


# ─────────────────────────────────────────────────────────────────────
#  BALANCE DE ENERGÍA — H_in, H_out, Q, W, error de cierre
# ─────────────────────────────────────────────────────────────────────

def energy_balance_text(block, fs) -> Optional[str]:
    """Σ H_in vs Σ H_out + Q (duty) + W (eléctrica de bombas/compresores).
    Cierra el primer principio para el bloque (evidencia del solver)."""
    try:
        if fs is None:
            return None
        import flowsheet_solver as _fsv
        ins, outs, u_in, u_out = _balance_sides(block, fs)
        if not ins and not outs:
            return None
        H_in  = 0.0; H_in_n  = 0
        H_out = 0.0; H_out_n = 0
        for s in ins:
            h = _fsv._stream_enthalpy_kW(s)
            if h is not None:
                H_in += h; H_in_n += 1
        for s in outs:
            h = _fsv._stream_enthalpy_kW(s)
            if h is not None:
                H_out += h; H_out_n += 1
        # nada calculable → no mostramos
        if H_in_n == 0 and H_out_n == 0:
            return None
        Q = float(getattr(block, "duty", 0.0) or 0.0)         # +cal / -enf
        W = 0.0
        eq = (block.eq_type or "").lower()
        if "pump" in eq or "compressor" in eq or "fan" in eq or "bomba" in eq:
            try:
                import equipment_design as _ed
                if "pump" in eq or "bomba" in eq:
                    ps = _ed.design_pump_for_block(block, fs)
                    W = float(ps["W_shaft_kW"]) if ps else 0.0
                else:
                    cs = _ed.design_compressor_for_block(block, fs)
                    W = float(cs["W_act_kW"]) if cs else 0.0
            except Exception:
                pass
        # Servicio declarado (vapor por entalpía, A2.6/A4): su calor.
        Qs = _service_heat_kW(u_in, u_out)
        # convención: Q y W se aportan al fluido → H_out - H_in = Q + W
        rhs = Q + W + Qs
        lhs = H_out - H_in
        err = lhs - rhs
        scale = max(abs(H_in), abs(H_out), abs(Q), abs(Qs), 1.0)
        err_pct = err / scale * 100.0
        tag = "✓ cierra" if abs(err_pct) < 5.0 else f"⚠ err {err_pct:+.1f}%"
        lines = [
            f"H_in   = {H_in:10.2f} kW     ({H_in_n} corriente/s)",
            f"H_out  = {H_out:10.2f} kW     ({H_out_n} corriente/s)",
            f"ΔH     = {lhs:+10.2f} kW",
            f"Q duty = {Q:+10.2f} kW",
        ]
        if abs(Qs) > 1e-6:
            lines.append(f"Q serv.= {Qs:+10.2f} kW")
        if abs(W) > 1e-6:
            lines.append(f"W_shaft= {W:+10.2f} kW")
        lines.append(f"Cierre : ΔH − (Q+W) = {err:+8.2f} kW   ({tag})")
        lines.append("Referencia: líquido a 25 °C, latente sumado si fase=vapor.")
        return "\n".join(lines)
    except Exception:
        return None


# ─────────────────────────────────────────────────────────────────────
#  HX — UTILITY AUX: flujo, ΔT, W_pump de circulación
# ─────────────────────────────────────────────────────────────────────

def _steam_utility_dh(util):
    """(Δh [kJ/kg], p [bar a]) de un servicio de vapor por IF97 (A2.6),
    el mismo que usa utility_consumption; None si no es de vapor."""
    try:
        import steam_utilities as _su
        p = _su.utility_pressure_bar_a(util)
        if p is None:
            return None
        return _su.steam_utility_delta_h(util), p
    except Exception:
        return None


def utility_aux_text(block, fs) -> Optional[str]:
    """Para HX: identifica la utility, su flujo (kg/h), ΔT supply-return y
    estima la potencia de la bomba/ventilador de circulación.

    Los circuitos de CW y vapor se modelan en el solver como par de
    corrientes auto_aux 'utility', pero el equipo de impulsión (bomba CW,
    bomba de condensado) no está dibujado en el PFD.  Acá lo calculamos
    para que el OPEX y el primer principio del lazo cierren."""
    try:
        if fs is None:
            return None
        import equipment_costs as _ec
        if (_ec.EQUIPMENT_DATA.get(block.eq_type, {}).get("categoria")
                != "Heat exchangers"):
            return None
        aux = [s for s in fs.streams.values()
               if getattr(s, "auto_aux", False)
               and (s.role or "") == "utility"
               and (s.src == block.id or s.dst == block.id)]
        if not aux:
            return None
        # Flow medio (entrada == salida en mass, son la misma corriente
        # circulando: tomamos el mayor por si una quedó en 0).
        m_tm = max([float(s.mass_flow or 0.0) for s in aux] + [0.0])
        if m_tm <= 0:
            return None
        # ΔT supply/return desde T de las corrientes aux
        Tin  = next((s.temperature for s in aux if s.dst == block.id), None)
        Tout = next((s.temperature for s in aux if s.src == block.id), None)
        # Identificar utility
        import equipment_ports as _ep
        proc_T = [s.temperature for s in fs.streams.values()
                  if (s.src == block.id or s.dst == block.id)
                  and not getattr(s, "auto_aux", False)
                  and (s.role or "") not in ("utility", "ambient")]
        T_avg = sum(proc_T)/len(proc_T) if proc_T else 25.0
        util_key = ""
        try:
            util_key = _ep.resolve_heat_source(block, T_avg) or ""
        except Exception:
            pass
        util = _ep.UTILITIES.get(util_key, {})
        util_name = util.get("name", util_key or "utility")
        # kg/h desde tm/año
        m_kg_h = (m_tm * 1000.0) / 8760.0
        lines = [
            f"Servicio    {util_name}",
            f"ṁ aux       {m_kg_h:,.0f} kg/h    ({m_tm:,.1f} tm/año)",
        ]
        dh_line = _steam_utility_dh(util)
        if dh_line is not None:
            dh, p = dh_line
            lines.append(f"Δh vapor    {dh:,.1f} kJ/kg = h_g − h_f a "
                         f"{p:.2f} bar a (IF97, h del solver)")
        if Tin is not None and Tout is not None:
            lines.append(f"T sup/ret   {Tin:.1f} → {Tout:.1f} °C "
                         f"(ΔT={Tout - Tin:+.1f} °C)")
        # W_pump estimado: head típico CW loop ≈ 25 m, condensado ≈ 20 m
        # Air cooler usa ventilador con W eléctrica ≈ duty/200 (regla de
        # dedo industrial: 0.5 kW elec por 100 kW disipados).
        eq = (block.eq_type or "").lower()
        duty = abs(float(getattr(block, "duty", 0.0) or 0.0))
        if "air cooler" in eq or "air-cooled" in eq:
            W_aux = duty * 0.005          # 0.5% del duty (típico fan)
            lines.append(f"W ventilador ≈ {W_aux:.2f} kW elec "
                         f"(0.5% del duty disipado, regla de dedo)")
        else:
            # bomba de circulación auto_aux dibujada en el PFD.  Si existe,
            # leemos el W real del solver (block.duty = W_elec_kW) en vez
            # de re-estimar — eso garantiza que el número del Diagnóstico
            # coincida con el que va al OPEX.
            pump = next(
                (bb for bb in fs.blocks.values()
                 if getattr(bb, "auto_aux", False)
                 and "pump" in (bb.eq_type or "").lower()
                 and any((s.src == bb.id or s.dst == bb.id)
                         and (s.src == block.id or s.dst == block.id)
                         for s in fs.streams.values())),
                None)
            if pump is not None and abs(pump.duty or 0.0) > 1e-6:
                W_el = float(pump.duty)
                head_m = pump.delta_p_bar * 1e5 / (1000.0 * 9.81)
                eta = float(pump.efficiency or 0.65)
                lines.append(f"W_bomba circ = {W_el:.3f} kW elec "
                             f"({pump.name}; head≈{head_m:.0f} m, η={eta:.2f}, η_motor=0.95)")
                lines.append(f"           → del solver hidráulico; carga al "
                             f"OPEX eléctrico ({W_el * 8760:,.0f} kWh/año)".replace(",", " "))
            else:
                # Fallback: estimación cuando no hay bomba en el modelo.
                head_m = 20.0 if ("kettle" in eq or "reboiler" in eq) else 25.0
                rho, g, eta = 1000.0, 9.81, 0.65
                m_kg_s = m_kg_h / 3600.0
                Q_m3_s = m_kg_s / rho
                W_hyd  = rho * g * head_m * Q_m3_s / 1000.0
                W_el   = W_hyd / (eta * 0.95)
                lines.append(f"W_bomba circ ≈ {W_el:.3f} kW elec "
                             f"(estimado; head≈{head_m:.0f} m, η={eta:.2f}, η_motor=0.95)")
            lines.append("           → Lazo CERRADO: header SUP/RET + bomba "
                         "auto_aux dibujados en el PFD")
        return "\n".join(lines)
    except Exception:
        return None


# ─────────────────────────────────────────────────────────────────────
#  FIGURAS MATPLOTLIB (devuelven Figure embebible — caller decide si la usa)
#
#  CONTRATO (aditivo): cada *_figure devuelve (Figure, data_dict) o
#  (None, {"reason": str}).  El "reason" explica POR QUÉ no hay figura
#  y qué hacer para obtenerla (honestidad pedagógica: nunca desaparecer
#  en silencio).  Callers legacy que solo chequean `fig is not None`
#  siguen funcionando sin cambios.
# ─────────────────────────────────────────────────────────────────────

_MPL_REASON = ("matplotlib no disponible en este entorno — instalalo "
               "(pip install matplotlib) para ver esta figura")


def _no_fig(reason: str):
    """(None, {'reason': ...}) — rama sin-figura del contrato."""
    return None, {"reason": reason}


def _tok(name: str) -> str:
    """Color de TOK en caliente — tokens.py es la fuente canónica (1a).
    Sin fallbacks hex: si el token no existe es un bug de nombre, no un
    caso a silenciar con un color que deriva del tema."""
    from tokens import TOK
    return TOK[name]


def _style_fig(fig, ax):
    """Estilo base theme-aware de las figuras de evidencia (mismo sistema
    que econ_figures): fondos, spines, ticks y labels desde TOK."""
    ink = _tok("ink"); soft = _tok("ink_soft")
    fig.patch.set_facecolor(_tok("bg_elev"))
    ax.set_facecolor(_tok("bg_elev"))
    for sp in ax.spines.values():
        sp.set_color(_tok("line_strong"))
    ax.tick_params(colors=soft)
    ax.xaxis.label.set_color(ink)
    ax.yaxis.label.set_color(ink)
    ax.title.set_color(ink)


def _legend(ax, *args, **kw):
    """ax.legend(...) con texto/fondo tokenizados (legible en dark)."""
    leg = ax.legend(*args, **kw)
    if leg is not None:
        for t in leg.get_texts():
            t.set_color(_tok("ink"))
        leg.get_frame().set_facecolor(_tok("bg_elev"))
        leg.get_frame().set_edgecolor(_tok("line"))
    return leg


def _column_feed(block, fs):
    """Feed con composición de una columna/flash (o None)."""
    ins = [s for s in fs.streams.values()
           if s.dst == block.id and (s.composition or {})]
    return next((s for s in ins if s.mass_flow > 0),
                ins[0] if ins else None)


def mccabe_figure(block, fs):
    """Devuelve (Figure, design_dict) o (None, {"reason": str})."""
    try:
        import matplotlib
        matplotlib.use("Agg")          # idempotente; el caller hace QtAgg si quiere
        from matplotlib.figure import Figure
    except Exception:
        return _no_fig(_MPL_REASON)
    try:
        import mccabe_thiele as _mt
        LK = getattr(block, "column_LK", "") or ""
        HK = getattr(block, "column_HK", "") or ""
        if not LK or not HK:
            return _no_fig("se requiere el par binario LK/HK — declaralo "
                           "en la sección Columna")
        d = _mt.design_from_block(block, fs)
        if d is None:
            feed = _column_feed(block, fs)
            if feed is None:
                return _no_fig("el feed de la columna no tiene composición/"
                               "flujo — ejecutá el solver primero")
            comp = feed.composition or {}
            if comp.get(LK, 0) <= 0 and comp.get(HK, 0) <= 0:
                return _no_fig(f"el feed no contiene el par LK/HK declarado "
                               f"({LK}/{HK}) — revisá la composición o las "
                               f"keys de la columna")
            return _no_fig(f"sin curva de equilibrio para {LK}/{HK} — "
                           f"faltan datos Antoine/NRTL en thermo_db para "
                           f"ese par")
        fig = Figure(figsize=(3.4, 3.2), dpi=90)
        ax = fig.add_subplot(111)
        _style_fig(fig, ax)
        xs, ys = d["equilibrium"]
        ax.plot([0, 1], [0, 1], color=_tok("ink_ghost"), lw=0.8)
        ax.plot(xs, ys, color=_tok("spec"), lw=1.4)
        if not d.get("feasible", True):
            for a in d.get("azeotropes", []):
                ax.plot([a], [a], "o", color=_tok("danger"), ms=6)
                ax.axvline(a, color=_tok("danger"), lw=0.7, ls="--")
            for xv, c in ((d["x_D"], _tok("green")),
                          (d["x_B"], _tok("phase_2ph"))):
                ax.axvline(xv, color=c, lw=0.5, ls=":")
        else:
            sx = [p[0] for p in d["stages"]]
            sy = [p[1] for p in d["stages"]]
            ax.plot(sx, sy, color=_tok("orange"), lw=1.0)
            rs, ri = d["rect"]; ss, si = d["strip"]
            xfp = d["feed_point"][0]
            ax.plot([xfp, d["x_D"]], [rs*xfp+ri, rs*d["x_D"]+ri],
                    color=_tok("green"), lw=1.1)
            ax.plot([d["x_B"], xfp], [ss*d["x_B"]+si, ss*xfp+si],
                    color=_tok("phase_2ph"), lw=1.1)
            for xv, c in ((d["x_D"], _tok("green")),
                          (d["z_F"], _tok("ink_soft")),
                          (d["x_B"], _tok("phase_2ph"))):
                ax.axvline(xv, color=c, lw=0.5, ls=":")
            for a in d.get("azeotropes", []):
                ax.axvline(a, color=_tok("danger"), lw=0.6, ls="--")
        ax.set_xlim(0, 1); ax.set_ylim(0, 1)
        ax.set_xlabel(f"x ({d['LK']})", fontsize=8)
        ax.set_ylabel(f"y ({d['LK']})", fontsize=8)
        ax.tick_params(labelsize=7)
        ax.set_aspect("equal", adjustable="box")
        fig.tight_layout()
        return fig, d
    except Exception as exc:
        return _no_fig(f"error construyendo el McCabe-Thiele: {exc}")


def profile_figure(block, fs):
    """Devuelve (Figure, profile_dict) o (None, {"reason": str})."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        from matplotlib.figure import Figure
    except Exception:
        return _no_fig(_MPL_REASON)
    try:
        import tray_profile as _tp
        if not getattr(block, "column_active", False):
            return _no_fig("la columna no tiene el diseño automático "
                           "activado — activalo en la sección Columna y "
                           "ejecutá el solver")
        if not getattr(block, "column_LK", "")                 or not getattr(block, "column_HK", ""):
            return _no_fig("se requiere el par binario LK/HK — declaralo "
                           "en la sección Columna")
        p = _tp.build_stage_profile(block, fs)
        if p is None:
            return _no_fig("columna sin resultados del solver — ejecutá "
                           "el solver primero")
        fig = Figure(figsize=(3.4, 2.8), dpi=90)
        ax = fig.add_subplot(111)
        _style_fig(fig, ax)
        stages = p["stages"]
        if not stages:
            ax.text(0.5, 0.5, "⚠ " + (p.get("message") or "perfil truncado"),
                    ha="center", va="center", fontsize=8,
                    transform=ax.transAxes, wrap=True, color=_tok("ink"))
            ax.set_xticks([]); ax.set_yticks([])
            fig.tight_layout()
            return fig, p
        xs = [s["stage"] for s in stages]
        Ts = [s["T_C"] for s in stages]
        xL = [s["x_LK"] for s in stages]
        ax.plot(xs, Ts, color=_tok("danger"), marker="o", ms=3, lw=1.0)
        ax.set_xlabel("etapa  (1 = tope)", fontsize=8)
        ax.set_ylabel("T (°C)", color=_tok("danger"), fontsize=8)
        ax.tick_params(axis="y", labelcolor=_tok("danger"), labelsize=7)
        ax.tick_params(axis="x", labelsize=7)
        ax2 = ax.twinx()
        ax2.plot(xs, xL, color=_tok("spec"), marker="s", ms=3, lw=1.0)
        ax2.set_ylabel(f"x ({p['LK']})", color=_tok("spec"), fontsize=8)
        ax2.tick_params(axis="y", labelcolor=_tok("spec"), labelsize=7)
        ax2.set_ylim(0, 1)
        for _name, vals in (p.get("other_traces") or {}).items():
            if len(vals) == len(xs):
                ax2.plot(xs, vals, color=_tok("ink_soft"), ls=":", lw=0.8)
        n_feed = int(p.get("n_feed") or 0)
        if 1 <= n_feed <= len(stages):
            ax.axvline(n_feed, color=_tok("ink_soft"), ls="--", lw=0.7)
        fig.tight_layout()
        return fig, p
    except Exception as exc:
        return _no_fig(f"error construyendo el perfil: {exc}")


def reactor_figure(block, fs):
    """Devuelve (Figure, dict) para reactores según su modo:
       · pfr   → perfil espacial (conversión o flujo molar vs L/V)
       · batch → curva especies vs tiempo
       · cstr  → barras entrada/salida (CSTR no tiene perfil temporal)
       · stoich/equilibrium/... sin perfil → barras in/out (con fs)

    Devuelve (Figure, dict) o (None, {"reason": str}).
    """
    try:
        import matplotlib
        matplotlib.use("Agg")
        from matplotlib.figure import Figure
    except Exception:
        return _no_fig(_MPL_REASON)
    try:
        mode = getattr(block, "reactor_mode", "") or ""
        if mode == "pfr":
            prof = getattr(block, "_pfr_profile", None)
            if not prof or not prof.get("points"):
                return _no_fig("el PFR no tiene perfil persistido — "
                               "ejecutá el solver (con reacciones activas) "
                               "para generarlo")
            pts = prof["points"]
            fig = Figure(figsize=(3.4, 2.8), dpi=90)
            ax = fig.add_subplot(111)
            _style_fig(fig, ax)
            xs = [p["L_frac"] for p in pts]
            species = sorted({sp for p in pts for sp in (p.get("X") or {})})
            any_curve = False
            for sp in species:
                ys = [(p.get("X") or {}).get(sp, 0.0) * 100.0 for p in pts]
                if max(ys) < 1e-3:
                    continue
                ax.plot(xs, ys, lw=1.2, label=sp)
                any_curve = True
            if not any_curve:
                return _no_fig("el perfil PFR no registró conversión de "
                               "ninguna especie — revisá las reacciones "
                               "activas del bloque")
            ax.set_xlabel("L / L_total", fontsize=8)
            ax.set_ylabel("Conversión (%)", fontsize=8)
            ax.set_title(f"Perfil PFR — {block.name}", fontsize=9, fontweight="bold")
            ax.tick_params(labelsize=7)
            ax.grid(True, alpha=0.3, linestyle="--")
            _legend(ax, fontsize=6, loc="best", ncol=2)
            for s in ("top", "right"): ax.spines[s].set_visible(False)
            fig.tight_layout()
            return fig, prof
        if mode == "batch":
            prof = getattr(block, "_batch_profile", None)
            if not prof or not prof.get("points"):
                return _no_fig("el reactor batch no tiene curva temporal "
                               "persistida — ejecutá el solver (con "
                               "reacciones y t_batch declarados)")
            pts = prof["points"]
            fig = Figure(figsize=(3.4, 2.8), dpi=90)
            ax = fig.add_subplot(111)
            _style_fig(fig, ax)
            xs = [p["t_s"] for p in pts]
            species = sorted({sp for p in pts for sp in (p.get("X") or {})})
            any_curve = False
            for sp in species:
                ys = [(p.get("X") or {}).get(sp, 0.0) * 100.0 for p in pts]
                if max(ys) < 1e-3:
                    continue
                ax.plot(xs, ys, lw=1.2, label=sp)
                any_curve = True
            if not any_curve:
                return _no_fig("la curva batch no registró conversión de "
                               "ninguna especie — revisá las reacciones "
                               "activas del bloque")
            ax.set_xlabel("Tiempo (s)", fontsize=8)
            ax.set_ylabel("Conversión (%)", fontsize=8)
            t_tot = prof.get("t_total_s", xs[-1] if xs else 0)
            ax.set_title(f"Batch — {block.name}  (t={t_tot:.0f}s)",
                         fontsize=9, fontweight="bold")
            ax.tick_params(labelsize=7)
            ax.grid(True, alpha=0.3, linestyle="--")
            _legend(ax, fontsize=6, loc="best", ncol=2)
            for s in ("top", "right"): ax.spines[s].set_visible(False)
            fig.tight_layout()
            return fig, prof
        if mode == "cstr" or fs is not None:
            # CSTR (o cualquier reactor steady-state con stoich/equilibrium):
            # barras de % másico entrada vs salida — evidencia del balance.
            if fs is None:
                return _no_fig("sin flowsheet asociado — no se pueden leer "
                               "las corrientes del reactor")
            ins = [s for s in fs.streams.values() if s.dst == block.id]
            outs = [s for s in fs.streams.values() if s.src == block.id]
            def _agg(streams):
                tot, m = {}, 0.0
                for s in streams:
                    comp = s.composition or {}; mf = s.mass_flow or 0.0
                    m += mf
                    for k, v in comp.items(): tot[k] = tot.get(k, 0.0) + v * mf
                return {k: v/m for k, v in tot.items()} if m > 0 else {}
            cin, cout = _agg(ins), _agg(outs)
            if not cin and not cout:
                return _no_fig("las corrientes del reactor no tienen "
                               "composición/flujo — ejecutá el solver "
                               "primero")
            species = sorted(set(cin) | set(cout))
            if not species:
                return _no_fig("las corrientes del reactor no declaran "
                               "especies — agregá composición al feed")
            fig = Figure(figsize=(3.4, 2.8), dpi=90)
            ax = fig.add_subplot(111)
            _style_fig(fig, ax)
            x = list(range(len(species))); w = 0.38
            ax.bar([xi - w/2 for xi in x],
                   [cin.get(s, 0.0) * 100 for s in species], w,
                   label="Entrada", color=_tok("spec"))
            ax.bar([xi + w/2 for xi in x],
                   [cout.get(s, 0.0) * 100 for s in species], w,
                   label="Salida", color=_tok("orange"))
            ax.set_xticks(x)
            ax.set_xticklabels(species, fontsize=6, rotation=40, ha="right")
            ax.set_ylabel("% másico", fontsize=8)
            ax.tick_params(labelsize=7)
            ax.grid(True, axis="y", alpha=0.3, linestyle="--")
            _legend(ax, fontsize=7, loc="best")
            ttl = f"{(mode or 'reactor').upper()} — {block.name}"
            ax.set_title(ttl, fontsize=9, fontweight="bold")
            for s in ("top", "right"): ax.spines[s].set_visible(False)
            fig.tight_layout()
            return fig, {"composition_in": cin, "composition_out": cout}
        return _no_fig(f"el modo de reactor '{mode or '—'}' no tiene "
                       f"figura asociada")
    except Exception as exc:
        return _no_fig(f"error construyendo la figura del reactor: {exc}")


def hx_tq_figure(block, fs):
    """Diagrama T vs Q (cumulative duty) para un HX: dos líneas — caliente
    y frío — desde T_in hasta T_out, con el approach mínimo marcado.
    Evidencia visual del primer principio del intercambiador.

    Devuelve (Figure, hx_diag_dict) o (None, {"reason": str})."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        from matplotlib.figure import Figure
    except Exception:
        return _no_fig(_MPL_REASON)
    try:
        import equipment_costs as _ec
        if (_ec.EQUIPMENT_DATA.get(block.eq_type, {}).get("categoria")
                != "Heat exchangers"):
            return _no_fig("el bloque no es un intercambiador de calor")
        hxd = getattr(block, "_hx_diagnostics", None)
        if not (hxd and isinstance(hxd, dict)):
            return _no_fig("el HX no tiene diagnóstico térmico — ejecutá "
                           "el solver primero")
        Thi, Tho = hxd.get("T_h_in"), hxd.get("T_h_out")
        Tci, Tco = hxd.get("T_c_in"), hxd.get("T_c_out")
        if None in (Thi, Tho, Tci, Tco):
            faltan = [n for n, v in (("T_h_in", Thi), ("T_h_out", Tho),
                                     ("T_c_in", Tci), ("T_c_out", Tco))
                      if v is None]
            return _no_fig(f"faltan temperaturas de un lado del HX "
                           f"({', '.join(faltan)}) — declarar la utility "
                           f"o materializar las corrientes auxiliares "
                           f"(Ctrl+U) completa el lado de servicio")
        duty = abs(float(getattr(block, "duty", 0.0) or 0.0))
        if duty <= 0:
            return _no_fig("el HX tiene duty = 0 — sin calor transferido "
                           "no hay diagrama T-Q (revisá las T de proceso)")
        fig = Figure(figsize=(3.4, 2.8), dpi=90)
        ax = fig.add_subplot(111)
        _style_fig(fig, ax)
        # caliente: cede duty Q (cae de Thi a Tho mientras Q acumula)
        # frío:     recibe duty Q (sube de Tci a Tco)
        # Counter-current: en x=0 está el extremo de salida del cold (Tco)
        # y entrada del hot (Thi); en x=Q el extremo opuesto.
        ax.plot([0, duty], [Thi, Tho], color=_tok("service_hot"), lw=1.6,
                label="Caliente")
        ax.plot([0, duty], [Tco, Tci], color=_tok("service_cold"), lw=1.6,
                label="Frío")
        # marcar approach mínimo
        approach = hxd.get("approach")
        if approach is not None:
            # extremo donde el approach es mínimo (counter-current: usualmente
            # el lado caliente-out / frío-in)
            dT_left  = Thi - Tco
            dT_right = Tho - Tci
            if dT_right < dT_left:
                x_app = duty; T_h_app, T_c_app = Tho, Tci
            else:
                x_app = 0.0;  T_h_app, T_c_app = Thi, Tco
            ax.annotate(f"ΔT_min = {approach:.1f} °C",
                        xy=(x_app, (T_h_app + T_c_app)/2),
                        xytext=(0.5 * duty, max(Thi, Tco) + 5),
                        fontsize=7, ha="center", color=_tok("ink_mute"),
                        arrowprops=dict(arrowstyle="->",
                                        color=_tok("ink_soft"), lw=0.7))
        ax.set_xlabel("Q acumulado (kW)", fontsize=8)
        ax.set_ylabel("T (°C)", fontsize=8)
        ax.tick_params(labelsize=7)
        ax.grid(True, alpha=0.3, linestyle="--")
        _legend(ax, fontsize=7, loc="best")
        ax.set_title(f"T-Q — {block.name}  (duty={duty:.1f} kW)",
                     fontsize=9, fontweight="bold")
        for s in ("top", "right"): ax.spines[s].set_visible(False)
        fig.tight_layout()
        return fig, hxd
    except Exception as exc:
        return _no_fig(f"error construyendo el T-Q: {exc}")


def compressor_figure(block, fs):
    """Diagrama de compresión: camino isentrópico vs real en ejes
    T - razón de presión (r = P/P_in).

    DECISIÓN DE EJES: T-r y no T-s — el repo no modela entropía
    (thermo_db expone cp/MW; fabricar s sin modelo violaría la
    trazabilidad).  Las curvas se derivan de los ENDPOINTS que ya
    calcula equipment_design.design_compressor_for_block:
      · isentrópica:  T = T_in · r^m_s, con m_s = ln(T_s/T_in)/ln(ratio)
        y T_s = T_in + (T_real − T_in)·η  (definición de η isentrópica,
        Smith, Van Ness & Abbott cap. 7)
      · real: politrópica equivalente T = T_in · r^m, con
        m = ln(T_real/T_in)/ln(ratio)
    W_isen / W_actual / η anotados desde el mismo design dict.

    Devuelve (Figure, dict) o (None, {"reason": str}).
    """
    try:
        import matplotlib
        matplotlib.use("Agg")
        from matplotlib.figure import Figure
    except Exception:
        return _no_fig(_MPL_REASON)
    try:
        import math as _math
        eqs = (block.eq_type or "").lower()
        if not ("compressor" in eqs or "fan" in eqs):
            return _no_fig("el bloque no es un compresor/ventilador")
        ins = [s for s in fs.streams.values() if s.dst == block.id]
        outs = [s for s in fs.streams.values() if s.src == block.id]
        if not ins or not outs:
            return _no_fig("conectá las corrientes de succión y descarga "
                           "del compresor")
        feed = ins[0]
        if (feed.mass_flow or 0.0) <= 0:
            return _no_fig("la corriente de succión no tiene flujo — "
                           "ejecutá el solver primero")
        comp = feed.composition or (
            {feed.main_component: 1.0} if feed.main_component else {})
        if not comp:
            return _no_fig("la corriente de succión no tiene composición "
                           "— declarala para conocer MW y k del gas")
        P_in = feed.pressure_bar if (feed.pressure_bar or 0) > 0 else 1.013
        dp = float(getattr(block, "delta_p_bar", 0.0) or 0.0)
        P_out_s = float(getattr(outs[0], "pressure_bar", 0.0) or 0.0)
        if dp <= 0 and P_out_s <= P_in:
            return _no_fig("sin razón de compresión: declará delta_p_bar "
                           "en el bloque (sección Termodinámica) o fijá "
                           "la presión de la corriente de descarga "
                           "(P_out > P_in)")
        import equipment_design as _ed
        cs = _ed.design_compressor_for_block(block, fs)
        if cs is None:
            return _no_fig("el dimensionado del compresor no es "
                           "computable (MW desconocido para los "
                           "componentes del feed — revisá thermo_db)")
        ratio = float(cs["ratio"])
        if ratio <= 1.0:
            return _no_fig(f"razón de compresión {ratio:.2f} ≤ 1 — nada "
                           f"que comprimir")
        T_in_K = float(feed.temperature or 25.0) + 273.15
        T_real_K = float(cs["T_out_C"]) + 273.15
        eta = float(cs["eta_total"] or 0.75)
        # endpoints → exponentes (sin re-derivar el k heurístico)
        T_isen_K = T_in_K + (T_real_K - T_in_K) * eta
        if T_isen_K <= T_in_K or T_real_K <= T_in_K:
            return _no_fig("T de descarga ≤ T de succión en el design — "
                           "datos del bloque inconsistentes")
        m_s = _math.log(T_isen_K / T_in_K) / _math.log(ratio)
        m_r = _math.log(T_real_K / T_in_K) / _math.log(ratio)
        rs = [1.0 + (ratio - 1.0) * i / 39 for i in range(40)]
        fig = Figure(figsize=(3.6, 3.2), dpi=90)
        ax = fig.add_subplot(111)
        _style_fig(fig, ax)
        ax.plot(rs, [T_in_K * r ** m_s - 273.15 for r in rs],
                color=_tok("spec"), lw=1.4,
                label=f"isentrópico (W={cs['W_isen_kW']:.1f} kW)")
        ax.plot(rs, [T_in_K * r ** m_r - 273.15 for r in rs],
                color=_tok("orange"), lw=1.4,
                label=f"real η={eta:.2f} (W={cs['W_act_kW']:.1f} kW)")
        ax.plot([ratio], [T_isen_K - 273.15], "o", color=_tok("spec"), ms=5)
        ax.plot([ratio], [T_real_K - 273.15], "o", color=_tok("orange"), ms=5)
        ax.annotate(f"ΔT pérdidas = "
                    f"{T_real_K - T_isen_K:.1f} °C",
                    xy=(ratio, (T_real_K + T_isen_K) / 2 - 273.15),
                    fontsize=6.5, ha="right", color=_tok("ink_mute"))
        ax.set_xlabel("r = P / P_in", fontsize=8)
        ax.set_ylabel("T (°C)", fontsize=8)
        ax.tick_params(labelsize=7)
        ax.grid(True, alpha=0.3, linestyle="--")
        _legend(ax, fontsize=6.5, loc="best")
        ax.set_title(f"Compresión — {block.name}  "
                     f"(r={ratio:.2f}, {cs['n_stages_rec']} etapa(s))",
                     fontsize=9, fontweight="bold")
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        fig.text(0.02, 0.005,
                 "T = T_in·r^((k−1)/k) isentrópica y politrópica "
                 "equivalente con η_s (Smith-Van Ness-Abbott cap. 7); "
                 "k/η de equipment_design (k heurístico por composición, "
                 "η = block.efficiency).  Ejes T-r: el repo no modela "
                 "entropía — no se fabrica un T-s.",
                 fontsize=5.0, color=_tok("ink_mute"), wrap=True)
        fig.tight_layout(rect=(0, 0.07, 1, 1))
        data = dict(cs)
        data.update({"T_isen_C": T_isen_K - 273.15,
                     "T_in_C": T_in_K - 273.15})
        return fig, data
    except Exception as exc:
        return _no_fig(f"error construyendo el diagrama de compresión: "
                       f"{exc}")


def equilibrium_figure(block, fs):
    """X_eq vs T para reactores de equilibrio/Gibbs — figura de libro
    de texto (Smith-Van Ness cap. 13; Fogler cap. 8).

    · Curva X_eq(T): re-resuelve el equilibrio multi-reacción con el
      inlet REAL del bloque sobre una grilla de T, usando
      reactions_db.solve_equilibrium_reactor_from_composition (van't
      Hoff ln K = A + B/T del catálogo — sin constantes inventadas).
    · Punto de operación: (T_op del bloque, X alcanzada por el solver,
      leída de las corrientes de salida).
    · Línea adiabática: SOLO si el bloque opera adiabático y el solver
      persistió _adiabatic_T_final_K — se traza entre (T_in, X=0) y el
      estado final del solver (dos hechos persistidos; no se estima cp).
    · Caption con procedencia: id y nombre de cada reacción, van't Hoff
      A/B y ΔH°298 del catálogo reactions_db.

    Conversión X = del reactante LIMITANTE (la especie del inlet cuya
    fracción másica más cae en el equilibrio a T_op).

    Devuelve (Figure, dict) o (None, {"reason": str}).
    """
    try:
        import matplotlib
        matplotlib.use("Agg")
        from matplotlib.figure import Figure
    except Exception:
        return _no_fig(_MPL_REASON)
    try:
        import reactions_db as _rdb
        mode = (getattr(block, "reactor_mode", "") or "").lower()
        if mode not in ("equilibrium", "gibbs"):
            return _no_fig(f"la curva X_eq(T) aplica a reactores de "
                           f"equilibrio/Gibbs — este bloque opera en "
                           f"modo '{mode or '—'}'")
        rxn_ids = list(getattr(block, "active_reactions", None)
                       or getattr(block, "reactions", None) or [])
        if not rxn_ids:
            return _no_fig("el reactor no tiene reacciones del catálogo "
                           "activas — agregalas en la sección "
                           "Reactividad")
        sin_kt = []
        rxns = []
        for rid in rxn_ids:
            r = _rdb.get(rid)
            if r is None:
                sin_kt.append(f"{rid} (no está en el catálogo)")
            elif r.vant_hoff_A is None or r.vant_hoff_B is None:
                sin_kt.append(f"{rid} (sin van't Hoff A/B)")
            else:
                rxns.append(r)
        if not rxns:
            return _no_fig("ninguna reacción activa tiene datos K(T) "
                           "en reactions_db — falta van't Hoff para: "
                           + ", ".join(sin_kt))
        # inlet real del bloque (solo corrientes de proceso)
        ins = [s for s in fs.streams.values()
               if s.dst == block.id and (s.role or "") != "utility"
               and not getattr(s, "auto_aux", False)]
        m_tot = sum(s.mass_flow or 0.0 for s in ins)
        if not ins or m_tot <= 0:
            return _no_fig("el inlet del reactor no tiene flujo — "
                           "ejecutá el solver primero")
        inlet = {}
        T_in_C = 0.0
        for s in ins:
            mf = (s.mass_flow or 0.0) / m_tot
            T_in_C += mf * float(s.temperature or 25.0)
            for c, w in (s.composition or {}).items():
                inlet[c] = inlet.get(c, 0.0) + w * mf
        if not inlet:
            return _no_fig("el inlet del reactor no tiene composición — "
                           "declarala en el feed y ejecutá el solver")
        from flowsheet_model import SEC_PER_YEAR, TM_TO_KG
        m_kg_s = m_tot * TM_TO_KG / SEC_PER_YEAR
        P_bar = float(getattr(block, "P_op_bar", 0.0) or 1.013)
        # T de operación: isotérmica declarada, o la adiabática final
        # que persistió el solver, o T_in
        T_op_K = float(getattr(block, "T_op_K", 0.0) or 0.0)
        adiabatic = T_op_K < 100.0
        if adiabatic:
            T_op_K = float(getattr(block, "_adiabatic_T_final_K", 0.0)
                           or 0.0) or (T_in_C + 273.15)
        rid_list = [r.id for r in rxns]

        def _x_eq(T_K):
            """(limitante, X) en el equilibrio a T_K, o (None, None)."""
            res = _rdb.solve_equilibrium_reactor_from_composition(
                rid_list, inlet, m_kg_s, T_K=T_K, P_bar=P_bar)
            if not res:
                return None, None
            out = res.get("outlet_composition") or {}
            best, best_x = None, 0.0
            for c, w_in in inlet.items():
                if w_in <= 1e-9:
                    continue
                x = 1.0 - (out.get(c, 0.0) / w_in)
                if x > best_x:
                    best, best_x = c, x
            return best, best_x

        limitante, _ = _x_eq(T_op_K)
        if limitante is None:
            return _no_fig("el equilibrio no es resoluble con este "
                           "inlet (componentes sin mapeo a fórmula en "
                           "thermo_db, o ningún reactante presente)")
        # grilla de T alrededor del punto de operación
        T_lo = max(280.0, T_op_K - 200.0)
        T_hi = T_op_K + 200.0
        n_pts = 25
        Ts, Xs = [], []
        for i in range(n_pts):
            T = T_lo + (T_hi - T_lo) * i / (n_pts - 1)
            res = _rdb.solve_equilibrium_reactor_from_composition(
                rid_list, inlet, m_kg_s, T_K=T, P_bar=P_bar)
            if not res:
                continue
            out = res.get("outlet_composition") or {}
            w_in = inlet.get(limitante, 0.0)
            if w_in <= 0:
                continue
            Ts.append(T - 273.15)
            Xs.append(max(0.0, 1.0 - out.get(limitante, 0.0) / w_in))
        if len(Ts) < 3:
            return _no_fig("el solver de equilibrio no convergió en la "
                           "grilla de T — no hay curva X_eq(T) "
                           "confiable que mostrar")
        # X alcanzada por el solver (corrientes de salida reales)
        outs = [s for s in fs.streams.values()
                if s.src == block.id and (s.role or "") != "utility"
                and not getattr(s, "auto_aux", False)]
        m_out = sum(s.mass_flow or 0.0 for s in outs)
        X_ach = None
        if m_out > 0:
            w_out = sum((s.composition or {}).get(limitante, 0.0)
                        * (s.mass_flow or 0.0) for s in outs) / m_out
            w_in0 = inlet.get(limitante, 0.0)
            if w_in0 > 0:
                X_ach = max(0.0, 1.0 - w_out / w_in0)

        fig = Figure(figsize=(3.6, 3.4), dpi=90)
        ax = fig.add_subplot(111)
        _style_fig(fig, ax)
        ax.plot(Ts, Xs, color=_tok("spec"), lw=1.5,
                label=f"X_eq({limitante})")
        if X_ach is not None:
            ax.plot([T_op_K - 273.15], [X_ach], "o", color=_tok("orange"),
                    ms=7, label=f"operación ({T_op_K - 273.15:.0f} °C, "
                                f"X={X_ach:.2f})")
        adiab_note = ""
        T_fin_K = float(getattr(block, "_adiabatic_T_final_K", 0.0) or 0.0)
        if adiabatic and T_fin_K > 0 and X_ach is not None:
            # dos hechos del solver: (T_in, 0) → (T_final, X_alcanzada)
            ax.plot([T_in_C, T_fin_K - 273.15], [0.0, X_ach],
                    color=_tok("green"), lw=1.1, ls="--",
                    label="línea adiabática (solver)")
        elif adiabatic:
            adiab_note = ("  ·  línea adiabática omitida (el solver no "
                          "persistió T final)")
        ax.set_xlabel("T (°C)", fontsize=8)
        ax.set_ylabel(f"X ({limitante})", fontsize=8)
        ax.set_ylim(-0.02, 1.02)
        ax.tick_params(labelsize=7)
        ax.grid(True, alpha=0.3, linestyle="--")
        _legend(ax, fontsize=6, loc="best")
        ax.set_title(f"X_eq vs T — {block.name}", fontsize=9,
                     fontweight="bold")
        srcs = "; ".join(
            f"{r.id} {r.name[:28]}: ln K = {r.vant_hoff_A:.3g} "
            f"{'+' if r.vant_hoff_B >= 0 else '−'} "
            f"{abs(r.vant_hoff_B):.4g}/T, "
            f"ΔH°298={r.dh_rxn_298_kJ_mol:.4g} kJ/mol"
            if r.dh_rxn_298_kJ_mol is not None else
            f"{r.id} {r.name[:28]}: ln K = {r.vant_hoff_A:.3g} "
            f"{'+' if r.vant_hoff_B >= 0 else '−'} "
            f"{abs(r.vant_hoff_B):.4g}/T"
            for r in rxns)
        caption = f"K(T) van't Hoff — reactions_db: {srcs}{adiab_note}"
        if sin_kt:
            caption += f"  ·  sin K(T): {', '.join(sin_kt)}"
        fig.text(0.02, 0.005, caption, fontsize=5.2,
                 color=_tok("ink_mute"), wrap=True)
        fig.tight_layout(rect=(0, 0.06, 1, 1))
        data = {"T_C": Ts, "X_eq": Xs, "limitante": limitante,
                "T_op_C": T_op_K - 273.15, "X_achieved": X_ach,
                "sources": [r.id for r in rxns]}
        return fig, data
    except Exception as exc:
        return _no_fig(f"error construyendo X_eq vs T: {exc}")


def flash_figure(block, fs):
    """Devuelve (Figure, flash_dict) o (None, {"reason": str}) — para
    Vessels con flash_active genuinamente bifásicos en proyección
    binaria."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        from matplotlib.figure import Figure
    except Exception:
        return _no_fig(_MPL_REASON)
    try:
        import distillation_simple as _ds
        if not getattr(block, "flash_active", False):
            return _no_fig("el flash automático no está activado — "
                           "activalo en la sección Flash y ejecutá el "
                           "solver")
        f = _ds.flash_from_block(block, fs)
        if f is None:
            feed = _column_feed(block, fs)
            if feed is None:
                return _no_fig("el feed del flash no tiene composición/"
                               "flujo — ejecutá el solver primero")
            return _no_fig("sin datos Antoine para los componentes del "
                           "feed — el flash binario no puede proyectarse "
                           "(revisá thermo_db)")
        fig = Figure(figsize=(3.4, 3.2), dpi=90)
        ax = fig.add_subplot(111)
        _style_fig(fig, ax)
        xs, ys = f["equilibrium"]
        ax.plot([0, 1], [0, 1], color=_tok("ink_ghost"), lw=0.8)
        ax.plot(xs, ys, color=_tok("spec"), lw=1.4)
        ax.plot([f["x_LK"], f["y_LK"]], [f["x_LK"], f["y_LK"]],
                color=_tok("orange"), lw=0.8, ls="--")
        ax.plot([f["x_LK"]], [f["y_LK"]], "o", color=_tok("orange"), ms=6)
        ax.axvline(f["z_F"], color=_tok("ink_soft"), lw=0.6, ls=":")
        ax.set_xlim(0, 1); ax.set_ylim(0, 1)
        ax.set_xlabel(f"x ({f['LK']})", fontsize=8)
        ax.set_ylabel(f"y ({f['LK']})", fontsize=8)
        ax.tick_params(labelsize=7)
        ax.set_aspect("equal", adjustable="box")
        fig.tight_layout()
        return fig, f
    except Exception as exc:
        return _no_fig(f"error construyendo el flash VLE: {exc}")


# ═════════════════════════════════════════════════════════════════════
#  *_metrics() — versión estructurada (dict) de las *_text().
#  Misma fuente, misma física, mismo formato numérico → el valor de cada
#  metric aparece textualmente en la *_text() correspondiente (Gate 1).
#  Qt-free.  None si no aplica (mismos guards que la *_text()).
# ═════════════════════════════════════════════════════════════════════

def reactor_metrics(block) -> Optional[dict]:
    """Estructurado de reactor_text(). Misma fuente (atributos del block)."""
    try:
        rxs = list(getattr(block, "reactions", None) or [])
        cust = list(getattr(block, "custom_reactions", None) or [])
        mode = getattr(block, "reactor_mode", "") or ""
        # 'equilibrium' cuenta como modo declarado SOLO en eq_types de
        # reactor: es el default del dataclass en TODOS los bloques
        # (bombas incluidas), pero un reactor de equilibrio sin lista
        # de reacciones (patrón sancionado, composiciones lockeadas)
        # no mostraba NADA en la sección de reactividad.
        es_reactor = "reactor" in (getattr(block, "eq_type", "") or "").lower()
        if not (rxs or cust
                or mode in ("pfr", "cstr", "batch", "stoich")
                or (mode == "equilibrium" and es_reactor)):
            return None
        metrics = []
        status = []
        if mode:
            status.append({"text": f"Modo {mode}", "kind": "accent"})
        if (mode == "stoich"
                and getattr(block, "reactor_conversion", None) is not None):
            metrics.append({"key": "conv", "label": "Conversión",
                            "value": f"{block.reactor_conversion * 100:.1f}",
                            "unit": "%", "state": "spec"})
        if getattr(block, "T_op_K", 0) and block.T_op_K > 0:
            _v, _u = funits.partes_canonica(block.T_op_K - 273.15, "°C")
            metrics.append({"key": "T_op", "label": "T_op",
                            "value": _v, "unit": _u, "state": "alert"})
        if getattr(block, "P_op_bar", 0) and block.P_op_bar > 0:
            _v, _u = funits.partes_canonica(block.P_op_bar, "bar")
            metrics.append({"key": "P_op", "label": "P_op",
                            "value": _v, "unit": _u, "state": "info"})
        if mode in ("pfr", "cstr", "batch") and \
                getattr(block, "reactor_volume_L", 0) > 0:
            metrics.append({"key": "V", "label": "Volumen",
                            "value": f"{block.reactor_volume_L:.1f}",
                            "unit": "L", "state": "auto"})
        if mode == "batch" and getattr(block, "batch_time_s", 0) > 0:
            metrics.append({"key": "t_batch", "label": "t_batch",
                            "value": f"{block.batch_time_s:.0f}",
                            "unit": "s", "state": "auto"})
        hor = getattr(block, "heat_of_reaction", None)
        if hor is not None and abs(hor) > 1e-9:
            sign = "exotérmica" if hor < 0 else "endotérmica"
            metrics.append({"key": "hor", "label": "Calor rx",
                            "value": f"{hor:+.2f}", "unit": "kJ/kg",
                            "state": "orange" if hor < 0 else "info",
                            "sub": sign})
        if not metrics and not status:
            return None
        gauges = []
        if (mode == "stoich"
                and getattr(block, "reactor_conversion", None) is not None):
            gauges.append({"key": "conv", "label": "Conversión",
                           "value": float(block.reactor_conversion),
                           "suffix": "%",
                           "text": f"{block.reactor_conversion * 100:.0f}"})
        return {"status": status, "metrics": metrics, "gauges": gauges,
                "figure": "reactor", "warnings": []}
    except Exception:
        return None


def hx_metrics(block) -> Optional[dict]:
    """Estructurado de hx_text(). Misma fuente (_hx_diagnostics)."""
    try:
        hxd = getattr(block, "_hx_diagnostics", None)
        if not (hxd and isinstance(hxd, dict)):
            eq = (block.eq_type or "").lower()
            if "fired" in eq and abs(block.duty) > 1e-9:
                return {"status": [], "metrics": [
                    {"key": "duty", "label": "Duty",
                     "value": f"{block.duty:+.1f}", "unit": "kW",
                     "state": "orange", "sub": "calor al proceso"}],
                    "figure": None, "warnings": []}
            return None
        metrics = []
        # Identidad de selección del WHB (4b): caudal de vapor generado
        # — ES la variable de dimensionado/costeo Sinnott (S en kg/h),
        # tarjeta sinnott span 2 con la variante en el flag.
        eq = (block.eq_type or "").lower()
        if "whb" in eq:
            S = float(getattr(block, "S", 0.0) or 0.0)
            if S > 0:
                variante = ("field erected" if "field" in eq
                            else "packaged")
                metrics.append({
                    "key": "steam", "label": "Caudal de vapor",
                    "value": f"{S:,.0f}".replace(",", " "),
                    "unit": "kg/h", "state": "sinnott", "span": 2,
                    "flag": "HP",
                    "sub": (f"WHB {variante} — dimensionado por caudal "
                            f"de vapor · Sinnott (Coulson & Richardson "
                            f"vol. 6)"),
                })
        Th_i = hxd.get("T_h_in"); Th_o = hxd.get("T_h_out")
        Tc_i = hxd.get("T_c_in"); Tc_o = hxd.get("T_c_out")
        if Th_i is not None and Th_o is not None:
            metrics.append({"key": "T_h", "label": "Caliente",
                            "value": f"{Th_i:.1f} → {Th_o:.1f}",
                            "unit": "°C", "state": "alert"})
        if Tc_i is not None and Tc_o is not None:
            metrics.append({"key": "T_c", "label": "Frío",
                            "value": f"{Tc_i:.1f} → {Tc_o:.1f}",
                            "unit": "°C", "state": "info"})
        if hxd.get("dTlm") is not None:
            metrics.append({"key": "dTlm", "label": "ΔT LMTD",
                            "value": f"{hxd['dTlm']:.1f}", "unit": "°C",
                            "state": "auto"})
        appr = hxd.get("approach")
        if appr is not None:
            metrics.append({"key": "appr", "label": "Approach",
                            "value": f"{appr:.1f}", "unit": "°C",
                            "state": "ok" if appr >= hxd.get("dT_min", 0)
                            else "danger"})
        if hxd.get("U_used"):
            metrics.append({"key": "U", "label": "U usado",
                            "value": f"{hxd['U_used']:.0f}",
                            "unit": "W/m²·K", "state": "auto"})
        if hxd.get("F") is not None:
            metrics.append({"key": "F", "label": "F correc.",
                            "value": f"{hxd['F']:.2f}", "state": "auto"})
        status = []
        if appr is not None and appr < 0:
            status.append({"text": "Approach cruzado", "kind": "danger"})
        if not metrics:
            return None
        return {"status": status, "metrics": metrics, "figure": "hx_tq",
                "warnings": list((hxd.get("warnings") or [])[:3])}
    except Exception:
        return None


def flash_metrics(block) -> Optional[dict]:
    """Estructurado de flash_text(). Misma fuente (flash_* del block)."""
    try:
        if not getattr(block, "flash_active", False):
            return None
        metrics = []
        if block.flash_T_K > 0:
            _v, _u = funits.partes_canonica(block.flash_T_K - 273.15, "°C")
        metrics.append({"key": "T_op", "label": "T_op",
                        "value": _v, "unit": _u, "state": "alert"})
        if block.flash_P_bar > 0:
            _v, _u = funits.partes_canonica(block.flash_P_bar, "bar")
        metrics.append({"key": "P_op", "label": "P_op",
                        "value": _v, "unit": _u, "state": "info"})
        return {"status": [], "metrics": metrics, "figure": "flash",
                "warnings": []}
    except Exception:
        return None


def mech_sep_metrics(block) -> Optional[dict]:
    """Estructurado de mech_sep_text(). Misma fuente (mech_sep_* del block)."""
    try:
        if not getattr(block, "mech_sep_active", False):
            return None
        eq_lower = (block.eq_type or "").lower()
        is_decanter = "decanter" in eq_lower
        if is_decanter:
            tipo = "Decanter L-L por densidad"
        elif "cyclone" in eq_lower:
            tipo = "Ciclón"
        elif "centrifuge" in eq_lower:
            tipo = "Centrífuga"
        else:
            tipo = "Filtro / knockout genérico"
        status = [{"text": tipo, "kind": "accent"}]
        metrics = []
        if not is_decanter:
            tgt = getattr(block, "mech_sep_target_phase", "solid") or "solid"
            metrics.append({"key": "tgt", "label": "Fase obj.",
                            "value": f"{tgt}", "state": "info"})
        eff = getattr(block, "mech_sep_efficiency", None)
        gauges = []
        if eff is not None:
            metrics.append({"key": "eff", "label": "η recup.",
                            "value": f"{eff * 100:.1f}", "unit": "%",
                            "state": "ok"})
            gauges.append({"key": "eff", "label": "η recup.",
                           "value": float(eff), "suffix": "%",
                           "text": f"{eff * 100:.0f}"})
        if block.T_op_K > 0:
            _v, _u = funits.partes_canonica(block.T_op_K - 273.15, "°C")
            metrics.append({"key": "T_op", "label": "T_op",
                            "value": _v, "unit": _u, "state": "alert"})
        if block.P_op_bar > 0:
            _v, _u = funits.partes_canonica(block.P_op_bar, "bar")
            metrics.append({"key": "P_op", "label": "P_op",
                            "value": _v, "unit": _u, "state": "info"})
        return {"status": status, "metrics": metrics, "gauges": gauges,
                "figure": None, "warnings": []}
    except Exception:
        return None


def splitter_metrics(block, fs=None) -> Optional[dict]:
    """Estructurado de splitter_text(). Misma fuente (_splitter_pairs:
    keyed con nombre de stream si hay fs, posicional legacy si no)."""
    try:
        if not getattr(block, "splitter_active", False):
            return None
        pairs = _splitter_pairs(block, fs)
        if not pairs:
            return None
        bars = []
        metrics = []
        for i, (lbl, f) in enumerate(pairs):
            metrics.append({"key": f"out{i+1}", "label": lbl,
                            "value": f"{f * 100:.1f}", "unit": "%",
                            "state": "info"})
            bars.append({"label": lbl, "frac": float(f),
                         "value": f"{f * 100:.1f}", "kind": "out"})
        s = sum(f for _, f in pairs)
        status = []
        if abs(s - 1.0) > 1e-3:
            status.append({"text": f"fracciones suman {s:.3f}",
                           "kind": "danger"})
        return {"status": status, "metrics": metrics, "bars": bars,
                "figure": None, "warnings": []}
    except Exception:
        return None


def tank_metrics(block, fs) -> Optional[dict]:
    """Estructurado de tank_text(). Misma fuente (block.S + flujos fs)."""
    try:
        eq = (block.eq_type or "").lower()
        if not ("tank" in eq or "storage" in eq):
            return None
        if block.S <= 0:
            return None
        metrics = [{"key": "cap", "label": "Capacidad",
                    "value": f"{block.S:.1f}", "unit": "m³", "state": "info"}]
        if fs is not None:
            ins = [s for s in fs.streams.values()
                   if s.dst == block.id and s.mass_flow > 0]
            outs = [s for s in fs.streams.values()
                    if s.src == block.id and s.mass_flow > 0]
            flow = max([s.mass_flow for s in (ins or outs)], default=0)
            if flow > 0:
                m3_h = (flow * 1000.0 / 1000.0) / 8760.0
                if m3_h > 0:
                    tau_h = block.S / m3_h
                    if tau_h >= 48:
                        metrics.append({"key": "tau", "label": "Residencia",
                                        "value": f"{tau_h/24:.1f}",
                                        "unit": "días", "state": "warn",
                                        "sub": "sobredim. p/ flujo actual"})
                    else:
                        metrics.append({"key": "tau", "label": "Residencia",
                                        "value": f"{tau_h:.1f}", "unit": "h",
                                        "state": "auto",
                                        "sub": "estim. ρ=1000"})
        return {"status": [], "metrics": metrics, "figure": None,
                "warnings": []}
    except Exception:
        return None


def dryer_metrics(block, fs) -> Optional[dict]:
    """Estructurado de dryer_text(). Misma fuente (feed + outs + specs)."""
    try:
        eq = (block.eq_type or "").lower()
        active = getattr(block, "dryer_active", False)
        if not active and "dryer" not in eq:
            return None
        feed = _feed_of(block, fs)
        dry, vent = _special_outs(block, fs)
        if feed is None or dry is None or vent is None:
            return None
        moist_c = getattr(block, "moisture_component", "") or "water"
        comp_in = {c: feed.mass_flow * w
                   for c, w in (feed.composition or {}).items()}
        m_moist_in = comp_in.get(moist_c, 0.0)
        x_in = m_moist_in / feed.mass_flow if feed.mass_flow > 0 else 0.0
        metrics = [
            {"key": "xin", "label": "Humedad in",
             "value": f"{x_in * 100:.1f}", "unit": "%", "state": "info",
             "sub": moist_c},
        ]
        status = []
        if active:
            x_out = float(getattr(block, "final_moisture", 0.0) or 0.0)
            metrics.append({"key": "xout", "label": "Humedad final",
                            "value": f"{x_out * 100:.1f}", "unit": "%",
                            "state": "spec"})
        else:
            if dry.mass_flow <= 0 and vent.mass_flow <= 0:
                return None
            status = [{"text": "Corrientes lockeadas (modo inactivo)",
                       "kind": "warn"}]
        metrics += [
            {"key": "evap", "label": "Evaporado",
             "value": f"{vent.mass_flow:,.0f}", "unit": "tm/a",
             "state": "alert"},
            {"key": "seco", "label": "Producto seco",
             "value": f"{dry.mass_flow:,.0f}", "unit": "tm/a",
             "state": "auto"},
        ]
        return {"status": status, "metrics": metrics, "figure": None,
                "warnings": []}
    except Exception:
        return None


def crystallizer_metrics(block, fs) -> Optional[dict]:
    """Estructurado de crystallizer_text(). Misma fuente y mismos guards
    (activo → specs del solver; inactivo → corrientes lockeadas)."""
    try:
        eq = (block.eq_type or "").lower()
        active = getattr(block, "crystallizer_active", False)
        if not active and "crystallizer" not in eq:
            return None
        feed = _feed_of(block, fs)
        prod, vent = _special_outs(block, fs)
        if feed is None or prod is None or vent is None:
            return None
        if active:
            solute = (getattr(block, "solute_component", "")
                      or feed.main_component or "?")
            yield_ = float(getattr(block, "crystal_yield", 0.0) or 0.0)
            metrics = [
                {"key": "solute", "label": "Soluto", "value": solute,
                 "state": "info"},
                {"key": "yield", "label": "Yield",
                 "value": f"{yield_ * 100:.1f}", "unit": "%",
                 "state": "spec"},
                {"key": "xtal", "label": "Cristales",
                 "value": f"{prod.mass_flow:,.0f}", "unit": "tm/a",
                 "state": "auto"},
                {"key": "mother", "label": "Licor madre",
                 "value": f"{vent.mass_flow:,.0f}", "unit": "tm/a",
                 "state": "info"},
            ]
            status = []
            solubility = getattr(block, "crystallizer_solubility_kg_per_kg_solvent", None)
            if solubility is not None:
                solvent = getattr(block, "crystallizer_solvent_component", "water")
                metrics.append({"key": "solubility", "label": "Solubilidad",
                                "value": f"{solubility:g}", "unit": f"kg/kg {solvent}",
                                "state": "spec"})
                status.append({"text": "Yield sobre exceso de soluto disponible", "kind": "spec"})
        else:
            if prod.mass_flow <= 0 and vent.mass_flow <= 0:
                return None
            split = (prod.mass_flow / feed.mass_flow * 100.0
                     if feed.mass_flow > 0 else 0.0)
            metrics = [
                {"key": "feed", "label": "Feed",
                 "value": f"{feed.mass_flow:,.0f}", "unit": "tm/a",
                 "state": "info"},
                {"key": "prod", "label": "Producto",
                 "value": f"{prod.mass_flow:,.0f}", "unit": "tm/a",
                 "state": "spec", "sub": f"{split:.1f} % del feed"},
                {"key": "vent", "label": "Venteo",
                 "value": f"{vent.mass_flow:,.0f}", "unit": "tm/a",
                 "state": "info"},
            ]
            status = [{"text": "Corrientes lockeadas (modo inactivo)",
                       "kind": "warn"}]
        return {"status": status, "metrics": metrics, "figure": None,
                "warnings": []}
    except Exception:
        return None


def evaporator_metrics(block, fs) -> Optional[dict]:
    """Estructurado de evaporator_text(). Misma fuente y mismos guards
    (activo → CF declarado; inactivo → CF efectivo de corrientes)."""
    try:
        eq = (block.eq_type or "").lower()
        active = getattr(block, "evaporator_active", False)
        if not active and "evaporator" not in eq:
            return None
        feed, conc, vap = _evaporator_streams(block, fs)
        if feed is None or conc is None or vap is None:
            return None
        vol_c = getattr(block, "volatile_component", "") or "water"
        comp_in = {c: feed.mass_flow * w
                   for c, w in (feed.composition or {}).items()}
        m_nonvol = sum(m for c, m in comp_in.items() if c != vol_c)
        x_in = m_nonvol / feed.mass_flow if feed.mass_flow > 0 else 0.0
        x_out = (m_nonvol / conc.mass_flow) if conc.mass_flow > 0 else 0.0
        status = []
        if active:
            cf = float(getattr(block, "concentration_factor", 0.0) or 0.0)
            cf_metric = {"key": "cf", "label": "Factor conc.",
                         "value": f"×{cf:.2f}", "state": "spec"}
        else:
            if conc.mass_flow <= 0:
                return None
            cf_ef = feed.mass_flow / conc.mass_flow
            cf_metric = {"key": "cf", "label": "Factor conc.",
                         "value": f"×{cf_ef:.2f}", "state": "auto",
                         "sub": "efectivo (corrientes)"}
            status = [{"text": "Corrientes lockeadas (modo inactivo)",
                       "kind": "warn"}]
        metrics = [
            cf_metric,
            {"key": "solidos", "label": "Sólidos",
             "value": f"{x_in * 100:.1f} → {x_out * 100:.1f}",
             "unit": "%", "state": "info"},
            {"key": "evap", "label": "Evaporado",
             "value": f"{vap.mass_flow:,.0f}", "unit": "tm/a",
             "state": "alert", "sub": vol_c},
            {"key": "conc", "label": "Concentrado",
             "value": f"{conc.mass_flow:,.0f}", "unit": "tm/a",
             "state": "auto"},
        ]
        metrics += _evaporator_steam_metrics(block, fs)
        return {"status": status, "metrics": metrics, "figure": None,
                "warnings": []}
    except Exception:
        return None


def boiler_metrics(block, fs) -> Optional[dict]:
    """Estructurado de boiler_text(). Misma fuente."""
    try:
        eq = (block.eq_type or "").lower()
        if "boiler" not in eq:
            return None
        ins, outs = _io_streams(block, fs)
        feed = next((s for s in ins if s.mass_flow > 0), None)
        # A3.5: con purga, el vapor es el del puerto «vapor_out»
        steam = next((s for s in outs if s.mass_flow > 0
                      and (s.src_port or "") == "vapor_out"), None) \
            or next((s for s in outs if s.mass_flow > 0
                     and (s.src_port or "") != "blowdown"), None)
        if feed is None or steam is None:
            return None
        duty = float(getattr(block, "duty", 0.0) or 0.0)
        eta = float(getattr(block, "efficiency", 0.0) or 0.0)
        from flowsheet_model import SEC_PER_YEAR, TM_TO_KG
        m_kg_s = steam.mass_flow * TM_TO_KG / SEC_PER_YEAR
        metrics = [
            {"key": "vapor", "label": "Vapor",
             "value": f"{m_kg_s * 3.6:,.1f}", "unit": "t/h",
             "state": "auto", "sub": f"{steam.pressure_bar:.1f} bar"},
            {"key": "T", "label": "BFW → vapor",
             "value": f"{feed.temperature:.0f} → {steam.temperature:.0f}",
             "unit": "°C", "state": "info"},
            {"key": "duty", "label": "Duty",
             "value": f"{duty:,.0f}", "unit": "kW", "state": "orange"},
        ]
        if m_kg_s > 0 and duty > 0:
            metrics.append({"key": "esp", "label": "Específica",
                            "value": f"{duty / m_kg_s:,.0f}",
                            "unit": "kJ/kg", "state": "info"})
        if eta > 0:
            metrics.append({"key": "eta", "label": "η caldera",
                            "value": f"{eta:.2f}", "state": "spec"})
        return {"status": [], "metrics": metrics, "figure": None,
                "warnings": []}
    except Exception:
        return None


def valve_metrics(block, fs) -> Optional[dict]:
    """Estructurado de valve_text(). Misma fuente."""
    try:
        eq = (block.eq_type or "").lower()
        if "valve" not in eq:
            return None
        import safety_valve as _sv
        if _sv.is_active_psv(block):
            return None          # la PSV activa tiene su propia evidencia
        import steam_station as _ss
        if _ss.is_active_prv(block):
            return None          # la PRV activa tiene su propia evidencia (A3.4)
        ins, outs = _io_streams(block, fs)
        feed = next((s for s in ins if s.mass_flow > 0), None)
        out = next((s for s in outs if s.mass_flow > 0), None)
        if feed is None or out is None:
            return None
        P_in = float(feed.pressure_bar or 0.0)
        P_out = float(out.pressure_bar or 0.0)
        if P_in <= 0 or P_out <= 0:
            return None
        vf = float(getattr(out, "vapor_fraction", 0.0) or 0.0)
        status = [{"text": "Expansión isoentálpica", "kind": "accent"}]
        metrics = [
            {"key": "P", "label": "P",
             "value": f"{P_in:.2f} → {P_out:.2f}", "unit": "bar",
             "state": "info", "sub": f"ΔP = {P_out - P_in:+.2f}"},
            {"key": "T", "label": "T",
             "value": f"{feed.temperature:.1f} → {out.temperature:.1f}",
             "unit": "°C", "state": "info"},
            {"key": "vf", "label": "VF salida",
             "value": f"{vf:.2f}",
             "state": "danger" if vf > 0 else "auto",
             "sub": out.phase},
        ]
        # Identidad de selección (4b): C_v de Crane como métrica rica —
        # tarjeta spec a lo ancho con la ecuación citada en el sub.
        cv = _valve_cv_liquid(feed, P_in, P_out)
        if cv is not None:
            metrics.append({
                "key": "Cv", "label": "C_v (líq.)",
                "value": f"{cv:.1f}", "unit": "gpm/√psi",
                "state": "spec", "span": 3,
                "sub": ("Crane TP-410 ec. 3-16: C_v = Q[gpm]·√(SG/ΔP[psi])"
                        " · 1 gpm agua @ 1 psi ⇒ C_v = 1"),
            })
        warnings = []
        if vf > 0.0:
            warnings.append("La expansión genera flasheo (VF > 0): "
                            "considerar un tanque flash aguas abajo")
        return {"status": status, "metrics": metrics, "figure": None,
                "warnings": warnings}
    except Exception:
        return None


def mixer_metrics(block, fs) -> Optional[dict]:
    """Estructurado de mixer_text(). Misma fuente."""
    try:
        eq = (block.eq_type or "").lower()
        if "mixer" not in eq:
            return None
        ins, outs = _io_streams(block, fs)
        ins = [s for s in ins if s.mass_flow > 0]
        out = next((s for s in outs if s.mass_flow > 0), None)
        if len(ins) < 2 or out is None:
            return None
        metrics = []
        for i, s in enumerate(ins):
            metrics.append({"key": f"in{i}", "label": s.name,
                            "value": f"{s.mass_flow:,.0f}", "unit": "tm/a",
                            "state": "info",
                            "sub": f"{s.temperature:.1f} °C"})
        metrics.append({"key": "out", "label": out.name,
                        "value": f"{out.mass_flow:,.0f}", "unit": "tm/a",
                        "state": "auto",
                        "sub": f"{out.temperature:.1f} °C (mezcla)"})
        sum_in = sum(s.mass_flow for s in ins)
        rel = abs(sum_in - out.mass_flow) / sum_in if sum_in > 0 else 0.0
        status = []
        warnings = []
        if rel > 1e-3:
            warnings.append(f"Balance: Σin − out = "
                            f"{sum_in - out.mass_flow:+,.0f} tm/a")
        else:
            status.append({"text": "Σin = out ✓", "kind": "ok"})
        return {"status": status, "metrics": metrics, "figure": None,
                "warnings": warnings}
    except Exception:
        return None


def mccabe_metrics(block, fs) -> Optional[dict]:
    """Estructurado de mccabe_text(). Misma fuente (mccabe_thiele.design)."""
    try:
        if not getattr(block, "column_active", False):
            return None
        import mccabe_thiele as _mt
        d = _mt.design_from_block(block, fs)
        if d is None:
            return None
        if not d.get("feasible", True):
            return {"status": [{"text": "Specs no escalonables",
                                "kind": "danger"}],
                    "metrics": [], "figure": None,
                    "warnings": [d.get("message") or "Specs no escalonables."]}
        metrics = [
            {"key": "N", "label": f"N teór. ({d['LK']}/{d['HK']})",
             "value": f"{d['N_stages']}", "state": "spec",
             "sub": f"feed en {d['feed_stage']}"},
            {"key": "R", "label": "R", "value": f"{d['R']:.2f}",
             "state": "info",
             "sub": (f"R_min {d['R_min']:.2f}" if d.get("R_min") else None)},
            {"key": "xD", "label": "x_D", "value": f"{d['x_D']:.2f}",
             "state": "ok"},
            {"key": "xB", "label": "x_B", "value": f"{d['x_B']:.2f}",
             "state": "info"},
        ]
        sz = d.get("sizing") or {}
        if sz.get("N_real"):
            metrics.append({"key": "Nreal", "label": "Etapas reales",
                            "value": f"{sz['N_real']}", "state": "auto",
                            "sub": f"E_o={sz['E_o']:.2f}, α={sz['alpha_avg']:.2f}"})
        if sz.get("diameter_m"):
            metrics.append({"key": "diam", "label": "Ø columna",
                            "value": f"{sz['diameter_m']:.2f}", "unit": "m",
                            "state": "auto", "sub": "Souders-Brown 70%"})
        pk = d.get("packing") or {}
        if pk.get("Z_packed_m"):
            metrics.append({"key": "Zpack", "label": "Altura relleno",
                            "value": f"{pk['Z_packed_m']:.1f}", "unit": "m",
                            "state": "auto",
                            "sub": f"NTU≈{pk['NTU']:.1f}, HETP={pk['HETP_m']:.2f}"})
        return {"status": [{"text": "Columna diseñada", "kind": "ok"}],
                "metrics": metrics, "figure": "mccabe", "warnings": []}
    except Exception:
        return None


def profile_metrics(block, fs) -> Optional[dict]:
    """Estructurado de profile_text(). Misma fuente (tray_profile)."""
    try:
        if not getattr(block, "column_active", False):
            return None
        import tray_profile as _tp
        p = _tp.build_stage_profile(block, fs)
        if p is None:
            return None
        stages = p["stages"]
        if not stages:
            return {"status": [{"text": "perfil truncado", "kind": "warn"}],
                    "metrics": [], "figure": None,
                    "warnings": [p.get("message") or "perfil truncado"]}
        top = stages[0]
        bot = stages[-1]
        n_feed = int(p.get("n_feed") or 0)
        fs_stage = stages[n_feed - 1] if 1 <= n_feed <= len(stages) else None
        metrics = [
            {"key": "N", "label": f"N ({p['LK']}/{p['HK']})",
             "value": f"{p['n_stages']}", "state": "spec",
             "sub": f"feed {p['n_feed']}"},
            {"key": "top", "label": f"Tope x_{p['LK']}",
             "value": f"{top['x_LK']:.3f}", "state": "ok",
             "sub": f"T={top['T_C']:.1f}°C"},
            {"key": "bot", "label": f"Fondo x_{p['LK']}",
             "value": f"{bot['x_LK']:.3f}", "state": "info",
             "sub": f"T={bot['T_C']:.1f}°C"},
        ]
        if fs_stage:
            metrics.append({"key": "feed", "label": f"Feed x_{p['LK']}",
                            "value": f"{fs_stage['x_LK']:.3f}",
                            "state": "auto",
                            "sub": f"T={fs_stage['T_C']:.1f}°C"})
        return {"status": [{"text": p["badge"], "kind": "accent"}],
                "metrics": metrics, "figure": "profile", "warnings": []}
    except Exception:
        return None


def pump_metrics(block, fs) -> Optional[dict]:
    """Estructurado de pump_text(). Misma fuente (equipment_design.pump)."""
    try:
        eq = (block.eq_type or "").lower()
        if not ("pump" in eq or "bomba" in eq):
            return None
        import equipment_design as _ed
        ps = _ed.design_pump_for_block(block, fs)
        if ps is None:
            return None
        metrics = [
            {"key": "Q", "label": "Q", "value": f"{ps['Q_m3_h']:.2f}",
             "unit": "m³/h", "state": "info"},
            {"key": "head", "label": "Head", "value": f"{ps['head_m']:.1f}",
             "unit": "m", "state": "info"},
            {"key": "Whyd", "label": "W_hyd", "value": f"{ps['W_hyd_kW']:.2f}",
             "unit": "kW", "state": "auto"},
            {"key": "Wshaft", "label": "W_shaft",
             "value": f"{ps['W_shaft_kW']:.2f}", "unit": "kW", "state": "auto",
             "sub": f"η_h={block.efficiency:.2f}"},
            {"key": "Welec", "label": "W_elec",
             "value": f"{ps['W_elec_kW']:.2f}", "unit": "kW", "state": "orange"},
            {"key": "NPSHa", "label": "NPSHa", "value": f"{ps['NPSHa_m']:.2f}",
             "unit": "m", "state": "info"},
            {"key": "NPSHr", "label": "NPSHr est.",
             "value": f"{ps['NPSHr_m_est']:.2f}", "unit": "m", "state": "auto"},
        ]
        status = []
        gauges = []
        margin = ps.get("cavitation_margin_m")
        if margin is not None:
            metrics.append({"key": "margin", "label": "Margen cav.",
                            "value": f"{margin:.2f}", "unit": "m",
                            "state": "danger" if margin < 1.0 else "ok",
                            "flag": "⚠" if margin < 0 else None,
                            "sub": ("NPSHa − NPSHr < 0" if margin < 0
                                    else None)})
            if margin < 1.0:
                # Registro SEMÁNTICO (4b): la alerta vive en la banda de
                # encabezado con el margen — grita, pide acción.  No
                # compite con la métrica didáctica de abajo.
                status.append({"text": f"Riesgo de cavitación · margen "
                                       f"{margin:.2f} m",
                               "kind": "danger"})
        # Registro DIDÁCTICO (4b): N_s como MetricCard accent span 2 con
        # la escala de clasificación de Perry 8ª fig. 10-32 y el marcador
        # en el valor — la regla completa va en el sub (que fluye).
        ns = ps.get("Ns_us")
        if ns is not None:
            imp = ps.get("impeller_type") or ""
            metrics.append({
                "key": "Ns", "label": "N_s (US)",
                "value": f"{ns:.0f}",
                "unit": f"@ {ps.get('N_rpm', 3550):.0f} rpm",
                "state": "accent", "span": 2,
                "sub": (f"Rodete {imp} — Perry 8ª fig. 10-32"
                        if imp else "Perry 8ª fig. 10-32"),
                "scale": {"marker": float(ns), "min": 0.0, "max": 12000.0,
                          "bands": [
                              {"label": "radial", "to": 4000,
                               "kind": "cool"},
                              {"label": "mixto", "to": 9000,
                               "kind": "accent"},
                              {"label": "axial", "to": 12000,
                               "kind": "warm"},
                          ]},
            })
            if imp and "fuera de rango" in imp:
                status.append({"text": f"Rodete {imp}", "kind": "warn"})
        return {"status": status, "metrics": metrics, "gauges": gauges,
                "figure": None, "warnings": []}
    except Exception:
        return None


# Nombres de elemento (español) para la tabla de átomos (4f)
_ELEMENT_NAME = {
    "H": "Hidrógeno", "C": "Carbono", "N": "Nitrógeno", "O": "Oxígeno",
    "S": "Azufre", "Cl": "Cloro", "Na": "Sodio", "K": "Potasio",
    "Ca": "Calcio", "Mg": "Magnesio", "Si": "Silicio", "Al": "Aluminio",
    "Fe": "Hierro", "P": "Fósforo", "F": "Flúor", "Br": "Bromo",
    "I": "Yodo", "B": "Boro", "Ar": "Argón", "He": "Helio",
}

_SUBSCRIPT = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")


def _formula_subscript(name: str) -> str:
    """Fórmula del componente con dígitos en subíndice (CH4 → CH₄) para
    la lectura didáctica.  Cae al nombre si no hay fórmula en thermo_db."""
    try:
        import thermo_db as _td
        c = _td.get(name)
        f = getattr(c, "formula", "") if c is not None else ""
        if f:
            return f.translate(_SUBSCRIPT)
    except Exception:
        pass
    return name


def atom_balance_book_spec(block, fs) -> Optional[dict]:
    """Spec de «balance de átomos en pantalla» (Design ciclo 4, 4f) —
    la superficie propia del chequeo de conservación elemental que hoy
    solo vive como el chip «✓ átomos» del header.

    Reusa el motor `audit_examples_components` (misma fuente que el
    chip y el gate): reparte la masa de cada componente por fracción de
    fórmula (n_E·A_E / Σ n·A), así la suma elemental reproduce EXACTO
    la masa del componente.  Los valores se leen en base ATÓMO-MOLAR
    (kmol átomo/h) — la decisión del bundle: cuadra con la tabla
    estequiométrica y hace el «×n» exacto; el cierre es equivalente al
    de masa.  Aplica a reactores (la química conserva átomos aunque
    rompa el balance por especie).

    Devuelve None cuando el bloque no es evaluable (sin in/out, sin
    composición, o componente no-traza sin fórmula parseable) — no se
    fabrica un desbalance falso.
    """
    try:
        import audit_examples_components as _ax
        from flowsheet_model import SEC_PER_YEAR, TM_TO_KG

        if getattr(block, "auto_aux", False):
            return None
        ins = [s for s in fs.streams.values()
               if s.dst == block.id and s.src != -1 and s.dst != -1
               and s.mass_flow > 0]
        outs = [s for s in fs.streams.values()
                if s.src == block.id and s.src != -1 and s.dst != -1
                and s.mass_flow > 0]
        if not ins or not outs:
            return None

        # Masa por componente en cada lado (tm/año).
        comp_in, comp_out = {}, {}
        for s in ins:
            for c, m in _ax._stream_component_mass(s).items():
                comp_in[c] = comp_in.get(c, 0.0) + m
        for s in outs:
            for c, m in _ax._stream_component_mass(s).items():
                comp_out[c] = comp_out.get(c, 0.0) + m
        if not comp_in or not comp_out:
            return None
        block_flow = max(sum(comp_in.values()), sum(comp_out.values()))
        if block_flow <= 0:
            return None
        # Stream con masa pero sin composición → no evaluable (fabricaría
        # un desbalance falso), mismo criterio que audit_block_elements.
        for s in ins + outs:
            if not _ax._stream_component_mass(s) and \
                    s.mass_flow >= _ax.TRACE_FRAC * block_flow:
                return None

        # tm/año de elemento → kmol átomo/h.  kg/h = tm_yr·TM_TO_KG/
        # SEC_PER_YEAR·3600; kmol átomo/h = kg/h / A_E.
        def _mol(mass_el_tm_yr, A):
            return mass_el_tm_yr * TM_TO_KG / SEC_PER_YEAR * 3600.0 / A

        # Reparte un lado en {elemento: kmol/h total} y {elemento:
        # [(componente, n_E, kmol/h)]} de procedencia molecular.
        def _side(comp_masses):
            totals, prov = {}, {}
            for c, m in comp_masses.items():
                counts = _ax._formula_for(c)
                if counts is None:
                    if m >= _ax.TRACE_FRAC * block_flow:
                        return None, None       # no-traza sin fórmula
                    continue
                for el, n in counts.items():
                    A = _ax._ATOMIC_MASS[el]
                    mass_el = m * (n * A) / sum(
                        nn * _ax._ATOMIC_MASS[ee] for ee, nn in counts.items())
                    mol = _mol(mass_el, A)
                    totals[el] = totals.get(el, 0.0) + mol
                    prov.setdefault(el, []).append((c, n, mol))
            return totals, prov

        in_tot, in_prov = _side(comp_in)
        out_tot, out_prov = _side(comp_out)
        if in_tot is None or out_tot is None:
            return None

        # kmol átomo/h de referencia para la tolerancia (traza/relativa)
        flow_mol = _mol(block_flow, min(_ax._ATOMIC_MASS.values()))
        elements = []
        any_bad = False
        for el in sorted(set(in_tot) | set(out_tot)):
            mi, mo = in_tot.get(el, 0.0), out_tot.get(el, 0.0)
            # Traza (mismo criterio del motor, en base molar)
            A = _ax._ATOMIC_MASS[el]
            trace_mol = _mol(_ax.TRACE_FRAC * block_flow, A)
            if max(mi, mo) < trace_mol:
                continue
            d = abs(mi - mo)
            rel = d / max(mi, mo, 1e-9)
            closes = rel < _ax.TOL_REL
            # Crítico: Δ > 5 % del flujo del bloque (en masa, como el motor)
            crit_mol = _mol(_ax.CRIT_FRAC * block_flow, A)
            critical = (not closes) and d > crit_mol
            if not closes:
                any_bad = True

            def _mols(prov_list):
                out = []
                for c, n, mol in sorted(prov_list or [],
                                        key=lambda t: -t[2]):
                    if mol < trace_mol:
                        continue
                    out.append({"f": _formula_subscript(c),
                                "c": f"×{n}", "v": f"{mol:.2f}"})
                return out

            elements.append({
                "sym": el,
                "name": _ELEMENT_NAME.get(el, el),
                "A": f"{A:.3f}",
                "in_total": f"{mi:.2f}",
                "out_total": f"{mo:.2f}",
                "delta": f"{d:.2f}",
                "closes": closes,
                "critical": critical,
                "in_mols": _mols(in_prov.get(el)),
                "out_mols": _mols(out_prov.get(el)),
            })
        if not elements:
            return None

        rxn = None
        for rid in (getattr(block, "reactions", None) or []):
            try:
                import reactions_db as _rdb
                r = _rdb.get(rid)
                if r is not None:
                    rxn = r.name or r.id
                    break
            except Exception:
                pass
        ctx = [("Bloque", f"{block.name} · "
                f"{(block.eq_type or '').split('—')[0].strip() or 'bloque'}")]
        if rxn:
            ctx.append(("Reacción", rxn))
        ctx.append(("Base", "kmol átomo/h"))
        return {
            "kicker": "Balance de átomos · conservación elemental",
            "chip_ok": not any_bad,
            "context": ctx,
            "elements": elements,
            "note": ("Los átomos se conservan aunque haya reacción — cada "
                     "molécula se reparte en sus elementos por n_E·A_E / "
                     "Σ(n·A).  El chip «✓ átomos» del header lo resume; "
                     "esta tabla lo abre."),
            "source": ("audit_examples_components.audit_block_elements — "
                       "chequeo elemental C/H/O/N/S (tol 1 % rel · "
                       "CRÍTICO si Δ > 5 % del flujo)"),
        }
    except Exception:
        return None


def atom_balance_chip(block, fs):
    """('ok'|'bad'|'na', detalle) para el chip 'átomos' del header del
    inspector (artboard 2f.3).  Reusa la auditoría elemental C/H/O de
    audit_examples_components; 'na' cuando el bloque no es evaluable
    (sin in/out, sin composición o fórmula no parseable)."""
    try:
        import audit_examples_components as _ax
        ins = [s for s in fs.streams.values()
               if s.dst == block.id and s.src != -1 and s.mass_flow > 0]
        outs = [s for s in fs.streams.values()
                if s.src == block.id and s.dst != -1 and s.mass_flow > 0]
        if not ins or not outs or getattr(block, "auto_aux", False):
            return ("na", "sin corrientes de proceso a ambos lados")
        comp_in, comp_out = {}, {}
        for s in ins:
            for c, m in _ax._stream_component_mass(s).items():
                comp_in[c] = comp_in.get(c, 0.0) + m
        for s in outs:
            for c, m in _ax._stream_component_mass(s).items():
                comp_out[c] = comp_out.get(c, 0.0) + m
        if not comp_in or not comp_out:
            return ("na", "sin composición a ambos lados")
        block_flow = max(sum(comp_in.values()), sum(comp_out.values()))
        if block_flow <= 0:
            return ("na", "sin flujo")
        if (_ax._element_masses(comp_in, block_flow) is None
                or _ax._element_masses(comp_out, block_flow) is None):
            return ("na", "componente sin fórmula parseable")
        findings = _ax.audit_block_elements(fs, block)
        if findings:
            worst = max(findings, key=lambda f: f.get("rel_pct", 0.0))
            return ("bad", f"Desbalance de {worst.get('component', '?')}: "
                           f"Δ {worst.get('rel_pct', 0):.1f} % "
                           f"({worst.get('in', 0):g} → "
                           f"{worst.get('out', 0):g} tm/año)")
        return ("ok", "C/H/O conservados a través del bloque")
    except Exception:
        return ("na", "")


def column_duties_metrics(block) -> Optional[dict]:
    """Q_reb / Q_cond por separado (artboard 2f.1).  El solver los
    calcula (b._Q_reb_kW / b._Q_cond_kW, flowsheet_solver) y el
    inspector mostraba solo el duty agregado.  Ligados al eje de
    servicio: reboiler=caliente (orange), condensador=frío (info)."""
    try:
        qr = getattr(block, "_Q_reb_kW", None)
        qc = getattr(block, "_Q_cond_kW", None)
        if qr is None and qc is None:
            return None
        metrics = []
        if qr is not None:
            metrics.append({"key": "qreb", "label": "Q reb",
                            "value": f"{float(qr):+,.1f}", "unit": "kW",
                            "state": "alert",
                            "sub": "reboiler · calienta"})
        if qc is not None:
            metrics.append({"key": "qcond", "label": "Q cond",
                            "value": f"{float(qc):+,.1f}", "unit": "kW",
                            "state": "info",
                            "sub": "condensador · enfría"})
        if not metrics:
            return None
        status = []
        N = getattr(block, "_column_N", None)
        R = getattr(block, "_column_R", None)
        if N:
            status.append({"text": f"N = {N}", "kind": "info"})
        if R:
            status.append({"text": f"R = {float(R):.2f}", "kind": "info"})
        return {"status": status, "metrics": metrics, "figure": None,
                "warnings": []}
    except Exception:
        return None


def column_design_text(block, fs) -> Optional[str]:
    """Reporte de diseño FUG (NRTL) + Wang-Henke (MESH) de una columna.

    Portado VERBATIM del dock legacy 'Propiedades y perfiles' cuando
    murió (artboard 2f.4) — misma fuente (distillation_fug.design_column
    + b._wh_result), ahora como evidencia del Inspector.  Formato de
    planilla técnica: texto plano monoespaciado, sin HTML ni emoji."""
    try:
        eq_lower = (block.eq_type or "").lower()
        if not ("tower" in eq_lower or "column" in eq_lower
                or "destil" in eq_lower):
            return None
        ins = [s for s in fs.streams.values() if s.dst == block.id]
        outs = [s for s in fs.streams.values() if s.src == block.id]
        if not ins or not outs:
            return None
        feed = ins[0]
        if not (feed.composition and len(feed.composition) >= 2
                and len(outs) >= 2):
            return None
        dist_out = max(outs, key=lambda s: (s.composition or {}).get(
            max((feed.composition or {}).items(),
                key=lambda kv: kv[1])[0], 0.0))
        bot_out = next((s for s in outs if s is not dist_out), None)
        if not (bot_out and dist_out.composition and bot_out.composition):
            return None
        d_top = max(dist_out.composition.items(), key=lambda kv: kv[1])
        b_top = max(bot_out.composition.items(), key=lambda kv: kv[1])
        LK, HK = d_top[0], b_top[0]
        if LK == HK or LK not in feed.composition \
                or HK not in feed.composition:
            return None
        import distillation_fug as fug
        import flowsheet_solver as _fsv
        T_feed_K = feed.temperature + 273.15
        q_feed = _fsv._column_feed_q(feed, T_feed_K, 1.013)
        res = fug.design_column(
            feed_composition=feed.composition,
            F=feed.mass_flow,
            T_K=T_feed_K,
            P_bar=1.013,
            light_key=LK, heavy_key=HK,
            x_D_LK=dist_out.composition.get(LK, 0.9),
            x_B_LK=bot_out.composition.get(LK, 0.05),
            R_factor=1.3,
            q=q_feed,
            T_top_K=dist_out.temperature + 273.15,
            T_bot_K=bot_out.temperature + 273.15,
        )
        if not res:
            return None
        txt = "─ DISEÑO FUG (NRTL) ─"
        txt += f"\nLK / HK    {LK} / {HK}"
        txt += f"\nα tope     {res.get('alpha_top', 0):.2f}"
        txt += f"\nα fondo    {res.get('alpha_bot', 0):.2f}"
        txt += f"\nα promedio {res.get('alpha_avg', 0):.2f}"
        _q = res.get("q", 1.0)
        if abs(_q - 1.0) < 0.02:   _fase = "líq sat"
        elif abs(_q) < 0.02:       _fase = "vap sat"
        elif 0.0 < _q < 1.0:       _fase = "bifásico"
        elif _q > 1.0:             _fase = "líq subenfr"
        else:                      _fase = "vap sobrecalentado"
        txt += f"\nq feed     {_q:.2f}  ({_fase})"
        _ncomp = res.get("n_signif_comps", 0)
        if _ncomp >= 3:
            txt += f"\nMulticomp  {_ncomp} comp · Underwood real"
            if res.get("underwood_fallback"):
                txt += "\n⚠ Underwood mc no convergió, usado binario"
        if res.get("N_min") is not None:
            txt += f"\nN_min      {res['N_min']:.1f}  (Fenske)"
        if res.get("R_min") is not None:
            txt += f"\nR_min      {res['R_min']:.2f}  (Underwood)"
        if res.get("R") is not None:
            txt += f"\nR (1.3×min){res['R']:.2f}"
        if res.get("N") is not None:
            txt += f"\nN real     {res['N']:.1f}  (Gilliland)"
        if res.get("N_feed") is not None:
            txt += f"\nN_feed     {res['N_feed']:.1f}  (Kirkbride)"
        if res.get("Q_cond_kW") is not None:
            txt += f"\nQ_cond     {res['Q_cond_kW']:+.1f} kW"
        if res.get("Q_reb_kW") is not None:
            txt += f"\nQ_reb      {res['Q_reb_kW']:+.1f} kW"
        for w in res.get("warnings", [])[:2]:
            txt += f"\n{w[:120]}"

        # ── Bloque WANG-HENKE (MESH) ──
        wh_res = getattr(block, "_wh_result", None)
        if (getattr(block, "column_method", "fug") == "wanghenke"
                and wh_res is not None):
            Twh = wh_res.get("T_profile") or []
            Vwh = wh_res.get("V_profile") or []
            conv = wh_res.get("converged", False)
            txt += "\n\n─ WANG-HENKE (MESH) ─"
            txt += f"\nN etapas   {len(Twh)}"
            txt += f"\nEtapa feed {wh_res.get('feed_stage', '-')}"
            txt += (f"\nConvergió  {'sí' if conv else 'NO'}"
                    f" en {wh_res.get('iterations', 0)} iter")
            if Twh:
                txt += f"\nT tope     {Twh[0]-273.15:.1f} °C"
                txt += f"\nT fondo    {Twh[-1]-273.15:.1f} °C"
            if len(Vwh) >= 2:
                txt += f"\nV tope     {Vwh[1]:.2f} mol/s"
                txt += f"\nV fondo    {Vwh[-1]:.2f} mol/s"
            txt += (f"\nΔV/V_avg   {wh_res.get('V_var', 0.0)*100:.1f}%"
                    f"  (0% = MES; >5% = MESH activo)")
            if wh_res.get("Q_cond_kW") is not None:
                txt += f"\nQ_cond     {wh_res['Q_cond_kW']:+.1f} kW"
            if wh_res.get("Q_reb_kW") is not None:
                txt += f"\nQ_reb      {wh_res['Q_reb_kW']:+.1f} kW"
            be = wh_res.get("balance_err")
            if be is not None:
                txt += f"\nBalance E  {be*100:.1f}%  (cierre global)"
            if not conv:
                txt += ("\n✗ NO CONVERGIÓ — revisar N, R_factor, o "
                        "pureza objetivo")
            for w in wh_res.get("warnings", []):
                wu = w.upper()
                if "AZEOTROPO" in wu or "INALCANZABLE" in wu:
                    txt += f"\n✗ {w[:80]}"
        return txt
    except Exception:
        return None


def column_duties_text(block) -> Optional[str]:
    """Fallback texto de column_duties_metrics."""
    m = column_duties_metrics(block)
    if not m:
        return None
    lines = ["Cargas térmicas de la columna:"]
    for it in m["metrics"]:
        lines.append(f"  {it['label']}: {it['value']} {it.get('unit','')}"
                     f"  ({it.get('sub','')})")
    return "\n".join(lines)


def compressor_metrics(block, fs) -> Optional[dict]:
    """Estructurado de compressor_text(). Misma fuente (equipment_design)."""
    try:
        eq = (block.eq_type or "").lower()
        if not ("compressor" in eq or "fan" in eq or "turbin" in eq):
            return None
        import equipment_design as _ed
        cs = _ed.design_compressor_for_block(block, fs)
        if cs is None:
            # Turbina/expansor — espejo de compressor_text (Gate 1:
            # cada metric aparece textualmente en la *_text()).
            ex = _expander_case(block, fs)
            if ex is None:
                return None
            metrics = [
                {"key": "ratio_exp", "label": "Ratio P_in/P_out",
                 "value": f"{ex['ratio_exp']:.2f}", "state": "info"},
                {"key": "Tin", "label": "T entrada",
                 "value": f"{ex['T_in_C']:.1f}", "unit": "°C",
                 "state": "info"},
                {"key": "Tout", "label": "T descarga",
                 "value": f"{ex['T_out_C']:.1f}", "unit": "°C",
                 "state": "alert"},
            ]
            if ex["W_gen_kW"] > 0:
                metrics.append(
                    {"key": "Wgen", "label": "W generada",
                     "value": f"{ex['W_gen_kW']:,.1f}", "unit": "kW",
                     "state": "orange", "sub": f"η={ex['eta']:.2f}"})
            status = [{"text": "Turbina / expansor", "kind": "accent"}]
            return {"status": status, "metrics": metrics, "figure": None,
                    "warnings": []}
        metrics = [
            {"key": "ratio", "label": "Ratio P_out/P_in",
             "value": f"{cs['ratio']:.2f}", "state": "info"},
            {"key": "stages", "label": "Etapas rec.",
             "value": f"{cs['n_stages_rec']}", "state": "spec"},
            {"key": "Qin", "label": "Q_in succión",
             "value": f"{cs['Q_in_m3_h']:.1f}", "unit": "m³/h", "state": "info"},
            {"key": "head", "label": "Head espec.",
             "value": f"{cs['head_kJ_kg']:.1f}", "unit": "kJ/kg",
             "state": "auto"},
            {"key": "Tout", "label": "T descarga",
             "value": f"{cs['T_out_C']:.1f}", "unit": "°C",
             "state": "danger" if cs['T_out_C'] > 200 else "alert"},
            {"key": "Wisen", "label": "W_isen",
             "value": f"{cs['W_isen_kW']:.1f}", "unit": "kW", "state": "auto"},
            {"key": "Wact", "label": "W_actual",
             "value": f"{cs['W_act_kW']:.1f}", "unit": "kW", "state": "orange",
             "sub": f"η={cs['eta_total']:.2f}"},
        ]
        # Q_intercool como dato numérico (artboard 2f.2 — antes vivía
        # solo en un warning de texto)
        if cs.get("n_stages_rec", 1) > 1:
            metrics.insert(2, {
                "key": "qic", "label": "Q intercool",
                "value": f"{cs.get('Q_intercool_kW', 0.0):,.1f}",
                "unit": "kW", "state": "info",
                "sub": f"entre {cs['n_stages_rec']} etapas"})
        status = []
        if cs['n_stages_rec'] > 1:
            status.append({"text": f"Multietapa ×{cs['n_stages_rec']}",
                           "kind": "warn"})
        if cs['T_out_C'] > 200:
            status.append({"text": "T descarga >200°C", "kind": "danger"})
        return {"status": status, "metrics": metrics, "figure": None,
                "warnings": []}
    except Exception:
        return None


def hydraulic_breakdown_metrics(block, fs) -> Optional[dict]:
    """Estructurado de hydraulic_breakdown_text(). Misma fuente
    (_trace_downstream_itemized) → DeltaBars por elemento."""
    try:
        eq = (block.eq_type or "").lower()
        if not ("pump" in eq or "compressor" in eq or "fan" in eq
                or "bomba" in eq):
            return None
        import flowsheet_solver as _fsv
        bd = _fsv._trace_downstream_itemized(fs, block.id)
        if bd is None or not bd.get("items"):
            return None
        total = bd["total_dp_bar"]
        metrics = [{"key": "dptot", "label": "ΔP total",
                    "value": f"{total:.3f}", "unit": "bar", "state": "spec"}]
        bars = []
        for it in sorted(bd["items"], key=lambda x: -x["dp_bar"]):
            frac = (it["dp_bar"] / total) if total > 0 else 0.0
            bars.append({"label": it["detail"][:36], "frac": float(frac),
                         "value": f"{it['dp_bar']:.3f}", "kind": "out"})
        return {"status": [{"text": "ΔP cierra", "kind": "ok"}],
                "metrics": metrics, "bars": bars, "figure": None,
                "warnings": []}
    except Exception:
        return None


def mass_balance_metrics(block, fs) -> Optional[dict]:
    """Estructurado de mass_balance_text(). Misma fuente (streams fs).
    Mismos formatos numéricos (:.1f / :+.2f) → substring del texto."""
    try:
        if fs is None:
            return None
        ins, outs, u_in, u_out = _balance_sides(block, fs)
        if not ins and not outs:
            return None
        m_in = sum(s.mass_flow for s in ins)
        m_out = sum(s.mass_flow for s in outs)
        metrics = [
            {"key": "in", "label": "Σ IN", "value": f"{m_in:.1f}",
             "unit": "tm/año", "state": "info"},
            {"key": "out", "label": "Σ OUT", "value": f"{m_out:.1f}",
             "unit": "tm/año", "state": "info"},
        ]
        bars = []
        tot = max(m_in, m_out, 1e-9)
        bars.append({"label": "IN", "frac": float(m_in / tot),
                     "value": f"{m_in:.1f}", "kind": "in"})
        bars.append({"label": "OUT", "frac": float(m_out / tot),
                     "value": f"{m_out:.1f}", "kind": "out"})
        status = []
        if m_in > 0:
            err = (m_out - m_in) / m_in * 100.0
            metrics.append({"key": "dm", "label": "ΔM",
                            "value": f"{m_out - m_in:+.1f}", "unit": "tm/año",
                            "state": "ok" if abs(err) < 0.5 else "danger"})
            if abs(err) < 0.5:
                status.append({"text": "cierra", "kind": "ok"})
            else:
                status.append({"text": f"err {err:+.2f}%", "kind": "danger"})
        return {"status": status, "metrics": metrics, "bars": bars,
                "figure": None, "warnings": []}
    except Exception:
        return None


def energy_balance_metrics(block, fs) -> Optional[dict]:
    """Estructurado de energy_balance_text(). Misma fuente (_stream_enthalpy_kW).
    Mismos formatos (:.2f / :+.2f) → substring del texto."""
    try:
        if fs is None:
            return None
        import flowsheet_solver as _fsv
        ins, outs, u_in, u_out = _balance_sides(block, fs)
        if not ins and not outs:
            return None
        H_in = 0.0; H_in_n = 0
        H_out = 0.0; H_out_n = 0
        for s in ins:
            h = _fsv._stream_enthalpy_kW(s)
            if h is not None:
                H_in += h; H_in_n += 1
        for s in outs:
            h = _fsv._stream_enthalpy_kW(s)
            if h is not None:
                H_out += h; H_out_n += 1
        if H_in_n == 0 and H_out_n == 0:
            return None
        Q = float(getattr(block, "duty", 0.0) or 0.0)
        W = 0.0
        eq = (block.eq_type or "").lower()
        if "pump" in eq or "compressor" in eq or "fan" in eq or "bomba" in eq:
            try:
                import equipment_design as _ed
                if "pump" in eq or "bomba" in eq:
                    ps = _ed.design_pump_for_block(block, fs)
                    W = float(ps["W_shaft_kW"]) if ps else 0.0
                else:
                    cs = _ed.design_compressor_for_block(block, fs)
                    W = float(cs["W_act_kW"]) if cs else 0.0
            except Exception:
                pass
        Qs = _service_heat_kW(u_in, u_out)
        lhs = H_out - H_in
        err = lhs - (Q + W + Qs)
        scale = max(abs(H_in), abs(H_out), abs(Q), abs(Qs), 1.0)
        err_pct = err / scale * 100.0
        metrics = [
            {"key": "Hin", "label": "H_in", "value": f"{H_in:.2f}",
             "unit": "kW", "state": "info"},
            {"key": "Hout", "label": "H_out", "value": f"{H_out:.2f}",
             "unit": "kW", "state": "info"},
            {"key": "dH", "label": "ΔH", "value": f"{lhs:+.2f}",
             "unit": "kW", "state": "auto"},
            {"key": "Q", "label": "Q duty", "value": f"{Q:+.2f}",
             "unit": "kW", "state": "orange"},
        ]
        if abs(Qs) > 1e-6:
            metrics.append({"key": "Qs", "label": "Q servicio",
                            "value": f"{Qs:+.2f}", "unit": "kW",
                            "state": "orange"})
        if abs(W) > 1e-6:
            metrics.append({"key": "W", "label": "W_shaft",
                            "value": f"{W:+.2f}", "unit": "kW",
                            "state": "orange"})
        status = [{"text": "cierra", "kind": "ok"} if abs(err_pct) < 5.0
                  else {"text": f"err {err_pct:+.1f}%", "kind": "danger"}]
        return {"status": status, "metrics": metrics, "figure": None,
                "warnings": []}
    except Exception:
        return None


def utility_aux_metrics(block, fs) -> Optional[dict]:
    """Estructurado de utility_aux_text(). Misma fuente (streams auto_aux).
    Conservador: servicio + ṁ (mismos formatos :,.0f / :,.1f)."""
    try:
        if fs is None:
            return None
        import equipment_costs as _ec
        if (_ec.EQUIPMENT_DATA.get(block.eq_type, {}).get("categoria")
                != "Heat exchangers"):
            return None
        aux = [s for s in fs.streams.values()
               if getattr(s, "auto_aux", False)
               and (s.role or "") == "utility"
               and (s.src == block.id or s.dst == block.id)]
        if not aux:
            return None
        m_tm = max([float(s.mass_flow or 0.0) for s in aux] + [0.0])
        if m_tm <= 0:
            return None
        Tin  = next((s.temperature for s in aux if s.dst == block.id), None)
        Tout = next((s.temperature for s in aux if s.src == block.id), None)
        import equipment_ports as _ep
        proc_T = [s.temperature for s in fs.streams.values()
                  if (s.src == block.id or s.dst == block.id)
                  and not getattr(s, "auto_aux", False)
                  and (s.role or "") not in ("utility", "ambient")]
        T_avg = sum(proc_T)/len(proc_T) if proc_T else 25.0
        util_key = ""
        try:
            util_key = _ep.resolve_heat_source(block, T_avg) or ""
        except Exception:
            pass
        util = _ep.UTILITIES.get(util_key, {})
        util_name = util.get("name", util_key or "utility")
        m_kg_h = (m_tm * 1000.0) / 8760.0
        metrics = [
            {"key": "mdot", "label": "ṁ aux", "value": f"{m_kg_h:,.0f}",
             "unit": "kg/h", "state": "info",
             "sub": f"{m_tm:,.1f} tm/año"},
        ]
        if Tin is not None and Tout is not None:
            metrics.append({"key": "dT", "label": "T sup/ret",
                            "value": f"{Tin:.1f} → {Tout:.1f}", "unit": "°C",
                            "state": "alert"})
        dh_line = _steam_utility_dh(util)
        if dh_line is not None:
            dh, p = dh_line
            metrics.append({"key": "dh", "label": "Δh vapor",
                            "value": f"{dh:,.0f}", "unit": "kJ/kg",
                            "state": "info",
                            "sub": f"h_g − h_f a {p:.2f} bar a · IF97"})
        return {"status": [{"text": util_name, "kind": "accent"}],
                "metrics": metrics, "figure": None, "warnings": []}
    except Exception:
        return None
