# Historia diaria de botes — Lotería El Pescador

Cada mañana este proyecto descarga los botes de Loterías y Apuestas del Estado,
los escribe sobre la plantilla, publica la historia en Instagram y te manda una
copia por Telegram. Coste: 0 €.

## Cómo funciona cada día

- GitHub lo intenta cada hora entre las **8:05 y las 13:05** (hora de Canarias
  en invierno; en verano, una hora más tarde).
- El primer intento que funciona publica la historia y deja una marca en la
  carpeta `registro/`. Los siguientes ven la marca y no hacen nada.
- Antes de publicar comprueba que las cifras sean razonables: al menos 3 juegos,
  botes entre 10.000 € y 300 millones, sorteos en los próximos 8 días. Si algo
  no cuadra, **no publica**.
- Si a las 13:00 todavía no ha podido publicar, te llega un aviso por Telegram
  con la imagen (si se pudo generar) para que la subas a mano.

Mensajes de Telegram:
- ✅ **Historia publicada en Instagram**: todo bien, solo revisa las cifras.
- ⚠️ **Aviso**: no se publicó; el mensaje explica por qué.

## Configurar Instagram (una sola vez)

Requisitos: la cuenta de Instagram es **de empresa** y está vinculada a la
página de Facebook, y tú eres administradora de esa página.

### 1. Crear la app de Meta
1. Entra en https://developers.facebook.com/apps con tu Facebook y pulsa **Crear app**.
2. Ponle un nombre (por ejemplo "Botes El Pescador").
3. Cuando te pida el caso de uso, elige el de **administrar contenido en
   Instagram** y, si te da a elegir, la opción **con inicio de sesión de Facebook**.
   (Si las pantallas no coinciden, elige "Otro" → tipo "Empresa".)
4. No hace falta enviarla a revisión: como tú eres la administradora de la app
   y de la página, funciona en modo desarrollo.

### 2. Conseguir la clave de la página (no caduca)
1. Abre el **Explorador de la API Graph**: https://developers.facebook.com/tools/explorer
2. Arriba a la derecha, en "Meta App", elige tu app.
3. En "Permisos" añade: `pages_show_list`, `pages_read_engagement`,
   `instagram_basic`, `instagram_content_publish`, `business_management`.
4. Pulsa **Generate Access Token**, acepta y marca la página de El Pescador y su
   cuenta de Instagram.
5. Copia esa clave y pégala en el **Depurador de claves**:
   https://developers.facebook.com/tools/debug/accesstoken → **Depurar** →
   abajo del todo, **Ampliar clave de acceso** (Extend Access Token). Copia la clave nueva.
6. Vuelve al Explorador, pega la clave nueva en el campo "Access Token" y
   consulta: `me/accounts?fields=name,access_token,instagram_business_account`
7. En el resultado, busca la página de El Pescador y copia:
   - `access_token` → es tu **IG_TOKEN**
   - el `id` dentro de `instagram_business_account` → es tu **IG_USER_ID**
8. Comprueba el IG_TOKEN en el Depurador: debe decir **Caduca: Nunca**.

### 3. Guardar las claves en GitHub
**Settings → Secrets and variables → Actions → New repository secret**:
- `IG_TOKEN`
- `IG_USER_ID`

### 4. Hacer público el repositorio
Instagram necesita descargar la imagen desde una dirección pública.
**Settings → General → (abajo del todo) Change repository visibility → Public.**
Las claves guardadas como secretos nunca se ven, ni con el repositorio público.

### 5. Probar
1. **Actions → Historia diaria de botes → Run workflow**, marca solo
   **"Solo comprobar la conexión con Instagram"** → te llega "✅ Conexión con
   Instagram correcta: @tucuenta".
2. Para la primera publicación real: **Run workflow** con **"Repetir aunque ya se
   haya hecho hoy"** marcado.

## Apagar la publicación en Instagram sin tocar código
**Settings → Secrets and variables → Actions → pestaña Variables → New repository
variable**: nombre `PUBLICAR_INSTAGRAM`, valor `no`. Vuelve a recibirla solo por
Telegram. Para reactivarla, borra la variable o ponle `si`.

## Cosas que puedes cambiar
- **Juegos que salen**: lista `JUEGOS` al principio de `generar_historia.py`.
- **Horario**: línea `cron` en `.github/workflows/historia-botes.yml` (hora UTC).
- **Plantilla**: sustituye `plantilla.png` por otra de 1080×1920 con el cuadro
  en el mismo sitio. Si cambia de sitio, ajusta `CAJA` en el script.

## Si deja de publicar
- Si cambias la contraseña de Facebook o quitas permisos a la app, la clave deja
  de valer: te llegará el aviso y hay que repetir el paso 2.
- Por API, Instagram no permite añadir stickers (enlace, encuesta, WhatsApp).
