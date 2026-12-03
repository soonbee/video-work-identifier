"""Prepare videos for the pipeline.

Every video lives in its own folder with a ``metadata.yaml`` describing the work:

    data/raw/<video-id>/source.<ext>
    data/raw/<video-id>/metadata.yaml     # id, title (+ license, credit, ...)

Commands:
    download    download Creative Commons films by the Blender Foundation
    synthetic   generate small synthetic videos with ffmpeg (no download; smoke test)
    clips       cut short, altered query clips out of videos (test set)

Examples:
    python tools/dataset.py download                       # default films
    python tools/dataset.py download --films sintel
    python tools/dataset.py synthetic
    python tools/dataset.py clips data/raw/big_buck_bunny data/raw/tears_of_steel
"""

from __future__ import annotations

import argparse
import random
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

import yaml

# Films are downloaded from the Blender Foundation's own server; nothing is
# redistributed with this repository. License and credit lines are those stated
# on each film's official site (checked 2026-12-02); logos and trademarks are
# excluded from the licenses, and separately released soundtracks may differ.
FILMS = {
    "big_buck_bunny": {
        "title": "Big Buck Bunny",
        "year": 2008,
        "url": "https://download.blender.org/peach/bigbuckbunny_movies/BigBuckBunny_320x180.mp4.zip",
        "member": "BigBuckBunny_320x180.mp4",
        "size_mb": 62,
        "homepage": "https://peach.blender.org/",
        "license": "CC BY 3.0",
        "license_page": "https://peach.blender.org/about/",
        "credit": "(c) copyright 2008, Blender Foundation / www.bigbuckbunny.org",
    },
    "elephants_dream": {
        "title": "Elephants Dream",
        "year": 2006,
        "url": "https://download.blender.org/ED/elephantsdream-480-h264-st-aac.mov",
        "size_mb": 99,
        "homepage": "https://orange.blender.org/",
        "license": "CC BY 2.5",
        "license_page": "https://orange.blender.org/blog/creative-commons-license-2/",
        "credit": "(c) copyright 2006, Blender Foundation / Netherlands Media Art Institute / www.elephantsdream.org",
    },
    "tears_of_steel": {
        "title": "Tears of Steel",
        "year": 2012,
        "url": "https://download.blender.org/demo/movies/ToS/tears_of_steel_720p.mov",
        "size_mb": 355,
        "homepage": "https://mango.blender.org/",
        "license": "CC BY 3.0",
        "license_page": "https://mango.blender.org/sharing/",
        "credit": "(CC) Blender Foundation | mango.blender.org",
    },
    "sintel": {
        "title": "Sintel",
        "year": 2010,
        "url": "https://download.blender.org/durian/movies/Sintel.2010.720p.mkv.zip",
        "member": "Sintel.2010.720p.mkv",
        "size_mb": 650,
        "homepage": "https://durian.blender.org/",
        "license": "CC BY 3.0",
        "license_page": "https://durian.blender.org/sharing/",
        "credit": "© copyright Blender Foundation | durian.blender.org",
    },
}
DEFAULT_FILMS = ["big_buck_bunny", "elephants_dream", "tears_of_steel"]

# ffmpeg test sources that look different from each other.
SYNTHETIC = {
    "synth_testsrc": "testsrc2=size=320x240:rate=25",
    "synth_mandelbrot": "mandelbrot=size=320x240:rate=25",
    "synth_life": "life=size=320x240:rate=25:mold=10:ratio=0.1:seed=7:death_color=#c83232:life_color=#00ff00",
    "synth_cellauto": "cellauto=size=320x240:rate=25:rule=110:seed=3",
}

# Alterations applied to query clips, as ffmpeg video filters. They mimic
# re-uploads: re-encoding, lower resolution, cropping, letterboxing, mirroring.
VARIANTS = {
    "plain": None,
    "lowres": "scale=-2:180",
    "crop": "crop=iw*0.8:ih*0.8",
    "letterbox": "scale=iw*0.8:-2,pad=iw/0.8:ih/0.8:(ow-iw)/2:(oh-ih)/2",
    "mirror": "hflip",
}
DEFAULT_VARIANTS = ["plain", "lowres", "crop", "letterbox"]


def write_metadata(folder: Path, metadata: dict) -> None:
    with open(folder / "metadata.yaml", "w", encoding="utf-8") as f:
        yaml.safe_dump(metadata, f, allow_unicode=True, sort_keys=False)


def run_ffmpeg(*args: str) -> None:
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], check=True)


def probe_duration(video: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
        check=True, capture_output=True, text=True,
    )
    return float(out.stdout.strip())


def find_source(folder: Path) -> Path:
    found = sorted(folder.glob("source.*"))
    if not found:
        raise FileNotFoundError(f"no source.* video in {folder}")
    return found[0]


def download_file(url: str, dest: Path) -> None:
    def progress(blocks, block_size, total):
        if total > 0:
            done = min(blocks * block_size, total)
            sys.stdout.write(f"\r  {done / 2**20:7.1f} / {total / 2**20:.1f} MiB")
            sys.stdout.flush()

    urllib.request.urlretrieve(url, dest, reporthook=progress)
    sys.stdout.write("\n")


