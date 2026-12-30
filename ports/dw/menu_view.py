"""Drawing of the port's menu in the game's own style: black windows framed with the game's border tiles, white text in the
game's font (ports/dw/font.py), the ▶ cursor, the page's title in the top border (as the game's NAME and COMMAND windows).

The menu is drawn in a canvas of "game pixels" (8 per letter), shown at a whole scale with no smoothing, like the game's picture.
Over the menu: the page window, then the slot's picture (savestates), then a window with the help line (none on a new game's
pages); a list opened over the page (an option's values, a slot's actions, Yes / No) is a window drawn over the page window, as
the game opens its windows over one another. A section's title is drawn in dull gold, a line that cannot be used now in gray. In game: a short message (toast) in a small
window at the top left; a timed adventure's timer (speedrun.py) in one at the top right, in gold once the run is over.
"""

import math
import time

import numpy as np
import pyglet
from pyglet import gl

from . import game, wide
from .core.ppu import NES_COLOURS
from .font import Font
from .language import text as _text, tr, words

WHITE = (*NES_COLOURS[0x30], 255)
GRAY = (128, 128, 128, 255)               # a line that cannot be used now
HEADING = (146, 140, 112, 255)            # a section's title (the dq456 port's colour)
BLACK = (0, 0, 0, 255)
VEIL = (0, 0, 0, 110)
TOAST_SECONDS = 2.0
PAGE_COLUMNS = 44                         # every page window this wide at least (the same from one page to the next)
TIMER_COLUMNS = 10                        # the speedrun's timer: 10:00:00.0
MOMENT_SECONDS, MOMENT_COLUMNS = 8.0, 28  # a key moment reached, under the timer: how long, its lines' length


def _wrap(text, width, separator=" "):
    """Lines of at most `width` letters. The help's parts (separated by three spaces) are kept whole when they fit."""
    if separator == " " and "   " in text:
        lines = []
        for part in _wrap(text, width, "   "):
            lines += _wrap(part, width) if len(part) > width else [part]
        return lines
    lines, line = [], ""
    for word in words(text) if separator == " " else text.split(separator):
        candidate = f"{line}{separator}{word}" if line else word
        if len(candidate) <= width or not line:
            line = candidate
        else:
            lines.append(line)
            line = word
    return lines + [line] if line else lines


class Canvas:
    """RGBA picture in game pixels, transparent where nothing is drawn."""

    def __init__(self, font, columns, rows):
        self.font = font
        self.pixels = np.zeros((rows * 8, columns * 8, 4), dtype=np.uint8)
        self.columns, self.rows = columns, rows

    def tile(self, column, row, index):
        y, x = row * 8, column * 8
        self.pixels[y:y + 8, x:x + 8][self.font.tiles[index]] = WHITE

    def window(self, column, row, width, height, title=None):
        """A game window: black, framed by the border tiles, `title` in its top border."""
        frame = game.FRAME
        self.pixels[row * 8:(row + height) * 8, column * 8:(column + width) * 8] = BLACK
        right, bottom = column + width - 1, row + height - 1
        for c in range(column + 1, right):
            self.tile(c, row, frame["top"])
            self.tile(c, bottom, frame["bottom"])
        for r in range(row + 1, bottom):
            self.tile(column, r, frame["left"])
            self.tile(right, r, frame["right"])
        self.tile(column, row, frame["top_left"])
        self.tile(right, row, frame["top_right"])
        self.tile(column, bottom, frame["bottom_left"])
        self.tile(right, bottom, frame["bottom_right"])
        if title:
            title = Font.prepare(title)[:width - 4]
            start = column + (width - len(title)) // 2
            self.pixels[row * 8:row * 8 + 8, (start - 1) * 8 + 4:(start + len(title)) * 8 + 4] = BLACK
            self.text(start, row, title)

    def text(self, column, row, text, colour=WHITE):
        self.font.draw(self.pixels, column * 8, row * 8, text, colour)

    def picture(self, column, row, rgb):
        h, w = rgb.shape[:2]
        y, x = row * 8, column * 8
        self.pixels[y:y + h, x:x + w, :3] = rgb
        self.pixels[y:y + h, x:x + w, 3] = 255


