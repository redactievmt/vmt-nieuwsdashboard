from app.topics import TOPICS, matches
from app.web import topic_match


def test_there_are_21_topics_with_unique_slugs():
    assert len(TOPICS) == 21
    assert len({slug for slug, _l, _p in TOPICS}) == 21


def test_topic_matches_dutch_and_english_words():
    assert matches("wetgeving", "Nieuwe verordening voor etiketten", "")
    assert matches("eiwitten", "", "Vleesvervanger met veel eiwit")
    assert matches("eiwitten", "Plant protein boom", "")


def test_topic_does_not_match_inside_other_words():
    # 'wetenschap' is geen wetgeving
    assert not matches("wetgeving", "Nieuw wetenschappelijk onderzoek", "")


def test_unknown_topic_matches_nothing():
    assert not matches("bestaat-niet", "suiker", "")


def test_sql_helper_takes_title_and_lead():
    assert topic_match("vmt", "verpakken", "Plastic verpakking", "")
    assert not topic_match("vmt", "verpakken", "Koffie", "")
