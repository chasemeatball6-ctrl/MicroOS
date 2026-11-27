"""MOS Music test in the simulator with real audio files.

Generates short tagged tracks with ffmpeg (MP3, OGG, FLAC, WAV) in a fresh
~/Music, then checks the library scan, touch, mouse and keyboard control and
media keys. Audio goes to SDL's dummy driver (no sound card in CI), so this
proves decoding/playback state, not that you hear it through a speaker.
"""
import os
import shutil
import subprocess
import sys
import time

os.environ["SDL_AUDIODRIVER"] = "dummy"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sim import make_shell, Script, tap, key  # noqa

OUT = os.environ.get("MOS_SHOTS", "/tmp/mos-shots/music")
results = []
TRACKS = [("Test Tone A", "Tone Makers", "Signals", "mp3", 440), ("Test Tone B", "Tone Makers", "Signals", "ogg", 550),
          ("Low Hum", "Bass Lab", "Frequencies", "flac", 110), ("Click Track", "Bass Lab", "Frequencies", "wav", 880)]


def check(name, cond, detail=""):
    results.append((name, bool(cond)))
    print(("PASS  " if cond else "FAIL  ") + name + (("   [%s]" % (detail,)) if detail != "" and not cond else ""))


def make_tracks(music):
    os.makedirs(music, exist_ok=True)
    for i, (title, artist, album, ext, hz) in enumerate(TRACKS):
        f = os.path.join(music, "%02d %s.%s" % (i + 1, title, ext))
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=%d:duration=40" % hz,
                        "-metadata", "title=" + title, "-metadata", "artist=" + artist, "-metadata", "album=" + album,
                        "-metadata", "track=%d" % (i + 1), f], check=True)


