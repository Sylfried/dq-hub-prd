<p align="center"><img src="hub/web/logo.svg" width="300" alt=""></p>

# DQ HUB

A local hub to play the Dragon Quest games **from your own files**, on Windows, in the language of your choice. It gathers each game you own in one library, plays it or patches it, and translates it.

> **This repository contains no game file.** It is code only. You provide each game (its ROM or APK files), which the hub reads on your computer and never sends anywhere. Nothing from the games is downloaded, copied or distributed by this project.

## What it holds

- **A library** of the Dragon Quest games: the last one to go on with, the games you add, and for each its versions and the language you play it in.
- **The games played on the PC**, their original code running with a resizable window, mouse, keyboard and gamepad, savestates, speeds and display options: *Dragon Quest IV, V and VI* (the Android versions), *Dragon Warrior* (NES) and *Dragon Quest* (Famicom).
- **Translation**: a workshop to translate a game text by text, language packs that hold only the translation (never the game's own texts), checks of each text against the room it has in the game, and patches built from your own files (French for Dragon Quest IV, V and VI and Dragon Warrior).
- **For each game**: its achievements, a journal of the adventure, its maps to walk through, tips, the companions and the skills, its items, its shops, its bestiary, the groups of monsters and where they come, its jukebox, and twelve quizzes with their best scores. What is not met in the game yet stays hidden, and can be revealed one thing at a time, or all at once in the game's settings.
- **The Studio**: the title screens redrawn in your language, the start text and the subtitle of Dragon Quest IV, V and VI.

## Install

On Windows 10 or 11 (64-bit), with nothing else to install:

1. Download this repository (Code, then Download ZIP) and extract the whole folder where you want to keep it. To spare yourself Windows' warnings, first open the properties of the ZIP file and tick "Unblock".
2. Open `launch_hub.bat`. The first time, the hub installs what it needs in its own folder (an internet connection, a minute or two), then opens. Later, open it the same way or by its shortcuts.
3. Add your games: drop their files on the first page, or choose the folder that holds them. The hub recognises each one and keeps a copy; your own files stay where they are.

To update it, close it, extract the new version over the folder, then open it: it installs and prepares what changed on its loading screen. Your games, saves and settings (`data`) stay as they are.

## Licences

The third-party software the hub uses is listed in `THIRD_PARTY_NOTICES.md`. The code that plays Dragon Quest IV, V and VI (`ports/dq456`) is under the GNU General Public License, version 2 or any later version.
