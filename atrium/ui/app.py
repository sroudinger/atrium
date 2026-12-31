"""Aplicación Tk de Atrium (T02: editor local)."""
import logging
import os
import queue
import sys
import tkinter as tk
from typing import Callable, Dict, Optional

from atrium.nucleo import config
from atrium.nucleo import proyecto
from atrium.nucleo import rutas
from atrium.ui import dialogos, editor as editor_ui, paneles, recursos, tema
from atrium.ui.explorador import Explorador
from atrium.ui.marco import Marco
from atrium.ui.pestanas import Pestanas

MAX_PESTANAS = 10


class App:
    """Ventana principal de Atrium."""

    def __init__(self, datos: str, puerto: int,
                 fabrica_dialogos: Optional[Dict[str, Callable]] = None,
                 ancho_inicial: Optional[int] = None):
        self.datos = datos
        self.puerto = puerto
        self.ancho_inicial = ancho_inicial
        self.raiz_proyecto = None  # type: Optional[str]
        self._dialogos = fabrica_dialogos or {}
        self._entrada = queue.Queue()
        self._after_bombeo = None
        self._bombeo_activo = False
        self._after_guardado = {}  # type: Dict[str, str]
        self._deadline_guardado = {}  # type: Dict[str, float]
        self._autoguardado_pausado = set()
        self._dialogo_guardado_activo = False
        self._editores = {}  # type: Dict[str, editor_ui.EditorArchivo]
        self._cerrando = False
        self.root = None  # type: Optional[tk.Tk]
        self._ui = {"lateral": True, "inferior": True, "sala": None}
        self._sala_explicita = False

    # --- diálogos (inyectables) ---
    def _dlg(self, nombre: str, por_defecto):
        return self._dialogos.get(nombre, por_defecto)

    def _mostrar_error(self, titulo: str, mensaje: str) -> None:
        self._dlg("mostrar_error", dialogos.mostrar_error)(self.root, titulo, mensaje)

    def _mostrar_info(self, titulo: str, mensaje: str) -> None:
        self._dlg("mostrar_info", dialogos.mostrar_info)(self.root, titulo, mensaje)

    def _mostrar_aviso(self, titulo: str, mensaje: str) -> None:
        self._dlg("mostrar_aviso", dialogos.mostrar_aviso)(self.root, titulo, mensaje)

    def _pedir_carpeta(self) -> Optional[str]:
        return self._dlg("pedir_carpeta", dialogos.pedir_carpeta)(self.root, self.raiz_proyecto)

    def _conflicto_externo(self, nombre: str, borrado: bool = False) -> str:
        return self._dlg("conflicto_externo", dialogos.conflicto_externo)(self.root, nombre, borrado=borrado)

    def _fallo_guardado(self, nombre: str, detalle: str,
                        permitir_descartar: bool = False) -> str:
        return self._dlg("fallo_guardado", dialogos.fallo_guardado)(
            self.root, nombre, detalle, permitir_descartar=permitir_descartar)

    def ejecutar(self) -> int:
        try:
            self._construir_ui()
        except Exception:
            logging.exception("No se pudo iniciar la interfaz")
            self._reportar_error_arranque("No se pudo iniciar Atrium. Revisa el registro para más detalles.")
            return 1
        try:
            self._bombear()
            self.root.mainloop()
            return 0
        except Exception:
            logging.exception("Error durante la ejecución de Atrium")
            self._reportar_error_arranque("Ocurrió un error al ejecutar Atrium. Revisa el registro.")
            return 1

    def _reportar_error_arranque(self, mensaje: str) -> None:
        try:
            if self.root is not None:
                dialogos.mostrar_error(self.root, "Error al iniciar", mensaje)
                return
        except Exception as e:
            logging.debug("Error de interfaz registrado: %s", e)
        # Sin pantalla: intentar messagebox simple si hay Tk utilizable.
        try:
            r = tk.Tk()
            r.withdraw()
            from tkinter import messagebox
            messagebox.showerror("Error al iniciar", mensaje)
            r.destroy()
        except Exception:
            logging.error("%s", mensaje)

    def _cargar_ui(self) -> dict:
        ruta = os.path.join(self.datos, "config.json")
        datos = config.cargar_json(ruta, {})
        if not isinstance(datos, dict):
            datos = {}
        ui = datos.get("ui")
        if not isinstance(ui, dict):
            ui = {}
        lateral = ui.get("lateral")
        inferior = ui.get("inferior")
        sala = ui.get("sala")
        return {
            "lateral": lateral if isinstance(lateral, bool) else True,
            "inferior": inferior if isinstance(inferior, bool) else True,
            "sala": sala if (sala is None or isinstance(sala, bool)) else None,
        }

    def _guardar_ui(self) -> None:
        ruta = os.path.join(self.datos, "config.json")
        try:
            datos = config.cargar_json(ruta, {})
            if not isinstance(datos, dict):
                datos = {}
            estado = self.marco.estado_paneles()
            datos["ui"] = {
                "lateral": bool(estado["lateral"]),
                "inferior": bool(estado["inferior"]),
                "sala": bool(estado["sala"]) if self._sala_explicita else None,
            }
            config.guardar_json(ruta, datos)
        except Exception:
            logging.warning("No se pudo guardar el estado de la interfaz")

    def _tamano_inicial(self) -> tuple:
        if self.ancho_inicial is not None:
            ancho = int(self.ancho_inicial)
        else:
            try:
                ancho = min(1200, int(self.root.winfo_screenwidth()))
            except Exception:
                ancho = 1200
        try:
            alto = min(720, int(self.root.winfo_screenheight()) - 80)
        except Exception:
            alto = 720
        if alto < 600:
            alto = 600
        return ancho, alto

    def _construir_ui(self) -> None:
        self.root = tk.Tk()
        self.root.title("Atrium")
        ancho, alto = self._tamano_inicial()
        self.root.geometry("%dx%d" % (ancho, alto))
        self.root.minsize(1024, 600)
        self.root.configure(bg=tema.FONDO)
        tema.aplicar(self.root)
        recursos.aplicar_icono(self.root)
        self.root.protocol("WM_DELETE_WINDOW", self.al_cerrar_ventana)
        self._instalar_report_callback()

        self._ui = self._cargar_ui()
        self._sala_explicita = self._ui["sala"] is not None

        self.marco = Marco(self.root, self._al_cambiar_vista)
        self._envolver_alternar()
        # Aplicar estado persistido.
        self.marco._visible["lateral"] = self._ui["lateral"]
        self.marco._visible["inferior"] = self._ui["inferior"]
        if self._ui["sala"] is not None:
            self.marco._visible["sala"] = self._ui["sala"]
        self.marco._aplicar_paneles()

        # Referencias que espera el resto de App y las pruebas.
        self.lbl_proyecto = self.marco.lbl_proyecto
        self.lbl_mensaje = self.marco.lbl_mensaje
        self.lbl_autoguardado = self.marco.lbl_autoguardado
        self.lbl_cursor = self.marco.lbl_cursor

        self._construir_lateral()
        self._construir_centro()
        self._construir_sala()

        self._mostrar_vista("codigo")
        self._configurar_atajos()
        self._bombeo_activo = True

    def _envolver_alternar(self) -> None:
        original = self.marco.alternar

        def alternar(panel):
            original(panel)
            if panel == "sala":
                self._sala_explicita = True
            self._guardar_ui()

        self.marco.alternar = alternar

    def _frame(self, master, bg: str) -> tk.Frame:
        return tk.Frame(master, bg=bg, bd=0, highlightthickness=0)

    def _construir_lateral(self) -> None:
        self.marco.lateral.grid_rowconfigure(0, weight=1)
        self.marco.lateral.grid_columnconfigure(0, weight=1)

        self._laterales = {}  # type: Dict[str, tk.Frame]

        # Código: abrir carpeta + explorador + nodos.
        lat_codigo = self._frame(self.marco.lateral, tema.LATERAL)
        lat_codigo.grid_rowconfigure(1, weight=1)
        lat_codigo.grid_columnconfigure(0, weight=1)
        btns = self._frame(lat_codigo, tema.LATERAL)
        btns.grid(row=0, column=0, sticky="ew", padx=8, pady=8)
        self.btn_abrir = tk.Button(btns, text="Abrir carpeta",
                                   command=self.abrir_carpeta_dialogo,
                                   bg=tema.PRIMARIO, fg=tema.BLANCO, bd=0,
                                   highlightthickness=0, padx=8, pady=6,
                                   font=tema.fuente_ui(),
                                   activebackground=tema.ACENTO,
                                   activeforeground=tema.BLANCO)
        self.btn_abrir.pack(fill="x")
        self.explorador = Explorador(lat_codigo, self.abrir_archivo)
        self.explorador.marco.grid(row=1, column=0, sticky="nsew")
        nodos = paneles.construir_nodos(lat_codigo)
        nodos.grid(row=2, column=0, sticky="ew")
        self._laterales["codigo"] = lat_codigo

        for vista in ("inicio", "bd", "red", "ajustes"):
            self._laterales[vista] = paneles.construir_lateral(self.marco.lateral, vista)

    def _construir_centro(self) -> None:
        self.marco.centro.grid_rowconfigure(0, weight=1)
        self.marco.centro.grid_columnconfigure(0, weight=1)
        self._centros = {}  # type: Dict[str, tk.Frame]

        # Vista código.
        centro_codigo = self._frame(self.marco.centro, tema.FONDO)
        centro_codigo.grid_rowconfigure(1, weight=1)
        centro_codigo.grid_columnconfigure(0, weight=1)
        self.pestanas = Pestanas(centro_codigo, self._al_cambiar_pestana, self.al_cerrar_pestana)
        self.pestanas.marco.grid(row=0, column=0, sticky="ew")
        self.contenedor_editor = self._frame(centro_codigo, tema.FONDO)
        self.contenedor_editor.grid(row=1, column=0, sticky="nsew")
        self._estado_vacio = tk.Label(self.contenedor_editor,
                                      text="Abre una carpeta y selecciona un archivo para empezar.",
                                      bg=tema.FONDO, fg=tema.ATENUADO, font=tema.fuente_ui(),
                                      bd=0, highlightthickness=0)
        self._estado_vacio.pack(expand=True)
        self._centros["codigo"] = centro_codigo

        for vista in ("inicio", "bd", "red", "ajustes"):
            self._centros[vista] = paneles.construir(self.marco.centro, vista,
                                                     al_abrir_carpeta=self.abrir_carpeta_dialogo)

        # Consola en el panel inferior del marco.
        self.consola = paneles.construir_inferior(self.marco.inferior)

    def _construir_sala(self) -> None:
        sala = paneles.construir_sala(self.marco.sala)
        sala.pack(fill="both", expand=True)

    def _mostrar_vista(self, nombre: str) -> None:
        for vista, marco in self._laterales.items():
            if vista == nombre:
                marco.grid(row=0, column=0, sticky="nsew")
            else:
                marco.grid_remove()
        for vista, marco in self._centros.items():
            if vista == nombre:
                marco.grid(row=0, column=0, sticky="nsew")
            else:
                marco.grid_remove()

    def _al_cambiar_vista(self, nombre: str) -> None:
        self._mostrar_vista(nombre)

    def _instalar_report_callback(self) -> None:
        def report(exc, val, tb):
            logging.exception("Error de interfaz", exc_info=(exc, val, tb))
            try:
                self._estado("Ocurrió un error. Revisa el registro.")
            except Exception as e:
                logging.debug("Error de interfaz registrado: %s", e)
        try:
            self.root.report_callback_exception = report
        except Exception as e:
            logging.debug("Error de interfaz registrado: %s", e)

    def _configurar_atajos(self) -> None:
        self.root.bind_all("<Control-o>", self._atajo_abrir)
        self.root.bind_all("<Control-O>", self._atajo_abrir)
        self.root.bind_all("<Control-s>", self._atajo_guardar)
        self.root.bind_all("<Control-S>", self._atajo_guardar)
        self.root.bind_all("<Control-w>", self._atajo_cerrar)
        self.root.bind_all("<Control-W>", self._atajo_cerrar)
        self.root.bind_all("<Control-a>", self._atajo_seleccionar_todo)
        self.root.bind_all("<Control-A>", self._atajo_seleccionar_todo)
        self.root.bind_all("<Control-b>", self._atajo_lateral)
        self.root.bind_all("<Control-B>", self._atajo_lateral)
        self.root.bind_all("<Control-j>", self._atajo_inferior)
        self.root.bind_all("<Control-J>", self._atajo_inferior)

    def _atajo_abrir(self, _evento=None):
        self.abrir_carpeta_dialogo()
        return "break"

    def _atajo_guardar(self, _evento=None):
        self.guardar_actual()
        return "break"

    def _atajo_cerrar(self, _evento=None):
        if self.marco.vista_actual() != "codigo":
            return "break"
        ruta = self.pestanas.actual()
        if ruta:
            self.al_cerrar_pestana(ruta)
        return "break"

    def _atajo_seleccionar_todo(self, _evento=None):
        if self.marco.vista_actual() != "codigo":
            return "break"
        ruta = self.pestanas.actual()
        if ruta and ruta in self._editores:
            self._editores[ruta].seleccionar_todo()
        return "break"

    def _atajo_lateral(self, _evento=None):
        self.marco.alternar("lateral")
        return "break"

    def _atajo_inferior(self, _evento=None):
        if self.marco.vista_actual() != "codigo":
            return "break"
        self.marco.alternar("inferior")
        return "break"

    def _ejecutar_atajo_widget(self, tecla: str) -> str:
        if tecla == "o":
            self.abrir_carpeta_dialogo()
        elif tecla == "s":
            self.guardar_actual()
        elif tecla == "a":
            if self.marco.vista_actual() == "codigo":
                self._atajo_seleccionar_todo()
        elif tecla == "w":
            if self.marco.vista_actual() == "codigo":
                ruta = self.pestanas.actual()
                if ruta:
                    self.al_cerrar_pestana(ruta)
        elif tecla == "b":
            self.marco.alternar("lateral")
        elif tecla == "j":
            if self.marco.vista_actual() == "codigo":
                self.marco.alternar("inferior")
        return "break"

    def _estado(self, texto: str) -> None:
        try:
            self.lbl_mensaje.configure(text=texto)
        except Exception as e:
            logging.debug("Error de interfaz registrado: %s", e)

    def _log_consola(self, mensaje: str) -> None:
        try:
            self.consola.configure(state="normal")
            self.consola.insert("end", mensaje + "\n")
            self.consola.see("end")
            self.consola.configure(state="disabled")
        except Exception as e:
            logging.debug("Error de interfaz registrado: %s", e)

    def abrir_carpeta_dialogo(self) -> None:
        ruta = self._pedir_carpeta()
        if not ruta:
            return
        self.abrir_carpeta(ruta)

    def abrir_carpeta(self, ruta: str) -> bool:
        try:
            validada = proyecto.validar_carpeta_proyecto(ruta, self.datos)
        except Exception as e:
            logging.warning("Carpeta de proyecto rechazada: %s", e)
            self._mostrar_error("No se puede abrir la carpeta", str(e))
            self._estado("No se abrió la carpeta.")
            return False
        # Cargar el árbol ANTES de cerrar pestañas; si falla, no cambia nada.
        self._estado("Cargando...")
        try:
            self.explorador.estado.configure(text="Cargando...")
            self.root.update_idletasks()
        except Exception as e:
            logging.debug("Error de interfaz registrado: %s", e)
        try:
            entradas = proyecto.listar_arbol(validada)
        except Exception:
            logging.exception("No se pudo cargar el proyecto")
            self._mostrar_error("No se pudo abrir la carpeta", "No se pudo cargar la carpeta seleccionada.")
            self._estado("Error al cargar la carpeta.")
            return False
        # Cambiar de proyecto: cerrar pestañas con reglas de guardado.
        anterior = self.raiz_proyecto
        if anterior and os.path.realpath(anterior) != os.path.realpath(validada):
            if not self._cerrar_todas_las_pestanas():
                self._estado("Cambio de carpeta cancelado.")
                return False
        elif anterior is None and self._editores:
            if not self._cerrar_todas_las_pestanas():
                return False
        try:
            self.explorador.mostrar(validada, entradas=entradas)
        except Exception:
            logging.exception("No se pudo mostrar el árbol del proyecto")
            try:
                if anterior:
                    self.explorador.mostrar(anterior)
                else:
                    self.explorador.vaciar()
            except Exception as e:
                logging.debug("Error de interfaz registrado: %s", e)
            self._mostrar_error("No se pudo abrir la carpeta", "No se pudo cargar la carpeta seleccionada.")
            self._estado("Error al cargar la carpeta.")
            return False
        self.raiz_proyecto = validada
        self.lbl_proyecto.configure(text=os.path.basename(validada))
        self._estado("Carpeta abierta.")
        if self.marco.vista_actual() != "codigo":
            self.marco.cambiar_vista("codigo")
        return True

    def _cerrar_todas_las_pestanas(self) -> bool:
        for ruta in list(self.pestanas.lista()):
            if not self._cerrar_pestana_confirmando(ruta):
                return False
        return True

    def _al_cambiar_pestana(self, ruta_rel: Optional[str]) -> None:
        for ruta, ed in self._editores.items():
            if ruta == ruta_rel:
                ed.marco.pack(fill="both", expand=True)
                ed.foco()
                ed.numeros.programar()
                self._actualizar_cursor()
            else:
                ed.marco.pack_forget()
        if ruta_rel is None:
            if not self._editores:
                self._estado_vacio.pack(expand=True)
            self.lbl_cursor.configure(text="Línea 1, Col 1")
        else:
            self._estado_vacio.pack_forget()
        self._actualizar_titulo()

    def _actualizar_titulo(self) -> None:
        ruta = self.pestanas.actual()
        if not ruta:
            self.root.title("Atrium")
            return
        ed = self._editores.get(ruta)
        marca = "* " if ed and ed.sucio else ""
        self.root.title("%s%s - Atrium" % (marca, os.path.basename(ruta)))

    def _actualizar_cursor(self) -> None:
        ruta = self.pestanas.actual()
        if not ruta or ruta not in self._editores:
            self.lbl_cursor.configure(text="Línea 1, Col 1")
            return
        linea, col = self._editores[ruta].posicion_cursor()
        self.lbl_cursor.configure(text="Línea %d, Col %d" % (linea, col))

    def abrir_archivo(self, ruta_rel: str) -> None:
        if not self.raiz_proyecto:
            self._mostrar_error("Sin proyecto", "Primero abre una carpeta de proyecto.")
            return
        if self.marco.vista_actual() != "codigo":
            self.marco.cambiar_vista("codigo")
        if self.pestanas.tiene(ruta_rel):
            self.pestanas.seleccionar(ruta_rel)
            return
        if len(self.pestanas.lista()) >= MAX_PESTANAS:
            self._mostrar_error("Demasiadas pestañas",
                                "Ya hay 10 archivos abiertos. Cierra una pestaña antes de abrir otro.")
            self._estado("No se abrió el archivo: límite de pestañas.")
            return
        self._estado("Cargando...")
        try:
            self.root.update_idletasks()
        except Exception as e:
            logging.debug("Error de interfaz registrado: %s", e)
        try:
            archivo = proyecto.leer_archivo(self.raiz_proyecto, ruta_rel)
        except Exception as e:
            logging.exception("No se pudo abrir el archivo %s", ruta_rel)
            self._mostrar_error("No se pudo abrir el archivo", str(e))
            self._estado("No se pudo abrir el archivo.")
            return
        ed = editor_ui.EditorArchivo(self.contenedor_editor, archivo,
                                     al_cambiar_estado=self._al_editor_cambio,
                                     restringido=False,
                                     al_atajo=self._ejecutar_atajo_widget)
        self._editores[ruta_rel] = ed
        self._estado_vacio.pack_forget()
        self.pestanas.abrir(ruta_rel, os.path.basename(ruta_rel))
        self.pestanas.seleccionar(ruta_rel)
        self._estado("Abierto: %s" % ruta_rel)
        self._log_consola("Abierto: %s" % ruta_rel)

    def _al_editor_cambio(self, ruta_rel: str) -> None:
        ed = self._editores.get(ruta_rel)
        if not ed:
            return
        self.pestanas.marcar_sucia(ruta_rel, ed.sucio)
        self._actualizar_titulo()
        self._actualizar_cursor()
        if ed.sucio and ed.puede_guardar():
            self._programar_guardado(ruta_rel)
        else:
            self._cancelar_guardado(ruta_rel)

    def _pausar_autoguardado(self, ruta_rel: str) -> None:
        self._autoguardado_pausado.add(ruta_rel)
        self._cancelar_guardado(ruta_rel)
        self._actualizar_autoguardado()

    def _actualizar_autoguardado(self) -> None:
        try:
            texto = "Autoguardado pausado" if self._autoguardado_pausado else ""
            self.lbl_autoguardado.configure(text=texto)
        except Exception as e:
            logging.debug("Error de interfaz registrado: %s", e)

    def _con_dialogo_guardado(self, funcion):
        self._dialogo_guardado_activo = True
        try:
            return funcion()
        finally:
            self._dialogo_guardado_activo = False

    def _programar_guardado(self, ruta_rel: str) -> None:
        if ruta_rel in self._autoguardado_pausado or self._dialogo_guardado_activo:
            return
        ahora = self._ahora_ms()
        if ruta_rel not in self._deadline_guardado:
            self._deadline_guardado[ruta_rel] = ahora + 5000
        restante_max = self._deadline_guardado[ruta_rel] - ahora
        espera = min(1000, max(1, restante_max))
        if ruta_rel in self._after_guardado:
            try:
                self.root.after_cancel(self._after_guardado[ruta_rel])
            except Exception as e:
                logging.debug("Error de interfaz registrado: %s", e)
        self._after_guardado[ruta_rel] = self.root.after(int(espera), lambda r=ruta_rel: self._guardar_programado(r))

    def _ahora_ms(self) -> int:
        try:
            return int(self.root.tk.call("clock", "milliseconds"))
        except Exception:
            import time
            return int(time.time() * 1000)

    def _cancelar_guardado(self, ruta_rel: str) -> None:
        ident = self._after_guardado.pop(ruta_rel, None)
        if ident is not None:
            try:
                self.root.after_cancel(ident)
            except Exception as e:
                logging.debug("Error de interfaz registrado: %s", e)
        self._deadline_guardado.pop(ruta_rel, None)

    def _guardar_programado(self, ruta_rel: str) -> None:
        self._after_guardado.pop(ruta_rel, None)
        self._deadline_guardado.pop(ruta_rel, None)
        ed = self._editores.get(ruta_rel)
        if not ed or not ed.sucio:
            return
        # Si seguimos dentro de ventana por escritura continua, respetar máximo 5 s.
        # El deadline ya se cumplió o se programó al vencer.
        ok = self.guardar_editor(ruta_rel, interactivo=False)
        if not ok and ed.sucio:
            # Si falló por conflicto externo en modo no interactivo, no insistir en bucle.
            # Si falló por otro error, dejará sucio y el usuario puede reintentar.
            pass

    def guardar_actual(self) -> bool:
        ruta = self.pestanas.actual()
        if not ruta:
            self._estado("No hay archivo abierto para guardar.")
            return False
        return self.guardar_editor(ruta, interactivo=True)

    def guardar_editor(self, ruta_rel: str, interactivo: bool = True,
                       al_cerrar: bool = False) -> bool:
        ed = self._editores.get(ruta_rel)
        if not ed or not ed.puede_guardar():
            if interactivo:
                self._estado("Este archivo no se puede guardar.")
            return False
        if not ed.sucio:
            if interactivo:
                self._estado("No hay cambios para guardar.")
            return True
        if not self.raiz_proyecto:
            return False
        if self._dialogo_guardado_activo:
            # Nunca dos diálogos de guardado a la vez (p. ej. dos autoguardados).
            if not interactivo:
                self._pausar_autoguardado(ruta_rel)
            return False

        def _guardado_exitoso(resultado):
            ed.marcar_limpio(mtime_ns=resultado["mtime_ns"], tamano=resultado["tamano"])
            self._cancelar_guardado(ruta_rel)
            self._autoguardado_pausado.discard(ruta_rel)
            self._actualizar_autoguardado()
            self.pestanas.marcar_sucia(ruta_rel, False)
            self._actualizar_titulo()
            self._estado("Guardado: %s" % ruta_rel)
            return True

        def _preguntar_conflicto(borrado=False):
            return self._con_dialogo_guardado(
                lambda: self._conflicto_externo(os.path.basename(ruta_rel), borrado=borrado))

        def _mostrar_fallo(titulo, detalle):
            return self._con_dialogo_guardado(
                lambda: self._mostrar_error(titulo, detalle))

        while True:
            try:
                resultado = proyecto.guardar_archivo(
                    self.raiz_proyecto, ruta_rel, ed.texto_actual(), ed.bom, ed.eol,
                    ed.mtime_ns, ed.tamano, permisos=ed.permisos, forzar=False)
                return _guardado_exitoso(resultado)
            except proyecto.ConflictoExterno as conflicto:
                opcion = _preguntar_conflicto(conflicto.borrado)
                if opcion == "cancelar":
                    self._pausar_autoguardado(ruta_rel)
                    self._estado("Guardado cancelado.")
                    return False
                if opcion == "disco":
                    try:
                        archivo = proyecto.leer_archivo(self.raiz_proyecto, ruta_rel)
                        ed.aplicar_recarga(archivo)
                        self.pestanas.marcar_sucia(ruta_rel, False)
                        self._cancelar_guardado(ruta_rel)
                        self._autoguardado_pausado.discard(ruta_rel)
                        self._actualizar_autoguardado()
                        self._actualizar_titulo()
                        self._refrescar_editor_actual(ruta_rel)
                        self._con_dialogo_guardado(lambda: self._mostrar_aviso(
                            "Cambios descartados",
                            "Se descartaron los cambios locales y se recargó el archivo del disco."))
                        self._estado("Se recargó el archivo del disco.")
                    except Exception as e:
                        logging.exception("No se pudo recargar el archivo %s", ruta_rel)
                        _mostrar_fallo("No se pudo recargar", str(e))
                    return False
                if opcion == "mio":
                    # Comprobar otra vez el mtime o la existencia antes de sobrescribir.
                    try:
                        ruta_abs = rutas.resolver(self.raiz_proyecto, ruta_rel)
                        if not os.path.exists(ruta_abs):
                            if not conflicto.borrado:
                                opcion_borrado = _preguntar_conflicto(borrado=True)
                                if opcion_borrado != "mio":
                                    self._pausar_autoguardado(ruta_rel)
                                    self._estado("Guardado cancelado.")
                                    return False
                        else:
                            if conflicto.borrado:
                                # Reapareció mientras se decidía: reevaluar el conflicto.
                                continue
                            st = os.stat(ruta_abs)
                            # Si cambió otra vez (mtime o tamaño distintos a los del conflicto), volver a preguntar.
                            if conflicto.mtime_ns_actual is not None and (
                                    st.st_mtime_ns != conflicto.mtime_ns_actual or
                                    (conflicto.tamano_actual is not None and st.st_size != conflicto.tamano_actual)):
                                continue
                        resultado = proyecto.guardar_archivo(
                            self.raiz_proyecto, ruta_rel, ed.texto_actual(), ed.bom, ed.eol,
                            ed.mtime_ns, ed.tamano, permisos=ed.permisos, forzar=True)
                        return _guardado_exitoso(resultado)
                    except Exception as e:
                        logging.exception("No se pudo guardar el archivo %s", ruta_rel)
                        self._pausar_autoguardado(ruta_rel)
                        _mostrar_fallo("No se pudo guardar", str(e))
                        return False
            except Exception as e:
                logging.exception("No se pudo guardar el archivo %s", ruta_rel)
                if not interactivo:
                    self._pausar_autoguardado(ruta_rel)
                    self._estado("No se pudo guardar: %s" % ruta_rel)
                    _mostrar_fallo("No se pudo guardar", str(e))
                    return False
                opcion = self._con_dialogo_guardado(
                    lambda: self._fallo_guardado(os.path.basename(ruta_rel), str(e),
                                                 permitir_descartar=al_cerrar))
                if opcion == "reintentar":
                    continue
                if opcion == "descartar" and al_cerrar:
                    ed.sucio = False
                    self._cancelar_guardado(ruta_rel)
                    self._autoguardado_pausado.discard(ruta_rel)
                    self._actualizar_autoguardado()
                    self.pestanas.marcar_sucia(ruta_rel, False)
                    self._actualizar_titulo()
                    self._estado("Cambios descartados: %s" % ruta_rel)
                    return True
                self._pausar_autoguardado(ruta_rel)
                self._estado("Guardado cancelado.")
                return False

    def _refrescar_editor_actual(self, ruta_rel: str) -> None:
        ed = self._editores.get(ruta_rel)
        if not ed:
            return
        # Si el editor fue reconstruido, hay que reemplazar el widget en la pestaña actual.
        actual = self.pestanas.actual()
        if actual == ruta_rel:
            for ruta, otro in self._editores.items():
                if ruta == ruta_rel:
                    otro.marco.pack(fill="both", expand=True)
                else:
                    otro.marco.pack_forget()
            ed.foco()

    def al_cerrar_pestana(self, ruta_rel: str) -> None:
        self._cerrar_pestana_confirmando(ruta_rel)

    def _cerrar_pestana_confirmando(self, ruta_rel: str) -> bool:
        ed = self._editores.get(ruta_rel)
        if not ed:
            self.pestanas.cerrar(ruta_rel)
            return True
        if ed.sucio and ed.puede_guardar():
            if not self.guardar_editor(ruta_rel, interactivo=True, al_cerrar=True):
                return False
        self._cancelar_guardado(ruta_rel)
        ed.destruir()
        ed.marco.destroy()
        del self._editores[ruta_rel]
        self.pestanas.cerrar(ruta_rel)
        if not self._editores:
            self._estado_vacio.pack(expand=True)
        self._actualizar_titulo()
        self._estado("Pestaña cerrada.")
        return True

    def al_cerrar_ventana(self) -> None:
        if self._cerrando:
            return
        self._cerrando = True
        try:
            for ruta in list(self.pestanas.lista()):
                if not self._cerrar_pestana_confirmando(ruta):
                    self._cerrando = False
                    return
            self._cancelar_bombeo()
            for ruta in list(self._after_guardado.keys()):
                self._cancelar_guardado(ruta)
            try:
                self.root.destroy()
            except Exception as e:
                logging.debug("Error de interfaz registrado: %s", e)
        except Exception:
            self._cerrando = False
            logging.exception("Error al cerrar la ventana")

    def _cancelar_bombeo(self) -> None:
        self._bombeo_activo = False
        if self._after_bombeo is not None:
            try:
                self.root.after_cancel(self._after_bombeo)
            except Exception as e:
                logging.debug("Error de interfaz registrado: %s", e)
            self._after_bombeo = None

    def _hay_sala_o_conexion(self) -> bool:
        # T02: sin red/sala; queda la infraestructura.
        return False

    def _bombear(self) -> None:
        pendiente = False
        try:
            inicio = self._ahora_ms()
            procesados = 0
            while True:
                if self._ahora_ms() - inicio >= 10:
                    pendiente = True
                    break
                try:
                    evento = self._entrada.get_nowait()
                except queue.Empty:
                    break
                self._procesar_evento(evento)
                procesados += 1
                if procesados >= 200:
                    pendiente = not self._entrada.empty()
                    break
            pendiente = pendiente or (not self._entrada.empty())
        except Exception:
            logging.exception("Error al procesar eventos de la cola")
            pendiente = not self._entrada.empty()
        finally:
            if self.root is not None and self._bombeo_activo:
                if pendiente:
                    espera = 1
                elif self._hay_sala_o_conexion():
                    espera = 15
                else:
                    espera = 100
                try:
                    self._after_bombeo = self.root.after(espera, self._bombear)
                except Exception:
                    self._after_bombeo = None

    def _procesar_evento(self, evento) -> None:
        # Infraestructura para T03+; en T02 no se esperan eventos.
        logging.debug("Evento ignorado: %r", evento)


def ejecutar(datos: str, puerto: int) -> int:
    """Punto de entrada de la UI."""
    app = App(datos, puerto)
    try:
        return app.ejecutar()
    except Exception:
        logging.exception("No se pudo iniciar Atrium")
        try:
            r = tk.Tk()
            r.withdraw()
            from tkinter import messagebox
            messagebox.showerror("Error al iniciar", "No se pudo iniciar Atrium. Revisa el registro.")
            r.destroy()
        except Exception:
            logging.error("No se pudo iniciar Atrium y no hay pantalla disponible")
        return 1
