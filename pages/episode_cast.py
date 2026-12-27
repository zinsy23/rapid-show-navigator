"""Episode cast list page."""

import sqlite3
from rapid_show_navigator import FuzzyListPage, label_for


class EpisodeCastPage(FuzzyListPage):

    def __init__(self, conn: sqlite3.Connection, series_id: int,
                 season: int, episode: int, show_name: str):
        super().__init__()
        self.conn = conn
        self.series_id = series_id
        code = f"S{season:02d}E{episode:02d}"
        self.title = f"Cast — {code}"

        rows = conn.execute(
            "SELECT actor_name, character_name, cast_type, person_id FROM episode_cast "
            "WHERE series_id=? AND season=? AND episode=? "
            "ORDER BY cast_type DESC, actor_name",
            (series_id, season, episode)
        ).fetchall()

        items = []
        for r in rows:
            actor = r["actor_name"] or ""
            char = r["character_name"] or ""
            person_id = r["person_id"]
            cast_type = r["cast_type"] or "guest"
            label = f"{actor:<30}  as  {char}" if char else actor

            def make_select(pid, aname):
                def on_select(nav):
                    from pages.actor_detail import ActorDetailPage
                    page = ActorDetailPage(nav.conn, pid, aname,
                                          origin_series_id=series_id)
                    if not page.auto_redirect(nav):
                        nav.push_page(page, label=aname)
                return on_select

            items.append({
                "label": label,
                "search": f"{actor} {char}",
                "cast_type": cast_type,
                "on_select": make_select(person_id, actor) if person_id else None,
            })

        self.set_items(items)

    def get_list_lines(self):
        if not self.filtered:
            return [("class:list.empty", "    (no matches)\n")]

        lines = []
        current_type = None
        for i, item in enumerate(self.filtered):
            cast_type = item.get("cast_type", "guest")
            if cast_type != current_type:
                current_type = cast_type
                heading = "Regular Cast" if cast_type == "regular" else "Guest Cast"
                lines.append(("class:home.heading", f"  {heading}\n\n"))

            label = item.get("label", "")
            if i == self.cursor:
                lines.append(("class:list.selected", f" ▶  {label}\n"))
            else:
                lines.append(("class:list.item", f"    {label}\n"))

        return lines

    def get_cursor_position(self):
        from prompt_toolkit.data_structures import Point
        # Offset cursor by number of section headings that appear before it
        y = 0
        current_type = None
        for i, item in enumerate(self.filtered):
            cast_type = item.get("cast_type", "guest")
            if cast_type != current_type:
                current_type = cast_type
                y += 2  # heading line + blank line
            if i == self.cursor:
                break
            y += 1
        return Point(x=0, y=y)

    def handle_open_web(self, nav):
        import webbrowser, urllib.parse
        item = self.selected_item()
        if item:
            actor = item.get("label", "").split("  as  ")[0].strip()
            query = urllib.parse.quote(actor)
            webbrowser.open(f"https://www.themoviedb.org/search/person?query={query}")

    def get_status_items(self, prefs):
        return [
            (label_for(prefs, "select"), "Actor detail"),
            (label_for(prefs, "open_web"), "TMDB"),
            (label_for(prefs, "quit"), "Quit"),
        ]
