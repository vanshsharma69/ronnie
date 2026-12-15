"""Ronnie's desktop character: spring physics, emotions, walking and idle behaviour.

Animation notes (the classic principles, applied to a small round robot):
- Squash and stretch on landings, sighs and pride; anticipation before hops.
- Follow-through: the antenna (or the Santa cap's floppy tip) lags behind the body.
- Walk cycle: a waddle. Feet alternate (lift + swing), the body is lowest at each foot
  contact and highest when the feet pass, rocks side to side, leans into the direction
  of travel, and the eyes look where he's going. Stride matches speed, so no foot slide.
- Emotions are blends of a few face parameters plus small props ("...", tears, hearts).
"""

import math
import random
import time
from enum import StrEnum

from PySide6.QtCore import QPoint, QPointF, QPropertyAnimation, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QCursor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import QApplication, QLabel, QWidget


class State(StrEnum):
    IDLE = "Idle"
    BLINK = "Blinking"
    LISTEN = "Listening"
    THINK = "Thinking"
    TALK = "Speaking"
    WORK = "Working"
    WALK = "Walking"
    HAPPY = "Happy"
    ASK = "Waiting for permission"
    ERROR = "Error"
    SLEEP = "Sleeping"
    CONFUSED = "Confused"
    NOTICE = "Notification"
    CHOOSE = "Waiting for your choice"


INK = "#18181b"
FACE = "#fff7bb"

# Face targets per mood. open: eyelids (1 = normal), smile: -1 frown .. 1 grin,
# mouth: 0 closed .. 1 wide, brow: -1 focused/angry .. 1 worried, blush 0..1, squint: ^^ eyes.
EXPRESSIONS = {
    "neutral": dict(open=1.0, smile=0.35, mouth=0.0, brow=0.0, blush=0.25, squint=0.0),
    "glad": dict(open=1.05, smile=0.75, mouth=0.0, brow=0.1, blush=0.45, squint=0.0),
    "happy": dict(open=1.0, smile=1.0, mouth=0.0, brow=0.0, blush=0.6, squint=1.0),
    "joy": dict(open=1.0, smile=1.0, mouth=0.55, brow=0.0, blush=0.8, squint=1.0),
    "excited": dict(open=1.2, smile=0.9, mouth=0.65, brow=0.3, blush=0.7, squint=0.0),
    "love": dict(open=1.0, smile=0.9, mouth=0.0, brow=0.2, blush=1.0, squint=0.0),
    "sad": dict(open=0.72, smile=-0.8, mouth=0.0, brow=1.0, blush=0.1, squint=0.0),
    "surprised": dict(open=1.3, smile=0.0, mouth=0.7, brow=0.7, blush=0.2, squint=0.0),
    "worried": dict(open=1.0, smile=-0.35, mouth=0.0, brow=1.0, blush=0.15, squint=0.0),
    "confused": dict(open=1.0, smile=-0.1, mouth=0.0, brow=0.5, blush=0.15, squint=0.0),
    "thinking": dict(open=0.85, smile=0.1, mouth=0.0, brow=0.35, blush=0.2, squint=0.0),
    "focused": dict(open=0.68, smile=0.15, mouth=0.0, brow=-0.7, blush=0.15, squint=0.0),
    "listening": dict(open=1.12, smile=0.45, mouth=0.0, brow=0.35, blush=0.3, squint=0.0),
    "talking": dict(open=1.0, smile=0.55, mouth=0.0, brow=0.1, blush=0.35, squint=0.0),
    "sleepy": dict(open=0.32, smile=0.1, mouth=0.0, brow=0.2, blush=0.2, squint=0.0),
    "asleep": dict(open=0.0, smile=0.2, mouth=0.0, brow=0.0, blush=0.3, squint=0.0),
    "dizzy": dict(open=1.0, smile=-0.2, mouth=0.25, brow=0.6, blush=0.1, squint=0.0),
    "yawn": dict(open=0.1, smile=0.0, mouth=1.0, brow=0.4, blush=0.2, squint=0.0),
    "hum": dict(open=0.45, smile=0.5, mouth=0.18, brow=0.1, blush=0.4, squint=0.0),
    # Added emotions.
    "bored": dict(open=0.55, smile=-0.05, mouth=0.0, brow=-0.15, blush=0.12, squint=0.0),
    "shy": dict(open=0.85, smile=0.55, mouth=0.0, brow=0.45, blush=1.0, squint=0.0),
    "curious": dict(open=1.16, smile=0.25, mouth=0.0, brow=0.45, blush=0.3, squint=0.0),
    "proud": dict(open=1.0, smile=0.95, mouth=0.0, brow=0.1, blush=0.55, squint=1.0),
    "grumpy": dict(open=0.72, smile=-0.6, mouth=0.0, brow=-1.0, blush=0.0, squint=0.0),
    "scared": dict(open=1.35, smile=-0.5, mouth=0.35, brow=1.0, blush=0.0, squint=0.0),
    "peek": dict(open=1.1, smile=0.6, mouth=0.0, brow=0.3, blush=0.6, squint=0.0),
    "walking": dict(open=1.05, smile=0.55, mouth=0.0, brow=0.1, blush=0.35, squint=0.0),
}

STATE_MOOD = {
    State.IDLE: "neutral",
    State.BLINK: "neutral",
    State.LISTEN: "listening",
    State.THINK: "thinking",
    State.TALK: "talking",
    State.WORK: "focused",
    State.WALK: "walking",
    State.HAPPY: "happy",
    State.ASK: "worried",
    State.ERROR: "sad",
    State.SLEEP: "asleep",
    State.CONFUSED: "confused",
    State.NOTICE: "surprised",
    State.CHOOSE: "glad",
}

LIGHT = {
    State.ERROR: "#ff7369",
    State.LISTEN: "#6fffd1",
    State.ASK: "#ff9141",
    State.THINK: "#b89cff",
    State.WORK: "#7cc4ff",
    State.NOTICE: "#ffffff",
}

# How long each idle habit lasts (seconds). Walking habits end when the walk does.
HABITS = dict(
    look=2.4, hum=3.6, stretch=1.8, hop=1.0, wiggle=1.4, yawn=2.2, bored=4.2, peekaboo=3.4,
    tap=2.6, stroll=30.0, hide=30.0,
)


def rgba(color, alpha):
    c = QColor(color)
    c.setAlphaF(max(0.0, min(1.0, alpha)))
    return c


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def ease(cur, target, rate, dt):
    return cur + (target - cur) * (1 - math.exp(-rate * dt))


class Spring:
    """Damped spring integrated with small fixed substeps for stability."""

    __slots__ = ("x", "v")

    def __init__(self, x=0.0):
        self.x = x
        self.v = 0.0

    def step(self, target, k, d, dt):
        n = max(1, math.ceil(dt / 0.008))
        h = dt / n
        for _ in range(n):
            self.v += (k * (target - self.x) - d * self.v) * h
            self.x += self.v * h
        return self.x

    def settled(self, target, eps=0.02):
        return abs(self.x - target) < eps and abs(self.v) < eps * 10


class Face:
    __slots__ = tuple(EXPRESSIONS["neutral"])

    def __init__(self, mood="neutral"):
        for k, v in EXPRESSIONS[mood].items():
            setattr(self, k, v)

    def toward(self, mood, dt, rate=9.0):
        for k, v in EXPRESSIONS[mood].items():
            setattr(self, k, ease(getattr(self, k), v, rate, dt))


