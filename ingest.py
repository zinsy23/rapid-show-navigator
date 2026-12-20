"""
TMDb ingest script — fetch and cache TV show data into SQLite.

Usage:
    python3 ingest.py "Breaking Bad"
    python3 ingest.py "Breaking Bad" "Seinfeld" "Dexter"
    python3 ingest.py --refresh "Breaking Bad"   # re-fetch and overwrite existing
    python3 ingest.py --all --refresh             # re-fetch all shows already in db

API key (required, never stored in the repo):
    Set the TMDB_API_KEY environment variable:
        export TMDB_API_KEY=your_key_here
    Or create a plain-text file containing only the key and set TMDB_API_KEY_FILE:
        export TMDB_API_KEY_FILE=/path/to/key.txt

Database path is read from prefs.json (db.path), same as the navigator.
"""

import os
import sys
import json
import time
import requests
from pathlib import Path
from typing import Optional

# ---------------------------------------------------------------------------
# Resolve API key
# ---------------------------------------------------------------------------

def _load_api_key() -> str:
    key = os.environ.get("TMDB_API_KEY", "").strip()
    if key:
        return key
    key_file = os.environ.get("TMDB_API_KEY_FILE", "").strip()
    if key_file:
        p = Path(key_file)
        if p.exists():
            return p.read_text().strip()
        print(f"Error: TMDB_API_KEY_FILE points to missing file: {key_file}", file=sys.stderr)
        sys.exit(1)
    print(
        "Error: no API key found.\n"
        "Set TMDB_API_KEY=your_key or TMDB_API_KEY_FILE=/path/to/key.txt",
        file=sys.stderr,
    )
    sys.exit(1)


# ---------------------------------------------------------------------------
# Resolve DB path from prefs.json
# ---------------------------------------------------------------------------

PREFS_FILE = Path(__file__).parent / "prefs.json"
DEFAULT_PREFS_DB = ""


def _load_db_path() -> Path:
    if not PREFS_FILE.exists():
        print(f"Error: prefs.json not found at {PREFS_FILE}", file=sys.stderr)
        print("Create it with: { \"db\": { \"path\": \"/path/to/tvshows.db\" } }", file=sys.stderr)
        sys.exit(1)
    with open(PREFS_FILE) as f:
        prefs = json.load(f)
    db_path = prefs.get("db", {}).get("path", "").strip()
    if not db_path:
        print("Error: db.path is not set in prefs.json", file=sys.stderr)
        sys.exit(1)
    return Path(db_path)


# ---------------------------------------------------------------------------
# TMDb client
# ---------------------------------------------------------------------------

BASE_URL = "https://api.themoviedb.org/3"
HEADERS = {"accept": "application/json"}
RATE_LIMIT_DELAY = 0.26  # ~40 req/10s max


def _get(api_key: str, path: str, params: dict = None) -> dict:
    p = {"api_key": api_key}
    if params:
        p.update(params)
    r = requests.get(f"{BASE_URL}{path}", headers=HEADERS, params=p)
    if r.status_code == 429:
        print("  Rate limited — waiting 10s...")
        time.sleep(10)
        r = requests.get(f"{BASE_URL}{path}", headers=HEADERS, params=p)
    r.raise_for_status()
    time.sleep(RATE_LIMIT_DELAY)
    return r.json()


def search_show(api_key: str, name: str) -> Optional[tuple[int, str, int]]:
    """Returns (series_id, canonical_name, number_of_seasons) or None."""
    data = _get(api_key, "/search/tv", {"query": name})
    results = data.get("results", [])
    if not results:
        return None
    best = results[0]
    series_id = best["id"]
    details = _get(api_key, f"/tv/{series_id}")
    return series_id, details.get("name", best["name"]), details.get("number_of_seasons", 0)


