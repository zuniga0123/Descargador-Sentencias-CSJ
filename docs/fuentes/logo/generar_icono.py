"""Ícono simplificado de Polaris (pestaña del navegador y acceso directo): anillo, cola de la Osa Menor y Polaris."""
import cmath
import math
import sys
from pathlib import Path

destino = Path(sys.argv[1])
C = complex(27, 38)


def f(v):
    return f"{v:.2f}".rstrip("0").rstrip(".")


def arco(r, desde, hasta):
    a1, a2 = math.radians(desde), math.radians(hasta)
    p1, p2 = C + r * cmath.exp(1j * a1), C + r * cmath.exp(1j * a2)
    grande = 1 if (hasta - desde) % 360 > 180 else 0
    return f"M{f(p1.real)} {f(p1.imag)}A{r} {r} 0 {grande} 1 {f(p2.real)} {f(p2.imag)}"


def estrella(c, R, r):
    pts = []
    for i in range(8):
        a = math.radians(-90 + 45 * i)
        rad = R if i % 2 == 0 else r
        pts.append(f"{f(c.real + rad * math.cos(a))},{f(c.imag + rad * math.sin(a))}")
    return " ".join(pts)


P = complex(46, 17)
caras = []
for a in (-90, 0, 90, 180):
    punta = P + 14 * cmath.exp(1j * math.radians(a))
    izq = P + 3.4 * cmath.exp(1j * math.radians(a - 45))
    der = P + 3.4 * cmath.exp(1j * math.radians(a + 45))
    caras.append(f'<polygon fill="url(#gema)" points="{f(P.real)},{f(P.imag)} {f(punta.real)},{f(punta.imag)} {f(izq.real)},{f(izq.imag)}"/>')
    caras.append(f'<polygon fill="#1f93d6" points="{f(P.real)},{f(P.imag)} {f(punta.real)},{f(punta.imag)} {f(der.real)},{f(der.imag)}"/>')
cola = [complex(37.5, 24.5), complex(30.5, 31.5)]
svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
<defs>
  <linearGradient id="anillo" x1="0" y1="1" x2="1" y2="0"><stop offset="0" stop-color="#2f86c8"/><stop offset="1" stop-color="#3fd0ec"/></linearGradient>
  <linearGradient id="gema" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#d4f8ff"/><stop offset=".6" stop-color="#3fd0ec"/><stop offset="1" stop-color="#1f93d6"/></linearGradient>
</defs>
<rect width="64" height="64" rx="14" fill="#16233a"/>
<path d="{arco(19, -12, 282)}" fill="none" stroke="url(#anillo)" stroke-width="5" stroke-linecap="round"/>
<path d="M{f(cola[0].real)} {f(cola[0].imag)}L{f(cola[1].real)} {f(cola[1].imag)}" stroke="#7cc4f0" stroke-width="2.2" stroke-dasharray=".1 3.6" stroke-linecap="round"/>
<polygon fill="#7cc4f0" points="{estrella(complex(27.5, 34.5), 4.2, 1.2)}"/>
{"".join(caras)}
</svg>
'''
destino.write_text(svg, encoding="utf-8")
print("ícono:", destino)
