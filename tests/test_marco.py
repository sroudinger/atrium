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

    def mostrar_error(self, root, titulo, mensaje):
        return None

    def mostrar_info(self, root, titulo, mensaje):
        return None

    def mostrar_aviso(self, root, titulo, mensaje):
        return None

    def pedir_carpeta(self, root, inicial=None):
        return self.respuestas["pedir_carpeta"]

    def conflicto_externo(self, root, nombre, borrado=False):
        return self.respuestas["conflicto_externo"]

    def fallo_guardado(self, root, nombre, detalle, permitir_descartar=False):
        return self.respuestas["fallo_guardado"]

    def como_diccionario(self):
        return {k: getattr(self, k) for k in (
            "mostrar_error", "mostrar_info", "mostrar_aviso",
            "pedir_carpeta", "conflicto_externo", "fallo_guardado")}


def _crear_app(tmp_path, ancho=1200):
    doble = DobleDialogos()
    try:
        aplicacion = ui_app.App(str(tmp_path / "datos"), 47821,
                                fabrica_dialogos=doble.como_diccionario(),
                                ancho_inicial=ancho)
        aplicacion._construir_ui()
    except tk.TclError:
        pytest.skip("sin pantalla")
    return aplicacion, doble


@pytest.fixture
def app(tmp_path):
    aplicacion, doble = _crear_app(tmp_path)
    yield aplicacion, doble, tmp_path
    aplicacion._cerrando = True
    aplicacion._cancelar_bombeo()
    for ident in list(aplicacion._after_guardado):
        aplicacion._cancelar_guardado(ident)
    try:
        if aplicacion.root is not None:
            aplicacion.root.destroy()
    except tk.TclError:
        pass


def _proyecto(tmp_path, nombre="proy"):
    ruta = tmp_path / nombre
    ruta.mkdir(exist_ok=True)
    return ruta


def _abrir_py(app_obj, tmp_path, nombre="a.py", contenido="uno\n", nombre_proy="proy"):
    proy = _proyecto(tmp_path, nombre_proy)
    ruta = proy / nombre
    ruta.write_text(contenido, encoding="utf-8")
    assert app_obj.abrir_carpeta(str(proy))
    app_obj.abrir_archivo(nombre)
    return proy, ruta


def test_iconos_cambian_vista_y_activo_alterna_lateral(app):
    aplicacion, _doble, _tmp = app
    nombres = ["inicio", "codigo", "bd", "red", "ajustes"]
    for nombre in nombres:
        canvas = aplicacion.marco._iconos[nombre]
        aplicacion.root.update()
        canvas.focus_force()
        canvas.event_generate("<Button-1>", x=24, y=24)
        aplicacion.root.update()
        assert aplicacion.marco.vista_actual() == nombre
        if nombre == "codigo":
            # clic en el activo alterna lateral
            assert aplicacion.marco.visible("lateral") is True
            canvas.event_generate("<Button-1>", x=24, y=24)
            aplicacion.root.update()
            assert aplicacion.marco.visible("lateral") is False
            canvas.event_generate("<Button-1>", x=24, y=24)
            aplicacion.root.update()
            assert aplicacion.marco.visible("lateral") is True
    # Enter y espacio también cambian
    for nombre, tecla in (("bd", "<Return>"), ("red", "<space>")):
        canvas = aplicacion.marco._iconos[nombre]
        canvas.focus_force()
        aplicacion.root.update()
        canvas.event_generate(tecla)
        aplicacion.root.update()
        assert aplicacion.marco.vista_actual() == nombre


