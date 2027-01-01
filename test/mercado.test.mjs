// Pruebas de las adjudicaciones del robot, sin red:   node test/mercado.test.mjs
import assert from 'assert';
import fs from 'fs';
import os from 'os';
import path from 'path';
import { A, awardUrl } from '../shared/schema.mjs';
import { parseEntry, awardRows } from '../scripts/lib/codice.mjs';
import { tedAward } from '../scripts/lib/ted.mjs';
import { Store } from '../scripts/lib/store.mjs';
import { applyEntry } from '../scripts/lib/pipeline.mjs';

const result = (o) => `<cac:TenderResult><cbc:ResultCode>${o.code ?? 8}</cbc:ResultCode>${o.date ? `<cbc:AwardDate>${o.date}</cbc:AwardDate>` : ''}<cbc:ReceivedTenderQuantity>3</cbc:ReceivedTenderQuantity>
  ${o.contract ? `<cac:Contract><cbc:ID>1</cbc:ID><cbc:IssueDate>${o.contract}</cbc:IssueDate></cac:Contract>` : ''}
  ${o.nif ? `<cac:WinningParty><cac:PartyIdentification><cbc:ID>${o.nif}</cbc:ID></cac:PartyIdentification><cac:PartyName><cbc:Name>${o.name ?? 'Empresa SL'}</cbc:Name></cac:PartyName></cac:WinningParty>` : ''}
  <cac:AwardedTenderedProject><cbc:ProcurementProjectLotID>${o.lot ?? ''}</cbc:ProcurementProjectLotID><cac:LegalMonetaryTotal><cbc:TaxExclusiveAmount>${o.amount ?? 0}</cbc:TaxExclusiveAmount></cac:LegalMonetaryTotal></cac:AwardedTenderedProject></cac:TenderResult>`;
const entry = ({ id = '1', updated = '2026-12-20T10:00:00Z', url = 'https://contractaciopublica.cat/ca/detall/1?a=1&amp;b=2', ref = 'EXP/2026/77', notice = '', lots = '', results = [] } = {}) => `<id>https://x/${id}</id><link href="${url}"/><title>Limpieza</title><updated>${updated}</updated>
  <cac-place-ext:ContractFolderStatus><cbc:ContractFolderID>${ref}</cbc:ContractFolderID><cac-place-ext:LocatedContractingParty><cac:Party><cac:PartyName><cbc:Name>Ayuntamiento</cbc:Name></cac:PartyName></cac:Party></cac-place-ext:LocatedContractingParty>
  <cac:ProcurementProject><cac:BudgetAmount><cbc:TaxExclusiveAmount>1000</cbc:TaxExclusiveAmount></cac:BudgetAmount><cbc:ItemClassificationCode>90911200</cbc:ItemClassificationCode></cac:ProcurementProject>${lots}
  ${results.map(result).join('')}${notice ? `<cac-place-ext:ValidNoticeInfo><cbc-place-ext:NoticeTypeCode>DOC_CAN_ADJ</cbc-place-ext:NoticeTypeCode><cac-place-ext:AdditionalPublicationStatus><cac-place-ext:AdditionalPublicationDocumentReference><cbc:IssueDate>${notice}</cbc:IssueDate></cac-place-ext:AdditionalPublicationDocumentReference></cac-place-ext:AdditionalPublicationStatus></cac-place-ext:ValidNoticeInfo>` : ''}</cac-place-ext:ContractFolderStatus>`;
const rows = (o) => awardRows(parseEntry(entry(o)), 'a');
const X = 'B11111111', Y = 'B22222222';

