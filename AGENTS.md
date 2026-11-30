# Instrucciones para agentes (Codex, ChatGPT, Claude)

- Antes de trabajar, lee `docs/ROADMAP.md` y la última entrada de
  `docs/BITACORA.md`. El roadmap dice qué sigue y en qué orden.
- Rama base: la rama por defecto del repo (hoy
  `claude/understand-document-improve-g8xoM`; `main` está desactualizado
  hasta que Karma decida otra cosa). Trabaja en una rama propia y abre PR.
- Una tarea del roadmap = un PR chico. Pruebas en verde antes de pedir merge:
  `QT_QPA_PLATFORM=offscreen python -m pytest` más el `gate_*.py` del área,
  mirando también el código de salida del proceso.
- Cada número con fuente; cada caso clasificado según
  `docs/VERIFICACION_SOLVER_TRANSITORIO.md`. No presentes valores ajustados o
  supuestos como datos publicados.
- Al cerrar una tarea: márcala en el roadmap y agrega una línea a la bitácora,
  en el mismo PR.
- Escribe documentación y mensajes de commit en español.