def test_cambiar_vista_no_destruye_editores(app):
    aplicacion, _doble, tmp = app
    _proy, _ruta = _abrir_py(aplicacion, tmp)
    ed = aplicacion._editores["a.py"]
    ed.texto.insert("end", "dos\n")
    ed.texto.mark_set("insert", "1.2")
    ed.texto.see("insert")
    texto_antes = ed.texto.get("1.0", "end-1c")
    cursor_antes = ed.texto.index("insert")
    widget_antes = ed.texto
    for vista in ("inicio", "bd", "red", "ajustes", "codigo"):
        aplicacion.marco.cambiar_vista(vista)
        aplicacion.root.update_idletasks()
    assert "a.py" in aplicacion._editores
    ed2 = aplicacion._editores["a.py"]
    assert ed2 is ed
    assert ed2.texto is widget_antes
    assert ed2.texto.get("1.0", "end-1c") == texto_antes
    assert ed2.texto.index("insert") == cursor_antes
    assert ed2.sucio is True


def _assert_atajo_panel(aplicacion, tecla, panel, minuscula=True):
    aplicacion.marco.cambiar_vista("codigo")
    if not aplicacion.marco.visible(panel):
        aplicacion.marco.alternar(panel)
    ed = aplicacion._editores["a.py"]
    aplicacion.root.update()
    ed.texto.focus_force()
    ed.texto.mark_set("insert", "1.2")
    aplicacion.root.update()
    antes_cursor = ed.texto.index("insert")
    antes_texto = ed.texto.get("1.0", "end-1c")
    antes_visible = aplicacion.marco.visible(panel)
    secuencia = "<Control-%s>" % (tecla.lower() if minuscula else tecla.upper())
    ed.texto.event_generate(secuencia)
    aplicacion.root.update()
    assert aplicacion.marco.visible(panel) is (not antes_visible)
    assert ed.texto.index("insert") == antes_cursor
    assert ed.texto.get("1.0", "end-1c") == antes_texto
    # repetir (mayúscula/minúscula según el caso) vuelve al estado anterior
    secuencia2 = "<Control-%s>" % (tecla.upper() if minuscula else tecla.lower())
    ed.texto.focus_force()
    ed.texto.mark_set("insert", "1.2")
    aplicacion.root.update()
    ed.texto.event_generate(secuencia2)
    aplicacion.root.update()
    assert aplicacion.marco.visible(panel) is antes_visible
    assert ed.texto.index("insert") == antes_cursor


def test_ctrl_b_y_ctrl_j_sobre_texto_no_mueven_cursor_y_alternan_una_vez(app):
    aplicacion, _doble, tmp = app
    _proy, _ruta = _abrir_py(aplicacion, tmp, contenido="hola mundo\n")
    _assert_atajo_panel(aplicacion, "b", "lateral", minuscula=True)
    _assert_atajo_panel(aplicacion, "j", "inferior", minuscula=True)

    # Tras recarga, los atajos siguen funcionando.
    ed = aplicacion._editores["a.py"]
    ed.aplicar_recarga({"ruta_rel": "a.py", "modo": "texto", "texto": "recargado\n",
                        "bom": "", "eol": "\n", "editable": True,
                        "mtime_ns": None, "tamano": None, "permisos": None})
    aplicacion._al_cambiar_pestana("a.py")
    _assert_atajo_panel(aplicacion, "b", "lateral", minuscula=False)
    _assert_atajo_panel(aplicacion, "j", "inferior", minuscula=False)


