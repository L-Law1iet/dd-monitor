"""In-memory rate limiting (token bucket). Resets on restart."""
import threading
import time


class Limiter:
    """Each key gets up to burst requests in a row, then 1 more every `every` seconds."""

    def __init__(self, burst, every):
        self.burst, self.every = burst, every
        self._buckets = {}
        self._lock = threading.Lock()

    def take(self, key):
        """Return 0 on success, otherwise the number of seconds to wait."""
        now = time.monotonic()
        with self._lock:
            if len(self._buckets) > 10000:  # a full bucket is the same as no bucket
                full = self.burst * self.every
                self._buckets = {k: v for k, v in self._buckets.items() if now - v[1] < full}
            tokens, at = self._buckets.get(key, (self.burst, now))
            tokens = min(self.burst, tokens + (now - at) / self.every)
            if tokens < 1:
                self._buckets[key] = (tokens, now)
                return (1 - tokens) * self.every
            self._buckets[key] = (tokens - 1, now)
            return 0
