"""规则解析（文档 5.2 / 第 9 节）。"""

from __future__ import annotations

from engine.model import RIGHT
from engine.rules import Rule, active_text_ids, compute_props, parse_rules
from engine.turn import step
from tests.helpers import make_level


def _rules(rows):
    return parse_rules(make_level(rows).state)


def test_horizontal_sentence():
    assert _rules(["BIY.........", "............"]) == {
        Rule(frozenset({"BABA"}), frozenset({"YOU"}))
    }


def test_vertical_sentence():
    rows = ["B...", "I...", "Y...", "...."]
    assert _rules(rows) == {Rule(frozenset({"BABA"}), frozenset({"YOU"}))}


def test_and_subjects():
    rules = _rules(["BARIY.......", "............"])
    # 从每个名词格出发读句，BABA AND ROCK IS YOU 与后缀 ROCK IS YOU 都成立（5.2 设计要点）
    assert Rule(frozenset({"BABA", "ROCK"}), frozenset({"YOU"})) in rules
    props = compute_props(rules)
    assert props["BABA"] == frozenset({"YOU"})
    assert props["ROCK"] == frozenset({"YOU"})


def test_and_predicates_equivalent_to_two_rules():
    """BABA IS YOU AND WIN 与分别写两句等价（5.2 算法产出一条双谓语规则）。"""
    combined = compute_props(_rules(["BIYAV.......", "............"]))
    separate = compute_props(
        frozenset(
            {
                Rule(frozenset({"BABA"}), frozenset({"YOU"})),
                Rule(frozenset({"BABA"}), frozenset({"WIN"})),
            }
        )
    )
    assert combined == separate
    assert combined["BABA"] == frozenset({"YOU", "WIN"})


def test_gap_breaks_sentence():
    assert _rules(["BI.Y........", "............"]) == frozenset()


def test_space_breaks_sentence():
    assert _rules(["BI Y........", "............"]) == frozenset()


def test_reverse_is_not_a_rule():
    assert _rules(["YIB.........", "............"]) == frozenset()


def test_noun_in_predicate_position_ignored():
    # 附录 C-3：名词 IS 名词 不成规则
    assert _rules(["BIR.........", "............"]) == frozenset()


def test_no_rule_means_no_property():
    props = compute_props(_rules(["BIY.........", "............"]))
    assert props.get("WALL", frozenset()) == frozenset()


def test_duplicate_sentence_deduped():
    # 同一句被横竖各读一次也只有一条
    rows = ["BIY.........", "............"]
    assert len(_rules(rows)) == 1


def test_rule_disappears_when_text_pushed_away():
    lv = make_level(["............", "..BIY.......", "...b........", "............"])
    assert compute_props(parse_rules(lv.state))["BABA"] == frozenset({"YOU"})
    from engine.model import UP

    s2, _, _ = step(lv.state, UP, lv.width, lv.height)
    assert parse_rules(s2) == frozenset()


def test_active_text_ids_marks_only_sentence_words():
    lv = make_level(["BIY..R......", "............"])
    active = active_text_ids(lv.state)
    names = {o[1] for o in lv.state if o[0] in active}
    assert names == {"BABA", "IS", "YOU"}  # 闲置的 ROCK 字不高亮


def test_two_sentences_in_one_line():
    rules = _rules(["BIYFIV......", "............"])
    assert rules == {
        Rule(frozenset({"BABA"}), frozenset({"YOU"})),
        Rule(frozenset({"FLAG"}), frozenset({"WIN"})),
    }