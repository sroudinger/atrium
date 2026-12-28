import logging
import os
import stat

import pytest
from PIL import Image

from atrium.nucleo import proyecto, rutas


def _png(ruta, ancho=4, alto=4, color="red"):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (ancho, alto), color).save(str(ruta), format="PNG")


def test_validar_carpeta_rechaza_raiz_home_y_datos(tmp_path, monkeypatch):
    home = tmp_path / "home"
    datos = tmp_path / "datos"
    home.mkdir()
    datos.mkdir()
    proyecto_dir = tmp_path / "proyecto"
    proyecto_dir.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))

    raiz_disco = os.sep
    assert proyecto.validar_carpeta_proyecto(str(proyecto_dir), str(datos)) == str(proyecto_dir)
    for prohibida in (raiz_disco, str(home), str(home.parent), str(datos),
                      str(datos / "hijo"), str(datos.parent)):
        with pytest.raises(proyecto.ErrorProyecto):
            proyecto.validar_carpeta_proyecto(prohibida, str(datos))
    # No existe o es archivo
    with pytest.raises(proyecto.ErrorProyecto):
        proyecto.validar_carpeta_proyecto(str(tmp_path / "no_existe"), str(datos))
    archivo = tmp_path / "archivo.txt"
    archivo.write_text("x", encoding="utf-8")
    with pytest.raises(proyecto.ErrorProyecto):
        proyecto.validar_carpeta_proyecto(str(archivo), str(datos))


@pytest.mark.parametrize("nombre,contenido,esperado", [
    ("img.png", "PNG", "imagen"),
    ("foto.JPG", "PNG", "imagen"),
    ("gif.gif", "PNG", "imagen"),
    ("b.bmp", "PNG", "imagen"),
    ("w.webp", "PNG", "imagen"),
    ("grande.txt", b"a" * (proyecto.MAX_TEXTO + 1), "binario"),
    ("nulo.txt", b"hola\x00mundo", "binario"),
    ("mal.txt", b"\xff\xfe", "solo_lectura"),
    ("cr.txt", b"uno\rdos", "solo_lectura"),
    ("emoji.txt", "hola \U0001F600".encode("utf-8"), "solo_lectura"),
    ("normal.py", b"def f():\n    return 'ni\xc3\xb1o'\n", "texto"),
])
def test_clasificar_archivo(tmp_path, nombre, contenido, esperado):
    ruta = tmp_path / nombre
    if contenido == "PNG":
        _png(ruta)
    else:
        ruta.write_bytes(contenido)
    assert proyecto.clasificar_archivo(str(ruta)) == esperado


def test_imagen_demasiado_grande_o_dimensiones_es_binario(tmp_path):
    pesada = tmp_path / "pesada.png"
    pesada.write_bytes(b"x" * (proyecto.MAX_IMAGEN + 1))
    assert proyecto.clasificar_archivo(str(pesada)) == "binario"
    grande = tmp_path / "grande.png"
    _png(grande, ancho=proyecto.MAX_DIM_IMAGEN + 1, alto=1)
    assert proyecto.clasificar_archivo(str(grande)) == "binario"


def test_leer_archivo_conserva_metadatos_y_texto_normalizado(tmp_path):
    ruta = tmp_path / "a.txt"
    ruta.write_bytes(b"\xef\xbb\xbf" + "uno\r\ndos\r\ntres\n".encode("utf-8"))
    os.chmod(str(ruta), 0o640)
    info = proyecto.leer_archivo(str(tmp_path), "a.txt")
    assert info["modo"] == "texto"
    assert info["editable"] is True
    assert info["bom"] == "\ufeff"
    assert info["eol"] == "\r\n"
    assert info["texto"] == "uno\ndos\ntres\n"
    assert "\r" not in info["texto"] and "\ufeff" not in info["texto"]
    assert info["permisos"] == 0o640
    assert info["mtime_ns"] == os.stat(str(ruta)).st_mtime_ns


@pytest.mark.parametrize("contenido,esperado", [
    ("a\r\nb\r\nc\r\nd\n", "\r\n"),
    ("a\nb\nc\r\nd\n", "\n"),
    ("a\r\nb\nc\r\nd\n", "\n"),  # empate
    ("sin saltos", "\n"),
])
def test_detectar_eol_mayoria_y_empate(tmp_path, contenido, esperado):
    ruta = tmp_path / "eol.txt"
    ruta.write_bytes(contenido.encode("utf-8"))
    info = proyecto.leer_archivo(str(tmp_path), "eol.txt")
    assert info["eol"] == esperado


