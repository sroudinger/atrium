"""Única puerta para convertir una ruta recibida por la red en una ruta real."""
import os

EXCLUIDOS = {".git", ".atrium", "__pycache__", "node_modules", "build", "dist", ".pytest_cache", ".env"}
RESERVADOS = {"con", "prn", "aux", "nul"} | {"com%d" % i for i in range(1, 10)} | {"lpt%d" % i for i in range(1, 10)}
PROHIBIDOS = set('<>:"|?*\\')


class RutaProhibida(Exception):
    pass


def validar_relativa(rel: str) -> list:
    if not isinstance(rel, str) or not rel or len(rel) > 200 or rel.startswith("/"):
        raise RutaProhibida(repr(rel))
    partes = rel.split("/")
    for p in partes:
        if (p in ("", ".", "..") or p.lower() in EXCLUIDOS or p.endswith((" ", "."))
                or p.split(".")[0].lower() in RESERVADOS
                or any(c in PROHIBIDOS or ord(c) < 32 for c in p)):
            raise RutaProhibida(repr(rel))
    return partes


def resolver(raiz: str, rel: str) -> str:
    partes = validar_relativa(rel)
    base = os.path.realpath(raiz)
    final = os.path.realpath(os.path.join(base, *partes))
    if not os.path.normcase(final).startswith(os.path.normcase(base) + os.sep):
        raise RutaProhibida("sale del proyecto: %r" % rel)
    return final
