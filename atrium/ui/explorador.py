"""Panel lateral con el árbol de archivos del proyecto."""
import logging
import os
import tkinter as tk
from tkinter import ttk
from typing import Callable, Dict, List, Optional, Set

from atrium.nucleo import proyecto
from atrium.ui import tema


class Explorador:
    """Muestra el árbol del proyecto y notifica qué archivo abrir."""

    def __init__(self, master, al_abrir: Callable[[str], None]):
        self.al_abrir = al_abrir
        self.raiz = None  # type: Optional[str]
        self._nodos = {}  # type: Dict[str, str]
        self._carpetas = set()  # type: Set[str]
        self.marco = tk.Frame(master, bg=tema.LATERAL, width=240,
                              bd=0, highlightthickness=0)
        cabecera = tk.Frame(self.marco, bg=tema.LATERAL, bd=0, highlightthickness=0)
        cabecera.pack(fill="x", padx=12, pady=(10, 4))
        tk.Label(cabecera, text="EXPLORADOR", bg=tema.LATERAL, fg=tema.TEXTO,
                 font=(tema.fuente_ui()[0], 9, "bold"), anchor="w",
                 bd=0, highlightthickness=0).pack(side="left")
        tk.Button(cabecera, text="Actualizar", command=self.actualizar,
                  bg=tema.ELEVADO, fg=tema.TEXTO, bd=0, highlightthickness=0,
                  padx=8, pady=2, font=tema.fuente_ui(),
                  activebackground=tema.LATERAL,
                  activeforeground=tema.TEXTO).pack(side="right")
        self.estado = tk.Label(self.marco, text="Sin carpeta abierta.", bg=tema.LATERAL,
                               fg=tema.ATENUADO, font=tema.fuente_ui(), anchor="w",
                               justify="left", wraplength=220,
                               bd=0, highlightthickness=0)
        self.estado.pack(fill="x", padx=12, pady=(0, 4))

        contenedor = tk.Frame(self.marco, bg=tema.LATERAL,
                              bd=0, highlightthickness=0)
        contenedor.pack(fill="both", expand=True, padx=4, pady=4)
        self.arbol = ttk.Treeview(contenedor, show="tree", selectmode="browse",
                                  style="Atrium.Treeview")
        self._scroll = ttk.Scrollbar(contenedor, orient="vertical", command=self.arbol.yview,
                                     style="Atrium.Vertical.TScrollbar")
        self._scroll_visible = True
        self.arbol.configure(yscrollcommand=self._al_yscroll)
        self.arbol.pack(side="left", fill="both", expand=True)
        self._scroll.pack(side="right", fill="y")
        self.arbol.bind("<Double-1>", self._al_activar)
        self.arbol.bind("<Return>", self._al_activar)
        self.arbol.bind("<Configure>", self._actualizar_scroll, add="+")
        self._configurar_estilo()

    def _configurar_estilo(self) -> None:
        estilo = ttk.Style()
        try:
            estilo.theme_use("clam")
        except Exception as e:
            logging.debug("Error de interfaz registrado: %s", e)
        try:
            estilo.layout("Atrium.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
            estilo.configure("Atrium.Treeview", background=tema.LATERAL,
                             fieldbackground=tema.LATERAL, foreground=tema.TEXTO,
                             borderwidth=0, relief="flat", rowheight=24)
            estilo.map("Atrium.Treeview", background=[("selected", tema.ELEVADO)],
                       foreground=[("selected", tema.TEXTO)])
            for nombre in ("Atrium.Vertical.TScrollbar", "Atrium.Horizontal.TScrollbar"):
                estilo.layout(nombre, [
                    ("Vertical.Scrollbar.trough" if "Vertical" in nombre else "Horizontal.Scrollbar.trough",
                     {"sticky": "nswe", "children": [
                         ("Vertical.Scrollbar.thumb" if "Vertical" in nombre else "Horizontal.Scrollbar.thumb",
                          {"expand": "1", "sticky": "nswe"})
                     ]})
                ])
                estilo.configure(nombre, background=tema.BORDE,
                                 troughcolor=tema.LATERAL, bordercolor=tema.LATERAL,
                                 lightcolor=tema.LATERAL, darkcolor=tema.LATERAL,
                                 arrowcolor=tema.LATERAL, borderwidth=0, relief="flat")
                estilo.map(nombre, background=[("active", tema.ATENUADO), ("pressed", tema.ATENUADO)])
        except Exception as e:
            logging.debug("Error de interfaz registrado: %s", e)

    def mostrar(self, raiz: str, entradas: Optional[List[dict]] = None) -> None:
        self.raiz = raiz
        self.refrescar(entradas=entradas)

    def vaciar(self) -> None:
        self.raiz = None
        self._nodos.clear()
        self._carpetas.clear()
        for item in self.arbol.get_children():
            self.arbol.delete(item)
        self.estado.configure(text="Sin carpeta abierta.")

    def actualizar(self) -> None:
        """Vuelve a listar conservando carpetas abiertas y selección."""
        if not self.raiz:
            return
        self.refrescar(conservar=True)

    def refrescar(self, entradas: Optional[List[dict]] = None,
                  conservar: bool = False) -> None:
        abiertas = set()  # type: Set[str]
        seleccion = None  # type: Optional[str]
        if conservar:
            for ruta, item in self._nodos.items():
                try:
                    if self.arbol.item(item, "open"):
                        abiertas.add(ruta)
                    if item in self.arbol.selection():
                        seleccion = ruta
                except Exception as e:
                    logging.debug("Error de interfaz registrado: %s", e)
        for item in self.arbol.get_children():
            self.arbol.delete(item)
        self._nodos.clear()
        self._carpetas.clear()
        if not self.raiz:
            self.estado.configure(text="Sin carpeta abierta.")
            return
        self.estado.configure(text="Cargando...")
        self.marco.update_idletasks()
        try:
            if entradas is None:
                entradas = proyecto.listar_arbol(self.raiz)
        except Exception:
            logging.exception("No se pudo listar el proyecto")
            self.estado.configure(text="No se pudo cargar la carpeta.")
            raise
        for entrada in entradas:
            ruta = str(entrada["ruta"])
            nombre = str(entrada["nombre"])
            carpeta = bool(entrada["carpeta"])
            padre = str(entrada.get("padre") or "")
            padre_id = self._nodos.get(padre, "")
            item_id = self.arbol.insert(padre_id, "end", text=nombre,
                                        open=(ruta in abiertas))
            self._nodos[ruta] = item_id
            if carpeta:
                self._carpetas.add(ruta)
        if conservar and seleccion and seleccion in self._nodos:
            item = self._nodos[seleccion]
            self.arbol.selection_set(item)
            self.arbol.see(item)
        if entradas:
            self.estado.configure(text=os.path.basename(self.raiz))
        else:
            self.estado.configure(text="La carpeta está vacía.")

    def _al_yscroll(self, primero, ultimo):
        self._scroll.set(primero, ultimo)
        self._actualizar_scroll()

    def _actualizar_scroll(self, _evento=None) -> None:
        try:
            primero, ultimo = self.arbol.yview()
        except Exception:
            return
        visible = float(primero) > 0.0 or float(ultimo) < 1.0
        if visible == self._scroll_visible:
            return
        self._scroll_visible = visible
        if visible:
            self._scroll.pack(side="right", fill="y")
        else:
            self._scroll.pack_forget()

    def _al_activar(self, _evento=None):
        seleccion = self.arbol.selection()
        if not seleccion:
            return "break"
        item = seleccion[0]
        ruta = None
        for rel, item_id in self._nodos.items():
            if item_id == item:
                ruta = rel
                break
        if ruta is None:
            return "break"
        if ruta in self._carpetas:
            abierto = bool(self.arbol.item(item, "open"))
            self.arbol.item(item, open=not abierto)
            return "break"
        self.al_abrir(ruta)
        return "break"

    def seleccionar(self, ruta_rel: str) -> None:
        item = self._nodos.get(ruta_rel)
        if item:
            self.arbol.selection_set(item)
            self.arbol.see(item)
