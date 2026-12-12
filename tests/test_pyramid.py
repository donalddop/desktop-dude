import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication
from test_dude import dd
from test_life import _quiet

import pyramid
import rival

ICONS = [(f"icon{i}", (40 + (i % 3) * 90, 40 + (i // 3) * 90, 115, 116)) for i in range(12)]


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _setup(seed, icons=10, kees=True):
    pyramid._rng.seed(seed)
    rival._rng.seed(seed)
    w32, clock, dude = _quiet(seed)
    w32.wins = []
    dude.world.refresh()
    dude.terror.enabled = True
    dude.aqua.enabled = False
    dude.rival.enabled = kees
    dude.rival.cd = 1e9  # no ordinary visits in these tests: only the one that comes for the pyramid
    dude.terror.probe.icons = [(n, (l, t, l + 75, t + 76)) for n, (l, t, _r, _b) in ICONS[:icons]]
    w32.cursor = (int(dude.world.right - 5), int(dude.world.top + 5))
    return w32, clock, dude


def _tick(dude, clock, secs, until=None):
    for _ in range(int(secs * 60)):
        clock[0] += 1 / 60
        dude.tick(1 / 60)
        if until is not None and until():
            return True
    return until is None


def test_it_is_stacked_four_three_two_one_and_he_ends_up_on_top(app):
    _w32, clock, dude = _setup(1, icons=10, kees=False)
    p = dude.pyramid
    p.request()
    assert _tick(dude, clock, 2, lambda: p.job is not None)
    j = p.job
    assert j["rows"] == 4 and len(j["slots"]) == 10
    assert dude.state == pyramid.STATE
    assert _tick(dude, clock, 120, lambda: p.job and p.job["phase"] == "top"), f"stuck in {p.job and p.job['phase']}"
    assert len(j["placed"]) == 10
    # every block sits on its slot, rows touching, and he is standing on the top one
    for k, blk in j["placed"]:
        _r, sx, sy = j["slots"][k]
        assert abs(blk.x - sx) < 0.5 and abs(blk.y - sy) < 0.5
    top = max(j["placed"], key=lambda kb: j["slots"][kb[0]][0])[1]
    assert abs(dude.x - top.x) < 4 and abs(dude.y - (top.y - pyramid.B / 2)) < 2
    assert j["flag"] is not None
    # the visible icons are covered while their copies are out
    assert len(j["patches"]) == 10
    assert dude.errors == 0
    p.release()


def test_kees_kicks_it_over_and_they_fight(app):
    _w32, clock, dude = _setup(2, icons=6)
    p, r = dude.pyramid, dude.rival
    p.request()
    assert _tick(dude, clock, 120, lambda: r.phase == "crash"), "Kees never came for the pyramid"
    assert p.job["rows"] == 3
    assert _tick(dude, clock, 30, lambda: r.crashed), "Kees never kicked it"
    assert p.job["down"]
    assert dude.state == rival.STATE, "the dude should be in the fight now"
    assert _tick(dude, clock, 20, lambda: p.job is None), "the blocks never went home"
    assert _tick(dude, clock, 15, lambda: r.phase == "fight")
    assert dude.errors == 0
    r.release()


def test_without_kees_he_topples_it_himself_and_everything_goes_home(app):
    _w32, clock, dude = _setup(3, icons=6, kees=False)
    p = dude.pyramid
    p.request()
    assert _tick(dude, clock, 120, lambda: p.job and p.job["phase"] == "top")
    patches = list(p.job["patches"].values())
    assert patches
    assert _tick(dude, clock, 20, lambda: p.job is None)
    assert dude.state != pyramid.STATE
    assert p.widgets() == []
    assert all(getattr(w, "gone", False) for w in patches), "a patch was left over your icon"
    assert dude.errors == 0


def test_you_come_first_grab_him_and_it_comes_down(app):
    _w32, clock, dude = _setup(4, icons=6, kees=False)
    p = dude.pyramid
    p.request()
    assert _tick(dude, clock, 60, lambda: p.job and len(p.job["placed"]) >= 3)
    dude.set_state(dd.HELD, 5.0)
    _tick(dude, clock, 0.1)
    assert p.job["down"]
    dude.set_state(dd.IDLE, 1.0)
    assert _tick(dude, clock, 20, lambda: p.job is None)
    assert dude.errors == 0


def test_swiping_the_bottom_row_knocks_it_over(app):
    w32, clock, dude = _setup(5, icons=6, kees=False)
    p = dude.pyramid
    p.request()
    assert _tick(dude, clock, 60, lambda: p.job and len(p.job["placed"]) >= 2)
    blk = p.job["placed"][0][1]
    w32.cursor = (int(blk.x - 30), int(blk.y))
    _tick(dude, clock, 1 / 60)
    w32.cursor = (int(blk.x + 5), int(blk.y))
    _tick(dude, clock, 1 / 60)
    assert p.job["down"]
    assert _tick(dude, clock, 20, lambda: p.job is None)


def test_no_icons_no_pyramid(app):
    _w32, clock, dude = _setup(6, icons=0, kees=False)
    p = dude.pyramid
    p.request()
    _tick(dude, clock, 2)
    assert p.job is None and not p.forced
    assert dude.errors == 0


def test_release_puts_everything_back(app):
    _w32, clock, dude = _setup(7, icons=10, kees=False)
    p = dude.pyramid
    p.request()
    assert _tick(dude, clock, 40, lambda: p.job and len(p.job["placed"]) >= 4)
    dude.release_everything()
    assert p.job is None and p.widgets() == []
    assert dude.state != pyramid.STATE


def test_asking_for_one_gets_him_up_off_his_coffee(app):
    _w32, clock, dude = _setup(8, icons=6, kees=False)
    p = dude.pyramid
    dude.set_state("coffee", 30.0)
    p.request()
    assert _tick(dude, clock, 3, lambda: p.job is not None), f"still {dude.state}"
    p.release()
