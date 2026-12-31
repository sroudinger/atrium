# 05 · Tareas (en orden; no saltar)
Cada tarea termina con pytest en verde, prueba manual y commit. "Dos equipos" = dos máquinas reales o virtuales; para desarrollo vale `--datos`, `--puerto` e `--id-prueba`.

## Semana 1
### T00 · Viabilidad en Windows 7 SP1 32 bits (BLOQUEANTE)
Crear `prueba_viabilidad.py` con ventana Tk/CustomTkinter que ejecute y muestre OK/FALLO, cada prueba en su `try/except BaseException`: versión de Python y Windows; importar y usar `pycrdt` (dos docs que convergen); `AESGCM`, `Ed25519`, `Scrypt`; generar certificado y conectar TLS por localhost; `machine-id`/`MachineGuid`; Pillow abre un PNG; `sqlite3`; `sounddevice.query_devices()` y grabar/reproducir 2 s; difusión UDP y TCP entre dos equipos; lanzar el Python embebido. Guardar informe `.txt`.
Empaquetar con PyInstaller 5.13.2 en `onedir` usando Python 3.8.10 **x86** y ejecutar en un Windows 7 x86 limpio de 2 GB sin Python. PyInstaller no declara soporte oficial de Windows 7: esta prueba decide.
**Hecho cuando:** todo en OK en Windows 7. Si algo falla, parar y consultar. Mientras no haya máquina de prueba se puede avanzar hasta T05, anotando el riesgo.

### T01 · Esqueleto y referencia
Estructura del doc 01, copiar referencia y pruebas sin cambios, `__main__.py` con argumentos y logging, `config.py`, `pytest.ini`, `.gitignore`. **Hecho:** pruebas en verde (la de editor necesita pantalla).

### T02 · Editor local
`ui/app.py`, `tema.py`, `editor.py` con `PuenteEditor`, `proyecto.py` (árbol, abrir según doc 03 §2, guardado atómico), explorador, pestañas, números de línea.
**Pruebas:** clasificación de cada tipo de archivo; conservación de CRLF y BOM; fallo simulado en `os.replace` no corrompe. **Hecho:** abrir carpeta, editar, cerrar, reabrir sin diferencias.

### T03 · Red, descubrimiento y emparejamiento
`red.py`, `descubrimiento.py`, `pares.py`, diálogos, "Conectar por IP".
**Pruebas:** autenticación correcta; firma falsa, compromiso falso, huella cambiada y clave cambiada rechazadas; trama gigante cierra; `detener()` termina los hilos. **Hecho:** dos equipos se ven, comparan el mismo código y quedan recordados.

### T04 · Sala, permisos y edición conjunta (el corazón)
`permisos.py`, `sesion_anfitrion.py`, `sesion_invitado.py`: `ses.*`, `arc.abrir/estado/update/cerrar`.
**Pruebas (con doble de red):** `ver` no puede editar aunque envíe el update; sin permiso no abre; `../` rechazado; update corrupto no tumba al anfitrión; 3 clientes con 1000 ediciones aleatorias cruzadas y con retardo convergen; reconectar no duplica; revocar corta.
**Hecho:** dos equipos escriben 10 minutos en el mismo archivo, con tildes y ñ, y terminan idénticos (comparar SHA-256).

### T05 · Árbol compartido y presencia
`fs.*`, `arbol.cambio`, `ses.miembros`, `arc.cursor`, restricciones de invitado (doc 02 §8).
**Hecho:** se ve quién está en cada archivo; renombrar o borrar un archivo abierto no rompe nada (el borrado cierra la pestaña con aviso); un invitado no puede copiar al Bloc de notas con Ctrl+C, menú ni selección.

## Semana 2
### T06 · Autoría e historial
`historial.py`, `arc.marcas`, `hist.*`, franja de autor. **Pruebas:** agrupación de 60 s con reloj falso; archivo cambiado por fuera. **Hecho:** cada línea muestra quién y cuándo según el reloj del anfitrión.
### T07 · Versiones y restauración
Vista comparativa, restaurar, copiar fragmento. **Pruebas:** restaurar con dos clientes conectados converge al texto exacto de la versión.
### T08 · Ejecución Python
Doc 04 §6. **Pruebas:** salida, error, bucle infinito cortado, 10 MB de salida truncados, import de módulo vecino. **Hecho:** un invitado pide, el dueño ve el código y aprueba.
### T09 · Chat
Sala y directos. **Hecho:** entre dos equipos con y sin proyecto compartido.
### T10 · Bases propias y bóveda
SQLite local y PostgreSQL (`pg8000`), editor SQL, resultados en `Treeview`. **Pruebas:** bóveda alterada o clave errónea falla; base inexistente no se crea sin pedirlo.
### T11 · SQLite compartida
`bd.*`. **Pruebas:** las de referencia + invitado sin permiso, y revocación en caliente.
### T12 · Empaquetado temprano
`atrium.spec` (`onedir`, `--windowed`, datos de `customtkinter`, DLL de `sounddevice`, `runtime/python`, UCRT, recursos de `atrium/recursos`), script de construcción en Windows y en Linux. **Hecho:** corre en Windows 7 limpio y en un Linux limpio.

## Semana 3
### T13 · Voz
Doc 02 §9 y 04 §9. **Pruebas:** descifrado, paquete repetido o falsificado descartado. **Hecho:** 3 equipos, 10 minutos, sin congelar la interfaz.
### T14 · Imágenes
### T15 · Robustez y memoria
Desconectar cable, cerrar anfitrión a mitad de escritura, disco lleno simulado. Medir con el Administrador de tareas en el equipo de 2 GB con 1 anfitrión y 4 invitados, 10 archivos y voz durante 30 min; anotar RAM y CPU. **Hecho:** sin crecimiento continuo y < 300 MB (si no, informar la cifra real).
### T16 · Vista previa web y diagrama (solo si T00–T15 están completas)
### T17 · Congelar y medir
Sin funciones nuevas. Ejecutar la matriz de abajo y entregar cifras reales para el documento de grado.

## Matriz de aceptación final
| # | Caso | Esperado |
|---|---|---|
| 1 | Windows 7 x86 limpio | Abre sin instalar Python |
| 2 | Red sin internet | Todo funciona (salvo PostgreSQL en la nube) |
| 3 | Difusión bloqueada | Conectar por IP funciona |
| 4 | 2 editores, misma línea | Sin pérdida, textos idénticos |
| 5 | Invitado `ver` | No puede modificar nada |
| 6 | Permiso revocado en caliente | Pierde acceso en < 2 s |
| 7 | Anfitrión se cierra | Invitados en solo lectura con aviso; disco íntegro |
| 8 | Restaurar versión | Todos ven el texto restaurado |
| 9 | Identidad cambiada | Bloqueo y aviso |
| 10 | Invitado intenta `ATTACH` | Rechazado |
| 11 | Ejecución sin aprobación | Imposible |
| 12 | 5 nodos, 30 min | RAM estable |
