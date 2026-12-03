# inference

영상을 넣으면 store에서 찾아 "어떤 영상에서 나온 장면인지" 알려 주는 **예제**입니다. 그대로 써도 되지만, 복사해서 내 상황에 맞는 판정 방법을 넣는 출발점으로 쓰라고 만들었습니다.

```bash
python inference/example/identify.py --model models/MobileNetV3Large \
    --store data/processed/store/blender path/to/video.mp4
```

고치는 방법은 [판정 로직 바꾸기](../docs/custom-inference.md)를 보세요.
