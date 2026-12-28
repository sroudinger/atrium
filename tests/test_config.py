import json
import logging
import os
import stat
import sys

import pytest

from atrium.nucleo import config


def test_carpeta_datos_con_argumento_relativo(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    ruta = config.carpeta_datos("mis_datos")
    assert ruta == os.path.join(os.getcwd(), "mis_datos")
    assert os.path.isdir(ruta)
    if sys.platform != "win32":
        assert stat.S_IMODE(os.stat(ruta).st_mode) == 0o700


def test_carpeta_datos_windows_con_appdata(tmp_path, monkeypatch):
    appdata = tmp_path / "AppData"
    monkeypatch.setattr(config.sys, "platform", "win32")
    monkeypatch.setenv("APPDATA", str(appdata))
    ruta = config.carpeta_datos(None)
    assert ruta == os.path.join(str(appdata), "Atrium")
    assert os.path.isdir(ruta)


def test_carpeta_datos_windows_sin_appdata(tmp_path, monkeypatch):
    monkeypatch.setattr(config.sys, "platform", "win32")
    monkeypatch.delenv("APPDATA", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    ruta = config.carpeta_datos(None)
    assert ruta == os.path.join(str(tmp_path), "Atrium")
    assert os.path.isdir(ruta)


def test_carpeta_datos_linux(tmp_path, monkeypatch):
    monkeypatch.setattr(config.sys, "platform", "linux")
    monkeypatch.setenv("HOME", str(tmp_path))
    ruta = config.carpeta_datos(None)
    assert ruta == os.path.join(str(tmp_path), ".atrium")
    assert os.path.isdir(ruta)


def test_guardar_json_crea_carpeta_y_conserva_utf8(tmp_path):
    ruta = tmp_path / "sub" / "config.json"
    config.guardar_json(str(ruta), {"nombre": "Atrium ñ€"})
    esperado = json.dumps({"nombre": "Atrium ñ€"}, ensure_ascii=False, indent=2)
    assert ruta.read_text(encoding="utf-8") == esperado
    assert "ñ€" in ruta.read_text(encoding="utf-8")
    config.guardar_json(str(ruta), {"nombre": "Otro"})
    assert json.loads(ruta.read_text(encoding="utf-8")) == {"nombre": "Otro"}
    assert list(tmp_path.glob("sub/config.json.tmp-*")) == []


def test_guardar_json_fallo_de_replace_conserva_original(tmp_path, monkeypatch, caplog):
    ruta = tmp_path / "config.json"
    original = json.dumps({"version": 1}, ensure_ascii=False, indent=2)
    ruta.write_text(original, encoding="utf-8")
    intentos = []

    def falla(origen, destino):
        intentos.append((origen, destino))
        raise PermissionError("archivo en uso")

    monkeypatch.setattr(config.os, "replace", falla)
    monkeypatch.setattr(config.time, "sleep", lambda segundos: None)
    with caplog.at_level(logging.WARNING):
        with pytest.raises(PermissionError):
            config.guardar_json(str(ruta), {"version": 2})

    assert len(intentos) == 6  # primer intento + 5 reintentos
    assert ruta.read_text(encoding="utf-8") == original
    temporales = list(tmp_path.glob("config.json.tmp-*"))
    assert len(temporales) == 1
    assert json.loads(temporales[0].read_text(encoding="utf-8")) == {"version": 2}
    assert "No se pudo reemplazar" in caplog.text


def test_cargar_json_ausente_devuelve_copia_profunda(tmp_path):
    defecto = {"permisos": {"id": ["ver"]}}
    obtenido = config.cargar_json(str(tmp_path / "config.json"), defecto)
    assert obtenido == defecto
    obtenido["permisos"]["id"].append("editar")
    assert defecto == {"permisos": {"id": ["ver"]}}
    assert not (tmp_path / "config.json.roto").exists()


def test_cargar_json_valido(tmp_path):
    ruta = tmp_path / "config.json"
    ruta.write_text(json.dumps({"nombre": "Atrium ñ"}, ensure_ascii=False), encoding="utf-8")
    assert config.cargar_json(str(ruta), {}) == {"nombre": "Atrium ñ"}


@pytest.mark.parametrize("contenido", [b"{corrupto", b"\xff\xfe", b"[1, 2, 3]", b'"texto"', b"null"])
def test_cargar_json_corrupto_renombra_y_devuelve_defecto(tmp_path, caplog, contenido):
    ruta = tmp_path / "config.json"
    ruta.write_bytes(contenido)
    defecto = {"por_defecto": True}
    with caplog.at_level(logging.WARNING):
        obtenido = config.cargar_json(str(ruta), defecto)
    assert obtenido == defecto
    assert not ruta.exists()
    assert (tmp_path / "config.json.roto").read_bytes() == contenido
    assert "corrupta" in caplog.text


def test_cargar_json_otro_error_de_disco_se_propaga(tmp_path):
    ruta = tmp_path / "config.json"
    ruta.mkdir()  # abrir un directorio como archivo produce IsADirectoryError
    with pytest.raises(OSError):
        config.cargar_json(str(ruta), {})
    assert not (tmp_path / "config.json.roto").exists()


def test_guardar_json_no_serializable_no_deja_temporales(tmp_path):
    ruta = tmp_path / "config.json"
    original = json.dumps({"version": 1}, ensure_ascii=False, indent=2)
    ruta.write_text(original, encoding="utf-8")
    with pytest.raises(TypeError):
        config.guardar_json(str(ruta), {"valor": {1, 2, 3}})
    assert ruta.read_text(encoding="utf-8") == original
    assert list(tmp_path.glob("config.json.tmp-*")) == []


def test_guardar_json_fallo_fsync_no_deja_temporales(tmp_path, monkeypatch):
    ruta = tmp_path / "config.json"
    original = json.dumps({"version": 1}, ensure_ascii=False, indent=2)
    ruta.write_text(original, encoding="utf-8")

    def falla(descriptor):
        raise OSError("fsync falló")

    monkeypatch.setattr(config.os, "fsync", falla)
    with pytest.raises(OSError):
        config.guardar_json(str(ruta), {"version": 2})
    assert ruta.read_text(encoding="utf-8") == original
    assert list(tmp_path.glob("config.json.tmp-*")) == []


def test_cargar_json_permissionerror_se_propaga(tmp_path, monkeypatch):
    ruta = tmp_path / "config.json"
    ruta.write_text('{"ok": true}', encoding="utf-8")
    real_open = open

    def abrir(name, mode="r", *args, **kwargs):
        if os.path.abspath(str(name)) == os.path.abspath(str(ruta)) and "r" in mode:
            raise PermissionError("sin permiso")
        return real_open(name, mode, *args, **kwargs)

    monkeypatch.setattr("builtins.open", abrir)
    with pytest.raises(PermissionError):
        config.cargar_json(str(ruta), {"defecto": True})
    assert not (tmp_path / "config.json.roto").exists()
