"""关卡格式与开局条件（文档 8.2 / 第 9 节）。"""

from __future__ import annotations

from pathlib import Path

import pytest

from engine.loader import LevelFormatError, load_all, load_level, parse_level_text
from engine.rules import compute_props, parse_rules
from levels.legend import EMPTY_CHARS, LEGEND

LEVELS_DIR = Path(__file__).resolve().parent.parent / "levels"
EXPECTED_SIZES = {1: (15, 10), 2: (15, 10), 3: (15, 10), 4: (15, 10), 5: (15, 10), 6: (17, 11)}


@pytest.fixture(scope="module")
def levels():
    return load_all()


def test_six_levels_exist(levels):
    assert [lv.number for lv in levels] == [1, 2, 3, 4, 5, 6]


def test_sizes(levels):
    for lv in levels:
        assert (lv.width, lv.height) == EXPECTED_SIZES[lv.number]


def test_rows_equal_length_and_chars_in_legend():
    for n in range(1, 7):
        text = (LEVELS_DIR / f"level{n:02d}.txt").read_text(encoding="utf-8")
        rows = text.split("map:\n")[1].splitlines()
        assert len({len(r) for r in rows}) == 1, f"L{n} 行长不等"
        for y, row in enumerate(rows):
            for x, ch in enumerate(row):
                assert ch in LEGEND or ch in EMPTY_CHARS, f"L{n} ({x},{y}) 非法字符 {ch!r}"


def test_inline_spaces_preserved():
    """行内空格是空地，不能被 strip 掉（附录 A 第 3、6 关含行内空格）。"""
    for n in (3, 6):
        text = (LEVELS_DIR / f"level{n:02d}.txt").read_text(encoding="utf-8")
        rows = text.split("map:\n")[1].splitlines()
        assert any(" " in r for r in rows), f"L{n} 应含行内空格"
    lv = load_level(3)
    # 第 4 行 "......wr fw...." 的空格在 (8,4)，必须是空地
    assert not any(o[2] == 8 and o[3] == 4 for o in lv.state)
    assert any(o[1] == "FLAG" and not o[4] and (o[2], o[3]) == (9, 4) for o in lv.state)


def test_each_level_starts_with_you_and_win_rules(levels):
    for lv in levels:
        props = compute_props(parse_rules(lv.state))
        assert any("YOU" in ps for ps in props.values()), f"L{lv.number} 缺 YOU 规则"
        assert any("WIN" in ps for ps in props.values()), f"L{lv.number} 缺 WIN 规则"
        yous = [o for o in lv.state if not o[4] and "YOU" in props.get(o[1], ())]
        assert yous, f"L{lv.number} 开局没有 YOU 物件"


def test_ids_unique_and_ascending(levels):
    for lv in levels:
        ids = [o[0] for o in lv.state]
        assert ids == sorted(set(ids))


def test_unequal_row_length_rejected():
    with pytest.raises(LevelFormatError):
        parse_level_text("name: x\nmap:\nBIY.\nb...\n..", LEGEND)


def test_unknown_char_rejected():
    with pytest.raises(LevelFormatError):
        parse_level_text("name: x\nmap:\nBIY?\nb...", LEGEND)


def test_empty_map_rejected():
    with pytest.raises(LevelFormatError):
        parse_level_text("name: x\nmap:\n", LEGEND)