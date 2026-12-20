"""Shared shows between two actors."""

import sqlite3
import db
from rapid_show_navigator import FuzzyListPage, label_for


class CollabActorsPage(FuzzyListPage):

    def __init__(self, conn: sqlite3.Connection,
                 person_id_a: int, name_a: str,
                 person_id_b: int, name_b: str):
        super().__init__()
        self.title = f"{name_a} × {name_b}"

        rows = db.cross_actor_shared_shows(conn, person_id_a, person_id_b)

        items = []
        for r in rows:
            show = r["show_name"] or ""
            char_a = r["char_a"] or ""
            char_b = r["char_b"] or ""
            eps_a = r["eps_a"] or 0
            eps_b = r["eps_b"] or 0
            series_id = r["series_id"]
            label = (
                f"{show:<28}  "
                f"{char_a:<22} {eps_a:>2}ep  "
                f"{char_b:<22} {eps_b:>2}ep"
            )

            def make_select(sid, sname):
                def on_select(nav):
                    from pages.show_detail import ShowDetailPage
                    nav.push_page(
                        ShowDetailPage(nav.conn, sid, sname),
                        label=sname,
                    )
                return on_select

            items.append({
                "label": label,
                "search": f"{show} {char_a} {char_b}",
                "on_select": make_select(series_id, show),
            })

        self.set_items(items)

    def get_status_items(self, prefs):
        return [
            (label_for(prefs, "select"), "Open show"),
            (label_for(prefs, "quit"), "Quit"),
        ]
