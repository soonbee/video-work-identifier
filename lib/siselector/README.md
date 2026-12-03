# siselector

**Similar Image Selector**: finds which of your registered videos a video (a short clip or a full video) comes from, by comparing how similar the frames are.

- What it does: frame extraction (ffmpeg), image-to-vector conversion (TensorFlow SavedModel), similar-vector search (FAISS), decision (vote)
- Requirements: Python 3.9–3.11, TensorFlow 2.15.1, faiss-cpu 1.8.0.post1

```bash
pip install .
pytest            # to run the tests, first: pip install ".[test]"
```

For usage, see [docs/siselector.md](../../docs/siselector.md) in the repository ([한국어](../../docs/siselector.ko.md)).

License: Apache-2.0
