"""
aiosu studio: train, watch and manage osu! agents.   python run_studio.py

TRAIN      start / pause / stop a trainer process, live charts, live-editable
           parameters, optional live viewport, manual snapshots
PLAY       any model or snapshot on a picked map, an autoplay-style session or
           a playlist; full AI / relax / autopilot; tick rate, speed, mods, audio
SNAPSHOTS  browse, label, play, fork, delete
"""
import json
import random
import sys
import time
from pathlib import Path

import pygame

AI_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AI_DIR))

from environment.factory import ROOT_DIR
from environment.map_pool import DIFFICULTY_MODS, MapPool, make_spec, scan_map_files
from studio import store
from studio.player import SIZE, Preview
from studio.schema import BY_KEY, GROUPS, LIVE, PARAMS, Param, read_values
from studio.widgets import (
    ACCENT, BAD, BG, BLUE, DIM, LINE, OK, PALETTE, PANEL, PANEL2, TEXT, TIP, WARN,
    Button, Choice, ListView, Slider, TextInput, Toggle, draw_chart, fmt, hover, text,
)

W, H = 1280, 780
MODE_LABEL = {"full": "Full AI", "relax": "Relax (AI aims)", "autopilot": "Autopilot (AI clicks)"}
MODES_FOR = {"relax": ["relax"], "standard": ["full", "autopilot"], "autopilot": ["autopilot"]}


def mtime(path):
    try:
        return Path(path).stat().st_mtime
    except OSError:
        return 0.0


def gather_models():
    """Every playable model: snapshots first, then each run's live/best/final."""
    out = []
    for snap in store.list_snapshots():
        label = snap.get("label") or snap["id"]
        acc = (snap.get("eval") or {}).get("accuracy")
        out.append({
            "title": f"{label}", "run_dir": snap["run_dir"], "path": snap["path"],
            "sub": f"snapshot · {snap['run']} · {snap['timesteps']:,} steps"
                   + (f" · {acc:.1f}%" if acc else ""), "kind": "snapshot", "meta": snap,
        })
    for run in sorted(store.list_runs(), key=lambda r: mtime(r["dir"]), reverse=True):
        for name in ("live_policy", "best_model", "final_model"):
            path = run["dir"] / f"{name}.zip"
            if path.is_file():
                out.append({"title": f"{run['name']} · {name}", "run_dir": str(run["dir"]),
                            "path": str(path), "sub": f"{run['state']} · {run['steps']:,} steps",
                            "kind": name})
    return out


class Modal:
    def __init__(self, title, widgets, buttons, size=(520, 360)):
        self.title, self.widgets, self.buttons = title, widgets, buttons
        self.rect = pygame.Rect(0, 0, *size)
        self.rect.center = (W // 2, H // 2)

    def draw(self, surf):
        shade = pygame.Surface((W, H), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 150))
        surf.blit(shade, (0, 0))
        pygame.draw.rect(surf, PANEL, self.rect, border_radius=12)
        pygame.draw.rect(surf, LINE, self.rect, 1, border_radius=12)
        text(surf, self.title, (self.rect.x + 18, self.rect.y + 14), TEXT, 20)
        for w in self.widgets + self.buttons:
            w.draw(surf)

    def handle(self, e):
        for w in self.widgets + self.buttons:
            if w.handle(e):
                return True
        return e.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP)


