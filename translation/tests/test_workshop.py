"""The workshop and the hub (server, phone steps, tasks, ports' settings), on made-up data (no game file, no phone)."""
import json, os, re, tempfile, threading, time, unittest, urllib.request
from unittest import mock
from pathlib import Path
from types import SimpleNamespace

from hub import phone as hub_phone
from translation import pack, sources, workshop
from translation.pack import Pack, content, pack_path


class Made(unittest.TestCase):
    """A made-up cache and pack for mobile/dq5 (official-alignment) and nes/dq1 (from-scratch), in a temporary folder."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.saved = (sources.CACHE, sources.DATA, pack.PACKS, workshop._LEGACY, sources.port_texts)
        sources.CACHE, sources.DATA, pack.PACKS, workshop._LEGACY = root / "cache", root / "data", root / "packs", set()
        sources.port_texts = lambda game: {}                                    # (the real port's menus: test_a_ports_own_texts)
        (root / "cache" / "mobile").mkdir(parents=True)
        (root / "cache" / "nes").mkdir(parents=True)
        en = {"b0001000#1": "@a@b*: Hello.\n@c0@", "b0001000#2": "@a@b*: Old words.\n@c0@", "b0002000#1": "@a@bBye.\n@c0@"}
        fr = {"b0001000#1": "@a@b*ⓢ Bonjour.\n@c0@", "b0001000#2": "@a@b*ⓢ Vieux mots.\n@c0@", "b0002000#1": "@a@bAu revoir.\n@c0@"}
        source = {"b0001000#1": "@a@b*: Hello.\n@c0@", "b0001000#2": "@a@b*: New words.\n@c0@", "b0001000#3": "@a@b*: Added.\n@c0@"}
        (root / "cache" / "mobile" / "dq5.json").write_text(json.dumps({"game": "mobile/dq5", "source": source, "info": {},
            "official": {"game": "ds/dq5", "texts": {"en-us": en, "fr-fr": fr}}}), "utf-8")
        (root / "cache" / "nes" / "dq1.json").write_text(json.dumps({"game": "nes/dq1", "source": {"spell.00": "HEAL", "dialog.01.00": "{enemy} wakes."},
            "info": {"spell.00": {"kind": "spell", "limit": 9}}}), "utf-8")
        (root / "packs" / "mobile" / "dq5").mkdir(parents=True)
        Pack("mobile/dq5", "fr-fr", {"b0001000#1": {"official": True}}, "ds/dq5").save(root / "packs" / "mobile" / "dq5" / "fr-fr.json")

    def tearDown(self):
        sources.CACHE, sources.DATA, pack.PACKS, workshop._LEGACY, sources.port_texts = self.saved
        self.tmp.cleanup()


class Workshop(Made):
    def test_a_ports_own_texts(self):
        """The texts a port adds to its game (Dragon Warrior: its menus) come after the game's, a file of their own, their
        letters never checked against the game's font (the port's own draws them)."""
        sources.port_texts = lambda game: {"port.menu.title": "Menu"} if game == "nes/dq1" else {}
        w = workshop.Workshop()
        self.assertEqual([f["id"] for f in w.summary("nes/dq1", "fr-fr")["files"]], ["spell", "dialog", "port"])
        row = w.change("nes/dq1", "fr-fr", "port.menu.title", {"text": "Menü"})
        self.assertEqual((row["file"], row["checks"]), ("port", []))
        # (DQ IV-VI: each game its own, after the game's texts, in one file too; no official text, no game notation asked)
        sources.port_texts = lambda game: {"port.display.contrast": "Contrast", "port.display.title": "Display",
                                           "port.common.yes": "Yes"} if game == "mobile/dq5" else {}
        path = Path(self.tmp.name) / "cache" / "mobile" / "dq5.json"
        cache = json.loads(path.read_text("utf-8"))
        cache["official"]["texts"]["en-us"]["b0003000#1"] = "Yes"                # (a game's text with a port text's English)
        path.write_text(json.dumps(cache), "utf-8")
        w = workshop.Workshop()
        self.assertEqual([f["id"] for f in w.summary("mobile/dq5", "fr-fr")["files"]][-1:], ["port"])
        self.assertEqual(w.detail("mobile/dq5", "fr-fr", "port.common.yes")["english"], "added")   # (never moved to the game's)
        p = w.project("mobile/dq5", "fr-fr")
        p.engine, p._final = SimpleNamespace(text=lambda *a: ("rom", None)), {}   # (the French patch's engine: the game's texts only)
        self.assertEqual(p.result("port.common.yes"), ("source", "Yes"))
        row = w.change("mobile/dq5", "fr-fr", "port.display.contrast", {"text": "Contraste"})
        self.assertEqual((row["file"], row["text"], row["checks"]), ("port", "Contraste", []))

    def test_alignment_project(self):
        w = workshop.Workshop()
        s = w.summary("mobile/dq5", "fr-fr")
        self.assertEqual((s["total"], s["percent"]), (3, 33))                  # how far, given with each summary
        rows = {r["key"]: r for r in w.rows("mobile/dq5", "fr-fr")["rows"]}
        self.assertEqual((rows["b0001000#1"]["english"], rows["b0001000#1"]["translation"]), ("unchanged", "done"))
        self.assertEqual(rows["b0001000#1"]["text"], "@a@b*: Bonjour.\n@c0@")             # converted as the patch does
        self.assertEqual((rows["b0001000#2"]["english"], rows["b0001000#3"]["english"]), ("changed", "added"))
        self.assertEqual(w.rows("mobile/dq5", "fr-fr", english="changed")["count"], 1)
        self.assertEqual(w.rows("mobile/dq5", "fr-fr", english=["changed", "added"], translation="to do")["count"], 2)   # filters together
        self.assertEqual(w.find("mobile/dq5", "fr-fr", find="WORDS"), {"count": 3, "at": [1], "keys": ["b0001000#2"], "files": ["b0001000"]})    # a find never filters
        self.assertEqual(w.find("mobile/dq5", "fr-fr", find="new words", english="changed")["at"], [0])
        self.assertEqual(w.find("mobile/dq5", "fr-fr", find="WORDS", file="b0002000")["keys"], [])                 # this tab only
        self.assertEqual({k: v for k, v in w.find("mobile/dq5", "fr-fr", find="WORDS", file="b0002000", all_files=True).items() if k != "count"},
                         {"at": [1], "keys": ["b0001000#2"], "files": ["b0001000"]})                           # every tab: its place in its own
        self.assertEqual(w.rows("mobile/dq5", "fr-fr", search="bonjour")["count"], 1)                # (the official text too)
        d = w.detail("mobile/dq5", "fr-fr", "b0001000#2")
        self.assertEqual((d["diff_from"], d["diff_to"]), ("*: Old words.", "*: New words."))

    def test_changes_go_to_the_pack(self):
        w = workshop.Workshop()
        row = w.change("mobile/dq5", "fr-fr", "b0001000#2", {"text": "@a@b*: Des mots tout neufs, vraiment.\n@c0@"})
        self.assertEqual((row["translation"], row["origin"]), ("done", "own"))
        w.change("mobile/dq5", "fr-fr", "b0001000#3", {"note": "à voir"})
        w.change("mobile/dq5", "fr-fr", "b0001000#1", {"clear": True})
        p = Pack.load(pack_path("mobile/dq5", "fr-fr"))
        self.assertEqual(p.texts, {"b0001000#1": None, "b0001000#2": "@a@b*: Des mots tout neufs, vraiment.\n@c0@",
                                   "b0001000#3": {"note": "à voir"}})     # every key, in the game's order
        row = w.change("mobile/dq5", "fr-fr", "b0001000#2", {"official": "b0001000#2"})
        self.assertEqual(Pack.load(pack_path("mobile/dq5", "fr-fr")).texts["b0001000#2"], {"official": True})
        self.assertEqual(row["origin"], "official")

    def test_a_change_undone_and_done_again(self):
        # the hub's undo and redo: the entry before and after come with the row; restore puts one back as it was
        w = workshop.Workshop()
        first = w.change("mobile/dq5", "fr-fr", "b0001000#3", {"note": "à voir"})
        row = w.change("mobile/dq5", "fr-fr", "b0001000#3", {"text": "@a@b*: Ajouté.\n@c0@"})
        self.assertEqual((first["before"], row["before"]), ({}, {"note": "à voir"}))
        self.assertEqual(row["entry"], {"note": "à voir", "text": "@a@b*: Ajouté.\n@c0@"})
        back = w.change("mobile/dq5", "fr-fr", "b0001000#3", {"restore": row["before"]})
        self.assertEqual((back["entry"], back["translation"]), ({"note": "à voir"}, "to do"))
        w.change("mobile/dq5", "fr-fr", "b0001000#3", {"restore": row["entry"]})
        w.change("mobile/dq5", "fr-fr", "b0001000#1", {"restore": {}})
        p = Pack.load(pack_path("mobile/dq5", "fr-fr"))
        self.assertEqual((p.texts["b0001000#3"], p.texts["b0001000#1"]), ({"note": "à voir", "text": "@a@b*: Ajouté.\n@c0@"}, None))

    def test_a_text_typed_becomes_official_or_corrected_official(self):
        w = workshop.Workshop()
        row = w.change("mobile/dq5", "fr-fr", "b0001000#1", {"text": "@a@b*: Bonjour.\n@c0@"})     # the official text itself
        self.assertEqual(Pack.load(pack_path("mobile/dq5", "fr-fr")).texts["b0001000#1"], {"official": True})
        row = w.change("mobile/dq5", "fr-fr", "b0001000#1", {"text": "@a@b*: Bonjour à tous.\n@c0@"})
        self.assertEqual((row["origin"], row["text"]), ("own", "@a@b*: Bonjour à tous.\n@c0@"))
        self.assertEqual(Pack.load(pack_path("mobile/dq5", "fr-fr")).texts["b0001000#1"], {"official": True, "edits": [["Bonjour", "Bonjour à tous"]]})
        row = w.change("mobile/dq5", "fr-fr", "b0001000#1", {"text": "@a@b*: Salutations, voyageur, quelle belle journée.\n@c0@"})
        self.assertEqual(Pack.load(pack_path("mobile/dq5", "fr-fr")).texts["b0001000#1"], "@a@b*: Salutations, voyageur, quelle belle journée.\n@c0@")
        form = w.detail("mobile/dq5", "fr-fr", "b0001000#1")["form"]
        self.assertEqual(form, {"kind": "dialog", "who": "", "body": "*: Salutations, voyageur, quelle belle journée.", "end": "\n@c0@"})
        row = w.change("mobile/dq5", "fr-fr", "b0001000#1", {"text": {**form, "body": "*: Bonjour."}})          # the codes come back
        self.assertEqual(row["text"], "@a@b*: Bonjour.\n@c0@")
        self.assertEqual(workshop.split_form("", "@0N@2the @4stick@"), {"kind": "fields", "prefix": "", "fields": [["0", "N"], ["2", "the "], ["4", "stick"]]})
        self.assertEqual(workshop.join_form(workshop.split_form("�@1What will; you claim?@")), "�@1What will; you claim?@")

    def test_labels_codes_and_what_texts_say(self):
        """Only what a text says counts, never its codes: a label's codes (@4 of the DS, @1 of the mobile) are no change
        of its English; an English that says nothing (only codes) is translated whatever is there, and found by the
        checks; a translation that says nothing does not translate; the official text is taken with the mobile's codes;
        a text with other codes is edited between them."""
        path = sources.CACHE / "mobile" / "dq5.json"
        cache = json.loads(path.read_text("utf-8"))
        cache["source"].update({"b1006000#40": "@1Casino Tokens@", "b1006000#45": "@1:@", "b1006000#46": "@", "b1010000#722": "\ufffd@1Katakana"})
        cache["official"]["texts"]["en-us"].update({"b1006000#40": "@4Casino Tokens@", "b1006000#45": "@4: @"})
        cache["official"]["texts"]["fr-fr"].update({"b1006000#40": "@4Jetons de casino@", "b1006000#45": "@4: @"})
        cache["source"]["b1001000#23"], cache["official"]["texts"]["en-us"]["b1001000#23"], cache["official"]["texts"]["fr-fr"]["b1001000#23"] = "@1Rose@", "@1Rose@", "@"
        path.write_text(json.dumps(cache), "utf-8")
        w = workshop.Workshop()
        row = w.change("mobile/dq5", "fr-fr", "b1001000#23", {"official": True})              # an official text that says nothing
        self.assertEqual((row["translation"], [c["code"] for c in row["checks"]]), ("to do", ["official_empty"]))
        form = w.detail("mobile/dq5", "fr-fr", "b1001000#23")["form"]                  # the English's codes, never "@" + words
        self.assertEqual(form, {"kind": "fields", "prefix": "", "fields": [["1", ""]]})
        form["fields"][0][1] = "Rose"
        self.assertEqual(w.change("mobile/dq5", "fr-fr", "b1001000#23", {"text": form})["text"], "@1Rose@")
        outside = Pack.load(pack_path("mobile/dq5", "fr-fr"))                     # the pack changed by another program
        outside.set("b1001000#23", "@1Rosa@")
        time.sleep(0.01)
        outside.save(pack_path("mobile/dq5", "fr-fr"))
        self.assertEqual(w.detail("mobile/dq5", "fr-fr", "b1001000#23")["editable"], "@1Rosa@")        # read again
        self.assertEqual(workshop._percent(pack_path("mobile/dq5", "fr-fr"), "mobile/dq5"), 37)       # 3 of 8: b0001000#1, b1001000#23, b1006000#46 (says nothing)
        rows = {r["key"]: r for r in w.rows("mobile/dq5", "fr-fr")["rows"]}
        self.assertEqual([(rows[k]["english"], rows[k]["translation"]) for k in ("b1006000#40", "b1006000#45", "b1006000#46")],
                         [("unchanged", "to do"), ("unchanged", "to do"), ("no text", "nothing")])
        self.assertEqual([x["key"] for x in w.rows("mobile/dq5", "fr-fr", translation=["nothing"])["rows"]], ["b1006000#46"])
        w.change("mobile/dq5", "fr-fr", "b1006000#46", {"note": "à revoir"})
        self.assertEqual([x["key"] for x in w.rows("mobile/dq5", "fr-fr", checks=["note"])["rows"]], ["b1006000#46"])   # notes, with the checks
        d = w.detail("mobile/dq5", "fr-fr", "b1006000#40")
        self.assertEqual((d["official_mobile"], d["editable"]), ("@1Jetons de casino@", "@1Jetons de casino@"))
        row = w.change("mobile/dq5", "fr-fr", "b1006000#40", {"text": d["form"]})                  # the official words: official
        self.assertEqual(row["origin"], "official")
        w.change("mobile/dq5", "fr-fr", "b1006000#40", {"text": "@4Jetons de casino@"})            # a label with the DS's code
        self.assertEqual(w.detail("mobile/dq5", "fr-fr", "b1006000#40")["form"]["fields"], [["1", "Jetons de casino"]])
        row = w.change("mobile/dq5", "fr-fr", "b1006000#40", {"text": "@1Jetons de casino !@"})      # corrections of the DS text
        self.assertEqual((row["translation"], Pack.load(pack_path("mobile/dq5", "fr-fr")).texts["b1006000#40"]["edits"]),
                         ("done", [["4Jetons", "1Jetons"], ["casino", "casino !"]]))     # (a menu: a normal space)
        self.assertEqual(w.change("mobile/dq5", "fr-fr", "b1006000#45", {"text": "@"})["translation"], "done")    # saved empty: on purpose, done
        self.assertEqual(w.change("mobile/dq5", "fr-fr", "b1006000#45", {"clear": True})["translation"], "to do")   # removed: to do
        self.assertEqual(w.change("mobile/dq5", "fr-fr", "b1006000#45", {"text": "@1:@"})["translation"], "done")
        form = w.detail("mobile/dq5", "fr-fr", "b1010000#722")["form"]
        self.assertEqual((form["kind"], [form["parts"][i] for i in form["shown"]]), ("parts", [""]))
        form["parts"][form["shown"][0]] = "Katakana (FR)"
        self.assertEqual(w.change("mobile/dq5", "fr-fr", "b1010000#722", {"text": form})["text"], "\ufffd@1Katakana (FR)")
        self.assertEqual([content(x) for x in ("@a@b*: Hello.\n@c0@", "@0N@2the @4stick@", "@", "\ufffd@1???")], ["*: Hello.", "N the stick", "", "???"])
        # what the editor offers when nothing is decided: a proposal, the official text, a technical term, else nothing
        cache = json.loads(path.read_text("utf-8"))
        cache["source"].update({"b1010000#1": "@1HP@", "b1010000#2": "@1Hello@", "b1010000#3": "@1Bye@"})
        path.write_text(json.dumps(cache), "utf-8")
        outside = Pack.load(pack_path("mobile/dq5", "fr-fr"))
        outside.set("b1010000#3", {"proposal": "@1Salut@"})
        time.sleep(0.01)
        outside.save(pack_path("mobile/dq5", "fr-fr"))
        w = workshop.Workshop()
        offered = lambda k: w.detail("mobile/dq5", "fr-fr", k)["editable"]
        self.assertEqual([offered(k) for k in ("b1010000#1", "b1010000#2", "b1010000#3", "b0001000#2")],
                         ["@1HP@", "", "@1Salut@", "@a@b*: Vieux mots.\n@c0@"])
        self.assertEqual(w.project("mobile/dq5", "fr-fr").state["b1010000#3"], "to do")   # a proposal is no translation
        self.assertEqual([workshop.technical(x) for x in ("@1???@", "0", "@1Lv.@", "@1Àà@", "@1Exp.@", "@1Katakana@")],
                         [True, True, True, True, False, False])

    def test_variants_without_their_codes(self):
        """The variants of a text (%A0120%X…%Y…%Z) show as ⟨…|…⟩ in the editor, their conditions put back on saving."""
        path = Path(self.tmp.name) / "cache" / "mobile" / "dq5.json"
        cache = json.loads(path.read_text("utf-8"))
        cache["source"]["b0001000#5"] = "@a@b*: %A0120%XHe%Z%B0120%XShe%Z won %H0860%Xa prize%Yprizes%Z.\n@c0@"
        path.write_text(json.dumps(cache), "utf-8")
        w = workshop.Workshop()
        form = w.detail("mobile/dq5", "fr-fr", "b0001000#5")["form"]
        self.assertEqual((form["body"], form["conds"]), ("", ["A0120", "B0120", "H0860"]))
        form["body"] = "*: ⟨Il⟩⟨Elle⟩ a gagné ⟨un prix|des prix⟩."
        row = w.change("mobile/dq5", "fr-fr", "b0001000#5", {"text": form})
        self.assertEqual(row["text"], "@a@b*: %A0120%XIl%Z%B0120%XElle%Z a gagné %H0860%Xun prix%Ydes prix%Z.\n@c0@")
        self.assertEqual(w.detail("mobile/dq5", "fr-fr", "b0001000#5")["form"]["body"], "*: ⟨Il⟩⟨Elle⟩ a gagné ⟨un prix|des prix⟩.")
        form["body"] = "⟨a⟩⟨b⟩⟨c⟩⟨d⟩"
        with self.assertRaises(ValueError):
            w.change("mobile/dq5", "fr-fr", "b0001000#5", {"text": form})

    def test_names_and_narration_without_their_codes(self):
        """Names (%a…, %0 before one: a capital) as {hero}, {Name 2}...; %3 … %4 kept aside; all back on saving."""
        path = Path(self.tmp.name) / "cache" / "mobile" / "dq5.json"
        cache = json.loads(path.read_text("utf-8"))
        cache["source"]["b0001000#6"] = "@a%0%a001240@b%3%0%a000090 gives %a020100 to %a020180 (%a000430 gold).%4\n@c0@"
        path.write_text(json.dumps(cache), "utf-8")
        w = workshop.Workshop()
        w.set_words({"name": "nom", "hero": "héros", "number": "nombre"})
        form = w.detail("mobile/dq5", "fr-fr", "b0001000#6")["form"]
        self.assertEqual((form["who"], form["lead"], form["tail"]), ("{Nom 1}", "%3", "%4"))
        self.assertEqual(sorted(form["names"]), ["{héros}", "{nom 1}", "{nom 2}", "{nom 3}", "{nombre}"])
        form["body"] = "{Héros} donne {nom 2} à {nom 3} ({nombre} pièces d'or)."
        row = w.change("mobile/dq5", "fr-fr", "b0001000#6", {"text": form})
        self.assertEqual(row["text"], "@a%0%a001240@b%3%0%a000090 donne %a020100 à %a020180 (%a000430 pièces d'or).%4\n@c0@")
        self.assertEqual(w.detail("mobile/dq5", "fr-fr", "b0001000#6")["form"]["body"], "{Héros} donne {nom 2} à {nom 3} ({nombre} pièces d'or).")
        self.assertEqual(row["names"]["%a000090"], "{héros}")
        self.assertEqual(workshop._show_names("{^主人公} {inconnu}", {"{主人公}": "%a000090"}), "%0%a000090 {inconnu}")
        f = workshop.hide_codes({"kind": "dialog", "who": "", "body": "%0%H0860%X%a000120%Y%0Le groupe%Z part.", "end": "\n@c0@"},
                                "@a@b%0%H0860%X%a000120%Y%0The party%Z leave.\n@c0@")
        self.assertEqual((f["lead"], f["body"]), ("%0", "⟨{name}|^Le groupe⟩ part."))
        self.assertEqual(workshop.join_form(f), "@a@b%0%H0860%X%a000120%Y%0Le groupe%Z part.\n@c0@")

    def test_bubble_typed_with_spaces(self):
        """A bubble typed " ㈡ " (the keyboard's) in a narration opens a narration again, as the source's."""
        en = "@a@b%3One.%4\n㈡\n%3Two.%4\n@c0@"
        form = workshop.hide_codes(workshop.split_form(en), en)
        self.assertEqual(workshop.join_form({**form, "body": "Un. ㈡ Deux. ㈡ Trois."}), "@a@b%3Un.%4\n㈡\n%3Deux.%4\n㈡\n%3Trois.%4\n@c0@")

    def test_checks_marks(self):
        """A mark used otherwise than in the source, left out or added where the game takes it is no check; a code the
        game cannot fill there is one."""
        from translation import checks
        codes = lambda m, s, t, info=None: [c for _, c, _ in checks.check(m, s, t, info)]
        dq = lambda s, t: codes("official-alignment", s, t)
        self.assertEqual(dq("@aA@bOne.\n㈡\nTwo.㈢ Three ♪\n@c0@", "@aA@bUn, deux, trois.\n@c0@"), [])
        self.assertEqual(dq("@aA@bOne.\n@c0@", "@aA@bUn. ㈡ Deux. ㈢ Trois.\n@c0@"), [])
        self.assertEqual(dq("@aA@b%a000090 is here.\n@c0@", "@aA@bIl est là.\n@c0@"), [])
        self.assertIn("braces", dq("@aA@bHello.\n@c0@", "@aA@b{héros} : bonjour.\n@c0@"))
        dialog = {"kind": "dialog"}
        dw = lambda s, t: codes("from-scratch", s, t, dialog)
        self.assertEqual(dw("Hello.{wait}", "Bonjour."), [])
        self.assertEqual(dw("Hello.", "{hero} : bonjour.{wait}"), [])
        self.assertEqual(dw("{amount_points} won.", "{amount} {points} gagné{s}."), [])
        self.assertIn("unfilled", dw("{enemy} attacks.", "{item} attaque."))
        self.assertIn("unknown_codes", dw("Hello.", "{heros} : bonjour."))

    def test_french_spaces(self):
        """The non-breaking spaces the game expects in a French message, put on saving (not after "*:")."""
        self.assertEqual(workshop.french_spaces("« Oui ! » Quoi ? Bon : non ; si"), "«\u00a0Oui\u00a0!\u00a0» Quoi\u00a0? Bon\u00a0: non\u00a0; si")
        self.assertEqual(workshop.french_spaces("@aNPC@b*: !!!"), "@aNPC@b*: !!!")

    def test_moved_english_offers_its_official_text(self):
        """A text whose English moved (the same at another key of the DS): the editor offers the official text of that
        key, and the list shows its DS texts."""
        path = Path(self.tmp.name) / "cache" / "mobile" / "dq5.json"
        cache = json.loads(path.read_text("utf-8"))
        cache["source"]["b0001000#4"] = "@a@bBye.\n@c0@"
        path.write_text(json.dumps(cache), "utf-8")
        w = workshop.Workshop()
        d = w.detail("mobile/dq5", "fr-fr", "b0001000#4")
        self.assertEqual((d["english"], d["translation"], d["official_key"], d["editable"]),
                         ("moved", "to do", "b0002000#1", "@a@bAu revoir.\n@c0@"))
        self.assertEqual(w.change("mobile/dq5", "fr-fr", "b0001000#4", {"text": d["form"]})["origin"], "official")
        self.assertEqual(Pack.load(pack_path("mobile/dq5", "fr-fr")).texts["b0001000#4"], {"official": "b0002000#1"})

    def test_special_characters_of_each_place(self):
        """The editor offers the special characters the font of the place has: messages (b0...) English.font, menus
        (b1...) the menus' font, names both; without the menus' font, the menus' Latin-1."""
        import struct
        tab = [0] * 65536
        for ch in " «»œ♪":
            tab[ord(ch)] = 9 << 24
        w = workshop.Workshop()
        p = w.project("mobile/dq5", "fr-fr")
        p.font = b"TNOF" + bytes(24) + struct.pack("<65536I", *tab)
        saved = workshop._menu_font
        try:
            workshop._menu_font = lambda base: {"«": 9, "»": 9, "★": 10, "\u00a0": 5, "œ": 9}
            p._fonts = None
            self.assertEqual([p.specials(k) for k in ("b0001000#1", "b1006000#40", "b1001000#23")],
                             [list("«»œ♪"), list("«»œ★"), list("«»œ")])
            workshop._menu_font = lambda base: None
            p._fonts = None
            self.assertEqual(p.specials("b1006000#40"), list("«»"))
        finally:
            workshop._menu_font = saved
        self.assertEqual(w.project("nes/dq1", "fr-fr").specials("dialog.01.00"), [])
        p._fonts = {"message": {c: 9 for c in " abco«»"}, "menu": {c: 9 for c in " abc★"}}   # what the game cannot show
        p.source.update({"b1006000#40": "@1Hi@", "b1001000#23": "@1Rx@"})                     # (its English aside)
        self.assertEqual([p.unshown(k, t) for k, t in (("b0001000#1", "@a@b*: abc « ♪ »\n@c0@"), ("b1006000#40", "@1abc ★œ@"),
                                                      ("b1001000#23", "@1co★@"), ("b1001000#23", "@0Ｆ@1abc@8Ｎ@"))], [["♪"], ["œ"], ["o", "★"], []])
        row = w.change("nes/dq1", "fr-fr", "dialog.01.00", {"text": "L'ennemi se réveille ; « Oh » {wait}ß"})
        self.assertIn(("problem", "chars", {"chars": "; ß"}), [(c["level"], c["code"], c["values"]) for c in row["checks"]])

    def test_from_scratch_project_and_checks(self):
        w = workshop.Workshop()
        self.assertEqual(w.set_mark("nes/dq1|fr-fr|dialog", "dialog.01.11"), {"nes/dq1|fr-fr|dialog": "dialog.01.11"})   # a bookmark, kept on disk
        self.assertEqual(workshop.Workshop().marks(), {"nes/dq1|fr-fr|dialog": "dialog.01.11"})
        self.assertEqual(w.set_mark("nes/dq1|fr-fr|dialog", None), {})
        self.assertEqual([workshop.join_parts(p) for p in (["Red", "Slime"], ["Slime", ""], ["Prestidigi-", "tateur"])],
                         ["Red Slime", "Slime", "Prestidigitateur"])         # (as the port: a first part ending with "-", one word)
        row = w.change("nes/dq1", "fr-fr", "spell.00", {"text": "PREMIERS SECOURS"})
        self.assertEqual([(c["level"], c["code"], c["message"]) for c in row["checks"]], [("problem", "too_long", "too long: 16 letters for 9")])
        row = w.change("nes/dq1", "fr-fr", "dialog.01.00", {"text": "{item} : l'ennemi se réveille."})      # (a code the game sets not here)
        self.assertEqual([(c["level"], c["code"]) for c in row["checks"]], [("potential", "unfilled")])
        self.assertEqual(w.rows("nes/dq1", "fr-fr", problems="problem")["count"], 1)
        self.assertEqual(w.rows("nes/dq1", "fr-fr", problems="potential")["count"], 1)
        self.assertEqual(w.rows("nes/dq1", "fr-fr", file="spell")["count"], 1)                    # one file at a time
        self.assertEqual(w.rows("nes/dq1", "fr-fr", file="spell", search="ennemi", all_files=True)["count"], 1)
        self.assertTrue(pack_path("nes/dq1", "fr-fr").exists())
        row = w.change("nes/dq1", "fr-fr", "spell.00", {"text": ""})                                    # saved empty: on purpose, done
        self.assertEqual((row["text"], row["translation"]), ("{empty}", "done"))                    # (the port's mark)
        self.assertEqual(w.change("nes/dq1", "fr-fr", "spell.00", {"clear": True})["translation"], "to do")

    def test_final_line_break_of_the_english(self):
        """A line break that ends the English (the game goes to the next line) stays out of the box and comes back."""
        path = Path(self.tmp.name) / "cache" / "nes" / "dq1.json"
        cache = json.loads(path.read_text("utf-8"))
        cache["source"]["dialog.01.09"] = "‘Good night.’\n"
        path.write_text(json.dumps(cache), "utf-8")
        w = workshop.Workshop()
        self.assertEqual(w.detail("nes/dq1", "fr-fr", "dialog.01.09")["form"], {"kind": "raw", "text": "", "end": "\n"})
        for typed in ("‘Bonne nuit.’", "‘Bonne nuit.’\n"):
            form = {"kind": "raw", "text": typed, "end": "\n"}
            self.assertEqual(w.change("nes/dq1", "fr-fr", "dialog.01.09", {"text": form})["text"], "‘Bonne nuit.’\n")
        self.assertEqual(w.detail("nes/dq1", "fr-fr", "dialog.01.09")["form"]["text"], "‘Bonne nuit.’")
        self.assertEqual(workshop.join_form({"kind": "raw", "text": "", "end": "\n"}), "")      # nothing typed: nothing


class Excel(Made):
    """The translation to Excel and back; empty texts count as translated; filters on several values."""
    def test_excel_and_filters(self):
        import openpyxl
        root = Path(self.tmp.name)
        cache = json.loads((root / "cache" / "nes" / "dq1.json").read_text("utf-8"))
        cache["source"]["dialog.01.01"] = ""                                    # an empty text of the game
        (root / "cache" / "nes" / "dq1.json").write_text(json.dumps(cache), "utf-8")
        w = workshop.Workshop()
        w.add_language("nes/dq1", "de-de")
        r = w.rows("nes/dq1", "de-de", file="", translation=["to do"])
        self.assertEqual([x["key"] for x in r["rows"]], ["spell.00", "dialog.01.00"])
        self.assertEqual([x["key"] for x in w.rows("nes/dq1", "de-de", translation=["nothing"])["rows"]], ["dialog.01.01"])  # nothing to do
        self.assertEqual(w.rows("nes/dq1", "de-de", file="spell", translation=["to do", "nothing"])["count"], 1)    # filters together
        f = w.facets("nes/dq1", "de-de", translation=["to do"], file="spell")    # (the files they keep, each with its count)
        self.assertEqual(([(x["id"], x["count"]) for x in f["files"]], f["translation"]), ([("spell", 1), ("dialog", 1)], {"to do": 2, "nothing": 1}))
        self.assertEqual(len(w.facets("nes/dq1", "de-de")["files"]), 2)                                   # (no filter: every file)
        dw = next(x for x in w.projects() if x["game"] == "nes/dq1")
        self.assertEqual(next(x["percent"] for x in dw["languages"] if x["code"] == "de-de"), 33)      # 1 of 3: the empty one
        self.assertEqual(w.rows("mobile/dq5", "fr-fr", file="b0001000")["rows"][0]["context"][-1], "@who.npc")
        out = root / "t.xlsx"
        w.excel_export("mobile/dq5", "fr-fr", out, {"xl.summary": "Summary"})
        book = openpyxl.load_workbook(out)
        self.assertEqual(book.sheetnames[0], "Summary")
        ws = book.worksheets[1]
        self.assertEqual((ws["A2"].value, ws["G2"].value, ws["F2"].value), ("b0001000#1", "*: Bonjour.", "*: Bonjour."))
        self.assertIn("_xlfn.TEXTSPLIT", ws["H2"].value.text)
        self.assertEqual(w.excel_read("mobile/dq5", "fr-fr", out)["changes"], [])         # nothing changed: nothing to take
        ws["G3"] = "*: Nouveaux mots."
        book.save(out)
        r = w.excel_read("mobile/dq5", "fr-fr", out)
        self.assertEqual([(c["key"], c["current"], c["excel"]) for c in r["changes"]], [("b0001000#2", "", "*: Nouveaux mots.")])
        self.assertEqual(w.excel_apply("mobile/dq5", "fr-fr", r["changes"])["done"], 1)
        self.assertEqual(Pack.load(root / "packs" / "mobile" / "dq5" / "fr-fr.json").texts["b0001000#2"], {"official": True, "edits": [["Vieux", "Nouveaux"]]})   # (close to the official text: its corrections)


class Library(Made):
    """The hub's library on made-up files: checks and names of the files given, settings, marks of the covers."""
    def test_files_are_checked_and_named(self):
        import zipfile
        from hub import library
        root = Path(self.tmp.name)
        nes = root / "my dw.nes"
        nes.write_bytes(b"NES\x1a" + bytes(100))
        bad = root / "notarom.nes"
        bad.write_bytes(bytes(100))
        apk = root / "pack.apk"
        with zipfile.ZipFile(apk, "w") as z:
            z.writestr("AndroidManifest.xml", "x")
            z.writestr("assets/msg/en/b0000000.mpt", "x")
        lib = root / "lib.apk"
        with zipfile.ZipFile(lib, "w") as z:
            z.writestr("AndroidManifest.xml", "x")
            z.writestr("lib/arm64-v8a/libdq6core.so", "x")
        r = library.import_files("nes", "dq1", [nes, bad])
        self.assertEqual(r["imported"], ["my dw.nes"])                          # a ROM keeps its name
        self.assertIn("not an iNES ROM", r["refused"][0])
        self.assertTrue((root / "data" / "games" / "nes" / "dq1" / "my dw.nes").is_file() and nes.is_file())    # copied, the file given stays
        self.assertEqual(sources.nes_rom().name, "my dw.nes")                    # the English version (the main one)
        jp = root / "Dragon Quest (Japan).nes"                                  # (until 2026-11-29: the NES game's Japanese version)
        jp.write_bytes(b"NES\x1a" + bytes(10))
        old = root / "data" / "games" / "nes" / "dq1"
        (old / jp.name).write_bytes(jp.read_bytes())
        (old / "versions.json").write_text('{"Dragon Quest (Japan).nes": "ja"}', "utf-8")
        art = root / "data" / "artwork" / "nes" / "dq1"
        art.mkdir(parents=True, exist_ok=True)
        (art / "cover.ja.png").write_bytes(b"x")
        self.assertEqual(sources.game_files("nes", "dq1"), {"en": ["my dw.nes"]})         # (not the NES game's)
        self.assertEqual(len(library.split_famicom()), 2)                                  # the Famicom's game now
        self.assertEqual((sources.famicom_rom().name, (old / "versions.json").exists()), ("Dragon Quest (Japan).nes", False))
        self.assertTrue((root / "data" / "artwork" / "famicom" / "dq1" / "cover.png").is_file())
        self.assertEqual(library.split_famicom(), [])
        again = root / "Dragon Warrior (USA).nes"
        again.write_bytes(b"NES\x1a" + bytes(20))
        library.import_files("nes", "dq1", [again])                             # another file of the same version replaces it
        self.assertEqual(sources.game_files("nes", "dq1"), {"en": ["Dragon Warrior (USA).nes"]})
        info = library.game_info("nes", "dq1")
        self.assertEqual([(lang["code"], lang["kind"], lang["version"]) for lang in info["languages"]][:1], [("en-us", "version", "en")])
        self.assertEqual([(v["id"], v["title"], v["provided"], v["port"]) for v in info["versions"]], [("en", "Dragon Warrior", True, True)])
        dq = library.game_info("famicom", "dq1")
        famicom = next(p for p in sources.catalog()["platforms"] if p["id"] == "famicom")
        self.assertEqual((dq["title"], dq["status"], dq["box"], [lang["code"] for lang in dq["languages"]]),
                         ("Dragon Quest", "playable", famicom["box"], ["ja-jp"]))     # (the Famicom's landscape box)
        ds6 = library.game_info("ds", "dq6")                                               # a game's own case: the European DS games'
        self.assertEqual((ds6["box"], ds6["versions"][0]["box"], ds6["edge"]), ([136, 123, 20], [136, 123, 20], "#dfe3e6"))
        self.assertEqual(library.game_info("ds", "dq9")["box"][2], 15)
        from hub import games
        if os.name != "nt":                                                     # (Dragon Quest is played)
            with self.assertRaisesRegex(OSError, "on Windows"):
                games.play(None, "famicom/dq1", "ja-jp")
        self.assertEqual(library.check_file("mobile", "dq5", apk), ("split_UnityDataAssetPack", "split_UnityDataAssetPack.apk"))
        with self.assertRaises(ValueError):
            library.check_file("mobile", "dq5", lib)                                    # the libraries of DQ VI
        self.assertEqual(library.check_file("mobile", "dq6", lib)[1], "split_config.arm64_v8a.apk")
        self.assertTrue(library.has_files("nes", "dq1"))

    def test_settings_and_marks(self):
        from hub import library
        self.assertEqual(library.settings()["mode"], "clair", "light by default")
        self.assertEqual(library.set_settings(mode="sombre", nope=1)["mode"], "sombre")
        self.assertNotIn("nope", library.settings())
        kept = library.set_screen_look({"bg": "rgb(234, 239, 248)", "font": '"DotGothic16", monospace', "text": "red;}</style>", "x": "#fff"})
        self.assertEqual(kept, {"bg": "rgb(234, 239, 248)", "font": '"DotGothic16", monospace'}, "the theme's CSS values alone, nothing that leaves them")
        self.assertEqual((library.set_settings(mode="clair")["screen"], library.settings()["mode"]), (kept, "clair"), "kept beside the settings")
        self.assertEqual(library.first_look(), {"theme": "defaut", **library.THEMES["presets"]["defaut"], "light": "1"}, "the settings' look")
        with mock.patch.object(library, "pc_mode", return_value="sombre"):               # (following the PC: its mode on the page)
            library.set_settings(mode="systeme")
            self.assertEqual(library.first_look(), {"theme": "defaut", **library.THEMES["presets"]["defaut"], "mode": "sombre", "pcmode": "1"})
        library.set_settings(mode="clair")
        library.set_screen_look({"bg": "#fff", "attrs": {"theme": "parchemin", "ground": "parchemin", "light": "1", "mode": "\"><script>"}})
        self.assertEqual(library.first_look(), {"theme": "parchemin", "ground": "parchemin", "light": "1"}, "the look shown last, its attributes alone")
        self.assertEqual([library._mark(x) for x in ("Dragon Warrior", "Dragon Quest I & II HD-2D Remake", "Dragon Quest XI S", "Dragon Warrior Monsters 2", "Dragon Quest Builders 2")],
                         ["I", "I·II", "XI", "M2", "B2"])

    def test_look_left_on_the_old_defaults(self):
        """A hub saved on the first look's defaults takes the new ones; a look chosen stays."""
        from hub import library
        path = Path(self.tmp.name) / "data" / "settings" / "hub.json"
        path.parent.mkdir(parents=True)
        for saved, want in (({"ground": "neutre", "accent": "vermillon"}, ("nuit", "or")), ({"ground": "neutre", "accent": "cobalt"}, ("neutre", "cobalt")),
                            ({"look": 2, "ground": "neutre", "accent": "vermillon"}, ("neutre", "vermillon"))):
            path.write_text(json.dumps(saved), "utf-8")
            s = library.settings()
            self.assertEqual((s["ground"], s["accent"]), want)
        library.set_settings(look=1)
        self.assertEqual(json.loads(path.read_text("utf-8"))["look"], 3)

    def test_look_made_of_its_elements(self):
        """A look saved before: a theme becomes its elements, the Custom one's four settings the player's own (their
        titles with their font); an option no longer there, the default one."""
        from hub import library
        path = Path(self.tmp.name) / "data" / "settings" / "hub.json"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps({"look": 2, "theme": "parchemin", "mode": "sombre", "ground": "ocean", "accent": "cobalt", "font": "inter"}), "utf-8")
        s = library.settings()
        self.assertEqual({k: s[k] for k in library.ELEMENTS}, library.THEMES["presets"]["parchemin"])
        self.assertEqual((s["custom"]["ground"], s["custom"]["font"], s["custom"]["title"], s["custom"]["case"]), ("ocean", "inter", "inter", "normale"))
        path.write_text(json.dumps({"look": 2, "theme": "defaut", "mode": "clair", "ground": "sable", "accent": "rose", "font": "pixel"}), "utf-8")
        s = library.settings()
        self.assertEqual((s["mode"], s["ground"], s["title"], s["pattern"], s["theme"]), ("clair", "sable", "pixel", "aucun", "defaut"))
        path.write_text(json.dumps({"look": 3, "ground": "nowhere", "frame": "nes"}), "utf-8")
        self.assertEqual((library.settings()["ground"], library.settings()["frame"]), ("nuit", "nes"))
        for k, v in library.THEMES["presets"].items():                         # (every theme made of options that exist)
            self.assertEqual(list(v), library.ELEMENTS, k)
            self.assertTrue(all(v[e] in library.THEMES["options"][e] for e in library.ELEMENTS), k)

    def test_hub_text_changes_noted_then_taken(self):
        """The player's changes to the hub's texts noted with the text they replaced, dropped when it comes back;
        an update takes them as the official texts."""
        from hub import library
        library.note_ui_change("fr-fr", "play", "Jouer", "Lancer")
        library.note_ui_change("fr-fr", "play", "Lancer", "Démarrer")
        library.note_ui_change("fr-fr", "close", "Fermer", "Quitter")
        c = library.ui_changes()["fr-fr"]
        self.assertEqual((c["play"]["official"], c["play"]["text"], c["close"]["text"]), ("Jouer", "Démarrer", "Quitter"))
        library.note_ui_change("fr-fr", "close", "Quitter", "Fermer")                 # (back to the official text: no change left)
        self.assertEqual(list(library.ui_changes()["fr-fr"]), ["play"])
        saved = library.PACKS
        library.PACKS = Path(self.tmp.name) / "packs"
        try:
            (library.PACKS / "hub" / "ui").mkdir(parents=True)
            Pack("hub/ui", "fr-fr", {"play": "Jouer", "close": "Fermer"}).save(library.PACKS / "hub" / "ui" / "fr-fr.json")
            self.assertEqual(library.take_ui_changes(library._ui_changes_path()), 1)
            self.assertEqual(Pack.load(library.PACKS / "hub" / "ui" / "fr-fr.json").texts, {"play": "Démarrer", "close": "Fermer"})
        finally:
            library.PACKS = saved

    def test_files_recognised(self):
        """A folder, or files dropped on the page, without saying which game they are: each put with the one it belongs to."""
        import urllib.error, urllib.request, zipfile
        from hub import library
        from hub.server import serve
        mine = Path(self.tmp.name) / "downloads" / "phone"
        mine.mkdir(parents=True)
        with zipfile.ZipFile(mine / "split_config.arm64_v8a.apk", "w") as z:
            z.writestr("AndroidManifest.xml", "com.square_enix.android_googleplay.dq5".encode("utf-16-le"))
            z.writestr("lib/arm64-v8a/libdq5core.so", "x")
        (mine.parent / "ds.nds").write_bytes(bytes(12) + b"YVIP")
        (mine.parent / "other.nds").write_bytes(bytes(12) + b"ABCD")
        (mine.parent / "holiday.zip").write_bytes(b"not a zip")
        (mine.parent / "notes.txt").write_text("x", "utf-8")
        job = mock.Mock()
        r = library.add_files(job, [str(mine.parent)])
        self.assertEqual(sorted((x["game"], x["name"]) for x in r["added"]), [("ds/dq6", "ds.nds"), ("mobile/dq5", "split_config.arm64_v8a.apk")])
        self.assertEqual((r["refused"], r["unknown"]), ([], 2))
        self.assertTrue((mine / "split_config.arm64_v8a.apk").is_file(), "the player's own files stay where they are")
        self.assertEqual(library.add_files(job, [str(library.data())])["added"], [], "the hub's own files left alone")
        server, url, _ = serve(warm=False)
        try:
            def drop(name, body, token):
                return urllib.request.urlopen(urllib.request.Request(url + "api/drop?name=" + name, data=body, headers={"X-Token": token})).status
            token = os.environ["DQ_HUB_TOKEN"]
            for bad in (("a.nds", b"x", "wrong"), ("a.exe", b"x", token)):
                with self.assertRaises(urllib.error.HTTPError):
                    drop(*bad)
            self.assertEqual(drop("..%2F..%2Fdq4.nds", bytes(12) + b"YIVP", token), 200)
            self.assertEqual([f.name for f in library.dropped().glob("*/*")], ["dq4.nds"], "never out of its folder")
            self.assertEqual(library.add_files(job)["added"], [{"name": "dq4.nds", "game": "ds/dq4"}])
            self.assertFalse(library.dropped().exists())
        finally:
            server.shutdown()
            server.server_close()

    def test_screens_listed_and_imported(self):
        """A game's screenshots: its screens folder, pictures only; the carousel's part in Settings › Files and pictures."""
        from hub import library, media
        root = Path(self.tmp.name)
        shot = root / "shot.png"
        shot.write_bytes(b"\x89PNG\r\n\x1a\n" + bytes(20))
        self.assertEqual(library.import_screens("nes", "dq1", [shot]), ["shot.png"])
        (root / "data" / "artwork" / "nes" / "dq1" / "screens" / "notes.txt").write_text("x", "utf-8")
        self.assertEqual(library.screens("nes", "dq1"), ["shot.png"])
        self.assertIn("screens", media.PARTS)
        entries = media._entries("nes/dq1", "screens", ["hub"], {"platforms": [{"id": "nes", "games": [{"id": "dq1", "media": {"screens": ["https://x/a.png"]}}]}]}, {})
        self.assertEqual(sorted((e[0], e[2] is not None, e[3]) for e in entries), [("a", False, ["https://x/a.png"]), ("shot", True, [])])

    def test_media_downloaded_never_the_players(self):
        from unittest import mock
        from hub import jobs, library, media
        art = Path(self.tmp.name) / "data" / "artwork"
        png, mp4 = b"\x89PNG\r\n\x1a\n" + bytes(20), bytes(4) + b"ftypisom" + bytes(20)
        web = {"https://x/logo.png": png, "https://x/cover": png, "https://x/clip.mp4": mp4, "https://x/fake.png": mp4, "https://x/nes.png": png}
        cat = {"platforms": [{"id": "nes", "name": "NES", "media": {"logo": "https://x/nes.png"}, "games": [{"id": "dq1", "title": "Dragon Warrior",
               "media": {"logo": ["https://x/gone.png", "https://x/logo.png"], "cover": "https://x/cover", "icon": "https://x/fake.png", "videos": ["https://x/clip.mp4"]}}]}]}

        def fetch(job, url, dest, label, shown=None):
            if url not in web:
                raise OSError("HTTP Error 404")
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(web[url])
        (art / "nes" / "dq1").mkdir(parents=True)
        (art / "nes" / "dq1" / "cover.jpg").write_bytes(b"\xff\xd8\xff mine")                # the player's own cover
        with mock.patch.object(library, "catalog", return_value=cat), mock.patch.object(hub_phone, "_download", fetch):
            job = jobs.Job("media")
            items = [["platforms/nes", "logo"]] + [["nes/dq1", p] for p in media.PARTS]
            self.assertEqual(media.download(job, items), {"done": 3, "failed": 1})       # the logo's second link; the icon's gives a video
            parts = media.media()["platforms"][0]["games"][0]["parts"]
            self.assertEqual((parts["logo"]["hub"], parts["cover"]["yours"], parts["icon"]["missing"], parts["videos"]["hub"]), (1, 1, 1, 1))
            self.assertEqual(media.media()["platforms"][0]["logo"]["hub"], 1)
            self.assertEqual((art / "nes" / "dq1" / "cover.jpg").read_bytes(), b"\xff\xd8\xff mine")
            self.assertEqual(media.download(job, items, again=True)["done"], 3)          # again: the hub's alone
            (art / "nes" / "dq1" / "logo.png").write_bytes(png + b"changed")                    # changed by the player: his now
            self.assertEqual(media.delete(items), 2)                                      # the platform's logo, the video
            self.assertEqual(sorted(f.name for f in (art / "nes" / "dq1").rglob("*.*")), ["cover.jpg", "logo.png"])
            # another source for every game, the catalogue when it has nothing; its account's secret never shown
            media.set_account("steamgriddb", {"api_key": "secret-key"})
            self.assertNotIn("secret-key", json.dumps(media.accounts()))
            self.assertEqual(media._account("steamgriddb")["api_key"], "secret-key")
            library.set_settings(media_source="steamgriddb")
            found = {"cover": [], "logo": ["https://x/logo.png"], "icon": ["https://x/nes.png"]}
            with mock.patch.object(media, "_scraped", return_value=found) as scraped:
                (art / "nes" / "dq1" / "logo.png").unlink()
                self.assertEqual(media.download(job, [["nes/dq1", "logo"], ["nes/dq1", "icon"]])["done"], 2)
                self.assertEqual(media._ledger()["nes/dq1/icon.png"]["source"], "steamgriddb")
                library.set_settings(media_fallback=False)                                  # its source alone: no icon from the catalogue
                self.assertEqual(media.media()["platforms"][0]["games"][0]["parts"]["videos"]["offer"], 0)
                scraped.assert_called()

    def test_media_scrapers_read(self):
        from unittest import mock
        from hub import media
        game = {"platform": "nes", "id": "dq1", "title": "Dragon Warrior", "region": "na"}
        ss = {"response": {"jeux": [{"id": "1", "medias": [{"type": "box-2D", "region": "jp", "url": "J"}, {"type": "box-2D", "region": "us", "url": "U"},
                                                       {"type": "box-texture", "region": "us", "url": "T"}, {"type": "wheel-hd", "region": "wor", "url": "W"},
                                                       {"type": "video-normalized", "url": "V"}, {"type": "ss", "region": "us", "url": "S"}]}]}}
        with mock.patch.object(media, "_request", return_value=ss):
            self.assertEqual(media._screenscraper({"dev_id": "d", "dev_password": "p"}, game), {"cover": ["U", "J"], "net": ["T"], "logo": ["W"], "videos": ["V"], "screens": ["S"]})
        tg = [{"data": {"games": [{"id": 5}]}}, {"data": {"base_url": {"original": "B/"}, "images": {"5": [
              {"type": "boxart", "side": "back", "filename": "b.jpg"}, {"type": "boxart", "side": "front", "filename": "f.jpg"}, {"type": "clearlogo", "filename": "l.png"}]}}}]
        with mock.patch.object(media, "_request", side_effect=tg):
            self.assertEqual(media._thegamesdb({"api_key": "k"}, game), {"cover": ["B/f.jpg"], "logo": ["B/l.png"]})
        sg = [{"data": [{"id": 9}]}, {"data": [{"url": "C"}]}, {"data": [{"url": "L"}]}]
        with mock.patch.object(media, "_request", side_effect=sg):
            self.assertEqual(media._steamgriddb({"api_key": "k"}, game, ("cover", "logo")), {"cover": ["C"], "logo": ["L"]})
        with mock.patch.object(media, "_request", return_value=[{"cover": {"image_id": "abc"}}]), mock.patch.object(media, "_igdb_token", return_value="t"):
            self.assertEqual(media._igdb({"client_id": "c"}, game), {"cover": ["https://images.igdb.com/igdb/image/upload/t_original/abc.jpg"]})

    def test_media_formats(self):
        import subprocess
        from hub import media
        root = Path(self.tmp.name)
        heads = {".gif": b"GIF89a", ".bmp": b"BM", ".avi": b"RIFF\0\0\0\0AVI LIST", ".mkv": b"\x1a\x45\xdf\xa3\x93\x42\x82\x88matroska",
                 ".webm": b"\x1a\x45\xdf\xa3\x9f\x42\x82\x84webm", ".avif": bytes(4) + b"ftypavif", ".mov": bytes(4) + b"ftypqt  ", ".wmv": b"\x30\x26\xb2\x75\x8e\x66\xcf\x11"}
        for ext, head in heads.items():
            (root / "x").write_bytes(head + bytes(64))
            self.assertEqual(media.sniff(root / "x"), ext)
        with self.assertRaises(ValueError):                                                     # a picture is not a video
            media.settle(root / "x", root / "out", "v", video=False)
        if not media.find_ffmpeg():
            self.skipTest("no ffmpeg")
        src = root / "clip.avi"
        subprocess.run([media.find_ffmpeg(), "-v", "error", "-f", "lavfi", "-i", "testsrc=size=63x48:rate=10", "-t", "1", "-c:v", "mjpeg", src], check=True)
        out = media.settle(src, root / "videos", "clip", video=True)
        self.assertEqual((out.name, media.sniff(out), src.exists()), ("clip.mp4", ".mp4", True))     # made MP4, the player's file kept


