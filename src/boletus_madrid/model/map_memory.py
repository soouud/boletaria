"""One memory limit for every map the process keeps, whatever the comarca.

Each comarca used to keep up to 64 maps of its own: with ten of them, one process went over 4 GB. Here all share one
limit, and when it fills up the ones unused for longest go first. An array shared by several species counts once.
"""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import MutableMapping
from contextlib import contextmanager
import itertools
import os
import threading
from typing import Any, Callable, Dict, Hashable, Iterator, List, Optional, Tuple
import weakref

import numpy as np

DEFAULT_MB = 800.0
_MISSING = object()


def _buffers(value: Any) -> Iterator[Tuple[int, int]]:
    """(identity, bytes) of every block of memory behind a stored value."""
    if isinstance(value, np.ndarray):
        while isinstance(value.base, np.ndarray):
            value = value.base
        yield id(value), value.nbytes
    elif isinstance(value, bytes):
        yield id(value), len(value)
    elif isinstance(value, dict):
        for part in value.values():
            yield from _buffers(part)
    elif isinstance(value, (tuple, list)):
        for part in value:
            yield from _buffers(part)


class MapMemory:
    """The entries of all the caches that share a limit, from least to most recently used."""

    def __init__(self, max_mb: float):
        self.max_bytes = int(max_mb * 1e6)
        self.used_bytes = 0
        self.lock = threading.RLock()
        self.entries: "OrderedDict[Tuple[int, Hashable], List[Any]]" = OrderedDict()  # [value, its blocks, lives]
        self._shared: Dict[int, List[int]] = {}  # block of memory -> [entries using it, bytes]
        self._turns: Dict[Any, List[Any]] = {}
        self._gone: List[int] = []  # caches nobody uses any more
        self._ids = itertools.count()

    def register(self, cache: "MapCache") -> int:
        cid = next(self._ids)
        weakref.finalize(cache, self._gone.append, cid).atexit = False
        return cid

    def put(self, name: Tuple[int, Hashable], value: Any, lives: int = 0) -> None:
        with self.lock:
            while self._gone:
                cid = self._gone.pop()
                for old in [n for n in self.entries if n[0] == cid]:
                    self.drop(old)
            if name in self.entries:
                self.drop(name)
            self.entries[name] = [value, list(_buffers(value)), lives]
            for block, size in self.entries[name][1]:
                use = self._shared.setdefault(block, [0, size])
                self.used_bytes += 0 if use[0] else size
                use[0] += 1
            while self.used_bytes > self.max_bytes and len(self.entries) > 1:
                oldest = next(iter(self.entries))
                if self.entries[oldest][2]:
                    self.entries[oldest][2] -= 1
                    self.entries.move_to_end(oldest)
                else:
                    self.drop(oldest)

    def drop(self, name: Tuple[int, Hashable]) -> None:
        for block, size in self.entries.pop(name)[1]:
            use = self._shared[block]
            use[0] -= 1
            if not use[0]:
                del self._shared[block]
                self.used_bytes -= size

    @contextmanager
    def turn(self, name: Any) -> Iterator[None]:
        """Threads that want the same thing go one after the other."""
        with self.lock:
            turn = self._turns.setdefault(name, [threading.Lock(), 0])
            turn[1] += 1
        try:
            with turn[0]:
                yield
        finally:
            with self.lock:
                turn[1] -= 1
                if not turn[1]:
                    del self._turns[name]


MEMORY = MapMemory(float(os.environ.get("BOLETARIA_MAP_MEMORY_MB") or DEFAULT_MB))


class MapCache(MutableMapping):
    """A dict whose values live in the shared memory: any of them may be gone the next time it is asked for.

    `lives`: how many times an unused value is spared, for the ones that take ten times longer to compute.
    """

    def __init__(self, max_items: Optional[int] = None, lives: int = 0, memory: Optional[MapMemory] = None):
        self._memory = memory or MEMORY
        self._max_items = max_items
        self._lives = lives
        self._id = self._memory.register(self)
        self._era = 0

    def __getitem__(self, key: Hashable) -> Any:
        with self._memory.lock:
            entry = self._memory.entries[(self._id, key)]
            entry[2] = self._lives
            self._memory.entries.move_to_end((self._id, key))
            return entry[0]

    def __setitem__(self, key: Hashable, value: Any) -> None:
        with self._memory.lock:
            self._memory.put((self._id, key), value, self._lives)
            if self._max_items is not None and len(self) > self._max_items:
                self._memory.drop((self._id, next(iter(self))))

    def __delitem__(self, key: Hashable) -> None:
        with self._memory.lock:
            self._memory.drop((self._id, key))
            self._era += 1

    def __iter__(self) -> Iterator[Hashable]:
        with self._memory.lock:
            return iter([key for cid, key in self._memory.entries if cid == self._id])

    def __len__(self) -> int:
        with self._memory.lock:
            return sum(cid == self._id for cid, _ in self._memory.entries)

    def clear(self) -> None:
        with self._memory.lock:
            for key in self:
                self._memory.drop((self._id, key))
            self._era += 1

    def get_or_make(self, key: Hashable, make: Callable[[], Any], keep: Callable[[Any], bool] = lambda value: True) -> Any:
        """The stored value, or a new one. Whoever comes while it is being made waits for it instead of repeating the work."""
        value = self.get(key, _MISSING)
        if value is not _MISSING:
            return value
        with self._memory.turn((self._id, key)):
            value = self.get(key, _MISSING)
            if value is _MISSING:
                era = self._era
                value = make()
                if keep(value) and era == self._era:  # if it was emptied meanwhile, this one is already out of date
                    self[key] = value
            return value
