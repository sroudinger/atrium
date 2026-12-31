
import os
import tkinter as tk

import pytest

from atrium.nucleo import config
from atrium.ui import app as ui_app


class DobleDialogos:
    def __init__(self):
        self.respuestas = {
            "pedir_carpeta": None,
            "conflicto_externo": "cancelar",
            "fallo_guardado": "cancelar",
        }

    def mostrar_error(self, *a, **k):
        return None

    def mostrar_info(self, *a, **k):
        return None

    def mostrar_aviso(self, *a, **k):
        return None

    def pedir_carpeta(self, *a, **k):
        return self.respuestas["pedir_carpeta"]

    def conflicto_externo(self, *a, **k):
        return self.respuestas["conflicto_externo"]

    def fallo_guardado(self, *a, **k):
        return self.respuestas["fallo_guardado"]

    def como_diccionario(self):
        return {k: getattr(self, k) for k in (
            "mostrar_error", "mostrar_info", "mostrar_aviso",
            "pedir_carpeta", "conflicto_externo", "fallo_guardado")}


def _proyecto(tmp_path, nombre="proy"):
    ruta = tmp_path / nombre
    ruta.mkdir(exist_ok=True)
    (ruta / "hola.py").write_text("print('hola')\n", encoding="utf-8")
    return ruta


def _crear(tmp_path, ancho):
    doble = DobleDialogos()
    try:
        aplicacion = ui_app.App(str(tmp_path / ("datos_%s" % ancho)), 47821,
                                fabrica_dialogos=doble.como_diccionario(),
                                ancho_inicial=ancho)
        aplicacion._construir_ui()
    except tk.TclError:
        pytest.skip("sin pantalla")
    proy = _proyecto(tmp_path, "proy_%s" % ancho)
    aplicacion.abrir_carpeta(str(proy))
    aplicacion.abrir_archivo("hola.py")
    aplicacion.root.update()
    return aplicacion


def _destruir(aplicacion):
    aplicacion._cerrando = True
    aplicacion._cancelar_bombeo()
    for ident in list(aplicacion._after_guardado):
        aplicacion._cancelar_guardado(ident)
    try:
        if aplicacion.root is not None:
            aplicacion.root.destroy()
    except tk.TclError:
        pass


