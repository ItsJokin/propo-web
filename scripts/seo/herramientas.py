"""Herramientas gratuitas para licitar (/herramientas/). Todo se calcula en el navegador: no se envía nada.

Se llama desde generar.py con paginas(g), donde g es el módulo generar (para reutilizar pagina, cta, faq_html...).
Solo se citan reglas que están claras en la norma: RGLCAP art. 85 (bajas anormales por defecto),
LCSP art. 106 (garantía provisional hasta el 3 %), art. 107 (definitiva del 5 %, complementaria hasta otro 5 %),
art. 118 (contrato menor) y art. 77 (clasificación en obras desde 500.000 €).
"""

COMUN_JS = r'''
function num(s){s=String(s||'').replace(/[€\s]/g,'').replace(/eur(os)?/i,'');if(!s)return NaN;
if(s.indexOf(',')>=0)s=s.replace(/\./g,'').replace(',','.');else if(/^\d{1,3}(\.\d{3})+$/.test(s))s=s.replace(/\./g,'');return parseFloat(s);}
var F=new Intl.NumberFormat('es-ES',{style:'currency',currency:'EUR',maximumFractionDigits:2});
function eur(x){return F.format(x);}
function p2(x){return (Math.round(x*100)/100).toLocaleString('es-ES');}
function lista(t){return String(t||'').split(/[\n;]+/).map(function(l){var m=l.match(/-?[\d.,]+\s*€?\s*$/);return m?num(m[0]):NaN;}).filter(function(x){return x>0;});}
function media(a){return a.reduce(function(s,x){return s+x;},0)/a.length;}
function esc(s){return String(s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
'''

HERRAMIENTAS = [
    ('calculadora-baja-temeraria', 'Calculadora de baja temeraria', '¿Tu oferta es anormalmente baja? Con los criterios del artículo 85 del RGLCAP.'),
    ('calculadora-puntos-oferta-economica', 'Calculadora de puntos de la oferta económica', 'Cuántos puntos saca cada oferta con las fórmulas más habituales.'),
    ('calculadora-garantias', 'Calculadora de garantía provisional y definitiva', 'Cuánto tendrás que depositar si te presentas y si ganas.'),
    ('contrato-menor-clasificacion', 'Contrato menor y clasificación', '¿Puede ser contrato menor? ¿Te van a pedir clasificación empresarial?'),
    ('checklist-documentacion-licitacion', 'Lista de documentación para licitar', 'Todo lo que tienes que preparar antes de presentar una oferta, paso a paso.'),
]


def _ld_app(g, nombre, ruta, desc):
    return {'@type': 'WebApplication', 'name': nombre, 'url': g.BASE + ruta, 'description': desc, 'applicationCategory': 'BusinessApplication',
            'operatingSystem': 'Cualquiera (navegador)', 'inLanguage': 'es-ES', 'isAccessibleForFree': True,
            'offers': {'@type': 'Offer', 'price': '0', 'priceCurrency': 'EUR'}, 'publisher': g.ORG}


def _otras(g, actual):
    return g.enlaces('Otras herramientas gratis', [(n, f'/herramientas/{s}/') for s, n, _d in HERRAMIENTAS if s != actual]
                     + [('Cómo presentarse a una licitación', '/guias/como-presentarse-a-una-licitacion/'), ('Criterios de adjudicación', '/guias/criterios-de-adjudicacion/'),
                        ('Preparar licitaciones con IA', '/preparar-licitaciones/'), ('Licitaciones abiertas por sector y provincia', '/licitaciones/')])


def _cta(g):
    return g.cta('PROPO hace estos cálculos por ti',
                 'Sube el pliego y PROPO te dice qué piden, si cumples, cuánto pesa cada criterio y cuánto puedes bajar sin pasarte. '
                 'Después la IA prepara la oferta completa para que solo tengas que revisarla y presentarla.')


def _pagina(g, slug_, nombre, titulo, desc, intro, calc, explicacion, faq, script):
    ruta = f'/herramientas/{slug_}/'
    sec_faq, ld_faq = g.faq_html(faq)
    cuerpo = f'''<article>
<header class="hero">
  <p class="kicker">Herramienta gratis · sin registro</p>
  <h1>{g.e(nombre)}</h1>
  <p class="lead">{intro}</p>
</header>
{calc}
<p class="nota">Los cálculos se hacen en tu navegador: no se envía ni se guarda nada de lo que escribes. Son orientativos; lo que manda es el pliego.</p>
{explicacion}
{_cta(g)}
{sec_faq}
{_otras(g, slug_)}
</article>
<script>(function(){{{COMUN_JS}{script}}})();</script>'''
    migas = [('Licitaciones', '/licitaciones/'), ('Herramientas', '/herramientas/'), (nombre, ruta)]
    return ruta, g.pagina(titulo, desc, ruta, cuerpo, migas, [ld_faq, _ld_app(g, nombre, ruta, desc)])


