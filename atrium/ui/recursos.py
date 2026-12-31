"""Carga de recursos gráficos de Atrium."""
import logging
import os
import sys
import tkinter as tk

_TAMANOS_ICONO = (256, 64, 48, 32, 16)


def ruta_recurso(nombre: str) -> str:
    """Devuelve la ruta absoluta de un recurso dentro del paquete atrium."""
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "recursos", nombre)


def aplicar_icono(root: tk.Tk) -> None:
    """Aplica el icono de la ventana; si falla, Atrium sigue arrancando."""
    imagenes = []
    for tamano in _TAMANOS_ICONO:
        ruta = ruta_recurso("icono_%d.png" % tamano)
        try:
            imagen = tk.PhotoImage(master=root, file=ruta)
        except tk.TclError:
            logging.warning("No se pudo cargar el icono: %s", ruta)
            continue
        except OSError:
            logging.warning("No se pudo leer el icono: %s", ruta)
            continue
        imagenes.append(imagen)
    if imagenes:
        try:
            root.iconphoto(True, *imagenes)
            root._iconos_atrium = imagenes
        except tk.TclError as e:
            logging.warning("No se pudo aplicar el icono de ventana: %s", e)
        except OSError as e:
            logging.warning("No se pudo aplicar el icono de ventana: %s", e)

    if sys.platform == "win32":
        ruta_ico = ruta_recurso("atrium.ico")
        try:
            root.iconbitmap(default=ruta_ico)
        except tk.TclError:
            logging.warning("No se pudo cargar el icono .ico: %s", ruta_ico)
        except OSError:
            logging.warning("No se pudo leer el icono .ico: %s", ruta_ico)
