"""GIF 录制：回放 solutions.json 的按键序列抓帧（文档 7.4）。

.venv/bin/python -m tools.record_gif 3 out/level03.gif
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import imageio.v2 as imageio
import pygame

from engine.loader import load_level
from engine.model import DIR_BY_KEY, Outcome
from engine.rules import compute_props, parse_rules
from engine.turn import step
from ui.backdrop import draw_cloud_cover
from ui.renderer import HUD_H, Renderer
from ui.sprites import CELL

BUBBLE_MS = 800
CLOUD_OPEN_MS = 800
CLOUD_CLOSE_MS = 600
FRAME_MS = 100  # fps=10，每帧 100ms

ROOT = Path(__file__).resolve().parent.parent
SOLUTIONS = ROOT / "out" / "solutions.json"


def keys_for(number: int, override: str | None) -> str:
    if override:
        return override
    data = json.loads(SOLUTIONS.read_text(encoding="utf-8"))
    entry = data[f"level{number:02d}"]
    assert entry["solved"], f"L{number} 无解，先跑 solve_level"
    return entry["keys"]


def capture(number: int, dest: Path, keys: str | None = None, fps: int = 10) -> None:
    level = load_level(number)
    seq = keys_for(number, keys)
    pygame.init()
    screen = pygame.display.set_mode((level.width * CELL, HUD_H + level.height * CELL))
    renderer = Renderer(screen)
    state = level.state
    frames = []
    facing = "down"
    key_facing = {"W": "up", "S": "down", "A": "left", "D": "right"}
    puffs: list[list[float]] = []  # [格x, 格y, 进度0..1]，纯表现层
    bubbles: list[list[float]] = []  # [格x, 格y, 进度0..1]，胜利冒泡
    end_frame: int | None = None     # 胜负出现的帧号（驱动结束盖云）

    def grab(n: int, outcome: Outcome, move_t: float | None = None,
             positions: dict[int, tuple[float, float]] | None = None) -> None:
        live = [(x, y, min(1.0, p)) for x, y, p in puffs if p < 1.0]
        live_b = [(x, y, min(1.0, p)) for x, y, p in bubbles if p < 1.0]
        ticks = n * FRAME_MS
        renderer.draw_board(state, level.width, level.height, positions, ticks=ticks,
                            move_t=move_t, facing=facing, puffs=live or None,
                            level_seed=number)
        # 渲染完再推进粒子进度：尾气约 3 帧淡出、冒泡约 8 帧（800ms）
        for item in puffs:
            item[2] += 0.34
        puffs[:] = [it for it in puffs if it[2] < 1.0]
        for item in bubbles:
            item[2] += FRAME_MS / BUBBLE_MS
        bubbles[:] = [it for it in bubbles if it[2] < 1.0]
        renderer.draw_hud(
            f"L{number:02d} {level.name}", n, level.hint,
            sorted(str(r) for r in parse_rules(state)),
        )
        if outcome is not Outcome.NONE:
            # 结束盖云：延迟 550ms 再涌云（先让冒泡在清晰画面上炸开），文字随云浮现
            delay_ms = 550
            close_p = (min(1.0, max(0.0, ((n - end_frame) * FRAME_MS - delay_ms) / CLOUD_CLOSE_MS))
                       if end_frame is not None else 1.0)
            renderer.draw_overlay(outcome, len(seq), alpha=max(0.0, (close_p - 0.55) / 0.45))
            draw_cloud_cover(screen, 1.0 - close_p, opening=False, top=HUD_H, ticks=ticks)
            # 冒泡画在覆盖层/云层之上（与 PlayScene 一致）
            if live_b:
                renderer.draw_bubbles(live_b)
        # 开场拨云：前 800ms 云层散开
        open_p = n * FRAME_MS / CLOUD_OPEN_MS
        if open_p < 1.0:
            draw_cloud_cover(screen, open_p, opening=True, top=HUD_H, ticks=ticks)
        arr = pygame.surfarray.array3d(screen).swapaxes(0, 1)
        frames.append(arr)  # 原分辨率；GIF 体积与文字可读性之间取后者

    grab(0, Outcome.NONE)
    outcome = Outcome.NONE
    for i, k in enumerate(seq, 1):
        prev = state
        state, outcome, events = step(state, DIR_BY_KEY[k], level.width, level.height)
        props = compute_props(parse_rules(prev))
        you_ids = {o[0] for o in prev if not o[4] and "YOU" in props.get(o[1], ())}
        moved = any(e[0] == "move" and e[1] in you_ids and e[2] != e[3] for e in events)
        if moved:
            facing = key_facing[k]
            # 离开的格子留尾气（与 PlayScene 同逻辑：仅玩家实际位移时生成）
            for e in events:
                if e[0] == "move" and e[1] in you_ids and e[2] != e[3]:
                    puffs.append([float(e[2][0]), float(e[2][1]), 0.0])
        # 起步帧：半程插值 + 踏步姿态；到位帧：静止
        mid = {e[1]: ((e[2][0] + e[3][0]) / 2, (e[2][1] + e[3][1]) / 2)
               for e in events if e[0] == "move"}
        grab(i, Outcome.NONE, move_t=0.5 if mid else None, positions=mid or None)
        if outcome is not Outcome.NONE and end_frame is None:
            end_frame = i
            if outcome is Outcome.WIN:
                flag = next((o for o in state if o[1] == "FLAG" and not o[4]), None)
                if flag is not None:
                    bubbles.append([float(flag[2]), float(flag[3]), 0.0])
        grab(i, outcome)
    for _ in range(fps):  # 结尾停一秒
        grab(len(seq), outcome)

    if not dest.parent.exists():
        dest.parent.mkdir(parents=True)
    imageio.mimsave(str(dest), frames, fps=fps, loop=0)
    size_mb = dest.stat().st_size / 1e6
    print(f"{dest}  {len(frames)} frames  {size_mb:.2f} MB  outcome={outcome.value}")


def main(argv: list[str]) -> int:
    args = [a for a in argv if not a.startswith("--")]
    override = None
    for a in argv:
        if a.startswith("--keys"):
            override = a.split("=", 1)[1] if "=" in a else argv[argv.index(a) + 1]
    if not args:
        print("用法: python -m tools.record_gif <1-6|all> [dest.gif] [--keys=SSDD]")
        return 2
    targets = list(range(1, 7)) if args[0] == "all" else [int(args[0])]
    for n in targets:
        dest = Path(args[1]) if len(args) > 1 and len(targets) == 1 else ROOT / "out" / f"level{n:02d}.gif"
        capture(n, dest, override if len(targets) == 1 else None)
    pygame.quit()  # 反复 init/quit 在 dummy 驱动下会崩，全部录完只 quit 一次
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))