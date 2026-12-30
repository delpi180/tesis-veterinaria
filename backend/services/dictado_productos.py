"""Entender una lista de productos dicha en voz alta, sin IA.

Sirve para dos cosas:
- Inventario: «llegaron veinte cajas de amoxicilina a tres soles». Es el respaldo cuando
  OpenAI no está disponible.
- Ventas: «una consulta general y dos bravecto de 15 kilos, paga con Yape». Aquí se usa
  siempre: todo lo que se puede vender ya está en el catálogo, así que basta con
  reconocerlo, y el precio sale de la base de datos, nunca del dictado.

Si algo puede ser dos productos distintos, no se decide a ciegas: se devuelven las opciones.
"""
import re
from difflib import SequenceMatcher

from services.extractor_respaldo import _en_cifras
from services.historia_extractor import _quitar_tildes

_UNIDAD = (r"cajas?|frascos?|pipetas?|bolsas?|tabletas?|unidad(?:es)?|sacos?|latas?|sobres?|ampollas?|"
           r"paquetes?|blisters?|botellas?|tarros?|piezas?|jeringas?")
_MEDIDA = r"(?:kg|kgs|kilos?|gramos?|gr|g|mg|miligramos?|ml|mililitros?|litros?|l|lb|libras?|cm|metros?|m|meses|anos)\b"
_IGUAL = {"kilo": "kg", "kilos": "kg", "kgs": "kg", "kg": "kg", "miligramo": "mg", "miligramos": "mg",
          "gramo": "g", "gramos": "g", "gr": "g", "mililitro": "ml", "mililitros": "ml",
          "litro": "l", "litros": "l", "tab": "tableta", "tabs": "tableta", "metro": "m", "metros": "m"}
_VACIAS = set("""de del la el los las un una uno unos unas y a al en con por para que se me le lo son es
cada producto productos nuevo nueva nuevos agrega agregar agregame anade ponle pon ponme registra registrar llego
llegaron llega recibimos recibi compre compramos primer primero segundo siguiente otro otra otros otras ademas
tambien luego mas marca vende vender vendo cobra cobrar cobrame cobrale lleva llevo dame quiero venta cuenta
servicio total soles sol precio stock cantidad tenemos hay hoy cliente comprado""".split())


def _raiz(p: str) -> str:
    p = _IGUAL.get(p, p)
    if len(p) > 4 and p.endswith("es"):
        return p[:-2]
    return p[:-1] if len(p) > 3 and p.endswith("s") else p


def _palabras(texto: str) -> list[str]:
    t = re.sub(r"(\d)([a-z])", r"\1 \2", _quitar_tildes(texto))      # «500mg» → «500 mg»
    return [_raiz(p) for p in re.findall(r"\d+(?:\.\d+)?|[a-z]+", t) if p not in _VACIAS]


def _parecido(a: str, b: str) -> float:
    if a == b:
        return 1.0
    if a[0].isdigit() or b[0].isdigit() or min(len(a), len(b)) < 4:
        return 0.0
    if a[:5] == b[:5] and min(len(a), len(b)) >= 5:
        return 0.88                                                  # «vacuna» / «vacunacion»
    r = SequenceMatcher(None, a, b).ratio()
    return r if r >= 0.8 else 0.0                                    # «brabecto» / «bravecto»


