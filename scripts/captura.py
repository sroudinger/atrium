#!/usr/bin/env python3
"""Captura la UI de Atrium en las cinco vistas para revisión visual.

Se ejecuta con:
    xvfb-run -a -s "-screen 0 1280x800x24" .venv/bin/python scripts/captura.py
"""
from __future__ import print_function

import os
import sys
import tempfile

# Permite ejecutar como script desde la raíz del repo.
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if RAIZ not in sys.path:
    sys.path.insert(0, RAIZ)

from atrium.ui import app as ui_app


class DobleDialogos:
    def mostrar_error(self, *a, **k):
        return None

    def mostrar_info(self, *a, **k):
        return None

    def mostrar_aviso(self, *a, **k):
        return None

    def pedir_carpeta(self, *a, **k):
        return None

    def conflicto_externo(self, *a, **k):
        return "cancelar"

    def fallo_guardado(self, *a, **k):
        return "cancelar"


def capturar(root, ruta):
    try:
        from PIL import ImageGrab
    except Exception as e:
        print("No se pudo importar ImageGrab: %s" % e)
        return False
    root.update_idletasks()
    root.update()
    x = root.winfo_rootx()
    y = root.winfo_rooty()
    w = x + root.winfo_width()
    h = y + root.winfo_height()
    imagen = ImageGrab.grab(bbox=(x, y, w, h))
    imagen.save(ruta)
    print("captura: %s" % ruta)
    return True


def main():
    salida = "/tmp/atrium_capturas"
    if not os.path.isdir(salida):
        os.makedirs(salida)

    with tempfile.TemporaryDirectory() as tmp:
        datos = os.path.join(tmp, "datos")
        proy = os.path.join(tmp, "proyecto")
        os.makedirs(datos)
        os.makedirs(proy)
        with open(os.path.join(proy, "hola.py"), "w", encoding="utf-8") as f:
            f.write("print('hola Atrium')\n")

        doble = DobleDialogos()
        fabrica = {k: getattr(doble, k) for k in (
            "mostrar_error", "mostrar_info", "mostrar_aviso",
            "pedir_carpeta", "conflicto_externo", "fallo_guardado")}
        app = ui_app.App(datos, 47821, fabrica_dialogos=fabrica, ancho_inicial=1200)
        app._construir_ui()
        app.abrir_carpeta(proy)
        app.abrir_archivo("hola.py")
        app.root.update()

        for vista in ("codigo", "inicio", "bd", "red", "ajustes"):
            app.marco.cambiar_vista(vista)
            app.root.update()
            capturar(app.root, os.path.join(salida, "vista_%s.png" % vista))

        app._cerrando = True
        app._cancelar_bombeo()
        for ident in list(app._after_guardado):
            app._cancelar_guardado(ident)
        try:
            app.root.destroy()
        except Exception:
            pass

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
