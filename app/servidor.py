"""Servidor local de Polaris, buscador de jurisprudencia (creado por Christian David Zúñiga Villarreal).

    python -m app.servidor            # solo este computador (http://localhost:8000)
    python -m app.servidor --red      # también otros equipos de la misma red
"""

from __future__ import annotations

import argparse
import re
import socket
import threading
import webbrowser
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import arbol, busqueda, casos, citas, config, exportar, ia, informes, lineas, precedentes
from .texto import a_html, reflujo_pdf

WEB_DIR = config.APP_DIR / "web"
app = FastAPI(title="Polaris", description="Buscador de jurisprudencia creado por Christian David Zúñiga Villarreal.", docs_url="/api/docs", redoc_url=None)


@app.middleware("http")
async def sin_copias_viejas(request: Request, call_next):
    # Sin esto, el navegador sigue usando por días los estilos y scripts anteriores a una
    # actualización (los guarda por su cuenta) y la pantalla nueva se ve rota.
    respuesta = await call_next(request)
    if not request.url.path.startswith("/api/"):
        respuesta.headers["Cache-Control"] = "no-cache"
    return respuesta

def _lista(valor: list[str] | None) -> list[str]:
    return [v for v in (valor or []) if v]


@app.get("/api/estado")
def estado():
    if not config.DB_PATH.exists():
        return {"lista": False, "mensaje": "Aún no se ha preparado la base. Ejecuta actualizar.bat."}
    return {"lista": True, **busqueda.estadisticas(), "ia": ia.estado()}


@app.get("/api/buscar")
def buscar(
    q: str = "",
    corte: Annotated[list[str] | None, Query()] = None,
    sala: Annotated[list[str] | None, Query()] = None,
    tipo: Annotated[list[str] | None, Query()] = None,
    area: Annotated[list[str] | None, Query()] = None,
    tema: Annotated[list[str] | None, Query()] = None,
    subtema: Annotated[list[str] | None, Query()] = None,
    ponente: Annotated[list[str] | None, Query()] = None,
    desde: int | None = None,
    hasta: int | None = None,
    orden: str = "relevancia",
    pagina: int = Query(1, ge=1, le=500),
):
    b = busqueda.Busqueda(
        q=q, corte=_lista(corte), sala=_lista(sala), tipo=_lista(tipo), area=_lista(area), tema=_lista(tema),
        subtema=_lista(subtema), ponente=_lista(ponente), desde=desde, hasta=hasta, orden=orden, pagina=pagina,
    )
    try:
        resultado = busqueda.buscar(b)
    except Exception as exc:  # consulta FTS mal formada u otro error de SQLite
        raise HTTPException(400, f"No se pudo interpretar la búsqueda: {exc}") from exc
    resultado["exactas"] = busqueda.buscar_radicado(q) if q and len(q) < 40 and pagina == 1 else []
    return resultado


@app.get("/api/providencia/{pid}")
def ver(pid: int, q: str = ""):
    p = busqueda.providencia(pid)
    if not p:
        raise HTTPException(404, "No existe esa providencia.")
    texto = p.pop("texto")
    p["html"], p["indice"] = a_html(reflujo_pdf(texto) if p["corte_clave"] == "csj" else texto)
    p["terminos"] = busqueda.terminos_resaltado(q)
    return p


@app.get("/api/providencia/{pid}/md")
def descargar_md(pid: int):
    p = busqueda.providencia(pid)
    if not p:
        raise HTTPException(404, "No existe esa providencia.")
    nombre = re.sub(r"[^\w\-]+", "_", p["radicado"]) + ".md"
    encabezado = f"# {p['radicado']}\n\n- Corte: {p['corte']}\n- Sala: {p['sala']}\n- Fecha: {p['fecha'] or p['ano']}\n- Ponente: {p['ponente']}\n\n---\n\n"
    texto = reflujo_pdf(p["texto"]) if p["corte_clave"] == "csj" else p["texto"]
    return PlainTextResponse(
        encabezado + texto,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{nombre}"'},
    )


# ---------- IA (configuración: solo desde este mismo computador) ----------

def _solo_local(request: Request) -> None:
    if request.client and request.client.host not in ("127.0.0.1", "::1", "localhost", "testclient"):
        raise HTTPException(403, "La configuración de la IA solo se puede cambiar en el computador donde corre el buscador.")


class ConfigIA(BaseModel):
    clave: str | None = None
    modelo: str | None = None
    borrar_clave: bool = False


@app.get("/api/ia/estado")
def ia_estado(request: Request):
    host = request.client.host if request.client else ""
    return {**ia.estado(), "puede_configurar": host in ("127.0.0.1", "::1", "localhost", "testclient")}


