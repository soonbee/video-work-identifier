import shutil
import subprocess

import pytest

from siselector import SamplingPolicy, Segment, VideoFrameExtractor, find_video, sample_frames

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")


def test_policy_reads_short_videos_whole():
    assert SamplingPolicy().plan(30) == [Segment(None, None)]
    assert SamplingPolicy().plan(None) == [Segment(None, None)]


def test_policy_samples_by_ratio_for_medium_videos():
    plan = SamplingPolicy().plan(1000)
    assert plan == [Segment(200, 10), Segment(400, 10), Segment(600, 10), Segment(800, 10)]


def test_policy_uses_fixed_offsets_for_long_videos():
    plan = SamplingPolicy().plan(7200)
    assert [s.start for s in plan] == [900, 1200, 1500, 1800]


def test_find_video(tmp_path):
    (tmp_path / "source.mkv").touch()
    assert find_video(tmp_path).name == "source.mkv"
    with pytest.raises(FileNotFoundError):
        find_video(tmp_path / "missing")


@pytest.fixture
def video(tmp_path):
    path = tmp_path / "clip.mp4"
    subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=size=160x120:rate=10",
         "-t", "60", "-pix_fmt", "yuv420p", str(path)],
        check=True,
    )
    return path


@needs_ffmpeg
def test_extract_and_metadata(video, tmp_path):
    extractor = VideoFrameExtractor(video)
    extractor.extract(tmp_path / "frames", fps=1, start=5, length=4)

    info = extractor.get_metadata()

    assert info["duration"] == pytest.approx(60, abs=0.5)
    assert info["resolution"] == {"width": 160, "height": 120}
    assert 3 <= len(list((tmp_path / "frames").glob("*.jpg"))) <= 5


@needs_ffmpeg
def test_sample_frames(video, tmp_path):
    frames = sample_frames(video, tmp_path / "sample", fps=1)
    prefixes = {f.name.split("_")[0] for f in frames}
    assert prefixes == {"1", "2", "3", "4"}
