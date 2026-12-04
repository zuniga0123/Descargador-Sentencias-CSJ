"use strict";
// Línea de precedentes: árbol interactivo de citas alrededor de una sentencia (capa determinista, sin IA).
// «Cita a»: a la izquierda lo que cita la sentencia de origen; a la derecha, quienes la citan.
// «Mismo tema»: hacia atrás, las anteriores que comparten el tema analizado.
// El árbol abierto vive en la URL (?arbol=id&amodo=tema) para que Atrás funcione al recentrar.

const AR = { W: 152, H: 44, WO: 196, HO: 78, FILA: 52, PASO: 200, GAP: 48, PILL: 28, MARGEN: 70 };
let ar = null;          // estado del árbol abierto
let arTip = null;       // temporizador del recuadro de ayuda
let pilaAr = [];        // sentencias de origen anteriores (para «← Atrás» al recentrar)
let arSinTip = null;    // caja recién pulsada: sin recuadro de ayuda hasta que el ratón salga

function fechaCortaAr(f, ano) {
  if (!f) return ano ? String(ano) : "—";
  const [a, m, d] = f.split("-");
  return `${d}/${m}/${a}`;
}
function fechaLargaAr(f, ano) {
  return f ? new Date(f + "T12:00").toLocaleDateString("es-CO", { day: "numeric", month: "long", year: "numeric" }) : (ano || "—");
}

// ---------- Apertura y cierre ----------

function abrirArbol(id) {
  const modal = $("#arbol");
  const modo = estado.amodo === "tema" ? "tema" : "cita";
  modal.hidden = false;
  document.body.style.overflow = "hidden";
  if (pilaAr.length && pilaAr[pilaAr.length - 1] == id) pilaAr.pop();
  if (ar && ar.origen == id && ar.modo === modo && ar.datos) return;
  const q = ar && ar.modo === "tema" && ar.q ? ar.q : (estado.q || "");
  cargarArbol(+id, modo, q);
}

function cerrarArbol(actualizarURL = true) {
  if ($("#arbol").hidden) return;
  $("#arbol").hidden = true;
  ocultarTipAr();
  if ($("#lector").hidden) document.body.style.overflow = "";
  if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
  if (actualizarURL && estado.arbol) navegar({ arbol: "", amodo: "" });
}

function marcasDeLinea() {
  // Si se abre desde una línea jurisprudencial, se marcan sus sentencias con la posición (1 a 5).
  const marcas = new Map();
  if (estado.vista !== "linea" || typeof lineaActual === "undefined" || !lineaActual?.resultado) return marcas;
  for (const s of lineaActual.resultado.sentencias || []) marcas.set(s.id, { posicion: s.posicion, clase: s.clase });
  return marcas;
}

async function cargarArbol(origen, modo, q, niveles = 2) {
  const previo = ar;
  ar = {
    origen, modo, q, niveles, datos: null, n: new Map(), raiz: {}, aristas: new Set(), sel: null,
    s: previo?.s || 0.95, tx: 0, ty: 0, pos: new Map(), marcas: marcasDeLinea(), primera: true,
  };
  $("#arbol-detalle").hidden = true;
  ocultarTipAr();
  pintarMarcoArbol();
  $("#arbol-lienzo").classList.add("cargando");
  try {
    const d = await api(`api/precedentes/${origen}?modo=${modo}&niveles=${niveles}&q=${encodeURIComponent(modo === "tema" ? q : "")}`);
    if (ar.origen !== origen || ar.modo !== modo) return;
    ar.datos = d;
    ar.n.set(d.origen.id, { ...d.origen, lado: null, padre: null, hijos: null });
    for (const lado of ["izq", "der"]) {
      const bloque = lado === "izq" ? d.izquierda : d.derecha;
      if (!bloque) continue;
      ar.raiz[lado] = { id: d.origen.id, hijos: bloque.hijos.map(h => h.id), total: bloque.total, mostrar: d.visibles_origen, abierto: true };
      incorporar(bloque.hijos, lado, d.origen.id);
    }
    d.aristas.forEach(([a, b]) => ar.aristas.add(`${a}>${b}`));
    if (modo === "tema" && d.tema) ar.q = d.tema.etiqueta || q;
    pintarMarcoArbol();
    dibujarArbol();
  } catch (err) {
    $("#arbol-mundo").style.transform = "none";
    $("#arbol-mundo").innerHTML = `<div class="arbol-error">${esc(err.message)}</div>`;
  } finally {
    $("#arbol-lienzo").classList.remove("cargando");
  }
}

function incorporar(lista, lado, padre) {
  for (const h of lista || []) {
    const previo = ar.n.get(h.id);
    if (previo && previo.lado) continue;
    ar.n.set(h.id, {
      ...h, lado, padre, abierto: true, mostrar: ar.datos?.visibles || 3,
      hijos: Array.isArray(h.hijos) ? h.hijos.map(x => x.id) : null, total: h.total_hijos ?? null,
    });
    if (Array.isArray(h.hijos)) incorporar(h.hijos, lado, h.id);
  }
}

// ---------- Marco (cabecera, resumen, controles) ----------

