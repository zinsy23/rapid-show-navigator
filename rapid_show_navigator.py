"""
Rapid Show Navigator — terminal UI for TV show database exploration.
"""

import sys
import json
from pathlib import Path
from typing import Optional

from prompt_toolkit import Application
from prompt_toolkit.cursor_shapes import CursorShape
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.layout.containers import HSplit, Window
from prompt_toolkit.layout.controls import FormattedTextControl
from prompt_toolkit.layout.layout import Layout
from prompt_toolkit.layout.containers import ScrollOffsets
from prompt_toolkit.styles import Style

# ---------------------------------------------------------------------------
# Prefs — loaded before anything else so db import path is configurable
# ---------------------------------------------------------------------------

PREFS_DIR = Path(__file__).parent
PREFS_FILE = PREFS_DIR / "prefs.json"

DEFAULT_PREFS: dict = {
    "db": {
        # Path to the SQLite database
        "path": "",
    },
    "ui": {
        "scrolloff": 6,
    },
    "keyboard_shortcuts": {
        "open_show_picker": {
            "description": "Open show fuzzy picker",
            "category": "Global Navigation",
            "keys": ["c-o"],
        },
        "open_actor_picker": {
            "description": "Open actor/character fuzzy picker (global) or cast for current page",
            "category": "Global Navigation",
            "keys": ["c-a"],
        },
        "go_home": {
            "description": "Go to home screen",
            "category": "Global Navigation",
            "keys": ["c-t"],
        },
        "go_back": {
            "description": "Go back one page",
            "category": "Global Navigation",
            "keys": ["c-b", "c-]", "H"],
        },
        "go_forward": {
            "description": "Go forward one page",
            "category": "Global Navigation",
            "keys": ["c-f", "L"],
        },
        "quit": {
            "description": "Quit application",
            "category": "Global Navigation",
            "keys": ["c-q"],
        },
        "scroll_down": {
            "description": "Move cursor down",
            "category": "List Navigation",
            "keys": ["j", "down"],
        },
        "scroll_up": {
            "description": "Move cursor up",
            "category": "List Navigation",
            "keys": ["k", "up"],
        },
        "half_page_down": {
            "description": "Move cursor half a page down",
            "category": "List Navigation",
            "keys": ["c-d"],
        },
        "half_page_up": {
            "description": "Move cursor half a page up",
            "category": "List Navigation",
            "keys": ["c-u"],
        },
        # jump_top: the first single-character key here becomes the gg-prefix key
        "jump_top": {
            "description": "Jump to top of list (double-tap first key, or Home)",
            "category": "List Navigation",
            "keys": ["g", "home"],
        },
        "jump_bottom": {
            "description": "Jump to bottom of list",
            "category": "List Navigation",
            "keys": ["G", "end"],
        },
        "select": {
            "description": "Select focused item",
            "category": "List Navigation",
            "keys": ["enter"],
        },
        "escape": {
            "description": "Clear filter or go back",
            "category": "List Navigation",
            "keys": ["escape"],
        },
        "enter_filter": {
            "description": "Enter filter mode",
            "category": "List Navigation",
            "keys": ["/", "i"],
        },
        "open_episodes": {
            "description": "Open episode list for current show/actor context",
            "category": "Page Actions",
            "keys": ["c-e"],
        },
        "open_collab": {
            "description": "Open collab (shared actors/shows) for current context",
            "category": "Page Actions",
            "keys": ["c-x"],
        },
        "open_web": {
            "description": "Open current item in web browser",
            "category": "Page Actions",
            "keys": ["c-p"],
        },
    },
}


def _deep_merge(base: dict, override: dict) -> dict:
    result = json.loads(json.dumps(base))
    for k, v in override.items():
        if k in result and isinstance(result[k], dict) and isinstance(v, dict):
            result[k] = _deep_merge(result[k], v)
        else:
            result[k] = v
    return result


