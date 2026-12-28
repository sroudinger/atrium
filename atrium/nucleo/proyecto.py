"""Operaciones de proyecto local: validar carpeta, listar árbol y leer/guardar archivos."""
import logging
import os
import secrets
import stat as stat_mod
import time
from typing import Dict, List, Optional, Tuple

from atrium.nucleo import rutas

MAX_TEXTO = 1024 * 1024
MAX_IMAGEN = 5 * 1024 * 1024
MAX_DIM_IMAGEN = 4096
LIMITE_ARBOLES = 2000
EXT_IMAGEN = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp"}
_PATRONES_OCULTOS = (".db", ".sqlite", ".sqlite3", "-wal", "-journal", "-shm", ".pyc")


class ErrorProyecto(Exception):
    """Error de proyecto con mensaje apto para mostrar al usuario."""


class ConflictoExterno(ErrorProyecto):
    """El archivo cambió o desapareció fuera de Atrium."""

    def __init__(self, ruta_rel: str, borrado: bool = False,
                 mtime_ns_actual: Optional[int] = None,
                 tamano_actual: Optional[int] = None):
        self.ruta_rel = ruta_rel
        self.borrado = borrado
        self.mtime_ns_actual = mtime_ns_actual
        self.tamano_actual = tamano_actual
        if borrado:
            mensaje = "El archivo '%s' fue borrado fuera de Atrium." % ruta_rel
        else:
            mensaje = "El archivo '%s' cambió fuera de Atrium." % ruta_rel
        super().__init__(mensaje)


def _normcase(ruta: str) -> str:
    return os.path.normcase(os.path.realpath(os.path.abspath(ruta)))


def _misma_ruta(a: str, b: str) -> bool:
    return _normcase(a) == _normcase(b)


def _dentro_de(hijo: str, padre: str) -> bool:
    hijo_n = _normcase(hijo)
    padre_n = _normcase(padre)
    if hijo_n == padre_n:
        return False
    return hijo_n.startswith(padre_n.rstrip(os.sep) + os.sep)


def _es_raiz_disco(ruta: str) -> bool:
    real = os.path.realpath(os.path.abspath(ruta))
    return os.path.dirname(real) == real


def _carpeta_personal() -> str:
    return os.path.realpath(os.path.abspath(os.path.expanduser("~")))


def validar_carpeta_proyecto(ruta: str, carpeta_datos: str) -> str:
    """Valida y devuelve la ruta real de una carpeta de proyecto."""
    if not isinstance(ruta, str) or not ruta:
        raise ErrorProyecto("Selecciona una carpeta válida.")
    real = os.path.realpath(os.path.abspath(ruta))
    if not os.path.exists(real):
        raise ErrorProyecto("La carpeta no existe.")
    if not os.path.isdir(real):
        raise ErrorProyecto("La ruta seleccionada no es una carpeta.")
    if _es_raiz_disco(real):
        raise ErrorProyecto("No se puede abrir la raíz del disco como proyecto.")
    home = _carpeta_personal()
    if _misma_ruta(real, home):
        raise ErrorProyecto("No se puede abrir la carpeta personal completa como proyecto.")
    if _dentro_de(home, real):
        raise ErrorProyecto("No se puede abrir una carpeta que contenga la carpeta personal.")
    datos = os.path.realpath(os.path.abspath(carpeta_datos))
    if _misma_ruta(real, datos) or _dentro_de(real, datos) or _dentro_de(datos, real):
        raise ErrorProyecto("No se puede abrir la carpeta de datos de Atrium como proyecto.")
    return real


def _es_temporal(nombre: str) -> bool:
    return ".tmp-" in nombre


def _nombre_visible(nombre: str, padre_rel: str) -> bool:
    if not nombre:
        return False
    inferior = nombre.lower()
    if inferior in rutas.EXCLUIDOS:
        return False
    if inferior.endswith(_PATRONES_OCULTOS):
        return False
    if _es_temporal(nombre):
        return False
    rel = nombre if not padre_rel else padre_rel + "/" + nombre
    try:
        rutas.validar_relativa(rel)
    except rutas.RutaProhibida:
        return False
    return True


