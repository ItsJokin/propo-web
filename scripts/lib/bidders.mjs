// Quién se presentó a cada contrato (no solo quién ganó), de la Plataforma de Contractació Pública de Catalunya (PSCP).
// Fuente: datos abiertos de la Generalitat (analisi.transparenciacatalunya.cat, conjunto ybgg-dgi6). Cada lote evaluado
// enlaza un JSON público de la PSCP con todas las empresas presentadas: NIF, oferta económica y puntuación.
// Es la única fuente estructurada de España con los licitadores que no ganan (PLACSP y TED solo publican al ganador).
//
//   data/_licitadores.json       { v, cursor, lots: { id: Lot } }        (interno, no se publica; caché del robot)
//   data/licitadores/<nn>.json   { nif: { n, p, w, b: Bid[] } }         nn = dos cifras del NIF (publicado)
//     Bid = [fecha, título, organismo, oferta, puntos, puesto, presentadas, ganó (1 / 0 / -1 pendiente), enlace, presupuesto, ganador, oferta ganadora]
// Avanza por la fecha de actualización de cada fila (:updated_at): así también recoge cuándo se adjudica un lote ya evaluado.
import fs from 'fs';
import path from 'path';

const API = 'https://analisi.transparenciacatalunya.cat/resource/ybgg-dgi6.json';
const UA = 'PROPO-data-bot/1.0 (+https://propo.es; datos abiertos)';
const NIF = /^[A-HJNP-SUVW]\d{7}[0-9A-J]$/;
const FROM = '2026-01-01T00:00:00.000';
const readJson = (f, d) => { try { return JSON.parse(fs.readFileSync(f, 'utf8')); } catch { return d; } };
const writeJson = (f, v) => { fs.mkdirSync(path.dirname(f), { recursive: true }); fs.writeFileSync(f, JSON.stringify(v)); };
const num = (x) => { const n = Number(x); return Number.isFinite(n) ? n : 0; };
const nifOf = (s) => String(s || '').toUpperCase().replace(/[^A-Z0-9]/g, '');

async function get(url, ms = 20000) {
  const ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), ms);
  try { const r = await fetch(url, { headers: { 'User-Agent': UA, Accept: 'application/json' }, signal: ctl.signal }); if (!r.ok) throw new Error(`HTTP ${r.status}`); return await r.json(); }
  finally { clearTimeout(t); }
}

/** Empresas presentadas a un lote: [nif, nombre, oferta, puntos, pyme]. Las personas físicas no se guardan. */
function biddersOf(lot) {
  const out = [];
  for (const e of lot?.identitatEmpresa ?? []) {
    const nif = nifOf(e.identificadorEmpresa);
    if (!NIF.test(nif)) continue;   // sin NIF de empresa (persona física o extranjera): fuera
    const sme = (e.tipusEmpresaUnificat ?? []).some((t) => t.id === 748) ? 1 : (e.tipusEmpresaUnificat ?? []).some((t) => t.id === 749) ? 0 : -1;
    out.push([nif, String(e.empresa || '').replace(/[,\s]+$/, '').replace(/\s+/g, ' ').trim().slice(0, 110), num(e.ofertaEconomica), e.puntuacioTotal == null ? null : num(e.puntuacioTotal), sme]);
  }
  return out;
}

