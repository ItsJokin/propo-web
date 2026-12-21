"""Páginas de producto y guías para las búsquedas de quien quiere presentarse a licitaciones
(«preparar licitaciones», «licitaciones con IA», «memoria técnica», «buscador de licitaciones», «cómo presentarse»…).

Se llama desde generar.py con paginas(g, D), donde g es el módulo generar y D sus datos.
Reglas para estos textos:
- Lo que se dice de PROPO tiene que ser verdad hoy (docs/areas de PROPO). Nada de tiempos, notas ni precios no medidos.
- Solo se citan artículos de la Ley 9/2017 (LCSP) que están claros. Ante la duda, «mira el pliego».
- Las cifras salen de los datos del robot (adjudicaciones de los últimos 12 meses y licitaciones abiertas).
"""

PRODUCTO = [
    ('/preparar-licitaciones/', 'Preparar licitaciones', 'De pliego a oferta: qué hay que hacer y qué hace PROPO por ti.'),
    ('/licitaciones-con-ia/', 'Licitaciones con IA', 'Qué puede hacer la inteligencia artificial en una licitación y qué no.'),
    ('/memoria-tecnica-licitacion/', 'Memoria técnica', 'Cómo se hace una memoria técnica que puntúe y cómo la prepara PROPO.'),
    ('/buscador-licitaciones/', 'Buscador de licitaciones', 'Todas las plataformas en un sitio y avisos de lo que encaja contigo.'),
    ('/licitaciones-para-pymes/', 'Licitaciones para pymes', 'Por qué merece la pena y por dónde empezar, con datos reales.'),
]
GUIAS = [
    ('/guias/como-presentarse-a-una-licitacion/', 'Cómo presentarse a una licitación', 'Paso a paso, desde el anuncio hasta la firma del contrato.'),
    ('/guias/requisitos-licitacion/', 'Requisitos para licitar', 'Solvencia, clasificación, estar al corriente y cómo demostrarlo.'),
    ('/guias/criterios-de-adjudicacion/', 'Criterios de adjudicación', 'Cómo se puntúa una oferta: precio, fórmulas y juicio de valor.'),
]


def _art(g, ruta, nombre, titulo, desc, kicker, lead, cuerpo, faq, migas, cta, extra_ld=()):
    sec_faq, ld_faq = g.faq_html(faq) if faq else ('', None)
    html = f'''<article class="texto">
<header class="hero">
  <p class="kicker">{kicker}</p>
  <h1>{g.e(nombre)}</h1>
  <p class="lead">{lead}</p>
</header>
{cuerpo}
{cta}
{sec_faq}
{_mas(g, ruta)}
</article>'''
    ld = [x for x in (ld_faq, *extra_ld) if x]
    return ruta, g.pagina(titulo, desc, ruta, html, migas, ld)


def _mas(g, actual):
    items = [(n, r) for r, n, _d in PRODUCTO + GUIAS if r != actual]
    items += [('Herramientas gratis', '/herramientas/'), ('Licitaciones abiertas', '/licitaciones/')]
    return g.enlaces('Sigue leyendo', items)


def _articulo_ld(g, ruta, titulo, desc):
    return {'@type': 'Article', 'headline': titulo, 'description': desc, 'url': g.BASE + ruta, 'inLanguage': 'es-ES',
            'author': g.ORG, 'publisher': g.ORG, 'dateModified': g.dt.date.today().isoformat(),
            'image': g.BASE + '/licitaciones/og.png'}


COMPETIDOS = ('Abierto', 'Abierto simplificado', 'Restringido')


def _competidos(g, filas):
    """Solo los procedimientos a los que cualquier empresa puede presentarse: los negociados sin publicidad
    (casi todos con una oferta) y los derivados de acuerdos marco darían una competencia más baja de la real."""
    return [a for a in filas if a[0][g.A_PROC] in COMPETIDOS]


def _cifras(g, D):
    """Cifras reales del mercado: adjudicaciones de 12 meses (procedimientos abiertos y restringidos) y licitaciones abiertas."""
    st = D.stats(('guia-todo',), _competidos(g, D.adj))
    sa = g.stats_abiertas(D.abiertas)
    por_sector = []
    for s in g.SECTORES:
        filas = _competidos(g, D.adj_s.get(s[0], []))
        if len(filas) < 50:
            continue
        x = D.stats(('guia-sector', s[0]), filas)
        if x['n_ofertas'] < 30:
            continue
        por_sector.append((s, x))
    por_sector.sort(key=lambda t: t[1]['ofertas'])
    return st, sa, por_sector


def _tabla_sectores(g, por_sector):
    if not por_sector:
        return ''
    filas = ''.join(
        f'<tr><td><a href="/licitaciones/{s[1]}/">{g.e(s[2])}</a></td><td class="n">{g.num(x["n"])}</td>'
        f'<td class="n">{g.dec(x["ofertas"])}</td><td class="n">{g.pct(x["una_oferta"])}</td>'
        f'<td class="n">{g.pct(x["baja"]) if x["n_bajas"] >= 30 else "—"}</td></tr>'
        for s, x in por_sector)
    return ('<div class="tabla"><table><thead><tr><th scope="col">Sector</th><th scope="col" class="n">Contratos</th>'
            '<th scope="col" class="n">Ofertas por contrato</th><th scope="col" class="n">Con una sola oferta</th>'
            '<th scope="col" class="n">Baja media</th></tr></thead><tbody>' + filas + '</tbody></table></div>')


