"""Línea de precedentes: árbol de citas alrededor de una sentencia (capa determinista, sin IA).

Modo «cita»:
  - a la izquierda, las sentencias que cita la de origen (nivel 1), las que citan estas (nivel 2)…
  - a la derecha, las que citan a la de origen (nivel 1), las que citan a estas (nivel 2)…
Modo «tema»: un árbol hacia atrás con las sentencias anteriores que comparten el tema analizado.
  Primero las que la sentencia cita y tratan el tema; después, las más parecidas por texto.

Cada sentencia aparece una sola vez en el árbol (en el primer lugar donde se encuentra). Además
del árbol se devuelven las «aristas»: todas las citas entre sentencias visibles, también las que
cruzan ramas, para que la interfaz las muestre al seleccionar una sentencia.
"""

from __future__ import annotations

import math
import re
import threading
from functools import lru_cache

from . import busqueda, citas, fichas, precedentes
from .texto import marcar_secciones, reflujo_pdf

VISIBLES_ORIGEN = 6        # hijos que se muestran de entrada bajo la sentencia de origen
VISIBLES = 3               # hijos visibles bajo las demás (el resto queda agrupado)
MAX_HIJOS = 60             # hijos que se envían por sentencia (el resto solo se cuenta)
MAX_NODOS = 900            # tope de seguridad por respuesta
TEMA_ORIGEN = 10           # «mismo tema»: anteriores bajo la sentencia de origen
TEMA_RAMA = 4              # «mismo tema»: anteriores bajo cada una de las demás

_bloqueo = threading.Lock()
_indice: dict | None = None


# ---------- Índice en memoria de las sentencias de la base ----------

def _cargar_indice() -> dict:
    """(corte, radicado) -> id, y radicados antiguos de la CSJ («20026(25-03-03)») por número."""
    global _indice
    with _bloqueo:
        firma = (str(busqueda.config.DB_PATH), _mtime(busqueda.config.DB_PATH), _mtime(citas.CITAS_DB))
        if _indice and _indice["firma"] == firma:
            return _indice
        por_clave: dict[tuple[str, str], int] = {}
        antiguas: dict[str, int] = {}
        claves_de: dict[int, tuple[str, str]] = {}
        for pid, corte, rad in busqueda.conexion().execute("SELECT id, corte_clave, radicado FROM providencias ORDER BY id"):
            por_clave.setdefault((corte, rad), pid)
            claves_de.setdefault(pid, (corte, rad))
            if corte == "csj":
                m = re.match(r"^(\d{4,6})\(", rad)
                if m:
                    antiguas.setdefault(m.group(1), pid)
        _indice = {"firma": firma, "por_clave": por_clave, "antiguas": antiguas, "claves_de": claves_de}
        _citadas.cache_clear()
        _citantes.cache_clear()
        _meta.cache_clear()
        return _indice


def _mtime(ruta) -> float:
    try:
        return ruta.stat().st_mtime
    except OSError:
        return 0.0


def resolver(corte: str, radicado: str) -> int | None:
    ind = _indice or _cargar_indice()  # se recarga al empezar cada árbol (arbol, expandir, detalle)
    if radicado.startswith("rad:"):
        return ind["antiguas"].get(radicado[4:])
    return ind["por_clave"].get((corte, radicado))


def _claves_destino(pid: int) -> list[tuple[str, str]]:
    """Formas en que otras sentencias pueden citar a `pid` en la red de citas."""
    corte, rad = (_indice or _cargar_indice())["claves_de"][pid]
    claves = [(corte, rad)]
    m = re.match(r"^(\d{4,6})\(", rad) if corte == "csj" else None
    if m:
        claves.append(("csj", "rad:" + m.group(1)))
    return claves


_CAMPOS_REL = ("veces", "en_nota", "en_consideraciones", "en_antecedentes", "en_salvamento")


def _sumar(destino: dict, rel: dict) -> None:
    for k in _CAMPOS_REL:
        destino[k] = destino.get(k, 0) + int(rel.get(k) or 0)