def load_prefs() -> dict:
    if not PREFS_FILE.exists():
        return json.loads(json.dumps(DEFAULT_PREFS))
    try:
        with open(PREFS_FILE) as f:
            user = json.load(f)
        return _deep_merge(DEFAULT_PREFS, user)
    except Exception:
        return json.loads(json.dumps(DEFAULT_PREFS))


def save_default_prefs():
    if not PREFS_FILE.exists():
        with open(PREFS_FILE, "w") as f:
            json.dump(DEFAULT_PREFS, f, indent=2)


def keys_for(prefs: dict, action: str) -> list[str]:
    return prefs["keyboard_shortcuts"].get(action, {}).get("keys", [])


def label_for(prefs: dict, action: str) -> str:
    """Human-readable label for all keys of an action, joined by ' / '."""
    keys = keys_for(prefs, action)
    if not keys:
        return "?"
    return " / ".join(_key_to_label(k) for k in keys)


def _key_to_label(key: str) -> str:
    """Convert a prompt_toolkit key string to a readable label."""
    _map = {
        "c-o": "Ctrl+O", "c-a": "Ctrl+A",
        "c-t": "Ctrl+T", "c-b": "Ctrl+B",
        "c-]": "Ctrl+]", "c-f": "Ctrl+F",
        "c-q": "Ctrl+Q", "c-e": "Ctrl+E",
        "c-x": "Ctrl+X", "c-d": "Ctrl+D",
        "c-u": "Ctrl+U", "c-p": "Ctrl+P",
        "enter": "Enter", "escape": "Esc",
        "backspace": "Bksp", "home": "Home", "end": "End",
        "up": "↑", "down": "↓",
        "/": "/",
    }
    if key in _map:
        return _map[key]
    if len(key) == 1:
        return key  # single printable char — show as-is
    if key.startswith("c-") and len(key) == 3:
        return f"Ctrl+{key[2].upper()}"
    return key


import shutil
import db

SCROLLOFF: int = DEFAULT_PREFS["ui"]["scrolloff"]  # overridden from prefs at startup


def _fuzzy_match(query: str, text: str) -> bool:
    """True if all query chars appear in text in order (case already lowered)."""
    it = iter(text)
    return all(c in it for c in query)


# ---------------------------------------------------------------------------
# Page base classes
# ---------------------------------------------------------------------------

class Page:
    title: str = ""

    def get_status_items(self, prefs: dict) -> list[tuple[str, str]]:
        return []

    def handle_select(self, nav: "Navigator"):
        pass