def buscar(nombre: str, catalogo: list, minimo: float = 0.5) -> list:
    """Los artículos del catálogo que encajan con lo dictado, del mejor al peor.

    Devuelve uno solo cuando es claro, varios cuando de verdad hay duda y ninguno
    si nada se parece lo suficiente. `minimo`: qué parte de lo dicho debe explicar.
    """
    dichas = _palabras(nombre)
    clave = [p for p in dichas if len(p) >= 4 and not p[0].isdigit()]
    if not clave:
        return []
    puntajes = []
    for art in catalogo:
        suyas = _palabras(art.nombre)
        if not suyas:
            continue
        rango = re.search(r"(\d+(?:\.\d+)?)\s*(?:-|a)\s*(\d+(?:\.\d+)?)\s*kg", _quitar_tildes(art.nombre))

        def mejor(p):
            if rango and p[0].isdigit() and float(rango[1]) <= float(p) <= float(rango[2]):
                return 1.0                                           # «perro de 15 kilos» → 10-20 kg
            return max(_parecido(p, s) for s in suyas)

        if max(mejor(p) for p in clave) < 0.8:
            continue
        cubierto = sum(mejor(p) for p in dichas) / len(dichas)
        if cubierto < minimo:
            continue
        propio = sum(max(_parecido(s, p) for p in dichas) for s in suyas) / len(suyas)
        puntajes.append((cubierto, propio, art))
    if not puntajes:
        return []
    puntajes.sort(key=lambda x: (-x[0], -x[1]))
    tope, propio = puntajes[0][:2]
    if propio > 0.99 and tope > 0.99:
        return [puntajes[0][2]]                                      # nombre completo y exacto
    # Hay duda si otro artículo explica igual de bien lo que se dijo.
    return [a for c, _, a in puntajes if tope - c < 0.08][:6]


# Al hablar no hay comas: «consulta general dos amoxicilinas». Un número delante de otro
# nombre abre un producto nuevo, salvo que sea una medida, un precio o una cantidad ya anunciada.
_OTRO_PRODUCTO = re.compile(
    rf"(?<!\ba)(?<!\bal)(?<!\bde)(?<!\bpor)(?<!\bcon)(?<!\bpara)(?<!\bcada)(?<!\bstock)(?<!\bcantidad)(?<!\bprecio)(?<!\d)"
    rf"\s+(?=(?:\d+|una?)\s+(?!{_MEDIDA}|sol(?:es)?\b|centimos|descuento)[a-z]{{4,}})")


def _trozos(texto: str, nombres_con_y: list[str] = (), partir_y: bool = False) -> list[str]:
    t = _en_cifras(texto)
    for n in nombres_con_y:                                          # «Baño y corte» es un solo servicio
        n = _quitar_tildes(n)
        t = t.replace(n, n.replace(" y ", " & "))
    t = re.sub(r"\b(?:siguiente|otro|primer|segundo|nuevo) producto\b", ".", t)
    sep = r"[;:\n]|[.,](?!\d)|\b(?:ademas|tambien|luego)\b|\s+(?:y|mas)\s+"
    if not partir_y:
        sep += r"(?=\d|un |una |otr|agreg)"
    return [x.strip() for parte in re.split(sep, t) for x in _OTRO_PRODUCTO.split(parte) if x.strip()]


_PRECIO = re.compile(
    r"(?:\b(?:a|al|precio(?: de)?|cuesta|cuestan|vale|valen|por|de)\s+)?(?:s/\.?\s*)?(\d+(?:\.\d+)?)(?:\s+(\d{2}))?\s*sol(?:es)?\b"
    r"(?:\s+con\s+(\d{1,2})(?:\s+centimos)?)?(?:\s+(?:cada\s+(?:un[ao]|1)|c/u|la unidad))?"
    r"|\bprecio(?:\s+de)?\s*(\d+(?:\.\d+)?)")
_CANT_DICHA = re.compile(rf"\b(?:stock|cantidad)(?:\s+de)?\s*(\d+)|\b(\d+)\s+(?:de stock|en stock|{_UNIDAD})\s*$")
_CANT_INICIO = re.compile(rf"^(\d+)\s+(?!{_MEDIDA})(?:({_UNIDAD})\b\s*)?")
_CATEGORIAS = {"medicamento": "medicamento", "medicamentos": "medicamento", "medicina": "medicamento",
               "vacuna": "medicamento", "comida": "comida", "alimento": "comida", "accesorio": "accesorio"}
