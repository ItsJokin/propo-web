#!/usr/bin/env node
// Histórico, primera parte: lee un mes de los ficheros mensuales de la Plataforma (.zip) y de TED y deja sus adjudicaciones en
// OUT/<AAAA-MM>.json. No toca los datos publicados: cada mes se puede leer a la vez que los demás y con el robot en marcha.
// Los contratos menores no están en estos ficheros.
//   MONTH=2026-03 OUT=./historico node scripts/backfill-leer.mjs      (necesita curl y unzip)
import fs from 'fs';
import os from 'os';
import path from 'path';
import { execFileSync } from 'child_process';
import { splitFeed, parseEntry, awardRows } from './lib/codice.mjs';
import { syncTedAwards } from './lib/pipeline.mjs';

const MONTH = process.env.MONTH || ''; const OUT = process.env.OUT || './historico';
if (!/^20\d\d-(0[1-9]|1[0-2])$/.test(MONTH)) throw new Error('Falta MONTH=AAAA-MM');
const SETS = [
  ['p', 'https://contrataciondelestado.es/sindicacion/sindicacion_643/licitacionesPerfilesContratanteCompleto3'],
  ['a', 'https://contrataciondelestado.es/sindicacion/sindicacion_1044/PlataformasAgregadasSinMenores'],
];
const result = { v: 1, month: MONTH, read: {}, entries: [], ted: [] };
for (const [prefix, base] of SETS) {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'propo-zip-'));
  try {
    const zip = path.join(tmp, 'm.zip');
    execFileSync('curl', ['-fsSL', '--retry', '4', '--retry-delay', '20', '--retry-all-errors', '--max-time', '1500', '-A', 'PROPO-data-bot/1.0', '-o', zip, `${base}_${MONTH.replace('-', '')}.zip`], { stdio: 'inherit' });
    const names = execFileSync('unzip', ['-Z1', zip], { encoding: 'utf8', maxBuffer: 1 << 26 }).split(/\r?\n/).filter((n) => n.endsWith('.atom'));
    if (!names.length) throw new Error('el zip no trae ficheros');
    const last = new Map(); let n = 0; let newest = '';
    for (const name of names) for (const e of splitFeed(execFileSync('unzip', ['-p', zip, name], { encoding: 'utf8', maxBuffer: 1 << 29 })).entries) {
      const p = parseEntry(e); if (!p.id || !p.updated) continue;
      n++; if (p.updated > newest) newest = Buffer.from(p.updated).toString();
      const id = `${prefix}:${p.id}`; if (!p.results.length || last.get(id)?.[1] >= p.updated) continue;
      // Copia de verdad: un trozo de texto sacado de un fichero mantiene en memoria el fichero entero, y un mes son varios gigas.
      const row = JSON.parse(JSON.stringify([id, p.updated, awardRows(p, prefix)])); last.set(row[0], row);
    }
    result.entries.push(...last.values()); result.read[prefix] = { files: names.length, entries: n, withResult: last.size, newest };
    console.log(`${MONTH} ${prefix}: ${names.length} ficheros, ${n} entradas, ${last.size} con resultado`);
  } catch (e) { console.log(`${MONTH} ${prefix}: ✗ ${String(e.message).slice(0, 200)}`); result.read[prefix] = null; } finally { fs.rmSync(tmp, { recursive: true, force: true }); }
}
try {
  const from = `${MONTH.replace('-', '')}01`; const end = new Date(`${MONTH}-01T00:00:00Z`); end.setUTCMonth(end.getUTCMonth() + 1); end.setUTCDate(0);
  const sink = { upsertAward: (a) => result.ted.push(a) };
  result.read.t = { entries: await syncTedAwards(sink, from, end.toISOString().slice(0, 10).replace(/-/g, ''), {}) };
  console.log(`${MONTH} TED: ${result.read.t.entries} adjudicaciones`);
} catch (e) { console.log(`${MONTH} TED: ✗ ${e.message}`); result.read.t = null; }
fs.mkdirSync(OUT, { recursive: true }); fs.writeFileSync(path.join(OUT, `${MONTH}.json`), JSON.stringify(result));
// Un mes a medias no se da por bueno: se ve en rojo y se puede relanzar solo ese.
if (Object.values(result.read).some((x) => !x)) process.exit(1);
