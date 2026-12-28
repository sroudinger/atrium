"""Aplicación Tk de Atrium (T02: editor local)."""
import logging
import os
import queue
import sys
import tkinter as tk
from tkinter import ttk
from typing import Callable, Dict, Optional

from atrium.nucleo import proyecto
from atrium.nucleo import rutas
from atrium.ui import dialogos, editor as editor_ui, tema
from atrium.ui.explorador import Explorador
from atrium.ui.pestanas import Pestanas

MAX_PESTANAS = 10


class App:
    """Ventana principal de Atrium."""

    def __init__(self, datos: str, puerto: int,
                 fabrica_dialogos: Optional[Dict[str, Callable]] = None):
        self.datos = datos
        self.puerto = puerto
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

    def _construir_ui(self) -> None:
        self.root = tk.Tk()
        self.root.title("Atrium")
        self.root.geometry("1200x720")
        self.root.minsize(1024, 600)
        self.root.configure(bg=tema.FONDO)
        tema.aplicar(self.root)
        self.root.protocol("WM_DELETE_WINDOW", self.al_cerrar_ventana)
        self._instalar_report_callback()

        # Barra superior
        barra = tk.Frame(self.root, bg=tema.ELEVADO, height=44)
        barra.pack(fill="x")
        barra.pack_propagate(False)
        tk.Label(barra, text="Atrium", bg=tema.ELEVADO, fg=tema.TEXTO,
                 font=(tema.fuente_ui()[0], 13, "bold")).pack(side="left", padx=12)
        self.lbl_proyecto = tk.Label(barra, text="Sin proyecto", bg=tema.ELEVADO,
                                     fg=tema.ATENUADO, font=tema.fuente_ui())
        self.lbl_proyecto.pack(side="left", padx=12)
        self.lbl_estado_sala = tk.Label(barra, text="Sin conexión", bg=tema.ELEVADO,
                                        fg=tema.ATENUADO, font=tema.fuente_ui())
        self.lbl_estado_sala.pack(side="right", padx=12)

        # Cuerpo principal
        cuerpo = tk.Frame(self.root, bg=tema.FONDO)
        cuerpo.pack(fill="both", expand=True)

        # Barra izquierda de iconos
        iconos = tk.Frame(cuerpo, bg=tema.LATERAL, width=52)
        iconos.pack(side="left", fill="y")
        iconos.pack_propagate(False)
        self._boton_icono(iconos, "Inicio", self._accion_inicio, habilitado=True)
        self._boton_icono(iconos, "Proyecto", self._accion_proyecto, habilitado=True)
        self._boton_icono(iconos, "BD", None, habilitado=False)
        self._boton_icono(iconos, "Red", None, habilitado=False)
        self._boton_icono(iconos, "Historial", None, habilitado=False)
        self._boton_icono(iconos, "Ajustes", None, habilitado=False)

        # Panel izquierdo
        panel_izq = tk.Frame(cuerpo, bg=tema.LATERAL, width=240)
        panel_izq.pack(side="left", fill="y")
        panel_izq.pack_propagate(False)
        btns = tk.Frame(panel_izq, bg=tema.LATERAL)
        btns.pack(fill="x", padx=8, pady=8)
        self.btn_abrir = tk.Button(btns, text="Abrir carpeta", command=self.abrir_carpeta_dialogo,
                                   bg=tema.PRIMARIO, fg=tema.BLANCO, bd=0, padx=8, pady=6,
                                   font=tema.fuente_ui(), activebackground=tema.ACENTO,
                                   activeforeground=tema.BLANCO)
        self.btn_abrir.pack(fill="x")
        self.explorador = Explorador(panel_izq, self.abrir_archivo)
        self.explorador.marco.pack(fill="both", expand=True)

        # Panel derecho plegable (simple)
        self.panel_derecho = tk.Frame(cuerpo, bg=tema.LATERAL, width=270)
        # no se empaqueta por defecto; plegado

        # Centro
        centro = tk.Frame(cuerpo, bg=tema.FONDO)
        centro.pack(side="left", fill="both", expand=True)

        self.pestanas = Pestanas(centro, self._al_cambiar_pestana, self.al_cerrar_pestana)
        self.pestanas.marco.pack(fill="x")

        self.contenedor_editor = tk.Frame(centro, bg=tema.FONDO)
        self.contenedor_editor.pack(fill="both", expand=True)

        self._estado_vacio = tk.Label(self.contenedor_editor,
                                      text="Abre una carpeta y selecciona un archivo para empezar.",
                                      bg=tema.FONDO, fg=tema.ATENUADO, font=tema.fuente_ui())
        self._estado_vacio.pack(expand=True)

        # Panel inferior
        inferior = tk.Frame(centro, bg=tema.ELEVADO, height=120)
        inferior.pack(fill="x")
        inferior.pack_propagate(False)
        cab_inf = tk.Frame(inferior, bg=tema.ELEVADO)
        cab_inf.pack(fill="x")
        tk.Label(cab_inf, text="Consola", bg=tema.ELEVADO, fg=tema.ATENUADO,
                 font=tema.fuente_ui()).pack(side="left", padx=8, pady=4)
        tk.Label(cab_inf, text="Problemas (no disponible)", bg=tema.ELEVADO, fg=tema.ATENUADO,
                 font=tema.fuente_ui()).pack(side="left", padx=8, pady=4)
        self.consola = tk.Text(inferior, height=4, bg=tema.ELEVADO, fg=tema.TEXTO,
                               font=tema.fuente_codigo(), bd=0, highlightthickness=0,
                               state="disabled")
        self.consola.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        # Barra inferior
        barra_inf = tk.Frame(self.root, bg=tema.ELEVADO, height=28)
        barra_inf.pack(fill="x")
        barra_inf.pack_propagate(False)
        self.lbl_conexion = tk.Label(barra_inf, text="Local", bg=tema.ELEVADO, fg=tema.ATENUADO,
                                     font=tema.fuente_ui())
        self.lbl_conexion.pack(side="left", padx=8)
        self.lbl_cursor = tk.Label(barra_inf, text="Línea 1, Col 1", bg=tema.ELEVADO,
                                   fg=tema.ATENUADO, font=tema.fuente_ui())
        self.lbl_cursor.pack(side="right", padx=8)
        self.lbl_mensaje = tk.Label(barra_inf, text="Listo.", bg=tema.ELEVADO,
                                    fg=tema.ATENUADO, font=tema.fuente_ui())
        self.lbl_mensaje.pack(side="left", padx=8)
        self.lbl_autoguardado = tk.Label(barra_inf, text="", bg=tema.ELEVADO,
                                         fg=tema.AVISO, font=tema.fuente_ui())
        self.lbl_autoguardado.pack(side="right", padx=8)

        self._configurar_atajos()
        self._bombeo_activo = True

    def _boton_icono(self, master, texto: str, comando, habilitado: bool) -> None:
        b = tk.Button(master, text=texto, bg=tema.LATERAL, fg=tema.TEXTO if habilitado else tema.ATENUADO,
                      bd=0, padx=4, pady=10, font=tema.fuente_ui(),
                      activebackground=tema.ELEVADO, activeforeground=tema.TEXTO,
                      command=comando if habilitado else None, state="normal" if habilitado else "disabled")
        b.pack(fill="x", padx=4, pady=2)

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

    def _atajo_abrir(self, _evento=None):
        self.abrir_carpeta_dialogo()
        return "break"

    def _atajo_guardar(self, _evento=None):
        self.guardar_actual()
        return "break"

    def _atajo_cerrar(self, _evento=None):
        ruta = self.pestanas.actual()
        if ruta:
            self.al_cerrar_pestana(ruta)
        return "break"

    def _atajo_seleccionar_todo(self, _evento=None):
        ruta = self.pestanas.actual()
        if ruta and ruta in self._editores:
            self._editores[ruta].seleccionar_todo()
        return "break"

    def _ejecutar_atajo_widget(self, tecla: str) -> str:
        if tecla == "o":
            self.abrir_carpeta_dialogo()
        elif tecla == "s":
            self.guardar_actual()
        elif tecla == "a":
            self._atajo_seleccionar_todo()
        elif tecla == "w":
            ruta = self.pestanas.actual()
            if ruta:
                self.al_cerrar_pestana(ruta)
        return "break"

    def _estado(self, texto: str) -> None:
        try:
            self.lbl_mensaje.configure(text=texto)
        except Exception as e:
            logging.debug("Error de interfaz registrado: %s", e)

    def _accion_inicio(self) -> None:
        self._estado("Inicio: abre una carpeta para comenzar.")

    def _accion_proyecto(self) -> None:
        if self.raiz_proyecto:
            self._estado("Proyecto actual: %s" % self.raiz_proyecto)
        else:
            self.abrir_carpeta_dialogo()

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
