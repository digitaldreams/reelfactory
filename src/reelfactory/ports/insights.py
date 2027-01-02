"""The insights port: reads how sent videos do at one place, such as YouTube or Facebook.

It only reads and costs nothing. It is separate from the channel port because it never sends.
It is not a `Tool`: a login that is missing is reported by `who_is_logged_in`, and the
application checks that the account is the page's.
"""

from collections.abc import Mapping, Sequence
from typing import Protocol

from reelfactory.domain.export import Account
from reelfactory.domain.insights import ListedVideo, VideoReading


class Insights(Protocol):
    """Tells who is logged in and gives the numbers of the videos it is asked about."""

    def who_is_logged_in(self) -> Account:
        """Return the channel or Page the saved login belongs to.

        Raises ToolNotReadyError, with a fix hint naming `reel connect`, when there is no login
        or it has ended.
        """
        ...

    def list_videos(self, listing_id: str) -> Sequence[ListedVideo]:
        """Return the videos of one list at this place, for the page's `listing_id`.

        The id says where the list is: for YouTube the page's `youtube_playlist_id`, for
        Facebook the page's `facebook_page_id`. A video's text is an empty string when the
        place gives none. It only reads.

        Raises a ReelfactoryError when the place cannot be read (an ended login, a lost
        connection, a list that is not there).
        """
        ...

    def read_numbers(self, video_ids: Sequence[str]) -> Mapping[str, VideoReading]:
        """Return a reading for every id asked, and only those.

        A public video's reading also holds the moment it went public.

        The engine calls this once per place with every id; the adapter makes as many requests
        as the place needs (a page of ids, one video at a time, a separate report).

        A video the place says is gone is answered with the state deleted. Raises a
        ReelfactoryError when the place cannot be read (an ended login, a lost connection).
        """
        ...
