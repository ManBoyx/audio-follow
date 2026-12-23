#!/bin/bash
# Essaie le programme empaqueté sous X11, avec un faux KWin et un faux son. À lancer dans « dbus-run-session -- ».
# Usage : paquet/essai-linux.sh <nom> <programme> <captures>
set -euo pipefail
quoi=$1; programme=$2; mkdir -p "$3"; essais=$(realpath "$3"); ici=$(dirname "$(realpath "$0")")
HOME=$(mktemp -d); export HOME
unset XDG_CONFIG_HOME XDG_DATA_HOME XDG_CACHE_HOME WAYLAND_DISPLAY
export DISPLAY=:98 XDG_SESSION_TYPE=x11 LANG=C.UTF-8 XDG_CURRENT_DESKTOP=KDE KDE_FULL_SESSION=true KDE_SESSION_VERSION=6
mkdir "$HOME/.config"; printf '[Icons]\nTheme=breeze\n' > "$HOME/.config/kdeglobals"
# shellcheck source=faux-son.sh
. "$ici/faux-son.sh"
trap 'kill $(jobs -p) 2>/dev/null || true' EXIT
Xvfb :98 -screen 0 1280x960x24 >/dev/null 2>&1 &
sleep 2
openbox >/dev/null 2>&1 &
stalonetray --geometry 1x1+0+0 --icon-size 48 --window-type normal >/dev/null 2>&1 &
python3 "$ici/faux_kwin.py" "$FAUX/scripts.txt" &
sleep 2
journal="$essais/$quoi-journal.txt"; : > "$journal"

demarrer() { oublier; "$programme" >> "$journal" 2>&1 & lance=$!; attendre_programme true; sleep 3; }
# Dans l'AppImage le processus s'appelle « AppRun » : on le retrouve par le programme réellement exécuté.
arreter() {
  local e
  for e in /proc/[0-9]*/exe; do case "$(readlink "$e" 2>/dev/null)" in */audio-follow) kill "$(basename "$(dirname "$e")")";; esac; done
  wait "$lance" 2>/dev/null || true; attendre_programme false
}
# fenetre <x> <y> <cachée> : ce que KWin annoncerait pour la fenêtre du processus 4242.
fenetre() {
  dbus-send --session --print-reply --dest=org.audiofollow / org.audiofollow.Watch.Window \
    int32:4242 string:lecteur double:"$1" double:"$2" boolean:"$3" string:eDP-1 >/dev/null
  sleep 2
}
flux 4242

echo "--- $quoi : haut-parleurs"
haut_parleurs; demarrer
cat "$FAUX/scripts.txt"
grep -qE '^audiofollow .*/kwin_watch.js [1-9]' "$FAUX/scripts.txt"
grep -qE '^audiofollow_place .*/kwin_place.js [1-9]' "$FAUX/scripts.txt"
fenetre 0.1 0.5 false; cote gauche
fenetre 0.9 0.5 false; cote droite
test ! -e "$FAUX/pipewire.txt"
fenetre 0.9 0.5 true
grep -q 'bq_lowpass' "$FAUX/chaine.conf"; grep -q '^move-sink-input 7 af_7$' "$FAUX/ordres.txt"; grep -q 'lpL:Freq' "$FAUX/pw-cli.txt"
echo "OK     le volume suit la fenêtre, une fenêtre cachée est étouffée"
xdotool mousemove 24 24 click 1; sleep 2
import -window root "$essais/$quoi-panneau.png"
xdotool search --onlyvisible --name audio-follow-menu >/dev/null || { echo "Le panneau ne s'ouvre pas"; exit 1; }
arreter

echo "--- $quoi : casque sans fichier HRTF"
casque; demarrer
fenetre 0.1 0.5 false; cote gauche
test ! -e "$FAUX/pipewire.txt"
echo "OK     panoramique simple, aucune chaîne lancée"

echo "--- $quoi : fichier HRTF déposé dans le dossier de l'utilisateur"
mkdir -p "$HOME/.local/share/audio-follow"; echo "faux fichier" > "$HOME/.local/share/audio-follow/hrtf.sofa"
fenetre 0.2 0.5 false
grep -qF "filename = \"$HOME/.local/share/audio-follow/hrtf.sofa\"" "$FAUX/chaine.conf"; grep -q 'spat:Azimuth' "$FAUX/pw-cli.txt"
echo "OK     chaîne spatiale lancée avec ce fichier"
arreter
if grep -E "Traceback|Error" "$journal"; then echo "Erreur dans le journal"; cat "$journal"; exit 1; fi
echo "Essai $quoi réussi"
