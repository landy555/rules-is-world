"""规则引擎：纯 Python 逻辑，零第三方依赖，不认识任何图形库。"""

from .model import (
    DIR_BY_KEY,
    DIRS,
    DOWN,
    LEFT,
    RIGHT,
    UP,
    Dir,
    Event,
    Level,
    Object,
    Outcome,
    State,
    state_key,
)
from .rules import Rule, compute_props, parse_rules
from .turn import judge, resolve_interactions, step

__all__ = [
    "Dir",
    "Event",
    "Level",
    "Object",
    "Outcome",
    "Rule",
    "State",
    "UP",
    "DOWN",
    "LEFT",
    "RIGHT",
    "DIRS",
    "DIR_BY_KEY",
    "state_key",
    "parse_rules",
    "compute_props",
    "step",
    "judge",
    "resolve_interactions",
]