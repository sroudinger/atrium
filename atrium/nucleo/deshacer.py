"""Ctrl+Z propio: cada usuario deshace SOLO sus cambios. Posiciones en caracteres."""
LIMITE = 500


class PilaDeshacer:
    def __init__(self):
        self._pila = []  # [pos, borrado, insertado]

    def registrar_local(self, pos: int, borrado: str, insertado: str):
        # ajustar las entradas anteriores por mi propio cambio
        if borrado:
            self._ajustar("del", pos, len(borrado))
        if insertado:
            self._ajustar("ins", pos, insertado)
        self._pila.append([pos, borrado, insertado])
        del self._pila[:-LIMITE]

    def ajustar_remoto(self, ops: list):
        for tipo, pos, dato in ops:
            self._ajustar(tipo, pos, dato)

    def _ajustar(self, tipo, pos, dato):
        vivas = []
        for e in self._pila:
            ini, fin = e[0], e[0] + len(e[2])
            if tipo == "ins":
                if pos <= ini:
                    e[0] += len(dato)
                elif pos < fin:
                    continue  # otro escribió dentro de mi texto: descartar
            else:
                if pos + dato <= ini:
                    e[0] -= dato
                elif pos < fin or (ini == fin and pos < ini < pos + dato):
                    continue  # otro borró parte de mi zona: descartar
            vivas.append(e)
        self._pila = vivas

    def sacar(self):
        """Devuelve (pos, n_a_borrar, texto_a_insertar) o None.
        El llamante lo aplica y NO lo vuelve a registrar; llama a tras_deshacer."""
        if not self._pila:
            return None
        pos, borrado, insertado = self._pila.pop()
        return pos, len(insertado), borrado

    def tras_deshacer(self, pos: int, n_borrado: int, insertado: str):
        if n_borrado:
            self._ajustar("del", pos, n_borrado)
        if insertado:
            self._ajustar("ins", pos, insertado)
