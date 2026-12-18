# 规则即世界 · Baba Is You 式规则改写解谜原型

网格推箱子的外形 + 可推动的「规则文字」。每走一步，引擎重新扫描全图，
把 `名词 IS 属性` 的句子变成世界法则；推开一个字，法则立刻改变。

- 引擎（`engine/`）是纯 Python，不依赖 pygame，可被测试 / 求解器 / 渲染层共用
- 六关递进教学，全部由 BFS 求解器验证有解
- 撤销 / 重置任意步；贴图缺失时自动回退为色块 + 单词

## 三条命令跑起来

```bash
# 1. 装依赖（本机已有 .venv 可跳过）
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt

# 2. 玩
.venv/bin/python main.py

# 3. 跑测试
.venv/bin/python -m pytest -q
```

## 其它常用命令

```bash
.venv/bin/python -m tools.solve_level all   # 六关可解性 + 最短步数 + 按键序列
.venv/bin/python -m tools.solve_level 3     # 只跑第 3 关
.venv/bin/python -m tools.smoke_test        # 无头自检（不开窗口）
```

## 操作

| 键 | 作用 |
|---|---|
| 方向键 / WASD | 移动（长按连走） |
| Z | 撤销（重置也可撤销） |
| R | 重置本关 |
| Esc | 回选关 |
| 1–6 | 选关界面直接进关 |
| H | 提示（用求解器算当前局面的解，可能耗时数秒） |
| Enter | 胜利后进入下一关 |

## 目录

```
engine/   纯逻辑：规则解析 / 连锁推动 / 回合结算 / 撤销 / 关卡加载
levels/   六关地图（纯文本，行内空格 = 空地）+ 字符对照表
tools/    BFS 求解器、CLI、无头自检
ui/       pygame 渲染 / 输入 / 贴图回退 / 场景
tests/    pytest（含「engine 不许出现 pygame」的架构守卫）
```

引擎语义以 `engine/` 源码为准：规则解析看 `rules.py`，连锁推动看 `movement.py`，回合结算看 `turn.py`。