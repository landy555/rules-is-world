"""架构守卫：engine/ 源码不许出现 pygame（文档 3.3）。"""

from __future__ import annotations

import ast
from pathlib import Path

ENGINE_DIR = Path(__file__).resolve().parent.parent / "engine"


def _engine_files() -> list[Path]:
    return sorted(ENGINE_DIR.rglob("*.py"))


def test_engine_dir_not_empty():
    assert len(_engine_files()) >= 7


def test_engine_source_has_no_pygame():
    offenders = []
    for path in _engine_files():
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if "pygame" in line.lower():
                offenders.append(f"{path.name}:{lineno}: {line.strip()}")
    assert not offenders, "engine/ 出现 pygame：\n" + "\n".join(offenders)


def test_engine_imports_only_stdlib_and_engine():
    allowed_roots = {
        "__future__", "enum", "typing", "pathlib", "collections", "dataclasses",
        "heapq", "time", "math", "itertools", "functools", "json", "engine",
    }
    for path in _engine_files():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                roots = [a.name.split(".")[0] for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                if node.level:  # 相对 import
                    continue
                roots = [(node.module or "").split(".")[0]]
            else:
                continue
            for root in roots:
                if root == "levels":
                    # 只允许 load_level 内部按需取字符表（数据注入），不得顶层依赖
                    assert path.name == "loader.py", f"{path.name} 不应 import levels"
                    continue
                assert root in allowed_roots, f"{path.name} 越界 import: {root}"


def test_engine_does_not_import_upper_layers_at_module_scope():
    """engine 顶层不得 import ui/tools/levels；数据依赖由调用方注入。"""
    for path in _engine_files():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in tree.body:
            mods = []
            if isinstance(node, ast.Import):
                mods = [a.name.split(".")[0] for a in node.names]
            elif isinstance(node, ast.ImportFrom) and not node.level:
                mods = [(node.module or "").split(".")[0]]
            for m in mods:
                assert m not in {"ui", "tools", "levels", "main"}, f"{path.name} 顶层 import {m}"