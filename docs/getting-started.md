**English** | [한국어](getting-started.ko.md)

# Getting started

Follow these steps in order, from installation to reading the results. You build the model and get the test videos yourself.

## 0. Requirements

| Item | Version | How to check |
|---|---|---|
| Python | **3.11** (3.9–3.11 work. TensorFlow 2.15 does not support 3.12 or later) | `python3.11 --version` |
| ffmpeg | 4.x or later | `ffmpeg -version` |
| Free disk space | about 1 GB for the smoke test, about 2 GB for the movie experiment | |
| (optional) Docker, Argo Workflows | | [Running on Argo](argo.md) |

To install ffmpeg: `brew install ffmpeg` on macOS, `sudo apt install ffmpeg` on Ubuntu.

## 1. Install

```bash
git clone <this-repo> && cd <this-repo>
make setup        # create a virtual environment (.venv) and install packages
make test         # check that the core package (siselector) works
```

Without `make`, install it yourself:

```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -e "lib/siselector[test]" -r pipeline/requirements.txt
```

Run the commands below with the virtual environment turned on (`source .venv/bin/activate`).

To start the installation over, remove the virtual environment with `make clean-env` and run `make setup` again. Your models (`models/`) and data (`data/`) are kept. To also remove run results (`data/interim`, `data/processed`, `reports`), use `make clean-outputs`.

## 2. Build a model

You need a model that turns pictures into vectors. Build one with:

```bash
python tools/build_model.py MobileNetV3Large      # creates models/MobileNetV3Large
python tools/build_model.py --list                # list available models
```

The tool takes a public image recognition model (a Keras model trained on ImageNet) and replaces its last part. The original model gives a classification such as "this picture is a cat". We remove that part and add `GlobalAveragePooling2D → Dense(1024, relu)`, so the model **turns one picture into 1024 numbers**. The result is saved in SavedModel format. The model weights are downloaded automatically on the first run (about 12 MB for MobileNetV3Large).

| Option | Default | Meaning |
|---|---|---|
| `--dim` | 1024 | How many numbers to turn each picture into |
| `--seed` | 42 | Random seed for creating the last layer |
| `--out` | `models` | Output folder |

> **Important**: The added Dense layer is not trained; it is made from random values. So a different seed gives a completely different model. The same seed and TensorFlow version give the same model (checked in this repository), but we cannot promise the same result on every computer. **Always keep a store together with the model folder that made it.** How the model was built is recorded in `build_info.json` in the model folder.

## 3. Try it out (smoke test, no download, about 1 minute)

Run the whole process once with fake videos made by ffmpeg.

```bash
python tools/dataset.py synthetic                  # make 4 fake videos → data/raw/synth_*
python tools/dataset.py clips data/raw/synth_*     # make test clips → data/test/synth_*
python pipeline/run_local.py experiments/smoke.yaml
```

You can also run steps 2–3 at once with `make smoke`. When it finishes, the results are in `reports/smoke/report.md`.

Results in this repository (MobileNetV3Large, `majority_vote` rule):

- Clips from the 3 registered videos: all 24 correct
- Clips from the unregistered video (`synth_cellauto`): all 8 wrong. They were mistaken for `synth_life`, which has a similar pattern. This is a limit of a rule that only looks at "the video most pictures point to". [Custom decision logic](custom-inference.md) shows how to fix it.

## 4. Experiment with open movies (about 520 MB download)

```bash
python tools/dataset.py download                   # Big Buck Bunny, Elephants Dream, Tears of Steel
python tools/dataset.py clips data/raw/big_buck_bunny data/raw/tears_of_steel data/raw/elephants_dream
python pipeline/run_local.py experiments/blender.yaml
```

You can also run this with `make blender`. Only two movies (Big Buck Bunny, Tears of Steel) are registered. Elephants Dream is kept as an "unregistered video", so you can check that the system answers "unknown" for videos it does not know. For the movies' sources and licenses, see [Datasets](datasets.md).

