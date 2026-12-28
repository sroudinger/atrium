"""ID visible (derivado del equipo) + claves Ed25519 (prueban quién es)."""
import hashlib
import hmac
import os
import sys

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey


def semilla_equipo() -> bytes:
    if sys.platform == "win32":
        import winreg
        # KEY_WOW64_64KEY: sin él, un proceso de 32 bits en Windows de 64 no la encuentra
        acceso = winreg.KEY_READ | winreg.KEY_WOW64_64KEY
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography", 0, acceso) as k:
            return winreg.QueryValueEx(k, "MachineGuid")[0].encode("utf-8")
    for ruta in ("/etc/machine-id", "/var/lib/dbus/machine-id"):
        if os.path.isfile(ruta):
            with open(ruta, "rb") as f:
                dato = f.read().strip()
            if dato:
                return dato
    raise RuntimeError("No se encontró el identificador del equipo")


def id_de(semilla: bytes) -> str:
    h = hmac.new(b"ATRIUM_HW_V1", semilla, hashlib.sha256).hexdigest()[:16].upper()
    return "-".join(h[i:i + 4] for i in range(0, 16, 4))


def cargar_o_crear_clave(carpeta: str) -> Ed25519PrivateKey:
    ruta = os.path.join(carpeta, "identidad.key")
    if os.path.exists(ruta):
        with open(ruta, "rb") as f:
            return Ed25519PrivateKey.from_private_bytes(f.read())
    os.makedirs(carpeta, exist_ok=True)
    clave = Ed25519PrivateKey.generate()
    crudo = clave.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw,
                                serialization.NoEncryption())
    fd = os.open(ruta, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(crudo)
    return clave


def publica_bytes(clave: Ed25519PrivateKey) -> bytes:
    return clave.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)


def _mensaje(huella_tls: bytes, nonce_c: bytes, nonce_s: bytes, publica_c: bytes) -> bytes:
    return b"ATRIUM_AUTH_V1" + huella_tls + nonce_c + nonce_s + publica_c


def firmar(clave, huella_tls, nonce_c, nonce_s) -> bytes:
    return clave.sign(_mensaje(huella_tls, nonce_c, nonce_s, publica_bytes(clave)))


def verificar(publica_c: bytes, firma: bytes, huella_tls, nonce_c, nonce_s) -> bool:
    try:
        Ed25519PublicKey.from_public_bytes(publica_c).verify(
            firma, _mensaje(huella_tls, nonce_c, nonce_s, publica_c))
        return True
    except Exception:
        return False


def codigo_emparejamiento(huella_tls: bytes, publica_c: bytes, nonce_c: bytes, nonce_s: bytes) -> str:
    d = hashlib.sha256(b"ATRIUM_PAIR_V1" + huella_tls + publica_c + nonce_c + nonce_s).digest()
    return "%06d" % (int.from_bytes(d[:8], "big") % 1000000)