# ---------------------------------------------------------------- producto
def preparar(g, D):
    ruta = '/preparar-licitaciones/'
    cuerpo = '''<section><h2>Qué hay que hacer para preparar una licitación</h2>
<p>Preparar una oferta para un contrato público tiene siempre las mismas fases. Lo difícil no es entender cada una, sino hacerlas todas bien y a tiempo, muchas veces con dos o tres semanas de plazo.</p>
<ol class="pasos">
<li><strong>Encontrarla a tiempo.</strong> Las licitaciones se publican en la Plataforma de Contratación del Sector Público, en las plataformas de cada comunidad autónoma y, las más grandes, en el Diario Oficial de la UE (TED). Si te enteras tarde, ya no da tiempo.</li>
<li><strong>Leer los pliegos.</strong> El pliego administrativo dice qué empresa puede presentarse, qué hay que entregar y cómo se puntúa. El técnico dice qué hay que hacer. Juntos pueden pasar de cien páginas, y un detalle (un límite de páginas, un certificado, una visita obligatoria) puede dejarte fuera.</li>
<li><strong>Decidir si te presentas.</strong> ¿Cumples la solvencia? ¿Llegas con el precio? ¿Tienes opciones con los criterios que puntúan? Mejor saberlo antes de dedicarle días.</li>
<li><strong>Escribir la memoria técnica.</strong> Es lo que más puntos mueve después del precio y lo que más tiempo lleva: hay que responder a cada criterio con datos concretos de tu empresa.</li>
<li><strong>Calcular el precio.</strong> Ni tan alto que pierdas puntos ni tan bajo que caiga en baja temeraria o que no cubra los costes, sobre todo los de personal.</li>
<li><strong>Reunir la documentación.</strong> DEUC o declaración responsable, anexos del pliego, solvencia, garantías y, si ganas, certificados de Hacienda y Seguridad Social.</li>
<li><strong>Presentar.</strong> Por la plataforma electrónica, con firma digital y sin dejarlo para la última hora.</li>
</ol>
<p>Lo tienes todo, con más detalle, en la guía <a href="/guias/como-presentarse-a-una-licitacion/">cómo presentarse a una licitación</a>.</p></section>
<section><h2>Qué hace PROPO en cada paso</h2>
<ul class="claves">
<li><strong>Encuentra:</strong> revisa cada día la Plataforma de Contratación del Sector Público, las plataformas autonómicas y TED, y te avisa por correo de las licitaciones que encajan con tu sector, tu zona y tu tamaño.</li>
<li><strong>Lee el pliego por ti:</strong> PDF, Word, Excel, comprimidos y documentos escaneados, hasta 1.500 páginas por licitación. Te dice qué piden, qué solvencia necesitas, cómo se puntúa cada criterio y si cumples. Cada requisito va con la cita literal y la página del pliego, para que lo compruebes.</li>
<li><strong>Te pregunta solo lo imprescindible:</strong> los datos de tu empresa que hacen falta para esa oferta. Nunca inventa: lo que no sabe queda marcado como «Información requerida».</li>
<li><strong>Prepara la oferta:</strong> decide con tus datos qué ofrecer en cada criterio, redacta la memoria técnica apartado por apartado y la revisa contra el pliego como lo haría la mesa de contratación.</li>
<li><strong>Te ayuda con el precio:</strong> calcula los puntos que da cada precio y dónde empieza la baja temeraria, y no te recomienda bajar de lo que cuesta el personal que exige el pliego.</li>
<li><strong>Prepara los documentos:</strong> memoria, formularios, anexos y DEUC, en castellano, catalán, euskera o gallego.</li>
<li><strong>Tú decides:</strong> revisas, cambias lo que quieras, firmas y presentas. PROPO no presenta nada en tu nombre.</li>
</ul></section>
<section><h2>Para quién es</h2>
<p>Para pymes y autónomos que quieren trabajar con la administración y no tienen un departamento de licitaciones: empresas de limpieza, mantenimiento, obras, servicios sociales, tecnología, ingeniería, catering, eventos y cualquier otro sector que contrate el sector público.</p></section>'''
    faq = [('¿PROPO presenta la oferta por mí?', 'No. PROPO la prepara y tú la revisas, la firmas con tu certificado digital y la presentas en la plataforma del organismo. Así la oferta es siempre tuya y sabes exactamente qué has presentado.'),
           ('¿Me sirve si nunca me he presentado a una licitación?', 'Sí. Te explica el pliego en lenguaje claro, te dice si cumples los requisitos y qué documentos tienes que tener. Para empezar, lee también la guía de cómo presentarse a una licitación.'),
           ('¿Qué pasa si falta un dato de mi empresa?', 'PROPO te lo pregunta. Si no lo contestas, en la oferta aparece como «Información requerida» para que lo completes: nunca se inventa una cifra, un certificado ni un trabajo anterior.'),
           ('¿Cuándo puedo usarlo?', 'PROPO abre el 15 de enero de 2027. Si te apuntas, te avisamos ese día y entras de los primeros.')]
    return _art(g, ruta, 'Preparar licitaciones públicas, paso a paso y con IA',
                'Preparar licitaciones públicas: qué hacer y cómo hacerlo con IA | PROPO',
                'Cómo preparar una licitación pública paso a paso: encontrarla, leer el pliego, memoria técnica, precio y documentación. Y cómo PROPO lo prepara contigo con IA.',
                'Para pymes y autónomos',
                'Encontrar la licitación, leer el pliego, escribir la memoria técnica, calcular el precio y reunir los documentos. Te contamos qué hay que hacer en cada paso y cómo PROPO lo prepara contigo para que solo tengas que revisar, firmar y presentar.',
                cuerpo, faq, [('Preparar licitaciones', ruta)],
                g.cta('Prepara tu próxima licitación con PROPO', 'Te avisa de las licitaciones que encajan contigo, lee el pliego y prepara la oferta. Tú revisas y presentas.'))


