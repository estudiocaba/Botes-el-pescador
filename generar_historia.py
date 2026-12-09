"""
Historia diaria de botes — Lotería El Pescador (Arguineguín)

Cada mañana:
1. Lee los próximos sorteos del servicio público de Loterías y Apuestas del Estado.
2. Elige, para cada juego, el próximo sorteo abierto con bote anunciado y
   comprueba que las cifras sean razonables antes de seguir.
3. Escribe fecha, juegos y botes sobre la plantilla.
4. Publica la historia en Instagram (si está configurado).
5. Te envía la imagen y el resumen por Telegram.

GitHub lo lanza varias veces por la mañana; la primera ejecución que funciona
publica y deja una marca en registro/, y las siguientes ven la marca y no hacen nada.

Uso:
    python generar_historia.py                         # normal
    python generar_historia.py --forzar                # repetir aunque ya se publicó hoy
    python generar_historia.py --no-publicar           # solo Telegram, sin Instagram
    python generar_historia.py --probar-instagram      # comprobar la conexión, sin publicar
    python generar_historia.py --datos ejemplo.json --sin-telegram   # prueba local
"""

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from PIL import Image, ImageDraw, ImageFont

# ─────────────────────────── CONFIGURACIÓN ───────────────────────────

BASE = Path(__file__).parent
PLANTILLA = BASE / "plantilla.png"
CARPETA_SALIDA = BASE / "salida"
CARPETA_IMAGENES = BASE / "imagenes"   # imágenes públicas que descarga Instagram
CARPETA_REGISTRO = BASE / "registro"   # una marca por día ya publicado
FUENTES = BASE / "fonts"

ZONA = ZoneInfo("Atlantic/Canary")     # hora de la administración
ZONA_SELAE = ZoneInfo("Europe/Madrid")  # Loterías da los cierres en hora peninsular

URL_DATOS = "https://www.loteriasyapuestas.es/servicios/proximosv3?game_id=TODOS&num=10"
VERSION_API = os.environ.get("GRAPH_VERSION", "v25.0")
# Según cómo se generó la clave, Meta la acepta en uno u otro servidor;
# el script prueba los dos y se queda con el que funcione.
SERVIDORES_META = ["https://graph.facebook.com", "https://graph.instagram.com"]

# A partir de esta hora (UTC) el intento se considera el último del día:
# si falla, te llega el aviso por Telegram para hacerla a mano.
HORA_LIMITE_UTC = 13
DIAS_GUARDAR_IMAGENES = 14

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
}

# Controles de seguridad antes de publicar
MIN_JUEGOS = 3
BOTE_MINIMO = 10_000
BOTE_MAXIMO = 300_000_000
DIAS_MAX_SORTEO = 8

# Zona donde se escribe (el cuadro rojo de la plantilla, en píxeles)
CAJA = (175, 491, 905, 1520)  # izquierda, arriba, derecha, abajo
MARGEN = 52
BLANCO = (255, 255, 255)

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


class AvisoError(Exception):
    """Error que se explica tal cual en el aviso de Telegram."""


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

    # Vía 2: puente de respaldo, si está configurado
    alternativa = os.environ.get("URL_ALTERNATIVA")
    if alternativa:
        try:
            r = requests.get(alternativa, timeout=60)
            r.raise_for_status()
            return r.json()
        except Exception as e:  # noqa: BLE001
            errores.append(f"respaldo: {e}")

    raise AvisoError("No se pudieron descargar los botes. " + " | ".join(errores[-2:]))


def leer_fecha(texto):
    return datetime.strptime(texto, "%Y-%m-%d %H:%M:%S").replace(tzinfo=ZONA_SELAE)


def elegir_botes(sorteos, ahora):
    """Para cada juego, el primer sorteo aún abierto con bote anunciado."""
    elegidos = {}
    for s in sorted(sorteos, key=lambda s: s.get("fecha") or ""):
        codigo = s.get("game_id")
        if codigo not in JUEGOS or codigo in elegidos:
            continue
        if not s.get("premio_bote"):
            continue
        if s.get("cierre") and leer_fecha(s["cierre"]) < ahora:
            continue  # ya no se puede apostar
        fecha = leer_fecha(s["fecha"])
        if fecha.date() < ahora.astimezone(ZONA).date():
            continue
        elegidos[codigo] = {
            "codigo": codigo,
            "juego": JUEGOS[codigo],
            "bote": int(float(s["premio_bote"])),
            "fecha": fecha,
        }
    orden = list(JUEGOS)
    return sorted(elegidos.values(),
                  key=lambda b: (b["fecha"].date(), orden.index(b["codigo"])))


