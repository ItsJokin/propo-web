# Catálogo de las páginas públicas: sectores (con sus códigos CPV) y provincias (con sus códigos NUTS).
# Los sectores son los mismos que usa la app (src/lib/discovery/match.ts del repositorio privado).

SECTORES = [
    # (id, slug, nombre, «de …» para los títulos, prefijos CPV, texto de presentación)
    ('catering', 'catering', 'Catering y restauración', 'de catering y restauración', ['553', '555', '554', '5510', '15894'],
     'Comedores escolares, cocinas de residencias y hospitales, cafeterías de edificios públicos y servicios de catering para actos. '
     'Suelen ser contratos de varios años en los que, además del precio, puntúan el menú, la procedencia de los productos y el plan de personal.'),
    ('limpieza', 'limpieza', 'Limpieza', 'de limpieza', ['909', '9092'],
     'Limpieza de edificios municipales, colegios, centros de salud y dependencias de la Administración. '
     'Son contratos con mucho peso de la mano de obra: antes de ofertar conviene revisar el convenio aplicable y la subrogación del personal.'),
    ('mantenimiento', 'mantenimiento-edificios', 'Mantenimiento de edificios', 'de mantenimiento de edificios', ['507', '5075', '5041', '508'],
     'Mantenimiento de instalaciones de climatización, ascensores, protección contra incendios y mantenimiento integral de edificios públicos. '
     'Se piden a menudo habilitaciones concretas y un tiempo de respuesta ante averías que puntúa.'),
    ('construccion', 'obras', 'Construcción y obras', 'de obras', ['45'],
     'Obras de urbanización, rehabilitación de edificios, pavimentación, redes de agua y obra civil de ayuntamientos, diputaciones y comunidades. '
     'A partir de 500.000 € se exige clasificación; por debajo basta con acreditar solvencia económica y técnica.'),
    ('it', 'tecnologia', 'Tecnología e IT', 'de tecnología e IT', ['72', '48', '302', '642'],
     'Desarrollo y mantenimiento de software, licencias, equipos informáticos, ciberseguridad y servicios en la nube para la Administración. '
     'Pesan mucho los criterios técnicos: metodología, equipo asignado y acuerdos de nivel de servicio.'),
    ('ingenieria', 'ingenieria', 'Ingeniería', 'de ingeniería', ['713', '712', '7135'],
     'Redacción de proyectos, dirección de obra, coordinación de seguridad y salud y asistencias técnicas. '
     'La experiencia del equipo y la propuesta técnica suelen decidir más que el precio.'),
    ('consultoria', 'consultoria', 'Consultoría', 'de consultoría', ['794', '7941', '7942', '751'],
     'Asistencias técnicas, estudios, planes estratégicos y apoyo a la gestión de organismos públicos. '
     'Se valora sobre todo la metodología y el perfil de las personas que harán el trabajo.'),
    ('seguridad', 'seguridad-vigilancia', 'Seguridad y vigilancia', 'de seguridad y vigilancia', ['7971', '7972', '5061'],
     'Vigilancia de edificios, control de accesos, auxiliares y mantenimiento de sistemas de seguridad. '
     'Requiere autorización como empresa de seguridad y cuidar el coste del convenio del sector al calcular la oferta.'),
    ('transporte', 'transporte', 'Transporte', 'de transporte', ['601', '6012', '6017', '6018'],
     'Transporte escolar, de viajeros, adaptado y de mercancías para administraciones y entes públicos. '
     'Se piden autorizaciones de transporte y, a menudo, antigüedad máxima de los vehículos.'),
    ('eventos', 'eventos', 'Eventos y comunicación', 'de eventos', ['7995', '6351'],
     'Organización de ferias, congresos, fiestas populares, actos institucionales y viajes. '
     'Puntúan la propuesta creativa, la experiencia en actos similares y la capacidad de respuesta.'),
    ('jardineria', 'jardineria', 'Jardinería y zonas verdes', 'de jardinería', ['773', '7731'],
     'Mantenimiento de parques, jardines, arbolado y zonas verdes municipales. '
     'Suelen ser contratos plurianuales con subrogación de personal y mejoras valoradas en horas o maquinaria.'),
    ('formacion', 'formacion', 'Formación', 'de formación', ['805', '804'],
     'Cursos para personal público, formación para el empleo y programas formativos de ayuntamientos y comunidades. '
     'Cuentan el programa, la experiencia del profesorado y los materiales.'),
    ('sanidad', 'sanidad', 'Sanidad y material médico', 'de sanidad y material médico', ['33', '851'],
     'Suministro de material sanitario, fungible, equipos médicos y servicios asistenciales para hospitales y centros de salud. '
     'Muchos contratos van por lotes: se puede optar solo a los lotes que encajan con tu catálogo.'),
    ('social', 'servicios-sociales', 'Servicios sociales', 'de servicios sociales', ['853'],
     'Ayuda a domicilio, centros de día, atención a personas mayores, menores y colectivos vulnerables. '
     'Tienen mucho peso los criterios sociales y de calidad, y a veces hay contratos reservados a entidades sociales.'),
    ('alimentacion', 'alimentacion', 'Suministro de alimentos', 'de suministro de alimentos', ['15', '031', '032', '033'],
     'Suministro de alimentos para comedores, hospitales, residencias, cuarteles y centros penitenciarios. '
     'Los lotes por familia de producto permiten presentarse a pymes y productores locales.'),
    ('oficina', 'mobiliario-oficina', 'Mobiliario y material de oficina', 'de mobiliario y material de oficina', ['39', '301', '22'],
     'Mobiliario, material de oficina, papelería, impresión y equipamiento para oficinas y centros públicos. '
     'El precio suele pesar mucho, pero también los plazos de entrega y la garantía.'),
    ('vehiculos', 'vehiculos-maquinaria', 'Vehículos y maquinaria', 'de vehículos y maquinaria', ['34', '42', '43', '16'],
     'Compra y renting de vehículos, maquinaria agrícola, de obra e industrial para administraciones y empresas públicas. '
     'Se valoran el precio, las prestaciones técnicas, el consumo y el servicio posventa.'),
    ('energia', 'energia', 'Energía y suministros', 'de energía', ['09', '65'],
     'Suministro de electricidad, gas, combustibles y agua para edificios y flotas públicas. '
     'Son contratos donde el precio manda y muchas veces se adjudican mediante acuerdos marco.'),
    ('residuos', 'residuos', 'Residuos y medio ambiente', 'de residuos y medio ambiente', ['905', '907', '9051'],
     'Recogida y tratamiento de residuos, limpieza viaria, puntos limpios y servicios ambientales. '
     'Contratos grandes y largos, con mucho peso de los medios materiales y el plan de trabajo.'),
    ('comunicacion', 'publicidad-marketing', 'Publicidad y marketing', 'de publicidad y marketing', ['793', '798'],
     'Campañas de publicidad institucional, diseño, comunicación, gestión de redes y estudios de mercado. '
     'Suele haber un briefing creativo que se valora con criterios sujetos a juicio de valor.'),
    ('juridico', 'servicios-juridicos-financieros', 'Servicios jurídicos y financieros', 'de servicios jurídicos y financieros', ['791', '792', '66'],
     'Asesoría jurídica, auditoría, seguros, servicios bancarios y defensa en juicio para organismos públicos. '
     'Se valoran la experiencia del equipo y la especialización en derecho público.'),
    ('laboratorio', 'laboratorio', 'Laboratorio e investigación', 'de laboratorio e investigación', ['38', '73'],
     'Equipos de laboratorio, instrumentación científica y servicios de I+D para universidades, hospitales y centros de investigación. '
     'Las especificaciones técnicas suelen ser muy concretas: léelas bien antes de decidir.'),
    ('textil', 'vestuario-textil', 'Vestuario y textil', 'de vestuario y textil', ['18', '191', '192', '194'],
     'Uniformes, ropa de trabajo, equipos de protección individual y textil para hospitales, policía y bomberos. '
     'Se piden muestras y fichas técnicas, y cuentan los plazos de entrega.'),
    ('alojamiento', 'alojamiento-hosteleria', 'Alojamiento y hostelería', 'de alojamiento y hostelería', ['551', '552'],
     'Alojamiento para programas públicos, albergues, gestión de instalaciones hosteleras y servicios de hospedaje. '
     'Se combinan criterios de precio, ubicación y calidad del servicio.'),
    ('cultura', 'cultura-deporte-ocio', 'Cultura, deporte y ocio', 'de cultura, deporte y ocio', ['92'],
     'Gestión de instalaciones deportivas, programación cultural, actividades de ocio, bibliotecas y museos. '
     'El proyecto de gestión y la programación propuesta suelen pesar tanto como el precio.'),
    ('electrico', 'material-electrico', 'Material eléctrico', 'de material eléctrico', ['31'],
     'Material eléctrico, alumbrado, cableado, luminarias y equipos para instalaciones públicas. '
     'El ahorro energético y las certificaciones de producto suelen puntuar.'),
    ('quimicos', 'productos-quimicos', 'Productos químicos y gases', 'de productos químicos y gases', ['24'],
     'Reactivos, productos químicos, gases medicinales e industriales y productos para tratamiento de aguas. '
     'Se exigen fichas de seguridad y, a menudo, homologaciones concretas.'),
    ('telecom', 'telecomunicaciones', 'Telecomunicaciones', 'de telecomunicaciones', ['322', '323', '324', '642', '3241', '45314'],
     'Telefonía, redes de datos, fibra, radiocomunicaciones e instalaciones de telecomunicación. '
     'Pesan la cobertura, los acuerdos de nivel de servicio y la migración desde el proveedor anterior.'),
    ('materiales', 'materiales-construccion', 'Materiales de construcción', 'de materiales de construcción', ['44', '141', '142'],
     'Suministro de áridos, hormigón, aglomerado, prefabricados, tuberías y material de construcción para brigadas municipales. '
     'Contratos de suministro donde el precio unitario y la cercanía cuentan mucho.'),
    ('alquiler', 'alquiler-maquinaria', 'Alquiler de maquinaria y grúas con operador', 'de alquiler de maquinaria', ['455', '4551', '43'],
     'Alquiler de maquinaria de obra, grúas y equipos con operador para ayuntamientos y obras públicas. '
     'Se suele adjudicar por precio hora y disponibilidad.'),
    ('reparacion', 'reparacion-equipos', 'Reparación y mantenimiento de equipos', 'de reparación y mantenimiento de equipos', ['50'],
     'Reparación y mantenimiento de vehículos, maquinaria, equipos electromédicos, informáticos e industriales. '
     'Se valoran el tiempo de respuesta, la disponibilidad de repuestos y la cualificación técnica.'),
]

