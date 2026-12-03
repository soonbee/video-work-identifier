**English** | [한국어](custom-inference.ko.md)

# Custom decision logic

A store search only tells you, for each frame, "the most similar saved frame" and "how similar it is (distance)". **How to combine these results into "so which video is this?" should differ from case to case.** Each kind of video has different scenes, videos get altered in different ways, and in some cases a wrong answer is worse than a missed one, while in others it is the opposite.

So two places are left open for you to change easily.

| What you can change | Where | When to use it |
|---|---|---|
| **Decision rule (predict)** | `predict/*.py` | To change only how the final answer is chosen from per-frame search results. Used by both the pipeline evaluation and the inference example |
| **Inference example** | `inference/example/identify.py` | To also change which parts of a video to look at and when to stop. A starting point for a server or batch job |

## 1. Write a decision rule

A decision rule is a `.py` file with one `predict(results)` function.

```python
# predict/my_rule.py
def predict(results):
    """results: [(metadata, distance), ...]  one per extracted frame
    return: the ID of the video you decide on, or None for an unknown video"""
    ...
```

- `metadata`: information about the matched saved frame.
  - `metadata["work"]`: the contents of that video's `metadata.yaml` (id, title, etc.)
  - `metadata["frame"]`: which frame it is (number) and roughly when (time, in seconds)
  - also `metadata["file"]` (video information) and `metadata["model"]` (model name)
- `distance`: how different the two frames are (squared L2 distance). **Smaller means more similar.**
- You can use `vote()` and `summarize()` from `siselector`.

Two examples are included.

| File | Rule |
|---|---|
| `predict/majority_vote.py` | If more than 70% of frames point to the same video, answer that video |
| `predict/vote_with_distance.py` | As above, and the mean distance of those frames must also be below 200. Written from scratch without helper functions, so it is easy to copy and edit |

Put the file path in `test.predict` of the settings file (spec), and run only the evaluate stage again.

```bash
python pipeline/run_local.py experiments/blender.yaml --stages evaluate
```

## 2. Tuning example: the Blender experiment

In the results of the Blender experiment from [Getting started](getting-started.md) (`reports/blender/results.csv`), the two groups look like this (MobileNetV3Large).

| Group | top_ratio (share of frames pointing to the top video) | top_mean_distance (their mean distance) |
|---|---|---|
| Clips of registered videos (16) | 0.933 – 1.0 | 31 – 258 |
| Unregistered videos (9) | 0.5 – 0.867 | 226 – 299 |

- **Distance does not separate the two groups well.** The ranges overlap. Letterbox clips look different from the original because of the black borders, so their distance is larger. As a result, `vote_with_distance` (distance below 200) rejects all unregistered videos but misses 3 letterbox clips.
- **The ratio separates them cleanly.** Registered videos are 0.93 or higher, unregistered videos 0.87 or lower. So raising the ratio threshold is the better choice.

```python
# predict/ratio90.py
from siselector import vote

def predict(results):
    return vote(results, min_ratio=0.9)
```

| Decision rule | Registered videos | Unregistered videos | Total |
|---|---|---|---|
| `majority_vote` (ratio 0.7) | 100% | 55.6% | 84.0% |
| `vote_with_distance` (ratio 0.7, distance below 200) | 81.2% | 100% | 88.0% |
| `ratio90` (ratio 0.9) | 100% | 100% | **100%** |

> This value was chosen by looking at only 25 test videos, so it may fit just these clips (overfitting). Before real use, check it again with videos and clips that were not used for tuning. For example, make clips at other positions with `tools/dataset.py clips --seed 1`, or add Sintel.

Other ideas worth trying:

- **Gap between first and second**: accept the answer only when the top video has many more votes than the second.
- **Time order**: if the matched saved frames' times (`frame.time`) also increase as the frames of the checked video go forward, it is likely the same scene.
- **Look at several candidates**: get 5 similar candidates per frame with `store.search_k(vector, k=5)` and score them. A decision rule (predict) receives only the top result, so this has to be built by editing the inference example.
- **Decide the group first**: if similar videos come in groups such as a series, write the group name (e.g. `series`) in `metadata.yaml`. Vote on the group first, then pick a video inside it (`vote(results, key=...)`).

## 3. Edit the inference example

`inference/example/identify.py` is a standalone script that takes videos and prints the decision. It uses the same `siselector` package as the pipeline, so it is easy to move into a web server or batch job.

```bash
python inference/example/identify.py \
    --model models/MobileNetV3Large --store data/processed/store/blender \
    data/test/big_buck_bunny__crop__1 path/to/some_video.mp4
```

```
data/test/big_buck_bunny__crop__1: big_buck_bunny  (15 frames, 0.3s)
    big_buck_bunny: 15 frames, mean distance 59.8
```

Edit the parts marked `CUSTOMIZE` in the file.

| Name | Contents |
|---|---|
| `SAMPLING`, `FRAME_RATE` | Which parts of the video to look at and how many pictures per second. `SamplingPolicy(clip_length, ratios, long_offsets, ...)` |
| `decide()`, `MIN_RATIO`, `MAX_DISTANCE`, `MIN_FRAMES` | The decision rule. With `--predict FILE`, that file's `predict()` is used instead |
| `--strategy` | `full`: look at all parts, then decide. `early-stop`: try to decide after each part and stop as soon as the answer is clear. Faster for long videos |
| `--json` | Print results as one JSON line each. For connecting to other programs |

For example, running a 2-minute fake video with `early-stop` gives an answer after 5 frames instead of 20.

### Which parts of a video are checked

When registering, one picture is taken every second from the whole video, so there is no length limit. When checking, the whole video is not used, for speed; only a few parts are looked at, depending on the length. The defaults (`SamplingPolicy()`) are below. The pipeline's evaluate stage and the inference example use the same rule.

| Video length | Parts checked | Setting |
|---|---|---|
| under 40 seconds | the whole video | `short_video=40` |
| 40 seconds to about 37 minutes | 10 seconds each at 20%, 40%, 60% and 80% | `ratios`, `clip_length=10` |
| about 37 minutes or longer | 10 seconds each at 15, 20, 25 and 30 minutes | `long_video=2200`, `long_offsets` |

Watch out for two things with long videos.

- **Long videos are only checked around the first 30 minutes.** Even a 2-hour video is checked only between 15 and 30 minutes. If registered scenes appear only outside that range, change `long_offsets` to spread evenly over the whole video (for example, as ratios like `ratios`).
- **If only part of a long video contains registered scenes**, the votes split and "unknown" is likely. Compilation videos made of several videos are a typical case. Then look at more parts, lower the threshold (`MIN_RATIO`), or change `decide()` to decide for each part separately.

## 4. Move it elsewhere

The core of `identify.py` is only a few lines.

```python
selector = SimilarImageSelector(FeaturePointsModel(model_dir), TaggedVectorStore(store_pkl))
frames = sample_frames(video, tmp_dir, fps=0.5)
work_id = predict(selector.search_many(frames))
```

In a web server, load the model and store once when the server starts. For each request, run only the last two lines. Uploaded images can be searched directly without saving them to a file, as in `selector.search(BytesIO(data))`.
