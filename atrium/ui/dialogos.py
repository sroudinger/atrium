"""Diálogos de la interfaz. Los llaman a través de la app (inyectables en pruebas)."""
import logging
from typing import Optional

try:
    from tkinter import filedialog, messagebox
except Exception:  # pragma: no cover
    filedialog = None
    messagebox = None


def hay_pantalla(root) -> bool:
    return root is not None


def mostrar_error(root, titulo: str, mensaje: str) -> None:
    if messagebox is None or root is None:
        logging.error("%s: %s", titulo, mensaje)
        return
    messagebox.showerror(titulo, mensaje, parent=root)


def mostrar_info(root, titulo: str, mensaje: str) -> None:
    if messagebox is None or root is None:
        logging.info("%s: %s", titulo, mensaje)
        return
    messagebox.showinfo(titulo, mensaje, parent=root)


def mostrar_aviso(root, titulo: str, mensaje: str) -> None:
    if messagebox is None or root is None:
        logging.warning("%s: %s", titulo, mensaje)
        return
    messagebox.showwarning(titulo, mensaje, parent=root)


def pedir_carpeta(root, inicial: Optional[str] = None) -> Optional[str]:
    if filedialog is None or root is None:
        return None
    return filedialog.askdirectory(parent=root, initialdir=inicial or None, mustexist=True) or None


def confirmar_cerrar_sin_guardar(root, nombre: str) -> str:
    """Devuelve 'guardar', 'descartar' o 'cancelar'."""
    if messagebox is None or root is None:
        return "cancelar"
    respuesta = messagebox.askyesnocancel(
        "Cambios sin guardar",
        "El archivo '%s' tiene cambios sin guardar.\n\nSí: guardar y cerrar.\nNo: descartar cambios.\nCancelar: volver." % nombre,
        parent=root,
        icon=messagebox.WARNING,
    )
    if respuesta is True:
        return "guardar"
    if respuesta is False:
        return "descartar"
    return "cancelar"


def conflicto_externo(root, nombre: str, borrado: bool = False) -> str:
    """Devuelve 'disco', 'mio' o 'cancelar'."""
    if messagebox is None or root is None:
        return "cancelar"
    if borrado:
        mensaje = (
            "El archivo '%s' fue borrado fuera de Atrium.\n\n"
            "Sí: recrearlo con tu versión.\nNo: cancelar y no guardar." % nombre
        )
        respuesta = messagebox.askyesno("Archivo borrado fuera de Atrium", mensaje,
                                        parent=root, icon=messagebox.WARNING)
        return "mio" if respuesta else "cancelar"
    mensaje = (
        "El archivo '%s' cambió fuera de Atrium.\n\n"
        "Sí: conservar mi versión (sobrescribir el disco).\n"
        "No: conservar lo del disco y descartar mis cambios.\n"
        "Cancelar: no hacer nada." % nombre
    )
    respuesta = messagebox.askyesnocancel("Archivo cambiado fuera de Atrium", mensaje,
                                          parent=root, icon=messagebox.WARNING)
    if respuesta is True:
        return "mio"
    if respuesta is False:
        return "disco"
    return "cancelar"


def fallo_guardado(root, nombre: str, detalle: str) -> str:
    """Devuelve 'reintentar', 'descartar' o 'cancelar'."""
    if messagebox is None or root is None:
        return "cancelar"
    mensaje = (
        "No se pudo guardar '%s'.\n%s\n\n"
        "Sí: reintentar.\nNo: descartar cambios y cerrar.\nCancelar: no cerrar." % (nombre, detalle)
    )
    respuesta = messagebox.askyesnocancel("No se pudo guardar", mensaje,
                                          parent=root, icon=messagebox.ERROR)
    if respuesta is True:
        return "reintentar"
    if respuesta is False:
        return "descartar"
    return "cancelar"
