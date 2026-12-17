Dragon Quest IV (Mobile, Android): the game files
=================================================

The hub's Import button (Manage section of the game's sheet) will check a file and copy it here under its usual name; by hand, name it as below.

The APK files of the game installed on your phone (adb shell pm path <package>, then adb pull).
    base.apk
    split_config.arm64_v8a.apk
    split_UnityDataAssetPack.apk

The game as published, in English: the hub makes the versions in other languages itself.

Your files stay on your computer: git ignores this folder (only this README.txt is in the repository) and they are never part of a release.

-- Français --

Le bouton Importer du hub (section Gérer de la fiche du jeu) vérifiera un fichier et le copiera ici sous son nom habituel ; à la main, nommez-le comme ci-dessous.

Les fichiers APK du jeu installé sur votre téléphone (adb shell pm path <paquet>, puis adb pull).
    base.apk
    split_config.arm64_v8a.apk
    split_UnityDataAssetPack.apk

Le jeu tel que publié, en anglais : le hub fabrique lui-même les versions dans d'autres langues.

Vos fichiers restent sur votre ordinateur : git ignore ce dossier (seul ce README.txt est dans le dépôt) et ils ne font jamais partie d'une version publiée.
