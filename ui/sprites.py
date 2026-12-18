"""程序化卡通贴图：Supercell 明亮风（粗描边 + 圆润造型 + 高光）。

- 只有主角 baba 有表情；其余物件保持无生命的卡通质感（裂纹、砖缝、光泽）。
- 所有绘制函数按 64px 基准坐标写，由 `_Pen` 按目标尺寸缩放重绘：放大不糊。
- 优先读 assets/sprites/{name}_0_1.png，缺失时用代码绘制的几何贴图。
- 文字块三类设计：名词=透明底彩字、连接词=透明底暖白字、属性词=蓝底白字方块。
"""

from __future__ import annotations

import math
from pathlib import Path

import pygame

from engine.vocab import CONNECTORS, NOUNS, OBJECT_COLORS

CELL = 64
ASSETS = Path(__file__).resolve().parent.parent / "assets" / "sprites"

# 调色板（全局统一，改风格只改这里）
OUTLINE = (30, 26, 38)          # 统一的深紫黑描边
OUTLINE_W = 4

# 三类文字块设计：名词=透明底彩字（每词固定色）、连接词=透明底暖白字、属性=蓝底白字方块
NOUN_TEXT_COLORS: dict[str, tuple[int, int, int]] = {
    "BABA": (246, 246, 252),
    "WALL": (128, 148, 168),
    "ROCK": (196, 148, 84),
    "FLAG": (255, 200, 50),
    "SKULL": (208, 96, 122),
    "WATER": (88, 164, 240),
}
CONNECTOR_FG = (255, 226, 138)
PROP_BG = (44, 110, 200)
PROP_BG_ACTIVE = (66, 138, 232)
PROP_EDGE = (26, 66, 130)
TEXT_GLOW = (255, 206, 84)

_cache: dict[tuple, pygame.Surface] = {}
_fonts: dict[tuple, pygame.font.Font] = {}


def _get_font(size: int, bold: bool = False) -> pygame.font.Font:
    """按 (字号, 粗体) 缓存字体。不能只缓存一个实例，否则不同字号会拿到同一个字体。"""
    key = (size, bold)
    if key not in _fonts:
        _fonts[key] = pygame.font.SysFont("arial,helvetica,dejavusans", size, bold=bold)
    return _fonts[key]


def _fit_label(
    text: str,
    max_w: int,
    max_h: int,
    color: tuple[int, int, int],
    start: int = 16,
    bold: bool = False,
) -> pygame.Surface:
    """从 start 号字往下试，找到能塞进 max_w × max_h 的最大字号；实在不行再横向压缩。"""
    for size in range(start, 8, -1):
        surf = _get_font(size, bold).render(text, True, color)
        if surf.get_width() <= max_w and surf.get_height() <= max_h:
            return surf
    surf = _get_font(9, bold).render(text, True, color)
    if surf.get_width() > max_w:
        h = max(1, int(surf.get_height() * max_w / surf.get_width()))
        surf = pygame.transform.smoothscale(surf, (max_w, h))
    return surf


# ---------------------------------------------------------------- 缩放绘图笔


class _Pen:
    """把 64px 基准坐标按 k 倍缩放的绘图笔。k=1 时与原实现像素级一致。"""

    def __init__(self, surf: pygame.Surface, k: float = 1.0) -> None:
        self.s = surf
        self.k = k

    def _p(self, c) -> tuple[int, int]:
        return (int(round(c[0] * self.k)), int(round(c[1] * self.k)))

    def _r(self, rect) -> pygame.Rect:
        x, y, w, h = rect
        return pygame.Rect(
            int(round(x * self.k)), int(round(y * self.k)),
            max(0, int(round(w * self.k))), max(0, int(round(h * self.k))),
        )

    def _w(self, w) -> int:
        return max(1, int(round(w * self.k))) if w else 0

    def circle(self, color, c, r, w=0) -> None:
        pygame.draw.circle(self.s, color, self._p(c), max(1, int(round(r * self.k))), self._w(w))

    def ellipse(self, color, rect, w=0) -> None:
        pygame.draw.ellipse(self.s, color, self._r(rect), self._w(w))

    def rect(self, color, rect, w=0, radius=0) -> None:
        pygame.draw.rect(
            self.s, color, self._r(rect), self._w(w),
            border_radius=max(0, int(round(radius * self.k))),
        )

    def line(self, color, a, b, w=1) -> None:
        pygame.draw.line(self.s, color, self._p(a), self._p(b), self._w(w))

    def lines(self, color, closed, pts, w=1) -> None:
        pygame.draw.lines(self.s, color, closed, [self._p(p) for p in pts], self._w(w))

    def arc(self, color, rect, a0, a1, w=2) -> None:
        pygame.draw.arc(self.s, color, self._r(rect), a0, a1, self._w(w))

    def polygon(self, color, pts, w=0) -> None:
        pygame.draw.polygon(self.s, color, [self._p(p) for p in pts], self._w(w))

    def overlay(self, draw_fn) -> None:
        """在等尺寸透明层上画半透明元素再叠加，保证 alpha 混合而非直接覆盖。"""
        w = self.s.get_width()
        tmp = pygame.Surface((w, w), pygame.SRCALPHA)
        draw_fn(_Pen(tmp, self.k))
        self.s.blit(tmp, (0, 0))


