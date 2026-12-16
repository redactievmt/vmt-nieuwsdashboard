"""Configuratie van de VMT-titel: onderwerpen, voedselfilter, kolommen en huisstijl.

Andere titels krijgen een eigen module naast deze, met dezelfde namen.

Onderwerpfilters en voedselfilter voor het nieuwsdashboard.

Elk onderwerp heeft een lijst aanverwante trefwoorden (Nederlands en Engels) als
regex, hoofdletterongevoelig. Een artikel krijgt een onderwerp als de titel of de
samenvatting een van die woorden bevat. Woordgrenzen voorkomen losse treffers,
zoals 'wet' in 'wetenschap'.

Het voedselfilter (FOOD_PATTERN) is een poort: alleen artikelen met een term die
specifiek voor voedsel of de voedselsector is, komen op het dashboard, tenzij de
redactie 'ook algemeen' kiest. Algemene woorden als 'markt' of 'water' staan er
bewust niet in.
"""

import re

# Huisstijl en kolommen van deze titel.
KOP = "Nieuwsdashboard"
LOGO_TEKST = "VMT"
GROUPS = {"nl": "Media Nederland", "buitenland": "Media Buitenland",
          "organisaties": "Organisaties en Bedrijven", "eigen": "VMN Titels"}
COLUMNS = [("nl", "Media Nederland"), ("buitenland", "Media Buitenland"),
           ("organisaties", "Organisaties en Bedrijven"), ("eigen", "VMN Titels")]

