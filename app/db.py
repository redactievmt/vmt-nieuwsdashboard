"""Databaseschema en hulpfuncties.

SQLite met FTS5 voor volledige-tekstzoeken. Alle tijden worden opgeslagen als
UTC in het formaat YYYY-MM-DDTHH:MM:SSZ, zodat tekstvergelijking gewoon
chronologisch werkt.
"""

import os
import sqlite3
from datetime import datetime, timedelta, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS sources (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    page_url TEXT NOT NULL,
    feed_url TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'Overig',
    titel TEXT NOT NULL DEFAULT 'vmt',
    groep TEXT NOT NULL DEFAULT 'nl',
    voedselfilter TEXT NOT NULL DEFAULT 'streng',
    frequency_minutes INTEGER NOT NULL DEFAULT 60,
    window_start TEXT,
    window_end TEXT,
    method TEXT NOT NULL DEFAULT 'feed',
    ignore_robots INTEGER NOT NULL DEFAULT 0,
    etag TEXT,
    last_modified TEXT,
    active INTEGER NOT NULL DEFAULT 1,
    failure_count INTEGER NOT NULL DEFAULT 0,
    last_error TEXT,
    disabled_at TEXT,
    disabled_reason TEXT,
    last_checked_at TEXT,
    last_seen_item_at TEXT,
    next_check_at TEXT,
    created_at TEXT NOT NULL
);

-- Welke titel een bron gebruikt, en met welke categorie, groep en voedselfilter.
-- Een bron (feed) staat maar één keer in sources en wordt dus maar één keer opgehaald.
CREATE TABLE IF NOT EXISTS bron_titels (
    source_id INTEGER NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
    titel TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'Overig',
    groep TEXT NOT NULL DEFAULT 'nl',
    voedselfilter TEXT NOT NULL DEFAULT 'streng',
    PRIMARY KEY (source_id, titel)
);

CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY,
    source_id INTEGER NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
    url TEXT NOT NULL,
    title TEXT NOT NULL,
    lead TEXT,
    published_at TEXT,
    found_at TEXT NOT NULL,
    sort_at TEXT NOT NULL,
    dedupe_key TEXT NOT NULL,
    UNIQUE (source_id, dedupe_key)
);
CREATE INDEX IF NOT EXISTS items_sort ON items (sort_at, id);

CREATE VIRTUAL TABLE IF NOT EXISTS items_fts USING fts5(
    title, lead, content='items', content_rowid='id',
    tokenize='unicode61 remove_diacritics 2'
);
CREATE TRIGGER IF NOT EXISTS items_ai AFTER INSERT ON items BEGIN
    INSERT INTO items_fts (rowid, title, lead)
    VALUES (new.id, new.title, COALESCE(new.lead, ''));
END;
CREATE TRIGGER IF NOT EXISTS items_ad AFTER DELETE ON items BEGIN
    INSERT INTO items_fts (items_fts, rowid, title, lead)
    VALUES ('delete', old.id, old.title, COALESCE(old.lead, ''));
END;

-- Sleutels van artikelen die we ooit hebben opgeslagen, ook nadat ze zijn opgeruimd,
-- zodat een oud artikel uit een feed niet opnieuw als nieuw wordt toegevoegd.
CREATE TABLE IF NOT EXISTS seen_items (
    source_id INTEGER NOT NULL,
    dedupe_key TEXT NOT NULL,
    PRIMARY KEY (source_id, dedupe_key)
);

CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY,
    source_id INTEGER NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
    kind TEXT NOT NULL DEFAULT 'check',
    state TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    run_after TEXT NOT NULL,
    locked_at TEXT,
    last_error TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS jobs_state ON jobs (state, run_after);
"""


def db_path():
    return os.environ.get("NIEUWS_DB", "data/nieuws.db")


def connect(path=None):
    path = path or db_path()
    directory = os.path.dirname(path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    conn = sqlite3.connect(path, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def init_db(path=None):
    conn = connect(path)
    conn.executescript(SCHEMA)
    # Oudere databases hebben de kolom groep nog niet.
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(sources)")}
    if "groep" not in columns:
        conn.execute("ALTER TABLE sources ADD COLUMN groep TEXT NOT NULL DEFAULT 'nl'")
    if "voedselfilter" not in columns:
        conn.execute("ALTER TABLE sources ADD COLUMN voedselfilter TEXT NOT NULL DEFAULT 'streng'")
    if "titel" not in columns:
        conn.execute("ALTER TABLE sources ADD COLUMN titel TEXT NOT NULL DEFAULT 'vmt'")
    # Eenmalig: bestaande bronnen krijgen hun titelkoppeling (daarna beheert de app die zelf).
    if conn.execute("PRAGMA user_version").fetchone()[0] < 1:
        conn.execute(
            "INSERT OR IGNORE INTO bron_titels (source_id, titel, category, groep, voedselfilter) "
            "SELECT id, titel, category, groep, voedselfilter FROM sources"
        )
        conn.execute("PRAGMA user_version = 1")
    conn.commit()
    conn.close()


def utcnow():
    return datetime.now(timezone.utc).replace(microsecond=0)


def iso(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def prune_old_items(conn, now=None, days=30):
    """Verwijdert artikelen ouder dan `days` dagen; hun sleutels blijven in seen_items."""
    cutoff = iso((now or utcnow()) - timedelta(days=days))
    conn.execute(
        "INSERT OR IGNORE INTO seen_items (source_id, dedupe_key) "
        "SELECT source_id, dedupe_key FROM items WHERE sort_at < ?",
        (cutoff,),
    )
    cur = conn.execute("DELETE FROM items WHERE sort_at < ?", (cutoff,))
    conn.commit()
    return cur.rowcount


def parse_iso(value):
    if not value:
        return None
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