_PISTAS = [
    ("comida", r"alimento|comida|croqueta|snack|galleta|pate|lata|royal canin|dog chow|premium"),
    ("accesorio", r"collar|correa|juguete|shampoo|champu|cama|plato|arnes|cepillo|jabon|transportador|venda"),
    ("medicamento", r"mg|tableta|jarabe|pipeta|vacuna|gotas|ampolla|inyectable|antibiotic|cilina|floxacina|bravecto|nexgard|simparica|frontline|suero"),
]


def _sin_relleno(t: str) -> str:
    """Quita el «llegaron», «cobra», «y un»… del principio, hasta el número o el nombre."""
    while (p := t.split(" ", 1)) and len(p) > 1 and p[0] in _VACIAS and p[0] not in ("stock", "cantidad"):
        t = p[1]
    return t


def _precio(t: str) -> tuple[float | None, str]:
    m = _PRECIO.search(t)
    if not m:
        return None, t
    entero, cent, cent2, suelto = m.groups()
    valor = float(suelto or entero) + (int(cent or cent2 or 0) / 100 if (cent or cent2) else 0)
    return round(valor, 2), (t[:m.start()] + " " + t[m.end():]).strip()


def interpretar_entrada(texto: str) -> list[dict]:
    """[{nombre, categoria, cantidad, precio, unidad}] de lo que llegó. Sin IA."""
    # Para devolver el nombre con sus tildes y mayúsculas, que las cifras quitan.
    escritura = {_quitar_tildes(p): p for p in re.findall(r"[^\W\d_]+", texto)}
    items: list[dict] = []
    for t in _trozos(texto):
        precio, t = _precio(t)
        cantidad = unidad = None
        suelta = False          # número sin unidad: «un producto nuevo» no es una cantidad
        t = _sin_relleno(t)
        if m := _CANT_DICHA.search(t):
            cantidad = int(m[1] or m[2])
            if m[2] and (u := re.search(rf"({_UNIDAD})\s*$", t)) and not u[1].startswith("unidad"):
                unidad = _raiz(u[1])
            t = (t[:m.start()] + " " + t[m.end():]).strip()
        elif m := _CANT_INICIO.search(t):
            cantidad, t = int(m[1]), t[m.end():].strip()
            suelta = not m[2]
            if m[2] and not m[2].startswith("unidad"):
                unidad = _raiz(m[2])
        # «…, comida, …» describe al anterior; «un alimento» es otro producto
        categoria = _CATEGORIAS.get(t) if cantidad is None else None
        if categoria:
            t = ""
        palabras = [p for p in t.split()]
        while palabras and (palabras[0] in _VACIAS):
            palabras.pop(0)
        while palabras and palabras[-1] in _VACIAS:
            palabras.pop()
        nombre = " ".join(escritura.get(p, p) for p in palabras).replace("&", "y")

        if not nombre and items:                                     # «…, comida, cinco bolsas»: datos del anterior
            ult = items[-1]
            ult["precio"] = ult["precio"] or precio
            ult["cantidad"] = (None if suelta else cantidad) or ult["cantidad"]
            ult["unidad"] = ult["unidad"] or unidad
            ult["categoria"] = categoria or ult["categoria"]
            continue
        if not nombre:
            continue
        if not re.search(r"[a-z]{3}", _quitar_tildes(nombre)):
            continue
        items.append({"nombre": nombre[0].upper() + nombre[1:], "categoria": categoria, "cantidad": cantidad,
                      "precio": precio, "unidad": unidad})
    for it in items:
        it["cantidad"] = max(1, it["cantidad"] or 1)
        base = _quitar_tildes(f"{it['nombre']} {it['unidad'] or ''}")
        it["categoria"] = it["categoria"] or next((c for c, p in _PISTAS if re.search(p, base)), None)
    return items


# ── Ventas ──────────────────────────────────────────────────────────────────

