"""Read-only KRX counters scoped to one scan phase on its calling context."""

from collections import Counter
from contextlib import contextmanager
from contextvars import ContextVar
from time import perf_counter

from streamlit.logger import get_logger

_logger = get_logger(__name__)
_current = ContextVar("krx_scan_observation", default=None)


@contextmanager
def observe(scan_id, market, chunk, request, phase, counts, shared_cache_size):
    counters = Counter()
    marker = _current.set(counters)
    started = perf_counter()
    try:
        yield
    finally:
        _current.reset(marker)
        processed, saved = counts()
        failures = {key[1]: value for key, value in counters.items() if isinstance(key, tuple)}
        metrics = {key: value for key, value in counters.items() if isinstance(key, str)}
        _logger.info(
            "KRX scan_id=%s market=%s chunk=%s request=%s phase=%s processed=%s saved=%s "
            "elapsed_ms=%d logical=%d cache_hits=%d network=%d metrics=%s date_failures=%s "
            "shared_cache_entries=%d",
            scan_id, market, chunk, request, phase, processed, saved,
            round((perf_counter() - started) * 1000), counters["logical"],
            counters["cache_hits"], counters["network"], metrics, failures, shared_cache_size(),
        )


def count(name):
    counters = _current.get()
    if counters is not None:
        counters[name] += 1


@contextmanager
def network_request(date):
    counters = _current.get()
    if counters is None:
        yield {}
        return
    counters["network"] += 1
    started = perf_counter()
    outcome = {"kind": "interrupted"}
    try:
        yield outcome
    except Exception:
        outcome = {"kind": "error", "status": outcome.get("status")}
        raise
    finally:
        kind = outcome["kind"]
        counters[kind] += 1
        if kind in ("error", "empty"):
            counters[("date", date)] += 1
        if outcome.get("status") is not None:
            counters[f"http_{outcome['status']}"] += 1
        counters["network_ms"] += round((perf_counter() - started) * 1000)
