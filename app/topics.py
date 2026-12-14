"""Onderwerp-filters voor het nieuwsdashboard.

Elk onderwerp is een trefwoordpatroon (regex, hoofdletterongevoelig) dat wordt
gezocht in de titel en de samenvatting van een artikel. De lijst is gebaseerd op
de 25 meest gebruikte, niet-verborgen tags in het VMT-CMS, zonder nieuwsbrief-
tags (Nieuws, Nieuws 1, Nieuws 2, Highlight, Must Read) en zonder format-tags
(VMT magazine, Achtergrond, Analyse, Column, Interview).
"""

import re

TOPICS = [
    ("wetgeving", "Wetgeving", r"\b(wetgeving|wetten?|wetsvoorstel|regelgeving|verordening|richtlijn|law|laws|regulation|regulations|legislation|directive)\b"),
    ("belgie", "België", r"\b(belgi\w*|vlaams\w*|vlaanderen|favv)\b"),
    ("voedselveiligheid", "Voedselveiligheid", r"\b(voedselveiligheid|food safety|contaminat\w*|besmet\w*|listeria|salmonella|e\.?\s?coli|pathogen\w*|outbreak\w*|uitbraak\w*)\b"),
    ("economie", "Economie", r"\b(economie|economisch\w*|economy|economic|markt\w*|market\w*|omzet|prijs\w*|price\w*|groei|growth|inflatie|inflation|beurs\w*|sales)\b"),
    ("recalls", "Recalls en incidenten", r"\b(incident\w*|hack\w*|cyberaanval\w*|cyberattack\w*|withdraw\w*)\b"),
    ("eiwitten", "Eiwitten", r"\b(eiwit\w*|protein\w*|vleesvervanger\w*|meat alternative\w*)\b"),
    ("duurzaamheid", "Duurzaamheid", r"\b(klimaat\w*|climate|co2|circulair\w*|circular|mvo|esg|emissie\w*|sustainab\w*|emission\w*)\b"),
    ("gevaren", "Gevaren en risico's", r"\b(risico\w*|risk\w*|gevaar\w*|hazard\w*|schimmel\w*|mycotoxin\w*|toxin\w*|giftig\w*|contaminant\w*)\b"),
    ("suiker", "Suiker en zoetstoffen", r"\b(suiker\w*|sugar\w*|zoetstof\w*|sweetener\w*|suikertaks)\b"),
    ("ingredienten", "Ingrediënten", r"\b(ingrediënt\w*|ingredient\w*|grondstof\w*|raw material\w*|additief\w*|additive\w*)\b"),
    ("kleur-smaak", "Kleur- en smaakstoffen", r"\b(kleurstof\w*|smaakstof\w*|colou?r\w*|flavou?r\w*|aroma\w*)\b"),
    ("olien-vetten", "Oliën en vetten", r"\b(olie\w*|vet|vetten|vetzuur\w*|oil|oils|fat|fats|palm\w*)\b"),
    ("koolhydraten", "Koolhydraten en vezels", r"\b(koolhydraat\w*|carbohydrate\w*|vezel\w*|fib(?:er|re)\w*)\b"),
    ("verpakken", "Verpakken", r"\b(verpak\w*|packag\w*|plastic\w*|statiegeld\w*|deposit\w*)\b"),
    ("productie", "Duurzame productie", r"\b(productie\w*|production|fabriek\w*|factor(?:y|ies)|manufactur\w*)\b"),
    ("hygiene", "Hygiëne", r"\b(hygi[eë]n\w*|hygien\w*|reinig\w*|schoonmaak\w*|cleaning|sanitat\w*|desinfect\w*)\b"),
    ("kwaliteit", "Kwaliteitszorg", r"\b(kwaliteit\w*|quality|audit\w*|certific\w*|haccp|brcgs|ifs|iso)\b"),
    ("duurzaam", "Duurzaam", r"\b(duurzaam\w*|sustainable)\b"),
    ("strategie", "Strategie", r"\b(strategie\w*|strategy|overname\w*|acquisition\w*|fusie\w*|merger\w*|investering\w*|investment\w*|investeer\w*)\b"),
    ("innovatie", "Innovatie", r"\b(innovati\w*|startup\w*|start-up\w*|lancering\w*|launch\w*|nieuw product\w*|new product\w*)\b"),
    ("beleid", "Beleid", r"\b(beleid\w*|policy|policies|overheid\w*|government\w*|kabinet\w*|minister\w*|politi\w*)\b"),
    ("plantaardig", "Plantaardige eiwitten", r"\b(plantaardig\w*|plant-based|vegan\w*|vegetarisch\w*|vegetarian\w*|vleesvervang\w*)\b"),
    ("procestechnologie", "Procestechnologie", r"\b(procestechnolog\w*|procesinstallatie\w*|process\w*|machine\w*|apparatuur|equipment|technolog\w*)\b"),
    ("recall", "Recall", r"\b(recall\w*|terugroep\w*)\b"),
    ("etikettering", "Etikettering", r"\b(etiket\w*|label\w*|claim\w*|declaratie\w*|nutri-score|labelling|labeling)\b"),
]

PATTERNS = {slug: re.compile(pattern, re.IGNORECASE) for slug, _label, pattern in TOPICS}


def matches(slug, *texts):
    pattern = PATTERNS.get(slug)
    if pattern is None:
        return False
    return any(text and pattern.search(text) for text in texts)
