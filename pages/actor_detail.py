"""Actor detail page — cross-show appearance table."""

import sqlite3
import db
from rapid_show_navigator import Page


class ActorDetailPage(Page):

    def __init__(self, conn: sqlite3.Connection, person_id: int, actor_name: str):
        self.conn = conn
        self.person_id = person_id
        self.actor_name = actor_name
        self.title = actor_name

        self._rows = db.get_cast_by_person_id(conn, person_id)

    def get_body_lines(self):
        lines = [
            ("class:home.heading", f"  {self.actor_name}\n\n"),
            ("class:home.heading", "  Appearances\n\n"),
        ]
        if not self._rows:
            lines.append(("class:list.empty", "    No data.\n"))
            return lines

        for r in self._rows:
            show = r["name"] or ""
            char = r["character_name"] or ""
            eps = r["episode_count"] or 0
            label = f"{show:<35}  {char:<25}  {eps} ep{'s' if eps != 1 else ''}"
            lines.append(("class:list.item", f"    {label}\n"))
        return lines

    def handle_open_episodes(self, nav):
        from pages.actor_episodes import ActorEpisodesPage
        from rapid_show_navigator import FuzzyListPage

        if len(self._rows) == 1:
            r = self._rows[0]
            series_id = nav.conn.execute(
                "SELECT series_id FROM shows WHERE name=?", (r["name"],)
            ).fetchone()["series_id"]
            nav.push_page(
                ActorEpisodesPage(nav.conn, self.person_id, self.actor_name,
                                  series_id, r["name"]),
                label=f"{self.actor_name} — {r['name']}",
            )
        else:
            # Multiple shows — push an inline show picker
            picker = FuzzyListPage()
            picker.title = f"{self.actor_name} — Pick Show"
            items = []
            for r in self._rows:
                series_row = nav.conn.execute(
                    "SELECT series_id FROM shows WHERE name=?", (r["name"],)
                ).fetchone()
                if not series_row:
                    continue
                series_id = series_row["series_id"]
                eps = r["episode_count"] or 0
                actor_name = self.actor_name
                show_name = r["name"]
                def make_select(sid, sname, aname):
                    def on_select(n):
                        n.push_page(
                            ActorEpisodesPage(n.conn, self.person_id, aname, sid, sname),
                            label=f"{aname} — {sname}",
                        )
                    return on_select
                items.append({
                    "label": f"{r['name']:<35}  {eps} ep{'s' if eps != 1 else ''}",
                    "search": r["name"],
                    "on_select": make_select(series_id, show_name, actor_name),
                })
            picker.set_items(items)
            nav.push_page(picker, label=f"{self.actor_name} — Shows")

    def get_status_items(self):
        return [
            ("Ctrl+E", "Episodes in show"),
            ("Esc/Ctrl+]", "Back"),
            ("Ctrl+Q", "Quit"),
        ]
