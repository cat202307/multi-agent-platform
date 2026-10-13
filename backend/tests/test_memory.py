"""短期记忆滑动窗口测试。"""

from app.memory.short_term import ShortTermMemory


def test_window_eviction():
    mem = ShortTermMemory(window=3)
    for i in range(5):
        mem.add("user", f"msg{i}")
    msgs = mem.get()
    assert len(msgs) == 3
    # 只保留最后 3 条
    assert [m["content"] for m in msgs] == ["msg2", "msg3", "msg4"]


def test_clear():
    mem = ShortTermMemory(window=5)
    mem.add("user", "x")
    mem.clear()
    assert mem.get() == []
