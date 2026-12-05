from __future__ import annotations

import json
import logging
import time

from app.core.config import settings
from app.core.logging import configure_logging
from app.services.analysis_service import execute_analysis

logger = logging.getLogger(__name__)


def main() -> None:
    configure_logging()
    if not settings.redis_url:
        raise SystemExit("REDIS_URL is required for the Redis worker.")
    import redis

    client = redis.Redis.from_url(settings.redis_url)
    logger.info("CodeAtlas Redis analysis worker started")
    while True:
        item = client.brpop("codeatlas:analysis", timeout=5)
        if not item:
            continue
        try:
            payload = json.loads(item[1])
            execute_analysis(
                payload["repository_id"],
                payload["analysis_id"],
                payload.get("options") or {},
            )
        except Exception:
            logger.exception("Redis analysis job failed")
            time.sleep(1)


if __name__ == "__main__":
    main()