@lru_cache(maxsize=20000)
def _citadas(pid: int) -> tuple[tuple[int, tuple], ...]:
    """Sentencias de la base que cita `pid`: ((id, relación), …). Excluye la autocita."""
    conn = citas.conexion()
    if not conn:
        return ()
    corte, rad = _cargar_indice()["claves_de"][pid]
    agregadas: dict[int, dict] = {}
    for r in conn.execute(
        "SELECT destino_corte, destino_radicado, veces, en_nota, en_consideraciones, en_antecedentes, en_salvamento "
        "FROM citas WHERE origen_corte = ? AND origen_radicado = ?", (corte, rad)):
        destino = resolver(r["destino_corte"], r["destino_radicado"])
        if destino is None or destino == pid:
            continue
        _sumar(agregadas.setdefault(destino, {}), dict(r))
    return tuple((d, tuple(sorted(rel.items()))) for d, rel in agregadas.items())


@lru_cache(maxsize=20000)
def _citantes(pid: int) -> tuple[tuple[int, tuple], ...]:
    """Sentencias de la base que citan a `pid`: ((id, relación), …)."""
    conn = citas.conexion()
    if not conn:
        return ()
    agregadas: dict[int, dict] = {}
    for corte, rad in _claves_destino(pid):
        for r in conn.execute(
            "SELECT origen_corte, origen_radicado, veces, en_nota, en_consideraciones, en_antecedentes, en_salvamento "
            "FROM citas WHERE destino_corte = ? AND destino_radicado = ?", (corte, rad)):
            origen = resolver(r["origen_corte"], r["origen_radicado"])
            if origen is None or origen == pid:
                continue
            _sumar(agregadas.setdefault(origen, {}), dict(r))
    return tuple((o, tuple(sorted(rel.items()))) for o, rel in agregadas.items())


def no_en_base(pid: int) -> int:
    """Cuántas sentencias distintas cita `pid` que no están en la base."""
    conn = citas.conexion()
    if not conn:
        return 0
    corte, rad = _cargar_indice()["claves_de"][pid]
    return sum(1 for r in conn.execute(
        "SELECT destino_corte, destino_radicado FROM citas WHERE origen_corte = ? AND origen_radicado = ?", (corte, rad))
        if resolver(r[0], r[1]) is None)


# ---------- Datos de cada sentencia ----------

@lru_cache(maxsize=20000)
def _meta(pid: int) -> dict:
    f = busqueda.conexion().execute(
        "SELECT id, corte_clave, radicado, tipo, sala, fecha, ano, ponente, tema, subtema FROM providencias WHERE id = ?",
        (pid,)).fetchone()
    if not f:
        return {}
    m = dict(f)
    if not m["fecha"]:
        # Radicados antiguos de la CSJ: «48875(20-02-13)» = 20 de febrero de 2013.
        r = re.search(r"\((\d{2})-(\d{2})-(\d{2})\)$", m["radicado"] or "")
        if r:
            d, mes, a = r.groups()
            m["fecha"] = f"{2000 + int(a) if int(a) < 50 else 1900 + int(a)}-{mes}-{d}"
    return m


# Corte Suprema: «… administrando justicia en nombre de la República y por autoridad de la ley, NO CASA …»
_ANCLA_CSJ = re.compile(r"autoridad[\s*_]+de[\s*_]+la[\s*_]+ley[\s*_]*[,:;.]?", re.I)
_VERBO_CSJ = re.compile(
    r"^\W*(?:[IVXL]+\.\s*)?(?:RESUELVE\W*)?(?:PRIMERO\W*)?(?P<v>NO\s+CASA|CASA\s+PARCIALMENTE|CASA|DECLARA\w*\s+DESIERTO|"
    r"REVOCA\w*(?:\s+PARCIALMENTE)?|CONFIRMA\w*|MODIFICA\w*|COMPLEMENTA\w*|ADICIONA\w*|DEVOLVER|DEVUELVE|"
    r"RECHAZA\w*|INADMITE|ACEPTA\w*\s+EL\s+DESISTIMIENTO|DECLARA\w*\s+(?:LA\s+)?NULIDAD|DECLARA\w*\s+INFUNDAD\w*|"
    r"DECLARA\w*\s+FUNDAD\w*|ANULA\w*|NO\s+ANULA\w*|HOMOLOGA\w*)", re.I)
