"""Kiest de configuratie van de titel en voert de filters uit.

De titel komt uit de omgevingsvariabele NIEUWS_TITEL (standaard "vmt"). Elke titel
heeft een module in app/titels/ met de data: TOPICS, FOOD_PATTERN, BRAND_PATTERN,
SOFT_PATTERN, GROUPS, COLUMNS, KOP en LOGO_TEKST. De filterfuncties staan hier en
werken voor elke titel hetzelfde.
"""

import importlib
import os
import re

TITEL = os.environ.get("NIEUWS_TITEL", "vmt")
_config = importlib.import_module(f"app.titels.{TITEL}")
globals().update({naam: waarde for naam, waarde in vars(_config).items() if not naam.startswith("__")})

PATTERNS = {slug: re.compile(pattern, re.IGNORECASE) for slug, _label, pattern in TOPICS}


def matches(slug, *texts):
    pattern = PATTERNS.get(slug)
    if pattern is None:
        return False
    return any(text and pattern.search(text) for text in texts)

# Voedselmerken en -fabrikanten (géén supermarktketens of brancheorganisaties).
def is_food(*texts):
    return any(text and (FOOD_PATTERN.search(text) or BRAND_PATTERN.search(text)) for text in texts)

def food_pass(mode, *texts):
    """Mag een artikel van een bron met dit voedselfilter op het dashboard?

    uit: altijd; streng: alleen voedselartikelen; soepel: ook voedselketen-artikelen.
    """
    if mode == "uit":
        return True
    if is_food(*texts):
        return True
    if mode == "soepel":
        return any(text and SOFT_PATTERN.search(text) for text in texts)
    return False
