"""Small immediate-mode widget kit for the studio (pygame only)."""
import math

import pygame

BG = (20, 22, 28)
PANEL = (30, 33, 42)
PANEL2 = (40, 44, 57)
LINE = (62, 67, 84)
TEXT = (226, 229, 236)
DIM = (140, 146, 162)
ACCENT = (255, 102, 170)
OK = (110, 214, 140)
WARN = (255, 196, 90)
BAD = (255, 104, 104)
BLUE = (98, 170, 255)
PALETTE = [BLUE, ACCENT, OK, WARN, (178, 140, 255), (90, 220, 220), (255, 150, 90), (200, 200, 200)]

_fonts = {}
TIP = [""]


def font(size):
    if size not in _fonts:
        _fonts[size] = pygame.font.SysFont("segoeui,helvetica,arial,dejavusans", size)
    return _fonts[size]


def text(surf, s, pos, color=TEXT, size=15, anchor="tl", width=None):
    f = font(size)
    s = str(s)
    if width is not None and f.size(s)[0] > width:
        while s and f.size(s + "…")[0] > width:
            s = s[:-1]
        s += "…"
    img = f.render(s, True, color)
    r = img.get_rect()
    setattr(r, {"tl": "topleft", "tr": "topright", "mc": "center", "ml": "midleft",
                "mr": "midright"}[anchor], pos)
    surf.blit(img, r)
    return r


def hover(rect):
    return rect.collidepoint(pygame.mouse.get_pos())


def fmt(v):
    if isinstance(v, bool):
        return "on" if v else "off"
    if isinstance(v, int) or (isinstance(v, float) and abs(v) >= 1000):
        return f"{int(v):,}".replace(",", " ")
    if isinstance(v, float):
        return f"{v:.3g}" if abs(v) < 0.01 and v != 0 else f"{v:.3f}".rstrip("0").rstrip(".")
    return str(v)


class Button:
    def __init__(self, rect, label, cb, kind="normal", enabled=True, tip="", toggled=None):
        self.rect = pygame.Rect(rect)
        self.label, self.cb, self.kind, self.tip = label, cb, kind, tip
        self.enabled, self.toggled = enabled, toggled

    def _on(self):
        return self.enabled() if callable(self.enabled) else self.enabled

    def draw(self, surf, dy=0):
        r = self.rect.move(0, dy)
        on = self._on()
        base = {"normal": PANEL2, "accent": ACCENT, "danger": (150, 60, 66)}[self.kind]
        if self.toggled and self.toggled():
            base = (70, 110, 180)
        if hover(r) and on:
            base = tuple(min(255, c + 22) for c in base)
            TIP[0] = self.tip
        if not on:
            base = (34, 37, 46)
        pygame.draw.rect(surf, base, r, border_radius=6)
        label = self.label() if callable(self.label) else self.label
        text(surf, label, r.center, TEXT if on else (95, 100, 115), 14, "mc", r.w - 8)

    def handle(self, e, dy=0):
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and self.rect.move(0, dy).collidepoint(e.pos) and self._on():
            self.cb()
            return True
        return False


class Slider:
    """Float / int parameter slider. Local value while dragging, commit on release."""
    H = 38

    def __init__(self, x, y, w, param, get, commit):
        self.rect = pygame.Rect(x, y, w, self.H)
        self.p, self.get, self.commit = param, get, commit
        self.drag, self.local = False, None
        self.pending = None          # callable -> True while the edit is queued

    def _frac(self, v):
        p = self.p
        if p.log:
            return (math.log(max(v, p.lo)) - math.log(p.lo)) / (math.log(p.hi) - math.log(p.lo))
        return (v - p.lo) / (p.hi - p.lo)

    def _value(self, f):
        p = self.p
        f = min(max(f, 0.0), 1.0)
        v = math.exp(math.log(p.lo) + f * (math.log(p.hi) - math.log(p.lo))) if p.log else p.lo + f * (p.hi - p.lo)
        if p.step:
            v = round(v / p.step) * p.step
        if p.kind == "int":
            v = int(round(v))
            if p.log:                       # keep log-int sliders readable
                mag = 10 ** max(int(math.log10(max(v, 1))) - 1, 0)
                v = int(round(v / mag) * mag)
        return min(max(v, p.lo), p.hi)

    def track(self, dy=0):
        r = self.rect.move(0, dy)
        return pygame.Rect(r.x, r.y + 24, r.w, 8)

    def draw(self, surf, dy=0):
        r = self.rect.move(0, dy)
        v = self.local if self.local is not None else self.get()
        v = self.p.default if v is None else v
        text(surf, self.p.label, (r.x, r.y), TEXT, 13, width=r.w - 70)
        text(surf, fmt(v), (r.right, r.y), ACCENT if self.drag else DIM, 13, "tr")
        if self.pending and self.pending():
            pygame.draw.circle(surf, WARN, (r.x - 7, r.y + 8), 4)
            if hover(r):
                TIP[0] = "queued: the trainer applies it at the end of the current rollout (or when it starts)"
        t = self.track(dy)
        pygame.draw.rect(surf, PANEL2, t, border_radius=4)
        f = min(max(self._frac(float(v)), 0), 1)
        pygame.draw.rect(surf, ACCENT if self.drag else BLUE, (t.x, t.y, max(int(t.w * f), 4), t.h), border_radius=4)
        pygame.draw.circle(surf, TEXT, (t.x + int(t.w * f), t.centery), 6)
        if hover(r):
            TIP[0] = self.p.tip

    def handle(self, e, dy=0):
        t = self.track(dy).inflate(8, 16)
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and t.collidepoint(e.pos):
            self.drag = True
        if self.drag and e.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEMOTION):
            tr = self.track(dy)
            self.local = self._value((e.pos[0] - tr.x) / tr.w)
            return True
        if e.type == pygame.MOUSEBUTTONUP and e.button == 1 and self.drag:
            self.drag = False
            if self.local is not None:
                self.commit(self.p.key, self.local)
            return True
        return False