def validar_botes(botes, ahora):
    """Devuelve una lista de problemas; vacía si todo parece correcto."""
    problemas = []
    if len(botes) < MIN_JUEGOS:
        problemas.append(f"solo hay {len(botes)} juegos con bote (mínimo {MIN_JUEGOS})")
    hoy = ahora.astimezone(ZONA).date()
    for b in botes:
        if not BOTE_MINIMO <= b["bote"] <= BOTE_MAXIMO:
            problemas.append(f"{b['juego']}: bote raro ({euros(b['bote'])})")
        if (b["fecha"].date() - hoy).days > DIAS_MAX_SORTEO:
            problemas.append(f"{b['juego']}: sorteo demasiado lejano ({b['fecha']:%d/%m})")
    return problemas


# ─────────────────────────── TEXTOS ───────────────────────────

def fecha_larga(d):
    return f"{DIAS[d.weekday()]} {d.day} de {MESES[d.month - 1]}"


def etiqueta_sorteo(d, hoy):
    dias = (d.date() - hoy.date()).days
    if dias == 0:
        return "HOY"
    if dias == 1:
        return "MAÑANA"
    return f"{DIAS[d.weekday()]} {d.day}".upper()


def euros(cantidad):
    return f"{cantidad:,.0f}".replace(",", ".") + " €"


def resumen(botes, ahora):
    return "\n".join(f"• {b['juego']} ({etiqueta_sorteo(b['fecha'], ahora).lower()}): "
                     f"{euros(b['bote'])}" for b in botes)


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


def generar_imagen(botes, hoy):
    """Devuelve (png, jpg). Instagram solo acepta JPEG."""
    img = Image.open(PLANTILLA).convert("RGBA")
    capa = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)

    x0, y0, x1, y1 = CAJA
    izq, der = x0 + MARGEN, x1 - MARGEN
    ancho = der - izq

    # Cabecera: fecha de hoy
    y = y0 + 46
    texto_fecha = fecha_larga(hoy).upper()
    d.text((izq, y), texto_fecha, font=ajustar(d, texto_fecha, "Bold", 46, ancho), fill=BLANCO)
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

        d.text((izq, cy), b["juego"].upper(), font=f_nombre, fill=BLANCO)

        etiqueta = etiqueta_sorteo(b["fecha"], hoy)
        ew = d.textlength(etiqueta, font=f_etiqueta)
        d.text((der - ew, cy + 6), etiqueta, font=f_etiqueta, fill=(255, 255, 255, 190))

        texto_bote = euros(b["bote"])
        f_bote = ajustar(d, texto_bote, "ExtraBold", t_bote, ancho)
        d.text((izq - 3, cy + t_nombre * 1.25 - t_bote * 0.12), texto_bote,
               font=f_bote, fill=BLANCO)

        if i < n - 1:
            ly = top + alto_fila
            d.line([(izq, ly), (der, ly)], fill=(255, 255, 255, 70), width=2)

    final = Image.alpha_composite(img, capa).convert("RGB")
    CARPETA_SALIDA.mkdir(parents=True, exist_ok=True)
    png = CARPETA_SALIDA / f"botes-{hoy:%Y-%m-%d}.png"
    jpg = CARPETA_SALIDA / f"botes-{hoy:%Y-%m-%d}.jpg"
    final.save(png, "PNG", optimize=True)
    final.save(jpg, "JPEG", quality=92, optimize=True)
    return png, jpg


# ─────────────────────────── TELEGRAM ───────────────────────────

def telegram_config():
    token = os.environ.get("TELEGRAM_TOKEN")
    chat = os.environ.get("TELEGRAM_CHAT_ID")
    return (token, chat) if token and chat else (None, None)


def enviar_telegram(texto, imagen=None):
    token, chat = telegram_config()
    if not token:
        print("(Telegram no configurado)")
        return
    try:
        if imagen:
            with open(imagen, "rb") as fh:
                r = requests.post(f"https://api.telegram.org/bot{token}/sendDocument",
                                  data={"chat_id": chat, "caption": texto[:1000]},
                                  files={"document": (imagen.name, fh, "image/png")},
                                  timeout=60)
        else:
            r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                              data={"chat_id": chat, "text": texto}, timeout=30)
        if not r.ok:
            print("Telegram respondió con error", r.status_code)
    except requests.RequestException as e:
        print("No se pudo enviar a Telegram:", type(e).__name__)


# ─────────────────────────── INSTAGRAM ───────────────────────────

def instagram_config():
    token = os.environ.get("IG_TOKEN")
    usuario = os.environ.get("IG_USER_ID")
    return (token, usuario) if token and usuario else (None, None)


_servidor = None


