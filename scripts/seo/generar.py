#!/usr/bin/env python3
"""Páginas públicas de PROPO para buscadores, generadas con los datos reales del robot.

  /licitaciones/                         índice: sectores, provincias y las que cierran antes
  /licitaciones/<sector>/                un sector en toda España
  /licitaciones/provincia/<provincia>/   todos los sectores de una provincia
  /licitaciones/<sector>/<provincia>/    la combinación (solo si tiene datos suficientes)
  /licitaciones/organismo/<organismo>/   un organismo contratante (si tiene datos suficientes)
  /licitaciones/municipio/<municipio>/   un municipio (si tiene datos suficientes)
  /licitacion/<titulo>-<id>/             cada licitación (abiertas y cerradas hace menos de ARCHIVO_DIAS)
  /herramientas/...                      calculadoras gratuitas (herramientas.py)
  /sobre-propo/  /privacidad/            confianza y datos personales
  /ca/...  /eu/...                       provincias, sector × provincia, organismos y municipios en catalán
                                         (Cataluña, C. Valenciana, Baleares) y en euskera (Euskadi, Navarra)
  /sitemap.xml  /robots.txt

Uso: python3 scripts/seo/generar.py DATA_DIR OUT_DIR [--solo ruta1,ruta2]   (--solo: escribe solo esas rutas)
El archivo de licitaciones cerradas se guarda en DATA_DIR/_seo_archivo.json, y las direcciones de ficha ya publicadas,
en DATA_DIR/_seo_publicadas.json; cuándo cambió cada página, en DATA_DIR/_seo_fechas.json (fechas.py).
Los tres se publican en /data/ para recuperarlos si se pierde la caché del robot.

Una ficha que deja de salir porque es otra copia de la misma licitación (llegó también por TED o por la plataforma
autonómica, se amplió el plazo, cambió el título) no da 404: su dirección redirige a la ficha que sí sale.
Si la licitación ha desaparecido de verdad, el 404 es lo correcto y Google la retira solo.
"""
import html, json, os, re, sys, glob, unicodedata, datetime as dt
from collections import Counter, defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from catalogo import SECTORES, PROVINCIAS, COMUNIDADES
from idiomas import (REGIONES, LOCALE, NOMBRE_IDIOMA, SECTORES_CA, SECTORES_EU, PROVINCIAS_CA, PROVINCIAS_EU, INESIVO_EU,
                     GENITIVO_EU, COMUNIDADES_CA, COMUNIDADES_EU, PLATAFORMA_CA, MESES_CA, MESES_CA_L, ca_a, ca_de)
from recursos import CSS, JS
from fechas import MARCA, Fechas, poner_fecha

BASE = 'https://propo.es'
WAITLIST = 'https://formsubmit.co/ajax/425c43fd10ad019d95c18d703d32ca8e'
# Copia de cada alta en la base de datos de PROPO (Supabase, función join_waitlist). La clave es la «publishable»: pública por diseño.
SB_URL = 'https://ksaaxvbwpjligtnycwva.supabase.co'
SB_KEY = 'sb_publishable_yK18__uqE4HddIDTri_n-w_OGrfwAjm'
MIN_DATOS = 10          # adjudicaciones (12 meses) + abiertas para publicar una página sector × provincia
MIN_ORG = 5             # ídem para un organismo
MIN_MUN = 5             # ídem para un municipio
MAX_LISTA = 100         # licitaciones abiertas que se listan como máximo en una página
MAX_IMPORTE = 1e9       # importes iguales o mayores son errores del origen (acuerdos marco de TED con valores absurdos)
ARCHIVO_DIAS = 60       # días que sigue publicada la ficha de una licitación cerrada
REGISTRO_DIAS = 180     # días que se recuerda la dirección de una ficha que ya no sale, para redirigirla a su copia

T_ID, T_TITLE, T_BUYER, T_CITY, T_CPV, T_DEADLINE, T_VALUE, T_NUTS, T_PUB, T_NATURE, T_URL, T_DOCS, T_CRIT, T_REF, T_PROC, T_DUR, T_LABEL, T_REQS, T_BUDGET, T_LOTS, T_DESC = range(21)
A_ID, A_DATE, A_TITLE, A_BUYER, A_CPV, A_NUTS, A_NATURE, A_PROC, A_OFFERS, A_SME, A_BUDGET, A_AMOUNT, A_LOW, A_HIGH, A_WINNERS, A_DUR, A_START, A_REF, A_LINK = range(19)
PERSONA = 'Persona física (autónomo)'
MESES = ['ene.', 'feb.', 'mar.', 'abr.', 'may.', 'jun.', 'jul.', 'ago.', 'sept.', 'oct.', 'nov.', 'dic.']
MESES_L = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre']
NATURALEZA = {'services': 'Servicios', 'supplies': 'Suministros', 'works': 'Obras'}
SEC = {s[0]: s for s in SECTORES}
REPETIDOS = set()   # títulos que se repiten entre licitaciones: se distinguen con el expediente o el organismo
PROV = {p[0]: p for p in PROVINCIAS}
ORGS = {}           # clave -> {'nombre', 'prov', 'ruta', 'idiomas'}  (organismos con página)
ALIAS_MUN = {}      # (slug, provincia) de una variante fusionada -> municipio
MUNS = {}           # (slug, provincia) -> {'nombre', 'prov', 'ruta', 'idiomas'}  (municipios con página)
LANG = 'es'         # idioma de la página que se está generando


# ---------------------------------------------------------------- idioma

# El dato «pyme» de cada adjudicación lo marca el organismo y a menudo está mal (grandes grupos marcados como pyme): no se publica.
MOSTRAR_PYMES = False

def _(es, ca=None, eu=None):
    if LANG == 'ca' and ca is not None:
        return ca
    if LANG == 'eu' and eu is not None:
        return eu
    return es


def idiomas_de(prov):
    """Idiomas en que se publica una página ligada a una provincia."""
    reg = PROV[prov][1] if prov in PROV else ''
    return ['es'] + [l for l in ('ca', 'eu') if reg in REGIONES[l]]


def en_idioma(ruta, lang=None):
    lang = lang or LANG
    return ruta if lang == 'es' else f'/{lang}{ruta}'


def snom(sec):
    return _(sec[2], SECTORES_CA[sec[0]][0], SECTORES_EU[sec[0]])


def sde(sec):
    """«de limpieza» / «de neteja» / «Garbiketa arloko»."""
    return _(sec[3], SECTORES_CA[sec[0]][1], SECTORES_EU[sec[0]] + ' arloko')


def pnom(p):
    return _(p, PROVINCIAS_CA.get(p, p), PROVINCIAS_EU.get(p, p))


def en_lugar(nombre, nombre_local=None):
    """«en Madrid» / «a Barcelona» / «Bizkaian» (en euskera solo para provincias con inesivo conocido)."""
    n = nombre_local or nombre
    return _(f'en {n}', ca_a(n), INESIVO_EU.get(nombre, n))


def com(reg):
    return _(COMUNIDADES[reg], COMUNIDADES_CA.get(reg, COMUNIDADES[reg]), COMUNIDADES_EU.get(reg, COMUNIDADES[reg]))


def eu_n(n, nombre):
    """«lizitazio bat» / «12 lizitazio» (en euskera el sustantivo no cambia tras un número)."""
    return f'{nombre} bat' if n == 1 else f'{num(n)} {nombre}'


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
        return f'{x / 1e9:,.1f} {"mila" if LANG == "eu" else "mil"} M€'.replace(',', 'X').replace('.', ',').replace('X', '.')
    if x >= 1e6:
        return f'{x / 1e6:,.1f} M€'.replace(',', 'X').replace('.', ',').replace('X', '.')
    return f'{round(x):,} €'.replace(',', '.')


def num(x):
    return f'{x:,}'.replace(',', '.')


def dec(x):
    return f'{x:.1f}'.replace('.', ',')


def pct(x):
    return f'%{round(x * 100)}' if LANG == 'eu' else f'{round(x * 100)} %'


def fecha(s, largo=False):
    try:
        d = dt.date.fromisoformat(s[:10])
    except (TypeError, ValueError):
        return ''
    if LANG == 'eu':
        return f'{d.year}/{d.month:02}/{d.day:02}'
    if LANG == 'ca':
        if largo:
            m = MESES_CA_L[d.month - 1]
            return f"{d.day} {'d’' if m[0] in 'ao' else 'de '}{m} de {d.year}"
        return f'{d.day} {MESES_CA[d.month - 1]} {d.year}'
    return f'{d.day} de {MESES_L[d.month - 1]} de {d.year}' if largo else f'{d.day} {MESES[d.month - 1]} {d.year}'


def hora(s):
    return s[11:16] if s and len(s) >= 16 and s[11:16] not in ('00:00', '23:59') else ''


def plural(n, uno, varios):
    return f'{num(n)} {uno if n == 1 else varios}'


def duracion(m):
    """Duración en meses como la escribe la app: «15 días», «1,5 meses», «2 años» (no «0.5 meses»)."""
    m = float(m)
    if m >= 12 and (m / 12).is_integer():
        return f'{int(m / 12)} {"año" if m == 12 else "años"}'
    if m < 1:
        return f'{round(m * 30)} días'
    v = int(m) if m.is_integer() else str(m).replace('.', ',')
    return f'{v} {"mes" if m == 1 else "meses"}'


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


# Arranques que no dicen nada («El contrato tiene por objeto la prestación del…», «Contractació per procediment obert… del…»):
# se quitan para que el título empiece por lo que se contrata. Igual que tidyTitle() en la aplicación. La dirección de
# cada ficha sigue saliendo del título original (url_licitacion), para no cambiar URLs ya indexadas.
_DE = r"(?:(?:de\s+las|de\s+los|de\s+les|de\s+la|dels|del|de)\b\s*|d['’]\s*)"   # las formas largas primero: «de las» no es «de la» + «s»
_LEAD = (r"^(?:el\s+|la\s+)?(?:presente?\s+)?(?:contrato|contracte|contractaci[oó]|licitaci[oó]n|objeto\s+de(?:l|\s+la)\s+(?:presente\s+)?(?:contrato|contrataci[oó]n|licitaci[oó]n)|l['’]\s*objecte\s+del\s+(?:present\s+)?contracte)"
         r"(?:,[^,]{0,40},)?(?:\s+tiene\s+por\s+objeto|\s+t[eé]\s+per\s+objecte|\s+ser[aá]|\s+ser[aà]|\s+[eé]s|\s+consiste\s+en|\s+consisteix\s+en|\s*:)\s+")
_PROC = (r"(?:\s+(?:por|per)\s+(?:procedimiento|procediment)\s+(?:abierto|obert)(?:\s+(?:simplificado|simplificat|sumario|sumari|abreviado|abreujat))?"
         r"(?:,?\s+(?:sujeto|subjecte)\s+a\s+(?:regulaci[oó]n\s+armonizada|regulaci[oó]\s+harmonitzada),?)?)?")
_TIT1 = re.compile(_LEAD + r"(?:la\s+|el\s+|l['’]\s*|un\s+|una\s+)?(?:(?:prestaci[oó]n?|contrataci[oó]n|contractaci[oó]|realitzaci[oó]|realizaci[oó]n|ejecuci[oó]n|execuci[oó])\s+" + _DE
                   + r"|prestar\s+(?:el\s+|la\s+|els\s+|les\s+)?)?(?:la\s+|el\s+|un\s+|una\s+)?", re.I)
_TIT2 = re.compile(r"^(?:el|la|los|las)\s+(?=(?:servicios?|suministros?|obras?|ejecuci[oó]n|adquisici[oó]n)\b)", re.I)
_TIT3 = re.compile(r"^(?:la\s+|el\s+)?(?:contrataci[oó]n|contractaci[oó]|prestaci[oó]n?|contrato(?:\s+(?:para\s+la|de)\s+prestaci[oó]n)?)" + _PROC + r",?\s+" + _DE
                   + r"(?=(?:servicios?|suministros?|obras?|servei|serveis|subministraments?|obres)\b)", re.I)
# Código de expediente delante del objeto («AUG-2026-0091:», «P.A.S.A. 109/2026.», «540/ISE/2026/CA»): con al menos
# una cifra y un separador; no toca «COVID-19…», «100.000 bolsas…» ni «2 vehículos…». Igual que tidyTitle() en la app.
_TOK = r"[A-Za-z0-9][A-Za-z0-9./_\-]{3,}[A-Za-z0-9](?<![A-Za-z]{6})"
_CODE = (r"(?:expte\.?:?\s*)?(?=[A-Za-z0-9./_\-]*\d)(?=[A-Za-z0-9./_\-]*(?:[/_\-]|[A-Za-z]\d|\d[A-Za-z]))(?![A-Za-z]{2,}-\d{1,2}\b)"
         + _TOK)
_TIT0 = re.compile(r"^(?:(?:" + _CODE + r"|(?:[A-Z]\.){2,5}\s+\d[\d/]*)\s*[.:]?\s*(?:\([A-Za-z0-9][^)]{2,20}\)\s*)?[-–:]?\s+)+", re.I)


def titulo_lic(t):
    """Título de una licitación para mostrar: en frase si venía en mayúsculas y sin el arranque de trámite."""
    s = re.sub(r'\s+', ' ', t or '').strip()
    # Los títulos de la Plataforma llegan cortados a 200 caracteres, a veces a media palabra: se corta en la última
    # palabra entera, sin dejar un «de» o una coma colgando, y se marca con «…» (igual que tidyTitle() en la app).
    if len(s) >= 200 and s.rfind(' ') > 100:
        s = s[:s.rfind(' ')]
        s = re.sub(r'[\s,;:(\-–]+$', '', s)
        s = re.sub(r'(?:\s(?:de|del|la|las|el|los|y|e|i|o|u|en|a|al|para|con|por|les|els|dels|amb|un|una|unos|unas|que|su|sus))+$', '', s, flags=re.I)
        s = re.sub(r'[\s,;:(\-–]+$', '', s) + '…'
    s = mayus(s)
    out = _TIT3.sub('', _TIT2.sub('', _TIT1.sub('', _TIT0.sub('', s, count=1), count=1), count=1), count=1)
    if len(out) < 15:
        return s
    return out[:1].upper() + out[1:]


MENORES ={'de', 'del', 'la', 'las', 'los', 'el', 'y', 'i', 'e', 'en', 'les', 'els', 'da', 'do', 'das', 'dos', 'a', 'o', 'al', 'sa', 'es', 'ses', 'so'}


def titulo_propio(t):
    """«L'HOSPITALET DE LLOBREGAT» -> «L'Hospitalet de Llobregat»."""
    t = re.sub(r'\s+', ' ', (t or '')).strip()
    if not t or not t.isupper():
        return t
    out = []
    for i, w in enumerate(t.lower().split(' ')):
        if i and w in MENORES:
            out.append(w)
        else:
            w = re.sub(r"(^|[-'’/(])(\w)", lambda m: m.group(1) + m.group(2).upper(), w)
            w = re.sub(r"\b([DdLl])'(\w)", lambda m: m.group(1).lower() + "'" + m.group(2).upper(), w) if i else w
            out.append(w)
    return ' '.join(out)


def lugar_de(r):
    c = (r[T_CITY] or '').strip()
    if not c or norm(c) in ('no consta', 'espana'):
        return ''
    return titulo_propio(c)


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


TIPOS_T = {
    'ayuntamientos y mancomunidades': ('ajuntaments i mancomunitats', 'udalak eta mankomunitateak'),
    'diputaciones, cabildos y consejos comarcales': ('diputacions, cabildos i consells comarcals', 'foru aldundiak eta kontseiluak'),
    'hospitales y servicios de salud': ('hospitals i serveis de salut', 'ospitaleak eta osasun-zerbitzuak'),
    'centros educativos y universidades': ('centres educatius i universitats', 'ikastetxeak eta unibertsitateak'),
    'la Administración del Estado y sus empresas': ("l'Administració de l'Estat i les seves empreses", 'Estatuko Administrazioa eta haren enpresak'),
    'la comunidad autónoma': ('la comunitat autònoma', 'autonomia-erkidegoa'),
    'otros organismos y empresas públicas': ('altres organismes i empreses públiques', 'beste erakunde eta enpresa publiko batzuk'),
}


def tipo_t(t):
    return _(t, *TIPOS_T.get(t, (t, t)))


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
REQ_T = {
    'volumen anual de negocio': ('volum anual de negoci', 'urteko negozio-bolumena'),
    'seguro de responsabilidad civil': ('assegurança de responsabilitat civil', 'erantzukizun zibileko asegurua'),
    'clasificación empresarial': ('classificació empresarial', 'enpresa-sailkapena'),
    'experiencia en contratos parecidos': ('experiència en contractes semblants', 'antzeko kontratuetako esperientzia'),
    'certificados de calidad o medioambientales': ('certificats de qualitat o mediambientals', 'kalitate- edo ingurumen-ziurtagiriak'),
    'personal técnico o titulaciones concretas': ('personal tècnic o titulacions concretes', 'langile teknikoak edo titulazio jakinak'),
    'medios materiales o maquinaria': ('mitjans materials o maquinària', 'baliabide materialak edo makineria'),
}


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


def clave_org(nombre):
    return slug(nombre, 80)


def url_org(nombre):
    o = ORGS.get(clave_org(nombre))
    if not o:
        return ''
    return en_idioma(o['ruta'], LANG if LANG in o['idiomas'] else 'es')


