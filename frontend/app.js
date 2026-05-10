/**
 * app.js — Lógica del frontend
 * Consume la API de Eventos Barranquilla y renderiza las tarjetas
 */

const API_BASE = "http://localhost:5000/api";

// ─── Estado global ────────────────────────────────────────────────
let todosLosEventos = [];
let categoriaActiva = "todos";
let busquedaActual  = "";
let toastTimeout    = null;

// Emojis por categoría
const CATEGORIA_EMOJIS = {
  "Eventos":        "🎯",
  "Cultura":        "🎨",
  "Festivales":     "🎉",
  "Música":         "🎵",
  "Deportes":       "⚽",
  "Arte":           "🖼️",
  "Gastronomía":    "🍽️",
  "Entretenimiento":"🎬",
  "Barranquilla":   "🌊",
};

// Emojis placeholder por categoría (cuando no hay imagen)
const PLACEHOLDER_EMOJIS = {
  "Eventos":        "🎯",
  "Cultura":        "🎭",
  "Festivales":     "🎊",
  "Música":         "🎶",
  "Deportes":       "🏆",
  "Arte":           "🎨",
  "Gastronomía":    "🍜",
  "Entretenimiento":"🎮",
  "Barranquilla":   "🌴",
};

// Clase CSS por categoría
const CATEGORIA_CLASES = {
  "Eventos":        "cat-eventos",
  "Cultura":        "cat-cultura",
  "Festivales":     "cat-festivales",
  "Música":         "cat-musica",
  "Deportes":       "cat-deportes",
  "Arte":           "cat-arte",
  "Gastronomía":    "cat-gastronomia",
  "Entretenimiento":"cat-entretenimiento",
  "Barranquilla":   "cat-barranquilla",
};

// ─── Inicio ────────────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", () => {
  cargarEventos();
  cargarStatus();
  // Auto-refresh del cliente cada 30 minutos (sincronizado con el backend)
  setInterval(() => {
    cargarEventos(true);
    cargarStatus();
  }, 30 * 60 * 1000);
});

// ─── Carga de datos ────────────────────────────────────────────────

async function cargarEventos(silencioso = false) {
  if (!silencioso) {
    setStatusCargando();
    mostrarSkeletons();
  }

  try {
    const resp = await fetch(`${API_BASE}/eventos?limite=100`);
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const data = await resp.json();

    todosLosEventos = data.eventos || [];
    await cargarCategorias();
    renderizarFiltrados();
    actualizarStats(data);
    setStatusOk(data.ultima_actualizacion);

    if (silencioso) {
      mostrarToast(`✅ ${todosLosEventos.length} eventos actualizados`);
    }
  } catch (err) {
    console.error("Error al cargar eventos:", err);
    mostrarError(err.message);
    setStatusError();
  }
}

async function cargarCategorias() {
  try {
    const resp = await fetch(`${API_BASE}/categorias`);
    const data = await resp.json();
    renderizarChips(data.categorias || []);
  } catch (_) { /* No bloquea si falla */ }
}

async function cargarStatus() {
  try {
    const resp = await fetch(`${API_BASE}/status`);
    const data = await resp.json();
    if (data.proxima_actualizacion) {
      const proxima = new Date(data.proxima_actualizacion);
      document.getElementById("stat-actualizacion").textContent =
        formatearHora(data.ultima_actualizacion);
    }
  } catch (_) {}
}

// ─── Renderizado ───────────────────────────────────────────────────

