"""程序化明亮背景与装饰：草地棋盘格、天空渐变、视差云、漂浮粒子。

- 全部按尺寸缓存，draw_* 每帧只做 blit，不重建大表面。
- 粒子优先读 assets/particles/*.png（Kenney CC0，见 docs/ASSETS.md），
  缺失时回退到代码绘制的星星/圆点，保证完全离线可运行。
"""

from __future__ import annotations

import math
import random
from pathlib import Path

import pygame

GRASS_A = (165, 214, 111)   # #A5D66F
GRASS_B = (152, 204, 99)    # #98CC63
GRASS_DARK = (138, 188, 88)
SKY_TOP = (116, 192, 246)
SKY_BOTTOM = (200, 236, 255)

PARTICLE_DIR = Path(__file__).resolve().parent.parent / "assets" / "particles"

_grass_cache: dict[tuple[int, int, int], pygame.Surface] = {}
_sky_cache: dict[tuple[int, int], pygame.Surface] = {}
_cloud_cache: dict[tuple[int, int], pygame.Surface] = {}
_particle_cache: dict[tuple[str, int, tuple | None], pygame.Surface] = {}
_ground_cache: dict[tuple, pygame.Surface] = {}
_decor_cache: dict[tuple, dict[tuple[int, int], tuple[int, int]]] = {}
_tuft_cache: dict[tuple[int, int], pygame.Surface] = {}


