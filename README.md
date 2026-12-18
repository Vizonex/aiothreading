# AioThreading

A Fork of aiomultiprocess built around threading for enhancing performance whenever processes can't be used


[![PyPI version](https://badge.fury.io/py/aiothreading.svg)](https://badge.fury.io/py/aiothreading)
[![PyPI - Downloads](https://img.shields.io/pypi/dm/aiothreading)](https://badge.fury.io/py/aiothreading)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![code style](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/ambv/black)


__After 6 years of waiting, it finally exists.__ This library was inspired by the amazing work of Amyreese and the other contributors of [aiomultiprocess](https://github.com/omnilib/aiomultiprocess) as well as the original ThreadPoolExecutor apart of the python standard library, originally my plan was to write my own threadpool that could do this and many different versions were attempted by me over the past 2 years which all of them had problems of their own such as workers failing to exit properly and more. Eventlually I had decided to fork this branch off instead with the goal of implementing this feature that I have long wanted which was asyncio but with threads. There are some occasions where this can be useful such as running a discord bot and http server at the same time when you only have so many computer cpu cores to work with. This can come in handy when you do not need to spawn or fork in a process but at the same time you need to reduce the main loop's overall workload which can be helpful if your goal is to send multiple http requests for instance as sometimes some things can block that you didn't indend or expect to be blocked that shouldn't, aiothreading attempts solve these problems and more of them. The best part of all, no more having to ask on sites like stackoverflow about how to run a thread with an asyncio eventloop, I have just solved that problem.



## Installation

``` 
pip install aiothreading
```



## Examples 

### Threads
```python
from aiothreading import Thread, Worker
from aiohttp import request


async def do_request(link: str) -> str:
    async with request("GET", link) as resp:
        # get data before closing
        data = await resp.json()
    print(f"Your IP address is: {data['origin']}")
    return data["origin"]


async def main():
    thread = Thread(target=do_request, args="https://httpbin.org/ip")
    thread.start()
    # to join the thread you can either await it or join it
    await thread.join()

    # This will also work...
    await thread


async def worker():
    # Workers have the ability to return items after execution completes...
    # NOTE: Workers will be renamed to ThreadWorker in a future update so aiomutliprocess doesn't collide with this class object
    worker = Worker(target=do_request, args="https://httpbin.org/ip")
    worker.start()

    await worker.join()
    ip = worker.result
    print(ip)
```

## Integrating with Uvloop or Winloop

A Faster eventloop such as __uvloop__ or __winloop__ have been programmed to have better performance than python's stdlib asyncio 
The ThreadPool and Threads and Workers can be used to make your threads run a bit faster.

> [!WARNING]
> Those who have been familiar with aiothreading's old
> parameter style should know that the name loop_initializer has now been deprecated and it will be removed in __0.6.0__, users should switch to using the new loop_factory parameter it does the exact same thing as before but it's a better name and is more widely known about.
>
> SEE: https://github.com/Vizonex/aiothreading/issues/49 for details.

```python
# Import uvloop if your not on windows
import platform

if platform.platform == "Windows":
    import winloop as uvloop
else:
    import uvloop

from aiothreading import Thread, Worker, ThreadPool

await Thread(target=some_coro, loop_factory=uvloop.new_event_loop)
result = await Worker(target=other_coro, loop_factory=uvloop.new_event_loop)

async with ThreadPool(loop_factory=uvloop.new_event_loop) as pool:
    ...
```



## ThreadPool
__ThreadPool__ is a renamed version of `aiomultiprocess.Pool` so that if you were to import and use both of them at the same time for whatever reasons the names don't overlap

```python
# In case you need to use both of them at the same time
from aiomultiprocess import Pool
from aiothreading import ThreadPool
```

This example was taken from aiomultiprocess

```python
from asyncio import gather
from aiothreading import ThreadPool


async def get(url):
    async with request("GET", url) as response:
        return await response.text("utf-8")


# the threadpool works the same as aiomultiprocess.Pool
async with ThreadPool() as pool:
    a, b, c, d = gather(
        pool.apply(get, "https://github.com"),
        pool.apply(get, "https://noswap.com"),
        pool.apply(get, "https://omnilib.dev"),
        pool.apply(get, "https://github.com/Vizonex"),
    )
```

## Using a Spawner
When work is needed for a longer duration or for the entire lifespan of your program 
it is normally best to give it some form of isolation such as a server or maybe you 
want to have a discord bot running `discord-py` in the background or something similar.

```python
import os

from aiothreading import Spawner

# Now both your bot and server can work in harmony.

async def server(port: int) -> None:
    """An http Server like fastapi or aiohttp for example"""

async def discord_bot(token:str) -> None:
    """imagine running a discord bot here."""

async with Spawner() as spawner:
    # You can pass an optional name to your threads.
    # NOTE: use positional arguments only if you need
    # to pass things along this is by design if you
    # have a larger payload to give consider using a 
    # dataclass or even better msgspec dataclasses.
    spawner.spawn(server, 5000, name="server")
    # NOTE: Never expose your discord bot token publicly.
    spawner.spawn(discord_bot, os.getenv("DISCORD-TOKEN"))
    # run forever...
    await spawner.join()
```

### Why not implement a map function with a spawner?
Map functions with a spawner defeats the purpose and it could be 
considered a very unethical practice. Rather it should
be used for running a target asynchronous function long-term, 
if you need to be a lot of requests that can be done in a 
short-term period consider using the `ThreadPool` instead.


## When to Use Aiothreading Over Aiomultiprocess

- If aiomutliprocess seems like too much try this library.
  
- when you need something that is more recently maintained.

- High task consumption over a single loop on a lower-end device

- Networking or loading takes longer than usual in cases such as webscraping over the Tor Network (pretty common reason).

- When aiomultiprocess seems too expensive

- If your not sure that the workload you have really needs aiomultiprocess.

- aiothreading is most of the time going to be a better choice
than aiomultiprocess as threads have better communication than
processes do. But if your still convinced that aiomultiprocess
is better than you should use it. Just know that it's not as well put together as this library is.

- Devices that are older or don't have a good CPU count. Examples: A Laptop with 2-4 CPU. A Raspberry Pi.

- If your looking for a better way to cleanup and exit out of
your programs aiothreading does a better job with this.

