"""MOS Terminal: a real shell on a pseudo-terminal.

A small VT100 subset is interpreted (cursor movement, erase, CR/LF, colours
are stripped) which is enough for bash, ls, top -b, nano-less editing and
most command-line tools.  Full-screen curses programs are not supported
(documented limitation).  An extra key row provides Tab, Ctrl-C, arrows,
Esc and | ~ / for the on-screen keyboard.
"""
import fcntl
import os
import pty
import re
import select
import signal
import struct
import termios
import threading

import pygame

from ..core import paths, util
from ..launcher.appbase import App as BaseApp

CSI = re.compile(r"\x1b\[([0-9;?]*)([A-Za-z@])|\x1b\][^\x07]*\x07|\x1b[()][A-Z0-9]|\x1b[=>]")


class Screen:
    def __init__(self, cols, rows):
        self.cols, self.rows = cols, rows
        self.lines = [[]]
        self.cx = 0
        self.max_lines = 600

    def feed(self, s):
        pos = 0
        for m in CSI.finditer(s):
            self._text(s[pos:m.start()])
            self._csi(m.group(1), m.group(2))
            pos = m.end()
        self._text(s[pos:])

    def _cur(self):
        return self.lines[-1]

    def _text(self, s):
        for ch in s:
            if ch == "\n":
                self.lines.append([])
                self.cx = 0
                if len(self.lines) > self.max_lines:
                    del self.lines[:len(self.lines) - self.max_lines]
            elif ch == "\r":
                self.cx = 0
            elif ch == "\b":
                self.cx = max(0, self.cx - 1)
            elif ch == "\x07":
                pass
            elif ch == "\t":
                for _ in range(8 - self.cx % 8):
                    self._put(" ")
            elif ch >= " ":
                self._put(ch)

    def _put(self, ch):
        line = self._cur()
        if self.cx >= self.cols:
            self.lines.append([])
            self.cx = 0
            line = self._cur()
        while len(line) < self.cx:
            line.append(" ")
        if self.cx < len(line):
            line[self.cx] = ch
        else:
            line.append(ch)
        self.cx += 1

    def _csi(self, args, cmd):
        n = int(args.split(";")[0]) if args and args.split(";")[0].isdigit() else 1
        line = self._cur()
        if cmd == "K":
            mode = int(args) if args.isdigit() else 0
            if mode == 0:
                del line[self.cx:]
            elif mode == 2:
                line.clear()
        elif cmd == "C":
            self.cx += n
        elif cmd == "D":
            self.cx = max(0, self.cx - n)
        elif cmd == "G":
            self.cx = max(0, n - 1)
        elif cmd == "J" and args in ("2", "3"):
            self.lines = [[]]
            self.cx = 0
        elif cmd == "H" and not args:
            self.lines.append([])
            self.cx = 0
        elif cmd == "P":
            del line[self.cx:self.cx + n]
        elif cmd == "@":
            for _ in range(n):
                line.insert(self.cx, " ")


