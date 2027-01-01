// Pasos del robot: leer el feed de la Plataforma (incremental), TED (licitaciones abiertas y adjudicaciones)
// y cruzar duplicados. Cada fuente falla por separado: si una no responde, las demás siguen y la web lo indica.
import { T } from '../../shared/schema.mjs';
import { splitFeed, parseEntry, tenderRow, awardRows } from './codice.mjs';
import { tedSearch, tedTenderRow, tedAward, openTendersQuery, awardsQuery, TENDER_FIELDS, AWARD_FIELDS } from './ted.mjs';

export const FEEDS = {
  placsp: { prefix: 'p', label: 'Plataforma de Contratación del Sector Público', url: 'https://contrataciondelestado.es/sindicacion/sindicacion_643/licitacionesPerfilesContratanteCompleto3.atom' },
  agregadas: { prefix: 'a', label: 'Plataformas autonómicas agregadas', url: 'https://contrataciondelestado.es/sindicacion/sindicacion_1044/PlataformasAgregadasSinMenores.atom' },
};
const UA = 'PROPO-data-bot/1.0 (+https://github.com; datos abiertos de contratación pública)';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
export const today = () => new Date().toISOString().slice(0, 10);

/** Descarga un fichero del feed. Con `cond` (etag / lastModified) devuelve null si no ha cambiado (HTTP 304).
 *  `until`: a partir de esa hora ya no se insiste. El 22-dic-2026 la Plataforma tardaba minutos en dar cada fichero y la web nueva esperó
 *  más de un cuarto de hora detrás de los datos: lo que no se ha leído se lee en la vuelta siguiente. */
async function getText(url, fetchImpl, cond = null, until = Infinity, tries = 3) {
  let last;
  const headers = { 'User-Agent': UA, Accept: 'application/atom+xml, application/xml, */*' };
  if (cond?.etag) headers['If-None-Match'] = cond.etag;
  if (cond?.lastModified) headers['If-Modified-Since'] = cond.lastModified;
  for (let i = 0; i < tries; i++) {
    const left = until - Date.now(); if (left < 1000) throw new Error('la fuente va muy lenta; se sigue en la próxima vuelta');
    try {
      const r = await fetchImpl(url, { headers, signal: AbortSignal.timeout(Math.min(180000, left)) });
      if (r.status === 304) return null;
      if (r.ok) { if (cond) { cond.etag = r.headers?.get?.('etag') || ''; cond.lastModified = r.headers?.get?.('last-modified') || ''; } return await r.text(); }
      last = new Error(`HTTP ${r.status}`);
      if (r.status === 404) break;
    } catch (e) { last = e; }
    await sleep(Math.max(0, Math.min(3000 * (i + 1), until - Date.now())));
  }
  throw last;
}

/** Aplica una entrada ya interpretada al almacén. */
export function applyEntry(store, p, prefix, day) {
  const id = `${prefix}:${p.id}`;
  const row = tenderRow(p, prefix, day);
  if (row) store.upsertTender(row); else store.removeTender(id);
  // Con resultado pero sin ganador (desierto, renuncia), lo que hubiera de antes se retira. Sin ningún resultado no se toca nada.
  if (p.results.length) store.replaceEntry(id, awardRows(p, prefix));
}

/**
 * Lee un feed desde el fichero más reciente hacia atrás hasta alcanzar lo ya procesado.
 * `maxFiles` limita el trabajo de una ejecución; `firstRunFiles` es cuánto histórico trae la primera vez; `budgetMs`, lo que se espera
 * como mucho por la fuente entera (la primera vez no hay tope).
 *
 * Si no da tiempo a llegar, se guarda lo leído y por dónde iba (`holes`: desde qué fichero y hasta qué fecha falta), y la vuelta siguiente
 * sigue ahí. La Plataforma no publicó nada del 14 al 22 de diciembre de 2026 y volvió muy lenta: con ocho días por leer y cinco minutos por
 * vuelta, empezar siempre de cero era no ponerse al día nunca. `seen` recuerda lo ya aplicado para que un estado antiguo no pise al nuevo.
 */
