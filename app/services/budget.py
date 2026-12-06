from contextlib import contextmanager
from contextvars import ContextVar
import time

_deadline = ContextVar("processing_deadline", default=None)

@contextmanager
def processing_budget():
    token = _deadline.set(time.monotonic() + 240)
    try:
        yield
    finally:
        _deadline.reset(token)

def timeout(maximum=120):
    deadline = _deadline.get()
    remaining = deadline - time.monotonic() if deadline is not None else maximum
    if remaining < 1:
        raise TimeoutError("Обработка превысила бюджет 240 секунд. Для демо используйте более короткое видео.")
    return min(maximum, remaining)