function pintarMarcoArbol() {
  const d = ar.datos, o = d?.origen;
  const r = d?.resumen;
  $("#arbol-resumen").innerHTML = `
    <div class="arbol-cifras">
      ${o ? `<a href="#" class="arbol-rad" data-ver-ar="${o.id}" title="Abrir la sentencia">${esc(o.radicado)}</a>` : `<span class="meta">Cargando…</span>`}
      ${r ? `<span class="pastilla"><b>${num(r.citadas)}</b> citadas</span>
        <span class="pastilla"><b>${num(r.citantes)}</b> citantes</span>
        ${r.rango ? `<span class="pastilla"><b>${r.rango[0]}–${r.rango[1]}</b> rango temporal</span>` : ""}
        ${r.no_en_base ? `<span class="pastilla suave" title="Sentencias citadas que no están en la base (anteriores a la cobertura, de otras salas o cortes)"><b>${num(r.no_en_base)}</b> citadas fuera de la base</span>` : ""}
        ${o.decision ? `<span class="pastilla decision">Decisión: ${esc(o.decision)}</span>` : ""}` : ""}
      ${pilaAr.length ? `<button type="button" class="enlace" id="ar-atras" title="Volver a la sentencia anterior">← Volver a ${esc(nodoAr(pilaAr[pilaAr.length - 1])?.radicado || "la anterior")}</button>` : ""}
    </div>
    <div class="arbol-modos">
      <div class="segmentado" role="tablist">
        <button type="button" data-ar-modo="cita" aria-pressed="${ar.modo === "cita"}">Cita a</button>
        <button type="button" data-ar-modo="tema" aria-pressed="${ar.modo === "tema"}">Mismo tema</button>
      </div>
      ${ar.modo === "tema" ? `<form id="ar-tema" class="ar-tema">
        <label>Tema analizado <input id="ar-q" value="${esc(ar.q || "")}" placeholder="Términos del tema (vacío: los toma de la sentencia)"></label>
        <button type="submit">Aplicar</button></form>` : ""}
    </div>`;
  $$("[data-ar-modo]").forEach(b => b.onclick = () => {
    if (b.dataset.arModo === ar.modo) return;
    navegar({ arbol: ar.origen, amodo: b.dataset.arModo === "tema" ? "tema" : "" }, { reemplazar: true });
  });
  const ft = $("#ar-tema");
  if (ft) ft.onsubmit = ev => { ev.preventDefault(); cargarArbol(ar.origen, "tema", $("#ar-q").value.trim()); };
  const atras = $("#ar-atras");
  if (atras) atras.onclick = () => history.back();
  $$("[data-ver-ar]").forEach(a => a.onclick = ev => { ev.preventDefault(); navegar({ ver: a.dataset.verAr }); });

  const tema = ar.modo === "tema";
  $("#arbol-sub").textContent = tema
    ? "«Mismo tema»: un árbol hacia atrás con las sentencias anteriores que comparten el tema analizado. Primero las que la sentencia cita; con línea punteada, las que solo coinciden en el tema."
    : "«Cita a»: la sentencia central cita hacia la izquierda (las fuentes que usó) y es citada hacia la derecha (por quienes la usaron después).";
  $(".ar-titulo-izq .titulo").textContent = tema ? "Anteriores del mismo tema" : "Sentencias citadas por la origen";
  $("#ar-cargar-izq").textContent = tema ? "‹ Cargar anteriores del tema" : "‹ Cargar citadas anteriores";
  $("#ar-cargar-der").hidden = tema;
  $(".ar-titulo-der").hidden = tema;
  $("#ar-ley-tema").hidden = !tema;
  $("#ar-ley-pos").hidden = !ar.marcas.size;
}

// ---------- Árbol visible ----------

function nodoAr(id) { return ar.n.get(+id); }

function hijosDe(lado, id) {
  if (id === ar.origen) return ar.raiz[lado];
  return nodoAr(id);
}

// Ítems visibles bajo un padre: las primeras por pertinencia (ordenadas por fecha) y un grupo con el resto.
function visiblesDe(contenedor) {
  if (!contenedor || !contenedor.abierto || !contenedor.hijos?.length) return [];
  const ids = contenedor.hijos;
  const porFecha = (a, b) => (nodoAr(b)?.fecha || "").localeCompare(nodoAr(a)?.fecha || "");
  if (ids.length <= contenedor.mostrar + 1) return [...ids].sort(porFecha).map(id => ({ tipo: "n", id }));
  const vis = ids.slice(0, contenedor.mostrar).sort(porFecha).map(id => ({ tipo: "n", id }));
  const ocultos = ids.slice(contenedor.mostrar);
  const anos = ocultos.map(i => nodoAr(i)?.ano).filter(Boolean);
  vis.push({ tipo: "grupo", padre: contenedor.id, n: ocultos.length, desde: Math.min(...anos), hasta: Math.max(...anos) });
  return vis;
}

function filas(lado, id) {
  const items = visiblesDe(hijosDe(lado, id));
  if (!items.length) return 1;
  return items.reduce((s, it) => s + (it.tipo === "n" ? filas(lado, it.id) : 1), 0);
}

function colX(lado, nivel) {
  return lado === "izq" ? -AR.WO / 2 - AR.GAP - AR.W - (nivel - 1) * AR.PASO : AR.WO / 2 + AR.GAP + (nivel - 1) * AR.PASO;
}

