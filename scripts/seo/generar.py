#!/usr/bin/env python3
"""Páginas públicas de PROPO para buscadores, generadas con los datos reales del robot.

  /licitaciones/                         índice: sectores, provincias y las que cierran antes
  /licitaciones/<sector>/                un sector en toda España
  /licitaciones/provincia/<provincia>/   todos los sectores de una provincia
  /licitaciones/<sector>/<provincia>/    la combinación (solo si tiene datos suficientes)
  /licitacion/<titulo>-<id>/             cada licitación (abiertas y cerradas hace menos de ARCHIVO_DIAS)
  /sobre-propo/  /privacidad/            confianza y datos personales
  /sitemap.xml  /robots.txt

Uso: python3 scripts/seo/generar.py DATA_DIR OUT_DIR [--solo ruta1,ruta2]   (--solo: escribe solo esas rutas)
El archivo de licitaciones cerradas se guarda en DATA_DIR/_seo_archivo.json (no se publica).
"""
import html, json, os, re, sys, glob, unicodedata, datetime as dt
from collections import Counter, defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from catalogo import SECTORES, PROVINCIAS, COMUNIDADES

BASE = 'https://propo.es'
WAITLIST = 'https://formsubmit.co/ajax/425c43fd10ad019d95c18d703d32ca8e'
MIN_DATOS = 10          # adjudicaciones (12 meses) + abiertas para publicar una página sector × provincia
MAX_LISTA = 100         # licitaciones abiertas que se listan como máximo en una página
MAX_IMPORTE = 1e9       # importes iguales o mayores son errores del origen (acuerdos marco de TED con valores absurdos)
ARCHIVO_DIAS = 60       # días que sigue publicada la ficha de una licitación cerrada

T_ID, T_TITLE, T_BUYER, T_CITY, T_CPV, T_DEADLINE, T_VALUE, T_NUTS, T_PUB, T_NATURE, T_URL, T_DOCS, T_CRIT, T_REF, T_PROC, T_DUR, T_LABEL, T_REQS, T_BUDGET, T_LOTS, T_DESC = range(21)
A_ID, A_DATE, A_TITLE, A_BUYER, A_CPV, A_NUTS, A_NATURE, A_PROC, A_OFFERS, A_SME, A_BUDGET, A_AMOUNT, A_LOW, A_HIGH, A_WINNERS, A_DUR, A_START, A_REF, A_LINK = range(19)
PERSONA = 'Persona física (autónomo)'
MESES = ['ene.', 'feb.', 'mar.', 'abr.', 'may.', 'jun.', 'jul.', 'ago.', 'sept.', 'oct.', 'nov.', 'dic.']
MESES_L = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre']
NATURALEZA = {'services': 'Servicios', 'supplies': 'Suministros', 'works': 'Obras'}
SEC = {s[0]: s for s in SECTORES}
REPETIDOS = set()   # títulos que se repiten entre licitaciones: se distinguen con el expediente o el organismo
PROV = {p[0]: p for p in PROVINCIAS}


# ---------------------------------------------------------------- utilidades
def slug(s, n=None):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'[^a-z0-9]+', '-', s).strip('-')
    if n and len(s) > n:
        s = s[:n].rsplit('-', 1)[0]
    return s


def norm(t):
    return slug(t).replace('-', ' ')


def e(s):
    return html.escape(str(s), quote=True)


def eur(x):
    if x >= 1e9:
        return f'{x / 1e9:,.1f} mil M€'.replace(',', 'X').replace('.', ',').replace('X', '.')
    if x >= 1e6:
        return f'{x / 1e6:,.1f} M€'.replace(',', 'X').replace('.', ',').replace('X', '.')
    return f'{round(x):,} €'.replace(',', '.')


def num(x):
    return f'{x:,}'.replace(',', '.')


def dec(x):
    return f'{x:.1f}'.replace('.', ',')


def pct(x):
    return f'{round(x * 100)} %'


def fecha(s, largo=False):
    try:
        d = dt.date.fromisoformat(s[:10])
    except (TypeError, ValueError):
        return ''
    return f'{d.day} de {MESES_L[d.month - 1]} de {d.year}' if largo else f'{d.day} {MESES[d.month - 1]} {d.year}'


def hora(s):
    return s[11:16] if s and len(s) >= 16 and s[11:16] not in ('00:00', '23:59') else ''


def plural(n, uno, varios):
    return f'{num(n)} {uno if n == 1 else varios}'


def recortar(t, n=170):
    t = re.sub(r'\s+', ' ', (t or '')).strip()
    if len(t) <= n and not (len(t) >= 145 and t[-1:] not in '.)»"'):
        return t
    corte = t[:min(n, len(t) - 1)].rsplit(' ', 1)[0].rstrip(',;:(-')
    return corte + '…'


def mayus(t):
    """Los títulos en MAYÚSCULAS se pasan a frase para que se lean mejor; la primera letra, siempre en mayúscula."""
    t = (t or '').strip()
    letras = [c for c in t if c.isalpha()]
    if letras and sum(c.isupper() for c in letras) / len(letras) > 0.7:
        t = t.lower()
    return t[:1].upper() + t[1:]


def lugar_de(r):
    c = (r[T_CITY] or '').strip()
    if not c or norm(c) in ('no consta', 'espana'):
        return ''
    return c.title() if c.isupper() else c


def prov_of(nuts):
    for nombre, reg, codes in PROVINCIAS:
        if any((nuts or '').startswith(c) for c in codes):
            return nombre
    return None


def sectores_of(cpvs):
    return [s[0] for s in SECTORES if any((c or '').startswith(p) for c in cpvs for p in s[4])]


def importe(r):
    x = r[T_VALUE] or r[T_BUDGET] or 0
    return x if x < MAX_IMPORTE else 0


def es_precio(nombre):
    n = norm(nombre)
    return any(k in n for k in ('precio', 'economic', 'preu', 'oferta econ', 'importe', 'baja'))


def tipo_organismo(nombre):
    n = norm(nombre)
    if re.search(r'\b(ayuntamiento|ajuntament|concello|udala|municipal|alcaldia|pleno del|junta de gobierno local|mancomunidad|mancomunitat)\b', n):
        return 'ayuntamientos y mancomunidades'
    if re.search(r'\b(diputacion|diputacio|consell comarcal|cabildo|consell insular|comarca|foru)\b', n):
        return 'diputaciones, cabildos y consejos comarcales'
    if re.search(r'\b(hospital|salud|sanitari|sanidad|osakidetza|sergas|servicio de salud|institut catala de la salut)\b', n):
        return 'hospitales y servicios de salud'
    if re.search(r'\b(universidad|universitat|unibertsitatea|escola|escuela|educacio|educacion|centres educatius|colegio)\b', n):
        return 'centros educativos y universidades'
    if re.search(r'\b(ministerio|delegacion del gobierno|subdelegacion|jefatura|agencia estatal|tesoreria general|guardia civil|policia nacional|ejercito|armada|defensa|aena|adif|renfe|correos)\b', n):
        return 'la Administración del Estado y sus empresas'
    if re.search(r'\b(departament|consejeria|conselleria|junta de|gobierno de|generalitat|xunta|comunidad de|govern)\b', n):
        return 'la comunidad autónoma'
    return 'otros organismos y empresas públicas'


REQ_GENERICO = re.compile(r'capacidad de obrar|capacitat d.obrar|prohibici|obligaciones tributarias|seguridad social|incompatibil|^ver |^segun|^según|^de acuerdo|^conforme|^veure|^vegeu|^indicad|^consultar|^el indicado|^lo indicado|sometimiento a la legislaci|empresas extranjeras|declaraci[oó]n responsable', re.I)
REQ_TIPOS = [
    ('volumen anual de negocio', re.compile(r'volum.{0,20}negoc', re.I)),
    ('seguro de responsabilidad civil', re.compile(r'seguro|asseguran|responsabilidad civil|responsabilitat civil', re.I)),
    ('clasificación empresarial', re.compile(r'clasificaci|classificaci', re.I)),
    ('experiencia en contratos parecidos', re.compile(r'(servicios|trabajos|suministros|obras|serveis|treballs|subministraments).{0,60}(realizad|ejecutad|efectuad|similar|últimos|ultimos|darrers|executat|realitzat)|experiencia|experiència|relaci[oó]n de (los )?principales', re.I)),
    ('certificados de calidad o medioambientales', re.compile(r'\biso\b|certificad.{0,30}(calidad|ambiental|gesti)|certificat.{0,30}(qualitat|ambiental)|emas', re.I)),
    ('personal técnico o titulaciones concretas', re.compile(r'personal|titulaci|t[ií]tol|equipo t[eé]cnico|medios personales|mitjans personals', re.I)),
    ('medios materiales o maquinaria', re.compile(r'maquinaria|medios materiales|mitjans materials|equipos t[eé]cnicos|instalaciones t[eé]cnicas|veh[ií]cul', re.I)),
]


def reqs_utiles(r):
    out = []
    for q in (r[T_REQS] or []):
        q = re.sub(r'\s+', ' ', q).strip()
        if len(q) >= 25 and not REQ_GENERICO.search(q[:120]) and q not in out:
            out.append(q)
    return out


def url_licitacion(r):
    ident = re.sub(r'[^a-z0-9]+', '-', r[T_ID].lower()).strip('-')
    return f'/licitacion/{slug(mayus(r[T_TITLE]), 70) or "contrato"}-{ident}/'


# ---------------------------------------------------------------- datos
def deduplicar(filas):
    """La misma licitación puede llegar por la Plataforma del Estado, la autonómica y TED, o repetirse al ampliar el plazo.
    Se deja una: la publicada más tarde y, a igualdad, la que trae importe y no viene de TED (trae más datos)."""
    fuente = {'p': 0, 'a': 1, 't': 2}
    pref = sorted(filas, key=lambda r: ((r[T_PUB] or ''), -fuente.get(r[T_ID][:1], 3), importe(r) > 0), reverse=True)
    vistos, out = set(), []
    for r in pref:
        dia = (r[T_DEADLINE] or '')[:10]
        org = norm(r[T_BUYER])[:40]
        claves = {('t', org, re.sub(r'^[0-9/ -]+', '', norm(r[T_TITLE]))[:70])}
        if importe(r):
            claves.add(('v', dia, round(importe(r))))
        if r[T_REF] and len(r[T_REF]) >= 4:
            claves.add(('r', org, norm(r[T_REF])))
        if claves & vistos:
            continue
        vistos |= claves
        out.append(r)
    return sorted(out, key=lambda r: (r[T_DEADLINE] or '9999', -importe(r), r[T_ID]))


