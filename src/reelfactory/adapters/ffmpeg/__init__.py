"""The ffmpeg adapters: the finisher encodes the video (README 64), the inspector reads it (91)."""

from reelfactory.adapters.ffmpeg.video_finisher import FfmpegVideoFinisher
from reelfactory.adapters.ffmpeg.video_inspector import FfmpegVideoInspector

__all__ = ["FfmpegVideoFinisher", "FfmpegVideoInspector"]
