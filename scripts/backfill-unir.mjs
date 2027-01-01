#!/usr/bin/env node
// Histórico, segunda parte: une los meses leídos por backfill-leer.mjs a los datos del robot. Va de lo más nuevo a lo más antiguo y de cada
// ficha vale solo su último estado, así que un mes viejo nunca pisa a uno nuevo. Al acabar, el robot vuelve a leer desde el final del
// histórico, por si algo cambió mientras tanto, y rehace las fichas de empresa y los índices de Mercado.
//   DATA_DIR=./data IN=./historico node scripts/backfill-unir.mjs
import fs from 'fs';
import path from 'path';
import { Store } from './lib/store.mjs';
import { monthsBack } from './lib/pipeline.mjs';

const DATA_DIR = process.env.DATA_DIR || './data'; const IN = process.env.IN || './historico'; const KEEP_MONTHS = Number(process.env.KEEP_MONTHS || 24);
const store = new Store(DATA_DIR); store.minDate = monthsBack(KEEP_MONTHS);
const files = fs.readdirSync(IN).filter((f) => /^20\d\d-\d\d\.json$/.test(f)).sort().reverse();
if (!files.length) throw new Error('No hay ningún mes leído');
const before = store.meta.counts?.awards ?? 0;
const seen = new Set(); const ok = []; const newest = {}; let gone = 0;
for (const f of files) {
  const m = JSON.parse(fs.readFileSync(path.join(IN, f), 'utf8'));
  for (const [id, , awards] of m.entries.sort((a, b) => b[1].localeCompare(a[1]))) { if (seen.has(id)) continue; seen.add(id); if (!awards.length) gone++; store.replaceEntry(id, awards); }
  for (const a of m.ted) store.upsertAward(a);
  for (const k of ['p', 'a']) if (m.read[k] && !newest[k]) newest[k] = m.read[k].newest;
  if (m.read.p && m.read.a && m.read.t) ok.push(m.month); else console.log(`${m.month}: incompleto`);
  m.entries = null;
}
const dup = store.dedupeAwards(); store.prune(store.minDate);
// Desde qué mes están todos los datos: la aplicación no compara periodos que no estén enteros.
let from = ok[0] ?? ''; for (const m of ok) { const d = new Date(`${from}-01T00:00:00Z`); if (m === from) continue; d.setUTCMonth(d.getUTCMonth() - 1); if (d.toISOString().slice(0, 7) !== m) break; from = m; }
for (const [name, k] of [['placsp', 'p'], ['agregadas', 'a']]) {
  const st = store.state.feeds[name]; if (!st?.cursor || !newest[k]) continue;
  if (newest[k] < st.cursor) store.state.feeds[name] = { cursor: newest[k], at: st.at };
}
store.state.companiesAt = null;
store.save({ history: { from, at: new Date().toISOString() } });
const years = {}; for (const key of store.where?.values() ?? []) years[key.slice(3)] = (years[key.slice(3)] || 0) + 1;
console.log(`Histórico unido: ${ok.length} meses completos desde ${from}. Adjudicaciones: ${before} → ${store.meta.counts.awards} (${dup} repetidas en TED y ${gone} fichas sin ganador vistas). ${JSON.stringify(years)}`);
