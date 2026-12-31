// Lee docs/ROADMAP.md y docs/BITACORA.md y devuelve el estado de los frentes.
// Lo usan docs/tablero.html (navegador) y tests/test_tablero.py (node).
// Formato que espera: ver la regla 7 de docs/ROADMAP.md. Es tolerante a
// propósito: el roadmap lo editan varios agentes a la vez.
(function (root) {
  const ESTADO = { ' ': 'pendiente', '~': 'en curso', x: 'hecha', X: 'hecha' };
  const ORDEN = ['0', 'A', 'B', 'C', 'D', 'E']; // ritual diario del roadmap
  // 0.3, A1, A3.7, C3a. El código va al inicio de la tarea.
  const CODIGO = /^([0-9]+\.[0-9]+|[A-Z][0-9]+[a-z]?(?:\.[0-9]+)?)(?![\w.]*\w)/;
  const CODIGOS = /\b([0-9]+\.[0-9]+|[A-Z][0-9]+[a-z]?(?:\.[0-9]+)?)\b/g;
  const FECHA = /✅\s*(\d{4}-\d{2}-\d{2})/;
  // Lo que puede ir antes del código: «✅ fecha» y «(PR #N)», en cualquier
  // orden (así cierran tareas algunos PRs: «✅ 2026-12-15 (PR #161) **D3** …»).
  const PREFIJO = /^(?:\s*(?:✅\s*(?:\d{4}-\d{2}-\d{2})?|\(PR\s*#\d+\)))+\s*/;

  const limpiar = s => s
    .replace(/\*Requiere:[^*]*\*/g, '')
    .replace(/✅\s*\d{4}-\d{2}-\d{2}/g, '')
    .replace(/✅/g, '')
    .replace(/\*\*|`/g, '')
    .replace(/\s+/g, ' ')
    .trim();

  // Una viñeta es tarea si tiene casilla o si empieza con un código.
  function esTarea(l) {
    const m = l.match(/^( *)- (?:\[( |x|X|~)\] )?(.*)$/);
    if (!m) return null;
    if (m[2] === undefined && !CODIGO.test(limpiar(m[3].replace(PREFIJO, '')))) return null;
    return { sangria: m[1].length, casilla: m[2], texto: m[3] };
  }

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
      const t = esTarea(l);
      if (!t) {
        if (l.trim() === '' || /^#/.test(l)) cerrarParrafo();
        else if (!/^\s*-/.test(l)) parrafo.push(l.trim());
        continue;
      }
      cerrarParrafo();
      const sangria = t.sangria;
      let texto = t.texto;
      while (i + 1 < lineas.length) {
        const sig = lineas[i + 1];
        const ind = sig.match(/^( *)/)[1].length;
        if (sig.trim() === '' || ind <= sangria || esTarea(sig)) break;
        texto += ' ' + sig.trim();
        i++;
      }
      const padre = sangria > 0 ? [...frente.tareas].reverse().find(p => p.sangria < sangria) : null;
      // Sin «✅ fecha» ni «(PR #N)» delante: ahí empieza el código.
      const sinFecha = texto.replace(PREFIJO, '');
      let codigo = (limpiar(sinFecha).match(CODIGO) || [])[1];
      let sinCodigo = false;
      if (!codigo) {
        if (!padre) continue; // viñeta suelta con casilla y sin código: no es tarea
        codigo = `${padre.codigo}·${padre.hijas.length + 1}`;
        sinCodigo = true;
      }
      const req = (texto.match(/\*Requiere:\s*([^*]+?)\.?\*/) || [])[1];
      // Título: la negrita inicial si la hay; si no, la primera frase.
      // Si la negrita es solo el código («**D3** Revisar…»), el título es lo
      // que sigue.
      let negrita = sinFecha.match(/^\*\*([^*]+)\*\*/);
      if (negrita && limpiar(negrita[1]) === codigo) negrita = null;
      let titulo = limpiar(negrita ? negrita[1] : sinFecha);
      if (!sinCodigo) titulo = titulo.slice(codigo.length).replace(/^[\s.:—-]+/, '');
      if (!negrita) {
        const corte = titulo.slice(15).search(/[.:;]\s/);
        if (corte >= 0) titulo = titulo.slice(0, corte + 16);
        // Si el corte cayó dentro de un paréntesis, se quita el paréntesis.
        const abre = titulo.lastIndexOf('(');
        if (abre > 0 && titulo.indexOf(')', abre) < 0) titulo = titulo.slice(0, abre).trim();
      }
      titulo = titulo.replace(/[.:;]$/, '');
      if (titulo.length > 90) titulo = titulo.slice(0, 88).replace(/\s\S*$/, '') + '…';
      const fecha = (texto.match(FECHA) || [])[1] || '';
      // Estado: la casilla manda. Sin casilla (subtareas en viñeta simple),
      // ✅ = hecha. Una pendiente con «*Avance …*» cuenta como en curso.
      let estado = t.casilla !== undefined ? ESTADO[t.casilla] : (/✅/.test(texto) ? 'hecha' : 'pendiente');
      if (estado === 'pendiente' && /\*Avance\b/.test(texto)) estado = 'en curso';
      const tarea = {
        codigo,
        sinCodigo,
        frente: frente.clave,
        titulo,
        texto: limpiar(texto),
        estado,
        marcada: estado,
        fecha,
        pr: (texto.match(/PR\s*#(\d+)/) || [])[1] || '',
        requiere: req ? req.split(',').map(s => s.trim()).filter(Boolean) : [],
        padre: padre ? padre.codigo : '',
        hijas: [],
        sangria,
      };
      if (padre) padre.hijas.push(codigo);
      frente.tareas.push(tarea);
      tareas.push(tarea);
    }
    cerrarParrafo();

    const porCodigo = Object.fromEntries(tareas.map(t => [t.codigo, t]));
    // Una tarea con subtareas toma su estado de ellas. Si todas están hechas
    // pero la madre sigue sin marcar, queda en curso: le falta algo propio.
    // Si la madre está marcada hecha, la marca manda: sus hijas pendientes
    // son tareas nuevas que salieron de ella (D3 → D3.1…D3.4).
    for (const t of [...tareas].reverse()) {
      if (!t.hijas.length || t.marcada === 'hecha') continue;
      const hs = t.hijas.map(c => porCodigo[c]);
      if (hs.every(h => h.estado === 'hecha')) t.estado = t.marcada === 'hecha' ? 'hecha' : 'en curso';
      else if (hs.some(h => h.estado !== 'pendiente') || t.marcada === 'en curso') t.estado = 'en curso';
      else t.estado = 'pendiente';
    }
    // «Karma» como dependencia: espera una decisión o un ajuste suyo.
    const hecha = c => {
      if (c === 'Karma') return false;
      const x = porCodigo[c];
      return x ? x.estado === 'hecha' : true; // dependencia desconocida: no bloquea
    };
    for (const t of tareas) {
      t.faltan = t.estado === 'hecha' ? [] : t.requiere.filter(c => !hecha(c));
      t.lista = t.estado === 'pendiente' && t.faltan.length === 0;
      t.desbloquea = tareas.filter(o => o.requiere.includes(t.codigo)).map(o => o.codigo);
    }
    // Se cuentan las hojas, la madre marcada hecha (su trabajo propio) y la
    // madre a la que solo le falta lo suyo.
    const cuenta = ts => ts.filter(t => !t.hijas.length || t.marcada === 'hecha' ||
      t.hijas.every(c => porCodigo[c].estado === 'hecha'));
    const resumen = ts => {
      const h = cuenta(ts);
      const n = e => h.filter(t => t.estado === e).length;
      return {
        total: h.length,
        hechas: n('hecha'),
        enCurso: n('en curso'),
        pendientes: n('pendiente'),
        esperanKarma: h.filter(t => t.faltan.includes('Karma')).length,
        porcentaje: h.length ? Math.round((100 * n('hecha')) / h.length) : 0,
      };
    };
    for (const f of frentes) {
      Object.assign(f, resumen(f.tareas));
      f.siguiente = (cuenta(f.tareas).find(t => t.estado === 'en curso') ||
        cuenta(f.tareas).find(t => t.lista) || {}).codigo || '';
    }
    frentes.sort((a, b) => ORDEN.indexOf(a.clave) - ORDEN.indexOf(b.clave));
    let siguiente = '';
    for (const f of frentes) {
      const s = cuenta(f.tareas).find(t => t.lista);
      if (s) { siguiente = s.codigo; break; }
    }
    return { frentes, tareas, preguntas, global: resumen(tareas), siguiente };
  }

  // Códigos citados en la tarea de una línea de bitácora. «B1–B8» se
  // expande; «§4.3» es una sección de un documento, no una tarea.
  function codigosDe(txt) {
    const t = txt.replace(/§\s*[0-9.]+/g, '').replace(
      /\b([A-Z])([0-9]+)\s*[–-]\s*\1?([0-9]+)\b/g,
      (_, l, a, b) => +b > +a && +b - +a < 30
        ? Array.from({length: +b - +a + 1}, (_, k) => l + (+a + k)).join(' ') : _);
    return [...new Set([...t.matchAll(CODIGOS)].map(x => x[1]))];
  }

  // Formato: «- fecha · tarea · PR o rama · resultado · pendiente: …», en
  // una o varias líneas (las siguientes con sangría).
  function parseBitacora(md) {
    const out = [];
    const lineas = md.replace(/\r/g, '').split('\n');
    for (let i = 0; i < lineas.length; i++) {
      const m = lineas[i].match(/^- (\d{4}-\d{2}-\d{2}) · (.*)$/);
      if (!m) continue;
      let txt = m[2];
      while (i + 1 < lineas.length && /^ {2,}\S/.test(lineas[i + 1])) txt += ' ' + lineas[++i].trim();
      const partes = txt.split(/\s+·\s+|\s+·$/).map(s => s.trim()).filter(Boolean);
      let pendiente = '';
      if (partes.length > 3 && /^pendiente\b/i.test(partes[partes.length - 1])) {
        pendiente = partes.pop().replace(/^pendiente\s*:?\s*/i, '');
      }
      const tarea = partes[0] || '';
      out.push({
        fecha: m[1],
        tarea,
        pr: partes[1] || '',
        detalle: partes.slice(2).join(' · '),
        pendiente,
        codigos: codigosDe(tarea),
      });
    }
    // Lo más nuevo primero; a igual fecha, la línea agregada después.
    return out.reverse().sort((a, b) => b.fecha.localeCompare(a.fecha));
  }

  const api = { parseRoadmap, parseBitacora };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.TableroParser = api;
})(typeof window !== 'undefined' ? window : globalThis);
