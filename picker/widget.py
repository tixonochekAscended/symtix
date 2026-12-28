import bisect
import math

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, Gtk, Pango, PangoCairo  # noqa: E402

from . import layout  # noqa: E402

CELL_PER_POINT = 2.4
FREQUENT_GAP = 7


def is_single_glyph(symbol):
    return len(symbol) == 1 or (
        len(symbol) <= 14
        and any(char in "\ufe0f\u200d\u20e3" or ord(char) >= 0x1F000 for char in symbol)
        and not any(char.isalpha() or char in " ()\n" for char in symbol)
    )


class EmojiGrid(Gtk.DrawingArea):
    def __init__(self, config, width, on_pick, on_select, name_of):
        super().__init__()
        self.on_pick, self.on_select, self.name_of = on_pick, on_select, name_of
        self.emoji_font = self._font(config["emoji_font"], config["emoji_size"])
        self.text_font = self._font(config["text_font"], config["text_size"])
        self.cell_size = round(CELL_PER_POINT * max(config["emoji_size"], config["text_size"]))
        self.columns = max(1, width // self.cell_size)
        self.cells, self.rows, self.frequent_rows, self.selected = [], [], 0, 0
        self.toned = {}
        self._layouts, self._spans = {}, {}
        self.set_has_tooltip(True)
        self.add_events(Gdk.EventMask.BUTTON_RELEASE_MASK)
        self.connect("draw", self._draw)
        self.connect("button-release-event", self._click)
        self.connect("query-tooltip", self._tooltip)

    @staticmethod
    def _font(family, size):
        font = Pango.FontDescription()
        font.set_family(family)
        font.set_size(int(size * Pango.SCALE))
        return font

    def _text_layout(self, symbol):
        if symbol not in self._layouts:
            text = self.toned.get(symbol, symbol)
            text_layout = self.create_pango_layout(text.replace("\n", "↵"))
            text_layout.set_font_description(
                self.emoji_font if is_single_glyph(text) else self.text_font
            )
            self._layouts[symbol] = text_layout
        return self._layouts[symbol]

    def _span_of(self, symbol):
        if symbol not in self._spans:
            if is_single_glyph(self.toned.get(symbol, symbol)):
                self._spans[symbol] = 1
            else:
                width = self._text_layout(symbol).get_pixel_size()[0]
                self._spans[symbol] = max(1, math.ceil((width + 10) / self.cell_size))
        return self._spans[symbol]

    def show_symbols(self, frequent, symbols):
        self.cells, self.frequent_rows = layout.lay_out(
            frequent, symbols, self.columns, self._span_of
        )
        self.rows = [cell.row for cell in self.cells]
        height = self._top_of(self.rows[-1]) + self.cell_size if self.cells else self.cell_size
        self.set_size_request(self.columns * self.cell_size, height)
        self.select(0)

    def _top_of(self, row):
        below_frequent = self.frequent_rows and row >= self.frequent_rows
        return row * self.cell_size + (FREQUENT_GAP if below_frequent else 0)

    def rectangle(self, cell):
        return (cell.column * self.cell_size, self._top_of(cell.row),
                cell.span * self.cell_size, self.cell_size)

    def select(self, index):
        self.selected = index
        self.on_select(self.cells[index].symbol if self.cells else None)
        self.queue_draw()

    def move_selection(self, direction):
        self.select(layout.move(self.cells, self.selected, direction))

    def selected_cell(self):
        return self.cells[self.selected] if self.cells else None

    def _index_at(self, x, y):
        for index, cell in enumerate(self.cells):
            left, top, width, height = self.rectangle(cell)
            if left <= x < left + width and top <= y < top + height:
                return index
        return None

    def _click(self, _widget, event):
        index = self._index_at(event.x, event.y)
        if event.button == 1 and index is not None:
            self.on_pick(self.cells[index].symbol)
        return True

    def _tooltip(self, _widget, x, y, _keyboard, tooltip):
        index = self._index_at(x, y)
        if index is None:
            return False
        area = Gdk.Rectangle()
        area.x, area.y, area.width, area.height = self.rectangle(self.cells[index])
        tooltip.set_tip_area(area)
        tooltip.set_text(self.name_of(self.cells[index].symbol))
        return True

    def _theme_color(self, name, fallback):
        found, color = self.get_style_context().lookup_color(name)
        if not found:
            color = Gdk.RGBA()
            color.parse(fallback)
        return color

    def _draw(self, _widget, context):
        text_color = self._theme_color("theme_text_color", "#202020")
        accent = self._theme_color("theme_selected_bg_color", "#35a854")
        width_in_pixels = self.columns * self.cell_size
        if not self.cells:
            message = self.create_pango_layout("No matches")
            message.set_font_description(self.text_font)
            context.set_source_rgba(text_color.red, text_color.green, text_color.blue, 0.6)
            context.move_to((width_in_pixels - message.get_pixel_size()[0]) / 2, 20)
            PangoCairo.show_layout(context, message)
            return
        _, clip_top, _, clip_bottom = context.clip_extents()
        first = bisect.bisect_left(self.rows, int((clip_top - FREQUENT_GAP) // self.cell_size))
        last = bisect.bisect_right(self.rows, int(clip_bottom // self.cell_size))
        for index in range(first, last):
            self._draw_cell(context, index, text_color, accent)
        if self.frequent_rows:
            context.set_source_rgba(text_color.red, text_color.green, text_color.blue, 0.25)
            line_top = self.frequent_rows * self.cell_size + FREQUENT_GAP // 2
            context.rectangle(4, line_top, width_in_pixels - 8, 1)
            context.fill()

    def _draw_cell(self, context, index, text_color, accent):
        cell = self.cells[index]
        x, y, width, height = self.rectangle(cell)
        if index == self.selected:
            context.set_source_rgba(accent.red, accent.green, accent.blue, 0.45)
            context.rectangle(x + 1, y + 1, width - 2, height - 2)
            context.fill()
        text_layout = self._text_layout(cell.symbol)
        if cell.span == self.columns:
            text_layout.set_width((width - 8) * Pango.SCALE)
            text_layout.set_ellipsize(Pango.EllipsizeMode.END)
        text_width, text_height = text_layout.get_pixel_size()
        Gdk.cairo_set_source_rgba(context, text_color)
        context.move_to(x + (width - text_width) / 2, y + (height - text_height) / 2)
        PangoCairo.show_layout(context, text_layout)