def con_ia(g, D):
    ruta = '/licitaciones-con-ia/'
    cuerpo = '''<section><h2>Qué puede hacer la IA en una licitación</h2>
<p>La inteligencia artificial es muy buena leyendo mucho texto deprisa y escribiendo con orden. En una licitación eso sirve para tres cosas:</p>
<ul class="claves">
<li><strong>Leer los pliegos:</strong> sacar los requisitos, la solvencia, los criterios con sus puntos, los plazos y los documentos que hay que entregar, aunque estén repartidos en varios archivos.</li>
<li><strong>Decidir qué ofrecer:</strong> repasar criterio a criterio qué valora la mesa y qué puede ofrecer tu empresa para sacar más puntos.</li>
<li><strong>Redactar:</strong> escribir la memoria técnica respondiendo a cada criterio, con el orden y la extensión que pide el pliego.</li>
</ul></section>
<section><h2>Y lo que no debe hacer</h2>
<p>Una IA usada sin cuidado inventa: experiencia que no tienes, certificados, plazos o cifras que suenan bien. En una oferta pública eso es peligroso, porque lo que escribes te obliga si ganas y la mesa puede pedirte que lo demuestres. Por eso PROPO funciona con estas reglas:</p>
<ul class="claves">
<li><strong>No inventa datos.</strong> Lo que necesita saber de tu empresa te lo pregunta. Si no lo sabes, queda como «Información requerida» para que lo completes.</li>
<li><strong>Cita el pliego.</strong> Cada requisito que encuentra va con su cita literal y su página, y el sistema comprueba que la cita existe.</li>
<li><strong>Las cuentas las hace el programa.</strong> Horas, turnos, personal, precio y puntos se calculan con reglas fijas, no se dejan a la IA.</li>
<li><strong>Se revisa contra el pliego.</strong> Antes de enseñártela, la oferta pasa por un tribunal simulado que la puntúa con los criterios del pliego y por una comprobación que busca contradicciones con él.</li>
<li><strong>Decides tú.</strong> Nada se presenta sin que lo revises y lo firmes.</li>
</ul></section>
<section><h2>Cómo funciona PROPO</h2>
<ol class="pasos">
<li>Te avisa de las licitaciones que encajan con tu empresa, de todas las plataformas.</li>
<li>Subes los pliegos (o PROPO los descarga) y te resume qué piden, si cumples y cómo se puntúa.</li>
<li>Contestas unas pocas preguntas sobre tu empresa y ese contrato.</li>
<li>PROPO prepara el plan de la oferta, redacta la memoria técnica y la revisa.</li>
<li>Calcula el precio con la fórmula del pliego y el límite de la baja temeraria.</li>
<li>Te entrega la memoria, los formularios, los anexos y el DEUC para revisar, firmar y presentar.</li>
</ol></section>
<section><h2>¿Es legal usar IA para preparar una oferta?</h2>
<p>Sí. La ley no dice quién o qué tiene que redactar la oferta: dice que la oferta es responsabilidad de la empresa que la firma. Lo importante es que todo lo que digas sea cierto y puedas cumplirlo. Por eso conviene una herramienta que no invente y una persona de tu empresa que lo revise todo antes de firmar. Si el pliego pide que la oferta técnica sea anónima, PROPO no pone el nombre de tu empresa en ella.</p></section>'''
    faq = [('¿La IA puede presentarse a la licitación por mí?', 'No. La oferta se presenta con la firma electrónica de la empresa en la plataforma del organismo. PROPO la prepara; la firma y la presentación son tuyas.'),
           ('¿La mesa de contratación sabrá que la ha escrito una IA?', 'La mesa valora lo que ofreces y cómo respondes a cada criterio. Una memoria genérica puntúa poco la haga quien la haga; una concreta, con datos reales de tu empresa y del contrato, puntúa más. Por eso PROPO pregunta esos datos en vez de rellenar con frases hechas.'),
           ('¿Desde cuándo se puede usar?', 'PROPO abre el 15 de enero de 2027. Apúntate y te avisamos.')]
    return _art(g, ruta, 'Licitaciones con IA: lo que puede hacer y lo que no',
                'Licitaciones con IA: analiza pliegos y prepara la oferta | PROPO',
                'Cómo usar la inteligencia artificial en licitaciones públicas: leer pliegos, decidir qué ofrecer y redactar la memoria técnica sin inventar datos. Para pymes y autónomos.',
                'Inteligencia artificial para licitar',
                'La IA puede leer un pliego de cien páginas, decirte qué piden y redactar la memoria técnica. También puede inventarse lo que no sabe. Te contamos cómo usarla bien en una licitación pública y cómo lo hace PROPO.',
                cuerpo, faq, [('Licitaciones con IA', ruta)],
                g.cta('Prueba PROPO desde el primer día', 'Lee el pliego, te dice si cumples y prepara la oferta sin inventar nada. Tú revisas y presentas.'))


def memoria(g, D):
    ruta = '/memoria-tecnica-licitacion/'
    cuerpo = '''<section><h2>Qué es la memoria técnica</h2>
<p>Es el documento en el que explicas cómo vas a hacer el trabajo: organización, medios, personal, calendario, control de calidad, mejoras… Va en el sobre de los criterios que dependen de un juicio de valor y la puntúa un técnico (o un comité) leyéndola. En muchos contratos de servicios es la mitad de la nota, o más.</p>
<p>Su nombre cambia según el pliego: memoria técnica, proyecto técnico, oferta técnica, plan de trabajo o propuesta técnica. Lo que importa es lo mismo: <strong>responder a cada criterio que se puntúa</strong>.</p></section>
<section><h2>Cómo hacer una memoria técnica que puntúe</h2>
<ol class="pasos">
<li><strong>Empieza por los criterios, no por la empresa.</strong> Busca en el pliego administrativo la tabla de criterios sujetos a juicio de valor y sus puntos. Cada criterio será un apartado, en el mismo orden y con el mismo nombre.</li>
<li><strong>Lee qué valora la mesa.</strong> Debajo de cada criterio, el pliego suele decir qué se tendrá en cuenta. Esas son tus preguntas: contesta a todas.</li>
<li><strong>Sé concreto.</strong> «Contamos con personal cualificado» no puntúa. «Dos oficiales con cinco años de experiencia en mantenimiento de climatización, con cobertura de 8 a 20 h y respuesta en 2 horas» sí.</li>
<li><strong>Usa el pliego técnico.</strong> Demuestra que lo has leído: nombra los edificios, los horarios, las tareas y las frecuencias que pide, y explica cómo los cubres.</li>
<li><strong>No prometas lo que no puedes cumplir.</strong> Lo que escribes forma parte del contrato si ganas.</li>
<li><strong>No pongas el precio.</strong> Meter el precio o algo que lo deje adivinar en el sobre técnico es motivo de exclusión.</li>
<li><strong>Respeta el formato.</strong> Límite de páginas, tipo y tamaño de letra, interlineado, anonimato si lo piden. Lo que pasa del límite, normalmente no se lee.</li>
</ol></section>
<section><h2>Los fallos que más puntos cuestan</h2>
<ul class="claves">
<li>Textos genéricos copiados de otras ofertas, que no hablan de este contrato.</li>
<li>Apartados que no siguen el orden de los criterios, y la mesa no encuentra lo que busca.</li>
<li>Repetir lo que exige el pliego como si fuera una mejora: lo obligatorio no suma.</li>
<li>Cifras que no cuadran entre apartados: el personal de un apartado no llega para los turnos de otro.</li>
<li>Mejoras sin concretar ni valorar: «se estudiarán mejoras» no vale nada.</li>
</ul></section>
<section><h2>Cómo prepara PROPO la memoria técnica</h2>
<ul class="claves">
<li>Lee los criterios del pliego y qué valora la mesa en cada uno, y busca qué distinguiría a la mejor oferta.</li>
<li>Te pregunta solo los datos de tu empresa que faltan para esos puntos y te propone mejoras con su coste para que elijas cuáles ofreces.</li>
<li>Hace un plan con todas las cifras (personal, horas, turnos, calendario) y comprueba que cuadran.</li>
<li>Redacta un apartado por criterio, con el orden, los nombres y el límite de páginas del pliego.</li>
<li>Un tribunal simulado la puntúa criterio a criterio con el pliego delante, y se corrige lo que flojea. Otra comprobación busca contradicciones con el pliego.</li>
<li>Te la entrega en Word y PDF, con la página de aceptación de los pliegos y los anexos, en castellano, catalán, euskera o gallego.</li>
</ul>
<p>Lo que no sabe de tu empresa no lo inventa: queda como «Información requerida».</p></section>'''
    faq = [('¿Cuántas páginas tiene que tener una memoria técnica?', 'Las que diga el pliego: muchos ponen un límite y lo que pasa de él no se valora. Si no hay límite, lo justo para responder bien a cada criterio. Más páginas no dan más puntos.'),
           ('¿Puedo usar la memoria de otra licitación?', 'Como base, sí, pero cada pliego valora cosas distintas. Una memoria reciclada que no habla del contrato concreto suele puntuar poco.'),
           ('¿En qué sobre va la memoria técnica?', 'En el de los criterios que dependen de un juicio de valor, separado del sobre del precio. Mira el pliego: algunos piden un sobre más para criterios de fórmula que no son el precio.'),
           ('¿Qué pasa si la memoria tiene el precio?', 'Si el precio o algo que permita deducirlo aparece en el sobre técnico, la oferta puede quedar excluida, porque rompe el secreto de las ofertas hasta que se abre el sobre económico.')]
    return _art(g, ruta, 'Memoria técnica para licitaciones: cómo hacerla para que puntúe',
                'Memoria técnica para licitaciones: cómo hacerla (y prepararla con IA) | PROPO',
                'Qué es la memoria técnica de una licitación, cómo estructurarla para sacar más puntos, los errores más comunes y cómo prepararla con IA sin inventar datos.',
                'Guía y herramienta',
                'La memoria técnica es lo que más puntos mueve en muchas licitaciones después del precio. Cómo estructurarla, qué valora la mesa, los fallos que más puntos cuestan y cómo la prepara PROPO con los datos reales de tu empresa.',
                cuerpo, faq, [('Memoria técnica', ruta)],
                g.cta('Tu próxima memoria técnica, preparada con PROPO', 'Lee los criterios, te pregunta lo imprescindible y redacta cada apartado. Tú la revisas y la firmas.'),
                [_articulo_ld(g, ruta, 'Memoria técnica para licitaciones: cómo hacerla para que puntúe', 'Cómo estructurar la memoria técnica de una licitación pública para sacar más puntos.')])


