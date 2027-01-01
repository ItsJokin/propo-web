// Almacén en disco del robot de datos: licitaciones abiertas, particiones de adjudicaciones y estado.
// Estructura de la carpeta de datos (la que se publica junto a la web):
//   tenders.json            { v, generatedAt, rows: T[] }
//   awards/<cpv2>-<año>.json { v, buyers: string[], winners: W[], rows: A[] }
//   index.json              { awards: { '<cpv2>-<año>': nFilas } }
//   meta.json               estado de cada fuente y recuentos (lo muestra la web)
//   _state.json             cursores internos del robot
import fs from 'fs';
import path from 'path';
import { T, A, partitionOf } from '../../shared/schema.mjs';

/**
 * Un importe imposible es una errata del anuncio (el servicio contra incendios de 2026 salía por 44.955 millones: sobran tres ceros) y vale como
 * «no consta»: más de diez veces el presupuesto o, sin presupuesto, más de 5.000 millones (el mayor contrato real de España ronda los 4.300).
 */
export const badAmount = (row) => (row[A.budget] > 0 ? row[A.amount] > 10 * row[A.budget] : row[A.amount] > 5e9);

const readJson = (file, fallback) => { try { return JSON.parse(fs.readFileSync(file, 'utf8')); } catch { return fallback; } };
const writeJson = (file, value) => { fs.mkdirSync(path.dirname(file), { recursive: true }); fs.writeFileSync(file, JSON.stringify(value)); };

export class Store {
  constructor(dir) {
    this.dir = dir;
    this.state = readJson(path.join(dir, '_state.json'), { feeds: {}, ted: {} });
    this.meta = readJson(path.join(dir, 'meta.json'), { sources: {} });
    this.tenders = new Map((readJson(path.join(dir, 'tenders.json'), { rows: [] }).rows || []).map((r) => [r[T.id], r]));
    this.parts = new Map();       // particiones cargadas
    this.dirty = new Set();
    this.where = null;            // id de adjudicación -> partición, de todas (se prepara al escribir la primera)
    this.ofEntry = null;          // entrada de la fuente -> ids de sus adjudicaciones
    this.tendersChanged = false;
    this.minDate = '';            // no se guardan adjudicaciones anteriores (KEEP_MONTHS)
  }

  // ---- licitaciones abiertas ----
  upsertTender(row) {
    const prev = this.tenders.get(row[T.id]);
    if (prev && JSON.stringify(prev) === JSON.stringify(row)) return;
    this.tenders.set(row[T.id], row); this.tendersChanged = true;
  }
  removeTender(id) { if (this.tenders.delete(id)) this.tendersChanged = true; }
  replaceTenders(prefix, rows) {
    for (const id of [...this.tenders.keys()]) if (id.startsWith(prefix)) this.tenders.delete(id);
    for (const r of rows) this.tenders.set(r[T.id], r);
    this.tendersChanged = true;
  }
  pruneTenders(today) {
    for (const [id, r] of this.tenders) if (r[T.deadline] && r[T.deadline].slice(0, 10) < today) { this.tenders.delete(id); this.tendersChanged = true; }
  }

