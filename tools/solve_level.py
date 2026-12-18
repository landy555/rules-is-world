"""命令行求解器：python -m tools.solve_level 3 / all。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from engine.loader import load_all, load_level
from engine.model import DIR_BY_KEY, Outcome
from engine.turn import step
from tools.solver import SolveResult, solve

OUT_DIR = Path(__file__).resolve().parent.parent / "out"


def replay(level, keys: str) -> Outcome:
    """按键序列回放，确认求解器给的解在真实引擎里也能赢。"""
    state = level.state
    outcome = Outcome.NONE
    for k in keys:
        state, outcome, _ = step(state, DIR_BY_KEY[k], level.width, level.height)
    return outcome


def run(numbers: list[int], algorithm: str = "auto", write_json: bool = True) -> int:
    levels = {lv.number: lv for lv in load_all()}
    report: dict[str, dict] = {}
    failed = 0
    for n in numbers:
        lv = levels[n]
        res: SolveResult = solve(lv, algorithm=algorithm)
        tag = f"Level {n:02d} {lv.name} {lv.width}x{lv.height}"
        if res.solved:
            assert replay(lv, res.keys) is Outcome.WIN, f"L{n} 回放未 WIN"
            print(
                f"{tag} → SOLVED in {res.steps} steps: {res.keys}"
                f"  [{res.algorithm} {res.nodes} nodes {res.seconds:.2f}s]"
            )
        else:
            failed += 1
            why = "UNSOLVABLE (exhausted)" if res.exhausted else "LIMIT REACHED"
            print(f"{tag} → {why}  [{res.algorithm} {res.nodes} nodes {res.seconds:.2f}s]")
        report[f"level{n:02d}"] = {
            "name": lv.name,
            "solved": res.solved,
            "steps": res.steps,
            "keys": res.keys,
            "nodes": res.nodes,
            "seconds": round(res.seconds, 3),
            "algorithm": res.algorithm,
        }

    if write_json:
        if not OUT_DIR.exists():
            OUT_DIR.mkdir(parents=True)
        path = OUT_DIR / "solutions.json"
        existing = {}
        if path.exists():
            existing = json.loads(path.read_text(encoding="utf-8"))
        existing.update(report)
        path.write_text(json.dumps(existing, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"→ {path}")
    return failed


def main(argv: list[str]) -> int:
    args = [a for a in argv if not a.startswith("--")]
    algorithm = "astar" if "--astar" in argv else ("bfs" if "--bfs" in argv else "auto")
    if not args:
        print("用法: python -m tools.solve_level <1-6|all> [--bfs|--astar]")
        return 2
    numbers = list(range(1, 7)) if args[0] == "all" else [int(a) for a in args]
    return 1 if run(numbers, algorithm) else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))