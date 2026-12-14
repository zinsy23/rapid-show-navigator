"""Episode picker page — all episodes for a show across all seasons."""

import sqlite3
from rapid_show_navigator import FuzzyListPage, label_for


class EpisodePickerPage(FuzzyListPage):

    def __init__(self, conn: sqlite3.Connection, series_id: int, show_name: str):
        super().__init__()
        self.conn = conn
        self.series_id = series_id
        self.title = f"Episodes — {show_name}"
        self.show_name = show_name

        rows = conn.execute(
            "SELECT season, episode, title, air_date FROM episodes "
            "WHERE series_id=? ORDER BY season, episode",
            (series_id,)
        ).fetchall()

        items = []
        for r in rows:
            code = f"S{r['season']:02d}E{r['episode']:02d}"
            title = r["title"] or ""
            air = r["air_date"] or ""
            label = f"{code}  {title:<40}  {air}"
            search = f"{code} {title}"

            def make_select(season, episode):
                def on_select(nav):
                    from pages.episode_detail import EpisodeDetailPage
                    nav.push_page(
                        EpisodeDetailPage(nav.conn, series_id, season, episode, show_name),
                        label=f"{show_name} {f'S{season:02d}E{episode:02d}'}",
                    )
                return on_select

            items.append({
                "label": label,
                "search": search,
                "season": r["season"],
                "episode": r["episode"],
                "on_select": make_select(r["season"], r["episode"]),
            })
        self.set_items(items)

    def handle_open_actors(self, nav):
        from pages.actor_picker import ActorPickerPage
        nav.push_page(
            ActorPickerPage(nav.conn, show_context={"series_id": self.series_id, "name": self.show_name}),
            label=f"{self.show_name} — Cast",
        )

    def get_status_items(self, prefs):
        return [
            (label_for(prefs, "select"), "Open episode"),
            (label_for(prefs, "open_actor_picker"), "Cast"),
            (label_for(prefs, "go_back"), "Back"),
            (label_for(prefs, "quit"), "Quit"),
        ]