class App(BaseApp):
    def __init__(self, shell, info):
        super().__init__(shell, info)
        self.screen = None
        self.pid = None
        self.fd = None
        self.lock = threading.Lock()
        self.dead = False
        self.size = None
        self.font_size = 12

    def _spawn(self, cols, rows):
        self.screen = Screen(cols, rows)
        try:
            pid, fd = pty.fork()
        except OSError as e:
            self.screen.feed("Cannot start a shell: %s\n" % e)
            self.dead = True
            return
        if pid == 0:
            env = dict(os.environ)
            env.update({"TERM": "vt100", "COLUMNS": str(cols), "LINES": str(rows), "PS1": r"\u@\h:\w$ ",
                        "HOME": paths.HOME, "PAGER": "cat"})
            os.chdir(paths.HOME)
            sh = "/bin/bash" if os.path.exists("/bin/bash") else "/bin/sh"
            os.execvpe(sh, [sh, "-i"], env)
        self.pid, self.fd = pid, fd
        self._winsize(cols, rows)
        threading.Thread(target=self._reader, daemon=True).start()

    def _winsize(self, cols, rows):
        try:
            fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
        except OSError:
            pass

    def _reader(self):
        while True:
            try:
                r, _, _ = select.select([self.fd], [], [], 1.0)
                if not r:
                    if self.dead:
                        break
                    continue
                data = os.read(self.fd, 4096)
            except OSError:
                break
            if not data:
                break
            with self.lock:
                self.screen.feed(data.decode("utf8", "replace"))
            util.wake()
        self.dead = True
        util.wake()

    def write(self, s):
        if self.fd is not None and not self.dead:
            try:
                os.write(self.fd, s.encode())
            except OSError:
                pass

    def close(self):
        self.dead = True
        if self.pid:
            try:
                os.kill(self.pid, signal.SIGHUP)
                os.waitpid(self.pid, os.WNOHANG)
            except OSError:
                pass

    def draw(self, ui, rect):
        t = ui.t
        content, act = self.header(ui, rect, "Terminal", [("smaller", "minus"), ("bigger", "plus"), ("restart", "refresh")])
        if act == "smaller":
            self.font_size = max(8, self.font_size - 1)
        elif act == "bigger":
            self.font_size = min(20, self.font_size + 1)
        elif act == "restart":
            self.close()
            self.screen = None
            self.dead = False
        keys_h = ui.dp(36)
        term = pygame.Rect(content.x, content.y, content.w, content.h - keys_h)
        fs = ui.sp(self.font_size)
        f = ui.text.font(fs, mono=True)
        cw, lh = f.size("M")[0], f.get_linesize()
        cols, rows = max(20, (term.w - ui.dp(8)) // cw), max(5, (term.h - ui.dp(4)) // lh)
        if self.screen is None:
            self._spawn(cols, rows)
        elif (cols, rows) != (self.screen.cols, self.screen.rows):
            self.screen.cols, self.screen.rows = cols, rows
            self._winsize(cols, rows)
        pygame.draw.rect(ui.surf, (6, 6, 10), term)
        ui.region("term:area", term)
        if ui.clicked("term:area"):
            ui.focus = "term:area"
        if ui.focus == "term:area":
            ui.focus_seen = True
            for k in ui.keys:
                self._key(k)
            ui.keys = []
        with self.lock:
            lines = ["".join(l) for l in self.screen.lines]
            cx = self.screen.cx
        st = ui.state.setdefault("term:scroll", 0)
        if ui.wheel_y and term.collidepoint(ui.px, ui.py):
            st = max(0, min(len(lines) - rows, st + ui.wheel_y * 3))
        if ui.active == "term:area" and ui.down and ui.moved:
            st = max(0, min(len(lines) - rows, st + ui.dy // max(1, lh // 2)))
        if ui.keys or ui.pressed and ui.active == "term:area" and not ui.moved:
            pass
        ui.state["term:scroll"] = st
        vis = lines[max(0, len(lines) - rows - st):len(lines) - st]
        y = term.y + ui.dp(2)
        green = (190, 230, 200)
        for ln in vis:
            if ln:
                ui.surf.blit(ui.text.render(ln[:cols], fs, green, mono=True), (term.x + ui.dp(4), y))
            y += lh
        if st == 0 and int(ui.now * 2) % 2 == 0 and ui.focus == "term:area":
            pygame.draw.rect(ui.surf, green, (term.x + ui.dp(4) + cx * cw, term.y + ui.dp(2) + (len(vis) - 1) * lh, cw, lh))
        if ui.focus == "term:area":
            ui.request_tick(ui.now + 0.5)
        if self.dead:
            ui.label("[process exited - tap restart]", term.centerx, term.bottom - ui.dp(14), 11, t["warn"], anchor="c")
        # extra keys row
        kr = pygame.Rect(content.x, term.bottom, content.w, keys_h)
        pygame.draw.rect(ui.surf, t["surface"], kr)
        extra = [("Esc", "\x1b"), ("Tab", "\t"), ("Ctrl-C", "\x03"), ("Ctrl-D", "\x04"), ("↑", "\x1b[A"), ("↓", "\x1b[B"),
                 ("←", "\x1b[D"), ("→", "\x1b[C"), ("|", "|"), ("~", "~"), ("/", "/"), ("-", "-")]
        n = len(extra) if kr.w > ui.dp(480) else 8
        w = kr.w / float(n)
        for i, (lab, seq) in enumerate(extra[:n]):
            if ui.button("term:x:%d" % i, (int(kr.x + i * w) + 2, kr.y + 3, int(w) - 4, keys_h - 6), lab, "text"):
                self.write(seq)
                ui.focus = "term:area"

    def _key(self, k):
        m = {"enter": "\r", "backspace": "\x7f", "tab": "\t", "esc": "\x1b", "up": "\x1b[A", "down": "\x1b[B",
             "right": "\x1b[C", "left": "\x1b[D", "home": "\x1b[H", "end": "\x1b[F", "delete": "\x1b[3~"}
        if "ctrl" in k.mods and len(k.key) == 1 and k.key.isalpha():
            self.write(chr(ord(k.key) - 96))
        elif k.key in m:
            self.write(m[k.key])
        elif k.char:
            self.write(k.char)
        self.shell.ui.state["term:scroll"] = 0