def buscador(g, D):
    ruta = '/buscador-licitaciones/'
    hoy = D.hoy
    na = len(D.abiertas)
    st = D.stats(('todo',), D.adj)
    secs = ''.join(f'<a class="tile" href="/licitaciones/{s[1]}/"><b>{g.e(s[2])}</b><span>{g.plural(len(D.ab_s.get(s[0], [])), "abierta", "abiertas")}</span></a>' for s in g.SECTORES)
    provs = sorted(g.PROVINCIAS, key=lambda p: -len(D.ab_p.get(p[0], [])))[:24]
    provs_html = g.enlaces('Por provincia', [(f'{p[0]} ({len(D.ab_p.get(p[0], []))})', f'/licitaciones/provincia/{g.slug(p[0])}/') for p in provs]
                           + [('Todas las provincias', '/licitaciones/#provincias')])
    cuerpo = f'''{g.cifras_html([(g.num(na), 'licitaciones abiertas hoy'), (g.num(st['n']), 'contratos adjudicados en 12 meses'), (g.eur(st['total']), 'adjudicados en 12 meses')])}
<section><h2>Dónde se publican las licitaciones</h2>
<p>No hay un solo sitio. La mayoría de los organismos del Estado, muchos ayuntamientos y diputaciones publican en la <strong>Plataforma de Contratación del Sector Público</strong>. Pero varias comunidades tienen su propia plataforma (Cataluña, Madrid, Andalucía, Galicia, Euskadi, Navarra, La Rioja…) y sus organismos publican allí. Los contratos más grandes aparecen además en <strong>TED</strong>, el Diario Oficial de la UE. Para no perderte ninguna hay que mirarlas todas, cada día.</p>
<p>Este buscador las junta: licitaciones de la Plataforma del Estado, las plataformas autonómicas y TED, sin repetidas, actualizadas varias veces al día. Elige tu sector o tu provincia.</p></section>
<section id="sectores"><h2>Busca por sector</h2><div class="tiles">{secs}</div></section>
{provs_html}
<section><h2>Las que cierran antes</h2>{g.lista_licitaciones(D.abiertas, hoy, 15, mas_texto="Búscalas por sector o provincia.")}</section>
<section><h2>Alertas: que te lleguen las que encajan contigo</h2>
<p>Buscar cada día cansa. En PROPO dices a qué se dedica tu empresa, dónde trabajas y qué tamaño de contrato te interesa, y cada día te llega un correo con las licitaciones nuevas que encajan. Desde el aviso abres la licitación, ves el pliego resumido y, si te interesa, empiezas a preparar la oferta.</p>
<p>Para cada licitación ves también el mercado: cuántas empresas suelen presentarse a contratos parecidos, qué baja se hace y quién los gana, con las adjudicaciones de los últimos 12 meses.</p></section>'''
    faq = [('¿El buscador es gratis?', 'Sí. Las páginas de licitaciones por sector, provincia, municipio y organismo son públicas y gratuitas. Las alertas a tu medida y la preparación de la oferta son de PROPO, que abre el 15 de enero de 2027.'),
           ('¿De dónde salen los datos?', 'De los datos abiertos de la Plataforma de Contratación del Sector Público, las plataformas autonómicas y TED. Son orientativos: antes de presentarte, consulta siempre el anuncio oficial, que enlazamos en cada licitación.'),
           ('¿Cada cuánto se actualiza?', 'Varias veces al día, de forma automática.'),
           ('¿Puedo ver licitaciones ya adjudicadas?', 'Sí: en cada sector, provincia y organismo verás las adjudicaciones recientes, con el importe, el número de ofertas y la empresa que ganó.')]
    return _art(g, ruta, 'Buscador de licitaciones públicas',
                f'Buscador de licitaciones públicas: {g.num(na)} abiertas en todas las plataformas | PROPO',
                f'Busca licitaciones públicas de la Plataforma de Contratación del Estado, las plataformas autonómicas y TED en un solo sitio: {g.num(na)} abiertas hoy, por sector y provincia, y alertas por correo.',
                f'Datos actualizados el {g.fecha(hoy.isoformat())}',
                'Las licitaciones de la Plataforma de Contratación del Sector Público, las plataformas autonómicas y TED, juntas y sin repetidas. Busca por sector o provincia, o deja que PROPO te avise de las que encajan con tu empresa.',
                cuerpo, faq, [('Licitaciones', '/licitaciones/'), ('Buscador de licitaciones', ruta)],
                g.cta('Que las licitaciones te encuentren a ti', 'PROPO revisa cada día todas las plataformas y te avisa de las que encajan con tu empresa.'))


