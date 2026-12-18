"""测试用构造工具：用紧凑 ASCII 图快速搭局面。"""

from __future__ import annotations

from engine.loader import parse_level_text
from engine.model import Level
from levels.legend import LEGEND


def make_level(rows: list[str], number: int = 0) -> Level:
    """rows 里的行内空格有意义；长度必须一致。"""
    text = "name: Test\nhint: test\nmap:\n" + "\n".join(rows) + "\n"
    return parse_level_text(text, LEGEND, number)


def make_state(rows: list[str]):
    return make_level(rows).state