# Instrucciones para agentes (Codex, ChatGPT, Claude)

- Antes de trabajar, lee `docs/ROADMAP.md` y la última entrada de
  `docs/BITACORA.md`. El roadmap dice qué sigue y en qué orden.
- Rama base: `main`. En GitHub la rama por defecto todavía es
  `claude/understand-document-improve-g8xoM` hasta que Karma la cambie
  (tarea 0.3 del roadmap): abre los PR contra `main` a mano. Trabaja en una
  rama propia y abre PR.
- El repo se llama `Pedro-Tesis` por historia: no es una tesis, es un
  simulador industrial.
- Una tarea del roadmap = un PR chico. Pruebas en verde antes de pedir merge:
  `QT_QPA_PLATFORM=offscreen python -m pytest` más el `gate_*.py` del área,
  mirando también el código de salida del proceso.
- Cada número con fuente; cada caso clasificado según
  `docs/VERIFICACION_SOLVER_TRANSITORIO.md`. No presentes valores ajustados o
  supuestos como datos publicados.
- Al cerrar una tarea: márcala en el roadmap y agrega una línea a la bitácora,
  en el mismo PR.
- Escribe documentación y mensajes de commit en español.
- `CLAUDE.md` solo apunta aquí: las reglas viven en este archivo para que
  todos los agentes lean las mismas.
- `docs/tablero.html` muestra el avance leyendo el roadmap y la bitácora; no
  se edita a mano. Respeta el formato de tareas de la regla 7 del roadmap
  (`tests/test_tablero.py` lo vigila).
