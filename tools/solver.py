"""BFS 求解器（文档 6.2）。复用引擎 step()，验证的就是真实游戏逻辑。

超过 max_nodes 时自动升级 A*（曼哈顿启发式，可采纳 → 仍是精确最短解）。
"""

from __future__ import annotations

import heapq
import time
from collections import deque
from dataclasses import dataclass, field

from engine.model import DIRS, Level, Outcome, State, state_key
from engine.rules import compute_props, parse_rules
from engine.turn import step


@dataclass
class SolveResult:
    keys: str | None
    nodes: int
    seconds: float
    algorithm: str
    exhausted: bool = False  # 搜索空间穷尽仍无解（区别于超限）

    @property
    def solved(self) -> bool:
        return self.keys is not None

    @property
    def steps(self) -> int:
        return len(self.keys) if self.keys is not None else -1


def heuristic(state: State, props: dict[str, frozenset[str]]) -> int:
    """任意 YOU 物件到任意 WIN 物件的最小曼哈顿距离。"""
    yous = [(o[2], o[3]) for o in state if not o[4] and "YOU" in props.get(o[1], ())]
    wins = [(o[2], o[3]) for o in state if not o[4] and "WIN" in props.get(o[1], ())]
    if not yous or not wins:
        return 0
    return min(abs(ax - bx) + abs(ay - by) for ax, ay in yous for bx, by in wins)


def _bfs(level: Level, max_nodes: int, deadline: float) -> SolveResult:
    start = level.state
    w, h = level.width, level.height
    seen = {state_key(start)}
    queue: deque[tuple[State, str]] = deque([(start, "")])
    t0 = time.perf_counter()
    while queue:
        if len(seen) >= max_nodes or time.perf_counter() > deadline:
            return SolveResult(None, len(seen), time.perf_counter() - t0, "bfs")
        s, path = queue.popleft()
        for d in DIRS:
            s2, outcome, _ = step(s, d, w, h)
            if outcome is Outcome.WIN:
                return SolveResult(path + d.key, len(seen), time.perf_counter() - t0, "bfs")
            if outcome is Outcome.LOSE or s2 == s or state_key(s2) in seen:
                continue
            seen.add(state_key(s2))
            queue.append((s2, path + d.key))
    return SolveResult(None, len(seen), time.perf_counter() - t0, "bfs", exhausted=True)


def _astar(level: Level, max_nodes: int, deadline: float) -> SolveResult:
    start = level.state
    w, h = level.width, level.height
    t0 = time.perf_counter()
    best: dict[tuple, int] = {state_key(start): 0}
    counter = 0
    heap: list[tuple[int, int, int, State, str]] = [
        (heuristic(start, compute_props(parse_rules(start))), 0, counter, start, "")
    ]
    expanded = 0
    while heap:
        if expanded >= max_nodes or time.perf_counter() > deadline:
            return SolveResult(None, expanded, time.perf_counter() - t0, "astar")
        f, g, _, s, path = heapq.heappop(heap)
        if best.get(state_key(s), 1 << 30) < g:
            continue
        expanded += 1
        for d in DIRS:
            s2, outcome, _ = step(s, d, w, h)
            if outcome is Outcome.WIN:
                return SolveResult(path + d.key, expanded, time.perf_counter() - t0, "astar")
            if outcome is Outcome.LOSE or s2 == s:
                continue
            k = state_key(s2)
            ng = g + 1
            if best.get(k, 1 << 30) <= ng:
                continue
            best[k] = ng
            counter += 1
            hh = heuristic(s2, compute_props(parse_rules(s2)))
            heapq.heappush(heap, (ng + hh, ng, counter, s2, path + d.key))
    return SolveResult(None, expanded, time.perf_counter() - t0, "astar", exhausted=True)


def solve(
    level: Level,
    max_nodes: int = 300_000,
    max_seconds: float = 60.0,
    algorithm: str = "auto",
) -> SolveResult:
    """algorithm: auto（BFS 超限自动升 A*）/ bfs / astar。"""
    deadline = time.perf_counter() + max_seconds
    if algorithm == "astar":
        return _astar(level, max_nodes, deadline)
    result = _bfs(level, max_nodes, deadline)
    if algorithm == "bfs" or result.solved or result.exhausted:
        return result
    # BFS 超限 → 升级 A*，给独立的 max_seconds 预算（BFS 已耗尽的时间不重复计）
    upgraded = _astar(level, max_nodes, time.perf_counter() + max_seconds)
    upgraded.nodes += result.nodes
    upgraded.seconds += result.seconds
    upgraded.algorithm = "bfs+astar"
    return upgraded