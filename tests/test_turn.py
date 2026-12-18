"""回合结算与胜负（文档 5.1 / 5.5 / 5.6 / 第 9 节）。"""

from __future__ import annotations

from engine.model import DOWN, LEFT, RIGHT, UP, Outcome
from engine.rules import compute_props, parse_rules
from engine.turn import judge, resolve_interactions, step
from tests.helpers import make_level


def _step(rows, d):
    lv = make_level(rows)
    return step(lv.state, d, lv.width, lv.height)


def _names(state):
    return sorted((o[1], o[4]) for o in state)


def _pos(state, name, is_text=False):
    return [(o[2], o[3]) for o in state if o[1] == name and o[4] == is_text]


def test_you_reaches_win():
    rows = ["BIYFIV......", "bf..........", "............", "............"]
    s2, outcome, events = _step(rows, RIGHT)
    assert outcome is Outcome.WIN
    assert ("win",) in events


def test_win_before_lose_same_cell():
    # 附录 C：X IS YOU AND WIN 时自己就赢，WIN 先于 LOSE
    rows = ["BIYAV.......", "b...........", "............", "............"]
    _, outcome, _ = _step(rows, RIGHT)
    assert outcome is Outcome.WIN


def test_defeat_destroys_you_then_lose():
    rows = ["BIY.KID.....", "bk..........", "............", "............"]
    s2, outcome, events = _step(rows, RIGHT)
    assert outcome is Outcome.LOSE
    assert _pos(s2, "BABA") == []
    assert any(e[0] == "destroy" and e[2] == "BABA" for e in events)
    assert ("lose",) in events


def test_sink_destroys_both():
    rows = ["BIY.RIP.XIZ.", "brx.........", "............", "............"]
    s2, outcome, events = _step(rows, RIGHT)
    assert _pos(s2, "ROCK") == []
    assert _pos(s2, "WATER") == []
    assert _pos(s2, "BABA") == [(1, 1)]
    assert sum(1 for e in events if e[0] == "destroy") == 2


def test_sink_alone_does_nothing():
    rows = ["BIY.XIZ.....", "b.x.........", "............", "............"]
    s2, _, events = _step(rows, RIGHT)
    assert _pos(s2, "WATER") == [(2, 1)]
    assert not any(e[0] == "destroy" for e in events)


def test_text_pushed_into_sink_disappears():
    # 附录 C-10：文字一起消失
    rows = ["BIY.XIZ.....", "bRx.........", "............", "............"]
    s2, _, _ = _step(rows, RIGHT)
    assert _pos(s2, "ROCK", True) == []
    assert _pos(s2, "WATER") == []


def test_pushing_own_you_word_breaks_control_next_turn():
    # baba 在 YOU 字正下方，按 ↑ 把 YOU 顶出句子
    lv = make_level(["............", "..BIY.......", "....b.......", "............"])
    s2, outcome, _ = step(lv.state, UP, lv.width, lv.height)
    assert outcome is Outcome.LOSE  # 移动后规则已消失 → 无 YOU 物件
    assert _pos(s2, "BABA") == [(4, 1)]
    assert _pos(s2, "YOU", True) == [(4, 0)]
    assert parse_rules(s2) == frozenset()
    s3, outcome3, _ = step(s2, RIGHT, lv.width, lv.height)
    assert s3 == s2  # 没有 YOU 规则 → 谁都不动
    assert outcome3 is Outcome.LOSE


def test_no_you_object_is_lose():
    rows = ["BIYFIV......", "b...........", "............", "............"]
    lv = make_level(rows)
    # 手工构造：把 BABA 物件删掉
    stripped = tuple(o for o in lv.state if not (o[1] == "BABA" and not o[4]))
    props = compute_props(parse_rules(stripped))
    assert judge(stripped, props) is Outcome.LOSE


def test_no_win_rule_is_not_lose():
    rows = ["BIY.........", "b...........", "............", "............"]
    _, outcome, _ = _step(rows, RIGHT)
    assert outcome is Outcome.NONE


def test_multiple_you_move_in_direction_order():
    # BABA AND ROCK IS YOU：同一行两个 YOU 向右，最右者先动
    rows = ["BARIY.......", "br..........", "............", "............"]
    s2, _, _ = _step(rows, RIGHT)
    assert _pos(s2, "ROCK") == [(2, 1)]
    assert _pos(s2, "BABA") == [(1, 1)]


def test_multiple_you_same_cell_deterministic():
    lv = make_level(["BARIY.......", "br..........", "............", "............"])
    # 手工把 ROCK 放到 BABA 同格
    objs = list(lv.state)
    for i, o in enumerate(objs):
        if o[1] == "ROCK" and not o[4]:
            objs[i] = (o[0], "ROCK", 0, 1, False)
    state = tuple(objs)
    a = step(state, RIGHT, lv.width, lv.height)
    b = step(state, RIGHT, lv.width, lv.height)
    assert a == b  # 同格多 YOU 结果可复现
    s2 = a[0]
    # 两者都是 YOU、都不 PUSH：一起走一格，仍然重叠（附录 C-4）
    assert _pos(s2, "BABA") == [(1, 1)]
    assert _pos(s2, "ROCK") == [(1, 1)]


def test_you_moves_before_rule_recompute():
    # 推走 YOU 字的这一步，动的仍是旧 YOU（BABA）
    lv = make_level(["............", "..BIY.......", "....b.......", "............"])
    s2, _, events = step(lv.state, UP, lv.width, lv.height)
    moved = [e for e in events if e[0] == "move"]
    baba_id = next(o[0] for o in lv.state if o[1] == "BABA" and not o[4])
    you_id = next(o[0] for o in lv.state if o[1] == "YOU")
    assert {e[1] for e in moved} == {baba_id, you_id}  # YOU 字是被推的，不是自己动的
    assert any(e[1] == baba_id and e[2] == (4, 2) and e[3] == (4, 1) for e in moved)


def test_resolve_interactions_sink_before_defeat():
    # SINK 先结算：DEFEAT 物件被水吞掉后不再杀 YOU
    rows = ["BIY.XIZ.KID.", "bkx.........", "............", "............"]
    lv = make_level(rows)
    # 手工让 BABA 与 SKULL、WATER 同格
    objs = list(lv.state)
    for i, o in enumerate(objs):
        if o[1] in ("SKULL", "WATER") and not o[4]:
            objs[i] = (o[0], o[1], 0, 1, False)
    state = tuple(objs)
    props = compute_props(parse_rules(state))
    s2, events = resolve_interactions(state, props)
    # SINK 是「全格销毁」：BABA 也一起沉没，因此不会再被 DEFEAT 结算
    assert _pos(s2, "BABA") == []
    assert _pos(s2, "SKULL") == [] and _pos(s2, "WATER") == []
    assert len([e for e in events if e[0] == "destroy"]) == 3


def test_step_does_not_mutate_input():
    lv = make_level(["BIY.RIP.....", "br..........", "............", "............"])
    before = lv.state
    step(before, RIGHT, lv.width, lv.height)
    assert lv.state == before