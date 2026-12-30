"""Siembra una clínica ficticia completa, para demos y para pruebas.

Por qué existe
──────────────
Hasta ahora la única base era la de producción, con los clientes reales de
Veterinaria Los Pinos. Eso trae dos problemas concretos:

1. Grabar un video de venta contra esa base mostraría nombres, DNIs y
   teléfonos de personas reales. No se puede publicar.
2. La suite de pruebas escribe ahí, y varias veces dejó inventario y ventas
   inventadas en el sistema de la clínica.

Esta base resuelve las dos cosas. Los datos son evidentemente ficticios pero
se ven verosímiles en pantalla: la idea es que un video de demostración
muestre una clínica con movimiento —turnos del día, ventas de la semana,
historias con tratamientos— y no formularios vacíos.

Uso
───
    cd backend
    # crear/rellenar la base de demo (borra lo que hubiera antes)
    .venv/Scripts/python.exe scripts/sembrar_demo.py --url "postgresql+psycopg://.../vet_demo"

    # o tomando DEMO_DATABASE_URL del entorno
    .venv/Scripts/python.exe scripts/sembrar_demo.py

Después, para levantar el backend contra la demo:
    set DATABASE_URL=<url de la demo>   (Windows: $env:DATABASE_URL=...)
    .venv/Scripts/python.exe -m uvicorn main:app --port 8000

Cuentas que deja creadas:  demo_admin / demo1234   (recepción)
                           demo_vet   / demo1234   (veterinario)

Paciente para enseñar en vivo: «Rocco», de Lucía Ramírez. Es alérgico a la
penicilina y tiene un tratamiento en curso, así que las alertas de la receta
se ven sin preparar nada.
"""
import argparse
import os
import random
import sys
from datetime import datetime, time, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

# Semilla fija: la misma corrida produce los mismos datos, así un video que se
# regraba no cambia de nombres ni de importes entre tomas.
random.seed(20260801)

NOMBRES = [
    "Lucía Ramírez", "Andrés Castillo", "Valeria Ponce", "Diego Salazar",
    "Camila Vargas", "Joaquín Medina", "Renata Ocampo", "Bruno Herrera",
    "Sofía Delgado", "Martín Quiroga", "Elena Ríos", "Tomás Bustamante",
    "Paula Miranda", "Ignacio Fuentes", "Daniela Cordero", "Emilio Paredes",
    "Antonia Vega", "Rodrigo Almeyda", "Isabel Nieto", "Facundo Rivas",
    "Milagros Huamán", "César Palomino", "Fiorella Zegarra", "Óscar Quispe",
    "Mariana Lazo", "Renzo Chávez", "Ximena Aguirre", "Gonzalo Tello",
    "Carmen Yupanqui", "Luis Arévalo", "Gabriela Sotelo", "Percy Mamani",
]

# (nombre, raza, peso de adulto en kg)
MASCOTAS_PERRO = [
    ("Nube", "Shih Tzu", 6.2), ("Kira", "Schnauzer", 8.4), ("Simón", "Beagle", 12.5),
    ("Maple", "Golden Retriever", 29.0), ("Tobi", "Mestizo", 14.3), ("Olivia", "French Poodle", 5.8),
    ("Bruno", "Labrador Retriever", 31.5), ("Frida", "Chihuahua", 2.9), ("Copito", "Bichón Maltés", 4.6),
    ("Zeus", "Pastor Alemán", 33.0), ("Lola", "Cocker Spaniel Inglés", 12.8), ("Thor", "Bóxer", 28.0),
    ("Canela", "Mestizo", 11.0), ("Rex", "Rottweiler", 40.0), ("Princesa", "Yorkshire Terrier", 3.2),
    ("Max", "Beagle", 13.1), ("Luna", "Mestizo", 17.5), ("Chispa", "Jack Russell Terrier", 6.9),
    ("Bobby", "Pug", 8.1), ("Akira", "Husky Siberiano", 23.0), ("Coco", "French Poodle", 6.4),
    ("Balto", "Mestizo", 20.2), ("Mía", "Shih Tzu", 5.5), ("Duque", "Labrador Retriever", 30.4),
]
MASCOTAS_GATO = [
    ("Miso", "Común europeo", 4.3), ("Pelusa", "Persa", 4.0), ("Ítalo", "Siamés", 3.9),
    ("Nala", "Común europeo", 3.6), ("Salem", "Común europeo", 5.0), ("Cleo", "Siamés", 3.4),
    ("Oreo", "Común europeo", 4.7), ("Michi", "Mestizo", 4.1), ("Simba", "Angora", 4.9),
    ("Kitty", "Persa", 3.7), ("Félix", "Común europeo", 5.2), ("Gris", "Mestizo", 4.4),
]