# ---------------------------------------------------------------- baja temeraria
def baja_temeraria(g):
    calc = '''<section class="calc" aria-label="Calculadora">
<div class="fila">
  <div><label for="pbl">Presupuesto base de licitación, sin IVA</label><input id="pbl" inputmode="decimal" placeholder="100.000"><p class="ayuda">Necesario si hay una sola oferta y para el límite del 25 %.</p></div>
  <div><label for="modo">Cómo leer las «unidades porcentuales»</label><select id="modo"><option value="a">En porcentaje sobre la media (lo más habitual)</option><option value="b">En puntos de baja sobre el presupuesto</option></select><p class="ayuda">El artículo 85 admite las dos lecturas. Si dudas, deja la primera.</p></div>
</div>
<div><label for="of">Ofertas presentadas, sin IVA (una por línea)</label><textarea id="of" placeholder="Empresa A: 82.500&#10;Empresa B: 91.000&#10;Mi oferta: 78.000&#10;Empresa D: 95.300"></textarea><p class="ayuda">Puedes poner un nombre delante de cada importe, por ejemplo «Mi oferta: 78.000».</p></div>
<button class="btn" type="button" id="calc">Calcular</button>
<div class="res" id="res" role="status" aria-live="polite"></div>
</section>'''
    script = r'''
var $=function(i){return document.getElementById(i);};
$('calc').addEventListener('click',function(){
var pbl=num($('pbl').value),modo=$('modo').value,lineas=$('of').value.split(/\n+/).filter(function(l){return /\d/.test(l);});
var of=[],nom=[];lineas.forEach(function(l,i){var m=l.match(/-?[\d.,]+\s*€?\s*$/);var v=m?num(m[0]):NaN;if(v>0){of.push(v);var n=l.slice(0,m.index).replace(/[:\-–]\s*$/,'').trim();nom.push(n||('Oferta '+(of.length)));}});
var r=$('res'),n=of.length;
if(!n){r.innerHTML='<p>Escribe al menos una oferta.</p>';return;}
if(modo==='b'&&!(pbl>0)){r.innerHTML='<p>Para leerlo en puntos de baja necesitas el presupuesto base de licitación.</p>';return;}
if(n===1&&!(pbl>0)){r.innerHTML='<p>Con una sola oferta, el umbral depende del presupuesto base de licitación: escríbelo arriba.</p>';return;}
var arriba=function(x){return modo==='a'?x*1.1:x+0.1*pbl;},abajo=function(x){return modo==='a'?x*0.9:x-0.1*pbl;};
var umbral,expl,base=of.slice(),m=media(of);
if(n===1){umbral=pbl*0.75;expl='Con una sola oferta, es anormal si queda más de 25 unidades porcentuales por debajo del presupuesto base.';}
else if(n===2){var hi=Math.max.apply(null,of);umbral=modo==='a'?hi*0.8:hi-0.2*pbl;expl='Con dos ofertas, es anormal la que queda más de 20 unidades porcentuales por debajo de la otra.';}
else{
 var excl=[];
 if(n===3){var mx=Math.max.apply(null,of);if(mx>arriba(m)){var i=of.indexOf(mx);base=of.filter(function(_,j){return j!==i;});excl=[mx];}}
 else{excl=of.filter(function(o){return o>arriba(m);});if(excl.length){var resto=of.filter(function(o){return o<=arriba(m);});base=resto.length<3?of.slice().sort(function(a,b){return a-b;}).slice(0,3):resto;}}
 var m2=media(base);umbral=abajo(m2);
 if(n===3&&pbl>0)umbral=Math.max(umbral,pbl*0.75);
 expl='Media de todas las ofertas: <b>'+eur(m)+'</b>.'+(excl.length?' Se excluyen del cálculo '+(excl.length===1?'la oferta de ':'las ofertas de ')+excl.map(eur).join(', ')+' por superar esa media en más de 10 unidades porcentuales'+(n>3&&base.length===3&&excl.length>n-3?'; como quedan menos de tres, la nueva media se hace con las tres más bajas':'')+'. Nueva media: <b>'+eur(m2)+'</b>.':'')+' Es anormal la oferta que queda más de 10 unidades porcentuales por debajo de la media'+(n===3?' y, en todo caso, la que baja más de 25 unidades sobre el presupuesto':'')+'.';
}
var filas=of.map(function(o,i){var mal=o<umbral;return '<tr class="'+(mal?'mal':'bien')+'"><td>'+esc(nom[i])+'</td><td class="n">'+eur(o)+'</td>'+(pbl>0?'<td class="n">'+p2((1-o/pbl)*100)+' %</td>':'')+'<td>'+(mal?'Presunta baja anormal':'Normal')+'</td></tr>';}).join('');
var nmal=of.filter(function(o){return o<umbral;}).length;
r.innerHTML='<b class="grande">Umbral: '+eur(umbral)+'</b><p>Las ofertas por debajo de esta cifra se presumen anormalmente bajas'+(pbl>0?' (una baja del '+p2((1-umbral/pbl)*100)+' % sobre el presupuesto)':'')+'. '+(nmal?'Hay <b>'+nmal+'</b> en esa situación.':'Ninguna oferta está por debajo.')+'</p><p>'+expl+'</p><div class="tabla"><table><thead><tr><th>Oferta</th><th class="n">Importe</th>'+(pbl>0?'<th class="n">Baja</th>':'')+'<th>Resultado</th></tr></thead><tbody>'+filas+'</tbody></table></div>';
});'''
    explicacion = '''<section><h2>Cómo se calcula la baja temeraria</h2>
<p>La Ley de Contratos del Sector Público (artículo 149) deja que cada pliego fije cuándo una oferta es «anormalmente baja», lo que antes se llamaba baja temeraria. Si el pliego no dice nada, se aplican los criterios del <strong>artículo 85 del Reglamento general de la Ley de Contratos (RGLCAP)</strong>, que son los que usa esta calculadora:</p>
<ul class="claves">
<li><strong>Una oferta:</strong> es anormal si queda más de 25 unidades porcentuales por debajo del presupuesto base de licitación.</li>
<li><strong>Dos ofertas:</strong> es anormal la que queda más de 20 unidades porcentuales por debajo de la otra.</li>
<li><strong>Tres ofertas:</strong> es anormal la que queda más de 10 unidades porcentuales por debajo de la media. Si la oferta más alta supera la media en más de 10 unidades, no cuenta para la media. Y siempre es anormal una baja de más de 25 unidades.</li>
<li><strong>Cuatro o más:</strong> igual, más de 10 unidades por debajo de la media. Si hay ofertas que superan la media en más de 10 unidades, se calcula una nueva media sin ellas; si quedan menos de tres, la nueva media se hace con las tres más bajas.</li>
</ul>
<h3>Un ejemplo</h3>
<p>Presupuesto de 100.000 € y cuatro ofertas: 95.300, 91.000, 82.500 y 78.000 €. La media es 86.700 €. Ninguna la supera en más de un 10 % (el límite sería 95.370 €), así que la media se queda igual. El umbral es un 10 % menos: <strong>78.030 €</strong>. La oferta de 78.000 € queda justo por debajo, así que se presume anormalmente baja.</p>
<h3>Y si mi oferta sale anormal, ¿qué pasa?</h3>
<p>No te excluyen directamente. El órgano de contratación te pide que justifiques el precio (ahorros en el método de trabajo, condiciones favorables, innovación…) y decide después de leer tu explicación. Si la justificación no convence, la oferta queda fuera. Por eso conviene saber dónde está el umbral antes de presentar.</p>
<h3>Dos formas de leer «unidades porcentuales»</h3>
<p>El reglamento no aclara si las «unidades porcentuales» se miden en porcentaje sobre la media (lo más habitual) o en puntos de baja respecto al presupuesto. En el ejemplo, con la segunda lectura el umbral sería 86.700 − 10.000 = 76.700 €. Si el pliego no lo concreta, calcula las dos y deja margen.</p>
</section>'''
    faq = [('¿Qué es una baja temeraria?', 'Es una oferta tan barata que hace dudar de que el contrato pueda cumplirse. La ley actual la llama «oferta anormalmente baja». Si tu oferta lo es, te pedirán que justifiques el precio antes de decidir si la aceptan.'),
           ('¿Qué criterios aplica esta calculadora?', 'Los del artículo 85 del RGLCAP, que se usan cuando el pliego no fija otros. Muchos pliegos tienen sus propios parámetros: si los tiene, mandan los del pliego.'),
           ('¿Cuenta el IVA?', 'No. Las ofertas y el presupuesto se comparan siempre sin IVA.'),
           ('¿Puedo saber las otras ofertas antes de presentar la mía?', 'No: se conocen al abrir los sobres. Pero los datos de contratos parecidos ayudan mucho. En las páginas de licitaciones por sector y provincia tienes la baja media de los últimos 12 meses.')]
    return _pagina(g, 'calculadora-baja-temeraria', 'Calculadora de baja temeraria',
                   'Calculadora de baja temeraria (oferta anormalmente baja) · art. 85 RGLCAP | PROPO',
                   'Calcula gratis si una oferta es temeraria o anormalmente baja según el artículo 85 del RGLCAP: con 1, 2, 3 o más ofertas, con ejemplo y explicación.',
                   'Escribe el presupuesto y las ofertas, y te decimos dónde está el umbral de la oferta anormalmente baja (la antigua baja temeraria) y qué ofertas quedan por debajo.',
                   calc, explicacion, faq, script)


