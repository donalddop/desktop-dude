"""The pyramid: the dude builds one out of your desktop icons, and Kees comes and kicks it over.

He pulls the icons to him one at a time (they fly into his hands), carries them over to a flat bit of floor
and stacks them 4-3-2-1 (3 or 5 rows, depending on how many icons you have), hopping up onto his own
pyramid to reach the higher rows. The last block goes on top, then a flag with the XXX, and he poses up there
like a pharaoh -- until Kees runs in and dropkicks the lot. The blocks tumble, the dude goes flying, every
block flies home, and the two of them settle it the usual way.

House rules, the same as icon football: your icons are never touched. What he builds with are copies. An icon
he can see on screen is covered with a patch of your own wallpaper while its copy is out, and the patch comes
off when the copy is home again. Icons he can't see (behind your windows) come from the shell's icon for the
files in your Desktop folder: nothing on screen to cover, nothing moved. You come first: pick him up mid-build
or swipe your cursor through the bottom row and it all comes down and flies home. If Kees can't come (rival
visits off, or he's busy), the dude topples it himself after a while.
"""

from __future__ import annotations

import contextlib
import dataclasses
import math
import random
from pathlib import Path

from PySide6.QtCore import QFileInfo, QPointF, QRectF, QStandardPaths, Qt
from PySide6.QtGui import QColor, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QFileIconProvider

from rival import pose_victory
from terror import LINES, grab
from vandal import Dust, Patch, cut_out
from warfare import FxWindow, _painter

G = 2200.0
B = 54  # block size on screen, px
STATE = "pyramid"
BUILDING = ("start", "call", "carry", "place", "climb", "flag", "top")
WALK, HEAVY_WALK = 170.0, 105.0
# Quiet things of his own (life.py) that a pyramid you ask for may cut short.
CALM = ("watch", "dance", "sleep", "coffee", "sit", "kickstart", "build")

_rng = random.Random()

LINES.update({
    "pyramid_start": ["Effe een wereldwonder neerzetten", "Gizeh? Nee, Gaasperdam", "Mokum heeft ook farao's",
                      "Ik bouw een piramide. Van jouw icoontjes. Graag gedaan"],
    "pyramid_heavy": ["Pff, die is zwaar", "Wat zit hier in, bakstenen?", "Tillen met je benen, mattie"],
    "pyramid_top": ["Farao van de desktop!", "Wereldwonder nummer acht", "Dit blijft vierduizend jaar staan",
                    "Koning van Mokum, wollah"],
    "pyramid_wreck": ["MIJN PIRAMIDE!", "KEES! Vierduizend jaar werk!", "Dat was cultureel erfgoed, sukkel!",
                      "Nee nee nee nee NEE"],
    "pyramid_oops": ["Oei. Bouwfout", "Dat hoort zo, het is kunst", "Afgekeurd door de gemeente"],
    "pyramid_none": ["Geen icoontjes, geen piramide", "Waar zijn je icoontjes, mattie?"],
    "pyramid_room": ["Geen plek hier voor een wereldwonder", "Te krap, mattie. Maak eens ruimte"],
})


def desktop_dirs() -> list[Path]:
    """Your Desktop folder, plus the shared one on Windows (where installers put their shortcuts)."""
    out = []
    loc = QStandardPaths.writableLocation(QStandardPaths.DesktopLocation)
    if loc:
        out.append(Path(loc))
    public = Path("C:/Users/Public/Desktop")
    if public.is_dir():
        out.append(public)
    return out


# --------------------------------------------------------------------------- the pieces


class Block(FxWindow):
    """A copy of one of your icons, on a sandstone block."""

    def __init__(self, pm: QPixmap | None):
        side = int(B * 1.5)
        super().__init__(side, side)
        self.pm, self.angle = pm, 0.0
        self.x = self.y = 0.0
        self.vx = self.vy = self.spin = 0.0
        self.show()

    def at(self, x, y):
        self.x, self.y = x, y
        self.place_at(x, y)
        self.update()

    def paintEvent(self, _):
        qp = _painter(self)
        qp.translate(self.w_ / 2, self.h_ / 2)
        qp.rotate(self.angle)
        r = QRectF(-B / 2, -B / 2, B, B)
        qp.setPen(QPen(QColor(112, 84, 46), 2))
        qp.setBrush(QColor(226, 194, 136, 240))
        qp.drawRoundedRect(r, 5, 5)
        qp.setPen(Qt.NoPen)
        qp.setBrush(QColor(186, 146, 90, 170))  # the shaded bottom course
        qp.drawRect(QRectF(-B / 2 + 2, B / 2 - 9, B - 4, 7))
        qp.setBrush(QColor(255, 236, 196, 120))  # sunlit top edge
        qp.drawRect(QRectF(-B / 2 + 3, -B / 2 + 2, B - 6, 4))
        if self.pm is not None and not self.pm.isNull():
            s = B - 14
            qp.drawPixmap(QRectF(-s / 2, -s / 2 - 2, s, s), self.pm, QRectF(self.pm.rect()))