def test_persistencia_paneles_y_config_erronea(tmp_path):
    aplicacion, _doble = _crear_app(tmp_path, ancho=1280)
    try:
        aplicacion.marco.alternar("lateral")
        aplicacion.marco.alternar("inferior")
        aplicacion.marco.alternar("sala")
        esperado = aplicacion.marco.estado_paneles()
    finally:
        aplicacion._cerrando = True
        aplicacion._cancelar_bombeo()
        aplicacion.root.destroy()

    aplicacion2, _ = _crear_app(tmp_path, ancho=1280)
    try:
        assert aplicacion2.marco.estado_paneles() == esperado
        # sala se guardó porque el usuario la alternó
        ruta_cfg = os.path.join(str(tmp_path / "datos"), "config.json")
        datos = config.cargar_json(ruta_cfg, {})
        assert datos["ui"]["sala"] is True or datos["ui"]["sala"] is False
    finally:
        aplicacion2._cerrando = True
        aplicacion2._cancelar_bombeo()
        aplicacion2.root.destroy()

    # Config corrupta: usa predeterminados
    ruta_cfg = os.path.join(str(tmp_path / "datos"), "config.json")
    with open(ruta_cfg, "w", encoding="utf-8") as f:
        f.write("{corrupto")
    aplicacion3, _ = _crear_app(tmp_path, ancho=1280)
    try:
        assert aplicacion3.marco.estado_paneles() == {"lateral": True, "inferior": True, "sala": True}
    finally:
        aplicacion3._cerrando = True
        aplicacion3._cancelar_bombeo()
        aplicacion3.root.destroy()

    # Tipos erróneos: conserva otras claves y usa predeterminados
    config.guardar_json(ruta_cfg, {"puerto": 47821, "ui": {"lateral": "no", "inferior": 1, "sala": "x"}})
    aplicacion4, _ = _crear_app(tmp_path, ancho=1024)
    try:
        assert aplicacion4.marco.estado_paneles() == {"lateral": True, "inferior": True, "sala": False}
        datos = config.cargar_json(ruta_cfg, {})
        assert datos.get("puerto") == 47821
    finally:
        aplicacion4._cerrando = True
        aplicacion4._cancelar_bombeo()
        aplicacion4.root.destroy()


def test_sala_segun_ancho_con_null(tmp_path):
    # 1024 -> oculta
    ruta_cfg = os.path.join(str(tmp_path / "datos"), "config.json")
    config.guardar_json(ruta_cfg, {"ui": {"lateral": True, "inferior": True, "sala": None}})
    aplicacion, _ = _crear_app(tmp_path, ancho=1024)
    try:
        assert aplicacion.marco.visible("sala") is False
    finally:
        aplicacion._cerrando = True
        aplicacion._cancelar_bombeo()
        aplicacion.root.destroy()

    # 1280 -> visible con null
    aplicacion2, _ = _crear_app(tmp_path, ancho=1280)
    try:
        assert aplicacion2.marco.visible("sala") is True
    finally:
        aplicacion2._cerrando = True
        aplicacion2._cancelar_bombeo()
        aplicacion2.root.destroy()


def test_diez_pestanas_a_1024_activa_visible_y_menu(tmp_path):
    aplicacion, _doble = _crear_app(tmp_path, ancho=1024)
    try:
        proy = _proyecto(tmp_path)
        for i in range(10):
            (proy / ("archivo_%02d.py" % i)).write_text("x", encoding="utf-8")
        # nombre repetido en otra carpeta
        sub = proy / "sub"
        sub.mkdir()
        (sub / "archivo_00.py").write_text("y", encoding="utf-8")
        aplicacion.abrir_carpeta(str(proy))
        for i in range(10):
            aplicacion.abrir_archivo("archivo_%02d.py" % i)
        aplicacion.abrir_archivo("sub/archivo_00.py")
        # límite 10: la 11ª (sub/archivo_00.py) no se abre si ya hay 10; abrimos en otro caso
        aplicacion.root.update_idletasks()
        assert len(aplicacion.pestanas.lista()) == 10
        actual = aplicacion.pestanas.actual()
        assert actual is not None
        marco_actual = aplicacion.pestanas._piezas[actual]["marco"]
        assert marco_actual.winfo_manager() != ""
        # menú lista las 10
        aplicacion.pestanas._construir_menu()
        fin = aplicacion.pestanas._menu.index("end")
        assert fin is not None and (fin + 1) == 10
        # nombres repetidos: al tener uno fuera del límite, comprobamos la etiqueta con un caso controlado
    finally:
        aplicacion._cerrando = True
        aplicacion._cancelar_bombeo()
        aplicacion.root.destroy()

    # caso controlado de desambiguación con nombre repetido visible
    aplicacion2, _ = _crear_app(tmp_path, ancho=1024)
    try:
        proy = _proyecto(tmp_path, "proy2")
        (proy / "main.py").write_text("a", encoding="utf-8")
        sub = proy / "pkg"
        sub.mkdir()
        (sub / "main.py").write_text("b", encoding="utf-8")
        for i in range(8):
            (proy / ("f%d.py" % i)).write_text("x", encoding="utf-8")
        aplicacion2.abrir_carpeta(str(proy))
        aplicacion2.abrir_archivo("main.py")
        aplicacion2.abrir_archivo("pkg/main.py")
        for i in range(8):
            aplicacion2.abrir_archivo("f%d.py" % i)
        aplicacion2.root.update_idletasks()
        assert len(aplicacion2.pestanas.lista()) == 10
        aplicacion2.pestanas._construir_menu()
        etiquetas = [aplicacion2.pestanas._menu.entrycget(i, "label")
                     for i in range(aplicacion2.pestanas._menu.index("end") + 1)]
        assert "main.py (proy2)" in etiquetas or "main.py (raíz)" in etiquetas
        assert "main.py (pkg)" in etiquetas
        # activa visible
        actual = aplicacion2.pestanas.actual()
        assert aplicacion2.pestanas._piezas[actual]["marco"].winfo_manager() != ""
    finally:
        aplicacion2._cerrando = True
        aplicacion2._cancelar_bombeo()
        aplicacion2.root.destroy()


