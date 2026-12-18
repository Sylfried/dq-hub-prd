The data folder of the hub
==========================

Everything that belongs to you: your games, their pictures, your saves, the translations you received. It stays on your computer: git ignores it (only the README.txt files are in the repository) and it is never part of a release.

    games\<platform>\<game>\      your game files (ROM, disc image, APK)
    artwork\<platform>\<game>\    net (box laid flat), cover, logo, icon and gameplay videos of each game
    artwork\platforms\            logos of the platforms (library tabs)
    saves\<platform>\<game>\      adventure logs
    language-packs\               translations received from other players

Platforms: nes, snes, gb, gba, ds, wii, 3ds, switch, switch2, ps1, ps2, psp, ps3, vita, ps4, ps5, msx, msx2, xbox, mobile, pc. Each folder has a README.txt that gives the names and formats to use; the hub's Import button will check a file and rename it for you.
Settings › Files and pictures downloads the pictures and videos from the hub's links or the sites you connect to (noted in artwork\downloaded.json; your accounts in settings\accounts.json, their passwords and keys protected by Windows); a picture or video of yours is never replaced or deleted.
The hub writes its own folders here too (settings, caches, savestates, exports, logs): no need to touch them.

-- Français --

Tout ce qui vous appartient : vos jeux, leurs images, vos sauvegardes, les traductions reçues. Il reste sur votre ordinateur : git l'ignore (seuls les README.txt sont dans le dépôt) et il ne fait jamais partie d'une version publiée.

    games\<plateforme>\<jeu>\      vos fichiers de jeu (ROM, image de disque, APK)
    artwork\<plateforme>\<jeu>\    patron (boîte à plat), jaquette, logo, icône et vidéos de gameplay de chaque jeu
    artwork\platforms\             logos des plateformes (onglets de la bibliothèque)
    saves\<plateforme>\<jeu>\      journaux d'aventure
    language-packs\                traductions reçues d'autres joueurs

Plateformes : nes, snes, gb, gba, ds, wii, 3ds, switch, switch2, ps1, ps2, psp, ps3, vita, ps4, ps5, msx, msx2, xbox, mobile, pc. Chaque dossier a un README.txt qui donne les noms et formats à utiliser ; le bouton Importer du hub vérifiera un fichier et le renommera pour vous.
Paramètres › Fichiers et images télécharge les images et vidéos depuis les liens du hub ou les sites auxquels vous vous connectez (notés dans artwork\downloaded.json ; vos comptes dans settings\accounts.json, leurs mots de passe et clés protégés par Windows) ; une image ou une vidéo à vous n'est jamais remplacée ni supprimée.
Le hub écrit aussi ici ses propres dossiers (réglages, caches, savestates, exports, erreurs) : inutile d'y toucher.
