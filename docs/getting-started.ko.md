[English](getting-started.md) | **한국어**

# 시작하기

> 이 문서는 영문 문서의 번역입니다. 내용이 다르면 영문 문서를 따르세요.

설치부터 결과 확인까지 순서대로 따라 하는 문서입니다. 모델과 테스트 영상은 직접 만들거나 내려받습니다.

## 0. 필요한 것

| 항목 | 버전 | 확인 방법 |
|---|---|---|
| Python | **3.11** (3.9~3.11 가능. TensorFlow 2.15가 3.12 이상을 지원하지 않음) | `python3.11 --version` |
| ffmpeg | 4.x 이상 | `ffmpeg -version` |
| 디스크 여유 공간 | 체험(스모크 테스트) 약 1 GB, 영화 실험 약 2 GB | |
| (선택) Docker, Argo Workflows | | [Argo로 실행하기](argo.ko.md) |

ffmpeg 설치: macOS는 `brew install ffmpeg`, Ubuntu는 `sudo apt install ffmpeg`

## 1. 설치

```bash
git clone <this-repo> && cd <this-repo>
make setup        # 가상환경(.venv)을 만들고 패키지 설치
make test         # 핵심 패키지(siselector)가 잘 동작하는지 확인
```

`make`가 없다면 다음처럼 직접 설치합니다.

```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -e "lib/siselector[test]" -r pipeline/requirements.txt
```

이 아래의 명령은 가상환경을 켠 상태(`source .venv/bin/activate`)에서 실행합니다.

설치를 처음부터 다시 하고 싶으면 `make clean-env`로 가상환경을 지운 뒤 `make setup`을 다시 실행하세요. 만들어 둔 모델(`models/`)과 데이터(`data/`)는 지워지지 않습니다. 실행 결과(`data/interim`, `data/processed`, `reports`)까지 지우려면 `make clean-outputs`를 함께 쓰세요.

## 2. 모델 만들기

사진을 벡터로 바꿀 모델이 필요합니다. 다음 명령으로 만듭니다.

```bash
python tools/build_model.py MobileNetV3Large      # models/MobileNetV3Large 폴더가 생김
python tools/build_model.py --list                # 쓸 수 있는 모델 목록
```

공개된 이미지 인식 모델(ImageNet으로 학습된 Keras 모델)을 받아 끝부분만 바꿉니다. 원래 모델은 "이 사진은 고양이"처럼 분류 결과를 내놓습니다. 이 분류 부분을 떼고 `GlobalAveragePooling2D → Dense(1024, relu)`를 붙여서, **사진 한 장을 숫자 1024개로 바꾸도록** 만든 뒤 SavedModel 형식으로 저장합니다. 모델 가중치는 처음 실행할 때 자동으로 내려받습니다(MobileNetV3Large 기준 약 12 MB).

| 옵션 | 기본값 | 뜻 |
|---|---|---|
| `--dim` | 1024 | 사진 한 장을 숫자 몇 개로 바꿀지 |
| `--seed` | 42 | 마지막 층을 만들 때 쓰는 난수 시드 |
| `--out` | `models` | 저장할 폴더 |

> **꼭 알아 두세요**: 마지막에 붙인 Dense 층은 따로 학습하지 않고 무작위 값으로 만듭니다. 그래서 시드가 다르면 완전히 다른 모델이 됩니다. 시드와 TensorFlow 버전이 같으면 같은 모델이 나오지만(이 저장소에서 확인), 다른 컴퓨터에서도 똑같이 나온다고 보장할 수는 없습니다. **store와 그 store를 만든 모델 폴더는 항상 함께 다니게 하세요.** 모델을 어떻게 만들었는지는 모델 폴더의 `build_info.json`에 기록됩니다.

## 3. 체험하기 (스모크 테스트, 다운로드 없음, 약 1분)

ffmpeg로 만든 가짜 영상으로 전체 과정을 한 번 돌려 봅니다.

```bash
python tools/dataset.py synthetic                  # 가짜 영상 4개 생성 → data/raw/synth_*
python tools/dataset.py clips data/raw/synth_*     # 테스트용 클립 생성 → data/test/synth_*
python pipeline/run_local.py experiments/smoke.yaml
```

`make smoke` 한 줄로 2~3단계를 한꺼번에 실행할 수도 있습니다. 끝나면 `reports/smoke/report.md`에 결과가 생깁니다.

이 저장소에서 돌린 결과(MobileNetV3Large, `majority_vote` 판정)는 다음과 같습니다.

- 등록한 영상 3개에서 만든 클립: 24개 모두 정답
- 등록하지 않은 영상(`synth_cellauto`)의 클립: 8개 모두 오답. 무늬가 비슷한 `synth_life`로 착각했습니다. "가장 많이 가리킨 영상"만 보는 판정 방법의 한계입니다. [판정 로직 바꾸기](custom-inference.ko.md)에서 고치는 방법을 다룹니다.

## 4. 공개 영화로 실험하기 (약 520 MB 다운로드)

```bash
python tools/dataset.py download                   # Big Buck Bunny, Elephants Dream, Tears of Steel
python tools/dataset.py clips data/raw/big_buck_bunny data/raw/tears_of_steel data/raw/elephants_dream
python pipeline/run_local.py experiments/blender.yaml
```

`make blender`로도 실행할 수 있습니다. 두 편(Big Buck Bunny, Tears of Steel)만 등록하고, Elephants Dream은 "등록하지 않은 영상"으로 남겨 둡니다. 그래야 모르는 영상에 "모름"이라고 답하는지도 확인할 수 있습니다. 영화의 출처와 라이선스는 [데이터셋](datasets.ko.md)을 보세요.

