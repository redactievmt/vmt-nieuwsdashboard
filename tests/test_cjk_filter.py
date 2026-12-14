from app.web import has_cjk


def test_japanese_title_is_detected():
    assert has_cjk("ジャパン フォーカス : カルビー")


def test_dutch_and_english_titles_are_kept():
    assert not has_cjk("Tweede Kamer trekt 12 miljoen euro uit")
    assert not has_cjk("Japan Focus: Calbee's Harvest Snaps")
    assert not has_cjk(None)