def url_mun(nombre, prov):
    m = MUNS.get((slug(limpiar_mun(nombre)), prov)) or ALIAS_MUN.get((slug(nombre), prov))
    if not m:
        return ''
    return en_idioma(m['ruta'], LANG if LANG in m['idiomas'] else 'es')


def enlace_org(nombre, n=None):
    u = url_org(nombre)
    t = e(recortar(nombre, n) if n else nombre)
    return f'<a href="{u}">{t}</a>' if u else t


RX_AYTO = re.compile(r"^(?:alcald[ií]a(?: presidencia)? del |pleno del |junta de gobierno(?: local)? del )?(?:excmo\.? |ilmo\.? )?(?:ayuntamiento|ajuntament|concello|udala) (de la |de les |de l['’]|del |dels |de |d['’])?(.+)$", re.I)
RX_CARGO = re.compile(r"\s*[-–(,]\s*(ayuntamiento|ajuntament|concello|udala|alacant|murcia|la rioja|junta|alcald|concejal|pleno|teniente|[aá]rea|secretar|presiden|gerente|servicio|departamento|delegad|regidor|tinent|comisi|mesa|[oó]rgano|contrataci|alicante|valencia|castell[oó]n|barcelona|girona|lleida|tarragona|madrid|sevilla|m[aá]laga|c[aá]diz|granada|almer[ií]a|huelva|ja[eé]n|c[oó]rdoba|provincia|bizkaia|gipuzkoa|[aá]lava|navarra).*$", re.I)


def limpiar_mun(c):
    """Quita cargos y provincias pegados al nombre y recoloca el artículo: «Cabezas de San Juan (Las)» -> «Las Cabezas de San Juan»."""
    c = RX_CARGO.sub('', c or '').strip(' .-–')
    m = re.match(r"^(.*?)\s*\((las|los|la|el|les|els|l['’]|o|a|os|as)\)$", c, re.I)
    if m:
        art = m.group(2)
        c = (art.capitalize() + ('' if art.endswith(("'", '’')) else ' ') + m.group(1)).strip()
    return re.sub(r'\s*\([^)]*\)$', '', c).strip()


def nombre_municipio(buyer):
    """«Ajuntament del Prat de Llobregat» -> «El Prat de Llobregat»; «Ayuntamiento de Bilbao-Concejal…» -> «Bilbao»."""
    b = re.sub(r'\s+', ' ', buyer).strip()
    m = RX_AYTO.match(b)
    if not m:
        return ''
    art = (m.group(1) or '').strip().lower()
    c = limpiar_mun(m.group(2))
    c = re.sub(r"^(la )?(muy noble,? )?(leal )?(villa|ciudad|vila) (de |d['’])", '', c, flags=re.I).strip()
    c = titulo_propio(c)
    if art and art not in ('de', "d'", 'd’') and not re.match(r"(la|las|les|el|els|los)\s|l['’]", c, re.I) and not re.match(r'(villa|ciudad|vila)\s', m.group(2), re.I):
        c = {'de la': 'La ', 'de les': 'Les ', 'del': 'El ', 'dels': 'Els '}.get(art, "L'") + c
    return c[:1].upper() + c[1:]


NO_MUNICIPIO = re.compile(r'\d|varios|varias|diversos|todo el|toda la|provincia|comunidad|comunitat|españa|espanya|nacional|término|terme|^c/|calle|avda|avenida|ver pliego|según|segun', re.I)


def municipio_valido(c, prov):
    if not c or len(c) > 45 or NO_MUNICIPIO.search(c):
        return False
    n = norm(c)
    return n not in {norm(x) for x in COMUNIDADES.values()} and n not in ('no consta', 'espana')


# ---------------------------------------------------------------- datos
def claves_dup(r):
    """Señales de que dos filas son la misma licitación: organismo + título, organismo + plazo + importe, organismo + expediente.
    Plazo e importe solos no bastan: el mismo día cierran muchas de 30.000 € o 220.000 € de organismos distintos, y sin
    plazo (sistemas dinámicos) coincidían todas las de 5 millones. Se escondían licitaciones reales y su ficha daba 404."""
    dia = (r[T_DEADLINE] or '')[:10]
    org = norm(r[T_BUYER])[:40]
    claves = {('t', org, re.sub(r'^[0-9/ -]+', '', norm(r[T_TITLE]))[:70])}
    if importe(r) and dia:
        claves.add(('v', dia, round(importe(r)), org[:15]))
    if r[T_REF] and len(r[T_REF]) >= 4:
        claves.add(('r', org, norm(r[T_REF])))
    return claves


def deduplicar(filas):
    """La misma licitación puede llegar por la Plataforma del Estado, la autonómica y TED, o repetirse al ampliar el plazo.
    Se deja una: la publicada más tarde y, a igualdad, la que trae importe y no viene de TED (trae más datos)."""
    fuente = {'p': 0, 'a': 1, 't': 2}
    pref = sorted(filas, key=lambda r: ((r[T_PUB] or ''), -fuente.get(r[T_ID][:1], 3), importe(r) > 0), reverse=True)
    vistos, out = set(), []
    for r in pref:
        claves = claves_dup(r)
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
        # Un plazo a más de 400 días de la publicación (2031, 2226…) es un error del anuncio o el fin del contrato:
        # se trata como «sin fecha límite publicada», igual que en la aplicación (live.ts).
        for r in tenders:
            try:
                if r[T_DEADLINE] and r[T_PUB] and (dt.date.fromisoformat(r[T_DEADLINE][:10]) - dt.date.fromisoformat(r[T_PUB][:10])).days > 400:
                    r[T_DEADLINE] = ''
            except ValueError:
                pass
        self.todas = tenders              # también las copias repetidas: sus fichas viejas redirigen a la que se publica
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

        # Organismos: se agrupan por el nombre normalizado
        self.org_adj, self.org_ab = defaultdict(list), defaultdict(list)
        nombres, provs = defaultdict(Counter), defaultdict(Counter)
        for a in self.adj:
            k = clave_org(a[1])
            if k:
                self.org_adj[k].append(a)
                nombres[k][re.sub(r'\s+', ' ', a[1]).strip()] += 1
                p = prov_of(a[0][A_NUTS])
                if p:
                    provs[k][p] += 1
        for r in self.abiertas:
            k = clave_org(r[T_BUYER])
            if k:
                self.org_ab[k].append(r)
                nombres[k][re.sub(r'\s+', ' ', r[T_BUYER]).strip()] += 2   # el nombre de los anuncios suele venir mejor escrito
                p = prov_of(r[T_NUTS])
                if p:
                    provs[k][p] += 1
        self.orgs = {}
        for k in sorted(set(self.org_adj) | set(self.org_ab)):   # ordenado: si no, las listas salen distintas cada vez
            if len(self.org_adj[k]) + len(self.org_ab[k]) >= MIN_ORG:
                nombre = max(nombres[k].items(), key=lambda x: (x[1], not x[0].isupper(), x[0]))[0]
                p = provs[k].most_common(1)[0][0] if provs[k] else None
                self.orgs[k] = {'nombre': titulo_propio(nombre), 'prov': p, 'ruta': f'/licitaciones/organismo/{k}/',
                                'idiomas': idiomas_de(p) if p else ['es'], 'n': len(self.org_adj[k]) + len(self.org_ab[k])}

        # Municipios: lugar de ejecución de las licitaciones abiertas + adjudicaciones de su ayuntamiento
        self.mun_ab, self.mun_adj = defaultdict(list), defaultdict(list)
        mnombres = defaultdict(Counter)
        for r in self.abiertas:
            p, c = prov_of(r[T_NUTS]), limpiar_mun(lugar_de(r))
            ayto = nombre_municipio(r[T_BUYER])
            if ayto and municipio_valido(ayto, p):
                c = ayto      # si convoca un ayuntamiento, el municipio es el suyo (el lugar a veces trae solo la provincia)
            if p and municipio_valido(c, p):
                k = (slug(c), p)
                self.mun_ab[k].append(r)
                mnombres[k][c] += 2
        for a in self.adj:
            c = nombre_municipio(a[1])
            p = prov_of(a[0][A_NUTS])
            if c and p:
                if municipio_valido(c, p):
                    k = (slug(c), p)
                    self.mun_adj[k].append(a)
                    mnombres[k][c] += 1
        # Un mismo nombre en varias provincias: si una de ellas es residual (<30 % de la principal), es un error de NUTS y se fusiona
        por_slug, alias = defaultdict(list), {}
        for k in sorted(set(self.mun_ab) | set(self.mun_adj)):
            por_slug[k[0]].append(k)
        for s_, ks in por_slug.items():
            if len(ks) > 1:
                ks.sort(key=lambda k: -(len(self.mun_ab[k]) + len(self.mun_adj[k])))
                top = len(self.mun_ab[ks[0]]) + len(self.mun_adj[ks[0]])
                for k in ks[1:]:
                    if len(self.mun_ab[k]) + len(self.mun_adj[k]) < 0.3 * top:
                        self.mun_ab[ks[0]] += self.mun_ab.pop(k, [])
                        self.mun_adj[ks[0]] += self.mun_adj.pop(k, [])
                        mnombres[ks[0]].update(mnombres.pop(k, {}))
                        alias[k] = ks[0]
        validos = [k for k in sorted(set(self.mun_ab) | set(self.mun_adj)) if k[0] and len(self.mun_ab[k]) + len(self.mun_adj[k]) >= MIN_MUN]
        repes = Counter(k[0] for k in validos)
        self.muns = {}
        for k in validos:
            nombre = max(mnombres[k].items(), key=lambda x: (x[1], not x[0].isupper(), x[0]))[0]
            s = k[0] if repes[k[0]] == 1 else f'{k[0]}-{slug(k[1])}'
            self.muns[k] = {'nombre': nombre, 'prov': k[1], 'ruta': f'/licitaciones/municipio/{s}/', 'idiomas': idiomas_de(k[1]),
                            'n': len(self.mun_ab[k]) + len(self.mun_adj[k])}
        cortos = Counter(recortar(o['nombre'], 70) for o in self.orgs.values())
        for o in self.orgs.values():
            o['corto'] = recortar(o['nombre'], 70) if cortos[recortar(o['nombre'], 70)] == 1 else o['nombre']
        ALIAS_MUN.clear()
        ALIAS_MUN.update({k: self.muns[t] for k, t in alias.items() if t in self.muns})
        ORGS.clear()
        ORGS.update(self.orgs)
        MUNS.clear()
        MUNS.update(self.muns)
        self.orgs_p, self.muns_p = defaultdict(list), defaultdict(list)
        for k, o in self.orgs.items():
            if o['prov']:
                self.orgs_p[o['prov']].append(k)
        for k, m in self.muns.items():
            self.muns_p[m['prov']].append(k)
        for d in (self.orgs_p, self.muns_p):
            for p in d:
                d[p].sort(key=lambda k: -(self.orgs if d is self.orgs_p else self.muns)[k]['n'])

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


def sectores_de(adj, ab):
    """[(sector, adjudicadas, abiertas)] ordenado por volumen."""
    c_adj, c_ab = Counter(), Counter()
    for r, _, _ in adj:
        for s in sectores_of([r[A_CPV]]):
            c_adj[s] += 1
    for r in ab:
        for s in sectores_of(r[T_CPV] or []):
            c_ab[s] += 1
    return sorted(((SEC[s], c_adj[s], c_ab[s]) for s in set(c_adj) | set(c_ab)), key=lambda x: (-(x[1] + x[2]), x[0][2]))


# ---------------------------------------------------------------- piezas de HTML
LOGO = ('<svg viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="8" fill="#0B1730"/>'
        '<path fill="#fff" fill-rule="evenodd" d="M9 7.5h8.2a6.3 6.3 0 0 1 0 12.6H13.6V25H9zM13.6 11.4v4.8h3.4a2.4 2.4 0 0 0 0-4.8z"/>'
        '<path fill="#1463FF" d="M13.6 16.2h3.9l-3.9 3.9z"/></svg>')
FAVICON = 'data:image/svg+xml,' + LOGO.replace(' aria-hidden="true"', " xmlns='http://www.w3.org/2000/svg'").replace('"', "'").replace('#', '%23').replace('<', '%3C').replace('>', '%3E')
ORG = {'@type': 'Organization', '@id': BASE + '/#org', 'name': 'PROPO', 'url': BASE + '/', 'logo': BASE + '/licitaciones/logo.png',
       'email': 'hola@propo.es', 'sameAs': ['https://www.linkedin.com/company/propo-es/']}


