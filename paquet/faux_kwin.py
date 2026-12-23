"""Faux KWin pour l'essai sous X11 : accepte les scripts et note leur nom, après avoir vérifié que le fichier est lisible."""
import sys

import dbus
import dbus.mainloop.glib
import dbus.service
from gi.repository import GLib

dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
bus = dbus.SessionBus()
nom = dbus.service.BusName("org.kde.KWin", bus)


class Script(dbus.service.Object):
    @dbus.service.method("org.kde.kwin.Script", in_signature="", out_signature="")
    def run(self):
        pass


class Scripting(dbus.service.Object):
    nombre = 0

    @dbus.service.method("org.kde.kwin.Scripting", in_signature="s", out_signature="b")
    def unloadScript(self, _nom):
        return False

    @dbus.service.method("org.kde.kwin.Scripting", in_signature="ss", out_signature="i")
    def loadScript(self, fichier, nom_script):
        taille = len(open(fichier).read())
        with open(sys.argv[1], "a") as f:
            f.write(f"{nom_script} {fichier} {taille}\n")
        Script(bus, f"/Scripting/Script{self.nombre}")
        self.nombre += 1
        return self.nombre - 1


Scripting(bus, "/Scripting")
GLib.MainLoop().run()
