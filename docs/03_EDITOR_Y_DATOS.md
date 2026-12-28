# 03 · Editor, documentos, historial y bases de datos

## 1. Posiciones (error fatal más probable)
- `pycrdt` 0.8.16 indexa en **bytes UTF-8**: `"añ€😀x"` mide 11. Los deltas (`retain`, `delete`) también son bytes. Insertar en mitad de un carácter no falla: se desplaza en silencio.
- Tk y Python indexan en caracteres.
- Todo pasa por `Documento.editar` y `Documento.aplicar_remoto`, que reciben y devuelven **caracteres**.
- El protocolo de cursor usa caracteres.

## 2. Qué archivos se pueden editar
Se comprueba al abrir, en este orden:
1. Extensión de imagen (`png jpg jpeg gif bmp webp`) → `imagen` (máx. 5 MB y 4096×4096; si no, `binario`).
2. Más de 1 MB o contiene `\x00` → `binario` (no se muestra).
3. No decodifica como UTF-8 → `solo_lectura` (decodificar con `errors="replace"` solo para mostrar; nunca guardar).
4. Contiene caracteres > U+FFFF (emoji) → `solo_lectura`, sustituyéndolos por `�` solo en pantalla (Tk 8.6 no los maneja bien).
5. Resto → `texto`.

En memoria el texto usa siempre `\n`. Se recuerda si el archivo tenía BOM y si usaba `\r\n`, y se guarda igual.

## 3. Editor
`ui/puente_editor.PuenteEditor` une `tk.Text` (no `CTkTextbox`) y `Documento`. Reglas:
- Ningún otro código llama a `insert`/`delete` sin pasar por el widget (el proxy) o por `aplicar_remoto`.
- `undo=False`: el deshacer de Tk rompería la sincronización. Ctrl+Z usa `PilaDeshacer`. No hay rehacer en la versión 1.
- El resaltado se aplica **solo** con etiquetas (`tag_add`), nunca reescribiendo texto.
- Resaltado: con `after` 150 ms después de la última tecla, solo líneas visibles ± 50. Python con `tokenize`/expresiones regulares (tolerando código incompleto); SQL y genérico con expresiones regulares.
- Números de línea y franja de autoría: `Canvas` a la izquierda, redibujado solo para líneas visibles (`dlineinfo`).
- Errores: solo Python, `ast.parse` con 500 ms de pausa, subrayado `underline` rojo (Tk no tiene subrayado ondulado) y mensaje en la barra inferior. Ejecutado en el hilo de interfaz solo si el archivo < 200 KB.
- Cursores remotos: una etiqueta de fondo del color del usuario sobre el carácter en `pos` y un `Label` con su nombre colocado con `bbox`; si no es visible, se oculta. No insertar widgets dentro del texto (`window_create` alteraría los índices).
- Color por usuario: `paleta[int(sha256(id)[:2],16) % len(paleta)]`, igual en todos los equipos.
- Pestañas: máximo 10 documentos abiertos.

Sin autocompletado en la versión 1.

## 4. Autoría
Solo el anfitrión: `autoria.actualizar(texto_antes, marcas, ops, (id_autor, hora_anfitrion))`. `ops` sale de `aplicar_remoto`; para sus propias ediciones construye `[("del",pos,n)]` + `[("ins",pos,texto)]`. Antes de la primera edición la marca es `None` ("sin información"). Las marcas se persisten con el hash del texto; si al reabrir el hash no coincide (el archivo se cambió fuera de Atrium), se reinician a `None` y se registra una actividad "modificado fuera de Atrium".

