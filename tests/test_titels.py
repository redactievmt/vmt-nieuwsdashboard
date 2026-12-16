from app.topics import TITELS, food_pass_voor, matches_voor


def test_beide_titels_zijn_ingelezen():
    assert set(TITELS) == {"vmt", "bakkerswereld"}


def test_bakkerswereld_heeft_eigen_naam_en_filters():
    cfg = TITELS["bakkerswereld"]
    assert cfg.KOP == "Bakkerswereld"
    assert len(cfg.COLUMNS) == 4
    assert len(cfg.TOPICS) == 17
    assert cfg.FILTER_LABEL == "Bakkersfilter"
    assert food_pass_voor(cfg, "streng", "Nieuwe croissant met boter")
    assert food_pass_voor(cfg, "streng", "Suikerprijs stijgt, brood wordt duurder")
    assert not food_pass_voor(cfg, "streng", "Vleesverwerkers investeren")
    assert not food_pass_voor(cfg, "streng", "Chocolade-reep lanceert nieuwe smaak")
    assert not food_pass_voor(cfg, "soepel", "Overvloed aan Chinese producten en grondstoffen")
    assert food_pass_voor(cfg, "soepel", "Sonneveld Bakkerijgrondstoffen opent vestiging")


def test_onderwerpen_per_titel_zijn_los_van_elkaar():
    assert matches_voor(TITELS["bakkerswereld"], "bakkerij", "Nieuwe bakker in Utrecht")
    assert not matches_voor(TITELS["bakkerswereld"], "zuivel", "Kaas wordt duurder")


def test_vmt_kop():
    assert TITELS["vmt"].KOP == "Nieuwsdashboard"
    assert TITELS["vmt"].LOGO_BESTAND == "vmt-logo.png"


def test_titels_zien_elkaars_artikelen_niet(tmp_path, monkeypatch):
    from datetime import datetime, timezone
    from app.db import connect, init_db, iso
    from app.web import create_app

    monkeypatch.setenv("NIEUWS_PASSWORD", "geheim")
    path = str(tmp_path / "titels.db")
    init_db(path)
    now = datetime.now(timezone.utc)
    conn = connect(path)
    for naam, titel, kop, groep in [("VMT-bron", "vmt", "Nieuwe koffieverpakking", "nl"),
                                    ("Bakkerij-bron", "bakkerswereld", "Nieuwe croissant met boter", "nl")]:
        bron = conn.execute(
            "INSERT INTO sources (name, page_url, feed_url, category, titel, groep, voedselfilter, created_at) "
            "VALUES (?, 'https://x.example', ?, 'Vakblad', ?, ?, 'uit', ?)",
            (naam, f"https://{titel}.example/feed", titel, groep, iso(now))).lastrowid
        conn.execute(
            "INSERT INTO bron_titels (source_id, titel, category, groep, voedselfilter) VALUES (?, ?, 'Vakblad', ?, 'uit')",
            (bron, titel, groep))
        conn.execute(
            "INSERT INTO items (source_id, url, title, lead, found_at, sort_at, dedupe_key) "
            "VALUES (?, 'https://x.example/a', ?, '', ?, ?, ?)",
            (bron, kop, iso(now), iso(now), kop))
    conn.commit()
    conn.close()

    client = create_app(path).test_client()
    auth = {"Authorization": "Basic " + __import__("base64").b64encode(b"redactie:geheim").decode()}
    vmt = client.get("/", headers=auth).get_data(as_text=True)
    assert "koffieverpakking" in vmt and "croissant" not in vmt

    client.get("/titel/bakkerswereld", headers=auth)
    bak = client.get("/", headers=auth).get_data(as_text=True)
    assert "croissant" in bak and "koffieverpakking" not in bak
    assert "Bakkerswereld" in bak


def _app_met_titels(tmp_path, monkeypatch):
    from app.db import init_db
    from app.web import create_app
    monkeypatch.setenv("NIEUWS_PASSWORD", "geheim")
    path = str(tmp_path / "bronnen.db")
    init_db(path)
    import base64
    auth = {"Authorization": "Basic " + base64.b64encode(b"redactie:geheim").decode()}
    return create_app(path), path, auth


def test_zelfde_feed_in_twee_titels_is_een_bron(tmp_path, monkeypatch):
    from app import sources as src
    from app.db import connect
    app, path, auth = _app_met_titels(tmp_path, monkeypatch)
    client = app.test_client()
    data = {"name": "Telegraaf", "page_url": "https://telegraaf.example", "feed_url": "https://telegraaf.example/rss",
            "category": "Nieuws", "groep": "nl", "voedselfilter": "uit", "frequency_minutes": "60", "active": "on"}
    client.post("/bronnen/nieuw", data=data, headers=auth)                     # VMT (standaard)
    client.get("/titel/bakkerswereld", headers=auth)
    client.post("/bronnen/nieuw", data=data, headers=auth)                     # Bakkerswereld, zelfde feed
    conn = connect(path)
    assert conn.execute("SELECT COUNT(*) FROM sources").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM bron_titels").fetchone()[0] == 2
    conn.close()


def test_bronnen_kopieren_van_andere_titel(tmp_path, monkeypatch):
    from app.db import connect
    app, path, auth = _app_met_titels(tmp_path, monkeypatch)
    client = app.test_client()
    client.post("/bronnen/nieuw", data={"name": "EFSA", "page_url": "https://efsa.example",
                                        "feed_url": "https://efsa.example/rss", "category": "Toezicht",
                                        "groep": "buitenland", "frequency_minutes": "60", "active": "on"},
                headers=auth)
    client.get("/titel/bakkerswereld", headers=auth)
    client.post("/bronnen/kopieer", data={"van": "vmt", "groep": ["buitenland"]}, headers=auth)
    conn = connect(path)
    titels = [r["titel"] for r in conn.execute("SELECT titel FROM bron_titels")]
    assert sorted(titels) == ["bakkerswereld", "vmt"]
    conn.close()


def test_titelkeuze_is_een_rolmenu(tmp_path, monkeypatch):
    app, _path, auth = _app_met_titels(tmp_path, monkeypatch)
    page = app.test_client().get("/", headers=auth).get_data(as_text=True)
    assert '<select class="titelkeuze"' in page
    assert 'value="bakkerswereld"' in page


def test_gekopieerde_bron_krijgt_bakkersfilter_streng(tmp_path, monkeypatch):
    from app.db import connect
    app, path, auth = _app_met_titels(tmp_path, monkeypatch)
    client = app.test_client()
    client.post("/bronnen/nieuw", data={"name": "NOS", "page_url": "https://nos.example", "feed_url": "https://nos.example/rss",
                                        "category": "Nieuws", "groep": "nl", "voedselfilter": "uit",
                                        "frequency_minutes": "60", "active": "on"}, headers=auth)
    client.get("/titel/bakkerswereld", headers=auth)
    client.post("/bronnen/kopieer", data={"van": "vmt", "groep": ["nl"]}, headers=auth)
    conn = connect(path)
    rij = conn.execute("SELECT voedselfilter FROM bron_titels WHERE titel = 'bakkerswereld'").fetchone()
    assert rij["voedselfilter"] == "streng"
    conn.close()