@app.post("/api/ia/config")
def ia_config(datos: ConfigIA, request: Request):
    _solo_local(request)
    try:
        return ia.guardar_config(datos.clave, datos.modelo, datos.borrar_clave)
    except ia.ErrorIA as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/api/ia/probar")
def ia_probar(request: Request):
    _solo_local(request)
    try:
        return ia.probar()
    except ia.ErrorIA as exc:
        raise HTTPException(400, str(exc)) from exc


# ---------- Usuarios y casos ----------

class NuevoUsuario(BaseModel):
    nombre: str


class DatosCaso(BaseModel):
    usuario_id: int
    titulo: str | None = None
    descripcion: str | None = None
    pretensiones: str | None = None
    cortes: list[str] | None = None
    desde: int | None = None
    hasta: int | None = None
    archivado: int | None = None
    posicion: str | None = None
    recientes: int | None = None


class Analizar(BaseModel):
    usuario_id: int
    amplitud: str = "normal"


class Guardar(BaseModel):
    usuario_id: int
    corte_clave: str
    radicado: str
    estado: str = "precedente"
    nota: str | None = None
    datos: dict | None = None


def _caso_o_404(caso_id: int) -> dict:
    caso = casos.obtener_caso(caso_id)
    if not caso:
        raise HTTPException(404, "No existe ese caso.")
    return caso


@app.get("/api/usuarios")
def listar_usuarios():
    return casos.usuarios()


@app.post("/api/usuarios")
def nuevo_usuario(datos: NuevoUsuario):
    try:
        return casos.crear_usuario(datos.nombre)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.get("/api/casos")
def listar_casos(usuario: int, archivados: bool = False):
    return casos.listar_casos(usuario, archivados)


@app.post("/api/casos")
def nuevo_caso(datos: DatosCaso):
    if not casos.usuario(datos.usuario_id):
        raise HTTPException(400, "Usuario desconocido.")
    return casos.crear_caso(datos.usuario_id, datos.model_dump(exclude={"usuario_id"}))


def _guardadas_con_fichas(caso_id: int) -> list[dict]:
    salida = []
    for g in casos.guardadas(caso_id):
        pid = busqueda.id_por_radicado(g["corte_clave"], g["radicado"])
        ficha = busqueda.ficha(pid) if pid else None
        salida.append({**g, "id": pid, "ficha": ficha})
    return salida


@app.get("/api/casos/{caso_id}")
def ver_caso(caso_id: int):
    caso = _caso_o_404(caso_id)
    lista = casos.analisis_del_caso(caso_id)
    ultimo = next((a for a in lista if a["estado"] != "error"), lista[0] if lista else None)
    return {
        "caso": caso,
        "usuario": casos.usuario(caso["usuario_id"]),
        "guardadas": _guardadas_con_fichas(caso_id),
        "analisis": lista,
        "ultimo": precedentes.con_ids(casos.obtener_analisis(ultimo["id"])) if ultimo else None,
        "historial": casos.historial(caso_id),
    }


@app.put("/api/casos/{caso_id}")
def editar_caso(caso_id: int, datos: DatosCaso):
    _caso_o_404(caso_id)
    return casos.actualizar_caso(caso_id, datos.usuario_id, datos.model_dump(exclude={"usuario_id"}, exclude_none=True))


@app.delete("/api/casos/{caso_id}")
def borrar_caso(caso_id: int):
    _caso_o_404(caso_id)
    casos.eliminar_caso(caso_id)
    return {"ok": True}


@app.post("/api/casos/{caso_id}/analizar")
def analizar(caso_id: int, datos: Analizar):
    _caso_o_404(caso_id)
    try:
        return {"analisis_id": precedentes.iniciar(caso_id, datos.usuario_id, datos.amplitud)}
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.get("/api/analisis/{analisis_id}")
def ver_analisis(analisis_id: int):
    a = casos.obtener_analisis(analisis_id)
    if not a:
        raise HTTPException(404, "No existe ese análisis.")
    return precedentes.con_ids(a)


@app.put("/api/casos/{caso_id}/guardadas")
def guardar(caso_id: int, datos: Guardar):
    _caso_o_404(caso_id)
    if datos.estado not in ("precedente", "descartada"):
        raise HTTPException(400, "Estado no válido.")
    casos.guardar_sentencia(caso_id, datos.usuario_id, datos.corte_clave, datos.radicado, datos.estado, datos.nota, datos.datos)
    return {"ok": True, "guardadas": _guardadas_con_fichas(caso_id)}


@app.delete("/api/casos/{caso_id}/guardadas")
def quitar(caso_id: int, usuario_id: int, corte_clave: str, radicado: str):
    _caso_o_404(caso_id)
    casos.quitar_sentencia(caso_id, usuario_id, corte_clave, radicado)
    return {"ok": True, "guardadas": _guardadas_con_fichas(caso_id)}


