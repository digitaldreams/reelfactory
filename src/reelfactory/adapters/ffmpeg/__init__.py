"""The ffmpeg adapters: the finisher encodes the video (README 64), the inspector reads it (91).

The take cutter cuts a supplied voice take into lines (123).
"""

from reelfactory.adapters.ffmpeg.take_cutter import FfmpegTakeCutter
from reelfactory.adapters.ffmpeg.video_finisher import FfmpegVideoFinisher
from reelfactory.adapters.ffmpeg.video_inspector import FfmpegVideoInspector

__all__ = ["FfmpegTakeCutter", "FfmpegVideoFinisher", "FfmpegVideoInspector"]
