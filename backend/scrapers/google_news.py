"""
Scraper para Google News RSS — Eventos de Barranquilla
Lee múltiples feeds RSS temáticos y devuelve eventos normalizados.
"""

import feedparser
import requests
from datetime import datetime
import hashlib
import re

# Feeds RSS temáticos sobre Barranquilla
RSS_FEEDS = [
    {
        "url": "https://news.google.com/rss/search?q=eventos+Barranquilla&hl=es-CO&gl=CO&ceid=CO:es",
        "categoria": "Eventos"
    },
    {
        "url": "https://news.google.com/rss/search?q=agenda+cultural+Barranquilla&hl=es-CO&gl=CO&ceid=CO:es",
        "categoria": "Cultura"
    },
    {
        "url": "https://news.google.com/rss/search?q=conciertos+Barranquilla&hl=es-CO&gl=CO&ceid=CO:es",
        "categoria": "Música"
    },
    {
        "url": "https://news.google.com/rss/search?q=festival+Barranquilla&hl=es-CO&gl=CO&ceid=CO:es",
        "categoria": "Festivales"
    },
    {
        "url": "https://news.google.com/rss/search?q=deportes+Barranquilla&hl=es-CO&gl=CO&ceid=CO:es",
        "categoria": "Deportes"
    },
    {
        "url": "https://news.google.com/rss/search?q=teatro+exposicion+Barranquilla&hl=es-CO&gl=CO&ceid=CO:es",
        "categoria": "Arte"
    },
    {
        "url": "https://news.google.com/rss/search?q=gastronomia+restaurantes+Barranquilla&hl=es-CO&gl=CO&ceid=CO:es",
        "categoria": "Gastronomía"
    },
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}


def _generar_id(titulo: str) -> str:
    return hashlib.md5(titulo.encode()).hexdigest()[:10]


def _limpiar_html(texto: str) -> str:
    """Elimina etiquetas HTML básicas del texto."""
    limpio = re.sub(r'<[^>]+>', '', texto or '')
    return limpio.strip()


def _parsear_fecha(entry) -> str:
    """Extrae y formatea la fecha del entry RSS."""
    try:
        if hasattr(entry, 'published_parsed') and entry.published_parsed:
            dt = datetime(*entry.published_parsed[:6])
            return dt.strftime("%Y-%m-%dT%H:%M:%S")
    except Exception:
        pass
    return datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


def _inferir_imagen(entry) -> str | None:
    """Intenta extraer una imagen del entry si existe."""
    # Algunos feeds incluyen media:content o enclosures
    if hasattr(entry, 'media_content') and entry.media_content:
        return entry.media_content[0].get('url')
    if hasattr(entry, 'enclosures') and entry.enclosures:
        return entry.enclosures[0].get('href')
    return None


def obtener_eventos_google_news() -> list[dict]:
    """
    Lee todos los feeds RSS y devuelve una lista de eventos únicos normalizados.
    """
    eventos = {}

    for feed_config in RSS_FEEDS:
        try:
            feed = feedparser.parse(
                feed_config["url"],
                request_headers=HEADERS
            )

            for entry in feed.entries[:8]:  # Máx 8 por feed
                titulo = _limpiar_html(getattr(entry, 'title', ''))
                if not titulo:
                    continue

                evento_id = _generar_id(titulo)
                if evento_id in eventos:
                    continue

                descripcion = _limpiar_html(getattr(entry, 'summary', ''))
                fuente = getattr(entry, 'source', {})
                nombre_fuente = fuente.get('title', '') if isinstance(fuente, dict) else getattr(fuente, 'title', 'Google News')

                eventos[evento_id] = {
                    "id": evento_id,
                    "titulo": titulo,
                    "descripcion": descripcion[:300] + "..." if len(descripcion) > 300 else descripcion,
                    "categoria": feed_config["categoria"],
                    "fecha": _parsear_fecha(entry),
                    "fuente": nombre_fuente or "Google News",
                    "url": getattr(entry, 'link', '#'),
                    "imagen": _inferir_imagen(entry),
                    "origen": "google_news"
                }

        except Exception as e:
            print(f"[Google News] Error en feed {feed_config['url']}: {e}")
            continue

    return list(eventos.values())
