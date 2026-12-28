"""Adapters that talk to Facebook: the login (T20.4a) and the channel (T20.4b)."""

from reelfactory.adapters.facebook.channel import FacebookChannel
from reelfactory.adapters.facebook.graph import GRAPH, LOGIN_AGAIN, GraphAddresses
from reelfactory.adapters.facebook.login import FacebookPage, find_pages

__all__ = [
    "GRAPH",
    "LOGIN_AGAIN",
    "FacebookChannel",
    "FacebookPage",
    "GraphAddresses",
    "find_pages",
]
