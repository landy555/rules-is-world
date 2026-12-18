"""规则解析：把地图上的文字句子变成世界法则（文档 5.2–5.3）。"""

from __future__ import annotations

from typing import NamedTuple

from .model import Object, State
from .vocab import NOUNS, PROPERTIES


class Rule(NamedTuple):
    subjects: frozenset[str]
    predicates: frozenset[str]

    def __str__(self) -> str:
        subj = " AND ".join(sorted(self.subjects))
        pred = " AND ".join(sorted(self.predicates))
        return f"{subj} IS {pred}"


def text_map(state: State) -> dict[tuple[int, int], str]:
    """文字格 → 词。同格多个文字时取 id 最大的（后加载者覆盖）。"""
    texts: dict[tuple[int, int], str] = {}
    for o in state:
        if o[4]:
            texts[(o[2], o[3])] = o[1]
    return texts


def _scan_sentence(
    texts: dict[tuple[int, int], str], x: int, y: int, dx: int, dy: int
) -> tuple[Rule, int] | None:
    """从名词格 (x,y) 沿 (dx,dy) 读一句话。

    返回 (规则, 句子占用的格子数)；占用格子数供表现层高亮用。
    """
    cells: list[tuple[int, int]] = []
    while (x, y) in texts:  # 1. 读出连续的文字格子，遇空格即断句
        cells.append((x, y))
        x += dx
        y += dy
    tokens = [texts[c] for c in cells]

    i = 1  # tokens[0] 是起点名词
    subjects = {tokens[0]}
    while i + 1 < len(tokens) and tokens[i] == "AND" and tokens[i + 1] in NOUNS:
        subjects.add(tokens[i + 1])
        i += 2

    if i >= len(tokens) or tokens[i] != "IS":
        return None
    i += 1

    preds: list[str] = []
    used = i
    while i < len(tokens):
        if tokens[i] not in PROPERTIES:  # 名词出现在谓语位置 → 忽略（附录 C-3）
            break
        preds.append(tokens[i])
        i += 1
        used = i
        if i < len(tokens) and tokens[i] == "AND":
            i += 1
            used = i
        else:
            break

    if not preds:
        return None
    return Rule(frozenset(subjects), frozenset(preds)), used


def _noun_cells(texts: dict[tuple[int, int], str]):
    for (x, y), name in texts.items():
        if name in NOUNS:
            yield x, y


def parse_rules(state: State) -> frozenset[Rule]:
    texts = text_map(state)
    rules: set[Rule] = set()
    for x, y in _noun_cells(texts):
        for dx, dy in ((1, 0), (0, 1)):  # 只认从左到右、从上到下
            scanned = _scan_sentence(texts, x, y, dx, dy)
            if scanned is not None:
                rules.add(scanned[0])
    return frozenset(rules)


def active_text_ids(state: State) -> set[int]:
    """参与至少一条成立规则的文字块 id（表现层用来高亮）。"""
    texts = text_map(state)
    by_cell = {c: o for o in state if o[4] for c in [(o[2], o[3])]}
    active: set[int] = set()
    for x, y in _noun_cells(texts):
        for dx, dy in ((1, 0), (0, 1)):
            scanned = _scan_sentence(texts, x, y, dx, dy)
            if scanned is None:
                continue
            for k in range(scanned[1]):
                cell = (x + dx * k, y + dy * k)
                if cell in by_cell:
                    active.add(by_cell[cell][0])
    return active


def compute_props(rules: frozenset[Rule]) -> dict[str, frozenset[str]]:
    props: dict[str, set[str]] = {}
    for rule in rules:
        for noun in rule.subjects:
            props.setdefault(noun, set()).update(rule.predicates)
    return {noun: frozenset(ps) for noun, ps in props.items()}


def has_prop(obj: Object, prop: str, props: dict[str, frozenset[str]]) -> bool:
    return prop in props.get(obj[1], ())


def is_push(obj: Object, props: dict[str, frozenset[str]]) -> bool:
    """文字永远 PUSH。"""
    return obj[4] or "PUSH" in props.get(obj[1], ())


def is_stop(obj: Object, props: dict[str, frozenset[str]]) -> bool:
    """PUSH 优先于 STOP（附录 C-1）。"""
    return not is_push(obj, props) and "STOP" in props.get(obj[1], ())