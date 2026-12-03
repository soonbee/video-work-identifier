"""Example: identify videos with a vector store, using your own logic.

    python inference/example/identify.py --model models/MobileNetV3Large \
        --store data/processed/store/blender path/to/video.mp4 data/test/some_clip

This file is a starting point to copy and change. The parts meant to be
customized are marked "CUSTOMIZE":

1. SAMPLING   which parts of a video are looked at (siselector.SamplingPolicy)
2. decide()   how per-frame matches become one answer (or pass --predict FILE)
3. strategy   "full" samples every segment first; "early-stop" searches one
              segment at a time and stops as soon as decide() is confident,
              which is faster on long videos.

Everything else comes from siselector, so the same logic can move into a
web server, a batch job or a workflow step unchanged.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import tempfile
import time
from pathlib import Path
from typing import Callable, List, Tuple

from siselector import (
    UNKNOWN,
    FeaturePointsModel,
    SamplingPolicy,
    SimilarImageSelector,
    TaggedVectorStore,
    VideoFrameExtractor,
    find_video,
    load_predict,
    summarize,
)

logger = logging.getLogger("identify")

# CUSTOMIZE 1: which parts of the video to sample.
SAMPLING = SamplingPolicy(clip_length=10, ratios=(0.2, 0.4, 0.6, 0.8))
FRAME_RATE = 0.5  # frames per second inside each sampled segment

# CUSTOMIZE 2: thresholds of decide(). Distances are squared L2 and depend on
# the model; read top_mean_distance in an evaluation report to set them.
MIN_RATIO = 0.6       # share of frames that must agree on one work
MAX_DISTANCE = 200.0  # mean distance of those frames must be below this
MIN_FRAMES = 5        # early-stop: do not decide on fewer frames


def decide(results: List[Tuple[dict, float]]):
    """Turn per-frame (metadata, distance) matches into a work id, or UNKNOWN (None)."""
    if len(results) < MIN_FRAMES:
        return UNKNOWN
    best = summarize(results)[0]
    if best["count"] / len(results) >= MIN_RATIO and best["mean_distance"] < MAX_DISTANCE:
        return best["work"]
    return UNKNOWN


def identify_full(video: Path, selector: SimilarImageSelector, decide_fn: Callable):
    """Sample every planned segment, then decide once."""
    extractor = VideoFrameExtractor(video)
    results = []
    with tempfile.TemporaryDirectory() as tmp:
        for i, segment in enumerate(SAMPLING.plan(extractor.get_metadata()["duration"]), start=1):
            extractor.extract(tmp, fps=FRAME_RATE, start=segment.start, length=segment.length,
                              pattern=f"{i}_%05d.jpg")
        results = selector.search_many(sorted(Path(tmp).glob("*.jpg")))
    return decide_fn(results), results


def identify_early_stop(video: Path, selector: SimilarImageSelector, decide_fn: Callable):
    """Search segment by segment and stop as soon as decide() returns a work."""
    extractor = VideoFrameExtractor(video)
    results = []
    for segment in SAMPLING.plan(extractor.get_metadata()["duration"]):
        with tempfile.TemporaryDirectory() as tmp:
            extractor.extract(tmp, fps=FRAME_RATE, start=segment.start, length=segment.length)
            results += selector.search_many(sorted(Path(tmp).glob("*.jpg")))
        answer = decide_fn(results)
        if answer is not UNKNOWN:
            return answer, results
    return decide_fn(results), results


STRATEGIES = {"full": identify_full, "early-stop": identify_early_stop}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("videos", nargs="+", help="video files, or folders containing source.<ext>")
    parser.add_argument("--model", required=True, help="model folder the store was built with")
    parser.add_argument("--store", required=True, help="store folder (or store.pkl)")
    parser.add_argument("--predict", help="use predict(results) from this file instead of decide()")
    parser.add_argument("--strategy", choices=STRATEGIES, default="full")
    parser.add_argument("--json", action="store_true", help="print one JSON object per video")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stderr)

    store_path = Path(args.store)
    store = TaggedVectorStore(store_path / "store.pkl" if store_path.is_dir() else store_path)
    selector = SimilarImageSelector(FeaturePointsModel(args.model), store)
    decide_fn = load_predict(args.predict) if args.predict else decide
    identify = STRATEGIES[args.strategy]

    for item in map(Path, args.videos):
        video = find_video(item) if item.is_dir() else item
        started = time.perf_counter()
        work_id, results = identify(video, selector, decide_fn)
        seconds = time.perf_counter() - started
        top = summarize(results)[:3]
        if args.json:
            print(json.dumps({
                "video": str(item), "work_id": work_id, "frames": len(results),
                "seconds": round(seconds, 3),
                "candidates": [{"work_id": c["work"], "count": c["count"],
                                "mean_distance": round(c["mean_distance"], 3)} for c in top],
            }, ensure_ascii=False))
        else:
            answer = work_id if work_id is not None else "unknown"
            print(f"{item}: {answer}  ({len(results)} frames, {seconds:.1f}s)")
            for c in top:
                print(f"    {c['work']}: {c['count']} frames, mean distance {c['mean_distance']:.1f}")


if __name__ == "__main__":
    main()