def pymes(g, D):
    ruta = '/licitaciones-para-pymes/'
    st, sa, por_sector = _cifras(g, D)
    menos = por_sector[:3]
    cif = [(g.num(st['n']), 'contratos adjudicados en concurso abierto, 12 meses')]
    if st['n_ofertas']:
        cif += [(g.dec(st['ofertas']), 'ofertas por contrato, de media'), (g.pct(st['una_oferta']), 'de los contratos, con una sola oferta')]
    menos_txt = ''
    if menos:
        menos_txt = ('<p>Los sectores con menos competencia son ' + ', '.join(f'<a href="/licitaciones/{s[1]}/">{g.e(s[2].lower())}</a> ({g.dec(x["ofertas"])} ofertas de media)' for s, x in menos)
                     + '. Allí, presentarse bien ya es estar entre los pocos que compiten.</p>')
    cuerpo = f'''{g.cifras_html(cif)}
<section><h2>Hay menos competencia de lo que parece</h2>
<p>En los últimos 12 meses, en los concursos abiertos y restringidos que publican el número de ofertas, se presentaron de media <strong>{g.dec(st['ofertas'])} empresas</strong>, y en el <strong>{g.pct(st['una_oferta'])}</strong> solo hubo una. Muchas pymes no se presentan porque creen que no tienen opciones o porque preparar la oferta da demasiado trabajo, no porque no puedan hacer el contrato.</p>
{menos_txt}
<p class="nota">Cálculo de PROPO con {g.num(st['n_ofertas'])} adjudicaciones de los últimos 12 meses por procedimiento abierto, abierto simplificado o restringido que publican el número de ofertas (Plataforma de Contratación del Sector Público, plataformas autonómicas y TED). No incluye contratos menores ni negociados sin publicidad.</p></section>
<section><h2>Competencia por sector</h2>
<p>Cuántas empresas se presentan de media, cuántos contratos tienen una sola oferta y cuánto se baja sobre el presupuesto, por sector. Ordenado de menos a más competencia.</p>
{_tabla_sectores(g, por_sector)}</section>
<section><h2>Por dónde empezar</h2>
<ol class="pasos">
<li><strong>Empieza por lo pequeño y cercano.</strong> Ayuntamientos, comarcas y diputaciones de tu zona sacan contratos de importes asequibles, a menudo por procedimiento abierto simplificado, con menos papeles.</li>
<li><strong>Mira qué te van a pedir.</strong> Revisa la <a href="/guias/requisitos-licitacion/">solvencia</a>: facturación y trabajos parecidos. Si tu empresa tiene menos de cinco años, en muchos contratos no te pueden exigir experiencia previa.</li>
<li><strong>Prepara lo que sirve para todas.</strong> Certificado digital de la empresa, alta en la plataforma, certificados de Hacienda y Seguridad Social a mano y, cuando puedas, inscripción en el ROLECE.</li>
<li><strong>Elige bien.</strong> Mejor tres ofertas buenas al mes que diez hechas deprisa. Mira cuántos se suelen presentar y cuánto pesa el precio.</li>
<li><strong>Aprende de cada adjudicación.</strong> Los informes de valoración dicen por qué ganaste o perdiste puntos. Pídelos si no se publican.</li>
</ol></section>
<section><h2>Cómo ayuda PROPO a una pyme</h2>
<p>PROPO está pensado para empresas sin departamento de licitaciones. Te avisa de las licitaciones que encajan contigo, te explica el pliego en lenguaje claro, te dice si cumples, prepara la memoria técnica y los documentos con los datos de tu empresa y te ayuda con el precio. Tú revisas, firmas y presentas.</p></section>'''
    faq = [('¿Puede una pyme o un autónomo presentarse a licitaciones públicas?', 'Sí. Cualquier empresa o autónomo con capacidad para hacer el contrato y la solvencia que pida el pliego puede presentarse. La ley anima a dividir los contratos en lotes para facilitar que compitan las pymes.'),
           ('¿Necesito clasificación empresarial?', 'Solo es obligatoria en contratos de obras de 500.000 € o más (sin IVA). En servicios no es obligatoria, aunque puede servir para acreditar la solvencia.'),
           ('¿Puedo presentarme con otra empresa?', 'Sí, en unión temporal de empresas (UTE). Cada una aporta su parte de solvencia y solo hay que constituir la UTE formalmente si ganáis.'),
           ('¿Cuánto se tarda en cobrar?', 'La ley fija que la administración pague en 30 días desde que aprueba la factura. Algunos organismos tardan más; los datos de morosidad de cada administración son públicos.')]
    return _art(g, ruta, 'Licitaciones públicas para pymes y autónomos',
                'Licitaciones públicas para pymes y autónomos: por dónde empezar | PROPO',
                f'Cómo pueden ganar contratos públicos las pymes y autónomos: competencia real por sector ({g.dec(st["ofertas"])} ofertas por contrato de media), requisitos y por dónde empezar.',
                'Datos de los últimos 12 meses',
                'Los contratos públicos no son solo para grandes empresas. Con datos reales de competencia por sector, te contamos por qué merece la pena, qué te van a pedir y por dónde empezar.',
                cuerpo, faq, [('Licitaciones para pymes', ruta)],
                g.cta('Tu primera licitación, con PROPO', 'Te avisa de las que encajan con tu empresa, te explica el pliego y prepara la oferta contigo.'),
                [_articulo_ld(g, ruta, 'Licitaciones públicas para pymes y autónomos', 'Competencia real por sector y cómo empezar a licitar.')])


