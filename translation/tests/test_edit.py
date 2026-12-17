"""The edit mode's writers (hub/server.py edit_text): a port's language file written back as its port writes it, a label
changed there; the hub's English (the source of its packs) changed; the game's texts offered only where a pack is."""
import json, shutil, tempfile, unittest
from pathlib import Path

from hub import gallery, library, ports

ROOT = Path(__file__).resolve().parents[2]


class EditTest(unittest.TestCase):
    def test_port_files_written_as_the_ports_write_them(self):
        for path in (ROOT / "projects" / "dq456-portage" / "dq456_pc" / "languages" / "dq4" / "fr-fr.json",
                     ROOT / "projects" / "dw-nes-portage" / "languages" / "fr-fr.json"):
            text = path.read_text("utf-8")
            self.assertEqual(ports._dumps(json.loads(text)), text)

    def test_a_label_and_the_hubs_english(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "languages"
            shutil.copytree(ROOT / "projects" / "dw-nes-portage" / "languages", folder)
            real = ports._port
            ports._port = lambda game: ("dw", None, None, folder)
            try:
                ports.set_label("nes/dq1", "fr-fr", "menu.title", "Menu !")
                self.assertEqual(ports.edit_labels("nes/dq1", "fr-fr")["menu.title"], "Menu !")
                with self.assertRaises(KeyError):
                    ports.set_label("nes/dq1", "fr-fr", "no.such.key", "x")
            finally:
                ports._port = real
            packs = Path(tmp) / "packs"
            shutil.copytree(library.PACKS / "hub" / "ui", packs / "hub" / "ui")
            real_packs, library.PACKS = library.PACKS, packs
            try:
                library.set_ui_source_text("cancel", "Never mind")
                self.assertEqual(library.ui_texts("en-us")["cancel"], "Never mind")
                with self.assertRaises(ValueError):
                    library.set_ui_source_text("cancel", " ")
            finally:
                library.PACKS = real_packs

    def test_no_game_texts_in_english(self):
        self.assertEqual(gallery.edit_texts("nes", "dq1", "en-us"), {})          # (the ROM's own English: not a pack's)


if __name__ == "__main__":
    unittest.main()
