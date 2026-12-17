"""Keyboard and gamepad -> the NES controller. Pure logic: the window passes key names (pyglet's `symbol_string`) and controller states.

The keys come from the settings (`settings.DEFAULTS["keys"]`). Letter keys are named by the character the keyboard layout gives, so
Z Q S D (AZERTY) and W A S D (QWERTY) both move with the default keys.
"""

from .core.nes import A, B, SELECT, START, UP, DOWN, LEFT, RIGHT

ACTION_BUTTONS = {"up": UP, "down": DOWN, "left": LEFT, "right": RIGHT, "a": A, "b": B, "start": START, "select": SELECT}

# pyglet Controller attribute -> NES button. The View button ("back") opens the port's menu.
PAD_BUTTONS = {"a": A, "b": B, "x": A, "y": B, "start": START}
STICK = 0.5                            # travel of the left stick that presses a direction


def key_map(keys):
    """{key name: NES button} from the "keys" settings."""
    return {name: ACTION_BUTTONS[action] for action, names in keys.items() if action in ACTION_BUTTONS for name in names}


def keyboard_buttons(held_names, mapping):
    """NES buttons pressed by the keys held (their names)."""
    buttons = 0
    for name in held_names:
        buttons |= mapping.get(name, 0)
    return buttons


def fast_held(held_names, keys):
    return any(name in keys["fast"] for name in held_names)


def pad_directions(controller):
    """UP / DOWN / LEFT / RIGHT held on a controller (d-pad or left stick)."""
    buttons = 0
    dx, dy = getattr(controller, "dpadx", 0) or 0, getattr(controller, "dpady", 0) or 0
    lx, ly = getattr(controller, "leftx", 0.0) or 0.0, getattr(controller, "lefty", 0.0) or 0.0
    if getattr(controller, "y_up", False):
        ly = -ly                        # SDL convention from here on: y positive downwards
    if dy > 0 or ly < -STICK:
        buttons |= UP
    if dy < 0 or ly > STICK:
        buttons |= DOWN
    if dx < 0 or lx < -STICK:
        buttons |= LEFT
    if dx > 0 or lx > STICK:
        buttons |= RIGHT
    return buttons


def pad_buttons(controller):
    """NES buttons pressed on a pyglet controller (buttons, d-pad, left stick)."""
    buttons = pad_directions(controller)
    for attribute, button in PAD_BUTTONS.items():
        if getattr(controller, attribute, False):
            buttons |= button
    return buttons


def pad_fast(controller):
    return (getattr(controller, "righttrigger", 0.0) or 0.0) > STICK


def pad_menu(controller):
    return bool(getattr(controller, "back", False))


def without_opposites(buttons):
    """Up + down or left + right at once (impossible on a NES pad): both are dropped."""
    if buttons & UP and buttons & DOWN:
        buttons &= ~(UP | DOWN)
    if buttons & LEFT and buttons & RIGHT:
        buttons &= ~(LEFT | RIGHT)
    return buttons
