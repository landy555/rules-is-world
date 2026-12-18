"""回合结算（文档 5.1、5.5、5.6）。step() 是引擎唯一的对外入口。"""

from __future__ import annotations

from .model import Dir, Event, Object, Outcome, State, sort_state
from .movement import make_work, move_events, try_move, you_order
from .rules import compute_props, parse_rules

Props = dict[str, frozenset[str]]


def _cell_groups(state: State) -> dict[tuple[int, int], list[Object]]:
    groups: dict[tuple[int, int], list[Object]] = {}
    for o in state:
        groups.setdefault((o[2], o[3]), []).append(o)
    return groups


def resolve_interactions(state: State, props: Props) -> tuple[State, list[Event]]:
    """固定顺序：SINK → DEFEAT（HOT/MELT 预留，v1 不实现）。"""
    events: list[Event] = []
    doomed: set[int] = set()

    # 1. SINK：格内有 SINK 物件且物件数 ≥ 2 → 全格销毁（文字一起消失，附录 C-10）
    for cell, objs in _cell_groups(state).items():
        if len(objs) >= 2 and any("SINK" in props.get(o[1], ()) for o in objs):
            doomed.update(o[0] for o in objs)

    survivors = tuple(o for o in state if o[0] not in doomed)
    for o in state:
        if o[0] in doomed:
            events.append(("destroy", o[0], o[1], o[2], o[3]))

    # 2. DEFEAT：格内有 DEFEAT 物件 → 销毁格内所有 YOU 物件
    defeated: set[int] = set()
    for cell, objs in _cell_groups(survivors).items():
        if any(not o[4] and "DEFEAT" in props.get(o[1], ()) for o in objs):
            defeated.update(
                o[0] for o in objs if not o[4] and "YOU" in props.get(o[1], ())
            )

    if defeated:
        for o in survivors:
            if o[0] in defeated:
                events.append(("destroy", o[0], o[1], o[2], o[3]))
        survivors = tuple(o for o in survivors if o[0] not in defeated)

    return survivors, events


def judge(state: State, props: Props) -> Outcome:
    """WIN 先于 LOSE（附录 C）。"""
    for cell, objs in _cell_groups(state).items():
        has_you = any(not o[4] and "YOU" in props.get(o[1], ()) for o in objs)
        has_win = any(not o[4] and "WIN" in props.get(o[1], ()) for o in objs)
        if has_you and has_win:
            return Outcome.WIN

    has_you_object = any(not o[4] and "YOU" in props.get(o[1], ()) for o in state)
    if not has_you_object:
        return Outcome.LOSE
    return Outcome.NONE


def step(state: State, d: Dir, width: int, height: int) -> tuple[State, Outcome, list[Event]]:
    # 1–2. 用「移动前」的规则决定这一步谁是 YOU
    props = compute_props(parse_rules(state))

    work = make_work(state)
    before = {oid: (o.x, o.y) for oid, o in work.items()}
    yous = [o for o in work.values() if not o.is_text and "YOU" in props.get(o.name, ())]

    # 3–5. 按方向相关顺序连锁推动；moved 全局共享，本回合动过的不再重复推
    moved: set[int] = set()
    for o in you_order(yous, d):
        try_move(work, o, d, props, width, height, moved)

    state2 = sort_state(o.freeze() for o in work.values())
    events = move_events(before, work)

    # 7. 文字动了，规则可能变了 → 重算
    props = compute_props(parse_rules(state2))

    # 8–9. 结算 + 判胜负
    state3, destroy_events = resolve_interactions(state2, props)
    events.extend(destroy_events)
    outcome = judge(state3, props)
    if outcome is Outcome.WIN:
        events.append(("win",))
    elif outcome is Outcome.LOSE:
        events.append(("lose",))
    return state3, outcome, events