def test_actualizar_muestra_archivo_externo_y_conserva_abiertos(app):
    aplicacion, _doble, tmp = app
    proy = _proyecto(tmp)
    sub = proy / "carpeta"
    sub.mkdir()
    (sub / "a.py").write_text("a", encoding="utf-8")
    (proy / "b.py").write_text("b", encoding="utf-8")
    aplicacion.abrir_carpeta(str(proy))
    # abrir carpeta en árbol y abrir archivo
    aplicacion.abrir_archivo("carpeta/a.py")
    # expandir carpeta y seleccionar
    item_carpeta = aplicacion.explorador._nodos["carpeta"]
    aplicacion.explorador.arbol.item(item_carpeta, open=True)
    aplicacion.explorador.seleccionar("carpeta/a.py")
    aplicacion.root.update_idletasks()
    # crear archivo externo
    (sub / "nuevo.py").write_text("nuevo", encoding="utf-8")
    abiertos_antes = list(aplicacion.pestanas.lista())
    ed_antes = aplicacion._editores["carpeta/a.py"]
    aplicacion.explorador.actualizar()
    aplicacion.root.update_idletasks()
    # archivo nuevo aparece
    item_carpeta = aplicacion.explorador._nodos["carpeta"]
    nombres = [aplicacion.explorador.arbol.item(i, "text")
               for i in aplicacion.explorador.arbol.get_children(item_carpeta)]
    assert "nuevo.py" in nombres
    # carpeta sigue abierta y selección conservada
    assert bool(aplicacion.explorador.arbol.item(item_carpeta, "open")) is True
    seleccion = aplicacion.explorador.arbol.selection()
    assert seleccion and seleccion[0] == aplicacion.explorador._nodos["carpeta/a.py"]
    # editores intactos
    assert list(aplicacion.pestanas.lista()) == abiertos_antes
    assert aplicacion._editores["carpeta/a.py"] is ed_antes

def test_tooltip_pendiente_se_cancela_al_destruir_root(tmp_path):
    aplicacion, _doble = _crear_app(tmp_path, ancho=1200)
    try:
        canvas = aplicacion.marco._iconos["inicio"]
        aplicacion.root.update()
        canvas.event_generate("<Enter>", x=24, y=24)
        aplicacion.root.update()
        assert aplicacion.marco._after_tooltip is not None
    except Exception:
        try:
            aplicacion.root.destroy()
        except Exception:
            pass
        raise
    # Simula teardown de pruebas: cancelar bombeo/guardados y destruir root.
    aplicacion._cerrando = True
    aplicacion._cancelar_bombeo()
    for ident in list(aplicacion._after_guardado):
        aplicacion._cancelar_guardado(ident)
    try:
        aplicacion.root.destroy()
    except tk.TclError as e:
        raise AssertionError("destroy lanzó TclError: %s" % e)
    assert aplicacion.marco._after_tooltip is None