def pagina(titulo, descripcion, ruta, cuerpo, migas, extra_ld=(), indexar=True, cambiado=None, alternas=None):
    """alternas: idiomas en que existe la misma página (misma ruta con prefijo /ca o /eu)."""
    url = BASE + ruta
    ld = [{'@context': 'https://schema.org', '@type': 'WebPage', 'name': titulo, 'url': url, 'description': descripcion,
           'inLanguage': f'{LANG}-ES', 'dateModified': cambiado or MARCA, 'publisher': ORG,
           'breadcrumb': {'@type': 'BreadcrumbList', 'itemListElement': [
               {'@type': 'ListItem', 'position': i + 1, 'name': n, 'item': BASE + u} for i, (n, u) in enumerate(migas)]}},
          *[dict(x, **{'@context': 'https://schema.org'}) for x in extra_ld]]
    miga = ' <span aria-hidden="true">›</span> '.join(
        f'<a href="{e(u)}">{e(n)}</a>' if i < len(migas) - 1 else f'<span aria-current="page">{e(recortar(n, 60))}</span>'
        for i, (n, u) in enumerate(migas))
    robots = '' if indexar else '<meta name="robots" content="noindex,follow">\n'
    ld_txt = json.dumps(ld, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    base_es = ruta[3:] if LANG != 'es' else ruta
    hreflang, selector = '', ''
    if alternas and len(alternas) > 1:
        hreflang = ''.join(f'<link rel="alternate" hreflang="{l}" href="{BASE}{en_idioma(base_es, l)}">\n' for l in alternas)
        hreflang += f'<link rel="alternate" hreflang="x-default" href="{BASE}{base_es}">\n'
        selector = '<nav class="idiomas" aria-label="Idioma">' + ''.join(
            f'<span lang="{l}">{NOMBRE_IDIOMA[l]}</span>' if l == LANG else f'<a href="{en_idioma(base_es, l)}" hreflang="{l}" lang="{l}">{NOMBRE_IDIOMA[l]}</a>'
            for l in alternas) + '</nav>'
    inicio = en_idioma('/licitaciones/')
    nav = _(f'<a href="/licitaciones/">Licitaciones</a><a href="/guias/">Guías</a><a href="/herramientas/">Herramientas</a><a href="/sobre-propo/">Qué es PROPO</a><a class="btn btn-sm" href="#avisame">Apúntate gratis</a>',
            f'<a href="{inicio}">Licitacions</a><a href="/herramientas/">Eines</a><a href="/sobre-propo/">Què és PROPO</a><a class="btn btn-sm" href="#avisame">Apunta’t gratis</a>',
            f'<a href="{inicio}">Lizitazioak</a><a href="/herramientas/">Tresnak</a><a href="/sobre-propo/">Zer da PROPO</a><a class="btn btn-sm" href="#avisame">Eman izena doan</a>')
    pie_txt = _('Encuentra licitaciones públicas para tu empresa y prepara la oferta con IA. Pensado para pymes y autónomos. Abrimos el 15 de enero de 2027.',
                'Troba licitacions públiques per a la teva empresa i prepara l’oferta amb IA. Pensat per a pimes i autònoms. Obrim el 15 de gener de 2027.',
                'Aurkitu zure enpresarako lizitazio publikoak eta prestatu eskaintza AArekin. ETE eta autonomoentzat pentsatua. 2027ko urtarrilaren 15ean irekiko dugu.')
    pie_nota = _('Datos públicos de la Plataforma de Contratación del Sector Público, las plataformas autonómicas y TED (Diario Oficial de la UE), actualizados automáticamente varias veces al día. Son orientativos: antes de presentarte, consulta siempre el anuncio oficial.',
                 'Dades públiques de la Plataforma de Contractació del Sector Públic, les plataformes autonòmiques i TED (Diari Oficial de la UE), actualitzades automàticament diverses vegades al dia. Són orientatives: abans de presentar-te, consulta sempre l’anunci oficial.',
                 'Sektore Publikoaren Kontratazio Plataformako, plataforma autonomikoetako eta TEDeko (EBko Aldizkari Ofiziala) datu publikoak, egunean hainbat aldiz automatikoki eguneratuak. Orientagarriak dira: aurkeztu aurretik, begiratu beti iragarki ofiziala.')
    pie_nav = _('<p><strong>Explora</strong></p><p><a href="/licitaciones/">Licitaciones por sector</a><br><a href="/licitaciones/#provincias">Licitaciones por provincia</a><br><a href="/buscador-licitaciones/">Buscador de licitaciones</a><br><a href="/herramientas/">Herramientas gratis</a></p><p><strong>Prepara tu oferta</strong></p><p><a href="/preparar-licitaciones/">Preparar licitaciones</a><br><a href="/licitaciones-con-ia/">Licitaciones con IA</a><br><a href="/memoria-tecnica-licitacion/">Memoria técnica</a><br><a href="/licitaciones-para-pymes/">Licitaciones para pymes</a><br><a href="/guias/">Guías para licitar</a></p><p><a href="/sobre-propo/">Qué es PROPO</a><br><a href="/privacidad/">Privacidad</a><br><a href="/ca/licitaciones/" hreflang="ca">En català</a> · <a href="/eu/licitaciones/" hreflang="eu">Euskaraz</a><br><a href="mailto:hola@propo.es">hola@propo.es</a></p>',
                f'<p><strong>Explora</strong></p><p><a href="{inicio}">Licitacions per província</a><br><a href="/licitaciones/" hreflang="es">Totes les licitacions d’Espanya</a><br><a href="/herramientas/">Eines gratuïtes</a><br><a href="/sobre-propo/">Què és PROPO</a><br><a href="/privacidad/">Privacitat</a><br><a href="mailto:hola@propo.es">hola@propo.es</a></p>',
                f'<p><strong>Arakatu</strong></p><p><a href="{inicio}">Lizitazioak lurraldeka</a><br><a href="/licitaciones/" hreflang="es">Espainiako lizitazio guztiak</a><br><a href="/herramientas/">Doako tresnak</a><br><a href="/sobre-propo/">Zer da PROPO</a><br><a href="/privacidad/">Pribatutasuna</a><br><a href="mailto:hola@propo.es">hola@propo.es</a></p>')
    return f'''<!doctype html>
<html lang="{LANG}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(titulo)}</title>
<meta name="description" content="{e(descripcion)}">
{robots}<link rel="canonical" href="{e(url)}">
{hreflang}<meta property="og:type" content="website">
<meta property="og:site_name" content="PROPO">
<meta property="og:locale" content="{LOCALE[LANG]}">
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
<link rel="stylesheet" href="/licitaciones/estilo.css?v=4">
<script type="application/ld+json">{ld_txt}</script>
</head>
<body>
<header class="top"><div class="wrap top-in">
  <a class="logo" href="{inicio}" aria-label="PROPO · {_('licitaciones', 'licitacions', 'lizitazioak')}">{LOGO}<span>PROPO</span></a>
  <nav class="menu" aria-label="{_('Principal', 'Principal', 'Nagusia')}">{nav}</nav>
</div></header>
<main class="wrap">
{selector}<nav class="migas" aria-label="{_('Estás en', 'Ets a', 'Hemen zaude')}">{miga}</nav>
{cuerpo}
</main>
<footer class="pie"><div class="wrap pie-in">
  <div>
    <a class="logo logo-pie" href="/">{LOGO}<span>PROPO</span></a>
    <p>{pie_txt}</p>
    <p class="nota">{pie_nota}</p>
  </div>
  <nav aria-label="{_('Más', 'Més', 'Gehiago')}">{pie_nav}</nav>
</div></footer>
<script src="/licitaciones/avisame.js?v=4" defer></script>
</body>
</html>
'''


def cta(titulo, texto, sector='', provincia=''):
    checks = _(['Alertas con las licitaciones que encajan con tu empresa', 'El pliego resumido en lenguaje claro: qué piden y si cumples',
                'La oferta preparada con IA: memoria técnica, documentación y anexos', 'Tú revisas, firmas y presentas'],
               ['Alertes amb les licitacions que encaixen amb la teva empresa', 'El plec resumit en llenguatge clar: què demanen i si compleixes',
                'L’oferta preparada amb IA: memòria tècnica, documentació i annexos', 'Tu revises, signes i presentes'],
               ['Zure enpresari egokitzen zaizkion lizitazioen alertak', 'Plegua hizkuntza argian laburtuta: zer eskatzen duten eta betetzen duzun',
                'Eskaintza AArekin prestatuta: memoria teknikoa, dokumentazioa eta eranskinak', 'Zuk berrikusi, sinatu eta aurkeztu'])
    return f'''<section class="cta" id="avisame" aria-labelledby="cta-t">
  <div class="cta-txt">
    <h2 id="cta-t">{e(titulo)}</h2>
    <p>{texto}</p>
    <ul class="checks">{''.join(f'<li>{c}</li>' for c in checks)}</ul>
  </div>
  <form class="cta-form" data-sector="{e(sector)}" data-provincia="{e(provincia)}" novalidate>
    <p class="cta-fecha">{_('Abrimos el <strong>15 de enero</strong>. Apúntate y entra de los primeros.', 'Obrim el <strong>15 de gener</strong>. Apunta’t i entra dels primers.', '<strong>Urtarrilaren 15ean</strong> irekiko dugu. Eman izena eta sartu lehenengoen artean.')}</p>
    <label for="wl-email">{_('Correo de tu empresa', 'Correu de la teva empresa', 'Zure enpresaren helbide elektronikoa')}</label>
    <input id="wl-email" name="email" type="email" autocomplete="email" inputmode="email" placeholder="{_('tu@empresa.com', 'tu@empresa.cat', 'zu@enpresa.eus')}" required>
    <input name="_honey" type="text" class="oculto" tabindex="-1" autocomplete="off" aria-hidden="true">
    <button class="btn" type="submit">{_('Avísame', 'Avisa’m', 'Abisatu')}</button>
    <p class="cta-msg" role="status" aria-live="polite"></p>
    <p class="cta-legal">{_('Solo usaremos tu correo para avisarte del lanzamiento de PROPO. <a href="/privacidad/">Privacidad</a>.', 'Només farem servir el teu correu per avisar-te del llançament de PROPO. <a href="/privacidad/">Privacitat</a>.', 'Zure helbidea PROPOren abiaraztearen berri emateko bakarrik erabiliko dugu. <a href="/privacidad/">Pribatutasuna</a>.')}</p>
  </form>
</section>'''


def cifras_html(items):
    return '<div class="cifras">' + ''.join(f'<div class="cifra"><b>{v}</b><span>{e(t)}</span></div>' for v, t in items) + '</div>' if items else ''


def lista_licitaciones(filas, hoy, maximo=MAX_LISTA, mas_texto='', sin_org=False):
    out = []
    for r in filas[:maximo]:
        imp = importe(r)
        p = prov_of(r[T_NUTS]) or ''
        lugar = lugar_de(r)
        lugar_html = ''
        if lugar:
            u = url_mun(lugar, p)
            lugar_html = f'<a href="{u}">{e(lugar)}</a>' if u else e(lugar)
        elif p:
            lugar_html = e(pnom(p))
        plazo = ''
        if r[T_DEADLINE]:
            dias = (dt.date.fromisoformat(r[T_DEADLINE][:10]) - hoy).days
            plazo = (_('Cierra el ', 'Tanca el ', 'Epemuga: ') + fecha(r[T_DEADLINE])
                     + (_(' (hoy)', ' (avui)', ' (gaur)') if dias == 0 else _(' (mañana)', ' (demà)', ' (bihar)') if dias == 1
                        else _(f' · quedan {dias} días', f' · queden {dias} dies', f' · {dias} egun falta') if 0 < dias <= 15 else ''))
        out.append(f'<li class="lic"><a class="lic-t" href="{url_licitacion(r)}"' + (' hreflang="es"' if LANG != 'es' else '') + f'>{e(recortar(titulo_lic(r[T_TITLE]), 150))}</a>'
                   f'<div class="lic-m">{"" if sin_org else f"<span>{enlace_org(r[T_BUYER], 90)}</span>"}{f"<span>{lugar_html}</span>" if lugar_html else ""}</div>'
                   f'<div class="lic-d"><span class="imp">{eur(imp) if imp else _("Importe no publicado", "Import no publicat", "Zenbatekoa argitaratu gabe")}</span>'
                   + (f'<span class="plazo">{e(plazo)}</span>' if plazo else f'<span>{_("Sin fecha límite publicada", "Sense data límit publicada", "Epemugarik argitaratu gabe")}</span>') + '</div></li>')
    mas = ''
    if len(filas) > maximo:
        resto = num(len(filas) - maximo)
        mas = (f'<p class="mas">{_(f"Y <strong>{resto} más</strong>.", f"I <strong>{resto} més</strong>.", f"Eta beste <strong>{resto}</strong>.")} '
               f'{mas_texto or _("En PROPO las verás todas, filtradas para tu empresa.", "A PROPO les veuràs totes, filtrades per a la teva empresa.", "PROPOn guztiak ikusiko dituzu, zure enpresarako iragazita.")} '
               f'<a href="#avisame">{_("Apúntate gratis", "Apunta’t gratis", "Eman izena doan")}</a></p>')
    return f'<ul class="lics">{"".join(out)}</ul>{mas}'


def tabla(items, cab, cab2='Contratos'):
    if not items:
        return ''
    return (f'<div class="tabla"><table><thead><tr><th scope="col">{e(cab)}</th><th scope="col" class="n">{e(cab2)}</th></tr></thead><tbody>'
            + ''.join(f'<tr><td>{n}</td><td class="n">{c}</td></tr>' for n, c in items) + '</tbody></table></div>')


def tabla_organismos(compradores):
    return tabla([(enlace_org(n), c) for n, c in compradores], _('Organismo', 'Organisme', 'Erakundea'),
                 _('Contratos en 12 meses', 'Contractes en 12 mesos', 'Kontratuak 12 hilabetean'))


def tabla_empresas(ganadores):
    return tabla([(e(n), c) for n, c in ganadores], _('Empresa', 'Empresa', 'Enpresa'), _('Contratos ganados', 'Contractes guanyats', 'Irabazitako kontratuak'))


def adjudicaciones_recientes(filas):
    if len(filas) < 3:
        return ''
    filas_html = []
    for r, comprador, ws in filas:
        gan = ', '.join(_('Un autónomo', 'Un autònom', 'Autonomo bat') if w[0] == PERSONA else w[0] for w in ws) or _('No consta', 'No consta', 'Ez dago')
        filas_html.append(f'<tr><td class="f">{fecha(r[A_DATE])}</td><td>{e(recortar(mayus(r[A_TITLE]), 110))}<span class="sub">{enlace_org(comprador, 70)}</span></td>'
                          f'<td>{e(recortar(gan, 60))}</td><td class="n">{eur(r[A_AMOUNT]) if 0 < r[A_AMOUNT] < MAX_IMPORTE else "—"}</td>'
                          f'<td class="n">{r[A_OFFERS] or "—"}</td></tr>')
    cab = _(('Fecha', 'Contrato', 'Adjudicataria', 'Importe', 'Ofertas'), ('Data', 'Contracte', 'Adjudicatària', 'Import', 'Ofertes'),
            ('Data', 'Kontratua', 'Esleipenduna', 'Zenbatekoa', 'Eskaintzak'))
    return (f'<div class="tabla"><table class="adj"><thead><tr><th scope="col">{cab[0]}</th><th scope="col">{cab[1]}</th><th scope="col">{cab[2]}</th>'
            f'<th scope="col" class="n">{cab[3]}</th><th scope="col" class="n">{cab[4]}</th></tr></thead><tbody>' + ''.join(filas_html) + '</tbody></table></div>')


def faq_html(faq):
    return (f'<section><h2>{_("Preguntas frecuentes", "Preguntes freqüents", "Ohiko galderak")}</h2>' + ''.join(f'<details><summary>{e(q)}</summary><p>{e(a)}</p></details>' for q, a in faq) + '</section>',
            {'@type': 'FAQPage', 'mainEntity': [{'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': a}} for q, a in faq]})


def enlaces(titulo, items):
    if not items:
        return ''
    return f'<section class="enl"><h2>{e(titulo)}</h2><p>' + ''.join(f'<a href="{e(u)}">{e(n)}</a>' for n, u in items) + '</p></section>'


def claves_html(st, sa, ambito, titulo=None):
    """Frases con los datos: cómo se adjudica en este ámbito. En euskera, en forma de etiqueta: valor."""
    c = []
    if LANG == 'eu':
        if st['n_ofertas'] >= 5:
            c.append(f'Eskaintzak kontratu bakoitzeko, batez beste: <strong>{dec(st["ofertas"])}</strong>'
                     + (f'. Enpresa bakarra aurkeztu zen kontratuak: <strong>{pct(st["una_oferta"])}</strong>' if st['una_oferta'] >= 0.1 else '') + '.')
        if st['n_bajas'] >= 5:
            c.append(f'Eskaintza irabazlearen batez besteko beherapena lizitazio-aurrekontuaren gainean: <strong>{pct(st["baja"])}</strong>.')
        if sa and sa['n_peso'] >= 3:
            c.append(f'Prezioaren pisua puntuazioan (lizitazio irekietan): <strong>{pct(sa["peso"])}</strong>. Gainerakoa irizpide teknikoak eta kalitatekoak dira'
                     + (', eta memoria on batek alde handia egiten du.' if sa['peso'] < 0.8 else '.'))
        if st['mediana']:
            c.append(f'Esleitutako kontratuen erdiak <strong>{eur(st["mediana"])}</strong> baino gutxiagokoak dira'
                     + (': enpresa txikientzako tokia badago.' if st['mediana'] < 300000 else '.'))
        if MOSTRAR_PYMES and st['n_pymes'] >= 5:
            c.append(f'ETE batek irabazitako kontratuak (esleipendun ezaguna dutenen artean): <strong>{pct(st["pymes"])}</strong>.')
        if st['n_ganadores'] >= 8 and st['n_pymes'] >= 10:
            c.append(f'Kontratuak irabazi dituzten enpresa desberdinak: <strong>{num(st["n_ganadores"])}</strong>. Gehien irabazten duten bostek kontratuen {pct(st["top5"])} hartzen dute.')
        if sa and sa['duracion']:
            c.append(f'Kontratu irekien iraupen ohikoa: <strong>{num(sa["duracion"])} hilabete</strong>.')
        h2 = titulo or f'Nola esleitzen diren kontratuak: {ambito}'
    elif LANG == 'ca':
        if st['n_ofertas'] >= 5:
            c.append(f'Es presenten de mitjana <strong>{dec(st["ofertas"])} ofertes</strong> per contracte'
                     + (f', i en el <strong>{pct(st["una_oferta"])}</strong> dels casos només s’hi va presentar una empresa' if st['una_oferta'] >= 0.1 else '') + '.')
        if st['n_bajas'] >= 5:
            c.append(f'L’oferta guanyadora va quedar de mitjana un <strong>{pct(st["baja"])} per sota</strong> del pressupost de licitació.')
        if sa and sa['n_peso'] >= 3:
            c.append(f'A les licitacions obertes, el preu pesa de mitjana un <strong>{pct(sa["peso"])}</strong> de la puntuació; '
                     + ('la resta són criteris tècnics i de qualitat, on una bona memòria marca la diferència.' if sa['peso'] < 0.8 else 'la resta, criteris tècnics o de qualitat.'))
        if st['mediana']:
            c.append(f'La meitat dels contractes adjudicats són de menys de <strong>{eur(st["mediana"])}</strong>'
                     + (': hi ha molt espai per a empreses petites.' if st['mediana'] < 300000 else '.'))
        if MOSTRAR_PYMES and st['n_pymes'] >= 5:
            c.append(f'El <strong>{pct(st["pymes"])}</strong> dels contractes amb adjudicatària coneguda els va guanyar una pime.')
        if st['n_ganadores'] >= 8 and st['n_pymes'] >= 10:
            c.append(f'Han guanyat contractes <strong>{plural(st["n_ganadores"], "empresa diferent", "empreses diferents")}</strong>; les cinc que més guanyen s’emporten el {pct(st["top5"])} dels contractes'
                     + (', així que el mercat està molt repartit.' if st['top5'] < 0.35 else ', un mercat força concentrat.' if st['top5'] > 0.6 else '.'))
        if sa and sa['duracion']:
            c.append(f'La durada típica dels contractes oberts és de <strong>{plural(sa["duracion"], "mes", "mesos")}</strong>.')
        h2 = titulo or f'Com s’adjudiquen els contractes {ambito}'
    else:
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
        if MOSTRAR_PYMES and st['n_pymes'] >= 5:
            c.append(f'El <strong>{pct(st["pymes"])}</strong> de los contratos con adjudicataria conocida los ganó una pyme.')
        if st['n_ganadores'] >= 8 and st['n_pymes'] >= 10:
            c.append(f'Han ganado contratos <strong>{plural(st["n_ganadores"], "empresa distinta", "empresas distintas")}</strong>; las cinco que más ganan se llevan el {pct(st["top5"])} de los contratos'
                     + (', así que el mercado está muy repartido.' if st['top5'] < 0.35 else ', un mercado bastante concentrado.' if st['top5'] > 0.6 else '.'))
        if sa and sa['duracion']:
            c.append(f'La duración típica de los contratos abiertos es de <strong>{duracion(sa["duracion"])}</strong>.')
        if st['procs']:
            c.append('Procedimientos más habituales: ' + ', '.join(f'{e(p.lower())} ({num(n)})' for p, n in st['procs']) + '.')
        h2 = titulo or f'Cómo se adjudican los contratos {ambito}'
    if not c:
        return ''
    herramienta = _('<p class="nota">¿Tu oferta podría considerarse anormalmente baja? Compruébalo con la <a href="/herramientas/calculadora-baja-temeraria/">calculadora de baja temeraria</a>.</p>',
                    '<p class="nota">La teva oferta podria ser anormalment baixa? Comprova-ho amb la <a href="/herramientas/calculadora-baja-temeraria/" hreflang="es">calculadora de baixa temerària</a> (en castellà).</p>',
                    '<p class="nota">Zure eskaintza neurriz kanpoko baxutzat jo daiteke? Egiaztatu <a href="/herramientas/calculadora-baja-temeraria/" hreflang="es">baja temeraria kalkulagailuarekin</a> (gaztelaniaz).</p>') if st['n_bajas'] >= 5 else ''
    return f'<section><h2>{e(h2)}</h2><ul class="claves">' + ''.join(f'<li>{x}</li>' for x in c) + f'</ul>{herramienta}</section>'


