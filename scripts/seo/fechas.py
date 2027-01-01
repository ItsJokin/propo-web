"""Fecha de la última actualización de cada página para buscadores: la del día en que cambió lo que se lee en ella.

Google solo usa la fecha del sitemap si es verdad. Hasta el 1-ene-2027 todas las páginas decían «hoy», cambiaran o no.
Se guarda una huella del texto de cada página en DATA_DIR/_seo_fechas.json: {ruta: [huella, fecha]}. La primera vez no se
sabe cuándo cambió cada una: la fecha queda vacía y no se publica ninguna, en vez de inventarla.
"""
import hashlib, html, json, os, re

MARCA = '@@FECHA-DEL-CAMBIO@@'      # la pone pagina() en «dateModified» y la resuelve poner()

# Lo que cambia solo porque pasa el tiempo, es igual en todas (el formulario) o son enlaces a otras páginas: no cuenta como cambio.
_FUERA = [re.compile(x, re.S) for x in (
    r'<(script|style)\b.*?</\1>', r'<section class="(?:cta|enl)".*?</section>', r'<[^>]+>')]
_TIEMPO = [re.compile(x) for x in (
    r' · (?:quedan|queden) \d+ (?:días|dies)', r' · \d+ egun falta', r' \((?:hoy|mañana|avui|demà|gaur|bihar)\)',
    r'(?i:datos actualizados el|dades actualitzades el|datuak eguneratuta:) (?:\d{1,2} \S+ \d{4}|\d{4}/\d\d/\d\d)')]


def huella(doc):
    """Huella del texto principal de una página. El menú y el pie no cuentan: son los mismos en todas."""
    m = re.search(r'<main\b.*?</main>', doc, re.S)
    titulo = re.search(r'<title>(.*?)</title>', doc, re.S)
    t = (titulo.group(1) if titulo else '') + ' ' + (m.group(0) if m else doc)
    for x in _FUERA:
        t = x.sub(' ', t)
    t = re.sub(r'\s+', ' ', html.unescape(t))
    for x in _TIEMPO:
        t = x.sub('', t)
    return hashlib.sha1(t.encode('utf8')).hexdigest()[:12]


class Fechas:
    def __init__(self, data_dir, hoy_s):
        self.archivo, self.hoy, self.nuevo = os.path.join(data_dir, '_seo_fechas.json'), hoy_s, {}
        try:
            with open(self.archivo, encoding='utf8') as f:
                self.antes = json.load(f)
        except (OSError, ValueError):
            self.antes = None           # primera vez: no se sabe cuándo cambió nada

    def de(self, ruta, doc):
        """Fecha en que cambió la página, o '' si no se sabe."""
        h = huella(doc)
        if self.antes is None:
            f = ''
        else:
            previo = self.antes.get(ruta)
            f = previo[1] if previo and previo[0] == h else self.hoy
        self.nuevo[ruta] = [h, f]
        return f

    def guardar(self):
        with open(self.archivo, 'w', encoding='utf8') as f:
            json.dump(self.nuevo, f, ensure_ascii=False, separators=(',', ':'))


def poner_fecha(doc, fecha):
    return doc.replace(MARCA, fecha) if fecha else doc.replace(f'"dateModified":"{MARCA}",', '')