class Toggle:
    H = 26

    def __init__(self, x, y, w, param, get, commit):
        self.rect = pygame.Rect(x, y, w, self.H)
        self.p, self.get, self.commit = param, get, commit
        self.pending = None

    def draw(self, surf, dy=0):
        r = self.rect.move(0, dy)
        if self.pending and self.pending():
            pygame.draw.circle(surf, WARN, (r.x - 7, r.centery), 4)
        on = bool(self.get() if self.get() is not None else self.p.default)
        text(surf, self.p.label, (r.x, r.centery), TEXT, 13, "ml", r.w - 50)
        sw = pygame.Rect(r.right - 38, r.y + 3, 38, 20)
        pygame.draw.rect(surf, ACCENT if on else PANEL2, sw, border_radius=10)
        pygame.draw.circle(surf, TEXT, (sw.right - 10 if on else sw.x + 10, sw.centery), 7)
        if hover(r):
            TIP[0] = self.p.tip

    def handle(self, e, dy=0):
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and self.rect.move(0, dy).collidepoint(e.pos):
            cur = bool(self.get() if self.get() is not None else self.p.default)
            self.commit(self.p.key, not cur)
            return True
        return False


class Choice:
    """Click to cycle through choices; shows 'label: value'."""
    H = 30

    def __init__(self, rect, label, choices, get, set_, tip=""):
        self.rect = pygame.Rect(rect)
        self.label, self.choices, self.get, self.set, self.tip = label, choices, get, set_, tip

    def _choices(self):
        return self.choices() if callable(self.choices) else self.choices

    def draw(self, surf, dy=0):
        r = self.rect.move(0, dy)
        pygame.draw.rect(surf, tuple(c + 14 for c in PANEL2) if hover(r) else PANEL2, r, border_radius=6)
        text(surf, self.label, (r.x + 8, r.centery), DIM, 13, "ml")
        text(surf, fmt(self.get()), (r.right - 8, r.centery), TEXT, 13, "mr", r.w - 90)
        if hover(r):
            TIP[0] = self.tip

    def handle(self, e, dy=0):
        if e.type == pygame.MOUSEBUTTONDOWN and self.rect.move(0, dy).collidepoint(e.pos) and e.button in (1, 3):
            ch = self._choices()
            if ch:
                try:
                    i = ch.index(self.get())
                except ValueError:
                    i = -1
                self.set(ch[(i + (1 if e.button == 1 else -1)) % len(ch)])
            return True
        return False


