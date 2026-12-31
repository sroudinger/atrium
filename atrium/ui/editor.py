"""Editor de archivo local basado en tk.Text + PuenteEditor."""
import logging
import os
import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional, Tuple

from atrium.nucleo.documento import Documento
from atrium.ui import tema
from atrium.ui.puente_editor import PuenteEditor


class NumerosLinea(tk.Canvas):
    """Muestra números de línea para un Text."""

    def __init__(self, master, texto: tk.Text):
        super().__init__(master, width=48, bg=tema.LATERAL, highlightthickness=0, bd=0)
        self.texto = texto
        self._after_id = None

    def programar(self) -> None:
        if self._after_id is not None:
            try:
                self.after_cancel(self._after_id)
            except Exception as e:
                logging.debug("Error de interfaz registrado: %s", e)
        self._after_id = self.after_idle(self.redibujar)

    def redibujar(self, _evento=None) -> None:
        self._after_id = None
        self.delete("all")
        try:
            i = self.texto.index("@0,0")
        except Exception:
            return
        while True:
            dline = self.texto.dlineinfo(i)
            if dline is None:
                break
            y = dline[1]
            linea = str(i).split(".")[0]
            self.create_text(44, y, anchor="ne", text=linea, fill=tema.ATENUADO,
                             font=tema.fuente_codigo())
            i = self.texto.index("%s+1line" % i)
            # Evitar bucle infinito al final.
            try:
                if self.texto.compare(i, ">", "end-1c") and dline[1] > self.winfo_height():
                    break
            except Exception:
                break
            if y > self.winfo_height() + 40:
                break

    def cancelar(self) -> None:
        if self._after_id is not None:
            try:
                self.after_cancel(self._after_id)
            except Exception as e:
                logging.debug("Error de interfaz registrado: %s", e)
            self._after_id = None


