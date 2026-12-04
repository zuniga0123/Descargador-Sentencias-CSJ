"""Convierte GUIA_REPLICACION_PARA_IA.md en HTML imprimible (mismo estilo que la guía para estudiantes)."""
import re
import sys
from pathlib import Path

import markdown

origen, destino = Path(sys.argv[1]), Path(sys.argv[2])
texto = origen.read_text(encoding="utf-8")

# Título aparte (va en la banda de portada).
primera, resto = texto.split("\n", 1)
titulo = primera.lstrip("# ").strip()
# Python-Markdown necesita 4 espacios para anidar listas; el .md usa 3 en algunas.
resto = re.sub(r"(?m)^ {3}(- )", r"    \1", resto)
resto = re.sub(r"(?m)^ {2}(\d+\. )", r"    \1", resto)

# Python-Markdown (a diferencia de GitHub) exige una línea en blanco antes de una lista
# que sigue a un párrafo; sin ella la lista se pega al párrafo.
_ITEM = re.compile(r"^(?:[-*]|\d+\.)\s")
lineas, salida, en_codigo = resto.split("\n"), [], False
for linea in lineas:
    if linea.startswith("```"):
        en_codigo = not en_codigo
    if not en_codigo and _ITEM.match(linea) and salida:
        previa = salida[-1]
        if previa.strip() and not _ITEM.match(previa) and not previa.startswith((" ", "\t", "|", ">")):
            salida.append("")
    salida.append(linea)
resto = "\n".join(salida)

cuerpo = markdown.markdown(resto, extensions=["extra", "sane_lists"], output_format="html5")
# Las «Partes» empiezan en página nueva.
cuerpo = re.sub(r"<h1>(Parte [^<]+)</h1>", r'<h1 class="parte">\1</h1>', cuerpo)

CSS = """
:root { --ink:#1c2430; --muted:#5b6676; --accent:#1f4e79; --accent-2:#2e7d6b; --soft:#eef3f8; --line:#d6dde6; }
@page { size: A4; margin: 18mm 16mm 18mm 16mm;
  @bottom-center { content: counter(page); font-family: Inter, sans-serif; font-size: 8.5pt; color: #8a94a3; } }
* { box-sizing: border-box; }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { font-family: Inter, "DejaVu Sans", sans-serif; color: var(--ink); font-size: 9.6pt; line-height: 1.5; margin: 0; }
.band { background: var(--accent); color: #fff; border-radius: 6pt; padding: 20pt 22pt; margin-bottom: 12pt; }
.band .kicker { text-transform: uppercase; letter-spacing: 1.5pt; font-size: 8.5pt; opacity: .85; }
.band h1 { color: #fff; font-size: 21pt; margin: 6pt 0 0; line-height: 1.2; }
.aviso { background: #eaf5f1; border-left: 4pt solid var(--accent-2); border-radius: 6pt; padding: 8pt 11pt; margin: 0 0 12pt; font-size: 9.2pt; }
h1, h2, h3 { font-family: "Inter Display", Inter, sans-serif; color: var(--accent); line-height: 1.25; break-after: avoid; }
h1.parte { break-before: page; font-size: 19pt; margin: 0 0 10pt; padding-bottom: 6pt; border-bottom: 2pt solid var(--accent-2); }
h2 { font-size: 13.5pt; margin: 16pt 0 6pt; }
h3 { font-size: 11pt; margin: 12pt 0 4pt; }
p { margin: 0 0 6pt; }
ul, ol { margin: 0 0 7pt; padding-left: 16pt; }
li { margin-bottom: 2.5pt; }
li > ul, li > ol { margin: 3pt 0 3pt; }
hr { border: none; border-top: 1px solid var(--line); margin: 12pt 0; }
blockquote { background: var(--soft); border-left: 4pt solid var(--accent); border-radius: 6pt; margin: 0 0 12pt; padding: 8pt 12pt; }
blockquote p:last-child { margin-bottom: 0; }
table { width: 100%; border-collapse: collapse; margin: 5pt 0 9pt; font-size: 8.4pt; line-height: 1.38; }
th { background: var(--accent); color: #fff; text-align: left; padding: 4pt 5pt; font-weight: 600; vertical-align: bottom; }
td { border-bottom: 1px solid var(--line); padding: 4pt 5pt; vertical-align: top; }
tr { break-inside: avoid; }
tr:nth-child(even) td { background: #f7f9fb; }
code { font-family: "JetBrains Mono", "DejaVu Sans Mono", monospace; font-size: 8.2pt; background: #eef1f5; padding: 0 2.5pt; border-radius: 3pt; overflow-wrap: anywhere; }
th code { background: rgba(255,255,255,.2); color: #fff; }
pre { background: #f4f6f9; border: 1px solid var(--line); border-radius: 6pt; padding: 7pt 9pt; margin: 4pt 0 9pt; break-inside: avoid; }
pre code { background: none; padding: 0; font-size: 7.6pt; line-height: 1.4; white-space: pre-wrap; overflow-wrap: anywhere; }
.pie { font-size: 8.5pt; color: var(--muted); margin-top: 14pt; border-top: 1px solid var(--line); padding-top: 6pt; }
"""

html = f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><title>{titulo}</title><style>{CSS}</style></head>
<body>
<div class="band"><div class="kicker">Especificación para agentes de IA que programan</div><h1>{titulo}</h1></div>
<div class="aviso"><b>Copia para leer o imprimir.</b> Este documento está escrito para la IA: a ella se le entrega el archivo <code>GUIA_REPLICACION_PARA_IA.md</code>, no este PDF. La guía para estudiantes explica cómo hacerlo.</div>
{cuerpo}
<p class="pie">Material de apoyo del proyecto «Buscador de jurisprudencia» (Corte Suprema de Justicia, Sala Laboral, y Corte Constitucional). Versión de finales de noviembre de 2026.</p>
</body></html>
"""
destino.write_text(html, encoding="utf-8")
print("HTML:", destino, len(html))