_ETIQUETA_CSJ = [("no casa", "No casa"), ("casa parcialmente", "Casa parcialmente"), ("casa", "Casa"),
                 ("desierto", "Declara desierto el recurso"), ("rechaza", "Rechaza"), ("inadmite", "Inadmite"),
                 ("desistimiento", "Acepta el desistimiento"), ("nulidad", "Declara la nulidad"),
                 ("infundad", "Declara infundado"), ("fundad", "Declara fundado"), ("no anula", "No anula"),
                 ("anula", "Anula"), ("homologa", "Homologa"), ("revoca", "Revoca (en instancia)"),
                 ("confirma", "Confirma (en instancia)"), ("modifica", "Modifica (en instancia)"),
                 ("complementa", "Complementa (en instancia)"), ("adiciona", "Adiciona (en instancia)"),
                 ("devol", "Devuelve el laudo"), ("devuelve", "Devuelve el laudo")]
_PARCIAL_CSJ = re.compile(r"no\s+la\s+casa\s+en\s+lo\s+dem[aá]s|en\s+cuanto\s", re.I)
# Corte Constitucional: «… RESUELVE: PRIMERO.- REVOCAR …» (manda el primer ordinal).
_ANCLA_CC = re.compile(r"R\s?E\s?S\s?U\s?E\s?L\s?V\s?E")
_DECISIONES_CC = [
    (re.compile(r"\bINEXEQUIBLES?\b", re.I), "Inexequible"),
    (re.compile(r"\bEXEQUIBLES?\b[^.;]{0,200}\b(?:en\s+el\s+entendido|bajo\s+el\s+entendido|condicionad)", re.I), "Exequible condicionado"),
    (re.compile(r"\bEXEQUIBLES?\b", re.I), "Exequible"),
    (re.compile(r"\bINHIBIRSE\b|\bINHIBIDA\b|\bINHIBE\b", re.I), "Inhibida"),
    (re.compile(r"\bCARENCIA\s+ACTUAL\s+DE\s+OBJETO\b", re.I), "Carencia actual de objeto"),
    (re.compile(r"\bREVOCAR\b", re.I), "Revoca"),
    (re.compile(r"\bCONFIRMAR\b", re.I), "Confirma"),
    (re.compile(r"\bCONCEDER\b|\bAMPARAR\b|\bTUTELAR\b", re.I), "Concede"),
    (re.compile(r"\bNEGAR\b", re.I), "Niega"),
    (re.compile(r"\bIMPROCEDENTE\b", re.I), "Improcedente"),
]


def decision_en(texto: str, corte: str) -> str | None:
    """Sentido de la decisión según el resuelve (orientativo). None si no se reconoce.

    Las anclas se buscan en el texto tal como está (reacomodarlo entero tomaba 0,17 s por sentencia);
    solo se limpia la ventana que sigue al ancla."""
    def limpio(trozo: str) -> str:
        return re.sub(r"\s+", " ", re.sub(r"[*_#|]+", " ", trozo)).strip()

    if corte == "csj":
        anclas = list(_ANCLA_CSJ.finditer(texto))
        for ancla in reversed(anclas):
            parte = limpio(texto[ancla.end(): ancla.end() + 1400])[:700]
            v = _VERBO_CSJ.match(parte)
            if not v:
                continue
            verbo = re.sub(r"\s+", " ", v.group("v").lower())
            for clave, etiqueta in _ETIQUETA_CSJ:
                if clave in verbo:
                    if etiqueta == "Casa" and _PARCIAL_CSJ.search(parte[:600]):
                        return "Casa parcialmente"
                    return etiqueta
        return None
    anclas = list(_ANCLA_CC.finditer(texto))
    if not anclas:
        return None
    parte = limpio(texto[anclas[-1].end(): anclas[-1].end() + 2400])[:1200]
    primero = re.search(r"(?i)\b(?:primero|1\s*[.)°º-])\W+(.{0,500})", parte)
    if primero:
        parte = primero.group(1)
    for patron, etiqueta in _DECISIONES_CC:
        if patron.search(parte):
            return etiqueta
    return None


