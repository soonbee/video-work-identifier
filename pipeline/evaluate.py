"""Step 4: identify test videos with a store and report the accuracy.

    python pipeline/evaluate.py --model models/MobileNetV3Large \
        --store data/processed/store/my-experiment \
        --trained data/test/a__plain__1,data/test/a__crop__1 \
        --not-trained data/test/c__plain__1 \
        --predict predict/majority_vote.py --dest reports/my-experiment

* trained: videos of works that are in the store; the answer is the work id
  from the video folder's metadata.yaml.
* not trained: videos of works that are not in the store; the right answer
  is "unknown" (None).

Each video is sampled with siselector.SamplingPolicy, every sampled frame is
searched in the store, and the predict rule turns the matches into one answer.

Output in <dest>: report.md, results.csv (one row per video),
frames.csv (one row per sampled frame), summary.json.
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import statistics
import tempfile
import time
from datetime import datetime
from pathlib import Path
from typing import Callable, Dict, List, Optional

from siselector import (
    FeaturePointsModel,
    SimilarImageSelector,
    TaggedVectorStore,
    find_video,
    load_predict,
    sample_frames,
    summarize,
    vote,
)

from common import as_list, read_yaml, setup_logging

logger = logging.getLogger(__name__)

TRAINED, NOT_TRAINED = "trained", "not_trained"


def identify(video_dir: Path, selector: SimilarImageSelector, predict: Callable, frame_rate: float, qscale: int):
    """Return (prediction, per-frame matches, seconds) for one video folder."""
    started = time.perf_counter()
    with tempfile.TemporaryDirectory() as tmp:
        frames = sample_frames(find_video(video_dir), tmp, fps=frame_rate, qscale=qscale)
        matches = selector.search_many(frames)
        frame_names = [f.name for f in frames]
    prediction = predict(matches) if matches else None
    return prediction, list(zip(frame_names, matches)), time.perf_counter() - started


def run(trained, not_trained, model, store, dest, predict=None, frame_rate=0.5, qscale=10) -> Dict:
    dest = Path(dest)
    store_path = Path(store)
    if store_path.is_dir():
        store_path = store_path / "store.pkl"
    predict_fn = load_predict(predict) if predict else vote
    model = model if isinstance(model, FeaturePointsModel) else FeaturePointsModel(model)
    vector_store = TaggedVectorStore(store_path)
    selector = SimilarImageSelector(model, vector_store)
    logger.info("store %s: %d vectors (model %s)", store_path, len(vector_store), vector_store.model_name)

    videos = [(Path(v), TRAINED) for v in as_list(trained)] + [(Path(v), NOT_TRAINED) for v in as_list(not_trained)]
    if not videos:
        raise ValueError("no test videos given (--trained / --not-trained)")

    rows: List[Dict] = []
    frame_rows: List[Dict] = []
    for i, (video_dir, group) in enumerate(videos, start=1):
        work = read_yaml(video_dir / "metadata.yaml")
        expected = work.get("id") if group == TRAINED else None
        prediction, matches, seconds = identify(video_dir, selector, predict_fn, frame_rate, qscale)
        top = summarize([m for _, m in matches])[:1]
        correct = prediction == expected
        rows.append({
            "video": video_dir.name,
            "group": group,
            "id": work.get("id"),
            "title": work.get("title"),
            "tags": ",".join(work.get("tags") or []),
            "expected_id": expected,
            "predicted_id": prediction,
            "correct": int(correct),
            "frames": len(matches),
            "top_match": top[0]["work"] if top else None,
            "top_ratio": round(top[0]["count"] / len(matches), 3) if top else None,
            "top_mean_distance": round(top[0]["mean_distance"], 3) if top else None,
            "seconds": round(seconds, 3),
        })
        for frame_name, (metadata, distance) in matches:
            frame_rows.append({
                "video": video_dir.name,
                "frame": frame_name,
                "matched_id": metadata["work"].get("id"),
                "matched_frame": metadata.get("frame", {}).get("number"),
                "matched_time": metadata.get("frame", {}).get("time"),
                "distance": round(distance, 4),
            })
        logger.info("[%d/%d] %s %s expected=%s predicted=%s (%.1fs)", i, len(videos),
                    "OK  " if correct else "MISS", video_dir.name, expected, prediction, seconds)

    summary = _summarize(rows, model.name, store_path, len(vector_store), predict, frame_rate)
    dest.mkdir(parents=True, exist_ok=True)
    _write_csv(dest / "results.csv", rows)
    _write_csv(dest / "frames.csv", frame_rows)
    (dest / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (dest / "report.md").write_text(_report(summary, rows), encoding="utf-8")
    logger.info("accuracy %.3f (%d/%d) -> %s", summary["accuracy"], summary["correct"], summary["videos"], dest)
    return summary


def _accuracy(rows: List[Dict]) -> Optional[float]:
    return round(sum(r["correct"] for r in rows) / len(rows), 4) if rows else None


def _summarize(rows, model_name, store_path, store_size, predict, frame_rate) -> Dict:
    seconds = [r["seconds"] for r in rows]
    by_tag: Dict[str, List[Dict]] = {}
    for r in rows:
        for tag in (r["tags"] or "-").split(","):
            by_tag.setdefault(f"{r['group']}/{tag}", []).append(r)
    return {
        "created": datetime.now().isoformat(timespec="seconds"),
        "model": model_name,
        "store": str(store_path),
        "store_vectors": store_size,
        "predict": str(predict) if predict else "siselector.vote (default)",
        "frame_rate": frame_rate,
        "videos": len(rows),
        "correct": sum(r["correct"] for r in rows),
        "accuracy": _accuracy(rows),
        "trained_accuracy": _accuracy([r for r in rows if r["group"] == TRAINED]),
        "not_trained_accuracy": _accuracy([r for r in rows if r["group"] == NOT_TRAINED]),
        "by_tag": {k: {"videos": len(v), "accuracy": _accuracy(v)} for k, v in sorted(by_tag.items())},
        "seconds": {
            "mean": round(statistics.mean(seconds), 3),
            "median": round(statistics.median(seconds), 3),
            "min": round(min(seconds), 3),
            "max": round(max(seconds), 3),
        },
    }


def _report(summary: Dict, rows: List[Dict]) -> str:
    def pct(x):
        return "-" if x is None else f"{x * 100:.1f}%"

    def count(group):
        g = [r for r in rows if r["group"] == group]
        return f"{sum(r['correct'] for r in g)}/{len(g)}"

    lines = [
        "# Evaluation report",
        "",
        f"- Created: {summary['created']}",
        f"- Model: `{summary['model']}`",
        f"- Store: `{summary['store']}` ({summary['store_vectors']} vectors)",
        f"- Predict: `{summary['predict']}`",
        f"- Sampling: {summary['frame_rate']} fps",
        "",
        "## Accuracy",
        "",
        "| Group | Correct | Accuracy |",
        "|---|---|---|",
        f"| Trained (identified the right work) | {count(TRAINED)} | {pct(summary['trained_accuracy'])} |",
        f"| Not trained (answered unknown) | {count(NOT_TRAINED)} | {pct(summary['not_trained_accuracy'])} |",
        f"| **Total** | **{summary['correct']}/{summary['videos']}** | **{pct(summary['accuracy'])}** |",
        "",
        "### By tag",
        "",
        "| Group/tag | Videos | Accuracy |",
        "|---|---|---|",
        *[f"| {k} | {v['videos']} | {pct(v['accuracy'])} |" for k, v in summary["by_tag"].items()],
        "",
        "## Time per video (seconds)",
        "",
        "| Mean | Median | Min | Max |",
        "|---|---|---|---|",
        "| {mean} | {median} | {min} | {max} |".format(**summary["seconds"]),
        "",
        "## Videos",
        "",
        "| Video | Group | Expected | Predicted | Top match (ratio, mean distance) | OK |",
        "|---|---|---|---|---|---|",
        *[
            f"| {r['video']} | {r['group']} | {r['expected_id'] or 'unknown'} | {r['predicted_id'] or 'unknown'} "
            f"| {r['top_match']} ({r['top_ratio']}, {r['top_mean_distance']}) | {'✅' if r['correct'] else '❌'} |"
            for r in rows
        ],
        "",
    ]
    return "\n".join(lines)


def _write_csv(path: Path, rows: List[Dict]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--trained", "--dataset-trained", default="", help="comma-separated folders of works in the store")
    parser.add_argument("--not-trained", "--dataset-not-trained", default="", help="comma-separated folders of other works")
    parser.add_argument("--model", required=True, help="SavedModel folder the store was built with")
    parser.add_argument("--store", required=True, help="store folder (or store.pkl)")
    parser.add_argument("--predict", default="", help="predict rule .py file (default: siselector.vote)")
    parser.add_argument("--dest", required=True, help="report folder")
    parser.add_argument("--frame-rate", type=float, default=0.5, help="sampling fps (default 0.5)")
    parser.add_argument("--qscale", type=int, default=10)
    args = parser.parse_args(argv)
    setup_logging()
    run(args.trained, args.not_trained, args.model, args.store, args.dest,
        args.predict or None, args.frame_rate, args.qscale)


if __name__ == "__main__":
    main()
