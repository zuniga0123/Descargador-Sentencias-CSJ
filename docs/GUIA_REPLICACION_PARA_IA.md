# Especificación técnica para replicar el Descargador y el Buscador de Jurisprudencia colombiana

> **Para quién es este documento.** Lo lee un **agente de IA que programa** (Claude Code u otro equivalente que pueda ejecutar comandos, acceder a internet y usar git). Describe un proyecto que ya funcionó de punta a punta, en dos partes:
>
> - **Parte I, el descargador** (secciones 2 a 15): descargó **39.644 sentencias de la Sala Laboral de la Corte Suprema de Justicia (2012–2026)** y **29.454 sentencias de la Corte Constitucional (1992–2026)**, con texto completo, metadatos y clasificación por tema.
> - **Parte II, el buscador** (secciones 16 a 25): una app local para Windows que une esas sentencias en una sola base y permite buscar en el texto completo, analizar un caso con IA (precedentes análogos, temas jurídicos a resolver y argumentos) y construir líneas jurisprudenciales con el método de Diego López Medina, sobre una red de 1.173.493 citas entre sentencias.
>
> El objetivo es que construyas una versión **adaptada a las necesidades de jurisprudencia del usuario que te entrega este archivo**, aprovechando todo lo que ya se averiguó y evitando los errores que ya se cometieron.
>
> **Para quién no es.** El usuario final suele ser abogado o abogada, no programador. No le pidas decisiones técnicas que puedas tomar tú; sí pregúntale las decisiones jurídicas y de uso (sección 1), y pídele que revise los resultados del análisis: es quien sabe si una sentencia fue bien leída.

---

## 0. Instrucciones para el agente (léelas antes de escribir código)

1. **No empieces a programar sin entrevistar al usuario.** Haz las preguntas de la sección 1, en lenguaje no técnico, y espera las respuestas. Si el usuario no sabe algo, propón una opción por defecto razonable y explícale la consecuencia en una frase.
2. **Explora la fuente antes de construir.** Lo descrito aquí sobre las fuentes (secciones 4 y 5) se verificó entre septiembre y noviembre de 2026. Los sitios oficiales cambian. Antes de escribir el descargador completo, haz una prueba en vivo de cada endpoint que vayas a usar: unas pocas solicitudes, no un recorrido masivo. Si algo cambió, investígalo con el método de la sección 12 y avísale al usuario.
3. **Prueba con una muestra pequeña antes del volumen.** Primero entre 5 y 20 documentos de punta a punta (buscar → descargar → convertir → clasificar → guardar → indexar). Muéstrale al usuario 2 o 3 resultados y pregúntale si el formato y la clasificación le sirven. Solo entonces lanza la descarga masiva.
4. **Cuenta el volumen antes de prometer tiempos.** Consulta cuántos documentos hay por año y tipo (solo contar, sin descargar) y dale al usuario una estimación honesta de tiempo y espacio en disco antes de empezar (sección 13).
5. **Persiste en git desde el principio** (sección 3). El entorno donde corres probablemente es efímero. Todo lo que no esté subido a un repositorio remoto se puede perder sin aviso.
6. **Sé respetuoso con los servidores públicos**: una solicitud cada ~1,5 s, reintentos con espera exponencial y ninguna paralelización agresiva. Revisa `robots.txt`.
7. **No pongas datos personales del usuario** (correo, nombre, teléfono) en el *User-Agent* ni en ninguna solicitud a terceros. Usa un identificador genérico del programa (sección 4.7 y 5.3).
8. **No uses una API de IA de pago para clasificar** salvo que el usuario lo pida y confirme que tiene presupuesto. La versión de referencia clasifica con reglas de palabras clave y funciona bien (sección 8).
9. **Informa en lenguaje sencillo.** Cuando termines cada lote, di cuántos documentos van, si hubo errores y qué sigue. Si algo falla, explica qué pasó y si se perdió algo.
10. **Construye primero el descargador y verifica los datos; después el buscador** (Parte II), una función a la vez: base y búsqueda → instalador → conexión con la IA → casos → red de citas y líneas. Al cerrar cada función, dile al usuario qué debe probar y cómo.
11. **En el buscador, la IA nunca lee una sentencia con el caso en la cabeza**, y todo lo que afirma de una sentencia debe traer una cita literal que el programa verifica contra el texto (sección 16). Esta regla no es negociable: sin ella, la IA «acomoda» las sentencias a la pregunta.
12. **Nunca le pidas al usuario una clave o contraseña por el chat.** La clave de la IA se pega en la pantalla de Configuración del buscador y queda solo en su computador. Si tú necesitas una credencial, usa el mecanismo seguro de tu entorno.

---

## 1. Entrevista inicial: lo que debes preguntarle al usuario

Haz estas preguntas al comienzo, de a pocas, sin jerga. Debajo de cada una va el motivo, que es para ti y no tienes que repetirlo.

| # | Pregunta para el usuario | Por qué importa |
|---|---|---|
| 1 | ¿De qué corte o cortes necesitas jurisprudencia? (Corte Constitucional, Corte Suprema —¿qué sala?—, Consejo de Estado, tribunales…) | Define la fuente. Solo la CSJ y la CC están documentadas aquí; cualquier otra requiere fase de exploración (sección 12). |
| 2 | ¿Qué tipo de providencias? ¿Solo sentencias, o también autos? | En la experiencia de referencia, los autos eran más de la mitad del volumen y el usuario los descartó por irrelevantes. Por defecto: solo sentencias. |
| 3 | ¿Qué rango de años? | Determina volumen y tiempo. Ejemplo real: la Sala Laboral tiene ~5.000 sentencias por año en 2018–2021 y ~1.000 por año en 2012–2016. |
| 4 | ¿Qué área o temas te interesan? ¿Quieres que las sentencias se organicen por tema? | Define la taxonomía de clasificación (sección 8). Si la fuente ya trae temas oficiales (la CC sí; la CSJ no), úsalos. |
| 5 | ¿Para qué vas a usar las sentencias? (buscar precedente, alimentar un asistente de IA, hacer fichas, análisis estadístico…) | Define el formato de salida. Para IA: Markdown + JSON de metadatos (sección 7). |
| 6 | ¿Necesitas el PDF o Word original, o basta con el texto? | El original duplica el tiempo y el espacio. Por defecto: solo texto en Markdown, con el original opcional. |
| 7 | ¿Tienes cuenta de GitHub? ¿Quieres que los datos queden en un repositorio público o privado? | Es la forma de que los datos sobrevivan al entorno efímero (sección 3). Las sentencias son públicas, pero el usuario decide. |
| 8 | ¿Tienes presupuesto para una API de IA (para clasificar o resumir), o prefieres que todo funcione gratis? | Por defecto: sin IA de pago. |
| 9 | ¿Cada cuánto vas a necesitar actualizar la base? | El programa se corre manualmente; se puede reenumerar los años recientes para traer solo lo nuevo. |
| 10 | ¿Quieres solo los datos, o también el buscador para consultarlos? | Define si se construye la Parte II. Si los datos ya existen en el proyecto de referencia, quizá baste con el buscador. |
| 11 | ¿Quieres que el buscador analice casos y construya líneas con IA? ¿Tienes o puedes crear una cuenta prepago en DeepSeek? | Sin IA el buscador busca, lee y arma la red de citas y el nicho de una línea. Con IA, además, hace fichas, compara hechos, propone temas y argumentos y ubica sentencias entre polos. La primera búsqueda de un caso usa unos 180.000 tokens. |
| 12 | ¿Quién lo va a usar: solo tú, o varias personas en la red de una oficina? ¿Tienen computador con Windows 10 u 11? | Define el modo en red y el instalador. No hay contraseñas: el nombre de usuario separa el trabajo, no lo protege. |
| 13 | En tus casos, ¿a qué partes sueles representar? (p. ej. trabajadora o empleadora; accionante o entidad) | El análisis propone argumentos para una parte y anticipa los de la otra. En la referencia: trabajadora, empleadora o análisis neutral. |

Cierra la entrevista con un **resumen de una sola pantalla** («Esto es lo que voy a construir: …») y pide confirmación.

---

# Parte I — El descargador

---

## 2. Qué construye el descargador (visión general)

Un programa de línea de comandos en Python que:

1. **Enumera** las providencias de una fuente oficial, año por año y tipo por tipo, guardando la lista para poder retomarla.
2. **Descarga** el texto completo de cada providencia y lo **convierte a Markdown limpio**.
3. **Extrae metadatos**: radicado, corte, sala, tipo, año, fecha, magistrado ponente, normas citadas y URL o ruta de origen.
4. **Clasifica** cada providencia en área → tema → subtema, con la taxonomía oficial de la fuente si existe o con reglas de palabras clave si no.
5. **Guarda** cada providencia como dos archivos (`<RADICADO>.md` y `<RADICADO>_metadata.json`) en carpetas `corte/nivel2/tema/subtema/`.
6. **Indexa** todo en una base SQLite local con búsqueda de texto completo (FTS5). El índice es derivado y se reconstruye a partir de los archivos.
7. **Sube** los archivos a GitHub por lotes, para que no se pierdan.

Diagrama del flujo:

```
Fuente oficial ──► enumerar (lista guardada) ──► por cada radicado nuevo:
   (API / buscador)                                 descargar texto ─► Markdown
                                                    metadatos + clasificación
                                                    escribir .md + .json
                                                    registrar en SQLite (commit inmediato)
                       cada tanda de ≤25 min ──► git add/commit/push
```

El resultado alimenta el buscador de la Parte II, que lee solo los `.md` y `.json` (nunca el índice SQLite del descargador ni las rutas de carpeta).

---

## 3. Entorno de ejecución: restricciones reales y cómo diseñar para ellas

Estas restricciones se encontraron en la práctica, en Claude Code en la web. Diseña para ellas aunque tu entorno parezca más permisivo.

