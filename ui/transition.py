"""关卡过渡场景：进关 / 胜利后下一关前播放约 2 秒的主题动画。

- 纯程序化动画 + Kenney CC0 粒子装饰（缺失自动兜底），零网络依赖。
- 任意键跳过由 main 循环处理；draw(ticks=...) 支持无头逐帧渲染。
"""

from __future__ import annotations

import math

import pygame

from engine.model import Level
from ui.backdrop import (
    draw_clouds,
    grass_surface,
    outlined_text,
    particle_surface,
    sky_surface,
)
from ui.sprites import CELL, get_surface

DURATION_MS = 2000
TITLE_OUTLINE = (30, 26, 38)

# 每关主题物件（关卡核心机制的视觉代表）
THEME_OBJECT = {1: "FLAG", 2: "WALL", 3: "ROCK", 4: "SKULL", 5: "WATER", 6: "BABA"}


class TransitionScene:
    def __init__(self, level: Level, screen: pygame.Surface) -> None:
        self.level = level
        self.screen = screen
        self.start = pygame.time.get_ticks()
        self.f_title = pygame.font.SysFont("arial,helvetica,dejavusans", 52, bold=True)
        self.f_name = pygame.font.SysFont("arial,helvetica,dejavusans", 28, bold=True)
        self.f_small = pygame.font.SysFont("arial,helvetica,dejavusans", 15)

    def elapsed(self, ticks: int | None = None) -> int:
        now = ticks if ticks is not None else pygame.time.get_ticks()
        return now - self.start

    def done(self, ticks: int | None = None) -> bool:
        return self.elapsed(ticks) >= DURATION_MS

    def draw(self, ticks: int | None = None) -> None:
        now = ticks if ticks is not None else pygame.time.get_ticks()
        t = max(0, now - self.start)
        p = min(1.0, t / DURATION_MS)
        w, h = self.screen.get_size()
        cx = w // 2

        self.screen.blit(sky_surface(w, h), (0, 0))
        draw_clouds(self.screen, now)
        # 底部草地条
        gh = max(60, h // 6)
        self.screen.blit(grass_surface(w, gh, CELL), (0, h - gh))

        # 标题弹入：前 350ms 从 0 过冲到 1.12 再回落
        pop = min(1.0, t / 350)
        scale = 1.12 * math.sin(pop * math.pi / 2) if pop < 1 else 1.0 + 0.04 * math.sin(now / 300)
        title = outlined_text(self.f_title, f"LEVEL {self.level.number}", (255, 214, 90), TITLE_OUTLINE, 4)
        if scale != 1.0:
            tw, th = title.get_size()
            title = pygame.transform.smoothscale(title, (max(1, int(tw * scale)), max(1, int(th * scale))))
        self.screen.blit(title, title.get_rect(center=(cx, int(h * 0.24))))

        # 主题物件：放大 3 倍 + 上下浮动 + 光环粒子围绕
        name = THEME_OBJECT.get(self.level.number, "BABA")
        icon_size = CELL * 3
        icon = get_surface(name, False, size=icon_size)
        iy = int(h * 0.52) + round(math.sin(now / 320) * 8)
        # 围绕的星星粒子（半径随进度展开）
        ring_r = int(icon_size * 0.72 + 26 * p)
        star = particle_surface("star_08", 26, (255, 236, 150))
        spark = particle_surface("spark_05", 20, (255, 255, 255))
        for i in range(8):
            ang = now / 900 + i * math.tau / 8
            px = cx + int(ring_r * math.cos(ang))
            py = iy + int(ring_r * 0.6 * math.sin(ang))
            self.screen.blit(star if i % 2 == 0 else spark, (px - 13, py - 13))
        self.screen.blit(icon, icon.get_rect(center=(cx, iy)))

        # 关卡名淡入（250ms 后）
        if t > 250:
            alpha = min(255, int((t - 250) / 300 * 255))
            nm = outlined_text(self.f_name, self.level.name, (255, 255, 255), TITLE_OUTLINE, 2)
            nm.set_alpha(alpha)
            self.screen.blit(nm, nm.get_rect(center=(cx, int(h * 0.76))))

        skip = self.f_small.render("press any key to skip", True, (70, 90, 60))
        self.screen.blit(skip, skip.get_rect(center=(cx, h - 24)))