# ---------------------------------------------------------------- puntos de la oferta económica
def puntos_oferta(g):
    calc = '''<section class="calc" aria-label="Calculadora">
<div class="fila">
  <div><label for="pmax">Puntos máximos del precio</label><input id="pmax" inputmode="decimal" value="60"></div>
  <div><label for="pbl">Presupuesto base de licitación, sin IVA</label><input id="pbl" inputmode="decimal" placeholder="100.000"><p class="ayuda">Solo hace falta para la fórmula lineal.</p></div>
  <div><label for="form">Fórmula</label><select id="form"><option value="inv">Proporcional inversa: Pmax × oferta más baja / oferta</option><option value="lin">Lineal según la baja: Pmax × baja / baja máxima</option></select></div>
</div>
<div><label for="of">Ofertas, sin IVA (una por línea)</label><textarea id="of" placeholder="Empresa A: 82.500&#10;Mi oferta: 88.000&#10;Empresa C: 91.000"></textarea></div>
<button class="btn" type="button" id="calc">Calcular</button>
<div class="res" id="res" role="status" aria-live="polite"></div>
</section>'''
    script = r'''
var $=function(i){return document.getElementById(i);};
$('calc').addEventListener('click',function(){
var pmax=num($('pmax').value),pbl=num($('pbl').value),f=$('form').value,r=$('res');
var of=[],nom=[];$('of').value.split(/\n+/).forEach(function(l){var m=l.match(/-?[\d.,]+\s*€?\s*$/);var v=m?num(m[0]):NaN;if(v>0){of.push(v);nom.push(l.slice(0,m.index).replace(/[:\-–]\s*$/,'').trim()||('Oferta '+of.length));}});
if(!(pmax>0)){r.innerHTML='<p>Escribe los puntos máximos del precio.</p>';return;}
if(!of.length){r.innerHTML='<p>Escribe al menos una oferta.</p>';return;}
if(f==='lin'&&!(pbl>0)){r.innerHTML='<p>La fórmula lineal necesita el presupuesto base de licitación.</p>';return;}
var min=Math.min.apply(null,of),bmax=pbl>0?pbl-min:0;
var pts=of.map(function(o){if(f==='inv')return pmax*min/o;return bmax>0?Math.max(0,pmax*(pbl-o)/bmax):pmax;});
var orden=of.map(function(_,i){return i;}).sort(function(a,b){return pts[b]-pts[a];});
r.innerHTML='<p>'+(f==='inv'?'La oferta más baja ('+eur(min)+') se lleva los '+p2(pmax)+' puntos y las demás, en proporción inversa a su precio.':'La oferta con más baja se lleva los '+p2(pmax)+' puntos y las demás, en proporción a su baja sobre el presupuesto. Quien no baja nada saca 0.')+'</p><div class="tabla"><table><thead><tr><th>Oferta</th><th class="n">Importe</th>'+(pbl>0?'<th class="n">Baja</th>':'')+'<th class="n">Puntos</th></tr></thead><tbody>'+orden.map(function(i){return '<tr><td>'+esc(nom[i])+'</td><td class="n">'+eur(of[i])+'</td>'+(pbl>0?'<td class="n">'+p2((1-of[i]/pbl)*100)+' %</td>':'')+'<td class="n"><b>'+p2(pts[i])+'</b></td></tr>';}).join('')+'</tbody></table></div>';
});'''
    explicacion = '''<section><h2>Las fórmulas más habituales</h2>
<p>Cada pliego fija cómo puntúa el precio y la fórmula está siempre en el pliego de cláusulas administrativas, normalmente en el apartado de criterios de adjudicación. Estas son dos de las que más se ven:</p>
<ul class="claves">
<li><strong>Proporcional inversa:</strong> Puntos = Pmax × oferta más baja ÷ tu oferta. La más barata se lleva todos los puntos. Diferencias pequeñas de precio dan diferencias pequeñas de puntos.</li>
<li><strong>Lineal según la baja:</strong> Puntos = Pmax × tu baja ÷ baja máxima, donde la baja es el presupuesto menos la oferta. Es mucho más agresiva: si alguien baja mucho, a los demás les caen los puntos con fuerza.</li>
</ul>
<h3>Un ejemplo</h3>
<p>60 puntos para el precio, presupuesto de 100.000 € y tres ofertas: 82.500, 88.000 y 91.000 €. Con la proporcional inversa, la de 88.000 € saca 60 × 82.500 ÷ 88.000 = <strong>56,25 puntos</strong>. Con la lineal, su baja es de 12.000 € frente a una baja máxima de 17.500 €: 60 × 12.000 ÷ 17.500 = <strong>41,14 puntos</strong>. La misma oferta, 15 puntos menos según la fórmula.</p>
<p>Por eso, antes de decidir el precio, mira qué fórmula usa el pliego y cuánto pesa el precio frente a los criterios técnicos. Si el precio pesa poco, a veces compensa más trabajar bien la memoria técnica que bajar más.</p>
</section>'''
    faq = [('¿Dónde encuentro la fórmula de una licitación?', 'En el pliego de cláusulas administrativas particulares, en el apartado de criterios de adjudicación. PROPO la extrae por ti y te dice cuánto pesa el precio.'),
           ('¿Qué fórmula es mejor para una pyme?', 'Depende de tu estructura de costes. Con la proporcional inversa, bajar mucho da poco a cambio; con la lineal, bajar es casi obligatorio para no quedarse atrás.'),
           ('¿Puedo calcular los puntos antes de conocer las otras ofertas?', 'Puedes simularlo con ofertas probables. En nuestras páginas de licitaciones por sector y provincia tienes la baja media y las ofertas por contrato de los últimos 12 meses para hacer una estimación.')]
    return _pagina(g, 'calculadora-puntos-oferta-economica', 'Calculadora de puntos de la oferta económica',
                   'Calculadora de puntos de la oferta económica en licitaciones | PROPO',
                   'Calcula gratis cuántos puntos saca cada oferta económica en una licitación con la fórmula proporcional inversa o la lineal según la baja. Con ejemplo.',
                   'Escribe las ofertas y los puntos del precio, elige la fórmula y mira cuántos puntos saca cada una.',
                   calc, explicacion, faq, script)


