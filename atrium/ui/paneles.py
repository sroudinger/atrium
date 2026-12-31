"""Paneles provisionales del paso 1: textos de vistas, sala y panel inferior."""
import tkinter as tk
from typing import Callable, Optional

from atrium.ui import tema

_CENTRO = {
    "inicio": "Aquí irá la página de inicio",
    "bd": "Aquí irá el editor de consultas",
    "red": "Aquí irá la lista de nodos",
    "ajustes": "Aquí irán los ajustes",
}

_LATERAL = {
    "inicio": "Panel provisional",
    "bd": "Aquí irán las tablas y conexiones",
    "red": "Aquí irá el estado de la red",
    "ajustes": "Panel provisional",
}


def _etiqueta(master, texto: str, fondo: str, color: str, **opciones) -> tk.Label:
    valores = {"font": tema.fuente_ui(), "bd": 0, "highlightthickness": 0}
    valores.update(opciones)
    return tk.Label(master, text=texto, bg=fondo, fg=color, **valores)


def _boton(master, texto: str, comando=None) -> tk.Button:
    return tk.Button(master, text=texto, command=comando, bg=tema.PRIMARIO,
                     fg=tema.BLANCO, bd=0, highlightthickness=0, padx=8, pady=6,
                     font=tema.fuente_ui(), activebackground=tema.ACENTO,
                     activeforeground=tema.BLANCO)


def construir(master, vista: str, al_abrir_carpeta: Optional[Callable[[], None]] = None) -> tk.Frame:
    """Construye el centro provisional de `vista`."""
    marco = tk.Frame(master, bg=tema.FONDO, bd=0, highlightthickness=0)
    texto = _CENTRO.get(vista)
    if texto is not None:
        _etiqueta(marco, texto, tema.FONDO, tema.ATENUADO).pack(expand=True)
    if vista == "inicio":
        _boton(marco, "Abrir carpeta", al_abrir_carpeta).pack(pady=(0, 32))
    return marco


def construir_lateral(master, vista: str) -> tk.Frame:
    """Construye el lateral provisional de `vista`."""
    marco = tk.Frame(master, bg=tema.LATERAL, bd=0, highlightthickness=0)
    _etiqueta(marco, _LATERAL.get(vista, "Panel provisional"), tema.LATERAL,
              tema.ATENUADO, wraplength=220, justify="left").pack(expand=True, padx=8)
    return marco


def construir_nodos(master) -> tk.Frame:
    """Bloque inferior de 120 px del lateral de código."""
    marco = tk.Frame(master, bg=tema.LATERAL, height=120, bd=0, highlightthickness=0)
    marco.pack_propagate(False)
    _etiqueta(marco, "Nodos en red: sin conexión", tema.LATERAL, tema.ATENUADO).pack(
        fill="x", padx=8, pady=8)
    return marco


def construir_sala(master) -> tk.Frame:
    """Panel derecho provisional de la sala."""
    marco = tk.Frame(master, bg=tema.LATERAL, bd=0, highlightthickness=0)
    _etiqueta(marco, "Sala", tema.LATERAL, tema.TEXTO,
              font=(tema.fuente_ui()[0], 12, "bold")).pack(anchor="w", padx=12, pady=(12, 4))
    _etiqueta(marco, "Aquí irá el chat", tema.LATERAL, tema.ATENUADO).pack(
        anchor="w", padx=12, pady=4)
    return marco


def construir_inferior(master) -> tk.Text:
    """Monta las pestañas del panel inferior y devuelve el widget de consola."""
    barra = tk.Frame(master, bg=tema.ELEVADO, bd=0, highlightthickness=0)
    barra.pack(fill="x")
    area = tk.Frame(master, bg=tema.ELEVADO, bd=0, highlightthickness=0)
    area.pack(fill="both", expand=True)
    consola = tk.Text(area, height=4, bg=tema.ELEVADO, fg=tema.TEXTO,
                      font=tema.fuente_codigo(), bd=0, highlightthickness=0,
                      insertbackground=tema.TEXTO, state="disabled")
    provisional = _etiqueta(area, "", tema.ELEVADO, tema.ATENUADO)
    botones = {}  # type: dict

    def seleccionar(nombre: str) -> None:
        for clave, boton in botones.items():
            activo = clave == nombre
            boton.configure(bg=tema.FONDO if activo else tema.ELEVADO,
                            fg=tema.TEXTO if activo else tema.ATENUADO)
        if nombre == "Consola":
            provisional.pack_forget()
            consola.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        else:
            consola.pack_forget()
            provisional.configure(text=nombre)
            provisional.pack(expand=True)

    for nombre in ("Consola", "Problemas", "Sincronización"):
        boton = tk.Button(barra, text=nombre, command=lambda n=nombre: seleccionar(n),
                          bg=tema.ELEVADO, fg=tema.ATENUADO, bd=0,
                          highlightthickness=0, padx=8, pady=4,
                          font=tema.fuente_ui(), activebackground=tema.FONDO,
                          activeforeground=tema.TEXTO)
        boton.pack(side="left", padx=(8, 0), pady=4)
        botones[nombre] = boton

    seleccionar("Consola")
    return consola
