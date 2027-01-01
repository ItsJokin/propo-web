#!/usr/bin/env node
// Robot de datos de PROPO. Se ejecuta cada pocos minutos (GitHub Actions) y deja en DATA_DIR los datos
// que lee la web: licitaciones abiertas y adjudicaciones de la Plataforma de Contratación del Sector Público,
// de las plataformas autonómicas agregadas y de TED. Incremental: solo lee lo publicado desde la última vez.
//
//   node scripts/update-data.mjs            ejecución normal
//   DATA_DIR=./data SOURCES=placsp,ted ...  variables opcionales (ver abajo)
import fs from 'fs';
import { Store } from './lib/store.mjs';
import { FEEDS, syncFeed, syncTedTenders, syncTedAwards, dedupeTenders, today, ymd, monthsBack } from './lib/pipeline.mjs';
import { syncBorme, buildCompanies } from './lib/companies.mjs';
import { buildMarket } from './lib/market.mjs';
import { syncBidders, buildBidders } from './lib/bidders.mjs';

const DATA_DIR = process.env.DATA_DIR || './data';
const SOURCES = (process.env.SOURCES || 'placsp,agregadas,ted,borme,licitadores').split(',').map((s) => s.trim());
const MAX_FILES = Number(process.env.MAX_FILES || 40);            // tope de ficheros del feed por ejecución
const FIRST_RUN_FILES = Number(process.env.FIRST_RUN_FILES || 20); // histórico que trae la primera ejecución
const TED_TENDERS_EVERY_H = Number(process.env.TED_TENDERS_EVERY_H || 3);
const TED_AWARDS_EVERY_H = Number(process.env.TED_AWARDS_EVERY_H || 12);
const KEEP_MONTHS = Number(process.env.KEEP_MONTHS || 24);
const COMPANIES_EVERY_H = Number(process.env.COMPANIES_EVERY_H || 3);   // fichas de empresa por NIF (data/empresas/)
const BORME_BACK_DAYS = Number(process.env.BORME_BACK_DAYS || 4);       // días antiguos del BORME por ejecución

// Con una web nueva sin publicar no se espera a una fuente lenta: un minuto cada una, y lo que falte, en la pasada siguiente.
// Si a una le quedan días por leer, diez minutos: lo que no llegue se guarda y se sigue en la vuelta siguiente.
const feedBudget = (name) => (process.env.WEB_PENDIENTE === 'true' ? { budgetMs: 60e3 } : store.state.feeds[name]?.holes?.length ? { budgetMs: 600e3 } : {});

const hoursSince = (iso) => iso ? (Date.now() - new Date(iso).getTime()) / 36e5 : Infinity;
const log = (...a) => console.log(...a);
const store = new Store(DATA_DIR); store.minDate = monthsBack(KEEP_MONTHS);
const sources = { ...(store.meta.sources || {}) };
let tedAwards = false;
const TED_RULES = 2;   // súbelo al cambiar cómo se interpreta una adjudicación de TED (tedAward)

for (const name of Object.keys(FEEDS)) {
  if (!SOURCES.includes(name)) continue;
  try {
    log(`→ ${FEEDS[name].label}`);
    sources[name] = { label: FEEDS[name].label, ...(await syncFeed(store, name, { maxFiles: MAX_FILES, firstRunFiles: FIRST_RUN_FILES, ...feedBudget(name), log })) };
  } catch (e) {
    log(`  ✗ ${name}: ${e.message}`);
    sources[name] = { ...(sources[name] || {}), label: FEEDS[name].label, ok: false, error: String(e.message).slice(0, 200), failedAt: new Date().toISOString() };
  }
}