class Server(Made):
    def test_a_reload_gives_the_page_back_where_it_was(self):
        from hub.server import serve
        server, url, api = serve()
        try:
            token = re.search(r'TOKEN = "([^"]+)"', urllib.request.urlopen(url).read().decode("utf-8")).group(1)

            def call(name, args):
                req = urllib.request.Request(url + "api/" + name, json.dumps(args).encode(), {"X-Token": token})
                return json.loads(urllib.request.urlopen(req).read())["result"]
            here = {"hash": "#/gallery/nes/dq1", "store": {"hub.gallery": "nes/dq1"}, "view": {"name": "gallery", "kind": "monsters"}}
            call("ping", here)
            self.assertEqual(api.here, here, "the page tells the hub where it is with its pings")
            api.resume = here                                   # (the hub started again with it: --resume)
            self.assertEqual((call("resume", {}), call("resume", {})), (here, None), "given back once, to the first page")
        finally:
            server.shutdown()
            server.server_close()

    def test_its_window_kept_by_hub_main(self):
        """Its page in hub/__main__.py's window: the window brought in front when a port asks for the hub, the
        question asked before it closes, its close; the hub in the browser or back in its window (started again so)."""
        from hub.server import Api
        api, asked = Api(), []
        api.reload = lambda: asked.append(api.switch_to)
        api.call("goto", {"hash": "#/library"})
        self.assertEqual((api.call("shell", {}), api.call("shell", {})), ({"front": True, "devtools": False}, {"front": False, "devtools": False}))
        api.mode = "app"
        with mock.patch.dict(os.environ, {"DQ_HUB_SHELL": "1"}):                   # (F1: its developer tools, once)
            self.assertTrue(api.call("devtools", {}))
        self.assertEqual((api.call("shell", {})["devtools"], api.call("shell", {})["devtools"]), (True, False))
        api.mode = "browser"
        self.assertFalse(api.call("devtools", {}), "the browser: its own tools")
        self.assertEqual(api.call("close_question", {}), "", "no task running: nothing to ask")
        self.assertTrue(api.call("hub_switch", {"hash": "#/settings", "to": "browser"}))
        self.assertFalse(api.call("hub_switch", {"to": "elsewhere"}))
        time.sleep(0.2)
        self.assertEqual((asked, api.here), (["browser"], {"hash": "#/settings"}))
        api.call("quit", {})
        self.assertTrue(api.quit.is_set())

    def test_a_picture_kept_by_the_browser(self):
        """A picture the page has already: 304, nothing sent again; its tag changes with the file."""
        from hub.server import serve
        art = sources.DATA / "artwork"
        art.mkdir(parents=True)
        (art / "x.png").write_bytes(b"\x89PNG one")
        server, url, _ = serve(warm=False)
        try:
            first = urllib.request.urlopen(url + "art/x.png")
            tag = first.headers["ETag"]
            self.assertEqual((first.read(), first.headers["Cache-Control"]), (b"\x89PNG one", "no-cache"))
            with self.assertRaises(urllib.error.HTTPError) as again:
                urllib.request.urlopen(urllib.request.Request(url + "art/x.png", headers={"If-None-Match": tag}))
            self.assertEqual(again.exception.code, 304)
            (art / "x.png").write_bytes(b"\x89PNG two!")
            self.assertEqual(urllib.request.urlopen(urllib.request.Request(url + "art/x.png", headers={"If-None-Match": tag})).read(), b"\x89PNG two!")
        finally:
            server.shutdown()
            server.server_close()

    def test_the_warm_up_after_the_pages_calls(self):
        """The warm-up waits for the page's calls to be over for a second (Api.idle)."""
        from hub.server import Api
        api, done = Api(), []
        api.asked(1)
        t = threading.Thread(target=lambda: (api.idle(), done.append(time.time())))
        t.start(); time.sleep(0.5)
        self.assertEqual(done, [], "a call under way")
        end = time.time(); api.asked(-1); t.join(5)
        self.assertGreaterEqual(done[0] - end, 0.9)

    def test_the_hub_closes_with_its_page(self):
        """The page's goodbye, its token in the address: the hub closes a few seconds after it, unless a page
        pings again (a reload); without a console, no page for two minutes closes it too."""
        from hub import server as hub_server
        server, url, api = hub_server.serve(warm=False)
        try:
            token = re.search(r'TOKEN = "([^"]+)"', urllib.request.urlopen(url).read().decode("utf-8")).group(1)
            with self.assertRaises(urllib.error.HTTPError):
                urllib.request.urlopen(urllib.request.Request(url + "api/bye?t=nope", b"", method="POST"))
            urllib.request.urlopen(urllib.request.Request(url + "api/bye?t=" + token, b"", method="POST"))
            self.assertIsNotNone(api.bye)
            now = time.time()
            api.last_ping, api.bye = now - 10, now - 7
            self.assertTrue(hub_server._bye_given(api, now - 30, True, None), "closed, nothing pinged since")
            api.last_ping = now - 1
            self.assertFalse(hub_server._bye_given(api, now - 30, True, None), "a page came back")
            api.last_ping, api.bye = None, None
            self.assertFalse(hub_server._bye_given(api, now - 300, True, None), "a console: it waits for its page")
            self.assertTrue(hub_server._bye_given(api, now - 300, False, None), "no console and no page: nobody sees it")
        finally:
            server.shutdown()
            server.server_close()

    def test_the_tasks_stopped_when_it_closes(self):
        """The hub closing stops its tasks and waits for them; a game being launched goes on."""
        from hub import jobs
        seen = []

        def task(job):
            while True:
                job.progress(None, "working")
                time.sleep(0.02)

        def game(job):
            for _ in range(15):
                time.sleep(0.02)
            seen.append("launched")
        a, b = jobs.start("Download", task), jobs.start("Play", game, lasting=True)
        self.assertIn("Download", jobs.busy())
        self.assertNotIn("Play", jobs.busy())
        jobs.stop_all(wait=2)
        self.assertEqual(jobs.status(a)["state"], "cancelled")
        time.sleep(0.4)
        self.assertEqual((jobs.status(b)["state"], seen), ("done", ["launched"]))

    def test_the_page_and_its_calls(self):
        from hub.server import serve
        server, url, _ = serve()
        try:
            page = urllib.request.urlopen(url).read().decode("utf-8")
            token = re.search(r'TOKEN = "([^"]+)"', page).group(1)

            def call(name, args, tok=token):
                req = urllib.request.Request(url + "api/" + name, json.dumps(args).encode(), {"X-Token": tok})
                return json.loads(urllib.request.urlopen(req).read())
            self.assertEqual(call("summary", {"game": "mobile/dq5", "language": "fr-fr"})["result"]["total"], 3)
            self.assertFalse(call("detail", {"game": "mobile/dq5", "language": "fr-fr", "key": "nope"})["ok"])
            from hub import games
            st = games.status("mobile/dq5")                                             # no game file in the made-up data folder
            self.assertEqual((st["play"], st["missing"], st["patch_languages"]), (False, ["base.apk", "split_config.arm64_v8a.apk", "split_UnityDataAssetPack.apk"], []))
            jid = call("job", {"task": "patch", "game": "mobile/dq5", "code": "fr-fr"})["result"]
            for _ in range(50):
                job = call("job_status", {"id": jid})["result"]
                if job["state"] != "running":
                    break
                time.sleep(0.1)
            self.assertEqual(job["state"], "error")
            self.assertIn("files missing", job["error"])
            root = Path(self.tmp.name)                                                  # a gameplay video, given whole or in parts
            clip = root / "clip.mp4"
            clip.write_bytes(bytes(4) + b"ftypisom" + bytes(range(12, 256)) + bytes(range(256)) * 39)      # (an MP4 by its first bytes)
            self.assertEqual(call("import_videos", {"platform": "nes", "game": "dq1", "paths": [str(clip)]})["result"], ["clip.mp4"])
            info = call("game", {"platform": "nes", "game": "dq1"})["result"]
            self.assertEqual((info["videos"], info["region"], info["description"], info["languages"][0]["name"]), (["clip.mp4"], "na", "dq1", "English (US)"))
            whole = urllib.request.urlopen(url + "art/nes/dq1/videos%2Fclip.mp4")
            self.assertEqual((whole.status, len(whole.read())), (200, 10240))
            part = urllib.request.urlopen(urllib.request.Request(url + "art/nes/dq1/videos/clip.mp4", headers={"Range": "bytes=256-511"}))
            self.assertEqual((part.status, part.headers["Content-Range"], part.read()), (206, "bytes 256-511/10240", bytes(range(256))))
            self.assertFalse(call("import_videos", {"platform": "nes", "game": "dq1", "paths": [str(root / "x.avi")]})["ok"])
            png = root / "box.png"                                                      # a game's pictures: imported, put in its folder by hand, deleted
            png.write_bytes(b"\x89PNG")
            self.assertEqual(call("import_artwork", {"platform": "nes", "game": "dq1", "kind": "cover", "paths": [str(png)]})["result"], {"cover": "cover.png"})
            folder = Path(info["art_folder"]); (folder / "logo.jpg").write_bytes(b"x"); (folder / "icon.en.webp").write_bytes(b"x")
            self.assertEqual(call("game", {"platform": "nes", "game": "dq1"})["result"]["artwork"], {"cover": "cover.png", "logo": "logo.jpg", "icon.en": "icon.en.webp"})
            self.assertEqual(call("delete_artwork", {"platform": "nes", "game": "dq1", "kind": "icon.en"})["result"], {"cover": "cover.png", "logo": "logo.jpg"})
            self.assertEqual(call("delete_artwork", {"platform": "nes", "game": "dq1", "kind": "cover"})["result"], {"logo": "logo.jpg"})
            (folder / "cover.fr-fr.jpg").write_bytes(b"x")                              # a language's own box (its country's)
            self.assertEqual(call("game", {"platform": "nes", "game": "dq1"})["result"]["artwork"], {"cover.fr-fr": "cover.fr-fr.jpg", "logo": "logo.jpg"})
            self.assertEqual(call("import_artwork", {"platform": "nes", "game": "dq1", "kind": "net.de-de", "paths": [str(png)]})["result"]["net.de-de"], "net.de-de.png")
            self.assertEqual(call("delete_artwork", {"platform": "nes", "game": "dq1", "kind": "cover.fr-fr"})["result"], {"net.de-de": "net.de-de.png", "logo": "logo.jpg"})
            self.assertFalse(call("import_artwork", {"platform": "nes", "game": "dq1", "kind": "cover.xx-yy", "paths": [str(png)]})["ok"])
            (folder / "net.de-de.png").unlink()
            self.assertFalse((folder / "cover.png").exists() or (folder / "icon.ja.webp").exists()); self.assertTrue(png.is_file())          # (the file given stays)
            for kind in ("videos", "cover.xx", "../cover"):
                self.assertFalse(call("delete_artwork", {"platform": "nes", "game": "dq1", "kind": kind})["ok"], kind)
            with self.assertRaises(urllib.error.HTTPError):
                call("summary", {}, tok="wrong")
            with self.assertRaises(urllib.error.HTTPError):
                urllib.request.urlopen(url + "../translation/pack.py")
        finally:
            server.shutdown()
            server.server_close()


