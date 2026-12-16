"""Tests voor fase 1: bronnen, feeds, planner, worker en nieuwspagina.

Elke schrijfactie wordt teruggelezen in een nieuwe databasesessie. Zo vangen
we een ontbrekende commit op.
"""

import base64
import fcntl
import os
from datetime import datetime, timedelta, timezone

import pytest

from app import fetcher, sources as src, worker
from app.db import connect, init_db, iso
from app.fetcher import FetchError, check_url_safe, fetch_feed
from app.web import create_app

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")
FEED_URL = "https://voorbeeld.example/feed.xml"
AUTH = {"Authorization": "Basic " + base64.b64encode(b"redactie:geheim").decode()}
UTC = timezone.utc


def _fixture(name):
    with open(os.path.join(FIXTURES, name), "rb") as handle:
        return handle.read()


class FakeResponse:
    def __init__(self, status=200, content=b"", headers=None):
        self.status_code = status
        self.content = content
        self.text = content.decode("utf-8", "replace")
        self.headers = headers or {}


@pytest.fixture
def db(tmp_path, monkeypatch):
    path = str(tmp_path / "test.db")
    monkeypatch.setenv("NIEUWS_PASSWORD", "geheim")
    monkeypatch.setattr(fetcher, "FAVICON_DIR", str(tmp_path / "favicons"))
    init_db(path)
    return path


def _source(db, **overrides):
    data = {
        "name": "Voorbeeld", "page_url": "https://voorbeeld.example/nieuws",
        "category": "Competitor", "frequency_minutes": 60,
        "window_start": None, "window_end": None, "ignore_robots": 1, "active": 1,
    }
    data.update(overrides)
    # Elke bron een eigen feed, anders zijn het dezelfde bron.
    data.setdefault("feed_url", FEED_URL + "?bron=" + data["name"].lower().replace(" ", "-"))
    conn = connect(db)
    source_id = src.create_source(conn, data)[0]
    conn.close()
    return source_id


def _query(db, sql, args=()):
    conn = connect(db)
    rows = conn.execute(sql, args).fetchall()
    conn.close()
    return rows