PRODUCTOS = [
    # (nombre, categoría, precio, stock, mínimo, vence_en_días)
    ("MELOXIVET 4MG x 10 TAB",        "medicamento", 28.00, 24, 5,  400),
    ("HEPATINE frasco 30 ml",         "medicamento", 45.00, 12, 3,  180),
    ("HISTAPROV jarabe 60 ml",        "medicamento", 38.50,  9, 3,   25),  # por vencer
    ("Gotas óticas 15 ml",            "medicamento", 36.00, 13, 3,  240),
    ("Amoxicilina 500 mg x 20 TAB",   "medicamento", 32.00, 18, 5,  520),
    ("Metronidazol 250 mg x 30 TAB",  "medicamento", 26.00,  4, 6,  300),  # stock bajo
    ("Bravecto 10-20 kg",             "medicamento", 165.00, 8, 2,  600),
    ("Nobivac Puppy DP",              "medicamento", 55.00, 15, 4,   90),
    ("Alimento Premium Adulto 3 kg",  "comida",      118.00, 11, 3, None),
    ("Alimento Gatitos 1.5 kg",       "comida",       72.00,  7, 3, None),
    ("Collar antipulgas mediano",     "accesorio",    39.00, 20, 5, None),
    ("Correa retráctil 5 m",          "accesorio",    54.00,  6, 3, None),
    ("Shampoo medicado 250 ml",       "accesorio",    31.00, 14, 4, None),
]

SERVICIOS = [
    ("Consulta general", "Evaluación clínica completa", 60.00, False),
    ("Consulta de urgencia", "Atención fuera de horario", 110.00, False),
    ("Vacunación", "Aplicación de vacuna (no incluye el biológico)", 35.00, False),
    ("Desparasitación", "Antiparasitario interno o externo", 40.00, False),
    ("Baño y corte", "Estética según tamaño", 55.00, False),
    ("Cirugía", "Monto según procedimiento", None, True),
    ("Radiografía", "Una placa", 90.00, False),
]

# Cada caso va completo —motivo, hallazgo, diagnóstico y tratamiento— para que una
# historia elegida al azar durante la demo tenga sentido clínico. Son ficticios:
# no sirven de referencia de dosis.
# (tipo, motivo, detalle, sistema examinado, hallazgo, diagnóstico, [(producto, dosis, vía, horas, días)], indicaciones, temperatura)
CASOS = [
    ("urgencia", "Vómitos desde ayer", "Comió restos de una parrilla. Vomitó cuatro veces y está decaído.",
     "digestivo", "Dolor leve a la palpación abdominal", "Gastroenteritis por indiscreción alimentaria",
     [("Metronidazol 250 mg x 30 TAB", "1/2 tableta", "Oral", 12, 5)],
     "Dieta blanda por tres días y agua en poca cantidad, varias veces. Volver si sigue vomitando.", 39.3),
    ("control", "Se rasca mucho y se le cae el pelo", "Empezó hace dos semanas, sobre todo en abdomen y axilas.",
     "tegumentario", "Eritema en abdomen, sin costras", "Dermatitis alérgica",
     [("HISTAPROV jarabe 60 ml", "3 ml", "Oral", 12, 10)],
     "Baño con shampoo medicado una vez por semana. Revisar pulgas en casa.", 38.6),
    ("control", "Cojea de la pata trasera", "Cojera después de jugar en el parque. Apoya, pero con molestia.",
     "musculoesqueletico", "Dolor al extender la rodilla derecha, sin inestabilidad", "Esguince leve de rodilla",
     [("MELOXIVET 4MG x 10 TAB", "1/2 tableta", "Oral", 24, 5)],
     "Reposo dos semanas, paseos cortos con correa. Dar la tableta con comida.", 38.5),
    ("control", "Sacude la cabeza y le huele la oreja", "Se rasca la oreja izquierda desde hace una semana.",
     "oidos", "Canal auditivo izquierdo enrojecido, con cerumen oscuro", "Otitis externa",
     [("Gotas óticas 15 ml", "4 gotas", "Ótica", 12, 10)],
     "Limpiar la oreja antes de aplicar las gotas. Control en diez días.", 38.7),
    ("urgencia", "Herida en la pata delantera", "Se cortó con un vidrio. Sangró poco.",
     "tegumentario", "Herida de 2 cm en almohadilla, bordes limpios", "Herida cortante superficial",
     [("Amoxicilina 500 mg x 20 TAB", "1/2 tableta", "Oral", 12, 7)],
     "Limpiar una vez al día y usar collar isabelino. Retiro de puntos en diez días.", 38.8),
    ("control", "Control de peso", "Come dos veces al día y recibe premios de toda la familia.",
     "digestivo", "Abdomen depresible, sin dolor", "Sobrepeso", [],
     "Medir la ración y quitar los premios de mesa. Pesarlo otra vez en un mes.", 38.4),
    ("control", "Chequeo general", "Sin molestias. El dueño quiere una revisión anual.",
     "cardiovascular", "Ritmo regular, sin soplos", "Clínicamente sano", [],
     "Seguir con la misma alimentación. Próximo chequeo en un año.", 38.4),
]


