"""Dibujos propios en 24x24, centrados en un Canvas de 48x48."""
import logging
import tkinter as tk

_DESPLAZAMIENTO = 12


def dibujar(canvas: tk.Canvas, nombre: str, color: str) -> None:
    """Dibuja el icono `nombre` en `color`; los elementos llevan la etiqueta 'icono'."""
    funcion = _DIBUJOS.get(nombre)
    if funcion is None:
        logging.debug("Icono desconocido: %s", nombre)
        return
    canvas.delete("icono")
    funcion(canvas, color)


def _linea(canvas, color, *puntos):
    coords = [_DESPLAZAMIENTO + p for p in puntos]
    canvas.create_line(*coords, fill=color, width=2, tags=("icono",))


def _rectangulo(canvas, color, x1, y1, x2, y2):
    d = _DESPLAZAMIENTO
    canvas.create_rectangle(d + x1, d + y1, d + x2, d + y2,
                            outline=color, width=2, tags=("icono",))


def _oval(canvas, color, x1, y1, x2, y2):
    d = _DESPLAZAMIENTO
    canvas.create_oval(d + x1, d + y1, d + x2, d + y2,
                       outline=color, width=2, tags=("icono",))


def _inicio(canvas, color):
    _linea(canvas, color, 2, 11, 12, 3, 22, 11)
    _rectangulo(canvas, color, 5, 11, 19, 21)
    _rectangulo(canvas, color, 10, 15, 14, 21)


def _codigo(canvas, color):
    _linea(canvas, color, 9, 7, 3, 12, 9, 17)
    _linea(canvas, color, 15, 7, 21, 12, 15, 17)
    _linea(canvas, color, 13, 5, 11, 19)


def _bd(canvas, color):
    _oval(canvas, color, 3, 3, 21, 9)
    _linea(canvas, color, 3, 6, 3, 19)
    _linea(canvas, color, 21, 6, 21, 19)
    _oval(canvas, color, 3, 10, 21, 16)
    _oval(canvas, color, 3, 17, 21, 22)


def _red(canvas, color):
    _linea(canvas, color, 12, 7, 5, 17)
    _linea(canvas, color, 12, 7, 19, 17)
    _linea(canvas, color, 5, 17, 19, 17)
    _oval(canvas, color, 9, 3, 15, 9)
    _oval(canvas, color, 2, 15, 8, 21)
    _oval(canvas, color, 16, 15, 22, 21)


def _ajustes(canvas, color):
    _oval(canvas, color, 8, 8, 16, 16)
    for x1, y1, x2, y2 in ((12, 2, 12, 6), (12, 18, 12, 22),
                           (2, 12, 6, 12), (18, 12, 22, 12),
                           (5, 5, 8, 8), (16, 16, 19, 19),
                           (19, 5, 16, 8), (8, 16, 5, 19)):
        _linea(canvas, color, x1, y1, x2, y2)


_DIBUJOS = {
    "inicio": _inicio,
    "codigo": _codigo,
    "bd": _bd,
    "red": _red,
    "ajustes": _ajustes,
}