def _clave_orden(nombre: str) -> Tuple[str, str]:
    return (nombre.lower(), nombre)


def listar_arbol(raiz: str, limite: int = LIMITE_ARBOLES) -> List[Dict[str, object]]:
    """Lista archivos/carpetas visibles como lista plana (padre antes que hijos)."""
    raiz_real = os.path.realpath(os.path.abspath(raiz))
    resultado = []  # type: List[Dict[str, object]]

    def recorrer(padre_abs: str, padre_rel: str) -> None:
        if len(resultado) >= limite:
            return
        try:
            with os.scandir(padre_abs) as it:
                entradas = list(it)
        except OSError as e:
            logging.warning("No se pudo leer la carpeta %s: %s", padre_abs, e)
            return
        carpetas = []
        archivos = []
        for entrada in entradas:
            nombre = entrada.name
            if not _nombre_visible(nombre, padre_rel):
                continue
            rel = nombre if not padre_rel else padre_rel + "/" + nombre
            try:
                ruta_abs = rutas.resolver(raiz_real, rel)
            except rutas.RutaProhibida:
                continue
            try:
                es_enlace = entrada.is_symlink()
            except OSError:
                continue
            if es_enlace:
                continue
            try:
                es_dir = entrada.is_dir(follow_symlinks=False)
                es_archivo = entrada.is_file(follow_symlinks=False)
            except OSError:
                continue
            if es_dir:
                carpetas.append((nombre, rel, ruta_abs))
            elif es_archivo:
                archivos.append((nombre, rel, ruta_abs))
        carpetas.sort(key=lambda x: _clave_orden(x[0]))
        archivos.sort(key=lambda x: _clave_orden(x[0]))
        for nombre, rel, ruta_abs in carpetas:
            if len(resultado) >= limite:
                return
            resultado.append({"ruta": rel, "nombre": nombre, "carpeta": True, "padre": padre_rel})
            recorrer(ruta_abs, rel)
        for nombre, rel, _ruta_abs in archivos:
            if len(resultado) >= limite:
                return
            resultado.append({"ruta": rel, "nombre": nombre, "carpeta": False, "padre": padre_rel})

    recorrer(raiz_real, "")
    return resultado


def _extension(ruta: str) -> str:
    return os.path.splitext(ruta)[1].lower()


def _decodificar_texto(datos: bytes) -> Optional[str]:
    try:
        return datos.decode("utf-8")
    except UnicodeDecodeError:
        return None


def _contiene_nulo(datos: bytes) -> bool:
    return b"\x00" in datos


def _tiene_r_suelto(texto: str) -> bool:
    # \r que no forma parte de \r\n
    i = 0
    while i < len(texto):
        if texto[i] == "\r":
            if i + 1 >= len(texto) or texto[i + 1] != "\n":
                return True
            i += 2
        else:
            i += 1
    return False


def _detectar_eol(texto: str) -> str:
    crlf = 0
    lf = 0
    i = 0
    while i < len(texto):
        if texto[i] == "\r" and i + 1 < len(texto) and texto[i + 1] == "\n":
            crlf += 1
            i += 2
        elif texto[i] == "\n":
            lf += 1
            i += 1
        else:
            i += 1
    if crlf == 0 and lf == 0:
        return "\n"
    if crlf > lf:
        return "\r\n"
    if lf > crlf:
        return "\n"
    # empate
    return "\n"


def detectar_bom_y_eol(datos: bytes) -> Tuple[str, str]:
    """Devuelve (bom, eol) detectados en bytes del archivo."""
    bom = "\ufeff" if datos.startswith(b"\xef\xbb\xbf") else ""
    contenido = datos[3:] if bom else datos
    texto = contenido.decode("utf-8", errors="replace")
    return bom, _detectar_eol(texto)


def _normalizar_a_lf(texto: str) -> str:
    # Solo para texto válido (sin \r sueltos). Convierte CRLF/LF a LF.
    return texto.replace("\r\n", "\n").replace("\r", "\n")


