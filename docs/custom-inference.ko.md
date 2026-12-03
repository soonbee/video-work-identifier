[English](custom-inference.md) | **한국어**

# 판정 로직 바꾸기

> 이 문서는 영문 문서의 번역입니다. 내용이 다르면 영문 문서를 따르세요.

store에서 검색하면 프레임마다 "가장 비슷한 저장 프레임"과 "얼마나 비슷한지(거리)"만 알려 줍니다. 이 결과들을 모아 **"그래서 이 영상은 무엇인가"를 정하는 방법은 상황마다 달라야 합니다.** 영상 종류마다 장면 구성이 다르고, 영상이 변형되는 방식도 다르고, "잘못 맞혔다고 하는 것"과 "맞는데 놓치는 것" 중 어느 쪽이 더 곤란한지도 다르기 때문입니다.

그래서 이 부분을 쉽게 바꿀 수 있도록 두 곳을 열어 두었습니다.

| 바꿀 수 있는 곳 | 위치 | 언제 쓰나요 |
|---|---|---|
| **판정 방법 (predict)** | `predict/*.py` | 프레임별 검색 결과로 최종 답을 정하는 방법만 바꿀 때. 파이프라인 평가와 inference 예제 모두에서 쓰임 |
| **추론 예제 (inference)** | `inference/example/identify.py` | 영상의 어느 부분을 볼지, 언제 멈출지까지 바꿀 때. 서버나 배치 작업을 만들 때 출발점 |

## 1. 판정 방법 만들기

판정 방법은 `predict(results)` 함수 하나가 들어 있는 `.py` 파일입니다.

```python
# predict/my_rule.py
def predict(results):
    """results: [(metadata, distance), ...]  뽑은 프레임 1장당 1개
    돌려줄 값: 맞다고 판단한 영상의 id. 모르는 영상이면 None"""
    ...
```

- `metadata`: 매칭된 저장 프레임의 정보입니다.
  - `metadata["work"]`: 그 영상의 `metadata.yaml` 내용(id, title 등)
  - `metadata["frame"]`: 몇 번째 프레임인지(number), 몇 초쯤인지(time)
  - 그 밖에 `metadata["file"]`(영상 정보), `metadata["model"]`(모델 이름)
- `distance`: 두 프레임이 얼마나 다른지 나타내는 값(제곱 L2 거리)입니다. **작을수록 비슷합니다.**
- `siselector`의 `vote()`, `summarize()`를 가져다 써도 됩니다.

예제가 두 개 들어 있습니다.

| 파일 | 판정 방법 |
|---|---|
| `predict/majority_vote.py` | 프레임의 70%보다 많이 같은 영상을 가리키면 그 영상으로 판정 |
| `predict/vote_with_distance.py` | 위 조건에 더해, 그 프레임들의 평균 거리가 200보다 작아야 함. 다른 함수 없이 처음부터 작성해서 복사해 고치기 좋음 |

설정 파일(spec)의 `test.predict`에 파일 경로를 적고, 평가 단계만 다시 돌리면 됩니다.

```bash
python pipeline/run_local.py experiments/blender.yaml --stages evaluate
```

## 2. 조정 예: Blender 실험

[시작하기](getting-started.ko.md)의 Blender 실험 결과(`reports/blender/results.csv`)를 보면, 두 그룹의 값이 이렇게 나옵니다(MobileNetV3Large).

| 그룹 | top_ratio (가장 많이 가리킨 영상의 비율) | top_mean_distance (그 평균 거리) |
|---|---|---|
| 등록한 영상의 클립 (16개) | 0.933 ~ 1.0 | 31 ~ 258 |
| 등록하지 않은 영상 (9개) | 0.5 ~ 0.867 | 226 ~ 299 |

- **거리로는 두 그룹이 잘 나뉘지 않습니다.** 범위가 겹칩니다. 레터박스 클립은 검은 띠 때문에 원본과 달라 보여서 거리가 커집니다. 그래서 `vote_with_distance`(거리 200 미만)는 등록하지 않은 영상을 모두 걸러내지만, 레터박스 클립 3개를 놓칩니다.
- **비율로는 깔끔하게 나뉩니다.** 등록한 영상은 0.93 이상이고, 등록하지 않은 영상은 0.87 이하입니다. 그렇다면 비율 기준을 높이는 쪽이 낫습니다.

```python
# predict/ratio90.py
from siselector import vote

def predict(results):
    return vote(results, min_ratio=0.9)
```

| 판정 방법 | 등록한 영상 | 등록하지 않은 영상 | 전체 |
|---|---|---|---|
| `majority_vote` (비율 0.7) | 100% | 55.6% | 84.0% |
| `vote_with_distance` (비율 0.7, 거리 200 미만) | 81.2% | 100% | 88.0% |
| `ratio90` (비율 0.9) | 100% | 100% | **100%** |

> 테스트 영상 25개만 보고 정한 값이라, 이 클립들에만 잘 맞는 값일 수 있습니다(과적합). 실제로 쓰기 전에 조정에 쓰지 않은 영상과 클립으로 다시 확인하세요. 예를 들어 `tools/dataset.py clips --seed 1`로 다른 위치의 클립을 만들거나 Sintel을 추가해 보세요.

