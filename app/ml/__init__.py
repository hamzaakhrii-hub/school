"""Machine-learning services used by RestoLux.

forecast       - demand forecasting per menu item (gradient boosting) + inventory reorder plan
recommender    - item-to-item recommendations and association rules from order baskets
sentiment      - review sentiment classifier (TF-IDF + logistic regression) with aspect detection
segmentation   - RFM customer segmentation (K-Means)
"""
import threading
import time


class TTLCache:
    """Tiny cache so models are not retrained on every request."""

    def __init__(self, ttl_seconds=600):
        self.ttl = ttl_seconds
        self._data = {}
        self._lock = threading.Lock()

    def get(self, key):
        with self._lock:
            hit = self._data.get(key)
            if hit and time.time() - hit[0] < self.ttl:
                return hit[1]
        return None

    def set(self, key, value):
        with self._lock:
            self._data[key] = (time.time(), value)

    def clear(self):
        with self._lock:
            self._data.clear()
