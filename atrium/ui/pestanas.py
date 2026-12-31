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
        self.marco = tk.Frame(master, bg=tema.ELEVADO, bd=0, highlightthickness=0)
        self._piezas = {}  # type: Dict[str, dict]
        self._anchos = {}  # type: Dict[str, int]
        self._orden = []  # type: List[str]
        self._actual = None  # type: Optional[str]
        self._titulos = {}  # type: Dict[str, str]
        self._sucias = {}  # type: Dict[str, bool]
        self._redistribuyendo = False
        self._boton_mas = tk.Button(self.marco, text="»", command=self._mostrar_menu,
                                    bg=tema.ELEVADO, fg=tema.TEXTO, bd=0,
                                    highlightthickness=0, padx=6, pady=2,
                                    font=tema.fuente_ui(),
                                    activebackground=tema.FONDO,
                                    activeforeground=tema.TEXTO)
        self._menu = tk.Menu(self.marco, tearoff=0, bg=tema.ELEVADO, fg=tema.TEXTO,
                             activebackground=tema.FONDO, activeforeground=tema.TEXTO,
                             bd=0, font=tema.fuente_ui())
        self.marco.bind("<Configure>", lambda _e: self._redistribuir())

    def abrir(self, ruta_rel: str, titulo: Optional[str] = None) -> None:
        if ruta_rel in self._piezas:
            self.seleccionar(ruta_rel)
            return
        titulo = titulo or os.path.basename(ruta_rel)
        self._titulos[ruta_rel] = titulo
        self._sucias[ruta_rel] = False
        marco = tk.Frame(self.marco, bg=tema.ELEVADO, bd=0, highlightthickness=0)
        linea = tk.Frame(marco, bg=tema.ELEVADO, height=2, bd=0, highlightthickness=0)
        linea.pack(fill="x")
        fila = tk.Frame(marco, bg=tema.ELEVADO, bd=0, highlightthickness=0)
        fila.pack(fill="both", expand=True)
        etiqueta = tk.Label(fila, text=self._etiqueta(ruta_rel), bg=tema.ELEVADO,
                            fg=tema.ATENUADO, font=tema.fuente_ui(), padx=6, pady=4,
                            bd=0, highlightthickness=0)
        etiqueta.pack(side="left")
        cerrar = tk.Button(fila, text="×", bg=tema.ELEVADO, fg=tema.ATENUADO, bd=0,
                           highlightthickness=0, padx=4, pady=2,
                           activebackground=tema.LATERAL,
                           activeforeground=tema.TEXTO, font=tema.fuente_ui(),
                           command=lambda r=ruta_rel: self.al_cerrar(r))
        cerrar.pack(side="right")
        for w in (marco, etiqueta):
            w.bind("<Button-1>", lambda _e, r=ruta_rel: self.seleccionar(r))
        self._piezas[ruta_rel] = {"marco": marco, "fila": fila, "etiqueta": etiqueta,
                                  "cerrar": cerrar, "linea": linea}
        self._orden.append(ruta_rel)
        self._actualizar_textos()
        self.seleccionar(ruta_rel)

    def _padre_corto(self, ruta_rel: str) -> str:
        return os.path.basename(os.path.dirname(ruta_rel)) or "raíz"

    @staticmethod
    def _padre_largo(ruta_rel: str) -> str:
        return os.path.dirname(ruta_rel).replace(os.sep, "/") or "raíz"

    def _etiqueta(self, ruta_rel: str) -> str:
        """Desambigua nombres repetidos con la carpeta padre inmediata."""
        nombre = os.path.basename(ruta_rel)
        repetidos = [r for r in self._orden if os.path.basename(r) == nombre]
        if len(repetidos) < 2:
            return nombre
        cortos = [self._padre_corto(r) for r in repetidos]
        if len(set(cortos)) == len(cortos):
            return "%s (%s)" % (nombre, self._padre_corto(ruta_rel))
        return "%s (%s)" % (nombre, self._padre_largo(ruta_rel))

    def _texto_pestana(self, ruta_rel: str) -> str:
        texto = self._etiqueta(ruta_rel)
        return ("* " + texto) if self._sucias.get(ruta_rel) else texto

    def _actualizar_textos(self) -> None:
        for ruta_rel, piezas in self._piezas.items():
            piezas["etiqueta"].configure(text=self._texto_pestana(ruta_rel))

    def marcar_sucia(self, ruta_rel: str, sucia: bool) -> None:
        if ruta_rel not in self._piezas:
            return
        self._sucias[ruta_rel] = sucia
        self._actualizar_textos()
        self._redistribuir()

    def cerrar(self, ruta_rel: str) -> None:
        piezas = self._piezas.pop(ruta_rel, None)
        if piezas is not None:
            piezas["marco"].destroy()
        self._anchos.pop(ruta_rel, None)
        if ruta_rel in self._orden:
            self._orden.remove(ruta_rel)
        self._titulos.pop(ruta_rel, None)
        self._sucias.pop(ruta_rel, None)
        self._actualizar_textos()
        if self._actual == ruta_rel:
            self._actual = None
            if self._orden:
                self.seleccionar(self._orden[-1])
            else:
                self.al_cambiar(None)
        self._redistribuir()

    def seleccionar(self, ruta_rel: str) -> None:
        if ruta_rel not in self._piezas:
            return
        self._actual = ruta_rel
        for ruta, piezas in self._piezas.items():
            activo = ruta == ruta_rel
            fondo = tema.FONDO if activo else tema.ELEVADO
            color = tema.TEXTO if activo else tema.ATENUADO
            for clave in ("marco", "fila", "etiqueta"):
                piezas[clave].configure(bg=fondo)
            piezas["etiqueta"].configure(fg=color)
            piezas["cerrar"].configure(bg=fondo, fg=color)
            piezas["linea"].configure(bg=tema.ACENTO if activo else tema.ELEVADO)
        self.al_cambiar(ruta_rel)
        self._actualizar_textos()
        self._redistribuir()

    def actual(self) -> Optional[str]:
        return self._actual

    def tiene(self, ruta_rel: str) -> bool:
        return ruta_rel in self._piezas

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

    def _ancho_tab(self, ruta_rel: str) -> int:
        piezas = self._piezas[ruta_rel]
        try:
            medido = int(piezas["marco"].winfo_reqwidth())
            if medido > 1:
                self._anchos[ruta_rel] = medido
        except Exception as e:
            logging.debug("Error de interfaz registrado: %s", e)
        return self._anchos.get(ruta_rel, 120)

    def _redistribuir(self) -> None:
        if self._redistribuyendo or not self._orden:
            self._boton_mas.pack_forget()
            return
        self._redistribuyendo = True
        try:
            self.marco.update_idletasks()
            ancho = int(self.marco.winfo_width())
            if ancho <= 1:
                for ruta in self._orden:
                    self._piezas[ruta]["marco"].pack(side="left", padx=(2, 0), pady=2)
                self._boton_mas.pack_forget()
                return
            anchos = {r: self._ancho_tab(r) for r in self._orden}
            ancho_mas = max(24, int(self._boton_mas.winfo_reqwidth()))
            if sum(anchos.values()) + ancho_mas <= ancho:
                visibles = set(self._orden)
                mostrar_mas = False
            else:
                disponible = max(0, ancho - ancho_mas)
                idx = self._orden.index(self._actual) if self._actual in self._orden else 0
                izq = der = idx
                total = anchos[self._orden[idx]]
                while True:
                    crecio = False
                    if (der + 1 < len(self._orden) and
                            total + anchos[self._orden[der + 1]] <= disponible):
                        der += 1
                        total += anchos[self._orden[der]]
                        crecio = True
                    if (izq - 1 >= 0 and
                            total + anchos[self._orden[izq - 1]] <= disponible):
                        izq -= 1
                        total += anchos[self._orden[izq]]
                        crecio = True
                    if not crecio:
                        break
                visibles = set(self._orden[izq:der + 1])
                mostrar_mas = True
            for ruta in self._orden:
                marco = self._piezas[ruta]["marco"]
                if ruta in visibles:
                    marco.pack(side="left", padx=(2, 0), pady=2)
                else:
                    marco.pack_forget()
            if mostrar_mas:
                self._boton_mas.pack(side="right", padx=(2, 0), pady=2)
                self._construir_menu()
            else:
                self._boton_mas.pack_forget()
        except Exception as e:
            logging.debug("Error de interfaz registrado: %s", e)
        finally:
            self._redistribuyendo = False

    def _construir_menu(self) -> None:
        self._menu.delete(0, "end")
        for ruta in self._orden:
            self._menu.add_command(label=self._texto_pestana(ruta),
                                   command=lambda r=ruta: self.seleccionar(r))

    def _mostrar_menu(self) -> None:
        self._construir_menu()
        try:
            x = self._boton_mas.winfo_rootx()
            y = self._boton_mas.winfo_rooty() + self._boton_mas.winfo_height()
            self._menu.tk_popup(x, y)
        except Exception as e:
            logging.debug("Error de interfaz registrado: %s", e)