  // ---- adjudicaciones ----
  part(key) {
    let p = this.parts.get(key);
    if (!p) {
      const raw = readJson(path.join(this.dir, 'awards', `${key}.json`), { v: 1, buyers: [], winners: [], rows: [] });
      p = { ...raw, byId: new Map(raw.rows.map((r, i) => [r[A.id], i])), buyerIx: new Map(raw.buyers.map((b, i) => [b, i])), winnerIx: new Map(raw.winners.map((w, i) => [w[1] || w[0].toLowerCase(), i])) };
      this.parts.set(key, p);
    }
    return p;
  }
  /** Dónde está cada adjudicación. Si cambia de año o de CPV hay que quitarla de donde estaba: si no, queda dos veces. */
  locate() {
    if (this.where) return;
    this.where = new Map(); this.ofEntry = new Map();
    const dir = path.join(this.dir, 'awards'); const keys = new Set([...this.parts.keys(), ...(fs.existsSync(dir) ? fs.readdirSync(dir).map((f) => f.replace(/\.json$/, '')) : [])]);
    for (const key of keys) for (const r of (this.parts.get(key) ?? readJson(path.join(dir, `${key}.json`), { rows: [] })).rows.slice()) {
      if (this.where.has(r[A.id])) { this.dropFrom(key, r[A.id]); continue; }   // repetida de antes: se queda una
      this.note(r[A.id], key);
    }
  }
  note(id, key) { if (!this.where.has(id)) { const e = id.split('#')[0]; const l = this.ofEntry.get(e); if (l) l.push(id); else this.ofEntry.set(e, [id]); } this.where.set(id, key); }
  dropFrom(key, id) {
    const p = this.part(key); const at = p.byId.get(id); if (at == null) return;
    const last = p.rows.pop(); if (at < p.rows.length) { p.rows[at] = last; p.byId.set(last[A.id], at); }
    p.byId.delete(id); this.dirty.add(key);
  }
  removeAward(id) {
    this.locate(); const key = this.where.get(id); if (!key) return false;
    this.dropFrom(key, id); this.where.delete(id);
    const e = id.split('#')[0]; const l = (this.ofEntry.get(e) ?? []).filter((x) => x !== id); if (l.length) this.ofEntry.set(e, l); else this.ofEntry.delete(e);
    return true;
  }
  /** La entrada trae su estado completo: lo que ya no figura en ella (un lote anulado, otra numeración) se retira. */
  replaceEntry(entry, awards) {
    this.locate(); const now = new Set(awards.map((a) => a.row[A.id]));
    for (const id of [...(this.ofEntry.get(entry) ?? [])]) if (!now.has(id)) this.removeAward(id);
    for (const a of awards) this.upsertAward(a);
  }
  upsertAward({ row, buyer, winners, approx }) {
    if (!row[A.date] || !/^\d{4}-\d\d-\d\d$/.test(row[A.date])) return;
    if (badAmount(row)) row[A.amount] = 0;
    this.locate(); const old = this.where.get(row[A.id]);
    if (approx && old) { const o = this.part(old); const r = o.rows[o.byId.get(row[A.id])]; if (r && r[A.date] < row[A.date]) row[A.date] = r[A.date]; }   // la fecha de actualización solo puede alejarse de la real
    if (row[A.date] < this.minDate) { this.removeAward(row[A.id]); return; }   // contratos de hace años cuya ficha se ha tocado ahora
    const key = partitionOf(row[A.cpv], row[A.date]);
    if (old && old !== key) this.removeAward(row[A.id]);
    this.note(row[A.id], key);
    const p = this.part(key);
    let b = p.buyerIx.get(buyer);
    if (b == null) { b = p.buyers.push(buyer) - 1; p.buyerIx.set(buyer, b); }
    row[A.buyer] = b;
    row[A.winners] = winners.map((w) => {
      const k = w[1] || w[0].toLowerCase();
      let i = p.winnerIx.get(k);
      if (i == null) { i = p.winners.push(w) - 1; p.winnerIx.set(k, i); }
      else if (p.winners[i][2] === -1 && w[2] !== -1) p.winners[i][2] = w[2];
      return i;
    });
    const at = p.byId.get(row[A.id]);
    if (at == null) { p.byId.set(row[A.id], p.rows.push(row) - 1); this.dirty.add(key); }
    else if (JSON.stringify(p.rows[at]) !== JSON.stringify(row)) { p.rows[at] = row; this.dirty.add(key); }
  }

