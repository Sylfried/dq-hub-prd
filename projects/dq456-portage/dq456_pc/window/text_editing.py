"""Texts changed where they show (the Dragon Warrior port's edit mode, the same way): F4 switches the edit mode, without a notice; on, a click on a line of the Esc menu, or on the
screen while the game shows a message, opens that text in the language shown (Enter keeps it, Shift + Enter makes a new line, Esc leaves it as it was). A line of the menu is written in the language's
file, in each of the three games' where it read the same (language.set_text). A message is written in the hub's language pack of the game (translation/packs/mobile/<game>/<code>.json: within the hub only);
the patch is then made again in the background and the game shows it at the next message. The languages of the published game (English, Japanese, Korean, Chinese) are the files' own: their messages
are not changed here."""
import os, subprocess, sys

import pyglet

from dq456_pc import games as GM
from dq456_pc import language as LG
from dq456_pc import paths as CH
from dq456_pc.debug.catalog import mpt_entries
from dq456_pc.debug.texts import DQ4_GLYPHS, file_first
from dq456_pc.language import tr
from dq456_pc.menus import hud_mobile as HM

MARGIN = 40.0


class TextEdit:
    """A text being changed: the letters typed go in at `place`; `save(text)` keeps it, `leave()` is called once it is over."""

    def __init__(self, text, save, leave=lambda: None):
        self.text, self.save, self.leave = text or '', save, leave
        self.place = len(self.text); self.problem = None

    def type(self, letters):
        self.put(''.join(c for c in letters if c >= ' '))

    def put(self, letters):
        self.text = self.text[:self.place] + letters + self.text[self.place:]; self.place += len(letters)

    def key(self, symbol):
        K = pyglet.window.key; t, c = self.text, self.place
        if symbol == K.BACKSPACE and c: self.text, self.place = t[:c - 1] + t[c:], c - 1
        elif symbol == K.DELETE: self.text = t[:c] + t[c + 1:]
        elif symbol == K.LEFT: self.place = max(0, c - 1)
        elif symbol == K.RIGHT: self.place = min(len(t), c + 1)
        elif symbol == K.HOME: self.place = t.rfind('\n', 0, c) + 1
        elif symbol == K.END: self.place = len(t) if t.find('\n', c) < 0 else t.find('\n', c)


class LastMessage:
    """Told of each message shown (core/history.py observers): its number, for the edit mode."""
    number = None
    def message(self, mid):
        if isinstance(mid, int): self.number = mid
    def battle(self, report, engine=None): pass