class Datos:
    def __init__(self, data_dir, hoy):
        self.hoy = hoy
        desde = (hoy - dt.timedelta(days=365)).isoformat()
        self.adj = []                     # (fila, comprador, [ganadores]) de los últimos 12 meses
        for f in sorted(glob.glob(os.path.join(data_dir, 'awards', '*.json'))):
            d = json.load(open(f, encoding='utf8'))
            buyers, winners = d['buyers'], d['winners']
            for r in d['rows']:
                if (r[A_DATE] or '') >= desde:
                    self.adj.append((r, buyers[r[A_BUYER]], [winners[i] for i in (r[A_WINNERS] or [])]))
        hoy_s = hoy.isoformat()
        tenders = json.load(open(os.path.join(data_dir, 'tenders.json'), encoding='utf8'))['rows']
        self.abiertas = deduplicar([r for r in tenders if not r[T_DEADLINE] or r[T_DEADLINE][:10] >= hoy_s])
        # Archivo de licitaciones ya cerradas (para que su ficha siga existiendo un tiempo)
        ruta_arch = os.path.join(data_dir, '_seo_archivo.json')
        try:
            arch = json.load(open(ruta_arch, encoding='utf8'))
        except (OSError, ValueError):
            arch = {}
        for r in self.abiertas:
            arch[r[T_ID]] = r
        limite = (hoy - dt.timedelta(days=ARCHIVO_DIAS)).isoformat()
        abiertas_ids = {r[T_ID] for r in self.abiertas}
        arch = {k: r for k, r in arch.items() if k in abiertas_ids or (r[T_DEADLINE] and limite <= r[T_DEADLINE][:10] < hoy_s)}
        with open(ruta_arch, 'w', encoding='utf8') as f:
            json.dump(arch, f, ensure_ascii=False, separators=(',', ':'))
        self.cerradas = [r for k, r in arch.items() if k not in abiertas_ids]

        self.adj_sp, self.adj_s, self.adj_p = defaultdict(list), defaultdict(list), defaultdict(list)
        for a in self.adj:
            r = a[0]
            p = prov_of(r[A_NUTS])
            for s in sectores_of([r[A_CPV]]):
                self.adj_s[s].append(a)
                if p:
                    self.adj_sp[(s, p)].append(a)
            if p:
                self.adj_p[p].append(a)
        self.ab_sp, self.ab_s, self.ab_p = defaultdict(list), defaultdict(list), defaultdict(list)
        for r in self.abiertas:
            p = prov_of(r[T_NUTS])
            for s in sectores_of(r[T_CPV] or []):
                self.ab_s[s].append(r)
                if p:
                    self.ab_sp[(s, p)].append(r)
            if p:
                self.ab_p[p].append(r)
        self.combis = {(s[0], p[0]) for s in SECTORES for p in PROVINCIAS if self.total(s[0], p[0]) >= MIN_DATOS}
        self._st = {}

    def total(self, s, p):
        return len(self.adj_sp.get((s, p), [])) + len(self.ab_sp.get((s, p), []))

    def stats(self, clave, filas):
        if clave not in self._st:
            self._st[clave] = estadisticas(filas)
        return self._st[clave]


