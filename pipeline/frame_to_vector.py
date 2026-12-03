"""Step 2: turn every extracted frame into a tagged vector.

    python pipeline/frame_to_vector.py --source data/interim/frame/big_buck_bunny__fps-1-q-10 \
        --dest data/interim/vector/big_buck_bunny__fps-1-q-10__MobileNetV3Large \
        --model models/MobileNetV3Large

Output: <dest>/<frame>.pkl, a TaggedVector whose metadata is the frame
folder's metadata.yaml plus frame.number, frame.time and model.name.
"""

from __future__ import annotations

import argparse
import copy
import logging
from pathlib import Path
from typing import Union

from siselector import FeaturePointsExtractor, FeaturePointsModel

from common import read_yaml, setup_logging, staging_dir

logger = logging.getLogger(__name__)


def run(source, dest, model: Union[str, Path, FeaturePointsModel], skip_if_exist=False, batch_size=32) -> Path:
    source, dest = Path(source), Path(dest)
    if skip_if_exist and dest.is_dir():
        logger.info("[skip] %s exists", dest)
        return dest
    if not (source / "metadata.yaml").is_file():
        raise FileNotFoundError(f"{source}/metadata.yaml not found; run video_to_frame first")

    if not isinstance(model, FeaturePointsModel):
        model = FeaturePointsModel(model)
    extractor = FeaturePointsExtractor(model, batch_size=batch_size)
    base = read_yaml(source / "metadata.yaml")
    base.setdefault("model", {})["name"] = model.name
    frame_rate = base.get("frame", {}).get("rate") or 1.0

    frames = sorted(source.glob("*.jpg"))
    logger.info("vectorizing %d frames of %s with %s", len(frames), source.name, model.name)
    with staging_dir(dest) as tmp:
        for frame, vector in zip(frames, extractor.extract_many(frames)):
            number = int(frame.stem)
            metadata = copy.deepcopy(base)
            frame_info = metadata.setdefault("frame", {})
            frame_info["number"] = number
            frame_info["time"] = round((number - 1) / frame_rate, 3)  # approximate seconds
            vector.metadata = metadata
            vector.save(tmp / f"{frame.stem}.pkl")
    return dest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", required=True, help="frame folder from video_to_frame")
    parser.add_argument("--dest", required=True, help="vector folder to create")
    parser.add_argument("--model", required=True, help="SavedModel folder (tools/build_model.py)")
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--skip-if-exist", action="store_true", help="do nothing if dest exists")
    args = parser.parse_args(argv)
    setup_logging()
    run(args.source, args.dest, args.model, args.skip_if_exist, args.batch_size)


if __name__ == "__main__":
    main()
