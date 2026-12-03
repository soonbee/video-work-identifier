# inference

An **example** that takes a video, searches the store, and tells you which video the scenes come from. You can use it as is, but it is meant as a starting point: copy it and put in the decision rule that fits your case.

```bash
python inference/example/identify.py --model models/MobileNetV3Large \
    --store data/processed/store/blender path/to/video.mp4
```

To change it, see [Custom decision logic](../docs/custom-inference.md) ([한국어](../docs/custom-inference.ko.md)).
