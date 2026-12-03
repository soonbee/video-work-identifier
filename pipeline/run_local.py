"""Run the whole pipeline for an experiment spec on this machine.

    python pipeline/run_local.py experiments/smoke.yaml
    python pipeline/run_local.py experiments/blender.yaml --stages evaluate
    python pipeline/run_local.py experiments/blender.yaml --root /mnt/data

Frames and vectors already produced are reused (they only depend on the video,
frame rate, quality and model); pass --force to rebuild them. The store and the
report are always rebuilt.
"""

from __future__ import annotations

import argparse
import logging
import time

from siselector import FeaturePointsModel

import evaluate
import frame_to_vector
import merge_vectors
import spec as experiment_spec
import video_to_frame
from common import setup_logging

logger = logging.getLogger("run_local")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("spec", help="experiment spec (YAML)")
    parser.add_argument("--root", help="folder the spec's paths are relative to (default: repository)")
    parser.add_argument("--stages", default=",".join(experiment_spec.STAGES),
                        help=f"comma-separated subset of: {', '.join(experiment_spec.STAGES)}")
    parser.add_argument("--force", action="store_true", help="rebuild frames and vectors that exist")
    args = parser.parse_args(argv)
    setup_logging()

    experiment = experiment_spec.load(args.spec, args.root)
    stages = [s.strip() for s in args.stages.split(",") if s.strip()]
    unknown = set(stages) - set(experiment_spec.STAGES)
    if unknown:
        parser.error(f"unknown stage(s): {', '.join(sorted(unknown))}")
    if not experiment.model.is_dir():
        parser.error(f"model {experiment.model} not found; build it with tools/build_model.py")

    logger.info("experiment '%s' (root %s, model %s, %d training videos)",
                experiment.name, experiment.root, experiment.model.name, len(experiment.train_videos))
    skip = not args.force
    model = None
    started = time.perf_counter()

    for stage in experiment_spec.STAGES:
        if stage not in stages:
            continue
        jobs = experiment.plan(stage)
        logger.info("== %s (%d job%s)", stage, len(jobs), "" if len(jobs) == 1 else "s")
        for job in jobs:
            if stage == "video-to-frame":
                video_to_frame.run(**job, skip_if_exist=skip)
            elif stage == "frame-to-vector":
                model = model or FeaturePointsModel(job["model"])
                frame_to_vector.run(job["source"], job["dest"], model, skip_if_exist=skip)
            elif stage == "merge-vectors":
                merge_vectors.run(**job)
            elif stage == "evaluate":
                job = dict(job, model=model or job["model"], predict=job["predict"] or None)
                evaluate.run(**job)

    logger.info("finished in %.1fs; report: %s/report.md", time.perf_counter() - started, experiment.report_dir)


if __name__ == "__main__":
    main()