function renderizarFiltrados() {
  let eventos = [...todosLosEventos];

  // Filtro por categoría
  if (categoriaActiva !== "todos") {
    eventos = eventos.filter(e =>
      e.categoria.toLowerCase() === categoriaActiva.toLowerCase()
    );
  }

  // Filtro por búsqueda
  if (busquedaActual) {
    const q = busquedaActual.toLowerCase();
    eventos = eventos.filter(e =>
      e.titulo.toLowerCase().includes(q) ||
      (e.descripcion || "").toLowerCase().includes(q) ||
      (e.fuente || "").toLowerCase().includes(q)
    );
  }

  // Actualizar contador
  const count = document.getElementById("resultados-count");
  count.textContent = eventos.length === 0
    ? "Sin resultados"
    : `${eventos.length} evento${eventos.length !== 1 ? "s" : ""} encontrado${eventos.length !== 1 ? "s" : ""}`;

  // Mostrar/ocultar estado vacío
  const grid   = document.getElementById("eventos-grid");
  const vacio  = document.getElementById("estado-vacio");
  const error  = document.getElementById("estado-error");

  error.style.display = "none";

  if (eventos.length === 0) {
    grid.innerHTML = "";
    vacio.style.display = "block";
  } else {
    vacio.style.display = "none";
    grid.innerHTML = eventos.map((ev, i) => crearTarjetaHTML(ev, i)).join("");
  }
}

function crearTarjetaHTML(ev, indice) {
  const catClass   = CATEGORIA_CLASES[ev.categoria] || "cat-default";
  const emoji      = CATEGORIA_EMOJIS[ev.categoria] || "📰";
  const placeholder = PLACEHOLDER_EMOJIS[ev.categoria] || "📄";
  const fecha      = formatearFecha(ev.fecha);
  const desc       = ev.descripcion || "Sin descripción disponible.";
  const retraso    = Math.min(indice * 0.05, 0.6);

  const imgHTML = ev.imagen
    ? `<img class="card-img" src="${escaparHTML(ev.imagen)}" alt="${escaparHTML(ev.titulo)}" loading="lazy" onerror="this.parentNode.innerHTML='<div class=\\'card-img-placeholder\\'>${placeholder}</div>'">`
    : `<div class="card-img-placeholder">${placeholder}</div>`;

  return `
    <article class="card" style="animation-delay:${retraso}s" onclick="abrirEvento('${escaparHTML(ev.url)}')">
      ${imgHTML}
      <span class="card-categoria ${catClass}">${emoji} ${escaparHTML(ev.categoria)}</span>
      <div class="card-body">
        <h2 class="card-titulo">${escaparHTML(ev.titulo)}</h2>
        <p class="card-desc">${escaparHTML(desc)}</p>
        <div class="card-meta">
          <span class="card-fuente">📰 ${escaparHTML(ev.fuente || "Desconocido")}</span>
          <span class="card-fecha">${fecha}</span>
        </div>
        <a class="card-link" href="${escaparHTML(ev.url)}" target="_blank" rel="noopener noreferrer" onclick="event.stopPropagation()">
          Leer más →
        </a>
      </div>
    </article>
  `;
}

function renderizarChips(categorias) {
  const wrap = document.querySelector(".categorias-wrap");
  // Mantener el chip "Todos"
  const chipTodos = wrap.querySelector('[data-cat="todos"]');
  wrap.innerHTML = "";
  wrap.appendChild(chipTodos);

  categorias.forEach(cat => {
    const emoji = CATEGORIA_EMOJIS[cat.nombre] || "📌";
    const btn = document.createElement("button");
    btn.className = "chip" + (categoriaActiva === cat.nombre ? " chip-active" : "");
    btn.dataset.cat = cat.nombre;
    btn.innerHTML = `${emoji} ${cat.nombre} <span class="chip-count">${cat.total}</span>`;
    btn.onclick = function() { seleccionarCategoria(this); };
    wrap.appendChild(btn);
  });

  // Actualizar stat categorías
  document.getElementById("stat-categorias").textContent = categorias.length;
}

function mostrarSkeletons() {
  const grid = document.getElementById("eventos-grid");
  grid.innerHTML = Array(6).fill('<div class="card skeleton"></div>').join("");
  document.getElementById("estado-vacio").style.display = "none";
  document.getElementById("estado-error").style.display = "none";
}