class App:
    def __init__(self, headless=False):
        pygame.init()
        self.screen = pygame.display.set_mode((W, H))
        pygame.display.set_caption("aiosu studio")
        self.clock = pygame.time.Clock()
        self.tab = "train"
        self.modal = None
        self.toast_msg, self.toast_t = "", 0.0
        self.running = True
        self.tabs = [("train", "TRAIN"), ("play", "PLAY"), ("snapshots", "SNAPSHOTS")]
        self.screens = {"train": TrainScreen(self), "play": PlayScreen(self), "snapshots": SnapshotScreen(self)}

    # ---------------------------------------------------------------- helpers
    def toast(self, msg):
        self.toast_msg, self.toast_t = msg, time.time()

    def goto(self, tab):
        self.tab = tab
        self.screens[tab].on_enter()

    def open_new_run(self, start_from=None, preset=None):
        self.modal = NewRunModal(self, start_from, preset)

    def ask_text(self, title, initial, on_ok):
        box = TextInput((W // 2 - 220, H // 2 - 20, 440, 34), "", initial, 60)
        box.active = True

        def ok():
            self.modal = None
            on_ok(box.value)
        self.modal = Modal(title, [box], [
            Button((W // 2 - 220, H // 2 + 40, 210, 34), "OK", ok, "accent"),
            Button((W // 2 + 10, H // 2 + 40, 210, 34), "Cancel", lambda: setattr(self, "modal", None)),
        ], size=(480, 190))

    # ---------------------------------------------------------------- loop
    def handle(self, e):
        if e.type == pygame.QUIT:
            self.running = False
        elif e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE and self.modal:
            self.modal = None
        elif self.modal:
            self.modal.handle(e)
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and e.pos[1] < 40:
            for i, (key, _) in enumerate(self.tabs):
                if pygame.Rect(16 + i * 130, 4, 124, 32).collidepoint(e.pos):
                    self.goto(key)
        elif e.type == pygame.KEYDOWN and e.key in (pygame.K_F1, pygame.K_F2, pygame.K_F3):
            self.goto(self.tabs[e.key - pygame.K_F1][0])
        else:
            self.screens[self.tab].handle(e)

    def draw(self):
        s = self.screen
        s.fill(BG)
        TIP[0] = ""
        pygame.draw.rect(s, PANEL, (0, 0, W, 40))
        for i, (key, label) in enumerate(self.tabs):
            r = pygame.Rect(16 + i * 130, 4, 124, 32)
            pygame.draw.rect(s, ACCENT if key == self.tab else PANEL2, r, border_radius=6)
            text(s, label, r.center, TEXT, 14, "mc")
        text(s, "aiosu studio", (W - 16, 20), DIM, 14, "mr")
        self.screens[self.tab].draw(s)
        pygame.draw.rect(s, PANEL, (0, H - 26, W, 26))
        if time.time() - self.toast_t < 4:
            text(s, self.toast_msg, (14, H - 13), WARN, 13, "ml")
        else:
            text(s, TIP[0], (14, H - 13), DIM, 13, "ml")
        if self.modal:
            self.modal.draw(s)
        pygame.display.flip()

    def run(self):
        self.goto("train")
        while self.running:
            dt = self.clock.tick(60)
            for e in pygame.event.get():
                self.handle(e)
            self.screens[self.tab].update(dt)
            self.draw()
        pygame.quit()


# ====================================================================== TRAIN
class TrainScreen:
    def __init__(self, app):
        self.app = app
        self.run_dir = None
        self.status = None
        self.metrics, self.m_off = [], 0
        self.events, self.e_off = [], 0
        self.queued = {}          # key -> (value, wall): edits not yet confirmed by the trainer
        self.c_off = 0
        self.collapsed = {"Housekeeping", "Curriculum", "Maps"}
        self.scroll = 0
        self.viewport_on = True
        self.preview = Preview()
        self.preview_cfg_dir = None
        self.last_poll = 0.0
        self.runs = []
        self.panel_widgets = []
        self.panel_h = 0
        self.eval_cycle = 0
        self.last_reload = 0.0
        a, b = 12, 48
        self.buttons = [
            Button((a, b, 36, 30), "◀", lambda: self.cycle(-1)),
            Button((a + 320, b, 36, 30), "▶", lambda: self.cycle(1)),
            Button((a + 366, b, 94, 30), "New run", app.open_new_run, "accent"),
            Button((a, b + 38, 76, 30), "Start", self.start, "accent", enabled=lambda: self.run_dir is not None and not self.alive()),
            Button((a + 82, b + 38, 86, 30), lambda: "Resume" if self.state() == "paused" else "Pause", self.pause, enabled=lambda: self.alive()),
            Button((a + 174, b + 38, 70, 30), "Stop", self.stop, "danger", enabled=lambda: self.alive()),
            Button((a + 250, b + 38, 100, 30), "Snapshot", self.snapshot, enabled=lambda: self.run_dir is not None),
            Button((a + 356, b + 38, 104, 30), lambda: "Viewport: on" if self.viewport_on else "Viewport: off",
                   self.toggle_viewport, tip="Off = no preview, no live_policy saves needed (slightly faster)"),
        ]

    # ------------------------------------------------------------ state
    def alive(self):
        return bool(self.status and self.status.get("alive"))

    def state(self):
        return (self.status or {}).get("state", "new")

    def on_enter(self):
        self.runs = sorted(store.list_runs(), key=lambda r: mtime(r["dir"]), reverse=True)
        if self.run_dir is None and self.runs:
            self.select(self.runs[0]["dir"])

    def cycle(self, d):
        self.runs = sorted(store.list_runs(), key=lambda r: mtime(r["dir"]), reverse=True)
        if not self.runs:
            return
        dirs = [r["dir"] for r in self.runs]
        i = dirs.index(self.run_dir) if self.run_dir in dirs else 0
        self.select(dirs[(i + d) % len(dirs)])

    def select(self, run_dir):
        self.run_dir = Path(run_dir)
        self.metrics, self.m_off, self.events, self.e_off = [], 0, [], 0
        self.queued.clear()
        self.c_off = 0
        self.preview.done, self.preview.env = True, None
        self.status = store.read_status(self.run_dir)
        self.build_panel()

    # ------------------------------------------------------------ commands
    def start(self):
        store.launch_trainer(self.run_dir)
        self.app.toast("Trainer started. It keeps running if you close this window.")

    def pause(self):
        store.command(self.run_dir, "resume" if self.state() == "paused" else "pause")

    def stop(self):
        store.command(self.run_dir, "stop")
        self.app.toast("Stopping after the current rollout…")

    def snapshot(self):
        def go(label):
            if self.alive():
                store.command(self.run_dir, "snapshot", label=label)
                self.app.toast(f"Snapshot '{label}' requested")
            else:
                self.app.toast("Trainer not running: snapshots are taken by the trainer")
        self.app.ask_text("Snapshot label", f"step {int((self.status or {}).get('timesteps', 0)):,}", go)

    def toggle_viewport(self):
        self.viewport_on = not self.viewport_on
        if self.run_dir and self.alive():
            store.set_param(self.run_dir, "viewport.publish_every", 2 if self.viewport_on else 0)
        self.preview.done = True

    def send(self, key, value):
        rec = store.set_param(self.run_dir, key, value)
        self.queued[key] = (value, rec["wall"])

    def commit(self, key, value):
        if self.run_dir is None:
            return
        # Keep min <= max so the map sampler can never end up with nothing to play.
        link = {"maps.autoplay.min_difficulty": ("maps.autoplay.max_difficulty", +1, 0.5, 0.5, 10),
                "maps.autoplay.max_difficulty": ("maps.autoplay.min_difficulty", -1, 0.5, 0.0, 10),
                "maps.autoplay.min_speed": ("maps.autoplay.max_speed", +1, 0.1, 0.5, 2.0),
                "maps.autoplay.max_speed": ("maps.autoplay.min_speed", -1, 0.1, 0.5, 2.0)}.get(key)
        if link:
            other, direction, gap, lo, hi = link
            current = self.value(other)
            if direction > 0 and value > current:
                self.send(other, round(min(value + gap, hi), 2))
                self.app.toast("Max was raised together with min so the range stays valid")
            elif direction < 0 and value < current:
                self.send(other, round(max(value - gap, lo), 2))
                self.app.toast("Min was lowered together with max so the range stays valid")
        self.send(key, value)

    def applied_wall(self):
        return (self.status or {}).get("applied_wall", 0.0)

    def is_pending(self, key):
        q = self.queued.get(key)
        return bool(q and q[1] > self.applied_wall())

    def value(self, key):
        q = self.queued.get(key)
        if q and q[1] > self.applied_wall():      # waiting for the trainer: show what you asked for
            return q[0]
        if self.status and key in (self.status.get("values") or {}):
            return self.status["values"][key]
        return self.cfg_values.get(key, BY_KEY[key].default)

    # ------------------------------------------------------------ panel
    def build_panel(self):
        self.cfg_values = {}
        if self.run_dir and (self.run_dir / "configs" / "resolved.json").is_file():
            cfg = store.run_cfg(self.run_dir)
            self.cfg_values = read_values(cfg, store.read_json(self.run_dir / "configs" / "reward.json", {}),
                                          store.read_json(self.run_dir / "configs" / "agent.json", {}))
        self.panel_widgets = []
        x, w, y = 922, 332, 0
        self.headers = []
        for group in GROUPS:
            params = [p for p in LIVE if p.group == group]
            if not params:
                continue
            self.headers.append((group, y))
            y += 28
            if group in self.collapsed:
                continue
            for p in params:
                get = (lambda k=p.key: self.value(k))
                if p.kind == "bool":
                    wd = Toggle(x, y, w, p, get, self.commit)
                else:
                    wd = Slider(x, y, w, p, get, self.commit)
                wd.pending = (lambda k=p.key: self.is_pending(k))
                self.panel_widgets.append(wd)
                y += wd.rect.h + 4
            y += 6
        self.panel_h = y

    @property
    def panel_rect(self):
        return pygame.Rect(912, 48, 356, H - 48 - 54)

    # ------------------------------------------------------------ events
    def handle(self, e):
        for b in self.buttons:
            if b.handle(e):
                return
        pr = self.panel_rect
        if e.type == pygame.MOUSEWHEEL and pr.collidepoint(pygame.mouse.get_pos()):
            self.scroll = min(max(self.scroll - e.y * 40, 0), max(self.panel_h - pr.h + 20, 0))
            return
        in_panel = e.type not in (pygame.MOUSEBUTTONDOWN,) or pr.collidepoint(e.pos)
        dy = pr.y + 6 - self.scroll
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and pr.collidepoint(e.pos):
            for group, gy in self.headers:
                hr = pygame.Rect(922, gy + dy, 332, 24)
                if hr.collidepoint(e.pos):
                    self.collapsed ^= {group}
                    self.build_panel()
                    return
        if in_panel:
            for wd in self.panel_widgets:
                if wd.handle(e, dy):
                    return

    # ------------------------------------------------------------ update
    def update(self, dt):
        now = time.time()
        if self.run_dir and now - self.last_poll > 0.5:
            self.last_poll = now
            self.status = store.read_status(self.run_dir)
            new, self.m_off = store.read_lines(self.run_dir / "metrics.jsonl", self.m_off)
            self.metrics += new
            new, self.e_off = store.read_lines(self.run_dir / "events.jsonl", self.e_off)
            self.events += new
            for e in new:
                if e["kind"] in ("error", "warning", "curriculum"):
                    self.app.toast(e["message"])
            ctl, self.c_off = store.read_lines(self.run_dir / "control.jsonl", self.c_off)
            for rec in ctl:
                if rec["type"] == "set":
                    self.queued[rec["key"]] = (rec["value"], rec["wall"])
        self.update_viewport(dt)

    def update_viewport(self, dt):
        p = self.preview
        live = self.run_dir / "live_policy.zip" if self.run_dir else None
        if not (self.viewport_on and self.alive() and live and live.is_file()):
            return
        if now_gt(self, "last_reload", 3.0):
            p.refresh_model(live)
        if p.done:
            if p.stats.get("ended") and time.time() - getattr(p, "ended_at", 0) < 1.5:
                return
            cfg = store.run_cfg(self.run_dir)
            pool = p.pool_for(cfg, str(self.run_dir))
            specs = pool.eval_specs()
            spec = specs[self.eval_cycle % len(specs)]
            self.eval_cycle += 1
            mode = cfg["env"]["training_mode"]
            p.start(self.run_dir, live, spec, assist={"relax": "relax", "autopilot": "autopilot"}.get(mode, "full"),
                    tick=cfg["simulation_rate"])
            p.ended_at = time.time()
        else:
            p.update(dt)
            if p.done:
                p.ended_at = time.time()

    # ------------------------------------------------------------ draw
    def draw(self, s):
        name = self.run_dir.name if self.run_dir else "no run: click New run"
        pygame.draw.rect(s, PANEL2, (56, 48, 262, 30), border_radius=6)
        text(s, name, (66, 63), TEXT, 13, "ml", 244)
        state = self.state()
        color = {"running": OK, "paused": WARN, "finished": BLUE, "stopped": DIM, "crashed": BAD}.get(state, DIM)
        for b in self.buttons:
            b.draw(s)

        # ---- viewport ----
        vp = pygame.Rect(12, 126, 460, 345)
        pygame.draw.rect(s, PANEL, vp, border_radius=8)
        if self.viewport_on and self.alive() and not self.preview.done or (self.preview.env is not None and self.viewport_on and self.alive()):
            s.blit(pygame.transform.smoothscale(self.preview.surface, vp.size), vp)
            text(s, "held-out map, live policy", (vp.x + 8, vp.bottom - 18), DIM, 11)
        else:
            msg = "Viewport off: training runs at full speed" if not self.viewport_on else (
                "Start a run to see its live policy" if not self.alive() else "Waiting for the first live policy…")
            text(s, msg, vp.center, DIM, 14, "mc")
        if self.preview.error:
            text(s, self.preview.error, (vp.x + 8, vp.y + 8), BAD, 12, width=vp.w - 16)

        # ---- stats ----
        st = self.status or {}
        steps, target = int(st.get("timesteps", 0)), int(st.get("target", 0) or 0)
        lt, le = st.get("last_train") or {}, st.get("last_eval") or {}
        y = 482
        text(s, f"{state.upper()}", (14, y), color, 16)
        text(s, f"{steps:,} / {target:,} steps".replace(",", " ") if target else f"{steps:,} steps".replace(",", " "), (110, y), TEXT, 15)
        if target:
            pygame.draw.rect(s, PANEL2, (14, y + 26, 456, 8), border_radius=4)
            pygame.draw.rect(s, ACCENT, (14, y + 26, int(456 * min(steps / max(target, 1), 1)), 8), border_radius=4)
        rows = [
            ("speed", f"{lt.get('fps', 0):,.0f} steps/s"),
            ("train accuracy", f"{lt.get('accuracy', 0):.1f}%   misses {lt.get('misses', 0):.1f}   ghost/obj {lt.get('ghost', 0):.2f}"),
            ("held-out", f"{le.get('accuracy', 0):.1f}%   misses {le.get('misses', 0):.1f}   ghost/obj {le.get('ghost', 0):.2f}   score {le.get('score', 0):.1f}" if le else "no eval yet"),
            ("star cap", f"{self.value('maps.autoplay.max_difficulty')}   curriculum {'on' if self.value('curriculum.enabled') else 'off'}"),
            ("snapshots", f"{st.get('snapshots', 0)}"),
        ]
        for i, (k, v) in enumerate(rows):
            text(s, k, (14, y + 46 + i * 22), DIM, 13)
            text(s, v, (130, y + 46 + i * 22), TEXT, 13, width=340)

        # ---- charts ----
        tr = [m for m in self.metrics if m["kind"] == "train"]
        ev = [m for m in self.metrics if m["kind"] == "eval"]
        markers = []
        for e in self.events:
            if e["kind"] == "param":
                markers.append((e["t"], WARN))
            elif e["kind"] in ("snapshot", "curriculum"):
                markers.append((e["t"], OK if e["kind"] == "snapshot" else ACCENT))

        def ema(key, a=0.25):
            out, v = [], None
            for m in tr:
                v = m[key] if v is None else v + a * (m[key] - v)
                out.append((m["t"], v))
            return out

        cx, cw = 484, 416
        draw_chart(s, (cx, 48, cw, 196), "Accuracy %",
                   [("train", BLUE, ema("accuracy")), ("held-out", ACCENT, [(m["t"], m["accuracy"]) for m in ev])],
                   markers, ymin=0, ymax=100)
        draw_chart(s, (cx, 252, cw, 196), "Ghost clicks per object",
                   [("train", BLUE, ema("ghost")), ("held-out", ACCENT, [(m["t"], m["ghost"]) for m in ev])], markers, ymin=0)
        series = []
        if tr:
            names = sorted({n for m in tr for n in m["breakdown"]})
            for n in names:
                data = []
                v = None
                for m in tr:
                    x = m["breakdown"].get(n, 0.0)
                    v = x if v is None else v + 0.25 * (x - v)
                    data.append((m["t"], v))
                if max(abs(p[1]) for p in data) > 0.05:
                    series.append((n.replace("_", " "), PALETTE[len(series) % len(PALETTE)], data))
        draw_chart(s, (cx, 456, cw, 276), "Reward by objective", series[:7], markers)
        text(s, "chart markers: yellow = parameter edit, green = snapshot, pink = curriculum", (cx + 4, 736), DIM, 11)

        # ---- parameter panel ----
        pr = self.panel_rect
        pygame.draw.rect(s, PANEL, pr, border_radius=8)
        old = s.get_clip()
        s.set_clip(pr)
        dy = pr.y + 6 - self.scroll
        for group, gy in self.headers:
            r = pygame.Rect(922, gy + dy, 332, 24)
            pygame.draw.rect(s, PANEL2, r, border_radius=5)
            text(s, ("▸ " if group in self.collapsed else "▾ ") + group, (r.x + 8, r.centery), ACCENT, 13, "ml")
        for wd in self.panel_widgets:
            wd.draw(s, dy)
        s.set_clip(old)
        if not self.alive():
            text(s, "edits are queued and apply when the trainer runs", (pr.centerx, pr.bottom + 12), DIM, 11, "mc")


def now_gt(obj, attr, interval):
    t = time.time()
    if t - getattr(obj, attr, 0) > interval:
        setattr(obj, attr, t)
        return True
    return False


# ====================================================================== NEW RUN
class NewRunModal(Modal):
    def __init__(self, app, start_from=None, preset=None):
        self.app = app
        presets = sorted((AI_DIR / "training").glob("*.json"))
        self.preset_of = {}
        for pth in presets:
            mode = store.read_json(pth, {}).get("env", {}).get("training_mode", "relax")
            note = {"relax": "AI aims, clicks are automatic", "standard": "AI aims AND clicks",
                    "autopilot": "AI clicks, aim is automatic"}.get(mode, mode)
            self.preset_of[f"{pth.stem}: {note}"] = pth.stem
        self.preset_names = list(self.preset_of)
        self.models = [{"title": "fresh start", "path": None}] + gather_models()
        self.model_titles = [m["title"] + (f"  [{m['sub'].split(' · ')[1]}]" if m.get("sub") else "") for m in self.models]
        self.f = {
            "preset": next((n for n in self.preset_names if n.startswith((preset or "default") + ":")), self.preset_names[0]),
            "tick": 60, "envs": 4, "steps": 3000000,
            "start": self.model_titles[0],
        }
        if start_from:
            for m, t in zip(self.models, self.model_titles):
                if m["path"] == start_from:
                    self.f["start"] = t
        x, w = W // 2 - 240, 480
        self.name = TextInput((x, 250, w, 32), "Name", self.preset_of[self.f["preset"]] + "_run")
        c = lambda y, label, key, choices, tip="": Choice(
            (x, y, w, 30), label, choices, lambda k=key: self.f[k], lambda v, k=key: self.set(k, v), tip)
        widgets = [
            self.name,
            c(290, "Preset", "preset", self.preset_names, "training/*.json: relax = aim only, standard = aim + clicks"),
            c(324, "Tick rate (tps)", "tick", [30, 60, 90, 120, 144], "Policies only play well at the tick rate they trained at"),
            c(358, "Parallel envs", "envs", [1, 2, 3, 4, 6, 8], "Roughly one per physical core"),
            c(392, "Session steps", "steps", [250000, 500000, 1000000, 2000000, 3000000, 5000000, 10000000], "How long this session trains. Editable later while it runs (Learning > Session length)"),
            c(426, "Start from", "start", self.model_titles, "Same shapes: resumes. Different shapes: warm start"),
        ]
        buttons = [Button((x, 474, 230, 34), "Create and start", self.create, "accent"),
                   Button((x + 250, 474, 230, 34), "Cancel", lambda: setattr(app, "modal", None))]
        super().__init__("New run / fork", widgets, buttons, size=(540, 300))
        self.rect = pygame.Rect(W // 2 - 270, 226, 540, 300)

    def set(self, k, v):
        self.f[k] = v

    def create(self):
        model = self.models[self.model_titles.index(self.f["start"])]
        run = store.create_run(
            self.name.value or "run", AI_DIR / "training" / f"{self.preset_of[self.f['preset']]}.json",
            overrides={"simulation_rate": self.f["tick"], "n_envs": self.f["envs"],
                       "total_timesteps": self.f["steps"], "horizon_seconds": 1.67},
            start_from=model["path"],
        )
        self.app.modal = None
        ts = self.app.screens["train"]
        ts.runs = sorted(store.list_runs(), key=lambda r: mtime(r["dir"]), reverse=True)
        ts.select(run)
        self.app.goto("train")
        ts.start()


# ====================================================================== PLAY
class PlayScreen:
    def __init__(self, app):
        self.app = app
        self.preview = Preview()
        self.models = []
        self.model_i = -1
        self.assist = "full"
        self.source = "map"
        self.tick = 60
        self.playback = "realtime"
        self.audio = False
        self.key_gate = False
        self.pick_speed, self.pick_mod, self.pick_hd = 1.0, "nm", False
        self.curve = 0.0
        self.ap = {"min_difficulty": 0.0, "max_difficulty": 4.0, "min_speed": 1.0, "max_speed": 1.0,
                   "allow_ez": True, "allow_nm": True, "allow_hr": True, "allow_hd": True,
                   "min_length": 1, "max_length": 999999, "min_od": 0, "max_od": 999}
        self.files = scan_map_files(ROOT_DIR / "osupy" / "beatmaps")
        self.stars = {}
        self.pool = None
        self.playlists = sorted(p.stem for p in (ROOT_DIR / "osupy" / "config" / "playlists").glob("*.json"))
        self.playlist_i = -1
        self.pick_file = None
        self.results = []
        self.session_next_at = None
        self.rng = random.Random()
        self.last_models = 0.0
        self.search = TextInput((372, 48, 330, 30), "Search", "", 30)
        self.build_widgets()

    # ------------------------------------------------------------ model
    def on_enter(self):
        self.refresh_models()

    def refresh_models(self):
        current = self.models[self.model_i]["path"] if 0 <= self.model_i < len(self.models) else None
        self.models = gather_models()
        self.model_i = next((i for i, m in enumerate(self.models) if m["path"] == current), -1)

    def select_model_path(self, path):
        self.refresh_models()
        for i, m in enumerate(self.models):
            if m["path"] == path:
                self.on_model(i)
                self.model_list.selected = i

    def on_model(self, i):
        self.model_i = i
        cfg = store.run_cfg(self.models[i]["run_dir"])
        self.mode_choices = MODES_FOR[cfg["env"]["training_mode"]]
        self.assist = self.mode_choices[0]
        self.tick = cfg["simulation_rate"]
        self.trained_tick = cfg["simulation_rate"]

    # ------------------------------------------------------------ widgets
    def fake(self, key, label, lo, hi, step, kind="float", tip=""):
        return Param(key, label, "play", kind, lo, hi, step, tip=tip)

    def build_widgets(self):
        self.mode_choices, self.trained_tick = [], 60
        x, w = 12, 346
        self.model_list = ListView((x, 48, w, 190), lambda: [(m["title"], m["sub"], None) for m in self.models],
                                   self.on_model, "no models yet: train one first")
        self.mode_btns = [Button((x + i * 116, 246, 112, 30), (lambda a=a: MODE_LABEL[a].split(" (")[0]),
                                 (lambda a=a: setattr(self, "assist", a)),
                                 enabled=(lambda a=a: a in self.mode_choices),
                                 toggled=(lambda a=a: self.assist == a),
                                 tip={"full": "AI aims and clicks", "relax": "keys are automatic, AI aims",
                                      "autopilot": "cursor is automatic, AI clicks"}[a]) for i, a in enumerate(["full", "relax", "autopilot"])]
        self.src_btns = [Button((x + i * 116, 284, 112, 28), label, (lambda s=src: self.set_source(s)),
                                toggled=(lambda s=src: self.source == s))
                         for i, (src, label) in enumerate([("map", "Pick map"), ("autoplay", "Autoplay"), ("playlist", "Playlist")])]
        self.opts = [
            Choice((x, 320, w, 30), "Tick rate", [30, 60, 90, 120, 144], lambda: self.tick, lambda v: setattr(self, "tick", v),
                   "Policies only play well at the tick rate they trained at"),
            Choice((x, 354, w, 30), "Playback", ["realtime", "fast"], lambda: self.playback, lambda v: setattr(self, "playback", v),
                   "fast = as many steps per frame as possible, no audio"),
        ]
        self.audio_btn = Button((x, 388, 168, 30), lambda: "Audio: on" if self.audio_ok() and self.audio else "Audio: off",
                                lambda: setattr(self, "audio", not self.audio), enabled=self.audio_ok,
                                tip="Only for realtime playback at 1.0x speed")
        self.gate_btn = Button((x + 178, 388, 168, 30), lambda: "Key gate: on" if self.key_gate else "Key gate: off",
                               lambda: setattr(self, "key_gate", not self.key_gate),
                               tip="Keys only act while a note is due (hides ghost clicks, can cost accuracy)")
        sp = self.fake("pick.speed", "Speed", 0.5, 2.0, 0.05)
        self.pick_widgets = [
            Slider(x, 428, w, sp, lambda: self.pick_speed, lambda k, v: self.set_pick(speed=v)),
            Choice((x, 472, 170, 30), "Mod", ["ez", "nm", "hr"], lambda: self.pick_mod, lambda v: self.set_pick(mod=v)),
            Choice((x + 176, 472, 170, 30), "Hidden", [False, True], lambda: self.pick_hd, lambda v: self.set_pick(hd=v)),
        ]
        ap_fields = [("min_difficulty", "Min stars", 0, 10, 0.1), ("max_difficulty", "Max stars", 0.5, 10, 0.1),
                     ("min_speed", "Min speed", 0.5, 2, 0.05), ("max_speed", "Max speed", 0.5, 2, 0.05)]
        self.ap_widgets = [Slider(x, 428 + i * 42, w, self.fake(f"ap.{k}", lab, lo, hi, st), (lambda k=k: self.ap[k]),
                                  (lambda key, v, k=k: self.ap.__setitem__(k, v)))
                           for i, (k, lab, lo, hi, st) in enumerate(ap_fields)]
        self.ap_toggles = [Button((x + i * 87, 600, 83, 28), lab, (lambda k=k: self.ap.__setitem__(k, not self.ap[k])),
                                  toggled=(lambda k=k: self.ap[k]))
                           for i, (k, lab) in enumerate([("allow_ez", "EZ"), ("allow_nm", "NM"), ("allow_hr", "HR"), ("allow_hd", "HD")])]
        self.curve_slider = Slider(12, 640, 346, self.fake(
            "play.curve", "Autopilot curve (deg, + right / - left)", -90, 90, 5,
            tip="Scripted arc between notes when the gap is > 350 ms. Streams stay straight"),
            lambda: self.curve, lambda k, v: setattr(self, "curve", v))
        self.map_list = ListView((372, 86, 330, 640), self.map_rows, self.on_map, "no beatmaps found")
        self.playlist_list = ListView((372, 86, 330, 640), lambda: [(p, "playlist", None) for p in self.playlists],
                                      lambda i: setattr(self, "playlist_i", i), "no playlists")
        self.ctl = [
            Button((720, 696, 120, 34), "Play", self.play, "accent", enabled=lambda: self.model_i >= 0),
            Button((846, 696, 100, 34), lambda: "Resume" if self.preview.paused else "Pause", self.preview.toggle_pause,
                   enabled=lambda: self.preview.env is not None and not self.preview.done),
            Button((952, 696, 100, 34), "Next", self.next_map, enabled=lambda: self.source != "map" and self.model_i >= 0),
            Button((1058, 696, 100, 34), "Stop", self.stop, "danger"),
            Button((1164, 696, 100, 34), "Train clicks…", self.train_clicks, enabled=self.relax_only,
                   tip="This model only plays Relax. Make a run that also learns the clicks, starting from it"),
        ]

    def relax_only(self):
        return self.model_i >= 0 and self.mode_choices == ["relax"]

    def train_clicks(self):
        self.app.open_new_run(start_from=self.models[self.model_i]["path"], preset="standard")

    def audio_ok(self):
        speed = self.pick_speed if self.source == "map" else (self.ap["min_speed"] if self.ap["min_speed"] == self.ap["max_speed"] else 0)
        return self.playback == "realtime" and abs(speed - 1.0) < 1e-6

    def set_source(self, s):
        self.source = s

    def set_pick(self, speed=None, mod=None, hd=None):
        if speed is not None:
            self.pick_speed = round(speed, 2)
        if mod is not None:
            self.pick_mod = mod
        if hd is not None:
            self.pick_hd = hd

    # ------------------------------------------------------------ map list
    def filtered(self):
        q = self.search.value.lower()
        return [f for f in self.files if q in f.name.lower()]

    def star_key(self, f):
        return (str(f.path), round(self.pick_speed, 2), self.pick_mod, int(self.pick_hd))

    def map_rows(self):
        rows = []
        for f in self.filtered():
            st = self.stars.get(self.star_key(f))
            rows.append((f.name, f"{f.length} objects · OD {f.od} · " + (f"{st:.2f}*" if st is not None else "…"),
                         ACCENT if self.pick_file == f else None))
        return rows

    def on_map(self, i):
        self.pick_file = self.filtered()[i]

    def lazy_stars(self):
        files = self.filtered()
        first = max(self.map_list.scroll // self.map_list.ROW, 0)
        n = 0
        for f in files[first:first + 20]:
            k = self.star_key(f)
            if k not in self.stars:
                self.stars[k] = make_spec(f, self.pick_speed, self.pick_mod, int(self.pick_hd)).stars
                n += 1
                if n >= 3:
                    return

    # ------------------------------------------------------------ session
    def session_pool(self):
        cfg = {"dir": "osupy/beatmaps", "eval_songs": [], "check_eval": False, "autoplay": dict(self.ap)}
        if self.source == "playlist":
            if self.playlist_i < 0:
                return None
            cfg.update(source="playlist", playlist=self.playlists[self.playlist_i])
        if self.pool is None or self.source == "playlist":
            self.pool = MapPool.from_config(cfg, ROOT_DIR)
        self.pool.update_autoplay(self.ap)
        return self.pool

    def next_spec(self):
        if self.source == "map":
            if self.pick_file is None:
                self.app.toast("Pick a map from the list first")
                return None
            return make_spec(self.pick_file, self.pick_speed, self.pick_mod, int(self.pick_hd))
        try:
            pool = self.session_pool()
            if pool is None:
                self.app.toast("Pick a playlist first")
                return None
            if pool.playlist_specs is not None:
                self.playlist_pos = getattr(self, "playlist_pos", -1) + 1
                return pool.playlist_specs[self.playlist_pos % len(pool.playlist_specs)]
            return pool.sample_train(self.rng)
        except Exception as error:
            self.app.toast(f"{type(error).__name__}: {error}")
            return None

    def play(self):
        spec = self.next_spec()
        if spec is None or self.model_i < 0:
            return
        m = self.models[self.model_i]
        ok = self.preview.start(m["run_dir"], m["path"], spec, assist=self.assist, tick=self.tick,
                                audio=self.audio and self.audio_ok(), key_gate=self.key_gate,
                                fast=self.playback == "fast",
                                curve=self.curve if self.assist == "autopilot" else 0.0)
        self.session_next_at = None
        if not ok:
            self.app.toast(self.preview.error)

    def next_map(self):
        self.play()

    def stop(self):
        self.preview.done = True
        self.preview.stop_audio()
        self.session_next_at = None

    # ------------------------------------------------------------ events
    def active_widgets(self):
        w = [self.model_list, self.search] if False else [self.model_list]
        w += self.mode_btns + self.src_btns + self.opts + [self.audio_btn, self.gate_btn] + self.ctl
        if self.assist == "autopilot":
            w.append(self.curve_slider)
        if self.source == "map":
            w += [self.search, self.map_list] + self.pick_widgets
        elif self.source == "autoplay":
            w += self.ap_widgets + self.ap_toggles
        else:
            w += [self.playlist_list]
        return w

    def handle(self, e):
        if e.type == pygame.KEYDOWN and e.key == pygame.K_SPACE and not self.search.active:
            self.preview.toggle_pause()
            return
        for w in self.active_widgets():
            if w.handle(e):
                return

    def update(self, dt):
        if now_gt(self, "last_models", 5.0) and self.preview.done:
            self.refresh_models()
        if self.source == "map":
            self.lazy_stars()
        self.preview.update(dt)
        if self.preview.done and self.preview.stats.get("ended") and self.session_next_at is None:
            st = self.preview.stats
            self.results.insert(0, (self.preview.spec.label(), st["accuracy"], st["misses"]))
            self.results = self.results[:6]
            if self.source != "map":
                self.session_next_at = time.time() + 2.0
        if self.session_next_at and time.time() > self.session_next_at:
            self.session_next_at = None
            self.play()

    # ------------------------------------------------------------ draw
    def draw(self, s):
        for w in [self.model_list] + self.mode_btns + self.src_btns + self.opts + [self.audio_btn, self.gate_btn] + self.ctl:
            w.draw(s)
        if self.model_i >= 0 and self.tick != self.trained_tick:
            text(s, f"trained at {self.trained_tick} tps", (350, 336), WARN, 11, "tr")
        if self.source == "map":
            self.search.draw(s)
            self.map_list.draw(s)
            for w in self.pick_widgets:
                w.draw(s)
        if self.assist == "autopilot":
            self.curve_slider.draw(s)
        if self.source == "map":
            pass
        elif self.source == "autoplay":
            text(s, "Autoplay-style session: each map gets a random speed / mod within these limits",
                 (372, 48), DIM, 12, width=330)
            for w in self.ap_widgets:
                w.draw(s)
            for b in self.ap_toggles:
                b.draw(s)
        else:
            self.playlist_list.draw(s)

        vp = pygame.Rect(716, 48, 548, 411)
        pygame.draw.rect(s, PANEL, vp, border_radius=8)
        p = self.preview
        if p.env is not None:
            s.blit(pygame.transform.smoothscale(p.surface, vp.size), vp)
        else:
            if p.error:
                text(s, p.error, vp.center, BAD, 14, "mc", vp.w - 30)
            elif self.relax_only():
                text(s, "This model is relax-type: the keys are automatic.", (vp.centerx, vp.centery - 24), WARN, 15, "mc")
                text(s, "To play without relax, train it to click: press 'Train clicks…'", (vp.centerx, vp.centery + 2), DIM, 14, "mc")
                text(s, "(New run, preset 'standard', start from this model)", (vp.centerx, vp.centery + 24), DIM, 13, "mc")
            else:
                text(s, "Pick a model, a mode and a map, then press Play", vp.center, DIM, 14, "mc", vp.w - 30)
        y = 472
        if p.spec is not None:
            st = p.stats
            text(s, p.spec.label(), (722, y), TEXT, 15, width=540)
            text(s, f"{MODE_LABEL[st.get('mode', 'full')]}  ·  {st.get('tick', 0)} tps  ·  "
                    f"accuracy {st.get('accuracy', 100):.2f}%   combo {st.get('combo', 0)}   misses {st.get('misses', 0)}"
                    + ("   FINISHED" if st.get("ended") else "   PAUSED" if p.paused else ""),
                 (722, y + 24), ACCENT if st.get("ended") else DIM, 13, width=540)
            if st.get("ended") and "count_300" in st:
                text(s, f"300: {st['count_300']}   100: {st['count_100']}   50: {st['count_50']}   max combo {st['max_combo']}",
                     (722, y + 46), TEXT, 13)
        text(s, "Session results", (722, 540), DIM, 12)
        for i, (label, acc, miss) in enumerate(self.results):
            text(s, f"{acc:6.2f}%  {miss:3d} miss", (722, 560 + i * 22), OK if acc > 95 else WARN, 13)
            text(s, label, (850, 560 + i * 22), DIM, 12, width=410)
        text(s, "Space: pause", (1264, 744), DIM, 11, "tr")


# ====================================================================== SNAPSHOTS
class SnapshotScreen:
    def __init__(self, app):
        self.app = app
        self.snaps = []
        self.confirm = None
        self.list = ListView((12, 48, 700, 690), self.rows, self.select, "no snapshots yet: take one while training")
        self.sel = None
        self.buttons = [
            Button((730, 48, 120, 34), "Play it", self.play, "accent", enabled=lambda: self.sel is not None),
            Button((858, 48, 150, 34), "Fork new run…", self.fork, enabled=lambda: self.sel is not None),
            Button((1016, 48, 110, 34), "Rename", self.rename, enabled=lambda: self.sel is not None),
            Button((1134, 48, 120, 34), lambda: "Sure? click" if self.confirm == self.sel_id() else "Delete", self.delete,
                   "danger", enabled=lambda: self.sel is not None),
        ]

    def sel_id(self):
        return self.sel["path"] if self.sel else None

    def on_enter(self):
        self.snaps = store.list_snapshots()
        self.sel, self.confirm = None, None
        self.list.selected = -1

    def rows(self):
        out = []
        for m in self.snaps:
            acc = (m.get("eval") or {}).get("accuracy")
            out.append((f"{m.get('label') or m['id']}", f"{m['run']} · {m['timesteps']:,} steps · {m['reason']}"
                        + (f" · held-out {acc:.1f}%" if acc else "") + f" · {m['created'].replace('T', ' ')}",
                        OK if m["reason"] == "best" else None))
        return out

    def select(self, i):
        self.sel = self.snaps[i]
        self.confirm = None

    def play(self):
        play = self.app.screens["play"]
        play.select_model_path(self.sel["path"])
        self.app.goto("play")

    def fork(self):
        cfg = store.read_json(Path(self.sel["run_dir"]) / "configs" / "resolved.json", {})
        mode = cfg.get("env", {}).get("training_mode", "relax")
        self.app.open_new_run(start_from=self.sel["path"], preset="standard" if mode == "standard" else "default")

    def rename(self):
        snap = self.sel
        self.app.ask_text("Snapshot label", snap.get("label", ""), lambda v: (store.update_snapshot(snap, label=v), self.on_enter()))

    def delete(self):
        if self.confirm == self.sel_id():
            store.delete_snapshot(self.sel)
            self.on_enter()
        else:
            self.confirm = self.sel_id()

    def handle(self, e):
        for w in [self.list] + self.buttons:
            if w.handle(e):
                return

    def update(self, dt):
        pass

    def draw(self, s):
        self.list.draw(s)
        for b in self.buttons:
            b.draw(s)
        r = pygame.Rect(730, 96, 524, 640)
        pygame.draw.rect(s, PANEL, r, border_radius=8)
        if not self.sel:
            text(s, "select a snapshot", r.center, DIM, 14, "mc")
            return
        m = self.sel
        text(s, m.get("label") or m["id"], (r.x + 14, r.y + 12), TEXT, 20, width=r.w - 28)
        info = [("run", m["run"]), ("id", m["id"]), ("reason", m["reason"]), ("steps", f"{m['timesteps']:,}"),
                ("created", m["created"].replace("T", " ")), ("note", m.get("note") or "-")]
        for i, (k, v) in enumerate(info):
            text(s, k, (r.x + 14, r.y + 52 + i * 22), DIM, 13)
            text(s, v, (r.x + 100, r.y + 52 + i * 22), TEXT, 13, width=r.w - 120)
        y = r.y + 196
        for title, d in (("held-out eval", m.get("eval")), ("training (last rollout)", m.get("train"))):
            text(s, title, (r.x + 14, y), ACCENT, 13)
            y += 22
            if d:
                text(s, f"accuracy {d['accuracy']:.1f}%   misses {d['misses']:.1f}   ghost/obj {d['ghost']:.2f}", (r.x + 14, y), TEXT, 13)
            else:
                text(s, "-", (r.x + 14, y), DIM, 13)
            y += 30
        text(s, "settings at that moment (live parameters)", (r.x + 14, y), ACCENT, 13)
        vals = m.get("values") or {}
        for i, key in enumerate(sorted(vals)):
            col, row = divmod(i, 20)
            if col > 1 or y + 22 + row * 16 > r.bottom - 6:
                break
            label = BY_KEY[key].label if key in BY_KEY else key
            text(s, f"{label}: {fmt(vals[key])}", (r.x + 14 + col * 255, y + 22 + row * 16), DIM, 11, width=245)


def main():
    App().run()


if __name__ == "__main__":
    main()