def requisitos_html(sa, ambito):
    if not sa or not sa['reqs']:
        return ''
    filas = ''.join(_(f'<li><strong>{pct(p)}</strong> piden {e(n)}</li>', f'<li>El <strong>{pct(p)}</strong> demana {e(REQ_T[n][0])}</li>',
                      f'<li>{e(REQ_T[n][1][:1].upper() + REQ_T[n][1][1:])}: <strong>{pct(p)}</strong></li>') for n, p in sa['reqs'])
    return (_(f'<section><h2>Qué piden para presentarse a las licitaciones {e(ambito)}</h2><p>De las {plural(sa["n_reqs"], "licitación abierta que publica", "licitaciones abiertas que publican")} sus requisitos de solvencia:</p>',
              f'<section><h2>Què demanen per presentar-se a les licitacions {e(ambito)}</h2><p>De les {plural(sa["n_reqs"], "licitació oberta que publica", "licitacions obertes que publiquen")} els requisits de solvència:</p>',
              f'<section><h2>Zer eskatzen duten aurkezteko: {e(ambito)}</h2><p>Kaudimen-baldintzak argitaratzen dituzten {num(sa["n_reqs"])} lizitazio irekietatik, hau eskatzen dutenak:</p>')
            + f'<ul class="claves">{filas}</ul>'
            + _('<p class="nota">Además, en todas hay que estar al corriente con Hacienda y la Seguridad Social y no estar en prohibición de contratar. PROPO lee el pliego de cada una y te dice si tu empresa cumple.</p></section>',
                '<p class="nota">A més, a totes cal estar al corrent amb Hisenda i la Seguretat Social i no estar en prohibició de contractar. PROPO llegeix el plec de cadascuna i et diu si la teva empresa compleix.</p></section>',
                '<p class="nota">Gainera, guztietan Ogasunarekin eta Gizarte Segurantzarekin egunean egon behar da, eta kontratatzeko debekurik ez izan. PROPOk lizitazio bakoitzaren plegua irakurtzen du eta zure enpresak betetzen duen esaten dizu.</p></section>'))


def quien_contrata(st, ambito):
    if not st['tipos'] or st['n'] < 5:
        return ''
    t0, n0 = st['tipos'][0]
    if LANG == 'eu':
        frase = f'Kontratu gehienak deitzen dituztenak: <strong>{e(tipo_t(t0))}</strong> ({pct(n0 / st["n"])})'
        if len(st['tipos']) > 1:
            t1, n1 = st['tipos'][1]
            frase += f'; ondoren, {e(tipo_t(t1))} ({pct(n1 / st["n"])})'
        frase += '.'
        if st['compradores']:
            b, nb = st['compradores'][0]
            frase += f' Gehien kontratatzen duen erakundea: <strong>{enlace_org(b)}</strong> ({eu_n(nb, "esleipen")} azken urtean; guztira {num(st["n_compradores"])} erakunde).'
        return f'<p>{frase}</p>'
    frase = _(f'Los contratos {e(ambito)} los convocan sobre todo <strong>{e(t0)}</strong> ({pct(n0 / st["n"])})',
              f'Els contractes {e(ambito)} els convoquen sobretot <strong>{e(tipo_t(t0))}</strong> ({pct(n0 / st["n"])})')
    if len(st['tipos']) > 1:
        t1, n1 = st['tipos'][1]
        frase += _(f', seguidos de {e(t1)} ({pct(n1 / st["n"])})', f', seguits de {e(tipo_t(t1))} ({pct(n1 / st["n"])})')
    frase += '.'
    if st['compradores']:
        b, nb = st['compradores'][0]
        frase += _(f' El organismo que más contrata es <strong>{enlace_org(b)}</strong>, con {plural(nb, "adjudicación", "adjudicaciones")} en el último año',
                   f' L’organisme que més contracta és <strong>{enlace_org(b)}</strong>, amb {plural(nb, "adjudicació", "adjudicacions")} en el darrer any')
        if st['n_compradores'] > 1:
            frase += _(f', de un total de {plural(st["n_compradores"], "organismo distinto", "organismos distintos")}.',
                       f', d’un total de {plural(st["n_compradores"], "organisme diferent", "organismes diferents")}.')
        else:
            frase += '.'
    return f'<p>{frase}</p>'


def mayor_html(st):
    m = st['mayor']
    if not m:
        return ''
    r, comprador, ws = m
    gan = ', '.join(_('un autónomo', 'un autònom', 'autonomo bat') if w[0] == PERSONA else w[0] for w in ws)
    tit = e(recortar(mayus(r[A_TITLE]), 140))
    if LANG == 'eu':
        return (f'<p>Azken urteko kontratu handiena: «{tit}» ({e(comprador)}), <strong>{eur(r[A_AMOUNT])}</strong>'
                + (f', esleipenduna: {e(gan)}' if gan else '') + f', {fecha(r[A_DATE], True)}.</p>')
    if LANG == 'ca':
        return (f'<p>El contracte més gran del darrer any va ser «{tit}», {e(ca_de(comprador))}, '
                f'adjudicat per <strong>{eur(r[A_AMOUNT])}</strong>' + (f' a {e(gan)}' if gan else '') + f' el {fecha(r[A_DATE], True)}.</p>')
    return (f'<p>El contrato más grande del último año fue «{tit}», de {e(comprador)}, '
            f'adjudicado por <strong>{eur(r[A_AMOUNT])}</strong>' + (f' a {e(gan)}' if gan else '') + f' el {fecha(r[A_DATE], True)}.</p>')


def cifras_std(na, st):
    cif = []
    if na:
        cif.append((num(na), _('licitaciones abiertas ahora', 'licitacions obertes ara', 'lizitazio irekita orain')))
    if st['n']:
        cif.append((num(st['n']), _('contratos adjudicados en 12 meses', 'contractes adjudicats en 12 mesos', 'kontratu esleitu 12 hilabetean')))
    if st['n_ofertas'] >= 5:
        cif.append((dec(st['ofertas']), _('ofertas de media por contrato', 'ofertes de mitjana per contracte', 'eskaintza kontratu bakoitzeko, batez beste')))
    if st['n_bajas'] >= 5:
        cif.append((pct(st['baja']), _('baja media sobre el presupuesto', 'baixa mitjana sobre el pressupost', 'batez besteko beherapena aurrekontuarekiko')))
    if MOSTRAR_PYMES and st['n_pymes'] >= 5 and len(cif) < 4:
        cif.append((pct(st['pymes']), _('de los contratos los ganó una pyme', 'dels contractes els va guanyar una pime', 'kontratuetatik ETE batek irabazi zituen')))
    return cif


def actualizado(hoy):
    return _(f'datos actualizados el {fecha(hoy.isoformat())}', f'dades actualitzades el {fecha(hoy.isoformat())}', f'datuak eguneratuta: {fecha(hoy.isoformat())}')


def migas_inicio():
    return [(_('Licitaciones', 'Licitacions', 'Lizitazioak'), en_idioma('/licitaciones/'))]


# ---------------------------------------------------------------- páginas: sector × provincia y provincia (es, ca, eu)
def pg_sector_provincia(D, sec, prov):
    sid, sslug = sec[0], sec[1]
    pes, preg, _codes = prov
    hoy = D.hoy
    filas, ab = D.adj_sp.get((sid, pes), []), D.ab_sp.get((sid, pes), [])
    st, sa = D.stats(('sp', sid, pes), filas), stats_abiertas(ab)
    ruta_es = f'/licitaciones/{sslug}/{slug(pes)}/'
    ruta = en_idioma(ruta_es)
    na = len(ab)
    P, S, SD, EN = pnom(pes), snom(sec), sde(sec), en_lugar(pes, pnom(pes))
    if LANG == 'eu':
        titulo = f'{S} arloko lizitazioak {EN}' + (f': {num(na)} irekita gaur' if na else '') + ' | PROPO'
        desc = (f'{S} arloko lizitazio irekiak {EN} ({num(na)}), epe eta zenbatekoekin. Azken 12 hilabeteetan esleitutako {num(st["n"])} kontratu: '
                'nork kontratatzen duen, nork irabazten duen, eskaintzak kontratu bakoitzeko eta batez besteko beherapena.')
        h1 = f'{S} arloko lizitazioak {EN}'
        lead = []
        if na:
            lead.append(f'Gaur <strong>{eu_n(na, "lizitazio")}</strong> {"dago" if na == 1 else "daude"} irekita' + (f', guztira {eur(sa["importe"])}' if sa['importe'] else ''))
        if st['n']:
            lead.append(f'azken 12 hilabeteetan <strong>{eu_n(st["n"], "kontratu")}</strong> esleitu {"da" if st["n"] == 1 else "dira"}' + (f' ({eur(st["total"])})' if st['total'] else ''))
        lead = '; '.join(lead)
        lead = (lead[:1].upper() + lead[1:] + '.') if lead else ''
        ambito = f'{S} · {P}'
    elif LANG == 'ca':
        titulo = (f'Licitacions {SD} {EN}: {plural(na, "oberta", "obertes")} avui | PROPO' if na else f'Licitacions {SD} {EN} | PROPO')
        desc = (f'{plural(na, "licitació", "licitacions")} {SD} obertes {EN}, amb terminis i imports. '
                f'{num(st["n"])} contractes adjudicats en 12 mesos: qui contracta, qui guanya, ofertes per contracte i baixa mitjana.')
        h1 = f'Licitacions {SD} {EN}'
        partes = []
        if na:
            partes.append(f'avui hi ha <strong>{plural(na, "licitació", "licitacions")} {e(SD)} oberta{"" if na == 1 else "s"}</strong> {e(EN)}' + (f' per un total de {eur(sa["importe"])}' if sa['importe'] else ''))
        if st['n']:
            partes.append(f'en els darrers 12 mesos s’han adjudicat <strong>{plural(st["n"], "contracte", "contractes")}</strong>' + (f' per {eur(st["total"])}' if st['total'] else ''))
        lead = (', i '.join(partes) + '.') if partes else ''
        lead = lead[:1].upper() + lead[1:]
        ambito = f'{SD} {EN}'
    else:
        titulo = f'Licitaciones {SD} en {P}: {plural(na, "abierta", "abiertas")} hoy | PROPO' if na else f'Licitaciones {SD} en {P} | PROPO'
        desc = (f'{plural(na, "licitación", "licitaciones")} {SD} abiertas en {P}, con plazos e importes. '
                f'{num(st["n"])} contratos adjudicados en 12 meses: quién contrata, quién gana, ofertas por contrato y baja media.')
        h1 = f'Licitaciones {SD} en {P}'
        partes = []
        if na:
            partes.append(f'Hoy hay <strong>{plural(na, "licitación", "licitaciones")} {e(SD)} abierta{"" if na == 1 else "s"}</strong> en {e(P)}' + (f' por un total de {eur(sa["importe"])}' if sa['importe'] else ''))
        if st['n']:
            partes.append(f'en los últimos 12 meses se adjudicaron <strong>{plural(st["n"], "contrato", "contratos")}</strong>' + (f' por {eur(st["total"])}' if st['total'] else ''))
        lead = (', y '.join(partes) + '.') if partes else ''
        lead = lead[:1].upper() + lead[1:]
        ambito = f'{SD} en {P}'

    sec_ab = (f'<section id="abiertas"><h2>{e(_(f"Licitaciones {SD} abiertas en {P}", f"Licitacions {SD} obertes {EN}", f"{S} arloko lizitazio irekiak {EN}"))}</h2>'
              + (lista_licitaciones(ab, hoy) if ab else
                 _('<p>Ahora mismo no hay ninguna con el plazo abierto. Salen de forma continua: apúntate a PROPO y te avisamos de la siguiente.</p>',
                   '<p>Ara mateix no n’hi ha cap amb el termini obert. En surten contínuament: apunta’t a PROPO i t’avisarem de la següent.</p>',
                   '<p>Une honetan ez dago epea irekita duen bat ere. Etengabe argitaratzen dira: eman izena PROPOn eta hurrengoaren berri emango dizugu.</p>')) + '</section>')
    sec_quien = ''
    if st['compradores']:
        sec_quien += (f'<section><h2>{e(_(f"Organismos que más licitan contratos {ambito}", f"Organismes que més liciten contractes {ambito}", f"Gehien lizitatzen duten erakundeak: {ambito}"))}</h2>'
                      f'{quien_contrata(st, ambito)}{tabla_organismos(st["compradores"])}</section>')
    if len(st['ganadores']) >= 3:
        sec_quien += (f'<section><h2>{e(_(f"Empresas que más contratos {SD} ganan en {P}", f"Empreses que més contractes {SD} guanyen {EN}", f"Kontratu gehien irabazten dituzten enpresak: {ambito}"))}</h2>'
                      f'<p>{_("Tu competencia directa en los últimos 12 meses.", "La teva competència directa en els darrers 12 mesos.", "Zure lehiakide zuzenak azken 12 hilabeteetan.")}</p>{tabla_empresas(st["ganadores"])}</section>')
    sec_rec = ''
    if len(st['recientes']) >= 3:
        sec_rec = f'<section><h2>{e(_(f"Últimas adjudicaciones {ambito}", f"Darreres adjudicacions {ambito}", f"Azken esleipenak: {ambito}"))}</h2>{adjudicaciones_recientes(st["recientes"])}{mayor_html(st)}</section>'

    faq = []
    if LANG == 'eu':
        faq.append((f'Non argitaratzen dira {S.lower()} arloko lizitazioak {EN}?',
                    'Sektore Publikoaren Kontratazio Plataforman, Euskadiko edo Nafarroako kontratazio-plataforman, erakunde bakoitzaren kontratatzailearen profilean eta, '
                    'Europako atalaseak gainditzen badituzte, EBko Aldizkari Ofizialean (TED). PROPOk guztiak biltzen ditu eta zure enpresari egokitzen zaizkionen berri ematen dizu.'))
        if na:
            prox = ab[0]
            faq.append((f'Zenbat {S.lower()} arloko lizitazio daude irekita orain {EN}?',
                        f'Gaur: {num(na)}' + (f', guztira {eur(sa["importe"])}' if sa['importe'] else '') + '.'
                        + (f' Hurrengo epemuga: «{recortar(titulo_lic(prox[T_TITLE]), 120)}», {fecha(prox[T_DEADLINE], True)}.' if prox[T_DEADLINE] else '')))
        if st['n_ofertas'] >= 5:
            faq.append((f'Zenbateko lehia dago {S.lower()} arloko lizitazioetan {EN}?',
                        f'Azken 12 hilabeteetan, batez beste {dec(st["ofertas"])} eskaintza aurkeztu dira kontratu bakoitzeko.'
                        + (f' Eskaintza irabazlearen batez besteko beherapena: {pct(st["baja"])}.' if st['n_bajas'] >= 5 else '')))
        if MOSTRAR_PYMES and st['n_pymes'] >= 5:
            faq.append((f'ETE batek irabaz ditzake {S.lower()} arloko kontratuak {EN}?',
                        f'Bai. Azken 12 hilabeteetan, esleipendun ezaguna duten kontratuen {pct(st["pymes"])} ETE batek irabazi zuen.'))
    elif LANG == 'ca':
        faq.append((f'On es publiquen les licitacions {SD} {EN}?',
                    f'A la Plataforma de Contractació del Sector Públic, a {PLATAFORMA_CA.get(preg, "la plataforma de contractació autonòmica")}, als perfils de contractant de cada organisme i, '
                    'si superen els llindars europeus, al Diari Oficial de la UE (TED). PROPO les reuneix totes i t’avisa de les que encaixen amb la teva empresa.'))
        if na:
            prox = ab[0]
            faq.append((f'Quantes licitacions {SD} hi ha obertes ara {EN}?',
                        f'Avui n’hi ha {num(na)}' + (f' per un total de {eur(sa["importe"])}' if sa['importe'] else '')
                        + (f'. La pròxima a tancar és «{recortar(titulo_lic(prox[T_TITLE]), 120)}», el {fecha(prox[T_DEADLINE], True)}.' if prox[T_DEADLINE] else '.')))
        if st['n_ofertas'] >= 5:
            faq.append((f'Quanta competència hi ha a les licitacions {SD} {EN}?',
                        f'En els darrers 12 mesos es van presentar de mitjana {dec(st["ofertas"])} ofertes per contracte'
                        + (f', i en el {pct(st["una_oferta"])} dels contractes només n’hi va haver una.' if st['una_oferta'] >= 0.1 else '.')
                        + (f' L’oferta guanyadora va quedar de mitjana un {pct(st["baja"])} per sota del pressupost.' if st['n_bajas'] >= 5 else '')))
        if MOSTRAR_PYMES and st['n_pymes'] >= 5:
            faq.append((f'Una pime pot guanyar contractes {SD} {EN}?',
                        f'Sí. En els darrers 12 mesos, el {pct(st["pymes"])} dels contractes amb adjudicatària coneguda els va guanyar una pime'
                        + (f', i la meitat dels contractes van ser de menys de {eur(st["mediana"])}.' if st['mediana'] else '.')))
    else:
        faq.append((f'¿Dónde se publican las licitaciones {SD} en {P}?',
                    f'En la Plataforma de Contratación del Sector Público, en la plataforma de contratación de {COMUNIDADES[preg]} si la comunidad tiene una propia, en los perfiles de contratante de cada organismo y, '
                    'si superan los umbrales europeos, en el Diario Oficial de la UE (TED). PROPO las reúne todas y te avisa de las que encajan con tu empresa.'))
        if na:
            prox = ab[0]
            faq.append((f'¿Cuántas licitaciones {SD} hay abiertas ahora en {P}?',
                        f'Hoy hay {plural(na, "licitación abierta", "licitaciones abiertas")}' + (f' por un total de {eur(sa["importe"])}' if sa['importe'] else '')
                        + (f'. La próxima en cerrar es «{recortar(titulo_lic(prox[T_TITLE]), 120)}», el {fecha(prox[T_DEADLINE], True)}.' if prox[T_DEADLINE] else '.')))
        if st['n_ofertas'] >= 5:
            faq.append((f'¿Cuánta competencia hay en las licitaciones {SD} en {P}?',
                        f'En los últimos 12 meses se presentaron de media {dec(st["ofertas"])} ofertas por contrato'
                        + (f', y en el {pct(st["una_oferta"])} de los contratos solo hubo una.' if st['una_oferta'] >= 0.1 else '.')
                        + (f' La oferta ganadora quedó de media un {pct(st["baja"])} por debajo del presupuesto.' if st['n_bajas'] >= 5 else '')))
        if MOSTRAR_PYMES and st['n_pymes'] >= 5:
            faq.append((f'¿Una pyme puede ganar contratos {SD} en {P}?',
                        f'Sí. En los últimos 12 meses, el {pct(st["pymes"])} de los contratos con adjudicataria conocida los ganó una pyme'
                        + (f', y la mitad de los contratos fueron de menos de {eur(st["mediana"])}.' if st['mediana'] else '.')))
        if sa['reqs']:
            faq.append((f'¿Qué requisitos piden en las licitaciones {SD} en {P}?',
                        'Entre las licitaciones abiertas que publican sus requisitos de solvencia, ' + '; '.join(f'el {pct(p)} pide {n}' for n, p in sa['reqs'])
                        + '. Además, hay que estar al corriente con Hacienda y la Seguridad Social y no estar en prohibición de contratar.'))
    sec_faq, ld_faq = faq_html(faq)

    if LANG == 'es':
        otras_p = sorted((p for p in PROVINCIAS if p[0] != pes and (sid, p[0]) in D.combis), key=lambda p: (p[1] != preg, -D.total(sid, p[0])))[:14]
        enl_p = enlaces(f'Licitaciones {SD} en otras provincias', [(p[0], f'/licitaciones/{sslug}/{slug(p[0])}/') for p in otras_p] + [('Toda España', f'/licitaciones/{sslug}/')])
    else:
        otras_p = [p for p in PROVINCIAS if p[0] != pes and p[1] in REGIONES[LANG] and (sid, p[0]) in D.combis]
        enl_p = enlaces(_('', f'Licitacions {SD} a altres províncies', f'{S} arloko lizitazioak beste lurralde batzuetan'),
                        [(pnom(p[0]), en_idioma(f'/licitaciones/{sslug}/{slug(p[0])}/')) for p in otras_p]
                        + [(_('', 'Tot Espanya (en castellà)', 'Espainia osoa (gaztelaniaz)'), f'/licitaciones/{sslug}/')])
    otras_s = sorted((s for s in SECTORES if s[0] != sid and (s[0], pes) in D.combis), key=lambda s: -D.total(s[0], pes))[:14]
    enl_s = enlaces(_(f'Otros sectores en {P}', f'Altres sectors {EN}', f'Beste arlo batzuk {EN}'),
                    [(snom(s), en_idioma(f'/licitaciones/{s[1]}/{slug(pes)}/')) for s in otras_s]
                    + [(_(f'Todas en {P}', f'Totes {EN}', f'Guztiak {EN}'), en_idioma(f'/licitaciones/provincia/{slug(pes)}/'))])
    orgs = D.orgs_p.get(pes, [])
    org_sec = [k for k in orgs if any(sid in sectores_of([a[0][A_CPV]]) for a in D.org_adj[k]) or any(sid in sectores_of(r[T_CPV] or []) for r in D.org_ab[k])][:12]
    enl_o = enlaces(_(f'Organismos de {P} que contratan {SD[3:] if SD.startswith("de ") else SD}', f'Organismes que contracten {SD[3:] if SD.startswith("de ") else SD.replace("d’", "")} {EN}', f'{S}: {P}ko erakunde kontratatzaileak'),
                    [(D.orgs[k]['nombre'], url_org(D.orgs[k]['nombre'])) for k in org_sec]) if LANG != 'eu' else enlaces(f'Erakunde kontratatzaileak: {S} · {P}', [(D.orgs[k]['nombre'], url_org(D.orgs[k]['nombre'])) for k in org_sec])
    texto_cta = _(f'PROPO te avisa de las licitaciones {e(SD)} en {e(P)} que encajan con tu empresa, lee el pliego por ti y te dice si te conviene presentarte. Después la IA prepara la oferta completa para que solo tengas que revisarla y presentarla.',
                  f'PROPO t’avisa de les licitacions {e(SD)} {e(EN)} que encaixen amb la teva empresa, llegeix el plec per tu i et diu si et convé presentar-t’hi. Després la IA prepara l’oferta completa perquè només l’hagis de revisar i presentar.',
                  f'PROPOk {e(S.lower())} arloan {e(EN)} zure enpresari egokitzen zaizkion lizitazioen berri ematen dizu, plegua irakurtzen du eta aurkeztea komeni zaizun esaten dizu. Gero AAk eskaintza osoa prestatzen du, zuk berrikusi eta aurkez dezazun.')
    intro = f'<section><h2>Qué incluyen los contratos {e(ambito)}</h2><p>{e(sec[5])}</p></section>' if LANG == 'es' else ''
    cuerpo = f'''<article>
<header class="hero">
  <p class="kicker">{e(com(preg))} · {actualizado(hoy)}</p>
  <h1>{e(h1)}</h1>
  <p class="lead">{lead}</p>
  {cifras_html(cifras_std(na, st))}
</header>
{sec_ab}
{cta(_('Deja de buscar licitaciones a mano', 'Deixa de buscar licitacions a mà', 'Utzi lizitazioak eskuz bilatzeari'), texto_cta, sec[2], pes)}
{claves_html(st, sa, ambito)}
{requisitos_html(sa, ambito)}
{intro}
{sec_quien}
{sec_rec}
{sec_faq}
{enl_o}
{enl_p}
{enl_s}
</article>'''
    migas = migas_inicio()
    if LANG == 'es':
        migas.append((S, f'/licitaciones/{sslug}/'))
    else:
        migas.append((P, en_idioma(f'/licitaciones/provincia/{slug(pes)}/')))
    migas.append((P if LANG == 'es' else S, ruta))
    item_list = {'@type': 'ItemList', 'name': h1, 'numberOfItems': na,
                 'itemListElement': [{'@type': 'ListItem', 'position': i + 1, 'url': BASE + url_licitacion(r), 'name': recortar(titulo_lic(r[T_TITLE]), 110)} for i, r in enumerate(ab[:20])]}
    return ruta, pagina(titulo, desc, ruta, cuerpo, migas, [ld_faq, item_list], alternas=idiomas_de(pes))