| Restricción | Qué pasó en el proyecto de referencia | Cómo diseñar |
|---|---|---|
| **Contenedor efímero** | El contenedor se reinició varias veces sin aviso. Una vez se recreó desde cero: se perdieron las dependencias instaladas, los clones de repositorios, los índices y los scripts auxiliares. | Los archivos de datos se suben a git **después de cada tanda**. El índice SQLite se reconstruye solo si falta. Todo debe poder retomarse con el mismo comando. |
| **Límite de ~30 min para tareas en segundo plano** | Una descarga de varias horas fue cortada a los 30 min. | Opción `--max-minutos N` (usa 25): el programa se detiene ordenadamente antes del límite, guarda el avance y termina el log con `ESTADO: COMPLETO` o `ESTADO: INCOMPLETO`. Se relanza el mismo comando hasta que diga COMPLETO. |
| **GitHub rechaza archivos de más de 100 MB** | El índice SQLite llegó a 98 MB con dos años de datos y habría bloqueado el siguiente `push`. | El índice **no se sube a git** (`.gitignore`). Solo se suben `.md` y `.json`, que son la fuente de verdad. Comando `--reconstruir-indice`. |
| **Espacio en disco limitado (~30 GB)** | Con PDF originales, el volumen estimado (~40 GB) no cabía. | Por defecto solo Markdown + JSON (~50–90 KB por providencia). Original opcional (`--con-original`). |
| **GitHub muestra máximo 1.000 archivos por carpeta en la web** | Algunas carpetas de subtema llegaron a 14.000 archivos. | No afecta a git ni a la app, pero avísale al usuario. Para buscar en la web de GitHub: tecla `t` y el radicado. |
| **Repositorio grande** | Se recomienda mantener cada repositorio por debajo de unos pocos GB. | Corpus grandes (p. ej. la CC completa, 2,6 GB en disco) en un **repositorio de datos aparte**, rama propia. |
| **Historial de git** | Al borrar los autos, seguían ocupando espacio en el historial. | Borrar del historial exige reescribirlo (squash + `push --force-with-lease`), y solo con autorización expresa del usuario. Mejor decidir el alcance (autos sí o no) **antes** de descargar. |

### 3.1 Rutina de trabajo por tanda (obligatoria)

```bash
# 1. Lanzar una tanda en segundo plano, con límite de tiempo
python main.py --anio 2020-2012 --max-minutos 25
# 2. Al terminar: revisar errores en el log y confirmar que no hay PDF ni sqlite en el stage
git add jurisprudencia/ estado_enumeracion/
git commit -m "Punto de control: sentencias de <corte> <años> (+N)"
git push -u origin <rama>
# 3. Relanzar el mismo comando hasta que el log diga ESTADO: COMPLETO
```

Crea un script auxiliar (fuera del repo) que haga el paso 2 y reporte el total; lo usarás decenas de veces.

### 3.2 Recuperación tras un reinicio del contenedor

1. `git fetch` y alinear la rama local con la remota (`git merge --ff-only origin/<rama>`).
2. Reinstalar dependencias con el **mismo intérprete** que ejecuta el programa: `python3 -m pip install -r requirements.txt`. Ojo: `pip3` puede apuntar a otra versión de Python.
3. Volver a clonar los repositorios de datos aparte, en la rama correcta.
4. Relanzar: el programa reconstruye el índice SQLite si no existe y salta lo ya descargado.

---

## 4. Fuente 1: Corte Suprema de Justicia (API GraphQL no documentada)

### 4.1 Cómo se descubrió

- Buscador público: `https://consultaprovidencias.cortesuprema.gov.co/` (SPA en React). El HTML solo trae `<div id="app">` y `/bundle.js`, así que no se puede raspar con `requests` + BeautifulSoup.
- Descargando `bundle.js` y buscando URLs (`grep -oE "https?://..."`) aparece el backend: **`https://consultaprovidenciasbk.cortesuprema.gov.co`**, con las rutas `/api` (GraphQL), `/downloadFile`, `/fileExists`, `/filters` y `/accessLog`.
- Las consultas GraphQL están escritas como *template strings* dentro del bundle. No hay variables GraphQL: el valor se interpola directamente en la consulta, así que **escapa** `\`, `"` y saltos de línea.
- No requiere autenticación ni tiene captcha. `robots.txt` no existe en el subdominio (la SPA devuelve `index.html` para cualquier ruta).

### 4.2 Búsqueda: `getSearchResult`

`POST https://consultaprovidenciasbk.cortesuprema.gov.co/api` con `Content-Type: application/json` y cuerpo `{"query": "<consulta>"}`:

```graphql
{
  getSearchResult(searchQuery:{
    query: "de"              # texto obligatorio (ver 4.4)
    typeOfQuery: "LABORAL"   # sala
    start: 0                 # desplazamiento; 10 resultados por página
    isExact: false
    magistrate: ""
    year: "2024"
    autoSentencia: "SENTENCIA"   # "SENTENCIA" | "AUTO" | "" (ambos)
    order: "NEW_FIRST"           # "NEW_FIRST" | "OLD_FIRST" | ""
    roomTutelas: ""
    addedQueries: []
  }) {
    searchResults { title id ano fechaCreacion autoSentencia doctor leyesOArticulos fiveParaphraseResult onlinePath }
    numOfResults
  }
}
```

**Valores de `typeOfQuery` verificados en vivo (noviembre de 2026, año 2024, solo sentencias):**

| `typeOfQuery` | Resultado | Estructura del `id` (ruta interna) |
|---|---|---|
| `LABORAL` | ✅ 7.272 resultados en bruto | `/var/www/html/Index/LABORAL/{PERMANENTE\|DESCONGESTION}/2024/Dr. X/Sentencias/SL2981-2024.pdf` |
| `CIVIL` | ✅ 216 | `/Index/CIVIL/2024/Dr. X/12.- Diciembre/Sentencias/SC3…` (incluye carpeta de mes) |
| `PENAL` | ✅ 806 | `/Index/PENAL/2024/Dr. X/Sentencia/SP918-2024(56228).docx` (el radicado incluye el número de proceso entre paréntesis) |
| `TUTELAS` | ✅ 28.273 | `/Index/TUTELAS/PENAL/2024/Reserva/Dr. X/Sentencias/STP…` (sub-sala en la ruta: CIVIL/LABORAL/PENAL) |
| `PLENA` | ❌ devuelve `null` | — |

- **Campos útiles:** `title` (nombre del archivo, p. ej. `SL208-2026.pdf`), `id` (ruta interna, idéntica a `onlinePath`; es la clave para pedir el contenido), `ano` (año de la **carpeta**, no siempre correcto, ver 4.6), `fechaCreacion` (fecha del **archivo** en el servidor, **no** la fecha del fallo), `autoSentencia`, `doctor` (magistrado ponente), `leyesOArticulos` (normas citadas, extraídas por la Corte).
- **No hay tema ni subtema oficial**: hay que clasificar por reglas (sección 8).
- **El filtro `roomTutelas` no separa sub-salas en `LABORAL`**: devuelve lo mismo con `PERMANENTE` y con `DESCONGESTION`. La sub-sala se deduce del `id` (`/LABORAL/DESCONGESTION/` o `/LABORAL/PERMANENTE/`). Para otras salas, inspecciona la estructura de rutas y deduce la sub-sala de la misma manera.
- La búsqueda vacía (`query: ""`) devuelve 0 resultados.

### 4.3 Texto completo: `getContentSearch`

```graphql
{
  getContentSearch(previewDocument:{
    id: "<id del resultado>"
    room: "LABORAL"
    text: "de"          # ¡OBLIGATORIO NO VACÍO! (ver abajo)
  }) { contentText title onlinePath }
}
```

- `contentText` es el **texto completo ya extraído, en HTML**: párrafos `<p>`, títulos `<div class="centered-title"><h2 class="tittle-document">…</h2></div>` y resaltados `<mark>`. No hace falta procesar el PDF.
- ⚠️ **Con `text: ""` solo devuelve los títulos de sección** (~350 caracteres). Con cualquier término (p. ej. `"de"`) devuelve el texto completo (~40.000 caracteres), pero envuelve cada coincidencia en `<mark>…</mark>`. Hay que hacer **`unwrap()` de los `<mark>`** antes de convertir a Markdown.
- Conversión: BeautifulSoup → `mark.unwrap()` y `div.centered-title.unwrap()` → `markdownify(html, heading_style="ATX", bullets="-")` → colapsar espacios y saltos triples. Cada `<p>` es una línea del PDF, no un párrafo; es aceptable para RAG.

### 4.4 Enumeración: cómo listar «todas» las providencias de un año

No existe un modo «traer todo». La solución que funcionó:

- `query: "de"` (aparece en prácticamente toda providencia en español), `year`, `autoSentencia`, y paginar `start = 0, 10, 20, …` mientras `start < numOfResults`.
- `numOfResults` cuenta **archivos**, no providencias: la misma providencia suele aparecer como `.pdf` y como `.doc`/`.docx`. **Deduplica por radicado** (título sin extensión) y **prefiere la entrada `.pdf`**. En la práctica, de 2 a 4,5 resultados en bruto equivalen a una providencia.
- **Guarda el avance de la enumeración** en un archivo (`estado_enumeracion/<año>-<tipo>-<sala>.json`, con `completa`, `siguiente_start`, `total` y `documentos`) cada 20 páginas, y súbelo a git. Enumerar un año grande toma 25–50 min (1.000–1.600 páginas × 1,5 s). Sin esto, cada tanda empezaría de cero.
- Una enumeración marcada `completa` no se repite. Para años recientes, en los que la Corte sigue publicando, ofrece `--reenumerar`.

### 4.5 Descarga del original: `/downloadFile`

`POST /downloadFile` con JSON `{"path": "<id>"}` devuelve el binario (PDF o Word). Es opcional (`--con-original`). Para documentos antiguos a veces da 404: el archivo ya no existe en el servidor aunque siga en el índice del buscador.

### 4.6 Particularidades de los datos (errores de la fuente)

- **Año de carpeta equivocado**: 100 sentencias de 2019 (p. ej. `SL1498-2019`) venían en la carpeta `2009`, así que `ano` = 2009. El sufijo del radicado es más confiable: cuando no coincida con `ano`, guarda el del radicado (y conserva el original en otro campo). La versión de referencia no lo corrigió, y el buscador muestra esas sentencias en 2009.
- **Duplicados entre sub-salas**: un mismo radicado (p. ej. `AL7696-2024`) apareció en PERMANENTE y en DESCONGESTION. La clave única debe ser `(corte, radicado, sub_sala)`.
- **Autos con texto incompleto**: muchos autos solo tienen publicada la constancia de notificación y ejecutoria (~600 caracteres) y no el texto del auto. Detéctalos (`"constancia de notificacion"` y longitud < 1.500) y márcalos aparte. No se pueden recuperar por esta vía.
- **Timeouts esporádicos** del backend (lecturas de 30 s, desconexiones del proxy): los reintentos con backoff los resolvieron siempre en el intento siguiente o en la tanda siguiente.
- **Publicación con retraso**: en noviembre de 2026 el buscador tenía 1.390 sentencias laborales de 2025 y 43 de 2026, frente a ~2.900–5.000 de años anteriores. No es un error del descargador.
- **Prefijos de radicado**: `SL` sentencia laboral, `AL` auto laboral, `SC` sentencia civil, `SP` sentencia penal, `STP`/`STC`/`STL` tutelas.

