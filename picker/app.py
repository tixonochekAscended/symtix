import sys
import time

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkX11", "3.0")
from gi.repository import Gdk, GdkX11, GLib, Gtk, Pango  # noqa: E402

from . import paste, store  # noqa: E402
from .widget import EmojiGrid  # noqa: E402

APP_ID = "io.github.symtix.Picker"
WIDTH, HEIGHT = 420, 380
GRID_WIDTH = WIDTH - 10
FOCUS_CHECK_MS = 100
ARROW_KEYS = {
    Gdk.KEY_Left: "left", Gdk.KEY_Right: "right", Gdk.KEY_Up: "up",
    Gdk.KEY_Down: "down", Gdk.KEY_Page_Up: "pageup", Gdk.KEY_Page_Down: "pagedown",
    Gdk.KEY_KP_Left: "left", Gdk.KEY_KP_Right: "right",
    Gdk.KEY_KP_Up: "up", Gdk.KEY_KP_Down: "down",
}
ENTER_KEYS = (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_ISO_Enter)


def apply_interface_font(config):
    family = config["text_font"].replace("\\", "").replace('"', "")
    css = f'entry, label {{ font-family: "{family}"; font-size: {config["text_size"]}pt; }}'
    provider = Gtk.CssProvider()
    provider.load_from_data(css.encode())
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
    )


class Picker(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID)
        self.window = None
        self.target_window = None
        self.chosen = None
        self.index = None

    def do_activate(self):
        if self.window:
            focused = paste.active_window()
            if focused and focused != self.window.get_window().get_xid():
                self.target_window = focused
            self._present()
            return
        self.target_window = paste.active_window()
        try:
            self.emojis = store.load_emojis()
            config = store.load_config()
        except FileNotFoundError:
            self._show_error("emojis.json is missing. Run generate.py first.")
            return
        except (store.DataError, OSError) as error:
            self._show_error(f"{error}\n\nThe file was not changed.")
            return
        self.usage = store.load_usage()
        self._build(config)
        self.window.show_all()
        self._present()

    def _show_error(self, message):
        print(message, file=sys.stderr)
        dialog = Gtk.MessageDialog(
            message_type=Gtk.MessageType.ERROR, buttons=Gtk.ButtonsType.CLOSE,
            text="The emoji picker could not start",
        )
        dialog.format_secondary_text(message)
        dialog.set_position(Gtk.WindowPosition.CENTER)
        dialog.run()
        dialog.destroy()

    def _build(self, config):
        apply_interface_font(config)
        window = Gtk.ApplicationWindow(application=self, title="Emoji picker")
        window.set_decorated(False)
        window.set_resizable(False)
        window.set_default_size(WIDTH, HEIGHT)
        window.set_size_request(WIDTH, HEIGHT)
        window.set_position(Gtk.WindowPosition.CENTER_ALWAYS)
        window.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        window.set_keep_above(True)
        window.set_skip_taskbar_hint(True)
        window.connect("key-press-event", self._on_key)
        window.connect("notify::is-active", self._on_focus_change)

        self.entry = Gtk.SearchEntry(margin=4)
        self.entry.connect("changed", lambda *_: self._refresh())
        self.footer = Gtk.Label(xalign=0, margin_start=8, margin_end=8, margin_top=2,
                                margin_bottom=2, ellipsize=Pango.EllipsizeMode.END)
        self.grid = EmojiGrid(config, GRID_WIDTH, self._pick, self._show_name, self._name_of)
        tone = config["skin_tone"]
        if tone != "default":
            variants = store.load_skin_tones()
            self.grid.toned = {
                symbol: tones[tone] for symbol, tones in variants.items() if tone in tones
            }
        self.grid.set_halign(Gtk.Align.CENTER)
        viewport = Gtk.Viewport(shadow_type=Gtk.ShadowType.NONE)
        viewport.add(self.grid)
        self.scroller = Gtk.ScrolledWindow()
        self.scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.scroller.add(viewport)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.pack_start(self.entry, False, False, 0)
        box.pack_start(self.scroller, True, True, 0)
        box.pack_start(self.footer, False, False, 0)
        frame = Gtk.Frame(shadow_type=Gtk.ShadowType.OUT)
        frame.add(box)
        window.add(frame)
        self.window = window
        self._refresh()
        GLib.idle_add(self._build_index, priority=GLib.PRIORITY_LOW)

    def _present(self):
        gdk_window = self.window.get_window()
        gdk_window.set_events(gdk_window.get_events() | Gdk.EventMask.PROPERTY_CHANGE_MASK)
        self.window.present_with_time(GdkX11.x11_get_server_time(gdk_window))
        self.entry.grab_focus_without_selecting()

    def _on_focus_change(self, window, _property):
        if not window.is_active():
            GLib.timeout_add(FOCUS_CHECK_MS, self._close_if_unfocused)

    def _close_if_unfocused(self):
        if not self.window.is_active():
            self.quit()
        return False

    def _build_index(self):
        if self.index is None:
            from . import search

            self.index = search.Index(self.emojis)
        return False

    def _refresh(self):
        query = self.entry.get_text()
        results = None
        if query.strip():
            self._build_index()
            results = self.index.search(query, self.usage)
        if results is None:
            self.grid.show_symbols(store.most_used(self.usage, self.emojis), self.emojis)
        else:
            self.grid.show_symbols([], results)
        self.scroller.get_vadjustment().set_value(0)

    def _name_of(self, symbol):
        names = self.emojis.get(symbol)
        return names[0] if names else ""

    def _show_name(self, symbol):
        self.footer.set_text(self._name_of(symbol) if symbol else "")

    def _on_key(self, _window, event):
        if event.keyval == Gdk.KEY_Escape:
            self.quit()
        elif event.keyval in ENTER_KEYS:
            cell = self.grid.selected_cell()
            if cell:
                self._pick(cell.symbol)
        elif event.keyval in ARROW_KEYS:
            self.grid.move_selection(ARROW_KEYS[event.keyval])
            self._scroll_to_selection()
        else:
            return False
        return True

    def _scroll_to_selection(self):
        cell = self.grid.selected_cell()
        if not cell:
            return
        _, top, _, height = self.grid.rectangle(cell)
        self.scroller.get_vadjustment().clamp_page(0 if cell.row == 0 else top, top + height)

    def _pick(self, symbol):
        self.chosen = symbol, self.grid.toned.get(symbol, symbol)
        self.window.hide()
        self.quit()


def main():
    app = Picker()
    app.run([])
    if app.chosen is None:
        return
    symbol, text = app.chosen
    Gdk.Display.get_default().sync()
    try:
        store.record_use(symbol, time.time())
    except OSError as error:
        print(f"could not save usage: {error}", file=sys.stderr)
    paste.deliver(text, app.target_window)
