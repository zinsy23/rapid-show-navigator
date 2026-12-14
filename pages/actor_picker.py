"""Actor/character picker page — stub for Commit 3."""

import sqlite3
import db
from rapid_show_navigator import FuzzyListPage


class ActorPickerPage(FuzzyListPage):
    title = "Actors / Characters"

    def __init__(self, conn: sqlite3.Connection, show_context=None):
        super().__init__()
        self.show_context = show_context
        if show_context:
            self.title = f"Actors — {show_context['name']}"
            actors = db.get_all_actor_names(conn, show_context["series_id"])
            chars = {r["actor_name"]: r["character_name"]
                     for r in conn.execute(
                         "SELECT actor_name, character_name FROM cast WHERE series_id=?",
                         (show_context["series_id"],)
                     ).fetchall()}
            items = []
            for actor in actors:
                char = chars.get(actor, "")
                label = f"{actor}  (as {char})" if char else actor
                items.append({"label": label, "search": f"{actor} {char}",
                               "actor": actor, "character": char})
        else:
            rows = conn.execute(
                "SELECT DISTINCT actor_name FROM cast ORDER BY actor_name"
            ).fetchall()
            items = [{"label": r["actor_name"], "search": r["actor_name"],
                       "actor": r["actor_name"]} for r in rows]
        self.set_items(items)

    def get_status_items(self):
        return [("Enter", "Open actor"), ("Esc/Ctrl+]", "Back"), ("Ctrl+Q", "Quit")]
