"""连锁推动（文档 5.4）。文字链与物件链共用同一个递归函数。"""

from __future__ import annotations

from .model import Dir, Event, Object


def _is_push(o: _Mutable, props: dict[str, frozenset[str]]) -> bool:
    return o.is_text or "PUSH" in props.get(o.name, ())


def _is_stop(o: _Mutable, props: dict[str, frozenset[str]]) -> bool:
    return not _is_push(o, props) and "STOP" in props.get(o.name, ())


class _Mutable:
    """回合内部的可变物件副本；对外仍冻结成元组。"""

    __slots__ = ("id", "name", "x", "y", "is_text")

    def __init__(self, obj: Object) -> None:
        self.id, self.name, self.x, self.y, self.is_text = obj

    def freeze(self) -> Object:
        return (self.id, self.name, self.x, self.y, self.is_text)


Work = dict[int, _Mutable]


def make_work(state) -> Work:
    return {o[0]: _Mutable(o) for o in state}


def objects_at(work: Work, x: int, y: int) -> list[_Mutable]:
    return [o for o in work.values() if o.x == x and o.y == y]


def try_move(
    work: Work,
    obj: _Mutable,
    d: Dir,
    props: dict[str, frozenset[str]],
    width: int,
    height: int,
    moved: set[int],
) -> bool:
    if obj.id in moved:  # 本回合已动过 → 不再重复推
        return True

    nx, ny = obj.x + d.dx, obj.y + d.dy
    if not (0 <= nx < width and 0 <= ny < height):  # 出界一律推不动
        return False

    for other in objects_at(work, nx, ny):
        if other is obj:
            continue
        if _is_push(other, props):
            if not try_move(work, other, d, props, width, height, moved):
                return False  # 推不动 → 整条链一起停
        elif _is_stop(other, props):
            return False  # 撞墙

    obj.x, obj.y = nx, ny
    moved.add(obj.id)
    return True


def you_order(yous: list[_Mutable], d: Dir) -> list[_Mutable]:
    """同格 / 同列多 YOU 的处理顺序与方向相关：向右先动最右的，向下先动最底的。"""
    if d.dx > 0:
        key = lambda o: (-o.x, -o.y, o.id)
    elif d.dx < 0:
        key = lambda o: (o.x, o.y, o.id)
    elif d.dy > 0:
        key = lambda o: (-o.y, -o.x, o.id)
    else:
        key = lambda o: (o.y, o.x, o.id)
    return sorted(yous, key=key)


def move_events(before: dict[int, tuple[int, int]], work: Work) -> list[Event]:
    events: list[Event] = []
    for oid, o in sorted(work.items()):
        old = before[oid]
        if (o.x, o.y) != old:
            events.append(("move", oid, old, (o.x, o.y)))
    return events