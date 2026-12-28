"""Trama TCP: 4 bytes big-endian (longitud total) + 4 bytes (longitud cabecera)
+ cabecera JSON UTF-8 + cuerpo binario. No se usa base64 ni delimitadores."""
import json
import struct

MAX_TRAMA = 8 * 1024 * 1024
MAX_CABECERA = 64 * 1024


class TramaInvalida(Exception):
    pass


def codificar(cabecera: dict, cuerpo: bytes = b"") -> bytes:
    cab = json.dumps(cabecera, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    total = 4 + len(cab) + len(cuerpo)
    if len(cab) > MAX_CABECERA or total > MAX_TRAMA:
        raise TramaInvalida("trama demasiado grande")
    return struct.pack(">II", total, len(cab)) + cab + cuerpo


class Decodificador:
    def __init__(self):
        self._buf = bytearray()

    def alimentar(self, datos: bytes) -> list:
        self._buf += datos
        salida = []
        while len(self._buf) >= 4:
            total = struct.unpack_from(">I", self._buf)[0]
            if not 4 <= total <= MAX_TRAMA:
                raise TramaInvalida("longitud no válida")
            if len(self._buf) < 4 + total:
                break
            lc = struct.unpack_from(">I", self._buf, 4)[0]
            if lc > MAX_CABECERA or lc > total - 4:
                raise TramaInvalida("cabecera no válida")
            try:
                cab = json.loads(bytes(self._buf[8:8 + lc]).decode("utf-8"))
            except ValueError:
                raise TramaInvalida("JSON no válido")
            if not isinstance(cab, dict) or not isinstance(cab.get("t"), str):
                raise TramaInvalida("falta el campo t")
            salida.append((cab, bytes(self._buf[8 + lc:4 + total])))
            del self._buf[:4 + total]
        return salida
