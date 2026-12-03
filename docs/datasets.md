**English** | [한국어](datasets.ko.md)

# Datasets

This repository contains no video files. Use the tools below to download videos from the official sites or to make new ones.

## Video folder layout

Put each video in its own folder. The pipeline uses the folder name as the video ID.

```
data/raw/<video-id>/
  source.<mp4|mkv|mov|avi|m4v|webm>
  metadata.yaml
```

`metadata.yaml` contains:

```yaml
id: big_buck_bunny     # required. Video ID. This value is returned as the answer
title: Big Buck Bunny  # optional. Name shown in reports
tags: [crop]           # optional. Reports show accuracy for each tag separately
```

You can add any other fields (license, source, series name, and so on). They are saved in the store, so your own decision rules can use them.

To use your own videos, create folders in this layout.

## Blender open movies (`tools/dataset.py download`)

These movies were released by the Blender Foundation under the Creative Commons Attribution (CC BY) license. Anyone can use them freely as long as they credit the source. The tool downloads them directly from `download.blender.org`; this repository does not redistribute them.

| ID | Movie | File | Size | License | Downloaded by default |
|---|---|---|---|---|---|
| `big_buck_bunny` | Big Buck Bunny (2008) | 320x180 mp4 (zip) | about 62 MB | CC BY 3.0 | ✅ |
| `elephants_dream` | Elephants Dream (2006) | 480p mov | about 99 MB | CC BY 2.5 | ✅ |
| `tears_of_steel` | Tears of Steel (2012) | 720p mov | about 355 MB | CC BY 3.0 | ✅ |
| `sintel` | Sintel (2010) | 720p mkv (zip) | about 650 MB | CC BY 3.0 | add with `--films sintel` |

```bash
python tools/dataset.py download                    # the default 3 movies
python tools/dataset.py download --films sintel     # add Sintel
```

### Licenses and credits

As stated on each movie's official site (checked 2026-12-02). When downloaded, `license`, `license_page`, `credit` and `source_url` are also written to `metadata.yaml` automatically.

| Movie | Credit line | Source |
|---|---|---|
| Big Buck Bunny | (c) copyright 2008, Blender Foundation / www.bigbuckbunny.org | [peach.blender.org/about](https://peach.blender.org/about/) |
| Elephants Dream | (c) copyright 2006, Blender Foundation / Netherlands Media Art Institute / www.elephantsdream.org | [orange.blender.org](https://orange.blender.org/blog/creative-commons-license-2/) |
| Tears of Steel | (CC) Blender Foundation \| mango.blender.org | [mango.blender.org/sharing](https://mango.blender.org/sharing/) |
| Sintel | © copyright Blender Foundation \| durian.blender.org | [durian.blender.org/sharing](https://durian.blender.org/sharing/) |

- When you redistribute or screen a whole movie, include the **full end credits**. When you use only some scenes, the credit line above is enough.
- **Logos and trademarks** (the Blender logo, each project's logo, the Creative Commons logo, etc.) are not free to use.
- **Separately released music has different licenses.** The extra audio of Elephants Dream is CC BY-NC-ND 2.5, and the Tears of Steel soundtrack is CC BY-ND 3.0 (see `copyright.txt` on the download server). This pipeline uses only the picture, and audio is removed when test clips are made.

## Fake videos (`tools/dataset.py synthetic`)

Makes four 2-minute videos from ffmpeg's built-in test patterns (`testsrc2`, `mandelbrot`, `life`, `cellauto`). No download and no copyright concerns, so they are good for quickly checking an installation or for CI.

```bash
python tools/dataset.py synthetic            # data/raw/synth_*
```

## Test clips (`tools/dataset.py clips`)

Makes short videos for measuring accuracy. It cuts 30 seconds from random positions in the original and alters them as below. This imitates videos re-uploaded to the internet with lower quality, cropping or flipping.

| Variant | What it does | Made by default |
|---|---|---|
| `plain` | Re-encode only | ✅ |
| `lowres` | Scale down to 180 pixels high | ✅ |
| `crop` | Keep only the center 80% | ✅ |
| `letterbox` | Shrink the picture to 80% and add black borders around it | ✅ |
| `mirror` | Flip left to right | add with `--variants ... mirror` |

```bash
python tools/dataset.py clips data/raw/big_buck_bunny data/raw/tears_of_steel data/raw/elephants_dream
python tools/dataset.py clips data/raw/sintel --count 5 --length 20 --variants plain mirror
```

Results are saved in `data/test/<video-id>__<variant>__<number>/`. Each folder's `metadata.yaml` holds the original's `id` and `title` and `tags: [<variant>]`. The cut positions are set by `--seed`, so running it again gives the same clips.

**Make clips from videos you will not register, too.** Only by testing with clips from unregistered videos can you see whether the system correctly answers "unknown" for videos it does not know.