class Flag(FxWindow):
    """A pole and a red flag with Amsterdam's three crosses, flapping."""

    def __init__(self):
        super().__init__(72, 84)
        self.t, self.angle = 0.0, 0.0
        self.x = self.y = self.vx = self.vy = self.spin = 0.0
        self.show()

    def at(self, x, y):
        self.x, self.y = x, y
        self.place_at(x, y)
        self.update()

    def paintEvent(self, _):
        qp = _painter(self)
        qp.translate(self.w_ / 2, self.h_ / 2)
        qp.rotate(self.angle)
        qp.translate(-self.w_ / 2, -self.h_ / 2)
        qp.setPen(QPen(QColor(40, 30, 20), 3.5, Qt.SolidLine, Qt.RoundCap))
        qp.drawLine(QPointF(14, 82), QPointF(14, 6))
        wave = math.sin(self.t * 7)
        flag = QPainterPath(QPointF(15, 8))
        flag.cubicTo(QPointF(32, 4 + wave * 4), QPointF(46, 12 - wave * 4), QPointF(64, 8 + wave * 3))
        flag.lineTo(QPointF(64, 34 + wave * 3))
        flag.cubicTo(QPointF(46, 38 - wave * 4), QPointF(32, 30 + wave * 4), QPointF(15, 34))
        flag.closeSubpath()
        qp.setPen(QPen(QColor(20, 20, 20), 2))
        qp.setBrush(QColor(210, 25, 40))
        qp.drawPath(flag)
        qp.setPen(QPen(QColor(10, 10, 10), 3.2, Qt.SolidLine, Qt.FlatCap))
        for i in range(3):
            cx, cy = 26 + i * 13, 21 + wave * (1 - i) * 1.5
            qp.drawLine(QPointF(cx - 4, cy - 5), QPointF(cx + 4, cy + 5))
            qp.drawLine(QPointF(cx + 4, cy - 5), QPointF(cx - 4, cy + 5))


@dataclasses.dataclass
class Stone:
    """One icon to build with: its picture, where it flies in from, and what to cover meanwhile."""

    pm: QPixmap | None
    origin: tuple[float, float] | None  # icon centre on screen; None: it drops in from above
    key: str
    heavy: bool = False
    patch: tuple | None = None  # (l, t, w, h, wallpaper image, fallback colour)


# --------------------------------------------------------------------------- the builder


