import logging
import os
import tkinter as tk
from types import SimpleNamespace

import pytest
from PIL import Image

from atrium.nucleo import proyecto
from atrium.ui import app as ui_app


class DobleDialogos:
    """Sustituye todos los messagebox/filedialog; nunca abre diálogos reales."""

    def __init__(self):
        self.llamadas = []
        self.respuestas = {
            "pedir_carpeta": None,
            "confirmar_cerrar_sin_guardar": "cancelar",
            "conflicto_externo": "cancelar",
            "fallo_guardado": "cancelar",
        }
        self.al_conflicto = None

    def mostrar_error(self, root, titulo, mensaje):
        self.llamadas.append(("error", titulo, mensaje))

    def mostrar_info(self, root, titulo, mensaje):
        self.llamadas.append(("info", titulo, mensaje))

    def mostrar_aviso(self, root, titulo, mensaje):
        self.llamadas.append(("aviso", titulo, mensaje))

    def pedir_carpeta(self, root, inicial=None):
        self.llamadas.append(("pedir_carpeta", inicial))
        return self.respuestas["pedir_carpeta"]

    def confirmar_cerrar_sin_guardar(self, root, nombre):
        self.llamadas.append(("confirmar_cerrar_sin_guardar", nombre))
        return self.respuestas["confirmar_cerrar_sin_guardar"]

    def conflicto_externo(self, root, nombre, borrado=False):
        self.llamadas.append(("conflicto_externo", nombre, borrado))
        if self.al_conflicto:
            self.al_conflicto(nombre, borrado)
        respuesta = self.respuestas["conflicto_externo"]
        if isinstance(respuesta, list):
            return respuesta.pop(0) if len(respuesta) > 1 else respuesta[0]
        return respuesta

    def fallo_guardado(self, root, nombre, detalle):
        self.llamadas.append(("fallo_guardado", nombre, detalle))
        return self.respuestas["fallo_guardado"]

    def como_diccionario(self):
        return {k: getattr(self, k) for k in (
            "mostrar_error", "mostrar_info", "mostrar_aviso", "pedir_carpeta",
            "confirmar_cerrar_sin_guardar", "conflicto_externo", "fallo_guardado")}


@pytest.fixture
def app(tmp_path):
    doble = DobleDialogos()
    try:
        aplicacion = ui_app.App(str(tmp_path / "datos"), 47821,
                                fabrica_dialogos=doble.como_diccionario())
        aplicacion._construir_ui()
    except tk.TclError:
        pytest.skip("sin pantalla")
    yield aplicacion, doble, tmp_path
    aplicacion._cerrando = True
    aplicacion._cancelar_bombeo()
    for ident in list(aplicacion._after_guardado):
        aplicacion._cancelar_guardado(ident)
    try:
        aplicacion.root.destroy()
    except Exception:
        pass


def _proyecto(tmp_path, nombre="proy"):
    ruta = tmp_path / nombre
    ruta.mkdir(exist_ok=True)
    return ruta


def _hijos(w):
    for hijo in w.winfo_children():
        yield hijo
        for nieto in _hijos(hijo):
            yield nieto


def test_ventana_minima_secciones_deshabilitadas_y_bombeo(app):
    aplicacion, _doble, _tmp = app
    assert aplicacion.root.minsize() == (1024, 600)
    etiquetas = {id(w): str(w.cget("text")) for w in _hijos(aplicacion.root)
                 if isinstance(w, tk.Button)}
    for nombre in ("BD", "Red", "Historial", "Ajustes"):
        coincidencia = [w for w in _hijos(aplicacion.root)
                        if isinstance(w, tk.Button) and str(w.cget("text")) == nombre]
        assert coincidencia and str(coincidencia[0].cget("state")) == "disabled"
    assert any(isinstance(w, tk.Button) and str(w.cget("text")) == "Abrir carpeta"
               for w in _hijos(aplicacion.root))
    aplicacion._bombear()
    assert aplicacion._after_bombeo is not None
    aplicacion._cancelar_bombeo()