def tabla_conteo(cab, filas):
    c2, c3 = _('Abiertas', 'Obertes', 'Irekiak'), _('Adjudicadas en 12 meses', 'Adjudicades en 12 mesos', 'Esleituak 12 hilabetean')
    return (f'<div class="tabla"><table><thead><tr><th scope="col">{e(cab)}</th><th scope="col" class="n">{c2}</th><th scope="col" class="n">{c3}</th></tr></thead><tbody>'
            + ''.join(f'<tr><td>{(f"<a href={chr(34)}{u}{chr(34)}>{e(n)}</a>") if u else e(n)}</td><td class="n">{num(a)}</td><td class="n">{num(c)}</td></tr>' for n, u, a, c in filas)
            + '</tbody></table></div>')


def pg_sector(D, sec):
    sid, sslug, snombre, sde_, _x, sintro = sec
    hoy = D.hoy
    filas, ab = D.adj_s.get(sid, []), D.ab_s.get(sid, [])
    st, sa = D.stats(('s', sid), filas), stats_abiertas(ab)
    ruta = f'/licitaciones/{sslug}/'
    na = len(ab)
    titulo = f'Licitaciones {sde_} en España: {plural(na, "abierta", "abiertas")} hoy | PROPO'
    desc = f'{plural(na, "licitación", "licitaciones")} públicas {sde_} abiertas en España, por provincias. {num(st["n"])} contratos adjudicados en 12 meses, organismos y empresas que más ganan.'
    provs = sorted(((p[0], len(D.ab_sp.get((sid, p[0]), [])), len(D.adj_sp.get((sid, p[0]), []))) for p in PROVINCIAS), key=lambda x: (-x[1], -x[2]))
    tabla_p = tabla_conteo('Provincia', [(n, f'/licitaciones/{sslug}/{slug(n)}/' if (sid, n) in D.combis else '', a, c) for n, a, c in provs if a or c])
    cif = [(num(na), 'licitaciones abiertas ahora'), (num(st['n']), 'contratos adjudicados en 12 meses')]
    if st['n_ofertas'] >= 5:
        cif.append((dec(st['ofertas']), 'ofertas de media por contrato'))
    if MOSTRAR_PYMES and st['n_pymes'] >= 5:
        cif.append((pct(st['pymes']), 'de los contratos los ganó una pyme'))
    faq = [(f'¿Dónde encuentro licitaciones {sde_}?',
            'Se publican en la Plataforma de Contratación del Sector Público, en las plataformas autonómicas y, las más grandes, en el Diario Oficial de la UE (TED). '
            'En esta página tienes las abiertas ahora en toda España y su detalle por provincia; con PROPO recibes solo las que encajan con tu empresa.')]
    if st['n_ofertas'] >= 5:
        faq.append((f'¿Cuántas empresas se presentan a una licitación {sde_}?',
                    f'De media, {dec(st["ofertas"])} ofertas por contrato en los últimos 12 meses' + (f'; en el {pct(st["una_oferta"])} de los contratos solo hubo una.' if st['una_oferta'] >= 0.1 else '.')))
    if st['n_bajas'] >= 5:
        faq.append((f'¿Qué baja se hace en las licitaciones {sde_}?',
                    f'La oferta ganadora quedó de media un {pct(st["baja"])} por debajo del presupuesto de licitación en los últimos 12 meses. Depende mucho del peso del precio en cada pliego.'))
    sec_faq, ld_faq = faq_html(faq)
    ganan = f'<section><h2>Empresas que más contratos {e(sde_)} ganan</h2>{tabla_empresas(st["ganadores"])}</section>' if len(st['ganadores']) >= 3 else ''
    ultimas = f'<section><h2>Últimas adjudicaciones</h2>{adjudicaciones_recientes(st["recientes"])}{mayor_html(st)}</section>' if len(st['recientes']) >= 3 else ''
    cuerpo = f'''<article>
<header class="hero">
  <p class="kicker">Toda España · datos actualizados el {fecha(hoy.isoformat())}</p>
  <h1>Licitaciones {e(sde_)} en España</h1>
  <p class="lead">Hoy hay <strong>{plural(na, "licitación", "licitaciones")} {e(sde_)} abiertas</strong> en España, y en los últimos 12 meses se adjudicaron <strong>{plural(st["n"], "contrato", "contratos")}</strong>{f" por {eur(st['total'])}" if st['total'] else ""}. {e(sintro)}</p>
  {cifras_html(cif)}
</header>
<section id="provincias"><h2>Licitaciones {e(sde_)} por provincia</h2>{tabla_p}</section>
<section id="abiertas"><h2>Las que cierran antes</h2>{lista_licitaciones(ab, hoy, 30, mas_texto="Las tienes todas en la tabla de provincias.")}</section>
{cta('Recibe solo las que te interesan', f'PROPO te avisa de las licitaciones {e(sde_)} de tu zona que encajan con tu empresa, lee el pliego y prepara la oferta con IA.', snombre, '')}
{claves_html(st, sa, f'{sde_} en España')}
{requisitos_html(sa, sde_)}
<section><h2>Organismos que más licitan contratos {e(sde_)}</h2>{quien_contrata(st, sde_)}{tabla_organismos(st['compradores'])}</section>
{ganan}
{ultimas}
{sec_faq}
{enlaces('Otros sectores', [(s[2], f'/licitaciones/{s[1]}/') for s in SECTORES if s[0] != sid])}
</article>'''
    return ruta, pagina(titulo, desc, ruta, cuerpo, [('Licitaciones', '/licitaciones/'), (snombre, ruta)], [ld_faq])


def pg_provincia(D, prov):
    pes, preg, _codes = prov
    hoy = D.hoy
    filas, ab = D.adj_p.get(pes, []), D.ab_p.get(pes, [])
    st, sa = D.stats(('p', pes), filas), stats_abiertas(ab)
    ruta = en_idioma(f'/licitaciones/provincia/{slug(pes)}/')
    na = len(ab)
    P, EN = pnom(pes), en_lugar(pes, pnom(pes))
    titulo = _(f'Licitaciones públicas en {P}: {plural(na, "abierta", "abiertas")} hoy | PROPO',
               f'Licitacions públiques {EN}: {plural(na, "oberta", "obertes")} avui | PROPO',
               f'Lizitazio publikoak {EN}: {num(na)} irekita gaur | PROPO')
    desc = _(f'{plural(na, "licitación pública abierta", "licitaciones públicas abiertas")} en {P}, por sectores. {num(st["n"])} contratos adjudicados en 12 meses, organismos que más contratan y empresas que más ganan.',
             f'{plural(na, "licitació pública oberta", "licitacions públiques obertes")} {EN}, per sectors. {num(st["n"])} contractes adjudicats en 12 mesos, organismes que més contracten i empreses que més guanyen.',
             f'Lizitazio publiko irekiak {EN} ({num(na)}), arloka. Azken 12 hilabeteetan esleitutako {num(st["n"])} kontratu, gehien kontratatzen duten erakundeak eta gehien irabazten duten enpresak.')
    secs = sorted(((s, len(D.ab_sp.get((s[0], pes), [])), len(D.adj_sp.get((s[0], pes), []))) for s in SECTORES), key=lambda x: (-x[1], -x[2]))
    tabla_s = tabla_conteo(_('Sector', 'Sector', 'Arloa'), [(snom(s), en_idioma(f'/licitaciones/{s[1]}/{slug(pes)}/') if (s[0], pes) in D.combis else '', a, c) for s, a, c in secs if a or c])
    vecinas = [p for p in PROVINCIAS if p[1] == preg and p[0] != pes]
    if LANG == 'eu':
        faq = [(f'Non argitaratzen dira {GENITIVO_EU.get(pes, P)} lizitazio publikoak?',
                'Sektore Publikoaren Kontratazio Plataforman, erkidegoko kontratazio-plataforman, erakunde bakoitzaren kontratatzailearen profilean eta, zenbateko handienekoak, EBko Aldizkari Ofizialean (TED). Hemen iturri horietako lizitazio irekiak dituzu, arloka ordenatuta.')]
        if st['compradores']:
            faq.append((f'Zein erakundek lizitatzen dute gehien {EN}?', 'Azken 12 hilabeteetan: ' + ', '.join(f'{n} ({c})' for n, c in st['compradores'][:5]) + '.'))
        lead = (f'Gaur <strong>{eu_n(na, "lizitazio")}</strong> {"dago" if na == 1 else "daude"} irekita {e(EN)}' + (f', guztira {eur(sa["importe"])}' if sa['importe'] else '')
                + f'; azken 12 hilabeteetan <strong>{eu_n(st["n"], "kontratu")}</strong> esleitu dira.')
    elif LANG == 'ca':
        faq = [(f'On es publiquen les licitacions públiques {ca_de(P)}?',
                f'A la Plataforma de Contractació del Sector Públic, a {PLATAFORMA_CA.get(preg, "la plataforma autonòmica")}, als perfils de contractant de cada organisme i, les d’import més alt, al Diari Oficial de la UE (TED). Aquí tens les obertes de totes aquestes fonts, ordenades per sector.')]
        if st['compradores']:
            faq.append((f'Quins organismes liciten més {EN}?', 'En els darrers 12 mesos: ' + ', '.join(f'{n} ({c})' for n, c in st['compradores'][:5]) + '.'))
        lead = (f'Avui hi ha <strong>{plural(na, "licitació oberta", "licitacions obertes")}</strong> {e(EN)}' + (f' per un total de {eur(sa["importe"])}' if sa['importe'] else '')
                + f', i en els darrers 12 mesos s’han adjudicat <strong>{plural(st["n"], "contracte", "contractes")}</strong>.')
    else:
        faq = [(f'¿Dónde se publican las licitaciones públicas de {P}?',
                f'En la Plataforma de Contratación del Sector Público, en la plataforma de {COMUNIDADES[preg]} si la comunidad tiene una propia, en los perfiles de contratante de cada organismo '
                'y, las de mayor importe, en el Diario Oficial de la UE (TED). Aquí tienes las abiertas de todas esas fuentes, ordenadas por sector.')]
        if st['compradores']:
            faq.append((f'¿Qué organismos licitan más en {P}?', 'En los últimos 12 meses: ' + ', '.join(f'{n} ({c})' for n, c in st['compradores'][:5]) + '.'))
        lead = (f'Hoy hay <strong>{plural(na, "licitación abierta", "licitaciones abiertas")}</strong> en {e(P)}'
                + (f' por un total de {eur(sa["importe"])}' if sa['importe'] else '') + f', y en los últimos 12 meses se adjudicaron <strong>{plural(st["n"], "contrato", "contratos")}</strong>.')
    sec_faq, ld_faq = faq_html(faq)
    muns = D.muns_p.get(pes, [])
    orgs = D.orgs_p.get(pes, [])
    sec_mun = enlaces(_(f'Licitaciones por municipio en {P}', f'Licitacions per municipi {EN}', f'Lizitazioak udalerrika: {P}'),
                      [(D.muns[k]['nombre'], en_idioma(D.muns[k]['ruta'])) for k in muns[:60]])
    sec_org = enlaces(_(f'Organismos contratantes de {P}', f'Organismes contractants {ca_de(P)}', f'{GENITIVO_EU.get(pes, P)} erakunde kontratatzaileak'),
                      [(D.orgs[k]['nombre'], en_idioma(D.orgs[k]['ruta'])) for k in orgs[:60]])
    if LANG == 'es':
        otras = enlaces(f'Otras provincias de {COMUNIDADES[preg]}', [(p[0], f'/licitaciones/provincia/{slug(p[0])}/') for p in vecinas]) + \
            enlaces('Todas las provincias', [(p[0], f'/licitaciones/provincia/{slug(p[0])}/') for p in PROVINCIAS if p[1] != preg])
    else:
        otras = enlaces(_('', 'Altres províncies', 'Beste lurralde batzuk'),
                        [(pnom(p[0]), en_idioma(f'/licitaciones/provincia/{slug(p[0])}/')) for p in PROVINCIAS if p[1] in REGIONES[LANG] and p[0] != pes])
    cuerpo = f'''<article>
<header class="hero">
  <p class="kicker">{e(com(preg))} · {actualizado(hoy)}</p>
  <h1>{e(_(f"Licitaciones públicas en {P}", f"Licitacions públiques {EN}", f"Lizitazio publikoak {EN}"))}</h1>
  <p class="lead">{lead}</p>
  {cifras_html(cifras_std(na, st)[:4])}
</header>
<section id="sectores"><h2>{e(_(f"Licitaciones en {P} por sector", f"Licitacions {EN} per sector", f"Lizitazioak arloka: {P}"))}</h2>{tabla_s}</section>
<section id="abiertas"><h2>{_("Las que cierran antes", "Les que tanquen abans", "Lehenago ixten direnak")}</h2>{lista_licitaciones(ab, hoy, 30, mas_texto=_("Las tienes todas por sector en la tabla de arriba.", "Les tens totes per sector a la taula de dalt.", "Guztiak dituzu arloka goiko taulan."))}</section>
{cta(_('Recibe solo las que te interesan', 'Rep només les que t’interessen', 'Jaso interesatzen zaizkizunak bakarrik'), _(f'PROPO te avisa de las licitaciones de {e(P)} que encajan con tu empresa, lee el pliego por ti y prepara la oferta con IA.', f'PROPO t’avisa de les licitacions {e(ca_de(P))} que encaixen amb la teva empresa, llegeix el plec per tu i prepara l’oferta amb IA.', f'PROPOk {e(EN)} zure enpresari egokitzen zaizkion lizitazioen berri ematen dizu, plegua irakurtzen du eta eskaintza AArekin prestatzen du.'), '', pes)}
{claves_html(st, sa, _(f'en {P}', EN, P))}
<section><h2>{e(_(f"Quién contrata en {P}", f"Qui contracta {EN}", f"Nork kontratatzen du {EN}"))}</h2>{quien_contrata(st, _(f'en {P}', EN, P))}{tabla_organismos(st['compradores'])}</section>
{sec_mun}
{sec_org}
{sec_faq}
{otras}
</article>'''
    migas = migas_inicio() + [(P, ruta)]
    return ruta, pagina(titulo, desc, ruta, cuerpo, migas, [ld_faq], alternas=idiomas_de(pes))


