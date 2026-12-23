# À lire avec « . paquet/faux-son.sh ». Remplace pactl et PipeWire par de faux programmes qui notent les ordres reçus :
# l'essai ne touche jamais à un vrai réglage de son. Le dossier est dans $FAUX.
FAUX=$(mktemp -d); export FAUX
mkdir "$FAUX/bin"
cat > "$FAUX/bin/pactl" <<'P'
#!/bin/sh
case "$*" in
  "-f json list sink-inputs") cat "$FAUX/flux.json";;
  "-f json list sinks") cat "$FAUX/sorties.json";;
  subscribe) exec sleep 600;;
  get-default-source | "list short sources") ;;
  *) echo "$*" >> "$FAUX/ordres.txt";;
esac
P
cat > "$FAUX/bin/pipewire" <<'P'
#!/bin/sh
cp "$2" "$FAUX/chaine.conf"; echo "$*" >> "$FAUX/pipewire.txt"; exec sleep 600
P
cat > "$FAUX/bin/pw-dump" <<'P'
#!/bin/sh
echo '[{"id": 99, "info": {"props": {"node.name": "af_7"}}}]'
P
printf '#!/bin/sh\necho "$*" >> "$FAUX/pw-cli.txt"\n' > "$FAUX/bin/pw-cli"
printf '#!/bin/sh\n' > "$FAUX/bin/notify-send"
chmod +x "$FAUX"/bin/*
export PATH="$FAUX/bin:$PATH"

haut_parleurs() { echo '[{"name": "alsa_output.pci.HiFi__Speaker__sink", "active_port": "Speaker"}]' > "$FAUX/sorties.json"; }
casque() { echo '[{"name": "alsa_output.usb-Casque.analog-stereo", "description": "Casque", "active_port": "analog-output"}]' > "$FAUX/sorties.json"; }
# flux <pid> : une application, dont le processus est <pid>, joue du son.
flux() {
  printf '[{"index": 7, "volume": {"front-left": {"value": 65536}, "front-right": {"value": 65536}}, "properties": {"application.name": "Lecteur essai", "application.process.id": "%s", "application.process.binary": "lecteur"}}]' "$1" > "$FAUX/flux.json"
}
oublier() { rm -f "$FAUX/ordres.txt" "$FAUX/pipewire.txt" "$FAUX/pw-cli.txt" "$FAUX/chaine.conf"; }

attendre_programme() {
  local i
  for i in $(seq 60); do
    dbus-send --session --print-reply --dest=org.freedesktop.DBus / org.freedesktop.DBus.NameHasOwner string:org.audiofollow 2>/dev/null | grep -q "boolean $1" && return 0
    sleep 0.5
  done
  echo "Le programme ne répond pas comme prévu (attendu : $1)"; return 1
}
# cote <gauche|droite> : le dernier volume demandé penche du bon côté.
cote() {
  local g d
  read -r g d < <(sed -n 's/^set-sink-input-volume 7 //p' "$FAUX/ordres.txt" | tail -1)
  echo "       volumes demandés : gauche $g, droite $d"
  if [ "$1" = gauche ]; then [ "$g" -gt "$d" ]; else [ "$d" -gt "$g" ]; fi
}