export async function syncFeed(store, name, { fetchImpl = fetch, maxFiles = 40, firstRunFiles = 20, budgetMs = 5 * 60e3, log = console.log } = {}) {
  const feed = FEEDS[name]; const st = store.state.feeds[name] || {};
  const cursor = st.cursor || ''; const until = cursor ? Date.now() + budgetMs : Infinity;
  const limit = cursor ? maxFiles : firstRunFiles;
  let files = 0; let entries = 0; let newest = cursor; let slow = null;
  const cond = { etag: st.etag || '', lastModified: st.lastModified || '' }; const seen = { ...(st.seen || {}) }; const holes = (st.holes || []).map((h) => ({ ...h }));
  const day = today();
  /** Lee desde `from` hacia atrás hasta `to`. Devuelve desde dónde falta por leer, o null si ha llegado. */
  const walk = async (from, to, head) => {
    const pending = []; const deleted = []; let url = from; let reached = false;
    while (url && files < limit) {
      let xml; try { xml = await getText(url, fetchImpl, head && url === from ? cond : null, until); } catch (e) { if (!files) throw e; slow = e; break; }
      if (xml == null) return null;   // sin cambios desde la última lectura
      const f = splitFeed(xml); files++;
      let older = 0;
      for (const e of f.entries) {
        const p = parseEntry(e);
        if (!p.id || !p.updated) continue;
        if (to && p.updated <= to) { older++; continue; }
        pending.push(p);
        if (p.updated > newest) newest = p.updated;
      }
      deleted.push(...f.deleted);
      log(`  ${name}: fichero ${files} — ${f.entries.length} entradas, ${f.entries.length - older} nuevas`);
      if (to && older > 0) { reached = true; break; }
      url = f.next;
    }
    pending.sort((a, b) => a.updated.localeCompare(b.updated));
    for (const p of pending) { if (seen[p.id] >= p.updated) continue; applyEntry(store, p, feed.prefix, day); seen[p.id] = p.updated; entries++; }
    for (const id of deleted) { if (!head && seen[id]) continue; store.removeTender(`${feed.prefix}:${id}`); seen[id] = newest; }
    return !reached && to && url ? { next: url, until: to } : null;
  };
  // Primero lo más nuevo y después lo que quedó a medias, de más a menos reciente.
  const left = await walk(feed.url, cursor, true); const todo = [...(left ? [left] : []), ...holes]; const still = [];
  if (!files && todo.length) log(`  ${name}: sin cambios desde la última lectura; se sigue con lo que faltaba`); else if (!files) log(`  ${name}: sin cambios desde la última lectura`);
  for (const h of todo) {
    if (h === left || slow || files >= limit) { still.push(h); continue; }
    let rest; try { rest = await walk(h.next, h.until, false); } catch (e) { slow = e; rest = h; }   // no ha dado tiempo ni a un fichero
    if (rest) still.push(rest);
  }
  store.state.feeds[name] = { cursor: newest, at: new Date().toISOString(), etag: cond.etag, lastModified: cond.lastModified, ...(still.length ? { holes: still, seen } : {}) };
  if (still.length) log(`  ${name}: falta lo publicado desde ${still[still.length - 1].until}; se sigue en la próxima vuelta`);
  return { ok: true, at: new Date().toISOString(), files, entries, gap: false, feedUpdatedTo: newest, ...(still.length ? { behindFrom: still[still.length - 1].until } : {}) };
}

/** Sustituye las licitaciones abiertas de TED por la lista actual. */
export async function syncTedTenders(store, { fetchImpl = fetch, log = console.log } = {}) {
  const day = today();
  const notices = await tedSearch(openTendersQuery(day.replace(/-/g, '')), TENDER_FIELDS, { fetchImpl, log });
  const rows = notices.map((n) => tedTenderRow(n, day)).filter(Boolean);
  if (rows.length < 50) throw new Error(`TED devolvió solo ${rows.length} licitaciones; no se sustituye la lista`);
  store.replaceTenders('t:', rows);
  store.state.ted.tendersAt = new Date().toISOString();
  return { ok: true, at: store.state.ted.tendersAt, count: rows.length };
}

/** Adjudicaciones publicadas en TED entre dos fechas (AAAAMMDD). */
export async function syncTedAwards(store, from, to, { fetchImpl = fetch, log = console.log } = {}) {
  const notices = await tedSearch(awardsQuery(from, to), AWARD_FIELDS, { fetchImpl, log });
  let n = 0;
  for (const x of notices) { const a = tedAward(x); if (a) { store.upsertAward(a); n++; } }
  return n;
}

/**
 * Una licitación por encima del umbral europeo sale en TED y en la Plataforma. Nos quedamos con la fila de la
 * Plataforma (trae pliegos, criterios y presupuesto) y quitamos la de TED con el mismo n.º de expediente y órgano.
 */
export function dedupeTenders(store) {
  const norm = (s) => String(s || '').toLowerCase().replace(/[^a-z0-9]/g, '');
  const seen = new Set();
  for (const r of store.tenders.values()) if (!r[T.id].startsWith('t:') && r[T.ref] && norm(r[T.ref]).length >= 5) seen.add(norm(r[T.ref]) + '|' + r[T.deadline].slice(0, 10));
  let removed = 0;
  for (const [id, r] of store.tenders) if (id.startsWith('t:') && r[T.ref] && seen.has(norm(r[T.ref]) + '|' + r[T.deadline].slice(0, 10))) { store.tenders.delete(id); removed++; }
  if (removed) store.tendersChanged = true;
  return removed;
}

export const ymd = (d) => d.toISOString().slice(0, 10).replace(/-/g, '');
export const monthsBack = (n) => { const d = new Date(); d.setUTCMonth(d.getUTCMonth() - n); return d.toISOString().slice(0, 10); };