class FakePhone(hub_phone.Phone):
    """A phone of made-up files, answering the adb commands the hub sends (hub.phone.Phone.cmd)."""
    def __init__(self, files, installed=True):
        self.model, self.files, self.installed, self.sent = "Made-up phone", dict(files), installed, []

    def cmd(self, *args, timeout=120, on_line=None):
        self.sent.append(args)
        a = list(args)
        if a[0] == "pull":
            data = self.files.get(a[1])
            if data is None:
                return 1, "error: remote object does not exist"
            Path(a[2]).mkdir(parents=True, exist_ok=True)
            (Path(a[2]) / a[1].rsplit("/", 1)[-1]).write_bytes(data)
            return 0, "1 file pulled"
        if a[0] == "push":
            self.files[a[2]] = Path(a[1]).read_bytes()
            return 0, "1 file pushed"
        if a[0] == "uninstall":
            self.installed = False
            self.files = {k: v for k, v in self.files.items() if "/Android/data/" not in k}
            return 0, "Success"
        if a[0] == "install-multiple":
            self.installed = True
            return 0, "Success"
        if a[:2] == ["shell", "ls"]:
            names = {k.rsplit("/", 1)[1]: len(v) for k, v in self.files.items() if k.rsplit("/", 1)[0] == a[3]}
            if not names and not self.installed:
                return 1, f"ls: {a[3]}: No such file or directory"
            return 0, "\n".join(f"-rw-rw---- 1 u0 ext {size} 2026-11-24 10:00 {n}" for n, size in names.items())
        if a[:2] == ["shell", "stat"]:
            return (0, str(len(self.files[a[4]]))) if a[4] in self.files else (1, "No such file")
        if a[:3] == ["shell", "pm", "path"]:
            return 0, "package:/data/app/x/base.apk" if self.installed else ""
        return 0, ""