# ---------------------------------------------------------------- guías
def como_presentarse(g, D):
    ruta = GUIAS[0][0]
    cuerpo = '''<section><h2>Antes de la primera licitación</h2>
<ul class="claves">
<li><strong>Certificado digital de la empresa</strong> (de representante de persona jurídica, o el tuyo si eres autónomo). Sin él no puedes firmar ni presentar.</li>
<li><strong>Alta en la plataforma</strong> donde publica el organismo: la Plataforma de Contratación del Sector Público o la de tu comunidad. Para presentar ofertas por la Plataforma del Estado se usa su herramienta de preparación y presentación de ofertas.</li>
<li><strong>Estar al corriente</strong> con Hacienda y la Seguridad Social, y tener a mano sus certificados.</li>
<li><strong>ROLECE</strong> (recomendable): si inscribes tu empresa en el Registro Oficial de Licitadores, no tendrás que aportar en cada licitación las escrituras, los poderes y otros datos que ya consten en él.</li>
</ul></section>
<section><h2>Paso a paso</h2>
<ol class="pasos">
<li><strong>Encuentra la licitación.</strong> Por sector y zona en el <a href="/buscador-licitaciones/">buscador de licitaciones</a> o con alertas. Apunta la fecha límite: no se admite nada fuera de plazo.</li>
<li><strong>Descarga y lee los pliegos.</strong> El de cláusulas administrativas particulares (quién puede presentarse, qué documentos, cómo se puntúa) y el de prescripciones técnicas (qué hay que hacer). Mira también los anexos: suelen traer los modelos de oferta y de declaraciones.</li>
<li><strong>Comprueba si cumples.</strong> Solvencia económica y técnica o clasificación, habilitaciones que pida el sector, visita obligatoria, garantía provisional. Lo tienes en la guía de <a href="/guias/requisitos-licitacion/">requisitos para licitar</a>.</li>
<li><strong>Resuelve dudas a tiempo.</strong> Las preguntas al órgano de contratación tienen un plazo antes del fin de presentación. Las respuestas se publican y valen para todos.</li>
<li><strong>Prepara el sobre administrativo.</strong> Normalmente el DEUC o una declaración responsable que dice que cumples los requisitos, más lo que pida el pliego (por ejemplo, el compromiso de UTE).</li>
<li><strong>Prepara la oferta técnica.</strong> La <a href="/memoria-tecnica-licitacion/">memoria técnica</a> responde a los criterios que dependen de un juicio de valor. Sin el precio.</li>
<li><strong>Prepara la oferta económica.</strong> Con el modelo del pliego, sin IVA y con IVA si lo pide. Calcula los puntos y el límite de la <a href="/herramientas/calculadora-baja-temeraria/">baja temeraria</a>.</li>
<li><strong>Firma y presenta.</strong> Cada documento firmado electrónicamente, en el sobre que toca, en la plataforma. Hazlo con un día de margen: las plataformas fallan y los archivos pesados tardan.</li>
<li><strong>Apertura y valoración.</strong> Primero se abre la documentación administrativa; si falta algo subsanable, te dan un plazo corto. Luego se abre y valora la oferta técnica y, al final, la económica.</li>
<li><strong>Si quedas primero.</strong> Te piden que acredites lo declarado (solvencia, certificados, escrituras) y que constituyas la garantía definitiva, normalmente el 5 % del precio sin IVA, en un plazo de diez días hábiles. Después se adjudica y se firma el contrato.</li>
</ol></section>
<section><h2>Los errores que más ofertas dejan fuera</h2>
<ul class="claves">
<li>Presentar fuera de plazo o con la plataforma fallando a última hora.</li>
<li>Poner el precio, o algo que permita deducirlo, en el sobre técnico.</li>
<li>Documentos sin firmar o firmados por quien no tiene poder.</li>
<li>No ir a la visita obligatoria o no pedir su certificado.</li>
<li>Una oferta por encima del presupuesto de licitación.</li>
<li>Pasarse del límite de páginas o no seguir el formato que pide el pliego.</li>
<li>No contestar a tiempo cuando te piden subsanar o acreditar la documentación.</li>
</ul>
<p>Para no olvidarte de nada, usa la <a href="/herramientas/checklist-documentacion-licitacion/">lista de documentación para licitar</a>.</p></section>'''
    faq = [('¿Cuánto tiempo hay para presentar una oferta?', 'Depende del procedimiento y del tipo de contrato: desde unos diez días en los más sencillos hasta más de un mes en los grandes. La fecha y la hora exactas están en el anuncio; fuera de plazo no se admite nada.'),
           ('¿Qué es el DEUC?', 'El Documento Europeo Único de Contratación: una declaración en un formato común de la UE en la que dices que cumples los requisitos. Normalmente solo la empresa que va a ganar tiene que aportar después los documentos que lo demuestran.'),
           ('¿Puedo presentar varias ofertas a la misma licitación?', 'No: una por empresa (o por lote, si hay lotes), salvo que el pliego admita variantes. Si te presentas en UTE, tampoco puedes presentarte a la vez por tu cuenta.'),
           ('¿Qué pasa si me equivoco en un documento?', 'Los defectos de la documentación administrativa se pueden subsanar en un plazo corto. Los errores en la oferta técnica o económica normalmente no: lo presentado es lo que se valora.')]
    return _art(g, ruta, 'Cómo presentarse a una licitación pública, paso a paso',
                'Cómo presentarse a una licitación pública paso a paso | PROPO',
                'Guía para presentarse a una licitación pública en España: qué necesitas antes, los diez pasos desde el anuncio hasta el contrato y los errores que dejan ofertas fuera.',
                'Guía',
                'Todo lo que hay que hacer para presentarse a un concurso público en España, desde que ves el anuncio hasta que firmas el contrato, y los errores que más ofertas dejan fuera.',
                cuerpo, faq, [('Guías', '/guias/'), ('Cómo presentarse a una licitación', ruta)],
                g.cta('Que PROPO te guíe en cada paso', 'Te dice qué piden, si cumples y prepara la oferta y los documentos. Tú revisas, firmas y presentas.'),
                [_articulo_ld(g, ruta, 'Cómo presentarse a una licitación pública, paso a paso', 'Guía para presentarse a una licitación pública en España.')])