def test_leer_archivo_rechaza_salida_del_proyecto(tmp_path):
    with pytest.raises(rutas.RutaProhibida):
        proyecto.leer_archivo(str(tmp_path), "../fuera.txt")
    with pytest.raises(rutas.RutaProhibida):
        proyecto.leer_archivo(str(tmp_path), "/etc/passwd")


def test_leer_archivo_solo_lectura_emoji_y_utf8_invalido(tmp_path):
    emoji = tmp_path / "emoji.txt"
    emoji.write_text("a \U0001F600 b", encoding="utf-8")
    info = proyecto.leer_archivo(str(tmp_path), "emoji.txt")
    assert info["modo"] == "solo_lectura" and info["editable"] is False
    assert "\U0001F600" not in info["texto"] and "\ufffd" in info["texto"]
    mal = tmp_path / "mal.txt"
    mal.write_bytes(b"a\xffb\n")
    info2 = proyecto.leer_archivo(str(tmp_path), "mal.txt")
    assert info2["modo"] == "solo_lectura" and info2["editable"] is False
    assert "\ufffd" in info2["texto"]


def test_guardar_archivo_conserva_bom_eol_y_permisos(tmp_path):
    ruta = tmp_path / "a.txt"
    ruta.write_bytes(b"\xef\xbb\xbf" + "uno\r\n".encode("utf-8"))
    os.chmod(str(ruta), 0o640)
    info = proyecto.leer_archivo(str(tmp_path), "a.txt")
    res = proyecto.guardar_archivo(str(tmp_path), "a.txt", "uno\ndos\n",
                                   info["bom"], info["eol"], info["mtime_ns"],
                                   info["tamano"], permisos=info["permisos"])
    assert ruta.read_bytes() == b"\xef\xbb\xbf" + "uno\r\ndos\r\n".encode("utf-8")
    assert stat.S_IMODE(os.stat(str(ruta)).st_mode) == 0o640
    assert res["mtime_ns"] == os.stat(str(ruta)).st_mtime_ns
    assert list(tmp_path.glob("*.tmp-*")) == []


def test_guardar_archivo_detecta_cambio_externo_y_no_pisa(tmp_path):
    ruta = tmp_path / "a.txt"
    ruta.write_text("original\n", encoding="utf-8")
    info = proyecto.leer_archivo(str(tmp_path), "a.txt")
    ruta.write_text("cambio externo\n", encoding="utf-8")
    with pytest.raises(proyecto.ConflictoExterno) as err:
        proyecto.guardar_archivo(str(tmp_path), "a.txt", "mio\n", info["bom"], info["eol"],
                                 info["mtime_ns"], info["tamano"])
    assert err.value.borrado is False
    assert err.value.mtime_ns_actual == os.stat(str(ruta)).st_mtime_ns
    assert ruta.read_text(encoding="utf-8") == "cambio externo\n"


def test_guardar_archivo_detecta_borrado_y_puede_recrear(tmp_path):
    ruta = tmp_path / "a.txt"
    ruta.write_text("original\n", encoding="utf-8")
    info = proyecto.leer_archivo(str(tmp_path), "a.txt")
    ruta.unlink()
    with pytest.raises(proyecto.ConflictoExterno) as err:
        proyecto.guardar_archivo(str(tmp_path), "a.txt", "mio\n", "", "\n",
                                 info["mtime_ns"], info["tamano"])
    assert err.value.borrado is True
    proyecto.guardar_archivo(str(tmp_path), "a.txt", "mio\n", "", "\n",
                             info["mtime_ns"], info["tamano"], forzar=True)
    assert ruta.read_text(encoding="utf-8") == "mio\n"


def test_guardar_archivo_rechaza_no_editables(tmp_path):
    ruta = tmp_path / "solo.txt"
    ruta.write_bytes(b"\xff\xfe")
    with pytest.raises(proyecto.ErrorProyecto):
        proyecto.guardar_archivo(str(tmp_path), "solo.txt", "x", "", "\n",
                                 os.stat(str(ruta)).st_mtime_ns, os.stat(str(ruta)).st_size)