// Ubica recursivamente; devuelve el centro vertical del padre.
function ubicar(lado, id, nivel, arriba, salida) {
  const items = visiblesDe(hijosDe(lado, id));
  let y = arriba;
  const centros = [];
  for (const it of items) {
    if (it.tipo === "n") {
      const alto = filas(lado, it.id) * AR.FILA;
      const c = ubicar(lado, it.id, nivel + 1, y, salida);
      salida.nodos.push({ id: it.id, lado, nivel, x: colX(lado, nivel), y: c - AR.H / 2, w: AR.W, h: AR.H, padre: id });
      centros.push(c);
      y += alto;
    } else {
      const c = y + AR.FILA / 2;
      salida.grupos.push({ ...it, lado, nivel, x: colX(lado, nivel) + 8, y: c - AR.PILL / 2, w: AR.W - 16, h: AR.PILL });
      centros.push(c);
      y += AR.FILA;
    }
  }
  return centros.length ? (centros[0] + centros[centros.length - 1]) / 2 : arriba + AR.FILA / 2;
}

function maquetar() {
  const salida = { nodos: [], grupos: [] };
  for (const lado of ["izq", "der"]) {
    if (!ar.raiz[lado]) continue;
    const total = filas(lado, ar.origen) * AR.FILA;
    const tmp = { nodos: [], grupos: [] };
    const centro = ubicar(lado, ar.origen, 1, 0, tmp);
    // El centro de cada lado queda a la altura de la sentencia de origen (y = 0).
    tmp.nodos.forEach(n => (n.y -= centro));
    tmp.grupos.forEach(g => (g.y -= centro));
    salida.nodos.push(...tmp.nodos);
    salida.grupos.push(...tmp.grupos);
    void total;
  }
  salida.origen = { id: ar.origen, x: -AR.WO / 2, y: -AR.HO / 2, w: AR.WO, h: AR.HO };
  return salida;
}

function codo(x1, y1, xm, x2, y2) {
  if (Math.abs(y2 - y1) < 1) return `M${x1} ${y1}H${x2}`;
  const r = Math.min(8, Math.abs(y2 - y1) / 2), sy = y2 > y1 ? 1 : -1;
  const d1 = xm > x1 ? 1 : -1, d2 = x2 > xm ? 1 : -1;
  return `M${x1} ${y1}H${xm - d1 * r}Q${xm} ${y1} ${xm} ${y1 + sy * r}V${y2 - sy * r}Q${xm} ${y2} ${xm + d2 * r} ${y2}H${x2}`;
}

