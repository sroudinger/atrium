"""Documento compartido. REGLA: cada instancia se crea, usa y destruye en el
hilo de la interfaz (pycrdt lanza PanicException si se usa desde otro hilo)."""
from pycrdt import Doc, Text

from .posiciones import car_a_byte, delta_a_ops

MAX_UPDATE = 4 * 1024 * 1024


class UpdateInvalido(Exception):
    pass


class Documento:
    def __init__(self, texto_inicial: str = ""):
        # texto_inicial SOLO lo pasa el anfitrión al leer el disco.
        self._doc = Doc()
        self._doc["t"] = self._t = Text()
        self._deltas = []
        if texto_inicial:
            self._t += texto_inicial
        deltas = self._deltas
        self._sub = self._t.observe(lambda ev: deltas.append(ev.delta))

    @property
    def texto(self) -> str:
        return str(self._t)

    def estado(self) -> bytes:
        return self._doc.get_state()

    def update_desde(self, estado: bytes = None) -> bytes:
        return self._doc.get_update(estado) if estado else self._doc.get_update()

    def editar(self, pos: int, borrar: int, insertar: str) -> bytes:
        """Edición local en CARACTERES. Devuelve el update para enviar."""
        texto = self.texto
        antes = self.estado()
        ini = car_a_byte(texto, pos)
        fin = car_a_byte(texto, pos + borrar)
        with self._doc.transaction():
            if fin > ini:
                del self._t[ini:fin]
            if insertar:
                self._t.insert(ini, insertar)
        self._deltas.clear()  # la interfaz ya muestra su propio cambio
        return self.update_desde(antes)

    def aplicar_remoto(self, update: bytes) -> list:
        """Aplica un update y devuelve las operaciones en CARACTERES."""
        if not isinstance(update, bytes) or len(update) > MAX_UPDATE:
            raise UpdateInvalido("tamaño o tipo no válido")
        antes = self.texto
        self._deltas.clear()
        try:
            self._doc.apply_update(update)
        except (KeyboardInterrupt, SystemExit):
            raise
        except BaseException as e:  # PanicException NO hereda de Exception
            raise UpdateInvalido(str(e))
        ops = []
        for delta in self._deltas:
            nuevas = delta_a_ops(antes, delta)
            from .posiciones import aplicar_ops
            antes = aplicar_ops(antes, nuevas)
            ops.extend(nuevas)
        self._deltas.clear()
        return ops
