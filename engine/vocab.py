"""词条常量：名词 / 属性 / 连接词（附录 B）。"""

from __future__ import annotations

NOUNS: frozenset[str] = frozenset({"BABA", "FLAG", "WALL", "ROCK", "SKULL", "WATER"})
PROPERTIES: frozenset[str] = frozenset({"YOU", "WIN", "STOP", "PUSH", "SINK", "DEFEAT"})
CONNECTORS: frozenset[str] = frozenset({"IS", "AND"})
WORDS: frozenset[str] = NOUNS | PROPERTIES | CONNECTORS

# 色块回退用的物件底色（表现层读取，引擎自身不使用）
OBJECT_COLORS: dict[str, tuple[int, int, int]] = {
    "BABA": (240, 240, 240),
    "FLAG": (240, 200, 60),
    "WALL": (70, 70, 80),
    "ROCK": (150, 105, 60),
    "SKULL": (110, 60, 120),
    "WATER": (60, 110, 200),
}