COMUNIDADES = {
    'ES11': 'Galicia', 'ES12': 'Asturias', 'ES13': 'Cantabria', 'ES21': 'País Vasco', 'ES22': 'Navarra', 'ES23': 'La Rioja',
    'ES24': 'Aragón', 'ES30': 'Comunidad de Madrid', 'ES41': 'Castilla y León', 'ES42': 'Castilla-La Mancha', 'ES43': 'Extremadura',
    'ES51': 'Cataluña', 'ES52': 'Comunidad Valenciana', 'ES53': 'Illes Balears', 'ES61': 'Andalucía', 'ES62': 'Región de Murcia',
    'ES63': 'Ceuta', 'ES64': 'Melilla', 'ES70': 'Canarias',
}

PROVINCIAS = [
    # (nombre, comunidad, códigos NUTS)
    ('A Coruña', 'ES11', ['ES111']), ('Lugo', 'ES11', ['ES112']), ('Ourense', 'ES11', ['ES113']), ('Pontevedra', 'ES11', ['ES114']),
    ('Asturias', 'ES12', ['ES12']), ('Cantabria', 'ES13', ['ES13']),
    ('Álava', 'ES21', ['ES211']), ('Gipuzkoa', 'ES21', ['ES212']), ('Bizkaia', 'ES21', ['ES213']),
    ('Navarra', 'ES22', ['ES22']), ('La Rioja', 'ES23', ['ES23']),
    ('Huesca', 'ES24', ['ES241']), ('Teruel', 'ES24', ['ES242']), ('Zaragoza', 'ES24', ['ES243']),
    ('Madrid', 'ES30', ['ES30']),
    ('Ávila', 'ES41', ['ES411']), ('Burgos', 'ES41', ['ES412']), ('León', 'ES41', ['ES413']), ('Palencia', 'ES41', ['ES414']),
    ('Salamanca', 'ES41', ['ES415']), ('Segovia', 'ES41', ['ES416']), ('Soria', 'ES41', ['ES417']), ('Valladolid', 'ES41', ['ES418']),
    ('Zamora', 'ES41', ['ES419']),
    ('Albacete', 'ES42', ['ES421']), ('Ciudad Real', 'ES42', ['ES422']), ('Cuenca', 'ES42', ['ES423']), ('Guadalajara', 'ES42', ['ES424']),
    ('Toledo', 'ES42', ['ES425']),
    ('Badajoz', 'ES43', ['ES431']), ('Cáceres', 'ES43', ['ES432']),
    ('Barcelona', 'ES51', ['ES511']), ('Girona', 'ES51', ['ES512']), ('Lleida', 'ES51', ['ES513']), ('Tarragona', 'ES51', ['ES514']),
    ('Alicante', 'ES52', ['ES521']), ('Castellón', 'ES52', ['ES522']), ('Valencia', 'ES52', ['ES523']),
    ('Mallorca', 'ES53', ['ES532']), ('Menorca', 'ES53', ['ES533']), ('Ibiza y Formentera', 'ES53', ['ES531']),
    ('Almería', 'ES61', ['ES611']), ('Cádiz', 'ES61', ['ES612']), ('Córdoba', 'ES61', ['ES613']), ('Granada', 'ES61', ['ES614']),
    ('Huelva', 'ES61', ['ES615']), ('Jaén', 'ES61', ['ES616']), ('Málaga', 'ES61', ['ES617']), ('Sevilla', 'ES61', ['ES618']),
    ('Murcia', 'ES62', ['ES62']), ('Ceuta', 'ES63', ['ES63']), ('Melilla', 'ES64', ['ES64']),
    ('Las Palmas', 'ES70', ['ES704', 'ES705', 'ES708']), ('Santa Cruz de Tenerife', 'ES70', ['ES703', 'ES706', 'ES707', 'ES709']),
]
