"""Lancé avant tout le reste dans le programme empaqueté.

PyInstaller fait passer ses bibliothèques avant celles du système. Les commandes du système (pactl, pipewire, pw-dump, notify-send…)
doivent retrouver les leurs : on remet l'environnement reçu. Le programme lui-même a déjà chargé ce qu'il lui faut.
"""
import os

avant = os.environ.pop("LD_LIBRARY_PATH_ORIG", None)
os.environ.pop("LD_LIBRARY_PATH", None)
if avant is not None:
    os.environ["LD_LIBRARY_PATH"] = avant
for nom in [n for n in os.environ if n.startswith("_PYI_")]:
    del os.environ[nom]
