#!/usr/bin/env python3
"""audio-follow : le son suit la fenêtre (gauche/droite/haut/bas), l'écran et le casque.
Fenêtre réduite = son étouffé (« derrière une pièce »). Icône dans la barre d'état."""
import json, os, re, subprocess, sys
from PySide6 import QtCore, QtDBus, QtGui, QtWidgets

HERE = os.path.dirname(os.path.abspath(__file__))
CONF = os.path.expanduser("~/.config/audio-follow.json")
CHAIN_DIR = os.path.expanduser("~/.cache/audio-follow/chains")
DATA_DIR = os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "audio-follow")
LADSPA = next((d for d in ("/usr/lib64/ladspa", "/usr/lib/ladspa") if os.path.isdir(d)), "/usr/lib64/ladspa")
SCRIPT_NAME = "audiofollow"
SPREAD_AZ = 50.0    # degrés max gauche/droite
MIC_INPUT_PCT = 45   # volume matériel du micro (évite la saturation)
SPREAD_EL = 40.0    # degrés max haut/bas


def hrtf():
    """Fichier HRTF (non fourni) : à côté du programme, sinon dans le dossier de l'utilisateur. None s'il manque."""
    return next((f for f in (os.path.join(d, "hrtf.sofa") for d in (HERE, DATA_DIR)) if os.path.isfile(f)), None)


def pactl_json(*args):
    try:
        out = subprocess.run(["pactl", "-f", "json", *args], capture_output=True, text=True, timeout=3).stdout
        return json.loads(out)
    except Exception:
        return []


def pactl(*args):
    subprocess.run(["pactl", *args], capture_output=True, timeout=3)


def pactl_text(*args):
    try:
        return subprocess.run(["pactl", *args], capture_output=True, text=True, timeout=3).stdout.strip()
    except Exception:
        return ""


def notify(title, body):
    QtCore.QProcess.startDetached("notify-send", ["-i", "audio-headphones", "-a", "audio-follow", title, body])


@QtCore.ClassInfo(**{"D-Bus Interface": "org.audiofollow.Watch"})
class Watch(QtCore.QObject):
    """Objet exporté sur D-Bus, appelé par le script KWin."""
    window = QtCore.Signal(int, str, float, float, bool, str)

    @QtCore.Slot(int, str, float, float, bool, str)
    def Window(self, pid, cls, cx, cy, minimized, output):
        self.window.emit(pid, cls, cx, cy, minimized, output)


# ---------------------------------------------------------------- chaînes de filtres
def chain_conf(sid, variant):
    if variant == "spatial":
        nodes = f'''
      {{ type = builtin label = mixer name = mix control = {{ "Gain 1" = 0.5 "Gain 2" = 0.5 }} }}
      {{ type = builtin label = bq_lowpass name = lp control = {{ "Freq" = 20000.0 "Q" = 0.7 "Gain" = 1.0 }} }}
      {{ type = sofa label = spatializer name = spat config = {{ filename = "{hrtf()}" }}
         control = {{ "Azimuth" = 0.0 "Elevation" = 0.0 "Radius" = 1.0 }} }}'''
        links = '{ output = "mix:Out" input = "lp:In" } { output = "lp:Out" input = "spat:In" }'
        inputs, outputs = '"mix:In 1" "mix:In 2"', '"spat:Out L" "spat:Out R"'
    else:
        nodes = '''
      { type = builtin label = linear name = gL control = { "Mult" = 1.0 "Add" = 0.0 } }
      { type = builtin label = linear name = gR control = { "Mult" = 1.0 "Add" = 0.0 } }
      { type = builtin label = bq_lowpass name = lpL control = { "Freq" = 20000.0 "Q" = 0.7 "Gain" = 1.0 } }
      { type = builtin label = bq_lowpass name = lpR control = { "Freq" = 20000.0 "Q" = 0.7 "Gain" = 1.0 } }'''
        links = '{ output = "gL:Out" input = "lpL:In" } { output = "gR:Out" input = "lpR:In" }'
        inputs, outputs = '"gL:In" "gR:In"', '"lpL:Out" "lpR:Out"'
    return f'''context.properties = {{ log.level = 1 }}
context.spa-libs = {{ audio.convert.* = audioconvert/libspa-audioconvert  support.* = support/libspa-support }}
context.modules = [
 {{ name = libpipewire-module-rt args = {{ nice.level = -11 }} flags = [ ifexists nofail ] }}
 {{ name = libpipewire-module-protocol-native }}
 {{ name = libpipewire-module-client-node }}
 {{ name = libpipewire-module-adapter }}
 {{ name = libpipewire-module-filter-chain args = {{
   node.description = "audio-follow {sid}"
   filter.graph = {{ nodes = [ {nodes} ] links = [ {links} ] inputs = [ {inputs} ] outputs = [ {outputs} ] }}
   audio.channels = 2
   audio.position = [ FL FR ]
   capture.props = {{ node.name = "af_{sid}" media.class = Audio/Sink }}
   playback.props = {{ node.name = "af_{sid}_out" node.passive = true }}
 }} }}
]
'''


