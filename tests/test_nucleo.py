import gc
import random
import weakref

import pytest

from atrium.nucleo import autoria, identidad, posiciones, rutas, tramas
from atrium.nucleo.deshacer import PilaDeshacer
from atrium.nucleo.documento import Documento, UpdateInvalido

ALFA = "ab ñ€\n"


def azar(r, texto):
    pos = r.randint(0, len(texto))
    borrar = r.randint(0, min(4, len(texto) - pos))
    ins = "".join(r.choice(ALFA) for _ in range(r.randint(0, 4)))
    return pos, borrar, ins


def test_convergencia_aleatoria_con_acentos():
    for semilla in range(200):
        r = random.Random(semilla)
        host = Documento("año\nniño\n")
        a, b = Documento(), Documento()
        vistas = []
        for d in (a, b):
            d.aplicar_remoto(host.update_desde())
            vistas.append(d.texto)
        ups = []
        for d in (a, b):
            ups.append(d.editar(*azar(r, d.texto)))
        for u, otro in ((ups[0], b), (ups[1], a), (ups[0], host), (ups[1], host)):
            antes = otro.texto
            ops = otro.aplicar_remoto(u)
            assert posiciones.aplicar_ops(antes, ops) == otro.texto
        assert host.texto == a.texto == b.texto


def test_documento_sin_ciclo_de_observacion_se_libera():
    def crear():
        d = Documento("hola")
        return weakref.ref(d)

    ref = crear()
    gc.collect()
    gc.collect()
    assert ref() is None


def test_update_basura():
    with pytest.raises(UpdateInvalido):
        Documento("x").aplicar_remoto(b"\xff\xff\xff\xff\xff")


def test_autoria_siempre_cuadra_con_las_lineas():
    r = random.Random(1)
    texto, marcas = "a\nb\nc", autoria.marcas_iniciales("a\nb\nc", "h")
    for _ in range(3000):
        pos, borrar, ins = azar(r, texto)
        ops = ([("del", pos, borrar)] if borrar else []) + ([("ins", pos, ins)] if ins else [])
        texto, marcas = autoria.actualizar(texto, marcas, ops, "x")
        assert len(marcas) == texto.count("\n") + 1


def test_autoria_linea_nueva_no_reasigna_la_siguiente():
    _, m = autoria.actualizar("a\nb", ["h", "h"], [("ins", 2, "z\n")], "x")
    assert m == ["h", "x", "h"]


def test_deshacer_respeta_al_otro():
    p = PilaDeshacer()
    p.registrar_local(0, "", "hola")
    p.ajustar_remoto([("ins", 0, "XX")])
    assert p.sacar() == (2, 4, "")


def test_tramas_por_trozos():
    datos = tramas.codificar({"t": "a"}, b"123") + tramas.codificar({"t": "ñ"})
    d, salida = tramas.Decodificador(), []
    for i in range(len(datos)):
        salida += d.alimentar(datos[i:i + 1])
    assert [c["t"] for c, _ in salida] == ["a", "ñ"] and salida[0][1] == b"123"


@pytest.mark.parametrize("mala", ["../a", "/etc/x", "a/../../b", "C:/x", "a\\b", "CON.txt", ".env", "a//b", "a. "])
def test_rutas_maliciosas(tmp_path, mala):
    with pytest.raises(rutas.RutaProhibida):
        rutas.resolver(str(tmp_path), mala)


def test_autenticacion(tmp_path):
    k = identidad.cargar_o_crear_clave(str(tmp_path))
    pub = identidad.publica_bytes(k)
    f = identidad.firmar(k, b"h" * 32, b"c" * 32, b"s" * 32)
    assert identidad.verificar(pub, f, b"h" * 32, b"c" * 32, b"s" * 32)
    assert not identidad.verificar(pub, f, b"X" * 32, b"c" * 32, b"s" * 32)
    assert identidad.publica_bytes(identidad.cargar_o_crear_clave(str(tmp_path))) == pub
    assert len(identidad.id_de(b"equipo")) == 19
