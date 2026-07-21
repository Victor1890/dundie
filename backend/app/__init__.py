"""Dundie Voice Assistant Backend."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("dundie-backend")
except PackageNotFoundError:
    __version__ = "0.0.0"
