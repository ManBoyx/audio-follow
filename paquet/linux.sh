#!/bin/bash
# AppImage et .deb à partir de dist/audio-follow (PyInstaller). Usage : paquet/linux.sh <version> <sortie>
set -euo pipefail
version=$1; mkdir -p "$2"; sortie=$(realpath "$2")
cd "$(dirname "$0")/.."
travail=$(mktemp -d); trap 'rm -rf "$travail"' EXIT
export APPIMAGE_EXTRACT_AND_RUN=1
app=audio-follow

gh=https://github.com/AppImage
curl -fsSL --retry 3 -o "$travail/appimagetool" $gh/appimagetool/releases/download/1.9.1/appimagetool-x86_64.AppImage
curl -fsSL --retry 3 -o "$travail/runtime" $gh/type2-runtime/releases/download/20251108/runtime-x86_64
(cd "$travail" && sha256sum -c) <<'SOMMES'
ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0  appimagetool
2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d  runtime
SOMMES
chmod +x "$travail/appimagetool"

# Ce fichier n'est pas redistribuable : il ne doit jamais finir dans un paquet.
if find "dist/$app" -iname '*.sofa' | grep .; then echo "Fichier HRTF dans le paquet"; exit 1; fi

dir="$travail/AppDir"
mkdir -p "$dir/usr"; cp -a "dist/$app" "$dir/usr/bin"
install -Dm644 -t "$dir/usr/share/applications" "paquet/$app.desktop"
install -Dm644 -t "$dir/usr/share/icons/hicolor/scalable/apps" "paquet/$app.svg"
cp "paquet/$app.desktop" "paquet/$app.svg" "$dir/"
ln -s "usr/bin/$app" "$dir/AppRun"
ARCH=x86_64 "$travail/appimagetool" --no-appstream --runtime-file "$travail/runtime" "$dir" "$sortie/$app-$version-linux-x86_64.AppImage"

deb="$travail/deb"
mkdir -p "$deb/usr/lib" "$deb/usr/bin" "$deb/DEBIAN"
cp -a "dist/$app" "$deb/usr/lib/$app"
ln -s "../lib/$app/$app" "$deb/usr/bin/$app"
install -Dm644 -t "$deb/usr/share/applications" "paquet/$app.desktop"
install -Dm644 -t "$deb/usr/share/icons/hicolor/scalable/apps" "paquet/$app.svg"
install -Dm644 -t "$deb/usr/share/doc/$app" README.md
install -Dm644 LICENSE "$deb/usr/share/doc/$app/copyright"
chmod -R u+rwX,go+rX,go-w "$deb/usr"
cat > "$deb/DEBIAN/control" <<CONTROLE
Package: $app
Version: $version
Architecture: amd64
Maintainer: ManBoyx <ManBoyx@users.noreply.github.com>
Section: sound
Priority: optional
Installed-Size: $(du -sk "$deb/usr" | cut -f1)
Depends: libc6 (>= 2.35), libstdc++6, libgcc-s1, zlib1g, libglib2.0-0 | libglib2.0-0t64, libdbus-1-3, libfontconfig1, libfreetype6, libx11-6, libx11-xcb1, libxkbcommon0, libxkbcommon-x11-0, libegl1, libgl1, libgssapi-krb5-2, pipewire-bin, pulseaudio-utils, procps, libnotify-bin
Recommends: kwin-wayland, pipewire-pulse, swh-plugins, rubberband-ladspa
Homepage: https://github.com/ManBoyx/audio-follow
Description: Le son suit la fenêtre, pour KDE Plasma et PipeWire
 Une application placée à gauche de l'écran s'entend à gauche ; une fenêtre
 réduite est étouffée. Icône dans la barre d'état. Le fichier HRTF de l'audio
 spatial n'est pas fourni. Change le volume des applications et du micro.
CONTROLE
# gzip : lisible par les anciennes versions de dpkg.
dpkg-deb --root-owner-group -Zgzip --build "$deb" "$sortie/${app}_${version}_amd64.deb"
