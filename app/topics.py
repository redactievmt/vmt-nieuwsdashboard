"""Titels, onderwerpen en voedselfilter.

Elke titel heeft een module in app/titels/ met de data: TOPICS, FOOD_PATTERN,
BRAND_PATTERN, SOFT_PATTERN, GROUPS, COLUMNS, KOP en LOGO_TEKST. Hier worden alle
titels ingelezen, en staan de filterfuncties die voor elke titel hetzelfde werken.

De namen zonder titel (TOPICS, food_pass, ...) horen bij VMT, zodat bestaande code blijft werken.
"""

import importlib
import pkgutil
import re
from types import SimpleNamespace

from . import titels as _titels_pakket


def _laad_titel(naam):
    mod = importlib.import_module(f"app.titels.{naam}")
    cfg = SimpleNamespace(**{k: v for k, v in vars(mod).items() if not k.startswith("__")})
    cfg.NAAM = naam
    cfg.PATTERNS = {slug: re.compile(pattern, re.IGNORECASE) for slug, _label, pattern in cfg.TOPICS}
    return cfg


TITELS = {naam: _laad_titel(naam) for _f, naam, _ispkg in pkgutil.iter_modules(_titels_pakket.__path__)
          if not naam.startswith("_")}
STANDAARD_TITEL = "vmt"


def matches_voor(cfg, slug, *texts):
    pattern = cfg.PATTERNS.get(slug)
    if pattern is None:
        return False
    return any(text and pattern.search(text) for text in texts)


def is_food_voor(cfg, *texts):
    return any(text and (cfg.FOOD_PATTERN.search(text) or cfg.BRAND_PATTERN.search(text)) for text in texts)


def food_pass_voor(cfg, mode, *texts):
    """Mag een artikel van een bron met dit voedselfilter op het dashboard?

    uit: altijd; streng: alleen voedselartikelen; soepel: ook voedselketen-artikelen.
    """
    if mode == "uit":
        return True
    if is_food_voor(cfg, *texts):
        return True
    if mode == "soepel":
        return any(text and cfg.SOFT_PATTERN.search(text) for text in texts)
    return False


_standaard = TITELS[STANDAARD_TITEL]
TOPICS = _standaard.TOPICS
COLUMNS = _standaard.COLUMNS
GROUPS = _standaard.GROUPS
KOP = _standaard.KOP
LOGO_TEKST = _standaard.LOGO_TEKST
LOGO_BESTAND = _standaard.LOGO_BESTAND
FOOD_PATTERN = _standaard.FOOD_PATTERN
BRAND_PATTERN = _standaard.BRAND_PATTERN
SOFT_PATTERN = _standaard.SOFT_PATTERN
VOEDSELFILTERS = _standaard.VOEDSELFILTERS
PATTERNS = _standaard.PATTERNS


def matches(slug, *texts):
    return matches_voor(_standaard, slug, *texts)


def is_food(*texts):
    return is_food_voor(_standaard, *texts)


def food_pass(mode, *texts):
    return food_pass_voor(_standaard, mode, *texts)