def test_guardar_atomico_bytes_fallo_antes_de_replace_borra_temporal(tmp_path, monkeypatch, caplog):
    ruta = tmp_path / "a.bin"
    ruta.write_bytes(b"original")
    real_fsync = os.fsync

    def falla(fd):
        raise OSError("disco lleno")

    monkeypatch.setattr(proyecto.os, "fsync", falla)
    with pytest.raises(OSError, match="disco lleno"):
        proyecto.guardar_atomico_bytes(str(ruta), b"nuevo", permisos=0o600)
    assert ruta.read_bytes() == b"original"
    assert list(tmp_path.glob("a.bin.tmp-*")) == []
    monkeypatch.setattr(proyecto.os, "fsync", real_fsync)

    # Si borrar el temporal también falla, se registra warning y se relanza la original.
    def falla_remove(path):
        raise PermissionError("no se puede borrar")

    monkeypatch.setattr(proyecto.os, "fsync", falla)
    monkeypatch.setattr(proyecto.os, "remove", falla_remove)
    with caplog.at_level(logging.WARNING):
        with pytest.raises(OSError, match="disco lleno"):
            proyecto.guardar_atomico_bytes(str(ruta), b"nuevo")
    assert "No se pudo borrar el temporal" in caplog.text


def test_guardar_atomico_bytes_fallo_replace_conserva_temporal(tmp_path, monkeypatch):
    ruta = tmp_path / "a.bin"
    ruta.write_bytes(b"original")
    intentos = []

    def falla(o, d):
        intentos.append((o, d))
        raise PermissionError("en uso")

    monkeypatch.setattr(proyecto.os, "replace", falla)
    monkeypatch.setattr(proyecto.time, "sleep", lambda s: None)
    with pytest.raises(PermissionError):
        proyecto.guardar_atomico_bytes(str(ruta), b"nuevo", permisos=0o640)
    assert len(intentos) == 6
    assert ruta.read_bytes() == b"original"
    temporales = list(tmp_path.glob("a.bin.tmp-*"))
    assert len(temporales) == 1
    assert temporales[0].read_bytes() == b"nuevo"
    if os.name != "nt":
        assert stat.S_IMODE(os.stat(str(temporales[0])).st_mode) == 0o640


def test_listar_arbol_orden_exclusiones_y_limite(tmp_path):
    (tmp_path / "Carpeta").mkdir()
    (tmp_path / "Carpeta" / "hijo.txt").write_text("x", encoding="utf-8")
    (tmp_path / "A.txt").write_text("x", encoding="utf-8")
    (tmp_path / "a.py").write_text("x", encoding="utf-8")
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "config").write_text("x", encoding="utf-8")
    (tmp_path / "x.db").write_text("x", encoding="utf-8")
    (tmp_path / "x.sqlite3").write_text("x", encoding="utf-8")
    (tmp_path / "x-wal").write_text("x", encoding="utf-8")
    (tmp_path / "x.pyc").write_text("x", encoding="utf-8")
    (tmp_path / "x.tmp-12345").write_text("x", encoding="utf-8")
    (tmp_path / "con").write_text("x", encoding="utf-8")
    (tmp_path / "final ").write_text("x", encoding="utf-8")
    os.symlink(str(tmp_path / "A.txt"), str(tmp_path / "enlace.txt"))

    entradas = proyecto.listar_arbol(str(tmp_path))
    rutas_vistas = [e["ruta"] for e in entradas]
    assert rutas_vistas == ["Carpeta", "Carpeta/hijo.txt", "a.py", "A.txt"]
    assert all(e["carpeta"] == (e["ruta"] == "Carpeta") for e in entradas)
    for ruta_rel in rutas_vistas:
        assert rutas.resolver(str(tmp_path), ruta_rel)
    assert len(proyecto.listar_arbol(str(tmp_path), limite=2)) == 2


def test_listar_arbol_no_oculta_dotfiles_fuera_de_excluidos(tmp_path):
    (tmp_path / ".editorconfig").write_text("root=true\n", encoding="utf-8")
    (tmp_path / ".github").mkdir()
    (tmp_path / ".github" / "workflow.yml").write_text("name: ci\n", encoding="utf-8")
    (tmp_path / ".env").write_text("SECRET=1\n", encoding="utf-8")  # excluido por rutas.EXCLUIDOS
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "config").write_text("x", encoding="utf-8")

    rutas_vistas = [e["ruta"] for e in proyecto.listar_arbol(str(tmp_path))]
    assert ".editorconfig" in rutas_vistas
    assert ".github" in rutas_vistas
    assert ".github/workflow.yml" in rutas_vistas
    assert ".env" not in rutas_vistas
    assert ".git" not in rutas_vistas
    assert ".git/config" not in rutas_vistas