# ---------------------------------------------------------------- garantías
def garantias(g):
    calc = '''<section class="calc" aria-label="Calculadora">
<div class="fila">
  <div><label for="pbl">Presupuesto base de licitación, sin IVA</label><input id="pbl" inputmode="decimal" placeholder="100.000"></div>
  <div><label for="oferta">Tu oferta (precio de adjudicación), sin IVA</label><input id="oferta" inputmode="decimal" placeholder="85.000"></div>
</div>
<div class="fila">
  <div><label for="prov">Garantía provisional que pide el pliego (%)</label><input id="prov" inputmode="decimal" value="0"><p class="ayuda">Casi nunca se pide. Como máximo, el 3 %.</p></div>
  <div><label for="comp">Garantía complementaria (%)</label><input id="comp" inputmode="decimal" value="0"><p class="ayuda">Solo si el pliego la prevé. Hasta otro 5 %.</p></div>
</div>
<button class="btn" type="button" id="calc">Calcular</button>
<div class="res" id="res" role="status" aria-live="polite"></div>
</section>'''
    script = r'''
var $=function(i){return document.getElementById(i);};
$('calc').addEventListener('click',function(){
var pbl=num($('pbl').value),of=num($('oferta').value),pv=num($('prov').value)||0,cp=num($('comp').value)||0,r=$('res');
if(!(of>0)&&!(pbl>0)){r.innerHTML='<p>Escribe al menos el presupuesto o tu oferta.</p>';return;}
var avisos=[];if(pv>3){avisos.push('La provisional no puede pasar del 3 % del presupuesto: se calcula con el 3 %.');pv=3;}if(cp>5){avisos.push('La complementaria es como máximo otro 5 %: se calcula con el 5 %.');cp=5;}
var base=of>0?of:pbl,def=base*0.05,comp=base*cp/100,prov=pbl>0?pbl*pv/100:0;
r.innerHTML='<b class="grande">Definitiva: '+eur(def)+'</b><p>El 5 % de '+(of>0?'tu oferta':'el presupuesto (no has puesto tu oferta)')+', sin IVA. Se deposita si ganas, antes de firmar el contrato.</p>'+
(cp>0?'<p>Complementaria: <b>'+eur(comp)+'</b> ('+p2(cp)+' %). Total a depositar: <b>'+eur(def+comp)+'</b>.</p>':'')+
(pv>0&&pbl>0?'<p>Provisional: <b>'+eur(prov)+'</b> ('+p2(pv)+' % del presupuesto). Se deposita al presentar la oferta y se devuelve cuando se adjudica el contrato (a quien gana, se le puede aplicar a la definitiva).</p>':'<p>Sin garantía provisional: lo normal es que el pliego no la pida.</p>')+
(avisos.length?'<p class="nota">'+avisos.join(' ')+'</p>':'');
});'''
    explicacion = '''<section><h2>Qué garantías te pueden pedir</h2>
<ul class="claves">
<li><strong>Provisional:</strong> solo si el pliego la exige de forma justificada, y como máximo el <strong>3 % del presupuesto base</strong> sin IVA (artículo 106 de la Ley de Contratos del Sector Público). Asegura que mantienes tu oferta hasta la adjudicación.</li>
<li><strong>Definitiva:</strong> la que deposita quien gana, el <strong>5 % del precio final ofertado</strong> sin IVA (artículo 107). Responde de que cumplirás el contrato y se devuelve al acabar el plazo de garantía si todo ha ido bien. En casos justificados el pliego puede eximir de ella.</li>
<li><strong>Complementaria:</strong> en casos especiales el pliego puede pedir hasta <strong>otro 5 %</strong>, por ejemplo cuando la oferta ganadora fue anormalmente baja.</li>
</ul>
<h3>Un ejemplo</h3>
<p>Presupuesto de 100.000 € y ganas con 85.000 €. La garantía definitiva es el 5 % de 85.000 €: <strong>4.250 €</strong>. Si además el pliego pidiera una complementaria del 5 %, serían otros 4.250 €, en total 8.500 €.</p>
<h3>Cómo se deposita</h3>
<p>En efectivo o valores, con un aval bancario o con un seguro de caución, según lo que permita el pliego. Para una pyme el seguro de caución suele ser lo más cómodo: no inmoviliza dinero y cuesta un pequeño porcentaje anual del importe garantizado.</p>
</section>'''
    faq = [('¿La garantía definitiva se calcula con IVA?', 'No. Es el 5 % del precio final ofertado, IVA excluido.'),
           ('¿Cuándo me devuelven la garantía definitiva?', 'Cuando termina el plazo de garantía del contrato sin incidencias y se resuelve la devolución. El plazo de garantía lo fija el pliego.'),
           ('¿Siempre piden garantía provisional?', 'No. Solo cuando el pliego lo justifica, y es poco frecuente. Si la piden, nunca puede pasar del 3 % del presupuesto base de licitación.')]
    return _pagina(g, 'calculadora-garantias', 'Calculadora de garantía provisional y definitiva',
                   'Calculadora de garantía definitiva (5 %) y provisional en licitaciones | PROPO',
                   'Calcula gratis la garantía definitiva (5 % del precio ofertado sin IVA), la provisional (hasta el 3 %) y la complementaria de una licitación pública. Con ejemplo.',
                   'Calcula cuánto tendrás que depositar como garantía provisional, definitiva y complementaria en un contrato público.',
                   calc, explicacion, faq, script)


