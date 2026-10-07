# Historia diaria de botes — Lotería El Pescador

Cada mañana este proyecto descarga los botes de Loterías y Apuestas del Estado,
los escribe sobre la plantilla y te manda la historia lista por Telegram.
Coste: 0 €.

## Puesta en marcha (una sola vez, ~15 minutos)

### 1. Crear el bot de Telegram
1. En Telegram, abre **@BotFather** y escribe `/newbot`.
2. Ponle un nombre (por ejemplo "Botes El Pescador") y un usuario que termine en `bot`.
3. BotFather te da un **token** (algo como `123456:ABC-xyz...`). Guárdalo.
4. Abre tu bot nuevo y escríbele cualquier cosa (por ejemplo "hola").
5. Entra en `https://api.telegram.org/botTU_TOKEN/getUpdates` (cambia TU_TOKEN).
   Busca `"chat":{"id":` — ese número es tu **chat id**.

### 2. Subir el proyecto a GitHub
1. En GitHub, crea un repositorio nuevo **privado** (ej. `botes-el-pescador`).
2. Sube todos los archivos de esta carpeta, incluida la carpeta oculta `.github`.
   (Arrastrarlos en "Add file → Upload files" funciona; si `.github` no sube,
   crea el archivo a mano en "Add file → Create new file" con la ruta
   `.github/workflows/historia-botes.yml` y pega su contenido.)

### 3. Guardar las claves
En el repositorio: **Settings → Secrets and variables → Actions → New repository secret**
- `TELEGRAM_TOKEN` → el token de BotFather
- `TELEGRAM_CHAT_ID` → tu chat id

### 4. Probar
Pestaña **Actions → Historia diaria de botes → Run workflow**.
En un minuto te llega la imagen a Telegram. A partir de ahí, corre sola cada día.

## Cosas que puedes cambiar

- **Juegos que salen**: lista `JUEGOS` al principio de `generar_historia.py`
  (pon `#` delante para quitar uno).
- **Hora**: línea `cron` en `.github/workflows/historia-botes.yml` (está en hora UTC).
- **Plantilla**: sustituye `plantilla.png` por otra de 1080×1920 con el cuadro
  en el mismo sitio. Si cambia de sitio, ajusta `CAJA` en el script.

## Si algo falla
Si la web de Loterías no responde o no trae botes, te llega un aviso por
Telegram para que ese día la hagas a mano. Nunca se genera una historia con
cifras dudosas.
