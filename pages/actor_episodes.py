"""Actor episodes in show page."""

import sqlite3
import db
from rapid_show_navigator import FuzzyListPage, label_for


class ActorEpisodesPage(FuzzyListPage):

    def __init__(self, conn: sqlite3.Connection, person_id: int,
                 actor_name: str, series_id: int, show_name: str):
        super().__init__()
        self.title = f"{actor_name} — {show_name}"
        self.person_id = person_id
        self.actor_name = actor_name
        self.show_name = show_name
        self.series_id = series_id

        rows = db.get_actor_episodes(conn, series_id, actor_name)
        items = []
        for r in rows:
            code = f"S{r['season']:02d}E{r['episode']:02d}"
            title = r["title"] or ""
            label = f"{code}  {title}"

            def make_select(s, ep, c):
                def on_select(nav):
                    from pages.episode_detail import EpisodeDetailPage
                    nav.push_page(
                        EpisodeDetailPage(nav.conn, series_id, s, ep, show_name),
                        label=f"{show_name} — {c}",
                    )
                return on_select

            items.append({
                "label": label,
                "search": f"{code} {title}",
                "on_select": make_select(r["season"], r["episode"], code),
            })
        self.set_items(items)

    def handle_open_actors(self, nav):
        from pages.actor_detail import ActorDetailPage
        page = ActorDetailPage(nav.conn, self.person_id, self.actor_name,
                               origin_series_id=self.series_id)
        nav.push_page(page, label=self.actor_name)

    def get_status_items(self, prefs):
        return [
            (label_for(prefs, "select"), "Open episode"),
            (label_for(prefs, "open_actor_picker"), "Actor's shows"),
            (label_for(prefs, "go_back"), "Back"),
            (label_for(prefs, "quit"), "Quit"),
        ]