def ingest_show(api_key: str, conn, show_name: str, refresh: bool = False):
    print(f"\n--- Ingesting: {show_name} ---")

    result = search_show(api_key, show_name)
    if not result:
        print(f"  ERROR: Show '{show_name}' not found on TMDb.")
        return
    series_id, canonical_name, num_seasons = result
    print(f"  Found: '{canonical_name}' (id={series_id}, {num_seasons} seasons)")

    if refresh:
        conn.execute("DELETE FROM episode_cast WHERE series_id=?", (series_id,))
        conn.execute("DELETE FROM cast WHERE series_id=?", (series_id,))
        conn.execute("DELETE FROM episodes WHERE series_id=?", (series_id,))
        conn.execute("DELETE FROM shows WHERE series_id=?", (series_id,))
        conn.commit()
        print("  Cleared existing data for refresh.")

    conn.execute(
        "INSERT OR REPLACE INTO shows (series_id, name, number_of_seasons) VALUES (?,?,?)",
        (series_id, canonical_name, num_seasons)
    )
    conn.commit()

    print(f"  Fetching episodes across {num_seasons} seasons...")
    for season_num in range(1, num_seasons + 1):
        season_data = _get(api_key, f"/tv/{series_id}/season/{season_num}")
        episodes = season_data.get("episodes", [])
        print(f"    Season {season_num}: {len(episodes)} episodes")
        for ep in episodes:
            ep_num = ep.get("episode_number")
            season_num_ep = ep.get("season_number")
            conn.execute(
                "INSERT OR REPLACE INTO episodes (series_id, season, episode, title, air_date, overview) "
                "VALUES (?,?,?,?,?,?)",
                (
                    series_id, season_num_ep, ep_num,
                    ep.get("name"), ep.get("air_date"), ep.get("overview"),
                )
            )
            ep_credits = _get(api_key, f"/tv/{series_id}/season/{season_num_ep}/episode/{ep_num}/credits")
            all_ep_cast = (
                [(p, "regular") for p in ep_credits.get("cast", [])] +
                [(p, "guest") for p in ep_credits.get("guest_stars", [])]
            )
            for person, cast_type in all_ep_cast:
                conn.execute(
                    "INSERT OR REPLACE INTO episode_cast "
                    "(series_id, season, episode, person_id, actor_name, character_name, cast_type) "
                    "VALUES (?,?,?,?,?,?,?)",
                    (
                        series_id, season_num_ep, ep_num,
                        person["id"], person["name"],
                        person.get("character"), cast_type,
                    )
                )
        conn.commit()

    print("  Fetching aggregate credits (series-level cast)...")
    agg = _get(api_key, f"/tv/{series_id}/aggregate_credits")
    for person in agg.get("cast", []):
        roles = person.get("roles", [])
        char = roles[0]["character"] if roles else None
        ep_count = sum(r.get("episode_count", 0) for r in roles)
        conn.execute(
            "INSERT OR REPLACE INTO cast (series_id, person_id, actor_name, character_name, episode_count) "
            "VALUES (?,?,?,?,?)",
            (series_id, person["id"], person["name"], char, ep_count)
        )
    conn.commit()
    print(f"  Done. {len(agg.get('cast', []))} cast members indexed.")


def main():
    args = sys.argv[1:]
    if not args:
        print("Usage: python3 ingest.py [--refresh] [--all] <show_name> [show_name ...]")
        sys.exit(1)

    refresh = "--refresh" in args
    all_shows = "--all" in args
    show_names = [a for a in args if not a.startswith("--")]

    api_key = _load_api_key()
    db_path = _load_db_path()

    import db as dbmod
    dbmod.DB_PATH = db_path
    conn = dbmod.get_conn()
    dbmod.init_schema(conn)

    if all_shows:
        rows = conn.execute("SELECT name FROM shows ORDER BY name").fetchall()
        existing = [r["name"] for r in rows]
        if not existing:
            print("No shows in database yet — nothing to refresh.")
            conn.close()
            sys.exit(0)
        show_names = existing + [n for n in show_names if n not in existing]
        print(f"--all: refreshing {len(show_names)} show(s): {', '.join(show_names)}")

    if not show_names:
        print("No show names provided. Pass show names or use --all to refresh existing shows.")
        conn.close()
        sys.exit(1)

    for name in show_names:
        ingest_show(api_key, conn, name, refresh=refresh)

    conn.close()
    print(f"\nDone. Database at: {db_path}")


if __name__ == "__main__":
    main()