### 4.7 Parámetros de cortesía usados

`User-Agent: DescargadorSentenciasCSJ/0.1 (uso academico/personal)` (sin datos personales). Pausa de 1,5 s entre solicitudes, 5 reintentos con backoff de 2, 4, 8 y 16 s ante errores de red, 429 o 5xx, y timeout de 30 s.

### 4.8 Rendimiento real

~830 sentencias por tanda de 25 min (1 solicitud por sentencia sin original). La Sala Laboral 2012–2026 (39.644 sentencias) tomó unas 50 tandas en total, incluidas las enumeraciones.

---

## 5. Fuente 2: Corte Constitucional (buscador de la Relatoría, HTML)

### 5.1 Endpoints

Base: `https://www.corteconstitucional.gov.co/relatoria/buscador_new/index.php`. Es HTML plano, sin JavaScript necesario. `robots.txt` permite `/relatoria/`.

**a) Enumeración por faceta tipo + año (`accion=searchByAggs`, POST form-urlencoded):**

```python
data = {
    "searchOption": "texto", "buscar_por": "",
    "finicio": "1992-01-01", "ffin": f"{anio}-12-31",
    "ver_formulario": "si", "volver_a": "relatoria",
    "OrderbyOption": "des__score",
    "cant_providencias": 5000, "maxprov": 5000,
    "accion": "searchByAggs",
    "aggs_prov_tipo[]": f"prov_tipo|{ETIQUETA}|0",
    "aggs_prov_f_sentencia[]": f"prov_f_sentencia|{anio}|0",
}
```

- Etiquetas exactas de `prov_tipo`: `Tutela`, `Constitucionalidad`, `Sentencia de unificación`, `Auto`.
- Una sola solicitud trae hasta **5.000** resultados (ningún año/tipo de sentencia supera ese tope; los autos de 2023 llegaron a 3.120).
- Resultados en `<table id="tablet_results"><tbody><tr>`: celda 0 con `<input type="hidden" value="<prov_id>">` y `<a title="Ver providencia" href=".../relatoria/2019/T-621-19.htm">T-621/19</a>`; celda 1 con la fecha de la sentencia; celda 2 con `TEMA: … RESUMEN: …`; celda 3 con la fecha de publicación.
- El radicado se toma del nombre del archivo en el `href` (`T-621-19`, `SU418-19`, `C-447-92`).
- Para ver cuántos hay por tipo en un año: buscar solo con la faceta del año y leer el arreglo JavaScript `var AggsArray = [...]` del HTML (`"prov_tipo|Tutela|364|0"`).

**b) Temas oficiales («titulaciones»):** POST `{"prov_id": "<id>", "accion": "ver_titulacionesXIDprovidencia"}` → `<table id="tablet_titulaciones">`, con filas *Tema (descriptor) | Subtema (restrictor)*. Una providencia puede tener muchas filas; se usó la **primera** como tema/subtema principal y se guardaron todas en el JSON.

**c) Texto:** GET al `href` `.htm`. Viene codificado en `windows-1252` (leer el `charset` del `<meta>`). Se quitan `script`, `style` y `head` y se pasa por `markdownify`. Las líneas partidas por el HTML de Word se unen por bloque.

**d) Ficha de detalle (opcional, no usada):** POST `{"prov_sentencia": "<numero>", "accion": "ver_modal_detalle_providencia"}` → expediente, fechas, ponentes, salvamentos y resuelve.

### 5.2 Particularidades verificadas

- **Huecos en la numeración**: p. ej. la T-017/19 no aparece en el buscador. Su `.htm` existe pero es una **página genérica de ~8,6 KB** sin contenido. Hay que detectarla (respuesta de < 20 KB con < 200 caracteres de texto) y omitirla. El buscador sí lista todo lo publicado.
- **Años sin sentencias de unificación** en el buscador: 2004 y 1992 no tienen esa faceta. No es un error.
- **Sentencias recientes sin titulación**: la Relatoría tarda en asignar temas; ~0,2% quedaron sin tema oficial.
- **Magistrado ponente**: no hay campo estructurado en el listado. Se extrae del texto: (1) la etiqueta `Magistrado(a) Ponente:` / `Magistrado(a) sustanciador(a):`, tomando las palabras siguientes en mayúsculas o con mayúscula inicial y cortando en «Bogotá», «Aprobado», «Referencia», etc.; (2) en su defecto, la firma al final del texto (`NOMBRE EN MAYÚSCULAS` + `Magistrado Ponente|Presidente`). Así quedó sin identificar el ~10%, sobre todo en los años noventa. Es mejorable.
- **Normas citadas**: regex `\b(Ley|Decreto(?:\s+Ley)?|Acto\s+Legislativo)\s+(\d{1,4})\s+de\s+(\d{4})\b`, deduplicadas y limitadas a 40.
- **Sala**: tutela → Sala de Revisión; C y SU → Sala Plena; autos → «Sala Especial de Seguimiento» o «Revisión» según el encabezado.
- **«Exportar a Excel» está bloqueado** por el cortafuegos del sitio (HTTP 500 «The URL you requested has been blocked»).

### 5.3 Reglas del cortafuegos (WAF) — críticas

- El *User-Agent* **debe empezar por un token de navegador** (`Mozilla/5.0 (…)`) y **no puede contener la subcadena `CCBot`**. Si no, responde HTTP 500. Valor que funcionó: `Mozilla/5.0 (compatible; DescargadorJurisprudencia/0.1; investigacion academica)`.
- **No repitas un mismo campo de formulario** (p. ej. dos `aggs_prov_tipo[]` en una solicitud): bloquea por *parameter pollution*. Haz **una consulta por cada combinación (tipo, año)**.

### 5.4 Rendimiento real

~400 sentencias por tanda de 25 min (2 solicitudes cada una: `.htm` + titulaciones). Las 29.454 sentencias de 1992–2026 tomaron unas 75 tandas.

---

## 6. Algoritmo del pipeline (pseudocódigo)

```text
ejecutar(anios, tipos, max_minutos, limite, reenumerar):
    presupuesto = Presupuesto(max_minutos)           # lanza TiempoAgotado al vencer
    si no existe indice.sqlite y hay *_metadata.json: reconstruir_indice()
    inicializar esquema SQLite
    para anio en anios:                              # admitir rangos descendentes "2026-1992"
        para tipo en tipos:
            lista = enumerar(anio, tipo)             # retoma o reutiliza estado_enumeracion/
            para doc en lista:
                si limite alcanzado: parar (INCOMPLETO)
                presupuesto.verificar()
                si (corte, radicado, sub_sala) ya está en el índice: saltar
                try:
                    texto_html = obtener_contenido(doc)
                    markdown   = limpiar_y_convertir(texto_html)
                    clasif     = clasificar(markdown, metadatos)      # o temas oficiales
                    carpeta    = raiz/corte/nivel2/slug(tema)/slug(subtema)
                    escribir <RADICADO>.md (encabezado + "\n---\n\n" + cuerpo)
                    escribir <RADICADO>_metadata.json
                    registrar en SQLite (+ FTS con rowid = id)
                    conn.commit()                    # ¡inmediato, no al final!
                except Exception: log y continuar
    log "ESTADO: COMPLETO" o "ESTADO: INCOMPLETO …"
```

Puntos clave:

- **Commit de SQLite después de cada documento.** La primera versión solo hacía commit al final, y una tanda cortada perdía el registro de todo lo descargado (los archivos quedaban huérfanos).
- **Un error en un documento no detiene la tanda**: se registra y se sigue. La siguiente tanda lo reintenta, porque no quedó en el índice.
- **`reconstruir_indice()`** borra el `.sqlite` y lo regenera desde los `.json` y `.md` (separando encabezado y cuerpo por la primera aparición de `"\n---\n\n"`). Tarda ~1 min por cada 30.000 documentos.
- **`reclasificar()`** vuelve a aplicar las reglas a todo lo descargado sin consultar la fuente: mueve los archivos a la carpeta nueva, actualiza el JSON, el encabezado del `.md` y el índice, y borra las carpetas vacías.

---

## 7. Contrato de datos (formato común para todas las cortes)

Este formato permitió unificar la CSJ y la CC. **Respétalo**, aunque agregues campos propios, para que una app posterior pueda leer cualquier corte.

### 7.1 Estructura de carpetas

```
jurisprudencia/
  <corte-slug>/                 # corte-suprema-sala-laboral, corte-constitucional, ...
    <nivel-2-slug>/             # sub-sala (CSJ) o área del derecho (CC)
      <tema-slug>/
        <subtema-slug>/
          <RADICADO>.md
          <RADICADO>_metadata.json
  indice.sqlite                 # local, NO va a git
estado_enumeracion/             # avance de enumeraciones, SÍ va a git
```

Slug: NFKD → ASCII, minúsculas, `[^a-z0-9]+` → `-`, sin guiones al borde, **recortado a 60 caracteres** (los descriptores oficiales de la CC superan los 200 caracteres y Windows limita la ruta a 260). La app **nunca** debe deducir datos de la ruta: todo va en el JSON.

### 7.2 `<RADICADO>_metadata.json` (UTF-8, `ensure_ascii=False`, indentado con 2 espacios)