이 밖에 시도해 볼 만한 방법들입니다.

- **1등과 2등의 차이**: 가장 많이 가리킨 영상과 두 번째 영상의 표 차이가 클 때만 인정합니다.
- **시간 순서**: 확인할 영상의 프레임 순서대로, 매칭된 저장 프레임의 시각(`frame.time`)도 늘어나면 같은 장면일 가능성이 높습니다.
- **후보 여러 개 보기**: `store.search_k(vector, k=5)`로 프레임마다 비슷한 후보를 5개씩 받아 점수를 매깁니다. 판정 방법(predict)은 1등 결과만 받으므로, 이 방식은 inference 예제를 고쳐서 만들어야 합니다.
- **묶음 먼저 판정하기**: 시리즈처럼 비슷한 영상끼리 묶여 있다면, `metadata.yaml`에 묶음 이름(예: `series`)을 적습니다. 먼저 묶음으로 투표하고, 그 안에서 영상을 고릅니다(`vote(results, key=...)`).

## 3. 추론 예제 고치기

`inference/example/identify.py`는 영상을 넣으면 판정 결과를 출력하는 독립 스크립트입니다. 파이프라인과 같은 `siselector` 패키지를 쓰므로 웹 서버나 배치 작업으로 옮기기 쉽습니다.

```bash
python inference/example/identify.py \
    --model models/MobileNetV3Large --store data/processed/store/blender \
    data/test/big_buck_bunny__crop__1 path/to/some_video.mp4
```

```
data/test/big_buck_bunny__crop__1: big_buck_bunny  (15 frames, 0.3s)
    big_buck_bunny: 15 frames, mean distance 59.8
```

파일 안에서 `CUSTOMIZE`라고 표시된 부분을 고치면 됩니다.

| 이름 | 내용 |
|---|---|
| `SAMPLING`, `FRAME_RATE` | 영상의 어느 구간을 볼지, 1초에 몇 장을 뽑을지. `SamplingPolicy(clip_length, ratios, long_offsets, ...)` |
| `decide()`, `MIN_RATIO`, `MAX_DISTANCE`, `MIN_FRAMES` | 판정 방법. `--predict 파일`을 주면 그 파일의 `predict()`를 대신 씁니다 |
| `--strategy` | `full`: 모든 구간을 다 본 뒤 판정합니다. `early-stop`: 구간을 하나 볼 때마다 판정해 보고, 확실해지면 바로 멈춥니다. 긴 영상에서 빠릅니다 |
| `--json` | 결과를 JSON 한 줄씩 출력합니다. 다른 프로그램과 연결할 때 씁니다 |

예를 들어 2분짜리 가짜 영상을 `early-stop`으로 돌리면, 프레임 20장 대신 5장만 보고 답합니다.

### 영상 길이별로 보는 구간

등록할 때는 영상 전체에서 1초마다 한 장씩 뽑으므로 길이 제한이 없습니다. 확인할 때는 속도를 위해 영상 전체를 보지 않고, 길이에 따라 몇 군데만 봅니다. 기본값(`SamplingPolicy()`)은 다음과 같습니다. 파이프라인의 평가 단계와 inference 예제가 같은 규칙을 씁니다.

| 영상 길이 | 보는 구간 | 설정 이름 |
|---|---|---|
| 40초 미만 | 전체 | `short_video=40` |
| 40초 ~ 약 37분 | 20%, 40%, 60%, 80% 지점에서 각 10초 | `ratios`, `clip_length=10` |
| 약 37분 이상 | 15분, 20분, 25분, 30분 지점에서 각 10초 | `long_video=2200`, `long_offsets` |

긴 영상에서는 다음 두 가지를 조심하세요.

- **긴 영상은 앞쪽 30분 근처만 봅니다.** 2시간짜리 영상도 15~30분 구간만 확인합니다. 등록한 장면이 그 밖에만 있다면 `long_offsets`를 영상 전체에 고르게 퍼지도록 바꾸세요(예: `ratios`처럼 비율로 지정).
- **긴 영상의 일부에만 등록한 장면이 있으면** 표가 갈려서 "모름"이 나오기 쉽습니다. 여러 영상을 이어 붙인 모음 영상이 그런 경우입니다. 이럴 때는 보는 구간을 늘리고, 판정 기준(`MIN_RATIO`)을 낮추거나, 구간별로 따로 판정하도록 `decide()`를 바꾸세요.

## 4. 다른 곳으로 옮기기

`identify.py`의 핵심은 몇 줄뿐입니다.

```python
selector = SimilarImageSelector(FeaturePointsModel(model_dir), TaggedVectorStore(store_pkl))
frames = sample_frames(video, tmp_dir, fps=0.5)
work_id = predict(selector.search_many(frames))
```

웹 서버라면 모델과 store는 서버가 시작될 때 한 번만 불러옵니다. 요청이 올 때마다 아래 두 줄만 실행하면 됩니다. 업로드된 이미지는 `selector.search(BytesIO(data))`처럼 파일로 저장하지 않고 바로 검색할 수 있습니다.