# ---------------------------------------------------------------- contrato menor y clasificación
def contrato_menor(g):
    calc = '''<section class="calc" aria-label="Calculadora">
<div class="fila">
  <div><label for="tipo">Tipo de contrato</label><select id="tipo"><option value="obras">Obras</option><option value="servicios">Servicios</option><option value="suministros">Suministros</option></select></div>
  <div><label for="vec">Valor estimado del contrato, sin IVA</label><input id="vec" inputmode="decimal" placeholder="35.000"><p class="ayuda">Incluye prórrogas y posibles modificaciones previstas. Está en el anuncio.</p></div>
</div>
<button class="btn" type="button" id="calc">Comprobar</button>
<div class="res" id="res" role="status" aria-live="polite"></div>
</section>'''
    script = r'''
var $=function(i){return document.getElementById(i);};
$('calc').addEventListener('click',function(){
var t=$('tipo').value,v=num($('vec').value),r=$('res');
if(!(v>0)){r.innerHTML='<p>Escribe el valor estimado.</p>';return;}
var lim=t==='obras'?40000:15000,menor=v<lim;
var cl;
if(t==='obras')cl=v>=500000?'<p><b>Clasificación: obligatoria.</b> En obras con un valor estimado de 500.000 € o más tienes que estar clasificado en el grupo y subgrupo que diga el pliego (o presentarte en UTE con quien lo esté).</p>':'<p><b>Clasificación: no obligatoria.</b> Por debajo de 500.000 € puedes acreditar la solvencia con los requisitos del pliego. Si estás clasificado en el grupo y subgrupo del contrato, te sirve para acreditarla.</p>';
else if(t==='servicios')cl='<p><b>Clasificación: no se exige en servicios.</b> Acreditas la solvencia con los requisitos del pliego; si estás clasificado en el grupo correspondiente, normalmente te sirve para acreditarla.</p>';
else cl='<p><b>Clasificación: no se exige en suministros.</b> Acreditas la solvencia con los requisitos del pliego.</p>';
r.innerHTML='<b class="grande">'+(menor?'Puede ser contrato menor':'No puede ser contrato menor')+'</b><p>El límite para '+t+' es de <b>'+eur(lim)+'</b> sin IVA y este contrato es de '+eur(v)+'. '+(menor?'El organismo puede adjudicarlo directamente, pidiendo presupuesto a una o varias empresas, sin licitación formal. Para entrar, date a conocer a los organismos de tu zona.':'Tiene que licitarse con alguno de los procedimientos de la ley y publicarse en el perfil de contratante.')+'</p>'+cl;
});'''
    explicacion = '''<section><h2>Contrato menor: los límites</h2>
<p>Según el artículo 118 de la Ley de Contratos del Sector Público, son contratos menores los de valor estimado inferior a <strong>40.000 €</strong> en obras y a <strong>15.000 €</strong> en servicios y suministros, siempre sin IVA. Se pueden adjudicar directamente a una empresa con capacidad de obrar y la habilitación necesaria, sin el procedimiento completo de licitación.</p>
<p>Para una pyme son una buena puerta de entrada: muchos organismos piden varios presupuestos aunque no estén obligados. Conviene presentarse a los organismos de tu zona y estar atento a las consultas que publican en sus perfiles de contratante.</p>
<h2>Clasificación empresarial: cuándo es obligatoria</h2>
<p>La clasificación es un certificado que acredita de una vez tu solvencia para un tipo de contrato (grupo, subgrupo y categoría). Según el artículo 77 de la ley, solo es <strong>obligatoria en contratos de obras con un valor estimado de 500.000 € o más</strong>. En servicios no se exige, aunque si la tienes suele servir para acreditar la solvencia; en suministros, tampoco.</p>
<h3>Un ejemplo</h3>
<p>Una reforma de un colegio de 35.000 € sin IVA puede ser un contrato menor de obras. Una pavimentación de 620.000 € no: se licita y, además, exige clasificación en el grupo de obras correspondiente.</p>
</section>'''
    faq = [('¿Los límites del contrato menor llevan IVA?', 'No. Son 40.000 € en obras y 15.000 € en servicios y suministros, IVA excluido.'),
           ('¿Necesito clasificación para un contrato de servicios?', 'No se exige. Acreditas la solvencia con lo que pida el pliego (volumen de negocio, trabajos parecidos, medios...). Si tienes clasificación en el grupo del contrato, suele servirte.'),
           ('¿Dónde se publican los contratos menores?', 'Los organismos publican información sobre sus contratos menores en su perfil de contratante, normalmente después de adjudicarlos. Algunos publican antes consultas para pedir presupuestos.')]
    return _pagina(g, 'contrato-menor-clasificacion', 'Contrato menor y clasificación',
                   'Contrato menor (límites 2026) y clasificación empresarial: compruébalo | PROPO',
                   'Comprueba gratis si un contrato puede ser contrato menor (40.000 € en obras, 15.000 € en servicios y suministros) y si te exigirán clasificación empresarial.',
                   'Elige el tipo de contrato y su valor estimado, y te decimos si puede adjudicarse como contrato menor y si necesitas clasificación.',
                   calc, explicacion, faq, script)


