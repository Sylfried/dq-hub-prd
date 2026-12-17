"""A title screen made in the hub's Studio put into the game: the port shows it instead of the ROM's, and
the patched ROM (patched_rom.py) carries it, when the hub asks for it (its option for each game mode).

The Studio keeps a title screen a language (data/studio/nes.dq1/<code>.json: its layers, frames and elements, PNG pictures).
Its first frame, flattened as the Studio shows it (the layers shown, their opacity, their elements), becomes what the game
draws: DoIntroGFX writes the name table and its attributes from IntroGFXTbl (bank 0), its tiles CHR bank 0, its colours
IntroPalTbl1 (the text hidden, until the music's sign or Start) and IntroPalTbl2 (bank 2). The dragon and the starbursts
stay the game's own sprites, over it: the Studio's other frames (their animation) are not the game's; where the dragon is drawn
black in the Studio's picture (its frames are the game's, the dragon in them), the game's title behind it.

The NES's rules: a colour of the console (the nearest when not), 4 colours by 16x16 area (black, the backdrop, and 3 of one
of 4 palettes), the tiles of CHR bank 0 (the game's own where they are the same; the others in the tiles of the original
title, the letters and the credits' tiles kept: the credits show bank 0's letters, the last battle a copy of the original
bank), the name table in the room of IntroGFXTbl. What breaks a rule is said (TitleError)."""

import json
from pathlib import Path

import numpy as np

from . import patched_rom, texts, translation

W, H = 256, 240
PAL1, PAL2 = 0xBDF1, 0xBDFF           # IntroPalTbl1, IntroPalTbl2 (bank 2): 4 palettes of 3 colours each
PAL_BANK = 2
DRAGON, DRAGON_SPRITES, SPRITE_TILES = 0xBE0B, 9, 3 * 256     # DrgSprites (bank 2: y, tile, attributes, x); CHR bank 3
BACKDROP = 0x0F                       # SetBlackBackDrop
FOLDER = None                         # the hub's Studio folder of the game (--studio): a title screen a language

_CACHE = {}


class TitleError(ValueError):
    """The Studio's title screen breaks a rule of the NES or of the game's room: `kind` (size, colours, palettes, tiles, room)
    and its `values`, for the hub to say it in its language."""

    def __init__(self, kind, message, **values):
        super().__init__(message)
        self.kind, self.values = kind, values


