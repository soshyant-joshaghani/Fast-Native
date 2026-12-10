"""A task that fails runs again, a limited number of times."""

import asyncio

import pytest
from arq.worker import Retry

from app.worker import retries
from app.worker.worker import WorkerSettings


async def unreachable(ctx):
    raise ConnectionError("the other service is down")


def attempt(task, job_try):
    return asyncio.run(retries.with_retries(task).coroutine({"job_try": job_try}))


@pytest.mark.parametrize(("job_try", "delay_s"), [(1, 5), (2, 25), (3, 125)])
def test_failed_task_is_retried_later(job_try, delay_s):
    with pytest.raises(Retry) as retry:
        attempt(unreachable, job_try)
    assert retry.value.defer_score == delay_s * 1000


def test_failed_task_is_given_up_after_the_last_try():
    with pytest.raises(ConnectionError):
        attempt(unreachable, retries.MAX_TRIES)


def test_task_that_hangs_is_retried(monkeypatch):
    monkeypatch.setattr(retries, "TASK_TIMEOUT_S", 0.01)

    async def hangs(ctx):
        await asyncio.sleep(5)

    with pytest.raises(Retry):
        attempt(hangs, 1)


def test_registered_tasks_are_retried_a_bounded_number_of_times():
    functions = WorkerSettings.functions
    assert "ping" in [function.name for function in functions]
    assert all(function.max_tries == retries.MAX_TRIES for function in functions)