# ---------------------------------------------------------------- lista de documentación
CHECKLIST = [
    ('Antes de empezar', [
        ('Certificado electrónico de la empresa o del representante', 'Hace falta para firmar y presentar la oferta en la plataforma.'),
        ('Cuenta en la plataforma donde se presenta la oferta', 'La Plataforma de Contratación del Sector Público o la de tu comunidad. Pruébala antes del último día.'),
        ('Inscripción en el ROLECE o en el registro de licitadores de tu comunidad', 'Te ahorra aportar escrituras y poderes en cada licitación.'),
        ('El pliego leído entero, con fechas y requisitos apuntados', 'Plazo, forma de presentación, solvencia, criterios, límite de páginas de la memoria.'),
    ]),
    ('Sobre de documentación administrativa', [
        ('DEUC o declaración responsable firmada', 'Según el modelo del pliego.'),
        ('Escrituras y poderes del firmante', 'Solo si no estás inscrito en el ROLECE o registro autonómico.'),
        ('Solvencia económica', 'Volumen anual de negocio, cuentas anuales o seguro de responsabilidad civil: lo que diga el pliego.'),
        ('Solvencia técnica', 'Relación de trabajos parecidos con certificados de buena ejecución, medios personales y materiales, certificados ISO si los piden.'),
        ('Clasificación empresarial', 'Solo si el pliego la exige (obras de 500.000 € o más).'),
        ('Compromiso de UTE', 'Si os presentáis varias empresas juntas.'),
        ('Garantía provisional', 'Solo si la piden, y es poco habitual.'),
    ]),
    ('Sobre de criterios técnicos (juicio de valor)', [
        ('Memoria técnica', 'Con la estructura, el orden y el límite de páginas que marque el pliego. Que cada apartado responda a un criterio.'),
        ('Mejoras y documentos que puntúan', 'Revisa la tabla de criterios y no te dejes ninguno.'),
    ]),
    ('Sobre de criterios automáticos y oferta económica', [
        ('Proposición económica con el modelo del pliego', 'Sin IVA y con el IVA desglosado. Revisa los decimales y que el importe no supere el presupuesto.'),
        ('Otros criterios con fórmula', 'Plazos, ampliación de la garantía, horas de formación… lo que se puntúe automáticamente.'),
        ('Comprobar el umbral de baja anormal', 'Con la calculadora de baja temeraria, para no quedarte fuera por precio.'),
    ]),
    ('Antes de enviar', [
        ('Nada del sobre económico en el sobre técnico', 'Es un error que excluye ofertas: los precios solo van en su sobre.'),
        ('Todos los documentos firmados electrónicamente', 'Y en el formato que pida la plataforma.'),
        ('Enviar con margen', 'Las plataformas se saturan el último día. Guarda el justificante de presentación.'),
    ]),
    ('Si te proponen como adjudicatario', [
        ('Certificados de estar al corriente con Hacienda y la Seguridad Social', 'Normalmente solo se piden a la empresa que va a ganar, con un plazo corto.'),
        ('Alta en el IAE', 'En el epígrafe que corresponda a la actividad del contrato.'),
        ('Garantía definitiva', 'El 5 % del precio ofertado sin IVA. Calcúlala con la calculadora de garantías.'),
    ]),
]


