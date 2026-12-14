"""Actor/character picker page."""

import sqlite3
from rapid_show_navigator import FuzzyListPage, label_for


class ActorPickerPage(FuzzyListPage):
    title = "Actors / Characters"

    def __init__(self, conn: sqlite3.Connection, show_context=None):
        super().__init__()
        self.show_context = show_context

        if show_context:
            self.title = f"Actors — {show_context['name']}"
            rows = conn.execute(
                "SELECT person_id, actor_name, character_name FROM cast "
                "WHERE series_id=? ORDER BY actor_name",
                (show_context["series_id"],)
            ).fetchall()
            items = []
            for r in rows:
                char = r["character_name"] or ""
                label = f"{r['actor_name']:<30}  as  {char}" if char else r["actor_name"]
                def make_select(person_id, actor_name):
                    def on_select(nav):
                        from pages.actor_episodes import ActorEpisodesPage
                        nav.push_page(
                            ActorEpisodesPage(nav.conn, person_id, actor_name,
                                              show_context["series_id"], show_context["name"]),
                            label=f"{actor_name} — {show_context['name']}",
                        )
                    return on_select
                items.append({
                    "label": label,
                    "search": f"{r['actor_name']} {char}",
                    "actor": r["actor_name"],
                    "person_id": r["person_id"],
                    "character": char,
                    "on_select": make_select(r["person_id"], r["actor_name"]),
                })
        else:
            rows = conn.execute(
                "SELECT DISTINCT person_id, actor_name FROM cast ORDER BY actor_name"
            ).fetchall()
            items = []
            for r in rows:
                def make_select(person_id, actor_name):
                    def on_select(nav):
                        from pages.actor_detail import ActorDetailPage
                        page = ActorDetailPage(nav.conn, person_id, actor_name)
                        if not page.auto_redirect(nav):
                            nav.push_page(page, label=actor_name)
                    return on_select
                items.append({
                    "label": r["actor_name"],
                    "search": r["actor_name"],
                    "actor": r["actor_name"],
                    "person_id": r["person_id"],
                    "on_select": make_select(r["person_id"], r["actor_name"]),
                })
        self.set_items(items)

    def get_status_items(self, prefs):
        return [
            (label_for(prefs, "select"), "Open actor"),
            (label_for(prefs, "go_back"), "Back"),
            (label_for(prefs, "quit"), "Quit"),
        ]
