"""Minimal per-stage tracing: a trace id + stage latencies for observability."""

from __future__ import annotations

import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field

from soc_triage.utils.logger import get_logger

logger = get_logger("tracing")


@dataclass
class Trace:
    trace_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    stages: dict[str, float] = field(default_factory=dict)

    @contextmanager
    def stage(self, name: str):
        start = time.perf_counter()
        try:
            yield
        finally:
            dt = (time.perf_counter() - start) * 1000
            self.stages[name] = round(dt, 2)
            logger.info("trace=%s stage=%s latency_ms=%.2f", self.trace_id, name, dt)
