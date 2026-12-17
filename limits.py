"""記憶體內的流量限制（token bucket）。重啟後歸零。"""
import threading
import time


class Limiter:
    """每個 key 最多連續 burst 次，之後每 every 秒補回 1 次。"""

    def __init__(self, burst, every):
        self.burst, self.every = burst, every
        self._buckets = {}
        self._lock = threading.Lock()

    def take(self, key):
        """成功回傳 0，否則回傳還要等幾秒。"""
        now = time.monotonic()
        with self._lock:
            if len(self._buckets) > 10000:  # 已補滿的 bucket 等同不存在
                full = self.burst * self.every
                self._buckets = {k: v for k, v in self._buckets.items() if now - v[1] < full}
            tokens, at = self._buckets.get(key, (self.burst, now))
            tokens = min(self.burst, tokens + (now - at) / self.every)
            if tokens < 1:
                self._buckets[key] = (tokens, now)
                return (1 - tokens) * self.every
            self._buckets[key] = (tokens - 1, now)
            return 0
