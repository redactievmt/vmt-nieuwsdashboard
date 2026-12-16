"""Planner (scheduler) en worker.

Elke minuut: de planner zet bronnen die aan de beurt zijn in de wachtrij.
De worker verwerkt die taken één voor één. Een bron telt pas als fout
wanneer een taak definitief is opgegeven; een tussentijdse retry telt niet.
"""

import fcntl
import logging
import os
import time
from datetime import timedelta
from zoneinfo import ZoneInfo

from .db import connect, init_db, iso, prune_old_items, utcnow
from .fetcher import FetchError, fetch_favicon, fetch_feed

log = logging.getLogger("nieuws.worker")

TZ = ZoneInfo(os.environ.get("NIEUWS_TZ", "Europe/Amsterdam"))
MAX_JOB_ATTEMPTS = 3
MAX_FAILURES = 5
STUCK_AFTER = timedelta(minutes=15)
KEEP_JOBS_FOR = timedelta(days=7)


def in_window(source, now):
    start, end = source["window_start"], source["window_end"]
    if not start or not end:
        return True
    local = now.astimezone(TZ).strftime("%H:%M")
    if start <= end:
        return start <= local < end
    return local >= start or local < end


def enqueue_due(conn, now):
    """Zet bronnen die aan de beurt zijn in de wachtrij. Geeft het aantal taken terug."""
    rows = conn.execute(
        """SELECT * FROM sources
           WHERE active = 1 AND (next_check_at IS NULL OR next_check_at <= ?)""",
        (iso(now),),
    ).fetchall()
    queued = 0
    for source in rows:
        if not in_window(source, now):
            continue
        conn.execute(
            """INSERT INTO jobs (source_id, kind, state, run_after, created_at)
               VALUES (?, 'check', 'queued', ?, ?)""",
            (source["id"], iso(now), iso(now)),
        )
        conn.execute(
            "UPDATE sources SET next_check_at = ? WHERE id = ?",
            (iso(now + timedelta(minutes=source["frequency_minutes"])), source["id"]),
        )
        queued += 1
    conn.commit()
    return queued


def requeue_stuck(conn, now):
    conn.execute(
        "UPDATE jobs SET state = 'queued', locked_at = NULL WHERE state = 'running' AND locked_at < ?",
        (iso(now - STUCK_AFTER),),
    )
    conn.execute(
        "DELETE FROM jobs WHERE state IN ('done', 'failed') AND created_at < ?",
        (iso(now - KEEP_JOBS_FOR),),
    )
    conn.commit()


def run_scheduler(path=None, now=None, lock_path=None):
    """Draait de planner, maar alleen als er geen andere planner loopt."""
    now = now or utcnow()
    lock_path = lock_path or os.environ.get("NIEUWS_LOCK", "data/scheduler.lock")
    os.makedirs(os.path.dirname(lock_path) or ".", exist_ok=True)
    with open(lock_path, "w") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return None
        conn = connect(path)
        try:
            requeue_stuck(conn, now)
            return enqueue_due(conn, now)
        finally:
            conn.close()


def _record_final_failure(conn, source, reason, now):
    failures = source["failure_count"] + 1
    if failures >= MAX_FAILURES:
        conn.execute(
            """UPDATE sources SET failure_count = ?, last_error = ?, last_checked_at = ?,
                   active = 0, disabled_at = ?, disabled_reason = ?
               WHERE id = ?""",
            (failures, reason, iso(now), iso(now), reason, source["id"]),
        )
    else:
        conn.execute(
            """UPDATE sources SET failure_count = ?, last_error = ?, last_checked_at = ?
               WHERE id = ?""",
            (failures, reason, iso(now), source["id"]),
        )


def run_one_job(conn, now=None, fetch=fetch_feed, favicon=fetch_favicon):
    """Verwerkt één taak. Geeft None terug als de wachtrij leeg is."""
    now = now or utcnow()
    job = conn.execute(
        """SELECT * FROM jobs WHERE state = 'queued' AND run_after <= ?
           ORDER BY run_after, id LIMIT 1""",
        (iso(now),),
    ).fetchone()
    if job is None:
        return None

    conn.execute(
        "UPDATE jobs SET state = 'running', locked_at = ?, attempts = attempts + 1 WHERE id = ?",
        (iso(now), job["id"]),
    )
    conn.commit()
    attempts = job["attempts"] + 1
    source = conn.execute("SELECT * FROM sources WHERE id = ?", (job["source_id"],)).fetchone()
    if source is None or not source["active"]:
        conn.execute("UPDATE jobs SET state = 'done', locked_at = NULL WHERE id = ?", (job["id"],))
        conn.commit()
        return "overgeslagen"

    try:
        result = fetch(conn, source, now)
    except FetchError as error:
        reason = str(error)
    except Exception:  # onverwachte fout mag de worker niet laten stoppen
        log.exception("Onverwachte fout bij bron %s", source["id"])
        reason = "Onverwachte fout bij het verwerken van de bron. Het team is op de hoogte gebracht in de logs."
    else:
        conn.execute("UPDATE jobs SET state = 'done', locked_at = NULL, last_error = NULL WHERE id = ?", (job["id"],))
        if result["status"] == "ok":
            conn.execute(
                """UPDATE sources SET failure_count = 0, last_error = NULL, last_checked_at = ?
                   WHERE id = ?""",
                (iso(now), source["id"]),
            )
            favicon(source["id"], source["page_url"])
        else:
            conn.execute("UPDATE sources SET last_checked_at = ? WHERE id = ?", (iso(now), source["id"]))
        conn.commit()
        return result

    if attempts < MAX_JOB_ATTEMPTS:
        backoff = timedelta(minutes=2 ** attempts)
        conn.execute(
            """UPDATE jobs SET state = 'queued', run_after = ?, last_error = ?, locked_at = NULL
               WHERE id = ?""",
            (iso(now + backoff), reason, job["id"]),
        )
        conn.commit()
        return "opnieuw"

    conn.execute(
        "UPDATE jobs SET state = 'failed', last_error = ?, locked_at = NULL WHERE id = ?",
        (reason, job["id"]),
    )
    _record_final_failure(conn, source, reason, now)
    conn.commit()
    return "mislukt"


def drain(conn, now=None):
    results = []
    while True:
        outcome = run_one_job(conn, now=now)
        if outcome is None:
            return results
        results.append(outcome)


def main():
    init_db()
    logging.basicConfig(level=logging.INFO)
    last_prune = 0.0
    while True:
        try:
            queued = run_scheduler()
            if queued:
                log.info("%s taken klaargezet", queued)
            conn = connect()
            drain(conn)
            if time.time() - last_prune > 24 * 3600:
                removed = prune_old_items(conn)
                log.info("%s artikelen ouder dan 30 dagen verwijderd", removed)
                last_prune = time.time()
            conn.close()
        except Exception:
            log.exception("Planner of worker mislukt; we proberen het over een minuut opnieuw")
        time.sleep(60)


if __name__ == "__main__":
    main()
