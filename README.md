# Rapid Show Navigator

A terminal UI for exploring a TV show database. Built with [prompt_toolkit](https://python-prompt-toolkit.readthedocs.io/).

## Features

### Navigation
- **Show Picker** — fuzzy search across all shows
- **Show Detail** — cast table with episode counts per actor
- **Episode Picker** — fuzzy search all episodes (`S01E03 Title Date`)
- **Episode Detail** — air date and word-wrapped summary
- **Episode Cast** — regular and guest cast, fuzzy filterable, selectable
- **Actor Picker** — fuzzy search all actors/characters, or scoped to a show
- **Actor Detail** — cross-show appearance list with character names and episode counts
- **Actor Episodes** — all episodes an actor appears in for a given show

### Collab
- **Show × Show** — from any Show Detail, pick a second show to see which actors appeared in both, with their character names and episode counts in each
- **Actor × Actor** — from any Actor Detail, pick a second actor to see which shows they both appeared in

### Filter mode
- Press `/` or `i` to enter filter mode on any list page
- Fuzzy match (characters in order, not necessarily contiguous)
- `Backspace` to delete, `Ctrl+U` to clear, `Escape` to exit (keeps text), second `Escape` to clear
- Arrow keys and `j`/`k` always navigate the list even while typing

### Other
- `Ctrl+P` on Actor Detail or Episode Cast — opens the actor's TMDB page in a browser
- `H` / `L` — go back / forward through page history
- `Ctrl+D` / `Ctrl+U` — half-page scroll with fixed visual row (cursor stays in place on screen)
- Scroll offset (like Vim's `scrolloff`) — configurable, default 6
- Breadcrumb header shows current navigation path
- Recent history on Home screen (deduplicated, most recent first)

## Setup

```bash
pip install prompt_toolkit requests
```

Create `prefs.json` (gitignored) in the project directory:

```json
{
  "db": {
    "path": "/path/to/tvshows.db"
  }
}
```

### Building the database

Data is fetched from [The Movie Database (TMDb)](https://www.themoviedb.org/). You need a free TMDb API key — register at themoviedb.org and find it under Settings → API.

Provide the key via environment variable (never commit it):

```bash
export TMDB_API_KEY=your_key_here
```

Or point to a file containing the key:

```bash
export TMDB_API_KEY_FILE=/path/to/key.txt
```

Then ingest shows by name:

```bash
python3 ingest.py "Breaking Bad"
python3 ingest.py "Breaking Bad" "Seinfeld" "Dexter"
python3 ingest.py --refresh "Breaking Bad"   # re-fetch and overwrite
python3 ingest.py --all --refresh            # re-fetch everything in db
```

Ingesting a show with many seasons takes a few minutes due to TMDb rate limits (~40 req/10s). The database path is read from `prefs.json` automatically.

> **Note:** A friendlier ingest UI (interactive search, progress display) is planned but not yet implemented. For now the CLI script above is the way to populate the database.

### Running the navigator

```bash
python rapid_show_navigator.py
```

## Key Bindings (defaults)

| Key | Action |
|-----|--------|
| `Ctrl+O` | Open show picker |
| `Ctrl+A` | Open actor picker (context-aware) |
| `Ctrl+E` | Open episode picker for current show |
| `Ctrl+X` | Open collab picker |
| `Ctrl+P` | Open actor on TMDB |
| `Ctrl+T` | Go home |
| `H` / `Ctrl+B` / `Ctrl+]` | Go back |
| `L` / `Ctrl+F` | Go forward |
| `Ctrl+Q` | Quit |
| `j` / `k` | Scroll down / up |
| `g` `g` / `Home` | Jump to top |
| `G` / `End` | Jump to bottom |
| `Ctrl+D` / `Ctrl+U` | Half page down / up |
| `Enter` | Select |
| `/` or `i` | Enter filter mode |
| `Escape` | Exit filter / go back |

All key bindings are remappable in `prefs.json` under `keyboard_shortcuts`.

## Database

Expects a SQLite database (`tvshows.db`) with the following tables: `shows`, `episodes`, `cast`, `episode_cast`. The `cast` table uses `person_id` to link actors across shows.
