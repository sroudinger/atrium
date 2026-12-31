"""Marco visual del paso 1: cabecera, iconos, contexto, disposición y barra de estado."""
import logging
import tkinter as tk
from typing import Callable, Dict, Optional

from atrium.ui import iconos, recursos, tema

VISTAS = ("inicio", "codigo", "bd", "red", "ajustes")
NOMBRES = {
    "inicio": "Inicio",
    "codigo": "Código",
    "bd": "Base de datos",
    "red": "Red",
    "ajustes": "Ajustes",
}
PANELES = ("lateral", "inferior", "sala")
_ANCHO_SALA = 1200


class Marco:
    """Estructura principal y navegación entre vistas y paneles."""

    def __init__(self, root: tk.Tk, al_cambiar_vista: Callable[[str], None]) -> None:
        self.root = root
        self.al_cambiar_vista = al_cambiar_vista
        self._vista = "codigo"
        self._visible = {"lateral": True, "inferior": True,
                         "sala": self._ancho_actual() >= _ANCHO_SALA}
        self._iconos = {}  # type: Dict[str, tk.Canvas]
        self._tooltip = None  # type: Optional[tk.Toplevel]
        self._after_tooltip = None
        self._tooltip_pendiente = None
        self._construir()
        self.root.bind("<Destroy>", self._al_destruir_root, add="+")

    def _ancho_actual(self) -> int:
        try:
            self.root.update_idletasks()
            return int(self.root.winfo_width())
        except Exception as e:
            logging.debug("No se pudo medir el ancho inicial: %s", e)
            return 0

    def _construir(self) -> None:
        root = self.root
        root.grid_rowconfigure(0, minsize=40)
        root.grid_rowconfigure(1, minsize=1)
        root.grid_rowconfigure(2, minsize=32)
        root.grid_rowconfigure(3, minsize=1)
        root.grid_rowconfigure(4, weight=1)
        root.grid_rowconfigure(5, minsize=1)
        root.grid_rowconfigure(6, minsize=24)
        root.grid_columnconfigure(0, weight=1)

        self._cabecera = self._frame(root, bg=tema.ELEVADO)
        self._cabecera.grid(row=0, column=0, sticky="ew")
        self._cabecera.grid_propagate(False)
        self._construir_cabecera()
        self._separador(root, horizontal=True).grid(row=1, column=0, sticky="ew")

        self._contexto = self._frame(root, bg=tema.LATERAL)
        self._contexto.grid(row=2, column=0, sticky="ew")
        self._contexto.grid_propagate(False)
        self._construir_contexto()
        self._separador(root, horizontal=True).grid(row=3, column=0, sticky="ew")

        self.cuerpo = self._frame(root, bg=tema.FONDO)
        self.cuerpo.grid(row=4, column=0, sticky="nsew")
        self._construir_cuerpo()
        self._separador(root, horizontal=True).grid(row=5, column=0, sticky="ew")

        self._barra_estado = self._frame(root, bg=tema.ELEVADO)
        self._barra_estado.grid(row=6, column=0, sticky="ew")
        self._barra_estado.grid_propagate(False)
        self._construir_barra_estado()
        self._aplicar_paneles()

    @staticmethod
    def _frame(master, bg: str, **opciones) -> tk.Frame:
        return tk.Frame(master, bg=bg, bd=0, highlightthickness=0, **opciones)

    @staticmethod
    def _separador(master, horizontal: bool = False) -> tk.Frame:
        return Marco._frame(master, bg=tema.BORDE, height=1, width=1)

    @staticmethod
    def _etiqueta(master, texto: str, bg: str, fg: str, **opciones) -> tk.Label:
        valores = {"font": tema.fuente_ui(), "bd": 0, "highlightthickness": 0}
        valores.update(opciones)
        return tk.Label(master, text=texto, bg=bg, fg=fg, **valores)

    def _construir_cabecera(self) -> None:
        self._icono_cabecera = None
        try:
            ruta = recursos.ruta_recurso("icono_24.png")
            self._icono_cabecera = tk.PhotoImage(master=self.root, file=ruta)
            tk.Label(self._cabecera, image=self._icono_cabecera, bg=tema.ELEVADO,
                     bd=0, highlightthickness=0).pack(side="left", padx=(12, 0), pady=8)
        except tk.TclError:
            logging.warning("No se pudo cargar el icono de cabecera: %s", ruta)
            self._icono_cabecera = None
        except OSError:
            logging.warning("No se pudo leer el icono de cabecera: %s", ruta)
            self._icono_cabecera = None
        self._etiqueta(self._cabecera, "Atrium", tema.ELEVADO, tema.TEXTO,
                       font=(tema.fuente_ui()[0], 13, "bold")).pack(side="left", padx=12)
        self._etiqueta(self._cabecera, "Sin sala", tema.ELEVADO,
                       tema.ATENUADO).pack(side="left", padx=12)
        self.lbl_id = self._etiqueta(self._cabecera, "ID: —", tema.ELEVADO,
                                     tema.ATENUADO)
        self.lbl_id.pack(side="left", padx=12)

        caja_busqueda = tk.Frame(self._cabecera, bg=tema.FONDO,
                                 highlightbackground=tema.BORDE,
                                 highlightcolor=tema.BORDE,
                                 highlightthickness=1, bd=0, width=400, height=26)
        caja_busqueda.pack_propagate(False)
        caja_busqueda.place(x=0, y=0, width=400, height=26)
        self.busqueda = tk.Entry(caja_busqueda, bg=tema.FONDO, fg=tema.ATENUADO,
                                 disabledbackground=tema.FONDO,
                                 disabledforeground=tema.ATENUADO,
                                 font=tema.fuente_ui(), bd=0,
                                 highlightthickness=0, justify="left")
        self.busqueda.insert(0, "Buscar (próximamente)")
        self.busqueda.configure(state="disabled")
        self.busqueda.pack(fill="both", expand=True, padx=8, pady=2)
        self._caja_busqueda = caja_busqueda
        self._cabecera.bind("<Configure>", self._reposicionar_busqueda, add="+")

    def _reposicionar_busqueda(self, _evento=None) -> None:
        if not hasattr(self, "_caja_busqueda") or not self._caja_busqueda.winfo_exists():
            return
        ancho = max(1, self._cabecera.winfo_width())
        alto = max(1, self._cabecera.winfo_height())
        caja_w = 400
        caja_h = 26
        x = (ancho - caja_w) // 2
        # Evitar solaparse con el bloque izquierdo (ID) en ventanas estrechas.
        try:
            izquierdo = self.lbl_id.winfo_x() + self.lbl_id.winfo_width() + 12
        except Exception:
            izquierdo = 0
        if x < izquierdo:
            x = izquierdo
            if x + caja_w > ancho - 12:
                caja_w = max(120, ancho - 12 - x)
        y = (alto - caja_h) // 2
        self._caja_busqueda.place_configure(x=x, y=y, width=caja_w, height=caja_h)

    def _construir_contexto(self) -> None:
        self.lbl_vista = self._etiqueta(self._contexto, NOMBRES[self._vista].upper(),
                                        tema.LATERAL, tema.TEXTO,
                                        font=(tema.fuente_ui()[0], 11, "bold"))
        self.lbl_vista.pack(side="left", padx=12)
        self.lbl_proyecto = self._etiqueta(self._contexto, "Sin proyecto",
                                           tema.LATERAL, tema.ATENUADO)
        self.lbl_proyecto.pack(side="left", padx=12)
        self.boton_chat = tk.Button(self._contexto, text="Ocultar chat",
                                    command=lambda: self.alternar("sala"),
                                    bg=tema.ELEVADO, fg=tema.TEXTO, bd=0,
                                    highlightthickness=0, padx=8, pady=4,
                                    font=tema.fuente_ui(),
                                    activebackground=tema.LATERAL,
                                    activeforeground=tema.TEXTO)
        self.boton_chat.pack(side="right", padx=12)
        self._etiqueta(self._contexto, "Colaboradores: solo tú",
                       tema.LATERAL, tema.ATENUADO).pack(side="right", padx=12)

    def _construir_barra_estado(self) -> None:
        self._etiqueta(self._barra_estado, "Voz: sin conexión", tema.ELEVADO,
                       tema.ATENUADO).pack(side="left", padx=8)
        self.lbl_mensaje = self._etiqueta(self._barra_estado, "Listo.", tema.ELEVADO,
                                          tema.ATENUADO)
        self.lbl_mensaje.pack(side="left", padx=8)
        self.lbl_autoguardado = self._etiqueta(self._barra_estado, "", tema.ELEVADO,
                                               tema.AVISO)
        self.lbl_autoguardado.pack(side="right", padx=8)
        self.lbl_cursor = self._etiqueta(self._barra_estado, "Línea 1, Col 1",
                                         tema.ELEVADO, tema.ATENUADO)
        self.lbl_cursor.pack(side="right", padx=8)
        self._etiqueta(self._barra_estado, "Sin nodos", tema.ELEVADO,
                       tema.ATENUADO).pack(side="right", padx=8)

    def _construir_cuerpo(self) -> None:
        cuerpo = self.cuerpo
        cuerpo.grid_columnconfigure(0, minsize=48)
        cuerpo.grid_columnconfigure(1, minsize=1)
        cuerpo.grid_columnconfigure(2, minsize=240)
        cuerpo.grid_columnconfigure(3, minsize=1)
        cuerpo.grid_columnconfigure(4, weight=1)
        cuerpo.grid_columnconfigure(5, minsize=1)
        cuerpo.grid_columnconfigure(6, minsize=270)
        cuerpo.grid_rowconfigure(0, weight=1)

        barra_iconos = self._frame(cuerpo, bg=tema.LATERAL)
        barra_iconos.grid(row=0, column=0, sticky="nsew")
        self._construir_iconos(barra_iconos)
        self._separador(cuerpo).grid(row=0, column=1, sticky="ns")

        self.lateral = self._frame(cuerpo, bg=tema.LATERAL)
        self._sep_lateral = self._separador(cuerpo)
        self.centro = self._frame(cuerpo, bg=tema.FONDO)
        self.centro.grid(row=0, column=4, sticky="nsew")
        self.centro.grid_rowconfigure(0, weight=1)
        self.centro.grid_rowconfigure(1, minsize=1)
        self.centro.grid_rowconfigure(2, minsize=150)
        self.centro.grid_columnconfigure(0, weight=1)
        self._sep_inferior = self._separador(self.centro, horizontal=True)
        self.inferior = self._frame(self.centro, bg=tema.ELEVADO)
        self._sep_sala = self._separador(cuerpo)
        self.sala = self._frame(cuerpo, bg=tema.LATERAL)

    def _construir_iconos(self, barra: tk.Frame) -> None:
        barra.grid_rowconfigure(0, weight=1)
        barra.grid_rowconfigure(1, minsize=48)
        barra.grid_columnconfigure(0, weight=1)
        arriba = self._frame(barra, bg=tema.LATERAL)
        arriba.grid(row=0, column=0, sticky="n")
        for nombre in ("inicio", "codigo", "bd", "red"):
            self._boton_icono(arriba, nombre).pack(fill="x")
        self._boton_icono(barra, "ajustes").grid(row=1, column=0, sticky="s")
        self._actualizar_iconos()

    def _boton_icono(self, master, nombre: str) -> tk.Canvas:
        lienzo = tk.Canvas(master, width=48, height=48, bg=tema.LATERAL,
                           bd=0, highlightthickness=0, takefocus=1)
        lienzo.create_rectangle(0, 0, 2, 47, fill=tema.ACENTO, outline="",
                                tags=("activo",), state="hidden")
        iconos.dibujar(lienzo, nombre, tema.ATENUADO)
        lienzo.create_rectangle(1, 1, 46, 46, outline=tema.ACENTO, width=1,
                                tags=("foco",), state="hidden")
        lienzo.bind("<Button-1>", lambda _e, n=nombre: self._al_icono(n))
        lienzo.bind("<Return>", lambda _e, n=nombre: self._al_icono(n))
        lienzo.bind("<space>", lambda _e, n=nombre: self._al_icono(n))
        lienzo.bind("<FocusIn>", lambda _e, c=lienzo: c.itemconfigure("foco", state="normal"))
        lienzo.bind("<FocusOut>", lambda _e, c=lienzo: c.itemconfigure("foco", state="hidden"))
        lienzo.bind("<Enter>", lambda _e, n=nombre, c=lienzo: self._programar_tooltip(n, c))
        lienzo.bind("<Leave>", lambda _e: self._ocultar_tooltip())
        lienzo.bind("<ButtonPress>", lambda _e: self._ocultar_tooltip())
        lienzo.bind("<Destroy>", lambda _e: self._ocultar_tooltip())
        self._iconos[nombre] = lienzo
        return lienzo

    def _actualizar_iconos(self) -> None:
        for nombre, lienzo in self._iconos.items():
            activo = nombre == self._vista
            iconos.dibujar(lienzo, nombre, tema.ACENTO if activo else tema.ATENUADO)
            lienzo.itemconfigure("activo", state="normal" if activo else "hidden")

    def _al_icono(self, nombre: str) -> None:
        self._ocultar_tooltip()
        if nombre == self._vista:
            self.alternar("lateral")
        else:
            self.cambiar_vista(nombre)

    def _programar_tooltip(self, nombre: str, lienzo: tk.Canvas) -> None:
        self._cancelar_tooltip()
        self._tooltip_pendiente = (nombre, lienzo)
        try:
            self._after_tooltip = self.root.after(500, self._mostrar_tooltip_pendiente)
        except Exception as e:
            logging.debug("Error al programar tooltip: %s", e)
            self._tooltip_pendiente = None

    def _mostrar_tooltip_pendiente(self) -> None:
        self._after_tooltip = None
        pendiente = getattr(self, "_tooltip_pendiente", None)
        self._tooltip_pendiente = None
        if not pendiente:
            return
        nombre, lienzo = pendiente
        self._mostrar_tooltip(nombre, lienzo)

    def _mostrar_tooltip(self, nombre: str, lienzo: tk.Canvas) -> None:
        try:
            if not lienzo.winfo_exists():
                return
            self._ocultar_tooltip()
            tip = tk.Toplevel(lienzo, bg=tema.ELEVADO, bd=0, highlightthickness=0)
            tip.overrideredirect(True)
            self._etiqueta(tip, NOMBRES[nombre], tema.ELEVADO, tema.TEXTO,
                           padx=6, pady=3).pack()
            x = lienzo.winfo_rootx() + lienzo.winfo_width() + 2
            y = lienzo.winfo_rooty() + max(0, (lienzo.winfo_height() - 24) // 2)
            tip.geometry("+%d+%d" % (x, y))
            self._tooltip = tip
        except Exception as e:
            logging.debug("Error al mostrar tooltip: %s", e)

    def _cancelar_tooltip(self) -> None:
        if self._after_tooltip is not None:
            try:
                self.root.after_cancel(self._after_tooltip)
            except Exception as e:
                logging.debug("Error al cancelar tooltip: %s", e)
            self._after_tooltip = None
        self._tooltip_pendiente = None

    def _ocultar_tooltip(self) -> None:
        self._cancelar_tooltip()
        if self._tooltip is not None:
            try:
                self._tooltip.destroy()
            except Exception as e:
                logging.debug("Error al ocultar tooltip: %s", e)
            self._tooltip = None

    def _al_destruir_root(self, _evento=None) -> None:
        widget = getattr(_evento, "widget", None)
        if widget is not self.root:
            return
        self._ocultar_tooltip()

    def destruir(self) -> None:
        """Cancela recursos pendientes del marco."""
        self._ocultar_tooltip()

    def cambiar_vista(self, nombre: str) -> None:
        if nombre not in VISTAS:
            raise ValueError("Vista no válida: %s" % nombre)
        self._vista = nombre
        self._visible["lateral"] = True
        self.lbl_vista.configure(text=NOMBRES[nombre].upper())
        self._actualizar_iconos()
        self._aplicar_paneles()
        self.al_cambiar_vista(nombre)

    def vista_actual(self) -> str:
        return self._vista

    def alternar(self, panel: str) -> None:
        if panel not in PANELES:
            raise ValueError("Panel no válido: %s" % panel)
        self._visible[panel] = not self._visible[panel]
        self._aplicar_paneles()

    def visible(self, panel: str) -> bool:
        if panel not in PANELES:
            raise ValueError("Panel no válido: %s" % panel)
        return self._visible[panel]

    def estado_paneles(self) -> dict:
        return dict(self._visible)

    def _aplicar_paneles(self) -> None:
        if self._visible["lateral"]:
            self.lateral.grid(row=0, column=2, sticky="nsew")
            self._sep_lateral.grid(row=0, column=3, sticky="ns")
        else:
            self.lateral.grid_remove()
            self._sep_lateral.grid_remove()
        if self._visible["inferior"] and self._vista == "codigo":
            self._sep_inferior.grid(row=1, column=0, sticky="ew")
            self.inferior.grid(row=2, column=0, sticky="nsew")
        else:
            self._sep_inferior.grid_remove()
            self.inferior.grid_remove()
        if self._visible["sala"]:
            self._sep_sala.grid(row=0, column=5, sticky="ns")
            self.sala.grid(row=0, column=6, sticky="nsew")
            self.boton_chat.configure(text="Ocultar chat")
        else:
            self._sep_sala.grid_remove()
            self.sala.grid_remove()
            self.boton_chat.configure(text="Mostrar chat")
