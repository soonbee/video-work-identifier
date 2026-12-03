[English](siselector.md) | **한국어**

# siselector 라이브러리

> 이 문서는 영문 문서의 번역입니다. 내용이 다르면 영문 문서를 따르세요.

`lib/siselector`는 이 저장소의 핵심 기능만 따로 모은 파이썬 패키지입니다. 파이프라인(`pipeline/`)은 이 패키지를 불러다 쓰기만 합니다. 그래서 Argo 대신 Airflow를 쓰거나, 워크플로우 없이 검색 서버를 만들 때도 이 패키지만 설치하면 됩니다.

```bash
pip install ./lib/siselector          # TensorFlow 2.15, Python 3.9~3.11
```

## 전체 흐름

```
[등록]
동영상 ──VideoFrameExtractor──▶ 프레임(jpg) ──FeaturePointsExtractor──▶ TaggedVector(벡터 + 정보)
                                                                          │
                                                       TaggedVectorStore에 add / save
[찾기]                                                                    ▼
확인할 영상 ──sample_frames──▶ 프레임 ──SimilarImageSelector.search_many──▶ [(정보, 거리), ...]
                                                                          │
                                                             판정 함수 (vote 등)
                                                                          ▼
                                                               영상 ID 또는 None
```

## 구성

| 모듈 | 클래스 / 함수 | 하는 일 |
|---|---|---|
| `video` | `VideoFrameExtractor(source)` | ffmpeg로 프레임 추출(`extract`). 영상 길이, fps, 해상도 확인(`get_metadata`) |
| | `SamplingPolicy`, `sample_frames()` | 확인할 영상에서 어느 구간을 볼지 정하고 프레임을 뽑음 |
| | `find_video(folder)` | 폴더 안의 `source.<확장자>` 파일 찾기 |
| `model` | `FeaturePointsModel(path)` | TensorFlow SavedModel 모델 불러오기. 벡터 크기(`dim`), 입력 이미지 크기(`input_size`), 이름(`name`)을 알려 줌 |
| | `FeaturePointsExtractor(model)` | 이미지를 `TaggedVector`로 바꿈. `extract_many`는 여러 장을 한 번에 처리해서 빠름 |
| `store` | `TaggedVector(vector, metadata)` | 벡터 1개와 그 정보(어느 영상의 몇 번째 프레임인지 등) |
| | `TaggedVectorStore` | 벡터를 모아 두고 가장 비슷한 것을 찾음(FAISS `IndexFlatL2`). `add`, `search`, `search_k`, `save`, `load` |
| `selector` | `SimilarImageSelector(model, store)` | 이미지를 넣으면 가장 비슷한 저장 프레임을 찾아 줌. 모델과 store가 맞지 않으면 에러 |
| `predict` | `vote()`, `summarize()`, `load_predict()` | 프레임별 결과를 모아 답을 정하는 함수, 결과 요약, 판정 파일 불러오기 |

## 예제

### store 만들기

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

### 영상 확인하기

```python
import tempfile
from siselector import (FeaturePointsModel, SimilarImageSelector, TaggedVectorStore,
                        sample_frames, vote)

selector = SimilarImageSelector(FeaturePointsModel("models/MobileNetV3Large"),
                                TaggedVectorStore("store.pkl"))

with tempfile.TemporaryDirectory() as tmp:
    frames = sample_frames("query.mp4", tmp, fps=0.5)
    results = selector.search_many(frames)        # [(정보, 거리), ...]

work_id = vote(results, min_ratio=0.7, max_distance=200)
print(work_id or "unknown")
```

`search`와 `search_many`에는 파일 경로뿐 아니라 파일 객체(`BytesIO`), PIL 이미지, numpy 배열도 넣을 수 있습니다. 업로드된 이미지를 파일로 저장하지 않고 바로 검색할 수 있습니다.

## 알아 둘 점

- **영상 구분 기준**: `vote()`와 `summarize()`는 `metadata["work"]["id"]` 값으로 영상을 구분합니다. 다른 기준으로 묶고 싶으면 `key`에 함수를 넘기세요. 예를 들어 시리즈의 시즌까지 나누려면 `metadata.yaml`에 `season`을 적고 `vote(results, key=lambda m: (m["work"]["id"], m["work"]["season"]))`처럼 씁니다.
- **거리 값**: 검색 결과의 거리는 **제곱** L2 거리이며, 작을수록 비슷합니다. 값의 크기는 모델마다 다르므로, 기준값은 평가 결과를 보고 정하세요.
- **모델과 store는 짝**: store에는 그 모델로 만든 벡터만 넣을 수 있습니다. 벡터 크기가 다르면 `ValueError`가 납니다. `tools/build_model.py`로 만든 모델은 마지막 층이 무작위 값이라, 같은 종류의 모델이라도 **다시 만들면 다른 모델**이 됩니다. store를 옮길 때는 모델 폴더도 함께 옮기세요.
- **검색 속도**: `IndexFlatL2`는 모든 벡터와 하나하나 비교해서 정확하지만, 벡터가 수백만 개를 넘으면 느려집니다. 그때는 `TaggedVectorStore.index`를 IVF나 HNSW 같은 더 빠른 FAISS 인덱스로 바꾸는 것을 고려하세요.
- **이전 버전 호환**: siselector 0.0.x가 만든 `store.pkl`과 벡터 `.pkl`도 그대로 읽을 수 있습니다.

## 테스트

```bash
make test          # 또는: cd lib/siselector && pytest
```
