"""Show picker page."""

import sqlite3
from rapid_show_navigator import FuzzyListPage, label_for


class ShowPickerPage(FuzzyListPage):
    title = "Shows"

    def __init__(self, conn: sqlite3.Connection):
        super().__init__()
        self.conn = conn
        rows = conn.execute("SELECT series_id, name FROM shows ORDER BY name").fetchall()
        items = []
        for r in rows:
            def make_select(series_id, name):
                def on_select(nav):
                    from pages.show_detail import ShowDetailPage
                    nav.push_page(ShowDetailPage(nav.conn, series_id, name), label=name)
                return on_select
            items.append({
                "label": r["name"],
                "search": r["name"],
                "series_id": r["series_id"],
                "on_select": make_select(r["series_id"], r["name"]),
            })
        self.set_items(items)

    def get_status_items(self, prefs):
        return [
            (label_for(prefs, "select"), "Open show"),
            (label_for(prefs, "go_back"), "Back"),
            (label_for(prefs, "quit"), "Quit"),
        ]