def test_modo_local_puente_sin_restriccion_y_copia_al_sistema(app):
    aplicacion, _doble, tmp = app
    proy = _proyecto(tmp)
    (proy / "a.py").write_text("hola\n", encoding="utf-8")
    assert aplicacion.abrir_carpeta(str(proy))
    aplicacion.abrir_archivo("a.py")
    ed = aplicacion._editores["a.py"]
    assert ed.puente.restringido is False
    assert ed.puente.solo_lectura is False
    ed.seleccionar_todo()
    ed.puente._copiar()
    aplicacion.root.update()
    assert aplicacion.root.clipboard_get() == "hola\n"


def test_ctrl_s_ctrl_a_y_bloq_mayus_devuelven_break(app):
    aplicacion, _doble, tmp = app
    proy = _proyecto(tmp)
    ruta = proy / "a.py"
    ruta.write_text("uno\n", encoding="utf-8")
    aplicacion.abrir_carpeta(str(proy))
    aplicacion.abrir_archivo("a.py")
    ed = aplicacion._editores["a.py"]
    ed.texto.insert("1.0", "cero\n")
    assert ed.sucio is True
    evento = SimpleNamespace(keysym="S", state=0x4)
    assert aplicacion._atajo_guardar(evento) == "break"
    assert aplicacion._atajo_seleccionar_todo(evento) == "break"
    assert ed.sucio is False
    assert ruta.read_text(encoding="utf-8") == "cero\nuno\n"
    assert ed.texto.tag_ranges("sel")
    assert aplicacion._atajo_abrir(evento) == "break"
    assert aplicacion._atajo_cerrar(evento) == "break"
    assert "a.py" not in aplicacion._editores


def test_ctrl_o_y_limite_de_pestanas_y_boton_cerrar(app):
    aplicacion, doble, tmp = app
    proy = _proyecto(tmp)
    for i in range(11):
        (proy / ("f%02d.py" % i)).write_text("x", encoding="utf-8")
    doble.respuestas["pedir_carpeta"] = str(proy)
    evento = SimpleNamespace(keysym="O", state=0x4)
    assert aplicacion._atajo_abrir(evento) == "break"
    assert aplicacion.raiz_proyecto == str(proy)
    for i in range(10):
        aplicacion.abrir_archivo("f%02d.py" % i)
    assert len(aplicacion.pestanas.lista()) == 10
    aplicacion.abrir_archivo("f10.py")
    assert aplicacion.pestanas.tiene("f10.py") is False
    assert any(ll[0] == "error" for ll in doble.llamadas)
    botones_cerrar = [w for w in _hijos(aplicacion.pestanas.marco)
                      if isinstance(w, tk.Button) and str(w.cget("text")) == "×"]
    assert len(botones_cerrar) == 10
    actual = aplicacion.pestanas.actual()
    assert aplicacion._atajo_cerrar(SimpleNamespace(keysym="W", state=0x4)) == "break"
    assert aplicacion.pestanas.tiene(actual) is False


def test_cerrar_pestana_sucia_cancelar_guardar_y_descartar(app):
    aplicacion, doble, tmp = app
    proy = _proyecto(tmp)
    ruta = proy / "a.py"
    ruta.write_text("uno\n", encoding="utf-8")
    aplicacion.abrir_carpeta(str(proy))
    aplicacion.abrir_archivo("a.py")
    ed = aplicacion._editores["a.py"]
    ed.texto.insert("end", "dos\n")

    doble.respuestas["confirmar_cerrar_sin_guardar"] = "cancelar"
    aplicacion.al_cerrar_pestana("a.py")
    assert aplicacion.pestanas.tiene("a.py")
    assert ruta.read_text(encoding="utf-8") == "uno\n"

    doble.respuestas["confirmar_cerrar_sin_guardar"] = "guardar"
    aplicacion.al_cerrar_pestana("a.py")
    assert not aplicacion.pestanas.tiene("a.py")
    assert ruta.read_text(encoding="utf-8") == "uno\ndos\n"

    aplicacion.abrir_archivo("a.py")
    aplicacion._editores["a.py"].texto.insert("end", "tres\n")
    doble.respuestas["confirmar_cerrar_sin_guardar"] = "descartar"
    aplicacion.al_cerrar_pestana("a.py")
    assert not aplicacion.pestanas.tiene("a.py")
    assert ruta.read_text(encoding="utf-8") == "uno\ndos\n"


