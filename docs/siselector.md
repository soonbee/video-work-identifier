**English** | [한국어](siselector.ko.md)

# siselector library

`lib/siselector` is a Python package that holds only the core features of this repository. The pipeline (`pipeline/`) just imports and uses it. So if you use Airflow instead of Argo, or build a search server without any workflow tool, you only need to install this package.

```bash
pip install ./lib/siselector          # TensorFlow 2.15, Python 3.9–3.11
```

## Overall flow

```
[Register]
video ──VideoFrameExtractor──▶ frames (jpg) ──FeaturePointsExtractor──▶ TaggedVector (vector + info)
                                                                          │
                                                       add / save to TaggedVectorStore
[Search]                                                                  ▼
video to check ──sample_frames──▶ frames ──SimilarImageSelector.search_many──▶ [(info, distance), ...]
                                                                          │
                                                             decision function (vote, etc.)
                                                                          ▼
                                                               video ID or None
```

## Contents

| Module | Class / function | What it does |
|---|---|---|
| `video` | `VideoFrameExtractor(source)` | Extract frames with ffmpeg (`extract`). Get video length, fps and resolution (`get_metadata`) |
| | `SamplingPolicy`, `sample_frames()` | Decide which parts of a video to check, and extract frames from them |
| | `find_video(folder)` | Find the `source.<extension>` file in a folder |
| `model` | `FeaturePointsModel(path)` | Load a TensorFlow SavedModel. Reports vector size (`dim`), input image size (`input_size`) and name (`name`) |
| | `FeaturePointsExtractor(model)` | Turn images into `TaggedVector`s. `extract_many` processes several images at once, so it is faster |
| `store` | `TaggedVector(vector, metadata)` | One vector and its information (which frame of which video, etc.) |
| | `TaggedVectorStore` | Holds vectors and finds the most similar ones (FAISS `IndexFlatL2`). `add`, `search`, `search_k`, `save`, `load` |
| `selector` | `SimilarImageSelector(model, store)` | Give it an image, and it finds the most similar saved frame. Raises an error if the model and store do not match |
| `predict` | `vote()`, `summarize()`, `load_predict()` | Combine per-frame results into an answer, summarize results, load a decision rule file |

## Examples

### Build a store

```python
from siselector import FeaturePointsModel, FeaturePointsExtractor, TaggedVectorStore

model = FeaturePointsModel("models/MobileNetV3Large")
extractor = FeaturePointsExtractor(model)
store = TaggedVectorStore(model_name=model.name)

for path, work_id in [("frames/a_001.jpg", "work-a"), ("frames/b_001.jpg", "work-b")]:
    vector = extractor.extract(path)
    vector.metadata = {"work": {"id": work_id}, "frame": {"number": 1}}
    store.add(vector)

store.save("store.pkl")
```

### Check a video

```python
import tempfile
from siselector import (FeaturePointsModel, SimilarImageSelector, TaggedVectorStore,
                        sample_frames, vote)

selector = SimilarImageSelector(FeaturePointsModel("models/MobileNetV3Large"),
                                TaggedVectorStore("store.pkl"))

with tempfile.TemporaryDirectory() as tmp:
    frames = sample_frames("query.mp4", tmp, fps=0.5)
    results = selector.search_many(frames)        # [(info, distance), ...]

work_id = vote(results, min_ratio=0.7, max_distance=200)
print(work_id or "unknown")
```

`search` and `search_many` accept not only file paths but also file objects (`BytesIO`), PIL images and numpy arrays. Uploaded images can be searched directly without saving them to a file.

## Things to know

- **How videos are told apart**: `vote()` and `summarize()` group results by `metadata["work"]["id"]`. To group by something else, pass a function as `key`. For example, to also split a series by season, write `season` in `metadata.yaml` and use `vote(results, key=lambda m: (m["work"]["id"], m["work"]["season"]))`.
- **Distance values**: distances in search results are **squared** L2 distances; smaller means more similar. The scale differs from model to model, so choose thresholds by looking at evaluation results.
- **A model and its store go together**: a store can only hold vectors made by its model. A different vector size raises `ValueError`. Models built with `tools/build_model.py` have a random last layer, so even the same kind of model **becomes a different model when rebuilt**. When you move a store, move its model folder with it.
- **Search speed**: `IndexFlatL2` compares against every vector one by one. It is exact, but becomes slow beyond millions of vectors. Then consider replacing `TaggedVectorStore.index` with a faster FAISS index such as IVF or HNSW.
- **Compatibility with older versions**: `store.pkl` and vector `.pkl` files made by siselector 0.0.x can still be read.

## Tests

```bash
make test          # or: cd lib/siselector && pytest
```
