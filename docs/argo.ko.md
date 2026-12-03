[English](argo.md) | **한국어**

# Argo Workflows로 실행하기

> 이 문서는 영문 문서의 번역입니다. 내용이 다르면 영문 문서를 따르세요.

로컬 실행(`pipeline/run_local.py`)과 같은 설정 파일, 같은 스크립트를 Kubernetes에서 실행합니다. 영상이 많을 때 프레임 추출과 벡터 변환을 여러 파드(Pod)에 나눠 동시에 돌릴 수 있습니다.

## 실행 순서

```
plan(video-to-frame) ─▶ video-to-frame × 영상 수 ─▶ plan(frame-to-vector) ─▶ frame-to-vector × 영상 수
  ─▶ plan(merge-vectors) ─▶ merge-vectors ─▶ plan(evaluate) ─▶ evaluate
```

- **plan 단계**가 할 일 목록을 만듭니다. `pipeline/plan.py`가 설정 파일을 읽고, 각 작업에 넘길 값(입력 폴더, 출력 폴더 등)을 JSON 목록으로 출력합니다. Argo는 이 목록(`withParam`)의 개수만큼 작업을 만들어 동시에 실행합니다.
- 폴더 경로를 정하는 규칙은 모두 `pipeline/spec.py` 한 곳에 있습니다. 그래서 로컬과 클러스터의 폴더 구조가 똑같습니다. Airflow 같은 다른 도구도 `plan.py`의 출력만 받으면 같은 방식으로 붙일 수 있습니다.
- 모든 단계가 Docker 이미지 하나(`deploy/docker/Dockerfile`)를 같이 씁니다.

## 1. 이미지 만들고 올리기

```bash
make docker IMAGE=<registry>/siselector-pipeline:latest
docker push <registry>/siselector-pipeline:latest
```

## 2. 데이터 볼륨 준비

PVC(Kubernetes의 저장 공간)를 `data-root`(기본값 `/data`)에 연결합니다. 로컬에서 저장소 폴더가 하던 역할을 이 볼륨이 맡습니다. 실행 전에 볼륨에 다음 구조를 만들어 두세요.

```
/data/
  models/MobileNetV3Large/        # tools/build_model.py로 만든 모델
  data/raw/<영상-id>/             # source.* + metadata.yaml
  data/test/<클립-id>/            # tools/dataset.py clips로 만든 테스트 클립
```

이미지 안에 도구가 들어 있으므로, 볼륨을 연결한 임시 파드에서 바로 준비할 수 있습니다.

```bash
python /app/tools/build_model.py MobileNetV3Large --out /data/models
python /app/tools/dataset.py download --out /data/data/raw
python /app/tools/dataset.py clips /data/data/raw/big_buck_bunny /data/data/raw/tears_of_steel \
    /data/data/raw/elephants_dream --out /data/data/test
```

## 3. 실행

```bash
argo submit deploy/argo/workflow.yaml \
  -p spec=/app/experiments/blender.yaml \
  -p pvc=<your-pvc> \
  -p image=<registry>/siselector-pipeline:latest
```

| 파라미터 | 기본값 | 뜻 |
|---|---|---|
| `spec` | `/app/experiments/smoke.yaml` | 실험 설정 파일. 이미지 안의 경로이거나, 볼륨 위의 절대 경로 |
| `image` | `siselector-pipeline:latest` | 파이프라인 이미지 |
| `pvc` | `siselector-data` | 데이터 볼륨의 PVC 이름 |
| `data-root` | `/data` | 볼륨을 연결할 위치. 설정 파일 안의 경로는 이 폴더를 기준으로 찾음 |

직접 만든 설정 파일이나 판정 파일은 볼륨에 두고 절대 경로로 지정하면 됩니다(`-p spec=/data/experiments/my.yaml`). 설정 파일 안의 `predict:` 경로는 먼저 볼륨에서 찾고, 없으면 이미지 안(`/app/predict/...`)에서 찾습니다.

결과는 볼륨의 `reports/<이름>/`에 저장됩니다.

## 참고

- 동시에 실행할 작업 수는 `main` 템플릿의 `parallelism`(기본 4)으로 정합니다. frame-to-vector 단계는 TensorFlow를 써서 메모리를 많이 씁니다. 필요하면 해당 템플릿에 `resources.requests`를 추가하세요.
- Argo 설치 방식에 따라 `serviceAccountName`을 지정해야 할 수 있습니다(워크플로우 파일 안의 주석 참고).
- 1~2단계는 `--skip-if-exist`로 실행되므로, 이미 만든 프레임과 벡터는 건너뜁니다. 새로 만들려면 볼륨의 `data/interim/...` 폴더를 지우세요.