class Phone(Made):
    """The phone steps of the hub on a made-up phone: back up, install (with its backup), send back, phone <-> PC port."""
    def test_backup_install_restore_and_transfers(self):
        from hub import games, jobs, phone
        root, remote = Path(self.tmp.name), phone.REMOTE_SAVES.format(pkg=phone.PACKAGES[5])
        fake = FakePhone({f"{remote}/data1.dat": b"one", f"{remote}/data2.dat": b"two", f"{remote}/other.txt": b"x"})
        saved = (phone.connect, phone.sign, games.build, phone.port_saves_dir)
        apks = root / "signed"
        apks.mkdir()
        for name in ("base.apk", "split_UnityDataAssetPack.apk"):
            (apks / name).write_bytes(b"apk")
        phone.connect, phone.sign = (lambda: fake), (lambda job, folder, out: sorted(apks.glob("*.apk")))
        games.build = lambda game, code, out, log=None: out
        phone.port_saves_dir = lambda n: root / "port" / f"dq{n}"
        try:
            job = jobs.Job("test")
            first = phone.backup_saves(job, 5, "by hand")
            self.assertEqual(phone.backups(5)[0]["files"], ["data1.dat", "data2.dat"])
            phone.install(job, 5, "fr-fr")
            names = [b["name"] for b in phone.backups(5)]
            self.assertEqual((len(names), phone.backups(5)[0]["reason"]), (2, "before installation"))
            self.assertIn(("uninstall", phone.PACKAGES[5]), fake.sent)
            self.assertEqual([a[0] for a in fake.sent if a[0] in ("uninstall", "install-multiple")], ["uninstall", "install-multiple"])
            self.assertEqual(fake.files, {})                                                 # the logs went with the game
            fake.installed = False
            with self.assertRaisesRegex(RuntimeError, "start it once"):
                phone.restore_saves(job, 5, first)
            fake.installed = True                                                            # started once
            self.assertEqual(phone.restore_saves(job, 5, first), 2)
            self.assertEqual(fake.files[f"{remote}/data2.dat"], b"two")
            (root / "port" / "dq5").mkdir(parents=True)
            (root / "port" / "dq5" / "data1.dat").write_bytes(b"pc")
            self.assertEqual(phone.phone_to_pc(job, 5, first), 2)
            self.assertEqual((root / "port" / "dq5" / "data1.dat").read_bytes(), b"one")
            self.assertEqual([f.read_bytes() for f in (root / "port" / "dq5").glob("before_import_*/data1.dat")], [b"pc"])
            (root / "port" / "dq5" / "data1.dat").write_bytes(b"pc2")
            phone.pc_to_phone(job, 5)
            self.assertEqual(fake.files[f"{remote}/data1.dat"], b"pc2")
            self.assertEqual(phone.backups(5)[0]["device"], "PC")
        finally:
            phone.connect, phone.sign, games.build, phone.port_saves_dir = saved

    def test_jobs(self):
        from hub import jobs

        def slow(job, n):
            for i in range(n):
                job.log(f"step {i}")
                time.sleep(0.05)
            return n
        def wait(jid):
            for _ in range(100):
                if jobs.status(jid)["state"] != "running":
                    return jobs.status(jid)
                time.sleep(0.05)
        self.assertEqual(wait(jobs.start("ok", slow, 2))["result"], 2)
        jid = jobs.start("long", slow, 1000)
        time.sleep(0.1)
        jobs.cancel(jid)
        self.assertEqual(wait(jid)["state"], "cancelled")
        st = wait(jobs.start("bad", lambda job: 1 / 0))
        self.assertEqual((st["state"], st["error"]), ("error", "division by zero"))