class MenuView:
    def __init__(self, window, tiles, extra=None):
        """`tiles`: the game's CHR bank of the font (256 decoded tiles); `extra`: more characters (font.Font): the Japanese
        version's kana, its menus in Japanese (the others drawn by the Misaki font)."""
        self.window = window
        self.font = Font(tiles, game.FONT, extra, japanese=extra is not None)
        self.sprite = self.texture = None
        self.veil = None
        self.rects = []                 # (x, y, w, h, where, index) of the lines in window coordinates, for the mouse ("page", "list")
        self.list_rect = None           # (x, y, w, h) of the list open over the page
        self.toast_text, self.toast_until = "", 0.0
        self.toast_sprite = None
        self.toast_in_menu = False
        self.timer = None               # (text, done, scale, sprite, texture) of the speedrun's timer drawn
        self.moment_lines, self.moment_until, self.moment_drawn = [], 0.0, None    # a key moment reached: its lines, until when, (scale, sprite, texture) drawn

    # --- layout ---

    def _scale(self):
        """The game's own pixel, whole: the menu's letters the size of the game's ("the same size as
        everywhere else"); a page longer than the screen scrolls."""
        w, h = self.window.width, self.window.height
        return max(1, int(wide.layout(w, h, self.window.settings["display"])[0] + 1e-6))

    @staticmethod
    def _sprite(canvas, x, y, scale):
        rows, cols = canvas.pixels.shape[:2]
        image = pyglet.image.ImageData(cols, rows, "RGBA", canvas.pixels.tobytes(), pitch=-cols * 4)
        texture = pyglet.image.Texture.create(cols, rows, min_filter=gl.GL_NEAREST, mag_filter=gl.GL_NEAREST)
        texture.blit_into(image, 0, 0, 0)
        sprite = pyglet.sprite.Sprite(texture, x=x, y=y)
        sprite.scale = scale
        return sprite, texture

    # --- the menu ---

    def refresh(self, menu, thumbnail=None, prompt=None, hint=None):
        """Draw the current page (after any change), and the list open over it. `thumbnail`: RGB array of the selected slot, or
        None; `prompt`: a line that replaces the help (waiting for a key); `hint`: the help of the line under the pointer (a grayed
        line's)."""
        w, h = self.window.width, self.window.height
        k = self._scale()
        columns, rows = w // (8 * k), h // (8 * k)
        page = menu.page
        labels = [Font.prepare(item.text()) for item in page.items]
        values = [Font.prepare(item.value()) for item in page.items]
        title = Font.prepare(_text(page.title))

        # The same windows from one page to the next (windows changing size, lines hidden): the page window
        # at the top, as wide as every page (wider only for a page that needs it, whatever value its lines take), its lines one
        # line apart as the game's windows (a longer page scrolls with the cursor); the help window at the bottom, as high as the
        # page's longest help (its note, the help of any of its lines, the keys).
        def longest(item, value):
            shown = [value] + ([Font.prepare(item.value_name(v)) for v in item.values] if item.kind == "choice" else [])
            return max(len(v) for v in shown)
        inner = max([len(label) + (longest(item, value) + 2 if longest(item, value) else 0)
                     for item, label, value in zip(page.items, labels, values)] + [len(title) + 2])
        n = len(page.items)
        free_rows, free_columns = rows - 2, columns - 2           # a line and a column of margin all around (accents of the title)
        full = getattr(menu, "full", False)                      # (a new game's pages: on the whole screen, the game hidden)
        width = free_columns if full else min(free_columns, max(inner + 4, PAGE_COLUMNS))  # border, cursor, text, border
        popup = menu.popup
        # No help window (not anywhere); only the line that waits for a key (the controls), in its place, or
        # the first page's recap of the adventure's rules
        help_w = width
        note = tr(prompt) if prompt else getattr(page, "recap", "")
        help_lines = _wrap(Font.prepare(note), help_w - 2) if note else []
        spacing, main_h = 2, 2 * n + 3
        help_spacing = 2                                          # (one line apart too: room for the accents of capitals)
        help_h = help_spacing * (len(help_lines) - 1) + 3 if help_lines else 0
        top, bottom = 1, 1 + free_rows - help_h                   # (the page window between them)
        # the slot's picture: beside the list, halved there, under it, halved there, or left out
        thumb, thumb_w, thumb_h, beside = None, 0, 0, False
        for picture, side in ((thumbnail, True), (thumbnail[::2, ::2], True), (thumbnail, False), (thumbnail[::2, ::2], False)) if thumbnail is not None else ():
            tw, th = math.ceil(picture.shape[1] / 8) + 2, math.ceil(picture.shape[0] / 8) + 2
            if (width + 1 + tw <= free_columns and th <= bottom - top) if side else main_h + th <= bottom - top:
                thumb, thumb_w, thumb_h, beside = picture, tw, th, side
                break
        # A page longer than the room (the achievements, a list of names): the lines around the cursor; a page's last lines kept
        # in sight at its bottom (`footer`: a new game's Confirm and Back), the others scrolling above them.
        footer = getattr(page, "footer", 0)
        body, first, limit = n - footer, 0, n - footer
        footer_lines = footer - sum(1 for item in page.items[body:] if getattr(item, "side", None) == "left")   # (Back and Confirm:
        room_rows = bottom - top - (thumb_h if thumb is not None and not beside else 0)                             # one line)
        main_h = 2 * (body + footer_lines) + 3
        if main_h > room_rows:
            fits = max(1, (room_rows - 3) // 2 - footer_lines)
            if page.cursor < body:
                page.top = max(0, min(getattr(page, "top", 0), page.cursor, body - fits))
                if page.cursor >= page.top + fits:
                    page.top = page.cursor - fits + 1
            page.top = max(0, min(getattr(page, "top", 0), body - fits))
            first, limit = page.top, fits
            main_h = 2 * (fits + footer_lines) + 3
        page.fits, page.body = (limit if main_h <= room_rows and limit < body else None), body     # (the wheel: Menu.scroll)
        if full:
            main_h = room_rows                                    # (down to the bottom)
        block_w = width + 1 + thumb_w if thumb is not None and beside else width

        canvas = Canvas(self.font, columns, rows)
        block_left = 1 + (free_columns - max(block_w, help_w)) // 2
        left = block_left
        canvas.window(left, top, width, main_h, title)
        item_rows, item_cols = [], {}
        space = width - 4
        for index, (item, label, value) in enumerate(zip(page.items, labels, values)):
            if index < body and not first <= index < first + limit:
                item_rows.append(None)
                continue
            side = getattr(item, "side", None)                   # (a new game's Back and Confirm: on the last line, at its left
            row = (top + 2 + (index - first) * spacing if index < body else                  # and right)
                   top + main_h - 3 if side else
                   top + main_h - 3 - (n - 1 - index) * spacing if full else           # (at the bottom of a whole screen)
                   top + 2 + (min(limit, body - first) + index - body) * spacing)
            item_rows.append(row)
            colour = HEADING if item.kind == "header" else GRAY if item.inactive() else WHITE
            if side:
                column = left + 2 if side == "left" else left + width - 2 - len(label)
                item_cols[index] = (column - 1, len(label) + 2)
                if index == page.cursor:
                    canvas.tile(column - 1, row, game.FONT["▶"])
                canvas.text(column, row, label, colour)
                continue
            if index == page.cursor and item.selectable():
                canvas.tile(left + 1, row, game.FONT["▶"])
            if value:
                value = value[:max(0, space - 2)]
                canvas.text(left + width - 2 - len(value), row, value, colour)
                label = label[:max(0, space - len(value) - 1)]
            canvas.text(left + 2, row, label[:space], colour)
        if first or first + limit < body:                        # (more lines than the room: a scrollbar beside them, its thumb
            x, y0 = (left + width - 2) * 8 + 3, (top + 2) * 8     # what is in sight; the game's white on gray)
            y1 = (top + 2 + (limit - 1) * spacing) * 8 + 8
            canvas.pixels[y0:y1, x + 1:x + 3] = GRAY
            t0, t1 = y0 + (y1 - y0) * first // body, y0 + (y1 - y0) * (first + limit) // body
            canvas.pixels[t0:max(t1, t0 + 4), x:x + 4] = WHITE
        if thumb is not None:
            if beside:
                thumb_left, thumb_top = left + width + 1, top
            else:
                thumb_left, thumb_top = left + (width - thumb_w) // 2, top + main_h
            canvas.window(thumb_left, thumb_top, thumb_w, thumb_h)
            canvas.picture(thumb_left + 1, thumb_top + 1, thumb)
        below = bottom
        if help_lines:
            canvas.window(block_left, below, help_w, help_h)
        for i, line in enumerate(help_lines):
            canvas.text(block_left + 1 + (help_w - 2 - len(line)) // 2, below + 1 + i * help_spacing, line)

        # The list over the page: beside the line it belongs to (to its right, else over the page's right part), as high as it fits.
        list_rows = []
        if popup:
            texts = [Font.prepare(t) for t in popup.texts()]
            list_title = Font.prepare(_text(popup.title))
            list_w = min(columns - 2, max([len(t) for t in texts] + [len(list_title) + 2]) + 4)
            list_spacing = 2 if 2 * len(texts) + 3 <= free_rows else 1
            list_h = min(free_rows, 2 + (2 * len(texts) + 1 if list_spacing == 2 else len(texts) + 2))
            anchor = item_rows[page.cursor] if item_rows and item_rows[page.cursor] is not None else top
            list_left = left + width if left + width + list_w <= columns - 1 else max(1, columns - 1 - list_w)     # (the values in sight)
            bottom = below if list_h <= below - 1 else rows - 1   # (above the help window when it fits)
            list_top = max(1, min(anchor - 2, bottom - list_h))
            canvas.window(list_left, list_top, list_w, list_h, list_title)
            fits = max(1, (list_h - 4) // list_spacing + 1)              # (a long list: the entries around the cursor)
            popup.top = max(0, min(getattr(popup, "top", 0), popup.cursor, len(texts) - fits))
            if popup.cursor >= popup.top + fits:
                popup.top = popup.cursor - fits + 1
            for i, text in enumerate(texts):
                if i < popup.top:
                    list_rows.append(None)
                    continue
                row = list_top + 2 + (i - popup.top) * list_spacing
                if row >= list_top + list_h - 1:
                    break
                list_rows.append(row)
                if i == popup.cursor:
                    canvas.tile(list_left + 1, row, game.FONT["▶"])
                canvas.text(list_left + 2, row, text[:list_w - 4])

        # A text being changed (the edit mode): over everything, its lines as typed (a word longer than the window cut), the
        # cursor "_" where the letters go, the help under them.
        edit = menu.edit
        if edit:
            edit_w = max(16, min(columns - 2, 44))
            shown = Font.prepare(edit.text[:edit.cursor] + "_" + edit.text[edit.cursor:])
            lines = []
            for part in shown.split("\n"):
                for line in _wrap(part, edit_w - 4) or [""]:
                    lines += [line[i:i + edit_w - 4] for i in range(0, max(1, len(line)), edit_w - 4)]
            help_lines = _wrap(Font.prepare(tr("edit.help")), edit_w - 4)
            room = max(1, free_rows - len(help_lines) - 5)
            at = next(i for i, line in enumerate(lines) if "_" in line) if any("_" in line for line in lines) else 0
            start = max(0, min(at - room // 2, len(lines) - room))
            lines = lines[start:start + room]
            edit_h = len(lines) + len(help_lines) + 5
            edit_left, edit_top = 1 + (free_columns - edit_w) // 2, 1 + (free_rows - edit_h) // 2
            canvas.window(edit_left, edit_top, edit_w, edit_h, Font.prepare(_text(edit.title)))
            for i, line in enumerate(lines):
                canvas.text(edit_left + 2, edit_top + 2 + i, line)
            for i, line in enumerate(help_lines):
                canvas.text(edit_left + 2, edit_top + 3 + len(lines) + i, line, GRAY)

        ox, oy = (w - columns * 8 * k) // 2, (h - rows * 8 * k) // 2
        self.sprite, self.texture = self._sprite(canvas, ox, oy, k)
        self.veil = pyglet.shapes.Rectangle(0, 0, w, h, color=BLACK if full else VEIL)
        self.rects, self.list_rect = [], None

        def rect(column, row, cells, height_cells):         # (window coordinates, rows from the bottom)
            return ox + column * 8 * k, oy + (rows * 8 - (row + height_cells) * 8) * k, cells * 8 * k, height_cells * 8 * k
        line_h = spacing * 8 * k
        for index, row in enumerate(item_rows):
            if row is None:
                continue
            centre = oy + (rows * 8 - row * 8 - 4) * k
            column, cells = item_cols.get(index, (left, width))
            self.rects.append((ox + column * 8 * k, centre - line_h / 2, cells * 8 * k, line_h, "page", index))
        if popup:
            self.list_rect = rect(list_left, list_top, list_w, list_h)
            for index, row in enumerate(list_rows):
                if row is None:
                    continue
                centre = oy + (rows * 8 - row * 8 - 4) * k
                height = list_spacing * 8 * k
                self.rects.insert(0, (ox + list_left * 8 * k, centre - height / 2, list_w * 8 * k, height, "list", index))

    def at(self, x, y):
        """What is under the window point (x, y): ("list", index), ("page", index), ("outside", None) beside an open list, or None."""
        for rx, ry, rw, rh, where, index in self.rects:
            if rx <= x < rx + rw and ry <= y < ry + rh and (where == "list" or self.list_rect is None):
                return where, index
        if self.list_rect is not None:
            rx, ry, rw, rh = self.list_rect
            return None if rx <= x < rx + rw and ry <= y < ry + rh else ("outside", None)
        return None

    def draw(self):
        if self.sprite:
            self.veil.draw()
            self.sprite.draw()

    # --- messages ---

    def toast(self, text):
        self.toast_text, self.toast_until = text, time.monotonic() + TOAST_SECONDS
        self.toast_sprite = None

    def draw_toast(self, in_menu=False):
        """In game: a small window at the top left. Over the menu: at the bottom, over the help window."""
        if not self.toast_text or time.monotonic() > self.toast_until:
            return
        if self.toast_sprite is None or self.toast_in_menu != in_menu:
            k = self._scale()
            text = Font.prepare(self.toast_text)
            canvas = Canvas(self.font, len(text) + 2, 3)
            canvas.window(0, 0, len(text) + 2, 3)
            canvas.text(1, 1, text)
            width = (len(text) + 2) * 8 * k
            if in_menu:
                x, y = (self.window.width - width) // 2, 8 * k
            else:
                x, y = 8 * k, self.window.height - 4 * 8 * k
            self.toast_sprite, self.toast_texture = self._sprite(canvas, x, y, k)
            self.toast_in_menu = in_menu
        self.toast_sprite.draw()

    def draw_timer(self, text, done, left=None, top=None):
        """The speedrun's timer, at the top left of the game's picture (`left`, `top`: its corner in the window), its window as wide as the longest time: it does not move as it grows."""
        k = self._scale()
        if self.timer is None or self.timer[:3] != (text, done, k):
            canvas = Canvas(self.font, TIMER_COLUMNS + 2, 3)
            canvas.window(0, 0, TIMER_COLUMNS + 2, 3)
            canvas.text(1 + TIMER_COLUMNS - len(text), 1, text, HEADING if done else WHITE)
            if self.timer is not None and self.timer[2] == k:          # (the same texture, its picture replaced)
                sprite, texture = self.timer[3:]
                rows, cols = canvas.pixels.shape[:2]
                texture.blit_into(pyglet.image.ImageData(cols, rows, "RGBA", canvas.pixels.tobytes(), pitch=-cols * 4), 0, 0, 0)
            else:
                sprite, texture = self._sprite(canvas, 0, 0, k)
            self.timer = (text, done, k, sprite, texture)
        sprite = self.timer[3]
        sprite.x = (left if left is not None else 0) + 8 * k
        sprite.y = (top if top is not None else self.window.height) - 4 * 8 * k
        sprite.draw()
        if time.monotonic() < self.moment_until:
            lines = self.moment_lines
            if self.moment_drawn is None or self.moment_drawn[0] != k:
                width = max(map(len, lines)) + 2
                canvas = Canvas(self.font, width, len(lines) + 2)
                canvas.window(0, 0, width, len(lines) + 2)
                for row, line in enumerate(lines, 1):
                    canvas.text(1, row, line, HEADING if row == len(lines) else WHITE)
                self.moment_drawn = (k, *self._sprite(canvas, 0, 0, k))
            self.moment_drawn[1].x, self.moment_drawn[1].y = sprite.x, sprite.y - (len(lines) + 2) * 8 * k
            self.moment_drawn[1].draw()

    def moment(self, name, times):
        """A key moment of the speedrun reached: its name, its times, under the timer for a while."""
        self.moment_lines = _wrap(Font.prepare(name), MOMENT_COLUMNS) + [times]
        self.moment_until, self.moment_drawn = time.monotonic() + MOMENT_SECONDS, None

    def reset_layout(self):
        self.toast_sprite = None
        self.timer = None
