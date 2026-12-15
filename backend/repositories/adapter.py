"""Bind synchronous team functions once. No mock fallback or shared connection."""

from functools import wraps
from importlib import import_module
from inspect import signature

from backend.core.errors import Problem

from .interfaces import Repository


def translate(function):
    @wraps(function)
    def call(*args):
        try:
            return function(*args)
        except KeyError:
            raise Problem(404, "Record not found") from None
        except ValueError:
            raise Problem(409, "Record conflict") from None
        except (ConnectionError, TimeoutError):
            raise Problem(503, "Database unavailable") from None

    return call


class RealRepositoryAdapter:
    def __init__(self, module=None):
        source = module if module is not None else import_module("database.repository")
        for name, method in vars(Repository).items():
            if name.startswith("_"):
                continue
            function = getattr(source, name)
            signature(function).bind(
                *([None] * (len(signature(method).parameters) - 1))
            )
            setattr(self, name, translate(function))
