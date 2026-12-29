import random
import tkinter as tk

import pytest

from atrium.nucleo.documento import Documento
from atrium.ui.puente_editor import PuenteEditor


def widget_texto(p):
    return p._crudo("get", "1.0", "end-1c")


@pytest.fixture
def raiz():
    try:
        r = tk.Tk()
    except tk.TclError:
        pytest.skip("sin pantalla")
    r.withdraw()
    yield r
    r.destroy()


def test_dos_editores_con_cambios_cruzados(raiz):
    for semilla in range(100):
        r = random.Random(semilla)
        host = Documento("uno\ndos ñ\n")
        d1, d2 = Documento(), Documento()
        d1.aplicar_remoto(host.update_desde())
        d2.aplicar_remoto(host.update_desde())
        c1, c2 = [], []
        e1 = PuenteEditor(tk.Text(raiz), d1, c1.append)
        e2 = PuenteEditor(tk.Text(raiz), d2, c2.append)
        for _ in range(6):
            for e in (e1, e2):
                i = "1.0 + %d chars" % r.randint(0, len(e.doc.texto) + 1)
                azar = r.random()
                if azar < 0.5:
                    e.w.insert(i, r.choice(["a", "ñ", "\n", "xy"]))
                elif azar < 0.8:
                    e.w.delete(i)
                elif azar < 0.9:
                    e.w.delete("1.0", "end")
                else:
                    e._deshacer()
            while c1:
                e2.aplicar_remoto(c1.pop(0))
            while c2:
                e1.aplicar_remoto(c2.pop(0))
            assert d1.texto == d2.texto == widget_texto(e1) == widget_texto(e2)


def test_solo_lectura_y_emoji(raiz):
    d = Documento("a")
    e = PuenteEditor(tk.Text(raiz), d, lambda u: None)
    e.w.insert("end", "\U0001F600")
    assert d.texto == "a"
    e.solo_lectura = True
    e.w.insert("end", "z")
    e.w.delete("1.0")
    assert d.texto == "a" == widget_texto(e)

def test_cerrar_libera_puente_y_documento(raiz):
    import gc
    import weakref

    def crear():
        w = tk.Text(raiz)
        p = PuenteEditor(w, Documento("hola"), lambda u: None)
        rp = weakref.ref(p)
        rd = weakref.ref(p.doc)
        p.cerrar()
        p.cerrar()  # idempotente
        w.destroy()
        del w, p
        return rp, rd

    rp, rd = crear()
    gc.collect()
    gc.collect()
    assert rp() is None
    assert rd() is None

def test_destruir_y_recargar_liberan_y_conservan_restringido(raiz):
    import gc
    import weakref

    from atrium.ui.editor import EditorArchivo

    archivo = {
        "ruta_rel": "a.py", "modo": "texto", "editable": True,
        "texto": "hola", "bom": "", "eol": "\n",
        "mtime_ns": 1, "tamano": 4, "permisos": 0o644,
    }
    refs = {}

    def crear_y_recargar():
        ed = EditorArchivo(raiz, archivo, restringido=True)
        refs["p"] = weakref.ref(ed.puente)
        refs["d"] = weakref.ref(ed.documento)
        ed.aplicar_recarga(archivo)
        refs["restringido"] = ed.puente.restringido
        refs["p2"] = weakref.ref(ed.puente)
        refs["d2"] = weakref.ref(ed.documento)
        ed.destruir()
        ed.marco.destroy()

    crear_y_recargar()
    gc.collect()
    assert refs["p"]() is None
    assert refs["d"]() is None
    assert refs["restringido"] is True
    assert refs["p2"]() is None
    assert refs["d2"]() is None