_PAGO = re.compile(r"(?:\b(?:y\s+)?(?:paga|pago|pagan|pagando|cancela|cobrar?)\b\s*)?(?:\b(?:con|en|por|al)\s+)?"
                   r"\b(yape|plin|efectivo|tarjeta|visa|credito|debito|contado)\b")
_PAGOS = {"visa": "tarjeta", "credito": "tarjeta", "debito": "tarjeta", "contado": "efectivo"}
_DESCUENTO = re.compile(r"(?:con\s+)?(?:un\s+)?(?:descuento\s+(?:de(?:l)?\s+)?)?(\d{1,2})\s*(?:%|por (?:ciento|100))(?:\s+de\s+descuento)?")
_DE_QUIEN = re.compile(r"\b(?:cliente|clienta|a nombre de|cuenta de|mascota|para|de)\s+(?:la\s+|el\s+)?(?:senora?\s+|cliente\s+|clienta\s+)?")


def _titular(t: str, personas: list[dict]) -> tuple[list[dict], str]:
    """De quién es la cuenta. `personas`: [{palabras, cliente_id, ...}] de clientes y mascotas."""
    for m in _DE_QUIEN.finditer(t):
        resto = re.match(r"[a-z]+(?:\s+[a-z]+){0,3}", t[m.end():])
        if not resto:
            continue
        dichas = resto[0].split()
        for n in range(len(dichas), 0, -1):
            grupo = dichas[:n]
            if n == 1 and len(grupo[0]) < 3:
                continue
            hallados = [p for p in personas if set(grupo) <= p["palabras"]]
            if hallados:
                largo = len(re.match(r"\s*".join(map(re.escape, grupo)), t[m.end():])[0])
                return hallados, f"{t[:m.start()]}, {t[m.end() + largo:]}"
    return [], t


def interpretar_venta(texto: str, productos: list, servicios: list, personas: list[dict]) -> dict:
    """Arma la cuenta con lo dictado. No guarda ni fija precios de catálogo."""
    t = _en_cifras(texto)
    metodo = descuento = None
    if m := _PAGO.search(t):
        metodo = _PAGOS.get(m[1], m[1])
        t = t[:m.start()] + "," + t[m.end():]
    if m := _DESCUENTO.search(t):
        descuento = int(m[1])
        t = t[:m.start()] + "," + t[m.end():]
    titulares, t = _titular(t, personas)

    catalogo = [*productos, *servicios]
    es_servicio = {id(s) for s in servicios}
    lineas, sin_encontrar = [], []
    for trozo in _trozos(t, [a.nombre for a in catalogo if " y " in a.nombre], partir_y=True):
        original = trozo
        monto, trozo = _precio(trozo)
        trozo = _sin_relleno(trozo)
        cantidad = 1
        if m := _CANT_DICHA.search(trozo):
            cantidad, trozo = int(m[1] or m[2]), trozo[:m.start()]
        elif m := _CANT_INICIO.search(trozo):
            cantidad, trozo = int(m[1]), trozo[m.end():]
        if not _palabras(trozo):
            if lineas and monto and lineas[-1]["monto"] is None:
                lineas[-1]["monto"] = monto                          # «cirugía, 350 soles»
            elif lineas and cantidad > 1:
                lineas[-1]["cantidad"] = cantidad
            continue
        hallados = buscar(trozo, catalogo)
        if not hallados:
            sin_encontrar.append(original)
            continue
        opciones = [{"tipo": "servicio" if id(a) in es_servicio else "producto", "id": a.id, "nombre": a.nombre}
                    for a in hallados]
        lineas.append({**opciones[0], "cantidad": max(1, cantidad), "monto": monto, "dicho": original.replace("&", "y"),
                       "opciones": opciones if len(opciones) > 1 else []})
    return {"lineas": lineas, "sin_encontrar": sin_encontrar, "metodo_pago": metodo,
            "descuento_pct": descuento, "titulares": titulares}
