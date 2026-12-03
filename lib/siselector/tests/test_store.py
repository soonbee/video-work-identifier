import pickle

import faiss
import numpy as np
import pytest

from siselector import TaggedVector, TaggedVectorStore


def make_vector(seed, dim=8, **work):
    rng = np.random.default_rng(seed)
    return TaggedVector(rng.random((1, dim), dtype="float32"), {"work": work})


def test_search_returns_exact_match():
    store = TaggedVectorStore()
    vectors = [make_vector(i, id=f"w{i}") for i in range(5)]
    for v in vectors:
        store.add(v)

    metadata, distance = store.search(vectors[3])

    assert metadata["work"]["id"] == "w3"
    assert distance == pytest.approx(0.0)
    assert len(store) == 5 and store.dim == 8


def test_search_k_orders_by_distance():
    store = TaggedVectorStore()
    for i in range(5):
        store.add(make_vector(i, id=f"w{i}"))

    results = store.search_k(make_vector(2), k=3)

    assert results[0][0]["work"]["id"] == "w2"
    assert [d for _, d in results] == sorted(d for _, d in results)


def test_save_and_load_round_trip(tmp_path):
    store = TaggedVectorStore(model_name="TestModel")
    for i in range(3):
        store.add(make_vector(i, id=f"w{i}"))
    store.save(tmp_path / "store.pkl")

    loaded = TaggedVectorStore(tmp_path / "store.pkl")

    assert len(loaded) == 3
    assert loaded.model_name == "TestModel"
    assert loaded.search(make_vector(1))[0]["work"]["id"] == "w1"


def test_loads_legacy_mapper_format(tmp_path):
    # siselector 0.0.x: {"index_data": bytes, "mapper": [{"ntotal", "metadata"}]}
    index = faiss.IndexFlatL2(4)
    mapper = []
    for i in range(3):
        index.add(np.full((1, 4), i, dtype="float32"))
        mapper.append({"ntotal": index.ntotal, "metadata": {"work": {"id": f"w{i}"}}})
    path = tmp_path / "store.pkl"
    with open(path, "wb") as f:
        pickle.dump({"index_data": faiss.serialize_index(index).tobytes(), "mapper": mapper}, f)

    store = TaggedVectorStore(path)
    query = TaggedVector(np.full((1, 4), 2, dtype="float32"))

    assert store.search(query)[0]["work"]["id"] == "w2"


def test_rejects_vectors_of_another_dimension():
    store = TaggedVectorStore()
    store.add(make_vector(0, dim=8))
    with pytest.raises(ValueError, match="dimension"):
        store.add(make_vector(1, dim=4))


def test_search_on_empty_store_fails():
    with pytest.raises(ValueError, match="empty"):
        TaggedVectorStore().search(make_vector(0))


def test_tagged_vector_round_trip(tmp_path):
    vector = make_vector(0, id="w0")
    vector.save(tmp_path / "v.pkl")

    loaded = TaggedVector.from_file(tmp_path / "v.pkl")

    assert np.array_equal(loaded.vector, vector.vector)
    assert loaded.metadata == {"work": {"id": "w0"}}
