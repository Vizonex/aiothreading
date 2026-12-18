# Copyright 2026 Vizoenx
# Licensed under the MIT license

import asyncio
from collections.abc import Callable, Coroutine, Sequence
from functools import partial
from typing import Any, Self

from aiologic import CountdownEvent

from .core import Worker
from .types import TA, PrematureStopException, T


class SpawnerJoinError(ExceptionGroup):
    """Raised when a group of worker threads raise exceptions."""


class Spawner:
    """Handles thread creation and destruction of an
    isolated number of threads."""

    __slots__ = (
        "_empty",
        "_daemon",
        "_initializer",
        "_initargs",
        "_loop_factory",
        "_loop",
        "_worker_factory",
        "_threads",
        "__weakref__",
    )

    def __init__(
        self,
        loop: asyncio.AbstractEventLoop | None = None,
        daemon: bool | None = None,
        initializer: Callable[..., Any] | None = None,
        initargs: Sequence[Any] = (),
        loop_factory: Callable[[], asyncio.AbstractEventLoop] | None = None,
        worker_factory: (
            Callable[..., Worker[Any]] | type[Worker[Any]]
        ) = Worker,
    ) -> None:
        """
        Initializes the thread group.

        :param daemon: all worker threads created are daemons
        :param initializer: callback for thread in initialization
        :param initargs: initializer's arguments
        :param loop_factory: loop factory for separate threads
        :param worker_factory: handles thread creation
        :param loop: currently used loop to supply to this spawner.
            It plays an importance with handling thread cleanup.
        """
        self._daemon = daemon
        self._initializer = initializer
        self._initargs = initargs
        self._loop_factory = loop_factory
        self._worker_factory = worker_factory
        self._loop = loop or asyncio.get_event_loop()
        self._empty = CountdownEvent()

        # hold onto threads that are made.
        self._threads: set[Worker[Any]] = set()
        super().__init__()

    # automatic cleanup handler for finished threads.
    def _remove_thread(self, thread: Worker[Any]) -> None:
        self._threads.remove(thread)
        self._empty.down()

    # NOTE: The reason we don't have a kwargs setup
    # for spawning is due to the limitations of being
    # allowed to pass custom names to a thread, it's also a bit cheesy
    # to pass multiple arguments off to be spawned
    # in an isolated thread. Dataclasses can be a bit
    # more organized for that attention to detail.
    def spawn(
        self,
        fn: Callable[[*TA], Coroutine[Any, Any, T]],
        *args: *TA,
        name: str | None = None,
    ) -> Worker[T]:
        """Spawns a new thread.

        :param fn: function to pass.
        :param args: function's arguments.
        :param name: name of target thread.

        :raises TypeError: if thread created
            is not a :class:`Worker` class or
            subclass.
        """

        thread = self._worker_factory(
            target=fn,
            args=args,
            name=name,
            daemon=self._daemon,
            initargs=self._initargs,
            loop_factory=self._loop_factory,
            finalizer=partial(
                self._loop.call_soon_threadsafe,
                self._remove_thread,  # type: ignore[arg-type]
            ),
        )
        if not isinstance(thread, Worker):
            # Thread hasn't been started yet
            # so it's safe to exit here.
            raise TypeError(
                f"only worker threads are acceptable, not"
                f" {type(thread).__name__!r}"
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
        self,
        timeout: float | None = None,
        *,
        suppress_exceptions: bool = False,
    ) -> None:
        """Joins all threads spawned by this group together
        until there are none left to be joined.

        :param timeout: the amount of time to wait on threads before
            giving up and raising a `TimeoutError`.

        :param suppress_exceptions: suppresses worker thread
            exceptions.

        :raises SpawnerJoinError: if exceptions were collected
            and suppress_exceptions is False.

        :raises TimeoutError: if timeout expires before
            threads finished the work.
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
                        w.exception
                        for w in threads
                        if w.exception is not None
                        and not isinstance(w.exception, PrematureStopException)
                    ]
                ):
                    # Pretty ignorable issue but we have list[BaseException]
                    # not Sequence[Exception] might change this later.
                    raise SpawnerJoinError(
                        "some spawned threads have failed their jobs",
                        exceptions,  # type: ignore[arg-type]
                    )

    def is_alive(self) -> bool:
        """Determines if there are threads still running or not."""
        return not bool(self._empty)

    async def aclose(self) -> None:
        """Stops all spawned in threads and proceeds to close them and then
        waits for all threads to be cleaned up."""
        for worker in self.running_threads():
            worker.terminate()
        await self._empty

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *args: Any, **kwargs: Any) -> None:
        await self.aclose()


def spawn(
    fn: Callable[[*TA], Coroutine[Any, Any, T]],
    *args: *TA,
    name: str | None = None,
    daemon: bool | None = None,
    initializer: Callable[..., Any] | None = None,
    initargs: Sequence[Any] = (),
    loop_factory: Callable[[], asyncio.AbstractEventLoop] | None = None,
    finalizer: Callable[[Worker[Any]], Any] | None = None,
) -> Worker[T]:
    """Spawns a single worker thread to utilize
    and then proceeds to run it. For more
    customization, managed cleanup or subclass
    options of the :class:`Worker` thread or
    multiple threads with managed cleanups use
    the provided :class:`Spawner`

    :param fn: the asynchronous function to pass
    :param args: the function arguments to pass
    :param name: the thread's name to pass
    :param daemon: turns the thread into a daemon
    :param initializer: initializer callback to
        the target thread.
    :param initargs: sequence or tuple containing
        callback arguments.
    :param loop_factory: target thread's selected
        event loop maker.
    :param finalizer: callback signal to fire off
        when thread worker completes it's job.
    """
    worker = Worker(
        target=fn,
        args=args,
        name=name,
        daemon=daemon,
        initializer=initializer,
        initargs=initargs,
        loop_factory=loop_factory,
        finalizer=finalizer,
    )
    worker.start()
    return worker