# --- the Studio's file ---
def picture(path):
    """The first frame of a Studio title screen, flattened -> (240, 256, 4) RGBA."""
    import base64
    import io
    from PIL import Image
    d = json.loads(Path(path).read_text("utf-8"))
    if (d.get("w"), d.get("h")) != (W, H) or not d.get("frames"):
        raise TitleError("size", f"a title screen of {W} x {H} pixels is needed", w=W, h=H)
    layers = d.get("layers") or [{"id": 1}]
    frame = d["frames"][0]
    cels = frame.get("cels") or {str(layers[0]["id"]): frame.get("png")}
    image = lambda url: Image.open(io.BytesIO(base64.b64decode(url.split(",", 1)[1]))).convert("RGBA")   # noqa: E731
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    for layer in layers:
        if layer.get("hidden"):
            continue
        part = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        if cels.get(str(layer["id"])):
            part = Image.alpha_composite(part, image(cels[str(layer["id"])]).crop((0, 0, W, H)))
        for item in frame.get("items", []):
            if item.get("layer", layers[0]["id"]) == layer["id"]:
                over = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                over.paste(image(item["png"]), (item["x"], item["y"]))
                part = Image.alpha_composite(part, over)
        opacity = layer.get("opacity", 100)
        if opacity < 100:
            a = np.array(part)
            a[..., 3] = (a[..., 3].astype(np.uint16) * opacity // 100).astype(np.uint8)
            part = Image.fromarray(a)
        out = Image.alpha_composite(out, part)
    return np.array(out)


# --- what the game has ---
def game_parts(prg, tiles):
    """What the conversion needs of the ROM (PRG0; `tiles`: the CHR's, (count, 8, 8)): {tiles: bank 0's 256 tiles, pal1, pal2:
    12 bytes, attrs: {(block row, block column): palette} of the original title, reserved: the tiles to keep, behind: (where the
    dragon is, the original title there), table: its name table, ptr: IntroGFXTbl's address}."""
    bank0, bank2 = prg[:0x4000], prg[PAL_BANK * 0x4000:(PAL_BANK + 1) * 0x4000]
    ptr = bank0[patched_rom.TITLE_PTR - 0x8000] | (bank0[patched_rom.TITLE_PTR - 0x8000 + 1] << 8)
    table, o = bytearray(), ptr - 0x8000
    while len(table) < 0x400:                     # (the original name table: its areas' palettes)
        b = bank0[o]
        o += 1
        if b == patched_rom.REPEAT:
            table += bytes((bank0[o + 1],)) * bank0[o]
            o += 2
        elif b != patched_rom.ROW_END:
            table.append(b)
    attrs = {(r, c): _attr(table, r, c) for r in range(H // 16) for c in range(W // 16)}
    reserved = set(patched_rom.TITLE_LETTERS.values()) | set(patched_rom.TITLE_EXTRA) | _credit_tiles(prg)
    pal2 = bytes(bank2[PAL2 - 0x8000:PAL2 - 0x8000 + 12])
    dragon = np.zeros((H, W), bool)
    for i in range(DRAGON_SPRITES):
        y, tile, attr, x = bank2[DRAGON - 0x8000 + 4 * i:DRAGON - 0x8000 + 4 * i + 4]
        pixels = np.asarray(tiles[SPRITE_TILES + tile])[::-1 if attr & 0x80 else 1, ::-1 if attr & 0x40 else 1]
        area = dragon[y + 1:y + 9, x:x + 8]
        area |= pixels[:area.shape[0], :area.shape[1]] != 0
    return {"tiles": np.asarray(tiles[:256]), "pal1": bytes(bank2[PAL1 - 0x8000:PAL1 - 0x8000 + 12]), "pal2": pal2, "attrs": attrs,
            "reserved": reserved, "behind": (dragon, render(table, tiles[:256], pal2)), "table": bytes(table), "ptr": ptr}


def _attr(table, block_row, block_col):
    byte = table[960 + block_row // 2 * 8 + block_col // 2]
    return (byte >> ((block_row % 2) * 4 + (block_col % 2) * 2)) & 3


def _credit_tiles(prg):
    """The tiles the end credits show (EndCreditDat, bank 1): bank 0's, kept."""
    bank1, out = prg[0x4000:0x8000], set()
    o, end = patched_rom.CREDITS - 0x8000, texts.CREDITS_END - 0x8000
    while o < end:
        o += 2
        while bank1[o] not in (patched_rom.ROW_END, patched_rom.SCREEN_END):
            if bank1[o] == patched_rom.REPEAT:
                out.add(bank1[o + 2])
                o += 3
            else:
                out.add(bank1[o])
                o += 1
        o += 1
    return out


# --- the conversion ---
def _nes_codes(rgba, wanted):
    """Each pixel's console colour (its code, 0-63; the backdrop for black and transparent pixels): the same colour when the
    console has it (a code of the game's palettes first), else the nearest."""
    from .core.ppu import NES_COLOURS
    colours = np.asarray(NES_COLOURS, dtype=np.int32)[:64]
    black = {c for c in range(64) if not colours[c].any()}
    out = np.full(rgba.shape[:2], BACKDROP, dtype=np.uint8)
    seen = rgba[..., 3] >= 128
    flat = rgba[..., :3].reshape(-1, 3).astype(np.int32)
    keys = flat[:, 0] << 16 | flat[:, 1] << 8 | flat[:, 2]
    codes = {}
    for key in np.unique(keys[seen.ravel()]):
        rgb = np.array([key >> 16 & 255, key >> 8 & 255, key & 255])
        same = [c for c in range(64) if (colours[c] == rgb).all() and c != 0x0D]
        if same:
            code = min(same, key=lambda c: (c not in wanted, c))
        else:
            d = ((colours - rgb) ** 2).sum(axis=1)
            d[0x0D] = 1 << 30
            code = int(d.argmin())
        codes[int(key)] = BACKDROP if code in black else code
    pick = np.vectorize(lambda k: codes.get(int(k), BACKDROP), otypes=[np.uint8])
    out[seen] = pick(keys.reshape(rgba.shape[:2])[seen])
    return out, black


def _palettes(needs, originals, prefer):
    """{area: palette} and the 4 palettes (sets of colours) for the areas' colours `needs` ({area: frozenset}): the game's
    palettes where they hold an area's colours (its own palette first), the others made of the rest (`originals` None: all
    made). An area of black only keeps its palette. -> (assign, palettes, the palettes made) or None"""
    assign, pals = {}, {}
    for area, need in needs.items():
        fits = [p for p in range(4) if need <= originals[p]] if originals and need else []
        if fits:
            assign[area] = prefer[area] if prefer[area] in fits else fits[0]
            pals[assign[area]] = set(originals[assign[area]])
    free = [p for p in range(4) if p not in pals]
    made = {}
    for area in sorted((a for a in needs if a not in assign and needs[a]), key=lambda a: -len(needs[a])):
        need = needs[area]
        p = next((p for p, s in list(pals.items()) + list(made.items()) if need <= s), None)
        if p is None:
            p = next((p for p, s in made.items() if len(s | need) <= 3), None)
            if p is not None:
                made[p] |= need
        if p is None:
            if not free:
                return None
            p = free.pop(0)
            made[p] = set(need)
        assign[area] = p
    for area in needs:
        assign.setdefault(area, prefer[area])
    return assign, {**pals, **made}, set(made)


def convert(rgba, parts):
    """The game's data for a picture (240, 256, 4): {table: the 1024 bytes of the name table and its attributes, tiles: {index:
    (8, 8) 2-bit pixels} the new tiles of bank 0, pal1, pal2: 12 bytes}. TitleError when a rule of the NES is broken."""
    pal2, pal1 = parts["pal2"], parts["pal1"]
    wanted = set(pal2)
    codes, black = _nes_codes(np.asarray(rgba), wanted)
    if parts.get("behind"):                             # (the dragon drawn black: the game's sprite, the title behind it)
        where = parts["behind"][0] & (codes == BACKDROP)
        codes[where] = parts["behind"][1][where]
    originals = [frozenset(c for c in pal2[3 * p:3 * p + 3] if c not in black) for p in range(4)]
    needs = {}
    for r in range(H // 16):
        for c in range(W // 16):
            need = frozenset(int(x) for x in np.unique(codes[r * 16:r * 16 + 16, c * 16:c * 16 + 16])) - {BACKDROP}
            if len(need) > 3:
                raise TitleError("colours", f"more than 4 colours (black included) in the area of 16 x 16 pixels at x {c * 16}, y {r * 16}",
                                 x=c * 16, y=r * 16)
            needs[(r, c)] = need
    found = _palettes(needs, originals, parts["attrs"]) or _palettes(needs, None, parts["attrs"])
    if found is None:
        raise TitleError("palettes", "more colours than 4 palettes of 3 colours (and black) can hold")
    assign, sets, made = found
    pal2_new, pal1_new = bytearray(pal2), bytearray(pal1)
    for p in made:
        colours = sorted(sets[p]) or [BACKDROP]
        colours += [colours[0]] * (3 - len(colours))
        pal2_new[3 * p:3 * p + 3] = pal1_new[3 * p:3 * p + 3] = bytes(colours)
    # the tiles: the original title's tile there when it draws the cell's colours with its area's palette, else the game's
    # that does (the letters' first; not the blank tiles the patched ROM's letters take, patched_rom.TITLE_EXTRA), else a new
    # one, its colours numbered as that palette has them
    tiles, before = parts["tiles"], parts.get("table")
    order = sorted((i for i in range(256) if i not in patched_rom.TITLE_EXTRA), key=lambda i: (i not in parts["reserved"], i))
    known = {}
    for p in set(assign.values()):
        colour = np.array([BACKDROP] + list(pal2_new[3 * p:3 * p + 3]), dtype=np.uint8)
        for i in order:
            known.setdefault((p, colour[tiles[i]].tobytes()), i)
    table, new, cells = bytearray(1024), {}, {}
    for r in range(H // 8):
        for c in range(W // 8):
            p = assign[(r // 2, c // 2)]
            cell = codes[r * 8:r * 8 + 8, c * 8:c * 8 + 8]
            if before and before[r * 32 + c] not in patched_rom.TITLE_EXTRA and _attr(before, r // 2, c // 2) == p and \
                    (np.array([BACKDROP] + list(pal2_new[3 * p:3 * p + 3]), dtype=np.uint8)[tiles[before[r * 32 + c]]] == cell).all():
                table[r * 32 + c] = before[r * 32 + c]
                continue
            if (p, cell.tobytes()) in known:
                table[r * 32 + c] = known[(p, cell.tobytes())]
                continue
            numbers = {BACKDROP: 0}
            for k in range(3):
                numbers.setdefault(pal2_new[3 * p + k], k + 1)
            pattern = np.vectorize(lambda v: numbers.get(int(v), 0), otypes=[np.uint8])(cell)
            cells.setdefault(pattern.tobytes(), []).append(r * 32 + c)
            new[pattern.tobytes()] = pattern
    fresh = {i for v in cells.values() for i in v}
    kept = set(parts["reserved"]) | {table[i] for i in range(960) if i not in fresh}
    room = [i for i in range(256) if i not in kept]
    if len(new) > len(room):
        raise TitleError("tiles", f"{len(new)} new tiles of 8 x 8 pixels: CHR bank 0 has room for {len(room)}", n=len(new), room=len(room))
    placed = {}
    for (key, pattern), index in zip(new.items(), room):
        placed[index] = pattern
        for i in cells[key]:
            table[i] = index
    for r in range(8):                                      # (the attributes: an area of 32 x 32 pixels a byte)
        for c in range(8):
            byte = before[960 + r * 8 + c] if before else 0       # (the areas below the screen: as they were)
            for dr in range(2):
                for dc in range(2):
                    area = (2 * r + dr, 2 * c + dc)
                    if area in assign:
                        shift = dr * 4 + dc * 2
                        byte = (byte & ~(3 << shift)) | assign[area] << shift
            table[960 + r * 8 + c] = byte
    return {"table": bytes(table), "tiles": placed, "pal1": bytes(pal1_new), "pal2": bytes(pal2_new)}


def render(table, tiles, pal2):
    """What the game draws of the name table (240, 256) of console colours: the check of a conversion."""
    out = np.full((H, W), BACKDROP, dtype=np.uint8)
    for r in range(H // 8):
        for c in range(W // 8):
            p = _attr(table, r // 2, c // 2)
            pixels = tiles[table[r * 32 + c]]
            colour = np.array([BACKDROP] + list(pal2[3 * p:3 * p + 3]), dtype=np.uint8)
            out[r * 8:r * 8 + 8, c * 8:c * 8 + 8] = colour[pixels]
    return out


def build(path, prg, tiles, patched=False):
    """A Studio title screen made the game's (convert), its name table as IntroGFXTbl writes it (`stream`), checked against
    the room it may take: IntroGFXTbl's own (the patched ROM's: before its code for the last battle, patched_rom.boss_code)."""
    parts = game_parts(prg, tiles)
    out = convert(picture(path), parts)
    out["stream"] = patched_rom._run_length(out["table"])
    out["ptr"] = parts["ptr"]
    room = patched_rom.TITLE_END - parts["ptr"] - (patched_rom.boss_code().size if patched else 0)
    if len(out["stream"]) > room:
        raise TitleError("room", f"too detailed for the cartridge: its name table takes {len(out['stream'])} bytes, the game keeps {room}",
                         size=len(out["stream"]), room=room)
    return out


# --- in the port ---
def apply(tr, code):
    """The port (translation.Translation.apply, the ROM's copy as it is): the Studio's title screen of the language `code`, when
    the hub gave its folder and it has one."""
    if FOLDER is None or tr.japanese or tr.rom_crc != translation.PRG0:
        return
    path = Path(FOLDER) / f"{code}.json"
    if not path.is_file():
        return
    stamp = (str(path), path.stat().st_mtime_ns)
    if stamp not in _CACHE:
        try:
            tiles = np.concatenate([tr.tiles0, tr.machine.ppu.tiles[256:1024]])      # (bank 0 as the ROM has it; the dragon's, bank 3)
            _CACHE[stamp] = build(path, b"".join(bytes(b) for b in tr.banks), tiles)
        except (TitleError, OSError, ValueError, KeyError) as error:
            print(f"The Studio's title screen ({path.name}) cannot be shown: {error}")
            _CACHE[stamp] = None
    done = _CACHE[stamp]
    if done is None:
        return
    mapper, ppu = tr.machine.mapper, tr.machine.ppu
    bank0 = bytearray(mapper.prg_banks[0])
    o = done["ptr"] - 0x8000
    bank0[o:o + len(done["stream"])] = done["stream"]
    bank2 = bytearray(mapper.prg_banks[PAL_BANK])
    bank2[PAL1 - 0x8000:PAL1 - 0x8000 + 12] = done["pal1"]
    bank2[PAL2 - 0x8000:PAL2 - 0x8000 + 12] = done["pal2"]
    mapper.prg_banks[0], mapper.prg_banks[PAL_BANK] = bytes(bank0), bytes(bank2)
    for index, pixels in done["tiles"].items():
        ppu.tiles[index] = pixels
