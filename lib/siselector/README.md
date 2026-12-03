# siselector

**Similar Image Selector**: 동영상(짧은 클립이든 전체 영상이든)이 미리 등록한 영상 중 어디서 나온 장면인지, 프레임끼리 얼마나 비슷한지를 비교해 찾아 줍니다.

- 하는 일: 프레임 추출(ffmpeg), 이미지를 벡터로 변환(TensorFlow SavedModel), 비슷한 벡터 검색(FAISS), 판정(vote)
- 필요 환경: Python 3.9~3.11, TensorFlow 2.15.1, faiss-cpu 1.8.0.post1

```bash
pip install .
pytest            # 테스트를 돌리려면 먼저 pip install ".[test]"
```

사용법은 저장소의 [docs/siselector.md](../../docs/siselector.md)를 보세요.

License: Apache-2.0
