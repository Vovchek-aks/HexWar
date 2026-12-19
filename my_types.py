from functools import reduce
from types import TracebackType, UnionType
from typing import Protocol, Callable
from abc import ABCMeta, abstractmethod

from attrs import define

from statuses import Status, DEFAULT_CACHE, MISSING


class ContextManager[T](Protocol, metaclass=ABCMeta):
    @abstractmethod
    def __enter__(self) -> T:
        ...

    @abstractmethod
    def __exit__(self, exc_type: type[BaseException], exc_val: BaseException, exc_tb: TracebackType) -> bool | None:
        ...


def union[T: type](*types: T) -> UnionType:
    return reduce(lambda a, b: a | b, types)


def combine(*functions: Callable[[], None]) -> Callable[[], None]:
    def do() -> None:
        for function in functions:
            function()

    return do


def call(function: Callable[[], None]) -> None:
    function()


@define
class NoArgsCache[T, C]:
    _func: Callable[[C], T]
    _caller: C | Status = MISSING
    _cache: T | Status = DEFAULT_CACHE

    def init(self, caller: C) -> None:
        self._caller = caller
        self._cache = DEFAULT_CACHE

    def __call__(self) -> T:
        if self._cache is DEFAULT_CACHE:
            self._cache = self._func(self._caller)
            return self._cache

        return self._cache