function dibujarArbol() {
  if (!ar?.datos) return;
  const m = maquetar();
  const todos = [m.origen, ...m.nodos, ...m.grupos];
  const minX = Math.min(...todos.map(t => t.x)) - AR.MARGEN, maxX = Math.max(...todos.map(t => t.x + t.w)) + AR.MARGEN;
  const minY = Math.min(...todos.map(t => t.y)) - AR.MARGEN / 2, maxY = Math.max(...todos.map(t => t.y + t.h)) + AR.MARGEN;
  ar.dx = -minX; ar.dy = -minY; ar.ancho = maxX - minX; ar.alto = maxY - minY;
  ar.pos = new Map([[m.origen.id, m.origen], ...m.nodos.map(n => [n.id, n])]);
  ar.cols = { izq: new Set(m.nodos.filter(n => n.lado === "izq").map(n => n.nivel)), der: new Set(m.nodos.filter(n => n.lado === "der").map(n => n.nivel)) };
  const X = v => v + ar.dx, Y = v => v + ar.dy;

  // Conectores del árbol (hijo → padre).
  let lineas = "";
  const conector = (it, clase, punteada) => {
    const p = ar.pos.get(it.padre);
    const cy = it.y + it.h / 2, py = p.y + p.h / 2;
    const d = it.lado === "izq"
      ? codo(X(it.x + it.w), Y(cy), X(p.x - AR.GAP / 2), X(p.x), Y(py))
      : codo(X(it.x), Y(cy), X(p.x + p.w + AR.GAP / 2), X(p.x + p.w), Y(py));
    return `<path d="${d}" class="${clase}${punteada ? " punteada" : ""}" data-arista="${it.id || ""}"/>`;
  };
  for (const n of m.nodos) {
    const dato = nodoAr(n.id);
    lineas += conector(n, n.nivel === 1 ? "directa" : "indirecta", ar.modo === "tema" && dato?.rel?.tipo === "tema");
  }
  for (const g of m.grupos) lineas += conector({ ...g, id: "" }, "grupo-linea", false);

  const caja = n => {
    const d = nodoAr(n.id);
    const cont = d.hijos;
    let exp = "";
    if (cont && cont.length) exp = `<button type="button" class="expandir" data-exp="${n.id}" title="${d.abierto ? "Contraer" : "Mostrar"}">${d.abierto ? "–" : "+" + cont.length}</button>`;
    else if (!cont && (d.pendientes > 0 || (d.pendientes == null && ar.modo === "tema")))
      exp = `<button type="button" class="expandir por-cargar" data-exp="${n.id}" title="Cargar el nivel siguiente">+${d.pendientes ?? ""}</button>`;
    const marca = ar.marcas.get(n.id);
    const pos = marca?.posicion ? `<span class="ar-pos p${marca.posicion}" title="Posición en la línea (1 = polo A, 5 = polo B)">${marca.posicion}</span>` : "";
    const hito = marca && (marca.clase === "fundadora" || (marca.clase || "").startsWith("hito")) ? " hito" : "";
    return `<div class="anodo ${d.corte} lado-${n.lado} nivel-${n.nivel}${hito}${marca ? " en-linea" : ""}" data-id="${n.id}"
        style="left:${X(n.x)}px;top:${Y(n.y)}px;width:${n.w}px;height:${n.h}px">
      ${exp}${pos}
      <div class="rad">${esc(d.radicado)}</div>
      <div class="sub"><span>${fechaCortaAr(d.fecha, d.ano)}</span><span class="tag">${esc(d.decision || d.tipo || "")}</span></div>
    </div>`;
  };
  const o = ar.datos.origen;
  const marcaO = ar.marcas.get(o.id);
  const html = `
    <svg class="ar-lineas" width="${ar.ancho}" height="${ar.alto}" viewBox="0 0 ${ar.ancho} ${ar.alto}">${lineas}<g id="ar-cruces"></g></svg>
    <div class="anodo origen ${o.corte}" data-id="${o.id}" style="left:${X(m.origen.x)}px;top:${Y(m.origen.y)}px;width:${AR.WO}px;height:${AR.HO}px">
      ${marcaO?.posicion ? `<span class="ar-pos p${marcaO.posicion}">${marcaO.posicion}</span>` : ""}
      <div class="etq">Sentencia origen</div>
      <div class="rad">${esc(o.radicado)}</div>
      <div class="sub"><span>${fechaCortaAr(o.fecha, o.ano)}</span><span class="tag">${esc(o.decision || o.tipo || "")}</span></div>
    </div>
    ${m.nodos.map(caja).join("")}
    ${m.grupos.map(g => `<button type="button" class="ar-grupo" data-grupo="${g.padre}" data-lado="${g.lado}"
        style="left:${X(g.x)}px;top:${Y(g.y)}px;width:${g.w}px;height:${g.h}px" title="Mostrar todas">+${g.n} más · ${g.desde === g.hasta ? g.desde : `${g.desde}–${g.hasta}`}</button>`).join("")}`;
  const mundo = $("#arbol-mundo");
  mundo.style.width = ar.ancho + "px";
  mundo.style.height = ar.alto + "px";
  mundo.innerHTML = html;
  if (ar.primera) { ar.primera = false; vistaInicialAr(); }
  aplicarTransformAr();
  pintarTitulosAr();
  if (ar.sel && ar.pos.has(ar.sel)) resaltarSeleccion(); else if (ar.sel) seleccionarAr(null);
}

// ---------- Encabezados por nivel y avisos ----------

function hojasPendientes(lado) {
  return [...ar.pos.values()].filter(p => p.lado === lado).map(p => nodoAr(p.id))
    .filter(d => !d.hijos && (d.pendientes > 0 || (d.pendientes == null && ar.modo === "tema")));
}

function pintarTitulosAr() {
  const niveles = lado => Math.max(0, ...ar.cols[lado]);
  for (const lado of ["izq", "der"]) {
    const n = niveles(lado);
    const mas = hojasPendientes(lado).length > 0;
    $(`.ar-titulo-${lado} .niveles`).textContent = n ? `${n} ${n === 1 ? "nivel visible" : "niveles visibles"}` : "sin sentencias en la base";
    $(`.ar-titulo-${lado} .hay-mas`).hidden = !mas;
    $(`#ar-cargar-${lado}`).disabled = !mas;
  }
  // Etiquetas de columna que siguen el desplazamiento horizontal y el zoom.
  const cols = [{ x: 0, t: "Origen" }];
  for (const lado of ["izq", "der"]) for (const nv of ar.cols[lado]) cols.push({ x: colX(lado, nv) + AR.W / 2, t: `Nivel ${nv}` });
  $("#arbol-niveles").innerHTML = cols.map(c => `<span style="left:${ar.tx + (c.x + ar.dx) * ar.s}px">${c.t}</span>`).join("");
}

// ---------- Zoom y desplazamiento ----------

function aplicarTransformAr() {
  $("#arbol-mundo").style.transform = `translate(${ar.tx}px, ${ar.ty}px) scale(${ar.s})`;
  $("#ar-zoom").textContent = Math.round(ar.s * 100) + " %";
  if (ar.cols) pintarTitulosAr();
}

function vistaInicialAr() {
  const l = $("#arbol-lienzo").getBoundingClientRect();
  const ajuste = Math.min((l.width - 40) / ar.ancho, (l.height - 40) / ar.alto);
  ar.s = Math.max(0.75, Math.min(0.95, ajuste));  // legible aunque no quepa todo: «Ver todo» lo muestra completo
  centrarOrigenAr();
}

function centrarOrigenAr() {
  const l = $("#arbol-lienzo").getBoundingClientRect();
  ar.tx = l.width / 2 - ar.dx * ar.s;
  ar.ty = l.height / 2 - ar.dy * ar.s;
  aplicarTransformAr();
}

