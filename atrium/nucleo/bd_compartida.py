"""Ejecuta SQL de invitados sobre la base SQLite del dueño. Llamar siempre desde
el mismo hilo trabajador. El archivo NUNCA se envía."""
import pathlib
import sqlite3
import time

MAX_FILAS = 500
SEGUNDOS = 5.0
_LECTURA = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, 31, 33}  # 31 FUNCTION, 33 RECURSIVE
_ESCRITURA = _LECTURA | {
    sqlite3.SQLITE_INSERT, sqlite3.SQLITE_UPDATE, sqlite3.SQLITE_DELETE,
    sqlite3.SQLITE_CREATE_TABLE, sqlite3.SQLITE_DROP_TABLE, sqlite3.SQLITE_ALTER_TABLE,
    sqlite3.SQLITE_CREATE_INDEX, sqlite3.SQLITE_DROP_INDEX, sqlite3.SQLITE_CREATE_VIEW,
    sqlite3.SQLITE_DROP_VIEW, sqlite3.SQLITE_REINDEX,
}


def _autorizador(permitidas):
    def fn(accion, a1, a2, base, origen):
        if accion == sqlite3.SQLITE_FUNCTION and (a2 or "").lower() == "load_extension":
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK if accion in permitidas else sqlite3.SQLITE_DENY
    return fn


def ejecutar(ruta: str, sql: str, puede_editar: bool) -> dict:
    """UNA sentencia por llamada. Todo lo no listado (ATTACH, PRAGMA, BEGIN...) se niega."""
    uri = pathlib.Path(ruta).resolve().as_uri() + ("?mode=rw" if puede_editar else "?mode=ro")
    con = sqlite3.connect(uri, uri=True, timeout=SEGUNDOS)
    try:
        limite = time.monotonic() + SEGUNDOS
        con.set_progress_handler(lambda: time.monotonic() > limite, 10000)
        if puede_editar:
            # el módulo sqlite3 abre transacciones con BEGIN, que el autorizador negaría
            con.isolation_level = None
        permitidas = set(_ESCRITURA if puede_editar else _LECTURA)
        if puede_editar:
            permitidas |= {18}  # SQLITE_INSERT interno sobre sqlite_master
        con.set_authorizer(_autorizador(permitidas))
        cur = con.execute(sql)
        cols = [d[0] for d in cur.description or []]
        filas = cur.fetchmany(MAX_FILAS + 1) if cols else []
        return {
            "columnas": cols,
            "filas": [[("<binario %d bytes>" % len(v)) if isinstance(v, bytes) else v for v in f]
                      for f in filas[:MAX_FILAS]],
            "truncado": len(filas) > MAX_FILAS,
            "afectadas": cur.rowcount,
        }
    finally:
        con.close()