class Ports(Made):
    """The settings of the ports: read with their defaults, one key written, the others kept, wrong values refused."""
    def test_settings(self):
        from hub import ports
        root = Path(self.tmp.name)
        saved = (ports.DQ456, ports.DW)
        ports.DQ456, ports.DW = root / "dq456", root / "dw"
        try:
            (root / "dq456" / "data" / "settings").mkdir(parents=True)
            (root / "dq456" / "data" / "settings" / "settings.json").write_text('{"msaa": 2, "keys": {"a": 1}}', "utf-8")
            st = {i["key"]: i["value"] for s in ports.settings("mobile/dq5")["sections"] for i in s["items"]}
            self.assertEqual((st["msaa"], st["music_volume"]), (2, 1.0))
            self.assertNotIn("battle_speed", st)                                   # (the games' own rules stay in the games)
            ports.set_setting("mobile/dq5", "music_volume", 0)
            ports.set_setting("mobile/dq5", "brightness", 9)
            d = json.loads((root / "dq456" / "data" / "settings" / "settings.json").read_text("utf-8"))
            self.assertEqual((d["music_volume"], d["brightness"], d["keys"]), (0.0, 1.5, {"a": 1}))
            self.assertIsInstance(d["music_volume"], float)
            with self.assertRaises(ValueError):
                ports.set_setting("mobile/dq5", "msaa", 3)
            with self.assertRaises(ValueError):
                ports.set_setting("mobile/dq5", "difficulty", 1)
            ports.set_setting("nes/dq1", "sound.volume", 40)
            self.assertEqual(json.loads((root / "dw" / "data" / "settings.json").read_text("utf-8")), {"sound": {"volume": 40}})
            # (a volume's mute button: its sound cut, the volume kept)
            ports.set_setting("nes/dq1", "sound.pulse1_enabled", False)
            ports.set_setting("mobile/dq5", "music_enabled", False)
            sound = {i["key"]: i for i in ports.settings("nes/dq1")["sections"][1]["items"]}
            self.assertEqual((sound["sound.pulse1"]["mute"], sound["sound.volume"]["mute"]["on"]), ({"key": "sound.pulse1_enabled", "on": False}, True))
            self.assertNotIn("sound.enabled", sound)                                # (no "Sound: Yes / No" line any more)
            self.assertFalse({i["key"]: i for i in ports.settings("mobile/dq5")["sections"][1]["items"]}["music_volume"]["mute"]["on"])
            with self.assertRaises(ValueError):
                ports.set_setting("mobile/dq5", "sound.pulse1_enabled", False)
            # (the keys: from the sheet too; a key leaves the action that had it, as in the ports)
            c = ports.set_key("nes/dq1", "a", 1, "Z")
            keys = json.loads((root / "dw" / "data" / "settings.json").read_text("utf-8"))["keys"]
            self.assertEqual((keys["a"], keys["up"]), (["SPACE", "Z"], ["UP", "W"]))
            self.assertEqual(c["sections"][2]["actions"][0]["keys"], ["SPACE", "Z", None])
            self.assertEqual([s["key"] for s in c["sections"][1]["speeds"]], ["speed.accelerator", "speed.battle"])
            ports.set_key("nes/dq1", "a", 0, None)
            self.assertEqual(json.loads((root / "dw" / "data" / "settings.json").read_text("utf-8"))["keys"]["a"], ["Z"])
            with self.assertRaises(ValueError):
                ports.set_key("nes/dq1", "a", 0, "_3")                              # (the digits: the savestates)
            ports.reset_keys("nes/dq1")
            self.assertEqual(json.loads((root / "dw" / "data" / "settings.json").read_text("utf-8"))["keys"]["a"], ["SPACE"])
            c = ports.set_key("mobile/dq6", "map", 1, "SPACE")
            keys = json.loads((root / "dq456" / "data" / "settings" / "settings.json").read_text("utf-8"))["keys"]
            self.assertEqual((keys["map"], keys["A"]), (["M", "SPACE"], [None, None]))
            self.assertIn("extra", [a["id"] for s in c["sections"] for a in s["actions"]])        # (DQ VI's vehicle)
            self.assertNotIn("extra", [a["id"] for s in ports.controls("mobile/dq5")["sections"] for a in s["actions"]])
            with self.assertRaises(ValueError):
                ports.set_key("mobile/dq6", "map", 0, "ESCAPE")
            with self.assertRaises(ValueError):
                ports.set_setting("nes/dq1", "game.exp_rate", 1.5)
        finally:
            ports.DQ456, ports.DW = saved