function verTodoAr() {
  const l = $("#arbol-lienzo").getBoundingClientRect();
  ar.s = Math.max(0.2, Math.min(1.2, (l.width - 40) / ar.ancho, (l.height - 40) / ar.alto));
  ar.tx = (l.width - ar.ancho * ar.s) / 2;
  ar.ty = (l.height - ar.alto * ar.s) / 2;
  aplicarTransformAr();
}

function zoomAr(factor, cx, cy) {
  const l = $("#arbol-lienzo").getBoundingClientRect();
  if (cx == null) { cx = l.width / 2; cy = l.height / 2; }
  const s = Math.max(0.2, Math.min(2, ar.s * factor));
  ar.tx = cx - (cx - ar.tx) * (s / ar.s);
  ar.ty = cy - (cy - ar.ty) * (s / ar.s);
  ar.s = s;
  aplicarTransformAr();
}

// ---------- Selección, conexiones y panel de detalle ----------

function ancestrosAr(id) {
  const camino = [];
  let n = nodoAr(id);
  while (n && n.padre != null) { camino.push(n.id); n = nodoAr(n.padre); }
  return camino;
}

function conexionesAr(id) {
  const citan = [], cita = [];
  for (const k of ar.aristas) {
    const [a, b] = k.split(">").map(Number);
    if (b === id && ar.pos.has(a)) citan.push(a);
    if (a === id && ar.pos.has(b)) cita.push(b);
  }
  return { citan, cita };
}

function resaltarSeleccion() {
  const mundo = $("#arbol-mundo");
  const sel = ar.sel;
  $$(".anodo, .ar-grupo, .ar-lineas path", mundo).forEach(e => e.classList.remove("atenuado", "activa", "sel", "conectado"));
  $("#ar-cruces").innerHTML = "";
  if (!sel) { mundo.classList.remove("con-seleccion"); return; }
  mundo.classList.add("con-seleccion");
  const camino = new Set(ancestrosAr(sel));
  const { citan, cita } = conexionesAr(sel);
  const conectados = new Set([sel, ar.origen, ...camino, ...citan, ...cita]);
  $$(".anodo", mundo).forEach(e => {
    const id = +e.dataset.id;
    e.classList.toggle("sel", id === sel);
    e.classList.toggle("conectado", id !== sel && conectados.has(id));
    e.classList.toggle("atenuado", !conectados.has(id));
  });
  $$(".ar-grupo", mundo).forEach(e => e.classList.add("atenuado"));
  $$(".ar-lineas path[data-arista]", mundo).forEach(p => {
    const id = +p.dataset.arista;
    const enCamino = id && (camino.has(id) || nodoAr(id)?.padre === sel);
    p.classList.toggle("activa", !!enCamino);
    p.classList.toggle("atenuado", !enCamino);
  });
  // Citas que cruzan ramas: líneas curvas entre la seleccionada y las demás conectadas.
  const X = v => v + ar.dx, Y = v => v + ar.dy;
  const p0 = ar.pos.get(sel);
  const directas = new Set([nodoAr(sel)?.padre, ...visiblesDe(hijosDe(nodoAr(sel)?.lado, sel)).filter(i => i.tipo === "n").map(i => i.id)]);
  let extra = "";
  for (const otro of [...citan, ...cita]) {
    if (directas.has(otro)) continue;
    const p1 = ar.pos.get(otro);
    if (!p1) continue;
    const a = { x: X(p0.x + p0.w / 2), y: Y(p0.y + p0.h / 2) }, b = { x: X(p1.x + p1.w / 2), y: Y(p1.y + p1.h / 2) };
    const ax = a.x + (b.x > a.x ? p0.w / 2 : -p0.w / 2), bx = b.x + (b.x > a.x ? -p1.w / 2 : p1.w / 2);
    const ay = Math.abs(b.x - a.x) < 10 ? (b.y > a.y ? Y(p0.y + p0.h) : Y(p0.y)) : a.y;
    const by = Math.abs(b.x - a.x) < 10 ? (b.y > a.y ? Y(p1.y) : Y(p1.y + p1.h)) : b.y;
    const sx = Math.abs(b.x - a.x) < 10 ? a.x : ax, ex = Math.abs(b.x - a.x) < 10 ? b.x : bx;
    const cx = (sx + ex) / 2 + (Math.abs(b.x - a.x) < 10 ? 60 : 0);
    extra += `<path d="M${sx} ${ay}C${cx} ${ay} ${cx} ${by} ${ex} ${by}" class="cruce"/>`;
  }
  $("#ar-cruces").innerHTML = extra;
}

function relacionAr(d) {
  if (!d || d.id === ar.origen) return "Sentencia origen";
  const padre = nodoAr(d.padre);
  const via = padre && padre.id !== ar.origen ? padre.radicado : null;
  if (ar.modo === "tema") {
    const base = d.rel?.tipo === "cita" ? `Anterior del mismo tema, citada por ${via || "la sentencia origen"}` : `Anterior del mismo tema, sin cita directa${via ? ` desde ${via}` : ""}`;
    return base;
  }
  if (d.lado === "izq") return via ? `Citada indirectamente por la sentencia origen, a través de ${via}` : "Citada por la sentencia origen";
  return via ? `Cita a ${via}, que lleva a la sentencia origen` : "Cita a la sentencia origen";
}