| Campo | Tipo | Notas |
|---|---|---|
| `radicado` | str | Igual al nombre del archivo, sin espacios: `SL208-2026`, `T-388-19`, `SU418-19` |
| `corte` | str | Nombre exacto: `"Corte Suprema de Justicia"`, `"Corte Constitucional"` |
| `sala` | str | CSJ: `"LABORAL"`. CC: `"PLENA"`, `"REVISION"` o `"SEGUIMIENTO"` |
| `sub_sala` | str | CSJ: `"PERMANENTE"`/`"DESCONGESTION"`; si no aplica, igual a `sala`. **Nunca vacío** (forma parte de la clave única) |
| `tipo_providencia` | str | `"SENTENCIA"` o `"AUTO"` |
| `ano` | int | Año de la providencia según la fuente |
| `fecha_creacion` | str\|null | CSJ: fecha del archivo en el servidor (no la del fallo). CC: fecha de la sentencia |
| `magistrado_ponente` | str\|null | |
| `area` | str | Área del derecho; para lo laboral usa exactamente `"Derecho Laboral y Seguridad Social"` |
| `tema`, `subtema` | str | `"Otros - Sin clasificar"` / `"Sin subtema"` cuando no hay |
| `puntaje_clasificacion` | int\|null | Coincidencias de palabras clave; `null` si el tema es oficial |
| `leyes_o_articulos` | list[str] | Puede ser `[]` |
| `doc_id_origen` | str | Ruta interna (CSJ) o URL (CC) |
| `fecha_descarga` | str | ISO 8601 UTC |
| *(opcionales CC)* | | `fuente_clasificacion`, `fecha_providencia`, `fecha_publicacion`, `numero`, `tipo_cc`, `prov_id`, `tema_relatoria`, `resumen`, `titulaciones` |

### 7.3 `<RADICADO>.md`

```markdown
# SL208-2026

- **Corte:** Corte Suprema de Justicia
- **Sala:** Sala de Casación Laboral
- **Magistrado ponente:** Dr. Juan Carlos Espeleta Sanchez
- **Fecha:** 2026-04-28T12:58:21Z
- **Tipo de providencia:** SENTENCIA
- **Tema:** Pensiones
- **Subtema:** Régimen de transición y RAIS/RPM
- **Normas citadas:** Decreto 758 de 1990, Ley 100 de 1993

---

(texto completo en Markdown)
```

El separador `\n---\n\n` debe ser la **primera** aparición de esa secuencia en el archivo.

### 7.4 Índice SQLite (derivado, local)

```sql
CREATE TABLE IF NOT EXISTS providencias (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    corte TEXT NOT NULL, sala TEXT NOT NULL, sub_sala TEXT NOT NULL,
    tipo_providencia TEXT, radicado TEXT NOT NULL, ano INTEGER,
    fecha_creacion TEXT, magistrado_ponente TEXT, area TEXT, tema TEXT, subtema TEXT,
    puntaje_clasificacion INTEGER, leyes_o_articulos TEXT,   -- JSON
    doc_id_origen TEXT NOT NULL, ruta_markdown TEXT, ruta_original TEXT,
    ruta_metadata TEXT, fecha_descarga TEXT NOT NULL,
    UNIQUE (corte, radicado, sub_sala)
);
CREATE INDEX IF NOT EXISTS idx_providencias_tema ON providencias (tema, subtema);
CREATE INDEX IF NOT EXISTS idx_providencias_ano ON providencias (ano);
-- rowid de providencias_fts = providencias.id
CREATE VIRTUAL TABLE IF NOT EXISTS providencias_fts USING fts5(
    radicado, tema, subtema, texto_completo,
    tokenize='unicode61 remove_diacritics 2'
);
```

- ⚠️ **No uses una tabla FTS «contentless» (`content=''`) sin fijar el `rowid`**: la primera versión lo hizo y la búsqueda devolvía coincidencias sin poder decir de qué providencia eran. Inserta con `rowid = providencias.id`.
- `remove_diacritics 2` permite buscar `pension` y encontrar «pensión».
- `sqlite3.connect(..., timeout=60)` y `PRAGMA journal_mode=WAL` (lectores concurrentes mientras se descarga).
- Para consultar por radicado, filtra también por `corte` (la clave única empieza por `corte`); si no, la consulta no usa el índice y es muy lenta.

Consulta de ejemplo:

```sql
SELECT p.corte, p.radicado, p.tema, p.ruta_markdown
FROM providencias_fts f JOIN providencias p ON p.id = f.rowid
WHERE providencias_fts MATCH 'estabilidad reforzada' ORDER BY rank LIMIT 20;
```

---

## 8. Clasificación

### 8.1 Si la fuente trae temas oficiales (caso CC)

Úsalos tal cual para `tema`/`subtema` y guarda todas las titulaciones en el JSON. Agrega solo un **nivel superior de área**, asignado por reglas de palabras clave sobre las titulaciones, el TEMA y el RESUMEN. Busca **palabras completas** (`\bpos\b`), no subcadenas: con subcadenas, «pos» coincidía con «posible». Reglas de desempate: gana el área con más coincidencias; ante empate, la primera de la lista; sin coincidencias, `Control de Constitucionalidad Abstracto` si es tipo C y `Otros - Sin clasificar` en los demás casos.

Áreas usadas en la CC: Derechos Fundamentales y Debido Proceso · Control de Constitucionalidad Abstracto · Derecho Laboral y Seguridad Social · Derecho de Familia y Derechos de Niños, Niñas y Adolescentes · Derecho Penal y Sistema Acusatorio · Derecho Administrativo y Función Pública · Derecho Constitucional Económico · Derechos Étnicos y Consulta Previa · Derecho a la Salud · Otros - Sin clasificar.

### 8.2 Si la fuente no trae temas (caso CSJ): reglas de palabras clave

- Estructura de datos: `TAXONOMIA = {tema: {subtema: [frases clave]}}`. El texto y las frases se normalizan (minúsculas, sin tildes) y se cuentan las apariciones con `str.count` (más rápido que regex: ~4 ms por documento).
- Puntaje del tema = suma de sus subtemas, más un bono de +3 por norma citada asociada al tema (`NORMA_A_TEMA`, p. ej. `"ley 100 de 1993" → Pensiones`). Gana el tema con más puntos y, dentro de él, el subtema con más puntos.
- **Respaldo de «Trámite procesal»**: si ningún tema de fondo coincide, se prueban subtemas procesales (deserción del recurso, desistimiento, conflictos de competencia, admisión/rechazo, nulidades, costas, aclaración/adición, recursos contra autos, sucesión procesal, impedimentos, transacción, acumulación, revisión, medidas cautelares). Es esencial si se descargan autos: sin él, el 15% de los autos quedaba sin clasificar; con él, el 0,1%.
- Si tampoco calza: «Texto incompleto en la fuente» (constancias de notificación) u «Otros - Sin clasificar».
- Resultado real en la Sala Laboral: solo 43 de 39.644 sentencias quedaron sin clasificar.

Taxonomía laboral usada (temas y subtemas):

- **Contrato de Trabajo y Contrato Realidad:** contrato realidad y subordinación; tipos de contrato y vinculación; contrato de trabajo (general).
- **Pensiones:** vejez; invalidez; sobrevivientes; régimen de transición y RAIS/RPM.
- **Seguridad Social en Salud y Riesgos Laborales:** salud (EPS); riesgos laborales/ARL.
- **Estabilidad Laboral Reforzada y Fuero:** fuero de salud/debilidad manifiesta; fuero de maternidad; fuero sindical.
- **Terminación del Contrato, Despido e Indemnizaciones:** sin justa causa; justa causa y terminación unilateral; renuncia.
- **Salario, Prestaciones Sociales e Indemnización Moratoria:** salario y factores salariales; prestaciones sociales; indemnización moratoria.
- **Derecho Colectivo del Trabajo:** laudos arbitrales y recurso de anulación; convenciones y pactos; sindicatos y negociación; huelga.
- **Prescripción y Caducidad.**
- **Aspectos Procesales del Recurso de Casación Laboral:** técnica de casación; admisibilidad y procedencia.

### 8.3 Cómo construir la taxonomía para otra área

1. Pídele al usuario sus 8–12 temas principales y, por cada uno, 2–4 subtemas, **con las expresiones que usarían los jueces** (no términos académicos).
2. Agrega las normas emblemáticas de cada tema (`NORMA_A_TEMA`).
3. Descarga una muestra de ~50–100 documentos, clasifica y muéstrale al usuario el reparto y 5 ejemplos de «Otros». Ajusta las frases.
4. Después de la descarga masiva, puedes ajustar las reglas y correr `--reclasificar` sin volver a descargar nada.
5. Recuerda: las reglas fallan en los casos mixtos (se asigna el tema con más coincidencias). El usuario debe saber que la clasificación es orientativa.

Puntos de partida sugeridos para otras áreas (valídalos con el usuario):

- **Familia / NNA:** custodia y cuidado personal, alimentos, visitas, filiación/paternidad, adopción, divorcio y cesación de efectos civiles, unión marital y sociedad patrimonial, violencia intrafamiliar, restablecimiento de derechos (ICBF), sucesiones.
- **Civil / responsabilidad:** responsabilidad contractual, extracontractual, médica, por actividades peligrosas; daño (material, moral, a la vida de relación); nexo causal; seguros; prescripción.
- **Inmobiliario:** compraventa, promesa de contrato, arrendamiento, propiedad horizontal, posesión y prescripción adquisitiva, reivindicatorio, servidumbres, lesión enorme.
- **Administrativo:** nulidad y restablecimiento, reparación directa, controversias contractuales, contratación estatal (licitación, liquidación, incumplimiento), carrera administrativa, responsabilidad del Estado.
- **Ambiental / tierras:** licencias ambientales, consulta previa, restitución de tierras (Ley 1448 de 2011), baldíos, derecho al agua, áreas protegidas.
- **Migratorio:** nacionalidad, PEP/PPT, expulsión, refugio, acceso a salud de migrantes, apatridia.

### 8.4 Clasificación con IA (solo si el usuario tiene presupuesto)

Puede mejorar los casos mixtos y extraer hechos, *ratio decidendi* y normas, pero cuesta por documento y puede equivocarse (confundir *obiter* con *ratio*). Si se usa: hazlo **después** de la descarga, como paso separado y reanudable; estima el costo con una muestra; guarda el resultado en campos nuevos del JSON (no reemplaces los de reglas); y deja claro que requiere verificación humana.

En la versión de referencia la IA no clasifica el corpus: el buscador le pide **fichas neutras** solo de las sentencias que un caso o una línea necesitan, con citas literales que el programa verifica, y las guarda para reutilizarlas (sección 22). Es más barato y más controlable que procesar todo con IA.

---

## 9. Interfaz de línea de comandos (CLI)

```bash
pip install -r requirements.txt            # requests, beautifulsoup4, markdownify
python main.py --anio 2024 --limite 20     # prueba pequeña
python main.py --anio 2015-2024            # rango (también descendente: 2024-2015)
python main.py --anio 2024 --tipo SENTENCIA
python main.py --anio 2020-2012 --max-minutos 25   # tandas que se detienen solas
python main.py --anio 2026-2025 --reenumerar       # traer lo nuevo de años recientes
python main.py --con-original              # también PDF/Word
python main.py --reconstruir-indice        # regenerar SQLite desde los archivos
python main.py --reclasificar              # reaplicar reglas sin descargar
python main.py --corte constitucional --anio 2026-1992 --max-minutos 25
```