class TextInput:
    def __init__(self, rect, label, value="", max_len=40):
        self.rect = pygame.Rect(rect)
        self.label, self.value, self.max_len, self.active = label, value, max_len, False

    def draw(self, surf, dy=0):
        r = self.rect.move(0, dy)
        pygame.draw.rect(surf, PANEL2, r, border_radius=6)
        pygame.draw.rect(surf, ACCENT if self.active else LINE, r, 1, border_radius=6)
        text(surf, self.label, (r.x + 8, r.centery), DIM, 13, "ml")
        cursor = "|" if self.active and (pygame.time.get_ticks() // 450) % 2 == 0 else ""
        text(surf, self.value + cursor, (r.right - 8, r.centery), TEXT, 14, "mr", r.w - 100)

    def handle(self, e, dy=0):
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            self.active = self.rect.move(0, dy).collidepoint(e.pos)
            return self.active
        if self.active and e.type == pygame.KEYDOWN:
            if e.key == pygame.K_BACKSPACE:
                self.value = self.value[:-1]
            elif e.key in (pygame.K_RETURN, pygame.K_ESCAPE):
                self.active = False
            elif e.unicode and e.unicode.isprintable() and len(self.value) < self.max_len:
                self.value += e.unicode
            return True
        return False


class ListView:
    """Scrollable single-select list. rows() -> [(title, subtitle, color)]"""
    ROW = 36

    def __init__(self, rect, rows, on_select, empty="nothing here"):
        self.rect = pygame.Rect(rect)
        self.rows, self.on_select, self.empty = rows, on_select, empty
        self.selected, self.scroll = -1, 0

    def draw(self, surf, dy=0):
        pygame.draw.rect(surf, PANEL, self.rect, border_radius=8)
        rows = self.rows()
        old = surf.get_clip()
        surf.set_clip(self.rect.inflate(-2, -2))
        if not rows:
            text(surf, self.empty, self.rect.center, DIM, 14, "mc")
        for i, (title, sub, color) in enumerate(rows):
            y = self.rect.y + 4 + i * self.ROW - self.scroll
            if y + self.ROW < self.rect.y or y > self.rect.bottom:
                continue
            r = pygame.Rect(self.rect.x + 4, y, self.rect.w - 8, self.ROW - 2)
            if i == self.selected:
                pygame.draw.rect(surf, (70, 52, 84), r, border_radius=5)
            elif hover(r) and self.rect.collidepoint(pygame.mouse.get_pos()):
                pygame.draw.rect(surf, PANEL2, r, border_radius=5)
            text(surf, title, (r.x + 8, r.y + 2), color or TEXT, 13, width=r.w - 16)
            text(surf, sub, (r.x + 8, r.y + 18), DIM, 11, width=r.w - 16)
        surf.set_clip(old)

    def handle(self, e, dy=0):
        if e.type == pygame.MOUSEWHEEL and self.rect.collidepoint(pygame.mouse.get_pos()):
            limit = max(len(self.rows()) * self.ROW - self.rect.h + 8, 0)
            self.scroll = min(max(self.scroll - e.y * 30, 0), limit)
            return True
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and self.rect.collidepoint(e.pos):
            i = (e.pos[1] - self.rect.y - 4 + self.scroll) // self.ROW
            if 0 <= i < len(self.rows()):
                self.selected = i
                self.on_select(i)
            return True
        return False


def draw_chart(surf, rect, title, series, markers=(), ymin=None, ymax=None, unit=""):
    """series: [(name, color, [(x, y), ...])]   markers: [(x, color)]"""
    rect = pygame.Rect(rect)
    pygame.draw.rect(surf, PANEL, rect, border_radius=8)
    text(surf, title, (rect.x + 10, rect.y + 6), TEXT, 13)
    plot = pygame.Rect(rect.x + 44, rect.y + 28, rect.w - 56, rect.h - 44)
    pts = [p for _, _, s in series for p in s]
    if len(pts) < 2:
        text(surf, "waiting for data…", plot.center, DIM, 13, "mc")
        return
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    x0, x1 = min(xs), max(xs)
    lo = min(ys) if ymin is None else ymin
    hi = max(ys) if ymax is None else ymax
    if hi - lo < 1e-9:
        hi = lo + 1
    pad = (hi - lo) * 0.06
    lo, hi = (lo if ymin is not None else lo - pad), (hi if ymax is not None else hi + pad)
    X = lambda x: plot.x + (x - x0) / max(x1 - x0, 1) * plot.w
    Y = lambda y: plot.bottom - (y - lo) / (hi - lo) * plot.h
    for k in range(4):
        gy = plot.y + plot.h * k / 3
        pygame.draw.line(surf, (46, 50, 63), (plot.x, gy), (plot.right, gy))
        text(surf, fmt(round(hi - (hi - lo) * k / 3, 1)), (plot.x - 4, gy), DIM, 10, "mr")
    for mx, color in markers:
        if x0 <= mx <= x1:
            pygame.draw.line(surf, color, (X(mx), plot.y), (X(mx), plot.bottom), 2)
    lx = rect.right - 8
    for name, color, s in series:
        if len(s) > 1:
            pygame.draw.lines(surf, color, False, [(X(x), Y(y)) for x, y in s], 2)
        label = f"{name} {fmt(round(s[-1][1], 2))}{unit}" if s else name
        w = font(11).size(label)[0]
        lx -= w + 14
        pygame.draw.circle(surf, color, (lx, rect.y + 14), 4)
        text(surf, label, (lx + 8, rect.y + 7), DIM, 11)
    text(surf, f"{int(x1):,}".replace(",", " "), (plot.right, plot.bottom + 3), DIM, 10, "tr")
    text(surf, f"{int(x0):,}".replace(",", " "), (plot.x, plot.bottom + 3), DIM, 10, "tl")
