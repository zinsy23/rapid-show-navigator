"""Actor detail page — cross-show appearance list, fuzzy filterable."""

import sqlite3
import db
from rapid_show_navigator import FuzzyListPage, Page, label_for


class ActorDetailPage(FuzzyListPage):

    def __init__(self, conn: sqlite3.Connection, person_id: int, actor_name: str, origin_series_id: int = None):
        super().__init__()
        self.conn = conn
        self.person_id = person_id
        self.actor_name = actor_name
        self.title = actor_name

        rows = db.get_cast_by_person_id(conn, person_id)

        if len(rows) == 1:
            # Single show — will auto-redirect in handle_select via on_select
            pass

        items = []
        for r in rows:
            show = r["name"] or ""
            char = r["character_name"] or ""
            eps = r["episode_count"] or 0
            label = f"{show:<35}  {char:<25}  {eps} ep{'s' if eps != 1 else ''}"
            series_row = conn.execute(
                "SELECT series_id FROM shows WHERE name=?", (show,)
            ).fetchone()
            if not series_row:
                continue
            series_id = series_row["series_id"]

            def make_select(sid, sname, aname):
                def on_select(nav):
                    from pages.actor_episodes import ActorEpisodesPage
                    nav.push_page(
                        ActorEpisodesPage(nav.conn, person_id, aname, sid, sname),
                        label=f"{aname} — {sname}",
                    )
                return on_select

            items.append({
                "label": label,
                "search": f"{show} {char}",
                "series_id": series_id,
                "on_select": make_select(series_id, show, actor_name),
            })

        self._rows = rows
        self.set_items(items)

        if origin_series_id is not None:
            for i, item in enumerate(self.filtered):
                if item.get("series_id") == origin_series_id:
                    self.cursor = i
                    break

    def auto_redirect(self, nav):
        """If only one show, jump straight to episodes."""
        if len(self.items) == 1:
            self.items[0]["on_select"](nav)
            return True
        return False

    def get_status_items(self, prefs):
        return [
            (label_for(prefs, "select"), "Episodes in show"),
            (label_for(prefs, "go_back"), "Back"),
            (label_for(prefs, "quit"), "Quit"),
        ]
