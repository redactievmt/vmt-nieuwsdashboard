"""Webpagina's: de nieuwsstroom en het bronnenbeheer."""

import hashlib
import hmac
import math
import os
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode, urlsplit

from flask import Flask, Response, abort, flash, g, redirect, render_template_string, request, session, url_for

from . import sources as src
from .db import connect, init_db, iso, utcnow
from .topics import STANDAARD_TITEL, TITELS, food_pass_voor, matches_voor
from .worker import TZ

PAGE_SIZE = 50
DAGEN = ["maandag", "dinsdag", "woensdag", "donderdag", "vrijdag", "zaterdag", "zondag"]
MAANDEN = ["januari", "februari", "maart", "april", "mei", "juni", "juli",
           "augustus", "september", "oktober", "november", "december"]
PERIODS = {"vandaag": "Vandaag", "week": "Afgelopen week", "30dagen": "Afgelopen 30 dagen"}
# Categorieën die we niet als filterknop tonen (artikelen blijven wel zichtbaar onder "alles").
VERBORGEN_CATEGORIEEN = {"overig", "distributie", "foodnieuws", "toezicht", "logistiek"}

# Japans, Chinees en Koreaans: titels in deze schriften tonen we niet (bron publiceert soms vertalingen).
_CJK = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af\uff66-\uff9f]")


def has_cjk(text):
    return bool(text) and _CJK.search(text) is not None


def topic_match(titel, slug, title, lead):
    return matches_voor(TITELS[titel], slug, title, lead)


def food_match(titel, mode, title, lead):
    return food_pass_voor(TITELS[titel], mode, title, lead)


STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")


BASE = """<!doctype html>
<html lang="nl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>VMT nieuws · {{ title }}</title>
<style>
body{font-family:system-ui,sans-serif;margin:0;background:#fbeef4;color:#1d1d1b}
header{background:#1f1a5c;color:#fff;padding:10px 20px;display:flex;gap:20px;align-items:center}
.logo{background:#fff;color:#1f1a5c;font-weight:800;letter-spacing:.02em;padding:2px 7px;border-radius:4px;font-size:13px;border-bottom:3px solid #e6007e}
header strong{font-weight:600;font-size:16px}
.login{max-width:340px;margin:40px auto;background:#fff;border-radius:6px;padding:20px}
.login h2{margin-top:0}
.fout{background:#fde8f2;color:#8a0045;padding:8px 10px;border-radius:4px;margin-bottom:10px;font-size:14px}
.logo-box{background:#fff;border-radius:4px;padding:4px 8px;display:inline-flex;align-items:center}
.logo-box img{display:block}
header a{color:#fff;text-decoration:none;opacity:.85} header a:hover{opacity:1}
.titelkeuze{font-size:14px;padding:4px 6px;border-radius:4px;border:0}
main{max-width:1400px;margin:0 auto;padding:20px}
.columns{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px;align-items:start}
.column h3{font-size:16px;text-transform:uppercase;letter-spacing:.04em;color:#e6007e;margin:22px 0 4px}
.muted{color:#888;font-size:14px}
@media (max-width:900px){.columns{grid-template-columns:1fr}}
h2{margin:28px 0 8px;font-size:15px;text-transform:uppercase;letter-spacing:.04em;color:#1f1a5c}
.bar.chips{gap:2px;margin:3px 0}
.zoekbalk{display:flex;gap:6px;width:300px;margin:0 6px 0 0}
.zoekbalk input{flex:1;min-width:0}
.chips a{display:inline-block;margin:0;padding:2px 8px;border-radius:12px;background:#fff;color:#1f1a5c;text-decoration:none;font-size:12px;border:1px solid #efc3d8}
.chips a:hover{border-color:#e6007e}
.chips a.on{background:#1f1a5c;color:#fff;border-color:#1f1a5c}
.bar{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin:14px 0}
input,select{padding:6px 8px;font-size:14px}
.item{background:#fff;border-radius:6px;padding:10px 14px;margin-bottom:8px}
.item .meta{font-size:13px;color:#666;display:flex;gap:8px;align-items:center}
.item .meta img{width:16px;height:16px}
.item a.title{font-size:14px;color:#1f1a5c;text-decoration:none;font-weight:600}
.item .lead{font-size:12px;color:#444;margin-top:4px}
.pager{margin:20px 0;display:flex;gap:8px}
.pager a{padding:6px 10px;background:#fff;border-radius:4px;text-decoration:none;color:#1f1a5c}
.error{background:#fbe3e0;padding:10px 14px;border-radius:6px;margin-bottom:10px}
.ok{background:#dff3e4;padding:10px 14px;border-radius:6px;margin-bottom:10px}
table{width:100%;border-collapse:collapse;background:#fff}
td,th{padding:8px;border-bottom:1px solid #eee;text-align:left;font-size:14px;vertical-align:top}
.off{color:#a31b1b} .btn{padding:6px 12px;background:#1f1a5c;color:#fff;border:0;border-radius:4px;text-decoration:none;cursor:pointer}
.btn.danger{background:#a31b1b}
form.stack label{display:block;margin:10px 0 2px;font-size:14px}
form.stack input[type=text],form.stack select{width:100%;box-sizing:border-box}
</style></head>
<body>
<header>{% if has_logo %}<span class="logo-box"><img src="{{ url_for('static', filename=logo_bestand) }}" alt="{{ logo_tekst }}" height="22"></span>{% else %}<span class="logo">{{ logo_tekst }}</span>{% endif %}<strong>{{ kop }}</strong>
<select class="titelkeuze" aria-label="Titel" onchange="location.href='/titel/' + this.value">{% for t in titel_tabs %}<option value="{{ t.naam }}" {{ 'selected' if t.on }}>{{ t.label }}</option>{% endfor %}</select>
<a href="{{ url_for('news') }}">Nieuws</a>
<a href="{{ url_for('sources') }}">Bronnen</a><a href="{{ url_for('logout') }}">Uitloggen</a></header>
<main>
{% with messages = get_flashed_messages() %}{% for m in messages %}<div class="ok">{{ m }}</div>{% endfor %}{% endwith %}
{{ body|safe }}
</main></body></html>"""


