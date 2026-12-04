"""Nombres en catalán y euskera para las páginas /ca/ y /eu/.

Las páginas en catalán se publican para Cataluña, la Comunitat Valenciana y las Illes Balears;
las páginas en euskera, para Euskadi y Navarra. Las rutas son las mismas que en castellano con el prefijo /ca o /eu.
"""

REGIONES = {'ca': {'ES51', 'ES52', 'ES53'}, 'eu': {'ES21', 'ES22'}}
LOCALE = {'es': 'es_ES', 'ca': 'ca_ES', 'eu': 'eu_ES'}
NOMBRE_IDIOMA = {'es': 'Castellano', 'ca': 'Català', 'eu': 'Euskara'}

# id de sector -> (nombre, «de …»)
SECTORES_CA = {
    'catering': ('Càtering i restauració', 'de càtering i restauració'),
    'limpieza': ('Neteja', 'de neteja'),
    'mantenimiento': ("Manteniment d'edificis", "de manteniment d'edificis"),
    'construccion': ('Construcció i obres', "d'obres"),
    'it': ('Tecnologia i TI', 'de tecnologia i TI'),
    'ingenieria': ('Enginyeria', "d'enginyeria"),
    'consultoria': ('Consultoria', 'de consultoria'),
    'seguridad': ('Seguretat i vigilància', 'de seguretat i vigilància'),
    'transporte': ('Transport', 'de transport'),
    'eventos': ('Esdeveniments i comunicació', "d'esdeveniments"),
    'jardineria': ('Jardineria i zones verdes', 'de jardineria'),
    'formacion': ('Formació', 'de formació'),
    'sanidad': ('Sanitat i material mèdic', 'de sanitat i material mèdic'),
    'social': ('Serveis socials', 'de serveis socials'),
    'alimentacion': ("Subministrament d'aliments", "de subministrament d'aliments"),
    'oficina': ("Mobiliari i material d'oficina", "de mobiliari i material d'oficina"),
    'vehiculos': ('Vehicles i maquinària', 'de vehicles i maquinària'),
    'energia': ('Energia i subministraments', "d'energia"),
    'residuos': ('Residus i medi ambient', 'de residus i medi ambient'),
    'comunicacion': ('Publicitat i màrqueting', 'de publicitat i màrqueting'),
    'juridico': ('Serveis jurídics i financers', 'de serveis jurídics i financers'),
    'laboratorio': ('Laboratori i recerca', 'de laboratori i recerca'),
    'textil': ('Vestuari i tèxtil', 'de vestuari i tèxtil'),
    'alojamiento': ('Allotjament i hostaleria', "d'allotjament i hostaleria"),
    'cultura': ('Cultura, esport i lleure', 'de cultura, esport i lleure'),
    'electrico': ('Material elèctric', 'de material elèctric'),
    'quimicos': ('Productes químics i gasos', 'de productes químics i gasos'),
    'telecom': ('Telecomunicacions', 'de telecomunicacions'),
    'materiales': ('Materials de construcció', 'de materials de construcció'),
    'alquiler': ('Lloguer de maquinària i grues amb operador', 'de lloguer de maquinària'),
    'reparacion': ("Reparació i manteniment d'equips", "de reparació i manteniment d'equips"),
}

# En euskera se usa «<nombre> arloko lizitazioak»
SECTORES_EU = {
    'catering': 'Catering eta jatetxeak',
    'limpieza': 'Garbiketa',
    'mantenimiento': 'Eraikinen mantentze-lanak',
    'construccion': 'Eraikuntza eta obrak',
    'it': 'Teknologia eta IT',
    'ingenieria': 'Ingeniaritza',
    'consultoria': 'Aholkularitza',
    'seguridad': 'Segurtasuna eta zaintza',
    'transporte': 'Garraioa',
    'eventos': 'Ekitaldiak eta komunikazioa',
    'jardineria': 'Lorezaintza eta berdeguneak',
    'formacion': 'Prestakuntza',
    'sanidad': 'Osasuna eta material medikoa',
    'social': 'Gizarte-zerbitzuak',
    'alimentacion': 'Elikagaien hornidura',
    'oficina': 'Bulegoko altzariak eta materiala',
    'vehiculos': 'Ibilgailuak eta makineria',
    'energia': 'Energia eta hornidurak',
    'residuos': 'Hondakinak eta ingurumena',
    'comunicacion': 'Publizitatea eta marketina',
    'juridico': 'Zerbitzu juridiko eta finantzarioak',
    'laboratorio': 'Laborategia eta ikerketa',
    'textil': 'Jantziak eta ehungintza',
    'alojamiento': 'Ostatua eta ostalaritza',
    'cultura': 'Kultura, kirola eta aisia',
    'electrico': 'Material elektrikoa',
    'quimicos': 'Produktu kimikoak eta gasak',
    'telecom': 'Telekomunikazioak',
    'materiales': 'Eraikuntza-materialak',
    'alquiler': 'Makineria eta garabien alokairua',
    'reparacion': 'Ekipoen konponketa eta mantentzea',
}