def requisitos(g, D):
    ruta = GUIAS[1][0]
    cuerpo = '''<section><h2>Los requisitos básicos</h2>
<ul class="claves">
<li><strong>Capacidad de obrar:</strong> ser una empresa constituida o un autónomo, con una actividad relacionada con el objeto del contrato.</li>
<li><strong>No estar en prohibición de contratar:</strong> condenas por determinados delitos, sanciones graves, falsedad en otras licitaciones… Se declara en el DEUC o en la declaración responsable.</li>
<li><strong>Estar al corriente</strong> con Hacienda y la Seguridad Social.</li>
<li><strong>Solvencia económica y técnica</strong> o, cuando se exige o se admite, <strong>clasificación</strong>.</li>
<li><strong>Habilitaciones del sector</strong> si el contrato las necesita: por ejemplo, autorización de empresa de seguridad o inscripción como gestor de residuos.</li>
</ul></section>
<section><h2>Solvencia económica</h2>
<p>Demuestra que tu empresa puede afrontar el contrato. Lo más habitual es pedir un <strong>volumen anual de negocios</strong> mínimo en alguno de los últimos tres ejercicios. Como referencia, la ley fija que no puede pasar de una vez y media el valor anual medio del contrato, salvo casos justificados. También puede pedirse un seguro de responsabilidad civil o un patrimonio neto mínimo. Se acredita con las cuentas depositadas en el Registro Mercantil o el libro de inventarios y cuentas anuales.</p></section>
<section><h2>Solvencia técnica o profesional</h2>
<p>Demuestra que sabes hacer el trabajo. Lo más habitual es una <strong>relación de trabajos parecidos</strong> de los últimos tres años (cinco en obras), con importes, fechas y clientes, y certificados de buena ejecución. También pueden pedir títulos del personal, medios materiales o certificados de calidad y medioambientales.</p>
<p><strong>Si tu empresa tiene menos de cinco años</strong>, en los contratos de servicios y suministros que no son de regulación armonizada no se te puede exigir haber hecho trabajos anteriores: debes acreditar la solvencia técnica de otras formas que el pliego indique.</p>
<p>Si te falta solvencia, puedes <strong>apoyarte en la de otra empresa</strong> (que se compromete a poner sus medios a tu disposición) o presentarte en <strong>UTE</strong>.</p></section>
<section><h2>Clasificación empresarial</h2>
<p>Es una acreditación de solvencia que da el Ministerio de Hacienda por grupos y categorías. Es <strong>obligatoria en contratos de obras de 500.000 € o más</strong> (sin IVA). En servicios no se exige, pero si la tienes en el grupo correspondiente te sirve para acreditar la solvencia. Comprueba si te la pedirían con la herramienta <a href="/herramientas/contrato-menor-clasificacion/">contrato menor y clasificación</a>.</p></section>
<section><h2>Garantías</h2>
<p>La <strong>provisional</strong> es poco habitual: solo si el pliego la pide, y como mucho el 3 % del presupuesto. La <strong>definitiva</strong> la deposita quien gana, normalmente el 5 % del precio de adjudicación sin IVA, en aval, seguro de caución o efectivo. Calcúlalas con la <a href="/herramientas/calculadora-garantias/">calculadora de garantías</a>.</p></section>
<section><h2>Cuándo hay que demostrarlo todo</h2>
<p>Al presentarte, casi siempre basta con una declaración (DEUC o declaración responsable). Los documentos se piden solo a la empresa que queda primera, con un plazo corto. Tenlos preparados antes: perder un contrato ganado por no llegar a tiempo con un certificado es más común de lo que parece.</p></section>'''
    faq = [('¿Qué requisitos necesito para presentarme a una licitación?', 'Capacidad para contratar, no estar en prohibición de contratar, estar al corriente con Hacienda y la Seguridad Social y la solvencia económica y técnica (o la clasificación) que pida el pliego. Algunos sectores necesitan además habilitaciones propias.'),
           ('¿Puedo licitar sin experiencia?', 'Depende del contrato. Si tu empresa tiene menos de cinco años, en los contratos de servicios y suministros no armonizados no te pueden exigir trabajos anteriores. En otros casos, puedes apoyarte en la solvencia de otra empresa o ir en UTE.'),
           ('¿Qué es el ROLECE y para qué sirve?', 'El Registro Oficial de Licitadores y Empresas Clasificadas del Sector Público. Si estás inscrito, no tienes que aportar en cada licitación los datos que ya constan en él, como la personalidad, la representación o la clasificación.'),
           ('¿Dónde veo la solvencia que piden?', 'En el pliego de cláusulas administrativas particulares, normalmente en un apartado o anexo de «solvencia» o en el cuadro de características. PROPO la extrae y te dice si la cumples.')]
    return _art(g, ruta, 'Requisitos para presentarse a una licitación pública',
                'Requisitos para presentarse a una licitación: solvencia y clasificación | PROPO',
                'Qué requisitos piden para presentarse a una licitación pública: solvencia económica y técnica, clasificación empresarial, garantías y qué pasa si tu empresa es nueva.',
                'Guía',
                'Qué tiene que cumplir tu empresa para presentarse a una licitación pública: solvencia económica y técnica, clasificación, garantías y qué opciones tienes si eres una empresa nueva.',
                cuerpo, faq, [('Guías', '/guias/'), ('Requisitos para licitar', ruta)],
                g.cta('Sabe en un minuto si cumples', 'PROPO lee el pliego, saca la solvencia y los requisitos con su página y te dice si los cumples.'),
                [_articulo_ld(g, ruta, 'Requisitos para presentarse a una licitación pública', 'Solvencia, clasificación y garantías en las licitaciones públicas.')])