def _llamar(servidor, metodo, ruta, token, datos):
    """Llamada a la API de Meta sin poner la clave en la URL (para que nunca
    aparezca en los registros, que en un repositorio público son visibles)."""
    url = f"{servidor}/{VERSION_API}/{ruta}"
    cab = {"Authorization": f"Bearer {token}"}
    if metodo == "GET":
        r = requests.get(url, params=datos, headers=cab, timeout=60)
    else:
        r = requests.post(url, data=datos, headers=cab, timeout=60)
    try:
        cuerpo = r.json()
    except ValueError:
        cuerpo = {}
    if not r.ok or "error" in cuerpo:
        err = cuerpo.get("error", {})
        detalle = err.get("error_user_msg") or err.get("message") or f"HTTP {r.status_code}"
        raise AvisoError(f"Meta respondió: {detalle}")
    return cuerpo


def _servidor_valido(token, usuario):
    """Averigua en qué servidor de Meta funciona la clave."""
    global _servidor
    if _servidor:
        return _servidor
    errores = []
    for servidor in SERVIDORES_META:
        try:
            _llamar(servidor, "GET", usuario, token, {"fields": "username"})
            _servidor = servidor
            return servidor
        except AvisoError as e:
            errores.append(str(e))
    raise AvisoError(errores[0])


def _graph(metodo, ruta, token, **datos):
    usuario = os.environ.get("IG_USER_ID", "me")
    return _llamar(_servidor_valido(token, usuario), metodo, ruta, token, datos)


def probar_instagram():
    token, usuario = instagram_config()
    if not token:
        raise AvisoError("Faltan los secretos IG_TOKEN o IG_USER_ID.")
    datos = _graph("GET", usuario, token, fields="username,name")
    return datos.get("username", "?")


def publicar_historia(url_imagen):
    token, usuario = instagram_config()
    contenedor = _graph("POST", f"{usuario}/media", token,
                        image_url=url_imagen, media_type="STORIES")["id"]
    for _ in range(24):  # hasta 2 minutos
        estado = _graph("GET", contenedor, token, fields="status_code").get("status_code")
        if estado == "FINISHED":
            break
        if estado in ("ERROR", "EXPIRED"):
            raise AvisoError(f"Instagram no pudo procesar la imagen ({estado}).")
        time.sleep(5)
    else:
        raise AvisoError("Instagram tardó demasiado en procesar la imagen.")
    return _graph("POST", f"{usuario}/media_publish", token, creation_id=contenedor)["id"]


# ─────────────────────────── REPOSITORIO ───────────────────────────

def git(*args):
    return subprocess.run(["git", *args], cwd=BASE, check=True,
                          capture_output=True, text=True).stdout


def guardar_en_repo(rutas, mensaje):
    git("config", "user.name", "github-actions[bot]")
    git("config", "user.email", "41898283+github-actions[bot]@users.noreply.github.com")
    git("add", "-A", *[str(p.relative_to(BASE)) for p in rutas])
    if subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=BASE).returncode == 0:
        return  # nada nuevo que guardar
    git("commit", "-m", mensaje)
    for intento in range(3):
        try:
            git("push")
            return
        except subprocess.CalledProcessError:
            git("pull", "--rebase")
    raise AvisoError("No se pudo guardar en GitHub (revisa los permisos de Actions).")


def subir_imagen_publica(jpg, hoy):
    """Copia la imagen a imagenes/, borra las antiguas y devuelve su dirección pública."""
    CARPETA_IMAGENES.mkdir(exist_ok=True)
    destino = CARPETA_IMAGENES / jpg.name
    destino.write_bytes(jpg.read_bytes())
    limite = hoy.date() - timedelta(days=DIAS_GUARDAR_IMAGENES)
    for vieja in CARPETA_IMAGENES.glob("botes-*.jpg"):
        try:
            if datetime.strptime(vieja.stem[6:], "%Y-%m-%d").date() < limite:
                vieja.unlink()
        except ValueError:
            pass
    guardar_en_repo([CARPETA_IMAGENES], f"Imagen de botes {hoy:%Y-%m-%d}")

    repo = os.environ["GITHUB_REPOSITORY"]
    rama = os.environ.get("GITHUB_REF_NAME", "main")
    url = f"https://raw.githubusercontent.com/{repo}/{rama}/imagenes/{jpg.name}"
    for _ in range(18):  # esperar hasta 3 minutos a que esté accesible
        try:
            r = requests.head(url, timeout=20)
            if r.status_code == 200:
                return url
        except requests.RequestException:
            pass
        time.sleep(10)
    raise AvisoError("La imagen no quedó accesible en internet. "
                     "¿El repositorio está en modo público?")