def _add_item(db, source_id, title, sort_at, category_note=""):
    conn = connect(db)
    conn.execute(
        """INSERT INTO items (source_id, url, title, lead, published_at, found_at, sort_at, dedupe_key)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (source_id, f"https://voorbeeld.example/{title.replace(' ', '-')}", title,
         "samenvatting " + category_note, sort_at, sort_at, sort_at, title),
    )
    conn.commit()
    conn.close()


def _queue_job(db, source_id, now):
    conn = connect(db)
    conn.execute(
        "INSERT INTO jobs (source_id, kind, state, run_after, created_at) VALUES (?, 'check', 'queued', ?, ?)",
        (source_id, iso(now), iso(now)),
    )
    conn.commit()
    conn.close()


# ---------- bronnen en schrijfpaden ----------

def test_new_source_is_saved_and_reads_back_in_fresh_session(db):
    client = create_app(db).test_client()
    response = client.post(
        "/bronnen/nieuw", headers=AUTH,
        data={"name": "Competitor X", "feed_url": FEED_URL, "category": "Competitor",
              "frequency_minutes": "60"},
    )
    assert response.status_code == 302
    rows = _query(db, "SELECT name, category, frequency_minutes, active FROM sources")
    assert len(rows) == 1
    assert rows[0]["name"] == "Competitor X"
    assert rows[0]["frequency_minutes"] == 60
    assert rows[0]["active"] == 1


def test_invalid_source_is_refused_with_plain_message(db):
    client = create_app(db).test_client()
    response = client.post(
        "/bronnen/nieuw", headers=AUTH,
        data={"name": "Kapot", "feed_url": "ftp://voorbeeld.example/feed", "frequency_minutes": "60"},
    )
    assert response.status_code == 200
    assert "moet beginnen met http" in response.get_data(as_text=True)
    assert _query(db, "SELECT COUNT(*) AS n FROM sources")[0]["n"] == 0


def test_delete_shows_item_count_then_removes_source_and_items(db):
    source_id = _source(db)
    _add_item(db, source_id, "Eerste artikel", iso(datetime.now(UTC)))
    _add_item(db, source_id, "Tweede artikel", iso(datetime.now(UTC)))
    client = create_app(db).test_client()

    page = client.get(f"/bronnen/{source_id}/verwijderen", headers=AUTH)
    assert "<strong>2</strong> artikelen" in page.get_data(as_text=True)

    response = client.post(f"/bronnen/{source_id}/verwijderen", headers=AUTH)
    assert response.status_code == 302
    assert _query(db, "SELECT COUNT(*) AS n FROM sources")[0]["n"] == 0
    assert _query(db, "SELECT COUNT(*) AS n FROM items")[0]["n"] == 0


def test_reactivate_resets_counter_and_reads_back(db):
    source_id = _source(db)
    conn = connect(db)
    conn.execute(
        "UPDATE sources SET active=0, failure_count=5, disabled_reason='test', disabled_at=? WHERE id=?",
        (iso(datetime.now(UTC)), source_id),
    )
    conn.commit()
    conn.close()
    client = create_app(db).test_client()
    assert client.post(f"/bronnen/{source_id}/inschakelen", headers=AUTH).status_code == 302
    row = _query(db, "SELECT active, failure_count, disabled_reason FROM sources WHERE id=?", (source_id,))[0]
    assert row["active"] == 1
    assert row["failure_count"] == 0
    assert row["disabled_reason"] is None


def test_pages_require_login(db):
    client = create_app(db).test_client()
    response = client.get("/")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_login_en_uitloggen(db):
    client = create_app(db).test_client()
    assert client.post("/login", data={"gebruiker": "redactie", "wachtwoord": "fout"}).status_code == 200
    assert client.get("/").status_code == 302
    ok = client.post("/login", data={"gebruiker": "redactie", "wachtwoord": "geheim", "naar": "/bronnen"})
    assert ok.status_code == 302 and ok.headers["Location"].endswith("/bronnen")
    page = client.get("/", headers={}).get_data(as_text=True)
    assert "Uitloggen" in page
    client.get("/uitloggen")
    assert client.get("/").status_code == 302


def test_favicon_zonder_icoon_is_bolletje(db):
    client = create_app(db).test_client()
    response = client.get("/favicon/999", headers=AUTH)
    assert response.mimetype == "image/svg+xml"


# ---------- veiligheid ----------

@pytest.mark.parametrize("url", [
    "http://127.0.0.1/feed",
    "http://localhost/feed",
    "http://10.1.2.3/feed",
    "http://192.168.1.10/feed",
    "http://169.254.169.254/latest/meta-data/",
    "ftp://voorbeeld.example/feed",
])
def test_internal_and_non_http_addresses_are_blocked(url):
    with pytest.raises(FetchError):
        check_url_safe(url)


# ---------- feeds ophalen ----------

def test_fetch_stores_items_and_dedupes_on_second_run(db, monkeypatch):
    content = _fixture("feed.xml")
    monkeypatch.setattr(fetcher, "safe_get", lambda url, headers=None, delay=5.0:
                        FakeResponse(200, content, {"ETag": '"v1"'}))
    source_id = _source(db)
    conn = connect(db)
    source = conn.execute("SELECT * FROM sources WHERE id=?", (source_id,)).fetchone()
    now = datetime(2026, 12, 14, 9, 0, tzinfo=UTC)

    first = fetch_feed(conn, source, now)
    conn.commit()
    assert first == {"status": "ok", "new_items": 3}  # het item zonder link wordt overgeslagen

    source = conn.execute("SELECT * FROM sources WHERE id=?", (source_id,)).fetchone()
    second = fetch_feed(conn, source, now)
    conn.commit()
    conn.close()
    assert second["new_items"] == 0

    rows = _query(db, "SELECT title, lead, sort_at FROM items ORDER BY sort_at DESC")
    assert len(rows) == 3
    assert rows[0]["title"] == "Nieuwe fabriek voor zuivel geopend"
    assert rows[0]["lead"] == "De fabriek in Friesland verwerkt dagelijks melk."
    assert rows[0]["sort_at"] == "2026-12-14T08:30:00Z"
    assert all("Zonder link" not in r["title"] for r in rows)


def test_html_page_is_not_accepted_as_feed(db, monkeypatch):
    monkeypatch.setattr(fetcher, "safe_get", lambda url, headers=None, delay=5.0:
                        FakeResponse(200, _fixture("homepage.html")))
    source_id = _source(db)
    conn = connect(db)
    source = conn.execute("SELECT * FROM sources WHERE id=?", (source_id,)).fetchone()
    with pytest.raises(FetchError, match="geen RSS"):
        fetch_feed(conn, source, datetime.now(UTC))
    conn.close()


def test_blocked_feed_gives_plain_reason(db, monkeypatch):
    monkeypatch.setattr(fetcher, "safe_get", lambda url, headers=None, delay=5.0: FakeResponse(403))
    source_id = _source(db)
    conn = connect(db)
    source = conn.execute("SELECT * FROM sources WHERE id=?", (source_id,)).fetchone()
    with pytest.raises(FetchError, match="weigert de toegang"):
        fetch_feed(conn, source, datetime.now(UTC))
    conn.close()


# ---------- planner en worker ----------

def test_five_final_failures_switch_source_off_with_reason(db):
    source_id = _source(db)
    base = datetime(2026, 12, 14, 9, 0, tzinfo=UTC)

    def failing(conn, source, now):
        raise FetchError("De site weigert de toegang (fout 403).")

    conn = connect(db)
    for cycle in range(5):
        _queue_job(db, source_id, base + timedelta(hours=cycle * 4))
        outcomes = []
        for step in range(3):
            moment = base + timedelta(hours=cycle * 4 + step + 1)
            outcomes.append(worker.run_one_job(conn, now=moment, fetch=failing))
        assert outcomes[-1] == "mislukt"
        assert outcomes[0] == "opnieuw"
    conn.close()

    row = _query(db, "SELECT active, failure_count, disabled_reason, disabled_at FROM sources WHERE id=?",
                 (source_id,))[0]
    assert row["active"] == 0
    assert row["failure_count"] == 5
    assert "weigert de toegang" in row["disabled_reason"]
    assert row["disabled_at"] is not None


def test_success_resets_failure_counter(db, monkeypatch):
    source_id = _source(db)
    conn = connect(db)
    conn.execute("UPDATE sources SET failure_count=3, last_error='oud' WHERE id=?", (source_id,))
    conn.commit()
    now = datetime(2026, 12, 14, 9, 0, tzinfo=UTC)
    _queue_job(db, source_id, now)

    outcome = worker.run_one_job(conn, now=now,
                                 fetch=lambda c, s, n: {"status": "ok", "new_items": 0},
                                 favicon=lambda *a: None)
    conn.close()
    assert outcome == {"status": "ok", "new_items": 0}
    row = _query(db, "SELECT failure_count, last_error FROM sources WHERE id=?", (source_id,))[0]
    assert row["failure_count"] == 0
    assert row["last_error"] is None


def test_scheduler_respects_active_window_and_lock(db, tmp_path):
    lock = str(tmp_path / "scheduler.lock")
    _source(db, name="Alleen overdag", window_start="07:00", window_end="19:00")
    _source(db, name="Altijd")

    outside = datetime(2026, 12, 14, 20, 0, tzinfo=UTC)   # 21:00 in Amsterdam
    assert worker.run_scheduler(path=db, now=outside, lock_path=lock) == 1

    inside = datetime(2026, 12, 15, 7, 30, tzinfo=UTC)    # 08:30 in Amsterdam
    assert worker.run_scheduler(path=db, now=inside, lock_path=lock) == 2

    jobs = _query(db, "SELECT COUNT(*) AS n FROM jobs WHERE state='queued'")[0]["n"]
    assert jobs == 3

    # Tweede planner mag niet tegelijk draaien.
    with open(lock, "w") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert worker.run_scheduler(path=db, now=inside, lock_path=lock) is None


# ---------- nieuwspagina ----------

def test_news_page_filters_by_category_period_and_search(db):
    now = datetime.now(UTC)
    competitor = _source(db, name="Concurrent", category="Competitor")
    branche = _source(db, name="FNLI", category="Brancheorganisatie")
    _add_item(db, competitor, "Zuivel fabriek Friesland", iso(now - timedelta(hours=1)))
    _add_item(db, branche, "Bakkerij richtlijn allergenen", iso(now - timedelta(hours=2)))
    _add_item(db, branche, "Oude melding", iso(now - timedelta(days=10)))
    client = create_app(db).test_client()

    page = client.get("/?periode=week", headers=AUTH).get_data(as_text=True)
    assert "Zuivel fabriek Friesland" in page
    assert "Bakkerij richtlijn allergenen" in page
    assert "Oude melding" not in page  # buiten het week-filter
    assert "Brancheorganisatie (1)" in page  # het oude bericht valt buiten de week

    maand = client.get("/?breed=1", headers=AUTH).get_data(as_text=True)  # standaard: 30 dagen
    assert "Oude melding" in maand

    zoek = client.get("/?q=zuivel", headers=AUTH).get_data(as_text=True)
    assert "Zuivel fabriek Friesland" in zoek
    assert "allergenen" not in zoek

    cat = client.get("/?categorie=Brancheorganisatie", headers=AUTH).get_data(as_text=True)
    assert "allergenen" in cat
    assert "Zuivel fabriek" not in cat


def test_pagination_keeps_filters(db):
    now = datetime.now(UTC)
    branche = _source(db, name="FNLI", category="Brancheorganisatie")
    for n in range(55):
        _add_item(db, branche, f"Bericht {n:02d}", iso(now - timedelta(minutes=n + 1)))
    client = create_app(db).test_client()

    page = client.get("/?categorie=Brancheorganisatie&pagina=2&breed=1", headers=AUTH)
    assert page.status_code == 200
    body = page.get_data(as_text=True)
    assert "categorie=Brancheorganisatie" in body
    assert "Bericht 50" in body  # op pagina 2 staan de laatste 5
    assert "Bericht 00" not in body


def test_onderwerpen_combineren(db):
    now = datetime.now(UTC)
    bron = _source(db, name="Vakblad", category="Vakblad", voedselfilter="uit")
    _add_item(db, bron, "Nieuwe verpakking voor kaas", iso(now - timedelta(hours=1)))
    _add_item(db, bron, "Recall van vlees in de supermarkt", iso(now - timedelta(hours=2)))
    _add_item(db, bron, "Zonder onderwerp hier", iso(now - timedelta(hours=3)))
    client = create_app(db).test_client()

    twee = client.get("/?breed=1&onderwerp=verpakken,vlees", headers=AUTH).get_data(as_text=True)
    assert "Nieuwe verpakking voor kaas" in twee or "Recall van vlees" in twee
    assert "Zonder onderwerp hier" not in twee
    assert "Selecties uitzetten" in twee
    assert "onderwerp=verpakken%2Cvlees" in twee or "onderwerp=verpakken,vlees" in twee
    assert client.get("/?onderwerp=onbekend", headers=AUTH).status_code == 200


def test_favicon_via_html_link_als_fallback(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from app import fetcher
    monkeypatch.setattr(fetcher, "FAVICON_DIR", str(tmp_path))
    monkeypatch.setattr(fetcher, "robots_allows", lambda url, ignore=False: True)
    page = ('<html><head><link rel="shortcut icon" href="/static/ico.png">'
            '<link rel="stylesheet" href="/x.css"></head></html>')
    calls = []

    def fake_get(url, **kwargs):
        calls.append(url)
        if url.endswith("/favicon.ico"):
            return SimpleNamespace(status_code=404, content=b"", text="")
        if url == "https://vak.example/":
            return SimpleNamespace(status_code=200, content=page.encode(), text=page)
        return SimpleNamespace(status_code=200, content=b"PNGDATA", text="")

    monkeypatch.setattr(fetcher, "safe_get", fake_get)
    fetcher.fetch_favicon(7, "https://vak.example/")
    assert (tmp_path / "7.ico").read_bytes() == b"PNGDATA"
    assert "https://vak.example/static/ico.png" in calls


def test_oude_artikelen_worden_opgeruimd_en_komen_niet_terug(db):
    from app.db import prune_old_items
    now = datetime.now(UTC)
    bron = _source(db, name="Opruim", category="Competitor")
    _add_item(db, bron, "Recent artikel", iso(now - timedelta(days=2)))
    _add_item(db, bron, "Oud artikel", iso(now - timedelta(days=40)))
    conn = connect(db)
    assert prune_old_items(conn, now=now) == 1
    titels = [r["title"] for r in conn.execute("SELECT title FROM items")]
    assert titels == ["Recent artikel"]
    # Het oude artikel staat nog in de feed: het mag niet opnieuw als nieuw worden toegevoegd.
    oud_key = conn.execute("SELECT dedupe_key FROM seen_items").fetchone()
    assert oud_key is not None
    cur = conn.execute(
        """INSERT OR IGNORE INTO items (source_id, url, title, lead, published_at, found_at, sort_at, dedupe_key)
           SELECT ?, 'u', 'Oud artikel', '', NULL, ?, ?, 'Oud artikel'
           WHERE NOT EXISTS (SELECT 1 FROM seen_items WHERE source_id = ? AND dedupe_key = ?)""",
        (bron, iso(now), iso(now), bron, "Oud artikel"),
    )
    assert cur.rowcount == 0
    conn.close()
