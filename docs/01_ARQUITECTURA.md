# 01 · Arquitectura

## 1. Qué es Atrium
IDE colaborativo para equipos de programación en una red local, sin servidor central ni internet. Cada equipo ejecuta su propio Atrium y puede **alojar** un proyecto (anfitrión) o **unirse** al de otro (invitado). El proyecto vive solo en el disco del anfitrión. Por eso es P2P: cualquier nodo puede ser anfitrión o invitado.

Objetivo general del proyecto de grado (no se puede cambiar): editor de código con ejecución, estudio de bases de datos, sincronización de archivos en arquitectura P2P, chat, comunicación de voz en tiempo real y control de acceso basado en roles.

## 2. Plataforma (fija)
| Elemento | Valor |
|---|---|
| Sistema mínimo | Windows 7 **SP1** de 32 bits. También Linux x86_64 |
| Python | Windows: 3.8.10 de 32 bits. Linux (desarrollo y entrega): 3.8.20 |
| RAM del equipo | 2 GB. Atrium debe usar < 1 GB; meta de trabajo: ≤ 300 MB (aún sin medir) |
| Disco | Sin límite |
| Entrega | Carpeta `onedir` con instalador o ZIP. No `onefile` |

### 2.1 Por qué estas versiones exactas
`pycrdt` 0.9.0 y 0.10.0, y `cryptography` 43.0.3 y 46.0.0, tienen paquete win32 que se instala sin error pero importa funciones que Windows 7 no tiene (`ProcessPrng`, `WaitOnAddress`). `pycrdt` 0.8.16 y `cryptography` 42.0.8 no las importan (comprobado inspeccionando los binarios, **no** ejecutándolos en Windows 7). `cryptography` 42.0.8 es antigua y tiene avisos de seguridad publicados: es una limitación asumida que se declara en el documento, igual que Windows 7 y Python 3.8 sin soporte.

### 2.2 Condiciones de Windows que no se pueden empaquetar
Python 3.8 exige Windows 7 SP1 y la actualización KB2533623 (o una posterior que la sustituya). Es la única excepción a "sin dependencias" y debe constar en los requisitos. El runtime UCRT (`ucrtbase.dll`, `api-ms-win-crt-*.dll`, carpeta x86 de los redistribuibles del SDK de Windows) se copia dentro de la carpeta de la aplicación.

## 3. Hilos (regla central)
| Hilo | Hace | Nunca |
|---|---|---|
| **Interfaz (Tk)** | Widgets, TODOS los objetos `Documento`, permisos, estado de la sesión, decisiones del protocolo | Operaciones de red o de disco que puedan bloquear |
| **Red** (uno) | `asyncio.SelectorEventLoop` propio: UDP, TCP+TLS, codificar y decodificar tramas | Decidir permisos o tocar documentos |
| **Disco** (uno) | `historial.db` y guardado de archivos, desde una cola | Tocar widgets |
| **SQL** (uno) | Consultas propias y de invitados | Tocar widgets |
| **Audio** (PortAudio) | Callbacks: solo meter/sacar de colas | Red, widgets, logging |

`pycrdt` lanza `PanicException` si un documento se usa desde un hilo distinto del que lo creó. Esa excepción **no hereda de `Exception`**.

Comunicación:
- Red → interfaz: `queue.Queue` `entrada`. La interfaz la vacía con `after(15, ...)`, procesando como máximo 10 ms por vuelta.
- Interfaz → red: `loop.call_soon_threadsafe(cola_salida.put_nowait, ...)`.
- Cada conexión tiene una cola de salida de máximo 1000 tramas. Si se llena, se cierra esa conexión (un invitado lento no puede agotar la RAM).
- Usar `SelectorEventLoop` también en Windows (en 3.8 el predeterminado es Proactor). Por eso **no** usar subprocesos de asyncio.

## 4. Estructura de carpetas
```
atrium/
  __init__.py
  __main__.py          arranque, argumentos, logging
  nucleo/              sin tkinter
    posiciones.py documento.py deshacer.py autoria.py          (referencia, ya probados)
    tramas.py rutas.py identidad.py certificado.py bd_compartida.py   (referencia)
    config.py descubrimiento.py red.py sesion_anfitrion.py sesion_invitado.py
    permisos.py proyecto.py historial.py pares.py chat.py ejecucion.py voz.py
    boveda.py bd_postgres.py esquema.py
  ui/
    puente_editor.py   (referencia)
    app.py tema.py explorador.py editor.py pestanas.py panel_red.py chat.py
    historial.py bd.py imagen.py voz.py dialogos.py
tests/
requirements.txt  requirements-dev.txt  atrium.spec
```

## 5. Datos en disco
Carpeta de datos: Windows `%APPDATA%\Atrium`, Linux `~/.atrium`. Argumento `--datos RUTA` la cambia.
```
identidad.key  tls.crt  tls.key  config.json  pares.json  boveda.bin
proyectos/<id_proyecto>/proyecto.json  historial.db
logs/atrium.log   (RotatingFileHandler: 1 MB, 3 copias)
```
En la carpeta del proyecto del usuario **no** se guarda nada de Atrium.

Todo guardado: escribir en `archivo.tmp-<aleatorio>` en la misma carpeta, `flush`, `os.fsync`, `os.replace`. En Windows `os.replace` puede fallar con `PermissionError` si un antivirus tiene el archivo abierto: reintentar 5 veces con 100 ms; si sigue fallando, avisar y conservar el temporal.

## 6. Argumentos de desarrollo
`--datos RUTA`, `--puerto N` (TCP, por defecto 47821), `--id-prueba TEXTO` (sustituye la semilla del equipo, **solo si no está empaquetado**: `not getattr(sys,'frozen',False)`). Sin `--id-prueba`, dos instancias en el mismo equipo tendrían el mismo ID.

## 7. Puertos
UDP 47820 descubrimiento · TCP 47821 sesiones y chat · UDP 47860 voz. Si el puerto está ocupado, mostrar error claro; no elegir otro en silencio (salvo `--puerto`). Windows pedirá permiso de firewall la primera vez: el instalador o la guía deben explicarlo.
