"""Build an embedding model for siselector from a Keras ImageNet backbone.

The model is the pretrained backbone without its classifier, followed by
global average pooling and a Dense layer that sets the embedding size:

    image (224x224x3, pixel values 0-255)
      -> [preprocessing for the backbone]
      -> backbone (ImageNet weights, include_top=False)
      -> GlobalAveragePooling2D
      -> Dense(dim, relu)          # named "embedding"

The Dense layer is not trained: it is a fixed random projection set by
``--seed``. Building again with another seed (or another TensorFlow version)
gives a different model, so a vector store only works with the exact model
directory it was built with. Keep the model next to the store.

Usage:
    python tools/build_model.py MobileNetV3Large
    python tools/build_model.py EfficientNetV2S --dim 1024 --seed 42 --out models
    python tools/build_model.py --list
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

BACKBONES = {
    # name: (keras.applications attribute, preprocessing)
    # "builtin": the backbone accepts 0-255 input itself (include_preprocessing)
    # "tf": scale to [-1, 1];  "torch"/"caffe": the backbone's preprocess_input
    "MobileNetV3Small": ("MobileNetV3Small", "builtin"),
    "MobileNetV3Large": ("MobileNetV3Large", "builtin"),
    "EfficientNetV2B0": ("EfficientNetV2B0", "builtin"),
    "EfficientNetV2S": ("EfficientNetV2S", "builtin"),
    "EfficientNetV2L": ("EfficientNetV2L", "builtin"),
    "ConvNeXtTiny": ("ConvNeXtTiny", "builtin"),
    "ConvNeXtBase": ("ConvNeXtBase", "builtin"),
    "ResNet50V2": ("ResNet50V2", "tf"),
    "InceptionV3": ("InceptionV3", "tf"),
    "Xception": ("Xception", "tf"),
    "NASNetMobile": ("NASNetMobile", "tf"),
    "DenseNet121": ("DenseNet121", "torch"),
    "VGG16": ("VGG16", "caffe"),
}

def build(backbone: str, dim: int, seed: int, input_size: int):
    import tensorflow as tf

    tf.keras.utils.set_random_seed(seed)
    attribute, preprocessing = BACKBONES[backbone]
    constructor = getattr(tf.keras.applications, attribute)
    shape = (input_size, input_size, 3)

    inputs = tf.keras.Input(shape=shape, name="image")
    kwargs = dict(input_shape=shape, weights="imagenet", include_top=False)
    if preprocessing == "builtin":
        base = constructor(include_preprocessing=True, **kwargs)
        x = inputs
    else:
        base = constructor(**kwargs)
        if preprocessing == "tf":
            x = tf.keras.layers.Rescaling(1 / 127.5, offset=-1, name="preprocess")(inputs)
        else:
            module = sys.modules[constructor.__module__]
            x = tf.keras.layers.Lambda(module.preprocess_input, name="preprocess")(inputs)

    x = base(x)
    x = tf.keras.layers.GlobalAveragePooling2D(name="pool")(x)
    outputs = tf.keras.layers.Dense(dim, activation="relu", name="embedding")(x)
    return tf.keras.Model(inputs, outputs, name=backbone)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("backbone", nargs="*", help="one or more of --list")
    parser.add_argument("--dim", type=int, default=1024, help="embedding size (default 1024)")
    parser.add_argument("--seed", type=int, default=42, help="seed of the random projection (default 42)")
    parser.add_argument("--input-size", type=int, default=224, help="input image size (default 224)")
    parser.add_argument("--out", default="models", help="output directory (default ./models)")
    parser.add_argument("--name", help="output folder name (default: backbone name; one backbone only)")
    parser.add_argument("--force", action="store_true", help="overwrite an existing model")
    parser.add_argument("--list", action="store_true", help="list supported backbones")
    args = parser.parse_args(argv)

    if args.list or not args.backbone:
        print("Supported backbones:")
        for name, (_, preprocessing) in BACKBONES.items():
            print(f"  {name:18s} preprocessing={preprocessing}")
        return 0 if args.list else 2

    unknown = [b for b in args.backbone if b not in BACKBONES]
    if unknown:
        parser.error(f"unknown backbone(s): {', '.join(unknown)} (see --list)")
    if args.name and len(args.backbone) > 1:
        parser.error("--name works with a single backbone")

    import tensorflow as tf

    for backbone in args.backbone:
        dest = Path(args.out) / (args.name or backbone)
        if dest.exists() and not args.force:
            print(f"[skip] {dest} exists (use --force to rebuild)")
            continue
        print(f"[build] {backbone} -> {dest} (dim={args.dim}, seed={args.seed})")
        model = build(backbone, args.dim, args.seed, args.input_size)
        # Keras 2.15 logs "Compiled the loaded model, but the compiled metrics have yet
        # to be built" when saving a model that was never compiled. The model is for
        # inference only, so silence the TF logger while saving.
        tf_logger, level = tf.get_logger(), tf.get_logger().level
        tf_logger.setLevel("ERROR")
        try:
            model.save(dest)  # TensorFlow SavedModel directory
        finally:
            tf_logger.setLevel(level)
        info = {
            "backbone": backbone,
            "dim": args.dim,
            "seed": args.seed,
            "input_size": args.input_size,
            "weights": "imagenet",
            "tensorflow": tf.__version__,
            "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        (dest / "build_info.json").write_text(json.dumps(info, indent=2) + "\n")
        print(f"[done] {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