def _tel():
    return "9" + "".join(str(random.randint(0, 9)) for _ in range(8))


def _dni():
    return str(random.randint(10_000_000, 79_999_999))


def sembrar(url: str) -> None:
    # La URL se fija ANTES de importar los módulos que crean el engine: si no,
    # se conectarían a la base del .env, que es producción.
    os.environ["DATABASE_URL"] = url

    from alembic import command
    from alembic.config import Config

    raiz = Path(__file__).resolve().parents[1]
    cfg = Config(str(raiz / "alembic.ini"))
    cfg.set_main_option("script_location", str(raiz / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url)
    print("[demo] Aplicando migraciones…")
    command.upgrade(cfg, "head")

    from sqlalchemy import text
    from core.security import hash_password
    from database import SessionLocal
    from models import (
        Asistencia, Cita, Cliente, ConfiguracionClinica, HistoriaClinica,
        MovimientoInventario, Paciente, Producto, Receta, RegistroClinico, Servicio,
        Usuario, Venta, VentaItem,
    )
    from core.tiempo import PERU_TZ, hoy_peru
    from services.recetas import contenido
    from services.tratamientos import sincronizar_desde_historia

    def momento(dia, hora, minuto=0):
        return datetime.combine(dia, time(hora, minuto)).replace(tzinfo=PERU_TZ)

    db = SessionLocal()
    try:
        print("[demo] Vaciando la base de demo…")
        # Orden por dependencias. Se usa TRUNCATE ... CASCADE para no pelear
        # con el orden exacto de las claves foráneas.
        db.execute(text(
            "TRUNCATE venta_items, ventas, movimientos_inventario, productos, "
            "servicios, recetas, historias_clinicas, citas, asistencias, "
            "documentos_paciente, registros_clinicos, pacientes, clientes, "
            "usuarios, configuracion_clinica, cierres_caja, actividades, "
            "errores, vacunas_avisadas RESTART IDENTITY CASCADE"
        ))
        db.commit()

        # ── Clínica ─────────────────────────────────────────────────────────
        db.add(ConfiguracionClinica(
            id=1,
            nombre="Veterinaria Demo",
            ruc="20512345678",
            direccion="Av. Siempre Viva 742, Lima",
            telefono="(01) 555-0142",
            email="contacto@veterinariademo.pe",
            pie_comprobante="Gracias por confiar en nosotros",
        ))

        # ── Personal ────────────────────────────────────────────────────────
        recepcion = Usuario(usuario="demo_admin", nombre="Carla Espinoza",
                            password_hash=hash_password("demo1234"),
                            rol="recepcionista", activo=True,
                            dni=_dni(), telefono=_tel())
        vets = [
            Usuario(usuario="demo_vet", nombre="Dra. Paula Arrieta",
                    password_hash=hash_password("demo1234"), rol="veterinario",
                    activo=True, dni=_dni(), telefono=_tel(),
                    especialidad="Medicina interna", hora_entrada="08:00",
                    dias_laborales="lun,mar,mie,jue,vie"),
            Usuario(usuario="demo_vet2", nombre="Dr. Hugo Belmonte",
                    password_hash=hash_password("demo1234"), rol="veterinario",
                    activo=True, dni=_dni(), telefono=_tel(),
                    especialidad="Cirugía", hora_entrada="10:00",
                    dias_laborales="lun,mie,vie,sab"),
            Usuario(usuario="demo_vet3", nombre="Dra. Inés Montalvo",
                    password_hash=hash_password("demo1234"), rol="veterinario",
                    activo=True, dni=_dni(), telefono=_tel(),
                    especialidad="Felinos", hora_entrada="09:00",
                    dias_laborales="mar,jue,vie,sab"),
        ]
        db.add(recepcion)
        for v in vets:
            db.add(v)
        db.flush()

        # ── Catálogo ────────────────────────────────────────────────────────
        hoy = hoy_peru()
        ahora = datetime.now(PERU_TZ)
        prefijos = {"comida": "COM", "accesorio": "ACC", "medicamento": "MED"}
        contador = {k: 0 for k in prefijos}
        productos = []
        for nombre, cat, precio, stock, minimo, vence in PRODUCTOS:
            contador[cat] += 1
            p = Producto(
                codigo=f"{prefijos[cat]}-{contador[cat]:04d}",
                nombre=nombre, categoria=cat, precio=precio, stock=stock,
                stock_minimo=minimo, activo=True,
                proveedor=random.choice(["MedVet S.A.", "Distribuidora Andina",
                                         "PetSupply Perú"]),
                unidad=("caja" if "TAB" in nombre else "bolsa" if cat == "comida"
                        else "frasco" if " ml" in nombre else "unidad"),
                fecha_vencimiento=(hoy + timedelta(days=vence)) if vence else None,
                lote=f"L-{random.randint(1000, 9999)}" if vence else None,
            )
            db.add(p)
            productos.append(p)

        servicios = []
        for nombre, desc, precio, variable in SERVICIOS:
            s = Servicio(nombre=nombre, descripcion=desc, precio=precio,
                         precio_variable=variable, activo=True)
            db.add(s)
            servicios.append(s)
        db.flush()

        por_nombre = {p.nombre: p for p in productos}

        # ── Clientes y mascotas ─────────────────────────────────────────────
        pool = ([(n, r, "Canino", k) for n, r, k in MASCOTAS_PERRO] +
                [(n, r, "Felino", k) for n, r, k in MASCOTAS_GATO])
        random.shuffle(pool)
        # Rocco va primero a propósito: es el paciente de la demostración.
        pool.insert(0, ("Rocco", "Bulldog Francés", "Canino", 12.6))

        pacientes, peso_base = [], {}
        for i, nombre in enumerate(NOMBRES):
            c = Cliente(nombre=nombre, dni=_dni(), telefono=_tel(),
                        direccion=f"Calle {random.randint(1, 40)} N° {random.randint(100, 899)}, Lima")
            db.add(c)
            db.flush()
            for _ in range(2 if i % 6 == 5 else 1):     # algunos dueños tienen dos mascotas
                nom, raza, especie, kilos = pool[len(pacientes) % len(pool)]
                edad = random.randint(1, 12)
                p = Paciente(
                    cliente_id=c.id, nombre=nom, especie=especie, raza=raza,
                    sexo="hembra" if nom.endswith("a") else "macho", edad=edad,
                    fecha_nacimiento=hoy - timedelta(days=edad * 365 + random.randint(5, 300)),
                    esterilizado=random.choice([True, False]),
                    color=random.choice(["Blanco", "Negro", "Marrón", "Atigrado", "Crema"]),
                    alergias=random.choice([None, None, None, None, "Pollo", "Polen"]),
                    registrado_por="demo_admin",
                    creado_en=momento(hoy - timedelta(days=random.randint(1, 200)), 10),
                )
                db.add(p)
                db.flush()
                pacientes.append(p)
                peso_base[p.id] = kilos
        rocco = pacientes[0]
        rocco.sexo, rocco.edad, rocco.color = "macho", 6, "Atigrado"
        rocco.fecha_nacimiento = hoy - timedelta(days=6 * 365 + 90)
        rocco.alergias = "Penicilina"
        rocco.condiciones_cronicas = "Piel sensible"

        # ── Historias clínicas ──────────────────────────────────────────────
        def atender(pac, dias_atras, caso, vet, vacuna=None, peso=None, hora=None):
            tipo, motivo, detalle, sistema, hallazgo, diagnostico, meds, indicaciones, temp = caso
            dia = hoy - timedelta(days=dias_atras)
            gato = pac.especie == "Felino"
            items = [{
                "medicamento": med, "producto_id": por_nombre[med].id, "dosis": dosis, "via": via,
                "frecuencia": f"cada {horas} horas", "duracion_dias": dias,
                "frecuencia_valor": horas, "frecuencia_unidad": "horas",
                "duracion_valor": dias, "duracion_unidad": "días",
            } for med, dosis, via, horas, dias in meds]
            # El peso se mueve poco y hacia arriba, como en un paciente de verdad.
            kilos = peso or round(peso_base[pac.id] * (1 - dias_atras / 4000 + random.uniform(-.015, .015)), 1)
            h = HistoriaClinica(
                paciente_id=pac.id, veterinario_id=vet.id, firmado_por=vet.nombre,
                fecha=momento(dia, hora or random.randint(9, 17), random.choice([0, 15, 30, 45])),
                tipo_consulta=tipo, motivo_consulta=motivo, detalle=detalle,
                peso_kg=kilos, temperatura_c=round(temp + random.uniform(-.1, .1), 1),
                frecuencia_cardiaca=random.randint(150, 200) if gato else random.randint(80, 125),
                frecuencia_respiratoria=random.randint(20, 32), mucosas="rosadas", tllc="normal",
                hidratacion_estado="normal", estado_sensorio="alerta", pulso="fuerte",
                examen_particular={sistema: {"estado": "normal" if meds == [] else "alterado", "detalle": hallazgo}} if hallazgo else None,
                diagnostico_presuntivo=diagnostico, tratamiento_items=items,
                vacunas_items=[vacuna] if vacuna else None, indicaciones=indicaciones,
                pronostico="favorable",
            )
            h.creado_en = h.fecha      # se registró en el momento, no el día de la siembra
            db.add(h)
            db.flush()
            sincronizar_desde_historia(db, h)
            if h.fecha < pac.creado_en:
                pac.creado_en = h.fecha      # nadie es atendido antes de estar registrado
            if items:      # igual que al guardar una consulta de verdad
                db.add(Receta(paciente_id=pac.id, veterinario_id=vet.id, firmado_por=vet.nombre,
                              historia_id=h.id, **contenido(h)))
            return h

        def vacunar(pac, dias_atras, nombre, vet, **extra):
            dia = hoy - timedelta(days=dias_atras)
            atender(pac, dias_atras, ("vacunacion", f"Vacuna {nombre}", "Llega sano para su vacuna anual.",
                                      None, None, "Clínicamente sano", [],
                                      "Es normal que hoy esté más tranquilo. Sin baño por una semana.", 38.5),
                    vet, vacuna={"vacuna": nombre, "lote": f"V-{random.randint(1000, 9999)}",
                                 "proxima_dosis": (dia + timedelta(days=365)).isoformat()}, **extra)

        # Rocco: un año de historia que se puede contar en un minuto.
        vomito, piel, cojera, oido, herida, sobrepeso, chequeo = CASOS
        vacunar(rocco, 372, "Antirrábica", vets[0], peso=11.4)       # ya venció: toca llamar
        vacunar(rocco, 350, "Quíntuple", vets[0], peso=11.6)         # vence en dos semanas
        atender(rocco, 210, chequeo, vets[0], peso=12.0)
        atender(rocco, 95, piel, vets[2], peso=12.7)
        atender(rocco, 40, sobrepeso, vets[0], peso=13.6)
        atender(rocco, 2, vomito, vets[0], peso=13.2)                # tratamiento en curso

        otros = pacientes[1:]
        for pac in otros:
            nombre = "Antirrábica" if pac.especie == "Canino" else "Triple felina"
            if random.random() < .75:
                vacunar(pac, random.randint(60, 395), nombre, random.choice(vets))
        perros = [p for p in otros if p.especie == "Canino"]
        for dias_atras in range(185, 0, -1):
            if (hoy - timedelta(days=dias_atras)).weekday() == 6:
                continue
            # Más movimiento en las dos últimas semanas, que es lo que enseña la portada.
            for _ in range(random.choice([2, 3, 4] if dias_atras < 12 else [0, 1, 1, 2])):
                caso = random.choice(CASOS)
                # El antiinflamatorio de este caso es de perro: no se le pone a un gato.
                atender(random.choice(perros if caso is cojera else otros), dias_atras, caso, random.choice(vets))

        for pac in random.sample(pacientes, 20):
            dia = hoy - timedelta(days=random.randint(5, 105))
            db.add(RegistroClinico(paciente_id=pac.id, tipo="antiparasitario", fecha=dia,
                                   producto="Bravecto 10-20 kg" if pac.especie == "Canino" else "Pipeta para gato",
                                   validez_dias=90, proxima_fecha=dia + timedelta(days=90),
                                   registrado_por="demo_vet"))

        # ── Turnos ──────────────────────────────────────────────────────────
        def turno(pac, dia, hora, minuto, vet, motivo, estado):
            inicio = momento(dia, hora, minuto)
            db.add(Cita(paciente_id=pac.id, fecha_hora=inicio, fecha_fin=inicio + timedelta(minutes=30),
                        veterinario_id=vet.id, motivo=motivo, estado=estado, creado_por="demo_admin",
                        creado_en=min(inicio, ahora) - timedelta(days=random.randint(1, 6))))

        for dia in range(-45, 9):
            fecha = hoy + timedelta(days=dia)
            if fecha.weekday() == 6 and dia:
                continue
            # Horas y mascotas sin repetir en el día: nadie está en dos sitios a la vez.
            huecos = random.sample([(h, m) for h in range(9, 18) for m in (0, 30) if (h, m) != (16, 0)],
                                   7 if dia == 0 else random.randint(3, 6))
            for (hora, minuto), pac in zip(sorted(huecos), random.sample(otros, len(huecos))):
                if momento(fecha, hora, minuto) < ahora:
                    estado = "atendida" if random.random() < .92 else "cancelada"
                else:
                    estado = random.choice(["pendiente", "confirmada", "confirmada"])
                turno(pac, fecha, hora, minuto, random.choice(vets),
                      random.choice(["Control", "Vacunación", "Consulta general", "Desparasitación"]), estado)
        turno(rocco, hoy, 16, 0, vets[0], "Control de gastroenteritis",
              "confirmada" if momento(hoy, 16) > ahora else "atendida")

        # ── Asistencia del último mes ───────────────────────────────────────
        letras = ["lun", "mar", "mie", "jue", "vie", "sab", "dom"]
        for dias_atras in range(30, -1, -1):
            dia = hoy - timedelta(days=dias_atras)
            for u in [recepcion, *vets]:
                if letras[dia.weekday()] not in (u.dias_laborales or "lun,mar,mie,jue,vie,sab"):
                    continue
                entrada = momento(dia, int((u.hora_entrada or "08:00")[:2])) + timedelta(minutes=random.randint(-12, 14))
                if entrada > ahora:
                    continue
                salida = entrada + timedelta(hours=8, minutes=random.randint(0, 25))
                db.add(Asistencia(usuario_id=u.id, fecha=dia, hora_ingreso=entrada,
                                  hora_salida=salida if salida < ahora else None, registrado_por="demo_admin"))

        # ── Ventas de seis meses ────────────────────────────────────────────
        # Seis meses y no dos semanas: así el reporte de 90 días tiene con qué compararse.
        clientes = db.query(Cliente).all()
        fijos = [x for x in servicios if not x.precio_variable]
        planes, vendido = [], {p.id: 0 for p in productos}
        for dias_atras in range(185, -1, -1):
            dia = hoy - timedelta(days=dias_atras)
            if dia.weekday() == 6 and dias_atras:
                continue
            cuantas = random.randint(2, 4) + (dia.weekday() == 5) + (dias_atras < 60) + (dias_atras < 25)
            for _ in range(cuantas):
                cuando = momento(dia, random.randint(9, 18), random.choice([5, 20, 35, 50]))
                if cuando > ahora:
                    continue
                lineas = []
                for x in random.sample(productos + fijos * 2, random.randint(1, 3)):
                    es_producto = isinstance(x, Producto)
                    if any(x is y for y, _c in lineas):
                        continue
                    cant = random.choice([1, 1, 1, 2]) if es_producto else 1
                    lineas.append((x, cant))
                    if es_producto:
                        vendido[x.id] += cant
                planes.append((cuando, lineas))
        planes.sort(key=lambda p: p[0])

        # El inventario cuadra: entró lo vendido más lo que queda en el estante.
        saldo = {}
        inicio_inventario = momento(hoy - timedelta(days=190), 9)
        for p in productos:
            saldo[p.id] = p.stock + vendido[p.id]
            db.add(MovimientoInventario(producto_id=p.id, tipo="entrada", cantidad=saldo[p.id],
                                        stock_resultante=saldo[p.id], motivo="Stock inicial",
                                        fecha=inicio_inventario))
        for cuando, lineas in planes:
            venta = Venta(cliente_id=random.choice(clientes).id, fecha=cuando, descuento_pct=0,
                          total=sum(float(x.precio) * c for x, c in lineas),
                          metodo_pago=random.choice(["efectivo", "efectivo", "tarjeta", "yape", "yape", "plin"]))
            db.add(venta)
            db.flush()
            for x, cant in lineas:
                es_producto = isinstance(x, Producto)
                db.add(VentaItem(venta_id=venta.id, descripcion=x.nombre, cantidad=cant, precio_unitario=x.precio,
                                 **({"producto_id": x.id} if es_producto else {"servicio_id": x.id})))
                if es_producto:
                    saldo[x.id] -= cant
                    db.add(MovimientoInventario(producto_id=x.id, tipo="salida", cantidad=-cant,
                                                stock_resultante=saldo[x.id], motivo="Venta de producto",
                                                referencia=f"Venta B-{venta.id:06d}", fecha=cuando))

        db.commit()

        # ── Resumen ─────────────────────────────────────────────────────────
        def n(tabla):
            return db.execute(text(f"SELECT count(*) FROM {tabla}")).scalar()

        print("\n[demo] Clínica ficticia lista:")
        for tabla, etiqueta in [
            ("clientes", "clientes"), ("pacientes", "mascotas"),
            ("historias_clinicas", "historias"), ("citas", "turnos"),
            ("tratamientos", "tratamientos"), ("productos", "productos"), ("servicios", "servicios"),
            ("ventas", "ventas"), ("usuarios", "usuarios"),
        ]:
            print(f"    {etiqueta:<12} {n(tabla)}")
        print("\n    Acceso:  demo_admin / demo1234   (recepción)")
        print("             demo_vet   / demo1234   (veterinario)")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--url", help="URL de la base de demo (o DEMO_DATABASE_URL)")
    args = ap.parse_args()

    url = args.url or os.environ.get("DEMO_DATABASE_URL")
    if not url:
        print("ERROR: falta la URL de la base de demo.\n"
              "       Pásala con --url o define DEMO_DATABASE_URL.\n"
              "       NUNCA apuntes esto a la base de producción: la vacía entera.")
        return 1

    # Salvaguarda: esta base se TRUNCA completa. Un descuido acá borraría la
    # clínica real, así que se exige que el nombre diga que es de demostración.
    nombre_base = url.rstrip("/").rsplit("/", 1)[-1].split("?")[0]
    if "demo" not in nombre_base.lower() and "test" not in nombre_base.lower():
        print(f"ERROR: la base se llama '{nombre_base}'.\n"
              "       Este script BORRA todo lo que haya. Por seguridad solo\n"
              "       acepta bases con 'demo' o 'test' en el nombre.")
        return 1

    sembrar(url)
    return 0


if __name__ == "__main__":
    sys.exit(main())
