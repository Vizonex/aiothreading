# Copyright 2026 Vizoenx
# Licensed under the MIT license

import asyncio
from collections.abc import Callable, Coroutine, Sequence
from typing import Any, Self
from warnings import warn

from aiologic import CountdownEvent

from .core import Worker
from .types import TA, LoopInitializer, T


class SpawnerJoinError(ExceptionGroup):
    """Raised when a group of worker threads raise exceptions."""


class Spawner:
    """Handles thread creation and desturction of an
    isolated group of threads."""

    __slots__ = (
        "_empty",
        "_daemon",
        "_initializer",
        "_initargs",
        "_loop_initializer",
        "_loop",
        "_thread_factory",
        "_threads",
        "__weakref__",
    )

    def __init__(
        self,
        loop: asyncio.AbstractEventLoop | None = None,
        daemon: bool | None = None,
        initializer: Callable[..., Any] | None = None,
        initargs: Sequence[Any] = (),
        loop_initializer: LoopInitializer | None = None,
        thread_factory: Callable[..., Worker[Any]]
        | type[Worker[Any]] = Worker,
    ) -> None:
        """
        :param loop: loop to supply to this spawner
            (handles cleanup)
        :param daemon: threads created are daemon
        :param initializer: callback for thread in initialization
        :param initargs: initializer's arguments
        :param loop_initializer: loop factory for separate threads
        :param thread_factory: handles thread creation
        """
        self._daemon = daemon
        self._initializer = initializer
        self._initargs = initargs
        self._loop_initializer = loop_initializer
        self._thread_factory = thread_factory
        self._loop = loop or asyncio.get_event_loop()
        self._empty = CountdownEvent()

        # hold onto threads that are made.
        self._threads: set[Worker[Any]] = set()
        super().__init__()

    # automatic cleanup handler for finished threads.
    def _remove_thread(self, thread: Worker[Any]) -> None:
        self._threads.discard(thread)
        self._empty.down()

    def _remove_thread_safely(self, thread: Worker[Any]) -> None:
        self._loop.call_soon_threadsafe(self._threads.discard, thread)

    def spawn(
        self,
        fn: Callable[[*TA], Coroutine[Any, Any, T]],
        *args: *TA,
        name: str | None = None,
    ) -> Worker[T]:
        """Spawns a new thread."""
        thread = self._thread_factory(
            target=fn,
            args=args,
            name=name,
            daemon=self._daemon,
            initargs=self._initargs,
            loop_initializer=self._loop_initializer,
            finalizer=self._remove_thread_safely,
        )
        if not isinstance(thread, Worker):
            warn(
                "thread was not a worker thread, "
                "this can mess with the join function if your "
                "goal is collecting exceptions be sure you know "
                "**exactly what your doing**",
                UserWarning,
            )

        self._empty.up()
        self._threads.add(thread)
        thread.start()
        return thread

    def running_threads(self) -> list[Worker[Any]]:
        """Obtains a copy of the currently running threads that are apart
        of this :class:`Spawner`"""
        return list(self._threads)

    async def join(
        self, timeout: float | None = None, suppress_exceptions: bool = False
    ) -> None:
        """Joins all threads spawned by this group together
        until there are none left to be joined.
        """

        # Overlapping threads are possible which is why an
        # asynchronous timeout is utilzied.
        async with asyncio.timeout(timeout):
            while threads := self.running_threads():
                # return exceptions to prevent un-joined
                # threads from being cancelled on us.
                await asyncio.gather(*threads, return_exceptions=True)

                # Hold timer hostage until we know if
                # there are exceptions being carried.
                if not suppress_exceptions and (
                    exceptions := [
                        w.exception for w in threads if w.exception is not None
                    ]
                ):
                    # Pretty ignorable issue but we have list[BaseException]
                    # not Sequence[Exception] might change this later.
                    raise SpawnerJoinError(
                        "some spawned threads have failed their jobs",
                        exceptions,  # type: ignore[arg-type]
                    )

    async def close(self) -> None:
        """Stops all spawned in threads and proceeds to close them and then
        waits for all threads to be cleaned up."""
        for worker in self.running_threads():
            worker.terminate()
        await self._empty

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *args: Any, **kwargs: Any) -> None:
        await self.close()


def spawn(
    fn: Callable[[*TA], Coroutine[Any, Any, T]],
    *args: *TA,
    name: str | None = None,
    daemon: bool | None = None,
    initializer: Callable[..., Any] | None = None,
    initargs: Sequence[Any] = (),
    loop_initializer: LoopInitializer | None = None,
    finalizer: Callable[[Worker[Any]], Any] | None = None,
) -> Worker[T]:
    """Spawns a single worker thread to utilize
    and then proceeds runs it."""
    worker = Worker(
        target=fn,
        args=args,
        name=name,
        daemon=daemon,
        initializer=initializer,
        initargs=initargs,
        loop_initializer=loop_initializer,
        finalizer=finalizer,
    )
    worker.start()
    return worker
