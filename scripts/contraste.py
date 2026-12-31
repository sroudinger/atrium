"""Contraste WCAG 2.x de los pares texto/fondo que la interfaz usa de verdad."""
import sys

FONDOS = ("#101820", "#141D27", "#1B2632")
TEXTOS = {"texto": "#E5E7EB", "atenuado": "#9AA4B2", "acento": "#38BDF8",
          "ok": "#4EC9B0", "aviso": "#F59E0B", "error": "#F87171"}
PARES = [(t, f) for t in TEXTOS.values() for f in FONDOS] + [("#FFFFFF", "#0070BB")]


def _luz(color: str) -> float:
    def canal(v):
        v /= 255
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (canal(int(color[i:i + 2], 16)) for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def razon(a: str, b: str) -> float:
    x, y = sorted((_luz(a), _luz(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


if __name__ == "__main__":
    malos = [(t, f, razon(t, f)) for t, f in PARES if razon(t, f) < 4.5]
    for t, f, r in malos:
        print("%s sobre %s: %.2f" % (t, f, r))
    print("%d pares, %d por debajo de 4.5" % (len(PARES), len(malos)))
    sys.exit(1 if malos else 0)