Opciones: `--corte`, `--anio`, `--tipo` (repetible), `--limite`, `--forzar`, `--con-original`, `--max-minutos`, `--reenumerar`, `--reclasificar`, `--reconstruir-indice` y `--verboso`. Por defecto **no se descargan autos** (se piden con `--tipo AUTO` o `--tipo A`).

---

## 10. Estructura de código de referencia

```
main.py                       # agrega src/ al path y llama cli.main()
requirements.txt
src/csj_scraper/
  config.py                   # URLs, User-Agent, pausas, salas, rutas
  api_client.py               # GraphQL: search, get_full_content, download_file (+reintentos)
  html_to_markdown.py         # unwrap <mark>, markdownify, limpieza
  taxonomy.py                 # TAXONOMIA, TRAMITE_SUBTEMAS, NORMA_A_TEMA, clasificar()
  db.py                       # esquema, conectar(), registrar_providencia(), FTS rowid=id
  pipeline.py                 # Presupuesto, enumerar_radicados(), procesar_documento(),
                              # ejecutar(), reconstruir_indice(), reclasificar()
  utils.py                    # slugify, radicado_desde_titulo
  cli.py                      # argparse; despacha a csj o cc
src/cc_scraper/
  config.py, cliente.py       # WAF-friendly UA, reintentos
  relatoria.py                # searchByAggs, titulaciones, .htm → Markdown, ponente, normas
  areas.py                    # reglas de área (palabra completa)
  pipeline.py                 # mismo patrón; escribe en el repo de datos aparte
docs/
  ESPECIFICACION_UNIFICACION.md   # contrato de datos común
.gitignore                    # *.pdf, *.doc(x), indice.sqlite*, estado_enumeracion/*.tmp
```

---

## 11. Lecciones aprendidas: errores que no debes repetir

1. **Prometer tiempos sin contar.** La primera estimación fue de horas; la real, decenas de horas. Cuenta primero (sección 13).
2. **Guardar datos fuera de git** en un entorno efímero.
3. **Hacer commit en SQLite solo al final** de la corrida.
4. **Subir el índice SQLite** a git (límite de 100 MB).
5. **FTS contentless sin `rowid`** (sección 7.4).
6. **Lanzar procesos con `nohup … &`** dentro de una tarea en segundo plano: el sistema da la tarea por terminada al instante y no avisa al final. Lanza el comando directamente como tarea en segundo plano.
7. **Clasificar con subcadenas** en vez de palabras completas.
8. **Llamar `getContentSearch` con `text` vacío** (solo devuelve títulos).
9. **Contar `numOfResults` como providencias** (incluye duplicados .pdf/.doc).
10. **Descargar primero y decidir el alcance después**: borrar ~19.000 autos y reescribir el historial costó trabajo. Decide «¿autos sí o no?» en la entrevista.
11. **Poner el correo del usuario en el User-Agent.** No lo hagas.
12. **Usar `pip3` sin verificar** que corresponde al `python3` que ejecuta el programa.
13. **Hacer consultas lentas al índice** sin la columna inicial del índice único (`corte`).

---

## 12. Adaptar a una fuente nueva (Consejo de Estado, otras salas, tribunales)

**No está verificado** en este proyecto: debes explorarlo. Método que funcionó:

1. **Inspección**: abre la página del buscador. Si el HTML trae los resultados, es raspable con `requests` + BeautifulSoup (como la CC). Si solo trae un `<div id="app">` y un bundle JS, es una SPA: descarga el bundle y busca URLs de backend y textos de consultas (`grep -oE "https?://[^\"']+"`, `grep -o "query.\{0,300\}"`), como se hizo con la CSJ.
2. **Prueba manual de 3 operaciones**: (a) listar por año/tipo, (b) obtener el texto completo de un documento y (c) ver si hay temas o metadatos estructurados. Anota los parámetros exactos que funcionaron.
3. **Mide**: cuántos documentos hay por año, si hay tope de resultados por consulta y cómo paginar.
4. **Revisa `robots.txt`** y si hay cortafuegos (respuestas 403/500 al cambiar el User-Agent o al repetir parámetros).
5. **Escribe un informe corto para el usuario**: «la fuente es viable / parcialmente viable / no viable, porque…», con el volumen y el tiempo estimados. Pide confirmación antes de construir.
6. Si no hay una vía automatizable, alternativas: compilaciones PDF oficiales (gacetas), con el trabajo extra de separar providencias, o un navegador *headless* (Playwright) como último recurso.

**Otras salas de la CSJ**: la misma API sirve (`CIVIL`, `PENAL`, `TUTELAS`, sección 4.2). Ajusta la deducción de sub-sala y radicado a la estructura de rutas de cada sala: Civil trae carpeta de mes; Penal trae el número de proceso entre paréntesis en el nombre del archivo; Tutelas trae la sub-sala después de `TUTELAS/` y carpetas como `Reserva`. **Tutelas es enorme** (28.273 resultados en bruto solo en 2024): pregúntale al usuario si de verdad las necesita y de qué sub-sala.

---

## 13. Volumen y tiempos reales (para estimar)

Sala Laboral de la CSJ, solo sentencias (únicas tras deduplicar, según el año que trae la fuente):

| Año | Sentencias | Año | Sentencias | Año | Sentencias |
|---|---|---|---|---|---|
| 2012 | 1.107 | 2017 | 3.060 | 2022 | 3.901 |
| 2013 | 851 | 2018 | 5.213 | 2023 | 3.113 |
| 2014 | 1.138 | 2019 | 5.126 (+100 con año 2009) | 2024 | 2.904 |
| 2015 | 906 | 2020 | 4.750 | 2025 | 1.390* |
| 2016 | 1.013 | 2021 | 5.029 | 2026 | 43* |

\* Publicación aún incompleta en noviembre de 2026. Nota: la lista del buscador de un año puede incluir providencias que la fuente asigna a otro año (la de 2021 trajo 6.552, de las cuales 1.523 ya venían en la de 2022). Por eso se deduplica por radicado y no por año.

Corte Constitucional 1992–2026: 21.262 tutelas, 7.532 de constitucionalidad y 660 de unificación (~500–1.300 tutelas por año). Los autos (excluidos) sumaban otros ~8.500 solo entre 2022 y 2026.

Espacio: ~45 KB por sentencia de la CSJ y ~90 KB por sentencia de la CC en Markdown + JSON. En GitHub se comprime a ~¼.

Fórmula de estimación: `tiempo ≈ (páginas_de_enumeración + documentos × solicitudes_por_documento) × 1,5 s`.

---

## 14. Plan de construcción del descargador por fases (con criterios de aceptación)

| Fase | Entregable | Criterio de aceptación |
|---|---|---|
| 0. Entrevista | Resumen confirmado por el usuario | El usuario dijo «sí, eso» |
| 1. Exploración | Informe de viabilidad de la fuente | Las 3 operaciones (listar, texto, metadatos) funcionan en vivo |
| 2. Conteo | Tabla de volumen por año y tipo + estimación de tiempo y espacio | El usuario aprobó el alcance |
| 3. Esqueleto | Repo con `.gitignore`, `requirements.txt`, módulos vacíos y README | Se instala y `--help` funciona |
| 4. Muestra | 5–20 documentos de punta a punta | El usuario revisó 2–3 `.md` y la clasificación |
| 5. Robustez | `--max-minutos`, enumeración guardada, commit inmediato, `--reconstruir-indice` | Una tanda cortada a propósito retoma sin perder nada |
| 6. Volumen | Tandas + `push` tras cada una | Log sin errores; conteo del índice = archivos en disco = listas de la fuente |
| 7. Verificación | Informe final (totales por año/tema, sin clasificar, faltantes) | 0 faltantes frente a las listas guardadas |
| 8. Documentación | README para el usuario no técnico | Explica dónde están los datos y cómo actualizar |

### 14.1 Verificación final (el script debe calcular esto)

- `COUNT(*)` del índice = número de `*_metadata.json` en disco = filas de la tabla FTS.
- Por cada lista en `estado_enumeracion/`: cuántos radicados no están en el índice (debe ser 0, salvo páginas genéricas o errores explicados).
- Reparto por año, tipo, sub-sala y tema; número de «Otros - Sin clasificar».
- Ningún `.pdf`, `.doc` ni `.sqlite` en git; ningún archivo de más de 100 MB.

---

## 15. Consideraciones jurídicas y éticas

- Las sentencias son **documentos públicos**, pero pueden contener datos personales. Las tutelas sensibles suelen venir anonimizadas por la propia Corte; no intentes revertir esa anonimización. Si el usuario va a publicar el repositorio, recuérdale la Ley 1581 de 2012 (protección de datos personales).
- La clasificación por reglas y cualquier extracción con IA son **orientativas**: ninguna ficha o regla de decisión extraída automáticamente debe citarse en una actuación sin verificación humana del texto original.
- Respeta las condiciones de uso de cada sitio, el ritmo de solicitudes y `robots.txt`. Si un sitio bloquea el acceso automatizado, no intentes evadir el bloqueo: informa al usuario.
- Menciona siempre la fuente oficial y la fecha de descarga (`doc_id_origen`, `fecha_descarga`).

---

# Parte II — El buscador (app local)

## 16. Qué es el buscador y qué principios lo sostienen

Una app que se instala en el computador del usuario (Windows 10 u 11 con instalador; Mac y Linux por comandos) y se usa desde el navegador en `http://localhost:8000`. Lee los `.md` y `.json` de la Parte I, los une en una sola base y ofrece tres pestañas: **Buscador**, **Mis casos** y **Líneas**, más **Configuración** (clave de la IA). Varias personas pueden usarla desde la red de una oficina.

Principios de diseño. Respétalos aunque cambies todo lo demás:

1. **Todo local.** No hay servidores propios ni suscripciones. La base de sentencias y la red de citas son **derivadas** y se reconstruyen; el trabajo del usuario (casos, líneas, clave) vive en archivos aparte que ninguna actualización borra.
2. **Dos capas.** La **capa determinista** (sin IA, mismo resultado siempre) busca, extrae la red de citas, lee fechas, salas, ponentes y votos, calcula el peso de cada sala, el estado de una línea y la similitud de hechos, y **comprueba cada cita literal**. La **capa interpretativa** (IA) formula problemas, hace fichas, compara, ubica y argumenta, siempre bajo los controles de la primera.
3. **La regla de oro.** La IA **nunca lee una sentencia con el caso en la cabeza**: primero describe cada sentencia sin conocer el caso (ficha neutra) y solo después compara la ficha con el caso. Todo lo que afirma de una sentencia trae una cita literal que el programa busca en el texto. Motivo: en la primera versión la IA leía caso y sentencia a la vez y los «acomodaba» (marcaba como favorable una tutela negada, atribuía reglas que el fallo no decía, citaba sentencias que no había revisado).
4. **Lo calculable lo calcula el programa**, no la IA: similitud, peso de la sala, estado de la línea, cupos por corte, recencia.
5. **La IA es opcional.** Sin clave, todo lo determinista funciona y Mis casos y Líneas tienen un modo sin IA.
6. **Usuario no técnico.** Instalación con doble clic, mensajes de error en lenguaje sencillo y accionables, nada de consola salvo la ventana del servidor.

## 17. Arquitectura y archivos

**Stack:** Python ≥ 3.10 (con FTS5 en su SQLite), FastAPI + uvicorn, SQLite, interfaz en HTML + CSS + JavaScript sin dependencias ni compilación (una sola página; el estado va en la URL: `vista`, `caso`, `linea`, `ver`, `q`, para que «atrás» y los enlaces funcionen), `markdown` para mostrar el texto, `python-docx` y `openpyxl` para exportar. La IA se llama por HTTP con `urllib`, sin SDK.

```
app/
  config.py               rutas (BASE_DIR, datos/), fuentes (ZIP de GitHub) y puerto 8000
  preparar_datos.py       lee los ZIP sin descomprimir -> datos/jurisprudencia.sqlite
  busqueda.py             consultas FTS5, filtros, facetas, fragmentos, radicados
  texto.py                limpieza del texto (PDF de la CSJ, secciones, HTML seguro)
  servidor.py             API (FastAPI) y páginas; documentación automática en /api/docs
  ia.py                   conexión con DeepSeek y lector tolerante de JSON
  fichas.py               fichas neutras con citas verificadas (caché)
  precedentes.py          análisis de un caso (con IA o por palabras clave)
  casos.py                usuarios, casos, análisis, guardadas, historial y líneas
  informes.py             informe del caso en Markdown
  citas.py                red de citas y votos particulares (sin IA)
  lineas.py               líneas jurisprudenciales (López Medina)
  exportar.py             línea a Word y Excel
  instalar.py             pasos de instalación que corren con Python
  actualizar_programa.py  actualiza solo app/ desde GitHub
  web/                    index.html, app.js, casos.js, analisis.js, lineas.js, estilos.css
  windows/                instalador y lanzadores .bat (+ ZIP del instalador)
  requirements.txt        fastapi, uvicorn, markdown, python-docx, openpyxl
tests/test_app.py
```

**Archivos en `datos/`:**

| Archivo | Contenido | ¿Se puede regenerar? |
|---|---|---|
| `jurisprudencia.sqlite` | Base unificada (metadatos, textos, índice) | Sí (sección 18) |
| `citas.sqlite` | Red de citas | Sí (sección 20) |
| `cache_ia.sqlite` | Fichas neutras ya pagadas | Sí, pero cuesta dinero: consérvalo |
| `casos.sqlite` | Usuarios, casos, análisis, guardadas, historial, líneas | **No: es el trabajo del usuario** |
| `configuracion_ia.json` | Clave y modelo de la IA | No (la clave la pone el usuario) |
| `registro_ia.log` | Fallas de la IA para diagnóstico | — |

**API principal:** `/api/estado`, `/api/buscar`, `/api/providencia/{id}` (+ `/md`); `/api/ia/estado`, `/api/ia/config` y `/api/ia/probar` (estas dos, **solo desde el propio computador**); `/api/usuarios`; `/api/casos` (CRUD), `/api/casos/{id}/analizar`, `/api/analisis/{id}`, `/api/casos/{id}/guardadas`, `/api/casos/{id}/informe`; `/api/citas/estado` y `/api/citas/construir`; `/api/lineas` (CRUD), `/api/lineas/{id}/construir`, `/api/lineas/{id}/word` y `/excel`. Los análisis y las líneas corren en hilos de fondo; la interfaz consulta el avance. Al arrancar, el servidor marca como interrumpidos los análisis que quedaron a medias.

## 18. Base unificada (`preparar_datos.py`)

- **Fuente:** el ZIP que GitHub genera para cada rama de datos (`https://codeload.github.com/<repo>/zip/refs/heads/<rama>`). Se lee **sin descomprimir** con `zipfile`, recorriendo los `*_metadata.json` y su `.md`. Así se evitan las rutas largas de Windows y se ahorra disco. Al terminar, los ZIP se borran.
- **Esquema:**

```sql
CREATE TABLE providencias (
    id INTEGER PRIMARY KEY, corte TEXT NOT NULL, corte_clave TEXT NOT NULL,   -- 'cc' | 'csj'
    sala TEXT, tipo TEXT, radicado TEXT NOT NULL, numero TEXT, ano INTEGER, fecha TEXT,
    ponente TEXT, area TEXT, tema TEXT, subtema TEXT, normas TEXT, resumen TEXT,
    titulaciones TEXT, radicacion TEXT, url_fuente TEXT, caracteres INTEGER
);
CREATE TABLE textos (id INTEGER PRIMARY KEY, md BLOB NOT NULL);   -- Markdown comprimido con zlib (nivel 6)
CREATE VIRTUAL TABLE fts USING fts5(
    radicado, ponente, temas, texto,
    content='', tokenize='unicode61 remove_diacritics 2'          -- sin copia del texto; rowid = providencias.id
);
CREATE TABLE meta (clave TEXT PRIMARY KEY, valor TEXT);
-- índices: (corte_clave, ano), ano, area, tema, tipo, ponente, radicado
```

- El texto se guarda **una sola vez**, comprimido, y el índice FTS no lo copia (`content=''`, insertando con `rowid` = `providencias.id`). Con las 69.098 sentencias la base ocupa unos 2,9 GB y se arma en 10 a 20 minutos.
- **Fecha:** en la CSJ, `fecha_creacion` es la fecha del archivo en el servidor, no la del fallo; extrae la fecha del texto («Bogotá, D. C., veinticinco (25) de marzo de dos mil tres») y usa la del JSON solo como respaldo.
- **Ponente:** normaliza variantes del mismo nombre (con o sin «Dr./Dra.», mayúsculas, tildes): agrupa por una clave sin tildes ni títulos y muestra la forma más frecuente. Quita «Dr.», «Dra.», «Doctor(a)» al inicio.
- **Año:** si el sufijo del radicado no coincide con `ano`, usa el del radicado (sección 4.6).
- **Radicación** (número de proceso): extráela del texto; permite buscar una sentencia por su número de proceso además de por su radicado.
- Antes de construir, comprueba que el SQLite de Python trae FTS5 (`CREATE VIRTUAL TABLE t USING fts5(x)` en memoria); si no, pide instalar Python 3.12.

## 19. Búsqueda y lector

**Sintaxis para el usuario:** palabras sueltas (deben aparecer todas), `"frase exacta"`, `-palabra` para excluir, `O` para alternativas (`fuero O estabilidad`), `pensiona*` por prefijo, tildes indiferentes, y un radicado (`T-760/08`, `SU-214/16`, `SL1234-2020`) para ir directo.

**Traducción a FTS5** (`a_consulta_fts`):
- Quita tildes y signos que FTS5 interpreta; cada palabra va entre comillas.
- Las alternativas con `O` se agrupan entre paréntesis y **el AND debe ser explícito**: `"pension" AND ("fuero" OR "estabilidad")`. Sin el AND, FTS5 da error de sintaxis. La primera versión descartaba esas consultas sin avisar; ahora toda consulta fallida se registra y se muestra.
- Las exclusiones van al final como `NOT "palabra"`; una consulta solo negativa no es válida.
- Orden: `bm25(fts, 10.0, 5.0, 3.0, 1.0)` (radicado, ponente, temas, texto) o por fecha.

**Filtros y facetas:** años (histograma clicable), corte, sala, tipo, tema y ponente; cada faceta se cuenta con los demás filtros aplicados. **Fragmentos** de unos 360 caracteres alrededor de los términos, con resaltado que ignora tildes.

**Lector** (`texto.py`):
- En la CSJ cada `<p>` del HTML de origen era una línea del PDF: **reúne las líneas en párrafos** y quita los encabezados de página que se repiten (p. ej. códigos de formato como «SCLAJPT-10 V.00»).
- Detecta los títulos de sección (ANTECEDENTES, CONSIDERACIONES, RESUELVE…) para armar un índice lateral.
- Al convertir a HTML, **escapa `<`** y elimina las imágenes Markdown que venían del Word de origen.
- Botones: copiar la cita, descargar `.md` (útil para pasar la sentencia a otra IA), buscar dentro del texto y guardar en un caso.
- CSS: `[hidden] { display: none !important; }`. Sin esto, un overlay con `display: flex` ignoraba el atributo `hidden` y tapaba la página.

## 20. Red de citas (`citas.py`, determinista)

Extrae del texto completo, **notas al pie incluidas**, cada sentencia citada y la normaliza al formato de radicado de la base.

```python
_ANO = r"(?:de\s+|del\s+año\s+|/|-|–)\s*(\d{4}|\d{2})\b"
RE_CC = re.compile(r"(?<![A-Za-z])(SU|T|C)\s?[-–.‑]?\s?(\d{1,4})\s?([A-Ca-c])?\s*" + _ANO)
RE_CSJ = re.compile(r"(?<![A-Za-z])(SL|STL|AL|SP|STP|SC|STC)\s?(\d{1,6})\s?(?:-|–|\s+de\s+)\s?((?:19|20)\d{2})\b")
RE_CSJ_ANTIGUA = re.compile(   # «CSJ SL, 25 mar. 2003, rad. 20026»
    r"(?:CSJ\s+(?:SL|AL)[,\s]+)?(\d{1,2})\s+(ene|feb|mar|abr|may|jun|jul|ago|sep|oct|nov|dic)[a-z]*\.?\s+(?:de\s+)?((?:19|20)\d{2})"
    r"[,\s]+rad(?:icaci[oó]n)?\.?\s*(?:n\.?\s*[°º]?\s*|No\.?\s*)?(\d{4,6})", re.I)
RE_LLAMADA = re.compile(r"\[\[(\d+)\]\]\(#_ftn(\d+)\)")      # llamada a nota en el Markdown de la CC
RE_NOTA = re.compile(r"\[\[(\d+)\]\]\(#_ftnref(\d+)\)")      # comienzo del texto de la nota
```