TOPICS = [
    ("voedselveiligheid", "Voedselveiligheid", r"\b(voedselveiligheid\w*|food ?safety|contaminat\w*|besmet\w*|verontreinig\w*|listeria\w*|salmonella\w*|e\.?\s?coli|campylobacter\w*|norovirus\w*|pathogen\w*|ziekteverwekker\w*|foodborne|voedselinfectie\w*|uitbraak\w*|outbreak\w*|microbiolog\w*|mycotoxin\w*|hygi[eë]n\w*|rasff|food defen[cs]e|vervalsing\w*|voedselfraude|food fraud|adulterat\w*)\b"),
    ("kwaliteit", "Kwaliteit", r"\b(kwaliteit\w*|quality|kwaliteitscontrole\w*|kwaliteitszorg\w*|kwaliteitsmanagement\w*|kwaliteitsmanager\w*|quality assurance|audit\w*|certific\w*|certificaat|certificaten|haccp|brcgs|ifs|fssc|gfsi|iso ?22000|iso ?9001|keurmerk\w*|laboratori\w*|laboratory)\b"),
    ("wetgeving", "Wetgeving", r"\b(wetgeving\w*|wetten?|wetsvoorstel\w*|regelgeving\w*|verordening\w*|richtlijn\w*|legislation|regulations?|regulatory|laws?|directives?|eu-regel\w*|europese regel\w*|wetboek|warenwet|novel food\w*|eur-lex|claimverordening\w*|food law\w*|voedselwetgeving|ppwr|eudr|omnibus)\b"),
    ("handhaving", "Handhaving", r"\b(handhav\w*|enforcement|toezicht\w*|toezichthouder\w*|inspectie\w*|inspection\w*|inspector\w*|inspecteur\w*|nvwa|favv|boete\w*|fines?|sancti\w*|penalt\w*|rechtszaak\w*|lawsuit\w*|jurisprudentie|vervolging\w*|prosecut\w*)\b"),
    ("r-and-d", "R&D", r"(\br&d\b|\bresearch\w*|\bonderzoek\w*|\bwetenschap\w*|\bwetenschappelijk\w*|\bscientific\w*|\bstudie\w*|\bstudy\b|\bstudies\b|\blaboratori\w*|\bproefschrift\w*|\bpublicatie\w*|\bpublication\w*|\bprototype\w*|\bpilot\w*)"),
    ("ingredient", "Ingrediënt", r"\b(ingrediënt\w*|ingredient\w*|grondstof\w*|raw materials?|additief\w*|additives?|toevoegingsmiddel\w*|e-?nummer\w*|e\d{3}[a-z]?|emulgator\w*|emulsifier\w*|stabilisator\w*|stabilizer\w*|verdikkingsmiddel\w*|thickener\w*|zoetstof\w*|sweetener\w*|aroma\w*|smaakstof\w*|flavou?r\w*|kleurstof\w*|colou?rant\w*|conserveringsmiddel\w*|preservative\w*|enzym\w*|enzyme\w*|probiotic\w*|probiotica|vitamin\w*)\b"),
    ("product", "Product", r"\b(producten|product\w*|assortiment\w*|assortment\w*|merk\w*|brands?|lancering\w*|launch\w*|reformulat\w*|herformulering\w*|recept\w*|recipe\w*|houdbaarheid\w*|shelf life|nieuwe smaak\w*|new flavou?r\w*)\b"),
    ("innovatie", "Innovatie", r"\b(innovati\w*|innoveer\w*|startups?|start-ups?|scale-?up\w*|precisiefermentatie|precision fermentation|kweekvlees|cultured meat|cellular agriculture|fermentati\w*|biotech\w*|3d-?print\w*|kunstmatige intelligentie|artificial intelligence|machine learning|robotisering|automatisering|digitalisering)\b"),
    ("duurzaamheid", "Duurzaamheid", r"\b(duurzaam\w*|sustainab\w*|klimaat\w*|climate\w*|co2|co₂|emissi\w*|emission\w*|circulair\w*|circular\w*|energietransitie\w*|netto nul|net zero|regeneratief\w*|regenerative|hernieuwbaar\w*|renewable\w*|food waste|voedselverspilling\w*|voedselverlies\w*|stikstof\w*)\b"),
    ("mvo", "MVO", r"\b(mvo|maatschappelijk\w*|csr|csrd|csddd|esg|due diligence|mensenrecht\w*|human rights|fairtrade|fair trade|eerlijke? handel|ketenverantwoord\w*|ketentransparantie|traceerbaarheid|traceability|biodiversiteit\w*|biodiversity|ontbossing\w*|deforestation|eudr|dierenwelzijn\w*|animal welfare|arbeidsomstandigheden\w*|diversiteit\w*|diversity|inclusie\w*)\b"),
    ("inkoop", "Inkoop", r"\b(inkoop\w*|procurement|purchas\w*|inkopers?|buyers?|leverancier\w*|suppliers?|supply chain\w*|aanbesteding\w*|tenders?|sourcing|inkoopbeleid\w*|contractprijs\w*)\b"),
    ("recalls", "Recalls en incidenten", r"\b(recalls?|terugroep\w*|terugroeping\w*|withdraw\w*|terugtrekking\w*|cyberaanval\w*|cyberattack\w*|hack\w*|ransomware|lekkage\w*|vergiftig\w*|poisoning)\b"),
    ("belgie", "België", r"\b(belgi\w*|belgian|vlaams\w*|vlaanderen|flanders|flemish|afsca|brussel\w*|brussels|wallonië|wallonia|antwerp\w*|ghent|gent\b|leuven)\b"),
    ("economie", "Economie", r"\b(economi\w*|economic\w*|omzet\w*|sales|prijs\w*|price\w*|prices|groei\w*|growth|inflati\w*|beurs\w*|winst\w*|profit\w*|faillissement\w*|bankruptcy|overname\w*|acquisition\w*|fusie\w*|merger\w*|koopkracht\w*|consumer spending|kwartaalcijfers|jaarcijfers|annual results|quarter\w*|tarief\w*|tariff\w*|subsid\w*)\b"),
    ("verpakken", "Verpakken", r"\b(verpak\w*|packag\w*|plastic\w*|statiegeld\w*|deposit\w*|ppwr|pet-?fles\w*|blikken?|kartonnen?|karton\w*|folie\w*|recycl\w*|herbruikbare? verpakk\w*|reusable packag\w*)\b"),
    ("bakkerij", "Bakkerij", r"\b(bakker\w*|bakery|bakeries|brood\w*|bread\w*|meel\w*|flour\w*|gebak\w*|pastry|pastries|koek\w*|biscuit\w*|cookies?|cakes?|taart\w*|croissant\w*|deeg\w*|dough\w*|gist\w*|yeast\w*|banketbakker\w*|glutenvrij\w*|gluten-free)\b"),
    ("vlees", "Vlees", r"\b(vlees\w*|meat\w*|slachter\w*|slaughter\w*|slachthuis\w*|abattoir\w*|varkens\w*|pork\w*|rund\w*|beef\w*|kalfsvlees|veal|lamsvlees|lamb\w*|kip|kippen|chicken\w*|gevogelte\w*|poultry|kalkoen\w*|turkey\w*|worst\w*|sausage\w*|vleeswaren\w*|charcuterie|salami\w*|ham|hammen|spek\w*|bacon|vleesverwerk\w*|hakkerij\w*)\b"),
    ("agf", "AGF", r"\b(agf|groente\w*|vegetables?|fruit\w*|aardappel\w*|potato\w*|potatoes|tomaat\w*|tomato\w*|komkommer\w*|cucumber\w*|paprika\w*|appel\w*|apple\w*|peren?\b|pear\w*|bessen|berries|aardbei\w*|strawberr\w*|uien\b|onion\w*|wortel\w*|carrot\w*|kool\b|cabbage\w*|spinazie|spinach|champignon\w*|mushroom\w*|citrus\w*|sinaasappel\w*|tuinbouw\w*|horticulture)\b"),
    ("zuivel", "Zuivel", r"\b(zuivel\w*|dairy|melk\w*|milk\w*|kaas\w*|cheese\w*|yoghurt\w*|yogurt\w*|boter\w*|butter\w*|room\b|ijs\w*|ice cream\w*|kwark\w*|quark\w*|vla\b|wei\b|whey\w*|caseïne\w*|casein\w*|lactose\w*|zuivelcoöperatie\w*|kefir\w*|skyr\w*)\b"),
    ("eiwitten", "Eiwitten", r"\b(eiwit\w*|protein\w*|vleesvervang\w*|meat alternatives?|meat substitutes?|vleesalternatie\w*|plantaardig\w*|plant-based|plant based|vegan\w*|veganistisch\w*|vegetarisch\w*|vegetarian\w*|veggie\w*|insecten?\b|insect\w*|mycoprote\w*|erwteneiwit\w*|pea protein|soja\w*|soy\w*|tofu\w*|tempeh\w*|seitan\w*|quorn|peulvrucht\w*|legumes?|kikkererwt\w*|chickpea\w*)\b"),
    ("etikettering", "Etikettering", r"\b(etiket\w*|labels?|labell\w*|labeling|claims?|declaratie\w*|nutri-?score|voedingswaarde\w*|nutrition\w*|nutritional\w*|ingredientenlijst\w*|ingredients list|houdbaarheidsdatum\w*|best before|allergeneninformatie\w*|gezondheidsclaim\w*|health claims?|misleiding\w*|misleading\w*)\b"),
]

