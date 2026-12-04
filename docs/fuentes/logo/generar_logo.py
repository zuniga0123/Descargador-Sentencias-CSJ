"""Genera el logo de Polaris: anillos, la Osa Menor con sus posiciones reales y Polaris en la punta de la cola.

Las estrellas se proyectan desde sus coordenadas (J2000) con una proyección azimutal centrada en el polo
norte celeste, tal como se ven desde la Tierra (sin reflejar). Luego una semejanza (escala + giro, nunca
espejo) lleva el centro del «cazo» y a Polaris a los puntos elegidos del dibujo.
"""
import cmath
import math
import sys
from pathlib import Path

destino = Path(sys.argv[1])

# nombre: (ascensión recta en horas, declinación en grados, magnitud)
ESTRELLAS = {
    "polaris": (2.530, 89.264, 2.0),   # α UMi, Estrella Polar
    "yildun": (17.537, 86.586, 4.4),   # δ
    "epsilon": (16.766, 82.037, 4.2),  # ε
    "zeta": (15.734, 77.795, 4.3),     # ζ
    "eta": (16.292, 75.755, 4.9),      # η
    "pherkad": (15.346, 71.834, 3.0),  # γ
    "kochab": (14.845, 74.156, 2.1),   # β
}
# Figura tradicional: la cola va de Polaris al cazo; el cazo es ζ–η–γ–β–ζ.
TRAZOS = [("polaris", "yildun"), ("yildun", "epsilon"), ("epsilon", "zeta"), ("zeta", "eta"),
          ("eta", "pherkad"), ("pherkad", "kochab"), ("kochab", "zeta")]


def proyectar(ra_h, dec):
    r = 90 - dec
    a = math.radians(ra_h * 15)
    return complex(r * math.sin(a), -r * math.cos(a))   # pantalla: x a la derecha, y hacia abajo


cielo = {n: proyectar(ra, dec) for n, (ra, dec, _) in ESTRELLAS.items()}
cazo = sum(cielo[n] for n in ("zeta", "eta", "pherkad", "kochab")) / 4

C = complex(146, 170)          # centro de los anillos
B = complex(116, 197)          # centro del cazo en el dibujo
P = complex(246, 66)           # Polaris, fuera de los anillos, arriba a la derecha
k = (P - B) / (cielo["polaris"] - cazo)          # semejanza: escala y giro (sin espejo)
pos = {n: k * (z - cazo) + B for n, z in cielo.items()}
giro = math.degrees(cmath.phase(k))


def f(v):
    return f"{v:.1f}".rstrip("0").rstrip(".")


def estrella(c, R, r, clase="", extra=""):
    pts = []
    for i in range(8):
        a = math.radians(-90 + 45 * i)
        rad = R if i % 2 == 0 else r
        pts.append(f"{f(c.real + rad * math.cos(a))},{f(c.imag + rad * math.sin(a))}")
    return f'<polygon class="{clase}" points="{" ".join(pts)}" {extra}/>'


def arco(r, desde, hasta, clase, ancho):
    """Arco de circunferencia de `desde` a `hasta` grados (0 = derecha, sentido horario en pantalla)."""
    a1, a2 = math.radians(desde), math.radians(hasta)
    p1 = C + r * complex(math.cos(a1), math.sin(a1))
    p2 = C + r * complex(math.cos(a2), math.sin(a2))
    grande = 1 if (hasta - desde) % 360 > 180 else 0
    return (f'<path class="{clase}" stroke-width="{ancho}" d="M{f(p1.real)} {f(p1.imag)}'
            f'A{r} {r} 0 {grande} 1 {f(p2.real)} {f(p2.imag)}"/>')


# Dónde la cola cruza los anillos: ahí se abre un hueco para que la línea «salga» hacia Polaris.
cruce = math.degrees(cmath.phase(pos["yildun"] - C))
partes = []
partes.append(arco(128, cruce + 16, cruce + 150, "cian", 2.2))
partes.append(arco(128, cruce + 162, cruce + 330, "cian", 2.2))
partes.append(arco(113, cruce + 13, cruce + 347, "azul", 7))
partes.append(arco(98, cruce + 18, cruce + 200, "cian", 2.4))
partes.append(arco(98, cruce + 212, cruce + 342, "cian", 2.4))
partes.append(arco(86, cruce + 105, cruce + 205, "navy", 1.6))

# Nodos sobre el anillo exterior (como en el diseño original): arriba a la izquierda y dos abajo con mango.
def nodo(angulo, mango):
    a = math.radians(angulo)
    u = complex(math.cos(a), math.sin(a))
    c = C + 128 * u
    s = f'<circle class="nodo" cx="{f(c.real)}" cy="{f(c.imag)}" r="9.5"/>'
    if mango:
        p1, p2 = c + 9.5 * u, c + 21 * u
        s += f'<path class="mango" d="M{f(p1.real)} {f(p1.imag)}L{f(p2.real)} {f(p2.imag)}"/>'
    return s

partes.append(nodo(222, False))   # arriba a la izquierda
partes.append(nodo(128, True))    # abajo a la izquierda, con mango
partes.append(nodo(52, True))     # abajo a la derecha, con mango

