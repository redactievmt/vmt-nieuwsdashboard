"""Het voedselfilter laat alleen voedselartikelen door; 'ook algemeen' zet het uit."""

import base64

from app.db import connect, init_db, iso
from app.topics import is_food
from app.web import create_app
from app.db import utcnow
from app import sources as src
import pytest

AUTH = {"Authorization": "Basic " + base64.b64encode(b"redactie:geheim").decode()}


def test_food_terms_match_and_general_news_does_not():
    assert is_food("Nieuwe frisdrank op de markt")
    assert is_food("", "Listeria in kaas")
    assert not is_food("Economie groeit minder snel dan verwacht")
    assert not is_food("Defensie zoekt nieuwe chauffeurs")


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("NIEUWS_PASSWORD", "geheim")
    path = str(tmp_path / "test.db")
    init_db(path)
    conn = connect(path)
    sid, _ = src.create_source(conn, {
        "name": "Mix", "feed_url": "https://mix.example/feed", "page_url": "", "category": "Overig",
        "groep": "nl", "frequency_minutes": 60, "window_start": None, "window_end": None,
        "ignore_robots": 0, "active": 1,
    })
    now = iso(utcnow())
    for title in ["Nieuwe frisdrank in de supermarkt", "Defensie zoekt chauffeurs"]:
        conn.execute("INSERT INTO items (source_id, url, title, lead, found_at, sort_at, dedupe_key) VALUES (?, ?, ?, '', ?, ?, ?)",
                     (sid, "https://x.example/" + title, title, now, now, title))
    conn.commit()
    conn.close()
    return create_app(path).test_client()


def test_default_view_hides_general_news(client):
    html = client.get("/", headers=AUTH).get_data(as_text=True)
    assert "frisdrank" in html
    assert "Defensie zoekt" not in html


def test_breed_view_shows_general_news(client):
    html = client.get("/?breed=1", headers=AUTH).get_data(as_text=True)
    assert "frisdrank" in html
    assert "Defensie zoekt" in html


def test_brand_names_count_as_food_but_supermarkets_do_not():
    from app.topics import is_food
    assert is_food("Unilever verkoopt merk Knorr in Europa")
    assert is_food("Nestlé sluit fabriek in Nederland")
    assert not is_food("Albert Heijn opent nieuwe winkel")


def test_food_pass_modes():
    from app.topics import food_pass
    assert food_pass("uit", "Defensie zoekt chauffeurs")
    assert not food_pass("streng", "Logistiek bedrijf koopt vrachtwagens")
    assert food_pass("soepel", "Koelketen wordt strenger gecontroleerd")
    assert not food_pass("soepel", "Defensie zoekt chauffeurs")


def test_veehouderij_telt_niet_als_voedsel():
    from app.topics import food_pass, is_food
    assert not is_food("Liquiditeitsmarge melkveebedrijven zakt onder nul")
    assert not is_food("Groeien naar vier rondes vleesvarkens per jaar")
    assert not food_pass("streng", "Liquiditeitsmarge melkveebedrijven zakt onder nul")
    assert is_food("Melkprijs stijgt voor zuivelfabrikanten")
    assert is_food("Vleesverwerkers investeren in nieuwe lijn")



def test_food_gate_drinken_is_te_algemeen():
    from app.topics import food_pass
    assert not food_pass("streng", "Singapore vindt drinken uit de plee gewoon")
    assert food_pass("streng", "Nieuwe zuivelfabriek opent")


def test_groenteman_is_geen_voedsel():
    from app.topics import food_pass
    assert not food_pass("streng", "Na verhuizing Van Roosmalen en Groenteman verhuist naar RTL 4")
    assert food_pass("streng", "Groente en fruit wordt duurder")
