"""Step 3: merge the vectors of several videos into one searchable store.

    python pipeline/merge_vectors.py \
        --sources data/interim/vector/a__fps-1-q-10__MobileNetV3Large,data/interim/vector/b__fps-1-q-10__MobileNetV3Large \
        --dest data/processed/store/my-experiment

Output: <dest>/store.pkl (TaggedVectorStore)
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from siselector import TaggedVector, TaggedVectorStore

from common import as_list, setup_logging, staging_dir

logger = logging.getLogger(__name__)


def run(sources, dest, skip_if_exist=False) -> Path:
    dest = Path(dest)
    if skip_if_exist and (dest / "store.pkl").is_file():
        logger.info("[skip] %s exists", dest)
        return dest

    store = TaggedVectorStore()
    for source in map(Path, as_list(sources)):
        files = sorted(source.glob("*.pkl"))
        if not files:
            raise FileNotFoundError(f"no vectors in {source}; run frame_to_vector first")
        for path in files:
            vector = TaggedVector.from_file(path)
            model_name = vector.metadata.get("model", {}).get("name")
            if store.model_name is None:
                store.model_name = model_name
            elif model_name != store.model_name:
                raise ValueError(
                    f"{path} was made with model '{model_name}' but earlier vectors with "
                    f"'{store.model_name}'; a store must use a single model"
                )
            store.add(vector)
        logger.info("merged %d vectors from %s", len(files), source.name)

    with staging_dir(dest) as tmp:
        store.save(tmp / "store.pkl")
    logger.info("store %s: %d vectors, dim %s, model %s", dest, len(store), store.dim, store.model_name)
    return dest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sources", "--source", required=True, help="comma-separated vector folders")
    parser.add_argument("--dest", required=True, help="store folder to create")
    parser.add_argument("--skip-if-exist", action="store_true", help="do nothing if dest/store.pkl exists")
    args = parser.parse_args(argv)
    setup_logging()
    run(args.sources, args.dest, args.skip_if_exist)


if __name__ == "__main__":
    main()
