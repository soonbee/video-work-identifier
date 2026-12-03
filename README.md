**English** | [한국어](README.ko.md)

# Video Work Identifier

Give it a video, and it tells you **which of your registered videos the scenes come from**. The video can be a clip of a few seconds or a full movie several hours long. If the video was never registered, it answers "unknown".

It works with any kind of video: movies, TV shows, animation, lectures, ads, and so on.

## How does it work?

1. **Register**: Take one picture (frame) per second from each video. An image recognition model (CNN) turns each picture into a list of numbers (a vector). The vectors are saved in a searchable index we call the **store**.
2. **Search**: Take pictures from only a few parts of the video you want to check, so even long videos are checked quickly ([which parts are checked](docs/custom-inference.md#which-parts-of-a-video-are-checked)). For each picture, find the most similar picture in the store.
3. **Decide**: The answer is the video that most pictures point to. If the pictures disagree or are not similar enough, the answer is "unknown".

```
Register  video ─▶ frames (1 per second) ─▶ CNN vectors ─▶ store (FAISS)
Search    video ─▶ frames from a few parts ─▶ nearest frame for each ─▶ decide ─▶ video ID or unknown
```

## Quick start

You need Python 3.11 and ffmpeg.

```bash
make setup     # create a virtual environment (.venv) and install packages
make smoke     # try the whole process in about a minute, no download → reports/smoke/report.md
make blender   # experiment with 3 free open movies (~520 MB) → reports/blender/report.md
```

For step-by-step instructions, see **[Getting started](docs/getting-started.md)**.

## Layout

| Folder | What it does |
|---|---|
| `lib/siselector/` | Python package with the core features: frame extraction, vectors, search, decision |
| `pipeline/` | Scripts that run everything in order, from registering videos to measuring accuracy |
| `predict/` | Example decision rules. Change them to improve accuracy |
| `inference/` | Example that takes a video and prints the answer. A starting point for a server, etc. |
| `tools/` | Build models, prepare test videos |
| `experiments/` | Experiment settings files |
| `deploy/` | Docker image, Argo Workflows settings |
| `docs/` | Documentation |

`data/`, `models/` and `reports/` are created when you run things, so they are not in git.

## Documentation

| Document | Contents |
|---|---|
| [Getting started](docs/getting-started.md) | Follow along from installation to results |
| [Datasets](docs/datasets.md) | How to lay out video folders, sources and licenses of the free movies, test clips |
| [Custom decision logic](docs/custom-inference.md) | Change the decision rule to fit your case and improve accuracy |
| [siselector library](docs/siselector.md) | Use the core package in a server or another workflow tool |
| [Running on Argo](docs/argo.md) | Run on Kubernetes, split across many machines |

## License

The code is under the [Apache License 2.0](LICENSE). Videos downloaded by the tools are under their owners' licenses and are not part of this repository (see [Datasets](docs/datasets.md)).
