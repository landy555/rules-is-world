"""入口：python main.py。"""

from __future__ import annotations

import sys

import pygame

from engine.loader import load_all
from engine.model import Level, Outcome
from ui.input import Keyboard
from ui.renderer import HUD_H, Renderer
from ui.scenes import (
    LevelSelectScene,
    PlayScene,
    load_pars,
    load_progress,
    save_progress,
)
from ui.sprites import CELL
from ui.transition import TransitionScene


def main() -> int:
    pygame.init()
    pygame.display.set_caption("Rules Are The World")
    levels = load_all()
    by_number = {lv.number: lv for lv in levels}
    cleared = load_progress()
    pars = load_pars()

    screen = pygame.display.set_mode((17 * CELL, HUD_H + 11 * CELL), pygame.RESIZABLE)
    renderer = Renderer(screen)
    keyboard = Keyboard()
    clock = pygame.time.Clock()

    select = LevelSelectScene(levels, renderer, cleared, pars)
    play: PlayScene | None = None
    transition: TransitionScene | None = None
    pending: Level | None = None  # 过渡播完后进入的关卡

    def start_level(n: int) -> None:
        nonlocal transition, pending
        if n in by_number:
            pending = by_number[n]
            transition = TransitionScene(pending, screen)

    running = True
    while running:
        for action in keyboard.poll():
            if action == "quit":
                running = False
            elif transition is not None:
                # 过渡中：任意键跳过（含方向/数字/Esc）
                transition = None
            elif play is None:
                if action in "123456":
                    start_level(int(action))
                elif action == "back":
                    running = False
            else:
                if action in "WASD":
                    play.do_move(action)
                    if play.outcome is Outcome.WIN and play.level.number not in cleared:
                        cleared.add(play.level.number)
                        save_progress(cleared)
                elif action == "undo":
                    play.undo()
                elif action == "reset":
                    play.reset()
                elif action == "hint":
                    play.hint()
                elif action == "back":
                    play = None
                elif action == "enter" and play.outcome is Outcome.WIN:
                    nxt = play.level.number + 1
                    if nxt in by_number:
                        start_level(nxt)
                    else:
                        play = None
                elif action in "123456":
                    start_level(int(action))

        if transition is not None and transition.done():
            play = PlayScene(pending, renderer, pars.get(pending.number))
            transition = None
            pending = None

        if transition is not None:
            want = (transition.level.width * CELL, HUD_H + transition.level.height * CELL)
            if screen.get_size() != want:
                screen = pygame.display.set_mode(want, pygame.RESIZABLE)
                renderer.screen = screen
                transition.screen = screen
            transition.draw()
        elif play is None:
            if screen.get_size() != (17 * CELL, HUD_H + 11 * CELL):
                screen = pygame.display.set_mode((17 * CELL, HUD_H + 11 * CELL), pygame.RESIZABLE)
                renderer.screen = screen
                select.renderer.screen = screen
            select.draw()
        else:
            want = (play.level.width * CELL, HUD_H + play.level.height * CELL)
            if screen.get_size() != want:
                screen = pygame.display.set_mode(want, pygame.RESIZABLE)
                renderer.screen = screen
            play.draw()

        pygame.display.flip()
        clock.tick(60)

    pygame.quit()
    return 0


if __name__ == "__main__":
    sys.exit(main())