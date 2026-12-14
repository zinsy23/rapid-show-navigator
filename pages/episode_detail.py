"""Episode detail page."""

import sqlite3
from rapid_show_navigator import Page, label_for


class EpisodeDetailPage(Page):

    def __init__(self, conn: sqlite3.Connection, series_id: int,
                 season: int, episode: int, show_name: str):
        self.conn = conn
        self.series_id = series_id
        self.season = season
        self.episode = episode
        self.show_name = show_name

        code = f"S{season:02d}E{episode:02d}"
        row = conn.execute(
            "SELECT title, air_date, overview FROM episodes "
            "WHERE series_id=? AND season=? AND episode=?",
            (series_id, season, episode)
        ).fetchone()

        self.ep_title = row["title"] or "" if row else ""
        self.air_date = row["air_date"] or "" if row else ""
        self.overview = row["overview"] or "" if row else ""
        self.code = code
        self.title = f"{code} — {self.ep_title}"

    def get_body_lines(self):
        lines = [
            ("class:home.heading", f"  {self.code}  {self.ep_title}\n"),
            ("class:list.item",    f"    {self.show_name}  ·  {self.air_date}\n"),
            ("", "\n"),
        ]
        if self.overview:
            # Word-wrap overview at ~80 chars
            words = self.overview.split()
            line, width = "", 0
            for word in words:
                if width + len(word) + 1 > 76:
                    lines.append(("class:list.item", f"    {line}\n"))
                    line, width = word, len(word)
                else:
                    line = f"{line} {word}".strip()
                    width = len(line)
            if line:
                lines.append(("class:list.item", f"    {line}\n"))
        else:
            lines.append(("class:list.empty", "    No summary available.\n"))
        return lines

    def handle_open_actors(self, nav):
        from pages.episode_cast import EpisodeCastPage
        nav.push_page(
            EpisodeCastPage(nav.conn, self.series_id, self.season, self.episode, self.show_name),
            label=f"{self.code} Cast",
        )

    def get_status_items(self, prefs):
        return [
            (label_for(prefs, "open_actor_picker"), "Cast"),
            (label_for(prefs, "go_back"), "Back"),
            (label_for(prefs, "quit"), "Quit"),
        ]