def checklist(g):
    items, i = [], 0
    bloques = ''
    for titulo, lista in CHECKLIST:
        lis = ''
        for t, d in lista:
            lis += f'<li><label><input type="checkbox" data-i="{i}"><span>{g.e(t)}<small>{g.e(d)}</small></span></label></li>'
            items.append(t)
            i += 1
        bloques += f'<h3>{g.e(titulo)}</h3><ul class="check-l">{lis}</ul>'
    calc = f'''<section class="calc" aria-label="Lista">
<div><b id="cuenta">0 de {i}</b> preparados<div class="barra"><i id="barra"></i></div></div>
{bloques}
<p class="no-imp"><button class="btn btn-sec" type="button" id="imprimir">Imprimir la lista</button> <button class="btn btn-sec" type="button" id="borrar">Empezar de cero</button></p>
</section>'''
    script = r'''
var K='propo.checklist',cajas=[].slice.call(document.querySelectorAll('.check-l input')),est={};
try{est=JSON.parse(localStorage.getItem(K)||'{}');}catch(_){}
function pinta(){var n=cajas.filter(function(c){return c.checked;}).length;document.getElementById('cuenta').textContent=n+' de '+cajas.length;document.getElementById('barra').style.width=(100*n/cajas.length)+'%';}
cajas.forEach(function(c){c.checked=!!est[c.dataset.i];c.addEventListener('change',function(){est[c.dataset.i]=c.checked;try{localStorage.setItem(K,JSON.stringify(est));}catch(_){}pinta();});});
document.getElementById('imprimir').addEventListener('click',function(){window.print();});
document.getElementById('borrar').addEventListener('click',function(){est={};cajas.forEach(function(c){c.checked=false;});try{localStorage.removeItem(K);}catch(_){}pinta();});
pinta();'''
    explicacion = '''<section><h2>Cómo usar esta lista</h2>
<p>Marca cada documento cuando lo tengas listo. La lista se queda guardada en este navegador, así que puedes volver mañana y seguir donde lo dejaste. Cada pliego es distinto: si pide algo que no está aquí, apúntalo aparte.</p>
<p>Los errores que más ofertas dejan fuera son siempre los mismos: meter el precio en el sobre técnico, no firmar algún documento, pasarse del límite de páginas o presentar a última hora y que la plataforma falle.</p>
</section>'''
    faq = [('¿Qué es el DEUC?', 'El Documento Europeo Único de Contratación: una declaración responsable con un formato común en toda la UE en la que dices que cumples los requisitos. La documentación que lo acredita solo la aporta, normalmente, la empresa que va a ganar.'),
           ('¿Qué es el ROLECE?', 'El Registro Oficial de Licitadores y Empresas Clasificadas del Sector Público. Si estás inscrito, no tienes que aportar en cada licitación los datos que ya constan en él, como las escrituras o los poderes.'),
           ('¿Cuándo piden los certificados de Hacienda y Seguridad Social?', 'Normalmente solo a la empresa propuesta como adjudicataria, con un plazo corto. Tenlos a mano para no perder el contrato por llegar tarde.')]
    return _pagina(g, 'checklist-documentacion-licitacion', 'Lista de documentación para licitar',
                   'Documentación para presentarse a una licitación: checklist gratis | PROPO',
                   'Checklist gratis con toda la documentación para presentarse a una licitación pública: sobre administrativo, técnico y económico, y lo que piden si ganas.',
                   'Todo lo que tienes que preparar para presentar una oferta, en orden. Ve marcando lo que tengas listo: la lista se guarda en tu navegador.',
                   calc, explicacion, faq, script)


