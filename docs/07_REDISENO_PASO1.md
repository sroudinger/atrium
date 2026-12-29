# 07 · Rediseño, paso 1: marco y paneles

Solo apariencia y navegación. **No cambia la lógica de abrir, guardar, conflictos, autoguardado ni cierre.** Si algo no está aquí o contradice a otro documento, detente y pregunta.

Sin animaciones, sombras ni efectos. Sin paquetes nuevos. Sin emojis ni caracteres fuera del BMP. Compatible con Python 3.8 y Tk 8.6.

## 1. Archivos
- Crear: `atrium/ui/marco.py` (cabecera, barra de iconos, barra de estado, disposición), `atrium/ui/iconos.py`, `atrium/ui/paneles.py` (paneles provisionales), `tests/test_marco.py`.
- Modificar: `atrium/ui/{app,tema,explorador,pestanas,editor}.py`, `scripts/contraste.py` (autorizado, solo colores y pares), `tests/test_app.py` (solo lo que dependa de la barra antigua; indicar cada cambio).
- No tocar: `atrium/nucleo/`, `puente_editor.py`.

## 2. Colores (en `tema.py` y `scripts/contraste.py`)
FONDO `#101820`, LATERAL `#141D27`, ELEVADO `#1B2632`, BORDE `#2B3A4A`, TEXTO `#E5E7EB`, ATENUADO `#9AA4B2`, ACENTO `#38BDF8`, PRIMARIO `#0070BB` (texto blanco), OK `#4EC9B0`, AVISO `#F59E0B`, ERROR `#F87171`.
Ningún color literal fuera de `tema.py`.

## 3. Disposición (usar `grid` y `grid_remove`, para que al mostrar un panel vuelva a su sitio)
```
fila 0: cabecera (40 px)
fila 1: fila de contexto (32 px)
fila 2: iconos 48 | lateral 240 | centro (flexible) | sala 270
fila 3: barra de estado (24 px)
```
El panel inferior (150 px) está dentro del centro, debajo del editor. Separación entre zonas: línea de 1 px color BORDE. Todos los widgets Tk llevan `bd=0` y `highlightthickness=0`. Ventana mínima 1024x600.

## 4. Cabecera y contexto
- Cabecera: "Atrium" en negrita; etiqueta "Sin sala"; "ID: —"; caja de búsqueda desactivada con texto "Buscar (próximamente)".
- Contexto: nombre de la vista en mayúsculas y nombre del proyecto; a la derecha "Colaboradores: solo tú" y el botón "Ocultar chat" / "Mostrar chat".
- La barra de título es la del sistema. Mantener el título actual con `*`.

## 5. Barra de iconos
Arriba: Inicio, Código, Base de datos, Red. Abajo: Ajustes. Desaparecen "BD" como texto, "Historial" y "Proyecto".
- `iconos.py`: función `dibujar(canvas: tk.Canvas, nombre: str, color: str) -> None`, con líneas y formas simples en 24x24. Diseños propios. Nombres: `inicio, codigo, bd, red, ajustes`.
- Cada botón es un Canvas de 48x48, enfocable con Tab, activable con clic, Enter y espacio. Con el ratón encima muestra un texto emergente con su nombre.
- Activo: barra de 2 px ACENTO a la izquierda e icono ACENTO. Inactivo: ATENUADO.
- Clic en otro icono: cambia de vista y muestra el lateral. Clic en el activo: oculta o muestra el lateral.

## 6. Vistas
| Vista | Lateral | Centro |
|---|---|---|
| inicio | provisional | "Aquí irá la página de inicio" y botón "Abrir carpeta" |
| codigo | explorador (arriba) y "Nodos en red: sin conexión" (abajo, 120 px) | pestañas, editor y panel inferior |
| bd | "Aquí irán las tablas y conexiones" | "Aquí irá el editor de consultas" |
| red | "Aquí irá el estado de la red" | "Aquí irá la lista de nodos" |
| ajustes | provisional | "Aquí irán los ajustes" |

