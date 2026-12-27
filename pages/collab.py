"""Shared actors between two shows."""

import sqlite3
import db
from rapid_show_navigator import FuzzyListPage, label_for


class CollabPage(FuzzyListPage):

    def __init__(self, conn: sqlite3.Connection,
                 series_id_a: int, name_a: str,
                 series_id_b: int, name_b: str):
        super().__init__()
        self.title = f"{name_a} × {name_b}"

        rows = db.cross_show_shared_actors(conn, series_id_a, series_id_b)

        items = []
        for r in rows:
            actor = r["actor_name"] or ""
            char_a = r["char_a"] or ""
            char_b = r["char_b"] or ""
            eps_a = r["eps_a"] or 0
            eps_b = r["eps_b"] or 0
            person_id = r["person_id"]
            label = (
                f"{actor:<28}  "
                f"{char_a:<22} {eps_a:>2}ep  "
                f"{char_b:<22} {eps_b:>2}ep"
            )

            def make_select(pid, aname, sid_a):
                def on_select(nav):
                    from pages.actor_detail import ActorDetailPage
                    page = ActorDetailPage(nav.conn, pid, aname, origin_series_id=sid_a)
                    if not page.auto_redirect(nav):
                        nav.push_page(page, label=aname)
                return on_select

            items.append({
                "label": label,
                "search": f"{actor} {char_a} {char_b}",
                "on_select": make_select(person_id, actor, series_id_a),
            })

        self.set_items(items)

    def get_status_items(self, prefs):
        return [
            (label_for(prefs, "select"), "Actor detail"),
            (label_for(prefs, "quit"), "Quit"),
        ]
