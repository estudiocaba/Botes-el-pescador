"""
Historia diaria de botes — Lotería El Pescador (Arguineguín)

1. Lee los próximos sorteos del servicio público de Loterías y Apuestas del Estado.
2. Elige, para cada juego, el próximo sorteo abierto que tenga bote anunciado.
3. Escribe fecha, juegos y botes sobre la plantilla (cuadro rojo central).
4. Envía la imagen por Telegram (si están configuradas las claves).

Uso:
    python generar_historia.py                         # datos en vivo
    python generar_historia.py --datos ejemplo.json    # prueba con un JSON guardado
    python generar_historia.py --sin-telegram          # solo genera la imagen
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from PIL import Image, ImageDraw, ImageFont

# ─────────────────────────── CONFIGURACIÓN ───────────────────────────

BASE = Path(__file__).parent
PLANTILLA = BASE / "plantilla.png"
CARPETA_SALIDA = BASE / "salida"
FUENTES = BASE / "fonts"
ZONA = ZoneInfo("Atlantic/Canary")

URL_DATOS = "https://www.loteriasyapuestas.es/servicios/proximosv3?game_id=TODOS&num=10"

# Juegos que aparecen en la historia, en orden de prioridad.
# Para quitar uno, bórralo o coméntalo con #. Máximo recomendado: 6.
JUEGOS = {
    "EMIL": "Euromillones",
    "LAPR": "La Primitiva",
    "ELGR": "El Gordo",
    "BONO": "Bonoloto",
    "LAQU": "La Quiniela",
    "LOTU": "Lototurf",
    # "QGOL": "Quinigol",
    # "LNAC": "Lotería Nacional",
}

# Zona donde se escribe (el cuadro rojo de la plantilla, medido en píxeles)
CAJA = (175, 491, 905, 1520)  # izquierda, arriba, derecha, abajo
MARGEN = 52
BLANCO = (255, 255, 255)

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


# ─────────────────────────── DATOS ───────────────────────────

def descargar_datos():
    """Prueba varias vías, de la más directa a la de respaldo."""
    cabeceras = {
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "es-ES,es;q=0.9",
        "Referer": "https://www.loteriasyapuestas.es/es/resultados",
    }
    errores = []

    # Vía 1: conexión que se identifica como un navegador Chrome real
    try:
        from curl_cffi import requests as navegador
        for intento in range(3):
            try:
                with navegador.Session(impersonate="chrome") as s:
                    s.get("https://www.loteriasyapuestas.es/es", timeout=30)  # cookies
                    r = s.get(URL_DATOS, headers=cabeceras, timeout=30)
                r.raise_for_status()
                return r.json()
            except Exception as e:  # noqa: BLE001
                errores.append(f"navegador: {e}")
                time.sleep(8 * (intento + 1))
    except ImportError:
        errores.append("curl_cffi no instalado")

    # Vía 2: puente de respaldo (Google Apps Script), si está configurado
    alternativa = os.environ.get("URL_ALTERNATIVA")
    if alternativa:
        try:
            r = requests.get(alternativa, timeout=60)
            r.raise_for_status()
            return r.json()
        except Exception as e:  # noqa: BLE001
            errores.append(f"respaldo: {e}")

    raise RuntimeError("No se pudieron descargar los botes. " + " | ".join(errores[-2:]))


def leer_fecha(texto):
    return datetime.strptime(texto, "%Y-%m-%d %H:%M:%S").replace(tzinfo=ZONA)


def elegir_botes(sorteos, ahora):
    """Para cada juego, el primer sorteo aún abierto con bote anunciado."""
    elegidos = {}
    for s in sorted(sorteos, key=lambda s: s["fecha"]):
        juego = s.get("game_id")
        if juego not in JUEGOS or juego in elegidos:
            continue
        if not s.get("premio_bote"):
            continue
        if s.get("cierre") and leer_fecha(s["cierre"]) < ahora:
            continue  # ya no se puede apostar
        fecha = leer_fecha(s["fecha"])
        if fecha.date() < ahora.date():
            continue
        elegidos[juego] = {
            "juego": JUEGOS[juego],
            "bote": int(float(s["premio_bote"])),
            "fecha": fecha,
        }
    orden = list(JUEGOS)
    return sorted(elegidos.values(),
                  key=lambda b: (b["fecha"].date(), orden.index(
                      next(k for k, v in JUEGOS.items() if v == b["juego"]))))


# ─────────────────────────── TEXTOS ───────────────────────────

def fecha_larga(d):
    return f"{DIAS[d.weekday()]} {d.day} de {MESES[d.month - 1]}"


def etiqueta_sorteo(d, hoy):
    if d.date() == hoy.date():
        return "HOY"
    if (d.date() - hoy.date()).days == 1:
        return "MAÑANA"
    return f"{DIAS[d.weekday()]} {d.day}".upper()


def euros(cantidad):
    return f"{cantidad:,.0f}".replace(",", ".") + " €"


# ─────────────────────────── IMAGEN ───────────────────────────

def fuente(peso, tam):
    return ImageFont.truetype(str(FUENTES / f"Poppins-{peso}.ttf"), tam)


def ajustar(draw, texto, peso, tam, ancho_max):
    """Reduce el tamaño hasta que el texto quepa en el ancho."""
    while tam > 20:
        f = fuente(peso, tam)
        if draw.textlength(texto, font=f) <= ancho_max:
            return f
        tam -= 2
    return fuente(peso, tam)


def generar_imagen(botes, hoy, destino):
    img = Image.open(PLANTILLA).convert("RGBA")
    capa = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)

    x0, y0, x1, y1 = CAJA
    izq, der = x0 + MARGEN, x1 - MARGEN
    ancho = der - izq

    # Cabecera: fecha de hoy
    y = y0 + 46
    f_fecha = ajustar(d, fecha_larga(hoy).upper(), "Bold", 46, ancho)
    d.text((izq, y), fecha_larga(hoy).upper(), font=f_fecha, fill=BLANCO)
    y += 46 + 28
    d.line([(izq, y), (der, y)], fill=(255, 255, 255, 230), width=3)
    y += 22

    # Filas de juegos repartidas en el espacio restante
    alto_libre = (y1 - 40) - y
    n = max(len(botes), 1)
    alto_fila = alto_libre / n
    t_nombre = 34 if n <= 6 else 28
    t_bote = min(84, int(alto_fila * 0.52))

    f_nombre = fuente("SemiBold", t_nombre)
    f_etiqueta = fuente("Medium", t_nombre - 8)

    for i, b in enumerate(botes):
        top = y + i * alto_fila
        bloque = t_nombre * 1.25 + t_bote * 1.15
        cy = top + (alto_fila - bloque) / 2

        nombre = b["juego"].upper()
        d.text((izq, cy), nombre, font=f_nombre, fill=BLANCO)

        etiqueta = etiqueta_sorteo(b["fecha"], hoy)
        ew = d.textlength(etiqueta, font=f_etiqueta)
        d.text((der - ew, cy + 6), etiqueta, font=f_etiqueta, fill=(255, 255, 255, 190))

        f_bote = ajustar(d, euros(b["bote"]), "ExtraBold", t_bote, ancho)
        d.text((izq - 3, cy + t_nombre * 1.25 - t_bote * 0.12), euros(b["bote"]),
               font=f_bote, fill=BLANCO)

        if i < n - 1:
            ly = top + alto_fila
            d.line([(izq, ly), (der, ly)], fill=(255, 255, 255, 70), width=2)

    final = Image.alpha_composite(img, capa).convert("RGB")
    destino.parent.mkdir(parents=True, exist_ok=True)
    final.save(destino, "PNG", optimize=True)
    return destino


# ─────────────────────────── TELEGRAM ───────────────────────────

def telegram_config():
    token = os.environ.get("TELEGRAM_TOKEN")
    chat = os.environ.get("TELEGRAM_CHAT_ID")
    return (token, chat) if token and chat else (None, None)


def enviar_telegram(ruta, texto):
    token, chat = telegram_config()
    if not token:
        print("Telegram no configurado: imagen solo guardada en", ruta)
        return
    with open(ruta, "rb") as fh:
        r = requests.post(f"https://api.telegram.org/bot{token}/sendDocument",
                          data={"chat_id": chat, "caption": texto},
                          files={"document": (ruta.name, fh, "image/png")},
                          timeout=60)
    r.raise_for_status()


def avisar_error(texto):
    token, chat = telegram_config()
    if token:
        requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                      data={"chat_id": chat, "text": texto}, timeout=30)


# ─────────────────────────── PRINCIPAL ───────────────────────────

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--datos", help="JSON guardado, para pruebas sin conexión")
    p.add_argument("--hoy", help="Simular fecha/hora, formato 'AAAA-MM-DD HH:MM'")
    p.add_argument("--sin-telegram", action="store_true")
    a = p.parse_args()

    ahora = (datetime.strptime(a.hoy, "%Y-%m-%d %H:%M").replace(tzinfo=ZONA)
             if a.hoy else datetime.now(ZONA))

    try:
        sorteos = (json.loads(Path(a.datos).read_text(encoding="utf-8"))
                   if a.datos else descargar_datos())
        botes = elegir_botes(sorteos, ahora)
        if not botes:
            raise RuntimeError("La web no devolvió ningún bote para hoy.")
    except Exception as e:  # noqa: BLE001
        msg = f"⚠️ Historia de botes {fecha_larga(ahora)}: {e}\nHay que hacerla a mano hoy."
        print(msg, file=sys.stderr)
        if not a.sin_telegram:
            avisar_error(msg)
        sys.exit(1)

    destino = CARPETA_SALIDA / f"botes-{ahora:%Y-%m-%d}.png"
    generar_imagen(botes, ahora, destino)

    resumen = "\n".join(f"• {b['juego']} ({etiqueta_sorteo(b['fecha'], ahora).lower()}): "
                        f"{euros(b['bote'])}" for b in botes)
    texto = f"🎟️ Botes de hoy, {fecha_larga(ahora)}\n\n{resumen}\n\nRevisa y sube la historia ✅"
    print(texto)
    print("Imagen:", destino)

    if not a.sin_telegram:
        enviar_telegram(destino, texto)


if __name__ == "__main__":
    main()