def _dimensiones_imagen_validas(ruta: str) -> bool:
    try:
        from PIL import Image
    except Exception as e:
        logging.warning("No se pudo importar Pillow para leer imagen: %s", e)
        return False
    try:
        with Image.open(ruta) as img:
            ancho, alto = img.size
        return ancho <= MAX_DIM_IMAGEN and alto <= MAX_DIM_IMAGEN
    except Exception as e:
        logging.warning("No se pudo leer la imagen %s: %s", ruta, e)
        return False


def clasificar_archivo(ruta_abs: str, tamano: Optional[int] = None) -> str:
    """Clasifica un archivo según doc 03 §2."""
    ext = _extension(ruta_abs)
    if tamano is None:
        tamano = os.path.getsize(ruta_abs)
    if ext in EXT_IMAGEN:
        if tamano > MAX_IMAGEN:
            return "binario"
        if not _dimensiones_imagen_validas(ruta_abs):
            return "binario"
        return "imagen"
    if tamano > MAX_TEXTO:
        return "binario"
    with open(ruta_abs, "rb") as f:
        datos = f.read()
    if _contiene_nulo(datos):
        return "binario"
    texto = _decodificar_texto(datos)
    if texto is None:
        return "solo_lectura"
    if _tiene_r_suelto(texto):
        return "solo_lectura"
    if any(ord(c) > 0xFFFF for c in texto):
        return "solo_lectura"
    return "texto"


def _leer_bytes(ruta_abs: str) -> bytes:
    with open(ruta_abs, "rb") as f:
        return f.read()


def leer_archivo(raiz: str, ruta_rel: str) -> Dict[str, object]:
    """Lee y clasifica un archivo dentro del proyecto."""
    raiz_real = os.path.realpath(os.path.abspath(raiz))
    ruta_abs = rutas.resolver(raiz_real, ruta_rel)
    st = os.stat(ruta_abs)
    if not os.path.isfile(ruta_abs):
        raise ErrorProyecto("No se puede abrir una carpeta como archivo.")
    tamano = st.st_size
    modo = clasificar_archivo(ruta_abs, tamano=tamano)
    info = {
        "ruta_rel": ruta_rel,
        "ruta_abs": ruta_abs,
        "modo": modo,
        "tamano": tamano,
        "mtime_ns": st.st_mtime_ns,
        "permisos": stat_mod.S_IMODE(st.st_mode),
        "bom": "",
        "eol": "\n",
        "texto": "",
        "editable": False,
        "motivo_no_editable": "",
    }  # type: Dict[str, object]
    if modo == "imagen":
        info["motivo_no_editable"] = "Vista de imagen pendiente."
        return info
    if modo == "binario":
        info["motivo_no_editable"] = "Archivo binario: no se puede editar."
        return info
    datos = _leer_bytes(ruta_abs)
    bom = "\ufeff" if datos.startswith(b"\xef\xbb\xbf") else ""
    contenido = datos[3:] if bom else datos
    texto_decodificado = contenido.decode("utf-8", errors="replace")
    eol = _detectar_eol(texto_decodificado)
    texto_lf = _normalizar_a_lf(texto_decodificado)
    # limpia reemplazos de BOM interno no esperado? no.
    if any(ord(c) > 0xFFFF for c in texto_lf):
        texto_mostrar = "".join("\uFFFD" if ord(c) > 0xFFFF else c for c in texto_lf)
        info.update({"texto": texto_mostrar, "bom": bom, "eol": eol, "editable": False,
                     "motivo_no_editable": "El archivo contiene caracteres no compatibles con el editor."})
        return info
    if modo == "solo_lectura":
        motivo = "El archivo no es UTF-8 válido." if _decodificar_texto(contenido) is None else "El archivo tiene finales de línea no compatibles."
        if _decodificar_texto(contenido) is not None and _tiene_r_suelto(texto_decodificado):
            motivo = "El archivo tiene retornos de carro sueltos y se abre en solo lectura."
        info.update({"texto": texto_lf, "bom": bom, "eol": eol, "editable": False,
                     "motivo_no_editable": motivo})
        return info
    # texto editable
    info.update({"texto": texto_lf, "bom": bom, "eol": eol, "editable": True})
    return info


