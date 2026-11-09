**Français** · [English](#english)

# audio-follow

Le son **suit la fenêtre** : une application placée à gauche de l'écran s'entend à gauche, à droite ou en haut selon sa position, et suit le casque et l'écran actifs. Une fenêtre réduite est étouffée (« derrière une pièce »). Une icône dans la barre d'état permet de régler le tout.

Pour **KDE Plasma (Wayland)** avec **PipeWire** : un script KWin (`kwin_watch.js`) suit les fenêtres, `kwin_place.js` place le menu en haut à droite, et `audio_follow.py` (PySide6) pilote PipeWire (chaîne de filtres de spatialisation SOFA) et `pactl`.

## ⚠️ Fichier HRTF non fourni
La spatialisation utilise un fichier **HRTF au format SOFA** nommé `hrtf.sofa`, à placer à côté de `audio_follow.py`. Celui utilisé pendant le développement porte la mention « No license provided, ask the author for permission » : il **n'est donc pas redistribué**. Utilisez un fichier dont la licence vous convient, par exemple parmi les bases de données listées sur [sofaconventions.org](https://www.sofaconventions.org/mediawiki/index.php/Files).

## Lancer
```bash
pip install PySide6
python3 audio_follow.py
```
Réglages enregistrés dans `~/.config/audio-follow.json`.

## Ce que le programme modifie
- le **volume et la sourdine par application** (flux de lecture, `pactl set-sink-input-…`) ;
- le **volume matériel du micro**, réglé à 45 % (constante `MIC_INPUT_PCT`) pour éviter la saturation ;
- il charge deux scripts KWin sous les noms `audiofollow` et `audiofollow_place`.

## Licence
[MIT](LICENSE).

---

# English

# audio-follow

Sound **follows the window**: an app placed on the left of the screen is heard on the left, on the right or above depending on its position, and follows the active headphones and screen. A minimized window is muffled ("behind a room"). A tray icon lets you adjust everything.

For **KDE Plasma (Wayland)** with **PipeWire**: a KWin script (`kwin_watch.js`) tracks windows, `kwin_place.js` places the menu at the top right, and `audio_follow.py` (PySide6) drives PipeWire (a SOFA spatialization filter chain) and `pactl`.

## ⚠️ HRTF file not provided
Spatialization uses an **HRTF file in SOFA format** named `hrtf.sofa`, to be placed next to `audio_follow.py`. The one used during development carries the note "No license provided, ask the author for permission", so it is **not redistributed**. Use a file whose license suits you, for example from the databases listed on [sofaconventions.org](https://www.sofaconventions.org/mediawiki/index.php/Files).

## Run
```bash
pip install PySide6
python3 audio_follow.py
```
Settings are saved in `~/.config/audio-follow.json`.

## What the program changes
- the **per-application volume and mute** (playback streams, `pactl set-sink-input-…`);
- the **hardware microphone volume**, set to 45 % (constant `MIC_INPUT_PCT`) to avoid clipping;
- it loads two KWin scripts under the names `audiofollow` and `audiofollow_place`.

## License
[MIT](LICENSE).
