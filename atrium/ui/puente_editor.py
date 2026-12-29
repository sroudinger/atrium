"""Une un tk.Text con un Documento. Todo ocurre en el hilo de la interfaz."""
import logging
import tkinter as tk

from ..nucleo.deshacer import PilaDeshacer
from ..nucleo.posiciones import aplicar_ops


def fuera_de_bmp(s: str) -> bool:
    return any(ord(c) > 0xFFFF for c in s)


class PuenteEditor:
    def __init__(self, widget: tk.Text, documento, al_cambiar_local):
        self.w = widget
        self.doc = documento
        self.enviar = al_cambiar_local  # función(update: bytes)
        self.solo_lectura = False
        self.pila = PilaDeshacer()
        self.portapapeles = ""  # interno
        self.restringido = True  # True en invitados
        self._cerrado = False
        widget.configure(undo=False)
        self._orig = widget._w + "_orig"
        widget.tk.call("rename", widget._w, self._orig)
        widget.tk.createcommand(widget._w, self._proxy)
        self._crudo("insert", "1.0", documento.texto)
        for ev, fn in (("<<Copy>>", self._copiar), ("<<Cut>>", self._cortar),
                       ("<<Paste>>", self._pegar), ("<<Undo>>", self._deshacer),
                       ("<<PasteSelection>>", lambda e: "break")):
            widget.bind(ev, fn)

    def cerrar(self) -> None:
        """Libera el comando Tcl del proxy. Idempotente."""
        if self._cerrado:
            return
        self._cerrado = True
        try:
            self.w.tk.deletecommand(self.w._w)
        except tk.TclError as e:
            logging.debug("No se pudo eliminar el comando Tcl del editor: %s", e)

    # --- acceso directo al widget, sin pasar por el proxy ---
    def _crudo(self, *args):
        return self.w.tk.call((self._orig,) + args)

    def _car(self, indice) -> int:
        r = self.w.tk.call(self._orig, "count", "-chars", "1.0", indice)
        if isinstance(r, tuple):
            r = r[0]
        return int(r or 0)

    def _indice(self, car: int) -> str:
        return "1.0 + %d chars" % car

    def _rango(self, i1, i2=None):
        """Rango en caracteres, sin tocar nunca el salto final automático de Tk."""
        largo = self._car("end-1c")
        a = min(self._car(i1), largo)
        b = min(self._car(i2) if i2 is not None else a + 1, largo)
        return a, max(a, b)

    def _proxy(self, op, *args):
        if op not in ("insert", "delete", "replace"):
            try:
                return self._crudo(op, *args)
            except tk.TclError:
                return ""  # p. ej. "sel.first" sin selección
        if self.solo_lectura:
            return ""
        try:
            if op == "insert":
                pos = min(self._car(args[0]), self._car("end-1c"))
                self._cambiar(pos, 0, "".join(str(x) for x in args[1::2]))
            elif op == "delete":
                if len(args) > 2:
                    raise tk.TclError("borrado múltiple no admitido")
                a, b = self._rango(*args)
                self._cambiar(a, b - a, "")
            else:
                a, b = self._rango(args[0], args[1])
                self._cambiar(a, b - a, "".join(str(x) for x in args[2::2]))
        except tk.TclError:
            return ""
        return ""

    def _cambiar(self, pos, n, texto, registrar=True):
        texto = texto.replace("\r\n", "\n").replace("\r", "\n")
        if fuera_de_bmp(texto) or "\x00" in texto or (not n and not texto):
            return
        borrado = self.doc.texto[pos:pos + n]
        if n:
            self._crudo("delete", self._indice(pos), self._indice(pos + n))
        if texto:
            self._crudo("insert", self._indice(pos), texto)
        update = self.doc.editar(pos, n, texto)
        if registrar:
            self.pila.registrar_local(pos, borrado, texto)
        self.enviar(update)

    def aplicar_remoto(self, update: bytes) -> list:
        ops = self.doc.aplicar_remoto(update)
        for tipo, pos, dato in ops:
            if tipo == "ins":
                self._crudo("insert", self._indice(pos), dato)
            else:
                self._crudo("delete", self._indice(pos), self._indice(pos + dato))
        self.pila.ajustar_remoto(ops)
        return ops

    def _deshacer(self, _e=None):
        if not self.solo_lectura:
            paso = self.pila.sacar()
            if paso:
                pos, n, texto = paso
                self._cambiar(pos, n, texto, registrar=False)
                self.pila.tras_deshacer(pos, n, texto)
        return "break"

    def _seleccion(self):
        if not self.w.tag_ranges("sel"):
            return None
        return self._rango("sel.first", "sel.last")

    def _copiar(self, _e=None):
        r = self._seleccion()
        if r:
            self.portapapeles = self.doc.texto[r[0]:r[1]]
            if not self.restringido:
                self.w.clipboard_clear()
                self.w.clipboard_append(self.portapapeles)
        return "break"

    def _cortar(self, _e=None):
        r = self._seleccion()
        if r and not self.solo_lectura:
            self._copiar()
            self._cambiar(r[0], r[1] - r[0], "")
        return "break"

    def _pegar(self, _e=None):
        # lo copiado fuera (sistema) entra; si el sistema está vacío, el interno
        try:
            texto = self.w.clipboard_get()
        except tk.TclError:
            texto = self.portapapeles
        r = self._seleccion()
        pos, n = (r[0], r[1] - r[0]) if r else (self._car("insert"), 0)
        self._cambiar(pos, n, texto)
        return "break"
