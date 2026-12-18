"""撤销栈（文档 5.7）。状态是不可变元组，push 只存引用。"""

from __future__ import annotations

from .model import State

MAX_DEPTH = 2000


class History:
    def __init__(self, initial: State) -> None:
        self.stack: list[State] = [initial]

    @property
    def current(self) -> State:
        return self.stack[-1]

    def push(self, state: State) -> None:
        self.stack.append(state)
        if len(self.stack) > MAX_DEPTH:  # 超出上限丢弃最早的
            del self.stack[0]

    def undo(self) -> State:
        if len(self.stack) > 1:
            self.stack.pop()
        return self.stack[-1]

    def reset(self, initial: State) -> None:
        self.push(initial)  # 重置本身也可撤销

    def __len__(self) -> int:
        return len(self.stack) - 1