function mostrarError(msg) {
  const grid  = document.getElementById("eventos-grid");
  const error = document.getElementById("estado-error");
  grid.innerHTML = "";
  document.getElementById("estado-vacio").style.display = "none";
  error.style.display = "block";
  document.getElementById("error-mensaje").innerHTML =
    `No se pudo conectar: <strong>${msg}</strong><br/>Asegúrate de que el servidor Python esté corriendo en <strong>http://localhost:5000</strong>`;
}

// ─── Acciones del usuario ──────────────────────────────────────────

function seleccionarCategoria(el) {
  document.querySelectorAll(".chip").forEach(c => c.classList.remove("chip-active"));
  el.classList.add("chip-active");
  categoriaActiva = el.dataset.cat;
  renderizarFiltrados();
}

function filtrarEventos() {
  const input = document.getElementById("input-busqueda");
  busquedaActual = input.value.trim();
  document.getElementById("btn-clear").style.display = busquedaActual ? "block" : "none";
  renderizarFiltrados();
}

function limpiarBusqueda() {
  document.getElementById("input-busqueda").value = "";
  busquedaActual = "";
  document.getElementById("btn-clear").style.display = "none";
  renderizarFiltrados();
}

function limpiarFiltros() {
  limpiarBusqueda();
  categoriaActiva = "todos";
  document.querySelectorAll(".chip").forEach(c => c.classList.remove("chip-active"));
  const chipTodos = document.querySelector('[data-cat="todos"]');
  if (chipTodos) chipTodos.classList.add("chip-active");
  renderizarFiltrados();
}

async function refrescarManual() {
  const btn = document.getElementById("btn-refrescar");
  btn.classList.add("girando");
  btn.disabled = true;

  try {
    const resp = await fetch(`${API_BASE}/refrescar`, { method: "POST" });
    const data = await resp.json();
    mostrarToast(`✅ ${data.total} eventos actualizados`);
    await cargarEventos(false);
  } catch (err) {
    mostrarToast("❌ Error al refrescar. Verifica que la API esté activa.");
  } finally {
    btn.classList.remove("girando");
    btn.disabled = false;
  }
}

function abrirEvento(url) {
  if (url && url !== "#") window.open(url, "_blank", "noopener,noreferrer");
}

// ─── Helpers de UI ─────────────────────────────────────────────────

function actualizarStats(data) {
  document.getElementById("stat-total").textContent = data.total || "0";
  document.getElementById("stat-actualizacion").textContent =
    formatearHora(data.ultima_actualizacion);
}

function setStatusOk(fecha) {
  const dot  = document.querySelector(".status-dot");
  const text = document.getElementById("status-text");
  dot.className = "status-dot";
  text.textContent = "En vivo · " + formatearHora(fecha);
}

function setStatusCargando() {
  const dot  = document.querySelector(".status-dot");
  const text = document.getElementById("status-text");
  dot.className = "status-dot loading";
  text.textContent = "Cargando...";
}

function setStatusError() {
  const dot  = document.querySelector(".status-dot");
  const text = document.getElementById("status-text");
  dot.className = "status-dot error";
  text.textContent = "Sin conexión";
}

function mostrarToast(msg) {
  const toast = document.getElementById("toast");
  toast.textContent = msg;
  toast.classList.add("visible");
  clearTimeout(toastTimeout);
  toastTimeout = setTimeout(() => toast.classList.remove("visible"), 3500);
}

function formatearFecha(isoStr) {
  if (!isoStr) return "";
  try {
    const d = new Date(isoStr);
    return d.toLocaleDateString("es-CO", {
      day: "numeric", month: "short", year: "numeric"
    });
  } catch (_) { return ""; }
}

function formatearHora(isoStr) {
  if (!isoStr) return "—";
  try {
    const d = new Date(isoStr);
    return d.toLocaleTimeString("es-CO", {
      hour: "2-digit", minute: "2-digit"
    });
  } catch (_) { return "—"; }
}

function escaparHTML(str) {
  if (!str) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}
