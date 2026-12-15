"""Validate service metadata at definition time and measure real calls."""

import logging
from abc import ABCMeta
from contextlib import contextmanager
from functools import wraps
from inspect import iscoroutinefunction
from time import perf_counter

from backend.config import Settings
from backend.repositories.interfaces import Repository

registry = {}


class ServiceMeta(ABCMeta):
    def __new__(mcls, name, bases, namespace):
        identifier = namespace.get("service_id")
        if bases and (not isinstance(identifier, str) or not identifier.isidentifier()):
            raise TypeError("Define a service_id identifier")
        return super().__new__(mcls, name, bases, namespace)


class BaseService(metaclass=ServiceMeta):
    def __init__(self, repo: Repository, settings: Settings):
        self.repo = repo
        self.settings = settings


def register_service(cls):
    if cls.service_id in registry:
        raise TypeError("Duplicate service ID")
    registry[cls.service_id] = cls
    return cls


@contextmanager
def timer(name):
    start = perf_counter()
    try:
        yield
    finally:
        logging.getLogger("uvicorn.error").info(
            "%s %.3f ms", name, 1000 * (perf_counter() - start)
        )


def timed(fn):
    if iscoroutinefunction(fn):

        @wraps(fn)
        async def asynchronous(*args, **kwargs):
            with timer(fn.__qualname__):
                return await fn(*args, **kwargs)

        return asynchronous

    @wraps(fn)
    def synchronous(*args, **kwargs):
        with timer(fn.__qualname__):
            return fn(*args, **kwargs)

    return synchronous
