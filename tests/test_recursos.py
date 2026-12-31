import os
import tkinter as tk

import pytest
from PIL import Image

from atrium.ui import recursos


TAMANOS = [16, 24, 32, 48, 64, 128, 256]


def test_rutas_de_recursos_existen_y_son_del_paquete():
    for tamano in TAMANOS:
        ruta = recursos.ruta_recurso("icono_%d.png" % tamano)
        assert os.path.isabs(ruta)
        assert os.path.commonpath([ruta, os.path.abspath("atrium")]) == os.path.abspath("atrium")
        assert os.path.isfile(ruta)
    assert os.path.isfile(recursos.ruta_recurso("atrium.ico"))


def test_png_tienen_dimensiones_de_su_nombre():
    for tamano in TAMANOS:
        ruta = recursos.ruta_recurso("icono_%d.png" % tamano)
        with Image.open(ruta) as img:
            assert img.size == (tamano, tamano)


def test_aplicar_icono_arranca_con_archivo_ausente(monkeypatch, caplog):
    try:
        root = tk.Tk()
        root.withdraw()
    except tk.TclError:
        pytest.skip("sin pantalla")

    real = recursos.ruta_recurso

    def falsa(nombre):
        if nombre == "icono_64.png":
            return os.path.join(os.path.dirname(real(nombre)), "no_existe.png")
        return real(nombre)

    monkeypatch.setattr(recursos, "ruta_recurso", falsa)
    with caplog.at_level("WARNING"):
        recursos.aplicar_icono(root)
    try:
        assert any("icono_64.png" in r.message or "no_existe.png" in r.message
                   for r in caplog.records)
        assert root.winfo_exists() == 1
    finally:
        root.destroy()


def test_aplicar_icono_arranca_con_archivo_corrupto(monkeypatch, caplog, tmp_path):
    try:
        root = tk.Tk()
        root.withdraw()
    except tk.TclError:
        pytest.skip("sin pantalla")

    real = recursos.ruta_recurso
    corrupto = tmp_path / "icono_32.png"
    corrupto.write_bytes(b"no es un png")

    def falsa(nombre):
        if nombre == "icono_32.png":
            return str(corrupto)
        return real(nombre)

    monkeypatch.setattr(recursos, "ruta_recurso", falsa)
    with caplog.at_level("WARNING"):
        recursos.aplicar_icono(root)
    try:
        assert any("icono_32.png" in r.message for r in caplog.records)
        assert root.winfo_exists() == 1
    finally:
        root.destroy()
