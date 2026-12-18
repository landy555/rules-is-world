"""求解器（文档 6.2 / 第 9 节）。第 5 关走 A*，约 16 秒。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from engine.loader import load_all, load_level
from engine.model import DIR_BY_KEY, Outcome
from engine.turn import step
from tests.helpers import make_level
from tools.solver import heuristic, solve

EXPECTED_STEPS = {1: 11, 2: 15, 3: 11, 4: 16, 5: 37, 6: 17}
OUT_DIR = Path(__file__).resolve().parent.parent / "out"


def _replay(level, keys: str) -> Outcome:
    state, outcome = level.state, Outcome.NONE
    for k in keys:
        state, outcome, _ = step(state, DIR_BY_KEY[k], level.width, level.height)
    return outcome


@pytest.fixture(scope="module")
def solutions():
    """六关各求一次，结果同时写进 out/solutions.json（第 9 节要求）。"""
    results = {}
    for lv in load_all():
        results[lv.number] = (lv, solve(lv))
    if not OUT_DIR.exists():
        OUT_DIR.mkdir()
    payload = {
        f"level{n:02d}": {
            "name": lv.name,
            "solved": res.solved,
            "steps": res.steps,
            "keys": res.keys,
            "nodes": res.nodes,
            "seconds": round(res.seconds, 3),
            "algorithm": res.algorithm,
        }
        for n, (lv, res) in results.items()
    }
    (OUT_DIR / "solutions.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return results


def test_all_levels_solved(solutions):
    for n, (lv, res) in solutions.items():
        assert res.solved, f"L{n} 无解"


def test_shortest_steps_match_design(solutions):
    for n, (lv, res) in solutions.items():
        assert res.steps == EXPECTED_STEPS[n], f"L{n} 最短步 {res.steps} ≠ {EXPECTED_STEPS[n]}"


def test_key_sequences_really_win(solutions):
    for n, (lv, res) in solutions.items():
        assert _replay(lv, res.keys) is Outcome.WIN, f"L{n} 回放未 WIN"


def test_solutions_json_written(solutions):
    data = json.loads((OUT_DIR / "solutions.json").read_text(encoding="utf-8"))
    assert set(data) == {f"level{n:02d}" for n in range(1, 7)}
    assert all(v["solved"] for v in data.values())


def test_unsolvable_level_returns_none():
    # BABA 被 STOP 墙围死，且墙字够不到 → 无解
    lv = make_level(
        [
            "BIY..WIS..FIV..",
            "wwww...........",
            "wbw............",
            "wwww.........f.",
            "...............",
        ]
    )
    res = solve(lv, max_nodes=200_000, max_seconds=30)
    assert not res.solved
    assert res.keys is None


def test_solve_is_deterministic():
    lv = load_level(1)
    a, b = solve(lv), solve(lv)
    assert a.keys == b.keys
    assert a.steps == b.steps


def test_heuristic_is_zero_without_win():
    lv = make_level(["BIY.........", "b...........", "............"])
    from engine.rules import compute_props, parse_rules

    assert heuristic(lv.state, compute_props(parse_rules(lv.state))) == 0


def test_astar_matches_bfs_on_small_level():
    lv = load_level(1)
    bfs, astar = solve(lv, algorithm="bfs"), solve(lv, algorithm="astar")
    assert bfs.steps == astar.steps == 11


def test_max_nodes_limit_is_respected():
    lv = load_level(5)
    res = solve(lv, max_nodes=200, max_seconds=5, algorithm="bfs")
    assert not res.solved
    assert not res.exhausted