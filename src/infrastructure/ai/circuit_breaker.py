import time
from enum import Enum
import threading
import logging
from typing import Callable, Any
from functools import wraps
import httpx

logger = logging.getLogger(__name__)


class CircuitState(Enum):
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


class ProviderUnavailableException(Exception):
    """Raised when the circuit breaker is OPEN and rejects the request instantly."""
    pass


class CircuitBreaker:
    """A circuit breaker protecting against cascading provider failures."""

    def __init__(self, failure_threshold: int = 5, recovery_timeout: float = 30.0):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.failure_count = 0
        self.state = CircuitState.CLOSED
        self.last_failure_time = 0.0
        self._lock = threading.Lock()

    def record_failure(self):
        with self._lock:
            self.failure_count += 1
            self.last_failure_time = time.time()
            if self.state == CircuitState.HALF_OPEN:
                self.state = CircuitState.OPEN
            elif self.state == CircuitState.CLOSED and self.failure_count >= self.failure_threshold:
                self.state = CircuitState.OPEN
                logger.error("Circuit Breaker OPENED! Too many consecutive failures.")

    def record_success(self):
        with self._lock:
            self.failure_count = 0
            if self.state == CircuitState.HALF_OPEN:
                self.state = CircuitState.CLOSED
                logger.info("Circuit Breaker CLOSED. Service recovered.")

    def can_execute(self) -> bool:
        with self._lock:
            if self.state == CircuitState.CLOSED:
                return True
            if self.state == CircuitState.OPEN:
                if time.time() - self.last_failure_time > self.recovery_timeout:
                    self.state = CircuitState.HALF_OPEN
                    logger.info("Circuit Breaker HALF_OPEN. Probing service...")
                    return True
                return False
            if self.state == CircuitState.HALF_OPEN:
                # Already probing (we could limit to 1 concurrent probe, but for simplicity we allow execution in HALF_OPEN)
                return True
        return True


class CircuitBreakerRegistry:
    """Isolates circuit breakers per provider."""
    def __init__(self):
        self._breakers: dict[str, CircuitBreaker] = {}
        self._lock = threading.Lock()

    def get_breaker(self, provider_name: str) -> CircuitBreaker:
        with self._lock:
            if provider_name not in self._breakers:
                self._breakers[provider_name] = CircuitBreaker()
            return self._breakers[provider_name]


breaker_registry = CircuitBreakerRegistry()