Results in this repository (Apple Silicon laptop, about 0.35 seconds per video):

| Decision rule | Registered videos (16) | Unregistered videos (9) | Total |
|---|---|---|---|
| `predict/majority_vote.py` | 100% | 55.6% | 84.0% |
| `predict/vote_with_distance.py` (default settings) | 81.2% | 100% | 88.0% |

## 5. What the pipeline does

`run_local.py` reads one experiment settings file (spec) and runs these four stages in order.

| Stage | Script | What it does |
|---|---|---|
| 1. video-to-frame | `pipeline/video_to_frame.py` | Extract frames from the videos to register → `data/interim/frame/` |
| 2. frame-to-vector | `pipeline/frame_to_vector.py` | Turn frames into vectors → `data/interim/vector/` |
| 3. merge-vectors | `pipeline/merge_vectors.py` | Collect the vectors into one store → `data/processed/store/<name>/store.pkl` |
| 4. evaluate | `pipeline/evaluate.py` | Measure accuracy with test videos → `reports/<name>/` |

- Results of stages 1–2 are reused. With the same video, settings and model, they are skipped on the next run. Add `--force` to rebuild them.
- To run only some stages, use `--stages evaluate`, for example. This is handy when you only change the decision rule.
- Each script can also run on its own (see `--help`). Workflow tools such as Argo run these scripts stage by stage.
- To keep data on another disk, pass `--root /mnt/data`. Paths in the settings file are relative to this folder.

## 6. Write an experiment settings file (spec)

Copy a file in `experiments/` and edit it.

```yaml
name: my-experiment               # name of the store and the results folder
model: models/EfficientNetV2S     # a model built with tools/build_model.py
train:                            # videos to register
  videos: [data/raw/a, data/raw/b] # wildcards (*) allowed
  frame_rate: 1                   # pictures per second
  qscale: 10                      # JPEG quality of frames. 1 (best) to 31 (worst)
test:                             # test videos for measuring accuracy
  trained: [data/test/a__*, data/test/b__*]  # clips from registered videos (answer: that video's ID)
  not_trained: [data/test/c__*]               # clips from unregistered videos (answer: unknown)
  frame_rate: 0.5                 # pictures per second taken from test videos
  predict: predict/vote_with_distance.py      # decision rule. If omitted, the default (siselector.vote) is used
```

## 7. Read the results

These files are created in `reports/<name>/`.

| File | Contents |
|---|---|
| `report.md` | Accuracy summary (by group and by variant), time taken, result for each video |
| `results.csv` | One row per video. Expected answer, prediction, share of pictures pointing to the top video (`top_ratio`) and their mean distance (`top_mean_distance`) |
| `frames.csv` | One row per extracted picture. Matched video, which frame of that video, distance |
| `summary.json` | Summary numbers for comparing experiments |

To tune the decision rule, look at `results.csv`. Compare `top_ratio` and `top_mean_distance` between registered (trained) and unregistered (not_trained) videos, and use the value that best separates the two groups as the threshold.

## 8. What to read next

- Change the decision rule to improve accuracy: [Custom decision logic](custom-inference.md)
- Use the core package in a server or another tool: [siselector library](siselector.md)
- Run on Kubernetes: [Running on Argo](argo.md)

## Troubleshooting

| Message / symptom | Cause and fix |
|---|---|
| `No matching distribution found for tensorflow==2.15.1` | Your Python is 3.12 or later. Recreate the virtual environment with 3.11 |
| `model ... not found; build it with tools/build_model.py` | There is no model at the `model` path in the settings file. Do step 2 first |
| `train.videos matched no folder` | The videos are not downloaded yet, or the `--root` path is wrong |
| `model 'X' produces N-d vectors but the store holds M-d vectors` | The store was made with another model. Rebuild the store with the current model |
| `ffmpeg: command not found`, `ffprobe` errors | Install ffmpeg |
| Accuracy suddenly drops | Check whether the model was rebuilt. A different seed means a different model. Rebuild the vectors and store with `--force` |
