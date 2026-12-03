"""Turning per-frame search results into one answer for a video.

A *predict function* takes the list of ``(metadata, distance)`` pairs found for
the sampled frames of one video and returns the id of the stored work (video)
it belongs to, or ``None`` when the video is not one of the stored works.
Write your own in a ``.py`` file that defines ``predict(results)`` and load it
with :func:`load_predict`.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any, Callable, Dict, Hashable, List, Optional, Sequence, Tuple, Union

Metadata = Dict[str, Any]
Results = Sequence[Tuple[Metadata, float]]
Prediction = Optional[Hashable]
PredictFn = Callable[[Results], Prediction]
KeyFn = Callable[[Metadata], Hashable]

UNKNOWN: Prediction = None


def work_key(metadata: Metadata) -> Hashable:
    """Id of the work a stored frame belongs to: ``metadata["work"]["id"]``.

    Votes are counted per key. To vote on something else, pass your own
    function as ``key``, for example ``lambda m: (m["work"]["id"], m["work"]["season"])``.
    """
    return metadata["work"]["id"]


def vote(
    results: Results,
    min_ratio: float = 0.7,
    max_distance: Optional[float] = None,
    key: KeyFn = work_key,
) -> Prediction:
    """Majority vote over frames.

    Returns the key (work id) matched by more than ``min_ratio`` of the frames,
    provided the average distance of those matches is below ``max_distance``
    (when given); otherwise :data:`UNKNOWN` (``None``). ``max_distance``
    depends on the model, so tune it on your own data.
    """
    if not results:
        return UNKNOWN
    counts: Dict[Hashable, int] = {}
    sums: Dict[Hashable, float] = {}
    for metadata, distance in results:
        k = key(metadata)
        counts[k] = counts.get(k, 0) + 1
        sums[k] = sums.get(k, 0.0) + distance
    best = max(counts, key=counts.get)
    if counts[best] <= len(results) * min_ratio:
        return UNKNOWN
    if max_distance is not None and sums[best] / counts[best] >= max_distance:
        return UNKNOWN
    return best


def summarize(results: Results, key: KeyFn = work_key) -> List[dict]:
    """Per-key count and mean distance, most frequent first (useful for debugging)."""
    stats: Dict[Hashable, List[float]] = {}
    for metadata, distance in results:
        stats.setdefault(key(metadata), []).append(distance)
    rows = [
        {"work": k, "count": len(d), "mean_distance": sum(d) / len(d)}
        for k, d in stats.items()
    ]
    return sorted(rows, key=lambda r: r["count"], reverse=True)


def load_predict(path: Union[str, Path]) -> PredictFn:
    """Load the ``predict`` function defined in the Python file at ``path``."""
    path = Path(path)
    spec = importlib.util.spec_from_file_location(f"siselector_predict_{path.stem}", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load predict module from {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if not callable(getattr(module, "predict", None)):
        raise AttributeError(f"{path} does not define a predict(results) function")
    return module.predict