def test_fallo_al_guardar_ofrece_reintentar_descartar_cancelar(app, monkeypatch):
    aplicacion, doble, tmp = app
    proy = _proyecto(tmp)
    ruta = proy / "a.py"
    ruta.write_text("uno\n", encoding="utf-8")
    aplicacion.abrir_carpeta(str(proy))
    aplicacion.abrir_archivo("a.py")
    aplicacion._editores["a.py"].texto.insert("end", "dos\n")

    real = proyecto.os.replace
    fallos = {"activo": True}

    def falla(o, d):
        if fallos["activo"]:
            raise PermissionError("antivirus")
        return real(o, d)

    monkeypatch.setattr(proyecto.os, "replace", falla)
    monkeypatch.setattr(proyecto.time, "sleep", lambda s: None)

    doble.respuestas["confirmar_cerrar_sin_guardar"] = "guardar"
    doble.respuestas["fallo_guardado"] = "cancelar"
    aplicacion.al_cerrar_pestana("a.py")
    assert aplicacion.pestanas.tiene("a.py")
    assert any(ll[0] == "fallo_guardado" for ll in doble.llamadas)

    doble.respuestas["fallo_guardado"] = "descartar"
    aplicacion.al_cerrar_pestana("a.py")
    assert not aplicacion.pestanas.tiene("a.py")
    assert ruta.read_text(encoding="utf-8") == "uno\n"

    # Reintentar con guardado que ahora funciona
    aplicacion.abrir_archivo("a.py")
    aplicacion._editores["a.py"].texto.insert("end", "tres\n")
    fallos["activo"] = False
    doble.respuestas["fallo_guardado"] = "reintentar"
    aplicacion.al_cerrar_pestana("a.py")
    assert not aplicacion.pestanas.tiene("a.py")
    assert ruta.read_text(encoding="utf-8") == "uno\ntres\n"


def _cambiar_fuera(ruta, contenido):
    ruta.write_text(contenido, encoding="utf-8")
    st = os.stat(str(ruta))
    os.utime(str(ruta), ns=(st.st_atime_ns, st.st_mtime_ns + 10_000_000))


def test_conflicto_externo_cancelar_disco_y_recomprobar_mtime(app):
    aplicacion, doble, tmp = app
    proy = _proyecto(tmp)
    ruta = proy / "a.py"
    ruta.write_text("uno\n", encoding="utf-8")
    aplicacion.abrir_carpeta(str(proy))
    aplicacion.abrir_archivo("a.py")
    ed = aplicacion._editores["a.py"]
    ed.texto.insert("end", "dos\n")

    # Mismo tamaño, mtime distinto: debe detectar cambio externo.
    _cambiar_fuera(ruta, "xxx\n")
    doble.respuestas["conflicto_externo"] = "cancelar"
    assert aplicacion.guardar_actual() is False
    assert ruta.read_text(encoding="utf-8") == "xxx\n"
    assert ed.sucio is True
    assert any(ll[0] == "conflicto_externo" and ll[2] is False for ll in doble.llamadas)

    doble.respuestas["conflicto_externo"] = "disco"
    assert aplicacion.guardar_actual() is False
    assert ed.sucio is False
    assert ed.texto_actual() == "xxx\n"
    assert any(ll[0] == "aviso" for ll in doble.llamadas)

    # 'mio' con nuevo cambio entre detección y recomprobación vuelve a preguntar.
    ed.texto.insert("end", "local\n")
    _cambiar_fuera(ruta, "externo\n")
    vuelve_a_cambiar = {"hecho": False}

    def cambiar_otra_vez(_nombre, _borrado):
        if not vuelve_a_cambiar["hecho"]:
            vuelve_a_cambiar["hecho"] = True
            _cambiar_fuera(ruta, "externo2\n")

    doble.al_conflicto = cambiar_otra_vez
    doble.respuestas["conflicto_externo"] = "mio"
    total_antes = sum(1 for ll in doble.llamadas if ll[0] == "conflicto_externo")
    aplicacion.guardar_actual()
    assert sum(1 for ll in doble.llamadas if ll[0] == "conflicto_externo") == total_antes + 2
    assert ruta.read_text(encoding="utf-8") == "xxx\nlocal\n"

    # 'mio' sin cambios intermedios sí sobrescribe.
    ed.texto.insert("end", "final\n")
    _cambiar_fuera(ruta, "otro\n")
    doble.al_conflicto = None
    assert aplicacion.guardar_actual() is True
    assert ruta.read_text(encoding="utf-8") == "xxx\nlocal\nfinal\n"
    assert ed.sucio is False


