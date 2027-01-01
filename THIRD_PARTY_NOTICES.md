# Third-party components

## Game content

This repository contains **no content from the games**: no ROM, no APK, no game text, picture or sound. The game engines, the graphics, the music and the texts are read on the player's computer from the files each player supplies from their own copy of each game. A language pack holds its translation alone, never the game's own text.

*Dragon Quest*, *Dragon Warrior* and all related names, characters and content are the property of their respective owners (Square Enix and its licensors). This project is unofficial and not affiliated with or endorsed by Square Enix, Nintendo or Google.

## Assets included in this repository

| Component | Where | License |
|---|---|---|
| Kenney "Input Prompts" 1.1 (gamepad button pictures, www.kenney.nl); the left stick's four directions made from the right stick's | `ports/dq456/assets/input_prompts/` | CC0 1.0 (public domain; `LICENSE.txt` in that folder) |
| Flags of the countries (PNG renders of the Wikipedia flags from the npm package [svg-country-flags](https://github.com/hjnilsson/country-flags) 1.2.10, reduced to 120 x 80 pixels) and their English names (`flags.txt`) | `ports/dq456/assets/flags/` | Public domain |
| [Barlow](https://github.com/jpt/barlow) (Jeremy Tribby), font of the achievement cards | `ports/fonts/` | SIL Open Font License 1.1 (`OFL.txt` in that folder) |
| Misaki Gothic (Num Kadoma), Japanese font of the menus of Dragon Quest (Famicom) | `ports/dw/fonts/` | its own free licence (`MISAKI.txt` in that folder) |
| The fonts of the hub's pages | `hub/web/fonts/` | SIL Open Font License 1.1 |
| The letters of the Studio's subtitles, cut versions of Merriweather and Radley | `hub/fonts/` | SIL Open Font License 1.1 (`OFL.txt` in that folder) |

## Python modules installed on the player's computer (not included)

The hub installs these from PyPI at its first start (`requirements.txt`); none of them is copied into this repository.

| Module | Use | License |
|---|---|---|
| [pywebview](https://pywebview.flowrl.com/) | window of the hub | BSD 3-Clause |
| [pyglet](https://pyglet.org/) | window, OpenGL, input, sound output of the games | BSD 3-Clause |
| [NumPy](https://numpy.org/) | arrays (geometry, pictures, sound) | BSD 3-Clause (with bundled components under compatible licenses) |
| [Pillow](https://python-pillow.org/) | pictures | MIT-CMU (HPND) |
| [sounddevice](https://github.com/spatialaudio/python-sounddevice) | sound output, with PortAudio | MIT (PortAudio: MIT) |
| [soundfile](https://github.com/bastibe/python-soundfile) | decoding the games' music (Ogg Vorbis), with libsndfile | BSD 3-Clause (libsndfile: LGPL 2.1) |
| [Unicorn](https://www.unicorn-engine.org/) | runs the ARM64 engines of Dragon Quest IV, V and VI | GPL v2 (the upstream repository's `COPYING`; built on QEMU) |
| [Capstone](https://www.capstone-engine.org/) | disassembly, used to read the original menu windows | BSD 3-Clause |
| [UnityPy](https://github.com/K0lb3/UnityPy) | reading and writing the Unity data of the APK files | MIT |
| [fontTools](https://github.com/fonttools/fonttools) | the games' fonts in the translator | MIT |
| [openpyxl](https://openpyxl.readthedocs.io/) | the translator's Excel workbooks | MIT |

## Programs downloaded on demand (not included)

| Program | Use | License |
|---|---|---|
| [Python](https://www.python.org/) 3.13, from nuget.org | runs the hub and its games | Python Software Foundation License |
| [Microsoft Edge WebView2](https://developer.microsoft.com/microsoft-edge/webview2/), only if Windows has none | shows the hub's window | Microsoft Software License Terms |
| [Il2CppDumper](https://github.com/Perfare/Il2CppDumper) | reads the structure of the game's C# code from the player's own APK | MIT |
| [SDK Platform-Tools](https://developer.android.com/tools/releases/platform-tools) (Google) | `adb`: talks to the phone over USB | Android Software Development Kit License Agreement (`adb` source code: Apache 2.0) |
| [Eclipse Temurin](https://adoptium.net/) 17 JRE, only if no Java 11 or newer is installed | runs uber-apk-signer | GPL v2 with the Classpath Exception |
| [uber-apk-signer](https://github.com/patrickfav/uber-apk-signer) 1.3.0 (Patrick Favre-Bulle) | signs the patched APK files | Apache 2.0 |
| [FFmpeg](https://ffmpeg.org/) | makes the videos the page cannot play MP4 | LGPL 2.1 or later, GPL v2 or later for some parts |

The code of `ports/dq456` is licensed under the GNU General Public License, version 2 or any later version (`ports/dq456/LICENSE`), which keeps it compatible with Unicorn's GPL v2.