# ---------------------------------------------------------------- páginas: organismo y municipio (es, ca, eu)
def tabla_sectores(lista, pes):
    filas = []
    for s, nadj, nab in lista[:12]:
        u = en_idioma(f'/licitaciones/{s[1]}/{slug(pes)}/') if pes and (s[0], pes) in D_GLOBAL.combis else (f'/licitaciones/{s[1]}/' if LANG == 'es' else '')
        filas.append((snom(s), u, nab, nadj))
    return tabla_conteo(_('Sector', 'Sector', 'Arloa'), filas) if filas else ''


D_GLOBAL = None


def pg_organismo(D, k):
    o = D.orgs[k]
    nombre, pes = o['nombre'], o['prov']
    hoy = D.hoy
    filas, ab = D.org_adj[k], D.org_ab[k]
    st, sa = D.stats(('o', k), filas), stats_abiertas(ab)
    ruta = en_idioma(o['ruta'])
    na = len(ab)
    N = o['corto']
    P = pnom(pes) if pes else ''
    reg = PROV[pes][1] if pes else ''
    if LANG == 'eu':
        titulo = f'{N}: lizitazioak eta kontratuak' + (f' ({num(na)} irekita)' if na else '') + ' | PROPO'
        desc = f'{nombre}: lizitazio irekiak eta azken 12 hilabeteetan esleitutako kontratuak, zenbatekoak, eskaintzak kontratu bakoitzeko, batez besteko beherapena eta esleipendunak.'
        h1 = f'{nombre}: lizitazioak'
        lead = (f'<strong>{eu_n(na, "lizitazio")}</strong> irekita gaur' if na else 'Une honetan ez du lizitaziorik irekita')
        lead += (f'; azken 12 hilabeteetan <strong>{eu_n(st["n"], "kontratu")}</strong> esleitu ditu' + (f' ({eur(st["total"])})' if st['total'] else '') if st['n'] else '') + '.'
        ambito = N
    elif LANG == 'ca':
        titulo = f'Licitacions {ca_de(N)}' + (f': {plural(na, "oberta", "obertes")}' if na else '') + ' | PROPO'
        desc = f'Licitacions obertes i contractes adjudicats {ca_de(nombre)} en els darrers 12 mesos: imports, ofertes per contracte, baixa mitjana i empreses adjudicatàries.'
        h1 = f'Licitacions {ca_de(nombre)}'
        lead = (f'{e(nombre)} té avui <strong>{plural(na, "licitació oberta", "licitacions obertes")}</strong>' if na else f'{e(nombre)} no té cap licitació oberta ara mateix')
        lead += (f' i en els darrers 12 mesos ha adjudicat <strong>{plural(st["n"], "contracte", "contractes")}</strong>' + (f' per {eur(st["total"])}' if st['total'] else '') if st['n'] else '') + '.'
        ambito = ca_de(N)
    else:
        titulo = f'Licitaciones de {N}' + (f': {plural(na, "abierta", "abiertas")}' if na else '') + ' | PROPO'
        desc = f'Licitaciones abiertas y contratos adjudicados por {nombre} en los últimos 12 meses: importes, ofertas por contrato, baja media y empresas adjudicatarias.'
        h1 = f'Licitaciones de {nombre}'
        lead = (f'{e(nombre)} tiene hoy <strong>{plural(na, "licitación abierta", "licitaciones abiertas")}</strong>' if na else f'{e(nombre)} no tiene ninguna licitación abierta ahora mismo')
        lead += (f' y en los últimos 12 meses adjudicó <strong>{plural(st["n"], "contrato", "contratos")}</strong>' + (f' por {eur(st["total"])}' if st['total'] else '') if st['n'] else '') + '.'
        ambito = f'de {N}'
    tipo = tipo_t(tipo_organismo(nombre))
    kicker = ' · '.join(x for x in (P, com(reg) if reg else _('Ámbito estatal', 'Àmbit estatal', 'Estatu mailakoa')) if x) + ' · ' + actualizado(hoy)
    sec_ab = (f'<section id="abiertas"><h2>{_("Licitaciones abiertas", "Licitacions obertes", "Lizitazio irekiak")}</h2>'
              + (lista_licitaciones(ab, hoy, sin_org=True) if ab else _('<p>Ahora mismo no tiene ninguna con el plazo abierto. Apúntate a PROPO y te avisamos en cuanto publique la siguiente que encaje con tu empresa.</p>',
                                                          '<p>Ara mateix no en té cap amb el termini obert. Apunta’t a PROPO i t’avisarem quan publiqui la següent que encaixi amb la teva empresa.</p>',
                                                          '<p>Une honetan ez du epea irekita duen bat ere. Eman izena PROPOn eta zure enpresari egokitzen zaion hurrengoa argitaratzen duenean abisatuko dizugu.</p>'))
              + '</section>')
    secs = sectores_de(filas, ab)
    sec_sec = (f'<section><h2>{e(_(f"Qué contrata {N}", f"Què contracta {nombre}", "Zer kontratatzen du"))}</h2>{tabla_sectores(secs, pes)}</section>') if secs else ''
    ganan = (f'<section><h2>{e(_(f"Empresas que más contratos ganan con {N}", f"Empreses que més contractes guanyen amb {nombre}", "Kontratu gehien irabazten dituzten enpresak"))}</h2>{tabla_empresas(st["ganadores"])}</section>'
             if len(st['ganadores']) >= 3 else '')
    ultimas = (f'<section><h2>{_("Últimas adjudicaciones", "Darreres adjudicacions", "Azken esleipenak")}</h2>{adjudicaciones_recientes(st["recientes"])}{mayor_html(st)}</section>'
               if len(st['recientes']) >= 3 else '')
    if LANG == 'eu':
        faq = [(f'Non argitaratzen ditu {nombre} erakundeak bere lizitazioak?',
                'Bere kontratatzailearen profilean, Sektore Publikoaren Kontratazio Plataforman edo erkidegoko plataforman ostatatuta; zenbateko handienekoak EBko Aldizkari Ofizialean (TED) ere bai. PROPOk egunero berrikusten ditu eta zure enpresari egokitzen zaizkionen berri ematen dizu.')]
        if st['n_ofertas'] >= 5:
            faq.append(('Zenbat enpresa aurkezten dira bere lizitazioetara?', f'Batez beste {dec(st["ofertas"])} eskaintza kontratu bakoitzeko azken 12 hilabeteetan.'))
        if MOSTRAR_PYMES and st['n_pymes'] >= 5:
            faq.append(('ETE batek irabaz ditzake bere kontratuak?', f'Bai: esleipendun ezaguna duten kontratuen {pct(st["pymes"])} ETE batek irabazi zuen azken 12 hilabeteetan.'))
    elif LANG == 'ca':
        faq = [(f'On publica {nombre} les seves licitacions?',
                f'Al seu perfil de contractant, allotjat a la Plataforma de Contractació del Sector Públic o a {PLATAFORMA_CA.get(reg, "la plataforma de la seva comunitat")}; les d’import més alt, també a TED. PROPO les revisa cada dia i t’avisa de les que encaixen amb la teva empresa.')]
        if na:
            faq.append((f'Quantes licitacions té obertes {nombre}?', f'Avui en té {num(na)}' + (f', per un total de {eur(sa["importe"])}' if sa['importe'] else '') + '.'))
        if st['n_ofertas'] >= 5:
            faq.append(('Quantes empreses es presenten a les seves licitacions?', f'De mitjana, {dec(st["ofertas"])} ofertes per contracte en els darrers 12 mesos'
                        + (f'; en el {pct(st["una_oferta"])} dels contractes només n’hi va haver una.' if st['una_oferta'] >= 0.1 else '.')))
        if MOSTRAR_PYMES and st['n_pymes'] >= 5:
            faq.append(('Una pime pot guanyar els seus contractes?', f'Sí: el {pct(st["pymes"])} dels contractes amb adjudicatària coneguda els va guanyar una pime en els darrers 12 mesos.'))
    else:
        faq = [(f'¿Dónde publica {nombre} sus licitaciones?',
                'En su perfil de contratante, alojado en la Plataforma de Contratación del Sector Público o en la plataforma de su comunidad autónoma; las de mayor importe, también en el Diario Oficial de la UE (TED). PROPO las revisa a diario y te avisa de las que encajan con tu empresa.')]
        if na:
            faq.append((f'¿Cuántas licitaciones tiene abiertas {nombre}?', f'Hoy tiene {plural(na, "licitación abierta", "licitaciones abiertas")}' + (f', por un total de {eur(sa["importe"])}' if sa['importe'] else '') + '.'))
        if st['n_ofertas'] >= 5:
            faq.append((f'¿Cuántas empresas se presentan a las licitaciones de {nombre}?', f'De media, {dec(st["ofertas"])} ofertas por contrato en los últimos 12 meses'
                        + (f'; en el {pct(st["una_oferta"])} de los contratos solo hubo una.' if st['una_oferta'] >= 0.1 else '.')))
        if st['n_bajas'] >= 5:
            faq.append((f'¿Qué baja hacen las empresas que ganan con {nombre}?', f'La oferta ganadora quedó de media un {pct(st["baja"])} por debajo del presupuesto de licitación en los últimos 12 meses.'))
        if MOSTRAR_PYMES and st['n_pymes'] >= 5:
            faq.append((f'¿Una pyme puede ganar contratos de {nombre}?', f'Sí: el {pct(st["pymes"])} de los contratos con adjudicataria conocida los ganó una pyme en los últimos 12 meses.'))
    sec_faq, ld_faq = faq_html(faq)
    otros = [x for x in D.orgs_p.get(pes, []) if x != k][:16] if pes else []
    enl = enlaces(_(f'Otros organismos de {P}', f'Altres organismes {ca_de(P)}' if P else '', f'{GENITIVO_EU.get(pes, P)} beste erakunde batzuk'),
                  [(D.orgs[x]['nombre'], en_idioma(D.orgs[x]['ruta'])) for x in otros]
                  + ([(_(f'Todas las licitaciones de {P}', f'Totes les licitacions {ca_de(P)}', f'{GENITIVO_EU.get(pes, P)} lizitazio guztiak'), en_idioma(f'/licitaciones/provincia/{slug(pes)}/'))] if pes else []))
    nm = nombre_municipio(nombre)
    mun_link = ''
    if nm and pes:
        u = url_mun(nm, pes)
        if u:
            mun_link = f'<p>{_("Mira también todas las licitaciones con lugar de ejecución en el municipio:", "Mira també totes les licitacions amb lloc d’execució al municipi:", "Ikusi udalerrian gauzatzen diren lizitazio guztiak ere:")} <a href="{u}">{e(nm)}</a>.</p>'
    texto_cta = _(f'PROPO te avisa en cuanto {e(nombre)} publique una licitación que encaje con tu empresa, lee el pliego por ti y prepara la oferta con IA. Tú solo revisas y presentas.',
                  f'PROPO t’avisa quan {e(nombre)} publiqui una licitació que encaixi amb la teva empresa, llegeix el plec per tu i prepara l’oferta amb IA. Tu només revises i presentes.',
                  f'PROPOk abisatuko dizu {e(nombre)} erakundeak zure enpresari egokitzen zaion lizitazio bat argitaratzen duenean, plegua irakurriko du eta eskaintza AArekin prestatuko du. Zuk berrikusi eta aurkeztu besterik ez.')
    cuerpo = f'''<article>
<header class="hero">
  <p class="kicker">{e(kicker)}</p>
  <h1>{e(h1)}</h1>
  <p class="lead">{lead} <span class="sub">{e(_("Tipo de organismo: ", "Tipus d’organisme: ", "Erakunde mota: "))}{e(tipo)}.</span></p>
  {cifras_html(cifras_std(na, st))}
</header>
{sec_ab}
{cta(_('No te pierdas su próxima licitación', 'No et perdis la seva pròxima licitació', 'Ez galdu bere hurrengo lizitazioa'), texto_cta, '', pes or '')}
{claves_html(st, sa, ambito)}
{requisitos_html(sa, ambito)}
{sec_sec}
{ganan}
{ultimas}
{mun_link}
{sec_faq}
{enl}
</article>'''
    migas = migas_inicio()
    if pes:
        migas.append((P, en_idioma(f'/licitaciones/provincia/{slug(pes)}/')))
    migas.append((N, ruta))
    org_ld = {'@type': 'GovernmentOrganization', 'name': nombre, 'url': BASE + ruta}
    if pes:
        org_ld['areaServed'] = P
    return ruta, pagina(titulo, desc, ruta, cuerpo, migas, [ld_faq, org_ld], alternas=o['idiomas'])


