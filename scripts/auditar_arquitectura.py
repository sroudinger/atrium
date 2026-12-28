"""Auditoría estática. Sale con código 1 si hay alguna falta.
Uso: python scripts/auditar_arquitectura.py [carpeta]"""
import ast
import os
import sys

PROHIBIDOS = {"PyQt5", "PyQt6", "PySide2", "PySide6", "numpy", "psycopg", "psycopg2",
              "pymysql", "mysql", "pickle"}
SOLO_UI = {"tkinter", "customtkinter"}


def revisar(ruta: str, rel: str) -> list:
    with open(ruta, encoding="utf-8-sig") as f:
        fuente = f.read()
    try:
        arbol = ast.parse(fuente, rel, feature_version=(3, 8))
    except SyntaxError as e:
        return ["%s:%s sintaxis no válida en 3.8: %s" % (rel, e.lineno, e.msg)]
    faltas = []
    en_nucleo = rel.startswith("atrium/nucleo/")
    for n in ast.walk(arbol):
        mods = []
        if isinstance(n, ast.Import):
            mods = [a.name for a in n.names]
        elif isinstance(n, ast.ImportFrom) and n.module and not n.level:
            mods = [n.module]
        for m in mods:
            base = m.split(".")[0]
            if base in PROHIBIDOS:
                faltas.append("%s:%d import prohibido: %s" % (rel, n.lineno, m))
            if en_nucleo and base in SOLO_UI:
                faltas.append("%s:%d nucleo no puede importar %s" % (rel, n.lineno, m))
        if isinstance(n, ast.ExceptHandler):
            if n.type is None:
                faltas.append("%s:%d except vacío" % (rel, n.lineno))
            elif all(isinstance(s, ast.Pass) for s in n.body) and getattr(n.type, "id", "") in (
                    "Exception", "BaseException"):
                faltas.append("%s:%d error silenciado" % (rel, n.lineno))
        if isinstance(n, ast.Call):
            f = n.func
            nombre = f.id if isinstance(f, ast.Name) else getattr(f, "attr", "")
            if isinstance(f, ast.Name) and nombre in ("eval", "exec"):
                faltas.append("%s:%d uso de %s" % (rel, n.lineno, nombre))
            if nombre == "system" and getattr(getattr(f, "value", None), "id", "") == "os":
                faltas.append("%s:%d uso de os.system" % (rel, n.lineno))
            for k in n.keywords:
                if k.arg == "shell" and getattr(k.value, "value", None) is True:
                    faltas.append("%s:%d shell=True" % (rel, n.lineno))
    return faltas


def auditar(raiz: str) -> list:
    faltas = []
    for carpeta, dirs, archivos in os.walk(os.path.join(raiz, "atrium")):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for a in archivos:
            if a.endswith(".py"):
                ruta = os.path.join(carpeta, a)
                faltas += revisar(ruta, os.path.relpath(ruta, raiz).replace(os.sep, "/"))
    return sorted(faltas)


if __name__ == "__main__":
    resultado = auditar(sys.argv[1] if len(sys.argv) > 1 else ".")
    print("\n".join(resultado) or "Auditoría sin faltas")
    sys.exit(1 if resultado else 0)
