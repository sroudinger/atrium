"""Autor y hora por línea. Solo lo calcula el anfitrión."""
from .posiciones import aplicar_ops


def marcas_iniciales(texto: str, marca) -> list:
    return [marca] * (texto.count("\n") + 1)


def actualizar(texto: str, marcas: list, ops: list, marca):
    """Devuelve (texto_nuevo, marcas_nuevas). len(marcas) == líneas del texto."""
    marcas = list(marcas)
    for op in ops:
        tipo, pos, dato = op
        linea = texto.count("\n", 0, pos)
        inicio_de_linea = pos == 0 or texto[pos - 1] == "\n"
        if tipo == "ins":
            saltos = dato.count("\n")
            if inicio_de_linea and dato.endswith("\n"):
                marcas[linea:linea] = [marca] * saltos  # líneas nuevas completas
            else:
                marcas[linea:linea + 1] = [marca] * (saltos + 1)
        else:
            quitado = texto[pos:pos + dato]
            saltos = quitado.count("\n")
            if inicio_de_linea and quitado.endswith("\n"):
                del marcas[linea:linea + saltos]  # líneas completas borradas
            else:
                marcas[linea:linea + saltos + 1] = [marca]
        texto = aplicar_ops(texto, [op])
    return texto, marcas