@app.get("/api/casos/{caso_id}/informe")
def informe(caso_id: int):
    caso = _caso_o_404(caso_id)
    texto = informes.informe_md(caso, _guardadas_con_fichas(caso_id), casos.analisis_del_caso(caso_id))
    import unicodedata
    nombre = "".join(c for c in unicodedata.normalize("NFD", caso["titulo"]) if unicodedata.category(c) != "Mn")
    nombre = re.sub(r"[^A-Za-z0-9\-]+", "_", nombre)[:60] or "caso"
    return PlainTextResponse(texto, media_type="text/markdown; charset=utf-8",
                             headers={"Content-Disposition": f'attachment; filename="{nombre}.md"'})


# ---------- Red de citas ----------

_construccion_citas = {"en_curso": False, "hechas": 0, "total": 0, "error": None, "resultado": None}


@app.get("/api/citas/estado")
def citas_estado():
    meta = {}
    conn = citas.conexion()
    if conn:
        meta = {r["clave"]: r["valor"] for r in conn.execute("SELECT clave, valor FROM meta")}
    return {"disponible": citas.disponible(), "meta": meta, **_construccion_citas}


@app.post("/api/citas/construir")
def citas_construir():
    if _construccion_citas["en_curso"]:
        return _construccion_citas

    def trabajo():
        _construccion_citas.update(en_curso=True, hechas=0, total=busqueda.total_sentencias(), error=None)
        try:
            _construccion_citas["resultado"] = citas.construir(
                lambda n, t: _construccion_citas.update(hechas=n, total=t))
        except Exception as exc:  # se informa en el estado
            _construccion_citas["error"] = str(exc)
        finally:
            _construccion_citas["en_curso"] = False

    threading.Thread(target=trabajo, daemon=True, name="red-de-citas").start()
    return {**_construccion_citas, "en_curso": True}


# ---------- Líneas jurisprudenciales ----------

class NuevaLinea(BaseModel):
    usuario_id: int
    modo: str
    entrada: str
    cortes: list[str] | None = None
    desde: int | None = None
    hasta: int | None = None


class EditarLinea(BaseModel):
    titulo: str | None = None
    problema: str | None = None
    polo_a: str | None = None
    polo_b: str | None = None
    patron_factico: str | None = None
    arquimedicas: dict[str, str] | None = None
    cortes: list[str] | None = None
    desde: int | None = None
    hasta: int | None = None
    profundidad: int | None = None


class ConstruirLinea(BaseModel):
    amplitud: str = "normal"
    replantear: bool = False


def _linea_o_404(linea_id: int) -> dict:
    linea = casos.obtener_linea(linea_id)
    if not linea:
        raise HTTPException(404, "No existe esa línea.")
    return linea


@app.get("/api/lineas")
def listar_lineas(usuario: int):
    return casos.listar_lineas(usuario)


@app.post("/api/lineas")
def nueva_linea(datos: NuevaLinea):
    if datos.modo not in ("tema", "sentencia"):
        raise HTTPException(400, "Modo no válido.")
    if len(datos.entrada.strip()) < (3 if datos.modo == "sentencia" else 15):
        raise HTTPException(400, "Escribe el problema jurídico con más detalle." if datos.modo == "tema" else "Escribe el radicado.")
    if not casos.usuario(datos.usuario_id):
        raise HTTPException(400, "Usuario desconocido.")
    cortes = [c for c in (datos.cortes or ["csj", "cc"]) if c in ("csj", "cc")] or ["csj", "cc"]
    linea = casos.crear_linea(datos.usuario_id, datos.modo, datos.entrada,
                              {"cortes": cortes, "desde": datos.desde, "hasta": datos.hasta, "profundidad": 2})
    lineas.iniciar_planteamiento(linea["id"])
    return casos.obtener_linea(linea["id"])


@app.get("/api/lineas/{linea_id}")
def ver_linea(linea_id: int):
    return lineas.con_ids(_linea_o_404(linea_id))


@app.put("/api/lineas/{linea_id}")
def editar_linea(linea_id: int, datos: EditarLinea):
    linea = _linea_o_404(linea_id)
    plan = linea["planteamiento"]
    cambios = datos.model_dump(exclude_none=True)
    titulo = cambios.pop("titulo", None)
    if "arquimedicas" in cambios:
        validas = {}
        for corte, rad in cambios["arquimedicas"].items():
            if not rad:
                continue
            resuelta = lineas.resolver_entrada(rad)
            if not resuelta or resuelta[0] != corte:
                raise HTTPException(400, f"No se encontró «{rad}» en la base de esa corte.")
            validas[corte] = resuelta[1]
        cambios["arquimedicas"] = validas
    plan.update(cambios)
    campos = {"planteamiento": plan}
    if titulo:
        campos["titulo"] = titulo.strip()[:200]
    casos.actualizar_linea(linea_id, **campos)
    return casos.obtener_linea(linea_id)


