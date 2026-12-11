// Índices del apartado «Mercado» de PROPO, a partir de las adjudicaciones publicadas (data/awards/):
//   data/mercado/empresas.json     { v, at, rows: [nif, nombre, contratos, importe, pyme, división CPV, baja‰, ofertas] }
//   data/mercado/organismos.json   { v, at, rows: [id, nombre, contratos, importe, división CPV, NUTS] }
//   data/organismos/<nn>.json      { id: Organismo }   nn = shardOfBuyer(id)
// Las fichas de empresa ya las escribe companies.mjs (data/empresas/); aquí solo va el buscador por nombre y sus cifras.
// Las personas físicas (autónomos) no aparecen: ya llegan anonimizadas y sin NIF.
import fs from 'fs';
import path from 'path';
import { A, W, PERSON, awardUrl } from '../../shared/schema.mjs';

const NIF = /^[A-HJNP-SUVW]\d{7}[0-9A-J]$/;
const readJson = (f, d) => { try { return JSON.parse(fs.readFileSync(f, 'utf8')); } catch { return d; } };
const writeJson = (f, v) => { fs.mkdirSync(path.dirname(f), { recursive: true }); fs.writeFileSync(f, JSON.stringify(v)); };

/** Nombre de organismo comparable: sin acentos, mayúsculas ni signos. */
export const buyerKey = (s) => String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z0-9ñ]+/g, ' ').trim();
/** Identificador estable de un organismo (FNV-1a de su nombre comparable, en base 36). */
export function buyerId(name) {
  let h = 0x811c9dc5; const s = buyerKey(name);
  for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 0x01000193) >>> 0; }
  return h.toString(36);
}
export const shardOfBuyer = (id) => String(parseInt(id, 36) % 64).padStart(2, '0');

const median = (xs) => { if (!xs.length) return null; const s = [...xs].sort((a, b) => a - b); const m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };
const top = (m, n) => [...m.entries()].sort((a, b) => b[1] - a[1]).slice(0, n);
const inc = (m, k, by = 1) => { if (k) m.set(k, (m.get(k) || 0) + by); };
const bajaOf = (r) => { const b = Number(r[A.budget]) || 0, a = Number(r[A.amount]) || 0; if (!(b > 0 && a > 0 && a <= b)) return null; const x = 1 - a / b; return x >= 0.0005 && x < 0.8 ? x : null; };   // sin rebaja (importe = presupuesto) suelen ser precios unitarios: no dicen cuánto se rebaja
const round = (x) => Math.round(x || 0);

export function buildMarket(dir, { log = console.log } = {}) {
  const idx = readJson(path.join(dir, 'index.json'), { awards: {} });
  const co = new Map();   // nif → cifras
  const bu = new Map();   // id → ficha en construcción
  for (const key of Object.keys(idx.awards)) {
    const p = readJson(path.join(dir, 'awards', `${key}.json`), null); if (!p) continue;
    for (const r of p.rows) {
      const amount = Number(r[A.amount]) || 0; const baja = bajaOf(r); const offers = Number(r[A.offers]) || 0;
      const ws = (r[A.winners] ?? []).map((i) => p.winners[i]).filter(Boolean);
      const share = ws.length ? amount / ws.length : 0;
      for (const w of ws) {
        const nif = String(w[W.nif] || '').toUpperCase();
        if (w[W.name] === PERSON || !NIF.test(nif)) continue;
        let c = co.get(nif);
        if (!c) { c = { n: w[W.name], s: -1, w: 0, m: 0, div: new Map(), bj: [], of: [] }; co.set(nif, c); }
        if (w[W.sme] !== -1) c.s = w[W.sme];
        c.w++; c.m += share; inc(c.div, String(r[A.cpv] || '').slice(0, 2));
        if (baja != null) c.bj.push(baja); if (offers > 0) c.of.push(offers);
      }
      const name = p.buyers[r[A.buyer]] || ''; if (!name) continue;
      const id = buyerId(name);
      let b = bu.get(id);
      if (!b) { b = { n: name, k: 0, m: 0, cpv: new Map(), div: new Map(), nuts: new Map(), win: new Map(), mo: new Map(), pr: new Map(), bj: [], of: [], sme: [0, 0], a: [] }; bu.set(id, b); }
      b.k++; b.m += amount;
      const cpv = String(r[A.cpv] || '');
      inc(b.cpv, cpv.slice(0, 4)); inc(b.div, cpv.slice(0, 2)); inc(b.nuts, String(r[A.nuts] || '').slice(0, 4)); inc(b.mo, String(r[A.date] || '').slice(0, 7)); inc(b.pr, String(r[A.proc] || ''));
      if (baja != null) b.bj.push(baja); if (offers > 0) b.of.push(offers);
      const known = ws.filter((w) => w[W.sme] !== -1); if (known.length) { b.sme[1]++; if (known.some((w) => w[W.sme] === 1)) b.sme[0]++; }
      for (const w of ws) {
        const nif = String(w[W.nif] || '').toUpperCase(); const k = w[W.name] === PERSON ? PERSON : NIF.test(nif) ? nif : w[W.name];
        const e = b.win.get(k) ?? [w[W.name], NIF.test(nif) ? nif : '', 0, 0]; e[2]++; e[3] += share; b.win.set(k, e);
      }
      b.a.push([r[A.date] || '', r[A.title] || '', amount, offers, ws.map((w) => w[W.name]).join(' · '), awardUrl(r[A.id], r[A.link]), cpv, Number(r[A.budget]) || 0]);
    }
  }
  const at = new Date().toISOString();
  const pct = (x) => (x == null ? null : Math.round(x * 1000));
  const empresas = [...co].map(([nif, c]) => [nif, c.n, c.w, round(c.m), c.s, top(c.div, 1)[0]?.[0] ?? '', pct(median(c.bj)), median(c.of)])
    .sort((a, b) => b[2] - a[2] || b[3] - a[3]);
  writeJson(path.join(dir, 'mercado', 'empresas.json'), { v: 1, at, rows: empresas });
  const organismos = []; const shards = new Map();
  for (const [id, b] of bu) {
    organismos.push([id, b.n, b.k, round(b.m), top(b.div, 1)[0]?.[0] ?? '', top(b.nuts, 1)[0]?.[0] ?? '']);
    const rec = {
      n: b.n, k: b.k, m: round(b.m), c: top(b.cpv, 8), z: top(b.nuts, 3), pr: top(b.pr, 4), mo: Object.fromEntries([...b.mo].sort()),
      w: [...b.win.values()].sort((x, y) => y[2] - x[2] || y[3] - x[3]).slice(0, 12).map((e) => [e[0], e[1], e[2], round(e[3])]),
      of: median(b.of), bj: pct(median(b.bj)), sme: b.sme[1] >= 3 ? Math.round((100 * b.sme[0]) / b.sme[1]) : null,
      a: b.a.sort((x, y) => y[0].localeCompare(x[0])).slice(0, 40),
    };
    const s = shardOfBuyer(id); if (!shards.has(s)) shards.set(s, {}); shards.get(s)[id] = rec;
  }
  organismos.sort((a, b) => b[2] - a[2] || b[3] - a[3]);
  writeJson(path.join(dir, 'mercado', 'organismos.json'), { v: 1, at, rows: organismos });
  fs.rmSync(path.join(dir, 'organismos'), { recursive: true, force: true });
  for (const [s, v] of shards) writeJson(path.join(dir, 'organismos', `${s}.json`), v);
  log(`Mercado: ${empresas.length} empresas · ${organismos.length} organismos`);
  return { empresas: empresas.length, organismos: organismos.length };
}
