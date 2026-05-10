"""
API de Eventos - Barranquilla
Flask REST API con actualizacion automatica cada 30 minutos.
"""
import os
import sys
# Forzar UTF-8 en la salida de consola (Windows)
if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
from apscheduler.schedulers.background import BackgroundScheduler
from datetime import datetime
import atexit

# Aseguramos que el directorio raíz del backend esté en el path
sys.path.insert(0, os.path.dirname(__file__))

from scrapers.google_news import obtener_eventos_google_news
from scrapers.elheraldo import obtener_eventos_elheraldo

# ─────────────────────────────────────────────
# Configuración de la app Flask
# ─────────────────────────────────────────────
# Ruta al directorio frontend (relativa al backend/)
FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "..", "frontend")
FRONTEND_DIR = os.path.abspath(FRONTEND_DIR)

app = Flask(__name__, static_folder=FRONTEND_DIR, static_url_path="")
CORS(app)  # Permite peticiones del frontend (HTML/JS)

# ─────────────────────────────────────────────
# Cache en memoria
# ─────────────────────────────────────────────
_cache = {
    "eventos": [],
    "ultima_actualizacion": None,
    "total": 0,
    "error": None,
}

CATEGORIAS_ORDEN = [
    "Eventos", "Cultura", "Festivales", "Música", "Deportes",
    "Arte", "Gastronomía", "Entretenimiento", "Barranquilla"
]


def _actualizar_cache():
    """Recopila eventos de todas las fuentes y actualiza el cache."""
    global _cache
    print(f"[{datetime.now().strftime('%H:%M:%S')}] Actualizando eventos...")
    try:
        eventos_google = obtener_eventos_google_news()
        eventos_heraldo = obtener_eventos_elheraldo()

        # Fusionar y deduplicar por título similar
        todos = eventos_google + eventos_heraldo
        vistos = set()
        unicos = []
        for ev in todos:
            clave = ev["titulo"][:50].lower()
            if clave not in vistos:
                vistos.add(clave)
                unicos.append(ev)

        # Ordenar: más recientes primero
        unicos.sort(key=lambda x: x.get("fecha", ""), reverse=True)

        _cache["eventos"] = unicos
        _cache["ultima_actualizacion"] = datetime.now().isoformat()
        _cache["total"] = len(unicos)
        _cache["error"] = None
        print(f"  -> {len(unicos)} eventos cargados ({len(eventos_google)} Google News + {len(eventos_heraldo)} El Heraldo)")

    except Exception as e:
        _cache["error"] = str(e)
        print(f"  -> Error al actualizar cache: {e}")


# ─────────────────────────────────────────────
# Scheduler — actualización cada 30 minutos
# ─────────────────────────────────────────────
scheduler = BackgroundScheduler()
scheduler.add_job(
    func=_actualizar_cache,
    trigger="interval",
    minutes=30,
    id="actualizar_eventos",
    name="Actualizar eventos Barranquilla",
    replace_existing=True
)
scheduler.start()
atexit.register(lambda: scheduler.shutdown())

# Carga inicial al arrancar
_actualizar_cache()


# ─────────────────────────────────────────────
# Endpoints de la API
# ─────────────────────────────────────────────

@app.route("/api/eventos", methods=["GET"])
def get_eventos():
    """
    Devuelve eventos con filtros opcionales.
    Query params:
      - categoria (str): Filtrar por categoría
      - fuente (str): 'google_news' | 'elheraldo'
      - limite (int): Número máximo de resultados (default: 50)
      - q (str): Búsqueda en título/descripción
    """
    eventos = _cache["eventos"]

    # Filtro por categoría
    categoria = request.args.get("categoria", "").strip()
    if categoria and categoria.lower() != "todos":
        eventos = [e for e in eventos if e["categoria"].lower() == categoria.lower()]

    # Filtro por fuente/origen
    fuente = request.args.get("fuente", "").strip()
    if fuente:
        eventos = [e for e in eventos if e.get("origen", "") == fuente]

    # Búsqueda por texto
    q = request.args.get("q", "").strip().lower()
    if q:
        eventos = [
            e for e in eventos
            if q in e["titulo"].lower() or q in e["descripcion"].lower()
        ]

    # Límite
    try:
        limite = min(int(request.args.get("limite", 50)), 100)
    except ValueError:
        limite = 50
    eventos = eventos[:limite]

    return jsonify({
        "ok": True,
        "total": len(eventos),
        "ultima_actualizacion": _cache["ultima_actualizacion"],
        "eventos": eventos
    })


@app.route("/api/categorias", methods=["GET"])
def get_categorias():
    """Devuelve las categorías disponibles con conteo de eventos."""
    conteo = {}
    for ev in _cache["eventos"]:
        cat = ev.get("categoria", "Otros")
        conteo[cat] = conteo.get(cat, 0) + 1

    categorias = [
        {"nombre": cat, "total": conteo[cat]}
        for cat in CATEGORIAS_ORDEN if cat in conteo
    ]
    # Agregar categorías no contempladas en el orden
    for cat, total in conteo.items():
        if cat not in CATEGORIAS_ORDEN:
            categorias.append({"nombre": cat, "total": total})

    return jsonify({"ok": True, "categorias": categorias})


@app.route("/api/status", methods=["GET"])
def get_status():
    """Estado del servicio y próxima actualización."""
    proxima_actualizacion = None
    job = scheduler.get_job("actualizar_eventos")
    if job and job.next_run_time:
        proxima_actualizacion = job.next_run_time.isoformat()

    return jsonify({
        "ok": True,
        "servicio": "API Eventos Barranquilla",
        "version": "1.0.0",
        "total_eventos": _cache["total"],
        "ultima_actualizacion": _cache["ultima_actualizacion"],
        "proxima_actualizacion": proxima_actualizacion,
        "intervalo_minutos": 30,
        "error": _cache["error"],
        "fuentes": [
            {"nombre": "Google News RSS", "origen": "google_news"},
            {"nombre": "El Heraldo", "origen": "elheraldo"}
        ]
    })


@app.route("/api/refrescar", methods=["POST"])
def refrescar():
    """Fuerza una actualización inmediata de los eventos."""
    _actualizar_cache()
    return jsonify({
        "ok": True,
        "mensaje": "Eventos actualizados correctamente",
        "total": _cache["total"],
        "ultima_actualizacion": _cache["ultima_actualizacion"]
    })


@app.route("/", methods=["GET"])
def root():
    """Sirve el frontend (index.html) directamente desde la raiz."""
    return send_from_directory(FRONTEND_DIR, "index.html")


@app.route("/api", methods=["GET"])
def api_info():
    return jsonify({
        "mensaje": "API de Eventos - Barranquilla",
        "endpoints": [
            "GET  /api/eventos",
            "GET  /api/eventos?categoria=Cultura",
            "GET  /api/eventos?q=festival",
            "GET  /api/categorias",
            "GET  /api/status",
            "POST /api/refrescar"
        ]
    })


# ─────────────────────────────────────────────
# Punto de entrada
# ─────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 50)
    print("  API Eventos Barranquilla arrancando...")
    print("  -> http://localhost:5000")
    print("  -> Actualizacion automatica cada 30 minutos")
    print("=" * 50)
    app.run(debug=False, port=5000, use_reloader=False)