function detalleRelAr(rel) {
  if (!rel || !rel.veces) return "";
  const partes = [`${rel.veces} ${rel.veces === 1 ? "mención" : "menciones"}`];
  if (rel.en_consideraciones) partes.push("en las consideraciones");
  if (rel.en_nota) partes.push("en nota al pie");
  if (rel.en_antecedentes && !rel.en_consideraciones) partes.push("solo en antecedentes");
  if (rel.en_salvamento && rel.en_salvamento === rel.veces) partes.push("solo en un voto particular");
  return partes.join(" · ");
}

async function seleccionarAr(id) {
  ar.sel = id ? +id : null;
  resaltarSeleccion();
  const panel = $("#arbol-detalle");
  if (!ar.sel) { panel.hidden = true; return; }
  const d = nodoAr(ar.sel);
  panel.hidden = false;
  panel.innerHTML = htmlDetalleAr(d, null);
  conectarDetalleAr(panel);
  try {
    const extra = await api(`api/precedentes/detalle/${d.id}?origen=${ar.origen}`);
    if (ar.sel !== d.id) return;
    panel.innerHTML = htmlDetalleAr(d, extra);
    conectarDetalleAr(panel);
  } catch { /* el panel ya muestra lo básico */ }
}

function htmlDetalleAr(d, extra) {
  const { citan, cita } = conexionesAr(d.id);
  const enlace = id => { const x = nodoAr(id); return `<li><a href="#" data-sel-ar="${id}">${id === ar.origen ? "Sentencia origen" : esc(x.radicado)}</a><span>${fechaCortaAr(x.fecha, x.ano)}</span></li>`; };
  const fragmentos = (lista, titulo, quien) => lista?.length ? `<h4>${titulo}</h4>${lista.map(f => `
      <blockquote class="cita-textual verificada">«${esc(f.texto)}»
        <span class="sello">✓ texto literal${f.en_nota ? " · nota al pie" : ""}${f.seccion && f.seccion !== "otro" ? " · " + esc(f.seccion) : ""}</span>
        <a href="#" data-cita-ar="${quien}" data-cita="${esc(f.texto)}">ver en el texto</a></blockquote>`).join("")}` : "";
  const esOrigen = d.id === ar.origen;
  return `
    <div class="ar-det-cabeza">
      <div><div class="etq">${esOrigen ? "Sentencia origen" : "Sentencia seleccionada"}</div><h3>${esc(d.radicado)}</h3></div>
      <button type="button" class="enlace" id="ar-det-cerrar" aria-label="Cerrar">✕</button>
    </div>
    <div class="ar-fecha"><span class="etq">Fecha</span><b>${esc(fechaLargaAr(d.fecha, d.ano))}</b></div>
    <dl class="ar-datos">
      <dt>Relación con la origen</dt><dd>${esc(relacionAr(d))}</dd>
      ${d.rel?.veces ? `<dt>Cómo se cita</dt><dd>${esc(detalleRelAr(d.rel))}</dd>` : ""}
      ${!esOrigen ? `<dt>Nivel</dt><dd>${d.nivel}</dd>` : ""}
      <dt>Cita en la base</dt><dd>${num(d.cita)} ${d.cita === 1 ? "sentencia" : "sentencias"}</dd>
      <dt>La citan</dt><dd>${num(d.la_citan)} ${d.la_citan === 1 ? "sentencia" : "sentencias"}</dd>
      ${extra?.no_en_base ? `<dt>Fuera de la base</dt><dd>cita ${num(extra.no_en_base)} que no están en la base</dd>` : ""}
      ${d.decision ? `<dt>Decisión</dt><dd>${esc(d.decision)} <span class="meta">(según el resuelve)</span></dd>` : ""}
    </dl>
    <div class="ar-acciones">
      <button type="button" class="primario" data-ver-ar="${d.id}">Ver sentencia completa</button>
      ${!esOrigen ? `<button type="button" data-centrar-ar="${d.id}">Centrar en esta sentencia</button>` : ""}
      <button type="button" data-linea-ar="${d.id}">Construir línea jurisprudencial desde aquí</button>
    </div>
    ${!d.cita ? `<p class="meta">No cita sentencias anteriores de la base.</p>` : ""}
    ${extra ? fragmentos(extra.la_cita_el_origen, "Cómo la cita la sentencia origen", ar.origen) + fragmentos(extra.cita_al_origen, "Cómo cita a la sentencia origen", d.id) : `<p class="meta">Cargando…</p>`}
    ${citan.length || cita.length ? `<h4>Conexiones en el árbol</h4>
      ${citan.length ? `<p class="meta">La citan</p><ul class="ar-conexiones">${citan.map(enlace).join("")}</ul>` : ""}
      ${cita.length ? `<p class="meta">Cita a</p><ul class="ar-conexiones">${cita.map(enlace).join("")}</ul>` : ""}` : ""}
    <dl class="ar-datos ficha">
      <dt>Tipo</dt><dd>${esc(d.tipo || "—")}</dd>
      <dt>Corte</dt><dd>${esc(NOMBRES_CORTE[d.corte] || d.corte)}</dd>
      ${d.sala ? `<dt>Sala</dt><dd>${esc(d.sala)}</dd>` : ""}
      ${d.ponente ? `<dt>Ponente</dt><dd>${esc(d.ponente)}</dd>` : ""}
      ${d.tema ? `<dt>Tema</dt><dd>${esc(d.tema)}</dd>` : ""}
      ${extra?.radicacion ? `<dt>Radicación</dt><dd>${esc(extra.radicacion)}</dd>` : ""}
    </dl>
    ${extra?.resumen ? `<p class="ar-resumen"><b>Síntesis de la relatoría:</b> ${esc(extra.resumen)}</p>` : ""}`;
}