class Pose:
    """Everything draw() needs for one frame."""

    def __init__(self, state=State.IDLE, t=0.0):
        self.t = t
        self.state = state
        self.mood = STATE_MOOD.get(state, "neutral")
        self.face = Face(self.mood)
        self.eye_x = self.eye_y = 0.0
        self.blink = 0.0
        self.tilt = self.squash = self.hop = self.antenna = 0.0
        self.breath = self.bob = 0.0
        self.arms = {-1: 23.0, 1: 23.0}
        self.legs = 0.0
        self.step = {-1: (0.0, 0.0, 0.0), 1: (0.0, 0.0, 0.0)}  # per foot: swing°, lift, shift
        self.dangle = False
        self.mouth = self.face.mouth
        self.cover = 0.0  # 0..1 hands over the eyes (peekaboo)
        self.peek = 0.0  # 0..1 the right hand slides down to peek
        self.hat = True  # Santa cap
        self.extras = set()
        self.since = 0.0  # seconds in the current mood, for pop-in effects


def heart(cx, cy, s):
    path = QPainterPath()
    path.moveTo(cx, cy + s * 0.45)
    path.cubicTo(cx - s * 1.1, cy - s * 0.3, cx - s * 0.5, cy - s * 1.1, cx, cy - s * 0.4)
    path.cubicTo(cx + s * 0.5, cy - s * 1.1, cx + s * 1.1, cy - s * 0.3, cx, cy + s * 0.45)
    return path


def sparkle(cx, cy, r):
    path = QPainterPath()
    path.moveTo(cx, cy - r)
    path.quadTo(cx, cy, cx + r, cy)
    path.quadTo(cx, cy, cx, cy + r)
    path.quadTo(cx, cy, cx - r, cy)
    path.quadTo(cx, cy, cx, cy - r)
    return path


def spiral(cx, cy, turn):
    path = QPainterPath()
    for i in range(40):
        a = i * 0.28
        r = 0.18 * a * 2.6
        x = cx + r * math.cos(a + turn)
        y = cy + r * math.sin(a + turn)
        if i == 0:
            path.moveTo(x, y)
        else:
            path.lineTo(x, y)
    return path


def santa_hat(p, pose, light):
    """A red Santa cap with a white fluffy brim; its floppy tip lags behind the body like
    the antenna did, and the pompom glows with Ronnie's status light."""
    p.save()
    p.translate(64, 20)
    p.rotate(-4 + pose.antenna * 0.08)
    p.translate(-64, -20)
    sway = clamp(pose.antenna * 0.3, -10, 10)
    tx, ty = 111 + sway, 27 + abs(sway) * 0.3 - pose.squash * 8
    cone = QPainterPath()
    cone.moveTo(30, 18)
    cone.cubicTo(30, -3, 43, -15, 61, -15)  # up the left side to the crown
    cone.cubicTo(86, -15, tx + 3, ty - 30, tx, ty)  # over the top, flopping down
    cone.cubicTo(tx - 4, ty - 14, 103, 4, 97, 17)  # inner side of the flop
    cone.closeSubpath()
    red = QLinearGradient(30, -5, 100, 22)
    for at, c in [(0, "#fb7185"), (0.35, "#ef4444"), (0.8, "#c81e1e"), (1, "#991b1b")]:
        red.setColorAt(at, QColor(c))
    p.setPen(QPen(QColor(INK), 2.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(red)
    p.drawPath(cone)
    # A soft highlight down the left side and a fold shadow under the flop.
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(rgba("#ffffff", 0.35), 2.2, Qt.SolidLine, Qt.RoundCap))
    shine = QPainterPath()
    shine.moveTo(36, 13)
    shine.cubicTo(35, 2, 43, -8, 54, -10)
    p.drawPath(shine)
    p.setPen(QPen(rgba("#7f1d1d", 0.6), 2, Qt.SolidLine, Qt.RoundCap))
    fold = QPainterPath()
    fold.moveTo(80, -9)
    fold.cubicTo(92, -6, 99, 2, 101, 12)
    p.drawPath(fold)
    # Fluffy brim.
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(INK))
    p.drawRoundedRect(QRectF(22.5, 11.5, 83, 19), 9.5, 9.5)
    p.setBrush(QColor("#f8fafc"))
    p.drawRoundedRect(QRectF(24, 13, 80, 16), 8, 8)
    p.setBrush(rgba("#dbe3ee", 0.95))
    for i, x in enumerate(range(30, 100, 9)):
        p.drawEllipse(QPointF(x + 2 * math.sin(i * 1.7), 23.5 + (i % 2)), 2.4, 2.0)
    p.setBrush(rgba("#ffffff", 0.9))
    p.drawRoundedRect(QRectF(30, 14.5, 40, 3), 1.5, 1.5)
    # Pompom.
    cx, cy = tx, ty + 3
    if pose.state in (State.LISTEN, State.NOTICE, State.THINK) or pose.mood == "love":
        glow = QRadialGradient(QPointF(cx, cy), 16)
        glow.setColorAt(0, rgba(light, 0.6 + 0.25 * math.sin(pose.t * 6)))
        glow.setColorAt(1, rgba(light, 0))
        p.setBrush(glow)
        p.drawEllipse(QPointF(cx, cy), 16, 16)
    p.setBrush(QColor(INK))
    p.drawEllipse(QPointF(cx, cy), 8.2, 8.2)
    ball = QRadialGradient(QPointF(cx - 2, cy - 2), 8)
    ball.setColorAt(0, QColor("#ffffff"))
    ball.setColorAt(0.7, QColor("#f1f5f9"))
    ball.setColorAt(1, rgba(light, 0.55) if light != "#fde047" else QColor("#cbd5e1"))
    p.setBrush(ball)
    p.drawEllipse(QPointF(cx, cy), 6.7, 6.7)
    p.restore()


