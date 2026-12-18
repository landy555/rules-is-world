"""连锁推动与边界（文档 5.4 / 第 9 节）。"""

from __future__ import annotations

from engine.model import DOWN, LEFT, RIGHT, UP, Outcome
from engine.turn import step
from tests.helpers import make_level


def _step(rows, d):
    lv = make_level(rows)
    return step(lv.state, d, lv.width, lv.height)


def _pos(state, name, is_text=False):
    return [(o[2], o[3]) for o in state if o[1] == name and o[4] == is_text]


def test_out_of_bounds_does_not_move():
    rows = ["BIY.", "b...", "....", "...."]
    s2, outcome, _ = _step(rows, LEFT)
    assert _pos(s2, "BABA") == [(0, 1)]
    assert outcome is Outcome.NONE


def test_out_of_bounds_push_chain_blocked():
    # 文字贴边时整条链推不动
    rows = ["BIY.", "b...", "....", "...."]
    s2, _, _ = _step(rows, UP)
    assert _pos(s2, "BABA") == [(0, 1)]
    assert _pos(s2, "BABA", True) == [(0, 0)]


def test_stop_blocks():
    rows = ["BIY.WIS.....", "bw..........", "............", "............"]
    s2, _, _ = _step(rows, RIGHT)
    assert _pos(s2, "BABA") == [(0, 1)]


def test_push_one_object():
    rows = ["BIY.RIP.....", "br..........", "............", "............"]
    s2, _, _ = _step(rows, RIGHT)
    assert _pos(s2, "BABA") == [(1, 1)]
    assert _pos(s2, "ROCK") == [(2, 1)]


def test_push_chain_of_two():
    rows = ["BIY.RIP.....", "brr.........", "............", "............"]
    s2, _, _ = _step(rows, RIGHT)
    assert _pos(s2, "BABA") == [(1, 1)]
    assert _pos(s2, "ROCK") == [(2, 1), (3, 1)]


def test_chain_blocked_by_stop_at_tail():
    rows = ["BIY.RIP.WIS.", "brrw........", "............", "............"]
    s2, _, _ = _step(rows, RIGHT)
    assert _pos(s2, "BABA") == [(0, 1)]
    assert _pos(s2, "ROCK") == [(1, 1), (2, 1)]


def test_push_beats_stop():
    # 附录 C-1：WALL IS STOP AND PUSH → 墙可推
    rows = ["BIY.WISAP...", "bw..........", "............", "............"]
    s2, _, _ = _step(rows, RIGHT)
    assert _pos(s2, "BABA") == [(1, 1)]
    assert _pos(s2, "WALL") == [(2, 1)]


def test_text_is_always_pushable():
    rows = ["BIY.........", "bR..........", "............", "............"]
    s2, _, _ = _step(rows, RIGHT)
    assert _pos(s2, "ROCK", True) == [(2, 1)]


def test_wall_without_stop_is_walkable():
    rows = ["BIY.........", "bw..........", "............", "............"]
    s2, _, _ = _step(rows, RIGHT)
    assert _pos(s2, "BABA") == [(1, 1)]
    assert _pos(s2, "WALL") == [(1, 1)]  # 允许重叠（附录 C-4）


def test_no_change_returns_identical_state():
    rows = ["BIY.WIS.....", "bw..........", "............", "............"]
    lv = make_level(rows)
    s2, _, events = step(lv.state, RIGHT, lv.width, lv.height)
    assert s2 == lv.state
    assert events == []


def test_move_event_recorded():
    rows = ["BIY.........", "b...........", "............", "............"]
    s2, _, events = _step(rows, RIGHT)
    assert ("move", _id_of(s2, "BABA"), (0, 1), (1, 1)) in events


def _id_of(state, name, is_text=False):
    return next(o[0] for o in state if o[1] == name and o[4] == is_text)


def test_vertical_push():
    # ROCK 字放在第 1 列，避免与物件同列被当成句子读到
    rows = ["BIY..", "b....", "r.RIP", "....."]
    s2, _, _ = _step(rows, DOWN)
    assert _pos(s2, "BABA") == [(0, 2)]
    assert _pos(s2, "ROCK") == [(0, 3)]