class Languages(Made):
    """The language list, the hub's own texts as language packs, a new language for a game, the order of the projects."""
    def test_languages_and_hub_texts(self):
        from hub import games, library
        codes = [x["code"] for x in sources.languages()]
        self.assertTrue({"fr-fr", "en-us", "ja-jp", "zh-cn", "zh-tw", "ko-kr", "ar-sa"} <= set(codes))
        self.assertTrue(all(re.fullmatch(r"[a-z]{2}-[a-z]{2}", c) for c in codes))
        saved = pack.PACKS
        pack.PACKS = library.PACKS = Path(__file__).resolve().parents[1] / "packs"
        try:
            en, fr = library.ui_texts("en-us"), library.ui_texts("fr-fr")
            self.assertEqual(set(en), set(fr))
            self.assertEqual(fr["nav.library"], "Bibliothèque")
            self.assertEqual(library.ui_texts("xx-xx")["nav.library"], en["nav.library"])          # unknown: English
            for lang in library.ui_languages():                                                    # every key, the {codes} kept
                texts = library.ui_texts(lang["code"])
                for k, v in en.items():
                    self.assertEqual(sorted(re.findall(r"\{[a-z_]+\}", texts[k])), sorted(re.findall(r"\{[a-z_]+\}", v)), (lang["code"], k))
        finally:
            pack.PACKS = library.PACKS = saved
        self.assertEqual(games.launch_command(r"C:\Projet DQ\launch_dw.bat", [r"C:\Projet DQ\rom.nes"]),
                         'cmd /c ""C:\\Projet DQ\\launch_dw.bat" "C:\\Projet DQ\\rom.nes""')

    def test_add_language_and_order(self):
        w = workshop.Workshop()
        order = [p["game"] for p in w.projects()]
        self.assertLess(order.index("nes/dq1"), order.index("mobile/dq4"))
        self.assertLess(order.index("mobile/dq4"), order.index("mobile/dq5"))
        self.assertEqual(order[-1], sources.HUB)
        w.add_language("nes/dq1", "de-de")
        p = Pack.load(pack_path("nes/dq1", "de-de"))
        self.assertEqual((p.official, set(p.texts.values())), (None, {None}))
        with self.assertRaises(FileExistsError):
            w.add_language("nes/dq1", "de-de")
        with self.assertRaises(ValueError):
            w.add_language("nes/dq1", "xx-yy")