def marca_del_dia(hoy):
    return CARPETA_REGISTRO / f"{hoy:%Y-%m-%d}.txt"


def dejar_marca(hoy, texto):
    CARPETA_REGISTRO.mkdir(exist_ok=True)
    marca_del_dia(hoy).write_text(texto + "\n", encoding="utf-8")
    guardar_en_repo([CARPETA_REGISTRO], f"Registro {hoy:%Y-%m-%d}")


# ─────────────────────────── PRINCIPAL ───────────────────────────

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--datos", help="JSON guardado, para pruebas sin conexión")
    p.add_argument("--hoy", help="Simular fecha/hora de Canarias, formato 'AAAA-MM-DD HH:MM'")
    p.add_argument("--sin-telegram", action="store_true")
    p.add_argument("--forzar", action="store_true", help="repetir aunque ya se hizo hoy")
    p.add_argument("--no-publicar", action="store_true", help="no publicar en Instagram")
    p.add_argument("--probar-instagram", action="store_true")
    a = p.parse_args()

    en_actions = os.environ.get("GITHUB_ACTIONS") == "true"
    manual = not en_actions or os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
    ultimo_intento = manual or datetime.now(timezone.utc).hour >= HORA_LIMITE_UTC
    ahora = (datetime.strptime(a.hoy, "%Y-%m-%d %H:%M").replace(tzinfo=ZONA)
             if a.hoy else datetime.now(ZONA))

    def avisar(texto, imagen=None):
        print(texto)
        if not a.sin_telegram:
            enviar_telegram(texto, imagen)

    # Comprobar la conexión con Instagram, sin publicar nada
    if a.probar_instagram:
        try:
            usuario = probar_instagram()
            avisar(f"✅ Conexión con Instagram correcta: @{usuario}")
        except AvisoError as e:
            avisar(f"❌ La conexión con Instagram falla: {e}")
            sys.exit(1)
        return

    # ¿Ya se hizo hoy?
    if marca_del_dia(ahora).exists() and not a.forzar:
        print("La historia de hoy ya está hecha:", marca_del_dia(ahora).read_text().strip())
        if manual:
            avisar("ℹ️ La historia de hoy ya se hizo. Si quieres repetirla, "
                   "lanza el proceso marcando la casilla «forzar».")
        return

    ig_token, _ = instagram_config()
    publicar = (en_actions and ig_token and not a.no_publicar
                and os.environ.get("PUBLICAR_INSTAGRAM", "").strip().lower() != "no")

    # 1. Datos
    try:
        sorteos = (json.loads(Path(a.datos).read_text(encoding="utf-8"))
                   if a.datos else descargar_datos())
        botes = elegir_botes(sorteos, ahora)
        problemas = validar_botes(botes, ahora)
        if problemas:
            raise AvisoError("Los datos no parecen correctos: " + "; ".join(problemas))
    except AvisoError as e:
        if ultimo_intento:
            avisar(f"⚠️ Historia de botes {fecha_larga(ahora)}: {e}\n"
                   "No se publicó nada. Hay que hacerla a mano hoy.")
            sys.exit(1)
        print(f"Intento fallido, se reintentará en la próxima hora: {e}")
        return

    # 2. Imagen
    png, jpg = generar_imagen(botes, ahora)
    lista = resumen(botes, ahora)
    print(lista)
    print("Imagen:", png)

    # 3. Instagram
    if publicar:
        try:
            url = subir_imagen_publica(jpg, ahora)
            id_publicacion = publicar_historia(url)
        except (AvisoError, subprocess.CalledProcessError, KeyError) as e:
            if ultimo_intento:
                avisar(f"⚠️ Botes de hoy, {fecha_larga(ahora)}\n\n{lista}\n\n"
                       f"No se pudo publicar en Instagram: {e}\n"
                       "Súbela a mano con esta imagen.", png)
                sys.exit(1)
            print(f"No se pudo publicar, se reintentará en la próxima hora: {e}")
            return
        hora = datetime.now(ZONA).strftime("%H:%M")
        dejar_marca(ahora, f"publicada en Instagram a las {hora} (id {id_publicacion})")
        avisar(f"✅ Historia publicada en Instagram a las {hora}\n"
               f"{fecha_larga(ahora)}\n\n{lista}", png)
        return

    # 4. Sin Instagram: solo entrega por Telegram
    if en_actions:
        dejar_marca(ahora, "enviada por Telegram (sin publicar en Instagram)")
    avisar(f"🎟️ Botes de hoy, {fecha_larga(ahora)}\n\n{lista}\n\nRevisa y sube la historia ✅", png)


if __name__ == "__main__":
    main()