class Pyramid:
    def __init__(self, dude, kit, real=False):
        self.d, self.kit, self.real = dude, kit, real
        self.P = kit["Pose"]
        self.enabled = True
        self.job: dict | None = None
        self.forced = False
        self.cd = None  # set from the tuning on the first tick
        self.dirs = desktop_dirs() if real else []
        self._cur = None
        self.fx: list = []  # dust clouds

    @property
    def tune(self):
        return self.d.tune

    @property
    def FROZEN(self):
        j = self.job
        if self.d.state == STATE and j and not j.get("down") and j["phase"] in BUILDING:
            return (STATE,)  # on his own pyramid: no gravity but his own
        return ()

    @property
    def active(self):
        return self.job is not None

    # ---- the stones
    def stones(self) -> list[Stone]:
        d = self.d
        out: list[Stone] = []
        seen = set()
        for name, (l, t, r, b) in d.terror.visible_icons():
            w, h = int(r - l), int(b - t)
            if w < 16 or h < 16:
                continue
            try:
                shot = grab(int(l), int(t), w, h).toImage()
                wall = d.w32.wallpaper_grab(int(l), int(t), w, h)
                ring = grab(int(l) - 3, int(t) - 3, w + 6, h + 6).toImage()
            except Exception:  # noqa: BLE001, S112 -- a grab that fails just means one stone less
                continue
            if shot.isNull():
                continue
            bg = ring.pixelColor(1, 1) if not ring.isNull() else QColor(0, 0, 0)
            img = cut_out(shot, wall)
            side = max(8, min(w, int(h * 0.64)))  # the picture, not the label under it
            glyph = img.copy((w - side) // 2, 2, side, side)
            key = name.lower()
            seen.add(key)
            out.append(Stone(QPixmap.fromImage(glyph), ((l + r) / 2, (t + b) / 2), key,
                             heavy=("prullenbak" in key or "recycle" in key),
                             patch=(l, t, w, h, wall, bg)))
        provider = None
        for folder in self.dirs:
            try:
                files = sorted(p for p in folder.iterdir() if not p.name.startswith(".")
                               and p.name.lower() != "desktop.ini")
            except OSError:
                continue
            for p in files[:40]:
                key = p.stem.lower()
                if key in seen:
                    continue
                seen.add(key)
                provider = provider or QFileIconProvider()
                pm = provider.icon(QFileInfo(str(p))).pixmap(48, 48)
                if not pm.isNull():
                    out.append(Stone(pm, None, key))
        _rng.shuffle(out)
        return out

    def site(self, rows):
        """A flat stretch of floor near him that the whole base fits on."""
        d = self.d
        wd = d.world
        s = wd.screen_at(d.x)
        half = rows * B / 2 + 8
        lo, hi = s[0] + half + 20, s[2] - half - 20
        if hi <= lo:
            return None
        side = d.f if d.f else 1
        for k in sorted(range(-8, 9), key=abs):
            cx = d.x + side * (half + 70) + k * 60
            if not lo <= cx <= hi:
                continue
            floors = [wd.floor_at(cx + dx) for dx in (-half, -half / 2, 0, half / 2, half)]
            if max(floors) - min(floors) <= 2:
                return cx, min(floors)
        return None

    # ---- starting
    def request(self):
        """Tray or Ctrl+Alt+B: build one as soon as he's free."""
        if self.job is None:
            self.forced = True

    def free(self):
        d = self.d
        return (d.state in ("idle", "wander", "chase") and d.on_ground and d.plat_hwnd is None
                and not getattr(d, "paused", False) and d.rival.kees is None and not d.vandal.job)

    def start(self) -> bool:
        d = self.d
        if self.job is not None or not self.free():
            return False
        self.forced = False
        stones = self.stones()
        if not stones:
            d.terror.say("pyramid_none")
            return False
        n = len(stones)
        rows = 5 if n >= 15 else 4 if n >= 10 else 3
        spot = self.site(rows)
        if spot is None:
            d.terror.say("pyramid_room")
            return False
        cx, floor = spot
        slots = []
        for r in range(rows):
            count = rows - r
            for i in range(count):
                slots.append((r, cx + (i - (count - 1) / 2) * B, floor - B / 2 - r * B))
        need = len(slots)
        stones = [stones[i % n] for i in range(need)]
        self.job = {"phase": "start", "t": 0.0, "age": 0.0, "rows": rows, "cx": cx, "floor": floor,
                    "slots": slots, "stones": stones, "i": 0, "placed": [], "held": None, "patches": {},
                    "flag": None, "air": False, "vy": 0.0, "walk_ph": 0.0, "moving": False, "fly": [],
                    "down": False}
        d.vx = d.vy = 0.0
        d.set_state(STATE, 999.0)
        d.terror.say("pyramid_start")
        return True

    @property
    def base_left(self):
        j = self.job
        return j["cx"] - j["rows"] * B / 2 if j else 0.0

    @property
    def base_right(self):
        j = self.job
        return j["cx"] + j["rows"] * B / 2 if j else 0.0

    @property
    def standing(self):
        """Is there still a pyramid for Kees to kick?"""
        return self.job is not None and not self.job["down"] and bool(self.job["placed"])

    # ---- per frame: his half
    def think(self, dt, cur, btn) -> bool:
        d = self.d
        if self.cd is None:
            self.cd = self.tune.pyramid_first_delay_s
        if d.state == STATE:
            if self.job is None or self.job["down"]:
                d.set_state("idle", 1.0)
                return False
            self.run(dt)
            return True
        if self.job is not None:
            return False
        if self.forced:
            # You asked for it: he gets up from his coffee or off the clock, and down off a window, for it.
            if d.state in CALM and d.on_ground:
                d.set_state("idle", 0.5)
            if d.plat_hwnd is not None and d.on_ground and d.state in ("idle", "wander"):
                d.drop()
            return self.free() and self.start()
        if (self.enabled and d.terror.enabled and self.cd <= 0 and not btn and self.free()
                and _rng.random() < self.tune.pyramid_chance_per_s * dt):
            self.cd = _rng.uniform(*self.tune.pyramid_cooldown_s)
            return self.start()
        return False

    def support(self, x):
        """The top of whatever he'd be standing on at x: a block, or the floor."""
        j = self.job
        y = j["floor"]
        for _slot, blk in j["placed"]:
            if abs(x - blk.x) < B / 2 - 4:
                y = min(y, blk.y - B / 2)
        return y

    def walk_to(self, tx, dt, speed):
        """A step towards tx along the floor and up and down his own pyramid. True once he's there and down."""
        d, j = self.d, self.job
        dx = tx - d.x
        if abs(dx) > 1.5:
            d.f = 1 if dx > 0 else -1
        nx = d.x + (1 if dx > 0 else -1) * min(abs(dx), speed * dt)
        j["moving"] = abs(dx) > 1.5
        if j["moving"]:
            j["walk_ph"] += dt * speed / 22
        if j["air"]:
            j["vy"] += G * dt
            ny = d.y + j["vy"] * dt
            s = self.support(nx)
            if ny >= s and j["vy"] >= 0:
                ny, j["vy"], j["air"] = s, 0.0, False
        else:
            s = self.support(nx)
            if s < d.y - 2:  # a block in the way: hop up onto it
                j["air"], j["vy"], ny = True, -math.sqrt(2 * G * (d.y - s + 26)), d.y
                nx = d.x  # straight up first, then over
            elif s > d.y + 2:  # stepped off an edge
                j["air"], j["vy"], ny = True, 0.0, d.y
            else:
                ny = s
        d.x, d.y = nx, ny
        return abs(tx - d.x) <= 1.5 and not j["air"]

    def hold_point(self):
        d = self.d
        return d.x, d.y - 150 + math.sin(self.job["age"] * 9) * 2

    def stand_x(self, k):
        r, x, _y = self.job["slots"][k]
        return x + B * (0.9 if r == 0 else 0.5)

    def run(self, dt):
        d, j = self.d, self.job
        j["t"] += dt
        j["age"] += dt
        ph = j["phase"]
        if j["age"] > 150:  # stuck somehow: bring it down rather than stand there for ever
            self.collapse(d.f or 1, by="time")
            return
        if ph == "start":
            if j["t"] > 0.8:
                self.set_phase("call")
                self.call()
        elif ph == "call":
            held = j["held"]
            k = min(1.0, j["t"] / 0.7)
            hx, hy = self.hold_point()
            ox, oy = held["from"]
            e = 1 - (1 - k) ** 3
            held["block"].at(ox + (hx - ox) * e, oy + (hy - oy) * e - math.sin(k * math.pi) * 120)
            held["block"].angle = (1 - k) * 360
            if k >= 1:
                held["block"].angle = 0.0
                self.set_phase("carry")
                if held["stone"].heavy:
                    d.terror.say("pyramid_heavy")
        elif ph == "carry":
            held = j["held"]
            speed = HEAVY_WALK if held["stone"].heavy else WALK
            there = self.walk_to(self.stand_x(j["i"]), dt, speed)
            held["block"].at(*self.hold_point())
            if there:
                d.f = -1  # the slot is to his left
                self.set_phase("place")
                held["from"] = self.hold_point()
        elif ph == "place":
            held = j["held"]
            k = min(1.0, j["t"] / 0.3)
            _r, sx, sy = j["slots"][j["i"]]
            fx, fy = held["from"]
            held["block"].at(fx + (sx - fx) * k, fy + (sy - fy) * k - math.sin(k * math.pi) * 30)
            if k >= 1:
                blk = held["block"]
                blk.at(sx, sy)
                blk.spin = 7.0  # a little wobble as it beds in
                j["placed"].append((j["i"], blk))
                j["held"] = None
                d.terror.sfx.play("bonk")
                if j["i"] % 3 == 0:
                    self.fx.append(Dust(sx, sy + B / 2, 0.5))
                j["i"] += 1
                if j["i"] < len(j["slots"]):
                    self.set_phase("call")
                    self.call()
                else:
                    self.set_phase("climb")
        elif ph == "climb":
            if self.walk_to(j["cx"], dt, WALK):
                self.set_phase("flag")
                j["flag"] = Flag()
        elif ph == "flag":
            fl = j["flag"]
            k = min(1.0, j["t"] / 0.6)
            pole = d.x + 16  # the pole rises out of the top block beside him, the flag flying away from him
            fl.at(pole + 22, d.y + (1 - k) * 30 - 40)
            if k >= 1:
                d.terror.sfx.play("ding")
                d.terror.say("pyramid_top")
                self.set_phase("top")
        elif ph == "top":
            fl = j["flag"]
            if fl is not None:
                fl.t += dt
                fl.update()
            if j["t"] > 1.6 and not j.get("kees"):
                j["kees"] = True
                r = d.rival
                j["alone"] = not (r.enabled and r.crash(self))
            if j.get("alone") and j["t"] > 9.0:
                d.terror.say("pyramid_oops")
                self.collapse(d.f or 1, by="self")
            elif j["t"] > 30.0:  # Kees never made it
                self.collapse(d.f or 1, by="self")
        # wobble of freshly laid blocks
        for _k, blk in j["placed"] if self.job else ():
            if blk.spin:
                blk.angle = math.sin(j["age"] * 30) * blk.spin
                blk.spin = max(0.0, blk.spin - 20 * dt)
                if not blk.spin:
                    blk.angle = 0.0
                blk.update()

    def set_phase(self, p):
        self.job["phase"], self.job["t"] = p, 0.0

    def call(self):
        """The next stone flies to him: out of its place on the desktop, or down from the top of the screen."""
        d, j = self.d, self.job
        stone = j["stones"][j["i"]]
        if stone.patch is not None and stone.key not in j["patches"]:
            l, t, w, h, wall, bg = stone.patch
            j["patches"][stone.key] = Patch(l, t, w, h, wall, bg)
        if stone.origin is not None:
            start = stone.origin
        else:
            top = d.world.screen_at(d.x)[1]
            start = (d.x + _rng.uniform(-260, 260), top - B)
        blk = Block(stone.pm)
        blk.at(*start)
        j["held"] = {"block": blk, "stone": stone, "from": start}
        d.terror.sfx.play("yoink")

    # ---- coming down
    def collapse(self, direction, at_x=None, by="you"):
        """Kicked over, swiped through, or toppled: every block (and the flag) goes flying."""
        j = self.job
        if j is None or j["down"]:
            return
        d = self.d
        j["down"] = True
        j["phase"], j["t"] = "tumble", 0.0
        at = at_x if at_x is not None else (self.base_left if direction > 0 else self.base_right)
        flying = [blk for _k, blk in j["placed"]]
        if j["held"] is not None:
            flying.append(j["held"]["block"])
            j["held"] = None
        if j["flag"] is not None:
            flying.append(j["flag"])
        for blk in flying:
            near = max(0.0, 1 - abs(blk.x - at) / (j["rows"] * B + 1))
            blk.vx = direction * _rng.uniform(160, 420) * (0.5 + near) + _rng.uniform(-90, 90)
            blk.vy = -_rng.uniform(220, 620) * (0.6 + 0.6 * near)
            blk.spin = _rng.uniform(-620, 620)
        j["fly"] = flying
        d.terror.sfx.play("rumble" if by == "kees" else "bonk")
        self.fx.append(Dust(j["cx"], j["floor"], 1.3))
        if d.state == STATE:
            d.set_state("stunned", 1.6)
            d.vx, d.vy = -direction * 160.0, -380.0
            d.on_ground, d.plat_hwnd = False, None
            if by != "self":
                d.terror.say("pyramid_wreck")

    def step(self, dt, cur, btn):
        """Every frame, whatever state he's in: the tumble and the trip home, and you knocking it over."""
        if self.cd is not None:
            self.cd -= dt
        self.fx = [w for w in self.fx if w.step(dt)]
        moved = self._cur is not None and math.hypot(cur[0] - self._cur[0], cur[1] - self._cur[1]) > 6
        dxc = cur[0] - self._cur[0] if self._cur is not None else 0.0
        self._cur = (cur[0], cur[1])
        j = self.job
        if j is None:
            return
        d = self.d
        if not j["down"]:
            if d.state != STATE:  # picked up, thrown, or something else took over: it all comes down
                self.collapse(_rng.choice((-1, 1)), by="you")
            elif moved and any(abs(cur[0] - blk.x) < B / 2 and abs(cur[1] - blk.y) < B / 2
                               for k, blk in j["placed"] if j["slots"][k][0] == 0):
                self.collapse(1 if dxc > 0 else -1, at_x=cur[0], by="you")  # you swiped the bottom row
            return
        j["t"] += dt
        if j["phase"] == "tumble":
            wd = d.world
            for blk in j["fly"]:
                blk.vy += G * dt
                blk.x += blk.vx * dt
                blk.y += blk.vy * dt
                s = wd.screen_at(blk.x)
                blk.x = min(max(blk.x, s[0] + B / 2), s[2] - B / 2)
                floor = wd.floor_at(blk.x) - B / 2
                if blk.y > floor:
                    blk.y = floor
                    blk.vy = -blk.vy * 0.35 if abs(blk.vy) > 90 else 0.0
                    blk.vx *= 0.72
                    blk.spin *= 0.6
                blk.angle += blk.spin * dt
                blk.at(blk.x, blk.y)
            if j["t"] > 1.8:
                j["phase"], j["t"] = "home", 0.0
                for i, blk in enumerate(j["fly"]):
                    blk.home = self.home_of(blk)
                    blk.start = (blk.x, blk.y)
                    blk.delay = i * 0.06
        elif j["phase"] == "home":
            left = 0
            for blk in j["fly"]:
                k = (j["t"] - blk.delay) / 0.9
                if k <= 0:
                    left += 1
                    continue
                if k >= 1:
                    if not getattr(blk, "gone", False):
                        blk.gone = True
                        blk.kill()
                    continue
                left += 1
                (sx, sy), (hx, hy) = blk.start, blk.home
                e = k * k * (3 - 2 * k)
                blk.angle += 720 * dt
                blk.at(sx + (hx - sx) * e, sy + (hy - sy) * e - math.sin(k * math.pi) * 160)
            if not left:
                self.end()

    def home_of(self, blk):
        """Where a block goes back to: its icon's place, or up and off the top of the screen."""
        j = self.job
        for stone in j["stones"]:
            if getattr(blk, "pm", None) is stone.pm and stone.origin is not None:
                return stone.origin
        top = self.d.world.screen_at(blk.x)[1]
        return blk.x + _rng.uniform(-120, 120), top - 2 * B

    def end(self):
        self.kill_all()
        self.job = None
        if self.d.state == STATE:
            self.d.set_state("idle", 1.0)
        lo, hi = self.tune.pyramid_cooldown_s
        self.cd = max(self.cd or 0.0, _rng.uniform(lo, hi) * 0.25)

    # ---- looks
    def pose(self):
        d, j = self.d, self.job
        if d.state != STATE or j is None or j["down"]:
            return None
        P, kit, t = self.P, self.kit, d.t
        ph = j["phase"]
        arms_up = P(-0.05, (0.15, -0.15), (0.05, -0.05), (2.9, -2.9), (3.1, -3.1))
        if ph == "start":
            return kit["pose_crouch"]()
        if ph == "place":
            return kit["pose_punch"](min(1.0, 0.4 + j["t"] / 0.5))
        if ph == "flag":
            return kit["pose_punch"](min(1.0, j["t"] / 0.6))
        if ph == "top":
            return pose_victory(P, t)
        if j["air"]:
            base = kit["pose_air"](j["vy"], t)
        elif j["moving"]:
            heavy = j["held"] is not None and j["held"]["stone"].heavy
            base = kit["pose_walk"](j["walk_ph"], 0.45 if heavy else 0.6, 0.25 if heavy else 0.1, 0.5)
        else:
            base = kit["pose_stand"](t)
        if j["held"] is not None or ph == "call":
            return dataclasses.replace(base, upper=arms_up.upper, lower=arms_up.lower)
        return base

    def paint(self, qp, ox, oy, pose, f):
        pass

    # ---- housekeeping
    def widgets(self):
        """Every window of this pyramid, each once, minus the ones already gone home."""
        j = self.job
        if j is None:
            return []
        out = [b for _k, b in j["placed"]] + list(j["patches"].values()) + list(j["fly"])
        if j["held"] is not None:
            out.append(j["held"]["block"])
        if j["flag"] is not None:
            out.append(j["flag"])
        uniq, seen = [], set()
        for w in out:
            if id(w) not in seen and not getattr(w, "gone", False):
                seen.add(id(w))
                uniq.append(w)
        return uniq

    def kill_all(self):
        for w in self.widgets():
            w.gone = True
            with contextlib.suppress(RuntimeError):
                w.kill()

    def set_visible(self, vis):
        for w in [*self.widgets(), *self.fx]:
            with contextlib.suppress(RuntimeError):
                w.setVisible(vis)

    def release(self):
        """Everything back as it was, right now: copies gone, patches off."""
        self.forced = False
        self.kill_all()
        for w in self.fx:
            with contextlib.suppress(RuntimeError):
                w.kill()
        self.fx = []
        self.job = None
        if self.d.state == STATE:
            self.d.set_state("idle", 1.0)
