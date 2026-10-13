"""短期记忆：滑动窗口保留最近 N 轮消息。"""

from app.core.config import settings


class ShortTermMemory:
    def __init__(self, window: int | None = None):
        self.window = window or settings.short_term_window
        self.messages: list[dict] = []

    def add(self, role: str, content: str) -> None:
        self.messages.append({"role": role, "content": content})
        self.messages = self.messages[-self.window :]

    def get(self) -> list[dict]:
        return list(self.messages)

    def clear(self) -> None:
        self.messages.clear()