- Normalización: `T-760 de 2008`, `T-760/08` → `T-760-08`; `SU-061 de 2023`, `SU.061/23` → `SU061-23`; letras (`T-999A-05`) se conservan. La forma antigua de la CSJ se guarda como `rad:NNNNN` y se resuelve contra los radicados antiguos de la base, que tienen la forma `NNNNN(dd-mm-aa)`.
- Cada cita registra si está **en una nota** (la cita de una nota se ubica en el lugar de su llamada) y **en qué sección** (antecedentes, consideraciones, decisión o salvamento), según los títulos detectados. Las citas que solo aparecen en antecedentes o en salvamentos pesan menos para una línea.
- **Votos particulares:** detecta salvamentos y aclaraciones de voto («SALVAMENTO DE VOTO», «ACLARO EL VOTO»…) y quién los firma.
- Esquema (`datos/citas.sqlite`): `citas(origen_corte, origen_radicado, origen_ano, destino_corte, destino_radicado, veces, en_nota, en_consideraciones, en_antecedentes, en_salvamento)` con índices por origen y por destino.
- Funciones: `citadas_por` (hacia atrás), `que_la_citan` (hacia adelante), `resolver` (¿está en la base?) y `contexto` (el fragmento literal donde ocurre la cita).
- Con 69.098 sentencias salen 1.173.493 relaciones en unos 7 a 8 minutos. Se construye en la instalación y en cada actualización de sentencias, o desde la pestaña Líneas.

## 21. Conexión con la IA (`ia.py`)

- **Proveedor de referencia:** DeepSeek, API compatible con OpenAI (`https://api.deepseek.com/chat/completions`). Modelos: `deepseek-chat` (por defecto, rápido) y `deepseek-reasoner`. Variables opcionales: `DEEPSEEK_API_KEY`, `BUSCADOR_IA_MODELO`, `BUSCADOR_IA_URL` (sirve para otro proveedor compatible o para un servidor falso de pruebas).
- **Salida JSON:** `response_format: {"type": "json_object"}`, `temperature` 0,1 y un mensaje de sistema que exige solo JSON válido.
- **Respuestas cortadas:** si `finish_reason` es `length`, repite con más tokens (×2) hasta el tope del modelo (8.000 en `deepseek-chat`, 32.000 en el que razona); hasta 3 intentos; al final, intenta **reparar** el JSON cortado (cerrar cadenas, listas y objetos).
- **Lector tolerante** (`leer_json`): quita marcas internas que a veces llegan en la respuesta (`<|endoftext|>`, `<｜end▁of▁sentence｜>`, bloques `<think>…</think>`, cercas de código); normaliza comillas tipográficas y caracteres de control **solo fuera de las cadenas**; `json.loads(..., strict=False)`; acepta una lista en la raíz como `{"_lista": [...]}`; respaldo con `ast.literal_eval`. **No aceptes un fragmento interno** de un objeto cortado como si fuera la respuesta: repara el objeto completo o falla.
- **Errores:** una excepción propia con un indicador de si el usuario puede hacer algo («La cuenta de DeepSeek no tiene saldo. Recárgala en platform.deepseek.com», «La clave no es válida»). Nunca muestres JSON ni trazas al usuario. Cada falla de lectura se anota en `datos/registro_ia.log` (motivo de fin, intento, primeros caracteres): fue la única forma de diagnosticar un error que solo ocurría en el computador de una oficina.
- **Prueba de conexión** mínima (una respuesta corta) al guardar la clave; si hay respuesta, la conexión funciona.
- **Clave:** se pega en Configuración y se guarda en `datos/configuracion_ia.json`. Los endpoints que la cambian o la prueban **solo aceptan solicitudes desde 127.0.0.1**; en modo red los demás usan la IA pero no ven ni cambian la clave.
- Paralelismo moderado (6 hilos) y conteo de tokens de entrada y salida por análisis, visible para el usuario.
- **Privacidad:** a la IA se envían los hechos del caso y extractos de sentencias públicas, nunca la base completa. Advierte en la interfaz que no se escriban nombres, cédulas ni datos que identifiquen a las personas.

## 22. Casos y búsqueda de precedentes (`casos.py`, `fichas.py`, `precedentes.py`)

**Modelo de datos** (`datos/casos.sqlite`): `usuarios` (solo nombre, sin contraseña), `casos` (título, hechos, pretensiones, parte representada, cortes, años, prioridad a recientes), `analisis` (estado, avance, resultado JSON, tokens), `guardadas` (por corte y radicado, con nota; también las descartadas), `historial` (quién hizo qué y cuándo) y `lineas`. Migra columnas nuevas con `ALTER TABLE` al arrancar, sin perder datos.

**El análisis con IA, en seis pasos:**

1. **Planteamiento.** La IA lee el caso y devuelve el problema jurídico, de 3 a 8 hechos determinantes (sin nombres propios), los datos que faltan y podrían cambiar el análisis, y de 2 a 6 **cuestiones** que el caso debe resolver (C1…Cn, de la más determinante a la menos, incluidas las previas: prescripción, procedencia, legitimación, competencia, carga de la prueba). Cada cuestión trae 2 a 4 consultas de búsqueda en la sintaxis de la sección 19, una estrecha (hechos) y una amplia (la regla), con el vocabulario de cada corte.
2. **Candidatas.** Por cada cuestión y por cada corte se corren las consultas en la base local (30 resultados por consulta). Se reparten **en ronda**, con **cupo propio por corte** (sin esto, las tutelas de la CC desplazaban a la Sala Laboral) y por cuestión, hasta 40 candidatas (80 en búsqueda amplia). Se excluyen las descartadas por el usuario en ese caso. Con «prioridad a recientes», el puntaje se multiplica por `0.5 ** (antigüedad_en_años / 10)`.
3. **Fichas neutras** (sin el caso). Por cada candidata, un **extracto amplio** por secciones: hechos (hasta 5.000 caracteres), problema jurídico (1.200), análisis de la Corte (6.500, priorizando el «caso concreto») y decisión (2.500). En la CSJ primero se reúnen las líneas del PDF. La IA devuelve: hechos; resultado (`concede`, `niega`, `improcedente`, `casa`, `no_casa`, `exequible`…), a quién favorece y su cita literal; si decidió el fondo; y reglas con su papel (`ratio`, `reiteracion`, `obiter`) y su cita literal. Cada cita se **verifica** (ver abajo). La ficha se guarda en `cache_ia.sqlite` por (corte, radicado, versión) y se reutiliza en cualquier caso.
4. **Comparación** (lotes de 5 fichas). Con la ficha, no con el texto crudo, la IA confronta cada hecho determinante del caso: `coincide`, `difiere` o `no_consta`, con una nota; indica qué cuestiones resuelve la sentencia y una pertinencia de 0 a 100 con criterios escritos en el prompt (si no decide el fondo, máximo 40; una regla de reiteración u obiter no justifica más de 59). **No puede cambiar el resultado ni las reglas de la ficha.** La similitud la calcula el programa: `round(10 × (coinciden − 0,25 × difieren) / n_hechos)`, acotada de 0 a 10. Se muestran como precedentes las de pertinencia ≥ 40.
5. **Por cuestión** (hasta 8 precedentes cada una): qué dice la jurisprudencia encontrada, argumentos para la parte representada con su apoyo, la objeción previsible, lo que alegará la contraparte, lo que hay que verificar en el expediente y los vacíos. Solo puede citar radicados de la lista.
6. **Revisión crítica:** una pasada por tema (¿algún argumento perjudica a la propia parte?, ¿se atribuye a una sentencia algo que su ficha no dice?) y otra de coherencia global (¿una tesis que ayuda en una cuestión hace caer otra?).

**Verificación de citas** (`Verificador`): normaliza texto y cita (minúsculas, sin tildes, solo letras y números); parte la cita en segmentos por elipsis (`...`, `[…]`); cada segmento de 4 o más palabras debe estar **literal** en la sentencia o compartir al menos el **85 %** de sus fragmentos de 4 palabras; en total, al menos 6 palabras comprobadas. La interfaz muestra ✓ con enlace al pasaje («ver en el texto») o ⚠.

**Citas fuera de lista:** en los textos de la IA, todo `[radicado]` que no esté entre las sentencias revisadas se marca en rojo como no verificado. Usa una expresión que reconozca solo radicados (`T-760-08`, `SU061-23`, `SL1234-2020`, radicados antiguos de 5 o 6 dígitos): la primera versión marcaba «[art. 26]» como sentencia.

**Sin IA:** palabras clave del caso (frecuentes en el caso, no demasiado comunes en la base) → misma búsqueda con cupos → orden por coincidencia, sin explicaciones.

**Lo demás:** guardar en el caso con notas o marcar «No sirve» (no vuelve a aparecer en ese caso); informe en Markdown (hechos, temas, argumentos y precedentes con su cita verificada; nombre de archivo sin tildes); historial.

**Prompts:** mensaje de sistema de relator neutral («no interpretas a favor de nadie, no completas lo que el texto no dice, copias las citas literalmente»); esquema JSON explícito con valores permitidos; reglas escritas para cada puntaje; prohibición de citar fuera de la lista. Valida y depura cada respuesta (valores fuera del conjunto permitido → `otro`; listas vacías; textos demasiado largos).

## 23. Líneas jurisprudenciales (`lineas.py`, `exportar.py`)

Sigue el método de López Medina, con **una línea por corte** y los puntos de contacto entre ellas.

