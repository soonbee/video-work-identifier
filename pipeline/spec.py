"""Experiment specs and the folder layout every runner (local, Argo, ...) shares.

An experiment spec is a YAML file; paths in it are relative to a *root*
folder (the repository locally, the mounted volume on a cluster):

    name: blender-mobilenet
    model: models/MobileNetV3Large
    train:
      videos: [data/raw/big_buck_bunny, data/raw/tears_of_steel]
      frame_rate: 1          # frames per second stored for each training video
      qscale: 10
    test:
      trained: [data/test/big_buck_bunny__*]   # glob patterns are allowed
      not_trained: [data/test/elephants_dream__*]
      frame_rate: 0.5
      qscale: 10
      predict: predict/majority_vote.py        # optional

Outputs under the root:

    data/interim/frame/<video>__fps-<r>-q-<q>/            frames + metadata.yaml
    data/interim/vector/<video>__fps-<r>-q-<q>__<model>/   one .pkl per frame
    data/processed/store/<name>/store.pkl                  merged vector store
    reports/<name>/                                        evaluation report
"""

from __future__ import annotations

import glob
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from common import read_yaml

REPO_DIR = Path(__file__).resolve().parents[1]
STAGES = ("video-to-frame", "frame-to-vector", "merge-vectors", "evaluate")


@dataclass
class Experiment:
    name: str
    root: Path
    model: Path
    train_videos: List[Path]
    train_frame_rate: float = 1.0
    train_qscale: int = 10
    test_trained: List[Path] = field(default_factory=list)
    test_not_trained: List[Path] = field(default_factory=list)
    test_frame_rate: float = 0.5
    test_qscale: int = 10
    predict: Optional[Path] = None

    # -- folder layout -------------------------------------------------
    def frame_dir(self, video: Path) -> Path:
        return self.root / "data/interim/frame" / f"{video.name}__{_tag(self.train_frame_rate, self.train_qscale)}"

    def vector_dir(self, video: Path) -> Path:
        return self.root / "data/interim/vector" / f"{self.frame_dir(video).name}__{self.model.name}"

    @property
    def store_dir(self) -> Path:
        return self.root / "data/processed/store" / self.name

    @property
    def report_dir(self) -> Path:
        return self.root / "reports" / self.name

    # -- step arguments ------------------------------------------------
    def plan(self, stage: str) -> List[Dict]:
        """Arguments of each job of ``stage``; keys match the step's ``run()``."""
        if stage == "video-to-frame":
            return [
                {"source": str(v), "dest": str(self.frame_dir(v)),
                 "frame_rate": self.train_frame_rate, "qscale": self.train_qscale}
                for v in self.train_videos
            ]
        if stage == "frame-to-vector":
            return [
                {"source": str(self.frame_dir(v)), "dest": str(self.vector_dir(v)), "model": str(self.model)}
                for v in self.train_videos
            ]
        if stage == "merge-vectors":
            return [{
                "sources": ",".join(str(self.vector_dir(v)) for v in self.train_videos),
                "dest": str(self.store_dir),
            }]
        if stage == "evaluate":
            return [{
                "trained": ",".join(map(str, self.test_trained)),
                "not_trained": ",".join(map(str, self.test_not_trained)),
                "model": str(self.model),
                "store": str(self.store_dir),
                "predict": str(self.predict) if self.predict else "",
                "dest": str(self.report_dir),
                "frame_rate": self.test_frame_rate,
                "qscale": self.test_qscale,
            }]
        raise ValueError(f"unknown stage '{stage}', expected one of {', '.join(STAGES)}")


def load(spec_path, root=None) -> Experiment:
    """Read a spec; ``root`` defaults to the repository folder."""
    spec = read_yaml(spec_path)
    root = Path(root or REPO_DIR).resolve()
    train = spec.get("train") or {}
    test = spec.get("test") or {}
    for key in ("name", "model"):
        if not spec.get(key):
            raise ValueError(f"{spec_path}: '{key}' is required")
    videos = _expand(root, train.get("videos"))
    if not videos:
        raise ValueError(f"{spec_path}: train.videos matched no folder under {root}")
    predict = test.get("predict")
    return Experiment(
        name=str(spec["name"]),
        root=root,
        model=_resolve(root, spec["model"]),
        train_videos=videos,
        train_frame_rate=float(train.get("frame_rate", 1.0)),
        train_qscale=int(train.get("qscale", 10)),
        test_trained=_expand(root, test.get("trained")),
        test_not_trained=_expand(root, test.get("not_trained")),
        test_frame_rate=float(test.get("frame_rate", 0.5)),
        test_qscale=int(test.get("qscale", 10)),
        predict=_resolve_predict(root, predict) if predict else None,
    )


def _tag(frame_rate: float, qscale: int) -> str:
    return f"fps-{frame_rate:g}-q-{qscale}".replace(".", "_")


def _resolve(root: Path, path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else root / p


def _resolve_predict(root: Path, path: str) -> Path:
    # A predict rule may live on the data root or ship with the repository.
    p = _resolve(root, path)
    if not p.exists() and not Path(path).is_absolute() and (REPO_DIR / path).exists():
        return REPO_DIR / path
    return p


def _expand(root: Path, patterns) -> List[Path]:
    found: List[Path] = []
    for pattern in patterns or []:
        full = str(_resolve(root, pattern))
        matches = sorted(glob.glob(full)) if glob.has_magic(full) else [full]
        for m in matches:
            p = Path(m)
            if p.name.startswith("wip__"):
                continue
            if p not in found:
                found.append(p)
    return found