# Voedselpoort: alleen artikelen met een voedsel- of voedselsectorterm.
FOOD_PATTERN = re.compile(
    r"\b(voedsel\w*|voeding\w*|food\w*|levensmiddel\w*|supermarkt\w*|supermarket\w*|grocer\w*|"
    r"foodservice|food service|horeca|catering|beverage\w*|frisdrank\w*|soft drink\w*|"
    r"bier\b|beer\w*|wijn\w*|wine\w*|koffie\w*|coffee\w*|thee\b|tea\b|chocolad\w*|chocolate\w*|"
    r"snoep\w*|confection\w*|snack\w*|zuivel\w*|dairy|vlees(?!varken|kip|rund|kalf|vee|koe)\w*|meat\w*|kaas\w*|cheese\w*|"
    r"melk(?!vee)\w*|milk\w*|brood\w*|bread\w*|bakker\w*|bakery|bakkerij\w*|groente(?!man\b)\w*|vegetable\w*|"
    r"fruit\w*|aardappel\w*|potato\w*|agf|vis\b|vissen|seafood|eiwit\w*|protein\w*|"
    r"vleesvervang\w*|plant-based|vegan\w*|vegetarisch\w*|vegetarian\w*|ingrediënt\w*|ingredient\w*|"
    r"additief\w*|additives?|e-?nummer\w*|suiker\w*|sugar\w*|kruiden\w*|spice\w*|"
    r"saus\w*|sauce\w*|allergen\w*|allergy|favv|nvwa|efsa|rasff|listeria\w*|salmonella\w*|"
    r"e\.?\s?coli|campylobacter\w*|foodborne|mycotoxin\w*|voedselverspilling|food waste|"
    r"nutri-?score|kweekvlees|cultured meat)\b",
    re.IGNORECASE,
)

PATTERNS = {slug: re.compile(pattern, re.IGNORECASE) for slug, _label, pattern in TOPICS}


def matches(slug, *texts):
    pattern = PATTERNS.get(slug)
    if pattern is None:
        return False
    return any(text and pattern.search(text) for text in texts)




# Voedselmerken en -fabrikanten (géén supermarktketens of brancheorganisaties).
BRAND_PATTERN = re.compile(
    r"\b(unilever|nestl[eé]|heineken|coca-?\s?cola|pepsi\w*|frieslandcampina|friesland campina|campina|"
    r"danone|mondel[eē]z|ferrero|kellogg'?s|lamb weston|vion|cosun|bonduelle|barry callebaut|arla|"
    r"douwe egberts|grolsch|bavaria|oatly|alpro|beyond meat|ben & jerry'?s|knorr|conimex|calv[eé]|"
    r"unox|zwanenberg|hoogenraad|royal a-?ware|tony'?s chocolonely|iglo|aviko|intersnack|lay'?s|"
    r"cargill|kraft heinz|carlsberg|diageo|ab ?inbev|red bull|haribo|verstegen|royal smilde|plukon|"
    r"hengstenberg|vandemoortele|dr\.? oetker|oetker|leerdammer|becel|hellmann'?s|milka|lindt|"
    r"bolletje|verkade|peijnenburg|lipton|chupa chups|wessanen|royal steensma|royal koopmans|"
    r"swinkels|rauch|ferrara|de ruijter|nutricia|numico|friesche vlag|yakult|"
    r"mondelez|mars chocolate|wrigley|pringles|doritos)\b",
    re.IGNORECASE,
)

# Soepel voedselfilter, voor bronnen die ook over de voedselketen gaan (bijv. logistiek).
SOFT_PATTERN = re.compile(
    r"\b(koelketen\w*|koeling\w*|cold chain\w*|cold storage|vriesketen\w*|vriesopslag|"
    r"temperatuurgecontroleerd\w*|distributiecentr\w*|distribution cent\w*|voedselketen\w*|"
    r"food chain\w*|retail\w*|detailhandel\w*|foodretail\w*|food retail\w*|"
    r"food logistics|voedsellogistiek|levensmiddelenlogistiek|houdbaarheid\w*)\b",
    re.IGNORECASE,
)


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


VOEDSELFILTERS = {"streng": "Streng (alleen voedsel)", "soepel": "Soepel (ook voedselketen)", "uit": "Uit (alles)"}
