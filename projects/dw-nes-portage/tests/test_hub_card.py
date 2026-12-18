"""An achievement's card in the hub's look (dw_pc/hub_card.py): its colours from the hub's settings, where it sends the player."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dw_pc import hub_card  # noqa: E402


class HubCardTest(unittest.TestCase):
    def test_the_hubs_colours(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "hub.json"
            with mock.patch.object(hub_card, "HUB_SETTINGS", path):
                self.assertEqual(hub_card.theme(), hub_card.BASE, "no hub settings: the hub's own by default")
                path.write_text(json.dumps({"mode": "clair", "accent": "cobalt"}))
                c = hub_card.theme()
                self.assertEqual((c["surface"], c["accent"]), ((0xFB, 0xFC, 0xFE), (0x3B, 0x5B, 0xDB)))          # (light: its background mixed with white; the light mode's cobalt)
                path.write_text(json.dumps({"mode": "sombre", "ground": "nuit", "accent": "emeraude", "contrast": True}))
                c = hub_card.theme()
                self.assertEqual((c["surface"], c["line"], c["accent"]), ((0x17, 0x1C, 0x2B), (0xA8, 0xA8, 0xA8), (0x2F, 0xBF, 0x7A)))
                path.write_text(json.dumps({"mode": "sombre", "ground": "royal", "accent": "soleil", "corners": "bulle", "theme": "bleu-royal"}))
                c = hub_card.theme()                                   # (a theme's elements, each as the settings keep it)
                self.assertEqual((c["surface"], c["line"], c["radius"]), ((0x16, 0x22, 0x8A), (0xEE, 0xF1, 0xFF), 12))
                with mock.patch.object(hub_card, "_pc_mode", lambda: "clair"):
                    path.write_text(json.dumps({"mode": "systeme", "accent": "cobalt"}))
                    self.assertEqual(hub_card.theme()["accent"], (0x3B, 0x5B, 0xDB), "the PC's mode: its own")
                with mock.patch.object(hub_card, "THEME_CSS", Path(folder) / "none.css"):
                    self.assertEqual(hub_card.theme(), hub_card.BASE, "no theme file: the hub's colours as they are by default")

    def test_the_cards_turned_off_in_the_hub(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "hub.json"
            with mock.patch.object(hub_card, "HUB_SETTINGS", path):
                self.assertTrue(hub_card.shown(), "on by default")
                path.write_text(json.dumps({"achievement_cards": False}))
                self.assertFalse(hub_card.shown())

    def test_its_font_where_the_system_files_it(self):
        """FreeType names Barlow's semibold as a family of its own; DirectWrite (Windows) as a weight of Barlow; else the default
        font, never a crash (Windows found no "Barlow SemiBold")."""
        for families, semibold in (({"Barlow", "Barlow SemiBold"}, ("Barlow SemiBold", "normal")), ({"Barlow"}, ("Barlow", "semibold")),
                                   (set(), (None, "bold"))):
            pyglet = mock.MagicMock()
            pyglet.font.have_font.side_effect = lambda name, families=families: name in families
            with mock.patch.object(hub_card, "_fonts", []), mock.patch.object(hub_card, "pyglet", pyglet):
                self.assertEqual(hub_card._load_fonts()["semibold"], semibold)

    def test_no_points_in_the_published_edition(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(hub_card, "ROOT", Path(folder)):
            self.assertTrue(hub_card.scored(), "no edition file: the development one")
            (Path(folder) / "edition.json").write_text('{"edition": "prd"}', "utf-8")
            self.assertFalse(hub_card.scored())

    def test_its_fonts_and_where_it_leads(self):
        self.assertEqual(sorted(f.name for f in hub_card.FONTS.glob("Barlow-*.ttf")), ["Barlow-Regular.ttf", "Barlow-SemiBold.ttf"])
        self.assertTrue((hub_card.FONTS / "OFL.txt").is_file(), "the font's licence with it")
        self.assertEqual(hub_card.hub_target("famicom/dq1"), "#/library/famicom/dq1/achievements")
        with mock.patch.dict("os.environ", {}, clear=True), mock.patch.object(hub_card, "raise_hub") as raised:
            hub_card.open_hub("nes/dq1")                                  # (not launched by the hub: no address to call)
            raised.assert_called_once()


class ChimeTest(unittest.TestCase):
    def test_two_chimes_mixed_into_the_game(self):
        from dw_pc import sound
        full, plain = sound.chime(True), sound.chime(False)
        self.assertTrue(0 < abs(full).max() < 0.1 and 0 < abs(plain).max() < 0.1, "soft beside the game's sound")
        self.assertFalse(len(full) == len(plain) and (full == plain).all())
        out = sound.Output.__new__(sound.Output)                       # (no sound card: the mixing alone)
        out.extra, out.volume, pushed = full, 1.0, []
        out.stretcher = lambda samples, factor: samples
        out.ring = type("R", (), {"push": lambda self, x: pushed.append(x)})()
        import numpy as np
        while out.extra is not None:
            out.push(np.zeros(800))
        self.assertEqual(sum(len(x) for x in pushed), -(-len(full) // 800) * 800)


if __name__ == "__main__":
    unittest.main()