@app.post("/api/lineas/{linea_id}/construir")
def construir_linea(linea_id: int, datos: ConstruirLinea):
    linea = _linea_o_404(linea_id)
    if linea["estado"] in ("planteando", "construyendo"):
        raise HTTPException(409, "La línea ya se está procesando.")
    if datos.replantear:
        lineas.iniciar_planteamiento(linea_id)
    else:
        lineas.iniciar_construccion(linea_id, datos.amplitud)
    return casos.obtener_linea(linea_id)


@app.delete("/api/lineas/{linea_id}")
def borrar_linea(linea_id: int):
    _linea_o_404(linea_id)
    casos.eliminar_linea(linea_id)
    return {"ok": True}


@app.get("/api/lineas/{linea_id}/word")
def linea_word(linea_id: int):
    linea = _linea_o_404(linea_id)
    if linea["estado"] != "lista":
        raise HTTPException(400, "La línea todavía no está construida.")
    contenido, nombre = exportar.linea_docx(linea)
    return Response(contenido, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    headers={"Content-Disposition": f'attachment; filename="{nombre}"'})


@app.get("/api/lineas/{linea_id}/excel")
def linea_excel(linea_id: int):
    linea = _linea_o_404(linea_id)
    if linea["estado"] != "lista":
        raise HTTPException(400, "La línea todavía no está construida.")
    contenido, nombre = exportar.linea_xlsx(linea)
    return Response(contenido, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{nombre}"'})


# ---------- Línea de precedentes (árbol de citas, sin IA) ----------

def _requiere_citas() -> None:
    if not citas.disponible():
        raise HTTPException(409, "Falta preparar la red de citas. Vaya a la pestaña Líneas y pulse «Preparar red de citas» "
                                 "(unos 8 minutos, una sola vez).")


@app.get("/api/precedentes/{pid}")
def precedentes_arbol(pid: int, modo: str = "cita", niveles: int = 2, q: str = ""):
    _requiere_citas()
    try:
        return arbol.arbol(pid, modo, niveles, q)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc


class Expansion(BaseModel):
    origen: int
    padres: list[int]
    lado: str = "izq"
    modo: str = "cita"
    visibles: list[int] = []
    q: str = ""


@app.post("/api/precedentes/expandir")
def precedentes_expandir(datos: Expansion):
    _requiere_citas()
    return arbol.expandir(datos.padres, datos.lado, datos.modo, datos.visibles, datos.origen, datos.q)


@app.get("/api/precedentes/detalle/{pid}")
def precedentes_detalle(pid: int, origen: int | None = None):
    _requiere_citas()
    try:
        return arbol.detalle(pid, origen)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc


def _con_version(m: re.Match) -> str:
    archivo = WEB_DIR / m.group(2)
    version = int(archivo.stat().st_mtime) if archivo.exists() else 0
    return f'{m.group(1)}="{m.group(2)}?v={version}"'


@app.get("/")
def inicio():
    # Cada estilo, script e imagen lleva su versión en la dirección: tras una actualización,
    # el navegador pide los archivos nuevos en vez de usar los que tenía guardados.
    html = (WEB_DIR / "index.html").read_text(encoding="utf-8")
    html = re.sub(r'(href|src)="([\w\-]+\.(?:css|js|svg|png|ico))"', _con_version, html)
    return HTMLResponse(html, headers={"Cache-Control": "no-cache"})


app.mount("/", StaticFiles(directory=WEB_DIR), name="web")


def ip_local() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def main() -> None:
    import uvicorn

    parser = argparse.ArgumentParser(description="Polaris: buscador de jurisprudencia")
    parser.add_argument("--red", action="store_true", help="Permitir acceso desde otros equipos de la red local.")
    parser.add_argument("--puerto", type=int, default=config.PUERTO)
    parser.add_argument("--no-abrir", action="store_true", help="No abrir el navegador automáticamente.")
    args = parser.parse_args()

    casos.marcar_interrumpidos()
    casos.marcar_lineas_interrumpidas()
    if not config.DB_PATH.exists():
        print("\nTodavía no está la base de datos. Ejecuta primero actualizar.bat\n")
    host = "0.0.0.0" if args.red else config.HOST
    url = f"http://localhost:{args.puerto}"
    print(f"\n  Polaris (creado por Christian David Zúñiga Villarreal)")
    print(f"  Listo en {url}")
    if args.red:
        print(f"  Desde otros equipos de la red: http://{ip_local()}:{args.puerto}")
    print("  Para cerrarlo, cierra esta ventana (o Ctrl+C).\n")
    if not args.no_abrir:
        threading.Timer(1.5, lambda: webbrowser.open(url)).start()
    uvicorn.run(app, host=host, port=args.puerto, log_level="warning")


if __name__ == "__main__":
    main()