class EditorArchivo:
    """Envuelve un archivo abierto en una pestaña."""

    def __init__(self, master, archivo: dict,
                 al_cambiar_estado: Optional[Callable[[str], None]] = None,
                 restringido: bool = False,
                 al_atajo: Optional[Callable[[str], object]] = None):
        self.archivo = archivo
        self.ruta_rel = str(archivo.get("ruta_rel", ""))
        self.modo = str(archivo.get("modo", "texto"))
        self.editable = bool(archivo.get("editable", False))
        self.bom = str(archivo.get("bom", ""))
        self.eol = str(archivo.get("eol", "\n"))
        self.mtime_ns = archivo.get("mtime_ns")
        self.tamano = archivo.get("tamano")
        self.permisos = archivo.get("permisos")
        self.sucio = False
        self._al_cambiar_estado = al_cambiar_estado
        self._al_atajo = al_atajo
        self._bloquear_evento = False
        self.restringido = restringido

        self.marco = tk.Frame(master, bg=tema.FONDO)
        self._barra_superior = tk.Frame(self.marco, bg=tema.ELEVADO)
        self._barra_superior.pack(fill="x")
        self._etiqueta_estado = tk.Label(self._barra_superior, text="", bg=tema.ELEVADO,
                                         fg=tema.ATENUADO, font=tema.fuente_ui(), anchor="w")
        self._etiqueta_estado.pack(side="left", padx=8, pady=4)

        cuerpo = tk.Frame(self.marco, bg=tema.FONDO)
        cuerpo.pack(fill="both", expand=True)

        self.texto = tk.Text(cuerpo, wrap="none", undo=False, bg=tema.FONDO, fg=tema.TEXTO,
                             insertbackground=tema.TEXTO, selectbackground=tema.ELEVADO,
                             selectforeground=tema.TEXTO, font=tema.fuente_codigo(),
                             bd=0, highlightthickness=0, padx=8, pady=8)
        self.numeros = NumerosLinea(cuerpo, self.texto)
        self._scroll_y = ttk.Scrollbar(cuerpo, orient="vertical", command=self._al_scroll_y,
                                       style="Atrium.Vertical.TScrollbar")
        scroll_x = ttk.Scrollbar(cuerpo, orient="horizontal", command=self.texto.xview,
                                 style="Atrium.Horizontal.TScrollbar")
        self.texto.configure(yscrollcommand=self._al_yscroll, xscrollcommand=scroll_x.set)

        self.numeros.pack(side="left", fill="y")
        self.texto.pack(side="left", fill="both", expand=True)
        self._scroll_y.pack(side="right", fill="y")
        scroll_x.pack(side="bottom", fill="x")

        self.documento = None  # type: Optional[Documento]
        self.puente = None  # type: Optional[PuenteEditor]

        if self.modo in ("imagen", "binario"):
            mensaje = "Vista de imagen pendiente." if self.modo == "imagen" else "Archivo binario: no se puede editar."
            self._mostrar_mensaje(mensaje)
        else:
            texto = str(archivo.get("texto", ""))
            self.documento = Documento(texto)
            self.puente = PuenteEditor(self.texto, self.documento, self._al_cambio_local)
            self.puente.restringido = restringido
            self.puente.solo_lectura = not self.editable
            if not self.editable:
                motivo = str(archivo.get("motivo_no_editable") or "Archivo de solo lectura.")
                self._etiqueta_estado.configure(text=motivo)
            else:
                self._etiqueta_estado.configure(text=os.path.basename(self.ruta_rel))
        self._instalar_atajos()
        self.texto.bind("<<Modified>>", self._al_modificado)
        self.texto.bind("<Configure>", lambda _e: self.numeros.programar())
        self.texto.bind("<KeyRelease>", lambda _e: self.numeros.programar())
        self.texto.bind("<ButtonRelease-1>", lambda _e: self.numeros.programar())
        self.numeros.programar()

    def _instalar_atajos(self) -> None:
        # El enlace en el widget corre antes que el de clase Text (Ctrl+O inserta \n)
        # y devuelve "break" para que bind_all no ejecute la acción dos veces.
        for letra in ("o", "O", "s", "S", "a", "A", "w", "W", "b", "B", "j", "J"):
            self.texto.bind("<Control-%s>" % letra,
                            lambda _e, l=letra.lower(): self._al_atajo(l))

    def _al_atajo(self, tecla: str):
        if self._al_atajo is not None:
            self._al_atajo(tecla)
        return "break"

    def _mostrar_mensaje(self, mensaje: str) -> None:
        self.texto.insert("1.0", mensaje)
        self.texto.configure(state="disabled")
        self._etiqueta_estado.configure(text=mensaje)

    def _al_yscroll(self, *args):
        if hasattr(self, "_scroll_y") and self._scroll_y is not None:
            try:
                self._scroll_y.set(*args)
            except Exception as e:
                logging.debug("Error de interfaz registrado: %s", e)
        self.numeros.programar()

    def _al_scroll_y(self, *args):
        self.texto.yview(*args)
        self.numeros.programar()

    def _al_modificado(self, _evento=None) -> None:
        # Tk marca modified por muchas razones; usamos el puente para marcar sucio real.
        try:
            if self.texto.edit_modified():
                self.texto.edit_modified(False)
        except Exception as e:
            logging.debug("Error de interfaz registrado: %s", e)
        self.numeros.programar()

    def _al_cambio_local(self, _update: bytes) -> None:
        if not self.editable:
            return
        if not self.sucio:
            self.sucio = True
        if self._al_cambiar_estado:
            self._al_cambiar_estado(self.ruta_rel)

    def puede_guardar(self) -> bool:
        return self.editable and self.modo == "texto" and self.documento is not None

    def texto_actual(self) -> str:
        if self.documento is None:
            return ""
        return self.documento.texto

    def marcar_limpio(self, mtime_ns=None, tamano=None) -> None:
        self.sucio = False
        if mtime_ns is not None:
            self.mtime_ns = mtime_ns
        if tamano is not None:
            self.tamano = tamano

    def marcar_sucio(self) -> None:
        if self.puede_guardar():
            self.sucio = True

    def aplicar_recarga(self, archivo: dict) -> None:
        """Recarga contenido desde disco (tras conflicto)."""
        self.archivo = archivo
        self.modo = str(archivo.get("modo", "texto"))
        self.editable = bool(archivo.get("editable", False))
        self.bom = str(archivo.get("bom", ""))
        self.eol = str(archivo.get("eol", "\n"))
        self.mtime_ns = archivo.get("mtime_ns")
        self.tamano = archivo.get("tamano")
        self.permisos = archivo.get("permisos")
        self.sucio = False
        if self.puente is not None:
            self.puente.cerrar()
        if getattr(self, "numeros", None) is not None:
            self.numeros.cancelar()
        for w in self.marco.winfo_children():
            w.destroy()
        # reconstruir simple
        self._barra_superior = tk.Frame(self.marco, bg=tema.ELEVADO)
        self._barra_superior.pack(fill="x")
        self._etiqueta_estado = tk.Label(self._barra_superior, text="", bg=tema.ELEVADO,
                                         fg=tema.ATENUADO, font=tema.fuente_ui(), anchor="w")
        self._etiqueta_estado.pack(side="left", padx=8, pady=4)
        cuerpo = tk.Frame(self.marco, bg=tema.FONDO)
        cuerpo.pack(fill="both", expand=True)
        self.texto = tk.Text(cuerpo, wrap="none", undo=False, bg=tema.FONDO, fg=tema.TEXTO,
                             insertbackground=tema.TEXTO, selectbackground=tema.ELEVADO,
                             selectforeground=tema.TEXTO, font=tema.fuente_codigo(),
                             bd=0, highlightthickness=0, padx=8, pady=8)
        self.numeros = NumerosLinea(cuerpo, self.texto)
        self._scroll_y = ttk.Scrollbar(cuerpo, orient="vertical", command=self._al_scroll_y,
                                       style="Atrium.Vertical.TScrollbar")
        scroll_x = ttk.Scrollbar(cuerpo, orient="horizontal", command=self.texto.xview,
                                 style="Atrium.Horizontal.TScrollbar")
        self.texto.configure(yscrollcommand=self._al_yscroll, xscrollcommand=scroll_x.set)
        self.numeros.pack(side="left", fill="y")
        self.texto.pack(side="left", fill="both", expand=True)
        self._scroll_y.pack(side="right", fill="y")
        scroll_x.pack(side="bottom", fill="x")
        self.documento = None
        self.puente = None
        if self.modo in ("imagen", "binario"):
            mensaje = "Vista de imagen pendiente." if self.modo == "imagen" else "Archivo binario: no se puede editar."
            self._mostrar_mensaje(mensaje)
        else:
            texto = str(archivo.get("texto", ""))
            self.documento = Documento(texto)
            self.puente = PuenteEditor(self.texto, self.documento, self._al_cambio_local)
            self.puente.restringido = self.restringido
            self.puente.solo_lectura = not self.editable
            if not self.editable:
                motivo = str(archivo.get("motivo_no_editable") or "Archivo de solo lectura.")
                self._etiqueta_estado.configure(text=motivo)
            else:
                self._etiqueta_estado.configure(text=os.path.basename(self.ruta_rel))
        self._instalar_atajos()
        self.texto.bind("<<Modified>>", self._al_modificado)
        self.texto.bind("<Configure>", lambda _e: self.numeros.programar())
        self.texto.bind("<KeyRelease>", lambda _e: self.numeros.programar())
        self.texto.bind("<ButtonRelease-1>", lambda _e: self.numeros.programar())
        self.numeros.programar()

    def foco(self) -> None:
        try:
            self.texto.focus_set()
        except Exception as e:
            logging.debug("Error de interfaz registrado: %s", e)

    def posicion_cursor(self) -> Tuple[int, int]:
        try:
            indice = self.texto.index("insert")
            partes = indice.split(".")
            return int(partes[0]), int(partes[1]) + 1
        except Exception:
            return 1, 1

    def seleccionar_todo(self) -> str:
        try:
            self.texto.tag_add("sel", "1.0", "end-1c")
            self.texto.mark_set("insert", "end-1c")
            self.texto.see("insert")
        except Exception as e:
            logging.debug("Error de interfaz registrado: %s", e)
        return "break"

    def destruir(self) -> None:
        if self.puente is not None:
            self.puente.cerrar()
        self.numeros.cancelar()