@lru_cache(maxsize=20000)
def decision(pid: int) -> str | None:
    m = _meta(pid)
    if not m:
        return None
    return decision_en(busqueda.leer_texto(pid), m["corte_clave"])


def _puntaje(rel: dict, otro: int) -> float:
    """Pertinencia de una arista para elegir qué hijos se muestran primero."""
    m = _meta(otro)
    cons = min(int(rel.get("en_consideraciones") or 0), 3)
    solo_antecedentes = rel.get("en_antecedentes") and not rel.get("en_consideraciones")
    solo_voto = rel.get("veces") and rel.get("veces") == rel.get("en_salvamento")
    citada = len(_citantes(otro))
    return (2.0 * cons + 0.5 * min(int(rel.get("veces") or 0), 4) + math.log1p(citada)
            + 0.04 * ((m.get("ano") or 1990) - 1990) - (1.5 if solo_antecedentes else 0) - (3 if solo_voto else 0))


def nodo(pid: int, nivel: int, rel: dict | None = None, via: int | None = None) -> dict:
    m = _meta(pid)
    return {
        "id": pid, "corte": m.get("corte_clave"), "radicado": m.get("radicado"), "tipo": m.get("tipo"),
        "sala": m.get("sala"), "fecha": m.get("fecha"), "ano": m.get("ano"), "ponente": m.get("ponente"),
        "tema": " › ".join(t for t in (m.get("tema"), m.get("subtema")) if t and not str(t).startswith(("Otros", "Sin subtema"))),
        "cita": len(_citadas(pid)), "la_citan": len(_citantes(pid)), "decision": decision(pid),
        "nivel": nivel, "rel": rel or {}, "via": via,
    }


# ---------- Hijos de una sentencia en cada modo ----------

def _hijos_cita(pid: int, lado: str, vistos: set[int]) -> list[tuple[int, dict]]:
    lista = _citadas(pid) if lado == "izq" else _citantes(pid)
    hijos = [(o, dict(rel)) for o, rel in lista if o not in vistos]
    hijos.sort(key=lambda h: -_puntaje(h[1], h[0]))
    return hijos


def _fecha(pid: int) -> str:
    m = _meta(pid)
    return m.get("fecha") or (f"{m['ano']}-12-31" if m.get("ano") else "9999")


def _hijos_tema(pid: int, consulta: str, vistos: set[int], corte: str) -> list[tuple[int, dict]]:
    """Anteriores que comparten el tema: primero las citadas por `pid`, luego las más parecidas."""
    tope = _fecha(pid)
    conn = busqueda.conexion()
    citadas_ant = [(d, dict(rel)) for d, rel in _citadas(pid) if d not in vistos and _fecha(d) < tope]
    hijos: list[tuple[int, dict]] = []
    if citadas_ant and consulta:
        ids = [d for d, _ in citadas_ant]
        try:
            coinciden = {r[0] for r in conn.execute(
                f"SELECT rowid FROM fts WHERE fts MATCH ? AND rowid IN ({','.join('?' * len(ids))})", [consulta, *ids])}
        except Exception:
            coinciden = set()
        for d, rel in sorted(citadas_ant, key=lambda h: -_puntaje(h[1], h[0])):
            if d in coinciden:
                hijos.append((d, {**rel, "tipo": "cita"}))
    if consulta:
        try:
            filas = conn.execute(
                "SELECT p.id FROM fts JOIN providencias p ON p.id = fts.rowid WHERE fts MATCH ? AND p.corte_clave = ? "
                "AND COALESCE(p.fecha, p.ano || '-12-31') < ? ORDER BY bm25(fts, 10.0, 5.0, 3.0, 1.0) LIMIT ?",
                (consulta, corte, tope, MAX_HIJOS)).fetchall()
        except Exception:
            filas = []
        ya = {h[0] for h in hijos}
        for (d,) in filas:
            if d not in vistos and d not in ya and d != pid:
                hijos.append((d, {"tipo": "tema"}))
    return hijos[:MAX_HIJOS]


