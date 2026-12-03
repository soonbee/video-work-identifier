"""Embedding model loading and image-to-vector extraction."""

from __future__ import annotations

from io import IOBase
from pathlib import Path
from typing import Iterable, Iterator, List, Tuple, Union

import numpy as np
import tensorflow as tf
from PIL import Image

from .store import TaggedVector

ImageInput = Union[str, Path, IOBase, Image.Image, np.ndarray]


class FeaturePointsModel:
    """A TensorFlow SavedModel that maps images to embeddings.

    The model's ``serving_default`` signature must take one float32 tensor of
    shape ``(batch, height, width, 3)`` with pixel values in ``[0, 255]`` and
    return one tensor of shape ``(batch, dim)``. ``tools/build_model.py`` in
    the repository builds such models from Keras ImageNet backbones.
    """

    def __init__(self, path: Union[str, Path]):
        self.path = Path(path)
        self.name = self.path.name
        self.model = tf.saved_model.load(str(self.path))
        self.infer = self.model.signatures["serving_default"]

        _, input_specs = self.infer.structured_input_signature
        self.input_name, input_spec = next(iter(input_specs.items()))
        height, width = input_spec.shape[1], input_spec.shape[2]
        self.input_size: Tuple[int, int] = (height or 224, width or 224)

        self.output_layer_name, output_spec = next(
            iter(self.infer.structured_outputs.items())
        )
        self.dim = int(output_spec.shape[-1])

    def __call__(self, batch: np.ndarray) -> np.ndarray:
        outputs = self.infer(**{self.input_name: tf.constant(batch, dtype=tf.float32)})
        return outputs[self.output_layer_name].numpy()


class FeaturePointsExtractor:
    """Turns images into :class:`TaggedVector` objects with a model."""

    def __init__(self, model: FeaturePointsModel, batch_size: int = 32):
        self.model = model
        self.batch_size = batch_size

    def preprocess(self, image: ImageInput) -> np.ndarray:
        """Load ``image`` (path, file object, PIL image or array) as a resized RGB array."""
        if isinstance(image, np.ndarray):
            array = image
        else:
            if not isinstance(image, Image.Image):
                image = Image.open(image)
            array = np.asarray(image.convert("RGB"))
        resized = tf.image.resize(array, self.model.input_size)
        return resized.numpy().astype("float32")

    def extract(self, image: ImageInput) -> TaggedVector:
        batch = self.preprocess(image)[np.newaxis]
        return TaggedVector(vector=self.model(batch))

    def extract_many(self, images: Iterable[ImageInput]) -> Iterator[TaggedVector]:
        """Yield one vector per image, running the model in batches."""
        batch: List[np.ndarray] = []
        for image in images:
            batch.append(self.preprocess(image))
            if len(batch) == self.batch_size:
                yield from self._run(batch)
                batch = []
        if batch:
            yield from self._run(batch)

    def _run(self, batch: List[np.ndarray]) -> Iterator[TaggedVector]:
        for row in self.model(np.stack(batch)):
            yield TaggedVector(vector=row)
