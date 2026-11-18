import subprocess

import numpy as np
import pytest

import pokemon_agent.recording as recording
from pokemon_agent.recording import Recorder


@pytest.fixture(autouse=True)
def plenty_of_disk(monkeypatch):
    """The free-space guard looks at the real disk; these tests must not depend on it."""
    usage = recording.shutil.disk_usage("/")
    monkeypatch.setattr(recording.shutil, "disk_usage", lambda p: usage._replace(free=100 * 2**30))


def fake_ffmpeg(calls):
    def run(cmd, cwd, check):
        calls.append(cmd)
        (cwd / cmd[-1]).write_bytes(b"mp4")  # the output file is the last argument
        return subprocess.CompletedProcess(cmd, 0)
    return run


def test_write_failure_stops_recording_without_raising(tmp_path, monkeypatch):
    monkeypatch.setattr("pokemon_agent.recording.shutil.which", lambda _: None)
    rec = Recorder(tmp_path, "hdr")
    rec.add_frame(np.zeros((144, 160, 4), np.uint8))

    def full(*a, **k):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr("PIL.Image.Image.save", full)
    rec.add_frame(np.ones((144, 160, 4), np.uint8))
    rec.add_frame(np.full((144, 160, 4), 2, np.uint8))
    assert rec.error and "No space" in rec.error
    assert len(rec.entries) == 1
    rec.close()
    assert (tmp_path / "frames.txt").exists()


def test_frames_deleted_only_after_successful_encode(tmp_path, monkeypatch):
    monkeypatch.setattr(recording.shutil, "which", lambda _: "/usr/bin/ffmpeg")
    monkeypatch.setattr(recording.subprocess, "run", fake_ffmpeg([]))
    rec = Recorder(tmp_path, "hdr")
    rec.add_frame(np.zeros((144, 160, 4), np.uint8))
    assert rec.close() == tmp_path / "video.mp4"
    assert not (tmp_path / "frames").exists()


def test_frames_kept_when_encode_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(recording.shutil, "which", lambda _: "/usr/bin/ffmpeg")
    monkeypatch.setattr(recording.subprocess, "run", lambda cmd, cwd, check: subprocess.CompletedProcess(cmd, 1))
    rec = Recorder(tmp_path, "hdr")
    rec.add_frame(np.zeros((144, 160, 4), np.uint8))
    assert rec.close().name == "make_video.sh"
    assert any((tmp_path / "frames").iterdir())


def test_recording_stops_before_the_disk_fills(tmp_path, monkeypatch):
    monkeypatch.setattr(recording.shutil, "which", lambda _: None)
    rec = Recorder(tmp_path, "hdr")
    rec.add_frame(np.zeros((144, 160, 4), np.uint8))
    usage = recording.shutil.disk_usage(tmp_path)
    monkeypatch.setattr(recording.shutil, "disk_usage", lambda p: usage._replace(free=recording.MIN_FREE_BYTES - 1))
    for i in range(1, recording.DISK_CHECK_EVERY + 5):
        rec.add_frame(np.full((144, 160, 4), i % 250, np.uint8))
    assert rec.error and "free on disk" in rec.error and len(rec.entries) == recording.DISK_CHECK_EVERY


def test_a_long_recording_is_encoded_in_parts_so_frames_on_disk_stay_bounded(tmp_path, monkeypatch):
    """TEST-FREE3 kept 66k frames (8.3 GB) as PNGs until the end of the run."""
    calls = []
    monkeypatch.setattr(recording, "PART_FRAMES", 3)
    monkeypatch.setattr(recording.shutil, "which", lambda _: "/usr/bin/ffmpeg")
    monkeypatch.setattr(recording.subprocess, "run", fake_ffmpeg(calls))
    rec = Recorder(tmp_path, "hdr")
    for i in range(10):
        rec.add_frame(np.full((144, 160, 4), i, np.uint8))
        assert len(list((tmp_path / "frames").iterdir())) <= 4
    assert rec.parts == ["part000.mp4", "part001.mp4", "part002.mp4"]
    assert rec.close() == tmp_path / "video.mp4"
    assert calls[-1][-3:] == ["-c", "copy", "video.mp4"]  # parts joined without re-encoding
    assert sorted(p.name for p in tmp_path.iterdir()) == ["video.mp4"]