def consulta_tema(pid: int, q: str = "") -> tuple[str, str]:
    """(consulta FTS, etiqueta legible) del tema que define el árbol «mismo tema»."""
    if q.strip():
        fts = busqueda.a_consulta_fts(q)
        if fts:
            return fts, q.strip()
    f = busqueda.ficha(pid) or {}
    if f.get("corte_clave") == "cc":
        frases = [t for t in (f.get("subtema"), f.get("tema")) if t and not str(t).startswith(("Otros", "Sin subtema"))]
        for frase in frases:
            fts = busqueda.a_consulta_fts(f'"{frase}"')
            if fts:
                return fts, frase
    analisis = fichas.extracto_amplio(busqueda.leer_texto(pid), f.get("corte_clave") or "csj")["analisis"]
    claves = precedentes.palabras_clave(analisis, 6, min_df=150, max_frac=0.25, min_tf=2)
    if not claves:
        return "", ""
    texto = " ".join(claves[:3])
    return busqueda.a_consulta_fts(texto) or "", texto


# ---------- Árbol ----------

def _expandir(padres: list[int], lado: str, modo: str, vistos: set[int], nivel: int, consulta: str, corte: str,
              presupuesto: list[int]) -> dict[int, list[dict]]:
    """Hijos (hasta MAX_HIJOS) de cada padre, sin repetir sentencias ya vistas."""
    salida: dict[int, list[dict]] = {}
    for padre in padres:
        if presupuesto[0] <= 0:
            break
        crudos = _hijos_tema(padre, consulta, vistos, corte) if modo == "tema" else _hijos_cita(padre, lado, vistos)
        # En «mismo tema» cada sentencia toma pocas anteriores (primero las que cita), para que el
        # árbol se ramifique hacia atrás en vez de quedar plano.
        limite = (TEMA_ORIGEN if nivel == 1 else TEMA_RAMA) if modo == "tema" else MAX_HIJOS
        hijos = []
        for h, rel in crudos[:limite]:
            if h in vistos or presupuesto[0] <= 0:
                continue
            vistos.add(h)
            presupuesto[0] -= 1
            hijos.append(nodo(h, nivel, rel, padre))
        # Van en orden de pertinencia: la interfaz muestra las primeras y agrupa el resto.
        salida[padre] = {"hijos": hijos, "total": len(crudos)}
    return salida


def _pendientes(n: dict, lado: str, modo: str, vistos: set[int], consulta: str, corte: str) -> int | None:
    """Cuántos hijos más tendría una hoja (None = puede haber, sin contar)."""
    if modo == "tema":
        return None
    lista = _citadas(n["id"]) if lado == "izq" else _citantes(n["id"])
    return sum(1 for o, _ in lista if o not in vistos)


def arbol(pid: int, modo: str = "cita", niveles: int = 2, q: str = "") -> dict:
    _cargar_indice()
    if not _meta(pid):
        raise ValueError("No se encontró la sentencia.")
    modo = "tema" if modo == "tema" else "cita"
    niveles = max(1, min(int(niveles or 2), 4))
    origen = nodo(pid, 0)
    corte = origen["corte"]
    consulta, etiqueta = consulta_tema(pid, q) if modo == "tema" else ("", "")
    vistos = {pid}
    presupuesto = [MAX_NODOS]
    lados = {}
    for lado in (("izq",) if modo == "tema" else ("izq", "der")):
        raiz = {"id": pid}
        frontera = [raiz]
        for nivel in range(1, niveles + 1):
            exp = _expandir([n["id"] for n in frontera], lado, modo, vistos, nivel, consulta, corte, presupuesto)
            nueva = []
            for n in frontera:
                e = exp.get(n["id"], {"hijos": [], "total": 0})
                n["hijos"] = e["hijos"]
                n["total_hijos"] = e["total"]
                nueva.extend(e["hijos"])
            frontera = nueva
        for hoja in frontera:
            hoja["hijos"] = None
            hoja["pendientes"] = _pendientes(hoja, lado, modo, vistos, consulta, corte)
        lados[lado] = {"hijos": raiz.get("hijos", []), "total": raiz.get("total_hijos", 0)}
    todos = list(vistos)
    anos = [x for x in (_meta(i).get("ano") for i in todos) if x]
    return {
        "modo": modo, "origen": origen, "izquierda": lados.get("izq"), "derecha": lados.get("der"),
        "tema": {"consulta": consulta, "etiqueta": etiqueta} if modo == "tema" else None,
        "resumen": {"citadas": len(_citadas(pid)), "citantes": len(_citantes(pid)), "no_en_base": no_en_base(pid),
                    "rango": [min(anos), max(anos)] if anos else None, "nodos": len(todos),
                    "recortado": presupuesto[0] <= 0},
        "aristas": aristas(todos),
        "visibles_origen": VISIBLES_ORIGEN, "visibles": VISIBLES,
        "red_disponible": citas.disponible(),
    }


