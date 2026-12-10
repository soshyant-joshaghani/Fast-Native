from app.core.arq import get_redis_settings
from app.worker.retries import with_retries
from app.worker.tasks import ping


class WorkerSettings:
    functions = [with_retries(ping)]
    redis_settings = get_redis_settings()
