# DQ HUB

A local hub to play the Dragon Quest games **from your own files**, on Windows, in the language of your choice. It gathers each game you own in one library, plays it in its PC port or patches it, and translates it.

> **This repository contains no game file.** It is code only. You provide each game (its ROM or APK files), which the hub reads on your computer and never sends anywhere. Nothing from the games is downloaded, copied or distributed by this project.

## What it holds

- **A library** of the Dragon Quest games: each game you add, its sheet, its versions and the language you play it in.
- **PC ports**, the original game code running on the PC with a resizable window, mouse, keyboard and gamepad, savestates, speeds and display options:
  - *Dragon Quest IV, V and VI* (the Android versions), see [projects/dq456-portage](projects/dq456-portage);
  - *Dragon Warrior* (NES) and *Dragon Quest* (Famicom), see [projects/dw-nes-portage](projects/dw-nes-portage).
- **Translation**: a workshop to translate a game text by text, language packs that hold only the translation (never the game's own texts), checks of each text against the room it has in the game, and patches built from your own files (French for Dragon Quest IV, V and VI and Dragon Warrior).
- **For each game**: its achievements and their points, a journal of the adventure, its maps, its jukebox, a glossary of its items and monsters, and quizzes with their best scores. What is not met in the game yet stays hidden, and can be revealed for free where it is a text (an achievement, the journal's next step, a chest on a map).
- **The Studio**: the title screens redrawn in your language.

## Install

1. Install **Python 3.12, 3.13 or 3.14** from [python.org](https://www.python.org/downloads/) (tick "Add python.exe to PATH").
2. Run `install_hub.bat`: it prepares the hub once (its environment, the ports, the pages) and creates the shortcuts.
3. Run `launch_hub.bat` (or a shortcut), then add your games in each game's **Manage** tab.

## Licences

The third-party software each part uses is listed in its `THIRD_PARTY_NOTICES.md`.
