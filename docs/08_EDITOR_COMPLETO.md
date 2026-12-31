# 08 · Editor completo (bloc de notas + editor de código)

Tres entregas en orden: E1, E2, E3. Una por vez, cada una con plan aprobado, pruebas y commit. Si algo falta o contradice otro documento, detente y pregunta. Este documento prevalece sobre 03, 04 y 07 en lo que se refiere al editor local.

Reglas fijas: Python 3.8, sin paquetes nuevos, sin emojis, colores solo de `tema.py`, `nucleo/` sin tkinter. No modificar la referencia salvo lo autorizado aquí. Todos los diálogos se inyectan para las pruebas.

## 0. Atajos: regla común
`tk.Text` ya usa varios de estos atajos para otra cosa (Ctrl+N baja de línea, Ctrl+F avanza, Ctrl+H borra, Ctrl+Y pega, Ctrl+O inserta salto, Ctrl+B retrocede). **Cada atajo de este documento se enlaza en el propio widget de texto, en minúscula y mayúscula, devuelve `"break"` y se ejecuta una sola vez.** Cada uno tiene una prueba con `event_generate` que verifica que no altera texto ni cursor salvo lo que debe.

Mayúsculas: Tk entrega `<Control-S>` tanto con Shift como con Bloq Mayús. La variante con Shift (Ctrl+Shift+S, Ctrl+Shift+Z) se decide **solo** por `event.state & 0x1`, no por la letra. Probar Ctrl+S con Bloq Mayús (guarda) y Ctrl+Shift+S (Guardar como).

## E1 · Archivos

### 1.1 Identidad de una pestaña
Hoy la clave es `ruta_rel`. Pasa a ser un identificador: `os.path.normcase(os.path.realpath(ruta))` para archivos con ruta, o `"nuevo:<uuid4>"` para los nuevos. Un mismo archivo abierto desde el árbol o desde el diálogo es **una sola** pestaña. El guardado, autoguardado, pausa y conflictos existentes pasan a usar este identificador, con el mismo comportamiento.

### 1.2 Acciones
| Acción | Atajo | Comportamiento |
|---|---|---|
| Nuevo | Ctrl+N | Pestaña "Sin título N" (menor N libre), vacía, editable. Sin carpeta abierta |
| Abrir archivo | Ctrl+P | Diálogo; cualquier archivo fuera de la carpeta de datos |
| Abrir carpeta | Ctrl+O | Como ahora |
| Guardar | Ctrl+S | Sin ruta: hace "Guardar como" |
| Guardar como | Ctrl+Shift+S | La pestaña adopta la nueva ruta y nombre |
| Cerrar pestaña | Ctrl+W | Ver 1.4 |

- Si "Guardar como" elige un archivo ya abierto en otra pestaña: rechazar con mensaje. La confirmación de sobrescritura la hace el diálogo del sistema.
- Rechazar abrir o guardar dentro de la carpeta de datos de Atrium.
- Cancelar el diálogo no cambia nada.
- Más de 1 MB: no guardar (mensaje claro, sigue sucia).
- Máximo 10 pestañas, contando las nuevas.

### 1.3 Funciones (solo para rutas elegidas por el usuario local, **nunca** para rutas de red)
```python
# proyecto.py
def leer_ruta(ruta_abs: str) -> dict
def guardar_ruta(ruta_abs: str, texto: str, bom: str, eol: str,
                 mtime_ns_esperado: Optional[int], tamano_esperado: Optional[int],
                 permisos: Optional[int] = None, forzar: bool = False,
                 nuevo_destino: bool = False) -> dict
```
Comparten la clasificación, el límite, la escritura atómica y los conflictos con `leer_archivo`/`guardar_archivo`, sin duplicar código. No usan `rutas.resolver`. `leer_archivo`/`guardar_archivo` siguen validando con `rutas`. Con `nuevo_destino=True` no se compara mtime.
Archivo nuevo: UTF-8 sin BOM, fin de línea `\r\n` en Windows y `\n` en Linux.

### 1.4 Guardado, cierre y borradores
- Archivos con ruta: igual que ahora (autoguardado y cierre sin preguntar).
- Sin ruta y vacío: cerrar sin preguntar.
- Sin ruta con texto, al cerrar la **pestaña**: "Guardar / No guardar / Cancelar". Si elige Guardar y cancela el "Guardar como", la pestaña sigue abierta.
- Sin ruta, al cerrar la **ventana**: no preguntar; queda como borrador y se restaura al abrir.
- Borrador: `<datos>/borradores/<uuid>.json` = `{"numero": N, "texto": "..."}`, con `config.guardar_json`, 1 s después del último cambio (máximo 5 s) y al cerrar. Si falla al cerrar la ventana: avisar y no cerrar, con opción de descartar.
- Se borra al guardar con nombre, al descartar o al cerrar una pestaña vacía.
- Borrador corrupto: `cargar_json` lo aparta; Atrium arranca igual.
- Dos instancias con la misma carpeta de datos no están soportadas.

