"""Show detail page."""

import sqlite3
from rapid_show_navigator import Page, label_for


class ShowDetailPage(Page):

    def __init__(self, conn: sqlite3.Connection, series_id: int, name: str):
        self.conn = conn
        self.series_id = series_id
        self.name = name
        self.title = name

        row = conn.execute(
            "SELECT number_of_seasons FROM shows WHERE series_id=?", (series_id,)
        ).fetchone()
        self.number_of_seasons = row["number_of_seasons"] if row else "?"

        self._cast = conn.execute(
            "SELECT actor_name, character_name, episode_count "
            "FROM cast WHERE series_id=? ORDER BY episode_count DESC, actor_name",
            (series_id,)
        ).fetchall()

    def get_body_lines(self):
        lines = [
            ("class:home.heading", f"  {self.name}\n"),
            ("class:list.item",    f"    Seasons: {self.number_of_seasons}\n"),
            ("", "\n"),
            ("class:home.heading", "  Cast\n\n"),
        ]
        for r in self._cast:
            char = r["character_name"] or ""
            eps = r["episode_count"] or 0
            label = f"{r['actor_name']:<30}  {char:<25}  {eps} ep{'s' if eps != 1 else ''}"
            lines.append(("class:list.item", f"    {label}\n"))
        if not self._cast:
            lines.append(("class:list.empty", "    No cast data.\n"))
        return lines

    def handle_open_actors(self, nav):
        from pages.actor_picker import ActorPickerPage
        nav.push_page(
            ActorPickerPage(nav.conn, show_context={"series_id": self.series_id, "name": self.name}),
            label=f"{self.name} — Cast",
        )

    def handle_open_collab(self, nav):
        from pages.show_picker import ShowPickerPage

        origin_id = self.series_id
        origin_name = self.name

        class CollabShowPicker(ShowPickerPage):
            title = f"Pick second show to compare with {origin_name}"

            def __init__(self, conn):
                super().__init__(conn)
                # Rewrite on_select for each item to open CollabPage
                for item in self.items:
                    sid = item["series_id"]
                    sname = item["label"]
                    def make_select(b_id, b_name):
                        def on_select(nav2):
                            from pages.collab import CollabPage
                            nav2.push_page(
                                CollabPage(nav2.conn, origin_id, origin_name, b_id, b_name),
                                label=f"{origin_name} × {b_name}",
                            )
                        return on_select
                    item["on_select"] = make_select(sid, sname)

        nav.push_page(CollabShowPicker(nav.conn), label=f"Compare with {self.name}")

    def handle_open_episodes(self, nav):
        from pages.episode_picker import EpisodePickerPage
        nav.push_page(
            EpisodePickerPage(nav.conn, self.series_id, self.name),
            label=f"{self.name} — Episodes",
        )

    def get_status_items(self, prefs):
        return [
            (label_for(prefs, "open_episodes"), "Episodes"),
            (label_for(prefs, "open_actor_picker"), "Cast"),
            (label_for(prefs, "open_collab"), "Compare shows"),
            (label_for(prefs, "quit"), "Quit"),
        ]
