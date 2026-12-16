"""Feeds ophalen, veilig controleren en artikelen opslaan.

Veiligheid: bronadressen zijn invoer van gebruikers. Vóór elke aanvraag, ook
bij doorverwijzingen, wordt gecontroleerd dat het adres naar een publiek IP
wijst. Interne netwerken, localhost en de metadata-service worden geweigerd.
"""

import hashlib
import html
import ipaddress
import os
import re
import socket
import time
import urllib.robotparser
from datetime import datetime, timezone
from urllib.parse import urljoin, urlsplit

import feedparser
import requests

from .db import iso

USER_AGENT = "VMT-Nieuwsdashboard/1.0 (interne nieuwsdienst; redactie VMT)"
TIMEOUT_SECONDS = 20
MAX_REDIRECTS = 5
MAX_BYTES = 5_000_000
DEFAULT_DELAY_SECONDS = 5.0
FAVICON_DIR = os.environ.get("NIEUWS_FAVICON_DIR", "data/favicons")

_last_request_at = {}
_robots_cache = {}
_TAG_RE = re.compile(r"<[^>]+>")


class FetchError(Exception):
    """Fout in gewone taal; die wordt in het dashboard getoond."""


def _is_public_ip(address):
    ip = ipaddress.ip_address(address)
    return not (
        ip.is_private or ip.is_loopback or ip.is_link_local
        or ip.is_reserved or ip.is_multicast or ip.is_unspecified
    )


def check_url_safe(url):
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https"):
        raise FetchError("Alleen http- en https-adressen worden opgehaald.")
    if not parts.hostname:
        raise FetchError("Het adres bevat geen domeinnaam.")
    try:
        infos = socket.getaddrinfo(parts.hostname, parts.port or 0, proto=socket.IPPROTO_TCP)
    except socket.gaierror:
        raise FetchError("De domeinnaam bestaat niet of is niet bereikbaar.")
    for info in infos:
        if not _is_public_ip(info[4][0]):
            raise FetchError("Dit adres wijst naar een intern netwerk en wordt niet opgehaald.")


def _throttle(host, delay):
    last = _last_request_at.get(host)
    if last is not None:
        wait = delay - (time.monotonic() - last)
        if wait > 0:
            time.sleep(wait)
    _last_request_at[host] = time.monotonic()


def explain_status(code):
    if code in (401, 403):
        return (f"De site weigert de toegang (fout {code}). Controleer het feedadres "
                "of kies een ander kanaal voor deze bron.")
    if code == 404:
        return "Het feedadres bestaat niet meer (fout 404). Controleer de link."
    if code == 429:
        return "De site vraagt om minder verzoeken (fout 429). We proberen het later opnieuw."
    if code >= 500:
        return f"De site heeft een serverfout (fout {code}). We proberen het later opnieuw."
    return f"De site gaf een onverwacht antwoord (fout {code})."


def safe_get(url, headers=None, delay=DEFAULT_DELAY_SECONDS):
    """GET met veiligheidscontrole bij elke stap, inclusief doorverwijzingen."""
    current = url
    for _ in range(MAX_REDIRECTS + 1):
        check_url_safe(current)
        _throttle(urlsplit(current).hostname, delay)
        request_headers = {"User-Agent": USER_AGENT}
        request_headers.update(headers or {})
        try:
            response = requests.get(
                current, headers=request_headers, timeout=TIMEOUT_SECONDS,
                allow_redirects=False,
            )
        except requests.Timeout:
            raise FetchError("De site reageerde niet binnen 20 seconden.")
        except requests.RequestException:
            raise FetchError("De verbinding met de site is mislukt.")

        if response.status_code in (301, 302, 303, 307, 308):
            location = response.headers.get("Location")
            if not location:
                raise FetchError("De site stuurde door zonder nieuw adres.")
            current = urljoin(current, location)
            continue
        if len(response.content) > MAX_BYTES:
            raise FetchError("De pagina is groter dan toegestaan.")
        return response
    raise FetchError("Te veel doorverwijzingen.")


def robots_allows(url, ignore=False):
    if ignore:
        return True
    parts = urlsplit(url)
    base = f"{parts.scheme}://{parts.netloc}"
    parser = _robots_cache.get(base)
    if parser is None:
        parser = urllib.robotparser.RobotFileParser()
        try:
            response = safe_get(base + "/robots.txt")
            parser.parse(response.text.splitlines() if response.status_code == 200 else [])
        except FetchError:
            parser.parse([])
        _robots_cache[base] = parser
    return parser.can_fetch(USER_AGENT, url)


