"""Small helpers shared by the pipeline steps."""

from __future__ import annotations

import contextlib
import logging
import shutil
import sys
from pathlib import Path
from typing import Iterable, Iterator, List, Union

import yaml


def setup_logging(level: int = logging.INFO) -> None:
    # stderr keeps stdout free for machine-readable output (see plan.py).
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[logging.StreamHandler(sys.stderr)],
    )


def as_list(value: Union[str, Iterable[str], None]) -> List[str]:
    """Accept a comma-separated string (CLI, Argo) or a list (Python)."""
    if value is None:
        return []
    if isinstance(value, str):
        return [v.strip() for v in value.split(",") if v.strip()]
    return [str(v) for v in value]


def read_yaml(path: Union[str, Path]) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def write_yaml(path: Union[str, Path], data: dict) -> None:
    with open(path, "w", encoding="utf-8") as f:
        yaml.safe_dump(data, f, allow_unicode=True, sort_keys=False)


@contextlib.contextmanager
def staging_dir(dest: Path) -> Iterator[Path]:
    """Yield a temporary sibling folder that replaces ``dest`` only on success.

    A step that is interrupted never leaves a half-written ``dest`` behind, so
    ``--skip-if-exist`` can trust any ``dest`` it finds.
    """
    dest = Path(dest)
    work = dest.parent / f"wip__{dest.name}"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    try:
        yield work
    except BaseException:
        shutil.rmtree(work, ignore_errors=True)
        raise
    if dest.exists():
        shutil.rmtree(dest)
    work.rename(dest)
