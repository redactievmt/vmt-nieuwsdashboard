from app.topics import TITELS, food_pass_voor, matches_voor


def test_beide_titels_zijn_ingelezen():
    assert set(TITELS) == {"vmt", "bakkerswereld"}


def test_bakkerswereld_heeft_eigen_naam_en_filters():
    cfg = TITELS["bakkerswereld"]
    assert cfg.KOP == "Bakkerswereld"
    assert len(cfg.COLUMNS) == 4
    assert len(cfg.TOPICS) == 13
    assert food_pass_voor(cfg, "streng", "Nieuwe croissant met boter")
    assert not food_pass_voor(cfg, "streng", "Vleesverwerkers investeren")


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
            "VALUES (?, 'https://x.example', 'https://x.example/feed', 'Vakblad', ?, ?, 'uit', ?)",
            (naam, titel, groep, iso(now))).lastrowid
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
