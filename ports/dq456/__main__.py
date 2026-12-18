"""`python -m ports.dq456` launches the game; `--game dq5` (or the environment variable DQ_GAME) chooses which one (see games.py).

The game is chosen BEFORE the rest of the port is imported: paths.py computes its folders at import time. The exit code is the one of `main`
(1: the game stopped on an error, 3: this version does not run this game), read by the launchers."""
import os
import sys

from ports.dq456 import games as GM

_game = GM.game_from_argv(sys.argv[1:])
try: GM.profile(_game)
except ValueError as ex:
    print('Game: %s' % ex, flush=True)
    sys.exit(2)
if _game: os.environ[GM.ENV] = _game.strip().lower()

from ports.dq456.main import main      # noqa: E402 (after the choice of the game)


def leave(code):
    """The game closed: its process ends, nothing of it left running. The threads still at work (a
    background pool's task, the sound's) get a few seconds to finish, then the process ends whatever they do."""
    import threading
    import time
    end = time.monotonic() + 3
    for t in threading.enumerate():
        if t is not threading.main_thread() and not t.daemon:
            t.join(max(0.0, end - time.monotonic()))
    for f in (sys.stdout, sys.stderr):
        try:
            f.flush()
        except Exception:
            pass
    os._exit(code if isinstance(code, int) else 0 if code is None else 1)


leave(main())
