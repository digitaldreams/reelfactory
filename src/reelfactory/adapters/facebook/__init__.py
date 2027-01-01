"""Adapters that talk to Facebook: the login, the channel and the insights."""

from reelfactory.adapters.facebook.channel import FacebookChannel
from reelfactory.adapters.facebook.graph import GRAPH, LOGIN_AGAIN, GraphAddresses
from reelfactory.adapters.facebook.insights import FacebookInsights
from reelfactory.adapters.facebook.login import FacebookPage, find_pages

__all__ = [
    "GRAPH",
    "LOGIN_AGAIN",
    "FacebookChannel",
    "FacebookInsights",
    "FacebookPage",
    "GraphAddresses",
    "find_pages",
]
