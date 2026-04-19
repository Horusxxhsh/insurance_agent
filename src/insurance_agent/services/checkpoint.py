from functools import lru_cache

try:
    from langgraph.checkpoint.memory import MemorySaver
except ImportError as exc:  # pragma: no cover
    raise ImportError("当前 langgraph 版本缺少 MemorySaver，请升级 langgraph") from exc


@lru_cache(maxsize=1)
def get_checkpointer():
    return MemorySaver()
