# Recette PyInstaller : pyinstaller paquet/audio-follow.spec
# Résultat : dist/audio-follow (programme et bibliothèques).
import fnmatch
from pathlib import Path

racine = Path(SPECPATH).parent
paquet = racine / "paquet"

# Bibliothèques présentes sur tout bureau, dont une copie plus ancienne empêcherait celles du système (pilotes graphiques, thèmes)
# de se charger. Liste d'exclusion habituelle des AppImage.
DU_SYSTEME = ("libstdc++.so*", "libgcc_s.so*", "libglib-2.0.so*", "libgobject-2.0.so*", "libgio-2.0.so*", "libgmodule-2.0.so*",
              "libgthread-2.0.so*", "libX11.so*", "libX11-xcb.so*", "libXau.so*", "libXdmcp.so*", "libfontconfig.so*",
              "libfreetype.so*", "libharfbuzz.so*", "libexpat.so*", "libz.so*", "libdbus-1.so*", "libuuid.so*", "libcom_err.so*",
              "libsystemd.so*", "libselinux.so*", "libmount.so*", "libblkid.so*", "libgtk-3.so*", "libgdk-3.so*",
              "libcups.so*", "libgssapi_krb5.so*", "libkrb5.so*", "libk5crypto.so*", "libkrb5support.so*", "libgbm.so*", "libudev.so*",
              "libpcre.so*", "libpcre2-8.so*")
# Greffon de thème GTK et ce qu'il entraîne : mélangé au GTK du système, il pourrait faire planter le programme. Qt s'en passe.
GTK = ("libqgtk3.so", "libatk-1.0.so*", "libatk-bridge-2.0.so*", "libcairo.so*", "libcairo-gobject.so*", "libgdk_pixbuf-2.0.so*",
       "libpango-1.0.so*", "libpangocairo-1.0.so*", "libpangoft2-1.0.so*", "libepoxy.so*", "libpixman-1.so*", "libfribidi.so*",
       "libthai.so*", "libdatrie.so*", "libgraphite2.so*")


def analyser(script):
    a = Analysis([str(racine / script)], datas=[(str(racine / n), ".") for n in ("kwin_watch.js", "kwin_place.js")],
                 runtime_hooks=[str(paquet / "env_origine.py")],
                 excludes=["tkinter", "numpy", "PySide6.QtQml", "PySide6.QtQuick"])
    a.binaries = [e for e in a.binaries if not any(fnmatch.fnmatch(Path(e[0]).name, m) for m in (*DU_SYSTEME, *GTK))]
    return a


a = analyser("audio_follow.py")
COLLECT(EXE(PYZ(a.pure), a.scripts, [], exclude_binaries=True, name="audio-follow", upx=False),
        a.binaries, a.datas, name="audio-follow", upx=False)

