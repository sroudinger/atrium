"""Tema visual de Atrium."""
import logging
import sys

try:
    from scripts.contraste import FONDOS, TEXTOS
except Exception:
    FONDOS = ("#101820", "#141D27", "#1B2632")
    TEXTOS = {"texto": "#E5E7EB", "atenuado": "#9AA4B2", "acento": "#38BDF8",
              "ok": "#4EC9B0", "aviso": "#F59E0B", "error": "#F87171"}

FONDO = "#101820"
LATERAL = "#141D27"
ELEVADO = "#1B2632"
BORDE = "#2B3A4A"
PRIMARIO = "#0070BB"
ACENTO = TEXTOS.get("acento", "#38BDF8")
OK = TEXTOS.get("ok", "#4EC9B0")
AVISO = TEXTOS.get("aviso", "#F59E0B")
ERROR = TEXTOS.get("error", "#F87171")
TEXTO = TEXTOS.get("texto", "#E5E7EB")
ATENUADO = TEXTOS.get("atenuado", "#9AA4B2")
BLANCO = "#FFFFFF"


def _familia_mono() -> str:
    if sys.platform == "win32":
        return "Consolas"
    return "DejaVu Sans Mono"


def _familia_ui() -> str:
    if sys.platform == "win32":
        return "Segoe UI"
    return "DejaVu Sans"


def fuente_codigo():
    return (_familia_mono(), 12)


def fuente_ui():
    return (_familia_ui(), 11)


def aplicar(root=None):
    """Configura CustomTkinter en modo oscuro."""
    try:
        import customtkinter as ctk
    except Exception:
        return
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("dark-blue")
    if root is not None:
        try:
            root.configure(fg_color=FONDO)
        except Exception as e:
            logging.debug("Error de interfaz registrado: %s", e)