def run(size):
    sh, home = make_shell(size)
    tag = "%dx%d" % size
    from microos.core import paths
    from microos.core.input import Ev
    make_tracks(paths.USER_DIRS["Music"])
    crashes = []
    orig = sh._crash
    sh._crash = lambda a, e: (crashes.append((a, e)), orig(a, e))
    st = {}
    m = lambda s: s.apps["music"]  # noqa

    def rect_of(s, rid):
        return next((rc for r, rc, _ in s.ui.prev_regions if r == rid), None)

    def tap_region(rid, src="touch", kind="tap"):
        def f(s):
            r = rect_of(s, rid)
            check("found %s on screen (%s)" % (rid, tag), r is not None)
            if r is None:
                return
            x, y = r.centerx, r.centery
            if kind == "tap":
                ins = tap(x, y, src)
            elif kind == "rclick":
                ins = [("ev", Ev("hover", x, y, "mouse")), ("ev", Ev("rclick", x, y, "mouse")), ("wait", 0.1)]
            st["script"].steps[0:0] = ins
        return ("call", f)

    def scanned(s):
        return "music" in s.apps and m(s).scan is None and len(m(s).lib) == 4

    def chk_lib(s):
        lib = m(s).lib
        check("library found all 4 files (MP3/OGG/FLAC/WAV) (%s)" % tag, len(lib) == 4)
        t = {x["title"]: x for x in lib}
        check("tags read: title, artist, album (%s)" % tag, t.get("Low Hum", {}).get("artist") == "Bass Lab"
              and t.get("Test Tone B", {}).get("album") == "Signals", list(t))
        check("durations read (%s)" % tag, all(38 <= (x["duration"] or 0) <= 42 for x in lib), [x["duration"] for x in lib])

    def chk_playing(name):
        def f(s):
            cur = m(s).current
            check("%s (%s)" % (name, tag), m(s).playing and not m(s).paused and cur is not None, (m(s).playing, m(s).error))
            st["cur"] = cur and cur["title"]
        return ("call", f)

    def chk(name, fn):
        return ("call", lambda s: check("%s (%s)" % (name, tag), fn(s), (m(s).playing, m(s).paused, m(s).volume, m(s).qi)))

    steps = [("until", lambda s: s.mode == "lock", 10), ("call", lambda s: s.unlock()),
             ("call", lambda s: s.launch("music")), ("until", scanned, 20), ("wait", 0.3), ("call", chk_lib),
             ("shot", "music_library_" + tag),
             # touch: tap a song
             tap_region("music:s:0:songs"), ("wait", 0.4), chk_playing("tap a song plays it"),
             ("call", lambda s: check("now-playing notification posted (%s)" % tag,
                                      any(n.key == "music:now" for n in s.notifications.items)))]
    steps += [("shot", "music_playing_" + tag),
              # keyboard
              ("call", lambda s: st.__setitem__("qi", m(s).qi))] + key("space", " ") + [("wait", 0.2),
              chk("Space pauses", lambda s: m(s).paused)] + key("space", " ") + [("wait", 0.2),
              chk("Space resumes", lambda s: m(s).playing and not m(s).paused)] + key("n", "n") + [("wait", 0.3),
              chk("N = next song", lambda s: m(s).qi == st["qi"] + 1)] + [("ev", Ev("key", key="right", mods={"shift"})), ("wait", 0.3),
              chk("Shift+Right seeks forward 10 s", lambda s: m(s).position() >= 9.5),
              ("call", lambda s: st.__setitem__("vol", m(s).volume))] + [("ev", Ev("key", key="down", mods={"shift"})), ("wait", 0.1),
              chk("Shift+Down lowers the volume", lambda s: m(s).volume < st["vol"])] + key("equal", "=") + [("wait", 0.1),
              chk("+ raises the volume", lambda s: abs(m(s).volume - st["vol"]) < 0.01)] + key("down") + [("wait", 0.1),
              chk("plain arrows still move keyboard focus", lambda s: s.ui.nav_mode and m(s).volume == st["vol"])] + key("s", "s") + [("wait", 0.1),
              chk("S toggles shuffle", lambda s: m(s).shuffle)] + key("r", "r") + [("wait", 0.1),
              chk("R cycles repeat", lambda s: m(s).repeat == "all")] + key("q", "q") + [("wait", 0.2),
              chk("Q shows the queue", lambda s: m(s).tab == "queue"), ("shot", "music_queue_" + tag),
              ("call", lambda s: setattr(m(s), "tab", "songs")), ("wait", 0.2)]
    # media keys work from anywhere (go home first)
    steps += [("call", lambda s: s.go_home()), ("wait", 0.2)] + key("playpause") + [("wait", 0.2),
              chk("media Play/Pause key works from the home screen", lambda s: m(s).paused)] + key("playpause") + \
             [("wait", 0.2), ("call", lambda s: st.__setitem__("qi", m(s).qi))] + key("nextsong") + [("wait", 0.3),
              chk("media Next key works from the home screen", lambda s: m(s).qi == (st["qi"] + 1) % 4),
              ("call", lambda s: s.launch("music")), ("wait", 0.4),
              # mouse: right-click a song = menu
              tap_region("music:s:1:songs", kind="rclick"), ("wait", 0.3),
              ("call", lambda s: check("mouse right-click opens the song menu (%s)" % tag, 
                                       any(type(d).__name__ == "Menu" for d in s.dialogs))),
              ("shot", "music_menu_" + tag), ("call", lambda s: s.dialogs.clear())]
    steps += [("call", lambda s: m(s).stop()), ("call", lambda s: check("stop clears the notification (%s)" % tag,
                                                                    not any(n.key == "music:now" for n in s.notifications.items))),
              ("call", lambda s: s.close_all_apps())]
    st["script"] = Script(steps, OUT)
    sh.run(st["script"])
    check("no crash (%s)" % tag, not crashes, crashes)
    shutil.rmtree(home, ignore_errors=True)


if __name__ == "__main__":
    if not shutil.which("ffmpeg"):
        print("SKIP: ffmpeg not installed")
        sys.exit(0)
    run((480, 320))
    run((320, 480))
    failed = [n for n, ok in results if not ok]
    print("%d passed, %d failed" % (len(results) - len(failed), len(failed)))
    sys.exit(1 if failed else 0)