def message_file(number): return 'msg/en/b%07d.mpt' % (number // 1000 * 1000)


def message_key(number, data):
    """A message's key in the packs: its file, its place in it (`data`: that file; it begins at its first number)."""
    return 'b%07d#%d' % (number // 1000 * 1000, number - file_first(data))


class TextEditingMixin:
    edit_mode = False; text_edit = None

    def _text_editing_setup(self):
        self.last_message = LastMessage(); self.history.observers.append(self.last_message)

    # --- the keys, the mouse ---
    def edit_key(self, symbol, modifiers):
        """F4 (Alt + F4 closes the window), or a key while a text is being changed. -> True when it was the edit mode's."""
        K = pyglet.window.key; e = self.text_edit
        if e is None:
            if symbol != K.F4 or modifiers & K.MOD_ALT or getattr(self, 'debug', None) is not None: return False          # (the debug mode has its own F4)
            self.edit_mode = not self.edit_mode; return True
        if symbol == K.ESCAPE: self._edit_end()
        elif symbol in (K.RETURN, K.ENTER) and modifiers & K.MOD_SHIFT: e.put('\n')
        elif symbol in (K.RETURN, K.ENTER):
            try: problem = e.save(e.text)
            except Exception as ex: problem = repr(ex)
            e.problem = problem                                     # (shown in the window, which stays)
            if not problem: self._edit_end()
        else: e.key(symbol)
        return True

    def _edit_end(self):
        e, self.text_edit = self.text_edit, None
        e.leave()

    def edit_press(self, x, y):
        """A left click in the edit mode. -> True when it was the edit mode's."""
        if self.text_edit is not None: return True
        if not self.edit_mode: return False
        if self.pause.opened:
            key = self.pause.label_at(x, y)
            if key is None: return False
            self.text_edit = TextEdit(tr(key), lambda text: self._save_label(key, text)); return True
        if not self.engine.msg_visible: return False
        number = self.last_message.number
        if number is None or CH.FOLDERS.hub is None or CH.FOLDERS.is_published(self.game_language): return False
        data = self._message_data(number)
        if not data or file_first(data) is None: return False
        key = message_key(number, data)
        self.pause.open_menu(); self.text_edit = TextEdit(self._message_text(key, data), lambda text: self._save_message(key, text), self.pause.close_all); return True

    # --- the texts ---
    def _save_label(self, key, text):
        problem = LG.set_text(key, text)
        if problem is None and CH.FOLDERS.hub is not None:          # (the hub's packs of the games made again from the port's files)
            subprocess.Popen([sys.executable, '-m', 'translation.legacy', 'import'], cwd=CH.FOLDERS.hub, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        return problem

    def _pack(self):
        """(the hub's language pack of the game, its file)."""
        hub = CH.FOLDERS.hub
        if hub not in sys.path: sys.path.append(hub)
        from translation.pack import Pack
        path = os.path.join(hub, 'translation', 'packs', 'mobile', GM.profile().key, self.game_language + '.json')
        return Pack.load(path), path

    def _message_data(self, number):
        """The message's file, as the language played has it."""
        name = message_file(number); files = getattr(self.args, 'files', None)
        return (files.assets.get(name) if files is not None else None) or self.engine.core.fs.open(name)

    def _message_text(self, key, data):
        """The message as it is translated: the pack's own text, otherwise the one played."""
        try: entry = self._pack()[0].texts.get(key)
        except Exception: entry = None
        if isinstance(entry, str): return entry
        if isinstance(entry, dict) and 'text' in entry: return entry['text']
        text = mpt_entries(data).get(int(key.split('#')[1]), '')
        return text.translate({ord(v): chr(k) for k, v in DQ4_GLYPHS.items()}) if GM.profile().key == 'dq4' else text

    def _save_message(self, key, text):
        pack, path = self._pack(); before = pack.texts.get(key)
        pack.set(key, {**({'note': before['note']} if isinstance(before, dict) and 'note' in before else {}), 'text': text})
        problems = pack.validate()
        if problems: return problems[0]
        pack.save(path); self._language_again = True          # (the patch made again, then given to the engine: switch_language)

    # --- the window ---
    def draw_text_edit(self):
        e = self.text_edit
        if e is None: return
        k = max(0.75, self.height / 900.0); W, H = self.width, self.height; size = 18 * k; line = 30 * k
        w = min(W - 2 * MARGIN * k, 900 * k); inner = w - 60 * k
        shown = e.text[:e.place] + '_' + e.text[e.place:]
        lines = [l for part in shown.split('\n') for l in (LG.wrap(part, inner, lambda t: self.pause._label(t, size, translate=False).content_width) or [''])]
        h = (len(lines) + 3) * line + 40 * k; x, y = (W - w) / 2, max(0.0, (H - h) / 2)
        veil = pyglet.shapes.Rectangle(0, 0, W, H, color=(0, 0, 0)); veil.opacity = 120; veil.draw()
        HM.border(x, y, w, h, k, background=(0, 0, 0), opacity=0.92)
        def put(text, top, color=(255, 255, 255, 255), s=size, center=False):
            label = self.pause._label(text, s, color, translate=False); label.x = x + (w - label.content_width) / 2 if center else x + 30 * k; label.y = y + h - top; label.draw()
        put(tr('edit.title'), 20 * k + line, (255, 235, 4, 255), center=True)
        for i, t in enumerate(lines): put(t, 20 * k + (i + 2.3) * line)
        put(tr('edit.failed') if e.problem else tr('edit.help'), h - 24 * k, (255, 120, 110, 255) if e.problem else (170, 170, 170, 255), 14 * k, center=True)
