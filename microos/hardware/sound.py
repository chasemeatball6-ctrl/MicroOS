"""Volume control (ALSA amixer) and tiny generated UI sounds."""
import array
import math
import re

from ..core import util, log

L = log.get("sound")


class Sound:
    def __init__(self, settings):
        self.settings = settings
        self.control = None
        self.available = None
        self._mixer_ok = None
        self._sounds = {}

    def detect(self):
        rc, out, _ = util.run(["amixer", "scontrols"], timeout=3)
        self.available = False
        if rc == 0:
            names = re.findall(r"'([^']+)'", out)
            for pref in ("Master", "PCM", "Speaker", "Headphone", "HDMI", "Digital"):
                for n in names:
                    if n.startswith(pref):
                        self.control = n
                        self.available = True
                        return True
            if names:
                self.control = names[0]
                self.available = True
        return self.available

    def get_volume(self):
        if self.available is None:
            self.detect()
        if not self.available:
            return None
        rc, out, _ = util.run(["amixer", "-M", "sget", self.control], timeout=3)
        m = re.search(r"\[(\d+)%\]", out)
        return int(m.group(1)) if m else None

    def set_volume(self, pct):
        pct = int(util.clamp(pct, 0, 100))
        self.settings.set("sound.volume", pct, defer=True)
        if self.available is None:
            self.detect()
        if self.available:
            util.bg(util.run, ["amixer", "-q", "-M", "sset", self.control, "%d%%" % pct], 3)
        return pct

    # --- generated beeps (no sound files needed) -----------------------
    def _mixer(self):
        if self._mixer_ok is None:
            try:
                import pygame
                pygame.mixer.init(22050, -16, 1, 512)
                self._mixer_ok = True
            except Exception as e:
                L.info("audio output unavailable: %s", e)
                self._mixer_ok = False
        return self._mixer_ok

    def _tone(self, name, notes):
        if name in self._sounds:
            return self._sounds[name]
        import pygame
        rate = 22050
        buf = array.array("h")
        for freq, dur in notes:
            n = int(rate * dur)
            for i in range(n):
                env = min(1.0, i / 200.0) * min(1.0, (n - i) / 400.0)
                buf.append(int(9000 * env * math.sin(2 * math.pi * freq * i / rate)))
        snd = pygame.mixer.Sound(buffer=buf.tobytes())
        self._sounds[name] = snd
        return snd

    def play(self, name, notes):
        if not self._mixer():
            return
        try:
            self._tone(name, notes).play()
        except Exception:
            pass

    def notify(self):
        self.play("notify", [(880, 0.08), (1320, 0.12)])

    def click(self):
        self.play("click", [(1800, 0.015)])

    def startup(self):
        self.play("startup", [(523, 0.12), (659, 0.12), (784, 0.12), (1047, 0.25)])

    def alarm(self):
        self.play("alarm", [(988, 0.2), (0, 0.1), (988, 0.2), (0, 0.1), (988, 0.2)])