def grass_surface(w: int, h: int, cell: int = 64) -> pygame.Surface:
    """两绿交替棋盘格 + 细微噪点/草叶/小花（固定种子，帧间稳定）。"""
    key = (w, h, cell)
    if key in _grass_cache:
        return _grass_cache[key]
    surf = pygame.Surface((w, h))
    rng = random.Random(42)
    for cy in range((h + cell - 1) // cell):
        for cx in range((w + cell - 1) // cell):
            base = GRASS_A if (cx + cy) % 2 == 0 else GRASS_B
            rect = pygame.Rect(cx * cell, cy * cell, cell, cell)
            surf.fill(base, rect)
            # 噪点：比底色略深/略浅的小点
            for _ in range(3):
                px = rect.x + rng.randrange(4, cell - 4)
                py = rect.y + rng.randrange(4, cell - 4)
                shade = GRASS_DARK if rng.random() < 0.5 else (178, 224, 126)
                surf.fill(shade, (px, py, 3, 2))
            r = rng.random()
            if r < 0.14:
                # 草叶：三根短竖线
                gx = rect.x + rng.randrange(10, cell - 14)
                gy = rect.y + rng.randrange(14, cell - 8)
                for dx, dh in ((0, 7), (4, 9), (8, 6)):
                    pygame.draw.line(surf, GRASS_DARK, (gx + dx, gy), (gx + dx + 1, gy - dh), 2)
            elif r < 0.19:
                # 小花：四白瓣 + 黄心
                fx = rect.x + rng.randrange(10, cell - 10)
                fy = rect.y + rng.randrange(10, cell - 10)
                for dx, dy in ((-3, 0), (3, 0), (0, -3), (0, 3)):
                    pygame.draw.circle(surf, (250, 250, 245), (fx + dx, fy + dy), 2)
                pygame.draw.circle(surf, (255, 214, 90), (fx, fy), 2)
    _grass_cache[key] = surf
    return surf


# ---------------------------------------------------------------- 围合地面 / 草丛装饰

GROUND_ENCLOSED = (128, 176, 84)    # 被墙围住的区域：更深的绿
GROUND_ENCLOSED_B = (120, 168, 78)
GROUND_NEAR = (140, 188, 92)        # 紧邻墙的格子：稍深
GROUND_NEAR_B = (133, 181, 86)
GROUND_PEBBLE = (108, 150, 70)
GROUND_DOT = (146, 196, 102)


def ground_overlay(width: int, height: int, wall_cells: frozenset, cell: int = 64) -> pygame.Surface:
    """靠墙/围合区域的深色花纹地面层（透明底，叠在草地之上、物件之下）。

    围合判定：从地图外圈 4 连通泛洪（墙挡水），泛洪不到的空格即被围住；
    再并上与墙 4 相邻的格子。按 (尺寸, 墙集合) 缓存——静态几何只算一次。
    """
    key = (width, height, wall_cells, cell)
    if key in _ground_cache:
        return _ground_cache[key]
    # 外圈泛洪：先标记边界上所有非墙格，再向内扩散
    outside: set[tuple[int, int]] = set()
    queue: list[tuple[int, int]] = []
    for y in range(height):
        for x in range(width):
            if (x in (0, width - 1) or y in (0, height - 1)) and (x, y) not in wall_cells:
                outside.add((x, y))
                queue.append((x, y))
    while queue:
        x, y = queue.pop()
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < width and 0 <= ny < height and (nx, ny) not in wall_cells and (nx, ny) not in outside:
                outside.add((nx, ny))
                queue.append((nx, ny))
    enclosed = {
        (x, y) for y in range(height) for x in range(width)
        if (x, y) not in wall_cells and (x, y) not in outside
    }
    near = {
        (x, y) for y in range(height) for x in range(width)
        if (x, y) not in wall_cells and (x, y) not in enclosed
        and any((x + dx, y + dy) in wall_cells for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
    }
    surf = pygame.Surface((width * cell, height * cell), pygame.SRCALPHA)
    rng = random.Random(7)
    for cells, base_a, base_b in ((enclosed, GROUND_ENCLOSED, GROUND_ENCLOSED_B),
                                  (near, GROUND_NEAR, GROUND_NEAR_B)):
        for x, y in sorted(cells):
            rect = pygame.Rect(x * cell, y * cell, cell, cell)
            surf.fill(base_a if (x + y) % 2 == 0 else base_b, rect)
            # 细密点纹 + 小石子（确定性）
            for _ in range(7):
                px = rect.x + rng.randrange(5, cell - 5)
                py = rect.y + rng.randrange(5, cell - 5)
                surf.fill(GROUND_DOT if rng.random() < 0.4 else GROUND_PEBBLE, (px, py, 2, 2))
            for _ in range(2):
                px = rect.x + rng.randrange(8, cell - 10)
                py = rect.y + rng.randrange(8, cell - 10)
                pygame.draw.ellipse(surf, GROUND_PEBBLE, (px, py, 6, 4))
                pygame.draw.ellipse(surf, GROUND_DOT, (px + 1, py, 3, 2))
    _ground_cache[key] = surf
    return surf


GRASS_BLADE = (86, 148, 58)
GRASS_BLADE_LIGHT = (110, 172, 74)


def grass_decor_map(width: int, height: int, occupied: frozenset, seed: int) -> dict:
    """空地草丛分布：种子确定、同类连片。返回 {(x,y): (kind, variant)}。

    kind: 0=三叶草丛 1=五叶草丛 2=小花草丛。用「种子点 + 邻域生长」让同类
    相邻铺开成簇，而不是每格孤立一棵。occupied（物件/文字/墙所在格）绝不放。
    """
    key = (width, height, occupied, seed)
    if key in _decor_cache:
        return _decor_cache[key]
    rng = random.Random(seed * 1000 + width * 31 + height)
    result: dict[tuple[int, int], tuple[int, int]] = {}
    free = [(x, y) for y in range(height) for x in range(width) if (x, y) not in occupied]
    # 每个种子点长出一小片同类草丛（含自身约 3–6 格）
    n_seeds = max(1, len(free) // 14)
    for _ in range(n_seeds):
        if not free:
            break
        sx, sy = free[rng.randrange(len(free))]
        kind = rng.randrange(3)
        cluster = [(sx, sy)]
        for _ in range(rng.randrange(2, 5)):
            bx, by = cluster[rng.randrange(len(cluster))]
            nx, ny = bx + rng.choice((-1, 0, 1)), by + rng.choice((-1, 0, 1))
            if (0 <= nx < width and 0 <= ny < height
                    and (nx, ny) not in occupied and (nx, ny) not in result):
                cluster.append((nx, ny))
        for cx, cy in cluster:
            if (cx, cy) not in result:
                result[(cx, cy)] = (kind, rng.randrange(4))
    _decor_cache[key] = result
    return result


def grass_tuft(kind: int, frame: int, cell: int = 64) -> pygame.Surface:
    """单格草丛贴图（透明底）。frame ∈ {0,1} 是风摆两帧，全部缓存。"""
    key = (kind, frame, cell)
    if key in _tuft_cache:
        return _tuft_cache[key]
    surf = pygame.Surface((cell, cell), pygame.SRCALPHA)
    k = cell / 64
    lean = 3 if frame else -3       # 风摆：叶尖左右倾
    def blade(bx: float, by: float, h: float, color: tuple, w: int = 2) -> None:
        pygame.draw.line(surf, color,
                         (round(bx * k), round(by * k)),
                         (round((bx + lean * h / 12) * k), round((by - h) * k)),
                         max(1, round(w * k)))
    if kind == 0:   # 三叶草丛
        for bx, h, c in ((26, 10, GRASS_BLADE), (32, 14, GRASS_BLADE_LIGHT), (38, 9, GRASS_BLADE)):
            blade(bx, 52, h, c)
    elif kind == 1:  # 五叶草丛
        for bx, h, c in ((22, 9, GRASS_BLADE), (27, 13, GRASS_BLADE_LIGHT), (32, 15, GRASS_BLADE),
                         (37, 12, GRASS_BLADE_LIGHT), (42, 8, GRASS_BLADE)):
            blade(bx, 53, h, c)
    else:            # 小花草丛：两叶 + 一朵小花
        blade(28, 52, 10, GRASS_BLADE)
        blade(38, 52, 12, GRASS_BLADE_LIGHT)
        fx, fy = round((33 + lean * 0.6) * k), round(36 * k)
        for dx, dy in ((-3, 0), (3, 0), (0, -3), (0, 3)):
            pygame.draw.circle(surf, (250, 250, 245), (fx + round(dx * k), fy + round(dy * k)), max(1, round(2 * k)))
        pygame.draw.circle(surf, (255, 214, 90), (fx, fy), max(1, round(2 * k)))
    _tuft_cache[key] = surf
    return surf


# ---------------------------------------------------------------- 云雾遮蔽


def draw_cloud_cover(
    screen: pygame.Surface,
    progress: float,
    opening: bool,
    top: int = 0,
    ticks: int = 0,
) -> None:
    """白雾云层遮蔽地图区域（top 以下为棋盘）。

    progress: 0=全盖 1=全开。opening=True 开场拨云（云团向两侧+上方散开），
    False 结束盖云（从两侧涌入）。纯时间驱动、不阻塞输入；云团贴图缓存复用。
    """
    p = min(1.0, max(0.0, progress))
    if p >= 1.0:
        return
    w = screen.get_width()
    h = screen.get_height() - top
    # 底雾：整片白渐层，随进度淡出/淡入
    veil_alpha = int(235 * (1.0 - p))
    if veil_alpha > 0:
        veil = pygame.Surface((w, h), pygame.SRCALPHA)
        veil.fill((248, 250, 252, veil_alpha))
        screen.blit(veil, (0, top))
    # 云团：两行铺满，散开时左半向左、右半向右滑出 + 轻微上浮
    cw = max(160, w // 4)
    rows = (h + cw // 2 - 1) // (cw // 2) + 1
    cols = (w + cw - 1) // cw + 2
    slide = p * (w * 0.75 + cw)
    rise = p * 40
    for r in range(rows):
        for c in range(cols):
            surf = cloud_surface(300 + (r * 7 + c) % 5, cw)
            bx = c * cw - cw // 2 + (r % 2) * (cw // 3)
            by = top + r * (cw // 2) - cw // 6
            center_left = bx + cw / 2 < w / 2
            dx = -slide if center_left else slide
            wob = math.sin(ticks / 500 + r * 2 + c) * 4
            screen.blit(surf, (round(bx + dx), round(by - rise + wob)))


def sky_surface(w: int, h: int) -> pygame.Surface:
    key = (w, h)
    if key in _sky_cache:
        return _sky_cache[key]
    surf = pygame.Surface((w, h))
    for y in range(h):
        t = y / max(1, h - 1)
        color = tuple(round(a + (b - a) * t) for a, b in zip(SKY_TOP, SKY_BOTTOM))
        pygame.draw.line(surf, color, (0, y), (w, y))
    _sky_cache[key] = surf
    return surf


def cloud_surface(seed: int, width: int) -> pygame.Surface:
    """蓬松白云：几个叠加圆 + 底部淡蓝阴影。"""
    key = (seed, width)
    if key in _cloud_cache:
        return _cloud_cache[key]
    rng = random.Random(seed)
    h = width // 2
    surf = pygame.Surface((width, h), pygame.SRCALPHA)
    blobs = [(width * 0.28, h * 0.62, h * 0.34), (width * 0.52, h * 0.45, h * 0.42),
             (width * 0.74, h * 0.62, h * 0.30)]
    for bx, by, br in blobs:
        bx += rng.uniform(-4, 4)
        pygame.draw.circle(surf, (216, 236, 250, 255), (int(bx), int(by + 4)), int(br))
    for bx, by, br in blobs:
        pygame.draw.circle(surf, (255, 255, 255, 255), (int(bx), int(by)), int(br))
    pygame.draw.rect(surf, (255, 255, 255, 255),
                     (int(width * 0.18), int(h * 0.55), int(width * 0.64), int(h * 0.30)),
                     border_radius=int(h * 0.15))
    _cloud_cache[key] = surf
    return surf


# 两层云：远层慢而小、近层快而大（视差）
_CLOUD_LAYERS = [
    # (speed px/ms, y 比例, 宽度, alpha, 数量, 种子基数)
    (0.008, 0.10, 150, 170, 3, 100),
    (0.020, 0.24, 240, 235, 3, 200),
]


def draw_clouds(screen: pygame.Surface, ticks: int) -> None:
    w = screen.get_width()
    for speed, yf, cw, alpha, count, seed_base in _CLOUD_LAYERS:
        span = w + cw
        for i in range(count):
            surf = cloud_surface(seed_base + i, cw)
            base_x = (i * span) // count + seed_base * 7
            x = int((base_x - ticks * speed) % span) - cw
            y = int(screen.get_height() * yf) + (i % 2) * 26
            if alpha < 255:
                surf = surf.copy()
                surf.set_alpha(alpha)
            screen.blit(surf, (x, y))


def particle_surface(name: str, size: int, tint: tuple[int, int, int] | None = None) -> pygame.Surface:
    """Kenney 粒子贴图，缺失时程序化兜底（星星/圆点）。"""
    key = (name, size, tint)
    if key in _particle_cache:
        return _particle_cache[key]
    surf: pygame.Surface | None = None
    path = PARTICLE_DIR / f"{name}.png"
    if path.exists():
        try:
            img = pygame.image.load(str(path)).convert_alpha()
            surf = pygame.transform.smoothscale(img, (size, size))
        except (pygame.error, FileNotFoundError):
            surf = None
    if surf is None:
        surf = pygame.Surface((size, size), pygame.SRCALPHA)
        c = size // 2
        if name.startswith("star"):
            pts = []
            for i in range(10):
                ang = -math.pi / 2 + i * math.pi / 5
                r = c - 1 if i % 2 == 0 else c * 0.45
                pts.append((c + r * math.cos(ang), c + r * math.sin(ang)))
            pygame.draw.polygon(surf, (255, 255, 255, 255), pts)
        else:
            pygame.draw.circle(surf, (255, 255, 255, 220), (c, c), c - 1)
    if tint is not None:
        surf = surf.copy()
        surf.fill(tint + (255,), special_flags=pygame.BLEND_RGBA_MULT)
    _particle_cache[key] = surf
    return surf


# 漂浮粒子两层：慢层小而暗、快层大而亮（视差），固定种子布局
_FLOATER_LAYERS = [
    # (上升速度 px/ms, 尺寸, alpha, 数量, 贴图, 染色, 种子)
    (0.010, 14, 120, 7, "circle_05", (235, 250, 220), 11),
    (0.024, 22, 200, 6, "star_08", (255, 240, 160), 23),
]


def draw_floaters(screen: pygame.Surface, ticks: int) -> None:
    w, h = screen.get_width(), screen.get_height()
    span = h + 60
    for speed, size, alpha, count, name, tint, seed in _FLOATER_LAYERS:
        rng = random.Random(seed)
        surf = particle_surface(name, size, tint)
        if alpha < 255:
            surf = surf.copy()
            surf.set_alpha(alpha)
        for i in range(count):
            bx = rng.randrange(0, max(1, w - size))
            phase = rng.uniform(0, math.tau)
            by = rng.randrange(0, span)
            y = int((by - ticks * speed) % span) - 30
            x = bx + int(math.sin(ticks / 1400 + phase) * 18)
            screen.blit(surf, (x, y))


def outlined_text(
    font: pygame.font.Font,
    text: str,
    fg: tuple[int, int, int],
    outline: tuple[int, int, int],
    width: int = 3,
) -> pygame.Surface:
    """粗描边文字（Supercell 标题风）：八向偏移画描边，再叠正文。"""
    body = font.render(text, True, fg)
    edge = font.render(text, True, outline)
    w, h = body.get_size()
    surf = pygame.Surface((w + width * 2, h + width * 2), pygame.SRCALPHA)
    for dx in (-width, 0, width):
        for dy in (-width, 0, width):
            if dx or dy:
                surf.blit(edge, (width + dx, width + dy))
    surf.blit(body, (width, width))
    return surf