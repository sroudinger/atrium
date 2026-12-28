import io
import logging
from logging.handlers import RotatingFileHandler
import os
import sys
import threading

import pytest

from atrium import __main__ as principal


@pytest.fixture(autouse=True)
def _ui_falsa(monkeypatch):
    """Ninguna prueba de main abre ventana ni entra en mainloop."""
    llamadas = []

    def falso(datos, puerto):
        llamadas.append((datos, puerto))
        return 0

    monkeypatch.setattr("atrium.ui.app.ejecutar", falso)
    return llamadas


@pytest.fixture(autouse=True)
def _aislar_logging_y_hooks():
    raiz = logging.getLogger()
    manejadores = list(raiz.handlers)
    nivel = raiz.level
    hook_sis = sys.excepthook
    hook_hilo = threading.excepthook
    yield
    for manejador in list(raiz.handlers):
        if manejador not in manejadores:
            raiz.removeHandler(manejador)
            manejador.close()
    raiz.handlers[:] = manejadores
    raiz.setLevel(nivel)
    sys.excepthook = hook_sis
    threading.excepthook = hook_hilo


def test_main_arranca_y_registra_datos_y_puerto(tmp_path, caplog):
    datos = tmp_path / "datos"
    caplog.set_level(logging.INFO)
    assert principal.main(["--datos", str(datos)]) == 0
    texto = (datos / "logs" / "atrium.log").read_text(encoding="utf-8")
    assert "Atrium iniciado" in texto
    assert str(datos) in texto
    assert "47821" in texto
    assert "Atrium iniciado" in caplog.text
    assert sys.excepthook is principal._excepthook
    assert threading.excepthook is principal._excepthook_hilo


def test_main_puerto_explicito(tmp_path):
    datos = tmp_path / "datos"
    assert principal.main(["--datos", str(datos), "--puerto", "47822"]) == 0
    assert "47822" in (datos / "logs" / "atrium.log").read_text(encoding="utf-8")


@pytest.mark.parametrize("puerto", ["1023", "65536", "0", "-1", "abc"])
def test_puerto_fuera_de_rango(tmp_path, puerto):
    datos = tmp_path / "datos"
    with pytest.raises(SystemExit) as salida:
        principal.main(["--datos", str(datos), "--puerto", puerto])
    assert salida.value.code == 2
    assert not datos.exists()


def test_id_prueba_no_se_registra(tmp_path, monkeypatch, caplog):
    monkeypatch.delattr(sys, "frozen", raising=False)
    datos = tmp_path / "datos"
    caplog.set_level(logging.INFO)
    assert principal.main(["--datos", str(datos), "--id-prueba", "SECRETO-PRUEBA"]) == 0
    assert "SECRETO-PRUEBA" not in caplog.text
    assert "SECRETO-PRUEBA" not in (datos / "logs" / "atrium.log").read_text(encoding="utf-8")


def test_id_prueba_empaquetado_termina_con_error(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    datos = tmp_path / "datos"
    with pytest.raises(SystemExit) as salida:
        principal.main(["--datos", str(datos), "--id-prueba", "SECRETO-PRUEBA"])
    assert salida.value.code == 2
    assert "SECRETO-PRUEBA" not in capsys.readouterr().err
    assert not datos.exists()


def test_hooks_registran_excepciones(tmp_path):
    datos = tmp_path / "datos"
    assert principal.main(["--datos", str(datos)]) == 0
    try:
        raise ValueError("fallo principal")
    except ValueError:
        sys.excepthook(*sys.exc_info())
    args = threading.ExceptHookArgs((RuntimeError, RuntimeError("fallo hilo"), None, None))
    threading.excepthook(args)
    texto = (datos / "logs" / "atrium.log").read_text(encoding="utf-8")
    assert "Excepción no controlada" in texto
    assert "ValueError: fallo principal" in texto
    assert "RuntimeError: fallo hilo" in texto


def test_main_sin_argumentos_no_toca_el_home_real(tmp_path, monkeypatch):
    home = tmp_path / "home"
    appdata = tmp_path / "AppData"
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setenv("APPDATA", str(appdata))
    assert principal.main([]) == 0
    if sys.platform == "win32":
        esperado = os.path.join(str(appdata), "Atrium")
    else:
        esperado = os.path.join(str(home), ".atrium")
    assert os.path.isfile(os.path.join(esperado, "logs", "atrium.log"))


def test_main_sin_stderr_no_anade_stream_handler(tmp_path, monkeypatch):
    datos = tmp_path / "datos"
    monkeypatch.setattr(sys, "stderr", None)
    assert principal.main(["--datos", str(datos)]) == 0
    propios = [h for h in logging.getLogger().handlers if getattr(h, "_atrium", False)]
    assert len(propios) == 1
    assert all(type(h) is RotatingFileHandler for h in propios)
    assert "Atrium iniciado" in (datos / "logs" / "atrium.log").read_text(encoding="utf-8")


def test_main_dos_veces_no_duplica_handlers_ni_encadena_hooks(tmp_path):
    class Externo(logging.Handler):
        def __init__(self):
            super().__init__()
            self.cerrado = False

        def emit(self, record):
            pass

        def close(self):
            self.cerrado = True
            super().close()

    anterior = principal._HOOK_HILO_ANTERIOR
    datos = tmp_path / "datos"
    assert principal.main(["--datos", str(datos)]) == 0
    viejos = [h for h in logging.getLogger().handlers if getattr(h, "_atrium", False)]
    externo = Externo()
    logging.getLogger().addHandler(externo)
    assert principal.main(["--datos", str(datos), "--puerto", "47830"]) == 0
    propios = [h for h in logging.getLogger().handlers if getattr(h, "_atrium", False)]
    assert len(propios) == len(viejos) == 2
    assert all(v not in propios for v in viejos)
    assert externo in logging.getLogger().handlers
    assert not externo.cerrado
    cerrados = [v for v in viejos
                if isinstance(v, logging.FileHandler) and getattr(v, "stream", None) is None]
    assert len(cerrados) == 1
    assert sys.excepthook is principal._excepthook
    assert threading.excepthook is principal._excepthook_hilo
    assert principal._HOOK_HILO_ANTERIOR is anterior
    assert "47830" in (datos / "logs" / "atrium.log").read_text(encoding="utf-8")


@pytest.mark.parametrize("argv,frozen", [
    (["--puerto", "1023"], False),
    (["--puerto", "abc"], False),
    (["--id-prueba", "SECRETO"], True),
])
def test_argumentos_invalidos_sin_stderr_terminan_con_2(tmp_path, monkeypatch, argv, frozen):
    datos = tmp_path / "datos"
    salida = io.StringIO()
    monkeypatch.setattr(sys, "stderr", None)
    monkeypatch.setattr(sys, "stdout", salida)
    monkeypatch.setattr(sys, "frozen", frozen, raising=False)
    with pytest.raises(SystemExit) as codigo:
        principal.main(["--datos", str(datos)] + argv)
    assert codigo.value.code == 2
    assert salida.getvalue() == ""
    assert not datos.exists()


def test_main_delega_en_app(tmp_path, monkeypatch, _ui_falsa):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("APPDATA", raising=False)
    datos = tmp_path / "datos"
    assert principal.main(["--datos", str(datos), "--puerto", "47900"]) == 0
    assert _ui_falsa == [(str(datos), 47900)]


def test_main_devuelve_codigo_de_app(tmp_path, monkeypatch):
    def falla(datos, puerto):
        return 1

    monkeypatch.setattr("atrium.ui.app.ejecutar", falla)
    assert principal.main(["--datos", str(tmp_path / "datos")]) == 1