PROVINCIAS_CA = {
    'Asturias': 'Astúries', 'Cantabria': 'Cantàbria', 'Álava': 'Àlaba', 'Gipuzkoa': 'Guipúscoa', 'Bizkaia': 'Biscaia',
    'Huesca': 'Osca', 'Teruel': 'Terol', 'Zaragoza': 'Saragossa', 'Ávila': 'Àvila', 'León': 'Lleó', 'Palencia': 'Palència',
    'Segovia': 'Segòvia', 'Soria': 'Sòria', 'Cuenca': 'Conca', 'Cáceres': 'Càceres', 'Alicante': 'Alacant',
    'Castellón': 'Castelló', 'Valencia': 'València', 'Ibiza y Formentera': 'Eivissa i Formentera', 'Almería': 'Almeria',
    'Cádiz': 'Cadis', 'Córdoba': 'Còrdova', 'Málaga': 'Màlaga', 'Murcia': 'Múrcia',
}
PROVINCIAS_EU = {'Álava': 'Araba', 'Navarra': 'Nafarroa', 'Gipuzkoa': 'Gipuzkoa', 'Bizkaia': 'Bizkaia'}
# inesivo («en …») de las provincias con páginas en euskera
INESIVO_EU = {'Álava': 'Araban', 'Gipuzkoa': 'Gipuzkoan', 'Bizkaia': 'Bizkaian', 'Navarra': 'Nafarroan'}
# genitivo locativo («de …», p. ej. «Bizkaiko»)
GENITIVO_EU = {'Álava': 'Arabako', 'Gipuzkoa': 'Gipuzkoako', 'Bizkaia': 'Bizkaiko', 'Navarra': 'Nafarroako'}

COMUNIDADES_CA = {'ES51': 'Catalunya', 'ES52': 'Comunitat Valenciana', 'ES53': 'Illes Balears', 'ES21': 'País Basc', 'ES22': 'Navarra'}
COMUNIDADES_EU = {'ES21': 'Euskadi', 'ES22': 'Nafarroa'}
PLATAFORMA_CA = {'ES51': 'la Plataforma de Serveis de Contractació Pública de Catalunya',
                 'ES52': 'la Plataforma de Contractació de la Generalitat Valenciana',
                 'ES53': 'la Plataforma de Contractació de les Illes Balears'}

MESES_CA = ['gen.', 'febr.', 'març', 'abr.', 'maig', 'juny', 'jul.', 'ag.', 'set.', 'oct.', 'nov.', 'des.']
MESES_CA_L = ['gener', 'febrer', 'març', 'abril', 'maig', 'juny', 'juliol', 'agost', 'setembre', 'octubre', 'novembre', 'desembre']


def ca_a(nombre):
    """«a Barcelona», «al Prat de Llobregat», «a l'Hospitalet», «a la Seu d'Urgell»."""
    for art, prep in (('El ', 'al '), ('Els ', 'als '), ('La ', 'a la '), ('Les ', 'a les '), ("L'", "a l'"), ('Es ', 'a es '), ('Sa ', 'a sa ')):
        if nombre.startswith(art):
            return prep + nombre[len(art):]
    return 'a ' + nombre


def ca_de(nombre):
    """«de Barcelona», «d'Alacant», «del Prat», «de l'Hospitalet»."""
    for art, prep in (('El ', 'del '), ('Els ', 'dels '), ('La ', 'de la '), ('Les ', 'de les '), ("L'", "de l'")):
        if nombre.startswith(art):
            return prep + nombre[len(art):]
    if nombre[:1].lower() in 'aeiouàèéíòóúh' and not nombre.lower().startswith(('hu', 'hi', 'io', 'iu', 'ua', 'ue', 'ui', 'uo')):
        return "d'" + nombre
    return 'de ' + nombre