## 5. historial.db (solo anfitrión, hilo de disco)
```sql
PRAGMA journal_mode=DELETE;
CREATE TABLE contenido(hash TEXT PRIMARY KEY, datos BLOB NOT NULL);           -- zlib
CREATE TABLE actividad(id INTEGER PRIMARY KEY, ruta TEXT NOT NULL, autor TEXT NOT NULL,
  tipo TEXT NOT NULL, inicio REAL NOT NULL, fin REAL NOT NULL,
  antes TEXT, despues TEXT, ruta_nueva TEXT);
CREATE TABLE version(id INTEGER PRIMARY KEY, ruta TEXT NOT NULL, hora REAL NOT NULL,
  autor TEXT, motivo TEXT NOT NULL, hash TEXT NOT NULL);
CREATE TABLE marcas(ruta TEXT PRIMARY KEY, hash TEXT NOT NULL, datos TEXT NOT NULL);
CREATE INDEX i_act ON actividad(ruta, inicio);
CREATE INDEX i_ver ON version(ruta, hora);
```
- `tipo`: `editar, crear, renombrar, borrar, restaurar, externo`.
- Actividad `editar`: se agrupa por (ruta, autor) mientras no pasen 60 s sin cambios; `antes` es el texto previo al primer cambio y `despues` el último. Si otro autor edita en medio, su actividad es aparte (`antes`/`despues` incluyen lo que ambos hicieron entre tanto; la autoría exacta por línea está en `marcas`).
- Versiones: `auto` cada 5 min si cambió; `manual` (botón); `previa` antes de borrar o restaurar. Sin borrado automático.
- **Restaurar:** nunca reemplaza el documento. Calcula `difflib.SequenceMatcher(None, actual, vieja, autojunk=False).get_opcodes()` y aplica **de atrás hacia delante** con ediciones normales a nombre del administrador; así convergen los conectados y queda en el historial. En archivos grandes comparar por líneas y convertir a posiciones de carácter.
- Comparación visual: `difflib.unified_diff` por líneas, verde añadidas, rojo eliminadas. "Copiar fragmento" usa el portapapeles normal (es el dueño).

## 6. Guardado y archivos
- Guardar en disco 1 s después del último cambio, máximo cada 5 s si no para de escribirse, y siempre al cerrar pestaña, terminar sesión, ejecutar o cerrar la app.
- Antes de escribir: si el `mtime` cambió por fuera, no pisar: guardar versión `previa` de lo que hay en disco, avisar al dueño y preguntar cuál conservar.
- Crear/renombrar: fallar si el destino existe (sin distinguir mayúsculas, por Windows). Borrar carpeta: solo si está vacía.
- Renombrar conserva `doc_id` y migra `ruta` en `actividad`, `version` y `marcas`.
- Árbol: máximo 2000 entradas; ignora `rutas.EXCLUIDOS`, `*.db *.sqlite *.sqlite3 *-wal *-journal *-shm *.pyc` y enlaces simbólicos.

## 7. Bases de datos
### 7.1 Propias (cualquier usuario, incluido invitado, desde su equipo)
SQLite (archivo elegido por el usuario) y PostgreSQL con `pg8000.dbapi.connect(user=, password=, host=, port=, database=, timeout=10, ssl_context=…)`. Para servidores en la nube usar `ssl.create_default_context()`; para LAN, casilla "sin SSL". Las consultas salen del propio equipo y los resultados no se comparten. MySQL queda fuera.

### 7.2 Bóveda (`boveda.bin`)
Contraseña maestra ≥ 8 caracteres. Clave = `Scrypt(salt=16 bytes, length=32, n=2**14, r=8, p=1, backend=default_backend())`. Archivo: `b"ATB1"+sal(16)+nonce(12)+AESGCM(json)`, con `b"ATB1"` como datos asociados. Sal y nonce nuevos en cada guardado. Contraseña olvidada = borrar bóveda. Nunca en la carpeta del proyecto.

### 7.3 SQLite compartida
`nucleo/bd_compartida.ejecutar`, en el hilo SQL del anfitrión. Permiso de BD **independiente** del permiso del proyecto: `ninguno` (por defecto), `consultar`, `modificar`. Una sentencia por petición; `ATTACH`, `PRAGMA`, transacciones y extensiones negados (con `ATTACH` un invitado podría abrir otros archivos del dueño). No debilitar la lista para que "funcione" una consulta. 500 filas, 5 s. El esquema se lee en el anfitrión con consultas fijas (`sqlite_master`, `PRAGMA table_info`, `PRAGMA foreign_key_list`, citando nombres con `"` duplicadas) sin autorizador, y se envía como JSON.

### 7.4 Diagrama (última prioridad)
Solo lectura: cajas por tabla en un `Canvas`, rejilla automática, líneas por clave foránea, cajas arrastrables. Sin edición.

### 7.5 División de sentencias
Para el editor SQL propio: acumular por `;` y cortar cuando `sqlite3.complete_statement(acumulado)` sea verdadero (respeta comillas y comentarios). En PostgreSQL, ejecutar solo la selección o una sentencia a la vez.
