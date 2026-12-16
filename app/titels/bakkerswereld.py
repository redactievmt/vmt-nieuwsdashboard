"""Configuratie van de Bakkerswereld-titel.

Groepen en kolommen zijn gelijk aan VMT. Onderwerpknoppen zijn de vaste zes plus de
meest gebruikte tags uit het Bakkerswereld-CMS. Het bakkersfilter is een eigen, smallere
selectie dan het voedselfilter van VMT. Het logo ontbreekt nog; zonder logo staat de naam in de koptekst.
"""

import re

from .vmt import COLUMNS, GROUPS  # noqa: F401

# Huisstijl en kolommen.
KOP = "Bakkerswereld"
LOGO_TEKST = "Bakkerswereld"
LOGO_BESTAND = "bakkerswereld-logo.png"

# Bakkersfilter: alleen artikelen die over de bakkerij gaan (bakker, brood, graan, suiker
# en aanverwante grondstoffen en producten) komen op het dashboard bij de instelling Streng.
FILTER_LABEL = "Bakkersfilter"
FILTER_OPTIES = {
    "streng": "Streng (alleen bakkerij)",
    "soepel": "Soepel (ook grondstoffen en leveranciers)",
    "uit": "Uit (alles)",
}

FOOD_PATTERN = re.compile(
    r"\b(bakker\w*|bakkerij\w*|bakkersvak\w*|broodverkoop|brood\w*|bread\w*|graan\w*|grain\w*|"
    r"suiker\w*|sugar\w*|meel\w*|flour\w*|bloem\w*|tarwe\w*|wheat\w*|rogge\w*|spelt\w*|"
    r"gist\w*|yeast\w*|deeg\w*|dough\w*|zuurdesem\w*|sourdough\w*|banket\w*|gebak\w*|koek\w*|"
    r"taart\w*|croissant\w*|patisserie\w*|pastry|pastries)\b",
    re.IGNORECASE,
)

# Bakkersfilter kent geen merkenlijst: alleen de bakkerijtermen tellen.
BRAND_PATTERN = re.compile(r"(?!x)x")

# Soepel laat ook artikelen over bakkerijgrondstoffen door, niet over grondstoffen in het algemeen.
SOFT_PATTERN = re.compile(
    r"\b(bakkerijgrondstof\w*|bakkersgrondstof\w*|bakkerij-?leverancier\w*|bakkersleverancier\w*|bakery ingredients?)\b",
    re.IGNORECASE,
)

# Onderwerpknoppen: de zes vaste knoppen en de meest gebruikte CMS-tags (zonder redactionele
# labels als uitgelicht, Marktberichten en dossier).
TOPICS = [
    ("ondernemen", "Ondernemen", r"\b(ondernem\w*|bedrijfsvoering|bedrijfsovername|overname\w*|overnemen|faillissement\w*|opvolg\w*|omzet\w*|winst\w*|groei\w*)\b"),
    ("assortiment", "Assortiment", r"\b(assortiment\w*|assortment\w*|producten?|products?|nieuwe producten|lancering\w*|launch\w*|recept\w*|recipe\w*)\b"),
    ("winkel", "Winkel", r"\b(winkel\w*|winkels|supermarkt\w*|supermarket\w*|retail\w*|detailhandel\w*|filiaal|filialen|shop\w*)\b"),
    ("bakkerij", "Bakkerij", r"\b(bakker\w*|bakkerij\w*|bakery|bakeries|ambacht\w*|ambachtelijke? bakker\w*)\b"),
    ("grondstoffen", "Grondstoffen", r"\b(grondstof\w*|raw materials?|ingrediënt\w*|ingredient\w*|meel\w*|flour\w*|bloem\w*|graan\w*|grain\w*|tarwe\w*|wheat\w*|suiker\w*|sugar\w*|boter\w*|butter\w*|zuivel\w*|dairy)\b"),
    ("duurzaamheid", "Duurzaamheid", r"\b(duurzaam\w*|sustainab\w*|klimaat\w*|climate\w*|energie\w*|energy|voedselverspilling\w*|food waste|circulair\w*|circular\w*)\b"),
    ("strategie", "Strategie", r"\b(strategie\w*|strategy|strategisch\w*|strategic\w*)\b"),
    ("brood", "Brood", r"\b(brood\w*|bread\w*|broodjes?|stokbrood\w*|desem\w*|zuurdesem\w*|sourdough\w*)\b"),
    ("banket", "Banket", r"\b(banket\w*|gebak\w*|taart\w*|koek\w*|croissant\w*|patisserie\w*|pastry|pastries)\b"),
    ("personeel", "Personeel", r"\b(personeel\w*|personnel|arbeidsmarkt\w*|werknemer\w*|medewerker\w*|personeelstekort\w*|cao\w*|vakmensen)\b"),
    ("nbc", "NBC", r"\bNBC\b"),
    ("vakwedstrijden", "Vakwedstrijden", r"\b(vakwedstrijd\w*|bakkersvak\w*|wedstrijd\w*|competition\w*|kampioen\w*|award\w*)\b"),
    ("consumententrends", "Consumententrends", r"\b(consument\w*|consumer\w*|trend\w*)\b"),
    ("chocolade", "Chocolade", r"\b(chocola\w*|chocolate\w*|cacao\w*)\b"),
    ("opleidingen", "Opleidingen", r"\b(opleiding\w*|cursus\w*|leerling\w*|leerbedrijf\w*|mbo\w*|studie\w*|training\w*|education)\b"),
    ("vaktechniek", "Vaktechniek", r"\b(vaktechniek\w*|bakkerijtechniek\w*|techniek\w*|apparatuur\w*|ovens?|machines?|machinery)\b"),
    ("innovatie", "Innovatie", r"\b(innovati\w*|innovation\w*|digitalisering\w*|digitalization|automatisering\w*|automation|kunstmatige intelligentie|artificial intelligence)\b"),
]
