"""撤销栈（文档 5.7 / 第 9 节）。"""

from __future__ import annotations

from engine.history import MAX_DEPTH, History
from engine.model import RIGHT, UP
from engine.rules import parse_rules
from engine.turn import step
from tests.helpers import make_level


def test_undo_restores_position_and_rules():
    lv = make_level(["............", "..BIY.......", "....b.......", "............"])
    h = History(lv.state)
    s2, _, _ = step(h.current, UP, lv.width, lv.height)
    h.push(s2)
    assert parse_rules(h.current) == frozenset()
    back = h.undo()
    assert back == lv.state
    assert parse_rules(back) == parse_rules(lv.state)


def test_undo_at_bottom_does_not_pop():
    lv = make_level(["BIY.........", "b...........", "............", "............"])
    h = History(lv.state)
    assert h.undo() == lv.state
    assert h.undo() == lv.state
    assert len(h) == 0


def test_reset_is_undoable():
    lv = make_level(["BIY.........", "b...........", "............", "............"])
    h = History(lv.state)
    s2, _, _ = step(h.current, RIGHT, lv.width, lv.height)
    h.push(s2)
    h.reset(lv.state)
    assert h.current == lv.state
    assert h.undo() == s2  # 撤销回重置前
    assert h.undo() == lv.state


def test_multiple_undos():
    lv = make_level(["BIY.........", "b...........", "............", "............"])
    h = History(lv.state)
    states = [lv.state]
    for _ in range(5):
        s2, _, _ = step(h.current, RIGHT, lv.width, lv.height)
        h.push(s2)
        states.append(s2)
    for expected in reversed(states[:-1]):
        assert h.undo() == expected


def test_depth_cap():
    lv = make_level(["BIY.........", "b...........", "............", "............"])
    h = History(lv.state)
    for _ in range(MAX_DEPTH + 50):
        h.push(lv.state)
    assert len(h.stack) == MAX_DEPTH


def test_no_change_press_should_not_push():
    """约定：无变化的按键不入栈（由调用方判断，这里钉死判据）。"""
    lv = make_level(["BIY.WIS.....", "bw..........", "............", "............"])
    h = History(lv.state)
    s2, _, _ = step(h.current, RIGHT, lv.width, lv.height)
    if s2 != h.current:
        h.push(s2)
    assert len(h) == 0