def cmd_download(args) -> None:
    films = args.films or DEFAULT_FILMS
    unknown = [f for f in films if f not in FILMS]
    if unknown:
        sys.exit(f"unknown film(s): {', '.join(unknown)}; choose from {', '.join(FILMS)}")
    for film_id in films:
        film = FILMS[film_id]
        folder = Path(args.out) / film_id
        if (folder / "metadata.yaml").is_file() and not args.force:
            print(f"[skip] {folder} exists")
            continue
        print(f"[download] {film['title']} (~{film['size_mb']} MB) from {film['url']}")
        folder.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            downloaded = Path(tmp) / Path(film["url"]).name
            download_file(film["url"], downloaded)
            if "member" in film:
                with zipfile.ZipFile(downloaded) as archive:
                    member = next(n for n in archive.namelist() if n.endswith(film["member"]))
                    archive.extract(member, tmp)
                    downloaded = Path(tmp) / member
            for old in folder.glob("source.*"):
                old.unlink()
            shutil.move(str(downloaded), folder / f"source{downloaded.suffix.lower()}")
        write_metadata(folder, {
            "id": film_id,
            "title": film["title"],
            "year": film["year"],
            "license": film["license"],
            "license_page": film["license_page"],
            "credit": film["credit"],
            "source_url": film["url"],
        })
        print(f"[done] {folder}")


def cmd_synthetic(args) -> None:
    for video_id, source in SYNTHETIC.items():
        folder = Path(args.out) / video_id
        if (folder / "metadata.yaml").is_file() and not args.force:
            print(f"[skip] {folder} exists")
            continue
        folder.mkdir(parents=True, exist_ok=True)
        print(f"[generate] {folder} ({args.duration}s)")
        run_ffmpeg("-f", "lavfi", "-i", source, "-t", str(args.duration),
                   "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "veryfast",
                   str(folder / "source.mp4"))
        write_metadata(folder, {
            "id": video_id,
            "title": video_id.replace("_", " "),
            "license": "generated by ffmpeg (no copyright)",
        })


def cmd_clips(args) -> None:
    variants = args.variants or DEFAULT_VARIANTS
    unknown = [v for v in variants if v not in VARIANTS]
    if unknown:
        sys.exit(f"unknown variant(s): {', '.join(unknown)}; choose from {', '.join(VARIANTS)}")
    rng = random.Random(args.seed)
    for source_dir in map(Path, args.sources):
        video = find_source(source_dir)
        with open(source_dir / "metadata.yaml", encoding="utf-8") as f:
            metadata = yaml.safe_load(f)
        duration = probe_duration(video)
        length = min(args.length, duration)
        for n in range(args.count):
            start = rng.uniform(0, max(0.0, duration - length))
            for variant in variants:
                folder = Path(args.out) / f"{source_dir.name}__{variant}__{n + 1}"
                if (folder / "metadata.yaml").is_file() and not args.force:
                    print(f"[skip] {folder} exists")
                    continue
                folder.mkdir(parents=True, exist_ok=True)
                vf = VARIANTS[variant]
                print(f"[clip] {folder} ({start:.0f}s +{length:.0f}s, {variant})")
                run_ffmpeg("-ss", f"{start:.2f}", "-i", str(video), "-t", f"{length:.2f}",
                           *(["-vf", vf] if vf else []),
                           "-an", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-crf", str(args.crf),
                           "-preset", "veryfast", str(folder / "source.mp4"))
                clip_metadata = {k: metadata.get(k) for k in ("id", "title")}
                clip_metadata.update({
                    "tags": [variant],
                    "clip": {"of": source_dir.name, "start": round(start, 2), "length": round(length, 2)},
                })
                write_metadata(folder, clip_metadata)


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("download", help="download Blender Foundation films")
    p.add_argument("--films", nargs="+", metavar="FILM",
                   help=f"films to download (default: {' '.join(DEFAULT_FILMS)}; all: {' '.join(FILMS)})")
    p.add_argument("--out", default="data/raw", help="output folder (default data/raw)")
    p.add_argument("--force", action="store_true", help="download again even if present")
    p.set_defaults(func=cmd_download)

    p = sub.add_parser("synthetic", help="generate synthetic videos with ffmpeg")
    p.add_argument("--out", default="data/raw", help="output folder (default data/raw)")
    p.add_argument("--duration", type=int, default=120, help="seconds per video (default 120)")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_synthetic)

    p = sub.add_parser("clips", help="cut altered query clips from videos")
    p.add_argument("sources", nargs="+", help="video folders (containing source.* and metadata.yaml)")
    p.add_argument("--out", default="data/test", help="output folder (default data/test)")
    p.add_argument("--count", type=int, default=2, help="clip positions per video (default 2)")
    p.add_argument("--length", type=float, default=30, help="clip length in seconds (default 30)")
    p.add_argument("--variants", nargs="+", metavar="VARIANT",
                   help=f"alterations (default: {' '.join(DEFAULT_VARIANTS)}; all: {' '.join(VARIANTS)})")
    p.add_argument("--crf", type=int, default=28, help="x264 quality of clips, higher = worse (default 28)")
    p.add_argument("--seed", type=int, default=0, help="seed for clip positions (default 0)")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_clips)

    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