def pg_municipio(D, k):
    m = D.muns[k]
    nombre, pes = m['nombre'], m['prov']
    reg = PROV[pes][1]
    hoy = D.hoy
    ab, filas = D.mun_ab[k], D.mun_adj[k]
    st, sa = D.stats(('m',) + k, filas), stats_abiertas(ab)
    ruta = en_idioma(m['ruta'])
    na = len(ab)
    P = pnom(pes)
    dist = norm(nombre) != norm(pes) and norm(nombre) != norm(P)
    if LANG == 'eu':
        titulo = f'{nombre}: lizitazio publikoak' + (f' ({P})' if dist else '') + (f' · {num(na)} irekita' if na else '') + ' | PROPO'
        desc = f'{nombre}: lizitazio publiko irekiak eta udalak azken 12 hilabeteetan esleitutako kontratuak, zenbatekoak, lehia eta esleipendunak.'
        h1 = f'{nombre}: lizitazio publikoak'
        lead = (f'Gaur <strong>{eu_n(na, "lizitazio")}</strong> {"dago" if na == 1 else "daude"} irekita udalerrian gauzatzeko' if na else 'Une honetan ez dago lizitaziorik irekita udalerrian')
        lead += (f'; udalak <strong>{eu_n(st["n"], "kontratu")}</strong> esleitu ditu azken 12 hilabeteetan' + (f' ({eur(st["total"])})' if st['total'] else '') if st['n'] else '') + '.'
        ambito = nombre
        titulo_claves = f'Nola esleitzen ditu udalak kontratuak: {nombre}'
    elif LANG == 'ca':
        titulo = f'Licitacions {ca_a(nombre)}' + (f' ({P})' if dist else '') + (f': {plural(na, "oberta", "obertes")}' if na else '') + ' | PROPO'
        desc = f'Licitacions públiques obertes {ca_a(nombre)} i contractes adjudicats per l’Ajuntament en els darrers 12 mesos: imports, competència i empreses adjudicatàries.'
        h1 = f'Licitacions públiques {ca_a(nombre)}'
        lead = (f'Avui hi ha <strong>{plural(na, "licitació oberta", "licitacions obertes")}</strong> per executar {e(ca_a(nombre))}' if na else f'Ara mateix no hi ha cap licitació oberta {e(ca_a(nombre))}')
        lead += (f', i l’Ajuntament ha adjudicat <strong>{plural(st["n"], "contracte", "contractes")}</strong> en els darrers 12 mesos' + (f' per {eur(st["total"])}' if st['total'] else '') if st['n'] else '') + '.'
        ambito = f'de l’Ajuntament {ca_de(nombre)}'
        titulo_claves = None
    else:
        titulo = f'Licitaciones en {nombre}' + (f' ({P})' if dist else '') + (f': {plural(na, "abierta", "abiertas")}' if na else '') + ' | PROPO'
        desc = f'Licitaciones públicas abiertas en {nombre} y contratos adjudicados por el Ayuntamiento en los últimos 12 meses: importes, competencia y empresas adjudicatarias.'
        h1 = f'Licitaciones públicas en {nombre}'
        lead = (f'Hoy hay <strong>{plural(na, "licitación abierta", "licitaciones abiertas")}</strong> para ejecutar en {e(nombre)}' if na else f'Ahora mismo no hay ninguna licitación abierta en {e(nombre)}')
        lead += (f', y el Ayuntamiento adjudicó <strong>{plural(st["n"], "contrato", "contratos")}</strong> en los últimos 12 meses' + (f' por {eur(st["total"])}' if st['total'] else '') if st['n'] else '') + '.'
        ambito = f'del Ayuntamiento de {nombre}'
        titulo_claves = None
    sec_ab = (f'<section id="abiertas"><h2>{e(_(f"Licitaciones abiertas en {nombre}", f"Licitacions obertes {ca_a(nombre)}", f"Lizitazio irekiak: {nombre}"))}</h2>'
              + (lista_licitaciones(ab, hoy) if ab else _('<p>Ahora mismo no hay ninguna con el plazo abierto. Apúntate a PROPO y te avisamos de la siguiente.</p>',
                                                          '<p>Ara mateix no n’hi ha cap amb el termini obert. Apunta’t a PROPO i t’avisarem de la següent.</p>',
                                                          '<p>Une honetan ez dago epea irekita duen bat ere. Eman izena PROPOn eta hurrengoaren berri emango dizugu.</p>'))
              + '</section>')
    compradores = Counter(r[T_BUYER] for r in ab)
    for _r, b, _w in filas:
        compradores[b] += 1
    quien = (f'<section><h2>{e(_(f"Quién licita en {nombre}", f"Qui licita {ca_a(nombre)}", f"Nork lizitatzen du: {nombre}"))}</h2>'
             + tabla([(enlace_org(n), c) for n, c in compradores.most_common(10)], _('Organismo', 'Organisme', 'Erakundea'), _('Licitaciones', 'Licitacions', 'Lizitazioak')) + '</section>') if compradores else ''
    secs = sectores_de(filas, ab)
    sec_sec = (f'<section><h2>{e(_(f"Qué se contrata en {nombre}", f"Què es contracta {ca_a(nombre)}", f"Zer kontratatzen da: {nombre}"))}</h2>{tabla_sectores(secs, pes)}</section>') if secs else ''
    ganan = (f'<section><h2>{e(_(f"Empresas que más contratos ganan con el Ayuntamiento de {nombre}", f"Empreses que més contractes guanyen amb l’Ajuntament {ca_de(nombre)}", f"Udalaren kontratu gehien irabazten dituzten enpresak: {nombre}"))}</h2>{tabla_empresas(st["ganadores"])}</section>'
             if len(st['ganadores']) >= 3 else '')
    ultimas = (f'<section><h2>{_("Últimas adjudicaciones del Ayuntamiento", "Darreres adjudicacions de l’Ajuntament", "Udalaren azken esleipenak")}</h2>{adjudicaciones_recientes(st["recientes"])}{mayor_html(st)}</section>'
               if len(st['recientes']) >= 3 else '')
    if LANG == 'eu':
        faq = [(f'Non argitaratzen dira {nombre} udalerriko lizitazioak?',
                'Udalaren kontratatzailearen profilean eta Sektore Publikoaren Kontratazio Plataforman edo erkidegoko plataforman. Udalerrian gauzatzen diren beste erakunde batzuen kontratuak (foru aldundia, Eusko Jaurlaritza, Nafarroako Gobernua...) haien profiletan argitaratzen dira. PROPOk guztiak biltzen ditu.')]
        if na:
            faq.append((f'Zenbat lizitazio daude irekita orain {nombre} udalerrian?', f'Gaur: {num(na)}' + (f', guztira {eur(sa["importe"])}' if sa['importe'] else '') + '.'))
    elif LANG == 'ca':
        faq = [(f'On es publiquen les licitacions {ca_de(nombre)}?',
                f'Al perfil de contractant de l’Ajuntament, a la Plataforma de Contractació del Sector Públic o a {PLATAFORMA_CA.get(reg, "la plataforma autonòmica")}. Els contractes d’altres organismes que s’executen al municipi (consell comarcal, diputació, Generalitat...) es publiquen als seus perfils. PROPO els reuneix tots.')]
        if na:
            faq.append((f'Quantes licitacions hi ha obertes ara {ca_a(nombre)}?', f'Avui n’hi ha {num(na)}' + (f', per un total de {eur(sa["importe"])}' if sa['importe'] else '') + '.'))
        if st['n_ofertas'] >= 5:
            faq.append((f'Quanta competència hi ha als contractes de l’Ajuntament {ca_de(nombre)}?', f'De mitjana, {dec(st["ofertas"])} ofertes per contracte en els darrers 12 mesos.'))
    else:
        faq = [(f'¿Dónde se publican las licitaciones de {nombre}?',
                f'En el perfil de contratante del Ayuntamiento, alojado en la Plataforma de Contratación del Sector Público o en la plataforma de {COMUNIDADES[reg]}. Los contratos de otros organismos que se ejecutan en el municipio (diputación, comunidad autónoma, Estado...) se publican en sus perfiles. PROPO los reúne todos.')]
        if na:
            faq.append((f'¿Cuántas licitaciones hay abiertas ahora en {nombre}?', f'Hoy hay {plural(na, "licitación abierta", "licitaciones abiertas")}' + (f', por un total de {eur(sa["importe"])}' if sa['importe'] else '') + '.'))
        if st['n_ofertas'] >= 5:
            faq.append((f'¿Cuánta competencia hay en los contratos del Ayuntamiento de {nombre}?', f'De media, {dec(st["ofertas"])} ofertas por contrato en los últimos 12 meses'
                        + (f'; en el {pct(st["una_oferta"])} de los contratos solo se presentó una empresa.' if st['una_oferta'] >= 0.1 else '.')))
        if MOSTRAR_PYMES and st['n_pymes'] >= 5:
            faq.append((f'¿Las pymes ganan contratos en {nombre}?', f'Sí: el {pct(st["pymes"])} de los contratos del Ayuntamiento con adjudicataria conocida los ganó una pyme en los últimos 12 meses.'))
    sec_faq, ld_faq = faq_html(faq)
    otros = [x for x in D.muns_p.get(pes, []) if x != k][:30]
    enl = enlaces(_(f'Otros municipios de {P}', f'Altres municipis {ca_de(P)}', f'{GENITIVO_EU.get(pes, P)} beste udalerri batzuk'),
                  [(D.muns[x]['nombre'], en_idioma(D.muns[x]['ruta'])) for x in otros]
                  + [(_(f'Todas las licitaciones de {P}', f'Totes les licitacions {ca_de(P)}', f'{GENITIVO_EU.get(pes, P)} lizitazio guztiak'), en_idioma(f'/licitaciones/provincia/{slug(pes)}/'))])
    texto_cta = _(f'PROPO te avisa de las licitaciones de {e(nombre)} y alrededores que encajan con tu empresa, lee el pliego por ti y prepara la oferta con IA.',
                  f'PROPO t’avisa de les licitacions {e(ca_de(nombre))} i rodalia que encaixen amb la teva empresa, llegeix el plec per tu i prepara l’oferta amb IA.',
                  f'PROPOk {e(nombre)} inguruko lizitazioen berri ematen dizu zure enpresari egokitzen bazaizkio, plegua irakurtzen du eta eskaintza AArekin prestatzen du.')
    cuerpo = f'''<article>
<header class="hero">
  <p class="kicker">{e(P)}, {e(com(reg))} · {actualizado(hoy)}</p>
  <h1>{e(h1)}</h1>
  <p class="lead">{lead}</p>
  {cifras_html(cifras_std(na, st))}
</header>
{sec_ab}
{cta(_('Te avisamos de las licitaciones de tu zona', 'T’avisem de les licitacions de la teva zona', 'Zure inguruko lizitazioen berri emango dizugu'), texto_cta, '', pes)}
{claves_html(st, sa, ambito, titulo_claves)}
{quien}
{sec_sec}
{ganan}
{ultimas}
{sec_faq}
{enl}
</article>'''
    migas = migas_inicio() + [(P, en_idioma(f'/licitaciones/provincia/{slug(pes)}/')), (nombre, ruta)]
    place = {'@type': 'Place', 'name': nombre, 'containedInPlace': {'@type': 'AdministrativeArea', 'name': P}}
    return ruta, pagina(titulo, desc, ruta, cuerpo, migas, [ld_faq, place], alternas=m['idiomas'])


def pg_indice_regional(D):
    """Portada de /ca/ y /eu/: provincias, municipios y organismos de las regiones de ese idioma."""
    hoy = D.hoy
    ruta = en_idioma('/licitaciones/')
    provs = [p for p in PROVINCIAS if p[1] in REGIONES[LANG]]
    ab = sorted((r for p in provs for r in D.ab_p.get(p[0], [])), key=lambda r: (r[T_DEADLINE] or '9999', r[T_ID]))
    adj = [a for p in provs for a in D.adj_p.get(p[0], [])]
    st = D.stats(('reg', LANG), adj)
    na = len(ab)
    if LANG == 'ca':
        zona = 'Catalunya, la Comunitat Valenciana i les Illes Balears'
        titulo = f'Licitacions públiques a {zona} ({plural(na, "oberta", "obertes")}) | PROPO'
        desc = f'Licitacions públiques obertes a {zona} per província, municipi, organisme i sector: {num(na)} obertes avui i {num(st["n"])} contractes adjudicats en 12 mesos.'
        h1 = f'Licitacions públiques a {zona}'
        lead = 'Totes les licitacions obertes de la Plataforma de Contractació del Sector Públic, les plataformes autonòmiques i TED, ordenades per província, municipi, organisme i sector. Amb dades de cada mercat: quantes empreses s’hi presenten, quina baixa es fa i qui guanya.'
    else:
        zona = 'Euskadi eta Nafarroa'
        titulo = f'Lizitazio publikoak Euskadin eta Nafarroan ({num(na)} irekita) | PROPO'
        desc = f'Euskadiko eta Nafarroako lizitazio publiko irekiak lurralde, udalerri, erakunde eta arloka: {num(na)} irekita gaur eta {num(st["n"])} kontratu esleitu azken 12 hilabeteetan.'
        h1 = 'Lizitazio publikoak Euskadin eta Nafarroan'
        lead = 'Sektore Publikoaren Kontratazio Plataformako, plataforma autonomikoetako eta TEDeko lizitazio ireki guztiak, lurralde, udalerri, erakunde eta arloka ordenatuta. Merkatu bakoitzaren datuekin: zenbat enpresa aurkezten diren, zer beherapen egiten den eta nork irabazten duen.'
    tiles = ''.join(f'<a class="tile" href="{en_idioma("/licitaciones/provincia/" + slug(p[0]) + "/")}"><b>{e(pnom(p[0]))}</b><span>{num(len(D.ab_p.get(p[0], [])))} {_("", "obertes", "irekita")}</span></a>' for p in provs)
    bloques = ''
    for p in provs:
        combis = sorted((s for s in SECTORES if (s[0], p[0]) in D.combis), key=lambda s: -D.total(s[0], p[0]))
        if combis:
            bloques += enlaces(_('', f'Per sector {ca_a(pnom(p[0]))}', f'Arloka: {pnom(p[0])}'), [(snom(s), en_idioma(f'/licitaciones/{s[1]}/{slug(p[0])}/')) for s in combis])
    muns = sorted((k for p in provs for k in D.muns_p.get(p[0], [])), key=lambda k: -D.muns[k]['n'])[:80]
    orgs = sorted((k for p in provs for k in D.orgs_p.get(p[0], [])), key=lambda k: -D.orgs[k]['n'])[:60]
    cif = [(num(na), _('', 'licitacions obertes ara', 'lizitazio irekita orain')), (num(st['n']), _('', 'contractes adjudicats en 12 mesos', 'kontratu esleitu 12 hilabetean')),
           (eur(st['total']), _('', 'adjudicats en 12 mesos', 'esleituta 12 hilabetean'))]
    if MOSTRAR_PYMES and st['n_pymes'] >= 5:
        cif.append((pct(st['pymes']), _('', 'dels contractes els va guanyar una pime', 'kontratuetatik ETE batek irabazi zituen')))
    cuerpo = f'''<article>
<header class="hero">
  <p class="kicker">{actualizado(hoy)}</p>
  <h1>{e(h1)}</h1>
  <p class="lead">{lead}</p>
  {cifras_html(cif)}
</header>
<section id="provincies"><h2>{_('', 'Per província', 'Lurraldeka')}</h2><div class="tiles">{tiles}</div></section>
<section id="abiertas"><h2>{_('', 'Les que tanquen abans', 'Lehenago ixten direnak')}</h2>{lista_licitaciones(ab, hoy, 20, mas_texto=_('', 'Busca-les per província, municipi o sector.', 'Bilatu lurralde, udalerri edo arloka.'))}</section>
{cta(_('', 'Troba les teves licitacions sense buscar', 'Aurkitu zure lizitazioak bilatu gabe'), _('', 'PROPO revisa cada dia totes les plataformes, t’avisa de les licitacions que encaixen amb la teva empresa, llegeix el plec per tu i prepara l’oferta amb IA.', 'PROPOk egunero plataforma guztiak berrikusten ditu, zure enpresari egokitzen zaizkion lizitazioen berri ematen dizu, plegua irakurtzen du eta eskaintza AArekin prestatzen du.'))}
{claves_html(st, None, _('', 'a ' + zona, zona))}
{enlaces(_('', 'Licitacions per municipi', 'Lizitazioak udalerrika'), [(D.muns[k]['nombre'], en_idioma(D.muns[k]['ruta'])) for k in muns])}
{enlaces(_('', 'Organismes que més contracten', 'Gehien kontratatzen duten erakundeak'), [(D.orgs[k]['nombre'], en_idioma(D.orgs[k]['ruta'])) for k in orgs])}
{bloques}
{enlaces(_('', 'Altres idiomes', 'Beste hizkuntza batzuk'), [('Castellano · toda España', '/licitaciones/'), (_('', 'Euskara', 'Català'), '/' + _('', 'eu', 'ca') + '/licitaciones/')])}
</article>'''
    return ruta, pagina(titulo, desc, ruta, cuerpo, migas_inicio())


