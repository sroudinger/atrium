from scripts import auditar_arquitectura as aud
from scripts import contraste


def test_codigo_sin_faltas():
    assert aud.auditar(".") == []


def test_la_auditoria_detecta_faltas(tmp_path):
    p = tmp_path / "x.py"
    p.write_text("import tkinter\nimport PyQt6\ntry:\n    eval('1')\nexcept:\n    pass\n", encoding="utf-8")
    assert len(aud.revisar(str(p), "atrium/nucleo/x.py")) == 4


def test_contraste():
    for texto, fondo in contraste.PARES:
        assert contraste.razon(texto, fondo) >= 4.5, (texto, fondo)
