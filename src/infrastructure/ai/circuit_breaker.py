import logging
import threading
import time
from enum import Enum

logger = logging.getLogger(__name__)


class CircuitState(Enum):
    """Possible states of the provider circuit breaker."""

    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


class ProviderUnavailableException(Exception):
    """Raised when the circuit breaker is OPEN and rejects the request instantly."""


class CircuitBreaker:
    """A circuit breaker protecting against cascading provider failures."""

    def __init__(self, failure_threshold: int = 5, recovery_timeout: float = 30.0) -> None:
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.failure_count = 0
        self.state = CircuitState.CLOSED
        self.last_failure_time = 0.0
        self._lock = threading.Lock()

    def record_failure(self) -> None:
        """Record a provider failure and trip the breaker if threshold is reached."""
        with self._lock:
            self.failure_count += 1
            self.last_failure_time = time.time()
            if self.state == CircuitState.HALF_OPEN:
                self.state = CircuitState.OPEN
            elif self.state == CircuitState.CLOSED and self.failure_count >= self.failure_threshold:
                self.state = CircuitState.OPEN
                logger.error("Circuit Breaker OPENED! Too many consecutive failures.")

    def record_success(self) -> None:
        """Reset failure counters and close the circuit after a successful call."""
        with self._lock:
            self.failure_count = 0
            if self.state == CircuitState.HALF_OPEN:
                self.state = CircuitState.CLOSED
                logger.info("Circuit Breaker CLOSED. Service recovered.")

    def can_execute(self) -> bool:
        """Return whether requests are permitted to pass through the breaker."""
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
                # Allow probe requests in HALF_OPEN
                return True
        return True


class CircuitBreakerRegistry:
    """Isolates circuit breakers per provider."""

    def __init__(self) -> None:
        self._breakers: dict[str, CircuitBreaker] = {}
        self._lock = threading.Lock()

    def get_breaker(self, provider_name: str) -> CircuitBreaker:
        """Get or initialize the circuit breaker for the given provider name."""
        with self._lock:
            if provider_name not in self._breakers:
                self._breakers[provider_name] = CircuitBreaker()
            return self._breakers[provider_name]


breaker_registry = CircuitBreakerRegistry()