# ---------------------------------------------------------------- páginas solo en castellano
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
    if MOSTRAR_PYMES and st['n_pymes'] >= 5:
        cif.append((pct(st['pymes']), 'de los contratos los ganó una pyme'))
    grandes_m = sorted(D.muns, key=lambda k: -D.muns[k]['n'])[:60]
    grandes_o = sorted(D.orgs, key=lambda k: -D.orgs[k]['n'])[:40]
    cuerpo = f'''<article>
<header class="hero">
  <p class="kicker">Datos actualizados el {fecha(hoy.isoformat())}</p>
  <h1>Licitaciones públicas en España</h1>
  <p class="lead">Todas las licitaciones abiertas de la Plataforma de Contratación del Sector Público, las plataformas autonómicas y TED, ordenadas por sector, provincia, municipio y organismo. Con datos de cada mercado: cuántas empresas se presentan, qué baja se hace y quién gana.</p>
  {cifras_html(cif)}
</header>
<section id="sectores"><h2>Por sector</h2><div class="tiles">{secs}</div></section>
<section id="provincias"><h2>Por provincia</h2><div class="coms">{provs}</div></section>
<section id="abiertas"><h2>Las que cierran antes</h2>{lista_licitaciones(D.abiertas, hoy, 20, mas_texto="Búscalas por sector o provincia.")}</section>
{cta('Encuentra tus licitaciones sin buscar', 'PROPO revisa cada día todas las plataformas, te avisa de las licitaciones que encajan con tu empresa, lee el pliego por ti y prepara la oferta con IA.')}
<section><h2>Herramientas gratis para licitar</h2><div class="herr">
<a href="/herramientas/calculadora-baja-temeraria/"><b>Calculadora de baja temeraria</b><span>¿Tu oferta es anormalmente baja? Con los criterios del artículo 85 del RGLCAP.</span></a>
<a href="/herramientas/calculadora-puntos-oferta-economica/"><b>Puntos de la oferta económica</b><span>Calcula cuántos puntos saca cada oferta con las fórmulas más usadas.</span></a>
<a href="/herramientas/calculadora-garantias/"><b>Garantía provisional y definitiva</b><span>Cuánto tienes que depositar si ganas.</span></a>
<a href="/herramientas/">Ver todas las herramientas →</a>
</div></section>
{claves_html(st, None, 'en España')}
{enlaces('Licitaciones por municipio', [(D.muns[k]['nombre'], D.muns[k]['ruta']) for k in grandes_m])}
{enlaces('Organismos que más contratan', [(D.orgs[k]['nombre'], D.orgs[k]['ruta']) for k in grandes_o])}
{enlaces('En otros idiomas', [('Licitacions a Catalunya, València i Balears (català)', '/ca/licitaciones/'), ('Lizitazioak Euskadin eta Nafarroan (euskara)', '/eu/licitaciones/')])}
</article>'''
    return ruta, pagina(titulo, desc, ruta, cuerpo, [('Licitaciones', ruta)])


def pg_licitacion(D, r, cerrada, relacionadas):
    hoy = D.hoy
    ruta = url_licitacion(r)
    tit = titulo_lic(r[T_TITLE])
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
    datos = [('Organismo', enlace_org(r[T_BUYER]))]
    if donde:
        u = url_mun(lugar, pnombre) if lugar else ''
        datos.append(('Lugar de ejecución', (f'<a href="{u}">{e(lugar)}</a>' + e(donde[len(lugar):])) if u else e(donde)))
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
        datos.append(('Duración', duracion(r[T_DUR])))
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
        herr = (' Calcula cuántos puntos sacarías con la <a href="/herramientas/calculadora-puntos-oferta-economica/">calculadora de la oferta económica</a>'
                ' y si tu precio sería temerario con la <a href="/herramientas/calculadora-baja-temeraria/">calculadora de baja temeraria</a>.') if precio else ''
        sec_crit = (f'<section><h2>Criterios de adjudicación</h2><p>{nota}</p><div class="tabla"><table><thead><tr><th scope="col">Criterio</th><th scope="col">Cómo se valora</th>'
                    f'<th scope="col" class="n">Puntos</th></tr></thead><tbody>{filas_c}</tbody></table></div><p class="nota">{herr.strip()}</p></section>')
    rq = reqs_utiles(r)
    sec_req = ''
    if rq:
        sec_req = ('<section><h2>Requisitos de solvencia publicados</h2><ul class="claves">' + ''.join(f'<li>{e(recortar(q, 320))}</li>' for q in rq[:8]) + '</ul>'
                   '<p class="nota">Además, hay que tener capacidad de obrar, estar al corriente con Hacienda y la Seguridad Social y no estar en prohibición de contratar. Los detalles están en el pliego. '
                   'Prepara los papeles con nuestra <a href="/herramientas/checklist-documentacion-licitacion/">lista de documentación para licitar</a>.</p></section>')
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
        if MOSTRAR_PYMES and st['n_pymes'] >= 5:
            fr.append(f'el <strong>{pct(st["pymes"])}</strong> de los contratos los gana una pyme')
        if fr:
            contexto = (f'<section><h2>Qué esperar</h2><p>En los contratos {e(sec[3])} en {e(pnombre)} de los últimos 12 meses, '
                        + (', '.join(fr[:-1]) + ' y ' if len(fr) > 1 else '') + fr[-1] + '. '
                        f'<a href="/licitaciones/{sec[1]}/{slug(pnombre)}/">Ver todo el mercado {e(sec[3])} en {e(pnombre)}</a>.</p></section>')
    uo = url_org(r[T_BUYER])
    if uo:
        contexto += f'<p>¿Quieres saber cómo contrata este organismo? <a href="{uo}">Mira todas las licitaciones y adjudicaciones de {e(r[T_BUYER])}</a>.</p>'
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
{'' if cerrada else enlaces('Para preparar la oferta', [('Cómo presentarse a una licitación', '/guias/como-presentarse-a-una-licitacion/'), ('Requisitos y solvencia', '/guias/requisitos-licitacion/'), ('Cómo hacer la memoria técnica', '/memoria-tecnica-licitacion/'), ('Calculadora de baja temeraria', '/herramientas/calculadora-baja-temeraria/'), ('Preparar la oferta con IA', '/preparar-licitaciones/')])}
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
<section><h2>Herramientas gratis</h2>
<p>Mientras tanto, puedes leer nuestras <a href="/guias/">guías para licitar</a> y usar gratis las <a href="/herramientas/">herramientas</a>: calculadora de baja temeraria, puntos de la oferta económica, garantías, contrato menor y clasificación, y la lista de documentación.</p></section>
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
<section><h2>Qué datos recogemos</h2><p>Solo el correo electrónico que escribes en el formulario «Avísame» y, si lo indicas, el sector y la provincia de la página desde la que te apuntas. No usamos cookies de publicidad ni de seguimiento en estas páginas. Las herramientas gratuitas hacen los cálculos en tu navegador: lo que escribes en ellas no se envía a ningún sitio.</p></section>
<section><h2>Para qué</h2><p>Para avisarte del lanzamiento de PROPO y, si quieres, invitarte a probarlo antes. No vendemos ni cedemos tu correo a nadie. La base legal es tu consentimiento al enviar el formulario.</p></section>
<section><h2>Quién lo trata</h2><p>PROPO. Contacto: <a href="mailto:hola@propo.es">hola@propo.es</a>. El formulario se envía a través de FormSubmit, que solo lo usa para hacérnoslo llegar.</p></section>
<section><h2>Cuánto tiempo</h2><p>Hasta que te des de baja o, como máximo, un año después del lanzamiento si no creas una cuenta.</p></section>
<section><h2>Tus derechos</h2><p>Puedes pedir en cualquier momento ver, corregir o borrar tus datos escribiendo a <a href="mailto:hola@propo.es">hola@propo.es</a>. Si crees que no los tratamos bien, puedes reclamar ante la Agencia Española de Protección de Datos (aepd.es).</p></section>
<section><h2>Datos de las licitaciones</h2><p>Los datos de licitaciones, organismos y empresas adjudicatarias son públicos y proceden de las plataformas oficiales de contratación. No publicamos nombres de personas físicas: cuando un contrato lo gana un autónomo, aparece como «un autónomo». Si ves algún dato que deba corregirse, escríbenos.</p></section>
</article>'''
    return ruta, pagina('Privacidad · PROPO', 'Cómo trata PROPO los datos que dejas en el formulario de aviso y de dónde salen los datos de licitaciones.',
                        ruta, cuerpo, [('Licitaciones', '/licitaciones/'), ('Privacidad', ruta)])


# ---------------------------------------------------------------- salida
def escribir(out, ruta, contenido):
    partes = ruta.strip('/').split('/')
    p = os.path.join(out, *partes, 'index.html') if ruta.endswith('/') else os.path.join(out, *partes)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w', encoding='utf8') as f:
        f.write(contenido)


def redireccion(dest, texto='Ir a la página'):
    """Página que lleva a otra dirección del sitio (GitHub Pages no permite redirecciones de servidor).
    Google trata la recarga inmediata como una redirección permanente y pasa la página indexada a la nueva."""
    return (f'<!doctype html><html lang="es"><head><meta charset="utf-8"><title>PROPO</title>'
            f'<link rel="canonical" href="{BASE}{dest}"><meta name="robots" content="noindex">'
            f'<meta http-equiv="refresh" content="0; url={dest}"><script>location.replace("{dest}"+location.search)</script>'
            f'</head><body><a href="{dest}">{texto}</a></body></html>')


def redirigir_fichas(D, data_dir, out, hoy_s, cuenta, escribe=True):
    """Fichas de licitación que ya no salen pero son otra copia de una que sí: su dirección redirige a esa.
    Pasa cuando llega la misma licitación por otra fuente (TED, plataforma autonómica) o con el plazo ampliado
    (se queda la copia más reciente), cuando cambia el título o cuando la copia vieja desaparece de los datos.
    Las direcciones publicadas se recuerdan REGISTRO_DIAS en DATA_DIR/_seo_publicadas.json con sus señales de copia."""
    publicadas = D.abiertas + D.cerradas
    por_id, por_clave = {}, {}
    for r in publicadas:                        # primero las abiertas: si hay copia abierta y cerrada, gana la abierta
        u = url_licitacion(r)
        por_id[r[T_ID]] = u
        for k in claves_dup(r):
            por_clave.setdefault(json.dumps(k, ensure_ascii=False), u)
    actuales = set(por_id.values())

    ruta_reg = os.path.join(data_dir, '_seo_publicadas.json')
    try:
        reg = json.load(open(ruta_reg, encoding='utf8'))
    except (OSError, ValueError):
        reg = {}
    limite = (dt.date.fromisoformat(hoy_s) - dt.timedelta(days=REGISTRO_DIAS)).isoformat()
    reg = {u: v for u, v in reg.items() if v[1] >= limite}
    # Las filas que siguen en los datos (incluidas las copias que no se publican) dan sus señales al día.
    for r in D.todas:
        u = url_licitacion(r)
        if u not in actuales:
            reg[u] = [r[T_ID], hoy_s, [json.dumps(k, ensure_ascii=False) for k in claves_dup(r)]]

    n = 0
    for u, (ident, _visto, claves) in reg.items():
        if u in actuales:
            continue
        dest = por_id.get(ident) or next((por_clave[k] for k in claves if k in por_clave), None)
        if dest and dest != u:
            n += 1
            if escribe:
                escribir(out, u, redireccion(dest, 'Ir a la licitación'))
    for r in publicadas:
        reg[por_id[r[T_ID]]] = [r[T_ID], hoy_s, [json.dumps(k, ensure_ascii=False) for k in claves_dup(r)]]
    if escribe:
        with open(ruta_reg, 'w', encoding='utf8') as f:
            json.dump(reg, f, ensure_ascii=False, separators=(',', ':'))
    cuenta[('redirección de ficha', 'es')] += n


def main():
    global LANG, D_GLOBAL
    import herramientas, guias
    data_dir, out = sys.argv[1], sys.argv[2]
    solo = set(sys.argv[sys.argv.index('--solo') + 1].split(',')) if '--solo' in sys.argv else None
    hoy = dt.date.today()
    D = D_GLOBAL = Datos(data_dir, hoy)
    os.makedirs(os.path.join(out, 'licitaciones'), exist_ok=True)
    with open(os.path.join(out, 'licitaciones', 'estilo.css'), 'w', encoding='utf8') as f:
        f.write(CSS)
    with open(os.path.join(out, 'licitaciones', 'avisame.js'), 'w', encoding='utf8') as f:
        f.write(JS.replace('__WAITLIST__', WAITLIST).replace('__SB_URL__', SB_URL).replace('__SB_KEY__', SB_KEY))
    import shutil
    estaticos = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static')
    for n in ('og.png', 'logo.png'):
        shutil.copy(os.path.join(estaticos, n), os.path.join(out, 'licitaciones', n))
    mapa = []
    hoy_s = hoy.isoformat()
    cuenta = Counter()

    fechas = Fechas(data_dir, hoy_s)

    def poner(ruta_doc, lastmod=None, prio='0.6', tipo=''):
        ruta, doc = ruta_doc
        if lastmod is None:             # las fichas llevan la de su anuncio; las demás, la del día en que cambiaron
            lastmod = fechas.de(ruta, doc)
        doc = poner_fecha(doc, lastmod)
        mapa.append((ruta, lastmod, prio))
        cuenta[(tipo, LANG)] += 1
        if solo is None or ruta in solo:
            escribir(out, ruta, doc)

    LANG = 'es'
    poner(pg_indice(D), prio='1.0', tipo='índice')
    for sec in SECTORES:
        poner(pg_sector(D, sec), prio='0.9', tipo='sector')
    for lang in ('es', 'ca', 'eu'):
        LANG = lang
        if lang != 'es':
            poner(pg_indice_regional(D), prio='0.9', tipo='índice')
        for prov in PROVINCIAS:
            if lang in idiomas_de(prov[0]):
                poner(pg_provincia(D, prov), prio='0.9', tipo='provincia')
        for sec in SECTORES:
            for prov in PROVINCIAS:
                if (sec[0], prov[0]) in D.combis and lang in idiomas_de(prov[0]):
                    poner(pg_sector_provincia(D, sec, prov), prio='0.8', tipo='sector × provincia')
        for k in sorted(D.orgs):
            if lang in D.orgs[k]['idiomas']:
                poner(pg_organismo(D, k), prio='0.7', tipo='organismo')
        for k in sorted(D.muns):
            if lang in D.muns[k]['idiomas']:
                poner(pg_municipio(D, k), prio='0.7', tipo='municipio')
    LANG = 'es'
    for ruta_doc in herramientas.paginas(sys.modules[__name__]):
        poner(ruta_doc, prio='0.8', tipo='herramienta')
    for ruta_doc in guias.paginas(sys.modules[__name__], D):
        poner(ruta_doc, prio='0.9', tipo='guía y producto')
    # Direcciones cortas (las que salen en los vídeos de YouTube): redirigen a la herramienta, fuera del sitemap
    for corta in ('calculadora-baja-temeraria', 'calculadora-puntos-oferta-economica', 'calculadora-garantias',
                  'checklist-documentacion-licitacion', 'contrato-menor-clasificacion'):
        escribir(out, f'/{corta}/', redireccion(f'/herramientas/{corta}/', 'Ir a la herramienta'))
    vistos = Counter(norm(titulo_lic(r[T_TITLE]))[:70] for r in D.abiertas + D.cerradas)
    REPETIDOS.update(k for k, c in vistos.items() if c > 1)
    por_reg = {}
    for cerrada, filas in ((False, D.abiertas), (True, D.cerradas)):
        for r in filas:
            p = prov_of(r[T_NUTS])
            ss = sectores_of(r[T_CPV] or [])
            cand = list(D.ab_sp.get((ss[0], p), [])) if ss and p else []
            # «Parecidas» = del mismo sector: primero en la provincia, luego en la comunidad, luego en toda España;
            # solo si aun así faltan, otras de la misma provincia (antes salían alarmas o carrozas junto a un catering).
            reg = (r[T_NUTS] or '')[:4]
            if len(cand) < 7 and ss and len(reg) == 4:
                if (ss[0], reg) not in por_reg:
                    por_reg[(ss[0], reg)] = [x for x in D.ab_s.get(ss[0], []) if (x[T_NUTS] or '').startswith(reg)][:20]
                cand += [x for x in por_reg[(ss[0], reg)] if x not in cand][:10]
            if len(cand) < 7 and ss:
                cand += [x for x in D.ab_s.get(ss[0], [])[:40] if x not in cand]
            if len(cand) < 7 and p:
                cand += [x for x in D.ab_p.get(p, [])[:40] if x not in cand]
            rel = [x for x in cand if x[T_ID] != r[T_ID]][:6]
            poner(pg_licitacion(D, r, cerrada, rel), lastmod=(r[T_PUB] or '')[:10], prio='0.3' if cerrada else '0.5', tipo='licitación')
    redirigir_fichas(D, data_dir, out, hoy_s, cuenta, escribe=solo is None)
    poner(pg_sobre(), prio='0.5', tipo='texto')
    poner(pg_privacidad(), prio='0.2', tipo='texto')

    if solo is None:
        portada = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'web', 'index.html')
        with open(portada, encoding='utf8') as f:
            mapa.insert(0, ('/', fechas.de('/', f.read()), '1.0'))
        fechas.guardar()
        partes = [mapa[i:i + 40000] for i in range(0, len(mapa), 40000)]
        for n, parte in enumerate(partes, 1):
            with open(os.path.join(out, f'sitemap-{n}.xml'), 'w', encoding='utf8') as f:
                f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
                for ruta, lm, pr in parte:
                    f.write(f'<url><loc>{BASE}{html.escape(ruta)}</loc>{f'<lastmod>{lm}</lastmod>' if lm else ''}<priority>{pr}</priority></url>\n')
                f.write('</urlset>\n')
        with open(os.path.join(out, 'sitemap.xml'), 'w', encoding='utf8') as f:
            f.write('<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                    + ''.join(f'<sitemap><loc>{BASE}/sitemap-{n}.xml</loc><lastmod>{hoy_s}</lastmod></sitemap>\n' for n in range(1, len(partes) + 1))
                    + '</sitemapindex>\n')
        with open(os.path.join(out, 'robots.txt'), 'w', encoding='utf8') as f:
            f.write(f'User-agent: *\nAllow: /\nDisallow: /data/\nDisallow: /app.enc\n\nSitemap: {BASE}/sitemap.xml\n')
    print(f'{len(mapa)} páginas:')
    for (tipo, lang), n in sorted(cuenta.items()):
        print(f'  {tipo:20} {lang}  {n}')


if __name__ == '__main__':
    main()
