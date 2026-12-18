"""字符 → 物件/文字 对照表（附录 B）。引擎不 import 本模块，由调用方注入。"""

from __future__ import annotations

OBJECT_CHARS: dict[str, str] = {
    "b": "BABA",
    "f": "FLAG",
    "w": "WALL",
    "r": "ROCK",
    "k": "SKULL",
    "x": "WATER",
}

TEXT_CHARS: dict[str, str] = {
    "B": "BABA",
    "F": "FLAG",
    "W": "WALL",
    "R": "ROCK",
    "K": "SKULL",
    "X": "WATER",
    "Y": "YOU",
    "V": "WIN",
    "S": "STOP",
    "P": "PUSH",
    "Z": "SINK",
    "D": "DEFEAT",
    "I": "IS",
    "A": "AND",
}

EMPTY_CHARS: frozenset[str] = frozenset({".", " "})

# 字符 → (词, 是否文字)
LEGEND: dict[str, tuple[str, bool]] = {
    **{c: (name, False) for c, name in OBJECT_CHARS.items()},
    **{c: (name, True) for c, name in TEXT_CHARS.items()},
}