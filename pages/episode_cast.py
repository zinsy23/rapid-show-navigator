"""Episode cast list page."""

import sqlite3
from rapid_show_navigator import Page


class EpisodeCastPage(Page):

    def __init__(self, conn: sqlite3.Connection, series_id: int,
                 season: int, episode: int, show_name: str):
        self.conn = conn
        self.series_id = series_id
        self.season = season
        self.episode = episode
        code = f"S{season:02d}E{episode:02d}"
        self.title = f"Cast — {code}"

        self._rows = conn.execute(
            "SELECT actor_name, character_name, cast_type FROM episode_cast "
            "WHERE series_id=? AND season=? AND episode=? "
            "ORDER BY cast_type DESC, actor_name",
            (series_id, season, episode)
        ).fetchall()

    def get_body_lines(self):
        lines = [("class:home.heading", f"  {self.title}\n\n")]
        if not self._rows:
            lines.append(("class:list.empty", "    No cast data for this episode.\n"))
            return lines

        current_type = None
        for r in self._rows:
            cast_type = r["cast_type"] or "unknown"
            if cast_type != current_type:
                current_type = cast_type
                heading = "Regular Cast" if cast_type == "regular" else "Guest Cast"
                lines.append(("class:home.heading", f"  {heading}\n\n"))

            actor = r["actor_name"] or ""
            char = r["character_name"] or ""
            label = f"{actor:<30}  as  {char}"
            lines.append(("class:list.item", f"    {label}\n"))
        return lines

    def get_status_items(self):
        return [("Esc/Ctrl+]", "Back"), ("Ctrl+Q", "Quit")]
