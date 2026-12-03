"""Video helpers: frame extraction with ffmpeg and query-time sampling."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Sequence, Union

import ffmpeg

PathLike = Union[str, Path]

VIDEO_EXTENSIONS = ("mp4", "mkv", "avi", "mov", "m4v", "webm")


def find_video(directory: PathLike, stem: str = "source") -> Path:
    """Return ``<directory>/source.<ext>`` for the first supported extension found."""
    directory = Path(directory)
    for ext in VIDEO_EXTENSIONS:
        candidate = directory / f"{stem}.{ext}"
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(
        f"{directory / stem}.[{'|'.join(VIDEO_EXTENSIONS)}] not found"
    )


class VideoFrameExtractor:
    """Extract still frames from a video file with ffmpeg."""

    def __init__(self, source: PathLike):
        self.source = str(source)

    def extract(
        self,
        dest: PathLike,
        fps: float = 1.0,
        qscale: int = 10,
        start: Optional[float] = None,
        length: Optional[float] = None,
        pattern: str = "%05d.jpg",
        debug: bool = False,
    ) -> None:
        """Write frames to ``dest`` as JPEG files.

        Args:
            dest: output directory (created if missing).
            fps: frames extracted per second of video. ``1`` = one frame every
                second, ``0.5`` = one frame every two seconds, ``0.125`` = one
                frame every eight seconds.
            qscale: JPEG quality for ffmpeg, 1 (best) to 31 (worst).
            start: seek position in seconds before extracting. ``None`` starts
                at the beginning.
            length: seconds of video to read from ``start``. ``None`` reads to
                the end.
            pattern: ffmpeg output filename pattern inside ``dest``.
            debug: show ffmpeg output.
        """
        dest = Path(dest)
        dest.mkdir(parents=True, exist_ok=True)

        input_kwargs = {"ss": start} if start else {}
        output_kwargs = {"qscale": qscale, "vf": f"fps={fps}"}
        if length:
            # With input seeking (-ss before -i) timestamps restart at zero, so
            # -to on the output is the length of the extracted span.
            output_kwargs["to"] = length

        stream = ffmpeg.input(self.source, **input_kwargs)
        stream = ffmpeg.output(stream, str(dest / pattern), **output_kwargs)
        ffmpeg.run(stream, quiet=not debug, overwrite_output=True)

    def get_metadata(self) -> dict:
        """Return duration (seconds), fps and resolution as reported by ffprobe."""
        probe = ffmpeg.probe(self.source)
        fmt = probe.get("format", {})
        info: dict = {
            "duration": float(fmt["duration"]) if "duration" in fmt else None,
        }
        video = next(
            (s for s in probe.get("streams", []) if s.get("codec_type") == "video"),
            None,
        )
        if video is not None:
            info["fps"] = video.get("r_frame_rate") or video.get("avg_frame_rate")
            info["resolution"] = {
                "width": int(video["width"]),
                "height": int(video["height"]),
            }
        return info


@dataclass(frozen=True)
class Segment:
    """A span of a video to sample. ``None`` values mean "from start" / "to end"."""

    start: Optional[float]
    length: Optional[float]


@dataclass(frozen=True)
class SamplingPolicy:
    """Decides which parts of a query video are sampled for identification.

    Reading a whole film is slow, so only a few short clips are sampled:

    * shorter than ``short_video`` seconds: the whole video;
    * shorter than ``long_video`` seconds: ``clip_length`` seconds at each of
      ``ratios`` (fractions of the duration);
    * otherwise: ``clip_length`` seconds at each of ``long_offsets`` seconds.
    """

    clip_length: float = 10
    short_video: float = 40
    long_video: float = 2200
    ratios: Sequence[float] = (0.2, 0.4, 0.6, 0.8)
    long_offsets: Sequence[float] = (900, 1200, 1500, 1800)

    def plan(self, duration: Optional[float]) -> List[Segment]:
        if duration is None or duration < self.short_video:
            return [Segment(None, None)]
        if duration < self.long_video:
            return [Segment(int(duration * r), self.clip_length) for r in self.ratios]
        return [Segment(offset, self.clip_length) for offset in self.long_offsets]


def sample_frames(
    video: PathLike,
    dest: PathLike,
    fps: float = 0.5,
    qscale: int = 10,
    policy: Optional[SamplingPolicy] = None,
) -> List[Path]:
    """Extract the frames ``policy`` selects from ``video`` into ``dest``."""
    policy = policy or SamplingPolicy()
    extractor = VideoFrameExtractor(video)
    duration = extractor.get_metadata()["duration"]
    for i, segment in enumerate(policy.plan(duration), start=1):
        extractor.extract(
            dest,
            fps=fps,
            qscale=qscale,
            start=segment.start,
            length=segment.length,
            pattern=f"{i}_%05d.jpg",
        )
    return sorted(Path(dest).glob("*.jpg"))