// Enlace y fecha de una plataforma autonómica.
let [a] = rows({ notice: '2026-03-05', results: [{ nif: X, amount: 800, contract: '2026-04-01' }] });
assert.equal(a.row[A.date], '2026-03-05', 'la fecha es la del anuncio de adjudicación, no la de actualización');
assert.equal(awardUrl(a.row[A.id], a.row[A.link]), 'https://contractaciopublica.cat/ca/detall/1?a=1&b=2', 'enlace a la ficha autonómica');
assert.equal(rows({ notice: '2026-03-05', results: [{ nif: X, date: '2026-03-01' }] })[0].row[A.date], '2026-03-01', 'si consta la de adjudicación, manda');
assert.equal(rows({ results: [{ nif: X, contract: '2026-04-01' }] })[0].row[A.date], '2026-04-01', 'si no, la del contrato');
a = rows({ results: [{ nif: X, contract: '0001-01-01' }] })[0];
assert.equal(a.row[A.date], '2026-12-20'); assert.equal(a.approx, true, 'sin ninguna fecha creíble, la de actualización, marcada');
assert.match(awardUrl('p:1#0', 'abc%3D'), /contrataciondelestado\.es.*idEvl=abc%3D$/); assert.equal(awardUrl('a:1#0', ''), ''); assert.equal(awardUrl('a:1#0', 'javascript:alert(1)').startsWith('https://'), true);

// Varios ganadores en un lote.
let r = rows({ results: [{ nif: X, lot: '1', amount: 100 }, { nif: Y, lot: '1', amount: 50 }, { nif: Y, lot: '2', amount: 7 }], lots: '<cac:ProcurementProjectLot><cbc:ID>1</cbc:ID></cac:ProcurementProjectLot><cac:ProcurementProjectLot><cbc:ID>2</cbc:ID></cac:ProcurementProjectLot>' });
assert.equal(r.length, 2); assert.deepEqual(r[0].winners.map((w) => w[1]), [X, Y], 'no se pierde ningún ganador'); assert.equal(r[0].row[A.amount], 150);
assert.equal(r[0].row[A.budget], 0, 'con varios lotes sin presupuesto no se inventa');
assert.equal(rows({ results: [{ nif: X, lot: '1', amount: 900 }, { nif: Y, lot: '1', amount: 900 }] })[0].row[A.amount], 900, 'el mismo importe repetido es el del acuerdo');
assert.equal(rows({ results: [{ nif: X, lot: '1', amount: 900 }], lots: '<cac:ProcurementProjectLot><cbc:ID>1</cbc:ID></cac:ProcurementProjectLot>' })[0].row[A.budget], 1000, 'con un solo lote, el del contrato');
r = rows({ results: [{ nif: '12345678Z', name: 'Ana Pérez', amount: 5 }, { nif: '87654321X', name: 'Luis Gil', amount: 6 }] })[0];
assert.ok(!/Ana|Luis|12345678|87654321/.test(JSON.stringify(r)), 'las personas físicas siguen sin nombre ni NIF'); assert.equal(r.row[A.amount], 11);

// Importes de TED: el tope de un acuerdo marco no es lo adjudicado.
const ted = (o) => tedAward({ 'publication-number': '5-2026', 'winner-name': { spa: ['Empresa SL'] }, 'winner-identifier': [X], 'winner-decision-date': ['2026-03-06'], 'main-classification-proc': ['90911200'], 'internal-identifier-proc': 'EXP/2026/77', ...o }).row[A.amount];
assert.equal(ted({ 'total-value': '17424000000', 'result-framework-maximum-value-notice': '316800000', 'tender-value': ['0', '0'] }), 0);
assert.equal(ted({ 'result-value-notice': '4010802463.28', 'result-framework-maximum-value-notice': '4010802463.28', 'tender-value': ['1941705.73'] }), 1941705.73);
assert.equal(ted({ 'total-value': '4643648520', 'tender-value': ['9535350', '2791470'] }), 12326820, 'sin tope declarado, tampoco vale el total del acuerdo');
assert.equal(ted({ 'result-value-notice': '500' }), 500); assert.equal(ted({ 'total-value': '300', 'result-framework-maximum-value-notice': '9000' }), 300);

