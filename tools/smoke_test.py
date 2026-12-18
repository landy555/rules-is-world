"""无头自检：不开窗口，用求解器按键序列在内存里驱动 step() 跑第 1 关。

SDL_VIDEODRIVER=dummy .venv/bin/python -m tools.smoke_test
"""

from __future__ import annotations

import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from engine.history import History
from engine.loader import load_level
from engine.model import DIR_BY_KEY, Outcome
from engine.rules import parse_rules
from engine.turn import step


def main() -> int:
    import pygame  # 只验证渲染层能在 dummy 驱动下初始化

    pygame.init()
    screen = pygame.display.set_mode((15 * 48, 80 + 10 * 48))
    from ui.renderer import Renderer
    from ui.sprites import get_surface

    level = load_level(1)
    history = History(level.state)
    from tools.solver import solve

    res = solve(level)
    assert res.solved, "第 1 关求解失败"
    keys = res.keys
    print(f"Level 01 solver: {res.steps} steps {keys}")

    renderer = Renderer(screen)
    outcome = Outcome.NONE
    for i, k in enumerate(keys, 1):
        s2, outcome, events = step(history.current, DIR_BY_KEY[k], level.width, level.height)
        if s2 != history.current:
            history.push(s2)
        # 渲染一遍，确认表现层在真实状态上不崩
        renderer.draw_board(history.current, level.width, level.height)
        renderer.draw_hud("L01", i, level.hint, sorted(str(r) for r in parse_rules(history.current)))
        for o in history.current:
            get_surface(o[1], o[4], True)
        print(f"  {i:2d} {k} → {outcome.value}  objs={len(history.current)}")

    assert outcome is Outcome.WIN, f"最终结果不是 WIN：{outcome}"
    renderer.draw_overlay(Outcome.WIN, res.steps)

    # 撤销回到开局
    while len(history) > 0:
        history.undo()
    assert history.current == level.state, "撤销未能回到开局"

    pygame.quit()
    print("SMOKE TEST OK: level 01 WIN, undo restores initial state")
    return 0


if __name__ == "__main__":
    sys.exit(main())