def criterios(g, D):
    ruta = GUIAS[2][0]
    st, sa, _ = _cifras(g, D)
    peso = ''
    if sa['n_peso'] >= 100:
        peso = (f'<p>En las {g.num(sa["n_peso"])} licitaciones abiertas hoy que publican sus criterios, <strong>el precio pesa de media un {g.pct(sa["peso"])}</strong> de la nota. '
                f'El resto se lo reparten la memoria técnica y otros criterios de fórmula.</p>')
    baja = f' En los concursos abiertos de los últimos 12 meses, la baja media sobre el presupuesto fue del <strong>{g.pct(st["baja"])}</strong>.' if st['n_bajas'] >= 100 else ''
    cuerpo = f'''<section><h2>Los dos tipos de criterios</h2>
<p>Desde la Ley 9/2017, los contratos se adjudican a la oferta con mejor <strong>relación calidad-precio</strong>, que puede medirse con varios criterios. El pliego administrativo los lista con sus puntos y los divide en dos grupos:</p>
<ul class="claves">
<li><strong>Evaluables mediante fórmulas</strong> (automáticos): el precio y otros datos que se puntúan con una cuenta, como el plazo de entrega, los años de garantía o las horas de formación. Gana puntos quien ofrece más (o menos), sin opinión de nadie.</li>
<li><strong>Dependientes de un juicio de valor</strong>: la memoria técnica, el plan de trabajo, la metodología. Los puntúa un técnico leyendo la oferta. Si pesan más que los de fórmula, debe valorarlos un comité de expertos o un organismo técnico especializado.</li>
</ul>
<p>Los de juicio de valor se presentan y se abren antes, en un sobre separado, para que quien los puntúa no conozca todavía el precio.</p>
{peso}</section>
<section><h2>El precio y su fórmula</h2>
<p>Cada pliego elige su fórmula. Las más comunes dan todos los puntos a la oferta más barata y al resto en proporción a su baja o a su precio. No es lo mismo: con algunas fórmulas, bajar un poco más da muchos puntos; con otras, casi ninguno.{baja} Calcula los puntos con varias ofertas en la <a href="/herramientas/calculadora-puntos-oferta-economica/">calculadora de puntos de la oferta económica</a>.</p>
<p>Y ojo con bajar demasiado: si tu oferta queda por debajo del umbral de <a href="/herramientas/calculadora-baja-temeraria/">baja temeraria</a>, tendrás que justificarla y puede quedar excluida.</p></section>
<section><h2>Cómo leer los criterios de juicio de valor</h2>
<ol class="pasos">
<li>Apunta cada criterio y sus puntos. Si hay subcriterios, también.</li>
<li>Lee qué dice el pliego que se valorará en cada uno: esas son las preguntas que tu memoria tiene que contestar.</li>
<li>Busca si hay un umbral mínimo: en algunos pliegos, si no llegas a cierta puntuación técnica, quedas fuera y no se abre tu precio.</li>
<li>Mira si hay límite de páginas por apartado y repártelas según los puntos.</li>
<li>Si están publicados, lee los informes de valoración de contratos anteriores del mismo organismo: dicen qué premia y qué castiga esa mesa.</li>
</ol></section>
<section><h2>Mejoras</h2>
<p>Las mejoras son prestaciones de más que ofreces sin coste para el organismo. Solo puntúan si el pliego las prevé, y deben estar bien definidas. Prometer una mejora te obliga a cumplirla, así que cuenta su coste antes de ofrecerla.</p></section>'''
    faq = [('¿Qué son los criterios de adjudicación?', 'Las reglas con las que se puntúan las ofertas de una licitación. Están en el pliego de cláusulas administrativas particulares, con sus puntos, y se dividen en criterios de fórmula (como el precio) y criterios que dependen de un juicio de valor (como la memoria técnica).'),
           ('¿Gana siempre la oferta más barata?', 'No. Gana la que suma más puntos entre todos los criterios. Cuanto más pesan los criterios técnicos, más se puede ganar con una buena memoria aunque no seas el más barato.'),
           ('¿Qué es una oferta anormalmente baja?', 'Una oferta tan barata que hace dudar de que el contrato pueda cumplirse (la antigua baja temeraria). El pliego fija cuándo lo es; si no lo hace, se aplican los criterios del artículo 85 del reglamento. Te pedirán que la justifiques.'),
           ('¿Dónde están los criterios en el pliego?', 'En el pliego administrativo, normalmente en una cláusula o anexo de «criterios de adjudicación» o en el cuadro de características. PROPO los extrae con sus puntos y los contrasta con los publicados en el anuncio.')]
    return _art(g, ruta, 'Criterios de adjudicación: cómo se puntúa una oferta',
                'Criterios de adjudicación en licitaciones: precio, fórmulas y juicio de valor | PROPO',
                'Cómo se puntúan las ofertas en una licitación pública: criterios de fórmula y de juicio de valor, cuánto pesa el precio (datos reales), fórmulas, baja temeraria y mejoras.',
                'Guía',
                'Cómo se reparte la nota de una licitación: el precio y sus fórmulas, la memoria técnica y las mejoras. Con datos reales de cuánto pesa el precio en las licitaciones abiertas hoy.',
                cuerpo, faq, [('Guías', '/guias/'), ('Criterios de adjudicación', ruta)],
                g.cta('Sabe dónde están los puntos', 'PROPO extrae los criterios del pliego con sus puntos y prepara la oferta para sacar el máximo en cada uno.'),
                [_articulo_ld(g, ruta, 'Criterios de adjudicación: cómo se puntúa una oferta', 'Criterios de fórmula y de juicio de valor en las licitaciones públicas.')])


def indice(g, D):
    ruta = '/guias/'
    tiles = ''.join(f'<a href="{r}"><b>{g.e(n)}</b><span>{g.e(d)}</span></a>' for r, n, d in GUIAS + PRODUCTO)
    cuerpo = f'''<article>
<header class="hero">
  <p class="kicker">Gratis</p>
  <h1>Guías para licitar</h1>
  <p class="lead">Todo lo que necesitas saber para presentarte a licitaciones públicas en España: cómo hacerlo paso a paso, qué requisitos piden, cómo se puntúa una oferta y cómo preparar la memoria técnica.</p>
</header>
<section><div class="herr">{tiles}</div></section>
{g.cta('PROPO lo prepara contigo', 'Te avisa de las licitaciones que encajan con tu empresa, lee el pliego y prepara la oferta. Tú revisas y presentas.')}
{g.enlaces('Herramientas gratis', [('Calculadora de baja temeraria', '/herramientas/calculadora-baja-temeraria/'), ('Puntos de la oferta económica', '/herramientas/calculadora-puntos-oferta-economica/'), ('Garantías', '/herramientas/calculadora-garantias/'), ('Contrato menor y clasificación', '/herramientas/contrato-menor-clasificacion/'), ('Lista de documentación', '/herramientas/checklist-documentacion-licitacion/')])}
</article>'''
    item_list = {'@type': 'ItemList', 'itemListElement': [{'@type': 'ListItem', 'position': i + 1, 'url': g.BASE + r, 'name': n} for i, (r, n, _d) in enumerate(GUIAS + PRODUCTO)]}
    return ruta, g.pagina('Guías para licitar: cómo presentarse a licitaciones públicas | PROPO',
                          'Guías gratis para presentarse a licitaciones públicas: paso a paso, requisitos y solvencia, criterios de adjudicación y memoria técnica.',
                          ruta, cuerpo, [('Guías', ruta)], [item_list])


def paginas(g, D):
    return [preparar(g, D), con_ia(g, D), memoria(g, D), buscador(g, D), pymes(g, D),
            indice(g, D), como_presentarse(g, D), requisitos(g, D), criterios(g, D)]
