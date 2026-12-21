"""Hoja de estilos y script del formulario, comunes a todas las páginas."""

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
.idiomas{display:flex;gap:6px;justify-content:flex-end;margin:10px 0 0;font-size:13px}
.idiomas a,.idiomas span{border:1px solid #E3E8F2;border-radius:999px;padding:2px 10px;text-decoration:none;color:#2B3752;background:#fff}
.idiomas span{background:#0B1730;color:#fff;border-color:#0B1730}
.herr{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:12px}
.herr a{display:block;background:#fff;border:1px solid #E3E8F2;border-radius:14px;padding:16px 18px;text-decoration:none;color:#0B1730}
.herr a:hover{border-color:#1463FF}.herr b{display:block;font-size:17px;margin-bottom:4px}.herr span{font-size:14px;color:#5A6680}
.calc{background:#fff;border:1px solid #E3E8F2;border-radius:16px;padding:22px;display:grid;gap:14px}
.calc label{font-weight:600;font-size:14px;display:block;margin-bottom:6px}
.calc input,.calc select,.calc textarea{width:100%;font:inherit;padding:11px 13px;border:1px solid #CBD3E3;border-radius:10px;background:#fff;color:#0B1730}
.calc textarea{min-height:130px;resize:vertical}
.calc input:focus,.calc select:focus,.calc textarea:focus{outline:2px solid #1463FF;border-color:#1463FF}
.calc .fila{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:14px}
.calc .ayuda{font-size:13px;color:#5A6680;margin:4px 0 0}
.res{background:#F0F5FF;border:1px solid #C9D9FB;border-radius:14px;padding:16px 18px}
.res:empty{display:none}
.res b.grande{font-size:26px;letter-spacing:-.02em;display:block}
.res table{background:#fff;border-radius:10px;margin-top:10px}
tr.mal td{background:#FDECE4}tr.bien td{background:#EAF7EE}
.check-l{list-style:none;padding:0;margin:0;display:grid;gap:8px}
.check-l li{background:#fff;border:1px solid #E3E8F2;border-radius:12px;padding:12px 14px}
.check-l label{display:flex;gap:10px;align-items:flex-start;font-weight:600;cursor:pointer}
.check-l input{width:18px;height:18px;margin-top:3px;flex:none;accent-color:#1463FF}
.check-l small{display:block;font-weight:400;color:#5A6680;margin-top:2px}
.barra{height:10px;background:#E3E8F2;border-radius:99px;overflow:hidden;margin:8px 0}.barra i{display:block;height:100%;background:#1463FF;width:0;transition:width .2s}
@media print{.top,.pie,.cta,.migas,.no-imp{display:none}body{background:#fff}}
@media (max-width:760px){.cta{grid-template-columns:1fr;padding:22px}.menu a:not(.btn){display:none}.pie-in{grid-template-columns:1fr}.lead{font-size:17px}}
.pasos{padding-left:22px;margin:0;max-width:720px}.pasos li{margin:10px 0;padding-left:4px}.pasos li::marker{font-weight:700;color:#1463FF}
'''

JS = r'''(function(){
var L={es:{ap:'Apuntado',ya:'Ya estás apuntado. Te avisaremos el 15 de enero.',mal:'Escribe un correo válido, por ejemplo tu@empresa.com.',env:'Enviando…',ok:'¡Hecho! Te avisaremos el día que abramos.',btn:'Avísame',err:'No se ha podido enviar. Inténtalo de nuevo en un momento.'},
ca:{ap:'Apuntat',ya:'Ja estàs apuntat. T\'avisarem el 15 de gener.',mal:'Escriu un correu vàlid, per exemple tu@empresa.cat.',env:'Enviant…',ok:'Fet! T\'avisarem el dia que obrim.',btn:'Avisa\'m',err:'No s\'ha pogut enviar. Torna-ho a provar d\'aquí a un moment.'},
eu:{ap:'Izena emanda',ya:'Izena emanda duzu. Urtarrilaren 15ean abisatuko dizugu.',mal:'Idatzi baliozko helbide bat, adibidez zu@enpresa.eus.',env:'Bidaltzen…',ok:'Eginda! Irekitzen dugun egunean abisatuko dizugu.',btn:'Abisatu',err:'Ezin izan da bidali. Saiatu berriro une batean.'}};
var T=L[document.documentElement.lang]||L.es;
document.querySelectorAll('.cta-form').forEach(function(f){
var m=f.querySelector('.cta-msg'),b=f.querySelector('button'),i=f.querySelector('input[type=email]');
var hecho=function(t){m.className='cta-msg ok';m.textContent=t;b.textContent=T.ap;b.disabled=true;i.disabled=true;};
try{if(localStorage.getItem('propo.waitlist')==='1')hecho(T.ya);}catch(_){}
f.addEventListener('submit',function(ev){ev.preventDefault();
var v=i.value.trim();if(!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(v)){m.className='cta-msg';m.textContent=T.mal;i.setAttribute('aria-invalid','true');i.focus();return;}
i.removeAttribute('aria-invalid');b.disabled=true;b.textContent=T.env;m.textContent='';
var ok=function(){hecho(T.ok);try{localStorage.setItem('propo.waitlist','1')}catch(_){}};
var t=setTimeout(ok,2500);
var hon=f._honey.value,fails=0,fin=false;
var bien=function(){if(fin)return;fin=true;clearTimeout(t);ok();};
var mal=function(){if(++fails<2)return;clearTimeout(t);b.disabled=false;b.textContent=T.btn;m.className='cta-msg';m.textContent=T.err;};
/* Dos caminos a la vez: copia en la base de datos de PROPO y correo de aviso (FormSubmit). Basta con que llegue uno. */
(hon?Promise.resolve():fetch('__SB_URL__/rest/v1/rpc/join_waitlist',{method:'POST',keepalive:true,headers:{'Content-Type':'application/json',apikey:'__SB_KEY__'},
body:JSON.stringify({p_email:v,p_sector:f.dataset.sector||null,p_provincia:f.dataset.provincia||null,p_pagina:location.pathname,p_origen:'licitaciones-'+(document.documentElement.lang||'es')})})
.then(function(r){if(!r.ok)throw 0;})).then(bien,mal);
fetch('__WAITLIST__',{method:'POST',keepalive:true,headers:{'Content-Type':'application/json',Accept:'application/json'},
body:JSON.stringify({Correo:v,Sector:f.dataset.sector||'Sin indicar',Provincia:f.dataset.provincia||'',Pagina:location.pathname,_honey:hon,_subject:'PROPO · alta desde las páginas de licitaciones',_template:'table',_captcha:'false'})})
.then(function(r){return r.json()}).then(function(o){if(String(o.success)!=='true')throw 0;}).then(bien,mal);
});});})();
'''
