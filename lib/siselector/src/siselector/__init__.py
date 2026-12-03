"""siselector: find which video a frame comes from by embedding similarity."""

from .model import FeaturePointsExtractor, FeaturePointsModel
from .predict import UNKNOWN, load_predict, summarize, vote, work_key
from .selector import SimilarImageSelector
from .store import TaggedVector, TaggedVectorStore
from .video import (
    SamplingPolicy,
    Segment,
    VideoFrameExtractor,
    find_video,
    sample_frames,
)

__version__ = "0.1.0"

__all__ = [
    "FeaturePointsExtractor",
    "FeaturePointsModel",
    "SamplingPolicy",
    "Segment",
    "SimilarImageSelector",
    "TaggedVector",
    "TaggedVectorStore",
    "UNKNOWN",
    "VideoFrameExtractor",
    "find_video",
    "load_predict",
    "sample_frames",
    "summarize",
    "vote",
    "work_key",
]
