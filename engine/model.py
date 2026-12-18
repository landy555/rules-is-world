"""数据模型：不可变状态元组 + 回合输出（文档 4.1–4.3）。"""

from __future__ import annotations

from enum import Enum
from typing import NamedTuple

# 物件 = (id, name, x, y, is_text)；id 整局不变，用于动画与撤销
Object = tuple[int, str, int, int, bool]
State = tuple[Object, ...]

# 事件：("move", id, (x0,y0), (x1,y1)) / ("destroy", id, name, x, y) / ("win",) / ("lose",)
Event = tuple


class Dir(NamedTuple):
    dx: int
    dy: int
    key: str


UP = Dir(0, -1, "W")
DOWN = Dir(0, 1, "S")
LEFT = Dir(-1, 0, "A")
RIGHT = Dir(1, 0, "D")
DIRS: tuple[Dir, ...] = (UP, DOWN, LEFT, RIGHT)
DIR_BY_KEY: dict[str, Dir] = {d.key: d for d in DIRS}


class Outcome(Enum):
    NONE = "NONE"
    WIN = "WIN"
    LOSE = "LOSE"


class Level(NamedTuple):
    number: int
    name: str
    hint: str
    width: int
    height: int
    state: State


def make_object(oid: int, name: str, x: int, y: int, is_text: bool) -> Object:
    return (oid, name, x, y, is_text)


def sort_state(objects) -> State:
    """按 id 升序冻结成可比较、可哈希的状态。"""
    return tuple(sorted(objects, key=lambda o: o[0]))


def objects_at(state: State, x: int, y: int) -> tuple[Object, ...]:
    return tuple(o for o in state if o[2] == x and o[3] == y)


def state_key(state: State) -> tuple:
    """BFS 去重键：去掉 id，按 (name, x, y, is_text) 排序。"""
    return tuple(sorted((o[1], o[2], o[3], o[4]) for o in state))