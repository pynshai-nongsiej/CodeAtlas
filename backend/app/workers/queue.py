from __future__ import annotations

import json
import logging
import threading
from concurrent.futures import ThreadPoolExecutor

from app.core.config import settings
from app.services.analysis_service import execute_analysis

logger = logging.getLogger(__name__)

_executor: ThreadPoolExecutor | None = None
_lock = threading.Lock()


def _get_executor() -> ThreadPoolExecutor:
    global _executor
    with _lock:
        if _executor is None:
            _executor = ThreadPoolExecutor(
                max_workers=max(1, settings.worker_threads),
                thread_name_prefix="codeatlas-analysis",
            )
        return _executor


def enqueue_analysis(repository_id: str, analysis_id: str, options: dict | None = None) -> None:
    """Schedule repository analysis.

    The default local deployment uses an in-process worker pool. When
    ``USE_REDIS_QUEUE=true`` and a Redis URL are configured, jobs are pushed to a
    Redis list consumed by ``python -m app.workers.redis_worker``.
    """
    if settings.use_redis_queue and settings.redis_url:
        try:
            import redis

            client = redis.Redis.from_url(settings.redis_url)
            client.rpush(
                "codeatlas:analysis",
                json.dumps(
                    {
                        "repository_id": repository_id,
                        "analysis_id": analysis_id,
                        "options": options or {},
                    }
                ),
            )
            logger.info("Queued analysis via Redis analysis_id=%s", analysis_id)
            return
        except Exception as exc:  # pragma: no cover - infrastructure fallback
            logger.warning("Redis queue unavailable (%s); falling back to local worker", exc)
    _get_executor().submit(execute_analysis, repository_id, analysis_id, options or {})
    logger.info("Queued analysis via local worker analysis_id=%s", analysis_id)


def run_synchronously(repository_id: str, analysis_id: str, options: dict | None = None) -> None:
    execute_analysis(repository_id, analysis_id, options or {})
