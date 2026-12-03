"""Predict rule: majority vote that also requires close matches.

Written without helpers so it can be copied and changed freely.

A video is identified as work W when
  * more than MIN_RATIO of the sampled frames matched W, and
  * the mean distance of those matches is below MAX_DISTANCE.

The second condition rejects videos that are not in the store but whose
frames happen to land on one work. Distances are squared L2 distances and their
scale depends on the model: look at top_mean_distance in an evaluation's
results.csv (trained vs. not_trained rows) to choose MAX_DISTANCE.
"""

MIN_RATIO = 0.7
MAX_DISTANCE = 200.0  # set for MobileNetV3Large built with tools/build_model.py defaults


def predict(results):
    stats = {}
    for metadata, distance in results:
        work_id = metadata["work"]["id"]
        count, total = stats.get(work_id, (0, 0.0))
        stats[work_id] = (count + 1, total + distance)

    for work_id, (count, total) in stats.items():
        if count > len(results) * MIN_RATIO and total / count < MAX_DISTANCE:
            return work_id
    return None
