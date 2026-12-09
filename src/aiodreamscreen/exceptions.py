"""Exceptions raised by aiodreamscreen."""

from __future__ import annotations


class DreamScreenError(Exception):
    """Base class for all aiodreamscreen errors."""


class DreamScreenConnectionError(DreamScreenError):
    """The device did not answer or the network failed."""


class DreamScreenTimeoutError(DreamScreenConnectionError):
    """The device did not answer in time."""


class DreamScreenProtocolError(DreamScreenError):
    """A packet or payload could not be parsed."""


class DreamScreenUnsupportedError(DreamScreenError):
    """The device model does not support this feature."""