def _centro(widget):
    return (widget.winfo_rootx() + max(0, widget.winfo_width() // 2),
            widget.winfo_rooty() + max(0, widget.winfo_height() // 2))


def _es_o_descendiente(hit, widget):
    actual = hit
    while actual is not None:
        if actual == widget:
            return True
        nombre = actual.winfo_parent()
        if not nombre:
            return False
        try:
            actual = actual.nametowidget(nombre)
        except Exception:
            return False
    return False


def _assert_hit(aplicacion, widget, nombre):
    aplicacion.root.update_idletasks()
    aplicacion.root.update()
    assert widget.winfo_ismapped(), nombre + " no está mapeado"
    assert widget.winfo_width() > 1, nombre + " ancho inválido: %s" % widget.winfo_width()
    assert widget.winfo_height() > 1, nombre + " alto inválido: %s" % widget.winfo_height()
    x, y = _centro(widget)
    hit = aplicacion.root.winfo_containing(x, y)
    assert hit is not None, nombre + " no tiene widget en su centro"
    assert _es_o_descendiente(hit, widget), (
        nombre + " tapado por %s" % hit)


def _assert_visibles(aplicacion):
    # Iconos: visibles, con dibujo dentro de 48x48 y no tapados.
    for nombre, canvas in aplicacion.marco._iconos.items():
        _assert_hit(aplicacion, canvas, "icono " + nombre)
        assert canvas.winfo_width() == 48, "icono %s ancho %s" % (nombre, canvas.winfo_width())
        assert canvas.winfo_height() == 48, "icono %s alto %s" % (nombre, canvas.winfo_height())
        bbox = canvas.bbox("all")
        assert bbox is not None, "icono %s sin dibujo" % nombre
        x1, y1, x2, y2 = bbox
        assert x1 >= 0 and y1 >= 0 and x2 <= 48 and y2 <= 48, (
            "icono %s dibujo fuera de 48x48: %s" % (nombre, bbox))

    # Lateral visible: en vista código debe mostrar Abrir carpeta y explorador.
    if aplicacion.marco.visible("lateral"):
        cuerpo = aplicacion.marco.cuerpo
        celda_lateral = cuerpo.grid_bbox(2, 0)
        assert aplicacion.marco.lateral.winfo_width() == celda_lateral[2], (
            "lateral ancho %s != columna %s" % (aplicacion.marco.lateral.winfo_width(), celda_lateral[2]))
        if aplicacion.marco.vista_actual() == "codigo":
            _assert_hit(aplicacion, aplicacion.btn_abrir, "botón Abrir carpeta")
            _assert_hit(aplicacion, aplicacion.explorador.arbol, "árbol del explorador")
            # también el bloque de nodos debe estar dentro del lateral
            nodos = [w for w in aplicacion._laterales["codigo"].winfo_children()
                     if isinstance(w, tk.Frame) and w.winfo_height() == 120]
            if nodos:
                _assert_hit(aplicacion, nodos[0], "bloque nodos")

    # Texto Sala (cuando visible).
    if aplicacion.marco.visible("sala"):
        sala_labels = [w for w in aplicacion.marco.sala.winfo_children()[0].winfo_children()
                       if isinstance(w, tk.Label) and str(w.cget("text")) in ("Sala", "SALA")]
        assert sala_labels, "no se encontró la etiqueta Sala"
        _assert_hit(aplicacion, sala_labels[0], "etiqueta Sala")
        celda_sala = aplicacion.marco.cuerpo.grid_bbox(6, 0)
        assert aplicacion.marco.sala.winfo_width() == celda_sala[2], (
            "sala ancho %s != columna %s" % (aplicacion.marco.sala.winfo_width(), celda_sala[2]))

    # Pestañas inferiores (cuando visibles).
    if aplicacion.marco.visible("inferior") and aplicacion.marco.vista_actual() == "codigo":
        for nombre in ("Consola", "Problemas", "Sincronización"):
            botones = [w for w in aplicacion.marco.inferior.winfo_children()[0].winfo_children()
                       if isinstance(w, tk.Button) and str(w.cget("text")) == nombre]
            assert botones, "no se encontró pestaña inferior %s" % nombre
            _assert_hit(aplicacion, botones[0], "pestaña inferior " + nombre)


def _assert_buscador(aplicacion):
    aplicacion.root.update_idletasks()
    aplicacion.root.update()
    caja = aplicacion.marco._caja_busqueda
    assert caja.winfo_ismapped()
    centro_ventana = aplicacion.root.winfo_width() / 2
    centro_caja = caja.winfo_rootx() - aplicacion.root.winfo_rootx() + caja.winfo_width() / 2
    assert abs(centro_caja - centro_ventana) <= 2, (
        "buscador no centrado: centro caja=%s centro ventana=%s" % (centro_caja, centro_ventana))
    # No solaparse con ID.
    id_label = aplicacion.marco.lbl_id
    derecha_id = id_label.winfo_x() + id_label.winfo_width()
    izquierda_caja = caja.winfo_x()
    assert izquierda_caja >= derecha_id, (
        "buscador solapa ID: id_der=%s caja_izq=%s" % (derecha_id, izquierda_caja))


def _escenarios(aplicacion):
    vistas = ["inicio", "codigo", "bd", "red", "ajustes"]
    for vista in vistas:
        aplicacion.marco.cambiar_vista(vista)
        aplicacion.root.update()
        _assert_visibles(aplicacion)
        _assert_buscador(aplicacion)
    # volver a codigo y alternar paneles
    aplicacion.marco.cambiar_vista("codigo")
    for panel in ("lateral", "inferior", "sala"):
        # ocultar
        if aplicacion.marco.visible(panel):
            aplicacion.marco.alternar(panel)
        aplicacion.root.update()
        # mostrar
        if not aplicacion.marco.visible(panel):
            aplicacion.marco.alternar(panel)
        aplicacion.root.update()
        _assert_visibles(aplicacion)
        _assert_buscador(aplicacion)


@pytest.mark.parametrize("ancho", [1024, 1280])
def test_widgets_visibles_no_tapados_en_vistas_y_paneles(tmp_path, ancho):
    aplicacion = _crear(tmp_path, ancho)
    try:
        _escenarios(aplicacion)
    finally:
        _destruir(aplicacion)
