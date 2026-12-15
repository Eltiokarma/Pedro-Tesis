// Lee docs/ROADMAP.md y docs/BITACORA.md y devuelve el estado de los frentes.
// Lo usan docs/tablero.html (navegador) y tests/test_tablero.py (node).
// Formato que espera: ver la regla 5 de docs/ROADMAP.md.
(function (root) {
  const ESTADO = { ' ': 'pendiente', '~': 'en curso', x: 'hecha', X: 'hecha' };
  const ORDEN = ['0', 'A', 'B', 'C', 'D']; // ritual diario del roadmap

  const limpiar = s => s
    .replace(/\*Requiere:[^*]*\*/g, '')
    .replace(/✅\s*\d{4}-\d{2}-\d{2}/g, '')
    .replace(/\*\*|`/g, '')
    .replace(/\s+/g, ' ')
    .trim();

  function parseRoadmap(md) {
    const lineas = md.replace(/\r/g, '').split('\n');
    const frentes = [];
    const tareas = [];
    const preguntas = [];
    let frente = null, seccion = '', enAbiertas = false, parrafo = [];

    const cerrarParrafo = () => {
      if (frente && !frente.descripcion && parrafo.length) {
        const txt = limpiar(parrafo.join(' '));
        if (txt && !txt.startsWith('#')) frente.descripcion = txt;
      }
      parrafo = [];
    };

    for (let i = 0; i < lineas.length; i++) {
      const l = lineas[i];
      const h = l.match(/^## +\d+\. +(.*)$/);
      if (h) {
        cerrarParrafo();
        seccion = h[1];
        enAbiertas = false;
        const f = seccion.match(/^(Fase 0|Frente ([A-Z]))\s*[—-]\s*(.*)$/);
        if (f) {
          const nombre = f[3].replace(/\s*\(([^)]*)\)\s*$/, '');
          const nota = (f[3].match(/\(([^)]*)\)\s*$/) || [])[1] || '';
          frente = { clave: f[2] || '0', nombre, nota, descripcion: '', tareas: [] };
          frentes.push(frente);
        } else frente = null;
        continue;
      }
      if (/^Preguntas abiertas/.test(seccion)) {
        if (/^Siguen abiertas/.test(l)) enAbiertas = true;
        const b = l.match(/^- (.*)$/);
        if (enAbiertas && b) {
          let txt = b[1];
          while (i + 1 < lineas.length && /^ {2,}\S/.test(lineas[i + 1])) txt += ' ' + lineas[++i].trim();
          preguntas.push(limpiar(txt));
        }
        continue;
      }
      if (!frente) continue;
      const t = l.match(/^( *)- \[( |x|X|~)\] (.*)$/);
      if (!t) {
        if (l.trim() === '' || /^#/.test(l)) cerrarParrafo();
        else if (!/^\s*-/.test(l)) parrafo.push(l.trim());
        continue;
      }
      cerrarParrafo();
      const sangria = t[1].length;
      let texto = t[3];
      while (i + 1 < lineas.length) {
        const sig = lineas[i + 1];
        const ind = sig.match(/^( *)/)[1].length;
        if (sig.trim() === '' || ind <= sangria || /^ *- \[( |x|X|~)\] /.test(sig)) break;
        texto += ' ' + sig.trim();
        i++;
      }
      const codigo = (limpiar(texto).match(/^([0-9]+\.[0-9]+|[A-Z][0-9]+(?:\.[0-9]+)?)\b/) || [])[1];
      if (!codigo) continue;
      const req = (texto.match(/\*Requiere:\s*([^*]+?)\.?\*/) || [])[1];
      // Título: la negrita inicial si la hay; si no, la primera frase.
      const sinFecha = texto.replace(/^✅\s*\d{4}-\d{2}-\d{2}\s*/, '');
      const negrita = sinFecha.match(/^\*\*([^*]+)\*\*/);
      let titulo = limpiar(negrita ? negrita[1] : texto).slice(codigo.length).replace(/^[\s.:—-]+/, '');
      if (!negrita) {
        const corte = titulo.slice(15).search(/[.:;]\s/);
        if (corte >= 0) titulo = titulo.slice(0, corte + 16);
      }
      titulo = titulo.replace(/[.:;]$/, '');
      if (titulo.length > 90) titulo = titulo.slice(0, 88).replace(/\s\S*$/, '') + '…';
      const tarea = {
        codigo,
        frente: frente.clave,
        titulo,
        texto: limpiar(texto),
        estado: ESTADO[t[2]],
        fecha: (texto.match(/✅\s*(\d{4}-\d{2}-\d{2})/) || [])[1] || '',
        pr: (texto.match(/#(\d+)/) || [])[1] || '',
        requiere: req ? req.split(',').map(s => s.trim()).filter(Boolean) : [],
        padre: '',
        hijas: [],
        sangria,
      };
      if (sangria > 0) {
        const padre = [...frente.tareas].reverse().find(p => p.sangria < sangria);
        if (padre) { tarea.padre = padre.codigo; padre.hijas.push(codigo); }
      }
      frente.tareas.push(tarea);
      tareas.push(tarea);
    }
    cerrarParrafo();

    const porCodigo = Object.fromEntries(tareas.map(t => [t.codigo, t]));
    // Una tarea con subtareas toma su estado de ellas.
    for (const t of tareas) {
      if (!t.hijas.length) continue;
      const hs = t.hijas.map(c => porCodigo[c]);
      if (hs.every(h => h.estado === 'hecha')) t.estado = 'hecha';
      else if (hs.some(h => h.estado !== 'pendiente')) t.estado = 'en curso';
      else t.estado = 'pendiente';
    }
    const hecha = c => {
      const t = porCodigo[c];
      return t ? t.estado === 'hecha' : true; // dependencia desconocida: no bloquea
    };
    for (const t of tareas) {
      t.faltan = t.requiere.filter(c => !hecha(c));
      t.lista = t.estado === 'pendiente' && t.faltan.length === 0;
      t.desbloquea = tareas.filter(o => o.requiere.includes(t.codigo)).map(o => o.codigo);
    }
    const hojas = ts => ts.filter(t => !t.hijas.length);
    const resumen = ts => {
      const h = hojas(ts);
      const n = e => h.filter(t => t.estado === e).length;
      return {
        total: h.length,
        hechas: n('hecha'),
        enCurso: n('en curso'),
        pendientes: n('pendiente'),
        porcentaje: h.length ? Math.round((100 * n('hecha')) / h.length) : 0,
      };
    };
    for (const f of frentes) {
      Object.assign(f, resumen(f.tareas));
      f.siguiente = (hojas(f.tareas).find(t => t.estado === 'en curso') ||
        hojas(f.tareas).find(t => t.lista) || {}).codigo || '';
    }
    frentes.sort((a, b) => ORDEN.indexOf(a.clave) - ORDEN.indexOf(b.clave));
    let siguiente = '';
    for (const f of frentes) {
      const s = hojas(f.tareas).find(t => t.lista);
      if (s) { siguiente = s.codigo; break; }
    }
    return { frentes, tareas, preguntas, global: resumen(tareas), siguiente };
  }

  function parseBitacora(md) {
    const out = [];
    const lineas = md.replace(/\r/g, '').split('\n');
    for (let i = 0; i < lineas.length; i++) {
      const m = lineas[i].match(/^- (\d{4}-\d{2}-\d{2}) · (.*)$/);
      if (!m) continue;
      let txt = m[2];
      while (i + 1 < lineas.length && /^ {2,}\S/.test(lineas[i + 1])) txt += ' ' + lineas[++i].trim();
      const partes = txt.split(' · ');
      out.push({ fecha: m[1], tarea: partes[0] || '', pr: partes[1] || '', detalle: partes.slice(2).join(' · ') });
    }
    return out.sort((a, b) => b.fecha.localeCompare(a.fecha));
  }

  const api = { parseRoadmap, parseBitacora };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.TableroParser = api;
})(typeof window !== 'undefined' ? window : globalThis);
