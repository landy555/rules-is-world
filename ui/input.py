"""键盘输入：方向键 / WASD、长按连走（首次 180ms，之后每 90ms）。"""

from __future__ import annotations

import pygame

from engine.model import DIR_BY_KEY, Dir

KEY_TO_DIR: dict[int, Dir] = {
    pygame.K_UP: DIR_BY_KEY["W"],
    pygame.K_w: DIR_BY_KEY["W"],
    pygame.K_DOWN: DIR_BY_KEY["S"],
    pygame.K_s: DIR_BY_KEY["S"],
    pygame.K_LEFT: DIR_BY_KEY["A"],
    pygame.K_a: DIR_BY_KEY["A"],
    pygame.K_RIGHT: DIR_BY_KEY["D"],
    pygame.K_d: DIR_BY_KEY["D"],
}

FIRST_DELAY_MS = 180
REPEAT_MS = 90


class Keyboard:
    """逻辑先行、动画追赶：动画期间也接受输入。"""

    def __init__(self) -> None:
        self.held: Dir | None = None
        self.next_at: int = 0

    def poll(self) -> list[str]:
        """返回本帧的动作列表：方向键 'W/A/S/D' 或 'undo'/'reset'/'back'/'hint'/'enter'/'1'..'6'/'any'。"""
        actions: list[str] = []
        now = pygame.time.get_ticks()
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                actions.append("quit")
            elif ev.type == pygame.KEYDOWN:
                if ev.key in KEY_TO_DIR:
                    d = KEY_TO_DIR[ev.key]
                    self.held = d
                    self.next_at = now + FIRST_DELAY_MS
                    actions.append(d.key)
                elif ev.key == pygame.K_z:
                    actions.append("undo")
                elif ev.key == pygame.K_r:
                    actions.append("reset")
                elif ev.key == pygame.K_ESCAPE:
                    actions.append("back")
                elif ev.key == pygame.K_h:
                    actions.append("hint")
                elif ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    actions.append("enter")
                elif pygame.K_1 <= ev.key <= pygame.K_6:
                    actions.append(chr(ev.key))
                else:
                    actions.append("any")  # 过渡动画等场景用：任意其它键
            elif ev.type == pygame.KEYUP and ev.key in KEY_TO_DIR:
                if self.held is KEY_TO_DIR[ev.key]:
                    self.held = None

        if self.held is not None and now >= self.next_at:
            actions.append(self.held.key)
            self.next_at = now + REPEAT_MS
        return actions