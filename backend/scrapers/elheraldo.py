"""
Scraper para El Heraldo — Sección Barranquilla
Extrae artículos y noticias de eventos de la sección de Barranquilla.
"""

import requests
from bs4 import BeautifulSoup
from datetime import datetime
import hashlib
import re
import html

BASE_URL = "https://www.elheraldo.co"
URLS_OBJETIVO = [
    {"url": f"{BASE_URL}/barranquilla", "categoria": "Barranquilla"},
    {"url": f"{BASE_URL}/cultura", "categoria": "Cultura"},
    {"url": f"{BASE_URL}/entretenimiento", "categoria": "Entretenimiento"},
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept-Language": "es-CO,es;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


def _generar_id(url: str) -> str:
    return hashlib.md5(url.encode()).hexdigest()[:10]


def _limpiar_texto(texto: str) -> str:
    texto = html.unescape(texto or '')
    return re.sub(r'\s+', ' ', texto).strip()


def _extraer_imagen(article_tag) -> str | None:
    """Busca imágenes en el artículo."""
    img = article_tag.find('img')
    if img:
        src = img.get('data-src') or img.get('src', '')
        if src and src.startswith('http'):
            return src
    return None


def _scrape_seccion(url_config: dict) -> list[dict]:
    """Scrapea una sección de El Heraldo y extrae artículos."""
    eventos = []
    try:
        resp = requests.get(
            url_config["url"],
            headers=HEADERS,
            timeout=15
        )
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, 'lxml')

        # El Heraldo usa <article> o divs con clase de artículo
        articulos = soup.find_all('article', limit=10)

        # Fallback: buscar elementos con link a artículos
        if not articulos:
            articulos = soup.select('div.article, div.news-item, div.card', limit=10)

        for art in articulos:
            # Título
            h_tag = art.find(['h1', 'h2', 'h3', 'h4'])
            if not h_tag:
                continue
            titulo = _limpiar_texto(h_tag.get_text())
            if not titulo or len(titulo) < 10:
                continue

            # URL del artículo
            link_tag = h_tag.find('a') or art.find('a')
            if not link_tag:
                continue
            href = link_tag.get('href', '')
            if href.startswith('/'):
                href = BASE_URL + href
            if not href.startswith('http'):
                continue

            evento_id = _generar_id(href)

            # Descripción / resumen
            desc_tag = art.find(['p', 'div'], class_=re.compile(r'summary|desc|excerpt|lead', re.I))
            descripcion = _limpiar_texto(desc_tag.get_text()) if desc_tag else ""
            if not descripcion:
                p = art.find('p')
                descripcion = _limpiar_texto(p.get_text()) if p else ""

            # Fecha
            time_tag = art.find('time')
            if time_tag:
                dt_str = time_tag.get('datetime', '')
                try:
                    fecha = datetime.fromisoformat(dt_str[:19]).strftime("%Y-%m-%dT%H:%M:%S")
                except Exception:
                    fecha = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
            else:
                fecha = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")

            eventos.append({
                "id": evento_id,
                "titulo": titulo,
                "descripcion": descripcion[:300] + "..." if len(descripcion) > 300 else descripcion,
                "categoria": url_config["categoria"],
                "fecha": fecha,
                "fuente": "El Heraldo",
                "url": href,
                "imagen": _extraer_imagen(art),
                "origen": "elheraldo"
            })

    except requests.exceptions.RequestException as e:
        print(f"[El Heraldo] Error de red en {url_config['url']}: {e}")
    except Exception as e:
        print(f"[El Heraldo] Error general en {url_config['url']}: {e}")

    return eventos


def obtener_eventos_elheraldo() -> list[dict]:
    """Recopila eventos de todas las secciones configuradas de El Heraldo."""
    todos = {}
    for config in URLS_OBJETIVO:
        eventos = _scrape_seccion(config)
        for ev in eventos:
            if ev["id"] not in todos:
                todos[ev["id"]] = ev
    return list(todos.values())
