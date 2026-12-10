"""Bounded retries for ARQ tasks.

ARQ keeps a job in Redis until it finishes, so a worker that stops or dies does not lose it.
A task that fails is another matter: ARQ runs it again only if it raised ``Retry``, so every
task is registered through ``with_retries``.
"""

from __future__ import annotations

import asyncio
import functools
import logging
from collections.abc import Callable, Coroutine
from typing import Any

from arq.worker import Function, Retry, func

logger = logging.getLogger(__name__)

# One run and three retries, 5, 25 and 125 seconds apart.
MAX_TRIES = 4
TASK_TIMEOUT_S = 300


def with_retries(task: Callable[..., Coroutine[Any, Any, Any]]) -> Function:
    """Register ``task`` so that an exception or a timeout runs it again."""

    @functools.wraps(task)
    async def attempt(ctx: dict, *args: Any, **kwargs: Any) -> Any:
        try:
            return await asyncio.wait_for(task(ctx, *args, **kwargs), TASK_TIMEOUT_S)
        except Retry:
            raise
        except Exception as exc:
            job_try = ctx["job_try"]
            if job_try >= MAX_TRIES:
                raise
            delay = 5**job_try
            logger.warning(
                "%s failed (try %d of %d), again in %d s",
                task.__name__,
                job_try,
                MAX_TRIES,
                delay,
                exc_info=True,
            )
            raise Retry(defer=delay) from exc

    # ARQ's own timeout would drop the job for good, so ours has to fire first.
    return func(attempt, max_tries=MAX_TRIES, timeout=TASK_TIMEOUT_S + 30)
