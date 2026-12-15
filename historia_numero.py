"""
Story «número + juego» y comprobación con una segunda fuente.

- formato_bote(17_500_000) -> ("17,5", "MILLONES"); formato_bote(600_000) -> ("600", "MIL").
  Se trunca a dos decimales, nunca se redondea hacia arriba (1.995.000 -> «1,99 MILLONES»).
- comprobar_segunda_fuente(botes) lee los próximos botes de lotoluck.com y devuelve, para cada
  juego, si la cifra y la fecha del sorteo coinciden exactamente con las del servicio oficial.
  Si no coinciden o no se puede leer, esa story no se publica.
- generar_numero(bote, hoy) dibuja la story sobre plantilla-bote.png (fondo, logo, banda de
  WhatsApp y pie ya incluidos) con Montserrat.
"""

import html
import re
from datetime import datetime
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).parent
FONDO = BASE / "plantilla-bote.png"
FUENTES = BASE / "fonts"
ROJO = (192, 1, 2)
BLANCO = (255, 255, 255)
ANCHO = 1080

URL_SEGUNDA_FUENTE = "https://lotoluck.com/botes"
# Nombre de cada juego en la segunda fuente.
NOMBRES_SEGUNDA_FUENTE = {
    "EMIL": "Euromillones",
    "LAPR": "La Primitiva",
    "ELGR": "El Gordo",
    "BONO": "Bonoloto",
    "LAQU": "La Quiniela",
    "LOTU": "Lototurf",
    "QGOL": "El Quinigol",
}

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


# ─────────────────────────── CIFRAS ───────────────────────────

def _decimales(centesimas):
    entero, resto = divmod(centesimas, 100)
    if resto == 0:
        return f"{entero:,}".replace(",", ".")
    texto = f"{resto:02d}".rstrip("0")
    return f"{entero:,}".replace(",", ".") + "," + texto