def test_conflicto_borrado_ofrece_recrear_o_cancelar(app):
    aplicacion, doble, tmp = app
    proy = _proyecto(tmp)
    ruta = proy / "a.py"
    ruta.write_text("uno\n", encoding="utf-8")
    aplicacion.abrir_carpeta(str(proy))
    aplicacion.abrir_archivo("a.py")
    ed = aplicacion._editores["a.py"]
    ed.texto.insert("end", "dos\n")
    ruta.unlink()

    doble.respuestas["conflicto_externo"] = "cancelar"
    assert aplicacion.guardar_actual() is False
    assert not ruta.exists()
    assert ed.sucio is True

    doble.respuestas["conflicto_externo"] = "mio"
    assert aplicacion.guardar_actual() is True
    assert ruta.read_text(encoding="utf-8") == "uno\ndos\n"
    assert ed.sucio is False


def test_no_editables_no_se_guardan_e_imagen_muestra_pendiente(app):
    aplicacion, doble, tmp = app
    proy = _proyecto(tmp)
    (proy / "bin.txt").write_bytes(b"hola\x00mundo")
    (proy / "emoji.txt").write_text("a \U0001F600", encoding="utf-8")
    Image.new("RGB", (4, 4), "blue").save(str(proy / "img.png"), format="PNG")
    aplicacion.abrir_carpeta(str(proy))
    for nombre in ("bin.txt", "emoji.txt", "img.png"):
        aplicacion.abrir_archivo(nombre)
        ed = aplicacion._editores[nombre]
        assert ed.puede_guardar() is False
        assert aplicacion.guardar_editor(nombre) is False
    assert (proy / "bin.txt").read_bytes() == b"hola\x00mundo"
    imagen = aplicacion._editores["img.png"]
    textos = [str(w.cget("text")) for w in _hijos(imagen.marco) if isinstance(w, tk.Label)]
    assert "Vista de imagen pendiente." in textos


def test_carpeta_invalida_mantiene_proyecto_y_cambio_de_carpeta_guarda(app):
    aplicacion, doble, tmp = app
    proy1 = _proyecto(tmp, "proy1")
    proy2 = _proyecto(tmp, "proy2")
    datos = tmp / "datos"
    datos.mkdir(exist_ok=True)
    (proy1 / "a.py").write_text("uno\n", encoding="utf-8")
    (proy2 / "b.py").write_text("dos\n", encoding="utf-8")
    assert aplicacion.abrir_carpeta(str(proy1))
    aplicacion.abrir_archivo("a.py")
    aplicacion._editores["a.py"].texto.insert("end", "cambio\n")

    for prohibida in (os.sep, str(tmp / "home"), str(datos)):
        assert aplicacion.abrir_carpeta(prohibida) is False
        assert aplicacion.raiz_proyecto == str(proy1)
        assert aplicacion.pestanas.tiene("a.py")

    doble.respuestas["confirmar_cerrar_sin_guardar"] = "cancelar"
    assert aplicacion.abrir_carpeta(str(proy2)) is False
    assert aplicacion.raiz_proyecto == str(proy1)

    doble.respuestas["confirmar_cerrar_sin_guardar"] = "guardar"
    assert aplicacion.abrir_carpeta(str(proy2)) is True
    assert aplicacion.raiz_proyecto == str(proy2)
    assert (proy1 / "a.py").read_text(encoding="utf-8") == "uno\ncambio\n"
    assert aplicacion.pestanas.lista() == []


