"""Carpeta de datos y lectura/escritura atómica de la configuración JSON."""
import copy
import json
import logging
import os
import secrets
import sys
import time
from typing import Optional


def carpeta_datos(arg: Optional[str]) -> str:
    """Devuelve (y crea si falta) la carpeta de datos del usuario."""
    if arg:
        ruta = os.path.abspath(arg)
    elif sys.platform == "win32":
        appdata = os.environ.get("APPDATA")
        base = appdata if appdata else os.path.expanduser("~")
        ruta = os.path.abspath(os.path.join(base, "Atrium"))
    else:
        ruta = os.path.abspath(os.path.join(os.path.expanduser("~"), ".atrium"))
    if not os.path.isdir(ruta):
        os.makedirs(ruta, mode=0o700, exist_ok=True)
    return ruta


def guardar_json(ruta: str, datos: dict) -> None:
    """Escribe datos en formato JSON mediante reemplazo atómico."""
    carpeta = os.path.dirname(os.path.abspath(ruta))
    os.makedirs(carpeta, exist_ok=True)
    temporal = ruta + ".tmp-" + secrets.token_hex(8)
    try:
        with open(temporal, "w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
    except (OSError, ValueError, TypeError):
        try:
            if os.path.exists(temporal):
                os.remove(temporal)
        except OSError:
            logging.warning("No se pudo borrar el temporal tras un fallo: %s", temporal)
        raise
    for intento in range(6):  # primer intento + 5 reintentos
        try:
            os.replace(temporal, ruta)
            return
        except PermissionError:
            if intento == 5:
                logging.warning("No se pudo reemplazar %s tras 5 reintentos; se conserva %s",
                                ruta, temporal)
                raise
            time.sleep(0.1)


def _marcar_roto(ruta: str) -> None:
    os.replace(ruta, ruta + ".roto")
    logging.warning("Configuración corrupta renombrada a .roto: %s", ruta)


def cargar_json(ruta: str, defecto: dict) -> dict:
    """Lee un JSON de configuración; si está corrupto lo aparta y devuelve defecto."""
    try:
        with open(ruta, "r", encoding="utf-8") as f:
            datos = json.load(f)
    except FileNotFoundError:
        return copy.deepcopy(defecto)
    except (UnicodeError, ValueError):
        _marcar_roto(ruta)
        return copy.deepcopy(defecto)
    if not isinstance(datos, dict):
        _marcar_roto(ruta)
        return copy.deepcopy(defecto)
    return datos