class FuzzyListPage(Page):
    """Filterable, navigable list page."""

    def __init__(self):
        self.items: list[dict] = []
        self.filtered: list[dict] = []
        self.cursor: int = 0
        self.filter_text: str = ""
        self.filter_mode: bool = False

    def set_items(self, items: list[dict]):
        self.items = items
        self._apply_filter()

    def _apply_filter(self):
        q = self.filter_text.lower()
        if not q:
            self.filtered = list(self.items)
        else:
            self.filtered = [
                it for it in self.items
                if _fuzzy_match(q, it.get("search", it.get("label", "")).lower())
            ]
        self.cursor = min(self.cursor, max(0, len(self.filtered) - 1))

    def _add_char(self, char: str):
        self.filter_text += char
        self._apply_filter()

    def _backspace(self):
        self.filter_text = self.filter_text[:-1]
        self._apply_filter()

    def _clear_filter(self):
        self.filter_text = ""
        self.filter_mode = False
        self._apply_filter()

    def _enter_filter_mode(self):
        self.filter_mode = True

    def handle_escape(self, nav) -> bool:
        """Returns True if escape was consumed, False if nav should go back."""
        if self.filter_mode:
            self.filter_mode = False  # exit filter mode, keep filter text
            return True
        if self.filter_text:
            self._clear_filter()  # clear filter, back to full list
            return True
        return False

    def move_down(self):
        if self.filtered:
            self.cursor = min(self.cursor + 1, len(self.filtered) - 1)

    def move_up(self):
        if self.filtered:
            self.cursor = max(self.cursor - 1, 0)

    def half_page_down(self):
        if self.filtered:
            h = max(shutil.get_terminal_size().lines - 4, 4)
            self.cursor = min(self.cursor + h // 2, len(self.filtered) - 1)

    def half_page_up(self):
        if self.filtered:
            h = max(shutil.get_terminal_size().lines - 4, 4)
            self.cursor = max(self.cursor - h // 2, 0)

    def jump_top(self):
        self.cursor = 0

    def jump_bottom(self):
        self.cursor = max(0, len(self.filtered) - 1)

    def selected_item(self) -> Optional[dict]:
        if self.filtered and 0 <= self.cursor < len(self.filtered):
            return self.filtered[self.cursor]
        return None

    def get_list_lines(self) -> list[tuple[str, str]]:
        if not self.filtered:
            return [("class:list.empty", "    (no matches)\n")]
        lines = []
        for i, item in enumerate(self.filtered):
            label = item.get("label", "")
            if i == self.cursor:
                lines.append(("class:list.selected", f" ▶  {label}\n"))
            else:
                lines.append(("class:list.item", f"    {label}\n"))
        return lines

    def get_cursor_position(self):
        from prompt_toolkit.data_structures import Point
        return Point(x=0, y=self.cursor)

    def get_filter_line(self) -> list[tuple[str, str]]:
        count = f"{len(self.filtered)}/{len(self.items)}"
        if self.filter_mode:
            return [
                ("class:filter.prompt", " / "),
                ("class:filter.text", self.filter_text),
                ("class:filter.cursor", "█"),
                ("class:filter.count", f"  {count}"),
            ]
        if self.filter_text:
            return [
                ("class:filter.prompt", " / "),
                ("class:filter.text", self.filter_text),
                ("class:filter.count", f"  {count}"),
            ]
        return [
            ("class:filter.hint", " / to filter"),
            ("class:filter.count", f"  {count}"),
        ]


# ---------------------------------------------------------------------------
# Home page — key labels derived from prefs
# ---------------------------------------------------------------------------

class HomePage(Page):
    title = "Rapid Show Navigator"

    def __init__(self, history: list[str], prefs: dict):
        self.history = history
        self.prefs = prefs

    def _shortcut_rows(self) -> list[tuple[str, str]]:
        p = self.prefs
        # Derive jump_top display: "gg / Home" if prefix key is single char
        top_keys = keys_for(p, "jump_top")
        prefix_key = next((k for k in top_keys if len(k) == 1), None)
        top_label = (f"{prefix_key}{prefix_key} / {_key_to_label(top_keys[-1])}"
                     if prefix_key and len(top_keys) > 1
                     else label_for(p, "jump_top"))
        bot_label = label_for(p, "jump_bottom")

        down_keys = keys_for(p, "scroll_down")
        up_keys = keys_for(p, "scroll_up")
        nav_label = f"{down_keys[0]} / {up_keys[0]}" if down_keys and up_keys else "j / k"

        filter_keys = keys_for(p, "enter_filter")
        filter_label = _key_to_label(filter_keys[0]) if filter_keys else "/"
        half_down = label_for(p, "half_page_down")
        half_up = label_for(p, "half_page_up")

        return [
            (label_for(p, "open_show_picker"),  "Open show picker"),
            (label_for(p, "open_actor_picker"), "Open actor/character picker"),
            (label_for(p, "go_home"),           "Home"),
            (label_for(p, "go_back"),           "Go back"),
            (label_for(p, "go_forward"),        "Go forward"),
            (label_for(p, "quit"),              "Quit"),
            ("", ""),
            (nav_label,                         "Move cursor down / up"),
            (f"{top_label} / {bot_label}",      "Jump to top / bottom"),
            (f"{half_down} / {half_up}",        "Half page down / up"),
            (label_for(p, "select"),            "Select item"),
            ("", ""),
            (filter_label,                      "Enter filter mode"),
            (label_for(p, "escape"),            "Exit filter / go back"),
            (f"{half_up} (in filter)",          "Clear filter text"),
        ]

    def get_body_lines(self) -> list[tuple[str, str]]:
        lines: list[tuple[str, str]] = [("class:home.heading", "  Recent\n\n")]
        if self.history:
            for entry in self.history[-10:][::-1]:
                lines.append(("class:list.item", f"    {entry}\n"))
        else:
            lines.append(("class:list.empty", "    No history yet.\n"))
        lines.append(("", "\n"))
        lines.append(("class:home.heading", "  Shortcuts\n\n"))
        for key_label, desc in self._shortcut_rows():
            if not key_label and not desc:
                lines.append(("", "\n"))
                continue
            lines.append(("class:home.key",  f"    {key_label:<18}"))
            lines.append(("class:home.desc", f"  {desc}\n"))
        return lines

    def get_status_items(self, prefs: dict):
        return [
            (label_for(prefs, "open_show_picker"),  "Shows"),
            (label_for(prefs, "open_actor_picker"), "Actors"),
            (label_for(prefs, "quit"),              "Quit"),
        ]


# ---------------------------------------------------------------------------
# Navigator (application core)
# ---------------------------------------------------------------------------

class Navigator:
    def __init__(self, prefs: dict):
        self.prefs = prefs
        self.conn = db.get_conn()

        self.page_stack: list[Page] = []
        self.forward_stack: list[Page] = []
        self.history_labels: list[str] = []

        self.home = HomePage(self.history_labels, prefs)
        self._current_page: Page = self.home

        # Double-tap prefix detection: which key triggers gg-style jump_top
        top_keys = keys_for(prefs, "jump_top")
        self._prefix_key: Optional[str] = next(
            (k for k in top_keys if len(k) == 1), None
        )
        self._last_key: str = ""
        self._scroll_override: Optional[int] = None

        self._build_layout()
        self._build_keybindings()
        self.app = Application(
            layout=self._layout,
            key_bindings=self._kb,
            style=APP_STYLE,
            cursor=CursorShape._NEVER_CHANGE,
            full_screen=True,
        )
        output = self.app.output
        output.set_cursor_shape = lambda _: None
        output.reset_cursor_shape = lambda: None

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------

    def _build_layout(self):
        self._body_control = FormattedTextControl(
            lambda: self._get_body_text(),
            focusable=True,
            show_cursor=False,
            get_cursor_position=lambda: self._get_cursor_position(),
        )
        self._layout = Layout(
            HSplit([
                Window(
                    content=FormattedTextControl(
                        lambda: self._get_header_text(), show_cursor=False
                    ),
                    height=1,
                    style="class:header",
                ),
                Window(height=1, char="─", style="class:separator"),
                Window(
                    content=self._body_control,
                    scroll_offsets=ScrollOffsets(top=SCROLLOFF, bottom=SCROLLOFF),
                    get_vertical_scroll=lambda w: self._scroll_override if self._scroll_override is not None else w.vertical_scroll,
                ),
                Window(
                    content=FormattedTextControl(
                        lambda: self._get_filter_text(), show_cursor=False
                    ),
                    height=1,
                    style="class:filter",
                ),
                Window(
                    content=FormattedTextControl(
                        lambda: self._get_status_text(), show_cursor=False
                    ),
                    height=1,
                    style="class:status",
                ),
            ]),
            focused_element=self._body_control,
        )

    def _get_cursor_position(self):
        from prompt_toolkit.data_structures import Point
        page = self._current_page
        if hasattr(page, 'get_cursor_position'):
            return page.get_cursor_position()
        return Point(x=0, y=0)

    def _get_header_text(self):
        crumbs = ["Home"]
        for p in self.page_stack:
            if p is not self.home:
                crumbs.append(p.title)
        if self._current_page is not self.home:
            crumbs.append(self._current_page.title)
        return [("class:header.text", f"  {' › '.join(crumbs)}")]

    def _get_body_text(self):
        page = self._current_page
        if hasattr(page, 'get_list_lines'):
            return page.get_list_lines()
        if hasattr(page, 'get_body_lines'):
            return page.get_body_lines()
        return []

    def _get_filter_text(self):
        page = self._current_page
        if hasattr(page, 'get_list_lines'):
            return page.get_filter_line()
        return [("class:filter.hint", "")]

    def _get_status_text(self):
        page_items = list(self._current_page.get_status_items(self.prefs))
        # Pull quit off the end if present, re-append after back/forward
        quit_items = [(k, d) for k, d in page_items if d == "Quit"]
        other_items = [(k, d) for k, d in page_items if d != "Quit"]
        items = other_items
        items.append((label_for(self.prefs, "go_back"), "Back"))
        if self.forward_stack:
            items.append((label_for(self.prefs, "go_forward"), "Forward"))
        items.extend(quit_items)
        frags = []
        for i, (key, desc) in enumerate(items):
            if i > 0:
                frags.append(("class:status.sep", " | "))
            frags.append(("class:status.key", key))
            frags.append(("class:status.eq", "="))
            frags.append(("class:status.desc", desc))
        return frags

    # ------------------------------------------------------------------
    # Page stack
    # ------------------------------------------------------------------

    def _navigate(self):
        """Call after any page change to trigger a redraw."""
        if hasattr(self, 'app'):
            self.app.invalidate()

    def push_page(self, page: Page, label: Optional[str] = None):
        self.page_stack.append(self._current_page)
        self.forward_stack.clear()
        self._current_page = page
        if label:
            if label in self.history_labels:
                self.history_labels.remove(label)
            self.history_labels.append(label)
        self._navigate()

    def go_back(self):
        if self.page_stack:
            self.forward_stack.append(self._current_page)
            self._current_page = self.page_stack.pop()
            self._navigate()

    def go_forward(self):
        if self.forward_stack:
            self.page_stack.append(self._current_page)
            self._current_page = self.forward_stack.pop()
            self._navigate()

    def go_home(self):
        if self._current_page is not self.home:
            self.page_stack.append(self._current_page)
            self.forward_stack.clear()
            self._current_page = self.home
            self._navigate()

    # ------------------------------------------------------------------
    # Key bindings — driven by prefs
    # ------------------------------------------------------------------

    def _build_keybindings(self):
        kb = KeyBindings()
        p = self.prefs

        def bind(action: str, fn):
            for key in keys_for(p, action):
                kb.add(key)(fn)

        def _quit(event):
            event.app.exit()
        bind("quit", _quit)

        @kb.add("c-c")
        def _force_quit(event):
            page = self._current_page
            if hasattr(page, 'filter_mode') and page.filter_mode:
                page.filter_mode = False
            else:
                event.app.exit()
            event.app.invalidate()

        def _open_shows(event):
            self._open_show_picker()
        bind("open_show_picker", _open_shows)

        def _open_actors(event):
            page = self._current_page
            if hasattr(page, 'handle_open_actors'):
                page.handle_open_actors(self)
            else:
                self._open_actor_picker(show_context=None)
            event.app.invalidate()
        bind("open_actor_picker", _open_actors)

        def _home(event):
            self.go_home()
        bind("go_home", _home)

        def _back(event):
            self._handle_escape_or_back()
            event.app.invalidate()
        bind("go_back", _back)

        def _fwd(event):
            self.go_forward()
        bind("go_forward", _fwd)

        def _escape(event):
            self._handle_escape_or_back()
            event.app.invalidate()
        bind("escape", _escape)

        def _in_filter(page) -> bool:
            return hasattr(page, 'filter_mode') and page.filter_mode

        def _down(event):
            page = self._current_page
            key = event.key_sequence[-1].key
            if _in_filter(page) and len(key) == 1:
                page._add_char(key)
            else:
                self._last_key = ""
                self._scroll_override = None
                if hasattr(page, 'get_list_lines'):
                    page.move_down()
            event.app.invalidate()
        bind("scroll_down", _down)

        def _up(event):
            page = self._current_page
            key = event.key_sequence[-1].key
            if _in_filter(page) and len(key) == 1:
                page._add_char(key)
            else:
                self._last_key = ""
                self._scroll_override = None
                if hasattr(page, 'get_list_lines'):
                    page.move_up()
            event.app.invalidate()
        bind("scroll_up", _up)

        def _jump_bottom(event):
            page = self._current_page
            key = event.key_sequence[-1].key
            if _in_filter(page) and len(key) == 1:
                page._add_char(key)
            else:
                self._last_key = ""
                if hasattr(page, 'get_list_lines'):
                    page.jump_bottom()
            event.app.invalidate()
        bind("jump_bottom", _jump_bottom)

        def _half_page_down(event):
            page = self._current_page
            if hasattr(page, 'half_page_down'):
                h = max(shutil.get_terminal_size().lines - 4, 4)
                step = h // 2
                win = next((w for w in self._layout.find_all_windows() if w.content is self._body_control), None)
                current_v = win.vertical_scroll if win else 0
                page.half_page_down()
                self._scroll_override = current_v + step
            event.app.invalidate()
        bind("half_page_down", _half_page_down)

        def _half_page_up(event):
            page = self._current_page
            if hasattr(page, 'filter_mode') and page.filter_mode:
                if hasattr(page, '_clear_filter'):
                    page.filter_text = ""
                    page._apply_filter()
            elif hasattr(page, 'half_page_up'):
                h = max(shutil.get_terminal_size().lines - 4, 4)
                step = h // 2
                win = next((w for w in self._layout.find_all_windows() if w.content is self._body_control), None)
                current_v = win.vertical_scroll if win else 0
                page.half_page_up()
                self._scroll_override = max(0, current_v - step)
            event.app.invalidate()
        bind("half_page_up", _half_page_up)

        # jump_top: single-char key becomes a double-tap prefix; others bind directly
        top_keys = keys_for(p, "jump_top")
        prefix = self._prefix_key

        def _jump_top_direct(event):
            self._last_key = ""
            page = self._current_page
            if hasattr(page, 'get_list_lines'):
                page.jump_top()
            event.app.invalidate()

        def _prefix_tap(event):
            page = self._current_page
            if _in_filter(page):
                page._add_char(prefix)
            elif self._last_key == prefix:
                self._last_key = ""
                if hasattr(page, 'get_list_lines'):
                    page.jump_top()
            else:
                self._last_key = prefix
            event.app.invalidate()

        for key in top_keys:
            if key == prefix:
                kb.add(key)(_prefix_tap)
            else:
                kb.add(key)(_jump_top_direct)

        def _select(event):
            self._handle_select()
        bind("select", _select)

        def _open_episodes(event):
            page = self._current_page
            if hasattr(page, 'handle_open_episodes'):
                page.handle_open_episodes(self)
            event.app.invalidate()
        bind("open_episodes", _open_episodes)

        def _open_collab(event):
            page = self._current_page
            if hasattr(page, 'handle_open_collab'):
                page.handle_open_collab(self)
            event.app.invalidate()
        bind("open_collab", _open_collab)

        def _open_web(event):
            page = self._current_page
            if hasattr(page, 'handle_open_web'):
                page.handle_open_web(self)
            event.app.invalidate()
        bind("open_web", _open_web)

        @kb.add("backspace")
        def _bs(event):
            page = self._current_page
            if hasattr(page, 'filter_mode') and page.filter_mode:
                page._backspace()
            event.app.invalidate()

        def _enter_filter(event):
            page = self._current_page
            if hasattr(page, 'filter_mode'):
                if page.filter_mode:
                    key = event.key_sequence[-1].key
                    if len(key) == 1:
                        page._add_char(key)
                else:
                    page._enter_filter_mode()
            event.app.invalidate()
        bind("enter_filter", _enter_filter)

        # Printable chars → filter only when in filter mode
        # Nav single-char keys are handled above with mode awareness; skip them here
        nav_singles = set()
        for action in p["keyboard_shortcuts"]:
            nav_singles.update(k for k in keys_for(p, action) if len(k) == 1)

        for char in (
            "abcdefghijklmnopqrstuvwxyz"
            "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
            "0123456789"
            " .,'-:!?"
        ):
            if char in nav_singles:
                continue
            def make_handler(c):
                def handler(event):
                    page = self._current_page
                    if hasattr(page, 'filter_mode') and page.filter_mode:
                        page._add_char(c)
                    event.app.invalidate()
                return handler
            kb.add(char)(make_handler(char))

        self._kb = kb

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    def _handle_escape_or_back(self):
        page = self._current_page
        if hasattr(page, 'handle_escape') and page.handle_escape(self):
            return
        self.go_back()

    def _handle_select(self):
        page = self._current_page
        if hasattr(page, 'get_list_lines'):
            item = page.selected_item()
            if item and "on_select" in item:
                item["on_select"](self)
        else:
            page.handle_select(self)

    # ------------------------------------------------------------------
    # Page factories (stubs — fleshed out in later commits)
    # ------------------------------------------------------------------

    def _open_show_picker(self):
        from pages.show_picker import ShowPickerPage
        page = ShowPickerPage(self.conn)
        self.push_page(page, label="Show Picker")

    def _open_actor_picker(self, show_context=None):
        from pages.actor_picker import ActorPickerPage
        page = ActorPickerPage(self.conn, show_context=show_context)
        self.push_page(page, label="Actor Picker")

    def run(self):
        self.app.run()


# ---------------------------------------------------------------------------
# Styles
# ---------------------------------------------------------------------------

APP_STYLE = Style.from_dict({
    "header":           "bg:#1e1e2e fg:#cdd6f4 bold",
    "header.text":      "bg:#1e1e2e fg:#cdd6f4",
    "separator":        "fg:#45475a",
    "filter":           "bg:#181825 fg:#a6adc8",
    "filter.prompt":    "fg:#89b4fa bold",
    "filter.text":      "fg:#cdd6f4",
    "filter.cursor":    "fg:#f38ba8",
    "filter.hint":      "fg:#45475a",
    "filter.count":     "fg:#6c7086",
    "status":           "bg:#181825 fg:#6c7086",
    "status.key":       "fg:#89b4fa bold",
    "status.eq":        "fg:#45475a",
    "status.desc":      "fg:#a6adc8",
    "status.sep":       "fg:#313244",
    "list.selected":    "bg:#313244 fg:#cdd6f4 bold",
    "list.item":        "fg:#a6adc8",
    "list.empty":       "fg:#45475a italic",
    "home.heading":     "fg:#89b4fa bold",
    "home.key":         "fg:#a6e3a1 bold",
    "home.desc":        "fg:#a6adc8",
})


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    save_default_prefs()
    prefs = load_prefs()

    db_path = prefs["db"].get("path", "")
    if not db_path:
        print("Error: db.path is not set in prefs.json", file=sys.stderr)
        print(f"Edit {PREFS_FILE} and set db.path to your tvshows.db location.", file=sys.stderr)
        sys.exit(1)

    db.DB_PATH = Path(db_path)

    global SCROLLOFF
    SCROLLOFF = prefs.get("ui", {}).get("scrolloff", DEFAULT_PREFS["ui"]["scrolloff"])

    nav = Navigator(prefs)
    nav.run()


if __name__ == "__main__":
    main()
