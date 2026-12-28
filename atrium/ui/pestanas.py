"""Barra de pestañas de archivos abiertos."""
import logging
import os
import tkinter as tk
from typing import Callable, Dict, List, Optional

from atrium.ui import tema


class Pestanas:
    """Gestiona pestañas abiertas en el editor."""

    def __init__(self, master, al_cambiar: Callable[[Optional[str]], None],
                 al_cerrar: Callable[[str], None]):
        self.al_cambiar = al_cambiar
        self.al_cerrar = al_cerrar
        self.marco = tk.Frame(master, bg=tema.ELEVADO)
        self._botones = {}  # type: Dict[str, tk.Frame]
        self._orden = []  # type: List[str]
        self._actual = None  # type: Optional[str]
        self._titulos = {}  # type: Dict[str, str]
        self._sucias = {}  # type: Dict[str, bool]

    def abrir(self, ruta_rel: str, titulo: Optional[str] = None) -> None:
        if ruta_rel in self._botones:
            self.seleccionar(ruta_rel)
            return
        titulo = titulo or os.path.basename(ruta_rel)
        self._titulos[ruta_rel] = titulo
        self._sucias[ruta_rel] = False
        marco = tk.Frame(self.marco, bg=tema.ELEVADO, bd=0, highlightthickness=1,
                         highlightbackground=tema.BORDE)
        etiqueta = tk.Label(marco, text=titulo, bg=tema.ELEVADO, fg=tema.TEXTO,
                            font=tema.fuente_ui(), padx=6, pady=4)
        etiqueta.pack(side="left")
        cerrar = tk.Button(marco, text="×", bg=tema.ELEVADO, fg=tema.ATENUADO, bd=0,
                           padx=4, pady=2, activebackground=tema.LATERAL,
                           activeforeground=tema.TEXTO, font=tema.fuente_ui(),
                           command=lambda r=ruta_rel: self.al_cerrar(r))
        cerrar.pack(side="right")
        for w in (marco, etiqueta):
            w.bind("<Button-1>", lambda _e, r=ruta_rel: self.seleccionar(r))
        marco.pack(side="left", padx=(2, 0), pady=2)
        self._botones[ruta_rel] = marco
        self._orden.append(ruta_rel)
        self.seleccionar(ruta_rel)

    def marcar_sucia(self, ruta_rel: str, sucia: bool) -> None:
        if ruta_rel not in self._botones:
            return
        self._sucias[ruta_rel] = sucia
        titulo = self._titulos.get(ruta_rel, os.path.basename(ruta_rel))
        texto = ("* " + titulo) if sucia else titulo
        marco = self._botones[ruta_rel]
        for hijo in marco.winfo_children():
            if isinstance(hijo, tk.Label):
                hijo.configure(text=texto)
                break

    def cerrar(self, ruta_rel: str) -> None:
        marco = self._botones.pop(ruta_rel, None)
        if marco is not None:
            marco.destroy()
        if ruta_rel in self._orden:
            self._orden.remove(ruta_rel)
        self._titulos.pop(ruta_rel, None)
        self._sucias.pop(ruta_rel, None)
        if self._actual == ruta_rel:
            self._actual = None
            if self._orden:
                self.seleccionar(self._orden[-1])
            else:
                self.al_cambiar(None)

    def seleccionar(self, ruta_rel: str) -> None:
        if ruta_rel not in self._botones:
            return
        self._actual = ruta_rel
        for ruta, marco in self._botones.items():
            color = tema.FONDO if ruta == ruta_rel else tema.ELEVADO
            marco.configure(bg=color)
            for hijo in marco.winfo_children():
                try:
                    hijo.configure(bg=color)
                except Exception as e:
                    logging.debug("Error de interfaz registrado: %s", e)
        self.al_cambiar(ruta_rel)

    def actual(self) -> Optional[str]:
        return self._actual

    def tiene(self, ruta_rel: str) -> bool:
        return ruta_rel in self._botones

    def lista(self) -> List[str]:
        return list(self._orden)

    def siguiente(self) -> Optional[str]:
        if not self._orden or self._actual not in self._orden:
            return self._orden[-1] if self._orden else None
        idx = self._orden.index(self._actual)
        if idx + 1 < len(self._orden):
            return self._orden[idx + 1]
        if idx - 1 >= 0:
            return self._orden[idx - 1]
        return None
