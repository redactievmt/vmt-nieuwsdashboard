# VMT nieuwsdashboard

Verzamelt koppen van de websites die de redactie kiest (concurrenten, bedrijven, toezichthouders, brancheorganisaties) en toont ze in één chronologische nieuwsstroom.

## Status

**Fase 1 (klaar):** bronnen met een feed, de planner, de worker en de nieuwspagina.

Nog niet gebouwd (volgende fasen):
- Fase 2: herkenning van bronnen met de AI-selectorlus, en het bevestigingsscherm.
- Fase 3: JSON-endpoints, de browser-fallback en de volledige foutafhandeling.
- Fase 4: redactiereview en bulkimport.
- Tweetalige interface (Nederlands en Engels). Nu is alles Nederlands.

## Lokaal draaien

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt -r requirements-dev.txt
cp .env.example .env          # vul NIEUWS_PASSWORD in
export $(grep -v '^#' .env | xargs)
.venv/bin/python -m pytest    # alle tests
.venv/bin/flask --app wsgi run --port 8000
```

Open http://localhost:8000. Inloggen met gebruikersnaam `redactie` en het wachtwoord uit `NIEUWS_PASSWORD`.

De planner en worker draaien apart:

```bash
.venv/bin/python -m app.worker
```

## Op de server zetten

Doel: de Google Cloud VM `vmt-nieuwsdashboard` (e2-micro, europe-west4, Ubuntu 26.04 LTS, vast IP).

1. Inloggen via SSH en de repo klonen.
2. `python3 -m venv` aanmaken en `requirements.txt` installeren.
3. `.env` aanmaken met `NIEUWS_PASSWORD` en `NIEUWS_SECRET`.
4. Twee systemd-services aanmaken: één voor de webapp (gunicorn met `wsgi:app`) en één voor de worker (`python -m app.worker`).
5. Een reverse proxy met HTTPS zetten (bijvoorbeeld Caddy). De firewall staat alleen HTTPS en SSH toe.

De stappen 4 en 5 zijn nog niet automatisch; die doen we bij de eerste uitrol.

## Een bron toevoegen

1. Ga naar **Bronnen** en klik op **Bron toevoegen**.
2. Vul een naam, het **feedadres** (RSS of Atom) en een categorie in.
3. Kies de controlefrequentie. Je kunt een actief venster instellen, bijvoorbeeld 07:00 tot 19:00.
4. Opslaan. De eerste controle volgt binnen een minuut.

Een bron die vijf keer definitief mislukt, wordt uitgeschakeld en krijgt een reden in gewone taal. Via **Weer aanzetten** kun je hem opnieuw activeren.

## Veiligheid

- Bronadressen worden gecontroleerd vóór elke aanvraag, ook bij doorverwijzingen. Interne netwerken, localhost en de metadata-service worden geweigerd.
- robots.txt wordt standaard gerespecteerd. Per bron kun je dat uitzetten, als redactiebesluit.
- Er is een wachttijd van 5 seconden per site.

## Bekende beperkingen (fase 1)

- Er is één inlog voor de hele redactie, via HTTP Basic-auth. Er is nog geen CSRF-bescherming op de formulieren; dat moet vóór de uitrol nog gebeuren.
- Het veiligheidscontrole op IP-adressen gebeurt vóór de aanvraag. Een DNS-rebinding-aanval tussen controle en verbinding is nog niet afgedekt.
- Artikeltekst (de body) wordt niet opgehaald. Zoeken werkt op titel en samenvatting uit de feed.
- Favicons worden opgehaald via `/favicon.ico` van de site, niet uit de pagina zelf.