def draw(p, pose):
    """Paint Ronnie on a 128 x 128 canvas."""
    p.setRenderHint(QPainter.Antialiasing)
    t = pose.t
    f = pose.face
    light = LIGHT.get(pose.state, "#fde047")
    if pose.mood == "love":
        light = "#ff8fb1"
    # Floating props go on the side away from the cap's floppy tip.
    def fx(x):
        return 128 - x if pose.hat else x

    def pill(x, y, w, h, r, color):
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(color) if isinstance(color, str) else color)
        p.drawRoundedRect(QRectF(x, y, w, h), r, r)

    gold = QLinearGradient(0, 18, 12, 105)
    for at, c in [(0, "#fff59a"), (0.19, "#fde047"), (0.61, "#facc15"), (1, "#ed8e05")]:
        gold.setColorAt(at, QColor(c))

    # Ground shadow shrinks while Ronnie is in the air, and pulses with the walk bob.
    lift = clamp(pose.hop / 50, 0, 0.7)
    sw = 70 * (1 - lift * 0.6) * (1 + pose.squash * 0.4) * (1 - 0.03 * pose.bob)
    pill(64 - sw / 2, 115, sw, 7, 3.5, rgba("#000000", 0.24 * (1 - lift)))

    p.save()
    # Body transform: pivot at the feet so squash and tilt look grounded.
    p.translate(64, 108 - pose.hop + pose.bob)
    p.rotate(pose.tilt)
    p.scale(1 + pose.squash * 0.55, (1 - pose.squash) * (1 + 0.014 * pose.breath))
    p.translate(-64, -108)

    for side in (-1, 1):
        swing, raised, shift = pose.step[side]
        p.save()
        p.translate(64 + side * 21 + shift, 95 - raised)
        p.rotate(
            pose.legs * (1 if side < 0 else 0.8) + (side * 6 if pose.dangle else 0) + swing
        )
        pill(-10, -1 + (3 if pose.dangle else 0), 20, 14, 7, INK)
        p.restore()
        p.save()
        p.translate(64 + side * 48, 70)
        p.rotate(-side * pose.arms[side])
        pill(-8, -4, 16, 27, 8, INK)
        pill(-7, -3, 14, 23, 7, gold)
        p.restore()

    if not pose.hat:
        # Antenna follows the body with its own spring.
        p.save()
        p.translate(64, 23)
        p.rotate(pose.antenna)
        p.translate(-64, -23)
        pill(61, 10, 6, 19, 3, INK)
        if pose.state in (State.LISTEN, State.NOTICE, State.THINK) or pose.mood == "love":
            glow = QRadialGradient(QPointF(64, 10.5), 15)
            glow.setColorAt(0, rgba(light, 0.55 + 0.25 * math.sin(t * 6)))
            glow.setColorAt(1, rgba(light, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(glow)
            p.drawEllipse(QPointF(64, 10.5), 15, 15)
        pill(56, 3, 16, 15, 8, INK)
        pill(58, 5, 12, 11, 6, light)
        pill(60, 6.5, 4, 3, 1.5, rgba("#ffffff", 0.7))
        p.restore()

    pill(14, 19, 100, 83, 36, INK)
    pill(16, 21, 96, 79, 34, gold)
    pill(28, 23.5, 34, 5, 2.5, rgba("#ffffff", 0.4))
    pill(24, 32, 80, 54, 24, "#fff08a")
    pill(24, 31, 80, 53, 24, INK)
    pill(34, 35, 54, 4, 2, "#35353a")

    eye_open = max(0.0, f.open * (1 - pose.blink))
    for i in (-1, 1):
        cx = 64 + i * 17 + pose.eye_x
        cy = 55 + pose.eye_y
        p.setBrush(Qt.NoBrush)
        if pose.mood == "love":
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#ff6b9a"))
            p.drawPath(heart(cx, cy + 1, 7 * (1 + 0.1 * math.sin(t * 9))))
        elif pose.mood == "dizzy":
            p.setPen(QPen(QColor(FACE), 2.2, Qt.SolidLine, Qt.RoundCap))
            p.drawPath(spiral(cx, cy, t * 7 * i))
        elif f.squint > 0.5 and eye_open > 0.2:
            p.setPen(QPen(QColor(FACE), 4, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(QRectF(cx - 6, cy - 4, 12, 12), 20 * 16, 140 * 16)
        elif eye_open < 0.16:
            p.setPen(QPen(QColor(FACE), 3, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(QRectF(cx - 5.5, cy - 5, 11, 8), 200 * 16, 140 * 16)
        else:
            h = 17 * eye_open
            w = 8 + (1.5 if f.open > 1.15 else 0)
            if pose.mood == "confused" and i == 1:
                h *= 0.55
            if pose.mood == "curious" and i == 1:
                h *= 1.15  # one eye opened wider
            if pose.mood == "scared":
                w, h = w * 0.8, h * 0.85  # small, wide-open eyes
            color = light if pose.state == State.ERROR and pose.mood != "sad" else FACE
            pill(cx - w / 2, cy - h / 2, w, h, min(w, h) / 2, color)
            if f.open < 0.8:  # heavy lids read as tired, bored or sad
                pill(cx - w / 2 - 1, cy - h / 2 - 2, w + 2, 3.5, 1.5, INK)
        if abs(f.brow) > 0.08:
            p.setPen(QPen(rgba(FACE, min(1, abs(f.brow) * 1.3)), 2.4, Qt.SolidLine, Qt.RoundCap))
            y0 = cy - 6 - 8.5 * clamp(eye_open, 0.6, 1.3)
            if pose.mood == "curious" and i == 1:
                y0 -= 3.5  # one raised brow
            p.drawLine(QPointF(cx - i * 5, y0 - f.brow * 3), QPointF(cx + i * 5, y0 + f.brow * 1.5))
        pill(64 + i * 26 - 5, 65.5, 10, 4, 2, rgba("#fa9863", 0.25 + 0.75 * f.blush))
        if pose.mood == "shy":
            p.setPen(QPen(rgba("#fa7a52", 0.8), 1.4, Qt.SolidLine, Qt.RoundCap))
            for k in range(3):
                x0 = 64 + i * 26 - 4 + k * 3
                p.drawLine(QPointF(x0, 66), QPointF(x0 + 1.6, 69.5))

    if pose.state == State.LISTEN and pose.mood == "listening":
        for i in range(-2, 3):
            h = 5 + 4 * math.sin(t * 15 + i * 1.7)
            pill(63 + i * 4, 70 - h / 2, 2, h, 1, light)
    elif pose.mouth > 0.06:
        w = 7 + 3 * max(0, f.smile) + 3 * pose.mouth
        h = 2.5 + 9 * pose.mouth
        if pose.mood == "scared":
            w = 6 + 2 * math.sin(t * 30)  # a little trembling "o"
        pill(64 - w / 2, 69 - h / 2 + 1, w, h, min(w, h) / 2, FACE)
        if h > 5:
            pill(64 - w / 2 + 2, 69 + 1, w - 4, h / 2 - 1.5, (h / 2 - 1.5) / 2, "#ef7f62")
    else:
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(FACE), 2.3, Qt.SolidLine, Qt.RoundCap))
        path = QPainterPath()
        if pose.mood == "confused":
            path.moveTo(57, 69)
            path.cubicTo(60, 66, 64, 72, 67, 68.5)
            path.quadTo(69, 67, 71, 68.5)
        elif pose.mood == "bored":
            path.moveTo(59, 69.5)  # a flat, slightly lopsided line
            path.lineTo(69, 68.5)
        elif pose.mood == "grumpy":
            path.moveTo(58, 71)  # a wobbly pout
            path.cubicTo(61, 67, 63, 70, 64, 68.5)
            path.cubicTo(65, 67, 67, 70, 70, 71)
        else:
            path.moveTo(58, 68)
            path.quadTo(64, 68 + 7 * f.smile, 70, 68)
        p.drawPath(path)

    if pose.state == State.WORK:
        for i in range(3):
            a = 0.35 + 0.65 * max(0, math.sin(t * 6 - i * 0.9))
            pill(57 + i * 6, 76, 3, 3, 1.5, rgba(light, a))

    pulse = 0.65 + 0.35 * math.sin(t * (6 if pose.state == State.LISTEN else 2))
    pill(56, 89, 16, 4, 2, INK)
    pill(58, 90, 8, 2, 1, rgba(light, pulse))

    # Peekaboo: two hands over the eyes; the right one slides down to peek.
    if pose.cover > 0.02:
        for i in (-1, 1):
            slide = (1 - pose.cover) * 34
            drop = pose.peek * 15 if i == 1 else 0
            hx = 64 + i * (17 + slide)
            hy = 56 + drop + (1 - pose.cover) * 10
            pill(hx - 11, hy - 10, 22, 20, 10, INK)
            pill(hx - 9.5, hy - 8.5, 19, 17, 8.5, gold)
            pill(hx - 5, hy - 7, 8, 3, 1.5, rgba("#ffffff", 0.45))

    # Attached effects move with the body.
    if pose.mood == "sad":
        k = (t * 0.7) % 1
        p.setPen(Qt.NoPen)
        p.setBrush(rgba("#8fd3ff", 0.9 * (1 - k)))
        p.drawEllipse(QPointF(64 + 17 + 4 + pose.eye_x, 62 + k * 14), 2.2, 3)
    if pose.mood in ("worried", "dizzy", "scared"):
        p.setPen(Qt.NoPen)
        p.setBrush(rgba("#8fd3ff", 0.85))
        dx = fx(104)
        drop = QPainterPath()
        drop.moveTo(dx, 30)
        drop.quadTo(dx - 5, 38, dx, 40)
        drop.quadTo(dx + 5, 38, dx, 30)
        p.drawPath(drop)
    if pose.hat:
        santa_hat(p, pose, light)
    p.restore()

    # Floating effects stay upright.
    pop = min(1.0, pose.since * 5)
    pop = 1 + 0.35 * math.sin(pop * math.pi) if pop < 1 else 1
    if pose.mood in ("asleep", "sleepy") or pose.state == State.SLEEP:
        for i in range(3):
            k = (t * 0.35 + i / 3) % 1
            p.setPen(rgba("#facc15", 1 - k))
            p.setFont(QFont("Segoe UI", int(8 + 7 * k), QFont.Bold))
            x = 96 + 10 * k + 3 * math.sin(t * 2 + i)
            p.drawText(QPointF(fx(x) - (8 if pose.hat else 0), 30 - 26 * k), "z")
    if pose.state in (State.ASK, State.CONFUSED, State.CHOOSE) or pose.mood == "confused":
        p.setPen(QColor("#facc15"))
        p.setFont(QFont("Segoe UI", int(17 * pop), QFont.Bold))
        p.drawText(QPointF(fx(96 + 2 * math.sin(t * 3)) - (9 if pose.hat else 0), 24), "?")
    if pose.state == State.NOTICE or pose.mood == "surprised":
        p.setPen(QColor("#facc15"))
        p.setFont(QFont("Segoe UI", int(18 * pop), QFont.Black))
        p.drawText(QPointF(fx(99) - (6 if pose.hat else 0), 25), "!")
    if pose.mood in ("happy", "joy", "excited", "proud"):
        p.setPen(Qt.NoPen)
        for i, (x, y) in enumerate([(14, 22), (110, 30), (20, 84), (108, 82)]):
            a = max(0.0, math.sin(t * 4 + i * 1.6))
            p.setBrush(rgba("#fff59a", a))
            p.drawPath(sparkle(x, y, 3 + 3 * a))
    if pose.mood == "proud":
        # A small confetti burst in the first second.
        burst = clamp(pose.since / 1.1, 0, 1)
        if burst < 1:
            p.setPen(Qt.NoPen)
            for i in range(10):
                a = i / 10 * math.tau + 0.3
                r = 18 + 44 * burst
                x, y = 64 + r * math.cos(a), 52 + r * math.sin(a) + 30 * burst * burst
                p.setBrush(rgba(["#f87171", "#60a5fa", "#4ade80", "#facc15"][i % 4], 1 - burst))
                p.drawRoundedRect(QRectF(x - 2, y - 1.2, 4, 2.4), 1, 1)
    if pose.mood == "love":
        p.setPen(Qt.NoPen)
        for i in range(3):
            k = (t * 0.5 + i / 3) % 1
            p.setBrush(rgba("#ff6b9a", 1 - k))
            p.drawPath(heart(fx(100 + 8 * math.sin(t * 2 + i * 2)), 40 - 36 * k, 3 + 3 * k))
    if pose.mood == "hum":
        for i in range(2):
            k = (t * 0.45 + i / 2) % 1
            p.setPen(rgba("#fde047", 1 - k))
            p.setFont(QFont("Segoe UI Symbol", int(10 + 4 * k)))
            x = fx(98 + 8 * math.sin(t * 2 + i * 3)) - (8 if pose.hat else 0)
            p.drawText(QPointF(x, 34 - 30 * k), "♪" if i else "♫")
    if pose.mood == "bored":
        # "..." appearing one dot at a time.
        shown = int((t * 1.6) % 4)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#facc15"))
        for i in range(shown):
            p.drawEllipse(QPointF(fx(98 + i * 7) - (12 if pose.hat else 0), 20), 2.2, 2.2)
    if pose.mood == "grumpy":
        # A little anger mark that throbs.
        s = 6 * (1 + 0.15 * math.sin(t * 10)) * pop
        cx, cy = fx(104), 22
        p.setPen(QPen(QColor("#f43f5e"), 2.4, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        for dx, dy, start in ((-1, -1, 270), (1, -1, 180), (-1, 1, 0), (1, 1, 90)):
            p.drawArc(QRectF(cx + dx * s * 0.55 - s / 2, cy + dy * s * 0.55 - s / 2, s, s),
                      start * 16, 90 * 16)
    if pose.mood == "curious":
        p.setPen(Qt.NoPen)
        a = 0.5 + 0.5 * math.sin(t * 5)
        p.setBrush(rgba("#fff59a", a))
        p.drawPath(sparkle(fx(104), 22, 4 + 2 * a))
    if pose.state == State.THINK:
        p.setPen(Qt.NoPen)
        for i, (x, y, r) in enumerate([(100, 26, 2.4), (106, 16, 3.4), (114, 5, 4.6)]):
            p.setBrush(rgba("#b89cff", 0.35 + 0.65 * max(0, math.sin(t * 4 - i))))
            p.drawEllipse(QPointF(fx(x), y + (6 if pose.hat else 0)), r, r)
    if pose.state == State.LISTEN:
        p.setBrush(Qt.NoBrush)
        for i in range(3):
            k = (t * 0.9 + i / 3) % 1
            p.setPen(QPen(rgba(light, 0.8 * (1 - k)), 2, Qt.SolidLine, Qt.RoundCap))
            r = 8 + 14 * k
            p.drawArc(QRectF(8 - r, 60 - r, 2 * r, 2 * r), 140 * 16, 80 * 16)
    if pose.mood == "dizzy":
        p.setPen(Qt.NoPen)
        for i in range(3):
            a = t * 4 + i * 2.1
            p.setBrush(QColor("#fde047"))
            p.drawPath(sparkle(64 + 34 * math.cos(a), 12 + 6 * math.sin(a), 4))


def still(state=State.IDLE, hat=True):
    """A resting pose for static renders, such as icons and previews."""
    pose = Pose(state)
    pose.mouth = pose.face.mouth
    pose.hat = hat
    if state in (State.HAPPY, State.NOTICE):
        pose.arms = {-1: 150.0, 1: 150.0}
    return pose


def portrait(size, mood="glad", hat=True):
    """A QPixmap of Ronnie for the chat header and welcome screen."""
    from PySide6.QtGui import QPixmap

    pose = still(State.IDLE, hat)
    pose.mood = mood
    pose.face = Face(mood)
    pose.mouth = pose.face.mouth
    pose.arms = {-1: 30.0, 1: 140.0} if mood == "glad" else pose.arms  # a little wave
    ratio = 2.0  # crisp on high-DPI screens
    pix = QPixmap(int(size * ratio), int(size * ratio))
    pix.fill(QColor(0, 0, 0, 0))
    with QPainter(pix) as p:
        frame(p, size * ratio)
        draw(p, pose)
    pix.setDevicePixelRatio(ratio)
    return pix


def frame(p, size):
    """Scale and centre the 128-unit drawing, leaving room for the cap, hops and props."""
    p.scale(size / 128, size / 128)
    p.translate(64, 70)
    p.scale(0.8, 0.8)
    p.translate(-64, -66)


class Bubble(QWidget):
    """Speech bubble with a tail, fade-in and a typewriter reveal."""

    WIDTH = 260

    def __init__(self):
        super().__init__(
            None,
            Qt.Tool
            | Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.WindowTransparentForInput
            | Qt.WindowDoesNotAcceptFocus,
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.label = QLabel(self)
        self.label.setTextFormat(Qt.PlainText)
        self.label.setWordWrap(True)
        self.label.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self.label.setStyleSheet(
            'background:transparent;color:#f6f3e6;font:10pt "Segoe UI";padding:0'
        )
        self.tail_down = True
        self.tail_x = self.WIDTH // 2
        self.full = ""
        self.shown = 0
        self.typer = QTimer(self, interval=16)
        self.typer.timeout.connect(self.type)
        self.fade = QPropertyAnimation(self, b"windowOpacity", self)
        self.fade.setDuration(180)
        self.fade.finished.connect(lambda: self.hide() if self.windowOpacity() < 0.05 else None)

    def text(self):
        return self.full

    def place(self, anchor, area):
        pad, tail = 14, 9
        x = int(
            clamp(anchor.center().x() - self.WIDTH // 2, area.left(), area.right() - self.WIDTH)
        )
        self.tail_down = anchor.top() - self.height() > area.top()
        y = anchor.top() - self.height() + 6 if self.tail_down else anchor.bottom() - 6
        self.tail_x = int(clamp(anchor.center().x() - x, 24, self.WIDTH - 24))
        self.label.setGeometry(
            pad, pad + (0 if self.tail_down else tail), self.WIDTH - 2 * pad, self.label.height()
        )
        self.move(x, y)
        self.update()

    def present(self, text, anchor, area):
        self.full = text
        pad, tail = 14, 9
        width = self.WIDTH - 2 * pad
        self.label.setText(text)
        h = self.label.heightForWidth(width)
        self.label.setText("")
        self.setFixedSize(self.WIDTH, h + 2 * pad + tail)
        self.label.resize(width, h)
        self.place(anchor, area)
        self.shown = 0
        self.typer.start()
        self.fade.stop()
        if not self.isVisible():
            self.setWindowOpacity(0.0)
            self.show()
        self.fade.setStartValue(self.windowOpacity())
        self.fade.setEndValue(1.0)
        self.fade.start()
        self.update()

    def type(self):
        self.shown = min(len(self.full), self.shown + 2)
        self.label.setText(self.full[: self.shown])
        if self.shown >= len(self.full):
            self.typer.stop()

    def dismiss(self):
        if not self.isVisible():
            return
        self.typer.stop()
        self.fade.stop()
        self.fade.setStartValue(self.windowOpacity())
        self.fade.setEndValue(0.0)
        self.fade.start()

    def paintEvent(self, event):
        tail = 9
        top = 0 if self.tail_down else tail
        body = QRectF(0.5, top + 0.5, self.width() - 1, self.height() - tail - 1)
        path = QPainterPath()
        path.addRoundedRect(body, 14, 14)
        tip = QPainterPath()
        x = self.tail_x
        if self.tail_down:
            tip.moveTo(x - 9, body.bottom() - 1)
            tip.lineTo(x, self.height() - 0.5)
            tip.lineTo(x + 9, body.bottom() - 1)
        else:
            tip.moveTo(x - 9, body.top() + 1)
            tip.lineTo(x, 0.5)
            tip.lineTo(x + 9, body.top() + 1)
        tip.closeSubpath()
        path = path.united(tip)
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(QPen(QColor("#4a4330"), 1))
            p.setBrush(QColor(28, 28, 33, 245))
            p.drawPath(path)


class Pet(QWidget):
    clicked = Signal()
    menu = Signal(QPoint)

    # Walking: speed in character widths per second, steps per second.
    SPEED = 0.55
    CADENCE = 2.6

    def __init__(self, settings):
        super().__init__()
        self.s = settings
        self.state = State.IDLE
        self.pose = Pose()
        self.face = Face()
        self.drag = None
        self.hovered = False
        self.hover_since = 0.0
        now = time.monotonic()
        self.frame = now
        self.interacted = now
        self.mood_since = now
        self.last_mood = "neutral"
        self.emotion = None  # (mood, until)
        self.action = None  # (name, start, duration)
        self.next_action = now + random.uniform(8, 14)
        self.next_blink = now + random.uniform(1.5, 4)
        self.blink_at = -1.0
        self.next_glance = now
        self.glance = (0.0, 0.0)
        self.cursor = QCursor.pos()
        self.cursor_moved = now
        self.cursor_quiet_since = now
        self.near = False
        self.tilt = Spring()
        self.squash = Spring()
        self.antenna = Spring()
        self.gaze_x = Spring()
        self.gaze_y = Spring()
        self.arm = {-1: Spring(23), 1: Spring(23)}
        self.legs = Spring()
        self.cover = Spring()
        self.peek = Spring()
        self.hop = 0.0
        self.hop_v = 0.0
        self.hops_left = 0
        self.fling = None
        self.trail = []
        self.shake = []
        self.rub = []
        self.pokes = []
        self.walk = None  # dict(x, target, dir, phase, then)
        self.hiding = None  # dict(stage, until, home, side)
        self.stay = False  # the chat panel is open: don't wander off
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.bubble = Bubble()
        self.expire = QTimer(self, singleShot=True)
        self.expire.timeout.connect(self.bubble.dismiss)
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.timeout.connect(self.tick)
        area = QApplication.primaryScreen().availableGeometry()
        saved = settings.value("pos", area.bottomRight() - QPoint(182, 186))
        self.apply()
        self.move(saved)
        self.fit()

    # Window placement -------------------------------------------------------

    def area(self):
        screen = QApplication.screenAt(self.geometry().center()) or QApplication.primaryScreen()
        return screen.availableGeometry()

    def fit(self):
        a = self.area()
        self.move(
            max(a.left(), min(self.x(), a.right() - self.width())),
            max(a.top(), min(self.y(), a.bottom() - self.height())),
        )
        self.s.setValue("pos", self.pos())

    def apply(self, through=False):
        import win32gui

        old = self.pos()
        flags = Qt.Tool | Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus
        if self.s.value("top", True, bool):
            flags |= Qt.WindowStaysOnTopHint
        if through:
            flags |= Qt.WindowTransparentForInput
        self.setWindowFlags(flags)
        n = self.s.value("size", 148, int)
        self.setFixedSize(n, n)
        self.change(self.state)
        self.show()
        self.move(old)
        hwnd = int(self.winId())
        style = win32gui.GetWindowLong(hwnd, -20)
        win32gui.SetWindowLong(hwnd, -20, (style | 0x80020) if through else (style & ~0x20))
        self.fit()

    def moveEvent(self, event):
        if self.bubble.isVisible():
            self.bubble.place(self.geometry(), self.area())
        super().moveEvent(event)

    # Reactions --------------------------------------------------------------

    def change(self, state):
        previous = self.state
        self.state = state
        now = time.monotonic()
        if state != previous:
            if state != State.IDLE:
                self.interacted = now
                if state != State.WALK:
                    self.stop_walking()
            if state == State.HAPPY:
                self.jump(2)
            elif state == State.NOTICE:
                self.squash.v -= 3.5
                self.jump(1, 190)
            elif state == State.ERROR:
                self.squash.v += 2.0
            elif state == State.LISTEN:
                self.antenna.v += 260
            elif state == State.ASK:
                self.tilt.v -= 80
        if state == State.SLEEP:
            self.timer.stop()
            self.pose = self.compute(now, 0.0)
            self.update()
        else:
            self.pace(True)

    def emote(self, mood, seconds):
        self.emotion = (mood, time.monotonic() + seconds)
        if mood == "proud":
            self.squash.v -= 2.5  # puff up
        elif mood == "scared":
            self.squash.v += 3.0
            self.jump(1, 120)
        elif mood == "grumpy":
            self.squash.v += 1.5
        self.pace(True)

    def jump(self, times=1, power=150):
        if self.hop <= 0.01:
            self.hop_v = power
        self.hops_left = times - 1
        self.squash.v += 2.4

    def wake(self):
        now = time.monotonic()
        idle = now - self.interacted
        self.interacted = now
        if self.action and self.action[0] not in ("stroll", "hide"):
            self.action = None
        if self.hiding:
            self.come_out(surprised=True)
        if idle > 120 and self.state == State.IDLE:
            self.emote("surprised", 0.9)
            self.jump(1, 170)

    def say(self, msg, limit=158, seconds=None):
        if not self.isVisible():
            return
        if self.hiding:
            self.come_out()
        msg = str(msg)
        text = msg[:limit] + ("…" if len(msg) > limit else "")
        self.bubble.present(text, self.geometry(), self.area())
        self.expire.start(int(seconds * 1000) if seconds else 4200 + 35 * len(text))

    # Walking and hiding ---------------------------------------------------------

    def can_wander(self):
        return (
            self.s.value("walk", True, bool)
            and not self.stay
            and self.state == State.IDLE
            and self.drag is None
            and self.fling is None
            and not self.bubble.isVisible()
            and self.isVisible()
        )

    def walk_to(self, x, then=None):
        """Walk horizontally until the window's left edge is at `x`."""
        x = int(x)
        if abs(x - self.x()) < 6:
            if then:
                then()
            return
        self.walk = dict(
            x=float(self.x()), target=x, dir=1 if x > self.x() else -1, phase=0.0, then=then
        )
        self.antenna.v -= 120 * self.walk["dir"]  # the cap's tip flops back as he sets off
        self.pace(True)

    def stop_walking(self):
        if self.walk:
            self.walk = None
            self.squash.v += 1.2
        if self.hiding:
            self.hiding = None
            self.fit()

    def stride(self, dt):
        w = self.walk
        speed = self.SPEED * self.width() * (1.25 if self.hiding else 1.0)
        step = speed * dt
        remaining = w["target"] - w["x"]
        if abs(remaining) <= step:
            w["x"] = w["target"]
        else:
            w["x"] += step * w["dir"]
        # Feet stay planted: one full cycle (two steps) per two stride lengths.
        w["phase"] += dt * self.CADENCE / 2
        self.move(int(round(w["x"])), self.y())
        if w["x"] == w["target"]:
            then = w["then"]
            self.walk = None
            self.squash.v += 1.6  # settle onto both feet
            self.antenna.v += 90 * w["dir"]
            if then:
                then()
            elif not self.hiding:
                self.fit()

    def stroll(self):
        a = self.area()
        span = self.width() * random.uniform(0.8, 2.2)
        direction = random.choice((-1, 1))
        if self.x() + direction * span < a.left() or self.x() + self.width() + direction * span > a.right():
            direction = -direction
        target = clamp(self.x() + direction * span, a.left(), a.right() - self.width())
        self.walk_to(target, then=self.end_action)

    def hide_away(self):
        """Walk to the nearest screen edge, slip mostly out of sight and peek back."""
        a = self.area()
        side = -1 if self.geometry().center().x() < a.center().x() else 1
        home = self.x()
        target = a.left() - self.width() * 0.58 if side < 0 else a.right() - self.width() * 0.42
        self.hiding = dict(stage="go", side=side, home=home, until=0.0)

        def arrived():
            if self.hiding:
                self.hiding.update(stage="peek", until=time.monotonic() + random.uniform(4, 7))

        self.walk_to(target, then=arrived)

    def come_out(self, surprised=False):
        if not self.hiding:
            return
        home = self.hiding["home"]
        self.hiding["stage"] = "out"
        if surprised:
            self.emote("surprised", 0.8)
        a = self.area()
        home = clamp(home, a.left(), a.right() - self.width())

        def back():
            self.hiding = None
            self.end_action()
            self.fit()

        self.walk_to(home, then=back)

    def end_action(self):
        if self.action and self.action[0] in ("stroll", "hide"):
            self.action = None

    # Simulation -------------------------------------------------------------

    def pace(self, active):
        if self.state == State.SLEEP:
            return
        fps = self.s.value("fps", 30, int)
        if not active:
            fps = min(fps, 8 if self.pose.mood == "asleep" else 12)
        interval = max(8, 1000 // max(1, fps))
        if not self.timer.isActive() or self.timer.interval() != interval:
            self.timer.start(interval)

    def tick(self):
        now = time.monotonic()
        dt = clamp(now - self.frame, 0.001, 0.1)
        self.frame = now
        if self.drag is not None and not QApplication.mouseButtons() & Qt.LeftButton:
            # The release went elsewhere (focus change, lost capture): drop Ronnie gently.
            self.drag = None
            self.trail = []
            self.squash.v += 2.0
            self.fit()
        if self.fling:
            self.glide(dt)
        if self.walk and self.drag is None:
            self.stride(dt)
        if self.hiding and self.hiding["stage"] == "peek" and now > self.hiding["until"]:
            self.come_out()
        self.pose = self.compute(now, dt)
        busy = (
            self.drag is not None
            or self.fling is not None
            or self.walk is not None
            or self.hiding is not None
            or self.hovered
            or self.state != State.IDLE
            or self.emotion is not None
            or self.action is not None
            or self.hop > 0.01
            or not self.squash.settled(0)
            or not self.tilt.settled(0, 0.2)
            or not self.antenna.settled(0, 0.5)
            or not self.cover.settled(0)
            or (now - self.cursor_moved < 1.5 and self.near)
        )
        self.pace(busy)
        self.update()

    def mood(self, now):
        if self.emotion and now > self.emotion[1]:
            self.emotion = None
        if self.drag is not None:
            speed = self.speed()
            if self.emotion and self.emotion[0] in ("dizzy", "grumpy"):
                return self.emotion[0]
            return "excited" if speed > 1400 else "joy" if speed > 250 else "glad"
        if self.emotion:
            return self.emotion[0]
        if self.state != State.IDLE:
            return STATE_MOOD[self.state]
        if self.hiding and self.hiding["stage"] == "peek":
            return "peek"
        if self.walk:
            return "walking"
        if self.action:
            name = self.action[0]
            if name in ("yawn", "hum", "bored"):
                return name
            if name == "peekaboo":
                return "peek"
            if name == "tap":
                return "bored"
        if self.hovered:
            # Hovering a while makes him a little shy.
            return "shy" if now - self.hover_since > 2.8 else "glad"
        if self.near and now - self.cursor_moved < 1.2 and now - self.cursor_quiet_since > 25:
            return "curious"  # the pointer came back after a quiet spell
        idle = now - self.interacted
        if idle > 300:
            return "asleep"
        if idle > 120:
            return "sleepy"
        return "neutral"

    def speed(self):
        if len(self.trail) < 2:
            return 0.0
        (t0, p0), (t1, p1) = self.trail[0], self.trail[-1]
        if t1 - t0 < 0.01:
            return 0.0
        return math.hypot(p1.x() - p0.x(), p1.y() - p0.y()) / (t1 - t0)

    def velocity(self):
        if len(self.trail) < 2:
            return 0.0, 0.0
        (t0, p0), (t1, p1) = self.trail[0], self.trail[-1]
        span = max(0.016, t1 - t0)
        return (p1.x() - p0.x()) / span, (p1.y() - p0.y()) / span

    def pick_habit(self, now, mood):
        idle = now - self.interacted
        options = ["look", "look", "hum", "stretch", "hop", "wiggle", "peekaboo"]
        if idle > 40:
            options += ["yawn", "bored", "bored", "tap"]
        if self.can_wander():
            options += ["stroll", "stroll"]
            if idle > 60:
                options.append("hide")
        name = random.choice(options)
        self.action = (name, now, HABITS[name])
        self.next_action = now + HABITS[name] + random.uniform(7, 16)
        if name == "hop":
            self.jump(2, 120)
        elif name == "look":
            self.glance = (random.uniform(-5, 5), random.uniform(-3, 2.5))
        elif name == "bored":
            self.squash.v += 1.8  # a big sigh
        elif name == "stroll":
            self.stroll()
            self.next_action = now + random.uniform(10, 20)
        elif name == "hide":
            self.hide_away()
            self.next_action = now + random.uniform(25, 40)

    def compute(self, now, dt):
        pose = Pose(self.state, now)
        pose.hat = self.s.value("hat", True, bool)
        mood = self.mood(now)
        if mood != self.last_mood:
            self.last_mood = mood
            self.mood_since = now
        pose.mood = mood
        pose.since = now - self.mood_since
        self.face.toward(
            mood, dt if dt else 1.0, 12 if mood in ("surprised", "excited", "scared") else 8
        )
        pose.face = self.face

        # Idle habits keep Ronnie alive between conversations.
        if self.action and now > self.action[1] + self.action[2]:
            if self.action[0] == "stroll" and self.walk:
                self.stop_walking()
            self.action = None
        calm = (
            self.state == State.IDLE
            and self.drag is None
            and self.fling is None
            and not self.hovered
            and self.emotion is None
        )
        if not calm:
            if self.action and self.action[0] not in ("stroll", "hide"):
                self.action = None
            if self.state != State.IDLE and (self.walk or self.hiding):
                self.stop_walking()
                self.action = None
        elif self.action is None and not self.walk and now > self.next_action and mood != "asleep":
            self.pick_habit(now, mood)
        action = self.action[0] if self.action else None
        phase = (now - self.action[1]) / self.action[2] if self.action else 0.0
        walking = self.walk is not None and self.drag is None
        cycle = self.walk["phase"] * math.tau if walking else 0.0
        heading = self.walk["dir"] if walking else 0

        # Eyes: follow the cursor, glance around, look where he's going, or drift.
        cursor = QCursor.pos()
        if cursor != self.cursor:
            if now - self.cursor_moved > 3:
                self.cursor_quiet_since = self.cursor_moved
            self.cursor = cursor
            self.cursor_moved = now
        center = self.mapToGlobal(self.rect().center())
        dx, dy = cursor.x() - center.x(), cursor.y() - center.y()
        self.near = math.hypot(dx, dy) < 3 * self.width()
        if mood in ("asleep", "yawn", "dizzy") or self.cover.x > 0.6:
            gx, gy = 0.0, 0.0
        elif walking:
            gx, gy = 4.5 * heading, 0.5
        elif self.hiding and self.hiding["stage"] == "peek":
            gx, gy = -4.5 * self.hiding["side"], -0.5  # peek back at the screen
        elif self.state == State.THINK:
            gx, gy = 4 + 1.2 * math.sin(now * 1.3), -3 + 0.8 * math.sin(now * 0.9)
        elif action == "look":
            gx, gy = self.glance
        elif mood == "bored":
            gx, gy = -4 + 0.6 * math.sin(now * 0.7), 1.5  # staring off to the side
        elif mood == "shy":
            gx, gy = 2.5 * math.sin(now * 0.8), 3.0  # looking down
        elif mood == "proud":
            gx, gy = 0.0, -2.5  # chin up
        elif self.hovered or self.drag is not None or now - self.cursor_moved < 2.5:
            reach = max(80.0, math.hypot(dx, dy))
            gx = clamp(dx / reach * 5 * min(1, reach / 160), -5, 5)
            gy = clamp(dy / reach * 3.5 * min(1, reach / 160), -3.5, 3)
        else:
            if now > self.next_glance:
                self.next_glance = now + random.uniform(1.2, 3.8)
                self.glance = (random.uniform(-3, 3), random.uniform(-1.5, 1.5))
            gx, gy = self.glance
        pose.eye_x = self.gaze_x.step(gx, 420, 34, dt)
        pose.eye_y = self.gaze_y.step(gy, 420, 34, dt)

        # Natural blinking: random gaps and the occasional double blink.
        if now > self.next_blink and mood not in ("asleep", "surprised", "love", "dizzy", "scared"):
            self.blink_at = now
            self.next_blink = now + (0.28 if random.random() < 0.2 else random.uniform(2.2, 6.0))
        age = now - self.blink_at
        pose.blink = math.sin(math.pi * age / 0.17) if 0 <= age < 0.17 else 0.0

        # Hops are ballistic; landing squashes the body and kicks the antenna.
        if self.hop > 0 or self.hop_v > 0:
            self.hop_v -= 900 * dt
            self.hop += self.hop_v * dt
            if self.hop <= 0:
                self.hop = 0.0
                self.squash.v += min(4.5, abs(self.hop_v) * 0.02)
                self.antenna.v += 120
                self.hop_v = 0.0
                if self.hops_left > 0:
                    self.hops_left -= 1
                    self.hop_v = 130
        pose.hop = self.hop

        # Body lean.
        vx, _ = self.velocity() if self.drag is not None else (0.0, 0.0)
        if self.drag is not None:
            tilt, k, d = clamp(-vx * 0.022, -30, 30), 70, 7
        elif walking:
            # Lean into the walk and rock from foot to foot (a waddle).
            tilt, k, d = 5 * heading + 4.5 * math.sin(cycle), 260, 16
        elif self.hiding and self.hiding["stage"] == "peek":
            tilt, k, d = -13 * self.hiding["side"] + 2 * math.sin(now * 2.2), 120, 12
        elif mood == "scared":
            tilt, k, d = 2.5 * math.sin(now * 47), 900, 20  # shivering
        elif mood == "confused" or self.state == State.ASK:
            tilt, k, d = -9 + 2 * math.sin(now * 1.5), 120, 12
        elif mood == "curious":
            tilt, k, d = clamp(dx * 0.02, -12, 12), 120, 12  # lean toward the pointer
        elif action == "wiggle":
            tilt, k, d = 10 * math.sin(phase * math.pi * 6), 220, 14
        elif mood in ("hum", "shy"):
            tilt, k, d = 6 * math.sin(now * (3.2 if mood == "hum" else 1.6)), 160, 12
        elif mood == "sad":
            tilt, k, d = 4, 80, 12
        elif mood == "bored":
            tilt, k, d = -5, 60, 10  # slumped
        elif self.hovered:
            tilt, k, d = pose.eye_x * 0.7, 120, 12
        else:
            tilt, k, d = 0.0, 140, 11
        pose.tilt = self.tilt.step(tilt, k, d, dt)

        squash = 0.0
        if action == "stretch":
            squash = -0.12 * math.sin(phase * math.pi)
        elif walking:
            squash = 0.035 * abs(math.sin(cycle))  # compress on each foot contact
        elif mood == "proud":
            squash = -0.07  # chest out
        elif mood in ("sad", "bored"):
            squash = 0.05
        elif mood == "asleep":
            squash = 0.04
        elif mood == "grumpy":
            squash = 0.03 + 0.02 * math.sin(now * 9)
        pose.squash = clamp(self.squash.step(squash, 260, 11, dt), -0.3, 0.35)

        # Antenna (or the cap's tip): secondary motion lagging behind the body.
        self.antenna.v -= self.tilt.v * 0.9 * dt * 60 * 0.08
        antenna = -pose.tilt * 0.4
        if self.state == State.LISTEN:
            antenna += 3 * math.sin(now * 18)
        elif walking:
            antenna += -10 * heading + 5 * math.sin(cycle * 2)
        elif mood in ("sad", "sleepy", "asleep", "bored"):
            antenna += 14
        elif mood == "curious":
            antenna -= 8
        pose.antenna = clamp(self.antenna.step(antenna, 150, 5.5, dt), -45, 45)

        # Breathing and a gentle bob; slower and deeper while asleep or bored.
        rate = {
            "asleep": 1.3, "sleepy": 1.7, "bored": 1.4, "listening": 3.4, "excited": 4.5,
            "scared": 6.0,
        }.get(mood, 2.3)
        pose.breath = math.sin(now * rate) * (1.8 if mood in ("asleep", "bored") else 1.0)
        if walking:
            # Lowest as each foot lands, highest as the feet pass: two bobs per cycle.
            pose.bob = 2.6 * abs(math.sin(cycle)) - 1.6
        else:
            pose.bob = (0 if self.drag is not None else 1.6) * math.sin(now * rate * 1.3)

        # Arms.
        wave = math.sin(now * 3)
        arms = {-1: 23 + 7 * wave, 1: 23 - 7 * wave}
        if self.drag is not None:
            flail = 22 * math.sin(now * 17) if mood in ("excited", "dizzy") else 0
            arms = {-1: 140 + flail, 1: 140 - flail}
        elif walking:
            # Arms swing opposite to the feet.
            arms = {-1: 30 + 16 * math.sin(cycle), 1: 30 - 16 * math.sin(cycle)}
        elif mood in ("happy", "joy", "excited", "surprised") or self.state == State.NOTICE:
            arms = {-1: 150 + 10 * math.sin(now * 9), 1: 150 - 10 * math.sin(now * 9)}
        elif mood == "proud":
            arms = {-1: 52, 1: 52}  # hands on hips
        elif mood == "love":
            arms = {-1: 60 + 8 * wave, 1: 60 - 8 * wave}
        elif mood == "scared":
            arms = {-1: 120 + 6 * math.sin(now * 40), 1: 120 - 6 * math.sin(now * 40)}
        elif mood == "grumpy":
            arms = {-1: 40, 1: 40}
        elif self.hiding and self.hiding["stage"] == "peek":
            # The hand on the screen side waves a little.
            side = -self.hiding["side"]
            arms = {side: 135 + 20 * math.sin(now * 6), -side: 18}
        elif self.state == State.THINK:
            arms = {-1: 20, 1: 128 + 4 * math.sin(now * 2)}
        elif self.state == State.LISTEN:
            arms = {-1: 22, 1: 118}
        elif self.state == State.TALK:
            arms = {-1: 34 + 16 * math.sin(now * 3.7), 1: 34 + 16 * math.sin(now * 3.1 + 1)}
        elif self.state == State.WORK:
            arms = {-1: 62 + 9 * math.sin(now * 19), 1: 62 + 9 * math.sin(now * 19 + 2)}
        elif mood == "sad" or mood in ("sleepy", "asleep", "bored"):
            arms = {-1: 9, 1: 9}
        elif mood == "worried":
            arms = {-1: 50, 1: 50}
        elif mood == "shy":
            arms = {-1: 14, 1: 14}
        elif action in ("stretch", "yawn"):
            lift = 170 if action == "stretch" else 120
            arms = {-1: lift, 1: lift}
        elif self.hovered and now - self.hover_since < 1.6:
            arms = {-1: 25, 1: 140 + 25 * math.sin(now * 12)}
        for side in (-1, 1):
            pose.arms[side] = self.arm[side].step(arms[side], 95, 9, dt)

        # Peekaboo: hands come up over the eyes, then one slides down to peek.
        covering = action == "peekaboo" and calm
        pose.cover = clamp(self.cover.step(1.0 if covering else 0.0, 140, 14, dt), 0, 1)
        peeking = covering and 0.35 < phase < 0.8
        pose.peek = clamp(self.peek.step(1.0 if peeking else 0.0, 160, 14, dt), 0, 1)

        # Legs dangle and swing while carried; step while walking; tap when bored.
        pose.dangle = self.drag is not None
        pose.legs = self.legs.step(
            -pose.tilt * 0.8 + (8 * math.sin(now * 9) if pose.dangle else 0), 90, 6, dt
        )
        if walking:
            # Each foot swings forward while lifted and slides back while planted.
            s, c = math.sin(cycle), math.cos(cycle)
            pose.step = {
                -1: (-14 * c * heading, 6 * max(0.0, s), 7 * c * heading),
                1: (14 * c * heading, 6 * max(0.0, -s), -7 * c * heading),
            }
        elif action == "tap":
            tap = max(0.0, math.sin(now * 14))
            pose.step = {-1: (0.0, 0.0, 0.0), 1: (-8 * tap, 3 * tap, 0.0)}

        # Mouth: syllable-like motion while speaking.
        if self.state == State.TALK and mood == "talking":
            pose.mouth = 0.15 + 0.6 * abs(math.sin(now * 11) * math.sin(now * 4.3 + 1))
        elif mood == "yawn":
            pose.mouth = math.sin(clamp(phase, 0, 1) * math.pi)
        else:
            pose.mouth = self.face.mouth
        return pose

    def glide(self, dt):
        vx, vy = self.fling
        a = self.area()
        x = self.x() + vx * dt
        y = self.y() + vy * dt
        hit = False
        if x < a.left() or x > a.right() - self.width():
            x = clamp(x, a.left(), a.right() - self.width())
            vx = -vx * 0.55
            hit = True
        if y < a.top() or y > a.bottom() - self.height():
            y = clamp(y, a.top(), a.bottom() - self.height())
            vy = -vy * 0.55
            hit = True
        if hit:
            self.squash.v += 3.0
            self.antenna.v += 200
            self.tilt.v += clamp(vx * 0.1, -120, 120)
            if math.hypot(vx, vy) > 1800:
                self.emote("scared", 1.4)
            elif math.hypot(vx, vy) > 500:
                self.emote("surprised", 0.7)
        drag = math.exp(-2.6 * dt)
        vx, vy = vx * drag, vy * drag
        self.move(int(x), int(y))
        if math.hypot(vx, vy) < 45:
            self.fling = None
            self.squash.v += 1.5
            self.fit()
        else:
            self.fling = (vx, vy)

    # Painting and input -----------------------------------------------------

    def paintEvent(self, event):
        with QPainter(self) as p:
            frame(p, self.width())
            draw(p, self.pose)

    def enterEvent(self, event):
        self.hovered = True
        self.hover_since = time.monotonic()
        self.wake()
        self.pace(True)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.hovered = False
        self.rub.clear()
        super().leaveEvent(event)

    def mousePressEvent(self, e):
        self.wake()
        if e.button() == Qt.RightButton:
            self.menu.emit(e.globalPosition().toPoint())
            return
        self.walk = None
        self.fling = None
        self.drag = e.globalPosition().toPoint() - self.pos()
        self.origin = self.pos()
        self.trail = [(time.monotonic(), self.pos())]
        self.shake = []
        self.expire.stop()
        self.bubble.dismiss()
        self.squash.v -= 1.5
        self.pace(True)

    def mouseMoveEvent(self, e):
        now = time.monotonic()
        if self.drag is not None:
            self.move(e.globalPosition().toPoint() - self.drag)
            self.trail = [(t, p) for t, p in self.trail if now - t < 0.09] + [(now, self.pos())]
            vx, _ = self.velocity()
            if abs(vx) > 700:
                sign = 1 if vx > 0 else -1
                if not self.shake or self.shake[-1][1] != sign:
                    self.shake = [(t, s) for t, s in self.shake if now - t < 1.2] + [(now, sign)]
                if len(self.shake) >= 5:
                    # Shaken again while still dizzy: now he's annoyed.
                    dizzy = self.emotion and self.emotion[0] == "dizzy"
                    self.emote("grumpy" if dizzy else "dizzy", 2.8)
                    self.shake = []
            return
        # Petting: brushing the cursor back and forth over Ronnie.
        x = e.position().x()
        if self.rub and abs(x - self.rub[-1][1]) < 6:
            return
        sign = 1 if not self.rub or x > self.rub[-1][1] else -1
        self.rub = [(t, px, s) for t, px, s in self.rub if now - t < 1.4] + [(now, x, sign)]
        turns = sum(1 for a, b in zip(self.rub, self.rub[1:]) if a[2] != b[2])
        if turns >= 6 and not (self.emotion and self.emotion[0] == "love"):
            self.emote("love", 3.2)
            self.squash.v += 1.2
            self.rub.clear()

    def mouseReleaseEvent(self, e):
        if self.drag is None:
            return
        self.drag = None
        moved = (self.pos() - self.origin).manhattanLength()
        # Only motion right before release counts, so a drag that stops is not thrown.
        now = time.monotonic()
        self.trail = [(t, p) for t, p in self.trail if now - t < 0.09]
        vx, vy = self.velocity()
        self.trail = []
        if self.hiding:
            self.hiding = None
            self.action = None
        if moved < 5:
            self.pokes = [t for t in self.pokes if now - t < 2.5] + [now]
            if len(self.pokes) >= 5:
                self.pokes = []
                self.emote("grumpy", 2.6)  # poked too many times
            else:
                self.emote("joy", 0.9)
                self.jump(1, 140)
                self.clicked.emit()
        elif math.hypot(vx, vy) > 600:
            self.fling = (clamp(vx, -2600, 2600), clamp(vy, -2600, 2600))
        else:
            self.squash.v += 2.6
            self.antenna.v += 150
            self.fit()
        self.pace(True)

    def hideEvent(self, e):
        self.bubble.hide()
