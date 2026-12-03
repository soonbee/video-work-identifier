"""Step 1: extract frames from a training video.

    python pipeline/video_to_frame.py --source data/raw/big_buck_bunny \
        --dest data/interim/frame/big_buck_bunny__fps-1-q-10 --frame-rate 1

Input:  <source>/source.<ext> and <source>/metadata.yaml (id, title, ...)
Output: <dest>/00001.jpg ... and <dest>/metadata.yaml (file, frame, work)
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from siselector import VideoFrameExtractor, find_video

from common import read_yaml, setup_logging, staging_dir, write_yaml

logger = logging.getLogger(__name__)


def run(source, dest, frame_rate=1.0, qscale=10, skip_if_exist=False) -> Path:
    source, dest = Path(source), Path(dest)
    if skip_if_exist and (dest / "metadata.yaml").is_file():
        logger.info("[skip] %s exists", dest)
        return dest

    video = find_video(source)
    work = read_yaml(source / "metadata.yaml")
    extractor = VideoFrameExtractor(video)
    logger.info("extracting %s at %s fps -> %s", video, frame_rate, dest)
    with staging_dir(dest) as tmp:
        extractor.extract(tmp, fps=float(frame_rate), qscale=int(qscale))
        write_yaml(tmp / "metadata.yaml", {
            "file": extractor.get_metadata(),
            "frame": {"rate": float(frame_rate), "qscale": int(qscale)},
            "work": work,
        })
    logger.info("extracted %d frames", len(list(dest.glob("*.jpg"))))
    return dest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", required=True, help="video folder")
    parser.add_argument("--dest", required=True, help="frame folder to create")
    parser.add_argument("-r", "--frame-rate", type=float, default=1.0, help="frames per second (default 1)")
    parser.add_argument("--qscale", type=int, choices=range(1, 32), default=10, metavar="1-31",
                        help="JPEG quality, 1 best .. 31 worst (default 10)")
    parser.add_argument("--skip-if-exist", action="store_true", help="do nothing if dest is complete")
    args = parser.parse_args(argv)
    setup_logging()
    run(args.source, args.dest, args.frame_rate, args.qscale, args.skip_if_exist)


if __name__ == "__main__":
    main()
