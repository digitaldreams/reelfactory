"""Making the numbered thumbnail, after every check has passed and before anything is sent (B135).

A picture that cannot be made raises an error, and the export stops before any upload.
"""

from reelfactory.domain.export import ExportPlan
from reelfactory.ports.thumbnail_maker import ThumbnailMaker


def make_thumbnail(plan: ExportPlan, maker: ThumbnailMaker) -> None:
    """Write the numbered picture the plan asks for; do nothing when it asks for none."""
    if plan.numbered is not None:
        maker.make(plan.numbered)