class Chain:
    def __init__(self, sid, variant):
        self.sid, self.variant = sid, variant
        self.node_id = None
        self.params = {}      # dernières valeurs envoyées
        self.want = {}        # valeurs souhaitées
        self.moved = False
        self.tries = 0
        os.makedirs(CHAIN_DIR, exist_ok=True)
        self.path = os.path.join(CHAIN_DIR, f"chain_{sid}.conf")
        open(self.path, "w").write(chain_conf(sid, variant))
        self.proc = QtCore.QProcess()
        self.proc.setProgram("pipewire")
        self.proc.setArguments(["-c", self.path])
        self.proc.start()

    @property
    def sink(self):
        return f"af_{self.sid}"

    def find_node(self):
        try:
            for o in json.loads(subprocess.run(["pw-dump"], capture_output=True, text=True, timeout=3).stdout):
                if o.get("info", {}).get("props", {}).get("node.name") == self.sink:
                    self.node_id = o["id"]
                    return True
        except Exception:
            pass
        return False

    def flush(self):
        if self.node_id is None:
            return
        diff = {k: v for k, v in self.want.items() if self.params.get(k) != v}
        if not diff:
            return
        self.params.update(diff)
        arr = " ".join(f'"{k}" {v:.3f}' for k, v in diff.items())
        QtCore.QProcess.startDetached("pw-cli", ["set-param", str(self.node_id), "Props", f"{{ params = [ {arr} ] }}"])

    def stop(self):
        self.proc.terminate()
        self.proc.waitForFinished(500)
        try:
            os.remove(self.path)
        except OSError:
            pass


