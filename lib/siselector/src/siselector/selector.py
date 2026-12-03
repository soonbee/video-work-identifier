"""High-level search: image in, closest stored frame out."""

from __future__ import annotations

import logging
from typing import Iterable, List, Tuple

from .model import FeaturePointsExtractor, FeaturePointsModel, ImageInput
from .store import Metadata, TaggedVectorStore

logger = logging.getLogger(__name__)

SearchResult = Tuple[Metadata, float]


class SimilarImageSelector:
    """Finds the stored frame most similar to an image."""

    def __init__(
        self,
        model: FeaturePointsModel,
        store: TaggedVectorStore,
        batch_size: int = 32,
    ):
        if store.dim is not None and store.dim != model.dim:
            raise ValueError(
                f"model '{model.name}' produces {model.dim}-d vectors but the store "
                f"holds {store.dim}-d vectors; use the model the store was built with"
            )
        if store.model_name and store.model_name != model.name:
            logger.warning(
                "store was built with model '%s' but '%s' is loaded; results are "
                "only meaningful with the exact same model files",
                store.model_name,
                model.name,
            )
        self.model = model
        self.store = store
        self.extractor = FeaturePointsExtractor(model, batch_size=batch_size)

    def search(self, image: ImageInput) -> SearchResult:
        """Return ``(metadata, distance)`` of the closest stored frame."""
        return self.store.search(self.extractor.extract(image))

    def search_many(self, images: Iterable[ImageInput]) -> List[SearchResult]:
        """Search several images, running the model in batches."""
        return [self.store.search(v) for v in self.extractor.extract_many(images)]
