"""Ronnie's walking, hiding and emotions, driven through the real simulation."""

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication

from app.ui.overlay import EXPRESSIONS, HABITS, Pet, State, draw, frame, portrait


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def pet(app, tmp_path):
    p = Pet(QSettings(str(tmp_path / "s.ini"), QSettings.IniFormat))
    p.timer.stop()
    yield p
    p.hide()
    p.deleteLater()


def run(pet, seconds, step=1 / 60):
    import app.ui.overlay as overlay

    now = overlay.time.monotonic()
    for _ in range(int(seconds / step)):
        now += step
        if pet.walk:
            pet.stride(step)
        pet.pose = pet.compute(now, step)
    return pet.pose


def test_walks_to_the_target_and_stops(pet):
    a = pet.area()
    start = a.left() + 50
    pet.move(start, pet.y())
    pet.walk_to(start + 120)
    pose = run(pet, 0.3)
    assert pose.mood == "walking"
    assert any(lift > 0 for _, lift, _ in pose.step.values())
    run(pet, 5)
    assert pet.walk is None and pet.x() == start + 120


def test_feet_alternate_while_walking(pet):
    pet.move(pet.area().left() + 40, pet.y())
    pet.walk_to(pet.area().left() + 400)
    lifted = set()
    for _ in range(40):
        pose = run(pet, 1 / 30)
        for side, (_, lift, _) in pose.step.items():
            if lift > 2:
                lifted.add(side)
    assert lifted == {-1, 1}


def test_hiding_goes_past_the_edge_then_comes_back(pet):
    a = pet.area()
    pet.move(a.left() + 60, pet.y())
    pet.hide_away()
    run(pet, 4)
    assert pet.hiding and pet.hiding["stage"] == "peek"
    assert pet.x() < a.left()  # mostly out of sight
    assert pet.pose.mood == "peek"
    pet.come_out()
    run(pet, 4)
    assert pet.hiding is None and pet.x() >= a.left()


def test_busy_state_stops_wandering(pet):
    pet.walk_to(pet.x() + 300 if pet.x() < 800 else pet.x() - 300)
    pet.change(State.THINK)
    assert pet.walk is None


def test_no_wandering_while_chat_is_open(pet):
    pet.show()
    pet.stay = True
    assert not pet.can_wander()
    pet.stay = False
    pet.s.setValue("walk", False)
    assert not pet.can_wander()


@pytest.mark.parametrize("mood", ["bored", "shy", "curious", "proud", "grumpy", "scared", "peek"])
def test_new_emotions_render(pet, mood):
    assert mood in EXPRESSIONS
    pet.emotion = (mood, 1e12)
    pose = run(pet, 0.5)
    assert pose.mood == mood
    image = QImage(128, 128, QImage.Format_ARGB32)
    image.fill(0)
    with QPainter(image) as p:
        frame(p, 128)
        draw(p, pose)
    assert not image.isNull()


def test_poking_too_much_makes_him_grumpy(pet):
    from unittest.mock import Mock

    from PySide6.QtCore import QPoint

    clicks = []
    pet.clicked.connect(lambda: clicks.append(1))
    for _ in range(5):
        pet.drag = QPoint(0, 0)
        pet.origin = pet.pos()
        pet.mouseReleaseEvent(Mock())
    assert pet.emotion[0] == "grumpy" and len(clicks) == 4


def test_every_habit_has_a_length():
    for name in ("look", "hum", "stretch", "hop", "wiggle", "yawn", "bored", "peekaboo", "tap",
                 "stroll", "hide"):
        assert HABITS[name] > 0


def test_portrait(app):
    pix = portrait(64)
    assert not pix.isNull()
