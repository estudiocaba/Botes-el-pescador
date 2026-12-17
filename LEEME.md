# Historia diaria de botes — Lotería El Pescador

Cada mañana este proyecto descarga los botes de Loterías y Apuestas del Estado,
los escribe sobre la plantilla, publica la historia en Instagram y te manda una
copia por Telegram. Coste: 0 €.

## Cómo funciona cada día

- A las **07:57 (hora de Canarias)** la tarea programada «La Relojera» lanza el
  proceso. Ya no usa el horario de GitHub, que llegaba con horas de retraso.
  Si por lo que sea el proceso arranca después de las **11:00**, no publica en
  Instagram y te manda las imágenes por Telegram para subirlas a mano.
- Descarga los botes del servicio oficial de Loterías y Apuestas del Estado y
  comprueba que sean razonables: al menos 3 juegos, botes entre 10.000 € y
  300 millones, sorteos en los próximos 8 días. Si algo no cuadra, **no publica**.
- Los **3 botes más altos** se contrastan con una segunda fuente
  (lotoluck.com/botes): mismo juego, misma fecha de sorteo y la misma cifra
  exacta. Cada uno que coincide sale en su propia story «número + juego»
  (por ejemplo «17 MILLONES · EUROMILLONES»). El número se resume sin redondear
  nunca hacia arriba: 17.500.000 € es «17,5 MILLONES», 1.995.000 € es
  «1,99 MILLONES» y 600.000 € es «600 MIL».
- Si alguno no coincide, **no sale su story de número**: ese juego pasa a
  «Ahora en juego» y te llega un aviso con las dos cifras.
- Orden en Instagram: primero las stories de número (de mayor a menor bote) y
  la última «Ahora en juego», con el resto de juegos.
- Cada story publicada se anota en `registro/AAAA-MM-DD-piezas.txt`. Si el
  proceso se corta a medias, al relanzarlo no se repiten las que ya salieron.
  Al terminar todas queda la marca del día en `registro/AAAA-MM-DD.txt`.
- Diseño: `plantilla-bote.png` (fondo, logo, WhatsApp y pie) con Montserrat
  (`fonts/`, licencia OFL) para la story de número; `plantilla.png` para
  «Ahora en juego».

Mensajes de Telegram:
- ✅ **Stories publicadas**: todo bien, revisa las cifras.
- ⚠️ **Aviso**: algo no se publicó; el mensaje explica por qué y trae las imágenes.

Para lanzarlo a mano: pestaña **Actions → Historia diaria de botes → Run workflow**
(deja «hora límite» vacío).

## Stories del plan (Navidad, Reyes, juegos del mes)

El plan mensual se prepara en `estudiocaba/caba-kami-stories` (semanas, imágenes y
aprobación desde Notion), pero se **publica desde aquí**, con las mismas claves
de Instagram que la historia de botes (`IG_TOKEN` e `IG_USER_ID`). No hace falta
copiar ninguna clave a otro repositorio.

- Workflow: `.github/workflows/stories-plan.yml` («Stories del plan»). Lo lanza
  La Relojera a las 07:57 y a las 16:57 (hora de Canarias).
- Solo publica las stories de hoy que estén aprobadas y desde 30 minutos antes
  hasta 3 horas después de su hora.
- Lo publicado se anota en `registro/plan/publicadas.txt` (y lo que llegó tarde
  en `registro/plan/tarde.txt`), así no se repite ninguna.
- La variable `PUBLICAR_INSTAGRAM=no` también lo apaga.
- Para lanzarlo a mano: **Actions → Stories del plan → Run workflow**. Si una
  story ya pasó de hora y aun así quieres sacarla, escribe su hora en «ahora»
  (por ejemplo `08:00`).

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
