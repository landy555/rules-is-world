"""无头美术预览：选关页 / 过渡 / 关卡截图 + 第六轮八项对照图。

SDL_VIDEODRIVER=dummy ./.venv/bin/python -m tools.render_preview [输出子目录]
默认写到 out/art_v5/。
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from engine.loader import load_all, load_level
from engine.model import DIR_BY_KEY, Outcome
from engine.rules import parse_rules
from engine.turn import step
from ui.backdrop import draw_cloud_cover
from ui.renderer import BG, HUD_H, Renderer
from ui.scenes import KEY_FACING, LevelSelectScene, load_pars, load_progress
from ui.sprites import CELL, FLAG_FRAMES, WATER_FRAMES, get_surface
from ui.transition import TransitionScene

OUT = Path(__file__).resolve().parent.parent / "out" / (sys.argv[1] if len(sys.argv) > 1 else "art_v5")


def save(screen: pygame.Surface, name: str) -> None:
    path = OUT / name
    pygame.image.save(screen, str(path))
    print(f"{path}  {screen.get_size()}")


def _font(size: int, bold: bool = True) -> pygame.font.Font:
    return pygame.font.SysFont("arial,helvetica,dejavusans", size, bold=bold)


def _strip(frames: list[pygame.Surface], labels: list[str], pad: int = 16) -> pygame.Surface:
    """横向对照条：每帧下方带标签。"""
    fw = max(f.get_width() for f in frames)
    fh = max(f.get_height() for f in frames)
    surf = pygame.Surface((pad + len(frames) * (fw + pad), fh + pad * 2 + 30))
    surf.fill((240, 240, 238))
    font = _font(20)
    for i, (f, label) in enumerate(zip(frames, labels)):
        x = pad + i * (fw + pad)
        surf.blit(f, (x, pad))
        t = font.render(label, True, (30, 26, 38))
        surf.blit(t, t.get_rect(center=(x + fw // 2, pad + fh + 16)))
    return surf


def _bunny_silhouettes() -> None:
    """四朝向 + 踏步帧，3 倍大图（单一连续轮廓剪影）。"""
    s = CELL * 3
    pad = 24
    surf = pygame.Surface((pad + 4 * (s + pad), pad * 2 + s * 2 + 40))
    surf.fill(BG)
    font = _font(22)
    for i, facing in enumerate(("down", "up", "left", "right")):
        x = pad + i * (s + pad)
        surf.blit(get_surface("BABA", False, size=s, facing=facing), (x, pad))
        surf.blit(get_surface("BABA", False, size=s, facing=facing, walk=1), (x, pad + s + 24))
        label = font.render(facing, True, (30, 26, 38))
        surf.blit(label, label.get_rect(center=(x + s // 2, pad * 2 + s * 2 + 14)))
    save(surf, "bunny_silhouettes.png")


def _flag_wave() -> None:
    """方形旗 4 帧飘扬对比（3 倍）。"""
    s = CELL * 3
    frames, labels = [], []
    for w in range(FLAG_FRAMES):
        tile = pygame.Surface((s, s))
        tile.fill(BG)
        tile.blit(get_surface("FLAG", False, size=s, wave=w), (0, 0))
        frames.append(tile)
        labels.append(f"wave {w}")
    save(_strip(frames, labels), "flag_wave.png")


def _water_flow() -> None:
    """水面 3 帧流动对比（3 倍）。"""
    s = CELL * 3
    frames, labels = [], []
    for w in range(WATER_FRAMES):
        tile = pygame.Surface((s, s))
        tile.fill(BG)
        tile.blit(get_surface("WATER", False, size=s, wave=w), (0, 0))
        frames.append(tile)
        labels.append(f"wave {w}")
    save(_strip(frames, labels), "water_flow.png")


def _text_styles() -> None:
    """三类文字块并排：名词 / 逻辑词 / 属性词（各含激活与未激活）。"""
    s = CELL * 2
    groups = [
        ("NOUNS", ["BABA", "WALL", "ROCK", "FLAG", "SKULL", "WATER"]),
        ("CONNECTORS", ["IS", "AND"]),
        ("PROPERTIES", ["YOU", "WIN", "STOP", "PUSH", "DEFEAT", "SINK"]),
    ]
    pad = 18
    cols = 6
    w = pad + cols * (s + pad)
    h = pad + 3 * (s * 2 + 56) + pad
    surf = pygame.Surface((w, h))
    surf.fill(BG)
    font = _font(20)
    small = _font(14, bold=False)
    for r, (title, words) in enumerate(groups):
        y = pad + r * (s * 2 + 56)
        surf.blit(font.render(title, True, (30, 26, 38)), (pad, y))
        for c, word in enumerate(words):
            x = pad + c * (s + pad)
            surf.blit(get_surface(word, True, active=True, size=s), (x, y + 26))
            surf.blit(get_surface(word, True, active=False, size=s), (x, y + 26 + s + 4))
        surf.blit(small.render("top: active   bottom: idle", True, (70, 80, 60)), (w - 230, y))
    save(surf, "text_styles.png")


def _win_bubbles() -> None:
    """L1 通关瞬间：冒泡在 t=0.15/0.4/0.7 三个进度的特写帧。"""
    lv = load_level(1)
    screen = pygame.display.set_mode((lv.width * CELL, HUD_H + lv.height * CELL))
    renderer = Renderer(screen)
    state = lv.state
    outcome = Outcome.NONE
    for k in "SSSDDDDDDDD":
        state, outcome, _ = step(state, DIR_BY_KEY[k], lv.width, lv.height)
    assert outcome is Outcome.WIN
    flag = next(o for o in state if o[1] == "FLAG" and not o[4])
    frames, labels = [], []
    for t in (0.15, 0.4, 0.7):
        renderer.draw_board(state, lv.width, lv.height, ticks=900, level_seed=1)
        renderer.draw_overlay(outcome, 11, alpha=0.0)
        renderer.draw_bubbles([(flag[2], flag[3], t)])
        frames.append(screen.copy())
        labels.append(f"bubble t={t}")
    save(_strip(frames, labels), "win_bubbles.png")


def _grass_decor() -> None:
    """L1 全景：空地连片草丛 + 风摆两帧对照。"""
    lv = load_level(1)
    screen = pygame.display.set_mode((lv.width * CELL, HUD_H + lv.height * CELL))
    renderer = Renderer(screen)
    frames, labels = [], []
    for ticks in (0, 420):
        renderer.draw_board(lv.state, lv.width, lv.height, ticks=ticks, level_seed=1)
        renderer.draw_hud(f"L{lv.number:02d} {lv.name}", 0, lv.hint,
                          sorted(str(r) for r in parse_rules(lv.state)))
        frames.append(screen.copy())
        labels.append(f"wind frame {ticks // 420}")
    save(_strip(frames, labels), "grass_decor.png")


def _wall_bevel() -> None:
    """L5 墙群特写：阴阳面 + autotile 连片（裁右下墙迷宫区域放大）。"""
    lv = load_level(5)
    screen = pygame.display.set_mode((lv.width * CELL, HUD_H + lv.height * CELL))
    renderer = Renderer(screen)
    renderer.draw_board(lv.state, lv.width, lv.height, ticks=600, level_seed=5)
    # 裁墙迷宫区域（格 x7..14, y2..9）
    crop = pygame.Rect(7 * CELL, HUD_H + 2 * CELL, 8 * CELL, 8 * CELL)
    detail = screen.subsurface(crop).copy()
    detail = pygame.transform.scale(detail, (detail.get_width() * 3 // 2, detail.get_height() * 3 // 2))
    save(detail, "wall_bevel.png")


def _cloud_cover() -> None:
    """开场拨云 3 帧 + 结束盖云 2 帧（L3）。"""
    lv = load_level(3)
    screen = pygame.display.set_mode((lv.width * CELL, HUD_H + lv.height * CELL))
    renderer = Renderer(screen)
    renderer.draw_board(lv.state, lv.width, lv.height, ticks=600, level_seed=3)
    renderer.draw_hud(f"L{lv.number:02d} {lv.name}", 0, lv.hint,
                      sorted(str(r) for r in parse_rules(lv.state)))
    base = screen.copy()
    frames, labels = [], []
    for p in (0.0, 0.45, 0.85):
        screen.blit(base, (0, 0))
        draw_cloud_cover(screen, p, opening=True, top=HUD_H, ticks=600)
        frames.append(screen.copy())
        labels.append(f"open p={p}")
    for p in (0.35, 0.8):
        screen.blit(base, (0, 0))
        renderer.draw_overlay(Outcome.WIN, 11, alpha=max(0.0, (p - 0.55) / 0.45))
        draw_cloud_cover(screen, 1.0 - p, opening=False, top=HUD_H, ticks=600)
        frames.append(screen.copy())
        labels.append(f"close p={p}")
    save(_strip(frames, labels, pad=10), "cloud_cover.png")


def main() -> int:
    pygame.init()
    if not OUT.exists():
        OUT.mkdir(parents=True)

    levels = load_all()
    screen = pygame.display.set_mode((17 * CELL, HUD_H + 11 * CELL))
    renderer = Renderer(screen)
    select = LevelSelectScene(levels, renderer, load_progress(), load_pars())
    select.draw(ticks=3400)
    save(screen, "select.png")

    lv3 = load_level(3)
    screen = pygame.display.set_mode((lv3.width * CELL, HUD_H + lv3.height * CELL))
    trans = TransitionScene(lv3, screen)
    trans.start = 0
    trans.draw(ticks=900)
    save(screen, "transition_l3.png")

    for n in (1, 3, 6):
        lv = load_level(n)
        screen = pygame.display.set_mode((lv.width * CELL, HUD_H + lv.height * CELL))
        renderer = Renderer(screen)
        renderer.draw_board(lv.state, lv.width, lv.height, ticks=600, level_seed=n)
        renderer.draw_hud(
            f"L{lv.number:02d} {lv.name}", 0, lv.hint,
            sorted(str(r) for r in parse_rules(lv.state)),
        )
        save(screen, f"level{n:02d}.png")

    _bunny_silhouettes()
    _flag_wave()
    _water_flow()
    _text_styles()
    _win_bubbles()
    _grass_decor()
    _wall_bevel()
    _cloud_cover()

    pygame.quit()
    print("PREVIEW OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())