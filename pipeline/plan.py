"""Print the jobs of one pipeline stage as JSON (for workflow engines).

    python pipeline/plan.py experiments/blender.yaml --root /data --stage video-to-frame

prints a JSON list with one object per job; the keys are the step's
arguments (source, dest, ...). Argo fans out over it with ``withParam``;
Airflow, Kubeflow or a shell loop can do the same.
"""

from __future__ import annotations

import argparse
import json
import sys

import spec as experiment_spec


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("spec", help="experiment spec (YAML)")
    parser.add_argument("--root", help="folder the spec's paths are relative to (default: repository)")
    parser.add_argument("--stage", required=True, choices=experiment_spec.STAGES)
    args = parser.parse_args(argv)
    experiment = experiment_spec.load(args.spec, args.root)
    json.dump(experiment.plan(args.stage), sys.stdout)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
