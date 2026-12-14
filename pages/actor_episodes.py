"""Actor episodes in show page."""

import sqlite3
import db
from rapid_show_navigator import FuzzyListPage


class ActorEpisodesPage(FuzzyListPage):

    def __init__(self, conn: sqlite3.Connection, person_id: int,
                 actor_name: str, series_id: int, show_name: str):
        super().__init__()
        self.title = f"{actor_name} — {show_name}"
        self.actor_name = actor_name
        self.show_name = show_name

        rows = db.get_actor_episodes(conn, series_id, actor_name)
        items = []
        for r in rows:
            code = f"S{r['season']:02d}E{r['episode']:02d}"
            title = r["title"] or ""
            label = f"{code}  {title}"
            items.append({"label": label, "search": f"{code} {title}"})
        self.set_items(items)

    def get_status_items(self):
        return [("Esc/Ctrl+]", "Back"), ("Ctrl+Q", "Quit")]