class MicChain:
    """Micro virtuel « Micro propre » : bruit supprimé (RNNoise), voix plus grave, niveau égalisé."""
    SRC = "micro_propre"
    IN = "mic_in_af"

    def __init__(self, target, with_pitch=True):
        self.with_pitch = with_pitch
        self.node_id = None
        self.params, self.want = {}, {}
        os.makedirs(CHAIN_DIR, exist_ok=True)
        self.path = os.path.join(CHAIN_DIR, "mic.conf")
        L = LADSPA
        pitch_node = (f'''{{ type = ladspa name = pitch plugin = "{L}/ladspa-rubberband.so" label = rubberband-pitchshifter-mono
          control = {{ "Semitones" = 0 "Cents" = 0 "Crispness" = 3 "Formant Preserving" = 0 "Wet-Dry Mix" = 0 }} }}'''
                      if with_pitch else "")
        seq = ["ns"] + (["pitch"] if with_pitch else []) + ["eqhp", "eqlow", "eqpres", "comp"]
        out = lambda n: f"{n}:Out" if n.startswith("eq") else f"{n}:Output"
        inp = lambda n: f"{n}:In" if n.startswith("eq") else f"{n}:Input"
        links = " ".join(f'{{ output = "{out(x)}" input = "{inp(y)}" }}' for x, y in zip(seq, seq[1:]))
        open(self.path, "w").write(f'''context.properties = {{ log.level = 1 }}
context.spa-libs = {{ audio.convert.* = audioconvert/libspa-audioconvert  support.* = support/libspa-support }}
context.modules = [
 {{ name = libpipewire-module-rt args = {{ nice.level = -11 }} flags = [ ifexists nofail ] }}
 {{ name = libpipewire-module-protocol-native }}
 {{ name = libpipewire-module-client-node }}
 {{ name = libpipewire-module-adapter }}
 {{ name = libpipewire-module-filter-chain args = {{
   node.description = "Micro propre"
   filter.graph = {{
     nodes = [
       {{ type = ladspa name = ns plugin = "{L}/librnnoise_ladspa.so" label = noise_suppressor_mono
          control = {{ "VAD Threshold (%)" = 40 "VAD Grace Period (ms)" = 300 "Retroactive VAD Grace (ms)" = 50 }} }}
       {pitch_node}
       {{ type = builtin name = eqhp label = bq_highpass control = {{ "Freq" = 80.0 "Q" = 0.7 }} }}
       {{ type = builtin name = eqlow label = bq_peaking control = {{ "Freq" = 200.0 "Q" = 0.9 "Gain" = -3.0 }} }}
       {{ type = builtin name = eqpres label = bq_peaking control = {{ "Freq" = 3000.0 "Q" = 0.8 "Gain" = 4.0 }} }}
       {{ type = ladspa name = comp plugin = "{L}/sc4m_1916.so" label = sc4m
          control = {{ "RMS/peak" = 0 "Attack time (ms)" = 10 "Release time (ms)" = 250 "Threshold level (dB)" = -24
                      "Ratio (1:n)" = 3 "Knee radius (dB)" = 6 "Makeup gain (dB)" = 10 }} }}
       {{ type = ladspa name = amp plugin = "{L}/amp_1181.so" label = amp control = {{ "Amps gain (dB)" = 0 }} }}
       {{ type = ladspa name = lim plugin = "{L}/fast_lookahead_limiter_1913.so" label = fastLookaheadLimiter
          control = {{ "Input gain (dB)" = 0 "Limit (dB)" = -4 "Release time (s)" = 0.4 }} }}
     ]
     links = [ {links} {{ output = "comp:Output" input = "amp:Input" }} {{ output = "amp:Output" input = "lim:Input 1" }} ]
     inputs = [ "ns:Input" ]
     outputs = [ "lim:Output 1" ]
   }}
   audio.channels = 1
   audio.position = [ MONO ]
   capture.props = {{ node.name = "{self.IN}" node.passive = true target.object = "{target}" audio.rate = 48000 }}
   playback.props = {{ node.name = "{self.SRC}" node.description = "Micro propre" media.class = Audio/Source audio.rate = 48000 }}
 }} }}
]
''')
        self.proc = QtCore.QProcess()
        self.proc.setProgram("pipewire")
        self.proc.setArguments(["-c", self.path])
        self.proc.start()

    def find_node(self):
        try:
            for o in json.loads(subprocess.run(["pw-dump"], capture_output=True, text=True, timeout=3).stdout):
                if o.get("info", {}).get("props", {}).get("node.name") == self.IN:
                    self.node_id = o["id"]
                    return True
        except Exception:
            pass
        return False

    def flush(self):
        if self.node_id is None:
            return
        diff = {k: v for k, v in self.want.items() if self.params.get(k) != v}
        if not diff:
            return
        self.params.update(diff)
        arr = " ".join(f'"{k}" {v:.2f}' for k, v in diff.items())
        QtCore.QProcess.startDetached("pw-cli", ["set-param", str(self.node_id), "Props", f"{{ params = [ {arr} ] }}"])

    def stop(self):
        self.proc.terminate()
        self.proc.waitForFinished(500)


class Switch(QtWidgets.QAbstractButton):
    """Interrupteur façon « toggle »."""
    def __init__(self, checked=False):
        super().__init__()
        self.setCheckable(True)
        self.setChecked(checked)
        self.setFixedSize(38, 22)
        self.setCursor(QtCore.Qt.PointingHandCursor)

    def paintEvent(self, _):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        pal = self.palette()
        bg = QtGui.QColor(pal.color(QtGui.QPalette.Highlight if self.isChecked() else QtGui.QPalette.Mid))
        if not self.isEnabled():
            bg.setAlpha(90)
        p.setPen(QtCore.Qt.NoPen)
        p.setBrush(bg)
        p.drawRoundedRect(self.rect(), 11, 11)
        p.setBrush(QtGui.QColor("white"))
        p.drawEllipse(self.width() - 19 if self.isChecked() else 3, 3, 16, 16)


