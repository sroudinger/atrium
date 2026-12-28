# 06 · Optimización en ejecución y control de calidad
Si contradice a los documentos 01–05, detente y pregunta.

## 1. Sin módulo "optimizador" central
No crear `optimizador_sistema.py`. Cada optimización vive en el módulo que posee el recurso. Un gestor transversal que toque documentos, conexiones o widgets rompería la regla de hilos.

## 2. Cola de la interfaz
- Una sola función, `app._bombear()`, que se reprograma con `after`.
- En cada vuelta procesa eventos hasta vaciar la cola o gastar 10 ms.
- Siguiente vuelta: **1 ms** si quedaron eventos; **15 ms** si hay sala (como anfitrión o invitado) o alguna conexión; **100 ms** si no hay ninguna.
- **No** depende de que la ventana esté minimizada o sin foco: el anfitrión atiende a los invitados desde este hilo.
- Se programa siempre en un `finally`: un error en un evento no puede detener el bombeo.

## 3. Memoria y disco
| Recurso | Límite |
|---|---|
| Documentos abiertos | 10 pestañas; en el anfitrión, un documento sin suscriptores ni pestaña se guarda y se libera a los 60 s |
| Texto editable | 1 MB por archivo |
| Imágenes | 5 MB, 4096×4096; solo una decodificada a la vez |
| Trama | 8 MB; cola de 1000 tramas y 16 MB por conexión |
| Consola | 200 KB |
| Chat | últimos 500 mensajes por conversación |
| Resultados SQL | 500 filas y 2 MB por respuesta; celdas cortadas a 4000 caracteres |

El límite de 8 MB por imagen y trama cubre la versión 1: **no** se implementa envío por fragmentos. Las huellas de archivos en disco se calculan leyendo bloques de 64 KB.
Si al liberar un documento se vuelve a abrir, recibe un `doc_id` nuevo.

## 4. Retardos
Resaltado 150 ms; análisis de errores 500 ms; guardado 1 s (máximo 5 s); marcas 1 s; cursor enviado como máximo cada 100 ms (siempre el último). Cada retardo cancela el `after` anterior y se cancela al cerrar la pestaña. No hay autocompletado.

## 5. Bases de datos
- Caché de esquema por conexión. Se invalida tras `CREATE`, `ALTER` o `DROP` ejecutado desde Atrium (incluidos los de invitados en la base compartida) y con el botón Refrescar, necesario si otro programa cambia el esquema.
- PostgreSQL: `conexion.autocommit = True` justo después de conectar (pg8000 abre transacción por defecto). Cerrar tras 60 s sin uso y reconectar en la siguiente consulta. No cerrar si hay una consulta en curso o una transacción abierta por el usuario. Un `BEGIN` escrito por el usuario marca la transacción como abierta hasta `COMMIT` o `ROLLBACK`.
- `historial.db`: `PRAGMA optimize` al cerrar la sesión. **Nunca** ejecutar PRAGMA de mantenimiento sobre las bases del usuario.

## 6. Control de calidad
Antes de cada commit, en este orden; todos con código de salida 0:
```
python scripts/auditar_arquitectura.py
python scripts/contraste.py
python -m pytest -q
```
- Colores: usar los de `scripts/contraste.py`. Sustituyen a los del doc 04 en error (`#F87171`, porque `#EF4444` no llega a 4.5 sobre los fondos elevados) y botón primario (`#0070BB` con texto blanco). `ui/tema.py` debe importar o copiar esos valores, y cada par nuevo se añade a `PARES`.
- La auditoría no detecta código muerto, acoplamiento, errores de hilos ni fallos de lógica: eso se revisa a mano.
- No hay un número mínimo de pruebas. Cada requisito de `05_TAREAS.md` tiene su prueba.
- Las pruebas automáticas **no sustituyen** las pruebas en dos equipos ni en Windows 7.
- Empaquetado `onedir`, nunca `--onefile`. Borrar `build/` y `dist/` antes de construir.

## 7. Trabajo por tarea
- T01: incluir `scripts/` y `tests/test_calidad.py`.
- T02 y T03: §2 y §4. T04: §3. T10 y T11: §5. T15: medir los límites de §3.
