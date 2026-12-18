"""渲染：只读状态，绝不改状态（文档 7.1）。明亮 Supercell 风主题。"""

from __future__ import annotations

import math

import pygame

from engine.model import Outcome, State
from engine.rules import active_text_ids, compute_props, parse_rules
from ui.backdrop import (
    grass_decor_map,
    grass_surface,
    grass_tuft,
    ground_overlay,
    outlined_text,
)
from ui.sprites import CELL, FLAG_FRAMES, WATER_FRAMES, get_surface

HUD_H = 80
BG = (165, 214, 111)
GRID = (150, 198, 100)
HUD_BG = (250, 247, 236)
HUD_EDGE = (216, 208, 188)
FG = (58, 52, 68)
DIM = (124, 116, 134)
ACCENT = (32, 118, 198)
WIN_COLOR = (34, 148, 82)
LOSE_COLOR = (214, 66, 60)
TITLE_OUTLINE = (30, 26, 38)


def _font(size: int, bold: bool = False) -> pygame.font.Font:
    return pygame.font.SysFont("arial,helvetica,dejavusans", size, bold=bold)


class Renderer:
    def __init__(self, screen: pygame.Surface) -> None:
        self.screen = screen
        self.f_hud = _font(18, bold=True)
        self.f_small = _font(14)
        self.f_big = _font(46, bold=True)

    def draw_board(
        self,
        state: State,
        width: int,
        height: int,
        positions: dict[int, tuple[float, float]] | None = None,
        fading: dict[int, float] | None = None,
        ticks: int | None = None,
        move_t: float | None = None,
        facing: str = "down",
        puffs: list[tuple[float, float, float]] | None = None,
        bubbles: list[tuple[float, float, float]] | None = None,
        level_seed: int = 0,
    ) -> None:
        """positions: id → 插值中的像素格坐标；fading: id → 剩余不透明度 0..1；
        ticks: 毫秒时间戳，驱动待机浮动/旗帜飘扬/水流/草丛风摆/文字抖动；
        move_t: 移动动画进度 0..1，驱动挤压拉伸与踏步帧；
        facing: 被玩家控制（YOU）的 baba 朝向；puffs: (格x, 格y, 进度0..1) 尾气粒子团；
        bubbles: (格x, 格y, 进度0..1) 胜利冒泡；level_seed: 草丛分布种子（同关恒定）。"""
        self.screen.fill(BG)
        self.screen.blit(grass_surface(width * CELL, height * CELL, CELL), (0, HUD_H))

        now = ticks if ticks is not None else 0
        # 墙邻居掩码：只用逻辑格坐标，且只统计 WALL 物件（文字块不算）
        wall_cells = {(o[2], o[3]) for o in state if o[1] == "WALL" and not o[4]}
        # 靠墙/围合区域深色花纹地面（静态几何缓存）
        self.screen.blit(
            ground_overlay(width, height, frozenset(wall_cells), CELL), (0, HUD_H)
        )
        # 空地草丛装饰：确定性连片分布 + 两帧风摆（画在物件之下）
        occupied = frozenset((o[2], o[3]) for o in state)
        decor = grass_decor_map(width, height, occupied, level_seed)
        for (gx, gy), (kind, variant) in decor.items():
            frame = ((now // 420) + (gx * 3 + gy * 5 + variant) // 2) % 2
            self.screen.blit(grass_tuft(kind, frame, CELL), (gx * CELL, HUD_H + gy * CELL))

        # 尾气画在草地之上、物件之下
        if puffs:
            self._draw_puffs(puffs)

        active = active_text_ids(state)
        props = compute_props(parse_rules(state))
        you_ids = {o[0] for o in state if not o[4] and "YOU" in props.get(o[1], ())}
        walk = 1 if move_t is not None and 0.25 <= move_t < 0.75 else 0
        # 先画物件再画文字，文字始终可见
        for o in sorted(state, key=lambda o: (o[4], o[0])):
            oid, name, x, y, is_text = o
            moving = positions is not None and oid in positions
            px, py = positions.get(oid, (float(x), float(y))) if positions else (x, y)
            sx = round(px * CELL)
            sy = HUD_H + round(py * CELL)

            # 软阴影：物件脚下的半透明椭圆（亮草地上用深绿而非纯黑）；整片墙不画
            if not is_text and name != "WALL":
                shadow = pygame.Surface((CELL, CELL), pygame.SRCALPHA)
                pygame.draw.ellipse(shadow, (56, 92, 40, 80), (12, CELL - 13, CELL - 24, 10))
                self.screen.blit(shadow, (sx, sy))

            # 待机浮动（wobble）：只有静止的非墙物件上下漂（墙浮动会裂开接缝）
            if not is_text and not moving and name != "WALL":
                sy += round(math.sin(now / 380 + (px + py) * 1.7) * 2)

            if name == "WALL" and not is_text:
                mask = (
                    (1 if (x, y - 1) in wall_cells else 0)
                    | (2 if (x, y + 1) in wall_cells else 0)
                    | (4 if (x - 1, y) in wall_cells else 0)
                    | (8 if (x + 1, y) in wall_cells else 0)
                )
                surf = get_surface(name, is_text, oid in active, mask=mask)
            elif name == "BABA" and not is_text and oid in you_ids:
                surf = get_surface(name, is_text, oid in active, facing=facing, walk=walk if moving else 0)
            elif name == "FLAG" and not is_text:
                # 持续飘扬：按时间取 4 帧循环，格间相位错开
                wave = (now // 160 + x * 2 + y) % FLAG_FRAMES
                surf = get_surface(name, is_text, oid in active, wave=wave)
            elif name == "WATER" and not is_text:
                wave = (now // 220 + x + y * 2) % WATER_FRAMES
                surf = get_surface(name, is_text, oid in active, wave=wave)
            else:
                surf = get_surface(name, is_text, oid in active)
            alpha = fading.get(oid, 1.0) if fading else 1.0
            if alpha < 1.0:
                surf = surf.copy()
                surf.set_alpha(int(255 * max(0.0, alpha)))

            # 文字块轻微抖动：±1px 位移，相位按格子错开（只影响绘制位置）
            if is_text:
                sx += round(math.sin(now / 260 + (x * 2.1 + y * 1.3)))
                sy += round(math.sin(now / 310 + (x * 1.7 + y * 2.3)))

            # 移动时挤压拉伸（squash & stretch），底部锚定
            if moving and move_t is not None:
                k = math.sin(min(1.0, max(0.0, move_t)) * math.pi)
                w = round(CELL * (1 + 0.16 * k))
                h = round(CELL * (1 - 0.14 * k))
                surf = pygame.transform.smoothscale(surf, (w, h))
                self.screen.blit(surf, (sx + (CELL - w) // 2, sy + CELL - h))
            else:
                self.screen.blit(surf, (sx, sy))

        # 胜利冒泡画在物件之上（结算覆盖层之下，但云未盖满时清晰可见）
        if bubbles:
            self._draw_bubbles(bubbles)

    def draw_bubbles(self, bubbles: list[tuple[float, float, float]]) -> None:
        """公开入口：结算层/云层之上再画一次冒泡（PlayScene.draw 在 draw_overlay 后调用）。"""
        self._draw_bubbles(bubbles)

    def _draw_bubbles(self, bubbles: list[tuple[float, float, float]]) -> None:
        """胜利冒泡：一圈泡泡从旗帜位置向上炸开、扩散、淡出（确定性布局）。"""
        for px, py, t in bubbles:
            t = min(1.0, max(0.0, t))
            alpha = int(255 * (1.0 - t) ** 0.6)
            if alpha <= 0:
                continue
            cx = px * CELL + CELL / 2
            cy = HUD_H + py * CELL + CELL / 2
            layer = pygame.Surface((CELL * 3, CELL * 3), pygame.SRCALPHA)
            c = CELL * 1.5
            for i in range(12):
                ang = i * math.tau / 12 + 0.3
                dist = 24 + 58 * t
                bx = c + math.cos(ang) * dist
                by = c + math.sin(ang) * dist * 0.7 - 46 * t   # 整体向上飘
                r = (13 - (i % 3) * 2.6) * (0.9 + 0.45 * t)
                # 泡泡：粗白描边圆 + 奶白半透明填充（亮绿底上要一眼看出）+ 高光点
                pygame.draw.circle(layer, (255, 255, 255, alpha), (round(bx), round(by)), max(1, round(r)), 3)
                pygame.draw.circle(layer, (250, 253, 255, int(alpha * 0.82)), (round(bx), round(by)), max(1, round(r)))
                pygame.draw.circle(layer, (200, 235, 255, int(alpha * 0.9)),
                                   (round(bx + r * 0.18), round(by + r * 0.22)), max(1, round(r * 0.55)))
                pygame.draw.circle(layer, (255, 255, 255, alpha),
                                   (round(bx - r * 0.35), round(by - r * 0.35)), max(1, round(r * 0.26)))
            self.screen.blit(layer, (round(cx - c), round(cy - c)))

    def _draw_puffs(self, puffs: list[tuple[float, float, float]]) -> None:
        """尾气：每团 5 个浅色圆泡，随进度向外扩散、上浮、淡出（确定性布局，无随机）。"""
        for px, py, t in puffs:
            t = min(1.0, max(0.0, t))
            alpha = int(230 * (1.0 - t) ** 0.8)
            if alpha <= 0:
                continue
            cx = px * CELL + CELL / 2
            cy = HUD_H + py * CELL + CELL * 0.70  # 脚底高度
            layer = pygame.Surface((CELL * 2, CELL * 2), pygame.SRCALPHA)
            for i in range(5):
                ang = i * math.tau / 5 + 0.5
                dist = 5 + 24 * t
                bx = CELL + math.cos(ang) * dist
                by = CELL + math.sin(ang) * dist * 0.55 - 16 * t
                r = (8 - (i % 2) * 1.5) * (0.85 + 0.55 * t)
                pygame.draw.circle(layer, (252, 250, 240, alpha), (round(bx), round(by)), max(1, round(r)))
            self.screen.blit(layer, (round(cx - CELL), round(cy - CELL)))

    def draw_hud(self, title: str, steps: int, hint: str, rules: list[str]) -> None:
        """浅色圆角卡片 HUD：深色文字 + 规则胶囊。"""
        w = self.screen.get_width()
        pygame.draw.rect(self.screen, HUD_BG, (0, 0, w, HUD_H - 4))
        pygame.draw.line(self.screen, HUD_EDGE, (0, HUD_H - 5), (w, HUD_H - 5), 3)
        left = self.f_hud.render(f"{title}   Steps: {steps}", True, FG)
        self.screen.blit(left, (12, 8))
        keys = self.f_small.render("Arrows/WASD move   Z undo   R reset   H hint   Esc levels", True, DIM)
        self.screen.blit(keys, (12, 32))
        # 规则胶囊：浅蓝底圆角 + 深蓝字
        rule_text = " | ".join(rules) if rules else "(no rules)"
        rs = self.f_small.render(rule_text, True, ACCENT)
        chip = pygame.Rect(10, 52, rs.get_width() + 16, 22)
        pygame.draw.rect(self.screen, (222, 238, 252), chip, border_radius=11)
        pygame.draw.rect(self.screen, (176, 208, 236), chip, 2, border_radius=11)
        self.screen.blit(rs, (chip.x + 8, chip.y + 3))
        if hint:
            hs = self.f_small.render(hint, True, DIM)
            self.screen.blit(hs, (w - hs.get_width() - 12, 12))

    def draw_overlay(self, outcome: Outcome, best: int | None = None, alpha: float = 1.0) -> None:
        """结算覆盖层。alpha ∈ 0..1：结束盖云动画期间文字随云浮现。"""
        a = min(1.0, max(0.0, alpha))
        if a <= 0.0:
            return
        veil = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)
        veil.fill((30, 46, 24, int(140 * a)))
        self.screen.blit(veil, (0, 0))
        if outcome is Outcome.WIN:
            title, color = "YOU WIN!", (120, 235, 140)
            sub = "Enter: next level    R: replay    Esc: level select"
            if best is not None:
                sub = f"Par: {best} steps    " + sub
        else:
            title, color = "DEFEATED", (255, 140, 130)
            sub = "Z: undo    R: reset    Esc: level select"
        t = outlined_text(self.f_big, title, color, TITLE_OUTLINE, 3)
        s = self.f_small.render(sub, True, (245, 248, 240))
        if a < 1.0:
            t.set_alpha(int(255 * a))
            s.set_alpha(int(255 * a))
        cx = self.screen.get_width() // 2
        cy = self.screen.get_height() // 2
        self.screen.blit(t, t.get_rect(center=(cx, cy - 20)))
        self.screen.blit(s, s.get_rect(center=(cx, cy + 28)))

    def draw_center_text(self, lines: list[tuple[str, tuple[int, int, int], int]]) -> None:
        self.screen.fill(BG)
        cy = self.screen.get_height() // 2 - len(lines) * 20
        for text, color, size in lines:
            font = self.f_big if size >= 40 else (self.f_hud if size >= 24 else self.f_small)
            surf = font.render(text, True, color)
            self.screen.blit(surf, surf.get_rect(center=(self.screen.get_width() // 2, cy)))
            cy += size + 14