def test_cerrar_ventana_guarda_pendientes_y_no_cierra_si_falla(app, monkeypatch):
    aplicacion, doble, tmp = app
    proy = _proyecto(tmp)
    ruta = proy / "a.py"
    ruta.write_text("uno\n", encoding="utf-8")
    aplicacion.abrir_carpeta(str(proy))
    aplicacion.abrir_archivo("a.py")
    aplicacion._editores["a.py"].texto.insert("end", "dos\n")

    real = proyecto.os.replace
    activo = {"si": True}

    def falla(o, d):
        if activo["si"]:
            raise PermissionError("antivirus")
        return real(o, d)

    monkeypatch.setattr(proyecto.os, "replace", falla)
    monkeypatch.setattr(proyecto.time, "sleep", lambda s: None)
    doble.respuestas["fallo_guardado"] = "cancelar"
    aplicacion.al_cerrar_ventana()
    assert aplicacion._cerrando is False
    assert aplicacion.pestanas.tiene("a.py")
    assert ruta.read_text(encoding="utf-8") == "uno\n"

    activo["si"] = False
    doble.respuestas["confirmar_cerrar_sin_guardar"] = "guardar"
    doble.respuestas["fallo_guardado"] = "reintentar"
    aplicacion.al_cerrar_ventana()
    assert aplicacion._cerrando is True
    assert ruta.read_text(encoding="utf-8") == "uno\ndos\n"


def test_numeros_de_linea_y_autoguardado(app):
    aplicacion, _doble, tmp = app
    proy = _proyecto(tmp)
    ruta = proy / "a.py"
    ruta.write_text("uno\ndos\ntres\n", encoding="utf-8")
    aplicacion.abrir_carpeta(str(proy))
    aplicacion.abrir_archivo("a.py")
    ed = aplicacion._editores["a.py"]
    aplicacion.root.update()
    ed.numeros.redibujar()
    assert len(ed.numeros.find_all()) >= 3

    ed.texto.insert("end", "cuatro\n")
    assert "a.py" in aplicacion._after_guardado
    aplicacion._guardar_programado("a.py")
    assert ruta.read_text(encoding="utf-8") == "uno\ndos\ntres\ncuatro\n"
    assert ed.sucio is False
    assert "a.py" not in aplicacion._after_guardado


def test_ejecutar_falla_arranque_con_y_sin_pantalla(app, monkeypatch, caplog):
    aplicacion, _doble, _tmp = app
    mensajes = []
    monkeypatch.setattr(ui_app.dialogos, "mostrar_error",
                        lambda root, titulo, mensaje: mensajes.append((titulo, mensaje)))
    monkeypatch.setattr(ui_app.App, "_construir_ui",
                        lambda self: (_setattr(self, "root", tk.Tk()), _raise())[1])
    assert aplicacion.ejecutar() == 1
    assert mensajes and mensajes[0][0] == "Error al iniciar"
    aplicacion.root.destroy()

    def sin_pantalla():
        raise tk.TclError("sin pantalla")

    mensajes.clear()
    aplicacion.root = None
    monkeypatch.setattr(ui_app.tk, "Tk", sin_pantalla)
    monkeypatch.setattr(ui_app.dialogos, "mostrar_error",
                        lambda root, titulo, mensaje: mensajes.append((titulo, mensaje)))
    with caplog.at_level(logging.ERROR):
        assert aplicacion.ejecutar() == 1
    assert mensajes == []
    assert "No se pudo iniciar Atrium" in caplog.text or "No se pudo iniciar la interfaz" in caplog.text


def _setattr(obj, nombre, valor):
    setattr(obj, nombre, valor)


def _raise():
    raise OSError("fallo de arranque")