function conectarDetalleAr(panel) {
  $("#ar-det-cerrar", panel).onclick = () => seleccionarAr(null);
  $$("[data-sel-ar]", panel).forEach(a => a.onclick = ev => { ev.preventDefault(); seleccionarAr(a.dataset.selAr); });
  $$("[data-ver-ar]", panel).forEach(b => b.onclick = () => navegar({ ver: b.dataset.verAr }));
  $$("[data-centrar-ar]", panel).forEach(b => b.onclick = () => recentrarAr(b.dataset.centrarAr));
  $$("[data-cita-ar]", panel).forEach(a => a.onclick = ev => {
    ev.preventDefault();
    window.citaLector = a.dataset.cita;
    if (String(estado.ver) === a.dataset.citaAr) irACita(); else navegar({ ver: a.dataset.citaAr });
  });
  $$("[data-linea-ar]", panel).forEach(b => b.onclick = async () => {
    const d = nodoAr(b.dataset.lineaAr);
    const u = await asegurarUsuario();
    if (!u) return;
    try {
      const l = await enviar("POST", "api/lineas", { usuario_id: u.id, modo: "sentencia", entrada: d.radicado, cortes: ["csj", "cc"] });
      cerrarArbol(false);
      navegar({ vista: "linea", linea: l.id, ver: "", arbol: "", amodo: "" });
    } catch (err) { aviso(err.message); }
  });
}

function recentrarAr(id) {
  pilaAr.push(ar.origen);
  navegar({ arbol: +id, amodo: ar.modo === "tema" ? "tema" : "" });
}

// ---------- Expandir y cargar niveles ----------

async function cargarHijosAr(padres, lado) {
  if (!padres.length) return;
  $("#arbol-lienzo").classList.add("cargando");
  try {
    const r = await enviar("POST", "api/precedentes/expandir", {
      origen: ar.origen, padres: padres.slice(0, 80), lado, modo: ar.modo, visibles: [...ar.n.keys()], q: ar.modo === "tema" ? (ar.q || "") : "",
    });
    for (const [padre, e] of Object.entries(r.hijos)) {
      const p = nodoAr(padre);
      if (!p) continue;
      p.hijos = e.hijos.map(h => h.id);
      p.total = e.total;
      p.abierto = true;
      p.pendientes = 0;
      for (const h of e.hijos) {
        if (ar.n.has(h.id)) continue;
        ar.n.set(h.id, { ...h, lado, padre: p.id, nivel: p.nivel + 1, hijos: null, abierto: true, mostrar: ar.datos.visibles });
      }
    }
    r.aristas.forEach(([a, b]) => ar.aristas.add(`${a}>${b}`));
    dibujarArbol();
  } catch (err) { aviso(err.message); }
  finally { $("#arbol-lienzo").classList.remove("cargando"); }
}

function cargarNivelAr(lado) {
  const hojas = hojasPendientes(lado).map(d => d.id);
  if (!hojas.length) { aviso("No hay más sentencias en la base hacia ese lado."); return; }
  cargarHijosAr(hojas, lado);
}

// ---------- Recuadro de ayuda al pasar el ratón ----------

function mostrarTipAr(el) {
  const d = nodoAr(el.dataset.id);
  if (!d) return;
  const tip = $("#arbol-tip");
  tip.innerHTML = `<b>${esc(d.radicado)}</b>
    <div>${esc(fechaLargaAr(d.fecha, d.ano))} · ${esc(d.tipo || "")}${d.decision ? " · " + esc(d.decision) : ""}</div>
    <div class="rel">${esc(relacionAr(d))}</div>
    ${d.rel?.veces ? `<div class="meta">${esc(detalleRelAr(d.rel))}</div>` : ""}
    <div>Cita ${num(d.cita)} · La citan ${num(d.la_citan)}</div>
    <div class="meta">${esc([d.sala, d.ponente].filter(Boolean).join(" · "))}</div>
    ${d.tema ? `<div class="meta">Tema: ${esc(d.tema)}</div>` : ""}
    ${ar.marcas.get(d.id)?.posicion ? `<div>Posición en la línea: ${ar.marcas.get(d.id).posicion}</div>` : ""}
    <div class="pista">Clic: ver detalle · Doble clic: centrar</div>`;
  tip.hidden = false;
  const r = el.getBoundingClientRect(), t = tip.getBoundingClientRect();
  let x = r.left, y = r.bottom + 8;
  if (y + t.height > innerHeight - 8) y = r.top - t.height - 8;
  if (x + t.width > innerWidth - 8) x = innerWidth - t.width - 8;
  tip.style.left = Math.max(8, x) + "px";
  tip.style.top = Math.max(8, y) + "px";
}
function ocultarTipAr() { clearTimeout(arTip); const t = $("#arbol-tip"); if (t) t.hidden = true; }