class Launch(Made):
    """A game launched without a console: the launcher's lines and steps followed, the end at the game's window or at
    its error."""
    def test_watch_launch(self):
        import subprocess, sys
        from hub import games, jobs
        root = Path(self.tmp.name)
        script = root / "launcher.py"
        script.write_text("import time, sys\nprint(' Installing the modules (once only)...', flush=True)\ntime.sleep(0.4)\n"
                          "print('Game: APK files in x', flush=True)\ntime.sleep(0.4)\nopen(sys.argv[1], 'w').close()\ntime.sleep(5)\n")
        log, flag = root / "out.log", root / "window"
        with open(log, "w") as out:
            proc = subprocess.Popen([sys.executable, str(script), str(flag)], stdout=out, stderr=subprocess.STDOUT)
        job = jobs.Job("play")
        steps = []
        progress = job.progress
        job.progress = lambda f=None, text="": (steps.append(text), progress(f, text))
        self.assertEqual(games.watch_launch(job, proc, log, flag.exists, "ok"), "ok")
        proc.kill()
        self.assertEqual(steps, ["@modules", "@start", "@window"])
        self.assertIn("Game: APK files in x", [l["text"] for l in job.lines])
        with open(log, "w") as out:                                          # an error: its last lines
            proc = subprocess.Popen([sys.executable, "-c", "print('No ROM found.'); raise SystemExit(1)"], stdout=out, stderr=subprocess.STDOUT)
        with self.assertRaisesRegex(RuntimeError, "No ROM found"):
            games.watch_launch(jobs.Job("play"), proc, log, lambda: False, "ok")

    def test_mobile_languages_from_one_copy(self):
        """DQ IV-VI: one folder of original files; the published languages played from it, the others patched from it by
        the port at each start (it asks the hub: python -m hub.games)."""
        import contextlib, io
        from hub import games, library
        folder = sources.mobile_dir(5)
        folder.mkdir(parents=True)
        for f in games.APK_FILES:
            (folder / f).write_bytes(b"x")
        published = ["en-us", "ja-jp", "ko-kr", "zh-tw", "zh-cn"]
        self.assertEqual(games.official_languages("mobile/dq5"), published)
        info = library.game_info("mobile", "dq5")
        self.assertEqual([(x["code"], x["original"]) for x in info["languages"] if x["kind"] == "version"],
                         [("en-us", True), ("ja-jp", False), ("ko-kr", False), ("zh-tw", False), ("zh-cn", False)])
        self.assertEqual(games.patched_dir("mobile/dq5", "fr-fr"), sources.DATA / "cache" / "games" / "mobile" / "dq5" / "fr-fr")
        with self.assertRaisesRegex(ValueError, "neither a language of the game nor one the patch makes"):
            games.play(None, "mobile/dq5", "fr-fr")                                  # no DS ROM: no patch
        with self.assertRaisesRegex(OSError, "run on Windows"):
            games.play(None, "mobile/dq5", "ja-jp")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(games.main(["languages", "mobile/dq5"]), 0)
        self.assertEqual(json.loads(out.getvalue()), {"official": published, "patch": {}})
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(games.main(["build", "mobile/dq5", "fr-fr"]), 1)
        self.assertIn("the patch failed", err.getvalue())


if __name__ == "__main__":
    unittest.main()