### 1.5 Pantalla y proyecto
- Sin pestañas: botones "Nuevo archivo", "Abrir archivo", "Abrir carpeta" y sus atajos.
- Cambiar de carpeta cierra (guardando) solo las pestañas de archivos **dentro** de la carpeta anterior. Las nuevas y externas se quedan.
- En la fila de contexto, botón "Archivo" con un menú oscuro (`tk.Menu`, `tearoff=0`) con las acciones de 1.2.

### 1.6 Pruebas de E1
Nuevo sin carpeta y escribir; guardar como y volver a abrir sin diferencias; cancelar diálogos; las tres respuestas al cerrar; borrador restaurado al recrear la App; borrador corrupto; no duplicar pestaña; destino en carpeta de datos rechazado; >1 MB; conflicto externo en archivo fuera del proyecto; las pruebas de guardado existentes siguen comprobando lo mismo.

Commit: `E1: nuevo, abrir, guardar como y borradores`.

## E2 · Edición

- **Rehacer** (Ctrl+Y y Ctrl+Shift+Z). Autorizado modificar `puente_editor.py`; `deshacer.py` **no** se toca: usar una segunda `PilaDeshacer` llamada `rehacer`.
  - Deshacer: antes de aplicar `(pos, n, texto)`, `quitado = doc.texto[pos:pos+n]`; aplicar; `pila.tras_deshacer(pos, n, texto)`; `rehacer.registrar_local(pos, quitado, texto)`.
  - Rehacer: sacar de `rehacer`; `quitado = doc.texto[pos:pos+n]`; aplicar; `rehacer.tras_deshacer(pos, n, texto)`; `pila.registrar_local(pos, quitado, texto)`.
  - Una edición nueva del usuario vacía `rehacer`. Los cambios remotos ajustan **las dos** pilas.
  - Prueba: 200 secuencias aleatorias; deshacer todo y rehacer todo devuelve exactamente el texto; con cambios remotos intercalados, las dos réplicas siguen iguales.
- **Deshacer por palabras:** pulsaciones sueltas consecutivas, contiguas y con menos de 1 s entre ellas forman un solo paso; espacio, salto de línea, pegar, borrar o mover el cursor cortan el grupo. Debe seguir funcionando con cambios remotos (no fusionar si hubo uno entre ambas).
- **Sangría:** Tab inserta 4 espacios; con selección de varias líneas, indenta; Shift+Tab quita hasta 4. Enter conserva la sangría y añade 4 tras una línea terminada en `:` (solo `.py`). Cada acción es un solo paso de deshacer.
- **Comentar:** Ctrl+/ en `.py` (`# `) y `.sql` (`-- `).
- **Menú contextual** (clic derecho): Deshacer, Rehacer, Cortar, Copiar, Pegar, Seleccionar todo; desactivar lo que no aplique.
- **Zoom:** Ctrl + "+", "-" y "0" (teclado normal y numérico), de 8 a 24 pt; se guarda en `config.json`, clave `"editor"`, conservando las demás.
- **Ajuste de línea:** Alt+Z. Los números muestran una sola vez cada línea lógica.
- **Barra de estado:** línea y columna, "UTF-8" o "UTF-8 BOM", "LF"/"CRLF", lenguaje y "Modificado"/"Guardado".

Commit: `E2: edición`.

## E3 · Buscar y resaltar

- **Buscar** (Ctrl+F): barra sobre el editor. Sin expresiones regulares. Casilla "Distinguir mayúsculas". Muestra "N de M"; Enter/F3 siguiente, Shift+Enter/Shift+F3 anterior, da la vuelta; Esc cierra y devuelve el foco.
- **Reemplazar** (Ctrl+H): "Reemplazar" y "Reemplazar todo". "Todo" es un solo paso de deshacer, recorre de atrás hacia delante y no entra en bucle si el reemplazo contiene lo buscado.
- **Ir a línea** (Ctrl+G): número fuera de rango se ajusta; texto no numérico no hace nada.
- **Resaltado** (`ui/resaltado.py`): Python y SQL: palabras clave, cadenas (incluidas triples abiertas arriba del área visible), comentarios y números. Solo con etiquetas (`tag_add`), nunca reescribe texto ni crea pasos de deshacer. 150 ms tras el último cambio, líneas visibles ± 50. Tolera código incompleto. La selección y la búsqueda se ven por encima.
- Todo `after` se cancela al cerrar la pestaña.
- Colores nuevos en `tema.py` y añadidos a `PARES` de `contraste.py`.

Commit: `E3: buscar y resaltado`.

## Al terminar cada entrega
Los tres comandos de AGENTS.md (pytest con `xvfb-run -a`), `scripts/captura.py` cuando cambie la pantalla, informe con lo no verificado, sin push.

## Fuera de alcance
Autocompletado, análisis de errores, ejecución, red.