// Almacén.
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'propo-mercado-')); const all = (s) => { s.locate(); return [...s.where.entries()].sort(); };
let s = new Store(dir); s.minDate = '2025-01-02'; const put = (o, pre = 'a') => applyEntry(s, parseEntry(entry(o)), pre, '2026-12-31');
put({ id: '1', updated: '2026-12-20T10:00:00Z', results: [{ nif: X, amount: 800 }] }); s.save(); s = new Store(dir); s.minDate = '2025-01-02';
put({ id: '1', updated: '2027-01-01T10:00:00Z', results: [{ nif: X, amount: 800 }] });
assert.deepEqual(all(s), [['a:1#0', '90-2026']], 'actualizar la ficha en enero no la duplica ni le cambia el año');
put({ id: '1', updated: '2027-01-01T11:00:00Z', notice: '2025-06-01', results: [{ nif: X, amount: 800 }] });
assert.deepEqual(all(s), [['a:1#0', '90-2025']], 'al conocer la fecha real cambia de año y no queda en el otro'); s.save();
assert.deepEqual(Object.keys(JSON.parse(fs.readFileSync(path.join(dir, 'index.json'), 'utf8')).awards), ['90-2025']);
put({ id: '2', notice: '2021-06-01', results: [{ nif: X, amount: 5 }] }); assert.equal(all(s).length, 1, 'un contrato de 2021 tocado ahora no entra');
put({ id: '3', results: [{ nif: X, lot: '1' }, { nif: Y, lot: '2' }] }); put({ id: '3', results: [{ nif: X, lot: '1' }] }); assert.equal(s.where.has('a:3#2'), false, 'un lote que ya no está se retira');
put({ id: '3', results: [] }); assert.equal(s.where.has('a:3#1'), true, 'sin resultados no se toca'); put({ id: '3', results: [{ code: 4 }] }); assert.equal(s.where.has('a:3#1'), false, 'si queda sin ganador, se retira');
// Repetidas con TED.
put({ id: '4', notice: '2026-03-05', results: [{ nif: X, amount: 800 }] });
const t = (id, o) => s.upsertAward(tedAward({ 'publication-number': id, 'winner-name': { spa: ['Empresa SL'] }, 'winner-identifier': [X], 'winner-decision-date': ['2026-03-06'], 'main-classification-proc': ['90911200'], ...o }));
t('10-2026', { 'internal-identifier-proc': 'EXP 2026-77', 'total-value': '999' }); t('11-2026', { 'total-value': '800' });
t('12-2026', { 'internal-identifier-proc': 'OTRO-9999', 'total-value': '999' }); t('13-2026', { 'internal-identifier-proc': 'EXP/2026/77', 'winner-identifier': [Y], 'total-value': '7' });
assert.equal(s.dedupeAwards(), 2); assert.deepEqual([...s.where.keys()].filter((k) => k[0] === 't').sort(), ['t:12-2026', 't:13-2026'], 'solo se retira la que es la misma');
// Importes imposibles: no constan. También los que ya estaban guardados.
t('20-2026', { 'result-value-notice': '44955000000' }); const at = (id) => { const p = s.part(s.where.get(id)); return p.rows[p.byId.get(id)]; };
assert.equal(at('t:20-2026')[A.amount], 0); t('21-2026', { 'result-value-notice': '4302000000', 'winner-identifier': ['B33333333'] }); assert.equal(at('t:21-2026')[A.amount], 4302000000, 'un contrato enorme pero real se queda');
put({ id: '5', notice: '2026-03-05', results: [{ nif: Y, amount: 2358000 }] }); assert.equal(at('a:5#0')[A.amount], 0, 'más de diez veces el presupuesto');
put({ id: '6', notice: '2026-03-05', results: [{ nif: Y, amount: 3000 }] }); assert.equal(at('a:6#0')[A.amount], 3000);
at('t:20-2026')[A.amount] = 31e9; s.dedupeAwards(); assert.equal(at('t:20-2026')[A.amount], 0);
assert.ok([...s.parts.values()].every((p) => p.rows.every((row, i) => p.byId.get(row[A.id]) === i)), 'el índice cuadra con las filas');
fs.rmSync(dir, { recursive: true, force: true });
console.log('bien — adjudicaciones: enlaces, fechas, ganadores, importes y repetidas');
