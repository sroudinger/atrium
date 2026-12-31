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
    # Engranaje: 8 dientes alrededor y agujero central.
    d = _DESPLAZAMIENTO
    puntos_exterior = []
    puntos_interior = []
    radio_ext = 9
    radio_int = 6
    radio_diente_ext = 11
    radio_diente_int = 7
    # 8 dientes, cada uno como un bloque rectangular en coordenadas polares aproximadas
    import math
    for i in range(8):
        ang = math.radians(i * 45)
        ang_a = math.radians(i * 45 - 12)
        ang_b = math.radians(i * 45 - 8)
        ang_c = math.radians(i * 45 + 8)
        ang_d = math.radians(i * 45 + 12)
        # base exterior
        puntos_exterior.extend([
            12 + radio_ext * math.cos(ang_a), 12 + radio_ext * math.sin(ang_a),
            12 + radio_diente_ext * math.cos(ang_b), 12 + radio_diente_ext * math.sin(ang_b),
            12 + radio_diente_ext * math.cos(ang_c), 12 + radio_diente_ext * math.sin(ang_c),
            12 + radio_ext * math.cos(ang_d), 12 + radio_ext * math.sin(ang_d),
        ])
    coords = [d + p for p in puntos_exterior]
    canvas.create_polygon(*coords, outline=color, fill="", width=2,
                          joinstyle="miter", tags=("icono",))
    _oval(canvas, color, 9, 9, 15, 15)


_DIBUJOS = {
    "inicio": _inicio,
    "codigo": _codigo,
    "bd": _bd,
    "red": _red,
    "ajustes": _ajustes,
}
