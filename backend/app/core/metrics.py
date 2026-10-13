"""轻量级内存指标收集器：阶段计时、计数器、Token / 成本统计。"""

import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass


@dataclass
class StageRecord:
    count: int = 0
    total_ms: float = 0.0

    @property
    def avg_ms(self) -> float:
        return round(self.total_ms / self.count, 2) if self.count else 0.0


# deepseek-flash 空闲时段单价（元 / 百万 token），用于成本估算
_FLASH_INPUT_PRICE = 1.0
_FLASH_OUTPUT_PRICE = 4.0


class Metrics:
    def __init__(self):
        self._lock = threading.Lock()
        self.counters: dict[str, int] = {}
        self.stages: dict[str, StageRecord] = {}
        self.llm_calls = 0
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.start_time = time.time()

    def incr(self, name: str, amount: int = 1) -> None:
        with self._lock:
            self.counters[name] = self.counters.get(name, 0) + amount

    @contextmanager
    def stage_timer(self, name: str):
        start = time.perf_counter()
        try:
            yield
        finally:
            elapsed_ms = (time.perf_counter() - start) * 1000
            with self._lock:
                record = self.stages.setdefault(name, StageRecord())
                record.count += 1
                record.total_ms += elapsed_ms

    def record_llm_usage(
        self, prompt_tokens: int, completion_tokens: int
    ) -> None:
        with self._lock:
            self.llm_calls += 1
            self.prompt_tokens += prompt_tokens
            self.completion_tokens += completion_tokens

    def estimated_cost_yuan(self) -> float:
        return round(
            self.prompt_tokens / 1_000_000 * _FLASH_INPUT_PRICE
            + self.completion_tokens / 1_000_000 * _FLASH_OUTPUT_PRICE,
            4,
        )

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "uptime_seconds": int(time.time() - self.start_time),
                "llm": {
                    "calls": self.llm_calls,
                    "prompt_tokens": self.prompt_tokens,
                    "completion_tokens": self.completion_tokens,
                    "estimated_cost_yuan(flash)": self.estimated_cost_yuan(),
                },
                "stages": {
                    name: {
                        "count": rec.count,
                        "total_ms": round(rec.total_ms, 2),
                        "avg_ms": rec.avg_ms,
                    }
                    for name, rec in self.stages.items()
                },
                "counters": dict(self.counters),
            }


metrics = Metrics()
