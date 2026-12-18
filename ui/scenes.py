"""场景：选关 / 游戏 / 胜负结算（文档 7.3）。"""

from __future__ import annotations

import json
import math
from pathlib import Path

import pygame

from engine.history import History
from engine.loader import load_all
from engine.model import DIR_BY_KEY, Level, Outcome, State
from engine.rules import compute_props, parse_rules
from engine.turn import step
from ui.backdrop import (
    draw_cloud_cover,
    draw_clouds,
    draw_floaters,
    grass_surface,
    outlined_text,
    sky_surface,
)
from ui.input import Keyboard
from ui.renderer import ACCENT, DIM, FG, HUD_H, WIN_COLOR, Renderer
from ui.sprites import CELL
from tools.solver import solve

MOVE_MS = 80
FADE_MS = 150
PUFF_MS = 350
BUBBLE_MS = 800         # 胜利冒泡时长
CLOUD_OPEN_MS = 800     # 开场拨云时长
CLOUD_CLOSE_MS = 600    # 结束盖云时长
CLOUD_CLOSE_DELAY_MS = 550  # 结算后延迟盖云：先让冒泡在清晰画面上炸开，再被云淹没
KEY_FACING = {"W": "up", "S": "down", "A": "left", "D": "right"}
OUT_DIR = Path(__file__).resolve().parent.parent / "out"
PROGRESS_PATH = OUT_DIR / "progress.json"
SOLUTIONS_PATH = OUT_DIR / "solutions.json"


def load_progress() -> set[int]:
    if PROGRESS_PATH.exists():
        try:
            return set(json.loads(PROGRESS_PATH.read_text(encoding="utf-8")).get("cleared", []))
        except (ValueError, OSError):
            return set()
    return set()


def save_progress(cleared: set[int]) -> None:
    if not OUT_DIR.exists():
        OUT_DIR.mkdir(parents=True)
    PROGRESS_PATH.write_text(
        json.dumps({"cleared": sorted(cleared)}, indent=2) + "\n", encoding="utf-8"
    )


