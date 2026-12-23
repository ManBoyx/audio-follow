#!/bin/bash
# Essaie le programme empaqueté avec le vrai KWin (Plasma 6, sans écran) et un faux son : on déplace une vraie fenêtre et le son
# doit suivre. À lancer dans « dbus-run-session -- ». Usage : paquet/essai-kwin.sh <nom> <programme> <journaux>
set -euo pipefail
quoi=$1; programme=$2; mkdir -p "$3"; essais=$(realpath "$3"); ici=$(dirname "$(realpath "$0")")
HOME=$(mktemp -d); export HOME; mkdir "$HOME/.config"
XDG_RUNTIME_DIR=$(mktemp -d); chmod 700 "$XDG_RUNTIME_DIR"; export XDG_RUNTIME_DIR
unset DISPLAY XDG_CONFIG_HOME XDG_DATA_HOME XDG_CACHE_HOME
export LANG=C.UTF-8 XDG_CURRENT_DESKTOP=KDE XDG_SESSION_TYPE=wayland KDE_FULL_SESSION=true KDE_SESSION_VERSION=6
# shellcheck source=faux-son.sh
. "$ici/faux-son.sh"
trap 'kill $(jobs -p) 2>/dev/null || true' EXIT

KWIN_COMPOSE=Q kwin_wayland --virtual --width 1280 --height 800 --no-lockscreen --no-global-shortcuts --socket wayland-essai > "$essais/$quoi-kwin.txt" 2>&1 &
for _ in $(seq 60); do [ -S "$XDG_RUNTIME_DIR/wayland-essai" ] && break; sleep 0.5; done
[ -S "$XDG_RUNTIME_DIR/wayland-essai" ] || { echo "KWin ne démarre pas"; cat "$essais/$quoi-kwin.txt"; exit 1; }
export WAYLAND_DISPLAY=wayland-essai
foot sleep 600 > "$essais/$quoi-foot.txt" 2>&1 &
flux $!
haut_parleurs; oublier
sleep 3

# kwin <code> : exécute un petit script dans KWin.
n=0
kwin() {
  local id
  n=$((n + 1)); echo "$1" > "$XDG_RUNTIME_DIR/s$n.js"
  id=$(gdbus call --session --dest org.kde.KWin --object-path /Scripting --method org.kde.kwin.Scripting.loadScript "$XDG_RUNTIME_DIR/s$n.js" "essai$n" | tr -dc 0-9)
  gdbus call --session --dest org.kde.KWin --object-path "/Scripting/Script$id" --method org.kde.kwin.Script.run >/dev/null
  sleep 2
}
placer() { kwin "workspace.windowList().filter(w => w.resourceClass == 'foot').forEach(w => { w.frameGeometry = {x: $1, y: 200, width: 300, height: 300}; });"; }

echo "--- $quoi : vrai KWin"
kwin_wayland --version
"$programme" > "$essais/$quoi-kwin-journal.txt" 2>&1 &
attendre_programme true; sleep 3
placer 0; cote gauche
placer 980; cote droite
kwin "workspace.windowList().filter(w => w.resourceClass == 'foot').forEach(w => { w.minimized = true; });"
grep -q '^move-sink-input 7 af_7$' "$FAUX/ordres.txt"
kwin "workspace.windowList().filter(w => w.resourceClass == 'foot').forEach(w => { w.minimized = false; });"
grep -q '^move-sink-input 7 @DEFAULT_SINK@$' "$FAUX/ordres.txt"
if grep -E "Traceback|Error" "$essais/$quoi-kwin-journal.txt"; then echo "Erreur dans le journal"; exit 1; fi
echo "Essai $quoi avec KWin réussi : le son suit une vraie fenêtre"
