"""Show picker page — stub for Commit 2."""

import sqlite3
import db
from rapid_show_navigator import FuzzyListPage


class ShowPickerPage(FuzzyListPage):
    title = "Shows"

    def __init__(self, conn: sqlite3.Connection):
        super().__init__()
        names = db.get_all_show_names(conn)
        self.set_items([{"label": name, "search": name} for name in names])

    def get_status_items(self):
        return [("Enter", "Open show"), ("Esc/Ctrl+]", "Back"), ("Ctrl+Q", "Quit")]