def formato_bote(cantidad):
    """(número, unidad) truncando a dos decimales."""
    cantidad = int(cantidad)
    if cantidad >= 1_000_000:
        return _decimales(cantidad // 10_000), "MILLONES"
    return _decimales(cantidad // 10), "MIL"


# ─────────────────────────── SEGUNDA FUENTE ───────────────────────────

def leer_segunda_fuente(texto_html=None):
    """{nombre: [(fecha, cantidad o None), ...]} de la tabla de próximos botes."""
    if texto_html is None:
        r = requests.get(URL_SEGUNDA_FUENTE, timeout=45,
                         headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "es-ES,es;q=0.9"})
        r.raise_for_status()
        texto_html = r.text
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", texto_html, flags=re.S | re.I)
    t = html.unescape(re.sub(r"<[^>]+>", "\n", t))
    lineas = [l.strip() for l in t.split("\n") if l.strip()]
    filas = {}
    for i in range(len(lineas) - 2):
        nombre, fecha, cifra = lineas[i], lineas[i + 1], lineas[i + 2]
        if not re.fullmatch(r"\d{2}/\d{2}/\d{4}", fecha):
            continue
        if re.fullmatch(r"\d{1,3}(\.\d{3})*,\d{2}", cifra):
            cantidad = int(cifra.split(",")[0].replace(".", ""))
            if cifra.split(",")[1] != "00":
                cantidad = None  # céntimos: no es una cifra de bote normal
        else:
            cantidad = None  # «no hay bote», «20.000€/mes…», etc.
        filas.setdefault(nombre, []).append((datetime.strptime(fecha, "%d/%m/%Y").date(), cantidad))
    if not filas:
        raise ValueError("la segunda fuente no trae la tabla de botes")
    return filas


def comprobar_segunda_fuente(botes, texto_html=None):
    """{codigo: (True/False, explicación)} para cada bote."""
    try:
        filas = leer_segunda_fuente(texto_html)
    except Exception as e:  # noqa: BLE001
        return {b["codigo"]: (False, f"no se pudo leer la segunda fuente ({type(e).__name__})")
                for b in botes}
    resultado = {}
    for b in botes:
        nombre = NOMBRES_SEGUNDA_FUENTE.get(b["codigo"])
        candidatas = [c for f, c in filas.get(nombre, []) if f == b["fecha"].date()]
        if not nombre or not candidatas:
            resultado[b["codigo"]] = (False, "la segunda fuente no tiene ese sorteo")
        elif b["bote"] in candidatas:
            resultado[b["codigo"]] = (True, "coincide")
        else:
            otra = next((c for c in candidatas if c), None)
            detalle = f"{otra:,}".replace(",", ".") + " €" if otra else "sin cifra"
            resultado[b["codigo"]] = (False, f"la segunda fuente dice {detalle}")
    return resultado


# ─────────────────────────── IMAGEN ───────────────────────────

def _fuente(peso, tam):
    return ImageFont.truetype(str(FUENTES / f"Montserrat-{peso}.ttf"), tam)


def _ancho(d, texto, f, espacio):
    return sum(d.textlength(c, font=f) for c in texto) + espacio * (len(texto) - 1)


def _texto_espaciado(d, cx, base, partes, espacio, fill):
    """Escribe centrado en cx, sobre la línea base, con separación entre letras (como
    letter-spacing en CSS). partes = [(texto, fuente), ...]."""
    total = sum(_ancho(d, t, f, espacio) for t, f in partes) + espacio * (len(partes) - 1)
    x = cx - total / 2
    for texto, f in partes:
        for c in texto:
            d.text((x, base), c, font=f, fill=fill, anchor="ls")
            x += d.textlength(c, font=f) + espacio
    return total


def etiqueta_fecha(fecha, hoy):
    dias = (fecha.date() - hoy.date()).days
    larga = f"{DIAS[fecha.weekday()]} {fecha.day} de {MESES[fecha.month - 1]}"
    if dias == 0:
        return f"HOY {larga}".upper()
    if dias == 1:
        return f"MAÑANA {larga}".upper()
    return larga.upper()


def generar_numero(bote, hoy, carpeta):
    """Devuelve (png, jpg) de la story de un juego."""
    img = Image.open(FONDO).convert("RGB")
    d = ImageDraw.Draw(img)
    numero, unidad = formato_bote(bote["bote"])

    # Cabecera: «BOTE · HOY MARTES 15 DE DICIEMBRE»
    tam = 38
    while True:
        f_b, f_t = _fuente("Black", tam), _fuente("Bold", tam)
        partes = [("BOTE", f_b), (" · " + etiqueta_fecha(bote["fecha"], hoy), f_t)]
        if sum(_ancho(d, t, f, tam * .08) for t, f in partes) <= 980 or tam <= 26:
            break
        tam -= 2
    _texto_espaciado(d, ANCHO / 2, 560 + 0.968 * tam, partes, tam * .08, BLANCO)

    # Número
    tam = 470 if len(numero) <= 3 else 380
    while _ancho(d, numero, _fuente("Black", tam), -.04 * tam) > 1000 and tam > 200:
        tam -= 10
    _texto_espaciado(d, ANCHO / 2, 610 + 0.859 * tam, [(numero, _fuente("Black", tam))], -.04 * tam, BLANCO)

    # Unidad
    _texto_espaciado(d, ANCHO / 2, 1080 + 0.859 * 112, [(unidad, _fuente("ExtraBold", 112))], 112 * .06, BLANCO)

    # Píldora con el juego
    tam = 64
    f_j = _fuente("Black", tam)
    juego = bote["juego"].upper()
    w = _ancho(d, juego, f_j, tam * .02)
    alto = round(1.219 * tam) + 44
    x0, x1 = ANCHO / 2 - w / 2 - 56, ANCHO / 2 + w / 2 + 56
    d.rounded_rectangle([x0, 1250, x1, 1250 + alto], radius=alto / 2, fill=BLANCO)
    _texto_espaciado(d, ANCHO / 2, 1250 + 22 + 0.968 * tam, [(juego, f_j)], tam * .02, ROJO)

    carpeta.mkdir(parents=True, exist_ok=True)
    nombre = f"botes-{hoy:%Y-%m-%d}-{bote['codigo'].lower()}"
    png, jpg = carpeta / f"{nombre}.png", carpeta / f"{nombre}.jpg"
    img.save(png, "PNG")
    img.save(jpg, "JPEG", quality=92, optimize=True)
    return png, jpg
