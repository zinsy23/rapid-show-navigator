"""
SQLite access layer for rapid-show-navigator.

Schema:
  shows        — indexed series (series_id, name, number_of_seasons)
  episodes     — all episodes per show (title, number, air_date, overview)
  cast         — aggregate series-level cast (actor ↔ character, episode count)
  episode_cast — per-episode guest stars and recurring cast
"""

import sqlite3
from pathlib import Path
from typing import Optional

# Set at startup from prefs; no default so a missing config is caught early.
DB_PATH: Path = Path()


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_schema(conn: sqlite3.Connection):
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS shows (
            series_id       INTEGER PRIMARY KEY,
            name            TEXT NOT NULL,
            number_of_seasons INTEGER
        );

        CREATE TABLE IF NOT EXISTS episodes (
            series_id   INTEGER NOT NULL REFERENCES shows(series_id),
            season      INTEGER NOT NULL,
            episode     INTEGER NOT NULL,
            title       TEXT,
            air_date    TEXT,
            overview    TEXT,
            PRIMARY KEY (series_id, season, episode)
        );

        CREATE TABLE IF NOT EXISTS cast (
            series_id       INTEGER NOT NULL REFERENCES shows(series_id),
            person_id       INTEGER NOT NULL,
            actor_name      TEXT NOT NULL,
            character_name  TEXT,
            episode_count   INTEGER DEFAULT 0,
            PRIMARY KEY (series_id, person_id)
        );

        CREATE TABLE IF NOT EXISTS episode_cast (
            series_id       INTEGER NOT NULL REFERENCES shows(series_id),
            season          INTEGER NOT NULL,
            episode         INTEGER NOT NULL,
            person_id       INTEGER NOT NULL,
            actor_name      TEXT NOT NULL,
            character_name  TEXT,
            cast_type       TEXT CHECK(cast_type IN ('guest', 'regular')),
            PRIMARY KEY (series_id, season, episode, person_id)
        );

        CREATE INDEX IF NOT EXISTS idx_episodes_title   ON episodes(series_id, title);
        CREATE INDEX IF NOT EXISTS idx_cast_actor       ON cast(actor_name);
        CREATE INDEX IF NOT EXISTS idx_cast_character   ON cast(series_id, character_name);
        CREATE INDEX IF NOT EXISTS idx_ecast_person     ON episode_cast(series_id, person_id);
    """)
    conn.commit()


# ---------------------------------------------------------------------------
# Read helpers (used by the skill)
# ---------------------------------------------------------------------------

def get_show_id(conn: sqlite3.Connection, name: str) -> Optional[int]:
    # Try exact match first, then fall back to punctuation-stripped comparison.
    row = conn.execute(
        "SELECT series_id FROM shows WHERE LOWER(name) = LOWER(?)", (name,)
    ).fetchone()
    if row:
        return row["series_id"]
    # Strip punctuation from both sides for shows like "Mr. Robot" → "Mr Robot"
    _punct = str.maketrans('', '', '.:\'"!?,')
    name_stripped = name.translate(_punct).lower()
    rows = conn.execute("SELECT series_id, name FROM shows").fetchall()
    for r in rows:
        if r["name"].translate(_punct).lower() == name_stripped:
            return r["series_id"]
    return None


def get_all_show_names(conn: sqlite3.Connection) -> list[str]:
    rows = conn.execute("SELECT name FROM shows ORDER BY name").fetchall()
    return [r["name"] for r in rows]


def get_episode_by_number(conn: sqlite3.Connection, series_id: int,
                          season: int, episode: int) -> Optional[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM episodes WHERE series_id=? AND season=? AND episode=?",
        (series_id, season, episode)
    ).fetchone()


def search_episodes_by_title(conn: sqlite3.Connection, series_id: int,
                              title_query: str) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM episodes WHERE series_id=? AND LOWER(title) LIKE ?",
        (series_id, f"%{title_query.lower()}%")
    ).fetchall()


def get_all_episode_titles(conn: sqlite3.Connection, series_id: int) -> list[str]:
    rows = conn.execute(
        "SELECT title FROM episodes WHERE series_id=? AND title IS NOT NULL ORDER BY season, episode",
        (series_id,)
    ).fetchall()
    return [r["title"] for r in rows]


def get_episode_cast(conn: sqlite3.Connection, series_id: int,
                     season: int, episode: int) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM episode_cast WHERE series_id=? AND season=? AND episode=? ORDER BY cast_type, actor_name",
        (series_id, season, episode)
    ).fetchall()


def get_actor_episodes(conn: sqlite3.Connection, series_id: int,
                       actor_name: str) -> list[sqlite3.Row]:
    """All episodes a given actor appears in for a show, ordered by season/episode."""
    return conn.execute(
        """
        SELECT season, episode, title
        FROM episode_cast ec
        JOIN episodes ep USING (series_id, season, episode)
        WHERE ec.series_id=? AND LOWER(ec.actor_name)=LOWER(?)
        ORDER BY season, episode
        """,
        (series_id, actor_name)
    ).fetchall()


def get_all_actor_names(conn: sqlite3.Connection, series_id: int) -> list[str]:
    rows = conn.execute(
        "SELECT DISTINCT actor_name FROM cast WHERE series_id=? ORDER BY actor_name",
        (series_id,)
    ).fetchall()
    return [r["actor_name"] for r in rows]


def get_all_character_names(conn: sqlite3.Connection, series_id: int) -> list[str]:
    rows = conn.execute(
        "SELECT DISTINCT character_name FROM cast WHERE series_id=? AND character_name IS NOT NULL ORDER BY character_name",
        (series_id,)
    ).fetchall()
    return [r["character_name"] for r in rows]


def get_character_names_with_counts(conn: sqlite3.Connection, series_id: int) -> list[tuple[str, int]]:
    """Return (character_name, episode_count) pairs for ranking fuzzy matches."""
    rows = conn.execute(
        "SELECT character_name, episode_count FROM cast "
        "WHERE series_id=? AND character_name IS NOT NULL "
        "ORDER BY character_name",
        (series_id,)
    ).fetchall()
    return [(r["character_name"], r["episode_count"] or 0) for r in rows]


def character_to_actor(conn: sqlite3.Connection, series_id: int,
                       character_name: str) -> Optional[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM cast WHERE series_id=? AND LOWER(character_name) LIKE ?",
        (series_id, f"%{character_name.lower()}%")
    ).fetchone()


def actor_in_show(conn: sqlite3.Connection, series_id: int,
                  actor_name: str) -> Optional[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM cast WHERE series_id=? AND LOWER(actor_name) LIKE ?",
        (series_id, f"%{actor_name.lower()}%")
    ).fetchone()


def get_cast_by_person_id(conn: sqlite3.Connection,
                          person_id: int) -> list[sqlite3.Row]:
    """All shows in DB where this person appears."""
    return conn.execute(
        "SELECT s.name, c.character_name, c.episode_count "
        "FROM cast c JOIN shows s ON c.series_id=s.series_id "
        "WHERE c.person_id=?",
        (person_id,)
    ).fetchall()


def cross_actor_shared_shows(conn: sqlite3.Connection,
                              person_id_a: int, person_id_b: int) -> list[sqlite3.Row]:
    """Shows where both actors appear, with each actor's character and episode count."""
    return conn.execute(
        """
        SELECT s.name AS show_name, s.series_id,
               a.character_name AS char_a, a.episode_count AS eps_a,
               b.character_name AS char_b, b.episode_count AS eps_b
        FROM cast a
        JOIN cast b ON a.series_id = b.series_id
        JOIN shows s ON a.series_id = s.series_id
        WHERE a.person_id=? AND b.person_id=?
        ORDER BY (a.episode_count + b.episode_count) DESC
        """,
        (person_id_a, person_id_b)
    ).fetchall()


def cross_show_shared_actors(conn: sqlite3.Connection,
                              series_id_a: int, series_id_b: int) -> list[sqlite3.Row]:
    """Actors who appear in both indexed shows."""
    return conn.execute(
        """
        SELECT a.person_id, a.actor_name, a.character_name AS char_a, a.episode_count AS eps_a,
               b.character_name AS char_b, b.episode_count AS eps_b
        FROM cast a
        JOIN cast b ON a.person_id = b.person_id
        WHERE a.series_id=? AND b.series_id=?
        ORDER BY (a.episode_count + b.episode_count) DESC
        """,
        (series_id_a, series_id_b)
    ).fetchall()