def expandir(padres: list[int], lado: str, modo: str, visibles: list[int], origen: int, q: str = "") -> dict:
    """Carga el nivel siguiente bajo las hojas indicadas (botones «+N» y «Cargar…»)."""
    _cargar_indice()
    modo = "tema" if modo == "tema" else "cita"
    lado = "der" if lado == "der" and modo == "cita" else "izq"
    vistos = set(int(v) for v in visibles) | {int(origen)}
    padres = [int(p) for p in padres if _meta(int(p))][:80]
    consulta = consulta_tema(int(origen), q)[0] if modo == "tema" else ""
    corte = _meta(int(origen)).get("corte_clave")
    presupuesto = [MAX_NODOS]
    nivel_de = {p: 0 for p in padres}
    exp = _expandir(padres, lado, modo, vistos, 0, consulta, corte, presupuesto)
    salida = {}
    for padre, e in exp.items():
        for h in e["hijos"]:
            h["nivel"] = nivel_de[padre] + 1  # la interfaz lo corrige con el nivel real del padre
            h["hijos"] = None
            h["pendientes"] = _pendientes(h, lado, modo, vistos, consulta, corte)
        salida[str(padre)] = e
    return {"hijos": salida, "aristas": aristas(list(vistos))}


def aristas(ids: list[int]) -> list[list[int]]:
    """Todas las citas entre las sentencias dadas: [[cita, citada], …]."""
    conjunto = set(ids)
    salida = []
    for i in ids:
        for d, _ in _citadas(i):
            if d in conjunto:
                salida.append([i, d])
    return salida


def contexto(origen: int, destino: int, maximo: int = 3) -> list[dict]:
    """Fragmentos literales donde `origen` cita a `destino` (con sección y si está en nota)."""
    if not _meta(origen) or not _meta(destino):
        return []
    texto = busqueda.leer_texto(origen)
    if _meta(origen)["corte_clave"] == "csj":
        texto = reflujo_pdf(texto)
    claves = set(_claves_destino(destino))
    salida, vistos = [], set()
    for c in citas.extraer(texto, _meta(origen)["radicado"]):
        if (c.corte, c.radicado) not in claves:
            continue
        frag = citas.contexto(texto, c)
        if frag in vistos:
            continue
        vistos.add(frag)
        salida.append({"texto": frag, "en_nota": c.en_nota, "seccion": c.seccion})
        if len(salida) >= maximo:
            break
    return salida


def detalle(pid: int, origen: int | None = None) -> dict:
    """Datos para el panel lateral: ficha, decisión y, si hay origen, cómo se citan entre sí."""
    _cargar_indice()
    f = busqueda.ficha(pid)
    if not f:
        raise ValueError("No se encontró la sentencia.")
    datos = {**nodo(pid, 0), "resumen": f.get("resumen"), "radicacion": f.get("radicacion"),
             "no_en_base": no_en_base(pid)}
    if origen and int(origen) != pid:
        origen = int(origen)
        datos["la_cita_el_origen"] = contexto(origen, pid)
        datos["cita_al_origen"] = contexto(pid, origen)
    return datos