def clean_text(value):
    text = _TAG_RE.sub(" ", value or "")
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def _entry_date(entry):
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if not parsed:
        return None
    return datetime(*parsed[:6], tzinfo=timezone.utc)


def fetch_feed(conn, source, now):
    """Haalt de feed op en slaat nieuwe artikelen op.

    Geeft {"status": "unchanged"|"ok", "new_items": n} terug. Gooit FetchError
    met een leesbare reden als het niet lukt.
    """
    url = source["feed_url"]
    if not robots_allows(url, ignore=bool(source["ignore_robots"])):
        raise FetchError("robots.txt van de site verbiedt het ophalen. Zet de uitzondering aan als redactiebesluit.")

    headers = {}
    if source["etag"]:
        headers["If-None-Match"] = source["etag"]
    if source["last_modified"]:
        headers["If-Modified-Since"] = source["last_modified"]

    response = safe_get(url, headers)
    if response.status_code == 304:
        return {"status": "unchanged", "new_items": 0}
    if response.status_code != 200:
        raise FetchError(explain_status(response.status_code))

    parsed = feedparser.parse(response.content)
    # feedparser zet 'version' alleen voor echte RSS- of Atom-feeds; een HTML-pagina krijgt een lege waarde.
    if not parsed.get("version") and not parsed.entries:
        raise FetchError("Dit adres levert geen RSS- of Atom-feed. Controleer het feedadres.")

    new_items = 0
    newest = None
    for entry in parsed.entries:
        link = (entry.get("link") or "").strip()
        title = clean_text(entry.get("title"))
        if not link or not title:
            continue
        published = _entry_date(entry)
        if published and (newest is None or published > newest):
            newest = published
        lead = clean_text(entry.get("summary"))[:1000] or None
        dedupe_key = hashlib.sha256(f"{link}\n{title}".encode()).hexdigest()
        cur = conn.execute(
            """INSERT OR IGNORE INTO items
                   (source_id, url, title, lead, published_at, found_at, sort_at, dedupe_key)
               SELECT ?, ?, ?, ?, ?, ?, ?, ?
               WHERE NOT EXISTS (
                   SELECT 1 FROM seen_items WHERE source_id = ? AND dedupe_key = ?)""",
            (
                source["id"], link, title, lead,
                iso(published) if published else None,
                iso(now),
                iso(published or now),
                dedupe_key,
                source["id"], dedupe_key,
            ),
        )
        new_items += cur.rowcount

    conn.execute(
        """UPDATE sources SET etag = ?, last_modified = ?,
               last_seen_item_at = COALESCE(?, last_seen_item_at)
           WHERE id = ?""",
        (
            response.headers.get("ETag"),
            response.headers.get("Last-Modified"),
            iso(newest) if newest else None,
            source["id"],
        ),
    )
    return {"status": "ok", "new_items": new_items}


def fetch_favicon(source_id, page_url):
    """Haalt het favicon één keer op en bewaart het lokaal. Fouten worden genegeerd."""
    os.makedirs(FAVICON_DIR, exist_ok=True)
    target = os.path.join(FAVICON_DIR, f"{source_id}.ico")
    if os.path.exists(target):
        return
    parts = urlsplit(page_url)
    candidates = [f"{parts.scheme}://{parts.netloc}/favicon.ico"]
    # Veel sites hebben geen /favicon.ico maar verwijzen naar een icoon in de HTML.
    try:
        home = safe_get(page_url) if robots_allows(page_url) else None
        if home is not None and home.status_code == 200:
            for tag in re.findall(r"<link\b[^>]*>", home.text, flags=re.IGNORECASE):
                if re.search(r"rel=[\"'][^\"']*icon", tag, flags=re.IGNORECASE):
                    href = re.search(r"href=[\"']([^\"']+)[\"']", tag, flags=re.IGNORECASE)
                    if href:
                        candidates.insert(0, urljoin(page_url, html.unescape(href.group(1))))
    except (FetchError, requests.RequestException):
        pass
    for candidate in candidates:
        try:
            response = safe_get(candidate)
        except (FetchError, requests.RequestException):
            continue
        if response.status_code == 200 and 0 < len(response.content) < 200_000:
            with open(target, "wb") as handle:
                handle.write(response.content)
            return