# Trazos punteados de la constelación.
for a, b in TRAZOS:
    pa, pb = pos[a], pos[b]
    # Se recortan en los extremos para no tapar las estrellas.
    d = pb - pa
    u = d / abs(d)
    ra = 20 if a == "polaris" else 9
    rb = 20 if b == "polaris" else 9
    q1, q2 = pa + u * ra, pb - u * rb
    partes.append(f'<path class="traza" d="M{f(q1.real)} {f(q1.imag)}L{f(q2.real)} {f(q2.imag)}"/>')

# Estrellas de la Osa Menor: tamaño según el brillo (magnitud menor = más brillante).
for n, (_, _, mag) in ESTRELLAS.items():
    if n == "polaris":
        continue
    R = 17 - 2.2 * (mag - 2.0)
    partes.append(estrella(pos[n], R, R * 0.28, "astro"))

# Polaris: estrella grande facetada, con destellos.
p = pos["polaris"]
R, r = 40, 9.5
caras = []
for i, a in enumerate((-90, 0, 90, 180)):
    punta = p + R * cmath.exp(1j * math.radians(a))
    izq = p + r * cmath.exp(1j * math.radians(a - 45))
    der = p + r * cmath.exp(1j * math.radians(a + 45))
    caras.append(f'<polygon class="cara-clara" points="{f(p.real)},{f(p.imag)} {f(punta.real)},{f(punta.imag)} {f(izq.real)},{f(izq.imag)}"/>')
    caras.append(f'<polygon class="cara-oscura" points="{f(p.real)},{f(p.imag)} {f(punta.real)},{f(punta.imag)} {f(der.real)},{f(der.imag)}"/>')
destellos = []
for i in range(8):
    a = math.radians(22.5 + 45 * i)
    u = complex(math.cos(a), math.sin(a))
    largo = 9 if i % 2 else 6
    q1, q2 = p + 25 * u, p + (25 + largo) * u
    destellos.append(f'<path class="destello" d="M{f(q1.real)} {f(q1.imag)}L{f(q2.real)} {f(q2.imag)}"/>')

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 300" role="img" aria-label="Polaris">
<title>Polaris</title>
<!-- La Osa Menor con sus posiciones reales (proyección desde el polo norte celeste, giro de {giro:.0f}°, sin espejo):
     Polaris en la punta de la cola; luego Yildun, ε y ζ UMi, y el cazo (ζ, η, Pherkad y Kochab). -->
<defs>
  <linearGradient id="pol-azul" gradientUnits="userSpaceOnUse" x1="40" y1="290" x2="260" y2="50">
    <stop offset="0" stop-color="#1b365d" class="s-navy"/><stop offset="1" stop-color="#2f86c8" class="s-azul"/>
  </linearGradient>
  <linearGradient id="pol-cian" gradientUnits="userSpaceOnUse" x1="30" y1="250" x2="280" y2="80">
    <stop offset="0" stop-color="#2b7fc4"/><stop offset="1" stop-color="#37cfe8"/>
  </linearGradient>
  <linearGradient id="pol-gema" gradientUnits="userSpaceOnUse" x1="{f(p.real - R)}" y1="{f(p.imag - R)}" x2="{f(p.real + R)}" y2="{f(p.imag + R)}">
    <stop offset="0" stop-color="#c9f6ff"/><stop offset=".55" stop-color="#3fd0ec"/><stop offset="1" stop-color="#1f93d6"/>
  </linearGradient>
</defs>
<style>
  path {{ fill: none; stroke-linecap: round; }}
  .azul {{ stroke: url(#pol-azul); }}
  .cian {{ stroke: url(#pol-cian); }}
  .navy {{ stroke: #1b365d; }}
  .nodo {{ fill: #fff; stroke: #1b365d; stroke-width: 2.6; }}
  .mango {{ stroke: #2b7fc4; stroke-width: 3; }}
  .traza {{ stroke: #4aa0e0; stroke-width: 3.2; stroke-dasharray: .1 7; }}
  .astro {{ fill: #4aa0e0; }}
  .cara-clara {{ fill: url(#pol-gema); }}
  .cara-oscura {{ fill: #1f93d6; opacity: .92; }}
  .destello {{ stroke: #3fc6e6; stroke-width: 2.4; }}
  @media (prefers-color-scheme: dark) {{
    .s-navy {{ stop-color: #6fa8dc; }} .navy {{ stroke: #9cc7ee; }} .nodo {{ fill: #1e2226; stroke: #9cc7ee; }}
  }}
</style>
{chr(10).join(partes)}
{chr(10).join(destellos)}
<g>{"".join(caras)}</g>
</svg>
'''
destino.write_text(svg, encoding="utf-8")
print("logo:", destino, f"giro {giro:.1f}°, escala {abs(k):.2f}")
for n in ESTRELLAS:
    z = pos[n]
    print(f"  {n:8} ({z.real:6.1f}, {z.imag:6.1f})  a {abs(z - C):5.1f} del centro")
