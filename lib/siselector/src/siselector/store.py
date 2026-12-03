"""Tagged vectors and the FAISS-backed store that searches them."""

from __future__ import annotations

import pickle
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import faiss
import numpy as np

PathLike = Union[str, Path]
Metadata = Dict[str, Any]


class TaggedVector:
    """An embedding (shape ``(1, dim)``) with the metadata that identifies it."""

    def __init__(self, vector=None, metadata: Optional[Metadata] = None):
        self.vector = None if vector is None else _as_matrix(vector)
        self.metadata: Metadata = {} if metadata is None else metadata

    @property
    def dim(self) -> int:
        return int(self.vector.shape[1])

    def save(self, path: PathLike) -> None:
        with open(path, "wb") as f:
            pickle.dump({"vector": self.vector, "metadata": self.metadata}, f)

    def load(self, path: PathLike) -> "TaggedVector":
        with open(path, "rb") as f:
            loaded = pickle.load(f)
        if isinstance(loaded, dict):
            self.vector = _as_matrix(loaded["vector"])
            self.metadata = loaded["metadata"]
        else:  # files written by siselector 0.0.x pickled the object itself
            self.vector = _as_matrix(loaded.vector)
            self.metadata = loaded.metadata
        return self

    @classmethod
    def from_file(cls, path: PathLike) -> "TaggedVector":
        return cls().load(path)


class TaggedVectorStore:
    """Exact nearest-neighbour search (L2) over tagged vectors.

    The vector dimension is taken from the first vector added unless ``dim``
    is given. Distances returned by :meth:`search` are squared L2 distances.
    """

    FORMAT_VERSION = 2

    def __init__(
        self,
        path: Optional[PathLike] = None,
        dim: Optional[int] = None,
        model_name: Optional[str] = None,
    ):
        self.index: Optional[faiss.Index] = faiss.IndexFlatL2(dim) if dim else None
        self.metadata: List[Metadata] = []
        self.model_name = model_name
        if path is not None:
            self.load(path)

    @property
    def dim(self) -> Optional[int]:
        return None if self.index is None else int(self.index.d)

    def __len__(self) -> int:
        return 0 if self.index is None else int(self.index.ntotal)

    def add(self, vector: TaggedVector) -> None:
        matrix = vector.vector
        if self.index is None:
            self.index = faiss.IndexFlatL2(matrix.shape[1])
        if matrix.shape[1] != self.index.d:
            raise ValueError(
                f"vector dimension {matrix.shape[1]} does not match store dimension "
                f"{self.index.d}; all vectors in a store must come from the same model"
            )
        self.index.add(matrix)
        self.metadata.extend([vector.metadata] * matrix.shape[0])

    def search(self, vector: TaggedVector) -> Tuple[Metadata, float]:
        """Return ``(metadata, distance)`` of the nearest stored vector."""
        return self.search_k(vector, 1)[0]

    def search_k(self, vector: TaggedVector, k: int) -> List[Tuple[Metadata, float]]:
        """Return up to ``k`` nearest ``(metadata, distance)`` pairs, closest first."""
        if not len(self):
            raise ValueError("the store is empty")
        distances, ids = self.index.search(vector.vector, k)
        return [
            (self.metadata[int(i)], float(d))
            for d, i in zip(distances[0], ids[0])
            if i >= 0
        ]

    def save(self, path: PathLike) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        if self.index is None:
            raise ValueError("cannot save an empty store")
        payload = {
            "format_version": self.FORMAT_VERSION,
            "model_name": self.model_name,
            "index_data": faiss.serialize_index(self.index).tobytes(),
            "metadata": self.metadata,
        }
        with open(path, "wb") as f:
            pickle.dump(payload, f)

    def load(self, path: PathLike) -> "TaggedVectorStore":
        with open(path, "rb") as f:
            payload = pickle.load(f)
        self.index = faiss.deserialize_index(
            np.frombuffer(payload["index_data"], dtype="uint8")
        )
        self.model_name = payload.get("model_name")
        if "metadata" in payload:
            self.metadata = payload["metadata"]
        else:
            # Stores written by siselector 0.0.x kept a list of
            # {"ntotal": <count after add>, "metadata": ...} entries.
            self.metadata = []
            previous = 0
            for entry in payload["mapper"]:
                self.metadata.extend([entry["metadata"]] * (entry["ntotal"] - previous))
                previous = entry["ntotal"]
        return self


def _as_matrix(vector) -> np.ndarray:
    matrix = np.ascontiguousarray(vector, dtype="float32")
    if matrix.ndim == 1:
        matrix = matrix.reshape(1, -1)
    return matrix
