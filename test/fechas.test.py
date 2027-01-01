"""Pruebas de las fechas de las páginas para buscadores, sin red:   python3 test/fechas.test.py"""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'scripts', 'seo'))
from fechas import MARCA, Fechas, huella, poner_fecha


def pag(dia='1 ene. 2027', quedan='· quedan 5 días', lic='Limpieza de colegios', menu='Guías', form='Abrimos pronto', titulo='Cádiz: 1 abierta', otros='A B'):
    return (f'<head><title>{titulo}</title><script>{{"dateModified":"{MARCA}","publisher":1}}</script></head><body><nav>{menu}</nav>'
            f'<main class="wrap"><p>Cádiz · datos actualizados el {dia}</p><ul><li>{lic}<span>Cierra el 6 ene. 2027 {quedan}</span></li></ul>'
            f'<section class="cta" id="avisame">{form}</section><section class="enl"><h2>Otros</h2>{otros}</section></main></body>')


# El paso del tiempo, el menú, el formulario y los enlaces a otras páginas no son un cambio.
base = huella(pag())
assert huella(pag(dia='2 ene. 2027', quedan='· quedan 4 días')) == base
assert huella(pag(quedan='(mañana)')) == huella(pag(quedan='(hoy)')) == huella(pag(quedan=''))
assert huella(pag(menu='Otro menú', form='Ya hemos abierto', otros='B A')) == base
for a, b in (('Dades actualitzades el 1 gen. 2027 · queden 3 dies', 'Dades actualitzades el 2 gen. 2027 · queden 2 dies'),
             ('datuak eguneratuta: 2027/01/01 · 3 egun falta', 'datuak eguneratuta: 2027/01/02 · 2 egun falta')):
    assert huella(f'<main>{a}</main>') == huella(f'<main>{b}</main>'), a
# Una licitación nueva, otro plazo u otro título, sí.
assert huella(pag(lic='Limpieza de museos')) != base
assert huella(pag(titulo='Cádiz: 2 abiertas')) != base
assert huella(pag().replace('6 ene.', '9 ene.')) != base

with tempfile.TemporaryDirectory() as d:
    def dia(hoy, paginas):
        f = Fechas(d, hoy)
        r = {u: f.de(u, p) for u, p in paginas.items()}
        f.guardar()
        return r
    # La primera vez no se sabe cuándo cambió nada, y sigue sin saberse hasta que cambia.
    assert dia('2027-01-01', {'/a/': pag()}) == {'/a/': ''}
    assert dia('2027-01-02', {'/a/': pag(dia='2 ene. 2027'), '/b/': pag()}) == {'/a/': '', '/b/': '2027-01-02'}
    assert dia('2027-01-03', {'/a/': pag(lic='Otra'), '/b/': pag()}) == {'/a/': '2027-01-03', '/b/': '2027-01-02'}
    assert dia('2027-01-04', {'/a/': pag(lic='Otra'), '/b/': pag()}) == {'/a/': '2027-01-03', '/b/': '2027-01-02'}

assert '"dateModified":"2027-01-03"' in poner_fecha(pag(), '2027-01-03')
sin = poner_fecha(pag(), '')
assert MARCA not in sin and 'dateModified' not in sin and '{"publisher":1}' in sin
print('bien  fechas.test.py')
