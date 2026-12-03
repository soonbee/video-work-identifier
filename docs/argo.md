**English** | [한국어](argo.ko.md)

# Running on Argo Workflows

Runs the same settings files and scripts as the local run (`pipeline/run_local.py`) on Kubernetes. When you have many videos, frame extraction and vector conversion can be split across many pods and run at the same time.

## Order of steps

```
plan(video-to-frame) ─▶ video-to-frame × videos ─▶ plan(frame-to-vector) ─▶ frame-to-vector × videos
  ─▶ plan(merge-vectors) ─▶ merge-vectors ─▶ plan(evaluate) ─▶ evaluate
```

- **Plan steps** make the list of jobs. `pipeline/plan.py` reads the settings file and prints, as a JSON list, the values to pass to each job (input folder, output folder, etc.). Argo creates one job per item in this list (`withParam`) and runs them at the same time.
- All the rules for folder paths are in one place, `pipeline/spec.py`. So the folder layout is the same locally and on the cluster. Other tools such as Airflow can be connected the same way by using the output of `plan.py`.
- All steps share one Docker image (`deploy/docker/Dockerfile`).

## 1. Build and push the image

```bash
make docker IMAGE=<registry>/siselector-pipeline:latest
docker push <registry>/siselector-pipeline:latest
```

## 2. Prepare the data volume

Mount a PVC (Kubernetes storage) at `data-root` (default `/data`). This volume plays the role that the repository folder plays locally. Before running, create this layout on the volume.

```
/data/
  models/MobileNetV3Large/        # model built with tools/build_model.py
  data/raw/<video-id>/            # source.* + metadata.yaml
  data/test/<clip-id>/            # test clips made with tools/dataset.py clips
```

The tools are inside the image, so you can prepare everything from a temporary pod with the volume mounted.

```bash
python /app/tools/build_model.py MobileNetV3Large --out /data/models
python /app/tools/dataset.py download --out /data/data/raw
python /app/tools/dataset.py clips /data/data/raw/big_buck_bunny /data/data/raw/tears_of_steel \
    /data/data/raw/elephants_dream --out /data/data/test
```

## 3. Run

```bash
argo submit deploy/argo/workflow.yaml \
  -p spec=/app/experiments/blender.yaml \
  -p pvc=<your-pvc> \
  -p image=<registry>/siselector-pipeline:latest
```

| Parameter | Default | Meaning |
|---|---|---|
| `spec` | `/app/experiments/smoke.yaml` | Experiment settings file. A path inside the image, or an absolute path on the volume |
| `image` | `siselector-pipeline:latest` | Pipeline image |
| `pvc` | `siselector-data` | PVC name of the data volume |
| `data-root` | `/data` | Where the volume is mounted. Paths in the settings file are relative to this folder |

Put your own settings files and decision rule files on the volume and pass absolute paths (`-p spec=/data/experiments/my.yaml`). The `predict:` path in a settings file is looked up on the volume first, then inside the image (`/app/predict/...`).

Results are saved in `reports/<name>/` on the volume.

## Notes

- The number of jobs running at once is set by `parallelism` in the `main` template (default 4). The frame-to-vector stage uses TensorFlow and needs a lot of memory. Add `resources.requests` to that template if needed.
- Depending on how Argo is installed, you may need to set `serviceAccountName` (see the comments in the workflow file).
- Stages 1–2 run with `--skip-if-exist`, so frames and vectors that already exist are skipped. To rebuild them, delete the `data/interim/...` folders on the volume.