def estadisticas(filas):
    importes = sorted(x for x in ((r[A_AMOUNT] or r[A_BUDGET]) for r, _, _ in filas) if 0 < x < MAX_IMPORTE)
    ofertas = [r[A_OFFERS] for r, _, _ in filas if r[A_OFFERS] > 0]
    bajas = [1 - r[A_AMOUNT] / r[A_BUDGET] for r, _, _ in filas if r[A_BUDGET] > 0 and 0 < r[A_AMOUNT] <= r[A_BUDGET]]
    compradores, ganadores, tipos, procs = Counter(), Counter(), Counter(), Counter()
    pymes = con_gan = 0
    for r, comprador, ws in filas:
        compradores[comprador] += 1
        tipos[tipo_organismo(comprador)] += 1
        pr = r[A_PROC] if isinstance(r[A_PROC], str) else ''
        if pr and pr != 'Otros':
            procs[pr] += 1
        if ws:
            con_gan += 1
            if any(w[2] == 1 for w in ws):
                pymes += 1
        for w in ws:
            if w[0] != PERSONA:
                ganadores[w[0]] += 1
    top5 = sum(c for _, c in ganadores.most_common(5))
    mayor = max((a for a in filas if (a[0][A_AMOUNT] or 0) < MAX_IMPORTE), key=lambda a: a[0][A_AMOUNT] or 0, default=None)
    recientes = sorted(filas, key=lambda a: a[0][A_DATE], reverse=True)
    return {
        'n': len(filas), 'total': sum(importes), 'mediana': importes[len(importes) // 2] if importes else 0,
        'ofertas': sum(ofertas) / len(ofertas) if ofertas else 0, 'n_ofertas': len(ofertas),
        'una_oferta': sum(1 for o in ofertas if o == 1) / len(ofertas) if ofertas else 0,
        'baja': sum(bajas) / len(bajas) if bajas else 0, 'n_bajas': len(bajas),
        'pymes': pymes / con_gan if con_gan else 0, 'n_pymes': con_gan,
        'compradores': compradores.most_common(8), 'n_compradores': len(compradores),
        'ganadores': ganadores.most_common(8), 'n_ganadores': len(ganadores),
        'top5': top5 / con_gan if con_gan else 0,
        'tipos': tipos.most_common(3), 'procs': procs.most_common(3),
        'mayor': mayor if mayor and mayor[0][A_AMOUNT] else None,
        'recientes': recientes[:8],
    }


def stats_abiertas(abiertas):
    pesos, reqs, duraciones = [], Counter(), []
    con_reqs = 0
    for r in abiertas:
        crit = [c for c in (r[T_CRIT] or []) if isinstance(c[2], (int, float))]
        tot = sum(c[2] for c in crit)
        if tot > 0:
            pesos.append(sum(c[2] for c in crit if es_precio(c[1])) / tot)
        texto = ' '.join(r[T_REQS] or [])
        if texto:
            con_reqs += 1
            for nombre, rx in REQ_TIPOS:
                if rx.search(texto):
                    reqs[nombre] += 1
        if r[T_DUR]:
            duraciones.append(r[T_DUR])
    duraciones.sort()
    return {
        'peso': sum(pesos) / len(pesos) if pesos else 0, 'n_peso': len(pesos),
        'reqs': [(n, c / con_reqs) for n, c in reqs.most_common(4)] if con_reqs >= 5 else [], 'n_reqs': con_reqs,
        'duracion': duraciones[len(duraciones) // 2] if len(duraciones) >= 5 else 0,
        'importe': sum(importe(r) for r in abiertas if importe(r) < MAX_IMPORTE),
    }


# ---------------------------------------------------------------- piezas de HTML
LOGO = ('<svg viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="8" fill="#0B1730"/>'
        '<path fill="#fff" fill-rule="evenodd" d="M9 7.5h8.2a6.3 6.3 0 0 1 0 12.6H13.6V25H9zM13.6 11.4v4.8h3.4a2.4 2.4 0 0 0 0-4.8z"/>'
        '<path fill="#1463FF" d="M13.6 16.2h3.9l-3.9 3.9z"/></svg>')
FAVICON = 'data:image/svg+xml,' + LOGO.replace(' aria-hidden="true"', " xmlns='http://www.w3.org/2000/svg'").replace('"', "'").replace('#', '%23').replace('<', '%3C').replace('>', '%3E')
ORG = {'@type': 'Organization', '@id': BASE + '/#org', 'name': 'PROPO', 'url': BASE + '/', 'logo': BASE + '/licitaciones/logo.png',
       'email': 'hola@propo.es', 'sameAs': ['https://www.linkedin.com/company/propo-es/']}


def pagina(titulo, descripcion, ruta, cuerpo, migas, extra_ld=(), indexar=True, cambiado=None):
    url = BASE + ruta
    ld = [{'@context': 'https://schema.org', '@type': 'WebPage', 'name': titulo, 'url': url, 'description': descripcion,
           'inLanguage': 'es-ES', 'dateModified': cambiado or dt.date.today().isoformat(), 'publisher': ORG,
           'breadcrumb': {'@type': 'BreadcrumbList', 'itemListElement': [
               {'@type': 'ListItem', 'position': i + 1, 'name': n, 'item': BASE + u} for i, (n, u) in enumerate(migas)]}},
          *[dict(x, **{'@context': 'https://schema.org'}) for x in extra_ld]]
    miga = ' <span aria-hidden="true">›</span> '.join(
        f'<a href="{e(u)}">{e(n)}</a>' if i < len(migas) - 1 else f'<span aria-current="page">{e(recortar(n, 60))}</span>'
        for i, (n, u) in enumerate(migas))
    robots = '' if indexar else '<meta name="robots" content="noindex,follow">\n'
    ld_txt = json.dumps(ld, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    return f'''<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(titulo)}</title>
<meta name="description" content="{e(descripcion)}">
{robots}<link rel="canonical" href="{e(url)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="PROPO">
<meta property="og:locale" content="es_ES">
<meta property="og:title" content="{e(titulo)}">
<meta property="og:description" content="{e(descripcion)}">
<meta property="og:url" content="{e(url)}">
<meta property="og:image" content="{BASE}/licitaciones/og.png">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#0B1730">
<link rel="icon" href="{FAVICON}">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/licitaciones/estilo.css?v=2">
<script type="application/ld+json">{ld_txt}</script>
</head>
<body>
<header class="top"><div class="wrap top-in">
  <a class="logo" href="/licitaciones/" aria-label="PROPO · licitaciones">{LOGO}<span>PROPO</span></a>
  <nav class="menu" aria-label="Principal"><a href="/licitaciones/">Licitaciones</a><a href="/sobre-propo/">Qué es PROPO</a><a class="btn btn-sm" href="#avisame">Apúntate gratis</a></nav>
</div></header>
<main class="wrap">
<nav class="migas" aria-label="Estás en">{miga}</nav>
{cuerpo}
</main>
<footer class="pie"><div class="wrap pie-in">
  <div>
    <a class="logo logo-pie" href="/">{LOGO}<span>PROPO</span></a>
    <p>Encuentra licitaciones públicas para tu empresa y prepara la oferta con IA. Pensado para pymes y autónomos. Abrimos el 15 de enero de 2027.</p>
    <p class="nota">Datos públicos de la Plataforma de Contratación del Sector Público, las plataformas autonómicas y TED (Diario Oficial de la UE), actualizados automáticamente varias veces al día. Son orientativos: antes de presentarte, consulta siempre el anuncio oficial.</p>
  </div>
  <nav aria-label="Más"><p><strong>Explora</strong></p><p><a href="/licitaciones/">Licitaciones por sector</a><br><a href="/licitaciones/#provincias">Licitaciones por provincia</a><br><a href="/sobre-propo/">Qué es PROPO</a><br><a href="/privacidad/">Privacidad</a><br><a href="mailto:hola@propo.es">hola@propo.es</a></p></nav>
</div></footer>
<script src="/licitaciones/avisame.js?v=2" defer></script>
</body>
</html>
'''


def cta(titulo, texto, sector='', provincia=''):
    return f'''<section class="cta" id="avisame" aria-labelledby="cta-t">
  <div class="cta-txt">
    <h2 id="cta-t">{e(titulo)}</h2>
    <p>{texto}</p>
    <ul class="checks"><li>Alertas con las licitaciones que encajan con tu empresa</li><li>El pliego resumido en lenguaje claro: qué piden y si cumples</li><li>La oferta preparada con IA: memoria técnica, documentación y anexos</li><li>Tú revisas, firmas y presentas</li></ul>
  </div>
  <form class="cta-form" data-sector="{e(sector)}" data-provincia="{e(provincia)}" novalidate>
    <p class="cta-fecha">Abrimos el <strong>15 de enero</strong>. Apúntate y entra de los primeros.</p>
    <label for="wl-email">Correo de tu empresa</label>
    <input id="wl-email" name="email" type="email" autocomplete="email" inputmode="email" placeholder="tu@empresa.com" required>
    <input name="_honey" type="text" class="oculto" tabindex="-1" autocomplete="off" aria-hidden="true">
    <button class="btn" type="submit">Avísame</button>
    <p class="cta-msg" role="status" aria-live="polite"></p>
    <p class="cta-legal">Solo usaremos tu correo para avisarte del lanzamiento de PROPO. <a href="/privacidad/">Privacidad</a>.</p>
  </form>
</section>'''


def cifras_html(items):
    return '<div class="cifras">' + ''.join(f'<div class="cifra"><b>{v}</b><span>{e(t)}</span></div>' for v, t in items) + '</div>' if items else ''


def lista_licitaciones(filas, hoy, maximo=MAX_LISTA, mas_texto=''):
    out = []
    for r in filas[:maximo]:
        imp = importe(r)
        lugar = lugar_de(r) or (prov_of(r[T_NUTS]) or '')
        plazo = ''
        if r[T_DEADLINE]:
            dias = (dt.date.fromisoformat(r[T_DEADLINE][:10]) - hoy).days
            plazo = f'Cierra el {fecha(r[T_DEADLINE])}' + (' (hoy)' if dias == 0 else ' (mañana)' if dias == 1 else f' · quedan {dias} días' if 0 < dias <= 15 else '')
        out.append(f'<li class="lic"><a class="lic-t" href="{url_licitacion(r)}">{e(recortar(mayus(r[T_TITLE]), 150))}</a>'
                   f'<div class="lic-m"><span>{e(recortar(r[T_BUYER], 90))}</span>{f"<span>{e(lugar)}</span>" if lugar else ""}</div>'
                   f'<div class="lic-d"><span class="imp">{eur(imp) if imp else "Importe no publicado"}</span>'
                   + (f'<span class="plazo">{e(plazo)}</span>' if plazo else '<span>Sin fecha límite publicada</span>') + '</div></li>')
    mas = ''
    if len(filas) > maximo:
        mas = f'<p class="mas">Y <strong>{num(len(filas) - maximo)} más</strong>. {mas_texto or "En PROPO las verás todas, filtradas para tu empresa."} <a href="#avisame">Apúntate gratis</a></p>'
    return f'<ul class="lics">{"".join(out)}</ul>{mas}'


def tabla(items, cab, cab2='Contratos'):
    if not items:
        return ''
    return (f'<div class="tabla"><table><thead><tr><th scope="col">{e(cab)}</th><th scope="col" class="n">{e(cab2)}</th></tr></thead><tbody>'
            + ''.join(f'<tr><td>{n}</td><td class="n">{c}</td></tr>' for n, c in items) + '</tbody></table></div>')


def adjudicaciones_recientes(filas):
    if len(filas) < 3:
        return ''
    filas_html = []
    for r, comprador, ws in filas:
        gan = ', '.join('Un autónomo' if w[0] == PERSONA else w[0] for w in ws) or 'No consta'
        filas_html.append(f'<tr><td class="f">{fecha(r[A_DATE])}</td><td>{e(recortar(mayus(r[A_TITLE]), 110))}<span class="sub">{e(recortar(comprador, 70))}</span></td>'
                          f'<td>{e(recortar(gan, 60))}</td><td class="n">{eur(r[A_AMOUNT]) if 0 < r[A_AMOUNT] < MAX_IMPORTE else "—"}</td>'
                          f'<td class="n">{r[A_OFFERS] or "—"}</td></tr>')
    return ('<div class="tabla"><table class="adj"><thead><tr><th scope="col">Fecha</th><th scope="col">Contrato</th><th scope="col">Adjudicataria</th>'
            '<th scope="col" class="n">Importe</th><th scope="col" class="n">Ofertas</th></tr></thead><tbody>' + ''.join(filas_html) + '</tbody></table></div>')


def faq_html(faq):
    return ('<section><h2>Preguntas frecuentes</h2>' + ''.join(f'<details><summary>{e(q)}</summary><p>{e(a)}</p></details>' for q, a in faq) + '</section>',
            {'@type': 'FAQPage', 'mainEntity': [{'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': a}} for q, a in faq]})


def enlaces(titulo, items):
    if not items:
        return ''
    return f'<section class="enl"><h2>{e(titulo)}</h2><p>' + ''.join(f'<a href="{e(u)}">{e(n)}</a>' for n, u in items) + '</p></section>'


def claves_html(st, sa, ambito):
    """Frases con los datos: cómo se adjudica en este ámbito."""
    c = []
    if st['n_ofertas'] >= 5:
        c.append(f'Se presentan de media <strong>{dec(st["ofertas"])} ofertas</strong> por contrato'
                 + (f', y en el <strong>{pct(st["una_oferta"])}</strong> de los casos solo se presentó una empresa' if st['una_oferta'] >= 0.1 else '') + '.')
    if st['n_bajas'] >= 5:
        c.append(f'La oferta ganadora quedó de media un <strong>{pct(st["baja"])} por debajo</strong> del presupuesto de licitación.')
    if sa and sa['n_peso'] >= 3:
        c.append(f'En las licitaciones abiertas, el precio pesa de media un <strong>{pct(sa["peso"])}</strong> de la puntuación; '
                 + ('el resto son criterios técnicos y de calidad, donde una buena memoria marca la diferencia.' if sa['peso'] < 0.8 else 'el resto, criterios técnicos o de calidad.'))
    if st['mediana']:
        c.append(f'La mitad de los contratos adjudicados son de menos de <strong>{eur(st["mediana"])}</strong>'
                 + (': hay mucho sitio para empresas pequeñas.' if st['mediana'] < 300000 else '.'))
    if st['n_pymes'] >= 5:
        c.append(f'El <strong>{pct(st["pymes"])}</strong> de los contratos con adjudicataria conocida los ganó una pyme.')
    if st['n_ganadores'] >= 8 and st['n_pymes'] >= 10:
        c.append(f'Han ganado contratos <strong>{plural(st["n_ganadores"], "empresa distinta", "empresas distintas")}</strong>; las cinco que más ganan se llevan el {pct(st["top5"])} de los contratos'
                 + (', así que el mercado está muy repartido.' if st['top5'] < 0.35 else ', un mercado bastante concentrado.' if st['top5'] > 0.6 else '.'))
    if sa and sa['duracion']:
        c.append(f'La duración típica de los contratos abiertos es de <strong>{plural(sa["duracion"], "mes", "meses")}</strong>.')
    if st['procs']:
        c.append('Procedimientos más habituales: ' + ', '.join(f'{e(p.lower())} ({num(n)})' for p, n in st['procs']) + '.')
    if not c:
        return ''
    return f'<section><h2>Cómo se adjudican los contratos {e(ambito)}</h2><ul class="claves">' + ''.join(f'<li>{x}</li>' for x in c) + '</ul></section>'


def requisitos_html(sa, ambito):
    if not sa or not sa['reqs']:
        return ''
    filas = ''.join(f'<li><strong>{pct(p)}</strong> piden {e(n)}</li>' for n, p in sa['reqs'])
    return (f'<section><h2>Qué piden para presentarse a las licitaciones {e(ambito)}</h2>'
            f'<p>De las {plural(sa["n_reqs"], "licitación abierta que publica", "licitaciones abiertas que publican")} sus requisitos de solvencia:</p>'
            f'<ul class="claves">{filas}</ul>'
            '<p class="nota">Además, en todas hay que estar al corriente con Hacienda y la Seguridad Social y no estar en prohibición de contratar. '
            'PROPO lee el pliego de cada una y te dice si tu empresa cumple.</p></section>')


def quien_contrata(st, ambito):
    if not st['tipos'] or st['n'] < 5:
        return ''
    t0, n0 = st['tipos'][0]
    frase = f'Los contratos {e(ambito)} los convocan sobre todo <strong>{e(t0)}</strong> ({pct(n0 / st["n"])})'
    if len(st['tipos']) > 1:
        t1, n1 = st['tipos'][1]
        frase += f', seguidos de {e(t1)} ({pct(n1 / st["n"])})'
    frase += '.'
    if st['compradores']:
        b, nb = st['compradores'][0]
        frase += f' El organismo que más contrata es <strong>{e(b)}</strong>, con {plural(nb, "adjudicación", "adjudicaciones")} en el último año'
        frase += f', de un total de {plural(st["n_compradores"], "organismo distinto", "organismos distintos")}.' if st['n_compradores'] > 1 else '.'
    return f'<p>{frase}</p>'


def mayor_html(st):
    m = st['mayor']
    if not m:
        return ''
    r, comprador, ws = m
    gan = ', '.join('un autónomo' if w[0] == PERSONA else w[0] for w in ws)
    return (f'<p>El contrato más grande del último año fue «{e(recortar(mayus(r[A_TITLE]), 140))}», de {e(comprador)}, '
            f'adjudicado por <strong>{eur(r[A_AMOUNT])}</strong>' + (f' a {e(gan)}' if gan else '') + f' el {fecha(r[A_DATE], True)}.</p>')


# ---------------------------------------------------------------- páginas
def pg_sector_provincia(D, sec, prov):
    sid, sslug, snombre, sde, _, sintro = sec
    pnombre, preg, _ = prov
    hoy = D.hoy
    filas, ab = D.adj_sp.get((sid, pnombre), []), D.ab_sp.get((sid, pnombre), [])
    st, sa = D.stats(('sp', sid, pnombre), filas), stats_abiertas(ab)
    ruta = f'/licitaciones/{sslug}/{slug(pnombre)}/'
    na = len(ab)
    titulo = f'Licitaciones {sde} en {pnombre}: {plural(na, "abierta", "abiertas")} hoy | PROPO' if na else f'Licitaciones {sde} en {pnombre} | PROPO'
    desc = (f'{plural(na, "licitación", "licitaciones")} {sde} abiertas en {pnombre}, con plazos e importes. '
            f'{num(st["n"])} contratos adjudicados en 12 meses: quién contrata, quién gana, ofertas por contrato y baja media.')
    partes = []
    if na:
        partes.append(f'Hoy hay <strong>{plural(na, "licitación", "licitaciones")} {e(sde)} abierta{"" if na == 1 else "s"}</strong> en {e(pnombre)}'
                      + (f' por un total de {eur(sa["importe"])}' if sa['importe'] else ''))
    if st['n']:
        partes.append(f'en los últimos 12 meses se adjudicaron <strong>{plural(st["n"], "contrato", "contratos")}</strong>'
                      + (f' por {eur(st["total"])}' if st['total'] else ''))
    lead = (', y '.join(partes) + '.') if partes else ''
    lead = lead[:1].upper() + lead[1:]
    cif = []
    if na:
        cif.append((num(na), 'licitaciones abiertas ahora'))
    if st['n']:
        cif.append((num(st['n']), 'contratos adjudicados en 12 meses'))
    if st['n_ofertas'] >= 5:
        cif.append((dec(st['ofertas']), 'ofertas de media por contrato'))
    if st['n_bajas'] >= 5:
        cif.append((pct(st['baja']), 'baja media sobre el presupuesto'))
    if st['n_pymes'] >= 5 and len(cif) < 4:
        cif.append((pct(st['pymes']), 'de los contratos los ganó una pyme'))

    sec_ab = (f'<section id="abiertas"><h2>Licitaciones {e(sde)} abiertas en {e(pnombre)}</h2>'
              + (lista_licitaciones(ab, hoy) if ab else
                 '<p>Ahora mismo no hay ninguna con el plazo abierto. Salen de forma continua: apúntate a PROPO y te avisamos de la siguiente.</p>') + '</section>')
    ambito = f'{sde} en {pnombre}'
    sec_quien = ''
    if st['compradores']:
        sec_quien += (f'<section><h2>Organismos que más licitan contratos {e(ambito)}</h2>{quien_contrata(st, ambito)}'
                      + tabla([(e(n), c) for n, c in st['compradores']], 'Organismo', 'Contratos en 12 meses') + '</section>')
    if len(st['ganadores']) >= 3:
        sec_quien += (f'<section><h2>Empresas que más contratos {e(sde)} ganan en {e(pnombre)}</h2>'
                      f'<p>Tu competencia directa en los últimos 12 meses.</p>{tabla([(e(n), c) for n, c in st["ganadores"]], "Empresa", "Contratos ganados")}</section>')
    sec_rec = ''
    if len(st['recientes']) >= 3:
        sec_rec = f'<section><h2>Últimas adjudicaciones {e(ambito)}</h2>{adjudicaciones_recientes(st["recientes"])}{mayor_html(st)}</section>'
    faq = [(f'¿Dónde se publican las licitaciones {sde} en {pnombre}?',
            f'En la Plataforma de Contratación del Sector Público, en la plataforma de contratación de {COMUNIDADES[preg]} si la comunidad tiene una propia, en los perfiles de contratante de cada organismo y, '
            f'si superan los umbrales europeos, en el Diario Oficial de la UE (TED). PROPO las reúne todas y te avisa de las que encajan con tu empresa.')]
    if na:
        prox = ab[0]
        faq.append((f'¿Cuántas licitaciones {sde} hay abiertas ahora en {pnombre}?',
                    f'Hoy hay {plural(na, "licitación abierta", "licitaciones abiertas")}' + (f' por un total de {eur(sa["importe"])}' if sa['importe'] else '')
                    + (f'. La próxima en cerrar es «{recortar(mayus(prox[T_TITLE]), 120)}», el {fecha(prox[T_DEADLINE], True)}.' if prox[T_DEADLINE] else '.')))
    if st['n_ofertas'] >= 5:
        faq.append((f'¿Cuánta competencia hay en las licitaciones {sde} en {pnombre}?',
                    f'En los últimos 12 meses se presentaron de media {dec(st["ofertas"])} ofertas por contrato'
                    + (f', y en el {pct(st["una_oferta"])} de los contratos solo hubo una.' if st['una_oferta'] >= 0.1 else '.')
                    + (f' La oferta ganadora quedó de media un {pct(st["baja"])} por debajo del presupuesto.' if st['n_bajas'] >= 5 else '')))
    if st['n_pymes'] >= 5:
        faq.append((f'¿Una pyme puede ganar contratos {sde} en {pnombre}?',
                    f'Sí. En los últimos 12 meses, el {pct(st["pymes"])} de los contratos con adjudicataria conocida los ganó una pyme'
                    + (f', y la mitad de los contratos fueron de menos de {eur(st["mediana"])}.' if st['mediana'] else '.')))
    if sa['reqs']:
        faq.append((f'¿Qué requisitos piden en las licitaciones {sde} en {pnombre}?',
                    'Entre las licitaciones abiertas que publican sus requisitos de solvencia, ' + '; '.join(f'el {pct(p)} pide {n}' for n, p in sa['reqs'])
                    + '. Además, hay que estar al corriente con Hacienda y la Seguridad Social y no estar en prohibición de contratar.'))
    sec_faq, ld_faq = faq_html(faq)
    otras_p = sorted((p for p in PROVINCIAS if p[0] != pnombre and (sid, p[0]) in D.combis), key=lambda p: (p[1] != preg, -D.total(sid, p[0])))[:14]
    otras_s = sorted((s for s in SECTORES if s[0] != sid and (s[0], pnombre) in D.combis), key=lambda s: -D.total(s[0], pnombre))[:14]
    texto_cta = (f'PROPO te avisa de las licitaciones {e(sde)} en {e(pnombre)} que encajan con tu empresa, lee el pliego por ti y te dice si te conviene presentarte. '
                 'Después la IA prepara la oferta completa para que solo tengas que revisarla y presentarla.')
    cuerpo = f'''<article>
<header class="hero">
  <p class="kicker">{e(COMUNIDADES[preg])} · datos actualizados el {fecha(hoy.isoformat())}</p>
  <h1>Licitaciones {e(sde)} en {e(pnombre)}</h1>
  <p class="lead">{lead}</p>
  {cifras_html(cif)}
</header>
{sec_ab}
{cta('Deja de buscar licitaciones a mano', texto_cta, snombre, pnombre)}
{claves_html(st, sa, ambito)}
{requisitos_html(sa, ambito)}
<section><h2>Qué incluyen los contratos {e(ambito)}</h2><p>{e(sintro)}</p></section>
{sec_quien}
{sec_rec}
{sec_faq}
{enlaces(f'Licitaciones {sde} en otras provincias', [(p[0], f'/licitaciones/{sslug}/{slug(p[0])}/') for p in otras_p] + [('Toda España', f'/licitaciones/{sslug}/')])}
{enlaces(f'Otros sectores en {pnombre}', [(s[2], f'/licitaciones/{s[1]}/{slug(pnombre)}/') for s in otras_s] + [(f'Todas en {pnombre}', f'/licitaciones/provincia/{slug(pnombre)}/')])}
</article>'''
    migas = [('Licitaciones', '/licitaciones/'), (snombre, f'/licitaciones/{sslug}/'), (pnombre, ruta)]
    item_list = {'@type': 'ItemList', 'name': f'Licitaciones {sde} abiertas en {pnombre}', 'numberOfItems': na,
                 'itemListElement': [{'@type': 'ListItem', 'position': i + 1, 'url': BASE + url_licitacion(r), 'name': recortar(mayus(r[T_TITLE]), 110)} for i, r in enumerate(ab[:20])]}
    return ruta, pagina(titulo, desc, ruta, cuerpo, migas, [ld_faq, item_list])


def tabla_conteo(cab, filas):
    return (f'<div class="tabla"><table><thead><tr><th scope="col">{e(cab)}</th><th scope="col" class="n">Abiertas</th><th scope="col" class="n">Adjudicadas en 12 meses</th></tr></thead><tbody>'
            + ''.join(f'<tr><td>{(f"<a href={chr(34)}{u}{chr(34)}>{e(n)}</a>") if u else e(n)}</td><td class="n">{num(a)}</td><td class="n">{num(c)}</td></tr>' for n, u, a, c in filas)
            + '</tbody></table></div>')


def pg_sector(D, sec):
    sid, sslug, snombre, sde, _, sintro = sec
    hoy = D.hoy
    filas, ab = D.adj_s.get(sid, []), D.ab_s.get(sid, [])
    st, sa = D.stats(('s', sid), filas), stats_abiertas(ab)
    ruta = f'/licitaciones/{sslug}/'
    na = len(ab)
    titulo = f'Licitaciones {sde} en España: {plural(na, "abierta", "abiertas")} hoy | PROPO'
    desc = f'{plural(na, "licitación", "licitaciones")} públicas {sde} abiertas en España, por provincias. {num(st["n"])} contratos adjudicados en 12 meses, organismos y empresas que más ganan.'
    provs = sorted(((p[0], len(D.ab_sp.get((sid, p[0]), [])), len(D.adj_sp.get((sid, p[0]), []))) for p in PROVINCIAS), key=lambda x: (-x[1], -x[2]))
    tabla_p = tabla_conteo('Provincia', [(n, f'/licitaciones/{sslug}/{slug(n)}/' if (sid, n) in D.combis else '', a, c) for n, a, c in provs if a or c])
    cif = [(num(na), 'licitaciones abiertas ahora'), (num(st['n']), 'contratos adjudicados en 12 meses')]
    if st['n_ofertas'] >= 5:
        cif.append((dec(st['ofertas']), 'ofertas de media por contrato'))
    if st['n_pymes'] >= 5:
        cif.append((pct(st['pymes']), 'de los contratos los ganó una pyme'))
    faq = [(f'¿Dónde encuentro licitaciones {sde}?',
            'Se publican en la Plataforma de Contratación del Sector Público, en las plataformas autonómicas y, las más grandes, en el Diario Oficial de la UE (TED). '
            'En esta página tienes las abiertas ahora en toda España y su detalle por provincia; con PROPO recibes solo las que encajan con tu empresa.')]
    if st['n_ofertas'] >= 5:
        faq.append((f'¿Cuántas empresas se presentan a una licitación {sde}?',
                    f'De media, {dec(st["ofertas"])} ofertas por contrato en los últimos 12 meses' + (f'; en el {pct(st["una_oferta"])} de los contratos solo hubo una.' if st['una_oferta'] >= 0.1 else '.')))
    if st['n_bajas'] >= 5:
        faq.append((f'¿Qué baja se hace en las licitaciones {sde}?',
                    f'La oferta ganadora quedó de media un {pct(st["baja"])} por debajo del presupuesto de licitación en los últimos 12 meses. Depende mucho del peso del precio en cada pliego.'))
    sec_faq, ld_faq = faq_html(faq)
    ganan = f'<section><h2>Empresas que más contratos {e(sde)} ganan</h2>{tabla([(e(n), c) for n, c in st["ganadores"]], "Empresa", "Contratos ganados")}</section>' if len(st['ganadores']) >= 3 else ''
    ultimas = f'<section><h2>Últimas adjudicaciones</h2>{adjudicaciones_recientes(st["recientes"])}{mayor_html(st)}</section>' if len(st['recientes']) >= 3 else ''
    cuerpo = f'''<article>
<header class="hero">
  <p class="kicker">Toda España · datos actualizados el {fecha(hoy.isoformat())}</p>
  <h1>Licitaciones {e(sde)} en España</h1>
  <p class="lead">Hoy hay <strong>{plural(na, "licitación", "licitaciones")} {e(sde)} abiertas</strong> en España, y en los últimos 12 meses se adjudicaron <strong>{plural(st["n"], "contrato", "contratos")}</strong>{f" por {eur(st['total'])}" if st['total'] else ""}. {e(sintro)}</p>
  {cifras_html(cif)}
</header>
<section id="provincias"><h2>Licitaciones {e(sde)} por provincia</h2>{tabla_p}</section>
<section id="abiertas"><h2>Las que cierran antes</h2>{lista_licitaciones(ab, hoy, 30, mas_texto="Las tienes todas en la tabla de provincias.")}</section>
{cta('Recibe solo las que te interesan', f'PROPO te avisa de las licitaciones {e(sde)} de tu zona que encajan con tu empresa, lee el pliego y prepara la oferta con IA.', snombre, '')}
{claves_html(st, sa, f'{sde} en España')}
{requisitos_html(sa, sde)}
<section><h2>Organismos que más licitan contratos {e(sde)}</h2>{quien_contrata(st, sde)}{tabla([(e(n), c) for n, c in st['compradores']], 'Organismo', 'Contratos en 12 meses')}</section>
{ganan}
{ultimas}
{sec_faq}
{enlaces('Otros sectores', [(s[2], f'/licitaciones/{s[1]}/') for s in SECTORES if s[0] != sid])}
</article>'''
    return ruta, pagina(titulo, desc, ruta, cuerpo, [('Licitaciones', '/licitaciones/'), (snombre, ruta)], [ld_faq])


def pg_provincia(D, prov):
    pnombre, preg, _ = prov
    hoy = D.hoy
    filas, ab = D.adj_p.get(pnombre, []), D.ab_p.get(pnombre, [])
    st, sa = D.stats(('p', pnombre), filas), stats_abiertas(ab)
    ruta = f'/licitaciones/provincia/{slug(pnombre)}/'
    na = len(ab)
    titulo = f'Licitaciones públicas en {pnombre}: {plural(na, "abierta", "abiertas")} hoy | PROPO'
    desc = f'{plural(na, "licitación pública abierta", "licitaciones públicas abiertas")} en {pnombre}, por sectores. {num(st["n"])} contratos adjudicados en 12 meses, organismos que más contratan y empresas que más ganan.'
    secs = sorted(((s, len(D.ab_sp.get((s[0], pnombre), [])), len(D.adj_sp.get((s[0], pnombre), []))) for s in SECTORES), key=lambda x: (-x[1], -x[2]))
    tabla_s = tabla_conteo('Sector', [(s[2], f'/licitaciones/{s[1]}/{slug(pnombre)}/' if (s[0], pnombre) in D.combis else '', a, c) for s, a, c in secs if a or c])
    cif = [(num(na), 'licitaciones abiertas ahora'), (num(st['n']), 'contratos adjudicados en 12 meses')]
    if st['n_ofertas'] >= 5:
        cif.append((dec(st['ofertas']), 'ofertas de media por contrato'))
    if st['n_pymes'] >= 5:
        cif.append((pct(st['pymes']), 'de los contratos los ganó una pyme'))
    vecinas = [p for p in PROVINCIAS if p[1] == preg and p[0] != pnombre]
    faq = [(f'¿Dónde se publican las licitaciones públicas de {pnombre}?',
            f'En la Plataforma de Contratación del Sector Público, en la plataforma de {COMUNIDADES[preg]} si la comunidad tiene una propia, en los perfiles de contratante de cada organismo '
            'y, las de mayor importe, en el Diario Oficial de la UE (TED). Aquí tienes las abiertas de todas esas fuentes, ordenadas por sector.')]
    if st['compradores']:
        faq.append((f'¿Qué organismos licitan más en {pnombre}?', 'En los últimos 12 meses: ' + ', '.join(f'{n} ({c})' for n, c in st['compradores'][:5]) + '.'))
    sec_faq, ld_faq = faq_html(faq)
    lead = (f'Hoy hay <strong>{plural(na, "licitación abierta", "licitaciones abiertas")}</strong> en {e(pnombre)}'
            + (f' por un total de {eur(sa["importe"])}' if sa['importe'] else '') + f', y en los últimos 12 meses se adjudicaron <strong>{plural(st["n"], "contrato", "contratos")}</strong>.')
    cuerpo = f'''<article>
<header class="hero">
  <p class="kicker">{e(COMUNIDADES[preg])} · datos actualizados el {fecha(hoy.isoformat())}</p>
  <h1>Licitaciones públicas en {e(pnombre)}</h1>
  <p class="lead">{lead}</p>
  {cifras_html(cif)}
</header>
<section id="sectores"><h2>Licitaciones en {e(pnombre)} por sector</h2>{tabla_s}</section>
<section id="abiertas"><h2>Las que cierran antes</h2>{lista_licitaciones(ab, hoy, 30, mas_texto="Las tienes todas por sector en la tabla de arriba.")}</section>
{cta('Recibe solo las que te interesan', f'PROPO te avisa de las licitaciones de {e(pnombre)} que encajan con tu empresa, lee el pliego por ti y prepara la oferta con IA.', '', pnombre)}
{claves_html(st, sa, f'en {pnombre}')}
<section><h2>Quién contrata en {e(pnombre)}</h2>{quien_contrata(st, f'en {pnombre}')}{tabla([(e(n), c) for n, c in st['compradores']], 'Organismo', 'Contratos en 12 meses')}</section>
{sec_faq}
{enlaces(f'Otras provincias de {COMUNIDADES[preg]}', [(p[0], f'/licitaciones/provincia/{slug(p[0])}/') for p in vecinas])}
{enlaces('Todas las provincias', [(p[0], f'/licitaciones/provincia/{slug(p[0])}/') for p in PROVINCIAS if p[1] != preg])}
</article>'''
    return ruta, pagina(titulo, desc, ruta, cuerpo, [('Licitaciones', '/licitaciones/'), (pnombre, ruta)], [ld_faq])


def pg_indice(D):
    hoy = D.hoy
    ruta = '/licitaciones/'
    na = len(D.abiertas)
    st = D.stats(('todo',), D.adj)
    titulo = f'Licitaciones públicas en España por sector y provincia ({plural(na, "abierta", "abiertas")}) | PROPO'
    desc = f'Busca licitaciones públicas abiertas en España por sector y provincia: {num(na)} abiertas hoy y {num(st["n"])} contratos adjudicados en 12 meses, con datos de competencia y bajas.'
    secs = ''.join(f'<a class="tile" href="/licitaciones/{s[1]}/"><b>{e(s[2])}</b><span>{plural(len(D.ab_s.get(s[0], [])), "abierta", "abiertas")}</span></a>' for s in SECTORES)
    por_com = defaultdict(list)
    for p in PROVINCIAS:
        por_com[p[1]].append(p)
    provs = ''.join(f'<div class="com"><h3>{e(COMUNIDADES[c])}</h3><p>' + ''.join(
        f'<a href="/licitaciones/provincia/{slug(p[0])}/">{e(p[0])} <span>{len(D.ab_p.get(p[0], []))}</span></a>' for p in ps) + '</p></div>'
        for c, ps in sorted(por_com.items(), key=lambda x: COMUNIDADES[x[0]]))
    cif = [(num(na), 'licitaciones abiertas ahora'), (num(st['n']), 'contratos adjudicados en 12 meses'), (eur(st['total']), 'adjudicados en 12 meses')]
    if st['n_pymes'] >= 5:
        cif.append((pct(st['pymes']), 'de los contratos los ganó una pyme'))
    cuerpo = f'''<article>
<header class="hero">
  <p class="kicker">Datos actualizados el {fecha(hoy.isoformat())}</p>
  <h1>Licitaciones públicas en España</h1>
  <p class="lead">Todas las licitaciones abiertas de la Plataforma de Contratación del Sector Público, las plataformas autonómicas y TED, ordenadas por sector y provincia. Con datos de cada mercado: cuántas empresas se presentan, qué baja se hace y quién gana.</p>
  {cifras_html(cif)}
</header>
<section id="sectores"><h2>Por sector</h2><div class="tiles">{secs}</div></section>
<section id="provincias"><h2>Por provincia</h2><div class="coms">{provs}</div></section>
<section id="abiertas"><h2>Las que cierran antes</h2>{lista_licitaciones(D.abiertas, hoy, 20, mas_texto="Búscalas por sector o provincia.")}</section>
{cta('Encuentra tus licitaciones sin buscar', 'PROPO revisa cada día todas las plataformas, te avisa de las licitaciones que encajan con tu empresa, lee el pliego por ti y prepara la oferta con IA.')}
{claves_html(st, None, 'en España')}
</article>'''
    return ruta, pagina(titulo, desc, ruta, cuerpo, [('Licitaciones', ruta)])


def pg_licitacion(D, r, cerrada, relacionadas):
    hoy = D.hoy
    ruta = url_licitacion(r)
    tit = mayus(re.sub(r'\s+', ' ', r[T_TITLE]).strip())
    pnombre = prov_of(r[T_NUTS])
    preg = PROV[pnombre][1] if pnombre else ''
    ss = sectores_of(r[T_CPV] or [])
    sec = SEC[ss[0]] if ss else None
    imp = importe(r)
    lugar = lugar_de(r)
    donde = ', '.join(x for x in (lugar, pnombre if pnombre and norm(pnombre) != norm(lugar) else '', COMUNIDADES.get(preg, '')) if x)
    dias = (dt.date.fromisoformat(r[T_DEADLINE][:10]) - hoy).days if r[T_DEADLINE] else None
    if norm(tit)[:70] in REPETIDOS:
        extra = f'Exp. {r[T_REF]}' if r[T_REF] else recortar(r[T_BUYER], 40)
        titulo = f'{recortar(tit, 56)} · {recortar(extra, 30)} | Licitación'
    else:
        titulo = f'{recortar(tit, 72)} | Licitación' + (f' en {lugar or pnombre}' if (lugar or pnombre) else '')
    desc = (f'Licitación de {r[T_BUYER]}' + (f' en {donde}' if donde else '') + (f', {eur(imp)}' if imp else '')
            + (f'. Plazo hasta el {fecha(r[T_DEADLINE], True)}' if r[T_DEADLINE] else '') + '. Criterios, requisitos, pliegos y enlace oficial.')
    datos = [('Organismo', e(r[T_BUYER]))]
    if donde:
        datos.append(('Lugar de ejecución', e(donde)))
    datos.append(('Importe', (f'<strong>{eur(imp)}</strong> sin IVA' + (' (valor estimado)' if r[T_VALUE] else ' (presupuesto base)')) if imp else 'No publicado en el anuncio'))
    if r[T_DEADLINE]:
        h = hora(r[T_DEADLINE])
        estado = 'cerrado' if cerrada else 'hoy' if dias == 0 else 'mañana' if dias == 1 else f'quedan {dias} días'
        datos.append(('Plazo de presentación', f'<strong>{fecha(r[T_DEADLINE], True)}</strong>' + (f' a las {h}' if h else '') + f' <span class="pill{" off" if cerrada else ""}">{estado}</span>'))
    if r[T_NATURE] in NATURALEZA:
        datos.append(('Tipo de contrato', NATURALEZA[r[T_NATURE]]))
    if r[T_PROC]:
        datos.append(('Procedimiento', e(r[T_PROC])))
    if r[T_DUR]:
        datos.append(('Duración', plural(r[T_DUR], 'mes', 'meses')))
    if r[T_LOTS]:
        datos.append(('Lotes', f'{r[T_LOTS]} (puedes presentarte solo a los que te interesen)'))
    if r[T_REF]:
        datos.append(('Expediente', e(r[T_REF])))
    if r[T_CPV]:
        datos.append(('Códigos CPV', ', '.join(e(c) for c in r[T_CPV][:6]) + (f' · {e(r[T_LABEL])}' if r[T_LABEL] else '')))
    if r[T_PUB]:
        datos.append(('Publicada o actualizada', fecha(r[T_PUB], True)))
    ficha = '<dl class="ficha">' + ''.join(f'<div><dt>{k}</dt><dd>{v}</dd></div>' for k, v in datos) + '</dl>'

    crit = [c for c in (r[T_CRIT] or []) if isinstance(c[2], (int, float))]
    sec_crit = ''
    if crit:
        tot = sum(c[2] for c in crit) or 1
        precio = sum(c[2] for c in crit if es_precio(c[1])) / tot
        filas_c = ''.join(f'<tr><td>{e(mayus(c[1]))}</td><td>{"Fórmula" if c[0] == "OBJ" else "Juicio de valor"}</td><td class="n">{dec(c[2]).replace(",0", "")}</td></tr>' for c in crit)
        nota = (f'El precio pesa un <strong>{pct(precio)}</strong> de la puntuación. ' if precio else '') + (
            'Casi todo se decide por precio: ajusta bien los números.' if precio >= 0.8 else
            'Una parte importante de la puntuación depende de tu propuesta técnica: la memoria marca la diferencia.' if precio <= 0.6 else
            'Precio y propuesta técnica pesan parecido.')
        sec_crit = (f'<section><h2>Criterios de adjudicación</h2><p>{nota}</p><div class="tabla"><table><thead><tr><th scope="col">Criterio</th><th scope="col">Cómo se valora</th>'
                    f'<th scope="col" class="n">Puntos</th></tr></thead><tbody>{filas_c}</tbody></table></div></section>')
    rq = reqs_utiles(r)
    sec_req = ''
    if rq:
        sec_req = ('<section><h2>Requisitos de solvencia publicados</h2><ul class="claves">' + ''.join(f'<li>{e(recortar(q, 320))}</li>' for q in rq[:8]) + '</ul>'
                   '<p class="nota">Además, hay que tener capacidad de obrar, estar al corriente con Hacienda y la Seguridad Social y no estar en prohibición de contratar. Los detalles están en el pliego.</p></section>')
    docs = [d for d in (r[T_DOCS] or []) if isinstance(d, list) and len(d) >= 2]
    sec_docs = ''
    if docs:
        tipo = {'pcap': 'Pliego administrativo', 'ppt': 'Pliego técnico'}
        sec_docs = ('<section><h2>Pliegos y documentos</h2><ul class="docs">' + ''.join(
            f'<li><a href="{e(d[1])}" rel="nofollow noopener" target="_blank">{e(recortar(d[0], 100))}</a> <span>{tipo.get(d[2] if len(d) > 2 else "", "Documento")}</span></li>' for d in docs[:12]) + '</ul></section>')
    sec_desc = f'<section><h2>Objeto del contrato</h2><p>{e(r[T_DESC])}</p></section>' if r[T_DESC] and len(r[T_DESC]) > 40 else ''

    con_mercado = bool(sec and pnombre and (sec[0], pnombre) in D.combis)
    contexto = ''
    if con_mercado:
        st = D.stats(('sp', sec[0], pnombre), D.adj_sp.get((sec[0], pnombre), []))
        fr = []
        if st['n_ofertas'] >= 5:
            fr.append(f'se presentan de media <strong>{dec(st["ofertas"])} ofertas</strong> por contrato')
        if st['n_bajas'] >= 5:
            fr.append(f'la oferta ganadora queda de media un <strong>{pct(st["baja"])}</strong> por debajo del presupuesto')
        if st['n_pymes'] >= 5:
            fr.append(f'el <strong>{pct(st["pymes"])}</strong> de los contratos los gana una pyme')
        if fr:
            contexto = (f'<section><h2>Qué esperar</h2><p>En los contratos {e(sec[3])} en {e(pnombre)} de los últimos 12 meses, '
                        + (', '.join(fr[:-1]) + ' y ' if len(fr) > 1 else '') + fr[-1] + '. '
                        f'<a href="/licitaciones/{sec[1]}/{slug(pnombre)}/">Ver todo el mercado {e(sec[3])} en {e(pnombre)}</a>.</p></section>')
    aviso = ''
    if cerrada:
        aviso = (f'<p class="aviso">El plazo para presentar ofertas terminó el {fecha(r[T_DEADLINE], True)}. '
                 + (f'<a href="/licitaciones/{sec[1]}/{slug(pnombre)}/">Mira las licitaciones {e(sec[3])} abiertas en {e(pnombre)}</a>.' if con_mercado else 'Mira las que siguen abiertas más abajo.') + '</p>')
    rel = f'<section><h2>Licitaciones parecidas abiertas</h2>{lista_licitaciones(relacionadas, hoy, 6)}</section>' if relacionadas else ''
    texto_cta = ('Con PROPO subes el pliego y en minutos sabes qué te piden, si tu empresa cumple y cuánto pesa cada criterio. '
                 'Después la IA prepara la oferta completa: memoria técnica, declaraciones y anexos, lista para que la revises y la presentes.')
    cuerpo = f'''<article>
<header class="hero">
  <p class="kicker">{"Licitación cerrada" if cerrada else "Licitación abierta"}{" · " + e(sec[2]) if sec else ""}</p>
  <h1 class="h1-lic">{e(tit)}</h1>
  {aviso}
  {ficha}
  <p class="oficial"><a class="btn btn-sec" href="{e(r[T_URL])}" rel="nofollow noopener" target="_blank">Ver el anuncio oficial</a></p>
</header>
{sec_desc}
{sec_crit}
{sec_req}
{sec_docs}
{contexto}
{cta('¿Te interesa esta licitación?', texto_cta, sec[2] if sec else '', pnombre or '')}
{rel}
</article>'''
    migas = [('Licitaciones', '/licitaciones/')]
    if sec:
        migas.append((sec[2], f'/licitaciones/{sec[1]}/'))
        if con_mercado:
            migas.append((pnombre, f'/licitaciones/{sec[1]}/{slug(pnombre)}/'))
    elif pnombre:
        migas.append((pnombre, f'/licitaciones/provincia/{slug(pnombre)}/'))
    migas.append((tit, ruta))
    return ruta, pagina(titulo, desc, ruta, cuerpo, migas, cambiado=(r[T_PUB] or '')[:10] or None)


def pg_sobre():
    ruta = '/sobre-propo/'
    cuerpo = f'''<article class="texto">
<header class="hero"><h1>Qué es PROPO</h1>
<p class="lead">PROPO ayuda a pymes y autónomos de España a ganar contratos públicos. Encuentra las licitaciones que encajan con tu empresa, lee los pliegos por ti y prepara la oferta con inteligencia artificial. Una persona de tu empresa siempre revisa, firma y presenta.</p></header>
<section><h2>Por qué existe</h2>
<p>Cada año las administraciones públicas adjudican decenas de miles de contratos. Muchos son pequeños y están pensados para empresas como la tuya, pero presentarse cuesta: hay que vigilar varias plataformas, leer pliegos de cien páginas y preparar una memoria técnica, declaraciones y anexos en pocos días. Por eso muchas pymes no se presentan nunca, y en muchos contratos solo compite una empresa.</p>
<p>PROPO quiere que ganar contratos públicos deje de ser cosa de grandes.</p></section>
<section><h2>Qué hace</h2>
<ul class="claves">
<li><strong>Encuentra:</strong> revisa a diario la Plataforma de Contratación del Sector Público, las plataformas autonómicas y TED, y te avisa de lo que encaja con tu empresa.</li>
<li><strong>Explica:</strong> resume el pliego en lenguaje claro: qué piden, qué solvencia necesitas, cómo se puntúa y si te conviene presentarte.</li>
<li><strong>Prepara:</strong> la IA redacta la memoria técnica y prepara la documentación y los anexos con los datos de tu empresa. Nunca inventa datos: lo que falta te lo pregunta.</li>
<li><strong>Tú decides:</strong> revisas, cambias lo que quieras, firmas y presentas.</li>
</ul></section>
<section><h2>De dónde salen los datos</h2>
<p>Las páginas de <a href="/licitaciones/">licitaciones por sector y provincia</a> se generan con datos públicos de la Plataforma de Contratación del Sector Público, las plataformas de contratación autonómicas, TED (Diario Oficial de la UE) y el BORME, que nuestro sistema lee varias veces al día. Las cifras de competencia, bajas y adjudicatarias se calculan con las adjudicaciones de los últimos 12 meses.</p></section>
<section><h2>Cuándo abre</h2>
<p>PROPO abre el 15 de enero de 2027. Si te apuntas, te avisamos ese día y tendrás prioridad para empezar.</p>
<p>¿Hablamos? Escríbenos a <a href="mailto:hola@propo.es">hola@propo.es</a> o en <a href="https://www.linkedin.com/company/propo-es/" rel="noopener">LinkedIn</a>.</p></section>
{cta('Apúntate al lanzamiento', 'Te avisamos el 15 de enero y entras de los primeros.')}
</article>'''
    ld = [dict(ORG, description='Software para que pymes y autónomos encuentren licitaciones públicas y preparen la oferta con IA.')]
    return ruta, pagina('Qué es PROPO · licitaciones públicas para pymes con IA',
                        'PROPO encuentra licitaciones públicas para tu empresa, lee el pliego por ti y prepara la oferta con IA. Para pymes y autónomos. Abre el 15 de enero de 2027.',
                        ruta, cuerpo, [('Licitaciones', '/licitaciones/'), ('Qué es PROPO', ruta)], ld)


def pg_privacidad():
    ruta = '/privacidad/'
    cuerpo = '''<article class="texto">
<header class="hero"><h1>Privacidad</h1><p class="lead">Qué hacemos con los datos que nos dejas en estas páginas.</p></header>
<section><h2>Qué datos recogemos</h2><p>Solo el correo electrónico que escribes en el formulario «Avísame» y, si lo indicas, el sector y la provincia de la página desde la que te apuntas. No usamos cookies de publicidad ni de seguimiento en estas páginas.</p></section>
<section><h2>Para qué</h2><p>Para avisarte del lanzamiento de PROPO y, si quieres, invitarte a probarlo antes. No vendemos ni cedemos tu correo a nadie. La base legal es tu consentimiento al enviar el formulario.</p></section>
<section><h2>Quién lo trata</h2><p>PROPO. Contacto: <a href="mailto:hola@propo.es">hola@propo.es</a>. El formulario se envía a través de FormSubmit, que solo lo usa para hacérnoslo llegar.</p></section>
<section><h2>Cuánto tiempo</h2><p>Hasta que te des de baja o, como máximo, un año después del lanzamiento si no creas una cuenta.</p></section>
<section><h2>Tus derechos</h2><p>Puedes pedir en cualquier momento ver, corregir o borrar tus datos escribiendo a <a href="mailto:hola@propo.es">hola@propo.es</a>. Si crees que no los tratamos bien, puedes reclamar ante la Agencia Española de Protección de Datos (aepd.es).</p></section>
<section><h2>Datos de las licitaciones</h2><p>Los datos de licitaciones, organismos y empresas adjudicatarias son públicos y proceden de las plataformas oficiales de contratación. No publicamos nombres de personas físicas: cuando un contrato lo gana un autónomo, aparece como «un autónomo». Si ves algún dato que deba corregirse, escríbenos.</p></section>
</article>'''
    return ruta, pagina('Privacidad · PROPO', 'Cómo trata PROPO los datos que dejas en el formulario de aviso y de dónde salen los datos de licitaciones.',
                        ruta, cuerpo, [('Licitaciones', '/licitaciones/'), ('Privacidad', ruta)])


# ---------------------------------------------------------------- recursos comunes
CSS = '''*,*::before,*::after{box-sizing:border-box}
html{-webkit-text-size-adjust:100%;scroll-behavior:smooth}
body{margin:0;font-family:Inter,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:#0B1730;background:#F6F8FC;line-height:1.55;-webkit-font-smoothing:antialiased}
a{color:#1463FF;text-underline-offset:2px}
.wrap{max-width:980px;margin:0 auto;padding:0 20px}
.top{background:rgba(255,255,255,.94);backdrop-filter:blur(8px);border-bottom:1px solid #E3E8F2;position:sticky;top:0;z-index:5}
.top-in{display:flex;align-items:center;justify-content:space-between;height:60px;gap:12px}
.logo{display:flex;align-items:center;gap:10px;font-weight:800;font-size:20px;letter-spacing:-.03em;color:#0B1730;text-decoration:none}
.logo svg{width:30px;height:30px;flex:none}
.menu{display:flex;align-items:center;gap:18px;font-size:15px;font-weight:500}
.menu a{color:#2B3752;text-decoration:none}.menu a:hover{color:#1463FF}
.btn{display:inline-block;border:0;border-radius:10px;background:#1463FF;color:#fff !important;font:inherit;font-weight:700;padding:12px 20px;cursor:pointer;text-decoration:none;text-align:center}
.btn:hover{background:#0F52D9}.btn:disabled{opacity:.7;cursor:default}
.btn-sm{padding:8px 14px;font-size:14px}
.btn-sec{background:#fff;color:#0B1730 !important;border:1px solid #CBD3E3}.btn-sec:hover{background:#F0F4FB;border-color:#1463FF}
.migas{font-size:13px;color:#5A6680;margin:18px 0 0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.migas a{color:#5A6680;text-decoration:none}.migas a:hover{text-decoration:underline}
.hero{padding:22px 0 6px}
.kicker{margin:0 0 6px;font-size:13px;font-weight:600;color:#1463FF;text-transform:uppercase;letter-spacing:.06em}
h1{font-size:clamp(28px,4.4vw,42px);line-height:1.1;letter-spacing:-.035em;margin:0 0 12px}
.h1-lic{font-size:clamp(24px,3.4vw,34px);line-height:1.18}
h2{font-size:22px;line-height:1.25;letter-spacing:-.02em;margin:0 0 12px}
h3{font-size:16px;margin:0 0 6px}
.lead{font-size:18px;color:#2B3752;margin:0 0 18px}
.cifras{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px}
.cifra{background:#fff;border:1px solid #E3E8F2;border-radius:14px;padding:14px 16px}
.cifra b{display:block;font-size:26px;letter-spacing:-.03em}
.cifra span{font-size:13px;color:#5A6680}
section{margin:36px 0}
.lics{list-style:none;padding:0;margin:0;display:grid;gap:10px}
.lic{background:#fff;border:1px solid #E3E8F2;border-radius:12px;padding:14px 16px;transition:border-color .15s}
.lic:hover{border-color:#9DB8F5}
.lic-t{font-weight:600;color:#0B1730;text-decoration:none}
.lic-t:hover{color:#1463FF;text-decoration:underline}
.lic-m,.lic-d{display:flex;flex-wrap:wrap;gap:4px 14px;font-size:13px;color:#5A6680;margin-top:4px}
.lic-d .imp{font-weight:700;color:#0B1730}
.lic-d .plazo{color:#B4431C;font-weight:600}
.mas{margin:12px 0 0;font-size:15px}
.claves{padding-left:20px;margin:0}.claves li{margin:7px 0}
.tabla{overflow-x:auto;border:1px solid #E3E8F2;border-radius:12px;background:#fff}
table{width:100%;border-collapse:collapse;font-size:15px}
th,td{text-align:left;padding:10px 14px;border-bottom:1px solid #EEF1F7;vertical-align:top}
th{font-size:12px;text-transform:uppercase;letter-spacing:.05em;color:#5A6680;background:#FAFBFE;white-space:nowrap}
td.n,th.n{text-align:right;white-space:nowrap}
td.f{white-space:nowrap;color:#5A6680;font-size:14px}
tr:last-child td{border-bottom:0}
td a{color:#0B1730}td a:hover{color:#1463FF}
.sub{display:block;font-size:13px;color:#5A6680}
table.adj{font-size:14px}
details{background:#fff;border:1px solid #E3E8F2;border-radius:12px;padding:12px 16px;margin:8px 0}
summary{font-weight:600;cursor:pointer}
details p{margin:8px 0 2px;color:#2B3752}
.enl p{display:flex;flex-wrap:wrap;gap:8px}
.enl a{background:#fff;border:1px solid #E3E8F2;border-radius:999px;padding:5px 12px;font-size:14px;text-decoration:none;color:#0B1730}
.enl a:hover{border-color:#1463FF;color:#1463FF}
.tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:10px}
.tile{display:block;background:#fff;border:1px solid #E3E8F2;border-radius:12px;padding:12px 14px;text-decoration:none;color:#0B1730}
.tile:hover{border-color:#1463FF}
.tile b{display:block;font-size:15px}.tile span{font-size:13px;color:#5A6680}
.coms{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:18px}
.com p{display:flex;flex-wrap:wrap;gap:6px;margin:0}
.com a{background:#fff;border:1px solid #E3E8F2;border-radius:999px;padding:4px 10px;font-size:14px;text-decoration:none;color:#0B1730}
.com a span{color:#5A6680;font-size:12px}.com a:hover{border-color:#1463FF}
.ficha{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));background:#fff;border:1px solid #E3E8F2;border-radius:14px;margin:8px 0 0;overflow:hidden}
.ficha div{padding:12px 16px;border-bottom:1px solid #EEF1F7}
.ficha dt{font-size:12px;text-transform:uppercase;letter-spacing:.05em;color:#5A6680;font-weight:600}
.ficha dd{margin:2px 0 0;overflow-wrap:anywhere}
.pill{display:inline-block;margin-left:6px;padding:1px 9px;border-radius:999px;background:#FDECE4;color:#B4431C;font-size:13px;font-weight:700}
.pill.off{background:#EEF1F7;color:#5A6680}
.oficial{margin:16px 0 0}
.aviso{background:#FFF6E0;border:1px solid #F1D48A;border-radius:12px;padding:12px 16px}
.docs{list-style:none;padding:0;margin:0}.docs li{padding:8px 0;border-bottom:1px solid #EEF1F7;overflow-wrap:anywhere}.docs span{font-size:13px;color:#5A6680;margin-left:6px}
.texto section p,.texto li{max-width:720px}
.cta{display:grid;grid-template-columns:1.2fr 1fr;gap:28px;background:#0B1730;color:#fff;border-radius:20px;padding:30px;background-image:radial-gradient(600px 300px at 100% 0,rgba(20,99,255,.55),transparent 70%)}
.cta h2{font-size:26px;color:#fff}
.cta-txt p{color:rgba(255,255,255,.86)}
.checks{list-style:none;padding:0;margin:14px 0 0}
.checks li{padding-left:26px;position:relative;margin:7px 0;font-weight:500}
.checks li::before{content:"";position:absolute;left:0;top:5px;width:16px;height:16px;border-radius:50%;background:#1463FF url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E%3Cpath d='M4 8.2l2.6 2.6L12 5.4' fill='none' stroke='white' stroke-width='2'/%3E%3C/svg%3E") center/12px no-repeat}
.cta-form{background:#fff;color:#0B1730;border-radius:14px;padding:20px;align-self:start}
.cta-form label{display:block;font-weight:600;font-size:14px;margin:10px 0 6px}
.cta-form input[type=email]{width:100%;font:inherit;padding:12px 14px;border:1px solid #CBD3E3;border-radius:10px}
.cta-form input[type=email]:focus{outline:2px solid #1463FF;border-color:#1463FF}
.cta-form .btn{width:100%;margin-top:12px}
.cta-fecha{margin:0;color:#2B3752}
.cta-msg{min-height:1em;font-size:14px;margin:8px 0 0;color:#B4431C}
.cta-msg.ok{color:#137A3A;font-weight:600}
.cta-legal{font-size:12px;color:#5A6680;margin:6px 0 0}
.oculto{position:absolute;left:-9999px;width:1px;height:1px;overflow:hidden}
.pie{border-top:1px solid #E3E8F2;background:#fff;margin-top:48px;padding:28px 0;font-size:14px;color:#2B3752}
.pie-in{display:grid;grid-template-columns:2fr 1fr;gap:28px}
.pie a{color:#2B3752}
.logo-pie{font-size:18px;margin-bottom:6px}
.nota{font-size:13px;color:#5A6680}
:focus-visible{outline:2px solid #1463FF;outline-offset:2px}
@media (max-width:760px){.cta{grid-template-columns:1fr;padding:22px}.menu a:not(.btn){display:none}.pie-in{grid-template-columns:1fr}.lead{font-size:17px}}
'''

JS = r'''(function(){
document.querySelectorAll('.cta-form').forEach(function(f){
var m=f.querySelector('.cta-msg'),b=f.querySelector('button'),i=f.querySelector('input[type=email]');
var hecho=function(t){m.className='cta-msg ok';m.textContent=t;b.textContent='Apuntado';b.disabled=true;i.disabled=true;};
try{if(localStorage.getItem('propo.waitlist')==='1')hecho('Ya estás apuntado. Te avisaremos el 15 de enero.');}catch(_){}
f.addEventListener('submit',function(ev){ev.preventDefault();
var v=i.value.trim();if(!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(v)){m.className='cta-msg';m.textContent='Escribe un correo válido, por ejemplo tu@empresa.com.';i.setAttribute('aria-invalid','true');i.focus();return;}
i.removeAttribute('aria-invalid');b.disabled=true;b.textContent='Enviando…';m.textContent='';
var ok=function(){hecho('¡Hecho! Te avisaremos el día que abramos.');try{localStorage.setItem('propo.waitlist','1')}catch(_){}};
var t=setTimeout(ok,2500);
fetch('__WAITLIST__',{method:'POST',keepalive:true,headers:{'Content-Type':'application/json',Accept:'application/json'},
body:JSON.stringify({Correo:v,Sector:f.dataset.sector||'Sin indicar',Provincia:f.dataset.provincia||'',Pagina:location.pathname,_honey:f._honey.value,_subject:'PROPO · alta desde las páginas de licitaciones',_template:'table',_captcha:'false'})})
.then(function(r){return r.json()}).then(function(o){if(String(o.success)!=='true')throw 0;clearTimeout(t);ok();})
.catch(function(){clearTimeout(t);b.disabled=false;b.textContent='Avísame';m.className='cta-msg';m.textContent='No se ha podido enviar. Inténtalo de nuevo en un momento.';});
});});})();
'''


def escribir(out, ruta, contenido):
    partes = ruta.strip('/').split('/')
    p = os.path.join(out, *partes, 'index.html') if ruta.endswith('/') else os.path.join(out, *partes)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w', encoding='utf8') as f:
        f.write(contenido)


def main():
    data_dir, out = sys.argv[1], sys.argv[2]
    solo = set(sys.argv[sys.argv.index('--solo') + 1].split(',')) if '--solo' in sys.argv else None
    hoy = dt.date.today()
    D = Datos(data_dir, hoy)
    os.makedirs(os.path.join(out, 'licitaciones'), exist_ok=True)
    with open(os.path.join(out, 'licitaciones', 'estilo.css'), 'w', encoding='utf8') as f:
        f.write(CSS)
    with open(os.path.join(out, 'licitaciones', 'avisame.js'), 'w', encoding='utf8') as f:
        f.write(JS.replace('__WAITLIST__', WAITLIST))
    import shutil
    estaticos = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static')
    for n in ('og.png', 'logo.png'):
        shutil.copy(os.path.join(estaticos, n), os.path.join(out, 'licitaciones', n))
    mapa = []
    hoy_s = hoy.isoformat()

    def poner(ruta_doc, lastmod=hoy_s, prio='0.6'):
        ruta, doc = ruta_doc
        mapa.append((ruta, lastmod, prio))
        if solo is None or ruta in solo:
            escribir(out, ruta, doc)

    poner(pg_indice(D), prio='1.0')
    for sec in SECTORES:
        poner(pg_sector(D, sec), prio='0.9')
    for prov in PROVINCIAS:
        poner(pg_provincia(D, prov), prio='0.9')
    for sec in SECTORES:
        for prov in PROVINCIAS:
            if (sec[0], prov[0]) in D.combis:
                poner(pg_sector_provincia(D, sec, prov), prio='0.8')
    vistos = Counter(norm(mayus(r[T_TITLE]))[:70] for r in D.abiertas + D.cerradas)
    REPETIDOS.update(k for k, c in vistos.items() if c > 1)
    for cerrada, filas in ((False, D.abiertas), (True, D.cerradas)):
        for r in filas:
            p = prov_of(r[T_NUTS])
            ss = sectores_of(r[T_CPV] or [])
            cand = list(D.ab_sp.get((ss[0], p), [])) if ss and p else []
            if len(cand) < 7 and p:
                cand += [x for x in D.ab_p.get(p, [])[:40] if x not in cand]
            if len(cand) < 7 and ss:
                cand += [x for x in D.ab_s.get(ss[0], [])[:40] if x not in cand]
            rel = [x for x in cand if x[T_ID] != r[T_ID]][:6]
            poner(pg_licitacion(D, r, cerrada, rel), lastmod=(r[T_PUB] or hoy_s)[:10], prio='0.3' if cerrada else '0.5')
    poner(pg_sobre(), prio='0.5')
    poner(pg_privacidad(), prio='0.2')

    if solo is None:
        partes = [mapa[i:i + 40000] for i in range(0, len(mapa), 40000)]
        for n, parte in enumerate(partes, 1):
            with open(os.path.join(out, f'sitemap-{n}.xml'), 'w', encoding='utf8') as f:
                f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
                if n == 1:
                    f.write(f'<url><loc>{BASE}/</loc><lastmod>{hoy_s}</lastmod><priority>1.0</priority></url>\n')
                for ruta, lm, pr in parte:
                    f.write(f'<url><loc>{BASE}{html.escape(ruta)}</loc><lastmod>{lm}</lastmod><priority>{pr}</priority></url>\n')
                f.write('</urlset>\n')
        with open(os.path.join(out, 'sitemap.xml'), 'w', encoding='utf8') as f:
            f.write('<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                    + ''.join(f'<sitemap><loc>{BASE}/sitemap-{n}.xml</loc><lastmod>{hoy_s}</lastmod></sitemap>\n' for n in range(1, len(partes) + 1))
                    + '</sitemapindex>\n')
        with open(os.path.join(out, 'robots.txt'), 'w', encoding='utf8') as f:
            f.write(f'User-agent: *\nAllow: /\nDisallow: /data/\nDisallow: /app.enc\n\nSitemap: {BASE}/sitemap.xml\n')
    print(f'{len(mapa)} páginas: 1 índice, {len(SECTORES)} sectores, {len(PROVINCIAS)} provincias, {len(D.combis)} sector × provincia, '
          f'{len(D.abiertas) + len(D.cerradas)} licitaciones ({len(D.cerradas)} cerradas), 2 de texto')


if __name__ == '__main__':
    main()
