"""Predict rule: plain majority vote.

A video is identified as the work that more than MIN_RATIO of its sampled
frames matched; otherwise it is reported as unknown. Distances are ignored.

A predict rule is any .py file with a ``predict(results)`` function:
results is a list of (metadata, distance) pairs, one per sampled frame, and
the return value is the id of the matched work, or None for "unknown".
"""

from siselector import vote

MIN_RATIO = 0.7


def predict(results):
    return vote(results, min_ratio=MIN_RATIO)