def test_conflicto_por_tamano_y_disk_reclasifica(app):
    aplicacion, doble, tmp = app
    proy = _proyecto(tmp)
    ruta = proy / "a.py"
    ruta.write_text("uno\n", encoding="utf-8")
    st = os.stat(str(ruta))
    aplicacion.abrir_carpeta(str(proy))
    aplicacion.abrir_archivo("a.py")
    ed = aplicacion._editores["a.py"]
    ed.texto.insert("end", "dos\n")

    # Cambio externo manteniendo el mismo mtime_ns pero otro tamaño.
    ruta.write_text("cambio externo mas largo\n", encoding="utf-8")
    os.utime(str(ruta), ns=(st.st_atime_ns, st.st_mtime_ns))
    doble.respuestas["conflicto_externo"] = "disco"
    assert aplicacion.guardar_actual() is False
    assert ed.texto_actual() == "cambio externo mas largo\n"
    assert ed.sucio is False

    # Si el archivo del disco pasó a no editable, la recarga lo reclasifica.
    ed.texto.insert("end", "local\n")
    ruta.write_bytes(b"no utf8 \xff\xfe")
    os.utime(str(ruta), ns=(st.st_atime_ns, st.st_mtime_ns))
    aplicacion.guardar_actual()
    assert ed.puede_guardar() is False
    assert ed.sucio is False
    etiquetas = [str(w.cget("text")) for w in _hijos(ed.marco) if isinstance(w, tk.Label)]
    assert any("UTF-8" in t for t in etiquetas)


def test_bom_y_crlf_consistenes_al_guardar_desde_la_app_y_cargando(app, monkeypatch):
    aplicacion, _doble, tmp = app
    proy = _proyecto(tmp)
    ruta = proy / "a.py"
    ruta.write_bytes(b"\xef\xbb\xbf" + "uno\r\ndos\r\n".encode("utf-8"))
    estados = []
    real_listar = proyecto.listar_arbol

    def listar_con_estado(raiz):
        estados.append(str(aplicacion.explorador.estado.cget("text")))
        return real_listar(raiz)

    monkeypatch.setattr(proyecto, "listar_arbol", listar_con_estado)
    assert aplicacion.abrir_carpeta(str(proy))
    assert estados == ["Cargando..."]
    aplicacion.abrir_archivo("a.py")
    ed = aplicacion._editores["a.py"]
    assert "\ufeff" not in ed.texto_actual() and "\r" not in ed.texto_actual()
    ed.texto.insert("end", "tres\n")
    assert aplicacion.guardar_actual() is True
    assert ruta.read_bytes() == b"\xef\xbb\xbf" + "uno\r\ndos\r\ntres\r\n".encode("utf-8")


def test_conflicto_borrado_reaparece_y_borrado_entre_conflicto_y_mio(app):
    aplicacion, doble, tmp = app
    proy = _proyecto(tmp)
    ruta = proy / "a.py"
    ruta.write_text("uno\n", encoding="utf-8")
    aplicacion.abrir_carpeta(str(proy))
    aplicacion.abrir_archivo("a.py")
    ed = aplicacion._editores["a.py"]
    ed.texto.insert("end", "dos\n")
    ruta.unlink()

    reaparece = {"hecho": False}

    def crear_fuera(_nombre, _borrado):
        if not reaparece["hecho"]:
            reaparece["hecho"] = True
            _cambiar_fuera(ruta, "reaparecio\n")

    doble.al_conflicto = crear_fuera
    doble.respuestas["conflicto_externo"] = ["mio", "disco"]
    assert aplicacion.guardar_actual() is False
    assert ed.texto_actual() == "reaparecio\n"
    assert sum(1 for ll in doble.llamadas if ll[0] == "conflicto_externo") == 2

    # Cambio externo y posterior borrado justo antes de elegir 'mio'.
    ed.texto.insert("end", "local\n")
    doble.al_conflicto = lambda _n, _b: ruta.unlink()
    doble.respuestas["conflicto_externo"] = "mio"
    assert aplicacion.guardar_actual() is True
    assert ruta.read_text(encoding="utf-8") == "reaparecio\nlocal\n"
