"""关卡加载：levels/*.txt → State（文档 4.4）。

行内空格有意义（表示空地），只去掉行尾换行符，绝不 strip。
"""

from __future__ import annotations

from pathlib import Path

from .model import Level, Object, State

LEVELS_DIR = Path(__file__).resolve().parent.parent / "levels"


class LevelFormatError(ValueError):
    pass


def parse_level_text(text: str, legend: dict[str, tuple[str, bool]], number: int = 0) -> Level:
    name, hint = f"Level {number:02d}", ""
    rows: list[str] = []
    in_map = False
    for raw in text.split("\n"):
        line = raw.rstrip("\r")  # 只去换行符，保留行内空格
        if not in_map:
            if line.startswith("name:"):
                name = line[5:].strip()
            elif line.startswith("hint:"):
                hint = line[5:].strip()
            elif line.startswith("map:"):
                in_map = True
            continue
        if line == "":  # 地图以空行结束
            if rows:
                break
            continue
        rows.append(line)

    if not rows:
        raise LevelFormatError("地图为空")

    width = len(rows[0])
    if any(len(r) != width for r in rows):
        raise LevelFormatError(
            f"行长度不等：{[len(r) for r in rows]}（应为 {width}）"
        )

    objects: list[Object] = []
    oid = 0
    for y, row in enumerate(rows):  # 从左到右、从上到下分配 id
        for x, ch in enumerate(row):
            entry = legend.get(ch)
            if entry is None:
                if ch in (".", " "):
                    continue
                raise LevelFormatError(f"未知字符 {ch!r} 于 ({x},{y})")
            word, is_text = entry
            objects.append((oid, word, x, y, is_text))
            oid += 1

    state: State = tuple(objects)
    return Level(number, name, hint, width, len(rows), state)


def load_level(number: int, levels_dir: Path | None = None) -> Level:
    from levels.legend import LEGEND  # 数据在函数内按需取，保持 engine 顶层零上层依赖

    directory = levels_dir or LEVELS_DIR
    path = directory / f"level{number:02d}.txt"
    return parse_level_text(path.read_text(encoding="utf-8"), LEGEND, number)


def load_all(levels_dir: Path | None = None) -> list[Level]:
    directory = levels_dir or LEVELS_DIR
    return [load_level(n, directory) for n in range(1, 7)]