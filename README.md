**Français** · [English](#english)

# audio-follow

Le son **suit la fenêtre** : une application placée à gauche de l'écran s'entend à gauche, à droite ou en haut selon sa position, et suit le casque et l'écran actifs. Une fenêtre réduite est étouffée (« derrière une pièce »). Une icône dans la barre d'état permet de régler le tout.

Pour **KDE Plasma (Wayland)** avec **PipeWire** : un script KWin (`kwin_watch.js`) suit les fenêtres, `kwin_place.js` place le menu en haut à droite, et `audio_follow.py` (PySide6) pilote PipeWire (chaîne de filtres de spatialisation SOFA) et `pactl`.

## Installer
Les fichiers sont sur la [page des versions](https://github.com/ManBoyx/audio-follow/releases), pour Linux 64 bits (Ubuntu 22.04 ou plus récent, ou équivalent). Python et PySide6 sont déjà dedans.

| Fichier | Pour qui | Comment le lancer |
|---|---|---|
| `audio-follow-1.0.0-linux-x86_64.AppImage` | Toutes les distributions (Arch, CachyOS, Fedora…) | `chmod +x audio-follow-1.0.0-linux-x86_64.AppImage`, puis double-clic |
| `audio-follow_1.0.0_amd64.deb` | Debian et Ubuntu avec KDE Plasma | `sudo apt install ./audio-follow_1.0.0_amd64.deb`, puis « audio-follow » dans le menu |

Il n'y a pas de fenêtre : une icône de casque apparaît dans la barre d'état, et un clic dessus ouvre les réglages. `SHA256SUMS` permet de vérifier les fichiers.

**Ce qu'il faut** : KDE Plasma (KWin) et PipeWire avec ses commandes `pactl`, `pipewire`, `pw-dump` et `pw-cli`. Le programme ne marche pas sous un autre bureau.

**À savoir avant de le lancer** : il change le volume des applications et celui du micro (voir plus bas). Le « Micro propre » est activé dès le départ ; il a besoin des greffons LADSPA RNNoise (`noise-suppression-for-voice`), `swh-plugins` et Rubber Band. S'ils manquent, il se coupe tout seul après quelques secondes et remet le micro à 100 %.

**Ce qui manque** : le fichier HRTF de l'audio spatial (voir ci-dessous). Sans lui, tout le reste marche, et le casque reçoit un simple panoramique gauche / droite.

Les fichiers ont été essayés automatiquement avec KWin et un faux serveur de son : le volume suit bien la fenêtre. Le rendu avec un vrai casque et un vrai micro n'a pas été essayé avec ces fichiers.

## Fichier HRTF non fourni
La spatialisation utilise un fichier **HRTF au format SOFA** nommé `hrtf.sofa`, à placer dans `~/.local/share/audio-follow/` (ou à côté de `audio_follow.py`). Celui utilisé pendant le développement porte la mention « No license provided, ask the author for permission » : il **n'est donc pas redistribué**. Utilisez un fichier dont la licence vous convient, par exemple parmi les bases de données listées sur [sofaconventions.org](https://www.sofaconventions.org/mediawiki/index.php/Files).

## Lancer depuis les sources
```bash
pip install PySide6
python3 audio_follow.py
```
Réglages enregistrés dans `~/.config/audio-follow.json`.

## Ce que le programme modifie
- le **volume et la sourdine par application** (flux de lecture, `pactl set-sink-input-…`) ;
- le **volume matériel du micro**, réglé à 45 % (constante `MIC_INPUT_PCT`) pour éviter la saturation tant que « Micro propre » est activé, puis remis à 100 % ;
- il charge deux scripts KWin sous les noms `audiofollow` et `audiofollow_place`.

## Licence
[MIT](LICENSE).

---

# English

# audio-follow

Sound **follows the window**: an app placed on the left of the screen is heard on the left, on the right or above depending on its position, and follows the active headphones and screen. A minimized window is muffled ("behind a room"). A tray icon lets you adjust everything.

For **KDE Plasma (Wayland)** with **PipeWire**: a KWin script (`kwin_watch.js`) tracks windows, `kwin_place.js` places the menu at the top right, and `audio_follow.py` (PySide6) drives PipeWire (a SOFA spatialization filter chain) and `pactl`.

## Install
The files are on the [releases page](https://github.com/ManBoyx/audio-follow/releases), for 64-bit Linux (Ubuntu 22.04 or newer, or equivalent). Python and PySide6 are included.

| File | For | How to run it |
|---|---|---|
| `audio-follow-1.0.0-linux-x86_64.AppImage` | Every distribution (Arch, CachyOS, Fedora…) | `chmod +x audio-follow-1.0.0-linux-x86_64.AppImage`, then double-click |
| `audio-follow_1.0.0_amd64.deb` | Debian and Ubuntu with KDE Plasma | `sudo apt install ./audio-follow_1.0.0_amd64.deb`, then "audio-follow" in the menu |

There is no window: a headphones icon appears in the tray, and clicking it opens the settings (in French). Use `SHA256SUMS` to check the files.

**What you need**: KDE Plasma (KWin) and PipeWire with its `pactl`, `pipewire`, `pw-dump` and `pw-cli` commands. The program does not work on other desktops.

**Before you run it**: it changes the volume of applications and of the microphone (see below). "Micro propre" (clean microphone) is on from the start; it needs the RNNoise (`noise-suppression-for-voice`), `swh-plugins` and Rubber Band LADSPA plugins. If they are missing, it turns itself off after a few seconds and sets the microphone to 100 %.

**What is missing**: the HRTF file for spatial audio (see below). Without it everything else works, and headphones get simple left / right panning.

The files were tested automatically with KWin and a fake sound server: the volume does follow the window. How it sounds with real headphones and a real microphone has not been tested with these files.

## HRTF file not provided
Spatialization uses an **HRTF file in SOFA format** named `hrtf.sofa`, to be placed in `~/.local/share/audio-follow/` (or next to `audio_follow.py`). The one used during development carries the note "No license provided, ask the author for permission", so it is **not redistributed**. Use a file whose license suits you, for example from the databases listed on [sofaconventions.org](https://www.sofaconventions.org/mediawiki/index.php/Files).

## Run from source
```bash
pip install PySide6
python3 audio_follow.py
```
Settings are saved in `~/.config/audio-follow.json`.

## What the program changes
- the **per-application volume and mute** (playback streams, `pactl set-sink-input-…`);
- the **hardware microphone volume**, set to 45 % (constant `MIC_INPUT_PCT`) to avoid clipping while "Micro propre" is on, then set back to 100 %;
- it loads two KWin scripts under the names `audiofollow` and `audiofollow_place`.

## License
[MIT](LICENSE).