/** Lee lo nuevo o cambiado desde la última vez (como mucho `maxDocs` documentos de evaluación por ejecución). */
export async function syncBidders(dir, { maxDocs = 300, pageSize = 500, log = console.log } = {}) {
  const file = path.join(dir, '_licitadores.json');
  const st = readJson(file, null) ?? { v: 1, cursor: null, lots: {} };
  // Cursor (fecha de actualización, id de fila): muchas filas comparten la misma fecha (cargas masivas), así que se desempata por :id.
  let cursor = st.cursor && typeof st.cursor === 'object' ? st.cursor : null; let docs = 0; let lotsRead = 0; let pages = 0;
  const docCache = new Map();
  while (docs < maxDocs && pages < 10) {
    pages++;
    const where = `url_json_avaluacio IS NOT NULL AND data_publicacio_avaluacio >= '${FROM}'${cursor ? ` AND (:updated_at > '${cursor.ts}' OR (:updated_at = '${cursor.ts}' AND :id > '${cursor.id}'))` : ''}`;
    const q = `${API}?$select=:updated_at,:id,id_intern,codi_expedient,numero_lot,denominacio,descripcio_lot,nom_organ,codi_nuts,codi_cpv,data_publicacio_avaluacio,data_adjudicacio_contracte,identificacio_adjudicatari,denominacio_adjudicatari,import_adjudicacio_sense,pressupost_licitacio_sense,ofertes_rebudes,enllac_publicacio,url_json_avaluacio&$where=${encodeURIComponent(where)}&$order=:updated_at,:id&$limit=${pageSize}`;
    const rows = await get(q, 40000);
    if (!rows.length) break;
    for (let i = 0; i < rows.length && docs < maxDocs; i += 6) {
      const batch = rows.slice(i, i + 6);
      await Promise.all(batch.map(async (r) => {
        const url = r.url_json_avaluacio?.url; if (!url) return;
        let doc = docCache.get(url);
        if (!doc) { docs++; doc = get(url).catch(() => null); docCache.set(url, doc); }
        const j = await doc; if (!j) return;
        const lots = j.publicacio?.dadesPublicacioLot ?? [];
        const lot = lots.length === 1 ? lots[0] : lots.find((l) => String(l.numeroLot ?? '') === String(r.numero_lot ?? '')) ?? (r.numero_lot ? null : lots[0]);
        const bidders = biddersOf(lot); if (!bidders.length) return;
        const key = r.id_intern || `${r.codi_expedient}#${r.numero_lot || ''}`;
        st.lots[key] = {
          d: String(r.data_publicacio_avaluacio || r.data_adjudicacio_contracte || '').slice(0, 10),
          t: String(r.descripcio_lot && r.descripcio_lot !== r.denominacio ? `${r.denominacio} — ${r.descripcio_lot}` : r.denominacio || '').slice(0, 300),
          o: String(r.nom_organ || '').slice(0, 160), z: r.codi_nuts || '', c: String(r.codi_cpv || '').slice(0, 8),
          p: num(r.pressupost_licitacio_sense), u: typeof r.enllac_publicacio === 'object' ? r.enllac_publicacio?.url || '' : String(r.enllac_publicacio || ''),
          // Acuerdos marco: varios adjudicatarios separados por «||».
          w: String(r.identificacio_adjudicatari || '').split('||').map(nifOf).filter(Boolean), wn: String(r.denominacio_adjudicatari || '').split('||')[0].trim().slice(0, 110), wa: num(r.import_adjudicacio_sense),
          b: bidders,
        };
        lotsRead++;
      }));
      // El cursor solo avanza hasta la última fila procesada entera.
      const last = batch[batch.length - 1]; if (last[':updated_at'] && last[':id']) cursor = { ts: last[':updated_at'], id: last[':id'] };
    }
    if (rows.length < pageSize) break;
  }
  st.cursor = cursor;
  writeJson(file, st);
  log(`  Licitadores (PSCP Catalunya): ${lotsRead} lotes leídos (${docs} documentos) · ${Object.keys(st.lots).length} lotes guardados · al día hasta ${cursor?.ts || '—'}`);
  return { ok: true, lots: Object.keys(st.lots).length, read: lotsRead, cursor };
}

/** Publica, por empresa, las ofertas que ha presentado: cuántas, cuántas ganó y el detalle de las últimas 60. */
export function buildBidders(dir, { log = console.log } = {}) {
  const st = readJson(path.join(dir, '_licitadores.json'), null); if (!st) return 0;
  const by = new Map();
  for (const l of Object.values(st.lots)) {
    const ranked = [...l.b].filter((x) => x[3] != null).sort((a, b) => b[3] - a[3]);
    const ws = Array.isArray(l.w) ? l.w : l.w ? [l.w] : [];
    const win = ws.length ? l.b.find((x) => ws.includes(x[0])) : null;
    for (const x of l.b) {
      let c = by.get(x[0]); if (!c) { c = { n: x[1], p: 0, w: 0, b: [] }; by.set(x[0], c); }
      const won = ws.length ? (ws.includes(x[0]) ? 1 : 0) : -1;
      c.p++; if (won === 1) c.w++;
      const rank = x[3] != null ? ranked.findIndex((y) => y[0] === x[0]) + 1 : 0;
      c.b.push([l.d, l.t, l.o, x[2], x[3], rank, l.b.length, won, l.u, l.p, won === 0 ? (win?.[1] || l.wn) : '', won === 0 ? (win?.[2] || l.wa) : 0]);
    }
  }
  const shards = new Map();
  for (const [nif, c] of by) {
    c.b.sort((a, b) => b[0].localeCompare(a[0])); c.b = c.b.slice(0, 60);
    const k = nif.slice(-3, -1); if (!shards.has(k)) shards.set(k, {}); shards.get(k)[nif] = c;
  }
  fs.rmSync(path.join(dir, 'licitadores'), { recursive: true, force: true });
  for (const [k, v] of shards) writeJson(path.join(dir, 'licitadores', `${k}.json`), v);
  log(`Licitadores: ${by.size} empresas con ofertas presentadas en Cataluña`);
  return by.size;
}