def _aplicar_eol(texto_lf: str, eol: str) -> str:
    if eol == "\r\n":
        return texto_lf.replace("\n", "\r\n")
    return texto_lf


def _borrar_temporal(temporal: str) -> None:
    try:
        if os.path.exists(temporal):
            os.remove(temporal)
    except OSError:
        logging.warning("No se pudo borrar el temporal tras un fallo: %s", temporal)


def guardar_atomico_bytes(ruta_abs: str, datos: bytes,
                          permisos: Optional[int] = None) -> None:
    """Escribe bytes de forma atómica. Solo conserva temporal si falla os.replace."""
    carpeta = os.path.dirname(os.path.abspath(ruta_abs))
    os.makedirs(carpeta, exist_ok=True)
    temporal = ruta_abs + ".tmp-" + secrets.token_hex(8)
    fd = None
    try:
        fd = os.open(temporal, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
        with os.fdopen(fd, "wb") as f:
            fd = None
            f.write(datos)
            f.flush()
            os.fsync(f.fileno())
        if permisos is not None:
            os.chmod(temporal, permisos)
    except Exception:
        if fd is not None:
            try:
                os.close(fd)
            except OSError as e:
                logging.warning("No se pudo cerrar descriptor: %s", e)
        _borrar_temporal(temporal)
        raise
    for intento in range(6):
        try:
            os.replace(temporal, ruta_abs)
            return
        except PermissionError:
            if intento == 5:
                logging.warning("No se pudo reemplazar %s tras 5 reintentos; se conserva %s",
                                ruta_abs, temporal)
                raise
            time.sleep(0.1)


def guardar_archivo(raiz: str, ruta_rel: str, texto: str, bom: str, eol: str,
                    mtime_ns_esperado: Optional[int], tamano_esperado: Optional[int],
                    permisos: Optional[int] = None,
                    forzar: bool = False) -> Dict[str, object]:
    """Guarda texto en disco conservando BOM/EOL/permisos. Nunca pisa cambios externos."""
    raiz_real = os.path.realpath(os.path.abspath(raiz))
    ruta_abs = rutas.resolver(raiz_real, ruta_rel)
    if not forzar:
        try:
            st = os.stat(ruta_abs)
        except FileNotFoundError:
            raise ConflictoExterno(ruta_rel, borrado=True)
        except OSError:
            raise
        if mtime_ns_esperado is not None and st.st_mtime_ns != mtime_ns_esperado:
            raise ConflictoExterno(ruta_rel, borrado=False,
                                   mtime_ns_actual=st.st_mtime_ns, tamano_actual=st.st_size)
        if tamano_esperado is not None and st.st_size != tamano_esperado:
            raise ConflictoExterno(ruta_rel, borrado=False,
                                   mtime_ns_actual=st.st_mtime_ns, tamano_actual=st.st_size)
    else:
        # Escritura forzada: si existe, conservar permisos si no se pasaron.
        if permisos is None:
            try:
                permisos = stat_mod.S_IMODE(os.stat(ruta_abs).st_mode)
            except OSError:
                permisos = None
    if os.path.isfile(ruta_abs) and clasificar_archivo(ruta_abs) != "texto":
        raise ErrorProyecto("El archivo '%s' no es editable." % ruta_rel)
    datos = ((bom or "").encode("utf-8")) + _aplicar_eol(texto, eol).encode("utf-8")
    if len(datos) > MAX_TEXTO:
        raise ErrorProyecto(
            "El archivo '%s' supera el límite de %d bytes (contando BOM y saltos de línea); "
            "reduce el texto antes de guardar." % (ruta_rel, MAX_TEXTO))
    guardar_atomico_bytes(ruta_abs, datos, permisos=permisos)
    st_nuevo = os.stat(ruta_abs)
    return {"mtime_ns": st_nuevo.st_mtime_ns, "tamano": st_nuevo.st_size}