// ---------- Eventos ----------

(function iniciarArbol() {
  const lienzo = $("#arbol-lienzo"), mundo = $("#arbol-mundo");
  let arrastre = null, movido = false;
  lienzo.addEventListener("pointerdown", ev => {
    if (ev.button !== 0 || ev.target.closest(".anodo, .ar-grupo, .expandir, button")) return;
    arrastre = { x: ev.clientX, y: ev.clientY, tx: ar.tx, ty: ar.ty };
    movido = false;
    lienzo.setPointerCapture(ev.pointerId);
    lienzo.classList.add("arrastrando");
  });
  lienzo.addEventListener("pointermove", ev => {
    if (!arrastre) return;
    const dx = ev.clientX - arrastre.x, dy = ev.clientY - arrastre.y;
    if (Math.abs(dx) + Math.abs(dy) > 3) movido = true;
    ar.tx = arrastre.tx + dx; ar.ty = arrastre.ty + dy;
    aplicarTransformAr();
  });
  const soltar = () => { arrastre = null; lienzo.classList.remove("arrastrando"); };
  lienzo.addEventListener("pointerup", ev => { if (!movido && !ev.target.closest(".anodo, .ar-grupo, button") && ar?.sel) seleccionarAr(null); soltar(); });
  lienzo.addEventListener("pointercancel", soltar);
  lienzo.addEventListener("wheel", ev => {
    ev.preventDefault();
    const l = lienzo.getBoundingClientRect();
    zoomAr(Math.exp(-ev.deltaY * 0.0015), ev.clientX - l.left, ev.clientY - l.top);
  }, { passive: false });

  mundo.addEventListener("click", ev => {
    const exp = ev.target.closest("[data-exp]");
    if (exp) {
      ev.stopPropagation();
      const d = nodoAr(exp.dataset.exp);
      if (d.hijos) { d.abierto = !d.abierto; dibujarArbol(); }
      else cargarHijosAr([d.id], d.lado);
      return;
    }
    const grupo = ev.target.closest("[data-grupo]");
    if (grupo) {
      const c = hijosDe(grupo.dataset.lado, +grupo.dataset.grupo);
      c.mostrar = c.hijos.length;
      dibujarArbol();
      return;
    }
    const caja = ev.target.closest(".anodo");
    if (caja) { arSinTip = caja.dataset.id; ocultarTipAr(); seleccionarAr(caja.dataset.id); }
  });
  mundo.addEventListener("dblclick", ev => {
    const caja = ev.target.closest(".anodo");
    if (caja && +caja.dataset.id !== ar.origen) recentrarAr(caja.dataset.id);
  });
  mundo.addEventListener("mouseover", ev => {
    const caja = ev.target.closest(".anodo");
    if (!caja || caja.classList.contains("origen") || caja.dataset.id === arSinTip) return;
    clearTimeout(arTip);
    arTip = setTimeout(() => mostrarTipAr(caja), 250);
  });
  mundo.addEventListener("mouseout", ev => {
    const caja = ev.target.closest(".anodo");
    if (!caja || caja.contains(ev.relatedTarget)) return;  // se movió dentro de la misma caja
    ocultarTipAr();
    if (caja.dataset.id === arSinTip) arSinTip = null;
  });

  $("#ar-mas").onclick = () => zoomAr(1.15);
  $("#ar-menos").onclick = () => zoomAr(1 / 1.15);
  $("#ar-ver-todo").onclick = verTodoAr;
  $("#ar-centrar").onclick = centrarOrigenAr;
  $("#ar-completa").onclick = () => {
    const caja = $("#arbol .arbol-caja");
    if (document.fullscreenElement) document.exitFullscreen(); else caja.requestFullscreen?.().catch(() => aviso("El navegador no permitió la pantalla completa."));
  };
  document.addEventListener("fullscreenchange", () => { if (ar?.datos) setTimeout(verTodoAr, 120); });
  $("#ar-cargar-izq").onclick = () => cargarNivelAr("izq");
  $("#ar-cargar-der").onclick = () => cargarNivelAr("der");
  $$(".ar-titulo-izq .hay-mas, .ar-titulo-izq .flecha").forEach(b => b.onclick = () => cargarNivelAr("izq"));
  $$(".ar-titulo-der .hay-mas, .ar-titulo-der .flecha").forEach(b => b.onclick = () => cargarNivelAr("der"));
  $("#ar-cerrar").onclick = () => cerrarArbol();
  $("#arbol").addEventListener("click", ev => { if (ev.target.id === "arbol") cerrarArbol(); });
  // En fase de captura: así, si el lector está abierto encima, Escape cierra solo el lector.
  document.addEventListener("keydown", ev => {
    if (ev.key === "Escape" && !$("#arbol").hidden && $("#lector").hidden) {
      if (ar?.sel) seleccionarAr(null); else cerrarArbol();
    }
  }, true);
  window.addEventListener("resize", () => { if (!$("#arbol").hidden && ar?.datos) pintarTitulosAr(); });
})();
