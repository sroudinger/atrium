# 04 · Interfaz y módulos

## 1. Tema
CustomTkinter, modo oscuro. Fondo `#181A1F`, lateral `#22252C`, elevado `#2A2E37`, borde `#323741`, primario `#0070BB`, acento `#38BDF8`, ok `#4EC9B0`, aviso `#F59E0B`, error `#F87171`, texto `#E5E7EB`, atenuado `#9AA4B2`. Fuente: `Consolas` en Windows, `DejaVu Sans Mono` en Linux. Sin animaciones. No llamar a funciones de Windows 8+ para DPI.

## 2. Ventana (mínimo 1024×600; los equipos antiguos tienen pantallas pequeñas)
- Barra superior: nombre, ID (con botón copiar), estado de sala, número de miembros.
- Barra izquierda de iconos: Inicio, Proyecto, Base de datos, Red, Historial, Ajustes.
- Panel izquierdo (240 px): `ttk.Treeview` con archivos; cada fila muestra las iniciales de quienes la tienen abierta.
- Centro: pestañas, editor, panel inferior (Consola, Problemas).
- Panel derecho plegable (270 px): Sala y mensajes directos, con contador de no leídos.
- Barra inferior: conexión, línea:columna, autor de la línea actual, voz.

## 3. Primer arranque
Pedir nombre → mostrar ID → pantalla Inicio con "Compartir un proyecto", "Unirse" (lista de nodos con sala) y "Conectar por IP".

## 4. Estados que toda pantalla debe tratar
Vacío, cargando, error con mensaje en español y acción posible, desconectado, sin permiso. Errores técnicos al log, nunca un traceback al usuario. Instalar `Tk.report_callback_exception`, `sys.excepthook` y `threading.excepthook` (existe desde 3.8).

## 5. Compartir
Diálogo: elegir carpeta (rechazar raíz de disco, carpeta del usuario completa y la carpeta de datos de Atrium) → nombre → lista de miembros con `ninguno/ver/editar`. Alguien sin permiso que intenta unirse aparece como solicitud; el dueño decide. Un Atrium aloja **un** proyecto a la vez y está en **una** sala a la vez.

## 6. Ejecución de código
- Solo Python 3.8 en la versión 1. Archivos `.py` del proyecto.
- Se ejecuta **en el equipo del anfitrión**. No es un entorno aislado: el código puede hacer todo lo que puede el dueño. Por eso, cada petición de un invitado abre un diálogo en el anfitrión con nombre, archivo y el código exacto que se va a ejecutar (guardar primero y ejecutar una copia de ese contenido), botones Rechazar (por defecto) y Ejecutar. Sin "permitir siempre". Advertir que también se ejecutarán los módulos del proyecto que importe.
- Intérprete: Windows: paquete oficial *Windows embeddable* 3.8.10 win32 en `runtime/python/`; Linux: CPython 3.8.20 reubicable x86_64 en la misma ruta. En desarrollo, `sys.executable`. Nunca usar el ejecutable de Atrium ni un Python instalado en el equipo.
- El paquete embebido ignora la carpeta del script en `sys.path` (archivo `python38._pth`). Lanzar mediante un `lanzador.py` propio que haga `sys.path.insert(0, carpeta_del_script)`, ajuste `sys.argv` y use `runpy.run_path(ruta, run_name="__main__")`.
- `Popen([python, "-u", lanzador, ruta], cwd=raiz, stdin=PIPE, stdout=PIPE, stderr=STDOUT)`, en Windows con `creationflags=subprocess.CREATE_NO_WINDOW`; `PYTHONIOENCODING=utf-8`. Leer en un hilo. Límite 30 s (ajustable por el dueño), 200 KB de salida, botón Detener, un proceso a la vez.
- Consola: entrada de una línea hacia `stdin` (solo anfitrión).

## 7. Vista previa web (última prioridad, solo anfitrión)
`http.server.ThreadingHTTPServer` en `127.0.0.1`, puerto 0, sirviendo solo la carpeta del proyecto mediante `rutas.resolver`, con un token aleatorio como primer segmento de la URL; abrir con `webbrowser.open`. Usa el navegador instalado.

## 8. Imágenes
Pillow, ajuste a ventana y zoom 25–200 %. `Image.MAX_IMAGE_PIXELS = 4096*4096`. En invitados se abre desde `io.BytesIO`. Sin SVG en la versión 1.

## 9. Voz
`sounddevice.RawInputStream/RawOutputStream(samplerate=16000, channels=1, dtype="int16", blocksize=320)`. Silencio: `audioop.rms(bloque,2) < 250` (ajustable) no se envía. Mezcla: `audioop.add(a,b,2)`. Búfer de 3 bloques por hablante; si hay más de 10, descartar los viejos. Botones unirse, silenciar y salir. Micrófono apagado hasta que el usuario pulse. Sin micrófono: se puede escuchar; sin dispositivo de salida: desactivar voz con mensaje. Importar `sounddevice` dentro de `try` para que un fallo de audio no impida abrir Atrium. Sin cancelación de eco: recomendar audífonos.

## 10. Chat
Texto plano (nunca interpretar marcas), 4000 caracteres. Sala: pasa por el anfitrión. Directo: conexión autenticada entre los dos nodos (requiere emparejamiento la primera vez). Si ambos conectan a la vez, se conserva la conexión iniciada por el ID menor. Historial solo en memoria en la versión 1. Botón bloquear.

## 11. Contratos de módulos
```python
# config.py
def carpeta_datos(arg: Optional[str]) -> str
def guardar_json(ruta: str, datos: dict) -> None      # escritura atómica
def cargar_json(ruta: str, defecto: dict) -> dict     # si está corrupto: renombrar a .roto y avisar
# red.py  (no conoce permisos ni documentos)
class Red:
    def __init__(self, entrada: "queue.Queue", datos: str, puerto: int) -> None
    def iniciar(self) -> None
    def detener(self) -> None                         # máximo 2 s
    def conectar(self, ip: str, puerto: int) -> int   # devuelve cid
    def enviar(self, cid: int, cabecera: dict, cuerpo: bytes = b"") -> None
    def cerrar(self, cid: int, motivo: str) -> None
# eventos en `entrada`: ("conectado",cid,info) ("trama",cid,cab,cuerpo) ("cerrado",cid,motivo)
#                       ("nodo",datos) ("nodo_fuera",id) ("error_red",texto)
# permisos.py
class Permisos:
    def obtener(self, id_par: str) -> Optional[str]
    def fijar(self, id_par: str, valor: Optional[str]) -> None
    def puede(self, id_par: str, accion: str) -> bool  # acciones: ver, editar, ejecutar
# sesion_anfitrion.py
class SesionAnfitrion:
    def __init__(self, proyecto, permisos, historial, enviar: Callable, reloj: Callable = time.time)
    def recibir(self, cid: int, id_par: str, cab: dict, cuerpo: bytes) -> None
    def editar_local(self, doc_id: str, update: bytes, ops: list) -> None
    def desconectar(self, cid: int) -> None
    def terminar(self) -> None
```
Las sesiones no importan sockets ni Tk: `enviar` se inyecta para probarlas con un doble en memoria.