def indice(g):
    ruta = '/herramientas/'
    tiles = ''.join(f'<a href="/herramientas/{s}/"><b>{g.e(n)}</b><span>{g.e(d)}</span></a>' for s, n, d in HERRAMIENTAS)
    cuerpo = f'''<article>
<header class="hero">
  <p class="kicker">Gratis · sin registro</p>
  <h1>Herramientas gratis para licitar</h1>
  <p class="lead">Calculadoras y listas para preparar ofertas a licitaciones públicas sin errores: baja temeraria, puntos del precio, garantías, contrato menor y documentación. Todo se calcula en tu navegador.</p>
</header>
<section><div class="herr">{tiles}</div></section>
{_cta(g)}
{g.enlaces('Busca licitaciones', [('Todas las licitaciones abiertas', '/licitaciones/'), ('Licitaciones de limpieza', '/licitaciones/limpieza/'), ('Licitaciones de obras', '/licitaciones/obras/'), ('Licitaciones de tecnología', '/licitaciones/tecnologia/'), ('Licitaciones de mantenimiento', '/licitaciones/mantenimiento-edificios/')])}
</article>'''
    item_list = {'@type': 'ItemList', 'itemListElement': [{'@type': 'ListItem', 'position': i + 1, 'url': f'{g.BASE}/herramientas/{s}/', 'name': n} for i, (s, n, _d) in enumerate(HERRAMIENTAS)]}
    return ruta, g.pagina('Herramientas gratis para licitar: calculadoras de licitaciones | PROPO',
                          'Calculadoras gratis para licitaciones públicas: baja temeraria, puntos de la oferta económica, garantías, contrato menor y checklist de documentación.',
                          ruta, cuerpo, [('Licitaciones', '/licitaciones/'), ('Herramientas', ruta)], [item_list])


def paginas(g):
    return [indice(g), baja_temeraria(g), puntos_oferta(g), garantias(g), contrato_menor(g), checklist(g)]
