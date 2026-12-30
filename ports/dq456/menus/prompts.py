"""Pictures of the gamepad buttons in the "Controls" menu (the keys are written there, each its name in a small window of the game's): Kenney "Input Prompts" (CC0, www.kenney.nl), 128 x 128 PNG files in
ports/dq456/assets/input_prompts (only the ones used here; licence: LICENSE.txt in that folder, THIRD_PARTY_NOTICES.md).

The gamepad inputs are positional (`PAD_A` = the bottom face button of any controller, see persistence/pad_inputs.py): the family of the connected controller decides the picture
('XB' Xbox, 'PS' PlayStation, 'NS' Nintendo Switch: its bottom button is printed "B"). An input with no picture keeps its text."""
import os

FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets', 'input_prompts')

_COMMON = ('PAD_UP', 'PAD_DOWN', 'PAD_LEFT', 'PAD_RIGHT', 'PAD_RS_UP', 'PAD_RS_DOWN', 'PAD_RS_LEFT', 'PAD_RS_RIGHT', 'PAD_LS_UP', 'PAD_LS_DOWN', 'PAD_LS_LEFT', 'PAD_LS_RIGHT')
DIRECTIONS = ('up', 'down', 'left', 'right')


def _family(prefix, dpad, stick, faces, rest):
    """(the left stick's pictures, `<prefix>_stick_l_<direction>`, are made from the right stick's by tools/make_stick_pictures.py)"""
    d = dict(zip(_COMMON, ['%s_%s' % (x, s) for x in (dpad, stick, prefix + '_stick_l') for s in DIRECTIONS]))
    d.update(zip(('PAD_A', 'PAD_B', 'PAD_X', 'PAD_Y'), faces)); d.update(rest)
    return d


PAD_FILES = {
    'XB': _family('xbox', 'xbox_dpad', 'xbox_stick_r', ('xbox_button_color_a', 'xbox_button_color_b', 'xbox_button_color_x', 'xbox_button_color_y'),
                  {'PAD_LB': 'xbox_lb', 'PAD_RB': 'xbox_rb', 'PAD_LT': 'xbox_lt', 'PAD_RT': 'xbox_rt', 'PAD_BACK': 'xbox_button_view', 'PAD_START': 'xbox_button_menu',
                   'PAD_L3': 'xbox_stick_l_press', 'PAD_R3': 'xbox_stick_r_press'}),
    'PS': _family('playstation', 'playstation_dpad', 'playstation_stick_r', ('playstation_button_color_cross', 'playstation_button_color_circle', 'playstation_button_color_square', 'playstation_button_color_triangle'),
                  {'PAD_LB': 'playstation_trigger_l1', 'PAD_RB': 'playstation_trigger_r1', 'PAD_LT': 'playstation_trigger_l2', 'PAD_RT': 'playstation_trigger_r2', 'PAD_BACK': 'playstation5_button_create',
                   'PAD_START': 'playstation5_button_options', 'PAD_L3': 'playstation_button_l3', 'PAD_R3': 'playstation_button_r3', 'PAD_TOUCH': 'playstation5_touchpad'}),
    'NS': _family('switch', 'switch_dpad', 'switch_stick_r', ('switch_button_b', 'switch_button_a', 'switch_button_y', 'switch_button_x'),          # (positional: bottom "B", right "A", left "Y", top "X")
                  {'PAD_LB': 'switch_button_l', 'PAD_RB': 'switch_button_r', 'PAD_LT': 'switch_button_zl', 'PAD_RT': 'switch_button_zr', 'PAD_BACK': 'switch_button_minus', 'PAD_START': 'switch_button_plus',
                   'PAD_L3': 'switch_stick_l_press', 'PAD_R3': 'switch_stick_r_press'}),
}


def path(file):
    """Full path of a picture of the folder, or None if it is not there."""
    p = os.path.join(FOLDER, file + '.png')
    return p if os.path.isfile(p) else None


def pad_file(family, name):
    """Picture of gamepad input `name` on a controller of `family` (Xbox if the family is unknown), or None."""
    f = PAD_FILES.get(family, PAD_FILES['XB']).get(name)
    return path(f) if f else None


_images = {}


def image(p):
    """PIL RGBA image of a picture (read once)."""
    if p not in _images:
        from PIL import Image
        _images[p] = Image.open(p).convert('RGBA')
    return _images[p]
