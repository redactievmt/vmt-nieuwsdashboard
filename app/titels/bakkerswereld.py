"""Configuratie van de Bakkerswereld-titel.

Groepen en kolommen zijn gelijk aan VMT. Onderwerpen en voedselfilter zijn toegesneden
op de bakkerijsector. Het logo ontbreekt nog; zonder logo staat de naam in de koptekst.
"""

import re

from .vmt import BRAND_PATTERN, COLUMNS, GROUPS, SOFT_PATTERN, VOEDSELFILTERS  # noqa: F401

# Huisstijl en kolommen.
KOP = "Bakkerswereld"
LOGO_TEKST = "Bakkerswereld"
LOGO_BESTAND = "bakkerswereld-logo.png"

# Bakkerij-termen: alleen artikelen met een van deze woorden in de titel (of samenvatting)
# gelden als bakkerijnieuws, tenzij de redactie 'ook algemeen' aanzet.
FOOD_PATTERN = re.compile(
    r"\b(bakker\w*|bakkerij\w*|bakery|bakeries|brood\w*|bread\w*|gebak\w*|pastry|pastries|"
    r"banket\w*|koek\w*|biscuit\w*|cookies?|cakes?|taart\w*|croissant\w*|deeg\w*|dough\w*|"
    r"meel\w*|flour\w*|bloem\w*|graan\w*|grain\w*|tarwe\w*|wheat\w*|gist\w*|yeast\w*|"
    r"zuurdesem\w*|sourdough\w*|glutenvrij\w*|gluten-free|ambacht\w*|"
    r"suiker\w*|sugar\w*|boter\w*|butter\w*|ingrediënt\w*|ingredient\w*|"
    r"vulling\w*|filling\w*|snack\w*|patisserie\w*|chocolad\w*|chocolate\w*)\b",
    re.IGNORECASE,
)

TOPICS = [
    ("bakkerij", "Bakkerij", r"\b(bakker\w*|bakery|bakeries|bakkerij\w*|ambachtelijke? bakker\w*|banketbakker\w*|broodbakker\w*|artisan bak\w*|bakkersvak\w*)\b"),
    ("grondstoffen", "Grondstoffen", r"\b(meel\w*|flour\w*|bloem\w*|graan\w*|grain\w*|tarwe\w*|wheat\w*|rogge\w*|rye|gist\w*|yeast\w*|zuurdesem\w*|sourdough\w*|suiker\w*|sugar\w*|boter\w*|butter\w*|eieren\w*|eggs?|grondstof\w*|raw materials?|ingrediënt\w*|ingredient\w*)\b"),
    ("voedselveiligheid", "Voedselveiligheid", r"\b(voedselveiligheid\w*|food ?safety|contaminat\w*|besmet\w*|listeria\w*|salmonella\w*|schimmel\w*|mold\w*|mould\w*|allergen\w*|allergy|allergie\w*|hygi[eë]n\w*|recall\w*|terugroep\w*)\b"),
    ("kwaliteit", "Kwaliteit", r"\b(kwaliteit\w*|quality|haccp|brcgs|ifs|keurmerk\w*|certific\w*|certificaat|audit\w*)\b"),
    ("wetgeving", "Wetgeving", r"\b(wetgeving\w*|wetten?|regelgeving\w*|verordening\w*|richtlijn\w*|legislation|regulations?|regulatory|eu-regel\w*|etiket\w*|labels?|labell\w*|claims?|warenwet)\b"),
    ("handhaving", "Handhaving", r"\b(handhav\w*|enforcement|toezicht\w*|inspectie\w*|inspection\w*|nvwa|favv|boete\w*|fines?)\b"),
    ("product", "Product", r"\b(producten|product\w*|assortiment\w*|assortment\w*|recept\w*|recipe\w*|lancering\w*|launch\w*|houdbaarheid\w*|shelf life|verkoop\w*|sales)\b"),
    ("innovatie", "Innovatie", r"\b(innovati\w*|innoveer\w*|startups?|automatisering|automation|robot\w*|digitalisering|digital\w*|kunstmatige intelligentie|artificial intelligence)\b"),
    ("verpakken", "Verpakken", r"\b(verpak\w*|packag\w*|plastic\w*|karton\w*|cardboard|folie\w*|film\w*|recycl\w*)\b"),
    ("duurzaamheid", "Duurzaamheid", r"\b(duurzaam\w*|sustainab\w*|klimaat\w*|climate\w*|energie\w*|energy|voedselverspilling\w*|food waste|verspilling\w*|circulair\w*|circular\w*)\b"),
    ("inkoop", "Inkoop", r"\b(inkoop\w*|procurement|purchas\w*|leverancier\w*|suppliers?|prijs\w*|prices?|grondstofprijs\w*)\b"),
    ("economie", "Economie", r"\b(economi\w*|economic\w*|omzet\w*|winst\w*|profit\w*|faillissement\w*|bankruptcy|overname\w*|acquisition\w*|fusie\w*|merger\w*|groei\w*|growth|overname\w*)\b"),
    ("personalia", "Personalia en bedrijven", r"\b(benoem\w*|nieuwe directeur\w*|nieuwe eigenaar\w*|appointed|appoint\w*|opent|opening\w*|nieuwe vestiging\w*|overgenomen|takeover)\b"),
]