if (SOURCES.includes('ted')) {
  const label = 'TED (Diario Oficial de la UE)';
  try {
    if (hoursSince(store.state.ted.tendersAt) >= TED_TENDERS_EVERY_H) {
      log('→ TED: licitaciones abiertas');
      sources.ted = { label, ...(await syncTedTenders(store, { log })) };
    }
    if (hoursSince(store.state.ted.awardsAt) >= TED_AWARDS_EVERY_H || store.state.ted.rules !== TED_RULES) {
      log('→ TED: adjudicaciones recientes');
      // Lo normal son los últimos 45 días. Si cambian las reglas con las que se leen (TED_RULES), se releen todos los meses guardados, uno a uno.
      let n = 0; const all = store.state.ted.rules !== TED_RULES;
      for (let i = all ? KEEP_MONTHS : 0; i >= 0; i--) {
        const from = new Date(); const to = new Date();
        if (all) { from.setUTCDate(1); from.setUTCMonth(from.getUTCMonth() - i); to.setTime(from.getTime()); to.setUTCMonth(to.getUTCMonth() + 1); to.setUTCDate(0); } else from.setUTCDate(from.getUTCDate() - 45);
        n += await syncTedAwards(store, ymd(from), ymd(to), { log });
      }
      store.state.ted.rules = TED_RULES;
      store.state.ted.awardsAt = new Date().toISOString(); tedAwards = true;
      sources.ted = { ...(sources.ted || { label }), ok: true, awardsAt: store.state.ted.awardsAt, awardsRead: n };
    }
  } catch (e) {
    log(`  ✗ TED: ${e.message}`);
    sources.ted = { ...(sources.ted || {}), label, ok: false, error: String(e.message).slice(0, 200), failedAt: new Date().toISOString() };
  }
}

store.pruneTenders(today());
const dup = dedupeTenders(store);
store.prune(monthsBack(KEEP_MONTHS));
// Cada tres horas (antes de rehacer las fichas) o cuando TED trae adjudicaciones: repasarlas todas en cada vuelta no hace falta.
if (tedAwards || hoursSince(store.state.companiesAt) >= COMPANIES_EVERY_H) log(`Adjudicaciones repetidas en TED retiradas: ${store.dedupeAwards()}`);
// BORME (Registro Mercantil) y fichas de empresa por NIF. Fallan por separado: no frenan las licitaciones.
if (SOURCES.includes('borme')) {
  const label = 'BORME (Registro Mercantil)';
  try {
    log('→ BORME');
    sources.borme = { label, ...(await syncBorme(DATA_DIR, { backDays: BORME_BACK_DAYS, log })), at: new Date().toISOString() };
  } catch (e) {
    log(`  ✗ BORME: ${e.message}`);
    sources.borme = { ...(sources.borme || {}), label, ok: false, error: String(e.message).slice(0, 200), failedAt: new Date().toISOString() };
  }
}
// Licitadores de Cataluña (quién se presentó, no solo quién ganó). Falla por separado: no frena lo demás.
let bidders = false;
if (SOURCES.includes('licitadores')) {
  const label = 'Licitadores (Plataforma de Contractació Pública de Catalunya)';
  try {
    log('→ Licitadores de Cataluña');
    const r = await syncBidders(DATA_DIR, { maxDocs: Number(process.env.BIDDERS_DOCS || 300), log });
    sources.licitadores = { label, ...r, at: new Date().toISOString() };
    if (r.read) { buildBidders(DATA_DIR, { log }); bidders = true; }
  } catch (e) {
    log(`  ✗ Licitadores: ${e.message}`);
    sources.licitadores = { ...(sources.licitadores || {}), label, ok: false, error: String(e.message).slice(0, 200), failedAt: new Date().toISOString() };
  }
}
let companies = false;
if (hoursSince(store.state.companiesAt) >= COMPANIES_EVERY_H) {
  try { companies = store.save({ sources }); buildCompanies(DATA_DIR, { log }); store.state.companiesAt = new Date().toISOString(); companies = true; }
  catch (e) { log(`  ✗ Fichas de empresa: ${e.message}`); }
}
// Índices del apartado «Mercado» (empresas y organismos): a la vez que las fichas de empresa, o si aún no existen.
if (companies || !fs.existsSync(`${DATA_DIR}/mercado/empresas.json`)) {
  try { store.save({ sources }); buildMarket(DATA_DIR, { log }); companies = true; }
  catch (e) { log(`  ✗ Mercado: ${e.message}`); }
}
const changed = store.save({ sources, repo: process.env.GITHUB_REPOSITORY || store.meta.repo || '', keepMonths: KEEP_MONTHS }) || companies || bidders;
log(`Licitaciones abiertas: ${store.tenders.size} (${dup} duplicadas con TED retiradas) · adjudicaciones: ${store.meta.counts.awards} · cambios: ${changed}`);
if (process.env.GITHUB_OUTPUT) fs.appendFileSync(process.env.GITHUB_OUTPUT, `changed=${changed}\n`);