- Vista inicial: `codigo`.
- Cambiar de vista **no destruye** editores, pestañas, árbol ni posición del cursor.
- `abrir_archivo` y `abrir_carpeta` pasan a la vista `codigo`.
- Fuera de `codigo`: Ctrl+S guarda la pestaña actual; Ctrl+W y Ctrl+A no hacen nada.
- Sala (derecha): título "Sala", "Aquí irá el chat". Sin caja de mensaje.
- Panel inferior: pestañas "Consola" (la actual), "Problemas" y "Sincronización" (provisionales).
- Ningún dato inventado: ni nodos, mensajes, IP, latencia ni puertos.

## 7. Ocultar y mostrar
- Lateral: Ctrl+B. Inferior: Ctrl+J (solo en `codigo`). Sala: botón.
- Ctrl+B y Ctrl+J, en minúscula y mayúscula, deben enlazarse también en el widget de texto y devolver `"break"`: `tk.Text` mueve el cursor con Ctrl+B. Reinstalar tras `aplicar_recarga()`. No ejecutar dos veces por `bind_all`.
- Ancho de ventana menor de 1200: la sala empieza oculta. Solo se decide al arrancar; después manda el usuario.
- Se guarda en `<datos>/config.json`, clave `"ui"`: `{"lateral": bool, "inferior": bool, "sala": bool o null}`, con `config.cargar_json` y `guardar_json`, conservando las demás claves. `null` = aplicar la regla del ancho. Valores de otro tipo: usar el predeterminado. Si guardar falla, registrar warning sin diálogo.

## 8. Barra de estado
Izquierda: "Voz: sin conexión", mensaje de estado y "Autoguardado pausado" (como ahora). Derecha: "Línea N, Col N" y "Sin nodos".

## 9. Explorador y pestañas
- Quitar la palabra "Proyecto" duplicada y los símbolos `▸`; usar el indicador propio de Treeview.
- Botón "Actualizar": vuelve a listar conservando carpetas abiertas y selección. No toca los editores.
- Estilos ttk para Treeview y Scrollbar oscuros, sin bordes claros.
- Pestaña activa: FONDO y línea superior de 2 px ACENTO.
- Si no caben: botón "»" con un menú de todos los archivos abiertos; la pestaña activa siempre queda visible. Con nombres repetidos, mostrar `nombre (carpeta)`.

## 10. Contratos
```python
# marco.py
class Marco:
    def __init__(self, root: tk.Tk, al_cambiar_vista: Callable[[str], None]) -> None
    def cambiar_vista(self, nombre: str) -> None      # nombre no válido: ValueError
    def vista_actual(self) -> str
    def alternar(self, panel: str) -> None            # "lateral", "inferior", "sala"
    def visible(self, panel: str) -> bool
    def estado_paneles(self) -> dict
```

## 11. Pruebas (con dobles de diálogos; sin mainloop)
1. Cada icono cambia de vista; el activo oculta y muestra el lateral.
2. Editor sucio, cambiar por todas las vistas y volver: mismo widget, texto y cursor.
3. Ctrl+B y Ctrl+J sobre el widget de texto no mueven el cursor ni cambian el texto, y alternan una sola vez, también tras recargar.
4. Persistencia: ocultar, recrear la App con la misma carpeta de datos y comprobar; config corrupta o con tipos erróneos.
5. Sala oculta a 1024 y visible a 1280 con `null`.
6. Con 10 pestañas a 1024 px, la activa es visible y el menú lista las 10.
7. "Actualizar" muestra un archivo creado por fuera y conserva lo abierto.
8. Las pruebas de guardado existentes siguen pasando sin cambiar lo que comprueban.

## 12. Al terminar
Los tres comandos de AGENTS.md, commit "R1: marco y paneles", sin push. Informe: archivos, pruebas cambiadas y por qué, salida de pytest, saltadas y lo no verificado.
