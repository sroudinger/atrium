"""Punto de entrada de Atrium: argumentos, logging e instalación de hooks."""
import argparse
import logging
from logging.handlers import RotatingFileHandler
import os
import sys
import threading
from typing import List, Optional

from atrium.nucleo import config

PUERTO_DEFECTO = 47821
_HOOK_HILO_ANTERIOR = threading.excepthook


class _Parser(argparse.ArgumentParser):
    """ArgumentParser que no intenta imprimir si no hay stderr."""

    def error(self, message: str) -> None:
        if sys.stderr is None:
            raise SystemExit(2)
        super().error(message)


def _puerto(valor: str) -> int:
    try:
        numero = int(valor)
    except ValueError:
        raise argparse.ArgumentTypeError("el puerto debe ser un entero")
    if not 1024 <= numero <= 65535:
        raise argparse.ArgumentTypeError("el puerto debe estar entre 1024 y 65535")
    return numero


def _configurar_logging(datos: str) -> None:
    carpeta = os.path.join(datos, "logs")
    os.makedirs(carpeta, exist_ok=True)
    formato = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    raiz = logging.getLogger()
    for manejador in list(raiz.handlers):
        if getattr(manejador, "_atrium", False):
            raiz.removeHandler(manejador)
            manejador.close()
    archivo = RotatingFileHandler(os.path.join(carpeta, "atrium.log"),
                                  maxBytes=1024 * 1024, backupCount=3, encoding="utf-8")
    archivo.setFormatter(formato)
    archivo._atrium = True
    raiz.addHandler(archivo)
    if sys.stderr is not None:
        consola = logging.StreamHandler(sys.stderr)
        consola.setFormatter(formato)
        consola._atrium = True
        raiz.addHandler(consola)
    raiz.setLevel(logging.INFO)


def _excepthook(tipo, valor, tb) -> None:
    logging.critical("Excepción no controlada", exc_info=(tipo, valor, tb))
    sys.__excepthook__(tipo, valor, tb)


def _excepthook_hilo(args) -> None:
    logging.critical("Excepción no controlada en un hilo",
                     exc_info=(args.exc_type, args.exc_value, args.exc_traceback))
    if _HOOK_HILO_ANTERIOR is not None:
        _HOOK_HILO_ANTERIOR(args)


def _instalar_hooks() -> None:
    if sys.excepthook is not _excepthook:
        sys.excepthook = _excepthook
    if threading.excepthook is not _excepthook_hilo:
        threading.excepthook = _excepthook_hilo


def main(argv: Optional[List[str]] = None) -> int:
    """Arranca Atrium y devuelve el código de salida."""
    parser = _Parser(prog="atrium")
    parser.add_argument("--datos", default=None)
    parser.add_argument("--puerto", type=_puerto, default=PUERTO_DEFECTO)
    parser.add_argument("--id-prueba", default=None)
    args = parser.parse_args(argv)
    if getattr(sys, "frozen", False) and args.id_prueba is not None:
        parser.error("--id-prueba no está permitido en la versión empaquetada")
    datos = config.carpeta_datos(args.datos)
    _configurar_logging(datos)
    _instalar_hooks()
    logging.info("Atrium iniciado")
    logging.info("Carpeta de datos: %s", datos)
    logging.info("Puerto TCP: %d", args.puerto)
    from atrium.ui import app as ui_app
    return ui_app.ejecutar(datos, args.puerto)


if __name__ == "__main__":
    sys.exit(main())