1. **Entrada:** un problema jurídico en texto, o el radicado de una sentencia (`T-076-24`, `SU-061 de 2023`, `SL1152-2023`), que pasa a ser el punto arquimédico de su corte.
2. **Planteamiento** (el usuario lo ajusta antes de construir): problema en términos fácticos, **polo A** y **polo B** (las dos respuestas extremas), patrón fáctico, consultas y **punto arquimédico de cada corte** (la sentencia más reciente con el mismo patrón, elegida por la IA entre 12 candidatas por corte). Sin IA: en la CC se buscan frases de tema de las titulaciones; en la CSJ, términos de frecuencia media del análisis de la Corte (palabras que aparecen en al menos ~150 sentencias pero no en casi todas).
3. **Nicho citacional** (determinista, por corte): nivel 1 = todo lo que cita el punto arquimédico y está en la base; niveles siguientes = solo lo que citan **al menos dos** sentencias del nicho (máximo 25 por nivel). Las más citadas son los **puntos nodales**. Las citadas que no están en la base se listan aparte («citadas, no están en la base»).
4. **Prospectiva:** sentencias posteriores que citan al punto arquimédico o a los nodales (sin contar las citas que solo aparecen en salvamentos), hasta 12.
5. **Selección:** 30 sentencias (60 en modo amplio), con **cupo por corte en ronda** (una prueba dio 26 de la CC contra 4 de la CSJ sin cupo).
6. **Ubicación** (IA, lotes de 5, sobre fichas neutras): posición de 1 (polo A) a 5 (polo B) o «no aborda», el apartado, una **cita literal verificada**, cómo usa a las demás sentencias de la línea (fundamento, reiteración, mención, distinción, apartamiento) y la marca **«no fija línea»** cuando decidió por técnica de casación, razones procesales o hechos particulares y su doctrina aparece solo de paso.
7. **Clasificación y balance** (IA, citando solo sentencias de la línea): fundadora, hito (consolidadora, modificadora o reconceptualizadora), confirmadora; doctrina vigente, evolución de subreglas, vacíos, sentencia dominante; relación entre las cortes y subregla de derecho.
8. **Diagnóstico determinista:**
   - **Peso de la sala:** CC: SU y C = Sala Plena; T = Sala de Revisión, subordinada a las SU. CSJ: Sala de Casación Laboral permanente = fija y cambia la jurisprudencia; **Salas de Descongestión = la aplican pero no pueden cambiarla (Ley 1781 de 2016)**: si la IA clasifica una de ellas como hito modificadora, el programa la baja a confirmadora.
   - **Estado de la línea** (sin las que «no fijan línea»; ventana de 5 años contados desde la sentencia más reciente; posiciones 1–2 = lado A, 4–5 = lado B): *insuficiente* (menos de 2 ubicadas), *en tensión* (en la ventana hay sentencias en ambos lados), *cambio reciente* (la mayoría de la ventana está del lado opuesto a la mayoría anterior), *pacífica* (en los demás casos).
   - **Puntos de contacto:** los pasajes literales en que una corte cita a la otra, notas al pie incluidas.
9. **Pantalla:** estado de cada línea con la fecha de la última sentencia, gráfico tiempo contra posición (forma del punto según la clasificación, relleno según el peso), tabla al estilo López Medina, balance, nicho, prospectiva, contactos y la ficha de cada sentencia con su cita (✓/⚠) y sus votos particulares.
10. **Exportación:** Word (carta, márgenes de 2,5 cm, Arial 11, apartados del método, gráfico como tabla «Polo A | 1 2 3 4 5 | Polo B») y Excel (hojas «Matriz», «Citas» y «Gráfico»). Nombres de archivo solo con ASCII. Si el usuario tiene un formato propio de ficha o de línea, pídeselo y úsalo.

## 24. Instalación, uso en red y actualización (Windows)

- **Distribución:** un ZIP pequeño con `instalar_buscador.bat`. **No distribuyas el `.bat` suelto**: si se guarda desde el navegador con Ctrl + S queda como `.txt` y al abrirlo solo aparece el Bloc de notas. El usuario descarga el ZIP, «Extraer todo» y doble clic; si Windows avisa «Windows protegió su PC»: Más información → Ejecutar de todas formas.
- **Los `.bat` deben tener finales de línea CRLF** (`.gitattributes` con `*.bat -text` para que git no los cambie), `chcp 65001` al inicio y mensajes sin tildes.
- **Pasos del instalador:**
  1. Python ≥ 3.10 (`py -3` o `python`); si falta, `winget install -e --id Python.Python.3.12 --scope user`, sin pedir permisos de administrador.
  2. Descarga el ZIP del código con `curl.exe` desde codeload y extrae **solo** la carpeta `app/`.
  3. Crea un entorno virtual (`.venv`) e instala `app/requirements.txt`.
  4. `python -m app.instalar`: verifica FTS5, copia los lanzadores, crea el acceso directo en el escritorio (PowerShell + `WScript.Shell`), descarga los ZIP de datos, arma la base (sección 18), borra los ZIP y arma la red de citas (sección 20).
- **Carpeta corta:** `%USERPROFILE%\BuscadorJurisprudencia` (Windows limita las rutas a 260 caracteres). Necesita unos 5 GB libres durante la instalación y luego ocupa unos 3 GB; tarda entre 15 y 30 minutos, más unos 8 de la red de citas.
- **Lanzadores:** `iniciar.bat` (servidor en 127.0.0.1:8000 y abre el navegador; se cierra cerrando la ventana), `iniciar_en_red.bat` (escucha en la red local y muestra la dirección, p. ej. `http://192.168.1.20:8000`; el Firewall de Windows debe permitirlo solo en **redes privadas**).
- **Actualizar sentencias:** `actualizar.bat` vuelve a bajar código y datos y reconstruye la base y la red de citas (30 a 45 minutos). Nunca toca `casos.sqlite`, `cache_ia.sqlite` ni la configuración.
- **Actualizar solo el programa:** `actualizar_programa.bat` → `app/actualizar_programa.py`, menos de un minuto: pide a la API de GitHub el último commit de la rama, lista los archivos de `app/` **en ese commit exacto** (para no mezclar versiones), compara la huella SHA-1 de git de cada archivo local (`sha1(b"blob <tamaño>\0" + contenido)`) con la remota, baja solo los distintos desde `raw.githubusercontent.com/<repo>/<commit>/<ruta>`, reinstala librerías si cambió `requirements.txt` y actualiza los `.bat`. Funciona sin autenticación solo si el repositorio es público (límite de 60 consultas por hora); para un repositorio privado hay que resolver el acceso de otra forma.
- Cualquier operación que reemplace la base debe pedir que se cierre antes la ventana del buscador (Windows no deja reemplazar un archivo abierto).

## 25. Pruebas, lecciones aprendidas y plan por fases

**Pruebas que debes tener:**
- Pruebas automáticas (`tests/test_app.py`, 17 en la referencia): traducción de consultas FTS (con `O`, exclusiones, prefijos), extracción y normalización de citas (CC, CSJ, forma antigua, notas al pie), verificador de citas, validación de fichas, votos particulares, estado de la línea y lector de JSON con respuestas reales defectuosas.
- **IA simulada:** un servidor local falso, compatible con la API, con modos de falla (respuestas cortadas por `length`, marcas internas, JSON casi válido), apuntado con `BUSCADOR_IA_URL`. Permite probar todo el flujo sin gastar saldo. La IA real la prueba el usuario.
- Recorrido de la interfaz con un navegador automatizado (Playwright) y capturas.
- Una base pequeña de prueba (unos cientos de sentencias) para iterar rápido.

**Lecciones aprendidas (no las repitas):**
1. Dejar que la IA lea el caso y la sentencia a la vez: acomoda las sentencias. → Fichas neutras + comparación separada.
2. Extractos demasiado cortos: la IA inventa lo que no ve. → Extracto amplio por secciones.
3. Dejar que la IA ponga la similitud «a ojo». → La calcula el programa.
4. No verificar las citas. → Verificador con enlace al pasaje.
5. Una sola bolsa de candidatas para todas las cortes. → Cupos por corte (también en las líneas).
6. Consultas FTS con `O` sin AND explícito, descartadas en silencio. → AND explícito y consultas fallidas visibles.
7. Marcar cualquier `[…]` como cita de sentencia. → Expresión que reconoce solo radicados.
8. Límites de tokens bajos y lectura frágil del JSON. → Repetir según `finish_reason`, subir topes, reparar, lector tolerante.
9. Aceptar un fragmento interno de un JSON cortado. → Exigir el objeto completo.
10. Mensajes como «la respuesta no se pudo interpretar» sin registro. → Mensajes neutros y `registro_ia.log`.
11. Distribuir el `.bat` suelto. → ZIP.
12. `.bat` con finales LF. → CRLF y `*.bat -text`.
13. Un overlay con `display: flex` que ignora `hidden`. → `[hidden] { display: none !important; }`.
14. Propuestas sin IA con palabras raras de los hechos. → Frases de tema (CC) y términos de frecuencia media (CSJ).
15. Confiar en el año que trae la fuente. → Verificarlo con el radicado.

**Plan por fases (continúa el de la sección 14):**

| Fase | Entregable | Criterio de aceptación |
|---|---|---|
| 9. Base unificada | `preparar_datos.py` y base SQLite | N.º de sentencias en la base = N.º de `*_metadata.json`; 5 radicados conocidos se encuentran |
| 10. Búsqueda y lector | API + pestaña Buscador | El usuario busca 3 o 4 sentencias que conoce y las encuentra y lee bien |
| 11. Instalador | ZIP + `.bat` + `instalar.py` | Instalación limpia en el computador del usuario, con acceso directo |
| 12. Conexión con la IA | Configuración, prueba de conexión, lector tolerante | La clave se guarda sin pasar por el chat; errores comprensibles; pruebas con IA simulada |
| 13. Casos | Fichas, comparación, cuestiones, revisión, informe | El usuario revisa un caso real anonimizado: las citas muestran ✓ y llevan al pasaje; ninguna sentencia aparece con un resultado distinto del que tuvo |
| 14. Red de citas y líneas | `citas.py`, `lineas.py`, exportación | Una línea que el usuario conoce reproduce sus sentencias hito y su estado |
| 15. Actualización y documentación | `actualizar.bat`, `actualizar_programa.bat`, README | Actualizar no borra casos ni líneas; el README explica instalar, usar, actualizar y los límites |

---

## 26. Primer mensaje sugerido al usuario (plantilla)

> «Leí la especificación. Antes de programar necesito entender qué jurisprudencia necesitas y cómo la vas a usar. Te voy a hacer unas preguntas cortas; si no sabes alguna respuesta, te propongo una opción. 1) ¿De qué corte (y sala) necesitas sentencias? 2) ¿Solo sentencias o también autos? 3) ¿Desde qué año? 4) ¿Qué temas de tu área te interesan más? 5) ¿Quieres también el buscador para consultarlas y analizar casos? …»

Después de la entrevista, sigue el plan de la sección 14 (descargador) y luego el de la sección 25 (buscador), y mantén al usuario informado al final de cada fase.