def load_pars() -> dict[int, int]:
    if not SOLUTIONS_PATH.exists():
        return {}
    try:
        data = json.loads(SOLUTIONS_PATH.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return {}
    return {
        int(k[5:]): v["steps"]
        for k, v in data.items()
        if v.get("solved") and isinstance(v.get("steps"), int)
    }


class PlayScene:
    def __init__(self, level: Level, renderer: Renderer, par: int | None) -> None:
        self.level = level
        self.renderer = renderer
        self.par = par
        self.history = History(level.state)
        self.outcome = Outcome.NONE
        self.steps = 0
        self.anim_from: dict[int, tuple[int, int]] = {}
        self.anim_start = 0
        self._move_t: float | None = None
        self.fading: dict[int, tuple[State, int]] = {}
        self.hint_keys: str | None = None
        self.hint_busy = False
        self.facing = "down"
        # 尾气粒子：(格x, 格y, 出生毫秒)；纯表现层，不进撤销栈
        self.puffs: list[tuple[float, float, int]] = []
        # 胜利冒泡：(格x, 格y, 出生毫秒)；只在 WIN 瞬间生成
        self.bubbles: list[tuple[float, float, int]] = []
        self.enter_time = pygame.time.get_ticks()   # 开场拨云起点（仅进关触发）
        self.end_time: int | None = None            # 结束盖云起点（仅胜负触发）

    @property
    def state(self) -> State:
        return self.history.current

    def _begin_anim(self, events) -> None:
        self.anim_from = {e[1]: e[2] for e in events if e[0] == "move"}
        self.anim_start = pygame.time.get_ticks()

    def do_move(self, key: str) -> None:
        if self.outcome is not Outcome.NONE:
            return
        s2, outcome, events = step(self.state, DIR_BY_KEY[key], self.level.width, self.level.height)
        if s2 == self.state:
            return  # 无变化的按键不入撤销栈
        destroyed = {e[1] for e in events if e[0] == "destroy"}
        if destroyed:
            self.fading = {oid: (self.state, pygame.time.get_ticks()) for oid in destroyed}
        # 玩家实际位移才记朝向、在离开的格子生成尾气（推箱子不动不算）
        props = compute_props(parse_rules(self.state))
        you_ids = {o[0] for o in self.state if not o[4] and "YOU" in props.get(o[1], ())}
        src = next(
            (e[2] for e in events if e[0] == "move" and e[1] in you_ids and e[2] != e[3]),
            None,
        )
        if src is not None:
            self.facing = KEY_FACING[key]
            self.puffs.append((src[0], src[1], pygame.time.get_ticks()))
        self.history.push(s2)
        self.steps += 1
        self.outcome = outcome
        if outcome is not Outcome.NONE:
            self.end_time = pygame.time.get_ticks()
            if outcome is Outcome.WIN:
                # 在旗帜位置冒泡（玩家踩上的那面旗；兜底取任意旗帜）
                flag = next((o for o in s2 if o[1] == "FLAG" and not o[4]), None)
                if flag is not None:
                    self.bubbles.append((flag[2], flag[3], self.end_time))
        self.hint_keys = None
        self._begin_anim(events)

    def undo(self) -> None:
        if len(self.history) == 0:
            return
        self.history.undo()
        self.steps = max(0, self.steps - 1)
        self.outcome = Outcome.NONE
        self.anim_from = {}
        self.fading = {}
        self.puffs = []
        self.bubbles = []
        self.end_time = None

    def reset(self) -> None:
        self.history.reset(self.level.state)
        self.steps = 0
        self.outcome = Outcome.NONE
        self.anim_from = {}
        self.fading = {}
        self.puffs = []
        self.bubbles = []
        self.end_time = None
        self.facing = "down"

    def hint(self) -> None:
        """加分项：用求解器算当前局面到胜利的按键序列（可能耗时数秒）。"""
        self.hint_busy = True
        self.draw()
        pygame.display.flip()
        current = Level(
            self.level.number, self.level.name, self.level.hint,
            self.level.width, self.level.height, self.state,
        )
        res = solve(current, max_nodes=120_000, max_seconds=12.0)
        self.hint_keys = res.keys if res.solved else "no solution found"
        self.hint_busy = False

    def _positions(self) -> dict[int, tuple[float, float]]:
        if not self.anim_from:
            self._move_t = None
            return {}
        t = (pygame.time.get_ticks() - self.anim_start) / MOVE_MS
        if t >= 1.0:
            self.anim_from = {}
            self._move_t = None
            return {}
        self._move_t = t
        pos: dict[int, tuple[float, float]] = {}
        for o in self.state:
            src = self.anim_from.get(o[0])
            if src is None:
                continue
            pos[o[0]] = (src[0] + (o[2] - src[0]) * t, src[1] + (o[3] - src[1]) * t)
        return pos

    def _fading_alpha(self) -> dict[int, float]:
        if not self.fading:
            return {}
        now = pygame.time.get_ticks()
        out: dict[int, float] = {}
        for oid, (_, start) in list(self.fading.items()):
            t = (now - start) / FADE_MS
            if t >= 1.0:
                del self.fading[oid]
            else:
                out[oid] = 1.0 - t
        return out

    def draw(self) -> None:
        alpha = self._fading_alpha()
        display_state = self.state
        if alpha:
            gone = {o[0] for o in display_state}
            extra = tuple(
                o for oid, (old, _) in self.fading.items() for o in old if o[0] == oid and o[0] not in gone
            )
            display_state = tuple(sorted(display_state + extra, key=lambda o: o[0]))
        positions = self._positions()
        now = pygame.time.get_ticks()
        self.puffs = [(px, py, st) for px, py, st in self.puffs if now - st < PUFF_MS]
        puff_progress = [(px, py, (now - st) / PUFF_MS) for px, py, st in self.puffs]
        self.bubbles = [(px, py, st) for px, py, st in self.bubbles if now - st < BUBBLE_MS]
        bubble_progress = [(px, py, (now - st) / BUBBLE_MS) for px, py, st in self.bubbles]
        self.renderer.draw_board(
            display_state,
            self.level.width,
            self.level.height,
            positions,
            alpha,
            ticks=now,
            move_t=self._move_t,
            facing=self.facing,
            puffs=puff_progress,
            level_seed=self.level.number,
        )
        rules = sorted(str(r) for r in parse_rules(self.state))
        hint = self.level.hint
        if self.hint_busy:
            hint = "Solving... (may take a few seconds)"
        elif self.hint_keys:
            hint = f"Hint: {self.hint_keys}"
        self.renderer.draw_hud(f"L{self.level.number:02d} {self.level.name}", self.steps, hint, rules)
        if self.outcome is not Outcome.NONE:
            # 结束盖云：延迟 CLOUD_CLOSE_DELAY_MS 再涌云（先让冒泡在清晰画面上炸开），
            # 云涌入后结算文字浮现（不阻塞输入，Enter 随时可按）
            if self.end_time is not None:
                close_p = min(1.0, max(0.0, (now - self.end_time - CLOUD_CLOSE_DELAY_MS) / CLOUD_CLOSE_MS))
            else:
                close_p = 1.0
            ov_alpha = max(0.0, (close_p - 0.55) / 0.45)
            self.renderer.draw_overlay(self.outcome, self.par, alpha=ov_alpha)
            draw_cloud_cover(self.renderer.screen, 1.0 - close_p, opening=False, top=HUD_H, ticks=now)
            # 冒泡画在覆盖层/云层之上：从胜利瞬间起 800ms 内始终可见
            if bubble_progress:
                self.renderer.draw_bubbles(bubble_progress)
        # 开场拨云：进关瞬间盖满，约 0.8s 散开（重开/撤销不触发）
        open_p = (now - self.enter_time) / CLOUD_OPEN_MS
        if open_p < 1.0:
            draw_cloud_cover(self.renderer.screen, open_p, opening=True, top=HUD_H, ticks=now)


class LevelSelectScene:
    """明亮动态选关页：渐变天空 + 两层视差云 + 两层漂浮粒子 + 圆角关卡卡片。"""

    CARD_BG = (252, 249, 240)
    CARD_EDGE = (208, 198, 176)
    CARD_DONE_BG = (226, 245, 214)
    CARD_DONE_EDGE = (120, 190, 110)

    def __init__(self, levels: list[Level], renderer: Renderer, cleared: set[int], pars: dict[int, int]) -> None:
        self.levels = levels
        self.renderer = renderer
        self.cleared = cleared
        self.pars = pars
        self.f_title = pygame.font.SysFont("arial,helvetica,dejavusans", 42, bold=True)
        self.f_num = pygame.font.SysFont("arial,helvetica,dejavusans", 30, bold=True)
        self.f_name = pygame.font.SysFont("arial,helvetica,dejavusans", 19, bold=True)
        self.f_small = pygame.font.SysFont("arial,helvetica,dejavusans", 15)

    def draw(self, ticks: int | None = None) -> None:
        now = ticks if ticks is not None else pygame.time.get_ticks()
        screen = self.renderer.screen
        w, h = screen.get_size()

        screen.blit(sky_surface(w, h), (0, 0))
        draw_clouds(screen, now)
        draw_floaters(screen, now)
        gh = 76
        screen.blit(grass_surface(w, gh, CELL), (0, h - gh))

        title = outlined_text(self.f_title, "RULES ARE THE WORLD", (255, 214, 90), (30, 26, 38), 3)
        bob = round(math.sin(now / 600) * 4)
        screen.blit(title, title.get_rect(center=(w // 2, int(h * 0.14) + bob)))
        sub = self.f_small.render("Press 1-6 to play    Esc to quit", True, (50, 74, 96))
        screen.blit(sub, sub.get_rect(center=(w // 2, int(h * 0.14) + 44 + bob)))

        # 3×2 卡片网格
        cols, rows = 3, 2
        gap = 26
        cw = min(280, (w - gap * (cols + 1)) // cols)
        ch = 128
        grid_w = cols * cw + (cols - 1) * gap
        x0 = (w - grid_w) // 2
        y0 = int(h * 0.32)
        for i, lv in enumerate(self.levels):
            cx = x0 + (i % cols) * (cw + gap)
            cy = y0 + (i // cols) * (ch + gap)
            cy += round(math.sin(now / 700 + i * 1.3) * 3)
            done = lv.number in self.cleared
            rect = pygame.Rect(cx, cy, cw, ch)
            # 卡片投影 + 本体
            shadow = pygame.Surface((cw + 12, ch + 12), pygame.SRCALPHA)
            pygame.draw.rect(shadow, (40, 70, 40, 60), (6, 8, cw, ch), border_radius=18)
            screen.blit(shadow, (cx - 6, cy - 6))
            pygame.draw.rect(screen, self.CARD_DONE_BG if done else self.CARD_BG, rect, border_radius=18)
            pygame.draw.rect(screen, self.CARD_DONE_EDGE if done else self.CARD_EDGE, rect, 3, border_radius=18)
            # 左侧圆形关卡号徽章
            badge_c = (cx + 40, cy + ch // 2)
            pygame.draw.circle(screen, (30, 26, 38), badge_c, 27)
            pygame.draw.circle(screen, (255, 214, 90) if not done else (120, 200, 110), badge_c, 24)
            num = self.f_num.render(str(lv.number), True, (30, 26, 38))
            screen.blit(num, num.get_rect(center=badge_c))
            # 名称 / par / 通关标记
            name = self.f_name.render(lv.name, True, (58, 52, 68))
            screen.blit(name, (cx + 78, cy + 26))
            par = self.pars.get(lv.number)
            par_s = f"par {par} steps" if par else "par ?"
            ps = self.f_small.render(par_s, True, (124, 116, 134))
            screen.blit(ps, (cx + 78, cy + 56))
            mark = "CLEARED" if done else "press " + str(lv.number)
            ms = self.f_small.render(mark, True, (34, 148, 82) if done else (32, 118, 198))
            screen.blit(ms, (cx + 78, cy + 86))