def _solid(pen: _Pen, color, c, r) -> None:
    pen.circle(color, c, r)
    pen.circle(OUTLINE, c, r, OUTLINE_W)


def _solid_e(pen: _Pen, color, rect, w=OUTLINE_W) -> None:
    pen.ellipse(color, rect)
    if w:
        pen.ellipse(OUTLINE, rect, w)


def _gloss(pen: _Pen, rect, alpha: int = 90) -> None:
    """左上角白色半透明光泽，营造卡通体积感。"""
    pen.overlay(lambda p: p.ellipse((255, 255, 255, alpha), rect))


# ---------------------------------------------------------------- 物件贴图


BABA_FUR = (245, 245, 250)
BABA_PINK = (255, 175, 195)


def _blob(pen: _Pen, shapes: list[tuple], outline_w: int = OUTLINE_W, pad: int = 0) -> None:
    """单一连续剪影：圆/椭圆并集，外轮廓粗细均匀。

    做法：先在 2 倍超采样层画「放大的深色实心并集」，再把「白色实心并集」
    叠上去——露出的一圈深色就是均匀描边，内部没有肢体分界线。
    shapes: ("c", cx, cy, r) 或 ("e", x, y, w, h)；pad 为临时层四周留白。
    """
    k = pen.k * 2
    size = max(2, int(round((CELL + 2 * pad) * k)))
    off = pad * k
    dark = pygame.Surface((size, size), pygame.SRCALPHA)
    light = pygame.Surface((size, size), pygame.SRCALPHA)
    ow = outline_w * k
    for sh in shapes:
        if sh[0] == "c":
            _, cx, cy, r = sh
            pygame.draw.circle(dark, OUTLINE, (round(cx * k + off), round(cy * k + off)), round(r * k + ow))
            pygame.draw.circle(light, BABA_FUR, (round(cx * k + off), round(cy * k + off)), round(r * k))
        else:
            _, x, y, w, h = sh
            pygame.draw.ellipse(dark, OUTLINE,
                                pygame.Rect(round((x - ow) * k + off), round((y - ow) * k + off),
                                            round((w + 2 * ow) * k), round((h + 2 * ow) * k)))
            pygame.draw.ellipse(light, BABA_FUR,
                                pygame.Rect(round(x * k + off), round(y * k + off), round(w * k), round(h * k)))
    dark.blit(light, (0, 0))
    half = max(1, size // 2)
    dark = pygame.transform.smoothscale(dark, (half, half))
    pen.s.blit(dark, (-pad, -pad))


def _draw_baba(pen: _Pen, facing: str = "down", walk: int = 0) -> None:
    """白色胖团子兔：单一连续外轮廓（耳朵是头顶凸起、短腿从身体下缘伸出），
    无独立手臂线条；两只黑点眼。四朝向 + walk ∈ {0,1} 踏步帧。
    right 由 left 水平镜像。粉色内耳/腮红只是小面积点缀，不破坏剪影。
    """
    if facing == "right":
        tmp = pygame.Surface(pen.s.get_size(), pygame.SRCALPHA)
        _draw_baba(_Pen(tmp, pen.k), "left", walk)
        pen.s.blit(pygame.transform.flip(tmp, True, False), (0, 0))
        return

    sway = 2 if walk else 0          # 耳朵/腿的踏步摆幅
    if facing in ("down", "up"):
        # 耳朵（头顶轮廓上鼓出的两个凸起）+ 团子身体 + 两条短腿，一次成型
        shapes = [
            ("e", 18, 2 - sway, 11, 26),
            ("e", 35, 2 + sway, 11, 26),
            ("e", 13, 17, 38, 37),
            ("e", 19, 47 - sway, 10, 14),
            ("e", 35, 47 + sway, 10, 14),
        ]
        _blob(pen, shapes, pad=5)
        if facing == "down":
            # 粉色内耳（小面积）
            pen.ellipse(BABA_PINK, (21, 8 - sway, 5, 13))
            pen.ellipse(BABA_PINK, (38, 8 + sway, 5, 13))
            # 两只黑点眼 + 高光点 + 腮红（参考原版：无嘴，只有点眼）
            for cx in (26, 38):
                pen.circle(OUTLINE, (cx, 30), 3)
                pen.circle((255, 255, 255), (cx - 1, 29), 1)
            pen.overlay(lambda p: [p.circle((255, 130, 150, 110), (cx, 37), 4) for cx in (20, 44)])
        # 背面：无脸无内耳，只有干净的轮廓（原版背面也没有尾巴线和暗弧）
        # 注意：不要在这里画 _gloss——高光椭圆会压到黑色描边上，变成一块灰色污渍
    else:  # left：侧面团子，耳朵偏后，单眼粉鼻
        shapes = [
            ("e", 30, 2 - sway, 10, 25),
            ("e", 38, 5 + sway, 10, 23),
            ("e", 12, 18, 40, 36),
            ("e", 18 + sway, 47, 10, 14),
            ("e", 34 - sway, 47, 10, 14),
            ("e", 46, 36, 12, 13),      # 小尾巴：并进剪影，轮廓上鼓一个包（不再是黑圈）
        ]
        _blob(pen, shapes, pad=5)
        pen.ellipse(BABA_PINK, (33, 8 - sway, 4, 12))
        pen.circle(OUTLINE, (21, 29), 3)
        pen.circle((255, 255, 255), (20, 28), 1)
        pen.ellipse(BABA_PINK, (13, 31, 5, 4))
        pen.overlay(lambda p: p.circle((255, 130, 150, 110), (27, 38), 4))


def _draw_rock(pen: _Pen) -> None:
    """圆石头：灰身体 + 青苔 + 裂纹 + 光泽，无表情。"""
    _solid(pen, (172, 178, 186), (32, 34), 23)
    pen.lines(OUTLINE, False, [(23, 15), (29, 22), (25, 30)], 3)
    pen.lines(OUTLINE, False, [(43, 42), (38, 48)], 3)
    _solid_e(pen, (110, 165, 90), (39, 15, 13, 9), w=2)
    _solid_e(pen, (110, 165, 90), (11, 33, 10, 8), w=2)
    pen.overlay(lambda p: p.arc((0, 0, 0, 50), (11, 13, 42, 42), -0.6, 1.2, 6))
    _gloss(pen, (22, 19, 13, 9))


FLAG_FRAMES = 4   # 飘扬循环帧数（按 sin 相位取帧，全部缓存）


def _draw_flag(pen: _Pen, wave: int = 0) -> None:
    """金色方形旗：矩形旗面挂木杆，wave ∈ 0..3 驱动旗面正弦波动（静止时也在飘）。"""
    _solid_e(pen, (120, 85, 55), (20, 52, 24, 9), w=3)
    pen.rect((150, 105, 65), (13, 4, 8, 52), radius=3)
    pen.rect(OUTLINE, (13, 4, 8, 52), 3, radius=3)
    pen.circle((255, 205, 70), (17, 4), 4)
    pen.circle(OUTLINE, (17, 4), 4, 3)
    phase = wave * math.tau / FLAG_FRAMES
    # 旗面：上下两条边按 sin 波动（离杆越远摆幅越大），整体矩形轮廓
    n = 8
    top, bottom = [], []
    for i in range(n + 1):
        t = i / n
        x = 21 + 38 * t
        amp = 4.5 * t
        yo = math.sin(phase + t * math.tau * 0.85) * amp
        top.append((x, 8 + yo))
        bottom.append((x, 32 + yo))
    pts = top + bottom[::-1]
    pen.polygon((255, 205, 70), pts)
    pen.polygon(OUTLINE, pts, OUTLINE_W)
    # 旗面高光折线跟随波动
    hl = [(x, y + 5) for x, y in top[1:-1]]
    pen.lines((255, 232, 140), False, hl, 3)


WALL_FILL = (124, 146, 162)
WALL_SEAM = (94, 114, 130)
WALL_LIGHT = (158, 180, 196)
WALL_DARK = (86, 104, 120)


def _draw_wall(pen: _Pen, mask: int = 0) -> None:
    """砖块墙 autotile。掩码位：1=上邻墙 2=下邻墙 4=左邻墙 8=右邻墙。

    砖缝按世界坐标连续对齐：每格固定 2 行砖（行界 y=0/32/64），上行竖缝
    x=0/32、下行错半砖 x=16/48——图案只依赖格内行号，任意相邻格天然对齐。
    与邻墙相接的边铺满整格、不画描边；自由边内缩 7px + 圆角外轮廓。
    """
    up, down, left, right = mask & 1, mask & 2, mask & 4, mask & 8
    x0 = 0 if left else 7
    x1 = CELL if right else CELL - 7
    y0 = 0 if up else 12
    y1 = CELL if down else CELL - 10
    r = 8
    # 自由角才圆角；贴着邻墙的角切方角保证无缝
    rtl = r if not (up or left) else 0
    rtr = r if not (up or right) else 0
    rbl = r if not (down or left) else 0
    rbr = r if not (down or right) else 0

    k = pen.k
    body = pen._r((x0, y0, x1 - x0, y1 - y0))
    pygame.draw.rect(
        pen.s, WALL_FILL, body,
        border_top_left_radius=int(round(rtl * k)),
        border_top_right_radius=int(round(rtr * k)),
        border_bottom_left_radius=int(round(rbl * k)),
        border_bottom_right_radius=int(round(rbr * k)),
    )

    # 水平砖缝：格内 y=32；与上下邻墙的交界 y=0/64 也是行界，各画半条拼成整缝
    pen.line(WALL_SEAM, (x0, 32), (x1, 32), 2)
    if up:
        pen.line(WALL_SEAM, (x0, 0), (x1, 0), 2)
    if down:
        pen.line(WALL_SEAM, (x0, CELL), (x1, CELL), 2)
    # 竖缝：上行 x=0/32（x=0 即左交界，由本格画），下行 x=16/48
    for x in (0, 32):
        if x0 <= x < x1 and x >= x0 and (x > x0 or left):
            pen.line(WALL_SEAM, (x, y0), (x, 32), 2)
    for x in (16, 48):
        if x0 < x < x1:
            pen.line(WALL_SEAM, (x, 32), (x, y1), 2)

    # 阴阳面（光源左上）：自由顶/左边受光亮条，自由底/右边背光暗条
    if not up:
        pen.line(WALL_LIGHT, (x0 + 5, y0 + 4), (x1 - 5, y0 + 4), 3)
    if not left:
        pen.line(WALL_LIGHT, (x0 + 4, y0 + 6), (x0 + 4, y1 - 6), 3)
    if not down:
        pen.line(WALL_DARK, (x0 + 5, y1 - 5), (x1 - 5, y1 - 5), 4)
    if not right:
        pen.line(WALL_DARK, (x1 - 5, y0 + 6), (x1 - 5, y1 - 6), 4)
    # 砖块厚度：每行砖上缘细高光、下缘细阴影（半透明叠加，跨格连续）
    def _bevel(p: _Pen) -> None:
        lite, dark = (255, 255, 255, 46), (20, 26, 34, 60)
        rows_top = [y0 + 2] if not up else [2]
        for yt in rows_top + [34]:
            if yt < y1 - 3:
                p.line(lite, (x0 + 2, yt), (x1 - 2, yt), 2)
        p.line(dark, (x0 + 2, 30), (x1 - 2, 30), 2)
        yb = CELL - 2 if down else y1 - 3
        p.line(dark, (x0 + 2, yb), (x1 - 2, yb), 2)
    pen.overlay(_bevel)

    # 外轮廓：只描自由边，圆角处补弧
    ow = OUTLINE_W
    if not up:
        pen.line(OUTLINE, (x0 + rtl, y0), (x1 - rtr, y0), ow)
    if not down:
        pen.line(OUTLINE, (x0 + rbl, y1), (x1 - rbr, y1), ow)
    if not left:
        pen.line(OUTLINE, (x0, y0 + rtl), (x0, y1 - rbl), ow)
    if not right:
        pen.line(OUTLINE, (x1, y0 + rtr), (x1, y1 - rbr), ow)
    d = 2 * r + ow
    if rtl:
        pen.arc(OUTLINE, (x0 - ow // 2, y0 - ow // 2, d, d), math.pi / 2, math.pi, ow)
    if rtr:
        pen.arc(OUTLINE, (x1 - r * 2 - ow // 2, y0 - ow // 2, d, d), 0, math.pi / 2, ow)
    if rbl:
        pen.arc(OUTLINE, (x0 - ow // 2, y1 - r * 2 - ow // 2, d, d), math.pi, math.pi * 1.5, ow)
    if rbr:
        pen.arc(OUTLINE, (x1 - r * 2 - ow // 2, y1 - r * 2 - ow // 2, d, d), math.pi * 1.5, math.tau, ow)


def _draw_skull(pen: _Pen) -> None:
    """卡通骷髅：圆头骨 + 眼洞 + 齿缝（骷髅的固有结构，非表情）。"""
    _solid(pen, (232, 226, 242), (32, 30), 19)
    pen.rect((232, 226, 242), (24, 42, 16, 12), radius=4)
    pen.rect(OUTLINE, (24, 42, 16, 12), 3, radius=4)
    pen.circle(OUTLINE, (26, 28), 5)
    pen.circle(OUTLINE, (38, 28), 5)
    pen.polygon(OUTLINE, [(32, 34), (30, 38), (34, 38)])
    for x in (28, 32, 36):
        pen.line(OUTLINE, (x, 44), (x, 52), 2)
    _gloss(pen, (20, 14, 16, 10), alpha=70)


WATER_FRAMES = 3   # 水流循环帧数


def _draw_water(pen: _Pen, wave: int = 0) -> None:
    """水洼 blob：鼓包头顶 + 波纹高光随 wave ∈ 0..2 移动，无表情。"""
    phase = wave * math.tau / WATER_FRAMES
    bob = math.sin(phase) * 1.5
    _solid(pen, (64, 152, 238), (32, 19 + bob), 9)
    _solid_e(pen, (64, 152, 238), (10, 20, 44, 36))
    # 两条波纹随相位横向漂移 + 明暗呼吸
    dx = math.sin(phase) * 4
    a = 130 + int(50 * math.sin(phase + 1.2))
    pen.overlay(lambda p: (
        p.arc((45, 125, 200, a), (16 + dx, 36, 16, 10), 3.3, 6.1, 2),
        p.arc((45, 125, 200, a), (30 - dx, 42, 16, 10), 3.3, 6.1, 2),
    ))
    # 高光点在水面上滑动
    gx = 20 + math.sin(phase) * 5
    pen.overlay(lambda p: p.ellipse((255, 255, 255, 110), (gx, 24, 10, 7)))


_DRAWERS = {
    "ROCK": _draw_rock,
    "SKULL": _draw_skull,
}


def _load_sprite(name: str, size: int) -> pygame.Surface | None:
    path = ASSETS / f"{name.lower()}_0_1.png"
    if not path.exists():
        return None
    try:
        img = pygame.image.load(str(path)).convert_alpha()
        return pygame.transform.smoothscale(img, (size, size))
    except (pygame.error, FileNotFoundError):
        return None


def _generic_object(name: str, size: int) -> pygame.Surface:
    """未知物件的兜底：圆角色块 + 完整词。"""
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    k = size / CELL
    pen = _Pen(surf, k)
    color = OBJECT_COLORS.get(name, (160, 160, 160))
    pen.rect(color, (8, 8, CELL - 16, CELL - 16), radius=14)
    pen.rect(OUTLINE, (8, 8, CELL - 16, CELL - 16), OUTLINE_W, radius=14)
    label = _fit_label(name, int((CELL - 18) * k), int((CELL - 18) * k), (20, 20, 24), bold=True)
    surf.blit(label, label.get_rect(center=(size // 2, size // 2)))
    return surf


def _text_plaque(word: str, active: bool, size: int) -> pygame.Surface:
    """三类文字块（同一类统一字体/字色/背景）：

    - 名词：透明背景，粗体描边彩字（每词固定色）。
    - 连接词 IS/AND：透明背景，非粗体暖白描边字，与名词区分。
    - 属性词：蓝色填充圆角方块 + 白粗体字。
    激活态：名词/连接词底边金色亮条 + 字色提亮；属性词底色提亮 + 金色描边。
    """
    from ui.backdrop import outlined_text

    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    pen = _Pen(surf, size / CELL)
    k = size / CELL
    start = max(10, int(20 * k))
    if word in NOUNS or word in CONNECTORS:
        is_noun = word in NOUNS
        fg = NOUN_TEXT_COLORS.get(word, CONNECTOR_FG) if is_noun else CONNECTOR_FG
        if active:
            fg = tuple(min(255, c + 26) for c in fg)
        # 先用小字号量宽，再选能塞进格子的最大字号
        chosen = 9
        for fs in range(start, 8, -1):
            if _get_font(fs, bold=is_noun).size(word)[0] <= (CELL - 12) * k:
                chosen = fs
                break
        label = outlined_text(_get_font(chosen, bold=is_noun), word, fg, OUTLINE, max(2, int(2.4 * k)))
        surf.blit(label, label.get_rect(center=(size // 2, size // 2)))
        if active:
            # 底边金色亮条标激活
            lw = label.get_width()
            pen.rect(TEXT_GLOW, ((CELL - lw / k) / 2, 50, lw / k, 4), radius=2)
    else:
        # 属性词（含未知词兜底）：蓝底白字方块
        bg = PROP_BG_ACTIVE if active else PROP_BG
        rect = (4, 9, CELL - 8, CELL - 18)
        pen.rect(bg, rect, radius=10)
        pen.rect(TEXT_GLOW if active else PROP_EDGE, rect, 3, radius=10)
        pen.overlay(lambda p: p.rect((255, 255, 255, 40), (rect[0] + 4, rect[1] + 3, rect[2] - 8, 3), radius=2))
        label = _fit_label(
            word, int((CELL - 12) * k), int((CELL - 22) * k), (255, 255, 255),
            start=start, bold=True,
        )
        surf.blit(label, label.get_rect(center=(size // 2, size // 2)))
    return surf


def get_surface(
    name: str,
    is_text: bool,
    active: bool = True,
    size: int = CELL,
    facing: str = "down",
    walk: int = 0,
    mask: int = 0,
    wave: int = 0,
) -> pygame.Surface:
    """取贴图。size > CELL 时按目标尺寸重新绘制（矢量放大，不糊）。

    facing/walk 只对 BABA 物件生效；mask 只对 WALL 物件生效（autotile 掩码）；
    wave 只对 FLAG（0..3）/ WATER（0..2）物件生效，帧全部缓存。
    """
    key = (name, is_text, active, size, facing, walk, mask, wave)
    if key in _cache:
        return _cache[key]
    if is_text:
        surf = _text_plaque(name, active, size)
    elif name == "BABA":
        surf = pygame.Surface((size, size), pygame.SRCALPHA)
        _draw_baba(_Pen(surf, size / CELL), facing, walk)
    elif name == "WALL":
        surf = pygame.Surface((size, size), pygame.SRCALPHA)
        _draw_wall(_Pen(surf, size / CELL), mask)
    elif name == "FLAG":
        surf = pygame.Surface((size, size), pygame.SRCALPHA)
        _draw_flag(_Pen(surf, size / CELL), wave % FLAG_FRAMES)
    elif name == "WATER":
        surf = pygame.Surface((size, size), pygame.SRCALPHA)
        _draw_water(_Pen(surf, size / CELL), wave % WATER_FRAMES)
    else:
        surf = _load_sprite(name, size)
        if surf is None:
            drawer = _DRAWERS.get(name)
            if drawer is None:
                surf = _generic_object(name, size)
            else:
                surf = pygame.Surface((size, size), pygame.SRCALPHA)
                drawer(_Pen(surf, size / CELL))
    _cache[key] = surf
    return surf


def has_sprites() -> bool:
    return ASSETS.exists() and any(ASSETS.glob("*.png"))