class Panel(QtWidgets.QWidget):
    """Panneau déroulant ouvert au clic gauche sur l'icône (en haut à droite)."""
    TITLE = "audio-follow-menu"

    def __init__(self, app):
        super().__init__(None, QtCore.Qt.Tool | QtCore.Qt.FramelessWindowHint | QtCore.Qt.WindowStaysOnTopHint)
        self.app = app
        self.setWindowTitle(self.TITLE)
        self.setObjectName("panel")
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        self.setStyleSheet("#panel{background:palette(window);border:1px solid palette(mid);}"
                           "QPushButton{padding:4px 10px;border-radius:6px;border:1px solid palette(mid);}"
                           "QPushButton:checked{background:palette(highlight);color:palette(highlighted-text);}")
        self.boxes = {}
        self.apps_sig = None
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(8)

        head = QtWidgets.QHBoxLayout()
        icon = QtWidgets.QLabel()
        icon.setPixmap(QtGui.QIcon.fromTheme("audio-headphones").pixmap(24, 24))
        title = QtWidgets.QLabel("<b>audio-follow</b>")
        title.setStyleSheet("font-size:15px;")
        head.addWidget(icon)
        head.addWidget(title, 1)
        head.addWidget(self.make_switch("enabled"))
        root.addLayout(head)

        root.addWidget(self.section("Casque"))
        root.addLayout(self.row("Audio spatial (haut / bas / gauche / droite)", "spatial"))
        self.no_hrtf = QtWidgets.QLabel("Fichier hrtf.sofa absent : simple panoramique gauche / droite avec le casque. "
                                        f"Le fichier va dans {DATA_DIR.replace(os.path.expanduser('~'), '~')}")
        self.no_hrtf.setWordWrap(True)
        root.addWidget(self.no_hrtf)
        root.addLayout(self.row("Bascule auto vers le casque", "headphones"))
        root.addLayout(self.row("Notification de connexion", "notify"))
        root.addWidget(self.section("Haut-parleurs"))
        root.addLayout(self.row("Panoramique gauche / droite", "pan"))
        root.addLayout(self.row("Le son suit l'écran", "screen"))
        root.addWidget(self.section("Fenêtre cachée (réduite, alt-tab, autre bureau)"))
        root.addLayout(self.row("Son étouffé, comme derrière une pièce", "muffle"))
        srow = QtWidgets.QHBoxLayout()
        lab = QtWidgets.QLabel("Intensité")
        self.slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.slider.setRange(0, 100)
        self.slider.setValue(app.conf["muffle_amount"])
        self.val = QtWidgets.QLabel(f"{app.conf['muffle_amount']} %")
        self.val.setMinimumWidth(40)
        self.slider.valueChanged.connect(app.set_amount)
        srow.addWidget(lab)
        srow.addWidget(self.slider, 1)
        srow.addWidget(self.val)
        root.addLayout(srow)

        root.addWidget(self.section("Micro"))
        root.addLayout(self.row("Micro propre (bruit supprimé, niveau égalisé)", "mic"))
        root.addLayout(self.slider_row("Voix plus grave", 0, 8, app.conf["mic_pitch"], app.set_mic_pitch,
                                       lambda v: "naturelle" if v == 0 else f"−{v / 2:g} demi-ton"))
        root.addLayout(self.slider_row("Volume", 0, 40, app.conf["mic_gain"], app.set_mic_gain,
                                       lambda v: f"+{v} dB"))

        root.addWidget(self.section("Applications  (Effets  ·  Solo)"))
        self.apps = QtWidgets.QVBoxLayout()
        self.apps.setSpacing(4)
        root.addLayout(self.apps)

        quit_btn = QtWidgets.QPushButton("Quitter")
        quit_btn.clicked.connect(QtWidgets.QApplication.quit)
        root.addWidget(quit_btn)
        self.setFixedWidth(400)

    def slider_row(self, label, lo, hi, val, setter, fmt):
        r = QtWidgets.QHBoxLayout()
        sl = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        sl.setRange(lo, hi)
        sl.setValue(val)
        out = QtWidgets.QLabel(fmt(val))
        out.setMinimumWidth(80)
        out.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)

        def changed(v):
            out.setText(fmt(v))
            setter(v)
        sl.valueChanged.connect(changed)
        r.addWidget(QtWidgets.QLabel(label))
        r.addWidget(sl, 1)
        r.addWidget(out)
        return r

    def section(self, text):
        l = QtWidgets.QLabel(text.upper())
        f = l.font()
        f.setPointSizeF(max(f.pointSizeF() - 1.5, 7))
        f.setBold(True)
        l.setFont(f)
        pal = l.palette()
        pal.setColor(QtGui.QPalette.WindowText, pal.color(QtGui.QPalette.PlaceholderText))
        l.setPalette(pal)
        l.setContentsMargins(0, 8, 0, 0)
        return l

    def make_switch(self, key):
        sw = Switch(self.app.conf[key])
        sw.toggled.connect(lambda v, k=key: self.app.toggle(k, v))
        self.boxes[key] = sw
        return sw

    def row(self, label, key):
        r = QtWidgets.QHBoxLayout()
        r.addWidget(QtWidgets.QLabel(label), 1)
        r.addWidget(self.make_switch(key))
        return r

    def sync(self):
        self.no_hrtf.setVisible(not hrtf())
        for k, sw in self.boxes.items():
            sw.blockSignals(True)
            sw.setChecked(self.app.conf[k])
            sw.blockSignals(False)
        self.slider.blockSignals(True)
        self.slider.setValue(self.app.conf["muffle_amount"])
        self.slider.blockSignals(False)
        self.val.setText(f"{self.app.conf['muffle_amount']} %")
        self.rebuild_apps(force=True)

    def rebuild_apps(self, force=False):
        apps = self.app.audio_apps()           # {clé: nom}
        sig = (tuple(sorted(apps)), frozenset(self.app.ignored), self.app.solo)
        if sig == self.apps_sig and not force:
            return
        self.apps_sig = sig
        while self.apps.count():
            it = self.apps.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
            elif it.layout():
                while it.layout().count():
                    w = it.layout().takeAt(0).widget()
                    if w:
                        w.deleteLater()
                it.layout().deleteLater()
        if not apps:
            self.apps.addWidget(QtWidgets.QLabel("Aucune application ne joue de son."))
        for key, name in sorted(apps.items(), key=lambda kv: kv[1].lower()):
            r = QtWidgets.QHBoxLayout()
            lab = QtWidgets.QLabel(name)
            lab.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Preferred)
            sw = Switch(key not in self.app.ignored)
            sw.setToolTip("Appliquer les effets à cette application")
            sw.toggled.connect(lambda v, k=key: self.app.set_ignored(k, not v))
            solo = QtWidgets.QPushButton("Solo")
            solo.setCheckable(True)
            solo.setChecked(self.app.solo == key)
            solo.setToolTip("N'entendre que cette application")
            solo.toggled.connect(lambda v, k=key: self.app.set_solo(k if v else None))
            r.addWidget(lab, 1)
            r.addWidget(sw)
            r.addWidget(solo)
            self.apps.addLayout(r)
        self.adjustSize()

    def event(self, e):
        if e.type() == QtCore.QEvent.WindowDeactivate and self.isVisible():
            QtCore.QTimer.singleShot(150, self.hide)
        return super().event(e)