이 저장소에서 돌린 결과입니다(Apple Silicon 노트북, 영상 1개 확인에 약 0.35초).

| 판정 방법 | 등록한 영상 (16개) | 등록하지 않은 영상 (9개) | 전체 |
|---|---|---|---|
| `predict/majority_vote.py` | 100% | 55.6% | 84.0% |
| `predict/vote_with_distance.py` (설정 기본값) | 81.2% | 100% | 88.0% |

## 5. 파이프라인이 하는 일

`run_local.py`는 실험 설정 파일(spec) 하나를 읽고 아래 네 단계를 차례로 실행합니다.

| 단계 | 스크립트 | 하는 일 |
|---|---|---|
| 1. video-to-frame | `pipeline/video_to_frame.py` | 등록할 영상에서 프레임 추출 → `data/interim/frame/` |
| 2. frame-to-vector | `pipeline/frame_to_vector.py` | 프레임을 벡터로 변환 → `data/interim/vector/` |
| 3. merge-vectors | `pipeline/merge_vectors.py` | 벡터를 모아 store 하나로 저장 → `data/processed/store/<이름>/store.pkl` |
| 4. evaluate | `pipeline/evaluate.py` | 테스트 영상으로 정확도 측정 → `reports/<이름>/` |

- 1~2단계 결과는 다시 쓰입니다. 같은 영상, 같은 설정, 같은 모델이면 다음 실행 때 건너뜁니다. 새로 만들고 싶으면 `--force`를 붙이세요.
- 원하는 단계만 실행하려면 `--stages evaluate`처럼 지정합니다. 판정 방법만 바꿔서 다시 측정할 때 편합니다.
- 각 스크립트는 따로 실행할 수도 있습니다(`--help` 참고). Argo 같은 워크플로우 도구는 이 스크립트를 단계별로 실행합니다.
- 데이터를 다른 디스크에 두려면 `--root /mnt/data`처럼 지정합니다. 설정 파일의 경로는 이 폴더를 기준으로 찾습니다.

## 6. 실험 설정 파일(spec) 만들기

`experiments/` 안의 파일을 복사해서 고치면 됩니다.

```yaml
name: my-experiment               # store와 결과 폴더의 이름
model: models/EfficientNetV2S     # tools/build_model.py로 만든 모델
train:                            # 등록할 영상
  videos: [data/raw/a, data/raw/b] # 와일드카드(*) 사용 가능
  frame_rate: 1                   # 1초에 몇 장을 뽑을지
  qscale: 10                      # 프레임 JPEG 화질. 1(최고)~31(최저)
test:                             # 정확도를 잴 테스트 영상
  trained: [data/test/a__*, data/test/b__*]  # 등록한 영상에서 만든 클립 (정답: 해당 영상 ID)
  not_trained: [data/test/c__*]               # 등록하지 않은 영상의 클립 (정답: unknown)
  frame_rate: 0.5                 # 테스트 영상에서 1초에 몇 장을 뽑을지
  predict: predict/vote_with_distance.py      # 판정 방법. 생략하면 기본 판정(siselector.vote) 사용
```

## 7. 결과 보기

`reports/<이름>/` 폴더에 다음 파일이 생깁니다.

| 파일 | 내용 |
|---|---|
| `report.md` | 정확도 요약(그룹별, 변형별), 걸린 시간, 영상별 결과 |
| `results.csv` | 영상 1개당 1줄. 정답, 예측, 가장 많이 매칭된 영상의 비율(`top_ratio`)과 평균 거리(`top_mean_distance`) |
| `frames.csv` | 뽑은 프레임 1장당 1줄. 매칭된 영상, 그 영상의 몇 번째 프레임인지, 거리 |
| `summary.json` | 여러 실험을 비교할 때 쓰는 요약 숫자 |

판정 방법을 조정할 때는 `results.csv`를 보세요. 등록한 영상(trained)과 등록하지 않은 영상(not_trained)의 `top_ratio`, `top_mean_distance` 값을 비교해서, 두 그룹을 가장 잘 나누는 값을 기준으로 삼으면 됩니다.

## 8. 다음에 볼 문서

- 판정 방법을 바꿔 정확도 높이기: [판정 로직 바꾸기](custom-inference.ko.md)
- 핵심 패키지를 서버나 다른 도구에서 쓰기: [siselector 라이브러리](siselector.ko.md)
- Kubernetes에서 실행하기: [Argo로 실행하기](argo.ko.md)

## 문제가 생겼을 때

| 메시지 / 증상 | 원인과 해결 |
|---|---|
| `No matching distribution found for tensorflow==2.15.1` | Python이 3.12 이상입니다. 3.11로 가상환경을 다시 만드세요 |
| `model ... not found; build it with tools/build_model.py` | 설정 파일의 `model` 경로에 모델이 없습니다. 2단계를 먼저 하세요 |
| `train.videos matched no folder` | 영상을 아직 받지 않았거나 `--root` 경로가 틀렸습니다 |
| `model 'X' produces N-d vectors but the store holds M-d vectors` | 다른 모델로 만든 store입니다. 지금 모델로 store를 다시 만드세요 |
| `ffmpeg: command not found`, `ffprobe` 오류 | ffmpeg를 설치하세요 |
| 정확도가 갑자기 떨어짐 | 모델을 다시 만들지 않았는지 확인하세요. 시드가 바뀌면 다른 모델이 됩니다. `--force`로 벡터와 store를 다시 만드세요 |
