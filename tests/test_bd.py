import sqlite3

import pytest

from atrium.nucleo.bd_compartida import ejecutar


@pytest.fixture
def base(tmp_path):
    p = str(tmp_path / "con espacio ñ.sqlite")
    con = sqlite3.connect(p)
    con.execute("CREATE TABLE t(a)")
    con.execute("INSERT INTO t VALUES (1)")
    con.commit()
    con.close()
    return p


def test_lectura_y_escritura(base):
    assert ejecutar(base, "SELECT a FROM t", False)["filas"] == [[1]]
    assert ejecutar(base, "WITH c AS (SELECT 'DELETE' x) SELECT x FROM c", False)["filas"] == [["DELETE"]]
    ejecutar(base, "INSERT INTO t VALUES (2)", True)
    ejecutar(base, "UPDATE t SET a=3 WHERE a=2", True)
    ejecutar(base, "CREATE TABLE u(b)", True)
    ejecutar(base, "ALTER TABLE u ADD COLUMN c", True)
    ejecutar(base, "DROP TABLE u", True)
    assert ejecutar(base, "SELECT a FROM t ORDER BY a", False)["filas"] == [[1], [3]]


@pytest.mark.parametrize("sql,editar", [
    ("DELETE FROM t", False),
    ("WITH c AS (SELECT 1) DELETE FROM t", False),
    ("ATTACH DATABASE 'x.db' AS x", True),
    ("PRAGMA writable_schema=1", True),
    ("BEGIN", True),
    ("SELECT load_extension('x')", True),
    ("SELECT 1; DELETE FROM t", True),
])
def test_prohibido(base, sql, editar):
    with pytest.raises((sqlite3.Error, sqlite3.Warning)):
        ejecutar(base, sql, editar)
    assert ejecutar(base, "SELECT count(*) FROM t", False)["filas"] == [[1]]
