import io

import numpy as np
import pytest
from PIL import Image

tf = pytest.importorskip("tensorflow")

from siselector import (  # noqa: E402
    FeaturePointsExtractor,
    FeaturePointsModel,
    SimilarImageSelector,
    TaggedVectorStore,
)


@pytest.fixture(scope="module")
def model_dir(tmp_path_factory):
    tf.keras.utils.set_random_seed(0)
    inputs = tf.keras.Input(shape=(32, 32, 3))
    x = tf.keras.layers.GlobalAveragePooling2D()(inputs)
    outputs = tf.keras.layers.Dense(16, activation="relu", name="embedding")(x)
    path = tmp_path_factory.mktemp("models") / "Tiny"
    tf.keras.Model(inputs, outputs).save(path)
    return path


def image(color):
    return Image.new("RGB", (64, 48), color)


def test_model_reports_its_shape(model_dir):
    model = FeaturePointsModel(model_dir)
    assert model.dim == 16
    assert model.input_size == (32, 32)
    assert model.name == "Tiny"


def test_extract_accepts_paths_files_and_images(model_dir, tmp_path):
    extractor = FeaturePointsExtractor(FeaturePointsModel(model_dir))
    path = tmp_path / "a.png"
    image("red").save(path)
    buffer = io.BytesIO()
    image("red").save(buffer, format="PNG")
    buffer.seek(0)

    vectors = [extractor.extract(x).vector for x in (path, buffer, image("red"))]

    assert vectors[0].shape == (1, 16)
    assert np.allclose(vectors[0], vectors[1]) and np.allclose(vectors[0], vectors[2])


def test_extract_many_matches_extract(model_dir):
    extractor = FeaturePointsExtractor(FeaturePointsModel(model_dir), batch_size=2)
    images = [image(c) for c in ("red", "green", "blue")]

    batched = [v.vector for v in extractor.extract_many(images)]

    assert len(batched) == 3
    for single, many in zip((extractor.extract(i).vector for i in images), batched):
        assert np.allclose(single, many, atol=1e-5)


def test_selector_finds_the_stored_frame(model_dir):
    model = FeaturePointsModel(model_dir)
    extractor = FeaturePointsExtractor(model)
    store = TaggedVectorStore(model_name=model.name)
    for color in ("red", "green", "blue"):
        vector = extractor.extract(image(color))
        vector.metadata = {"work": {"id": color}}
        store.add(vector)

    selector = SimilarImageSelector(model, store)

    assert selector.search(image("green"))[0]["work"]["id"] == "green"
    assert [m["work"]["id"] for m, _ in selector.search_many([image("blue"), image("red")])] == ["blue", "red"]


def test_selector_rejects_store_of_other_dimension(model_dir):
    store = TaggedVectorStore(dim=8)
    with pytest.raises(ValueError, match="16-d"):
        SimilarImageSelector(FeaturePointsModel(model_dir), store)
