import asyncio
from collections.abc import Callable

import pytest

from aiothreading import Spawner, SpawnerJoinError, Thread, Worker


async def light_work() -> None:
    await asyncio.sleep(0.2)


async def hard_work() -> None:
    await asyncio.sleep(3)


async def some_math(a: int, b: int) -> int:
    # single event-loop cycle to simulate work being done.
    await asyncio.sleep(0)
    return a + b


class WorkException(Exception):
    pass


async def work_with_exception() -> None:
    await asyncio.sleep(0)
    raise WorkException()


@pytest.mark.anyio
async def test_spawner_cleanup(
    custom_loop_factory: Callable[[], asyncio.AbstractEventLoop],
) -> None:
    spawner = Spawner(loop_factory=custom_loop_factory)
    async with spawner:
        spawner.spawn(light_work)
        spawner.spawn(hard_work)
        assert len(spawner.running_threads()) == 2
        assert spawner.is_alive()
    # spawner should be closed at this point with threads
    # either terminated or cleansed.
    assert not spawner.is_alive()


@pytest.mark.anyio
async def test_spanwer_has_no_threads_if_all_work_completes(
    custom_loop_factory: Callable[[], asyncio.AbstractEventLoop],
) -> None:
    async with Spawner(loop_factory=custom_loop_factory) as spawner:
        spawner.spawn(light_work)
        spawner.spawn(light_work)
        await asyncio.sleep(0.4)
        assert len(spawner.running_threads()) == 0


@pytest.mark.anyio
async def test_spanwer_still_has_threads_if_work_is_incomplete(
    custom_loop_factory: Callable[[], asyncio.AbstractEventLoop],
) -> None:
    async with Spawner(loop_factory=custom_loop_factory) as spawner:
        spawner.spawn(light_work)
        spawner.spawn(hard_work)
        await asyncio.sleep(0.4)
        assert len(spawner.running_threads()) == 1


@pytest.mark.anyio
async def test_spawner_harvests_exceptions(
    custom_loop_factory: Callable[[], asyncio.AbstractEventLoop],
) -> None:
    with pytest.raises(SpawnerJoinError):
        async with Spawner(loop_factory=custom_loop_factory) as spawner:
            spawner.spawn(work_with_exception)
            await spawner.join()


@pytest.mark.anyio
async def test_spawner_passes_funciton_arguments(
    custom_loop_factory: Callable[[], asyncio.AbstractEventLoop],
) -> None:
    async with Spawner(loop_factory=custom_loop_factory) as spawner:
        # XXX: I don't encourage awaiting after spawning it's just
        # plain wrong and deafeats the purpose. so will await
        # after getting a thread.
        thread = spawner.spawn(some_math, 1, 2)
        item = await thread
        assert item == 3


@pytest.mark.anyio
async def test_spawner_invalid_thread_type(
    custom_loop_factory: Callable[[], asyncio.AbstractEventLoop],
) -> None:
    with pytest.raises(TypeError):
        async with Spawner(
            loop_factory=custom_loop_factory,
            worker_factory=Thread,  # type: ignore[arg-type]
        ) as spawner:
            spawner.spawn(some_math, 1, 2)


class MyWorker(Worker[object]):
    pass


@pytest.mark.anyio
async def test_spawner_thread_factory(
    custom_loop_factory: Callable[[], asyncio.AbstractEventLoop],
) -> None:
    async with Spawner(
        loop_factory=custom_loop_factory, worker_factory=MyWorker
    ) as spawner:
        thread = spawner.spawn(some_math, 1, 2)
        assert isinstance(thread, MyWorker)
        item = await thread
        assert item == 3