def _render(title, body, **context):
    inner = render_template_string(body, title=title, **context)
    return render_template_string(BASE, title=title, body=inner)


def _local_midnight_utc(now):
    local = now.astimezone(TZ).replace(hour=0, minute=0, second=0, microsecond=0)
    return local.astimezone(timezone.utc)


# Kolommen op de nieuwspagina, in volgorde. De sleutel is de groep van de bron.


def _group_rows(rows, today):
    """Zet items (al op volgorde) om in dagkoppen met hun artikelen."""
    groups = []
    for row in rows:
        local = datetime.strptime(row["sort_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).astimezone(TZ)
        heading = _day_heading(local.date(), today)
        if not groups or groups[-1]["heading"] != heading:
            groups.append({"heading": heading, "items": []})
        groups[-1]["items"].append({
            "title": row["title"], "url": row["url"], "lead": row["lead"],
            "source": row["source_name"], "source_id": row["source_id"],
            "time": local.strftime("%H:%M"),
        })
    return groups


def _day_heading(day, today):
    if day == today:
        return "Vandaag"
    if day == today - timedelta(days=1):
        return "Gisteren"
    return f"{DAGEN[day.weekday()].capitalize()} {day.day} {MAANDEN[day.month - 1]}"


def _fts_query(text):
    words = [w for w in text.split() if w]
    return " ".join('"' + w.replace('"', '""') + '"*' for w in words)


def create_app(db_path=None):
    init_db(db_path)
    app = Flask(__name__)
    app.config["DB_PATH"] = db_path

    @app.context_processor
    def titel_context():
        titel = getattr(g, "titel", STANDAARD_TITEL)
        cfg = TITELS[titel]
        return {
            "kop": cfg.KOP,
            "logo_tekst": cfg.LOGO_TEKST,
            "logo_bestand": cfg.LOGO_BESTAND,
            "has_logo": os.path.exists(os.path.join(STATIC_DIR, cfg.LOGO_BESTAND)),
            "titel_tabs": [{"naam": naam, "label": c.LOGO_TEKST, "on": naam == titel} for naam, c in TITELS.items()],
        }

    @app.before_request
    def huidige_titel():
        kies = session.get("titel", STANDAARD_TITEL)
        g.titel = kies if kies in TITELS else STANDAARD_TITEL

    password = os.environ.get("NIEUWS_PASSWORD")
    # Sessiesleutel: eigen NIEUWS_SECRET, anders afgeleid van het wachtwoord (nooit een vaste standaard).
    app.secret_key = os.environ.get("NIEUWS_SECRET") or hashlib.sha256(
        ("sessie:" + (password or "geen-wachtwoord")).encode()).hexdigest()
    app.permanent_session_lifetime = timedelta(days=7)

    @app.before_request
    def require_login():
        if not password:
            return Response("NIEUWS_PASSWORD is niet ingesteld op de server.", status=503)
        if request.path in ("/health", "/login") or request.path.startswith("/static/"):
            return None
        if session.get("ingelogd"):
            return None
        # Een Basic-auth-header werkt ook nog (voor scripts); er komt geen inlogpopup meer.
        auth = request.authorization
        if auth and auth.username == "redactie" and hmac.compare_digest(auth.password or "", password):
            session["ingelogd"] = True
            session.permanent = True
            return None
        return redirect(url_for("login", naar=request.full_path if request.query_string else request.path))

    def veilig_naar(doel):
        """Alleen interne paden toestaan als doel na inloggen."""
        if not doel or not doel.startswith("/") or doel.startswith("//"):
            return url_for("news")
        parts = urlsplit(doel)
        return doel if not parts.scheme and not parts.netloc else url_for("news")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        fout = None
        naar = request.values.get("naar", "")
        if request.method == "POST":
            gebruiker = request.form.get("gebruiker", "").strip()
            wachtwoord = request.form.get("wachtwoord", "")
            if password and hmac.compare_digest(gebruiker, "redactie") and hmac.compare_digest(wachtwoord, password):
                session.clear()
                session.permanent = True
                session["ingelogd"] = True
                return redirect(veilig_naar(naar))
            fout = "Gebruikersnaam of wachtwoord klopt niet."
        body = render_template_string("""
<div class="login">
  <h2>Inloggen</h2>
  {% if fout %}<div class="fout">{{ fout }}</div>{% endif %}
  <form method="post" class="stack">
    <input type="hidden" name="naar" value="{{ naar }}">
    <label>Gebruikersnaam</label><input type="text" name="gebruiker" value="redactie" autocomplete="username" required>
    <label>Wachtwoord</label><input type="password" name="wachtwoord" autocomplete="current-password" required autofocus>
    <button class="btn" type="submit">Inloggen</button>
  </form>
</div>""", fout=fout, naar=naar)
        return _render("Inloggen", body)

    @app.route("/uitloggen")
    def logout():
        session.clear()
        return redirect(url_for("login"))

    @app.route("/titel/<naam>")
    def kies_titel(naam):
        if naam in TITELS:
            session["titel"] = naam
        return redirect(url_for("news"))

    def db():
        if "conn" not in g:
            g.conn = connect(app.config["DB_PATH"])
            g.conn.create_function("has_cjk", 1, has_cjk)
            g.conn.create_function("topic_match", 4, topic_match)
            g.conn.create_function("food_match", 4, food_match)
        return g.conn

    @app.teardown_request
    def close_db(_exc):
        conn = g.pop("conn", None)
        if conn is not None:
            conn.close()

    @app.route("/health")
    def health():
        return "ok"

    @app.route("/")
    def news():
        now = utcnow()
        category = request.args.get("categorie", "")
        period = request.args.get("periode", "30dagen")
        if period not in PERIODS:
            period = "30dagen"
        text = request.args.get("q", "").strip()
        cfg = TITELS[g.titel]
        valid_topics = {slug for slug, _l, _p in cfg.TOPICS}
        topics = []
        for slug in request.args.get("onderwerp", "").split(","):
            if slug in valid_topics and slug not in topics:
                topics.append(slug)
        topic = ",".join(topics)
        breed = request.args.get("breed") == "1"
        show_leads = request.args.get("leads", "1") != "0"
        try:
            page = max(1, int(request.args.get("pagina", 1)))
        except ValueError:
            page = 1

        if period == "vandaag":
            cutoff = _local_midnight_utc(now)
        elif period == "week":
            cutoff = now - timedelta(days=7)
        else:
            cutoff = now - timedelta(days=30)

        where = ["i.sort_at >= ?", "bt.titel = ?", "NOT has_cjk(i.title)"]
        params = [iso(cutoff), g.titel]
        fts = _fts_query(text)
        if fts:
            where.append("i.id IN (SELECT rowid FROM items_fts WHERE items_fts MATCH ?)")
            params.append(fts)
        if topics:
            # Meerdere onderwerpen combineren: een artikel hoort erbij als het bij één van de gekozen onderwerpen past.
            where.append("(" + " OR ".join("topic_match(?, ?, i.title, COALESCE(i.lead, ''))" for _ in topics) + ")")
            params.extend(x for slug in topics for x in (g.titel, slug))
        if not breed:
            where.append("food_match(bt.titel, bt.voedselfilter, i.title, COALESCE(i.lead, ''))")
        base_where = " AND ".join(where)
        base_params = list(params)

        conn = db()
        chip_rows = conn.execute(
            f"""SELECT bt.category AS cat, COUNT(*) AS n FROM items i
                JOIN sources s ON s.id = i.source_id
                JOIN bron_titels bt ON bt.source_id = s.id
                WHERE {base_where} GROUP BY bt.category ORDER BY n DESC, bt.category""",
            base_params,
        ).fetchall()
        total_all = sum(row["n"] for row in chip_rows)

        if category:
            where.append("bt.category = ?")
            params.append(category)
        full_where = " AND ".join(where)

        col_totals = {}
        for key, _label in cfg.COLUMNS:
            col_totals[key] = conn.execute(
                f"SELECT COUNT(*) FROM items i JOIN sources s ON s.id = i.source_id JOIN bron_titels bt ON bt.source_id = s.id WHERE {full_where} AND bt.groep = ?",
                params + [key],
            ).fetchone()[0]
        pages = max(1, max(math.ceil(t / PAGE_SIZE) for t in col_totals.values()))
        page = min(page, pages)

        today = now.astimezone(TZ).date()
        columns = []
        for key, label in cfg.COLUMNS:
            rows = conn.execute(
                f"""SELECT i.*, s.name AS source_name, s.id AS source_id
                    FROM items i JOIN sources s ON s.id = i.source_id JOIN bron_titels bt ON bt.source_id = s.id
                    WHERE {full_where} AND bt.groep = ?
                    ORDER BY i.sort_at DESC, i.id DESC LIMIT ? OFFSET ?""",
                params + [key, PAGE_SIZE, (page - 1) * PAGE_SIZE],
            ).fetchall()
            columns.append({"label": label, "total": col_totals[key], "groups": _group_rows(rows, today)})

        def link(**changes):
            args = {"categorie": category, "periode": period, "q": text, "onderwerp": topic,
                    "breed": "1" if breed else "",
                    "leads": "1" if show_leads else "0", "pagina": 1}
            args.update(changes)
            args = {k: v for k, v in args.items() if v not in ("", None) and not (k == "pagina" and v == 1)}
            return "?" + urlencode(args)

        # Geen "Alles"-knop: een actieve categorie zet je uit door er nogmaals op te klikken.
        chips = [{"label": r["cat"], "n": r["n"],
                  "href": link(categorie="" if category == r["cat"] else r["cat"]),
                  "on": category == r["cat"]}
                 for r in chip_rows if r["cat"].lower() not in VERBORGEN_CATEGORIEEN]
        topic_chips = [{"label": "Ook algemeen nieuws: aan" if breed else "Ook algemeen nieuws: uit",
                        "href": link(breed="" if breed else "1"), "on": breed}]
        for slug, label, _pattern in cfg.TOPICS:
            on = slug in topics
            new = [t for t in topics if t != slug] if on else topics + [slug]
            topic_chips.append({"label": label, "href": link(onderwerp=",".join(new)), "on": on})
        topic_chips += [{"label": "Selecties uitzetten", "href": link(onderwerp=""), "on": False}]
        periods = [{"label": label, "href": link(periode=key, pagina=1), "on": key == period}
                   for key, label in PERIODS.items()]
        pager = [{"n": n, "href": link(pagina=n), "on": n == page} for n in range(1, pages + 1)] if pages > 1 else []

        body = """
<div class="bar chips">
  <form method="get" class="zoekbalk">
    <input type="hidden" name="categorie" value="{{ category }}">
    <input type="hidden" name="periode" value="{{ period }}">
    <input type="hidden" name="leads" value="{{ '1' if show_leads else '0' }}">
    <input type="search" name="q" value="{{ text }}" placeholder="Zoek in titels en samenvattingen">
    <button class="btn" type="submit">Zoek</button>
  </form>
  {% for p in periods %}<a class="{{ 'on' if p.on }}" href="{{ p.href }}">{{ p.label }}</a>{% endfor %}
  <a class="{{ 'on' if not show_leads }}" href="{{ leads_href }}">{{ 'Verberg samenvattingen' if show_leads else 'Toon samenvattingen' }}</a>
</div>
<div class="bar chips">{% for c in chips %}<a class="{{ 'on' if c.on }}" href="{{ c.href }}">{{ c.label }} ({{ c.n }})</a>{% endfor %}</div>
<div class="bar chips">{% for t in topic_chips %}<a class="{{ 'on' if t.on }}" href="{{ t.href }}">{{ t.label }}</a>{% endfor %}</div>
{% if not total_items %}<p>Geen artikelen gevonden voor deze filters.</p>{% endif %}
<div class="columns">
{% for col in columns %}
  <div class="column">
    <h3>{{ col.label }} <small>({{ col.total }})</small></h3>
    {% for g in col.groups %}
      <h2>{{ g.heading }}</h2>
      {% for it in g["items"] %}
      <div class="item">
        <div class="meta"><img src="{{ url_for('favicon', source_id=it.source_id) }}" alt="" width="16" height="16"> {{ it.source }} · {{ it.time }}</div>
        <a class="title" href="{{ it.url }}" rel="noopener" target="_blank">{{ it.title }}</a>
        {% if show_leads and it.lead %}<div class="lead">{{ it.lead }}</div>{% endif %}
      </div>
      {% endfor %}
    {% else %}<p class="muted">Geen artikelen.</p>{% endfor %}
  </div>
{% endfor %}
</div>
{% if pager %}<div class="pager">{% for p in pager %}<a href="{{ p.href }}" {% if p.on %}style="background:#1f1a5c;color:#fff"{% endif %}>{{ p.n }}</a>{% endfor %}</div>{% endif %}
"""
        leads_href = link(leads="0" if show_leads else "1")
        return _render(
            "Nieuws", body, category=category, period=period, text=text, show_leads=show_leads,
            periods=periods, chips=chips, topic_chips=topic_chips, topic=topic, columns=columns,
            total_items=sum(col_totals.values()), pager=pager, leads_href=leads_href,
        )

    @app.route("/favicon/<int:source_id>")
    def favicon(source_id):
        from .fetcher import FAVICON_DIR
        path = os.path.join(FAVICON_DIR, f"{source_id}.ico")
        if os.path.exists(path):
            with open(path, "rb") as handle:
                return Response(handle.read(), mimetype="image/x-icon")
        # Standaard voor bronnen zonder eigen icoon: een gekleurd balletje.
        bolletje = ('<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16">'
                    '<circle cx="8" cy="8" r="6" fill="#e6007e"/></svg>')
        return Response(bolletje, mimetype="image/svg+xml")

    @app.route("/bronnen")
    def sources():
        rows = db().execute(
            """SELECT s.*, bt.category AS titel_categorie, bt.groep AS titel_groep,
                      bt.voedselfilter AS titel_voedselfilter,
                      (SELECT COUNT(*) FROM items i WHERE i.source_id = s.id) AS items
               FROM sources s JOIN bron_titels bt ON bt.source_id = s.id AND bt.titel = ?
               ORDER BY s.active DESC, bt.category, s.name""",
            (g.titel,),
        ).fetchall()
        body = """
<p><a class="btn" href="{{ url_for('source_new') }}">Bron toevoegen</a></p>
<table>
<tr><th>Naam</th><th>Categorie</th><th>Frequentie</th><th>Status</th><th>Artikelen</th><th></th></tr>
{% for s in rows %}
<tr>
  <td>{{ s.name }}<br><small>{{ s.feed_url }}</small></td>
  <td>{{ s.titel_categorie }}<br><small>{{ groepen[s.titel_groep] }}</small></td>
  <td>{{ freq[s.frequency_minutes] }}{% if s.window_start %}<br><small>{{ s.window_start }}–{{ s.window_end }}</small>{% endif %}</td>
  <td>{% if s.active %}Actief{% if s.failure_count %}<br><small>{{ s.failure_count }} mislukt{{ 'e' if s.failure_count > 1 }}</small>{% endif %}
      {% if s.last_error %}<br><small>{{ s.last_error }}</small>{% endif %}
      {% else %}<span class="off">Uitgeschakeld</span><br><small>{{ s.disabled_reason }}<br>sinds {{ s.disabled_at }}</small>{% endif %}</td>
  <td>{{ s.items }}</td>
  <td>
    <a href="{{ url_for('source_edit', source_id=s.id) }}">bewerken</a><br>
    <a href="{{ url_for('source_delete', source_id=s.id) }}">verwijderen</a>
    {% if not s.active %}<form method="post" action="{{ url_for('source_reactivate', source_id=s.id) }}"><button class="btn" type="submit">Weer aanzetten</button></form>{% endif %}
  </td>
</tr>
{% else %}<tr><td colspan="6">Nog geen bronnen.</td></tr>{% endfor %}
</table>
<h2>Bronnen kopiëren van een andere titel</h2>
<form method="post" action="{{ url_for('source_copy') }}" class="stack">
  <label>Van titel</label>
  <select name="van">{% for t in andere_titels %}<option value="{{ t.naam }}">{{ t.label }}</option>{% endfor %}</select>
  <label>Groepen</label>
  {% for key, label in groepen.items() %}<label><input type="checkbox" name="groep" value="{{ key }}"> {{ label }}</label>{% endfor %}
  <button class="btn" type="submit">Kopiëren naar deze titel</button>
</form>
"""
        andere_titels = [{"naam": naam, "label": c.LOGO_TEKST} for naam, c in TITELS.items() if naam != g.titel]
        return _render("Bronnen", body, rows=rows, freq=src.FREQUENCIES, groepen=src.GROUPS,
                       andere_titels=andere_titels)

    def _form_page(title, values, errors, source_id=None):
        categories = [r["category"] for r in db().execute(
            "SELECT DISTINCT category FROM bron_titels WHERE titel = ? ORDER BY category", (g.titel,))]
        body = """
<h2>{{ title }}</h2>
{% for e in errors %}<div class="error">{{ e }}</div>{% endfor %}
<form method="post" class="stack">
  <label>Naam</label><input type="text" name="name" value="{{ v.name or '' }}" required>
  <label>Feedadres (RSS of Atom)</label><input type="text" name="feed_url" value="{{ v.feed_url or '' }}" required>
  <label>Paginaadres (optioneel, alleen voor de link)</label><input type="text" name="page_url" value="{{ v.page_url or '' }}">
  <label>Categorie</label><input type="text" name="category" list="cats" value="{{ v.category or 'Overig' }}">
  <label>Groep (bepaalt de kolom op het nieuwsoverzicht)</label>
  <select name="groep">{% for key, label in groepen.items() %}<option value="{{ key }}" {{ 'selected' if (v.groep or 'nl') == key }}>{{ label }}</option>{% endfor %}</select>
  <label>Voedselfilter (welke artikelen van deze bron op het dashboard komen)</label>
  <select name="voedselfilter">{% for key, label in voedselfilters.items() %}<option value="{{ key }}" {{ 'selected' if (v.voedselfilter or 'streng') == key }}>{{ label }}</option>{% endfor %}</select>
  <datalist id="cats">{% for c in categories %}<option value="{{ c }}">{% endfor %}</datalist>
  <label>Controle</label>
  <select name="frequency_minutes">
    {% for minutes, label in freq.items() %}<option value="{{ minutes }}" {{ 'selected' if (v.frequency_minutes or 60)|int == minutes }}>{{ label }}</option>{% endfor %}
  </select>
  <label>Actief venster (optioneel, bijv. 07:00 en 19:00; Nederlandse tijd)</label>
  <input type="text" name="window_start" value="{{ v.window_start or '' }}" placeholder="07:00" style="width:90px">
  <input type="text" name="window_end" value="{{ v.window_end or '' }}" placeholder="19:00" style="width:90px">
  <label><input type="checkbox" name="ignore_robots" {{ 'checked' if v.ignore_robots }}> robots.txt negeren (redactiebesluit)</label>
  {% if source_id %}<label><input type="checkbox" name="active" {{ 'checked' if v.active }}> Actief</label>{% endif %}
  <p><button class="btn" type="submit">Opslaan</button> <a href="{{ url_for('sources') }}">annuleren</a></p>
</form>
"""
        return _render(title, body, v=values, errors=errors, categories=categories, groepen=src.GROUPS, voedselfilters=src.FOOD_FILTERS,
                       freq=src.FREQUENCIES)

    @app.route("/bronnen/nieuw", methods=["GET", "POST"])
    def source_new():
        if request.method == "POST":
            data, errors = src.parse_source_form(request.form)
            if not errors:
                data["titel"] = g.titel
                _, nieuw = src.create_source(db(), data)
                if nieuw:
                    flash("Bron opgeslagen. De eerste controle volgt binnen een minuut.")
                else:
                    flash("Deze feed stond al bij de bronnen. Hij is aan deze titel gekoppeld, de instellingen zijn niet veranderd.")
                return redirect(url_for("sources"))
            return _form_page("Bron toevoegen", request.form, errors)
        return _form_page("Bron toevoegen", {"category": "Overig", "groep": "nl", "frequency_minutes": 60, "active": "on"}, [])

    @app.route("/bronnen/<int:source_id>/bewerken", methods=["GET", "POST"])
    def source_edit(source_id):
        row = db().execute(
            """SELECT s.*, bt.category, bt.groep, bt.voedselfilter FROM sources s
               JOIN bron_titels bt ON bt.source_id = s.id AND bt.titel = ? WHERE s.id = ?""",
            (g.titel, source_id),
        ).fetchone()
        if row is None:
            abort(404)
        if request.method == "POST":
            data, errors = src.parse_source_form(request.form)
            if not errors:
                src.update_source(db(), source_id, data, g.titel)
                flash("Bron bijgewerkt.")
                return redirect(url_for("sources"))
            return _form_page("Bron bewerken", request.form, errors, source_id)
        return _form_page("Bron bewerken", dict(row), [], source_id)

    @app.route("/bronnen/<int:source_id>/verwijderen", methods=["GET", "POST"])
    def source_delete(source_id):
        conn = db()
        row = conn.execute(
            """SELECT s.* FROM sources s JOIN bron_titels bt ON bt.source_id = s.id AND bt.titel = ?
               WHERE s.id = ?""", (g.titel, source_id),
        ).fetchone()
        if row is None:
            abort(404)
        if request.method == "POST":
            src.delete_source(conn, source_id, g.titel)
            flash("Bron verwijderd uit deze titel.")
            return redirect(url_for("sources"))
        body = """
<h2>Bron verwijderen</h2>
<p>Weet je zeker dat je <strong>{{ name }}</strong> wilt verwijderen? Dit verwijdert ook
<strong>{{ count }}</strong> artikelen. Dat kan niet ongedaan worden gemaakt.</p>
<form method="post"><button class="btn danger" type="submit">Ja, verwijderen</button>
<a href="{{ url_for('sources') }}">annuleren</a></form>
"""
        return _render("Verwijderen", body, name=row["name"], count=src.count_items(conn, source_id))

    @app.route("/bronnen/kopieer", methods=["POST"])
    def source_copy():
        van = request.form.get("van", "")
        groepen = [x for x in request.form.getlist("groep") if x in src.GROUPS]
        if van not in TITELS or van == g.titel or not groepen:
            flash("Kies een andere titel en minstens één groep om te kopiëren.")
            return redirect(url_for("sources"))
        conn = db()
        bronnen = conn.execute(
            f"""SELECT s.id, bt.category, bt.groep, bt.voedselfilter FROM sources s
                JOIN bron_titels bt ON bt.source_id = s.id AND bt.titel = ?
                WHERE bt.groep IN ({",".join("?" * len(groepen))})
                  AND s.id NOT IN (SELECT source_id FROM bron_titels WHERE titel = ?)""",
            [van, *groepen, g.titel],
        ).fetchall()
        for row in bronnen:
            src.koppel_bron(conn, row["id"], g.titel, dict(row))
        flash(f"{len(bronnen)} bronnen gekopieerd van {TITELS[van].LOGO_TEKST}.")
        return redirect(url_for("sources"))

    @app.route("/bronnen/<int:source_id>/inschakelen", methods=["POST"])
    def source_reactivate(source_id):
        if db().execute("SELECT 1 FROM bron_titels WHERE source_id = ? AND titel = ?", (source_id, g.titel)).fetchone() is None:
            abort(404)
        src.reactivate_source(db(), source_id)
        flash("Bron staat weer aan. De eerstvolgende controle volgt binnen een minuut.")
        return redirect(url_for("sources"))

    return app