  /**
   * La misma adjudicación sale en la plataforma española y, si supera el umbral europeo, también en TED. Se queda la española, que trae
   * presupuesto y duración. Son la misma si coinciden el expediente y todas las empresas de TED, o la empresa y el importe con menos de 45 días.
   */
  dedupeAwards() {
    this.locate(); const ted = []; const byRef = new Map(); const byAmount = new Map();
    const ref = (s) => { const x = String(s || '').toLowerCase().replace(/[^a-z0-9]/g, ''); return x.length >= 5 && /\d/.test(x) ? x : ''; };
    const push = (m, k, v) => { const l = m.get(k); if (l) l.push(v); else m.set(k, [v]); };
    for (const key of new Set(this.where.values())) {
      const p = this.part(key);
      for (const r of p.rows) {
        if (badAmount(r)) { r[A.amount] = 0; this.dirty.add(key); }   // las guardadas antes de esta regla
        const nifs = [...new Set((r[A.winners] || []).map((i) => p.winners[i]?.[1]).filter(Boolean))].sort(); if (!nifs.length) continue;
        const x = { id: r[A.id], ref: ref(r[A.ref]), nifs, amount: Math.round(r[A.amount] || 0), at: Date.parse(r[A.date]) };
        if (x.id.startsWith('t:')) ted.push(x);
        else { if (x.ref) for (const n of nifs) push(byRef, `${x.ref}|${n}`, x.at); if (x.amount) push(byAmount, `${nifs.join()}|${x.amount}`, x.at); }
      }
    }
    const near = (l, at, days) => (l ?? []).some((t) => Math.abs(t - at) <= days * 864e5); let n = 0;
    for (const x of ted) if ((x.ref && x.nifs.every((f) => near(byRef.get(`${x.ref}|${f}`), x.at, 400))) || (x.amount && near(byAmount.get(`${x.nifs.join()}|${x.amount}`), x.at, 45))) { this.removeAward(x.id); n++; }
    return n;
  }

  /** Borra adjudicaciones anteriores a `minDate` y particiones que quedan vacías. */
  prune(minDate) {
    const dir = path.join(this.dir, 'awards');
    if (!fs.existsSync(dir)) return;
    const minYear = Number(minDate.slice(0, 4));
    for (const f of fs.readdirSync(dir)) {
      const key = f.replace(/\.json$/, ''); const year = Number(key.split('-')[1]);
      if (!(year >= minYear)) { fs.rmSync(path.join(dir, f)); this.parts.delete(key); this.dirty.delete(key); this.where = null; this.indexChanged = true; }
      else if (year === minYear) {
        const p = this.part(key); const before = p.rows.length;
        const rows = p.rows.filter((r) => r[A.date] >= minDate);
        if (rows.length !== before) { p.rows = rows; p.byId = new Map(rows.map((r, i) => [r[A.id], i])); this.dirty.add(key); this.where = null; }
      }
    }
  }

  /** Escribe lo que ha cambiado. Devuelve true si la web tiene datos nuevos que publicar. */
  save(metaPatch = {}) {
    let changed = false;
    if (this.tendersChanged) {
      const rows = [...this.tenders.values()].sort((a, b) => (a[T.deadline] || '9999').localeCompare(b[T.deadline] || '9999'));
      writeJson(path.join(this.dir, 'tenders.json'), { v: 1, generatedAt: new Date().toISOString(), rows });
      changed = true;
    }
    for (const key of this.dirty) {
      const p = this.parts.get(key);
      const file = path.join(this.dir, 'awards', `${key}.json`);
      if (p.rows.length) writeJson(file, { v: 1, buyers: p.buyers, winners: p.winners, rows: p.rows }); else fs.rmSync(file, { force: true });
      changed = true;
    }
    const index = readJson(path.join(this.dir, 'index.json'), { awards: {} });
    for (const key of this.dirty) { const n = this.parts.get(key).rows.length; if (n) index.awards[key] = n; else delete index.awards[key]; }
    const dir = path.join(this.dir, 'awards');
    for (const key of Object.keys(index.awards)) if (!fs.existsSync(path.join(dir, `${key}.json`))) { delete index.awards[key]; changed = true; }
    if (changed || !fs.existsSync(path.join(this.dir, 'index.json'))) writeJson(path.join(this.dir, 'index.json'), index);
    const totalAwards = Object.values(index.awards).reduce((a, b) => a + b, 0);
    this.meta = { ...this.meta, ...metaPatch, v: 1, checkedAt: new Date().toISOString(), counts: { tenders: this.tenders.size, awards: totalAwards, partitions: Object.keys(index.awards).length } };
    if (changed) this.meta.updatedAt = this.meta.checkedAt;
    writeJson(path.join(this.dir, 'meta.json'), this.meta);
    writeJson(path.join(this.dir, '_state.json'), this.state);
    this.dirty.clear(); this.tendersChanged = false;
    return changed;
  }

  /** Libera las particiones cargadas (se vuelven a leer de disco cuando hagan falta). */
  release() { this.parts.clear(); this.where = null; this.ofEntry = null;
  }
}
