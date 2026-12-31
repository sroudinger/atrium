# Reglas obligatorias para el agente que programa Atrium

## Antes de escribir código
1. Lee COMPLETOS, en este orden: `docs/01_ARQUITECTURA.md`, `docs/02_PROTOCOLO_Y_SEGURIDAD.md`, `docs/03_EDITOR_Y_DATOS.md`, `docs/04_INTERFAZ_Y_MODULOS.md`, `docs/05_TAREAS.md`, `docs/06_OPTIMIZACION_Y_CALIDAD.md`.
2. Trabaja en UNA sola tarea de `05_TAREAS.md`: la que el usuario indique.
3. Antes de modificar nada, responde con: archivos que crearás o cambiarás, funciones con sus firmas, pruebas que escribirás y dudas. Espera aprobación.

## Regla de los huecos (la más importante)
Si algo no está especificado, es ambiguo o contradice otro documento o el código: **DETENTE y pregunta**. Prohibido suponer, inventar mensajes del protocolo, añadir dependencias, cambiar firmas o "mejorar" el diseño por tu cuenta.

## Prohibiciones absolutas
- Usar sintaxis o biblioteca posterior a Python 3.8: nada de `match`, `list[str]` o `dict[str,int]` en anotaciones evaluadas, `X | Y`, `str.removeprefix`, `asyncio.to_thread`, `functools.cache`, `zoneinfo`.
- Añadir o actualizar paquetes. Solo valen las versiones exactas de `requirements.txt`. Nunca `pip install -U`.
- Importar Qt, numpy, psycopg, pymysql o cualquier paquete no listado.
- Tocar un `Documento` o un widget fuera del hilo de la interfaz.
- Convertir posiciones entre bytes y caracteres fuera de `nucleo/posiciones.py`.
- Convertir una ruta recibida por red sin `nucleo/rutas.resolver`.
- Usar `pickle`, `eval`, `exec`, `os.system` o `shell=True` con datos recibidos.
- `except:` vacío o `except Exception: pass`. Todo error se registra con `logging`.
- Registrar en el log contraseñas, claves o contenido de archivos.
- Modificar el código de referencia (`atrium/nucleo/*.py`, `atrium/ui/puente_editor.py`) o sus pruebas para que "pasen". Si crees que hay un fallo, escribe una prueba que lo demuestre y pregunta.
- Borrar o desactivar pruebas.

## Al terminar cada tarea
1. Ejecuta `python scripts/auditar_arquitectura.py`, `python scripts/contraste.py` y `python -m pytest -q` (0 fallos; di cuántas pruebas se saltaron y por qué). En Linux, ejecuta las pruebas con: `xvfb-run -a .venv/bin/python -m pytest -q`.
2. Entrega: lista de archivos cambiados, salida literal de pytest, pasos de prueba manual y lo que NO verificaste.
3. No digas "funciona en Windows 7" si no se ejecutó en Windows 7.
4. Un commit por tarea: `T07: compartir proyecto y permisos`. No empieces la siguiente.

## Estilo
Nombres e interfaz en español. Funciones cortas, con anotaciones de tipo compatibles con 3.8 (`from typing import List, Dict, Optional`). Módulos de `nucleo/` sin ningún import de `tkinter`.
