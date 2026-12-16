"""Kiest de configuratie van de titel en maakt de namen beschikbaar.

De titel komt uit de omgevingsvariabele NIEUWS_TITEL (standaard "vmt"). Elke titel
heeft een module in app/titels/ met dezelfde namen, zoals TOPICS, FOOD_PATTERN,
GROUPS, COLUMNS, KOP en LOGO_TEKST.
"""

import importlib
import os

TITEL = os.environ.get("NIEUWS_TITEL", "vmt")
_config = importlib.import_module(f"app.titels.{TITEL}")
globals().update({naam: waarde for naam, waarde in vars(_config).items() if not naam.startswith("__")})
