"""Bronnen krijgen een groep; het nieuwsoverzicht toont drie kolommen."""

import base64

import pytest

from app import sources as src
from app.db import connect, init_db, iso
from app.web import create_app
from app.db import utcnow

AUTH = {"Authorization": "Basic " + base64.b64encode(b"redactie:geheim").decode()}


@pytest.fixture
def app_and_db(tmp_path, monkeypatch):
    monkeypatch.setenv("NIEUWS_PASSWORD", "geheim")
    path = str(tmp_path / "test.db")
    init_db(path)
    return create_app(path), path


def _source(conn, name, groep):
    data = {
        "name": name, "feed_url": f"https://{name.lower()}.example/feed", "page_url": "",
        "category": "Overig", "groep": groep, "frequency_minutes": 60,
        "window_start": None, "window_end": None, "ignore_robots": 0, "active": 1,
    }
    return src.create_source(conn, data)[0]


def _item(conn, source_id, title):
    now = iso(utcnow())
    conn.execute(
        """INSERT INTO items (source_id, url, title, lead, found_at, sort_at, dedupe_key)
           VALUES (?, ?, ?, '', ?, ?, ?)""",
        (source_id, f"https://x.example/{title}", title, now, now, title),
    )
    conn.commit()


def test_parse_form_accepts_known_group_and_rejects_unknown():
    base = {"name": "A", "feed_url": "https://a.example/feed", "frequency_minutes": "60"}
    data, errors = src.parse_source_form({**base, "groep": "eigen"})
    assert not errors and data["groep"] == "eigen"
    _data, errors = src.parse_source_form({**base, "groep": "mars"})
    assert errors


def test_default_group_is_nederlands():
    data, errors = src.parse_source_form({"name": "A", "feed_url": "https://a.example/feed", "frequency_minutes": "60"})
    assert not errors and data["groep"] == "nl"


def test_news_page_shows_four_columns_with_their_items(app_and_db):
    app, path = app_and_db
    conn = connect(path)
    nl = _source(conn, "Nederlands", "nl")
    buiten = _source(conn, "Buiten", "buitenland")
    org = _source(conn, "Organisatie", "organisaties")
    eigen = _source(conn, "Eigen", "eigen")
    _item(conn, nl, "Artikel NL")
    _item(conn, buiten, "Artikel BU")
    _item(conn, org, "Artikel OR")
    _item(conn, eigen, "Artikel EI")
    conn.close()

    response = app.test_client().get("/?breed=1", headers=AUTH)
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert html.count('class="column"') == 4
    kop = ["Media Nederland", "Media Buitenland", "Organisaties en Bedrijven", "VMN Titels"]
    assert html.index(kop[0]) < html.index(kop[1]) < html.index(kop[2]) < html.index(kop[3])
    assert html.index("Artikel NL") < html.index(kop[1])
    assert html.index(kop[1]) < html.index("Artikel BU") < html.index(kop[2])
    assert html.index(kop[2]) < html.index("Artikel OR") < html.index(kop[3])
    assert html.index("Artikel EI") > html.index(kop[3])


def test_old_database_gets_groep_column(tmp_path):
    import sqlite3
    path = str(tmp_path / "oud.db")
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE sources (id INTEGER PRIMARY KEY, name TEXT NOT NULL, page_url TEXT NOT NULL, "
                 "feed_url TEXT NOT NULL, category TEXT NOT NULL DEFAULT 'Overig', frequency_minutes INTEGER NOT NULL DEFAULT 60, "
                 "window_start TEXT, window_end TEXT, method TEXT NOT NULL DEFAULT 'feed', ignore_robots INTEGER NOT NULL DEFAULT 0, "
                 "etag TEXT, last_modified TEXT, active INTEGER NOT NULL DEFAULT 1, failure_count INTEGER NOT NULL DEFAULT 0, "
                 "last_error TEXT, disabled_at TEXT, disabled_reason TEXT, last_checked_at TEXT, last_seen_item_at TEXT, "
                 "next_check_at TEXT, created_at TEXT NOT NULL)")
    conn.execute("INSERT INTO sources (name, page_url, feed_url, created_at) VALUES ('Oud', 'https://o', 'https://o', '2026-01-01T00:00:00Z')")
    conn.commit()
    conn.close()
    init_db(path)
    conn = connect(path)
    assert conn.execute("SELECT groep FROM sources").fetchone()[0] == "nl"
    assert conn.execute("SELECT voedselfilter FROM sources").fetchone()[0] == "streng"
