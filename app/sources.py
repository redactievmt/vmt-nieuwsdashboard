"""Bronnen toevoegen, wijzigen, verwijderen en weer aanzetten."""

import re
from urllib.parse import urlsplit

from .db import iso, utcnow
from .topics import GROUPS

FREQUENCIES = {
    10: "elke 10 minuten",
    60: "elk uur",
    720: "twee keer per dag",
    1440: "dagelijks",
}
FOOD_FILTERS = {"streng": "Streng (alleen voedsel)", "soepel": "Soepel (ook voedselketen)", "uit": "Uit (alles)"}
TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def _is_http_url(value):
    parts = urlsplit(value)
    return parts.scheme in ("http", "https") and bool(parts.hostname)


def parse_source_form(form):
    """Controleert de formuliervelden. Geeft (gegevens, fouten) terug."""
    errors = []
    name = (form.get("name") or "").strip()
    feed_url = (form.get("feed_url") or "").strip()
    page_url = (form.get("page_url") or "").strip() or feed_url
    category = (form.get("category") or "").strip() or "Overig"
    groep = (form.get("groep") or "nl").strip()
    voedselfilter = (form.get("voedselfilter") or "streng").strip()
    window_start = (form.get("window_start") or "").strip() or None
    window_end = (form.get("window_end") or "").strip() or None

    if not name:
        errors.append("Vul een naam in.")
    if groep not in GROUPS:
        errors.append("Kies een geldige groep.")
    if voedselfilter not in FOOD_FILTERS:
        errors.append("Kies een geldig voedselfilter.")
    if not _is_http_url(feed_url):
        errors.append("Het feedadres moet beginnen met http:// of https:// en een domein bevatten.")
    if page_url and not _is_http_url(page_url):
        errors.append("Het paginaadres moet beginnen met http:// of https://.")

    try:
        frequency = int(form.get("frequency_minutes") or 60)
    except ValueError:
        frequency = None
    if frequency not in FREQUENCIES:
        errors.append("Kies een geldige controlefrequentie.")

    if bool(window_start) != bool(window_end):
        errors.append("Vul beide tijden van het actieve venster in, of geen van beide.")
    for value in (window_start, window_end):
        if value and not TIME_RE.match(value):
            errors.append("Tijden van het actieve venster moeten in het formaat UU:MM staan.")
            break

    data = {
        "name": name,
        "feed_url": feed_url,
        "page_url": page_url,
        "category": category,
        "groep": groep,
        "voedselfilter": voedselfilter,
        "frequency_minutes": frequency,
        "window_start": window_start,
        "window_end": window_end,
        "ignore_robots": 1 if form.get("ignore_robots") else 0,
        "active": 1 if form.get("active") else 0,
    }
    return data, errors


def _sla_titel_op(conn, source_id, titel, data):
    conn.execute(
        """INSERT INTO bron_titels (source_id, titel, category, groep, voedselfilter)
           VALUES (?, ?, ?, ?, ?)
           ON CONFLICT(source_id, titel) DO UPDATE SET
               category = excluded.category, groep = excluded.groep, voedselfilter = excluded.voedselfilter""",
        (source_id, titel, data["category"], data.get("groep", "nl"), data.get("voedselfilter", "streng")),
    )


def find_by_feed(conn, feed_url):
    return conn.execute("SELECT * FROM sources WHERE feed_url = ?", (feed_url,)).fetchone()


def create_source(conn, data, now=None):
    """Maakt een bron, of koppelt een bestaande feed aan de titel. Geeft (id, nieuw) terug."""
    now = now or utcnow()
    titel = data.get("titel", "vmt")
    bestaand = find_by_feed(conn, data["feed_url"])
    if bestaand is not None:
        # Een bestaande feed wordt niet overschreven; hij krijgt alleen een koppeling met deze titel.
        if conn.execute("SELECT 1 FROM bron_titels WHERE source_id = ? AND titel = ?",
                        (bestaand["id"], titel)).fetchone() is None:
            _sla_titel_op(conn, bestaand["id"], titel, data)
            conn.commit()
        return bestaand["id"], False
    cur = conn.execute(
        """INSERT INTO sources (name, page_url, feed_url, category, titel, groep, voedselfilter, frequency_minutes,
               window_start, window_end, ignore_robots, active, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)""",
        (
            data["name"], data["page_url"], data["feed_url"], data["category"], titel,
            data.get("groep", "nl"), data.get("voedselfilter", "streng"), data["frequency_minutes"],
            data["window_start"], data["window_end"], data["ignore_robots"], iso(now),
        ),
    )
    _sla_titel_op(conn, cur.lastrowid, titel, data)
    conn.commit()
    return cur.lastrowid, True


def update_source(conn, source_id, data, titel):
    """Past de gedeelde gegevens van de bron aan, en de instellingen van deze titel."""
    conn.execute(
        """UPDATE sources SET name=?, page_url=?, feed_url=?, frequency_minutes=?,
               window_start=?, window_end=?, ignore_robots=?, active=?
           WHERE id=?""",
        (
            data["name"], data["page_url"], data["feed_url"], data["frequency_minutes"],
            data["window_start"], data["window_end"], data["ignore_robots"], data["active"], source_id,
        ),
    )
    _sla_titel_op(conn, source_id, titel, data)
    conn.commit()


def koppel_bron(conn, source_id, titel, bron_titel_gegevens):
    """Koppelt een bestaande bron aan een titel, met de instellingen uit een andere titel."""
    _sla_titel_op(conn, source_id, titel, bron_titel_gegevens)
    conn.commit()


def count_items(conn, source_id):
    return conn.execute(
        "SELECT COUNT(*) FROM items WHERE source_id = ?", (source_id,)
    ).fetchone()[0]


def delete_source(conn, source_id, titel):
    """Haalt de bron uit deze titel. Is de bron nergens meer in gebruik, dan verdwijnt de bron met zijn artikelen.
    Geeft het aantal artikelen terug dat bij de bron hoort."""
    count = count_items(conn, source_id)
    conn.execute("DELETE FROM bron_titels WHERE source_id = ? AND titel = ?", (source_id, titel))
    nog_in_gebruik = conn.execute(
        "SELECT 1 FROM bron_titels WHERE source_id = ? LIMIT 1", (source_id,)
    ).fetchone()
    if nog_in_gebruik is None:
        conn.execute("DELETE FROM sources WHERE id = ?", (source_id,))
    conn.commit()
    return count


def reactivate_source(conn, source_id):
    conn.execute(
        """UPDATE sources SET active=1, failure_count=0, last_error=NULL,
               disabled_at=NULL, disabled_reason=NULL, next_check_at=NULL
           WHERE id=?""",
        (source_id,),
    )
    conn.commit()
