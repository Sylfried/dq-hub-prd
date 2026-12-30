"""The randomizer's musics: each looping music of the places and the battles plays in the place of another, the same one until the end of the adventure (the seed's); none keeps its own.
The jingles, the title, the start menu's music and the endings (none of them loops, but the start menu's) stay as they are; the loops the game never plays are drawn too."""
from random import Random

UNCHANGED, SHUFFLED = 0, 1
MUSICS = {'dq4': (2, 3, 5, 7, 9, 11, 12, *range(14, 34), 51),
          'dq5': (*range(3, 21), *range(22, 32)),
          'dq6': (*range(3, 22), *range(23, 30), 31, 47)}          # BGM<n>.akb, those with a loop


def plan_for_code(code, game):
    """{music of the game: the one played instead}, for a game's seed code; {} without the randomizer or with "Musics" unchanged."""
    from ports.dq456.randomizer import seed as SD
    s = SD.parse(code) if code else None
    if not s or s['options'].get('musics', UNCHANGED) == UNCHANGED: return {}
    drawn = list(MUSICS[game]); Random('musics %d' % s['number']).shuffle(drawn)
    return dict(zip(drawn, drawn[1:] + drawn[:1]))
