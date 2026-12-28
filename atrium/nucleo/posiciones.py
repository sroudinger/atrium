"""pycrdt 0.8.16 cuenta en BYTES UTF-8. Tkinter cuenta en CARACTERES.
Toda conversión entre ambos pasa por este módulo. Prohibido hacerlo en otro sitio."""


def car_a_byte(texto: str, car: int) -> int:
    if not 0 <= car <= len(texto):
        raise ValueError("posición de carácter fuera de rango: %d" % car)
    return len(texto[:car].encode("utf-8"))


def byte_a_car(texto: str, byte: int) -> int:
    datos = texto.encode("utf-8")
    if not 0 <= byte <= len(datos):
        raise ValueError("posición de byte fuera de rango: %d" % byte)
    # decode estricto: falla si el byte cae en mitad de un carácter
    return len(datos[:byte].decode("utf-8"))


def delta_a_ops(texto_antes: str, delta: list) -> list:
    """Convierte un delta de pycrdt (bytes) en operaciones en CARACTERES.
    Devuelve [("ins", pos, str) | ("del", pos, n)] para aplicar EN ORDEN."""
    datos = texto_antes.encode("utf-8")
    viejo = 0  # byte consumido del texto anterior
    nuevo = 0  # carácter actual en el texto resultante
    ops = []
    for paso in delta:
        if "retain" in paso:
            trozo = datos[viejo:viejo + paso["retain"]]
            viejo += paso["retain"]
            nuevo += len(trozo.decode("utf-8"))
        elif "insert" in paso:
            ops.append(("ins", nuevo, paso["insert"]))
            nuevo += len(paso["insert"])
        elif "delete" in paso:
            trozo = datos[viejo:viejo + paso["delete"]]
            viejo += paso["delete"]
            ops.append(("del", nuevo, len(trozo.decode("utf-8"))))
        else:
            raise ValueError("delta desconocido: %r" % paso)
    return ops


def aplicar_ops(texto: str, ops: list) -> str:
    for tipo, pos, dato in ops:
        if tipo == "ins":
            texto = texto[:pos] + dato + texto[pos:]
        else:
            texto = texto[:pos] + texto[pos + dato:]
    return texto
