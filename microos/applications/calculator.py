"""MOS Calculator: standard keypad in portrait, scientific keypad alongside
in landscape.  Expressions are parsed by a small safe evaluator (no eval)."""
import ast
import math
import operator

import pygame

from ..launcher.appbase import App as BaseApp
from ..themes.palette import mix

OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
       ast.Pow: operator.pow, ast.Mod: operator.mod, ast.USub: operator.neg, ast.UAdd: operator.pos}
FUNCS = {"sin": lambda x: math.sin(math.radians(x)), "cos": lambda x: math.cos(math.radians(x)),
         "tan": lambda x: math.tan(math.radians(x)), "sqrt": math.sqrt, "log": math.log10, "ln": math.log,
         "abs": abs, "fact": lambda x: float(math.factorial(int(x)))}
CONST = {"pi": math.pi, "e": math.e}


def evaluate(expr):
    expr = expr.replace("×", "*").replace("÷", "/").replace("^", "**").replace("π", "pi").replace("√", "sqrt")
    if expr.count("(") > expr.count(")"):
        expr += ")" * (expr.count("(") - expr.count(")"))
    tree = ast.parse(expr, mode="eval")

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return float(n.value)
        if isinstance(n, ast.BinOp) and type(n.op) in OPS:
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Pow) and abs(b) > 1000:
                raise ValueError("too large")
            return OPS[type(n.op)](a, b)
        if isinstance(n, ast.UnaryOp) and type(n.op) in OPS:
            return OPS[type(n.op)](ev(n.operand))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in FUNCS and len(n.args) == 1:
            return FUNCS[n.func.id](ev(n.args[0]))
        if isinstance(n, ast.Name) and n.id in CONST:
            return CONST[n.id]
        raise ValueError("invalid")
    return ev(tree)


def fmt(v):
    if v == int(v) and abs(v) < 1e15:
        return str(int(v))
    s = "%.10g" % v
    return s


BASIC = [["C", "(", ")", "÷"], ["7", "8", "9", "×"], ["4", "5", "6", "-"], ["1", "2", "3", "+"], ["0", ".", "⌫", "="]]
SCI = [["sin", "cos", "tan"], ["ln", "log", "√"], ["^", "π", "e"], ["%", "fact", "abs"], ["(", ")", "ans"]]


class App(BaseApp):
    def __init__(self, shell, info):
        super().__init__(shell, info)
        self.expr = ""
        self.result = ""
        self.ans = 0.0
        self.history = []

    def press(self, k):
        if k == "C":
            self.expr, self.result = "", ""
        elif k == "⌫":
            self.expr = self.expr[:-1]
        elif k == "=":
            try:
                v = evaluate(self.expr.replace("ans", repr(self.ans)))
                self.history.insert(0, "%s = %s" % (self.expr, fmt(v)))
                self.history = self.history[:20]
                self.ans = v
                self.expr = fmt(v)
                self.result = ""
            except ZeroDivisionError:
                self.result = "Can't divide by zero"
            except (ValueError, SyntaxError, OverflowError, TypeError):
                self.result = "Error"
            return
        elif k in ("sin", "cos", "tan", "ln", "log", "√", "fact", "abs"):
            self.expr += ("sqrt" if k == "√" else k) + "("
        else:
            self.expr += k
        try:
            self.result = fmt(evaluate(self.expr.replace("ans", repr(self.ans)))) if self.expr else ""
        except Exception:
            self.result = ""

    def draw(self, ui, rect):
        t = ui.t
        content, act = self.header(ui, rect, "Calculator", [("hist", "list")])
        if act == "hist":
            self.shell.menu((ui.px, ui.py), [(h, None, lambda h=h: setattr(self, "expr", h.split(" = ")[1]))
                                             for h in self.history] or [("No history", None, None)], "History")
        for k in ui.keys:
            m = {"enter": "=", "backspace": "⌫", "esc": "C", "delete": "C"}
            if k.key in m:
                self.press(m[k.key])
            elif k.char and k.char in "0123456789.+-*/()^%":
                self.press({"*": "×", "/": "÷"}.get(k.char, k.char))
        ui.keys = [k for k in ui.keys if k.key not in ("backspace", "esc", "enter")]
        if content.w > ui.dp(900):
            content = pygame.Rect(content.centerx - ui.dp(450), content.y, ui.dp(900), content.h)
        land = content.w > content.h * 1.1
        disp_h = int(content.h * (0.3 if not land else 0.32))
        disp = pygame.Rect(content.x + ui.dp(12), content.y, content.w - ui.dp(24), disp_h)
        ui.label(ui.text.ellipsize(self.expr or "0", ui.sp(30), disp.w) if len(self.expr) < 40 else "…" + self.expr[-30:],
                 disp.right, disp.centery - ui.dp(4), 30 if disp.h > ui.dp(70) else 22, t["text"], anchor="mr", maxw=disp.w)
        if self.result:
            ui.label(self.result, disp.right, disp.bottom - ui.dp(6), 15, t["text2"], anchor="br", maxw=disp.w)
        pad = pygame.Rect(content.x + ui.dp(6), disp.bottom + ui.dp(4), content.w - ui.dp(12), content.h - disp_h - ui.dp(8))
        if land:
            sw = int(pad.w * 0.42)
            self._grid(ui, pygame.Rect(pad.x, pad.y, sw, pad.h), SCI, sci=True)
            self._grid(ui, pygame.Rect(pad.x + sw + ui.dp(6), pad.y, pad.w - sw - ui.dp(6), pad.h), BASIC)
        else:
            self._grid(ui, pad, BASIC)

    def _grid(self, ui, r, rows, sci=False):
        t = ui.t
        nr = len(rows)
        nc = len(rows[0])
        kw = r.w / float(nc)
        kh = r.h / float(nr)
        for ri, row in enumerate(rows):
            for ci, k in enumerate(row):
                kr = pygame.Rect(int(r.x + ci * kw) + 2, int(r.y + ri * kh) + 2, int(kw) - 4, int(kh) - 4)
                style = "filled" if k == "=" else "tonal" if (k in "÷×-+" or k in ("C", "⌫", "(", ")")) and not sci else "outline"
                if sci:
                    style = "outline"
                rid = "calc:%s:%d:%d" % ("s" if sci else "b", ri, ci)
                if ui.button(rid, kr, k, style, color=t["danger"] if k == "C" else None):
                    self.press(k)