class App(QtCore.QObject):
    def __init__(self):
        super().__init__()
        self.conf = {"enabled": True, "pan": True, "screen": True, "headphones": True,
                     "spatial": True, "muffle": True, "muffle_amount": 70, "notify": True, "ignored": [], "mic": True, "mic_pitch": 2, "mic_gain": 10, "mic_prev": ""}
        try:
            self.conf.update(json.load(open(CONF)))
        except Exception:
            pass
        subprocess.run(["pkill", "-f", "pipewire -c .*audio-follow/chains"], capture_output=True)

        self.ignored = set(self.conf.get("ignored", []))   # applis exclues des effets
        self.solo = None       # clé de l'appli isolée
        self.muted = set()
        self.windows = {}      # pid -> dict(cls, cx, cy, min, out)
        self.chains = {}       # id flux -> Chain
        self.cache = []        # flux pulse
        self.base = {}         # id flux -> volume de base (panoramique simple)
        self.last_set = {}     # id flux -> (L, R) appliqués
        self.last_cx = {}
        self.last_out = {}     # pid -> dernier écran
        self.hp_present = None

        self.watch = Watch()
        self.watch.window.connect(self.on_window)
        bus = QtDBus.QDBusConnection.sessionBus()
        bus.registerService("org.audiofollow")
        bus.registerObject("/", self.watch, QtDBus.QDBusConnection.ExportAllSlots)
        self.load_kwin_script("kwin_watch.js", SCRIPT_NAME)
        self.load_kwin_script("kwin_place.js", SCRIPT_NAME + "_place")

        self.sub = QtCore.QProcess()
        self.sub.readyReadStandardOutput.connect(self.on_pa_event)
        self.sub.start("pactl", ["subscribe"])
        self.hp_timer = QtCore.QTimer(singleShot=True, interval=400)
        self.hp_timer.timeout.connect(self.check_headphones)
        self.tick = QtCore.QTimer(interval=1000)       # découverte des nouveaux flux
        self.tick.timeout.connect(self.refresh)
        self.tick.start()
        self.flush_timer = QtCore.QTimer(interval=60)  # envoi groupé des réglages de filtres
        self.flush_timer.timeout.connect(lambda: [c.flush() for c in self.chains.values()])
        self.flush_timer.start()
        QtCore.QTimer.singleShot(500, self.check_headphones)

        self.mic = None
        self.mic_tries = 0
        self.build_tray()
        self.mic_timer = QtCore.QTimer(interval=700)
        self.mic_timer.timeout.connect(self.mic_tick)
        self.mic_timer.start()
        QtWidgets.QApplication.instance().aboutToQuit.connect(self.shutdown)

    # ---------- KWin ----------
    def load_kwin_script(self, file, name):
        bus = QtDBus.QDBusConnection.sessionBus()
        s = QtDBus.QDBusInterface("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting", bus)
        s.call("unloadScript", name)
        r = s.call("loadScript", os.path.join(HERE, file), name)
        sid = r.arguments()[0] if r.arguments() else -1
        if sid is not None and int(sid) >= 0:
            QtDBus.QDBusInterface("org.kde.KWin", f"/Scripting/Script{int(sid)}",
                                  "org.kde.kwin.Script", bus).call("run")

    # ---------- utilitaires ----------
    def save(self):
        json.dump(self.conf, open(CONF, "w"))

    def on(self, key):
        return self.conf["enabled"] and self.conf[key]

    @staticmethod
    def is_own(st):
        p = st.get("properties", {})
        return str(p.get("node.name", "")).startswith("af_") or "audio-follow" in str(p.get("media.name", ""))

    def refresh(self):
        self.cache = [s for s in pactl_json("list", "sink-inputs") if not self.is_own(s)]
        self.reconcile()
        self.apply_solo()
        if self.panel.isVisible():
            self.panel.rebuild_apps()

    @staticmethod
    def app_key(st):
        p = st.get("properties", {})
        return (p.get("application.process.binary") or p.get("application.name") or "?").lower()

    def audio_apps(self):
        out = {}
        for st in self.cache:
            out.setdefault(self.app_key(st), st.get("properties", {}).get("application.name") or self.app_key(st))
        return out

    def set_ignored(self, key, ignored):
        (self.ignored.add if ignored else self.ignored.discard)(key)
        self.conf["ignored"] = sorted(self.ignored)
        self.save()
        self.reconcile()

    def set_solo(self, key):
        self.solo = key
        self.apply_solo()
        if self.panel.isVisible():
            self.panel.rebuild_apps()

    def apply_solo(self):
        want = {st["index"] for st in self.cache if self.solo and self.app_key(st) != self.solo}
        for sid in want - self.muted:
            pactl("set-sink-input-mute", str(sid), "1")
        for sid in self.muted - want:
            pactl("set-sink-input-mute", str(sid), "0")
        self.muted = want

    def match_window(self, stream):
        p = stream.get("properties", {})
        try:
            pid = int(p.get("application.process.id", -1))
        except ValueError:
            pid = -1
        if pid in self.windows:
            return pid
        names = {p.get("application.process.binary", "").lower(), p.get("application.name", "").lower()} - {""}
        for wpid, w in reversed(list(self.windows.items())):
            c = w["cls"].lower()
            if c and any(c in n or n in c for n in names):
                return wpid
        return None

    # ---------- fenêtre déplacée ----------
    def on_window(self, pid, cls, cx, cy, minimized, output):
        old_out = self.last_out.get(pid)
        self.windows[pid] = dict(cls=cls, cx=cx, cy=cy, min=minimized, out=output)
        self.last_out[pid] = output
        for st in self.cache:
            if self.match_window(st) != pid:
                continue
            if self.on("screen") and old_out is not None and old_out != output and not self.hp_present:
                sink = self.sink_for_output(output)
                if sink and st["index"] not in self.chains:
                    pactl("move-sink-input", str(st["index"]), sink)
        self.reconcile(pid)

    def wants_chain(self, w):
        spatial = self.hp_present and self.on("spatial") and hrtf()
        return ("spatial" if spatial else "plain") if (spatial or (self.on("muffle") and w["min"])) else None

    def reconcile(self, only_pid=None):
        live = {st["index"] for st in self.cache}
        for sid in [i for i in self.chains if i not in live]:
            self.drop_chain(sid, move_back=False)
        for st in self.cache:
            sid = st["index"]
            pid = self.match_window(st)
            w = self.windows.get(pid) if pid is not None else None
            if self.app_key(st) in self.ignored:
                self.drop_chain(sid)
                if sid in self.last_set:
                    self.unpan(st)
                continue
            variant = self.wants_chain(w) if w else None
            ch = self.chains.get(sid)
            if ch and ch.variant != variant:
                self.drop_chain(sid)
                ch = None
            if variant and not ch:
                ch = self.chains[sid] = Chain(sid, variant)
            if ch:
                self.drive_chain(ch, w)
            elif w and self.on("pan") and (only_pid is None or only_pid == pid):
                self.apply_pan(st, w["cx"])
            elif sid in self.last_set and not self.on("pan"):
                self.unpan(st)

    def drive_chain(self, ch, w):
        if not ch.moved:
            if ch.node_id is None:
                ch.tries += 1
                if not ch.find_node():
                    if ch.tries > 8:
                        self.drop_chain(ch.sid)
                    return
            pactl("move-sink-input", str(ch.sid), ch.sink)
            ch.moved = True
        m = self.conf["muffle_amount"] / 100.0 if (self.on("muffle") and w["min"]) else 0.0
        freq = 20000.0 * (0.02 ** m)
        gain = 1.0 - 0.5 * m
        if ch.variant == "spatial":
            az = (-(min(max(w["cx"], 0), 1) - 0.5) * 2 * SPREAD_AZ) % 360
            el = (0.5 - min(max(w["cy"], 0), 1)) * 2 * SPREAD_EL
            ch.want = {"spat:Azimuth": az, "spat:Elevation": el, "lp:Freq": freq,
                       "mix:Gain 1": 0.5 * gain, "mix:Gain 2": 0.5 * gain}
        else:
            ch.want = {"gL:Mult": gain, "gR:Mult": gain, "lpL:Freq": freq, "lpR:Freq": freq}

    def drop_chain(self, sid, move_back=True):
        ch = self.chains.pop(sid, None)
        if not ch:
            return
        if move_back and ch.moved:
            pactl("move-sink-input", str(sid), "@DEFAULT_SINK@")
        ch.stop()

    # ---------- panoramique simple (sans casque) ----------
    def apply_pan(self, st, cx):
        sid = st["index"]
        if abs(self.last_cx.get(sid, -9) - cx) < 0.02:
            return
        vols = [v["value"] for v in st.get("volume", {}).values()]
        if not vols:
            return
        cur = max(vols)
        last = self.last_set.get(sid)
        if sid not in self.base or not last or abs(cur - max(last)) > 0.02 * 65536:
            self.base[sid] = cur
        base = self.base[sid]
        cx = min(max(cx, 0), 1)
        left = int(base * min(1.0, 0.4 + 1.2 * (1 - cx)))
        right = int(base * min(1.0, 0.4 + 1.2 * cx))
        self.last_cx[sid] = cx
        self.last_set[sid] = (left, right)
        pactl("set-sink-input-volume", str(sid), str(left), str(right))

    def unpan(self, st):
        sid = st["index"]
        b = self.base.get(sid)
        if b:
            pactl("set-sink-input-volume", str(sid), str(int(b)), str(int(b)))
        self.last_set.pop(sid, None)
        self.last_cx.pop(sid, None)

    def reset_pan(self):
        for st in self.cache:
            self.unpan(st)

    def sink_for_output(self, output):
        if re.match(r"(eDP|LVDS|DSI)", output):
            want = "speaker"
        else:
            m = re.search(r"(\d+)$", output)
            want = f"hdmi{m.group(1)}" if m else None
        if not want:
            return None
        for s in pactl_json("list", "sinks"):
            if want in s["name"].lower().replace("__", "").replace("_", ""):
                return s["name"]
        return None

    # ---------- casque ----------
    def headphone_sink(self):
        for s in pactl_json("list", "sinks"):
            n = s["name"].lower()
            if n.startswith("af_"):
                continue
            port = (s.get("active_port") or "").lower()
            if "bluez" in n or "usb" in n or "headphone" in port or "headset" in port:
                return s["name"], s.get("description", "Casque")
        return None

    def on_pa_event(self):
        data = bytes(self.sub.readAllStandardOutput()).decode(errors="ignore")
        if re.search(r"'(new|remove|change)' on (sink|card|server)", data):
            self.hp_timer.start()
        if re.search(r"'new' on sink-input", data):
            QtCore.QTimer.singleShot(150, self.refresh)

    def check_headphones(self):
        hp = self.headphone_sink()
        present = hp is not None
        if present == self.hp_present:
            return
        first = self.hp_present is None
        self.hp_present = present
        if first:
            return
        if present and self.conf["notify"] and self.conf["enabled"]:
            spatial = "Audio spatial désactivé" if not self.on("spatial") \
                else "Audio spatial actif : le son suit la fenêtre" if hrtf() \
                else "Fichier hrtf.sofa absent : panoramique gauche / droite"
            notify(f"Casque connecté : {hp[1]}", spatial)
        elif not present and self.conf["notify"] and self.conf["enabled"]:
            notify("Casque déconnecté", "Retour aux haut-parleurs")
        if self.on("headphones"):
            if present:
                target = hp[0]
            else:
                target = next((s["name"] for s in pactl_json("list", "sinks") if "speaker" in s["name"].lower()), None)
            if target:
                pactl("set-default-sink", target)
                for st in self.cache:
                    if st["index"] not in self.chains:
                        pactl("move-sink-input", str(st["index"]), target)
        self.refresh()

    # ---------- micro ----------
    def mic_tick(self):
        if not self.conf["mic"]:
            if self.mic:
                self.stop_mic()
            return
        if not self.mic:
            cur = pactl_text("get-default-source")
            if not cur or cur == MicChain.SRC:
                cur = self.conf.get("mic_prev") or cur
            if not cur or cur.endswith(".monitor"):
                return
            self.conf["mic_prev"] = cur
            self.save()
            self.set_input_volume(cur, MIC_INPUT_PCT)
            self.mic = MicChain(cur, self.conf["mic_pitch"] != 0)
            self.mic_tries = 0
            return
        if self.mic.with_pitch != (self.conf["mic_pitch"] != 0):
            self.stop_mic()
            return
        if self.mic.node_id is None:
            self.mic_tries += 1
            if not self.mic.find_node() and self.mic_tries > 10:
                self.stop_mic()
                self.conf["mic"] = False
            return
        if pactl_text("get-default-source") != MicChain.SRC and \
                any(MicChain.SRC in l for l in pactl_text("list", "short", "sources").splitlines()):
            if not getattr(self, "mic_user_off", False):
                pactl("set-default-source", MicChain.SRC)
        steps = self.conf["mic_pitch"]
        g = self.conf["mic_gain"]
        self.mic.want = {"comp:Makeup gain (dB)": float(min(g, 24)), "amp:Amps gain (dB)": float(max(0, g - 24))}
        if self.mic.with_pitch:
            self.mic.want.update({"pitch:Semitones": float(-(steps // 2)), "pitch:Cents": float(-50 * (steps % 2))})
        self.mic.flush()

    def set_input_volume(self, source, pct):
        pactl("set-source-volume", source, f"{pct}%")

    def stop_mic(self, restore=True):
        if self.mic and restore and self.conf.get("mic_prev"):
            self.set_input_volume(self.conf["mic_prev"], 100)
        if self.mic:
            self.mic.stop()
            self.mic = None
        prev = self.conf.get("mic_prev")
        if prev and pactl_text("get-default-source") == MicChain.SRC:
            pactl("set-default-source", prev)

    def set_mic_pitch(self, v):
        self.conf["mic_pitch"] = v
        self.save()

    def set_mic_gain(self, v):
        self.conf["mic_gain"] = v
        self.save()

    # ---------- icône + menu déroulant ----------
    def build_tray(self):
        self.tray = QtWidgets.QSystemTrayIcon()
        self.menu = QtWidgets.QMenu()
        self.acts = {}

        def add(key, label):
            a = self.menu.addAction(label)
            a.setCheckable(True)
            a.setChecked(self.conf[key])
            a.toggled.connect(lambda v, k=key: self.toggle(k, v))
            self.acts[key] = a

        add("enabled", "Activé")
        self.menu.addSeparator()
        add("spatial", "Audio spatial (haut/bas/gauche/droite) avec casque")
        add("pan", "Panoramique gauche/droite sans casque")
        add("screen", "Le son suit l'écran")
        add("headphones", "Bascule auto vers le casque")
        add("notify", "Notification casque")
        self.menu.addSeparator()
        add("muffle", "Fenêtre cachée : son étouffé (derrière une pièce)")

        self.menu.addSeparator()
        self.menu.addAction("Quitter", QtWidgets.QApplication.quit)
        self.tray.setContextMenu(self.menu)
        self.panel = Panel(self)
        self.tray.activated.connect(self.on_tray)
        self.refresh_icon()
        self.tray.show()

    def on_tray(self, reason):
        if reason == QtWidgets.QSystemTrayIcon.Trigger:       # clic gauche = panneau déroulant
            if self.panel.isVisible():
                self.panel.hide()
            else:
                self.panel.sync()
                self.panel.adjustSize()
                self.panel.show()
                self.panel.activateWindow()

    def set_amount(self, v):
        self.conf["muffle_amount"] = v
        self.panel.val.setText(f"{v} %")
        self.save()
        self.reconcile()

    def toggle(self, key, v):
        self.conf[key] = v
        self.save()
        if key == "mic" and not v:
            self.stop_mic()
        if not self.on("pan"):
            self.reset_pan()
        for k, act in self.acts.items():
            act.blockSignals(True)
            act.setChecked(self.conf[k])
            act.blockSignals(False)
        self.panel.sync()
        self.reconcile()
        self.refresh_icon()

    def refresh_icon(self):
        name = "audio-headphones" if self.conf["enabled"] else "audio-volume-muted"
        self.tray.setIcon(QtGui.QIcon.fromTheme(name))
        self.tray.setToolTip("audio-follow : " + ("activé" if self.conf["enabled"] else "désactivé"))

    def shutdown(self):
        self.stop_mic()
        self.solo = None
        self.apply_solo()
        for sid in list(self.chains):
            self.drop_chain(sid)
        self.reset_pan()


if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    a = App()
    sys.exit(app.exec())
